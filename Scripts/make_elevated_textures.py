"""Paints the signs, screens and maps of the elevated railway into SourceArt/City/Elevated/Textures (plain Python with Pillow).

  python Scripts/make_elevated_textures.py

T_El_Print     2048 atlas; atlas.json tells blender_build_elevated.py where each cell sits.
  The top 800 pixels hold four rows of 200: one per station (K avenue line south / north, V crosstown line west / east). The mesh always uses row 0,
  M_El_Print moves the picture down to the row of the station it stands at. The two train rows below work alike (K or V).
  Frames and cars are numbered: the plates tag / tagV and no0 / no1 end in two blanks, over which the mesh lays a figure cut from the strips fig0..fig3; M_El_Print slides them to the right figure.
All names, lines and brands are invented.
"""
import json
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "SourceArt", "City", "Elevated", "Textures")
N = 2048
art = Image.new("RGB", (N, N), (12, 13, 14))
d = ImageDraw.Draw(art)
cells = {}
rnd = random.Random(8)
TEAL, VIOLET, WHITE, INK, YELLOW = (0, 138, 140), (122, 62, 158), (238, 238, 232), (17, 18, 20), (238, 178, 24)


def font(size, face="arialbd.ttf"): return ImageFont.truetype("C:/Windows/Fonts/" + face, size)


def cell(name, x, y, w, h, fill=None):
    cells[name] = [x, y, w, h]
    if fill: d.rectangle((x, y, x + w - 1, y + h - 1), fill=fill)
    return x, y, w, h


def bullet(cx, cy, r, letter, color, ink=(255, 255, 255)):
    d.polygon([(cx - r, cy), (cx, cy - r), (cx + r, cy), (cx, cy + r)], fill=color)
    d.text((cx, cy), letter, ink, font(int(r * 0.95)), "mm")


