from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from forge3d.agents.service import CommandService
from forge3d.core.project_store import ProjectStore
from forge3d.errors import ForgeError
from forge3d.models import Component, CreateComponentRequest, CreateModifierRequest


Variant = Literal["standard", "bronze", "obsidian"]


class InstantiateAssetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: Variant = "standard"
    position: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0], min_length=3, max_length=3)


class SaveComponentAssetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)


TEMPLATES = {
    "template.fantasy_sword": {
        "id": "template.fantasy_sword",
        "name": "Fantasy Sword",
        "description": "Blade, guard, grip and pommel as separate editable components.",
        "prompt": "Create a fantasy sword",
        "variants": ["standard", "bronze", "obsidian"],
    },
    "template.modular_tower": {
        "id": "template.modular_tower",
        "name": "Modular Tower",
        "description": "Reusable square tower base and separate roof.",
        "prompt": "Create a modular tower",
        "variants": ["standard", "bronze", "obsidian"],
    },
}


class AssetLibrary:
    """Persistent user component recipes plus curated deterministic templates."""

    def __init__(self, workspace: Path) -> None:
        self.path = workspace / "asset-library.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._assets: dict[str, dict[str, Any]] = self._read()

    def list_assets(self) -> list[dict[str, Any]]:
        templates = [{key: value for key, value in template.items() if key != "prompt"} | {"type": "template"} for template in TEMPLATES.values()]
        components = [
            {"id": asset_id, "name": value["name"], "description": "Saved editable component recipe.", "variants": ["standard"], "type": "component"}
            for asset_id, value in self._assets.items()
        ]
        return templates + components

    def save_component(self, project_id: str, component: Component, name: str) -> dict[str, Any]:
        asset_id = f"component.{uuid4()}"
        recipe = component.model_dump(mode="json")
        recipe["id"] = "asset-source"
        recipe["parent_id"] = None
        recipe["children_ids"] = []
        self._assets[asset_id] = {"name": name, "source_project_id": project_id, "component": recipe}
        self._write()
        return {"id": asset_id, "name": name, "description": "Saved editable component recipe.", "variants": ["standard"], "type": "component"}

    def instantiate(self, project_id: str, asset_id: str, request: InstantiateAssetRequest, store: ProjectStore, commands: CommandService) -> dict[str, Any]:
        if asset_id in TEMPLATES:
            return self._instantiate_template(project_id, TEMPLATES[asset_id], request, commands)
        saved = self._assets.get(asset_id)
        if not saved:
            raise ForgeError("ASSET_NOT_FOUND", f"Asset {asset_id} was not found", recoverable=False)
        return self._instantiate_component(project_id, saved, request, store)

    def _instantiate_template(self, project_id: str, template: dict[str, Any], request: InstantiateAssetRequest, commands: CommandService) -> dict[str, Any]:
        plan = copy.deepcopy(commands.plan_prompt(template["prompt"]))
        for command in plan.commands:
            transform = command.arguments.setdefault("transform", {})
            original = transform.get("position", [0.0, 0.0, 0.0])
            transform["position"] = [float(original[index]) + float(request.position[index]) for index in range(3)]
            command.arguments["material"] = self._variant_material(command.arguments.get("material", {}), request.variant)
        plan.summary = f"Instantiate {template['name']} ({request.variant} variant)."
        result = commands.run_plan(project_id, plan)
        return {"asset": {key: value for key, value in template.items() if key != "prompt"}, "created_component_ids": [entry["result"]["component_id"] for entry in result["completed"]], "project": result["project"]}

    def _instantiate_component(self, project_id: str, saved: dict[str, Any], request: InstantiateAssetRequest, store: ProjectStore) -> dict[str, Any]:
        source = Component.model_validate(saved["component"])
        transform = source.transform.model_copy(deep=True)
        transform.position = [transform.position[index] + float(request.position[index]) for index in range(3)]
        component = store.create_component(
            project_id,
            CreateComponentRequest(
                name=saved["name"],
                semantic_type=source.semantic_type,
                primitive=source.primitive,
                transform=transform,
                material=source.material,
            ),
        )
        for modifier in source.modifiers:
            component = store.add_modifier(
                project_id,
                component.id,
                CreateModifierRequest(expected_revision=component.revision, **modifier.model_dump(exclude={"id"})),
            )
        return {"asset": {"id": "component", "name": saved["name"]}, "created_component_ids": [component.id], "project": store.get(project_id)}

    @staticmethod
    def _variant_material(material: dict[str, Any], variant: Variant) -> dict[str, Any]:
        result = {"base_color": [0.47, 0.62, 0.95, 1.0], "metallic": 0.0, "roughness": 0.45} | material
        if variant == "bronze":
            return result | {"base_color": [0.56, 0.24, 0.07, 1.0], "metallic": 0.82, "roughness": 0.3}
        if variant == "obsidian":
            return result | {"base_color": [0.025, 0.03, 0.05, 1.0], "metallic": 0.35, "roughness": 0.2}
        return result

    def _read(self) -> dict[str, dict[str, Any]]:
        if not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self) -> None:
        descriptor, temporary_name = tempfile.mkstemp(suffix=".json", dir=self.path.parent)
        os.close(descriptor)
        try:
            Path(temporary_name).write_text(json.dumps(self._assets, indent=2), encoding="utf-8")
            os.replace(temporary_name, self.path)
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)
