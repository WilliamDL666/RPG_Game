"""The stop of the elevated railway: platform, canopy, covered bridge and the lift to the street (see blender_build_elevated.py).

Everything is laid out with +y away from the track and turned by 180 degrees at the end, which puts it on Unreal's +Y side."""
from elevated_shapes import *
from elevated_shapes import street

FRONT, BACK, DECK, HALF = 156.0, 560.0, 85.0, 1500.0
COLUMNS = [-1350 + 300 * i for i in range(10)]
SCREEN = 550.0                       # middle of the back wall
GATE = 96.0                          # half width of the opening to the bridge
INOX, INOX_DK = look(BRUSHED, (0.66, 0.67, 0.67), 0.36, 0.2), look(BRUSHED, (0.44, 0.44, 0.44), 0.44, 0.35)      # as clean as the train: the kit's steel is for the street


def wall_posts():
    """Where the uprights of the windscreen stand."""
    p = {-HALF + 3, -1425, 1350, 1425, HALF - 3, -GATE - 3, GATE + 3} | {x + d for x in COLUMNS[:-1] for d in (0, 100, 200)}
    return sorted(x for x in p if abs(x) > 95)


def roof(y):
    """Underside of the canopy over the platform: low at the back, rising to the track."""
    t = (596 - y) / 446
    return 398 + 62 * t ** 1.35


def girder(k, x0, x1, y, z0, z1, wide, faces, step=150, pitch=20):
    """A plate girder along x. faces: sides that get the bleached paint, stiffeners and rivets."""
    mid, l = (x0 + x1) / 2, x1 - x0
    for s in (1, -1):
        shown = s in faces
        k.sheet(RUSTY if shown else GREEN_DK, lambda u, v: (x0 + l * u, y + s * 0.8, z0 + (z1 - z0) * v), round(l / (30 if shown else 150)), 4 if shown else 1, Y * s,
                lambda u, v: rust(x0 + l * u, v, 4, y * 0.1 + s, 3000))
        for z, d in ((z0 + 9, 1), (z1 - 8, -1)):
            k.box(GREEN_LT if shown else GREEN_DK, (mid, y + s * 1.7, z), (l, 1.8, 11), 0.4 if shown else 0, cell=150)
            if shown: k.rivets(GREEN_LT, (x0, y + s * 2.6, z), (x1, y + s * 2.6, z), pitch, Y * s)
        n = round(l / step)
        for i in range(n):
            x = x0 + (i + 0.5) * l / n
            if shown or i % 2:
                k.box(GREEN_LT if shown else GREEN_DK, (x, y + s * wide * 0.22, (z0 + z1) / 2), (1.5, wide * 0.4, z1 - z0 - 6), 0.3 if shown else 0, cell=120)
            if shown:
                k.box(GREEN_LT, (x + 4.6, y + s * 2.2, (z0 + z1) / 2), (9, 1.4, z1 - z0 - 32), 0, cell=120)
                k.rivets(GREEN_LT, (x + 5, y + s * 2.9, z0 + 18), (x + 5, y + s * 2.9, z1 - 18), 15, Y * s, 1.9)
    k.box(GREEN_LT, (mid, y, z0 + 1.6), (l, wide, 3.2), 0.6, cell=75)
    k.box(GREEN, (mid, y, z1 - 1.5), (l, wide, 3), 0.4, cell=200)
    for e in (1, -1):
        k.rivets(GREEN_LT, (x0, y + e * wide * 0.32, z0), (x1, y + e * wide * 0.32, z0), 20, -Z, 2.0, 0.9)


def structure(k):
    girder(k, -HALF, HALF, 236, -124, -2, 34, (-1,))
    girder(k, -HALF, HALF, 506, -124, -2, 34, (1,))
    for x in [-1486] + [-1375 + 250 * i for i in range(12)] + [1486]:      # floor beams, reaching out towards the track
        k.beam(GREEN, (x, 196, 27), (x, 556, 27), 20, 56, 1.3, "I")
        k.plate(GREEN, [(164, 34), (200, 0), (200, 55), (164, 55)], 1.4, (x, 0, 0), Y, Z, 0.2)
        k.box(GREEN_LT, (x, 180, 54), (20, 40, 1.6), 0.2)
        for s in (1, -1):
            k.rivets(GREEN_LT, (x + s * 7, 260, -1), (x + s * 7, 480, -1), 28, -Z, 2.0, 0.9)
            k.rivets(GREEN, (x + s * 0.8, 500, 8), (x + s * 0.8, 500, 48), 13, X * s, 1.9)
    for i in range(6):                                      # bracing between the girders
        x = -1250 + 500 * i
        for s in (1, -1):
            angle(k, GREEN, (x - 236, 370 - s * 116, -112 + s * 0.6), (x + 236, 370 + s * 116, -112 + s * 0.6), 9, 1.1, -Z)
        k.box(GREEN_LT, (x, 370, -118), (40, 34, 1.4), 0.3)
        for a in (-12, 12):
            for b in (-10, 0, 10):
                k.rivet(GREEN_LT, (x + a, 370 + b, -118.7), -Z, 1.9, 1.0)
        for s in (1, -1):
            angle(k, GREEN, (x - 250, 370 - s * 116, -100), (x - 250, 370 + s * 116, -14), 8, 1.0)
    for x in (-1000, 1000):                                 # bearings on the frames
        for y in (236, 506):
            for e in (-7, 7):
                for s in (1, -1):
                    k.box(GREEN_LT, (x + e, y + s * 9, -63), (2, 15, 114), 0.3, cell=130)
    # Edges of the deck
    for y, s in ((158, -1), (558, 1)):
        k.box(GREEN, (0, y, 62), (2 * HALF, 3, 44), 0.6, cell=100)
        k.box(GREEN_LT, (0, y + s * -4, 42), (2 * HALF, 10, 2.4), 0.4, cell=150)
        k.rivets(GREEN, (-HALF, y + s * 1.5, 46), (HALF, y + s * 1.5, 46), 30, Y * s)
    for x in (-HALF, HALF):
        k.box(GREEN, (x - math.copysign(1.5, x), 358, 62), (3, 396, 43), 0.6, cell=100)
        d = math.copysign(1, x)                             # open end between the girders: a braced frame, gussets, end plates
        for y in (236, 506):
            k.box(GREEN, (x - d * 1.2, y, -62), (2.4, 33, 116), 0.4, cell=70)
            for z in (-110, -62, -14):
                for e in (-9, 9):
                    k.rivet(GREEN_LT, (x, y + e, z), X * d, 1.9, 1.1)
        for z in (-16, -108):
            angle(k, GREEN_LT, (x - d * 8, 253, z), (x - d * 8, 489, z), 10, 1.2)
        for s in (1, -1):
            angle(k, GREEN, (x - d * (8 + s * 1.4), 371 - s * 116, -104), (x - d * (8 + s * 1.4), 371 + s * 116, -20), 9, 1.1)
            for z, up in ((-104, 1), (-20, -1)):
                k.plate(GREEN_LT, [(0, 0), (34, 0), (0, up * 30)], 1.2, (x - d * 6, 371 - s * 118, z - up * 6), Y * s, Z, 0.2)
        k.box(GREEN_LT, (x - d * 6, 371, -62), (1.4, 30, 26), 0.3)
        for a in (-9, 9):
            for b in (-8, 8):
                k.rivet(GREEN_LT, (x - d * 5.2, 371 + a, -62 + b), X * d, 1.9, 1.1)
    for x in range(-1250, 1251, 500):                       # working lamps under the deck, beside the crossing of the braces
        k.box(ZINC, (x, 322, -2), (24, 16, 6), 0.5)
        bulkhead(k, (x, 322, -4))
    for y, r in ((380, 2.6), (392, 1.8), (399, 1.8)):
        k.tube(ZINC, (-HALF + 4, y, -6), (HALF - 4, y, -6), r, sides=8, caps="none", cell=400)
    pipe = look(PAINT, (0.34, 0.42, 0.39), 0.5, 0.5)       # rain from the gutter
    for x in (-1052, 1052):
        k.pipe(pipe, rounded([(x, 598, 392), (x, 598, 374), (x, 566, 352), (x, 566, -40), (x, 540, -70), (x, 540, -120)], 12, 4), 4.4, 10)
        for z in (300, 200, 110, 20):
            k.box(ZINC_DK, (x, 563, z), (12, 9, 3), 0.3)


