"""Paints the rooms behind the shop windows: sixteen small sets, rendered with path tracing, packed into one atlas with their depth.

  .\\Scripts\\test\\blender.ps1 blender_build_shop_rooms.py -- Coffee Books      (no names = all; add  quick  for a rough look,  back  to repaint only the second picture,
                                                                      solid  to measure only depth and thickness again;  pack  alone packs what is there)

M_ShopInterior looks through the glass into these pictures: it walks each view ray into the depth, so goods in the window slide in
front of the shelves behind them. Every room is painted twice: whole, and without its window display, lamps, tables and chairs
(what shows when those move aside). Needs ShopGoods.png and atlas.json from make_shop_signs.py.
Writes T_ShopRooms.png (colour, square root of a fifth of the light), T_ShopRooms_D.png (16 bits: twelve of depth behind the glass,
0..600 cm, and four of how thick the thing there is, 2..90 cm) to SourceArt/City/Shops, and a look at every room to Saved/ShopWork.
"""
import math
import os
import random
import struct
import sys
import traceback
import zlib

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shop_kit import ART, EYE, EYE_Z, HEAD, PLANES, SHOPS, WORK, Soup, atlas_layout, srgb, use_gpu
from shop_set import BLACK, COOL, RECT, SOFT, WARM, WHITE, Room, cell, corners, surface, tinted

FAR, RANGE = 600.0, 5.0
os.makedirs(WORK, exist_ok=True)
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK, BACK, SOLID = "quick" in args, "back" in args, "solid" in args
ONLY = [] if "pack" in args else [a for a in args if a in SHOPS] or list(SHOPS)
# How far to open the aperture for each room, so that all sixteen read equally well from the street
GAIN = dict(Deli=1.15, Pharmacy=0.62, Bank=1.5, Showroom=1.35, Hotel=2.1, Lobby=1.15, Phones=0.85, Sneakers=1.5, Books=1.25, Laundry=1.15, Coffee=1.6, Pizza=0.95, Noodles=1.6, Flowers=1.5, Tea=0.72, Barber=1.2)


# ==================================================================================================== the sets
def coffee(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "checker", "#cfc6b6", "#4a4540", size=30, rough=0.25), surface("back", "tile", "#f1ece1", "#e6dfd0", "#b9b0a0", 15, 0.12, "xz"), surface("side", "plain", "#2c3a36", "#27342f"), ceil_tint=srgb("#23201e"))
    R.span("Wood", (0, w), (d - 3, d), (0, 96), tint=srgb("#6b4428"))
    for i, z in enumerate((188, 232)):
        s = (24, 300, d - 26, z, 40)
        R.span("Wood", s[:2], (d - 27, d), (z - 4, z), tint=srgb("#8a5b36"))
        R.box("Emit", (162, d - 24, z - 5), (270, 1.6, 0.8), 0, WARM, 0.9)
        R.area((162, d - 23, z - 6), (270, 3), 26, WARM, (0, 0.6, -1))
        R.fill((26, 160, d - 24, z, 38), "bags" if i else "mugs")
        R.fill((164, 298, d - 24, z, 38), "jars" if i else "bags")
    R.printed("Screen", RECT["goods"]["board_coffee"], (40, 290), d - 8, (286, 380), glow=0.10, border="#6b4428")
    R.text("Emit", "slow comet", (398, d - 3, 246), 46, "BRUSHSCI.TTF", 1, tint=WARM, glow=0.14, curve=0.8, fit=158)
    R.counter((20, 318), (d - 150, d - 86), 104, "Wood", srgb("#a26a3d"), "Gloss", "#efe9df")
    for i in range(24): R.span("Wood", (22 + i * 12.4, 29 + i * 12.4), (d - 149, d - 145), (12, 98), tint=srgb("#7a4c2b"), bevel=0.8)
    for s in R.case((30, 130), (d - 146, d - 106), (104, 146), 2):
        for i in range(6): R.basket_of((s[0] + 9 + i * 16, d - 128, s[3]), (14, 26, 2), ("roll", "loaf")[i % 2], i, "#e8e2d4")
    # espresso machine
    y = d - 122
    R.box("Chrome", (216, y, 124), (84, 44, 38), 4)
    R.box("Gloss", (216, y - 23, 128), (78, 3, 16), 1, srgb("#b5341f"))
    R.box("Chrome", (216, y, 146), (90, 48, 5), 2)
    R.box("Metal", (216, y - 14, 106), (80, 40, 4), 1, srgb("#3a3a3c"))
    for x in (190, 216, 242):
        R.tube("Chrome", (x, y - 22, 122), (x, y - 22, 114), 3.4)
        R.tube("Paint", (x, y - 24, 117), (x, y - 42, 114), 1.5, tint=srgb(BLACK))
    for i in range(7): R.cup((182 + i * 11.5, y, 148.6), 4, 7.5, WHITE)
    for i, h in enumerate((36, 44, 38)): R.lathe("Gloss", (276 + i * 14, y + 6, 104), [(0, 0), (5, 0), (5, h * 0.6), (3.4, h * 0.62), (4.6, h * 0.8), (0, h * 0.82)], 14, tint=srgb(("#26282b", "#26282b", "#c9ccd0")[i]))
    R.plant((464, d - 40, 0), 19, 190, 5, "#d9d2c4")
    R.armchair((440, 262), 200, "#7a4a2e")
    for i in range(4): R.pendant((70 + i * 70, d - 118), 178, 13, "globe", light=9)
    R.spots((90, 240, 400), 150, d, target_z=170, light=150, color=SOFT)
    R.area((250, 200, HEAD - 6), (420, 260), 0.9, WARM)
    R.front()   # bar along the window
    R.span("Wood", (24, 326), (16, 52), (100, 105), tint=srgb("#8a5b36"), bevel=1)
    for x in (30, 320): R.span("Metal", (x - 2, x + 2), (24, 44), (0, 100), tint=srgb("#2a2b2d"))
    for x in (78, 170, 262): R.stool((x, 80), 74, 16, "Wood", srgb("#a26a3d"))
    R.plate((112, 34, 105), 8.5)
    R.cup((112, 34, 106), 4.4, 7, WHITE)
    R.cup((226, 30, 105), 4.4, 8, "#2d3f45")
    R.box("Paint", (190, 36, 106), (30, 21, 1.6), 0.4, srgb("#c9ccd0"), yaw=8)
    with R.at((190, 46, 106.5), 8, 0, -14): R.box("Paint", (0, 0, 10.5), (30, 1, 20), 0.3, srgb("#c9ccd0"))
    R.book_pile((290, 36, 105), 3, 12)
    R.plant((44, 34, 105), 6, 34, 3, "#c46a43")
    for i, x in enumerate((70, 140, 210, 280)): R.plant((x, 24, HEAD - 118 - 16 * (i % 2)), 9, 44, i + 40, ("#e9e2d2", "#2d3f45")[i % 2]) or R.wire("Paint", [(x, 24, HEAD - 90 - 16 * (i % 2)), (x, 24, HEAD)], 0.35, 5, srgb("#c9b28a"))


def books(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "planks", "#8a5f3c", "#74502f", "#2e1f13", 14, 0.35), "Paint", "Paint", side_tint=srgb("#20443c"), back_tint=srgb("#20443c"), ceil_tint=srgb("#2a211a"))
    oak = srgb("#7a4d2c")
    for x0, x1 in ((10, 200), (200, 395), (395, 590), (590, 790)):
        for s in R.shelves((x0, x1), d, (14, 366), 10, 30, tint=oak, back="#3a2516", led=WARM): R.fill(s, "books")
    R.span("Wood", (0, w), (d - 36, d), (366, 384), tint=oak)
    for i, s in enumerate(("FICTION", "ESSAYS", "CITY", "小说")): R.text("Emit", s, (105 + i * 197, d - 36.5, 370), 9, "msyhbd.ttc" if i == 3 else "GILB____.TTF", 0.5, tint=SOFT, glow=0.3, spacing=1.2)
    for side in (0, 1):   # cases along the side walls, seen at an angle
        with R.at((0 if side == 0 else w, 0, 0), 90 if side == 0 else -90):
            for a, b in ((130, 260), (262, 390)):
                x = (a, b) if side == 0 else (-b, -a)
                for s in R.shelves(x, 0, (14, 330), 9, 26, tint=oak, back="#3a2516"): R.fill(s, "books")
    with R.apart():
        # ladder on its rail
        R.tube("Metal", (10, d - 40, 340), (790, d - 40, 340), 1.6, tint=srgb("#b98a4a"))
        for s in (-20, 20): R.tube("Wood", (470 + s, d - 44, 338), (470 + s, d - 104, 0), 2, sides=8, tint=srgb("#a26a3d"))
        for i in range(1, 11): R.tube("Wood", (450, d - 44 - i * 5.4, 338 - i * 31), (490, d - 44 - i * 5.4, 338 - i * 31), 1.4, sides=8, tint=srgb("#a26a3d"))
        for x, y in ((180, 215), (620, 225)):   # tables of new books
            R.span("Wood", (x - 78, x + 78), (y - 40, y + 40), (74, 80), tint=srgb("#a26a3d"), bevel=1)
            for sx in (-70, 70):
                for sy in (-34, 34): R.tube("Wood", (x + sx, y + sy, 0), (x + sx, y + sy, 74), 3, sides=8, tint=srgb("#7a4d2c"))
            for i in range(4):
                for j in range(2): R.book_pile((x - 58 + i * 38, y - 18 + j * 34, 80), R.rng.randint(2, 6))
    R.armchair((400, 285), 180, "#8a3b2a")
    # Placed so that none hides another in the painting: a half-hidden lamp turns into a crescent when one walks past.
    for i, (x, y, dr, r) in enumerate(((128, 190, 136, 26), (266, 230, 108, 20), (394, 170, 108, 30), (545, 240, 92, 22), (700, 180, 145, 25), (322, 300, 63, 17), (488, 310, 96, 19))):
        R.pendant((x, y), dr, r, "lantern", color=(1.0, 0.74, 0.44), light=6 + (i % 3))
    R.area((400, 200, HEAD - 6), (700, 300), 0.7, WARM)
    R.front()
    for x0, x1 in ((24, 322), (478, 776)):
        for i, (y0, y1, z) in enumerate(((60, 100, 78), (12, 60, 48))):   # stepped display
            R.span("Wood", (x0, x1), (y0, y1), (0, z), tint=srgb("#5b3820"), bevel=1)
        k = int(x0)
        for i in range(7): R.book_cover((x0 + 26 + i * 41, 70, 78), 27 + (i * 7) % 6, R.rng.uniform(-12, 12), 8, (i * 3 + k) % 8)
        for i in range(5):
            if i % 2 == 0: R.book_pile((x0 + 36 + i * 56, 36, 48), 3 + i % 3, 6) and R.book_cover((x0 + 36 + i * 56, 26, 48 + 13), 22, 5, 14, (i + k + 1) % 8)
            else: R.book_cover((x0 + 36 + i * 56, 34, 48), 29, -8, 10, (i * 2 + k) % 8)
        for i in range(4): R.pendant((x0 + 45 + i * 70, 44), 96 + (i * 37) % 48, 13 + (i * 5) % 7, "lantern", color=(1.0, 0.74, 0.44), light=8)
    R.spots((90, 250), 96, 40, z=HEAD - 24, target_z=80, light=130, color=WARM)
    R.spots((550, 710), 96, 40, z=HEAD - 24, target_z=80, light=130, color=WARM)


