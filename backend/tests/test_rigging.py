import json
import struct

import pytest

from forge3d.characters.service import CharacterService
from forge3d.core.project_store import ProjectStore
from forge3d.errors import ForgeError
from forge3d.models import CharacterRig, CreateCharacterRequest, CreateProjectRequest, DeleteComponentRequest, UpdateCharacterRigRequest
from forge3d.workers.blender_worker import BlenderWorker


@pytest.fixture
def humanoid(tmp_path):
    store = ProjectStore(tmp_path)
    project = store.create(CreateProjectRequest())
    character = CharacterService(store).create(project.id, CreateCharacterRequest())["character"]
    return store, project.id, character


def test_rig_survives_archive_round_trip_and_respects_history(humanoid):
    store, project_id, character = humanoid
    request = UpdateCharacterRigRequest(expected_revision=character.revision, rig=CharacterRig(clip="idle"))
    rigged = store.update_character_rig(project_id, character.id, request)
    assert rigged.characters[character.id].rig.clip == "idle"
    assert store.undo(project_id).characters[character.id].rig is None
    assert store.redo(project_id).characters[character.id].rig.clip == "idle"
    assert ProjectStore(store.workspace).load(str(store.save(project_id))).characters[character.id].rig.clip == "idle"
    with pytest.raises(ForgeError, match="Character changed"):
        store.update_character_rig(project_id, character.id, request)

    foot = rigged.components[character.feature_components["left_foot"]]
    store.delete_component(project_id, foot.id, DeleteComponentRequest(expected_revision=foot.revision))
    current = store.get(project_id).characters[character.id]
    assert "left_foot" not in current.feature_components
    assert current.rig is None
    with pytest.raises(ForgeError, match="missing anatomy"):
        store.update_character_rig(project_id, character.id, request.model_copy(update={"expected_revision": current.revision}))


def test_blender_glb_contains_weighted_meshes_and_joint_animation(humanoid, tmp_path):
    worker = BlenderWorker()
    if worker.executable() is None:
        pytest.skip("Blender is required for the GLB integration test")
    store, project_id, character = humanoid
    project = store.update_character_rig(
        project_id, character.id,
        UpdateCharacterRigRequest(expected_revision=character.revision, rig=CharacterRig()),
    )
    destination = tmp_path / "rigged.glb"
    assert worker.export_glb(project, destination)["errors"] == 0
    data = destination.read_bytes()
    json_size = struct.unpack_from("<I", data, 12)[0]
    document = json.loads(data[20:20 + json_size])
    binary = data[28 + json_size:]
    skinned_nodes = [node for node in document["nodes"] if "skin" in node]
    assert len(skinned_nodes) == len(character.feature_components)
    skin = document["skins"][skinned_nodes[0]["skin"]]
    assert len(skin["joints"]) == 9
    assert document["accessors"][skin["inverseBindMatrices"]]["count"] == 9
    for node in skinned_nodes:
        for primitive in document["meshes"][node["mesh"]]["primitives"]:
            attributes = primitive["attributes"]
            assert "JOINTS_0" in attributes
            weights = document["accessors"][attributes["WEIGHTS_0"]]
            assert weights["componentType"] == 5126
            view = document["bufferViews"][weights["bufferView"]]
            offset = view.get("byteOffset", 0) + weights.get("byteOffset", 0)
            for index in range(weights["count"]):
                values = struct.unpack_from("<4f", binary, offset + index * view.get("byteStride", 16))
                assert sum(values) == pytest.approx(1.0)
    [clip] = document["animations"]
    assert clip["name"].endswith("Step in place")
    rotations = [channel for channel in clip["channels"] if channel["target"]["path"] == "rotation"]
    assert len([channel for channel in rotations if channel["target"]["node"] in skin["joints"]]) >= 4
    [skull] = [node for node in skinned_nodes if node["extras"]["forge3d_component_id"] == character.feature_components["head"]]
    # The rest-pose mesh remains above the floor in canonical glTF coordinates.
    [head_mesh] = document["meshes"][skull["mesh"]]["primitives"]
    head_positions = document["accessors"][head_mesh["attributes"]["POSITION"]]
    assert head_positions["min"][1] > 1
