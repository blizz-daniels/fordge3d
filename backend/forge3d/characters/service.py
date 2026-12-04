from __future__ import annotations

from dataclasses import dataclass

from forge3d.core.project_store import ProjectStore
from forge3d.errors import ForgeError
from forge3d.models import CharacterDNA, CharacterRecord, CreateCharacterRequest, CreateComponentRequest, Material, PrimitiveRecipe, Transform, UpdateComponentRequest


@dataclass(frozen=True)
class Part:
    feature: str
    name: str
    semantic_type: str
    primitive: PrimitiveRecipe
    transform: Transform
    material: Material


class CharacterService:
    """Builds a component-based stylized humanoid from explicit Character DNA."""

    def __init__(self, store: ProjectStore) -> None:
        self.store = store

    def create(self, project_id: str, request: CreateCharacterRequest) -> dict:
        checkpoint = self.store.checkpoint(project_id)
        try:
            parts = self._parts(request.dna)
            feature_components: dict[str, str] = {}
            for part in parts:
                component = self.store.create_component(
                    project_id,
                    CreateComponentRequest(
                        name=f"{request.name} · {part.name}",
                        semantic_type=part.semantic_type,
                        primitive=part.primitive,
                        transform=part.transform,
                        material=part.material,
                    ),
                )
                feature_components[part.feature] = component.id
            record = self.store.register_character(project_id, CharacterRecord(name=request.name, dna=request.dna, feature_components=feature_components))
        except ForgeError:
            self.store.restore(project_id, checkpoint)
            raise
        return {"character": record, "project": self.store.get(project_id)}

    def update_nose_projection(self, project_id: str, character_id: str, projection: float) -> dict:
        checkpoint = self.store.checkpoint(project_id)
        try:
            project = self.store.get(project_id)
            character = project.characters.get(character_id)
            if not character:
                raise ForgeError("CHARACTER_NOT_FOUND", f"Character {character_id} was not found", recoverable=False)
            nose_id = character.feature_components.get("nose")
            nose = project.components.get(nose_id or "")
            if not nose:
                raise ForgeError("COMPONENT_NOT_FOUND", "Character nose component was not found", nose_id)
            primitive = nose.primitive.model_copy(deep=True)
            primitive.dimensions[2] = projection
            updated_nose = self.store.update_component(project_id, nose.id, UpdateComponentRequest(expected_revision=nose.revision, primitive=primitive))
            dna = character.dna.model_copy(deep=True)
            dna.nose_projection = projection
            updated_character = self.store.update_character_dna(project_id, character_id, dna)
        except ForgeError:
            self.store.restore(project_id, checkpoint)
            raise
        return {"character": updated_character, "component": updated_nose, "project": self.store.get(project_id)}

    @staticmethod
    def _parts(dna: CharacterDNA) -> list[Part]:
        height = dna.height
        build = {"slim": 0.86, "average": 1.0, "strong": 1.16}[dna.body_build]
        head_height = height / dna.head_ratio
        head_width = head_height * 0.78
        head_depth = head_height * 0.72
        leg_height = height * 0.42
        pelvis_height = height * 0.12
        torso_height = height * 0.27
        torso_width = dna.shoulder_width * build
        torso_depth = torso_width * 0.46
        torso_y = leg_height + pelvis_height + torso_height / 2
        neck_height = height * 0.06
        head_y = height - head_height * 0.57
        arm_length = height * 0.30
        leg_width = torso_width * 0.22
        skin = Material(base_color=dna.skin_color, metallic=0.0, roughness=0.62)
        hair = Material(base_color=dna.hair_color, metallic=0.0, roughness=0.74)
        outfit = Material(base_color=dna.outfit_color, metallic=0.0, roughness=0.58)
        boot = Material(base_color=[0.045, 0.035, 0.03, 1.0], metallic=0.0, roughness=0.68)

        def cube(feature: str, name: str, semantic: str, dimensions: list[float], position: list[float], material: Material) -> Part:
            return Part(feature, name, semantic, PrimitiveRecipe(kind="cube", dimensions=dimensions), Transform(position=position), material)

        def sphere(feature: str, name: str, semantic: str, dimensions: list[float], position: list[float], material: Material) -> Part:
            return Part(feature, name, semantic, PrimitiveRecipe(kind="uv_sphere", dimensions=dimensions, segments=32, rings=16), Transform(position=position), material)

        def cylinder(feature: str, name: str, semantic: str, dimensions: list[float], position: list[float], material: Material, rotation: list[float] | None = None) -> Part:
            return Part(feature, name, semantic, PrimitiveRecipe(kind="cylinder", dimensions=dimensions, segments=24), Transform(position=position, rotation_degrees=rotation or [0.0, 0.0, 0.0]), material)

        shoulder_y = torso_y + torso_height * 0.35
        arm_x = torso_width * 0.62
        eye_y = head_y + head_height * 0.08
        eye_z = head_depth * 0.49
        parts = [
            cube("torso", "Torso", "character.body.torso", [torso_width, torso_height, torso_depth], [0, torso_y, 0], skin),
            cube("pelvis", "Pelvis", "character.body.pelvis", [torso_width * 0.78, pelvis_height, torso_depth * 0.85], [0, leg_height + pelvis_height / 2, 0], skin),
            cylinder("neck", "Neck", "character.body.neck", [head_width * 0.32, neck_height, head_width * 0.32], [0, head_y - head_height * 0.50, 0], skin),
            sphere("head", "Head", "character.head", [head_width, head_height, head_depth], [0, head_y, 0], skin),
            cube("nose", "Nose", "character.face.nose", [head_width * 0.16, head_height * 0.18, dna.nose_projection], [0, head_y, head_depth * 0.5 + dna.nose_projection / 2], skin),
            sphere("left_eye", "Left Eye", "character.face.eye.left", [head_width * 0.16, head_height * 0.14, head_width * 0.08], [-head_width * 0.21, eye_y, eye_z], Material(base_color=[0.88, 0.93, 1.0, 1.0], metallic=0.0, roughness=0.25)),
            sphere("right_eye", "Right Eye", "character.face.eye.right", [head_width * 0.16, head_height * 0.14, head_width * 0.08], [head_width * 0.21, eye_y, eye_z], Material(base_color=[0.88, 0.93, 1.0, 1.0], metallic=0.0, roughness=0.25)),
            sphere("hair", "Hair Cap", "character.hair.cap", [head_width * 1.08, head_height * 0.60, head_depth * 1.10], [0, head_y + head_height * 0.23, 0], hair),
            cylinder("left_upper_arm", "Left Upper Arm", "character.arm.left", [leg_width * 0.85, arm_length, leg_width * 0.85], [-arm_x, shoulder_y - arm_length * 0.48, 0], skin, [0, 0, 5]),
            cylinder("right_upper_arm", "Right Upper Arm", "character.arm.right", [leg_width * 0.85, arm_length, leg_width * 0.85], [arm_x, shoulder_y - arm_length * 0.48, 0], skin, [0, 0, -5]),
            sphere("left_hand", "Left Hand", "character.hand.left", [leg_width, leg_width * 1.12, leg_width], [-arm_x - 0.02, shoulder_y - arm_length, 0], skin),
            sphere("right_hand", "Right Hand", "character.hand.right", [leg_width, leg_width * 1.12, leg_width], [arm_x + 0.02, shoulder_y - arm_length, 0], skin),
            cylinder("left_leg", "Left Leg", "character.leg.left", [leg_width, leg_height, leg_width], [-leg_width * 0.62, leg_height / 2, 0], skin),
            cylinder("right_leg", "Right Leg", "character.leg.right", [leg_width, leg_height, leg_width], [leg_width * 0.62, leg_height / 2, 0], skin),
            cube("left_foot", "Left Foot", "character.foot.left", [leg_width * 1.25, height * 0.09, leg_width * 2.0], [-leg_width * 0.62, height * 0.045, leg_width * 0.35], skin),
            cube("right_foot", "Right Foot", "character.foot.right", [leg_width * 1.25, height * 0.09, leg_width * 2.0], [leg_width * 0.62, height * 0.045, leg_width * 0.35], skin),
            cube("shirt", "Shirt", "character.clothing.shirt", [torso_width * 1.04, torso_height * 1.03, torso_depth * 1.06], [0, torso_y, 0], outfit),
            cube("left_trousers", "Left Trousers", "character.clothing.trousers.left", [leg_width * 1.08, leg_height * 0.9, leg_width * 1.08], [-leg_width * 0.62, leg_height * 0.48, 0], outfit),
            cube("right_trousers", "Right Trousers", "character.clothing.trousers.right", [leg_width * 1.08, leg_height * 0.9, leg_width * 1.08], [leg_width * 0.62, leg_height * 0.48, 0], outfit),
            cube("left_boot", "Left Boot", "character.clothing.boot.left", [leg_width * 1.30, height * 0.12, leg_width * 2.08], [-leg_width * 0.62, height * 0.06, leg_width * 0.35], boot),
            cube("right_boot", "Right Boot", "character.clothing.boot.right", [leg_width * 1.30, height * 0.12, leg_width * 2.08], [leg_width * 0.62, height * 0.06, leg_width * 0.35], boot),
        ]
        return parts
