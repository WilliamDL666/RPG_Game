"""Turns the raw flipbook from blender_sim_blast.py into the game's texture and a coloured preview.
   python Scripts/pack_blast.py <raw.npy> SourceArt/FX/T_Blast.png [preview.jpg]"""
import sys

import numpy as np
from PIL import Image

raw = np.load(sys.argv[1])[::-1]
tile = raw.shape[0] // 8
print("max", raw.reshape(-1, 4).max(0))
fire = np.clip(raw[..., 0] / np.percentile(raw[..., 0][raw[..., 0] > 0.02], 99.3), 0, 1) ** 0.5   # stored as a square root: more steps in the dim end
alpha = np.clip(raw[..., 3], 0, 1)
safe = np.maximum(alpha, 0.02)
key = np.clip(raw[..., 1] / safe / 1.5, 0, 1)
sky = np.clip(raw[..., 2] / safe / 0.9, 0, 1)
# Fade whatever reaches the edge of its cell, so no sprite shows a cut side.
x = np.abs((np.arange(tile) + 0.5) / tile * 2 - 1)
edge = np.clip((1 - x) / 0.16, 0, 1)
edge = np.tile(np.minimum.outer(edge, edge), (8, 8))
edge = edge * edge * (3 - 2 * edge)
image = np.dstack([fire * edge, key, sky, alpha * edge])
Image.fromarray((image * 255 + 0.5).astype(np.uint8), "RGBA").save(sys.argv[2])
if len(sys.argv) > 3:
    heat = (image[..., 0] ** 2)[..., None]
    hot = np.concatenate([np.clip(heat * 5, 0, 9), heat ** 1.5 * 4, heat ** 3 * 4], -1)
    smoke = (image[..., 1:2] * np.array([1, .9, .8]) * .35 + image[..., 2:3] * np.array([.5, .65, .9]) * .2) * image[..., 3:4]
    back = np.array([.25, .3, .36])
    c = back * (1 - image[..., 3:4]) + smoke + hot
    c = c / (1 + c * .6) * 1.25
    pick = [1, 3, 5, 8, 12, 17, 24, 32, 42, 52]
    cells = [c[f // 8 * tile:(f // 8 + 1) * tile, f % 8 * tile:(f % 8 + 1) * tile] for f in pick]
    strip = np.vstack([np.hstack(cells[:5]), np.hstack(cells[5:])])
    Image.fromarray((np.clip(strip, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).save(sys.argv[3], quality=92)
