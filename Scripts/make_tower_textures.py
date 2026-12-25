"""Paints the textures of the skyline (SM_Tower_*, SM_Mid_*) into SourceArt/City/Towers/Textures. Everything is generated here, nothing is a photograph.

  python Scripts/make_tower_textures.py [Rooms Noise Brick Stone Concrete Plain Roof]

T_TwrRooms       4 x 4 pictures for the rooms behind the glass: rows 0-1 back walls (offices, homes), rows 2-3 furniture with alpha (offices, homes)
T_TwrNoise       tiling masks: R clouds, G rain streaks (stretched upwards), B grain, A blotches
T_Twr<X>_D       RGB colour with a linear average of 0.5 (the material multiplies the tint in), A = joints or pits
T_Twr<X>_N       normal map; one tile is 2.4 m for brick and 4.8 m for everything else
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "SourceArt", "City", "Towers", "Textures")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


def cloud(n, low, high, power=1.6, stretch=1.0, seed=0):
    """Tiling noise between two frequencies (waves per tile), 0..1 with a soft histogram."""
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.standard_normal((n, n)))
    y, x = np.meshgrid(np.fft.fftfreq(n) * n * stretch, np.fft.fftfreq(n) * n, indexing="ij")
    k = np.hypot(x, y)
    f *= np.where((k >= low) & (k <= high), 1 / np.maximum(k, 1) ** power, 0)
    a = np.real(np.fft.ifft2(f))
    a = (a - a.mean()) / (a.std() + 1e-9)
    return np.clip(0.5 + a * 0.2, 0, 1)


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def save(name, *channels):
    a = np.dstack([np.broadcast_to(c, channels[0].shape[:2]) if c.ndim == 2 else c for c in channels])
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, name + ".png"))
    print("HV", name, a.shape)


def surface(name, color, joint, height, cm, strength=1.0):
    """Colour is normalised to a linear mean of 0.5 so that tints mean what they say; height is in centimetres."""
    color = color / color.mean(axis=(0, 1), keepdims=True) * 0.5
    save("T_Twr%s_D" % name, srgb(color), joint)
    step = 2 * cm / height.shape[0]
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / step * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / step * strength
    n = np.dstack([-dx, -dy, np.ones_like(dx)])          # rows run downwards and so does v in Unreal: green points down the picture
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    save("T_Twr%s_N" % name, n * 0.5 + 0.5)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def courses(n, across, up, joint, bond=0.5, wobble=0.0, seed=1):
    """Running bond on an n x n tile: per pixel the unit's number, its distance to the joint (in units of one course) and coordinates inside it."""
    y, x = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n, indexing="ij")
    if wobble:
        x = x + (cloud(n, 20, 90, 0.8, seed=seed) - 0.5) * wobble / across
        y = y + (cloud(n, 20, 90, 0.8, seed=seed + 1) - 0.5) * wobble / up
    row = np.floor(y * up)
    u = x * across + (row % 2) * bond
    col = np.floor(u)
    fu, fv = u - col, y * up - row
    ratio = up / across                                    # unit length in courses
    edge = np.minimum(np.minimum(fu, 1 - fu) * ratio, np.minimum(fv, 1 - fv))
    unit = ((col % across) + (row % up) * across).astype(int)
    return unit, edge, fu, fv, smooth(joint, joint * 1.8, edge)


def brick():
    n = 2048
    unit, edge, fu, fv, face = courses(n, 12, 36, 0.055, wobble=0.05, seed=21)
    count = 12 * 36
    r = np.random.default_rng(3)
    tone = r.normal(1, 0.13, count)
    tone[r.random(count) < 0.09] *= 0.55                 # burnt headers
    tone[r.random(count) < 0.05] *= 1.25
    hue = r.normal(0, 1, count)
    fine, mid = cloud(n, 60, 700, 0.6, seed=31), cloud(n, 6, 60, 1.0, seed=32)
    t = tone[unit] * (0.82 + 0.36 * fine) * (0.9 + 0.2 * mid)
    c = np.dstack([t * (1.0 + 0.02 * hue[unit]), t * (0.99 - 0.025 * hue[unit]), t * (0.98 - 0.04 * hue[unit])])
    mortar = (0.95 + 0.25 * (fine - 0.5))[..., None] * np.array([1.05, 1.02, 0.98])
    c = c * face[..., None] + mortar * (1 - face[..., None])
    lean = r.normal(0, 0.10, count)[unit] * (fu - 0.5) + r.normal(0, 0.05, count)[unit]
    height = face * 0.75 + (fine - 0.5) * 0.22 * face + lean * face
    surface("Brick", c, 1 - face, height, 240, 0.8)


