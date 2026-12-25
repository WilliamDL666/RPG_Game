"""Meshes for the energy powers, exported to SourceArt/FX/Energy:   .\\Scripts\\test\\blender.ps1 blender_build_energy.py
SM_EnRubble0..3  broken street, about 100 cm across (the game scales it)
SM_EnDisc        the thrown blade, 60 cm across, face towards +Z. Vertex colour: R cutting edge, G recessed, B bright machined land"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

OUT = "E:/RPG/SourceArt/FX/Energy"
os.makedirs(OUT, exist_ok=True)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system, s.unit_settings.scale_length = "METRIC", 0.01
    return s


def put(name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def ship(ob, preview=(0.8, -1.0, 0.9)):
    scene = bpy.context.scene
    for o in scene.objects: o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath="%s/%s.fbx" % (OUT, ob.name), use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_ALL", bake_anim=False, mesh_smooth_type="FACE", colors_type="LINEAR")
    print("HV %s: %d triangles, size %s" % (ob.name, sum(len(p.vertices) - 2 for p in ob.data.polygons), tuple(round(v, 1) for v in ob.dimensions)))
    m = bpy.data.materials.new("Look")
    m.use_nodes = True
    n = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    steel = ob.name == "SM_EnDisc"
    n.inputs["Base Color"].default_value = (0.5, 0.52, 0.55, 1) if steel else (0.16, 0.15, 0.14, 1)
    n.inputs["Metallic"].default_value, n.inputs["Roughness"].default_value = (1.0, 0.3) if steel else (0.0, 0.9)
    ob.data.materials.clear(); ob.data.materials.append(m)
    w = bpy.data.worlds.new("W"); w.use_nodes = True; scene.world = w
    next(k for k in w.node_tree.nodes if k.type == "BACKGROUND").inputs[0].default_value = (0.3, 0.36, 0.45, 1)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 4; sun.rotation_euler = (0.8, 0.4, 0.5); scene.collection.objects.link(sun)
    size = max(ob.dimensions)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); cam.data.clip_end = 5000
    cam.location = Vector(preview).normalized() * size * 1.9
    cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler(); scene.collection.objects.link(cam); scene.camera = cam
    scene.render.engine = "CYCLES"; scene.cycles.samples = 16; scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = 420
    scene.render.filepath = "%s/Preview_%s.png" % (OUT, ob.name)
    bpy.ops.render.render(write_still=True)


def rubble(i):
    fresh()
    rng = random.Random(40 + i)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=50)
    # Broken by a handful of flat cuts, never two alike.
    for _ in range(13 + i):
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        cut = d * rng.uniform(17, 36)
        for v in bm.verts:
            over = (v.co - cut).dot(d)
            if over > 0: v.co -= d * over
    squash = Vector((1.15, rng.uniform(0.75, 1.0), rng.uniform(0.5, 0.75)))
    seed = Vector((i * 13.7, 3.1, 8.2))
    for v in bm.verts:
        p = v.co.copy()
        n = p.normalized()
        rough = noise.fractal(p / 9 + seed, 1.0, 2.1, 5) * 2.6 + noise.noise(p / 26 + seed) * 5.0
        v.co = p + n * rough
        v.co = Vector((v.co.x * squash.x, v.co.y * squash.y, v.co.z * squash.z)) * 1.35
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = False
    ob = put("SM_EnRubble%d" % i, bm)
    mod = ob.modifiers.new("D", "DECIMATE"); mod.ratio = 0.45
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="D")
    ship(ob)


def disc():
    scene = fresh()
    R = 30.0
    # Half profile from the hub to the edge: radius, half thickness. Stepped lands, a hollow-ground bevel, a fine edge.
    P = [(2.6, 1.25), (3.0, 1.55), (6.2, 1.55), (6.6, 1.15), (8.4, 1.15), (8.8, 1.5), (11.2, 1.5), (11.5, 0.95), (19.4, 0.80), (19.8, 1.12), (22.6, 1.02), (23.0, 0.78), (26.0, 0.52), (28.4, 0.26), (R, 0.05)]
    N = 192
    bm = bmesh.new()
    prof = [(r, h) for r, h in P] + [(r, -h) for r, h in reversed(P)]
    loops = [[bm.verts.new((r * math.cos(2 * math.pi * k / N), r * math.sin(2 * math.pi * k / N), h)) for k in range(N)] for r, h in prof]
    for a, b in zip(loops, loops[1:] + loops[:1]):
        for k in range(N):
            j = (k + 1) % N
            bm.faces.new((a[k], a[j], b[j], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    body = put("SM_EnDisc", bm)

    def cutter(points, name):
        c = bmesh.new()
        low, high = [c.verts.new((x, y, -4)) for x, y in points], [c.verts.new((x, y, 4)) for x, y in points]
        c.faces.new(low); c.faces.new(list(reversed(high)))
        for a in range(len(points)):
            b = (a + 1) % len(points)
            c.faces.new((low[a], high[a], high[b], low[b]))
        bmesh.ops.recalc_face_normals(c, faces=c.faces)
        return put(name, c)

    cuts = []
    for s in range(7):   # swept windows through the web: they strobe as it spins
        base = 2 * math.pi * s / 7
        side = []
        for u in range(13):
            t = u / 12
            r = 12.6 + 5.8 * t
            a = base + 0.50 * t + 0.02
            side.append((r, a))
        wide = [(r, a + 0.30 + 0.16 * math.sin(math.pi * (r - 12.6) / 5.8)) for r, a in reversed(side)]
        cuts.append(cutter([(r * math.cos(a), r * math.sin(a)) for r, a in side + wide], "Window%d" % s))
    for s in range(14):   # raked gullets in the edge
        a0 = 2 * math.pi * (s + 0.3) / 14
        pts = []
        for r, a in ((R + 2, 0.0), (28.6, 0.012), (26.9, 0.055), (26.4, 0.085), (27.2, 0.105), (R + 2, 0.19)):
            pts.append((r * math.cos(a0 + a), r * math.sin(a0 + a)))
        cuts.append(cutter(pts, "Gullet%d" % s))
    bpy.context.view_layer.objects.active = body
    for c in cuts:
        m = body.modifiers.new("B", "BOOLEAN"); m.object = c; m.operation = "DIFFERENCE"; m.solver = "EXACT"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(c)
    b = bmesh.new(); b.from_mesh(body.data)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=0.01)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    for f in b.faces: f.smooth = True
    for e in b.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(3.0) < math.radians(24)
    layer = b.loops.layers.color.new("Col")
    for f in b.faces:
        for l in f.loops:
            r = l.vert.co.to_2d().length
            edge = min(1, max(0, (r - 25.6) / 3.6))
            dark = 1.0 if 11.4 < r < 19.6 or 6.5 < r < 8.5 else 0.0
            land = 1.0 if 19.7 <= r <= 22.7 or 8.7 <= r <= 11.3 else 0.0
            l[layer] = (edge, dark, land, 1)
    b.to_mesh(body.data); b.free()
    ship(body, (0.35, -0.8, 0.9))


for i in range(4): rubble(i)
disc()
