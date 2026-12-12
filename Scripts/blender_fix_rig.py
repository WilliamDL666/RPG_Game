"""Cleans up an AI-generated Mixamo-rigged FBX so Unreal can animate it.

Fixes, in order:
  1. Fused inner thighs: faces joining the two legs are deleted (they stretch into a flap when walking).
  2. Scale: the Tripo export keeps a 100x scale on the armature, which Unreal bakes into the Hips bone;
     any animation then resets it and the character collapses to a speck. All transforms are applied
     in a centimeter scene and the character is scaled to TARGET_HEIGHT.
  3. Seams: coincident vertices are welded.
  4. Stretch test: the rig is put through a few test poses (legs spread, stride, arms up); faces whose
     area blows up are skin bridging body parts that shouldn't be joined, and are deleted.
  5. Rest pose: arms rigged hanging almost straight down are raised to an A-pose (ARM_ANGLE below
     horizontal) and that becomes the new bind pose, which retargets and deforms better.

  blender.exe -b --python E:/RPG/Scripts/blender_fix_rig.py -- <input.fbx> <output.fbx>
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

# Work in a centimeter scene (unit scale 0.01) so the exported armature carries no scale at all.
TARGET_HEIGHT = float(os.environ.get("HV_HEIGHT", "180"))  # cm
# Hard-surface models (the mech) keep every face: the clean-ups below are for fused organic bodies.
KEEP_FACES = os.environ.get("HV_KEEP_FACES") == "1"
ARM_ANGLE = 45.0  # degrees below horizontal, like the UE mannequin

src, dst = sys.argv[sys.argv.index("--") + 1:][:2]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"
bpy.context.scene.unit_settings.scale_length = 0.01
if src.lower().endswith((".glb", ".gltf")):
    bpy.ops.import_scene.gltf(filepath=src)
else:
    bpy.ops.import_scene.fbx(filepath=src)

armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
# glTF brings helper objects along (bone-shape spheres, a wrapper empty): keep only the rig and what it deforms.
for o in list(bpy.context.scene.objects):
    if o.type == "MESH" and not any(m.type == "ARMATURE" for m in o.modifiers):
        bpy.data.objects.remove(o)
for o in armatures:
    if o.parent:
        world = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = world
for o in list(bpy.context.scene.objects):
    if o.type == "EMPTY":
        bpy.data.objects.remove(o)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]

# HV_RIGID=1: the model is split into hard parts (a mech). Bind each part wholly to the bone that owns most
# of it, so plates swing as solid pieces instead of bending like skin.
if os.environ.get("HV_RIGID") == "1":
    # Rigid plates pull apart at the joints and the parts are open shells, so the body would show holes.
    # Underneath goes an inner frame: a copy of every part that keeps its smooth skin weights (it stretches
    # across the joints), pulled in a little along the normals and given its own dark material.
    zs_raw = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
    inset = (max(zs_raw) - min(zs_raw)) * float(os.environ.get("HV_FRAME_INSET", "0.02"))
    frame_material = bpy.data.materials.new("Frame")
    frames = []
    for mesh in meshes:
        frame = mesh.copy()
        frame.data = mesh.data.copy()
        bpy.context.scene.collection.objects.link(frame)
        for v in frame.data.vertices:
            v.co -= v.normal * inset
        frame.data.materials.clear()
        frame.data.materials.append(frame_material)
        frames.append(frame)
    # The parts come as open shells. Close every hole so each one is a solid piece: nothing to see through,
    # and where two plates part at a joint you look at a capped end, not into a hollow. Caps use the frame material.
    capped = 0
    for mesh in meshes:
        mesh.data.materials.append(frame_material)
        cap_slot = len(mesh.data.materials) - 1
        bm = bmesh.new()
        bm.from_mesh(mesh.data)
        before = set(bm.faces)
        # Opt-in (HV_CAP=1): on the Tripo mech the caps came out as big dark faces over the armor, worse than the holes.
        boundary = [e for e in bm.edges if e.is_boundary] if os.environ.get("HV_CAP") == "1" else []
        if boundary:
            bmesh.ops.holes_fill(bm, edges=boundary, sides=0)
            caps = [f for f in bm.faces if f not in before]
            for f in caps:
                f.material_index = cap_slot
            bmesh.ops.triangulate(bm, faces=caps)
            capped += len(caps)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh.data)
        bm.free()
    print("HeroVerse: capped %d holes" % capped)
    for mesh in meshes:
        totals = {}
        for v in mesh.data.vertices:
            for g in v.groups:
                totals[g.group] = totals.get(g.group, 0.0) + g.weight
        if not totals:
            continue
        owner = max(totals, key=totals.get)
        everything = [v.index for v in mesh.data.vertices]
        for group in mesh.vertex_groups:
            group.remove(everything)
        mesh.vertex_groups[owner].add(everything, 1.0, "REPLACE")
    print("HeroVerse: bound %d parts rigidly, plus an inner frame" % len(meshes))
    meshes += frames

# Embedded textures (glb) are written next to the output so the Unreal import can pick them up.
fbm = os.path.splitext(dst)[0] + ".fbm"
for image in bpy.data.images:
    if image.packed_file and image.size[0] > 0:
        os.makedirs(fbm, exist_ok=True)
        image.filepath_raw = os.path.join(fbm, image.name.replace(".", "_") + ".png")
        image.file_format = "PNG"
        image.save()
        print("HeroVerse: wrote " + image.filepath_raw)

if len(meshes) > 1:
    bpy.ops.object.select_all(action="DESELECT")
    for mesh in meshes:
        mesh.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    meshes = [bpy.context.view_layer.objects.active]
    print("HeroVerse: joined into one mesh, %d vertices" % len(meshes[0].data.vertices))

# Measure the current height from the mesh bounds in world space.
zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
height = max(zs) - min(zs)
factor = TARGET_HEIGHT / height
print("HeroVerse: height %.3f -> scale %.3f" % (height, factor))

# AI-generated characters often have the inner thighs fused. Once an animation spreads the legs, those
# faces stretch into a long flap. Delete every face that joins a left-leg vertex to a right-leg vertex.
def leg_side(mesh, vertex):
    """Which leg the vertex's most influential bone belongs to: "L", "R" or None."""
    if not vertex.groups:
        return None
    name = mesh.vertex_groups[max(vertex.groups, key=lambda g: g.weight).group].name.lower()
    if any(k in name for k in ("leftupleg", "leftleg", "leftfoot", "lefttoe")):
        return "L"
    if any(k in name for k in ("rightupleg", "rightleg", "rightfoot", "righttoe")):
        return "R"
    return None


