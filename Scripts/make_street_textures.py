"""Paints the textures of the street kit into SourceArt/City/Street/Textures (plain Python with numpy and Pillow, not Blender or Unreal).

  python Scripts/make_street_textures.py            (add names to paint only some: surfaces print lens labels ads)

T_St_Grunge   tiles, 2 m: R blotches, G chip noise (every value equally common), B drips running down, A fine grain
T_St_Grain    tiles, 1 m: R wood fibres along U, G brushed metal along U, B zinc spangle, A concrete pits
T_St_Relief   tiles, 1 m: RG normal of the wood, BA normal of concrete and thick old paint
T_St_Print    4096 atlas of every sign, label, screen and magazine; atlas.json tells the Blender script where each cell sits
T_St_Lens     R hand, G walking figure, B countdown, A signal lens facets
T_St_Ad*      posters: "labels" paints the drink cans, street_ads.py photographs the products in Blender, "ads" sets the type
All brands and names are invented.
"""
import json
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "SourceArt", "City", "Street", "Textures")
os.makedirs(OUT, exist_ok=True)
WHAT = sys.argv[1:] or ["surfaces", "print", "lens", "labels", "ads"]
rng = np.random.default_rng(47)


# ---------------------------------------------------------------- surfaces
def spectrum(n, power, ax=1.0, ay=1.0, low=1.0, high=1e9):
    """Noise that tiles: random phases under a power law, stretched by ax and ay."""
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n * ay, np.fft.fftfreq(n) * n * ax, indexing="ij")
    f = np.hypot(fx, fy)
    amp = np.where((f >= low) & (f <= high), np.maximum(f, 1e-6) ** -power, 0)
    amp[0, 0] = 0
    return np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * amp).real


def flat(a):
    """Every value equally common, 0..1."""
    order = np.empty(a.size)
    order[np.argsort(a, axis=None)] = np.linspace(0, 1, a.size)
    return order.reshape(a.shape)


def unit(a, k=2.5):
    return np.clip((a - a.mean()) / (a.std() * 2 * k) + 0.5, 0, 1)


def warp(a, dx, dy):
    n = a.shape[0]
    y, x = np.mgrid[0:n, 0:n]
    x, y = x + dx, y + dy
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    g = lambda i, j: a[(y0 + j) % n, (x0 + i) % n]
    return (g(0, 0) * (1 - fx) + g(1, 0) * fx) * (1 - fy) + (g(0, 1) * (1 - fx) + g(1, 1) * fx) * fy


def cells(n, count):
    """Voronoi crystals that tile: a random grey per cell and the distance to the border."""
    at = rng.random((count, count, 2))
    tone = rng.random((count, count))
    y, x = np.mgrid[0:n, 0:n] / n * count
    cy, cx = np.floor(y).astype(int), np.floor(x).astype(int)
    d1, d2, who = np.full((n, n), 9.0), np.full((n, n), 9.0), np.zeros((n, n))
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            a, b = (cy + j) % count, (cx + i) % count
            d = np.hypot(cx + i + at[a, b, 0] - x, cy + j + at[a, b, 1] - y)
            near = d < d1
            d2 = np.where(near, d1, np.minimum(d2, d))
            who = np.where(near, tone[a, b], who)
            d1 = np.minimum(d1, d)
    return who, d2 - d1


def normal(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    l = np.sqrt(dx * dx + dy * dy + 1)
    return -dx / l * 0.5 + 0.5, -dy / l * 0.5 + 0.5


def save(name, *channels):
    Image.fromarray((np.dstack(channels).clip(0, 1) * 255 + 0.5).astype(np.uint8), "RGBA" if len(channels) == 4 else "RGB").save(os.path.join(OUT, name + ".png"))
    print("HV", name)


print("HV painting", WHAT, flush=True)
if "surfaces" in WHAT:
    n = 2048
    blotch = flat(spectrum(n, 1.9, low=2) + 0.10 * spectrum(n, 1.0, low=30))
    fine = spectrum(n, 1.15, low=14)
    scratch = np.maximum(spectrum(n, 1.0, ax=0.06, ay=1.6, low=20), warp(spectrum(n, 1.0, ax=1.6, ay=0.09, low=20), 0, 0))
    chips = flat(fine / fine.std() + 0.55 * spectrum(n, 1.7, low=3) / spectrum(n, 1.7, low=3).std() + 0.35 * scratch / scratch.std())
    # Drips: thin lines that start somewhere and fade on the way down.
    lines = spectrum(n, 0.75, ax=1.0, ay=26.0, low=6)
    drips = np.clip(unit(lines, 1.6) * 1.25 - 0.25, 0, 1) * (0.35 + 0.65 * unit(spectrum(n, 1.6, ax=2.0, ay=0.8, low=2)))
    save("T_St_Grunge", blotch, chips, drips / drips.max(), unit(spectrum(n, 0.55, low=40), 2.2))

    # Wood: fibres along U that wander, with growth rings where a board was cut through them.
    drift = spectrum(n, 2.2, ax=2.6, ay=1.0, low=1)
    drift = drift / drift.std() * 16
    fibre = warp(spectrum(n, 0.75, ax=22.0, ay=1.0, low=24), 0, drift)
    ring = warp(np.sin(np.mgrid[0:n, 0:n][0] / n * 2 * np.pi * 22) + 0.6 * np.sin(np.mgrid[0:n, 0:n][0] / n * 2 * np.pi * 47), 0, drift * 2.2)
    wood = unit(0.62 * fibre / fibre.std() + 0.55 * ring / ring.std(), 2.0)
    split = warp(spectrum(n, 0.9, ax=30.0, ay=1.0, low=40), 0, drift)
    split = np.clip((flat(split) - 0.985) / 0.015, 0, 1) ** 0.6
    wood = np.clip(wood - 0.75 * split, 0, 1)
    brushed = unit(spectrum(n, 0.45, ax=60.0, ay=1.0, low=60), 2.2)
    who, border = cells(n, 90)
    who2, _ = cells(n, 34)
    spangle = np.clip(0.62 * who + 0.38 * who2 - 0.16 * np.exp(-(border * 9) ** 2), 0, 1)
    grit = unit(spectrum(n, 0.35, low=60), 2.4)
    pit = spectrum(n, 1.2, low=50, high=420)
    pits = np.clip((flat(pit) - 0.93) / 0.07, 0, 1)
    concrete = np.clip(0.62 + 0.42 * (grit - 0.5) + 0.35 * (unit(spectrum(n, 1.5, low=4)) - 0.5) - 0.55 * pits, 0, 1)
    save("T_St_Grain", wood, brushed, spangle, concrete)
    lumps = unit(spectrum(n, 1.9, low=10, high=220))
    save("T_St_Relief", *normal(wood * 1.0, 3.4), *normal(concrete * 0.7 + lumps * 1.6, 3.0))


# ---------------------------------------------------------------- print
FONTS = "C:/Windows/Fonts/"
SANS, SANSB, DIN, COND, HEAVY, BLACK, SERIF, SLAB, ROUND, SCRIPT, CN = ("arial.ttf", "arialbd.ttf", "bahnschrift.ttf", "FRADMCN.TTF", "FRAHV.TTF", "impact.ttf", "timesbd.ttf",
                                                                      "ROCKB.TTF", "ARLRDBD.TTF", "BRUSHSCI.TTF", "msyhbd.ttc")


def font(name, size, weight=None):
    f = ImageFont.truetype(FONTS + name, int(size))
    if weight and name == DIN:
        f.set_variation_by_axes([weight, 100])
    return f


class Atlas:
    """Cells drawn at twice the size and shrunk, then packed under a skyline, tallest first."""

    def __init__(self, size):
        self.size, self.image, self.cells, self.where = size, Image.new("RGB", (size, size), (0, 0, 0)), [], {}

    def cell(self, name, w, h, draw, back=(255, 255, 255)):
        big = Image.new("RGB", (w * 2, h * 2), back)
        draw(big, ImageDraw.Draw(big), w * 2, h * 2)
        self.cells.append((name, w, h, big.resize((w, h), Image.LANCZOS)))

    def pack(self):
        pad, sky = 6, [(0, 0, self.size)]   # x, y, width of each step
        for name, w, h, art in sorted(self.cells, key=lambda c: (-c[2], -c[1])):
            bw, bh, best = w + pad * 2, h + pad * 2, None
            for i, (x, _, _) in enumerate(sky):
                if x + bw > self.size:
                    break
                y = max(s[1] for s in sky if s[0] < x + bw and s[0] + s[2] > x)
                if best is None or y < best[1]:
                    best = (x, y)
            x, y = best
            assert y + bh <= self.size, "atlas is full at " + name
            # Bleed the border outwards so that small mips do not pick up a neighbour.
            wide = art.resize((bw, bh))
            wide.paste(art, (pad, pad))
            self.image.paste(wide, (x, y))
            self.where[name] = [x + pad, y + pad, w, h]
            steps = []
            for sx, sy, sw in sky:
                if sx < x: steps.append((sx, sy, min(sw, x - sx)))
                if sx + sw > x + bw: steps.append((max(sx, x + bw), sy, sx + sw - max(sx, x + bw)))
            sky = sorted(steps + [(x, y + bh, bw)])
        return max(s[1] for s in sky)


def write(d, xy, text, f, fill, anchor="mm", spread=1.0, **more):
    d.text(xy, text, font=f, fill=fill, anchor=anchor, **more)


def fit(name, text, w, h, weight=None):
    """The largest size of a font at which the text fits a box."""
    size = h
    while size > 6:
        f = font(name, size, weight)
        l, t, r, b = f.getbbox(text)
        if r - l <= w and b - t <= h:
            return f
        size *= 0.96
    return font(name, size)


def middle(d, box, text, name, fill, weight=None):
    x0, y0, x1, y1 = box
    f = fit(name, text, x1 - x0, y1 - y0, weight)
    l, t, r, b = f.getbbox(text)
    d.text(((x0 + x1 - (l + r)) / 2, (y0 + y1 - (t + b)) / 2), text, font=f, fill=fill)
    return f


def grime(im, amount=0.25, seed=1, tone=(70, 60, 48)):
    """Weathers a printed cell a little: blotches and a dirtier edge."""
    r = np.random.default_rng(seed)
    a = np.asarray(im).astype(float)
    h, w = a.shape[:2]
    small = r.random((max(3, h // 70), max(3, w // 70)))
    n = np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)) / 255.0
    y, x = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)) / min(h, w)
    k = amount * np.clip(0.3 * n + 0.9 * np.exp(-edge * 12) * n + 0.12 * r.random((h, w)), 0, 1)
    im.paste(Image.fromarray((a * (1 - k[..., None]) + np.array(tone) * k[..., None]).clip(0, 255).astype(np.uint8)))


