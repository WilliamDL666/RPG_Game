"""Builds the street traffic of the city: Taxi, Sedan, SUV, Pickup, Van, Truck, Bus. Original designs, no makes, no badges.

  .\\Scripts\\test\\blender.ps1 blender_build_cars.py -- Taxi Bus            (nothing named = all of them)
  options: view=quarter,side,front,rear,top,grid,close   res=1600   draft (no export, no baked shade)

How a body is made: a cage of level loops (bumper, sill, waist, bonnet edge, window base, roof) is subdivided into one smooth closed
surface, the "skin". Everything on it is cut or raised by solids that follow the skin at a given depth: shut lines are grooves, glass is a
4 mm step, lamps and grilles are pockets with parts inside. At the end every vertex takes its normal from the skin, so reflections run
clean across all the cuts. Centimetres, nose along +X, origin on the ground in the middle. Blender's +Y is the left (driver's) side,
which Unreal imports as -Y.

Writes SourceArt/City/Cars/SM_Car_<Name>.fbx, SM_Car_Wheel_<Name>.fbx, cars.json; pictures go to Saved/Cars. See import_cars.py.
Vertex colour: R, G choose the look inside a material (see LOOK), B height / 320 cm, A baked ambient shade. UV0 surface metres or the
sign atlas, UV1 = x, y and UV2 = z in metres on the model (Unreal axes), for the seats drawn behind the glass.
"""
import json
import math
import os
import random
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "SourceArt", "City", "Cars")
PICS = os.path.join(ROOT, "Saved", "Cars")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OPT = dict(a.split("=", 1) if "=" in a else (a, "1") for a in ARGS if "=" in a or a in ("draft",))
ONLY = [a for a in ARGS if "=" not in a and a not in ("draft",)]
random.seed(7)

SLOTS = ["M_CarPaint", "M_CarGlass", "M_CarTrim", "M_CarChrome", "M_CarRubber", "M_CarLightHead", "M_CarLightTail", "M_CarSign"]
# look -> material slot, vertex red, vertex green
LOOK = {
    "paint": (0, 0, 0), "paint2": (0, 1, 0),                                    # red: the second colour (bus stripe, cladding)
    "glass": (1, 0, 0),
    "trim": (2, 0, 0), "gloss": (2, 1, 0), "under": (2, 0, 1), "cloth": (2, 0, 0.5),   # red: polished, green: dirty underside
    "chrome": (3, 0, 0), "satin": (3, 1, 0), "steel": (3, 0.6, 1), "mirror": (3, 0, 0),  # red: rougher, green: darker
    "rubber": (4, 0, 0),
    "beam": (5, 1, 0), "drl": (5, 0, 1), "clear": (5, 0, 0),                     # red: main lamp, green: daytime strip
    "tail": (6, 0.35, 0), "tailbar": (6, 1, 0), "amber": (6, 0.35, 0.5), "reverse": (6, 0, 1),  # red: strength, green: colour of the lens
    "sign": (7, 0, 0), "lit": (7, 1, 0), "led": (7, 0, 1),                        # red: lit at night, green: always lit
}
NAMES = list(LOOK)
ID = {n: i for i, n in enumerate(NAMES)}


# ---------------------------------------------------------------- numbers and outlines

def curve(*pts):
    """A smooth function through (x, value) points that never overshoots; flat outside."""
    x = np.array([p[0] for p in pts], float)
    y = np.array([p[1] for p in pts], float)
    order = np.argsort(x)
    x, y = x[order], y[order]
    if len(x) == 1:
        return lambda q: np.full(np.shape(q), y[0]) if np.ndim(q) else float(y[0])
    h = np.diff(x)
    d = np.diff(y) / h
    m = np.zeros(len(x))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])

    def f(q):
        q = np.clip(np.asarray(q, float), x[0], x[-1])
        i = np.clip(np.searchsorted(x, q) - 1, 0, len(x) - 2)
        t = (q - x[i]) / h[i]
        r = (y[i] * (1 + 2 * t) * (1 - t) ** 2 + m[i] * h[i] * t * (1 - t) ** 2 + y[i + 1] * t * t * (3 - 2 * t) + m[i + 1] * h[i] * t * t * (t - 1))
        return r if np.ndim(r) else float(r)
    return f


def rounded(pts, r=2.0, n=5):
    """Polygon with rounded corners; a point may carry its own radius."""
    out = []
    P = [np.array(p[:2], float) for p in pts]
    for i, p in enumerate(P):
        rr = pts[i][2] if len(pts[i]) > 2 else r
        a, b = P[i - 1] - p, P[(i + 1) % len(P)] - p
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        a, b = a / la, b / lb
        half = math.acos(max(-1, min(1, float(a @ b)))) / 2
        if rr <= 0 or half > 1.53:
            out.append(p)
            continue
        cut = min(rr / math.tan(half), la * 0.48, lb * 0.48)
        rr = cut * math.tan(half)
        c = p + (a + b) / np.linalg.norm(a + b) * rr / math.sin(half)
        u, v = p + a * cut - c, p + b * cut - c
        t0, t1 = math.atan2(u[1], u[0]), math.atan2(v[1], v[0])
        d = (t1 - t0 + math.pi) % (2 * math.pi) - math.pi
        out += [c + rr * np.array((math.cos(t0 + d * k / n), math.sin(t0 + d * k / n))) for k in range(n + 1)]
    return dense(np.array(out), True)


def dense(p, closed, step=6.0):
    """Adds points on long straight pieces, so solids bend with the skin."""
    out = []
    for i in range(len(p) if closed else len(p) - 1):
        a, b = p[i], p[(i + 1) % len(p)]
        n = max(1, int(np.linalg.norm(b - a) / step))
        out += [a + (b - a) * k / n for k in range(n)]
    if not closed:
        out.append(p[-1])
    return np.array(out)


def flow(pts, n=8, closed=False):
    """A smooth curve through points (Catmull-Rom)."""
    p = [np.array(q[:2], float) for q in pts]
    out = []
    m = len(p)
    for i in range(m if closed else m - 1):
        if closed:
            a, b, c, d = p[i - 1], p[i], p[(i + 1) % m], p[(i + 2) % m]
        else:
            b, c = p[i], p[i + 1]
            a, d = p[i - 1] if i else 2 * b - c, p[i + 2] if i + 2 < m else 2 * c - b
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed:
        out.append(p[-1])
    return np.array(out)


def shape(pts, n=5):
    """Closed outline: points with a third value are corners with that radius, the others lie on smooth curves between them."""
    k = len(pts)
    at = [i for i, p in enumerate(pts) if len(p) > 2]
    if not at:
        return dense(flow(pts, n, True), True)
    chains = []
    for a, b in zip(at, at[1:] + [at[0] + k]):
        q = [pts[i % k] for i in range(a, b + 1)]
        c = flow(q, n) if len(q) > 2 else np.array([q[0][:2], q[1][:2]], float)
        chains.append(dense(c, False, 5.0))
    out = []
    for i, c in enumerate(chains):
        c = trim_path(c, pts[at[i]][2], 0)
        c = trim_path(c, pts[at[(i + 1) % len(at)] % k][2], 1)
        chains[i] = c
    for i, c in enumerate(chains):
        out += list(c)
        r = pts[at[(i + 1) % len(at)] % k]
        a, b, p = c[-1], chains[(i + 1) % len(chains)][0], np.array(r[:2], float)
        if r[2] > 0.05:
            for t in np.linspace(0, 1, 7)[1:-1]:
                u, v = p + (a - p) * 0.45, p + (b - p) * 0.45      # cubic close to a circular arc
                out.append(a * (1 - t) ** 3 + 3 * u * t * (1 - t) ** 2 + 3 * v * t * t * (1 - t) + b * t ** 3)
    out = np.array(out)
    keep = np.linalg.norm(out - np.roll(out, 1, 0), axis=1) > 0.05
    return out[keep]


def trim_path(c, r, end):
    """Takes a length r off the start (0) or end (1) of a line, at most 45 % of it."""
    if end:
        return trim_path(c[::-1], r, 0)[::-1]
    d = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))))
    r = min(r, d[-1] * 0.45)
    i = int(np.searchsorted(d, r, side="right"))
    q = c[i - 1] + (c[i] - c[i - 1]) * (r - d[i - 1]) / max(d[i] - d[i - 1], 1e-9)
    return np.vstack((q, c[i:]))


def sides(p, closed):
    """Unit normals of a polyline, mitred."""
    p = np.asarray(p, float)
    if closed:
        a, b = np.roll(p, 1, 0), np.roll(p, -1, 0)
    else:
        a, b = np.vstack((p[:1], p[:-1])), np.vstack((p[1:], p[-1:]))
    u, v = p - a, b - p
    lu, lv = np.linalg.norm(u, axis=1, keepdims=True), np.linalg.norm(v, axis=1, keepdims=True)
    u, v = np.where(lu > 1e-9, u / np.maximum(lu, 1e-9), v / np.maximum(lv, 1e-9)), np.where(lv > 1e-9, v / np.maximum(lv, 1e-9), u / np.maximum(lu, 1e-9))
    t = u + v
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    n = np.stack((-t[:, 1], t[:, 0]), 1)
    return n / np.maximum(np.sum(n * np.stack((-u[:, 1], u[:, 0]), 1), axis=1, keepdims=True), 0.5)


def area(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def grow(p, d):
    """Closed outline made larger (or smaller) by d."""
    p = np.asarray(p, float)
    return p - sides(p, True) * d * (1 if area(p) > 0 else -1)


# ---------------------------------------------------------------- meshes

class Shape:
    """Plain mesh data: points, faces, one look per face."""

    def __init__(self, v, f, look="paint"):
        self.v = np.asarray(v, float).reshape(-1, 3)
        self.f = [tuple(q) for q in f]
        self.m = [look] * len(self.f) if isinstance(look, str) else list(look)

    def mesh(self):
        me = bpy.data.meshes.new("s")
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        for q in NAMES:
            me.materials.append(bpy.data.materials.get("lk_" + q) or bpy.data.materials.new("lk_" + q))
        me.polygons.foreach_set("material_index", [ID[m] for m in self.m])
        return me

    @staticmethod
    def of(me, drop=True):
        n = len(me.vertices)
        v = np.empty(n * 3)
        me.vertices.foreach_get("co", v)
        s = Shape(v, [tuple(p.vertices) for p in me.polygons])
        names = [q.name[3:] for q in me.materials]      # booleans may reorder the slots
        s.m = [names[p.material_index] for p in me.polygons] if names else ["trim"] * len(s.f)
        if drop:
            bpy.data.meshes.remove(me)
        return s

    def __add__(self, o):
        n = len(self.v)
        return Shape(np.vstack((self.v, o.v)), self.f + [tuple(i + n for i in q) for q in o.f], self.m + o.m)

    def turned(self, m):
        m = np.array(m)
        v = self.v @ m[:3, :3].T + m[:3, 3]
        s = Shape(v, self.f, self.m)
        return s.flipped() if np.linalg.det(m[:3, :3]) < 0 else s

    def moved(self, x=0, y=0, z=0):
        return Shape(self.v + np.array((x, y, z)), self.f, self.m)

    def flipped(self):
        return Shape(self.v, [q[::-1] for q in self.f], self.m)

    def mirrored(self):
        return Shape(self.v * np.array((1, -1, 1)), [q[::-1] for q in self.f], self.m)

    def both(self, which=True):
        """True: this and its mirror image; False: as drawn (left side); -1: the right side only."""
        return self.mirrored() if which == -1 else self + self.mirrored() if which else self

    def looks(self, look):
        return Shape(self.v, self.f, look)

    def outward(self):
        """Closed shape with all normals pointing out."""
        me = self.mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        return Shape.of(me)


_stage = {}


def modified(me, kind, **props):
    """The mesh after one modifier; eats the input."""
    ob = _stage.get("work")
    if not ob:
        ob = _stage["work"] = bpy.data.objects.new("work", me)
        bpy.context.scene.collection.objects.link(ob)
    ob.data = me
    ob.modifiers.clear()
    mod = ob.modifiers.new("m", kind)
    for k, v in props.items():
        setattr(mod, k, v)
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    return out


def solid(a, b, op, keep_a=False, keep_b=False):
    """Boolean of two closed meshes: op is '-', '+' or '&'. Eats its operands unless told to keep them."""
    kind = {"-": "DIFFERENCE", "+": "UNION", "&": "INTERSECT"}[op]
    tool = _stage.get("tool")
    if not tool:
        tool = _stage["tool"] = bpy.data.objects.new("tool", b)
        bpy.context.scene.collection.objects.link(tool)
    tool.data = b
    out = modified(a, "BOOLEAN", object=tool, solver="MANIFOLD", operation=kind)
    if not out.polygons and op != "&":
        print("HV a cut came back empty, trying the exact solver")
        bpy.data.meshes.remove(out)
        out = modified(a, "BOOLEAN", object=tool, solver="EXACT", operation=kind)
    _stage["work"].data = tool.data = _blank()
    if not keep_a:
        bpy.data.meshes.remove(a)
    if not keep_b:
        bpy.data.meshes.remove(b)
    return out


def _blank():
    return bpy.data.meshes.get("blank") or bpy.data.meshes.new("blank")


# Views an outline can be drawn in: axes u, v on the paper and the direction the solid runs in.
def view(kind, turn=0.0, tip=0.0):
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    if kind == "side":      # x, z seen from the left
        return (1, 0, 0), (0, 0, 1), (0, 1, 0)
    if kind == "top":       # x, y seen from above
        return (1, 0, 0), (0, 1, 0), (0, 0, 1)
    if kind == "front":     # y, z seen from ahead; turn swings the view towards the left corner, tip upwards
        ct, st = math.cos(math.radians(tip)), math.sin(math.radians(tip))
        return (-s, c, 0), (-st * c, -st * s, ct), (ct * c, ct * s, st)
    if kind == "rear":
        ct, st = math.cos(math.radians(tip)), math.sin(math.radians(tip))
        return (s, c, 0), (st * c, -st * s, ct), (-ct * c, ct * s, st)
    raise KeyError(kind)


def lean(p, closed, tol=0.02):
    """The same line without the points that do not bend it: they would only make more triangles in a cut."""
    p = np.asarray(p, float)

    def keep(a, b):
        if b - a < 2:
            return []
        d, q = p[b] - p[a], p[a + 1:b] - p[a]
        far = np.linalg.norm(q - np.clip(q @ d / max(d @ d, 1e-12), 0, 1)[:, None] * d, axis=1)
        i = int(np.argmax(far))
        return [] if far[i] < tol else keep(a, a + 1 + i) + [a + 1 + i] + keep(a + 1 + i, b)

    if not closed:
        return p[[0] + keep(0, len(p) - 1) + [len(p) - 1]]
    i = int(np.argmax(np.linalg.norm(p - p[0], axis=1)))
    p = np.vstack((p, p[:1]))
    return p[[0] + keep(0, i) + [i] + keep(i, len(p) - 1)]


def prism(outline, look, lo, hi, v=None, at=(0, 0, 0)):
    """Solid between two depths behind an outline drawn in a view."""
    U, V, N = (np.array(a, float) for a in (v or view("side")))
    p = lean(outline, True)
    n = len(p)
    flat = np.array(at, float) + p[:, :1] * U + p[:, 1:2] * V
    pts = np.vstack((flat + N * lo, flat + N * hi))
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    s = Shape(pts, faces, look)
    ccw = area(p) > 0
    return s if ccw == (float(np.dot(np.cross(U, V), N)) > 0) else s.flipped()


def ribbon(path, width, look, lo, hi, v=None, closed=False):
    """A solid strip along a line drawn in a view."""
    U, V, N = (np.array(a, float) for a in (v or view("side")))
    p = lean(path, closed)
    if closed:
        q = sides(p, True) * width / 2
        rings = [p + q, p - q]
        n = len(p)
        pts = np.vstack([r[:, :1] * U + r[:, 1:2] * V + N * d for d in (lo, hi) for r in rings])
        a, b, c, d = 0, n, 2 * n, 3 * n     # low outer, low inner, high outer, high inner
        faces = []
        for i in range(n):
            j = (i + 1) % n
            faces += [(a + i, a + j, b + j, b + i), (c + j, c + i, d + i, d + j), (a + j, a + i, c + i, c + j), (b + i, b + j, d + j, d + i)]
        return Shape(pts, faces, look).outward()
    q = sides(p, False) * width / 2
    return prism(np.vstack((p + q, (p - q)[::-1])), look, lo, hi, v)


def box(at, size, look="trim", bevel=0.6, seg=2, turn=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((*size, 1)))
    b = min(bevel, min(size) * 0.45)
    if b > 0.02:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=seg, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new("b")
    bm.to_mesh(me)
    bm.free()
    s = Shape.of(me).looks(look)
    m = Matrix.Translation(at)
    if turn is not None:
        m = m @ (turn if isinstance(turn, Matrix) else euler(*turn))
    return s.turned(m)


def euler(x=0, y=0, z=0):
    return (Matrix.Rotation(math.radians(z), 4, "Z") @ Matrix.Rotation(math.radians(y), 4, "Y") @ Matrix.Rotation(math.radians(x), 4, "X"))


def facing(at, n, up=(0, 0, 1)):
    """Matrix that puts local Z along n and local Y as near to up as can be."""
    z = Vector(n).normalized()
    x = Vector(up).cross(z)
    x = x.normalized() if x.length > 1e-4 else Vector((1, 0, 0))
    y = z.cross(x)
    return Matrix(((x.x, y.x, z.x, at[0]), (x.y, y.y, z.y, at[1]), (x.z, y.z, z.z, at[2]), (0, 0, 0, 1)))


def lathe(profile, look, n=32, close=False, arc=None):
    """Spins (radius, height) points about Z. A radius of 0 closes to a point; close joins the last ring to the first."""
    v, f, m, rings = [], [], [], []
    lk = look if isinstance(look, list) else [look] * len(profile)
    for r, h in profile:
        if r <= 1e-6:
            rings.append([len(v)])
            v.append((0, 0, h))
        else:
            rings.append(list(range(len(v), len(v) + n)))
            v += [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), h) for i in range(n)]
    pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if close else [])
    for k, (a, b) in enumerate(pairs):
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1 and len(b) == 1:
                continue
            q = (a[0], b[j], b[i]) if len(a) == 1 else (a[i], a[j], b[0]) if len(b) == 1 else (a[i], a[j], b[j], b[i])
            f.append(q)
            m.append(lk[min(k, len(lk) - 1)])
    return Shape(v, f, m).outward()


def tube(path, r, look, n=8, closed=False, squash=1.0, caps=True):
    """Round bar along a 3D line; r may be a list."""
    P = [Vector(p) for p in path]
    k = len(P)
    R = r if isinstance(r, (list, tuple)) else [r] * k
    v, f = [], []
    up = None
    for i, p in enumerate(P):
        t = ((P[(i + 1) % k] - P[i - 1]) if closed or 0 < i < k - 1 else (P[1] - P[0]) if i == 0 else (P[-1] - P[-2])).normalized()
        if up is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        x = t.cross(up).normalized()
        up = x.cross(t).normalized()
        v += [p + (x * math.cos(2 * math.pi * j / n) + up * math.sin(2 * math.pi * j / n) * squash) * R[i] for j in range(n)]
    for i in range(k if closed else k - 1):
        a, b = i * n, (i + 1) % k * n
        f += [(a + j, a + (j + 1) % n, b + (j + 1) % n, b + j) for j in range(n)]
    if not closed and caps:
        f += [tuple(range(n - 1, -1, -1)), tuple(range((k - 1) * n, k * n))]
    return Shape(v, f, look).outward()


def loft(rings, look, caps=True):
    """Skin over closed rings of the same number of 3D points."""
    n, v, f = len(rings[0]), [p for r in rings for p in r], []
    for i in range(len(rings) - 1):
        f += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
    if caps:
        f += [tuple(range(n - 1, -1, -1)), tuple(range((len(rings) - 1) * n, len(rings) * n))]
    return Shape(v, f, look).outward()


def soft(s, levels=2, crease=0.0):
    """Subdivided copy of a coarse closed shape."""
    me = s.mesh()
    if crease:
        me.edge_creases_ensure().data.foreach_set("value", [crease] * len(me.edges))
    return Shape.of(modified(me, "SUBSURF", levels=levels, render_levels=levels))


# ---------------------------------------------------------------- the skin

FY = (0.0, 0.36, 0.68, 0.90, 1.0)       # where the points of a nose or tail sit across half the width
BEND = (0.0, 0.035, 0.17, 0.47, 1.0)    # and how far back each has swept


class Level:
    def __init__(self, z, w, xf, xr, sf=40.0, sr=40.0, plan=None, crease=0.0, bf=BEND, br=BEND, fy=FY, crown=0.0, xa=None, xb=None):
        self.__dict__.update(locals())

    def half(self, ns):
        plan = self.plan or (lambda x: 1.0)
        xa, xb = self.xr + self.sr, self.xf - self.sf
        wr, wf = self.w * plan(xa), self.w * plan(xb)
        p = [(self.xr + self.sr * self.br[k], wr * self.fy[k]) for k in range(4)]
        p += [(x, self.w * plan(x)) for x in np.linspace(xa, xb, ns + 2)]
        p += [(self.xf - self.sf * self.bf[k], wf * self.fy[k]) for k in (3, 2, 1, 0)]
        return np.array([(x, y, self.height(x, y)) for x, y in p])

    def height(self, x, y):
        z = self.z(x) if callable(self.z) else self.z
        return z - self.crown * (y / max(self.w, 1)) ** 2


class Between:
    """Loops between two levels, their height taken from a surface z(x, y)."""

    def __init__(self, shares, height, crease=0.0):
        self.shares, self.height, self.crease = shares, height, crease


