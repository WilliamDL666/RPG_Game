"""Paints the tiling textures of the streets into SourceArt/City/Ground (numpy only, everything wraps round).

  python Scripts/make_ground_textures.py [asphalt concrete granite wear macro grime paint preview]

T_Gr_Asphalt_BC / _N    200 cm of rolled asphalt, a millimetre to the pixel. BC alpha = height, so water can fill the gaps between the stones first
T_Gr_Concrete_BC / _N   300 cm of broomed pavement concrete, same layout
T_Gr_Granite_BC / _N    100 cm of flamed granite for kerbs
T_Gr_Wear               2400 cm of road history: R tar sealing, G open cracks (both distance fields, 0.5 = edge, +-12 cm), B age of the patch (0.5 = old road), A oil
T_Gr_Macro              6400 cm: R tone, G low ground (where water stands), B second tone, A streaks along the road
T_Gr_Grime              600 cm of pavement life: R chewing gum, G stains, B cracks (distance field, +-6 cm), A grit
T_Gr_Paint              300 cm of road paint: R how soon each spot wears through, G craquelure (distance field, +-3 cm), B dirt and tyre rubber
build_ground_materials.py imports them."""
import math
import os
import struct
import sys
import zlib

import numpy as np
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "SourceArt", "City", "Ground")
os.makedirs(OUT, exist_ok=True)


# ---------------------------------------------------------------- tools
def save16(name, *planes):
    """16 bit PNG from planes in 0..1 (PIL cannot write colour at that depth)."""
    a = np.stack(planes, -1)
    a = (np.clip(a, 0, 1) * 65535 + 0.5).astype(">u2")
    h, w, c = a.shape
    raw = b"".join(b"\0" + a[y].tobytes() for y in range(h))
    chunk = lambda tag, data: struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    with open(os.path.join(OUT, name + ".png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, {1: 0, 3: 2, 4: 6}[c], 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 5)) + chunk(b"IEND", b""))
    print("HV", name, w, h, c, "mean", ["%.3f" % p.mean() for p in planes])


def save8(name, *planes):
    """Colour goes out with 8 bits: Unreal takes every 16 bit picture for linear light, whatever its sRGB box says."""
    a = (np.clip(np.stack(planes, -1), 0, 1) * 255 + np.random.default_rng(1).random(planes[0].shape)[..., None] * 0.999).astype(np.uint8)
    Image.fromarray(a, "RGBA").save(os.path.join(OUT, name + ".png"))
    print("HV", name, a.shape, "mean", ["%.3f" % p.mean() for p in planes])


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x < 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-6), 1 / 2.4) - 0.055)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def freq(n):
    f = np.fft.fftfreq(n) * n
    return f[None, :n // 2 + 1], f[:, None]


def noise(n, seed, lo, hi, beta=1.0, stretch=(1, 1)):
    """Periodic noise with waves of lo..hi cycles per tile, falling as 1/f^beta; mean 0, deviation 1."""
    rng = np.random.default_rng(seed)
    spec = np.fft.rfft2(rng.standard_normal((n, n)))
    fx, fy = freq(n)
    f = np.sqrt((fx * stretch[0]) ** 2 + (fy * stretch[1]) ** 2)
    keep = np.where(f > 0, np.power(np.maximum(f, 1e-6), -beta), 0) * ss(lo * 0.6, lo, f) * (1 - ss(hi, hi * 1.5, f))
    out = np.fft.irfft2(spec * keep, (n, n))
    out -= out.mean()
    return (out / out.std()).astype(np.float32)


def blur(a, r):
    n = a.shape[0]
    fx, fy = freq(n)
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (math.pi * r / n) ** 2 * (fx ** 2 + fy ** 2)), a.shape).astype(np.float32)


def rank(a):
    """Flattens the histogram to 0..1: a field with an even spread, so a threshold covers a known share."""
    flat = np.argsort(np.argsort(a.ravel()[::16])).astype(np.float32)
    s = np.sort(a.ravel()[::16])
    return np.interp(a, s, np.linspace(0, 1, len(s))).astype(np.float32) if len(flat) else a


