"""Builds the street furniture of Manhattan as static meshes into SourceArt/City/Street.

  .\\Scripts\\test\\blender.ps1 blender_build_street_kit.py                      everything, with previews
  .\\Scripts\\test\\blender.ps1 blender_build_street_kit.py -- Lamp Hydrant      only these
  options after the names: fast (no preview), big (large preview), ads (renders the photographs for the poster ads instead)

Needs Scripts/make_street_textures.py to have run. Centimetres, origin on the ground at the base, +X faces the roadway.
Blender's +Y becomes Unreal's -Y. Slots: St_Solid (everything opaque), St_Print (signs and lights), St_AdA..C / St_AdWide (posters),
St_Leaf, St_Glass (own mesh, *_Glass), St_Stairwell, St_SignalRed / Amber / Green, St_PedLens.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from street_shapes import (CONCRETE, FAR, GALV, IRON, OUT, PAINT, PLASTIC, STEEL, WOOD, X, Y, Z, Kit, look, ring_points, rounded, rounded_rect)

ZINC = look(GALV, (0.62, 0.64, 0.65), 0.50, 0.25)
ZINC_DK = look(GALV, (0.47, 0.49, 0.50), 0.55, 0.35)
POLE = look(PAINT, (0.47, 0.49, 0.50), 0.48, 0.30)
POLE_BASE = look(PAINT, (0.40, 0.42, 0.43), 0.52, 0.55)
INOX = look(STEEL, (0.72, 0.72, 0.71), 0.30, 0.2)
INOX_DK = look(STEEL, (0.50, 0.50, 0.50), 0.36, 0.3)
CHROME = look(STEEL, (0.80, 0.80, 0.80), 0.14, 0.1)
BLACK = look(PAINT, (0.085, 0.09, 0.095), 0.42, 0.40)
RUBBER = look(PLASTIC, (0.07, 0.07, 0.072), 0.82, 0.2)
SOFT = look(PLASTIC, (0.13, 0.135, 0.14), 0.60, 0.2)
GRAY = look(PLASTIC, (0.36, 0.37, 0.38), 0.55, 0.2)
CAST = look(IRON, (0.20, 0.19, 0.185), 0.62, 0.7)
BRONZE = look(PAINT, (0.20, 0.17, 0.14), 0.42, 0.3)
SUBWAY = look(PAINT, (0.055, 0.225, 0.150), 0.36, 0.42)
SHED = look(PAINT, (0.075, 0.245, 0.170), 0.55, 0.50)
SIGNAL = look(PAINT, (0.90, 0.64, 0.07), 0.46, 0.30)
GRANITE = look(CONCRETE, (0.50, 0.49, 0.48), 0.66, 0.3)
CEMENT = look(CONCRETE, (0.60, 0.585, 0.56), 0.84, 0.35)
OAK = look(WOOD, (0.56, 0.39, 0.24), 0.62, 0.35)
CEDAR = look(WOOD, (0.43, 0.32, 0.23), 0.85, 0.6)
PLY = look(WOOD, (0.66, 0.52, 0.35), 0.80, 0.4)
BIKE = look(PAINT, (0.98, 0.34, 0.13), 0.30, 0.16)
DARK = look(PLASTIC, (0.03, 0.03, 0.033), 0.9, 0)

WARM, COOL, AMBER, REDL = (1.0, 0.80, 0.55), (0.90, 0.96, 1.0), (1.0, 0.55, 0.12), (1.0, 0.08, 0.05)


def bolts(k, lk, center, r, n, axis=Z, size=1.4, tall=1.6, phase=0):
    axis = Vector(axis)
    turn = axis.to_track_quat("Z", "Y").to_matrix()
    for x, y in ring_points(r, n, phase):
        k.bolt(lk, Vector(center) + turn @ Vector((x, y, 0)), axis, size, tall)


def pole_base(k, r, top, lk=POLE_BASE):
    """The cast skirt that hides a pole's anchor bolts, with its little access door."""
    k.box(CEMENT, (0, 0, 0.9), (56, 56, 1.8), 0.6, skip="-z")
    k.lathe(lk, (0, 0, 1.6), [(25, 0), (25, 3), (23.2, 5), (23.2, 9), (21, 12), (r + 6.5, top * 0.72), (r + 6.0, top * 0.80), (r + 4.2, top * 0.90), (r + 3.6, top - 3), (r + 3.6, top - 1), (r, top)], 8, facet=True)
    a = math.radians(22.5)
    with k.at(yaw=22.5):
        slope = math.degrees(math.atan2(21 - (r + 6.5), top * 0.72 - 12))
        z = 12 + (top * 0.72 - 12) * 0.44
        x = (21 + (r + 6.5 - 21) * 0.44) * math.cos(a)
        k.box(lk, (x + 0.4, 0, z), (1.2, 11, 26), 0.35, pitch=-slope, cell=99)
        for s in (-1, 1):
            k.bolt(INOX_DK, (x + 1.1 + s * -0.4, 0, z + s * 10), (1, 0, math.sin(math.radians(slope))), 0.9, 0.7)
    for i in range(4):
        k.bolt(ZINC_DK, (21.5 * (1, 1, -1, -1)[i], 21.5 * (1, -1, 1, -1)[i], 1.8), Z, 2.0, 3.4)


def band(k, lk, r, z, tall=2.6, lug=0):
    k.lathe(lk, (0, 0, z), [(r, 0), (r + 0.5, 0.2), (r + 0.5, tall - 0.2), (r, tall)], 16)
    with k.at(yaw=lug):
        k.box(lk, (r + 1.3, 0, z + tall / 2), (3.0, 1.6, tall), 0.2)


def cable(k, a, b, sag=8, r=0.6, lk=RUBBER, n=9):
    a, b = Vector(a), Vector(b)
    k.pipe(lk, [a.lerp(b, i / n) - Z * sag * 4 * (i / n) * (1 - i / n) for i in range(n + 1)], r, 5)


# ---------------------------------------------------------------- lights and signals
def lamp(k):
    """9 m pole, tapered arm with a tie rod, flat LED cobra head. Light leaves at (268, 0, 893)."""
    pole_base(k, 9.6, 82)
    k.lathe(POLE, (0, 0, 80), [(9.6, 0), (5.6, 800), (5.2, 802), (3.6, 806), (0, 807.5)], 14)
    r = lambda z: 9.6 - 4.0 * (z - 80) / 800
    band(k, INOX_DK, r(236), 236, lug=180)
    k.wrap("pole_tag", (0, 0, 205), r(210) + 0.12, 17, (-52, 52))
    k.wrap("stickers", (0, 0, 128), r(135) + 0.10, 30, (95, 215))
    # Arm and tie rod
    arm = rounded([(3, 0, 800), (60, 0, 862), (150, 0, 893), (232, 0, 900)], 60, 5)
    k.pipe(POLE, arm, [4.4 - 1.6 * i / (len(arm) - 1) for i in range(len(arm))], 12)
    for z in (792, 804):
        band(k, POLE, r(z), z, 4, 180)
    k.box(POLE, (6, 0, 800), (5, 9, 24), 0.6)
    k.pipe(POLE, [(4, 0, 868), (70, 0, 889), (150, 0, 895)], 1.1, 6)
    band(k, POLE, r(866), 866, 3.4, 180)
    # Head: a flat casting, fins on its back, photocell on top
    with k.at(228, 0, 899, pitch=-3):
        body = [(-12, -6), (6, -8), (16, -15.5), (72, -15.5), (78, -11), (78, 11), (72, 15.5), (16, 15.5), (6, 8), (-12, 6)]
        head = look(PAINT, (0.60, 0.62, 0.63), 0.42, 0.15)
        k.plate(head, body, 6.4, (0, 0, 0), X, Y, 1.4)
        for i in range(9):
            k.box(head, (43, -12 + 3 * i, 4.4), (48, 0.7, 3.2), 0.0, skip="-z")
        k.lathe(SOFT, (8, 0, 3), [(4.2, 0), (4.2, 5), (3.6, 7), (0, 7.6)], 12)
        k.box(head, (43, 0, -3.8), (56, 25, 1.4), 0.4)
        k.box(DARK, (43, 0, -4.55), (51, 21, 0.3), 0)
        for i in range(8):
            for j in range(3):
                k.lamp((21.5 + 6.15 * i, -6.4 + 6.4 * j, -4.8), (4.8, 4.6), WARM, 26, right=X, up=-Y)
    k.block((-24, -24, 0), (24, 24, 70))
    k.block((-9, -9, 70), (9, 9, 885))


MAST_HANG = ((330, 552.0), (585, 566.0))   # x and z where signal heads hang from the arm


def mast(k):
    """Traffic signal pole: a 6 m arm over the road, held by two tie rods. Heads hang at MAST_HANG."""
    pole_base(k, 12.5, 78)
    k.lathe(POLE, (0, 0, 76), [(12.5, 0), (9.6, 640), (11, 641), (11, 645), (8, 650), (3, 654), (3, 656), (4.4, 660), (3, 664), (0, 665)], 16)
    r = lambda z: 12.5 - 2.9 * (z - 76) / 640
    top = lambda x: 556 + 0.055 * x
    n = 9
    pts = [(8 + (604 - 8) * i / n, 0, top(604 * i / n)) for i in range(n + 1)]
    k.pipe(POLE, pts, [6.4 - 3.0 * i / n for i in range(n + 1)], 12)
    k.lathe(POLE, (604, 0, top(604)), [(3.4, 0), (4.0, 0.6), (4.0, 3), (2.4, 4.6), (0, 5)], 12, X)
    k.lathe(POLE, (0, 0, 543), [(r(543), 0), (r(543) + 2.6, 1), (r(543) + 2.6, 27), (r(570), 28)], 16)   # collar
    k.lathe(POLE, (9, 0, top(9)), [(9.5, 0), (9.5, 3), (7.5, 5), (6.8, 12)], 12, X)
    bolts(k, INOX_DK, (12, 0, top(9)), 8.3, 6, X, 1.0, 1.4)
    for x, z0 in ((230, 690), (440, 702)):
        k.tube(ZINC, (8, 0, z0), (x, 0, top(x) + 6), 1.0, sides=6)
        k.box(POLE, (x, 0, top(x) + 5), (9, 2.4, 6), 0.4)
        band(k, POLE, r(z0), z0 - 3, 6, 0)
        d = (Vector((x, 0, top(x) + 6)) - Vector((8, 0, z0))).normalized()   # turnbuckle
        k.tube(ZINC_DK, Vector((8, 0, z0)) + d * 34, Vector((8, 0, z0)) + d * 56, 1.9, sides=6)
    for x, z in MAST_HANG:
        k.box(POLE, (x, 0, top(x) + 4.6), (11, 11, 3), 0.5)
        k.box(POLE, (x, 0, top(x) - 5.2), (11, 11, 3), 0.5)
        for s in (-1, 1):
            k.tube(ZINC, (x + s * 3.4, 0 + 4.8, top(x) - 8), (x + s * 3.4, 4.8, top(x) + 8), 0.6, sides=6)
            k.tube(ZINC, (x + s * 3.4, 0 - 4.8, top(x) - 8), (x + s * 3.4, -4.8, top(x) + 8), 0.6, sides=6)
        k.tube(POLE, (x, 0, z - 0.5), (x, 0, top(x) - 4), 2.4, sides=10)
        cable(k, (x - 16, 0, top(x) - 3), (x, 2.2, z + 2), 9, 0.7)
    # Sign beside the far signal, seen from both directions
    x = 478
    for s in (1, -1):
        k.plate(ZINC, rounded_rect(61, 71, 4), 0.5, (x, -s * 1.7, top(x) - 46), X, Z, 0.1)
        k.label("no_turn", (x, -s * 2.05, top(x) - 46), 59, 69, X * s, Z)
        k.box(ZINC_DK, (x + s * 18, 0, top(x) - 40), (3, 2.6, 78), 0.3)
        for dz in (-28, 28):
            k.lathe(INOX_DK, (x + 18, -s * 1.95, top(x) - 46 + dz), [(1.0, 0), (1.0, 0.4), (0, 0.8)], 8, -Y * s)
            k.lathe(INOX_DK, (x - 18, -s * 1.95, top(x) - 46 + dz), [(1.0, 0), (1.0, 0.4), (0, 0.8)], 8, -Y * s)
    # Pole furniture: controller cabinet, push button, a look-down camera
    cab = look(PAINT, (0.55, 0.57, 0.57), 0.44, 0.35)
    k.box(cab, (-26, 0, 178), (30, 46, 84), 1.2)
    k.box(cab, (-41.5, 0, 178), (1.6, 42, 79), 0.6)
    for s in (-1, 1):
        k.tube(INOX_DK, (-42, 20.5, 178 + s * 26), (-42, 20.5, 188 + s * 26), 0.9, sides=6)
    k.box(INOX_DK, (-43.2, -15, 178), (2.4, 4, 9), 0.5)
    k.label("high_volt", (-42.45, 4, 200), 16, 12.3, -Y)
    k.box(cab, (-26, 0, 221), (33, 49, 2), 0.5)
    for z in (146, 210):
        band(k, INOX_DK, r(z), z, 2.6, 180)
        k.box(INOX_DK, (-12.5, 0, z + 1.3), (5, 18, 3), 0.2)
    k.pipe(ZINC, rounded([(-26, 10, 222), (-26, 10, 236), (-6, 8, 262), (-6, 10.4, 330), (-4, 10.6, 540)], 9, 3), 1.7, 8)
    k.box(SIGNAL, (0, -15, 104), (13, 5.4, 19), 0.9)
    k.lathe(INOX, (0, -17.7, 101), [(3.4, 0), (3.4, 1.4), (2.6, 2.2), (0, 2.6)], 14, -Y)
    k.plate(ZINC, rounded_rect(23, 36, 2), 0.4, (0, -15.6, 134), X, Z, 0.1)
    k.label("push", (0, -15.9, 134), 22, 34.7, X, Z)
    k.box(POLE, (0, -13, 128), (4, 3, 44), 0.3)
    x = 130
    k.box(POLE, (x, 0, top(x) + 9), (8, 8, 8), 0.6)
    k.lathe(look(PAINT, (0.80, 0.81, 0.81), 0.35, 0.1), (x, 0, top(x) + 13), [(6, 0), (6, 9), (4.8, 10.5), (0, 11)], 16)
    k.lathe(look(PLASTIC, (0.02, 0.02, 0.025), 0.06, 0), (x + 6, 0, top(x) + 5), [(0, -6.4), (3.6, -5.4), (5.4, -2), (5.4, 0), (0, 0)], 16)
    k.wrap("stickers", (0, 0, 240), r(240) + 0.12, 34, (-60, 70))
    k.block((-24, -24, 0), (24, 24, 70))
    k.block((-12, -12, 70), (12, 12, 740))
    k.block((-42, -23, 136), (-12, 23, 222))
    k.block((12, -5, 552), (608, 5, 596))


def signal(k):
    """Three-lens head hanging from its origin and facing +X; 128 cm tall."""
    dull = look(PLASTIC, (0.035, 0.035, 0.037), 0.75, 0.1)
    k.lathe(SIGNAL, (0, 0, -15), [(5.2, 0), (5.2, 3), (3.4, 5), (2.6, 9), (2.6, 13.5), (3.6, 14), (3.6, 15), (0, 15)], 12)
    k.bolt(INOX_DK, (2.6, 0, -4), X, 0.9, 1.2)
    k.box(SIGNAL, (0, 0, -124.4), (12, 12, 1.6), 0.5)
    k.bolt(INOX_DK, (0, 0, -126.4), -Z, 1.4, 1.4)
    for i, slot in enumerate(("St_SignalRed", "St_SignalAmber", "St_SignalGreen")):
        z = -33 - 35.8 * i
        k.box(SIGNAL, (-2, 0, z), (17, 33.5, 35.4), 3.2, cell=99)
        k.box(SIGNAL, (-11.0, 0, z), (2, 24, 27), 0.8, cell=99)
        k.box(SIGNAL, (8.2, 0, z), (4.6, 34.6, 34.6), 1.5, cell=99)       # the door
        for s in (-1, 1):
            k.box(SIGNAL, (6.2, s * 17.6, z + 9 * s), (4, 2.4, 6), 0.6)     # hinge lug and wing nut
            k.lathe(INOX_DK, (6.2, s * 18.8, z + 9 * s), [(1.1, 0), (1.1, 1.8), (0, 2)], 6, Y * s)
        k.lathe(dull, (10.4, 0, z), [(16.4, 0), (16.4, 1.4), (15.2, 1.6), (15.0, 0.4)], 28, X)
        # Lens: a shallow dome over the light
        n, prof = 28, [(15.1, 0.3), (12.5, 2.0), (8.5, 3.4), (4.2, 4.1), (0, 4.3)]
        for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
            for s in range(n):
                q = []
                for r, h, a in ((r0, h0, s), (r0, h0, s + 1), (r1, h1, s + 1), (r1, h1, s))[: 3 if r1 == 0 else 4]:
                    t = 2 * math.pi * a / n
                    q.append((Vector((10.4 + h, r * math.cos(t), z + r * math.sin(t))), Vector((1, r / 32 * math.cos(t), r / 32 * math.sin(t))), (0.5 + r / 32 * math.cos(t), 0.5 + r / 32 * math.sin(t))))
                k.face(slot, [p[0] for p in q], [p[1] for p in q], [p[2] for p in q], [(FAR,) * 4] * len(q), (0.2, 0), (1, 1, 1))
        # Tunnel visor, open below and cut back towards the mouth
        turn = lambda t, r, x: Vector((x, r * math.sin(t), z + r * math.cos(t)))
        steps, wide = 22, math.radians(148)
        mouth = lambda t: 11.4 + 25 - 9.0 * (abs(t) / wide) ** 1.6 * 1.4
        for s in range(steps):
            t0, t1 = -wide + 2 * wide * s / steps, -wide + 2 * wide * (s + 1) / steps
            for r, sign, lk in ((16.1, 1, SIGNAL), (15.75, -1, dull)):
                q = [turn(t0, r, 11.0), turn(t0, r, mouth(t0)), turn(t1, r, mouth(t1)), turn(t1, r, 11.0)]
                m = [Vector((0, math.sin(t), math.cos(t))) * sign for t in (t0, t0, t1, t1)]
                e = [(0.3, 20, FAR, FAR), (20, 0, FAR, FAR), (20, 0, FAR, FAR), (0.3, 20, FAR, FAR)]
                u = [(t * 0.16, p.x / 100) for t, p in zip((t0, t0, t1, t1), q)]
                if sign > 0:
                    q, m, e, u = q[::-1], m[::-1], e[::-1], u[::-1]
                k.solid(lk, q, m, u, e)
            q = [turn(t0, 16.1, mouth(t0)), turn(t0, 15.75, mouth(t0)), turn(t1, 15.75, mouth(t1)), turn(t1, 16.1, mouth(t1))]
            k.solid(SIGNAL, q, [X] * 4, [(0, 0)] * 4, [(0, 0, 0, 0)] * 4)
    k.block((-12, -17.5, -124), (12, 17.5, -15))