def skin(levels, ns=9, roof=None, floor=None, size=None, detail=3, spokes=None, shift=0.0):
    """Subdivides the cage. roof(x, y) and floor give the height inside the top and bottom loops."""
    loops, creases = [], []
    for k, lv in enumerate(levels):
        if isinstance(lv, Between):
            a, b = levels[k - 1].half(ns), levels[k + 1].half(ns)
            for t in lv.shares:
                p = a + (b - a) * t
                p[:, 2] = [lv.height(x, y) for x, y, _ in p]
                loops.append(p)
                creases.append(lv.crease)
        else:
            loops.append(lv.half(ns))
            creases.append(lv.crease)
    M = len(loops[0])
    K = 2 * M - 2
    v = []
    for h in loops:
        v += [tuple(p) for p in h] + [(p[0], -p[1], p[2]) for p in h[-2:0:-1]]
    f, sharp = [], {}
    for j in range(len(loops) - 1):
        a, b = j * K, (j + 1) * K
        f += [(a + i, a + (i + 1) % K, b + (i + 1) % K, b + i) for i in range(K)]
    for j, c in enumerate(creases):
        if c:
            for i in range(K):
                sharp[frozenset((j * K + i, j * K + (i + 1) % K))] = c
    for (i, j0, j1), c in (spokes or {}).items():     # creases running up the body: point of the loop, from level, to level
        for j in range(j0, j1):
            for q in {i, (K - i) % K}:
                sharp[frozenset((j * K + q, (j + 1) * K + q))] = c

    def cap(j, height, flip):
        """Fills a loop with a grid, so the middle has no pole."""
        h, c = loops[j], 3
        rows = list(range(c, M - c))
        base = j * K
        idx = {}

        def edge(i, s):
            return base + (i if s >= 0 or i in (0, M - 1) else K - i)
        R = [np.array((h[abs(s)][0], h[abs(s)][1] * (1 if s >= 0 else -1), h[abs(s)][2])) for s in range(-c, c + 1)]
        F = [np.array((h[M - 1 - abs(s)][0], h[M - 1 - abs(s)][1] * (1 if s >= 0 else -1), h[M - 1 - abs(s)][2])) for s in range(-c, c + 1)]
        for r, i in enumerate(rows):
            t = r / (len(rows) - 1)
            L, Q = h[i] * np.array((1, -1, 1)), h[i]
            for q, s in enumerate(range(-c, c + 1)):
                if r == 0:
                    idx[r, q] = edge(abs(s), s)
                elif r == len(rows) - 1:
                    idx[r, q] = edge(M - 1 - abs(s), s)
                elif abs(s) == c:
                    idx[r, q] = edge(i, s)
                else:
                    w = q / (2 * c)
                    p = ((1 - t) * R[q] + t * F[q] + (1 - w) * L + w * Q
                         - (1 - t) * (1 - w) * R[0] - (1 - t) * w * R[-1] - t * (1 - w) * F[0] - t * w * F[-1])
                    if height:
                        p[2] = height(p[0], p[1])
                    idx[r, q] = len(v)
                    v.append(tuple(p))
        for r in range(len(rows) - 1):
            for q in range(2 * c):
                quad = (idx[r, q], idx[r, q + 1], idx[r + 1, q + 1], idx[r + 1, q])
                f.append(quad[::-1] if flip else quad)
    cap(0, floor, False)
    cap(len(loops) - 1, roof, True)
    s = Shape(v, f).outward()
    me = s.mesh()
    val = [sharp.get(frozenset(e.vertices), 0.0) for e in me.edges]
    me.edge_creases_ensure().data.foreach_set("value", val)
    s = Shape.of(modified(me, "SUBSURF", levels=detail, render_levels=detail))
    if size:
        lo, hi = s.v.min(0), s.v.max(0)
        L, W, H, z0 = size
        k = np.array((L / (hi[0] - lo[0]), W / (hi[1] - lo[1]), (H - z0) / (hi[2] - lo[2])))
        s.v = (s.v - np.array(((lo[0] + hi[0]) / 2, 0, lo[2]))) * k + np.array((shift, 0, z0))
    return s


def point_normals(s):
    """Area weighted normals of a shape's points."""
    n = np.zeros_like(s.v)
    for q in s.f:
        p = s.v[list(q)]
        c = np.cross(p[2] - p[0], p[3 % len(q)] - p[1]) if len(q) == 4 else np.cross(p[1] - p[0], p[2] - p[0])
        for i in q:
            n[i] += c
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


class Skin:
    """The smooth reference surface, a lighter copy to cut, and copies of that at any depth."""

    def __init__(self, s, tris=12000, bulge=None):
        self.s = s
        if bulge is not None:
            s.v = bulge(s.v, point_normals(s))
        self.n = point_normals(s)
        self.tri = [t for q in s.f for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]
        self.tree = BVHTree.FromPolygons([tuple(p) for p in s.v], self.tri)
        me = s.mesh()
        me = modified(me, "DECIMATE", decimate_type="COLLAPSE", ratio=tris / len(self.tri), use_symmetry=True, symmetry_axis="Y")
        self.light = Shape.of(me)
        near = [self.near(p) for p in self.light.v]
        self.light.v = np.array([p for p, _ in near])
        self.ln = np.array([n for _, n in near])
        self.kept = {}

    def near(self, p):
        """Closest point of the smooth surface and its smooth normal."""
        loc, _, i, _ = self.tree.find_nearest(Vector(p))
        a, b, c = self.tri[i]
        A, B, C, q = self.s.v[a], self.s.v[b], self.s.v[c], np.array(loc)
        e0, e1, e2 = B - A, C - A, q - A
        d00, d01, d11, d20, d21 = e0 @ e0, e0 @ e1, e1 @ e1, e2 @ e0, e2 @ e1
        den = d00 * d11 - d01 * d01
        if abs(den) < 1e-12:
            n = self.n[a]
        else:
            w1, w2 = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
            n = self.n[a] * (1 - w1 - w2) + self.n[b] * w1 + self.n[c] * w2
        return q, n / max(np.linalg.norm(n), 1e-9)

    def at(self, d, look):
        """The whole surface as a closed solid, d outside (or inside) the skin."""
        s = self.kept.get(d)
        if s is None:
            s = self.kept[d] = Shape(self.light.v + self.ln * d, self.light.f)
        return s.looks(look)

    def mesh_at(self, d, look):
        """The same as a mesh that stays in store for the cuts."""
        me = self.kept.get((d, look))
        if me is None:
            me = self.kept[d, look] = self.at(d, look).mesh()
        return me

    def ray(self, o, d):
        loc, _, _, _ = self.tree.ray_cast(Vector(o), Vector(d).normalized())
        if loc is None:
            return None, None
        return self.near(loc)


class Car:
    """A body being cut and dressed."""

    def __init__(self, name, sk, W):
        self.name, self.skin, self.W = name, sk, W
        self.live = sk.at(0.0, "paint").mesh()      # the body while it is being cut
        self.parts = []             # shapes with their own smooth shading
        self.shells = []            # shapes that follow the skin and take their normals from it
        self.signs = []             # shape, uv function
        self.lamps = {"head": [], "tail": []}
        self.solid = sk.light.v     # points the collision hull is drawn round
        self.t = time.time()

    # -- cuts. Drawn on the left side by default and mirrored.
    def cut(self, tool, both=True):
        self.live = solid(self.live, tool.both(both).mesh(), "-")

    def carve(self, tool, depth, floor, both):
        me = solid(tool.both(both).mesh(), self.skin.mesh_at(-depth, floor), "-", keep_b=True)
        self.live = solid(self.live, me, "-")

    def pocket(self, outline, depth, floor, v=None, wall="trim", lo=0, hi=1000, both=True):
        self.carve(prism(outline, wall, lo, hi, v), depth, floor, both)

    def groove(self, path, v=None, width=0.55, depth=1.1, lo=0, hi=1000, closed=False, both=True, look="trim"):
        self.carve(ribbon(np.asarray(path, float), width, look, lo, hi, v, closed), depth, look, both)

    def raised(self, outline, lo_d, hi_d, look, v=None, lo=0, hi=1000, both=True, edge=None):
        """A piece that hugs the skin between two depths."""
        me = solid(self.skin.mesh_at(hi_d, look), prism(outline, edge or look, lo, hi, v).both(both).mesh(), "&", keep_a=True)
        self.shells.append(Shape.of(solid(me, self.skin.mesh_at(lo_d, edge or look), "-", keep_b=True)))

    def strip(self, path, width, lo_d, hi_d, look, v=None, lo=-1000, closed=False, both=True, step=5.0, round_=0.3):
        """A moulding with softened edges swept along the skin; lo cuts it off where the skin lies less deep in the view."""
        v = v or SIDE
        U, V, N = (np.array(q, float) for q in v)
        p = np.asarray(path, float)
        if closed:
            p = np.vstack((p, p[:1]))
        d = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))))
        # Keep the bends, thin out the straights.
        want = [0.0]
        for i in range(1, len(p) - 1):
            a, b = p[i] - p[i - 1], p[i + 1] - p[i]
            turn = abs(math.atan2(a[0] * b[1] - a[1] * b[0], a @ b))
            if d[i] - want[-1] > (step if turn < 0.05 else 0.35):
                want.append(d[i])
        want.append(d[-1])
        full = []
        for a, b in zip(want, want[1:]):
            n = max(1, int(round((b - a) / step)))
            full += [a + (b - a) * i / n for i in range(n)]
        if not closed:
            full.append(want[-1])
        def lands(q):
            at, n = self.spot(v, np.interp(q, d, p[:, 0]), np.interp(q, d, p[:, 1]))
            return (at, n) if at is not None and at @ N >= lo else None
        pts = [lands(q) for q in full]
        for _ in range(4):                  # round a corner the drawn steps are far apart on the skin: a straight piece would dive under it
            more, there = full[:1], pts[:1]
            for q, e, here in zip(full, full[1:], pts[1:]):
                if there[-1] and here and np.linalg.norm(here[0] - there[-1][0]) > step * 1.4:
                    more.append((q + e) / 2)
                    there.append(lands(more[-1]))
                more.append(e)
                there.append(here)
            if len(more) == len(full):
                break
            full, pts = more, there
        if closed and None in pts:          # a ring that was cut open: start after the gap
            i = len(pts) - pts[::-1].index(None)
            pts, closed = pts[i:] + pts[:i], False
        pts = [q for q in pts if q]
        if len(pts) < 2:
            return
        P, Q = np.array([a for a, _ in pts]), np.array([b for _, b in pts])
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)
        S = np.cross(Q, T)
        S /= np.linalg.norm(S, axis=1, keepdims=True)
        w, r = width / 2, min(round_, width * 0.3, (hi_d - lo_d) * 0.6)
        section = [(-w, lo_d), (-w, hi_d - r), (-w + r, hi_d), (w - r, hi_d), (w, hi_d - r), (w, lo_d)]
        k, m = len(section), len(P)
        vs = [P[i] + S[i] * a + Q[i] * b for i in range(m) for a, b in section]
        f = [(i * k + j, i * k + (j + 1) % k, (i + 1) % m * k + (j + 1) % k, (i + 1) % m * k + j) for i in range(m if closed else m - 1) for j in range(k)]
        if not closed:
            f += [tuple(range(k)), tuple(range((m - 1) * k, m * k))]
        self.parts.append(Shape(vs, f, look).outward().both(both))

    def add(self, *shapes, both=False):
        for s in shapes:
            self.parts.append(s.both(both))

    def spot(self, view_, u, w, depth=0.0, far=1000):
        """Where a point drawn in a view lands on the skin: position, normal."""
        U, V, N = (np.array(a, float) for a in view_)
        p, n = self.skin.ray(U * u + V * w + N * far, -N)
        return (None, None) if p is None else (p - n * depth, n)


# ---------------------------------------------------------------- wheels. Built about Z with the outer face up, then laid on the axle.

def ring_section(y, w, h, d, k=0.35):
    """Rounded trapezium across a spoke: points (across, along the axle); h is the front face, d the depth."""
    a, b = w / 2, w / 2 * 0.72
    return [(-a, h - d * k), (-a * 0.88, h - d * 0.08), (-a * 0.55, h), (a * 0.55, h), (a * 0.88, h - d * 0.08), (a, h - d * k), (b, h - d), (-b, h - d)]


def spokes(n, rows, look, twin=0.0, lean=0.0):
    """n spokes through rows of (radius, width, face height, depth); twin splits each in two, lean twists it."""
    out = None
    for s in ((-1, 1) if twin else (0,)):
        rings = []
        for r, w, h, d in rows:
            t = (r - rows[0][0]) / (rows[-1][0] - rows[0][0])
            off = s * twin * (0.25 + 0.75 * t) + lean * t * t
            rings.append([(r, x + off, z) for x, z in ring_section(r, w, h, d)])
        one = loft(rings, look)
        me = one.mesh()
        one = Shape.of(modified(me, "SUBSURF", levels=1, render_levels=1))
        out = one if out is None else out + one
    all_ = None
    for i in range(n):
        q = out.turned(Matrix.Rotation(2 * math.pi * i / n, 4, "Z"))
        all_ = q if all_ is None else all_ + q
    return all_


def tyre(r, w, rim, blocks=36):
    """w = section width. Shoulders carry cross grooves, the tread three channels."""
    a, t = w / 2, w / 2 * 0.80
    side = r - rim
    half = [(rim - 0.6, a * 0.62), (rim + 0.4, a * 0.80), (rim + 1.2, a * 0.86), (rim + side * 0.32, a * 0.985), (rim + side * 0.44, a), (rim + side * 0.47, a + 0.14),
            (rim + side * 0.53, a + 0.12), (rim + side * 0.56, a * 0.995), (rim + side * 0.78, a * 0.95), (r - 1.1, a * 0.89), (r - 0.35, a * 0.84), (r, t * 0.93)]
    g, k = 0.75, t * 0.50
    prof = half + [(r, k + 0.45), (r - g, k + 0.32), (r - g, k - 0.32), (r, k - 0.45), (r, 0.4), (r - g, 0.28)]
    prof = prof + [(p, -h) for p, h in prof[::-1]]
    turn = [(i + q) / blocks * 2 * math.pi for i in range(blocks) for q in (0, 0.045, 0.15, 0.195)]
    n, v, f = len(turn), [], []
    for p, h in prof:
        for i, q in enumerate(turn):
            low = i % 4 in (1, 2) and abs(h) > k + 0.4 and p > r - 1.2
            v.append(((p - (g if low else 0)) * math.cos(q), (p - (g if low else 0)) * math.sin(q), h))
    m = len(prof)
    for j in range(m):
        for i in range(n):
            f.append((j * n + i, j * n + (i + 1) % n, (j + 1) % m * n + (i + 1) % n, (j + 1) % m * n + i))
    return Shape(v, f, "rubber").outward()


def nuts(n, r, h, look="chrome", size=0.95, tall=1.5):
    one = lathe([(0, tall), (size * 0.62, tall), (size, tall * 0.8), (size, 0)], look, 6)
    return stack_up([one.moved(r * math.cos(2 * math.pi * (i + 0.5) / n), r * math.sin(2 * math.pi * (i + 0.5) / n), h) for i in range(n)])


def stack_up(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


def wheel(style, r, w, rim, look="satin"):
    """All wheels: tyre, rim barrel, face by style, disc, nuts and cap."""
    parts = [tyre(r, w, rim, 44 if r > 40 else 36)]
    a = w / 2
    lip = a * 0.80
    if style in ("bus", "dual"):
        # Steel 22.5 inch wheel: deep dish with hand holes; the hub stands proud in front, sunk behind.
        d = 1 if style == "bus" else -1
        face = a * 0.25 if d > 0 else -a * 0.55
        parts.append(lathe([(rim - 0.4, lip - 0.6), (rim + 0.7, lip + 0.5), (rim - 0.2, lip + 0.9), (rim - 1.3, lip), (rim - 2.0, lip - 3), (rim - 2.6, face + 2), (rim - 4.2, face - 0.6),
                            (rim * 0.80, face - 0.4), (rim * 0.62, face + 1.6), (rim * 0.55, face + 2.4), (0, face + 2.4)], look, 64))
        for i in range(10):
            t = 2 * math.pi * i / 10
            parts.append(lathe([(0, 0.5), (2.1, 0.5), (2.6, 0.75), (3.0, 0.5), (3.1, 0)], ["under", "under", look, look], 14).moved(rim * 0.72 * math.cos(t), rim * 0.72 * math.sin(t), face + 0.35))
        parts.append(nuts(10, rim * 0.50, face + 2.3, "chrome", 1.9, 3.0))
        parts.append(lathe([(0, 6.5), (4.5, 6.5), (6.3, 5.8), (7.2, 4.0), (7.6, 0)], ["steel", "steel", "steel"], 28).moved(0, 0, face + 2.3))
        parts.append(lathe([(rim - 1.2, -lip), (rim - 2.4, 0), (rim - 2.6, face)], "steel", 48).flipped())
        return stack_up(parts)
    barrel = [(rim - 0.2, lip - 1.2), (rim + 0.75, lip - 0.1), (rim + 0.8, lip + 0.45), (rim + 0.1, lip + 0.75), (rim - 0.8, lip + 0.45), (rim - 1.25, lip - 0.5), (rim - 1.7, lip - 2.4),
              (rim - 2.6, 0), (rim - 2.8, -lip * 0.7), (rim - 1.2, -lip), (rim - 0.4, -lip)]
    parts.append(lathe(barrel, [look] * 6 + ["steel"] * 5, 72))
    hub = lip - 3.2
    disc_r = rim * 0.70
    parts.append(lathe([(0, 0.0), (disc_r * 0.45, 0.0), (disc_r * 0.47, -1.6), (disc_r, -1.6), (disc_r, -4.2), (disc_r * 0.4, -4.2), (0, -4.2)], ["steel", "steel", "satin", "steel", "steel"], 48).moved(0, 0, lip - 6.2))
    if style == "steel":
        # Pressed steel wheel with a ring of round holes, as on delivery vans.
        parts.append(lathe([(rim - 1.7, lip - 2.6), (rim * 0.86, lip - 5.2), (rim * 0.74, lip - 5.0), (rim * 0.58, lip - 3.4), (rim * 0.44, lip - 3.2), (rim * 0.36, lip - 4.0), (0, lip - 4.0)], look, 64))
        for i in range(12):
            t = 2 * math.pi * i / 12
            parts.append(lathe([(0, 0.25), (1.05, 0.25), (1.35, 0.42), (1.6, 0)], ["under", look, look], 12).moved(rim * 0.77 * math.cos(t), rim * 0.77 * math.sin(t), lip - 5.0))
        parts.append(nuts(6, rim * 0.40, lip - 3.8, "chrome", 1.2, 2.0))
        parts.append(lathe([(0, 2.6), (2.6, 2.6), (3.6, 2.0), (3.9, 0)], "trim", 24).moved(0, 0, lip - 4.0))
        return stack_up(parts)
    top = rim - 1.0
    if style == "twin5":
        parts.append(spokes(5, [(4.2, 3.0, hub + 0.2, 3.6), (8, 2.7, hub + 0.35, 3.4), (14, 2.4, hub + 1.2, 3.0), (top - 2.5, 2.5, hub + 2.5, 2.7), (top, 3.1, hub + 2.9, 2.9)], look, twin=3.5))
    elif style == "ten":
        parts.append(spokes(10, [(4.4, 2.5, hub + 0.3, 3.4), (9, 2.1, hub + 0.5, 3.3), (15, 1.9, hub + 1.5, 3.0), (top - 2, 2.3, hub + 2.7, 2.8), (top, 3.2, hub + 2.9, 3.0)], look))
    elif style == "blade6":
        parts.append(spokes(6, [(4.0, 4.4, hub + 0.2, 3.6), (9, 4.0, hub + 0.4, 3.4), (15, 4.4, hub + 1.4, 3.0), (top - 2, 5.6, hub + 2.6, 2.8), (top, 6.6, hub + 2.9, 3.0)], look))
    elif style == "aero":
        # Hybrid's covered wheel: broad vanes with dark gaps.
        parts.append(spokes(5, [(4.2, 5.0, hub + 0.4, 3.2), (9, 6.2, hub + 0.7, 3.0), (15, 8.2, hub + 1.7, 2.6), (top - 2, 10.6, hub + 2.7, 2.4), (top, 11.6, hub + 2.9, 2.6)], look, lean=2.6))
        parts.append(lathe([(rim - 1.2, 1.2), (rim - 4.4, 1.35), (rim - 4.8, 0.6), (rim - 1.2, 0)], look, 64, close=True).moved(0, 0, hub + 1.35))
    parts.append(lathe([(0, hub + 1.0), (3.0, hub + 1.0), (3.3, hub + 0.8), (3.35, hub + 0.2), (4.4, hub + 0.1), (6.8, hub - 0.3), (7.3, hub - 0.9), (7.4, hub - 3.6), (0, hub - 3.6)],
                       ["gloss", "chrome", "chrome", look, look, look, "steel"], 40))
    parts.append(nuts(5, 5.35, hub - 0.5, "steel", 0.95, 0.9))
    return stack_up(parts)


LAY = Matrix.Rotation(math.radians(90), 4, "X")      # local Z (outer face) -> -Y: the right side of the car, +Y in Unreal


# ---------------------------------------------------------------- finishing: normals, colours, uv, export

class Final:
    def __init__(self):
        self.v, self.t, self.n, self.uv, self.m, self.count = [], [], [], [], [], 0

    def put(self, s, normals, tri_vert, tri_loop, tri_face, uv=None):
        """normals per corner; triangles as corner indices."""
        self.v.append(s.v)
        self.t.append(tri_vert + self.count)
        self.n.append(normals[tri_loop])
        look = np.array([ID[m] for m in s.m])[tri_face]
        self.m.append(look)
        self.uv.append(uv(s.v[tri_vert], look) if uv else np.full((len(tri_vert), 3, 2), np.nan))
        self.count += len(s.v)

    def join(self):
        for k in ("v", "t", "n", "uv", "m"):
            setattr(self, k, np.concatenate(getattr(self, k)))
        return self


def corners(s, angle=38, weighted=True):
    """Corner normals with hard edges by angle, and the triangles of the shape."""
    me = s.mesh()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(angle))
    if weighted:
        me = modified(me, "WEIGHTED_NORMAL", keep_sharp=True, weight=50, mode="FACE_AREA")
    n = np.empty(len(me.loops) * 3)
    me.corner_normals.foreach_get("vector", n)
    me.calc_loop_triangles()
    k = len(me.loop_triangles)
    tv, tl, tf = np.empty(k * 3, int), np.empty(k * 3, int), np.empty(k, int)
    me.loop_triangles.foreach_get("vertices", tv)
    me.loop_triangles.foreach_get("loops", tl)
    me.loop_triangles.foreach_get("polygon_index", tf)
    fn = np.empty(len(me.polygons) * 3)
    me.polygons.foreach_get("normal", fn)
    if _stage.get("work"):
        _stage["work"].data = _blank()
    bpy.data.meshes.remove(me)
    return n.reshape(-1, 3), tv.reshape(-1, 3), tl.reshape(-1, 3), tf, fn.reshape(-1, 3)