def platform(k):
    n = 10
    w = 2 * HALF / n
    for i in range(n):
        x = -HALF + w * (i + 0.5)
        tone = k.rng.uniform(-0.012, 0.012)
        lk = look(CONCRETE, tuple(c + tone for c in (0.53, 0.52, 0.50)), 0.78, 0.4)
        k.box(lk, (x, 390, 71), (w - 0.9, 328, 28), 0.7, cell=80)
        k.box(lk, (x, 193, 70), (w - 0.9, 64, 27), 0.6, cell=150)
        k.box(YELLOW, (x, 192.5, 84.0), (w - 0.9, 59, 1.6), 0.3, skip="-z", cell=60)
        if i: k.box(RUBBER, (x - w / 2, 358, 80.4), (1.8, 394, 6), 0, skip="-z-y+y", cell=100)      # sealed joints: no light falls through
    for y, wide in ((225.5, 2.0), (555.4, 3.6), (160, 3.4)):
        k.box(RUBBER, (0, y, 77), (2 * HALF - 2, wide, 8), 0, skip="-x+x", cell=300)
    for i in range(376):                                    # truncated domes
        for j in range(7):
            x, y = -HALF + 6 + 7.95 * i + 3.0, 167 + 8.5 * j
            c = Vector((x, y, 85.6))
            ring = [Vector((math.cos(a), math.sin(a), 0)) for a in (0.785, 2.356, 3.927, 5.498)]
            for a, b in zip(ring, ring[1:] + ring[:1]):
                k.solid(YELLOW, [Vector((x, y, 84.8)) + a * 2.1, Vector((x, y, 84.8)) + b * 2.1, c], [a * 0.7 + Z, b * 0.7 + Z, Z], [(x / 100 + p.x * 0.02, y / 100 + p.y * 0.02) for p in (a, b, Vector())], [(1.6, FAR, FAR, FAR)] * 3)
    k.box(CAST, (0, 160.5, 82.4), (2 * HALF - 1, 7, 5.2), 0.8, cell=150)
    k.box(RUBBER, (0, 157.4, 78), (2 * HALF - 1, 2.6, 8), 0.8, cell=300)
    for x in (-1125, -375, 375, 1125):
        k.label("behind", (x, 233, 85.12), 118, 15.2, X, Y, rough=0.6)
    for x in (-900, 0, 900):                                # drain slots
        k.box(ZINC_DK, (x, 540, 85.1), (90, 8, 0.8), 0.2, skip="-z")
        for i in range(17):
            k.box(DARK, (x - 40 + 5 * i, 540, 85.6), (1.8, 6, 0.1), 0, skip="-z")


