"""Builds what the driver sees: one interior per car of blender_build_cars.py and two steering wheels. Original designs, no makes, no badges.

  .\\Scripts\\test\\blender.ps1 blender_build_cabs.py -- Sedan Bus            (nothing named = all seven and both wheels)
  options: view=drive,left,right,down,back,wheel   res=1600   samples=48   draft (no export, no baked shade)   fresh (cut the outer car again)

The outer car's own builder is loaded, so an interior always fits its car: roof lining and pillars are the skin moved inwards, the openings
are cut with the outlines of its windows, and bonnet, wipers and door mirrors are the real ones, as far as a driver can see them. What
blender_build_cars.py makes of a car is kept in Saved/Cabs/<Name>.pkl; "fresh" makes it again.
Centimetres, nose along +X, origin where the car has it, driver at +Y (Unreal: -Y).

Writes SourceArt/City/Cars/Cab/SM_CarCab_<Name>.fbx, SM_CarCab_Wheel_Car.fbx, SM_CarCab_Wheel_Big.fbx and cab.json (eye, wheel, view).
A steering wheel's origin lies on its axis in the plane of the rim, +X points down the column, +Z to twelve o'clock: turn it by rolling.
Vertex colour: R = finish / 32 (see FINISH), G = tone, B = how much daylight reaches the point, A = shade in corners.
UV0 metres on the surface; on the display u runs from the driver's middle to the passenger, v up from its middle, in metres.
"""
import json
import math
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_cars = os.path.join(HERE, "blender_build_cars.py")
if not os.path.exists(_cars):       # a work copy without it: the one beside the linked SourceArt
    _cars = os.path.join(os.path.dirname(os.path.realpath(os.path.join(ROOT, "SourceArt"))), "Scripts", "blender_build_cars.py")
exec(compile(open(_cars, encoding="utf-8").read().rsplit("\nrun()", 1)[0], _cars, "exec"))      # its tools and its BUILD table

OUT = os.path.join(ROOT, "SourceArt", "City", "Cars", "Cab")
PICS = os.path.join(ROOT, "Saved", "Cabs")
OPT = dict(a.split("=", 1) if "=" in a else (a, "1") for a in ARGS if "=" in a or a in ("draft", "fresh", "glass"))
ONLY = [a for a in ARGS if "=" not in a and a not in ("draft", "fresh", "glass")]
CAR_LOOK, CAR_NAMES = LOOK, NAMES

# Finish number inside M_Cab. "paint", "paint2" and "screen" have materials of their own.
FINISH = ["soft", "hard", "hide", "hide2", "perf", "knit", "carpet", "stitch", "gloss", "satin", "chrome", "decor", "rubber", "glow", "mirror", "icon", "belt", "mesh", "dark", "view"]
SLOTS = ["M_Cab", "M_CarPaint", "M_CabDisplay"]
LOOK = {n: (0, i / 32.0, 0.0) for i, n in enumerate(FINISH)}
LOOK.update(paint=(1, 0, 0), paint2=(1, 1, 0), screen=(2, 0, 0), trim=LOOK["hard"], lens=(0, 13 / 32.0, 1.0))       # trim: what the borrowed tools call plastic
NAMES = list(LOOK)
ID = {n: i for i, n in enumerate(NAMES)}
FROM_CAR = {"trim": "hard", "under": "dark", "cloth": "dark", "steel": "satin", "beam": "chrome", "drl": "chrome", "clear": "chrome", "tail": "dark", "tailbar": "dark", "amber": "dark", "reverse": "dark",
            "sign": "dark", "lit": "dark", "led": "dark", "glass": "dark"}

# Where things are. eye, wheel: the driver's; tilt: how far the column leans from level; face, top: middle of the display's front edge;
# tall: the display's height; wrap: how far the ends of the dashboard come back; seat: x of the front seats; hip: top of the cushion;
# wall: x of the partition behind them; lean: how far their backs recline (the headrest must stay in front of the wall).
CAB = {
    "Sedan": dict(eye=(-11, 37, 115.0), wheel=(45.5, 37, 76.5), tilt=23, face=74, top=97.6, tall=10.6, wrap=13, seat=-2, hip=52, floor=27, doors=((-20, 88), (-108, -24)), rows=[-90], pillar=9.5, shelf=True),
    "Taxi": dict(eye=(12, 37, 128.5), wheel=(69, 37, 91.5), tilt=25, face=98, top=112.2, tall=10.6, wrap=14, seat=22, hip=66, floor=30, doors=((-24, 113), (-122, -28)), rows=[-92], pillar=9.5, wall=-32, open=True, lean=16),
    "SUV": dict(eye=(-7, 39, 138.5), wheel=(50, 39, 101.5), tilt=24, face=79, top=122.2, tall=11.0, wrap=13, seat=2, hip=76, floor=40, doors=((-18, 92), (-114, -22)), rows=[-88], pillar=10),
    "Pickup": dict(eye=(5, 41, 154.5), wheel=(62, 41, 117.5), tilt=25, face=92, top=138.4, tall=11.0, wrap=13, seat=14, hip=92, floor=52, doors=((-12, 107), (-94, -16)), rows=[-66], pillar=10),
    "Van": dict(eye=(107, 45, 162.5), wheel=(162, 45, 124.5), tilt=30, face=191, top=144.5, tall=11.0, wrap=12, seat=112, hip=97, floor=52, doors=((84, 210),), rows=[], pillar=10, wall=68, lean=12, deeper=-4.0, show=0),
    "Truck": dict(eye=(258, 45, 171), wheel=(301, 45, 120.5), tilt=48, face=337, top=137.5, tall=11.5, wrap=15, seat=261, hip=100, floor=62, doors=((230, 352),), rows=[], pillar=8, wall=224, lean=7, deeper=-1.5, show=0, big=True),
    "Bus": dict(eye=(505, 72, 180), wheel=(551, 72, 127.5), tilt=60, face=577, top=146.8, tall=12.0, wrap=11, seat=511, hip=109, floor=38, doors=(), rows=[], pillar=7, wall=-603, deeper=0, show=0, big=True, low=36,
                open=True, middle=72, reach=46),
}


# ---------------------------------------------------------------- the outer car, seen from inside

def outer(name):
    """Skin, window outlines and the finished outside of a car, from the store or made now."""
    book = os.path.join(PICS, name + ".pkl")
    if os.path.exists(book) and "fresh" not in OPT:
        return pickle.load(open(book, "rb"))
    global LOOK, NAMES, ID, side_glass, screen
    mine = LOOK, NAMES, ID
    LOOK, NAMES, ID = CAR_LOOK, CAR_NAMES, {n: i for i, n in enumerate(CAR_NAMES)}
    windows, side_, screen_, pocket_ = [], side_glass, screen, Car.pocket

    def side_glass(car, outline, pillars, *a, **k):
        windows.append(("side", np.asarray(outline), list(pillars), k.get("both", True)))
        return side_(car, outline, pillars, *a, **k)

    def screen(car, outline, v, *a, **k):
        windows.append(("front" if v is FRONT else "rear", np.asarray(outline), [], False))
        return screen_(car, outline, v, *a, **k)
    CURRENT["paint"], CURRENT["paint2"] = PAINT[name], SECOND.get(name, (0.018, 0.018, 0.019))
    car, spec = BUILD[name]()
    fin = finish(car)
    side_glass, screen = side_, screen_
    got = dict(skin=(car.skin.s.v, car.skin.s.f), W=car.W, windows=windows, wheels=spec["wheels"], cabin=spec["cabin"], size=spec["size"],
               fin=(fin.v, fin.t, fin.n, np.array([CAR_NAMES[i] for i in range(len(CAR_NAMES))])[fin.m]))
    LOOK, NAMES, ID = mine
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    for m in list(bpy.data.materials):      # the stand-ins of the other table
        bpy.data.materials.remove(m)
    os.makedirs(PICS, exist_ok=True)
    pickle.dump(got, open(book, "wb"))
    return got


def finer(v, t, n, look, whole, sk, size=3.0, rounds=5):
    """Splits long edges of the triangles marked whole; points added between two points of the skin come to lie on the skin."""
    v = [np.array(p) for p in v]
    near = {}

    def on(i):
        if i not in near:
            p, m = sk.near(v[i])
            near[i] = m if np.linalg.norm(p - v[i]) < 0.08 else None
        return near[i]
    tris = [(tuple(int(i) for i in q), tuple(m), k, bool(w)) for q, m, k, w in zip(t, n, look, whole)]
    for _ in range(rounds):
        middle, out, split = {}, [], 0

        def half(a, b):
            key = (a, b) if a < b else (b, a)
            if key not in middle:
                p = (v[a] + v[b]) / 2
                if on(a) is not None and on(b) is not None:
                    q, m = sk.near(p)
                    if np.linalg.norm(q - p) < 1.5:
                        p = q
                        near[len(v)] = m
                middle[key] = len(v)
                v.append(p)
            return middle[key]
        for q, m, k, w in tris:
            cut = [w and np.linalg.norm(v[q[i]] - v[q[(i + 1) % 3]]) > size for i in range(3)]
            c = sum(cut)
            if not c:
                out.append((q, m, k, w))
                continue
            split += 1
            i = {1: lambda: cut.index(True), 2: lambda: (cut.index(False) + 1) % 3, 3: lambda: 0}[c]()
            q, m = q[i:] + q[:i], m[i:] + m[:i]             # the first edge is split now; with two, the second as well

            def pair(j):
                h = half(q[j], q[(j + 1) % 3])
                u = m[j] + m[(j + 1) % 3]
                u = u / max(np.linalg.norm(u), 1e-9)
                if near.get(h) is not None and near[h] @ u > 0.9:
                    u = near[h]
                return h, u
            (A, B, C), (na, nb, nc) = q, m
            ab, nab = pair(0)
            if c == 1:
                out += [((A, ab, C), (na, nab, nc), k, w), ((ab, B, C), (nab, nb, nc), k, w)]
                continue
            bc, nbc = pair(1)
            if c == 2:
                out += [((ab, B, bc), (nab, nb, nbc), k, w), ((A, ab, bc), (na, nab, nbc), k, w), ((A, bc, C), (na, nbc, nc), k, w)]
                continue
            ca, nca = pair(2)
            out += [((A, ab, ca), (na, nab, nca), k, w), ((ab, B, bc), (nab, nb, nbc), k, w), ((ca, bc, C), (nca, nbc, nc), k, w), ((ab, bc, ca), (nab, nbc, nca), k, w)]
        tris = out
        if not split:
            break
    return np.array(v), np.array([q[0] for q in tris]), np.array([q[1] for q in tris]), np.array([q[2] for q in tris])


def through_windows(got, sk, inside, eyes, x_front, lift):
    """The triangles of the outside that show through the windows: everything ahead of the windscreen's foot, and the door mirrors."""
    v, t, n, look = got["fin"]
    v = np.array(v, float)
    for x, z, w, _, _ in got.get("feet", ()):       # the arms of the mirrors go on into the door: here they end at the glass
        end = (np.abs(v[:, 0] - x) < 9) & (np.abs(v[:, 2] - z) < 6) & (np.abs(v[:, 1]) < w - 0.4) & (np.abs(v[:, 1]) > w - 16)
        v[end, 1] = np.sign(v[end, 1]) * (w - 0.4)
    # The body is one piece; wipers and mirrors are small ones and come whole or not at all.
    up = np.arange(len(v))

    def root(a):
        while up[a] != a:
            up[a] = up[up[a]]
            a = up[a]
        return a
    for a, b, c in t:
        a, b = root(a), root(b)
        up[b] = a
        up[root(c)] = a
    piece = np.array([root(a) for a in t[:, 0]])
    count = np.maximum(np.bincount(piece, minlength=len(v)), 1)
    mid = v[t].mean(1)
    out = (mid[:, 0] > x_front(mid[:, 1])) | (np.abs(mid[:, 1]) > got["W"] / 2 + 0.6)
    small = count < 5000
    mean = lambda q: np.bincount(piece, q, minlength=len(v)) / count
    ahead = (mean((mid[:, 0] > x_front(mid[:, 1])) * 1.0) > 0.02) & (mean(np.abs(mid[:, 1])) < got["W"] / 2 - 10)       # wipers lie half on the glass
    whole_out = ahead | (mean(out * 1.0) > 0.5) | ((mean(np.abs(mid[:, 1])) > got["W"] / 2 - 10) & (mean(mid[:, 2]) > got["cabin"]["belt"] - 2))
    out = np.where(small[piece], whole_out[piece], out & (not got.get("bare"))) & (look != "glass")
    v, t, n, look = finer(v, t[out], n[out], look[out], ~small[piece[out]], sk)
    # Lifted, with the slope this adds.
    e = 0.5
    gx, gy = (lift(v + (e, 0, 0)) - lift(v - (e, 0, 0))) / (2 * e), (lift(v + (0, e, 0)) - lift(v - (0, e, 0))) / (2 * e)
    n = n.copy()
    n[..., 0] -= n[..., 2] * gx[t]
    n[..., 1] -= n[..., 2] * gy[t]
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    v = v + np.column_stack((np.zeros(len(v)), np.zeros(len(v)), lift(v)))
    mid = v[t].mean(1)
    flat = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    faces = np.zeros(len(t), bool)
    base = len(inside.v)
    tree = BVHTree.FromPolygons([tuple(p) for p in np.vstack((inside.v, v))], [tuple(q) for q in inside.t] + [tuple(q + base) for q in t])
    seen = np.zeros(len(v), bool)
    pts = np.unique(t)
    for e in eyes:
        faces |= np.sum(flat * (np.asarray(e) - mid), axis=1) > 0
        o = Vector(e)
        for p in pts:
            if not seen[p]:
                d = Vector(v[p]) - o
                seen[p] = tree.ray_cast(o, d.normalized(), d.length - 0.4)[0] is None
    keep = seen[t].any(1)
    for _ in range(4):                      # and their neighbours, for heads that move
        on = np.zeros(len(v), bool)
        on[t[keep]] = True
        keep |= on[t].any(1)
    f = Final()
    keep &= faces
    f.v, f.t, f.n = v, t[keep], n[keep]
    f.uv = np.full((int(keep.sum()), 3, 2), np.nan)
    f.m = np.array([ID[FROM_CAR.get(q, q)] for q in look[keep]])
    f.count = len(v)
    return f


# ---------------------------------------------------------------- more shapes

class Loft:
    """Rings of points along a path: the shape, and the lines that run along it for seams."""

    def __init__(self, rings):
        self.r = np.asarray(rings, float)

    def shape(self, look, caps=True, end=None):
        m, n, _ = self.r.shape
        looks = [look] * n if isinstance(look, str) else list(look)
        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)]
        k = [looks[j] for _ in range(m - 1) for j in range(n)]
        if caps:
            f += [tuple(range(n - 1, -1, -1)), tuple(range((m - 1) * n, m * n))]
            k += [end or looks[0]] * 2
        return Shape(self.r.reshape(-1, 3), f, k).outward()

    def line(self, j, lift=0.0, a=0, b=None):
        """Points and outward normals along profile point j."""
        r = self.r[a:b]
        P, n = r[:, j], r.shape[1]
        T, S = np.gradient(P, axis=0), r[:, (j + 1) % n] - r[:, j - 1]
        N = np.cross(T, S)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        out = np.sign(np.sum(N * (P - r.mean(1)), axis=1).mean())
        return P + N * out * lift, N * out


def unit(a):
    a = np.asarray(a, float)
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def along(P, s, *more):
    """Values at distances s along a line of points, and the direction there."""
    d = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))))
    pick = lambda Q: np.stack([np.interp(s, d, Q[:, i]) for i in range(Q.shape[1])], 1)
    T = unit(pick(np.gradient(P, d + np.arange(len(d)) * 1e-9, axis=0)))
    return (pick(P), T) + tuple(unit(pick(q)) for q in more)


def length(P):
    return float(np.linalg.norm(np.diff(np.asarray(P), axis=0), axis=1).sum())


def stitches(P, N, pitch=0.62, share=0.70, r=0.055, look="stitch"):
    """A row of stitches lying on a surface along a line."""
    P, N = np.asarray(P, float), np.asarray(N, float)
    k = int(length(P) / pitch)
    if k < 1:
        return Shape(np.zeros((0, 3)), [])
    C, T, N = along(P, (np.arange(k) + 0.5) * pitch, N)
    B = unit(np.cross(N, T))
    N = np.cross(T, B)
    h, side = pitch * share / 2, 5
    v = np.empty((k, 4, side, 3))
    for i, (a, w, up) in enumerate(((-1, 0.45, -0.6), (-0.62, 1, 0.35), (0.62, 1, 0.35), (1, 0.45, -0.6))):
        for j in range(side):
            q = 2 * math.pi * j / side
            v[:, i, j] = C + T * a * h + (B * math.cos(q) + N * (math.sin(q) + up)) * r * w
    f = []
    for s in range(k):
        o = s * 4 * side
        f += [(o + i * side + j, o + i * side + (j + 1) % side, o + (i + 1) * side + (j + 1) % side, o + (i + 1) * side + j) for i in range(3) for j in range(side)]
    s = Shape(v.reshape(-1, 3), f, look)
    p = s.v[list(f[7])]
    if np.cross(p[1] - p[0], p[2] - p[0]) @ (p.mean(0) - C[0]) < 0:
        s = s.flipped()
    return s


