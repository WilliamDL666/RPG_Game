"""Builds the shop fronts: SM_Shop_<name>, SM_Lobby, SM_Shop_Pilaster and SM_Shop_Cornice.

  .\\Scripts\\test\\blender.ps1 blender_build_shops.py -- Coffee Books      (no names = all; add  row  to render them side by side)

Each front is a slab 78 cm deep that stands against a wall, 560 cm high (glass to 430, sign band to 540, crown). Nothing reaches
further out than 150 cm. In Unreal a front fills x 0..width, z 0..560, with the wall at y = 0 and the street towards -y.
The windows are single panes that carry M_ShopInterior: the shop behind them is a painted room (blender_build_shop_rooms.py) which
the material walks into, so nothing has to be modelled behind the glass and nothing is translucent.

Slots, shared by every front: M_ShopSign (atlas x tint; tint alpha = how strongly it shines at night), M_ShopInterior (second UV: room number, pane number),
M_ShopGlass, M_ShopMetal (tint alpha: 0 paint .. 1 bare metal), M_ShopStone (tint alpha: 0 limestone, 0.33 granite, 0.66 tile, 1 brick), M_ShopWood.
"""
import json
import math
import os
import random
import sys
import traceback

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shop_kit import ART, DOOR_Y, GLASS_Y, HEAD, SHOPS, WORK, Soup, image_material, srgb, use_gpu

os.makedirs(WORK, exist_ok=True)
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RECT = json.load(open(os.path.join(ART, "atlas.json")))["signs"]
SIGN, ROOM, GLASS, METAL, STONE, WOOD = ("M_Shop" + s for s in ("Sign", "Interior", "Glass", "Metal", "Stone", "Wood"))
LIME, GRANITE, TILE, BRICK = 0.0, 0.33, 0.66, 1.0
BAND, CROWN, TOP = 452.0, 540.0, 560.0
WARM, WHITE, BLACK = (1.0, 0.80, 0.54), "#f4f1ea", "#1a1b1d"
BRASS, BRONZE, STEEL, ALU = "#c99a55", "#6b5038", "#8f9499", "#c3c7ca"


def mid(name):
    r = RECT[name]
    return (r[0] + r[2]) / 2, (r[1] + r[3]) / 2


SW, LAMP = mid("swatch"), mid("lamp")


