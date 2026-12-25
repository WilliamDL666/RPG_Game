"""Builds the streets as tiling pieces (centimetres, Unreal axes: X along the road, Y to the right, Z up) and exports them to SourceArt/City/Ground.

  .\\Scripts\\test\\blender.ps1 blender_build_ground.py -- [SM_Gr_Zebra ...] [look]        look = also render previews to Saved/Look

Everything that lies on a road uses the road's own origin (the middle of the road, z = 0 at the crown), so a marking is placed with the
same transform as the slab under it and only x differs. Traffic drives along +X at y > 0; turn a piece by 180 degrees for the other side.
What the materials read: UV0 = flags of the pavement (or metres on kerbs and plates), UV1.y = metres from the middle of the road, vertex green 0 = traffic lanes,
vertex red = 0 at the rim of paint and 1 three centimetres inside. See build_ground_materials.py."""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "SourceArt", "City", "Ground")
LENGTH, HALF, CROWN, LIFT, RIM = 4000.0, 900.0, 6.0, 0.6, 3.0
LANE, LINE = 320.0, 12.0


def fall(y):
    """Height of the road at y: a crown in flat strips a metre wide. Markings are cut at the same lines, so they lie flush."""
    a = min(abs(y), HALF) / 100
    i = min(int(a), 8)
    f = lambda k: -CROWN * (k / 9.0) ** 2
    return f(i) + (f(i + 1) - f(i)) * (a - i)


