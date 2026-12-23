"""Contact sheet of test shots:  python Scripts/test/sheet.py out.jpg s0 s1 s2 ...  (three to a row)"""
import os
import sys

from PIL import Image

SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Shots")
names, cols, w = sys.argv[2:], min(3, len(sys.argv) - 2), 660
h = w * 9 // 16
sheet = Image.new("RGB", (cols * w, (len(names) + cols - 1) // cols * h))
for i, name in enumerate(names):
    path = os.path.join(SHOTS, name + ".png")
    if os.path.exists(path):
        sheet.paste(Image.open(path).convert("RGB").resize((w, h)), (i % cols * w, i // cols * h))
    else:
        print("missing", name)
sheet.save(os.path.join(SHOTS, sys.argv[1]), quality=90)
