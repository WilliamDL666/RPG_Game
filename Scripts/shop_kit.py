"""Shape kit for the shop fronts and the rooms behind their windows (blender_build_shops.py, blender_build_shop_rooms.py).

A Soup collects vertices with their own normal, UV and tint, so hard edges, chamfers that catch the light and per-part colours all
survive in one mesh. Centimetres. Design space is what somebody on the pavement sees: x to the right, z up, -y towards the street.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(os.path.dirname(SCRIPTS), "SourceArt", "City", "Shops")
WORK = os.path.join(os.path.dirname(SCRIPTS), "Saved", "ShopWork")
FONTS = "C:/Windows/Fonts/"


def srgb(h):
    """'#rrggbb' to 0..1 sRGB values, the way tints are stored."""
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)) if isinstance(h, str) else tuple(h[:3])


def linear(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in srgb(c))


# ---- the chamfered box, worked out once: three vertices to a corner, one for each side
_CORNER = [(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
_AT = {}
for _c in _CORNER:
    for _a in range(3):
        _AT[_c, _a] = len(_AT)
_FACES = []
for _a in range(3):
    _b, _d = (_a + 1) % 3, (_a + 2) % 3
    for _s in (-1, 1):
        q = []
        for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            c = [0, 0, 0]
            c[_a], c[_b], c[_d] = _s, u, v
            q.append(_AT[tuple(c), _a])
        _FACES.append(q if _s > 0 else q[::-1])
for _a in range(3):   # edges along axis a
    _b, _d = (_a + 1) % 3, (_a + 2) % 3
    for u in (-1, 1):
        for v in (-1, 1):
            c0, c1 = [0, 0, 0], [0, 0, 0]
            c0[_a], c1[_a] = -1, 1
            c0[_b] = c1[_b] = u
            c0[_d] = c1[_d] = v
            q = [_AT[tuple(c0), _b], _AT[tuple(c1), _b], _AT[tuple(c1), _d], _AT[tuple(c0), _d]]
            _FACES.append(q if u * v < 0 else q[::-1])
for c in _CORNER:
    q = [_AT[c, 0], _AT[c, 1], _AT[c, 2]]
    _FACES.append(q if c[0] * c[1] * c[2] > 0 else q[::-1])
_SIGN = np.array([c for c in _CORNER for _ in range(3)], float)
_SIDE = np.array([[1.0 if a == b else 0.0 for b in range(3)] for _ in _CORNER for a in range(3)])


def outward(v, n, faces):
    """Faces turned so that they look the way their normals point: Unreal does not draw backs."""
    out = [list(f) for f in faces]
    for size in {len(f) for f in out}:
        which = [i for i, f in enumerate(out) if len(f) == size]
        q = np.array([out[i] for i in which])
        p = v[q] - v[q[:, :1]]
        side = np.cross(p, np.roll(p, -1, 1)).sum(1)
        for i, back in zip(which, (side * n[q].sum(1)).sum(1) < 0):
            if back: out[i].reverse()
    return out


class Soup:
    def __init__(self):
        self.v, self.n, self.uv, self.uv2, self.c, self.f, self.m = [], [], [], [], [], [], []
        self.count, self.slots = 0, []
        self.stack = [Matrix.Identity(4)]

    # ---- placing: with s.at((x, y, z), yaw): everything inside is relative
    def at(self, pos=(0, 0, 0), yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
        soup, m = self, Matrix.Translation(pos) @ Euler((math.radians(roll), math.radians(pitch), math.radians(yaw)), "XYZ").to_matrix().to_4x4() @ Matrix.Scale(scale, 4)

        class Frame:
            def __enter__(_): soup.stack.append(soup.stack[-1] @ m)

            def __exit__(_, *a): soup.stack.pop()
        return Frame()

    def add(self, mat, v, n, faces, tint=(1, 1, 1), glow=0.0, uv=None, uv2=None, metres=100.0):
        """v, n: arrays (k, 3); uv: (k, 2) or None for flat projection in metres along the dominant side."""
        v, n = np.asarray(v, float), np.asarray(n, float)
        if uv is None:
            a = np.abs(n)
            side, top = a[:, 0] > np.maximum(a[:, 1], a[:, 2]), a[:, 2] > np.maximum(a[:, 0], a[:, 1])
            uv = np.where(side[:, None], v[:, [1, 2]], np.where(top[:, None], v[:, [0, 1]], v[:, [0, 2]])) / metres
        T = np.array(self.stack[-1])
        if mat not in self.slots:
            self.slots.append(mat)
        k, base = len(v), self.count
        self.v.append(v @ T[:3, :3].T + T[:3, 3])
        nn = n @ T[:3, :3].T
        self.n.append(nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9))
        self.uv.append(np.asarray(uv, float))
        self.uv2.append(np.zeros((k, 2)) if uv2 is None else np.asarray(uv2, float))
        t = np.asarray(tint if not isinstance(tint, str) else srgb(tint), float)
        c = np.empty((k, 4))
        c[:, :3] = t[..., :3]
        c[:, 3] = glow
        self.c.append(c)
        self.f += [[base + i for i in f] for f in outward(v, n, faces)]
        self.m += [self.slots.index(mat)] * len(faces)
        self.count += k

    # ---- solids
    def box(self, mat, at, size, bevel=1.0, tint=(1, 1, 1), glow=0.0, yaw=0.0, pitch=0.0, roll=0.0, uv=None):
        """uv 'long' turns the texture so that its u runs along the longest side (planks)."""
        size = np.maximum(np.asarray(size, float), 0.02)
        b = min(bevel, size.min() * 0.35)
        half = size / 2
        v = _SIGN * (half - b * (1 - _SIDE))
        n = _SIGN * _SIDE
        coords = None
        if uv == "long":
            # Each side gets its own spot of the texture, lengthwise.
            axis = int(size.argmax())
            others = [a for a in range(3) if a != axis]
            shift = (at[0] * 0.013 + at[1] * 0.029 + at[2] * 0.017) % 7
            a = np.abs(n)
            across = np.where(a[:, others[0]] > 0.5, v[:, others[1]], v[:, others[0]])
            coords = np.stack([v[:, axis] / 100 + shift, across / 100 + shift * 1.7], 1)
        with self.at(at, yaw, pitch, roll):
            if coords is None:   # project where the part really stands, so neighbouring blocks do not repeat
                w = v + np.asarray(at, float) if not (yaw or pitch or roll) else v
                a = np.abs(n)
                coords = np.where(a[:, [0]] > 0.5, w[:, [1, 2]], np.where(a[:, [2]] > 0.5, w[:, [0, 1]], w[:, [0, 2]])) / 100
            self.add(mat, v, n, _FACES, tint, glow, coords)

    def span(self, mat, x, y, z, **k):
        """Box from ranges: span('Metal', (x0, x1), (y0, y1), (z0, z1))."""
        self.box(mat, ((x[0] + x[1]) / 2, (y[0] + y[1]) / 2, (z[0] + z[1]) / 2), (abs(x[1] - x[0]), abs(y[1] - y[0]), abs(z[1] - z[0])), **k)

    def quad(self, mat, p, uv=((0, 0), (1, 0), (1, 1), (0, 1)), tint=(1, 1, 1), glow=0.0, uv2=None):
        """Four corners, anticlockwise from the bottom left as seen from the front."""
        p = np.asarray(p, float)
        n = np.cross(p[1] - p[0], p[3] - p[0])
        self.add(mat, p, np.tile(n / np.linalg.norm(n), (4, 1)), [[0, 1, 2, 3]], tint, glow, uv, uv2)

    def lathe(self, mat, at, profile, sides=24, axis=(0, 0, 1), tint=(1, 1, 1), glow=0.0, sharp=35.0, arc=360.0, start=0.0, tex=None):
        """Spins (radius, height) points. Corners sharper than `sharp` degrees stay hard."""
        prof = [(max(r, 0.001), h) for r, h in profile]
        rows = []   # (r, h, nr, nh); hard corners appear twice
        seg = []
        for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
            d = math.hypot(r1 - r0, h1 - h0) or 1
            seg.append(((h1 - h0) / d, -(r1 - r0) / d))
        links = []
        for i, (r, h) in enumerate(prof):
            a, b = seg[i - 1] if i else None, seg[i] if i < len(seg) else None
            if a and b and a[0] * b[0] + a[1] * b[1] > math.cos(math.radians(sharp)):
                rows.append((r, h, a[0] + b[0], a[1] + b[1]))
                links.append((len(rows) - 1, len(rows) - 1))
            else:
                first = len(rows)
                if a: rows.append((r, h, *a))
                if b: rows.append((r, h, *b))
                links.append((first, len(rows) - 1))
        ring = sides + 1
        ang = np.radians(start) + np.linspace(0, math.radians(arc), ring)
        ca, sa = np.cos(ang), np.sin(ang)
        v, n, uv = [], [], []
        length = 0
        for i, (r, h, nr, nh) in enumerate(rows):
            if i: length += math.hypot(r - rows[i - 1][0], h - rows[i - 1][1])
            v.append(np.stack([ca * r, sa * r, np.full(ring, h)], 1))
            n.append(np.stack([ca * nr, sa * nr, np.full(ring, nh)], 1))
            u = np.linspace(0, 1, ring)
            uv.append(np.stack([u, np.full(ring, (h - prof[0][1]) / ((prof[-1][1] - prof[0][1]) or 1))], 1) if tex else np.stack([u * 6.28 * max(p[0] for p in prof) / 100, np.full(ring, length / 100)], 1))
        faces = []
        for (_, p), (q, _) in zip(links, links[1:]):
            for i in range(sides):
                faces.append([p * ring + i, p * ring + i + 1, q * ring + i + 1, q * ring + i])
        uv = np.concatenate(uv)
        if tex:   # (u0, v0, u1, v1) wraps round
            uv = np.stack([tex[0] + (tex[2] - tex[0]) * uv[:, 0], tex[1] + (tex[3] - tex[1]) * uv[:, 1]], 1)
        d = Vector(axis).normalized()
        turn = Matrix.Translation(at) @ (Matrix() if d.z > 0.9999 else d.to_track_quat("Z", "Y").to_matrix().to_4x4())
        self.stack.append(self.stack[-1] @ turn)
        self.add(mat, np.concatenate(v), np.concatenate(n), faces, tint, glow, uv)
        self.stack.pop()

    def tube(self, mat, a, b, r, r1=None, sides=12, **k):
        a, b = Vector(a), Vector(b)
        d = b - a
        r1 = r if r1 is None else r1
        self.lathe(mat, a, [(0, 0), (r, 0), (r1, d.length), (0, d.length)], sides, d, **k)

    def ball(self, mat, at, r, squash=1.0, sides=14, **k):
        half = max(4, sides // 2)
        self.lathe(mat, at, [(r * math.sin(math.pi * i / half), -r * squash * math.cos(math.pi * i / half)) for i in range(half + 1)], sides, sharp=80, **k)

    def ring(self, mat, at, r, thick, axis=(0, 0, 1), sides=40, tubes=8, **k):
        """A torus."""
        self.lathe(mat, at, [(r + thick * math.cos(2 * math.pi * i / tubes), thick * math.sin(2 * math.pi * i / tubes)) for i in range(tubes + 1)], sides, axis, sharp=80, **k)

    def wire(self, mat, points, r, sides=8, tint=(1, 1, 1), glow=0.0, closed=False):
        """A round section carried along a path: neon, cables, brackets, handles."""
        P = [Vector(p) for p in points]
        if closed: P = P + [P[0]]
        rows, up = [], None
        for i, p in enumerate(P):
            if closed and i in (0, len(P) - 1): d = (P[1] - P[-2])
            else: d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
            d = d.normalized() if d.length else Vector((0, 0, 1))
            if up is None: up = d.orthogonal().normalized()
            up = (up - d * up.dot(d))
            up = up.normalized() if up.length > 1e-4 else d.orthogonal().normalized()
            w = d.cross(up)
            rows.append([(up * math.cos(2 * math.pi * j / sides) + w * math.sin(2 * math.pi * j / sides)) for j in range(sides)])
        v = np.array([p + o * r for p, row in zip(P, rows) for o in row])
        n = np.array([o for row in rows for o in row])
        faces = [[i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j] for i in range(len(P) - 1) for j in range(sides)]
        uv = np.tile([[0.5, 0.5]], (len(v), 1))
        self.add(mat, v, n, faces, tint, glow, uv)
        if not closed:
            for p, o in ((P[0], P[0] - P[1]), (P[-1], P[-1] - P[-2])):
                self.ball(mat, p, r * 0.98, sides=sides, tint=tint, glow=glow)

    def mould(self, mat, profile, x, axis="x", tint=(1, 1, 1), glow=0.0, caps=True, sharp=30.0):
        """A moulding: the (out, up) profile, drawn from bottom to top with the street side out, pulled along x.
        out is metres towards the street as positive centimetres (y = -out)."""
        pts = [(-o, z) for o, z in profile]
        rows, seg = [], []
        for (y0, z0), (y1, z1) in zip(pts, pts[1:]):
            d = math.hypot(y1 - y0, z1 - z0) or 1
            seg.append((-(z1 - z0) / d, (y1 - y0) / d))
        links = []
        for i, (y, z) in enumerate(pts):
            a, b = seg[i - 1] if i else None, seg[i] if i < len(seg) else None
            if a and b and a[0] * b[0] + a[1] * b[1] > math.cos(math.radians(sharp)):
                rows.append((y, z, a[0] + b[0], a[1] + b[1]))
                links.append((len(rows) - 1, len(rows) - 1))
            else:
                first = len(rows)
                if a: rows.append((y, z, *a))
                if b: rows.append((y, z, *b))
                links.append((first, len(rows) - 1))
        v = np.array([(x[e], y, z) for y, z, _, _ in rows for e in (0, 1)])
        n = np.array([(0, ny, nz) for _, _, ny, nz in rows for e in (0, 1)])
        run = np.cumsum([0] + [math.hypot(rows[i][0] - rows[i - 1][0], rows[i][1] - rows[i - 1][1]) for i in range(1, len(rows))])
        uv = np.array([(x[e] / 100, run[i] / 100) for i in range(len(rows)) for e in (0, 1)])
        faces = [[2 * p, 2 * p + 1, 2 * q + 1, 2 * q] for (_, p), (q, _) in zip(links, links[1:])]
        self.add(mat, v, n, faces, tint, glow, uv)
        if caps:
            for e, s in ((0, -1), (1, 1)):
                ring = [(x[e], y, z) for y, z in pts]
                order = list(range(len(ring)))
                self.add(mat, np.array(ring), np.tile([[s, 0, 0]], (len(ring), 1)), [order if s < 0 else order[::-1]], tint, glow)

    def mesh_part(self, mat, mesh, tint=(1, 1, 1), glow=0.0, uv=None):
        """Takes over a finished Blender mesh, corner by corner."""
        co = np.array([v.co for v in mesh.vertices])
        idx = np.array([l.vertex_index for l in mesh.loops])
        nor = np.array([c.vector for c in mesh.corner_normals])
        self.add(mat, co[idx], nor, [list(p.loop_indices) for p in mesh.polygons], tint, glow, None if uv is None else np.tile([uv], (len(idx), 1)))

    _fonts = {}

    def text(self, mat, body, at, size, font, depth=2.0, bevel=0.0, tint=(1, 1, 1), glow=0.0, side=None, align="CENTER", spacing=1.0, fit=None, uv=(0.5, 0.5), italic=0.0, curve=0.0, bold=0.0):
        """Letters standing in the wall plane, facing the street. `at` = middle of the baseline (or its left end) at the back of the letter.
        side: (material, tint, glow) for the returns. fit: longest width allowed. curve: neon tubes of this radius instead of solid letters. Returns the width."""
        cu = bpy.data.curves.new("t", "FONT")
        path = FONTS + font
        cu.font = Soup._fonts.get(path) or Soup._fonts.setdefault(path, bpy.data.fonts.load(path))
        cu.body, cu.align_x, cu.size, cu.space_character, cu.shear, cu.offset = body, align, size, spacing, italic, bold
        cu.resolution_u = 5
        cu.extrude = 0 if curve else max(depth / 2 - bevel, 0.01)
        cu.bevel_depth, cu.bevel_resolution = curve or bevel, 2 if curve else 1
        if curve: cu.fill_mode = "NONE"
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        co = np.array([v.co for v in mesh.vertices]) if len(mesh.vertices) else np.zeros((1, 3))
        width, k = co[:, 0].max() - co[:, 0].min(), 1.0
        if fit and width > fit: k = fit / width
        # Font x, y, z(front) -> design x, z, -y
        mesh.transform(Matrix(((k, 0, 0, at[0]), (0, 0, -1, at[1] - depth / 2 if not curve else at[1]), (0, k, 0, at[2]), (0, 0, 0, 1))))
        mesh.update()
        if side:
            front = [p.index for p in mesh.polygons if p.normal.y < -0.9]
            rest = [p.index for p in mesh.polygons if p.normal.y >= -0.9 and p.normal.y < 0.98]
            self._faces(mat, mesh, front, tint, glow, uv)
            self._faces(side[0], mesh, rest, side[1], side[2], uv)
        else:
            self._faces(mat, mesh, [p.index for p in mesh.polygons if curve or p.normal.y < 0.98], tint, glow, uv)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(mesh)
        bpy.data.curves.remove(cu)
        return width * k

    def _faces(self, mat, mesh, keep, tint, glow, uv):
        co = np.array([v.co for v in mesh.vertices])
        nor = np.array([c.vector for c in mesh.corner_normals])
        v, n, f = [], [], []
        for i in keep:
            p = mesh.polygons[i]
            f.append(list(range(len(v), len(v) + p.loop_total)))
            for l in p.loop_indices:
                v.append(co[mesh.loops[l].vertex_index])
                n.append(nor[l] if abs(p.normal.y) < 0.9 else p.normal)
        if v:
            self.add(mat, np.array(v), np.array(n), f, tint, glow, None if uv is None else np.tile([uv], (len(v), 1)))

    # ---- to Blender
    def build(self, name, flip_width=None):
        """flip_width: turns the part half round and shifts it, so that after the import into Unreal x runs along the wall from 0 and the street is at -y."""
        v, n = np.concatenate(self.v), np.concatenate(self.n)
        if flip_width is not None:
            v = v * (-1, -1, 1) + (flip_width, 0, 0)
            n = n * (-1, -1, 1)
        mesh = bpy.data.meshes.new(name)
        total = sum(map(len, self.f))
        mesh.vertices.add(len(v))
        mesh.vertices.foreach_set("co", v.astype(np.float32).ravel())
        mesh.loops.add(total)
        loops = np.fromiter((i for f in self.f for i in f), np.int32, total)
        mesh.loops.foreach_set("vertex_index", loops)
        sizes = np.fromiter(map(len, self.f), np.int32, len(self.f))
        mesh.polygons.add(len(self.f))
        mesh.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32))
        mesh.polygons.foreach_set("material_index", np.array(self.m, np.int32))
        mesh.update(calc_edges=True)
        for layer, data in (("UVMap", self.uv), ("Extra", self.uv2)):
            mesh.uv_layers.new(name=layer).data.foreach_set("uv", np.concatenate(data)[loops].astype(np.float32).ravel())
        col = mesh.color_attributes.new("Tint", "BYTE_COLOR", "CORNER")
        col.data.foreach_set("color_srgb", np.clip(np.concatenate(self.c)[loops], 0, 1).astype(np.float32).ravel())
        mesh.polygons.foreach_set("use_smooth", np.ones(len(self.f), bool))
        mesh.normals_split_custom_set_from_vertices(n.astype(np.float32).tolist())
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def use_gpu():
    """Cycles on the graphics card where possible."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            return kind
    return "CPU"