class Piece:
    def __init__(self):
        self.bm = bmesh.new()
        self.slots = []
        self.uv0, self.uv1 = self.bm.loops.layers.uv.new("UV0"), self.bm.loops.layers.uv.new("UV1")
        self.col = self.bm.loops.layers.float_color.new("Col")

    def slot(self, name):
        if name not in self.slots: self.slots.append(name)
        return self.slots.index(name)

    def face(self, slot, points, uv=None, color=(1, 1, 1), smooth=False):
        """One polygon; color is one colour or one per corner, uv one pair per corner."""
        f = self.bm.faces.new([self.bm.verts.new(p) for p in points])
        f.material_index, f.smooth = self.slot(slot), smooth
        for i, l in enumerate(f.loops):
            c = color[i] if isinstance(color[0], (tuple, list)) else color
            l[self.col] = (*c, 1)
            if uv: l[self.uv0].uv = uv[i]
        return f

    # ---- paint
    def rect(self, x0, x1, y0, y1, slot="PaintWhite", z=LIFT, open_ends=False):
        """A painted rectangle: a rim where the paint is worn, and the middle."""
        r = min(RIM, (x1 - x0) / 2.5, (y1 - y0) / 2.5)
        xs, ys = ([x0, x1] if open_ends else [x0, x0 + r, x1 - r, x1]), [y0, y0 + r, y1 - r, y1]
        edge = lambda x, y: 0.0 if y in (y0, y1) or (not open_ends and x in (x0, x1)) else 1.0
        for a, b in zip(xs, xs[1:]):
            for c, d in zip(ys, ys[1:]):
                q = [(a, c), (b, c), (b, d), (a, d)]
                if edge(*q[0]) + edge(*q[2]) < edge(*q[1]) + edge(*q[3]): q = q[1:] + q[:1]
                self.face(slot, [(*p, z) for p in q], color=[(edge(*p), 0, 0) for p in q])

    def shape(self, outline, slot="PaintWhite", z=LIFT, rim=RIM):
        """A painted polygon (points anticlockwise seen from above in Unreal's left-handed view, any order works)."""
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
        pts = [Vector((*p, 0)) for p in (outline if area > 0 else outline[::-1])]
        inner = []
        for a, b, c in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
            u, v = (b - a).normalized(), (c - b).normalized()
            n, m = Vector((-u.y, u.x, 0)), Vector((-v.y, v.x, 0))
            t = (n + m)
            t = t / max(0.35, t.length_squared / 2) if t.length > 0.01 else n
            inner.append(b + t * rim)
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            self.face(slot, [(p.x, p.y, z) for p in (pts[i], pts[j], inner[j], inner[i])], color=[(0, 0, 0), (0, 0, 0), (1, 0, 0), (1, 0, 0)])
        self.face(slot, [(p.x, p.y, z) for p in inner], color=(1, 0, 0))

    def stroke(self, path, width, tall=1.0, closed=False, **kw):
        """A line of the given width through the points; tall stretches everything along x, the way road letters are drawn."""
        pts = [Vector((p[0], p[1])) for p in path]
        left, right, n = [], [], len(pts)
        for i, p in enumerate(pts):
            a = pts[i - 1] if i or closed else None
            b = pts[(i + 1) % n] if i < n - 1 or closed else None
            u = (p - a).normalized() if a is not None else (b - p).normalized()
            v = (b - p).normalized() if b is not None else u
            nu, nv = Vector((-u.y, u.x)), Vector((-v.y, v.x))
            t = nu + nv
            t = t / (t.length_squared / 2) * width / 2
            left.append(p + t), right.append(p - t)
        up = lambda q: (q.x * tall, q.y)
        if not closed:
            return self.shape([up(q) for q in left + right[::-1]], **kw)
        rim, slot, z = kw.get("rim", RIM), kw.get("slot", "PaintWhite"), kw.get("z", LIFT)
        for i in range(n):
            j = (i + 1) % n
            for s in range(3):      # rim, middle, rim
                cut = (0, rim / width, 1 - rim / width, 1)
                at = lambda k, c: (*up(left[k].lerp(right[k], cut[c])), z)
                e = lambda c: (0.0 if c in (0, 3) else 1.0, 0, 0)
                self.face(slot, [at(i, s), at(j, s), at(j, s + 1), at(i, s + 1)], color=[e(s), e(s), e(s + 1), e(s + 1)])

    def text(self, word, x, y, height=244.0, width=44.0, gap=15.0, **kw):
        """Tall road letters read by a driver heading +X: tops far away, first letter on the left (smaller y)."""
        w, k, line = width, 2.0, 12.5
        h, i0 = height / k, line / 2
        total = len(word) * w + (len(word) - 1) * gap
        z = kw.pop("z", LIFT)
        for i, ch in enumerate(word):
            x0, y0 = x / k - h / 2, y - total / 2 + i * (w + gap)
            P = lambda pts: [(x0 + b * (h - line) + i0, y0 + a * (w - line) + i0) for a, b in pts]
            c, d = 0.30, 0.11         # cut corners across and along
            draw = lambda pts, closed=False, up=0.0: self.stroke(P(pts), line, k, closed, z=z + up, **kw)
            if ch == "O": draw([(c, 0), (1 - c, 0), (1, d), (1, 1 - d), (1 - c, 1), (c, 1), (0, 1 - d), (0, d)], True)
            elif ch == "N": draw([(0, -0.055), (0, 1.055)]), draw([(1, -0.055), (1, 1.055)]), draw([(0.03, 0.97), (0.97, 0.03)], up=0.06)
            elif ch == "L": draw([(0, 1.055), (0, 0), (1.12, 0)])
            elif ch == "Y": draw([(0.5, -0.055), (0.5, 0.47)]), draw([(-0.02, 1.05), (0.5, 0.42), (1.02, 1.05)], up=0.06)
            elif ch == "B":
                draw([(0, 0), (0.70, 0), (1, d), (1, 0.52 - d), (0.70, 0.52), (0, 0.52)], True)
                draw([(0, 0.52), (0.66, 0.52), (0.94, 0.52 + d), (0.94, 1 - d), (0.66, 1), (0, 1)], True, 0.06)
            elif ch == "U": draw([(0, 1.055), (0, d), (c, 0), (1 - c, 0), (1, d), (1, 1.055)])
            elif ch == "S": draw([(1, 0.80), (1, 1 - d), (1 - c, 1), (c, 1), (0, 1 - d), (0, 0.52 + d), (c, 0.52), (1 - c, 0.50), (1, 0.50 - d), (1, d), (1 - c, 0), (c, 0), (0, d), (0, 0.20)])

    # ---- solids
    def kerb(self, path, outward, tops, rng, slot="Kerb", bottom=-22.0):
        """One kerb stone along path (points on the road face at ground level), with its own colour and piece of granite.
        outward = unit vectors towards the road, tops = height of the top at each point."""
        profile = lambda t: [(0.9, bottom), (0.0, t - 2.6), (-0.35, t - 1.3), (-1.2, t - 0.4), (-2.6, t), (-13.6, t), (-14.6, t - 0.3), (-14.9, t - 1.2), (-14.9, bottom)]
        tone, du, dv = rng.random(), rng.random() * 9, rng.random() * 9
        rows, along = [], 0.0
        for i, (p, o, t) in enumerate(zip(path, outward, tops)):
            if i: along += (Vector(p) - Vector(path[i - 1])).length
            row, round_ = [], 0.0
            prof = profile(t)
            for k, (d, z) in enumerate(prof):
                if k: round_ += math.hypot(d - prof[k - 1][0], z - prof[k - 1][1])
                row.append(((p[0] + o[0] * d, p[1] + o[1] * d, z), (du + along / 100, dv + round_ / 100)))
            rows.append(row)
        c = (1, tone, 1)
        for a, b in zip(rows, rows[1:]):
            for k in range(len(a) - 1):
                self.face(slot, [a[k][0], b[k][0], b[k + 1][0], a[k + 1][0]], [a[k][1], b[k][1], b[k + 1][1], a[k + 1][1]], c, smooth=True)
        for row in (rows[0], rows[-1]):
            self.face(slot, [q[0] for q in row], [q[1] for q in row], c)

    def disc(self, slot, x, y, z0, z1, r0, r1, sides, color):
        ring = lambda r, z: [(x + r * math.cos(2 * math.pi * i / sides), y + r * math.sin(2 * math.pi * i / sides), z) for i in range(sides)]
        a, b = ring(r0, z0), ring(r1, z1)
        uv = lambda pts: [(p[0] / 100, p[1] / 100) for p in pts]
        self.face(slot, b, uv(b), color)
        for i in range(sides):
            j = (i + 1) % sides
            q = [a[i], a[j], b[j], b[i]]
            self.face(slot, q, uv(q), color)

    def box(self, slot, x0, x1, y0, y1, z0, z1, color, chamfer=0.4):
        c = chamfer
        low = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)]
        mid = [(p[0], p[1], z1 - c) for p in low]
        top = [(x0 + c, y0 + c, z1), (x1 - c, y0 + c, z1), (x1 - c, y1 - c, z1), (x0 + c, y1 - c, z1)]
        uv = lambda pts: [(p[0] / 100, p[1] / 100) for p in pts]
        self.face(slot, top, uv(top), color)
        for a, b in ((low, mid), (mid, top)):
            for i in range(4):
                j = (i + 1) % 4
                q = [a[i], a[j], b[j], b[i]]
                self.face(slot, q, uv(q), color)

    # ---- finishing
    def drape(self):
        """Cuts the piece where the crown bends and lets it down onto the road."""
        for k in range(-8, 9):
            geom = list(self.bm.verts) + list(self.bm.edges) + list(self.bm.faces)
            bmesh.ops.bisect_plane(self.bm, geom=geom, dist=1e-4, plane_co=(0, k * 100.0, 0), plane_no=(0, 1, 0))
        for v in self.bm.verts: v.co.z += fall(v.co.y)
        self.road = True

    def export(self, name):
        bm = self.bm
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        flat = getattr(self, "road", False)
        for f in bm.faces:
            for l in f.loops: l[self.uv1].uv = (l.vert.co.x / 100, l.vert.co.y / 100)
        if name in ("SM_Gr_Cross", "SM_Gr_Lot", "SM_Gr_WalkCorner"):
            for f in bm.faces:
                for l in f.loops: l[self.uv1].uv = (0, 50)
        if flat:                                    # everything on the road faces up
            bm.normal_update()
            for f in bm.faces:
                if f.normal.z < 0: f.normal_flip()
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)
        # Unreal mirrors Y and flips V on import.
        for v in bm.verts: v.co.y = -v.co.y
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        for f in bm.faces:
            for l in f.loops:
                for layer in (self.uv0, self.uv1): l[layer].uv = (l[layer].uv[0], 1 - l[layer].uv[1])
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        for s in self.slots: mesh.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        if flat:
            mesh.shade_smooth()
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        for o in bpy.context.scene.objects: o.select_set(o is ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                                 bake_anim=False, mesh_smooth_type="FACE", colors_type="LINEAR", use_tspace=False)
        box = [Vector(c) for c in ob.bound_box]
        lo, hi = [min(c[i] for c in box) for i in range(3)], [max(c[i] for c in box) for i in range(3)]
        print("HV %s: %d triangles, slots %s, x %.0f..%.0f y %.0f..%.0f z %.1f..%.1f" % (
            name, sum(len(p.vertices) - 2 for p in mesh.polygons), self.slots, lo[0], hi[0], -hi[1], -lo[1], lo[2], hi[2]))
        return ob