def on_skin(s, sk):
    """Corner normals of cut or raised shapes: the skin's own wherever a face runs along it."""
    n, tv, tl, tf, fn = corners(s, 38, False)
    near = [sk.near(p)[1] for p in s.v]
    near = np.array(near)
    loop = 0
    for i, q in enumerate(s.f):
        m = near[list(q)]
        along = float(fn[i] @ m.mean(0))
        if along > 0.80:
            n[loop:loop + len(q)] = m
            # A big flat piece of the tail (a van's rear doors) that ends on a crease of the skin takes the normal of its own side of the
            # crease, else it looks dented. Not the flanks: along a curved shoulder neighbours would disagree and show as facets.
            P = s.v[list(q)]
            to = P.mean(0) - P
            far = np.linalg.norm(to, axis=1)
            if far.max() > 10 and abs(fn[i][0]) > 0.9:
                for k in range(len(q)):
                    if far[k] > 5 and m[k] @ fn[i] < 0.9976:
                        side = np.asarray(sk.near(P[k] + to[k] / far[k] * 3.0)[1])
                        if side @ fn[i] > m[k] @ fn[i] + 0.0008:
                            n[loop + k] = side
        loop += len(q)
    return n, tv, tl, tf


def dense_path(p, step):
    """The same path with a point every step."""
    p = np.asarray(p, float)
    d = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))))
    q = np.linspace(0, d[-1], max(2, int(d[-1] / step)))
    return np.stack((np.interp(q, d, p[:, 0]), np.interp(q, d, p[:, 1])), 1)


def finish(car):
    out = Final()
    car.body = Shape.of(car.live)
    low = car.body.v[:, 2].min() + 7
    for i, q in enumerate(car.body.f):       # the floor of the car is bare and dirty
        p = car.body.v[list(q)]
        if p[:, 2].max() < low and abs(np.cross(p[1] - p[0], p[2] - p[0]) @ (0, 0, 1)) > 0.75 * np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])):
            car.body.m[i] = "under"
    for s in [car.body] + car.shells:
        n, tv, tl, tf = on_skin(s, car.skin)
        out.put(s, n, tv, tl, tf)
    if car.parts:
        s = stack_up(car.parts)
        n, tv, tl, tf, _ = corners(s)
        out.put(s, n, tv, tl, tf)
    for s, uv in car.signs:
        n, tv, tl, tf, _ = corners(s, 30, False)
        out.put(s, n, tv, tl, tf, uv)
    return tidy(out.join())


def tidy(fin, weld=0.012, thin=0.006):
    """Closes the gaps and turns the slivers that cuts leave behind (both smaller than a tenth of a millimetre).
    Unreal's simplifier throws points far out of the car when it meets them."""
    v = fin.v
    tree = KDTree(len(v))
    for i, p in enumerate(v):
        tree.insert(p, i)
    tree.balance()
    to = np.full(len(v), -1)
    for i in range(len(v)):
        if to[i] < 0:
            for _, k, _ in tree.find_range(v[i], weld):
                if to[k] < 0:
                    to[k] = i
    t, n, uv, m = to[fin.t], fin.n.copy(), fin.uv.copy(), fin.m.copy()
    alive = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    turned = 0

    def measure(k):
        P = v[t[k]]
        e = np.array([np.linalg.norm(P[(i + 1) % 3] - P[i]) for i in range(3)])
        i = int(np.argmax(e))
        return i, e[i], np.linalg.norm(np.cross(P[1] - P[0], P[2] - P[0])) / max(e[i], 1e-9)     # longest side, its length, height over it

    for _ in range(4):
        P = v[t]
        E = np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).max(1)
        H = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / np.maximum(E, 1e-9)
        bad = [int(k) for k in np.flatnonzero(alive & (H < thin))]
        if not bad:
            break
        by_edge = {}
        for k in np.flatnonzero(alive):
            for i in range(3):
                by_edge.setdefault((int(t[k, i]), int(t[k, (i + 1) % 3])), []).append(int(k))
        touched = set()
        for k in bad:
            if k in touched:
                continue
            i, long_, _ = measure(k)
            a, b, c = int(t[k, i]), int(t[k, (i + 1) % 3]), int(t[k, (i + 2) % 3])
            other = [q for q in by_edge.get((b, a), []) if alive[q] and q != k]
            if len(other) != 1 or other[0] in touched:
                continue
            q = other[0]
            j = next(i for i in range(3) if t[q, i] == b and t[q, (i + 1) % 3] == a)
            jb, ja, jd = j, (j + 1) % 3, (j + 2) % 3
            d = int(t[q, jd])
            if c == d:
                alive[k] = alive[q] = False         # two slivers back to back
                touched |= {k, q}
                continue
            # c lies on the side a-b of the neighbour: split the neighbour there and drop the sliver.
            s = float(np.clip((v[c] - v[b]) @ (v[a] - v[b]) / max(long_ ** 2, 1e-12), 0, 1))
            nc = n[q, jb] * (1 - s) + n[q, ja] * s
            nc /= max(np.linalg.norm(nc), 1e-9)
            uc = uv[q, jb] * (1 - s) + uv[q, ja] * s
            tb, ta, td = (n[q, jb].copy(), uv[q, jb].copy()), (n[q, ja].copy(), uv[q, ja].copy()), (n[q, jd].copy(), uv[q, jd].copy())
            t[k], n[k], uv[k], m[k] = (b, c, d), (tb[0], nc, td[0]), (tb[1], uc, td[1]), m[q]
            t[q], n[q], uv[q] = (c, a, d), (nc, ta[0], td[0]), (uc, ta[1], td[1])
            touched |= {k, q}
            turned += 1
    P = v[t]
    g = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    size = np.linalg.norm(g, axis=1)
    gone = alive & (size / np.maximum(np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).max(1), 1e-9) < 0.001)
    keep = alive & ~gone
    print("HV tidy: %d of %d points welded, %d slivers turned, %d triangles left out" % ((to != np.arange(len(v))).sum(), len(v), turned, (~keep).sum()))
    flat = (g / np.maximum(size, 1e-12)[:, None])[:, None, :]
    weak = np.linalg.norm(n, axis=2, keepdims=True) < 0.5
    n = np.where(weak, flat, n)
    fin.t, fin.n, fin.uv, fin.m = t[keep], n[keep] / np.linalg.norm(n[keep], axis=2, keepdims=True), uv[keep], m[keep]
    return fin


def finish_plain(s):
    out = Final()
    n, tv, tl, tf, _ = corners(s, 34)
    out.put(s, n, tv, tl, tf)
    return tidy(out.join())


def shade_of(fin, extra=None, rays=20, reach=90.0, ground=True):
    """Ambient shade per triangle corner: how much sky each point sees within reach."""
    v, t = fin.v, fin.t
    tris = [tuple(q) for q in t]
    pts = [tuple(p) for p in v]
    if extra is not None:
        base = len(pts)
        pts += [tuple(p) for p in extra.v]
        tris += [tuple(i + base for i in f[:3]) for f in extra.f] + [(f[0] + base, f[2] + base, f[3] + base) for f in extra.f if len(f) == 4]
    if ground:
        b = len(pts)
        pts += [(-3000, -3000, 0), (3000, -3000, 0), (3000, 3000, 0), (-3000, 3000, 0)]
        tris += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    tree = BVHTree.FromPolygons(pts, tris)
    rng = np.random.default_rng(3)
    d = rng.normal(size=(rays, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    # On long triangles look a little inside the corner: a corner tucked under a frame is dark, the wall that starts there is not.
    inside = v[t].mean(1, keepdims=True) - v[t]
    far = np.linalg.norm(inside, axis=2, keepdims=True)
    P = (v[t] + inside / np.maximum(far, 1e-6) * np.clip((far - 8) * 0.35, 0, 8)).reshape(-1, 3)
    N = fin.n.reshape(-1, 3)
    key = np.round(np.hstack((P * 20, N * 6))).astype(np.int64)
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    val = np.empty(len(first))
    for k, i in enumerate(first):
        n = N[i]
        o = Vector(P[i] + n * 0.25)
        lit = 0.0
        for q in d:
            w = q + n
            w /= max(np.linalg.norm(w), 1e-6)
            hit = tree.ray_cast(o, w, reach)
            lit += 1.0 if hit[0] is None else (hit[3] / reach) ** 1.2 * 0.8
        val[k] = lit / rays
    return val[back.ravel()].reshape(-1, 3)


def to_mesh(name, fin, shade=None, slots=True):
    me = bpy.data.meshes.new(name)
    used = np.unique(fin.t)
    remap = np.full(len(fin.v), -1)
    remap[used] = np.arange(len(used))
    t = remap[fin.t]
    good = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    v = fin.v[used]
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    t, n, uv, m = t[good], fin.n[good], fin.uv[good], fin.m[good]
    me.loops.add(len(t) * 3)
    me.loops.foreach_set("vertex_index", t.ravel())
    me.polygons.add(len(t))
    me.polygons.foreach_set("loop_start", np.arange(len(t)) * 3)
    P = v[t]
    looks = [LOOK[NAMES[i]] for i in range(len(NAMES))]
    if slots:
        for s in SLOTS:
            me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        me.polygons.foreach_set("material_index", np.array([l[0] for l in looks])[m])
    else:
        for s in NAMES:
            me.materials.append(preview_material(s))
        me.polygons.foreach_set("material_index", m)
    me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    # UV0: box projection in metres unless the shape brought its own.
    ax = np.argmax(np.abs(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])), axis=1)
    pick = np.array(((1, 2), (0, 2), (0, 1)))[ax]
    flat = np.take_along_axis(P, np.repeat(pick[:, None, :], 3, 1), 2) / 100
    uv0 = np.where(np.isnan(uv), flat, uv)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv0.astype(np.float32).ravel())
    col = np.ones((len(t), 3, 4), np.float32)
    col[..., 0] = np.array([l[1] for l in looks])[m][:, None]
    col[..., 1] = np.array([l[2] for l in looks])[m][:, None]
    col[..., 2] = np.clip(P[..., 2] / 320, 0, 1)
    if shade is not None:
        col[..., 3] = shade[good]
    me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER").data.foreach_set("color", col.ravel())
    me.update(calc_edges=True)
    me.normals_split_custom_set([tuple(q) for q in n.reshape(-1, 3)])
    return me


def hull(points):
    """A light convex shape round points: the outermost ones in 60 directions."""
    dirs = [Vector((math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b))) for b in (-1.2, -0.55, 0, 0.45, 0.95, 1.4) for a in np.arange(0, 2 * math.pi, math.pi / 5)]
    pick = {int(np.argmax(points @ np.array(d))) for d in dirs}
    bm = bmesh.new()
    for i in pick:
        bm.verts.new(points[i])
    out = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[g for g in out["geom_interior"] + out["geom_unused"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = bpy.data.meshes.new("hull")
    bm.to_mesh(me)
    bm.free()
    return me


def export(name, me, body=None):
    """FBX for import_cars.py; body = points for the collision hull (UCX_)."""
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    if body is not None:
        shell = bpy.data.objects.new("UCX_%s_00" % name, hull(body))
        bpy.context.scene.collection.objects.link(shell)
        shell.select_set(True)
    bpy.context.view_layer.objects.active = ob
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_ALL", bake_anim=False, mesh_smooth_type="FACE", colors_type="LINEAR", path_mode="STRIP")
    bpy.data.objects.remove(ob)
    if body is not None:
        bpy.data.objects.remove(shell)
    print("HV wrote %s: %d triangles, %d slots" % (name, len(me.polygons), len({p.material_index for p in me.polygons})))


# ---------------------------------------------------------------- pictures

PAINT = {"Taxi": (0.84, 0.36, 0.004), "Sedan": (0.030, 0.050, 0.095), "SUV": (0.012, 0.012, 0.014), "Pickup": (0.22, 0.012, 0.012), "Van": (0.72, 0.73, 0.72), "Truck": (0.035, 0.12, 0.085),
         "Bus": (0.66, 0.68, 0.70)}
SECOND = {"Truck": (0.68, 0.69, 0.68), "Bus": (0.008, 0.045, 0.16)}
CURRENT = {"paint": (0.3, 0.3, 0.32), "paint2": (0.02, 0.09, 0.30)}


def preview_material(look):
    name = "pv_" + look
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    base, metal, rough, coat, glow = {
        "paint": (CURRENT["paint"], 0.35, 0.38, 1, 0), "paint2": (CURRENT["paint2"], 0.2, 0.4, 1, 0), "glass": ((0.012, 0.015, 0.016), 0, 0.02, 1, 0),
        "trim": ((0.018, 0.018, 0.019), 0, 0.62, 0, 0), "gloss": ((0.008, 0.008, 0.009), 0, 0.12, 1, 0), "under": ((0.02, 0.019, 0.018), 0, 0.9, 0, 0),
        "cloth": ((0.05, 0.05, 0.055), 0, 0.9, 0, 0), "chrome": ((0.75, 0.76, 0.78), 1, 0.08, 0, 0), "satin": ((0.42, 0.43, 0.45), 1, 0.30, 0, 0), "steel": ((0.16, 0.16, 0.165), 1, 0.45, 0, 0),
        "mirror": ((0.8, 0.82, 0.85), 1, 0.02, 0, 0), "rubber": ((0.016, 0.016, 0.017), 0, 0.82, 0, 0), "beam": ((0.8, 0.84, 0.9), 0.2, 0.1, 1, 0.6), "drl": ((0.9, 0.93, 1), 0, 0.2, 1, 3.0),
        "clear": ((0.35, 0.37, 0.4), 0.6, 0.15, 1, 0), "tail": ((0.16, 0.004, 0.006), 0, 0.15, 1, 0), "tailbar": ((0.5, 0.01, 0.012), 0, 0.2, 1, 0.7), "amber": ((0.6, 0.18, 0.02), 0, 0.2, 1, 0),
        "reverse": ((0.6, 0.6, 0.6), 0, 0.2, 1, 0), "sign": ((0.7, 0.7, 0.7), 0, 0.4, 0, 0), "lit": ((0.9, 0.85, 0.6), 0, 0.4, 0, 1.0), "led": ((0.02, 0.02, 0.02), 0, 0.3, 0, 0)}[look]
    s.inputs["Base Color"].default_value = (*base, 1)
    s.inputs["Metallic"].default_value = metal
    s.inputs["Roughness"].default_value = rough
    s.inputs["Coat Weight"].default_value = coat
    s.inputs["Coat Roughness"].default_value = 0.03
    if glow:
        s.inputs["Emission Color"].default_value = (*base, 1)
        s.inputs["Emission Strength"].default_value = glow
    if look in ("sign", "lit", "led") and os.path.exists(os.path.join(OUT, "T_CarSigns.png")):
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(OUT, "T_CarSigns.png"), check_existing=True)
        m.node_tree.links.new(t.outputs[0], s.inputs["Base Color"])
        m.node_tree.links.new(t.outputs[1], s.inputs["Alpha"])
        if look != "sign":
            m.node_tree.links.new(t.outputs[0], s.inputs["Emission Color"])
            s.inputs["Emission Strength"].default_value = 1.2 if look == "lit" else 4
    return m


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _stage.clear()
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01


def studio(L, W, H, grid=False):
    """Overcast-bright street: sky, low sun, asphalt, and plain house fronts for the paint to reflect."""
    sc = bpy.context.scene
    world = bpy.data.worlds.new("W")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    if grid:
        bg.inputs[0].default_value = (0.8, 0.85, 0.9, 1)
    else:
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "MULTIPLE_SCATTERING"
        sky.sun_elevation = math.radians(38)
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs[0])
        bg.inputs[1].default_value = 0.35
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sun.data.energy, sun.data.angle, sun.data.color = 5.5, 0.02, (1.0, 0.93, 0.82)
        sun.rotation_euler = Vector((0.55 if OPT.get("sun") != "rear" else -0.7, 0.55, 0.62)).to_track_quat("Z", "Y").to_euler()
        sc.collection.objects.link(sun)

    def plain(name, color, rough):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        s.inputs["Base Color"].default_value = (*color, 1)
        s.inputs["Roughness"].default_value = rough
        return m

    def put(s, mat):
        me = s.mesh()
        me.materials.clear()
        me.materials.append(mat)
        me.polygons.foreach_set("material_index", [0] * len(me.polygons))
        ob = bpy.data.objects.new("env", me)
        sc.collection.objects.link(ob)
    put(Shape([(-9000, -9000, 0), (9000, -9000, 0), (9000, 9000, 0), (-9000, 9000, 0)], [(0, 1, 2, 3)]), plain("road", (0.055, 0.055, 0.058), 0.8))
    if not grid:
        rng = random.Random(4)
        for side in (-1, 1):
            x = -7000
            while x < 7000:
                w, h = rng.uniform(900, 1700), rng.uniform(900, 3200) * (1 if side < 0 else 0.35)
                g = rng.uniform(0.12, 0.4)
                put(box((x + w / 2, side * 3400, h * 0.75), (w - 20, 900, h * 1.5), bevel=0), plain("wall", (g, g * 0.9, g * 0.8), 0.8))
                x += w + rng.choice((0, 0, 700))
        put(box((-8000, 0, 700), (400, 5000, 1400), bevel=0), plain("end", (0.2, 0.2, 0.22), 0.8))


def shoot(path, eye, look, lens=50, res=(1600, 900), ortho=0, samples=64):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("Cam")
    if not cam:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        sc.collection.objects.link(cam)
        sc.camera = cam
        cam.data.clip_start, cam.data.clip_end = 5, 40000
        sc.render.engine = "CYCLES"
        pr = bpy.context.preferences.addons["cycles"].preferences
        try:
            pr.compute_device_type = "OPTIX"
            pr.get_devices()
            for d in pr.devices:
                d.use = d.type == "OPTIX"
            sc.cycles.device = "GPU"
        except TypeError:
            pass
        sc.cycles.use_denoising = True
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    sc.cycles.samples = samples
    cam.data.type = "ORTHO" if ortho else "PERSP"
    if ortho:
        cam.data.ortho_scale = ortho
    cam.data.lens = lens
    cam.location = eye
    cam.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def grid_lines(axis, L, H, off):
    """Lines every 10 cm in front of the car, for measuring in the flat views."""
    v, f = [], []

    def bar(a, b, w):
        a, b = np.array(a, float), np.array(b, float)
        s = np.array((b - a)[::-1]) * (1, -1) / np.linalg.norm(b - a) * w
        i = len(v)
        v.extend([a - s, a + s, b + s, b - s])
        f.append((i, i + 1, i + 2, i + 3))
    for x in range(-int(L), int(L) + 1, 10):
        bar((x, 0), (x, H), 0.35 if x % 50 == 0 else 0.08)
    for z in range(0, int(H) + 1, 10):
        bar((-L, z), (L, z), 0.35 if z % 50 == 0 else 0.08)
    p = np.array(v)
    P = {"side": np.stack((p[:, 0], p[:, 0] * 0 + off, p[:, 1]), 1), "front": np.stack((p[:, 0] * 0 + off, p[:, 0], p[:, 1]), 1), "rear": np.stack((p[:, 0] * 0 - off, p[:, 0], p[:, 1]), 1),
         "top": np.stack((p[:, 0], p[:, 1] - H / 2, p[:, 0] * 0 + off), 1)}[axis]
    ob = bpy.data.objects.new("grid", Shape(P, f).mesh())
    ob.data.materials.clear()
    m = bpy.data.materials.new("line")
    m.use_nodes = True
    s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    s.inputs["Base Color"].default_value = (1, 0, 0.1, 1)
    s.inputs["Emission Color"].default_value = (1, 0, 0.1, 1)
    s.inputs["Emission Strength"].default_value = 1
    ob.data.materials.append(m)
    ob.data.polygons.foreach_set("material_index", [0] * len(ob.data.polygons))
    bpy.context.scene.collection.objects.link(ob)
    return ob


