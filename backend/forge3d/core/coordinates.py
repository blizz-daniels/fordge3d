"""Explicit conversion between canonical Forge3D and Blender axes."""

from __future__ import annotations

from typing import Iterable


def forge_to_blender(vector: Iterable[float]) -> tuple[float, float, float]:
    """Convert Forge3D right-handed Y-up coordinates to Blender's Z-up basis."""
    x, y, z = vector
    return (float(x), -float(z), float(y))


def blender_to_forge(vector: Iterable[float]) -> tuple[float, float, float]:
    x, y, z = vector
    return (float(x), float(z), -float(y))

