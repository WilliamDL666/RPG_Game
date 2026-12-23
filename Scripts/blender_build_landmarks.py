"""Builds the city's landmarks and street kit as static meshes.

  blender.exe -b --python E:/RPG/Scripts/blender_build_landmarks.py          (HV_ONLY=SM_Radar builds just that one)

SM_TrainNose, SM_TrainCar   maglev train cars, running along +X, rail contact at z = 0
SM_Rail                     20 m of guideway along X, top at z = 0
SM_Pylon                    guideway support: the head hangs from z = 0, the 10 m column below it is stretched to the ground
SM_Station                  30 m elevated stop beside the track
SM_RoofPad, SM_RoofGarden, SM_RadarBase, SM_RadarDish      rooftop pieces, standing on z = 0
SM_Charger, SM_Planter, SM_Plinth                          street pieces, standing on z = 0

Centimetres. Slots: City_Body, City_Dark, City_Glass, City_Concrete, City_Leaf, City_LeafSun, City_Bark, City_Accent,
City_LightCyan, City_LightWarm, City_LightRed. ACityLandmarks makes the materials from these names.
"""
import math
import sys

from mathutils import Vector

sys.path.insert(0, "E:/RPG/Scripts")
from blender_meshkit import Y, Z, build_all

OUT = "E:/RPG/SourceArt/City/Landmarks"
LOOK = {
    "Body": ((0.78, 0.81, 0.85), 0.5, 0.28, 0), "Dark": ((0.03, 0.035, 0.045), 0.7, 0.4, 0), "Glass": ((0.01, 0.02, 0.03), 0.9, 0.05, 0),
    "Concrete": ((0.36, 0.37, 0.38), 0, 0.8, 0), "Leaf": ((0.05, 0.17, 0.04), 0, 0.75, 0), "LeafSun": ((0.13, 0.27, 0.05), 0, 0.7, 0), "Bark": ((0.09, 0.055, 0.03), 0, 0.9, 0),
    "Accent": ((0.05, 0.16, 0.42), 0.6, 0.3, 0), "LightCyan": ((0.2, 0.8, 1.0), 0, 0.3, 8), "LightWarm": ((1.0, 0.72, 0.4), 0, 0.3, 8),
    "LightRed": ((1.0, 0.05, 0.03), 0, 0.3, 8),
}


def train(k, nose):
    """14 m of maglev car. The nose runs out to a blade; both kinds carry a dark window band and light strips."""
    tail = -700
    if nose:
        body = [(tail, 145, 40, 350), (100, 145, 40, 350), (330, 141, 42, 338), (520, 122, 48, 290), (660, 88, 56, 215), (740, 48, 66, 150), (765, 18, 80, 118)]
    else:
        body = [(tail, 145, 40, 350), (700, 145, 40, 350)]
    k.loft("Body", body)
    front = 250 if nose else 640
    for s in (1, -1):
        k.box("Glass", ((front + tail + 60) / 2, s * 144, 235), (front - tail - 60, 10, 92), 3)
        k.box("LightCyan", ((front + tail) / 2, s * 147, 172), (front - tail - 20, 5, 6), 1)
        k.box("Accent", ((front + tail) / 2, s * 145, 128), (front - tail - 10, 9, 42), 2)
        for x in ((-430, 60) if nose else (-430, 0, 430)):
            k.box("Dark", (x, s * 146, 190), (8, 10, 200), 1)
            k.box("Dark", (x + 90, s * 146, 190), (8, 10, 200), 1)
            k.box("LightWarm", (x + 45, s * 149, 292), (60, 4, 7), 1)
        k.box("Dark", ((tail + (500 if nose else 700)) / 2, s * 88, 22), ((500 if nose else 700) - tail - 40, 46, 62), 6)  # magnet skirts round the rail
    k.box("Dark", (-250 if nose else 0, 0, 356), (620, 150, 22), 5)
    for i in range(6):
        k.box("Body", ((-500 if nose else -250) + i * 100, 0, 369), (70, 110, 8), 2)
    if nose:
        k.loft("Glass", [(300, 122, 210, 358), (430, 116, 190, 331), (560, 96, 165, 276), (650, 66, 150, 221)])
        for s in (1, -1):
            k.box("LightWarm", (672, s * 62, 118), (62, 12, 10), 2, yaw=-s * 24)
        k.box("LightRed", (tail - 2, 0, 90), (6, 180, 10), 1)
    k.tube("Dark", (tail - 34, 0, 190), (tail + 10, 0, 190), 105, 118, 20)


