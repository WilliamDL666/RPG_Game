"""The magnetic train of the elevated railway (see blender_build_elevated.py): brushed steel sides, a black window band, painted doors, a lit inside one can look through.

Same size and frame as the first train of the city: the car runs from x = -700 to 700, the nose from -700 to 765, half width 145, z 40 to 350, magnets at |y| 65 to 111."""
from elevated_shapes import *
from elevated_shapes import street

STEEL_SIDE = look(BRUSHED, (0.70, 0.71, 0.71), 0.38, 0.2)
STEEL_LOW = look(BRUSHED, (0.56, 0.56, 0.55), 0.46, 0.8)
SEAM = look(PLASTIC, (0.10, 0.10, 0.10), 0.7, 0)
BAND = look(ENAMEL, (0.062, 0.065, 0.070), 0.20, 0.1)
SCREEN = look(PLASTIC, (0.012, 0.014, 0.018), 0.045, 0)
MARINE = look(ENAMEL, (0.045, 0.270, 0.285), 0.28, 0.6)
ROOF = look(ENAMEL, (0.47, 0.485, 0.485), 0.50, 0.7)
UNDER = look(PAINT, (0.16, 0.165, 0.17), 0.62, 0.45)
FLOOR, SILL, SHOULDER, TOP = 74.0, 62.0, 292.0, 346.0          # the train floats 11 above the rail: its floor is level with the platform at 85
LEDGE = 72.0                         # lower edge of the doorways
BAND_LOW, WIN_LOW, WIN_HIGH, DOOR_HIGH = 163.0, 173.0, 263.0, 284.0
DOOR = 66.0                          # half width of a doorway
CAB = 520.0                          # the nose begins to bend here


def half_width(z):
    if z < SILL:
        return 134 + 11 * math.sin(math.pi / 2 * max(0.0, (z - 44) / (SILL - 44)))
    if z <= SHOULDER:
        return 145.0
    return 96 + 49 * math.sqrt(max(0.0, 1 - ((z - SHOULDER) / (TOP - SHOULDER)) ** 2))


def layout(nose):
    """Doorways, windows as (middle, width) and the length of the straight side."""
    if nose:
        return (-430, -60), [(-593, 150), (-245, 156), (84, 116), (222, 132), (352, 84)], (-698, CAB)         # both doors open within the 30 m of platform
    return (-430, 0, 430), [(-593, 150), (-302, 104), (-128, 104), (128, 104), (302, 104), (593, 150)], (-698, 698)


def profile(z):
    """How far the nose reaches at height z."""
    p = [(44, 726), (60, 742), (80, 754), (105, 761), (130, 760), (163, 752), (200, 736), (250, 706), (300, 668), (330, 638), (346, 616), (352, 604)]
    for (z0, x0), (z1, x1) in zip(p, p[1:]):
        if z <= z1 or z1 == 352:
            t = max(0.0, min(1.0, (z - z0) / (z1 - z0)))
            return x0 + (x1 - x0) * t


FULL = 2 / 2.75


def nose_point(t, z, out=0.0):
    """t from -90 to 90 degrees round the front; out lifts off the surface."""
    def at(t, z):
        a = math.radians(max(-90.0, min(90.0, t)))
        return Vector((CAB + (profile(z) - CAB) * max(0.0, math.cos(a)) ** FULL, half_width(z) * math.copysign(abs(math.sin(a)) ** FULL, a), z))
    p = at(t, z)
    return p + nose_normal(t, z) * out if out else p


def nose_normal(t, z):
    if abs(t) > 88.5:
        return Vector((0, math.copysign(1, t), 0)) if z <= SHOULDER else Vector((0, math.copysign(half_width(z) - 90, t), (z - SHOULDER) * 0.9)).normalized()
    def at(t, z):
        a = math.radians(t)
        return Vector((CAB + (profile(z) - CAB) * math.cos(a) ** FULL, half_width(z) * math.copysign(abs(math.sin(a)) ** FULL, a), z))
    z = min(max(z, 46.0), 344.0)
    u = at(min(t + 1.2, 89.5), z) - at(max(t - 1.2, -89.5), z)
    v = at(t, z + 1.5) - at(t, z - 1.5)
    n = u.cross(v).normalized()
    return n if n.x > 0 or n.dot(Vector((0.2, math.copysign(1, t), 0))) > 0 else -n


def across(y, z):
    """The angle t at which the front passes y."""
    return math.degrees(math.asin(max(-1.0, min(1.0, math.copysign(abs(y / half_width(z)) ** (1 / FULL), y)))))


def on_nose(k, lk, t0, t1, z0, z1, nu, nv, out=0.0, edge=None):
    def height(v):
        if z0 < SHOULDER:
            return z0 + (z1 - z0) * v
        a, b = (math.asin((z - SHOULDER) / (TOP - SHOULDER)) for z in (z0, z1))      # evenly round the shoulder
        return SHOULDER + (TOP - SHOULDER) * math.sin(a + (b - a) * v)
    k.sheet(lk, lambda u, v: nose_point(t0 + (t1 - t0) * u, height(v), out), nu, nv, lambda u, v: nose_normal(t0 + (t1 - t0) * u, height(v)), edge or 14, size=(250 * abs(t1 - t0) / 90, z1 - z0))