# ---------------------------------------------------------------- roads
def road():
    p = Piece()
    p.face("Asphalt", [(0, -HALF, 0), (LENGTH, -HALF, 0), (LENGTH, HALF, 0), (0, HALF, 0)], color=(1, 0, 1))
    p.drape()
    return p


def cross():
    """The two crowns die away towards the middle, and every edge meets the end of a road slab."""
    p = Piece()
    g = [k * 100.0 for k in range(-9, 10)]
    z = lambda x, y: -CROWN * (fall(x) / -CROWN) * (fall(y) / -CROWN)
    for a, b in zip(g, g[1:]):
        for c, d in zip(g, g[1:]):
            p.face("Asphalt", [(x, y, z(x, y)) for x, y in ((a, c), (b, c), (b, d), (a, d))], color=(1, 1, 1))
    p.road = True
    return p


def lot():
    p = Piece()
    p.face("Asphalt", [(-2000, -2000, 0), (2000, -2000, 0), (2000, 2000, 0), (-2000, 2000, 0)], color=(1, 1, 1))
    p.road = True
    return p


# ---------------------------------------------------------------- markings
def lane_dash():
    p, step = Piece(), LENGTH / 3
    for side in (-1, 1):
        for k in range(3):
            x = step * (k + 0.5)
            p.rect(x - 152, x + 152, side * LANE - LINE / 2, side * LANE + LINE / 2)
    p.drape()
    return p


