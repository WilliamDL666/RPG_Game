"""Builds the elevated railway as static meshes into SourceArt/City/Elevated: riveted steel after the old lines over Brooklyn and Queens, a quiet magnetic train on top.

  .\\Scripts\\test\\blender.ps1 blender_build_elevated.py                    everything, with a preview of each piece
  .\\Scripts\\test\\blender.ps1 blender_build_elevated.py -- Rail Beam       only these; add fast for no pictures, night for lit lamps, cpu to render without the graphics card
  .\\Scripts\\test\\blender.ps1 blender_build_elevated.py -- scene road roof  pictures of the whole line put together from the pieces built before (see SHOTS)

Needs make_elevated_textures.py to have run. The stop and its lift are in elevated_stop.py, the train in elevated_train.py, the shapes and paints in elevated_shapes.py.
Centimetres, X along the track, Z up, running surface at z = 0. Blender's +Y becomes Unreal's -Y: the walkway is at Blender +Y, the station is built turned by 180 degrees.
Slots: St_Solid (all steel, concrete, wood), El_Print (signs, screens, lamps, the lit inside of the train), St_AdA / St_AdB (posters), St_Glass (own meshes, *_Glass).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elevated_shapes import *
from elevated_shapes import street
from elevated_stop import cabin, cabin_glass, lift, lift_door, lift_door_glass, lift_glass, station, station_glass
from elevated_train import train, train_glass


# ---------------------------------------------------------------- the track
RAIL_IRON = [look(IRON, (0.300 + d, 0.282 + d, 0.262 + d), 0.62, 0.55) for d in (0, -0.022, 0.018)]
GUIDE = look(PAINT, (0.205, 0.228, 0.222), 0.55, 0.62)
WORN = look(STEEL, (0.56, 0.555, 0.54), 0.30, 0.3)        # where the train's shoes and rollers keep the steel bright


def track_top(k, x0, x1):
    """What lies on the ties: two reaction rails of rusty iron, each with one bright band, the guide beam with the stator between its two boxes, clamps, joint plates. Nothing above z = 0,
    nothing above -12 under the magnets."""
    mid, l = (x0 + x1) / 2, x1 - x0
    parts = max(1, round(l / 500))
    length = l / parts
    clamps = round(l / 50)
    for s in (1, -1):
        for i in range(parts):
            c = x0 + length * (i + 0.5)
            k.box(RAIL_IRON[(i + (s > 0)) % 3], (c, s * 88, -13.6), (length - 1.6, 43, 1.8), 0.4, cell=125)
            k.box(GUIDE, (c, s * 37, -8.4), (length - 0.8, 29, 13.4), 0.9, skip="-x+x-z", cell=100)
        k.box(WORN, (mid, s * 90, -12.55), (l, 7, 0.5), 0, skip="-x+x-z", cell=250)
        k.box(WORN, (mid, s * 45.4, -1.2), (l, 5.5, 1.4), 0.2, skip="-x+x-z", cell=250)
        k.box(WORN, (mid, s * 52.0, -7.4), (l, 1.0, 9), 0, skip="-x+x", cell=250)
        for i in range(parts):                             # joints: a plate with four bolts across the gap, a tongue in the iron beside it
            c = x0 + length * i
            if i or s > 0:
                k.box(CAST, (c if i else x0 + 13, s * 33, -1.3), (34 if i else 26, 15, 1.0), 0.2, skip="-z")
                for a in (-11, 11):
                    k.rivet(CAST, ((c if i else x0 + 13) + a, s * 33, -0.8), Z, 2.4, 1.1)
            if i:
                k.box(CAST, (c, s * 76, -12.6), (22, 9, 0.7), 0, skip="-z")
        for i in range(clamps):                            # one clamp per tie on either edge of the iron, its bolt beside it
            c = x0 + 50 * (i + 0.5)
            for y, w in ((114.6, 8), (60.6, 9)):
                k.box(CAST, (c, s * y, -14.4), (9, w, 3.6), 0, skip="-z")
                k.rivet(ZINC_DK, (c, s * (y + (1 if y > 100 else -1)), -12.6), Z, 2.3, 0.9)
        k.box(TIMBER[1], (mid, s * 121.4, -8), (l, 7, 12), 0.8, skip="-x+x", cell=100)
    k.box(DARK, (mid, 0, -12.4), (l, 44, 3), 0, skip="-x+x-z", cell=250)
    copper = look(PLASTIC, (0.26, 0.135, 0.075), 0.6, 0.2)
    for i in range(round(l / 25)):
        x = x0 + 6.25 + 25 * i
        k.box(CAST, (x, 0, -7.6), (11, 42, 8.6), 0, skip="-z-y+y")
        k.box(copper, (x + 12.5, 0, -9.2), (9, 34, 5), 0, skip="-z-x+x-y+y")
    for x in [x0 + 262.5 + 1000 * i for i in range(int(l // 1000))]:      # inspection covers over the stator, a cable crossing
        k.box(look(PAINT, (0.36, 0.35, 0.22), 0.55, 0.7), (x, 0, -2.3), (88, 42, 1.4), 0.3, skip="-z", cell=60)
        for a in (-34, 34):
            k.box(DARK, (x + a, 0, -1.55), (3, 11, 0.1), 0, skip="-z")
            for b in (-17, 17): k.rivet(CAST, (x + a * 1.17, b, -1.6), Z, 2.0, 1.2)
        k.pipe(RUBBER, [(x + 237.5, 141 - 28 * i, -15.6 - 1.2 * (i % 2)) for i in range(3)], 1.6, 6, caps=False)


def rail(k):
    """20 m of track: ties on two plate girders, guide beam and reaction rails on top (track_top), a grated walkway with its handrail at Blender +Y."""
    half, k.period = 1000, 2000.0
    for s in (1, -1):
        y = s * 95
        # Webs: bleached and flaking outside, dark inside
        k.sheet(RUSTY, lambda u, v: (-half + 2000 * u, y + s * 0.8, -122 + 85 * v), 60, 3, Y * s, lambda u, v: rust(-half + 2000 * u, v, 3, s * 1.3))
        k.sheet(INNER, lambda u, v: (-half + 2000 * u, y - s * 0.8, -122 + 85 * v), 20, 2, -Y * s, 9)
        k.box(GREEN, (0, y, -35.5), (2000, 36, 3), 0.5, skip="-x+x", cell=200)
        k.box(INNER, (0, y, -122.4), (2000, 36, 3.2), 0.6, skip="-x+x", cell=50)
        for z, t in ((-43, GREEN_LT), (-115.6, RUSTY)):   # angles between web and flanges
            k.box(t, (0, y + s * 1.7, z), (2000, 1.8, 11.5), 0.4, skip="-x+x", cell=125)
            k.box(INNER, (0, y - s * 1.7, z), (2000, 1.8, 11.5), 0, skip="-x+x", cell=200)
            k.rivets(t, (-half, y + s * 2.6, z), (half, y + s * 2.6, z), 25, Y * s)
        for e in (1, -1):
            k.rivets(INNER, (-half, y + e * 11.5, -124), (half, y + e * 11.5, -124), 40, -Z, 2.2, 1.3)
        for i in range(20):
            x = -950 + 100 * i
            k.box(GREEN_LT, (x, y + s * 9, -79.2), (1.5, 15, 81), 0.3, cell=99)
            k.box(GREEN_LT, (x + 4.6, y + s * 2.3, -79.2), (9, 1.4, 61), 0, cell=99)
            k.rivets(GREEN_LT, (x + 5, y + s * 3, -108), (x + 5, y + s * 3, -50), 14.5, Y * s, 1.9)
            if i % 2:
                k.box(INNER, (x, y - s * 9, -79.2), (1.5, 15, 81), 0, cell=99)
        for e in (1, -1):   # splice over the joint
            k.box(GREEN_LT, (e * (half - 14), y + s * 1.9, -79.4), (28, 2.2, 58), 0.4, skip="+x" if e > 0 else "-x", cell=99)
            for c in (7, 20):
                k.rivets(GREEN_LT, (e * (half - c), y + s * 3, -106), (e * (half - c), y + s * 3, -53), 10.6, Y * s, 1.9)
    # Bracing between the girders
    for x in (-750, -250, 250, 750):
        for z in (-46, -112):
            angle(k, INNER, (x, -93, z), (x, 93, z), 9)
        for s in (1, -1):
            angle(k, INNER, (x + s * 2, -s * 90, -108), (x + s * 2, s * 90, -50), 7, 0.9)
            k.box(INNER, (x, s * 86, -103), (1.4, 15, 28), 0.2, cell=99)
            k.plate(INNER, [(-34, 0), (34, 0), (16, -s * 24), (-16, -s * 24)], 1.2, (x, s * 82, -120.4), X, Y, 0.2)    # gusset of the bracing below
            for e in (-22, -9, 9, 22):
                k.rivet(INNER, (x + e, s * 74 - s * abs(e) * 0.3, -121), -Z, 1.8, 1.1)
    for x0, x1, whole in ((-1000, -750, 0), (-750, -250, 1), (-250, 250, 1), (250, 750, 1), (750, 1000, 0)):
        for s in (1, -1):
            if whole:
                angle(k, INNER, (x0 + 14, s * 64, -117.6 + s * 0.6), (x1 - 14, -s * 64, -117.6 + s * 0.6), 8, 1.0, -Z)
            else:
                out = x0 + 1 if x0 == -1000 else x1 - 1
                near = x1 - 14 if x0 == -1000 else x0 + 14
                angle(k, INNER, (near, s * 64, -117.6), (out, 0, -117.6), 8, 1.0, -Z)
    # Ties
    for i in range(40):
        x = -975 + 50 * i
        lk = TIMBER[k.rng.randrange(3)]
        k.box(lk, (x + k.rng.uniform(-1.2, 1.2), k.rng.uniform(-4, 4), -24), (21, 246 + k.rng.uniform(-6, 6), 20), 0.8, yaw=k.rng.uniform(-0.5, 0.5), cell=125)
    track_top(k, -half, half)
    # Walkway on brackets
    for i in range(10):
        x = -900 + 200 * i
        k.beam(GREEN, (x, 78, -29.4), (x, 218, -29.4), 8, 9, 0.9, "U")
        k.beam(GREEN_LT, (x, 97, -103), (x, 203, -35), 7, 7, 0.9, "L", X)
        k.plate(GREEN_LT, [(0, 0), (22, 14), (22, 30), (0, 30)], 1.0, (x - 1.5, 97, -112), Y, Z, 0.2)
        k.rivets(GREEN_LT, (x - 2.2, 101, -104), (x - 2.2, 116, -93), 7, -X, 1.6, 1.1, True)
        k.box(ZINC, (x, 216.2, 40), (5, 5, 108), 0.4, skip="-z")
        k.box(ZINC, (x, 215.6, -20), (12, 3, 14), 0.3)
        for z in (-24, -16):
            k.rivet(ZINC_DK, (x + 3.6, 217.1, z), Y, 1.5, 1.6)
    for y in (162, 214):
        k.beam(GREEN, (-half, y, -19.4), (half, y, -19.4), 6, 11, 0.8, "U")
    for i in range(12):
        k.box(ZINC, (0, 162.6 + 4.55 * i + 0.9, -13.6), (2000, 0.7, 3.2), 0, skip="-x+x-z", cell=500)
    for i in range(160):
        k.box(ZINC, (-993.75 + 12.5 * i, 188.5, -12.6), (0.8, 50, 0.9), 0, skip="-z-y+y")
    k.tube(ZINC, (-half, 216.2, 94), (half, 216.2, 94), 2.4, sides=8, caps="none", cell=250)
    k.tube(ZINC, (-half, 216.2, 42), (half, 216.2, 42), 1.7, sides=6, caps="none", cell=250)
    k.box(ZINC, (0, 214.6, -5), (2000, 0.5, 12), 0, skip="-x+x", cell=250)
    # Cable tray with its cables, two conduits on the far girder
    for s in (1, -1):
        k.box(ZINC, (0, 143 + s * 13, -18.6), (2000, 1.0, 10), 0, skip="-x+x", cell=250)
    for i in range(40):
        k.box(ZINC, (-975 + 50 * i, 143, -22.6), (4, 25, 1.2), 0)
    for i, (r, tone) in enumerate(((2.4, RUBBER), (1.7, SOFT), (2.1, RUBBER), (1.5, look(PLASTIC, (0.50, 0.20, 0.08), 0.6, 0.1)), (1.9, RUBBER))):
        k.pipe(tone, [(-half + 200 * j, 134 + 4.6 * i + 0.9 * math.sin(math.pi * j / 2.5 + i * 1.9), -21.8 + r) for j in range(11)], r, 6, caps=False)
    for i in range(5):                                     # straps over the cables
        k.box(BLACK, (-890 + 400 * i, 143.5, -16.6), (3, 24, 0.6), 0, skip="-z")
    for z, r in ((-58, 2.8), (-66, 2.0)):
        k.tube(ZINC, (-half, -114.6, z), (half, -114.6, z), r, sides=8, caps="none", cell=250)
    for i in range(10):
        k.box(ZINC_DK, (-850 + 200 * i, -113.6, -62), (4, 7, 20), 0.2)
    # Working lamps every 10 m under the crossing of the braces
    for x in (-500, 500):
        k.box(INNER, (x, 0, -113.6), (36, 26, 1.4), 0.2)
        k.box(ZINC, (x, 0, -109.4), (24, 16, 7), 0.5)
        bulkhead(k, (x, 0, -108.6))
        k.pipe(ZINC_DK, rounded([(x + 11, 0, -108), (x + 40, 0, -106), (x + 60, 40, -100), (x + 60, 93, -96)], 12, 3), 1.0, 5)
    # A marker light for the crew on the handrail
    k.box(BLACK, (-298, 212, 58), (9, 7, 17), 0.6)
    k.box(BLACK, (-298, 212, 68), (14, 9, 1), 0.2)
    for s, tone in ((1, (1.0, 0.10, 0.05)), (-1, (0.15, 1.0, 0.55))):
        k.lathe(BLACK, (-298 + s * 4.5, 212, 60), [(3.2, 0), (3.2, 2.0), (2.8, 2.0), (2.8, 0.4)], 10, X * s)
        k.bulb((-298 + s * 4.6, 212, 60), [(2.8, 0), (2.2, 0.8), (0, 1.1)], tone, -6, 10, X * s)
    k.block((-half, -126, -125), (half, 126, -12))
    k.block((-half, -57, -12), (half, 57, -1))
    k.block((-half, 126, -26), (half, 219, -12))
    k.block((-half, 212, -12), (half, 219, 97))


# ---------------------------------------------------------------- the frame under the track
def beam(k):
    """Cross girder: a riveted plate 92 cm deep in the middle, 120 at the legs, running down into quarter-round corner brackets."""
    face, ry, rz, low = 946.0, 232.0, 196.0, -92.0      # inner face of the leg, size of the bend, underside in the middle
    bend = face - ry

    def under(y):
        """Lower edge of the plate."""
        a = abs(y)
        if a <= bend: return low
        if a >= face: return -120.0
        t = (a - bend) / ry
        return low - rz * (1 - math.sqrt(max(0.0, 1 - t * t)))
    stops = [0, 95, 200, 310, 420, 530, 640, 748, 846, 944, 1022]
    ys = sorted({s * y for y in stops for s in (1, -1)})
    for y0, y1 in zip(ys, ys[1:]):
        fine = 14 if 840 < abs(y0 + y1) / 2 < 940 else 6 if 640 < abs(y0 + y1) / 2 < 950 else 3
        for s in (1, -1):
            k.sheet(GREEN, lambda u, v: (s * 0.9, y0 + (y1 - y0) * u, under(y0 + (y1 - y0) * u) * (1 - v) - 3 * v), fine, 4, X * s,
                    lambda u, v: rust(y0 + (y1 - y0) * u, v, 4, s * 0.7, 2400), size=(abs(y1 - y0), 95))
    k.box(GREEN, (0, 0, -1.5), (46, 2044, 3), 0.5, cell=110)
    # Lower flange: straight, then round the corner and down the leg
    turn = [math.pi / 2 * i / 12 for i in range(13)]
    at = lambda s, t, d=0.0: Vector((0, s * (bend + (ry + d) * math.sin(t)), low - rz * (1 - math.cos(t)) + d * math.cos(t)))     # d above the flange
    for s in (1, -1):
        k.flange(GREEN_LT, [(0, s * y, low - 1.2) for y in (0, 180, 360, 540)] + [at(s, t, -1.2) for t in turn], X, 46, 2.6)
        for e in (1, -1):
            k.rivets(GREEN_LT, (e * 14, s * 4, low - 2.5), (e * 14, s * bend, low - 2.5), 20, -Z, 2.0, 1.2)
            for t0, t1 in zip(turn[:-2], turn[1:-1]):       # angle along the bend, with its rivets
                k.strip(GREEN_LT, at(s, t0, 6) + X * e * 2.2, at(s, t1, 6) + X * e * 2.2, 10.5, 1.4, X * e)
            for i in range(24):
                t = math.pi / 2 * (i + 0.5) / 24
                if i < 21: k.rivet(GREEN_LT, at(s, t, 6) + X * e * 2.9, X * e)
                if i % 2: k.rivet(GREEN_LT, at(s, t, -2.5) + X * e * 14, Vector((0, -s * math.sin(t), -math.cos(t))), 2.0, 1.2)
    # Angles along the straight edges
    for s in (1, -1):
        k.box(GREEN_LT, (s * 1.9, 0, -9.4), (2.0, 2036, 12), 0.4, cell=130)
        k.rivets(GREEN_LT, (s * 2.9, -1012, -9.8), (s * 2.9, 1012, -9.8), 16, X * s)
        k.box(GREEN_LT, (s * 1.9, 0, low + 6.4), (2.0, 2 * bend + 4, 12), 0.4, cell=130)
        k.rivets(GREEN_LT, (s * 2.9, -bend, low + 6), (s * 2.9, bend, low + 6), 16, X * s)
        for y in ys[1:-1]:   # stiffeners
            z0, z1 = under(y) + 13, -15.6
            pair = (-6, 6) if abs(y) in (95, 944) else (0,)
            for d in pair:
                k.box(GREEN_LT, (s * 10, y + d, (z0 + z1) / 2), (17, 1.5, z1 - z0), 0.3, cell=140)
            k.box(GREEN_LT, (s * 2.0, y + (4.6 if len(pair) == 1 else 0), (z0 + z1) / 2), (1.6, 9, z1 - z0), 0, cell=140)
            k.rivets(GREEN_LT, (s * 2.8, y + (5 if len(pair) == 1 else 0), z0 + 3), (s * 2.8, y + (5 if len(pair) == 1 else 0), z1 - 3), 14.5, X * s, 1.9, ends=True)
    # Ends over the legs
    for s in (1, -1):
        k.box(GREEN, (0, s * 1022.8, -60), (46, 1.8, 119), 0.4, cell=70)
        k.box(GREEN, (0, s * 984, -119), (50, 80, 2.4), 0.4, cell=99)
        k.box(GREEN, (0, s * 947.6, -206), (44, 1.6, 170), 0.3, cell=90)          # the bracket's foot on the leg
        for e in (1, -1):
            k.rivets(GREEN, (e * 16, s * 1023.7, -112), (e * 16, s * 1023.7, -8), 13, Y * s)
            k.rivets(GREEN, (e * 17, s * 946.8, -286), (e * 17, s * 946.8, -128), 13, -Y * s, 1.9)
            for y in (962, 1006):
                k.bolt(CAST, (e * 18, s * y, -117.8), Z, 1.8, 2.4)
    for y in (-95, 95, -236, -506):                                                 # sole plates under the girders of track and platform
        k.box(CAST, (0, y, -0.2), (44, 37, 2.2), 0.2, skip="-z", cell=99)
    k.box(ZINC_DK, (6, 250, low + 13), (8, 16, 12), 0.6)                            # junction box and conduit
    k.tube(ZINC, (6, 258, low + 13), (6, 930, low + 13), 1.3, sides=6, caps="none", cell=200)
    k.block((-23, -1023, -120), (23, 1023, 0))
    for s in (1, -1):
        k.block((-22, min(s * 850, s * 948), -230), (22, max(s * 850, s * 948), -110))


def leg(tall):
    head = 1670 if tall else 670

    def make(k):
        """Two channels tied by crossed lacing bars, closed with plates at the foot and the head. The tall one has a wider section."""
        sx, sy = (36.0, 50.0) if tall else (28.0, 38.0)
        wide, lace = sy - 8, sy - 13                          # half width of the plates between the channels, of the lacing
        k.box(CEMENT, (0, 0, 4), (126, 126, 20), 1.8, skip="-z", cell=45)     # reaches into the pavement, which is never quite level
        k.box(CEMENT, (0, 0, 17), (2 * sx + 48, 2 * sy + (24 if tall else 36), 6.5), 1.6, skip="-z", cell=60)
        k.box(CAST, (0, 0, 21.8), (2 * sx + 32, 2 * sy + 22, 3.4), 0.5, skip="-z", cell=60)
        for x in (-sx - 9, sx + 9):
            for y in (-sy - 2, 0, sy + 2):
                k.bolt(CAST, (x, y, 23.4), Z, 2.8, 4.2)
                k.tube(CAST, (x, y, 26), (x, y, 31), 1.5, sides=6)
        foot, top = 23.4, head
        def dent(y, z, side):
            """Bumpers and lorry corners."""
            g = 0.0
            for cy, cz, r, d in ((6, 62, 16, 2.6), (-15, 96, 11, 1.7), (14, 151, 13, 1.4), (-8, 40, 9, 1.8)):
                g += d * math.exp(-((y * side - cy) ** 2 + (z - cz) ** 2) / (r * r))
            return g
        for s in (1, -1):
            # Webs of the channels face +-Y
            hgt = top - foot
            k.sheet(GREEN, lambda u, v: (-sx + 2 * sx * u, s * (sy - dent(-sx + 2 * sx * u, foot + 200 * v, s)), foot + 200 * v), 7, 18, Y * s, lambda u, v: 0.9 + 9 * v + 6 * wave(u * 400 + v * 700, 2, s), size=(2 * sx, 200))
            k.sheet(GREEN, lambda u, v: (-sx + 2 * sx * u, s * sy, foot + 200 + (hgt - 200) * v), 2, 10 if tall else 4, Y * s, 12, size=(2 * sx, hgt - 200))
            k.sheet(GREEN_DK, lambda u, v: (-sx + 2 * sx * u, s * (sy - 1.4), foot + hgt * v), 1, 10 if tall else 4, -Y * s, 14, size=(2 * sx, hgt))
            for e in (1, -1):   # their flanges
                k.box(GREEN_LT, (e * sx, s * (sy - 6), (foot + top) / 2), (1.6, 13, hgt), 0.4, cell=110)
                k.box(GREEN_LT, (e * (sx - 5), s * (sy + 0.7), (foot + top) / 2), (11, 1.6, hgt), 0.4, cell=110)
                k.rivets(GREEN_LT, (e * (sx - 5), s * (sy + 1.5), foot + 4), (e * (sx - 5), s * (sy + 1.5), top - 6), 16, Y * s)
        lace0, lace1 = 262.0, top - 128.0
        for e in (1, -1):
            # Closed foot, tie plates, closed head
            k.sheet(GREEN, lambda u, v: (e * (sx + 1.5 - dent(-30 + 60 * u, foot + 226 * v, e)), wide * (2 * u - 1), foot + 226 * v), 8, 20, X * e, lambda u, v: 0.9 + 10 * v + 6 * wave(u * 300 + v * 800, 2, e + 2), size=(2 * wide, 226))
            k.box(GREEN, (e * (sx + 1.2), 0, 249), (1.8, 2 * wide, 5), 0.4)
            k.box(GREEN, (e * (sx + 1.6), 0, top - 60), (1.8, 2 * wide, 118), 0.4, cell=60)
            ties = [lace0 + (lace1 - lace0) * i / 4 for i in (1, 2, 3)] if tall else []
            for z in ties:
                k.box(GREEN, (e * (sx + 3.4), 0, z), (1.6, 2 * wide - 2, 44), 0.4)
                for y in (1 - lace, lace - 1):
                    k.rivets(GREEN, (e * (sx + 4.2), y, z - 16), (e * (sx + 4.2), y, z + 16), 11, X * e, ends=True)
            n = max(2, round((lace1 - lace0) / (1.04 * (lace * 2))))
            step = (lace1 - lace0) / n
            for i in range(n):
                z = lace0 + step * i
                k.strip(GREEN_LT, (e * (sx + 1.5), -lace, z), (e * (sx + 1.5), lace, z + step), 8 if tall else 6.4, 1.1, X * e)
                k.strip(GREEN_LT, (e * (sx + 2.7), lace, z), (e * (sx + 2.7), -lace, z + step), 8 if tall else 6.4, 1.1, X * e)
                k.rivet(GREEN_LT, (e * (sx + 3.2), 0, z + step / 2), X * e, 1.8)
            for y in (-lace, lace):
                for i in range(n + 1):
                    k.rivet(GREEN_LT, (e * (sx + 3.2), y, lace0 + step * i), X * e, 2.1, 1.7)
                k.rivets(GREEN_LT, (e * (sx + 2.3), y, foot + 5), (e * (sx + 2.3), y, 246), 16, X * e)
                k.rivets(GREEN_LT, (e * (sx + 2.5), y, top - 114), (e * (sx + 2.5), y, top - 8), 13, X * e)
            # Striped band for headlights
            k.label("chevron", (e * (sx + 2.9), 0, 176), 2 * wide + 1, 26, Y * e, Z, rough=0.30, crop=(0, 0, 0.34, 1))
        for s in (1, -1):
            k.label("chevron", (0, s * (sy + 3.1), 176), 2 * sx + 5.5, 26, -X * s, Z, rough=0.30, crop=(0.25, 0, 0.59, 1))
        k.box(GREEN, (0, 0, 176), (2 * sx + 5.4, 2 * sy + 5.8, 26.4), 0.4, cell=99)
        for a in range(4):    # gussets on the base plate
            for t in (-14, 14) if a % 2 == 0 else (-20, 20):
                with k.at(yaw=90 * a):
                    r = sx + 2.4 if a % 2 == 0 else sy + 2.4
                    k.plate(GREEN_LT, [(0, 0), (10, 0), (10, 5), (3, 27), (0, 27)], 1.4, (r - 0.5, t, 23), X, Z, 0.3)
        k.box(GREEN, (0, 0, top - 1.4), (2 * sx + 8, 2 * sy + 8, 2.8), 0.4)
        # Drain pipe and conduit down the side away from the road, a switch box, the number
        side = 1
        z1 = top - 8
        drain = look(PAINT, (0.36, 0.44, 0.41), 0.5, 0.5)
        k.tube(drain, (sx + 9, side * 30, 34), (sx + 9, side * 30, z1), 4.2, sides=10, cell=300)
        k.pipe(drain, rounded([(sx + 9, side * 30, 36), (sx + 9, side * 30, 28), (sx + 18, side * 36, 20)], 7, 4), 4.2, 10)
        k.tube(ZINC, (sx + 5, -side * 30, 150), (sx + 5, -side * 30, z1), 1.4, sides=6, cell=300)
        for z in [90 + 150 * i for i in range(int((top - 120) / 150) + 1)]:
            k.box(ZINC_DK, (sx + 9, side * 30, z), (10, 11, 3), 0.3)
            if z > 160: k.box(ZINC_DK, (sx + 4, -side * 30, z), (5, 6, 3), 0.2)
        k.box(look(PAINT, (0.42, 0.45, 0.44), 0.45, 0.4), (sx + 7, -side * 22, 134), (10, 20, 32), 0.7)
        k.label("volts", (sx + 12.1, -side * 22, 140), 13, 10, Y, Z)
        k.box(ZINC_DK, (-sx - 2.4, 0, 218), (0.8, 25, 14), 0.2)
        number(k, "tag", (-sx - 2.95, 0, 218), 23, 12.75, -Y, Z, 0.45)
        k.block((-sx - 2, -sy - 2, 0), (sx + 2, sy + 2, top))
        k.block((-60, -60, 0), (60, 60, 20))
    return make


def brace(k):
    """Stiffens a tall frame: a latticed strut from leg to leg 8 m over the road, crossed bars above it up to the corner brackets. y = +-935 are the inner faces of the legs, z = 0 their heads."""
    face, high, low = 935.0, -700.0, -812.0
    for z, d in ((high, -1), (low, 1)):                    # chords: two angles back to back
        for s in (1, -1):
            angle(k, GREEN_LT, (s * 1.2, -face, z), (s * 1.2, face, z), 12, 1.3, Z * d)
        k.box(GREEN_LT, (0, 0, z - d * 6.6), (26, 2 * face, 1.4), 0.3, cell=125)
        for y in range(-900, 901, 60):
            for s in (1, -1): k.rivet(GREEN_LT, (s * 9, y, z - d * 7.4), -Z * d, 1.9)
    n = 16
    for i in range(n):                                     # lattice between them
        y0, y1 = -face + 2 * face * i / n, -face + 2 * face * (i + 1) / n
        up = i % 2
        for s in (1, -1):
            k.strip(GREEN, (s * 2.4, y0 + 5, high - 6 if up else low + 6), (s * 2.4, y1 - 5, low + 6 if up else high - 6), 9, 1.2, X * s)
        if i == n - 1: break
        z = high - 9 if not up else low + 9
        k.plate(GREEN, [(-22, -9), (22, -9), (13, 13), (-13, 13)] if up else [(-13, -13), (13, -13), (22, 9), (-22, 9)], 1.4, (0, y1, z), Y, Z, 0.2)
        for s in (1, -1):
            for a in (-12, 0, 12): k.rivet(GREEN, (s * 3.1, y1 + a, z), X * s, 1.9)
    for s in (1, -1):
        # Crossed bars, bolted to gussets on the leg and to a plate where they meet; a curved bracket under the strut
        a, b = Vector((s * 2.2, -s * (face - 20), high + 24)), Vector((s * 2.2, s * (face - 20), -196))
        angle(k, GREEN, a, b, 11, 1.3, X)
        for e in (1, -1):
            k.box(GREEN, (0, s * (face - 0.8), (high + low) / 2), (40, 1.8, high - low + 40), 0.3, cell=70)
            k.rivets(GREEN, (e * 15, s * (face - 1.7), low - 12), (e * 15, s * (face - 1.7), high + 12), 13, -Y * s, 1.9)
            k.rivets(GREEN, (e * 9, s * (face - 1.7), -238), (e * 9, s * (face - 1.7), -166), 12, -Y * s, 1.9)
        k.box(GREEN, (0, s * (face - 0.8), -202), (26, 1.8, 84), 0.3)
        k.plate(GREEN, [(0, -34), (0, 34), (-s * 62, 12), (-s * 62, -14)], 1.4, (0, s * (face - 1), -200), Y, Z, 0.2)
        k.plate(GREEN, [(0, -2), (0, 62), (-s * 52, 36), (-s * 86, -2)], 1.4, (0, s * (face - 1), high + 4), Y, Z, 0.2)
        for t in (12, 26, 40):
            for e in (1, -1):
                k.rivet(GREEN, (e * 0.8, s * (face - t), -204 + t * 0.35), X * e, 1.9)
                k.rivet(GREEN, (e * 0.8, s * (face - t - 6), high + 14 + t * 0.35), X * e, 1.9)
        bend = [(0, s * (face - 150 * (1 - math.cos(math.pi / 2 * i / 8))), low - 150 + 150 * math.sin(math.pi / 2 * i / 8)) for i in range(9)]
        k.flange(GREEN_LT, bend, X, 22, 1.8)
        for e in (1, -1):
            k.sheet(GREEN, lambda u, v: (e * 0.7, bend[round(u * 8)][1], bend[round(u * 8)][2] + (low - bend[round(u * 8)][2]) * v), 8, 1, X * e, 6, size=(150, 60))
    k.plate(GREEN, [(-34, -15), (34, -15), (34, 15), (-34, 15)], 1.4, (0, 0, (high + 24 - 196) / 2), Y, Z, 0.2)
    for a in (-22, -8, 8, 22):
        for s in (1, -1): k.rivet(GREEN, (s * 0.8, a, (high + 24 - 196) / 2 + a * 0.28), X * s, 1.9)
    k.block((-13, -face, low - 8), (13, face, high + 8))


# ---------------------------------------------------------------- where the line ends
def end(k):
    """The last metres behind a terminal, put on at x = 0 with +x away from the line: the girders closed by a plated end frame, a buffer stop with two red lamps, a crosswalk for the crew
    with railings and a locked gate on either side. The same on both sides, so that one piece serves both ends."""
    far = 262.0
    for s in (1, -1):
        y = s * 95
        for d, lk in ((s, RUSTY), (-s, INNER)):
            k.sheet(lk, lambda u, v: (far * u, y + d * 0.8, -122 + 85 * v), 8, 3, Y * d, lambda u, v: rust(700 + far * u, v, 3, s))
            for z in (-43, -115.6):
                k.box(GREEN_LT if d == s else INNER, (far / 2, y + d * 1.7, z), (far, 1.8, 11.5), 0.3, skip="-x", cell=125)
                k.rivets(GREEN_LT, (0, y + d * 2.6, z), (far, y + d * 2.6, z), 25, Y * d)
            for x in (50, 150, 238):
                k.box(GREEN_LT if d == s else INNER, (x, y + d * 9, -79.2), (1.5, 15, 81), 0.3, cell=99)
        k.box(GREEN, (far / 2, y, -35.5), (far, 36, 3), 0.5, skip="-x", cell=200)
        k.box(INNER, (far / 2, y, -122.4), (far, 36, 3.2), 0.6, skip="-x", cell=50)
        k.box(GREEN_LT, (14, y + s * 1.9, -79.4), (28, 2.2, 58), 0.4, skip="-x", cell=99)       # the other half of the splice
        k.rivets(GREEN_LT, (7, y + s * 3, -106), (7, y + s * 3, -53), 10.6, Y * s, 1.9)
        k.rivets(GREEN_LT, (20, y + s * 3, -106), (20, y + s * 3, -53), 10.6, Y * s, 1.9)
        for e in (1, -1): k.rivets(INNER, (0, y + e * 11.5, -124), (far, y + e * 11.5, -124), 31, -Z, 2.0, 1.3)
    # End frame: one plate over both girders, angles round it, stiffeners, a hand hole
    k.box(GREEN, (far + 1, 0, -74), (2, 232, 100), 0.5, cell=60)
    for z in (-118.5, -29.5):
        k.box(GREEN_LT, (far + 2.6, 0, z), (1.6, 232, 11), 0.3, cell=99)
        k.rivets(GREEN_LT, (far + 3.4, -114, z), (far + 3.4, 114, z), 14, X, 2.0)
    for y in (-110, -72, -24, 24, 72, 110):
        k.box(GREEN_LT, (far + 2.6, y, -74), (1.6, 11 if abs(y) == 110 else 9, 78), 0.3, cell=99)
        k.box(GREEN_LT, (far + 7, y + (4 if y > 0 else -4), -74), (8, 1.4, 78), 0.3, cell=99)
        k.rivets(GREEN_LT, (far + 3.4, y - (1.4 if y > 0 else -1.4), -106), (far + 3.4, y - (1.4 if y > 0 else -1.4), -42), 13, X, 1.9)
    k.box(GREEN_LT, (far + 5, 0, -126), (16, 232, 2), 0.3, cell=99)
    k.box(ZINC_DK, (far + 2.4, 0, -74), (1.2, 26, 30), 0.3)
    for a in (-10, 10):
        for b in (-12, 12): k.bolt(ZINC_DK, (far + 3, a, -74 + b), X, 1.2, 0.8, False)
    for z in (-46, -112): angle(k, INNER, (150, -93, z), (150, 93, z), 9)
    for s in (1, -1): angle(k, INNER, (10, s * 64, -117.6 + s * 0.5), (238, -s * 64, -117.6 + s * 0.5), 8, 1.0, -Z)
    # Ties, the last of the track
    for i in range(5):
        k.box(TIMBER[i % 3], (25 + 50 * i, k.rng.uniform(-3, 3), -24), (21, 246, 20), 0.8, yaw=k.rng.uniform(-0.6, 0.6), cell=125)
    track_top(k, 0, 100)
    for s in (1, -1):
        k.box(CAST, (101, s * 88, -13), (2.4, 46, 3.6), 0.3)
        k.box(CAST, (101, s * 37, -8), (2.4, 31, 14.6), 0.3)
    # Buffer stop: two raked trestles of rolled steel, a cross beam with buffers and the striped board
    red, white = look(PAINT, (0.60, 0.055, 0.045), 0.42, 0.55), look(PAINT, (0.80, 0.79, 0.75), 0.45, 0.45)
    for s in (1, -1):
        k.box(CAST, (166, s * 62, -12), (128, 26, 3), 0.4, cell=80)
        k.beam(RUSTY, (122, s * 62, -11), (122, s * 62, 98), 16, 18, 1.6, "I", X)
        k.beam(RUSTY, (222, s * 62, -11), (128, s * 62, 88), 14, 16, 1.5, "I", X)
        k.plate(GREEN_LT, [(-16, 0), (30, 0), (30, 8), (6, 34), (-16, 34)], 1.6, (122, s * 62, -10.4), X, Z, 0.3)
        for a in (112, 134, 204, 224):
            for b in (-8, 8): k.bolt(CAST, (a, s * 62 + b, -10.4), Z, 1.9, 2.4)
        k.tube(CAST, (100, s * 56, 82), (112, s * 56, 82), 8.5, sides=16)                       # buffer: housing, ram, plate
        k.tube(CHROME, (78, s * 56, 82), (101, s * 56, 82), 4.6, sides=14)
        k.lathe(CAST, (78, s * 56, 82), [(0, 0), (12, 0.6), (15, 2), (15, 4.6), (5, 6.5)][::-1], 20, -X)
        k.lathe(RUBBER, (74.6, s * 56, 82), [(13.5, 0), (12.5, 1.6), (0, 2.6)], 20, -X)
        # Lamp on a post at the end of the board: black box with a hood, one red lens, burning day and night
        k.tube(ZINC_DK, (118, s * 104, 104), (118, s * 104, 146), 2.0, sides=8)
        k.box(BLACK, (117, s * 104, 156), (16, 22, 24), 1.4)
        k.lathe(BLACK, (109, s * 104, 156), [(9.6, 0), (9.6, 7), (8.6, 7), (8.6, 0)], 18, -X, arc=(0, 360))
        k.bulb((109.2, s * 104, 156), [(8.4, 0), (6.5, 1.6), (0, 2.6)], (1.0, 0.045, 0.025), -7, 18, -X)
        k.pipe(RUBBER, rounded([(122, s * 104, 146), (124, s * 100, 120), (124, s * 72, 104), (126, s * 62, 60)], 10, 3), 0.9, 6)
    k.beam(GREEN_LT, (114, -104, 82), (114, 104, 82), 26, 16, 1.8, "I", Z)
    k.box(white, (103, 0, 118), (3, 222, 34), 0.5, cell=60)
    for i in range(5):
        y = -88 + 44 * i
        k.plate(red, [(-20, -17), (2, -17), (20, 17), (-2, 17)], 0.8, (101.2, y, 118), -Y, Z, 0)
    for y in (-80, 80): k.box(GREEN_LT, (108, y, 104), (8, 9, 52), 0.5)
    # Crosswalk on brackets, grating all round the stop
    for x in (60, 200):
        for s in (1, -1):
            k.beam(GREEN, (x, s * 78, -29.4), (x, s * 222, -29.4), 8, 9, 0.9, "U")
            k.beam(GREEN_LT, (x, s * 97, -103), (x, s * 206, -35), 7, 7, 0.9, "L", X)
            k.plate(GREEN_LT, [(0, 0), (s * 22, 14), (s * 22, 30), (0, 30)], 1.0, (x - 1.5, s * 97, -112), Y, Z, 0.2)
    for s in (1, -1):
        for y in (130, 162, 214): k.beam(GREEN, (0, s * y, -19.4), (far, s * y, -19.4), 6, 11, 0.8, "U")
        for i in range(12): k.box(ZINC, (far / 2, s * (163.5 + 4.55 * i), -13.6), (far, 0.7, 3.2), 0, skip="-x-z", cell=500)
        for i in range(7): k.box(ZINC, ((184 + far) / 2, s * (134.5 + 4.55 * i), -13.6), (far - 184, 0.7, 3.2), 0, skip="-z", cell=500)
        for i in range(21): k.box(ZINC, (6.25 + 12.5 * i, s * 188.5, -12.6), (0.8, 50, 0.9), 0, skip="-z-y+y")
        k.box(ZINC, (far / 2, s * 216, -5), (far, 0.5, 12), 0, cell=250)
    for i in range(18): k.box(ZINC, (187 + 4.3 * i, 0, -10.6), (0.7, 262, 3.2), 0, skip="-z", cell=500)
    for y in range(-125, 126, 25): k.box(ZINC, (224, y, -9.6), (76, 0.8, 0.9), 0, skip="-z-x+x")
    for x in (186, far - 2): k.beam(GREEN, (x, -219, -18), (x, 219, -18), 6, 11, 0.8, "U")
    # Railing: posts, three tubes, a kick plate; the gates with mesh, padlock and warning
    top = 98
    loop = [(8, -216, 0), (far - 2, -216, 0), (far - 2, 216, 0), (8, 216, 0)]
    for z, r in ((top, 2.4), (top - 34, 1.7), (top - 66, 1.7)):
        k.pipe(ZINC, rounded([(x, y, z) for x, y, _ in loop], 14 if z == top else 2, 4), r, 8)
    for x, y in [(8, s * 216) for s in (1, -1)] + [(135, s * 216) for s in (1, -1)] + [(far - 2, y) for y in (-216, -72, 72, 216)]:
        k.box(ZINC, (x, y, top / 2 - 8), (5, 5, top + 14), 0.4, skip="-z")
    k.box(ZINC, (far - 2, 0, -5), (0.5, 430, 12), 0, cell=250)
    for s in (1, -1):
        x = 10
        for y in (164, 211): k.box(GREEN, (x, s * y, 45), (4, 4, 114), 0.4)
        for z in (-6, 46, 101): k.box(GREEN, (x, s * 187.5, z), (3.4, 45, 4), 0.4)
        for i in range(8): k.box(GREEN, (x, s * (169 + 5.3 * i), 47), (1.2, 1.2, 106), 0, skip="-z+z", cell=99)
        k.box(BLACK, (x - 1, s * 160, 48), (6, 8, 14), 0.8)
        k.box(look(PAINT, (0.62, 0.50, 0.16), 0.35, 0.3), (x - 3, s * 158, 38), (3, 6, 7), 1.0)
        k.pipe(CHROME, [(x - 3, s * 156, 41), (x - 3, s * 156, 47), (x - 3, s * 160, 47), (x - 3, s * 160, 41)], 0.6, 6)
        k.plate(ZINC, rounded_rect(36, 36, 2), 0.5, (x - 2.2, s * 187.5, 74), Y, Z, 0.1)
        k.label("no_track", (x - 2.6, s * 187.5, 74), 34, 34, -Y, Z, rough=0.35)
    # Relay cabinet beside the stop, its cable
    grey = look(PAINT, (0.50, 0.53, 0.52), 0.45, 0.45)
    k.box(grey, (226, 150, 38), (52, 74, 96), 1.4, cell=70)
    k.box(look(PAINT, (0.44, 0.47, 0.46), 0.45, 0.45), (226, 150, 87), (58, 80, 4), 1.0)
    k.box(DARK, (199.6, 150, 38), (0.6, 0.8, 88), 0)
    for z in (62, 68, 74): k.box(ZINC_DK, (199.2, 168, z), (1, 26, 2), 0, pitch=20)
    k.box(BLACK, (199, 156, 40), (2.4, 3, 12), 0.5)
    k.label("volts", (199.3, 131, 62), 17, 13, -Y, Z)
    k.pipe(RUBBER, rounded([(210, 113, 2), (190, 113, -7), (150, 106, -8), (124, 104, 20), (120, 104, 104)], 14, 3), 1.6, 6)
    k.block((0, -219, -125), (far + 11, 219, -12))
    k.block((78, -112, -12), (132, 112, 136))
    k.block((132, -74, -12), (228, 74, 60))
    k.block((far - 5, -219, -12), (far + 1, 219, top))
    k.block((200, 112, -12), (253, 188, 88))
    for s in (1, -1):
        k.block((0, s * 213, -12), (far, s * 219, top))
        k.block((7, s * 160, -12), (13, s * 216, top))


BUILD = {"Rail": rail, "End": end, "Beam": beam, "Leg": leg(False), "LegTall": leg(True), "Brace": brace, "Station": station, "Station_Glass": station_glass, "Lift": lift(1000), "Lift_Glass": lift_glass(1000),
         "LiftTall": lift(2000), "LiftTall_Glass": lift_glass(2000), "Cabin": cabin, "Cabin_Glass": cabin_glass, "LiftDoor": lift_door, "LiftDoor_Glass": lift_door_glass, "TrainNose": train(True), "TrainNose_Glass": train_glass(True), "TrainCar": train(False), "TrainCar_Glass": train_glass(False)}


# ---------------------------------------------------------------- pictures
def paint(mesh, slots, night):
    """The street kit's preview materials, and one for El_Print which works like M_El_Print."""
    street.preview_materials(mesh, slots, night)
    if "St_Solid" in slots:                     # the train's steel and enamel, which the kit does not know
        m = mesh.materials[slots.index("St_Solid")]
        N, tree = street.N, m.node_tree
        N.tree = tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        u = tree.nodes.new("ShaderNodeUVMap")
        u.uv_map = "UV3"
        x = tree.nodes.new("ShaderNodeSeparateXYZ")
        tree.links.new(u.outputs[0], x.inputs[0])
        brushed = N.math("COMPARE", N.math("FLOOR", N(x.outputs[0]) + 0.01), 7.0)
        old = N(shader.inputs["Metallic"].links[0].from_socket)
        tree.links.new(N.math("MAXIMUM", old, brushed).s, shader.inputs["Metallic"])
    if "El_Print" not in slots:
        return
    m = mesh.materials[slots.index("El_Print")]
    N, tree = street.N, m.node_tree
    N.tree = tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")

    def uv(name):
        u = tree.nodes.new("ShaderNodeUVMap")
        u.uv_map = name
        return u.outputs[0]
    art = tree.nodes.new("ShaderNodeTexImage")
    art.image = bpy.data.images.load(os.path.join(OUT, "Textures", "T_El_Print.png"), check_existing=True)
    tree.links.new(uv("UV0"), art.inputs[0])
    att = tree.nodes.new("ShaderNodeVertexColor")
    att.layer_name = "Paint"
    gam = tree.nodes.new("ShaderNodeGamma")
    gam.inputs[1].default_value = 2.2
    tree.links.new(att.outputs[0], gam.inputs[0])
    mul = tree.nodes.new("ShaderNodeMix")
    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
    next(s for s in mul.inputs if s.identifier == "Factor_Float").default_value = 1
    a, b = [s for s in mul.inputs if s.type == "RGBA"]
    tree.links.new(art.outputs[0], a)
    tree.links.new(gam.outputs[0], b)
    c = next(o for o in mul.outputs if o.type == "RGBA")
    sep = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(uv("UV3"), sep.inputs[0])
    light, ao = N(sep.outputs[1]), N(att.outputs[1])
    dark = tree.nodes.new("ShaderNodeValue")
    dark.name = "Night"
    dark.outputs[0].default_value = night
    lining = N.math("LESS_THAN", light, 0.0) * N.math("GREATER_THAN", light, -0.99)
    glow = (N.math("MAXIMUM", light, 0.0) * N(dark.outputs[0]) * 0.55 + N.math("MAXIMUM", light * -1, 0.0) * 0.55) * (0.35 + 0.65 * ao) * (1 - lining) + lining * ao * 0.5
    tree.links.new(c, shader.inputs["Base Color"])
    tree.links.new(c, shader.inputs["Emission Color"])
    tree.links.new(glow.s, shader.inputs["Emission Strength"])
    tree.links.new(sep.outputs[0], shader.inputs["Roughness"])