def canopy(k):
    deep = lambda y: 13 + 30 * max(0.0, 1 - abs(y - 528) / (372 if y < 528 else 90)) ** 0.8
    ys = [594, 560, 528, 480, 430, 370, 310, 250, 200, 154]
    for x in COLUMNS:
        for s in (1, -1):
            k.sheet(GREEN, lambda u, v: (x + s * 0.7, 594 - 440 * u, roof(594 - 440 * u) - deep(594 - 440 * u) * (1 - v)), 11, 1, X * s, lambda u, v: 2 + 16 * abs(v - 0.5), size=(440, 30))
        k.flange(GREEN_LT, [(x, y, roof(y) - 0.7) for y in ys], X, 15, 1.4)
        k.flange(GREEN_LT, [(x, y, roof(y) - deep(y) + 0.7) for y in ys], X, 15, 1.4)
        for y in (200, 262, 358, 430):
            k.box(GREEN_LT, (x, y, roof(y) - deep(y) / 2), (12, 1.2, deep(y) - 3), 0)
        # Column with a rounded bracket towards the track
        top = roof(528) - deep(528)
        k.beam(GREEN, (x, 528, DECK), (x, 528, top + 6), 18, 20, 1.4, "I", Y)
        k.box(CAST, (x, 528, DECK + 1.2), (30, 34, 2.4), 0.4, skip="-z")
        for a in (-11, 11):
            for b in (-13, 13):
                k.bolt(CAST, (x + a, 528 + b, DECK + 2.4), Z, 1.5, 2.2)
        r = 74
        low = lambda y: roof(y) - deep(y)
        rise = r + low(518 - r) - top                       # the bend ends under the rib
        bent = lambda u: (518 - r * (1 - math.cos(math.pi / 2 * u)), top - r + rise * math.sin(math.pi / 2 * u) + 1)
        q = [(x, *bent(i / 8)) for i in range(9)]
        k.flange(GREEN_LT, q, X, 9, 1.4)
        for s in (1, -1):
            k.sheet(GREEN, lambda u, v: (x + s * 0.6, bent(u)[0], bent(u)[1] + (low(bent(u)[0]) + 1 - bent(u)[1]) * v), 8, 1, X * s, 4, size=(100, 40))
            for i in range(1, 7):
                k.rivet(GREEN, (x + s * 0.7, 521 - 9, top - 10 * i), X * s, 1.6, 1.1)
        k.box(YELLOW, (x, 528, DECK + 58), (18.8, 20.8, 10), 0.3)
    slope = lambda y: -math.degrees(math.atan2(roof(y - 1) - roof(y + 1), 2))
    for y in (166, 262, 356):
        k.box(GREEN, (0, y, roof(y) + 4.5), (2 * HALF, 6, 9), 0.5, cell=250)
    for y in (430, 510, 586):
        k.box(GREEN, (0, y, roof(y) + 4.5), (2 * HALF, 6, 9), 0.5, cell=250)
    # Steel sheet over the back half with standing seams, glass over the front (its panes are in the glass mesh)
    ym, l = 475, 250
    a = slope(ym)
    k.box(look(PAINT, (0.33, 0.42, 0.385), 0.46, 0.45), (0, ym, roof(ym) + 11.6), (2 * HALF + 6, l, 1.2), 0.2, roll=a, skip="-z", cell=100)
    k.box(SOFFIT, (0, ym, roof(ym) + 10.4), (2 * HALF + 6, l, 1.0), 0, roll=a, skip="+z", cell=150)
    for i in range(61):
        x = -HALF + 50 * i
        k.box(look(PAINT, (0.36, 0.45, 0.41), 0.46, 0.5), (x, ym, roof(ym) + 14.2), (1.8, l, 4.6), 0, roll=a, skip="-z", cell=260)
        if i % 2 == 0 and i < 60:
            k.box(SOFFIT, (x + 25, ym, roof(ym) + 9.4), (12, l - 4, 1.8), 0, roll=a, skip="+z", cell=260)
    ym = 253
    for i in range(31):
        k.box(ZINC, (-HALF + 100 * i, ym, roof(ym) + 12.4), (5, 206, 4.6), 0.4, roll=slope(ym), cell=220)
    k.box(GREEN, (0, 152, roof(152) + 5), (2 * HALF + 8, 5, 21), 0.8, cell=100)
    k.box(GREEN_LT, (0, 149, roof(152) - 4), (2 * HALF + 8, 5, 3), 0.4, cell=250)
    k.box(ZINC, (0, 602, 402), (2 * HALF + 8, 13, 11), 1.6, cell=250)       # gutter
    # Lamps: one short batten per bay, off by day
    for x in [-1200 + 300 * i for i in range(9)] + [-1430, 1430]:
        long = 150 if abs(x) < 1400 else 90
        z = roof(330) - 26
        for e in (-0.36, 0.36):
            k.tube(ZINC_DK, (x + e * long, 330, z + 2), (x + e * long, 330, roof(330) + 2), 0.7, sides=6)
        k.box(look(PAINT, (0.60, 0.62, 0.61), 0.4, 0.25), (x, 330, z), (long, 15, 6), 1.0, cell=200)
        k.lamp((x, 330, z - 3.2), (long - 8, 10), DAYLIGHT, 13, right=X, up=-Y)
    # Eyes and voices
    for x, d in ((-742, 1), (742, -1), (-1342, 1), (1342, -1)):
        k.box(SOFT, (x + d * 8, 420, roof(420) - 46), (18, 7, 8), 1.2, pitch=d * 14)
        k.tube(ZINC_DK, (x, 420, roof(420) - 30), (x + d * 3, 420, roof(420) - 43), 1.0, sides=6)
        k.lathe(look(PLASTIC, (0.02, 0.02, 0.025), 0.06, 0), (x + d * 17, 420, roof(420) - 48), [(2.6, 0), (0, 0.8)], 10, X * d)
    for x in (-1052, -452, 452, 1052):
        k.lathe(look(PAINT, (0.62, 0.64, 0.63), 0.45, 0.2), (x + 14, 300, roof(300) - 26), [(0, 0), (6.5, 1.5), (7, 3), (3, 9), (3, 13), (0, 13)], 14, (0.0, -0.5, -0.86))


