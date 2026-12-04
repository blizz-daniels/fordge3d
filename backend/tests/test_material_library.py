from forge3d.core.project_store import ProjectStore
from forge3d.materials.library import MaterialLibrary
from forge3d.models import CreateComponentRequest, CreateProjectRequest, PrimitiveRecipe


def test_pbr_material_library_applies_and_persists_materials(tmp_path) -> None:
    store = ProjectStore(tmp_path / "projects")
    library = MaterialLibrary(tmp_path / "materials")
    project = store.create(CreateProjectRequest())
    component = store.create_component(project.id, CreateComponentRequest(name="Emitter", primitive=PrimitiveRecipe(kind="uv_sphere")))
    applied = library.apply(project.id, component.id, "pbr.glowing_ember", store)
    assert applied.material.emissive_strength == 3.5
    assert applied.material.emissive_color == [1.0, 0.08, 0.002, 1.0]
    saved = library.save(applied.material, "My ember")
    assert library.resolve(saved["id"]).emissive_strength == 3.5


def test_primitive_surface_report_declares_uvs_and_triangle_estimate(tmp_path) -> None:
    store = ProjectStore(tmp_path / "projects")
    library = MaterialLibrary(tmp_path / "materials")
    project = store.create(CreateProjectRequest())
    component = store.create_component(project.id, CreateComponentRequest(name="Torus", primitive=PrimitiveRecipe(kind="torus", segments=20, rings=8)))
    report = library.surface_report(component)
    assert report["uv"]["available"] is True
    assert report["estimated_triangles"] == 320
