"""Builds what tells the APEX robots apart, plus mission props, as static meshes in SourceArt/Apex/Gear.

  blender.exe -b --python E:/RPG/Scripts/blender_build_apex_gear.py          (HV_ONLY=SM_Gear_Cannon builds just that one)

SM_Gear_* are modelled round the mannequin's rest pose (centimetres, it faces -Y, its left is +X); AEnemyCharacter
hangs each one on a bone. SM_Cage, SM_Relay and SM_Ring stand on z = 0. Slots: Gear_Dark, _Metal, _Hazard, _Glow, _Light.
"""
import math
import sys

from mathutils import Vector

sys.path.insert(0, "E:/RPG/Scripts")
from blender_meshkit import X, Y, Z, build_all

LOOK = {"Dark": ((0.02, 0.021, 0.025), 0.7, 0.4, 0), "Metal": ((0.2, 0.2, 0.21), 0.85, 0.32, 0), "Hazard": ((0.8, 0.3, 0.03), 0.3, 0.45, 0),
        "Glow": ((1.0, 0.1, 0.04), 0, 0.3, 8), "Light": ((0.2, 0.8, 1.0), 0, 0.3, 8)}


def arm(s):
    elbow, hand = Vector((s * 35.0, 1.9, 120.9)), Vector((s * 47.8, -15.7, 104.5))
    d = (hand - elbow).normalized()
    side = d.cross(Y).normalized() * (1 if s > 0 else -1)
    return elbow, hand, d, side, d.cross(side).normalized()


def cannon(k):
    """The gunner's right forearm is a gun: receiver, shrouded barrel, three coils and an ammo box."""
    e, h, d, side, up = arm(-1)
    k.tube("Dark", e + d * 1, h + d * 3, 8.6, 9.6, 20)
    k.tube("Metal", h + d * 1, h + d * 16, 10.6, 8.2, 8, False)
    k.tube("Dark", h + d * 16, h + d * 52, 4.6, 4.2, 16)
    for i in range(3):
        k.lathe("Glow", h + d * (22 + i * 8), [(4.4, 0), (6.6, 0), (6.6, 2.6), (4.4, 2.6)], 20, d)
        k.lathe("Metal", h + d * (25.4 + i * 8), [(4.4, 0), (7.4, 0), (7.4, 2.8), (4.4, 2.8)], 20, d)
    k.lathe("Metal", h + d * 48, [(3.2, 0), (7.2, 0), (6.4, 11), (3.2, 11)], 12, d, False)
    k.tube("Glow", h + d * 50, h + d * 58.4, 3.1, 3.1, 12)
    for a in (0, 120, 240):
        off = (side * math.cos(math.radians(a)) + up * math.sin(math.radians(a))) * 9.0
        k.tube("Metal", h + d * 6 + off, h + d * 46 + off * 0.8, 1.2, 1.2, 8)
    c = e + d * 14 + side * 11.5
    k.tube("Hazard", c - d * 9, c + d * 9, 6.4, 6.4, 6, False)
    k.tube("Dark", c - d * 10.2, c - d * 8.6, 4.6, 4.6, 6, False)


def scope(k):
    """Gunner head: one long optic over the right eye, range finder and a whip antenna."""
    k.tube("Dark", (-6, -4, 171), (-6, -19, 171), 5.0, 5.4, 18)
    k.lathe("Metal", (-6, -15.5, 171), [(4.8, 0), (6.4, 0), (6.4, 4.4), (4.8, 4.4)], 18, -Y)
    k.tube("Glow", (-6, -18.6, 171), (-6, -20.1, 171), 4.1, 4.1, 18)
    k.box("Dark", (5, -12.5, 175), (7, 7, 4), 0.8)
    k.box("Glow", (5, -16.2, 175), (4.4, 1, 1.6), 0.2)
    for s in (1, -1):
        k.tube("Metal", (s * 8.5, 1, 171), (s * 11.5, 1, 171), 5.6, 4.6, 14)
    k.tube("Metal", (10.5, 4, 173), (13, 12, 206), 0.9, 0.35, 6)
    k.tube("Glow", (13, 12, 206), (13.2, 12.5, 208.5), 1.1, 1.1, 8)


def drum(k):
    """Gunner back: ammo drum, cooling fins and a sensor mast."""
    k.tube("Hazard", (-13, 25, 131), (13, 25, 131), 13, 13, 10, False)
    for x in (-14, 14):
        k.tube("Dark", (x - 1.2, 25, 131), (x + 1.2, 25, 131), 14.4, 14.4, 20)
        k.tube("Glow", (x * 1.1 - 0.4, 25, 131), (x * 1.1 + 0.4, 25, 131), 4, 4, 12)
    k.box("Dark", (0, 15, 136), (22, 9, 34), 2)
    for i in range(4):
        k.box("Metal", (0, 21, 147 + i * 3.4), (24 - i * 2, 13, 1.5), 0.4)
    k.tube("Metal", (-9, 19, 150), (-12, 23, 186), 1.4, 1.0, 8)
    k.box("Dark", (-12, 23, 188), (9, 6, 5), 1, yaw=20)
    k.box("Glow", (-13, 19.6, 188), (5, 1, 2), 0.2, yaw=20)