def gradient(im, top, bottom, box=None):
    x0, y0, x1, y1 = [int(v) for v in (box or (0, 0, *im.size))]
    t = np.linspace(0, 1, max(1, y1 - y0))[:, None, None]
    a = np.array(top) * (1 - t) + np.array(bottom) * t
    im.paste(Image.fromarray(np.repeat(a, max(1, x1 - x0), 1).clip(0, 255).astype(np.uint8)), (x0, y0))


GREEN, RED, ORANGE, INK, WHITE = (0, 92, 58), (188, 22, 30), (242, 104, 20), (14, 15, 17), (246, 246, 242)


def blade(number, kind):
    def draw(im, d, w, h):
        d.rectangle((0, 0, w, h), fill=GREEN)
        d.rounded_rectangle((10, 10, w - 10, h - 10), 34, outline=WHITE, width=8)
        big, small = font(COND, h * 0.80), font(COND, h * 0.44)
        head, _, tail = number.rpartition(" ")
        wide = [small.getlength(head + " ") if head else 0, big.getlength(tail), small.getlength(kind)]
        x = (w - sum(wide) - 40) / 2
        base = h * 0.80
        if head:
            d.text((x, base), head, font=small, fill=WHITE, anchor="ls")
            x += wide[0] + 8
        d.text((x, base), tail, font=big, fill=WHITE, anchor="ls")
        d.text((x + wide[1] + 26, base - h * 0.29), kind, font=small, fill=WHITE, anchor="ls")
        grime(im, 0.22, len(number) + ord(number[0]))
    return draw


def one_way(left):
    def draw(im, d, w, h):
        d.rectangle((0, 0, w, h), fill=INK)
        d.rounded_rectangle((8, 8, w - 8, h - 8), 26, outline=WHITE, width=7)
        s = lambda x: w - x if left else x
        shaft, head, tip = h * 0.26, h * 0.44, w * 0.95
        y = h / 2
        d.polygon([(s(w * 0.05), y - shaft), (s(w * 0.74), y - shaft), (s(w * 0.74), y - head), (s(tip), y), (s(w * 0.74), y + head), (s(w * 0.74), y + shaft), (s(w * 0.05), y + shaft)], fill=WHITE)
        middle(d, (w * 0.10 if not left else w * 0.27, y - shaft * 0.72, w * 0.73 if not left else w * 0.90, y + shaft * 0.72), "ONE WAY", COND, INK)
        grime(im, 0.25, 5)
    return draw


def parking(lines, color, arrow, sub):
    def draw(im, d, w, h):
        d.rounded_rectangle((8, 8, w - 8, h - 8), 30, outline=color, width=8)
        y = h * 0.08
        for text, size in lines:
            middle(d, (w * 0.09, y, w * 0.91, y + h * size), text, COND, color)
            y += h * (size + 0.045)
        for text in sub:
            middle(d, (w * 0.13, y, w * 0.87, y + h * 0.065), text, SANSB, color)
            y += h * 0.095
        y = h * 0.90
        d.line((w * 0.2, y, w * 0.8, y), fill=color, width=14)
        for s in ([0.14, 1], [0.86, -1])[slice(None) if arrow == 2 else slice(0, 1) if arrow < 0 else slice(1, 2)]:
            x = w * s[0]
            d.polygon([(x, y), (x + s[1] * 56, y - 34), (x + s[1] * 56, y + 34)], fill=color)
        grime(im, 0.3, int(sum(map(ord, lines[0][0]))))
    return draw


def bullet(d, x, y, r, letter, color, ink=WHITE):
    """An invented line badge: a rounded square standing on its corner."""
    q = [(x + r * math.cos(a) * 1.16, y + r * math.sin(a) * 1.16) for a in (0, math.pi / 2, math.pi, 3 * math.pi / 2)]
    d.polygon(q, fill=color)
    for a in (0, math.pi / 2, math.pi, 3 * math.pi / 2):
        d.line([(x + r * 1.16 * math.cos(a), y + r * 1.16 * math.sin(a)), (x + r * 1.16 * math.cos(a + math.pi / 2), y + r * 1.16 * math.sin(a + math.pi / 2))], fill=color, width=int(r * 0.28), joint="curve")
        d.ellipse((x + r * 1.16 * math.cos(a) - r * 0.14, y + r * 1.16 * math.sin(a) - r * 0.14, x + r * 1.16 * math.cos(a) + r * 0.14, y + r * 1.16 * math.sin(a) + r * 0.14), fill=color)
    f = font(SANSB, r * 1.25)
    d.text((x, y), letter, font=f, fill=ink, anchor="mm")


TEAL, VIOLET, AMBER = (0, 134, 140), (122, 62, 152), (240, 170, 30)


def subway_board(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=INK)
    d.rectangle((0, h * 0.075, w, h * 0.105), fill=WHITE)
    d.text((w * 0.035, h * 0.42), "47 Street", font=font(SANSB, h * 0.34), fill=WHITE, anchor="lm")
    bullet(d, w * 0.72, h * 0.41, h * 0.17, "K", TEAL)
    bullet(d, w * 0.86, h * 0.41, h * 0.17, "V", VIOLET)
    d.text((w * 0.035, h * 0.80), "Downtown & Harbor Point", font=font(SANS, h * 0.16), fill=WHITE, anchor="lm")
    grime(im, 0.18, 8)


