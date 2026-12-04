from forge3d.core.coordinates import blender_to_forge, forge_to_blender


def test_coordinate_conversion_round_trip() -> None:
    forge = (2.5, -3.0, 7.25)
    assert forge_to_blender(forge) == (2.5, -7.25, -3.0)
    assert blender_to_forge(forge_to_blender(forge)) == forge