def steady(pts, r=0.5, n=5):
    """A rounded outline whose number of points does not depend on its size, for lofts."""
    global dense
    kept, dense = dense, lambda p, closed, step=6.0: p
    try:
        return rounded(pts, r, n)
    finally:
        dense = kept


def bead(P, r, look, n=8, closed=False, squash=1.0):
    return tube([tuple(p) for p in P], r, look, n, closed, squash)


def oval(w, h, power=0.5, n=40):
    """Rounded rectangle (superellipse) outline, half sizes w and h."""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack((w * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** power, h * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** power), 1)


def pillow(m, w, h, d, look, power=0.45, dome=0.25, n=40, back=None):
    """A cushion-like plate in the frame m: local x, y across, local z out of it. d thick, its front domed."""
    o = oval(w, h, power, n)
    rows = [(1.0, -d), (1.0, -d * 0.35), (0.985, -d * 0.12), (0.95, 0.0), (0.86, d * dome * 0.45), (0.62, d * dome * 0.85), (0.3, d * dome), (0.02, d * dome * 1.02)]
    k = min(w, h)
    rings = [np.column_stack((np.sign(o[:, 0]) * np.maximum(np.abs(o[:, 0]) - (1 - s) * k, 0.02 * k * s), np.sign(o[:, 1]) * np.maximum(np.abs(o[:, 1]) - (1 - s) * k, 0.02 * k * s), np.full(n, z))) for s, z in rows]
    return Loft(rings).shape(look, True).turned(m)


def plate_on(outline, m, thick, look, edge=None, chamfer=0.08):
    """A flat plate with a small chamfer: outline in the frame's x, y; its back at z = 0, its front at z = thick."""
    p = lean(np.asarray(outline, float), True, 0.004)
    q = grow(p, -chamfer)
    ring = lambda a, z: np.column_stack((a, np.full(len(a), z)))
    s = Loft([ring(p, 0.0), ring(p, thick - chamfer), ring(q, thick)]).shape(edge or look, True, edge or look)
    s.m[-1] = look
    return s.turned(m)


def frame_at(at, out, up=(0, 0, 1)):
    return facing(at, out, up)


def rect(w, h, r, n=5):
    return rounded([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, n)


def icon(kind, s=0.5):
    """Outlines of the little marks on switches."""
    if kind in ("left", "right"):
        k = -1 if kind == "left" else 1
        return [[(-0.45 * k * s, -0.6 * s), (0.6 * k * s, 0), (-0.45 * k * s, 0.6 * s)]]
    if kind == "plus":
        return [[(-0.6 * s, -0.12 * s), (0.6 * s, -0.12 * s), (0.6 * s, 0.12 * s), (-0.6 * s, 0.12 * s)], [(-0.12 * s, -0.6 * s), (0.12 * s, -0.6 * s), (0.12 * s, 0.6 * s), (-0.12 * s, 0.6 * s)]]
    if kind == "minus":
        return [[(-0.6 * s, -0.12 * s), (0.6 * s, -0.12 * s), (0.6 * s, 0.12 * s), (-0.6 * s, 0.12 * s)]]
    if kind == "bars":
        return [[(-0.6 * s, z * s - 0.09 * s), (0.6 * s, z * s - 0.09 * s), (0.6 * s, z * s + 0.09 * s), (-0.6 * s, z * s + 0.09 * s)] for z in (-0.42, 0, 0.42)]
    if kind == "window":
        return [[(-0.65 * s, -0.45 * s), (0.65 * s, -0.45 * s), (0.65 * s, -0.33 * s), (-0.65 * s, -0.33 * s)], [(-0.65 * s, -0.33 * s), (-0.53 * s, -0.33 * s), (-0.25 * s, 0.45 * s), (-0.40 * s, 0.45 * s)],
                [(0.53 * s, -0.33 * s), (0.65 * s, -0.33 * s), (0.65 * s, 0.45 * s), (0.53 * s, 0.45 * s)], [(-0.40 * s, 0.35 * s), (0.65 * s, 0.35 * s), (0.65 * s, 0.45 * s), (-0.40 * s, 0.45 * s)]]
    a = np.linspace(0, 2 * math.pi, 18, endpoint=False)
    return [np.stack((0.45 * s * np.cos(a), 0.45 * s * np.sin(a)), 1)]


def marks(kind, m, z, s=0.5):
    out = []
    for o in icon(kind, s):
        o = np.array(o, float)
        k = len(o)
        q = Shape(np.vstack((np.column_stack((o, np.full(k, z + 0.012))), np.column_stack((o, np.full(k, z - 0.03))))), [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, i + k, (i + 1) % k + k, (i + 1) % k) for i in range(k)], "icon")
        out.append(q.outward().turned(m))
    return stack_up(out)


# ---------------------------------------------------------------- the interior

# The wipers of each model as drawn in blender_build_cars.py: pivot and tip across and up the windscreen, and how far they swing (degrees).
WIPE = {"Sedan": ((52, 99.5, 4, 105.5, -105), (-2, 101.5, -50, 104.5, -105)), "SUV": ((56, 119.8, 2, 126, -105), (-4, 122.5, -54, 125.5, -105)), "Taxi": ((54, 108.4, 0, 115, -105), (-4, 111.4, -52, 115, -105)),
        "Van": ((70, 143.5, 6, 151, -105), (2, 145.8, -60, 151, -105)), "Pickup": ((58, 138.2, 2, 144.5, -105), (-4, 140.8, -56, 144.5, -105)), "Truck": ((72, 137.4, 6, 146, -105), (0, 139.2, -66, 146, -105)),
        "Bus": ((34, 121, 62, 214, 85), (-34, 121, -62, 214, -85))}
# Where the arms of the door mirrors meet the car: x, z, half length, half height of the plate there.
FEET = {"Sedan": [(62, 97.0, 8.0, 3.8)], "SUV": [(68, 115.6, 8.6, 4.4)], "Taxi": [(92, 105.4, 8.6, 4.4)], "Van": [(204, 137.6, 9.5, 5.0)], "Pickup": [(80, 134.8, 9.0, 4.8)],
        "Truck": [(338, 189.5, 9.0, 5.0), (347, 137.0, 3.4, 3.4)]}