def lift_icon(x, y, s, ink=WHITE):
    d.rounded_rectangle((x, y, x + s, y + s), s // 9, outline=ink, width=max(2, s // 18))
    m = x + s * 0.5
    for t in (0.30, 0.70):
        c = x + s * t
        d.ellipse((c - s * .055, y + s * .36, c + s * .055, y + s * .47), fill=ink)
        d.rounded_rectangle((c - s * .085, y + s * .49, c + s * .085, y + s * .72), int(s * .03), fill=ink)
        d.rectangle((c - s * .05, y + s * .70, c + s * .05, y + s * .90), fill=ink)
    d.polygon([(m - s * .16, y + s * .27), (m - s * .07, y + s * .10), (m + s * .02, y + s * .27)], fill=ink)
    d.polygon([(m + s * .00, y + s * .11), (m + s * .09, y + s * .28), (m + s * .18, y + s * .11)], fill=ink)


def arrow(x, y, s, way, ink=WHITE):
    q = {"r": [(0, .36), (.5, .36), (.5, .1), (1, .5), (.5, .9), (.5, .64), (0, .64)]}["r"]
    q = [(1 - a, b) if way == "l" else (b, 1 - a) if way == "u" else (a, b) for a, b in q]
    d.polygon([(x + a * s, y + b * s) for a, b in q], fill=ink)


STOPS = [("Harbor Point", "K", TEAL, ("Northbank", "Midtown Loop"), "14 min"), ("Foundry Street", "K", TEAL, ("Harbor Point", "Northbank"), "9 min"),
         ("West Basin", "V", VIOLET, ("Garden Terminal", "Midtown Loop"), "12 min"), ("Garden Terminal", "V", VIOLET, ("West Basin", "Kite Hill"), "8 min")]
for i, (name, line, tone, away, late) in enumerate(STOPS):
    y = 200 * i
    x, _, w, h = cell("name" if i == 0 else "name%d" % i, 0, y, 1360, 192, INK)
    d.rectangle((x, y + 14, x + w, y + 20), fill=WHITE)
    d.text((x + 48, y + 112), name, WHITE, font(112), "lm")
    bullet(x + w - 100, y + 110, 66, line, tone)
    # Departures: two rows on a dark screen
    x, _, w, h = cell("due" if i == 0 else "due%d" % i, 1368, y, 676, 192, (6, 10, 20))
    for r, (to, when) in enumerate(((away[0], "%d min" % (2 + i)), (away[1], late))):
        t = y + 52 + 88 * r
        if r: d.line((x + 16, y + 96, x + w - 16, y + 96), fill=(40, 52, 76), width=2)
        bullet(x + 50, t, 34, line, tone)
        d.text((x + 100, t), to, (236, 240, 246), font(50, "bahnschrift.ttf"), "lm")
        d.text((x + w - 24, t), when, (255, 190, 70), font(50, "bahnschrift.ttf"), "rm")

for i, (line, tone, front, side) in enumerate((("K", TEAL, "AVENUE LOCAL", "Harbor Point \u2013 Northbank"), ("V", VIOLET, "CROSSTOWN", "West Basin \u2013 Garden Terminal"))):
    y = 804 + 140 * i
    x, _, w, h = cell("front" if i == 0 else "front1", 0, y, 860, 132, (5, 5, 6))
    bullet(x + 74, y + 66, 58, line, tone)
    d.text((x + 160, y + 68), front, (255, 214, 140), font(88, "bahnschrift.ttf"), "lm")
    x, _, w, h = cell("side" if i == 0 else "side1", 868, y, 1176, 132, (5, 5, 6))
    bullet(x + 74, y + 66, 56, line, tone)
    d.text((x + 158, y + 68), side, (255, 214, 140), font(72, "bahnschrift.ttf"), "lm")

# ---- everything that is the same everywhere
y0 = 1092
x, y, w, h = cell("map", 0, y0, 560, 800, (176, 205, 222))
land = [(150, 60), (330, 40), (430, 150), (420, 420), (380, 640), (290, 790), (200, 760), (120, 560), (90, 300)]
d.polygon([(x + a, y + b) for a, b in land], fill=(238, 236, 226))
d.polygon([(x + 470, y + 60), (x + 560, y + 60), (x + 560, y + 800), (x + 440, y + 800), (x + 500, y + 420)], fill=(238, 236, 226))
for i in range(14):
    d.line((x + 110 + i * 24, y + 70 + (i % 3) * 14, x + 150 + i * 17, y + 720), fill=(222, 219, 208), width=1)
for i in range(22):
    d.line((x + 105, y + 110 + i * 29, x + 425, y + 96 + i * 29), fill=(222, 219, 208), width=1)
d.rectangle((x + 235, y + 180, x + 300, y + 330), fill=(172, 208, 150))
routes = [((214, 58, 44), [(180, 70), (180, 300), (230, 360), (230, 740)]), (TEAL, [(330, 60), (330, 420), (300, 470), (270, 760)]), (VIOLET, [(100, 420), (400, 400), (540, 360)]),
          ((238, 150, 30), [(130, 200), (390, 190), (400, 120)]), ((46, 104, 190), [(210, 80), (215, 560), (360, 600), (540, 640)])]
for tone, pts in routes:
    q = [(x + a, y + b) for a, b in pts]
    d.line(q, fill=tone, width=9, joint="curve")
    for (a, b), (c, e) in zip(q, q[1:]):
        n = max(1, int(((c - a) ** 2 + (e - b) ** 2) ** 0.5 / 46))
        for j in range(n):
            px, py = a + (c - a) * j / n, b + (e - b) * j / n
            d.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(255, 255, 255), outline=(30, 30, 30), width=2)
            if j % 2: d.line((px + 9, py - 1, px + 9 + rnd.randint(16, 40), py - 1), fill=(90, 90, 90), width=2)
d.rectangle((x, y, x + w, y + 58), fill=INK)
d.text((x + 20, y + 30), "City Transit Map", WHITE, font(34), "lm")
bullet(x + 484, y + 29, 22, "K", TEAL)
bullet(x + 530, y + 29, 22, "V", VIOLET)

x, y, w, h = cell("strip", 568, y0, 900, 130, (244, 243, 238))
d.line((x + 62, y + 78, x + w - 62, y + 78), fill=TEAL, width=12)
for i, s in enumerate(("Harbor Pt", "Dock St", "Ledger Sq", "Midtown", "Museum", "Foundry St", "Park N", "Northbank")):
    px = x + 62 + i * (w - 124) / 7
    d.ellipse((px - 11, y + 67, px + 11, y + 89), fill=(255, 255, 255), outline=INK, width=4)
    d.text((px, y + 40), s, INK, font(19), "mm")
bullet(x + 62, y + 78, 24, "K", TEAL)

