"""Paints the three small textures of the car interiors (blender_build_cabs.py, build_cab_materials.py). Plain Python with numpy and Pillow.

  python Scripts/make_cab_textures.py        writes SourceArt/City/Cars/Cab/T_CabHide.png, T_CabWeave.png, T_CabGlyphs.png

T_CabHide    RG slope of leather grain (tile 10 cm), B its creases, A soft clouds for wear and wood
T_CabWeave   RG slope of a woven cloth (tile 5 cm), B its gaps, A finger marks and dust
T_CabGlyphs  distance to the outline of digits and signs, 8 x 4 cells of 128 pixels, 0.5 = the outline, 1/32 per pixel
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SourceArt", "City", "Cars", "Cab")
N = 1024
rng = np.random.default_rng(11)
Y, X = np.mgrid[0:N, 0:N] / N


def cells(k, warp=0.0, seed=0, stretch=(1, 1)):
    """Distances to the nearest and second nearest point of a jittered grid that repeats, and a number per cell."""
    r = np.random.default_rng(seed)
    kx, ky = int(k * stretch[0]), int(k * stretch[1])
    jx, jy, tag = r.random((ky, kx)) * 0.86 + 0.07, r.random((ky, kx)) * 0.86 + 0.07, r.random((ky, kx))
    u, v = X, Y
    if warp:
        u, v = u + warp * (cloud(6, 3, seed + 1) - 0.5), v + warp * (cloud(6, 3, seed + 2) - 0.5)
    u, v = u * kx, v * ky
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    a, b, t = np.full((N, N), 9.0), np.full((N, N), 9.0), np.zeros((N, N))
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx, cy = (iu + dx) % kx, (iv + dy) % ky
            d = np.hypot(iu + dx + jx[cy, cx] - u, iv + dy + jy[cy, cx] - v)
            near = d < a
            b = np.where(near, a, np.minimum(b, d))
            t = np.where(near, tag[cy, cx], t)
            a = np.minimum(a, d)
    return a, b, t


def cloud(k, octaves=4, seed=0):
    """Smooth noise that repeats, 0..1."""
    r = np.random.default_rng(seed)
    out, amp = np.zeros((N, N)), 1.0
    for o in range(octaves):
        n = k * 2 ** o
        g = r.random((n, n))
        u, v = X * n, Y * n
        iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
        f, h = u - iu, v - iv
        f, h = f * f * f * (f * (f * 6 - 15) + 10), h * h * h * (h * (h * 6 - 15) + 10)
        p = lambda a, b: g[(iv + b) % n, (iu + a) % n]
        out += amp * ((p(0, 0) * (1 - f) + p(1, 0) * f) * (1 - h) + (p(0, 1) * (1 - f) + p(1, 1) * f) * h)
        amp *= 0.5
    return (out - out.min()) / (out.max() - out.min())


def slope(h, strength):
    """Tangent space normal of a height field (pixels) as two channels round 0.5."""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 * strength
    k = 1 / np.sqrt(gx * gx + gy * gy + 1)
    return -gx * k * 0.5 + 0.5, gy * k * 0.5 + 0.5       # Unreal: green points down the picture, v up


def save(name, *ch):
    a = np.stack([np.clip(c * 255 + 0.5, 0, 255).astype(np.uint8) for c in ch], -1)
    Image.fromarray(a, "RGBA" if len(ch) == 4 else "RGB").save(os.path.join(OUT, name))
    print("wrote", name)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hide():
    a, b, tag = cells(74, 0.016, 3)                       # pebbles of 1.3 mm
    edge = b - a
    dome = np.sqrt(smooth(0.0, 0.62, edge))
    a2, b2, _ = cells(27, 0.03, 9)                        # and the finer folds between groups of them
    fold = smooth(0.0, 0.16, b2 - a2)
    h = dome * (0.75 + 0.35 * tag) - 0.35 * (1 - fold) + 0.5 * cloud(9, 3, 21)
    pore = (cloud(150, 1, 8) > 0.90) * 0.10
    h = h - pore
    nx, ny = slope(h * 5.2, 1.0)
    save("T_CabHide.png", nx, ny, 0.35 + 0.65 * np.minimum(dome, 0.4 + 0.6 * fold), cloud(4, 6, 30))


def weave():
    k = 48                                                # threads over 5 cm: about a millimetre each
    u, v = X * k + 0.10 * (cloud(24, 2, 40) - 0.5), Y * k + 0.10 * (cloud(24, 2, 41) - 0.5)
    iu, iv = np.floor(u).astype(int) % k, np.floor(v).astype(int) % k
    f, g = u - np.floor(u) - 0.5, v - np.floor(v) - 0.5
    over = (iu + iv) % 4 < 2                              # a two by two twill
    warp = np.sqrt(np.clip(1 - (2 * f) ** 2, 0, 1)) * (0.55 + 0.45 * np.cos(g * np.pi))
    weft = np.sqrt(np.clip(1 - (2 * g) ** 2, 0, 1)) * (0.55 + 0.45 * np.cos(f * np.pi))
    h = np.where(over, np.maximum(warp, weft * 0.55), np.maximum(weft, warp * 0.55))
    twist = np.where(over, np.sin((g * 3 + f * 1.4) * 2 * np.pi), np.sin((f * 3 + g * 1.4) * 2 * np.pi)) * 0.07
    hair = cloud(170, 2, 44) * 0.22
    h = h * 1.0 + twist + hair
    nx, ny = slope(h * 7.5, 1.0)
    # Finger marks: short smears, and specks of dust.
    r = np.random.default_rng(5)
    s = np.zeros((N, N))
    for _ in range(46):
        x, y, t, l, w = r.random(), r.random(), r.uniform(0, 3.14), r.uniform(0.02, 0.10), r.uniform(0.008, 0.020)
        dx, dy = (X - x + 0.5) % 1 - 0.5, (Y - y + 0.5) % 1 - 0.5
        p, q = dx * np.cos(t) + dy * np.sin(t), -dx * np.sin(t) + dy * np.cos(t)
        s = np.maximum(s, np.exp(-(p / l) ** 2 - (q / w) ** 2) * r.uniform(0.3, 1))
    s = s * (0.45 + 0.55 * cloud(60, 3, 50)) + 0.35 * cloud(5, 5, 51) ** 2
    a, _, tag = cells(120, 0, 60)
    s = np.maximum(s, (tag > 0.90) * smooth(0.14, 0.05, a) * 0.8)
    save("T_CabWeave.png", nx, ny, 0.25 + 0.75 * smooth(0.25, 0.85, h), np.clip(s, 0, 1))


# ---- the instrument's signs. Cells from the top left: 0-9, then the ones below.
SIGNS = list("0123456789") + ["km/h", "%", "km", "P", "R", "N", "D", "bolt", "boost", "car", "lamp", "nav", "belt", "lock", ":", "°"]


def drawn(sign, S=1024):
    """One sign, large, black on white."""
    im = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(im)
    c = S / 2
    if sign in ("bolt", "boost", "car", "lamp", "nav", "belt", "lock"):
        k = S / 128
        P = lambda *q: [(x * k, y * k) for x, y in q]
        if sign == "bolt":
            d.polygon(P((74, 20), (38, 70), (60, 70), (52, 108), (92, 54), (68, 54)), fill=255)
        elif sign == "boost":
            for o in (-20, 4, 28):
                d.polygon(P((36 + o, 32), (48 + o, 32), (70 + o, 64), (48 + o, 96), (36 + o, 96), (58 + o, 64)), fill=255)
        elif sign == "nav":
            d.polygon(P((64, 16), (100, 104), (64, 84), (28, 104)), fill=255)
        elif sign == "car":           # seen from behind
            d.rounded_rectangle((22 * k, 56 * k, 106 * k, 94 * k), 10 * k, fill=255)
            d.polygon(P((36, 58), (46, 32), (82, 32), (92, 58)), fill=255)
            d.polygon(P((45, 56), (52, 39), (76, 39), (83, 56)), fill=0)
            d.rectangle((28 * k, 90 * k, 42 * k, 104 * k), fill=255)
            d.rectangle((86 * k, 90 * k, 100 * k, 104 * k), fill=255)
            d.rounded_rectangle((29 * k, 65 * k, 44 * k, 74 * k), 4 * k, fill=0)
            d.rounded_rectangle((84 * k, 65 * k, 99 * k, 74 * k), 4 * k, fill=0)
        elif sign == "lamp":          # dipped beam
            d.pieslice((52 * k, 30 * k, 116 * k, 98 * k), -90, 90, fill=255)
            d.rectangle((70 * k, 30 * k, 85 * k, 98 * k), fill=255)
            for y in (36, 54, 72, 90):
                d.line(P((56, y), (20, y + 10)), fill=255, width=int(7 * k))
        elif sign == "belt":
            d.ellipse((50 * k, 16 * k, 78 * k, 44 * k), fill=255)
            d.polygon(P((42, 52), (86, 52), (92, 108), (36, 108)), fill=255)
            d.line(P((82, 48), (38, 100)), fill=0, width=int(8 * k))
        elif sign == "lock":
            d.rounded_rectangle((32 * k, 56 * k, 96 * k, 108 * k), 8 * k, fill=255)
            d.arc((42 * k, 20 * k, 86 * k, 84 * k), 180, 360, fill=255, width=int(10 * k))
        return np.asarray(im) > 127
    size = 860 if len(sign) == 1 and sign not in "%°" else 420 if len(sign) > 2 else 560
    f = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", size)
    try:
        f.set_variation_by_axes([460 if sign.isdigit() else 520, 88])        # weight, width
    except OSError:
        pass
    box = d.textbbox((0, 0), "0" if sign.isdigit() else sign, font=f, anchor="ms")
    d.text((c, c + (box[3] - box[1]) / 2 if sign != ":" else c + 300), sign, font=f, fill=255, anchor="ms")
    return np.asarray(im) > 127


def glyphs():
    C, S = 128, 1024
    sheet = np.zeros((4 * C, 8 * C))
    q = (np.arange(C) + 0.5) * S / C
    gx, gy = np.meshgrid(q, q)
    for i, sign in enumerate(SIGNS):
        m = drawn(sign)
        edge = np.zeros_like(m)
        edge[1:] |= m[1:] != m[:-1]
        edge[:, 1:] |= m[:, 1:] != m[:, :-1]
        ey, ex = np.nonzero(edge)
        pts = np.stack((ex, ey), 1)[::3]
        best = np.full((C, C), 1e9)
        for k in range(0, len(pts), 400):
            p = pts[k:k + 400]
            best = np.minimum(best, np.sqrt(((gx[..., None] - p[:, 0]) ** 2 + (gy[..., None] - p[:, 1]) ** 2).min(-1)))
        inside = m[np.clip(gy.astype(int), 0, S - 1), np.clip(gx.astype(int), 0, S - 1)]
        dist = np.where(inside, best, -best) * C / S
        r, c = divmod(i, 8)
        sheet[r * C:(r + 1) * C, c * C:(c + 1) * C] = np.clip(0.5 + dist / 32, 0, 1)
    Image.fromarray((sheet * 255 + 0.5).astype(np.uint8), "L").save(os.path.join(OUT, "T_CabGlyphs.png"))
    print("wrote T_CabGlyphs.png:", {s: i for i, s in enumerate(SIGNS)})


os.makedirs(OUT, exist_ok=True)
hide()
weave()
glyphs()