def deli(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "grid", "#c9c5ba", "#beb9ad", "#8d897e", 40, 0.2), "Paint", "Paint", side_tint=srgb("#efe2c4"), back_tint=srgb("#efe2c4"), ceil_tint=srgb("#d8d6cf"))
    R.span("Paint", (0, w), (d - 3, d), (330, 372), tint=srgb("#0d5a33"))
    for x, word in ((150, "COLD DRINKS"), (420, "DAIRY"), (750, "HOT FOOD  熟食")): R.text("Paint", word, (x, d - 4, 340), 24, "msyhbd.ttc" if "熟" in word else "FRAHV.TTF", 0.6, tint=srgb("#ffd86a"))
    for side in (0, 1):   # shelves run along both side walls
        with R.at((0 if side == 0 else w, 0, 0), 90 if side == 0 else -90):
            for a, b in ((110, 250), (252, 392)):
                for s in R.shelves((a, b) if side == 0 else (-b, -a), 0, (14, 300), 7, 30, "Paint", srgb("#e6e4de"), back="#d9d6cc"): R.fill(s, ("packs", "cans", "bottles")[int(s[3]) % 3])
    for s in R.shelves((16, 640), d, (242, 322), 2, 30, "Paint", srgb("#e6e4de"), side=False): R.fill(s, "packs")   # stock above the coolers
    for i in range(6):   # wall of coolers
        x0 = 16 + i * 104
        R.span("Paint", (x0, x0 + 102), (d - 60, d), (0, 236), tint=srgb("#d8dadc"), bevel=1)
        R.span("Emit", (x0 + 5, x0 + 97), (d - 60.6, d - 60), (18, 206), tint=(0.62, 0.72, 0.78), glow=0.05)
        for k in range(5): 
            z = 22 + k * 36
            R.span("Metal", (x0 + 6, x0 + 96), (d - 66, d - 60), (z - 1.4, z), tint=srgb("#c9ccd0"))
            R.fill((x0 + 7, x0 + 95, d - 72, z, 34), "cans" if (i + k) % 3 == 0 else "bottles", r=3.4)
        for s in (x0 + 5, x0 + 97): R.tube("Emit", (s, d - 72, 20), (s, d - 72, 206), 1.2, sides=6, tint=COOL, glow=1)
        R.area((x0 + 51, d - 82, 208), (90, 4), 32, COOL, (0, 0.5, -1))
        for s in (x0 + 1, x0 + 101): R.span("Metal", (s - 2, s + 2), (d - 80, d - 60), (12, 214), tint=srgb("#2a2c2e"))
        R.printed("Goods", cell("labels", i * 3 + 1, 16), (x0 + 2, x0 + 100), d - 80, (212, 236), glow=0)
    for y, z0 in ((150, 0), (262, 0)):   # aisles across the shop
        for s in R.shelves((70, 470), y + 26, (14, 150), 4, 30, "Paint", srgb("#e6e4de"), back="#d9d6cc"): R.fill(s, "packs" if y < 200 else "cans")
        R.span("Emit", (70, 470), (y - 5, y - 4.4), (150, 153), tint=(1, 0.3, 0.2), glow=0.15)
    R.counter((700, 985), (190, 262), 106, "Paint", srgb("#0d5a33"), "Metal", "#c9ccd0")   # deli counter
    for s in R.case((706, 900), (194, 256), (106, 150), 2):
        for i in range(8): R.basket_of((s[0] + 12 + i * 23, 224, s[3]), (20, 40, 3), ("roll", "loaf", "apple", "lemon")[i % 4], i, "#e8e2d4")
    R.box("Paint", (944, 226, 122), (44, 40, 32), 3, srgb("#33363a"))
    R.printed("Screen", RECT["goods"]["screen_1"], (926, 962), 205, (118, 140), glow=0.2)
    for i in range(2): R.printed("Screen", RECT["goods"]["board_deli"], (672 + i * 160, 826 + i * 160), d - 8, (264, 324), glow=0.35, border="#1a1c1e")
    for s in R.shelves((680, 990), d, (110, 262), 4, 26, "Metal", srgb("#c9ccd0"), back="#f2f0ea"): R.fill(s, "packs")
    for i in range(6): R.lathe("Paint", (690 + i * 13, 246, 150), [(0, 0), (4.6, 0), (5.2, 13), (0, 13)], 14, tint=srgb(WHITE))
    for x in (130, 360, 600, 850):
        for y in (120, 300): R.panel(x, y, 120, 30, 9, COOL)
    R.front()
    for x0, x1 in ((24, 540),):
        for i in range(5):   # cereal, detergent and water stacked in the window
            x = x0 + 14 + i * 104
            c = R.rng.randrange(64)
            for lay in range(3 + (i * 2) % 3):
                for k in range(4 if i % 2 == 0 else 3): R.pack((x + 6 + k * 22, 26 + lay * 1.5, 40 + lay * 30), 20, 28, 12, "packs", c + lay % 2)
        R.span("Paint", (x0, x1), (14, 74), (0, 40), tint=srgb("#0d5a33"), bevel=1)
    R.basket_of((790, 40, 84), (90, 46, 12), "orange", 3)
    R.basket_of((900, 40, 84), (90, 46, 12), "lemon", 4)
    R.span("Wood", (720, 970), (12, 70), (0, 84), tint=srgb("#8a5b36"), bevel=1)
    for i in range(5): R.bouquet((736 + i * 54, 60, 96), 14, i + 9, ("#e8455a", "#f4d35e", "#f2a7c3", "#ffffff", "#c05adf")[i], 16, 24)
    for x in (110, 280, 450): R.pendant((x, 60), 60, 20, "dome", "#0d5a33", SOFT)


def pharmacy(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "grid", "#e9ebea", "#e2e5e4", "#c5cac8", 60, 0.12), "Paint", "Paint", side_tint=srgb("#f1f4f2"), back_tint=srgb("#f1f4f2"), ceil_tint=srgb("#f4f6f5"))
    for i in range(5):
        x0 = 12 + i * 196
        for s in R.shelves((x0, x0 + 190), d, (30, 226), 6, 28, "Paint", srgb(WHITE), back="#e4ece8", led=COOL): R.fill(s, "pharma" if i != 2 else "bottles", r=3, t=15, hues=("#e6e2d0", "#c9d8d2", "#f2b7c4", "#7fb8c8"))
    R.span("Emit", (0, w), (d - 34, d - 30), (240, 300), tint=(0.10, 0.62, 0.34), glow=0.07)
    R.text("Emit", "PRESCRIPTIONS   药房", (500, d - 36, 256), 32, "msyhbd.ttc", 1, tint=(1, 1, 1), glow=0.35)
    R.counter((250, 750), (d - 130, d - 80), 104, "Paint", srgb("#f7f9f8"), "Gloss", "#f7f9f8")
    R.span("Emit", (252, 748), (d - 128, d - 127), (92, 96), tint=(0.15, 0.9, 0.5), glow=0.4)
    for x in (360, 500, 640):
        R.box("Paint", (x, d - 106, 116), (26, 6, 20), 1, srgb("#2b2e31"), roll=12)
        R.span("Clear", (x - 50, x + 50), (d - 128, d - 127.4), (108, 176), bevel=0)
    for x0 in (60, 640):   # gondolas
        for y in (190, 280):
            for s in R.shelves((x0, x0 + 300), y, (14, 138), 4, 26, "Paint", srgb(WHITE), back="#dfe6e3"): R.fill(s, "pharma")
            R.printed("Paint", (0, 0, 1, 1), (x0, x0 + 300), y - 27, (139, 152), tint=srgb("#18a05a"))
    for x in (120, 310, 500, 690, 880):
        for y in (100, 230, 350): R.panel(x, y, 120, 60, 5.5, COOL)
    R.front()
    for x0, x1, seed in ((26, 398, 1), (602, 974, 2)):
        R.span("Gloss", (x0, x1), (12, 92), (0, 30), tint=srgb("#f7f9f8"), bevel=1)
        for i, (x, h, ww) in enumerate(((0.12, 62, 58), (0.36, 96, 62), (0.62, 74, 58), (0.87, 110, 60))):
            X = x0 + x * (x1 - x0)
            R.span("Gloss", (X - ww / 2, X + ww / 2), (34, 84), (30, h), tint=srgb(("#dff1e8", "#f6d9de", "#dfeaf4", "#f7ecd0")[(i + seed) % 4]), bevel=1.5)
            for k in range(3):
                if (i + k) % 2: R.bottle((X - 17 + k * 17, 56 + (k % 2) * 8, h), 6.5, 27 + 5 * (k == 1), ("#f2b7c4", "#fff3e0", "#7fb8c8", "#d6a24a")[(i * 2 + k) % 4])
                else: R.pack((X - 24 + k * 17, 48, h), 14, 22, 10, "pharma", i * 5 + k + seed)
        a = RECT["signs"]["poster_glow"]
        R.span("Paint", (x0 + 108, x0 + 266), (94, 98), (150, 372), tint=srgb("#ffffff"))
        poster(R, "poster_glow" if seed == 1 else "poster_lemon", (x0 + 112, x0 + 262), 93.5, (154, 368), 0.16)
    R.spots((90, 330, 670, 910), 110, 56, z=HEAD - 24, target_z=90, light=110, color=SOFT, body=WHITE)


def poster(R, name, x, y, z, glow=0.0):
    """A picture from the sign atlas inside a room."""
    R.quad("Print" if not glow else "PrintLit", [(x[0], y, z[0]), (x[1], y, z[0]), (x[1], y, z[1]), (x[0], y, z[1])], corners(RECT["signs"][name]), glow=glow)


def pizza(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "checker", "#e6e0d2", "#a3231c", size=25, rough=0.2), surface("back", "tile", "#f6f3ea", "#ece7da", "#a9a292", 15, 0.1, "xz"), surface("side", "tile", "#f6f3ea", "#ece7da", "#a9a292", 15, 0.1, "yz"), ceil_tint=srgb("#e6e1d6"))
    R.quad("Paint", [(0, d - 0.5, 150), (w, d - 0.5, 150), (w, d - 0.5, 165), (0, d - 0.5, 165)], tint=srgb("#c4231c"))
    # deck ovens
    for i in range(2):
        z = 60 + i * 72
        R.span("Metal", (70, 300), (d - 110, d - 4), (z, z + 68), tint=srgb("#c4c7ca"), bevel=2)
        R.span("Paint", (92, 278), (d - 112, d - 109), (z + 16, z + 44), tint=srgb("#1a1412"))
        R.span("Emit", (98, 272), (d - 113, d - 112), (z + 18, z + 30), tint=(1.0, 0.36, 0.08), glow=0.5)
        R.tube("Metal", (96, d - 118, z + 52), (274, d - 118, z + 52), 1.8, tint=srgb("#e6e6e6"))
        for k in range(4): R.tube("Paint", (286, d - 114, z + 14 + k * 13), (286, d - 109, z + 14 + k * 13), 3, tint=srgb(BLACK))
        R.area((185, d - 116, z + 26), (170, 10), 20, (1.0, 0.4, 0.12), (0, -1, 0))
    R.span("Metal", (60, 310), (d - 124, d), (230, 300), tint=srgb("#c4c7ca"), bevel=3)
    for i in range(9): R.box("Paint", (400, d - 40, 3 + i * 4.6), (44, 44, 4.2), 0.3, srgb("#e9ddc4"))
    for s in R.shelves((330, 490), d, (170, 300), 3, 28, "Metal", srgb("#c9ccd0")): R.fill(s, "cans")
    R.printed("Screen", RECT["goods"]["board_pizza"], (60, 440), d - 126, (312, 400), glow=0.13, border="#7a120d")
    R.counter((166, 500), (120, 190), 104, surface("ctile", "tile", "#b3201b", "#9c1a16", "#e0d6c2", 12, 0.12, "xz"), (1, 1, 1), "Metal", "#c9ccd0")
    R.span("Metal", (180, 490), (136, 184), (104, 106), tint=srgb("#d5d7d9"))
    for i in range(4):   # pies on stands under the lamps
        x, z = 214 + i * 76, 112 + (i % 2) * 20
        R.tube("Metal", (x, 158, 104), (x, 158, z), 2, tint=srgb("#c9ccd0"))
        pie(R, (x, 156, z), 25, i)
    R.span("Clear", (176, 494), (126, 126.5), (106, 162), bevel=0)
    R.span("Metal", (174, 496), (124, 186), (162, 164), tint=srgb("#d5d7d9"))
    R.span("Emit", (180, 490), (130, 132), (160.5, 161.5), tint=WARM, glow=1)
    R.area((335, 140, 160), (300, 14), 30, WARM)
    for x in (130, 290, 440): R.pendant((x, 230), 100, 17, "dome", "#c4231c", SOFT)
    R.panel(250, 80, 200, 40, 5, SOFT)
    R.panel(250, 300, 200, 40, 5, SOFT)
    for x in (60, 120): R.stool((x, 250), 74, 15, "Gloss", srgb("#c4231c"), "#c9ccd0")
    R.front()   # slices in the window
    R.span("Metal", (176, 460), (14, 84), (0, 96), tint=srgb("#c4c7ca"), bevel=1)
    for lvl, z in ((0, 97), (1, 134)):
        R.span("Metal", (180, 456), (18 + lvl * 26, 80), (z - 1.5, z), tint=srgb("#d5d7d9"), bevel=0.3)
        for i in range(4 if lvl == 0 else 4): pie(R, (214 + i * 69 + lvl * 0, 46 + lvl * 8, z + 2), 29 if lvl == 0 else 24, i + lvl * 2, tilt=16)
        R.span("Emit", (182, 454), (60, 61.5), (z + 31, z + 32), tint=WARM, glow=1)
        R.area((318, 58, z + 30), (270, 6), 30, WARM, (0, -0.5, -1))
    R.span("Metal", (178, 458), (44, 82), (170, 173), tint=srgb("#d5d7d9"))
    for s in (178, 458): R.tube("Metal", (s, 70, 96), (s, 70, 172), 1.4, tint=srgb("#d5d7d9"))
    for i in range(6): R.bottle((196 + i * 12, 62, 173), 4, 26, ("#7a1f1a", "#2f6b2f")[i % 2], i)
    for i in range(5): R.box("Paint", (404, 62, 175.5 + i * 4.6), (40, 34, 4.2), 0.3, srgb("#e9ddc4"))


