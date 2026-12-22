"""Draws the holographic ad screens for the modern city (fictional brands only) into SourceArt/City/Ads.

  python E:/RPG/Scripts/make_holo_ads.py

The screens render additively, so black is see-through and colour is light: art is bright shapes on black.
Wide 16:9 boards and tall 1:3 banners. import_city_art.py brings them into /Game/City/Ads.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = "E:/RPG/SourceArt/City/Ads"
os.makedirs(OUT, exist_ok=True)
FONT_BOLD = "C:/Windows/Fonts/bahnschrift.ttf"
FONT_CJK = "C:/Windows/Fonts/msyhbd.ttc"


def font(size, cjk=False):
    try:
        return ImageFont.truetype(FONT_CJK if cjk else FONT_BOLD, size)
    except OSError:
        return ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", size)


def _add(a, b, k):
    pa, pb = a.load(), b.load()
    out = a.copy()
    po = out.load()
    for y in range(a.size[1]):
        for x in range(a.size[0]):
            ra, ga, ba = pa[x, y]
            rb, gb, bb = pb[x, y]
            po[x, y] = (min(255, ra + int(rb * k)), min(255, ga + int(gb * k)), min(255, ba + int(bb * k)))
    return out


def hexagon(cx, cy, r, rot=30):
    return [(cx + r * math.cos(math.radians(rot + 60 * k)), cy + r * math.sin(math.radians(rot + 60 * k))) for k in range(6)]


def frame(d, w, h, color, inset=14):
    """Thin chamfered border and corner ticks."""
    c = 26
    pts = [(inset + c, inset), (w - inset, inset), (w - inset, h - inset - c), (w - inset - c, h - inset), (inset, h - inset), (inset, inset + c)]
    d.line(pts + [pts[0]], fill=color, width=3)


def grid(d, w, h, color, step=48):
    for x in range(0, w, step):
        d.line([(x, 0), (x, h)], fill=color, width=1)
    for y in range(0, h, step):
        d.line([(0, y), (w, y)], fill=color, width=1)


def wide(name, brand, tagline, accent, second, motif, cjk=None):
    w, h = 1536, 864
    img = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(img)
    grid(d, w, h, tuple(int(c * 0.08) for c in accent))
    # Motif on the right half.
    cx, cy = int(w * 0.78), int(h * 0.48)
    if motif == "hex":
        for k, r in enumerate((300, 230, 160)):
            d.polygon(hexagon(cx, cy, r), outline=accent if k != 1 else second, width=10 - k * 2)
        d.polygon(hexagon(cx, cy, 70), fill=second)
    elif motif == "rings":
        for k in range(5):
            r = 80 + k * 55
            d.arc((cx - r, cy - r, cx + r, cy + r), start=-60 + k * 25, end=200 + k * 25, fill=accent if k % 2 == 0 else second, width=12)
        d.ellipse((cx - 45, cy - 45, cx + 45, cy + 45), fill=accent)
    elif motif == "wing":
        for k in range(6):
            off = k * 34
            d.polygon([(cx - 320 + off, cy + 120 - off * 0.3), (cx + 40 + off * 0.2, cy - 200 + off), (cx + 300, cy + 40)],
                      outline=accent if k % 2 else second, width=6)
    elif motif == "bars":
        rnd = random.Random(brand)
        for k in range(14):
            bh = rnd.randint(80, 520)
            x = cx - 330 + k * 48
            d.rectangle((x, cy + 260 - bh, x + 30, cy + 260), fill=accent if k % 3 else second)
        d.line([(cx - 340, cy - 200), (cx - 120, cy - 60), (cx + 40, cy - 160), (cx + 330, cy - 260)], fill=second, width=8)
    elif motif == "bot":
        d.rounded_rectangle((cx - 170, cy - 200, cx + 170, cy + 60), radius=40, outline=accent, width=12)
        d.rectangle((cx - 120, cy - 110, cx + 120, cy - 70), fill=second)
        d.line([(cx, cy + 60), (cx, cy + 180)], fill=accent, width=14)
        d.line([(cx - 220, cy + 180), (cx + 220, cy + 180)], fill=accent, width=14)
        for s in (-1, 1):
            d.line([(cx + s * 170, cy - 70), (cx + s * 280, cy + 40)], fill=accent, width=12)
    # Brand and tagline on the left.
    d.text((90, 250), brand, font=font(96 if len(brand) > 12 else 112), fill=(255, 255, 255))
    d.rectangle((92, 400, 92 + 380, 410), fill=accent)
    d.text((92, 440), tagline, font=font(46), fill=accent)
    if cjk:
        d.text((92, 520), cjk, font=font(60, True), fill=second)
    frame(d, w, h, accent)
    img = _add(img, img.filter(ImageFilter.GaussianBlur(14)), 0.9)
    img.save(os.path.join(OUT, "T_Ad_%s.png" % name))


def tall(name, words, accent, second, cjk=None):
    w, h = 512, 1536
    img = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(img)
    grid(d, w, h, tuple(int(c * 0.07) for c in accent), 64)
    y = 120
    for word in words:
        f = font(150 if len(word) <= 3 else 108)
        tw = d.textlength(word, font=f)
        d.text(((w - tw) / 2, y), word, font=f, fill=(255, 255, 255) if y < 400 else accent)
        y += 190
    if cjk:
        for ch in cjk:
            f = font(130, True)
            tw = d.textlength(ch, font=f)
            d.text(((w - tw) / 2, y), ch, font=f, fill=second)
            y += 160
    d.polygon(hexagon(w / 2, h - 170, 90), outline=second, width=8)
    frame(d, w, h, accent, 12)
    img = _add(img, img.filter(ImageFilter.GaussianBlur(12)), 0.9)
    img.save(os.path.join(OUT, "T_Banner_%s.png" % name))


CYAN, MAGENTA, ORANGE, LIME, VIOLET, GOLD = (40, 220, 255), (255, 40, 170), (255, 120, 20), (120, 255, 90), (150, 80, 255), (255, 200, 60)
wide("Apex", "APEX ROBOTICS", "TOMORROW, BUILT TODAY", ORANGE, (255, 60, 40), "bot", "未来，由我们制造")
wide("Nexus", "NEXUS DYNAMICS", "QUANTUM CLOUD  ·  ZERO LATENCY", CYAN, VIOLET, "hex")
wide("Skyway", "SKYWAY AIR", "MANHATTAN IN 4 MINUTES", CYAN, GOLD, "wing", "空中出租 · 四分钟直达")
wide("Helix", "HELIX BANK", "YOUR FUTURE, SECURED", GOLD, CYAN, "bars")
wide("Nova", "NOVA ENERGY", "FUSION FOR EVERY HOME", LIME, CYAN, "rings", "聚变能源 · 走进千家万户")
wide("Vanguard", "VANGUARD DEFENSE", "PROTECTING NEW YORK", (90, 170, 255), ORANGE, "hex", "守护纽约")
tall("Neo", ["NEO", "NYC", "2049"], CYAN, MAGENTA, "新曼哈顿")
tall("Pulse", ["PULSE", "LIVE"], MAGENTA, CYAN, "现场")
tall("Ion", ["ION", "DRIVE"], LIME, CYAN)
tall("Apex", ["APEX", "BOTS"], ORANGE, (255, 60, 40), "机器人")
print("ads written to " + OUT)