def pictures(name, spec, body, wheels):
    L, W, H = spec["size"]
    views = OPT.get("view", "quarter").split(",")
    res = int(OPT.get("res", 1600))
    size = (res, res * 9 // 16)
    flat = "grid" in views
    for me in (body, wheels):
        me["keep"] = 1
    studio(L, W, H, flat)
    sc = bpy.context.scene
    sc.collection.objects.link(bpy.data.objects.new("body", body))
    for x, y, z, r, yaw in spec["wheels"]:
        ob = bpy.data.objects.new("wheel", wheels)
        ob.location, ob.rotation_euler = (x, y, z), (0, 0, math.radians(yaw))
        sc.collection.objects.link(ob)
    os.makedirs(PICS, exist_ok=True)
    p = lambda v: os.path.join(PICS, "%s_%s.png" % (name, v))
    k = max(L / 480, 0.9 * H / 150)
    n = int(OPT.get("samples", 48))
    mid = (0, 0, H * 0.45)
    if flat:
        for ax, eye, w in (("side", (0, 3000, H / 2), L * 1.06), ("front", (3000, 0, H / 2), W * 1.9), ("rear", (-3000, 0, H / 2), W * 1.9), ("top", (0, 0, 3000), L * 1.06)):
            if OPT.get("ax", ax) != ax and ax not in OPT.get("ax", ax).split("+"):
                continue
            g = grid_lines(ax, L / 2 + 20 if ax in ("side", "top") else W / 2 + 60, (H if ax != "top" else W) + 10, (W / 2 + 60) if ax == "side" else (H + 60) if ax == "top" else L / 2 + 60)
            if ax == "top":
                cam = shoot(p("grid_top"), (0, 0.01, 3000), (0, 0, 0), res=size, ortho=w, samples=16)
            else:
                shoot(p("grid_" + ax), eye, (0, 0, H / 2), res=size, ortho=w, samples=16)
            bpy.data.objects.remove(g)
        return
    for v in views:
        if v == "quarter":
            shoot(p(v), (520 * k, 400 * k, 95 + 30 * k), mid, 50, size, samples=n)
        elif v == "kerb":
            shoot(p(v), (430 * k, -470 * k, 110 + 40 * k), mid, 50, size, samples=n)
        elif v == "side":
            shoot(p(v), (20, 800 * k, 100 + 20 * k), (0, 0, H * 0.48), 52, size, samples=n)
        elif v == "front":
            shoot(p(v), (760 * k, 60, 110 + 20 * k), (L / 2 - 60, 0, H * 0.47), 70 if W < 230 else 60, size, samples=n)
        elif v == "rear":
            shoot(p(v), (-540 * k, 380 * k, 110 + 40 * k), mid, 50, size, samples=n)
        elif v == "tail":
            shoot(p(v), (-760 * k, -40, 110 + 20 * k), (-L / 2 + 60, 0, H * 0.47), 70 if W < 230 else 60, size, samples=n)
        elif v == "high":
            shoot(p(v), (420 * k, 420 * k, 380 * k), mid, 50, size, samples=n)
        elif v == "close":
            shoot(p(v), (L / 2 + 170, 190, 105), (L / 2 - 50, 45, 62 if H < 200 else 90), 45, size, samples=n)
        elif v == "door":
            shoot(p(v), (30, W / 2 + 260, 150), (10, 0, 85), 35, size, samples=n)
        elif v == "back":
            shoot(p(v), (-L / 2 - 170, 190, 125), (-L / 2 + 50, 45, 80), 45, size, samples=n)
        elif v == "wheel":
            x = spec["wheels"][0][0]
            shoot(p(v), (x + 90, W / 2 + 190, 60), (x, W / 2 - 10, 36), 50, size, samples=n)


# ================================================================ dressing: the pieces every vehicle shares

SIDE, TOP, FRONT, REAR = view("side"), view("top"), view("front"), view("rear")

ATLAS = {   # places in T_CarSigns (Scripts/make_car_signs.py), left, top, right, bottom in pixels of 2048 x 2048
    "roof": (0, 0, 768, 224), "checks": (0, 256, 2048, 320), "taxi": (800, 0, 1312, 224), "number": (1344, 0, 1664, 128), "rate": (1344, 128, 1664, 224),
    "plate0": (0, 352, 400, 552), "plate1": (416, 352, 816, 552), "plate2": (832, 352, 1232, 552), "plate3": (1248, 352, 1648, 552), "plate4": (1664, 352, 2048, 552),
    "route": (0, 576, 1536, 832), "routeside": (0, 848, 1280, 1008), "line": (1568, 576, 2048, 832), "van": (0, 1040, 1536, 1424), "vanback": (1568, 1040, 2048, 1424),
    "truck": (0, 1456, 1536, 1840), "ad": (0, 1856, 2048, 2048), "fleet": (1568, 1456, 2048, 1584), "usdot": (1568, 1600, 2048, 1840)}


def atlas_uv(m, w, h, place):
    """UVs for a flat sign: m puts its middle, x to the reader's right, y up."""
    back = np.array(Matrix(m).inverted())
    x0, y0, x1, y1 = (q / 2048 for q in ATLAS[place])

    def uv(p, look):
        q = p @ back[:3, :3].T + back[:3, 3]
        s, t = np.clip(q[..., 0] / w + 0.5, 0, 1), np.clip(q[..., 1] / h + 0.5, 0, 1)
        return np.stack((x0 + (x1 - x0) * s, 1 - (y1 + (y0 - y1) * t)), -1)
    return uv


def flat_sign(car, m, w, h, place, look="sign", inset=0.0):
    q = Shape([(-w / 2, -h / 2, inset), (w / 2, -h / 2, inset), (w / 2, h / 2, inset), (-w / 2, h / 2, inset)], [(0, 1, 2, 3)], look).turned(m)
    car.signs.append((q, atlas_uv(m, w, h, place)))


def skin_sign(car, side, x0, z0, x1, z1, place, look="sign", lift=0.12, step=4.0, v=None, share=1.0):
    """Lettering that lies on the skin: x0 is at the reader's left. side 1 = as drawn (left of the car), -1 = the other side."""
    v = v or SIDE
    U, V, N = (np.array(q, float) for q in v)
    nx, nz = max(2, int(abs(x1 - x0) / step) + 1), max(2, int(abs(z1 - z0) / step) + 1)
    flip = np.array((1, side, 1))
    pts = []
    for j in range(nz):
        for i in range(nx):
            p, n = car.spot(v, x0 + (x1 - x0) * i / (nx - 1), z0 + (z1 - z0) * j / (nz - 1))
            pts.append((p + n * lift) * flip)
    f = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(nz - 1) for i in range(nx - 1)]
    s = Shape(pts, f, look)
    if np.cross(s.v[1] - s.v[0], s.v[nx] - s.v[0]) @ (N * flip) < 0:
        s = s.flipped()
    X0, Y0, X1, Y1 = (q / 2048 for q in ATLAS[place])
    X1 = X0 + (X1 - X0) * share

    def uv(p, look):
        a, b = np.clip((p @ U - x0) / (x1 - x0), 0, 1), np.clip((p @ V - z0) / (z1 - z0), 0, 1)
        return np.stack((X0 + (X1 - X0) * a, 1 - (Y1 + (Y0 - Y1) * b)), -1)
    car.signs.append((s, uv))


def spans(outline, h, axis=1):
    """Where the line v = h (or u = h) runs inside an outline."""
    o = 1 - axis
    hits = []
    for a, b in zip(outline, np.roll(outline, -1, 0)):
        if (a[axis] > h) != (b[axis] > h):
            hits.append(a[o] + (b[o] - a[o]) * (h - a[axis]) / (b[axis] - a[axis]))
    hits.sort()
    return list(zip(hits[::2], hits[1::2]))


