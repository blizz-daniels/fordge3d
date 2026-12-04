"""Executed by Blender, not imported by the FastAPI process."""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from forge3d.core.coordinates import forge_to_blender
from forge3d.rigging import JOINTS


def command_arguments():
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args(arguments)


def transform_matrix(transform):
    conversion = Matrix(((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0)))
    x, y, z = (math.radians(value) for value in transform["rotation_degrees"])
    forge_rotation = Matrix.Rotation(x, 3, "X") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(z, 3, "Z")
    blender_rotation = conversion @ forge_rotation @ conversion.transposed()
    sx, sy, sz = transform["scale"]
    scale = (sx, sz, sy)
    return Matrix.Translation(Vector(forge_to_blender(transform["position"]))) @ blender_rotation.to_4x4() @ Matrix.Diagonal((*scale, 1.0))


def add_primitive(recipe):
    kind = recipe["kind"]
    segments = recipe["segments"]
    rings = recipe["rings"]
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=2.0)
    elif kind == "uv_sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1.0)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=segments, radius=1.0, depth=2.0)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=segments, radius1=1.0, radius2=0.0, depth=2.0)
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=recipe["major_radius"], minor_radius=recipe["minor_radius"], major_segments=segments, minor_segments=rings)
    else:
        raise ValueError("Unsupported primitive: " + kind)
    return bpy.context.active_object


def recipe_scale(recipe):
    dimensions = recipe["dimensions"]
    blender_dimensions = forge_to_blender(dimensions)
    blender_dimensions = (blender_dimensions[0], abs(blender_dimensions[1]), abs(blender_dimensions[2]))
    if recipe["kind"] == "torus":
        diameter = 2.0 * (recipe["major_radius"] + recipe["minor_radius"])
        thickness = 2.0 * recipe["minor_radius"]
        return (blender_dimensions[0] / diameter, blender_dimensions[1] / diameter, blender_dimensions[2] / thickness)
    return tuple(value / 2.0 for value in blender_dimensions)


def assign_material(obj, component):
    material_data = component["material"]
    material = bpy.data.materials.new(name=component["name"] + " Material")
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = material_data["base_color"]
    shader.inputs["Metallic"].default_value = material_data["metallic"]
    shader.inputs["Roughness"].default_value = material_data["roughness"]
    shader.inputs["Emission Color"].default_value = material_data.get("emissive_color", [0.0, 0.0, 0.0, 1.0])
    shader.inputs["Emission Strength"].default_value = material_data.get("emissive_strength", 0.0)
    shader.inputs["Coat Weight"].default_value = material_data.get("clearcoat", 0.0)
    shader.inputs["Coat Roughness"].default_value = material_data.get("clearcoat_roughness", 0.0)
    obj.data.materials.append(material)


def add_modifiers(obj, component):
    # Modifier order is significant and mirrors the persisted Forge3D stack exactly.
    blender_axis = {"x": 0, "y": 2, "z": 1}
    for recipe in component.get("modifiers", []):
        if not recipe.get("enabled", True):
            continue
        kind = recipe["kind"]
        if kind == "mirror":
            modifier = obj.modifiers.new(name="Forge3D Mirror", type="MIRROR")
            modifier.use_axis = [False, False, False]
            modifier.use_axis[blender_axis[recipe["axis"]]] = True
            modifier.use_clip = True
        elif kind == "array":
            modifier = obj.modifiers.new(name="Forge3D Array", type="ARRAY")
            modifier.count = recipe["count"]
            modifier.use_relative_offset = False
            modifier.use_constant_offset = True
            modifier.constant_offset_displace = forge_to_blender(recipe["offset"])
        elif kind == "bevel":
            modifier = obj.modifiers.new(name="Forge3D Bevel", type="BEVEL")
            modifier.width = recipe["width"]
            modifier.segments = recipe["segments"]
        elif kind == "solidify":
            modifier = obj.modifiers.new(name="Forge3D Solidify", type="SOLIDIFY")
            modifier.thickness = recipe["thickness"]
        else:
            raise ValueError("Unsupported modifier: " + kind)