def wall(k):
    """Windscreen: cream panels in green frames below, glass above; name signs read from the train and from the street."""
    y = SCREEN
    posts = wall_posts()
    for x in posts:
        k.box(GREEN, (x, y, 210), (7, 9, 250), 0.6, skip="-z", cell=130)
    for x0, x1 in ((-HALF, -GATE), (GATE, HALF)):
        m, l = (x0 + x1) / 2, x1 - x0
        for z, h, d in ((89, 8, 10), (187, 7, 11), (330, 9, 10)):
            k.box(GREEN, (m, y, z), (l, d, h), 0.6, cell=150)
        k.box(INOX_DK, (m, y - 8, 189), (l, 4, 3), 0.6, cell=300)
    k.box(GREEN, (0, y, 330), (2 * GATE, 10, 9), 0.6, cell=150)
    for a, b in zip(posts, posts[1:]):
        if b - a > 180:
            continue
        w = b - a - 7
        c = (a + b) / 2
        poster = abs(abs(c) - 600) < 60
        if poster:   # lit case, seen from both sides
            k.box(BLACK, (c, y, 258), (w + 2, 14, 137), 1.0, cell=150)
            for s in (1, -1):
                k.label("ad", (c, y + s * 7.2, 258), 87, 130.5, X * -s, Z, light=1, rough=0.12, slot="St_AdA" if (c > 0) == (s > 0) else "St_AdB")
        k.box(IVORY, (c, y, 138), (w + 1, 3, 92), 0, skip="-x+x-z+z", cell=50)
        if w > 40:
            for z in (112, 138, 164):      # pressed ribs
                k.box(IVORY, (c, y, z), (w - 10, 5.4, 5), 1.4, cell=200)
        if not poster:
            k.box(GREEN_LT, (c, y, 272), (w, 4, 3), 0.3, cell=200)
    for x in (-900, -300, 300, 900):       # names
        k.box(BLACK, (x, y, 301), (286, 13, 45), 1.0, cell=150)
        for s in (1, -1):
            k.label("name", (x, y + s * 6.7, 301), 281, 39.7, X * -s, Z, light=2.2, rough=0.28)
    for x in (-1200, 1200):                # map, notice and the strip of stops
        k.box(BLACK, (x, y - 9, 222), (92, 4, 124), 0.8, cell=99)
        k.label("map", (x, y - 11.2, 222), 82, 117, X, Z, light=0.7, rough=0.12)
        k.box(BLACK, (x + 100, y - 7, 226), (52, 3, 74), 0.6)
        k.label("notice", (x + 100, y - 8.7, 226), 47, 69.6, X, Z, light=0.5, rough=0.2)
        k.box(BLACK, (x - 98, y - 7, 252), (96, 3, 18), 0.5)
        k.label("strip", (x - 98, y - 8.7, 252), 93, 13.4, X, Z, light=0.8, rough=0.2)
    # Ends of the platform: glass, a low gate, a warning
    for s in (1, -1):
        x = s * (HALF - 6)
        k.box(IVORY, (x, 472, 138), (3, 150, 92), 0, skip="-y+y-z+z", cell=50)
        k.box(GREEN, (x, 474, 210), (8, 6, 250), 0.6, skip="-z", cell=130)
        for y1 in (437.5, 510.5):
            for z in (112, 138, 164):
                k.box(IVORY, (x, y1, z), (5.4, 58, 5), 1.4, cell=200)
            k.box(GREEN_LT, (x, y1, 295), (4, 66, 3), 0.3, cell=200)
        k.box(BLACK, (x, 474, 311), (11, 146, 24), 0.8, cell=99)           # the name once more, small
        for e in (1, -1):
            k.label("name", (x + e * 5.7, 474, 311), 141, 19.9, Y * e, Z, light=2.0, rough=0.28)
        for z, h in ((89, 8), (187, 7), (330, 9)):
            k.box(GREEN, (x, 474, z), (9, 152, h), 0.6, cell=160)
        k.box(GREEN, (x, 398, 210), (8, 7, 250), 0.6, skip="-z", cell=130)
        for y1 in (170, 284):
            k.box(GREEN, (x, y1, 138), (6, 6, 106), 0.5, skip="-z")
        for z in (188, 96):
            k.box(GREEN, (x, 282, z), (4.4, 228, 4.4), 0.5, cell=240)
        for i in range(19):
            k.box(GREEN, (x, 182 + 11.4 * i, 142), (1.8, 1.8, 90), 0, skip="-z+z", cell=99)
        k.plate(ZINC, rounded_rect(48, 48, 3), 0.5, (x - s * 3.6, 228, 150), Y * s, Z, 0.1)
        k.label("no_track", (x - s * 4.0, 228, 150), 46, 46, -Y * s, Z, rough=0.35)


def furniture(k):
    for x in (-1050, -450, 450, 1050):     # benches
        with k.at(x, 498, DECK):
            for i in range(4):
                k.box(OAK, (0, -31 + 9.4 * i, 44), (176, 8.2, 3.4), 0.6, cell=150)
            for i in range(3):
                k.box(OAK, (0, 8.5 + 1.8 * i, 58 + 11.5 * i), (176, 3.0, 9.4), 0.6, roll=-9, cell=150)
            for e in (-70, 0, 70):
                k.box(CAST, (e, -16, 40.6), (5, 42, 3.6), 0.5)
                k.box(CAST, (e, -30, 20), (5, 5, 40), 0.5, skip="-z")
                k.box(CAST, (e, 4, 20), (5, 5, 40), 0.5, skip="-z")
                k.box(CAST, (e, 10, 62), (4, 4, 44), 0.5, roll=-9)
                k.box(CAST, (e, -13, 1), (9, 48, 2), 0.4, skip="-z")
            for e in (-35, 35):
                k.pipe(CAST, rounded([(e, -34, 45), (e, -34, 65), (e, 6, 67)], 7, 4), 1.6, 8)
    for i, x in enumerate((-196, -160, -124)):  # bins by the way out
        tone = (look(PAINT, (0.16, 0.17, 0.175), 0.42, 0.4), look(PAINT, (0.10, 0.31, 0.19), 0.42, 0.4), look(PAINT, (0.10, 0.25, 0.48), 0.42, 0.4))[i]
        k.box(tone, (x, 516, DECK + 48), (34, 40, 92), 2.0, cell=99)
        k.box(INOX_DK, (x, 516, DECK + 96), (35, 41, 4), 0.8)
        k.lathe(DARK, (x, 516, DECK + 98.1), [(10.5, 0), (0, 0.1)], 18)
        k.lathe(INOX, (x, 516, DECK + 98), [(13, 0), (13, 0.8), (10.4, 0.8), (10.4, 0)], 18)
        k.label("bin%d" % i, (x, 495.8, DECK + 74), 28, 7.9, X, Z, rough=0.4)
        k.box(DARK, (x, 516, DECK + 1), (30, 36, 2), 0, skip="-z")
    for x in (190, 268):                   # ticket machines
        k.box(look(PAINT, (0.20, 0.24, 0.26), 0.36, 0.3), (x, 512, DECK + 88), (66, 44, 172), 2.0, cell=99)
        k.box(INOX, (x, 489.6, DECK + 82), (58, 2, 120), 0.6, cell=99)
        k.label("ticket", (x - 7, 488.4, DECK + 112), 36, 55, X, Z, light=-1.6, rough=0.10)
        k.box(BLACK, (x + 20, 488.2, DECK + 118), (10, 2.4, 16), 0.4)
        k.lamp((x + 20, 486.9, DECK + 121), (6, 5), (0.3, 1.0, 0.6), -1.5, right=X, up=Z)
        k.box(BLACK, (x, 487.6, DECK + 58), (30, 4, 11), 0.8)
        k.box(INOX_DK, (x + 20, 487.8, DECK + 92), (11, 3, 5), 0.5)
        k.box(look(PAINT, (0.0, 0.40, 0.41), 0.36, 0.25), (x, 511, DECK + 177), (68, 46, 7), 1.2)
        k.box(DARK, (x, 512, DECK + 1), (62, 40, 2), 0, skip="-z")
    x = 356                                # help point
    k.box(look(PAINT, (0.09, 0.22, 0.46), 0.34, 0.25), (x, 520, DECK + 91), (30, 24, 182), 2.4, cell=110)
    k.label("help", (x, 507.8, DECK + 132), 24, 53.3, X, Z, light=1.4, rough=0.22)
    k.bulb((x, 520, DECK + 182), [(7, 0), (7, 7), (5.6, 10), (0, 11)], (0.25, 0.5, 1.0), 9, 16)
    red = look(PAINT, (0.62, 0.06, 0.05), 0.35, 0.3)
    k.box(red, (-392, 540, DECK + 118), (30, 16, 62), 1.2)
    k.box(BLACK, (-392, 531.6, DECK + 118), (22, 1, 50), 0.2)
    # Departures over the platform, the way out
    for x in (-600, 600):
        z = 346
        k.box(BLACK, (x, 318, z), (13, 172, 54), 1.6, cell=99)
        for s in (1, -1):
            k.box(INOX_DK, (x + s * 6.6, 318, z), (0.8, 166, 48.4), 0.2, cell=99)
            k.label("due", (x + s * 7.2, 318, z), 158, 44.9, Y * s, Z, light=-3.6, rough=0.14)
            k.tube(ZINC_DK, (x, 318 + s * 60, z + 26), (x, 318 + s * 60, roof(318 + s * 60) + 1), 1.4, sides=8)
    for x in (-300, 300):
        z = 352
        k.box(BLACK, (x, 440, z), (10, 146, 33), 1.0, cell=99)
        for s in (1, -1):
            k.label("exit", (x + s * 5.2, 440, z), 141, 29.6, Y * s, Z, light=3.0, rough=0.26)
            k.tube(ZINC_DK, (x, 440 + s * 54, z + 16), (x, 440 + s * 54, roof(440 + s * 54) + 1), 1.2, sides=8)
    k.box(BLACK, (0, 543, 352), (190, 9, 41), 1.0, cell=99)
    k.label("exit", (0, 538.2, 352), 178, 37.3, X, Z, light=3.0, rough=0.26)