def image_material(name, image=None, rough=0.5, metal=0.0, emit=0.0, coat=0.0, bump=0.0, color=None, spec=0.5):
    """Principled material whose colour is the vertex tint times an optional image; alpha of the tint = glow."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    tint = t.nodes.new("ShaderNodeVertexColor")
    tint.layer_name = "Tint"
    out = tint.outputs["Color"]
    if image:
        tex = t.nodes.new("ShaderNodeTexImage")
        tex.image = image
        image.alpha_mode = "CHANNEL_PACKED"
        mix = t.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1
        colors = [i for i in mix.inputs if i.type == "RGBA"]
        t.links.new(out, colors[0])
        t.links.new(tex.outputs["Color"], colors[1])
        out = next(o for o in mix.outputs if o.type == "RGBA")
    t.links.new(out, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = rough, metal
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Specular IOR Level"].default_value = spec
    if emit:
        t.links.new(out, p.inputs["Emission Color"])
        mul = t.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = emit
        t.links.new(tint.outputs["Alpha"], mul.inputs[0])
        if image:   # the picture says where it is lit
            lit = t.nodes.new("ShaderNodeMath")
            lit.operation = "MULTIPLY"
            t.links.new(mul.outputs[0], lit.inputs[0])
            t.links.new(tex.outputs["Alpha"], lit.inputs[1])
            mul = lit
        t.links.new(mul.outputs[0], p.inputs["Emission Strength"])
    if bump:
        noise = t.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 0.15
        noise.inputs["Detail"].default_value = 6
        geo = t.nodes.new("ShaderNodeNewGeometry")
        t.links.new(geo.outputs["Position"], noise.inputs["Vector"])
        b = t.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 1
        t.links.new(noise.outputs["Fac" if "Fac" in noise.outputs else 0], b.inputs["Height"])
        t.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return m


# ---- the shops: width, depth and height of the room behind the glass, the door opening (x0, x1) and the place of the room in the atlas
GLASS_Y, DOOR_Y, HEAD = -62.0, -14.0, 430.0     # glass plane, recessed door plane, top of the glass
EYE, EYE_Z = 600.0, 175.0                         # the rooms are painted as seen from this far in front of the glass, at this height
SHOPS = {
    "Deli": dict(w=1000, d=430, door=(560, 690)), "Pharmacy": dict(w=1000, d=430, door=(415, 585)), "Bank": dict(w=1000, d=450, door=(415, 585)),
    "Showroom": dict(w=1000, d=450, door=(680, 850)), "Hotel": dict(w=1000, d=480, door=(400, 600)), "Lobby": dict(w=1000, d=520, door=(385, 615)),
    "Phones": dict(w=800, d=400, door=(315, 485)), "Sneakers": dict(w=800, d=400, door=(590, 710)), "Books": dict(w=800, d=400, door=(340, 460)),
    "Laundry": dict(w=800, d=380, door=(70, 190)), "Coffee": dict(w=500, d=390, door=(340, 455)), "Pizza": dict(w=500, d=370, door=(45, 160)),
    "Noodles": dict(w=500, d=360, door=(340, 455)), "Flowers": dict(w=500, d=340, door=(45, 160)), "Tea": dict(w=500, d=350, door=(340, 455)),
    "Barber": dict(w=500, d=360, door=(45, 160)),
}
for _i, _k in enumerate(SHOPS): SHOPS[_k]["slot"] = _i
# Greenery and hanging lamps are cut-outs for the window shader, each standing at the nearest of its room's planes (cm behind the glass, near to far,
# eight at most). M_ShopInterior meets these planes exactly, without walking, so leaves and lamps keep a clean outline.
PLANES = {"Coffee": (24, 34, 272, 350), "Books": (44, 180, 235, 305), "Deli": (57,), "Pizza": (230,), "Phones": (50, 160, 265, 330), "Bank": (38, 150, 330),
          "Noodles": (36, 182, 240), "Flowers": (33, 52, 162, 214, 258, 282, 303), "Laundry": (56,), "Hotel": (24, 38, 230, 330, 358, 430), "Lobby": (52, 519),
          "Barber": (34, 160, 250, 300), "Tea": (185, 225)}


def atlas_layout(W=8192, H=4096, density=2.0, small=0.5, gap=8):
    """Where every room lies in the atlas: 'full' = the whole view, 'back' = the same without the window display, at half size.
    Returns {name: {"full": (x, y, w, h), "back": (...)}} in pixels from the top left."""
    jobs = []
    for name, s in SHOPS.items():
        jobs += [(name, "full", round(s["w"] * density), round(HEAD * density)), (name, "back", round(s["w"] * density * small), round(HEAD * density * small))]
    jobs.sort(key=lambda j: (-j[3], -j[2]))
    out, x, y, row = {k: {} for k in SHOPS}, gap, gap, 0
    rows = []
    for name, kind, w, h in jobs:
        spot = next((r for r in rows if r[2] >= h and r[0] + w + gap <= W), None)
        if not spot:
            top = rows[-1][1] + rows[-1][2] + 2 * gap if rows else gap
            spot = [gap, top, h]
            rows.append(spot)
        out[name][kind] = (spot[0], spot[1], w, h)
        spot[0] += w + 2 * gap
    used = rows[-1][1] + rows[-1][2] + gap
    assert used <= H, "atlas too small: %d" % used
    return out