def ped(k):
    """Pedestrian signal on its own post, facing +X, with the push button below."""
    k.lathe(POLE_BASE, (0, 0, 0), [(17, 0), (17, 2.4), (14, 3.6), (9, 12), (8, 26), (6.6, 28)], 16)
    bolts(k, ZINC_DK, (0, 0, 3.0), 14.2, 4, Z, 1.5, 2.4, 45)
    k.lathe(POLE, (0, 0, 20), [(5.7, 0), (5.7, 280), (6.6, 281), (6.6, 284), (4, 288), (0, 289.5)], 16)
    black = look(PAINT, (0.075, 0.078, 0.082), 0.50, 0.35)
    for z in (246, 292):
        band(k, black, 5.7, z, 4, 0)
        k.box(black, (11, 0, z + 2), (12, 5, 3.4), 0.5)
    k.box(black, (27, 0, 271), (22, 46, 46), 2.0, cell=99)
    for s in (-1, 1):
        k.box(black, (28, s * 23.8, 271 + 12 * s), (5, 2, 7), 0.5)
    k.box(black, (38.6, 0, 271), (2, 43, 43), 0.6, cell=99)
    k.label("white", (39.75, 0, 271), 38, 38, Y, Z, slot="St_PedLens")
    hood = 15
    k.box(black, (39.4 + hood / 2, 0, 292.2), (hood, 45, 0.8), 0.2)
    for s in (-1, 1):
        k.plate(black, [(0, -21), (hood * 0.45, -21), (hood, 21.4), (0, 21.4)], 0.8, (39.4, s * 22.1, 271), X, Z, 0.15)
    k.box(SIGNAL, (0, -8.4, 104), (13, 5.4, 19), 0.9)
    k.lathe(INOX, (0, -11.0, 101), [(3.4, 0), (3.4, 1.4), (2.6, 2.2), (0, 2.6)], 14, -Y)
    k.plate(ZINC, rounded_rect(23, 36, 2), 0.4, (0, -8.0, 134), X, Z, 0.1)
    k.label("push", (0, -8.3, 134), 22, 34.7, X, Z)
    k.wrap("stickers", (0, 0, 150), 5.8, 30, (30, 160))
    k.block((-6, -6, 0), (6, 6, 308))
    k.block((14, -23, 248), (54, 23, 294))


def street_sign(first, second):
    """Post with two street blades, a one-way arrow and parking rules. The arrow points to +X."""
    def make(k):
        k.lathe(ZINC, (0, 0, 0), [(5.4, 0), (5.4, 0.8), (4.6, 1.4), (3.4, 5), (3.05, 7)], 14)
        k.lathe(ZINC, (0, 0, 4), [(3.05, 0), (3.05, 306), (0, 306)], 12)
        green = look(PAINT, (0.0, 0.36, 0.23), 0.40, 0.25)
        for z, cell, yaw in ((296, first, 0), (271.5, second, 90)):   # a blade on each side of the post, clamped together
            with k.at(0, 0, z, yaw=yaw):
                for s in (1, -1):
                    k.plate(green, rounded_rect(84, 22.4, 1.6), 0.45, (s * 4.3, 0, 0), Y, Z, 0.1)
                    k.label(cell, (s * 4.62, 0, 0), 83, 22, Y * s, Z, rough=0.36)
                    k.box(INOX_DK, (0, s * 3.9, 8), (8.2, 1.4, 2.4), 0.2)
                    k.box(INOX_DK, (0, s * 3.9, -8), (8.2, 1.4, 2.4), 0.2)
                    for y in (-39, 39):   # end caps tie the two sheets
                        k.box(INOX_DK, (0, y * 1.0, s * 9), (8.4, 1.2, 1.6), 0.2)
                    for y in (-34, 0, 34):
                        k.lathe(INOX_DK, (s * 4.5, y, 9.6), [(0.8, 0), (0.8, 0.3), (0, 0.6)], 8, X * s)
        k.lathe(ZINC, (0, 0, 310), [(3.4, 0), (3.4, 1.6), (2.2, 3), (0, 3.4)], 12)
        y = 3.6
        signs = [("oneway_l", 91, 30.7, 239), ("no_stand", 30, 45.8, 197), ("two_hour", 30, 45.8, 148)]
        for cell, w, h, z in signs:
            for s in (1, -1):
                back = "oneway_r" if cell == "oneway_l" and s < 0 else cell
                k.plate(ZINC, rounded_rect(w, h, 2), 0.35, (0, s * y, z), X, Z, 0.08)
                k.label(back, (0, s * (y + 0.24), z), w - 0.6, h - 0.6, -X * s, Z, rough=0.36)
                for dz in (-h * 0.36, h * 0.36):
                    k.lathe(INOX_DK, (0, s * (y + 0.2), z + dz), [(1.0, 0), (1.0, 0.5), (0, 0.8)], 8, Y * s)
        k.block((-4, -4, 0), (4, 4, 312))
    return make


# ---------------------------------------------------------------- on the kerb
def hydrant(k):
    body = look(PAINT, (0.10, 0.105, 0.11), 0.42, 0.55)
    cap = look(PAINT, (0.70, 0.71, 0.71), 0.40, 0.45)
    k.lathe(body, (0, 0, 0), [(17, 0), (17, 2.4), (16.4, 3), (11.4, 3.6), (10.4, 6), (10.0, 18), (10.6, 20.5), (15.6, 21), (15.9, 21.6), (15.9, 23.2), (15.5, 23.8)], 28)
    k.lathe(body, (0, 0, 24.1), [(15.5, 0), (15.9, 0.4), (15.9, 2.0), (15.4, 2.6), (11.4, 3.2), (10.8, 5), (10.8, 22), (12.4, 25.5), (13.0, 28), (13.0, 38), (12.4, 40), (14.4, 40.6), (14.9, 41.2), (14.9, 42.6), (14.4, 43.2)], 28)
    for i in range(6):   # flutes
        a = 2 * math.pi * i / 6 + 0.5
        k.box(body, (10.6 * math.cos(a), 10.6 * math.sin(a), 38), (1.5, 2.2, 16), 0.6, yaw=math.degrees(a))
    bolts(k, body, (0, 0, 2.9), 14.2, 6, Z, 1.2, 2.0)
    bolts(k, body, (0, 0, 26.6), 13.7, 8, Z, 1.1, 1.8)
    bolts(k, cap, (0, 0, 70.0), 13.0, 8, Z, 1.1, 1.6, 22)
    k.lathe(cap, (0, 0, 67.4), [(14.4, 0), (14.9, 0.5), (14.9, 2.2), (14.4, 2.7), (12.2, 3.2), (11.4, 5.4), (9.6, 9.2), (6.8, 12.2), (4.6, 13.2), (4.4, 14.2), (4.4, 15.2), (3.4, 15.8), (0, 16)], 28)
    k.lathe(cap, (0, 0, 83.0), [(2.5, 0), (2.2, 4.4), (0, 4.6)], 5, facet=True)
    k.lathe(body, (8, 0, 56), [(10, 0), (8.6, 3), (8.2, 6), (9.8, 6.4), (9.8, 8.4)], 22, X)          # pumper outlet towards the road
    k.lathe(cap, (16.2, 0, 56), [(9.2, 0), (9.4, 0.6), (9.4, 4.2), (8.2, 5.4), (4, 6.4), (2.9, 6.8), (2.9, 7), (0, 7)], 22, X)
    k.lathe(cap, (23, 0, 56), [(2.3, 0), (2.0, 3.6), (0, 3.8)], 5, X, facet=True)
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        k.box(cap, (18.6, 9.6 * math.cos(a), 56 + 9.6 * math.sin(a)), (3.4, 2.2, 2.2), 0.5, roll=math.degrees(a))
    for s in (1, -1):
        k.lathe(body, (0, s * 9, 57), [(7, 0), (6, 3), (5.8, 5), (7.0, 5.3), (7.0, 6.6)], 18, Y * s)
        k.lathe(cap, (0, s * 15.4, 57), [(6.5, 0), (6.7, 0.5), (6.7, 3.2), (5.6, 4.2), (2.7, 4.8), (2.7, 5), (0, 5)], 18, Y * s)
        k.lathe(cap, (0, s * 20.2, 57), [(2.1, 0), (1.8, 3.2), (0, 3.4)], 5, Y * s, facet=True)
        p, q = Vector((0, s * 17.5, 50.6)), Vector((9.6, s * 6.8, 46))
        n = 9
        for i in range(n):   # chain
            a, b = (p.lerp(q, t) - Z * 26 * t * (1 - t) for t in (i / n, (i + 1.25) / n))
            k.tube(ZINC_DK, a, b, 0.42, sides=5, caps="none")
    k.block((-15, -20, 0), (24, 20, 84))


def bollard(k):
    k.lathe(INOX, (0, 0, 0), [(16, 0), (16, 1.6), (15.2, 2.2), (11.4, 2.6)], 28)
    bolts(k, INOX_DK, (0, 0, 2.2), 13.4, 4, Z, 1.1, 1.0, 45)
    k.lathe(INOX, (0, 0, 2), [(10.2, 0), (10.2, 76), (9.5, 76.6), (9.5, 77.2)], 28)
    k.bulb((0, 0, 79), [(9.4, 0), (9.4, 3.4)], WARM, 7, 28)
    k.lathe(INOX, (0, 0, 82.2), [(9.5, 0), (10.2, 0.6), (10.2, 5.4), (9.2, 8.2), (6, 9.8), (0, 10.4)], 28)
    k.lathe(look(PLASTIC, (0.92, 0.92, 0.90), 0.3, 0.1), (0, 0, 66), [(10.2, 0), (10.35, 0.1), (10.35, 4.9), (10.2, 5)], 28)
    k.block((-10, -10, 0), (10, 10, 92))


def basket(k):
    """The green wire basket: slanted flat wires welded to hoops, a liner showing inside."""
    wire = look(PAINT, (0.06, 0.24, 0.16), 0.42, 0.5)
    r = lambda t: 24.5 + 6.5 * t ** 1.4 + (2.2 if t > 0.97 else 0)
    n, rows, tall = 34, 5, 86.0
    for way in (1, -1):
        for i in range(n):
            pts = []
            for j in range(rows + 1):
                t = j / rows
                a = 2 * math.pi * (i / n + way * t * 0.115)
                pts.append(Vector((r(t) * math.cos(a), r(t) * math.sin(a), 3 + tall * t)) * 1.0)
            for p, q in zip(pts, pts[1:]):
                m = (p + q) / 2
                out = Vector((m.x, m.y, 0)).normalized()
                k.strip(wire, p, q, 0.85, 0.34, out)
    for z, rr, th in ((3, 24.6, 0.9), (24, 26.2, 0.7), (48, 28.3, 0.7), (89.5, 33.4, 1.3)):
        c = [(rr * math.cos(2 * math.pi * i / 36), rr * math.sin(2 * math.pi * i / 36), z) for i in range(36)]
        k.pipe(wire, c, th, 6, closed=True)
    k.lathe(wire, (0, 0, 1.4), [(0, 0), (24, 0), (24.4, 0.6), (24, 1.2), (0, 1.2)], 28)
    bag = look(PLASTIC, (0.62, 0.64, 0.66), 0.30, 0.0)
    g = k.rng
    prof = [(22.0, 5), (23.2, 20), (24.6, 45), (26.8, 70), (29.4, 86), (31.4, 90.4), (33.6, 92.3), (35.6, 91.6), (36.4, 88.5), (36.3, 85), (35.8, 81), (35.2, 77)]
    # Plastic hangs in soft folds: a few slow waves round the rim, deepest at the hem; low steps would read as cut paper.
    around = 72
    waves = [(k_, g.uniform(0, 6.28), g.uniform(0.6, 1.0) / k_ ** 0.5) for k_ in (3, 5, 8, 13, 19)]
    fold = lambda j, a: sum(w_ * math.sin(k_ * a + p_ + j * 0.23) for k_, p_, w_ in waves)
    hang = lambda j: 0.0 if j < 8 else (0.35, 0.7, 1.1, 1.5)[j - 8]
    rings = [[Vector(((rr + (0.35 if j < 5 else 0.12 + 0.35 * hang(j)) * fold(j, a)) * math.cos(a), (rr + (0.35 if j < 5 else 0.12 + 0.35 * hang(j)) * fold(j, a)) * math.sin(a), z + hang(j) * fold(3, a)))
              for a in (2 * math.pi * i / around for i in range(around))] for j, (rr, z) in enumerate(prof)]
    def bag_normal(j, i):
        i %= around
        u = rings[j][(i + 1) % around] - rings[j][i - 1]
        return u.cross(rings[min(j + 1, len(rings) - 1)][i] - rings[max(j - 1, 0)][i]).normalized()
    for j in range(len(rings) - 1):
        a, b = rings[j], rings[j + 1]
        for i in range(around):
            h = (i + 1) % around
            for flip in ((0, 1) if prof[j][1] > 60 else (0,)):
                q, m = [a[i], a[h], b[h], b[i]], [bag_normal(j, i), bag_normal(j, h), bag_normal(j + 1, h), bag_normal(j + 1, i)]
                if flip:
                    q, m = q[::-1], [-v for v in m[::-1]]
                k.solid(bag, q, m, [(p.x / 60, p.z / 60) for p in q], [(FAR,) * 4] * 4)
    for i in range(20):   # what is in it
        a, d = g.uniform(0, 6.28), g.uniform(0, 18)
        at, kind = (d * math.cos(a), d * math.sin(a), 74 + g.uniform(-3, 9)), g.random()
        if kind < 0.35:
            with k.at(*at, yaw=g.uniform(0, 360), pitch=g.uniform(20, 100)):
                k.lathe(look(PLASTIC, g.choice(((0.92, 0.92, 0.9), (0.45, 0.28, 0.17), (0.2, 0.42, 0.3))), 0.6, 0.1), (0, 0, 0), [(0, 0), (3, 0), (4.2, 11), (4.5, 11.4), (0, 11.4)], 12)
        else:
            k.box(look(PLASTIC, g.choice(((0.72, 0.58, 0.42), (0.86, 0.85, 0.82), (0.62, 0.15, 0.12), (0.82, 0.83, 0.85), (0.24, 0.30, 0.42))), 0.7, 0.1), at, (g.uniform(8, 17), g.uniform(6, 13), g.uniform(2, 8)), 0.8,
                  g.uniform(0, 360), g.uniform(-40, 40), g.uniform(-40, 40))
    k.block((-27, -27, 0), (27, 27, 90))


def meter(k):
    """Pay station. Its screen faces the sidewalk (-X), the P faces both ways along the kerb."""
    body, dark = look(PAINT, (0.36, 0.40, 0.44), 0.40, 0.25), look(PAINT, (0.10, 0.115, 0.13), 0.38, 0.3)
    k.box(CEMENT, (0, 0, 1), (46, 50, 2), 0.6, skip="-z")
    k.box(dark, (0, 0, 7), (32, 38, 12), 1.2, skip="-z")
    k.plate(body, [(-15, 0), (15, 0), (15, 139), (4, 146), (-5, 146), (-15, 118)], 35, (0, 0, 12), X, Z, 1.4)
    k.box(dark, (15.4, 0, 72), (1.2, 28, 104), 0.5)
    for s in (-1, 1):
        k.box(dark, (0, s * 17.8, 60), (20, 1, 70), 0.4)
    # Sloped face with screen and keys, then the card and coin plate below
    a = math.degrees(math.atan2(10, 28))
    with k.at(-10.2, 0, 144.2, pitch=a):
        k.box(dark, (-0.3, 0, 0), (1.4, 31, 27), 0.5)
        k.box(INOX, (-1.2, 0, 5.2), (0.8, 21, 14.4), 0.3)
        k.label("pay_screen", (-1.66, 0, 5.2), 18.6, 12, -Y, Z, light=-2.5, rough=0.12)
        k.label("keypad", (-1.12, 5, -7.8), 10.4, 10.4, -Y, Z)
        k.lathe(look(PAINT, (0.10, 0.55, 0.28), 0.4, 0.1), (-1, -8, -5.6), [(2.1, 0), (2.1, 1), (0, 1.2)], 14, -X)
        k.lathe(look(PAINT, (0.70, 0.10, 0.08), 0.4, 0.1), (-1, -8, -10.6), [(2.1, 0), (2.1, 1), (0, 1.2)], 14, -X)
    k.box(INOX, (-15.5, 0, 104), (1.2, 27, 34), 0.5)
    k.box(DARK, (-16.2, 6, 114), (0.6, 9, 1.0), 0)
    k.box(SOFT, (-16.8, 6, 112.6), (2, 11, 1.4), 0.3)
    k.lathe(DARK, (-16.1, -7, 112), [(2.4, 0), (2.4, 0.3), (0, 0.3)], 14, -X)
    k.box(SOFT, (-17, -6, 96), (2.2, 11, 8), 0.6)
    k.lamp((-16.4, 6, 118.4), (8, 0.8), (0.3, 1.0, 0.5), -5, right=-Y)
    k.label("pay_panel", (-15.12, 0, 55), 26, 49.6, -Y, Z)
    # Sign and solar panel
    k.tube(dark, (0, 0, 156), (0, 0, 184), 2.4, sides=10)
    k.plate(dark, rounded_rect(34, 34, 5), 2.4, (0, 0, 199), X, Z, 0.5)
    for s in (1, -1):
        k.label("park", (0, -s * 1.3, 199), 29, 29, X * s, Z, light=3.0)
    k.tube(dark, (0, 0, 215), (0, 0, 224), 2, sides=8)
    with k.at(0, 0, 226, pitch=16):
        k.box(dark, (0, 0, 0), (36, 46, 2.4), 0.5)
        k.label("solar", (0, 0, 1.25), 43, 33, Y, -X, rough=0.12)
    k.block((-17, -18, 0), (17, 18, 158))
    k.block((-3, -17, 158), (3, 17, 226))


