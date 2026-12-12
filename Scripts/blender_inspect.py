"""Inspects a rigged character FBX in Blender and writes a report plus preview renders.

  blender.exe -b --python E:/RPG/Scripts/blender_inspect.py -- <input.fbx> <output_dir>

Checks geometry (non-manifold edges, loose parts, degenerate faces, flipped normals), UVs,
materials/textures, armature (bone count, scale baked on bones, rest pose), and skin weights
(unweighted vertices, >4 influences, unnormalized weights, faces bridging the two legs).
"""
import math
import os
import sys
from collections import Counter

import bmesh
import bpy
from mathutils import Vector

src, out_dir = sys.argv[sys.argv.index("--") + 1:][:2]
os.makedirs(out_dir, exist_ok=True)
lines = []


def report(msg):
    lines.append(msg)
    print("INSPECT " + msg)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src)

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
report("file: %s" % os.path.basename(src))
report("objects: %s" % [(o.name, o.type, tuple(round(s, 3) for s in o.scale)) for o in bpy.context.scene.objects])

# --- Geometry -----------------------------------------------------------------------------------
for ob in meshes:
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    non_manifold = [e for e in bm.edges if not e.is_manifold]
    boundary = [e for e in bm.edges if e.is_boundary]
    degenerate = [f for f in bm.faces if f.calc_area() < 1e-10]
    loose_verts = [v for v in bm.verts if not v.link_faces]
    islands = 0
    seen = set()
    for v in bm.verts:
        if v.index in seen:
            continue
        islands += 1
        stack = [v]
        while stack:
            cur = stack.pop()
            if cur.index in seen:
                continue
            seen.add(cur.index)
            stack.extend(e.other_vert(cur) for e in cur.link_edges)
    # Normals pointing inward: compare face normal with direction from mesh centre.
    centre = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    inward = sum(1 for f in bm.faces if f.normal.dot(f.calc_center_median() - centre) < 0)
    world = [ob.matrix_world @ v.co for v in me.vertices]
    size = [max(c[i] for c in world) - min(c[i] for c in world) for i in range(3)]
    report("mesh %s: %d verts, %d faces (%s), size x%.3f y%.3f z%.3f" % (
        ob.name, len(me.vertices), len(me.polygons),
        dict(Counter(len(p.vertices) for p in me.polygons)), *size))
    report("  non-manifold edges %d, open boundary edges %d, degenerate faces %d, loose verts %d, separate parts %d" % (
        len(non_manifold), len(boundary), len(degenerate), len(loose_verts), islands))
    report("  faces pointing inward (rough check) %d of %d" % (inward, len(bm.faces)))
    report("  UV layers: %s, materials: %s" % ([uv.name for uv in me.uv_layers], [m.name if m else None for m in me.materials]))
    for mat in me.materials:
        if mat and mat.use_nodes:
            images = [n.image.name + " %dx%d" % tuple(n.image.size) for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
            report("  material %s textures: %s" % (mat.name, images))
    bm.free()

# --- Armature -----------------------------------------------------------------------------------
for arm in armatures:
    bones = arm.data.bones
    report("armature %s: %d bones, object scale %s" % (arm.name, len(bones), tuple(round(s, 4) for s in arm.scale)))
    lengths = sorted(b.length for b in bones)
    report("  bone length min %.4f median %.4f max %.4f (scene units)" % (lengths[0], lengths[len(lengths) // 2], lengths[-1]))
    # Rest pose: angle of the upper arms from horizontal tells T-pose (~0) from A-pose (~45).
    for side in ("Left", "Right"):
        b = next((b for b in bones if b.name.endswith(side + "Arm")), None)
        if b:
            d = (arm.matrix_world.to_3x3() @ (b.tail_local - b.head_local)).normalized()
            report("  %s upper arm angle below horizontal: %.0f deg" % (side, math.degrees(math.asin(-d.z))))
    for side in ("Left", "Right"):
        b = next((b for b in bones if b.name.endswith(side + "UpLeg")), None)
        if b:
            d = (arm.matrix_world.to_3x3() @ (b.tail_local - b.head_local)).normalized()
            report("  %s thigh spread from vertical: %.0f deg" % (side, math.degrees(math.acos(max(-1, min(1, -d.z))))))

# --- Skin weights -------------------------------------------------------------------------------
for ob in meshes:
    me = ob.data
    unweighted = 0
    over4 = 0
    unnormalized = 0
    per_bone = Counter()
    for v in me.vertices:
        ws = [g for g in v.groups if g.weight > 1e-4]
        if not ws:
            unweighted += 1
            continue
        if len(ws) > 4:
            over4 += 1
        if abs(sum(g.weight for g in ws) - 1.0) > 0.02:
            unnormalized += 1
        per_bone[ob.vertex_groups[max(ws, key=lambda g: g.weight).group].name] += 1
    report("weights %s: unweighted verts %d, >4 influences %d, not summing to 1: %d" % (ob.name, unweighted, over4, unnormalized))
    names = {g.name for g in ob.vertex_groups}
    bone_names = {b.name for a in armatures for b in a.data.bones}
    report("  bones driving no vertices: %d of %d" % (len(bone_names - set(per_bone)), len(bone_names)))
    report("  vertex groups without a bone: %s" % sorted(names - bone_names))

    def side(v):
        if not v.groups:
            return None
        n = ob.vertex_groups[max(v.groups, key=lambda g: g.weight).group].name.lower()
        if "left" in n and any(k in n for k in ("upleg", "leg", "foot", "toe")):
            return "L"
        if "right" in n and any(k in n for k in ("upleg", "leg", "foot", "toe")):
            return "R"
        return None
    sides = [side(v) for v in me.vertices]
    bridge = sum(1 for p in me.polygons if {"L", "R"} <= {sides[i] for i in p.vertices})
    report("  faces bridging left and right leg: %d" % bridge)

# --- Preview renders ----------------------------------------------------------------------------
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.show_backface_culling = True  # inverted-hull outlines need culling
has_images = any(n.type == "TEX_IMAGE" and n.image for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes)
scene.display.shading.color_type = "TEXTURE" if has_images else "MATERIAL"
scene.render.resolution_x = 640
scene.render.resolution_y = 900
scene.render.film_transparent = False
world = [ob.matrix_world @ Vector(c) for ob in meshes for c in ob.bound_box]
lo = Vector((min(p.x for p in world), min(p.y for p in world), min(p.z for p in world)))
hi = Vector((max(p.x for p in world), max(p.y for p in world), max(p.z for p in world)))
centre = (lo + hi) / 2
height = hi.z - lo.z
cam_data = bpy.data.cameras.new("Cam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = height * 1.15
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
for name, direction in (("front", Vector((0, -1, 0))), ("side", Vector((1, 0, 0))), ("back", Vector((0, 1, 0)))):
    cam.location = centre + direction * height * 3
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(out_dir, name + ".png")
    bpy.ops.render.render(write_still=True)

with open(os.path.join(out_dir, "report.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