def centre_line():
    p = Piece()
    for y in (-LINE, LINE): p.rect(0, LENGTH, y - LINE / 2, y + LINE / 2, "PaintYellow", open_ends=True)
    p.drape()
    return p


def park_line():
    p = Piece()
    for side in (-1, 1):
        y = side * 2 * LANE
        p.rect(0, LENGTH, y - 5, y + 5, open_ends=True)
        for k in range(6):            # bays of 6.7 m
            x, a, b = LENGTH / 6 * (k + 0.5), y + side * 5, y + side * 62
            p.rect(x - 5, x + 5, min(a, b), max(a, b))
    p.drape()
    return p


def stop_line():
    p = Piece()
    p.rect(-23, 23, 26, 872, "Crosswalk")
    p.drape()
    return p


def zebra():
    p = Piece()
    for x0, x1 in ((-175, -145), (145, 175)): p.rect(x0, x1, -884, 884, "Crosswalk")
    for k in range(18):
        y = -850 + k * 100.0
        p.rect(-145, 145, y - 24, y + 24, "Crosswalk")
    p.drape()
    return p


def arrow_straight(y=1.5 * LANE):
    p = Piece()
    p.shape([(-150, y - 8), (22, y - 8), (6, y - 37), (150, y), (6, y + 37), (22, y + 8), (-150, y + 8)])
    p.drape()
    return p


def arrow_left(y=0.5 * LANE):
    p, o = Piece(), y + 14
    p.shape([(-150, o + 8), (45, o + 8), (78, o + 2), (96, o - 16), (98, o - 34), (150, o - 28), (84, o - 92), (18, o - 40), (66, o - 36), (62, o - 20), (42, o - 9), (22, o - 8), (-150, o - 8)])
    p.drape()
    return p


def text_only(y=0.5 * LANE):
    p = Piece()
    p.text("ONLY", 0, y)
    p.drape()
    return p


def bus_lane():
    p, a, b = Piece(), LANE + 6, 2 * LANE - 5
    p.rect(0, LENGTH, a, b, "PaintBus", 0.45, open_ends=True)
    p.rect(0, LENGTH, LANE - 8, LANE + 8, z=0.95, open_ends=True)
    for x, word in ((2200, "BUS"), (2700, "ONLY")): p.text(word, x, 1.5 * LANE, width=46, gap=18, z=0.95)
    p.drape()
    return p


def bike_lane():
    p, a, b = Piece(), 690, 868
    y = (a + b) / 2
    p.rect(0, LENGTH, a, b, "PaintBike", 0.45, open_ends=True)
    for c in (a, b): p.rect(0, LENGTH, c - 6, c + 6, z=0.95, open_ends=True)
    # The rider's own mark: two wheels, a frame, and a chevron that points the way.
    x, k = 2000.0, 1.35
    P = lambda pts: [((x + u) / k, y + v) for u, v in pts]
    wheel = lambda cv: [((x - 40) / k + 19 * math.cos(2 * math.pi * i / 16), y + cv + 19 * math.sin(2 * math.pi * i / 16)) for i in range(16)]
    for cv in (-33, 33): p.stroke(wheel(cv), 5.5, k, True, z=0.95, rim=1.6)
    for pts, up in (([(-40, -33), (2, -14), (2, 22)], 0.0), ([(2, 20), (-40, 33)], 0.05), ([(-40, -33), (-42, -4), (2, 20)], 0.10), ([(-42, -4), (10, -17)], 0.15),
                    ([(10, -27), (10, -8)], 0.2), ([(0, 22), (16, 25), (18, 36)], 0.2)):
        p.stroke(P(pts), 5.0, k, z=0.95 + up, rim=1.5)
    for u in (130, 175): p.stroke(P([(u, -34), (u + 38, 0), (u, 34)]), 9.0, k, z=0.95, rim=2.2)
    p.drape()
    return p


# ---------------------------------------------------------------- pavement
KERB, FLAG = 15.0, 145.0