def stone():
    n = 2048
    unit, edge, fu, fv, face = courses(n, 4, 8, 0.012, seed=5)
    r = np.random.default_rng(9)
    tone, hue = r.normal(1, 0.055, 32), r.normal(0, 1, 32)
    veins = cloud(n, 3, 40, 1.1, stretch=3.0, seed=41)
    fine, pits = cloud(n, 80, 900, 0.5, seed=42), cloud(n, 120, 500, 0.3, seed=43)
    pit = smooth(0.80, 0.95, pits)
    t = tone[unit] * (0.86 + 0.28 * veins) * (0.93 + 0.14 * fine) * (1 - 0.25 * pit)
    c = np.dstack([t * (1 + 0.008 * hue[unit]), t, t * (1 - 0.018 * hue[unit])])
    c = c * (0.55 + 0.45 * face)[..., None]
    surface("Stone", c, 1 - face, face * 0.5 + (fine - 0.5) * 0.10 - pit * 0.14, 480)


def concrete():
    n = 2048
    y, x = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n, indexing="ij")
    big, mid, fine = cloud(n, 2, 14, 1.2, seed=51), cloud(n, 14, 90, 1.0, seed=52), cloud(n, 120, 900, 0.4, seed=53)
    # Formwork boards 20 cm wide leave faint fins and each its own tone.
    board = np.floor(x * 24).astype(int) % 24
    r = np.random.default_rng(12)
    shift = r.random(24)
    fx = x * 24 - np.floor(x * 24)
    seam = 1 - smooth(0.0, 0.05, np.minimum(fx, 1 - fx))
    lap = (y + shift[board]) % 0.5
    seam = np.maximum(seam, 0.7 * (1 - smooth(0.0, 0.004, np.minimum(lap, 0.5 - lap))))
    grain = cloud(n, 30, 700, 0.7, stretch=0.12, seed=54)
    pits = smooth(0.86, 0.97, cloud(n, 90, 260, 0.2, seed=55))
    ties = np.zeros((n, n))
    for ty in (0.125, 0.375, 0.625, 0.875):
        for tx in (0.125, 0.375, 0.625, 0.875):
            ties = np.maximum(ties, 1 - smooth(0.0035, 0.0048, np.hypot(x - tx, y - ty)))
    t = r.normal(1, 0.05, 24)[board] * (0.82 + 0.36 * big) * (0.90 + 0.20 * mid) * (0.94 + 0.12 * fine) * (0.95 + 0.1 * grain)
    t *= (1 - 0.25 * pits) * (1 - 0.6 * ties) * (1 - 0.12 * seam)
    c = np.dstack([t * 1.01, t, t * 0.985])
    surface("Concrete", c, np.maximum(pits, ties), seam * 0.12 + (fine - 0.5) * 0.08 + (grain - 0.5) * 0.08 - pits * 0.25 - ties * 1.2, 480)


def plain():
    n = 1024
    a, b, c = cloud(n, 2, 20, 1.3, seed=61), cloud(n, 40, 500, 0.6, seed=62), cloud(n, 3, 200, 0.9, stretch=0.08, seed=63)
    t = (0.92 + 0.16 * a) * (0.97 + 0.06 * b) * (0.96 + 0.08 * c)
    surface("Plain", np.dstack([t, t, t]), smooth(0.7, 0.95, b), (a - 0.5) * 0.35 + (b - 0.5) * 0.015, 480)