class Front(Soup):
    def __init__(self, name, w=None):
        super().__init__()
        s = SHOPS.get(name, dict(slot=0, door=(0, 0)))
        self.name, self.slot, self.w, self.door, self.panes = name, s["slot"], w or s["w"], s["door"], 0

    # ---- turned and drawn parts in the sign material take a plain colour from the atlas
    def lathe(self, mat, *a, **k):
        n0 = len(self.uv)
        super().lathe(mat, *a, **k)
        if mat == SIGN and not k.get("tex"): self.uv[n0][:] = LAMP if k.get("glow") else SW

    def wire(self, mat, points, r, sides=8, tint=(1, 1, 1), glow=0.0, closed=False):
        n0 = len(self.uv)
        super().wire(mat, points, r, sides, tint, glow, closed)
        if mat == SIGN: self.uv[n0][:] = LAMP if glow else SW

    # ---- small helpers for the shared slots
    def paint(self, x, y, z, tint, **k): self.span(METAL, x, y, z, tint=srgb(tint), glow=0.0, **k)

    def metal(self, x, y, z, tint=STEEL, **k): self.span(METAL, x, y, z, tint=srgb(tint), glow=1.0, **k)

    def stone(self, x, y, z, tint, kind=LIME, **k): self.span(STONE, x, y, z, tint=srgb(tint), glow=kind, **k)

    def wood(self, x, y, z, tint, **k): self.span(WOOD, x, y, z, tint=srgb(tint), uv="long", **k)

    def colour(self, x, y, z, tint, lit=0.0, **k):
        """A plain solid in the sign material: matt, or shining when lit > 0."""
        n0 = len(self.uv)
        self.span(SIGN, x, y, z, tint=srgb(tint), glow=lit, **k)
        self.uv[n0][:] = LAMP if lit else SW

    def blob(self, at, r, tint, lit=0.0, **k):
        self.ball(SIGN, at, r, tint=srgb(tint), glow=lit, **k)

    def picture(self, name, x, y, z, lit=0.0, tint=(1, 1, 1)):
        r = RECT[name]
        self.quad(SIGN, [(x[0], y, z[0]), (x[1], y, z[0]), (x[1], y, z[1]), (x[0], y, z[1])], ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])), tint, lit)

    def letters(self, body, at, size, font, tint=WHITE, lit=0.8, depth=5.0, side=None, stand=0.0, halo=None, **k):
        """Built-up letters. stand: distance from the board (they float, with a halo of light behind them)."""
        x, y, z = at
        if stand:
            for i in range(3): self.tube(METAL, (x + (i - 1) * size, y, z + size * 0.3), (x + (i - 1) * size, y - stand, z + size * 0.3), 0.4, sides=5, tint=srgb(STEEL), glow=1)
        return self.text(SIGN, body, (x, y - stand, z), size, font, depth, 0.35, srgb(tint), lit, side=(METAL, srgb(side or "#2a2b2d"), 0.3), uv=LAMP if lit else SW, **k)

    def neon(self, body, at, size, font, tint, lit=1.0, r=0.8, **k): return self.text(SIGN, body, at, size, font, 0, 0, srgb(tint), lit, curve=r, uv=LAMP, **k)

    def vinyl(self, body, at, size, font, tint=WHITE, lit=0.12, **k):
        """Lettering on the glass."""
        return self.text(SIGN, body, at, size, font, 0.12, 0, srgb(tint), lit, uv=LAMP, **k)

    # ---- glass
    def pane(self, a, b, z):
        """An upright pane from plan point a to b (left to right as seen from outside)."""
        self.panes += 1
        (x0, y0), (x1, y1) = a, b
        v = [(x0, y0, z[0]), (x1, y1, z[0]), (x1, y1, z[1]), (x0, y0, z[1])]
        self.quad(ROOM, v, [(p[0] / 100, p[2] / 100) for p in v], uv2=[(self.slot + 0.5, self.panes + 0.5)] * 4)

    def window(self, x, z, y=GLASS_Y, bar=6.0, cols=(), rows=(), make=None, thin=3.0, deep=9.0, bead=True, sill=0.0):
        """A framed window. cols, rows: where bars stand, as absolute x and z. make(x, y, z) draws a bar."""
        make = make or (lambda *r, **k: self.paint(*r, BLACK, **k))
        x0, x1 = x
        z0, z1 = z
        self.pane((x0, y), (x1, y), z)
        out = (y - deep, y + 1)
        for r in ((x0, x0 + bar), (x1 - bar, x1)): make(r, out, z, bevel=0.6)
        for r in ((z0, z0 + bar), (z1 - bar, z1)): make((x0 + bar, x1 - bar), (y - deep + 0.4, y + 1), r, bevel=0.6)
        for c in cols: make((c - thin / 2, c + thin / 2), (y - deep * 0.7, y + 1), (z0 + bar, z1 - bar), bevel=0.5)
        for r in rows: make((x0 + bar, x1 - bar), (y - deep * 0.7, y + 1), (r - thin / 2, r + thin / 2), bevel=0.5)
        if bead:   # a bright line where glass meets frame
            xs, zs = [x0 + bar] + [v for c in sorted(cols) for v in (c - thin / 2, c + thin / 2)] + [x1 - bar], [z0 + bar] + [v for r in sorted(rows) for v in (r - thin / 2, r + thin / 2)] + [z1 - bar]
            for a, b in zip(xs[::2], xs[1::2]):
                for c, d in zip(zs[::2], zs[1::2]):
                    for r in ((a, a + 0.7), (b - 0.7, b)): self.metal(r, (y - 1.4, y), (c, d), "#d7dadd", bevel=0.2)
                    for r in ((c, c + 0.7), (d - 0.7, d)): self.metal((a, b), (y - 1.4, y), r, "#d7dadd", bevel=0.2)
        if sill: make((x0 - 2, x1 + 2), (y - deep - sill, y), (z0 - 5, z0), bevel=1.2)

    def leaf(self, x, z1, y=DOOR_Y, hinge="l", make=None, bar=9.0, kick=26.0, handle="bar", tint=BRASS, plate=None):
        """One door leaf: rails, stiles, glass, kick plate, pull, hinges, closer."""
        make = make or (lambda *r, **k: self.paint(*r, BLACK, **k))
        x0, x1 = x
        self.pane((x0 + bar - 1, y), (x1 - bar + 1, y), (kick, z1 - bar + 1))
        yy = (y - 5, y + 1)
        make((x0 + 0.3, x0 + bar), yy, (1.2, z1), bevel=0.7)
        make((x1 - bar, x1 - 0.3), yy, (1.2, z1), bevel=0.7)
        make((x0 + bar, x1 - bar), yy, (z1 - bar, z1), bevel=0.7)
        make((x0 + bar, x1 - bar), yy, (1.2, kick), bevel=0.7)
        self.metal((x0 + 4, x1 - 4), (y - 5.5, y - 4.9), (3, kick - 3), plate or tint, bevel=0.2)
        hx = x1 - bar / 2 if hinge == "l" else x0 + bar / 2
        if handle == "bar":
            for a in (86, 142): self.tube(METAL, (hx, y - 5, a), (hx, y - 11, a), 1.1, sides=10, tint=srgb(tint), glow=1)
            self.wire(METAL, [(hx, y - 11, 78), (hx, y - 11, 150)], 1.5, 12, srgb(tint), 1.0)
        elif handle == "long":
            for a in (40, 200): self.tube(METAL, (hx, y - 5, a), (hx, y - 11, a), 1.0, sides=10, tint=srgb(tint), glow=1)
            self.wire(METAL, [(hx, y - 11, 24), (hx, y - 11, 216)], 1.4, 12, srgb(tint), 1.0)
        else:   # a D-shaped pull
            self.metal((hx - 3, hx + 3), (y - 5.6, y - 5), (90, 128), tint, bevel=0.2)
            self.wire(METAL, [(hx, y - 5, 96), (hx, y - 10, 98), (hx, y - 12, 104), (hx, y - 12, 116), (hx, y - 10, 121), (hx, y - 5, 123)], 1.1, 10, srgb(tint), 1.0)
        self.tube(METAL, (hx, y - 5, 72), (hx, y - 5.8, 72), 2.0, sides=14, tint=srgb(tint), glow=1)
        gx = x0 + 1 if hinge == "l" else x1 - 1
        for a in (30, z1 / 2, z1 - 24): self.tube(METAL, (gx, y - 5.6, a - 5), (gx, y - 5.6, a + 5), 1.0, sides=8, tint=srgb(tint), glow=1)
        cx = x0 + (x1 - x0) * (0.32 if hinge == "l" else 0.68)
        self.metal((cx - 13, cx + 13), (y - 9, y - 5), (z1 - 7.5, z1 - 1.5), STEEL, bevel=0.8)
        self.wire(METAL, [(cx, y - 9, z1 - 2), (cx + 12, y - 17, z1 + 1), (cx + 22, y - 6, z1 + 2)], 0.6, 6, srgb(STEEL), 1.0)

    def entrance(self, make, x=None, leaves=1, floor="#3a3a3c", kind=GRANITE, soffit=300, door_h=248, tint=BRASS, handle="bar", frame=7.0, transom_rows=(), side=True, lamp=True, plate=None, ceiling=None, above=True, bar=9.0, blind=False):
        """The recessed doorway: paved floor, side lights, soffit with a lamp, frame, transom and leaves. blind: a pier fills the left side."""
        x0, x1 = x or self.door
        fy = GLASS_Y - 9
        self.stone((x0, x1), (fy - 4, 0), (-20, 1.0), floor, kind, bevel=0.6)
        self.metal((x0 + 12, x1 - 12), (GLASS_Y + 2, DOOR_Y - 8), (0.9, 1.7), "#3a3c3e", bevel=0.3)   # mat well
        for i in range(int((x1 - x0 - 26) / 5)): self.colour((x0 + 14 + i * 5, x0 + 17 + i * 5), (GLASS_Y + 4, DOOR_Y - 10), (1.5, 2.2), "#232426", bevel=0.2)
        make((x0, x1), (fy, DOOR_Y + 2), (soffit, soffit + 8), bevel=0.8)
        if ceiling: self.wood((x0, x1), (GLASS_Y - 6, DOOR_Y), (soffit - 2, soffit), ceiling, bevel=0.3)
        if lamp:
            for i in range(leaves):
                lx = x0 + (x1 - x0) * (i + 0.5) / leaves
                self.tube(METAL, (lx, -40, soffit - 3), (lx, -40, soffit), 7.5, sides=22, tint=srgb(tint), glow=1)
                self.tube(SIGN, (lx, -40, soffit - 3.6), (lx, -40, soffit - 2.9), 5.6, sides=20, tint=WARM, glow=1.0)
        if side:   # the returns are glass too
            for sx, a, b in ((x0, (x0, GLASS_Y), (x0, DOOR_Y)), (x1, (x1, DOOR_Y), (x1, GLASS_Y))):
                if sx == x0 and blind: continue
                self.pane(a, b, (6, soffit))
                for yy in ((fy, fy + 7), (DOOR_Y - 4, DOOR_Y)): make((sx - 3.5, sx + 3.5), yy, (0, soffit), bevel=0.6)
                make((sx - 3, sx + 3), (fy + 7, DOOR_Y - 4), (0, 12), bevel=0.6)
        d0, d1 = x0 + (0 if blind else 3.5), x1 - 3.5
        for r in ((d0, d0 + frame), (d1 - frame, d1)): make(r, (DOOR_Y - 8, DOOR_Y + 2), (0, soffit), bevel=0.7)
        make((d0 + frame, d1 - frame), (DOOR_Y - 8, DOOR_Y + 2), (door_h + 2, door_h + 9), bevel=0.7)
        self.pane((d0 + frame, DOOR_Y), (d1 - frame, DOOR_Y), (door_h + 9, soffit))
        w = (d1 - d0 - 2 * frame) / leaves
        for i in range(leaves): self.leaf((d0 + frame + i * w, d0 + frame + (i + 1) * w), door_h, make=make, tint=tint, handle=handle, hinge="l" if i == 0 else "r", plate=plate, bar=bar)
        # rebates: the joints round the leaves are dark lines, not slits one can see the wall behind through
        make((d0, d1), (DOOR_Y + 1.1, DOOR_Y + 2), (door_h - 4, door_h + 4), bevel=0.1)
        for i in range(leaves + 1): make((d0 + frame + i * w - 2, d0 + frame + i * w + 2), (DOOR_Y + 1.1, DOOR_Y + 2), (0, door_h), bevel=0.1)
        if above: self.window((x0 - 3.5, x1 + 3.5), (soffit + 8, HEAD), make=make, rows=transom_rows)

    # ---- parts of a front
    def base(self, tint="#4a4a4c", kind=GRANITE, h=14, out=80, skip=True):
        """The plinth every front stands on; it runs 20 cm into the pavement."""
        runs = [(0, self.w)] if not skip else [(0, self.door[0]), (self.door[1], self.w)]
        for r in runs: self.stone(r, (-out, 0), (-20, h), tint, kind, bevel=1.2)

    def riser(self, x, h, make, panels=0, out=72, z0=14):
        """The low wall under a window, with raised panels."""
        make(x, (-out + 4, -20), (z0, h), bevel=0.6)
        if panels:
            w = (x[1] - x[0] - 8) / panels
            for i in range(panels):
                a, b = x[0] + 4 + i * w + 4, x[0] + 4 + (i + 1) * w - 4
                for r in ((z0 + 4, z0 + 7), (h - 9, h - 6)): make((a, b), (-out + 1.5, -out + 5), r, bevel=1.0)
                for r in ((a, a + 3), (b - 3, b)): make(r, (-out + 1.5, -out + 5), (z0 + 4, h - 6), bevel=1.0)
                make((a + 7, b - 7), (-out + 2, -out + 5), (z0 + 11, h - 13), bevel=1.6)
        make((x[0], x[1]), (-out - 3, -40), (h - 3, h + 2), bevel=1.2)

    def pier(self, x, make, out=78, z=(0, BAND), cap=True, flutes=0, foot=True):
        make(x, (-out, 0), z, bevel=1.0)
        m, w = (x[0] + x[1]) / 2, x[1] - x[0]
        if foot:
            make((x[0] - 1.6, x[1] + 1.6), (-out - 2.4, -10), (z[0], z[0] + 34), bevel=1.2)
            make((x[0] - 0.8, x[1] + 0.8), (-out - 1.4, -10), (z[0] + 34, z[0] + 38), bevel=1.2)
        for i in range(flutes):
            a = x[0] + w * (i + 0.5) / flutes
            make((a - w / flutes * 0.27, a + w / flutes * 0.27), (-out - 1.4, -out + 1), (z[0] + 48, z[1] - 34), bevel=1.2)
        if cap:
            for i, (e, h0, h1) in enumerate(((1.2, 26, 23), (2.4, 17, 8), (3.8, 8, 0))): make((x[0] - e, x[1] + e), (-out - e * 1.3, -10), (z[1] - h0, z[1] - h1), bevel=1.0)

    def lintel(self, make, z=(HEAD, BAND), out=74):
        """The beam between glass and sign, with the housing of the roller shutter: slats of the rolled curtain show in its slot."""
        make((0, self.w), (-out, 0), z, bevel=0.8)

    def shutter_box(self, x, z=(HEAD - 6, HEAD + 16), out=86, tint=ALU):
        self.metal(x, (-out, -GLASS_Y * -1 - 4), z, tint, bevel=1.4)
        for i in range(int((x[1] - x[0]) / 90)): self.metal((x[0] + 44 + i * 90, x[0] + 46 + i * 90), (-out - 0.5, -out), z, "#77797b", bevel=0.1)
        for r in ((x[0], x[0] + 5), (x[1] - 5, x[1])): self.metal(r, (-out + 3, -out + 11), (0, z[0]), tint, bevel=0.5)

    def band(self, make, z=(BAND, CROWN), out=80, trim=None, inset=True):
        """The sign board, framed by a moulding above and below."""
        make((0, self.w), (-out, 0), z, bevel=0.6)
        if inset:
            t = trim or make
            for r in ((z[0], z[0] + 5), (z[1] - 5, z[1])): t((0, self.w), (-out - 2.5, -out + 1), r, bevel=1.0)
            for r in ((0, 5), (self.w - 5, self.w)): t(r, (-out - 2.5, -out + 1), (z[0] + 5, z[1] - 5), bevel=1.0)

    def crown(self, mat, tint, glow=0.0, z=CROWN, out=80, style="classic", x=None):
        top = TOP - z
        prof = {"classic": [(out, 0), (out + 2, 1), (out + 2, top * 0.2), (out + 4, top * 0.28), (out + 8, top * 0.42), (out + 13, top * 0.52), (out + 15, top * 0.62), (out + 15, top * 0.82), (out + 17, top * 0.84), (out + 17, top), (0, top)],
                "plain": [(out, 0), (out + 3, 0), (out + 3, top), (0, top)], "slab": [(out, top * 0.25), (out + 12, top * 0.3), (out + 12, top), (0, top)]}[style]
        self.mould(mat, [(o, z + u) for o, u in prof], x or (0, self.w), tint=srgb(tint), glow=glow)

    def awning(self, x, z, drop=46, out=68, cloth="cloth_green", valance=None, front=16, y=-80, ribs=None, open_side=False):
        """Stretched cloth on a frame, sagging a little between the ribs. valance: a printed strip for the front edge."""
        x0, x1 = x
        n = max(1, round((x1 - x0) / 100))
        r = RECT[cloth]
        step, sub, down = (x1 - x0) / n, 6, 5
        for flip in (0, 1):   # outside, then the shaded underside
            for i in range(n):
                v, nn, uv, f = [], [], [], []
                for a in range(sub + 1):
                    t = a / sub
                    for b in range(down + 1):
                        s = b / down
                        sag = 2.6 * math.sin(math.pi * t) * math.sin(math.pi * s) + 1.2 * math.sin(math.pi * s)
                        v.append((x0 + (i + t) * step, y - out * s, z - drop * s - sag - flip * 0.4))
                        nn.append((0.10 * math.cos(math.pi * t) * math.sin(math.pi * s) * (-1 if flip else 1), -drop * (-1 if flip else 1), out * (-1 if flip else 1)))
                        uv.append((r[0] + (r[2] - r[0]) * t, r[3] - (r[3] - r[1]) * s))
                for a in range(sub):
                    for b in range(down):
                        q = [a * (down + 1) + b, a * (down + 1) + b + 1, (a + 1) * (down + 1) + b + 1, (a + 1) * (down + 1) + b]
                        f.append(q if not flip else q[::-1])
                self.add(SIGN, v, nn, f, (1, 1, 1) if not flip else (0.62, 0.62, 0.62), 0.0, uv)
        fy, fz = y - out, z - drop
        rr = RECT[valance] if valance else r
        for flip in (0, 1):   # the hanging edge, scalloped when it is plain cloth
            v, uv, f = [], [], []
            m = int((x1 - x0) / 5)
            for i in range(m + 1):
                t = i / m
                low = front if valance else front - 4 * abs(math.cos(math.pi * (x0 + t * (x1 - x0)) / 25))
                for h, vv in ((0, 1), (low, 0)):
                    v.append((x0 + t * (x1 - x0), fy - 0.4 + 0.5 * flip + 0.5 * math.sin(t * 40), fz - h))
                    u = t if valance else (t * n) % 1 if i < m else 1.0
                    uv.append((rr[0] + (rr[2] - rr[0]) * u, rr[1] + (rr[3] - rr[1]) * vv))
            for i in range(m):
                q = [2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2]
                f.append(q if not flip else q[::-1])
            if not valance:   # each length of cloth starts again at the left edge of its picture
                v2, uv2, f2 = [], [], []
                for i in range(m):
                    u0 = ((i / m) * n) % 1
                    u1 = u0 + n / m
                    b = len(v2)
                    v2 += [v[2 * i], v[2 * i + 1], v[2 * i + 3], v[2 * i + 2]]
                    uv2 += [(rr[0] + (rr[2] - rr[0]) * min(u, 1), rr[1] + (rr[3] - rr[1]) * h) for u, h in ((u0, 1), (u0, 0.4), (u1, 0.4), (u1, 1))]
                    f2.append([b, b + 1, b + 2, b + 3] if not flip else [b + 3, b + 2, b + 1, b])
                v, uv, f = v2, uv2, f2
            self.add(SIGN, v, np.tile([[0, -1 if not flip else 1, 0]], (len(v), 1)), f, (1, 1, 1) if not flip else (0.55, 0.55, 0.55), 0.12 if valance and not flip else 0.0, uv)
        if not open_side:
            e = ((r[0] * 7 + r[2]) / 8, (r[1] + r[3]) / 2)
            for s, sx in ((-1, x0), (1, x1)):
                tri = [(sx, y, z), (sx, fy, fz), (sx, fy, fz - front * 0.7), (sx, y, fz - front * 0.7)]
                for t in (1, -1): self.add(SIGN, tri, [(s * t, 0, 0)] * 4, [[0, 1, 2, 3] if s * t < 0 else [3, 2, 1, 0]], (0.9, 0.9, 0.9), 0.0, [e] * 4)
        for i in range(n + 1):   # the frame below the cloth
            a = min(max(x0 + i * step, x0 + 1), x1 - 1)
            self.tube(METAL, (a, y, z - 3), (a, fy + 2.4, fz - 3), 0.9, sides=8, tint=srgb(ALU), glow=1)
            if i in (0, n): self.tube(METAL, (a, y, fz - 8), (a, fy + 1, fz - 3), 0.9, sides=8, tint=srgb(ALU), glow=1)
        self.tube(METAL, (x0, fy + 2.4, fz - 2.4), (x1, fy + 2.4, fz - 2.4), 1.1, sides=8, tint=srgb(ALU), glow=1)

    def gooseneck(self, x, z=CROWN + 4, y=-84, tint=BLACK, reach=30, drop=6, r=11, lit=1.0):
        """A lamp on a swan's neck above the sign."""
        pts = [(x, y, z)] + [(x, y - reach * 0.5 - reach * 0.5 * math.cos(t), z + 6 + 9 * math.sin(t)) for t in [math.pi - i * math.pi / 8 for i in range(9)]] + [(x, y - reach, z - drop)]
        self.wire(METAL, pts, 1.0, 8, srgb(tint), 0.0)
        self.tube(METAL, (x, y + 4, z), (x, y - 0.5, z), 4, sides=14, tint=srgb(tint), glow=0)
        with self.at((x, y - reach, z - drop), 0, 0, 24):
            self.lathe(METAL, (0, 0, -r * 0.9), [(r, 0), (r * 0.9, r * 0.32), (r * 0.34, r * 0.8), (r * 0.2, r * 0.95), (0, r)], 24, tint=srgb(tint))
            self.lathe(METAL, (0, 0, -r * 0.92), [(0, r * 0.86), (r * 0.3, r * 0.78), (r * 0.86, r * 0.3), (r * 0.98, 0)], 24, tint=srgb("#f0e9d8"))
            self.blob((0, 0, -r * 0.55), r * 0.36, WARM, lit, sides=12)

    def blade(self, name, x, z, w=62, h=62, y=-80, shape="box", rim=BLACK, lit=1.0, thick=9, arm=True):
        """A sign at right angles to the front, printed on both sides. shape: box or round. Stays within 150 cm of the wall."""
        gap = max(3.0, min(9.0, 149 + y - w))
        y1, y0 = y - gap, y - gap - w
        ym, zm = (y0 + y1) / 2, z + h / 2
        r = RECT[name]
        if shape == "round":
            k = 40
            a = np.linspace(0, 2 * math.pi, k + 1)[:-1]
            for s in (-1, 1):
                v = np.stack([np.full(k, x + s * thick / 2), ym + np.cos(a) * w / 2 * 0.97, zm + np.sin(a) * h / 2 * 0.97], 1)
                u = (r[0] + r[2]) / 2 + s * np.cos(a) * (r[2] - r[0]) / 2 * 0.97
                order = list(range(k))
                self.add(SIGN, v, np.tile([[s, 0, 0]], (k, 1)), [order if s > 0 else order[::-1]], (1, 1, 1), lit, np.stack([u, (r[1] + r[3]) / 2 + np.sin(a) * (r[3] - r[1]) / 2 * 0.97], 1))
            self.lathe(METAL, (x, ym, zm), [(w / 2 * 0.96, -thick / 2), (w / 2, -thick / 2 - 0.8), (w / 2 + 1.4, -thick / 2 + 0.6), (w / 2 + 1.4, thick / 2 - 0.6), (w / 2, thick / 2 + 0.8), (w / 2 * 0.96, thick / 2)], k, (1, 0, 0), tint=srgb(rim), glow=0.3)
        else:
            for s in (-1, 1):
                X = x + s * thick / 2
                ya, yb = (y0, y1) if s > 0 else (y1, y0)
                self.quad(SIGN, [(X, ya, z), (X, yb, z), (X, yb, z + h), (X, ya, z + h)], ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])), glow=lit)
            for q in (((y0 - 1.4, y0 + 0.4), (z - 1.4, z + h + 1.4)), ((y1 - 0.4, y1 + 1.4), (z - 1.4, z + h + 1.4)), ((y0, y1), (z - 1.4, z + 0.4)), ((y0, y1), (z + h - 0.4, z + h + 1.4))):
                self.span(METAL, (x - thick / 2 - 0.8, x + thick / 2 + 0.8), *q, tint=srgb(rim), glow=0.3, bevel=0.6)
        if arm:
            for zz in ((zm,) if h < 80 and shape == "round" else (z + h * 0.2, z + h * 0.8)):
                self.tube(METAL, (x, y + 2, zz), (x, y1, zz), 1.5, sides=10, tint=srgb(rim), glow=0.3)
                self.tube(METAL, (x, y + 1, zz), (x, y - 1.6, zz), 5, sides=16, tint=srgb(rim), glow=0.3)

    def sconce(self, x, z, y=-80, tint=BRASS, h=34, r=6.5, lit=0.9):
        self.metal((x - 5, x + 5), (y - 2, y + 1), (z - h / 2 - 4, z + h / 2 + 4), tint, bevel=0.6)
        self.lathe(SIGN, (x, y - 9, z - h / 2), [(r * 0.8, 0), (r, 1), (r, h - 1), (r * 0.8, h)], 20, tint=WARM, glow=lit)
        for zz in (z - h / 2 - 2, z + h / 2): self.tube(METAL, (x, y - 9, zz), (x, y - 9, zz + 2), r + 0.7, sides=20, tint=srgb(tint), glow=1)
        self.metal((x - 1.4, x + 1.4), (y - 9, y), (z - 1.5, z + 1.5), tint, bevel=0.3)

    def number(self, n, at, size=13, tint=BRASS, font="GILB____.TTF"):
        self.text(METAL, n, at, size, font, 1.2, 0.2, srgb(tint), 1.0, uv=(0.5, 0.5))

    def pot(self, at, r, h, plant, seed, tint="#3a3d3f", kind="ball", hues=("#2f5a2c", "#3f7036", "#5d8f45"), glow=0.0):
        """A planter with a clipped ball, a cone or loose leaves."""
        x, y, z = at
        self.lathe(METAL, at, [(0, 0), (r * 0.8, 0), (r, h), (r * 0.92, h), (r * 0.88, h * 0.9), (0, h * 0.9)], 24, tint=srgb(tint), glow=glow)
        if kind == "cone":
            for i in range(9): self.leafy((x, y, z + h + 6 + plant * (i + 0.3) / 9), r * 1.1 * (1 - i / 10.5), seed + i, hues, 70, 6.5, 0.6)
        elif kind == "ball":
            self.tube(WOOD, (x, y, z + h * 0.8), (x, y, z + h + plant * 0.5), 1.6, sides=8, tint=srgb("#5b4634"))
            self.leafy((x, y, z + h + plant * 0.72), plant * 0.34, seed, hues, 420, 6.0, 1)
        else: self.leafy((x, y, z + h + plant * 0.35), plant * 0.5, seed, hues, 150, 13, 0.8)

    def leafy(self, at, r, seed, hues, n=100, long=8.0, flat=1.0, spread=0.35):
        """Folded leaves scattered through a ball; both sides are there."""
        rr, lo = random.Random(seed), mid("leaf")
        v, nn, f, c = [], [], [], []
        for _ in range(n):
            d = Vector((rr.gauss(0, 1), rr.gauss(0, 1), rr.gauss(0.1, 1))).normalized()
            p = Vector(at) + Vector((d.x, d.y, d.z * flat)) * r * (rr.uniform(spread, 1) ** 0.6)
            u = (d + Vector((rr.uniform(-.9, .9), rr.uniform(-.9, .9), rr.uniform(-0.3, 0.9)))).normalized() * long * rr.uniform(0.6, 1.2)
            s = u.cross(Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), 0.4))).normalized() * u.length * 0.3
            up = s.cross(u).normalized()
            q = [p, p + u * 0.5 - s + up * 1.0, p + u, p + u * 0.5 + s + up * 1.0]
            hue = [k * rr.uniform(0.75, 1.1) * (0.55 + 0.45 * max(0, (p.z - at[2]) / r * 0.5 + 0.5)) for k in srgb(rr.choice(hues))]
            soft = (up * 0.5 + d).normalized()
            for flip in (1, -1):
                b = len(v)
                v += q
                nn += [soft * flip] * 4
                f.append([b, b + 1, b + 2, b + 3] if flip > 0 else [b + 3, b + 2, b + 1, b])
                c += [hue] * 4
        self.add(SIGN, v, np.array(nn), f, np.array(c), 0.0, np.tile([lo], (len(v), 1)))

    def blooms(self, at, r, seed, hue, n=34, tall=22, size=3.6):
        """A bucketful of flowers."""
        self.leafy((at[0], at[1], at[2] + tall * 0.3), r * 0.95, seed, ("#3a6a34", "#557f42", "#78a058"), 70, 10)
        rr, v, nn, f, c = random.Random(seed), [], [], [], []
        for _ in range(n):
            a, q = rr.uniform(0, 6.28), r * math.sqrt(rr.random())
            p = Vector((at[0] + q * math.cos(a), at[1] + q * math.sin(a), at[2] + tall * (1.05 - 0.4 * (q / r) ** 2) + rr.uniform(-3, 3)))
            tilt = Vector((math.cos(a) * q / r, math.sin(a) * q / r - 0.35, 1)).normalized()
            u, k = tilt.orthogonal().normalized(), size * rr.uniform(0.75, 1.2)
            w, h = tilt.cross(u), srgb(hue if rr.random() < 0.82 else rr.choice(("#ffffff", "#f6d3dc", "#f4d35e")))
            for ring, (o, lift) in enumerate(((1.0, 0.12), (0.62, 0.6))):
                for i in range(6):
                    t = i * math.pi / 3 + ring * 0.5
                    d, s = u * math.cos(t) + w * math.sin(t), w * math.cos(t) - u * math.sin(t)
                    b = len(v)
                    v += [p, p + d * k * o * 0.6 - s * k * o * 0.42 + tilt * k * lift * 0.6, p + d * k * o + tilt * k * lift, p + d * k * o * 0.6 + s * k * o * 0.42 + tilt * k * lift * 0.6]
                    nn += [tilt] * 4
                    f.append([b, b + 1, b + 2, b + 3])
                    c += [tuple(x * (0.70 + 0.3 * ring) for x in h)] + [tuple(min(1, x * (0.9 + 0.12 * ring)) for x in h)] * 3
        self.add(SIGN, v, np.array(nn), f, np.array(c), 0.0, np.tile([SW], (len(v), 1)))

    def heap(self, at, size, hue, r, seed, lay=2, squash=0.95):
        """Fruit in a tilted tray; size = (x, depth)."""
        rr, lo = random.Random(seed), mid("fruit")
        w, d = size
        for l in range(lay):
            for i in range(int(w / (2 * r)) - l):
                for j in range(int(d / (2 * r)) - l):
                    n0 = len(self.uv)
                    tone = [min(1, v * rr.uniform(0.82, 1.12)) for v in srgb(hue)]
                    self.ball(SIGN, (at[0] - w / 2 + r * (2 * i + 1 + l + rr.uniform(-.25, .25)), at[1] - d / 2 + r * (2 * j + 1 + l + rr.uniform(-.25, .25)), at[2] + r * 0.9 + l * r * 1.45), r * rr.uniform(0.92, 1.04), squash, 10, tint=tone)
                    self.uv[n0][:] = lo

    def camera(self, x, z, y=-80):
        """A small dome camera; every street has them."""
        self.tube(METAL, (x, y - 7, z), (x, y - 7, z + 5), 5, sides=18, tint=srgb("#d8dadc"))
        self.ball(GLASS, (x, y - 7, z), 4.2, sides=14, tint=(0.03, 0.03, 0.03))
        self.paint((x - 3, x + 3), (y - 7, y + 1), (z + 3, z + 7), "#d8dadc", bevel=0.6)


