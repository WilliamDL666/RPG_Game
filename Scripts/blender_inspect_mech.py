"""Looks at the delivered mech FBX: objects, size, rig, loose parts, and renders front / side / back previews.

  blender.exe -b --python E:/RPG/Scripts/blender_inspect_mech.py
"""
import glob
import math
import os

import bmesh
import bpy
from mathutils import Vector

SRC = os.environ.get("HV_SRC") or glob.glob("E:/RPG/SourceArt/Mech/*.fbx")[0]
TAG = os.environ.get("HV_TAG", "mech")
OUT = "E:/RPG/Saved/Inspect"
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
if SRC.lower().endswith((".glb", ".gltf")):
    bpy.ops.import_scene.gltf(filepath=SRC)
else:
    bpy.ops.import_scene.fbx(filepath=SRC)
print("MECH: actions", [(a.name, tuple(a.frame_range)) for a in bpy.data.actions])
print("MECH: images", [(i.name, tuple(i.size)) for i in bpy.data.images])
scene = bpy.context.scene
print("MECH: unit scale", scene.unit_settings.scale_length)

lo = Vector((1e9, 1e9, 1e9))
hi = Vector((-1e9, -1e9, -1e9))
for o in scene.objects:
    print("MECH: object", o.type, o.name, "parent", o.parent.name if o.parent else None, "scale", tuple(round(v, 3) for v in o.scale))
    if o.type == "ARMATURE":
        print("MECH: bones", len(o.data.bones), [b.name for b in o.data.bones][:60])
    if o.type == "MESH":
        me = o.data
        print("MECH: mesh verts %d tris %d materials %s uv %d groups %d" % (
            len(me.vertices), sum(len(p.vertices) - 2 for p in me.polygons), [m.name for m in me.materials], len(me.uv_layers), len(o.vertex_groups)))
        for v in o.bound_box:
            w = o.matrix_world @ Vector(v)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
        # Connected pieces: is the model one shell or separable parts?
        bm = bmesh.new()
        bm.from_mesh(me)
        seen = set()
        islands = []
        for v in bm.verts:
            if v.index in seen:
                continue
            stack = [v]
            seen.add(v.index)
            count = 0
            while stack:
                cur = stack.pop()
                count += 1
                for e in cur.link_edges:
                    other = e.other_vert(cur)
                    if other.index not in seen:
                        seen.add(other.index)
                        stack.append(other)
            islands.append(count)
        islands.sort(reverse=True)
        print("MECH: islands %d, largest %s" % (len(islands), islands[:12]))
        bm.free()
print("MECH: bounds min", tuple(round(v, 3) for v in lo), "max", tuple(round(v, 3) for v in hi), "size", tuple(round(v, 3) for v in hi - lo))

# Previews
size = hi - lo
center = (hi + lo) * 0.5
span = max(size) * 1.15
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "TEXTURE"
scene.render.resolution_x, scene.render.resolution_y = 700, 900
scene.render.film_transparent = False
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = span
cam.data.clip_end = span * 20
d = span * 5
for name, offset, rot in (("front", (0, -d, 0), (math.radians(90), 0, 0)), ("side", (d, 0, 0), (math.radians(90), 0, math.radians(90))),
                          ("back", (0, d, 0), (math.radians(90), 0, math.radians(180)))):
    cam.location = center + Vector(offset)
    cam.rotation_euler = rot
    scene.render.filepath = os.path.join(OUT, "%s_%s.png" % (TAG, name))
    bpy.ops.render.render(write_still=True)
print("MECH: done")