x, y, w, h = cell("lift", 1476, y0, 568, 130, INK)
d.rectangle((x, y + 8, x + w, y + 12), fill=WHITE)
lift_icon(x + 20, y + 24, 92)
d.text((x + 136, y + 72), "Elevator", WHITE, font(64), "lm")
arrow(x + w - 100, y + 34, 74, "r")
x, y, w, h = cell("exit", 568, y0 + 138, 620, 130, INK)
d.rectangle((x, y + 8, x + w, y + 12), fill=WHITE)
d.text((x + 24, y + 72), "Exit", (255, 90, 70), font(72), "lm")
lift_icon(x + 196, y + 26, 88)
d.text((x + 308, y + 72), "to street", WHITE, font(56), "lm")
x, y, w, h = cell("station", 1196, y0 + 138, 640, 130, INK)
d.rectangle((x, y + 8, x + w, y + 12), fill=WHITE)
lift_icon(x + 20, y + 24, 92)
d.text((x + 134, y + 72), "Trains", WHITE, font(66), "lm")
bullet(x + 446, y + 72, 44, "K", TEAL)
bullet(x + 556, y + 72, 44, "V", VIOLET)
x, y, w, h = cell("icon", 1844, y0 + 138, 200, 200, (22, 70, 150))
lift_icon(x + 26, y + 26, 148)

x, y, w, h = cell("chevron", 568, y0 + 276, 640, 80, YELLOW)
band = Image.new("RGB", (w, h), YELLOW)
for i in range(-2, 10):
    ImageDraw.Draw(band).polygon([(i * 80, 80), (i * 80 + 40, 80), (i * 80 + 120, 0), (i * 80 + 80, 0)], fill=(20, 20, 21))
art.paste(band, (x, y))
x, y, w, h = cell("behind", 1216, y0 + 276, 620, 80, YELLOW)
d.text((x + w / 2, y + 42), "STAND BEHIND THE YELLOW LINE", INK, font(36, "ARIALNB.TTF"), "mm")

x, y, w, h = cell("no_track", 568, y0 + 364, 300, 300, WHITE)
d.rectangle((x, y, x + w, y + 88), fill=(196, 26, 28))
d.text((x + w / 2, y + 45), "DANGER", WHITE, font(62), "mm")
for i, s in enumerate(("Do not enter", "or cross the", "tracks")): d.text((x + w / 2, y + 128 + 58 * i), s, INK, font(44), "mm")
x, y, w, h = cell("volts", 876, y0 + 364, 220, 170, YELLOW)
for i, s in enumerate(("DANGER", "HIGH", "VOLTAGE")): d.text((x + w / 2, y + 36 + 49 * i), s, INK, font(42, "ARIALNB.TTF"), "mm")
FIGURE = (28, 40)                    # one figure of a number
figures = {}
for name, at, letter in (("tag", (876, y0 + 542), "K"), ("tagV", (568, y0 + 674), "V")):      # the frames of both lines
    x, y, w, h = cell(name, *at, 220, 122, (226, 224, 214))
    d.text((x + w / 2, y + 34), "BENT", INK, font(34), "mm")
    d.text((x + 48, y + 84), letter, INK, font(48), "mm")
    d.text((x + 104, y + 84), "2", INK, font(48), "mm")
figures["tag"] = dict(fig0=(118, 64), fig1=(146, 64))
for i, (at, back, ink) in enumerate((((796, y0 + 674), (226, 224, 214), INK), ((796, y0 + 717), (226, 224, 214), INK), ((796, y0 + 760), (12, 12, 13), (222, 224, 226)), ((1104, y0 + 765), (12, 12, 13), (222, 224, 226)))):
    d.rectangle((at[0] - 1, at[1] - 1, at[0] + 10 * FIGURE[0], at[1] + FIGURE[1]), fill=back)
    cells["fig%d" % i] = [*at, *FIGURE]
    for n in range(10): d.text((at[0] + FIGURE[0] * (n + 0.5), at[1] + 20), str(n), ink, font(48), "mm")

x, y, w, h = cell("notice", 1104, y0 + 364, 270, 400, (244, 243, 238))
d.rectangle((x, y, x + w, y + 86), fill=(24, 26, 30))
d.text((x + 18, y + 44), "Weekend", WHITE, font(40), "lm")
bullet(x + 226, y + 44, 30, "K", TEAL)
for i, s in enumerate(("Trains run", "every 12 min", "Sat and Sun")): d.text((x + 18, y + 120 + 38 * i), s, INK, font(30), "lm")
for i in range(8): d.line((x + 18, y + 250 + 17 * i, x + 18 + rnd.randint(130, 230), y + 250 + 17 * i), fill=(110, 110, 110), width=4)
x, y, w, h = cell("help", 1382, y0 + 364, 180, 400, (16, 60, 140))
d.text((x + w / 2, y + 44), "HELP", WHITE, font(52), "mm")
d.text((x + w / 2, y + 92), "Information", WHITE, font(28), "mm")
for i, tone in enumerate(((206, 30, 30), (30, 140, 66))):
    d.ellipse((x + 58, y + 270 + i * 66 - 22, x + 122, y + 270 + i * 66 + 34), fill=tone, outline=(215, 218, 222), width=6)