def pie(R, at, r, i, tilt=0):
    with R.at(at, 0, 0, -tilt if not tilt else tilt):
        R.lathe("Metal", (0, 0, -1), [(0, 0), (r * 1.1, 0), (r * 1.14, 1), (0, 0.8)], 24, tint=srgb("#a9acaf"))
        R.lathe("Paint", (0, 0, 0), [(r * 0.9, 0), (r, 0.4), (r, 2), (r * 0.94, 2.8), (r * 0.86, 2)], 24, tint=srgb("#b9773a"))
        u0, v0, u1, v1 = cell("pizzas", i, 4)
        a = np.linspace(0, 2 * math.pi, 25)[:-1]
        v = np.stack([np.cos(a) * r * 0.9, np.sin(a) * r * 0.9, np.full(24, 2.0)], 1)
        R.add("Goods", v, np.tile([[0, 0, 1]], (24, 1)), [list(range(24))], uv=np.stack([(u0 + u1) / 2 + np.cos(a) * (u1 - u0) * 0.47, (v0 + v1) / 2 + np.sin(a) * (v1 - v0) * 0.47], 1))


def phones(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "terrazzo", "#e9e6e0", "#c9c4ba", "#a8a39a", rough=0.15), "Paint", "Paint", side_tint=srgb("#f1efeb"), back_tint=srgb("#f1efeb"), ceil_tint=srgb("#f6f5f2"))
    R.printed("Screen", RECT["goods"]["screen_plink"], (120, 680), d - 8, (110, 320), glow=0.30, border="#1a1b1d", thick=2)
    for x0, x1 in ((10, 110), (690, 790)):
        for s in R.shelves((x0, x1), d, (60, 330), 6, 24, "Paint", srgb(WHITE), back="#ff6a3c", led=SOFT, side=False):
            for k in range(4): R.box("Paint", (s[0] + 12 + k * 23, d - 12, s[3] + 8.5), (8.6, 4, 17), 0.8, srgb((WHITE, "#22252a", "#ff5b2e", "#5a1fd0")[(k + int(s[3])) % 4]))
    with R.apart():
        for y in (165, 270):   # long tables with phones
            for x in (170, 400, 630):
                R.span("Wood", (x - 92, x + 92), (y - 28, y + 28), (88, 93), tint=srgb("#c99a68"), bevel=1)
                for sx in (-80, 80): R.span("Wood", (x + sx - 4, x + sx + 4), (y - 22, y + 22), (0, 88), tint=srgb("#c99a68"), bevel=1)
                with R.flat(y - 6):
                    for k in range(6): phone(R, (x - 75 + k * 30, y - 6, 93), 1.0, k + int(x))
    for x in (150, 400, 650):
        for y in (120, 300):
            R.box("Emit", (x, y, HEAD - 1), (210, 60, 2), 0, (1, 0.97, 0.92), 0.28)
            R.area((x, y, HEAD - 3), (210, 60), 4.6, (1, 0.97, 0.92))
    R.plant((60, 330, 0), 18, 150, 8, WHITE)
    R.front()
    for x0, x1 in ((26, 300), (500, 774)):
        c = (x0 + x1) / 2
        R.span("Gloss", (x0, x1), (14, 92), (0, 22), tint=srgb("#ff5b2e"), bevel=1)
        for i, (x, h) in enumerate(((-88, 70), (0, 40), (88, 100))):
            R.lathe("Gloss", (c + x, 54, 22), [(0, 0), (31, 0), (31, h - 1), (30, h), (0, h)], 36, tint=srgb((WHITE, "#ffd38a", "#5a1fd0")[i]))
            with R.flat(50): phone(R, (c + x, 50, 22 + h), 6.6 if i == 1 else 4.2, i + int(x0), lean=6)
    R.spots((90, 240, 560, 710), 100, 54, z=HEAD - 24, target_z=110, light=120, color=SOFT, body=WHITE)


def phone(R, at, k, look, lean=24):
    with R.at(at, 0, 0, -lean):
        R.box("Metal", (0, 0.6 * k, 8.2 * k), (8 * k, 0.8 * k, 16.4 * k), 0.8 * min(k, 2), srgb(("#c9ccd2", "#33363b", "#d8b48a")[look % 3]))
        r = RECT["goods"]["screen_%d" % (look % 4)]
        x = r[0] + (r[2] - r[0]) * (0.1 + 0.18 * (look % 5 % 4))
        R.quad("Screen", [(-3.6 * k, 0.12 * k, 0.7 * k), (3.6 * k, 0.12 * k, 0.7 * k), (3.6 * k, 0.12 * k, 15.7 * k), (-3.6 * k, 0.12 * k, 15.7 * k)], corners((x, r[1], x + (r[2] - r[0]) * 0.26, r[3])), glow=0.28)