VIEWS = {   # direction (0 = from +X, 90 = from Blender +Y), elevation, distance as a share of the size, point looked at as shares of the box
    "Rail": [(68, -28, 0.42, (0.5, 0.5, 0.5)), (75, 24, 0.36, (0.5, 0.6, 0.6)), (40, -40, 0.18, (0.6, 0.4, 0.3))], "Beam": [(-22, -18, 0.85, (0.5, 0.5, 0.5)), (-30, -14, 0.32, (0.5, 0.88, 0.45))],
    "Leg": [(-35, 2, 1.25, (0.5, 0.5, 0.5)), (-35, 8, 0.45, (0.5, 0.5, 0.2))], "LegTall": [(-35, 2, 1.15, (0.5, 0.5, 0.5))],
    "Station": [(112, 14, 0.42, (0.5, 0.75, 0.6)), (-70, -14, 0.5, (0.5, 0.4, 0.5)), (172, 2, 0.30, (0.42, 0.75, 0.55)), (100, 6, 0.17, (0.40, 0.7, 0.52)), (24, -14, 0.24, (0.99, 0.62, 0.22))],
    "Lift": [(-68, 6, 1.1, (0.5, 0.5, 0.5)), (-60, 6, 0.36, (0.5, 0.5, 0.13)), (120, 8, 0.36, (0.5, 0.5, 0.86))],
    "TrainNose": [(28, 6, 0.95, (0.5, 0.5, 0.5)), (14, 2, 0.40, (0.93, 0.5, 0.48)), (75, 32, 0.8, (0.5, 0.5, 0.6))], "TrainCar": [(72, 3, 0.62, (0.5, 0.5, 0.5)), (80, 0, 0.2, (0.62, 0.9, 0.55)), (200, 8, 0.5, (0.15, 0.5, 0.5))],
    "End": [(38, 16, 1.0, (0.5, 0.5, 0.5)), (150, 20, 0.9, (0.6, 0.5, 0.6)), (35, -24, 0.9, (0.5, 0.5, 0.4))], "Brace": [(-30, -8, 0.8, (0.5, 0.5, 0.5)), (-35, -10, 0.25, (0.5, 0.9, 0.4))],
    "Cabin": [(-62, 8, 1.4, (0.5, 0.5, 0.5)), (-90, 0, 0.55, (0.5, 0.5, 0.5))], "LiftDoor": [(-60, 5, 1.4, (0.5, 0.5, 0.5))],
}


