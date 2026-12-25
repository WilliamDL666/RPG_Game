"""Builds the solid pieces of the later powers as static meshes, in centimetres:

  .\\Scripts\\test\\blender.ps1 blender_build_fx_meshes.py            (-- SM_FxBlade,SM_FxIceA for some of them)

SM_FxBlade            an orbiting blade: tip along +X, flat side up; UV = (heel..tip, edge..edge)
SM_FxIceA .. E        clusters of thick hexagonal ice columns on z = 0; UV0 = (across a face, height), UV1.x = 1 on a broken edge
SM_FxIceCase          the block that closes over a robot (origin at its feet)
SM_FxShardA .. D      broken ice, about 20 cm
SM_FxSlabA .. D       plates of torn-up street: inner edge towards -X, top at z = 0
SM_FxDome, SM_FxShell a smooth sphere of radius 50, and the same one seen from inside

Writes SourceArt/FX/Arcana/<name>.fbx and Preview_<name>.png. Scripts/build_fx_arcana.py imports them."""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = "E:/RPG/SourceArt/FX/Arcana"
Z = Vector((0, 0, 1))


def cut(bm, at, normal):
    """Slices everything on the normal's side off and closes the hole with one clean face."""
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    done = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=at, plane_no=normal, clear_outer=True)
    edges = [e for e in done["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if edges:
        bmesh.ops.edgeloop_fill(bm, edges=edges)


def paint(bm, uv, uv1, turn, high, edge_faces):
    """UV0 across and up the column, UV1.x marks the broken edges, UV1.y is a number of its own for every face."""
    for i, f in enumerate(bm.faces):
        c = f.calc_center_median()
        side = f.normal.cross(Z)
        side = side.normalized() if side.length > 0.01 else Vector((1, 0, 0))
        for loop in f.loops:
            loop[uv].uv = ((loop.vert.co - c).dot(side) / 40 + 0.5, max(0.0, min(1.0, loop.vert.co.z / high)))
            loop[uv1].uv = (1.0 if f in edge_faces else 0.0, (i * 0.618) % 1.0)


def column(rng, girth, high, sharp=1.0, worn=1.0):
    """One ice column: an uneven hexagonal prism, broken off along a few slanting planes, with chipped edges."""
    bm = bmesh.new()
    rings = []
    wide = [rng.uniform(0.74, 1.18) for _ in range(6)]
    turn = [math.radians(60 * i + rng.uniform(-13, 13)) for i in range(6)]
    for z, k in ((-0.10, 1.10), (0.32, 1.0), (1.05, rng.uniform(0.74, 0.90))):
        rings.append([bm.verts.new((math.cos(a) * girth * w * k, math.sin(a) * girth * w * k, z * high)) for a, w in zip(turn, wide)])
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    for p, q in zip(rings, rings[1:]):
        for i in range(6):
            j = (i + 1) % 6
            bm.faces.new((p[i], p[j], q[j], q[i]))
    # The point: two to four slanting breaks that do not meet in the middle.
    start = rng.uniform(0, 6.28)
    n = rng.choice((2, 3, 3, 4))
    for i in range(n):
        a = start + i * 6.283 / n + rng.uniform(-0.5, 0.5)
        lean = math.radians(rng.uniform(34, 60) * sharp)
        normal = Vector((math.cos(a) * math.sin(lean), math.sin(a) * math.sin(lean), math.cos(lean)))
        cut(bm, Vector((0, 0, high)) - normal * girth * rng.uniform(0.02, 0.30) * worn, normal)
    # A flake missing from the side now and then.
    if rng.random() < 0.55:
        a = rng.uniform(0, 6.28)
        normal = Vector((math.cos(a), math.sin(a), rng.uniform(0.25, 0.7))).normalized()
        cut(bm, Vector((0, 0, high * rng.uniform(0.35, 0.7))) + normal * girth * 0.80, normal)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.05)
    bmesh.ops.dissolve_degenerate(bm, dist=0.05, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    old = set(f.index for f in bm.faces)
    done = bmesh.ops.bevel(bm, geom=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.35], offset=min(1.5, girth * 0.055), segments=1, affect="EDGES", profile=0.5)
    return bm, set(done["faces"])


def cluster(seed, columns):
    """columns = (x, y, girth, height, lean in degrees, heading in degrees)"""
    def make():
        rng = random.Random(seed)
        whole = bmesh.new()
        whole.loops.layers.uv.new("UVMap")
        whole.loops.layers.uv.new("Edge")
        for x, y, girth, high, lean, heading in columns:
            bm, edge = column(rng, girth, high)
            uv, uv1 = bm.loops.layers.uv.new("UVMap"), bm.loops.layers.uv.new("Edge")
            paint(bm, uv, uv1, 0, high, edge)
            h = math.radians(heading)
            axis = Vector((-math.sin(h), math.cos(h), 0))
            bm.transform(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(lean), 4, axis) @ Matrix.Rotation(rng.uniform(0, 1.05), 4, "Z"))
            part = bpy.data.meshes.new("part")
            bm.to_mesh(part)
            bm.free()
            whole.from_mesh(part)
            bpy.data.meshes.remove(part)
        return whole, False
    return make