def walk():
    p, rng = Piece(), random.Random(7)
    n = 5
    for k in range(n):
        x0, x1 = k * 1000 / n + 0.35, (k + 1) * 1000 / n - 0.35
        t, s = 15 + rng.uniform(-0.25, 0.15), rng.uniform(-0.25, 0.25)
        p.kerb([(x0, s), (x1, s + rng.uniform(-0.15, 0.15))], [(0, -1)] * 2, [t, t + rng.uniform(-0.12, 0.12)], rng)
    p.face("Kerb", [(0, 0.8, 9), (1000, 0.8, 9), (1000, 16, 9), (0, 16, 9)], [(0, 0), (10, 0), (10, .15), (0, .15)], (1, 0, 1))      # what shows in the gaps
    # Flags have settled a little, each its own way: the street lights break up in them when it is wet.
    L, W = 1000 / 7.0, FLAG
    for i in range(7):
        for j in range(3):
            x0, x1, y0, y1 = i * L, (i + 1) * L, KERB + j * W, KERB + (j + 1) * W
            z, sx, sy = 14.92 + rng.uniform(-0.22, 0.12), rng.uniform(-0.0032, 0.0032), rng.uniform(-0.0032, 0.0032)
            top = lambda x, y: z + (x - x0 - L / 2) * sx + (y - y0 - W / 2) * sy
            r = 0.9
            inner = [(x0 + r, y0 + r), (x1 - r, y0 + r), (x1 - r, y1 - r), (x0 + r, y1 - r)]
            outer = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            uv = lambda q: (q[0] / L, (q[1] - KERB) / W)
            p.face("Sidewalk", [(*q, top(*q)) for q in inner], [uv(q) for q in inner])
            for a in range(4):
                b = (a + 1) % 4
                q = [outer[a], outer[b], inner[b], inner[a]]
                p.face("Sidewalk", [(*q[0], 14.2), (*q[1], 14.2), (*q[2], top(*q[2])), (*q[3], top(*q[3]))], [uv(c) for c in q])
    skirt(p, [(0, 1), (0, 450), (1000, 450), (1000, 1)])
    return p


def skirt(p, path, top=14.2):
    """Closes the open sides, in case nothing is built against them."""
    for a, b in zip(path, path[1:]):
        n = (Vector(b) - Vector(a)).length / 145
        p.face("Sidewalk", [(*a, top), (*b, top), (*b, -22), (*a, -22)], [(0.02, 0.5), (0.02 + n, 0.5), (0.02 + n, 0.75), (0.02, 0.75)])


def corner():
    """A corner of 4.5 m: origin where the two kerb lines meet, pavement towards +X +Y, a ramp with a warning plate on the diagonal."""
    p, rng = Piece(), random.Random(21)
    R, S, d = 360.0, 450.0, math.sqrt(0.5)
    C = Vector((R, R))
    half, flare, run, lip = 78.0, 105.0, 215.0, -4.4

    def height(x, y):
        out, side = (R - x + R - y) * d, abs(x - y) * d              # towards the road on the diagonal, and across it
        ramp = min(15.0, lip + max(0.0, R - out) * (15 - lip) / run)
        t = max(0.0, min(1.0, (side - half) / flare))
        return ramp + (15 - ramp) * t

    # Road surface out to the sharp corner.
    arc = [(R + R * math.cos(a), R + R * math.sin(a)) for a in (math.pi + math.pi / 2 * i / 24 for i in range(25))]      # from (0, R) round to (R, 0)
    for a, b in zip(arc, arc[1:]): p.face("Asphalt", [(0, 0, -CROWN), (*b, -CROWN), (*a, -CROWN)], [(0, 0)] * 3, (1, 1, 1))
    for quad in ([(0, R), (6, R), (6, S), (0, S)], [(R, 0), (S, 0), (S, 6), (R, 6)]):
        p.face("Asphalt", [(*q, -CROWN - 0.3) for q in quad], [(0, 0)] * 4, (1, 1, 1))
    for a, b in zip(arc, arc[1:]):                                   # and a hand's breadth under the kerb
        q = [a, b, tuple(C + (Vector(b) - C) * 0.97), tuple(C + (Vector(a) - C) * 0.97)]
        p.face("Asphalt", [(*c, -CROWN - 0.05) for c in q], [(0, 0)] * 4, (1, 1, 1))

    # Kerb stones round the bend.
    path = [((0, S), (-1, 0)), ((0, R), (-1, 0))]
    stones, gap = 8, 0.35 / R
    for k in range(stones):
        a0, a1 = math.pi + math.pi / 2 * k / stones + gap, math.pi + math.pi / 2 * (k + 1) / stones - gap
        angles = [a0 + (a1 - a0) * i / 6 for i in range(7)]
        o = [(math.cos(a), math.sin(a)) for a in angles]
        pts = [(R + R * u, R + R * v) for u, v in o]
        p.kerb(pts, o, [height(R + (R - 8) * u, R + (R - 8) * v) for u, v in o], rng)
    p.kerb([(0, S - 0.35), (0, R + 0.35)], [(-1, 0)] * 2, [15, 15], rng)
    p.kerb([(R + 0.35, 0), (S - 0.35, 0)], [(0, -1)] * 2, [15, 15], rng)

    # The slab: rings round the bend, and the two straight ends.
    uv = lambda x, y: ((x - KERB) / FLAG, (y - KERB) / FLAG)
    rings, rays = [R - KERB - (R - KERB) * (i / 22.0) for i in range(23)], 48
    at = lambda i, k: (R - rings[i] * math.cos(math.pi / 2 * k / rays), R - rings[i] * math.sin(math.pi / 2 * k / rays))
    for i in range(22):
        for k in range(rays):
            q = [at(i, k), at(i, k + 1), at(i + 1, k + 1), at(i + 1, k)]
            if i == 21: q = q[:3]
            p.face("Sidewalk", [(*c, height(*c)) for c in q], [uv(*c) for c in q], smooth=True)
    for x0, x1, y0, y1 in ((R, S, KERB, S), (KERB, R, R, S)):
        q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        p.face("Sidewalk", [(*c, 15) for c in q], [uv(*c) for c in q])
    skirt(p, [(0, S), (S, S), (S, 0)], 14.9)

    # The warning plate: rows of blunt domes a foot can feel.
    ex, ey = Vector((-d, -d)), Vector((d, -d))                       # down the ramp, and across it
    base = C + ex * (R - KERB - 13)
    put = lambda u, v, z: (lambda q: (q.x, q.y, height(q.x, q.y) + z))(base - ex * u + ey * v)
    deep, wide = 61.0, 2 * half - 4
    top = [put(0.5, -wide / 2 + 0.5, 0.55), put(deep - 0.5, -wide / 2 + 0.5, 0.55), put(deep - 0.5, wide / 2 - 0.5, 0.55), put(0.5, wide / 2 - 0.5, 0.55)]
    low = [put(0, -wide / 2, -0.4), put(deep, -wide / 2, -0.4), put(deep, wide / 2, -0.4), put(0, wide / 2, -0.4)]
    c = (1, 0.5, 1)
    p.face("Tactile", top, [(0, 0), (0.6, 0), (0.6, 1.5), (0, 1.5)], c)
    for i in range(4): p.face("Tactile", [low[i], low[(i + 1) % 4], top[(i + 1) % 4], top[i]], [(0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1)], c)
    for i in range(10):
        for j in range(25):
            u, v = 3.5 + i * 6.0, -72 + j * 6.0
            ring = lambda r, z: [put(u + r * math.cos(math.pi / 4 * k), v + r * math.sin(math.pi / 4 * k), 0.55 + z) for k in range(8)]
            a, b = ring(1.25, 0), ring(0.7, 0.52)
            m = lambda k: (u / 100 + 0.01 * k, v / 100 + 1)
            p.face("Tactile", b, [m(k) for k in range(8)], c)
            for k in range(8): p.face("Tactile", [a[k], a[(k + 1) % 8], b[(k + 1) % 8], b[k]], [m(0), m(1), m(1), m(0)], c, smooth=True)
    return p


