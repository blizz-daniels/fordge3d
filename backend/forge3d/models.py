from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from forge3d.rigging import REQUIRED_ANCHORS

PrimitiveKind = Literal["cube", "uv_sphere", "cylinder", "cone", "torus"]
ModifierKind = Literal["mirror", "array", "bevel", "solidify"]
Axis = Literal["x", "y", "z"]
Number3 = Annotated[list[float], Field(min_length=3, max_length=3)]
Color4 = Annotated[list[float], Field(min_length=4, max_length=4)]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Transform(BaseModel):
    model_config = ConfigDict(extra="forbid")

    position: Number3 = [0.0, 0.0, 0.0]
    rotation_degrees: Number3 = [0.0, 0.0, 0.0]
    scale: Number3 = [1.0, 1.0, 1.0]

    @field_validator("position", "rotation_degrees", "scale")
    @classmethod
    def finite_values(cls, values: list[float]) -> list[float]:
        for value in values:
            if not isinstance(value, (int, float)) or value != value or abs(value) == float("inf"):
                raise ValueError("transform values must be finite numbers")
        return [float(value) for value in values]

    @field_validator("scale")
    @classmethod
    def positive_scale(cls, values: list[float]) -> list[float]:
        if any(value <= 0.00001 for value in values):
            raise ValueError("scale values must be greater than zero")
        return values


class Material(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_color: Color4 = [0.47, 0.62, 0.95, 1.0]
    metallic: float = Field(default=0.0, ge=0.0, le=1.0)
    roughness: float = Field(default=0.45, ge=0.0, le=1.0)
    emissive_color: Color4 = [0.0, 0.0, 0.0, 1.0]
    emissive_strength: float = Field(default=0.0, ge=0.0, le=20.0)
    clearcoat: float = Field(default=0.0, ge=0.0, le=1.0)
    clearcoat_roughness: float = Field(default=0.0, ge=0.0, le=1.0)

    @field_validator("base_color", "emissive_color")
    @classmethod
    def colour_range(cls, values: list[float]) -> list[float]:
        if any(value < 0.0 or value > 1.0 for value in values):
            raise ValueError("base_color channels must be in the range 0..1")
        return [float(value) for value in values]


class CharacterDNA(BaseModel):
    """Versioned, reusable identity and proportion parameters for a generated character."""

    model_config = ConfigDict(extra="forbid")

    version: int = 1
    height: float = Field(default=1.72, gt=0.6, le=4.0)
    body_build: Literal["slim", "average", "strong"] = "average"
    head_ratio: float = Field(default=7.4, ge=4.0, le=10.0)
    shoulder_width: float = Field(default=0.42, gt=0.15, le=1.5)
    skin_color: Color4 = [0.62, 0.36, 0.23, 1.0]
    hair_color: Color4 = [0.07, 0.025, 0.012, 1.0]
    outfit_color: Color4 = [0.12, 0.26, 0.56, 1.0]
    nose_projection: float = Field(default=0.09, gt=0.01, le=0.35)

    @field_validator("skin_color", "hair_color", "outfit_color")
    @classmethod
    def character_colour_range(cls, values: list[float]) -> list[float]:
        if any(value < 0.0 or value > 1.0 for value in values):
            raise ValueError("character colour channels must be in the range 0..1")
        return [float(value) for value in values]


class CharacterRig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    clip: Literal["idle", "step"] = "step"


class UpdateCharacterRigRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=0)
    rig: CharacterRig | None


class CharacterRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(min_length=1, max_length=120)
    dna: CharacterDNA
    feature_components: dict[str, str] = Field(default_factory=dict)
    rig: CharacterRig | None = None
    revision: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class PrimitiveRecipe(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: PrimitiveKind
    dimensions: Number3 = [1.0, 1.0, 1.0]
    segments: int = Field(default=32, ge=3, le=256)
    rings: int = Field(default=16, ge=3, le=256)
    major_radius: float = Field(default=0.75, gt=0.001, le=1000.0)
    minor_radius: float = Field(default=0.25, gt=0.001, le=1000.0)

    @field_validator("dimensions")
    @classmethod
    def positive_dimensions(cls, values: list[float]) -> list[float]:
        if any(value <= 0 or value > 10000 for value in values):
            raise ValueError("dimensions must be greater than 0 and no more than 10000 metres")
        return [float(value) for value in values]


class Modifier(BaseModel):
    """A deterministic non-destructive operation applied in declared stack order."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    kind: ModifierKind
    enabled: bool = True
    axis: Axis = "x"
    count: int = Field(default=2, ge=2, le=128)
    offset: Number3 = [1.2, 0.0, 0.0]
    width: float = Field(default=0.03, gt=0.0, le=100.0)
    segments: int = Field(default=2, ge=1, le=16)
    thickness: float = Field(default=0.03, gt=0.0, le=100.0)

    @field_validator("offset")
    @classmethod
    def finite_offset(cls, values: list[float]) -> list[float]:
        if any(not isinstance(value, (int, float)) or value != value or abs(value) == float("inf") for value in values):
            raise ValueError("modifier offset values must be finite")
        return [float(value) for value in values]


class Component(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(min_length=1, max_length=120)
    semantic_type: str = Field(default="geometry.primitive", min_length=1, max_length=160)
    parent_id: str | None = None
    children_ids: list[str] = Field(default_factory=list)
    primitive: PrimitiveRecipe
    transform: Transform = Field(default_factory=Transform)
    material: Material = Field(default_factory=Material)
    modifiers: list[Modifier] = Field(default_factory=list)
    visible: bool = True
    locked: bool = False
    revision: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Project(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(min_length=1, max_length=120)
    format_version: int = 1
    revision: int = Field(default=0, ge=0)
    components: dict[str, Component] = Field(default_factory=dict)
    characters: dict[str, CharacterRecord] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_graph(self) -> "Project":
        for component_id, component in self.components.items():
            if component.id != component_id:
                raise ValueError("component map key must match component id")
            if component.parent_id and component.parent_id not in self.components:
                raise ValueError(f"parent {component.parent_id} does not exist")
            if component_id in component.children_ids:
                raise ValueError("component cannot be its own child")
            for child_id in component.children_ids:
                child = self.components.get(child_id)
                if not child or child.parent_id != component_id:
                    raise ValueError("children list is inconsistent with parent reference")
            visited: set[str] = set()
            ancestor_id = component.parent_id
            while ancestor_id:
                if ancestor_id == component_id or ancestor_id in visited:
                    raise ValueError("scene graph contains a parent cycle")
                visited.add(ancestor_id)
                ancestor = self.components.get(ancestor_id)
                ancestor_id = ancestor.parent_id if ancestor else None
        for character_id, character in self.characters.items():
            if character.id != character_id:
                raise ValueError("character map key must match character id")
            for feature, component_id in character.feature_components.items():
                if component_id not in self.components:
                    raise ValueError(f"character feature {feature} references a missing component")
            if character.rig is not None and not REQUIRED_ANCHORS.issubset(character.feature_components):
                raise ValueError("rig is missing required humanoid anchors")
        return self


class CreateProjectRequest(BaseModel):
    name: str = Field(default="Untitled Forge3D project", min_length=1, max_length=120)


class CreateComponentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    semantic_type: str = Field(default="geometry.primitive", min_length=1, max_length=160)
    parent_id: str | None = None
    primitive: PrimitiveRecipe
    transform: Transform = Field(default_factory=Transform)
    material: Material = Field(default_factory=Material)


class UpdateComponentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=0)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    primitive: PrimitiveRecipe | None = None
    transform: Transform | None = None
    material: Material | None = None
    visible: bool | None = None
    locked: bool | None = None


class DeleteComponentRequest(BaseModel):
    expected_revision: int = Field(ge=0)


class CreateModifierRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=0)
    kind: ModifierKind
    enabled: bool = True
    axis: Axis = "x"
    count: int = Field(default=2, ge=2, le=128)
    offset: Number3 = [1.2, 0.0, 0.0]
    width: float = Field(default=0.03, gt=0.0, le=100.0)
    segments: int = Field(default=2, ge=1, le=16)
    thickness: float = Field(default=0.03, gt=0.0, le=100.0)


class UpdateModifierRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=0)
    enabled: bool | None = None
    axis: Axis | None = None
    count: int | None = Field(default=None, ge=2, le=128)
    offset: Number3 | None = None
    width: float | None = Field(default=None, gt=0.0, le=100.0)
    segments: int | None = Field(default=None, ge=1, le=16)
    thickness: float | None = Field(default=None, gt=0.0, le=100.0)


class DeleteModifierRequest(BaseModel):
    expected_revision: int = Field(ge=0)


class ReorderModifierRequest(BaseModel):
    expected_revision: int = Field(ge=0)
    target_index: int = Field(ge=0, le=63)


class OpenProjectRequest(BaseModel):
    archive_path: str = Field(min_length=1, max_length=4096)


class CreateCharacterRequest(BaseModel):
    name: str = Field(default="Stylized Humanoid", min_length=1, max_length=120)
    dna: CharacterDNA = Field(default_factory=CharacterDNA)


class UpdateNoseRequest(BaseModel):
    projection: float = Field(gt=0.01, le=0.35)