def rail(k):
    k.box("Concrete", (0, 0, -52), (2000, 150, 74), 10)
    k.box("Dark", (0, 0, -10), (2000, 112, 20), 3)
    for s in (1, -1):
        k.box("Body", (0, s * 84, -34), (2000, 18, 34), 3)
        k.box("LightCyan", (0, s * 94, -40), (1990, 3, 6), 0.5)
    for i in range(10):
        k.box("Body", (-900 + i * 200, 0, 1), (26, 96, 4), 1)


def pylon(k):
    k.box("Concrete", (0, 0, -120), (150, 300, 62), 14)
    k.box("Concrete", (0, 0, -178), (120, 190, 70), 16)
    for s in (1, -1):
        k.box("LightCyan", (0, s * 151, -120), (84, 4, 8), 1)
    k.tube("Concrete", (0, 0, -1200), (0, 0, -190), 62, 54, 20)
    k.box("Dark", (62, 0, -700), (8, 40, 960), 2)


def station(k):
    """Open platform on the +Y side of the track, canopy arching over both."""
    k.box("Concrete", (0, 360, -20), (3000, 380, 60), 8)
    k.box("LightWarm", (0, 172, 12), (2980, 6, 6), 1)
    k.box("Dark", (0, 190, 12), (2980, 26, 5), 1)
    for i in range(7):
        x = -1350 + i * 450
        k.box("Body", (x, 530, 230), (28, 34, 460), 6)
        k.box("Body", (x, 300, 470), (30, 560, 26), 6, )
        k.box("LightWarm", (x + 225, 300, 452), (300, 12, 6), 1)
    k.box("Glass", (0, 290, 494), (3000, 620, 12), 3)
    for s in (0, 580):
        k.box("Body", (0, 0 + s, 496), (3010, 24, 30), 5)
    k.box("Glass", (0, 546, 70), (2960, 6, 120), 1)
    k.box("Body", (0, 546, 134), (2960, 12, 10), 2)
    for x in (-900, 0, 900):
        k.box("Dark", (x, 470, 34), (240, 50, 10), 3)
        k.box("Body", (x, 470, 20), (200, 36, 30), 3)
        k.box("Dark", (x + 220, 505, 130), (16, 90, 190), 3)
        k.box("LightCyan", (x + 211, 505, 140), (3, 76, 140), 1)
    for x in (-1000, 1000):
        k.box("Concrete", (x, 420, -640), (120, 150, 1200), 14)


def roof_pad(k):
    k.lathe("Concrete", (0, 0, 0), [(0, 0), (600, 0), (640, 50), (640, 74), (0, 74)], 8, smooth=False)
    k.lathe("Dark", (0, 0, 0), [(0, 74), (560, 74), (560, 79), (0, 79)], 48, smooth=False)
    k.ring("LightCyan", (0, 0, 80), 548, 16, 5)
    k.ring("Body", (0, 0, 80), 330, 14, 5)
    k.box("LightWarm", (-95, 0, 80), (34, 270, 5), 1)
    k.box("LightWarm", (95, 0, 80), (34, 270, 5), 1)
    k.box("LightWarm", (0, 0, 80), (170, 34, 5), 1)
    for i in range(8):
        a = math.radians(22.5 + 45 * i)
        d = Vector((math.cos(a), math.sin(a), 0))
        k.tube("Body", d * 655 + Z * 40, d * 655 + Z * 128, 9, 7, 10)
        k.lathe("LightRed" if i % 2 else "LightCyan", d * 655 + Z * 128, [(0, 0), (12, 0), (12, 14), (0, 20)], 12)
    k.box("Body", (-760, 0, 37), (180, 190, 10), 2, pitch=-22)
    k.box("Dark", (120, 720, 105), (240, 130, 210), 8)   # service cabin
    k.box("LightCyan", (120, 652, 140), (170, 4, 40), 1)
    k.tube("Body", (210, 740, 200), (210, 740, 460), 6, 3, 8)
    k.tube("LightRed", (210, 740, 460), (210, 740, 474), 7, 7, 10)