def cells(n, count, seed, jitter=0.9, warp=None):
    """Worley noise with count x count cells: distance to the nearest and second point (in cells), and the id of the nearest."""
    rng = np.random.default_rng(seed)
    px, py = (rng.random((count, count)) - 0.5) * jitter + 0.5, (rng.random((count, count)) - 0.5) * jitter + 0.5
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) * (count / n)
    if warp is not None:
        x, y = x + warp[0], y + warp[1]
    ix, iy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    f1, f2 = np.full((n, n), 9, np.float32), np.full((n, n), 9, np.float32)
    who = np.zeros((n, n), np.int32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx, cy = (ix + dx) % count, (iy + dy) % count
            d = np.sqrt((ix + dx + px[cy, cx] - x) ** 2 + (iy + dy + py[cy, cx] - y) ** 2)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d))
            who = np.where(near, cy * count + cx, who)
            f1 = np.where(near, d, f1)
    return f1.astype(np.float32), f2.astype(np.float32), who


def distance(mask, reach):
    """Pixels to the nearest set pixel, wrapping round, exact enough up to reach (jump flooding)."""
    n = mask.shape[0]
    yy, xx = np.mgrid[0:n, 0:n].astype(np.int32)
    far = 1 << 20
    sx, sy = np.where(mask, xx, far), np.where(mask, yy, far)

    def d2(ax, ay):
        dx, dy = np.abs(ax - xx), np.abs(ay - yy)
        dx, dy = np.minimum(dx, np.abs(dx - n)), np.minimum(dy, np.abs(dy - n))
        return np.where(ax >= far, 1e12, dx.astype(np.float32) ** 2 + dy.astype(np.float32) ** 2)
    best = d2(sx, sy)
    step = 1 << int(math.ceil(math.log2(reach)))
    while step:
        for dy in (-step, 0, step):
            for dx in (-step, 0, step):
                if dx or dy:
                    ax, ay = np.roll(sx, (dy, dx), (0, 1)), np.roll(sy, (dy, dx), (0, 1))
                    d = d2(ax, ay)
                    m = d < best
                    best, sx, sy = np.where(m, d, best), np.where(m, ax, sx), np.where(m, ay, sy)
        step //= 2
    return np.sqrt(np.minimum(best, 1e8))


