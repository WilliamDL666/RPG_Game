"""Draws T_CarSigns.png, the one texture of the street traffic: taxi lettering, plates, bus route boards, van and truck livery.

  python Scripts/make_car_signs.py

The places are listed as ATLAS in blender_build_cars.py. All names, numbers and marks are made up.
Alpha = where the sign covers the paint, so lettering can lie on any colour.
"""
import os
import random

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SourceArt", "City", "Cars", "T_CarSigns.png")
F = "C:/Windows/Fonts/"
S = 2048
sheet = Image.new("RGBA", (S, S), (128, 128, 128, 0))


def font(size, name="bahnschrift.ttf", style="Bold"):
    f = ImageFont.truetype(F + name, size)
    if name.startswith("bahn"):
        f.set_variation_by_name(style)
    return f


def place(box, paint, back=None, alpha_from=None):
    """Draws at twice the size, then shrinks. back None = lettering on a clear ground of the letters' own colour."""
    x0, y0, x1, y1 = box
    w, h = (x1 - x0), (y1 - y0)
    im = Image.new("RGBA", (w * 2, h * 2), back or (0, 0, 0, 0))
    paint(ImageDraw.Draw(im), w * 2, h * 2, im)
    im = im.resize((w, h), Image.LANCZOS)
    if back is None:
        # Bleed the ink outwards so that no dark rim shows where the edge is filtered.
        r, g, b, a = im.split()
        solid = im.convert("RGB")
        for _ in range(3):
            pass
        ink = alpha_from or (20, 20, 20)
        base = Image.new("RGB", im.size, ink)
        base.paste(solid, mask=a.point(lambda v: 255 if v > 90 else 0))
        im = Image.merge("RGBA", (*base.split(), a))
    sheet.paste(im, (x0, y0))


def text(d, at, s, f, fill, anchor="mm", spread=0):
    if spread:
        w = sum(d.textlength(c, f) for c in s) + spread * (len(s) - 1)
        x = at[0] - (w / 2 if anchor[0] == "m" else 0)
        for c in s:
            d.text((x, at[1]), c, fill, f, anchor="l" + anchor[1])
            x += d.textlength(c, f) + spread
    else:
        d.text(at, s, fill, f, anchor=anchor)


def roof(d, w, h, im):
    d.rounded_rectangle((16, 16, w - 16, h - 16), 60, outline=(20, 18, 12, 255), width=10)
    text(d, (w * 0.5, h * 0.50), "TAXI", font(330), (18, 16, 12, 255), spread=26)
    text(d, (w * 0.105, h * 0.5), "7K", font(120), (18, 16, 12, 255))
    text(d, (w * 0.895, h * 0.5), "42", font(120), (18, 16, 12, 255))


def checks(d, w, h, im):
    n = h / 2
    k = int(w / n)
    for i in range(k + 1):
        for j in range(2):
            if (i + j) % 2 == 0:
                d.rectangle((i * n, j * n, (i + 1) * n - 1, (j + 1) * n - 1), fill=(14, 14, 15, 255))


def taxi(d, w, h, im):
    d.rounded_rectangle((8, 8, w - 8, h - 8), 40, fill=(14, 14, 15, 255))
    text(d, (w * 0.5, h * 0.52), "TAXI", font(330), (245, 180, 10, 255), spread=20)


def number(d, w, h, im): text(d, (w * 0.5, h * 0.52), "7K42", font(220), (14, 14, 15, 255))


def rate(d, w, h, im):
    text(d, (w * 0.5, h * 0.30), "METRO CAB CO-OP", font(62, style="SemiBold"), (14, 14, 15, 255))
    text(d, (w * 0.5, h * 0.72), "RATE CARD INSIDE", font(56, style="Regular"), (14, 14, 15, 255))