def painted(f, tint): return lambda x, y, z, **k: f.paint(x, y, z, tint, **k)


def raw(f, tint): return lambda x, y, z, **k: f.metal(x, y, z, tint, **k)


def stoned(f, tint, kind=LIME): return lambda x, y, z, **k: f.stone(x, y, z, tint, kind, **k)


def timber(f, tint): return lambda x, y, z, **k: f.wood(x, y, z, tint, **k)


# ==================================================================================================== the fronts
def coffee(f):
    ink = painted(f, "#1d2326")
    x0, x1 = f.door
    f.base("#3a3a3c")
    for p in ((0, 22), (478, 500)): f.pier(p, ink, flutes=2)
    f.riser((22, x0), 52, ink, 2)
    f.riser((x1, 478), 52, ink)
    f.window((22, x0), (54, HEAD), cols=(130, 235), rows=(318,), make=ink, bar=7)
    f.window((x1, 478), (54, HEAD), rows=(318,), make=ink, bar=5)
    f.entrance(ink, floor="#8c8a86", tint=BRASS, ceiling="#9a6a40", transom_rows=(369,))
    f.lintel(ink)
    f.band(ink)
    f.crown(METAL, "#1d2326")
    f.letters("slow comet", (240, -80, 482), 62, "GOTHICB.TTF", "#ffe9c4", 0.75, 4, BRASS, stand=4, fit=390)
    f.text(METAL, "COFFEE ROASTERS", (240, -80, 461), 11, "GOTHICB.TTF", 1, 0, srgb(BRASS), 1.0, spacing=1.5)
    for x in (70, 240, 410): f.gooseneck(x)
    f.blade("blade_coffee", 470, 360, 58, 58, shape="round")
    f.vinyl("espresso · filter · cake", (76, GLASS_Y - 0.1, 298), 11, "GOTHIC.TTF", "#f6ead2", fit=88)
    f.vinyl("7 am till late", ((x0 + x1) / 2, DOOR_Y - 0.1, 176), 9, "GOTHIC.TTF", "#f6ead2")
    f.number("41", ((x0 + x1) / 2, DOOR_Y - 0.6, 270), 17)
    f.wood((40, 214), (-122, -88), (42, 47), "#a8703f", bevel=1)   # bench
    for x in (56, 198):
        f.metal((x - 2.5, x + 2.5), (-120, -90), (0, 42), "#2a2b2d", bevel=0.8)
    f.pot((262, -106, 0), 17, 40, 62, 3, "#c9c2b4")
    f.pot((322, -100, 0), 13, 30, 44, 8, "#2d3f45", "loose")
    f.paint((224, 252), (-76, -72), (112, 156), "#1d2326", bevel=0.6)
    f.picture("menu_coffee", (226, 250), -76.3, (114, 150), 0.25)


def books(f):
    teal, gold = painted(f, "#17463d"), raw(f, BRASS)
    x0, x1 = f.door
    f.base("#55524e")
    for p in ((0, 28), (772, 800), (x0 - 24, x0 - 2), (x1 + 2, x1 + 24)): f.pier(p, teal, flutes=2)
    for a, b in ((28, x0 - 24), (x1 + 24, 772)):
        f.riser((a, b), 62, teal, 3)
        m = (b - a) / 3
        f.window((a, b), (64, HEAD), cols=(a + m, a + 2 * m), rows=(328,), make=teal, bar=7)
        for i in range(3):   # fretwork in the top lights
            for k in range(1, 4): teal((a + (i + k / 4) * m - 0.7, a + (i + k / 4) * m + 0.7), (GLASS_Y - 3, GLASS_Y), (329, HEAD - 7), bevel=0.3)
        f.awning((a - 4, b + 4), 446, 40, 60, "cloth_teal", "valance_books", 15)
    f.entrance(teal, floor="#d8d2c4", kind=LIME, tint=BRASS, ceiling="#7a4d2c", transom_rows=(369,))
    f.lintel(teal)
    f.band(teal, trim=gold)
    f.crown(METAL, "#17463d")
    f.letters("PAPER LANTERN BOOKS", (330, -80, 480), 46, "BOD_B.TTF", "#ffdc9a", 0.6, 3, BRASS, stand=0, fit=560)
    f.letters("纸灯书店", (694, -80, 477), 44, "simkai.ttf", "#ffdc9a", 0.6, 3, BRASS, fit=170)
    for x in (110, 300, 500, 690): f.gooseneck(x, tint=BRASS)
    f.blade("blade_books", 330, 344, 58, 58, shape="round", rim=BRASS)
    f.number("118", (400, DOOR_Y - 0.6, 270), 16)
    f.vinyl("OPEN LATE · 夜读", (400, DOOR_Y - 0.1, 168), 8, "msyhbd.ttc", "#ffdc9a")
    cart(f, 150, -112)
    f.pot((x1 + 13, -104, 0), 17, 36, 66, 5, "#8a5a34")
    f.pot((x0 - 13, -104, 0), 17, 36, 66, 6, "#8a5a34")


def cart(f, x, y):
    """Bargain books on a street trolley."""
    rr = random.Random(5)
    for z in (34, 72):
        f.wood((x - 58, x + 58), (y - 16, y + 16), (z, z + 2.4), "#a8703f", bevel=0.5)
        for s in (-1, 1): f.wood((x - 58, x + 58), (y + s * 16 - 1, y + s * 16 + 1), (z + 2, z + 8), "#a8703f", bevel=0.4)
        for side in (-1, 1):
            a = x - 55
            while a < x + 52:
                w, h = rr.uniform(2, 4.6), rr.uniform(17, 24)
                f.colour((a, a + w), (y + (side - 1) * 7.5 + (0.5 if side > 0 else 0.5), y + (side - 1) * 7.5 + 14), (z + 2.4, z + 2.4 + h), rr.choice(("#8c2a24", "#1f3f60", "#c79a34", "#2a5a42", "#d8cfb8", "#22252b", "#6a3560", "#b8612f")), bevel=0.3)
                a += w + 0.2
    for sx in (-56, 56):
        for sy in (-14, 14):
            f.wood((x + sx - 2, x + sx + 2), (y + sy - 2, y + sy + 2), (12, 104), "#7a4d2c", bevel=0.4)
            f.tube(METAL, (x + sx - 1.5, y + sy, 6), (x + sx + 1.5, y + sy, 6), 6, sides=16, tint=srgb("#2a2b2d"))
    f.colour((x - 40, x + 40), (y - 1, y + 1), (104, 124), "#143a34", bevel=0.4)
    f.vinyl("EVERYTHING HERE 3 FOR 10", (x, y - 1.1, 111), 7, "TCCB____.TTF", "#ffdc9a", fit=74)