def bridge(k):
    y0, y1, w = BACK, 1000.0, 90.0
    m, l = (y0 + y1) / 2, y1 - y0
    for s in (1, -1):
        x = s * (w + 7)
        k.box(GREEN, (x, m, 53), (3, l, 60), 0.6, cell=80)
        for z in (24, 83):
            k.box(GREEN_LT, (x, m, z), (14, l, 3), 0.5, cell=150)
        k.rivets(GREEN, (x + s * 1.5, y0, 34), (x + s * 1.5, y1, 34), 18, X * s)
        k.rivets(GREEN, (x + s * 1.5, y0, 74), (x + s * 1.5, y1, 74), 18, X * s)
        k.box(GREEN, (x, m, 102), (6, l, 36), 0.6, cell=120)
        for i in range(5):
            y = y0 + 4 + (l - 8) * i / 4
            k.box(GREEN, (x, y, 206), (8, 8, 244), 0.7, cell=130)
            k.box(GREEN_LT, (x + s * 4, y, 53), (6, 1.6, 56), 0.3)
        k.box(GREEN, (x, m, 324), (8, l, 9), 0.6, cell=150)
        k.box(GREEN, (x, m, 214), (5, l, 4), 0.5, cell=150)
        k.pipe(INOX, [(s * (w - 7), y0 + 4, DECK + 92), (s * (w - 7), y1 - 2, DECK + 92)], 2.1, 10)
        for i in range(4):
            y = y0 + 58 + (l - 116) * i / 3
            k.pipe(INOX_DK, rounded([(s * (w - 7), y, DECK + 90), (s * (w - 7), y, DECK + 84), (s * (w + 4), y, DECK + 84)], 3, 3), 0.8, 6)
    for i in range(4):
        y = y0 + 55 + 110 * i
        k.beam(GREEN, (-w - 6, y, 42), (w + 6, y, 42), 12, 32, 1.1, "I")
    k.box(SLAB, (0, m, 72), (2 * w + 10, l, 26), 0.4, skip="-y", cell=110)
    k.box(look(PLASTIC, (0.115, 0.12, 0.125), 0.86, 0.2), (0, m, DECK - 0.2), (2 * w - 24, l - 8, 1.0), 0.2, skip="-z", cell=110)
    for i in range(14):                    # ribs of the mat
        k.box(look(PLASTIC, (0.15, 0.155, 0.16), 0.8, 0.2), (-73 + 11.2 * i, m, DECK + 0.4), (3, l - 10, 0.5), 0, skip="-z-y+y", cell=220)
    k.box(look(PAINT, (0.33, 0.42, 0.385), 0.46, 0.45), (0, m, 334), (2 * w + 40, l - 2, 5), 0.8, skip="-z", cell=100)
    k.box(SOFFIT, (0, m, 331), (2 * w + 38, l - 4, 1), 0, skip="+z", cell=110)
    for i in range(8):
        k.box(look(PAINT, (0.36, 0.45, 0.41), 0.46, 0.5), (0, y0 + 30 + 54 * i, 338), (2 * w + 38, 1.8, 4), 0, skip="-z", cell=240)
    for y in (y0 + 110, y0 + 330):
        k.box(look(PAINT, (0.60, 0.62, 0.61), 0.4, 0.25), (0, y, 327), (100, 15, 6), 1.0, cell=200)
        k.lamp((0, y, 323.8), (92, 10), DAYLIGHT, 12, right=X, up=-Y)


def station(k):
    with k.at(yaw=180):
        structure(k)
        platform(k)
        canopy(k)
        wall(k)
        furniture(k)
        bridge(k)
        h = HALF
        k.block((-h, FRONT, 40), (h, BACK, DECK))
        for y in (236, 506):
            k.block((-h, y - 17, -125), (h, y + 17, 40))
        k.block((-h, SCREEN - 6, DECK), (-GATE, SCREEN + 6, 340))
        k.block((GATE, SCREEN - 6, DECK), (h, SCREEN + 6, 340))
        for s in (1, -1):
            k.block((s * (h - 8), 168, DECK), (s * (h - 2), 396, 192))
            k.block((s * (h - 9), 396, DECK), (s * (h - 1), SCREEN, 340))
            k.block((s * 90, BACK, DECK), (s * 101, 1000, 330))
            k.block((s * 90, BACK, 22), (s * 104, 1000, DECK))
        for i in range(8):                                  # the roof slopes: eight steps, none more than 4 off
            y0, y1 = 150 + 56.75 * i, 150 + 56.75 * (i + 1)
            k.block((-h, y0, roof((y0 + y1) / 2) + 1), (h, y1, roof((y0 + y1) / 2) + 13))
        for x in COLUMNS:
            k.block((x - 10, 517, DECK), (x + 10, 539, roof(528) - 40))
        k.block((341, 508, DECK), (371, 532, DECK + 184))
        k.block((-407, 531, DECK + 87), (-377, 544, DECK + 149))
        k.block((-90, BACK, 40), (90, 1000, DECK))
        k.block((-110, BACK, 329), (110, 1000, 338))
        for x in (-1050, -450, 450, 1050):
            k.block((x - 88, 460, DECK), (x + 88, 506, DECK + 47))
        k.block((156, 490, DECK), (302, 536, DECK + 180))
        k.block((-214, 495, DECK), (-106, 537, DECK + 98))


