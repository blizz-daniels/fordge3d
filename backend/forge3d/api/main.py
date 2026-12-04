from __future__ import annotations

import os
from tempfile import TemporaryDirectory
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

from forge3d.agents.schemas import AgentCommand, AgentRunRequest, PlanRequest
from forge3d.agents.service import CommandService
from forge3d.assets.library import AssetLibrary, InstantiateAssetRequest, SaveComponentAssetRequest
from forge3d.characters.service import CharacterService
from forge3d.materials.library import MaterialLibrary, SaveMaterialRequest
from forge3d.core.project_store import ProjectStore
from forge3d.errors import ForgeError
from forge3d.models import (
    CreateComponentRequest,
    CreateCharacterRequest,
    CreateModifierRequest,
    CreateProjectRequest,
    DeleteComponentRequest,
    DeleteModifierRequest,
    OpenProjectRequest,
    ReorderModifierRequest,
    UpdateComponentRequest,
    UpdateNoseRequest,
    UpdateCharacterRigRequest,
    UpdateModifierRequest,
)
from forge3d.workers.blender_worker import BlenderWorker


def application_data_dir() -> Path:
    configured = os.environ.get("FORGE3D_DATA_DIR")
    return Path(configured).resolve() if configured else (Path.cwd() / ".forge3d-data").resolve()


store = ProjectStore(application_data_dir())
blender = BlenderWorker()
commands = CommandService(store)
assets = AssetLibrary(application_data_dir())
characters = CharacterService(store)
materials = MaterialLibrary(application_data_dir())
app = FastAPI(title="Forge3D API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(ForgeError)
async def forge_error_handler(_: Request, error: ForgeError) -> JSONResponse:
    return JSONResponse(status_code=_status_for(error.code), content=error.as_dict())


def _status_for(code: str) -> int:
    if code in {"PROJECT_NOT_FOUND", "COMPONENT_NOT_FOUND", "CHARACTER_NOT_FOUND"}:
        return 404
    if code in {"COMPONENT_LOCKED", "REVISION_CONFLICT", "NOTHING_TO_UNDO", "NOTHING_TO_REDO", "RIG_INCOMPLETE"}:
        return 409
    if code in {"INVALID_COMMAND", "INVALID_PARAMETER"}:
        return 400
    return 500


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "blender": blender.health()}


@app.get("/api/capabilities")
def capabilities() -> dict:
    return {"protocol_version": "forge3d-command/1", "commands": commands.capabilities()}


@app.get("/api/assets")
def list_assets() -> dict:
    return {"assets": assets.list_assets()}


@app.get("/api/materials")
def list_materials() -> dict:
    return {"materials": materials.list_materials()}


@app.post("/api/projects")
def create_project(request: CreateProjectRequest) -> dict:
    return {"project": store.create(request)}


@app.post("/api/projects/open")
def open_project(request: OpenProjectRequest) -> dict:
    return {"project": store.load(request.archive_path)}


@app.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict:
    return {"project": store.get(project_id)}


@app.post("/api/projects/{project_id}/characters")
def create_character(project_id: str, request: CreateCharacterRequest) -> dict:
    return characters.create(project_id, request)


@app.patch("/api/projects/{project_id}/characters/{character_id}/features/nose")
def update_character_nose(project_id: str, character_id: str, request: UpdateNoseRequest) -> dict:
    return characters.update_nose_projection(project_id, character_id, request.projection)


@app.put("/api/projects/{project_id}/characters/{character_id}/rig")
def update_character_rig(project_id: str, character_id: str, request: UpdateCharacterRigRequest) -> dict:
    return {"project": store.update_character_rig(project_id, character_id, request)}


@app.get("/api/projects/{project_id}/characters/{character_id}/rig-preview")
def character_rig_preview(project_id: str, character_id: str) -> Response:
    project = store.get(project_id)
    character = project.characters.get(character_id)
    if character is None:
        raise ForgeError("CHARACTER_NOT_FOUND", "Character was not found")
    components = {component_id: project.components[component_id] for component_id in character.feature_components.values()}
    if character.rig is None or not any(component.visible for component in components.values()):
        raise ForgeError("RIG_INCOMPLETE", "A rig and visible character components are required for preview")
    snapshot = project.model_copy(update={"components": components, "characters": {character_id: character}})
    with TemporaryDirectory(prefix="forge3d-rig-preview-") as temporary_dir:
        path = Path(temporary_dir) / "rig-preview.glb"
        blender.export_glb(snapshot, path)
        return Response(path.read_bytes(), media_type="model/gltf-binary", headers={"Cache-Control": "no-store"})


@app.post("/api/projects/{project_id}/agent/plan")
def plan_agent_run(project_id: str, request: PlanRequest) -> dict:
    store.get(project_id)
    return {"plan": commands.plan_prompt(request.prompt)}


@app.post("/api/projects/{project_id}/agent/run")
def run_agent_plan(project_id: str, request: AgentRunRequest) -> dict:
    if request.plan is None and request.prompt is None:
        raise ForgeError("INVALID_COMMAND", "Provide a prompt or a structured plan")
    plan = request.plan or commands.plan_prompt(request.prompt or "")
    return commands.run_plan(project_id, plan)


