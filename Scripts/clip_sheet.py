"""Stick-figure strips of measured clips (Saved/clips.json from retarget_more.py): python clip_sheet.py out.png name [name...]
Side view, facing right, one figure every 4 frames (at 60 per second); red marks the limb at full stretch."""
import json, sys
from PIL import Image, ImageDraw

d = json.load(open("Saved/clips.json"))
J = {n: i for i, n in enumerate(d["_joints"])}
LIMBS = [("pelvis", "spine_03"), ("spine_03", "neck_01"), ("neck_01", "head")] + [(a + s, b + s) for s in ("_l", "_r") for a, b in (
    ("upperarm", "lowerarm"), ("lowerarm", "hand"), ("thigh", "calf"), ("calf", "foot"), ("foot", "ball"))] + [
    ("neck_01", "upperarm_l"), ("neck_01", "upperarm_r"), ("pelvis", "thigh_l"), ("pelvis", "thigh_r")]
names = sys.argv[2:]
CW, CH, PER = 62, 118, 32
rows = sum(-(-len(d[n]) // (2 * PER)) for n in names)
im = Image.new("RGB", (CW * PER, CH * rows), "white")
dr = ImageDraw.Draw(im)
r = 0
for n in names:
    for k, f in enumerate(range(0, len(d[n]), 2)):
        pose, cx, base = d[n][f], (k % PER) * CW + 30, (r + k // PER) * CH + CH - 6
        px = pose[J["pelvis"]][1]
        at = lambda j: (cx + (pose[J[j]][1] - px) * 0.42 + pose[J[j]][0] * 0.1, base - pose[J[j]][2] * 0.46)
        for a, b in LIMBS:
            dr.line([at(a), at(b)], fill=(30, 80, 220) if b.endswith("_l") else (220, 60, 30) if b.endswith("_r") else (20, 20, 20), width=3 if "_" in b else 4)
        x, y = at("head"); dr.ellipse([x - 5, y - 8, x + 5, y + 3], fill=(20, 20, 20))
        dr.text((cx - 28, base - CH + 8), str(f * 2) if k else n + " 0", fill=(0, 0, 0))
    r += -(-len(d[n]) // (2 * PER))
im.save(sys.argv[1])