def decal_on_nose(k, cell, y0, y1, z0, z1, n, out, light, rough):
    u0, v0, u1, v1 = k.uv_of(cell)
    for i in range(n):
        q, m, uv = [], [], []
        for a, b in ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1)):
            y, z = y0 + (y1 - y0) * a / n, z0 + (z1 - z0) * b
            t = across(y, z)
            q.append(nose_point(t, z, out))
            m.append(nose_normal(t, z))
            uv.append((u0 + (u1 - u0) * a / n, v0 + (v1 - v0) * b))
        k.face("El_Print", q, m, uv, [(FAR,) * 4] * 4, (rough, light), (1, 1, 1))


def split(outline, step=32.0):
    """More corners along a loop, so that light can fall on it."""
    out = []
    for (x0, z0), (x1, z1) in zip(outline, outline[1:] + outline[:1]):
        n = max(1, round(math.hypot(x1 - x0, z1 - z0) / step))
        out += [(x0 + (x1 - x0) * i / n, z0 + (z1 - z0) * i / n) for i in range(n)]
    return out


def sides(k, nose):
    doors, windows, (x0, x1) = layout(nose)
    stops = [x0] + [d + e for d in doors for e in (-DOOR, DOOR)] + [x1]
    spans = list(zip(stops[::2], stops[1::2]))
    for s in (1, -1):
        out, side = Y * s, lambda d: (lambda u, z: (u, s * d, z))
        # Sill, rolled under; what the street throws up stays on it
        k.sheet(STEEL_LOW, lambda u, v: (x0 + (x1 - x0) * u, s * half_width(44 + 18 * v), 44 + 18 * v), 14, 3, lambda u, v: (0, s, -0.9 * (1 - v)), 3, size=(x1 - x0, 24))
        k.sheet(STEEL_LOW, lambda u, v: (x0 + (x1 - x0) * u, s * 145, 62 + (LEDGE - 62) * v), 14, 1, out, 5, size=(x1 - x0, 10))
        k.sheet(BAND, lambda u, v: (x0 + (x1 - x0) * u, s * 145, DOOR_HIGH + (SHOULDER - DOOR_HIGH) * v), 14, 1, out, 14, size=(x1 - x0, 8))
        for a, b in spans:
            n = max(1, round((b - a) / 70))
            first = len(k.faces)
            k.sheet(STEEL_SIDE, lambda u, v: (a + (b - a) * u, s * 145, LEDGE + (BAND_LOW - LEDGE) * v), n, 2, out, lambda u, v: 1.5 + 14 * v, size=(b - a, BAND_LOW - LEDGE))
            k.even.update({i: 0.96 for i in range(first, len(k.faces))})
            for z in (84, 96, 108):                        # beads pressed into the steel
                k.box(STEEL_SIDE, ((a + b) / 2, s * 145, z), (b - a - 8, 2.2, 3.4), 1.0, skip="-x+x", cell=200)
            m = max(1, round((b - a) / 125))               # the skin is welded from sheets
            for i in range(1, m):
                k.box(SEAM, (a + (b - a) * i / m, s * 144.4, (LEDGE + BAND_LOW) / 2), (0.7, 1.5, BAND_LOW - LEDGE), 0, skip="-z+z", cell=250)
            k.box(INOX, ((a + b) / 2, s * 145.2, BAND_LOW), (b - a, 1.6, 1.4), 0, skip="-x+x", cell=250)
            holes = {(c, w): [(c + p[0], (WIN_LOW + WIN_HIGH) / 2 + p[1]) for p in rounded_rect(w, WIN_HIGH - WIN_LOW, 10, 7)] for c, w in windows if a < c < b}
            k.skin(BAND, [(a, BAND_LOW), (b, BAND_LOW), (b, DOOR_HIGH), (a, DOOR_HIGH)], list(holes.values()), side(145), out)
            for h in holes.values():
                k.rim(RUBBER, h, side(145), 9, out)
                c = sum(p[0] for p in h) / len(h)
                ring = [(c + (p[0] - c) * 1.035, 218 + (p[1] - 218) * 1.05) for p in h]
                k.skin(RUBBER, ring, [h], side(145.5), out)
            with k.cabin():
                lining(k, a, min(b, 404) if nose else b, holes, s, len(spans) > 2 and abs(a + b) < 700)
        for d in doors:
            for x, z, w, h in ((d, 282.5, 2 * DOOR, 5), (d, LEDGE + 1.5, 2 * DOOR, 4), (d, 178, 5, 206), (d - DOOR + 1, 178, 5, 206), (d + DOOR - 1, 178, 5, 206)):      # seals: nothing shines through the gaps
                k.box(RUBBER, (x, s * 138.6, z), (w, 3.4, h), 0, cell=250)
            k.rim(INOX, [(d - DOOR, LEDGE), (d + DOOR, LEDGE), (d + DOOR, DOOR_HIGH), (d - DOOR, DOOR_HIGH)], side(145), 5, out)
            for e in (1, -1):
                w = DOOR - 1.6
                a, b = sorted((d + e * 0.9, d + e * w))
                m = (a + b) / 2
                hole = [(m + p[0], 217 + p[1]) for p in rounded_rect(42, 96, 8, 6)]
                k.skin(MARINE, [(a, LEDGE + 1.4), (b, LEDGE + 1.4), (b, DOOR_HIGH - 1), (a, DOOR_HIGH - 1)], [hole], side(141.4), out)
                k.rim(RUBBER, hole, side(141.4), 5, out)
                ring = [(m + (p[0] - m) * 1.10, 217 + (p[1] - 217) * 1.045) for p in hole]
                k.skin(RUBBER, ring, [hole], side(141.8), out)
                with k.cabin():
                    k.skin(look(PLASTIC, (0.50, 0.51, 0.50), 0.45, 0), split([(a, FLOOR), (b, FLOOR), (b, 300), (a, 300)]), [hole], side(136), -out)
                for z in (128, 104):
                    k.box(MARINE, (m, s * 141.6, z), (b - a - 12, 1.8, 3), 0.7, cell=99)
            k.box(RUBBER, (d, s * 141.6, 178), (2.4, 1.6, 209), 0.3, cell=250)
            k.box(INOX_DK, (d, s * 144.2, LEDGE - 2), (2 * DOOR + 4, 4, 4.4), 0.6, cell=150)
            k.label("doors", (d - 33, s * 142.05, 158), 30, 6.6, X * -s, Z, rough=0.3)
            k.box(BAND, (d, s * 145.4, 289), (30, 1.4, 5), 0.4)
            k.label("white", (d, s * 146.25, 289), 9, 2.6, X * -s, Z, light=-1.6, rough=0.3, tint=(1.0, 0.55, 0.10))
            with k.cabin():                                # over the door the line with its stops, on the floor a yellow edge
                k.box(look(PLASTIC, (0.30, 0.31, 0.32), 0.4, 0), (d, s * 131, 288), (2 * DOOR - 6, 9, 21), 0.8, cell=45)
                k.box(look(PLASTIC, (0.70, 0.50, 0.09), 0.7, 0), (d, s * 127, FLOOR + 0.3), (2 * DOOR - 4, 12, 0.6), 0, skip="-z", cell=33)
            k.label("strip", (d, s * 126.3, 288), 104, 15, X * s, Z, light=-0.55, rough=0.4)
        # Destination over a window, the number of the car
        c = windows[1][0]
        k.box(BLACK, (c, s * 145.0, 274.6), (126, 1.6, 17), 0.4, cell=200)
        k.label("side", (c, s * 145.95, 274.6), 122, 13.7, X * -s, Z, light=-2.6, rough=0.12)
        n = windows[0][0]
        number(k, "no0" if nose else "no1", (n, s * 145.3, 274.6), 40, 12, X * -s, Z, 0.2)
        for x in (n - 60, (windows[-1][0] + 60) if not nose else 470):    # step and marker lamps low on the side
            k.lathe(INOX_DK, (x, s * 145, 66), [(3.0, 0), (3.0, 0.7), (2.2, 0.7)], 12, Y * s)
            k.label("white", (x, s * 145.5, 66), 3.6, 3.6, X * -s, Z, light=-1.0, rough=0.3, tint=(1.0, 0.45, 0.08))