def crown(seed, high, girth, side, small):
    """A main column with a family leaning away from it: tall ones close, short ones further out."""
    rng = random.Random(seed * 7 + 1)
    out = [(0, 0, girth, high, rng.uniform(2, 9), rng.uniform(0, 360))]
    start = rng.uniform(0, 360)
    for i in range(side):
        a = start + i * 360 / side + rng.uniform(-24, 24)
        k = rng.uniform(0.42, 0.80)
        d = girth * rng.uniform(0.9, 1.35)
        out.append((math.cos(math.radians(a)) * d, math.sin(math.radians(a)) * d, girth * rng.uniform(0.48, 0.80), high * k, rng.uniform(9, 27), a))
    for i in range(small):
        a = rng.uniform(0, 360)
        d = girth * rng.uniform(1.6, 2.7)
        out.append((math.cos(math.radians(a)) * d, math.sin(math.radians(a)) * d, girth * rng.uniform(0.20, 0.40), high * rng.uniform(0.12, 0.30), rng.uniform(16, 46), a + rng.uniform(-30, 30)))
    return cluster(seed, out)


def shard(seed, size):
    def make():
        rng = random.Random(seed)
        bm = bmesh.new()
        stretch = Vector((1.0, rng.uniform(0.45, 0.75), rng.uniform(0.28, 0.5)))
        for _ in range(13):
            d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * size * rng.uniform(0.7, 1.1)
            bm.verts.new((d.x * stretch.x, d.y * stretch.y, d.z * stretch.z))
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.dissolve_limit(bm, angle_limit=0.25, verts=bm.verts, edges=bm.edges)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        done = bmesh.ops.bevel(bm, geom=list(bm.edges), offset=size * 0.035, segments=1, affect="EDGES")
        uv, uv1 = bm.loops.layers.uv.new("UVMap"), bm.loops.layers.uv.new("Edge")
        paint(bm, uv, uv1, 0, size * 4, set(done["faces"]))
        for f in bm.faces:
            for loop in f.loops:
                loop[uv].uv.y = 0.55 + loop.vert.co.z / (size * 4)   # neither root nor tip
        return bm, False
    return make