def deli(f):
    alu, green = raw(f, ALU), painted(f, "#0f5a35")
    x0, x1 = f.door
    f.base("#6a6660")
    for p in ((0, 20), (980, 1000)): f.pier(p, stoned(f, "#1d6a45", TILE), foot=False, cap=False)
    for a, b, c in ((20, x0, (150, 285, 420)), (x1, 980, (835,))):
        f.stone((a, b), (-72, -20), (14, 60), "#1d6a45", TILE, bevel=0.6)
        alu((a, b), (-76, -40), (58, 63), bevel=0.8)
        f.window((a, b), (63, HEAD - 30), cols=c, make=alu, bar=5, thin=4)
        f.shutter_box((a, b), (HEAD - 32, HEAD - 4))
    f.entrance(alu, floor="#a8a49a", kind=TILE, tint=STEEL, above=False, soffit=HEAD - 34, door_h=252)
    f.paint((x0 - 4, x1 + 4), (-84, 0), (HEAD - 32, HEAD), "#c3c7ca", bevel=0.8)
    f.lintel(green)
    f.band(green, inset=False)
    f.paint((14, 986), (-86, -78), (BAND + 4, CROWN - 4), "#0b4a2b", bevel=1.5)
    f.crown(METAL, "#0f5a35", style="plain")
    f.letters("GOOD NEIGHBOR", (300, -86, 478), 58, "FRAHV.TTF", "#ffcf40", 0.9, 6, "#8a5a10", fit=500)
    f.letters("DELI & GROCERY", (720, -86, 482), 36, "FRAHV.TTF", "#ffffff", 0.9, 5, "#3a3a3a", fit=310)
    f.letters("好邻居", (930, -86, 481), 34, "msyhbd.ttc", "#ff5a3c", 0.9, 5, "#5a1a10", fit=94)
    f.awning((8, 920), HEAD + 8, 56, 66, "cloth_green", "valance_deli", 20, y=-82)
    f.blade("blade_deli", 962, 312, 46, 124, rim=ALU, y=-88)
    f.picture("open_neon", (446, 526), GLASS_Y - 1.5, (210, 250), 1.0)
    f.picture("atm", (720, 800), GLASS_Y - 1.2, (300, 330), 0.9)
    f.picture("grade_a", (700, 724), GLASS_Y - 1.2, (150, 182), 0.18)
    f.picture("poster_lemon", (912, 966), GLASS_Y - 1.2, (90, 171), 0.22)
    # fruit stand under the awning
    for tier, (y, z) in enumerate(((-128, 46), (-104, 66), (-84, 86))):
        for i, (hue, r) in enumerate((("#b3261e", 4.2), ("#f0901e", 4.4), ("#6fa12e", 3.6), ("#f2cc3a", 3.8), ("#7d1f3a", 3.4), ("#e05a2a", 4.4), ("#3f7a2c", 4.6))):
            x = 52 + i * 62 + tier * 0
            k = (i + tier * 3) % 7
            hue, r = (("#b3261e", 4.2), ("#f0901e", 4.4), ("#6fa12e", 3.6), ("#f2cc3a", 3.8), ("#7d1f3a", 3.4), ("#e8a07a", 4.4), ("#3f7a2c", 4.6))[k]
            with f.at((x, y, z), 0, 0, 16):
                f.wood((-30, 30), (-12, 12), (-1.5, 0), "#b98a55", bevel=0.3)
                for s in (-1, 1):
                    f.wood((-30, 30), (s * 12 - 0.8, s * 12 + 0.8), (-1, 7), "#b98a55", bevel=0.3)
                    f.wood((s * 30 - 0.8, s * 30 + 0.8), (-12, 12), (-1, 7), "#b98a55", bevel=0.3)
                r0 = RECT["crate"]
                f.quad(SIGN, [(-24, -12.9, 0.5), (24, -12.9, 0.5), (24, -12.9, 6), (-24, -12.9, 6)], ((r0[0], r0[1]), (r0[2], r0[1]), (r0[2], r0[3]), (r0[0], r0[3])))
                f.heap((0, 0, 1), (56, 22), hue, r, i * 7 + tier)
                f.colour((-6, 6), (-13.4, -13.0), (8, 17), "#f6f0de", bevel=0.1)
                f.vinyl(("2.99", "3 / $2", "1.49", "$4", "2.49", "3.50", "99c")[k], (0, -13.5, 10.6), 4.4, "FRAHV.TTF", "#b3201b", 0)
    f.wood((20, 456), (-118, -76), (0, 40), "#8a5b36", bevel=0.8)
    for i in range(6): f.wood((20 + i * 87 - 1, 20 + i * 87 + 3), (-122, -118), (0, 42), "#6b4428", bevel=0.4)
    for i, hue in enumerate(("#e8455a", "#f4d35e", "#ffffff")):   # flowers by the door
        x = 730 + i * 40
        f.lathe(METAL, (x, -104, 0), [(0, 0), (11, 0), (15, 34), (14, 34)], 18, tint=srgb("#b9bcbf"), glow=1)
        f.blooms((x, -104, 32), 17, i + 60, hue)
    f.metal((884, 964), (-116, -86), (0, 100), "#23405f", bevel=1.2)   # newspaper boxes
    f.picture("papers", (890, 958), -116.4, (46, 94), 0.0)
    f.paint((884, 964), (-118, -112), (96, 104), "#e8e4d8", bevel=0.8)
    f.camera(540, HEAD - 60, -76)


def pharmacy(f):
    white, green = painted(f, "#f2f5f3"), painted(f, "#0f8f50")
    x0, x1 = f.door
    f.base("#8d9292")
    for p in ((0, 26), (974, 1000)): f.pier(p, white, foot=False, cap=False)
    for a, b in ((26, x0), (x1, 974)):
        f.riser((a, b), 42, white)
        m = (b - a) / 2
        f.window((a, b), (44, HEAD), cols=(a + m,), rows=(322,), make=white, bar=6, thin=5)
        f.colour((a + 6, b - 6), (GLASS_Y - 7, GLASS_Y - 3), (HEAD - 12, HEAD - 8), "#d8fff0", 0.55, bevel=0.3)
    f.entrance(white, floor="#b9bcbb", leaves=2, tint=ALU, handle="long")
    f.lintel(green)
    f.colour((0, 1000), (-76, -73.6), (HEAD + 8, HEAD + 12), "#c8ffe4", 0.6, bevel=0.3)
    f.band(white, inset=False)
    for i in range(1, 8): f.paint((i * 125 - 0.4, i * 125 + 0.4), (-80.4, -79), (BAND, CROWN), "#aeb4b1", bevel=0.1)   # panel joints
    f.crown(METAL, "#f2f5f3", style="slab")
    for r in (((56, 118), (485, 507)), ((76, 98), (465, 527))): f.colour(r[0], (-88, -80), r[1], "#17c272", 1.0, bevel=0.8)
    f.letters("HALDEN", (290, -80, 474), 62, "GILB____.TTF", "#0fa35c", 0.75, 6, "#e6ebe8", stand=3, fit=290, spacing=1.05)
    f.letters("PHARMACY", (610, -80, 478), 44, "GILB____.TTF", "#0fa35c", 0.75, 6, "#e6ebe8", stand=3, fit=300)
    f.letters("药房", (880, -80, 474), 52, "msyhbd.ttc", "#0fa35c", 0.75, 6, "#e6ebe8", stand=3, fit=130)
    f.blade("blade_pharmacy", 940, 340, 58, 58, rim="#f2f5f3")
    f.picture("box_pharmacy", (x0 + 6, x1 - 6), GLASS_Y - 11, (HEAD - 32, HEAD - 14), 0.8)
    f.picture("hours", (x0 + 24, x0 + 48), DOOR_Y - 0.4, (150, 174), 0.18)
    f.picture("poster_glow", (40, 104), GLASS_Y - 1.0, (60, 156), 0.35)
    f.vinyl("免费送药  FREE DELIVERY", (682, GLASS_Y - 0.1, 298), 14, "msyhbd.ttc", "#0c7a45", 0.0, fit=164)
    f.number("760", (500, DOOR_Y - 0.6, 268), 18, ALU)
    for x in (x0 - 20, x1 + 20): f.pot((x, -106, 0), 18, 48, 50, int(x), "#f2f5f3", "ball")
    f.camera(200, HEAD - 14, -72)


def pizza(f):
    red, cream = painted(f, "#a81d17"), painted(f, "#f1e6cc")
    tile = stoned(f, "#f3ede0", TILE)
    x0, x1 = f.door
    f.base("#4a4a4c")
    f.pier((0, x0), stoned(f, "#a81d17", TILE), foot=False, cap=False)
    f.pier((478, 500), stoned(f, "#a81d17", TILE), foot=False, cap=False)
    f.stone((x1, 478), (-72, -20), (14, 98), "#f3ede0", TILE, bevel=0.5)
    f.stone((x1, 478), (-72.6, -70), (50, 58.3), "#a81d17", TILE, bevel=0.2)
    f.metal((x1 - 2, 484), (-108, -50), (98, 102), "#d5d7d9", bevel=1)   # counter for slices on the go
    for x in (200, 330, 450): f.wire(METAL, [(x, -74, 78), (x, -100, 97)], 1.2, 8, srgb(STEEL), 1.0)
    f.window((x1, 478), (102, HEAD), cols=(x1 + 106, x1 + 212), rows=(310,), make=red, bar=6)
    f.entrance(red, floor="#c9c2b0", kind=TILE, tint=ALU, transom_rows=(), blind=True)
    f.lintel(red)
    f.band(cream, trim=red)
    f.crown(METAL, "#a81d17")
    f.letters("VICO NOVE", (206, -80, 478), 60, "COOPBL.TTF", "#e2281e", 0.85, 5, "#5a0f0a", fit=330)
    f.neon("pizza", (430, -84, 482), 54, "BRUSHSCI.TTF", "#ff7a2e", 1.0, 0.9, fit=104)
    f.awning((10, 490), HEAD + 12, 50, 62, "cloth_red", None, 17)
    f.blade("blade_pizza", 474, 330, 56, 56, shape="round", rim="#a81d17", y=-80)
    f.picture("open_neon", (396, 466), GLASS_Y - 1.4, (262, 297), 1.0)
    f.vinyl("$3.50 SLICE", (x1 + 53, GLASS_Y - 0.1, 266), 17, "COOPBL.TTF", "#ffe9bd", 0.35, fit=92)
    f.number("9", ((x0 + x1) / 2, DOOR_Y - 0.6, 268), 20)
    for i, h in enumerate((13, 17)):   # shakers on the counter
        f.lathe(METAL, (404 + i * 14, -92, 102), [(0, 0), (3, 0), (3, h * 0.7), (2, h * 0.86), (0, h * 0.9)], 14, tint=srgb(("#b3201b", "#d5d7d9")[i]), glow=i)
    f.pot((26, -104, 0), 15, 34, 60, 4, "#a8552f", "loose")


def phones(f):
    white, dark = painted(f, "#f1efea"), painted(f, "#2b2d30")
    x0, x1 = f.door
    f.base("#9a9791", LIME, 6)
    steel = raw(f, "#aeb2b6")
    for p in ((0, 34), (766, 800)): f.pier(p, white, foot=False, cap=False, out=84)
    white((34, 766), (-84, 0), (HEAD - 8, BAND + 10), bevel=2)
    f.band(white, (BAND, CROWN), 84, inset=False)
    f.crown(METAL, "#f1efea", style="plain", out=84)
    for r in ((34, 36), (764, 766)): f.colour(r, (-80, -76), (6, HEAD - 8), "#ff7a4a", 0.9, bevel=0.3)   # line of light inside the portal
    f.colour((36, 764), (-80, -76), (HEAD - 11, HEAD - 8), "#ff7a4a", 0.9, bevel=0.3)
    for a, b in ((36, x0), (x1, 764)):
        steel((a, b), (-72, -30), (6, 14), bevel=0.6)
        f.window((a, b), (14, HEAD - 8), cols=((a + b) / 2,), make=steel, bar=3, thin=1.6, deep=6)
    f.entrance(steel, floor="#b9b5ad", kind=LIME, leaves=2, tint=ALU, handle="long", frame=4, transom_rows=(), bar=5)
    f.letters("plink", (400, -84, 472), 88, "BAUHS93.TTF", "#ff5b2e", 0.85, 7, "#f1efea", stand=0)
    f.blade("blade_plink", 40, 330, 54, 54, rim="#f1efea", y=-84)
    f.vinyl("talk less. say more.", (106, GLASS_Y - 0.1, 330), 15, "GOTHICB.TTF", "#ff5b2e", 0.2, fit=118)
    for x in (17, 783): f.sconce(x, 236, -84, ALU, 60, 4)
    f.camera(400, HEAD - 22, -70)