def sneakers(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "concrete", "#8d8b87", "#6f6d6a", rough=0.18), surface("back", "concrete", "#6a6967", "#565553", rough=0.7, plane="xz"), surface("side", "concrete", "#4a4a4a", "#3b3b3c", rough=0.7, plane="yz"), ceil_tint=srgb("#141516"))
    for i in range(6):   # floating lit shelves
        z = 52 + i * 46
        for x0, x1 in ((30, 380), (420, 770)):
            R.span("Metal", (x0, x1), (d - 32, d - 2), (z - 3, z), tint=srgb("#1d1e20"), bevel=0.4)
            R.span("Emit", (x0 + 2, x1 - 2), (d - 30, d - 28), (z - 4.2, z - 3), tint=SOFT, glow=1)
            R.area(((x0 + x1) / 2, d - 26, z - 4.6), (x1 - x0, 5), 22, SOFT, (0, 0.6, -1))
            R.fill((x0 + 4, x1 - 2, d - 30, z, 40), "shoes", step=43)
    R.text("Emit", "KERB", (400, d - 4, 344), 56, "seguibl.ttf", 3, tint=(0.91, 1.0, 0.23), glow=0.30)
    R.span("Emit", (0, w), (190, 194), (HEAD - 14, HEAD - 11), tint=(0.91, 1.0, 0.23), glow=0.2)
    R.area((400, 200, HEAD - 20), (700, 260), 1.6, SOFT)
    with R.apart():
        for x in (190, 420):   # benches and plinths
            R.span("Wood", (x - 80, x + 80), (232, 278), (38, 46), tint=srgb("#b98654"), bevel=1.5)
            for s in (-62, 62): R.span("Metal", (x + s - 3, x + s + 3), (236, 274), (0, 38), tint=srgb("#1d1e20"))
            R.shoe((x - 40, 252, 46), 20, int(x) // 100, 1.0)
            R.shoe((x - 6, 262, 46), -30, int(x) // 100, 1.0)
    for i in range(9): R.box("Paint", (676 + (i % 3) * 36, 330, 8 + (i // 3) * 15), (34, 24, 14), 0.4, srgb(("#e8ff3a", "#17181a", "#f4f4f0")[(i + i // 3) % 3]))
    R.spots((80, 220, 360, 500, 640, 740), 215, d - 20, z=HEAD - 40, target_z=150, light=140, color=SOFT)
    R.spots((190, 420), 160, 255, z=HEAD - 40, target_z=40, light=170, color=SOFT)
    R.front()
    for i, (x, h) in enumerate(((84, 60), (204, 96), (324, 44), (444, 78), (542, 118))):   # one shoe to a plinth
        R.span("Paint", (x - 30, x + 30), (28, 84), (0, h), tint=srgb(("#e8ff3a", "#f4f4f0", "#17181a", "#f4f4f0", "#ff5a1f")[i]), bevel=0.6)
        R.shoe((x, 54, h + 1.4), (-24, 150, -18, 28, 160)[i], (1, 4, 2, 0, 5)[i], 1.55)
        R.box("Clear", (x, 56, h + 0.7), (50, 40, 1.4), 0)
    poster(R, "poster_run", (736, 784), 60, (110, 190), 0.0)
    for i in range(3):
        R.wire("Paint", [(144 + i * 150, 60, HEAD), (144 + i * 150, 60, 236 + i % 2 * 30)], 0.3, 4, srgb("#d0d0d0"))
        R.shoe((144 + i * 150, 60, 214 + i % 2 * 30), 20 - i * 30, 3 + i * 2, 1.4)
    R.spots((84, 204, 324, 444, 542), 100, 54, z=HEAD - 26, target_z=90, light=230, color=SOFT)


def bank(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "marble", "#d9d5cc", "#8f8a80", size=90, rough=0.08), surface("back", "slats", "#8a6a4a", "#7d5f41", "#2a1e14", 7, 0.4, "zx"), surface("side", "marble", "#dcd8d0", "#97928a", size=120, rough=0.2, plane="yz"), ceil_tint=srgb("#e6e4de"))
    R.span("Gloss", (280, 720), (d - 16, d - 2), (0, 340), tint=srgb("#0c2b3d"), bevel=1)
    for i in range(4): bar(R, (448 + i * 26, d - 17), (226, 306), 12, 24 - i * 7)
    R.text("Emit", "ALDERWAY", (500, d - 18, 176), 38, "GIL_____.TTF", 1.4, tint=(0.95, 1, 0.98), glow=0.3, spacing=1.25)
    for x in (280, 720): R.strip((x, d - 14, 0), (x, d - 14, 340), 1.0, 14, SOFT)
    R.area((500, d - 40, 344), (440, 10), 30, SOFT, (0, 0.5, -1))
    for x0 in (150, 390, 630):   # teller desks
        R.counter((x0, x0 + 220), (d - 150, d - 90), 104, surface("desk", "marble", "#e4e1da", "#a5a097", size=0, rough=0.15, plane="xz"), (1, 1, 1), "Wood", "#6b4a2c")
        R.box("Paint", (x0 + 70, d - 112, 122), (40, 3, 26), 0.6, srgb("#22262a"))
        R.span("Clear", (x0 + 6, x0 + 214), (d - 146, d - 145.4), (106, 180), bevel=0)
        R.tube("Metal", (x0 + 170, d - 118, 104), (x0 + 170, d - 118, 136), 0.8, tint=srgb("#b98a4a"))
        R.lathe("Emit", (x0 + 170, d - 118, 134), [(10, 0), (7, 12)], 18, tint=WARM, glow=0.35)
    for i in range(3):   # cash machines on the left wall
        with R.at((2, 130 + i * 84, 0), 90):
            R.span("Gloss", (-34, 34), (-26, 0), (0, 200), tint=srgb("#0c2b3d"), bevel=2)
            R.quad("Screen", [(-18, -26.4, 118), (18, -26.4, 118), (18, -26.4, 146), (-18, -26.4, 146)], corners(RECT["goods"]["rates"]), glow=0.35)
            R.box("Metal", (0, -28, 100), (40, 12, 4), 1, srgb("#c9ccd0"), roll=-12)
            R.text("Emit", "ATM", (0, -26.4, 168), 20, "GILB____.TTF", 0.6, tint=(0.8, 1, 0.95), glow=0.4)
    R.quad("Cloth", [(420, 170, 0.6), (760, 170, 0.6), (760, 310, 0.6), (420, 310, 0.6)], tint=srgb("#2c4a5a"))
    for x, yaw in ((470, 60), (560, 5), (690, -60)): R.armchair((x, 250 + abs(yaw) * 0.1), 180 + yaw, "#c9b58f")
    R.lathe("Metal", (590, 196, 0), [(0, 0), (16, 0), (2, 2), (2, 40), (34, 41), (34, 43), (0, 43)], 28, tint=srgb("#b08a50"))
    R.plant((905, 330, 0), 30, 240, 14, "#2b2f33")
    R.plant((830, 150, 0), 22, 150, 15, "#d9d2c4")
    for x in range(110, 1000, 130):
        for y in (110, 260):
            R.lathe("Emit", (x, y, HEAD - 1.5), [(0, 0), (9, 0), (9, 1.4)], 18, tint=SOFT, glow=1)
            R.area((x, y, HEAD - 3), (16, 16), 70, SOFT, spread=110)
    R.front()
    for x0, x1 in ((30, 396), (604, 970)):
        R.span("Gloss", (x0, x1), (14, 60), (0, 36), tint=srgb("#20262a"), bevel=1)
        for i in range(int((x1 - x0) / 22)): R.leafy((x0 + 12 + i * 22, 38, 48), 12, i + int(x0), n=30, long=11)
        R.span("Paint", ((x0 + x1) / 2 - 90, (x0 + x1) / 2 + 90), (70, 78), (118, 232), tint=srgb("#0c2b3d"), bevel=1.5)
        R.printed("Screen", RECT["goods"]["rates" if x0 > 500 else "screen_bank"], ((x0 + x1) / 2 - 84, (x0 + x1) / 2 + 84), 69.4, (124, 226), glow=0.34)
        for s in (-60, 60): R.tube("Metal", ((x0 + x1) / 2 + s, 76, 232), ((x0 + x1) / 2 + s, 76, HEAD), 0.5, sides=6, tint=srgb("#c9ccd0"))


def bar(R, at, z, wide, lean):
    """One slanted stroke of the Alderway mark."""
    x, y = at
    v = [(x, y, z[0]), (x + wide, y, z[0]), (x + wide * 0.6 + lean, y, z[1]), (x + lean, y, z[1])]
    R.quad("Emit", v, tint=(0.95, 1, 0.98), glow=0.3)


def noodles(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "tile", "#4a3a30", "#3f3128", "#1d1713", 30, 0.35), surface("back", "slats", "#5a3520", "#4c2c1a", "#1a0e08", 9, 0.5, "xz"), surface("side", "slats", "#5a3520", "#4c2c1a", "#1a0e08", 9, 0.5, "yz"), ceil_tint=srgb("#1a120d"))
    # open kitchen in a frame
    R.span("Paint", (30, 400), (d - 12, d - 2), (98, 268), tint=srgb("#d8d2c4"))
    R.quad(surface("ktile", "grid", "#e9e4d8", "#dfd8c8", "#a39c8c", 14, 0.12, "xz"), [(34, d - 13, 100), (396, d - 13, 100), (396, d - 13, 266), (34, d - 13, 266)])
    for s in ((30, 34), (396, 400)): R.span("Wood", s, (d - 96, d), (98, 272), tint=srgb("#7a4a2a"))
    R.span("Wood", (26, 404), (d - 100, d), (268, 280), tint=srgb("#7a4a2a"))
    for i in range(3):   # stock pots with rising light
        R.tube("Metal", (90 + i * 74, d - 48, 104), (90 + i * 74, d - 48, 150 - i * 7), 27, sides=28, tint=srgb("#c9ccd0"))
        R.ring("Metal", (90 + i * 74, d - 48, 150 - i * 7), 27, 1.2, tint=srgb("#e6e6e6"), sides=28)
    for i in range(7): R.tube("Metal", (300 + i * 13, d - 18, 238), (300 + i * 13, d - 20, 206), 0.6, sides=6, tint=srgb("#d9d9d9")); R.lathe("Metal", (300 + i * 13, d - 20, 196), [(0, 0), (5, 3), (6, 9)], 14, tint=srgb("#d9d9d9"))
    for s in R.shelves((280, 392), d - 14, (112, 180), 2, 26, "Metal", srgb("#c9ccd0"), side=False):
        for i in range(8):
            for k in range(4): R.lathe("Gloss", (s[0] + 8 + i * 13, d - 28, s[3] + k * 4), [(0, 0), (3, 0), (6.2, 6), (5.8, 6), (0, 1.2)], 16, tint=srgb(("#e9e4d8", "#2a4a6a")[i % 2]))
    R.span("Emit", (40, 390), (d - 92, d - 90), (264, 266), tint=WARM, glow=1)
    R.area((215, d - 80, 262), (340, 20), 34, (1.0, 0.8, 0.56), (0, 0.4, -1))
    for i in range(4):   # curtain halves above the pass
        x0 = 34 + i * 91
        r = cell("noren", i, 4)
        R.quad("Goods", [(x0, d - 101, 214), (x0 + 87, d - 101 - (i % 2) * 4, 214), (x0 + 87, d - 101, 268), (x0, d - 101, 268)], corners(r), tint=(1, 1, 1))
    R.counter((24, 420), (d - 160, d - 104), 106, "Wood", srgb("#6b3f24"), "Wood", "#a8703f", over=8)
    for i in range(5):
        x = 70 + i * 74
        R.lathe("Gloss", (x, d - 138, 106), [(0, 0), (5, 0), (10, 9), (9.4, 9), (0, 2)], 20, tint=srgb(("#e9e4d8", "#23344a", "#8c1a16")[i % 3]))
        R.tube("Wood", (x + 22, d - 126, 106), (x + 22, d - 126, 117), 3.4, tint=srgb("#8a5b36"))
        for k in range(6): R.tube("Wood", (x + 22 + math.cos(k) * 1.6, d - 126 + math.sin(k) * 1.6, 110), (x + 22 + math.cos(k) * 4, d - 126 + math.sin(k) * 3, 128), 0.35, sides=5, tint=srgb("#d9b98a"))
        R.stool((x, d - 190), 74, 16, "Wood", srgb("#8a5b36"))
    for i in range(8):   # wooden dish names
        x = 36 + i * 46
        R.quad("Goods", [(x, d - 6 if x > 400 else d - 101.5, 290), (x + 38, d - 101.5, 290), (x + 38, d - 101.5, 384), (x, d - 101.5, 384)], corners(cell("plates", i, 8)))
    for i, (x, y) in enumerate(((70, 190), (170, 175), (270, 190), (370, 175), (450, 240))): R.pendant((x, y), 92 + (i % 2) * 22, 20, "lantern", color=(1.0, 0.20, 0.07), light=7)
    R.area((250, 180, HEAD - 8), (420, 240), 0.9, (1.0, 0.6, 0.34))
    R.front()
    R.span("Wood", (24, 326), (16, 62), (92, 98), tint=srgb("#8a5b36"), bevel=1)
    for i in range(3):   # bowls of noodles on the window shelf
        bowl(R, (76 + i * 100, 38, 98), 15, i)
    for i, x in enumerate((60, 150, 240, 312)): R.pendant((x, 36), 70 + (i % 2) * 26, 17, "lantern", color=(1.0, 0.20, 0.07), light=9)
    for x in (76, 176, 276): R.stool((x, 84), 68, 15, "Wood", srgb("#8a5b36"))
    R.area((176, 40, HEAD - 40), (280, 30), 9, (1.0, 0.72, 0.45), (0, -0.1, -1))


def bowl(R, at, r, i):
    x, y, z = at
    R.lathe("Gloss", at, [(0, 0), (r * 0.45, 0), (r * 0.5, 1.5), (r * 0.92, r * 0.62), (r, r * 0.78), (r * 0.94, r * 0.78), (r * 0.86, r * 0.6)], 28, tint=srgb(("#1f2f45", "#e9e4d8", "#8c1a16")[i % 3]))
    R.lathe("Gloss", (x, y, z + r * 0.56), [(0, 0), (r * 0.88, 0)], 24, tint=srgb("#a8531c"))
    rr = random.Random(i)
    for k in range(26):
        a, q = rr.uniform(0, 6.28), rr.uniform(0, r * 0.6)
        R.wire("Paint", [(x + q * math.cos(a + t) * (1 - t * 0.2), y + q * math.sin(a + t) * 0.95, z + r * 0.6 + 1.6 * math.sin(t * 2 + k)) for t in [j * 0.3 for j in range(7)]], 0.5, 5, srgb("#e9c878"))
    for k in range(3): R.box("Paint", (x + 4 - k * 4, y + r * 0.35, z + r * 0.7), (4, 8, 1.2), 0.4, srgb("#8a4a2c"), yaw=20 * k, roll=20)
    R.ball("Gloss", (x - r * 0.4, y - r * 0.2, z + r * 0.62), r * 0.24, 0.5, tint=srgb("#f7efdc"))
    R.ball("Gloss", (x - r * 0.4, y - r * 0.22, z + r * 0.70), r * 0.11, 0.6, tint=srgb("#f0a01e"))
    for k in range(12): R.box("Paint", (x + rr.uniform(-.6, .6) * r, y + rr.uniform(-.6, .4) * r, z + r * 0.7), (1.6, 0.6, 0.4), 0.1, srgb("#4f8a34"), yaw=rr.uniform(0, 180))


def flowers(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "grid", "#b5aa9a", "#a89c8b", "#6f675b", 30, 0.45), "Paint", "Paint", side_tint=srgb("#dfe3d6"), back_tint=srgb("#c3cdb9"), ceil_tint=srgb("#efeee6"))
    hues = ("#e8455a", "#f4a7c0", "#f4d35e", "#ffffff", "#c05adf", "#ff8a3c", "#7a5ae0", "#f2d6dc")
    for lay in range(3):   # stepped staging along the back
        z, y = 36 + lay * 48, d - 140 + lay * 46
        R.span("Wood", (170 if lay == 0 else 14, w - 14), (y - 4, y + 42), (z - 5, z), tint=srgb("#a8794c"), bevel=0.6)
        for i in range(8):
            x = 40 + i * 58
            if lay == 0 and x < 190: continue
            R.lathe("Metal", (x, y + 18, z), [(0, 0), (11, 0), (14, 26), (13, 26)], 18, tint=srgb(("#b9bcbf", "#5c6b62")[i % 2]))
            R.bouquet((x, y + 18, z + 24), 17, lay * 10 + i, hues[(i * 3 + lay * 2) % 8], 26, 24)
    for s in R.shelves((14, 300), d, (200, 330), 2, 26, tint=srgb("#a8794c"), led=SOFT): R.fill(s, "pots")
    R.text("Emit", "stay wild", (400, d - 3, 270), 46, "FREESCPT.TTF", 1, tint=(1.0, 0.45, 0.62), glow=0.18, curve=0.9, fit=150)
    R.counter((20, 160), (150, 200), 92, "Wood", srgb("#8fa08a"), "Wood", "#c99a68")
    R.lathe("Gloss", (60, 172, 92), [(0, 0), (9, 0), (12, 12), (7, 26), (9, 30)], 20, tint=srgb("#e9e2d2"))
    R.bouquet((60, 172, 118), 18, 77, "#f4a7c0", 26, 26)
    R.tube("Paint", (110, 176, 98), (150, 176, 98), 6, tint=srgb("#c9a06a"))
    with R.apart():
        for i in range(7): R.leafy((60 + i * 66, d - 60 - (i % 3) * 60, HEAD - 60 - (i % 2) * 34), 24, i + 50, n=80, long=12, flat=0.8) or R.wire("Paint", [(60 + i * 66, d - 60 - (i % 3) * 60, HEAD - 50), (60 + i * 66, d - 60 - (i % 3) * 60, HEAD)], 0.4, 4, srgb("#c9b28a"))
    for x in (120, 260, 400): R.pendant((x, 170), 110, 20, "cone", "#c9a06a", SOFT)
    for x in (120, 380): R.panel(x, 90, 150, 30, 6, (1, 0.95, 0.88))
    R.spots((90, 210, 330, 440), 120, d - 60, target_z=120, light=170, color=(1, 0.93, 0.84), body=WHITE)
    R.front()
    for i, (x, y, z, r) in enumerate(((200, 40, 0, 22), (262, 60, 34, 20), (324, 38, 0, 24), (386, 62, 40, 20), (440, 38, 0, 22))):
        if z: R.span("Wood", (x - 24, x + 24), (y - 22, y + 22), (0, z), tint=srgb("#a8794c"), bevel=0.8)
        R.lathe("Metal", (x, y, z), [(0, 0), (r * 0.62, 0), (r * 0.8, 38), (r * 0.76, 38)], 20, tint=srgb(("#b9bcbf", "#5c6b62", "#c46a43")[i % 3]))
        R.bouquet((x, y, z + 36), r * 1.15, 200 + i, hues[(i * 2 + 1) % 8], 46, 34)
    for i in range(6):   # hanging stems
        x = 190 + i * 50
        with R.flat(36):
            R.leafy((x, 40, HEAD - 60 - (i * 31) % 50), 18, i + 90, ("#7a9a6a", "#5a7a4c", "#a8b88a"), 60, 11, 1.4)
            for k in range(8): R.flower(Vector((x + R.rng.uniform(-16, 16), 34 + R.rng.uniform(-10, 10), HEAD - 74 - (i * 31) % 50 + R.rng.uniform(-22, 16))), 3.2, hues[(i + k) % 3], R.rng)


def laundry(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "checker", "#e6ecec", "#5fb6c2", size=30, rough=0.12), surface("back", "grid", "#dff0f2", "#d2e8eb", "#9fc2c8", 15, 0.1, "xz"), "Paint", side_tint=srgb("#e8f3f4"), ceil_tint=srgb("#eef4f4"))
    for row in range(2):
        for i in range(8):
            x, z = 60 + i * 97, 12 + row * 112
            R.span("Metal" if row else "Gloss", (x - 46, x + 46), (d - 86, d - 4), (z, z + 108), tint=srgb("#d5d9db" if row else WHITE), bevel=2)
            R.span("Gloss", (x - 44, x + 44), (d - 88, d - 86), (z + 88, z + 104), tint=srgb("#20424c"), bevel=0.5)
            R.quad("Emit", [(x + 8, d - 88.4, z + 92), (x + 36, d - 88.4, z + 92), (x + 36, d - 88.4, z + 100), (x + 8, d - 88.4, z + 100)], tint=(0.2, 1, 0.75) if (i * 7 + row) % 3 else (1, 0.45, 0.15), glow=0.25)
            for k in range(3): R.tube("Metal", (x - 36 + k * 12, d - 92, z + 96), (x - 36 + k * 12, d - 88, z + 96), 3, tint=srgb("#c9ccd0"))
            R.ring("Chrome", (x, d - 89, z + 47), 31, 4.2, (0, 1, 0), 36)
            R.lathe("Gloss", (x, d - 87, z + 47), [(0, 9), (20, 6), (29, 0)], 30, (0, -1, 0), tint=srgb("#10242b"))
            if (i * 5 + row * 3) % 4:   # washing behind the porthole
                rr = random.Random(i + row * 9)
                for k in range(9):
                    a, q = rr.uniform(0, 6.28), 17 * math.sqrt(rr.random())
                    R.ball("Cloth", (x + q * math.cos(a), d - 92, z + 40 + q * math.sin(a) * 0.8), rr.uniform(5, 9), 0.8, 8, tint=srgb(rr.choice(("#e8455a", "#f4d35e", "#ffffff", "#3a78b5", "#ff8a3c", "#7fb8c8"))))
    R.span("Emit", (10, w - 10), (d - 90, d - 86), (240, 244), tint=(0.55, 0.95, 1.0), glow=0.6)
    R.text("Emit", "wash  dry  fold", (400, d - 3, 276), 60, "BRLNSB.TTF", 1.5, tint=(0.05, 0.55, 0.66), glow=0.12)
    R.text("Emit", "洗  烘  叠", (690, d - 3, 280), 44, "msyhbd.ttc", 1.5, tint=(0.95, 0.30, 0.18), glow=0.16)
    with R.apart():
        for x in (300, 520):   # folding tables
            R.span("Gloss", (x - 90, x + 90), (170, 236), (84, 90), tint=srgb("#ffd34a"), bevel=1.5)
            for s in (-78, 78): R.span("Metal", (x + s - 3, x + s + 3), (176, 230), (0, 84), tint=srgb("#c9ccd0"))
            R.fill((x - 84, x + 40, 178, 90, 30), "cloth", dense=0.8)
        for i in range(3):   # trolleys
            x = 640 + i * 46
            R.ring("Metal", (x, 210, 82), 20, 1, tint=srgb("#d5d9db"), sides=20)
            for k in range(12):
                a = k * math.pi / 6
                R.tube("Metal", (x + 20 * math.cos(a), 210 + 20 * math.sin(a), 82), (x + 15 * math.cos(a), 210 + 15 * math.sin(a), 24), 0.5, sides=5, tint=srgb("#d5d9db"))
            R.tube("Metal", (x, 210, 82), (x, 210, 172), 1, sides=8, tint=srgb("#d5d9db"))
    with R.at((w - 4, 270, 0), -90):   # drinks machine
        R.span("Gloss", (-44, 44), (-70, 0), (0, 190), tint=srgb("#d8342a"), bevel=2)
        R.quad("Emit", [(-36, -70.5, 60), (20, -70.5, 60), (20, -70.5, 176), (-36, -70.5, 176)], tint=(0.9, 0.95, 1), glow=0.12)
        for k in range(4): R.fill((-34, 18, -74, 64 + k * 28, 24), "cans")
    for x in (150, 400, 650):
        for y in (90, 210): R.panel(x, y, 150, 36, 8, COOL)
    R.front()
    for i in range(6):   # row of plastic seats, backs to the street
        x = 246 + i * 60
        hue = srgb(("#0fb5c9", "#ff6a3c", "#ffd34a")[i % 3])
        R.box("Gloss", (x, 62, 44), (46, 42, 4), 2, hue)
        R.box("Gloss", (x, 38, 70), (46, 4, 46), 2, hue, roll=8)
        for s in (-18, 18): R.tube("Metal", (x + s, 50, 0), (x + s, 56, 42), 1.3, sides=8, tint=srgb("#c9ccd0"))
    for i, x in enumerate((600, 672)): R.lathe("Paint", (x, 60, 0), [(0, 0), (20, 0), (25, 44), (23, 44)], 20, tint=srgb(("#ffffff", "#0fb5c9")[i])); R.fill((x - 20, x + 18, 48, 38, 30), "cloth")
    R.plant((740, 56, 0), 16, 110, 4, WHITE)


def showroom(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "concrete", "#33363b", "#282b30", rough=0.08), "Paint", "Paint", side_tint=srgb("#1a1d22"), back_tint=srgb("#15181d"), ceil_tint=srgb("#0d0f12"))
    cyan = (0.42, 0.88, 1.0)
    R.printed("Screen", RECT["goods"]["screen_orbital"], (150, 850), d - 6, (90, 340), glow=0.42)
    for z in (84, 346): R.strip((140, d - 8, z), (860, d - 8, z), 0.9, 14, cyan)
    for i in range(5):   # ribs of light that make the room deeper
        y = 70 + i * 86
        R.wire("Emit", [(6, y, 0), (6, y, HEAD - 8), (w - 6, y, HEAD - 8), (w - 6, y, 0)], 1.1, 6, (0.8, 0.95, 1.0), 0.30)
    with R.apart():
        # the exhibit: a slow gyroscope of light over a round plinth
        c = Vector((500, 250, 176))
        R.lathe("Gloss", (500, 250, 0), [(0, 0), (92, 0), (92, 10), (74, 12), (70, 70), (76, 74), (0, 74)], 56, tint=srgb("#0e1013"))
        R.ring("Emit", (500, 250, 74.5), 66, 1.3, tint=cyan, glow=0.9, sides=64)
        R.ring("Emit", (500, 250, 10), 90, 1.0, tint=cyan, glow=0.6, sides=64)
        for k in range(7):
            a = Vector((math.sin(k * 0.9), math.cos(k * 1.3) * 0.7, math.cos(k * 0.9) + 0.2)).normalized()
            R.ring("Emit", c, 34 + k * 5.5, 0.45, a, tint=cyan, glow=0.20 + 0.05 * (k % 3), sides=64, tubes=5)
        R.ball("Emit", c, 11, tint=(0.8, 0.97, 1.0), glow=0.6)
        for i in range(70):
            a, q = i * 2.399, math.acos(1 - 2 * (i + 0.5) / 70)
            R.ball("Emit", c + Vector((math.sin(q) * math.cos(a), math.sin(q) * math.sin(a), math.cos(q))) * 72, 0.9, sides=5, tint=cyan, glow=0.4)
        R.area(c, (60, 60), 2.2, cyan, (0, -1, 0))
        R.area(c, (60, 60), 2.2, cyan, (0, 0, -1))
        for x, y, k in ((190, 230, 0), (810, 210, 1), (270, 340, 2), (740, 350, 0)):   # machines on plinths
            R.span("Gloss", (x - 48, x + 48), (y - 36, y + 36), (0, 84), tint=srgb("#e6e8ea"), bevel=1.5)
            R.span("Emit", (x - 48.5, x + 48.5), (y - 36.6, y - 36), (78, 80), tint=(1, 1, 1), glow=0.35)
            gadget(R, (x, y, 84), k)
    R.spots((190, 270, 740, 810), 150, 260, z=HEAD - 34, target_z=90, light=300, color=(0.95, 0.98, 1.0), spread=50)
    R.area((500, 220, HEAD - 12), (800, 300), 0.35, (0.7, 0.85, 1.0))
    R.front()
    for i, x in enumerate((110, 330, 552)):
        h = (70, 46, 84)[i]
        R.span("Gloss", (x - 62, x + 62), (18, 88), (0, h), tint=srgb("#e6e8ea"), bevel=1.5)
        R.span("Emit", (x - 62.5, x + 62.5), (17.4, 18), (h - 7, h - 5), tint=cyan, glow=0.5)
        gadget(R, (x, 54, h), (2, 0, 1)[i], 1.35)
    gadget(R, (926, 54, 90), 2, 1.1)
    R.span("Gloss", (882, 970), (20, 86), (0, 90), tint=srgb("#e6e8ea"), bevel=1.5)
    R.spots((110, 330, 552, 926), 104, 52, z=HEAD - 26, target_z=90, light=330, color=(0.95, 0.98, 1.0), spread=55)