class Cab:
    def __init__(self, name):
        self.name, self.k = name, dict(CAB[name])
        self.got = outer(name)
        self.skin = Skin(Shape(*self.got["skin"]), 14000)
        self.parts, self.shell = [], []
        self.screens = []
        k = self.k
        self.belt = self.got["cabin"]["belt"]
        self.T, self.B = k["top"], k["top"] - k["tall"]
        self.D1, self.D0 = self.B - 3.6, self.B - 8.2      # the bright strip under the display, carried on in the doors
        self._wall = {}
        # The windscreen may reach a little further down than the outer car shows: the driver would see no bonnet at all otherwise.
        windows = []
        for kind, o, pillars, both in self.got["windows"]:
            if kind == "front":
                low, high = o[:, 1].min(), o[:, 1].max()
                o = np.column_stack((o[:, 0], o[:, 1] - k.get("deeper", 2.0) * np.clip((high - o[:, 1]) / (high - low), 0, 1) ** 2))
                self.front = o
            windows.append((kind, o, pillars, both))
        self.got = dict(self.got, windows=windows)

    def add(self, *shapes, both=False):
        for s in shapes:
            self.parts.append(s.both(both))

    def wall(self, x, z=None):
        """Half the width of the car at the glass, or at any height."""
        key = round(float(x), 2), None if z is None else round(float(z), 2)
        if key not in self._wall:
            p, _ = self.skin.ray((x, 400, self.belt + 3 if z is None else z), (0, -1, 0))
            self._wall[key] = float(p[1]) if p is not None else 60.0
        return self._wall[key]

    def pane(self, y, z):
        """x of the windscreen."""
        p, _ = self.skin.ray((2000, y, z), (-1, 0, 0))
        return float(p[0]) if p is not None else self.k["face"] + 20

    def half(self):
        return self.k.get("reach") or self.wall(self.k["face"] - self.k["wrap"] - 2) - 13.2

    def face(self, y):
        """The line the dashboard's face follows from door to door."""
        return self.k["face"] - self.k["wrap"] * np.minimum(np.abs(np.asarray(y) - self.k.get("middle", 0)) / self.half(), 1.05) ** 2.4

    # ---- shell: roof lining, pillars, seals

    def panes(self, both=None):
        """Openings: (view, outline, sides). Side windows are split at their pillars."""
        out = []
        for kind, o, pillars, both in self.got["windows"]:
            v = {"side": SIDE, "front": FRONT, "rear": REAR}[kind]
            if kind == "side":
                xs = [o[:, 0].min() - 5] + sorted(pillars) + [o[:, 0].max() + 5]
                g = self.k["pillar"] / 2
                for a, b in zip(xs, xs[1:]):
                    q = clip_x(o, a + (g if a != xs[0] else 0), b - (g if b != xs[-1] else 0))
                    if q[:, 0].max() - q[:, 0].min() > 8:
                        out.append((kind, v, dense(np.asarray(q), True, 3.0), both))
            else:
                out.append((kind, v, dense(o, True, 3.0), both))
        return out

    def lining(self, depth=3.9):
        k, sk = self.k, self.skin
        low = k.get("low", self.belt - 9)
        xs = [q[:, 0] for kind, _, q, _ in self.panes() if kind == "side"]
        back = k["wall"] if "wall" in k and not k.get("open") else min(x.min() for x in xs) - 45
        ahead = max(self.pane(0, self.front[:, 1].min()), max(x.max() for x in xs)) + 5
        ring = solid(sk.at(-0.8, "knit").mesh(), sk.at(-depth, "knit").mesh(), "-")
        ring = solid(ring, prism(np.array([(back, low), (ahead, low), (ahead, 500), (back, 500)], float), "dark", -400, 400, SIDE).mesh(), "&")
        for kind, v, o, both in self.panes():
            tool = prism(grow(o, 0.4 if kind == "side" else 1.4), "soft", 0 if kind == "side" else (30 if kind == "front" else 40), 1000, v)
            ring = solid(ring, (tool.both(both) if kind == "side" else tool).mesh(), "-")
        s = Shape.of(ring)
        if self.name != "Bus":                  # below the glass a closed tub that nobody sees: it keeps the sun and the street out
            z0, z1, zt = k["floor"] - 5, low + 2, self.T - 8
            slab = lambda x0, x1, a, b: prism(np.array([(x0, a), (x1, a), (x1, b), (x0, b)], float), "dark", -400, 400, SIDE).mesh()
            full = lambda: sk.at(-1.0, "dark").mesh()
            self.parts.append(Shape.of(solid(solid(full(), sk.at(-2.4, "dark").mesh(), "-"), slab(back, ahead + 4, z0, z1), "&")))
            for q in ((back, ahead + 4, z0, z0 + 1.4), (ahead + 2.6, ahead + 4, z0, 400), (back, back + 1.4, z0, z1), (k["face"] + 4, ahead + 4, zt - 1, zt)):
                self.parts.append(Shape.of(solid(full(), slab(*q), "&")))
        # The lower half of the pillars is moulded, the rest wears the roof's knitted cloth.
        self.shell.append(s)
        for kind, v, o, both in self.panes():
            q = grow(o, 0.7 if kind == "side" else 1.7)
            line, black = [], []
            for a, b in q:
                p, n = self.spot(v, a, b)
                if p is not None:
                    line.append(p - n * (depth + 0.15))
            if len(line) > 8:
                self.add(bead(line, 0.95, "rubber", 10, True), both=both if kind == "side" else False)
            if kind != "side":
                self.frit(o, v)

    def frit(self, o, v, wide=1.6):
        """The black printed border of a windscreen, seen from inside."""
        a = [self.spot(v, *q) for q in grow(o, 1.8)]
        b = [self.spot(v, *q) for q in grow(o, -wide)]
        rows = []
        for (p, n), (q, m) in zip(a, b):
            if p is None or q is None:
                return
            rows.append([p - n * 0.9, q - m * 0.9, q - m * 1.0, p - n * 1.0])
        rows.append(rows[0])
        self.add(Loft(rows).shape("gloss", False))

    def spot(self, view_, u, w, far=1000):
        U, V, N = (np.array(a, float) for a in view_)
        p, n = self.skin.ray(U * u + V * w + N * far, -N)
        return (None, None) if p is None else (p, n)

    # ---- dashboard

    def across(self, a, b, step=2.0):
        n = max(3, int(abs(b - a) / step) + 1)
        return np.linspace(a, b, n)

    def band(self, profile, look, y0, y1, step=2.0, swell=None, end=0.0):
        """Part of the dashboard: a profile (towards the driver, height) carried along the face line from y0 to y1. end rounds its ends off."""
        prof = np.asarray(profile, float)
        mid = prof.mean(0)
        ys = list(self.across(y0, y1, step))
        sc = [1.0] * len(ys)
        if end:
            q = np.linspace(0, 1, 6)
            s = np.sign(y1 - y0)
            ys = [y0 + s * end * (1 - math.cos(t * math.pi / 2)) for t in q] + [y for y in ys if (y - y0) * s > end * 1.1 and (y1 - y) * s > end * 1.1] + [y1 - s * end * (1 - math.cos(t * math.pi / 2)) for t in q[::-1]]
            sc = [max(0.03, math.sin(t * math.pi / 2)) for t in q] + [1.0] * (len(ys) - 12) + [max(0.03, math.sin(t * math.pi / 2)) for t in q[::-1]]
        rows = []
        for y, s in zip(ys, sc):
            p = mid + (prof - mid) * s if s < 1 else prof
            k = swell(y) if swell else 0.0
            x = self.face(y)
            rows.append(np.column_stack((x - p[:, 0] - k, np.full(len(p), y), p[:, 1])))
        return Loft(rows)

    def dashboard(self):
        k, T, B, D1, D0 = self.k, self.T, self.B, self.D1, self.D0
        hw = self.half()
        ys = self.across(hw, -hw, 2.0)
        # Shelf: stitched hide from the display to the foot of the windscreen.
        rows = []
        zt = T - 1.6
        for y in ys:
            a, b = self.face(y) + 2.4, max(self.pane(y, T + 3.0) + 2.0, self.face(y) + 10)
            t = np.linspace(0, 1, 11)
            x = a + (b - a) * t
            z = zt + 0.9 * np.sin(np.minimum(t * 1.4, 1) * math.pi) - 1.6 * t * t
            top = np.column_stack((x, np.full(11, y), z))
            nose = [(a - 0.55, y, zt - 0.25), (a - 0.9, y, zt - 0.8), (a - 0.9, y, zt - 7.0)]
            rows.append(np.vstack((nose[::-1], top, [(b, y, zt - 7.0)])))
        shelf = Loft(rows)
        self.add(shelf.shape("hide"))
        P, N = shelf.line(4, 0.0)
        for j, off in ((4, 0.55), (4, 1.15)):
            P, N = shelf.line(j, 0.0)
            self.add(stitches(P + np.array((off, 0, 0)), N))
        # Defroster slot along the glass, with ribs.
        rows = []
        for y in self.across(hw * 0.82, -hw * 0.82, 3):
            b = max(self.pane(y, T + 3.0) + 2.0, self.face(y) + 10)
            w = b - (self.face(y) + 2.4)
            x = b - min(7.5, w * 0.34)
            t = (x - self.face(y) - 2.4) / w
            z = zt + 0.9 * math.sin(min(t * 1.4, 1) * math.pi) - 1.6 * t * t
            rows.append([(x - 1.5, y, z - 1), (x - 1.5, y, z + 0.22), (x - 1.3, y, z + 0.32), (x + 1.3, y, z + 0.18), (x + 1.5, y, z + 0.05), (x + 1.5, y, z - 1)])
        slot = Loft(rows)
        self.add(slot.shape("soft"))
        P, _ = slot.line(2)
        for y in np.arange(-hw * 0.80, hw * 0.80, 1.5):
            i = int(np.argmin(np.abs(P[:, 1] - y)))
            self.add(box((P[i][0] + 1.3, y, P[i][2] - 0.02), (2.0, 0.75, 0.10), "dark", 0.0))
        # A light sensor on the shelf.
        self.add(lathe([(0, 0.9), (0.5, 0.8), (0.95, 0.35), (1.1, 0)], "gloss", 20).moved(self.face(0) + 14, 0, zt + 0.5))

        self.display(hw - 1.2, -hw + 1.2)

        # Under the display: the air slot over the whole width. A dark channel, two blades, a bright edge.
        ends = hw - 0.4, -hw + 0.4
        self.add(self.band([(-6, B - 0.2), (-1.4, B - 0.2), (-1.4, B + 1.0), (-8, B + 1.0), (-8, D1 - 1.0), (-1.4, D1 - 1.0), (-1.4, D1 + 0.1), (-6, D1 + 0.1)], "dark", *ends).shape("dark"))
        for z in (B - 1.05, B - 2.35):
            self.add(self.band(rounded([(-5.0, z - 0.10), (0.1, z - 0.32), (0.25, z - 0.10), (0.1, z + 0.12), (-5.0, z + 0.18)], 0.08, 2), "hard", *ends).shape("hard"))
        for y in np.arange(-hw + 3, hw - 2, 3.4):
            self.add(box((self.face(y) + 3.6, y, (B + D1) / 2), (3.2, 0.16, B - D1 + 0.2), "soft", 0.0))
        for y in (hw * 0.50, -hw * 0.50, 7.5, -7.5):                # little levers that aim the air
            self.add(box((self.face(y) - 0.5, y, B - 1.05), (0.9, 2.2, 0.62), "satin", 0.18, 2))
        # The strip: open-pored wood or brushed metal between two fine bright lines, light underneath.
        strip = self.band(rounded([(-4, D1), (1.5, D1 - 0.05, 0.5), (2.3, D0 + 0.6, 0.9), (1.7, D0, 0.3), (-4, D0)], 0.1, 4), "decor", *ends)
        self.add(strip.shape("decor"))
        self.add(self.band(rounded([(-3, D1 + 0.02), (1.55, D1 + 0.02), (1.62, D1 + 0.26), (-3, D1 + 0.26)], 0.08, 2), "satin", *ends).shape("satin"))
        self.add(self.band(rounded([(-3, D0 - 0.75), (0.35, D0 - 0.75), (0.45, D0 - 0.05), (-3, D0 - 0.05)], 0.1, 2), "glow", *ends).shape("glow"))
        # Lower pad: a stitched roll of the seats' hide.
        P0 = D0 - 0.9
        pad = rounded([(-5, P0), (1.6, P0 - 0.05, 0.9), (3.6, P0 - 3.4, 2.5), (3.1, P0 - 7.0, 2.6), (0.6, P0 - 9.6, 1.2), (-5, P0 - 9.8)], 0.3, 6)
        roll = self.band(pad, "hide2", *ends)
        self.add(roll.shape("hide2"))
        j = int(np.argmin(np.abs(pad[:, 1] - (P0 - 1.35)) + (pad[:, 0] < 0) * 99))
        P, N = roll.line(j)
        self.add(stitches(P, N))
        # Knee panels: grained, falling away to the bulkhead.
        G = P0 - 9.9
        low = self.k["floor"]
        panel = rounded([(-4, G), (0.2, G, 0.4), (0.6, G - 2.0, 1.5), (-1.6, G - 12, 5), (-13, G - 21, 6), (-19, G - 23), (-19, G)], 0.3, 6)
        self.add(self.band(panel, "soft", *ends).shape("soft"))
        # Glove box: its lid is a second skin with a gap round it.
        lid = self.band([(p[0] + 0.35, p[1]) for p in panel if G - 13.5 < p[1] < G - 1.0 and p[0] > -9] + [(-3.5, G - 13.0), (-3.0, G - 1.2)], "soft", -13.5, -hw + 5, end=0.8)
        self.add(lid.shape("soft"))
        self.add(self.band(rounded([(-0.5, G - 1.5), (0.9, G - 1.6), (0.9, G - 2.4), (-0.5, G - 2.5)], 0.2, 2), "satin", -hw * 0.50, -hw * 0.50 - 9, end=0.5).shape("satin"))
        # Bulkhead and floor.
        x1 = self.k["face"] + 26
        x0 = self.k["wall"] if "wall" in self.k and not self.k.get("open") else self.k["doors"][-1][0] - 62
        w = self.wall(self.k["face"]) - 6
        floor = np.array([(x0, low - 3), (x1 - 34, low - 3), (x1 - 12, low + 10), (x1, low + 34), (x1, T - 9), (x1 - 1.5, T - 9), (x1 - 1.5, low + 34.5), (x1 - 13, low + 11.6), (x1 - 34.6, low), (x0, low)], float)
        self.add(prism(dense(rounded(floor, 1.0, 3), True, 8), "carpet", -w, w, SIDE))
        self.pedals(low)
        # Rubber mats.
        for y in (self.k["eye"][1], -self.k["eye"][1]):
            m = Matrix.Translation((self.k["face"] - 32, y, low))
            self.add(plate_on(rect(56, 44, 4), m, 0.7, "rubber", chamfer=0.2))
            for q in np.arange(-18, 18.1, 2.4):
                self.add(box((self.k["face"] - 32, y + q, low + 0.75), (48, 0.9, 0.35), "rubber", 0.12))

    def display(self, y0, y1, thick=1.25, back=11.0):
        """One curved pane from y0 to y1, standing free on the dashboard. u in its picture is measured from the driver's middle."""
        T, B = self.T, self.B
        Hh, zc = (T - B) / 2, (T + B) / 2
        ys = self.across(y0, y1, 0.5)
        P = np.column_stack((self.face(ys), ys, np.full(len(ys), zc)))
        L = length(P)
        d = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))))
        r = 2.6
        q = np.linspace(0, math.pi / 2, 9)
        s = np.concatenate((r * (1 - np.cos(q)), np.arange(r + 1.5, L - r - 0.8, 1.5), L - r * (1 - np.cos(q))[::-1]))
        C, TT = along(P, s)
        N = unit(np.column_stack((TT[:, 1], -TT[:, 0], np.zeros(len(TT)))))       # towards the driver
        N *= np.where(N[:, :1] > 0, -1, 1)
        up = np.array((math.sin(math.radians(back)), 0, math.cos(math.radians(back))))
        middle = float(np.interp(-self.k["eye"][1], -ys, d))
        rows, face, us = [], [], []
        for c, n, a in zip(C, N, s):
            e = min(a, L - a)
            h = Hh - (r - math.sqrt(max(r * r - (r - e) ** 2, 0)) if e < r else 0)
            n = unit(n + np.array((0, 0, math.sin(math.radians(back)))))
            ring = [(-h, -thick), (-h, -0.28), (-h + 0.12, -0.07), (-h + 0.30, 0.0), (h - 0.30, 0.0), (h - 0.12, -0.07), (h, -0.28), (h, -thick)]
            rows.append([c + up * v + n * w for v, w in ring])
            face.append([c + up * v * 1.0 + n * 0.012 for v in (-h + 0.30, -h * 0.4, h * 0.4, h - 0.30)])
            us.append([((a - middle) / 100, v / 100) for v in (-h + 0.30, -h * 0.4, h * 0.4, h - 0.30)])
        body = Loft(rows).shape(["satin", "gloss", "gloss", "gloss", "gloss", "gloss", "satin", "soft"], True, "gloss")
        self.add(body)
        face, us = np.array(face), np.array(us)
        m = len(face)
        f = [(i * 4 + j, i * 4 + j + 1, (i + 1) * 4 + j + 1, (i + 1) * 4 + j) for i in range(m - 1) for j in range(3)]
        g = Shape(face.reshape(-1, 3), f, "screen")
        p = g.v[list(f[0])]
        if np.cross(p[1] - p[0], p[2] - p[0]) @ N[0] < 0:
            g = g.flipped()
        self.screens.append((g, us.reshape(-1, 2)))
        # Its foot, and the shadow it throws on the shelf.
        self.add(self.band([(-1.0, B + 0.6), (-3.5, B + 0.6), (-3.5, B + 6), (-1.6, B + 6)], "dark", y0 - np.sign(y0) * 3, y1 - np.sign(y1) * 3).shape("dark"))
        self.k["span"] = [round((0 - middle) / 100, 4), round((L - middle) / 100, 4), round(Hh / 50, 4)]

    def pedals(self, low):
        x, y = self.k["face"] + 6, self.k["eye"][1]
        m = Matrix.Translation((x + 1, y - 9, low + 4)) @ euler(y=-28)
        self.add(plate_on(rect(6.2, 22, 1.2), m @ Matrix.Translation((0, 0, 10)) @ euler(z=90, x=90) @ Matrix.Identity(4), 1.0, "satin", "dark", 0.15))
        frame = facing((x - 2, y + 4, low + 17), (-0.88, 0, 0.47))
        self.add(plate_on(rect(9.5, 6.5, 1.2), frame, 1.0, "satin", "dark", 0.15))
        for q in (-1.8, 0, 1.8):
            self.add(plate_on(rect(7.6, 0.9, 0.4), frame @ Matrix.Translation((0, q, 0.9)), 0.35, "rubber", None, 0.1))
        self.add(tube([(x + 3, y + 4, low + 40), (x + 2, y + 4, low + 28), (x - 1.0, y + 4, low + 17.5)], 1.0, "dark", 8))
        frame = facing((x - 1, y - 9, low + 12), (-0.80, 0, 0.60))
        self.add(plate_on(rect(6.4, 18, 1.4), frame, 1.0, "satin", "dark", 0.15))
        for q in (-6, -3.6, -1.2, 1.2, 3.6, 6):
            self.add(plate_on(rect(4.6, 0.9, 0.4), frame @ Matrix.Translation((0, q, 0.9)), 0.35, "rubber", None, 0.1))

    # ---- steering column, levers (the wheel itself is another mesh)

    def column(self):
        at, tilt = Vector(self.k["wheel"]), math.radians(self.k["tilt"])
        m = Matrix.Translation(at) @ Matrix.Rotation(tilt, 4, "Y")          # local X runs down the column
        rows, big = [], self.k.get("big")
        if big:                                                             # the big wheel's hub is deeper
            m = m @ Matrix.Translation((4.6, 0, 0))
        for x, w, h, z in ((4.6, 3.6, 3.6, 0), (5.2, 4.6, 4.4, -0.3), (8, 5.6, 5.2, -0.8), (14, 6.0, 5.6, -1.2), (30, 6.0, 5.8, -1.2), (46, 6, 5.8, -1)):
            o = oval(w, h, 0.62, 36)
            rows.append(np.column_stack((np.full(36, float(x)), o[:, 0], o[:, 1] + z)))
        self.add(Loft(rows).shape("soft").turned(m))
        self.add(lathe([(4.1, 0), (4.3, 0.4), (4.3, 0.9), (4.1, 1.2)], "dark", 40, True).turned(m @ Matrix.Translation((4.2, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y")))
        # Direction lever on the left, drive selector on the right.
        for s, end in ((1, "gloss"), (-1, "satin")):
            path = [(8.5, s * 5.0, 0.6), (8.3, s * 9, 1.1), (7.8, s * 13, 1.7), (7.2, s * (19.5 if big else 16.8), 2.3)]
            P = flow_3d(path, 5)
            R = [0.62 + 0.38 * min(1, i / 9) for i in range(len(P))]
            self.add(tube(P, R, "soft", 12).turned(m))
            a, b = Vector(P[-1]), (Vector(P[-1]) - Vector(P[-3])).normalized()
            knob = lathe([(0, 1.7), (0.7, 1.66), (1.02, 1.4), (1.1, 0.9), (1.1, -0.4), (0.95, -0.7), (0, -0.7)], end, 24)
            self.add(knob.turned(facing(a, b)).turned(m))
            self.add(lathe([(1.13, 0.10), (1.17, 0.05), (1.17, -0.05), (1.13, -0.10)], "satin", 24, True).turned(facing(a - b * 0.5, b)).turned(m))

    # ---- doors

    def door(self, x0, x1, front=True):
        """Lining of a left door, copied to the right."""
        T, D1, D0, low = self.T, self.D1, self.D0, self.k["floor"]
        xs = np.arange(x0 + 0.4, x1 - 0.4 + 0.01, 2.0)
        b = self.belt + 1.0
        lo_x = [max(self.wall(x), 40) - 1.6 for x in xs]
        sill = [max(self.sill(x), b - 3) for x in xs]

        def run(prof, look, a=None, c=None, caps=True):
            rows = []
            for x, g, s in zip(xs, lo_x, sill):
                if (a is None or x >= a) and (c is None or x <= c):
                    rows.append([(x, g - i, s + z if up else z) for i, z, up in prof])
            return Loft(rows)

        def shaped(pts, r=0.8, n=5):
            """Rounded profile; heights above 900 hang on the window sill."""
            p = rounded([(q[0], q[1], q[2] if len(q) > 2 else r) for q in pts], r, n)
            return [(i, z - 1000, True) if z > 700 else (i, z, False) for i, z in p]
        # Top roll. Its upper part follows the sill, its lower edge the strip of the dashboard.
        top = [(0.2, 0.3), (2.6, 0.5), (6.0, 0.1), (9.0, -1.1), (10.8, -3.2), (11.6, -6.2)]
        rows = []
        for x, g, s in zip(xs, lo_x, sill):
            t = np.linspace(0, 1, 7)[1:]
            z0 = s + top[-1][1]
            down = [(11.6 - 1.2 * q * q, z0 + (D1 + 0.55 - z0) * q) for q in t]
            rows.append([(x, g - i, s + z) for i, z in top] + [(x, g - i, z) for i, z in down] + [(x, g - 8.5, D1 + 0.2), (x, g - 0.2, D1 + 0.2)])
        roll = Loft(rows)
        self.add(roll.shape("hide"), both=True)
        P, N = roll.line(3)
        self.add(stitches(P, N), stitches(P + np.array((0, 0.62, 0.18)), N), both=True)
        g_ = lambda prof: Loft([[(x, g - i, z) for i, z in prof] for x, g in zip(xs, lo_x)])
        self.add(g_(rounded([(3, D1), (10.6, D1, 0.5), (11.3, D0 + 0.6, 0.9), (10.8, D0, 0.3), (3, D0)], 0.1, 4)).shape("decor"), both=True)
        self.add(g_(rounded([(3, D1 + 0.02), (10.7, D1 + 0.02), (10.76, D1 + 0.26), (3, D1 + 0.26)], 0.08, 2)).shape("satin"), both=True)
        self.add(g_(rounded([(3, D0 - 0.75), (9.5, D0 - 0.75), (9.6, D0 - 0.05), (3, D0 - 0.05)], 0.1, 2)).shape("glow"), both=True)
        P0 = D0 - 0.9
        mid = rounded([(2, P0), (10.4, P0, 0.9), (11.2, P0 - 3.0, 2.5), (10.2, P0 - 9.5, 4), (10.4, P0 - 15.0, 1.0), (2, P0 - 15.2)], 0.3, 6)
        pad = g_(mid)
        self.add(pad.shape("hide2"), both=True)
        j = int(np.argmin(np.abs(mid[:, 1] - (P0 - 1.35)) + (mid[:, 0] < 8) * 99))
        P, N = pad.line(j)
        self.add(stitches(P, N), both=True)
        G = P0 - 15.4
        self.add(g_(rounded([(2, G), (10.6, G, 0.5), (12.4, G - 4, 2.5), (11.6, low + 12, 5), (8.5, low + 1, 3), (2, low)], 0.4, 6)).shape("soft"), both=True)
        # Armrest: grows out of the pad and runs into it again.
        a0, a1 = x0 + 6, (self.k["face"] - 22) if front else x1 - 26
        rows, n = [], 26
        for t in np.linspace(0, 1, n):
            x = a0 + (a1 - a0) * t
            g = self.wall(x) - 1.6
            f = min(1, math.sin(min(t / 0.10, 1) * math.pi / 2)) * min(1, math.sin(min((1 - t) / 0.16, 1) * math.pi / 2))
            f = max(f, 0.02)
            w = 9.8 * f
            zc = P0 - 6.0 + 2.2 * max(0, (t - 0.55) / 0.45) ** 2
            th = 2.7 * (0.45 + 0.55 * f)
            prof = steady([(6, zc - th), (9.0 + w * 0.6, zc - th, 1.2), (9.4 + w, zc - th * 0.25, 1.6), (9.2 + w, zc + th * 0.85, 1.1), (6, zc + th)], 0.2, 5)
            rows.append([(x, g - i, z) for i, z in prof])
        arm = Loft(rows)
        self.add(arm.shape("hide2"), both=True)
        k = int(np.argmin(np.abs(prof[:, 0] - prof[:, 0].max()) + np.abs(prof[:, 1] - prof[:, 1].max()) * 0.5))
        P, N = arm.line(k, 0, 2, n - 3)
        self.add(stitches(P, N), both=True)
        # Window switches on a black plate let into the armrest.
        x = a1 - (15 if front else 12)
        t = (x - a0) / (a1 - a0)
        z = P0 - 6.0 + 2.7 + 2.2 * max(0, (t - 0.55) / 0.45) ** 2 + 0.02
        g = self.wall(x) - 1.6
        pitch = -math.degrees(math.atan2(4.4 * max(0, (t - 0.55) / 0.45) / 0.45, a1 - a0))
        m = Matrix.Translation((x, g - 13.4, z)) @ euler(y=pitch, z=2)
        self.add(plate_on(rect(17 if front else 7, 6.2, 1.2), m, 0.22, "gloss", "satin", 0.06), both=True)
        for q in ((3.6, 1.45), (3.6, -1.45), (-0.6, 1.45), (-0.6, -1.45)) if front else ((0, 0),):
            c = m @ Matrix.Translation((q[0], q[1], 0.18))
            self.add(Loft([[(a * sx, c2 * 1.18, zz) for a, zz in ((-1.7, 0), (-1.7, 0.42), (-1.3, 0.52), (0.6, 0.36), (1.5, 0.80), (1.75, 0.72), (1.75, 0))] for c2, sx in ((-1, 0.98), (-0.94, 1), (0.94, 1), (1, 0.98))]).shape("gloss").turned(c), both=True)
            self.add(marks("window", c @ Matrix.Translation((-0.55, 0, 0.47)) @ euler(z=-90, x=0) @ euler(x=0), 0.0, 0.55), both=True)
        if front:
            c = m @ Matrix.Translation((-5.2, 0, 0.2))
            self.add(lathe([(0, 0.55), (0.9, 0.52), (1.15, 0.35), (1.2, 0)], "satin", 28).turned(c), both=True)
            for a in np.arange(0, 360, 90):
                self.add(marks("right", c @ euler(z=a) @ Matrix.Translation((1.75, 0, 0.03)), 0.0, 0.42), both=True)
        # Door release: a bright lever in a dark cup.
        x = a1 + 2 if front else a1 + 6
        g = self.wall(x) - 1.6
        m = facing((x, g - 10.9, P0 - 4.6), (0, -1, 0), (0, 0, 1))
        cup = [(1.0, 0.35), (0.97, 0.42), (0.90, 0.30), (0.84, -0.9), (0.6, -1.5), (0.03, -1.6)]
        o = oval(6.2, 2.5, 0.72, 40)
        self.add(Loft([np.column_stack((o * s, np.full(40, z))) for s, z in cup]).shape(["satin"] * 40, False).turned(m), both=True)
        lever = [(-3.9, 0, -0.9), (-2.8, 0.05, 0.35), (-0.5, 0.1, 0.85), (2.2, 0.1, 0.85), (4.0, 0.05, 0.6), (4.6, 0, 0.2)]
        self.add(tube(flow_3d(lever, 5), 0.62, "satin", 12, squash=1.9).turned(m), both=True)
        # Lower pocket and speaker.
        px0, px1 = x0 + 8, x1 - (30 if front else 22)
        rows = []
        for t in np.linspace(0, 1, 22):
            x = px0 + (px1 - px0) * t
            g = self.wall(x) - 1.6
            f = max(0.03, min(1, math.sin(min(t / 0.12, 1) * math.pi / 2)) * min(1, math.sin(min((1 - t) / 0.12, 1) * math.pi / 2)))
            i = 9.5 + 6.6 * f
            rows.append([(x, g - q, z) for q, z in ((9, low + 5), (i - 1.6, low + 5.4), (i - 0.3, low + 7), (i, low + 14), (i + 0.2, low + 19.2), (i - 0.1, low + 19.9), (i - 0.7, low + 20), (i - 1.1, low + 19.4), (i - 1.2, low + 9), (9, low + 8.4))])
        self.add(Loft(rows).shape("soft"), both=True)
        if front:
            x = x1 - 18
            g = self.wall(x) - 1.6
            m = facing((x, g - 11.3, G - 11), (0, -1, 0.05))
            self.add(lathe([(8.6, -0.8), (8.6, 0.55), (8.3, 0.75), (7.9, 0.62), (7.8, 0.2)], "satin", 64).turned(m), both=True)
            self.add(lathe([(0, 0.75), (4, 0.62), (7.8, 0.25), (7.9, -0.8)], "mesh", 64).turned(m), both=True)

    def sill(self, x):
        """Lower edge of the side glass."""
        z = [np.interp(x, o[np.argsort(o[:, 0]), 0], np.full(len(o), 0)) for o in ()]
        best = None
        for kind, o, _, both in self.got["windows"]:
            if kind == "side" and o[:, 0].min() - 1 <= x <= o[:, 0].max() + 1:
                q = np.vstack((o, o[:1]))
                for a, b in zip(q, q[1:]):
                    if (a[0] - x) * (b[0] - x) <= 0 and abs(a[0] - b[0]) > 1e-6:
                        z = a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
                        best = z if best is None else min(best, z)
        if best is None:
            o = max((o for kind, o, _, _ in self.got["windows"] if kind == "side"), key=lambda o: o[:, 0].max())
            best = o[np.argmax(o[:, 0]), 1]
        return float(best)

    def posts(self):
        """The door posts below the glass, with belt reels, and the sills."""
        low = self.k["floor"]
        for (a, _) in self.k["doors"][:1]:
            g = self.wall(a) - 1.4
            rows = []
            for z in np.linspace(low - 2, self.belt + 4, 24):
                rows.append([(a - 11.5, g, z), (a - 11.5, g - 8.0, z), (a - 10.3, g - 9.4, z), (a - 1.8, g - 9.4, z), (a - 0.5, g - 8.0, z), (a - 0.5, g, z)])
            self.add(Loft(rows).shape("soft"), both=True)
            # Belt: guide on the pillar, webbing down to the slot, buckle tongue hanging on it.
            zt = self.belt + 0.62 * (self.got["cabin"]["roof"] - self.belt)
            p, n = self.spot(SIDE, a - 2, zt)
            q = p - n * 5.9
            top = np.array((a - 5.5, q[1], zt))
            foot = np.array((a - 6, g - 10.0, low + 26))
            path = np.array([top + (0, -0.4, 0), top + (0, -1.0, -3), top * 0.7 + foot * 0.3 + (0, -1.8, 0), top * 0.3 + foot * 0.7 + (0, -1.4, 0), foot + (0, -0.2, 0), foot + (0, 1.5, -2)])
            P = np.array([tuple(v) for v in flow_3d([tuple(v) for v in path], 6)])
            self.add(Loft([[(c[0] - 2.35, c[1], c[2]), (c[0] + 2.35, c[1], c[2]), (c[0] + 2.35, c[1] + 0.13, c[2]), (c[0] - 2.35, c[1] + 0.13, c[2])] for c in P]).shape("belt"), both=True)
            m = facing(tuple(top + (0, 0.3, 0.6)), (0, -1, 0.2))
            self.add(pillow(m, 3.6, 2.6, 1.8, "soft", 0.6, 0.3), both=True)
            self.add(plate_on(rect(6.2, 1.1, 0.4), m @ Matrix.Translation((0, -0.6, 0.55)), 0.3, "satin"), both=True)
            c = P[len(P) // 2 + 4]
            self.add(plate_on(rect(6.4, 4.4, 1.0), facing((c[0], c[1] - 0.1, c[2]), (0, -1, 0)), 0.75, "soft"), both=True)
            self.add(plate_on(rect(2.6, 4.6, 0.4), facing((c[0], c[1] - 0.3, c[2] - 4), (0, -1, 0)), 0.22, "chrome"), both=True)

    # ---- seats

    def seat(self, x, y, hip, wide=25.0, back=23.0, rest=True, detail=1.0, tall=63.0, bench=0.0, shield=True):
        """One seat: x of the cushion's middle, hip = height of its top. bench > 0 widens the flat middle and lowers the bolsters."""
        out = []
        bol = 4.6 * (1 - bench)
        uc = wide * (0.56 + 0.12 * bench)

        def across(W, wf, wb, r, zone, dip):
            """Ring over the seat: points (across, out of the seat) front from left to right, then the back."""
            c = np.linspace(-1, 1, 15) * (zone - 0.42)
            side_ = np.linspace(0, 1, 10)[1:]
            right = zone + 0.42 + (W - zone - 0.42) * side_
            u = np.concatenate((-right[::-1], (-zone - 0.42, -zone, ), c, (zone, zone + 0.42), right))
            f = []
            for q in u:
                a = abs(q)
                if a <= zone:
                    h = wf + 0.35 * (a / zone) ** 2
                else:
                    t = (a - zone) / max(W - zone, 1e-6)
                    h = wf + 0.35 + bol * math.sin(min(t / 0.62, 1) * math.pi / 2) ** 1.4 - (bol * 0.3 + 0.8) * max(0, (t - 0.62) / 0.38) ** 2
                e = max(0.0, (a - (W - r)) / r)
                h = wb + (h - wb) * math.sqrt(max(1 - min(e, 1) ** 2.4, 0.0))
                if abs(a - zone) < 0.05:
                    h -= 0.45
                f.append((q, h - dip * (a < zone - 0.1)))
            b = [(q, wb - 1.4 * (1 - (abs(q) / W) ** 4)) for q in np.linspace(W, -W, 13)[1:-1]]
            return f + b, len(u)

        def run(stations, place):
            rows = []
            for s in stations:
                ring, front = across(*s[1])
                rows.append([place(q, s[0], h) for q, h in ring])
            return Loft(rows), front

        def looks(front, n):
            side_ = 9
            m = ["hide2"] * n
            for j in range(side_ + 1, front - side_ - 2):
                m[j] = "perf"
            for j in range(front - 1, n):
                m[j] = "hard" if rest else "soft"
            return m
        # Backrest, from the cushion up. Pleats across the middle panel.
        a = math.radians(back)
        o = np.array((x - 24.0, y, hip - 4.0))
        U, F = np.array((-math.sin(a), 0, math.cos(a))), np.array((math.cos(a), 0, math.sin(a)))
        pleats = np.linspace(tall * 0.20, tall * 0.74, 6)
        v = set(np.linspace(0, tall, int(26 * detail)))
        for p in pleats:
            v |= {p - 0.9, p - 0.35, p, p + 0.35, p + 0.9}
        v |= {tall - 5.5 * (1 - math.sin(q)) for q in np.linspace(0, math.pi / 2, 12)}
        v = sorted(v) + [tall + 0.0001]
        st = []
        for q in v:
            t = min(q / tall, 1)
            W = wide * (0.93 + 0.10 * math.sin(t * math.pi * 0.9) - 0.20 * max(0, (t - 0.55) / 0.45) ** 2)
            e = max(0, (q - (tall - 5.5)) / 5.5)
            shut = math.sqrt(max(1 - min(e, 1) ** 2.2, 0.0006))
            W -= (1 - shut) * 6.5
            wf = 8.5 + 2.2 * math.exp(-((t - 0.32) / 0.22) ** 2) - 1.4 * t
            wb = -2.0 + 1.5 * t
            mid = (wf + wb) / 2
            wf, wb = mid + (wf - mid) * shut, mid + (wb - mid) * shut
            zone = min(uc * (1 - 0.10 * t), W - 3.0)
            dip = 0.75 * max(math.exp(-((q - p) / 0.42) ** 2) for p in pleats) if tall * 0.12 < q < tall * 0.85 else 0.0
            st.append((q, (W, wf, wb, 4.4, zone, dip)))
        body, front = run(st, lambda q, s, h: o + np.array((0, q, 0)) + U * s + F * h)
        n = body.r.shape[1]
        out.append(body.shape(looks(front, n)))
        if detail >= 1:
            for j in (8, front - 9):
                P, N = body.line(j, 0, 2, -4)
                out.append(stitches(P, N))
        # Cushion.
        long_ = 50.0
        o2 = np.array((x - 23.0, y, hip - 11.5))
        fold = np.linspace(long_ * 0.26, long_ * 0.78, 4)
        v = set(np.linspace(0, long_, int(22 * detail)))
        for p in fold:
            v |= {p - 0.9, p - 0.35, p, p + 0.35, p + 0.9}
        v |= {long_ - 8 * (1 - math.sin(q)) for q in np.linspace(0, math.pi / 2, 12)}
        v = sorted(v) + [long_ + 0.0001]
        st = []
        lift = math.radians(5)
        for q in v:
            t = min(q / long_, 1)
            e = max(0, (q - (long_ - 8)) / 8)
            shut = math.sqrt(max(1 - min(e, 1) ** 2.1, 0.0006))
            W = wide * (1.0 + 0.03 * math.sin(t * math.pi)) - (1 - shut) * 5
            wf, wb = 11.0 + 0.6 * t, 0.0
            wf, wb = 4.0 + (wf - 4.0) * shut, 4.0 + (wb - 4.0) * shut
            zone = min(uc * 1.02, W - 3.0)
            dip = 0.6 * max(math.exp(-((q - p) / 0.42) ** 2) for p in fold) if t < 0.86 else 0
            st.append((q, (W, wf, wb, 4.2, zone, dip)))
        fx, fz = np.array((math.cos(lift), 0, math.sin(lift))), np.array((-math.sin(lift), 0, math.cos(lift)))
        body, front = run(st, lambda q, s, h: o2 + np.array((0, q, 0)) + fx * s + fz * h * (1 if h > 3 else 1))
        out.append(body.shape(looks(front, body.r.shape[1])))
        if detail >= 1:
            for j in (8, front - 9):
                P, N = body.line(j, 0, 2, -6)
                out.append(stitches(P, N))
        # Headrest on two bright posts.
        if rest:
            c = o + U * (tall + 9.8) + F * 5.4
            m = facing(tuple(c), tuple(F), tuple(U))
            rows = []
            for zz, s in ((-5.2, 0.80), (-4.6, 0.93), (-3.0, 1.0), (0, 1.02), (2.4, 0.985), (3.4, 0.93), (4.1, 0.80), (4.5, 0.55), (4.6, 0.25), (4.62, 0.02)):
                r_ = oval(13.2, 8.2, 0.62, 44)
                k_ = 8.2 * (1 - s)
                q = np.column_stack((np.sign(r_[:, 0]) * np.maximum(np.abs(r_[:, 0]) - k_, 0.05), np.sign(r_[:, 1]) * np.maximum(np.abs(r_[:, 1]) - k_, 0.03), np.full(44, zz)))
                q[:, 2] += 0.010 * q[:, 0] ** 2
                rows.append(q)
            head = Loft(rows)
            out.append(head.shape("hide2").turned(m))
            if detail >= 1:
                P, N = head.line(0)
                ring = head.r[5]
                nn = unit(ring - np.array((0, 0, -4)))
                w = np.vstack((ring, ring[:1]))
                s = stitches(w, np.vstack((nn, nn[:1])))
                out.append(s.turned(m))
            for s in (-5.5, 5.5):
                p = o + np.array((0, s, 0)) + F * 4.2
                out.append(tube([tuple(p + U * (tall - 3)), tuple(p + U * (tall + 4.5))], 0.62, "chrome", 14))
                out.append(lathe([(0, 0.5), (1.3, 0.45), (1.5, 0.1), (1.5, -1)], "soft", 20).turned(facing(tuple(p + U * (tall - 0.35)), tuple(U))))
        if shield:
            for s in (-1, 1):
                rows = []
                for t in np.linspace(0, 1, 12):
                    q = x - 25 + 44 * t
                    h = 5.0 + 3.2 * math.sin(math.pi * min(1, (1 - t) * 0.7 + 0.1))
                    zz = hip - 13.5 + 2.8 * t
                    y_ = y + s * (wide + 0.5)
                    rows.append([(q, y_ - s * 2, zz - h / 2), (q, y_ + s * 0.6, zz - h / 2), (q, y_ + s * 1.3, zz - h / 4), (q, y_ + s * 1.3, zz + h / 4), (q, y_ + s * 0.6, zz + h / 2), (q, y_ - s * 2, zz + h / 2)])
                out.append(Loft(rows).shape("hard"))
            out.append(box((x - 1, y, hip - 18), (42, 2 * wide - 8, 9), "dark", 1.5))
            for s in (-1, 1):
                out.append(box((x - 2, y + s * (wide - 6), self.k["floor"] + 1.6), (58, 4.5, 3), "satin", 0.6))
                out.append(box((x - 2, y + s * (wide - 7), (hip - 18 + self.k["floor"]) / 2), (30, 2.5, max(hip - 18 - self.k["floor"], 2)), "dark", 0.6))
        return stack_up(out)

    # ---- between the seats

    def console(self):
        """Tunnel console: a leather flank, a dark deck with tray, holders and selector, a stitched armrest."""
        k, low = self.k, self.k["floor"]
        z1, z0 = self.D0 - 11.5, k["hip"] + 11
        xa, xb = k["seat"] - 24, k["face"] + 2
        w = 10.8
        deck = lambda x: z0 + (z1 - z0) * float(np.interp(x, (k["seat"] + 24, k["face"] - 8), (0, 1))) ** 1.25
        rows = []
        xs = np.linspace(xa, xb, 44)
        for x in xs:
            z = deck(x)
            rows.append([(x, -w + 0.6, low), (x, -w - 0.4, z - 12), (x, -w - 0.7, z - 4), (x, -w - 0.4, z - 1.0), (x, -w + 0.2, z - 0.25), (x, -w + 1.1, z), (x, w - 1.1, z), (x, w - 0.2, z - 0.25), (x, w + 0.4, z - 1.0), (x, w + 0.7, z - 4), (x, w + 0.4, z - 12), (x, w - 0.6, low)])
        body = Loft(rows)
        self.add(body.shape(["soft", "hide2", "hide2", "hide2", "hide2", "gloss", "hide2", "hide2", "hide2", "hide2", "soft", "dark"]))
        for j in (3, 8):
            P, N = body.line(j, 0, 14, -4)
            self.add(stitches(P, N))
        for j, s in ((5, 1), (6, -1)):
            P, N = body.line(j, 0.02, 0, -2)
            self.add(bead(P, 0.18, "satin", 6))

        def on(x, y=0.0, lift=0.0):
            t = math.degrees(math.atan2(deck(x + 1) - deck(x - 1), 2))
            return Matrix.Translation((x, y, deck(x) + lift)) @ euler(y=-t)
        # Charging tray for a phone, ribbed rubber in a bright frame.
        x = k["face"] - 17
        m = on(x)
        o = rect(17, 16.5, 2.0)
        self.add(ring_plate(o, 0.55, m, 0.35, "satin"))
        self.add(plate_on(grow(o, -0.5), m, 0.06, "rubber"))
        for q in np.arange(-6.6, 6.7, 1.1):
            self.add(box((0, q, 0.1), (14.5, 0.42, 0.14), "rubber", 0.05).turned(m))
        # Selector: a knurled ring round a black cap.
        m = on(k["seat"] + 27, 0)
        self.add(lathe([(3.9, 0), (3.9, 0.35), (3.6, 0.5), (3.4, 0.5)], "satin", 64).turned(m))
        teeth = []
        for i in range(96):
            a = 2 * math.pi * i / 96
            r = 3.12 if i % 2 else 3.26
            teeth.append((r * math.cos(a), r * math.sin(a)))
        teeth = np.array(teeth)
        lay = lambda s, z: np.column_stack((teeth * s, np.full(96, z)))
        self.add(Loft([lay(1, 0.0), lay(1, 2.0), lay(0.96, 2.2), lay(0.90, 2.25)]).shape("satin").turned(m))
        self.add(lathe([(0, 2.42), (2.2, 2.38), (2.75, 2.28), (2.85, 2.1)], "gloss", 48).turned(m))
        self.add(marks("dot", m, 2.41, 0.7))
        for a, kind in ((-5.6, "left"), (5.6, "right")):
            c = m @ Matrix.Translation((0, a, 0))
            self.add(plate_on(rect(4.6, 2.2, 0.5), c, 0.30, "gloss", None, 0.1), marks("bars", c, 0.30, 0.5))
        # Two holders.
        for q in (-4.7, 4.7):
            m = on(k["seat"] + 16.5, q)
            self.add(lathe([(4.25, -0.1), (4.25, 0.28), (4.0, 0.42), (3.72, 0.30), (3.70, -0.2)], "satin", 56).turned(m))
            self.add(lathe([(3.72, 0.2), (3.65, 0.06), (0, 0.05)], "dark", 48).turned(m))
        # Armrest: two lids with a seam between them.
        xe = k["seat"] + 9.5
        rows, n = [], 26
        for i, t in enumerate(np.linspace(0, 1, n)):
            x = xa - 2 + (xe - xa + 2) * t
            e = min(t, 1 - t) * (xe - xa)
            s = math.sqrt(max(1 - max(0, (3.2 - e) / 3.2) ** 2.2, 0.0009))
            zc, ww, th = z0 + 3.4, (w + 0.9) * (0.75 + 0.25 * s), 3.0 * s
            half_ = [(-ww, -0.3), (-ww + 0.25, 0.42), (-ww + 1.2, 0.86), (-ww * 0.55, 1.0), (-1.2, 1.0), (-0.35, 0.9), (0, 0.62), (0.35, 0.9), (1.2, 1.0), (ww * 0.55, 1.0), (ww - 1.2, 0.86), (ww - 0.25, 0.42), (ww, -0.3), (ww - 0.5, -1), (-ww + 0.5, -1)]
            rows.append([(x, a, zc + b * th) for a, b in half_])
        lid = Loft(rows)
        self.add(lid.shape("hide"))
        for j, a in ((4, -0.25), (8, 0.25), (2, 0), (10, 0)):
            P, N = lid.line(j, 0, 3, -3)
            self.add(stitches(P + np.array((0, a, 0)), N))
        # Buckles beside it.
        for s in (-1, 1):
            m = Matrix.Translation((k["seat"] - 14, s * (w + 2.6), k["hip"] + 4)) @ euler(y=-18, x=s * 6)
            self.add(box((0, 0, 0), (4.0, 2.2, 8.5), "soft", 0.7, 3).turned(m), box((0, 0, 4.25), (2.4, 1.0, 0.3), "dark", 0.1).turned(m))

    # ---- above

    def overhead(self):
        k = self.k
        # Header: where the roof begins above the middle of the windscreen.
        zt = self.front[:, 1].max()
        p, n = self.spot(FRONT, 0, zt - 10)
        at = p - n * 1.2
        # Sensor pod on the glass and the mirror's stalk.
        self.add(pillow(facing(tuple(at), tuple(-n)), 4.4, 5.0, 1.8, "soft", 0.6, 0.4))
        c = at + np.array((-6.4, 0, -5.2))
        self.add(tube(flow_3d([tuple(at - n * 1.5), tuple(at + (-4.4, 0, -2.4)), tuple(c + (1.6, 0, 0.4))], 5), 0.85, "gloss", 14))
        self.add(lathe([(0, 1.6), (0.9, 1.4), (1.5, 0.6), (1.6, 0), (1.5, -0.6), (0, -1.6)], "gloss", 24).turned(Matrix.Translation(tuple(c + (1.4, 0, 0.3)))))
        eye = Vector(k["eye"])
        v = (eye - Vector(tuple(c))).normalized()
        b = Vector((-1, -0.22, 0.02)).normalized()       # what it looks at: the rear window
        nn = (v + b).normalized()
        m = facing(tuple(c), tuple(nn))
        o = oval(12.0, 3.2, 0.42, 64)
        lay = lambda s, z: np.column_stack((np.sign(o[:, 0]) * (np.abs(o[:, 0]) - 3.35 * (1 - s)).clip(0.02), np.sign(o[:, 1]) * (np.abs(o[:, 1]) - 3.35 * (1 - s)).clip(0.01), np.full(64, z)))
        self.add(Loft([lay(0.45, -2.0), lay(0.78, -1.7), lay(0.95, -1.0), lay(1.0, -0.3), lay(1.0, 0.25), lay(0.975, 0.40)]).shape("gloss", True).turned(m))
        self.add(Loft([lay(0.955, 0.30), lay(0.955, 0.43), lay(0.945, 0.45)]).shape("view", True, "view").turned(m))
        self.k["mirror"] = [round(float(a), 1) for a in c]
        # Reading lamps and switches in the roof.
        zi = lambda x, y: float(self.skin.ray((x, y, 900), (0, 0, -1))[0][2])
        xr = float(at[0]) - 17
        tip = math.degrees(math.atan2(zi(xr + 6, 0) - zi(xr - 6, 0), 12))
        m = Matrix.Translation((xr, 0, zi(xr, 0) - 5.3)) @ euler(y=-tip) @ euler(x=180)
        self.add(pillow(m, 7.5, 9.5, 1.6, "soft", 0.42, 0.18))
        for y in (-4.6, 4.6):
            self.add(plate_on(rect(4.6, 3.6, 1.2), m @ Matrix.Translation((2.2, y, 0.05)), 0.32, "lens", "satin"))
        for y in (-3.6, 0, 3.6):
            c2 = m @ Matrix.Translation((-3.4, y, 0.05))
            self.add(plate_on(rect(2.6, 2.6, 0.5), c2, 0.34, "gloss", None, 0.12), marks("dot", c2, 0.34, 0.5))
        # Sun visors, folded up.
        for s in (1, -1):
            y = s * k["eye"][1]
            pts = [self.spot(FRONT, y + d, zt - 2.0)[0] for d in (-17, 0, 17)]
            x = min(float(p[0]) for p in pts if p is not None) - 11.5
            z = min(zi(x, y + d) for d in (-14, 0, 14)) - 6.6
            tip = math.degrees(math.atan2(zi(x + 6, y) - zi(x - 6, y), 12))
            m = Matrix.Translation((x, y, z)) @ euler(y=-tip, x=-s * 2.0) @ euler(x=180)
            self.add(pillow(m, 8.0, 18.5, 1.3, "knit", 0.38, 0.12, 56))
            self.add(tube([tuple(m @ Vector((6.6, -19, -0.6))), tuple(m @ Vector((6.6, 19, -0.6)))], 0.5, "soft", 10))
            self.add(plate_on(rect(7.4, 13, 0.8), m @ Matrix.Translation((-1.5, 0, 0.10)), 0.14, "soft", None, 0.05))
        # Grab handles over the doors.
        for a, b in self.k["doors"]:
            if b - a < 60:
                continue
            x = a + (30 if b > k["seat"] + 20 else 40)
            pts = []
            for d, out in ((-11, 0.0), (-9.6, 2.0), (-7, 3.0), (0, 3.2), (7, 3.0), (9.6, 2.0), (11, 0.0)):
                y = max(self.got["cabin"]["half"] - 14, 40)
                p, n = self.skin.ray((x + d, y, 900), (0, 0, -1))
                q = p - n * 5.0
                pts.append(tuple(q - np.array((0, 0.35, 1)) * out))
            self.add(tube(flow_3d(pts, 4), 0.95, "soft", 12, squash=1.3), both=True)

    # ---- behind

    def rear(self):
        k = self.k
        for x in k["rows"]:
            y = k["eye"][1] - 2
            for s in (1, -1):
                self.add(self.seat(x, s * y, k["hip"] + 2, 27.0, 26, True, 0.7, 60, 0.75, False))
            self.add(self.seat(x, 0, k["hip"] + 1.5, 10.5, 26, False, 0.5, 54, 0.95, False))
            self.add(box((x - 2, 0, (k["hip"] + k["floor"]) / 2 - 6), (46, 2 * (y + 24), k["hip"] - k["floor"] - 10), "carpet", 2))
        if k.get("shelf"):          # parcel shelf under the rear window
            x = min(k["rows"])
            z = self.belt + 4
            hw = self.wall(x - 40) - 9
            back = [self.spot(REAR, y, z + 5)[0] for y in (0, hw * 0.8)]
            xb = min(float(p[0]) for p in back if p is not None) if any(p is not None for p in back) else x - 90
            o = rounded([(x - 34, -hw), (x - 34, hw), (xb + 14, hw * 0.93, 12), (xb + 1, hw * 0.45, 20), (xb + 1, -hw * 0.45, 20), (xb + 14, -hw * 0.93, 12)], 2, 5)
            self.add(prism(o, "knit", z - 4, z, TOP))
            for y in (-hw * 0.5, hw * 0.5):
                self.add(lathe([(0, 0.5), (6.5, 0.35), (7.2, 0.1), (7.4, -0.5)], "mesh", 40).turned(Matrix.Translation((x - 50, y, z))))

    def quarters(self):
        """Side panels between the last door and the rear wall."""
        k, low = self.k, self.k["floor"]
        x1 = k["doors"][-1][0] + 1
        x0 = k.get("tail", x1 - 60)
        xs = np.arange(x0, x1 + 0.1, 3.0)
        rows = []
        for x in xs:
            g, z = self.wall(max(x, x1 - 34)) - 1.6, max(self.sill(x), self.belt)
            rows.append([(x, g - i, h) for i, h in steady([(0, low), (9, low, 1), (10.5, z - 26, 6), (10.5, z - 5, 4), (7, z + 0.6, 2.5), (0, z + 0.8)], 0.5, 6)])
        self.add(Loft(rows).shape("hard"), both=True)
        w = self.wall(x0) - 4
        self.add(prism(np.array([(x0 - 2, low), (x0, low), (x0, self.belt + 2), (x0 - 2, self.belt + 2)], float), "carpet", -w, w, SIDE))

    def partition(self):
        """The wall behind the front seats: a clear shield in the taxi, a panelled bulkhead in the van."""
        x, low = self.k["wall"], self.k["floor"]
        roof = float(self.skin.ray((x, 0, 900), (0, 0, -1))[0][2]) - 4
        hw = lambda z: (self.wall(x, z) if z > self.belt + 4 else self.wall(x)) - 6.5
        zs = np.linspace(low - 2, roof - 1, 22)
        side_ = [(hw(z), z) for z in zs]
        o = np.array(side_ + [(y * -1, z) for y, z in side_[::-1]])
        if self.name == "Taxi":
            # Lower half padded; above it a frame, the pane itself is left out.
            lower = np.array([(y, min(z, self.belt + 6)) for y, z in o])
            self.add(prism(dense(lower, True, 6), "soft", x - 2.5, x + 2.5, FRONT))
            z = self.belt + 8
            top = [(hw(q) - 1.5, q) for q in np.linspace(z, roof - 4, 14)]
            line = np.array(top + [(-y, q) for y, q in top[::-1]])
            self.add(ribbon(line, 3.0, "satin", x - 1.0, x + 1.0, FRONT, True))
            self.add(box((x, 0, (z + roof) / 2 - 2), (2.0, 3.0, roof - z), "satin", 0.5))
        else:
            self.add(prism(dense(o, True, 6), "hard", x - 2.0, x + 2.0, FRONT))
            for a, b in ((low + 6, self.belt - 6), (self.belt, roof - 14)):
                w = min(hw(a), hw(b)) - 8
                self.add(plate_on(rect(2 * w, b - a, 8), facing((x + 2.0, 0, (a + b) / 2), (1, 0, 0)), 0.9, "knit" if a > self.belt - 1 else "hard", None, 0.4))

    def build(self):
        self.lining()
        self.dashboard()
        self.column()
        for i, (a, b) in enumerate(self.k["doors"]):
            self.door(a, b, i == 0)
        self.posts()
        self.console()
        self.overhead()
        for s in (1, -1):
            self.add(self.seat(self.k["seat"], s * self.k["eye"][1], self.k["hip"], back=self.k.get("lean", 23.0)))
        self.rear()
        if self.k.get("wall") is not None:
            self.partition()
        if self.k.get("wall") is None or self.k.get("open"):
            self.quarters()

    # ---- finishing

    def finish(self):
        fin = Final()
        for s in self.shell:
            n, tv, tl, tf, fn = corners(s, 38, False)
            near = np.array([self.skin.near(p)[1] for p in s.v])
            loop = 0
            for i, q in enumerate(s.f):
                m = near[list(q)]
                a = float(fn[i] @ m.mean(0))
                if abs(a) > 0.80:
                    n[loop:loop + len(q)] = m * np.sign(a)
                loop += len(q)
            fin.put(s, n, tv, tl, tf)
        self.feet()
        s = stack_up([p for p in self.parts if len(p.f)])
        n, tv, tl, tf, _ = corners(s)
        fin.put(s, n, tv, tl, tf)
        for g, uv in self.screens:
            n, tv, tl, tf, _ = corners(g, 60, False)
            fin.put(g, n, tv, tl, tf, None)
            fin.uv[-1] = uv[tv].astype(float)
        fin.join()
        k = self.k
        ex, ey, ez = k["eye"]
        eyes = [(ex + a, ey + b, ez + c) for a, b, c in ((0, 0, 0), (12, -9, 5), (-6, 8, 6), (8, 0, -7), (0, -20, 3), (15, 10, 9))]
        foot = curve(*[(y, self.pane(y, self.sill_front(y)) - 3) for y in np.linspace(0, self.got["W"] / 2 - 12, 9)])
        ext = through_windows(self.got, self.skin, fin, eyes, lambda y: foot(np.abs(y)), self.bonnet())
        print("HV %s: inside %d triangles, outside through the glass %d" % (self.name, len(fin.t), len(ext.t)))
        return fin, ext

    def feet(self):
        """The plates the arms of the door mirrors stand on."""
        self.got["feet"] = []
        self.got["bare"] = bool(self.k.get("big"))          # no bonnet to be seen from up there: only wipers and mirrors
        if self.name == "Truck":
            self.add(tube([(353, 112, 148), (350, 100, 142), (347, self.wall(347, 137) - 1, 137)], 1.08, "gloss", 8), both=True)
        for x, z, a, b in FEET.get(self.name, ()):
            p, n = self.spot(SIDE, x, z)
            if p is not None:
                self.got["feet"].append((x, z, abs(float(p[1])), a, b))
                self.add(plate_on(oval(a, b, 0.72, 40), facing(tuple(p - n * 0.8), tuple(n)), 1.5, "gloss", None, 0.35), both=True)

    def bonnet(self):
        """How far the bonnet is lifted so that its far edge shows above the foot of the windscreen: the ground plan stays, only the driver's
        view gains the edge that a real car's wings and creases give."""
        ex, _, ez = self.k["eye"]
        z0 = self.sill_front(0) + 0.6
        x0 = self.pane(0, z0)
        if not self.k.get("show", 2.4):
            return lambda v: np.zeros(len(v))
        line = (z0 - ez) / (x0 - ex) + math.tan(math.radians(self.k.get("show", 2.4)))
        xs = np.arange(x0 + 8, self.got["size"][0] / 2 - 12, 4.0)
        top = np.array([self.skin.ray((x, 0, 900), (0, 0, -1))[0][2] for x in xs])
        ramp = lambda x: np.clip((x - x0 - 2) / 55, 0, 1) ** 1.2
        L = min(max(0.0, float(min((ez + line * (x - ex) - z) / max(ramp(x), 0.05) for x, z in zip(xs, top) if x > x0 + 30))), 15.0)
        print("HV %s: bonnet lifted by %.1f cm" % (self.name, L))

        def lift(v):
            wing = 1 + 0.30 * np.exp(-((np.abs(v[:, 1]) - 60) / 13) ** 2) - 0.12 * np.exp(-(v[:, 1] / 30) ** 2)
            body = (np.abs(v[:, 1]) < self.got["W"] / 2 + 2) & (v[:, 0] > x0 - 25)
            return np.where(body, L * ramp(v[:, 0]) * wing, 0.0)
        return lift

    def glass(self):
        """The windscreen as a thin sheet: map = metres on it (across, up), red = how near the edge is (1 at the frame, 0 from 14 cm on)."""
        o = dense(np.asarray(self.front, float), True, 3.0)
        c = (o.max(0) + o.min(0)) / 2
        q = np.roll(o, -1, 0) - o

        def edge(p):
            t = np.clip(np.sum((p - o) * q, axis=1) / np.maximum(np.sum(q * q, axis=1), 1e-9), 0, 1)
            return float(np.linalg.norm(o + q * t[:, None] - p, axis=1).min())
        flat = [c + (p - c) * k for k in (1.0, 0.965, 0.92, 0.85, 0.74, 0.58, 0.38, 0.18) for p in o] + [c]
        n, v, red = len(o), [], []
        for p in flat:
            at, up = self.spot(FRONT, *p)
            v.append(at - up * 0.7)
            red.append(max(0.0, 1 - edge(p) / 14))
        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(7) for j in range(n)] + [(7 * n + j, 7 * n + (j + 1) % n, 8 * n) for j in range(n)]
        me = bpy.data.meshes.new("glass")
        me.from_pydata([tuple(a) for a in v], [], f)
        me.materials.append(bpy.data.materials.get("M_CabGlass") or bpy.data.materials.new("M_CabGlass"))
        at = np.array([l.vertex_index for l in me.loops])
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", (np.array(flat)[at] / 100).astype(np.float32).ravel())
        r = np.array(red, np.float32)[at]
        me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.column_stack((r, r * 0, r * 0, r * 0 + 1)).ravel())
        me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
        me.update()
        return me

    def sill_front(self, y):
        o = self.front
        q = np.vstack((o, o[:1]))
        z = [a[1] + (b[1] - a[1]) * (y - a[0]) / (b[0] - a[0]) for a, b in zip(q, q[1:]) if (a[0] - y) * (b[0] - y) <= 0 and abs(a[0] - b[0]) > 1e-6]
        return min(z) if z else o[:, 1].min() + 4


class BusCab(Cab):
    """The driver's place of the bus, the entrance beside it, and the room behind."""

    def __init__(self, name):
        super().__init__(name)
        k = self.k
        # Door leaves count as windows; the route sign takes the top of the windscreen.
        for a, b in ((573, 477), (-58, -172)):
            c = (a + b) / 2
            for u, w in ((a - 6, c + 3.4), (c - 3.4, b + 6)):
                self.got["windows"].append(("side", shape([(u, 50, 6), (u - (3 if u > 560 else 0), 244, 6), (w, 244, 6), (w, 50, 6)]), [], -1))
        for i, (kind, o, pillars, both) in enumerate(self.got["windows"]):
            if kind == "front":
                o = np.column_stack((o[:, 0], np.minimum(o[:, 1], 244)))
                self.front = o = np.asarray(o)[np.linalg.norm(o - np.roll(o, 1, 0), axis=1) > 0.05]
                self.got["windows"][i] = (kind, o, pillars, both)
        self.ceiling = 262.0

    def sheet(self, pts, x0, x1, look, step=30.0, thick=1.6):
        """A panel whose section (y, z) runs along the bus."""
        p = np.asarray(pts, float)
        q = p + sides(p, False) * thick
        ring = np.vstack((p, q[::-1]))
        return Loft([np.column_stack((np.full(len(ring), x), ring)) for x in np.linspace(x0, x1, max(2, int(abs(x1 - x0) / step)))]).shape(look)

    def build(self):
        k, low = self.k, self.k["floor"]
        self.lining()
        # The corner posts, from the driver's window round to the windscreen.
        rows = []
        for z in np.linspace(low, 246, 16):
            yb = max(abs(q) for a, b in zip(self.front, np.roll(self.front, 1, 0)) for q in (a[0], b[0]))
            p1, n1 = self.skin.ray((573.6, 400, z), (0, -1, 0))
            p2, n2 = self.skin.ray((2000, yb + 0.6, z), (-1, 0, 0))
            if p1 is None or p2 is None:
                continue
            a_, b_ = p1 - n1 * 4.6, p2 - n2 * 4.4
            c_ = p1 - n1 * 0.9, p2 - n2 * 0.9
            rows.append([(q[0], q[1], z) for q in steady([(a_[0], a_[1], 0.6), (b_[0] - 1.5, a_[1] - 0.4, 3.0), (b_[0], b_[1] - 0.6, 0.8), (c_[1][0], c_[1][1] - 0.6, 0), (c_[0][0], c_[0][1], 0)], 0, 6)])
        self.add(Loft(rows).shape("soft"), both=True)
        ey = k["eye"][1]
        T, B, D1, D0 = self.T, self.B, self.D1, self.D0
        a, b = ey + 45, ey - 46             # the ends of the dashboard
        # ---- dashboard: a shell round the driver
        rows = []
        for y in self.across(a, b, 2.0):
            x, xw = self.face(y) + 2.4, self.pane(y, T - 8) - 5.5
            t = np.linspace(0, 1, 9)
            top = np.column_stack((x + (xw - x) * t, np.full(9, y), T - 1.6 + 0.8 * np.sin(np.minimum(t * 1.5, 1) * math.pi) - 3.5 * t * t))
            rows.append(np.vstack(([(x - 0.9, y, T - 9), (x - 0.9, y, T - 2.4), (x - 0.5, y, T - 1.85)], top, [(xw, y, T - 12)])))
        shelf = Loft(rows)
        self.add(shelf.shape("soft"))
        self.display(a - 7, b + 7, back=16)
        ends = a, b
        self.add(self.band(rounded([(-6, B + 1), (-1.2, B + 1), (-1.2, D1), (-6, D1)], 0.2, 2), "dark", *ends).shape("dark"))
        for z in (B - 1.1, B - 2.4):
            self.add(self.band(rounded([(-5.0, z - 0.10), (0.1, z - 0.32), (0.25, z - 0.10), (0.1, z + 0.12), (-5.0, z + 0.18)], 0.08, 2), "hard", *ends).shape("hard"))
        self.add(self.band(rounded([(-4, D1), (1.8, D1 - 0.05, 0.6), (2.6, D0 + 0.8, 0.9), (1.9, D0, 0.3), (-4, D0)], 0.1, 4), "decor", *ends).shape("decor"))
        self.add(self.band(rounded([(-3, D0 - 0.75), (0.55, D0 - 0.75), (0.65, D0 - 0.05), (-3, D0 - 0.05)], 0.1, 2), "glow", *ends).shape("glow"))
        P0 = D0 - 0.9
        self.add(self.band(rounded([(-5, P0), (2.2, P0, 0.8), (3.4, P0 - 4, 2.5), (2.4, P0 - 12, 3), (-9, P0 - 34, 6), (-16, P0 - 40), (-16, P0)], 0.4, 6), "soft", *ends).shape("soft"))
        # Switch banks to the left and right of the wheel: rockers with lit marks.
        for y0, n in ((ey + 34, 4), (ey - 23, 4)):
            for i in range(n):
                for r in range(2):
                    y = y0 - i * 3.1
                    m = facing((self.face(y) - 3.1 + r * 0.25, y, P0 - 2.6 - r * 3.4), (-0.96, 0.0, 0.27))
                    self.add(plate_on(rect(2.7, 3.0, 0.4), m, 0.5, "gloss", None, 0.12))
                    self.add(marks(("bars", "dot", "window", "plus", "left", "right", "minus", "dot")[(i + r * n) % 8], m, 0.5, 0.75))
        end = np.array([(self.face(b) - 2.0, P0 - 20), (self.face(b) - 2.4, B), (self.face(b) + 2, T - 2.0), (self.pane(b, T - 8) - 9, T - 7.5), (self.pane(b, T - 8) - 9, low + 20), (self.face(b) + 8, low + 20)])
        for y in (a, b):
            self.add(prism(rounded(end, 3, 5), "soft", y - 1.2, y + 1.2, SIDE))
        # Platform, pedals, mat.
        x0, x1 = 462.0, 598.0
        z = low + 20
        self.add(prism(rounded([(x0, 120), (x1 - 6, 114), (x1 - 2, b - 4), (x0, b - 4)], 5), "rubber", low, z, TOP))
        self.add(self.nosing((x1 - 10, b - 4.2, z), (x0, b - 4.2, z)))
        k["floor"] = z
        self.pedals(z)
        self.column()
        # ---- the driver's seat and its cabin
        self.add(self.seat(k["seat"], ey, k["hip"], 25.0, 14.0, True, 1.0, 66.0))
        self.add(box((k["seat"] - 2, ey, (k["hip"] - 18 + z) / 2), (32, 30, k["hip"] - 18 - z), "soft", 3))
        k["floor"] = low
        post = lambda x, y, z0, z1, r=1.7: self.add(tube([(x, y, z0), (x, y, z1)], r, "satin", 16))
        g = b - 6                                         # the cabin's wall towards the aisle
        self.add(plate_on(rect(64, 72, 6), facing((505, g + 1.2, z + 37), (0, -1, 0)), 2.6, "hard", None, 0.5), plate_on(rect(56, 62, 5), facing((505, g + 1.0, z + 37), (0, 1, 0)), 1.6, "hide2", None, 0.6))
        self.add(tube([(p[0], g, p[1]) for p in steady([(539, z, 0), (539, 164, 14), (464, 164, 14), (464, z, 0)], 0, 10)], 1.6, "satin", 16))
        self.add(prism(rounded([(120, low), (120, 142), (g, 142), (g, low)], 3), "hard", 461, 464.5, ((0, 1, 0), (0, 0, 1), (1, 0, 0))))
        self.add(tube([(462.7, g, 142), (462.7, g, self.ceiling)], 1.7, "satin", 16), tube([(462.7, 118, 218), (462.7, g, 218)], 1.3, "satin", 14))
        # The fare post at the entrance.
        fx, fy = 566.0, 4.0
        self.add(box((fx, fy, low + 50), (17, 21, 100), "hard", 3, 3), box((fx - 3, fy, low + 103), (24, 26, 9), "soft", 2.5, 3))
        m = Matrix.Translation((fx - 2, fy - 2, low + 108)) @ euler(z=-90) @ euler(x=24)
        self.add(plate_on(rect(20, 17, 1.6), m, 2.2, "gloss", "satin", 0.25), marks("right", m, 2.2, 5.0), ring_plate(rounded(oval(5.6, 5.6, 1.0, 40), 0.1, 1), 0.5, m, 2.25, "glow"))
        # ---- under the windscreen and at the kerb
        w = 118
        rows = []
        for y in self.across(b + 2, -w, 6):
            x = self.pane(y, 124) - 4.5
            rows.append([(x, y, low), (x - 11, y, low), (x - 11, y, 113), (x - 9.5, y, 116.6), (x - 6, y, 118), (x, y, 118.5)])
        self.add(Loft(rows).shape("soft"))
        self.add(prism(rounded([(x1 + 2, 122), (x1 + 2, -122), (-604, -122), (-604, 122)], 1), "rubber", low - 3, low, TOP))
        for x in (478, 572):
            self.add(tube(flow_3d([(x, -113, low + 4), (x, -112, low + 60), (x, -108, 150), (x, -110, 236)], 5), 1.6, "satin", 16))
        self.add(self.nosing((575, -119, low), (475, -119, low)), self.nosing((-60, -119, low), (-170, -119, low)))
        # ---- roof: a flat middle, coves with lamps, panels over the windows
        c = self.ceiling
        for s_ in (1, -1):
            side_ = [(s_ * 122, 247), (s_ * 119, 249), (s_ * 103, 261), (s_ * 97, c)]
            self.add(self.sheet(side_ if s_ > 0 else side_[::-1], 566, -600, "hard"))
            self.add(self.sheet([(s_ * 97, c - 0.2), (s_ * 84, c - 0.2)][::s_], 560, -596, "lens", thick=0.8))
            self.add(tube([(456, s_ * 58, 222), (-560, s_ * 58, 222)], 1.6, "satin", 14))
            for x in np.arange(440, -580, -156):
                self.add(tube([(x, s_ * 58, 222), (x, s_ * 58, c)], 1.3, "satin", 12))
            for x in np.arange(416, -580, -156):
                post(float(x), s_ * 34, low, c)
        self.add(self.sheet([(84, c + 0.4), (-84, c + 0.4)], 566, -600, "knit"))
        self.add(prism(np.array([(566, 245), (566, c + 4), (569, c + 4), (569, 245)], float), "hard", -119, 119, SIDE))         # back of the route sign
        for y in (-60, 0, 60):
            self.add(plate_on(rect(54, 13, 2), facing((566, y, 254), (-1, 0, 0)), 0.5, "soft", None, 0.15))
        # The driver's blind, and the mirror that shows the room.
        self.add(tube([(574, 112, 238), (574, 30, 238)], 2.2, "soft", 18), Loft([[(574.8, 111, q), (575.0, 111, q), (575.0, 31, q), (574.8, 31, q)] for q in (238, 226)]).shape("mesh"), box((574.9, 71, 225.6), (1.0, 80.5, 1.4), "soft", 0.4))
        eye = Vector(k["eye"])
        at = Vector((562, 8, 236))
        v = ((eye - at).normalized() + Vector((-1, 0, -0.12)).normalized()).normalized()
        m = facing(tuple(at), tuple(v))
        o = oval(17, 8, 0.6, 56)
        lay = lambda q, zz: np.column_stack((o * q, np.full(56, zz)))
        self.add(Loft([lay(0.6, -2.4), lay(0.93, -1.8), lay(1.0, -0.4), lay(1.0, 0.3), lay(0.97, 0.5)]).shape("gloss").turned(m), Loft([lay(0.95, 0.35), lay(0.95, 0.55), lay(0.94, 0.58)]).shape("mirror", True, "mirror").turned(m))
        self.add(tube([tuple(at + v * -1.8), tuple(at + Vector((4, 0, 6))), (567, 8, 250)], 1.0, "gloss", 12))
        self.room()

    def nosing(self, a, b):
        """A ribbed bright edge along a step."""
        P = np.linspace(a, b, 12)
        return Loft([[(p[0], p[1] + y, p[2] + z) for y, z in ((-0.9, -3), (-0.9, 0.25), (-0.5, 0.45), (3.4, 0.45), (3.8, 0.1), (3.8, -3))] for p in P]).shape("satin")

    def room(self):
        """Seats for the passengers: a moulded shell with a cloth pad."""
        low = self.k["floor"]
        rows = []
        for v, d, w, look in ((0, 0, 0.93, 0), (2, 2.4, 1, 0), (24, 3.0, 1, 0), (44, 0.4, 1, 0), (47, -0.4, 0.97, 0)):      # along the cushion, then up the back
            rows.append((np.array((44.0 - v, 0, 45 - d * 0.3)), np.array((0, 0, 1.0)), w))
        for v, w in ((4, 1), (14, 1), (30, 0.99), (48, 0.94), (56, 0.86), (59, 0.70)):
            rows.append((np.array((-3.5 - 0.20 * v, 0, 45 + v)), np.array((0.98, 0, 0.2)), w))
        half_ = 21.0
        shell_ = []
        for c, n, w in rows:
            u = np.linspace(-1, 1, 13)
            f = [c + np.array((0, q * half_ * w, 0)) + n * (1.0 + 2.2 * abs(q) ** 3) for q in u]
            shell_.append(f + [c + np.array((0, q * half_ * w, 0)) + n * (-1.6 + 1.6 * abs(q) ** 3) for q in u[::-1]])
        one = Loft(shell_).shape("hard")
        pads = pillow(Matrix.Translation((22, 0, 46.3)), 18.5, 18.0, 2.2, "perf", 0.4, 0.5, 40) + pillow(facing((-7.4, 0, 72), (0.98, 0, 0.2)), 17.5, 21, 2.2, "perf", 0.42, 0.5, 40)
        one = one + pads + tube(flow_3d([(-15, -17, 95), (-16.5, -15, 104), (-16.5, 0, 106), (-16.5, 15, 104), (-15, 17, 95)], 4), 1.3, "satin", 10)
        frame = box((20, 0, 40), (30, 80, 4), "dark", 1) + box((18, -16, 20), (8, 6, 40), "satin", 1)
        for x in self.got["cabin"]["seats"][1:]:
            for s in (1, -1):
                if s < 0 and -190 < x < -30:            # the rear door
                    continue
                y = s * 90
                self.add((one.moved(0, 22, 0) + one.moved(0, -22, 0) + (frame if s > 0 else frame.turned(Matrix.Diagonal((1, -1, 1, 1))))).moved(x - 22, y, low))
        for s in (1, -1):                               # wheel boxes
            for x in (338, -268):
                self.add(box((x, s * 96, low + 16), (120, 52, 34), "hard", 5, 3))


def ring_plate(o, wide, m, thick, look):
    """A raised rim along an outline."""
    s = ribbon(np.asarray(o), wide, look, 0, thick, ((1, 0, 0), (0, 1, 0), (0, 0, 1)), True)
    return s.turned(m)


def flow_3d(pts, n=6):
    """A smooth 3D curve through points."""
    p = [np.array(q, float) for q in pts]
    out = []
    for i in range(len(p) - 1):
        b, c = p[i], p[i + 1]
        a, d = p[i - 1] if i else 2 * b - c, p[i + 2] if i + 2 < len(p) else 2 * c - b
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out + [tuple(p[-1])]


# ---------------------------------------------------------------- steering wheels: axis along +X (away from the driver), rim in the plane x = 0

def rim(R, flat_top, flat_low, thick, n=192, m=22, grip=0.22):
    """A leather rim: rings round the wheel."""
    def reach(t):
        c = math.cos(t)
        cap = flat_top / max(c, 1e-3) if c > 0 else flat_low / max(-c, 1e-3)
        return (R ** -16 + cap ** -16) ** (-1 / 16)
    P = np.array([(0, -reach(t) * math.sin(t), reach(t) * math.cos(t)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)])
    T = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    O = np.cross(T, np.array((1.0, 0, 0)))
    O *= np.sign(np.sum(O * P, axis=1, keepdims=True))
    rows = []
    for i in range(n):
        t = 2 * math.pi * i / n
        a = abs((t + math.pi) % (2 * math.pi) - math.pi)
        fat = 1 + grip * math.exp(-((a - math.radians(62)) / 0.22) ** 2) * 0.6 + 0.10 * math.exp(-((a - math.radians(95)) / 0.35) ** 2)
        ring = []
        for j in range(m):
            q = 2 * math.pi * j / m
            c, s = math.cos(q), math.sin(q)            # c outwards, s towards the driver
            w = thick * (1.10 if c > 0 else 1.10 * fat)
            notch = 0.10 if j == m // 2 else 0.0      # the seam on the inside
            ring.append(P[i] + O[i] * (c * w + notch) + np.array((-1.0, 0, 0)) * s * thick * 0.96 * (0.5 + 0.5 * fat))
        rows.append(ring)
    return rows, P, O


def closed_loft(rows, look):
    r = np.asarray(rows, float)
    n, m, _ = r.shape
    f = [(i * m + j, i * m + (j + 1) % m, (i + 1) % n * m + (j + 1) % m, (i + 1) % n * m + j) for i in range(n) for j in range(m)]
    looks = [look(i, j) for i in range(n) for j in range(m)] if callable(look) else look
    return Shape(r.reshape(-1, 3), f, looks).outward()


def wheel_car():
    out = []
    R, thick, n, m = 17.6, 1.48, 192, 22
    rows, P, O = rim(R, R * 0.945, R * 0.845, thick, n, m)
    ang = lambda i: abs((2 * math.pi * i / n + math.pi) % (2 * math.pi) - math.pi)
    breaks = [i for i in range(n) if min(abs(ang(i) - math.radians(q)) for q in (38, 128)) < math.pi / n * 1.01]
    for i in breaks:
        c = P[i]
        rows[i] = [c + (np.array(p) - c) * 0.955 for p in rows[i]]
    top = lambda i, j: "hide2" if math.radians(38) < ang(i) < math.radians(128) else "hide"
    out.append(closed_loft(rows, top))
    # Seam on the inner side, two rows of thread.
    inner = np.array([r[m // 2] for r in rows])
    N = unit(-O)
    for off in (-0.34, 0.34):
        for a, b in ((0, n // 2 + 1), (n // 2, n + 1)):
            idx = np.arange(a, b) % n
            out.append(stitches(inner[idx] + np.array((off, 0, 0)) + N[idx] * -0.03, N[idx], 0.66, 0.66, 0.06))
    # Hub: a padded shield, a dark gap, the frame behind.
    def shield(s, x, grow_=0.0):
        a = np.linspace(0, 2 * math.pi, 72, endpoint=False)
        y = 8.3 * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.62
        z = 5.9 * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** 0.66 - 0.6
        y = y * (1 - 0.13 * np.clip(-(z + 1) / 5, 0, 1))
        k = 5.6 * (1 - s) - grow_
        yy = np.sign(y) * np.maximum(np.abs(y) - k, 0.03)
        zz = -0.6 + np.sign(z + 0.6) * np.maximum(np.abs(z + 0.6) - k, 0.02)
        return np.column_stack((np.full(72, x), yy, zz))
    pad = Loft([shield(0.96, 5.0), shield(1.0, 3.4), shield(0.99, 2.75), shield(0.95, 2.35), shield(0.86, 2.05), shield(0.6, 1.72), shield(0.3, 1.58), shield(0.02, 1.55)])
    out.append(pad.shape("hide"))
    ring = pad.r[4]
    w = np.vstack((ring, ring[:1]))
    nn = unit(ring - np.array((7, 0, -0.6)))
    out.append(stitches(w, np.vstack((nn, nn[:1])), 0.62, 0.68, 0.05))
    out.append(Loft([shield(1, 5.4, 0.55), shield(1, 3.9, 0.55), shield(1, 3.6, 0.35)]).shape("dark"))
    for y in (-1.35, 1.35):                           # a plain mark: two bars
        out.append(box((1.52, y, -0.2), (0.16, 2.1, 0.34), "satin", 0.08))
    # Side spokes: a metal blade with a black pod of switches let into it.
    for s in (1, -1):
        rows = []
        for t in np.linspace(0, 1, 14):
            y = 7.0 + (R - 1.2 - 7.0) * t
            h = 3.9 - 1.5 * t + 0.6 * t * t
            x = 3.3 - 2.6 * t ** 1.4
            zc = -0.2 - 0.5 * t
            rows.append([(x + a, s * y, zc + b) for a, b in rounded([(-0.55, -h, 0.5), (-0.55, h, 0.5), (0.9, h - 0.4, 0.5), (0.9, -h + 0.4, 0.5)], 0.3, 3)])
        out.append(Loft(rows).shape("satin"))
        c = Matrix(((0, 0, -1, 2.05), (-1, 0, 0, s * 11.0), (0, 1, 0, -0.35), (0, 0, 0, 1)))      # local x to the driver's right, y up, z towards him
        c = Matrix.Translation((0, 0, 0)) @ c @ euler(y=s * 15)
        o = shape([(-3.3, 2.9, 1.0), (0, 3.0), (3.4, 2.5, 1.0), (3.3, -2.3, 1.0), (0, -2.9), (-3.3, -2.9, 1.0)] if s < 0 else [(-3.4, 2.5, 1.0), (0, 3.0), (3.3, 2.9, 1.0), (3.3, -2.9, 1.0), (0, -2.9), (-3.3, -2.3, 1.0)])
        out.append(plate_on(o, c, 0.62, "gloss", "gloss", 0.18))
        for (a, b), k in (((-1.95, 0.05), "left"), ((1.95, 0.05), "right"), ((0, 1.95), "plus"), ((0, -1.85), "minus")):
            out.append(plate_on(rect(1.5, 1.35, 0.35), c @ Matrix.Translation((a, b, 0.60)), 0.16, "gloss", None, 0.07))
            out.append(marks(k, c @ Matrix.Translation((a, b, 0.76)), 0.0, 0.55))
        roller = lathe([(0, 0.62), (0.52, 0.62), (0.60, 0.5), (0.60, -0.5), (0.52, -0.62), (0, -0.62)], "satin", 28)
        out.append(roller.turned(c @ Matrix.Translation((0, 0.05, 0.55)) @ euler(y=90)))
        for q in np.linspace(-0.4, 0.4, 5):
            out.append(lathe([(0.61, 0.05), (0.645, 0), (0.61, -0.05)], "dark", 28, True).turned(c @ Matrix.Translation((q, 0.05, 0.55)) @ euler(y=90)))
        # Paddle behind the rim.
        o = shape([(-1.0, -4.2, 0.8), (1.2, -3.8, 0.8), (2.0, 0), (1.6, 4.4, 1.0), (-0.6, 4.8, 0.9), (-1.2, 0)])
        o = o if s < 0 else o * np.array((-1, 1))
        b = Matrix(((0, 0, -1, 4.6), (-1, 0, 0, s * 12.6), (0, 1, 0, 3.2), (0, 0, 0, 1))) @ euler(y=-s * 10)
        out.append(plate_on(o, b, 0.35, "satin", None, 0.1))
    # Lower spoke: two prongs.
    for s in (1, -1):
        rows = []
        for t in np.linspace(0, 1, 12):
            z = -5.4 - (R * 0.845 - 1.0 - 5.4) * t
            y = s * (3.6 + 1.6 * t)
            x = 3.4 - 3.0 * t ** 1.5
            rows.append([(x + a, y + b, z) for a, b in rounded([(-0.5, -1.0, 0.35), (-0.5, 1.0, 0.35), (0.8, 0.8, 0.35), (0.8, -0.8, 0.35)], 0.3, 3)])
        out.append(Loft(rows).shape("satin"))
    out.append(lathe([(5.2, 0), (5.2, 3), (4.0, 5.2), (0, 5.2)], "dark", 40).turned(Matrix.Translation((3.9, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y")).outward())
    return stack_up(out)


def wheel_big():
    out = []
    R, thick, n, m = 22.4, 1.42, 208, 22
    rows, P, O = rim(R, R * 1.4, R * 1.4, thick, n, m, 0.10)
    out.append(closed_loft(rows, "hide"))
    inner = np.array([r[m // 2] for r in rows])
    N = unit(-O)
    for off in (-0.32, 0.32):
        for a, b in ((0, n // 2 + 1), (n // 2, n + 1)):
            idx = np.arange(a, b) % n
            out.append(stitches(inner[idx] + np.array((off, 0, 0)) + N[idx] * -0.03, N[idx], 0.72, 0.66, 0.06))
    turn = Matrix.Rotation(math.radians(-90), 4, "Y")          # lathe's height towards the driver
    out.append(lathe([(0, -1.7), (3.2, -1.75), (6.2, -2.0), (7.6, -2.5), (8.0, -3.1), (8.05, -5.4), (7.4, -6.6), (0, -6.6)], "hide", 72).turned(turn))
    ring = [(-(-2.35), 7.15 * math.sin(a), 7.15 * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 73)]
    out.append(stitches(np.array(ring), unit(np.array(ring) - np.array((9, 0, 0))), 0.66, 0.66, 0.055))
    out.append(lathe([(8.25, -3.6), (8.45, -3.8), (8.45, -5.2), (8.05, -5.4)], "satin", 72, True).turned(turn))
    for y in (-1.6, 1.6):
        out.append(box((1.64, y, 0), (0.16, 2.5, 0.40), "satin", 0.08))
    for a0 in (62, 118, -62, -118):                             # four spokes in two pairs
        t0 = math.radians(a0)
        rows = []
        for t in np.linspace(0, 1, 12):
            r = 7.4 + (R - 0.9 - 7.4) * t
            x = 4.2 - 3.7 * t ** 1.3
            w = 2.3 - 0.9 * t + 0.4 * t * t
            c = np.array((x, -r * math.sin(t0), r * math.cos(t0)))
            side_ = np.array((0, math.cos(t0), math.sin(t0)))
            rows.append([c + side_ * b + np.array((a, 0, 0)) for a, b in rounded([(-0.55, -w, 0.45), (-0.55, w, 0.45), (0.85, w - 0.3, 0.45), (0.85, -w + 0.3, 0.45)], 0.3, 3)])
        out.append(Loft(rows).shape("satin"))
    for s in (1, -1):                                           # switches between the pairs
        c = Matrix(((0, 0, -1, 3.0), (-1, 0, 0, s * 11.4), (0, 1, 0, 0), (0, 0, 0, 1))) @ euler(y=s * 14)
        out.append(plate_on(rect(6.0, 6.4, 1.2), c @ Matrix.Translation((0, 0, -0.5)), 0.95, "gloss", "soft", 0.2))
        for (a, b), k in (((-1.5, 0), "left"), ((1.5, 0), "right"), ((0, 2.0), "plus"), ((0, -2.0), "minus")):
            out.append(plate_on(rect(1.6, 1.5, 0.35), c @ Matrix.Translation((a, b, 0.44)), 0.16, "gloss", None, 0.07))
            out.append(marks(k, c @ Matrix.Translation((a, b, 0.60)), 0.0, 0.6))
    out.append(lathe([(0, -6.2), (6.4, -6.2), (6.2, -8.5), (4.4, -10), (0, -10)], "dark", 48).turned(turn))
    return stack_up(out)


# ---------------------------------------------------------------- shade, mesh, pictures

def daylight(fin, rays=48, reach=420.0):
    """How much of the open each corner sees, 0..1: rays that leave through a window. Returned per triangle corner."""
    return seen_from(fin, rays, reach, True)


def seen_from(fin, rays, reach, plain, body=None):
    """Per corner: how much open sky a point sees (plain), or how free the next few centimetres are. body: the same shape in short triangles;
    the long slivers of the lean mesh make the search three times slower."""
    body = body or fin
    tree = BVHTree.FromPolygons([tuple(p) for p in body.v], [tuple(q) for q in body.t])
    i = np.arange(rays) + 0.5                              # an even fan of directions
    z, a = 1 - 2 * i / rays, i * math.pi * (3 - math.sqrt(5))
    d = np.column_stack((np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z))
    v, t = fin.v, fin.t
    inside = v[t].mean(1, keepdims=True) - v[t]
    far = np.linalg.norm(inside, axis=2, keepdims=True)
    P = (v[t] + inside / np.maximum(far, 1e-6) * np.clip((far - 1.5) * 0.3, 0, 3)).reshape(-1, 3)
    N = fin.n.reshape(-1, 3)
    # Points that lie together share their rays: every 1.6 cm for the sky, every 3 mm for the corners (and stitches with their neighbours).
    key = np.round(np.hstack((P * (0.62 if plain else 3.3), N * (1.6 if plain else 2.2)))).astype(np.int64)
    key = (key - key.min(0)) @ np.cumprod(np.concatenate(([1], (key.max(0) - key.min(0) + 1)[:-1]))).astype(np.int64)
    _, back = np.unique(key, return_inverse=True)
    back = back.ravel()
    many = np.bincount(back).astype(float)
    mean = lambda q: np.column_stack([np.bincount(back, q[:, k]) / many for k in range(3)])
    n = mean(N)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    first = np.unique(back, return_index=True)[1]
    o = P[first] + n * (0.7 if plain else 0.12)
    val, cast = np.empty(len(first)), tree.ray_cast
    for k0 in range(0, len(first), 4000):
        w = d[None] + n[k0:k0 + 4000, None]
        w = (w / np.maximum(np.linalg.norm(w, axis=2, keepdims=True), 1e-6)).tolist()
        for k, (at, fan) in enumerate(zip(o[k0:k0 + 4000].tolist(), w)):
            hits = [cast(at, q, reach)[3] for q in fan]
            val[k0 + k] = sum(1.0 if h is None else 0.0 if plain else (h / reach) ** 0.8 * 0.9 for h in hits) / rays
    print("HV shade: %d points of %d corners" % (len(first), len(back)))
    # Each corner looked from a point a little inside its own triangle. Triangles that meet smoothly must agree, else every facet shows: their mean.
    key = t.ravel().astype(np.int64) * 343 + (np.round(N * 3).astype(np.int64) + 3) @ np.array((1, 7, 49))
    _, one = np.unique(key, return_inverse=True)
    one = one.ravel()
    return (np.bincount(one, val[back]) / np.bincount(one))[one].reshape(-1, 3)


def cab_mesh(name, fin, day=None, shade=None, slots=True):
    me = bpy.data.meshes.new(name)
    used = np.unique(fin.t)
    remap = np.full(len(fin.v), -1)
    remap[used] = np.arange(len(used))
    t, v = remap[fin.t], fin.v[used]
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(len(t) * 3)
    me.loops.foreach_set("vertex_index", t.ravel())
    me.polygons.add(len(t))
    me.polygons.foreach_set("loop_start", np.arange(len(t)) * 3)
    looks = [LOOK[q] for q in NAMES]
    for s in SLOTS if slots else NAMES:
        me.materials.append((bpy.data.materials.get(s) or bpy.data.materials.new(s)) if slots else preview(s))
    me.polygons.foreach_set("material_index", np.array([l[0] for l in looks])[fin.m] if slots else fin.m)
    me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    P = v[t]
    ax = np.argmax(np.abs(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])), axis=1)
    mid = v.mean(0)
    pick = np.array(((1, 2), (0, 2), (0, 1)))[ax]
    flat = np.take_along_axis(P - mid, np.repeat(pick[:, None, :], 3, 1), 2) / 100
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.where(np.isnan(fin.uv), flat, fin.uv).astype(np.float32).ravel())
    col = np.ones((len(t), 3, 4), np.float32)
    col[..., 0] = np.array([l[1] for l in looks])[fin.m][:, None]
    col[..., 1] = np.array([l[2] for l in looks])[fin.m][:, None]
    col[..., 2] = 1 if day is None else day
    col[..., 3] = 1 if shade is None else shade
    me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER").data.foreach_set("color", col.ravel())
    me.update(calc_edges=True)
    me.normals_split_custom_set([tuple(q) for q in fin.n.reshape(-1, 3)])
    return me


def split_long(f, eye, size=6.0, wide=1.4, rounds=7):
    """Halves the edges longer than size (longer ones pass where the eye is far, down a bus), on both of their sides: the baked shade lives in the corners and would draw long triangles.
    Edges with only slivers beside them (a face less than wide centimetres high) stay: nobody sees the shade of a hair, and they are most of the mesh."""
    v, t, m, at = f.v, f.t, f.m, np.concatenate((f.n, f.uv), axis=2)
    for _ in range(rounds):
        a, b = t, np.roll(t, -1, 1)
        long = np.linalg.norm(v[a] - v[b], axis=2)
        area = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
        far = long > np.maximum(size, 0.06 * np.linalg.norm((v[a] + v[b]) / 2 - np.array(eye, float), axis=2))
        name, which = np.unique((np.minimum(a, b).astype(np.int64) * len(v) + np.maximum(a, b))[far], return_inverse=True)
        broad = np.zeros(len(name))
        np.maximum.at(broad, which.ravel(), (area[:, None] / np.maximum(long, 1e-6))[far])
        far[far] = broad[which.ravel()] > wide
        hit = far.any(1)
        if not hit.any():
            break
        far, a, b = far[hit], a[hit], b[hit]
        key = np.minimum(a, b).astype(np.int64) * len(v) + np.maximum(a, b)
        one, back = np.unique(key[far], return_inverse=True)
        middle = np.zeros(far.shape, int)
        middle[far] = len(v) + back.ravel()
        v = np.vstack((v, (v[one // len(v)] + v[one % len(v)]) / 2))
        c = at[hit]
        six = np.concatenate((a, middle), axis=1), np.concatenate((c, (c + np.roll(c, -1, 1)) / 2), axis=1)      # corners 0 1 2, middles of 01 12 20
        out = [(t[~hit], at[~hit], m[~hit])]
        many = far.sum(1)
        for n, plan in ((3, ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5))), (2, ((3, 1, 4), (0, 3, 4), (0, 4, 2))), (1, ((0, 3, 2), (3, 1, 2)))):
            k = np.flatnonzero(many == n)
            if len(k):
                turn = np.zeros(len(k), int) if n == 3 else (np.argmin(far[k], axis=1) + 1) % 3 if n == 2 else np.argmax(far[k], axis=1)
                slot = np.concatenate(((np.arange(3)[None] + turn[:, None]) % 3, 3 + (np.arange(3)[None] + turn[:, None]) % 3), axis=1)
                for q in plan:
                    w = slot[:, list(q)]
                    out.append((np.take_along_axis(six[0][k], w, 1), np.take_along_axis(six[1][k], w[:, :, None], 1), m[hit][k]))
        t, at, m = (np.concatenate(q) for q in zip(*out))
    g = Final()
    g.v, g.t, g.m, g.count = v, t, m, len(v)
    g.n = at[..., :3] / np.maximum(np.linalg.norm(at[..., :3], axis=2, keepdims=True), 1e-9)
    g.uv = at[..., 3:]
    return g


def joined(a, b):
    f = Final()
    f.v, f.t = np.vstack((a.v, b.v)), np.vstack((a.t, b.t + len(a.v)))
    f.n, f.uv, f.m, f.count = np.vstack((a.n, b.n)), np.vstack((a.uv, b.uv)), np.concatenate((a.m, b.m)), len(a.v) + len(b.v)
    return f


PALETTE = {   # upper hide, seats, roof, thread, strip: for the pictures only, the game's are in build_cab_materials.py
    "Sedan": ((0.022, 0.023, 0.026), (0.23, 0.105, 0.05), (0.36, 0.35, 0.33), (0.40, 0.20, 0.10), (0.10, 0.055, 0.03)),
    "Taxi": ((0.022, 0.023, 0.025), (0.085, 0.088, 0.095), (0.30, 0.30, 0.29), (0.75, 0.36, 0.02), (0.30, 0.31, 0.32)),
    "SUV": ((0.020, 0.022, 0.028), (0.44, 0.40, 0.34), (0.42, 0.40, 0.37), (0.55, 0.50, 0.42), (0.05, 0.035, 0.03)),
    "Pickup": ((0.022, 0.021, 0.020), (0.045, 0.040, 0.037), (0.20, 0.20, 0.20), (0.65, 0.22, 0.06), (0.22, 0.23, 0.24)),
    "Van": ((0.030, 0.032, 0.035), (0.060, 0.066, 0.075), (0.34, 0.34, 0.33), (0.18, 0.20, 0.22), (0.12, 0.13, 0.14)),
    "Truck": ((0.030, 0.032, 0.034), (0.055, 0.062, 0.062), (0.32, 0.32, 0.31), (0.25, 0.42, 0.32), (0.13, 0.14, 0.14)),
    "Bus": ((0.034, 0.036, 0.040), (0.035, 0.060, 0.120), (0.44, 0.44, 0.43), (0.20, 0.30, 0.45), (0.16, 0.17, 0.18)),
}
TONES = PALETTE["Sedan"]


def preview(look):
    look = {"trim": "hard", "lens": "icon", "view": "mirror"}.get(look, look)
    name = "pv_" + look
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    s = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    up, seat, roof, thread, strip = TONES
    base, metal, rough, coat, glow, grain = {
        "soft": (up, 0, 0.62, 0, 0, 0.12), "hard": ((0.05, 0.051, 0.054), 0, 0.55, 0, 0, 0.12), "hide": (up, 0, 0.42, 0, 0, 0.25), "hide2": (seat, 0, 0.42, 0, 0, 0.25), "perf": (tuple(c * 0.85 for c in seat), 0, 0.5, 0, 0, 0.3),
        "knit": (roof, 0, 0.95, 0, 0, 0.3), "carpet": ((0.055, 0.055, 0.058), 0, 1, 0, 0, 0.6), "stitch": (thread, 0, 0.7, 0, 0, 0), "gloss": ((0.008, 0.008, 0.009), 0, 0.08, 0, 0, 0), "satin": ((0.45, 0.46, 0.48), 1, 0.32, 0, 0, 0),
        "chrome": ((0.78, 0.79, 0.8), 1, 0.08, 0, 0, 0), "decor": (strip, 0.0, 0.4, 0.2, 0, 0.1), "rubber": ((0.014, 0.014, 0.015), 0, 0.75, 0, 0, 0), "glow": ((0.25, 0.65, 0.95), 0, 0.4, 0, 1.2, 0), "mirror": ((0.85, 0.87, 0.9), 1, 0.01, 0, 0, 0),
        "icon": ((0.8, 0.82, 0.85), 0, 0.5, 0, 0.15, 0), "belt": ((0.03, 0.03, 0.032), 0, 0.6, 0, 0, 0.2), "mesh": ((0.03, 0.03, 0.032), 0.3, 0.5, 0, 0, 0.8), "dark": ((0.006, 0.006, 0.007), 0, 0.8, 0, 0, 0),
        "paint": (CURRENT["paint"], 0.35, 0.38, 1, 0, 0), "paint2": (CURRENT["paint2"], 0.2, 0.4, 1, 0, 0), "screen": ((0.004, 0.005, 0.007), 0, 0.10, 0, 0, 0)}[look]
    s.inputs["Base Color"].default_value = (*base, 1)
    s.inputs["Metallic"].default_value = metal
    s.inputs["Roughness"].default_value = rough
    s.inputs["Coat Weight"].default_value = coat
    if glow:
        s.inputs["Emission Color"].default_value = (*base, 1)
        s.inputs["Emission Strength"].default_value = glow
    if grain:
        tc, no, bu = (nt.nodes.new("ShaderNode" + k) for k in ("TexCoord", "TexVoronoi", "Bump"))
        no.inputs["Scale"].default_value = 6.0
        nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
        nt.links.new(no.outputs[0], bu.inputs["Height"])
        bu.inputs["Strength"].default_value = grain
        bu.inputs["Distance"].default_value = 0.05
        nt.links.new(bu.outputs[0], s.inputs["Normal"])
    if look == "screen":        # a grid of the picture's coordinates, to check them
        uv, sep = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeTexChecker")
        sep.inputs["Scale"].default_value = 20.0
        sep.inputs[1].default_value, sep.inputs[2].default_value = (0.02, 0.10, 0.16, 1), (0.01, 0.02, 0.03, 1)
        nt.links.new(uv.outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs[0], s.inputs["Emission Color"])
        s.inputs["Emission Strength"].default_value = 1.5
    return m


def pictures(name, cab, me, wheel, k):
    res = int(OPT.get("res", 1600))
    size, n = (res, res * 9 // 16), int(OPT.get("samples", 48))
    L, W, H = cab.got["size"]
    studio(L, W, H)
    sc = bpy.context.scene
    sc.collection.objects.link(bpy.data.objects.new("cab", me))
    ob = bpy.data.objects.new("wheel", wheel)
    ob.matrix_world = Matrix.Translation(k["wheel"]) @ Matrix.Rotation(math.radians(k["tilt"]), 4, "Y")
    sc.collection.objects.link(ob)
    os.makedirs(PICS, exist_ok=True)
    e = np.array(k["eye"], float)
    fov = float(OPT.get("fov", 80))
    lens = 18 / math.tan(math.radians(fov / 2))
    looks = {"drive": (0, -6 if not k.get("big") else -13), "left": (62, -14), "right": (-52, -20), "down": (-8, -48), "back": (165, -12), "up": (-20, 22), "passenger": (-80, -18)}
    for v in OPT.get("view", "drive").split(","):
        path = os.path.join(PICS, "%s_%s.png" % (name, v))
        if v in looks:
            yaw, pitch = (math.radians(a) for a in looks[v])
            d = np.array((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)))
            shoot(path, tuple(e), tuple(e + d * 100), lens, size, samples=n)
        elif v.count("_") == 2:        # any other look: yaw_pitch_fov
            yaw, pitch, wide = (math.radians(float(a)) for a in v.split("_"))
            d = np.array((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)))
            shoot(path, tuple(e), tuple(e + d * 100), 18 / math.tan(wide / 2), size, samples=n)
        elif v == "wheel":
            c = np.array(k["wheel"], float)
            shoot(path, tuple(c + (-34, -10, 16)), tuple(c), 35, size, samples=n)
        elif v == "over":          # from outside, for the plan
            shoot(path, tuple(e + (-60, -160, 170)), tuple(e + (40, -40, -30)), 28, size, samples=n)
        bpy.context.scene.camera.data.clip_start = 1


def write(name, me):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", bake_anim=False, mesh_smooth_type="FACE",
                             colors_type="LINEAR", path_mode="STRIP")
    bpy.data.objects.remove(ob)
    print("HV wrote %s: %d triangles" % (name, len(me.polygons)))


def plain(s):
    f = Final()
    n, tv, tl, tf, _ = corners(s)
    f.put(s, n, tv, tl, tf)
    return f.join()


def run_cabs():
    global TONES
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(PICS, exist_ok=True)
    book = os.path.join(OUT, "cab.json")
    draft = "draft" in OPT
    wheels = {}
    for name in ONLY or list(CAB) + ["Wheels"]:
        t = time.time()
        scene()
        wheels.clear()
        if name == "Wheels":
            for w, make in (("SM_CarCab_Wheel_Car", wheel_car), ("SM_CarCab_Wheel_Big", wheel_big)):
                f = plain(make())
                write(w, cab_mesh(w, f, None, seen_from(f, 20, 9.0, False)))
            continue
        TONES = PALETTE[name]
        CURRENT["paint"], CURRENT["paint2"] = PAINT[name], SECOND.get(name, (0.018, 0.018, 0.019))
        cab = (BusCab if name == "Bus" else Cab)(name)
        if "glass" in OPT:
            write("SM_CarCab_Glass_" + name, cab.glass())
            facts = json.load(open(book)) if os.path.exists(book) else {}
            facts.setdefault(name, {})["wipers"] = WIPE[name]
            json.dump(facts, open(book, "w"), indent=1)
            continue
        print("HV %s: outer car after %.0f s" % (name, time.time() - t))
        cab.build()
        print("HV %s: built after %.0f s" % (name, time.time() - t))
        inside, ext = cab.finish()
        whole = joined(split_long(inside, cab.k["eye"]), ext)
        print("HV %s: %d triangles after %.0f s" % (name, len(whole.t), time.time() - t))
        big = name in ("Bus", "Truck")
        if not draft:
            body = split_long(whole, cab.k["eye"], wide=0)
            day, shade = seen_from(whole, 48, 420.0, True, body), seen_from(whole, 20, 14.0, False, body)
            print("HV %s: shade after %.0f s, daylight mean %.2f" % (name, time.time() - t, day.mean()))
            write("SM_CarCab_" + name, cab_mesh("SM_CarCab_" + name, whole, day, shade))
            facts = json.load(open(book)) if os.path.exists(book) else {}
            k = cab.k
            flip = lambda p: [p[0], -p[1], p[2]]
            facts[name] = dict(eye=flip(k["eye"]), wheel=flip(k["wheel"]), wheel_tilt=k["tilt"], wheel_mesh="SM_CarCab_Wheel_Big" if big else "SM_CarCab_Wheel_Car", display=k.get("span"), wipers=WIPE[name], mirror=flip(k["mirror"]) if "mirror" in k else None)
            json.dump(facts, open(book, "w"), indent=1)
        if OPT.get("view") != "none":
            pictures(name, cab, cab_mesh("pic", whole, slots=False), cab_mesh("pic_w", plain(wheel_big() if big else wheel_car()), slots=False), cab.k)
        print("HV %s: done after %.0f s" % (name, time.time() - t))


run_cabs()
