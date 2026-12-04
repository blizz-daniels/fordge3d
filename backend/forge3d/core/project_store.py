from __future__ import annotations

import copy
import json
import os
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from forge3d.errors import ForgeError
from forge3d.models import (
    CharacterDNA,
    CharacterRecord,
    Component,
    CreateModifierRequest,
    CreateComponentRequest,
    CreateProjectRequest,
    DeleteComponentRequest,
    DeleteModifierRequest,
    Modifier,
    Project,
    ReorderModifierRequest,
    UpdateCharacterRigRequest,
    UpdateComponentRequest,
    UpdateModifierRequest,
)
from forge3d.rigging import REQUIRED_ANCHORS


class ProjectStore:
    """Small transactional in-process project repository for the Phase 1 service."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace
        self.workspace.mkdir(parents=True, exist_ok=True)
        self._projects: dict[str, Project] = {}
        self._undo: dict[str, list[Project]] = {}
        self._redo: dict[str, list[Project]] = {}

    def create(self, request: CreateProjectRequest) -> Project:
        project = Project(name=request.name)
        self._projects[project.id] = project
        self._undo[project.id] = []
        self._redo[project.id] = []
        return copy.deepcopy(project)

    def get(self, project_id: str) -> Project:
        project = self._projects.get(project_id)
        if not project:
            raise ForgeError("PROJECT_NOT_FOUND", f"Project {project_id} was not found", recoverable=False)
        return copy.deepcopy(project)

    def create_component(self, project_id: str, request: CreateComponentRequest) -> Component:
        project = self._mutable_project(project_id)
        if request.parent_id and request.parent_id not in project.components:
            raise ForgeError("COMPONENT_NOT_FOUND", "The requested parent component does not exist", request.parent_id)
        self._record(project)
        component = Component(
            name=request.name,
            semantic_type=request.semantic_type,
            parent_id=request.parent_id,
            primitive=request.primitive,
            transform=request.transform,
            material=request.material,
        )
        project.components[component.id] = component
        if request.parent_id:
            project.components[request.parent_id].children_ids.append(component.id)
            project.components[request.parent_id].revision += 1
        self._touch(project)
        return copy.deepcopy(component)

    def update_component(self, project_id: str, component_id: str, request: UpdateComponentRequest) -> Component:
        project = self._mutable_project(project_id)
        component = self._component(project, component_id)
        if component.revision != request.expected_revision:
            raise ForgeError(
                "REVISION_CONFLICT",
                "Component changed since it was last read. Refresh and try again.",
                component_id,
                details={"current_revision": component.revision},
            )
        supplied_fields = request.model_fields_set - {"expected_revision"}
        if component.locked and supplied_fields != {"locked"}:
            raise ForgeError("COMPONENT_LOCKED", "Unlock the component before editing it", component_id)
        self._record(project)
        for field_name in supplied_fields:
            setattr(component, field_name, getattr(request, field_name))
        component.revision += 1
        component.updated_at = datetime.now(timezone.utc)
        self._touch(project)
        return copy.deepcopy(component)

    def delete_component(self, project_id: str, component_id: str, request: DeleteComponentRequest) -> list[str]:
        project = self._mutable_project(project_id)
        component = self._component(project, component_id)
        if component.revision != request.expected_revision:
            raise ForgeError("REVISION_CONFLICT", "Component changed since it was last read", component_id)
        if component.locked:
            raise ForgeError("COMPONENT_LOCKED", "Unlock the component before deleting it", component_id)
        deleted: list[str] = []

        def ensure_unlocked(node_id: str) -> None:
            node = project.components[node_id]
            if node.locked:
                raise ForgeError("COMPONENT_LOCKED", "A locked child prevents this deletion", node_id)
            for child_id in node.children_ids:
                ensure_unlocked(child_id)

        ensure_unlocked(component_id)
        self._record(project)

        def remove_tree(node_id: str) -> None:
            node = project.components[node_id]
            for child_id in list(node.children_ids):
                remove_tree(child_id)
            deleted.append(node_id)
            del project.components[node_id]

        parent_id = component.parent_id
        remove_tree(component_id)
        deleted_ids = set(deleted)
        for character in project.characters.values():
            surviving = {
                feature: feature_id
                for feature, feature_id in character.feature_components.items()
                if feature_id not in deleted_ids
            }
            if surviving != character.feature_components:
                character.feature_components = surviving
                if not REQUIRED_ANCHORS.issubset(surviving):
                    character.rig = None
                character.revision += 1
                character.updated_at = datetime.now(timezone.utc)
        if parent_id and parent_id in project.components:
            parent = project.components[parent_id]
            parent.children_ids.remove(component_id)
            parent.revision += 1
        self._touch(project)
        return deleted

    def add_modifier(self, project_id: str, component_id: str, request: CreateModifierRequest) -> Component:
        project = self._mutable_project(project_id)
        component = self._editable_component(project, component_id, request.expected_revision)
        self._record(project)
        modifier = Modifier.model_validate(request.model_dump(exclude={"expected_revision"}))
        component.modifiers.append(modifier)
        self._touch_component(project, component)
        return copy.deepcopy(component)

    def register_character(self, project_id: str, record: CharacterRecord) -> CharacterRecord:
        project = self._mutable_project(project_id)
        if record.id in project.characters:
            raise ForgeError("INVALID_COMMAND", "Character identifier already exists", recoverable=False)
        missing = [component_id for component_id in record.feature_components.values() if component_id not in project.components]
        if missing:
            raise ForgeError("COMPONENT_NOT_FOUND", "Cannot register a character with missing components", missing[0])
        self._record(project)
        project.characters[record.id] = record
        self._touch(project)
        return copy.deepcopy(record)

    def update_character_dna(self, project_id: str, character_id: str, dna: CharacterDNA) -> CharacterRecord:
        project = self._mutable_project(project_id)
        record = project.characters.get(character_id)
        if not record:
            raise ForgeError("CHARACTER_NOT_FOUND", f"Character {character_id} was not found", recoverable=False)
        self._record(project)
        record.dna = dna
        record.revision += 1
        record.updated_at = datetime.now(timezone.utc)
        self._touch(project)
        return copy.deepcopy(record)

    def update_character_rig(self, project_id: str, character_id: str, request: UpdateCharacterRigRequest) -> Project:
        project = self._mutable_project(project_id)
        character = project.characters.get(character_id)
        if not character:
            raise ForgeError("CHARACTER_NOT_FOUND", f"Character {character_id} was not found")
        if character.revision != request.expected_revision:
            raise ForgeError("REVISION_CONFLICT", "Character changed since it was last read")
        if request.rig is not None:
            missing = sorted(REQUIRED_ANCHORS.difference(character.feature_components))
            if missing:
                raise ForgeError(
                    "RIG_INCOMPLETE",
                    "The humanoid is missing anatomy required by this rig",
                    details={"missing_features": missing},
                )
        if character.rig != request.rig:
            self._record(project)
            character.rig = copy.deepcopy(request.rig)
            character.revision += 1
            character.updated_at = datetime.now(timezone.utc)
            self._touch(project)
        return copy.deepcopy(project)

    def update_modifier(self, project_id: str, component_id: str, modifier_id: str, request: UpdateModifierRequest) -> Component:
        project = self._mutable_project(project_id)
        component = self._editable_component(project, component_id, request.expected_revision)
        index, modifier = self._modifier(component, modifier_id)
        self._record(project)
        values = modifier.model_dump()
        for field_name in request.model_fields_set - {"expected_revision"}:
            values[field_name] = getattr(request, field_name)
        component.modifiers[index] = Modifier.model_validate(values)
        self._touch_component(project, component)
        return copy.deepcopy(component)

    def delete_modifier(self, project_id: str, component_id: str, modifier_id: str, request: DeleteModifierRequest) -> Component:
        project = self._mutable_project(project_id)
        component = self._editable_component(project, component_id, request.expected_revision)
        index, _ = self._modifier(component, modifier_id)
        self._record(project)
        component.modifiers.pop(index)
        self._touch_component(project, component)
        return copy.deepcopy(component)

    def reorder_modifier(self, project_id: str, component_id: str, modifier_id: str, request: ReorderModifierRequest) -> Component:
        project = self._mutable_project(project_id)
        component = self._editable_component(project, component_id, request.expected_revision)
        index, modifier = self._modifier(component, modifier_id)
        if request.target_index >= len(component.modifiers):
            raise ForgeError("INVALID_PARAMETER", "Modifier target index is outside the stack", component_id)
        if index == request.target_index:
            return copy.deepcopy(component)
        self._record(project)
        component.modifiers.pop(index)
        component.modifiers.insert(request.target_index, modifier)
        self._touch_component(project, component)
        return copy.deepcopy(component)

    def undo(self, project_id: str) -> Project:
        project = self._mutable_project(project_id)
        history = self._undo.setdefault(project_id, [])
        if not history:
            raise ForgeError("NOTHING_TO_UNDO", "There is no project change to undo", recoverable=True)
        self._redo.setdefault(project_id, []).append(copy.deepcopy(project))
        restored = history.pop()
        self._projects[project_id] = restored
        return copy.deepcopy(restored)

    def redo(self, project_id: str) -> Project:
        project = self._mutable_project(project_id)
        history = self._redo.setdefault(project_id, [])
        if not history:
            raise ForgeError("NOTHING_TO_REDO", "There is no project change to redo", recoverable=True)
        self._undo.setdefault(project_id, []).append(copy.deepcopy(project))
        restored = history.pop()
        self._projects[project_id] = restored
        return copy.deepcopy(restored)

    def checkpoint(self, project_id: str) -> dict[str, object]:
        """Capture project and undo state for an all-or-nothing agent run."""
        self._mutable_project(project_id)
        return {
            "project": copy.deepcopy(self._projects[project_id]),
            "undo": copy.deepcopy(self._undo.get(project_id, [])),
            "redo": copy.deepcopy(self._redo.get(project_id, [])),
        }

    def restore(self, project_id: str, checkpoint: dict[str, object]) -> Project:
        project = checkpoint.get("project")
        undo = checkpoint.get("undo")
        redo = checkpoint.get("redo")
        if not isinstance(project, Project) or not isinstance(undo, list) or not isinstance(redo, list):
            raise ForgeError("INVALID_COMMAND", "Invalid project checkpoint", recoverable=False)
        self._projects[project_id] = copy.deepcopy(project)
        self._undo[project_id] = copy.deepcopy(undo)
        self._redo[project_id] = copy.deepcopy(redo)
        return copy.deepcopy(project)

    def save(self, project_id: str) -> Path:
        project = self._mutable_project(project_id)
        target_dir = self.workspace / project.id
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{self._safe_filename(project.name)}.forge3d"
        manifest = {
            "format": "forge3d",
            "format_version": project.format_version,
            "project_id": project.id,
            "created_at": project.created_at.isoformat(),
        }
        descriptor, temporary_name = tempfile.mkstemp(suffix=".forge3d", dir=target_dir)
        os.close(descriptor)
        try:
            with zipfile.ZipFile(temporary_name, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("manifest.json", json.dumps(manifest, indent=2))
                archive.writestr("scene.json", project.model_dump_json(indent=2))
            os.replace(temporary_name, target)
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)
        return target

    def load(self, archive_path: str) -> Project:
        """Load a native archive without extracting untrusted entries to disk."""
        path = Path(archive_path).expanduser().resolve()
        if path.suffix.lower() != ".forge3d" or not path.is_file():
            raise ForgeError("PROJECT_CORRUPTED", "A readable .forge3d archive is required", recoverable=False)
        try:
            with zipfile.ZipFile(path) as archive:
                names = set(archive.namelist())
                if not {"manifest.json", "scene.json"}.issubset(names):
                    raise ForgeError("PROJECT_CORRUPTED", "Project archive is missing required files", recoverable=False)
                for member in archive.infolist():
                    if member.filename.startswith(("/", "\\")) or ".." in Path(member.filename).parts:
                        raise ForgeError("PROJECT_CORRUPTED", "Project archive contains an unsafe path", recoverable=False)
                    if member.file_size > 64 * 1024 * 1024:
                        raise ForgeError("RESOURCE_LIMIT_EXCEEDED", "Project archive member is too large", recoverable=False)
                manifest = json.loads(archive.read("manifest.json"))
                if manifest.get("format") != "forge3d" or manifest.get("format_version") != 1:
                    raise ForgeError("PROJECT_CORRUPTED", "Unsupported Forge3D project format", recoverable=False)
                project = Project.model_validate_json(archive.read("scene.json"))
        except ForgeError:
            raise
        except (OSError, zipfile.BadZipFile, json.JSONDecodeError, ValueError) as error:
            raise ForgeError("PROJECT_CORRUPTED", "Could not read the Forge3D project archive", recoverable=False) from error
        self._projects[project.id] = project
        self._undo[project.id] = []
        self._redo[project.id] = []
        return copy.deepcopy(project)

    def _mutable_project(self, project_id: str) -> Project:
        project = self._projects.get(project_id)
        if not project:
            raise ForgeError("PROJECT_NOT_FOUND", f"Project {project_id} was not found", recoverable=False)
        return project

    @staticmethod
    def _component(project: Project, component_id: str) -> Component:
        component = project.components.get(component_id)
        if not component:
            raise ForgeError("COMPONENT_NOT_FOUND", f"Component {component_id} was not found", component_id)
        return component

    def _editable_component(self, project: Project, component_id: str, expected_revision: int) -> Component:
        component = self._component(project, component_id)
        if component.revision != expected_revision:
            raise ForgeError(
                "REVISION_CONFLICT",
                "Component changed since it was last read. Refresh and try again.",
                component_id,
                details={"current_revision": component.revision},
            )
        if component.locked:
            raise ForgeError("COMPONENT_LOCKED", "Unlock the component before editing it", component_id)
        return component

    @staticmethod
    def _modifier(component: Component, modifier_id: str) -> tuple[int, Modifier]:
        for index, modifier in enumerate(component.modifiers):
            if modifier.id == modifier_id:
                return index, modifier
        raise ForgeError("MODIFIER_NOT_FOUND", f"Modifier {modifier_id} was not found", component.id)

    @staticmethod
    def _safe_filename(value: str) -> str:
        safe = "".join(char if char.isalnum() or char in "-_" else "_" for char in value).strip("_")
        return safe[:80] or "project"

    @staticmethod
    def _touch(project: Project) -> None:
        project.revision += 1
        project.updated_at = datetime.now(timezone.utc)

    def _record(self, project: Project) -> None:
        history = self._undo.setdefault(project.id, [])
        history.append(copy.deepcopy(project))
        if len(history) > 100:
            history.pop(0)
        self._redo.setdefault(project.id, []).clear()

    @staticmethod
    def _touch_component(project: Project, component: Component) -> None:
        component.revision += 1
        component.updated_at = datetime.now(timezone.utc)
        ProjectStore._touch(project)
