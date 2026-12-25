"""Draws the tiling 3D noise the energy powers' dust, air and beams are made of:  python Scripts/make_fx_energy.py
Writes SourceArt/FX/T_EnNoise.png, 128 slices of 128 x 128 laid out 16 x 8. Import with build_fx_energy.py.
R billows (Perlin-Worley)   G fine cells for eroding edges   B wisps (Perlin fbm)   A slow swirl, for bending the others"""
import os

import numpy as np
from PIL import Image

N = 128
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "SourceArt", "FX", "T_EnNoise.png")
axis = (np.arange(N) + 0.5) / N
Z, Y, X = np.meshgrid(axis, axis, axis, indexing="ij")


def perlin(freq, seed):
    rng = np.random.default_rng(seed)
    g = rng.normal(size=(freq, freq, freq, 3)); g /= np.linalg.norm(g, axis=-1, keepdims=True)
    p = [a * freq for a in (Z, Y, X)]
    i = [np.floor(a).astype(int) for a in p]
    f = [a - b for a, b in zip(p, i)]
    s = [a * a * a * (a * (a * 6 - 15) + 10) for a in f]
    total = np.zeros_like(X)
    for c in range(8):
        o = [(c >> k) & 1 for k in range(3)]
        n = g[tuple((i[k] + o[k]) % freq for k in range(3))]
        dot = sum(n[..., k] * (f[k] - o[k]) for k in range(3))
        w = np.prod([s[k] if o[k] else 1 - s[k] for k in range(3)], axis=0)
        total += dot * w
    return total


def worley(freq, seed):
    pts = np.random.default_rng(seed).random((freq, freq, freq, 3))
    p = [a * freq for a in (Z, Y, X)]
    i = [np.floor(a).astype(int) for a in p]
    best = np.full_like(X, 9.0)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                q = pts[(i[0] + a) % freq, (i[1] + b) % freq, (i[2] + c) % freq]
                d = (i[0] + a + q[..., 0] - p[0]) ** 2 + (i[1] + b + q[..., 1] - p[1]) ** 2 + (i[2] + c + q[..., 2] - p[2]) ** 2
                best = np.minimum(best, d)
    return 1 - np.clip(np.sqrt(best), 0, 1)




def stretch(v):
    a, b = np.percentile(v, 0.4), np.percentile(v, 99.6)
    return np.clip((v - a) / (b - a), 0, 1)


def fbm(f, seed, octaves):
    return sum(perlin(f * 2 ** k, seed + k) * 0.5 ** k for k in range(octaves))


wide = stretch(fbm(4, 11, 5))
cells = worley(6, 21) * 0.62 + worley(12, 22) * 0.26 + worley(24, 23) * 0.12
billow = stretch(wide * 0.45 + cells * 0.75)                                # rounded heads with folds between them
fine = stretch(worley(14, 31) * 0.55 + worley(28, 32) * 0.3 + worley(48, 33) * 0.15)
wisps = stretch(fbm(6, 41, 4))
swirl = stretch(perlin(3, 51) + 0.35 * perlin(6, 52))
vol = (np.stack([billow, fine, wisps, swirl], -1) * 255 + 0.5).astype(np.uint8)
sheet = np.zeros((N * 8, N * 16, 4), np.uint8)
for z in range(N):
    r, c = divmod(z, 16)
    sheet[r * N:(r + 1) * N, c * N:(c + 1) * N] = vol[z]
Image.fromarray(sheet, "RGBA").save(OUT)
print("HV noise", OUT, vol.reshape(-1, 4).mean(0))
