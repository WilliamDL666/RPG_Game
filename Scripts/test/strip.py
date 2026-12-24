"""Film strips: python Scripts/test/strip.py out.jpg repulsor blink ...  One row per name, from Saved/Shots/p_<name>_0.png .. _5.png."""
import os
import sys

from PIL import Image, ImageDraw

SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Shots")
names, w, h, frames = sys.argv[2:], 640, 360, 6
cols = 3 if len(names) == 1 else frames   # a single power gets a bigger, two-row sheet
if cols == 3:
    w, h = 960, 540
sheet = Image.new("RGB", (w * cols, h * len(names) * (frames // cols)))
draw = ImageDraw.Draw(sheet)
for r, name in enumerate(names):
    for k in range(frames):
        path = os.path.join(SHOTS, "p_%s_%d.png" % (name, k))
        at = (k % cols * w, (r * (frames // cols) + k // cols) * h)
        if os.path.exists(path):
            sheet.paste(Image.open(path).convert("RGB").resize((w, h)), at)
        draw.text((at[0] + w // 2, at[1] + 4), "%s %d" % (name, k), fill=(255, 255, 0))
sheet.save(os.path.join(SHOTS, sys.argv[1]), quality=90)