def pauldron(k, s):
    """Heavy shoulder: three overlapping slabs, bolts, and a hazard edge."""
    c = Vector((s * 27, 2, 150))
    for i, (w, dep, h) in enumerate(((34, 38, 11), (30, 42, 11), (24, 36, 10))):
        k.box("Dark" if i == 1 else "Metal", c + Vector((s * (3 + i * 5.5), 0, 8 - i * 11)), (w, dep, h), 2.6, pitch=s * (16 + i * 17))
    k.box("Hazard", c + Vector((s * 5, 0, 15.5)), (24, 39.5, 2.6), 0.6, pitch=s * 16)
    for y in (-14, 0, 14):
        k.tube("Metal", c + Vector((s * 1, y, 14)), c + Vector((s * 8, y, 27)), 3.4, 0.4, 8, False)
    for y in (-19.4, 23.4):
        k.tube("Glow", c + Vector((s * 6, y - 2, 3)), c + Vector((s * 6, y - 1, 3)), 3.4, 3.4, 12)


def furnace(k):
    """Heavy torso: thick chest slab with a furnace grille in front and exhaust stacks behind."""
    k.box("Metal", (0, -17, 137), (46, 13, 27), 4)
    k.box("Dark", (0, -22.5, 134), (27, 6, 19), 2)
    k.box("Glow", (0, -25, 134), (22, 2, 14), 0.5)
    for i in range(5):
        k.box("Dark", (-9 + i * 4.5, -26.4, 134), (1.7, 2.2, 16), 0.4)
    for s in (1, -1):
        k.box("Hazard", (s * 18.5, -23.8, 137), (5, 2, 20), 0.5)
        k.box("Metal", (s * 13, -15, 120), (20, 10, 11), 2.5, yaw=s * 10)
        k.tube("Dark", (s * 12, 21, 126), (s * 15, 27, 170), 6.4, 6.0, 14)
        k.lathe("Metal", (s * 15, 27, 166), [(5.2, 0), (7.8, 0), (7.2, 8), (5.2, 8)], 14)
        k.tube("Glow", (s * 15, 27, 166), (s * 15.1, 27.2, 171), 5.0, 5.0, 14)
    k.box("Dark", (0, 19, 137), (42, 16, 34), 4)
    k.box("Hazard", (0, 28, 137), (16, 2, 22), 0.6)


def fist(k, s):
    """Heavy gauntlet: a piston ram as wide as the robot's head."""
    e, h, d, side, up = arm(s)
    k.tube("Metal", e + d * 6, h - d * 2, 10, 12.5, 8, False)
    k.tube("Dark", h - d * 2, h + d * 21, 14.5, 13.2, 8, False)
    k.lathe("Hazard", h - d * 1, [(13, 0), (15.8, 0), (15.8, 3.4), (13, 3.4)], 8, d, False)
    k.lathe("Glow", h + d * 6, [(13, 0), (14.7, 0), (14.7, 2), (13, 2)], 8, d, False)
    for i in range(4):
        o = side * (-8.4 + i * 5.6)
        k.tube("Metal", h + d * 19 + o - up * 4, h + d * 27 + o - up * 4, 3.4, 2.5, 6, False)
        k.tube("Metal", h + d * 19 + o + up * 4, h + d * 25 + o + up * 4, 3.4, 2.7, 6, False)
    for a in (45, 135, 225, 315):
        off = (side * math.cos(math.radians(a)) + up * math.sin(math.radians(a))) * 12.5
        k.tube("Dark", e + d * 7 + off, h - d * 1 + off, 2.2, 2.2, 8)


def jaw(k):
    """Heavy head: a sunken cowl with a barred grille."""
    k.box("Metal", (0, 2, 177), (25, 25, 9), 3)
    k.box("Dark", (0, -10, 160.5), (19, 9, 9), 2)
    for i in range(4):
        k.box("Metal", (-5.4 + i * 3.6, -15, 160.5), (1.5, 2.4, 7), 0.4)
    for s in (1, -1):
        k.box("Metal", (s * 12, 0, 167), (6, 23, 22), 2.2)
        k.box("Hazard", (s * 15.4, -2, 169), (1.2, 14, 4), 0.3)


def crown(k):
    """Boss head: five swept horns and a burning halo plate."""
    for a, long in ((0, 34), (38, 27), (-38, 27), (72, 20), (-72, 20)):
        r = math.radians(a)
        root = Vector((math.sin(r) * 9.5, 2, 171 + math.cos(r) * 7))
        tip = root + Vector((math.sin(r) * long * 0.75, 11, math.cos(r) * long))
        mid = (root + tip) / 2 + Vector((0, -4, 2))
        k.tube("Metal", root, mid, 3.7, 2.7, 6, False)
        k.tube("Metal", mid, tip, 2.7, 0.2, 6, False)
        k.tube("Glow", root + Vector((0, -3.2, 0)), mid + Vector((0, -2.7, 0)), 0.8, 0.5, 6)
    k.box("Dark", (0, -11, 160), (20, 8, 10), 2)
    k.box("Glow", (0, -15, 171), (17, 1.6, 2.6), 0.3)


