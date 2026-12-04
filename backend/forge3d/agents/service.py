from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from forge3d.agents.schemas import AgentCommand, AgentPlan
from forge3d.core.project_store import ProjectStore
from forge3d.errors import ForgeError
from forge3d.models import (
    CreateComponentRequest,
    CreateModifierRequest,
    DeleteComponentRequest,
    Material,
    PrimitiveRecipe,
    Transform,
    UpdateComponentRequest,
)


class CreatePrimitiveArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    primitive: PrimitiveRecipe
    semantic_type: str = "geometry.primitive"
    parent_id: str | None = None
    transform: Transform = Field(default_factory=Transform)
    material: Material = Field(default_factory=Material)


class UpdateTransformArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component_id: str
    position: list[float] | None = None
    rotation_degrees: list[float] | None = None
    scale: list[float] | None = None
    expected_revision: int | None = Field(default=None, ge=0)


class SetLockArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component_id: str
    locked: bool
    expected_revision: int | None = Field(default=None, ge=0)


class AddModifierArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component_id: str
    kind: str
    enabled: bool = True
    axis: str = "x"
    count: int = 2
    offset: list[float] = [1.2, 0.0, 0.0]
    width: float = 0.03
    segments: int = 2
    thickness: float = 0.03
    expected_revision: int | None = Field(default=None, ge=0)


class DeleteComponentArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component_id: str
    expected_revision: int | None = Field(default=None, ge=0)


CAPABILITIES: list[dict[str, Any]] = [
    {
        "name": "create_primitive",
        "description": "Create one independently editable primitive component.",
        "arguments": {"name": "string", "primitive": "PrimitiveRecipe", "transform": "Transform?", "material": "Material?"},
    },
    {
        "name": "update_transform",
        "description": "Change an existing component transform without modifying unrelated components.",
        "arguments": {"component_id": "UUID", "position": "[x,y,z]?", "rotation_degrees": "[x,y,z]?", "scale": "[x,y,z]?", "expected_revision": "integer?"},
    },
    {
        "name": "set_component_lock",
        "description": "Lock or unlock one component before subsequent operations.",
        "arguments": {"component_id": "UUID", "locked": "boolean", "expected_revision": "integer?"},
    },
    {
        "name": "add_modifier",
        "description": "Append a non-destructive Mirror, Array, Bevel or Solidify operation.",
        "arguments": {"component_id": "UUID", "kind": "mirror|array|bevel|solidify", "expected_revision": "integer?"},
    },
    {
        "name": "delete_component",
        "description": "Delete an unlocked component and its unlocked descendants.",
        "arguments": {"component_id": "UUID", "expected_revision": "integer?"},
    },
]


