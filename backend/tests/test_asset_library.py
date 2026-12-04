from forge3d.agents.service import CommandService
from forge3d.assets.library import AssetLibrary, InstantiateAssetRequest
from forge3d.core.project_store import ProjectStore
from forge3d.models import CreateComponentRequest, CreateModifierRequest, CreateProjectRequest, PrimitiveRecipe


def test_template_instantiation_creates_variant_components(tmp_path) -> None:
    store = ProjectStore(tmp_path / "projects")
    library = AssetLibrary(tmp_path / "library")
    commands = CommandService(store)
    project = store.create(CreateProjectRequest())
    result = library.instantiate(project.id, "template.fantasy_sword", InstantiateAssetRequest(variant="bronze", position=[2, 0, 0]), store, commands)
    assert len(result["created_component_ids"]) == 4
    created = store.get(project.id).components
    assert all(component.material.base_color == [0.56, 0.24, 0.07, 1.0] for component in created.values())
    assert min(component.transform.position[0] for component in created.values()) >= 2


def test_saved_component_asset_reinstantiates_modifier_recipe(tmp_path) -> None:
    store = ProjectStore(tmp_path / "projects")
    library = AssetLibrary(tmp_path / "library")
    commands = CommandService(store)
    project = store.create(CreateProjectRequest())
    source = store.create_component(project.id, CreateComponentRequest(name="Reusable block", primitive=PrimitiveRecipe(kind="cube")))
    source = store.add_modifier(project.id, source.id, CreateModifierRequest(expected_revision=source.revision, kind="bevel", width=0.04))
    asset = library.save_component(project.id, source, "Reusable block asset")
    result = library.instantiate(project.id, asset["id"], InstantiateAssetRequest(position=[3, 0, 0]), store, commands)
    clone = store.get(project.id).components[result["created_component_ids"][0]]
    assert clone.name == "Reusable block asset"
    assert clone.transform.position == [3.0, 0.0, 0.0]
    assert [modifier.kind for modifier in clone.modifiers] == ["bevel"]