def news_racks(k):
    """Four newspaper boxes on a shared rail. Their doors face the sidewalk (-X)."""
    k.box(ZINC_DK, (13, 0, 14), (5, 214, 5), 0.5, skip="")
    k.box(ZINC_DK, (-11, 0, 14), (5, 214, 5), 0.5)
    for y in (-96, -32, 32, 96):
        for x in (-11, 13):
            k.box(ZINC_DK, (x, y, 6), (5, 5, 12), 0.4)
            k.box(ZINC_DK, (x, y, 0.5), (12, 10, 1), 0.2, skip="-z")
            k.bolt(ZINC_DK, (x + 4, y + 3, 1), Z, 0.9, 1.2)
    paints = (((0.07, 0.17, 0.40), 0.4), ((0.72, 0.09, 0.11), 0.5), ((0.09, 0.42, 0.27), 0.35), ((0.92, 0.68, 0.12), 0.6))
    lean = (0.8, -1.2, 0.4, 1.6)
    for i, (rgb, worn) in enumerate(paints):
        lk = look(PAINT, rgb, 0.38, worn)
        with k.at(1, -79.5 + 53 * i, 16.5, yaw=lean[i], roll=lean[(i + 1) % 4] * 0.35):
            w, h = 46, 84
            k.plate(lk, [(-20, 0), (20, 0), (20, h), (-12, h), (-20, h - 11)], w, (0, 0, 0), X, Z, 1.2)
            k.box(lk, (4, 0, h + 1.2), (30, w - 3, 2.2), 0.8)
            # Door with its window, paper behind it, a pull handle and the coin box
            k.box(lk, (-20.8, 0, 38), (2.4, 41, 62), 0.7)
            k.box(BLACK, (-22.0, 0, 46), (0.7, 35, 40), 0.25)
            k.label("news%d" % i, (-22.45, 0, 46), 32, 37.4, -Y, Z, rough=0.08, crop=(0, 0.12, 1, 1))
            k.pipe(INOX_DK, rounded([(-22, -8, 22), (-26, -8, 22), (-26, 8, 22), (-22, 8, 22)], 2, 3), 0.8, 6)
            k.label("brand%d" % i, (-22.06, 0, 12.5), 27, 11.1, -Y, Z)
            k.box(INOX_DK, (-15, 0, h + 4), (9, 14, 9), 0.8)
            k.box(DARK, (-19.6, 2, h + 6), (0.4, 0.6, 3.4), 0)
            k.lathe(INOX, (-19.4, -3.6, h + 4), [(1.3, 0), (1.3, 0.7), (0, 0.9)], 10, -X)
            for s in (1, -1):
                k.label("brand%d" % i, (2, s * (w / 2 + 0.05), 58), 32, 13.2, -X * s, Z)
            for j in range(3):
                g = k.rng
                a = math.radians(g.uniform(-12, 12))
                k.label("sticker%d" % ((i * 3 + j) % 6), (20.05 + 0.03 * j, g.uniform(-13, 13), 30 + 18 * j), 11, 8, Y * math.cos(a) + Z * math.sin(a), Z * math.cos(a) - Y * math.sin(a))
    k.block((-22, -108, 0), (22, 108, 104))


def barrier(k):
    """Interlocking steel crowd barrier, 230 long."""
    z0, z1 = 18, 108
    k.pipe(ZINC, rounded([(0, -113, z0), (0, -113, z1), (0, 113, z1), (0, 113, z0)], 12, 5) + [Vector((0, -113, z0))], 2.0, 10)
    for i in range(18):
        y = -113 + 226 * (i + 1) / 19
        k.tube(ZINC, (0, y, z0), (0, y, z1), 0.85, sides=6, caps="none")
    for y in (-88, 88):
        k.pipe(ZINC, rounded([(-31, y, 1.8), (-22, y, 4), (0, y, z0), (22, y, 4), (31, y, 1.8)], 8, 3), 1.9, 8)
        for s in (-1, 1):
            k.lathe(RUBBER, (s * 29, y, 0), [(2.8, 0), (2.8, 4), (2.2, 4.4)], 10)
    for s in (1, -1):
        for z in ((44, 84) if s > 0 else (40, 80)):
            k.pipe(ZINC, [(0, s * 115, z), (0, s * 119, z), (0, s * 119, z - 6 * s)], 0.9, 6)
    k.plate(look(PAINT, (0.90, 0.36, 0.09), 0.45, 0.4), rounded_rect(92, 22, 1), 0.5, (0.9 + 0.4, 0, 72), Y, Z, 0.1)
    k.plate(look(PAINT, (0.90, 0.36, 0.09), 0.45, 0.4), rounded_rect(92, 22, 1), 0.5, (-1.3, 0, 72), Y, Z, 0.1)
    for s in (1, -1):
        k.label("works", (s * 1.6, 0, 72), 90, 12, Y * s, Z, rough=0.3)
    k.block((-6, -116, 0), (6, 116, 110))


def cone(k):
    c = look(PLASTIC, (0.95, 0.33, 0.07), 0.48, 0.1)
    k.box(RUBBER, (0, 0, 1.6), (36, 36, 3.2), 0.8, skip="-z")
    r = lambda z: 13.2 - 10.4 * z / 68
    k.lathe(c, (0, 0, 3.2), [(14.6, 0), (13.2, 1.4), (r(26), 26)], 24)
    k.lathe(look(PLASTIC, (0.93, 0.93, 0.92), 0.25, 0.1), (0, 0, 3.2), [(r(26), 26), (r(26) + 0.25, 26.2), (r(41) + 0.25, 40.8), (r(41), 41)], 24)
    k.lathe(c, (0, 0, 3.2), [(r(41), 41), (r(47), 47)], 24)
    k.lathe(look(PLASTIC, (0.93, 0.93, 0.92), 0.25, 0.1), (0, 0, 3.2), [(r(47), 47), (r(47) + 0.25, 47.2), (r(57) + 0.25, 56.8), (r(57), 57)], 24)
    k.lathe(c, (0, 0, 3.2), [(r(57), 57), (2.8, 68), (2.4, 69), (1.8, 69), (1.7, 60)], 24)
    k.block((-14, -14, 0), (14, 14, 72))


# ---------------------------------------------------------------- in the ground
def manhole(k):
    k.lathe(CEMENT, (0, 0, 0), [(46, 0), (45, 0.5), (39, 0.7)], 40)
    k.lathe(CAST, (0, 0, 0), [(39.4, 0), (39, 1.3), (34.4, 1.5), (34.0, 0.5), (33.0, 0.5), (32.8, 1.2), (0, 1.2)], 44)
    k.lathe(CAST, (0, 0, 1.2), [(21.2, 0), (21, 0.6), (20, 0.6), (19.8, 0)], 40)
    k.lathe(CAST, (0, 0, 1.2), [(32.4, 0), (32.2, 0.6), (31.2, 0.6), (31, 0)], 44)
    for r, n in ((4.6, 6), (9.2, 12), (13.8, 18), (17.6, 24)):
        for x, y in ring_points(r, n, 7 * r):
            k.lathe(CAST, (x, y, 1.2), [(1.35, 0), (1.05, 0.7), (0, 0.7)], 6, facet=True)
    k.lathe(CAST, (0, 0, 1.2), [(1.9, 0), (1.6, 0.7), (0, 0.7)], 6, facet=True)

    def place(way, r0):
        def put(x, y, h):
            a = -x / r0 * way + (math.pi / 2 if way > 0 else -math.pi / 2)
            r = r0 + (y if way > 0 else -y)
            return Vector((r * math.cos(a), r * math.sin(a), 1.2 + h))
        return put
    k.text(CAST, "CITY WATER SUPPLY", place(1, 23.2), 7.4, 0.55)
    k.text(CAST, "MADE IN N.Y.C.", place(-1, 28.6), 7.4, 0.55)
    for a in (0.0, math.pi):
        k.lathe(DARK, (26 * math.cos(a), 26 * math.sin(a), 1.2), [(1.8, 0), (1.8, 0.15), (0, 0.15)], 12)


def grate(w, l, step, thick, cross, tall=1.9):
    def make(k):
        """Steel bars over a dark drop; w along X, l along Y."""
        k.box(DARK, (0, 0, 0.15), (w - 3, l - 3, 0.3), 0, skip="-z", cell=300)
        for s in (1, -1):
            k.box(CAST, (s * (w / 2 - 2), 0, tall / 2 + 0.1), (4, l, tall + 0.2), 0.4, skip="-z")
            k.box(CAST, (0, s * (l / 2 - 2), tall / 2 + 0.1), (w - 8, 4, tall + 0.2), 0.4, skip="-z")
        n = int((l - 8) / step)
        for i in range(n):
            y = -l / 2 + 4 + (l - 8) * (i + 0.5) / n
            k.box(CAST, (0, y, tall / 2), (w - 8, thick, tall), 0.24, skip="-z", cell=400)
        for i in range(cross):
            k.box(CAST, (-w / 2 + w * (i + 1) / (cross + 1), 0, tall * 0.42), (1.6, l - 8, tall * 0.8), 0, skip="-z", cell=400)
        if l > 200:   # a sidewalk vent is several panels in one frame
            for i in range(1, round(l / 90)):
                k.box(CAST, (0, -l / 2 + l * i / round(l / 90), tall / 2 + 0.1), (w - 8, 3.4, tall + 0.2), 0.4, skip="-z")
    return make


def cellar(k):
    """Sidewalk cellar hatch: two leaves of tread plate in a steel frame."""
    plate, edge = look(IRON, (0.36, 0.36, 0.355), 0.46, 0.8), look(IRON, (0.27, 0.265, 0.26), 0.5, 0.8)
    w, l = 158, 186
    for s in (1, -1):
        k.box(edge, (s * (w / 2 - 3), 0, 1.3), (6, l, 2.6), 0.5, skip="-z")
        k.box(edge, (0, s * (l / 2 - 3), 1.3), (w - 12, 6, 2.6), 0.5, skip="-z")
        with k.at(s * 36.6, 0, 0, pitch=s * -0.5):
            k.box(plate, (0, 0, 1.6), (72, l - 13, 2.4), 0.4, skip="-z")
            nx, ny = 9, 21
            for i in range(nx):
                for j in range(ny):
                    x, y = -31.5 + 63 * i / (nx - 1), -82 + 164 * j / (ny - 1)
                    a = 45 if (i + j) % 2 else -45
                    u = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
                    v = Vector((-u.y, u.x, 0))
                    c = Vector((x, y, 2.8))
                    q = [c + u * 3.1, c + v * 0.95, c - u * 3.1, c - v * 0.95]
                    t = c + Z * 0.55
                    for p, r in zip(q, q[1:] + q[:1]):
                        m = (r - p).cross(t - p).normalized()
                        k.solid(plate, [p, r, t], [(m + Z).normalized()] * 3, [(p.x / 100, p.y / 100)] * 3, [(1.5,) * 4, (1.5,) * 4, (0,) * 4])
            for y in (-58, 0, 58):
                k.tube(edge, (s * 36, y - 9, 2.9), (s * 36, y + 9, 2.9), 1.5, sides=8)
            k.pipe(INOX_DK, rounded([(-s * 27, -8, 2.7), (-s * 27, -8, 4.8), (-s * 27, 8, 4.8), (-s * 27, 8, 2.7)], 1.6, 3), 0.8, 6)
    k.box(INOX_DK, (0, 40, 3.2), (15, 5, 0.8), 0.2)
    k.box(look(PAINT, (0.62, 0.50, 0.18), 0.3, 0.4), (0, 40, 4.6), (4.4, 5.4, 2.2), 0.5)
    k.label("clear", (-40, -70, 2.86 + 0.6), 26, 8.6, X, Y)


# ---------------------------------------------------------------- the subway
WELL = dict(x=86.0, y0=242.0, y1=-250.0, rise=17.0, run=27.0, steps=18)   # Blender coordinates; the stairs go down towards -Y


def subway(real):
    def make(k):
        """Stair opening 172 x 492, entered from Blender +Y (Unreal -Y). Real stairs need a hole in the ground; the flat one shows them through a shader."""
        w, y0, y1 = WELL["x"], WELL["y0"], WELL["y1"]
        # Granite kerb
        for s in (1, -1):
            for i in range(4):
                l = (y0 - y1 + 24) / 4
                k.box(GRANITE, (s * (w + 12), y1 - 24 + l * (i + 0.5), 8 if real else 8), (24, l - 0.6, 16), 1.2, skip="-z")
        k.box(GRANITE, (0, y1 - 12, 8), (w * 2 - 0.6, 24, 16), 1.2, skip="-z")
        k.box(GRANITE, (0, y0 + 9, 1.2), (w * 2 + 46, 18, 2.4), 0.6, skip="-z")
        k.box(look(PAINT, (0.90, 0.70, 0.12), 0.6, 0.6), (0, y0 + 13, 2.45), (w * 2 - 6, 6, 0.5), 0.1, skip="-z")

        def rail(a, b, n, bars):
            """Posts with ball caps, three rails and square bars between them."""
            a, b = Vector(a), Vector(b)
            for i in range(n + 1):
                p = a.lerp(b, i / n)
                k.box(SUBWAY, p + Z * 62, (6.4, 6.4, 92), 0.7, skip="-z")
                k.box(SUBWAY, p + Z * 18.5, (10, 10, 5), 0.8, skip="-z")
                k.box(SUBWAY, p + Z * 109, (8.4, 8.4, 2.4), 0.6)
                k.lathe(SUBWAY, p + Z * 110, [(2.6, 0), (2.0, 1.4), (3.6, 3.4), (4.4, 6), (3.6, 8.8), (0, 10.4)], 12)
            for z, t in ((100, 4.4), (91, 2.6), (26, 3.4)):
                k.box(SUBWAY, (a + b) / 2 + Z * z, tuple(abs(c) + (t if abs(c) < 1 else -5) for c in (b - a).xy) + (t,), 0.5, cell=130)
            count = max(2, round((b - a).length / bars))
            for i in range(count):
                p = a.lerp(b, (i + 0.5) / count)
                k.box(SUBWAY, p + Z * 58.5, (1.9, 1.9, 64), 0, cell=99, skip="-z+z")
        for s in (1, -1):
            rail((s * (w + 12), y1 - 12, 0), (s * (w + 12), y0 - 14, 0), 4, 13.4)
        rail((-(w + 12), y1 - 12, 0), (w + 12, y1 - 12, 0), 2, 13.4)
        # Lamp posts at the mouth
        for s in (1, -1):
            c = Vector((s * (w + 12), y0 + 2, 0))
            k.box(SUBWAY, c + Z * 18, (24, 24, 36), 1.6, skip="-z")
            k.box(SUBWAY, c + Z * 37.5, (20, 20, 4), 1.2)
            k.box(SUBWAY, c + Z * 120, (13, 13, 164), 1.4)
            for z in (60, 176):
                k.box(SUBWAY, c + Z * z, (16, 16, 3.4), 0.8)
            k.box(SUBWAY, c + Z * 203, (18, 18, 4), 1.2)
            k.lathe(SUBWAY, c + Z * 205, [(6, 0), (4, 3), (3.4, 14), (5, 16), (9, 18), (9.6, 20), (9, 21)], 18)
            globe = [(18.5 * math.sin(math.radians(a)), 22 + 15 - 18.5 * math.cos(math.radians(a))) for a in range(30, 181, 10)]
            k.bulb(c + Z * 205, globe[:7], (0.10, 0.85, 0.42), 3.0, 48)
            k.bulb(c + Z * 205, globe[6:], (1.0, 0.94, 0.80), 6.0, 48)
            k.lathe(SUBWAY, c + Z * 205, [(18.7, 36.2), (19.2, 36.6), (19.2, 37.8), (18.7, 38.2)], 48)
            k.box(SUBWAY, (s * (w + 12), y0 - 7, 91), (3, 14, 2.6), 0.3)
        # Sign over the mouth and on the sides
        k.box(look(PAINT, (0.05, 0.053, 0.058), 0.34, 0.2), (0, y0 + 2, 224), (w * 2 - 4, 8, 44), 0.8, cell=99)
        for s in (1, -1):
            k.box(SUBWAY, (s * (w - 4), y0 + 2, 191), (3, 3, 26), 0.4)
            k.box(SUBWAY, (s * (w + 1), y0 + 2, 224), (14, 3, 3), 0.4)
            k.label("subway", (0, y0 + 2 + s * 4.06, 224), w * 2 - 8, 38.6, -X * s, Z, light=3.2, rough=0.25)
            k.box(look(PAINT, (0.05, 0.053, 0.058), 0.34, 0.2), (s * (w + 12), -60, 82), (8, 152, 34), 0.6, cell=99)     # thicker than the post behind it, or the post cuts the word in two
            for t in (1, -1):
                k.label("subway_side", (s * (w + 12) + t * 4.06, -60, 82), 148, 32.5, Y * t, Z, rough=0.3)
        for s in (1, -1):
            for y in (y1, -80, 80):
                k.block((s * (w + 12) - 7, y1 - 24, 0), (s * (w + 12) + 7, y0 + 14, 112))
                break
        k.block((-w - 12, y1 - 24, 0), (w + 12, y1, 112))
        if not real:
            u = [(-w, y1), (w, y1), (w, y0), (-w, y0)]
            k.face("St_Stairwell", [(x, y, 1.6) for x, y in u], [Z] * 4, [(x / 100, y / 100) for x, y in u], [(FAR,) * 4] * 4, (0.5, 0), (1, 1, 1))
            return
        # The stairs themselves, a tiled shaft and the start of the passage
        tile = look(PLASTIC, (0.84, 0.84, 0.80), 0.18, 0.2)
        rise, run, n = WELL["rise"], WELL["run"], WELL["steps"]
        for i in range(n):
            z, y = -rise * (i + 1), y0 - run * i
            k.box(CEMENT, (0, y - run / 2 - 0.5, z - 2), (w * 2, run + 1, 4), 0, skip="-z-x+x-y")
            k.box(CEMENT, (0, y - 0.5, z + rise / 2 - 2), (w * 2, 1, rise), 0, skip="+y-x+x-z+z")
            k.box(look(IRON, (0.30, 0.30, 0.30), 0.5, 0.8), (0, y - run + 2, z + 0.15), (w * 2 - 4, 4.4, 0.7), 0.2, skip="-z")
            k.box(look(PAINT, (0.90, 0.70, 0.12), 0.6, 0.7), (0, y - run + 6.5, z + 0.1), (w * 2 - 4, 3, 0.5), 0.1, skip="-z")
        floor, end = -rise * n, y0 - run * n
        back = y1 - 260
        k.box(CEMENT, (0, (end + back) / 2, floor - 2), (w * 2, end - back, 4), 0, skip="-z")
        for s in (1, -1):
            for y_a, y_b, z_a, z_b in ((y0, y1, floor - 10, 0), (y1, back, floor - 10, -46)):
                k.box(tile, (s * (w + 4), (y_a + y_b) / 2, (z_a + z_b) / 2), (8, y_a - y_b, z_b - z_a), 0, cell=60, skip="+x-z" if s > 0 else "-x-z")
            k.box(look(PLASTIC, (0.05, 0.42, 0.42), 0.18, 0.2), (s * (w - 0.1), (y0 + back) / 2 - 90, floor + 150), (0.6, y0 - back - 180, 12), 0)
            k.pipe(INOX, [(s * (w - 7), y0 - 10, 80 - 0), (s * (w - 7), y0 - 14, 78), (s * (w - 7), end, floor + 92), (s * (w - 7), end - 40, floor + 92)], 2.2, 8)
        k.box(tile, (0, y0 + 4, floor / 2), (w * 2, 8, -floor), 0, cell=60, skip="+y-z")
        k.box(CEMENT, (0, (y1 + back) / 2, -40), (w * 2 + 16, y1 - back, 12), 0)
        k.box(GRANITE, (0, y1 - 3, -28), (w * 2, 6, 40), 0.5)
        k.box(tile, (0, back - 4, floor / 2 - 20), (w * 2 + 16, 8, -floor + 40), 0, cell=60, skip="-y-z")
        for y in (y1 - 70, y1 - 180):
            k.box(INOX, (0, y, -48), (124, 18, 5), 0.6)
            k.lamp((0, y, -50.8), (118, 13), COOL, -9, right=X, up=-Y)
        k.box(look(PAINT, (0.05, 0.053, 0.058), 0.34, 0.2), (0, back + 3, floor + 205), (150, 5, 36), 0.5)
        k.label("subway", (0, back + 5.6, floor + 205), 146, 33.7, -X, Z, light=-2.0)
        k.hulls.append([(-w, y0, 0), (w, y0, 0), (-w, end, floor), (w, end, floor), (-w, y0, -20), (w, y0, -20), (-w, end, floor - 20), (w, end, floor - 20)])
        k.block((-w, back, floor - 20), (w, end, floor))
        for s in (1, -1):
            k.block((s * (w + 5) - 5, back, floor), (s * (w + 5) + 5, y0, 0))
        k.block((-w, back - 10, floor), (w, back, 0))
        k.block((-w, y0, floor), (w, y0 + 10, 0))
        k.block((-w, back, -46), (w, y1, -34))
    return make