def sneakers(f):
    black, steel = painted(f, "#151618"), raw(f, "#5b5e62")
    x0, x1 = f.door
    f.base("#2c2c2e")
    for p in ((0, 26), (774, 800)): f.pier(p, stoned(f, "#4a4644", BRICK), foot=False, cap=False)
    for x in (30, 770):   # rolled steel posts
        for r in ((-81, -78), (-58, -55)): steel((x - 9, x + 9), r, (0, BAND), bevel=0.4)
        steel((x - 1.2, x + 1.2), (-79, -57), (0, BAND), bevel=0.2)
    f.riser((26, x0), 30, black)
    f.riser((x1, 774), 30, black)
    f.window((26, x0), (32, HEAD), cols=(168, 309, 450), rows=(238, 334), make=black, bar=5, thin=2.6)
    f.window((x1, 774), (32, HEAD), rows=(238, 334), make=black, bar=5, thin=2.6)
    f.entrance(black, floor="#5a5958", tint="#e8ff3a", handle="long", transom_rows=(369,), plate=STEEL)
    for r in ((-86, -83), (-62, -59)): steel((0, 800), r, (HEAD, BAND), bevel=0.4)
    steel((0, 800), (-85, -60), (HEAD + 9, HEAD + 11), bevel=0.2)
    for i in range(16): f.tube(METAL, (25 + i * 50, -87, HEAD + 4), (25 + i * 50, -85, HEAD + 4), 1.5, sides=6, tint=srgb("#5b5e62"), glow=1)
    # perforated band: folded sheet
    f.paint((0.5, 799.5), (-68, -58), (BAND, CROWN + 6), "#0c0d0f", bevel=0.2)   # no daylight between the folds
    for i in range(80): f.paint((i * 10 + 0.6, i * 10 + 9.4), (-81 - (i % 2) * 1.6, -60), (BAND, CROWN + 8), "#1b1c1f", bevel=0.8)
    f.crown(METAL, "#151618", style="plain", z=CROWN + 8)
    f.letters("KERB", (250, -84, 470), 104, "seguibl.ttf", "#ffffff", 0.95, 8, "#e8ff3a", stand=3)
    f.colour((420, 776), (-87, -83), (474, 480), "#e8ff3a", 1.0, bevel=0.6)
    f.letters("sneakers + repairs", (776, -84, 490), 26, "bahnschrift.ttf", "#ffffff", 0.6, 3, align="RIGHT")
    f.blade("blade_kerb", 744, 326, 58, 58, rim="#151618", y=-82)
    f.vinyl("DROP 07 · FRIDAY", (239, GLASS_Y - 0.1, 206), 20, "seguibl.ttf", "#e8ff3a", 0.3, fit=130)
    f.picture("poster_run", (716, 766), GLASS_Y - 0.8, (70, 145), 0.22)
    f.metal((90, 330), (-112, -92), (44, 47), "#5b5e62", bevel=0.8)   # rail to lock a bike to
    for x in (104, 316): f.metal((x - 2, x + 2), (-104, -100), (0, 44), "#5b5e62", bevel=0.4)
    f.camera(560, HEAD - 16, -72)


def bank(f):
    lime, bronze = stoned(f, "#d9cfbb"), raw(f, "#7a5a3c")
    x0, x1 = f.door
    f.base("#5d5a57", GRANITE, 30, 84)
    for p in ((0, 62), (938, 1000), (x0 - 44, x0 - 4), (x1 + 4, x1 + 44)):
        for i in range(8): lime((p[0] + 0.3, p[1] - 0.3), (-80, 0), (30 + i * 53, 30 + (i + 1) * 53 - 1.4), bevel=1.6)   # coursed blocks
        lime((p[0] - 3, p[1] + 3), (-86, 0), (438, BAND), bevel=2)
        lime((p[0] - 2, p[1] + 2), (-84, 0), (30, 46), bevel=2)
    for a, b in ((62, x0 - 44), (x1 + 44, 938)):
        lime((a, b), (-76, -20), (30, 58), bevel=1)
        f.window((a, b), (60, HEAD), cols=((a + b) / 2,), rows=(330,), make=bronze, bar=7, thin=4, sill=4)
    f.entrance(bronze, floor="#8f877a", kind=LIME, leaves=2, tint=BRASS, handle="long", transom_rows=(369,), side=False)
    for s in (x0, x1): lime((s - 5, s + 5), (-72, 0), (0, HEAD), bevel=0.6)
    lime((0, 1000), (-80, 0), (HEAD, BAND), bevel=1)
    f.band(lime, inset=False)
    f.crown(STONE, "#d9cfbb", LIME)
    f.mould(STONE, [(80, BAND), (84, BAND + 1), (86, BAND + 5), (83, BAND + 8), (80, BAND + 8)], (0, 1000), tint=srgb("#d9cfbb"))
    f.letters("ALDERWAY BANK", (500, -80, 478), 50, "PERTIBD.TTF", "#fff0d2", 0.55, 4, "#7a5a3c", stand=3, spacing=1.18)
    for x in (31, 969, x0 - 24, x1 + 24): f.sconce(x, 250, -80, "#7a5a3c", 44, 7)
    f.blade("blade_bank", 90, 344, 50, 50, y=-82, rim="#7a5a3c")
    f.vinyl("PRIVATE · BUSINESS · HOME", (140, GLASS_Y - 0.1, 306), 9, "GILB____.TTF", "#ffffff", 0.2, fit=130)
    f.picture("atm", (846, 926), GLASS_Y - 1.0, (292, 322), 0.9)
    f.number("300", (500, DOOR_Y - 0.6, 268), 18)
    for x in (x0 - 24, x1 + 24): f.pot((x, -112, 0), 20, 46, 104, int(x) + 3, "#3a332c", "cone")
    f.camera(330, HEAD - 14, -72)


def noodles(f):
    dark, slat = timber(f, "#4a2c1c"), timber(f, "#7a4a2c")
    x0, x1 = f.door
    f.base("#2e2c2b")
    for p in ((0, 24), (476, 500)): f.pier(p, dark, foot=False, cap=False)
    f.wood((24, x0), (-66, -30), (14, 78), "#4a2c1c", bevel=0.6)
    for i in range(int((x0 - 26) / 9)): slat((27 + i * 9, 32 + i * 9), (-73, -64), (16, 76), bevel=0.7)
    dark((22, x0), (-80, -40), (76, 82), bevel=1.2)
    f.window((24, x0), (82, 344), cols=(24 + (x0 - 24) / 3, 24 + 2 * (x0 - 24) / 3), rows=(300,), make=dark, bar=6, thin=4)
    f.window((x1, 476), (82, 344), rows=(300,), make=dark, bar=5)
    f.wood((x1, 476), (-70, -30), (14, 82), "#4a2c1c", bevel=0.6)
    f.entrance(dark, floor="#4c4845", tint=BLACK, soffit=338, door_h=252, ceiling="#7a4a2c", above=False, handle="d")
    for i in range(3):   # split curtain over the door
        a = x0 + 6 + i * (x1 - x0 - 12) / 3
        b = a + (x1 - x0 - 12) / 3 - 1.2
        for t in (0, 1): f.colour((a, b), (GLASS_Y - 8 - 0.4 * i, GLASS_Y - 7.4 - 0.4 * i), (268, 326), "#8c1518", bevel=0.1)
        f.text(SIGN, "来碗面"[i], ((a + b) / 2, GLASS_Y - 8.2 - 0.4 * i, 284), 27, "STXINGKA.TTF", 0.1, 0, srgb("#ffe2a3"), 0.1, uv=LAMP)
    f.tube(WOOD, (x0, GLASS_Y - 8, 328), (x1, GLASS_Y - 8, 328), 1.6, sides=10, tint=srgb("#7a4a2c"))
    # tiled eave
    for i in range(3): dark((0, 500), (-80 - i * 9, 0), (346 + i * 7, 352 + i * 7), bevel=0.8)
    for i in range(36):
        x = 6.6 + i * 13.9
        f.tube(STONE, (x, -84, 402), (x, -138, 371), 5.4, sides=12, tint=srgb("#3b4145"), glow=LIME)
        f.tube(STONE, (x, -137, 371.6), (x, -140, 370), 6.0, sides=14, tint=srgb("#4a5156"), glow=LIME)
    f.box(STONE, (250, -110, 383), (500, 68, 4), 0.6, srgb("#2e3336"), LIME, roll=29.7)
    f.stone((0, 500), (-88, 0), (398, 408), "#3b4145", LIME, bevel=2.5)
    f.wood((0, 500), (-74, 0), (344, BAND + 4), "#4a2c1c", bevel=0.4)
    f.band(dark, (404, CROWN), 78, inset=False)
    f.wood((20, 480), (-84, -77), (416, 530), "#2a1610", bevel=1.4)
    for r in (((20, 480), (416, 420)), ((20, 480), (526, 530)), ((20, 24), (416, 530)), ((476, 480), (416, 530))): f.metal(r[0], (-86, -82), r[1], BRASS, bevel=0.8)
    f.crown(WOOD, "#4a2c1c", style="slab")
    f.letters("老巷面馆", (182, -84, 446), 74, "STXINGKA.TTF", "#ffd27a", 0.75, 4, "#7a4a10", fit=290)
    f.letters("LAO XIANG", (404, -84, 478), 27, "TCCB____.TTF", "#ffd27a", 0.6, 2.5, "#7a4a10", fit=124)
    f.letters("NOODLE BAR", (404, -84, 448), 23, "TCCB____.TTF", "#ff6a4a", 0.8, 2.5, "#5a1208", fit=124)
    for x in (x0 - 24, 470): lantern(f, x, -112, 322, 19)
    f.blade("blade_noodle", 12, 196, 50, 150, y=-80, rim="#2a1610")
    neon_bowl(f, 176, GLASS_Y - 2.0, 226)
    f.pot((x0 - 60, -98, 0), 15, 38, 62, 9, "#2e2c2b", "loose", ("#4a7a3a", "#6a9a4a", "#8ab05a"))


def lantern(f, x, y, z, r):
    """A red paper lantern with ribs and a tassel."""
    prof = [(r * (0.40 + 0.60 * math.sin(math.pi * (0.12 + 0.76 * i / 12))), -r * 0.8 + 1.6 * r * i / 12) for i in range(13)]
    f.lathe(SIGN, (x, y, z), prof, 28, tint=(1.0, 0.20, 0.08), glow=0.75, sharp=80)
    for i in range(24):   # ribs
        a = i * math.pi / 12
        f.wire(SIGN, [(x + (p + 0.25) * math.cos(a), y + (p + 0.25) * math.sin(a), z + h) for p, h in prof], 0.22, 4, srgb("#7a1410"), 0.0)
    for h in (-1, 1): f.tube(METAL, (x, y, z + h * r * 0.8 - 1.6), (x, y, z + h * r * 0.8 + 1.6), r * 0.52, sides=22, tint=srgb(BRASS), glow=1)
    f.wire(METAL, [(x, y, z + r * 0.8), (x, y, z + r * 0.8 + 18)], 0.4, 5, srgb(BLACK))
    for i in range(12): f.wire(SIGN, [(x + 1.4 * math.cos(i), y + 1.4 * math.sin(i), z - r * 0.86), (x + 2.0 * math.cos(i), y + 2.0 * math.sin(i), z - r * 0.86 - 15)], 0.25, 4, srgb("#d8a03a"))


def neon_bowl(f, x, y, z):
    red, gold, blue = "#ff3a2a", "#ffb03a", "#58c8ff"
    f.wire(SIGN, [(x - 36, y, z), (x + 36, y, z)], 0.8, 8, srgb(red), 1.0)
    f.wire(SIGN, [(x + 34 * math.cos(t), y, z - 3 - 26 * math.sin(t)) for t in [i * math.pi / 14 for i in range(15)]], 0.8, 8, srgb(red), 1.0)
    f.wire(SIGN, [(x - 12, y, z - 33), (x + 12, y, z - 33)], 0.8, 8, srgb(red), 1.0)
    for k in range(3): f.wire(SIGN, [(x - 18 + k * 16 + 4 * math.sin(i * 0.8 + k), y, z + 8 + i * 3.4) for i in range(9)], 0.7, 8, srgb(blue), 0.8)
    for s in (0, 5): f.wire(SIGN, [(x - 8 + s, y - 1.5, z + 2), (x + 40 + s, y - 1.5, z + 40)], 0.7, 8, srgb(gold), 1.0)


def flowers(f):
    sage, cream = painted(f, "#8fa58c"), painted(f, "#efe9da")
    x0, x1 = f.door
    f.base("#8d877c", LIME)
    for p in ((0, x0), (472, 500)): f.pier(p, sage, flutes=2 if p[0] == 0 else 1)
    f.riser((x1, 472), 50, sage, 3)
    f.window((x1, 472), (52, HEAD), cols=(x1 + 104, x1 + 208), rows=(322,), make=cream, bar=6)
    f.entrance(sage, floor="#c9bfae", kind=LIME, tint=BRASS, ceiling="#c99a68", transom_rows=(369,), blind=True)
    f.lintel(sage)
    f.band(sage, trim=cream)
    f.crown(METAL, "#8fa58c")
    f.letters("Fern & Foxglove", (250, -80, 480), 62, "GARABD.TTF", "#fff7e4", 0.6, 3, "#5c6e58", fit=430)
    f.awning((x1 - 6, 482), HEAD + 6, 46, 60, "cloth_sand", None, 17)
    f.blade("blade_flowers", 24, 344, 56, 56, shape="round", rim="#5c6e58")
    hues = ("#e8455a", "#f4a7c0", "#f4d35e", "#ffffff", "#b45adf", "#ff8a3c", "#7a5ae0")
    for i in range(6):   # buckets on a two-step stand
        x, back = 190 + i * 48, i % 2
        z = 30 if back else 0
        y = -92 if back else -116
        if back: f.wood((x - 20, x + 20), (-108, -80), (0, 30), "#a8794c", bevel=0.8)
        f.lathe(METAL, (x, y, z), [(0, 0), (11, 0), (15, 36), (15.6, 36.6), (14.4, 36.6), (13.8, 34)], 22, tint=srgb(("#b9bcbf", "#c46a43", "#5c6b62")[i % 3]), glow=1 if i % 3 == 0 else 0)
        f.blooms((x, y, z + 34), 18.5, i + 11, hues[(i * 3) % 7], 46, 30, 4.0)
    f.pot((24, -98, 0), 16, 44, 74, 21, "#c46a43", "loose")
    for i in range(26):   # ivy over the corner of the sign
        t = i / 25
        f.leafy((478 - 150 * t + 12 * math.sin(i), -90 - 4 * math.sin(i * 1.7), 552 - 8 * math.sin(i * 2.1) - 60 * max(0, 0.32 - t)), 15 - 6 * t, i + 400, ("#3a6a34", "#557f42", "#2f5a2c"), 42, 8)
    for i in range(9): f.leafy((482 + 6 * math.sin(i * 2), -88, 520 - i * 22), 13 - i * 0.7, i + 440, ("#3a6a34", "#557f42", "#2f5a2c"), 46, 8)
    f.number("27", ((x0 + x1) / 2, DOOR_Y - 0.6, 268), 17)


