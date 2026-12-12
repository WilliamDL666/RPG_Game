"""Cuts the delivered UI concept sheets (SourceArt/UI/New) into game textures with transparent backgrounds.

  python E:/RPG/Scripts/slice_ui_skin.py            # writes SourceArt/UI/T_*.png
  python E:/RPG/Scripts/slice_ui_skin.py --preview  # only numbers the pieces found on each sheet (Saved/Inspect)

The element sheets are separate pieces on black. Pieces are found as connected bright regions, numbered left
to right, top to bottom, and the ones the HUD uses are named in PIECES below. Black becomes transparency
(dark glass interiors stay mostly opaque, glows fade out). Icons are the white glyphs only, so the HUD can tint
them. Portraits are cut to the HUD's hexagon. import_ui_textures.py then brings everything into /Game/UI.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

SRC = "E:/RPG/SourceArt/UI/New"
OUT = "E:/RPG/SourceArt/UI"
INSPECT = "E:/RPG/Saved/Inspect"

# Sheet -> names for the pieces in reading order (None = not used).
PIECES = {
    "06-panel-frames.png": ["Skin_Panel", "Skin_Banner", "Skin_Tooltip", ["Skin_Card", "Skin_CardHover", "Skin_CardSelected"],
                            "Skin_HexActive", "Skin_Minimap", "Skin_HexIdle"],
    "07-bars-gauges.png": ["Skin_BarFrame", "Skin_RingEmpty", "Skin_RingFull", "Skin_FillRed", "Skin_SegFrame", "Skin_FillCyan",
                           "Skin_RingGoldEmpty", "Skin_RingGoldFull", "Skin_FillOrange", "Skin_ThinFrame", "Skin_ThinRed"],
    "08-ability-buttons.png": ["Skin_BtnReady", "Skin_BtnCooldown", ["Skin_BtnDisabled", "Skin_BtnUltimate"], "Skin_KeyCap", "Skin_PadCap",
                               "Skin_BtnGlow"],
}
# (A list in place of a name: neighbours whose glows touch were found as one piece; it is split evenly, left to right.)

# Sheets cut by fixed pixel boxes (left, top, right, bottom).
BOXES = {
    "11-hud-small-elements.png": {
        "Skin_Crosshair": (956, 436, 1088, 548), "Skin_HitMarker": (1156, 444, 1260, 540), "Skin_Waypoint": (1332, 436, 1440, 544),
        "Skin_Warning": (960, 564, 1108, 676), "Skin_ThreatArc": (1172, 556, 1440, 644), "Skin_PlayerArrow": (960, 692, 1040, 772),
        "Skin_EnemyDot": (1100, 700, 1168, 764), "Skin_CheckEmpty": (1244, 696, 1320, 772), "Skin_CheckOn": (1372, 692, 1460, 776),
        "Skin_Pin": (1344, 808, 1484, 968), "Skin_ObjRow": (28, 472, 868, 620), "Skin_ObjRowActive": (24, 632, 872, 776),
        "Skin_Tag": (936, 820, 1308, 956),
    },
}

# Icon sheets: cell boxes as fractions of the sheet (left, top, right, bottom), in the order of the names.
ICONS = {
    "09-icons-01-11.png": (
        ["WebPull", "WebDash", "WebBind", "WebBurst", "TimeStop", "TitanForm", "MechArmor", "ShieldThrow", "Shockwave", "Blink", "Repulsor"],
        [(0.035 + 0.158 * i, 0.19, 0.035 + 0.158 * i + 0.14, 0.45) for i in range(6)]
        + [(0.035 + 0.19 * i, 0.54, 0.035 + 0.19 * i + 0.17, 0.80) for i in range(5)]),
    "10-icons-12-19.png": (
        ["Missiles", "Thrust", "EnergyShield", "Unibeam", "GroundSmash", "Charge", "Thunderclap", "RageMode"],
        # Inside each tile, clear of its bright frame highlights.
        [(0.040 + 0.2515 * (i % 4), (0.085, 0.575)[i // 4], 0.040 + 0.2515 * (i % 4) + 0.172, (0.425, 0.915)[i // 4]) for i in range(8)]),
}

# Portraits: hexagon centres and radius (centre to top corner) as fractions of the sheet width / height.
PORTRAITS = {"12-form-portraits.png": [("Paragon", 0.195, 0.485, 0.285), ("Mech", 0.498, 0.485, 0.285), ("Titan", 0.803, 0.485, 0.285)]}


def find_pieces(rgb):
    """Bounding boxes (x0, y0, x1, y1) of connected non-black regions, in reading order."""
    step = 4
    small = rgb[::step, ::step].max(axis=2) > 14
    # Grow the mask a little so a glow and its frame count as one piece.
    grown = small.copy()
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            grown |= np.roll(np.roll(small, dy, 0), dx, 1)
    labels = np.zeros(grown.shape, dtype=np.int32)
    boxes = []
    h, w = grown.shape
    for y0, x0 in zip(*np.nonzero(grown)):
        if labels[y0, x0]:
            continue
        index = len(boxes) + 1
        stack = [(y0, x0)]
        labels[y0, x0] = index
        box = [x0, y0, x0, y0]
        while stack:
            y, x = stack.pop()
            box = [min(box[0], x), min(box[1], y), max(box[2], x), max(box[3], y)]
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < h and 0 <= nx < w and grown[ny, nx] and not labels[ny, nx]:
                    labels[ny, nx] = index
                    stack.append((ny, nx))
        if (box[2] - box[0]) * (box[3] - box[1]) > 30:
            boxes.append(tuple(v * step for v in box))
    # Reading order: rows first (pieces whose tops are within 60 px share a row), then left to right.
    boxes.sort(key=lambda b: b[1])
    rows = []
    for b in boxes:
        if rows and b[1] - rows[-1][0][1] < 90:
            rows[-1].append(b)
        else:
            rows.append([b])
    return [b for row in rows for b in sorted(row, key=lambda b: b[0])]


def black_to_alpha(rgb):
    """RGBA where black is transparent: dark glass ends up about three quarters opaque, glows fade smoothly."""
    value = rgb.max(axis=2).astype(np.float32)
    alpha = np.clip((value - 5.0) / 42.0, 0.0, 1.0)
    color = rgb.astype(np.float32) / np.maximum(alpha, 0.35)[..., None]
    out = np.dstack([np.clip(color, 0, 255), alpha * 255.0]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def white_glyph(rgb, size=256):
    """The white line art only: alpha from how bright and how colourless a pixel is."""
    low = rgb.min(axis=2).astype(np.float32)
    alpha = np.clip((low - 120.0) / 90.0, 0.0, 1.0)
    ys, xs = np.nonzero(alpha > 0.3)
    if len(xs) == 0:
        return None
    alpha = alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    glyph = Image.fromarray((alpha * 255).astype(np.uint8), "L")
    scale = (size * 0.84) / max(glyph.size)
    glyph = glyph.resize((max(1, int(glyph.width * scale)), max(1, int(glyph.height * scale))), Image.LANCZOS)
    icon = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    white = Image.new("RGBA", glyph.size, (255, 255, 255, 255))
    icon.paste(white, ((size - glyph.width) // 2, (size - glyph.height) // 2), glyph)
    return icon


def hexagon(cx, cy, r):
    return [(cx + r * math.cos(math.radians(30 + 60 * k)), cy + r * math.sin(math.radians(30 + 60 * k))) for k in range(6)]


def main(preview):
    os.makedirs(INSPECT, exist_ok=True)
    for sheet, names in PIECES.items():
        image = Image.open(os.path.join(SRC, sheet)).convert("RGB")
        rgb = np.asarray(image)
        boxes = find_pieces(rgb)
        if preview:
            marked = image.copy()
            draw = ImageDraw.Draw(marked)
            for i, (x0, y0, x1, y1) in enumerate(boxes):
                draw.rectangle((x0, y0, x1, y1), outline=(255, 0, 255), width=3)
                draw.text((x0 + 6, y0 + 6), "%d %s" % (i, names[i] if i < len(names) else "-"), fill=(255, 255, 0))
            marked.save(os.path.join(INSPECT, "pieces_" + sheet[:2] + ".jpg"), quality=85)
            print(sheet, len(boxes), "pieces")
            continue
        for entry, (x0, y0, x1, y1) in zip(names, boxes):
            group = entry if isinstance(entry, list) else [entry]
            width = (x1 - x0) / len(group)
            for k, name in enumerate(group):
                pad = 6 if len(group) == 1 else 0
                left, right = int(x0 + k * width), int(x0 + (k + 1) * width)
                crop = rgb[max(0, y0 - 6):y1 + 6, max(0, left - pad):right + pad]
                # Trim to what is actually there so the art fills its texture.
                solid = np.nonzero(crop.max(axis=2) > 10)
                crop = crop[solid[0].min():solid[0].max() + 1, solid[1].min():solid[1].max() + 1]
                black_to_alpha(crop).save(os.path.join(OUT, "T_%s.png" % name))
        print(sheet, "->", names)
    if preview:
        return

    for sheet, boxes in BOXES.items():
        rgb = np.asarray(Image.open(os.path.join(SRC, sheet)).convert("RGB"))
        for name, (x0, y0, x1, y1) in boxes.items():
            crop = rgb[y0:y1, x0:x1]
            solid = np.nonzero(crop.max(axis=2) > 10)
            crop = crop[solid[0].min():solid[0].max() + 1, solid[1].min():solid[1].max() + 1]
            black_to_alpha(crop).save(os.path.join(OUT, "T_%s.png" % name))
        print(sheet, "->", sorted(boxes))

    for sheet, (names, cells) in ICONS.items():
        image = np.asarray(Image.open(os.path.join(SRC, sheet)).convert("RGB"))
        h, w = image.shape[:2]
        for name, (l, t, r, b) in zip(names, cells):
            icon = white_glyph(image[int(t * h):int(b * h), int(l * w):int(r * w)])
            if icon:
                icon.save(os.path.join(OUT, "T_Icon_%s.png" % name))
        print(sheet, "->", len(names), "icons")

    for sheet, entries in PORTRAITS.items():
        image = Image.open(os.path.join(SRC, sheet)).convert("RGBA")
        w, h = image.size
        for name, cx, cy, radius in entries:
            r = radius * h
            box = (int(cx * w - r), int(cy * h - r), int(cx * w + r), int(cy * h + r))
            tile = image.crop(box).resize((512, 512), Image.LANCZOS)
            mask = Image.new("L", (512, 512), 0)
            ImageDraw.Draw(mask).polygon(hexagon(256, 256, 252), fill=255)
            tile.putalpha(mask)
            tile.save(os.path.join(OUT, "T_Portrait_%s.png" % name))
        print(sheet, "->", [e[0] for e in entries])


main("--preview" in sys.argv)
