"""Builds the HUD textures: hexagon hero portraits (from the Blender renders) and ability icons.

  python E:/RPG/Scripts/make_ui_textures.py

Writes PNGs to SourceArt/UI; import_ui_textures.py brings them into /Game/UI.
Icons are white line art on transparent, so the HUD can tint them (ready, cooling, unaffordable).
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

SRC = "E:/RPG/SourceArt/Toon"
OUT = "E:/RPG/SourceArt/UI"
os.makedirs(OUT, exist_ok=True)

HERO_COLORS = {
    "SpiderMan": (242, 38, 38), "IronMan": (255, 178, 26), "Hulk": (51, 204, 51), "CaptainAmerica": (51, 115, 255),
    "Paragon": (64, 217, 255),
}


def hexagon(cx, cy, r):
    # Same orientation as the HUD: corners at 30 + 60k degrees, y down (points top and bottom).
    return [(cx + r * math.cos(math.radians(30 + 60 * k)), cy + r * math.sin(math.radians(30 + 60 * k))) for k in range(6)]


def portrait(hero, color):
    size = 256
    bg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    # Dark radial wash in the hero's color behind the head.
    wash = Image.new("RGBA", (size, size))
    px = wash.load()
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - size / 2, y - size * 0.42) / (size * 0.62)
            k = max(0.0, 1.0 - d)
            px[x, y] = (int(color[0] * (0.15 + 0.45 * k)), int(color[1] * (0.15 + 0.45 * k)), int(color[2] * (0.15 + 0.45 * k)), 255)
    shot = Image.open(os.path.join(SRC, "Portrait_%s.png" % hero)).convert("RGBA").resize((size, size), Image.LANCZOS)
    wash.alpha_composite(shot)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).polygon(hexagon(size / 2, size / 2, size / 2 - 1), fill=255)
    bg.paste(wash, (0, 0), mask)
    bg.save(os.path.join(OUT, "T_Portrait_%s.png" % hero))


# --------------------------------------------------------------------------------------------------
# Icons: 128 px white line art

W = 128
LINE = 9


def canvas():
    img = Image.new("RGBA", (W * 2, W * 2), (0, 0, 0, 0))  # drawn at 2x, downsampled for smooth edges
    return img, ImageDraw.Draw(img)


def save(img, name):
    img.resize((W, W), Image.LANCZOS).save(os.path.join(OUT, "T_Icon_%s.png" % name))


def S(*pts):
    return [(x * 2, y * 2) for x, y in pts]


def arrow(d, x0, y0, x1, y1, head=18):
    d.line(S((x0, y0), (x1, y1)), fill="white", width=LINE * 2)
    a = math.atan2(y1 - y0, x1 - x0)
    for s in (2.5, -2.5):
        d.line(S((x1, y1), (x1 + head * math.cos(a + s), y1 + head * math.sin(a + s))), fill="white", width=LINE * 2)


def web(d, cx, cy, r, spokes=8, rings=3):
    for k in range(spokes):
        a = 2 * math.pi * k / spokes
        d.line(S((cx, cy), (cx + r * math.cos(a), cy + r * math.sin(a))), fill="white", width=10)
    for j in range(1, rings + 1):
        rr = r * j / rings
        pts = [(cx + rr * math.cos(2 * math.pi * k / spokes), cy + rr * math.sin(2 * math.pi * k / spokes)) for k in range(spokes + 1)]
        d.line(S(*pts), fill="white", width=8)


def shield(d, cx, cy, r):
    for k, rr in enumerate((r, r * 0.68, r * 0.36)):
        d.ellipse(S((cx - rr, cy - rr), (cx + rr, cy + rr)), outline="white", width=12 if k == 0 else 9)
    star = [(cx + r * 0.3 * (1 if i % 2 == 0 else 0.45) * math.cos(math.radians(-90 + 36 * i)),
             cy + r * 0.3 * (1 if i % 2 == 0 else 0.45) * math.sin(math.radians(-90 + 36 * i))) for i in range(10)]
    d.polygon(S(*star), fill="white")


def burst(d, cx, cy, r0, r1, n=10):
    for k in range(n):
        a = 2 * math.pi * k / n
        d.line(S((cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))), fill="white", width=LINE * 2)


def icon(name, draw):
    img, d = canvas()
    draw(d)
    save(img, name)


# Spider-Man
icon("WebPull", lambda d: (web(d, 38, 64, 26, 6, 2), arrow(d, 110, 64, 70, 64)))
icon("WebDash", lambda d: (arrow(d, 18, 96, 104, 30, 22), [d.line(S((14, 60 + k * 14), (40, 46 + k * 14)), fill="white", width=8) for k in range(3)]))
icon("WebBind", lambda d: web(d, 64, 64, 50, 8, 3))
icon("WebBurst", lambda d: (web(d, 64, 64, 30, 8, 2), burst(d, 64, 64, 40, 58, 12)))
# Iron Man
icon("Missiles", lambda d: [arrow(d, x, 108, x + 10, 22, 16) for x in (28, 58, 88)])
icon("Thrust", lambda d: [d.line(S((24 + k * 26, 30), (54 + k * 26, 64), (24 + k * 26, 98)), fill="white", width=LINE * 2, joint="curve") for k in range(3)])
icon("EnergyShield", lambda d: (d.ellipse(S((14, 14), (114, 114)), outline="white", width=18),
                               d.polygon(S(*hexagon(64, 64, 26)), outline="white", width=12)))
icon("Unibeam", lambda d: (d.ellipse(S((10, 44), (50, 84)), outline="white", width=16), d.rectangle(S((54, 54), (118, 74)), fill="white")))
# Hulk
icon("GroundSmash", lambda d: (d.rounded_rectangle(S((38, 14), (90, 60)), radius=16, fill="white"),
                               [d.line(S((64, 74), (64 + 44 * math.cos(math.radians(a)), 74 + 40 * math.sin(math.radians(a)))), fill="white", width=14)
                                for a in (20, 60, 120, 160)], d.line(S((10, 112), (118, 112)), fill="white", width=16)))
icon("Charge", lambda d: (d.ellipse(S((16, 30), (66, 98)), fill="white"), arrow(d, 72, 64, 118, 64)))
icon("Thunderclap", lambda d: (d.rounded_rectangle(S((44, 34), (84, 94)), radius=14, fill="white"),
                               [d.arc(S((64 - r, 64 - r), (64 + r, 64 + r)), start, start + 70, fill="white", width=12)
                                for r in (48, 60) for start in (-35, 145)]))
icon("RageMode", lambda d: (d.polygon(S((64, 8), (100, 70), (78, 70), (92, 120), (36, 56), (58, 56), (44, 8)), fill="white")))
# Captain America
icon("ShieldThrow", lambda d: (shield(d, 50, 70, 38), d.arc(S((30, 10), (122, 102)), 280, 20, fill="white", width=14)))
icon("ShieldCharge", lambda d: (shield(d, 76, 64, 40), [d.line(S((8, 40 + k * 24), (30, 40 + k * 24)), fill="white", width=12) for k in range(3)]))
icon("ShieldSlam", lambda d: (shield(d, 64, 50, 36), d.line(S((10, 110), (118, 110)), fill="white", width=16),
                              [d.line(S((64 + x, 96), (64 + x * 1.8, 82)), fill="white", width=10) for x in (-40, 40)]))
icon("ShieldStorm", lambda d: [shield(d, 64 + 34 * math.cos(math.radians(a)), 64 + 34 * math.sin(math.radians(a)), 22) for a in (-90, 30, 150)])

# Paragon's own powers
icon("TimeStop", lambda d: (d.ellipse(S((14, 14), (114, 114)), outline="white", width=14),
                            d.rectangle(S((44, 40), (56, 88)), fill="white"), d.rectangle(S((72, 40), (84, 88)), fill="white")))
icon("TitanForm", lambda d: (d.ellipse(S((50, 8), (78, 36)), fill="white"),
                             d.polygon(S((18, 44), (110, 44), (96, 84), (84, 84), (84, 120), (44, 120), (44, 84), (32, 84)), fill="white"),
                             [d.line(S((x, 30), (x, 8), (x - 8, 16)), fill="white", width=8) for x in (16, 112)]))
icon("MechArmor", lambda d: (d.polygon(S((34, 12), (94, 12), (106, 40), (98, 96), (78, 116), (50, 116), (30, 96), (22, 40)), outline="white", width=14),
                             d.polygon(S((36, 50), (58, 56), (58, 66), (38, 62)), fill="white"),
                             d.polygon(S((92, 50), (70, 56), (70, 66), (90, 62)), fill="white"),
                             d.line(S((52, 94), (76, 94)), fill="white", width=10)))
icon("Shockwave", lambda d: ([d.arc(S((64 - r, 78 - r * 0.45), (64 + r, 78 + r * 0.45)), 0, 360, fill="white", width=11) for r in (22, 40, 58)],
                             d.line(S((64, 10), (64, 62)), fill="white", width=16)))
icon("Blink", lambda d: ([d.ellipse(S((14 + k * 22, 54 + k * 0), (24 + k * 22, 64)), fill="white") for k in range(3)],
                         d.polygon(S((84, 30), (118, 59), (84, 88), (92, 59)), fill="white"),
                         d.ellipse(S((6, 44), (36, 74)), outline="white", width=8)))
icon("Repulsor", lambda d: (d.ellipse(S((8, 40), (56, 88)), outline="white", width=14), d.ellipse(S((24, 56), (40, 72)), fill="white"),
                            [d.line(S((64, 64 + k * 18), (120, 64 + k * 30)), fill="white", width=10) for k in (-1, 0, 1)]))

icon("Telekinesis", lambda d: (d.rounded_rectangle(S((44, 10), (84, 50)), radius=10, fill="white"),
                               [d.arc(S((64 - r, 74 - r * 0.32), (64 + r, 74 + r * 0.32)), 10, 170, fill="white", width=12) for r in (24, 40, 56)],
                               d.line(S((64, 100), (64, 120)), fill="white", width=14)))
icon("FreeFlight", lambda d: (d.polygon(S((64, 6), (80, 52), (122, 78), (122, 92), (78, 82), (74, 104), (88, 118), (64, 112), (40, 118), (54, 104),
                                           (50, 82), (6, 92), (6, 78), (48, 52)), fill="white")))
icon("GravityWell", lambda d: (d.ellipse(S((48, 48), (80, 80)), fill="white"),
                               [d.arc(S((64 - r, 64 - r), (64 + r, 64 + r)), a, a + 150, fill="white", width=12) for r, a in ((30, 0), (30, 180), (46, 60), (46, 240), (60, 120), (60, 300))]))
icon("LightningChain", lambda d: (d.polygon(S((56, 6), (20, 62), (44, 62), (30, 112), (76, 48), (50, 48), (72, 6)), fill="white"),
                                  d.line(S((70, 78), (92, 66), (86, 92), (112, 80)), fill="white", width=13), d.ellipse(S((104, 70), (124, 90)), fill="white")))
icon("MeteorFall", lambda d: (d.ellipse(S((14, 62), (66, 114)), fill="white"),
                              [d.line(S((40 + k * 13, 56 + k * 11), (88 + k * 14, 8 + k * 14)), fill="white", width=13) for k in (0, 1, 2)]))
icon("BladeOrbit", lambda d: (d.ellipse(S((52, 52), (76, 76)), fill="white"),
                              [d.polygon(S(*[(64 + r * math.cos(math.radians(a + o)), 64 + r * math.sin(math.radians(a + o))) for r, o in ((30, 0), (46, 24), (62, 52), (42, 34))]), fill="white")
                               for a in range(0, 360, 60)]))
icon("Aegis", lambda d: (d.polygon(S(*[(64 + 54 * math.cos(math.radians(60 * k - 90)), 64 + 54 * math.sin(math.radians(60 * k - 90))) for k in range(6)]), outline="white", width=14),
                         d.polygon(S(*[(64 + 24 * math.cos(math.radians(60 * k - 90)), 64 + 24 * math.sin(math.radians(60 * k - 90))) for k in range(6)]), fill="white"),
                         [d.line(S((64 + 24 * math.cos(math.radians(60 * k - 90)), 64 + 24 * math.sin(math.radians(60 * k - 90))),
                                   (64 + 54 * math.cos(math.radians(60 * k - 90)), 64 + 54 * math.sin(math.radians(60 * k - 90)))), fill="white", width=8) for k in range(6)]))
icon("FrostNova", lambda d: [(d.line(S((64, 64), (64 + 56 * math.cos(t), 64 + 56 * math.sin(t))), fill="white", width=13),
                              [d.line(S((64 + 34 * math.cos(t), 64 + 34 * math.sin(t)), (64 + 54 * math.cos(t + s), 64 + 54 * math.sin(t + s))), fill="white", width=10) for s in (0.42, -0.42)])
                             for t in (math.radians(60 * k - 90) for k in range(6))])

if os.environ.get("HV_ICONS_ONLY"):
    raise SystemExit
for hero, color in HERO_COLORS.items():
    portrait(hero, color)
print("UI textures written to " + OUT)
