"""Draws everything printed on or in the shops (fictional brands only) into SourceArt/City/Shops.

  python Scripts/make_shop_signs.py

T_ShopSigns.png   4096 x 4096, used in the game: blade signs, lightboxes, posters, menus, plaques, awning cloth, the graffiti on the
                  closed shutter. Alpha says how much of a pixel is lit from inside (255 lightbox, 0 paint or paper).
ShopGoods.png     4096 x 4096, used only by blender_build_shop_rooms.py: book spines, covers, packets, labels, menu boards, screens.
T_ShopStone_*, T_ShopWood_*   colour with roughness in alpha, and normals, for the fronts themselves.
atlas.json        name -> [u0, v0, u1, v1] with v upwards, for both pictures.
"""
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SourceArt", "City", "Shops")
os.makedirs(OUT, exist_ok=True)
FONTS = "C:/Windows/Fonts/"
rng = random.Random(7)


def font(name, size):
    name, _, axis = name.partition(":")
    f = ImageFont.truetype(FONTS + name, max(4, int(size)))
    if axis:
        try: f.set_variation_by_axes([float(a) for a in axis.split(",")])
        except OSError: pass
    return f


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


class Pic:
    """A picture with its glow mask, drawn at double size and reduced at the end."""

    def __init__(self, w, h, back="#000000", glow=0):
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w * 2, h * 2), rgb(back))
        self.lit = Image.new("L", (w * 2, h * 2), glow)
        self.d, self.g = ImageDraw.Draw(self.im), ImageDraw.Draw(self.lit)

    def rect(self, x0, y0, x1, y1, fill, glow=None, r=0, line=None, width=0):
        box = [2 * v for v in (x0, y0, x1, y1)]
        self.d.rounded_rectangle(box, r * 2, rgb(fill) if fill else None, rgb(line) if line else None, width * 2)
        if glow is not None: self.g.rounded_rectangle(box, r * 2, glow)

    def disc(self, x, y, r, fill=None, glow=None, line=None, width=0):
        box = [2 * v for v in (x - r, y - r, x + r, y + r)]
        self.d.ellipse(box, rgb(fill) if fill else None, rgb(line) if line else None, width * 2)
        if glow is not None: self.g.ellipse(box, glow if fill else None, glow if line else None, width * 2)

    def line(self, pts, fill, width, glow=None):
        p = [(2 * x, 2 * y) for x, y in pts]
        self.d.line(p, rgb(fill), int(width * 2), "curve")
        if glow is not None: self.g.line(p, glow, int(width * 2), "curve")

    def poly(self, pts, fill, glow=None):
        p = [(2 * x, 2 * y) for x, y in pts]
        self.d.polygon(p, rgb(fill))
        if glow is not None: self.g.polygon(p, glow)

    def text(self, x, y, s, f, size, fill, glow=None, anchor="mm", fit=None, track=0.0):
        """fit: widest allowed; track: extra space between letters as a share of the size."""
        ft = font(f, size * 2)
        def wide(ft, sz): return sum(ft.getlength(c) for c in s) + track * sz * 2 * (len(s) - 1) if track else ft.getlength(s)
        if fit and wide(ft, size) > fit * 2:
            size *= fit * 2 / wide(ft, size)
            ft = font(f, size * 2)
        targets = [(self.d, rgb(fill))] + ([(self.g, glow)] if glow is not None else [])
        for d, c in targets:
            if track:
                total = wide(ft, size)
                at = 2 * x - (total / 2 if anchor[0] == "m" else total if anchor[0] == "r" else 0)
                for ch in s:
                    d.text((at, 2 * y), ch, c, ft, "l" + anchor[1])
                    at += ft.getlength(ch) + track * size * 2
            else:
                d.text((2 * x, 2 * y), s, c, ft, anchor)
        return wide(ft, size) / 2

    def paste(self, im, x, y, mask=None):
        im = im.resize((im.width * 2, im.height * 2)) if im.width <= self.w and im.height <= self.h else im
        self.im.paste(im, (int(2 * x), int(2 * y)), mask)

    def shade(self, top=1.0, bottom=1.0, vignette=0.0, noise=0.0):
        a = np.asarray(self.im).astype(np.float32)
        h, w = a.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        k = top + (bottom - top) * yy / h
        if vignette:
            k = k * (1 - vignette * np.clip(((xx / w * 2 - 1) ** 4 + (yy / h * 2 - 1) ** 4), 0, 1))
        a *= k[..., None]
        if noise: a += np.random.default_rng(3).normal(0, noise, (h, w, 1))
        self.im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        self.d = ImageDraw.Draw(self.im)

    def grime(self, amount, seed=1):
        """Dirt that runs down and gathers at the bottom."""
        r = np.random.default_rng(seed)
        h, w = self.im.height, self.im.width
        n = np.asarray(Image.fromarray((r.random((h // 90 + 2, w // 14 + 2)) * 255).astype(np.uint8)).resize((w, h), 3)).astype(np.float32) / 255
        m = np.asarray(Image.fromarray((r.random((h // 40 + 2, w // 40 + 2)) * 255).astype(np.uint8)).resize((w, h), 3)).astype(np.float32) / 255
        fine = r.random((h, w)).astype(np.float32)
        d = np.clip((n * 0.6 + m * 0.6 - 0.45), 0, 1) * (0.5 + 0.5 * fine) * amount
        a = np.asarray(self.im).astype(np.float32) * (1 - d[..., None]) + np.array([38, 34, 28], np.float32) * d[..., None]
        self.im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        self.d = ImageDraw.Draw(self.im)

    def done(self):
        im = self.im.resize((self.w, self.h), Image.LANCZOS)
        im.putalpha(self.lit.resize((self.w, self.h), Image.LANCZOS))
        return im


SIGNS, GOODS = {}, {}


def sign(name, w, h, back="#000000", glow=0):
    p = SIGNS[name] = Pic(w, h, back, glow)
    return p


def good(name, w, h, back="#000000"):
    p = GOODS[name] = Pic(w, h, back)
    return p


# ------------------------------------------------------------------------------------------------ blade signs, 512 square or tall
def star(p, x, y, r, n, fill, glow, inner=0.45, turn=0.0):
    p.poly([(x + (r if i % 2 == 0 else r * inner) * math.sin(math.pi * i / n + turn), y - (r if i % 2 == 0 else r * inner) * math.cos(math.pi * i / n + turn)) for i in range(2 * n)], fill, glow)


def comet(p, x, y, s, fill, glow):
    """Mark of Slow Comet: a cup seen from above with three trailing arcs."""
    for i, k in enumerate((1.0, 0.72, 0.44)):
        pts = [(x - s * 1.55 * t + s * 0.1, y + s * (0.62 * k * math.cos(t * 1.4) - 0.1 * t) * (1 if i % 2 == 0 else -1) * 0.75) for t in [j / 24 for j in range(25)]]
        p.line(pts, fill, s * 0.07, glow)
    p.disc(x + s * 0.42, y, s * 0.62, fill, glow)
    p.disc(x + s * 0.42, y, s * 0.43, "#1c130e", 0)
    p.disc(x + s * 0.52, y - s * 0.08, s * 0.17, fill, glow)


p = sign("blade_coffee", 512, 512, "#1c130e")
p.disc(256, 256, 246, "#1c130e", 0, "#f3e6cf", 7)
comet(p, 250, 208, 118, "#f6ead2", 255)
p.text(256, 358, "SLOW COMET", "GOTHICB.TTF", 50, "#f6ead2", 255, track=0.10, fit=360)
p.text(256, 412, "COFFEE", "GOTHIC.TTF", 32, "#f0b45c", 255, track=0.35)

p = sign("blade_pharmacy", 512, 512, "#eef7f1", 255)
p.rect(196, 46, 316, 466, "#12a15a", 255, 14)
p.rect(46, 196, 466, 316, "#12a15a", 255, 14)
p.rect(214, 64, 298, 448, "#26d57c", 255, 8)
p.rect(64, 214, 448, 298, "#26d57c", 255, 8)
p.text(256, 254, "Rx", "GILB____.TTF", 96, "#ffffff", 255)

p = sign("blade_pizza", 512, 512, "#c4231c", 255)
p.disc(256, 256, 236, "#c4231c", 255, "#ffe9bd", 10)
p.poly([(150, 170), (362, 170), (256, 420)], "#ffcf5a", 255)
p.poly([(140, 140), (372, 140), (362, 180), (150, 180)], "#b8692a", 255)
for x, y, r in ((214, 214, 22), (290, 226, 25), (250, 286, 21), (262, 346, 14)): p.disc(x, y, r, "#a81d17", 255)
p.text(256, 98, "VICO NOVE", "COOPBL.TTF", 50, "#ffe9bd", 255, fit=290)

p = sign("blade_plink", 512, 512, "#ffffff", 255)
p.rect(0, 0, 512, 512, "#ff5b2e", 255)
p.rect(136, 96, 376, 292, "#ffffff", 255, 70)
p.poly([(196, 270), (300, 270), (196, 356)], "#ffffff", 255)
for i, r in enumerate((17, 23, 31)): p.disc(196 + i * 58, 196, r, "#ff5b2e", 255)
p.text(256, 430, "plink", "BAUHS93.TTF", 92, "#ffffff", 255)

p = sign("blade_kerb", 512, 512, "#0c0c0d")
p.text(256, 250, "K", "seguibl.ttf", 420, "#f4f4f0", 255)
p.rect(60, 424, 452, 446, "#e8ff3a", 255)

p = sign("blade_books", 512, 512, "#143a34")
p.disc(256, 256, 238, "#143a34", 0, "#e9c97c", 6)
p.disc(256, 214, 110, "#ffdf9c", 255)
for i in range(-3, 4): p.line([(256 + i * 34 * math.cos(t), 214 - 108 * math.sin(t)) for t in [math.pi * (j / 20 - 0.5) for j in range(21)]], "#d79a3e", 2.5, 200)
p.rect(216, 96, 296, 112, "#e9c97c", 0, 4)
p.rect(216, 318, 296, 334, "#e9c97c", 0, 4)
p.text(256, 392, "纸灯书店", "simkai.ttf", 70, "#f5e3b8", 90)

p = sign("blade_noodle", 384, 1152, "#7d0f12")
p.rect(14, 14, 370, 1138, None, None, 10, "#f2c46b", 5)
for i, c in enumerate("老巷面馆"): p.text(192, 160 + i * 214, c, "STXINGKA.TTF", 236, "#ffe2a3", 255)
p.text(192, 1000, "LAO XIANG", "TCCB____.TTF", 62, "#ffe2a3", 255, track=0.05)
p.text(192, 1064, "NOODLE BAR", "TCCB____.TTF", 50, "#ffe2a3", 255, track=0.05)

p = sign("blade_flowers", 512, 512, "#f7f2e6")
p.disc(256, 256, 240, "#f7f2e6", 0, "#2f4a38", 6)
for i in range(9):
    t = i / 8
    x, y = 256 + 26 * math.sin(t * 5), 356 - 230 * t
    for s in (1, -1):
        l = 74 * (1 - t) + 16
        p.poly([(x, y), (x + s * l * 0.6, y - l * 0.62), (x + s * l, y - l * 0.36), (x + s * l * 0.55, y - l * 0.08)], "#44694c" if (i + (s > 0)) % 2 else "#2f4a38")
p.text(256, 412, "Fern & Foxglove", "GARAIT.TTF", 54, "#2f4a38", 0, fit=288)

p = sign("blade_laundry", 512, 512, "#0fb5c9", 255)
p.disc(256, 220, 170, "#ffffff", 255)
p.disc(256, 220, 134, "#0b6f8c", 255)
for i in range(16):
    a = i * 2.4
    p.disc(256 + 90 * math.sqrt(i / 16) * math.cos(a) * 1.15, 236 + 84 * math.sqrt(i / 16) * math.sin(a), 12 + (i * 7) % 17, mix((120, 225, 240), (255, 255, 255), (i % 4) / 3) and "#a9eef7" if i % 2 else "#ffffff", 255)
p.text(256, 446, "24H 洗衣", "msyhbd.ttc", 72, "#ffffff", 255)

p = sign("blade_orbital", 512, 512, "#05070c")
for k in range(3):
    a = math.radians(60 * k + 12)
    p.line([(256 + 200 * math.cos(t) * math.cos(a) - 66 * math.sin(t) * math.sin(a), 256 + 200 * math.cos(t) * math.sin(a) + 66 * math.sin(t) * math.cos(a)) for t in [j * math.pi / 40 for j in range(81)]], "#bff3ff", 5, 255)
p.disc(256, 256, 40, "#ffffff", 255)

p = sign("blade_hotel", 384, 1152, "#15110d")
p.rect(16, 16, 368, 1136, None, None, 6, "#c79a5b", 4)
for i, c in enumerate("HOTEL"): p.text(192, 132 + i * 136, c, "PERTIBD.TTF", 128, "#ffd79a", 255)
p.line([(90, 800), (294, 800)], "#c79a5b", 4, 120)
star(p, 192, 900, 58, 8, "#ffd79a", 255, 0.3)
p.text(192, 1040, "VESPERINE", "PERTIBD.TTF", 56, "#ffd79a", 255, fit=300)

p = sign("blade_tea", 512, 512, "#f9f4ef", 255)
p.disc(256, 256, 250, "#dfeef5", 255)
p.disc(256, 256, 226, "#f9f7f2", 255)
for k in range(6):
    a = math.radians(60 * k)
    p.line([(256, 206), (256 + 118 * math.sin(a), 206 - 118 * math.cos(a))], "#7fb6d4", 9, 255)
    for q in (0.55, 0.8):
        for s in (1, -1):
            x, y = 256 + 118 * q * math.sin(a), 206 - 118 * q * math.cos(a)
            p.line([(x, y), (x + 34 * math.sin(a + s * 0.9), y - 34 * math.cos(a + s * 0.9))], "#7fb6d4", 7, 255)
p.text(256, 390, "初雪", "STXINGKA.TTF", 130, "#2c4a63", 255)

p = sign("blade_barber", 512, 512, "#f3ead8")
p.disc(256, 256, 240, "#f3ead8", 0, "#5b1420", 9)
p.disc(256, 256, 216, None, None, "#5b1420", 3)
for s in (1, -1):
    p.line([(256 - s * 96, 140), (256 + s * 74, 318)], "#5b1420", 15)
    p.disc(256 + s * 92, 346, 32, None, None, "#5b1420", 12)
p.text(256, 104, "STRAIGHT", "ROCKB.TTF", 38, "#5b1420", fit=240, track=0.05)
p.text(256, 420, "& NARROW", "ROCKB.TTF", 38, "#5b1420", fit=240, track=0.05)

p = sign("blade_bank", 512, 512, "#0c2b3d")
for i in range(4): p.poly([(120 + i * 74, 340), (162 + i * 74, 340), (232 + i * 42, 130), (212 + i * 42, 130)], "#e8f1ee", 255)
p.text(256, 412, "ALDERWAY", "GIL_____.TTF", 58, "#e8f1ee", 255, track=0.12, fit=400)

p = sign("blade_deli", 384, 1152, "#0d5a33", 255)
for i, c in enumerate("DELI"): p.text(192, 130 + i * 168, c, "FRAHV.TTF", 190, "#fff6da", 255)
p.rect(0, 742, 384, 760, "#ffc83a", 255)
p.text(192, 846, "好邻居", "msyhbd.ttc", 100, "#ffc83a", 255)
p.text(192, 960, "OPEN", "FRAHV.TTF", 104, "#fff6da", 255)
p.text(192, 1064, "24 HRS", "FRAHV.TTF", 92, "#fff6da", 255)

# ------------------------------------------------------------------------------------------------ long lightboxes and cloth
p = sign("box_laundry", 2048, 236, "#f4fbff", 255)
p.rect(0, 0, 2048, 236, "#ffffff", 255)
p.rect(0, 178, 2048, 236, "#0fb5c9", 255)
for i in range(60): p.disc(30 + i * 34.4, 178, 10 + (i * 13) % 17, "#0fb5c9" if i % 3 else "#7fe0ea", 255)
p.text(560, 92, "BUBBLE + SPIN", "BRLNSB.TTF", 150, "#0b5f86", 255, fit=900)
p.text(1330, 92, "LAUNDROMAT", "FRAMDCN.TTF", 116, "#e8442f", 255, fit=520)
p.text(1820, 88, "自助洗衣", "msyhbd.ttc", 92, "#0b5f86", 255)
p.text(1024, 210, "OPEN 24 HOURS   •   WASH & FOLD   •   DROP OFF SERVICE   •   CHANGE MACHINE", "FRAMDCN.TTF", 34, "#ffffff", 255, track=0.04)

p = sign("box_pharmacy", 1024, 118, "#0f8f50", 255)
p.text(512, 58, "PRESCRIPTIONS  ·  HEALTH  ·  BEAUTY  ·  药房", "msyhbd.ttc", 50, "#ffffff", 255, fit=960)

p = sign("valance_deli", 2048, 120, "#0d5a33")
p.text(1024, 58, "SANDWICHES  •  COLD DRINKS  •  FRUIT & FLOWERS  •  HOT COFFEE  •  鲜果  •  熟食", "msyhbd.ttc", 56, "#fff4d6", 60, fit=1980)
p.shade(1.0, 0.85, noise=5)

p = sign("valance_books", 1024, 90, "#143a34")
p.text(512, 44, "NEW  ·  USED  ·  RARE  ·  新书旧书", "NotoSerifSC-VF.ttf:700", 44, "#f0d79a", 40, fit=960)
p.shade(1, 0.85, noise=4)

for name, a, b in (("cloth_green", "#0d5a33", "#f3ead0"), ("cloth_red", "#b3201b", "#f6ecd8"), ("cloth_sand", "#d8c6a2", "#f4ecdb"), ("cloth_black", "#17181a", "#17181a"), ("cloth_teal", "#143a34", "#143a34")):
    p = sign(name, 512, 256, a)
    for i in range(4): p.rect(i * 128 + 64, 0, i * 128 + 128, 256, b)
    weave = np.random.default_rng(5).normal(0, 1, (512, 1024, 1)).astype(np.float32) * 5
    yy, xx = np.mgrid[0:512, 0:1024]
    weave[..., 0] += 5 * np.sin(xx * 1.57) + 4 * np.sin(yy * 1.57)
    p.im = Image.fromarray(np.clip(np.asarray(p.im).astype(np.float32) + weave, 0, 255).astype(np.uint8))
    p.d = ImageDraw.Draw(p.im)
    p.grime(0.16, 11)

# ------------------------------------------------------------------------------------------------ posters, menus, plaques
# glow=235: hangs in a lit window; how much of the light gets through is said on the mesh (0 on the closed shop's shutter)
def poster(name, back, w=384, h=576, glow=235): return sign("poster_" + name, w, h, back, glow)


p = poster("moon", "#101b33")
p.disc(192, 200, 118, "#f7e9c1")
p.disc(236, 176, 100, "#101b33")
for i in range(60): p.disc(rng.uniform(10, 374), rng.uniform(10, 380), rng.uniform(0.6, 1.9), "#cfd9f2")
p.text(192, 394, "MOONLIGHT", "GLSNECB.TTF", 78, "#f7e9c1", fit=330)
p.text(192, 466, "SESSIONS", "GLSNECB.TTF", 78, "#ef6b4a", fit=330)
p.text(192, 532, "JAZZ ON THE ROOF  ·  EVERY FRIDAY", "TCCB____.TTF", 24, "#cfd9f2")

p = poster("run", "#ff4a1c")
for i in range(9): p.line([(-20, 80 + i * 46), (170 + i * 14, 40 + i * 40), (420, 120 + i * 30)], "#ffd9c9" if i % 2 else "#101010", 13)
p.text(192, 470, "RUN IT", "seguibl.ttf", 108, "#ffffff", fit=350)
p.text(192, 536, "KERB 07  /  OUT NOW", "bahnschrift.ttf", 25, "#101010")

p = poster("glow", "#f2c9c4")
p.rect(118, 90, 266, 400, "#f9ebe6", 235, 26)
p.rect(150, 40, 234, 100, "#caa06a", 235, 8)
p.text(192, 250, "halo", "GOTHIC.TTF", 58, "#8a5a4e")
p.text(192, 300, "night serum", "GOTHIC.TTF", 18, "#8a5a4e")
p.text(192, 470, "WAKE UP LIT", "GIL_____.TTF", 48, "#8a3f3a", fit=330, track=0.06)
p.shade(1.05, 0.86)

p = poster("lemon", "#f6d743")
for x, y, r in ((110, 130, 88), (270, 210, 104), (120, 330, 96)):
    p.disc(x, y, r, "#fff7cf")
    p.disc(x, y, r * 0.88, "#f3c21b")
    for k in range(9): p.line([(x, y), (x + r * 0.84 * math.cos(k * 0.698), y + r * 0.84 * math.sin(k * 0.698))], "#fff7cf", 5)
p.text(192, 480, "COLD PRESSED", "GILUBCD.TTF" if os.path.exists(FONTS + "GILUBCD.TTF") else "GILLUBCD.TTF", 84, "#17513b", fit=340)
p.text(192, 540, "MADE HERE EVERY MORNING", "TCCB____.TTF", 26, "#17513b")

p = poster("film", "#0b0b0c")
for i in range(26): p.rect(0, i * 16, 384, i * 16 + 2 + i * 0.32, "#d8342a")
p.disc(192, 210, 92, "#0b0b0c")
p.disc(192, 210, 60, "#f2efe6")
p.text(192, 466, "THE LAST SIGNAL", "TCCB____.TTF", 60, "#f2efe6", fit=340)
p.text(192, 520, "A FILM ABOUT LISTENING  ·  NOV 14", "TCCM____.TTF", 24, "#f2efe6")

p = poster("lease", "#f7f7f4")
p.rect(0, 0, 384, 196, "#c81f26")
p.text(192, 66, "RETAIL", "FRAHV.TTF", 82, "#ffffff", fit=330)
p.text(192, 142, "FOR LEASE", "FRAHV.TTF", 82, "#ffffff", fit=330)
p.text(192, 266, "1,850 SQ FT + BASEMENT", "FRADM.TTF", 27, "#1a1a1a")
p.text(192, 306, "CORNER VISIBILITY", "FRADM.TTF", 27, "#1a1a1a")
p.text(192, 356, "旺铺招租", "msyhbd.ttc", 66, "#c81f26")
p.text(192, 440, "HOLLIS & DRAKE", "georgiab.ttf", 38, "#1a1a1a")
p.text(192, 482, "PROPERTY", "georgia.ttf", 24, "#1a1a1a", track=0.3)
p.grime(0.35, 4)

p = poster("dance", "#2b1a5e")
for i in range(12): p.disc(192, 236, 190 - i * 15, "#ff5fa2" if i % 2 else "#2b1a5e")
p.text(192, 476, "ECHO NIGHT", "BRLNSDB.TTF", 76, "#ffd1e6", fit=340)
p.text(192, 536, "WAREHOUSE 9  ·  DOORS 10 PM", "bahnschrift.ttf", 23, "#ffd1e6")

p = sign("menu_coffee", 384, 576, "#1b1512")
p.text(192, 56, "Slow Comet", "GOTHICB.TTF", 40, "#f6ead2")
for i, (a, b) in enumerate((("espresso", "3.5"), ("cortado", "4.5"), ("flat white", "5"), ("cappuccino", "5"), ("filter", "4"), ("cold brew", "5.5"), ("oat, always", "+0"))):
    p.text(40, 130 + i * 50, a, "GOTHIC.TTF", 30, "#f6ead2", anchor="lm")
    p.text(344, 130 + i * 50, b, "GOTHIC.TTF", 30, "#f0b45c", anchor="rm")
p.text(192, 516, "croissants until they're gone", "GARAIT.TTF", 26, "#f6ead2")

p = sign("menu_noodle", 384, 576, "#f0e2c2")
p.rect(14, 14, 370, 562, None, None, 4, "#8c1a16", 4)
p.text(192, 66, "菜 单", "STXINGKA.TTF", 74, "#8c1a16")
for i, (a, b) in enumerate((("红烧牛肉面", "16"), ("酸菜鱼片面", "17"), ("担担面", "13"), ("葱油拌面", "12"), ("鲜虾云吞", "14"), ("凉拌黄瓜", "7"))):
    p.text(44, 154 + i * 58, a, "simkai.ttf", 40, "#33201a", anchor="lm")
    p.text(340, 154 + i * 58, b, "ROCKB.TTF", 32, "#8c1a16", anchor="rm")
p.text(192, 520, "HAND PULLED DAILY", "TCCB____.TTF", 32, "#33201a", track=0.08)

p = sign("menu_hotel", 384, 576, "#f4ede0")
p.rect(18, 18, 366, 558, None, None, 0, "#8d6b3d", 2)
p.text(192, 84, "THE EVENING ROOM", "PERTIBD.TTF", 34, "#33261a", fit=300)
for i, a in enumerate(("oysters, cider mignonette", "burrata, late tomatoes", "hand cut tagliatelle", "duck, plum, five spice", "dark chocolate tart")):
    p.text(192, 176 + i * 58, a, "GARAIT.TTF", 27, "#33261a")
p.text(192, 500, "cocktails from five", "GARAIT.TTF", 25, "#8d6b3d")

p = sign("open_neon", 512, 256, "#07080a")
p.rect(16, 16, 496, 240, None, 255, 40, "#2f8dff", 7)
p.text(256, 126, "OPEN", "BRLNSDB.TTF", 142, "#ff4a3d", 255)

p = sign("atm", 512, 192, "#0a57c2", 255)
p.text(256, 92, "ATM", "ariblk.ttf", 140, "#ffffff", 255)

p = sign("hours", 256, 256, "#f5f3ec", 235)
p.text(128, 38, "HOURS", "GILB____.TTF", 36, "#1c1c1c", track=0.1)
for i, (a, b) in enumerate((("MON-FRI", "8-8"), ("SAT", "9-9"), ("SUN", "10-6"))):
    p.text(28, 92 + i * 42, a, "GIL_____.TTF", 28, "#1c1c1c", anchor="lm")
    p.text(228, 92 + i * 42, b, "GIL_____.TTF", 28, "#1c1c1c", anchor="rm")
p.text(128, 226, "please push", "GARAIT.TTF", 24, "#5a5a5a")

p = sign("cards", 256, 256, "#f5f3ec")
for i, c in enumerate(("#1b3f8f", "#d83a2b", "#19803e", "#f0a01e", "#555a60", "#6a3fa0")):
    x, y = 18 + (i % 2) * 114, 16 + (i // 2) * 78
    p.rect(x, y, x + 104, y + 66, c, None, 8)
    p.rect(x + 10, y + 12, x + 40, y + 32, "#e8d9a8", None, 3)
    p.rect(x + 10, y + 46, x + 84, y + 52, "#ffffff")

p = sign("grade_a", 192, 256, "#ffffff", 235)
p.rect(6, 6, 186, 250, None, None, 0, "#1d4fa3", 5)
p.text(96, 118, "A", "arialbd.ttf", 170, "#1d4fa3")
p.text(96, 222, "SANITARY GRADE", "arialbd.ttf", 18, "#1d4fa3")

p = sign("sale", 512, 192, "#e9262b", 0)
p.text(256, 92, "END OF SEASON", "FRAHV.TTF", 66, "#ffffff", fit=460)

p = sign("papers", 512, 384, "#d9d4c7")
for i in range(4):
    x = 10 + i * 126
    p.rect(x, 10, x + 116, 374, "#efeade")
    p.text(x + 58, 40, ("THE LEDGER", "CITY HERALD", "晨报", "MORNING WIRE")[i], "msyhbd.ttc" if i == 2 else "georgiab.ttf", 30, "#141414", fit=104)
    p.rect(x + 8, 62, x + 108, 150, ("#8a93a0", "#a07d62", "#b04a3a", "#5f7a6a")[i])
    for k in range(26): p.rect(x + 8 + (k % 2) * 52, 162 + k // 2 * 16, x + 54 + (k % 2) * 52, 166 + k // 2 * 16, "#8d887c")

p = sign("crate", 256, 128, "#c79a63")
for i in range(4): p.rect(0, i * 32, 256, i * 32 + 2, "#7d5a34")
p.text(128, 62, "VALLEY FARMS", "ROCKB.TTF", 34, "#3a6b35", fit=230)
p.grime(0.4, 9)

# Plain colours for lamps, letters and cloth: the middle of each square is used, tinted by the mesh. swatch = matt white, lamp = lit white.
sign("swatch", 64, 64, "#ffffff", 0)
sign("lamp", 64, 64, "#ffffff", 255)

# Peel and skin for the fruit stand, and a leaf texture for the flowers.
for name, a, b, seed in (("fruit", "#f2f2f2", "#b9b9b9", 3), ("leaf", "#d9e6cc", "#8fa884", 8)):
    p = sign(name, 128, 128, a)
    n = np.random.default_rng(seed).random((16, 16)) * 255
    n = np.asarray(Image.fromarray(n.astype(np.uint8)).resize((256, 256), 3)).astype(np.float32)[..., None] / 255
    p.im = Image.fromarray((np.array(rgb(a)) * n + np.array(rgb(b)) * (1 - n)).astype(np.uint8))
    p.d = ImageDraw.Draw(p.im)


# ------------------------------------------------------------------------------------------------ graffiti on the shutter
def throwup(im, word, box, fills, outline, halo, fontname, seed, lean=0.0):
    """Fat overlapping letters: every glyph is swollen, bent and stacked over the one before, then outlined, lit and dripping."""
    r = random.Random(seed)
    W, H = im.size
    x0, y0, x1, y1 = box
    size = int((y1 - y0) * 1.05)
    ft = font(fontname, size)
    widths = [ft.getlength(c) for c in word]
    step = (x1 - x0) / (sum(widths) * 0.84 + widths[-1] * 0.16)
    at, letters = x0, []
    for i, c in enumerate(word):
        pad = size // 2
        g = Image.new("L", (int(widths[i]) + 2 * pad, size + 2 * pad), 0)
        ImageDraw.Draw(g).text((pad, pad + size // 2), c, 255, ft, "lm")
        g = g.resize((int(g.width * step), g.height), Image.LANCZOS).rotate(r.uniform(-9, 9) + lean, Image.BICUBIC)
        # Swell the bottom, pinch the top.
        k = r.uniform(0.86, 1.08)
        gw, gh = g.size
        g = g.transform((gw, gh), Image.QUAD, (-gw * 0.06, 0, gw * 0.05, gh, gw * 0.95, gh, gw * 1.06, 0), Image.BICUBIC)
        g = g.filter(ImageFilter.GaussianBlur(size * 0.03)).point(lambda v: 255 if v > 92 else 0)
        full = Image.new("L", (W, H), 0)
        full.paste(g, (int(at - pad * step), int(y0 - pad + r.uniform(-0.05, 0.05) * size)))
        letters.append(full.filter(ImageFilter.GaussianBlur(2)))
        at += widths[i] * step * 0.84
    whole = Image.new("L", (W, H), 0)
    for l in letters: whole = ImageChops.lighter(whole, l)

    def grow(m, r): return m.filter(ImageFilter.GaussianBlur(r)).point(lambda v: min(255, max(0, (v - 26) * 9)))
    im.paste(Image.new("RGB", (W, H), rgb(halo)), (0, 0), grow(whole, size * 0.085))
    shadow = ImageChops.offset(grow(whole, size * 0.028), int(size * 0.05), int(size * 0.055))
    im.paste(Image.new("RGB", (W, H), rgb(outline)), (0, 0), shadow)
    yy = np.linspace(0, 1, H)[:, None]
    for i, l in enumerate(letters):
        im.paste(Image.new("RGB", (W, H), rgb(outline)), (0, 0), grow(l, size * 0.022))
        t = np.clip((yy * H - y0) / (y1 - y0), 0, 1)
        a, b = np.array(rgb(fills[i % len(fills)][0])), np.array(rgb(fills[i % len(fills)][1]))
        cloud = np.asarray(Image.fromarray((np.random.default_rng(seed + i).random((9, 14)) * 255).astype(np.uint8)).resize((W, H), 3)).astype(float) / 255
        tt = np.clip(t + (cloud - 0.5) * 0.5, 0, 1)
        grad = Image.fromarray((a[None, None] * (1 - tt[..., None]) + b[None, None] * tt[..., None]).astype(np.uint8))
        im.paste(grad, (0, 0), l)
        inner = l.filter(ImageFilter.GaussianBlur(size * 0.02)).point(lambda v: 255 if v > 225 else 0)
        edge = ImageChops.subtract(inner, ImageChops.offset(inner, int(size * 0.02), int(size * 0.022)))
        im.paste(Image.new("RGB", (W, H), (255, 255, 255)), (0, 0), edge.filter(ImageFilter.GaussianBlur(1.6)).point(lambda v: int(v * 0.85)))
    d = ImageDraw.Draw(im)
    m = np.asarray(whole)
    for _ in range(14):   # drips
        x = r.randint(int(x0), int(x1) - 1)
        col = np.nonzero(m[:, min(x, W - 1)])[0]
        if len(col):
            y, l = col.max(), r.uniform(0.05, 0.32) * size
            d.line([(x, y), (x, y + l)], rgb(outline), r.randint(3, 7))
            d.ellipse([x - 5, y + l - 5, x + 5, y + l + 5], rgb(outline))


def tag(im, word, at, size, color, seed, fontname="MISTRAL.TTF", turn=8):
    """A quick signature with a marker: bent, underlined, a little transparent."""
    r = random.Random(seed)
    ft = font(fontname, size)
    w = int(ft.getlength(word)) + size
    g = Image.new("L", (w, size * 2), 0)
    d = ImageDraw.Draw(g)
    d.text((size // 2, size), word, 255, ft, "lm", stroke_width=max(1, size // 34), stroke_fill=255)
    pts = [(size * 0.4 + (w - size) * t, size * 1.52 + size * 0.12 * math.sin(t * 7 + seed)) for t in [i / 16 for i in range(17)]]
    d.line(pts, 255, max(2, size // 17), "curve")
    a = np.asarray(g)
    out = np.zeros_like(a)
    for x in range(w): out[:, x] = np.roll(a[:, x], int(size * 0.10 * math.sin(x / size * 1.9 + seed)))
    g = Image.fromarray(out).rotate(turn + r.uniform(-3, 3), Image.BICUBIC, expand=True)
    im.paste(Image.new("RGB", g.size, rgb(color)), (int(at[0]), int(at[1])), g.point(lambda v: int(v * 0.92)))


p = sign("graffiti", 1536, 1152, "#8d9196")
im = p.im
W, H = im.size
arr = np.asarray(im).astype(np.float32)
stain = np.asarray(Image.fromarray((np.random.default_rng(2).random((7, 60)) * 255).astype(np.uint8)).resize((W, H), 3)).astype(np.float32) / 255
arr *= (0.72 + 0.4 * stain)[..., None]
yy = np.linspace(0, 1, H)[:, None, None]
arr = arr * (1 - 0.28 * yy ** 3) + np.array([70, 48, 30]) * 0.28 * yy ** 3
im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(im)
for x, y, w, h, c in ((120, 1500, 900, 520, "#a5a7a6"), (1900, 260, 900, 700, "#7e8a90"), (2250, 1500, 700, 560, "#9a9a92")):   # painted over before
    d.rectangle([x, y, x + w, y + h], mix(rgb(c), (128, 132, 136), 0.35))
tag(im, "neon rat", (1960, 330), 250, "#1b1b1e", 3, turn=12)
tag(im, "OKTO", (180, 1700), 230, "#b3122b", 9, "SEGOEPRB.TTF", 6)
tag(im, "sleepless", (1950, 1660), 230, "#f5f5f0", 5, "BRUSHSCI.TTF", -4)
throwup(im, "WYLD", (240, 480, 2560, 1500), [("#ffe14a", "#ff5a1f"), ("#ffcf3a", "#ff2f63"), ("#ff9d2e", "#e21d74"), ("#ff6a3a", "#8b22c9")], "#17112b", "#4fe3e0", "COOPBL.TTF", 21, 3)
tag(im, "93", (2590, 1250), 260, "#17112b", 12, "BRUSHSCI.TTF", 10)
d = ImageDraw.Draw(im)
for i in range(420):   # overspray
    a, r = rng.uniform(0, 6.28), rng.gauss(0, 1)
    x, y = 1400 + math.cos(a) * (1250 + 170 * r), 980 + math.sin(a) * (640 + 120 * r)
    s = rng.uniform(1, 5)
    d.ellipse([x - s, y - s, x + s, y + s], rgb("#4fe3e0"))
for x, y, w, h, c, t in ((2480, 90, 330, 200, "#f1f1ec", "NO"), (330, 140, 260, 190, "#ffd21e", "晚安"), (640, 210, 190, 190, "#e9262b", "!!")):   # stickers
    s = Image.new("RGB", (w, h), rgb(c))
    ImageDraw.Draw(s).text((w / 2, h / 2), t, (20, 20, 22), font("msyhbd.ttc", h * 0.6), "mm")
    s = s.convert("RGBA").rotate(rng.uniform(-12, 12), Image.BICUBIC, expand=True)
    im.paste(s, (x, y), s)
p.im = im
p.d = ImageDraw.Draw(im)
p.grime(0.28, 6)

p = sign("old_fascia", 1536, 300, "#274d63")
p.rect(14, 14, 1522, 286, None, None, 0, "#d9cfae", 5)
p.text(768, 118, "OSTRO HARDWARE", "FRAHV.TTF", 150, "#e4dab8", fit=1380)
p.text(768, 232, "PAINT  ·  KEYS CUT  ·  PLUMBING  ·  SINCE 1961", "FRADMCN.TTF", 60, "#e4dab8", fit=1300)
p.grime(0.95, 14)
a = np.asarray(p.im).astype(np.float32)
fade = np.asarray(Image.fromarray((np.random.default_rng(4).random((10, 50)) * 255).astype(np.uint8)).resize((p.im.width, p.im.height), 3)).astype(np.float32)[..., None] / 255
peel = np.clip((np.random.default_rng(8).random((p.im.height, p.im.width, 1)) * 0.25 + fade - 0.92) * 12, 0, 1)
p.im = Image.fromarray(np.clip(a * (1 - peel) + np.array([132, 122, 108]) * peel, 0, 255).astype(np.uint8))

# ================================================================================================ things inside the shops
PAPER = ["#b8322a", "#1f4e79", "#e2b13c", "#2f6b4f", "#efe6d2", "#22252b", "#7a3b69", "#d9713c", "#5a7f94", "#8a1f2d", "#c9c2ae", "#3f5a3c", "#304068", "#e8dcc0", "#a5673f", "#0f6b6b"]
WORDS = "NIGHT RIVER GLASS SALT NORTH EMBER QUIET HARBOR STONE PAPER WINTER ORCHARD SIGNAL MERCY TIDE LANTERN ATLAS HOLLOW COPPER ISLAND".split()
FACES = ["georgiab.ttf", "GILB____.TTF", "TCCB____.TTF", "BOD_B.TTF", "GOTHICB.TTF", "ROCKB.TTF", "PERTIBD.TTF", "framd.ttf"]

p = good("spines", 2048, 384)
for i in range(64):
    x, c = i * 32, rng.choice(PAPER)
    ink = "#f2ead6" if sum(rgb(c)) < 380 else "#22201c"
    p.rect(x, 0, x + 32, 384, c)
    for y in (18, 24, 350): p.rect(x, y, x + 32, y + 2, ink)
    t = Image.new("L", (560, 64), 0)
    ImageDraw.Draw(t).text((280, 32), rng.choice(WORDS) + " " + rng.choice(WORDS), 255, font(rng.choice(FACES), 34), "mm")
    p.im.paste(Image.new("RGB", (64, 560), rgb(ink)), (2 * x, 90), t.rotate(-90, expand=True))
    p.d = ImageDraw.Draw(p.im)

p = good("covers", 2048, 384)
for i in range(8):
    x, c, c2 = i * 256, PAPER[(i * 5) % 16], PAPER[(i * 5 + 3) % 16]
    p.rect(x, 0, x + 256, 384, c)
    ink = "#f6efdc" if sum(rgb(c)) < 400 else "#1d1b18"
    if i % 4 == 0: p.disc(x + 128, 150, 84, c2)
    elif i % 4 == 1: [p.rect(x + 30, 50 + k * 34, x + 226 - k * 22, 66 + k * 34, c2) for k in range(6)]
    elif i % 4 == 2: p.poly([(x + 20, 250), (x + 100, 70), (x + 150, 170), (x + 190, 110), (x + 240, 250)], c2)
    else: [p.disc(x + 128, 160, 110 - k * 22, c2 if k % 2 == 0 else c) for k in range(5)]
    p.text(x + 128, 296, rng.choice(WORDS), FACES[i % 8], 44, ink, fit=220)
    p.text(x + 128, 340, rng.choice(WORDS).title() + " " + rng.choice("ABCDEFGH") + ".", "georgia.ttf", 20, ink)

BRIGHT = ["#e5262b", "#f7b718", "#1b6fd0", "#18a05a", "#ff7a1a", "#7b3fbf", "#ffffff", "#0fb5c9", "#e84a8a", "#202327"]
p = good("packs", 2048, 768)
for i in range(64):
    x, y = (i % 16) * 128, (i // 16) * 192
    a, b = rng.sample(BRIGHT, 2)
    p.rect(x, y, x + 128, y + 192, a)
    kind = i % 4
    if kind == 0: p.disc(x + 64, y + 116, 46, b)
    elif kind == 1: p.poly([(x, y + 100), (x + 128, y + 60), (x + 128, y + 150), (x, y + 180)], b)
    elif kind == 2: p.rect(x + 14, y + 76, x + 114, y + 170, b, None, 12)
    else: star(p, x + 64, y + 118, 56, 9, b, None, 0.7)
    word = rng.choice(("ZIGGY'S", "Krispl", "OATY-O", "FIZZLE", "Mellow", "BRITE", "SUNNO", "GLIDE", "Popsy", "NIBBL", "香脆", "好味", "CLEAR", "DAYBED", "Vitto", "RINSE"))
    face = "msyhbd.ttc" if ord(word[0]) > 999 else rng.choice(("COOPBL.TTF", "FRAHV.TTF", "BRLNSDB.TTF", "seguibl.ttf"))
    p.text(x + 64, y + 36, word, face, 34, "#ffffff" if a not in ("#ffffff", "#f7b718") else "#202327", fit=112)

p = good("pharma", 2048, 384)
for i in range(32):
    x, y = (i % 16) * 128, (i // 16) * 192
    a = rng.choice(["#1b6fd0", "#18a05a", "#e5262b", "#0fb5c9", "#7b3fbf", "#f08a24", "#e84a8a"])
    p.rect(x, y, x + 128, y + 192, "#fbfbfb")
    p.rect(x, y + 120 - (i % 3) * 40, x + 128, y + 158 - (i % 3) * 40, a)
    p.text(x + 64, y + 26 if i % 3 == 2 else y + 44, rng.choice(("calmette", "Dermavil", "Nasorin", "Vitarne", "brexol", "Soothell", "维元", "Lumadry")), "msyhbd.ttc", 28, a, fit=112)

p = good("labels", 2048, 128)
for i in range(16):
    x, (a, b) = i * 128, rng.sample(BRIGHT, 2)
    p.rect(x, 0, x + 128, 128, a)
    p.rect(x, 44, x + 128, 84, b)
    p.text(x + 64, 63, rng.choice(("COLA", "LIME", "PEACH", "茶", "TONIC", "SODA", "YUZU", "BREW")), "msyhbd.ttc", 28, "#ffffff" if b not in ("#ffffff", "#f7b718") else "#202327", fit=110)


def board(name, title, items, back, ink, accent, face="GOTHICB.TTF", w=1024, h=384, title_face=None):
    p = good(name, w, h, back)
    p.text(w / 2, 48, title, title_face or face, 52, accent, fit=w - 80)
    per = math.ceil(len(items) / 3)
    for i, (a, b) in enumerate(items):
        cx, y = 40 + (i // per) * (w - 60) / 3, 118 + (i % per) * ((h - 150) / max(per - 1, 1))
        p.text(cx, y, a, face, 28, ink, anchor="lm", fit=230)
        p.text(cx + (w - 60) / 3 - 34, y, b, face, 28, accent, anchor="rm")


board("board_deli", "SANDWICHES · HOT & COLD", [(a, b) for a, b in zip(("Bacon egg cheese", "Turkey club", "Chopped cheese", "Pastrami rye", "Italian hero", "Falafel wrap", "Tuna melt", "Soup of the day", "Iced coffee", "Fresh juice", "Bagel + lox", "Side salad"), ("6.50", "11", "9.50", "13", "12", "9", "10", "6", "3", "7", "12", "5"))], "#0c2e1e", "#fff6dc", "#ffc83a", "FRADM.TTF")
board("board_pizza", "SLICES & PIES", [("Margherita", "4.5"), ("Pepperoni", "5"), ("Bianca", "5"), ("Nonna square", "5.5"), ("Funghi", "5"), ("Hot honey", "5.5"), ("Garlic knots", "4"), ("Whole pie", "28"), ("Cannoli", "4")], "#f7ecd4", "#2a1a14", "#c4231c", "ROCKB.TTF")
board("board_coffee", "Slow Comet", [("Espresso", "3.5"), ("Cortado", "4.5"), ("Flat white", "5"), ("Filter", "4"), ("Cold brew", "5.5"), ("Matcha", "6"), ("Croissant", "4.5"), ("Banana bread", "5"), ("Oat cookie", "3.5")], "#201813", "#f6ead2", "#f0b45c")
board("board_tea", "初雪茶铺  FIRST SNOW TEA", [("初雪奶茶", "6"), ("乌龙奶盖", "6.5"), ("桂花冷萃", "6"), ("Taro milk", "6.5"), ("Peach oolong", "6"), ("Brown sugar", "7"), ("Matcha snow", "7"), ("柚子绿茶", "6"), ("Lychee ice", "6.5")], "#fdfbf7", "#33526b", "#e0788e", "msyhbd.ttc")

p = good("plates", 1024, 384, "#3a2416")   # wooden dish names in the noodle bar
for i, s in enumerate(("红烧牛肉面", "酸菜鱼片面", "葱油拌面", "鲜虾云吞", "担担面", "刀削面", "卤味拼盘", "酸梅汤")):
    p.rect(i * 128 + 8, 4, i * 128 + 120, 380, "#c89055")
    for k, c in enumerate(s): p.text(i * 128 + 64, 44 + k * (300 / max(len(s) - 1, 1)) * 0.98, c, "STLITI.TTF", 74 if len(s) < 5 else 64, "#2a130c")

p = good("noren", 1024, 256, "#7d0f12")
for i, c in enumerate("老巷面馆"): p.text(128 + i * 256, 128, c, "STXINGKA.TTF", 200, "#ffe2a3")

g = np.linspace(0, 1, 1024)[None, :, None]
v = np.linspace(0, 1, 512)[:, None, None]


def waves(seed, colors, w=1024, h=512):
    r = np.random.default_rng(seed)
    x, y = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    f = sum(np.sin(x * r.uniform(1, 7) + y * r.uniform(-6, 6) + r.uniform(0, 6) + 1.4 * np.sin(y * r.uniform(1, 5) + x * 3)) for _ in range(5)) / 5
    f = (f - f.min()) / (f.max() - f.min())
    c = np.array([rgb(k) for k in colors], float)
    t = f * (len(c) - 1)
    i = np.clip(t.astype(int), 0, len(c) - 2)
    k = (t - i)[..., None]
    return Image.fromarray((c[i] * (1 - k) + c[i + 1] * k).astype(np.uint8))


for i, cols in enumerate((["#1a0b3a", "#5a1fd0", "#ff5b2e", "#ffd38a"], ["#021024", "#0a5bd8", "#3fe0ff", "#f2ffff"], ["#2b0a24", "#d8246e", "#ff9a5a", "#fff0c8"], ["#04211c", "#0f8f6a", "#9fe870", "#f6ffd8"])):
    p = good("screen_%d" % i, 512, 288)
    p.im = waves(i + 3, cols).resize((1024, 576), Image.LANCZOS)
p = good("screen_plink", 1024, 384)
p.im = waves(3, ["#1a0b3a", "#5a1fd0", "#ff5b2e", "#ffd38a"]).resize((2048, 768), Image.LANCZOS)
p.d = ImageDraw.Draw(p.im)
p.text(300, 170, "plink 9", "BAUHS93.TTF", 120, "#ffffff")
p.text(300, 268, "all day. all night. all you.", "GOTHIC.TTF", 32, "#ffffff")
p.rect(700, 40, 860, 360, "#0a0a0c", None, 24, "#c9ccd2", 4)
p.im.paste(waves(8, ["#021024", "#0a5bd8", "#3fe0ff", "#f2ffff"], 292, 612), (2 * 707, 2 * 47))
p = good("screen_orbital", 1024, 384, "#04070d")
for i in range(40): p.line([(x, 192 + (40 + i * 3) * math.sin(x / 90 + i * 0.13) * math.exp(-((x - 512) / 330) ** 2)) for x in range(0, 1025, 8)], "#1c7f9c" if i % 5 else "#c8f6ff", 0.8)
p.text(512, 330, "MOTION, WITHOUT NOISE", "bahnschrift.ttf", 34, "#dff8ff", track=0.2)
p = good("screen_bank", 1024, 384, "#0c2b3d")
for i in range(4): p.poly([(420 + i * 56, 250), (450 + i * 56, 250), (500 + i * 30, 90), (484 + i * 30, 90)], "#e8f1ee")
p.text(512, 312, "ALDERWAY", "GIL_____.TTF", 60, "#e8f1ee", track=0.2)
p = good("rates", 512, 288, "#10364c")
for i, (a, b) in enumerate((("SAVINGS", "4.20%"), ("12 MONTH", "4.55%"), ("30 YEAR FIXED", "5.90%"))):
    p.text(30, 60 + i * 84, a, "GIL_____.TTF", 36, "#e8f1ee", anchor="lm")
    p.text(482, 60 + i * 84, b, "GILB____.TTF", 44, "#8fe3c4", anchor="rm")
p = good("rug", 512, 512, "#6b1f24")
for i in range(9): p.rect(14 + i * 22, 14 + i * 22, 498 - i * 22, 498 - i * 22, None, None, 0, ("#d9b36a", "#1f2f45", "#efe3c8")[i % 3], 5)
for i in range(64): p.disc(60 + (i % 8) * 56, 60 + (i // 8) * 56, 8, ("#d9b36a", "#1f2f45")[(i + i // 8) % 2])

p = good("pizzas", 1024, 256)
for i in range(4):
    cx, cy = 128 + i * 256, 128
    p.disc(cx, cy, 126, "#b5702f")
    p.disc(cx, cy, 110, "#d8451f")
    r = random.Random(i)
    for _ in range(90):
        a, q = r.uniform(0, 6.28), 104 * math.sqrt(r.random())
        p.disc(cx + q * math.cos(a), cy + q * math.sin(a), r.uniform(5, 14), r.choice(("#f7d27c", "#f3c25e", "#fbe3a6", "#e98d3a")))
    for _ in range((14, 10, 22, 12)[i]):
        a, q = r.uniform(0, 6.28), 92 * math.sqrt(r.random())
        x, y = cx + q * math.cos(a), cy + q * math.sin(a)
        if i % 2 == 0: p.disc(x, y, 13, "#a51f17", None, "#7a120d", 2)
        else: p.poly([(x, y - 11), (x + 9, y), (x, y + 11), (x - 9, y)], "#2f7a35")
    for k in range(4): p.line([(cx + 124 * math.cos(k * math.pi / 4), cy + 124 * math.sin(k * math.pi / 4)), (cx - 124 * math.cos(k * math.pi / 4), cy - 124 * math.sin(k * math.pi / 4))], "#8a4a1c", 2)


# ------------------------------------------------------------------------------------------------ packing
def pack(pics, W, H, path, gap=8):
    """Shelves, tallest first. Edges are repeated into the gap, so distant mips do not bleed."""
    sheet, x, y, row, rects = Image.new("RGBA", (W, H), (0, 0, 0, 0)), gap, gap, 0, {}
    for name, p in sorted(pics.items(), key=lambda kv: (-kv[1].h, -kv[1].w)):
        if x + p.w + gap > W: x, y, row = gap, y + row + 2 * gap, 0
        if y + p.h + gap > H: raise SystemExit("atlas %s is full at %s" % (path, name))
        a = np.pad(np.asarray(p.done()), ((gap, gap), (gap, gap), (0, 0)), "edge")
        a[..., 3] = np.maximum(a[..., 3], 2)   # Unreal repaints white pixels whose alpha is zero
        sheet.paste(Image.fromarray(a), (x - gap, y - gap))
        rects[name] = [round(v, 6) for v in (x / W, 1 - (y + p.h) / H, (x + p.w) / W, 1 - y / H)]
        x, row = x + p.w + 2 * gap, max(row, p.h)
    print(os.path.basename(path), len(rects), "pictures, used to", y + row, "of", H)
    sheet.save(path)
    return rects


rects = {"signs": pack(SIGNS, 4096, 4096, os.path.join(OUT, "T_ShopSigns.png")), "goods": pack(GOODS, 4096, 4096, os.path.join(OUT, "ShopGoods.png"), 2)}
json.dump(rects, open(os.path.join(OUT, "atlas.json"), "w"), indent=0)


# ------------------------------------------------------------------------------------------------ stone and wood of the fronts
def smooth_noise(n, power, seed, stretch=(1.0, 1.0)):
    """Noise that repeats without a seam, 0..1. power: how soft it is."""
    r = np.random.default_rng(seed)
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n, indexing="ij")
    f = np.sqrt((fx * stretch[0]) ** 2 + (fy * stretch[1]) ** 2)
    f[0, 0] = 1
    a = np.fft.ifft2(np.fft.fft2(r.normal(size=(n, n))) / f ** power).real
    a = (a - a.mean()) / (a.std() * 2.6)
    return np.clip(a * 0.5 + 0.5, 0, 1)


def normals(h, strength):
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.stack([-dx, -dy, np.ones_like(h)], 2)   # green points down the picture, as Unreal wants it
    return n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5


def courses(n, cols, rows, joint, seed, bond=0.5):
    """Bricks or tiles: distance into the piece (0 in the joint, 1 on it) and a number for each piece."""
    y, x = np.mgrid[0:n, 0:n] / n
    row = np.floor(y * rows)
    u = x * cols + bond * (row % 2)
    fx, fy = u % 1, (y * rows) % 1
    ex, ey = np.minimum(fx, 1 - fx) / cols, np.minimum(fy, 1 - fy) / rows
    on = np.clip((np.minimum(ex, ey) * n - joint) / 3.0, 0, 1)
    table = np.random.default_rng(seed).random((rows, cols))
    return on, table[row.astype(int) % rows, np.floor(u).astype(int) % cols]


def surfaces():
    """T_ShopStone: four kinds in quarters, each with a border of its own repeat: honed limestone, polished granite, glazed tile, brick. Alpha = roughness.
    T_ShopWood: planed boards, grain along u. All colours are pale: the mesh tints them."""
    N, C = 1024, 896
    kinds = []
    n = C
    def grain(wide, high, seed):
        """Noise with one size of blot (pixels), 0..1, evenly spread, seamless."""
        f = np.fft.fft2(np.random.default_rng(seed).normal(size=(n, n)))
        k = np.fft.fftfreq(n) * 2 * math.pi
        a = np.real(np.fft.ifft2(f * np.exp(-(k[None] * wide) ** 2 / 2 - (k[:, None] * high) ** 2 / 2)))
        rank = np.empty(a.size)
        rank[np.argsort(a.ravel())] = np.linspace(0, 1, a.size)
        return rank.reshape(a.shape)
    # limestone: faint beds, soft clouds, small pits that follow the beds
    cloud, fine, bed, pit = smooth_noise(n, 1.5, 1), smooth_noise(n, 0.5, 2), grain(90, 3, 3), grain(4.5, 1.3, 4)
    holes = np.clip((pit - 0.975 + 0.012 * (bed - 0.5)) * 70, 0, 1)
    c = (0.82 + 0.07 * (cloud - 0.5) * 2 + 0.05 * (fine - 0.5) + 0.05 * (bed - 0.5))[..., None] * np.array([1.0, 0.985, 0.955]) * (1 - 0.30 * holes[..., None])
    kinds.append((c, np.clip(0.60 + 0.10 * fine + 0.2 * holes, 0, 1), normals(-holes * 0.9 + fine * 0.2 + bed * 0.12, 1.0)))
    # granite: grains of three stones under polish
    g1, g2, g3, cl = grain(2.2, 2.0, 4), grain(1.7, 1.8, 5), grain(2.4, 2.4, 6), smooth_noise(n, 1.6, 7)
    step = lambda g, at: np.clip((g - at) * 14, 0, 1)[..., None]
    c = np.full((n, n, 3), 0.60) * (0.92 + 0.16 * cl[..., None])
    c = c + (0.92 - c) * step(g1, 0.70)
    c = c + (np.array([0.86, 0.72, 0.62]) - c) * step(g3, 0.86)
    c = c + (0.20 - c) * step(g2, 0.78)
    kinds.append((c, 0.16 + 0.10 * cl, normals(cl * 0.2, 0.3)))
    # glazed tiles, 16.7 x 8.3 cm
    on, who = courses(n, 12, 24, 2.2, 8)
    wob = smooth_noise(n, 1.8, 9)
    c = (0.80 + 0.15 * who + 0.05 * wob)[..., None] * np.array([1.0, 1.0, 0.99])
    c = c * on[..., None] + np.array([0.42, 0.40, 0.37]) * (1 - on[..., None])
    tilt = (who - 0.5) * (np.mgrid[0:n, 0:n][1] % (n / 12)) * 0.010
    kinds.append((c, np.where(on > 0.5, 0.10 + 0.05 * wob, 0.85), normals(on * 2.4 + wob * 1.6 + tilt * on, 1.0)))
    # brick, 20 x 6.7 cm
    on, who = courses(n, 10, 30, 3.0, 10)
    rough, spots = smooth_noise(n, 0.7, 11), smooth_noise(n, 1.4, 12)
    c = (0.60 + 0.34 * who + 0.22 * (rough - 0.5) + 0.22 * (spots - 0.5))[..., None] * np.array([1.0, 0.93, 0.88])
    c = c * on[..., None] + np.array([0.36, 0.34, 0.32]) * (0.8 + 0.3 * rough[..., None]) * (1 - on[..., None])
    kinds.append((c, 0.80 + 0.12 * rough, normals(on * 3.0 + rough * 1.4, 1.0)))
    D, B = np.zeros((2 * N, 2 * N, 4)), np.zeros((2 * N, 2 * N, 3))
    p = (N - C) // 2
    for i, (c, r, b) in enumerate(kinds):
        y, x = (i // 2) * N, (i % 2) * N
        D[y:y + N, x:x + N] = np.pad(np.dstack([c, r]), ((p, p), (p, p), (0, 0)), "wrap")
        B[y:y + N, x:x + N] = np.pad(b, ((p, p), (p, p), (0, 0)), "wrap")
    for name, a in (("T_ShopStone_D", D), ("T_ShopStone_N", B)): Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, name + ".png"))
    # wood: long fibres, darker late rings, a few pores
    n = 1024
    band, fibre, pore = smooth_noise(n, 1.35, 21, (11, 1)), smooth_noise(n, 0.9, 22, (26, 1)), smooth_noise(n, 0.5, 23, (40, 1))
    ring = 0.5 + 0.5 * np.sin(band * 70)
    v = 0.62 + 0.15 * ring + 0.22 * (fibre - 0.5) + 0.10 * (band - 0.5)
    v -= 0.16 * np.clip((pore - 0.72) * 5, 0, 1)
    c = v[..., None] * np.array([1.0, 0.97, 0.93])
    Image.fromarray((np.clip(np.dstack([c, 0.42 + 0.2 * (1 - fibre)]), 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_ShopWood_D.png"))
    Image.fromarray((np.clip(normals(fibre * 1.6 - np.clip((pore - 0.72) * 5, 0, 1) * 0.8, 0.8), 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_ShopWood_N.png"))


surfaces()