def laundry(f):
    alu = raw(f, ALU)
    x0, x1 = f.door
    f.base("#6a6c6c")
    tile = stoned(f, "#3fb0bf", TILE)
    for p in ((0, 24), (776, 800), (24, x0)): f.pier(p, tile, foot=False, cap=False)
    f.stone((x1, 776), (-72, -20), (14, 56), "#3fb0bf", TILE, bevel=0.5)
    f.stone((x1, 776), (-72.5, -70), (39, 47.4), "#f3f6f6", TILE, bevel=0.2)
    alu((x1, 776), (-76, -40), (56, 61), bevel=0.8)
    f.window((x1, 776), (61, HEAD - 20), cols=(x1 + 195, x1 + 390), rows=(330,), make=alu, bar=5, thin=4.4)
    f.shutter_box((x1, 776), (HEAD - 22, HEAD + 6))
    f.entrance(alu, floor="#b4b8b8", kind=TILE, tint=STEEL, soffit=HEAD - 24, door_h=250, above=False, blind=True)
    f.metal((x0 - 4, x1 + 4), (-84, 0), (HEAD - 22, HEAD + 6), ALU, bevel=1)
    alu((0, 800), (-74, 0), (HEAD, BAND), bevel=0.6)
    f.metal((0, 800), (-90, 0), (BAND - 2, CROWN + 6), "#d9dcde", bevel=1.6)
    f.picture("box_laundry", (10, 790), -90.4, (BAND + 3, CROWN + 1), 0.75)
    f.crown(METAL, "#c3c7ca", 1.0, z=CROWN + 6, style="plain", out=88)
    f.blade("blade_laundry", 24, 318, 56, 56, rim=ALU, y=-80)
    f.neon("24 hrs", (690, GLASS_Y - 2, 262), 44, "BRUSHSCI.TTF", "#ff4a8a", 1.0, 0.85)
    f.wire(SIGN, [(690 + 62 * math.cos(t), GLASS_Y - 2, 274 + 27 * math.sin(t)) for t in [i * math.pi / 24 for i in range(48)]], 0.7, 8, srgb("#58e0ff"), 0.9, closed=True)
    f.vinyl("WASH  3.75   DRY  .25 / 6 MIN", (286, GLASS_Y - 0.1, 342), 15, "FRADMCN.TTF", "#0b5a66", 0.0, fit=176)
    f.picture("poster_dance", (212, 256), GLASS_Y - 0.8, (90, 156), 0.30)   # the light of the room: without it a poster is a black hole at night
    f.picture("poster_film", (262, 306), GLASS_Y - 0.8, (90, 156), 0.30)
    for i in range(2):   # louvres breathe above the door pier
        f.metal((30, 62), (-80.6, -78), (90 + i * 60, 136 + i * 60), "#8f9499", bevel=0.4)
        for k in range(8): f.box(METAL, (46, -81.6, 95 + i * 60 + k * 5), (28, 3.2, 0.8), 0.2, srgb("#b4b8bb"), 1.0, roll=35)
    f.pot((744, -106, 0), 16, 42, 58, 31, "#d9dcde", "ball")
    f.camera(500, HEAD - 38, -76)


def showroom(f):
    ti, line = raw(f, "#4b5056"), "#bff2ff"
    x0, x1 = f.door
    f.base("#232528", GRANITE, 8)
    # a portal of folded titanium plates, with a line of light in each fold
    for p, s in (((0, 40), 1), ((960, 1000), -1)):
        ti(p, (-78, 0), (8, BAND + 12), bevel=0.8)
        for i in range(5): ti((p[0] + 1, p[1] - 1), (-83 + (i % 2) * 2.4, -76), (10 + i * 91, 10 + (i + 1) * 91 - 1.6), bevel=1.0)
        e = p[1] if s > 0 else p[0]
        f.colour((e - 1.2, e + 1.2), (-80, -74), (8, HEAD), line, 0.95, bevel=0.3)
    f.colour((40, 960), (-80, -74), (HEAD - 1.2, HEAD + 1.2), line, 0.95, bevel=0.3)
    for i in range(8): ti((i * 125 + 0.8, i * 125 + 124.2), (-83 - (i % 2) * 2, 0), (HEAD + 6, CROWN + 6), bevel=1.2)
    f.crown(METAL, "#4b5056", 1.0, z=CROWN + 6, style="plain", out=80)
    dark = painted(f, "#101214")
    dark((2, 998), (-8, -4), (HEAD + 8, CROWN + 4), bevel=0.1)   # behind the open joints
    f.window((40, x0), (8, HEAD), cols=(253, 466), make=dark, bar=2.4, thin=1.2, deep=5)
    f.window((x1, 960), (8, HEAD), make=dark, bar=2.4, deep=5)
    f.entrance(dark, floor="#2c2e31", leaves=2, tint=ALU, handle="long", frame=4, bar=4)
    f.letters("ORBITAL", (500, -86, 474), 60, "GOTHIC.TTF", "#eafcff", 0.9, 4, "#30353a", stand=4, spacing=1.45, bold=0.012)
    f.blade("blade_orbital", 946, 330, 54, 54, y=-84, rim="#4b5056")
    f.vinyl("the future, by appointment", (146, GLASS_Y - 0.1, 26), 11, "GOTHIC.TTF", "#dff8ff", 0.3)
    f.vinyl("open 10 — 9", (904, GLASS_Y - 0.1, 26), 9, "GOTHIC.TTF", "#dff8ff", 0.3)
    for x in (120, 560):   # low lit bollards
        f.lathe(METAL, (x, -116, 0), [(0, 0), (8, 0), (8, 62), (7, 64), (0, 64)], 24, tint=srgb("#4b5056"), glow=1)
        f.ring(SIGN, (x, -116, 56), 8.1, 0.7, tint=srgb(line), glow=0.9, sides=28)


def hotel(f):
    black, brass = stoned(f, "#2e2b2a", GRANITE), raw(f, BRASS)
    x0, x1 = f.door
    f.base("#3a3634", GRANITE, 24, 84)
    for p in ((0, 56), (944, 1000), (x0 - 46, x0 - 2), (x1 + 2, x1 + 46)):
        black(p, (-80, 0), (24, BAND), bevel=1.2)
        for r in ((p[0] + 4, p[0] + 6), (p[1] - 6, p[1] - 4)): brass(r, (-80.8, -79), (40, BAND - 20), bevel=0.2)
        brass((p[0] - 1, p[1] + 1), (-82, -70), (24, 30), bevel=0.8)
    for a, b in ((56, x0 - 46), (x1 + 46, 944)):
        black((a, b), (-74, -20), (24, 52), bevel=1)
        f.window((a, b), (54, HEAD), cols=(a + (b - a) / 3, a + 2 * (b - a) / 3), rows=(330,), make=brass, bar=5, thin=2.4, sill=4)
    f.entrance(brass, floor="#cfc6b4", kind=LIME, leaves=2, tint=BRASS, handle="long", side=False, transom_rows=(369,))
    for s in (x0, x1): black((s - 4, s + 4), (-72, 0), (0, HEAD), bevel=0.6)
    black((0, 1000), (-80, 0), (HEAD, BAND), bevel=0.8)
    f.band(black, inset=False)
    for r in ((BAND + 2, BAND + 4.5), (CROWN - 5, CROWN - 2.5)): brass((0, 1000), (-81.4, -79), r, bevel=0.3)
    f.crown(STONE, "#2e2b2a", GRANITE)
    f.letters("HOTEL VESPERINE", (500, -80, 478), 50, "PERTIBD.TTF", "#ffdc9e", 0.8, 4, BRASS, stand=3, spacing=1.16)
    # the canopy: a brass box with bulbs below and along its edge
    cx0, cx1, cz = x0 - 50, x1 + 50, 312
    f.paint((cx0, cx1), (-148, -60), (cz, cz + 22), "#1c1917", bevel=1.5)
    for r in ((cz - 1, cz + 3), (cz + 19, cz + 23)): brass((cx0 - 1, cx1 + 1), (-149.5, -60), r, bevel=1)
    f.colour((cx0 + 4, cx1 - 4), (-144, -64), (cz - 1.2, cz - 0.8), "#f0dcb4", 0.25, bevel=0.1)
    for i in range(11):
        for k in range(4): f.blob((cx0 + 16 + i * (cx1 - cx0 - 32) / 10, -136 + k * 21, cz - 2.4), 2.6, WARM, 1.0, sides=10)
    for i in range(21): f.blob((cx0 + 8 + i * (cx1 - cx0 - 16) / 20, -148.2, cz + 11), 1.9, WARM, 1.0, sides=8)
    for x in (cx0 + 10, cx1 - 10): f.wire(METAL, [(x, -140, cz + 22), (x, -78, HEAD + 14)], 1.0, 8, srgb(BRASS), 1.0)
    for x in (28, 972, x0 - 24, x1 + 24): f.sconce(x, 232, -80, BRASS, 46, 7)
    f.blade("blade_hotel", 28, 322, 44, 124, y=-82, rim=BRASS)
    for i, x in enumerate((x0 - 24, x1 + 24)): f.pot((x, -112, 0), 20, 44, 104, 50 + i, "#1c1917", "cone")
    f.colour((x0 + 8, x1 - 8), (-148, -72), (0.4, 1.4), "#5b1a20", bevel=0.3)   # runner
    f.number("88", (500, DOOR_Y - 0.6, 268), 18)


def tea(f):
    white, blue = painted(f, "#f4f3ef"), painted(f, "#a9cfe0")
    x0, x1 = f.door
    f.base("#b9bcbe", LIME)
    for p in ((0, 26), (474, 500)): f.pier(p, white, foot=False, cap=False)
    # an arched window in a tiled wall
    cx, half, spring = (26 + x0) / 2, (x0 - 26) / 2 - 18, 280
    f.pane((26, GLASS_Y), (x0, GLASS_Y), (56, HEAD))
    pale = stoned(f, "#cfe4ee", TILE)
    pale((26, x0), (-72, -20), (14, 56), bevel=0.5)
    arc = [(cx + half * math.cos(t), spring + half * math.sin(t)) for t in [math.pi * i / 32 for i in range(33)]]
    front = -74
    for (xa, za), (xb, zb) in zip(arc, arc[1:]):   # wall above the arch, and the reveal
        v = [(xb, front, zb), (xa, front, za), (xa, front, HEAD + 2), (xb, front, HEAD + 2)]
        f.add(STONE, v, [(0, -1, 0)] * 4, [[0, 1, 2, 3]], srgb("#cfe4ee"), TILE, [(p[0] / 100, p[2] / 100) for p in v])
        na, nb = (cx - xa, spring - za), (cx - xb, spring - zb)
        r = [(xa, front, za), (xb, front, zb), (xb, GLASS_Y, zb), (xa, GLASS_Y, za)]
        f.add(METAL, r, [(na[0], 0, na[1]), (nb[0], 0, nb[1]), (nb[0], 0, nb[1]), (na[0], 0, na[1])], [[0, 1, 2, 3]], srgb("#f4f3ef"), 0.0)
    for a, b in ((26, cx - half), (cx + half, x0)): pale((a, b), (front, GLASS_Y + 1), (56, HEAD + 2), bevel=0.3)
    f.wire(METAL, [(cx + half + 1.5, front - 1, 58)] + [(cx + (half + 1.5) * math.cos(t), front - 1, spring + (half + 1.5) * math.sin(t)) for t in [math.pi * i / 32 for i in range(33)]] + [(cx - half - 1.5, front - 1, 58)], 2.6, 10, srgb("#f4f3ef"))
    f.wire(SIGN, [(cx + half + 7, front - 2, 60)] + [(cx + (half + 7) * math.cos(t), front - 2, spring + (half + 7) * math.sin(t)) for t in [math.pi * i / 32 for i in range(33)]] + [(cx - half - 7, front - 2, 60)], 0.8, 8, srgb("#bfe6ff"), 0.95)
    white((26, x0), (-82, -50), (54, 60), bevel=1.4)
    white((cx - 1.5, cx + 1.5), (GLASS_Y - 5, GLASS_Y), (60, spring + half), bevel=0.4)
    white((26, x0), (GLASS_Y - 5, GLASS_Y), (spring - 1.5, spring + 1.5), bevel=0.4)
    f.riser((x1, 474), 56, white)
    f.window((x1, 474), (58, HEAD), make=white, bar=4)
    f.entrance(white, floor="#dfe3e4", kind=LIME, tint="#e0b4a0", handle="d", ceiling="#e8c79a")
    f.lintel(white)
    f.band(white, inset=False)
    f.crown(METAL, "#f4f3ef", style="slab")
    f.letters("初雪茶铺", (146, -80, 474), 66, "STXINGKA.TTF", "#2c86bd", 0.9, 5, "#f4f3ef", stand=3, fit=240)
    f.letters("FIRST SNOW TEA", (378, -80, 484), 30, "GOTHICB.TTF", "#dd4f74", 0.9, 4, "#f4f3ef", stand=3, fit=204)
    f.blade("blade_tea", 480, 344, 56, 56, shape="round", rim="#f4f3ef")
    for i, t in enumerate(("奶盖 · 冷萃", "水果茶 · 芋圆")): f.vinyl(t, (cx + (i * 2 - 1) * half / 2, GLASS_Y - 0.1, 258), 15, "msyhbd.ttc", "#e0637f", 0.2)
    for i, x in enumerate((78, 168)):   # stools like marshmallows
        f.lathe(METAL, (x, -112, 0), [(0, 0), (15, 0), (18, 4), (18, 38), (15, 43), (0, 44)], 26, tint=srgb(("#f2b7c4", "#a9cfe0")[i]), sharp=60)
    f.pot((262, -106, 0), 15, 40, 56, 71, "#f4f3ef", "ball")
    f.number("16", ((x0 + x1) / 2, DOOR_Y - 0.6, 268), 16, "#e0b4a0")