def bars(car, outline, pitch, width, lo_d, hi_d, look, v, both=True, turn=0.0, lo=0):
    """Slats across an opening, cut to its outline; turn slants them."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    R = np.array(((c, s), (-s, c)))
    o = np.asarray(outline) @ R.T
    low, high = o[:, 1].min(), o[:, 1].max()
    n = max(1, int(round((high - low) / pitch)))
    for i in range(1, n):
        h = low + (high - low) / n * i
        for a, b in spans(o, h):
            if b - a > 1:
                k = max(2, int((b - a) / 10))
                car.strip(np.stack((np.linspace(a, b, k), np.full(k, h)), 1) @ R, width, lo_d, hi_d, look, v, lo=lo, both=both, step=12, round_=0.15)


def mirror(car, at, look="paint", scale=1.0, foot=None, tall=1.0):
    """Door mirror on the left, copied to the right. at = middle of the housing."""
    rows = []
    # across the car: (share, depth in x, height, middle x, middle z)
    for y, d, h, cx, cz in ((0.0, 4.5, 9.0, 0.6, -0.8), (0.06, 6.5, 11.0, 0.8, -0.4), (0.3, 8.4, 13.2, 1.0, 0), (0.62, 8.2, 13.6, 0.9, 0.1), (0.88, 6.6, 12.2, 0.2, 0.2), (0.97, 4.2, 9.4, -0.8, 0.3), (1.0, 2.0, 6.0, -1.6, 0.4)):
        ring = []
        for i in range(16):
            a = 2 * math.pi * i / 16
            c, s = math.cos(a), math.sin(a)
            x = d * 0.62 * math.copysign(abs(c) ** 0.75, c) + cx
            ring.append((max(x, -2.6), (y - 0.45) * 21, h * tall / 2 * math.copysign(abs(s) ** 0.62, s) + cz))
        rows.append(ring)
    m = Matrix.Translation(at) @ euler(z=-7) @ Matrix.Diagonal((scale, scale, scale, 1))
    house = Shape.of(modified(loft(rows, look).mesh(), "SUBSURF", levels=1, render_levels=1)).turned(m)
    o = rounded([(-7.6, -5.2 * tall), (8.6, -5.6 * tall), (8.8, 5.6 * tall), (-7.6, 5.4 * tall)], 2.4, 4)
    glass_view = ((0, 1, 0), (0, 0, 1), (-1, 0, 0))
    frame = prism(grow(o, 0.9), "gloss", 2.0, 3.15, glass_view).turned(m)
    glass = prism(o, "mirror", 2.0, 3.35, glass_view).turned(m)
    lamp = tube([(4.9, -4.5, -2.2), (5.6, 0, -2.3), (4.9, 5.0, -2.2), (2.8, 9.0, -2.0)], 0.45, "amber", 6).turned(m)
    car.add(house, frame, glass, lamp, both=True)
    if foot is not None:
        a, b = Vector(foot), Vector(at) + Vector((0.5, -4.5 * scale, -5.0 * scale * tall))
        k = (b - a)
        rows = []
        for t, dx, dz in ((0, 5.2, 2.1), (0.35, 4.6, 1.7), (0.7, 4.2, 1.6), (1.0, 4.4, 1.9)):
            c = a + k * t + Vector((0, 0, 1.2 * math.sin(t * math.pi)))
            rows.append([c + Vector((dx * scale * math.cos(q), 0, dz * scale * math.sin(q))) for q in np.linspace(0, 2 * math.pi, 13)[:-1]])
        car.add(loft(rows, "gloss"), both=True)


def handle(car, x, z, length=19.0, look="paint", tall=2.3, sill="chrome"):
    """Pull handle standing off a scooped recess."""
    o = flow([(x - length * 0.30, z), (x - length * 0.18, z + 2.5), (x, z + 3.0), (x + length * 0.18, z + 2.5), (x + length * 0.30, z), (x + length * 0.18, z - 2.6), (x, z - 3.1), (x - length * 0.18, z - 2.6)], 4, True)
    car.pocket(o, 1.5, look, SIDE, look)
    rows = []
    for t, off, k in ((0, 0.0, 0.8), (0.05, 1.3, 0.92), (0.16, 2.5, 1.0), (0.5, 2.9, 1.0), (0.84, 2.6, 1.0), (0.95, 1.5, 0.92), (1, 0.0, 0.75)):
        p, n = car.spot(SIDE, x + (t - 0.5) * length, z)
        c = p + n * off
        rows.append([c + np.array((0, 0, 1)) * tall / 2 * k * math.copysign(abs(math.sin(a)) ** 0.7, math.sin(a)) + n * 0.75 * math.copysign(abs(math.cos(a)) ** 0.7, math.cos(a)) for a in np.linspace(0, 2 * math.pi, 13)[:-1]])
    car.add(loft(rows, look), both=True)
    if sill:
        pts = [car.spot(SIDE, x + t * length, z - tall * 0.18) for t in np.linspace(-0.36, 0.36, 7)]
        car.add(tube([p + n * 3.55 for p, n in pts], 0.28, sill, 6), both=True)


def lens(car, v, u, w, r, depth=2.6, ring="chrome", look="beam", tag=None, both=True, aim=(1, 0, 0), squash=1.0):
    """One lamp unit: a bezel, a dark throat and a domed lens looking along aim."""
    p, n = car.spot(v, u, w)
    if p is None:
        return
    a = Vector(aim).normalized()
    p = Vector(p) - a * depth
    m = facing(p, a) @ Matrix.Diagonal((1, squash, 1, 1))
    s = lathe([(r * 1.32, -4.5), (r * 1.32, 0.9), (r * 1.22, 1.25), (r * 1.08, 0.9), (r, -0.6), (0, -0.6)], ["gloss", ring, ring, "gloss", "gloss"], 28)
    s = s + lathe([(r * 0.98, -0.5), (r * 0.93, 0.35), (r * 0.76, 0.95), (r * 0.5, 1.4), (r * 0.25, 1.65), (0, 1.75)], look, 28)
    car.add(s.turned(m), both=both)
    if tag:
        for y in ((1, -1) if both else (1,)):
            car.lamps[tag].append((p.x, p.y * y, p.z))


def wiper(car, v, root, tip, bow=0.0, lift=0.9, blade=0.62):
    """Arm and blade lying on a windscreen, drawn in a view."""
    a, b = np.array(root, float), np.array(tip, float)
    k = (b - a) / np.linalg.norm(b - a)
    side = np.array((-k[1], k[0]))
    pts = []
    for t in np.linspace(0, 1, 9):
        q = a + (b - a) * t + side * bow * math.sin(t * math.pi)
        p, n = car.spot(v, *q)
        pts.append((p, n))
    car.add(tube([p + n * (lift + 0.35) for p, n in pts[2:]], [0.35] + [0.5] * 5 + [0.3], "trim", 6))
    car.add(tube([p + n * 0.35 for p, n in pts[2:]], 0.28, "rubber", 5))
    arm = [pts[0][0] + pts[0][1] * 0.4, pts[0][0] * 0.7 + pts[2][0] * 0.3 + pts[1][1] * 2.0, pts[3][0] + pts[3][1] * 1.9, pts[5][0] + pts[5][1] * 1.5]
    car.add(tube(arm, [0.9, 0.75, 0.5, 0.45], "trim", 7))
    car.add(lathe([(0, 1.6), (0.9, 1.5), (1.25, 1.0), (1.3, -1)], "trim", 14).turned(facing(pts[0][0], pts[0][1])))


def plate(car, x, z, front, place, tilt=0.0, w=30.5, h=15.2, y=0.0):
    n = Vector((1 if front else -1, 0, math.tan(math.radians(tilt))))
    m = facing((x, y, z), n)
    s = prism(rounded([(-w / 2 - 0.8, -h / 2 - 0.8), (w / 2 + 0.8, -h / 2 - 0.8), (w / 2 + 0.8, h / 2 + 0.8), (-w / 2 - 0.8, h / 2 + 0.8)], 1.2, 3), "gloss", -1.2, 0.35, ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    car.add(s.turned(m))
    flat_sign(car, m, w, h, place, "sign", 0.45)


def fin(car, x, look="paint", length=17, tall=6.5):
    """Shark fin aerial."""
    p, n = car.spot(TOP, x, 0)
    rows = []
    for t, h in ((0, 0.25), (0.15, 1.6), (0.4, 3.9), (0.65, 5.9), (0.85, tall), (0.95, tall * 0.92), (1.0, tall * 0.55)):
        w = 2.4 * (1 - t * 0.45)
        rows.append([(p[0] + length * (0.5 - t) - (0.5 if t > 0.9 else 0), y * w * k, p[2] - 0.8 + z * (h + 0.8)) for y, z, k in ((-1, 0, 1), (-0.7, 0.35, 1), (-0.35, 0.75, 1), (-0.1, 0.97, 1), (0.1, 0.97, 1), (0.35, 0.75, 1), (0.7, 0.35, 1), (1, 0, 1))])
    car.add(Shape.of(modified(loft(rows, look).mesh(), "SUBSURF", levels=1, render_levels=1)))


def spoiler(car, x, z, half, reach=5.0, look="paint", lamp="tailbar"):
    """Lip over the rear window: from the roof at x to a little behind the glass at height z."""
    rows = []
    for y in np.linspace(-half, half, 11):
        t = abs(y) / half
        e = reach * (1 - 0.55 * t ** 4)
        root = car.spot(TOP, x, y)[0]
        glass = car.spot(REAR, y, z - 6)[0]
        tip = glass[0] - e
        rows.append([(x, y, root[2] - 1.2), (x, y, root[2] + 0.15), ((x + tip) / 2, y, root[2] * 0.62 + z * 0.38 + 0.9), (tip + 1.0, y, z + 0.5), (tip, y, z - 0.4), (tip + 0.8, y, z - 1.8), (glass[0] + 3, y, z - 6.5), (x, y, z - 6)])
    car.add(loft(rows, look))
    if lamp:
        car.add(box((rows[5][4][0] + 0.2, 0, z - 0.9), (0.9, 28, 0.9), lamp, 0.2))


def caliper(car, wheels, r=15.0, gap=6.0):
    for x, y, z, R, yaw in wheels:
        s = 1 if y > 0 else -1
        a = [(x - (r - 2.5) * math.cos(t), y + s * gap, z + (r - 2.5) * math.sin(t)) for t in np.linspace(-0.55, 0.75, 7)]
        car.add(tube(a, [2.2, 2.9, 3.1, 3.1, 3.1, 2.9, 2.2], "steel", 8))


def offset_line(pts, d):
    p = np.asarray(pts, float)
    return p + sides(p, False) * d


# ================================================================ the vehicles

def barrel(front=0.95, rear=0.95, xf=200, xr=-200, mid0=-90, mid1=90):
    """How a body side narrows towards both ends, seen from above."""
    return curve((xr, rear), (mid0, 1.0), (mid1, 1.0), (xf, front))


def bulge_at(wheels, R, out=1.4, wide=9.0, top=1.0):
    """Pushes the skin out around the wheel openings."""
    def f(v, n):
        v = v.copy()
        for x, y, z, r, yaw in wheels:
            if y < 0:
                continue
            d = np.hypot(v[:, 0] - x, (v[:, 2] - z) * top)
            amount = out * np.exp(-((d - R) / wide) ** 2) * np.clip(np.abs(n[:, 1]) * 1.6 - 0.5, 0, 1) * (v[:, 2] > z - 12)
            v[:, 1] += np.sign(v[:, 1]) * amount
        return v
    return f


def four(xf, xr, y, r):
    """Wheel places: x, y, z, radius, yaw in degrees (the left ones are turned round)."""
    return [(xf, y, r, r, 180), (xf, -y, r, r, 0), (xr, y, r, r, 180), (xr, -y, r, r, 0)]


def arches(car, wheels, R, y_in, lift=1.5, look="trim"):
    """Round openings through the sides, dark inside, with an inner wall."""
    for x, y, z, r, yaw in wheels:
        if y > 0:
            t = np.linspace(0, 2 * math.pi, 73)[:-1]
            car.cut(prism(np.stack((x + R * np.cos(t), z + lift + R * np.sin(t)), 1), look, y_in, 200))


def arc(x, z, R, a0, a1, n=28):
    t = np.radians(np.linspace(a0, a1, n))
    return np.stack((x + R * np.cos(t), z + R * np.sin(t)), 1)


def clip_x(outline, lo, hi):
    """The part of an outline between two uprights."""
    p = [np.asarray(q, float) for q in outline]
    for sign, x in ((1, lo), (-1, hi)):
        out = []
        for a, b in zip(p, p[1:] + p[:1]):
            ia, ib = sign * (a[0] - x) >= 0, sign * (b[0] - x) >= 0
            if ia:
                out.append(a)
            if ia != ib:
                out.append(a + (b - a) * (x - a[0]) / (b[0] - a[0]))
        p = out
    keep = [q for i, q in enumerate(p) if np.linalg.norm(q - p[i - 1]) > 0.02]
    return rounded([tuple(q) for q in keep], 0.0) if len(keep) < 8 else np.array(keep)


def side_glass(car, outline, pillars, trim="chrome", seal=1.5, width=1.3, gap=6.5, proud=0.35, both=True):
    """Side windows: a black band in the shape of all of them, panes between the pillars, and a bright line round it."""
    o = np.asarray(outline)
    car.pocket(grow(o, seal), 0.25, "gloss", SIDE, both=both)
    xs = [o[:, 0].min() - 5] + sorted(pillars) + [o[:, 0].max() + 5]
    for a, b in zip(xs, xs[1:]):
        g = gap / 2
        pane = clip_x(o, a + (g if a != xs[0] else 0), b - (g if b != xs[-1] else 0))
        car.pocket(pane, 0.6, "glass", SIDE, "gloss", both=both)
    if trim:
        car.strip(grow(o, seal + width * 0.3), width, -0.4, proud, trim, SIDE, closed=True, both=both)


def screen(car, outline, v, frame=1.2, depth=0.35, lo=0):
    car.pocket(grow(outline, frame), 0.2, "gloss", v, "gloss", lo, both=False)
    car.pocket(outline, depth, "glass", v, "gloss", lo, both=False)


def swap(p, axis):
    """Path plus its mirror image: axis 0 mirrors u, 1 mirrors v. The last point lies on the middle line."""
    p = np.asarray(p, float)
    q = p[::-1].copy()
    q[:, axis] *= -1
    return np.vstack((p, q[1:] if abs(p[-1, axis]) < 1e-6 else q))


def sedan():
    L, W, H = 484, 185, 145
    wheels = four(147, -138, 79.0, 34.2)
    belt = curve((235, 72), (205, 78.5), (150, 85.5), (90, 90.5), (0, 93.5), (-90, 96.5), (-160, 100), (-215, 103), (-242, 103))
    deck = curve((240, 72), (222, 77.5), (185, 85), (140, 91.5), (96, 97.5), (60, 101), (-140, 107), (-178, 109.5), (-215, 110.5), (-236, 109.5), (-242, 107))
    plan = barrel(0.94, 0.93)
    top = lambda x, y: deck(x) - 6.0 * (abs(y) / 85) ** 2.6
    A = 14                                     # loop point under the windscreen pillar
    levels = [
        Level(17, 70, 205, -205, 40, 40),
        Level(17, 82, 230, -230, 42, 40, plan),
        Level(20, 88, 238, -238, 42, 40, plan, 0.2),
        Level(30, 91.6, 242, -243, 42, 40, plan, 0.3),
        Level(44, 90.6, 243, -245, 42, 40, plan),
        Level(58, 89.8, 242, -243, 42, 40, plan),
        Level(lambda x: belt(x) - 15, 91.6, 239, -241, 42, 40, plan),
        Level(lambda x: belt(x) - 5, 92.6, 236, -241, 42, 40, plan, 0.75),
        Level(lambda x: belt(x) - 1.0, 89.8, 232, -240, 42, 40, plan, 0.25),
        Between((0.10, 0.45, 0.8), top),
        Level(lambda x: top(x, 78), 83.0, 103, -190, 24, 32, None, 0.0),
        Level(lambda x: top(x, 78) + 1.5, 81.5, 98, -186, 24, 32, None, 0.8),
        Level(114, 77.0, 72, -164, 23, 32),
        Level(128, 70.5, 45, -138, 22, 30),
        Level(137.5, 65.0, 27, -118, 21, 28, None, 0.25),
        Level(141.5, 58.0, 13, -103, 20, 26),
    ]
    roof = curve((28, 138), (5, 142.5), (-35, 145), (-80, 143.8), (-122, 138))
    sk = Skin(skin(levels, 9, lambda x, y: roof(x) - 2.2 * (y / 55) ** 2, None, (L, W, H, 17), spokes={(A, 11, 15): 0.35}), 10000, bulge_at(wheels, 41, 1.1))
    car = Car("Sedan", sk, W)
    if "shape" not in OPT:
        sedan_dress(car, wheels)
    arches(car, wheels, 39.5, 57)
    return car, dict(size=(L, W, H), wheels=wheels, wheel=wheel("twin5", 34.2, 23.5, 23.2), cabin=dict(dash=58, seats=[-2, -92], hip=52, roof=137, half=66, belt=97))


def sedan_dress(car, wheels):
    # glass
    dlo = shape([(70, 97.2, 3), (45, 113.5), (21, 128), (-3, 134.6), (-35, 136), (-72, 134.8), (-108, 129), (-132, 117), (-152, 104.6, 5), (-90, 100.6), (0, 97.6)])
    side_glass(car, dlo, [-22, -113])
    screen(car, shape([(-70, 98.2, 4), (-40, 100.0), (0, 101), (40, 100.0), (70, 98.2, 4), (65.5, 112), (56.5, 134.5, 6), (30, 137.3), (0, 138.2), (-30, 137.3), (-56.5, 134.5, 6), (-65.5, 112)]), FRONT)
    screen(car, shape([(-66, 111.5, 5), (-35, 113.4), (0, 114), (35, 113.4), (66, 111.5, 5), (54, 134.5, 7), (28, 136.8), (0, 137.5), (-28, 136.8), (-54, 134.5, 7)]), REAR)
    # shut lines
    car.groove(shape([(-22, 25.5, 5), (-22, 138, 3), (5, 137.4), (30, 131.5), (56, 115), (82, 95, 6), (87.5, 76), (87.5, 50), (84, 25.5, 6)]), SIDE, closed=True)
    car.groove(shape([(-22, 25.5, 5), (-22, 138, 3), (-60, 138), (-108, 131.6), (-134, 119), (-147, 108, 6), (-137, 90), (-113, 74), (-97, 56), (-92, 40), (-89, 25.5, 5)]), SIDE, closed=True)
    hood = flow(swap([(84, 74), (120, 77.5), (165, 77), (200, 70), (220, 55), (229.5, 32), (232, 15), (232.3, 0)], 1), 5)
    car.groove(hood, TOP, lo=60, both=False)
    car.groove(flow([(-172, 66), (-200, 68), (-225, 68.5), (-240, 68)], 4), TOP, lo=100)
    car.groove(flow(swap([(67.5, 111), (67, 104), (64.5, 90), (58, 79), (46, 75.5), (22, 75), (0, 75)], 0), 4), REAR, lo=215, both=False)
    car.groove(flow([(186, 60), (197, 64), (206, 69)], 6), SIDE)
    car.groove(flow([(-179, 60), (-194, 67), (-206, 77), (-212, 86)], 6), SIDE)
    car.groove(rounded([(-160, 93.5), (-174, 94), (-174, 81), (-160, 80.5)], 3), SIDE, closed=True, width=0.4)
    # lower edge
    car.pocket(rounded([(-96, 14), (104, 14), (104, 24), (-96, 24)], 0), 0.7, "trim", SIDE)
    # cowl
    car.pocket(np.vstack((flow([(72, 82), (92, 60), (99, 30), (100.5, 0), (99, -30), (92, -60), (72, -82)], 5), flow([(66, -78), (84, -58), (91, -30), (92.5, 0), (91, 30), (84, 58), (66, 78)], 5))), 1.2, "trim", TOP, lo=80, both=False)
    wiper(car, FRONT, (52, 99.5), (4, 105.5), -1.5)
    wiper(car, FRONT, (-2, 101.5), (-50, 104.5), -1.5)
    # nose
    grille = rounded([(-44, 64.5, 4), (44, 64.5, 4), (37, 43.5, 6), (-37, 43.5, 6)])
    car.pocket(grille, 6, "under", FRONT, "gloss", both=False)
    bars(car, grille, 3.0, 1.15, -3.2, -0.7, "gloss", FRONT, False)
    car.strip(grille, 1.7, -0.8, 0.7, "chrome", FRONT, closed=True, both=False)
    low = rounded([(-56, 36.5, 3), (56, 36.5, 3), (62, 23.5, 3), (-62, 23.5, 3)])
    car.pocket(low, 6, "under", FRONT, "trim", both=False)
    bars(car, low, 3.2, 1.2, -3, -0.8, "trim", FRONT, False)
    duct = rounded([(69, 47, 2), (83, 50, 3), (86, 33, 4), (71, 26, 3)])
    car.pocket(duct, 3.5, "trim", FRONT, "gloss")
    car.strip(flow([(70.5, 45), (71, 36), (72.5, 27.5), (79, 29.5), (84.5, 33)], 6), 1.3, -2.0, -0.2, "chrome", FRONT)
    car.pocket(rounded([(-88, 15), (88, 15), (84, 20.5), (-84, 20.5)], 1), 0.6, "trim", FRONT, lo=100, both=False)
    lamp = shape([(47, 67.8, 1.5), (48.5, 60.8, 2.5), (62, 58.0), (76, 58.6), (85.5, 63.5, 4), (87.2, 73.4, 2.5), (76, 70.9), (60, 68.6)])
    car.pocket(lamp, 4.6, "gloss", FRONT, "gloss", lo=190)
    bars(car, grow(lamp, -0.4), 1.1, 0.35, -4.4, -3.6, "clear", FRONT, turn=8, lo=191)
    car.strip(flow([(49.0, 66.8), (50.3, 61.8), (54, 60.8), (62, 59.5), (75, 60.0), (83.6, 64.6), (85.7, 71.5)], 6), 1.0, -1.6, -0.1, "drl", FRONT, lo=190.6)
    for y, z in ((56.5, 65.0), (66, 65.2), (75.5, 66.3)):
        lens(car, FRONT, y, z, 2.6, 2.6, "satin", tag="head" if y == 66 else None)
    plate(car, car.spot(FRONT, 0, 42)[0][0] + 1.0, 41.5, True, "plate1", 4)
    # tail
    tl = rounded([(34, 98, 2), (34, 90, 2), (56, 86, 10), (84, 81.5, 6), (90, 84, 3), (89.6, 96, 3), (80, 99.4, 10)])
    car.pocket(tl, 0.5, "tail", REAR, "gloss", lo=202)
    car.pocket(rounded([(-34.5, 97, 1), (34.5, 97, 1), (34.5, 91, 1), (-34.5, 91, 1)]), 0.6, "gloss", REAR, "gloss", lo=150, both=False)
    car.strip(np.array([(-80, 95.0), (-60, 95.4), (-30, 95.2), (0, 95.2), (30, 95.2), (60, 95.4), (80, 95.0)]), 1.2, -1.0, 0.15, "tailbar", REAR, lo=150, both=False)
    car.strip(flow([(82, 95.0), (86.5, 93.5), (87.2, 90), (85.5, 86.2), (78, 85.6), (62, 88.0), (44, 91.4)], 6), 1.0, -1.0, 0.15, "tailbar", REAR, lo=203)
    car.pocket(rounded([(46, 93.4), (62, 93.4), (62, 90.3), (50, 92.6)], 0.6), 0.9, "reverse", REAR, "gloss", lo=203)
    p, _ = car.spot(REAR, 72, 91)
    car.lamps["tail"] += [(p[0], p[1], p[2]), (p[0], -p[1], p[2])]
    car.pocket(rounded([(-26, 71, 3), (26, 71, 3), (23, 52, 3), (-23, 52, 3)]), 1.6, "paint", REAR, "paint", lo=150, both=False)
    plate(car, car.spot(REAR, 0, 62)[0][0] + 0.6, 61.5, False, "plate0", 3)
    dif = rounded([(-74, 13, 0), (74, 13, 0), (66, 35, 5), (40, 38, 4), (-40, 38, 4), (-66, 35, 5)])
    car.pocket(dif, 1.2, "trim", REAR, "trim", lo=150, both=False)
    for y in (-24, -8, 8, 24):
        car.strip(np.array([(y, 17), (y, 26), (y, 33)]), 1.0, -1.4, 1.2, "trim", REAR, lo=150, both=False)
    tip = rounded([(45, 23.5), (64, 23.5), (62, 31.5), (46, 31.5)], 2)
    car.pocket(tip, 6, "under", REAR, "steel", lo=203)
    car.strip(tip, 1.0, -1.5, 0.9, "chrome", REAR, lo=150, closed=True)
    car.strip(np.array([(58, 45), (70, 45.5), (80, 46.5)]), 3.0, -0.2, 0.25, "tail", REAR, lo=203)
    # sides
    handle(car, -6, 85.5)
    handle(car, -118, 88.5)
    mirror(car, (62, 99, 103.5), foot=(62, 82, 97.8))
    fin(car, -92)
    caliper(car, wheels)




def suv():
    L, W, H = 488, 196, 176
    wheels = four(153, -140, 83.0, 38.0)
    belt = curve((238, 96), (205, 101), (150, 106), (90, 109.5), (0, 112), (-100, 114.5), (-180, 117), (-242, 118))
    deck = curve((242, 97), (226, 103), (190, 109), (145, 113.5), (106, 117), (60, 119), (-200, 122.5), (-244, 122))
    plan = barrel(0.945, 0.955, 205, -205, -110, 100)
    top = lambda x, y: deck(x) - 5.0 * (abs(y) / 90) ** 2.8
    A = 14
    levels = [
        Level(22, 74, 200, -200, 36, 34),
        Level(22, 87, 230, -230, 36, 32, plan),
        Level(26, 93.5, 239, -239, 36, 32, plan, 0.25),
        Level(38, 96.4, 242, -243, 36, 32, plan, 0.2),
        Level(54, 95.6, 243, -244, 36, 32, plan),
        Level(72, 95.0, 243, -243, 36, 32, plan),
        Level(lambda x: belt(x) - 18, 96.6, 242, -242, 36, 32, plan),
        Level(lambda x: belt(x) - 6, 97.8, 240, -241, 36, 32, plan, 0.8),
        Level(lambda x: belt(x) - 1.0, 95.2, 236, -240, 36, 32, plan, 0.35),
        Between((0.10, 0.45, 0.8), top),
        Level(lambda x: top(x, 84), 88.5, 110, -236, 22, 26, None, 0.0),
        Level(lambda x: top(x, 84) + 1.5, 87.0, 105, -235, 22, 26, None, 0.75),
        Level(140, 82.5, 74, -229, 21, 26),
        Level(158, 77.5, 44, -219, 20, 25),
        Level(168.5, 72.5, 26, -211, 20, 24, None, 0.35),
        Level(173, 64.0, 11, -198, 19, 22),
    ]
    roof = curve((28, 168), (4, 173.5), (-60, 176), (-150, 175), (-212, 168.5))
    sk = Skin(skin(levels, 9, lambda x, y: roof(x) - 2.0 * (y / 60) ** 2, None, (L, W, H, 22), spokes={(A, 11, 15): 0.45}), 9200, bulge_at(wheels, 46, 1.2, 10))
    car = Car("SUV", sk, W)
    if "shape" not in OPT:
        suv_dress(car, wheels)
    arches(car, wheels, 43.5, 58)
    return car, dict(size=(L, W, H), wheels=wheels, wheel=wheel("ten", 38.0, 26.5, 26.2, "steel"), cabin=dict(dash=64, seats=[2, -88, -165], hip=76, roof=168, half=74, belt=114))


def suv_dress(car, wheels):
    dlo = shape([(76, 116.4, 3), (54, 134), (30, 151.5), (6, 162.5), (-30, 167), (-90, 168), (-150, 167), (-196, 163.5, 9), (-216, 128, 9), (-160, 121.6), (-90, 119.6), (0, 117.6)])
    side_glass(car, dlo, [-20, -116], "satin", 1.6, 1.2, 8)
    screen(car, shape([(-75, 118.6, 5), (-40, 120.6), (0, 121.4), (40, 120.6), (75, 118.6, 5), (71, 136), (64.5, 163, 7), (32, 166.8), (0, 167.8), (-32, 166.8), (-64.5, 163, 7), (-71, 136)]), FRONT)
    screen(car, shape([(-74, 125, 7), (0, 126.2), (74, 125, 7), (66, 162, 7), (0, 164.6), (-66, 162, 7)]), REAR, lo=150)
    # doors, bonnet, tailgate, flap
    car.groove(shape([(-20, 33, 6), (-20, 170, 3), (5, 168.5), (34, 156), (60, 137), (84, 114, 6), (90, 92), (90, 62), (86, 33, 6)]), SIDE, closed=True)
    car.groove(shape([(-20, 33, 6), (-20, 170, 3), (-70, 171), (-116, 170.4, 4), (-116, 122), (-116, 100, 12), (-104, 80), (-93, 60), (-90, 33, 6)]), SIDE, closed=True)
    car.groove(flow(swap([(92, 80), (130, 83), (170, 82), (205, 75), (226, 60), (236, 34), (238.3, 16), (238.6, 0)], 1), 5), TOP, lo=80, both=False)
    car.groove(flow(swap([(66, 169), (74.5, 150), (80, 128), (81, 108), (79, 86), (72, 72), (55, 69), (25, 68.5), (0, 68.5)], 0), 4), REAR, lo=190, both=False)
    car.groove(rounded([(-160, 109), (-177, 109.5), (-177, 95), (-160, 94.5)], 3), SIDE, closed=True, width=0.4)
    # black lower edge and arch lips
    car.strip(arc(wheels[0][0], 39.5, 46.2, -14, 194, 40), 6.0, -0.4, 1.0, "trim", SIDE, lo=60)
    car.strip(arc(wheels[2][0], 39.5, 46.2, -14, 194, 40), 6.0, -0.4, 1.0, "trim", SIDE, lo=60)
    car.raised(shape([(-93, 18, 0), (106, 18, 0), (106, 34.5, 0), (-93, 34.5, 0)]), -0.4, 0.8, "trim", SIDE, lo=60)
    car.strip(np.array([(-88, 40), (0, 40), (100, 40)]), 1.2, -0.4, 0.8, "satin", SIDE, lo=60)
    car.pocket(np.vstack((flow([(80, 88), (98, 62), (106, 30), (107.5, 0), (106, -30), (98, -62), (80, -88)], 5), flow([(72, -84), (90, -60), (98, -30), (99.5, 0), (98, 30), (90, 60), (72, 84)], 5))), 1.2, "trim", TOP, lo=90, both=False)
    wiper(car, FRONT, (56, 119.8), (2, 126), -1.5)
    wiper(car, FRONT, (-4, 122.5), (-54, 125.5), -1.5)
    # nose
    grille = shape([(-49, 91.5, 4), (0, 92.2), (49, 91.5, 4), (47, 76), (41, 57, 6), (0, 56.4), (-41, 57, 6), (-47, 76)])
    car.pocket(grille, 7, "under", FRONT, "gloss", lo=150, both=False)
    bars(car, grille, 2.4, 0.7, -4.5, -3.0, "gloss", FRONT, False, 58)
    bars(car, grille, 2.4, 0.7, -4.5, -3.0, "gloss", FRONT, False, -58)
    bars(car, grille, 8.6, 2.0, -2.8, 0.2, "satin", FRONT, False)
    car.strip(grille, 2.2, -1.0, 1.0, "satin", FRONT, lo=150, closed=True, both=False)
    low = shape([(-66, 45, 5), (0, 44), (66, 45, 5), (74, 29, 4), (0, 27.5), (-74, 29, 4)])
    car.pocket(low, 5, "under", FRONT, "trim", lo=150, both=False)
    bars(car, low, 4.2, 1.6, -3.0, -0.8, "trim", FRONT, False)
    car.raised(shape([(-52, 21, 0), (52, 21, 0), (46, 31, 3), (-46, 31, 3)]), -0.4, 0.8, "satin", FRONT, lo=150, both=False)
    slim = shape([(52, 91.4, 1), (53, 86.2, 1.5), (72, 86.4), (87, 87.6, 2), (89.5, 94.8, 2), (72, 93.0)])
    car.pocket(slim, 1.6, "gloss", FRONT, "gloss", lo=188)
    car.strip(flow([(54, 88.6), (70, 88.9), (86.5, 90.6)], 6), 2.0, -1.4, 0.05, "drl", FRONT, lo=189)
    lamp = shape([(56, 82, 3), (57, 66, 4), (80, 66.5, 5), (87, 71, 4), (87.6, 82, 3), (72, 82.6)])
    car.pocket(lamp, 5.5, "gloss", FRONT, "gloss", lo=188)
    car.strip(lamp, 0.9, -2.0, 0.1, "satin", FRONT, lo=188, closed=True)
    for y, z in ((63.5, 77.5), (74.5, 77.7), (63.5, 70.6), (74.5, 70.8)):
        lens(car, FRONT, y, z, 2.7, 3.2, "chrome", tag="head" if z < 71 and y < 70 else None)
    car.pocket(rounded([(80, 61, 1), (90, 60, 1), (90, 47, 1), (82, 47, 2)]), 2, "trim", FRONT, "gloss", lo=150)
    plate(car, car.spot(FRONT, 0, 50)[0][0] + 1.4, 51.0, True, "plate4", 2)
    # tail
    tl = shape([(68, 116.8, 2), (70, 104, 4), (83, 100, 4), (86, 86, 3), (96, 85, 1), (96, 117.6, 1)])
    car.pocket(tl, 0.5, "tail", REAR, "gloss", lo=207)
    car.strip(flow([(71.5, 113.6), (80, 113.8), (91.0, 114.0), (93.0, 111), (92.8, 100), (92.2, 88.5)], 6), 1.5, -1.0, 0.2, "tailbar", REAR, lo=208)
    car.strip(flow([(73, 107), (84, 106), (88, 102.5), (88.6, 88.5)], 6), 0.9, -1.0, 0.2, "tailbar", REAR, lo=208)
    car.pocket(rounded([(73.5, 111.4), (86, 111.4), (86, 109), (73.5, 109)], 0.6), 0.9, "reverse", REAR, "gloss", lo=208)
    car.pocket(rounded([(-68, 116.6), (68, 116.6), (68, 111), (-68, 111)], 1), 0.6, "gloss", REAR, "gloss", lo=150, both=False)
    car.strip(np.array([(-69, 113.7), (-35, 113.9), (0, 113.9), (35, 113.9), (69, 113.7)]), 1.3, -1.0, 0.15, "tailbar", REAR, lo=150, both=False)
    p, _ = car.spot(REAR, 84, 108)
    car.lamps["tail"] += [(p[0], p[1], p[2]), (p[0], -p[1], p[2])]
    car.pocket(shape([(-32, 103, 4), (32, 103, 4), (28, 82, 4), (-28, 82, 4)]), 1.8, "paint", REAR, "paint", lo=150, both=False)
    plate(car, car.spot(REAR, 0, 92)[0][0] + 0.8, 91.5, False, "plate4", 2)
    bump = shape([(-99, 18, 0), (99, 18, 0), (99, 56, 0), (84, 57, 5), (74, 50, 5), (-74, 50, 5), (-84, 57, 5), (-99, 56, 0)])
    car.raised(bump, -0.4, 0.7, "trim", REAR, lo=192, both=False)
    car.raised(shape([(-50, 21, 0), (50, 21, 0), (44, 35, 3), (-44, 35, 3)]), 0.3, 1.5, "satin", REAR, lo=192, both=False)
    car.strip(np.array([(64, 43), (76, 43.4), (87, 44)]), 2.6, 0.4, 1.0, "tail", REAR, lo=192)
    tip = rounded([(56, 27), (71, 27), (70, 33.5), (57, 33.5)], 1.8)
    car.strip(tip, 1.0, 0.2, 2.0, "chrome", REAR, lo=192, closed=True)
    car.raised(grow(tip, -0.5), 0.2, 0.9, "under", REAR, lo=192)
    # roof: rails, spoiler, aerial
    for_rail = [car.spot(TOP, x, 65.5, far=600)[0] for x in np.linspace(-172, 4, 12)]
    car.add(tube([p + np.array((0, 0, 0.0 if i in (0, 11) else 3.4)) for i, p in enumerate(for_rail)], [1.0] + [1.35] * 10 + [1.0], "satin", 10, squash=0.8), both=True)
    spoiler(car, -188, 168.5, 64)
    wiper(car, REAR, (4, 125.6), (44, 128.5), 0.8)
    handle(car, -4, 97.5, 20)
    handle(car, -103, 99.5, 20)
    mirror(car, (68, 105, 124), scale=1.12, foot=(68, 87, 116.8), tall=1.12)
    fin(car, -150)
    caliper(car, wheels, 17, 6.5)


def taxi():
    L, W, H = 474, 186, 170
    wheels = four(150, -139, 79.0, 34.5)
    belt = curve((230, 80), (205, 86), (160, 93.5), (100, 98.5), (0, 101), (-100, 103.5), (-180, 106.5), (-236, 108))
    deck = curve((234, 80), (220, 86.5), (190, 94), (160, 99.5), (134, 104), (60, 108), (-200, 112), (-238, 111.5))
    plan = barrel(0.93, 0.95, 200, -200, -100, 100)
    top = lambda x, y: deck(x) - 5.5 * (abs(y) / 86) ** 2.6
    A = 14
    levels = [
        Level(18, 70, 200, -200, 42, 34),
        Level(18, 82, 224, -224, 46, 34, plan),
        Level(22, 88.5, 234, -233, 46, 34, plan, 0.25),
        Level(33, 91.6, 237, -236, 46, 34, plan, 0.2),
        Level(48, 91.0, 237, -237, 46, 34, plan),
        Level(63, 90.4, 235, -236, 46, 34, plan),
        Level(lambda x: belt(x) - 16, 91.8, 232, -235, 46, 34, plan),
        Level(lambda x: belt(x) - 5, 92.8, 228, -234, 46, 34, plan, 0.7),
        Level(lambda x: belt(x) - 1.0, 90.4, 224, -233, 46, 34, plan, 0.3),
        Between((0.12, 0.5, 0.82), top),
        Level(lambda x: top(x, 80), 85.0, 140, -231, 26, 28, None, 0.0),
        Level(lambda x: top(x, 80) + 1.5, 83.6, 135, -230, 26, 28, None, 0.7),
        Level(130, 79.5, 100, -224, 25, 28),
        Level(149, 74.8, 66, -214, 24, 27),
        Level(161.5, 70.0, 44, -205, 23, 26, None, 0.3),
        Level(166.5, 62.0, 27, -192, 22, 24),
    ]
    roof = curve((46, 162), (20, 167), (-40, 170), (-140, 169), (-206, 162))
    sk = Skin(skin(levels, 9, lambda x, y: roof(x) - 2.0 * (y / 60) ** 2, None, (L, W, H, 18), spokes={(A, 11, 15): 0.4}), 10000, bulge_at(wheels, 42, 1.1))
    car = Car("Taxi", sk, W)
    if "shape" not in OPT:
        taxi_dress(car, wheels)
    arches(car, wheels, 40.0, 57)
    return car, dict(size=(L, W, H), wheels=wheels, wheel=wheel("aero", 34.5, 22.5, 23.0), cabin=dict(dash=92, seats=[22, -92], hip=66, roof=162, half=72, belt=104, partition=-28))


def taxi_dress(car, wheels):
    dlo = shape([(104, 105.2, 3), (78, 124), (52, 142.5), (28, 155), (-10, 161), (-70, 162.5), (-140, 161), (-188, 156.5, 10), (-209, 118, 9), (-150, 110.6), (-80, 108.4), (20, 106.4)])
    side_glass(car, dlo, [64, -26, -124], None, 1.6, 1.2, 7)
    car.strip(flow([(108, 103.4), (20, 104.4), (-80, 106.4), (-150, 108.8), (-208, 114)], 6), 1.0, -0.4, 0.35, "satin", SIDE)
    screen(car, shape([(-71, 107.0, 5), (-40, 109.6), (0, 110.6), (40, 109.6), (71, 107.0, 5), (67.5, 126), (61.5, 156.5, 7), (30, 160.4), (0, 161.4), (-30, 160.4), (-61.5, 156.5, 7), (-67.5, 126)]), FRONT)
    screen(car, shape([(-70, 115, 7), (0, 116.4), (70, 115, 7), (62.5, 156, 7), (0, 158.6), (-62.5, 156, 7)]), REAR, lo=150)
    car.groove(shape([(-26, 28, 5), (-26, 164, 3), (15, 162), (44, 150), (74, 130), (104, 108), (113, 99, 6), (111, 86), (106, 70), (101, 50), (98, 28, 6)]), SIDE, closed=True)
    # The rear door slides: a long door and its rail in the flank.
    car.groove(shape([(-26, 28, 5), (-26, 164, 3), (-80, 165), (-124, 164.4, 4), (-124, 108), (-124, 88, 10), (-108, 72), (-97, 54), (-92, 28, 5)]), SIDE, closed=True)
    car.groove(flow([(-126, 92.5), (-160, 94.5), (-196, 96.5)], 6), SIDE, width=1.6, depth=1.3)
    car.groove(flow(swap([(118, 77), (150, 80), (180, 76), (205, 64), (219, 44), (225.5, 20), (227, 0)], 1), 5), TOP, lo=70, both=False)
    car.groove(flow(swap([(60, 163), (70, 145), (76, 122), (77, 98), (75, 74), (68, 60), (50, 57), (25, 56.5), (0, 56.5)], 0), 4), REAR, lo=190, both=False)
    car.groove(rounded([(-160, 86), (-176, 86.5), (-176, 72.5), (-160, 72)], 3), SIDE, closed=True, width=0.4)
    # black arch lips and sill
    for x in (wheels[0][0], wheels[2][0]):
        car.strip(arc(x, 36, 42.4, -16, 196, 40), 5.2, -0.4, 0.9, "trim", SIDE, lo=55)
    car.raised(shape([(-96, 14, 0), (106, 14, 0), (106, 30, 0), (-96, 30, 0)]), -0.4, 0.8, "trim", SIDE, lo=55)
    car.pocket(np.vstack((flow([(108, 86), (128, 62), (136, 30), (138, 0), (136, -30), (128, -62), (108, -86)], 5), flow([(100, -82), (120, -60), (128, -30), (130, 0), (128, 30), (120, 60), (100, 82)], 5))), 1.2, "trim", TOP, lo=80, both=False)
    wiper(car, FRONT, (54, 108.4), (0, 115), -1.5)
    wiper(car, FRONT, (-4, 111.4), (-52, 115), -1.5)
    # nose: a slim black band joins the lamps, the big opening sits low
    band = shape([(-50, 74.6, 1.5), (0, 75.6), (50, 74.6, 1.5), (47, 67, 2), (0, 66.4), (-47, 67, 2)])
    car.pocket(band, 2.2, "gloss", FRONT, "gloss", lo=150, both=False)
    bars(car, band, 2.7, 0.7, -2.0, -0.2, "satin", FRONT, False)
    lamp = shape([(51, 76.6, 2), (49, 67.0, 3), (62, 61.6), (76, 61.4), (84, 66.5, 4), (86, 80.5, 3), (72, 79.6)])
    car.pocket(lamp, 5.0, "gloss", FRONT, "gloss", lo=172)
    car.strip(flow([(53, 75.3), (51.6, 68), (62.6, 63.3), (75.6, 63.0), (82.0, 67.6), (84.0, 78.6)], 6), 1.2, -1.6, -0.1, "drl", FRONT, lo=173)
    bars(car, grow(lamp, -0.8), 1.3, 0.4, -4.8, -3.8, "clear", FRONT, turn=6, lo=173)
    lens(car, FRONT, 61.5, 70.2, 4.1, 3.4, "chrome", tag="head")
    lens(car, FRONT, 74.0, 70.8, 3.6, 3.0, "chrome")
    low = shape([(-60, 52, 5), (0, 53), (60, 52, 5), (68, 30, 6), (0, 28), (-68, 30, 6)])
    car.pocket(low, 6, "under", FRONT, "trim", lo=150, both=False)
    bars(car, low, 3.4, 1.0, -4.2, -2.6, "trim", FRONT, False, 60)
    bars(car, low, 3.4, 1.0, -4.2, -2.6, "trim", FRONT, False, -60)
    bars(car, low, 8.2, 1.8, -2.6, -0.4, "gloss", FRONT, False)
    car.strip(low, 2.4, -0.6, 0.6, "trim", FRONT, lo=150, closed=True, both=False)
    car.raised(shape([(-92, 14, 0), (92, 14, 0), (92, 27, 0), (72, 26, 5), (0, 24.5), (-72, 26, 5), (-92, 27, 0)]), -0.4, 0.7, "trim", FRONT, lo=168, both=False)
    car.pocket(shape([(74, 50, 2), (86, 51, 3), (87, 36, 3), (77, 34, 3)]), 2, "trim", FRONT, "gloss", lo=150)
    lens(car, FRONT, 80.5, 43, 2.6, 1.2, "satin", "clear")
    plate(car, car.spot(FRONT, 0, 42)[0][0] + 1.2, 42.0, True, "plate2", 2)
    # tail
    tl = shape([(66, 108, 3), (67, 96, 3), (78, 93), (90, 78, 1), (97, 78, 0), (97, 109, 0)])
    car.pocket(tl, 0.5, "tail", REAR, "gloss", lo=200)
    car.strip(flow([(69, 104.8), (80, 105), (87.4, 104.8), (89.2, 101), (89.0, 92), (87.8, 83)], 6), 1.5, -1.0, 0.2, "tailbar", REAR, lo=201)
    car.pocket(rounded([(70, 101.8), (82, 101.8), (82, 98.8), (70, 98.8)], 0.6), 0.9, "reverse", REAR, "gloss", lo=201)
    car.strip(np.array([(71, 96.4), (77, 95.4), (82, 92)]), 1.5, -1.0, 0.15, "amber", REAR, lo=201)
    p, _ = car.spot(REAR, 82, 100)
    car.lamps["tail"] += [(p[0], p[1], p[2]), (p[0], -p[1], p[2])]
    car.pocket(shape([(-30, 92, 4), (30, 92, 4), (26, 71, 4), (-26, 71, 4)]), 1.8, "paint", REAR, "paint", lo=150, both=False)
    car.strip(np.array([(-31, 93.6), (0, 94), (31, 93.6)]), 1.8, -0.5, 0.8, "satin", REAR, lo=150, both=False)
    plate(car, car.spot(REAR, 0, 81)[0][0] + 0.8, 81.0, False, "plate2", 2)
    car.raised(shape([(-97, 14, 0), (97, 14, 0), (97, 46, 0), (80, 46, 5), (70, 41, 5), (-70, 41, 5), (-80, 46, 5), (-97, 46, 0)]), -0.4, 0.8, "trim", REAR, lo=188, both=False)
    car.strip(np.array([(62, 34), (73, 34.4), (84, 35)]), 2.6, 0.4, 1.1, "tail", REAR, lo=190)
    spoiler(car, -182, 162.0, 60)
    wiper(car, REAR, (4, 115.8), (42, 118.8), 0.8)
    handle(car, 0, 89.5, 21, "trim", 2.5, None)
    handle(car, -46, 90.5, 21, "trim", 2.5, None)
    mirror(car, (92, 101, 114), "trim", 1.08, foot=(92, 83, 106.6), tall=1.1)
    fin(car, -165, "trim")
    caliper(car, wheels)
    # the trade: roof light, checks, names
    z = car.spot(TOP, -8, 0, far=600)[0][2]
    base = soft(box((-8, 0, z + 0.6), (22, 82, 3.4), "trim", 0.0), 2, 0.55)
    glow = soft(box((-8, 0, z + 9.0), (17, 74, 14.5), "lit", 0.0), 2, 0.72)
    car.add(base, box((-8, 0, z + 2.6), (17.5, 74, 1.6), "gloss", 0.5))
    for s in (1, -1):
        car.add(box((-8, s * 33.6, z + 9.0), (17.4, 1.2, 14.6), "trim", 0.5))
    car.signs.append((glow, lambda p, look: np.full(p.shape[:-1] + (2,), (12 / 2048, 1 - 212 / 2048)[0]) * np.array((1, 0)) + np.array((0, 1 - 6 / 2048))))
    for s in (1, -1):
        flat_sign(car, facing((-8 + s * 8.45, 0, z + 9.0), (s, 0, 0)), 62, 11.6, "roof", "lit", 0.12)
    for s in (1, -1):
        a, b = (-29, -121) if s == 1 else (-121, -29)
        skin_sign(car, s, 100 if s == 1 else -23, 77.6, -23 if s == 1 else 100, 81.5, "checks")
        skin_sign(car, s, a, 77.6, b, 81.5, "checks", share=0.75)
        a, b = (74, 26) if s == 1 else (26, 74)
        skin_sign(car, s, a, 50, b, 71, "taxi")
        a, b = (14, -14) if s == 1 else (-14, 14)
        skin_sign(car, s, a, 54, b, 65.2, "number")
        a, b = (-44, -84) if s == 1 else (-84, -44)
        skin_sign(car, s, a, 54, b, 66, "rate")
    skin_sign(car, 1, 62, 63.5, 40, 72.3, "number", v=REAR)


def van():
    L, W, H = 598, 205, 268
    wheels = four(203, -170, 86.0, 36.0)
    belt = curve((294, 104), (262, 113), (215, 123), (150, 127.5), (0, 129), (-299, 129))
    deck = curve((297, 105), (286, 112), (266, 121), (244, 130), (232, 135), (100, 136), (-299, 136))
    plan = barrel(0.925, 0.995, 255, -280, -200, 150)
    top = lambda x, y: deck(x) - 5.0 * (abs(y) / 95) ** 3
    A = 14
    levels = [
        Level(25, 80, 262, -270, 40, 20),
        Level(25, 93, 288, -290, 42, 12, plan),
        Level(31, 99.5, 296, -297, 42, 11, plan, 0.25),
        Level(46, 101.4, 299, -299, 42, 11, plan),
        Level(64, 101.6, 299.5, -299, 42, 11, plan),
        Level(84, 101.8, 298, -299, 42, 11, plan),
        Level(lambda x: belt(x) - 14, 102.2, 296, -299, 42, 11, plan),
        Level(lambda x: belt(x) - 4, 102.5, 292, -299, 42, 11, plan, 0.4),
        Level(lambda x: belt(x) + 0.5, 101.3, 286, -299, 42, 11, plan, 0.3),
        Between((0.14, 0.48, 0.8), top),
        Level(lambda x: top(x, 88), 100.2, 240, -298.5, 28, 11, None, 0.0),
        Level(lambda x: top(x, 88) + 1.8, 99.8, 234, -298.5, 28, 11, None, 0.6),
        Level(166, 98.6, 216, -298, 27, 11),
        Level(206, 95.8, 189, -297, 26, 11),
        Level(240, 92.0, 158, -295, 25, 11),
        Level(256, 86.5, 132, -291, 24, 12, None, 0.25),
        Level(262.5, 74.0, 106, -280, 24, 12),
    ]
    roof = curve((134, 257), (104, 263), (0, 267), (-200, 268), (-292, 262))
    sk = Skin(skin(levels, 9, lambda x, y: roof(x) - 2.5 * (y / 75) ** 2, None, (L, W, H, 25), spokes={(A, 11, 15): 0.4}), 8000, bulge_at(wheels, 44, 0.9))
    car = Car("Van", sk, W)
    if "shape" not in OPT:
        van_dress(car, wheels)
    arches(car, wheels, 42.0, 60)
    return car, dict(size=(L, W, H), wheels=wheels, wheel=wheel("steel", 36.0, 23.5, 21.0, "satin"), cabin=dict(dash=182, seats=[112], hip=96, roof=236, half=88, belt=134, partition=76))


def van_dress(car, wheels):
    dlo = shape([(204, 137.5, 4), (186, 160), (166, 182), (148, 196.5, 10), (92, 199, 6), (92, 134.8, 5), (150, 135.6)])
    side_glass(car, dlo, [172], None, 1.6, 1.2, 5)
    screen(car, shape([(-84, 140.5, 6), (-45, 142.5), (0, 143.3), (45, 142.5), (84, 140.5, 6), (82, 180), (74, 230, 9), (35, 233.6), (0, 234.4), (-35, 233.6), (-74, 230, 9), (-82, 180)]), FRONT)
    car.groove(shape([(82, 40, 6), (82, 207, 8), (146, 205), (174, 185), (209, 144, 8), (211, 118), (200, 96, 8), (176, 80), (160, 64), (156, 52), (155, 40, 6)]), SIDE, closed=True)
    # right side: the sliding door and its rail; left side: plain panels with pressed swages
    car.groove(shape([(74, 40, 6), (74, 236, 8), (-58, 236, 8), (-58, 40, 6)]), SIDE, closed=True, both=-1)
    car.groove(np.array([(-60, 131), (-150, 131), (-236, 131)]), SIDE, width=2.2, depth=1.6, both=-1)
    for a, b in ((72, -58), (-68, -176), (-186, -288)):
        for side in (1, -1):
            if side == -1 and a == 72:
                continue
            car.groove(shape([(a, 145, 9), (a, 236, 9), (b, 236, 9), (b, 145, 9)]), SIDE, 1.5, 0.45, closed=True, both=side if side == -1 else False, look="paint")
    for z in (150.5, 230.5):
        car.groove(np.array([(64, z), (8, z), (-50, z)]), SIDE, 1.5, 0.45, both=-1, look="paint")
    car.strip(np.array([(154, 71), (90, 71), (0, 71), (-122, 71)]), 9.0, -0.5, 1.1, "trim", SIDE, round_=0.7)
    car.strip(np.array([(-217, 71), (-250, 71), (-287, 71)]), 9.0, -0.5, 1.1, "trim", SIDE, round_=0.7)
    for x in (wheels[0][0], wheels[2][0]):
        car.strip(arc(x, 37.5, 43.6, -10, 190, 40), 3.6, -0.4, 0.8, "trim", SIDE, lo=60)
    car.raised(shape([(-126, 20, 0), (159, 20, 0), (159, 36, 0), (-126, 36, 0)]), -0.4, 0.7, "trim", SIDE, lo=60)
    car.groove(rounded([(68, 108), (52, 108), (52, 92), (68, 92)], 3), SIDE, closed=True, width=0.4, both=False)
    # bonnet, cowl, wipers
    car.groove(flow(swap([(226, 88), (250, 88), (272, 80), (287, 60), (293, 34), (294.5, 14), (294.6, 0)], 1), 5), TOP, lo=80, both=False)
    car.pocket(np.vstack((flow([(216, 90), (229, 70), (238, 36), (240, 0), (238, -36), (229, -70), (216, -90)], 5), flow([(208, -89), (220, -68), (229, -36), (231.5, 0), (229, 36), (220, 68), (208, 89)], 5))), 1.2, "trim", TOP, lo=100, both=False)
    wiper(car, FRONT, (70, 143.5), (6, 151), -2)
    wiper(car, FRONT, (2, 145.8), (-60, 151), -2)
    # nose: grille over a bare bumper
    grille = shape([(-57, 106, 5), (0, 107.5), (57, 106, 5), (54, 88), (47, 74, 7), (0, 72.6), (-47, 74, 7), (-54, 88)])
    car.pocket(grille, 6, "under", FRONT, "gloss", lo=200, both=False)
    bars(car, grille, 2.6, 0.8, -4.2, -3.0, "trim", FRONT, False, 60)
    bars(car, grille, 2.6, 0.8, -4.2, -3.0, "trim", FRONT, False, -60)
    bars(car, grille, 11, 4.4, -2.8, 0.3, "gloss", FRONT, False)
    car.strip(grille, 2.6, -1.0, 0.9, "trim", FRONT, lo=200, closed=True, both=False)
    lamp = shape([(64, 113, 4), (61, 98), (57, 80, 5), (74, 78), (86, 84, 5), (93, 104), (92.5, 121, 4), (80, 118.4)])
    car.pocket(lamp, 5.5, "gloss", FRONT, "gloss", lo=225)
    bars(car, grow(lamp, -1.0), 1.5, 0.45, -5.2, -4.2, "clear", FRONT, turn=-12, lo=226)
    car.strip(flow([(66.4, 111.4), (63.6, 98), (60.0, 82.4), (73.6, 80.2), (84, 85.6), (89.6, 98)], 6), 1.7, -1.7, -0.1, "drl", FRONT, lo=226)
    lens(car, FRONT, 71.5, 89.5, 4.7, 3.4, "chrome", tag="head")
    lens(car, FRONT, 78, 104.5, 4.3, 3.4, "chrome")
    car.strip(np.array([(86.5, 113), (87.4, 106), (86.8, 100)]), 2.2, -2.4, -0.6, "amber", FRONT, lo=226)
    car.raised(shape([(-103, 18, 0), (103, 18, 0), (103, 68, 0), (88, 70, 6), (60, 67), (0, 66), (-60, 67), (-88, 70, 6), (-103, 68, 0)]), -0.4, 1.3, "trim", FRONT, lo=247, both=False)
    low = shape([(-52, 44, 4), (52, 44, 4), (58, 31, 4), (-58, 31, 4)])
    car.raised(low, 1.0, 1.36, "under", FRONT, lo=247, both=False)
    bars(car, low, 3.4, 1.3, 0.8, 2.2, "trim", FRONT, False)
    lens(car, FRONT, 76, 47, 4.2, -0.4, "satin", "clear")
    plate(car, car.spot(FRONT, 0, 56)[0][0] + 2.4, 56.5, True, "plate3", 2)
    # back: twin doors, tall lamps, step
    tl = shape([(88, 150, 2), (88.5, 92, 2), (103, 92, 0), (103, 150, 0)])
    car.pocket(tl, 0.5, "tail", REAR, "gloss", lo=284)
    car.strip(np.array([(93.6, 147), (93.8, 135), (94, 122)]), 4.0, -0.9, 0.35, "tailbar", REAR, lo=285)
    car.strip(np.array([(94, 118), (94.1, 113), (94.1, 108)]), 4.0, -0.9, 0.35, "amber", REAR, lo=285)
    car.strip(np.array([(94.1, 104), (94.1, 100), (94.1, 95.5)]), 4.0, -0.9, 0.35, "reverse", REAR, lo=285)
    p, _ = car.spot(REAR, 94, 135)
    car.lamps["tail"] += [(p[0], p[1], p[2]), (p[0], -p[1], p[2])]
    car.groove(shape([(-84, 60, 4), (84, 60, 4), (85, 150), (82, 215), (76, 247, 8), (-76, 247, 8), (-82, 215), (-85, 150)]), REAR, lo=250, closed=True, both=False)
    car.groove(np.array([(0, 60), (0, 150), (0, 247)]), REAR, lo=250, both=False)
    pane = shape([(8, 152, 6), (8, 210, 7), (70, 209, 9), (75, 152, 6)])
    car.pocket(grow(pane, 1.8), 0.25, "gloss", REAR, "gloss", lo=250)
    car.pocket(pane, 0.7, "glass", REAR, "gloss", lo=250)
    for z in (84, 156, 226):
        q, n = car.spot(REAR, 84.6, z)
        car.add(box(q + n * 0.8, (2.2, 9, 5.5), "trim", 0.8), both=True)
    q, n = car.spot(REAR, 8, 122)
    car.add(box((q[0] - 1.4, 9, 122), (2.6, 4.2, 24), "trim", 1.0), box((q[0] - 0.6, 9, 122), (1.4, 7, 30), "gloss", 0.5))
    car.pocket(rounded([(-60, 130), (-24, 130), (-24, 111), (-60, 111)], 2), 1.0, "paint", REAR, "paint", lo=250, both=False)
    plate(car, car.spot(REAR, -42, 120)[0][0] + 0.6, 120.5, False, "plate3", 0, y=-42)
    car.raised(shape([(-103, 18, 0), (103, 18, 0), (103, 57, 0), (-103, 57, 0)]), -0.4, 1.4, "trim", REAR, lo=286, both=False)
    car.add(box((-303, 0, 55), (11, 150, 5), "trim", 1.2))
    for y in range(-66, 67, 6):
        car.add(box((-303, y, 57.7), (8, 1.4, 0.7), "trim", 0.2))
    car.strip(np.array([(74, 40), (84, 40), (94, 40)]), 4.5, 1.0, 1.9, "tail", REAR, lo=286)
    car.strip(np.array([(-15, 256.5), (0, 256.6), (15, 256.5)]), 2.6, -0.4, 0.9, "tailbar", REAR, lo=250, both=False)
    handle(car, 100, 112, 21, "trim", 2.8, None)
    mirror(car, (206, 122, 158), "trim", 1.28, foot=(204, 98, 139), tall=1.55)
    fin(car, 60, "trim")
    caliper(car, wheels)
    for s in (1, -1):
        a, b = (60, -286) if s == 1 else (-286, 60)
        skin_sign(car, s, a, 147, b, 233.5, "van")
    skin_sign(car, 1, 80, 64, 30, 104, "vanback", v=REAR)


def pickup():
    L, W, H = 578, 204, 194
    wheels = four(190, -176, 86.0, 41.0)
    belt = curve((282, 111), (245, 116.5), (190, 121.5), (110, 125.5), (0, 128), (-100, 130), (-287, 132))
    deck = curve((286, 113), (272, 119.5), (235, 125.5), (180, 130), (122, 133.5), (60, 135), (-100, 136), (-289, 137))
    plan = barrel(0.955, 0.985, 252, -270, -150, 120)
    top = lambda x, y: deck(x) - 4.5 * (abs(y) / 95) ** 3
    A = 14
    levels = [
        Level(29, 78, 250, -255, 30, 16),
        Level(29, 90, 275, -276, 32, 14, plan),
        Level(34, 97, 284, -285, 32, 14, plan, 0.3),
        Level(48, 100.2, 288, -288, 32, 14, plan, 0.2),
        Level(66, 99.6, 289, -289, 32, 14, plan),
        Level(86, 98.8, 288, -289, 32, 14, plan),
        Level(lambda x: belt(x) - 20, 100.6, 287, -289, 32, 14, plan, 0.2),
        Level(lambda x: belt(x) - 6, 102.0, 285, -289, 32, 14, plan, 0.85),
        Level(lambda x: belt(x) - 0.5, 99.4, 281, -288.5, 32, 14, plan, 0.4),
        Between((0.10, 0.45, 0.8), top),
        Level(lambda x: top(x, 86), 91.5, 126, -108, 22, 10, None, 0.0),
        Level(lambda x: top(x, 86) + 1.5, 90.0, 121, -106, 22, 10, None, 0.8),
        Level(156, 85.5, 92, -101, 21, 10),
        Level(174, 80.5, 63, -95, 20, 10),
        Level(186.5, 75.5, 43, -89, 20, 10, None, 0.4),
        Level(191, 66.0, 27, -78, 19, 10),
    ]
    roof = curve((45, 186.5), (22, 191.5), (-25, 194), (-90, 187))
    sk = Skin(skin(levels, 9, lambda x, y: roof(x) - 2.0 * (y / 62) ** 2, None, (L, W, H, 29), spokes={(A, 11, 15): 0.5}), 10000, bulge_at(wheels, 50, 1.6, 10))
    car = Car("Pickup", sk, W)
    if "shape" not in OPT:
        pickup_dress(car, wheels)
    arches(car, wheels, 47.5, 58, 2.0)
    return car, dict(size=(L, W, H), wheels=wheels, wheel=wheel("blade6", 41.0, 28.0, 25.6, "steel"), cabin=dict(dash=78, seats=[14, -66], hip=92, roof=186, half=78, belt=132))


def pickup_dress(car, wheels):
    dlo = shape([(91, 135.4, 3), (68, 153), (46, 168.5), (22, 179.5), (-10, 183), (-45, 183.4), (-74, 182, 7), (-88, 139.5, 7), (-40, 137.6), (20, 136.4)])
    side_glass(car, dlo, [-14], "satin", 1.6, 1.2, 8)
    screen(car, shape([(-78, 136.6, 5), (-40, 138.6), (0, 139.4), (40, 138.6), (78, 136.6, 5), (74, 154), (66.5, 180.5, 7), (32, 184.4), (0, 185.2), (-32, 184.4), (-66.5, 180.5, 7), (-74, 154)]), FRONT)
    pane = shape([(-72, 143.5, 6), (0, 144.5), (72, 143.5, 6), (64, 180, 7), (0, 182), (-64, 180, 7)])
    screen(car, pane, REAR, lo=50)
    car.groove(np.array([(22, 142), (22, 160), (22, 184)]), REAR, 0.7, 1.0, lo=50, look="gloss")
    car.groove(shape([(-14, 40, 6), (-14, 186, 3), (12, 185.4), (44, 174), (72, 155), (98, 134, 6), (106, 112), (108, 76), (102, 40, 6)]), SIDE, closed=True)
    car.groove(shape([(-14, 40, 6), (-14, 186, 3), (-45, 186.6), (-82, 185, 6), (-97, 136, 8), (-98, 100), (-98, 40, 6)]), SIDE, closed=True)
    car.groove(np.array([(-107.5, 139), (-107.5, 100), (-107.5, 36)]), SIDE, 1.4, 2.4)
    car.groove(flow(swap([(110, 86), (150, 89), (200, 88), (244, 80), (268, 62), (278, 36), (281, 16), (281.3, 0)], 1), 5), TOP, lo=95, both=False)
    car.groove(flow([(128, 52), (180, 51), (230, 47), (262, 42)], 6), TOP, 1.4, 0.5, lo=95, look="paint")
    # the bed: an open box behind the cab
    bed = rounded([(-118, -77), (-277, -77), (-277, 77), (-118, 77)], 5)
    car.cut(prism(bed, "trim", 84, 400, TOP), False)
    car.strip(bed, 6.5, -0.4, 1.0, "trim", TOP, lo=100, closed=True, both=False, round_=0.6)
    for y in np.linspace(-66, 66, 12):
        car.add(box((-197, y, 84.6), (156, 5.0, 1.6), "trim", 0.5))
    car.add(box((-176, 84 - 14, 95), (74, 16, 24), "trim", 5), both=True)
    # lamps, grille, bumpers
    grille = shape([(-60, 108, 7), (0, 109.2), (60, 108, 7), (59, 92), (54, 74, 8), (0, 73.4), (-54, 74, 8), (-59, 92)])
    car.pocket(grille, 8, "under", FRONT, "gloss", lo=200, both=False)
    bars(car, grille, 2.7, 0.9, -5.6, -4.0, "gloss", FRONT, False, 58)
    bars(car, grille, 2.7, 0.9, -5.6, -4.0, "gloss", FRONT, False, -58)
    bars(car, grille, 11.5, 4.6, -3.8, 0.6, "paint", FRONT, False)
    car.strip(grille, 4.2, -1.2, 1.8, "gloss", FRONT, lo=200, closed=True, both=False, round_=0.9)
    lamp = shape([(65, 110, 3), (65, 78, 5), (86, 78, 6), (93, 86), (93.6, 104, 5), (80, 109.4)])
    car.pocket(lamp, 6, "gloss", FRONT, "gloss", lo=228)
    car.strip(flow([(90, 101), (80, 106), (68, 106.8), (67.4, 95), (67.6, 80.8), (80, 80.4), (89, 84.5)], 6), 2.0, -1.8, 0.0, "drl", FRONT, lo=229)
    for z in (99.6, 88.2):
        lens(car, FRONT, 78.5, z, 4.4, 3.8, "satin", tag="head" if z < 90 else None, squash=0.92)
    bump = shape([(-102, 46, 0), (102, 46, 0), (102, 69, 0), (70, 71), (0, 71.4), (-70, 71), (-102, 69, 0)])
    car.raised(bump, -0.5, 3.2, "satin", FRONT, lo=238, both=False)
    low = shape([(-56, 60, 4), (56, 60, 4), (62, 36, 5), (-62, 36, 5)])
    car.raised(low, 2.6, 3.5, "trim", FRONT, lo=230, both=False)
    bars(car, low, 4.6, 1.6, 3.0, 4.4, "gloss", FRONT, False)
    car.raised(shape([(-100, 24, 0), (100, 24, 0), (100, 45, 0), (-100, 45, 0)]), -0.4, 1.4, "trim", FRONT, lo=238, both=False)
    lens(car, FRONT, 78, 57.5, 4.4, -2.0, "satin", "clear")
    for y in (-46, 46):
        car.add(tube([(283, y - 3, 44), (292, y - 3, 43.4), (294, y, 43.2), (292, y + 3, 43.4), (283, y + 3, 44)], 1.3, "steel", 8))
    plate(car, car.spot(FRONT, 0, 58)[0][0] + 4.6, 57.5, True, "plate1", 0)
    # tail
    tl = shape([(84, 129, 3), (85, 92, 3), (106, 92, 0), (106, 129, 0)])
    car.pocket(tl, 0.6, "tail", REAR, "gloss", lo=271)
    car.strip(flow([(98.4, 125.6), (88.0, 125.4), (87.8, 119), (88.0, 97.6), (90, 95.8), (98.4, 95.4)], 6), 1.7, -1.0, 0.35, "tailbar", REAR, lo=272)
    car.strip(np.array([(91.6, 114), (94, 114), (97, 114)]), 5, -0.9, 0.2, "reverse", REAR, lo=272)
    p, _ = car.spot(REAR, 92, 112)
    car.lamps["tail"] += [(p[0], p[1], p[2]), (p[0], -p[1], p[2])]
    car.groove(shape([(-80.5, 134, 1), (80.5, 134, 1), (81.5, 78, 3), (-81.5, 78, 3)]), REAR, 0.9, 1.6, lo=250, closed=True, both=False)
    car.pocket(shape([(-68, 114, 5), (68, 114, 5), (66, 86, 5), (-66, 86, 5)]), 0.8, "paint", REAR, "paint", lo=250, both=False)
    car.pocket(rounded([(-13, 128), (13, 128), (12, 119), (-12, 119)], 2), 1.6, "gloss", REAR, "gloss", lo=250, both=False)
    car.strip(np.array([(-10, 125.4), (0, 125.4), (10, 125.4)]), 3.0, -0.8, 0.5, "trim", REAR, lo=250, both=False, round_=0.8)
    car.raised(shape([(-102, 47, 0), (102, 47, 0), (102, 69, 0), (28, 69, 3), (22, 63, 3), (-22, 63, 3), (-28, 69, 3), (-102, 69, 0)]), -0.5, 5.5, "satin", REAR, lo=266, both=False)
    car.raised(shape([(-90, 66, 0), (-30, 66, 0), (-30, 68.6, 0), (-90, 68.6, 0)]), 5.0, 6.0, "trim", REAR, lo=266, both=False)
    car.raised(shape([(90, 66, 0), (30, 66, 0), (30, 68.6, 0), (90, 68.6, 0)]), 5.0, 6.0, "trim", REAR, lo=266, both=False)
    plate(car, car.spot(REAR, 0, 56)[0][0] - 5.9, 55.5, False, "plate1", 0)
    car.raised(shape([(-101, 24, 0), (101, 24, 0), (101, 46, 0), (-101, 46, 0)]), -0.4, 1.0, "trim", REAR, lo=262, both=False)
    # steps, rails, fittings
    car.add(tube([(-92, 97.5, 36), (-84, 99.5, 34), (20, 99.5, 34), (118, 99.5, 34), (126, 97.5, 36)], [2, 4.2, 4.4, 4.2, 2], "trim", 10, squash=0.62), both=True)
    for x in (-60, 20, 95):
        car.add(box((x, 88, 35), (6, 18, 3), "trim", 0.8), both=True)
    for x in (wheels[0][0], wheels[2][0]):
        car.strip(arc(x, 43, 50.2, -12, 192, 40), 5.4, -0.4, 1.3, "trim", SIDE, lo=60, round_=0.6)
    car.groove(rounded([(-226, 116), (-245, 116), (-245, 99), (-226, 99)], 3), SIDE, closed=True, width=0.45, both=False)
    car.pocket(np.vstack((flow([(94, 92), (113, 66), (122, 32), (123.6, 0), (122, -32), (113, -66), (94, -92)], 5), flow([(86, -88), (105, -64), (114, -32), (115.6, 0), (114, 32), (105, 64), (86, 88)], 5))), 1.2, "trim", TOP, lo=100, both=False)
    wiper(car, FRONT, (58, 138.2), (2, 144.5), -1.5)
    wiper(car, FRONT, (-4, 140.8), (-56, 144.5), -1.5)
    handle(car, 2, 115.5, 21, "paint", 2.6, "satin")
    handle(car, -82, 117.0, 21, "paint", 2.6, "satin")
    mirror(car, (82, 116, 146), "gloss", 1.22, foot=(80, 90, 136), tall=1.3)
    car.strip(np.array([(-14, 190.6), (0, 190.8), (14, 190.6)]), 2.4, -0.4, 0.9, "tailbar", REAR, lo=60, both=False)
    fin(car, -40)
    caliper(car, wheels, 17, 6.5)


def inner_tyres(car, places, r, w, rim):
    """The hidden half of twin rear wheels."""
    for x, y, z in places:
        t = lathe([(rim, -w / 2), (rim + 3, -w / 2 - 0.3), (r - 3, -w / 2), (r - 0.6, -w * 0.42), (r, -w * 0.36), (r, w * 0.36), (r - 0.6, w * 0.42), (r - 3, w / 2), (rim + 3, w / 2 + 0.3), (rim, w / 2)], "rubber", 40, close=True)
        car.add(t.turned(Matrix.Translation((x, y, z)) @ LAY))
        car.add(lathe([(0, 1), (rim + 0.2, 1), (rim + 0.2, -1), (0, -1)], "steel", 24).turned(Matrix.Translation((x, y, z)) @ LAY))


def round_lamp(at, n, r, look, ring="gloss"):
    """Surface mounted round lamp."""
    return lathe([(r * 1.28, 0), (r * 1.28, 1.2), (r * 1.1, 1.9), (r, 1.7), (r * 0.8, 2.3), (r * 0.4, 2.7), (0, 2.8)], [ring, ring, ring, look, look, look], 20).turned(facing(at, n))


def marker(at, n, w, h, look):
    """Small flat marker lamp with a dark foot."""
    m = facing(at, n)
    return box((0, 0, 0.5), (w + 1.2, h + 1.2, 1.0), "trim", 0.3).turned(m) + box((0, 0, 1.3), (w, h, 1.6), look, 0.5).turned(m)


def truck():
    L, W, H = 762, 244, 338
    r = 40.5
    wheels = [(274, 88, r, r, 180), (274, -88, r, r, 0), (-158, 103, r, r, 180), (-158, -103, r, r, 0)]
    levels = [
        Level(48, 74, 356, 224, 18, 8),
        Level(48, 92, 371, 218, 24, 8),
        Level(53, 100.4, 378, 215.5, 25, 7, None, 0.3),
        Level(70, 102.4, 380.5, 215, 25, 7),
        Level(90, 102.6, 380, 215, 25, 7),
        Level(110, 102.6, 378, 215, 25, 7),
        Level(124, 102.8, 376, 215, 25, 7, None, 0.3),
        Level(129, 101.6, 373.5, 215.3, 25, 7, None, 0.3),
        Level(133, 100.4, 369.5, 215.5, 25, 7, None, 0.3),
        Level(150, 99.6, 363.5, 215.6, 25, 7),
        Level(178, 97.4, 352.5, 216, 24, 7),
        Level(205, 94.0, 340, 216.8, 24, 7),
        Level(220, 90.0, 328, 218.6, 23, 7, None, 0.3),
        Level(228, 80.0, 314, 224, 20, 8),
    ]
    roof = lambda x, y: 231.5 - 3.0 * (y / 80) ** 2 - 0.0012 * (x - 265) ** 2
    sk = Skin(skin(levels, 7, roof, None, (166, 206, 232, 48), spokes={(12, 9, 13): 0.4}, shift=298), 9000, bulge_at(wheels[:2], 48, 0.8))
    car = Car("Truck", sk, 206)
    if "shape" not in OPT:
        truck_dress(car, wheels, L, W, H)
    arches(car, wheels[:2], 46.5, 58, 2)
    return car, dict(size=(L, W, H), wheels=wheels, wheel=wheel("bus", r, 24.0, 24.8, "satin"), cabin=dict(dash=342, seats=[262], hip=104, roof=214, half=90, belt=132, partition=222))


def truck_dress(car, wheels, L, W, H):
    # ---- cab
    dlo = shape([(350, 137, 5), (342, 165), (330, 196), (320, 203, 9), (240, 204, 8), (234, 137, 6), (290, 136.4)])
    side_glass(car, dlo, [329], None, 1.8, 1.2, 4)
    screen(car, shape([(-90, 138, 8), (-45, 139.4), (0, 139.8), (45, 139.4), (90, 138, 8), (88, 170), (82, 209, 11), (40, 212), (0, 212.6), (-40, 212), (-82, 209, 11), (-88, 170)]), FRONT, lo=255)
    car.groove(shape([(226, 60, 5), (226, 213, 9), (322, 212, 8), (338, 192), (351, 160), (356, 132, 6), (356, 104, 9), (326, 98, 12), (314, 80, 12), (232, 60, 5)]), SIDE, closed=True)
    handle(car, 246, 121, 20, "trim", 2.7, None)
    car.groove(flow([(-96, 131.8), (-50, 133), (0, 133.4), (50, 133), (96, 131.8)], 5), FRONT, lo=300, both=False)
    # grille panel between the lamps, bumper below
    panel = shape([(-94, 121, 5), (0, 122.4), (94, 121, 5), (95, 100, 6), (60, 98, 6), (0, 97.4), (-60, 98, 6), (-95, 100, 6)])
    car.pocket(panel, 0.8, "gloss", FRONT, "gloss", lo=340, both=False)
    vent = shape([(-66, 117.6, 3), (0, 118.8), (66, 117.6, 3), (60, 102, 4), (0, 101.2), (-60, 102, 4)])
    car.pocket(vent, 6, "under", FRONT, "gloss", lo=340, both=False)
    bars(car, vent, 5.2, 2.0, -3.4, 0.0, "satin", FRONT, False)
    lamp = shape([(62, 93, 4), (62, 76, 5), (86, 75, 6), (96, 80, 4), (97, 95, 4), (80, 94)])
    car.pocket(lamp, 5.5, "gloss", FRONT, "gloss", lo=334)
    car.strip(flow([(94, 91.6), (80, 91.6), (64.6, 90.6), (64.4, 84), (64.6, 78.2), (80, 77.6)], 6), 1.7, -1.7, 0.0, "drl", FRONT, lo=335)
    lens(car, FRONT, 72.5, 84.6, 4.7, 3.4, "chrome", tag="head")
    lens(car, FRONT, 84.0, 84.6, 4.3, 3.2, "chrome")
    car.strip(np.array([(91.4, 88), (92.4, 84), (91.8, 80)]), 3.0, -2.2, -0.4, "amber", FRONT, lo=335)
    car.raised(shape([(-104, 44, 0), (104, 44, 0), (104, 70, 0), (60, 71.5, 4), (0, 72), (-60, 71.5, 4), (-104, 70, 0)]), -0.4, 3.0, "trim", FRONT, lo=338, both=False)
    low = shape([(-54, 66, 4), (54, 66, 4), (54, 52, 4), (-54, 52, 4)])
    car.raised(low, 2.6, 3.1, "under", FRONT, lo=338, both=False)
    bars(car, low, 3.6, 1.4, 2.6, 4.0, "trim", FRONT, False)
    lens(car, FRONT, 78, 58, 4.2, -2.0, "satin", "clear")
    plate(car, car.spot(FRONT, 0, 59)[0][0] + 4.6, 58.5, True, "plate3", 0)
    wiper(car, FRONT, (72, 137.4), (6, 146), -2)
    wiper(car, FRONT, (0, 139.2), (-66, 146), -2)
    for y in (-60, -30, 0, 30, 60):
        a, b = car.spot(TOP, 316, y)
        car.add(marker(a, b + np.array((0.8, 0, 0)), 9, 3, "amber"))
    mirror(car, (352, 124, 172), "gloss", 1.35, foot=(338, 98, 190), tall=1.75)
    car.add(tube([(350, 100, 142), (353, 112, 148), (353, 118, 154)], 1.0, "gloss", 8), both=True)
    car.strip(arc(wheels[0][0], 42.5, 48.6, -4, 184, 36), 4.4, -0.4, 1.6, "trim", SIDE, lo=60, round_=0.6)
    # ---- frame, tank, guards
    for y in (43, -43):
        car.add(box((-86, y, 62), (580, 7, 22), "under", 0.6))
    for x in range(-350, 200, 60):
        car.add(box((x, 0, 76), (6, 228, 8), "under", 0.5))
    car.add(lathe([(0, 46), (22, 46), (25, 44), (25, -44), (22, -46), (0, -46)], "satin", 32).turned(Matrix.Translation((98, 78, 66)) @ Matrix.Rotation(math.radians(90), 4, "Y")))
    for x in (70, 126):
        car.add(lathe([(25.5, 2), (25.6, 2), (25.6, -2), (25.5, -2)], "steel", 32, close=True).turned(Matrix.Translation((x, 78, 66)) @ Matrix.Rotation(math.radians(90), 4, "Y")))
        car.add(box((x, 66, 88), (5, 40, 4), "under", 0.5))
    car.add(box((70, 70, 92.6), (12, 26, 1.6), "steel", 0.4))
    car.add(box((104, -78, 68), (84, 46, 38), "under", 2.5), box((104, -101.4, 68), (78, 1.2, 33), "trim", 0.5))
    # side guards between the wheels, as the city asks of trucks
    for s in (1, -1):
        for z in (52, 74):
            car.add(box((22, s * 112, z), (236, 3.5, 11), "satin", 1.0))
        for x in (-84, 22, 128):
            car.add(box((x, s * 109, 72), (6, 4, 62), "under", 0.6))
    inner_tyres(car, [(-158, 74, 40.5), (-158, -74, 40.5)], 40.5, 24, 24.8)
    car.add(lathe([(0, 60), (9, 60), (9, 14), (17, 8), (17, -8), (9, -14), (9, -60), (0, -60)], "under", 20).turned(Matrix.Translation((-158, 0, 40.5)) @ LAY))
    for s in (1, -1):
        rim = lambda q, a0, a1: [(-158 + q * math.cos(t), 40.5 + q * math.sin(t)) for t in np.linspace(math.radians(a0), math.radians(a1), 15)]
        fender = prism(rim(47, 18, 162) + rim(45.8, 162, 18), "trim", 62, 118)
        car.add(fender if s == 1 else fender.mirrored())
        car.add(box((-214, s * 90, 48), (1.4, 58, 58), "rubber", 0.4))
    # ---- the box
    x0, x1, z0, z1, hw = -378.0, 196.0, 98.0, H, W / 2
    car.add(box(((x0 + x1) / 2, 0, (z0 + z1) / 2), (x1 - x0, W - 3, z1 - z0 - 1.5), "paint2", 1.2, 2))
    for s in (1, -1):
        y = s * (hw - 1.6)
        car.add(box(((x0 + x1) / 2, y, z0 + 5), (x1 - x0, 3.2, 12), "satin", 0.8))
        car.add(box(((x0 + x1) / 2, y, z1 - 4.5), (x1 - x0, 3.4, 10), "satin", 1.6))
        car.add(tube([(x1 - 2.4, y - s * 1.2, z0), (x1 - 2.4, y - s * 1.2, z1 - 2)], 4.0, "satin", 16))
        car.add(box((x0 + 5, y, (z0 + z1) / 2), (10, 3.4, z1 - z0), "satin", 0.8))
        for k in range(1, 12):              # the panel posts with their rivets
            x = x0 + 10 + (x1 - x0 - 16) * k / 12
            car.add(box((x, s * (hw - 1.35), (z0 + z1) / 2), (3.0, 0.7, z1 - z0 - 20), "paint2", 0.25))
        for x in (x1 - 14, (x0 + x1) / 2, x0 + 20):
            car.add(marker((x, s * (hw + 0.1), z0 + 5), (0, s, 0), 9, 4, "amber" if x > x0 + 50 else "tail"))
        for x in (x1 - 12, x0 + 14):
            car.add(marker((x, s * (hw + 0.2), z1 - 4.5), (0, s, 0), 7, 3.6, "amber" if x > 0 else "tail"))
        for k in range(6):                  # conspicuity tape
            car.add(box((x0 + 60 + k * 84, s * (hw + 0.12), z0 + 13.6), (40, 0.24, 4.2), "tail" if k % 2 == 0 else "reverse", 0))
    car.add(tube([(x1 - 2.4, -hw + 2, z1 - 3.6), (x1 - 2.4, hw - 2, z1 - 3.6)], 4.2, "satin", 16))
    # cooling unit over the cab
    unit = soft(box((x1 + 19, 0, 290), (44, 168, 78), "paint2", 0), 3, 0.80)
    car.add(unit)
    car.solid = np.vstack((car.skin.light.v, [(x, y, z) for x in (x0, x1) for y in (-hw, hw) for z in (60, z1)]))
    car.add(box((x1 + 40.4, 0, 297), (1.6, 128, 40), "under", 0.3))
    for k in range(9):
        car.add(box((x1 + 41.4, 0, 280.5 + k * 4.2), (1.8, 128, 1.5), "trim", 0.4, turn=(0, 28, 0)))
    for y in (-42, 42):
        car.add(lathe([(16, 0.4), (16.8, 1.2), (17.6, 0)], "trim", 28, close=True).turned(facing((x1 + 41.4, y, 297), (1, 0, 0))))
    # roll-up door, sill, lamps, step
    car.add(box((x0 - 0.2, 0, (z0 + z1) / 2 + 2), (3, W - 28, z1 - z0 - 30), "trim", 0.4))
    n = 9
    for k in range(n):
        h = (z1 - z0 - 36) / n
        car.add(box((x0 - 1.6, 0, z0 + 14 + h * (k + 0.5)), (3.0, W - 32, h - 0.9), "paint2", 0.9))
    for s in (1, -1):
        car.add(box((x0 - 1.5, s * (hw - 7), (z0 + z1) / 2), (5, 14, z1 - z0), "satin", 0.9))
        car.add(round_lamp((x0 - 4.0, s * (hw - 7), z0 + 26), (-1, 0, 0), 4.6, "tailbar"), round_lamp((x0 - 4.0, s * (hw - 7), z0 + 41), (-1, 0, 0), 4.6, "amber"),
                round_lamp((x0 - 4.0, s * (hw - 7), z0 + 56), (-1, 0, 0), 4.6, "reverse"))
        car.lamps["tail"].append((x0 - 5, s * (hw - 7), z0 + 26))
    car.add(box((x0 - 1.5, 0, z1 - 7), (5, W, 14), "satin", 0.9), box((x0 - 2.5, 0, z0 + 3), (7, W, 13), "satin", 0.9))
    for y in (-14, 0, 14):
        car.add(marker((x0 - 4.0, y, z1 - 7), (-1, 0, 0), 8, 3.4, "tail"))
    car.add(box((x0 - 5, 0, z0 + 20), (5, 26, 8), "steel", 0.8), tube([(x0 - 6, -11, z0 + 27), (x0 - 9, -9, z0 + 29), (x0 - 9, 9, z0 + 29), (x0 - 6, 11, z0 + 27)], 1.0, "steel", 8))
    car.add(box((x0 + 8, 0, 56), (9, 224, 11), "under", 1.0))
    for s in (1, -1):
        car.add(box((x0 + 10, s * 62, 76), (8, 7, 40), "under", 0.6))
        car.add(box((x0 + 3.3, s * 78, 56), (0.5, 40, 5), "tail", 0))
    car.add(box((x0 + 3.3, 0, 56), (0.5, 40, 5), "reverse", 0))
    plate(car, x0 + 2.4, 78, False, "plate3", 0, y=70)
    # lettering
    for s in (1, -1):
        m = facing(((x0 + x1) / 2 - 6, s * (hw - 0.75), 226), (0, s, 0))
        flat_sign(car, m, 500, 125, "truck", "sign", 0.0)
        a, b = (318, 244) if s == 1 else (244, 318)
        skin_sign(car, s, a, 86, b, 108, "usdot")
    flat_sign(car, facing((x1 + 41.6, 0, 266), (1, 0, 0)), 120, 30, "truck", "sign", 0.3)


def bus():
    L, W, H = 1220, 256, 322
    r = 48.5
    wheels = [(338, 109, r, r, 180), (338, -109, r, r, 0), (-268, 109, r, r, 180), (-268, -109, r, r, 0)]
    levels = [
        Level(33, 100, 580, -590, 30, 20),
        Level(33, 119, 598, -604, 36, 18),
        Level(39, 125.6, 606, -608, 38, 17, None, 0.3),
        Level(58, 127.6, 610, -610, 38, 16),
        Level(90, 128.0, 610.5, -610, 38, 16),
        Level(114, 128.0, 609.5, -610, 38, 16),
        Level(126, 127.8, 607.5, -610, 38, 16),
        Level(170, 127.2, 603, -610, 38, 16),
        Level(215, 126.8, 597, -610, 38, 16),
        Level(250, 126.4, 590.5, -609.5, 38, 16),
        Level(272, 125.8, 584, -609, 38, 16, None, 0.2),
        Level(287, 122.5, 574, -606, 36, 16, None, 0.3),
        Level(295, 112.5, 558, -597, 32, 16),
    ]
    sk = Skin(skin(levels, 11, lambda x, y: 299.5 - 4.0 * (y / 112) ** 2, None, (L, W, 299, 33), spokes=None), 8000)
    car = Car("Bus", sk, W)
    if "shape" not in OPT:
        bus_dress(car, wheels, L, W, H)
    for x, y, z, _, _ in wheels:
        if y > 0:
            t = np.linspace(math.radians(-20), math.radians(200), 40)
            o = np.stack((x + 58 * np.cos(t), z + 1 + 56 * np.sin(t)), 1)
            car.cut(prism(np.vstack((o, [(x - 54, 20), (x + 54, 20)])), "trim", 62, 300))
    return car, dict(size=(L, W, H), wheels=wheels, wheel=wheel("bus", r, 29.0, 28.8, "satin"), cabin=dict(dash=560, seats=[440 - 78 * k for k in range(13)], hip=92, roof=250, half=116, belt=112, bus=1))


def bus_dress(car, wheels, L, W, H):
    # ---- windows. Left: driver, then one long band. Right: two doors.
    z0, z1 = 120, 243
    left = shape([(503, z0, 8), (503, z1, 8), (-560, z1, 10), (-560, z0, 10)])
    side_glass(car, left, [360, 220, 80, -60, -200, -340, -450], None, 2.4, 1, 6, both=False)
    driver = shape([(572, 112, 9), (570, 180), (566, z1, 8), (515, z1, 8), (515, 112, 9)])
    side_glass(car, driver, [], None, 2.4, 1, 6, both=False)
    right = shape([(462, z0, 8), (462, z1, 8), (-48, z1, 8), (-48, z0, 8)])
    side_glass(car, right, [330, 205, 80], None, 2.4, 1, 6, both=-1)
    right = shape([(-182, z0, 8), (-182, z1, 8), (-560, z1, 10), (-560, z0, 10)])
    side_glass(car, right, [-330, -450], None, 2.4, 1, 6, both=-1)
    # hopper lines near the top of the panes
    car.groove(np.array([(498, 214), (100, 214), (-556, 214)]), SIDE, 0.9, 0.95, both=False, look="gloss")
    car.groove(np.array([(457, 214), (200, 214), (-43, 214)]), SIDE, 0.9, 0.95, both=-1, look="gloss")
    car.groove(np.array([(-187, 214), (-400, 214), (-556, 214)]), SIDE, 0.9, 0.95, both=-1, look="gloss")
    for a, b in ((573, 477), (-58, -172)):          # doors on the kerb side: two leaves each, glass from sill to head
        car.pocket(shape([(a, 40, 5), (a - (4 if a > 500 else 0), 252, 6), (b, 252, 6), (b, 40, 5)]), 1.6, "gloss", SIDE, "gloss", both=-1)
        c = (a + b) / 2
        for u, w in ((a - 6, c + 3.4), (c - 3.4, b + 6)):
            car.pocket(shape([(u, 50, 6), (u - (3 if u > 560 else 0), 244, 6), (w, 244, 6), (w, 50, 6)]), 2.1, "glass", SIDE, "gloss", both=-1)
        car.groove(np.array([(c, 41), (c, 150), (c, 251)]), SIDE, 1.2, 3.0, both=-1, look="rubber")
        for d in (-9, 9):
            p, n = car.spot(SIDE, c + d, 140)
            car.add(tube([(p[0], -(p[1] - 1.2), 108), (p[0], -(p[1] + 0.6), 112), (p[0], -(p[1] + 0.6), 176), (p[0], -(p[1] - 1.2), 180)], 1.2, "satin", 8))
    # ---- face
    screen(car, shape([(-117, 122, 14), (-60, 118.6), (0, 117.8), (60, 118.6), (117, 122, 14), (116, 180), (114, 282, 14), (0, 284.6), (-114, 282, 14), (-116, 180)]), FRONT, 2.2, 0.5, lo=520)
    car.pocket(shape([(-113, 243, 5), (113, 243, 5), (112, 280, 11), (0, 282.6), (-112, 280, 11)]), 0.75, "gloss", FRONT, "gloss", lo=520, both=False)
    car.groove(np.array([(0, 118), (0, 180), (0, 241)]), FRONT, 1.0, 1.0, lo=520, both=False, look="gloss")
    skin_sign(car, 1, -88, 248, 88, 277.4, "route", "led", -0.12, 4, FRONT)
    lamp = shape([(66, 86, 5), (64, 64, 7), (92, 63, 8), (112, 68, 8), (118, 90, 5), (92, 88)])
    car.pocket(lamp, 6.5, "gloss", FRONT, "gloss", lo=540)
    car.strip(flow([(115, 87.4), (92, 85.6), (68.6, 83.6), (67.4, 74), (68, 67.2), (90, 65.6), (108, 69.6)], 6), 2.0, -1.8, 0.0, "drl", FRONT, lo=541)
    lens(car, FRONT, 78, 75, 6.4, 3.6, "chrome", tag="head")
    lens(car, FRONT, 95, 76.4, 6.0, 3.6, "chrome")
    car.strip(np.array([(106, 82), (109, 78), (110, 73)]), 3.4, -2.2, -0.4, "amber", FRONT, lo=541)
    car.raised(shape([(-130, 28, 0), (130, 28, 0), (130, 54, 0), (100, 56.5, 6), (0, 57.6), (-100, 56.5, 6), (-130, 54, 0)]), -0.5, 4.0, "trim", FRONT, lo=560, both=False)
    car.groove(shape([(-60, 104, 6), (60, 104, 6), (56, 66, 6), (-56, 66, 6)]), FRONT, 0.7, 1.0, lo=540, closed=True, both=False)
    vent = shape([(-48, 82, 3), (48, 82, 3), (46, 69, 3), (-46, 69, 3)])
    car.pocket(vent, 3, "under", FRONT, "gloss", lo=540, both=False)
    bars(car, vent, 3.2, 1.5, -1.8, 0.2, "trim", FRONT, False)
    skin_sign(car, 1, -24, 90, 24, 102, "fleet", v=FRONT, lift=0.2)
    plate(car, car.spot(FRONT, 0, 44)[0][0] + 5.2, 44, True, "plate3", 0)
    for y in (1, -1):
        base, tip = (y * 34, 121), (y * 62, 214)
        wiper(car, FRONT, base, tip, 3 * y, 1.4)
        # mirrors hang from arms at the roof corners
        q, n = car.spot(FRONT, 110, 262)
        a = np.array((q[0] - 4, y * 116, 270))
        arm = [a, a + (16, y * 10, 5), a + (32, y * 18, 0), a + (36, y * 20, -16)]
        car.add(tube(arm, [2.6, 2.4, 2.2, 2.0], "gloss", 10))
        m = Matrix.Translation(a + np.array((36, y * 20, -42))) @ euler(z=-10 * y)
        car.add(soft(box((0, 0, 0), (15, 27, 52), "gloss", 0), 2, 0.62).turned(m))
        glass_view = ((0, 1, 0), (0, 0, 1), (-1, 0, 0))
        car.add(prism(rounded([(-9.5, -4), (9.5, -4), (9.5, 19), (-9.5, 19)], 3), "mirror", 6.2, 7.3, glass_view).turned(m), prism(rounded([(-9.5, -19), (9.5, -19), (9.5, -7), (-9.5, -7)], 3), "mirror", 6.2, 7.3, glass_view).turned(m))
    for y in (-52, -20, 0, 20, 52):
        a, b = car.spot(FRONT, y, 289.5)
        car.add(marker(a, b, 9, 3, "amber"))
    # ---- flanks: the blue skirt sweeps up to the tail
    sweep = np.vstack((flow([(640, 60), (520, 64), (380, 72), (180, 84), (-60, 96), (-300, 108), (-430, 128), (-520, 176), (-566, 240), (-590, 310)], 8), [(-640, 310), (-640, 20), (640, 20)]))
    for w in (False, -1):
        car.pocket(sweep, 0.06, "paint2", SIDE, "paint2", both=w)
    car.pocket(np.array([(-140, 20), (140, 20), (140, 320), (-140, 320)]), 0.06, "paint2", REAR, "paint2", lo=595, both=False)
    line_ = flow([(604, 64.4), (520, 67.6), (380, 75.6), (180, 87.6), (-60, 99.6), (-300, 111.6), (-432, 131.8), (-524, 180), (-570, 243), (-592, 292)], 6)
    run_ = dense_path(line_, 4.0)
    free = np.all([np.hypot(run_[:, 0] - x, run_[:, 1] - 49.5) > 62.5 for x in (wheels[0][0], wheels[2][0])], axis=0)
    cuts = np.flatnonzero(np.diff(free.astype(int))) + 1
    for part, open_ in zip(np.split(run_, cuts), (f[0] for f in np.split(free, cuts))):
        for w in (False, -1):
            if open_ and len(part) > 1:         # the line stops at the wheel arches
                car.strip(part, 2.6, -0.3, 0.25, "satin", SIDE, both=w, step=16)
    for w, xs in ((False, (470, 180, 60, -60, -180, -380, -470, -560)), (-1, (180, 60, -190, -380, -470, -560))):
        for x in xs:
            car.groove(np.array([(x, 35), (x, 70), (x, 108)]), SIDE, 0.6, 1.0, both=w)
        for a, b in (((604, 402), (272, -200), (-334, -606)) if w is False else ((470, 402), (272, -52), (-334, -606))):
            car.groove(np.array([(a, 58), ((a + b) / 2, 58), (b, 58)]), SIDE, 0.6, 1.0, both=w)
    for x, *_ in (wheels[0], wheels[2]):
        t = np.linspace(math.radians(-16), math.radians(196), 40)
        car.strip(np.stack((x + 60 * np.cos(t), 49.5 + 58 * np.sin(t)), 1), 5.0, -0.5, 1.4, "rubber", SIDE, lo=60, round_=0.8)
    for x in (560, 440, 150, -100, -400, -585):
        for w in (False, -1):
            if w == -1 and (x == 560 or x == -100):
                continue
            p, n = car.spot(SIDE, x, 52)
            s = 1 if w is False else -1
            car.add(marker((p[0], p[1] * s, p[2]), (0, s, 0), 10, 4, "amber" if x > -500 else "tail"))
    skin_sign(car, 1, 262, 62, -196, 105, "ad", lift=0.5, step=12)
    car.strip(rounded([(264, 60), (264, 107), (-198, 107), (-198, 60)], 1), 2.2, -0.2, 0.9, "satin", SIDE, closed=True, both=False, step=20)
    skin_sign(car, -1, -32, 62, 268, 90.1, "ad", lift=0.5, step=12)
    car.strip(rounded([(270, 60), (270, 92), (-34, 92), (-34, 60)], 1), 2.2, -0.2, 0.9, "satin", SIDE, closed=True, both=-1, step=20)
    skin_sign(car, 1, 556, 82, 516, 92, "fleet")
    skin_sign(car, -1, 356, 222, 452, 234, "routeside", "led", -0.1, 4)
    # ---- back: engine door with louvres, stacked lamps, line number
    car.pocket(shape([(-92, 238, 6), (92, 238, 6), (92, 118, 6), (-92, 118, 6)]), 0.8, "gloss", REAR, "gloss", lo=590, both=False)
    car.pocket(shape([(-46, 282, 5), (46, 282, 5), (46, 248, 5), (-46, 248, 5)]), 0.8, "gloss", REAR, "gloss", lo=585, both=False)
    skin_sign(car, 1, 31, 250.5, -31, 279.5, "line", "led", -0.12, 4, REAR)
    door = shape([(-94, 110, 5), (94, 110, 5), (94, 58, 5), (-94, 58, 5)])
    car.groove(door, REAR, 0.8, 1.4, lo=590, closed=True, both=False)
    vent = shape([(-80, 104, 4), (80, 104, 4), (80, 66, 4), (-80, 66, 4)])
    car.pocket(vent, 5, "under", REAR, "trim", lo=590, both=False)
    bars(car, vent, 4.2, 2.2, -3.2, 0.3, "trim", REAR, False)
    for z in np.arange(128, 236, 9):
        car.strip(np.array([(-84, z), (0, z), (84, z)]), 3.2, -0.7, 0.5, "trim", REAR, lo=590, both=False, step=30)
    for z, look in ((206, "tail"), (190, "tailbar"), (174, "amber"), (158, "reverse")):
        for s in (1, -1):
            p, n = car.spot(REAR, 108, z)
            car.add(round_lamp((p[0], p[1] * s, p[2]), (n[0], n[1] * s, n[2]), 5.6, look))
            if z == 190:
                car.lamps["tail"].append((p[0], p[1] * s, p[2]))
    for z in (96, 82):
        p, n = car.spot(REAR, 108, z)
        for s in (1, -1):
            car.add(round_lamp((p[0], p[1] * s, p[2]), (n[0], n[1] * s, n[2]), 5.0, "tailbar" if z > 90 else "amber"))
    car.raised(shape([(-130, 28, 0), (130, 28, 0), (130, 52, 0), (-130, 52, 0)]), -0.5, 5.0, "trim", REAR, lo=594, both=False)
    for y in (-60, -20, 20, 60):
        a, b = car.spot(REAR, y, 287)
        car.add(marker(a, b, 9, 3, "tail"))
    # ---- roof: long battery fairing, cooling unit
    shell = []
    for x, k in ((262, 0.0), (250, 0.72), (225, 0.97), (190, 1.0), (-120, 1.0), (-430, 1.0), (-500, 0.96), (-535, 0.70), (-550, 0.0)):
        w, h = 96 + 6 * k, 296 + 26 * k
        shell.append([(x, y, z) for y, z in ((-w, 288), (-w, 296 + (h - 300) * 0.55), (-w + 5, h - 2.2), (-w + 14, h - 0.2), (-w * 0.4, h), (w * 0.4, h), (w - 14, h - 0.2), (w - 5, h - 2.2), (w, 296 + (h - 300) * 0.55), (w, 288))])
    car.add(loft(shell, "paint"))
    for k in range(14):
        for s in (1, -1):
            car.add(box((160 - k * 46, s * 101.2, 307), (34, 2.4, 9), "trim", 0.8))
    for x in (-200, -330):
        car.add(lathe([(0, 1.5), (8, 1.5), (9, 2.6), (32, 2.6), (34, 1.4), (34, -1)], ["steel", "steel", "under", "gloss", "gloss"], 32).moved(x, 0, 322))
    car.solid = np.vstack((car.skin.light.v, [(x, y, 321) for x in (240, -540) for y in (-90, 90)]))
    inner_tyres(car, [(-268, 76, 48.5), (-268, -76, 48.5)], 48.5, 28, 28.8)
    caliper(car, wheels, 17, 4)


BUILD = {"Taxi": taxi, "Sedan": sedan, "SUV": suv, "Pickup": pickup, "Van": van, "Truck": truck, "Bus": bus}


# ================================================================ run

def run():
    os.makedirs(OUT, exist_ok=True)
    book = os.path.join(OUT, "cars.json")
    facts = json.load(open(book)) if os.path.exists(book) else {}
    for name in ONLY or list(BUILD):
        t = time.time()
        scene()
        CURRENT["paint"], CURRENT["paint2"] = PAINT[name], SECOND.get(name, (0.018, 0.018, 0.019))
        car, spec = BUILD[name]()
        t1 = time.time()
        body = finish(car)
        print("HV shaping %.1f s, finishing %.1f s; triangles: body %d, on the skin %d, parts %d" % (t1 - t, time.time() - t1, *(sum(len(f) - 2 for q in k for f in q.f) for k in ([car.body], car.shells, car.parts))))
        whl = finish_plain(spec["wheel"].turned(LAY))
        draft = "draft" in OPT
        shade = None if draft else shade_of(body, rough_wheels(spec))
        pic_b, pic_w = to_mesh("b", body, shade, False), to_mesh("w", whl, None, False)
        lo, hi = body.v.min(0), body.v.max(0)
        print("HV %s: body %d triangles, wheel %d, box %s to %s, %.1f s" % (name, len(pic_b.polygons), len(pic_w.polygons), np.round(lo, 1), np.round(hi, 1), time.time() - t))
        if not draft:
            export("SM_Car_" + name, to_mesh("SM_Car_" + name, body, shade), car.solid)
            export("SM_Car_Wheel_" + name, to_mesh("SM_Car_Wheel_" + name, whl, shade_of(whl, None, 16, 14.0, False)))
            L, W, H = spec["size"]
            place = lambda p: [round(float(a), 1) for a in (p[0], -p[1], p[2])]
            facts[name] = dict(length=L, width=W, height=H, wheels=[[round(x, 1), round(-y, 1), z, r] for x, y, z, r, _ in spec["wheels"]], wheel_yaw=[(180 if y > 0 else 0) for _, y, *_ in spec["wheels"]],
                               headlights=[place(p) for p in car.lamps["head"]], taillights=[place(p) for p in car.lamps["tail"]], cabin=spec["cabin"])
            json.dump(facts, open(book, "w"), indent=1)
        if OPT.get("view") != "none":
            pictures(name, spec, pic_b, pic_w)


def rough_wheels(spec):
    """Plain cylinders in place of the wheels, for the baked shade."""
    return stack_up([lathe([(0, 11), (r, 11), (r, -11), (0, -11)], "rubber", 20).turned(Matrix.Translation((x, y, z)) @ LAY) for x, y, z, r, _ in spec["wheels"]])


run()