def subway_side(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=INK)
    d.rectangle((0, h * 0.09, w, h * 0.13), fill=WHITE)
    d.text((w * 0.04, h * 0.57), "Entrance", font=font(SANSB, h * 0.40), fill=WHITE, anchor="lm")
    bullet(d, w * 0.78, h * 0.56, h * 0.20, "K", TEAL)
    bullet(d, w * 0.91, h * 0.56, h * 0.20, "V", VIOLET)
    grime(im, 0.18, 9)


def bus_stop(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(20, 62, 150))
    d.ellipse((w * 0.14, h * 0.035, w * 0.86, h * 0.035 + w * 0.72), fill=WHITE)
    cx, cy, u = w / 2, h * 0.035 + w * 0.36, w * 0.02
    d.rounded_rectangle((cx - 10 * u, cy - 11 * u, cx + 10 * u, cy + 9 * u), 40, fill=(20, 62, 150))
    d.rounded_rectangle((cx - 8 * u, cy - 7 * u, cx + 8 * u, cy + 1 * u), 14, fill=WHITE)
    d.rectangle((cx - 5 * u, cy - 9.6 * u, cx + 5 * u, cy - 8.2 * u), fill=WHITE)
    for s in (-1, 1):
        d.ellipse((cx + s * 6.4 * u - 1.6 * u, cy + 3.4 * u, cx + s * 6.4 * u + 1.6 * u, cy + 6.6 * u), fill=WHITE)
        d.rounded_rectangle((cx + s * 6.6 * u - 2 * u, cy + 8 * u, cx + s * 6.6 * u + 2 * u, cy + 12.5 * u), 10, fill=(20, 62, 150))
    middle(d, (w * 0.1, h * 0.41, w * 0.9, h * 0.49), "W 47 ST / 8 AV", COND, WHITE)
    for i, (code, to) in enumerate((("X14", "Harbor Point"), ("X27", "Northbank"), ("Q08", "River Terminal"))):
        y = h * (0.53 + 0.145 * i)
        d.rounded_rectangle((w * 0.07, y, w * 0.93, y + h * 0.125), 18, fill=WHITE)
        d.rounded_rectangle((w * 0.10, y + h * 0.018, w * 0.42, y + h * 0.107), 14, fill=((214, 60, 40), (0, 134, 140), (90, 70, 160))[i])
        middle(d, (w * 0.13, y + h * 0.035, w * 0.39, y + h * 0.09), code, SANSB, WHITE)
        middle(d, (w * 0.46, y + h * 0.04, w * 0.90, y + h * 0.085), to, SANSB, INK)
    grime(im, 0.2, 10)


def route_map(im, d, w, h):
    r = random.Random(4)
    d.rectangle((0, 0, w, h), fill=(238, 240, 236))
    d.polygon([(0, 0), (w * 0.17, 0), (w * 0.10, h * 0.5), (w * 0.24, h), (0, h)], fill=(184, 212, 226))
    d.polygon([(w, 0), (w * 0.90, 0), (w * 0.80, h * 0.45), (w * 0.93, h), (w, h)], fill=(184, 212, 226))
    d.rectangle((w * 0.42, h * 0.20, w * 0.58, h * 0.44), fill=(196, 222, 176))
    for i in range(9):
        x = w * (0.18 + i * 0.082)
        d.line((x, h * 0.13, x + w * 0.02, h), fill=(206, 208, 204), width=6)
    for i in range(34):
        y = h * (0.14 + i * 0.026)
        d.line((w * 0.12, y, w * 0.88, y + h * 0.01), fill=(216, 218, 214), width=3)
    for i, c in enumerate(((214, 60, 40), (0, 134, 140), (90, 70, 160), (236, 150, 20), (40, 110, 190), (120, 160, 40))):
        x, y = w * (0.22 + 0.11 * i), h * 0.13
        pts = [(x, y)]
        while y < h * 0.93:
            if r.random() < 0.4:
                x = min(w * 0.85, max(w * 0.18, x + r.choice((-1, 1)) * w * r.uniform(0.06, 0.2)))
            else:
                y += h * r.uniform(0.05, 0.13)
            pts.append((x, y))
        d.line(pts, fill=c, width=15, joint="curve")
        for p in pts[1:]:
            d.ellipse((p[0] - 11, p[1] - 11, p[0] + 11, p[1] + 11), fill=WHITE, outline=INK, width=4)
    d.rectangle((0, 0, w, h * 0.10), fill=(20, 62, 150))
    middle(d, (w * 0.05, h * 0.022, w * 0.6, h * 0.078), "Midtown bus map", SANSB, WHITE)
    d.rounded_rectangle((w * 0.60, h * 0.80, w * 0.95, h * 0.95), 12, fill=WHITE, outline=(120, 120, 120), width=3)
    for i in range(5):
        d.line((w * 0.63, h * (0.825 + i * 0.024), w * (0.80 + 0.03 * (i % 3)), h * (0.825 + i * 0.024)), fill=(120, 120, 120), width=6)


def arrivals(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(3, 4, 6))
    f = font(DIN, h * 0.25, 600)
    for i, (code, to, t) in enumerate((("X14", "Harbor Point", "2 min"), ("X27", "Northbank", "6 min"), ("Q08", "River Term", "11 min"))):
        y = h * (0.20 + i * 0.30)
        d.text((w * 0.03, y), code, font=f, fill=(255, 176, 40), anchor="lm")
        d.text((w * 0.22, y), to, font=f, fill=(255, 176, 40), anchor="lm")
        d.text((w * 0.97, y), t, font=f, fill=(255, 214, 120), anchor="rm")
    a = np.asarray(im).astype(float)
    a[::6] *= 0.45
    a[:, ::6] *= 0.45
    im.paste(Image.fromarray(a.clip(0, 255).astype(np.uint8)))


def ped_button(im, d, w, h):
    d.rounded_rectangle((8, 8, w - 8, h - 8), 26, outline=INK, width=6)
    middle(d, (w * 0.1, h * 0.06, w * 0.9, h * 0.17), "START CROSSING", COND, INK)
    d.ellipse((w * 0.40, h * 0.21, w * 0.55, h * 0.21 + w * 0.15), fill=INK)
    d.line([(w * 0.47, h * 0.33), (w * 0.47, h * 0.52), (w * 0.36, h * 0.66)], fill=INK, width=38, joint="curve")
    d.line([(w * 0.47, h * 0.50), (w * 0.60, h * 0.66)], fill=INK, width=34)
    d.line([(w * 0.47, h * 0.38), (w * 0.62, h * 0.46)], fill=INK, width=24)
    middle(d, (w * 0.1, h * 0.71, w * 0.9, h * 0.80), "TO CROSS PUSH BUTTON", COND, INK)
    d.polygon([(w * 0.5, h * 0.94), (w * 0.38, h * 0.86), (w * 0.62, h * 0.86)], fill=INK)
    grime(im, 0.35, 12)


def no_turn(im, d, w, h):
    d.rounded_rectangle((8, 8, w - 8, h - 8), 26, outline=INK, width=6)
    for i, t in enumerate(("NO", "TURN", "ON RED")):
        middle(d, (w * 0.1, h * (0.07 + 0.30 * i), w * 0.9, h * (0.31 + 0.30 * i)), t, COND, INK)
    grime(im, 0.25, 13)


def dont_block(im, d, w, h):
    d.rounded_rectangle((8, 8, w - 8, h - 8), 26, outline=INK, width=6)
    for i, t in enumerate(("DO NOT", "BLOCK", "INTERSECTION")):
        middle(d, (w * 0.08, h * (0.07 + 0.30 * i), w * 0.92, h * (0.31 + 0.30 * i)), t, COND, INK)
    grime(im, 0.25, 14)


BIKE = (255, 92, 40)


def bike_logo(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=BIKE)
    middle(d, (w * 0.07, h * 0.16, w * 0.93, h * 0.84), "halvo", ROUND, WHITE)