for mesh in meshes:
    sides = [leg_side(mesh, v) for v in mesh.data.vertices]
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bridges = [] if KEEP_FACES else [f for f in bm.faces if {"L", "R"} <= {sides[v.index] for v in f.verts}]
    bmesh.ops.delete(bm, geom=bridges, context="FACES")
    bm.to_mesh(mesh.data)
    bm.free()
    print("HeroVerse: removed %d leg-bridge faces from %s" % (len(bridges), mesh.name))

for arm in armatures:
    arm.scale = arm.scale * factor

bpy.ops.object.select_all(action="SELECT")
bpy.context.view_layer.objects.active = armatures[0]
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

# Feet on the origin.
zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
print("HeroVerse: new height %.3f, min z %.3f" % (max(zs) - min(zs), min(zs)))

# Weld coincident vertices along seams.
for mesh in meshes:
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    before = len(bm.verts)
    if os.environ.get("HV_RIGID") != "1":  # rigid parts stay separate, or welded seams would stretch between bones
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=TARGET_HEIGHT * 1e-5)
    bm.to_mesh(mesh.data)
    print("HeroVerse: welded %d duplicate vertices in %s" % (before - len(bm.verts), mesh.name))
    bm.free()

# Stretch test: pose the rig a few ways and delete faces that balloon. Those are surfaces bridging
# parts that move apart (fused legs, a flap joining the backside to the calves, ...).
def posed_face_areas(mesh):
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = mesh.evaluated_get(deps)
    data = evaluated.to_mesh()
    areas = [p.area for p in data.polygons]
    evaluated.to_mesh_clear()
    return areas


