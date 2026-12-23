"""Hard-surface armour plates for the hero suits. Called by blender_build_hero_armor.py.

A plate is drawn the way an artist would: a polygon in a front, back, side or top view (centimetres), or wrapped round
a limb (fraction along it, degrees round it). It is projected onto a smooth proxy of the body, lifted off it, given
thickness and a chamfered rim, and can carry a crease that folds it into facets. Rims, chamfers and faces do not share
vertices, so every edge stays crisp. Each plate rides on one bone, like real armour.
"""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

UP = Vector((0, 0, 1))


class Limb:
    """2D (t along the limb, degrees round it; 0 is the front, 90 the hero's outer side) -> surface of the body."""

    def __init__(self, surface, a, b, reach, front=Vector((0, -1, 0)), side=1, blur=3, square=0.0, swell=0):
        self.a, self.axis = Vector(a), Vector(b) - Vector(a)
        self.length = self.axis.length
        self.z = self.axis.normalized()
        self.f = (front - self.z * front.dot(self.z)).normalized()
        self.r = self.z.cross(self.f)
        if self.r.x * side < 0:
            self.r = -self.r
        self.nt, self.na = 20, 48
        grid = []
        for i in range(self.nt + 1):
            c = self.a + self.axis * (i / self.nt)
            row = []
            for j in range(self.na):
                hit = surface.ray_cast(c, self.dir(j * 360 / self.na), reach)
                row.append(hit[3] if hit[0] else None)
            known = [v for v in row if v] or [reach * 0.6]
            row = [v if v else sum(known) / len(known) for v in row]
            grid.append(row)
        for _ in range(swell):  # rounds hollows up to their neighbours, so nothing pokes through a plate
            grid = [[max(grid[max(0, i - 1)][j], grid[min(self.nt, i + 1)][j], grid[i][j - 1], grid[i][(j + 1) % self.na], grid[i][j])
                     for j in range(self.na)] for i in range(self.nt + 1)]
        for _ in range(blur):
            grid = [[(grid[max(0, i - 1)][j] + grid[min(self.nt, i + 1)][j] + grid[i][j - 1] + grid[i][(j + 1) % self.na] + 2 * grid[i][j]) / 6
                     for j in range(self.na)] for i in range(self.nt + 1)]
        self.grid = grid
        self.mean = sum(map(sum, grid)) / (len(grid) * self.na)
        self.square = square

    def dir(self, deg):
        a = math.radians(deg)
        return self.f * math.cos(a) + self.r * math.sin(a)

    def flat(self, p):
        return Vector((p[0] * self.length, math.radians(p[1]) * self.mean))

    def at(self, q):
        t, deg = q[0] / self.length, math.degrees(q[1] / self.mean)
        i, j = min(max(t, 0), 1) * self.nt, (deg % 360) * self.na / 360
        i0, j0 = min(int(i), self.nt - 1), int(j)
        fi, fj = i - i0, j - j0
        g = lambda a, b: self.grid[a][b % self.na]
        r = (g(i0, j0) * (1 - fj) + g(i0, j0 + 1) * fj) * (1 - fi) + (g(i0 + 1, j0) * (1 - fj) + g(i0 + 1, j0 + 1) * fj) * fi
        d = self.dir(deg)
        return self.a + self.axis * t + d * r, d


class View:
    """2D orthographic drawing -> proxy surface. front/back use (x, z), side uses (y, z), top uses (x, y)."""

    def __init__(self, tree, kind, side=1):
        self.tree, self.kind, self.side = tree, kind, side

    def flat(self, p):
        return Vector(p)

    def ray(self, q):
        u, v = q
        if self.kind == "front":
            return Vector((u, -80, v)), Vector((0, 1, 0))
        if self.kind == "back":
            return Vector((u, 80, v)), Vector((0, -1, 0))
        if self.kind == "top":
            return Vector((u, v, 260)), Vector((0, 0, -1))
        return Vector((80 * self.side, u, v)), Vector((-self.side, 0, 0))

    def hit(self, q):
        for k in range(14):  # just past the silhouette: slide back in until something is there
            o, d = self.ray(q)
            h = self.tree.ray_cast(o, d)
            if h[0]:
                return h[0]
            c = Vector((0, 1)) if self.kind == "top" else Vector((0, 168 if q[1] > 152 else 125))
            q = q + (c - q).normalized() * 0.35
        return Vector(o) - d * -80

    def at(self, q):
        p, e = self.hit(q), 0.7
        du = self.hit(q + Vector((e, 0))) - self.hit(q - Vector((e, 0)))
        dv = self.hit(q + Vector((0, e))) - self.hit(q - Vector((0, e)))
        n = du.cross(dv)
        if n.length < 1e-6:
            n = -self.ray(q)[1]
        n.normalize()
        if n.dot(self.ray(q)[1]) > 0:
            n = -n
        return p, n