def barber(f):
    ox, cream = painted(f, "#5b1420"), painted(f, "#efe5cf")
    x0, x1 = f.door
    f.base("#4a4645")
    f.pier((0, x0), ox, flutes=2)
    f.pier((476, 500), ox, flutes=1)
    f.riser((x1, 476), 66, ox, 3)
    f.window((x1, 476), (68, HEAD), cols=(x1 + 105, x1 + 210), rows=(322,), make=ox, bar=7)
    f.entrance(ox, floor="#d8d0bf", kind=TILE, tint=BRASS, ceiling="#7a4d2c", transom_rows=(369,), handle="d", blind=True)
    f.lintel(ox)
    f.band(cream, trim=ox)
    f.crown(METAL, "#5b1420")
    f.letters("STRAIGHT & NARROW", (250, -80, 492), 38, "ROCKB.TTF", "#7a1a28", 0.0, 3, "#3a0c14", fit=420)
    f.letters("BARBERS - SINCE NOON", (250, -80, 465), 18, "ROCK.TTF", "#7a1a28", 0.0, 1.6, "#3a0c14", fit=300)
    for x in (90, 250, 410): f.gooseneck(x, tint=BRASS)
    pole(f, 22, -96, 196, 78)
    f.blade("blade_barber", 476, 340, 56, 56, shape="round", rim="#5b1420", lit=0.35)
    for i, t in enumerate(("HOT SHAVE", "FADES", "BEARDS")): f.vinyl(t, (x1 + 54 + i * 104, GLASS_Y - 0.1, 298), 13, "ROCKB.TTF", "#ffdc9a", 0.25)
    f.number("62", ((x0 + x1) / 2, DOOR_Y - 0.6, 268), 17)
    f.wood((210, 400), (-120, -88), (43, 48), "#7a4d2c", bevel=1.2)
    f.wood((210, 400), (-90, -86), (56, 92), "#7a4d2c", bevel=1.2)
    for x in (226, 384):
        f.wire(METAL, [(x, -118, 0), (x, -114, 43), (x, -90, 43), (x, -86, 92)], 1.6, 8, srgb(BLACK))
        f.wire(METAL, [(x, -90, 43), (x, -84, 0)], 1.6, 8, srgb(BLACK))
    f.pot((444, -106, 0), 17, 44, 64, 81, "#3a0c14", "ball")


def pole(f, x, y, z, h, r=8.5, sides=48, rise=26.0):
    """The striped pole: red and blue bands wound round a white core, lit from inside."""
    v, n, c, faces = [], [], [], []
    hues = [srgb(k) for k in ("#f7f3ea", "#d8202c", "#f7f3ea", "#1f4fa8")]
    for b in range(-4, math.ceil(h / rise * 4)):   # each band climbs once round in `rise` centimetres
        for j in range(sides):
            quad = []
            for jj, bb in ((j, b), (j + 1, b), (j + 1, b + 1), (j, b + 1)):
                a = 2 * math.pi * jj / sides
                quad.append((x + r * math.cos(a), y + r * math.sin(a), z + min(max((bb / 4 + jj / sides) * rise, 0), h)))
            if quad[2][2] - quad[1][2] + quad[3][2] - quad[0][2] < 0.01: continue
            faces.append([len(v) + k for k in range(4)])
            v += quad
            n += [((p[0] - x) / r, (p[1] - y) / r, 0) for p in quad]
            c += [hues[b % 4]] * 4
    f.add(SIGN, v, n, faces, np.array(c), 0.55, np.tile([LAMP], (len(v), 1)))
    for s, zz in ((-1, z), (1, z + h)):
        f.lathe(METAL, (x, y, zz), [(0, 0), (r + 1.6, 0), (r + 2.2, 2), (r + 1.4, 5), (r * 0.7, 8), (0, 9)] if s > 0 else [(0, -9), (r * 0.7, -8), (r + 1.4, -5), (r + 2.2, -2), (r + 1.6, 0), (0, 0)], 30, tint=srgb(BRASS), glow=1)
        f.metal((x - 2, x + 2), (y, -78), (zz - 1 + s * 2, zz + 3 + s * 2), BRASS, bevel=0.4)
    f.ball(METAL, (x, y, z + h + 11), 4.6, tint=srgb(BRASS), glow=1)


def shutter(f):
    """A closed hardware shop: brick, a painted-over shutter, posters, an awning frame that lost its cloth."""
    f.w = 500
    brick = stoned(f, "#8a4a38", BRICK)
    f.stone((0, 500), (-78, 0), (-20, 12), "#6d6a66", LIME, bevel=1.5)
    for p in ((0, 34), (466, 500)): brick(p, (-76, 0), (12, BAND), bevel=0.5)
    x0, x1, z0, z1 = 34, 466, 14, 392
    r = RECT["graffiti"]
    n = 47
    dz = (z1 - z0) / n
    for i in range(n):   # each lath is a shallow roll, printed with its share of the painting
        za = z0 + i * dz
        prof = [(0.0, 0.0), (1.9, 0.22), (2.3, 0.5), (1.9, 0.78), (0.0, 0.94), (0.0, 1.0)]
        v, nn, uv = [], [], []
        for o, t in prof:
            for x in (x0, x1):
                v.append((x, -58 - o, za + t * dz))
                nn.append((0, -1, (t - 0.5) * 1.5 if o else (-0.8 if t < 0.5 else 0.9)))
                uv.append((r[0] + (r[2] - r[0]) * (0 if x == x0 else 1), r[1] + (r[3] - r[1]) * (i + t) / n))
        f.add(SIGN, v, nn, [[2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2] for k in range(len(prof) - 1)], (0.92, 0.92, 0.92), 0.0, uv)
    for s in (x0, x1): f.metal((s - 5, s + 5), (-70, -50), (12, z1), "#6b6e70", bevel=0.8)
    f.metal((x0, x1), (-64, -52), (z0 - 3, z0 + 5), "#6b6e70", bevel=1)
    for x in (150, 350):   # hasps and padlocks
        f.metal((x - 5, x + 5), (-67, -62), (18, 30), "#8f9499", bevel=0.6)
        f.metal((x - 4, x + 4), (-71, -67), (15, 23), BRASS, bevel=1)
        f.wire(METAL, [(x - 2.4, -69, 23), (x - 2.4, -69, 27), (x + 2.4, -69, 27), (x + 2.4, -69, 23)], 0.6, 6, srgb(ALU), 1.0)
    f.metal((x0 - 6, x1 + 6), (-88, -40), (z1, z1 + 38), "#5f6365", bevel=2)
    for i in range(5): f.metal((x0 + i * 108, x0 + i * 108 + 1.4), (-88.6, -86), (z1 + 1, z1 + 37), "#44484a", bevel=0.2)
    f.stone((0, 500), (-76, 0), (z1 + 38, BAND), "#8a4a38", BRICK, bevel=0.4)
    f.paint((0, 500), (-80, 0), (BAND, CROWN), "#23465a", bevel=0.8)
    f.picture("old_fascia", (6, 494), -80.4, (BAND + 1, CROWN - 1), 0.0)
    f.crown(METAL, "#3c4a50")
    for x in (40, 180, 320, 460):   # bare awning ribs
        f.wire(METAL, [(x, -80, BAND - 6), (x, -140, BAND - 48)], 1.1, 8, srgb("#5a4438"), 0.6)
        if x in (40, 460): f.wire(METAL, [(x, -80, BAND - 50), (x, -140, BAND - 48)], 1.1, 8, srgb("#5a4438"), 0.6)
    f.wire(METAL, [(40, -140, BAND - 48), (460, -140, BAND - 48)], 1.2, 8, srgb("#5a4438"), 0.6)
    for name, x, z, t in (("poster_lease", 402, 196, 2), ("poster_moon", 8, 120, -3), ("poster_film", 470, 96, 2), ("poster_dance", 471, 160, -2)):
        k = 26 if x in (8, 470, 471) else 52
        y = -76.4 if k == 26 else -61.6
        q = RECT[name]
        with f.at((x + k / 2, y, z + k * 0.75), 0, t): f.quad(SIGN, [(-k / 2, 0, -k * 0.75), (k / 2, 0, -k * 0.75), (k / 2, 0, k * 0.75), (-k / 2, 0, k * 0.75)], ((q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3])))
    f.metal((8, 27), (-88, -76), (258, 292), "#5f6365", bevel=1)   # meter box and conduit
    f.wire(METAL, [(17, -80, 292), (17, -80, 448)], 1.3, 8, srgb("#5f6365"), 1.0)
    f.tube(METAL, (483, -76, 60), (483, -92, 60), 5.5, sides=18, tint=srgb("#a3231c"))   # fire inlet
    f.tube(METAL, (483, -90, 60), (483, -95, 60), 7, sides=18, tint=srgb(BRASS), glow=1)
    f.gooseneck(250, tint="#4a4c4e", lit=0.0)


def lobby(f):
    """The office tower: travertine portal, glass fins, a revolving door between two leaves, a steel and glass canopy."""
    trav, bronze = stoned(f, "#d2c5ad"), raw(f, "#6e5a45")
    x0, x1 = f.door
    f.base("#4b4744", GRANITE, 10, 84, skip=False)
    f.stone((60, 940), (-90, 0), (-20, 11), "#8a8377", LIME, bevel=1)
    for p in ((0, 60), (940, 1000)):
        for i in range(5): trav((p[0] + 0.4, p[1] - 0.4), (-88, 0), (10 + i * 90, 10 + (i + 1) * 90 - 1.2), bevel=1.2)
        e = p[1] if p[0] == 0 else p[0]
        f.colour((e - 1, e + 1), (-84, -78), (12, HEAD), "#ffdfae", 0.6, bevel=0.3)
    for i in range(8): trav((i * 125 + 0.4, i * 125 + 124.6), (-88, 0), (HEAD + 2, CROWN + 4), bevel=1.2)
    f.colour((60, 940), (-84, -78), (HEAD, HEAD + 2), "#ffdfae", 0.6, bevel=0.3)
    f.crown(STONE, "#d2c5ad", LIME, z=CROWN + 4, out=88, style="plain")
    for x, z in (((2, 998), (HEAD + 4, CROWN + 2)), ((2, 58), (12, HEAD + 4)), ((942, 998), (12, HEAD + 4))): f.paint(x, (-8, -4), z, BLACK, bevel=0.1)   # behind the open joints
    # glass with deep fins
    for a, b in ((60, x0 - 86), (x0 - 86, x0), (x1, x1 + 86), (x1 + 86, 940)):
        door = b - a < 100
        f.pane((a, GLASS_Y), (b, GLASS_Y), (258 if door else 12, HEAD))
        if door:   # a leaf either side of the drum
            f.leaf((a + 1.5, b - 1.5), 250, GLASS_Y, "l" if a < 500 else "r", bronze, 6, 12, "long", BRASS)
            bronze((a, b), (GLASS_Y - 9, GLASS_Y + 1), (250, 258), bevel=0.7)
            for r, z in (((a, a + 4), (12, 258)), ((b - 4, b), (12, 258)), ((a, b), (246, 254))): bronze(r, (GLASS_Y + 1.1, GLASS_Y + 2), z, bevel=0.1)
    for x in (60, 137, 214, x0 - 86, x0, x1, x1 + 86, 786, 863, 940): bronze((x - 1.5, x + 1.5), (-84, GLASS_Y + 1), (12, HEAD), bevel=0.4)
    f.pane((x0, GLASS_Y), (x1, GLASS_Y), (296, HEAD))
    bronze((60, 940), (-72, GLASS_Y + 1), (292, 300), bevel=0.6)
    bronze((60, 940), (-72, GLASS_Y + 1), (376, 379), bevel=0.4)
    # the drum: only its street half stands free, the wall takes the rest
    c, R = (500.0, -46.0), 100.0
    f.pane((x0, -4), (x1, -4), (12, 292))
    for r in ((x0 - 3, x0), (x1, x1 + 3)): bronze(r, (GLASS_Y + 1, -2), (12, 296), bevel=0.3)   # or one sees past the drum to the wall behind
    bronze((x0, x1), (GLASS_Y + 1, -2), (292, 296), bevel=0.3)
    for s in (-1, 1):
        A = [math.radians(-90 + s * (38 + 52 * i / 8)) for i in range(9)]
        P = [(c[0] + R * math.cos(a), c[1] + R * math.sin(a)) for a in A]
        if s < 0: P = P[::-1]
        for a, b in zip(P, P[1:]): f.pane(a, b, (14, 246))
        for q in (P[0], P[-1]): f.tube(METAL, (q[0], q[1], 11), (q[0], q[1], 250), 3, sides=12, tint=srgb("#6e5a45"), glow=1)
    f.lathe(METAL, (c[0], c[1], 246), [(0, 0), (R + 2, 0), (R + 3, 2), (R + 3, 20), (R + 1, 23), (0, 23)], 72, tint=srgb("#6e5a45"), glow=1, arc=180, start=180)
    f.lathe(SIGN, (c[0], c[1], 245.4), [(0, 0.3), (60, 0), (60, 0.5)], 48, tint=WARM, glow=0.8, arc=180, start=180)
    f.lathe(STONE, (c[0], c[1], 11), [(R + 2, 0), (R + 1, 1), (0, 1)], 60, tint=srgb("#4b4744"), glow=GRANITE, arc=180, start=180)
    for k in range(3):   # wings
        a = math.radians(-62 - k * 62 + 8)
        d = Vector((math.cos(a), math.sin(a), 0))
        p, q = Vector((c[0], c[1], 0)) + d * 5, Vector((c[0], c[1], 0)) + d * (R - 5)
        f.pane((p.x, p.y), (q.x, q.y), (24, 236))
        f.pane((q.x, q.y), (p.x, p.y), (24, 236))
        for m, w in ((p, 2.4), (q, 2.4)): f.tube(METAL, m + Vector((0, 0, 14)), m + Vector((0, 0, 244)), w, sides=10, tint=srgb("#6e5a45"), glow=1)
        for zz in (20, 240, 104): f.tube(METAL, p + Vector((0, 0, zz)), q + Vector((0, 0, zz)), 2.4 if zz != 104 else 1.6, sides=10, tint=srgb("#6e5a45" if zz != 104 else BRASS), glow=1)
    f.tube(METAL, (*c, 12), (*c, 246), 5, sides=20, tint=srgb("#6e5a45"), glow=1)
    # canopy
    cz = 306
    for x in (250, 375, 500, 625, 750):
        f.mould(METAL, [(60, cz), (148, cz + 5), (148, cz + 9), (60, cz + 16)], (x - 1.6, x + 1.6), tint=srgb("#6e5a45"), glow=1)
        f.wire(METAL, [(x, -136, cz + 10), (x, -84, 440)], 1.0, 8, srgb(ALU), 1.0)
        f.tube(METAL, (x, -90, 440), (x, -82, 440), 4, sides=14, tint=srgb("#6e5a45"), glow=1)
        f.tube(SIGN, (x, -106, cz + 1.4), (x, -106, cz + 2.6), 4.4, sides=16, tint=WARM, glow=1.0)
    f.box(GLASS, (500, -104, cz + 14), (520, 88, 2), 0.4, (0.20, 0.26, 0.28), roll=-3)
    f.metal((238, 762), (-150, -146), (cz + 3, cz + 14), "#6e5a45", bevel=0.8)
    for x in (30, 970): f.sconce(x, 240, -88, "#6e5a45", 90, 5)
    for i, x in enumerate((150, 850)):
        f.stone((x - 62, x + 62), (-142, -98), (0, 46), "#4b4744", GRANITE, bevel=1.5)
        for k in range(5): f.leafy((x - 46 + k * 23, -120, 62), 19, 500 + i * 10 + k, ("#2f5a2c", "#3f7036", "#5d8f45"), 110, 10)
    f.camera(330, HEAD - 16, -72)