def station_glass(k):
    with k.at(yaw=180):
        for i in range(30):
            x0, x1 = -HALF + 100 * i + 2.5, -HALF + 100 * i + 97.5
            for a, b in ((156, 253), (253, 352)):
                k.pane([(x0, a, roof(a) + 12.5), (x1, a, roof(a) + 12.5), (x1, b, roof(b) + 12.5), (x0, b, roof(b) + 12.5)], 1.0)
        posts = wall_posts()
        for a, b in zip(posts, posts[1:]):
            c = (a + b) / 2
            if b - a > 180 or abs(abs(c) - 600) < 60:
                continue
            k.pane([(a + 3.6, SCREEN, 191), (b - 3.6, SCREEN, 191), (b - 3.6, SCREEN, 270), (a + 3.6, SCREEN, 270)], 1.0)
            if not any(abs(c - x) < 143 for x in (-900, -300, 300, 900)):
                k.pane([(a + 3.6, SCREEN, 274), (b - 3.6, SCREEN, 274), (b - 3.6, SCREEN, 325), (a + 3.6, SCREEN, 325)], 1.0)
        for s in (1, -1):
            x = s * (HALF - 6)
            for y0, y1 in ((402, 470.6), (477.4, 546)):
                k.pane([(x, y0, 191), (x, y1, 191), (x, y1, 293), (x, y0, 293)], 1.0)
            for i in range(4):
                y0, y1 = BACK + 8 + 108 * i, BACK + 108 * (i + 1)
                for z0, z1 in ((121, 211), (217, 319)):
                    k.pane([(s * 97, y0, z0), (s * 97, y1, z0), (s * 97, y1, z1), (s * 97, y0, z1)], 1.0)


# ---------------------------------------------------------------- the lift
POST = 103.0


