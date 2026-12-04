import json
import zipfile

import pytest

from forge3d.core.project_store import ProjectStore
from forge3d.errors import ForgeError
from forge3d.models import CreateComponentRequest, CreateModifierRequest, CreateProjectRequest, DeleteComponentRequest, PrimitiveRecipe, UpdateComponentRequest, UpdateModifierRequest


@pytest.fixture()
def store(tmp_path):
    return ProjectStore(tmp_path)


def cube_request(name: str = "Blade") -> CreateComponentRequest:
    return CreateComponentRequest(name=name, semantic_type="weapon.blade", primitive=PrimitiveRecipe(kind="cube", dimensions=[0.1, 1.2, 0.04]))


def test_components_have_stable_ids_and_save_to_a_native_archive(store) -> None:
    project = store.create(CreateProjectRequest(name="Sword project"))
    component = store.create_component(project.id, cube_request())
    assert store.get(project.id).components[component.id].semantic_type == "weapon.blade"
    archive_path = store.save(project.id)
    assert archive_path.suffix == ".forge3d"
    with zipfile.ZipFile(archive_path) as archive:
        assert set(archive.namelist()) == {"manifest.json", "scene.json"}
        scene = json.loads(archive.read("scene.json"))
        assert scene["components"][component.id]["name"] == "Blade"
    reopened = ProjectStore(archive_path.parent / "reopened").load(str(archive_path))
    assert reopened.id == project.id
    assert reopened.components[component.id].primitive.dimensions == [0.1, 1.2, 0.04]


def test_locked_component_rejects_geometry_affecting_changes(store) -> None:
    project = store.create(CreateProjectRequest())
    component = store.create_component(project.id, cube_request())
    locked = store.update_component(project.id, component.id, UpdateComponentRequest(expected_revision=0, locked=True))
    with pytest.raises(ForgeError, match="Unlock") as error:
        store.update_component(project.id, component.id, UpdateComponentRequest(expected_revision=locked.revision, name="Changed"))
    assert error.value.code == "COMPONENT_LOCKED"


def test_revision_conflict_preserves_current_component(store) -> None:
    project = store.create(CreateProjectRequest())
    component = store.create_component(project.id, cube_request())
    updated = store.update_component(project.id, component.id, UpdateComponentRequest(expected_revision=0, name="Sharp blade"))
    with pytest.raises(ForgeError) as error:
        store.update_component(project.id, component.id, UpdateComponentRequest(expected_revision=0, name="Stale write"))
    assert error.value.code == "REVISION_CONFLICT"
    assert store.get(project.id).components[component.id].name == updated.name


def test_delete_removes_component(store) -> None:
    project = store.create(CreateProjectRequest())
    component = store.create_component(project.id, cube_request())
    assert store.delete_component(project.id, component.id, DeleteComponentRequest(expected_revision=0)) == [component.id]
    assert not store.get(project.id).components


def test_modifier_stack_is_revisioned_and_undoable(store) -> None:
    project = store.create(CreateProjectRequest())
    component = store.create_component(project.id, cube_request())
    with_array = store.add_modifier(project.id, component.id, CreateModifierRequest(expected_revision=0, kind="array", count=3, offset=[1.5, 0, 0]))
    array = with_array.modifiers[0]
    with_bevel = store.add_modifier(project.id, component.id, CreateModifierRequest(expected_revision=with_array.revision, kind="bevel", width=0.05, segments=3))
    assert [modifier.kind for modifier in with_bevel.modifiers] == ["array", "bevel"]
    revised = store.update_modifier(project.id, component.id, array.id, UpdateModifierRequest(expected_revision=with_bevel.revision, count=4))
    assert revised.modifiers[0].count == 4
    undone = store.undo(project.id)
    assert undone.components[component.id].modifiers[0].count == 3
    redone = store.redo(project.id)
    assert redone.components[component.id].modifiers[0].count == 4