def bike_screen(im, d, w, h):
    gradient(im, (16, 22, 34), (24, 40, 58))
    middle(d, (w * 0.10, h * 0.05, w * 0.90, h * 0.16), "halvo bikes", ROUND, WHITE)
    d.rounded_rectangle((w * 0.10, h * 0.22, w * 0.90, h * 0.62), 24, fill=(228, 236, 230))
    r = random.Random(2)
    for i in range(7):
        d.line((w * (0.12 + 0.12 * i), h * 0.23, w * (0.14 + 0.12 * i), h * 0.61), fill=(196, 206, 200), width=8)
        d.line((w * 0.11, h * (0.25 + 0.055 * i), w * 0.89, h * (0.24 + 0.055 * i)), fill=(196, 206, 200), width=8)
    for i in range(9):
        x, y = w * r.uniform(0.16, 0.84), h * r.uniform(0.27, 0.57)
        d.ellipse((x - 18, y - 18, x + 18, y + 18), fill=BIKE)
    d.rounded_rectangle((w * 0.10, h * 0.67, w * 0.90, h * 0.79), 30, fill=BIKE)
    middle(d, (w * 0.2, h * 0.70, w * 0.8, h * 0.76), "TAP TO UNLOCK", SANSB, WHITE)
    middle(d, (w * 0.1, h * 0.84, w * 0.9, h * 0.91), "6 bikes  ·  0 docks", SANSB, (170, 190, 210))


def front_page(name, face, seed, tone, paper=(232, 228, 216)):
    def draw(im, d, w, h):
        r = random.Random(seed)
        d.rectangle((0, 0, w, h), fill=paper)
        d.rectangle((0, 0, w, h * 0.17), fill=tone if seed % 2 else paper)
        middle(d, (w * 0.05, h * 0.025, w * 0.95, h * 0.145), name, face, WHITE if seed % 2 else INK)
        head = ("CITY WAKES TO CLEAR SKIES", "LATE TRAINS BACK", "HARBOR LIGHTS RETURN", "ROBOT PARADE TODAY")[seed % 4]
        middle(d, (w * 0.05, h * 0.19, w * 0.95, h * 0.30), head, COND, INK)
        # A photograph: skyline against a sky.
        sky = ((236, 150, 90), (120, 160, 205), (70, 80, 120), (200, 170, 140))[seed % 4]
        gradient(im, [c * 0.55 for c in sky], sky, (w * 0.05, h * 0.33, w * 0.66, h * 0.68))
        x = w * 0.05
        while x < w * 0.64:
            t, b = r.uniform(0.05, 0.25), r.uniform(0.03, 0.08)
            k = r.randint(18, 60)
            d.rectangle((x, h * (0.68 - t), min(w * 0.66, x + w * b), h * 0.68), fill=(k, k, k + 8))
            x += w * b
        for col, (x0, y0) in enumerate(((0.70, 0.33), (0.05, 0.71), (0.37, 0.71), (0.70, 0.71))):
            y = h * y0
            while y < h * (0.68 if col == 0 else 0.97):
                d.line((w * x0, y, w * (x0 + (0.25 if r.random() > 0.12 else 0.14)), y), fill=(96, 94, 90), width=5)
                y += h * 0.0145
    return draw


def news_brand(text, face, back, ink, sub):
    def draw(im, d, w, h):
        d.rectangle((0, 0, w, h), fill=back)
        middle(d, (w * 0.06, h * 0.14, w * 0.94, h * 0.66), text, face, ink)
        middle(d, (w * 0.2, h * 0.74, w * 0.8, h * 0.90), sub, SANSB, ink)
    return draw


def pay_screen(im, d, w, h):
    gradient(im, (150, 176, 160), (176, 198, 182))
    f = font(DIN, h * 0.13, 600)
    for i, t in enumerate(("PARKING  $5.50/HR", "ENTER PLATE NUMBER", "MAX 2 HOURS", "14:32")):
        d.text((w * 0.05, h * (0.16 + 0.22 * i)), t, font=f, fill=(24, 34, 30), anchor="lm")


def pay_panel(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(26, 34, 44))
    d.ellipse((w * 0.30, h * 0.02, w * 0.70, h * 0.02 + w * 0.40), fill=(24, 130, 74))
    d.text((w * 0.5, h * 0.02 + w * 0.205), "P", font=font(SANSB, w * 0.34), fill=WHITE, anchor="mm")
    middle(d, (w * 0.12, h * 0.31, w * 0.88, h * 0.39), "PAY HERE", SANSB, WHITE)
    for i, t in enumerate(("1  Enter plate", "2  Add time", "3  Tap card or phone", "4  No receipt needed")):
        d.text((w * 0.10, h * (0.48 + 0.085 * i)), t, font=font(SANSB, h * 0.044), fill=(220, 226, 232), anchor="lm")
    d.rectangle((w * 0.10, h * 0.85, w * 0.90, h * 0.945), fill=(236, 170, 36))
    middle(d, (w * 0.14, h * 0.868, w * 0.86, h * 0.925), "ZONE 104 727", SANSB, INK)


def park(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(26, 34, 44))
    d.ellipse((w * 0.04, h * 0.04, w * 0.96, h * 0.96), fill=(24, 130, 74))
    d.text((w * 0.51, h * 0.51), "P", font=font(SANSB, h * 0.74), fill=WHITE, anchor="mm")