def roof():
    n = 2048
    y, x = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n, indexing="ij")
    big, mid = cloud(n, 1, 8, 1.4, seed=71), cloud(n, 8, 80, 0.9, seed=72)
    stones = cloud(n, 160, 420, 0.1, seed=73)
    pond = smooth(0.58, 0.66, big)
    rim = smooth(0.55, 0.60, big) * (1 - smooth(0.62, 0.68, big))
    seam = 1 - smooth(0, 0.004, np.abs((x * 4) % 1 - 0.5) / 4)
    t = (0.80 + 0.40 * mid) * (0.70 + 0.60 * stones) * (1 - 0.16 * pond) * (1 + 0.10 * rim) * (1 - 0.35 * seam)
    surface("Roof", np.dstack([t * (1 + 0.03 * pond), t, t * (1 - 0.05 * pond)]), pond, (stones - 0.5) * 0.9 * (1 - 0.6 * pond) + seam * 0.5, 480)


def noise():
    n = 1024
    a = cloud(n, 1, 60, 1.35, seed=81)
    g = np.clip((cloud(n, 6, 300, 0.75, stretch=9.0, seed=82) - 0.5) * 1.5 + 0.5, 0, 1)
    b = cloud(n, 60, 512, 0.2, seed=83)
    w = smooth(0.42, 0.68, cloud(n, 2, 90, 1.1, seed=84))
    save("T_TwrNoise", a, g, b, w)


# ---- rooms: flat paintings at twice the size, softened when scaled down

CELL, SS = 512, 1024


def paint(low, high, vivid=0.45):
    """A random colour, muted: things behind glass are never neon."""
    c = rng.uniform(low, high, 3)
    return tuple(int(v) for v in c.mean() + (c - c.mean()) * vivid)