def lift(H):
    def make(k):
        """Glass shaft on the pavement. The upper landing is level with z = H; the head of the shaft stands above it. Cabin and door leaves are pieces of their own: they move."""
        top = H + 300.0
        levels = [250.0 * i for i in range(1, round(H / 250) + 1)]
        with k.at(yaw=180):
            k.box(CEMENT, (0, 0, -1.4), (220, 220, 9.2), 0.8, skip="-z", cell=75)
            k.box(INOX_DK, (0, 100, 3.4), (110, 18, 0.8), 0.2, skip="-z")
            for sx in (1, -1):
                for sy in (1, -1):
                    k.box(GREEN, (sx * POST, sy * POST, top / 2), (13, 13, top - 3), 0.9, skip="-z", cell=125)
                    k.box(CAST, (sx * 98, sy * 98, 4.6), (23, 23, 3), 0.5, skip="-z")
                    for a, b in ((-7.5, 7.5), (7.5, -7.5), (-7.5, -7.5)):
                        k.bolt(CAST, (sx * (98 + a * 0.95), sy * (98 + b * 0.95), 6), Z, 1.3, 1.8)
            for z in levels + [H + 236.0, top - 2]:
                for s in (1, -1):
                    k.box(GREEN, (0, s * POST, z - 6), (2 * POST - 13, 9, 12), 0.7, cell=110)
                    k.box(GREEN, (s * POST, 0, z - 6), (9, 2 * POST - 13, 12), 0.7, cell=110)
                    for e in (1, -1):       # bolted corners
                        k.box(GREEN_LT, (e * 88, s * (POST + 4.8), z - 6), (16, 1.0, 9), 0.2)
                        k.box(GREEN_LT, (s * (POST + 4.8), e * 88, z - 6), (1.0, 16, 9), 0.2)
                        for d in (-4, 4):
                            k.rivet(ZINC_DK, (e * 88 + d, s * (POST + 5.3), z - 6), Y * s, 1.5, 1.2)
                            k.rivet(ZINC_DK, (s * (POST + 5.3), e * 88 + d, z - 6), X * s, 1.5, 1.2)
            for s in (1, -1):               # middle bars
                k.box(GREEN, (s * POST, 0, (H + 230) / 2 + 8), (6, 5, H + 210), 0.5, cell=250)
            k.box(GREEN, (0, POST, (H + 226 + 273) / 2), (5, 6, H + 226 - 273), 0.5, cell=250)
            k.box(GREEN, (0, -POST, (H - 14) / 2 + 6), (5, 6, H - 24), 0.5, cell=250)
            for s in (1, -1):
                k.box(INOX_DK, (s * (POST + 1), 0, 22), (3, 193, 34), 0.6, cell=100)
            k.box(INOX_DK, (0, -POST - 1, 22), (193, 3, 34), 0.6, cell=100)
            # Head of the shaft: panels with louvres round the drive
            for a in range(4):
                with k.at(yaw=90 * a):
                    k.box(GREEN, (POST - 0.5, 0, H + 261.5), (3, 193, 53), 0.4, cell=70)
                    for i in range(6):
                        k.box(GREEN_LT, (POST + 2, 0, H + 248 + 6.6 * i), (5, 120, 1.2), 0.2, pitch=28, cell=140)
            k.box(look(PAINT, (0.33, 0.42, 0.385), 0.46, 0.45), (0, 0, top + 2.5), (224, 224, 9), 1.6, cell=75)
            k.box(ZINC, (-40, 30, top + 20), (70, 60, 28), 1.4)
            for i in range(5):
                k.box(ZINC_DK, (-4, 30, top + 11 + 4.6 * i), (4, 50, 1), 0, pitch=24)
            k.tube(ZINC_DK, (70, 60, top + 6), (70, 60, top + 110), 1.4, 0.8, 8)
            k.bulb((70, 60, top + 110), [(2.6, 0), (3.2, 3), (2.2, 6), (0, 7)], (1.0, 0.10, 0.06), 9, 10)
            # Doorways: +y at the pavement, -y at the bridge. The leaves (lift_door) slide behind the side panels
            for z, s in ((3.2, 1), (H, -1)):
                y = s * (POST + 1.5)
                for e in (1, -1):
                    k.box(INOX, (e * 54, y, z + 112), (12, 11, 224), 0.6, cell=130, skip="-z")
                    k.box(GREEN, (e * 80, y - s * 1.5, z + 60), (40, 4, 120), 0.4, cell=80)
                k.box(INOX, (0, y, z + 216.5), (121.6, 12.6, 17), 0.7)
                k.box(INOX_DK, (0, s * 97.6, z + 212), (196, 6, 7), 0.4, cell=99)          # their track
                k.box(BLACK, (0, y + s * 1.5, z + 240), (132, 12, 28), 0.8)
                k.label("station" if s > 0 else "exit", (0, y + s * 7.7, z + 240), 126 if s > 0 else 122, 25.6, X * -s, Z, light=3.0, rough=0.26)
                k.box(INOX, (s * 68, y + s * 4.6, z + 104), (13, 3, 30), 0.8)
                k.lathe(CHROME, (s * 68, y + s * 6.1, z + 108), [(3, 0), (3, 0.6), (2.2, 0.8), (0, 0.8)], 14, Y * s)
                k.lamp((s * 68, y + s * 6.3, z + 98), (4, 2), (0.4, 0.9, 1.0), -2.0, right=X * -s, up=Z)
            k.box(INOX_DK, (0, -102, H - 1.6), (120, 14, 3.2), 0.4, cell=99)                 # sill at the bridge
            k.box(GREEN, (0, 124, 272), (150, 46, 4), 0.8, cell=99)                           # rain roof at the pavement on two curved brackets
            k.lamp((0, 124, 269.8), (70, 9), DAYLIGHT, 12, right=X, up=-Y)
            for e in (1, -1):
                k.box(GREEN, (e * 71, 108.6, 255), (5, 2.4, 34), 0.4)
                k.flange(GREEN, [(e * 71, 109.5 + 32 * (1 - math.cos(math.pi / 2 * i / 6)), 240 + 30 * math.sin(math.pi / 2 * i / 6)) for i in range(7)], X, 4, 1.6)
                k.plate(GREEN, [(0, 0), (30, 26), (30, 30), (0, 30)], 0.8, (e * 71, 109.5, 240), Y, Z, 0.1)
                for z in (243, 266): k.bolt(ZINC_DK, (e * 71, 109.8, z), Y, 1.1, 1.0, False)
            for s in (1, -1):
                k.box(BLACK, (s * (POST + 7), 64, 336), (5, 50, 50), 0.8)
                k.label("icon", (s * (POST + 9.7), 64, 336), 46, 46, Y * s, Z, light=2.0, rough=0.26)
            # Inside: the cabin (its own piece) is drawn up two rails by magnets: iron teeth in a steel channel, no ropes
            for s in (1, -1):
                k.box(CAST, (s * 84.6, 0, top / 2), (3, 12, top - 12), 0.4, cell=300)
                for i in range(int((top - 30) / 20)):
                    k.box(INOX_DK, (s * 82, 0, 22 + 20 * i), (2.6, 8, 13), 0, skip="+x" if s > 0 else "-x", cell=99)
                for z in levels:
                    k.box(ZINC_DK, (s * 92.5, 0, z - 6), (14, 14, 8), 0.4)
            k.box(ZINC_DK, (93, 40, (H + 200) / 2), (4, 12, H + 180), 0.3, cell=250)         # cable duct
            for i, z in enumerate(levels):
                k.box(ZINC, (92, -92, z - 70), (8, 8, 62), 0.6)
                k.lamp((87.8, -92, z - 70), (5, 54), DAYLIGHT, 8, right=-Y, up=Z)
            # A hollow shaft: posts, panes, the panels round the two doorways, floor and roof
            k.block((-110, -110, -6), (110, 110, 3.2))
            k.block((-112, -112, H + 236), (112, 112, top + 7))
            for s in (1, -1):
                k.block((s * 98, -110, 0), (s * 108, 110, H + 236))
                for z, side in ((0, 1), (H, -1)):
                    k.block((s * 48, side * 99, z), (s * 98, side * 108, z + 236))
            k.block((-48, 99, 212), (48, 108, H + 236))
            k.block((-98, 99, 236), (98, 108, H + 236))
            k.block((-98, -108, 0), (98, -99, H))
            k.block((-48, -108, H + 209), (48, -99, H + 236))
            k.block((-75, 101, 269), (75, 147, 274))
    return make


def lift_door(k):
    """One of the two leaves of a landing: from the middle of the doorway to +x, its feet at z = 0. The other one is the same turned by 180 degrees; both slide outwards by 46."""
    for x, w in ((3.4, 5), (45, 5)):
        k.box(INOX, (x, 0, 104), (w, 3.0, 206), 0.5, cell=130)
    for z, h in ((8, 14), (106, 4), (204, 7)):
        k.box(INOX, (24.2, 0, z), (46.6, 2.8, h), 0.5, cell=70)
    k.box(RUBBER, (0.7, 0, 104), (1.0, 2.2, 205), 0, cell=250)
    for s in (1, -1):
        k.box(CHROME, (8.6, s * 2.4, 106), (1.8, 1.8, 34), 0.6)
    k.block((0.2, -1.7, 0), (47.5, 1.7, 207))


def lift_door_glass(k):
    for z0, z1 in ((15, 104), (108, 200.5)):
        k.pane([(5.9, 0, z0), (42.5, 0, z0), (42.5, 0, z1), (5.9, 0, z1)], 0.8)


CAB, REACH = 72.0, 94.0              # half width of the cabin, half depth: it is open to both doorways