# ---------------------------------------------------------------- bus shelter
def shelter_frame():
    return dict(l=430.0, d=150.0, h=246.0)


def shelter(k):
    """Glass and steel bus shelter, open to the roadway. The panes are a mesh of their own (BusShelter_Glass)."""
    f = shelter_frame()
    l, d, h = f["l"], f["d"], f["h"]
    steel = look(PAINT, (0.27, 0.285, 0.30), 0.34, 0.22)
    bx = -d / 2 + 6
    for y in (-l / 2 + 8, -l / 6, l / 6, l / 2 - 8):
        k.box(steel, (bx, y, h / 2), (8, 8, h), 0.7, skip="-z")
        k.box(steel, (bx, y, 1.4), (17, 17, 2.8), 0.5, skip="-z")
        for sx in (-1, 1):
            for sy in (-1, 1):
                k.bolt(INOX_DK, (bx + sx * 6.4, y + sy * 6.4, 2.8), Z, 1.0, 1.2)
        k.plate(steel, [(0, 0), (d + 1, 10), (d + 1, 15), (0, 16)], 5, (bx - 4, y, h - 6), X, Z, 0.5)   # cantilevered ribs
    for z in (26, h - 24):
        k.box(steel, (bx, 0, z), (5, l - 16, 5), 0.5, cell=150)
    # Roof: a thin wing with a lit soffit
    with k.at(4, 0, h + 13, pitch=-3.6):
        k.plate(steel, rounded_rect(d + 34, l + 26, 9), 7, (6, 0, 0), X, Y, 1.4)
        k.box(INOX, (6 + (d + 34) / 2 + 0.2, 0, 0), (1.4, l + 6, 4.4), 0.4, cell=150)
        for y in (-l / 3, 0, l / 3):
            k.box(INOX_DK, (10, y, -4.1), (d - 30, 13, 1.4), 0.4)
            k.lamp((10, y, -4.95), (d - 36, 8.5), COOL, 13, right=X, up=-Y)
        for y in (-128, -44, 44, 128):
            k.box(BLACK, (0, y, 4.4), (112, 74, 2.4), 0.4)
            k.label("solar", (0, y, 5.7), 71, 108, Y, -X, rough=0.10)
    # Route name along the front edge, arrivals below it
    k.box(BLACK, (d / 2 + 4, 0, h + 4), (6, 176, 24), 0.8, cell=99)
    for s in (1, -1):
        k.label("arrivals", (d / 2 + 4 + s * 3.06, 0, h + 4), 170, 20, Y * s, Z, light=-5, rough=0.15, crop=(0, 0.34, 1, 1))
    # Advertising case across one end
    y = -l / 2 + 16
    k.box(steel, (0, y, 122), (132, 20, 206), 1.6, cell=120)
    k.box(steel, (0, y, 9), (110, 14, 18), 0.8, skip="-z")
    for s in (1, -1):
        k.box(INOX, (0, y + s * 10.2, 122), (124, 1.2, 190), 0.4, cell=200)
        k.label("ad", (0, y + s * 10.9, 122), 118, 177, -X * s, Z, light=1, rough=0.12, slot="St_AdA" if s > 0 else "St_AdB")
    # Bench with arm rests
    for i in range(5):
        k.box(OAK, (bx + 20 + 8.4 * i, 34, 45), (7.4, 236, 3.6), 0.6, cell=130)
    for y in (-70, 34, 138):
        k.box(steel, (bx + 36, y, 41.4), (44, 5, 3.6), 0.5)
        k.box(steel, (bx + 36, y, 20), (5, 5, 40), 0.5, skip="-z")
        k.box(steel, (bx + 36, y, 1), (26, 12, 2), 0.4, skip="-z")
    for y in (-18, 86):
        k.pipe(INOX, rounded([(bx + 18, y, 46), (bx + 18, y, 66), (bx + 52, y, 66), (bx + 52, y, 46)], 6, 4), 1.4, 8)
    # Map case on the back wall, stop sign on a post
    k.box(steel, (bx + 4, l / 2 - 78, 142), (4, 74, 104), 0.7)
    k.label("map", (bx + 6.1, l / 2 - 78, 142), 66, 97, Y, Z, light=2.2, rough=0.10)
    p = Vector((d / 2 + 14, l / 2 + 6, 0))
    k.tube(steel, p, p + Z * 300, 3.4, sides=12)
    k.lathe(steel, p, [(9, 0), (9, 2), (5, 3), (3.4, 9)], 14)
    k.lathe(steel, p + Z * 300, [(3.4, 0), (2.4, 2), (0, 3)], 12)
    k.plate(steel, rounded_rect(46, 92, 3), 8.6, p + Z * 252, X, Z, 0.8)
    for s in (1, -1):
        k.label("bus_stop", p + Z * 252 + Y * s * 4.36, 43, 87, -X * s, Z, rough=0.3)
    k.box(steel, (32, l / 2 - 8, 130), (4, 5, 196), 0.6, cell=120)   # frame of the end pane
    k.box(steel, (32, l / 2 - 8, 16), (4, 5, 32), 0.4, skip="-z")
    k.box(steel, (32, l / 2 - 8, 1), (12, 14, 2), 0.4, skip="-z")
    for z in (33, 227):
        k.box(steel, (-18, l / 2 - 8, z), (100, 4, 4), 0.5)
    k.block((-d / 2, -l / 2, 0), (-d / 2 + 13, l / 2, h))
    k.block((-66, -l / 2 + 4, 0), (66, -l / 2 + 28, 226))
    k.block((bx + 16, -86, 0), (bx + 58, 154, 47))
    k.block((-84, -l / 2 - 13, h + 4), (100, l / 2 + 13, h + 22))


