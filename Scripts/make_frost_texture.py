"""Draws the frost that creeps over the street under Frost Nova: python Scripts/make_frost_texture.py  -> SourceArt/FX/Arcana/T_ArFrost.png

R the ferns (their height), G the thin film of ice between them, B grain that sparkles. Ferns grow outwards from the middle and
branch at sixty degrees, like the ice on a window; each one starts where an earlier one ended or in open ground."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = "E:/RPG/SourceArt/FX/Arcana/T_ArFrost.png"
N = 4096
rng = random.Random(12)
sheet = Image.new("L", (N, N), 0)
pen = ImageDraw.Draw(sheet)


def stem(x, y, a, length, width, depth):
    steps = max(6, int(length / 9))
    bend = rng.uniform(-0.5, 0.5) / steps
    step = length / steps
    side = rng.choice((0, 1))
    for i in range(steps):
        k = i / steps
        x2, y2 = x + math.cos(a) * step, y + math.sin(a) * step
        tone = int(255 * (0.55 + 0.45 * (1 - k)) * (1.0, 0.86, 0.68)[depth])
        pen.line((x, y, x2, y2), fill=tone, width=max(1, int(round(width * (1 - 0.75 * k)))))
        if depth < 2 and i > 0:
            reach = length * (0.46 if depth == 0 else 0.34) * (1 - k) ** 0.8 * min(1.0, 0.35 + 3 * k) * rng.uniform(0.6, 1.1)
            if reach > 9:
                for s in ((-1, 1) if depth == 0 else ((-1, 1)[(i + side) % 2],)):
                    stem(x2, y2, a + s * math.radians(60 + rng.uniform(-6, 6)), reach, width * 0.55, depth + 1)
        x, y, a = x2, y2, a + bend + rng.gauss(0, 0.012)


for i in range(1500):
    r = N * 0.5 * math.sqrt(rng.uniform(0.0, 0.92))
    t = i * 2.399963
    out = t + rng.gauss(0, 0.55)
    far = r / (N * 0.5)
    stem(N / 2 + math.cos(t) * r, N / 2 + math.sin(t) * r, out, rng.uniform(150, 420) * (1 - 0.35 * far), rng.uniform(5, 9), 0)

ferns = sheet.resize((N // 2, N // 2), Image.LANCZOS)
M = N // 2
f = np.asarray(ferns, np.float32) / 255
soft = np.asarray(ferns.filter(ImageFilter.GaussianBlur(14)), np.float32) / 255
wide = np.asarray(ferns.filter(ImageFilter.GaussianBlur(60)), np.float32) / 255
grain = np.random.default_rng(3).random((M, M)).astype(np.float32)
flakes = np.asarray(Image.fromarray((grain * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255
flakes = np.clip((flakes - 0.5) * 5 + 0.5, 0, 1)
r = np.clip(f * (0.8 + 0.4 * flakes), 0, 1)
g = np.clip(soft * 1.4 + wide * 0.9, 0, 1)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
Image.fromarray((np.dstack((r, g, flakes)) * 255).astype(np.uint8)).save(OUT)
print("HV frost", OUT, r.mean(), g.mean())