# ---------------------------------------------------------------- leaves and litter in the gutter
def tint(r, g, b): return (math.sqrt(r), math.sqrt(g), math.sqrt(b))


def gutter():
    p, rng = Piece(), random.Random(3)
    dead = [(0.34, 0.19, 0.045), (0.40, 0.25, 0.05), (0.23, 0.105, 0.035), (0.155, 0.075, 0.035), (0.11, 0.065, 0.040), (0.26, 0.055, 0.025), (0.17, 0.16, 0.05), (0.085, 0.060, 0.045)]

    def leaf(x, y, size, kind):
        yaw, m = rng.uniform(0, 6.28), rng.choice(dead)
        c = tint(*[v * rng.uniform(0.75, 1.2) for v in m])
        rib = tuple(min(1, v * 1.12) for v in c)
        turn = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(rng.uniform(-0.35, 0.35), 3, "X") @ Matrix.Rotation(rng.uniform(-0.12, 0.35), 3, "Y")
        fold, curl = rng.uniform(0.05, 0.55), rng.uniform(-0.2, 0.9)
        half = {"oval": [(0, 0.03), (0.15, 0.17), (0.38, 0.27), (0.62, 0.23), (0.84, 0.10), (1, 0.0)],
                "plane": [(0, 0.05), (0.10, 0.30), (0.22, 0.50), (0.34, 0.24), (0.50, 0.44), (0.62, 0.22), (0.80, 0.16), (1, 0.0)],
                "fan": [(0, 0.02), (0.45, 0.05), (0.62, 0.34), (0.80, 0.50), (0.96, 0.34), (1, 0.06)]}[kind]
        spot = lambda l, w, s: turn @ Vector(((l - 0.5) * size, s * w * size, (fold * w + curl * (l - 0.5) ** 2) * size))
        low = min((spot(l, w, s)).z for l, w in half for s in (-1, 1))
        ground = fall(y) + 0.15 - low * 0.92
        put = lambda l, w, s: tuple(spot(l, w, s) + Vector((x, y, ground)))
        for (l0, w0), (l1, w1) in zip(half, half[1:]):
            for s in (-1, 1):
                q = [put(l0, 0, s), put(l1, 0, s), put(l1, w1, s), put(l0, w0, s)]
                p.face("Litter", q if w1 > 0 else q[:2] + q[3:], None, [rib, rib, c, c] if w1 > 0 else [rib, rib, c], smooth=True)

    def scrap(x, y, a, b, color, crumple):
        yaw, n = rng.uniform(0, 6.28), 5
        turn = Matrix.Rotation(yaw, 3, "Z")
        h = [[rng.uniform(0, crumple) for _ in range(n + 1)] for _ in range(n + 1)]
        put = lambda i, j: tuple(turn @ Vector(((i / n - 0.5) * a * (1 - h[j][i] * 0.03), (j / n - 0.5) * b, 0)) + Vector((x, y, fall(y) + 0.2 + h[i][j])))
        for i in range(n):
            for j in range(n):
                k = rng.uniform(0.86, 1.05)
                p.face("Litter", [put(i, j), put(i + 1, j), put(i + 1, j + 1), put(i, j + 1)], None, tint(*[v * k for v in color]))

    def stub(x, y):
        a, l, r = rng.uniform(0, 3.14), rng.uniform(2.2, 3.2), 0.39
        u, s = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        ring = lambda t: [tuple(Vector((x, y, fall(y) + r + 0.05)) + u * t + s * r * math.cos(k * math.pi / 3) + Vector((0, 0, r * math.sin(k * math.pi / 3)))) for k in range(6)]
        for t0, t1, c in ((0, l * 0.55, (0.50, 0.24, 0.07)), (l * 0.55, l, (0.62, 0.60, 0.55))):
            A, B = ring(t0), ring(t1)
            for k in range(6): p.face("Litter", [A[k], A[(k + 1) % 6], B[(k + 1) % 6], B[k]], None, tint(*c), smooth=True)
        p.face("Litter", ring(l), None, tint(0.05, 0.045, 0.04))

    drifts = [(rng.uniform(100, 3900), rng.uniform(60, 190), rng.uniform(0.5, 1.6)) for _ in range(9)]
    for _ in range(430):
        if rng.random() < 0.72:
            x0, s, _w = rng.choices(drifts, [d[2] for d in drifts])[0]
            x, y = rng.gauss(x0, s), 897 - abs(rng.gauss(0, 13 + s * 0.05)) - 4
        else:
            x, y = rng.uniform(10, 3990), 893 - min(150, rng.expovariate(1 / 42))
        if 12 < x < 3988: leaf(x, y, rng.uniform(4.5, 12.5), rng.choices(["oval", "plane", "fan"], [6, 3, 2])[0])
    for _ in range(46): stub(rng.uniform(20, 3980), 894 - min(120, rng.expovariate(1 / 25)))
    for a, b, c, h in ((7.5, 19, (0.62, 0.61, 0.57), 1.6), (7.5, 14, (0.60, 0.59, 0.56), 2.4), (12, 12, (0.55, 0.53, 0.48), 2.2), (21, 28, (0.42, 0.41, 0.38), 1.8), (8, 16, (0.35, 0.05, 0.03), 1.5),
                       (6, 11, (0.03, 0.09, 0.24), 1.0), (15, 9, (0.30, 0.21, 0.12), 1.4), (18, 13, (0.52, 0.50, 0.44), 2.6)):
        scrap(rng.uniform(100, 3900), 885 - rng.uniform(0, 60), a, b, c, h)
    for _ in range(2):          # lids of coffee cups
        x, y = rng.uniform(200, 3800), 886 - rng.uniform(0, 30)
        p.disc("Litter", x, y, fall(y), fall(y) + 1.1, 4.6, 4.4, 20, tint(0.62, 0.62, 0.60))
        p.disc("Litter", x, y, fall(y) + 1.1, fall(y) + 1.6, 3.7, 3.5, 20, tint(0.55, 0.55, 0.53))
    for _ in range(9):          # bottle caps
        x, y = rng.uniform(100, 3900), 890 - rng.uniform(0, 45)
        p.disc("Litter", x, y, fall(y), fall(y) + 0.6, 1.5, 1.3, 10, tint(*rng.choice([(0.35, 0.30, 0.10), (0.30, 0.03, 0.03), (0.30, 0.31, 0.33)])))
    return p