def pilaster(f):
    """Covers the joint between two fronts: 34 wide, centred on x = 0."""
    lime = stoned(f, "#b9b0a0")
    f.stone((-19, 19), (-92, 0), (-20, 40), "#5d5a57", GRANITE, bevel=1.2)
    lime((-17, 17), (-88, 0), (40, 548), bevel=1.2)
    for s in (-9, 0, 9): lime((s - 2.6, s + 2.6), (-89.6, -87), (64, 470), bevel=1.2)
    for e, a, b in ((1.4, 40, 48), (2.6, 484, 492), (4.2, 492, 506), (1.6, 536, 548), (4.0, 548, 556), (6.0, 556, 566)): lime((-17 - e, 17 + e), (-88 - e, 0), (a, b), bevel=1.2)
    lime((-9, 9), (-92, -86), (512, 530), bevel=3)


def cornice(f):
    """A run of cornice to lie on top of the fronts (its foot is z = 0, put it at 560), 500 long; it joins end to end."""
    prof = [(80, 0), (86, 0), (86, 7), (89, 9), (91, 14), (91, 18), (94, 20), (94, 38), (100, 40), (106, 45), (112, 47), (126, 47), (126, 58), (129, 59), (133, 64), (134, 70), (134, 74), (0, 78)]
    f.mould(STONE, prof, (0, 500), tint=srgb("#c9c0ae"), caps=True)
    for i in range(20):   # dentils and brackets
        x = 12.5 + i * 25
        f.stone((x - 7, x + 7), (-105, -92), (24, 36), "#c9c0ae", LIME, bevel=1)
    for i in range(4):
        x = 62.5 + i * 125
        f.mould(STONE, [(90, 2), (97, 3), (101, 10), (108, 22), (118, 34), (121, 42), (121, 47), (90, 47)], (x - 8, x + 8), tint=srgb("#c9c0ae"))


FRONTS = dict(Deli=deli, Coffee=coffee, Pharmacy=pharmacy, Pizza=pizza, Phones=phones, Sneakers=sneakers, Books=books, Bank=bank, Noodles=noodles, Flowers=flowers,
              Laundry=laundry, Showroom=showroom, Hotel=hotel, Tea=tea, Barber=barber, Shutter=shutter, Lobby=lobby, Pilaster=pilaster, Cornice=cornice)
ASSET = lambda n: "SM_Lobby" if n == "Lobby" else "SM_Shop_" + n


# ---------------------------------------------------------------------------------------------------- output
def preview_materials():
    """Stand-ins for the game's materials, good enough to judge shapes, colour and lettering."""
    load = lambda n: bpy.data.images.load(os.path.join(ART, n), check_existing=True)
    dusk = "night" in args
    for name, kw in ((SIGN, dict(image=load("T_ShopSigns.png"), rough=0.5, emit=5.0 if dusk else 0.9)), (GLASS, dict(rough=0.05)), (WOOD, dict(image=load("T_ShopWood_D.png"), rough=0.45))): image_material(name, **kw)
    t = bpy.data.materials[WOOD].node_tree   # the game's version is brighter too
    p, lift = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), t.nodes.new("ShaderNodeVectorMath")
    lift.operation = "SCALE"
    lift.inputs["Scale"].default_value = 1.8
    t.links.new(p.inputs["Base Color"].links[0].from_socket, lift.inputs[0])
    t.links.new(lift.outputs[0], p.inputs["Base Color"])
    m = image_material(METAL, rough=0.32)
    t = m.node_tree
    p, tint = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), next(n for n in t.nodes if n.type == "VERTEX_COLOR")
    t.links.new(tint.outputs["Alpha"], p.inputs["Metallic"])
    m = image_material(STONE, image=load("T_ShopStone_D.png"), rough=0.5)   # quarter chosen by the tint's alpha
    t = m.node_tree
    tex, tint, uv, code = next(n for n in t.nodes if n.type == "TEX_IMAGE"), next(n for n in t.nodes if n.type == "VERTEX_COLOR"), t.nodes.new("ShaderNodeUVMap"), None
    uv.uv_map = "UVMap"
    sep, com = t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeCombineXYZ")
    t.links.new(uv.outputs[0], sep.inputs[0])

    def calc(op, a, b=None):
        n = t.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: t.links.new(v, n.inputs[i])
        return n.outputs[0]
    kind = calc("ROUND", calc("MULTIPLY", tint.outputs["Alpha"], 3))
    col, row = calc("MODULO", kind, 2), calc("FLOOR", calc("DIVIDE", kind, 2))
    fu, fv = calc("FRACT", calc("DIVIDE", sep.outputs[0], 2)), calc("FRACT", calc("DIVIDE", sep.outputs[1], 2))
    t.links.new(calc("ADD", calc("MULTIPLY", calc("ADD", calc("MULTIPLY", fu, 0.875), 0.0625), 0.5), calc("MULTIPLY", col, 0.5)), com.inputs[0])
    t.links.new(calc("ADD", calc("MULTIPLY", calc("ADD", calc("MULTIPLY", fv, 0.875), 0.0625), 0.5), calc("MULTIPLY", calc("SUBTRACT", 1, row), 0.5)), com.inputs[1])
    t.links.new(com.outputs[0], tex.inputs[0])


def room_material(name):
    """The painted room as a flat picture with the shine of glass over it."""
    path = os.path.join(WORK, "look_%s.png" % name)
    m = bpy.data.materials.new(ROOM + "_" + name)
    m.use_nodes = True
    t = m.node_tree
    p = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value = (0.01, 0.01, 0.01, 1), 0.02
    if os.path.exists(path):
        tex, uv, mul = t.nodes.new("ShaderNodeTexImage"), t.nodes.new("ShaderNodeUVMap"), t.nodes.new("ShaderNodeVectorMath")
        tex.image = bpy.data.images.load(path)
        uv.uv_map, mul.operation = "UVMap", "MULTIPLY"
        mul.inputs[1].default_value = (100 / SHOPS[name]["w"], 100 / HEAD, 1)
        t.links.new(uv.outputs[0], mul.inputs[0])
        t.links.new(mul.outputs[0], tex.inputs[0])
        t.links.new(tex.outputs[0], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = 1.3 if "night" in args else 0.8
    return m


def stage(night):
    """Pavement, a wall above, sun or dusk sky, camera."""
    scene = bpy.context.scene
    use_gpu()
    world = scene.world = bpy.data.worlds.new("W")
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.05, 0.08, 0.16, 1) if night else (0.75, 0.9, 1.15, 1)
    if not night:
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sun.data.energy, sun.data.color, sun.data.angle = 5.5, (1, 0.93, 0.82), 0.01
        sun.rotation_euler = (math.radians(52), 0, math.radians(-38))
        scene.collection.objects.link(sun)
    ground = bpy.data.meshes.new("G")
    ground.from_pydata([(-9000, -4000, 0), (9000, -4000, 0), (9000, 0, 0), (-9000, 0, 0), (-9000, 0, 0), (9000, 0, 0), (9000, 0, 3000), (-9000, 0, 3000)], [], [(0, 1, 2, 3), (4, 5, 6, 7)])
    m = bpy.data.materials.new("G")
    m.use_nodes = True
    s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    s.inputs["Base Color"].default_value, s.inputs["Roughness"].default_value = (0.20, 0.20, 0.205, 1), 0.35 if night else 0.8
    ground.materials.append(m)
    scene.collection.objects.link(bpy.data.objects.new("G", ground))
    scene.cycles.samples, scene.cycles.use_denoising = 48, True
    scene.view_settings.view_transform = "AgX"


def shoot(path, at, to, size=(1600, 900), lens=32):
    scene = bpy.context.scene
    cam = bpy.data.objects.get("Cam") or bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    if cam.name not in scene.collection.objects: scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.lens, cam.data.clip_end = lens, 30000
    cam.location = at
    cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def collision(name, w):
    """A plain box; signs, awnings and lamps stay out of it. The name tells Unreal what it is."""
    x, y, z = {"Pilaster": ((-17, 17), (0, 88), (0, 566)), "Cornice": ((0, 500), (0, 120), (0, 78))}.get(name, ((0, w), (0, 80), (-20, TOP)))
    mesh = bpy.data.meshes.new("hull")
    mesh.from_pydata([(a, b, c) for a in x for b in y for c in z], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    ob = bpy.data.objects.new("UCX_%s_00" % ASSET(name), mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


names = [a for a in args if a in FRONTS] or list(FRONTS)
night = "night" in args


def build(one):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    Soup._fonts.clear()
    unit = bpy.context.scene.unit_settings
    unit.system, unit.scale_length = "METRIC", 0.01
    built, x = [], 0
    for name in one:
        f = Front(name, {"Shutter": 500, "Pilaster": 34, "Cornice": 500}.get(name))
        FRONTS[name](f)
        lo, hi = np.concatenate(f.v).min(0), np.concatenate(f.v).max(0)
        if lo[1] < -150.6 or hi[1] > 0.6: print("HV WARNING %s reaches y %.1f .. %.1f" % (name, lo[1], hi[1]))
        if "row" not in args and "look" not in args:
            ob = f.build(ASSET(name), flip_width=f.w if name != "Pilaster" else 0)
            for s in f.slots: ob.data.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
            hull = collision(name, f.w)
            bpy.ops.object.select_all(action="DESELECT")
            for o in (ob, hull): o.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.export_scene.fbx(filepath=os.path.join(ART, ASSET(name) + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                                     bake_anim=False, mesh_smooth_type="OFF", colors_type="SRGB", use_tspace=False)
            print("HV %s: %d triangles, %d slots, x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (ASSET(name), sum(len(q) - 2 for q in f.f), len(f.slots), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
            for o in (ob, hull): bpy.data.objects.remove(o)
            for m in list(bpy.data.materials): bpy.data.materials.remove(m)
        if "noview" not in args:
            preview_materials()
            ob = f.build("View_" + name)
            for s in f.slots: ob.data.materials.append(bpy.data.materials[s] if s != ROOM else room_material(name))
            ob.location.x = x
            x += f.w
            built.append(ob)
    if "noview" in args: return
    stage(night)
    tag = "_night" if night else ""
    if "row" in args: shoot(os.path.join(WORK, "row%s.png" % tag), (x / 2, -x * 0.52, 190), (x / 2, 0, 290), (2400, 900), 24 if x > 3000 else 28)
    else:
        w = f.w
        d = max(w * 1.28, 760)
        shoot(os.path.join(WORK, "front_%s%s.png" % (one[0], tag)), (w * 0.5 - d * 0.36, -d, 185), (w * 0.5, 0, 282), (1600, 1000), 30)


failed = []
for one in ([names] if "row" in args else [[n] for n in names]):
    try:
        build(one)
    except Exception:
        failed += one
        print("HV FAILED %s\n%s" % (one, traceback.format_exc()), flush=True)
if failed: raise SystemExit("HV fronts that failed: " + " ".join(failed))