def shelter_glass(k):
    f = shelter_frame()
    l, d, h = f["l"], f["d"], f["h"]
    bx = -d / 2 + 6

    def pane(c, size):
        c, s = Vector(c), Vector(size) / 2
        for i, a in enumerate((X, Y, Z)):
            for g in (1, -1):
                u, v = {0: (Y * g, Z), 1: (-X * g, Z), 2: (X * g, Y)}[i]
                q = [c + a * g * s[i] + u * p * abs(u.dot(s)) + v * t * abs(v.dot(s)) for p, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                k.face("St_Glass", q, [a * g] * 4, [(p.dot(u) / 100, p.dot(v) / 100) for p in q], [(FAR,) * 4] * 4, (0.05, 0), (1, 1, 1))
    for y0, y1 in ((-l / 2 + 12.4, -l / 6 - 4.4), (-l / 6 + 4.4, l / 6 - 4.4), (l / 6 + 4.4, l / 2 - 12.4)):
        pane((bx, (y0 + y1) / 2, (29 + h - 27) / 2), (1.2, y1 - y0, h - 56))
    pane((-18, l / 2 - 8, 130), (96, 1.2, 190))


# ---------------------------------------------------------------- bikes
def wheel(k, at, r=33.0, spokes=5, fine=False):
    at = Vector(at)
    n, spokes = (64, 14) if fine else (20, spokes)
    circle = lambda q: [at + Vector((q * math.cos(2 * math.pi * i / n), 0, q * math.sin(2 * math.pi * i / n))) for i in range(n)]
    k.pipe(RUBBER, circle(r - 2.2), 2.3, 10 if fine else 4, closed=True)
    k.pipe(INOX_DK, circle(r - 5.0), 1.0, 6 if fine else 3, closed=True)
    k.lathe(BLACK, at - Y * 5, [(2, 0), (3.6, 2.6), (3.6, 7.4), (2, 10)], 18 if fine else 6, Y)
    for i in range(spokes * 2):
        a = math.pi * i / spokes
        d = Vector((math.cos(a), 0, math.sin(a)))
        s = 3.4 if i % 2 else -3.4
        k.tube(INOX, at + d * 3.6 + Y * s, at + d * (r - 5), 0.22, sides=3, caps="none")


def fender(k, at, r, a0, a1, lk, wide=6.4, fine=False):
    n = 40 if fine else 9
    at = Vector(at)
    for i in range(n):
        t = [math.radians(a0 + (a1 - a0) * (i + j) / n) for j in (0, 1)]
        d = [Vector((math.cos(a), 0, math.sin(a))) for a in t]
        for sgn, rr in ((1, r + 0.5), (-1, r)):
            q = [at + d[0] * rr - Y * wide / 2, at + d[0] * rr + Y * wide / 2, at + d[1] * rr + Y * wide / 2, at + d[1] * rr - Y * wide / 2]
            m = [d[0] * sgn, d[0] * sgn, d[1] * sgn, d[1] * sgn]
            want = (q[1] - q[0]).cross(q[2] - q[0]).dot(d[0]) * sgn > 0
            if not want:
                q, m = q[::-1], m[::-1]
            k.solid(lk, q, m, [(p.x / 100, p.y / 100) for p in q], [(0.2, FAR, FAR, FAR)] * 4)


def bike(k, turn=0.0, lean=0.0, fine=False):
    """A sturdy share bike, front wheel at +X; origin on the ground between the wheels. fine = rounder, for its own poster."""
    sides = lambda n: n * 3 if fine else n
    rear, front = Vector((-54, 0, 33)), Vector((56, 0, 33))
    crank, seat, head, neck = Vector((-10, 0, 30)), Vector((-25, 0, 66)), Vector((38, 0, 88)), Vector((41, 0, 74))
    with k.at(roll=lean):
        wheel(k, rear, fine=fine)
        fender(k, rear, 36.5, 20, 200, BIKE, fine=fine)
        k.pipe(BIKE, rounded([neck, (24, 0, 50), (4, 0, 35), crank], 26, sides(3)), 4.0, sides(7))                     # low main tube with the battery in it
        k.pipe(BIKE, [crank, seat], 2.6, sides(6), caps=False)
        k.tube(BIKE, crank + X * -2, rear + Y * 6 + X * 4, 1.4, sides=sides(4), caps="none")
        k.tube(BIKE, crank + X * -2, rear - Y * 6 + X * 4, 1.4, sides=sides(4), caps="none")
        for s in (1, -1):
            k.tube(BIKE, seat - Z * 4, rear + Y * 6 * s + Z * 2, 1.1, sides=sides(4), caps="none")
            k.box(BLACK, rear + Y * 6 * s, (5, 1, 7), 0)
        k.plate(BIKE, rounded_rect(46, 11, 5.4), 2.2, (-32, -8.2, 32), X, Z, 0.7)                           # chain guard
        k.label("halvo", (-32, -9.35, 32), 21, 8.6, X, Z)
        k.tube(INOX, seat, seat + Vector((-6, 0, 20)), 1.5, sides=sides(6), caps="none")
        c = seat + Vector((-8, 0, 23))
        k.plate(RUBBER, [(-15, -8.5), (-8, -10), (0, -6), (15, -1.8), (17, 0), (15, 1.8), (0, 6), (-8, 10), (-15, 8.5), (-16.5, 0)], 5.5, c, X, Y, 1.8)
        k.box(BLACK, rear + Vector((-20, 0, 32)), (3, 7, 5), 0, pitch=-20)
        k.lamp(rear + Vector((-21.8, 0, 32)), (5, 2.6), REDL, -7, right=-Y)
        k.lathe(BLACK, crank - Y * 7, [(0, 0), (5.5, 0), (5.5, 3), (3, 4), (3, 12), (0, 12)], sides(8), Y)
        for s, a in ((1, 40), (-1, 220)):
            d = Vector((math.cos(math.radians(a)), 0, math.sin(math.radians(a))))
            k.tube(INOX, crank + Y * 8 * s, crank + Y * 9 * s + d * 16.5, 1.0, sides=sides(4), caps="none")
            k.box(RUBBER, crank + Y * 14.5 * s + d * 16.5, (9, 9.5, 2.2), 0)
        k.tube(BIKE, neck - Z * 3, head, 3.0, sides=sides(8))
        with k.at(neck.x, 0, 0, yaw=turn):   # everything that steers
            f = front - Vector((neck.x, 0, 0))
            wheel(k, f, fine=fine)
            fender(k, f, 36.5, -8, 150, BIKE, fine=fine)
            for s in (1, -1):
                k.pipe(INOX_DK, [(-1, 4.6 * s, 73), (4, 5.6 * s, 62), (f.x, 5.6 * s, 34)], [1.7, 1.7, 1.2], sides(5), caps=False)
            k.box(INOX_DK, (-1, 0, 73.5), (6, 12, 3), 0)
            k.tube(INOX, (-3, 0, 86), (-7, 0, 104), 1.6, sides=sides(6), caps="none")
            k.pipe(BLACK, rounded([(-19, -31, 107), (-10, -20, 108), (-7, 0, 104), (-10, 20, 108), (-19, 31, 107)], 9, sides(2)), 1.2, sides(5), caps=False)
            for s in (1, -1):
                k.tube(RUBBER, (-13.5, 24 * s, 107.6), (-20, 32, 107) if s > 0 else (-20, -32, 107), 1.8, sides=sides(6), caps="end")
                k.pipe(INOX_DK, [(-9, 21 * s, 107), (-9.5, 27 * s, 105), (-14, 33 * s, 104.4)], 0.55, sides(3), caps=False)
            k.box(BLACK, (-6, 0, 107.5), (7, 9, 4), 0.8)
            # Front carrier: an open tray with the brand on its nose
            k.box(BLACK, (17, 0, 82), (29, 27, 1.8), 0)
            for s in (1, -1):
                k.pipe(BLACK, rounded([(4, 13 * s, 83), (4, 13 * s, 95), (30, 13 * s, 93), (30, 13 * s, 83)], 4, sides(1)), 0.9, sides(4), caps=False)
            k.plate(BIKE, rounded_rect(27, 13, 2), 1.4, (31, 0, 88), Y, Z, 0.4)
            k.label("halvo", (31.8, 0, 88), 23, 9.5, Y, Z)
            k.box(BLACK, (32, 0, 78.5), (4, 8, 4.4), 0)
            k.lamp((34.1, 0, 78.5), (6, 2.8), COOL, -9)
            k.tube(BLACK, (4, 0, 74), (16, 0, 81), 1.2, sides=sides(4), caps="none")


def bike_dock(k):
    """Six docked bikes, nose to the sidewalk (-X), with a pay kiosk at one end."""
    pitch, n = 66.0, 6
    dock = look(PAINT, (0.25, 0.265, 0.28), 0.38, 0.3)
    l = pitch * n
    for i in range(3):
        k.box(ZINC_DK, (-64, -l / 2 + l / 3 * (i + 0.5), 1.4), (76, l / 3 - 1, 2.8), 0.5, skip="-z", cell=160)
    for i in range(n):
        y = -l / 2 + pitch * (i + 0.5)
        with k.at(-88, y, 2.8):   # dock post: a leaning wedge with a lit reader
            k.plate(dock, [(-17, 0), (12, 0), (6, 62), (-2, 78), (-12, 78), (-17, 60)], 17, (0, -16, 0), X, Z, 1.6)
            k.box(INOX_DK, (6, -8, 42), (10, 5, 9), 0.7)
            k.lamp((-2.6 + 5.4, -16, 72.4), (8.0, 1.8), (0.25, 1.0, 0.45), -7, right=Y, up=Vector((-0.45, 0, 0.9)))
            k.label("halvo", (-3, -24.56, 38), 15, 6.2, X, Z)
        turn = (3, -5, 2, 6, -3, 1)[i]
        with k.at(-19, y, 2.8, yaw=180):
            bike(k, turn, (0.6, -0.8, 0.3, 1.0, -0.4, 0.2)[i])
    with k.at(-78, -l / 2 - 38, 0):
        k.box(dock, (0, 0, 2), (54, 50, 4), 0.6, skip="-z")
        k.plate(dock, rounded_rect(40, 17, 5), 186, (0, 0, 97), Y, X, 1.0)
        k.label("bike_screen", (-8.56, 0, 134), 33, 54.7, -Y, Z, light=-2.6, rough=0.08)
        k.label("map", (8.56, 0, 122), 34, 51, Y, Z, light=2.0, rough=0.10)
        k.label("halvo", (-8.56, 0, 84), 30, 12.4, -Y, Z)
        k.tube(dock, (0, 0, 186), (0, 0, 268), 2.6, sides=10)
        with k.at(0, 0, 268, pitch=18):
            k.box(BLACK, (0, 0, 0), (44, 62, 2.4), 0.5)
            k.label("solar", (0, 0, 1.25), 58, 40, Y, -X, rough=0.10)
        k.block((-10, -22, 0), (10, 22, 190))
    k.block((-104, -l / 2, 0), (64, l / 2, 100))


# ---------------------------------------------------------------- steam
def steam_stack(k):
    """Orange and white chimney over a street steam leak; the mouth is at (0, 0, 312)."""
    orange, white = look(PLASTIC, (0.93, 0.32, 0.07), 0.44, 0.35), look(PLASTIC, (0.90, 0.89, 0.86), 0.40, 0.35)
    k.lathe(CAST, (0, 0, 0), [(48, 0), (47.4, 1.2), (30, 1.4)], 40)
    k.box(look(IRON, (0.24, 0.225, 0.21), 0.6, 0.8), (0, 0, 2.4), (92, 92, 1.6), 0.4)
    for i in range(4):
        a, b = (1, 1, -1, -1)[i], (1, -1, 1, -1)[i]
        k.box(CEMENT, (a * 35, b * 35, 9), (21, 21, 11.6), 1.6)
        k.box(ZINC_DK, (a * 35, b * 35, 15.4), (23, 6, 1.4), 0.3, yaw=45 * a * b)
        k.beam(orange, (a * 32, b * 32, 15), (a * 17, b * 17, 92), 5, 5, 0.7, "L")
        k.bolt(ZINC_DK, (a * 35, b * 35, 16.1), Z, 1.6, 2.6)
    k.lathe(orange, (0, 0, 3), [(37, 0), (37, 4), (27, 24), (25.4, 30)], 32)
    z, band_h, r = 33.0, 46.0, lambda z: 25.4 - 3.0 * (z - 33) / 276
    for i in range(6):
        a, b = z + i * band_h, z + (i + 1) * band_h
        k.lathe(white if i % 2 == 0 else orange, (0, 0, 0), [(r(a), a), (r(b), b)], 32)
    k.lathe(orange, (0, 0, 0), [(r(309), 309), (24.0, 309.6), (24.0, 314), (22.8, 315), (21.2, 315), (20.6, 300), (20.2, 236)], 32)
    k.lathe(DARK, (0, 0, 236), [(20.4, 0), (0, 0.01)], 32)
    for h in (92, 171, 250):
        k.lathe(ZINC_DK, (0, 0, h), [(r(h), 0), (r(h) + 0.7, 0.3), (r(h) + 0.7, 3.7), (r(h), 4)], 32)
        k.box(ZINC_DK, (r(h) + 2, 0, h + 2), (4, 3, 4), 0.3)
        k.bolt(ZINC_DK, (r(h) + 2, 1.5, h + 2), Y, 0.9, 1.4)
    k.block((-46, -46, 0), (46, 46, 30))
    k.block((-26, -26, 30), (26, 26, 314))


# ---------------------------------------------------------------- sidewalk furniture
GREENS = ((0.16, 0.30, 0.10), (0.22, 0.38, 0.12), (0.12, 0.24, 0.09), (0.30, 0.44, 0.16))


def planter(k):
    """Precast planter with a timber bench along each side; 320 long."""
    stone = look(CONCRETE, (0.66, 0.65, 0.63), 0.72, 0.4)
    out = [(x, y) for x, y in rounded_rect(74, 320, 30, 6)]
    inner = [(x, y) for x, y in rounded_rect(56, 302, 22, 6)]
    k.plate(look(CONCRETE, (0.30, 0.30, 0.30), 0.8, 0.2), [(x * 0.93, y * 0.985) for x, y in out], 8, (0, 0, 4), X, Y, 0.4)
    n = len(out)
    for (a, b), (c, d) in zip(zip(out, out[1:] + out[:1]), zip(inner, inner[1:] + inner[:1])):
        a, b, c, d = [Vector((*p, 0)) for p in (a, b, c, d)]
        m = (b - a).normalized().cross(Z)
        if (b - a).length < 0.01:
            continue
        run = math.atan2(a.y, a.x) * 1.5
        l = (b - a).length / 100
        for z0, z1, e in ((8, 36, (0, FAR)), (36, 60, (FAR, 0))):
            k.solid(stone, [a + Z * z0, b + Z * z0, b + Z * z1, a + Z * z1], [m] * 4, [(run, z0 / 100), (run + l, z0 / 100), (run + l, z1 / 100), (run, z1 / 100)], [(FAR, FAR, z - 8, 60 - z) for z in (z0, z0, z1, z1)])
        t = [(p.x / 100, p.y / 100) for p in (a, b, d, c)]
        k.solid(stone, [a + Z * 60, b + Z * 60, b * 0.985 + Z * 61, a * 0.985 + Z * 61], [m, m, Z, Z], t, [(0,) * 4] * 4)
        k.solid(stone, [a * 0.985 + Z * 61, b * 0.985 + Z * 61, d + Z * 61, c + Z * 61], [Z] * 4, t, [(0, FAR, FAR, FAR)] * 2 + [(4, 0, FAR, FAR)] * 2)
        k.solid(stone, [c + Z * 61, d + Z * 61, d + Z * 48, c + Z * 48], [-m] * 4, t, [(FAR,) * 4] * 4)
    k.plate(look(CONCRETE, (0.15, 0.11, 0.08), 0.95, 0), inner, 1, (0, 0, 51), X, Y, 0)
    g = k.rng
    for s in (1, -1):
        for i in range(4):
            k.box(OAK, (s * (41.5 + 8.4 * i), 0, 46.5), (7.4, 232, 4), 0.6, cell=120)
        for y in (-92, 0, 92):
            k.box(BLACK, (s * 53, y, 42.6), (34, 5, 3.6), 0.5)
            k.plate(BLACK, [(38, 0), (45, 0), (67, 39), (67, 42), (38, 42)] if s > 0 else [(-38, 0), (-45, 0), (-67, 39), (-67, 42), (-38, 42)], 1.6, (0, y, 0), X, Z, 0.2)
        k.lamp((s * 39.6, 0, 40.6), (226, 2), WARM, 9, right=Y * s)
    for i in range(16):
        y = -138 + 276 * i / 15
        k.leaves((g.uniform(-14, 14), y, 66 + g.uniform(-3, 5)), g.uniform(17, 24), 62, 9.5, GREENS, 0.8)
    for i in range(9):   # taller grasses and a few flowers
        x, y = g.uniform(-15, 15), -120 + 240 * i / 8 + g.uniform(-8, 8)
        for _ in range(20):
            a = g.uniform(0, 6.28)
            d = Vector((math.cos(a), math.sin(a), 0))
            p, q = Vector((x, y, 52)) + d * 2, Vector((x, y, 52)) + d * g.uniform(14, 34) + Z * g.uniform(36, 66)
            m = p.lerp(q, 0.6) + Z * 10
            w = Vector((-d.y, d.x, 0)) * 0.55
            c = g.choice(((0.45, 0.50, 0.20), (0.34, 0.44, 0.16), (0.58, 0.54, 0.28)))
            for tri in ((p - w, p + w, m + w * 0.8), (p - w, m + w * 0.8, m - w * 0.8), (m - w * 0.8, m + w * 0.8, q)):
                k.face("St_Leaf", list(tri), [(d + Z).normalized()] * 3, [(0.5, 0.2), (0.5, 0.4), (0.5, 0.9)], [(FAR,) * 4] * 3, (0.6, 0), c)
    for i in range(26):
        c = Vector((g.uniform(-20, 20), g.uniform(-138, 138), g.uniform(76, 90)))
        col = g.choice(((0.86, 0.24, 0.30), (0.93, 0.62, 0.16), (0.90, 0.88, 0.84), (0.62, 0.30, 0.66)))
        k.leaves(c, 2.6, 9, 4.6, (col,), 0.4, 0.0)
    k.block((-37, -160, 0), (37, 160, 61))
    k.block((-69, -116, 0), (69, 116, 48))


def cart(k):
    """Stainless halal cart with its umbrella. It sells to the sidewalk (-X) and shows its name to the road as well."""
    l, w = 236, 96
    body = look(STEEL, (0.70, 0.70, 0.69), 0.30, 0.5)
    red, yellow = look(PLASTIC, (0.76, 0.08, 0.08), 0.62, 0.1), look(PLASTIC, (0.97, 0.76, 0.12), 0.62, 0.1)
    # Wheels, chassis, hitch
    for s in (1, -1):
        c = Vector((s * 41, 34, 25))
        k.lathe(RUBBER, c - X * 5.5, [(16, 0), (23, 0), (25, 2), (25, 9), (23, 11), (16, 11)], 26, X)
        k.lathe(CHROME, c - X * 5, [(0, 0), (6, 0), (16.4, 3), (16.4, 7), (6, 10), (4, 11.4), (0, 11.6)], 20, X)
        k.box(body, c + Vector((0, 0, 28)), (15, 62, 1.6), 0.5)
        k.tube(ZINC_DK, (s * 34, -88, 12), (s * 34, -88, 32), 1.8, sides=8)
        k.lathe(RUBBER, (s * 34 - 2.5, -88, 7), [(0, 0), (7, 0), (7, 5), (0, 5)], 16, X)
    k.box(ZINC_DK, (0, 0, 31), (w - 14, l - 12, 6), 0.6, cell=120)
    k.pipe(ZINC_DK, [(0, l / 2 - 10, 31), (0, l / 2 + 26, 31), (0, l / 2 + 34, 36)], 2.6, 8)
    k.lathe(ZINC_DK, (0, l / 2 + 34, 34), [(4, 0), (4, 4), (2.6, 6.6), (0, 7)], 12)
    # Body: seamed panels, doors, a rail round the counter
    k.box(body, (0, 0, 67), (w, l, 66), 1.4, cell=60)
    for y in (-78, 0, 78):
        for s in (1, -1):
            k.box(body, (s * w / 2, y, 65), (1.6, 72, 56), 0.6, cell=80)
            if s < 0:
                k.pipe(CHROME, rounded([(-w / 2 - 0.6, y + 22, 78), (-w / 2 - 4, y + 22, 78), (-w / 2 - 4, y + 22, 64), (-w / 2 - 0.6, y + 22, 64)], 1.6, 3), 0.8, 6)
            elif y == 0:
                for j in range(4):
                    k.box(DARK, (w / 2 + 0.85, y, 38.6 + 1.0 * j), (0.3, 50, 0.5), 0)
    k.box(INOX, (-6, 0, 101.4), (w + 26, l + 6, 3), 0.8, cell=80)
    k.box(INOX, (-w / 2 - 13, 0, 92), (1.6, l, 14), 0.4, cell=120)
    k.pipe(CHROME, rounded([(-w / 2 - 14, -l / 2 + 4, 88), (-w / 2 - 22, -l / 2 + 4, 88), (-w / 2 - 22, l / 2 - 4, 88), (-w / 2 - 14, l / 2 - 4, 88)], 4, 3), 1.3, 8)
    # Griddle under a glassed hood with food on it, condiments, a drinks chest
    k.box(INOX_DK, (6, 44, 107), (66, 116, 8), 0.8, cell=80)
    k.box(look(IRON, (0.10, 0.095, 0.09), 0.38, 0.2), (6, 66, 111.3), (54, 64, 1.0), 0.2)
    g = k.rng
    for tray, (y, cols) in enumerate(((20, ((0.88, 0.70, 0.24), (0.93, 0.80, 0.40))), (2, ((0.45, 0.60, 0.22), (0.70, 0.80, 0.42))))):
        k.box(INOX, (6, y, 111), (52, 15.6, 2), 0.3)
        for _ in range(46):
            k.box(look(PLASTIC, g.choice(cols), 0.6, 0), (6 + g.uniform(-22, 22), y + g.uniform(-5.6, 5.6), 112.6 + g.uniform(0, 1.6)), (g.uniform(2, 5), g.uniform(1.4, 3), g.uniform(1, 2.4)), 0, g.uniform(0, 360), g.uniform(-25, 25), skip="-z")
    for _ in range(80):
        k.box(look(PLASTIC, g.choice(((0.50, 0.26, 0.11), (0.62, 0.36, 0.16), (0.38, 0.18, 0.08))), 0.42, 0), (6 + g.uniform(-22, 18), 66 + g.uniform(-24, 26), 113.0 + g.uniform(0, 2.2)), (g.uniform(3, 7), g.uniform(2, 4.4), g.uniform(1.4, 3)), 0.3,
              g.uniform(0, 360), g.uniform(-25, 25), g.uniform(-25, 25), skip="-z")
    for i in range(3):
        k.lathe(look(PLASTIC, ((0.85, 0.12, 0.08), (0.95, 0.93, 0.88), (0.20, 0.42, 0.14))[i], 0.35, 0), (-46, -20 - 9 * i, 103), [(3.4, 0), (3.6, 1), (3.6, 14), (2.6, 16.6), (1.2, 18), (0.5, 22), (0, 22)], 14)
    for i in range(2):
        k.lathe(CHROME, (-46, -50 - 11 * i, 103), [(4.4, 0), (4.4, 12), (4.8, 12.4), (4.8, 13.6), (3, 15), (0, 15.4)], 14)
    k.box(INOX, (-47, -86, 109), (15, 26, 13), 0.7)
    k.box(look(PLASTIC, (0.95, 0.95, 0.93), 0.7, 0), (-48, -86, 116.4), (9, 21, 3), 0.8)
    for i in range(4):
        for j in range(2):
            for t in range(2):
                k.lathe(look(PAINT, ((0.80, 0.08, 0.08), (0.08, 0.30, 0.66), (0.95, 0.52, 0.08), (0.12, 0.50, 0.24))[(i + t) % 4], 0.22, 0), (18 + 7 * j, -104 + 8 * i, 103 + 12.2 * t), [(0, 0), (2.4, 0), (3.2, 1), (3.2, 10.8), (2.6, 11.8), (2.6, 12), (0, 11.6)], 12)
    # Posts, hood, lit canopy with the name on all sides
    for y in (-l / 2 + 5, l / 2 - 5):
        for x in (w / 2 - 6, -w / 2 + 2):
            k.box(INOX, (x, y, 152), (4, 4, 100), 0.5, skip="-z", cell=110)
    k.box(body, (w / 2 - 5, 0, 118), (2, l - 14, 30), 0.4, cell=90)
    for y in (-l / 4, l / 4):
        k.box(INOX, (w / 2 - 6, y, 176), (3, l / 2 - 14, 3), 0.4)
    k.box(body, (-4, 0, 204), (w + 26, l + 14, 5), 0.9, cell=90)
    k.box(body, (-4, 0, 213), (w + 20, l + 8, 15), 0.9, cell=90)
    for s in (1, -1):
        k.box(red, (-4 + s * (w / 2 + 11.6), 0, 216), (2.4, l + 10, 25), 0.6, cell=130)
        k.label("cart", (-4 + s * (w / 2 + 12.95), 0, 216), 150, 23, Y * s, Z, light=5, rough=0.25)
        k.box(red, (-4, s * (l / 2 + 5.4), 216), (w + 20, 2.4, 25), 0.6, cell=130)
        k.label("cart", (-4, s * (l / 2 + 6.75), 216), 108, 23, -X * s, Z, light=5, rough=0.25, crop=(0.0, 0, 0.625, 1))
        for t in (1, -1):
            k.label("prices", (-4 + s * (w / 2 + 12.95), t * 96, 216), 34, 23, Y * s, Z, light=5, rough=0.25, crop=(0, 0.30, 1, 0.75))
    for x in (-34, 14):
        k.lamp((x, 0, 201.2), (5, l - 20), WARM, 26, right=X, up=-Y)
    k.box(BLACK, (-w / 2 - 6, 30, 180), (3, 150, 43), 0.6, cell=160)
    k.label("menu", (-w / 2 - 7.6, 30, 180), 147, 41, -Y, Z, light=9, rough=0.12, crop=(0, 0.02, 1, 0.98))
    k.label("menu", (-w / 2 - 0.95, 0, 65), 152, 44.6, -Y, Z, rough=0.2)
    k.label("prices", (-w / 2 - 0.95, -97, 65), 34, 51, -Y, Z, rough=0.2)
    k.label("menu", (w / 2 + 0.95, 0, 66), 160, 47, Y, Z, rough=0.2)
    k.label("prices", (w / 2 + 0.95, 98, 66), 32, 48, Y, Z, rough=0.2)
    # Exhaust, gas bottles, a cool box
    k.tube(ZINC, (30, 84, 220), (30, 84, 246), 6, sides=14, caps="none")
    k.lathe(ZINC, (30, 84, 244), [(6, 0), (11, 3), (9, 8), (0, 11)], 14)
    for i in range(2):
        c = Vector((-14 + 32 * i, -l / 2 - 18, 24))
        k.lathe(look(PAINT, (0.86, 0.86, 0.84), 0.40, 0.6), c, [(0, 0), (12, 0), (14.6, 3), (15, 8), (15, 30), (13.4, 36), (8, 40), (4, 41), (4, 45), (0, 45)], 20)
        k.lathe(ZINC_DK, c + Z * 40, [(9.4, 0), (9.4, 9), (8.6, 9), (8.6, 0)], 14, arc=(20, 300))
        k.lathe(look(PAINT, (0.1, 0.3, 0.6), 0.4, 0), c + Z * 45, [(2.6, 0), (2.6, 2.4), (0, 2.6)], 8)
    k.box(ZINC_DK, (2, -l / 2 - 18, 22), (72, 34, 3), 0.4)
    cable(k, (2, -l / 2 - 18, 68), (8, -l / 2 + 2, 60), 9, 0.8, look(PLASTIC, (0.75, 0.12, 0.08), 0.5, 0))
    # Umbrella: eight sagging panels, red and yellow, a scalloped valance
    base, top, rad = Vector((-22, 8, 218)), 316.0, 150.0
    k.tube(ZINC, base, (base.x, base.y, top + 4), 2.2, sides=10)
    k.lathe(yellow, (base.x, base.y, top + 2), [(5, 0), (3.6, 2.4), (2, 7), (0, 8)], 12)
    ribs, rows = 8, 5
    for i in range(ribs):
        a0, a1 = 2 * math.pi * i / ribs + 0.2, 2 * math.pi * (i + 1) / ribs + 0.2
        lk = red if i % 2 else yellow
        cols = 5

        def at(u, t):
            a = a0 + (a1 - a0) * u
            r = rad * t * (1 - 0.055 * math.sin(math.pi * u) * t)
            return Vector((base.x + r * math.cos(a), base.y + r * math.sin(a), top - 52 * t ** 1.5 - 5.5 * math.sin(math.pi * u) * t))
        for c in range(cols):
            for j in range(rows):
                q = [at(c / cols, j / rows), at(c / cols, (j + 1) / rows), at((c + 1) / cols, (j + 1) / rows), at((c + 1) / cols, j / rows)]
                if j == 0:
                    q = q[:3]
                m = [Vector((0, 0, 0))] * len(q)
                f = (q[1] - q[0]).cross(q[2] - q[0]).normalized()
                k.solid(lk, q, [f] * len(q), [(p.x / 100, p.y / 100) for p in q], [(FAR,) * 4] * len(q))
                k.solid(lk, [p - Z * 0.4 for p in q[::-1]], [-f] * len(q), [(p.x / 100, p.y / 100) for p in q[::-1]], [(FAR,) * 4] * len(q))
            p, q = at(c / cols, 1), at((c + 1) / cols, 1)
            dp, dq = [17 - 5 * abs(math.cos(math.pi * v * 2.5)) for v in (c / cols, (c + 1) / cols)]
            f = (p + q) / 2 - base
            f = Vector((f.x, f.y, 0)).normalized()
            other = yellow if i % 2 else red
            k.solid(other, [p, p - Z * dp, q - Z * dq, q], [f] * 4, [(0, 0), (0, 0.15), (0.2, 0.15), (0.2, 0)], [(FAR,) * 4] * 4) if (p - Z * dp - p).cross(q - p).dot(f) > 0 else \
                k.solid(other, [q, q - Z * dq, p - Z * dp, p], [f] * 4, [(0, 0), (0, 0.15), (0.2, 0.15), (0.2, 0)], [(FAR,) * 4] * 4)
            k.solid(other, [q - f * 0.3, q - Z * dq - f * 0.3, p - Z * dp - f * 0.3, p - f * 0.3], [-f] * 4, [(0, 0), (0, 0.15), (0.2, 0.15), (0.2, 0)], [(FAR,) * 4] * 4) if (Z * -dq).cross(p - q).dot(-f) > 0 else \
                k.solid(other, [p - f * 0.3, p - Z * dp - f * 0.3, q - Z * dq - f * 0.3, q - f * 0.3], [-f] * 4, [(0, 0), (0, 0.15), (0.2, 0.15), (0.2, 0)], [(FAR,) * 4] * 4)
        p = at(0, 0.98) - Z * 1.6
        k.tube(ZINC, (base.x, base.y, top - 3), p, 0.6, sides=5)
        k.tube(ZINC, (base.x, base.y, top - 44), at(0, 0.5) - Z * 2, 0.6, sides=5)
    k.block((-w / 2 - 20, -l / 2 - 34, 0), (w / 2, l / 2 + 6, 104))
    k.block((-62, -124, 202), (56, 124, 228))


def kiosk(k):
    """Newsstand: a lit steel box selling to the sidewalk (-X), with two poster cases towards the road."""
    w, l, h = 184.0, 372.0, 262.0
    shell = look(PAINT, (0.125, 0.14, 0.155), 0.32, 0.25)
    inside = look(PLASTIC, (0.80, 0.79, 0.76), 0.5, 0.1)
    k.box(CEMENT, (0, 0, 4), (w + 10, l + 10, 8), 0.8, skip="-z", cell=130)
    k.box(shell, (w / 2 - 4, 0, h / 2 + 6), (8, l, h - 12), 0.9, skip="-z", cell=90)           # back
    for s in (1, -1):
        k.box(shell, (0, s * (l / 2 - 4), h / 2 + 6), (w, 8, h - 12), 0.9, skip="-z", cell=90)
        k.box(INOX, (-w / 2 + 1, s * (l / 2 - 5), h / 2 + 6), (3, 11, h - 12), 0.5, cell=140)
    k.box(inside, (w / 2 - 9, 0, 130), (1, l - 18, 236), 0, cell=120)
    for s in (1, -1):
        k.box(inside, (0, s * (l / 2 - 9), 130), (w - 8, 1, 236), 0, cell=120)
    # Roof with a deep front eave
    k.plate(shell, [(-w / 2 - 66, 0), (w / 2 + 8, 0), (w / 2 + 8, 20), (-w / 2 - 66, 12)], l + 22, (0, 0, h - 4), X, Z, 1.2)
    k.box(INOX, (-w / 2 - 66.4, 0, h + 2), (1.2, l + 18, 5), 0.3, cell=150)
    for x in (-w / 2 - 34, -30, 40):
        k.lamp((x, 0, h - 4.3), (9, l - 30), (1.0, 0.95, 0.86), 24, right=X, up=-Y)
    k.box(BLACK, (-w / 2 - 2, 0, h - 20), (10, l - 4, 32), 0.8, cell=130)
    k.label("fascia", (-w / 2 - 7.1, 0, h - 20), l - 16, 29, -Y, Z, light=7, rough=0.2)
    k.box(BLACK, (-w / 2 - 67.6, 0, h + 3), (3, 236, 14), 0.5, cell=130)
    k.label("ticker", (-w / 2 - 69.2, 0, h + 3), 230, 11.5, -Y, Z, light=-6, rough=0.15)
    # Counter, magazine racks under it, shelves behind
    k.box(shell, (-w / 2 + 14, 0, 50), (30, l - 18, 84), 0.8, skip="-z", cell=130)
    k.box(INOX, (-w / 2 + 10, 0, 94), (52, l - 16, 4), 0.8, cell=130)
    for i in range(3):
        y = -l / 2 + 65 + 121 * i
        with k.at(-w / 2 - 4.5, y, 51, pitch=7):
            k.box(BLACK, (0, 0, 0), (3, 116, 78), 0.5)
            k.label("mags", (-1.7, 0, 0), 112, 74, -Y, Z, rough=0.16, crop=((0, 0.02, 1, 0.90), (0, 0.24, 1, 1.0), (0.0, 0.0, 1.0, 0.88))[i])
            for z in (-37, -18.5, 0, 18.5):
                k.box(INOX, (-2.2, 0, z - 0.4), (1.2, 115, 2.0), 0.2)
    k.label("snacks", (w / 2 - 9.8, 62, 158), 226, 122, -Y, Z, light=5, rough=0.35)
    k.label("mags", (w / 2 - 9.9, -92, 158), 74, 122, -Y, Z, light=5, rough=0.35, crop=(0, 0, 0.5, 1))
    for z in (116, 138, 158.5, 178.5, 199):
        k.box(INOX, (w / 2 - 18, 62, z), (16, 226, 1.2), 0.2, cell=240)
    k.box(BLACK, (w / 2 - 34, -146, 106), (48, 62, 196), 0.8)
    k.label("drinks", (w / 2 - 58.2, -146, 112), 54, 172, -Y, Z, light=9, rough=0.08)
    k.box(INOX, (w / 2 - 59.4, -116.5, 112), (2, 2, 60), 0.3)
    g = k.rng
    for i in range(15):   # open boxes of sweets on the counter, stepped up towards the back
        for j in range(2):
            y, tall = -152 + 16.4 * i, 5.5 + 5 * j + g.uniform(-0.6, 0.8)
            x = -w / 2 - 4 + 14 * j
            u, row = g.uniform(0.02, 0.80), g.randrange(6)
            v0 = 1 - (row + 0.86) / 6
            k.box(look(PLASTIC, g.choice(((0.60, 0.12, 0.10), (0.75, 0.60, 0.15), (0.12, 0.28, 0.50), (0.18, 0.42, 0.25), (0.80, 0.79, 0.75), (0.42, 0.22, 0.42))), 0.4, 0), (x, y, 96 + tall / 2), (12.5, 15, tall), 0.3, skip="-z")
            k.label("snacks", (x - 6.32, y, 96 + tall * 0.5), 14, tall * 0.86, -Y, Z, rough=0.3, crop=(u, v0 + 0.02, u + 0.16, v0 + 0.13))
            for t in range(5):
                k.box(look(PLASTIC, g.choice(((0.75, 0.10, 0.10), (0.90, 0.66, 0.10), (0.10, 0.32, 0.60), (0.22, 0.52, 0.22), (0.88, 0.87, 0.82), (0.36, 0.20, 0.12))), 0.24, 0), (x + g.uniform(-1.5, 1.5), y - 5.6 + 2.8 * t, 96 + tall + 0.6), (9.5, 2.3, 2.6), 0.3, g.uniform(-6, 6), g.uniform(-9, 9), skip="-z")
    for i in range(3):   # stacks of newspapers
        with k.at(-w / 2 + 2, 107 + 24 * i, 96, yaw=g.uniform(-5, 5)):
            for j in range(4):
                k.box(look(PLASTIC, (0.80, 0.78, 0.72), 0.8, 0), (g.uniform(-0.6, 0.6), g.uniform(-0.6, 0.6), 1.5 + 2.6 * j), (28, 21, 2.5), 0.3, skip="-z")
            k.label("news%d" % i, (0, 0, 10.75), 20.6, 27.4, -Y, X, rough=0.6)
    # Roll shutter box, side posters, two poster cases towards the road
    k.lathe(INOX_DK, (-w / 2 + 20, -l / 2 + 10, h - 24), [(0, 0), (11, 0), (11, l - 20), (0, l - 20)], 20, Y)
    for s in (1, -1):
        k.box(INOX, (0, s * (l / 2 + 1), 138), (130, 3, 188), 0.6, cell=200)
        k.label("ad", (0, s * (l / 2 + 2.7), 138), 118, 177, -X * s, Z, light=1, rough=0.12, slot="St_AdC" if s > 0 else "St_AdA")
        k.box(INOX, (w / 2 + 1, s * 92, 138), (3, 130, 188), 0.6, cell=200)
        k.label("ad", (w / 2 + 2.7, s * 92, 138), 118, 177, Y, Z, light=1, rough=0.12, slot="St_AdB" if s > 0 else "St_AdC")
    for i in range(6):
        k.box(DARK, (w / 2 + 0.2, 0, 24 + 4 * i), (0.6, 30, 1.6), 0)
    k.box(ZINC, (30, 90, h + 27), (74, 60, 28), 1.0)
    k.lathe(ZINC_DK, (30, 90, h + 41), [(20, 0), (20, 2), (17, 2.6), (0, 2.6)], 20)
    k.block((-w / 2 - 6, -l / 2, 0), (w / 2, l / 2, 96))
    k.block((w / 2 - 62, -l / 2, 96), (w / 2, l / 2, h))
    for s in (1, -1):
        k.block((-w / 2, s * (l / 2 - 4) - 5, 96), (w / 2, s * (l / 2 - 4) + 5, h))
    k.block((-w / 2 - 66, -l / 2 - 11, h - 4), (w / 2 + 8, l / 2 + 11, h + 16))


def shed(k):
    """5 m of sidewalk shed: pipe legs, steel beams, plywood deck and the green parapet. Modules meet end to end along Y."""
    d, h, l = 230.0, 288.0, 500.0
    pipe = look(GALV, (0.55, 0.56, 0.56), 0.55, 0.5)
    for s in (1, -1):
        for y in (-125, 125):
            x = s * d / 2
            k.box(PLY, (x, y, 2.2), (30, 30, 4.4), 0.5, skip="-z")
            k.box(ZINC_DK, (x, y, 5), (16, 16, 1.2), 0.2)
            k.tube(ZINC_DK, (x, y, 5), (x, y, 42), 2.4, sides=10)
            k.lathe(ZINC_DK, (x, y, 34), [(2.4, 0), (6, 0.6), (6, 2.4), (2.4, 3)], 8)
            k.tube(pipe, (x, y, 38), (x, y, h - 14), 3.6, sides=14)
            k.box(ZINC_DK, (x, y, h - 13), (17, 17, 1.4), 0.2)
            for z in (74, h - 40):   # couplers
                k.lathe(ZINC_DK, (x, y, z - 4), [(3.6, 0), (4.8, 0.4), (4.8, 7.6), (3.6, 8)], 12)
                k.bolt(ZINC_DK, (x + s * -4.4, y, z), X * -s, 1.0, 2.6)
        x = s * (d / 2 + (4.6 if s > 0 else -4.6))
        for (a, za), (b, zb) in (((-248, h - 8), (-125, 172)), ((-125, 74), (125, h - 40)), ((-125, h - 40), (125, 74)), ((125, 172), (248, h - 8))):
            if s < 0 or abs(a) == 248 or abs(b) == 248:   # the road side stays open in the middle; knee braces carry the beam to the next module
                k.tube(pipe, (x, a, za), (x, b, zb), 2.1, sides=8, caps="none")
        k.tube(pipe, (s * d / 2 - s * 4.4, -250, h - 40), (s * d / 2 - s * 4.4, 250, h - 40), 2.1, sides=8, caps="none")
        k.beam(SHED, (s * d / 2, -250, h), (s * d / 2, 250, h), 13, 24, 1.3)
    for y in (-125, 125):
        k.beam(SHED, (-d / 2 - 14, y, h + 18), (d / 2 + 14, y, h + 18), 10, 12, 1.0)
    for i in range(10):   # timber joists
        y = -225 + 50 * i
        if abs(abs(y) - 125) > 8:
            k.box(PLY, (0, y, h + 19), (d + 26, 5, 14), 0.4, cell=140)
    for i in range(4):
        k.box(PLY, (0, -187.5 + 125 * i, h + 27.4), (d + 34, 124.4, 2.6), 0.2, cell=130)
    # Parapet: framed plywood in the city's green, a sign on each side
    for s in (1, -1):
        x = s * (d / 2 + 17)
        for i in range(4):
            k.box(SHED, (x, -187.5 + 125 * i, h + 78), (2.4, 124.2, 112), 0.3, cell=62)
            k.box(SHED, (x - s * 4, -245 + 125 * i, h + 74), (5, 7, 106), 0.4)
        for z in (h + 24, h + 131):
            k.box(SHED, (x + s * 2.6, 0, z), (3.4, 500, 9), 0.4, cell=125)
        k.label("no_bills", (x + s * 1.35, -186, h + 86), 88, 19.7, Y * s, Z, rough=0.6)
        k.label("no_bills", (x + s * 1.35, 190, h + 86), 88, 19.7, Y * s, Z, rough=0.6)
        for i in range(3):
            k.plate(PLY, rounded_rect(64, 92, 0.5), 0.8, (x + s * 1.9, -62 + 66 * i, h + 78), Y * s, Z, 0)
            k.label("poster%d" % ((i + (s < 0)) % 3), (x + s * 2.4, -62 + 66 * i, h + 78), 60, 90, Y * s, Z, rough=0.55)
        k.box(SHED, (s * (d / 2 + 15), 0, h + 13), (3, 500, 30), 0.4, cell=125)
    # Netting posts, a permit on the inner leg, tube lights on conduit
    k.plate(PLY, rounded_rect(44, 62, 0.5), 1.2, (-d / 2 + 5, -125, 156), Y, Z, 0.1)
    k.label("permit", (-d / 2 + 5.7, -125, 156), 38, 57, Y, Z, rough=0.4)
    k.plate(PLY, rounded_rect(50, 38, 0.5), 1.2, (d / 2 + 5, 125, 150), Y, Z, 0.1)
    k.label("hard_hat", (d / 2 + 5.7, 125, 150), 46, 33, Y, Z, rough=0.4)
    k.pipe(ZINC, [(0, -250, h + 10), (0, 250, h + 10)], 1.0, 6)
    for y in (-187, -62, 62, 187):
        k.box(SOFT, (0, y, h + 6), (15, 66, 5), 0.8)
        k.lamp((0, y, h + 3.4), (11, 60), COOL, 26, right=X, up=-Y)
        for a in range(5):
            k.tube(ZINC, (-7, y - 28 + 14 * a, h + 2), (7, y - 28 + 14 * a, h + 2), 0.35, sides=4, caps="none")
        k.box(SOFT, (0, y + 40, h + 9), (8, 8, 6), 0.8)
    for s in (1, -1):
        for y in (-125, 125):
            k.block((s * d / 2 - 6, y - 6, 0), (s * d / 2 + 6, y + 6, h - 12))
        k.block((s * (d / 2 + 17) - 5, -250, h - 14), (s * (d / 2 + 17) + 5, 250, h + 136))
    k.block((-d / 2 - 17, -250, h - 6), (d / 2 + 17, 250, h + 29))


# ---------------------------------------------------------------- roofs
def rooftop_ac(k):
    """Packaged air handler, 340 x 220 x 196, on a steel curb."""
    skin, dark = look(PAINT, (0.71, 0.71, 0.68), 0.44, 0.45), look(PAINT, (0.42, 0.43, 0.43), 0.5, 0.45)
    w, l, h = 204.0, 330.0, 160.0
    for s in (1, -1):
        k.beam(ZINC_DK, (s * 84, -l / 2 - 14, 12), (s * 84, l / 2 + 14, 12), 14, 20, 1.4)
    for y in (-120, 0, 120):
        k.beam(ZINC_DK, (-90, y, 24), (90, y, 24), 8, 6, 0.8)
    z = 28
    k.box(dark, (0, 0, z + 4), (w + 4, l + 4, 8), 0.8, cell=90)
    k.box(skin, (0, 0, z + 8 + h / 2), (w, l, h), 1.2, cell=60)
    k.box(skin, (0, 0, z + 9 + h), (w + 8, l + 8, 4), 1.0, cell=90)
    for s in (1, -1):   # access panels with seams, latches and screws
        x = s * (w / 2 + 0.6)
        for i, y in enumerate((-124, -42)):
            k.box(skin, (x, y, z + 84), (2.6, 76, 140), 0.8, cell=80)
            for dz in (-44, 44):
                k.box(BLACK, (x + s * 2.4, y + 31, z + 84 + dz), (2.4, 3, 12), 0.5)
            for a in (-34, 34):
                for b in (-66, 0, 66):
                    k.lathe(ZINC_DK, (x + s * 1.3, y + a, z + 84 + b), [(1.1, 0), (0.9, 0.5), (0, 0.7)], 6, X * s)
        # Condenser coil behind a louvred guard
        k.box(DARK, (x, 78, z + 84), (1.6, 142, 138), 0, cell=200)
        for i in range(26):
            k.box(dark, (x + s * 1.6, 78, z + 20 + 5.1 * i), (3.6, 140, 1.1), 0, pitch=s * 34, cell=400)
        for y in (7, 78, 149):
            k.box(skin, (x + s * 1.8, y, z + 84), (4.4, 4, 142), 0.5)
        for b in (14, 154):
            k.box(skin, (x + s * 1.8, 78, z + b), (4.4, 146, 4), 0.5, cell=160)
    top = z + 11 + h
    for y in (30, 116):   # fans under wire guards
        c = Vector((0, y, top))
        k.lathe(dark, c, [(46, 0), (43, 3), (42, 20), (43.4, 22), (43.4, 23), (41, 23), (40.6, 2)], 36)
        k.lathe(DARK, c + Z * 1, [(41, 0), (0, 0.01)], 24)
        k.lathe(BLACK, c + Z * 6, [(9, 0), (9, 9), (6, 11), (0, 11.4)], 16)
        for i in range(5):
            a = 72 * i + y
            with k.at(c.x, c.y, c.z + 12, yaw=a):
                k.plate(ZINC_DK, [(8, -5), (38, -11), (39, 5), (8, 4)], 0.8, (0, 0, 0), X, Vector((0, 0.86, 0.5)), 0)
        for r in (10, 17, 24, 31, 38):
            k.pipe(ZINC, [(c.x + r * math.cos(2 * math.pi * i / 24), c.y + r * math.sin(2 * math.pi * i / 24), c.z + 24 + 2.4 * (1 - (r / 42) ** 2)) for i in range(24)], 0.32, 3, closed=True)
        for i in range(8):
            a = math.pi / 4 * i
            d = Vector((math.cos(a), math.sin(a), 0))
            k.tube(ZINC, c + Z * 26.6, c + d * 43 + Z * 23.4, 0.42, sides=4, caps="none")
    k.box(skin, (0, -102, top + 24), (120, 96, 48), 1.2, cell=60)        # economiser hood
    k.plate(skin, [(-60, 0), (60, 0), (60, 4), (-60, 34)], 96, (0, -102, top + 48), X, Z, 0.8)
    for i in range(7):
        k.box(DARK, (60.4, -102, top + 9 + 5.6 * i), (0.6, 84, 2.6), 0, cell=200)
    # Electrics and pipework on the end
    k.box(dark, (-50, -l / 2 - 9, z + 92), (40, 16, 58), 1.0)
    k.box(INOX_DK, (-33, -l / 2 - 17.6, z + 92), (3, 2, 10), 0.4)
    k.label("high_volt", (-54, -l / 2 - 17.05, z + 104), 20, 15.4, X, Z)
    k.label("plate", (34, -l / 2 - 0.05, z + 130), 36, 24, X, Z)
    k.label("plate", (w / 2 + 1.95, -124, z + 134), 24, 16, Y, Z)
    k.pipe(ZINC, rounded([(-50, -l / 2 - 9, z + 63), (-50, -l / 2 - 9, 8), (-50, -l / 2 - 40, 8)], 9, 4), 2.2, 8)
    for i, (r, lk) in enumerate(((4.2, look(PLASTIC, (0.10, 0.10, 0.105), 0.8, 0.2)), (2.0, look(IRON, (0.62, 0.34, 0.20), 0.4, 0.5)))):
        x = 40 + 14 * i
        k.pipe(lk, rounded([(x, -l / 2 + 2, z + 60), (x, -l / 2 - 14, z + 60), (x, -l / 2 - 14, 7), (x, -l / 2 - 44, 7)], 9, 4), r, 10)
    k.block((-w / 2 - 4, -l / 2 - 16, 0), (w / 2 + 4, l / 2 + 4, top + 24))


def rooftop_ducts(k):
    """A run of galvanised duct on stands, a round riser and three kinds of roof vent; 560 x 260."""
    duct = look(GALV, (0.66, 0.67, 0.68), 0.42, 0.35)

    def run(a, b, w, h, seams):
        a, b = Vector(a), Vector(b)
        c, d = (a + b) / 2, b - a
        size = [abs(d.x) or w, abs(d.y) or w, abs(d.z) or h]
        if abs(d.z) > 1:
            size[1] = h
        k.box(duct, c, size, 0.6, cell=60)
        ax = max(range(3), key=lambda i: abs(d[i]))
        for i in range(seams + 1):
            p = a.lerp(b, i / seams)
            s = [w + 6, w + 6, h + 6]
            if ax == 2:
                s = [w + 6, h + 6, 3]
            s[ax] = 2.6
            k.box(ZINC_DK, p, s, 0.4)
    run((0, -270, 76), (0, 172, 76), 62, 46, 4)
    k.box(duct, (0, 200, 76), (62, 56, 46), 1.0)
    run((0, 200, 99), (0, 200, 168), 62, 56, 1)
    k.plate(duct, [(-31, 0), (31, 0), (31, 26), (12, 60), (-60, 60), (-60, 18), (-31, 18)], 56, (0, 200, 168), X, Z, 0.8)      # gooseneck
    for i in range(6):
        k.box(DARK, (-60.4, 200, 191 + 5.6 * i), (0.8, 50, 3), 0)
    run((31, -150, 76), (118, -150, 76), 44, 36, 1)
    k.box(duct, (140, -150, 76), (46, 46, 38), 1.0)
    run((140, -150, 57), (140, -150, 8), 46, 46, 1)
    k.box(ZINC_DK, (140, -150, 5), (74, 74, 10), 1.0, skip="-z")
    for y in (-240, -90, 60, 180):
        for s in (1, -1):
            k.box(ZINC_DK, (s * 38, y, 26), (4, 4, 52), 0.3, skip="-z")
            k.box(RUBBER, (s * 38, y, 2.4), (22, 14, 4.8), 0.6, skip="-z")
        k.box(ZINC_DK, (0, y, 51), (84, 5, 4), 0.4)
    k.label("plate", (31.1, -30, 78), 26, 17, Y, Z)
    # Round spiral duct
    pts = rounded([(-92, -262, 48), (-92, 120, 48), (-40, 200, 48)], 60, 7)
    k.pipe(duct, pts, 17, 20)
    for i in range(24):
        y = -256 + 15 * i
        k.lathe(ZINC, (-92, y, 48), [(17, 0), (17.7, 0.5), (17, 1)], 20, Y)
    for y in (-200, -40, 90):
        k.box(ZINC_DK, (-92, y, 15), (5, 5, 30), 0.3, skip="-z")
        k.box(RUBBER, (-92, y, 2), (26, 16, 4), 0.6, skip="-z")
        k.lathe(ZINC_DK, (-92, y - 1.5, 48), [(17.4, 0), (18, 0.3), (18, 2.7), (17.4, 3)], 20, Y)
    k.lathe(DARK, (-92, -262.1, 48), [(16.6, 0), (0, 0.01)], 20, -Y)
    # Mushroom exhausts, a whirling ventilator, soil pipe
    for x, y, s in ((96, 60, 1.0), (128, 172, 0.78)):
        k.box(ZINC_DK, (x, y, 12 * s), (64 * s, 64 * s, 24 * s), 0.8, skip="-z")
        k.lathe(duct, (x, y, 24 * s), [(26 * s, 0), (24 * s, 8 * s), (24 * s, 20 * s), (40 * s, 20.6 * s), (43 * s, 23 * s), (43 * s, 27 * s), (38 * s, 38 * s), (22 * s, 47 * s), (10 * s, 49 * s), (10 * s, 56 * s), (0, 57 * s)], 32)
    c = Vector((112, -36, 0))
    k.lathe(duct, c, [(22, 0), (20, 3), (14, 5), (14, 46), (15, 47)], 20)
    for i in range(20):
        a0 = 2 * math.pi * i / 20
        pts = []
        for j in range(6):
            t = j / 5
            r = 12 + 11 * math.sin(math.pi * (0.08 + 0.84 * t))
            pts.append(c + Vector((r * math.cos(a0 + t * 0.55), r * math.sin(a0 + t * 0.55), 48 + 32 * t)))
        for p, q in zip(pts, pts[1:]):
            m = (p + q) / 2 - c
            k.strip(ZINC, p, q, 4.6, 0.3, (Vector((m.x, m.y, 0)).normalized() + Vector((-m.y, m.x, 0)).normalized() * 0.5))
    k.lathe(duct, c + Z * 47, [(15, 0), (15, 1.4), (0, 1.5)], 20)
    k.lathe(duct, c + Z * 80, [(14, 0), (13, 2.4), (0, 4.4)], 20)
    k.lathe(CAST, (60, 232, 0), [(9, 0), (6, 5), (6, 74), (7, 74.4), (7, 79), (5, 79), (5, 60)], 16)
    k.block((-34, -272, 0), (34, 230, 100))
    k.block((-34, 170, 100), (34, 230, 228))
    k.block((-110, -262, 0), (-74, 160, 66))


def rooftop_tank(k):
    """The wooden water tank of old Manhattan roofs on its steel tower; about 9.8 m tall."""
    leg = look(PAINT, (0.24, 0.20, 0.175), 0.62, 0.9)
    base, r, tall = 420.0, 186.0, 366.0
    corners = [Vector((x * 128, y * 128, 0)) for x, y in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for c in corners:
        k.box(CEMENT, c + Z * 8, (52, 52, 16), 1.0, skip="-z")
        k.box(leg, c + Z * 17, (34, 34, 2), 0.3)
        bolts(k, ZINC_DK, c + Z * 18, 15, 4, Z, 1.6, 2.4, 45)
        k.beam(leg, c + Z * 18, c + Z * (base - 34), 20, 20, 1.5)
    for a, b in zip(corners, corners[1:] + corners[:1]):
        for z in (150, 292):
            k.beam(leg, a + Z * z, b + Z * z, 9, 9, 0.9, "L")
        for za, zb in ((24, 146), (156, 288), (298, base - 40)):
            for p, q in ((a, b), (b, a)):
                k.tube(leg, p + Z * za, q + Z * zb, 1.3, sides=6, caps="none")
        k.beam(leg, a * 1.12 + Z * (base - 23), b * 1.12 + Z * (base - 23), 14, 24, 1.4)
    for i in range(7):   # dunnage beams under the floor
        x = -156 + 52 * i
        half = math.sqrt(max(0, (r + 4) ** 2 - x * x))
        k.box(CEDAR, (x, 0, base - 5), (15, 2 * half, 13), 0.8, cell=100)
    k.lathe(CEDAR, (0, 0, base + 2), [(0, 0), (r - 2, 0)], 36)
    n = 46
    g = k.rng
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        w = 2 * math.pi * r / n
        t = g.uniform(0.78, 1.12)
        k.box(look(WOOD, tuple(v * t for v in CEDAR[1]), 0.86, 0.6), ((r - 2.5) * math.cos(a), (r - 2.5) * math.sin(a), base + tall / 2 - 2 + g.uniform(-1.5, 1.5)), (6, w - 0.5, tall + 4), 0.9, yaw=math.degrees(a), grain="z", skip="-x", cell=95)
    for i in range(11):   # hoops crowd together towards the bottom, where the water pushes hardest
        z = base + 12 + (tall - 30) * (i / 10) ** 1.35
        c = [((r + 1.4) * math.cos(2 * math.pi * j / 48), (r + 1.4) * math.sin(2 * math.pi * j / 48), z) for j in range(48)]
        k.pipe(ZINC_DK, c, 1.15, 5, closed=True)
        a = 0.6 + i * 0.5
        p = Vector(((r + 3) * math.cos(a), (r + 3) * math.sin(a), z))
        k.box(ZINC_DK, p, (5, 15, 5), 0.6, yaw=math.degrees(a))
    roof = look(PLASTIC, (0.17, 0.165, 0.16), 0.9, 0.2)
    top = base + tall
    for i in range(16):   # shingled cone, one flat gore at a time
        a0, a1 = 2 * math.pi * i / 16, 2 * math.pi * (i + 1) / 16
        rows = 5
        for j in range(rows):
            r0, r1 = (r + 14) * (1 - j / rows), (r + 14) * (1 - (j + 1.06) / rows)
            z0, z1 = top - 4 + 112 * j / rows + 1.6, top - 4 + 112 * min(1, (j + 1.06) / rows)
            r1 = max(r1, 0.0)
            q = [Vector((r0 * math.cos(a0), r0 * math.sin(a0), z0)), Vector((r0 * math.cos(a1), r0 * math.sin(a1), z0)), Vector((r1 * math.cos(a1), r1 * math.sin(a1), z1)), Vector((r1 * math.cos(a0), r1 * math.sin(a0), z1))]
            if r1 < 0.5:
                q = q[:3]
            m = (q[1] - q[0]).cross(q[2] - q[0]).normalized()
            k.solid(roof, q, [m] * len(q), [(p.x / 100, p.y / 100) for p in q], [(0, FAR, FAR, FAR)] * 2 + [(30, FAR, FAR, FAR)] * (len(q) - 2))
            d = Vector((math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0))
            k.solid(roof, [q[0] - Z * 1.8, q[1] - Z * 1.8, q[1], q[0]], [d] * 4, [(0, 0)] * 4, [(0,) * 4] * 4)
    k.lathe(roof, (0, 0, top - 5), [(r + 13.6, 0), (r - 8, 0.01)], 32)
    k.lathe(roof, (0, 0, top - 6), [(r + 13.6, 1), (r + 14, 1), (r + 14, 3)], 32)
    k.lathe(ZINC_DK, (0, 0, top + 104), [(16, 0), (9, 7), (9, 14), (14, 15), (12, 21), (0, 25)], 16)
    a = math.radians(38)
    with k.at((r + 14) * 0.55 * math.cos(a), (r + 14) * 0.55 * math.sin(a), top + 50, yaw=38, pitch=29):
        k.box(PLY, (0, 0, 3), (62, 62, 7), 0.8)
        k.box(ZINC_DK, (26, 0, 7.4), (4, 16, 1.6), 0.4)
    # Ladder with its cage, riser pipes in lagging
    for s in (1, -1):
        k.box(leg, (r + 20, s * 21, (top + 40) / 2 + 10), (1.6, 5, top + 20), 0.2, cell=110)
    for i in range(27):
        k.tube(leg, (r + 20, -21, 40 + 30 * i), (r + 20, 21, 40 + 30 * i), 1.1, sides=6, caps="none")
    for i in range(6):
        z = base + 12 + 68 * i
        k.pipe(leg, [(r + 20, -21, z)] + [(r + 22 + 40 * math.sin(math.pi * t / 8), -33 * math.cos(math.pi * t / 8), z) for t in range(1, 8)] + [(r + 20, 21, z)], 1.0, 5)
    for t in (2, 4, 6):
        k.strip(leg, (r + 22 + 40 * math.sin(math.pi * t / 8), -33 * math.cos(math.pi * t / 8), base + 8), (r + 22 + 40 * math.sin(math.pi * t / 8), -33 * math.cos(math.pi * t / 8), base + 356), 3, 0.5, (math.sin(math.pi * t / 8), -math.cos(math.pi * t / 8), 0))
    for z in (120, 260, 400, 560, 700):
        for s in (1, -1):
            k.box(leg, ((r + 20) / 2 + (90 if z > base else 62), s * 21, z), (r + 20 - (180 if z > base else 124), 2, 4), 0.2)
    lag = look(PLASTIC, (0.62, 0.63, 0.64), 0.42, 0.3)
    k.tube(lag, (22, -16, 0), (22, -16, base - 10), 11, sides=16, caps="none")
    k.tube(CAST, (-20, 18, 0), (-20, 18, base - 10), 6, sides=12, caps="none")
    for z in (60, 160, 260, 360):
        k.lathe(ZINC_DK, (22, -16, z), [(11, 0), (11.5, 0.2), (11.5, 2.4), (11, 2.6)], 16)
    for c in corners:
        k.block(c - Vector((14, 14, 0)), c + Vector((14, 14, base - 34)))
    q = r * 0.92
    k.block((-q, -q, base - 34), (q, q, top + 30))


def billboard(k):
    """Rooftop billboard, 1220 x 560 of picture facing +X, on a braced steel frame with a catwalk and floodlights."""
    steel = look(PAINT, (0.30, 0.31, 0.32), 0.52, 0.7)
    wide, tall, z0 = 1220.0, 560.0, 210.0
    k.box(look(PAINT, (0.16, 0.165, 0.17), 0.45, 0.4), (0, 0, z0 + tall / 2), (13, wide + 24, tall + 24), 1.2, cell=130)
    for s in (1, -1):
        k.box(INOX_DK, (7.4, 0, z0 + tall / 2 + s * (tall / 2 + 7)), (5, wide + 26, 10), 0.8, cell=200)
        k.box(INOX_DK, (7.4, s * (wide / 2 + 7), z0 + tall / 2), (5, 10, tall + 6), 0.8, cell=200)
    k.label("ad", (6.7, 0, z0 + tall / 2), wide + 4, tall + 4, Y, Z, light=1, rough=0.35, slot="St_AdWide")
    ys = [-540, -270, 0, 270, 540]
    for y in ys:
        k.beam(steel, (-20, y, 0), (-20, y, z0 + tall + 8), 20, 24, 1.6, up=X)
        k.box(steel, (-20, y, 1.5), (40, 40, 3), 0.4, skip="-z")
        k.beam(steel, (-300, y, 6), (-22, y, z0 + tall - 60), 12, 12, 1.0)
        k.beam(steel, (-300, y, 8), (-20, y, 8), 14, 14, 1.2)
        k.beam(steel, (-210, y, 14), (-22, y, z0 + 150), 9, 9, 0.9, "L")
        k.beam(steel, (-138, y, 330), (-22, y, 200), 9, 9, 0.9, "L")
        k.box(CEMENT, (-292, y, 14), (56, 62, 28), 1.0, skip="-z")
    for a, b in zip(ys, ys[1:]):
        for (za, zb) in ((30, z0 + 180), (z0 + 200, z0 + tall - 20)):
            k.tube(steel, (-32, a, za), (-32, b, zb), 1.6, sides=6, caps="none")
            k.tube(steel, (-32, b, za), (-32, a, zb), 1.6, sides=6, caps="none")
    for z in (120, z0 + 190, z0 + 380, z0 + tall):
        k.beam(steel, (-32, -560, z), (-32, 560, z), 9, 9, 0.9, "L")
    # Catwalk and lights
    k.box(look(GALV, (0.52, 0.53, 0.54), 0.5, 0.4), (62, 0, z0 - 26), (62, wide - 20, 3), 0.3, cell=140)
    for y in range(-590, 591, 118):
        k.beam(steel, (0, y, z0 - 33), (94, y, z0 - 33), 7, 9, 0.8)
        k.tube(steel, (92, y, z0 - 28), (92, y, z0 + 70), 1.7, sides=8)
    for z in (z0 + 22, z0 + 70):
        k.tube(steel, (92, -592, z), (92, 592, z), 1.7, sides=8)
    for y in (-488, -244, 0, 244, 488):
        k.pipe(steel, rounded([(92, y + 10, z0 - 30), (150, y + 10, z0 - 30), (176, y + 10, z0 - 6)], 16, 4), 2.6, 8)
        with k.at(178, y + 10, z0 + 4, pitch=-58):
            k.box(BLACK, (0, 0, 0), (26, 58, 11), 1.6)
            for i in range(6):
                k.box(BLACK, (-9 + 3.6 * i, 0, -8), (0.8, 52, 6), 0)
            k.lamp((0, 0, 5.62), (21, 52), COOL, 20, right=Y, up=-X)
    k.block((-34, -622, 0), (12, 622, z0 + tall + 14))
    k.block((-300, -560, 0), (-34, 560, 14))
    k.block((12, -610, z0 - 38), (96, 610, z0 - 24))


BUILD = {
    "Lamp": lamp, "MastArm": mast, "SignalHead": signal, "PedSignal": ped,
    "StreetSign": street_sign("street0", "street1"), "StreetSignB": street_sign("street2", "street3"), "StreetSignC": street_sign("street4", "street5"),
    "Hydrant": hydrant, "SubwayEntrance": subway(True), "SubwayEntranceFlat": subway(False), "BusShelter": shelter, "BusShelter_Glass": shelter_glass,
    "BikeDock": bike_dock, "SteamStack": steam_stack, "NewsRacks": news_racks, "ParkingMeter": meter, "Manhole": manhole, "StormGrate": grate(56, 92, 5.2, 2.0, 1),
    "VentGrate": grate(150, 360, 4.4, 1.0, 3), "CellarDoor": cellar, "Bollard": bollard, "PlanterBench": planter, "FoodCart": cart, "Kiosk": kiosk,
    "RooftopAC": rooftop_ac, "RooftopDucts": rooftop_ducts, "RooftopTank": rooftop_tank, "Billboard": billboard, "TrashBasket": basket, "Barrier": barrier,
    "Cone": cone, "Scaffold": shed,
}
HANGS = ("SignalHead",)


# ---------------------------------------------------------------- preview: the Unreal materials, near enough, in Blender nodes
class N:
    """Wraps a node socket so that shader maths reads like maths."""
    tree = None

    def __init__(self, s): self.s = s

    @staticmethod
    def math(op, *a, clamp=False):
        n = N.tree.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate(a):
            if isinstance(v, N): N.tree.links.new(v.s, n.inputs[i])
            else: n.inputs[i].default_value = v
        return N(n.outputs[0])

    def __add__(a, b): return N.math("ADD", a, b)
    def __sub__(a, b): return N.math("SUBTRACT", a, b)
    def __rsub__(a, b): return N.math("SUBTRACT", b, a)
    def __mul__(a, b): return N.math("MULTIPLY", a, b)
    def __truediv__(a, b): return N.math("DIVIDE", a, b)
    __radd__, __rmul__ = __add__, __mul__

    def step(a, lo, hi):
        """Smoothstep between lo and hi."""
        t = N.math("DIVIDE", a - lo, (hi - lo) if isinstance(hi, N) or isinstance(lo, N) else hi - lo, clamp=True)
        return t * t * (3 - 2 * t)

    def sat(a): return N.math("ADD", a, 0.0, clamp=True)

    def of(a, value): return N.math("COMPARE", a, float(value), 0.25)


def mix(a, b, t):
    n = N.tree.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    ins = {"Factor": t, "A": a, "B": b}
    for s in n.inputs:
        if s.type == ("RGBA" if s.name in "AB" else "VALUE") and s.name in ins and (s.name != "Factor" or s.identifier.startswith("Factor_Float")):
            v = ins[s.name]
            if isinstance(v, N): N.tree.links.new(v.s, s)
            else: s.default_value = (*v, 1) if s.name in "AB" else v
    return N(next(o for o in n.outputs if o.type == "RGBA"))


def times(c, f): return mix((0, 0, 0), c, f)


def preview_materials(mesh, slots, night):
    textures = os.path.join(OUT, "Textures")

    def image(name, vector=None, color=False, scale=1.0, cube=False):
        t = N.tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(name if os.path.isabs(name) else os.path.join(textures, name), check_existing=True)
        t.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        t.image.alpha_mode = "CHANNEL_PACKED"
        if vector is not None:
            m = N.tree.nodes.new("ShaderNodeMapping")
            m.inputs["Scale"].default_value = (scale, scale, scale)
            N.tree.links.new(vector, m.inputs[0])
            N.tree.links.new(m.outputs[0], t.inputs[0])
        s = N.tree.nodes.new("ShaderNodeSeparateColor")
        N.tree.links.new(t.outputs[0], s.inputs[0])
        return [N(o) for o in s.outputs[:3]] + [N(t.outputs[1]), N(t.outputs[0])]

    for slot in slots:
        m = bpy.data.materials.new(slot)
        m.use_nodes = True
        N.tree = tree = m.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        plug = lambda name, v: tree.links.new(v.s, shader.inputs[name])
        uv = []
        for i in range(4):
            u = tree.nodes.new("ShaderNodeUVMap")
            u.uv_map = "UV%d" % i
            s = tree.nodes.new("ShaderNodeSeparateXYZ")
            tree.links.new(u.outputs[0], s.inputs[0])
            uv.append((u.outputs[0], N(s.outputs[0]), N(s.outputs[1])))
        att = tree.nodes.new("ShaderNodeVertexColor")
        att.layer_name = "Paint"
        gam = tree.nodes.new("ShaderNodeGamma")
        gam.inputs[1].default_value = 2.2
        tree.links.new(att.outputs[0], gam.inputs[0])
        paint, ao = N(gam.outputs[0]), N(att.outputs[1])
        if slot == "St_Solid":
            f = N.math("FLOOR", uv[3][1] + 0.01)
            rough, wear = (uv[3][1] - f) / 0.95, uv[3][2]
            e = N.math("MINIMUM", N.math("MINIMUM", uv[1][1], uv[1][2]), N.math("MINIMUM", uv[2][1], uv[2][2]))
            g1, g2 = image("T_St_Grunge.png", uv[0][0], scale=0.5), image("T_St_Grunge.png", uv[0][0], scale=0.13)
            wood, brush, zinc, stone, _ = image("T_St_Grain.png", uv[0][0])
            edge = N.math("POWER", 2.0, e * -1.0 / (0.35 + 1.1 * g2[0]))
            k = wear * (0.75 * edge + 0.10 * g2[0].step(0.6, 1.0))
            chip = g1[1].step(1 - k, 1.05 - k) * f.of(PAINT)
            halo = g1[1].step(1 - k * 1.7, 1.0 - k) * f.of(PAINT)
            rust = mix((0.16, 0.055, 0.020), (0.055, 0.028, 0.017), g1[0])
            c = mix(paint, rust, halo * 0.45)
            c = mix(c, mix((0.20, 0.20, 0.20), rust, g1[0].step(0.30, 0.6)), chip)
            c = times(c, 1 - f.of(PAINT) * 0.4 * g1[2] * g2[0].step(0.5, 0.95) * wear)
            c = mix(c, times(paint, 0.80 + 0.35 * zinc), f.of(GALV))
            c = mix(c, times(paint, 0.92 + 0.14 * brush), f.of(STEEL))
            c = mix(c, mix(mix(times(paint, 0.8), rust, 0.55 * g1[0].step(0.5, 0.95)), (0.42, 0.41, 0.40), edge * wear * 0.8), f.of(IRON))
            c = mix(c, times(paint, 0.55 + 0.65 * stone), f.of(CONCRETE))
            c = mix(c, times(paint, 0.40 + 0.95 * wood), f.of(WOOD))
            dirt = (1.25 * (1 - ao) * (0.45 + 0.9 * g1[0]) + 0.14 * g2[0]).sat()
            c = mix(c, mix(times(c, 0.35), (0.045, 0.038, 0.031), 0.45), dirt * 0.8)
            plug("Base Color", c)
            metal = (f.of(GALV) * 0.75 + f.of(STEEL) + f.of(IRON) * 0.45 + chip * 0.4) * (1 - dirt * 0.7)
            plug("Metallic", metal)
            r = rough * (0.82 + 0.36 * g1[0]) + f.of(STEEL) * 0.22 * (brush - 0.5) + f.of(GALV) * 0.18 * (zinc - 0.5) + chip * 0.2
            plug("Roughness", (r + (0.92 - r) * (dirt * 0.8)).sat())
            relief = image("T_St_Relief.png", uv[0][0])
            bump = tree.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.35
            bump.inputs["Distance"].default_value = 0.25
            tree.links.new((f.of(WOOD) * wood + f.of(CONCRETE) * stone + f.of(PAINT) * -0.35 * chip + f.of(IRON) * 0.5 * stone).s, bump.inputs["Height"])
            tree.links.new(bump.outputs[0], shader.inputs["Normal"])
        elif slot.startswith("St_Ad") or slot == "St_Print":
            if slot == "St_Print":
                art = image("T_St_Print.png", uv[0][0], True)[4]
            else:
                path = os.path.join(textures, "T_%s.png" % slot.replace("St_", "St_"))
                art = image(path if os.path.exists(path) else "T_St_Print.png", uv[0][0], True)[4]
            n = tree.nodes.new("ShaderNodeMix")
            n.data_type, n.blend_type = "RGBA", "MULTIPLY"
            next(s for s in n.inputs if s.identifier == "Factor_Float").default_value = 1
            a, b = [s for s in n.inputs if s.type == "RGBA"]
            tree.links.new(art.s, a)
            tree.links.new(paint.s, b)
            c = N(next(o for o in n.outputs if o.type == "RGBA"))
            light = uv[3][2]
            glow = N.math("MAXIMUM", light, 0.0) * night * 0.35 + N.math("MAXIMUM", light * -1, 0.0) * 0.35
            if slot != "St_Print":
                glow = N.math("ADD", 0.0, 1.2 * night + 0.15)
            plug("Base Color", c)
            plug("Roughness", uv[3][1])
            plug("Emission Color", c)
            plug("Emission Strength", glow)
        elif slot == "St_Leaf":
            plug("Base Color", paint)
            shader.inputs["Roughness"].default_value = 0.55
        elif slot == "St_Glass":
            shader.inputs["Base Color"].default_value = (0.75, 0.85, 0.82, 1)
            shader.inputs["Roughness"].default_value = 0.04
            shader.inputs["Alpha"].default_value = 0.18
        elif slot.startswith("St_Signal"):
            on = slot == "St_SignalRed"
            tone = {"d": (1, 0.03, 0.01), "r": (1, 0.45, 0.02), "n": (0.02, 1, 0.45)}[slot[-1]]
            shader.inputs["Base Color"].default_value = tuple(0.12 * v + 0.01 for v in tone) + (1,)
            shader.inputs["Roughness"].default_value = 0.15
            shader.inputs["Emission Color"].default_value = (*tone, 1)
            shader.inputs["Emission Strength"].default_value = 6 if on else 0
        elif slot == "St_PedLens":
            hand = image("T_St_Lens.png", uv[0][0])
            shader.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1)
            shader.inputs["Emission Color"].default_value = (1, 0.3, 0.05, 1)
            plug("Emission Strength", hand[0] * 5)
        else:
            shader.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1)
        mesh.materials.append(m)