def start(options, ground):
    scene = bpy.context.scene
    scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 0.01
    street.light_scene(scene, ground, "night" in options)
    if "cpu" in options:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    return scene


def store_path(name): return os.path.join(STORE, name + ".blend")


def build(name, options):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 0.01
    k = El(sum(map(ord, name)))
    BUILD[name](k)
    glass = name.endswith("_Glass")
    if glass:
        k.shade = [[1.0] * len(f[1]) for f in k.faces]
    else:
        k.occlusion(ground=name in ("Leg", "LegTall", "Lift", "LiftTall"), rays=16 if name == "Station" else 20)
    full = "SM_El_" + name
    mesh = k.mesh(full)
    ob = bpy.data.objects.new(full, mesh)
    scene.collection.objects.link(ob)
    paint(mesh, k.slots, 1.0 if "night" in options else 0.0)
    made = [ob]
    for i, (lo, hi) in enumerate(k.boxes):      # UBX_ boxes become simple collision on import
        me = bpy.data.meshes.new("c")
        me.from_pydata([(x, y, z) for z in (lo.z, hi.z) for y in (lo.y, hi.y) for x in (lo.x, hi.x)], [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
        made.append(bpy.data.objects.new("UBX_%s_%02d" % (full, i), me))
    for o in made:
        if o is not ob:
            scene.collection.objects.link(o)
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, full + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", bake_anim=False,
                             mesh_smooth_type="OFF", colors_type="LINEAR", axis_forward="X", axis_up="Z", path_mode="STRIP")
    lo = Vector(min(v.co[i] for v in mesh.vertices) for i in range(3))
    hi = Vector(max(v.co[i] for v in mesh.vertices) for i in range(3))
    print("HV %s: %d triangles, %s to %s, slots %s, %d boxes" % (full, sum(len(p.vertices) - 2 for p in mesh.polygons), tuple(round(v, 1) for v in lo), tuple(round(v, 1) for v in hi), ", ".join(k.slots), len(made) - 1), flush=True)
    for o in made[1:]:
        bpy.data.objects.remove(o)
    os.makedirs(STORE, exist_ok=True)
    bpy.data.libraries.write(store_path(name), {ob}, fake_user=True)
    if "fast" in options or glass or name not in VIEWS:
        return
    if os.path.exists(store_path(name + "_Glass")):
        fetch(name + "_Glass", scene, Vector(), 0)
    grounded = name in ("Leg", "LegTall", "Lift", "LiftTall", "LiftDoor", "Cabin")
    start(options, 0 if grounded else None)
    size = (hi - lo).length
    for i, (az, el, away, at) in enumerate(VIEWS[name]):
        target = Vector(lo[j] + (hi[j] - lo[j]) * at[j] for j in range(3))
        street.shoot(scene, target, az, el, size * away, os.path.join(OUT, "Preview", "%s_%d%s.png" % (name, i, "n" if "night" in options else "")), (1400, 1000), 35)


LOADED = {}


def fetch(name, scene, at, yaw, stretch=1.0):
    """Stands a piece that was built before in the picture."""
    if name not in LOADED:
        with bpy.data.libraries.load(store_path(name)) as (src, dst):
            dst.objects = ["SM_El_" + name]
        LOADED[name] = dst.objects[0].data
    ob = bpy.data.objects.new(name, LOADED[name])
    ob.location, ob.rotation_euler, ob.scale = at, (0, 0, math.radians(yaw)), (1, 1, stretch)
    scene.collection.objects.link(ob)
    return ob


# The whole line at the real distances: running surface at z = 915, frames every 4000, pavement 15 above the road. eye, looked at, lens
SHOTS = {
    "road": ((-3300, 260, 165), (2200, 60, 760), 24), "pavement": ((-2550, -1200, 180), (900, -420, 900), 24), "roof": ((-4300, 900, 2500), (-100, -330, 950), 34),
    "stop": ((-1900, 700, 180), (150, -350, 930), 22), "platform": ((-1250, -430, 1165), (900, -180, 1085), 20), "train": ((2900, 900, 1250), (1100, 0, 1060), 32), "corner": ((-5900, 780, 165), (-5000, -500, 800), 22),
    "lift": ((-760, -1330, 180), (0, -1050, 640), 20), "far": ((-9500, 500, 170), (1000, 0, 700), 40), "under": ((-300, 330, 165), (700, -150, 900), 20),
    "end": ((10700, 1150, 180), (12100, 0, 860), 24), "stopper": ((11300, 190, 1070), (12150, -20, 960), 22), "door": ((-330, -1325, 180), (0, -1060, 130), 20), "track": ((5200, 0, 1150), (7000, 20, 880), 24),
}


def town(scene):
    """Just enough street to judge size and light."""
    def matter(name, color, rough):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        s.inputs["Base Color"].default_value, s.inputs["Roughness"].default_value = (*color, 1), rough
        return m

    def slab(x0, x1, y0, y1, z0, z1, m):
        me = bpy.data.meshes.new("slab")
        me.from_pydata([(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
        me.materials.append(m)
        scene.collection.objects.link(bpy.data.objects.new("slab", me))
    road, walk, white, pane = matter("road", (0.055, 0.056, 0.058), 0.8), matter("walk", (0.27, 0.262, 0.25), 0.85), matter("white", (0.6, 0.6, 0.57), 0.7), matter("pane", (0.02, 0.025, 0.03), 0.1)
    walls = [matter("wall%d" % i, c, 0.85) for i, c in enumerate(((0.30, 0.15, 0.10), (0.42, 0.37, 0.29), (0.23, 0.22, 0.21), (0.36, 0.20, 0.13)))]
    slab(-14000, 14000, -900, 900, -20, 0, road)
    for s in (1, -1):
        slab(-14000, 14000, *sorted((s * 900, s * 1350)), -20, 15, walk)
        for i in range(18):
            slab(-13500 + 1500 * i, -12900 + 1500 * i, *sorted((s * 320, s * 334)), 0, 0.6, white)
        for i in range(16):
            x, h = -14000 + 1750 * i, 1500 + 420 * ((i * 7 + (s > 0) * 3) % 5)
            face = s * 1352
            slab(x, x + 1745, *sorted((face, s * 3200)), 0, h, walls[(i * 3 + (s > 0)) % 4])
            for f in range(int(h // 370)):
                for w in range(6):
                    slab(x + 130 + 280 * w, x + 250 + 280 * w, *sorted((face - s * 3, face + s * 20)), 130 + 370 * f, 320 + 370 * f, pane)


def assemble(names, options):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    LOADED.clear()
    scene = start(options, None)
    scene.view_settings.exposure += 0.6 if "night" in options else 1.5      # the camera looks from the shade, as an eye would
    town(scene)
    top, pave = 915.0, 15.0
    for i in range(12):
        fetch("Rail", scene, (-11000 + 2000 * i, 0, top), 0)
    fetch("End", scene, (12000, 0, top), 0)
    fetch("End", scene, (-12000, 0, top), 180)
    for x in (-11900, -9000, -5000, -1000, 1000, 5000, 9000, 11900):
        fetch("Beam", scene, (x, 0, top - 125), 0)
        for s in (1, -1):
            fetch("Leg", scene, (x, s * 985, pave), 0, (top - 245 - pave) / 670)
    for part in ("Station", "Station_Glass"):
        fetch(part, scene, (0, 0, top), 0)
    for g in ("", "_Glass"):
        fetch("Lift" + g, scene, (0, -1110, pave), 0, (top + 85 - pave) / 1000)
        fetch("Cabin" + g, scene, (0, -1110, pave + 3.6), 0)
        for y, z, wide in ((-97.6, pave + 3.4, 40), (97.6, top + 85.2, 0)):      # the lower doors stand open
            fetch("LiftDoor" + g, scene, (wide, -1110 + y, z), 0)
            fetch("LiftDoor" + g, scene, (-wide, -1110 + y, z), 180)
    at = -700 if "stop" in names or "platform" in names else 650
    for x, yaw, part in ((1436, 0, "TrainNose"), (0, 0, "TrainCar"), (-1436, 180, "TrainNose")):
        for g in ("", "_Glass"):
            fetch(part + g, scene, (at + x, 0, top + 11), yaw)
    for m in bpy.data.materials:                # the lamps of the stored pieces
        if m.node_tree and "Night" in m.node_tree.nodes:
            m.node_tree.nodes["Night"].outputs[0].default_value = 1.0 if "night" in options else 0.0
    for name in names:
        eye, target, lens = SHOTS[name]
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        cam.data.clip_end, cam.data.lens, cam.location = 60000, lens, eye
        cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(cam)
        scene.camera = cam
        scene.render.resolution_x, scene.render.resolution_y = 1600, 900
        scene.render.filepath = os.path.join(OUT, "Preview", "Line_%s%s.png" % (name, "_night" if "night" in options else ""))
        bpy.ops.render.render(write_still=True)
        print("HV shot", name, flush=True)


if __name__ == "__main__":
    words = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    options = {w for w in words if w in ("fast", "night", "cpu", "scene")}
    if "scene" in options:
        assemble([w for w in words if w in SHOTS] or list(SHOTS), options)
    else:
        for name in [w for w in words if w in BUILD] or sorted(BUILD, key=lambda n: not n.endswith("_Glass")):      # panes first, the pictures show them
            build(name, options)