class CommandService:
    def __init__(self, store: ProjectStore) -> None:
        self.store = store

    def capabilities(self) -> list[dict[str, Any]]:
        return CAPABILITIES

    def execute(self, project_id: str, command: AgentCommand) -> dict[str, Any]:
        try:
            handler = getattr(self, f"_execute_{command.name}")
        except AttributeError as error:
            raise ForgeError("INVALID_COMMAND", f"Unsupported modelling command: {command.name}") from error
        result = handler(project_id, command.arguments)
        return {"command_id": command.id, "name": command.name, "status": "success", "result": result}

    def run_plan(self, project_id: str, plan: AgentPlan) -> dict[str, Any]:
        checkpoint = self.store.checkpoint(project_id)
        completed: list[dict[str, Any]] = []
        try:
            for command in plan.commands:
                completed.append(self.execute(project_id, command))
        except ForgeError as error:
            self.store.restore(project_id, checkpoint)
            raise ForgeError(
                "AGENT_RUN_FAILED",
                f"Plan rolled back after {len(completed)} completed command(s): {error.message}",
                error.component_id,
                details={"failed_command": command.id, "cause": error.code},
            ) from error
        return {"plan": plan, "completed": completed, "project": self.store.get(project_id)}

    def plan_prompt(self, prompt: str) -> AgentPlan:
        normalized = prompt.casefold()
        if "sword" in normalized:
            return AgentPlan(
                summary="Construct a four-part editable fantasy sword assembly.",
                assumptions=["The requested sword is a simple stylized starting asset.", "Each named part remains a separate editable component."],
                commands=[
                    AgentCommand(name="create_primitive", arguments={"name": "Sword Blade", "semantic_type": "weapon.sword.blade", "primitive": {"kind": "cube", "dimensions": [0.12, 1.5, 0.04]}, "transform": {"position": [0, 0.92, 0]}, "material": {"base_color": [0.48, 0.55, 0.68, 1], "metallic": 0.88, "roughness": 0.25}}),
                    AgentCommand(name="create_primitive", arguments={"name": "Sword Guard", "semantic_type": "weapon.sword.guard", "primitive": {"kind": "cube", "dimensions": [0.8, 0.09, 0.13]}, "transform": {"position": [0, 0.16, 0]}, "material": {"base_color": [0.72, 0.42, 0.12, 1], "metallic": 0.75, "roughness": 0.28}}),
                    AgentCommand(name="create_primitive", arguments={"name": "Sword Grip", "semantic_type": "weapon.sword.grip", "primitive": {"kind": "cylinder", "dimensions": [0.13, 0.58, 0.13]}, "transform": {"position": [0, -0.18, 0]}, "material": {"base_color": [0.12, 0.055, 0.025, 1], "metallic": 0, "roughness": 0.72}}),
                    AgentCommand(name="create_primitive", arguments={"name": "Sword Pommel", "semantic_type": "weapon.sword.pommel", "primitive": {"kind": "uv_sphere", "dimensions": [0.22, 0.22, 0.22]}, "transform": {"position": [0, -0.51, 0]}, "material": {"base_color": [0.72, 0.42, 0.12, 1], "metallic": 0.75, "roughness": 0.28}}),
                ],
            )
        if "tower" in normalized:
            return AgentPlan(
                summary="Construct a simple modular tower from editable components.",
                assumptions=["The tower uses a square base and a separate conical roof."],
                commands=[
                    AgentCommand(name="create_primitive", arguments={"name": "Tower Base", "semantic_type": "building.tower.base", "primitive": {"kind": "cube", "dimensions": [2, 2.8, 2]}, "transform": {"position": [0, 1.4, 0]}, "material": {"base_color": [0.38, 0.4, 0.45, 1], "metallic": 0, "roughness": 0.82}}),
                    AgentCommand(name="create_primitive", arguments={"name": "Tower Roof", "semantic_type": "building.tower.roof", "primitive": {"kind": "cone", "dimensions": [2.35, 1.3, 2.35]}, "transform": {"position": [0, 3.45, 0]}, "material": {"base_color": [0.32, 0.11, 0.07, 1], "metallic": 0, "roughness": 0.62}}),
                ],
            )
        raise ForgeError(
            "PROVIDER_UNAVAILABLE",
            "The local planner currently supports explicit plans and the built-in sword or tower prompts. Connect an AI provider adapter for open-ended interpretation.",
        )

    def _revision(self, project_id: str, component_id: str, supplied: int | None) -> int:
        if supplied is not None:
            return supplied
        component = self.store.get(project_id).components.get(component_id)
        if not component:
            raise ForgeError("COMPONENT_NOT_FOUND", "Component was not found", component_id)
        return component.revision

    def _execute_create_primitive(self, project_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        values = CreatePrimitiveArguments.model_validate(arguments)
        component = self.store.create_component(project_id, CreateComponentRequest(**values.model_dump()))
        return {"component_id": component.id, "revision": component.revision}

    def _execute_update_transform(self, project_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        values = UpdateTransformArguments.model_validate(arguments)
        current = self.store.get(project_id).components.get(values.component_id)
        if not current:
            raise ForgeError("COMPONENT_NOT_FOUND", "Component was not found", values.component_id)
        merged = current.transform.model_dump()
        for name in ("position", "rotation_degrees", "scale"):
            candidate = getattr(values, name)
            if candidate is not None:
                merged[name] = candidate
        component = self.store.update_component(project_id, values.component_id, UpdateComponentRequest(expected_revision=self._revision(project_id, values.component_id, values.expected_revision), transform=Transform.model_validate(merged)))
        return {"component_id": component.id, "revision": component.revision}

    def _execute_set_component_lock(self, project_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        values = SetLockArguments.model_validate(arguments)
        component = self.store.update_component(project_id, values.component_id, UpdateComponentRequest(expected_revision=self._revision(project_id, values.component_id, values.expected_revision), locked=values.locked))
        return {"component_id": component.id, "locked": component.locked, "revision": component.revision}

    def _execute_add_modifier(self, project_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        values = AddModifierArguments.model_validate(arguments)
        component = self.store.add_modifier(project_id, values.component_id, CreateModifierRequest(expected_revision=self._revision(project_id, values.component_id, values.expected_revision), **values.model_dump(exclude={"component_id", "expected_revision"})))
        return {"component_id": component.id, "modifier_id": component.modifiers[-1].id, "revision": component.revision}

    def _execute_delete_component(self, project_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        values = DeleteComponentArguments.model_validate(arguments)
        deleted = self.store.delete_component(project_id, values.component_id, DeleteComponentRequest(expected_revision=self._revision(project_id, values.component_id, values.expected_revision)))
        return {"deleted": deleted}
