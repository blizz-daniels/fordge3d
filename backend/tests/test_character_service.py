from forge3d.characters.service import CharacterService
from forge3d.core.project_store import ProjectStore
from forge3d.models import CharacterDNA, CreateCharacterRequest, CreateProjectRequest


def test_character_dna_creates_independent_anatomy_and_targeted_nose_edit(tmp_path) -> None:
    store = ProjectStore(tmp_path)
    project = store.create(CreateProjectRequest())
    service = CharacterService(store)
    result = service.create(project.id, CreateCharacterRequest(name="Ari", dna=CharacterDNA(height=1.8, body_build="strong", nose_projection=0.08)))
    character = result["character"]
    assert len(character.feature_components) >= 20
    nose_id = character.feature_components["nose"]
    head_id = character.feature_components["head"]
    before = store.get(project.id)
    head_revision = before.components[head_id].revision
    updated = service.update_nose_projection(project.id, character.id, 0.16)
    after = updated["project"]
    assert after.components[nose_id].primitive.dimensions[2] == 0.16
    assert after.components[head_id].revision == head_revision
    assert after.characters[character.id].dna.nose_projection == 0.16