def keypad(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(38, 42, 48))
    keys = "1234567890ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for i, k in enumerate(keys):
        x, y = w * (0.03 + 0.1615 * (i % 6)), h * (0.03 + 0.158 * (i // 6))
        d.rounded_rectangle((x, y, x + w * 0.137, y + h * 0.135), 10, fill=(188, 192, 196))
        d.text((x + w * 0.0685, y + h * 0.0675), k, font=font(SANSB, h * 0.085), fill=INK, anchor="mm")


def dish(im, d, box, seed, rice=(238, 206, 96)):
    """Chicken over rice in a foil tray, seen from above."""
    r = random.Random(seed)
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    d.rounded_rectangle((x0, y0, x1, y1), 40, fill=(196, 198, 200))
    d.rounded_rectangle((x0 + 14, y0 + 14, x1 - 14, y1 - 14), 34, fill=(150, 152, 156))
    for _ in range(1500):
        x, y = x0 + r.uniform(0.07, 0.93) * w, y0 + r.uniform(0.09, 0.91) * h
        c = [int(v * r.uniform(0.78, 1.07)) for v in rice]
        a = r.uniform(0, 3.14)
        d.line((x, y, x + 15 * math.cos(a), y + 15 * math.sin(a)), fill=tuple(min(255, v) for v in c), width=7)
    for _ in range(80):
        x, y = x0 + r.uniform(0.10, 0.56) * w, y0 + r.uniform(0.14, 0.82) * h
        s = r.uniform(18, 40)
        c = r.choice(((166, 88, 36), (140, 66, 26), (190, 112, 52), (112, 50, 22)))
        d.polygon([(x + s * math.cos(a) * r.uniform(0.6, 1.2), y + s * math.sin(a) * r.uniform(0.6, 1.2)) for a in [i * 1.05 for i in range(6)]], fill=c)
    for _ in range(70):
        x, y = x0 + r.uniform(0.62, 0.90) * w, y0 + r.uniform(0.12, 0.46) * h
        a = r.uniform(0, 3.14)
        d.line((x, y, x + 34 * math.cos(a), y + 34 * math.sin(a)), fill=r.choice(((86, 150, 52), (128, 184, 74), (60, 116, 40))), width=11)
    for _ in range(9):
        x, y = x0 + r.uniform(0.64, 0.86) * w, y0 + r.uniform(0.58, 0.84) * h
        d.ellipse((x - 26, y - 26, x + 26, y + 26), fill=(196, 42, 28))
        d.ellipse((x - 17, y - 17, x + 17, y + 17), fill=(222, 84, 56))
    y = y0 + 0.24 * h
    pts = [(x0 + (0.10 + 0.05 * i) * w, y0 + (0.30 + 0.16 * (i % 2) + 0.022 * i) * h) for i in range(12)]
    d.line(pts, fill=(250, 248, 238), width=17, joint="curve")
    d.line([(x + 10, y + 34) for x, y in pts[2:9]], fill=(196, 30, 20), width=8, joint="curve")


def cart_name(im, d, w, h):
    gradient(im, (168, 18, 24), (120, 10, 18))
    d.rectangle((0, 0, w, h * 0.06), fill=(250, 196, 40))
    d.rectangle((0, h * 0.94, w, h), fill=(250, 196, 40))
    middle(d, (w * 0.03, h * 0.12, w * 0.60, h * 0.86), "Zaytuna Grill", SCRIPT, (255, 226, 120))
    middle(d, (w * 0.64, h * 0.18, w * 0.97, h * 0.55), "HALAL FOOD", HEAVY, WHITE)
    middle(d, (w * 0.64, h * 0.64, w * 0.97, h * 0.82), "CHICKEN · LAMB · FALAFEL", SANSB, (255, 226, 120))


def cart_menu(im, d, w, h):
    gradient(im, (24, 16, 12), (52, 26, 14))
    photo = os.path.join(OUT, "..", "Photos", "dish%d.png")
    for i, (t, p) in enumerate((("Chicken over Rice", "$9"), ("Lamb over Rice", "$10"), ("Falafel Platter", "$8"))):
        x = w * (0.02 + 0.327 * i)
        if os.path.exists(photo % i):   # the photographs made by street_ads.py
            shot = Image.open(photo % i).convert("RGB")
            bw, bh = int(w * 0.305), int(h * 0.68)
            tall = min(shot.height, int(shot.width * bh / bw))
            shot = shot.crop((0, (shot.height - tall) // 2, shot.width, (shot.height + tall) // 2))
            im.paste(shot.resize((bw, bh), Image.LANCZOS), (int(x), int(h * 0.04)))
        else:
            dish(im, d, (x, h * 0.08, x + w * 0.305, h * 0.72), 30 + i, ((238, 206, 96), (236, 190, 74), (228, 214, 150))[i])
        middle(d, (x + 10, h * 0.76, x + w * 0.225, h * 0.93), t, SANSB, WHITE)
        d.ellipse((x + w * 0.238, h * 0.73, x + w * 0.305, h * 0.73 + w * 0.067), fill=(250, 196, 40))
        middle(d, (x + w * 0.246, h * 0.775, x + w * 0.297, h * 0.90), p, HEAVY, (140, 14, 20))


def cart_prices(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(250, 196, 40))
    middle(d, (w * 0.06, h * 0.03, w * 0.94, h * 0.13), "MENU", HEAVY, (140, 14, 20))
    rows = (("Gyro on Pita", "7"), ("Chicken Pita", "7"), ("Hot Dog", "3"), ("Pretzel", "3"), ("Fries", "4"), ("Samosa", "2"), ("Cold Soda", "2"), ("Water", "1"), ("Coffee, Tea", "2"))
    for i, (t, p) in enumerate(rows):
        y = h * (0.20 + 0.087 * i)
        d.text((w * 0.07, y), t, font=font(SANSB, h * 0.056), fill=INK, anchor="lm")
        d.text((w * 0.93, y), "$" + p, font=font(SANSB, h * 0.056), fill=(140, 14, 20), anchor="rm")


def news_fascia(im, d, w, h):
    gradient(im, (22, 26, 32), (14, 16, 20))
    middle(d, (w * 0.02, h * 0.20, w * 0.30, h * 0.80), "CORNER NEWS", HEAVY, WHITE)
    middle(d, (w * 0.36, h * 0.30, w * 0.98, h * 0.70), "MAGAZINES  ·  CANDY  ·  COLD DRINKS  ·  LOTTO", SANSB, (255, 196, 70))


def magazines(im, d, w, h):
    """Covers cut from the product photographs, each tinted its own way; drawn shapes stand in while there are none."""
    r = random.Random(9)
    d.rectangle((0, 0, w, h), fill=(30, 30, 32))
    folder = os.path.join(OUT, "..", "Photos")
    photos = [Image.open(os.path.join(folder, n + ".png")).convert("RGB") for n in ("can", "bottle", "watch", "phones", "bike", "cans", "dish0", "dish1", "dish2") if os.path.exists(os.path.join(folder, n + ".png"))]
    names = ("VERGE", "MODE", "ORBIT", "PLATE", "TEMPO", "NORTH", "DRIFT", "HAUS", "PIXEL", "BLOOM", "ATLAS", "RIVET", "SOLO", "GRAIN", "FIELD", "TIDE", "LUMEN", "KITE", "ARC", "SALT", "METRO", "EDIT")
    lines = ("THE CITY ISSUE", "50 BEST TABLES", "WINTER STYLE", "INSIDE THE LAB", "SLOW TRAVEL", "HOME AGAIN", "NEW SOUND", "FAST FORWARD", "WHAT NEXT?", "THE LONG READ")
    cols, rows = 9, 4
    last = -1
    for j in range(rows):
        for i in range(cols):
            x0, y0 = int(w * (0.006 + i / cols)), int(h * (0.012 + j / rows))
            bw, bh = int(w / cols * 0.93), int(h / rows * 0.92)
            if photos:
                pick = r.randrange(len(photos))
                pick = (pick + 1) % len(photos) if pick == last else pick
                last, p = pick, photos[pick]
                tall = int(p.height * r.uniform(0.5, 0.95))
                wide = min(p.width, int(tall * bw / bh))
                px, py = r.randint(0, p.width - wide), r.randint(0, p.height - tall)
                a = np.asarray(p.crop((px, py, px + wide, py + tall)).resize((bw, bh), Image.LANCZOS)).astype(float) / 255
                grey = a.mean(2, keepdims=True)
                tint = np.array(__import__("colorsys").hsv_to_rgb(r.random(), r.uniform(0.15, 0.6), 1.0))
                keep = r.choice((1.0, 1.0, 0.35, 0.0))
                a = (a * keep + (0.12 + 0.95 * grey) * tint * (1 - keep)) ** r.uniform(0.7, 1.1)
                cover = Image.fromarray((a * 255).clip(0, 255).astype(np.uint8))
            else:
                cover = Image.new("RGB", (bw, bh), tuple(r.randrange(40, 220) for _ in range(3)))
            q = ImageDraw.Draw(cover)
            light = np.asarray(cover.crop((0, 0, bw, bh // 5))).mean() < 150
            ink = r.choice((WHITE, WHITE, (255, 220, 60))) if light else r.choice((INK, INK, (200, 20, 40)))
            middle(q, (bw * 0.06, bh * 0.035, bw * 0.94, bh * 0.20), r.choice(names), r.choice((HEAVY, SERIF, BLACK, SLAB, "BOD_B.TTF")), ink)
            low = np.asarray(cover.crop((0, bh * 3 // 4, bw, bh))).mean() < 140
            for k in range(r.randint(1, 3)):
                y = bh * (0.80 + 0.06 * k)
                q.text((bw * 0.07, y), r.choice(lines), font=font(COND, bh * (0.062 if k else 0.078)), fill=WHITE if low else INK, anchor="lm")
            q.rectangle((bw * 0.76, bh * 0.90, bw * 0.95, bh * 0.965), fill=WHITE)
            for k in range(8):
                q.line((bw * (0.775 + 0.021 * k), bh * 0.907, bw * (0.775 + 0.021 * k), bh * 0.957), fill=INK, width=2 + k % 3)
            im.paste(cover, (x0, y0))


WRAPPERS = ((176, 28, 30), (214, 158, 30), (24, 62, 124), (94, 52, 30), (222, 214, 196), (38, 104, 62), (206, 92, 26), (30, 30, 34), (120, 24, 52), (74, 130, 160), (188, 150, 98), (226, 196, 60))
NAMES = ("CRUNCH", "NUTTO", "MINTS", "CHIPPO", "SOUR", "CHEW", "BITZ", "OATY", "PEPP", "COCO", "FIZZ", "TWIST")


def snacks(im, d, w, h):
    r = random.Random(12)
    d.rectangle((0, 0, w, h), fill=(26, 24, 24))
    rows = 6
    for j in range(rows):
        y0, y1 = h * j / rows, h * (j + 0.86) / rows
        x = 6
        while x < w - 92:
            b = r.uniform(52, 92)
            c, name = r.choice(WRAPPERS), r.choice(NAMES)
            ink = INK if sum(c) > 480 else WHITE
            for k in range(r.randint(1, 3)):
                if x + b > w:
                    break
                gradient(im, [min(255, int(v * 1.25)) for v in c], [int(v * 0.6) for v in c], (x, y0 + 10, x + b, y1))
                middle(d, (x + 4, y0 + (y1 - y0) * 0.24, x + b - 4, y0 + (y1 - y0) * 0.44), name, HEAVY, ink)
                other = WRAPPERS[(WRAPPERS.index(c) + 5) % len(WRAPPERS)]
                d.ellipse((x + b * 0.2, y0 + (y1 - y0) * 0.52, x + b * 0.8, y0 + (y1 - y0) * 0.86), fill=other)
                x += b + 5
        d.rectangle((0, y1, w, h * (j + 1) / rows), fill=(70, 72, 76))
        for x in range(8, w, 110):
            d.rectangle((x, y1 + 6, x + 52, y1 + (h / rows * 0.14) - 6), fill=(244, 236, 200))


def drinks(im, d, w, h):
    r = random.Random(15)
    gradient(im, (190, 214, 226), (120, 150, 170))
    rows = 5
    for j in range(rows):
        y1 = h * (j + 0.95) / rows
        tall = h / rows * 0.78
        x = 10
        while x < w - 60:
            c = r.choice(((150, 26, 24), (196, 108, 24), (40, 96, 54), (26, 70, 132), (90, 150, 176), (214, 206, 188), (54, 30, 22)))
            for k in range(3):
                if x + 56 > w:
                    break
                d.rounded_rectangle((x + 16, y1 - tall, x + 36, y1 - tall * 0.8), 6, fill=WHITE)
                d.rounded_rectangle((x, y1 - tall * 0.82, x + 52, y1), 16, fill=tuple(int(v * 0.55) for v in c))
                d.rectangle((x, y1 - tall * 0.55, x + 52, y1 - tall * 0.22), fill=tuple(c))
                d.rectangle((x + 8, y1 - tall * 0.44, x + 44, y1 - tall * 0.34), fill=WHITE)
                d.line((x + 9, y1 - tall * 0.7, x + 9, y1 - 14), fill=tuple(min(255, v + 90) for v in c), width=5)
                x += 58
        d.rectangle((0, y1, w, y1 + h / rows * 0.05), fill=(236, 240, 244))


def poster(kind):
    def draw(im, d, w, h):
        if kind == 0:
            gradient(im, (250, 206, 60), (240, 88, 40))
            for i in range(6):
                d.arc((w * 0.5 - 60 * i - 40, h * 0.56 - 60 * i - 40, w * 0.5 + 60 * i + 40, h * 0.56 + 60 * i + 40), 180, 360, fill=(120, 20, 60), width=24)
            middle(d, (w * 0.08, h * 0.05, w * 0.92, h * 0.17), "SUNDOWN", BLACK, (120, 20, 60))
            middle(d, (w * 0.08, h * 0.62, w * 0.92, h * 0.72), "ROOFTOP SESSIONS", BLACK, INK)
            middle(d, (w * 0.08, h * 0.78, w * 0.92, h * 0.84), "PIER 19 · FRIDAYS · 8 PM", SANSB, INK)
        elif kind == 1:
            gradient(im, (10, 14, 26), (40, 70, 110))
            d.ellipse((w * 0.22, h * 0.16, w * 0.78, h * 0.16 + w * 0.56), fill=(226, 232, 240))
            r = random.Random(3)
            x = 0
            while x < w:
                b = r.uniform(30, 90)
                t = h * r.uniform(0.38, 0.60)
                d.rectangle((x, t, x + b, h), fill=(8, 10, 16))
                for _ in range(16):
                    a, c = r.uniform(x + 4, x + b - 10), r.uniform(t + 6, h * 0.78)
                    d.rectangle((a, c, a + 6, c + 9), fill=(250, 206, 120))
                x += b
            d.rectangle((0, h * 0.78, w, h), fill=(8, 10, 16))
            middle(d, (w * 0.08, h * 0.80, w * 0.92, h * 0.90), "THE LAST BLOCK", COND, WHITE)
            middle(d, (w * 0.18, h * 0.92, w * 0.82, h * 0.95), "IN THEATERS THIS WINTER", SANSB, (200, 210, 225))
        else:
            d.rectangle((0, 0, w, h), fill=(236, 234, 226))
            d.polygon([(w * 0.1, h * 0.72), (w * 0.52, h * 0.12), (w * 0.9, h * 0.72)], fill=(16, 120, 128))
            d.ellipse((w * 0.36, h * 0.30, w * 0.86, h * 0.30 + w * 0.5), fill=(232, 76, 60))
            middle(d, (w * 0.08, h * 0.77, w * 0.92, h * 0.88), "FORM & NOISE", HEAVY, INK)
            middle(d, (w * 0.08, h * 0.91, w * 0.75, h * 0.945), "New work at the Foundry Gallery", SANSB, INK)
        # Paste wrinkles.
        r = np.random.default_rng(kind)
        a = np.asarray(im).astype(float)
        hh, ww = a.shape[:2]
        n = np.asarray(Image.fromarray((r.random((9, 6)) * 255).astype(np.uint8)).resize((ww, hh), Image.BICUBIC)).astype(float)
        fold = np.clip(1 - np.abs(np.sin(n / 255 * 24)) * 6, 0, 1)
        a = a * (1 - 0.18 * fold[..., None]) + 255 * 0.10 * np.roll(fold, 4, 1)[..., None]
        im.paste(Image.fromarray(a.clip(0, 255).astype(np.uint8)))
        grime(im, 0.3, 40 + kind)
    return draw


def no_bills(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(16, 52, 36))
    middle(d, (w * 0.04, h * 0.14, w * 0.96, h * 0.86), "POST NO BILLS", "STENCIL.TTF" if os.path.exists(FONTS + "STENCIL.TTF") else BLACK, (214, 216, 206))


def permit(im, d, w, h):
    middle(d, (w * 0.06, h * 0.03, w * 0.94, h * 0.12), "WORK PERMIT", HEAVY, INK)
    d.rectangle((w * 0.06, h * 0.15, w * 0.94, h * 0.30), fill=(30, 90, 170))
    middle(d, (w * 0.12, h * 0.175, w * 0.88, h * 0.275), "SIDEWALK SHED", SANSB, WHITE)
    r = random.Random(3)
    for i in range(17):
        d.line((w * 0.08, h * (0.35 + 0.034 * i), w * r.uniform(0.5, 0.92), h * (0.35 + 0.034 * i)), fill=(90, 90, 90), width=7)
    grime(im, 0.3, 71)


def hard_hat(im, d, w, h):
    d.rectangle((0, 0, w, h * 0.30), fill=(240, 120, 20))
    middle(d, (w * 0.08, h * 0.05, w * 0.92, h * 0.25), "WARNING", HEAVY, INK)
    middle(d, (w * 0.08, h * 0.38, w * 0.92, h * 0.58), "CONSTRUCTION", COND, INK)
    middle(d, (w * 0.08, h * 0.64, w * 0.92, h * 0.86), "HARD HAT AREA", COND, INK)
    grime(im, 0.35, 72)


def stripes(a, b, step, slope=1):
    def draw(im, d, w, h):
        d.rectangle((0, 0, w, h), fill=a)
        for x in range(-h * 2, w + h * 2, step * 2):
            d.polygon([(x, h), (x + step, h), (x + step + h * slope, 0), (x + h * slope, 0)], fill=b)
        grime(im, 0.35, step)
    return draw


def tag(lines, back, ink, face=SANSB):
    def draw(im, d, w, h):
        d.rectangle((0, 0, w, h), fill=back)
        for i, t in enumerate(lines):
            middle(d, (w * 0.07, h * (0.08 + 0.88 * i / len(lines)), w * 0.93, h * (0.08 + 0.88 * (i + 0.80) / len(lines))), t, face, ink)
        grime(im, 0.3, sum(map(ord, lines[0])))
    return draw


def stickers(im, d, w, h):
    """What collects on a pole: torn stickers and a tag or two."""
    r = random.Random(21)
    d.rectangle((0, 0, w, h), fill=(120, 124, 126))
    for i in range(17):
        x, y = r.uniform(0, w * 0.75), r.uniform(0, h * 0.85)
        b, t = r.uniform(70, 190), r.uniform(50, 150)
        c = r.choice(((236, 236, 232), (20, 20, 22), (232, 60, 50), (250, 206, 50), (40, 120, 190), (60, 160, 90), (236, 120, 170)))
        s = Image.new("RGBA", (int(b), int(t)), c + (255,))
        q = ImageDraw.Draw(s)
        ink = (20, 20, 22) if sum(c) > 380 else (240, 240, 240)
        middle(q, (8, t * 0.2, b - 8, t * 0.8), r.choice(("ZEKO", "loud", "HELLO", "NYX", "404", "kilo", "MOTH", "sub/way", "OK?")), r.choice((BLACK, SCRIPT, HEAVY, ROUND)), ink)
        s = s.rotate(r.uniform(-14, 14), expand=True)
        im.paste(s, (int(x), int(y)), s)
    grime(im, 0.6, 22)


def sticker(text, face, back, ink):
    def draw(im, d, w, h):
        d.rectangle((0, 0, w, h), fill=back)
        middle(d, (w * 0.08, h * 0.2, w * 0.92, h * 0.8), text, face, ink)
        grime(im, 0.5, sum(map(ord, text)))
    return draw


def sidewalk_glass(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(8, 9, 10))


def solar(im, d, w, h):
    gradient(im, (10, 16, 34), (16, 26, 52))
    for i in range(1, 6):
        d.line((w * i / 6, 0, w * i / 6, h), fill=(150, 156, 166), width=4)
    for i in range(1, 4):
        d.line((0, h * i / 4, w, h * i / 4), fill=(150, 156, 166), width=4)
    for i in range(60):
        d.line((w * i / 60, 0, w * i / 60, h), fill=(34, 44, 70), width=1)


def plate(im, d, w, h):
    """A unit's name plate."""
    d.rectangle((0, 0, w, h), fill=(196, 198, 200))
    d.rectangle((8, 8, w - 8, h - 8), outline=INK, width=4)
    middle(d, (w * 0.06, h * 0.07, w * 0.94, h * 0.28), "BOREAL AIR", HEAVY, (20, 70, 130))
    for i in range(6):
        d.line((w * 0.08, h * (0.40 + 0.09 * i), w * (0.55 + 0.05 * (i % 4)), h * (0.40 + 0.09 * i)), fill=(60, 60, 60), width=6)
    d.rectangle((w * 0.78, h * 0.42, w * 0.92, h * 0.80), fill=INK)


def headlines(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(8, 10, 14))
    middle(d, (w * 0.02, h * 0.16, w * 0.98, h * 0.84), "CLEAR TONIGHT  41°    K LINE NORMAL    HARBOR FERRY EVERY 15 MIN    ", DIN, (255, 150, 40), 600)


def white(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(255, 255, 255))


if "print" in WHAT:
    A = Atlas(4096)
    streets = (("W 47", "ST"), ("8", "AV"), ("E 52", "ST"), ("5", "AV"), ("W 23", "ST"), ("10", "AV"))
    A.cell("map", 620, 930, route_map)
    A.cell("mags", 1240, 930, magazines)
    A.cell("snacks", 900, 930, snacks)
    A.cell("drinks", 520, 930, drinks)
    A.cell("bus_stop", 460, 930, bus_stop)
    A.cell("poster0", 420, 630, poster(0))
    A.cell("poster1", 420, 630, poster(1))
    A.cell("poster2", 420, 630, poster(2))
    A.cell("stickers", 420, 630, stickers)
    A.cell("pay_panel", 330, 630, pay_panel)
    A.cell("prices", 420, 630, cart_prices)
    A.cell("permit", 420, 630, permit)
    A.cell("bike_screen", 380, 630, bike_screen)
    A.cell("no_park", 380, 580, parking((("NO", 0.17), ("PARKING", 0.13)), RED, 2, ("8 AM - 6 PM", "MON THRU FRI")))
    A.cell("no_stand", 380, 580, parking((("NO", 0.17), ("STANDING", 0.12)), RED, 1, ("ANYTIME",)))
    A.cell("two_hour", 380, 580, parking((("2 HOUR", 0.13), ("METERED", 0.12), ("PARKING", 0.12)), (16, 116, 66), 2, ("9 AM - 7 PM",)))
    A.cell("news0", 420, 560, front_page("The Daily Ledger", SERIF, 2, INK))
    A.cell("news1", 420, 560, front_page("CITY BEAT", BLACK, 1, (196, 24, 30)))
    A.cell("news2", 420, 560, front_page("METRO NOW", HEAVY, 5, (20, 110, 70)))
    A.cell("news3", 420, 560, front_page("Harbor Post", SLAB, 3, (24, 60, 140)))
    A.cell("push", 330, 520, ped_button)
    A.cell("no_turn", 440, 520, no_turn)
    A.cell("no_block", 440, 520, dont_block)
    A.cell("menu", 1500, 440, cart_menu)
    for i, (a, b) in enumerate(streets):
        A.cell("street%d" % i, 830, 220, blade(a, b))
    A.cell("oneway_r", 830, 280, one_way(False))
    A.cell("oneway_l", 830, 280, one_way(True))
    A.cell("subway", 1300, 300, subway_board)
    A.cell("cart", 1500, 230, cart_name)
    A.cell("subway_side", 1000, 220, subway_side)
    A.cell("arrivals", 720, 220, arrivals)
    A.cell("fascia", 2000, 170, news_fascia)
    A.cell("ticker", 1700, 100, headlines)
    A.cell("park", 260, 260, park)
    A.cell("keypad", 330, 330, keypad)
    A.cell("pay_screen", 400, 260, pay_screen)
    A.cell("brand0", 460, 190, news_brand("The Daily Ledger", SERIF, (16, 40, 96), WHITE, "SINCE 1911"))
    A.cell("brand1", 460, 190, news_brand("CITY BEAT", BLACK, (186, 22, 28), WHITE, "FREE WEEKLY"))
    A.cell("brand2", 460, 190, news_brand("METRO NOW", HEAVY, (20, 110, 70), WHITE, "EVERY MORNING"))
    A.cell("brand3", 460, 190, news_brand("Harbor Post", SLAB, (236, 178, 30), INK, "SHIPS · TRADE · TIDES"))
    A.cell("halvo", 460, 190, bike_logo)
    A.cell("no_bills", 760, 170, no_bills)
    A.cell("hard_hat", 420, 300, hard_hat)
    A.cell("solar", 420, 300, solar)
    A.cell("plate", 300, 200, plate)
    A.cell("hazard", 600, 120, stripes((236, 176, 24), (18, 18, 18), 90))
    A.cell("works", 900, 120, stripes((238, 236, 228), (240, 92, 20), 150))
    A.cell("pole_tag", 150, 200, tag(("L", "0472", "M8"), (228, 226, 214), INK))
    A.cell("high_volt", 260, 200, tag(("DANGER", "HIGH", "VOLTAGE"), (240, 178, 24), INK, HEAVY))
    A.cell("push_bar", 330, 110, tag(("NO SMOKING",), WHITE, RED))
    A.cell("numbers", 330, 110, tag(("ENGINE CO. ONLY",), (180, 24, 28), WHITE))
    A.cell("clear", 330, 110, tag(("KEEP CLEAR",), (232, 190, 40), INK, HEAVY))
    for i, (t, face, back, ink) in enumerate((("ZEKO", BLACK, (240, 240, 236), INK), ("loud", SCRIPT, (20, 20, 22), WHITE), ("NYX", HEAVY, (226, 58, 48), WHITE), ("kilo", ROUND, (250, 206, 50), INK),
                                              ("MOTH", BLACK, (40, 120, 190), WHITE), ("404", HEAVY, (236, 120, 170), INK))):
        A.cell("sticker%d" % i, 165, 120, sticker(t, face, back, ink))
    A.cell("white", 60, 60, white)
    A.cell("black", 60, 60, sidewalk_glass)
    used = A.pack()
    A.image.save(os.path.join(OUT, "T_St_Print.png"))
    json.dump({"size": A.size, "cells": A.where}, open(os.path.join(OUT, "atlas.json"), "w"), indent=0)
    print("HV T_St_Print, used down to", used)


# ---------------------------------------------------------------- lenses
if "lens" in WHAT:
    n = 512
    def layer(draw):
        im = Image.new("L", (n * 2, n * 2), 0)
        draw(ImageDraw.Draw(im), n * 2)
        return im.resize((n, n), Image.LANCZOS)

    def hand(d, s):
        u = s / 100
        d.rounded_rectangle((32 * u, 44 * u, 66 * u, 82 * u), 9 * u, fill=255)
        for x, top in ((32, 22), (41, 15), (50, 14), (59, 19)):
            d.rounded_rectangle((x * u, top * u, (x + 7.4) * u, 60 * u), 3.6 * u, fill=255)
        d.line([(64 * u, 70 * u), (78 * u, 50 * u)], fill=255, width=int(8 * u))
        d.ellipse((74 * u, 44 * u, 82 * u, 53 * u), fill=255)

    def man(d, s):
        u = s / 100
        d.ellipse((49 * u, 8 * u, 62 * u, 21 * u), fill=255)
        d.line([(53 * u, 27 * u), (48 * u, 54 * u)], fill=255, width=int(13 * u))
        d.ellipse((46 * u, 22 * u, 60 * u, 36 * u), fill=255)
        d.line([(50 * u, 28 * u), (36 * u, 38 * u), (31 * u, 52 * u)], fill=255, width=int(6 * u), joint="curve")
        d.line([(55 * u, 28 * u), (62 * u, 42 * u), (72 * u, 46 * u)], fill=255, width=int(6 * u), joint="curve")
        d.line([(49 * u, 54 * u), (60 * u, 70 * u), (66 * u, 91 * u)], fill=255, width=int(8 * u), joint="curve")
        d.line([(47 * u, 54 * u), (43 * u, 72 * u), (30 * u, 90 * u)], fill=255, width=int(8 * u), joint="curve")

    def count(d, s):
        d.text((s * 0.5, s * 0.5), "12", font=font(DIN, s * 0.72, 700), fill=255, anchor="mm")

    y, x = np.mgrid[0:n, 0:n] / n
    dots = (np.cos(x * 2 * np.pi * 40) * 0.5 + 0.5) * (np.cos(y * 2 * np.pi * 40) * 0.5 + 0.5)
    dots = 0.30 + 0.70 * np.clip(dots * 2.2, 0, 1)
    gx, gy = (x * 30) % 1 - 0.5, (y * 30) % 1 - 0.5
    facets = np.clip(1.15 - 2.2 * (gx * gx + gy * gy), 0, 1)
    r, g, b = (np.asarray(layer(f)) / 255 * dots for f in (hand, man, count))
    save("T_St_Lens", r, g, b, facets)


# ---------------------------------------------------------------- posters
PHOTOS = os.path.join(OUT, "..", "Photos")
os.makedirs(PHOTOS, exist_ok=True)

if "labels" in WHAT:
    for file, base, deep, flavour in (("can_label", (206, 18, 26), (120, 6, 14), "CHERRY COLA"), ("can_label2", (240, 120, 16), (170, 60, 8), "BLOOD ORANGE"), ("can_label3", (16, 130, 88), (6, 70, 50), "LIME GINGER")):
        w, h = 2048, 960
        im = Image.new("RGB", (w, h))
        gradient(im, base, deep)
        d = ImageDraw.Draw(im)
        for half in (0, 1024):
            for i, (c, off) in enumerate(((WHITE, 0), (tuple(min(255, v + 50) for v in base), 34))):
                pts = [(half + x, h * 0.70 + off + 70 * math.sin(x / 1024 * 2 * math.pi)) for x in range(0, 1025, 16)]
                d.line(pts, fill=c, width=22 if i == 0 else 12)
            t = Image.new("RGBA", (900, 420), (0, 0, 0, 0))
            q = ImageDraw.Draw(t)
            q.text((450, 210), "Kolda", font=font(SCRIPT, 330), fill=(0, 0, 0, 90), anchor="mm")
            q.text((442, 200), "Kolda", font=font(SCRIPT, 330), fill=WHITE + (255,), anchor="mm")
            t = t.rotate(9, expand=False)
            im.paste(t, (half + 62, 120), t)
            d.text((half + 512, h * 0.885), flavour, font=font(DIN, 62, 700), fill=WHITE, anchor="mm")
        im.save(os.path.join(PHOTOS, file + ".png"))


def shadowed(im, xy, text, f, fill, anchor="mm", dark=0.45, blur=16):
    s = Image.new("L", im.size, 0)
    ImageDraw.Draw(s).text((xy[0], xy[1] + 4), text, font=f, fill=int(255 * dark), anchor=anchor)
    im.paste((0, 0, 0), (0, 0), s.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(im).text(xy, text, font=f, fill=fill, anchor=anchor)


def spaced(text, n=1):
    return (" " * n).join(text)


if "ads" in WHAT:
    LIGHT = "segoeuil.ttf"

    def poster_of(photo, name, size, set_type):
        path = os.path.join(PHOTOS, photo + ".png")
        if not os.path.exists(path):
            print("HV no photograph", photo)
            return
        im = Image.open(path).convert("RGB")
        set_type(im, *im.size)
        im.resize(size, Image.LANCZOS).save(os.path.join(OUT, name + ".png"))
        print("HV", name)

    def cola(im, w, h):
        shadowed(im, (w / 2, h * 0.095), "STAY COLD.", font(HEAVY, 142), WHITE)
        shadowed(im, (w / 2, h * 0.168), "Real cherry. Real cola. Zero sugar.", font(DIN, 44, 500), WHITE)

    def scent(im, w, h):
        shadowed(im, (w / 2, h * 0.105), "NUIT 47", font("BOD_R.TTF", 170), (244, 214, 170))
        shadowed(im, (w / 2, h * 0.175), spaced("THE NEW EAU DE PARFUM"), font(LIGHT, 34), (226, 206, 184))
        shadowed(im, (w / 2, h * 0.955), spaced("MAISON ARDENT  -  NEW YORK"), font(LIGHT, 30), (206, 186, 164))

    def time_piece(im, w, h):
        d = ImageDraw.Draw(im)
        d.text((w / 2, h * 0.085), "MERIDIAN", font=font("GILC____.TTF", 150), fill=(24, 28, 36), anchor="mm")
        d.text((w / 2, h * 0.148), "Made for the hours that matter", font=font(LIGHT, 46), fill=(50, 54, 62), anchor="mm")

    def sound(im, w, h):
        shadowed(im, (w / 2, h * 0.10), "HEAR EVERYTHING.", font(DIN, 108, 700), WHITE)
        shadowed(im, (w / 2, h * 0.158), "Aural One. Noise ends here.", font(DIN, 46, 400), (240, 220, 235))
        shadowed(im, (w / 2, h * 0.935), "aural", font(ROUND, 84), WHITE)

    def ride(im, w, h):
        shadowed(im, (w * 0.055, h * 0.40), "Your city,", font(DIN, 150, 700), WHITE, "ls")
        shadowed(im, (w * 0.055, h * 0.40 + 150), "after dark.", font(DIN, 150, 700), WHITE, "ls")
        shadowed(im, (w * 0.057, h * 0.40 + 226), "Unlock a ride for $1", font(DIN, 52, 400), (255, 226, 200), "ls")
        shadowed(im, (w * 0.055, h * 0.915), "halvo", font(ROUND, 96), (255, 122, 66), "ls")

    def fridge(im, w, h):
        shadowed(im, (w * 0.045, h * 0.36), "Pick your", font(HEAVY, 132), WHITE, "ls")
        shadowed(im, (w * 0.045, h * 0.36 + 138), "cold.", font(HEAVY, 132), WHITE, "ls")
        shadowed(im, (w * 0.047, h * 0.36 + 208), "Three fruits. One Kolda.", font(DIN, 48, 500), (220, 246, 250), "ls")

    poster_of("can", "T_St_AdA", (1024, 2048), cola)
    poster_of("bottle", "T_St_AdB", (1024, 2048), scent)
    poster_of("watch", "T_St_AdC", (1024, 2048), time_piece)
    poster_of("phones", "T_St_AdD", (1024, 2048), sound)
    poster_of("bike", "T_St_AdWide", (2048, 1024), ride)
    poster_of("cans", "T_St_AdWideB", (2048, 1024), fridge)