VIEWS = {   # azimuth (0 = seen from the roadway, +X), elevation, distance as a share of the size, height of the look-at point as a share
    "SignalHead": [(-32, 0, 1.6, 0.5), (12, -8, 1.5, 0.5)], "PedSignal": [(-35, 6, 1.7, 0.5), (-28, 2, 0.35, 0.88)], "Lamp": [(-60, 4, 1.65, 0.5), (-60, -14, 0.42, 0.95), (-30, 14, 0.24, 0.09)],
    "MastArm": [(-70, 3, 1.5, 0.5), (-125, 6, 0.32, 0.22)], "StreetSign": [(-60, -2, 1.55, 0.5), (-60, -4, 0.6, 0.82)], "SubwayEntrance": [(62, 26, 1.15, 0.75), (80, 48, 0.75, 0.6)],
    "SubwayEntranceFlat": [(60, 14, 1.35, 0.4)], "NewsRacks": [(150, 12, 1.4, 0.5)], "ParkingMeter": [(140, 8, 1.6, 0.5), (155, 14, 0.7, 0.75)],
    "FoodCart": [(148, 7, 1.35, 0.48), (35, 8, 1.35, 0.48), (165, 14, 0.62, 0.38)], "Kiosk": [(150, 6, 1.35, 0.5), (30, 9, 1.35, 0.5)], "BikeDock": [(35, 14, 1.25, 0.35), (150, 10, 0.72, 0.35)],
    "Manhole": [(-60, 55, 1.2, 0.5)], "StormGrate": [(-60, 45, 1.2, 0.5)], "VentGrate": [(-60, 35, 1.2, 0.5)], "CellarDoor": [(-60, 40, 1.3, 0.5)], "Scaffold": [(-38, 4, 1.4, 0.5), (-80, 0, 0.8, 0.36)],
    "Billboard": [(-32, 2, 1.25, 0.5), (150, 10, 1.25, 0.5)], "BusShelter": [(-40, 5, 1.4, 0.5), (38, 5, 1.4, 0.5)], "TrashBasket": [(-40, 22, 1.5, 0.5)], "Hydrant": [(-38, 14, 1.6, 0.5)],
    "PlanterBench": [(-38, 12, 1.4, 0.4)], "Barrier": [(-50, 10, 1.4, 0.5)], "Cone": [(-35, 12, 1.7, 0.5)], "Bollard": [(-35, 12, 1.7, 0.5)], "SteamStack": [(-35, 8, 1.6, 0.5)],
    "RooftopAC": [(-40, 14, 1.35, 0.45), (-65, 22, 0.9, 0.5)], "RooftopDucts": [(-40, 18, 1.3, 0.4)], "RooftopTank": [(-20, 6, 1.45, 0.5), (-10, 4, 0.7, 0.68)],
}