# ---------------------------------------------------------------- iron in the road
def manhole():
    """Cast iron lid, 82 cm with its frame. Origin on the road surface."""
    p = Piece()
    iron, worn, dirt = tint(0.085, 0.075, 0.068), tint(0.17, 0.155, 0.142), tint(0.022, 0.019, 0.017)
    n = 64
    ring = lambda r, z: [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]
    rows = [(41, -4), (41, 0.25), (40.4, 0.55), (35.2, 0.6), (34.8, 0.4), (34.7, -0.6), (34.1, -0.6), (34.0, 0.35), (33.6, 0.6), (30.6, 0.6), (30.3, 0.0)]
    for (r0, z0), (r1, z1) in zip(rows, rows[1:]):
        a, b = ring(r0, z0), ring(r1, z1)
        c = dirt if z0 < 0 and z1 < 0.4 and r0 < 40 else worn if min(z0, z1) > 0.5 else iron
        for i in range(n):
            j = (i + 1) % n
            p.face("Iron", [a[i], a[j], b[j], b[i]], None, c)
    p.face("Iron", ring(30.3, 0.0), None, dirt)
    for i in range(-6, 7):
        for j in range(-6, 7):
            x, y = i * 4.7, j * 4.7
            if math.hypot(x, y) > 27.6 or (abs(i) == 4 and j == 0): continue
            p.box("Iron", x - 1.6, x + 1.6, y - 1.6, y + 1.6, -0.1, 0.6, worn, 0.3)
    return p


