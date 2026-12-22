"""Builds the city's flying vehicles as static meshes: an eVTOL air car and a quad delivery drone.

  blender.exe -b --python E:/RPG/Scripts/blender_build_vehicles.py

Centimetres, nose along +X (Unreal forward). Material slots: Veh_Body, Veh_Dark, Veh_Glass, Veh_LightWhite,
Veh_LightRed, Veh_LightCyan. Writes SourceArt/City/Vehicles/SM_AirCar.fbx, SM_Drone.fbx and preview renders.
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = "E:/RPG/SourceArt/City/Vehicles"
os.makedirs(OUT, exist_ok=True)

COLORS = {
    "Body": ((0.80, 0.82, 0.86), 0.6, 0.25, 0), "Dark": ((0.03, 0.035, 0.045), 0.8, 0.35, 0),
    "Glass": ((0.01, 0.02, 0.03), 0.9, 0.05, 0), "LightWhite": ((1.0, 0.95, 0.85), 0, 0.3, 20),
    "LightRed": ((1.0, 0.05, 0.03), 0, 0.3, 20), "LightCyan": ((0.2, 0.8, 1.0), 0, 0.3, 20),
}
parts = []


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01
    parts.clear()
    mats = {}
    for name, (color, metal, rough, glow) in COLORS.items():
        m = bpy.data.materials.new("Veh_" + name)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*color, 1)
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if glow:
            bsdf.inputs["Emission Color"].default_value = (*color, 1)
            bsdf.inputs["Emission Strength"].default_value = glow * 0.3
        mats[name] = m
    return mats


def finish(bm, material, mats, bevel=0.0, smooth=True):
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", profile=0.6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("part")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = smooth
    mesh.materials.append(mats[material])
    ob = bpy.data.objects.new("part", mesh)
    bpy.context.scene.collection.objects.link(ob)
    parts.append(ob)
    return ob


def lofted(sections, material, mats, sides=16, bevel=0.0):
    """A smooth body through cross-sections (x, half_width, half_height, z_offset), superellipse shaped."""
    bm = bmesh.new()
    rings = []
    for x, hw, hh, zo in sections:
        ring_verts = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            c, s = math.cos(a), math.sin(a)
            y = hw * math.copysign(abs(c) ** (2 / 3), c)
            z = hh * math.copysign(abs(s) ** (2 / 3), s) + zo
            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    return finish(bm, material, mats, bevel)


def box(center, size, material, mats, bevel=0.6):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(center) @ Matrix.Diagonal((*size, 1)))
    return finish(bm, material, mats, bevel, smooth=False)


def shroud(center, radius, thickness, height, material, mats, sides=28):
    """A ducted-fan shroud: a short thick-walled tube standing upright."""
    bm = bmesh.new()
    loops = []
    for r, z in ((radius + thickness, -height / 2), (radius + thickness, height / 2), (radius, height / 2), (radius, -height / 2)):
        loops.append([bm.verts.new(center + Vector((math.cos(2 * math.pi * i / sides) * r, math.sin(2 * math.pi * i / sides) * r, z)))
                      for i in range(sides)])
    for a, b in zip(loops, loops[1:] + loops[:1]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    return finish(bm, material, mats, 0.3)


def disc(center, radius, depth, material, mats, sides=24):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius, radius2=radius, depth=depth, matrix=Matrix.Translation(center))
    return finish(bm, material, mats, 0.0)


def export(name):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = parts[0]
    ob.name = ob.data.name = name
    path = os.path.join(OUT, name + ".fbx")
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_ALL", bake_anim=False, mesh_smooth_type="FACE", axis_forward="X", axis_up="Z")
    print("HeroVerse: %s exported, %d triangles" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons)))
    return ob


def preview(ob, name):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.render.resolution_x, scene.render.resolution_y = 900, 520
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.25, 0.3, 0.38, 1)
    scene.world = world
    size = max(ob.dimensions)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = Vector((size * 0.9, -size * 1.1, size * 0.55))
    cam.rotation_euler = (Vector((0, 0, size * 0.05)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    scene.collection.objects.link(sun)
    scene.render.filepath = os.path.join(OUT, "Preview_%s.png" % name)
    bpy.ops.render.render(write_still=True)


# ---- Air car: ~5.3 m eVTOL with four ducted fans
mats = reset()
lofted([(-262, 20, 18, 30), (-230, 60, 38, 34), (-120, 88, 52, 40), (20, 92, 56, 42), (140, 80, 44, 36), (230, 46, 26, 26), (266, 12, 10, 22)],
       "Body", mats)
lofted([(-120, 62, 30, 92), (-60, 70, 38, 96), (40, 68, 36, 94), (115, 48, 18, 80)], "Glass", mats)
box(Vector((0, 0, -16)), (360, 120, 10), "Dark", mats)
for sx in (1, -1):
    for sy in (1, -1):
        c = Vector((sx * 170, sy * 150, 30))
        shroud(c, 52, 7, 24, "Body", mats)
        disc(c, 50, 3, "Dark", mats)
        box(Vector((sx * 125, sy * 100, 30)), (60, 16, 10), "Dark", mats, 0.3)
        shroud(c + Vector((0, 0, -13)), 54, 2, 2, "LightCyan", mats)
for sy in (1, -1):
    box(Vector((262, sy * 30, 28)), (6, 34, 6), "LightWhite", mats, 0.2)
    box(Vector((-262, sy * 38, 36)), (6, 40, 6), "LightRed", mats, 0.2)
box(Vector((0, 0, 4)), (420, 186, 3), "LightCyan", mats, 0.0)
car = export("SM_AirCar")
preview(car, "AirCar")

# ---- Delivery drone: ~1.6 m, four rotors and a cargo pod
mats = reset()
lofted([(-50, 10, 8, 0), (-35, 30, 18, 0), (25, 32, 20, 0), (50, 12, 8, 0)], "Body", mats)
box(Vector((0, 0, -32)), (50, 40, 30), "Dark", mats, 1.0)
for k in range(4):
    a = math.radians(45 + 90 * k)
    tip = Vector((math.cos(a) * 75, math.sin(a) * 75, 6))
    box(Vector((tip.x * 0.5, tip.y * 0.5, 6)), (10, 10, 5), "Dark", mats, 0.2)
    shroud(tip, 26, 3, 7, "Body", mats)
    disc(tip, 25, 1, "Dark", mats)
    box(tip + Vector((0, 0, -7)), (5, 5, 5), "LightRed" if k < 2 else "LightCyan", mats, 0.2)
box(Vector((52, 0, 4)), (4, 20, 4), "LightWhite", mats, 0.2)
drone = export("SM_Drone")
preview(drone, "Drone")