def roof_garden(k):
    k.box("Concrete", (0, 0, 9), (1300, 900, 18), 4)
    k.box("Bark", (0, 0, 20), (1240, 170, 6), 1)
    for s in (1, -1):
        k.box("Body", (0, s * 270, 44), (1240, 320, 66), 8)
        k.box("Bark", (0, s * 270, 76), (1200, 284, 8), 1)
        k.box("LightWarm", (0, s * 107, 26), (1200, 4, 7), 1)
        for i in range(4):
            k.tree((-460 + i * 300, s * (270 + 40 * (i % 2)), 78), 330 + 60 * ((i * 7 + s) % 3), i * 5 + s + 3)
        for i in range(22):
            k.blob("Leaf", (-570 + i * 54, s * (170 + 18 * (i % 3)), 92), 30 + 9 * (i * 5 % 4), 300 + i + s)
            k.blob("Leaf", (-560 + i * 54, s * (378 - 14 * (i % 3)), 92), 32 + 8 * (i * 3 % 4), 400 + i + s)
        for x in (-300, 300):
            k.box("Bark", (x, s * 62, 52), (190, 44, 8), 2)
            for e in (-76, 76):
                k.box("Dark", (x + e, s * 62, 34), (8, 38, 30), 1)
    for x in (-420, 0, 420):   # pergola over the walk
        for s in (1, -1):
            k.box("Body", (x, s * 92, 150), (14, 14, 270), 3)
        k.box("Body", (x, 0, 288), (16, 260, 14), 3)
        k.box("LightCyan", (x, 0, 279), (8, 170, 4), 1)
    for i in range(9):
        k.box("Bark", (0, -112 + i * 28, 300), (980, 9, 10), 1)


def radar_base(k):
    k.lathe("Concrete", (0, 0, 0), [(0, 0), (210, 0), (200, 40), (0, 40)], 12, smooth=False)
    for i in range(3):
        a = math.radians(120 * i)
        k.tube("Body", (math.cos(a) * 160, math.sin(a) * 160, 36), (math.cos(a) * 46, math.sin(a) * 46, 420), 11, 9, 10)
        for h in (0.3, 0.62):
            p, q = [Vector((math.cos(b), math.sin(b), 0)) * (160 - 114 * h) + Z * (36 + 384 * h) for b in (a, a + math.radians(120))]
            k.tube("Body", p, q, 5, 5, 8)
    k.lathe("Dark", (0, 0, 420), [(0, 0), (66, 0), (72, 14), (72, 40), (0, 46)], 28)
    k.ring("LightCyan", (0, 0, 442), 75, 6, 8)
    k.box("Dark", (0, 0, 90), (120, 90, 110), 5)


def radar_dish(k):
    """Turns about z = 0, which sits on top of the base at 466 cm."""
    k.tube("Dark", (0, 0, 0), (0, 0, 60), 44, 34, 20)
    for s in (1, -1):
        k.box("Body", (0, s * 62, 92), (46, 16, 120), 5)
    axis = Vector((0.94, 0, 0.34)).normalized()
    c = Vector((10, 0, 140))
    bowl = [(0, 0), (90, 12), (170, 44), (240, 92), (292, 150), (300, 150), (246, 84), (174, 34), (92, 2), (0, -12)]
    k.lathe("Body", c, bowl, 44, axis)
    k.lathe("LightCyan", c + axis * 150, [(294, 0), (303, 0), (303, 5), (294, 5)], 44, axis, False)
    side = axis.cross(Y).normalized()
    for i in range(3):
        a = math.radians(120 * i + 30)
        k.tube("Dark", c + (Y * math.cos(a) + side * math.sin(a)) * 210 + axis * 70, c + axis * 238, 5, 4, 8)
    k.tube("Dark", c + axis * 214, c + axis * 262, 24, 15, 16)
    k.tube("LightRed", c + axis * 262, c + axis * 270, 9, 9, 12)
    k.box("Dark", c - axis * 52, (90, 110, 80), 6)


def charger(k):
    k.box("Concrete", (0, 0, 6), (90, 130, 12), 4)
    k.box("Body", (0, 0, 108), (34, 62, 196), 12)
    k.box("Dark", (18, 0, 132), (5, 48, 108), 2)
    k.box("LightCyan", (21, 0, 152), (2, 38, 48), 0.5)
    for i in range(4):
        k.box("LightWarm", (21, -13.5 + 9 * i, 98), (2, 6, 12), 0.5)
    k.ring("LightCyan", (0, 0, 212), 27, 6, 5)
    k.tube("Dark", (0, 0, 204), (0, 0, 220), 18, 18, 18)
    for s in (1, -1):   # cable looped down the side
        pts = [Vector((6, s * (32 + 15 * math.sin(math.pi * t / 9)), 160 - 118 * math.sin(math.pi * t / 9 * 0.9))) for t in range(10)]
        for p, q in zip(pts, pts[1:]):
            k.tube("Dark", p, q, 2.6, 2.6, 8)
        k.box("Accent", (10, s * 36, 166), (14, 10, 26), 3)