class Forge:
    def __init__(self, kit, surface, P, world, body, materials, slot):
        self.K, self.surface, self.P = kit, surface, P
        self.world, self.body, self.materials, self.slot = world, body, materials, slot
        self.torso = self.proxy_torso()
        self.skull = self.proxy_skull()

    # ------------------------------------------------------------ proxies
    @staticmethod
    def tree(rings):
        n = len(rings[0])
        verts = [v for r in rings for v in r]
        faces = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rings) - 1) for j in range(n)]
        return BVHTree.FromPolygons(verts, faces)

    def proxy_torso(self):
        self.trunk = Limb(self.surface, (0, 1.0, 90), (0, 1.0, 152), 17.0, blur=9, swell=3)
        n = self.trunk.length
        return self.tree([[self.trunk.at(Vector((n * i / 40, math.radians(a * 6) * self.trunk.mean)))[0] for a in range(60)] for i in range(41)])

    # z: half width, front, back; a clean skull that hides the mannequin's face
    SKULL = [(154.5, 4.6, 9.4, 4.5), (157, 5.8, 11.6, 6.5), (160, 7.2, 12.7, 8.6), (164, 8.5, 13.3, 10.3), (169, 9.4, 13.6, 11.6), (174, 9.6, 13.2, 12.0),
             (178, 9.0, 11.8, 11.4), (181.0, 7.9, 9.8, 10.0), (183.4, 6.0, 7.2, 7.6), (184.8, 3.6, 4.2, 4.6), (185.3, 0.3, 0.3, 0.3)]

    def skull_ring(self, z, grow=0.0, n=56):
        rows = self.SKULL
        i = max(0, min(len(rows) - 2, next((k for k in range(len(rows) - 1) if rows[k + 1][0] >= z), len(rows) - 2)))
        p0, p1, p2, p3 = rows[max(0, i - 1)], rows[i], rows[i + 1], rows[min(len(rows) - 1, i + 2)]
        t = (z - p1[0]) / (p2[0] - p1[0])
        m = lambda a, b, k: (b[k] - a[k]) / (b[0] - a[0]) * (p2[0] - p1[0]) if b[0] != a[0] else 0
        w, f, b = (max(0.2, (2 * t ** 3 - 3 * t * t + 1) * p1[k] + (t ** 3 - 2 * t * t + t) * m(p0, p2, k) + (3 * t * t - 2 * t ** 3) * p2[k]
                       + (t ** 3 - t * t) * m(p1, p3, k)) + grow for k in (1, 2, 3))
        ring = []
        for j in range(n):
            a = 2 * math.pi * j / n
            s, c = math.sin(a), math.cos(a)
            d = f if c > 0 else b
            r = (abs(s / w) ** 2.35 + abs(c / d) ** 2.35) ** (-1 / 2.35)
            ring.append(Vector((s * r, -1.0 - c * r, z)))
        return ring

    def proxy_skull(self):
        zs = [154.5 + 30.8 * math.sin(math.pi / 2 * i / 44) for i in range(45)]
        self.skull_rings = [self.skull_ring(z) for z in zs]
        return self.tree(self.skull_rings)

    # ------------------------------------------------------------ making things
    def add(self, role, bone, verts, faces, smooth=True):
        data = bpy.data.meshes.new("plate")
        inv = self.world.inverted()
        data.from_pydata([inv @ v for v in verts], [], faces)
        data.materials.append(self.materials[self.slot[role]])
        for poly in data.polygons:
            poly.use_smooth = smooth
        ob = bpy.data.objects.new("plate", data)
        bpy.context.scene.collection.objects.link(ob)
        ob.matrix_world = self.body.matrix_world
        ob.vertex_groups.new(name=bone).add(range(len(verts)), 1.0, "REPLACE")
        self.K.objects.append(ob)

    def helmet_base(self, role="dark"):
        n = len(self.skull_rings[0])
        verts = [v for r in self.skull_rings for v in r]
        faces = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(self.skull_rings) - 1) for j in range(n)]
        faces.append(tuple(range(n))[::-1])
        self.add(role, "head", verts, faces)

    def plate(self, role, bone, on, outline, lift=0.5, thick=1.0, crease=None, peak=0.0, wide=5.0, rim=0.3, step=1.4, flare=(0.0, 0.0), closed=False):
        """crease: polyline the plate is folded along, raised by peak and falling away over `wide` cm.
        flare: extra lift at the start and the end of the first coordinate (limbs) for cuffs that stand off."""
        pts = [on.flat(p) for p in outline]
        if sum(a.x * b.y - b.x * a.y for a, b in zip(pts, pts[1:] + pts[:1])) < 0:
            pts.reverse()
        # Even out the outline, keeping its corners.
        loop, corner = [], []
        for a, b in zip(pts, pts[1:] + pts[:1]):
            n = max(1, round((b - a).length / step))
            loop += [a.lerp(b, k / n) for k in range(n)]
            corner += [k == 0 for k in range(n)]
        m = len(loop)
        inset = []
        for i, p in enumerate(loop):
            e0, e1 = (p - loop[i - 1]).normalized(), (loop[(i + 1) % m] - p).normalized()
            n0, n1 = Vector((-e0.y, e0.x)), Vector((-e1.y, e1.x))
            h = n0 + n1
            h = h.normalized() * min(1.8, 1 / max(0.3, h.normalized().dot(n0))) if h.length > 1e-4 else n0
            inset.append(p + h * rim)
        fold = [on.flat(p) for p in crease] if crease else []
        lo, hi = min(p.x for p in loop), max(p.x for p in loop)

        def height(q):
            h = 0.0
            if fold:
                d = 1e9
                for a, b in zip(fold, fold[1:]):
                    ab = b - a
                    k = min(1, max(0, (q - a).dot(ab) / ab.length_squared))
                    d = min(d, (q - a - ab * k).length)
                h = peak * max(0.0, 1 - d / wide)
            k = (q.x - lo) / max(0.001, hi - lo)
            return h + flare[0] * (1 - k) ** 2 + flare[1] * k ** 2

        def place(q, up):
            p, n = on.at(q)
            return p + n * (up + height(q))

        # The face: a triangulated patch with the crease as real edges.
        xs, ys = [p.x for p in inset], [p.y for p in inset]
        extra = []
        gx, gy = int((max(xs) - min(xs)) / step), int((max(ys) - min(ys)) / step)
        for i in range(1, gx + 1):
            for j in range(1, gy + 1):
                extra.append(Vector((min(xs) + (i + 0.5 * (j % 2)) * step, min(ys) + j * step)))
        edges = []
        base = len(inset)
        co = list(inset)
        if fold:
            for a, b in zip(fold, fold[1:]):
                n = max(1, round((b - a).length / step))
                start = len(co)
                co += [a.lerp(b, k / n) for k in range(n + 1)]
                edges += [(start + k, start + k + 1) for k in range(n)]
        clear = co[base:] + inset
        co += [p for p in extra if all((p - c).length > step * 0.55 for c in clear)]
        v2, _, f2, *_ = delaunay_2d_cdt(co, edges, [list(range(base))], 1, 1e-4)
        top = lift + thick
        verts = [place(v, top) for v in v2]
        faces = [list(f) for f in f2]
        if closed:
            k = len(verts)
            verts += [place(v, lift) for v in v2]
            faces += [[k + i for i in reversed(f)] for f in f2]
        # The chamfer and the wall, on their own vertices.
        for low, up0, high, up1 in ((loop, lift + thick - rim, inset, top), (loop, lift - 0.6 if not closed else lift, loop, lift + thick - rim)):
            k = len(verts)
            verts += [place(p, up0) for p in low] + [place(p, up1) for p in high]
            faces += [[k + i, k + (i + 1) % m, k + m + (i + 1) % m, k + m + i] for i in range(m)]
        # Outward, whichever way round the view was.
        a, b, c = (verts[i] for i in faces[0][:3])
        if (b - a).cross(c - a).dot(on.at(v2[0])[1]) < 0:
            faces = [f[::-1] for f in faces]
        self.add(role, bone, verts, faces)

    def pair(self, role, bone, view, outline, **kw):
        """A drawing on the hero's left and its mirror image. bone may contain %s for the side."""
        for s, side in ((1, "_l"), (-1, "_r")):
            mirror = (lambda p, s=s: (p[0], p[1])) if view == "side" else (lambda p, s=s: (s * p[0], p[1]))
            k = dict(kw)
            if k.get("crease"):
                k["crease"] = [mirror(p) for p in k["crease"]]
            self.plate(role, bone.replace("%s", side), self.view(view, bone, s), [mirror(p) for p in outline], **k)

    def middle(self, role, bone, view, half, **kw):
        """A symmetric plate from its left half, listed from the centre line round to the centre line."""
        rest = [(-x, y) for x, y in reversed(half) if abs(x) > 1e-6]
        self.plate(role, bone, self.view(view, bone, 1), list(half) + rest, **kw)

    def view(self, kind, bone, side):
        return View(self.skull if bone == "head" else self.torso, kind, side)


