"""Set building for the rooms behind the shop windows: printed goods, surfaces, light and furniture (used by blender_build_shop_rooms.py)."""
import json
import math
import os
import random

import bpy
import numpy as np
from mathutils import Vector

from shop_kit import ART, HEAD, PLANES, SHOPS, Soup, linear, srgb

RECT = json.load(open(os.path.join(ART, "atlas.json")))
WHITE, BLACK = "#f4f2ee", "#17181a"
WARM, SOFT, COOL = (1.0, 0.72, 0.42), (1.0, 0.86, 0.68), (0.90, 0.96, 1.0)


def cell(name, i, cols, rows=1):
    """One field of a printed sheet; rows counted from the top."""
    u0, v0, u1, v1 = RECT["goods"][name]
    c, r = i % cols, (i // cols) % rows
    w, h = (u1 - u0) / cols, (v1 - v0) / rows
    e = 0.03
    return u0 + (c + e) * w, v1 - (r + 1 - e) * h, u0 + (c + 1 - e) * w, v1 - (r + e) * h


def corners(r):
    return (r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])


# ---------------------------------------------------------------------------------------------------- surfaces
def surface(name, kind, a, b=None, c=None, size=30.0, rough=0.4, plane="xy", bump=0.0):
    """Procedural floors and walls. kind: plain, checker, tile (brick bond), grid (stack bond), planks, slats, marble, concrete, terrazzo, carpet."""
    m = bpy.data.materials.get(name)
    if m: return name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    col = lambda h: (*linear(h), 1)

    def node(kind, **k):
        n = t.nodes.new(kind)
        for key, v in k.items(): setattr(n, key, v)
        return n
    geo = node("ShaderNodeNewGeometry")
    sep, com = node("ShaderNodeSeparateXYZ"), node("ShaderNodeCombineXYZ")
    t.links.new(geo.outputs["Position"], sep.inputs[0])
    for i, axis in enumerate(plane): t.links.new(sep.outputs["xyz".index(axis)], com.inputs[i])
    P = com.outputs[0]

    def noise(scale, detail=5, stretch=None):
        n = node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        src = P
        if stretch:
            v = node("ShaderNodeVectorMath", operation="MULTIPLY")
            v.inputs[1].default_value = stretch
            t.links.new(P, v.inputs[0])
            src = v.outputs[0]
        t.links.new(src, n.inputs["Vector"])
        return n.outputs[0]

    def ramp(fac, stops):
        r = node("ShaderNodeValToRGB")
        el = r.color_ramp.elements
        while len(el) < len(stops): el.new(0.5)
        for e, (at, h) in zip(el, stops): e.position, e.color = at, col(h)
        t.links.new(fac, r.inputs[0])
        return r.outputs[0]

    def blend(x, y, fac, mode="MULTIPLY"):
        n = node("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        cs = [i for i in n.inputs if i.type == "RGBA"]
        next(i for i in n.inputs if i.type == "VALUE").default_value = fac
        t.links.new(x, cs[0])
        t.links.new(y, cs[1])
        return next(o for o in n.outputs if o.type == "RGBA")
    b, c = b or a, c or "#8d8a84"
    out = None
    if kind == "checker":
        n = node("ShaderNodeTexChecker")
        n.inputs["Scale"].default_value = 1 / size
        n.inputs["Color1"].default_value, n.inputs["Color2"].default_value = col(a), col(b)
        shift = node("ShaderNodeVectorMath", operation="ADD")
        shift.inputs[1].default_value = (0.01, 0.01, 0.01)
        t.links.new(P, shift.inputs[0])
        t.links.new(shift.outputs[0], n.inputs["Vector"])
        out = n.outputs["Color"]
    elif kind in ("tile", "grid", "planks", "slats"):
        n = node("ShaderNodeTexBrick", offset=0.5 if kind in ("tile", "planks") else 0.0)
        wide, tall, gap = {"tile": (size, size / 2, 0.35), "grid": (size, size, 0.35), "planks": (size * 9, size, 0.18), "slats": (5000, size, size * 0.22)}[kind]
        n.inputs["Scale"].default_value = 1
        n.inputs["Color1"].default_value, n.inputs["Color2"].default_value, n.inputs["Mortar"].default_value = col(a), col(b), col(c)
        n.inputs["Mortar Size"].default_value, n.inputs["Brick Width"].default_value, n.inputs["Row Height"].default_value = gap, wide, tall
        n.inputs["Mortar Smooth"].default_value = 0.1
        t.links.new(P, n.inputs["Vector"])
        out = n.outputs["Color"]
        if kind in ("planks", "slats"):
            out = blend(out, ramp(noise(0.09, 7, (0.05, 1, 1)), ((0.3, "#8f8378"), (0.7, "#ffffff"))), 0.85)
    elif kind == "marble":
        n = noise(0.012, 9)
        w = node("ShaderNodeTexWave")
        w.inputs["Scale"].default_value, w.inputs["Distortion"].default_value, w.inputs["Detail"].default_value, w.inputs["Detail Scale"].default_value = 0.004, 14, 6, 1.6
        t.links.new(P, w.inputs["Vector"])
        vein = "#" + "".join("%02x" % round(255 * (0.55 * p + 0.45 * q)) for p, q in zip(srgb(a), srgb(b)))
        out = ramp(w.outputs[1], ((0.0, vein), (0.07, a), (1.0, a)))
        out = blend(out, ramp(n, ((0.3, "#c9c6c2"), (0.65, "#ffffff"))), 0.8)
        if size:
            g = node("ShaderNodeTexBrick", offset=0.0)
            g.inputs["Scale"].default_value = 1
            for k in ("Color1", "Color2"): g.inputs[k].default_value = (1, 1, 1, 1)
            g.inputs["Mortar"].default_value = (0.45, 0.43, 0.4, 1)
            g.inputs["Mortar Size"].default_value, g.inputs["Brick Width"].default_value, g.inputs["Row Height"].default_value = 0.25, size, size
            t.links.new(P, g.inputs["Vector"])
            out = blend(out, g.outputs["Color"], 1)
    elif kind == "terrazzo":
        v = node("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = 0.35
        t.links.new(P, v.inputs["Vector"])
        s = node("ShaderNodeSeparateColor")
        t.links.new(v.outputs["Color"], s.inputs[0])
        out = ramp(s.outputs[0], ((0.0, b), (0.18, b), (0.2, c), (0.34, c), (0.36, a), (1.0, a)))
    else:   # plain, concrete, carpet
        out = ramp(noise({"concrete": 0.02, "carpet": 0.6}.get(kind, 0.01), 8), ((0.3, b), (0.7, a)))
    t.links.new(out, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    return name


def tinted(name, rough=0.5, metal=0.0, coat=0.0, emit=0.0, goods=None, glass=0.0, spec=0.5, grain=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    tint = t.nodes.new("ShaderNodeVertexColor")
    tint.layer_name = "Tint"
    out = tint.outputs["Color"]
    if goods:
        img = t.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(os.path.join(ART, goods), check_existing=True)
        img.image.alpha_mode = "CHANNEL_PACKED"
        n = t.nodes.new("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", "MULTIPLY"
        next(i for i in n.inputs if i.type == "VALUE").default_value = 1
        cs = [i for i in n.inputs if i.type == "RGBA"]
        t.links.new(out, cs[0])
        t.links.new(img.outputs["Color"], cs[1])
        out = next(o for o in n.outputs if o.type == "RGBA")
    if grain:   # fibres run along u
        uv, stretch, n, r, mul = (t.nodes.new(k) for k in ("ShaderNodeUVMap", "ShaderNodeVectorMath", "ShaderNodeTexNoise", "ShaderNodeValToRGB", "ShaderNodeMix"))
        stretch.operation = "MULTIPLY"
        stretch.inputs[1].default_value = (1.6, 34, 1)
        n.inputs["Detail"].default_value, n.inputs["Scale"].default_value = 6, 1
        el = r.color_ramp.elements
        el[0].position, el[0].color, el[1].position, el[1].color = 0.32, (0.42, 0.36, 0.32, 1), 0.66, (1, 1, 1, 1)
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        next(i for i in mul.inputs if i.type == "VALUE").default_value = 1
        cs = [i for i in mul.inputs if i.type == "RGBA"]
        uv.uv_map = "UVMap"
        t.links.new(uv.outputs[0], stretch.inputs[0])
        t.links.new(stretch.outputs[0], n.inputs["Vector"])
        t.links.new(n.outputs[0], r.inputs[0])
        t.links.new(out, cs[0])
        t.links.new(r.outputs[0], cs[1])
        out = next(o for o in mul.outputs if o.type == "RGBA")
    t.links.new(out, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value, p.inputs["Coat Weight"].default_value = rough, metal, coat
    p.inputs["Specular IOR Level"].default_value = spec
    if emit:
        t.links.new(out, p.inputs["Emission Color"])
        mul = t.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = emit
        t.links.new(tint.outputs["Alpha"], mul.inputs[0])
        t.links.new(mul.outputs[0], p.inputs["Emission Strength"])
    if glass:   # a thin clear sheet: mostly see-through, mirror-like at the edge
        clear, gloss, mixer, fres = (t.nodes.new(k) for k in ("ShaderNodeBsdfTransparent", "ShaderNodeBsdfGlossy", "ShaderNodeMixShader", "ShaderNodeFresnel"))
        clear.inputs[0].default_value = (0.93, 0.97, 0.96, 1)
        gloss.inputs["Roughness"].default_value = 0.02
        fres.inputs[0].default_value = glass
        t.links.new(fres.outputs[0], mixer.inputs[0])
        t.links.new(clear.outputs[0], mixer.inputs[1])
        t.links.new(gloss.outputs[0], mixer.inputs[2])
        t.links.new(mixer.outputs[0], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])


# ---------------------------------------------------------------------------------------------------- the set builder
STORE = ("v", "n", "uv", "uv2", "c", "f", "m", "count", "slots")


def loose(build):
    """For things one can walk round: they are left out of the second picture, which shows what is behind them."""
    def wrapped(self, *a, **k):
        with self.apart(): return build(self, *a, **k)
    return wrapped


class Room(Soup):
    """x 0..w, y from the glass (0) into the shop, z 0..HEAD. Everything built after `front` belongs to the window display."""

    def __init__(self, name):
        super().__init__()
        s = SHOPS[name]
        self.w, self.d, self.door = s["w"], s["d"], s["door"]
        self.rng = random.Random(name)
        self.lamps, self.parts, self.slot_lists = [], [], []
        self.spare, self.away = {k: getattr(Soup(), k) for k in STORE}, 0
        self.card, self.planes = None, PLANES.get(name, ())

    def add(self, mat, v, n, faces, tint=(1, 1, 1), glow=0.0, uv=None, uv2=None, metres=100.0):
        # The second UV tells the depth picture where a thing pretends to be (see `flat`).
        if self.card is not None: uv2 = np.tile((self.card / 600.0, 1.0), (len(v), 1))
        super().add(mat, v, n, faces, tint, glow, uv, uv2, metres)

    def flat(self, y):
        """Greenery counts as a cut-out standing at depth y. With a depth for every leaf the view rays slip between them and the crown
        falls apart into shreds; a flat one keeps its shape from everywhere. It stands at the nearest of the room's PLANES (shop_kit), which
        the shader knows. The outermost `flat` counts."""
        room = self

        class Flat:
            def __enter__(_):
                _.was = room.card
                if room.card is None: room.card = min(room.planes, key=lambda p: abs(p - y)) if room.planes else y

            def __exit__(_, *a): room.card = _.was
        return Flat()

    def swap(self):
        now = {k: getattr(self, k) for k in STORE}
        self.__dict__.update(self.spare)
        self.spare = now

    def apart(self):
        room = self

        class Apart:
            def __enter__(_):
                room.away += 1
                if room.away == 1: room.swap()

            def __exit__(_, *a):
                room.away -= 1
                if room.away == 0: room.swap()
        return Apart()

    def front(self):
        """From here on: the window display. The room itself becomes the first part, its loose things the second."""
        for name in ("Room", "Loose"):
            if self.v:
                self.parts.append(self.build(name))
                self.slot_lists.append(self.slots)
            self.swap()
        self.away = 99   # the display is loose anyway
        self.__dict__.update({k: getattr(Soup(), k) for k in STORE})

    def box(self, mat, at, size, bevel=1.0, tint=(1, 1, 1), glow=0.0, yaw=0.0, pitch=0.0, roll=0.0, uv=None):
        super().box(mat, at, size, bevel, tint, glow, yaw, pitch, roll, uv or ("long" if mat == "Wood" else None))

    # ---- walls
    def shell(self, floor, back, sides, ceiling="Paint", top=HEAD, side_tint=(1, 1, 1), ceil_tint=(0.9, 0.9, 0.9), back_tint=(1, 1, 1)):
        w, d = self.w, self.d
        self.quad(floor, [(0, -80, 0), (w, -80, 0), (w, d, 0), (0, d, 0)])
        self.quad(back, [(0, d, 0), (w, d, 0), (w, d, top), (0, d, top)], tint=back_tint)
        self.quad(sides, [(0, -80, 0), (0, d, 0), (0, d, top), (0, -80, top)], tint=side_tint)
        self.quad(sides, [(w, d, 0), (w, -80, 0), (w, -80, top), (w, d, top)], tint=side_tint)
        self.quad(ceiling, [(0, d, top), (w, d, top), (w, -80, top), (0, -80, top)], tint=ceil_tint)

    # ---- light
    def area(self, at, size, light, color=SOFT, aim=(0, 0, -1), spread=180):
        """light = brightness of the panel itself (1 = a white wall in good light)."""
        self.lamps.append((at, size, light, color, aim, spread))

    def panel(self, x, y, wx, wy, light=6, color=COOL, z=HEAD - 2, frame=WHITE):
        """A lit ceiling panel."""
        self.box("Paint", (x, y, z), (wx + 6, wy + 6, 5), tint=srgb(frame))
        self.box("Emit", (x, y, z - 2.5), (wx, wy, 1), tint=color, glow=min(1, light / 20))
        self.area((x, y, z - 4), (wx, wy), light, color)

    def strip(self, a, b, r=0.8, light=12, color=SOFT):
        self.tube("Emit", a, b, r, sides=6, tint=color, glow=min(1, light / 20))

    @loose
    def spots(self, xs, y, aim_y, z=HEAD - 30, light=160, color=SOFT, target_z=100, spread=70, size=9, body=BLACK):
        """Track lights: a rail and little cylinders."""
        self.box("Paint", (sum(xs) / len(xs), y, z + 18), (max(xs) - min(xs) + 60, 3, 3), tint=srgb(body))
        for x in xs:
            d = Vector((0, aim_y - y, target_z - z)).normalized()
            p = Vector((x, y, z))
            self.tube("Paint", p, p + Vector((0, 0, 18)), 0.8, sides=6, tint=srgb(body))
            self.tube("Paint", p - d * 8, p + d * 7, 4.5, tint=srgb(body))
            self.tube("Emit", p + d * 7, p + d * 7.4, 3.8, tint=color, glow=1)
            self.area(p + d * 9, (size, size), light, color, d, spread)

    @loose
    def pendant(self, at, drop, r=14, kind="globe", tint="#22252a", color=WARM, light=8):
        """Hangs from the ceiling at (x, y); drop = how far down the lamp sits."""
        with self.flat(at[1]): self.lamp(at, drop, r, kind, tint, color, light)

    def lamp(self, at, drop, r, kind, tint, color, light):
        x, y = at
        z = HEAD - drop
        self.tube("Paint", (x, y, z), (x, y, HEAD), 0.5, sides=6, tint=srgb(BLACK))
        self.tube("Paint", (x, y, HEAD - 3), (x, y, HEAD), 5, sides=12, tint=srgb(BLACK))
        if kind == "globe":
            self.ball("Emit", (x, y, z), r, tint=color, glow=light / 20)
            self.tube("Metal", (x, y, z + r * 0.9), (x, y, z + r * 1.3), r * 0.3, tint=srgb("#b98a4a"))
        elif kind == "dome":
            prof = [(r * math.sin(t), r * 0.8 * math.cos(t)) for t in [i * math.pi / 2 / 8 for i in range(9)]]
            self.lathe("Gloss", (x, y, z), prof, tint=srgb(tint))
            self.lathe("Paint", (x, y, z - 0.4), [(p[0] * 0.97, p[1] * 0.97) for p in prof[::-1]], tint=srgb("#f2ead9"))
            self.ball("Emit", (x, y, z + r * 0.2), r * 0.32, tint=color, glow=1)
        elif kind == "cone":
            self.lathe("Metal", (x, y, z), [(r, 0), (r * 0.9, 4), (r * 0.16, r * 1.5), (0, r * 1.6)], tint=srgb(tint))
            self.ball("Emit", (x, y, z + 3), r * 0.34, tint=color, glow=1)
        elif kind == "lantern":
            prof = [(r * (0.45 + 0.55 * math.sin(math.pi * (0.12 + 0.76 * i / 12))), -r * 0.85 + 1.7 * r * i / 12) for i in range(13)]
            self.lathe("Emit", (x, y, z), prof, 20, tint=color, glow=light / 20)
            for h in (-1, 1): self.tube("Metal", (x, y, z + h * r * 0.85 - 2), (x, y, z + h * r * 0.85 + 2), r * 0.62, tint=srgb("#a9843f"))
            for i in range(1, 12): self.ring("Paint", (x, y, z + prof[i][1]), prof[i][0] + 0.1, 0.25, sides=20, tubes=4, tint=srgb("#5b1a14") if color[1] < 0.5 else srgb("#c08a4a"))
        elif kind == "bulb":
            self.ball("Emit", (x, y, z), r * 0.4, 1.3, tint=color, glow=1)
            self.tube("Metal", (x, y, z + r * 0.45), (x, y, z + r * 0.9), r * 0.2, tint=srgb("#b98a4a"))
        if kind != "globe" or light > 4: self.area((x, y, z - r - 3), (r, r), 40 if kind in ("cone", "dome") else 16, color)

    # ---- furniture
    def shelves(self, x, y, z, rows, depth=34, mat="Wood", tint=(1, 1, 1), back=None, led=None, side=True, thick=2.5):
        """Unit against y (its back), x range, z range. Returns [(x0, x1, front y, board top, clear height)]."""
        x0, x1 = x
        z0, z1 = z
        step = (z1 - z0) / rows
        if side:
            for s in (x0, x1): self.box(mat, (s, y - depth / 2, (z0 + z1) / 2), (thick, depth, z1 - z0), 0.4, tint)
        if back: self.box("Paint", ((x0 + x1) / 2, y - 0.6, (z0 + z1) / 2), (x1 - x0, 1, z1 - z0), 0, srgb(back))
        out = []
        for i in range(rows + 1):
            h = z0 + i * step
            self.box(mat, ((x0 + x1) / 2, y - depth / 2, h), (x1 - x0, depth, thick), 0.4, tint)
            if i and led:
                self.box("Emit", ((x0 + x1) / 2, y - depth + 3, h - thick / 2 - 0.7), (x1 - x0 - 4, 1.6, 0.8), 0, led, 0.8)
                self.area(((x0 + x1) / 2, y - depth + 4, h - thick / 2 - 1.4), (x1 - x0 - 6, 2), 20, led, (0, 0.55, -1))
            if i < rows: out.append((x0 + thick, x1 - thick, y - depth, h + thick / 2, step - thick - 2))
        return out

    def fill(self, shelf, kind, deep=26, dense=1.0, **k):
        """Stands goods along a shelf."""
        x0, x1, y, z, h = shelf
        r, x = self.rng, x0 + 1.5
        run = r.randrange(64)
        last = None
        while x < x1 - 4 and x != last:   # x stays when nothing more fits
            last = x
            if r.random() > dense:
                x += r.uniform(6, 22)
                continue
            if kind == "books":
                if r.random() < 0.035:   # a gap with a leaning book or a face-out cover
                    if x + 17 < x1: self.book_cover((x + 9, y + 9, z), min(h, 24))
                    x += 19
                    continue
                w, t = r.uniform(1.8, 4.6), min(h - 1, r.uniform(17, 27))
                if x + w > x1: break
                self.spine((x, y + r.uniform(1, 4), z), w, t)
                x += w + 0.15
            elif kind in ("packs", "pharma"):
                n, w, t = r.randint(2, 5), *((r.uniform(9, 17), r.uniform(14, 27)) if kind == "packs" else (r.uniform(6, 11), r.uniform(9, 16)))
                t = min(t, h - 1)
                c = r.randrange(64 if kind == "packs" else 32)
                for _ in range(n):
                    if x + w > x1: break
                    self.pack((x, y + r.uniform(0.5, 2), z), w, t, deep * 0.5, kind, c)
                    x += w + 0.4
            elif kind == "cans":
                c, n, q = r.randrange(16), r.randint(3, 6), 3.3
                for _ in range(n):
                    if x + 2 * q > x1: break
                    for lay in range(2 if h > 26 and r.random() < 0.8 else 1): self.can((x + q, y + 5, z + lay * 12), q, 11.6, c)
                    x += 2 * q + 0.4
            elif kind == "bottles":
                c, n = r.randrange(16), r.randint(3, 6)
                big, t = k.get("r", 3.6), min(h - 1, k.get("t", r.uniform(22, 29)))
                hue = r.choice(k.get("hues", ("#7a1f1a", "#2f6b2f", "#d88a1f", "#e6e2d0", "#3a78b5", "#1c1210", "#c9d8d2")))
                for _ in range(n):
                    if x + 2 * big > x1: break
                    self.bottle((x + big, y + 5, z), big, t, hue, c)
                    x += 2 * big + 0.6
            elif kind == "bags":
                hue = r.choice(k.get("hues", ("#1d1a18", "#e9dfcb", "#b5552b", "#3d5a4c", "#d9a441")))
                for _ in range(r.randint(2, 4)):
                    if x + 10 > x1: break
                    self.bag((x + 5, y + 6, z), 9, min(h - 1, 19), 6, hue)
                    x += 10.4
            elif kind == "jars":
                self.jar((x + 6, y + 8, z), 5.5, min(h - 2, r.uniform(14, 20)), r.choice(("#8a5a2b", "#c9a15a", "#3c2415", "#a33b2a", "#d8c9a4", "#5a6b2f")))
                x += 12.5
            elif kind == "mugs":
                self.cup((x + 4.5, y + 7, z), 4, 8.5, r.choice(k.get("hues", (WHITE, "#d8cdbb", "#2d3f45", "#c56a3a"))))
                x += 10
            elif kind == "shoes":
                if x + 28 > x1: break
                self.shoe((x + 15, y + 12, z), r.uniform(-14, 14) + (180 if r.random() < 0.5 else 0), run)
                run += 1
                x += k.get("step", 36)
            elif kind == "pots":
                w = r.uniform(11, 17)
                self.plant((x + w / 2, y + 12, z), w / 2.4, min(h, r.uniform(20, 38)), r.randrange(9999), pot=r.choice(("#c46a43", WHITE, "#5a6b6a", "#d9b98a")))
                x += w + 3
            elif kind == "cloth":
                hue = r.choice(k.get("hues", ("#dfe9ee", "#7fb8c8", "#f0c9a0", "#ffffff", "#8fa7b5")))
                for lay in range(r.randint(2, 5)): self.box("Cloth", (x + 14, y + 13, z + 2.4 + lay * 4.6), (26 + r.uniform(-1, 1), 22, 4.4), 1.6, srgb(hue))
                x += 30
            else: raise KeyError(kind)

    # ---- goods
    def pack(self, at, w, h, d, sheet, i):
        x, y, z = at
        self.box("Paint", (x + w / 2, y + d / 2 + 0.2, z + h / 2), (w, d, h), 0.3, srgb(("#c9352f", "#d9a21f", "#2f6fc0", "#2f9a5e", "#e8e6e0")[i % 5]) if sheet == "packs" else srgb("#f2f2f0"))
        self.quad("Goods", [(x, y, z), (x + w, y, z), (x + w, y, z + h), (x, y, z + h)], corners(cell(sheet, i, 16, 4 if sheet == "packs" else 2)))

    def spine(self, at, w, h, lean=0):
        x, y, z = at
        i = self.rng.randrange(64)
        self.box("Paint", (x + w / 2, y + 8, z + h / 2), (w, 15.6, h), 0.2, srgb("#e9e2d0"))
        self.quad("Goods", [(x, y, z), (x + w, y, z), (x + w, y, z + h), (x, y, z + h)], corners(cell("spines", i, 64)))

    def book_cover(self, at, h, yaw=0, tilt=10, i=None, d=2.4):
        """A book facing the street, leaning back a little."""
        i = self.rng.randrange(8) if i is None else i
        with self.at(at, yaw, 0, -tilt):
            self.box("Paint", (0, d / 2 + 0.1, h / 2), (h * 0.66, d, h), 0.2, srgb("#ece5d4"))
            self.quad("Goods", [(-h / 3, 0, 0), (h / 3, 0, 0), (h / 3, 0, h), (-h / 3, 0, h)], corners(cell("covers", i, 8)))

    def book_pile(self, at, n, yaw=0):
        z = at[2]
        for i in range(n):
            t, w = self.rng.uniform(2, 4), self.rng.uniform(15, 18)
            with self.at((at[0], at[1], z), yaw + self.rng.uniform(-6, 6)):
                self.box("Paint", (0, 0, t / 2), (w * 1.4, w, t - 0.4), 0.2, srgb("#ece5d4"))
                hue = srgb(self.rng.choice(("#b8322a", "#1f4e79", "#e2b13c", "#2f6b4f", "#22252b", "#7a3b69", "#d9713c")))
                for s in (0.2, t - 0.2): self.box("Paint", (0, 0, s), (w * 1.44, w * 1.04, 0.4), 0.1, hue)
                self.box("Paint", (0, -w * 0.52, t / 2), (w * 1.44, 0.5, t), 0.1, hue)
            z += t
        return z

    def can(self, at, r, h, i):
        self.lathe("Goods", at, [(r, 0.6), (r, h - 0.8)], 14, tex=cell("labels", i, 16))
        self.lathe("Metal", at, [(0, 0), (r * 0.9, 0), (r, 0.7)], 14, tint=srgb("#c9ccd0"))
        self.lathe("Metal", at, [(r, h - 0.8), (r * 0.9, h), (0, h - 0.3)], 14, tint=srgb("#c9ccd0"))

    def bottle(self, at, r, h, hue, label=None):
        self.lathe("Gloss", at, [(0, 0), (r, 0.3), (r, h * 0.6), (r * 0.36, h * 0.8), (r * 0.34, h * 0.95)], 12, tint=srgb(hue))
        self.lathe("Paint", at, [(r * 0.42, h * 0.93), (r * 0.42, h), (0, h)], 10, tint=srgb("#d8d4c8"))
        if label is not None: self.lathe("Goods", at, [(r + 0.06, h * 0.18), (r + 0.06, h * 0.5)], 12, tex=cell("labels", label, 16))

    def bag(self, at, w, h, d, hue):
        x, y, z = at
        self.box("Paint", (x, y, z + h * 0.42), (w, d, h * 0.84), 1.2, srgb(hue))
        self.box("Paint", (x, y, z + h * 0.9), (w, 1.2, h * 0.2), 0.3, srgb(hue))
        self.box("Paint", (x, y - d / 2 - 0.1, z + h * 0.42), (w * 0.66, 0.2, h * 0.36), 0, srgb("#f4ecd8") if sum(srgb(hue)) < 1.8 else srgb("#2a2320"))

    def jar(self, at, r, h, hue):
        self.lathe("Gloss", at, [(0, 0), (r, 0.4), (r, h * 0.84), (r * 0.8, h * 0.9)], 14, tint=srgb(hue))
        self.lathe("Metal", at, [(r * 0.86, h * 0.88), (r * 0.86, h), (0, h)], 14, tint=srgb("#b8925a"))

    def cup(self, at, r, h, hue, handle=True):
        self.lathe("Gloss", at, [(0, 0.2), (r * 0.72, 0.2), (r, h * 0.35), (r, h), (r * 0.9, h), (r * 0.86, h * 0.4), (0, h * 0.3)], 14, tint=srgb(hue))
        if handle: self.wire("Gloss", [(at[0] + r + 0.2 + 2 * math.sin(t), at[1], at[2] + h * 0.5 + h * 0.28 * math.cos(t)) for t in [i * math.pi / 6 for i in range(7)]], 0.5, 6, srgb(hue))

    def plate(self, at, r, hue=WHITE):
        self.lathe("Gloss", at, [(0, 0), (r * 0.55, 0), (r, r * 0.16), (r, r * 0.2), (r * 0.55, 0.6), (0, 0.6)], 20, tint=srgb(hue))

    def shoe(self, at, yaw, look, size=1.0):
        """A trainer: thick sole, upper swept from heel to toe, stripe, laces."""
        looks = (("#f4f4f0", "#ff5a1f", "#ffffff"), ("#17181a", "#e8ff3a", "#f4f4f0"), ("#2f62d8", "#ffffff", "#f4f4f0"), ("#d8d2c4", "#7a4a2a", "#efe6d2"), ("#e0362c", "#17181a", "#ffffff"), ("#2f7a5a", "#f3c64a", "#efe6d2"), ("#f0a9c0", "#ffffff", "#ffffff"), ("#8b8f96", "#0fb5c9", "#e8e8e8"))
        up, line, sole = (srgb(c) for c in looks[look % 8])
        with self.at(at, yaw, scale=size):
            T = [i / 22 for i in range(23)]
            half = lambda t: 5.3 * (1 - abs(t * 2 - 1) ** 3.4) ** 0.5 * (0.86 + 0.2 * t) + 0.3
            top = lambda t: (11.2 - 1.4 * t) if t < 0.22 else (10.9 - 26 * (t - 0.22) ** 1.25 if t < 0.72 else 0) or max(3.0, 6.0 - 11 * (t - 0.7))
            for z0, z1, grow, hue in ((0, 3.4, 0.7, sole), (2.8, None, 0, up)):
                v, n, c, faces, k = [], [], [], [], 12
                for t in T:
                    w, h1 = half(t) + grow, z1 or max(3.6, top(t))
                    for j in range(k):
                        a = math.pi * j / (k - 1)
                        cs, sn = math.cos(a), math.sin(a)
                        e = 0.35 if z1 else 0.62
                        v.append((30 * (t - 0.5) * (1 + grow * 0.03), w * math.copysign(abs(cs) ** e, cs) * (1 if z1 else (1 - 0.35 * sn * (h1 / 12))), z0 + (h1 - z0) * abs(sn) ** e))
                        n.append((0.5 * (1 if t > 0.8 else -1 if t < 0.1 else 0), cs, sn))
                        band = not z1 and 0.32 < t + 0.012 * v[-1][2] < 0.5 and v[-1][2] < 8.5 or not z1 and t < 0.1
                        c.append(line if band else hue)
                for i in range(len(T) - 1):
                    for j in range(k - 1): faces.append([i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j, i * k + j])
                self.add("Paint", v, n, faces, np.array(c), uv=np.zeros((len(v), 2)))
            for i in range(5): self.box("Paint", (0.4 + i * 1.75, 0, 9.4 - i * 1.15), (0.9, 5.4 - i * 0.3, 0.5), 0.2, line, pitch=30)
            self.lathe("Paint", (-9.6, 0, 10.4), [(3.2, 0), (3.6, 0.6), (3.0, 0.9)], 12, tint=line)

    def leafy(self, at, r, seed, hues=("#2f5a2c", "#44753a", "#6a9a4a"), n=60, long=7.0, flat=1.0):
        rr = random.Random(seed)
        for _ in range(n):
            d = Vector((rr.gauss(0, 1), rr.gauss(0, 1), rr.gauss(0.2, 1) * flat)).normalized()
            c = Vector(at) + d * r * rr.uniform(0.3, 1)
            u = (d + Vector((rr.uniform(-.8, .8), rr.uniform(-.8, .8), rr.uniform(-0.2, 0.9)))).normalized() * long * rr.uniform(0.6, 1.2)
            s = u.cross(Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), 0.4))).normalized() * u.length * 0.3
            m, e = c + u * 0.5, c + u
            with self.flat(at[1]): self.quad("Leaf", [c, m - s, e, m + s], tint=srgb(rr.choice(hues)))

    @loose
    def plant(self, at, r, h, seed, pot="#c46a43", hues=("#2f5a2c", "#44753a", "#6a9a4a")):
        """Potted greenery of total height h."""
        ph = min(h * 0.4, r * 2)
        self.lathe("Paint", at, [(0, 0), (r * 0.74, 0), (r, ph), (r * 0.88, ph), (r * 0.8, ph * 0.86), (0, ph * 0.86)], 16, tint=srgb(pot))
        c = (at[0], at[1], at[2] + ph + (h - ph) * 0.45)
        self.leafy(c, (h - ph) * 0.52, seed, hues, int(30 + h * 0.8), max(4, h * 0.16))

    def bouquet(self, at, r, seed, hue, stems=26, tall=26):
        """Blossoms over a bucket: petals round a centre, leaves below."""
        rr = random.Random(seed)
        with self.flat(at[1] - r * 0.4): self.sprays(at, r, seed, hue, stems, tall, rr)

    def sprays(self, at, r, seed, hue, stems, tall, rr):
        self.leafy((at[0], at[1], at[2] + tall * 0.45), r * 0.9, seed, n=46, long=9)
        for _ in range(stems):
            a, q = rr.uniform(0, 6.28), r * math.sqrt(rr.random())
            c = Vector((at[0] + q * math.cos(a), at[1] + q * math.sin(a), at[2] + tall * (1.05 - 0.35 * (q / r) ** 2) + rr.uniform(-3, 3)))
            self.flower(c, rr.uniform(2.6, 4.2), hue if rr.random() < 0.8 else rr.choice((WHITE, "#f6d3dc", "#f4d35e")), rr)

    def flower(self, c, r, hue, rr):
        tilt = Vector((rr.uniform(-.7, .7), rr.uniform(-1.1, .3), 1)).normalized()
        u = tilt.orthogonal().normalized()
        w = tilt.cross(u)
        for ring, (k, lift) in enumerate(((1.0, 0.1), (0.62, 0.55))):
            for i in range(6):
                a = i * math.pi / 3 + ring * 0.5
                d, s = u * math.cos(a) + w * math.sin(a), w * math.cos(a) - u * math.sin(a)
                self.quad("Leaf", [c, c + d * r * k * 0.6 - s * r * k * 0.42 + tilt * r * lift * 0.6, c + d * r * k + tilt * r * lift, c + d * r * k * 0.6 + s * r * k * 0.42 + tilt * r * lift * 0.6],
                          tint=tuple(min(1, v * (0.86 + 0.16 * ring)) for v in srgb(hue)))
        self.ball("Leaf", c + tilt * r * 0.18, r * 0.24, sides=6, tint=srgb("#e8b83a"))

    def printed(self, mat, rect, x, y, z, tint=(1, 1, 1), glow=0.0, border=None, thick=3):
        """A flat print or screen facing the street: x and z ranges at depth y."""
        self.quad(mat, [(x[0], y, z[0]), (x[1], y, z[0]), (x[1], y, z[1]), (x[0], y, z[1])], corners(rect), tint, glow)
        if border: self.span("Paint", (x[0] - thick, x[1] + thick), (y + 0.4, y + 4), (z[0] - thick, z[1] + thick), tint=srgb(border))

    def counter(self, x, y, h=100, front="Wood", front_tint=(1, 1, 1), top="Gloss", top_tint=WHITE, over=3, kick=True):
        """x, y ranges. A slab on a body with a dark toe space."""
        self.span(front, x, (y[0] + over, y[1] - 1), (10, h - 4), tint=front_tint, bevel=0.5)
        self.span("Paint", (x[0] + 4, x[1] - 4), (y[0] + over + 6, y[1] - 4), (0, 10), tint=srgb(BLACK))
        self.span(top, (x[0] - over, x[1] + over), (y[0] - 1, y[1]), (h - 4, h), tint=srgb(top_tint), bevel=0.8)

    @loose
    def stool(self, at, h=74, r=17, seat="Wood", tint=(1, 1, 1), leg=BLACK):
        x, y = at
        self.lathe(seat, (x, y, h - 4), [(0, 0), (r, 0), (r + 0.6, 1.5), (r, 4), (0, 4)], 20, tint=tint)
        for i in range(4):
            a = math.radians(45 + 90 * i)
            self.tube("Paint", (x + math.cos(a) * r * 0.6, y + math.sin(a) * r * 0.6, h - 4), (x + math.cos(a) * r * 1.15, y + math.sin(a) * r * 1.15, 0), 1.2, sides=6, tint=srgb(leg))
        self.ring("Paint", (x, y, h * 0.34), r * 0.98, 0.8, tint=srgb(leg), sides=20, tubes=6)

    @loose
    def armchair(self, at, yaw, hue, w=78):
        with self.at((*at, 0), yaw):
            c = srgb(hue)
            self.box("Cloth", (0, 0, 30), (w, 74, 24), 6, c)
            self.box("Cloth", (0, -4, 45), (w - 26, 60, 14), 6, c)
            self.box("Cloth", (0, 32, 62), (w, 16, 62), 7, c, roll=-8)
            for s in (-1, 1):
                self.box("Cloth", (s * (w / 2 - 6), -2, 46), (14, 70, 34), 6, c)
                for q in (-28, 28): self.tube("Metal", (s * (w / 2 - 10), q, 0), (s * (w / 2 - 12), q, 19), 1.4, tint=srgb("#b08a50"), sides=8)

    def case(self, x, y, z, rows=1):
        """Glass display case: x, y, z ranges; returns shelves like shelves()."""
        out = []
        for i in range(rows):
            h0 = z[0] + (z[1] - z[0]) * i / rows
            self.span("Metal", x, y, (h0 - 1, h0 + 0.6), tint=srgb("#d8dadc"), bevel=0.2)
            out.append((x[0] + 2, x[1] - 2, y[0] + 2, h0 + 0.8, (z[1] - z[0]) / rows - 3))
        self.span("Clear", x, (y[0], y[0] + 0.4), z, bevel=0)
        for s in x: self.span("Clear", (s - 0.2, s + 0.2), y, z, bevel=0)
        self.span("Metal", x, y, (z[1], z[1] + 1.4), tint=srgb("#d8dadc"), bevel=0.3)
        self.box("Emit", ((x[0] + x[1]) / 2, y[0] + 3, z[1] - 1), (x[1] - x[0] - 4, 1.6, 0.8), 0, SOFT, 0.8)
        self.area(((x[0] + x[1]) / 2, y[0] + 4, z[1] - 1.6), (x[1] - x[0] - 4, 2), 24, SOFT, (0, 0.4, -1))
        return out

    def basket_of(self, at, size, kind, seed, tint="#b98a55"):
        """A shallow crate heaped with fruit or bread."""
        x, y, z = at
        w, d, h = size
        rr = random.Random(seed)
        for s in (-1, 1):
            self.box("Wood", (x, y + s * d / 2, z + h / 2), (w, 1.4, h), 0.2, srgb(tint))
            self.box("Wood", (x + s * w / 2, y, z + h / 2), (1.4, d, h), 0.2, srgb(tint))
        r, hue = {"apple": (3.8, "#b3261e"), "lime": (2.7, "#5f9a2b"), "orange": (3.9, "#f08a1e"), "lemon": (3.0, "#f2cf32"), "loaf": (6.5, "#b9773a"), "roll": (4.4, "#c98a45")}[kind]
        for lay in range(2):
            for i in range(int(w / (2 * r))):
                for j in range(max(1, int(d / (2 * r)))):
                    if lay and rr.random() < 0.35: continue
                    c = tuple(max(0, min(1, v * rr.uniform(0.84, 1.14))) for v in srgb(hue))
                    self.ball("Gloss" if r < 4.3 else "Paint", (x - w / 2 + r * (2 * i + 1 + rr.uniform(-.3, .3)), y - d / 2 + r * (2 * j + 1 + rr.uniform(-.3, .3)), z + h * 0.72 + lay * r * 1.2), r, 0.92 if r < 4.3 else 0.62, 10, tint=c)
