"""Shape kit of the street furniture (used by blender_build_street_kit.py).

Every surface knows its paint, its wear and how far it is from its own edges, so one material (M_St_Solid) can dress all of it:
  UV0       metres along the surface (fibres and brushing run along U), or a place in the print atlas
  UV1, UV2  centimetres to the left, right, bottom and top edge of the panel: chips and polish gather there
  UV3       x = finish + 0.95 * roughness, y = wear 0..1; on printed faces x = roughness, y = light (below 0: lit by day too)
  colour    paint as authored (sRGB numbers), alpha = baked occlusion
Centimetres, +X towards the roadway, z = 0 on the ground.
"""
import json
import math
import os
import random

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "SourceArt", "City", "Street")
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
PAINT, GALV, STEEL, PLASTIC, IRON, CONCRETE, WOOD = range(7)
FAR = 60.0
ATLAS = json.load(open(os.path.join(OUT, "Textures", "atlas.json")))


def look(finish, rgb, rough=0.5, wear=0.3):
    return (finish, rgb, rough, wear)


def ring_points(r, n, phase=0.0):
    return [(r * math.cos(math.radians(phase) + 2 * math.pi * i / n), r * math.sin(math.radians(phase) + 2 * math.pi * i / n)) for i in range(n)]


def rounded_rect(w, h, r, n=3):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def rounded(points, radius, n=5):
    """Rounds the corners of a polyline with arcs."""
    pts = [Vector(p) for p in points]
    out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, v = (a - b), (c - b)
        r = min(radius, u.length * 0.49, v.length * 0.49)
        p, q = b + u.normalized() * r, b + v.normalized() * r
        for i in range(n + 1):
            t = i / n
            out.append(p * (1 - t) ** 2 + b * 2 * t * (1 - t) + q * t * t)
    return out + [pts[-1]]