def light_scene(scene, ground, night):
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == "OPTIX"
        scene.cycles.device = "GPU"
    except Exception as why:
        print("HV on the processor:", why)
    scene.cycles.samples = 56
    scene.cycles.use_denoising = True
    world = scene.world = bpy.data.worlds.new("W")
    world.use_nodes = True
    back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    if night:
        back.inputs[0].default_value = (0.02, 0.03, 0.055, 1)
    else:
        sky = world.node_tree.nodes.new("ShaderNodeTexSky")
        sky.sun_disc = False
        sky.sun_elevation, sky.sun_rotation = math.radians(38), math.radians(40)
        world.node_tree.links.new(sky.outputs[0], back.inputs[0])
        back.inputs[1].default_value = 0.13
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sun.data.energy, sun.data.angle = 3.6, 0.01
        sun.data.color = (1, 0.93, 0.82)
        sun.rotation_euler = (math.radians(48), 0, math.radians(28))
        scene.collection.objects.link(sun)
    if ground is not None:
        bpy.ops.mesh.primitive_plane_add(size=6000, location=(0, 0, ground))
        g = bpy.data.materials.new("Ground")
        g.use_nodes = True
        s = next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        s.inputs["Base Color"].default_value = (0.20, 0.195, 0.19, 1)
        s.inputs["Roughness"].default_value = 0.85
        bpy.context.object.data.materials.append(g)