for a in range(8):
    for b in range(6): d.ellipse((x + 42 + a * 13, y + 142 + b * 13, x + 48 + a * 13, y + 148 + b * 13), fill=(8, 22, 50))
x, y, w, h = cell("ticket", 1570, y0 + 364, 260, 400, (12, 40, 60))
d.text((x + 16, y + 34), "Tickets", WHITE, font(38), "lm")
for i, (s, tone) in enumerate((("Single ride", (0, 138, 140)), ("Day pass", (24, 110, 180)), ("7 days", (24, 110, 180)), ("Top up", (222, 120, 30)))):
    d.rounded_rectangle((x + 16, y + 74 + i * 66, x + w - 16, y + 128 + i * 66), 8, fill=tone)
    d.text((x + 34, y + 101 + i * 66), s, WHITE, font(28), "lm")
d.text((x + w / 2, y + 368), "Touch to begin", (190, 210, 225), font(24), "mm")
for i, (s, tone) in enumerate((("Trash", (40, 42, 44)), ("Paper", (30, 96, 60)), ("Cans + bottles", (28, 74, 140)))):
    x, y, w, h = cell("bin%d" % i, 1838, y0 + 364 + 66 * i, 206, 58, tone)
    d.text((x + w / 2, y + 29), s, WHITE, font(28), "mm")
x, y, w, h = cell("lean", 1838, y0 + 564, 206, 58, (246, 246, 244))
d.rectangle((x, y, x + 50, y + 58), fill=(200, 28, 28))
d.text((x + 128, y + 29), "Do not lean", (30, 30, 30), font(24), "mm")
for i, s in enumerate(("41", "46")):
    x, y, w, h = cell("no%d" % i, 1838, y0 + 630 + 70 * i, 206, 62, (12, 12, 13))
    for j, c in enumerate(s): d.text((x + 61 + 28 * j, y + 32), c, (222, 224, 226), font(48), "mm")
    figures["no%d" % i] = dict(fig2=(103, 12), fig3=(131, 12))
for i, (s, back, ink, sub) in enumerate((("KOLDA", (196, 30, 34), WHITE, "ice cold"), ("ORBIT", (28, 34, 70), (255, 214, 90), "watches since 1931"), ("halvo", (255, 96, 36), WHITE, "ride the last mile"), ("LUMEN", (240, 236, 224), INK, "the light issue"))):
    x, y, w, h = cell("ad%d" % i, 0 + i * 330, 1900, 322, 110, back)
    d.text((x + 20, y + 44), s, ink, font(52), "lm")
    d.text((x + 20, y + 86), sub, ink, font(20, "arial.ttf"), "lm")
    c = (x + 262, y + 55)
    d.ellipse((c[0] - 40, c[1] - 40, c[0] + 40, c[1] + 40), outline=ink, width=8)
    d.ellipse((c[0] - 14, c[1] - 14, c[0] + 14, c[1] + 14), fill=ink)
x, y, w, h = cell("doors", 1330, 1900, 500, 110, WHITE)
d.text((x + 16, y + 34), "Tap on, tap off", INK, font(40), "lm")
d.text((x + 16, y + 80), "Keep clear of the closing doors", (170, 30, 30), font(28), "lm")
cell("white", 1980, 1950, 64, 64, (255, 255, 255))
cell("black", 1900, 1950, 64, 64, (0, 0, 0))

# Light, bleached and unevenly dusty like everything outdoors
soft = np.asarray(Image.fromarray((np.random.default_rng(3).random((128, 128)) * 255).astype("uint8")).resize((N, N), Image.BICUBIC).filter(ImageFilter.GaussianBlur(9)), float) / 255
pix = np.asarray(art, float)
keep = np.zeros((N, N, 1))
x, y, w, h = cells["white"]
keep[y - 4:y + h + 4, x - 4:x + w + 4] = 1
worn = pix * (0.95 + 0.06 * (soft[..., None] - 0.5) * 2) + 2
art = Image.fromarray(np.clip(pix * keep + worn * (1 - keep), 0, 255).astype("uint8"))
os.makedirs(OUT, exist_ok=True)
art.save(os.path.join(OUT, "T_El_Print.png"))
json.dump(dict(size=N, cells=cells, figures=figures), open(os.path.join(OUT, "atlas.json"), "w"))
print("painted", len(cells), "cells")