class Kit:
    def __init__(self, seed=1):
        self.slots, self.faces, self.boxes, self.hulls = [], [], [], []
        self.stack = [Matrix.Identity(4)]
        self.rng = random.Random(seed)
        self.cell = 70.0

    # ---- frames
    def at(self, x=0, y=0, z=0, yaw=0, pitch=0, roll=0, scale=1.0):
        k = self

        class Frame:
            def __enter__(self):
                k.stack.append(k.stack[-1] @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(pitch), 4, "Y")
                               @ Matrix.Rotation(math.radians(roll), 4, "X") @ Matrix.Scale(scale, 4))

            def __exit__(self, *_):
                k.stack.pop()
        return Frame()

    def face(self, slot, pts, nrm, uv, edge, fin, rgb):
        """One polygon. nrm: one per corner; edge: four distances per corner."""
        if slot not in self.slots:
            self.slots.append(slot)
        m = self.stack[-1]
        r = m.to_3x3().normalized()
        self.faces.append((self.slots.index(slot), [m @ Vector(p) for p in pts], [(r @ Vector(n)).normalized() for n in nrm], uv, edge, fin, rgb))

    def solid(self, lk, pts, nrm, uv, edge):
        finish, rgb, rough, wear = lk
        self.face("St_Solid", pts, nrm, uv, edge, (finish + 0.95 * min(max(rough, 0.02), 0.99), wear), rgb)

    def offset(self):
        return Vector((self.rng.random() * 2, self.rng.random() * 2))

    # ---- boxes
    def box(self, lk, at, size, bevel=0.5, yaw=0, pitch=0, roll=0, skip="", grain=None, cell=None):
        """skip: faces left out, such as '-z' for a box standing on the ground."""
        r = (Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(pitch), 3, "Y") @ Matrix.Rotation(math.radians(roll), 3, "X"))
        at, h = Vector(at), [abs(s) / 2 for s in size]
        b = min(bevel, min(h) * 0.7)
        off, cell = self.offset(), cell or self.cell
        axes = (X, Y, Z)
        along = (max(range(3), key=lambda i: h[i]) if grain is None else "xyz".index(grain)) if lk[0] in (WOOD, STEEL) else -1
        P = lambda q: at + r @ Vector(q)

        def frame(i, s):
            u, v = {0: (Y * s, Z), 1: (-X * s, Z), 2: (X * s, Y)}[i]
            return u, v

        def tex(i, s, q):
            u, v = frame(i, s)
            a, c = Vector(q).dot(u) / 100, Vector(q).dot(v) / 100
            if along >= 0 and abs(v[along]) > 0.5:
                a, c = c, a
            return (a + off.x + 0.37 * i, c + off.y)

        for i in range(3):
            for s in (1, -1):
                if ("-" if s < 0 else "+") + "xyz"[i] in skip:
                    continue
                u, v = frame(i, s)
                iu, iv = [max(range(3), key=lambda k: abs(w[k])) for w in (u, v)]
                hu, hv = h[iu], h[iv]
                nu, nv = max(1, math.ceil(2 * (hu - b) / cell)), max(1, math.ceil(2 * (hv - b) / cell))
                n = [r @ (axes[i] * s)] * 4
                for a in range(nu):
                    for c in range(nv):
                        co = [((-1 + 2 * (a + da) / nu) * (hu - b), (-1 + 2 * (c + dc) / nv) * (hv - b)) for da, dc in ((0, 0), (1, 0), (1, 1), (0, 1))]
                        q = [axes[i] * s * h[i] + u * p + v * t for p, t in co]
                        self.solid(lk, [P(p) for p in q], n, [tex(i, s, p) for p in q], [(p + hu, hu - p, t + hv, hv - t) for p, t in co])
        if b <= 0:
            return
        for k in range(3):   # the twelve edges, along axis k
            i, j = (k + 1) % 3, (k + 2) % 3
            for si in (1, -1):
                for sj in (1, -1):
                    fi, fj = ("-" if si < 0 else "+") + "xyz"[i], ("-" if sj < 0 else "+") + "xyz"[j]
                    if fi in skip or fj in skip:
                        continue
                    p0 = axes[i] * si * h[i] + axes[j] * sj * (h[j] - b)
                    p1 = axes[i] * si * (h[i] - b) + axes[j] * sj * h[j]
                    e = axes[k] * (h[k] - b)
                    q = [p0 - e, p0 + e, p1 + e, p1 - e]
                    n = [axes[i] * si, axes[i] * si, axes[j] * sj, axes[j] * sj]
                    t = [tex(i, si, p) for p in q]
                    if si * sj > 0:
                        q, n, t = q[::-1], n[::-1], t[::-1]
                    self.solid(lk, [P(p) for p in q], [r @ m for m in n], t, [(0, 0, FAR, FAR)] * 4)
        if b < 0.25:
            return
        for sx in (1, -1):
            for sy in (1, -1):
                for sz in (1, -1):
                    if any(f in skip for f in (("-" if sx < 0 else "+") + "x", ("-" if sy < 0 else "+") + "y", ("-" if sz < 0 else "+") + "z")):
                        continue
                    q = [Vector((sx * h[0], sy * (h[1] - b), sz * (h[2] - b))), Vector((sx * (h[0] - b), sy * h[1], sz * (h[2] - b))), Vector((sx * (h[0] - b), sy * (h[1] - b), sz * h[2]))]
                    n = [X * sx, Y * sy, Z * sz]
                    if sx * sy * sz < 0:
                        q, n = q[::-1], n[::-1]
                    self.solid(lk, [P(p) for p in q], [r @ m for m in n], [tex(0, sx, p) for p in q], [(0, 0, 0, 0)] * 3)

    # ---- things turned on a lathe, pipes included
    def lathe(self, lk, at, profile, sides=None, axis=Z, arc=(0, 360), facet=False, hard=38, cell=None, slot=None, uv=None):
        """(radius, height) points spun about an axis, outside to the right of the path (bottom to top)."""
        at, axis = Vector(at), Vector(axis).normalized()
        turn = axis.to_track_quat("Z", "Y").to_matrix() if abs(axis.z) < 0.999 else (Matrix.Identity(3) if axis.z > 0 else Matrix.Rotation(math.pi, 3, "X"))
        cell = cell or self.cell
        big = max(r for r, _ in profile)
        sides = sides or (6 if big < 1.4 else 8 if big < 2.6 else 12 if big < 7 else 18 if big < 14 else 24 if big < 32 else 36)
        whole = arc[1] - arc[0] >= 359.9
        steps = sides if whole else max(1, round(sides * (arc[1] - arc[0]) / 360))
        seg = []
        for (r0, h0), (r1, h1) in zip(profile, profile[1:]):
            l = math.hypot(r1 - r0, h1 - h0)
            if l < 1e-5:
                continue
            seg.append([r0, h0, r1, h1, l, Vector(((h1 - h0) / l, -(r1 - r0) / l))])
        bent = [math.degrees(math.acos(max(-1, min(1, a[5].dot(b[5]))))) for a, b in zip(seg, seg[1:])]
        off, run = self.offset(), 0.0
        for i, (r0, h0, r1, h1, l, n) in enumerate(seg):
            n0 = n1 = n
            start, end = FAR, FAR
            if i > 0:
                if bent[i - 1] <= 50 and hard > 0:
                    n0 = (n * min(l, 30) + seg[i - 1][5] * min(seg[i - 1][4], 30)).normalized()
                start = 0 if bent[i - 1] > 24 else FAR
            if i < len(seg) - 1:
                if bent[i] <= 50 and hard > 0:
                    n1 = (n * min(l, 30) + seg[i + 1][5] * min(seg[i + 1][4], 30)).normalized()
                end = 0 if bent[i] > 24 else FAR
            cuts = max(1, math.ceil(l / cell))
            for c in range(cuts):
                t0, t1 = c / cuts, (c + 1) / cuts
                ra, rb, ha, hb = r0 + (r1 - r0) * t0, r0 + (r1 - r0) * t1, h0 + (h1 - h0) * t0, h0 + (h1 - h0) * t1
                na, nb = n0.lerp(n1, t0).normalized(), n0.lerp(n1, t1).normalized()
                if cuts > 1:   # keep the rounding near the ends of a long pipe
                    na, nb = (n0 if c == 0 else n), (n1 if c == cuts - 1 else n)
                dist = lambda t: (l * t if start == 0 else FAR, l * (1 - t) if end == 0 else FAR, FAR, FAR)
                for s in range(steps):
                    a0 = math.radians(arc[0] + (arc[1] - arc[0]) * s / steps)
                    a1 = math.radians(arc[0] + (arc[1] - arc[0]) * (s + 1) / steps)
                    mid = (a0 + a1) / 2
                    pt = lambda ang, rr, hh: at + turn @ Vector((rr * math.cos(ang), rr * math.sin(ang), hh))
                    nm = lambda ang, k: turn @ Vector((k.x * math.cos(ang), k.x * math.sin(ang), k.y))
                    g0, g1 = (mid, mid) if facet else (a0, a1)
                    around = big / 100
                    q = [(a0, ra, ha, na, g0, t0), (a1, ra, ha, na, g1, t0), (a1, rb, hb, nb, g1, t1), (a0, rb, hb, nb, g0, t1)]
                    if ra < 1e-4:
                        q = [q[0], q[2], q[3]]
                    elif rb < 1e-4:
                        q = [q[0], q[1], q[2]]
                    pts, nrm = [pt(p[0], p[1], p[2]) for p in q], [nm(p[4], p[3]) for p in q]
                    if uv:   # a printed band wrapped round the arc
                        x0, y0, x1, y1 = uv
                        tex = [(x0 + (x1 - x0) * (p[0] - math.radians(arc[0])) / math.radians(arc[1] - arc[0]), y0 + (y1 - y0) * (run + l * p[5]) / sum(k[4] for k in seg)) for p in q]
                    elif lk[0] in (WOOD, STEEL):
                        tex = [((run + l * p[5]) / 100 + off.x, p[0] * around + off.y) for p in q]
                    else:
                        tex = [(p[0] * around + off.x, (run + l * p[5]) / 100 + off.y) for p in q]
                    if slot:
                        self.face(slot, pts, nrm, tex, [(FAR,) * 4] * len(q), (lk[2], lk[3]), lk[1])
                    else:
                        self.solid(lk, pts, nrm, tex, [dist(p[5]) for p in q])
            run += l

    def tube(self, lk, a, b, r0, r1=None, sides=None, caps="both", bevel=0.25, facet=False, cell=None):
        a, b = Vector(a), Vector(b)
        r1 = r0 if r1 is None else r1
        h = (b - a).length
        bevel = min(bevel, r0 * 0.4, r1 * 0.4, h * 0.3)
        p = [(r0, 0), (r1, h)]
        if caps in ("both", "start"):
            p = [(0, 0), (r0 - bevel, 0), (r0, bevel)] + p[1:]
        if caps in ("both", "end"):
            p = p[:-1] + [(r1, h - bevel), (r1 - bevel, h), (0, h)]
        self.lathe(lk, a, p, sides, b - a, facet=facet, cell=cell)

    def pipe(self, lk, points, r, sides=None, closed=False, caps=True):
        """A bent pipe through points; r may be a list."""
        pts = [Vector(p) for p in points]
        n = len(pts)
        rs = list(r) if isinstance(r, (list, tuple)) else [r] * n
        sides = sides or (6 if max(rs) < 1.4 else 8 if max(rs) < 3 else 12)
        tan = []
        for i in range(n):
            a = pts[(i - 1) % n] if closed or i else pts[0]
            b = pts[(i + 1) % n] if closed or i < n - 1 else pts[-1]
            tan.append((b - a).normalized())
        u = tan[0].orthogonal().normalized()
        rings, run = [], 0.0
        off = self.offset()
        for i in range(n):
            if i:
                axis = tan[i - 1].cross(tan[i])
                if axis.length > 1e-6:
                    u = Matrix.Rotation(tan[i - 1].angle(tan[i]), 3, axis.normalized()) @ u
                run += (pts[i] - pts[i - 1]).length
            u = (u - tan[i] * u.dot(tan[i])).normalized()
            w = tan[i].cross(u)
            rings.append((pts[i], [(u * math.cos(2 * math.pi * k / sides) + w * math.sin(2 * math.pi * k / sides)) for k in range(sides)], rs[i], run))
        if closed:
            # Close onto the first ring, turned to match.
            u0 = rings[0][1][0]
            best = min(range(sides), key=lambda k: (rings[-1][1][k] - u0).length)
            rings.append((rings[0][0], [rings[0][1][(k - best) % sides] for k in range(sides)], rings[0][2], run + (pts[0] - pts[-1]).length))
        wood = lk[0] in (WOOD, STEEL)
        for (p, a, ra, la), (q, b, rb, lb) in zip(rings, rings[1:]):
            for k in range(sides):
                j = (k + 1) % sides
                t = lambda kk, l: ((l / 100 + off.x, kk / sides * 6.28 * ra / 100 + off.y) if wood else (kk / sides * 6.28 * ra / 100 + off.x, l / 100 + off.y))
                self.solid(lk, [p + a[k] * ra, p + a[j] * ra, q + b[j] * rb, q + b[k] * rb], [a[k], a[j], b[j], b[k]], [t(k, la), t(k + 1, la), t(k + 1, lb), t(k, lb)], [(FAR,) * 4] * 4)
        if caps and not closed:
            for (p, a, ra, _), s, tn in ((rings[0], -1, tan[0]), (rings[-1], 1, tan[-1])):
                loop = [p + d * ra for d in (a if s > 0 else a[::-1])]
                self.solid(lk, loop, [tn * s] * sides, [(0.1 * d.dot(X) + off.x, 0.1 * d.dot(Z) + off.y) for d in loop], [(0, FAR, FAR, FAR)] * sides)

    # ---- flat shapes cut from plate
    def plate(self, lk, outline, depth, at=(0, 0, 0), right=X, up=Z, bevel=0.3, smooth=40):
        """An outline (counter-clockwise, seen from the front) with thickness; the front faces right x up."""
        at, right, up = Vector(at), Vector(right).normalized(), Vector(up).normalized()
        out = right.cross(up)
        pts = [Vector((p[0], p[1])) for p in outline]
        area = sum(a.x * b.y - b.x * a.y for a, b in zip(pts, pts[1:] + pts[:1]))
        if area < 0:
            pts.reverse()
        n = len(pts)
        dirs = [(pts[(i + 1) % n] - pts[i]).normalized() for i in range(n)]
        nrm = [Vector((d.y, -d.x)) for d in dirs]
        b = min(bevel, depth * 0.35)
        inner = []
        for i in range(n):
            m = nrm[i - 1] + nrm[i]
            m = m / max(m.length_squared / 2, 0.35)
            inner.append(pts[i] - m * b)
        off = self.offset()
        P = lambda p, z: at + right * p.x + up * p.y + out * z
        long = lk[0] in (WOOD, STEEL) and max(p.y for p in pts) - min(p.y for p in pts) > max(p.x for p in pts) - min(p.x for p in pts)
        T = lambda p: (p.y / 100 + off.x, p.x / 100 + off.y) if long else (p.x / 100 + off.x, p.y / 100 + off.y)
        lo, hi = Vector((min(p.x for p in pts), min(p.y for p in pts))), Vector((max(p.x for p in pts), max(p.y for p in pts)))
        E = lambda p: (p.x - lo.x, hi.x - p.x, p.y - lo.y, hi.y - p.y)
        for tri in tessellate_polygon([[Vector((p.x, p.y, 0)) for p in inner]]):
            a, c, d = [inner[i] for i in tri]
            if (c - a).cross(d - a) < 0:
                c, d = d, c
            self.solid(lk, [P(p, depth / 2) for p in (a, c, d)], [out] * 3, [T(p) for p in (a, c, d)], [E(p) for p in (a, c, d)])
            self.solid(lk, [P(p, -depth / 2) for p in (a, d, c)], [-out] * 3, [T(p) for p in (a, d, c)], [E(p) for p in (a, d, c)])
        run = 0.0
        for i in range(n):
            j = (i + 1) % n
            w = lambda v: right * v.x + up * v.y
            n0 = nrm[i] if math.degrees(nrm[i - 1].angle(nrm[i])) > smooth else (nrm[i - 1] + nrm[i]).normalized()
            n1 = nrm[i] if math.degrees(nrm[i].angle(nrm[j])) > smooth else (nrm[i] + nrm[j]).normalized()
            l = (pts[j] - pts[i]).length
            uv = [(run / 100 + off.x, 0), ((run + l) / 100 + off.x, 0), ((run + l) / 100 + off.x, depth / 100), (run / 100 + off.x, depth / 100)]
            z = depth / 2
            self.solid(lk, [P(pts[i], -z + b), P(pts[j], -z + b), P(pts[j], z - b), P(pts[i], z - b)], [w(n0), w(n1), w(n1), w(n0)], uv, [(b, depth - b, FAR, FAR)] * 2 + [(depth - b, b, FAR, FAR)] * 2)
            if b > 0:
                self.solid(lk, [P(pts[i], z - b), P(pts[j], z - b), P(inner[j], z), P(inner[i], z)], [w(n0), w(n1), out, out], uv, [(0, 0, FAR, FAR)] * 4)
                self.solid(lk, [P(inner[i], -z), P(inner[j], -z), P(pts[j], -z + b), P(pts[i], -z + b)], [-out, -out, w(n1), w(n0)], uv, [(0, 0, FAR, FAR)] * 4)
            run += l

    def beam(self, lk, a, b, w, h, web=0.8, kind="I", up=Z):
        """Rolled steel from a to b: I, U or L section, w wide and h high."""
        a, b, up = Vector(a), Vector(b), Vector(up)
        d = (b - a).normalized()
        side = up.cross(d).normalized()
        up = d.cross(side)
        t = web
        if kind == "I":
            o = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, -h / 2 + t), (t / 2, -h / 2 + t), (t / 2, h / 2 - t), (w / 2, h / 2 - t), (w / 2, h / 2), (-w / 2, h / 2), (-w / 2, h / 2 - t),
                 (-t / 2, h / 2 - t), (-t / 2, -h / 2 + t), (-w / 2, -h / 2 + t)]
        elif kind == "U":
            o = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, -h / 2 + t), (-w / 2 + t, -h / 2 + t), (-w / 2 + t, h / 2 - t), (w / 2, h / 2 - t), (w / 2, h / 2), (-w / 2, h / 2)]
        else:
            o = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, -h / 2 + t), (-w / 2 + t, -h / 2 + t), (-w / 2 + t, h / 2), (-w / 2, h / 2)]
        self.plate(lk, o, (b - a).length, (a + b) / 2, side, up, 0)

    def strip(self, lk, a, b, w, t, out):
        """A flat bar from a to b, w wide and t thick, its face towards out."""
        a, b, out = Vector(a), Vector(b), Vector(out)
        d = (b - a).normalized()
        side = out.cross(d).normalized()
        out = d.cross(side)
        l, off = (b - a).length / 100, self.offset()
        for n, s in ((out, side), (side, -out), (-out, -side), (-side, out)):
            hn, hs = (t / 2, w / 2) if abs(n.dot(out)) > 0.5 else (w / 2, t / 2)
            q = [a + n * hn - s * hs, a + n * hn + s * hs, b + n * hn + s * hs, b + n * hn - s * hs]
            m = (q[1] - q[0]).cross(q[2] - q[0])
            if m.dot(n) < 0:
                q.reverse()
            self.solid(lk, q, [n] * 4, [(p.dot(s) / 100 + off.x, (p - a).dot(d) / 100 + off.y) for p in q], [(0.5, 0.5, FAR, FAR)] * 4)

    def bolt(self, lk, at, axis=Z, r=1.4, tall=1.0, washer=True):
        at, axis = Vector(at), Vector(axis).normalized()
        if washer:
            self.lathe(lk, at, [(r * 1.5, 0), (r * 1.5, r * 0.25), (0, r * 0.25)], 8, axis)
            at = at + axis * r * 0.25
        self.lathe(lk, at, [(r, 0), (r, tall * 0.8), (r * 0.8, tall), (0, tall)], 6, axis, facet=True)

    # ---- print, light and leaves
    def uv_of(self, cell):
        x, y, w, h = ATLAS["cells"][cell]
        s = ATLAS["size"]
        return (x / s, 1 - (y + h) / s, (x + w) / s, 1 - y / s)

    def label(self, cell, at, w, h, right=Y, up=Z, light=0.0, rough=0.42, tint=(1, 1, 1), slot="St_Print", crop=None):
        """A printed face, facing right x up. light scales with the night; below zero it burns by day too."""
        at, right, up = Vector(at), Vector(right).normalized(), Vector(up).normalized()
        u0, v0, u1, v1 = self.uv_of(cell) if slot == "St_Print" else (0, 0, 1, 1)
        if crop:
            u0, v0, u1, v1 = u0 + (u1 - u0) * crop[0], v0 + (v1 - v0) * crop[1], u0 + (u1 - u0) * crop[2], v0 + (v1 - v0) * crop[3]
        a, b = right * w / 2, up * h / 2
        n = right.cross(up)
        self.face(slot, [at - a - b, at + a - b, at + a + b, at - a + b], [n] * 4, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], [(FAR,) * 4] * 4, (rough, light), tint)

    def wrap(self, cell, at, r, tall, arc, rough=0.5, light=0.0):
        """A printed band round a pole. arc runs counter-clockwise seen from above, which reads left to right."""
        self.lathe((0, (1, 1, 1), rough, light), at, [(r, 0), (r, tall)], 16, arc=arc, slot="St_Print", uv=self.uv_of(cell))

    def lamp(self, at, size, tint=(1, 1, 1), light=8.0, axis=None, right=Y, up=Z):
        """A flat lit panel."""
        self.label("white", at, size[0], size[1], right, up, light, 0.35, tint)

    def bulb(self, at, profile, tint=(1, 1, 1), light=8.0, sides=16, axis=Z, rough=0.3):
        u = self.uv_of("white")
        mid = ((u[0] + u[2]) / 2, (u[1] + u[3]) / 2)
        self.lathe((0, tint, rough, light), at, profile, sides, axis, slot="St_Print", uv=(mid[0], mid[1], mid[0] + 1e-4, mid[1] + 1e-4))

    def leaves(self, at, r, count, size, colors, squash=0.8, droop=0.3):
        """A bush: folded leaves through a ball, facing outwards."""
        at, g = Vector(at), self.rng
        for _ in range(count):
            d = Vector((g.gauss(0, 1), g.gauss(0, 1), g.gauss(0.25, 0.9))).normalized()
            c = at + Vector((d.x, d.y, d.z * squash)) * r * g.uniform(0.45, 1.08)
            u = (d + Vector((g.uniform(-0.8, 0.8), g.uniform(-0.8, 0.8), g.uniform(-0.2, 0.9)))).normalized()
            n = (Z + d * 0.6 + Vector((g.uniform(-0.5, 0.5), g.uniform(-0.5, 0.5), 0))).normalized()
            w = n.cross(u).normalized()
            n = u.cross(w)
            s = size * g.uniform(0.65, 1.3)
            tip = c + u * s - Z * droop * s
            q = [c, c + u * s * 0.45 + w * s * 0.24 + n * s * 0.06, tip, c + u * s * 0.45 - w * s * 0.24 + n * s * 0.06]
            m = (d * 0.7 + n * 0.5).normalized()
            col = g.choice(colors)
            t = g.uniform(0.75, 1.15)
            col = tuple(min(1, v * t) for v in col)
            for tri, uv in (((0, 1, 2), ((0.5, 0), (1, 0.45), (0.5, 1))), ((0, 2, 3), ((0.5, 0), (0.5, 1), (0, 0.45)))):
                self.face("St_Leaf", [q[i] for i in tri], [m] * 3, list(uv), [(FAR,) * 4] * 3, (0.6, 0), col)

    def text(self, lk, string, place, size, depth, face="arialbd.ttf"):
        """Raised letters; place maps (x along, y up, height) to a point."""
        curve = bpy.data.curves.new("t", "FONT")
        curve.body, curve.size, curve.resolution_u, curve.extrude, curve.align_x = string, size, 1, 0, "CENTER"
        curve.font = bpy.data.fonts.load("C:/Windows/Fonts/" + face, check_existing=True)
        ob = bpy.data.objects.new("t", curve)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        n = lambda a, b, c: (b - a).cross(c - a).normalized()
        edges = {}
        for p in mesh.polygons:
            v = [mesh.vertices[i].co for i in p.vertices]
            if p.normal.z < 0:
                v = v[::-1]
            q = [place(c.x, c.y, depth) for c in v]
            self.solid(lk, q, [n(q[0], q[1], q[2])] * len(q), [(c.x / 100, c.y / 100) for c in v], [(0.2,) * 4] * len(q))
            ids = list(p.vertices) if p.normal.z > 0 else list(p.vertices)[::-1]
            for a, b in zip(ids, ids[1:] + ids[:1]):
                edges[(a, b)] = edges.get((a, b), 0) + 1
        for (a, b) in edges:
            if (b, a) not in edges:
                a, b = mesh.vertices[a].co, mesh.vertices[b].co
                q = [place(a.x, a.y, 0), place(b.x, b.y, 0), place(b.x, b.y, depth), place(a.x, a.y, depth)]
                self.solid(lk, q, [n(q[0], q[1], q[2])] * 4, [(a.x / 100, 0), (b.x / 100, 0), (b.x / 100, 0.01), (a.x / 100, 0.01)], [(0.3,) * 4] * 4)
        bpy.data.objects.remove(ob)

    # ---- collision
    def block(self, low, high):
        """A collision box, given by two corners."""
        self.boxes.append((Vector(low), Vector(high)))

    # ---- finishing
    def occlusion(self, ground=True, reach=70.0, rays=26):
        """Bakes soft occlusion into the corners, which the material turns into grime."""
        verts, polys = [], []
        for f in self.faces:
            polys.append(tuple(range(len(verts), len(verts) + len(f[1]))))
            verts += f[1]
        if ground:
            polys.append(tuple(range(len(verts), len(verts) + 4)))
            verts += [Vector((-3000, -3000, 0)), Vector((3000, -3000, 0)), Vector((3000, 3000, 0)), Vector((-3000, 3000, 0))]
        tree = BVHTree.FromPolygons(verts, polys)
        g = random.Random(5)
        fan = []
        for i in range(rays):
            z = math.sqrt(1 - (i + 0.5) / rays)
            a = i * 2.399963
            s = math.sqrt(1 - z * z)
            fan.append(Vector((s * math.cos(a), s * math.sin(a), z)))
        seen, shade = {}, []
        for f in self.faces:
            row = []
            fn = sum(f[2], Vector()).normalized()
            mid = sum(f[1], Vector()) / len(f[1])
            for p, n in zip(f[1], f[2]):
                p2 = p.lerp(mid, 0.06)
                key = (round(p2.x, 1), round(p2.y, 1), round(p2.z, 1), round(fn.x, 1), round(fn.y, 1), round(fn.z, 1))
                if key not in seen:
                    m = fn.to_track_quat("Z", "Y").to_matrix()
                    dark, inside = 0.0, 0
                    o = p2 + fn * 0.25
                    for d in fan:
                        w = m @ d
                        hit, hn, _, far = tree.ray_cast(o, w, reach)
                        if hit is not None:
                            dark += (1 - far / reach) ** 1.5
                            inside += hn.dot(w) > 0
                    seen[key] = None if inside > rays * 0.55 else 1 - dark / rays
                row.append(seen[key])
            known = [v for v in row if v is not None]
            fill = sum(known) / len(known) if known else 0.5
            shade.append([fill if v is None else v for v in row])
        self.shade = shade

    def mesh(self, name):
        """The finished mesh with its UVs, paint and normals."""
        lookup, verts, polys, order, keep = {}, [], [], [], []
        for f, shade in zip(self.faces, self.shade):
            ids = []
            for p in f[1]:
                key = (round(p.x, 3), round(p.y, 3), round(p.z, 3))
                if key not in lookup:
                    lookup[key] = len(verts)
                    verts.append(p)
                ids.append(lookup[key])
            if len(set(ids)) == len(ids):
                order.append(f)
                keep.append(shade)
                polys.append(ids)
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], polys)
        me.polygons.foreach_set("material_index", [f[0] for f in order])
        me.polygons.foreach_set("use_smooth", [True] * len(order))
        layers = [me.uv_layers.new(name="UV%d" % k) for k in range(4)]
        layers[0].data.foreach_set("uv", [c for f in order for t in f[3] for c in t])
        layers[1].data.foreach_set("uv", [c for f in order for e in f[4] for c in (e[0], e[1])])
        layers[2].data.foreach_set("uv", [c for f in order for e in f[4] for c in (e[2], e[3])])
        layers[3].data.foreach_set("uv", [c for f in order for _ in f[1] for c in f[5]])
        paint = me.color_attributes.new("Paint", "FLOAT_COLOR", "CORNER")
        paint.data.foreach_set("color", [c for f, s in zip(order, keep) for a in s for c in (*f[6], a)])
        me.normals_split_custom_set([n for f in order for n in f[2]])
        return me
