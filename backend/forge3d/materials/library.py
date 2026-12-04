from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from forge3d.core.project_store import ProjectStore
from forge3d.errors import ForgeError
from forge3d.models import Component, Material, UpdateComponentRequest


class SaveMaterialRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)


PRESETS: dict[str, dict[str, Any]] = {
    "pbr.polished_bronze": {
        "id": "pbr.polished_bronze",
        "name": "Polished Bronze",
        "description": "High-metallic bronze with a light protective coat.",
        "material": {"base_color": [0.55, 0.22, 0.055, 1.0], "metallic": 0.9, "roughness": 0.23, "clearcoat": 0.32, "clearcoat_roughness": 0.16},
    },
    "pbr.obsidian": {
        "id": "pbr.obsidian",
        "name": "Obsidian",
        "description": "Dark reflective volcanic glass.",
        "material": {"base_color": [0.018, 0.022, 0.045, 1.0], "metallic": 0.28, "roughness": 0.13, "clearcoat": 0.72, "clearcoat_roughness": 0.08},
    },
    "pbr.glowing_ember": {
        "id": "pbr.glowing_ember",
        "name": "Glowing Ember",
        "description": "Emissive orange ceramic for magical or powered details.",
        "material": {"base_color": [0.28, 0.035, 0.005, 1.0], "metallic": 0.05, "roughness": 0.38, "emissive_color": [1.0, 0.08, 0.002, 1.0], "emissive_strength": 3.5},
    },
    "pbr.woven_cloth": {
        "id": "pbr.woven_cloth",
        "name": "Woven Cloth",
        "description": "Non-metallic high-roughness blue textile base.",
        "material": {"base_color": [0.055, 0.16, 0.43, 1.0], "metallic": 0.0, "roughness": 0.82},
    },
}


class MaterialLibrary:
    def __init__(self, workspace: Path) -> None:
        self.path = workspace / "material-library.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._saved = self._read()

    def list_materials(self) -> list[dict[str, Any]]:
        built_in = [{"id": data["id"], "name": data["name"], "description": data["description"], "type": "preset"} for data in PRESETS.values()]
        saved = [{"id": material_id, "name": item["name"], "description": "Saved reusable PBR material.", "type": "saved"} for material_id, item in self._saved.items()]
        return built_in + saved

    def resolve(self, material_id: str) -> Material:
        if material_id in PRESETS:
            return Material.model_validate(PRESETS[material_id]["material"])
        saved = self._saved.get(material_id)
        if not saved:
            raise ForgeError("MATERIAL_NOT_FOUND", f"Material {material_id} was not found", recoverable=False)
        return Material.model_validate(saved["material"])

    def apply(self, project_id: str, component_id: str, material_id: str, store: ProjectStore) -> Component:
        component = store.get(project_id).components.get(component_id)
        if not component:
            raise ForgeError("COMPONENT_NOT_FOUND", f"Component {component_id} was not found", component_id)
        return store.update_component(project_id, component_id, UpdateComponentRequest(expected_revision=component.revision, material=self.resolve(material_id)))

    def save(self, material: Material, name: str) -> dict[str, Any]:
        material_id = f"material.{uuid4()}"
        self._saved[material_id] = {"name": name, "material": material.model_dump(mode="json")}
        self._write()
        return {"id": material_id, "name": name, "description": "Saved reusable PBR material.", "type": "saved"}

    @staticmethod
    def surface_report(component: Component) -> dict[str, Any]:
        primitive = component.primitive
        triangles = {
            "cube": 12,
            "uv_sphere": primitive.segments * max(2, primitive.rings - 1) * 2,
            "cylinder": primitive.segments * 4,
            "cone": primitive.segments * 2,
            "torus": primitive.segments * primitive.rings * 2,
        }[primitive.kind]
        return {
            "component_id": component.id,
            "primitive": primitive.kind,
            "uv": {"available": True, "source": "deterministic primitive UV generation", "overlap_analysis": "not yet implemented"},
            "estimated_triangles": triangles,
            "pbr": {"metallic": component.material.metallic, "roughness": component.material.roughness, "emissive_strength": component.material.emissive_strength, "clearcoat": component.material.clearcoat},
        }

    def _read(self) -> dict[str, dict[str, Any]]:
        if not self.path.is_file():
            return {}
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self) -> None:
        descriptor, temporary_name = tempfile.mkstemp(suffix=".json", dir=self.path.parent)
        os.close(descriptor)
        try:
            Path(temporary_name).write_text(json.dumps(self._saved, indent=2), encoding="utf-8")
            os.replace(temporary_name, self.path)
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)