def gadget(R, at, kind, k=1.0):
    """0 a four-rotor flyer, 1 a visor on a stand, 2 a robot arm."""
    with R.at(at, 0, scale=k):
        if kind == 0:
            R.ball("Gloss", (0, 0, 17), 12, 0.5, 20, tint=srgb("#f2f4f5"))
            R.ball("Gloss", (0, -10, 15), 4, tint=srgb("#101215"))
            for sx in (-1, 1):
                for sy in (-1, 1):
                    p = Vector((sx * 25, sy * 17, 20))
                    R.wire("Metal", [(sx * 8, sy * 5, 18), p], 1.4, 8, srgb("#3a3f45"))
                    R.ring("Metal", p, 12.5, 0.9, tint=srgb("#24282c"), sides=28)
                    R.tube("Metal", p - Vector((0, 0, 3)), p + Vector((0, 0, 1)), 2.4, tint=srgb("#c9ccd0"))
                    for a in (20, 200): R.box("Paint", p + Vector((math.cos(math.radians(a)) * 6, math.sin(math.radians(a)) * 6, 0.5)), (11, 1.8, 0.4), 0.1, srgb("#4a5056"), yaw=a)
            for s in (-9, 9): R.wire("Metal", [(s, -8, 12), (s * 1.3, -10, 1), (s * 1.3, 10, 1), (s, 8, 12)], 0.6, 6, srgb("#24282c"))
            R.ring("Emit", (0, 0, 17), 12.3, 0.5, tint=(0.42, 0.88, 1.0), glow=0.7)
        elif kind == 1:
            R.lathe("Metal", (0, 0, 0), [(0, 0), (13, 0), (12, 2), (1.6, 3), (1.6, 20), (0, 20)], 24, tint=srgb("#c9ccd0"))
            R.ball("Paint", (0, 2, 32), 13, 1.1, 20, tint=srgb("#d9dcdf"))
            R.lathe("Gloss", (0, 2, 26), [(15.5, 0), (17, 3), (17, 9), (15.5, 12)], 30, tint=srgb("#0c0e11"), arc=180, start=180)
            R.lathe("Emit", (0, 2, 31.4), [(17.2, 0), (17.2, 0.9)], 30, tint=(0.42, 0.88, 1.0), glow=0.8, arc=150, start=195)
            R.lathe("Metal", (0, 2, 30), [(14.2, 0), (14.2, 4)], 30, tint=srgb("#3a3f45"), arc=180)
        else:
            R.lathe("Gloss", (0, 0, 0), [(0, 0), (15, 0), (14, 6), (9, 9), (9, 14), (0, 14)], 28, tint=srgb("#f2f4f5"))
            P = [Vector(p) for p in ((0, 0, 14), (-14, 0, 38), (12, -4, 56), (24, -10, 42))]
            for a, b, r in zip(P, P[1:], (6, 4.6, 3.4)):
                R.tube("Gloss", a, b, r, r * 0.8, 16, tint=srgb("#f2f4f5"))
                R.lathe("Metal", b - Vector((0, r * 1.5, 0)), [(0, 0), (r * 1.3, 0), (r * 1.3, r * 3), (0, r * 3)], 20, (0, 1, 0), tint=srgb("#2a2e33"))
                R.lathe("Emit", b - Vector((0, r * 1.56, 0)), [(r * 0.7, 0), (r * 0.9, 0)], 20, (0, 1, 0), tint=(0.42, 0.88, 1.0), glow=0.8)
            for s in (-2.4, 2.4): R.wire("Metal", [(24 + s * 0.6, -10, 40), (26 + s * 1.6, -11, 34), (26 + s * 0.6, -11, 29)], 0.9, 8, srgb("#2a2e33"))