def planter(k):
    k.lathe("Body", (0, 0, 0), [(0, 0), (74, 0), (98, 66), (88, 66), (84, 52), (0, 52)], 6, smooth=False)
    k.lathe("LightCyan", (0, 0, 10), [(74, 0), (80, 0), (82, 5), (76, 5)], 6, smooth=False)
    k.lathe("Bark", (0, 0, 50), [(0, 0), (84, 0), (84, 5), (0, 5)], 6, smooth=False)
    k.tree((0, 0, 54), 360, 21)
    for i in range(9):
        a = i * 2 * math.pi / 9
        k.blob("Leaf", (math.cos(a) * 60, math.sin(a) * 60, 66), 21 + 4 * (i % 3), 40 + i)


def plinth(k):
    """Three steps, a stone drum and a ring of light: the hero statue stands on top at z = 250."""
    for i, (r, h) in enumerate(((420, 18), (370, 36), (320, 54))):
        k.lathe("Concrete", (0, 0, 0), [(0, 0), (r, 0), (r, h), (0, h)], 8, smooth=False)
        k.ring("LightCyan", (0, 0, h - 4), r + 1.5, 4, 3, sides=8)
    k.lathe("Dark", (0, 0, 54), [(0, 0), (215, 0), (190, 24), (180, 160), (196, 180), (196, 196), (0, 196)], 8, smooth=False)
    for i in range(8):
        a = math.radians(22.5 + 45 * i)
        d = Vector((math.cos(a), math.sin(a), 0))
        k.box("LightWarm", d * 172 + Z * 140, (4, 74, 84), 1, yaw=math.degrees(a))
        k.box("Body", d * 174 + Z * 140, (3, 54, 64), 1, yaw=math.degrees(a))
        k.tube("LightCyan", d * 268 + Z * 54, d * 268 + Z * 62, 13, 13, 14)
    k.ring("LightCyan", (0, 0, 246), 199, 7, 6, sides=8)


def crate(k):
    """A 1 m supply crate, centred on the origin: heroes throw these."""
    k.box("Dark", (0, 0, 0), (92, 92, 92), 5)
    for a in (0, 1, 2):
        for s in (1, -1):
            for t in (1, -1):   # the twelve edges, as armoured rails
                at, size = [0, 0, 0], [15, 15, 15]
                at[(a + 1) % 3], at[(a + 2) % 3], size[a] = s * 43, t * 43, 72
                k.box("Body", at, size, 4)
    for i in range(8):
        k.box("Dark", [(43 if i >> n & 1 else -43) for n in range(3)], (18, 18, 18), 4)
    for a in (0, 1):
        for s in (1, -1):
            at, plate, strip = [0, 0, 6], [62, 62, 40], [44, 44, 4]
            at[a], plate[a], strip[a] = s * 46, 6, 7
            k.box("Accent", at, plate, 3)
            k.box("LightCyan", (at[0], at[1], -24), strip, 1)
            at[a], plate = s * 48.5, [26, 26, 9]
            plate[a] = 4
            k.box("Dark", (at[0], at[1], 16), plate, 2)
    k.box("Accent", (0, 0, 46), (58, 58, 6), 3)
    k.box("Dark", (0, 0, 49), (34, 8, 4), 2)


BUILD = {"SM_Crate": crate, "SM_TrainNose": lambda k: train(k, True), "SM_TrainCar": lambda k: train(k, False), "SM_Rail": rail, "SM_Pylon": pylon, "SM_Station": station,
         "SM_RoofPad": roof_pad, "SM_RoofGarden": roof_garden, "SM_RadarBase": radar_base, "SM_RadarDish": radar_dish, "SM_Charger": charger,
         "SM_Planter": planter, "SM_Plinth": plinth}

build_all(BUILD, OUT, LOOK, "City_", {"axis_forward": "X", "axis_up": "Z"})
