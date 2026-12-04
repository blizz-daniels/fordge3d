"""Shared, Blender-independent rig recipe for the component humanoid."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Joint:
    name: str
    parent: str | None
    anchor: str
    features: tuple[str, ...]


JOINTS = (
    Joint("pelvis", None, "pelvis", ("pelvis",)),
    Joint("spine", "pelvis", "torso", ("torso", "shirt", "neck")),
    Joint("head", "spine", "head", ("head", "nose", "left_eye", "right_eye", "hair")),
    Joint("arm.L", "spine", "left_upper_arm", ("left_upper_arm", "left_hand")),
    Joint("arm.R", "spine", "right_upper_arm", ("right_upper_arm", "right_hand")),
    Joint("leg.L", "pelvis", "left_leg", ("left_leg", "left_trousers")),
    Joint("leg.R", "pelvis", "right_leg", ("right_leg", "right_trousers")),
    Joint("foot.L", "leg.L", "left_foot", ("left_foot", "left_boot")),
    Joint("foot.R", "leg.R", "right_foot", ("right_foot", "right_boot")),
)

REQUIRED_ANCHORS = frozenset(joint.anchor for joint in JOINTS)