def hotel(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "marble", "#2c2a28", "#8a6a44", size=80, rough=0.06), surface("back", "slats", "#6b4527", "#5d3b20", "#1c110a", 8, 0.35, "zx"), surface("side", "slats", "#6b4527", "#5d3b20", "#1c110a", 8, 0.35, "zy"), ceil_tint=srgb("#2a211a"))
    brass = srgb("#c9964f")
    R.span("Gloss", (330, 670), (d - 14, d - 2), (0, 330), tint=srgb("#173029"), bevel=1)
    for x in (330, 670): R.span("Metal", (x - 3, x + 3), (d - 18, d - 2), (0, 336), tint=brass)
    R.span("Metal", (327, 673), (d - 18, d - 2), (330, 336), tint=brass)
    for r in range(4):   # key pigeonholes
        for c in range(9):
            x, z = 358 + c * 35.5, 134 + r * 34
            R.span("Wood", (x - 15, x + 15), (d - 20, d - 14), (z, z + 30), tint=srgb("#3a2415"), bevel=0.5)
            R.tube("Metal", (x, d - 24, z + 14), (x, d - 24, z + 4), 0.9, sides=6, tint=brass)
    R.text("Metal", "VESPERINE", (500, d - 16, 290), 30, "PERTIBD.TTF", 2, tint=brass, spacing=1.2)
    R.area((500, d - 60, 330), (320, 12), 40, WARM, (0, 0.7, -1))
    R.counter((330, 670), (d - 150, d - 92), 108, surface("desk", "marble", "#20352e", "#7f9a8c", size=0, rough=0.1, plane="xz"), (1, 1, 1), "Metal", "#c9964f")
    R.span("Emit", (334, 666), (d - 146, d - 145), (12, 15), tint=WARM, glow=0.8)
    with R.apart(), R.flat(d - 122):
        for x in (364, 636):
            R.lathe("Metal", (x, d - 122, 108), [(0, 0), (8, 0), (1.4, 3), (1.4, 26), (0, 26)], 20, tint=brass)
            R.lathe("Emit", (x, d - 122, 132), [(15, 0), (9, 18)], 24, tint=WARM, glow=0.42)
    with R.apart():
        # chandelier of brass rings
        for i, (r, z) in enumerate(((84, 300), (60, 326), (36, 350))):
            with R.flat(230):
                R.ring("Metal", (500, 230, z), r, 2, tint=brass, sides=72)
                R.ring("Emit", (500, 230, z - 2.4), r, 1.3, tint=WARM, glow=0.9, sides=72)
                for k in range(3): R.wire("Metal", [(500 + r * math.cos(k * 2.09 + i), 230 + r * math.sin(k * 2.09 + i), z), (500, 230, HEAD)], 0.4, 5, brass)
        R.area((500, 230, 296), (150, 150), 7, WARM)
        R.quad("Goods", [(110, 130, 0.6), (380, 130, 0.6), (380, 320, 0.6), (110, 320, 0.6)], corners(RECT["goods"]["rug"]))
        R.quad("Goods", [(620, 130, 0.6), (890, 130, 0.6), (890, 320, 0.6), (620, 320, 0.6)], corners(RECT["goods"]["rug"]))
        for cx in (245, 755):
            R.armchair((cx - 78, 235), 90, "#23483f")
            R.armchair((cx + 78, 235), -90, "#23483f")
            R.armchair((cx, 330), 0, "#8a4a2a", 110)
            R.lathe("Metal", (cx, 230, 0), [(0, 0), (22, 0), (3, 3), (3, 42), (34, 43), (34, 46), (0, 46)], 32, tint=brass)
            R.lathe("Gloss", (cx, 230, 46), [(0, 0), (6, 0), (9, 10), (4, 20), (5, 22)], 20, tint=srgb("#e9e2d2"))
            R.bouquet((cx, 230, 64), 11, int(cx), "#f2d6dc", 14, 16)
    for x in (60, 940):
        with R.apart(), R.flat(330):
            R.lathe("Metal", (x, 330, 0), [(0, 0), (16, 0), (1.4, 3), (1.4, 150), (0, 150)], 20, tint=brass)
            R.lathe("Emit", (x, 330, 146), [(24, 0), (17, 34)], 28, tint=WARM, glow=0.38)
        R.area((x, 330, 144), (30, 30), 14, WARM)
        R.plant((x + (70 if x < 500 else -70), d - 50, 0), 24, 210, int(x), "#1d1b19")
    for x in range(110, 960, 156):
        R.lathe("Emit", (x, 120, HEAD - 1.5), [(0, 0), (6, 0), (6, 1.4)], 16, tint=WARM, glow=1)
        R.area((x, 120, HEAD - 3), (12, 12), 90, WARM, spread=80)
        R.area((x, d - 30, HEAD - 3), (12, 12), 120, WARM, (0, 0.12, -1), 60)
    R.front()
    for x0, x1 in ((28, 380), (620, 972)):
        R.span("Gloss", (x0, x1), (16, 62), (0, 44), tint=srgb("#1d1b19"), bevel=1)
        R.span("Metal", (x0, x1), (15, 16), (38, 41), tint=brass)
        for i in range(int((x1 - x0) / 24)): R.leafy((x0 + 14 + i * 24, 38, 58), 15, i + int(x0) + 7, ("#23452a", "#335c33", "#4d7a42"), 36, 14)
        with R.flat(24):
            for i in range(5): R.lathe("Emit", (x0 + 40 + i * 70, 24, 45), [(0, 0), (3.4, 0), (3.4, 8), (0, 8)], 14, tint=WARM, glow=0.5)
        for s in (0.06, 0.94):   # drapes
            X = x0 + (x1 - x0) * s
            v = [(X - 20 + i * 2.5, 78 + 5 * math.sin(i * 1.3), 0) for i in range(17)]
            pts = np.array([(p[0], p[1], z) for z in (0, HEAD) for p in v])
            R.add("Cloth", pts, np.array([(0.8 * math.cos(i * 1.3), -1, 0) for _ in (0, 1) for i in range(17)]), [[i, i + 1, i + 18, i + 17] for i in range(16)], srgb("#5b1f24"))


def lobby(R):
    w, d = R.w, R.d
    stone = surface("back", "marble", "#d6cbb8", "#a08c6e", size=110, rough=0.25, plane="xz")
    R.shell(surface("floor", "marble", "#cfcac0", "#8f887c", size=120, rough=0.05), stone, surface("side", "marble", "#d6cbb8", "#a08c6e", size=110, rough=0.25, plane="yz"), ceil_tint=srgb("#eceae4"))
    with R.flat(d - 1):   # one panel for the shader, on the wall: slats this thin would only show their teeth
        R.span("Emit", (250, 750), (d - 10, d - 8), (120, 380), tint=(1.0, 0.90, 0.74), glow=0.06)   # backlit onyx
        for i in range(26): R.span("Wood", (252 + i * 19.6, 262 + i * 19.6), (d - 26, d - 10), (0, HEAD), tint=srgb("#8a6038"), bevel=0.6)
    for x0 in (40, 850):   # lifts
        for k in range(1 if x0 > 500 else 1):
            R.span("Metal", (x0, x0 + 110), (d - 8, d - 2), (0, 250), tint=srgb("#b9a27c"), bevel=1)
            R.span("Paint", (x0 + 54, x0 + 56), (d - 8.6, d - 8), (4, 244), tint=srgb("#2a2520"))
            R.span("Emit", (x0 + 40, x0 + 70), (d - 9, d - 8), (262, 270), tint=(1, 0.5, 0.2), glow=0.35)
    R.counter((330, 670), (d - 190, d - 120), 108, stone, (1, 1, 1), "Gloss", "#2a2622")
    R.span("Emit", (330, 670), (d - 188, d - 187), (100, 102.5), tint=SOFT, glow=0.9)
    for x in (430, 570): R.box("Paint", (x, d - 146, 124), (44, 3, 28), 0.6, srgb("#1a1c1e"))
    with R.apart():
        for i in range(5):   # speed gates
            for s in (0, 1):
                x = (60 + i * 52) if s == 0 else (w - 60 - i * 52)
                R.span("Metal", (x - 6, x + 6), (d - 250, d - 130), (0, 98), tint=srgb("#c9ccd0"), bevel=1.5)
                R.span("Gloss", (x - 6.4, x + 6.4), (d - 251, d - 129), (98, 101), tint=srgb("#16181a"), bevel=0.8)
                R.span("Emit", (x - 2, x + 2), (d - 251.4, d - 250.6), (80, 92), tint=(0.2, 1.0, 0.6), glow=0.4)
        # a hanging sculpture: a folded ribbon of bronze leaves
        for i in range(120):
            t = i / 119
            p = Vector((500 + 210 * math.cos(t * 7.5) * (0.35 + 0.65 * t), 210 + 60 * math.sin(t * 7.5), 240 + 130 * t + 16 * math.sin(t * 20)))
            R.box("Metal", p, (26, 1, 9), 0.4, srgb(("#c9964f", "#e0b878", "#a87a3c")[i % 3]), yaw=math.degrees(t * 7.5) + 90, roll=30 * math.sin(t * 14))
            if i % 6 == 0: R.wire("Metal", [p, (p.x, p.y, HEAD)], 0.15, 4, srgb("#c9ccd0"))
        for x in (170, 830):
            R.armchair((x - 50, 190), 100, "#3a3d40")
            R.armchair((x + 50, 190), -100, "#3a3d40")
            R.lathe("Gloss", (x, 190, 0), [(0, 0), (26, 0), (30, 38), (0, 38)], 32, tint=srgb("#2a2622"))
    for i in range(6): R.span("Emit", (0, w), (60 + i * 78, 66 + i * 78), (HEAD - 2, HEAD), tint=SOFT, glow=0.42); R.area((w / 2, 63 + i * 78, HEAD - 3), (w - 20, 6), 13, SOFT)
    R.spots((420, 500, 580), 130, 220, z=HEAD - 24, target_z=300, light=200, color=WARM, body=WHITE)
    R.area((500, d - 60, HEAD - 4), (500, 14), 40, WARM, (0, 0.3, -1))
    R.front()
    for x0, x1 in ((30, 360), (640, 970)):
        R.span(stone, (x0, x1), (20, 84), (0, 50), bevel=1.2)
        with R.flat(52):
            for i in range(int((x1 - x0) / 26)): R.leafy((x0 + 16 + i * 26, 52, 68), 18, i + int(x0) + 70, ("#23452a", "#335c33", "#4d7a42"), 44, 15)
            R.tube("Wood", ((x0 + x1) / 2, 54, 50), ((x0 + x1) / 2 + 8, 50, 220), 3.4, 2, 8, tint=srgb("#5b4634"))
            for k in range(5): R.leafy(((x0 + x1) / 2 + 40 * math.cos(k * 1.3), 52 + 16 * math.sin(k * 1.3), 240 + 22 * (k % 3)), 38, k + int(x0) + 300, ("#335c33", "#4d7a42", "#7a9a5a"), 90, 12)