def shoot(scene, target, azimuth, elevation, away, path, size=(1100, 820), lens=50):
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.clip_end, cam.data.lens = 50000, lens
    a, e = math.radians(azimuth), math.radians(elevation)
    cam.location = Vector(target) + Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * away
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def build(name, options):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 0.01
    k = Kit(sum(map(ord, name)))
    BUILD[name](k)
    k.occlusion(ground=name not in HANGS and name != "SubwayEntrance")
    full = "SM_St_" + name
    mesh = k.mesh(full)
    ob = bpy.data.objects.new(full, mesh)
    scene.collection.objects.link(ob)
    preview_materials(mesh, k.slots, 1.0 if "night" in options else 0.0)
    made = [ob]
    for i, (lo, hi) in enumerate(k.boxes):   # UBX_ boxes become simple collision on import
        me = bpy.data.meshes.new("c")
        me.from_pydata([(x, y, z) for z in (lo.z, hi.z) for y in (lo.y, hi.y) for x in (lo.x, hi.x)], [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
        made.append(bpy.data.objects.new("UBX_%s_%02d" % (full, i), me))
    for i, hull in enumerate(k.hulls):
        me = bpy.data.meshes.new("c")
        me.from_pydata(hull, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        made.append(bpy.data.objects.new("UCX_%s_%02d" % (full, i), me))
    for o in made:
        if o is not ob:
            scene.collection.objects.link(o)
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, full + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", bake_anim=False,
                             mesh_smooth_type="OFF", colors_type="LINEAR", axis_forward="X", axis_up="Z", path_mode="STRIP")
    lo = Vector(min(v.co[i] for v in mesh.vertices) for i in range(3))
    hi = Vector(max(v.co[i] for v in mesh.vertices) for i in range(3))
    print("HV %s: %d triangles, %s to %s, slots %s, %d boxes" % (full, sum(len(p.vertices) - 2 for p in mesh.polygons), tuple(map(round, lo)), tuple(map(round, hi)), ", ".join(k.slots), len(made) - 1))
    if "fast" in options:
        return
    for o in made[1:]:
        bpy.data.objects.remove(o)
    if name == "BusShelter":
        g = Kit()
        shelter_glass(g)
        g.occlusion()
        me = g.mesh("glass")
        scene.collection.objects.link(bpy.data.objects.new("glass", me))
        preview_materials(me, g.slots, 0)
    light_scene(scene, None if name in HANGS or name == "SubwayEntrance" else 0, "night" in options)
    size = (hi - lo).length
    for i, (az, el, away, height) in enumerate(VIEWS.get(name, VIEWS.get(name[:-1], [(-35, 12, 1.25, 0.5)]))):
        target = (lo + hi) / 2
        target.z = lo.z + (hi.z - lo.z) * height
        shoot(scene, target, az, el, size * away * 1.12, os.path.join(OUT, "Preview", "%s_%d%s.png" % (name, i, "n" if "night" in options else "")), (1500, 1100) if "big" in options else (1100, 820))


if __name__ == "__main__":
    words = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    options = {w for w in words if w in ("fast", "big", "night", "ads")}
    if "ads" in options:
        exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "street_ads.py"), encoding="utf-8").read(), "street_ads.py", "exec"))
    else:
        for name in [w for w in words if w in BUILD] or list(BUILD):
            build(name, options)