def drain():
    """A gutter grate for a catch basin, at the kerb of the road (origin = road origin, so place it like a marking)."""
    p = Piece()
    y0, y1, w = 828.0, 896.0, 46.0
    iron, worn, pit = tint(0.080, 0.070, 0.062), tint(0.165, 0.15, 0.137), (0.03, 0.03, 0.03)
    z = lambda y: fall(y)
    b = z(y0)
    p.face("Iron", [(-w, y0, b + 0.35), (w, y0, b + 0.35), (w, y1, b + 0.35), (-w, y1, b + 0.35)], None, pit)
    for a in ((-w, w, y0, y0 + 5), (-w, w, y1 - 5, y1), (-w, -w + 5, y0 + 5, y1 - 5), (w - 5, w, y0 + 5, y1 - 5)): p.box("Iron", *a, b - 5, b + 1.3, iron)
    for k in range(13): p.box("Iron", -w + 9 + k * 6.35, -w + 9 + k * 6.35 + 2.6, y0 + 5, y1 - 5, b + 0.2, b + 1.25, worn, 0.35)
    for y in (y0 + 24, y0 + 44): p.box("Iron", -w + 5, w - 5, y - 1.2, y + 1.2, b + 0.2, b + 1.0, iron, 0.3)
    return p


BUILD = {"SM_Gr_Road_4000": road, "SM_Gr_Cross": cross, "SM_Gr_Lot": lot, "SM_Gr_Walk_1000": walk, "SM_Gr_WalkCorner": corner, "SM_Gr_LaneDash_4000": lane_dash,
         "SM_Gr_CentreLine_4000": centre_line, "SM_Gr_ParkLine_4000": park_line, "SM_Gr_StopLine": stop_line, "SM_Gr_Zebra": zebra, "SM_Gr_ArrowStraight": arrow_straight,
         "SM_Gr_ArrowLeft": arrow_left, "SM_Gr_TextOnly": text_only, "SM_Gr_BusLane_4000": bus_lane, "SM_Gr_BikeLane_4000": bike_lane, "SM_Gr_Gutter": gutter,
         "SM_Gr_Manhole": manhole, "SM_Gr_Drain": drain}


def look(ob):
    """A plain picture from above and one from low down, to check shapes without starting Unreal."""
    scene = bpy.context.scene
    for m in bpy.data.materials:
        m.use_nodes = True
        nodes, links = m.node_tree.nodes, m.node_tree.links
        bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        vc = nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        links.new(vc.outputs[0], bsdf.inputs["Base Color"])
    box = [Vector(c) for c in ob.bound_box]
    lo, hi = Vector([min(c[i] for c in box) for i in range(3)]), Vector([max(c[i] for c in box) for i in range(3)])
    mid, size = (lo + hi) / 2, max((hi - lo).length, 10)
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.5, 0.55, 0.62, 1)
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.rotation_euler = 3, (0.9, 0.2, 0.6)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.clip_end = 100000
    for o in (sun, cam): scene.collection.objects.link(o)
    scene.camera, scene.render.engine = cam, "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 24, True
    scene.render.resolution_x, scene.render.resolution_y = 1000, 640
    for tag, way, far in (("top", Vector((0.0001, 0.02, 1)), 1.0), ("low", Vector((-0.75, 0.55, 0.45)), 0.85)):
        cam.location = mid + way.normalized() * size * far
        cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(ROOT, "Saved", "Look", "%s_%s.png" % (ob.name, tag))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "Saved", "Look"), exist_ok=True)
    wanted = [a for a in args if a in BUILD] or list(BUILD)
    for name in wanted:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system = "METRIC"
        bpy.context.scene.unit_settings.scale_length = 0.01
        ob = BUILD[name]().export(name)
        if "look" in args: look(ob)