def pose_bones(rotations):
    """rotations: {bone name suffix: (axis, degrees)} applied about each bone's head."""
    for pose_bone in arm.pose.bones:
        pose_bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    for suffix, (axis, degrees) in rotations.items():
        bone = next(b for b in arm.pose.bones if b.name.endswith(suffix))
        head = bone.head.copy()
        turn = Matrix.Rotation(math.radians(degrees), 4, axis)
        bone.matrix = Matrix.Translation(head) @ turn @ Matrix.Translation(-head) @ bone.matrix
        bpy.context.view_layer.update()


arm = armatures[0]
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
test_poses = [
    {"LeftUpLeg": ("Y", -25), "RightUpLeg": ("Y", 25)},       # legs spread
    {"LeftUpLeg": ("X", -45), "RightUpLeg": ("X", 30)},       # stride
    {"LeftUpLeg": ("X", 30), "RightUpLeg": ("X", -45)},       # other stride
    {"LeftArm": ("Y", 60), "RightArm": ("Y", -60)},           # arms up
]
rest_areas = {m.name: posed_face_areas(m) for m in meshes}
stretched = {m.name: set() for m in meshes}
for rotations in test_poses:
    pose_bones(rotations)
    for m in meshes:
        for i, (a0, a1) in enumerate(zip(rest_areas[m.name], posed_face_areas(m))):
            if not KEEP_FACES and a1 > max(a0, 1e-6) * 4.0:
                stretched[m.name].add(i)
pose_bones({})
bpy.ops.object.mode_set(mode="OBJECT")
for m in meshes:
    bm = bmesh.new()
    bm.from_mesh(m.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in stretched[m.name]], context="FACES")
    bm.to_mesh(m.data)
    bm.free()
    print("HeroVerse: removed %d faces that stretch more than 4x in test poses from %s" % (len(stretched[m.name]), m.name))

# Raise the arms to an A-pose and make that the bind pose.
arm = armatures[0]
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
for side in ("Left", "Right"):
    bone = next(b for b in arm.pose.bones if b.name.endswith(side + "Arm"))
    head, direction = bone.head.copy(), (bone.tail - bone.head).normalized()
    before = math.degrees(math.asin(-direction.z))
    outward = Vector((direction.x, direction.y, 0.0)).normalized()
    target = outward * math.cos(math.radians(ARM_ANGLE)) - Vector((0, 0, 1)) * math.sin(math.radians(ARM_ANGLE))
    turn = direction.rotation_difference(target).to_matrix().to_4x4()
    # Rotate about the shoulder joint (armature space equals world space after the transform apply).
    bone.matrix = Matrix.Translation(head) @ turn @ Matrix.Translation(-head) @ bone.matrix
    bpy.context.view_layer.update()
    print("HeroVerse: %s arm %.0f -> %.0f deg below horizontal" % (side, before, ARM_ANGLE))
bpy.ops.object.mode_set(mode="OBJECT")

for mesh in meshes:
    # Bake the posed shape into the mesh, then rebind it to the new rest pose.
    modifier = next(m for m in mesh.modifiers if m.type == "ARMATURE")
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.modifier_apply(modifier=modifier.name)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
bpy.ops.pose.armature_apply(selected=False)
bpy.ops.object.mode_set(mode="OBJECT")
for mesh in meshes:
    modifier = mesh.modifiers.new("Armature", "ARMATURE")
    modifier.object = arm

bpy.ops.export_scene.fbx(
    filepath=dst,
    use_selection=False,
    object_types={"ARMATURE", "MESH"},
    global_scale=1.0,
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_ALL",
    add_leaf_bones=False,
    bake_anim=False,
    path_mode="COPY",
    embed_textures=False,
)
print("HeroVerse: exported " + dst)