def slab(seed, length, width):
    """A plate of street with a ragged outline: 5 cm of asphalt over concrete, broken lower edge."""
    def make():
        rng = random.Random(seed)
        n = 15
        outline = []
        for i in range(n):
            a = 2 * math.pi * i / n
            c, s = math.cos(a), math.sin(a)
            k = 1 / max(abs(c) / 0.5, abs(s) / 0.5)
            k *= rng.uniform(0.84, 1.10)
            taper = 1.0 + 0.32 * c   # wider away from the blow
            outline.append((c * k * length + length * 0.5, s * k * width * taper))
        bm = bmesh.new()
        rings = []
        for z, grow in ((0.0, 1.0), (-5.0, rng.uniform(1.0, 1.03)), (-6.0, 0.95), (-21.0, 0.84)):
            ring = []
            for i, (x, y) in enumerate(outline):
                w = random.Random(seed * 50 + i + int(z) * 7)
                g = grow * w.uniform(0.96, 1.03) if z else 1.0
                ring.append(bm.verts.new(((x - length * 0.5) * g + length * 0.5, y * g, z + (w.uniform(-1.4, 1.0) if z else 0.0))))
            rings.append(ring)
        for p, q in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((p[i], q[i], q[j], p[j]))
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            for loop in f.loops:
                p = loop.vert.co
                loop[uv].uv = (p.x / 100, p.y / 100) if abs(f.normal.z) > 0.6 else ((p.x + p.y) / 100, p.z / 100)
        return bm, False
    return make


def ball(inside):
    def make():
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        cols, rows = 112, 56
        grid = [[bm.verts.new((50 * math.sin(math.pi * r / rows) * math.cos(2 * math.pi * c / cols), 50 * math.sin(math.pi * r / rows) * math.sin(2 * math.pi * c / cols),
                               50 * math.cos(math.pi * r / rows))) for c in range(cols)] for r in range(1, rows)]
        top, low = bm.verts.new((0, 0, 50)), bm.verts.new((0, 0, -50))
        faces = []
        for c in range(cols):
            d = (c + 1) % cols
            faces.append((top, grid[0][c], grid[0][d]))
            faces.append((low, grid[-1][d], grid[-1][c]))
            for a, b in zip(grid, grid[1:]):
                faces.append((a[c], b[c], b[d], a[d]))
        for f in faces:
            face = bm.faces.new(tuple(reversed(f)) if inside else f)
            for loop in face.loops:
                p = loop.vert.co
                loop[uv].uv = (math.atan2(p.y, p.x) / 6.2832 + 0.5, p.z / 100 + 0.5)
        return bm, True
    return make