def tea(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "terrazzo", "#f0ece6", "#e9b7c0", "#9fc4d8", rough=0.18), "Paint", "Paint", side_tint=srgb("#dfeef5"), back_tint=srgb("#eef4f6"), ceil_tint=srgb("#fbfaf7"))
    c = (150, d - 5, 250)   # a moon behind the counter
    R.lathe("Emit", c, [(0, 0), (74, 0), (74, 3)], 60, (0, -1, 0), tint=(1.0, 0.90, 0.72), glow=0.055)
    R.ring("Emit", (150, d - 9, 250), 78, 1.4, (0, 1, 0), 64, tint=(0.62, 0.86, 1.0), glow=0.6)
    R.text("Paint", "初雪", (150, d - 9, 232), 52, "STXINGKA.TTF", 1, tint=srgb("#2c4a63"))
    R.printed("Screen", RECT["goods"]["board_tea"], (250, 480), d - 6, (240, 330), glow=0.12, border="#ffffff")
    for s in R.shelves((250, 484), d, (120, 224), 2, 24, "Paint", srgb(WHITE), side=False, led=SOFT): R.fill(s, "jars")
    R.counter((24, 440), (d - 140, d - 84), 106, surface("ct", "grid", "#cfe4ee", "#c2dbe7", "#ffffff", 6, 0.12, "xz"), (1, 1, 1), "Gloss", "#ffffff")
    for i in range(3):   # dispensers
        x = 60 + i * 40
        R.tube("Chrome", (x, d - 104, 106), (x, d - 104, 150), 13, sides=24)
        R.lathe("Metal", (x, d - 104, 150), [(13, 0), (11, 5), (3, 6), (3, 9), (0, 9)], 24, tint=srgb("#d5d7d9"))
        R.tube("Paint", (x, d - 118, 116), (x, d - 124, 116), 1.6, tint=srgb(BLACK))
    for i in range(6): R.lathe("Paint", (200 + i * 11, d - 100, 106), [(0, 0), (3.6, 0), (4.6, 30 + (i % 3) * 8), (0, 30 + (i % 3) * 8)], 14, tint=srgb(("#f2b7c4", "#ffffff", "#9fc4d8")[i % 3]))
    for i in range(6): drink(R, (300 + i * 20, d - 122, 106), 4.6, 14, i)
    for i, (x, y, r) in enumerate(((90, 190, 22), (170, 230, 16), (250, 180, 26), (350, 220, 18), (430, 180, 22))): R.pendant((x, y), 90 + (i * 29) % 50, r, "globe", color=(1.0, 0.95, 0.86), light=4.5)
    for x in (130, 370): R.panel(x, 250, 160, 40, 5, (1, 0.96, 0.92))
    R.area((250, 120, HEAD - 5), (440, 160), 2.2, (1, 0.96, 0.92))
    with R.apart():
        for x, y in ((90, 200), (210, 215)):
            R.lathe("Gloss", (x, y, 0), [(0, 0), (20, 0), (2.4, 2), (2.4, 70), (28, 71), (28, 73), (0, 73)], 30, tint=srgb(WHITE))
            R.stool((x + 42, y + 6), 46, 17, "Cloth", srgb("#f2b7c4"), "#e0c08a")
    R.front()
    R.span("Gloss", (26, 324), (14, 84), (0, 40), tint=srgb("#cfe4ee"), bevel=1.5)
    for i, x in enumerate((66, 132, 198, 270)):
        h = (22, 48, 14, 36)[i]
        R.lathe("Gloss", (x, 50, 40), [(0, 0), (24, 0), (24, h - 1), (23, h), (0, h)], 32, tint=srgb(("#ffffff", "#f2b7c4", "#ffffff", "#9fc4d8")[i]))
        drink(R, (x, 48, 40 + h), 12.5, 40, i)
    for i in range(16):   # paper snow
        x, z = 40 + (i * 71) % 285, 230 + (i * 47) % 170
        for k in range(3): R.box("Emit", (x, 40 + (i % 3) * 12, z), (10 + i % 3 * 3, 0.5, 1.4), 0.1, srgb("#eaf6ff"), glow=0.075, pitch=60 * k + i * 9)
        R.wire("Paint", [(x, 40 + (i % 3) * 12, z), (x, 40 + (i % 3) * 12, HEAD)], 0.1, 3, srgb("#dfe6ea"))
    R.spots((80, 180, 270), 100, 50, z=HEAD - 24, target_z=90, light=110, color=SOFT, body=WHITE)


def drink(R, at, r, h, i):
    """A tall cup with milk tea, pearls, a dome of cream and a straw."""
    x, y, z = at
    t = srgb(("#c79a6b", "#e9b7c0", "#b9cf9a", "#d9b98a", "#c9a7d8", "#e8a05a")[i % 6])
    R.lathe("Gloss", at, [(0, 0), (r * 0.74, 0), (r * 0.78, h * 0.18)], 22, tint=srgb("#2a1712"))
    R.lathe("Gloss", at, [(r * 0.78, h * 0.18), (r * 0.94, h * 0.74)], 22, tint=t)
    R.lathe("Gloss", at, [(r * 0.94, h * 0.74), (r, h * 0.9), (r * 1.05, h * 0.91), (r * 1.05, h * 0.94), (0, h * 0.94)], 22, tint=srgb("#fbf3e4"))
    R.ball("Paint", (x, y, z + h * 0.94), r * 0.8, 0.7, 18, tint=srgb("#fffaf0"))
    R.tube("Paint", (x + r * 0.2, y, z + h * 0.9), (x + r * 0.6, y, z + h * 1.36), r * 0.13, tint=srgb(("#e0788e", "#2c4a63")[i % 2]))
    R.lathe("Paint", at, [(r * 0.86, h * 0.36), (r * 0.935, h * 0.62)], 22, tint=srgb("#ffffff"), arc=110, start=215)


def barber(R):
    w, d = R.w, R.d
    R.shell(surface("floor", "checker", "#e8e2d4", "#1d1d1f", size=30, rough=0.12), "Paint", "Paint", side_tint=srgb("#5b1420"), back_tint=srgb("#5b1420"), ceil_tint=srgb("#e6dfd0"))
    R.quad(surface("dado", "tile", "#f1ece1", "#e6dfd0", "#8d8576", 15, 0.1, "xz"), [(0, d - 0.6, 0), (w, d - 0.6, 0), (w, d - 0.6, 140), (0, d - 0.6, 140)])
    R.span("Wood", (0, w), (d - 5, d), (140, 146), tint=srgb("#3a2012"))
    for i, x in enumerate((120, 330)):
        R.span("Wood", (x - 70, x + 70), (d - 40, d), (84, 90), tint=srgb("#5b3820"), bevel=1)
        R.span("Wood", (x - 62, x + 62), (d - 6, d), (112, 268), tint=srgb("#5b3820"), bevel=1.5)
        R.span("Chrome", (x - 54, x + 54), (d - 7, d - 6), (120, 260), bevel=0)
        for k in range(5):
            for s in (-1, 1):
                p = (x + s * 62, d - 9, 126 + k * 32)
                R.ball("Emit", p, 4, tint=WARM, glow=0.55)
        R.area((x, d - 14, 190), (130, 150), 1.6, WARM, (0, -1, 0))
        R.fill((x - 66, x + 66, d - 36, 90, 26), "bottles", dense=0.8, r=3, t=18, hues=("#d88a1f", "#2f6b6b", "#c9d8d2", "#7a1f1a"))
        with R.apart(): chair(R, (x, d - 120), 14 if i else -10)
    for s in R.shelves((416, 494), d, (150, 300), 4, 26, tint=srgb("#5b3820"), led=WARM): R.fill(s, "bottles" if s[3] < 230 else "cloth", r=3, t=20, hues=("#ffffff", "#e8e2d4"))
    R.text("Emit", "CUTS & SHAVES", (225, d - 3, 300), 34, "ROCKB.TTF", 1.4, tint=(1.0, 0.80, 0.50), glow=0.30, fit=300)
    for x in (120, 330): R.pendant((x, d - 110), 100, 20, "dome", "#1d3a34", SOFT)
    R.pendant((430, 160), 90, 16, "globe", light=6)
    R.panel(250, 120, 260, 30, 5, SOFT)
    R.area((250, 180, HEAD - 5), (420, 240), 1.5, SOFT)
    R.plant((462, d - 60, 0), 16, 140, 23, "#d9d2c4")
    R.front()
    R.span("Wood", (180, 470), (14, 62), (0, 46), tint=srgb("#5b3820"), bevel=1)   # bench with cushion
    R.box("Gloss", (325, 40, 50), (280, 44, 9), 3, srgb("#7a1f28"))
    R.span("Wood", (180, 470), (62, 67), (46, 92), tint=srgb("#5b3820"), bevel=1)
    for i in range(4): R.lathe("Gloss", (206 + i * 16, 40, 55), [(0, 0), (4, 0), (4.4, 14), (2, 18), (2, 22), (0, 22)], 14, tint=srgb(("#2f6b6b", "#d88a1f", "#c9d8d2", "#7a1f1a")[i]))
    R.book_pile((420, 40, 54.5), 5)
    poster(R, "blade_barber", (300, 390), 70, (110, 200), 0.10)
    R.spots((200, 325, 440), 105, 42, z=HEAD - 26, target_z=66, light=120, color=SOFT)
    R.plant((250, 34, HEAD - 130), 11, 52, 31, "#d9b98a")
    R.wire("Paint", [(250, 34, HEAD - 100), (250, 34, HEAD)], 0.3, 4, srgb("#c9b28a"))


def chair(R, at, yaw):
    """Barber's chair: chrome base, buttoned leather."""
    with R.at((*at, 0), yaw):
        red = srgb("#7a1f28")
        R.lathe("Chrome", (0, 0, 0), [(0, 0), (34, 0), (33, 3), (9, 8), (7, 40), (0, 40)], 36)
        R.box("Chrome", (0, 0, 44), (58, 56, 6), 2)
        R.box("Gloss", (0, -2, 53), (54, 54, 13), 5, red)
        R.box("Gloss", (0, 27, 88), (50, 12, 62), 5, red, roll=-10)
        R.box("Gloss", (0, 35, 127), (26, 9, 16), 4, red, roll=-10)
        for s in (-1, 1):
            R.box("Gloss", (s * 32, 0, 74), (9, 44, 6), 2.5, red)
            R.wire("Chrome", [(s * 32, -18, 70), (s * 32, -22, 58), (s * 30, 0, 46)], 1.8, 8)
        R.box("Chrome", (0, -48, 26), (40, 5, 22), 2, roll=30)
        R.wire("Chrome", [(0, -26, 44), (0, -44, 30)], 2.4, 8)


ROOMS = dict(Deli=deli, Pharmacy=pharmacy, Bank=bank, Showroom=showroom, Hotel=hotel, Lobby=lobby, Phones=phones, Sneakers=sneakers, Books=books, Laundry=laundry,
             Coffee=coffee, Pizza=pizza, Noodles=noodles, Flowers=flowers, Tea=tea, Barber=barber)


