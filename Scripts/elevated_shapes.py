"""Shapes and paints of the elevated railway (used by blender_build_elevated.py, elevated_stop.py and elevated_train.py): the street kit's Kit plus rivets, bent sheets,
sheets with holes and swept flanges. street_shapes.py and blender_build_street_kit.py are used from beside this file or from the street kit's copy, never changed."""
import json
import math
import os
import sys

from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if not os.path.exists(os.path.join(HERE, "street_shapes.py")):
    sys.path.insert(1, "E:/HeroVerseWork/kit/Scripts")
import blender_build_street_kit as street
from street_shapes import CONCRETE, FAR, GALV, IRON, PAINT, PLASTIC, STEEL, WOOD, X, Y, Z, Kit, look, ring_points, rounded, rounded_rect

OUT = os.path.join(HERE, "..", "SourceArt", "City", "Elevated")
STORE = os.path.join(HERE, "..", "Saved", "Elevated")
ATLAS = json.load(open(os.path.join(OUT, "Textures", "atlas.json")))

BRUSHED, ENAMEL = 7, 8               # two more finishes, known only to M_El_Solid: the train's clean steel and its glossy paint; grime gathers by the height above the rail

# Two coats of the same green: the frames have been repainted, the girders have bleached. INNER is what the street sees from below: chalky, it has to catch what little light there is.
GREEN = look(PAINT, (0.245, 0.350, 0.318), 0.50, 0.50)
GREEN_DK = look(PAINT, (0.235, 0.325, 0.298), 0.58, 0.40)
GREEN_LT = look(PAINT, (0.315, 0.425, 0.385), 0.52, 0.55)
INNER = look(PAINT, (0.350, 0.450, 0.415), 0.62, 0.45)
RUSTY = look(PAINT, (0.275, 0.375, 0.338), 0.58, 0.88)
IVORY = look(PAINT, (0.780, 0.735, 0.610), 0.46, 0.20)
SOFFIT = look(PAINT, (0.560, 0.585, 0.560), 0.55, 0.30)
ZINC, ZINC_DK = street.ZINC, street.ZINC_DK
INOX, INOX_DK, CHROME = street.INOX, street.INOX_DK, street.CHROME
BLACK, RUBBER, SOFT, DARK, CEMENT, OAK = street.BLACK, street.RUBBER, street.SOFT, street.DARK, street.CEMENT, street.OAK
CAST = look(IRON, (0.25, 0.245, 0.24), 0.60, 0.6)
YELLOW = look(PAINT, (0.86, 0.62, 0.10), 0.62, 0.42)
TIMBER = [look(WOOD, c, 0.88, 0.75) for c in ((0.47, 0.425, 0.375), (0.43, 0.385, 0.34), (0.50, 0.455, 0.40))]
SLAB = look(CONCRETE, (0.52, 0.51, 0.49), 0.80, 0.35)
WARM, DAYLIGHT = (1.0, 0.76, 0.46), (1.0, 0.93, 0.82)