# ======================================================================================================= The suits
def lerp(a, b, t):
    return a + (b - a) * t


def chassis(F, st):
    """Everything below the neck. st: bulk (how far plates stand off), fold (how sharp the creases are), and the paint of each area."""
    P, K = F.P, F.K
    B, C = st.get("bulk", 1.0), st.get("fold", 1.0)
    main, trim, dark = "primary", "secondary", "dark"
    chest = st.get("chest", "aero")
    # ---- breastplate
    if chest == "tank":
        F.pair(main, "spine_05", "front", [(1.2, 147), (9, 149), (16, 145), (17, 135), (14, 124.5), (1.2, 122.5)], lift=1.0 * B, thick=2.0 * B, rim=0.6,
               crease=[(1.2, 134), (9.5, 136), (17, 138)], peak=2.4 * C, wide=9)
        F.middle(dark, "spine_05", "front", [(0, 148), (4.5, 147), (4.5, 122), (0, 120.5)], lift=0.2, thick=1.0)
    elif chest == "blade":
        F.pair(main, "spine_05", "front", [(0.6, 146), (8, 149), (15.5, 146.5), (14, 136), (6.0, 127), (0.6, 119)], lift=0.5 * B, thick=0.9 * B,
               crease=[(0.6, 137), (8, 141), (15.5, 146)], peak=1.8 * C, wide=6)
        F.pair(trim, "spine_05", "front", [(7.2, 127), (14.4, 135), (14.8, 127), (10, 119.5), (4.2, 119.0)], lift=0.3 * B, thick=0.7 * B,
               crease=[(4.2, 119), (14.6, 131)], peak=0.9 * C, wide=5)
        F.pair("glow", "spine_05", "front", [(6.4, 126.4), (14.2, 134.9), (14.4, 134.2), (6.8, 125.8)], lift=0.4, thick=0.45, rim=0.08)
    elif chest == "royal":
        F.pair(main, "spine_05", "front", [(0.9, 146.5), (8, 149), (16, 145), (16, 134), (11.5, 125.5), (4.5, 123), (0.9, 125)], lift=0.7 * B, thick=1.3 * B, rim=0.45,
               crease=[(0.9, 131), (9, 133.5), (16, 141)], peak=2.0 * C, wide=7)
        F.pair("accent", "spine_05", "front", [(0.9, 124.3), (4.6, 122.2), (12.1, 124.8), (16.4, 133), (17, 131.5), (12.6, 122.6), (4.6, 119.8), (0.9, 121.8)],
               lift=0.8 * B, thick=1.1 * B)
    else:
        F.pair(main, "spine_05", "front", [(3.0, 146.5), (8, 149), (15.8, 146), (16, 136), (12.4, 127), (5.6, 124.4), (3.4, 129)], lift=0.6 * B, thick=1.2 * B, rim=0.4,
               crease=[(3.2, 134), (9, 136.5), (16, 143)], peak=1.8 * C, wide=6)
        F.middle(trim, "spine_05", "front", [(0, 148), (2.5, 146.6), (2.6, 129), (5.0, 123.6), (0, 119.6)], lift=0.3 * B, thick=1.1 * B, crease=[(0, 148), (0, 119.6)], peak=0.7, wide=3)
        F.pair(trim, "spine_05", "front", [(6.2, 123.6), (12.8, 126.2), (15.6, 131.5), (15.0, 124), (11.0, 119.6), (5.8, 119.4)], lift=0.4 * B, thick=0.9 * B,
               crease=[(5.8, 121.4), (15.2, 128)], peak=0.7 * C, wide=4)
        F.pair("glow", "spine_05", "front", [(4.6, 145.2), (7.6, 146.2), (14.4, 144.2), (14.2, 143.5), (7.6, 145.2), (4.8, 144.2)], lift=1.7 * B, thick=0.4, rim=0.1)
    # ---- waist: chevrons over the belly, slats on the flanks
    for z, w, bone in ((118.2, 8.6, "spine_03"), (112.6, 8.0, "spine_02"), (107.0, 7.4, "spine_01")):
        F.middle(st.get("belly", dark), bone, "front", [(0, z - 1.4), (w, z + 0.6), (w - 0.5, z - 4.0), (0, z - 6.2)], lift=0.35, thick=0.9 * B,
                 crease=[(0, z - 1.4), (0, z - 6.2)], peak=0.8, wide=6)
        F.pair(trim if z < 115 else main, bone, "front", [(w + 0.9, z + 0.8), (w + 5.0, z + 2.8), (w + 5.0, z - 1.6), (w + 0.5, z - 3.6)], lift=0.4, thick=0.8 * B)
    # ---- back: shoulder blades, spine, lumbar
    F.pair(main, "spine_05", "back", [(2.6, 147), (9, 149), (16, 145.5), (15.4, 134), (9, 124), (2.6, 121)], lift=0.6 * B, thick=1.1 * B,
           crease=[(2.6, 136), (10, 138), (16, 144)], peak=1.6 * C, wide=6)
    F.pair(trim, "spine_03", "back", [(2.6, 119.4), (8.8, 122.4), (13.4, 127), (12.8, 114), (2.6, 110)], lift=0.4, thick=0.9 * B, crease=[(2.6, 115), (13, 120)], peak=0.8, wide=4)
    for i in range(9):
        K.block(dark, "spine_05" if i < 4 else "spine_03" if i < 7 else "spine_01", (0, F.torso.ray_cast(Vector((0, 80, 146 - i * 4.8)), Vector((0, -1, 0)))[0].y + 0.6, 146 - i * 4.8),
                (3.6, 3.0, 3.6), bevel=0.4)
    # ---- collar and trapezius
    K.loft(st.get("collar", dark), "spine_05", [K.oct((0, 1.2, z), w, d) for z, w, d in ((144, 27, 21), (149.5, 24, 21), (153.6, 18.6, 18.4), (155.6, 17.0, 17.2))], 0.35)
    for s, side in ((1, "_l"), (-1, "_r")):
        p = lambda x, y, z, s=s: (s * x, y, z)
        clav, arm, fore, hand, thigh, calf, foot, ball = (n + side for n in ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball"))
        K.along(main, clav, p(6.5, 2.4, 151.2), p(17, 1.5, 147.0), [(0, 10, 4.5), (0.4, 13, 7), (1, 14, 7)], 0.5)
        # ---- pauldron: a faceted cap, a lower lip and a lit seam between them
        big = st.get("pauldron", 1.0)
        if big:
            a, b = p(14.5, 1.0, 151.5), p(33 + 2 * big, 0.5, 137.5)
            K.along(main, arm, a, b, [(0, 8 * big, 7 * big), (0.16, 15.5 * big, 13 * big), (0.42, 18.5 * big, 15.5 * big), (0.66, 18 * big, 15 * big), (0.72, 16.5 * big, 13.6 * big)], 0.6)
            K.along("glow", arm, a, b, [(0.70, 16.0 * big, 13.2 * big), (0.76, 15.8 * big, 13.0 * big)], 0.05)
            K.along(trim, arm, a, b, [(0.75, 17.2 * big, 14.2 * big), (0.84, 17.4 * big, 14.4 * big), (1.0, 14.0 * big, 11.6 * big)], 0.5)
        # ---- upper arm
        A = Limb(F.surface, P[arm], P[fore], 9, side=s)
        F.plate(main, arm, A, [(0.50, -25), (0.46, 60), (0.52, 150), (0.86, 135), (0.93, 60), (0.84, -15)], lift=0.5 * B, thick=0.9 * B, crease=[(0.46, 60), (0.93, 60)], peak=0.9 * C, wide=5, step=1.1)
        F.plate(dark, arm, A, [(0.52, 165), (0.52, 320), (0.88, 320), (0.88, 165)], lift=0.3, thick=0.5, step=1.4)
        # ---- elbow
        el, out = P[fore], Vector((s, 0.35, 0.1)).normalized()
        K.tube(trim, fore, el + out * 3.5, el + out * 6.4, 3.6, 2.9, 10)
        K.tube("glow", fore, el + out * 6.2, el + out * 6.6, 1.7, 1.5, 10)
        # ---- gauntlet, flared toward the elbow, with a keel along the outside
        A = Limb(F.surface, P[fore], P[hand], 8, side=s)
        F.plate(trim, fore, A, [(0.16, 20), (0.06, 88), (0.18, 160), (0.62, 150), (0.72, 88), (0.60, 28)], lift=0.7 * B, thick=1.2 * B, crease=[(0.06, 88), (0.72, 88)], peak=1.6 * C, wide=4.5,
                flare=(1.3 * B, 0), step=1.1, closed=True)
        F.plate(main, fore, A, [(0.70, 10), (0.76, 88), (0.68, 170), (0.97, 175), (0.97, 5)], lift=0.6 * B, thick=1.0 * B, flare=(0, 0.6), step=1.1, closed=True)
        F.plate(main, fore, A, [(0.2, 185), (0.2, 355), (0.97, 350), (0.97, 190)], lift=0.4 * B, thick=0.8 * B, step=1.3)
        F.plate("glow", fore, A, [(0.715, 30), (0.755, 88), (0.70, 150), (0.725, 150), (0.785, 88), (0.735, 30)], lift=0.5, thick=0.7 * B, rim=0.06, step=1.1)
        # ---- back of the hand
        A = Limb(F.surface, P[hand], P["middle_01" + side], 6, side=s)
        F.plate(trim, hand, A, [(0.05, 40), (0.05, 140), (0.7, 132), (0.98, 90), (0.7, 48)], lift=0.35, thick=0.7, crease=[(0.05, 90), (0.98, 90)], peak=0.7, wide=2.6, step=0.8)
        # ---- thigh
        A = Limb(F.surface, P[thigh], P[calf], 13, side=s)
        F.plate(main, thigh, A, [(0.26, -34), (0.16, 8), (0.24, 52), (0.70, 44), (0.80, 6), (0.70, -30)], lift=0.6 * B, thick=1.2 * B, rim=0.4, crease=[(0.16, 8), (0.80, 6)], peak=1.7 * C, wide=6.5)
        F.plate(trim, thigh, A, [(0.12, 62), (0.08, 92), (0.18, 126), (0.62, 118), (0.74, 90), (0.62, 58)], lift=0.7 * B, thick=1.1 * B, crease=[(0.08, 92), (0.74, 90)], peak=1.2 * C, wide=5)
        F.plate(main, thigh, A, [(0.30, 138), (0.28, 208), (0.76, 208), (0.76, 138)], lift=0.4 * B, thick=0.9 * B, crease=[(0.3, 172), (0.76, 172)], peak=0.7, wide=5)
        F.plate("glow", thigh, A, [(0.30, 55.5), (0.34, 57.5), (0.60, 51.5), (0.60, 49.5)], lift=0.5, thick=0.5, rim=0.06)
        # ---- knee: a faceted cop
        kn = P[calf]
        K.loft(trim, calf, [[Vector((kn.x + x * w, y, kn.z + 1.0 + z * h)) for x, z in ((-0.6, 1), (0.6, 1), (1, 0.35), (0.8, -0.5), (0, -1.15), (-0.8, -0.5), (-1, 0.35))]
                            for y, w, h in ((kn.y - 3.0, 6.0 * B ** 0.3, 7.6), (kn.y - 7.2, 5.6 * B ** 0.3, 7.0), (kn.y - 9.6, 2.6, 3.4))], 0.3)
        K.loft("glow", calf, [[Vector((kn.x + x * w, y, kn.z + 1.0 + z * w)) for x, z in ((0, 1), (0.8, 0), (0, -1.2), (-0.8, 0))] for y, w in ((kn.y - 9.2, 1.5), (kn.y - 10.0, 1.2))], 0.05)
        # ---- greave: keeled shin, flared at the knee and over the boot
        A = Limb(F.surface, P[calf], P[foot], 11, side=s)
        F.plate(main, calf, A, [(0.20, -52), (0.12, 0), (0.20, 52), (0.60, 60), (0.90, 30), (0.95, 0), (0.90, -30), (0.60, -60)], lift=0.7 * B, thick=1.3 * B, rim=0.4,
                crease=[(0.12, 0), (0.95, 0)], peak=2.0 * C, wide=6, flare=(1.0, 0.9), closed=True)
        F.plate(trim, calf, A, [(0.16, 66), (0.22, 118), (0.62, 112), (0.76, 84), (0.60, 68)], lift=0.6 * B, thick=1.0 * B, crease=[(0.18, 92), (0.76, 84)], peak=0.9 * C, wide=4)
        F.plate(trim, calf, A, [(0.18, -66), (0.22, -114), (0.62, -110), (0.72, -84), (0.60, -68)], lift=0.5 * B, thick=0.9 * B)
        F.plate(main, calf, A, [(0.10, 128), (0.06, 180), (0.10, 232), (0.56, 226), (0.70, 180), (0.56, 134)], lift=0.6 * B, thick=1.1 * B, crease=[(0.06, 180), (0.70, 180)], peak=1.4 * C, wide=6, flare=(0, 0.8), closed=True)
        F.plate("glow", calf, A, [(0.30, 61.5), (0.34, 65), (0.62, 66), (0.62, 62.5)], lift=0.5, thick=0.6, rim=0.06)
        # ---- boot
        an, toe = P[foot], P[ball]
        d = Vector((toe.x - an.x, toe.y - an.y, 0)).normalized()
        side_v = Vector((-d.y, d.x, 0))
        def ring(at, w, z0, z1, top=0.55):
            c = Vector((an.x, an.y, 0)) + d * at
            h = z1 - z0
            return [c + side_v * (w * 0.5 * x) + UP * (z0 + h * z) for x, z in ((-1, 0), (1, 0), (1, 0.45), (top, 1), (-top, 1), (-1, 0.45))]
        L = (Vector((toe.x, toe.y, 0)) - Vector((an.x, an.y, 0))).length
        K.loft(main, foot, [ring(-7.4, 7.0, 0.8, 9.0), ring(-5.0, 9.4, 0.4, 13.5), ring(2.0, 10.2, 0.4, 14.0), ring(L * 0.55, 10.6, 0.4, 10.6), ring(L - 1.2, 11.2, 0.4, 7.8)], 0.4)
        K.loft(trim, ball, [ring(L - 0.6, 11.0, 0.4, 7.4), ring(L + 4.2, 10.6, 0.4, 6.4), ring(L + 8.2, 7.4, 0.4, 4.4)], 0.4)
        K.loft("glow", foot, [ring(-7.9, 4.0, 3.4, 5.6), ring(-7.0, 4.0, 3.2, 5.8)], 0.05)
        # ---- hip plate
        F.plate(main, "pelvis", F.trunk, [((103.5 - 90) / 62, s * 52), ((104 - 90) / 62, s * 118), ((94 - 90) / 62, s * 108), ((91.5 - 90) / 62, s * 80), ((94 - 90) / 62, s * 60)], lift=1.0 * B, thick=1.1 * B,
                crease=[((104 - 90) / 62, s * 84), ((91.5 - 90) / 62, s * 80)], peak=0.9, wide=6, closed=True)
    # ---- belt and buckle
    zt = lambda z: (z - 90) / 62
    for c in range(0, 360, 45):
        F.plate(trim if c % 90 else dark, "pelvis", F.trunk, [(zt(100.2), c - 21), (zt(100.2), c + 21), (zt(104.4), c + 21), (zt(104.4), c - 21)], lift=0.5, thick=1.0)
    F.middle(main, "pelvis", "front", [(0, 105.4), (4.6, 104.4), (5.4, 100.6), (3.0, 95), (0, 91.6)], lift=1.0, thick=1.2, crease=[(0, 105.4), (0, 91.6)], peak=1.2, wide=5)
    F.middle("glow", "pelvis", "front", [(0, 103.4), (1.8, 102.2), (0, 99.0)], lift=3.3, thick=0.4, rim=0.1)


def helmet_common(F, cap="primary", back="primary", ear="secondary", side_lift=0.4):
    """Skull, sides and ear housings; the face is each suit's own."""
    F.helmet_base()
    F.middle(back, "head", "back", [(0, 184.4), (5.4, 183.0), (8.3, 177.5), (8.6, 168), (6.6, 160.5), (0, 158.4)], lift=0.4, thick=0.9, crease=[(0, 180), (0, 158.4)], peak=0.7, wide=5)
    F.middle(cap, "head", "top", [(0, -8.4), (4.8, -7.6), (5.8, 0), (5.0, 7.4), (0, 8.6)], lift=0.45, thick=0.9, crease=[(0, -8.4), (0, 8.6)], peak=0.35, wide=3.2)
    F.pair(cap, "head", "side", [(-7.6, 176.6), (0, 180.6), (7.0, 179.0), (9.0, 173.0), (8.0, 166.0), (3.4, 160.6), (-1.6, 163.8), (-3.4, 170.8)], lift=side_lift, thick=0.9,
           crease=[(-7.6, 176.6), (8.6, 170.0)], peak=0.6, wide=4)
    for s in (1, -1):
        F.K.tube(ear, "head", (s * 8.8, 1.2, 169.6), (s * 11.6, 1.2, 169.6), 3.0, 2.5, 12)
        F.K.tube("glow", "head", (s * 11.4, 1.2, 169.6), (s * 11.9, 1.2, 169.6), 1.5, 1.3, 12)


def paragon_helm(F):
    helmet_common(F)
    F.middle("primary", "head", "front", [(0, 171.4), (2.6, 172.0), (8.3, 175.4), (7.7, 180.0), (4.6, 183.4), (0, 184.2)], lift=0.6, thick=1.1, crease=[(0, 171.4), (0, 180.0)], peak=0.9, wide=4.5)
    F.pair("glow", "head", "front", [(2.0, 168.7), (2.4, 171.4), (8.6, 174.9), (8.8, 172.2)], lift=0.1, thick=0.45, rim=0.1)
    F.middle("secondary", "head", "front", [(0, 170.4), (1.3, 170.6), (1.9, 168.2), (8.5, 171.6), (8.4, 166.6), (6.4, 162.6), (2.6, 163.6), (0, 163.0)], lift=0.5, thick=1.0,
             crease=[(8.4, 168.4), (2.4, 165.4), (0, 170.4)], peak=0.8, wide=3)
    F.middle("primary", "head", "front", [(0, 162.2), (2.8, 162.8), (6.4, 161.7), (5.4, 158.6), (2.6, 156.6), (0, 156.2)], lift=0.6, thick=1.1, crease=[(0, 162.2), (0, 156.2)], peak=0.7, wide=4)


def bulwark_helm(F):
    helmet_common(F, ear="accent", side_lift=0.9)
    F.middle("primary", "head", "front", [(0, 172.0), (7.8, 172.8), (8.6, 177.0), (6.0, 182.6), (0, 184.0)], lift=1.2, thick=1.5, rim=0.5, crease=[(8.4, 175), (0, 175.6)], peak=1.2, wide=5)
    F.middle("accent", "head", "front", [(0, 175.6), (1.5, 176.0), (1.3, 183.4), (0, 184.0)], lift=3.2, thick=0.9, rim=0.2)
    F.middle("glow", "head", "front", [(0, 171.8), (7.6, 172.4), (7.4, 169.6), (1.1, 169.0), (0.9, 164.0), (0, 163.6)], lift=0.1, thick=0.5, rim=0.1)
    F.pair("primary", "head", "front", [(1.7, 168.2), (7.8, 168.9), (8.3, 164.0), (6.6, 159.6), (1.7, 161.4)], lift=1.0, thick=1.4, rim=0.45, crease=[(1.7, 165), (8.2, 166)], peak=1.0, wide=4)
    F.middle("secondary", "head", "front", [(0, 162.8), (1.4, 160.6), (6.0, 158.9), (4.4, 156.2), (0, 155.6)], lift=1.3, thick=1.5, rim=0.4, crease=[(0, 162.8), (0, 155.6)], peak=0.8, wide=4)


def phantom_helm(F):
    helmet_common(F, back="dark", cap="primary")
    F.middle("primary", "head", "front", [(0, 169.4), (2.2, 171.6), (8.6, 176.0), (7.4, 181.0), (0, 184.2)], lift=0.9, thick=1.0, crease=[(0, 169.4), (0, 180.0)], peak=1.6, wide=4.0)
    F.pair("glow", "head", "front", [(1.5, 168.9), (2.4, 170.6), (8.8, 175.2), (8.7, 173.2)], lift=0.1, thick=0.45, rim=0.08)
    F.pair("secondary", "head", "front", [(0.5, 168.4), (1.6, 168.2), (8.6, 172.4), (8.2, 166.4), (3.2, 158.0), (0.5, 155.4)], lift=0.5, thick=0.9, crease=[(8.4, 170.0), (3.2, 164.0), (0.5, 156.0)], peak=1.3, wide=3.2)
    F.pair("primary", "head", "side", [(-9.0, 165.8), (-3.0, 168.8), (-2.2, 162.0), (-6.4, 157.4), (-9.6, 156.8)], lift=0.9, thick=0.7)


def solaris_helm(F):
    helmet_common(F, ear="accent")
    F.middle("primary", "head", "front", [(0, 171.0), (8.3, 173.0), (7.9, 179.6), (4.6, 183.4), (0, 184.2)], lift=0.6, thick=1.1, crease=[(0, 171.0), (0, 180.0)], peak=0.8, wide=5)
    F.middle("accent", "head", "front", [(0, 170.4), (1.2, 172.6), (8.6, 174.8), (8.4, 176.6), (2.0, 175.6), (0, 180.4)], lift=1.6, thick=0.8, rim=0.2, crease=[(0, 170.4), (0, 180.4)], peak=0.7, wide=3)
    F.pair("glow", "head", "front", [(1.4, 169.2), (1.8, 170.9), (8.4, 172.6), (8.3, 171.0)], lift=0.1, thick=0.45, rim=0.08)
    F.pair("primary", "head", "front", [(0.35, 170.0), (1.0, 168.4), (8.2, 170.2), (8.3, 165.6), (5.8, 159.0), (0.35, 155.4)], lift=0.6, thick=1.1, crease=[(8.3, 168), (3.4, 163.0), (0.35, 157)], peak=1.0, wide=3.6)
    for z in (165.6, 163.6, 161.6):
        F.pair("accent", "head", "front", [(1.6, z), (1.8, z + 0.9), (5.4, z + 2.0), (5.2, z + 1.1)], lift=1.9, thick=0.45, rim=0.12)


def tempest_helm(F):
    helmet_common(F, cap="secondary", back="secondary", ear="accent")
    F.middle("secondary", "head", "front", [(0, 175.6), (8.6, 172.6), (8.4, 178.0), (5.2, 183.2), (0, 184.2)], lift=0.7, thick=1.1, crease=[(0, 175.6), (0, 180.0)], peak=0.9, wide=5)
    F.middle("glow", "head", "front", [(0, 175.0), (8.8, 171.8), (8.7, 168.2), (0, 170.6)], lift=0.3, thick=0.6, rim=0.2, crease=[(0, 175), (0, 170.6)], peak=0.7, wide=5)
    F.pair("primary", "head", "front", [(3.0, 168.9), (8.5, 167.3), (7.8, 163.0), (5.2, 159.0), (3.4, 160.6)], lift=0.6, thick=1.0, crease=[(3.2, 165), (8.0, 164.6)], peak=0.8, wide=3)
    F.middle("dark", "head", "front", [(0, 169.8), (2.5, 169.1), (2.9, 160.4), (4.2, 157.4), (0, 156.0)], lift=0.9, thick=1.2, crease=[(0, 169.8), (0, 156)], peak=1.1, wide=3)
    for s in (1, -1):
        F.K.tube("accent", "head", (s * 2.6, -14.2, 160.8), (s * 3.8, -16.6, 159.8), 1.5, 1.3, 12)


HELMS = {"Paragon": paragon_helm, "Bulwark": bulwark_helm, "Phantom": phantom_helm, "Solaris": solaris_helm, "Tempest": tempest_helm}
STYLES = {
    "Paragon": dict(bulk=1.0, fold=1.0, chest="aero"),
    "Bulwark": dict(bulk=1.7, fold=1.1, chest="tank", pauldron=1.32, collar="secondary"),
    "Phantom": dict(bulk=0.75, fold=1.25, chest="blade", pauldron=0.86),
    "Solaris": dict(bulk=1.05, fold=1.0, chest="royal", pauldron=1.1, collar="accent"),
    "Tempest": dict(bulk=1.05, fold=1.0, chest="aero", pauldron=1.05),
}


def forge(kit, name, surface, P, world, body, materials, slot):
    F = Forge(kit, surface, P, world, body, materials, slot)
    chassis(F, STYLES[name])
    HELMS[name](F)
    return F