def cabin(k):
    """The cabin of both lifts, its floor at z = 0. It stands behind the lower doorway when that is where the shaft's plinth is, and is level with the bridge at z = H."""
    with k.at(yaw=180):
        k.box(INOX_DK, (0, 0, -5), (2 * CAB, 2 * REACH, 8.8), 0.6, cell=75)
        k.box(look(PAINT, (0.28, 0.30, 0.31), 0.5, 0.3), (0, 0, 237.5), (2 * CAB, 2 * REACH, 12), 0.8, cell=75)
        k.box(ZINC_DK, (-20, 20, 250), (60, 50, 14), 1.0)
        for s in (1, -1):
            for e in (1, -1):
                k.box(INOX, (s * (CAB - 3), e * (REACH - 3), 115), (6, 6, 231), 0.6, cell=130)
                for z in (24, 214): k.box(CAST, (s * 79.5, e * 9.6, z), (10, 6, 26), 0.6)     # magnets on either side of the rail
            k.box(CAST, (s * 75.4, 0, 116), (3, 26, 256), 0.5, cell=99)
            for y in (-48.5, 48.5):                                                           # brushed steel outside, two pressed ribs, a dark foot
                k.box(INOX, (s * (CAB - 1), y, 52), (2, 85, 100), 0.4, cell=60)
                k.box(INOX_DK, (s * (CAB + 0.4), y, 6), (2, 85, 10), 0.4, cell=60)
                for z in (38, 70): k.box(INOX, (s * (CAB + 0.4), y, z), (1.4, 78, 3.2), 0.5, cell=60)
            k.box(INOX_DK, (s * (CAB - 1), 0, 103), (5, 2 * REACH - 12, 3), 0.5, cell=99)
            k.box(INOX_DK, (0, s * (REACH - 3), 222), (2 * CAB - 12, 5, 18), 0.6, cell=99)
        steel, plate, dark, mat = (look(PLASTIC, c, r, 0) for c, r in (((0.46, 0.47, 0.46), 0.32), ((0.60, 0.59, 0.56), 0.4), ((0.12, 0.125, 0.13), 0.45), ((0.15, 0.155, 0.16), 0.8)))
        with k.cabin():
            k.sheet(mat, lambda u, v: (-CAB + 2 * CAB * u, -REACH + 2 * REACH * v, 0), 6, 8, Z)
            k.sheet(plate, lambda u, v: (-CAB + 2 * CAB * u, -REACH + 2 * REACH * v, 230.6), 6, 8, -Z)
            for s in (1, -1):
                k.box(look(PLASTIC, (0.70, 0.50, 0.09), 0.7, 0), (0, s * (REACH - 5), 0.2), (100, 7, 0.5), 0, skip="-z", cell=30)
                for i in range(3):                         # wall panels with dark joints between them
                    k.box(steel, (s * (CAB - 2.6), -58 + 58 * i, 55), (1.4, 55, 84), 0.5, cell=24)
                k.box(dark, (s * (CAB - 2.2), 0, 52), (0.8, 174, 100), 0, cell=60)
                k.box(dark, (s * (CAB - 3), 0, 6), (1.6, 174, 11), 0.3, cell=60)
                k.pipe(steel, rounded([(s * (CAB - 2), -66, 90), (s * (CAB - 8), -66, 90), (s * (CAB - 8), 66, 90), (s * (CAB - 2), 66, 90)], 4, 3), 1.7, 8, caps=False)
                k.box(dark, (0, s * (REACH - 6), 222), (76, 1.6, 13), 0.3)
                k.lamp((0, s * (REACH - 7), 222), (18, 5), (1.0, 0.55, 0.12), -1.1, right=X * s, up=Z)
                k.lamp((-16 * s, s * (REACH - 7), 222), (3.4, 5), (1.0, 0.55, 0.12), -1.1, right=X * s, up=Z)
            k.box(dark, (CAB - 5.4, 72, 128), (4, 17, 62), 0.8, cell=30)                     # buttons
            for i, tone in enumerate(((0.85, 0.80, 0.70), (0.85, 0.80, 0.70), (1.0, 0.12, 0.08))):
                k.lamp((CAB - 7.55, 72, 138 - 11 * i), (5, 5), tone, -0.8, right=-Y, up=Z)
            k.lamp((CAB - 7.55, 72, 152), (11, 8), (0.25, 0.75, 0.9), -0.8, right=-Y, up=Z)
        for x in (-34, 34):
            for y in (-50, 0, 50):
                k.lathe(INOX, (x, y, 230.4), [(9, 0), (9, 0.8), (7.4, 0.8)], 16, -Z)
                k.tube_light((x, y, 229.9), (10.4, 10.4), 3.2)
        k.label("doors", (-(CAB - 3.5), 0, 73), 34, 7.5, Y, Z, light=-0.5, rough=0.4)
        k.block((-CAB - 4, -REACH, -9), (CAB + 4, REACH, 0))
        k.block((-CAB - 4, -REACH, 231), (CAB + 4, REACH, 244))
        for s in (1, -1): k.block((s * (CAB - 4), -REACH, 0), (s * (CAB + 4), REACH, 231))


def cabin_glass(k):
    with k.at(yaw=180):
        for s in (1, -1):
            for y0, y1 in ((-87.6, -14), (14, 87.6)):
                k.pane([(s * (CAB - 2), y0, 105), (s * (CAB - 2), y1, 105), (s * (CAB - 2), y1, 230), (s * (CAB - 2), y0, 230)], 1.0)


def lift_glass(H):
    def make(k):
        with k.at(yaw=180):
            levels = [40.0] + [250.0 * i for i in range(1, round(H / 250) + 1)] + [H + 236.0]
            for z0, z1 in zip(levels, levels[1:]):
                a, b = (z0 + 1 if z0 > 40 else z0), z1 - 13
                for s in (1, -1):
                    for y0, y1 in ((-96, -3), (3, 96)):
                        k.pane([(s * POST, y0, a), (s * POST, y1, a), (s * POST, y1, b), (s * POST, y0, b)], 1.2)
                door = {1: z0 < 100, -1: z0 >= H}
                for s in (1, -1):
                    if door[s]:
                        continue
                    for x0, x1 in ((-96, -3), (3, 96)):
                        k.pane([(x0, s * POST, a), (x1, s * POST, a), (x1, s * POST, b), (x0, s * POST, b)], 1.2)
            for z, s in ((3.2, 1), (H, -1)):
                high = 239.0 if s > 0 else H + 225.0
                for e in (1, -1):
                    k.pane([(e * 80 - 18, s * POST, z + 121), (e * 80 + 18, s * POST, z + 121), (e * 80 + 18, s * POST, high), (e * 80 - 18, s * POST, high)], 0.8)
    return make