WALL, DADO, CEILING, DECK_IN = (look(PLASTIC, c, r, 0) for c, r in (((0.66, 0.635, 0.585), 0.5), ((0.36, 0.385, 0.385), 0.5), ((0.72, 0.71, 0.68), 0.6), ((0.185, 0.185, 0.19), 0.75)))
TRIM = look(PLASTIC, (0.17, 0.18, 0.185), 0.45, 0)


def lining(k, a, b, holes, s, middle):
    """The inside of one stretch between two doors: dado, panels round the windows, adverts, seats, screens and straps."""
    l, m = b - a, (a + b) / 2
    n = max(2, round(l / 34))
    wall = lambda z0, z1, y=136: (lambda u, v: (a + l * u, s * y, z0 + (z1 - z0) * v))
    k.sheet(DADO, wall(FLOOR, 160), n, 3, -Y * s)
    k.sheet(WALL, wall(274, 300), n, 1, -Y * s)
    k.box(TRIM, (m, s * 135.4, 160), (l, 1.6, 2.4), 0, skip="-x+x", cell=40)
    spots = sorted(holes)
    cuts = [a] + [((c0 + w0 / 2) + (c1 - w1 / 2)) / 2 for (c0, w0), (c1, w1) in zip(spots, spots[1:])] + [b]
    first = len(k.faces)
    for (x0, x1), key in zip(zip(cuts, cuts[1:]), spots):
        k.skin(WALL, split([(x0, 160), (x1, 160), (x1, 274), (x0, 274)]), [split(holes[key], 24)], lambda u, z: (u, s * 136, z), -Y * s)
    k.ramps.append((first, len(k.faces)))
    for x in cuts[1:-1]:
        k.box(TRIM, (x, s * 135.6, 217), (0.8, 1, 114), 0, skip="-z+z", cell=40)
    k.box(TRIM, (m, s * 134.6, 283), (l - 10, 2, 28.6), 0, cell=60)
    c = max(1, int((l - 16) // 86))
    for i in range(c):
        k.label("ad%d" % ((i * 3 + int(abs(m)) + (s > 0)) % 4), (m + (i - (c - 1) / 2) * 86, s * 133.5, 283), 78, 25.6, X * s, Z, light=-0.55, rough=0.4)
    # Bucket seats on a plinth that leaves the floor free
    c = int((l - 16) // 45)
    for i in range(c):
        x = m + (i - (c - 1) / 2) * 45
        tone = look(PLASTIC, (0.66, 0.34, 0.07) if not middle and i in (0, c - 1) else (0.055, 0.215, 0.290), 0.42, 0)
        k.box(tone, (x, s * 112, FLOOR + 43), (42, 41, 5), 1.8)
        k.box(tone, (x, s * 131, FLOOR + 65), (42, 5, 42), 1.8, roll=-5 * s)
    k.box(TRIM, (m, s * 125, FLOOR + 22), (45 * c, 20, 36), 0, skip="+z", cell=45)
    for e in (-1, 1):                                      # draught screen beside the door: a steel hoop with a tinted panel
        x = m + e * (l / 2 - 5)
        k.pipe(INOX, rounded([(x, s * 92, FLOOR), (x, s * 92, 299)], 5, 3), 1.7, 6, caps=False)
        k.pipe(INOX, rounded([(x, s * 92, FLOOR + 92), (x, s * 134, FLOOR + 92)], 5, 3), 1.4, 6, caps=False)
        k.box(look(PLASTIC, (0.30, 0.37, 0.37), 0.3, 0), (x, s * 113, FLOOR + 56), (1.4, 40, 62), 0, cell=22)
    # Handrail with straps
    k.tube(INOX, (a, s * 92, 280), (b, s * 92, 280), 1.6, sides=6, caps="none", cell=45)
    for i in range(int(l // 48)):
        x = m + (i - (int(l // 48) - 1) / 2) * 48
        k.box(TRIM, (x, s * 92, 270), (2.4, 0.5, 20), 0)
        k.pipe(TRIM, [(x + 7 * dx, s * 92, 254 + 6 * dz) for dx, dz in ((0, 1), (-1, -0.7), (1, -0.7))], 1.0, 4, closed=True)


def robot(k, at, yaw, seated, accent):
    """A service robot on its way to work: shell, dark joints, a visor with one small light."""
    shell, joint = look(PLASTIC, ((0.60, 0.60, 0.58), (0.23, 0.245, 0.26), (0.46, 0.40, 0.30))[int(abs(at[0])) % 3], 0.35, 0), look(PLASTIC, (0.11, 0.115, 0.12), 0.5, 0)
    accent = look(PLASTIC, accent, 0.4, 0)
    with k.at(*at, yaw=yaw):                               # looks along +x
        hip = 53 if seated else 92
        for s in (1, -1):
            y = s * 11
            knee = (42, y * 1.15, 50) if seated else (3, y, 50)
            foot = (44, y * 1.15, 9) if seated else (-2, y, 9)
            k.pipe(joint, [(0, y, hip - 2), knee, foot], 5.0, 6)
            k.pipe(shell, [Vector((0, y, hip)).lerp(Vector(knee), t) for t in (0.15, 0.3, 0.8, 0.92)], [6.2, 8.2, 7.0, 5.6], 8)
            k.pipe(shell, [Vector(knee).lerp(Vector(foot), t) for t in (0.10, 0.25, 0.75, 0.95)], [6.0, 7.0, 6.0, 6.0], 8)
            k.box(shell, (foot[0] + 5, foot[1], 4.5), (27, 10, 9), 2.5)
            shoulder, high = Vector((-1, s * 24, hip + 49)), not seated and s > 0
            elbow, hand = (Vector((14, s * 27, hip + 62)), Vector((10, s * 24, hip + 88))) if high else (Vector((4, s * 29, hip + 23)), Vector((30, s * 13, hip + 14)) if seated else Vector((8, s * 27, hip - 4)))
            k.pipe(joint, [shoulder, elbow, hand], 3.8, 6)
            k.pipe(shell, [shoulder.lerp(elbow, t) for t in (0.05, 0.3, 0.85)], [7.0, 6.2, 4.6], 8)
            k.pipe(shell, [elbow.lerp(hand, t) for t in (0.12, 0.3, 0.85)], [4.8, 5.4, 4.8], 8)
            k.box(joint, hand, (8, 8, 9), 2)
        k.box(joint, (0, 0, hip + 8), (19, 25, 22), 5)
        k.box(shell, (0, 0, hip + 1), (22, 31, 15), 5)
        k.box(shell, (0, 0, hip + 38), (25, 40, 34), 8)
        k.box(accent, (12.4, 0, hip + 44), (1.6, 15, 9), 0.6)
        k.tube(joint, (0, 0, hip + 54), (1, 0, hip + 63), 5, sides=8)
        k.box(shell, (1, 0, hip + 74), (21, 17, 25), 6.5)
        k.box(look(PLASTIC, (0.03, 0.035, 0.04), 0.1, 0), (8.6, 0, hip + 75), (6.4, 14, 13), 2.6)
        k.lamp((11.95, 0, hip + 77.5), (6, 1.0), (0.55, 0.85, 1.0), -0.9, right=Y, up=Z)


def inside(k, x0, x1, nose):
    m, l = (x0 + x1) / 2, x1 - x0
    n = round(l / 34)
    ahead = look(PLASTIC, (0.50, 0.50, 0.48), 0.5, 0)
    with k.cabin():
        k.sheet(DECK_IN, lambda u, v: (x0 + l * u, 137 - 274 * v, FLOOR), n, 8, Z)
        for y0, y1, z0, z1 in ((137, 100, 296, 301), (100, 44, 301, 301), (44, 30, 301, 296), (30, -30, 296, 296), (-30, -44, 296, 301), (-44, -100, 301, 301), (-100, -137, 301, 296)):
            k.sheet(CEILING, lambda u, v: (x0 + l * u, y0 + (y1 - y0) * v, z0 + (z1 - z0) * v), n, max(1, round(abs(y1 - y0) / 30)), -Z)
        for i in range(int(l // 150)):                     # air grilles in the raised middle
            k.box(TRIM, (x0 + 80 + 150 * i, 0, 295.8), (70, 26, 0.8), 0, skip="+z")
        c = round(l / 116)
        for i in range(c):
            for y in (-66, 66):
                k.box(look(PLASTIC, (0.80, 0.79, 0.76), 0.5, 0), (x0 + (i + 0.5) * l / c, y, 300.4), (l / c - 8, 20, 1.4), 0, skip="+z", cell=40)
                k.tube_light((x0 + (i + 0.5) * l / c, y, 299.6), (l / c - 14, 13))
        for x in range(int(x0 + 90), int(x1 - 60), 175):
            k.pipe(INOX, [(x, 0, FLOOR + 60 * i) for i in range(4)] + [(x, 0, 296)], 1.8, 8, caps=False)
            k.lathe(INOX, (x, 0, FLOOR), [(5, 0), (5, 1), (1.8, 2)], 8)
        for x, d in ((x0, 1), (x1, -1)):                   # ends with a door in a steel frame, its window, a sign, a fire extinguisher
            cab = nose and d < 0
            k.sheet(WALL, lambda u, v: (x, -137 + 274 * u, 160 + 141 * v), 9, 4, X * d)
            k.sheet(DADO, lambda u, v: (x, -137 + 274 * u, FLOOR + (160 - FLOOR) * v), 9, 3, X * d)
            for y, z, w, h in ((-44, 178, 5, 208), (44, 178, 5, 208), (0, 280, 93, 5)):
                k.box(INOX_DK, (x + d * 2, y, z), (4, w, h), 0.6, cell=40)
            hole = [(p[0], 214 + p[1]) for p in rounded_rect(30 if cab else 46, 50 if cab else 92, 6, 3)]
            k.skin(ahead, split([(-41, FLOOR + 1), (41, FLOOR + 1), (41, 277), (-41, 277)]), [hole], lambda y, z: (x + d * 1.6, y, z), X * d)
            k.rim(TRIM, hole, lambda y, z: (x + d * 1.6, y, z), 1.2, X * d)
            k.box(look(PLASTIC, (0.045, 0.052, 0.06), 0.08, 0), (x + d * 0.6, 0, 214), (0.6, 48, 94), 0, cell=30)
            k.box(INOX, (x + d * 4, 33, FLOOR + 100), (3, 3, 24), 0.8)
            k.box(INOX_DK, (x + d * 2.4, 0, FLOOR + 14), (0.8, 76, 24), 0)
            k.box(TRIM, (x + d * 2.4, 0, 290.6), (4, 92, 12), 0.6)
            for y in (-90, 90):
                k.box(TRIM, (x + d * 0.8, y, 224), (1.6, 58, 84), 0.4, cell=45)
            k.lathe(look(PLASTIC, (0.52, 0.035, 0.03), 0.3, 0), (x + d * 9, -66, FLOOR + 18), [(0, 0), (6.4, 0.6), (7, 2), (7, 36), (4, 42), (2, 44), (2, 48), (0, 48)], 12)
            k.box(INOX_DK, (x + d * 4, -66, FLOOR + 40), (8, 17, 2), 0.3)
            k.label("map", (x + d * 1.9, 90, 224), 50, 71.4, Y * d, Z, light=-0.55, rough=0.4)
            k.label("ad%d" % (1 if d > 0 else 2), (x + d * 1.9, -90, 240), 52, 17.8, Y * d, Z, light=-0.55, rough=0.4)
            number(k, "no0" if nose else "no1", (x + d * 4.6, 0, 290.6), 30, 9, Y * d, Z, 0.3, -0.9)
        blue, amber, mint, red = (0.07, 0.24, 0.50), (0.62, 0.33, 0.06), (0.10, 0.42, 0.34), (0.50, 0.08, 0.07)
        seat = lambda x, s, tone: robot(k, (x, s * 121, FLOOR), -90 * s, True, tone)
        stand = lambda x, y, yaw, tone: robot(k, (x, y, FLOOR), yaw, False, tone)
        if nose:
            seat(-617, 1, blue), seat(-222, -1, mint), seat(-268, 1, amber), seat(161, 1, blue), seat(206, 1, red), seat(116, -1, amber), seat(296, -1, mint)
            stand(-452, 62, -80, mint), stand(-86, -58, 100, blue), stand(262, 30, 170, amber)
        else:
            seat(-573, 1, red), seat(-618, -1, mint), seat(-192, 1, blue), seat(-238, -1, amber), seat(238, 1, mint), seat(192, -1, blue), seat(573, -1, blue), seat(618, 1, amber)
            stand(-415, -60, 95, blue), stand(24, 58, -85, red), stand(96, -28, 10, mint), stand(452, 60, -100, amber)


def underneath(k, x0, x1, skirts):
    m, l = (x0 + x1) / 2, x1 - x0
    k.box(UNDER, (m, 0, 50), (l, 262, 12), 0.6, cell=110)
    for c in skirts:
        w = 372.0
        for s in (1, -1):
            k.box(UNDER, (c, s * 88, 26), (w, 40, 40), 3.0, cell=95)
            k.box(CAST, (c, s * 88, -1), (w - 12, 44, 15), 1.6, cell=95)
            for i in range(12):                            # coils behind their covers
                k.box(look(PAINT, (0.20, 0.205, 0.21), 0.5, 0.5), (c - w / 2 + 31 * (i + 0.5), s * 109.4, 5), (23, 3, 12), 0.7)
                k.box(look(PLASTIC, (0.28, 0.16, 0.09), 0.55, 0.2), (c - w / 2 + 31 * (i + 0.5), s * 88, -8.4), (22, 38, 1), 0)
            for i in range(5):
                k.box(UNDER, (c - 150 + 75 * i, s * 108.4, 32), (54, 2, 22), 0.6)
                for e in (-22, 22):
                    k.bolt(ZINC_DK, (c - 150 + 75 * i + e, s * 109.4, 38), Y * s, 1.2, 0.9, False)
            for e in (-1, 1):                              # links up to the body
                k.tube(INOX_DK, (c + e * 120, s * 76, 30), (c + e * 150, s * 60, 47), 3.4, sides=8)
                k.pipe(RUBBER, [(c + e * 186, s * 92, 22), (c + e * 204, s * 94, 10), (c + e * 216, s * 92, 26), (c + e * 218, s * 90, 44)], 1.6, 6)
        k.box(UNDER, (c, 0, 34), (150, 104, 20), 1.6, cell=95)
    for x in [(a + b) / 2 for a, b in zip(skirts, skirts[1:])]:
        k.box(look(PAINT, (0.24, 0.25, 0.25), 0.5, 0.5), (x, 0, 28), (110, 112, 34), 2.0, cell=80)
        for i in range(8):
            k.box(UNDER, (x - 42 + 12 * i, 56.8, 28), (6, 1.4, 24), 0.2)
            k.box(UNDER, (x - 42 + 12 * i, -56.8, 28), (6, 1.4, 24), 0.2)


def over(k, x0, x1, units):
    """Roof: rolled shoulders, corrugated crown, cooling units, conduits."""
    for s in (1, -1):
        turn = lambda v: (96 + 49 * math.cos(math.pi / 2 * v), SHOULDER + (TOP - SHOULDER) * math.sin(math.pi / 2 * v))
        k.sheet(ROOF, lambda u, v: (x0 + (x1 - x0) * u, s * turn(v)[0], turn(v)[1]), 14, 8, lambda u, v: (0, s * math.cos(math.pi / 2 * v), 0.9 * math.sin(math.pi / 2 * v) + 0.02), 10, size=(x1 - x0, 80))
        k.box(INOX_DK, ((x0 + x1) / 2, s * 144.6, 293.4), (x1 - x0, 3.4, 3), 0.8, skip="-x+x", cell=200)     # rain strip
    k.sheet(ROOF, lambda u, v: (x0 + (x1 - x0) * u, -96 + 192 * v, TOP + 4 * (1 - (2 * v - 1) ** 2)), 14, 6, lambda u, v: (0, (2 * v - 1) * 0.08, 1), 10, size=(x1 - x0, 192))
    for y in range(-84, 85, 14):
        k.box(ROOF, ((x0 + x1) / 2, y, TOP + 4.4 - 4 * (y / 96) ** 2), (x1 - x0 - 24, 3.4, 1.8), 0.5, skip="-z", cell=240)
    for x in units:
        k.box(look(PAINT, (0.52, 0.535, 0.53), 0.5, 0.45), (x, 0, 361), (250, 142, 21), 3.0, cell=70)
        for e in (-68, 68):
            k.lathe(UNDER, (x + e, 0, 371.4), [(47, 0), (48, 1.4), (44, 1.4), (43, 0.2), (0, 0.2)], 28)
            for r in (12, 22, 32, 41):
                k.lathe(ZINC_DK, (x + e, 0, 372.2), [(r, 0), (r + 0.9, 0), (r + 0.9, 0.6), (r, 0.6)], 24)
            for a in range(0, 180, 45):
                k.box(ZINC_DK, (x + e, 0, 372.6), (88, 1.4, 0.6), 0, yaw=a)
        for s in (1, -1):
            for i in range(14):
                k.box(UNDER, (x - 108 + 16.6 * i, s * 71.4, 361), (11, 1.2, 13), 0.3)
        k.box(UNDER, (x - 152, 30, 354), (44, 34, 10), 1.6)
    k.pipe(SOFT, [(x0 + 14, 62, TOP + 5), (x1 - 40, 62, TOP + 5)], 2.6, 8)
    k.pipe(SOFT, [(x0 + 14, 69, TOP + 4), (x1 - 40, 69, TOP + 4)], 1.8, 6)
    x = (units[0] + units[-1]) / 2 if len(units) > 1 else x1 - 90
    k.lathe(look(PLASTIC, (0.75, 0.76, 0.75), 0.4, 0.1), (x, -40, TOP + 3), [(9, 0), (9, 3), (6, 9), (0, 11)], 16)
    k.box(look(PLASTIC, (0.75, 0.76, 0.75), 0.4, 0.1), (x + 34, -40, TOP + 7), (26, 7, 9), 2.4)


def end_wall(k, x, d, bellows):
    """Flat end of a car. bellows: the folds reach over to the next car."""
    ring = [(half_width(z), z) for z in (44, 53, 62, 170, 292)] + [(96 + 49 * math.cos(math.pi / 2 * v / 6), SHOULDER + (TOP - SHOULDER) * math.sin(math.pi / 2 * v / 6)) for v in range(1, 7)] + [(0, 350)]
    loop = [(y, z) for y, z in ring] + [(-y, z) for y, z in reversed(ring[:-1])]
    k.skin(UNDER, loop, [], lambda y, z: (x, y, z), X * d)
    for s in (1, -1):
        k.box(BLACK, (x + d * 1.2, s * 118, 200), (3, 6, 230), 0.6, cell=250)
    if bellows:
        k.box(DARK, (x + d * 17, 0, 190), (34, 116, 214), 0, skip="", cell=300)
        for i in range(5):
            path = [(x + d * (4 + 7.2 * i), a, 190 + b) for a, b in rounded_rect(140, 236, 22, 4)]
            k.pipe(look(PLASTIC, (0.075, 0.075, 0.078), 0.75, 0.3), path, 4.4, 6, closed=True)
        k.tube(INOX_DK, (x, 0, 58), (x + d * 36, 0, 58), 6, sides=12)
        k.lathe(CAST, (x + d * 12, 0, 58), [(9, 0), (10, 1), (10, 11), (9, 12)], 12, X * d)
        for s in (1, -1):
            k.pipe(RUBBER, [(x, s * 40, 66), (x + d * 9, s * 41, 50), (x + d * 18, s * 41, 45), (x + d * 27, s * 41, 50), (x + d * 36, s * 40, 66)], 2.0, 6)


def front(k):
    """Driverless nose: painted chin, black mask with the windscreen, destination and lamps set into it."""
    tz = [(44, 62, UNDER, 2), (62, 100, MARINE, 3), (100, BAND_LOW, MARINE, 4)]
    for z0, z1, lk, n in tz:
        on_nose(k, lk, -90, 90, z0, z1, 40, n)
    w0, w1, tw = 176.0, 306.0, 47.0
    for t0, t1, n in ((-90, -tw, 10), (tw, 90, 10)):
        on_nose(k, BAND, t0, t1, BAND_LOW, SHOULDER, n, 6)
    on_nose(k, BAND, -tw, tw, BAND_LOW, w0, 22, 1)
    on_nose(k, SCREEN, -tw, tw, w0, SHOULDER, 22, 7)
    on_nose(k, SCREEN, -tw, tw, SHOULDER, w1, 22, 2)
    for t0, t1, n in ((-90, -tw, 10), (tw, 90, 10)):
        on_nose(k, BAND, t0, t1, SHOULDER, w1, n, 2)
    on_nose(k, BAND, -90, 90, w1, 331, 42, 4)
    on_nose(k, ROOF, -90, 90, 331, TOP, 42, 3)
    k.sheet(ROOF, lambda u, v: (CAB + (profile(TOP) - CAB) * (0.01 + 0.99 * v) * max(0.0, math.cos(math.radians(180 * u - 90))) ** FULL, 96 * (0.01 + 0.99 * v) * math.copysign(abs(math.sin(math.radians(180 * u - 90))) ** FULL, u - 0.5), TOP + 4 * (1 - v * v)),
            30, 4, lambda u, v: (0.1 * v, 0, 1), 12, size=(200, 100))
    # Seams and gaskets
    ring = [(half_width(z), z) for z in (50, 62, 170, 292)] + [(96 + 49 * math.cos(math.pi / 2 * v / 8), SHOULDER + (TOP - SHOULDER) * math.sin(math.pi / 2 * v / 8)) for v in range(1, 9)] + [(48, TOP + 3)]
    k.flange(BAND, [(CAB, y, z) for y, z in ring] + [(CAB, 0, 350)] + [(CAB, -y, z) for y, z in reversed(ring)], X, 5, 1.6)
    loop = [nose_point(-tw + 2 * tw * i / 16, w0, 0.3) for i in range(17)] + [nose_point(tw, w0 + (w1 - w0) * i / 8, 0.3) for i in range(1, 9)] + \
           [nose_point(tw - 2 * tw * i / 16, w1, 0.3) for i in range(1, 17)] + [nose_point(-tw, w1 - (w1 - w0) * i / 8, 0.3) for i in range(1, 8)]
    k.pipe(RUBBER, loop, 0.9, 5, closed=True)
    k.pipe(RUBBER, [nose_point(-90 + 180 * i / 40, BAND_LOW, 0.0) for i in range(41)], 0.7, 5)
    k.pipe(INOX, [nose_point(-89 + 178 * i / 40, BAND_LOW - 6, 0.2) for i in range(41)], 1.0, 6)
    for z in (76, 83):                                    # rubbing strips
        k.pipe(RUBBER, [nose_point(-62 + 124 * i / 28, z, 0.6) for i in range(29)], 1.8, 6)
    decal_on_nose(k, "front", -52, 52, 311, 327, 12, 0.35, -3.2, 0.10)
    y, z, w, h = -15, 164.8, 30 / 206, 9 / 62               # the number, its last two figures from the strips
    decal_on_nose(k, "no0", y, -y, z, z + 9, 4, 0.3, 0, 0.3)
    for name, (px, py) in ATLAS["figures"]["no0"].items():
        _, _, dw, dh = ATLAS["cells"][name]
        decal_on_nose(k, name, y + px * w, y + (px + dw) * w, z + 9 - (py + dh) * h, z + 9 - py * h, 1, 0.42, 0, 0.3)
    for s in (1, -1):
        # Lamp cluster: a black dish with two projectors, a running light above, a red marker outside
        t0, t1 = across(s * 66, 138), across(s * 121, 138)
        a, b = min(t0, t1), max(t0, t1)
        on_nose(k, BAND, a, b, 121, 149, 8, 3, 0.5)
        k.pipe(INOX_DK, [nose_point(a + (b - a) * i / 8, 121, 0.7) for i in range(9)] + [nose_point(b, 135, 0.7)] + [nose_point(b - (b - a) * i / 8, 149, 0.7) for i in range(9)] + [nose_point(a, 135, 0.7)], 0.8, 5, closed=True)
        for y, r, tint, light in ((78, 7.6, (1.0, 0.95, 0.86), -15), (97, 7.6, (1.0, 0.95, 0.86), -15), (113, 4.0, (1.0, 0.06, 0.03), -1.2)):
            t = across(s * y, 134)
            c, n = nose_point(t, 134, 0.7), nose_normal(t, 134)
            k.lathe(CHROME, c, [(r + 1.2, 0), (r + 1.2, 1.2), (r, 1.2), (r - 0.8, 0.2)], 20, n)
            k.bulb(c, [(r - 0.8, 0.2), (r * 0.6, 1.0), (0, 1.5)], tint, light, 20, n)
        # Wiper, grab handle, side window of the cab
        k.pipe(SOFT, [nose_point(across(s * 12, 180), 180, 2.2), nose_point(across(s * 36, 215), 215, 2.6), nose_point(across(s * 58, 252), 252, 2.2)], 0.9, 5)
        k.lathe(SOFT, nose_point(across(s * 12, 180), 180, 0.2), [(2.6, 0), (2.6, 2), (1.6, 3), (0, 3)], 10, nose_normal(across(s * 12, 180), 180))
        k.pipe(RUBBER, [nose_point(across(s * (58 + 6 * i), 236 + 9 * i), 236 + 9 * i, 0.9) for i in range(-3, 4)], 0.7, 4)
        k.pipe(INOX, [(498, s * 145, 128), (498, s * 146.2, 130), (498, s * 146.2, 160), (498, s * 145, 162)], 0.9, 6)
    # Coupler in its pocket
    x = profile(88)
    k.box(DARK, (x - 17, 0, 90), (36, 52, 30), 1.0)
    k.box(BLACK, (x + 0.4, 0, 106.6), (3, 58, 3), 0.8)
    k.tube(INOX_DK, (x - 34, 0, 88), (x - 2, 0, 88), 7, sides=14)
    k.box(CAST, (x + 0.6, 0, 88), (8, 32, 22), 1.4)
    k.lathe(INOX, (x + 4, -6, 88), [(5.6, 0), (5.6, 1.6), (3.0, 1.6), (0, 0.4)], 14, X)
    k.lathe(INOX, (x + 4, 8, 88), [(3.4, 0), (3.0, 2.6), (0, 3.4)], 12, X)


def train(nose):
    def make(k):
        doors, windows, (x0, x1) = layout(nose)
        sides(k, nose)
        inside(k, x0 + 4, 404 if nose else x1 - 4, nose)
        underneath(k, x0, CAB + 60 if nose else x1, (-492, -92, 308) if nose else (-462, 0, 462))
        over(k, x0, x1, (-430, 40) if nose else (-360, 360))
        end_wall(k, x0, -1, nose)
        if nose:
            front(k)
            k.box(UNDER, (404 + 57, 0, 188), (110, 268, 218), 0, skip="", cell=300)     # the dark box of the cab
            k.block((-700, -145, 40), (CAB, 145, 350))
            k.block((CAB, -128, 44), (690, 128, 296))
            k.block((690, -96, 44), (752, 96, 190))
        else:
            end_wall(k, x1, 1, False)
            k.block((-700, -145, 40), (700, 145, 350))
        for c in ((-492, -92, 308) if nose else (-462, 0, 462)):
            k.block((c - 186, -110, -8), (c + 186, 110, 40))
    return make


def train_glass(nose):
    def make(k):
        doors, windows, _ = layout(nose)
        for s in (1, -1):
            for c, w in windows:
                k.pane([(c - w / 2, s * 142, WIN_LOW), (c + w / 2, s * 142, WIN_LOW), (c + w / 2, s * 142, WIN_HIGH), (c - w / 2, s * 142, WIN_HIGH)], 0.8)
            for d in doors:
                for e in (1, -1):
                    m = d + e * (0.9 + DOOR - 1.6) / 2
                    k.pane([(m - 21, s * 139, 169), (m + 21, s * 139, 169), (m + 21, s * 139, 265), (m - 21, s * 139, 265)], 0.8)
    return make