@app.post("/api/projects/{project_id}/commands")
def execute_command(project_id: str, command: AgentCommand) -> dict:
    return {"execution": commands.execute(project_id, command), "project": store.get(project_id)}


@app.post("/api/projects/{project_id}/components")
def create_component(project_id: str, request: CreateComponentRequest) -> dict:
    return {"component": store.create_component(project_id, request), "project": store.get(project_id)}


@app.patch("/api/projects/{project_id}/components/{component_id}")
def update_component(project_id: str, component_id: str, request: UpdateComponentRequest) -> dict:
    return {"component": store.update_component(project_id, component_id, request), "project": store.get(project_id)}


@app.delete("/api/projects/{project_id}/components/{component_id}")
def delete_component(project_id: str, component_id: str, request: DeleteComponentRequest) -> dict:
    deleted = store.delete_component(project_id, component_id, request)
    return {"deleted": deleted, "project": store.get(project_id)}


@app.post("/api/projects/{project_id}/components/{component_id}/assets")
def save_component_asset(project_id: str, component_id: str, request: SaveComponentAssetRequest) -> dict:
    component = store.get(project_id).components.get(component_id)
    if not component:
        raise ForgeError("COMPONENT_NOT_FOUND", f"Component {component_id} was not found", component_id)
    return {"asset": assets.save_component(project_id, component, request.name)}


@app.post("/api/projects/{project_id}/components/{component_id}/materials")
def save_component_material(project_id: str, component_id: str, request: SaveMaterialRequest) -> dict:
    component = store.get(project_id).components.get(component_id)
    if not component:
        raise ForgeError("COMPONENT_NOT_FOUND", f"Component {component_id} was not found", component_id)
    return {"material": materials.save(component.material, request.name)}


@app.post("/api/projects/{project_id}/components/{component_id}/materials/{material_id}/apply")
def apply_component_material(project_id: str, component_id: str, material_id: str) -> dict:
    return {"component": materials.apply(project_id, component_id, material_id, store), "project": store.get(project_id)}


@app.get("/api/projects/{project_id}/components/{component_id}/surface-report")
def surface_report(project_id: str, component_id: str) -> dict:
    component = store.get(project_id).components.get(component_id)
    if not component:
        raise ForgeError("COMPONENT_NOT_FOUND", f"Component {component_id} was not found", component_id)
    return {"report": materials.surface_report(component)}


@app.post("/api/projects/{project_id}/assets/{asset_id}/instantiate")
def instantiate_asset(project_id: str, asset_id: str, request: InstantiateAssetRequest) -> dict:
    return assets.instantiate(project_id, asset_id, request, store, commands)


@app.post("/api/projects/{project_id}/components/{component_id}/modifiers")
def add_modifier(project_id: str, component_id: str, request: CreateModifierRequest) -> dict:
    return {"component": store.add_modifier(project_id, component_id, request), "project": store.get(project_id)}


@app.patch("/api/projects/{project_id}/components/{component_id}/modifiers/{modifier_id}")
def update_modifier(project_id: str, component_id: str, modifier_id: str, request: UpdateModifierRequest) -> dict:
    return {"component": store.update_modifier(project_id, component_id, modifier_id, request), "project": store.get(project_id)}


@app.delete("/api/projects/{project_id}/components/{component_id}/modifiers/{modifier_id}")
def delete_modifier(project_id: str, component_id: str, modifier_id: str, request: DeleteModifierRequest) -> dict:
    return {"component": store.delete_modifier(project_id, component_id, modifier_id, request), "project": store.get(project_id)}


@app.post("/api/projects/{project_id}/components/{component_id}/modifiers/{modifier_id}/reorder")
def reorder_modifier(project_id: str, component_id: str, modifier_id: str, request: ReorderModifierRequest) -> dict:
    return {"component": store.reorder_modifier(project_id, component_id, modifier_id, request), "project": store.get(project_id)}


@app.post("/api/projects/{project_id}/undo")
def undo(project_id: str) -> dict:
    return {"project": store.undo(project_id)}


@app.post("/api/projects/{project_id}/redo")
def redo(project_id: str) -> dict:
    return {"project": store.redo(project_id)}


@app.post("/api/projects/{project_id}/save")
def save_project(project_id: str) -> dict:
    path = store.save(project_id)
    return {"status": "success", "file_path": str(path), "project": store.get(project_id)}


@app.post("/api/projects/{project_id}/export/glb")
def export_glb(project_id: str) -> dict:
    project = store.get(project_id)
    destination = application_data_dir() / project.id / "exports" / f"{ProjectStore._safe_filename(project.name)}.glb"
    validation = blender.export_glb(project, destination)
    return {
        "status": "success",
        "format": "glb",
        "file_name": destination.name,
        "download_url": f"/api/projects/{project.id}/exports/{destination.name}",
        "validation": validation,
    }


@app.get("/api/projects/{project_id}/exports/{filename}")
def download_export(project_id: str, filename: str) -> FileResponse:
    if filename != Path(filename).name or not filename.endswith(".glb"):
        raise ForgeError("INVALID_PARAMETER", "Invalid export filename", recoverable=False)
    path = application_data_dir() / project_id / "exports" / filename
    if not path.is_file():
        raise ForgeError("COMPONENT_NOT_FOUND", "Export was not found", recoverable=False)
    return FileResponse(path, media_type="model/gltf-binary", filename=filename)