def lines(n, paths, width=1):
    """Draws polylines (pixel units, may run over the border) on a wrapping canvas."""
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    for path in paths:
        xs, ys = [p[0] for p in path], [p[1] for p in path]
        for ox in range(-int(max(xs) // n), 1 - int(min(xs) // n)):
            for oy in range(-int(max(ys) // n), 1 - int(min(ys) // n)):
                d.line([(x + ox * n, y + oy * n) for x, y in path], fill=255, width=width, joint="curve")
    return np.asarray(im) > 0


def wander(rng, at, angle, length, step, turn, drift=0.15):
    """A crack: a walk that wobbles about its heading."""
    path, a, done = [at], angle, 0
    while done < length:
        a += rng.normal(0, turn) - (a - angle) * drift
        s = step * rng.uniform(0.5, 1.5)
        at = (at[0] + math.cos(a) * s, at[1] + math.sin(a) * s)
        path.append(at)
        done += s
    return path


def field(dist, half, reach):
    """Distance field for the shader: 0.5 on the edge, 1 deep inside, 0 far away."""
    return np.clip(0.5 + (half - dist) / (2 * reach), 0, 1)


def normal(h, strength):
    """Surface slopes as x and y in 0..1. h in pixels of height."""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    l = 1 / np.sqrt(gx * gx + gy * gy + 1)
    return -gx * l * 0.5 + 0.5, -gy * l * 0.5 + 0.5, l * 0.5 + 0.5


# ---------------------------------------------------------------- the textures
def asphalt():
    n = 2048
    rng = np.random.default_rng(11)
    warp = lambda s, a: (noise(n, s, 60, 420, 1.0) * a, noise(n, s + 1, 60, 420, 1.0) * a)
    height, look, stone = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    hue = np.zeros((n, n), np.float32)
    # Three sieves of stone: 14 mm, 8 mm and 4 mm. The big ones are rare enough to lie in the small ones like raisins.
    for k, (count, keep, top) in enumerate(((410, 1.0, 0.52), (230, 0.62, 0.78), (140, 0.42, 1.0))):
        f1, f2, who = cells(n, count, 20 + k, 0.95, warp(30 + 2 * k, (0.07, 0.055, 0.045)[k]))
        ids = count * count
        there, tall, light, tint = rng.random(ids) < keep, rng.random(ids), rng.random(ids), rng.random(ids)
        body = ss(0.0, 0.42, f2 - f1) * (0.80 + 0.20 * ss(0.75, 0.0, f1))        # worn tops, rounded shoulders
        h = body * (top * (0.62 + 0.38 * tall[who])) * there[who]
        over = h > height
        height, stone = np.where(over, h, height), np.where(over, body * there[who], stone)
        look, hue = np.where(over, light[who], look), np.where(over, tint[who], hue)
    grain = noise(n, 41, 200, 1000, 0.0)
    height = height + 0.035 * grain + 0.05 * noise(n, 42, 6, 40, 0.8)
    height = np.clip((height - height.min()) / (np.percentile(height, 99.9) - height.min()), 0, 1)
    # Bitumen wraps every stone; traffic rubs it off the tallest ones, and now and then a pale one shows.
    bare = ss(0.42, 0.86, height) * stone
    rock = (0.046 + 0.052 * look + 0.040 * ss(0.90, 1.0, look)) * (1 + 0.13 * grain)     # more contrast than this reads as salt on the road
    bitumen = 0.026 + 0.022 * height + 0.004 * grain
    lum = bitumen * (1 - bare) + rock * bare
    lum *= 1 + 0.05 * noise(n, 43, 10, 60, 0.6)
    warm = (hue - 0.45) * bare
    rgb = [lum * (1 + 0.16 * warm), lum * (1 + 0.02 * warm), lum * (0.985 - 0.20 * warm)]
    save8("T_Gr_Asphalt_BC", *[srgb(c) for c in rgb], height)
    save16("T_Gr_Asphalt_N", *normal(blur(height, 0.6), 4.2))


def concrete():
    n = 2048
    # The broom runs across the walk; sand shows where feet have worn the skin away.
    broom = noise(n, 60, 150, 900, 0.1, (1, 14)) * 0.6 + noise(n, 61, 60, 260, 0.2, (1, 18)) * 0.5
    worn = ss(-0.6, 1.2, noise(n, 62, 2, 14, 1.0))
    f1, f2, who = cells(n, 520, 63)
    ids = np.random.default_rng(64).random((520 * 520, 2))
    sand = ss(0.55, 0.1, f1) * (ids[who, 0] > 0.35)
    f1b, _, whob = cells(n, 150, 65)
    pits = ss(0.20 * ids[whob, 1], 0.0, f1b) * (ids[whob, 0] > 0.72)
    fine = noise(n, 66, 100, 1000, 0.0)
    height = 0.55 + 0.085 * broom * (1 - 0.65 * worn) + 0.10 * (sand - 0.4) * worn + 0.02 * fine + 0.05 * noise(n, 67, 3, 30, 1.0) - 0.42 * pits
    height = np.clip(height, 0, 1)
    lum = 0.300 * (1 + 0.035 * noise(n, 68, 5, 30, 0.8) + 0.050 * noise(n, 69, 30, 260, 0.6) + 0.075 * fine)
    lum *= 1 + 0.10 * (sand * (ids[who, 1] - 0.45)) * (0.4 + worn) + 0.045 * broom * (1.1 - worn)
    lum *= 1 - 0.45 * pits
    lum *= 1 + (0.35 * (ids[who, 1] > 0.93) - 0.42 * (ids[who, 1] < 0.09)) * ss(0.5, 0.2, f1) * (0.35 + 0.65 * worn)      # pepper and salt
    warm = noise(n, 70, 5, 30, 0.8) * 0.008
    save8("T_Gr_Concrete_BC", srgb(lum * (1.03 + warm)), srgb(lum), srgb(lum * (0.93 - warm)), height)
    save16("T_Gr_Concrete_N", *normal(blur(height, 0.7), 5.0))


def granite():
    n = 2048
    rng = np.random.default_rng(80)
    warp = (noise(n, 81, 60, 400, 0.5) * 0.2, noise(n, 82, 60, 400, 0.5) * 0.2)
    lum = np.zeros((n, n), np.float32)
    f1, f2, who = cells(n, 260, 83, 1.0, warp)
    kind = rng.random(260 * 260)
    tone = np.where(kind < 0.30, 0.055, np.where(kind < 0.62, 0.20, 0.31)) * (0.8 + 0.4 * rng.random(260 * 260))   # mica, quartz, feldspar
    lum = tone[who]
    f1c, _, whoc = cells(n, 520, 84, 1.0, warp)
    speck = rng.random(520 * 520) > 0.90
    lum = np.where(speck[whoc] & (f1c < 0.42), 0.035, lum)
    lum = blur(lum.astype(np.float32), 0.8) * (1 + 0.10 * noise(n, 85, 2, 30, 1.0))
    height = np.clip(0.5 + 0.10 * noise(n, 86, 15, 300, 0.8) + 0.10 * (kind[who] - 0.5) + 0.04 * noise(n, 87, 200, 1000, 0), 0, 1)
    save8("T_Gr_Granite_BC", srgb(lum * 0.99), srgb(lum), srgb(lum * 1.02), height)
    save16("T_Gr_Granite_N", *normal(blur(height, 0.8), 6.0))


def wear():
    n, cm = 2048, 2048 / 2400            # pixels per cm
    rng = np.random.default_rng(100)
    # Patches first: rectangular cuts for pipes and cables, sawn square to the road, some of them long trenches. u runs along the road.
    age = np.full((n, n), 0.5, np.float32)
    seam = []
    cuts = [(rng.uniform(0, 2400), rng.uniform(0, 2400), *s, a) for s, a in (
        ((900, 95), 0.22), ((240, 180), 0.12), ((330, 260), 0.78), ((150, 130), 0.30), ((620, 80), 0.68), ((180, 420), 0.26), ((120, 110), 0.15), ((460, 300), 0.62), ((95, 900), 0.34),
        ((260, 120), 0.85), ((110, 90), 0.10))]
    yy, xx = np.mgrid[0:n, 0:n] / cm
    rough_edge = noise(n, 101, 60, 400, 0.6) * 1.1
    for x, y, w, h, a in cuts:
        dx, dy = np.abs((xx - x + 1200) % 2400 - 1200) - w / 2, np.abs((yy - y + 1200) % 2400 - 1200) - h / 2
        inside = np.maximum(dx, dy) + rough_edge < 0
        age = np.where(inside, a, age)
        c = [((x + sx * w / 2) * cm, (y + sy * h / 2) * cm) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
        seam.append(c)
    age = np.clip(age + 0.02 * noise(n, 102, 8, 60, 0.7), 0, 1)
    # Sealed cracks: long ones where the lanes were laid side by side, frost cracks across, and branches off both.
    sealed, open_ = [], []
    for v in (0.12, 0.47, 0.80):
        path = wander(rng, (0, v * n), 0, n * 0.62, 26 * cm, 0.10, 0.35)
        sealed.append(path)
        open_.append(wander(rng, (path[-1][0] + 60 * cm, path[-1][1] + rng.uniform(-10, 10) * cm), 0, n * 0.25, 7 * cm, 0.35, 0.3))
    for _ in range(9):
        at = (rng.uniform(0, n), rng.uniform(0, n))
        path = wander(rng, at, math.pi / 2 + rng.normal(0, 0.12), rng.uniform(280, 1000) * cm, 14 * cm, 0.22, 0.18)
        (sealed if rng.random() < 0.72 else open_).append(path)
        for _ in range(rng.integers(0, 3)):
            q = path[rng.integers(len(path) // 4, len(path))]
            (sealed if rng.random() < 0.5 else open_).append(wander(rng, q, rng.uniform(-0.9, 0.9) + (math.pi if rng.random() < 0.5 else 0), rng.uniform(80, 420) * cm, 11 * cm, 0.35, 0.1))
    for _ in range(26):
        open_.append(wander(rng, (rng.uniform(0, n), rng.uniform(0, n)), rng.uniform(0, 6.28), rng.uniform(50, 260) * cm, 6 * cm, 0.5, 0.05))
    # One patch of crocodile cracking where the road is tired.
    f1, f2, _ = cells(n, 90, 103, 1.0)
    tired = ss(1.5, 2.1, noise(n, 104, 2, 7, 1.0))
    d_tar = distance(lines(n, sealed), 24) / cm
    d_seam = distance(lines(n, seam), 24) / cm
    half = np.maximum(1.6, 3.6 + 0.85 * noise(n, 105, 20, 160, 0.8) + 0.45 * noise(n, 106, 160, 700, 0.3))
    brushed = ss(-0.9, 0.2, noise(n, 107, 4, 20, 0.8)) * 30       # the brush skipped: no seal along parts of a patch seam
    tar = np.maximum(field(d_tar, half, 12), field(d_seam, half * 0.75 + brushed - 30, 12))
    d_open = np.minimum(distance(lines(n, open_), 24) / cm, d_seam + 0.2)
    croc = (f2 - f1) * (2400 / 90) * 0.5 + (1 - tired) * 30
    crack = np.maximum(field(d_open, 0.42 + 0.35 * noise(n, 108, 30, 300, 0.5), 12), field(croc, 0.35, 12))
    # Oil: drips that merged into blots, and trails of single drops.
    oil = np.zeros((n, n), np.float32)
    for count, seed, size in ((40, 110, 0.42), (90, 111, 0.36), (220, 112, 0.30)):
        f1, _, who = cells(n, count, seed, 0.9, (noise(n, seed + 20, 30, 300, 0.8) * 0.08, noise(n, seed + 30, 30, 300, 0.8) * 0.08))
        r = np.random.default_rng(seed).random((count * count, 2))
        oil = np.maximum(oil, ss(size * r[who, 0], size * r[who, 0] * 0.35, f1) * (r[who, 1] > 0.55) * (0.35 + 0.65 * r[who, 1]))
    oil = np.clip(oil * 0.9 + 0.35 * ss(0.4, 2.0, noise(n, 113, 4, 60, 1.0, (1, 0.35))), 0, 1)
    save16("T_Gr_Wear", tar, crack, age, oil)


def macro():
    n = 1024
    tone = noise(n, 120, 1, 60, 1.15) * 0.75 + noise(n, 121, 2, 40, 1.0, (1, 0.18)) * 0.65
    second = noise(n, 122, 2, 90, 1.1)
    # Low ground: broad sags and small birdbaths, drawn out along the road a little.
    low = noise(n, 123, 3, 14, 0.9, (1, 0.5)) * 0.75 + noise(n, 124, 14, 60, 1.0, (1, 0.6)) * 0.62 + noise(n, 125, 60, 300, 1.0) * 0.22
    streak = noise(n, 126, 4, 120, 0.8, (1, 0.06))
    g = lambda a: np.clip(0.5 + a / a.std() * 0.17, 0, 1)
    save16("T_Gr_Macro", g(tone), rank(low), g(second), g(streak))


def grime():
    n, cm = 2048, 2048 / 600
    rng = np.random.default_rng(140)
    wob = (noise(n, 141, 40, 140, 1.0) * 0.022, noise(n, 142, 40, 140, 1.0) * 0.022)
    gum = np.zeros((n, n), np.float32)
    for count, seed, lo, hi, share in ((40, 143, 0.10, 0.17, 0.62), (64, 144, 0.09, 0.15, 0.80)):    # spots of 2 to 5 cm, most of them years old
        f1, _, who = cells(n, count, seed, 1.0, wob)
        r = np.random.default_rng(seed).random((count * count, 3))
        size = lo + (hi - lo) * r[who, 0]
        gum = np.maximum(gum, ss(size, size * 0.72, f1) * (r[who, 1] > share) * (0.45 + 0.55 * r[who, 2]))
    gum *= ss(-1.6, 0.2, noise(n, 146, 1, 5, 1.0))
    blots = ss(0.5, 2.2, noise(n, 147, 2, 40, 1.1)) * 0.8
    drips = np.zeros((n, n), np.float32)
    for count, seed in ((14, 148), (30, 149)):
        f1, _, who = cells(n, count, seed, 0.9, (noise(n, seed + 9, 20, 300, 0.9) * 0.10, noise(n, seed + 19, 20, 300, 0.9) * 0.10))
        r = np.random.default_rng(seed).random((count * count, 2))
        size = 0.10 + 0.22 * r[who, 0]
        ring = ss(size, size * 0.93, f1) * (0.35 + 0.65 * ss(size * 0.78, size * 0.97, f1))     # spilt coffee dries darkest at its rim
        drips = np.maximum(drips, ring * (r[who, 1] > 0.80))
    stains = np.clip(blots + 0.7 * drips, 0, 1)
    crack = [wander(rng, (rng.uniform(0, n), rng.uniform(0, n)), rng.uniform(0, 6.28), rng.uniform(60, 260) * cm, 5 * cm, 0.42, 0.06) for _ in range(9)]
    d = distance(lines(n, crack), 24) / cm
    grit = ss(0.9, 2.6, noise(n, 150, 200, 900, 0.1)) * ss(-0.4, 1.4, noise(n, 151, 3, 30, 1.0))
    save16("T_Gr_Grime", gum, stains, field(d, 0.16 + 0.10 * noise(n, 152, 30, 300, 0.4), 6), grit)


def paint():
    n, cm = 2048, 2048 / 300
    # Thermoplastic wears through in flakes: large thin areas, small chips, and along its own craquelure.
    f1, f2, who = cells(n, 46, 160, 1.0, (noise(n, 161, 30, 300, 0.7) * 0.10, noise(n, 162, 30, 300, 0.7) * 0.10))
    r = np.random.default_rng(163).random(46 * 46)
    flake = r[who] * ss(0.0, 0.10, f2 - f1)
    soft = rank(noise(n, 164, 2, 24, 1.0))
    chips = rank(noise(n, 165, 30, 260, 0.6))
    fine = rank(noise(n, 166, 200, 900, 0.1))
    last = rank(0.42 * soft + 0.22 * flake + 0.26 * chips + 0.14 * fine)
    crack = np.where(r[who] < 0.75, (f2 - f1) * (300 / 46) * 0.5, 9)
    dirt = np.clip(0.42 + 0.13 * noise(n, 167, 2, 40, 1.0) + 0.13 * noise(n, 168, 6, 200, 0.6, (1, 0.05)) + 0.05 * noise(n, 169, 200, 900, 0), 0, 1)
    save16("T_Gr_Paint", last, field(crack, 0.10, 3), dirt)


def preview():
    """Everything at a glance: Saved/Look/ground_textures.jpg"""
    names = [f[:-4] for f in sorted(os.listdir(OUT)) if f.startswith("T_Gr") and f.endswith(".png")]
    tile, sheet = 640, None
    look = os.path.join(OUT, "..", "..", "..", "Saved", "Look")
    look = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Saved", "Look")
    os.makedirs(look, exist_ok=True)
    cells_ = []
    for name in names:
        im = Image.open(os.path.join(OUT, name + ".png"))
        a = read16(os.path.join(OUT, name + ".png"))
        crop = a[:tile, :tile] if name.split("_")[2] in ("Asphalt", "Concrete", "Granite") else a[::max(1, a.shape[0] // tile), ::max(1, a.shape[0] // tile)][:tile, :tile]
        cells_.append((name, crop[..., :3]))
        if a.shape[2] == 4:
            cells_.append((name + ".A", np.repeat(crop[..., 3:4], 3, -1)))
        if name.split("_")[2] in ("Wear", "Macro", "Grime", "Paint"):
            for k, ch in enumerate("RGB"):
                cells_.append((name + "." + ch, np.repeat(crop[..., k:k + 1], 3, -1)))
    cols = 5
    sheet = Image.new("RGB", (cols * tile, (len(cells_) + cols - 1) // cols * tile))
    d = ImageDraw.Draw(sheet)
    for i, (name, c) in enumerate(cells_):
        sheet.paste(Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)), (i % cols * tile, i // cols * tile))
        d.text((i % cols * tile + 8, i // cols * tile + 6), name, fill=(255, 255, 0))
    sheet.save(os.path.join(look, "ground_textures.jpg"), quality=90)


def read16(path):
    data = open(path, "rb").read()
    w, h, _, kind = struct.unpack(">IIBB", data[16:26])
    c, at, body = {0: 1, 2: 3, 6: 4}[kind], 8, b""
    while at < len(data):
        size, tag = struct.unpack(">I4s", data[at:at + 8])
        if tag == b"IDAT":
            body += data[at + 8:at + 8 + size]
        at += size + 12
    if data[24] == 8:
        return np.asarray(Image.open(path)).astype(np.float32).reshape(h, w, c) / 255
    raw = np.frombuffer(zlib.decompress(body), np.uint8).reshape(h, 1 + w * c * 2)[:, 1:]
    return np.ascontiguousarray(raw).view(">u2").reshape(h, w, c).astype(np.float32) / 65535


if __name__ == "__main__":
    for job in sys.argv[1:] or ("asphalt", "concrete", "granite", "wear", "macro", "grime", "paint", "preview"):
        globals()[job]()
