"""Turns the renders of blender_sim_fx.py into the game's textures, and a lit preview.

  python Scripts/pack_fx.py <raw.npz> <Name> <folder> [preview.jpg]

  T_<Name>_A: R = heat (square root), G = lit from above, B = lit from the left, A = opacity
  T_<Name>_B: R = lit from the right, G = lit from below, B = lit from the camera, A = 255
  T_<Name>_M: R, G = how far the picture moves by the next frame, 0.5 = still, full scale = MOTION of a cell
"""
import sys

import numpy as np
from PIL import Image

MOTION = 0.03
raw = np.load(sys.argv[1])
name, folder = sys.argv[2:4]
one, two, flow = (raw[k].astype(np.float32) for k in ("one", "two", "flow"))
n, tile = one.shape[:2]
alpha = np.clip((one[..., 3] + two[..., 3]) / 2, 0, 1)

lit = np.maximum(alpha, 0.03)[..., None]
light = np.concatenate([one[..., 1:3], two[..., :3]], -1) / lit
light = np.clip(light / np.percentile(light[alpha > 0.3], 99.5), 0, 1)
fire = one[..., 0]
fire = np.clip(fire / max(1e-6, np.percentile(fire[fire > 0.02], 99.0)) if (fire > 0.02).any() else fire * 0, 0, 1) ** 0.5
move = np.where(flow[..., 2:3] > 0.02, flow[..., :2] / np.maximum(flow[..., 2:3], 0.02) - 0.5, 0) / 0.02   # metres a second, more or less


def sample(img, x, y):
    s = img.shape[0]
    x, y = np.clip(x, 0, s - 1.001), np.clip(y, 0, s - 1.001)
    i, j = x.astype(int), y.astype(int)
    f, g = x - i, y - j
    return (img[j, i] * (1 - f) + img[j, i + 1] * f) * (1 - g) + (img[j + 1, i] * (1 - f) + img[j + 1, i + 1] * f) * g


def fit(img, s):
    """Any square picture at another size: averaged down, or the nearest pixel."""
    k = img.shape[0] // s
    if k > 1 and img.shape[0] == k * s:
        return img.reshape(s, k, s, k, -1).mean((1, 3)).squeeze()
    i = (np.arange(s) * img.shape[0] / s).astype(int)
    return img[i][:, i]


# The simulation's units are not the picture's: find the scale at which warping one frame best gives the next.
small = min(tile, 128)
grid = np.arange(small, dtype=np.float32)
gx, gy = np.meshgrid(grid, grid)
frames = [3, 6, 10, 15, 22, 30] if n > 30 else [2, 4]
best = (9e9, 0)
base = 0
for k in np.linspace(0, 0.012, 49):
    err = 0
    for f in frames:
        a, b = fit(light[f, ..., 0] * alpha[f], small), fit(light[f + 1, ..., 0] * alpha[f + 1], small)
        v = fit(move[f], small) * k * small
        err += np.mean((sample(a, gx - v[..., 0], gy + v[..., 1]) - b) ** 2)
    base = err if k == 0 else base
    best = min(best, (err, k))
print(name, "motion scale %.5f, error %.3g instead of %.3g, fastest %.3f of a cell" % (best[1], best[0], base, np.percentile(np.abs(move), 99) * best[1]))
move = np.clip(move * best[1] / MOTION, -1, 1)

if n > 64:
    # A loop: the frames past the end melt into the first ones.
    over = n - 64
    for i in range(over):
        w = (i + 0.5) / over
        for layer in (light, fire, alpha, move):
            layer[i] = layer[i] * w + layer[64 + i] * (1 - w)
    light, fire, alpha, move = light[:64], fire[:64], alpha[:64], move[:64]

x = np.abs((np.arange(tile) + 0.5) / tile * 2 - 1)
edge = np.clip((1 - x) / 0.14, 0, 1)
edge = np.minimum.outer(edge, edge)
if n > 64:
    edge[tile // 2:] = np.minimum(np.clip((1 - x) / 0.14, 0, 1), 1)[None]   # a fire may stand on the bottom edge
    edge[-max(2, tile // 32):] *= np.linspace(1, 0, max(2, tile // 32))[:, None]
edge = (edge * edge * (3 - 2 * edge))[None]
fire, alpha = fire * edge, alpha * edge


def sheet(cells):
    s = cells.shape[1]
    return cells.reshape(8, 8, s, s, -1).transpose(0, 2, 1, 3, 4).reshape(8 * s, 8 * s, -1)


def save(kind, *layers):
    img = sheet(np.concatenate([l if l.ndim == 4 else l[..., None] for l in layers], -1))
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save("%s/T_%s_%s.png" % (folder, name, kind))


save("A", fire, light[..., :2], alpha)
save("B", light[..., 2:5], np.ones_like(alpha))
save("M", move * 0.5 + 0.5, np.zeros_like(move[..., 0]), np.ones_like(move[..., 0]))

if len(sys.argv) > 4:
    def black_body(heat):
        k = 1000 + 1500 * heat[..., None]
        wave = np.array([0.610, 0.550, 0.465])
        planck = lambda t: wave ** -5 / np.exp(14.388 / (wave * t / 1000))
        return planck(k) / planck(2400.0)[0] * 7
    pick = [1, 3, 5, 8, 12, 16, 21, 28, 38, 52]
    f = fire[pick]
    # A sun up on the left, sky from above, the fire's own light from below.
    smoke = light[pick][..., 1:2] * np.array([1.5, 1.35, 1.1]) + light[pick][..., 0:1] * np.array([.75, .8, .9]) + light[pick][..., 4:5] * .12 * np.array([.8, .9, 1.1])
    smoke = smoke * (np.array([.42, .36, .29]) if name == "Dust" else np.array([.07, .065, .06])) * alpha[pick][..., None]
    back = np.array([.20, .26, .34])
    c = back * (1 - alpha[pick][..., None]) + smoke + black_body(f) * (f[..., None] > 0.02)
    c = np.clip(c * (2.51 * c + .03) / (c * (2.43 * c + .59) + .14), 0, 1) ** (1 / 2.2)
    strip = np.vstack([np.hstack(list(c[:5])), np.hstack(list(c[5:]))])
    Image.fromarray((strip * 255).astype(np.uint8)).save(sys.argv[4], quality=93)