def shade(im, seed, amount=0.10):
    a = np.asarray(im).astype(np.float32) / 255
    n = np.asarray(Image.fromarray((cloud(512, 1, 60, 1.2, seed=seed) * 255).astype(np.uint8)).resize((SS, SS), Image.BILINEAR)).astype(np.float32) / 255
    a[..., :3] *= (1 - amount + 2 * amount * n)[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


class Pic:
    """Coordinates 0..100 across and 0..100 up from the floor."""

    def __init__(self, back=None):
        self.im = Image.new("RGBA", (SS, SS), back + (255,) if back else (30, 28, 26, 0))
        self.d = ImageDraw.Draw(self.im)

    def box(self, x0, y0, x1, y1, c):
        self.d.rectangle([x0 * SS / 100, SS - y1 * SS / 100, x1 * SS / 100, SS - y0 * SS / 100], fill=c + (255,))

    def oval(self, x0, y0, x1, y1, c):
        self.d.ellipse([x0 * SS / 100, SS - y1 * SS / 100, x1 * SS / 100, SS - y0 * SS / 100], fill=c + (255,))

    def poly(self, points, c):
        self.d.polygon([(x * SS / 100, SS - y * SS / 100) for x, y in points], fill=c + (255,))

    def glow(self, x, y, r, c, power=0.8):
        a = np.asarray(self.im).astype(np.float32)
        yy, xx = np.meshgrid(np.arange(SS), np.arange(SS), indexing="ij")
        g = np.exp(-((xx - x * SS / 100) ** 2 + (yy - SS + y * SS / 100) ** 2) / (r * SS / 100) ** 2) * power
        a[..., :3] += g[..., None] * np.array(c, np.float32) * (a[..., 3:] > 0)
        self.im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        self.d = ImageDraw.Draw(self.im)

    def plant(self, x, y, h, seed, pot=(210, 208, 200)):
        r = np.random.default_rng(seed)
        self.box(x - h * 0.10, y, x + h * 0.10, y + h * 0.24, pot)
        for _ in range(26):
            a, l = r.uniform(0.25, 2.9), h * r.uniform(0.35, 0.8)
            tip = (x + np.cos(a) * l * 0.55, y + h * 0.24 + np.sin(a) * l)
            w = h * 0.035
            g = int(r.uniform(45, 105))
            self.poly([(x, y + h * 0.24), ((x + tip[0]) / 2 - w, (y + h * 0.24 + tip[1]) / 2 + w), tip, ((x + tip[0]) / 2 + w, (y + h * 0.24 + tip[1]) / 2 - w)], (g // 2, g, g // 3))


def art(p, x0, y0, x1, y1, seed):
    r = np.random.default_rng(seed)
    p.box(x0 - 0.8, y0 - 0.8, x1 + 0.8, y1 + 0.8, (28, 26, 24))
    p.box(x0, y0, x1, y1, paint(120, 235))
    for _ in range(7):
        a, b = sorted(r.uniform(x0, x1, 2))
        c, d = sorted(r.uniform(y0, y1, 2))
        p.box(a, c, b, d, paint(20, 230))


def rooms():
    sheet = Image.new("RGBA", (CELL * 4, CELL * 4), (30, 28, 26, 0))
    pics = []
    r = np.random.default_rng(99)
    # offices, back walls
    p = Pic((205, 204, 200))                               # lift core with doors and a painting
    p.box(0, 0, 100, 5, (90, 88, 84)); p.box(8, 0, 24, 66, (128, 130, 134)); p.box(15.8, 0, 16.2, 66, (60, 62, 66)); p.box(28, 0, 44, 66, (128, 130, 134)); p.box(35.8, 0, 36.2, 66, (60, 62, 66))
    art(p, 56, 34, 84, 64, 1); p.box(62, 0, 92, 18, (110, 78, 52)); p.plant(95, 0, 42, 4)
    pics.append(p)
    p = Pic((92, 100, 108))                                # glazed meeting rooms along a bright corridor
    for x in range(0, 100, 20):
        p.box(x + 0.8, 4, x + 19.2, 82, (176, 188, 196)); p.box(x + 1.8, 4, x + 18.2, 30, (120, 112, 104)); p.box(x + 4, 38, x + 14, 58, (38, 42, 50))
    p.box(0, 82, 100, 84, (40, 42, 46)); p.box(0, 84, 100, 100, (212, 210, 206))
    pics.append(p)
    p = Pic((222, 220, 214))                               # shelves with files and a pin board
    p.box(4, 0, 52, 72, (112, 86, 62))
    for row in range(5):
        x = 6
        while x < 49:
            w = r.uniform(1.0, 2.6)
            p.box(x, 3 + row * 14, x + w, 3 + row * 14 + r.uniform(8, 11.5), paint(40, 220)); x += w + 0.2
    p.box(60, 30, 95, 68, (246, 246, 242))
    for _ in range(16):
        x, y = r.uniform(61, 90), r.uniform(32, 62)
        p.box(x, y, x + r.uniform(2, 5), y + r.uniform(2, 5), paint(90, 250))
    p.box(60, 0, 95, 20, (188, 186, 180))
    pics.append(p)
    p = Pic((58, 66, 78))                                  # dark accent wall with screens
    p.box(0, 0, 100, 8, (40, 44, 50))
    for x in (10, 40, 70):
        p.box(x, 36, x + 24, 60, (12, 14, 18)); p.box(x + 0.8, 36.8, x + 23.2, 59.2, (70, 128, 168))
        for k in range(5): p.box(x + 3 + k * 3.6, 39, x + 5.4 + k * 3.6, 39 + r.uniform(4, 16), (190, 216, 226))
    p.box(0, 88, 100, 100, (196, 194, 190)); p.plant(4, 0, 46, 9)
    pics.append(p)
    # homes, back walls
    p = Pic((214, 200, 180))
    p.box(0, 0, 100, 4, (240, 236, 228)); art(p, 30, 40, 52, 66, 5); art(p, 56, 46, 68, 64, 6); p.box(76, 0, 94, 72, (236, 232, 224)); p.box(78, 2, 92, 70, (222, 216, 206)); p.oval(89, 33, 91, 35, (120, 100, 60))
    pics.append(p)
    p = Pic((236, 234, 230))                               # kitchen
    p.box(0, 0, 100, 32, (74, 84, 88)); p.box(0, 32, 100, 34.5, (224, 220, 212)); p.box(0, 34.5, 100, 52, (206, 214, 214)); p.box(0, 52, 66, 84, (74, 84, 88))
    for x in range(0, 100, 11): p.box(x, 0, x + 0.5, 32, (44, 50, 54))
    for x in range(0, 66, 11): p.box(x, 52, x + 0.5, 84, (44, 50, 54))
    p.box(80, 0, 97, 72, (184, 186, 190)); p.box(80, 40, 97, 40.8, (90, 92, 96)); p.box(30, 34.5, 42, 42, (30, 30, 34)); p.glow(20, 48, 14, (255, 220, 160), 0.35); p.glow(50, 48, 14, (255, 220, 160), 0.35)
    pics.append(p)
    p = Pic((150, 158, 150))                               # wall of books
    p.box(6, 0, 94, 90, (232, 228, 220))
    for col in range(4):
        for row in range(6):
            x0, y0 = 8 + col * 21.6, 2 + row * 14.6
            p.box(x0, y0, x0 + 20, y0 + 13, (150, 138, 122))
            x = x0 + 0.6
            while x < x0 + r.uniform(9, 18.5):
                w = r.uniform(0.7, 1.8)
                p.box(x, y0, x + w, y0 + r.uniform(7.5, 11.5), paint(30, 215)); x += w + 0.1
    pics.append(p)
    p = Pic((186, 178, 188))                               # bedroom: headboard, curtain, lamps
    p.box(24, 0, 76, 44, (96, 78, 70)); p.box(0, 0, 14, 96, (222, 214, 204))
    for x in range(0, 14, 2): p.box(x, 0, x + 0.7, 96, (190, 180, 170))
    p.box(80, 0, 93, 20, (120, 88, 60)); p.box(85.8, 20, 87.2, 30, (60, 50, 40)); p.poly([(82, 30), (91, 30), (89, 40), (84, 40)], (255, 236, 200)); p.glow(86.5, 35, 20, (255, 200, 130), 0.55); art(p, 38, 54, 62, 74, 8)
    pics.append(p)
    # offices, furniture in front (transparent)
    wood, dark, steel, screen = (150, 118, 84), (34, 36, 40), (132, 136, 142), (120, 160, 190)
    def desk(p, x, w=34, glow=True):
        p.box(x, 22, x + w, 24.5, wood); p.box(x + 1, 0, x + 2.4, 22, steel); p.box(x + w - 2.4, 0, x + w - 1, 22, steel)
        for m in (x + w * 0.22, x + w * 0.62):
            p.box(m - 5.5, 28, m + 5.5, 39, dark); p.box(m - 5, 28.6, m + 5, 38.4, screen if glow and r.random() < 0.6 else (24, 26, 30)); p.box(m - 0.6, 24.5, m + 0.6, 28, dark)
        c = x + w * 0.42
        p.box(c - 5, 12, c + 5, 14.5, dark); p.box(c - 4.4, 15, c + 4.4, 31, (58, 62, 70)); p.box(c - 0.7, 3, c + 0.7, 12, steel); p.box(c - 5, 0.5, c + 5, 2.6, dark)
    p = Pic(); desk(p, 3); desk(p, 52); p.box(43, 0, 47, 32, (190, 192, 190)); pics.append(p)
    p = Pic()                                              # meeting table
    p.box(16, 20, 84, 23, wood); p.box(30, 0, 34, 20, dark); p.box(66, 0, 70, 20, dark)
    for x in (20, 34, 48, 62, 74): p.box(x, 12, x + 7, 32, (52, 56, 64)); p.box(x + 3, 0, x + 4, 12, steel)
    p.box(36, 62, 64, 64, (70, 70, 72)); p.box(49.7, 64, 50.3, 100, (70, 70, 72)); pics.append(p)
    p = Pic(); p.box(0, 0, 100, 19, (206, 204, 198))       # low cabinets with plants and boxes
    for x in range(0, 100, 12): p.box(x, 0, x + 0.6, 19, (150, 148, 142))
    p.plant(12, 19, 34, 21); p.plant(66, 19, 26, 22); p.box(28, 19, 40, 28, (164, 128, 88)); p.box(80, 19, 90, 31, (70, 92, 120)); pics.append(p)
    p = Pic(); desk(p, 30, 40); p.plant(12, 0, 62, 23, (60, 60, 62)); p.box(84, 0, 98, 48, (120, 126, 132))
    for y in (11, 23, 35): p.box(84, y, 98, y + 0.7, (70, 74, 80))
    pics.append(p)
    # homes, furniture
    p = Pic(); p.box(14, 5, 66, 20, (112, 120, 132)); p.box(14, 18, 66, 34, (96, 104, 116)); p.box(11, 4, 18, 26, (104, 112, 124)); p.box(62, 4, 69, 26, (104, 112, 124)); p.box(24, 20, 34, 29, (204, 160, 96)); p.box(50, 20, 59, 28, (222, 216, 204))
    p.box(82.4, 0, 83.6, 54, dark); p.box(78, 0, 88, 1.4, dark); p.poly([(76, 54), (90, 54), (87, 68), (79, 68)], (255, 238, 205)); p.glow(83, 60, 16, (255, 196, 120), 0.6); pics.append(p)
    p = Pic(); p.box(20, 23, 80, 25.5, (126, 90, 60)); p.box(24, 0, 26, 23, (90, 64, 44)); p.box(74, 0, 76, 23, (90, 64, 44))
    for x in (30, 46, 62): p.box(x, 0, x + 1, 20, dark); p.box(x, 14, x + 9, 16, (168, 150, 126)); p.box(x, 16, x + 1.4, 36, (168, 150, 126)); p.box(x + 8, 0, x + 9, 14, dark)
    p.box(49.6, 70, 50.4, 100, dark); p.poly([(38, 60), (62, 60), (54, 70), (46, 70)], (250, 226, 180)); p.glow(50, 60, 15, (255, 200, 130), 0.6); p.plant(50, 25, 16, 31); pics.append(p)
    p = Pic(); p.box(20, 6, 84, 20, (226, 222, 216)); p.box(20, 18, 84, 23, (150, 160, 176)); p.box(18, 0, 86, 8, (92, 68, 50)); p.box(4, 0, 15, 17, (120, 92, 66)); p.box(8.8, 17, 10, 28, dark); p.poly([(5, 28), (14, 28), (12, 37), (7, 37)], (255, 234, 196)); p.glow(9.5, 32, 14, (255, 196, 120), 0.55); pics.append(p)
    p = Pic(); p.box(18, 0, 82, 14, (70, 58, 48)); p.box(26, 20, 74, 48, (10, 11, 14)); p.box(26.8, 20.8, 73.2, 47.2, (54, 84, 120)); p.box(47, 14, 53, 20, dark); p.plant(91, 0, 60, 33); pics.append(p)
    for i, p in enumerate(pics):
        im = shade(p.im, 200 + i).resize((CELL, CELL), Image.LANCZOS)
        if i >= 8:                                         # let the colour bleed past the cut-out edge so that mips stay clean
            soft = im.filter(ImageFilter.GaussianBlur(5))
            a = np.asarray(im).astype(np.float32)
            s = np.asarray(soft).astype(np.float32)
            keep = a[..., 3:] / 255
            a[..., :3] = a[..., :3] * keep + s[..., :3] * (1 - keep)
            im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        sheet.paste(im, (i % 4 * CELL, i // 4 * CELL))
    sheet.save(os.path.join(OUT, "T_TwrRooms.png"))
    print("HV T_TwrRooms", sheet.size)


MAKE = dict(Rooms=rooms, Noise=noise, Brick=brick, Stone=stone, Concrete=concrete, Plain=plain, Roof=roof)
for key in sys.argv[1:] or MAKE:
    MAKE[key]()