# ---------------------------------------------------------------------------------------------------- painting
def paint(name, box):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    Soup._fonts.clear()
    scene = bpy.context.scene
    gpu = use_gpu()
    for n, k in (("Paint", dict(rough=0.55)), ("Gloss", dict(rough=0.16, coat=0.5)), ("Metal", dict(rough=0.28, metal=1)), ("Chrome", dict(rough=0.08, metal=1)), ("Goods", dict(rough=0.4, goods="ShopGoods.png")),
                 ("Screen", dict(rough=0.2, goods="ShopGoods.png", emit=6)), ("Emit", dict(emit=20)), ("Cloth", dict(rough=0.95, spec=0.15)), ("Leaf", dict(rough=0.5)), ("Clear", dict(glass=1.45)), ("Wood", dict(rough=0.42, grain=True)),
                 ("Print", dict(rough=0.5, goods="T_ShopSigns.png")), ("PrintLit", dict(rough=0.5, goods="T_ShopSigns.png", emit=6))): tinted(n, **k)
    R = Room(name)
    ROOMS[name](R)
    parts = R.parts + ([R.build("Display")] if R.v else [])
    for ob, slots in zip(parts, R.slot_lists + [R.slots]):
        for s in slots: ob.data.materials.append(bpy.data.materials[s])
    for at, size, light, color, aim, spread in R.lamps:
        d = bpy.data.lights.new("L", "AREA")
        d.shape, d.size, d.size_y = "RECTANGLE", *size
        d.energy, d.color, d.spread = light * math.pi * size[0] * size[1], color, math.radians(spread)
        ob = bpy.data.objects.new("L", d)
        ob.location, ob.rotation_euler = at, Vector(aim).to_track_quat("-Z", "Y").to_euler()
        ob.visible_camera = False
        scene.collection.objects.link(ob)
    world = scene.world = bpy.data.worlds.new("W")
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.10, 0.12, 0.15, 1)   # the street outside
    cam = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    w = R.w
    cam.location, cam.rotation_euler = (w / 2, -EYE, EYE_Z), (math.pi / 2, 0, 0)
    c = cam.data
    c.sensor_fit, c.sensor_width, c.lens = "HORIZONTAL", 36, 36 * EYE / w
    c.shift_y = (HEAD / 2 - EYE_Z) / w
    c.clip_start, c.clip_end = EYE + 0.5, 5000
    r = scene.render
    r.film_transparent = False
    scene.cycles.use_adaptive_sampling, scene.cycles.adaptive_threshold = True, 0.02
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces, scene.cycles.glossy_bounces, scene.cycles.transparent_max_bounces = 8, 4, 4, 12
    scene.cycles.sample_clamp_indirect = 6
    scene.view_settings.view_transform = "Raw"
    out = {}
    old = os.path.join(WORK, "room_%s%s.npz" % (name, "_quick" if QUICK else ""))
    if BACK: out.update({("full", k): np.load(old)["full_" + k].astype(np.float32) for k in ("color", "depth", "thick", "card")})
    if SOLID: out.update({(kind, "color"): np.load(old)[kind + "_color"].astype(np.float32) for kind in ("full", "back")})
    for kind in ("back",) if BACK else ("full", "back"):
        for ob in parts[1:]: ob.hide_render = kind == "back"
        W, H = box[kind][2:]
        for what in (() if SOLID else ("color",)) + ("depth", "thick") + (("card",) if kind == "full" else ()):
            r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 50 if QUICK else 100
            override = None
            if what != "color": override = bpy.data.materials.get(what) or depth_material(what)
            next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = 0 if override else 1
            bpy.context.view_layer.material_override = override
            scene.cycles.samples = 64 if what == "card" else 1 if override else (32 if QUICK else 220)
            scene.cycles.use_denoising = not override
            scene.cycles.use_adaptive_sampling = not override
            scene.cycles.filter_width = 1.5 if what == "card" else 0.02 if override else 1.2   # the outline of a cut-out is wanted smooth
            r.image_settings.file_format, r.image_settings.color_depth, r.image_settings.color_mode = "OPEN_EXR", "32", "RGB"
            path = os.path.join(WORK, "room_tmp_%s.exr" % name)
            r.filepath = path
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(path)
            im.colorspace_settings.name = "Non-Color"
            a = np.empty(len(im.pixels), np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
            bpy.data.images.remove(im)
            os.remove(path)
            out[kind, what] = a[..., 0].copy() if override else a * GAIN[name]
        out[kind, "thick"] = np.where(out[kind, "thick"] > 0, np.maximum(out[kind, "thick"] - out[kind, "depth"], 0), 0)
        if SOLID:   # the same set must stand there as when it was painted
            was = np.load(old)[kind + "_depth"].astype(np.float32)
            print("HV %s %s: %.2f %% of the depth has moved" % (name, kind, 100 * (np.abs(was - out[kind, "depth"]) * FAR > 2).mean()))
    np.savez_compressed(os.path.join(WORK, "room_%s%s.npz" % (name, "_quick" if QUICK else "")), **{"%s_%s" % k: v.astype(np.float16) for k, v in out.items()})
    save_png(np.clip(np.sqrt(np.clip(out["full", "color"], 0, None) / RANGE), 0, 1), os.path.join(WORK, "room_%s_raw.png" % name))
    c = out["full", "color"]
    save_png(np.clip(c / (1 + c * 0.35), 0, 1) ** (1 / 2.2), os.path.join(WORK, "look_%s.png" % name))
    save_png(np.repeat(np.clip(out["full", "depth"], 0, 1)[..., None], 3, 2), os.path.join(WORK, "deep_%s.png" % name))
    print("HV room %s on %s: %d faces, mean light %.2f" % (name, gpu, sum(len(o.data.polygons) for o in parts), out["full", "color"].mean()))


def depth_material(what="depth"):
    """Distance behind the glass as a colour. thick: the same for the back of the first thing met, nothing where that thing is only a sheet. card: 1 on a cut-out."""
    m = bpy.data.materials.new(what)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    geo, sep, mul, em, o, card, two, gap, own = (t.nodes.new(k) for k in ("ShaderNodeNewGeometry", "ShaderNodeSeparateXYZ", "ShaderNodeMath", "ShaderNodeEmission", "ShaderNodeOutputMaterial",
                                                                          "ShaderNodeUVMap", "ShaderNodeSeparateXYZ", "ShaderNodeMath", "ShaderNodeMath"))
    mul.operation, gap.operation, own.operation = "DIVIDE", "SUBTRACT", "MULTIPLY_ADD"
    mul.inputs[1].default_value = FAR
    card.uv_map = "Extra"
    t.links.new(geo.outputs["Position"], sep.inputs[0])
    t.links.new(sep.outputs[1], mul.inputs[0])
    t.links.new(card.outputs[0], two.inputs[0])
    t.links.new(two.outputs[0], gap.inputs[0])
    t.links.new(mul.outputs[0], gap.inputs[1])
    for k, pin in enumerate((gap.outputs[0], two.outputs[1], mul.outputs[0])): t.links.new(pin, own.inputs[k])   # where it is, or for a cut-out where it pretends to be
    t.links.new(own.outputs[0], em.inputs[0])
    if what == "card": t.links.new(two.outputs[1], em.inputs[0])
    if what in ("depth", "card"):
        t.links.new(em.outputs[0], o.inputs[0])
        return m
    # Fronts let the ray through; the first back it meets ends it. Two fronts in a row: something else began before this one ended.
    way, first, pick, clear, ends = (t.nodes.new(k) for k in ("ShaderNodeLightPath", "ShaderNodeMath", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeMath"))
    ends.operation = "MAXIMUM"   # a cut-out has no inside
    first.operation = "LESS_THAN"
    first.inputs[1].default_value = 1.5
    t.links.new(next(k for k in way.outputs if k.identifier == "Transparent Depth"), first.inputs[0])
    t.links.new(first.outputs[0], em.inputs[1])
    t.links.new(geo.outputs["Backfacing"], ends.inputs[0])
    t.links.new(two.outputs[1], ends.inputs[1])
    t.links.new(ends.outputs[0], pick.inputs[0])
    t.links.new(clear.outputs[0], pick.inputs[1])
    t.links.new(em.outputs[0], pick.inputs[2])
    t.links.new(pick.outputs[0], o.inputs[0])
    return m


def save_png(a, path, depth="8"):
    """a: rows from the top, 0..1, grey or RGB; written as it is."""
    a = np.asarray(a, np.float32)
    if a.ndim == 2: a = np.repeat(a[..., None], 3, 2)
    im = bpy.data.images.new("out", a.shape[1], a.shape[0], alpha=False, float_buffer=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.concatenate([a, np.ones((*a.shape[:2], 1), np.float32)], 2)[::-1].ravel())
    im.filepath_raw, im.file_format = path, "PNG"
    im.save()
    bpy.data.images.remove(im)


def write_png(a, path, kind):
    """a: rows from the top, as it goes into the file. kind 0: grey, 16 bits; 6: RGB with alpha, 8 bits, the alpha left alone."""
    rows = a.astype(">u2" if kind == 0 else np.uint8)
    rows = rows.reshape(len(rows), -1)
    if kind == 6: rows = np.concatenate([rows[:, :4], rows[:, 4:] - rows[:, :-4]], 1)   # differences to the left pack better
    rows = b"".join((b"\1" if kind == 6 else b"\0") + r.tobytes() for r in rows)
    chunk = lambda name, data: struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", a.shape[1], a.shape[0], 16 if kind == 0 else 8, kind, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


def near(a, r, pick):
    """Smallest (np.minimum) or largest value within r pixels."""
    for axis in (0, 1):
        b = a
        for i in range(1, r + 1):
            for way in (-i, i):
                c = np.roll(a, way, axis)
                edge = [slice(None)] * 2
                edge[axis] = slice(0, way) if way > 0 else slice(way, None)
                c[tuple(edge)] = a[tuple(edge)]
                b = pick(b, c)
        a = b
    return a


def closed(thick, depth, planes=()):
    """Thickness without the specks (a box standing on the floor ends exactly where the floor begins) and without the seams of lights and trims.
    Cut-outs keep theirs, which is none: that is how the shader tells them from a wall that happens to pass there."""
    card = np.zeros(thick.shape, bool)
    for y in planes: card |= (np.abs(depth * FAR - y) < 0.4) & (thick * FAR < 0.5)
    for _ in range(3):
        best = thick
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            t, d = np.roll(thick, (dy, dx), (0, 1)), np.roll(depth, (dy, dx), (0, 1))
            best = np.where(np.abs(d - depth) * FAR < 10, np.maximum(best, t), best)
        thick = np.where(card, thick, best)
    return thick


def settle(color, depth, seen, spare=None, slope=10.0):
    """Every pixel gets the colour of the thing the shader will find there. The painting blends colours along an outline over a pixel or two and
    the depth picture is coarser: untreated, a faint outline of every lamp and leaf stays behind on the wall when one walks past.
    depth: of the painting, seen: as the shader reads it, both in cm; spare: colour and depth of the picture without the loose things."""
    strange = np.abs(depth - seen) > slope
    behind = seen - near(depth, 2, np.minimum) > slope * 2.2
    before = near(depth, 1, np.maximum) - seen > slope * 2.2
    good = ~(strange | behind | before)
    out = color.copy()
    for _ in range(5):
        total, weight = np.zeros_like(out), np.zeros(good.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            g = np.roll(good, (dy, dx), (0, 1)) & (np.abs(np.roll(seen, (dy, dx), (0, 1)) - seen) < slope * 1.5)
            total += np.roll(out, (dy, dx), (0, 1)) * g[..., None]
            weight += g
        new = ~good & (weight > 0)
        out[new] = total[new] / weight[new][:, None]
        good |= new
    if spare is not None:
        c, d = (np.repeat(np.repeat(k, 2, 0), 2, 1)[:color.shape[0], :color.shape[1]] for k in spare)
        fits = ~good & (np.abs(d - seen) < slope * 2)
        out[fits] = c[fits]
    return out


def pack(layout):
    """Everything painted so far into the two atlas pictures. The gaps repeat the edges."""
    W, H, gap = 8192, 4096, 8
    color, depth, missing = np.zeros((H, W, 4), np.float32), np.ones((H // 2, W // 2), np.float32), []
    for name, box in layout.items():
        path = os.path.join(WORK, "room_%s.npz" % name)
        if not os.path.exists(path):
            missing.append(name)
            continue
        data = np.load(path)
        get = lambda kind, what: data["%s_%s" % (kind, what)].astype(np.float32)[:box[kind][3], :box[kind][2]]
        for kind, (x, y, w, h) in box.items():
            code = lambda k: np.sqrt(np.clip(get(k, "color"), 0, RANGE) / RANGE)
            pad = lambda a: np.pad(a, ((gap, gap), (gap, gap)) + ((0, 0),) * (a.ndim - 2), "edge")
            d, thick = pad(get(kind, "depth")), pad(closed(get(kind, "thick"), get(kind, "depth"), PLANES.get(name, ())))
            ph, pw = d.shape[0] // 2 * 2, d.shape[1] // 2 * 2
            cut = lambda a: a[:ph:2, :pw:2]   # no averaging: a depth between two things is a thing that is not there
            seen = np.repeat(np.repeat(cut(d), 2, 0), 2, 1)[gap:gap + h, gap:gap + w]
            full, seen, card = get(kind, "depth"), seen * FAR, np.zeros((h, w), np.float32)
            if kind == "full" and PLANES.get(name):
                # A cut-out has its fine outline in the alpha channel. Its own colour goes to the end of that and no further.
                card = np.clip(get(kind, "card"), 0, 1)
                reach = near(np.where((card > 0.5) & (np.abs(full - seen / FAR) * FAR < 0.6), full, 9.0), 3, np.minimum)
                seen = np.where(reach < 8, np.where(card > 0.02, reach, full) * FAR, seen)
            a = settle(code(kind), full * FAR, seen, (code("back"), get("back", "depth") * FAR) if kind == "full" else None, 10.0 if kind == "full" else 20.0)
            color[y - gap:y + h + gap, x - gap:x + w + gap] = pad(np.concatenate([a, 0.1 + 0.9 * card[..., None]], 2))   # never 0: the import would repaint such pixels
            far = np.round(np.clip(cut(d), 0, 1) * 4095)
            fat = np.round(np.sqrt(np.clip((cut(thick) * FAR - 2.5) / 87.5, 0, 1)) * 15)
            depth[(y - gap) // 2:(y - gap) // 2 + far.shape[0], (x - gap) // 2:(x - gap) // 2 + far.shape[1]] = (far * 16 + fat) / 65535
    write_png(np.clip(color, 0, 1) * 255 + 0.5, os.path.join(ART, "T_ShopRooms.png"), 6)
    write_png(np.clip(depth, 0, 1) * 65535 + 0.5, os.path.join(ART, "T_ShopRooms_D.png"), 0)   # sixteen bits: eight would make steps of 2.4 cm
    print("HV atlas saved" + (", still missing " + " ".join(missing) if missing else ""))


layout = atlas_layout()
failed = []
for name in ONLY:
    try:
        paint(name, layout[name])
    except Exception:
        failed.append(name)
        print("HV FAILED %s\n%s" % (name, traceback.format_exc()), flush=True)
if not QUICK:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pack(layout)
if failed: raise SystemExit("HV rooms that failed: " + " ".join(failed))