def blade():
    """A swept, double-edged blade with a flat spine, a stepped shoulder and a short forked tang. 116 cm."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # x, half width left, half width right, half thickness, how much of the width is flat spine
    rows = [(-44, 0.9, 0.9, 0.55, 0.5), (-41, 2.2, 2.2, 1.0, 0.5), (-31, 2.5, 2.5, 1.25, 0.5), (-28, 3.0, 5.2, 1.35, 0.45), (-24.5, 5.0, 8.6, 1.4, 0.36), (-21, 7.4, 8.2, 1.4, 0.34),
            (-14, 6.6, 7.4, 1.38, 0.34), (-2, 5.8, 6.9, 1.32, 0.34), (12, 5.5, 6.9, 1.24, 0.33), (26, 5.4, 6.8, 1.12, 0.32), (40, 5.0, 6.2, 0.98, 0.30), (52, 4.2, 5.0, 0.80, 0.27), (62, 3.0, 3.4, 0.58, 0.22), (69, 1.5, 1.7, 0.34, 0.15), (72, 0.12, 0.12, 0.1, 0.1)]
    loops = []
    for x, left, right, thick, flat in rows:
        bow = 0.0011 * (x + 20) ** 2 * (1 if x > -20 else 0.2)
        ring = [(-left, 0.0), (-left * flat, thick), (-left * flat * 0.55, thick * 0.72), (right * flat * 0.55, thick * 0.72), (right * flat, thick), (right, 0.0),
                (right * flat, -thick), (right * flat * 0.55, -thick * 0.72), (-left * flat * 0.55, -thick * 0.72), (-left * flat, -thick)]
        loops.append([(bm.verts.new((x, y - bow, z)), (y + left) / (left + right)) for y, z in ring])
    low, high = rows[0][0], rows[-1][0]
    def face(items):
        f = bm.faces.new([v for v, _ in items])
        for loop, (v, across) in zip(f.loops, items):
            loop[uv].uv = ((v.co.x - low) / (high - low), across)
    for p, q in zip(loops, loops[1:]):
        for i in range(10):
            j = (i + 1) % 10
            face([p[i], q[i], q[j], p[j]])
    face(loops[0])
    face(list(reversed(loops[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm, False


CASE = [(0, 2, 47, 226, 3, 40), (34, 16, 27, 150, 12, 20), (-30, 24, 30, 172, 9, 140), (-22, -31, 25, 128, 14, 235), (26, -30, 29, 160, 10, 310),
        (56, -8, 15, 62, 26, -8), (-58, -6, 17, 74, 24, 184), (6, 54, 16, 66, 27, 84), (2, -56, 14, 54, 30, 268)]
BUILD = {
    "SM_FxBlade": blade,
    "SM_FxIceA": crown(3, 235, 27, 5, 6), "SM_FxIceB": crown(11, 172, 31, 5, 7), "SM_FxIceC": crown(23, 128, 25, 6, 7), "SM_FxIceD": crown(31, 74, 20, 5, 6), "SM_FxIceE": crown(47, 40, 14, 5, 7),
    "SM_FxIceCase": cluster(5, CASE),
    "SM_FxShardA": shard(2, 11), "SM_FxShardB": shard(5, 13), "SM_FxShardC": shard(9, 10), "SM_FxShardD": shard(14, 15),
    "SM_FxSlabA": slab(4, 190, 128), "SM_FxSlabB": slab(8, 165, 150), "SM_FxSlabC": slab(15, 140, 104), "SM_FxSlabD": slab(21, 118, 92),
    "SM_FxDome": ball(False), "SM_FxShell": ball(True),
}


def look(name):
    m = bpy.data.materials.new("Fx")
    m.use_nodes = True
    s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    if "Ice" in name or "Shard" in name:
        s.inputs["Base Color"].default_value = (0.72, 0.88, 0.96, 1)
        s.inputs["Roughness"].default_value = 0.06
        s.inputs["Transmission Weight"].default_value = 0.9
        s.inputs["IOR"].default_value = 1.31
    elif "Blade" in name:
        s.inputs["Base Color"].default_value = (0.5, 0.53, 0.57, 1)
        s.inputs["Metallic"].default_value = 1
        s.inputs["Roughness"].default_value = 0.28
    else:
        s.inputs["Base Color"].default_value = (0.09, 0.09, 0.09, 1)
        s.inputs["Roughness"].default_value = 0.8
    return m


os.makedirs(OUT, exist_ok=True)
wanted = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
wanted = [n for a in wanted for n in a.split(",") if n] or list(BUILD)
for name in wanted:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    bm, smooth = BUILD[name]()
    for f in bm.faces:
        f.smooth = smooth
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(look(name))
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_add(type="TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=ob.modifiers[0].name)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_ALL", bake_anim=False, mesh_smooth_type="FACE", axis_forward="Y", axis_up="Z")
    box = [Vector(c) for c in ob.bound_box]
    lo, hi = Vector(map(min, *box)), Vector(map(max, *box))
    print("HV %s: %d triangles, %s to %s" % (name, len(mesh.polygons), tuple(map(round, lo)), tuple(map(round, hi))))
    if name in ("SM_FxDome", "SM_FxShell"):
        continue
    mid, size = (lo + hi) / 2, (hi - lo).length
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.30, 0.36, 0.44, 1)
    scene.world = world
    bpy.ops.mesh.primitive_plane_add(size=size * 8, location=(mid.x, mid.y, lo.z - 0.5))
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4
    sun.rotation_euler = (0.8, 0.35, 0.6)
    scene.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.clip_end = 20000
    cam.location = mid + Vector((0.7, -0.95, 0.75 if "Slab" in name or "Blade" in name else 0.32)).normalized() * size * 1.35
    cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    scene.render.filepath = os.path.join(OUT, "Preview_%s.png" % name)
    bpy.ops.render.render(write_still=True)