class El(Kit):
    """The street kit's shapes plus rivets, bent sheets, sheets with holes and swept flanges."""

    def __init__(self, seed=1):
        super().__init__(seed)
        self.studs, self.cell = {}, 100.0      # first face of a rivet -> (head, axis)
        self.ramps = []                        # (first, last) face of walls whose light may only change with the height: any cut into triangles then shades smoothly
        self.even = {}                         # face -> shade, for sheets with holes (long slivers) and wide clean sheets
        self.period = 0.0                      # the piece repeats along x: its neighbours shade it too
        self.room, self.tubes = None, []       # inside a lit cabin every shape becomes part of its lining, shaded by the tubes on the ceiling

    def cabin(self, light=-0.6):
        """with k.cabin(): what is built now stands inside a lit room and is drawn by El_Print, its alpha is the light that falls on it."""
        k = self

        class Inside:
            def __enter__(self): k.room = light

            def __exit__(self, *_): k.room = None
        return Inside()

    def solid(self, lk, pts, nrm, uv, edge):
        if self.room is None:
            return super().solid(lk, pts, nrm, uv, edge)
        w = self.uv_of("white")
        self.face("El_Print", pts, nrm, [((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)] * len(pts), edge, (lk[2], self.room), lk[1])

    def tube_light(self, at, size, gain=1.0):
        """A strip of light on the ceiling, looking down."""
        self.tubes.append((self.stack[-1] @ Vector(at), size[0], gain))
        self.lamp(at, size, (1.0, 0.95, 0.86), -3.2, right=X, up=-Y)

    def uv_of(self, cell):
        x, y, w, h = ATLAS["cells"][cell]
        s = ATLAS["size"]
        return (x / s, 1 - (y + h) / s, (x + w) / s, 1 - y / s)

    def face(self, slot, *rest):
        super().face("El_Print" if slot == "St_Print" else slot, *rest)

    def block(self, low, high):
        q = [self.stack[-1] @ Vector((x, y, z)) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
        super().block([min(v[i] for v in q) for i in range(3)], [max(v[i] for v in q) for i in range(3)])

    def rivet(self, lk, at, axis, r=2.0, h=1.5):
        at, axis = Vector(at), Vector(axis).normalized()
        r, h = r * 0.84, min(h * 0.62, 0.95)           # a wide, low dome under many coats of paint
        u = axis.orthogonal().normalized()
        w = axis.cross(u)
        m = self.stack[-1]
        self.studs[len(self.faces)] = (m @ (at + axis * h), (m.to_3x3() @ axis).normalized())
        ring = [u * math.cos(math.pi / 3 * i) + w * math.sin(math.pi / 3 * i) for i in range(6)]
        for i in range(6):
            a, b = ring[i], ring[(i + 1) % 6]
            self.solid(lk, [at + a * r, at + b * r, at + axis * h], [a * 0.62 + axis * 0.78, b * 0.62 + axis * 0.78, axis], [(0, 0), (0.02, 0), (0.01, 0.02)], [(1.1, FAR, FAR, FAR)] * 3)

    def rivets(self, lk, a, b, step, axis, r=2.0, h=1.5, ends=False):
        """A row of rivets; without ends it starts half a step in, so that rows meet at a joint."""
        a, b = Vector(a), Vector(b)
        n = max(1, round((b - a).length / step))
        for i in range(n + 1 if ends else n):
            self.rivet(lk, a.lerp(b, (i if ends else i + 0.5) / n), axis, r, h)

    def sheet(self, lk, place, nu, nv, normal=None, edge=None, size=None, slot=None, light=0.0):
        """A bent sheet: place(u, v) for u, v in 0..1. normal and edge may be functions of u, v; the face looks where normal does."""
        pts = [[Vector(place(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
        su = size[0] if size else (pts[0][-1] - pts[0][0]).length
        sv = size[1] if size else (pts[-1][0] - pts[0][0]).length
        off = self.offset()
        want = normal if callable(normal) else (lambda u, v: normal)
        for j in range(nv):
            for i in range(nu):
                c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                q = [pts[b][a] for a, b in c]
                g = (q[2] - q[0]).cross(q[3] - q[1])
                if g.length < 1e-6:
                    continue
                w = [Vector(want(a / nu, b / nv)) for a, b in c]
                if g.dot(sum(w, Vector())) < 0:
                    c, q, w = c[::-1], q[::-1], w[::-1]
                uv = [(a / nu * su / 100 + off.x, b / nv * sv / 100 + off.y) for a, b in c]
                e = [(edge(a / nu, b / nv), FAR, FAR, FAR) if callable(edge) else (edge or FAR, FAR, FAR, FAR) for a, b in c]
                if slot:
                    t = self.uv_of("white")
                    m = ((t[0] + t[2]) / 2, (t[1] + t[3]) / 2)
                    self.face(slot, q, w, [m] * 4, [(FAR,) * 4] * 4, (lk[2], light), lk[1])
                else:
                    self.solid(lk, q, w, uv, e)

    def skin(self, lk, outline, holes, place, normal, light=None, grid=None):
        """A flat or gently bent sheet with holes cut out. place(u, v) gives the point, normal(u, v) or a vector the way it faces. light: self lit, in El_Print."""
        loops = [[Vector((p[0], p[1], 0)) for p in loop] for loop in [outline] + list(holes)]
        flat = [p for loop in loops for p in loop]
        want = normal if callable(normal) else (lambda u, v: Vector(normal))
        lo, hi = Vector((min(p.x for p in flat), min(p.y for p in flat))), Vector((max(p.x for p in flat), max(p.y for p in flat)))
        off = self.offset()
        w = self.uv_of("white")
        white = ((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)
        for tri in tessellate_polygon(loops):
            p = [flat[i] for i in tri]
            q = [Vector(place(v.x, v.y)) for v in p]
            n = [Vector(want(v.x, v.y)) for v in p]
            g = (q[1] - q[0]).cross(q[2] - q[0])
            if g.length < 1e-5:
                continue
            if g.dot(sum(n, Vector())) < 0:
                p, q, n = p[::-1], q[::-1], n[::-1]
            if self.room is None: self.even[len(self.faces)] = 0.92
            if light is None:
                self.solid(lk, q, n, [(v.x / 100 + off.x, v.y / 100 + off.y) for v in p], [(v.x - lo.x + 0.5, hi.x - v.x + 0.5, v.y - lo.y + 0.5, hi.y - v.y + 0.5) for v in p])
            else:
                self.face("El_Print", q, n, [white] * 3, [(FAR,) * 4] * 3, (lk[2], light), lk[1])

    def rim(self, lk, loop, place, depth, out):
        """The reveal of a hole: from the sheet inwards by depth, against out."""
        out = Vector(out)
        mid = sum((Vector(p) for p in loop), Vector((0, 0))) / len(loop)
        for a, b in zip(loop, loop[1:] + loop[:1]):
            q = [Vector(place(*a)), Vector(place(*b))]
            q += [q[1] - out * depth, q[0] - out * depth]
            inward = Vector(place(*mid)) - (q[0] + q[1]) / 2
            inward = (inward - out * inward.dot(out)).normalized()
            t = (q[1] - q[0]).normalized()
            n = out.cross(t)
            if n.dot(inward) < 0:
                n = -n
            if (q[1] - q[0]).cross(q[2] - q[0]).dot(n) < 0:
                q.reverse()
            self.solid(lk, q, [n] * 4, [(0, 0), (0.1, 0), (0.1, 0.05), (0, 0.05)], [(FAR,) * 4] * 4)

    def flange(self, lk, path, side, wide, thick, close=True, edge=2.0):
        """A flat bar bent along a path, wide along side; the path runs through its middle."""
        pts, side = [Vector(p) for p in path], Vector(side).normalized()
        n, run, off = [], [0.0], self.offset()
        for i in range(len(pts)):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            n.append(side.cross(t).normalized())
            if i: run.append(run[-1] + (pts[i] - pts[i - 1]).length)
        for i in range(len(pts) - 1):
            j = i + 1
            for s in (1, -1):
                q = [pts[i] + n[i] * s * thick / 2 - side * wide / 2, pts[i] + n[i] * s * thick / 2 + side * wide / 2, pts[j] + n[j] * s * thick / 2 + side * wide / 2, pts[j] + n[j] * s * thick / 2 - side * wide / 2]
                m = [n[i] * s, n[i] * s, n[j] * s, n[j] * s]
                uv = [(0, run[i] / 100), (wide / 100, run[i] / 100), (wide / 100, run[j] / 100), (0, run[j] / 100)]
                e = [(0.6, wide, FAR, FAR), (wide, 0.6, FAR, FAR), (wide, 0.6, FAR, FAR), (0.6, wide, FAR, FAR)]
                if (q[1] - q[0]).cross(q[2] - q[0]).dot(m[0]) < 0:
                    q, m, uv, e = q[::-1], m[::-1], uv[::-1], e[::-1]
                self.solid(lk, q, m, [(a + off.x, b + off.y) for a, b in uv], e)
                q = [pts[i] + side * s * wide / 2 - n[i] * thick / 2, pts[j] + side * s * wide / 2 - n[j] * thick / 2, pts[j] + side * s * wide / 2 + n[j] * thick / 2, pts[i] + side * s * wide / 2 + n[i] * thick / 2]
                if (q[1] - q[0]).cross(q[2] - q[0]).dot(side * s) < 0:
                    q.reverse()
                self.solid(lk, q, [side * s] * 4, [(off.x, off.y), (off.x + 0.3, off.y), (off.x + 0.3, off.y + 0.03), (off.x, off.y + 0.03)], [(0.5, 0.5, FAR, FAR)] * 4)
        if close:
            for i, s in ((0, -1), (len(pts) - 1, 1)):
                t = n[i].cross(side) * s
                q = [pts[i] + n[i] * a * thick / 2 + side * b * wide / 2 for a, b in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
                if (q[1] - q[0]).cross(q[2] - q[0]).dot(t) < 0:
                    q.reverse()
                self.solid(lk, q, [t] * 4, [(0, 0), (0.3, 0), (0.3, 0.03), (0, 0.03)], [(0.5, 0.5, 0.5, 0.5)] * 4)

    def pane(self, corners, thick=0.0):
        """A sheet of glass seen from both sides: four corners, the lower edge first. Knows how far it is to its edges, where the dirt sits."""
        q = [Vector(c) for c in corners]
        n = (q[1] - q[0]).cross(q[2] - q[0]).normalized()
        u = (q[1] - q[0]).normalized()
        v = n.cross(u)
        w, h = (q[1] - q[0]).length, (q[3] - q[0]).length
        far = [(0, w, 0, h), (w, 0, 0, h), (w, 0, h, 0), (0, w, h, 0)]
        for s in (1, -1):
            p = [c + n * s * thick / 2 for c in (q if s > 0 else q[::-1])]
            self.face("St_Glass", p, [n * s] * len(p), [(c.dot(u) / 100, c.dot(v) / 100) for c in p], far if s > 0 else far[::-1], (0.05, 0), (1, 1, 1))

    def lit(self, tint, light, at, size, rough=0.6, skip="", ao=True):
        """A box that shines by itself: the inside of the train. light below zero burns by day too."""
        at, h = Vector(at), [s / 2 for s in size]
        w = self.uv_of("white")
        m = ((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)
        for i, a in enumerate((X, Y, Z)):
            for s in (1, -1):
                if ("-" if s < 0 else "+") + "xyz"[i] in skip:
                    continue
                u, v = {0: (Y * s, Z), 1: (-X * s, Z), 2: (X * s, Y)}[i]
                iu, iv = [max(range(3), key=lambda k: abs(d[k])) for d in (u, v)]
                nu, nv = max(1, math.ceil(2 * h[iu] / 90)), max(1, math.ceil(2 * h[iv] / 90))
                for p in range(nu):
                    for t in range(nv):
                        q = [at + a * s * h[i] + u * (-1 + 2 * (p + dp) / nu) * h[iu] + v * (-1 + 2 * (t + dt) / nv) * h[iv] for dp, dt in ((0, 0), (1, 0), (1, 1), (0, 1))]
                        self.face("El_Print", q, [a * s] * 4, [m] * 4, [(FAR,) * 4] * 4, (rough, light), tint)

    def occlusion(self, ground=True, reach=70.0, rays=20):
        """As in the street kit, but a rivet is lit as a whole and a piece of a row is shaded by its neighbours."""
        verts, polys = [], []
        for i, f in enumerate(self.faces):
            shifts = [0.0]
            if self.period:
                half = self.period / 2
                if max(p.x for p in f[1]) > half - reach: shifts.append(-self.period)
                if min(p.x for p in f[1]) < -half + reach: shifts.append(self.period)
            for s in shifts:
                polys.append(tuple(range(len(verts), len(verts) + len(f[1]))))
                verts += [p + X * s for p in f[1]] if s else f[1]
        if ground:
            polys.append(tuple(range(len(verts), len(verts) + 4)))
            verts += [Vector((-3000, -3000, 0)), Vector((3000, -3000, 0)), Vector((3000, 3000, 0)), Vector((-3000, 3000, 0))]
        tree = BVHTree.FromPolygons(verts, polys)
        fan = []
        for i in range(rays):
            z = math.sqrt(1 - (i + 0.5) / rays)
            a, s = i * 2.399963, math.sqrt(1 - z * z)
            fan.append(Vector((s * math.cos(a), s * math.sin(a), z)))

        def sky(o, fn):
            m = fn.to_track_quat("Z", "Y").to_matrix()
            dark, inside = 0.0, 0
            for v in fan:
                w = m @ v
                hit, hn, _, far = tree.ray_cast(o, w, reach)
                if hit is not None:
                    dark += (1 - far / reach) ** 1.5
                    inside += hn.dot(w) > 0
            return None if inside > rays * 0.55 else 1 - dark / rays

        def lamps(o, fn, near):
            """Light of the ceiling tubes and of the pale walls around on a spot in the cabin, 0..1."""
            sum_ = 0.0
            for at, long, gain in self.tubes:
                if abs(at.x - o.x) > 270: continue
                for e in (-0.3, 0.3):
                    d = Vector((at.x + e * long, at.y, at.z - 1.0)) - o
                    r = d.length
                    c, down = fn.dot(d) / r, d.z / r
                    if c <= 0 or down <= 0 or tree.ray_cast(o, d / r, r - 0.6)[0] is not None: continue
                    sum_ += c * down * long * gain / (r * r + 1600)
            return min(1.0, 0.040 + sum_ * 3.4 + (0.20 + 0.13 * max(0.0, -fn.z)) * near ** 1.5)
        seen, shade, stud, until = {}, [], 1.0, -1
        floor = 0.45                                   # even the darkest corner over the street gets the light of the road
        for i, f in enumerate(self.faces):
            lining = self.slots[f[0]] == "El_Print" and -0.99 < f[5][1] < 0
            if i in self.studs:
                o, axis = self.studs[i]
                stud, until = sky(o + axis * 0.3, axis), i + 6
                stud = 0.5 if stud is None else stud
            if i < until:
                stud = max(stud, floor)
                shade.append([stud * 0.90, stud * 0.90, stud])
                continue
            if i in self.even:
                shade.append([self.even[i]] * len(f[1]))
                continue
            row = []
            fn = sum(f[2], Vector()).normalized()
            mid = sum(f[1], Vector()) / len(f[1])
            for p in f[1]:
                p2 = p.lerp(mid, 0.06)
                key = (round(p2.x, 1), round(p2.y, 1), round(p2.z, 1), round(fn.x, 1), round(fn.y, 1), round(fn.z, 1), lining)
                if key not in seen:
                    v = sky(p2 + fn * 0.25, fn)
                    seen[key] = v if v is None else lamps(p2 + fn * 0.25, fn, v) if lining else max(floor, v)
                row.append(seen[key])
            known = [v for v in row if v is not None]
            fill = sum(known) / len(known) if known else 0.12 if lining else 0.5
            shade.append([fill if v is None else v for v in row])
        for first, last in self.ramps:
            spots = [(p.z, v) for f, row in zip(self.faces[first:last], shade[first:last]) for p, v in zip(f[1], row)]
            z0, v0 = (sum(s[i] for s in spots) / len(spots) for i in (0, 1))
            slope = sum((z - z0) * (v - v0) for z, v in spots) / max(1e-6, sum((z - z0) ** 2 for z, v in spots))
            for i in range(first, last):
                shade[i] = [min(1.0, max(0.05, v0 + slope * (p.z - z0))) for p in self.faces[i][1]]
        self.shade = shade


def wave(x, k, phase=0.0, period=2000.0):
    """Slow noise that repeats with the piece."""
    t = 2 * math.pi * x / period
    return 0.5 + 0.5 * math.sin(t * k + phase) * math.sin(t * (k * 2 + 1) + phase * 2.3)


def rust(x, h, k=3, phase=0.0, period=2000.0):
    """How far this spot behaves like an edge: low numbers flake. h = height above the lower flange, 0..1."""
    v = wave(x, k, phase, period) * 0.6 + wave(x, k * 4 + 1, phase + 1.7, period) * 0.4
    return 0.8 + 16 * max(0.0, v - 0.42 + 0.75 * h * (1 - h * 0.6)) if v < 0.75 else 12


def number(k, cell, at, w, h, right, up, rough, light=0.0):
    """A plate whose last two figures M_El_Print chooses by the place of the piece: BENT K 2.. or a car number."""
    at, right, up = Vector(at), Vector(right).normalized(), Vector(up).normalized()
    k.label(cell, at, w, h, right, up, light=light, rough=rough)
    _, _, cw, ch = ATLAS["cells"][cell]
    for name, (px, py) in ATLAS["figures"][cell].items():
        _, _, dw, dh = ATLAS["cells"][name]
        k.label(name, at + right * (px + dw / 2 - cw / 2) * w / cw - up * (py + dh / 2 - ch / 2) * h / ch + right.cross(up) * 0.12, dw * w / cw, dh * h / ch, right, up, light=light, rough=rough)


def angle(k, lk, a, b, size=8, t=1.0, up=Z):
    k.beam(lk, a, b, size, size, t, "L", up)


def bulkhead(k, at, light=22):
    """Round working lamp with a cage, hanging from at."""
    x, y, z = at
    k.box(ZINC_DK, (x, y, z - 1.5), (22, 14, 3), 0.4)
    k.lathe(ZINC, (x, y, z - 8), [(9.5, 0), (10.2, 0.8), (10.2, 4.2), (7.6, 6), (0, 6.2)], 14)
    k.bulb((x, y, z - 14), [(0, 0), (4.6, 0.8), (7.4, 3), (8.4, 6.4)], WARM, light, 14)
    for a in (0, 60, 120):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        k.pipe(ZINC_DK, [(x + c * 9.6, y + s * 9.6, z - 7.5), (x + c * 9, y + s * 9, z - 12), (x + c * 5, y + s * 5, z - 15), (x, y, z - 15.6), (x - c * 5, y - s * 5, z - 15), (x - c * 9, y - s * 9, z - 12), (x - c * 9.6, y - s * 9.6, z - 7.5)], 0.4, 4, caps=False)
    k.lathe(ZINC_DK, (x, y, z - 11), [(9.0, 0), (9.6, 0.4), (9.0, 0.8)], 14)