def plate(code, ink=(18, 34, 84), band=(214, 158, 28)):
    def f(d, w, h, im):
        d.rounded_rectangle((3, 3, w - 3, h - 3), 34, fill=(236, 236, 230, 255), outline=(*ink, 255), width=6)
        d.rectangle((9, 26, w - 9, 78), fill=(*ink, 255))
        text(d, (w / 2, 52), "EMPIRE CITY", font(46, style="SemiBold"), (240, 240, 235, 255), spread=8)
        d.rectangle((9, h - 58, w - 9, h - 46), fill=(*band, 255))
        text(d, (w / 2, h * 0.56), code, font(200, style="SemiBold Condensed"), (*ink, 255), spread=10)
        for x in (70, w - 70):
            d.ellipse((x - 11, 38, x + 11, 60), fill=(120, 120, 122, 255))
            d.ellipse((x - 11, h - 38, x + 11, h - 16), fill=(120, 120, 122, 255))
    return f


def dots(words, f, color, w, h, pitch=9, align="mm", x=0.5):
    """An amber board made of single lamps."""
    small = Image.new("L", (w // pitch, h // pitch), 0)
    d = ImageDraw.Draw(small)
    for s, size, px, py in words:
        d.text((small.width * px, small.height * py), s, 255, font(size), anchor="mm")
    out = Image.new("RGBA", (w, h), (6, 6, 7, 255))
    q = ImageDraw.Draw(out)
    for j in range(small.height):
        for i in range(small.width):
            v = small.getpixel((i, j)) > 110
            c = color if v else (16, 14, 11)
            q.ellipse((i * pitch + 1, j * pitch + 1, (i + 1) * pitch - 2, (j + 1) * pitch - 2), fill=(*c, 255))
    return out


AMBER = (255, 150, 28)


def route(d, w, h, im): im.paste(dots([("M42", 46, 0.13, 0.5), ("CROSSTOWN", 26, 0.60, 0.28), ("RIVER PIER", 26, 0.60, 0.74)], None, AMBER, w, h))
def routeside(d, w, h, im): im.paste(dots([("M42", 26, 0.10, 0.5), ("CROSSTOWN - RIVER PIER", 18, 0.59, 0.5)], None, AMBER, w, h))
def line(d, w, h, im): im.paste(dots([("M42", 48, 0.5, 0.5)], None, AMBER, w, h))


def arrow(d, x, y, s, c):
    """The courier's mark: three slanted bars growing to the right."""
    for i, k in enumerate((0.45, 0.72, 1.0)):
        x0 = x + i * s * 0.42
        d.polygon([(x0, y + s * 0.5), (x0 + s * 0.30, y + s * 0.5), (x0 + s * 0.30 + s * 0.34 * k, y + s * 0.5 - s * k), (x0 + s * 0.34 * k, y + s * 0.5 - s * k)], fill=c)


def van(d, w, h, im):
    ink, hot = (16, 46, 92, 255), (236, 96, 20, 255)
    arrow(d, 60, h * 0.40, 300, hot)
    text(d, (560, h * 0.33), "swiftline", font(400), ink, "lm")
    text(d, (580, h * 0.70), "SAME DAY CITY COURIER", font(120, style="SemiBold"), ink, "lm", 14)
    d.rectangle((580, h * 0.84, w - 480, h * 0.86), fill=hot)


def vanback(d, w, h, im):
    ink, hot = (16, 46, 92, 255), (236, 96, 20, 255)
    arrow(d, w * 0.30, h * 0.34, 260, hot)
    text(d, (w * 0.5, h * 0.62), "swiftline", font(210), ink)
    text(d, (w * 0.5, h * 0.84), "HOW IS MY DRIVING?  UNIT 318", font(54, style="SemiBold"), ink)


def truck(d, w, h, im):
    ink, leaf = (20, 74, 52, 255), (222, 168, 30, 255)
    r = h * 0.30
    cx, cy = 330, h * 0.46
    for k in range(3):
        d.arc((cx - r + k * 46, cy - r + k * 46, cx + r - k * 46, cy + r - k * 46), 200 + 40 * k, 500 + 30 * k, fill=(leaf if k == 1 else ink), width=34)
    text(d, (700, h * 0.36), "GREENPORT", font(300), ink, "lm", 10)
    text(d, (706, h * 0.66), "FRESH PRODUCE  -  MARKETS & KITCHENS", font(104, style="SemiBold"), ink, "lm", 4)
    d.rectangle((706, h * 0.80, w - 130, h * 0.825), fill=leaf)


def ad(d, w, h, im):
    """The long poster on the flank of a bus: a skyline at dusk."""
    for x in range(0, w, 4):
        t = x / w
        d.rectangle((x, 0, x + 4, h), fill=(int(24 + 190 * t), int(30 + 60 * t), int(84 + 20 * t), 255))
    rng = random.Random(5)
    x = 0
    while x < w:
        b, t = rng.randint(60, 190), rng.randint(int(h * 0.25), int(h * 0.75))
        d.rectangle((x, h - t, x + b, h), fill=(12, 14, 34, 255))
        for i in range(int(x) + 12, int(x) + b - 14, 26):
            for j in range(h - t + 14, h, 34):
                if rng.random() < 0.38:
                    d.rectangle((i, j, i + 10, j + 16), fill=(250, 190, 90, 255))
        x += b + rng.randint(-6, 14)
    d.rectangle((0, 0, 2420, h), fill=(9, 11, 28, 255))
    text(d, (110, h * 0.36), "THE CITY NEVER SLEEPS.", font(150), (250, 244, 232, 255), "lm", 4)
    text(d, (112, h * 0.74), "NEITHER DO WE.   SKYWAY AIR TAXI, 24 HOURS", font(96, style="SemiBold"), (250, 176, 72, 255), "lm", 3)


def fleet(d, w, h, im): text(d, (w * 0.5, h * 0.52), "4 2 0 7", font(190), (14, 14, 15, 255))


def usdot(d, w, h, im):
    k = (20, 22, 24, 255)
    text(d, (30, h * 0.18), "GREENPORT FRESH LLC", font(76, style="SemiBold"), k, "lm")
    text(d, (30, h * 0.42), "HUNTERS PIER, EMPIRE CITY", font(60, style="Regular"), k, "lm")
    text(d, (30, h * 0.64), "UNIT 27     GVW 25,950 LB", font(60, style="Regular"), k, "lm")
    text(d, (30, h * 0.86), "NO CASH ON BOARD", font(60, style="Regular"), k, "lm")


place((0, 0, 768, 224), roof, (250, 226, 150, 255))
place((0, 256, 2048, 320), checks)
place((800, 0, 1312, 224), taxi)
place((1344, 0, 1664, 128), number)
place((1344, 128, 1664, 224), rate)
for i, (x, code) in enumerate(((0, "KVR 4182"), (416, "HGE 7730"), (832, "7K42 T"), (1248, "93718 MB"), (1664, "LTX 2096"))):
    place((x, 352, min(x + 400, 2048), 552), plate(code), (160, 160, 160, 0))
place((0, 576, 1536, 832), route, (6, 6, 7, 255))
place((0, 848, 1280, 1008), routeside, (6, 6, 7, 255))
place((1568, 576, 2048, 832), line, (6, 6, 7, 255))
place((0, 1040, 1536, 1424), van, alpha_from=(16, 46, 92))
place((1568, 1040, 2048, 1424), vanback, alpha_from=(16, 46, 92))
place((0, 1456, 1536, 1840), truck, alpha_from=(20, 74, 52))
place((1568, 1456, 2048, 1584), fleet)
place((1568, 1600, 2048, 1840), usdot)
place((0, 1856, 2048, 2048), ad, (9, 11, 28, 255))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
sheet.save(OUT)
print("wrote", OUT)