def guns(k):
    """Boss back: twin shoulder cannons on a yoke, fins and a reactor."""
    k.box("Dark", (0, 21, 140), (50, 18, 34), 4)
    k.lathe("Glow", (0, 30, 140), [(6, 0), (10, 0), (10, 2), (6, 2)], 24, Y)
    k.tube("Glow", (0, 29, 140), (0, 31.4, 140), 3.6, 3.6, 16)
    for s in (1, -1):
        c = Vector((s * 25, 15, 170))
        k.box("Metal", (s * 21, 18, 157), (11, 13, 22), 2)
        k.tube("Dark", c + Y * 17, c - Y * 14, 9.4, 9.0, 8, False)
        k.tube("Metal", c - Y * 14, c - Y * 44, 6.2, 5.4, 16)
        for i in range(3):
            k.lathe("Hazard" if i == 1 else "Metal", c - Y * (19 + i * 8), [(5, 0), (8, 0), (8, 3), (5, 3)], 16, -Y)
        k.lathe("Metal", c - Y * 42, [(4.2, 0), (8.6, 0), (7.6, 8), (4.2, 8)], 12, -Y, False)
        k.tube("Glow", c - Y * 44, c - Y * 48, 4.1, 4.1, 14)
        for i in range(3):   # swept fins like a torn cape
            a = Vector((s * (12 + i * 8), 27, 150 - i * 7))
            k.tube("Metal", a, a + Vector((s * (13 + i * 8), 21, 13 - i * 22)), 3.4, 0.4, 4, False)


def cage(k):
    """Holding field for a captured civilian: two ring plates and bars of light."""
    for z in (0, 226):
        k.lathe("Dark", (0, 0, z), [(0, 0), (78, 0), (72, 12), (0, 12)], 12, smooth=False)
        k.ring("Glow", (0, 0, z + (13 if z == 0 else -1)), 70, 5, 2, sides=36)
    for i in range(8):
        a = 2 * math.pi * i / 8
        p = Vector((math.cos(a) * 66, math.sin(a) * 66, 0))
        k.tube("Glow", p + Z * 12, p + Z * 226, 1.5, 1.5, 6)
    for i in range(4):
        a = 2 * math.pi * (i + 0.5) / 4
        p = Vector((math.cos(a) * 73, math.sin(a) * 73, 0))
        k.box("Hazard", p + Z * 113, (7, 7, 226), 1.5, yaw=math.degrees(a))


def relay(k):
    """Data relay to defend: tripod base, stacked rings and a light core."""
    k.lathe("Dark", (0, 0, 0), [(0, 0), (120, 0), (104, 24), (0, 24)], 8, smooth=False)
    for i in range(3):
        a = 2 * math.pi * i / 3
        k.tube("Metal", (math.cos(a) * 92, math.sin(a) * 92, 20), (math.cos(a) * 34, math.sin(a) * 34, 300), 9, 6, 8)
    k.tube("Light", (0, 0, 24), (0, 0, 420), 9, 9, 16)
    for i in range(5):
        k.ring("Metal", (0, 0, 90 + i * 62), 48 - i * 5, 9, 12, sides=24)
        k.ring("Light", (0, 0, 98 + i * 62), 49 - i * 5, 6, 3, sides=24)
    k.lathe("Metal", (0, 0, 410), [(0, 0), (30, 0), (22, 22), (0, 40)], 8, smooth=False)


def ring(k):
    """Unit marker for the ground: 100 cm radius, scaled by the game."""
    k.ring("Light", (0, 0, 1), 100, 1.6, 2, sides=96)
    for i in range(24):
        a = 2 * math.pi * i / 24
        k.box("Light", (math.cos(a) * 95.5, math.sin(a) * 95.5, 1), (3, 1.0, 2), 0.05, yaw=math.degrees(a))


BUILD = {"SM_Gear_Cannon": cannon, "SM_Gear_Scope": scope, "SM_Gear_Drum": drum, "SM_Gear_PauldronL": lambda k: pauldron(k, 1),
         "SM_Gear_PauldronR": lambda k: pauldron(k, -1), "SM_Gear_Furnace": furnace, "SM_Gear_FistL": lambda k: fist(k, 1),
         "SM_Gear_FistR": lambda k: fist(k, -1), "SM_Gear_Jaw": jaw, "SM_Gear_Crown": crown, "SM_Gear_Guns": guns,
         "SM_Cage": cage, "SM_Relay": relay, "SM_Ring": ring}
build_all(BUILD, "E:/RPG/SourceArt/Apex/Gear", LOOK, "Gear_")