def add_character_rig(character, components, objects):
    features = character["feature_components"]
    meshes = {
        feature: objects[component_id]
        for feature, component_id in features.items()
        if component_id in objects
    }
    if not meshes:
        return
    name = character["name"]
    armature = bpy.data.armatures.new(f"{name} Skeleton")
    rig = bpy.data.objects.new(f"{name} Rig", armature)
    rig["forge3d_character_id"] = character["id"]
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for joint in JOINTS:
        anchor = components[features[joint.anchor]]
        matrix = transform_matrix(anchor["transform"])
        _, height, depth = anchor["primitive"]["dimensions"]
        if joint.name.startswith("foot."):
            start, end = (0, 0, -depth * 0.25), (0, 0, depth * 0.5)
        elif joint.name.startswith(("arm.", "leg.")):
            start, end = (0, height * 0.5, 0), (0, -height * 0.5, 0)
        else:
            start, end = (0, -height * 0.5, 0), (0, height * 0.5, 0)
        bone = armature.edit_bones.new(joint.name)
        bone.head = matrix @ Vector(forge_to_blender(start))
        bone.tail = matrix @ Vector(forge_to_blender(end))
        if joint.parent:
            bone.parent = armature.edit_bones[joint.parent]
    bpy.ops.object.mode_set(mode="OBJECT")

    for joint in JOINTS:
        for feature in joint.features:
            mesh = meshes.get(feature)
            if mesh is not None:
                group = mesh.vertex_groups.new(name=joint.name)
                group.add(list(range(len(mesh.data.vertices))), 1.0, "REPLACE")
                skin = mesh.modifiers.new(name="Forge3D Skin", type="ARMATURE")
                skin.object = rig
    animate_rig(rig, character["rig"]["clip"])


def animate_rig(rig, clip):
    amplitudes = {"spine": 4, "head": -6} if clip == "idle" else {
        "arm.L": -22, "arm.R": 22, "leg.L": 16, "leg.R": -16,
    }
    for name, amplitude in amplitudes.items():
        bone = rig.pose.bones[name]
        bone.rotation_mode = "QUATERNION"
        local_axis = bone.bone.matrix_local.to_3x3().inverted() @ Vector((1, 0, 0))
        for frame, phase in ((0, 0), (12, 1), (24, 0), (36, -1), (48, 0)):
            bone.rotation_quaternion = Quaternion(local_axis, math.radians(phase * amplitude))
            bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=name)
    rig.animation_data.action.name = f"{rig.name} - {'Idle' if clip == 'idle' else 'Step in place'}"


def main():
    arguments = command_arguments()
    project = json.loads(Path(arguments.input).read_text(encoding="utf-8"))
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    objects = {}
    for component in project["components"].values():
        if not component["visible"]:
            continue
        obj = add_primitive(component["primitive"])
        obj.name = component["name"]
        obj["forge3d_component_id"] = component["id"]
        obj["forge3d_semantic_type"] = component["semantic_type"]
        obj.data.transform(Matrix.Diagonal((*recipe_scale(component["primitive"]), 1.0)))
        obj.matrix_basis = transform_matrix(component["transform"])
        add_modifiers(obj, component)
        assign_material(obj, component)
        objects[component["id"]] = obj
    for component in project["components"].values():
        if component["id"] in objects and component["parent_id"] in objects:
            child = objects[component["id"]]
            child.parent = objects[component["parent_id"]]
            child.matrix_parent_inverse = Matrix.Identity(4)
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start = 0
    scene.frame_end = 48
    for character in project.get("characters", {}).values():
        if character.get("rig"):
            add_character_rig(character, project["components"], objects)
    scene.frame_set(0)
    output = Path(arguments.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(output), export_format="GLB", export_yup=True, export_extras=True,
        export_apply=True, export_skins=True, export_animations=True, export_animation_mode="ACTIONS",
    )
    print("FORGE3D_EXPORT_OK", output)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
