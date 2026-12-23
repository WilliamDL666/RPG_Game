"""The hero's armour suits: colours, helmet faces and hard-surface parts. Used by blender_build_hero_armor.py (geometry)
and import_hero_armor.py (materials). Plain data and functions, no bpy at import time.

Every suit fills the same material slots: Suit_Primary, Suit_Secondary, Suit_Dark, Suit_Accent, Suit_Under, Glow_Suit.
Parts are written in rest-pose centimetres (hero faces -Y, +X is the hero's left) and follow one bone each.
"""
# (colour, metallic, roughness); glow is (colour, intensity)
SUITS = {
    "Paragon": dict(helmet="dark", mesh="SKM_Suit_Paragon", primary=((0.02, 0.045, 0.12), 0.75, 0.3), secondary=((0.6, 0.63, 0.68), 0.95, 0.24),
                    dark=((0.012, 0.014, 0.018), 0.6, 0.2), accent=((0.25, 0.42, 0.62), 0.95, 0.25), under=((0.01, 0.011, 0.014), 0.2, 0.6),
                    glow=((0.25, 0.85, 1.0), 3.5), bulk=1.0),
    "Bulwark": dict(helmet="primary", mesh="SKM_Suit_Bulwark", primary=((0.23, 0.012, 0.012), 0.8, 0.3), secondary=((0.09, 0.095, 0.105), 0.9, 0.36),
                    dark=((0.014, 0.014, 0.016), 0.7, 0.4), accent=((0.72, 0.42, 0.1), 1.0, 0.27), under=((0.012, 0.011, 0.011), 0.3, 0.6),
                    glow=((1.0, 0.42, 0.08), 4.0), bulk=1.7),
    "Phantom": dict(helmet="primary", mesh="SKM_Suit_Phantom", primary=((0.011, 0.01, 0.016), 0.8, 0.3), secondary=((0.05, 0.035, 0.085), 0.9, 0.26),
                    dark=((0.006, 0.006, 0.008), 0.5, 0.45), accent=((0.2, 0.2, 0.24), 1.0, 0.2), under=((0.007, 0.006, 0.01), 0.1, 0.7),
                    glow=((0.55, 0.12, 1.0), 4.5), bulk=0.75),
    "Solaris": dict(helmet="primary", mesh="SKM_Suit_Solaris", primary=((0.72, 0.72, 0.7), 0.35, 0.26), secondary=((0.78, 0.5, 0.14), 1.0, 0.22),
                    dark=((0.05, 0.05, 0.06), 0.8, 0.3), accent=((0.85, 0.6, 0.22), 1.0, 0.18), under=((0.035, 0.037, 0.045), 0.3, 0.55),
                    glow=((1.0, 0.72, 0.25), 4.0), bulk=1.05),
    "Tempest": dict(helmet="secondary", mesh="SKM_Suit_Tempest", primary=((0.33, 0.37, 0.42), 0.95, 0.24), secondary=((0.012, 0.05, 0.2), 0.8, 0.26),
                    dark=((0.013, 0.016, 0.022), 0.7, 0.35), accent=((0.6, 0.33, 0.12), 1.0, 0.24), under=((0.01, 0.013, 0.02), 0.3, 0.6),
                    glow=((0.12, 0.42, 1.0), 6.0), bulk=1.0),
}
ROLES = ("primary", "secondary", "dark", "accent", "under", "glow")
SLOT = {"primary": "Suit_Primary", "secondary": "Suit_Secondary", "dark": "Suit_Dark", "accent": "Suit_Accent",
        "under": "Suit_Under", "glow": "Glow_Suit"}
# What the base plates (region_rules) are painted with, by their original slot.
PLATE = {"Armor_Navy": "primary", "Armor_Silver": "secondary", "Armor_Black": "dark", "Glow_Cyan": "glow"}


def visor(name, z, c, n):
    """Is this bit of the face part of the lit visor? z is height above the head centre."""
    if n.y > -0.3:
        return False
    x = abs(c.x)
    if name == "Bulwark":      # a T slit
        return (abs(z + 2.6) < 0.95 and x < 6.0) or (x < 0.9 and -8.0 < z < -2.6)
    if name == "Phantom":      # two slanted eyes
        return 1.0 < x < 6.6 and abs(z - (-3.9 + x * 0.42)) < 0.75
    if name == "Solaris":      # two calm horizontal eyes under a brow
        return 1.1 < x < 5.6 and abs(z + 2.7) < 0.7
    if name == "Tempest":      # a wide chevron
        return x < 7.2 and abs(z - (-1.4 - x * 0.36)) < 1.15
    return -4.6 < z < -0.8 and x < 7.5


def build_parts(name, K, P):
    """Adds the suit's own hardware. K has slab, loft, tube, ring and block; P the bone positions."""
    for s, side in ((1, "_l"), (-1, "_r")):
        SIDES[name](K, P, s, side)
    CENTRE[name](K, P)


def _pt(s):
    return lambda x, y, z: (s * x, y, z)


# ---------------------------------------------------------------------------------------------- Paragon
def paragon_side(K, P, s, side):
    p = _pt(s)
    arm, fore, hand = "upperarm" + side, "lowerarm" + side, "hand" + side
    # Swept shoulder fin and a lit seam on the pauldron.
    K.slab("secondary", arm, [p(19, -5, 150.5), p(24, -2, 153.5), p(33, 13, 160), p(30, 14, 151), p(23, 6, 148)], p(1.6, 0, -1.2), 0.3)
    K.slab("glow", arm, [p(24.8, 0, 154.1), p(30.6, 10.5, 158.6), p(30.2, 11, 157.4), p(25, 1, 153)], p(1.0, 0, -0.4), 0.06)
    # Forearm blade standing off the ulna.
    K.fin("secondary", fore, P[fore], P[hand], out=(s, 0.75, 0.35), start=0.12, end=0.88, lift=5.6, height=5.5, width=1.3, sweep=-0.5)
    K.fin("glow", fore, P[fore], P[hand], out=(s, 0.75, 0.35), start=0.22, end=0.68, lift=8.6, height=1.0, width=1.5, sweep=-0.3)
    # Thruster pack: one tapered nacelle a side.
    K.loft("primary", "spine_05", [K.oct(p(6.6, 13.5, z), w, d) for z, w, d in ((119, 5, 4), (124, 8, 7), (140, 9, 9), (147, 7.5, 6), (149, 5, 4))], 0.5)
    K.loft("secondary", "spine_05", [K.oct(p(7.2, 18.2, z), w, d) for z, w, d in ((125, 4, 1.5), (129, 6, 3), (142, 6, 3), (145, 4, 1.5))], 0.35)
    K.tube("dark", "spine_05", p(6.6, 14, 120), p(6.8, 15.5, 114.5), 3.1, 3.9)
    K.tube("glow", "spine_05", p(6.8, 15.4, 115.2), p(6.82, 15.6, 114.3), 3.1, 3.1)
    # Hip guard and heel spoiler.
    K.slab("primary", "pelvis", [p(18.2, -7, 101), p(18.4, 7, 101), p(20.6, 6, 86), p(20.8, 0, 82.5), p(20.6, -6, 86)], p(1.7, 0, 0.3), 0.35)
    K.slab("glow", "pelvis", [p(20.0, -2.4, 98), p(20.0, 2.4, 98), p(21.4, 0.0, 87.5)], p(1.0, 0, 0.2), 0.08)
    K.slab("secondary", "calf" + side, [p(13, 8.5, 34), p(13, 15, 43), p(13, 11, 24)], p(1.6, 0, 0), 0.25)


def paragon_centre(K, P):
    K.slab("secondary", "spine_05", [(-2, 13, 151), (2, 13, 151), (2.6, 17, 132), (0, 17.5, 122), (-2.6, 17, 132)], (0, 2.0, 0), 0.35)
    for z in (146, 141, 136, 131):
        K.block("glow", "spine_05", (0, 17.2 + (146 - z) * 0.12, z), (2.0, 1.4, 0.8), bevel=0.06)
    K.slab("secondary", "head", [(0, -11, 176.5), (0, -2, 183), (0, 9, 184), (0, 9, 178), (0, -3, 178)], (1.0, 0, 0), 0.2)


# ---------------------------------------------------------------------------------------------- Bulwark: a walking wall
def bulwark_side(K, P, s, side):
    p = _pt(s)
    arm, fore, hand, thigh, calf = "upperarm" + side, "lowerarm" + side, "hand" + side, "thigh" + side, "calf" + side
    # Three stacked pauldron plates, each lower one wider.
    for i, (z, w, d, t, role) in enumerate(((152, 17, 25, 6.5, "primary"), (145.5, 19, 27, 5.5, "secondary"), (139.5, 17, 24, 5, "primary"))):
        K.loft(role, arm, [K.oct(p(24.5 + i * 2.6, 1, z - t * 0.55), w * 0.95, d * 0.96), K.oct(p(24.5 + i * 2.6, 1, z), w, d),
                           K.oct(p(23.6 + i * 2.6, 1, z + t * 0.45), w * 0.72, d * 0.78)], 0.7)
    K.ring("accent", arm, p(25.5, 1, 155.8), (0.12 * s, 0, 1), 5.2, 1.0)
    K.block("glow", arm, p(25.5, 1, 155.9), (4.4, 4.4, 1.6), bevel=0.3)
    for y in (-9.5, 0, 11.5):
        K.tube("accent", arm, p(33.6, y, 148), p(35.2, y, 148.5), 0.9, 0.7, 8)
    # Raised collar.
    K.slab("secondary", "spine_05", [p(5, -14, 147), p(15, -9, 150), p(16.5, 6, 153), p(16, 6, 163), p(14, -7, 159), p(6, -15, 153)], p(1.8, 0, 0.6), 0.4)
    # Fist-to-elbow siege gauntlet.
    K.along("secondary", fore, P[fore], P[hand], [(0.12, 12, 12), (0.3, 15, 15), (0.8, 16.5, 16.5), (0.98, 14, 14)], 0.7)
    K.along("primary", fore, P[fore], P[hand], [(0.36, 16.6, 16.6), (0.42, 18, 18), (0.68, 18.6, 18.6), (0.74, 17.4, 17.4)], 0.6)
    K.along("glow", fore, P[fore], P[hand], [(0.8, 17.2, 17.2), (0.84, 17.2, 17.2)], 0.1)
    K.fin("accent", fore, P[fore], P[hand], out=(s, 0.75, 0.35), start=0.3, end=0.8, lift=8.4, height=3.2, width=5.5, sweep=0)
    # Tassets, thigh slab, kneecap and shin wall.
    K.slab("primary", "pelvis", [p(18.5, -9, 103), p(18.5, 10, 103), p(24, 10, 80), p(24.5, 0, 77), p(24, -9, 80)], p(2.6, 0, 0.4), 0.5)
    K.slab("accent", "pelvis", [p(21.4, -7.5, 99), p(21.4, 8.5, 99), p(22, 8.5, 96.6), p(22, -7.5, 96.6)], p(1.4, 0, 0.2), 0.15)
    K.slab("secondary", thigh, [p(4.5, -15.5, 86), p(16.5, -15.5, 86), p(17, -15.4, 66), p(11, -15.8, 60), p(5.5, -15.4, 66)], (0, -2.6, 0), 0.45)
    K.loft("accent", calf, [K.oct(p(12.4, -9.5, z), w, d) for z, w, d in ((42, 7, 5), (47, 12, 9), (54, 12.5, 10), (58, 7, 5))], 0.6)
    K.slab("primary", calf, [p(6.5, -10.5, 41), p(18.5, -10.5, 41), p(19.2, -9.0, 22), p(16.5, -8.0, 13), p(10, -8.0, 13), p(7.4, -9.0, 22)], (0, -3.2, 0), 0.5)
    K.block("glow", calf, p(12.9, -13.4, 28), (1.5, 1.6, 14), bevel=0.12)
    # Exhaust stacks.
    K.loft("secondary", "spine_05", [K.oct(p(9.5, 18, z), w, d) for z, w, d in ((114, 10, 9), (120, 14, 13), (142, 14, 13), (150, 11, 9))], 0.7)
    K.tube("dark", "spine_05", p(11, 20.5, 148), p(13.5, 25, 165), 3.3, 3.0)
    K.ring("accent", "spine_05", p(13.4, 24.8, 164.4), (0.14 * s, 0.25, 1), 3.4, 0.7)
    K.tube("glow", "spine_05", p(13.4, 24.8, 164.4), p(13.55, 25.1, 165.4), 2.3, 2.3)
    # Helmet cheek guards.
    K.slab("secondary", "head", [p(8.2, -9, 171), p(9.4, 1, 172), p(9.0, 1, 161), p(6.2, -11, 157.5)], p(1.7, -0.4, 0), 0.35)


def bulwark_centre(K, P):
    K.loft("primary", "spine_05", [K.oct((0, -13.6, z), w, d) for z, w, d in ((126, 18, 5), (131, 28, 8), (141, 30, 8), (147, 20, 5))], 0.8)
    K.ring("accent", "spine_05", (0, -19.6, 137.5), (0, 1, 0), 5.6, 1.3)
    K.tube("glow", "spine_05", (0, -17.5, 137.5), (0, -20.4, 137.5), 4.6, 4.0, 20)
    K.slab("accent", "pelvis", [(-6.5, -14.5, 101), (6.5, -14.5, 101), (5.2, -15.8, 88), (0, -16.2, 81), (-5.2, -15.8, 88)], (0, -2.2, 0), 0.4)
    K.slab("accent", "head", [(0, -14, 172), (0, -10, 181), (0, 4, 187.5), (0, 11, 182), (0, 8, 176)], (2.2, 0, 0), 0.35)
    for i in range(4):
        K.block("dark", "spine_05", (0, 22, 122 + i * 6.2), (9, 5, 4.2), bevel=0.5)


# ---------------------------------------------------------------------------------------------- Phantom: all edges
def phantom_side(K, P, s, side):
    p = _pt(s)
    arm, fore, hand, calf = "upperarm" + side, "lowerarm" + side, "hand" + side, "calf" + side
    # Two swept blades off each shoulder.
    K.slab("primary", arm, [p(18, -6, 149.5), p(27, -4, 150.5), p(46, 16, 163), p(30, 9, 152.5), p(20, 6, 149)], p(0.3, 0, 1.6), 0.25)
    K.slab("secondary", arm, [p(23, -5, 145), p(30, -3, 144.5), p(45, 14, 150), p(31, 9, 146)], p(0.3, 0, 1.4), 0.22)
    K.slab("glow", arm, [p(27.4, -3.4, 152.0), p(45.6, 15.7, 164.2), p(29.6, 2.0, 152.8)], p(0.1, 0, 0.5), 0.04)
    # Three forearm razors.
    for k, at in enumerate((0.2, 0.42, 0.64)):
        K.fin("accent", fore, P[fore], P[hand], out=(s, 0.75, 0.35), start=at, end=at + 0.2, lift=4.4, height=8.5 - k, width=0.9, sweep=-1.3)
    K.fin("glow", fore, P[fore], P[hand], out=(s, 0.75, 0.35), start=0.12, end=0.9, lift=4.2, height=1.0, width=1.8, sweep=0)
    # Horned cowl.
    K.slab("primary", "head", [p(6.5, -7, 175), p(7.8, 2, 176), p(10.5, 13, 192), p(7.4, 7, 178), p(6.8, 0, 173)], p(1.0, 0, 0), 0.18)
    # Calf spur and a hip dagger sheath.
    K.slab("accent", calf, [p(13, 8, 40), p(13, 19, 50), p(13, 12, 30), p(13, 8, 26)], p(1.1, 0, 0), 0.2)
    K.slab("secondary", "thigh" + side, [p(19, -4, 84), p(19, 3, 85), p(20.5, 2, 62), p(20.2, -1, 57), p(20.2, -3.4, 62)], p(1.8, 0, 0), 0.3)
    K.slab("glow", "thigh" + side, [p(20.4, -1.4, 80), p(20.4, 0.4, 80), p(21.6, -0.4, 64)], p(1.0, 0, 0), 0.05)
    # Crossed blades on the back.
    K.slab("accent", "spine_05", [p(-20, 14.5, 116), p(-17.8, 14.5, 113.5), p(22, 14.5, 158.5), p(21.4, 14.5, 162), p(18.6, 14.5, 160.5)], (0, 1.0, 0), 0.16)
    K.tube("dark", "spine_05", p(20.4, 15, 160.4), p(28.5, 15, 169.6), 1.35, 1.2, 10)
    K.ring("glow", "spine_05", p(20.6, 15, 160.6), (0.66 * s, 0, 0.75), 2.0, 0.5, 14)
    # Split coat tails.
    K.slab("dark", "pelvis", [p(1.2, 11, 101), p(14.5, 9, 101), p(16.5, 14, 76), p(10.5, 17, 58), p(2.4, 14.5, 78)], (0, 0.8, 0), 0.15)
    K.slab("glow", "pelvis", [p(15.2, 10.2, 96), p(16.8, 14.8, 76), p(10.9, 17.8, 58), p(15.6, 14.4, 76.4)], (0, 0.9, 0), 0.04)


def phantom_centre(K, P):
    K.slab("primary", "head", [(0, -13.6, 166), (0, -12, 177), (0, 0, 183.5), (0, 12, 183), (0, 4, 178)], (0.9, 0, 0), 0.15)
    K.slab("secondary", "spine_05", [(-9, -14.6, 146), (9, -14.6, 146), (4, -17.8, 131), (0, -18, 122), (-4, -17.8, 131)], (0, -1.3, 0), 0.3)


# ---------------------------------------------------------------------------------------------- Solaris: the sun knight
def solaris_side(K, P, s, side):
    import math
    p = _pt(s)
    arm, fore, hand, calf = "upperarm" + side, "lowerarm" + side, "hand" + side, "calf" + side
    # Fluted pauldron: a dome of overlapping gold-edged leaves.
    for i in range(3):
        z = 153.5 - i * 5.6
        K.loft("primary", arm, [K.oct(p(23.5 + i * 2.2, 1, z - 4.6), 15 - i, 22 - i * 1.6), K.oct(p(23 + i * 2.2, 1, z), 14 - i, 21 - i * 1.6),
                                K.oct(p(22 + i * 2.2, 1, z + 2.2), 8, 14)], 0.8)
        K.loft("accent", arm, [K.oct(p(23.6 + i * 2.2, 1, z - 5.4), 15.6 - i, 22.6 - i * 1.6), K.oct(p(23.6 + i * 2.2, 1, z - 4.2), 15.6 - i, 22.6 - i * 1.6)], 0.2)
    # Four wing leaves a side, fanned out from the back.
    for i, (deg, length) in enumerate(((70, 58), (46, 64), (20, 56), (-8, 42))):
        a = math.radians(deg)
        d, u = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        def q(along, across, i=i):
            return p(5 + d[0] * along + u[0] * across, 15.5 + i * 1.3 + along * 0.13, 137 + d[1] * along + u[1] * across)
        K.slab("primary", "spine_05", [q(4, -2), q(length * 0.55, -4.6), q(length, 0.8), q(length * 0.6, 3.6), q(4, 2)], (0, 1.1, 0), 0.22)
        K.slab("accent", "spine_05", [q(6, -2.6), q(length * 0.55, -5.6), q(length * 1.03, 0.6), q(length * 0.55, -4.2), q(6, -1.6)], (0, 1.6, 0), 0.12)
        K.slab("glow", "spine_05", [q(9, 0.2), q(length * 0.55, -0.9), q(length * 0.86, 0.6), q(length * 0.55, 0.3)], (0, 1.7, 0), 0.05)
    # Vambrace crest, tasset, greave ridge.
    K.fin("accent", fore, P[fore], P[hand], out=(s, 0.75, 0.35), start=0.05, end=0.9, lift=5.2, height=5.0, width=1.4, sweep=-0.7)
    K.slab("primary", "pelvis", [p(17.6, -8, 101), p(17.6, 8, 101), p(22, 9, 84), p(22.6, 0, 76), p(22, -9, 84)], p(1.5, 0, 0.3), 0.35)
    K.slab("accent", "pelvis", [p(19.4, -2.2, 99), p(19.4, 2.2, 99), p(23.2, 0, 79)], p(1.2, 0, 0.2), 0.12)
    K.slab("accent", calf, [p(11.2, -11, 48), p(13.6, -11, 48), p(14.2, -8.4, 14), p(12.6, -7.6, 14)], (0, -2.2, 0), 0.3)
    # Winged circlet.
    K.slab("accent", "head", [p(8.2, -8, 172), p(9.6, 1, 174.5), p(12.4, 12, 189), p(9.6, 9, 177), p(9.0, 1, 170.5)], p(1.0, 0, 0), 0.2)


def solaris_centre(K, P):
    import math
    # Sun disc on the chest and the halo floating behind the shoulders.
    K.ring("accent", "spine_05", (0, -19.0, 137), (0, 1, 0), 5.0, 1.0)
    K.tube("glow", "spine_05", (0, -17, 137), (0, -19.8, 137), 3.6, 2.9, 24)
    for i in range(12):
        a = 2 * math.pi * i / 12
        d, u = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        r0, r1 = 6.4, 10.4 if i % 2 else 8.8
        K.slab("accent", "spine_05", [(d[0] * r0 + u[0] * 0.8, -18.4, 137 + d[1] * r0 + u[1] * 0.8), (d[0] * r1, -17.6, 137 + d[1] * r1),
                                      (d[0] * r0 - u[0] * 0.8, -18.4, 137 + d[1] * r0 - u[1] * 0.8)], (0, -1.0, 0), 0.1)
    K.ring("accent", "spine_05", (0, 17, 163), (0, 1, 0.06), 20, 1.1, 56)
    K.ring("glow", "spine_05", (0, 17, 163), (0, 1, 0.06), 17.8, 0.55, 56)
    for i in range(16):
        a = 2 * math.pi * i / 16
        d, u = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        r1 = 27 if i % 4 == 0 else 24
        K.slab("accent", "spine_05", [(d[0] * 20.8 + u[0] * 1.2, 17, 163 + d[1] * 20.8 + u[1] * 1.2), (d[0] * r1, 17, 163 + d[1] * r1),
                                      (d[0] * 20.8 - u[0] * 1.2, 17, 163 + d[1] * 20.8 - u[1] * 1.2)], (0, 0.9, 0), 0.1)
    K.slab("primary", "pelvis", [(-6, -14.4, 101), (6, -14.4, 101), (5, -16.4, 84), (0, -17, 70), (-5, -16.4, 84)], (0, -1.2, 0), 0.3)
    K.slab("accent", "pelvis", [(-1.4, -15.4, 99), (1.4, -15.4, 99), (0, -18, 74)], (0, -1.0, 0), 0.12)
    K.slab("accent", "head", [(0, -13.2, 169), (0, -12, 184), (0, -3, 180), (0, 6, 180), (0, -4, 176)], (1.4, 0, 0), 0.22)


# ---------------------------------------------------------------------------------------------- Tempest: living coil
def tempest_side(K, P, s, side):
    p = _pt(s)
    arm, fore, hand, calf = "upperarm" + side, "lowerarm" + side, "hand" + side, "calf" + side
    # Tesla coil on each shoulder: base, copper windings, glowing head.
    K.loft("secondary", arm, [K.oct(p(25, 1, 146), 15, 20), K.oct(p(25, 1, 151), 16, 21), K.oct(p(24.4, 1, 154.5), 9, 12)], 0.7)
    base, tip = (25.5, 2.5, 153), (34, 7, 172)
    def on(t):
        return p(*(a + (b - a) * t for a, b in zip(base, tip)))
    axis = p(8.5, 4.5, 19)
    K.tube("dark", arm, on(0), on(0.95), 1.9, 1.3)
    for k in range(6):
        K.ring("accent", arm, on(0.14 + k * 0.12), axis, 3.0 - k * 0.24, 0.62, 18)
    K.ball("glow", arm, on(1.0), 2.5)
    K.ring("primary", arm, on(0.9), axis, 3.2, 0.5, 20)
    # Coils round the forearm, a lightning-bolt blade.
    for t in (0.3, 0.45, 0.6, 0.75):
        K.along("accent", fore, P[fore], P[hand], [(t, 14.2, 14.2), (t + 0.045, 14.2, 14.2)], 0.25)
        K.along("glow", fore, P[fore], P[hand], [(t + 0.07, 13.0, 13.0), (t + 0.1, 13.0, 13.0)], 0.1)
    K.fin("primary", fore, P[fore], P[hand], out=(s, 0.75, 0.35), start=0.2, end=0.85, lift=6.5, height=5.2, width=1.2, sweep=-0.8)
    # Back capacitor bank.
    K.tube("secondary", "spine_05", p(8.5, 17, 118), p(8.5, 17, 145), 5.0, 5.0, 18)
    for z in (121, 131.5, 142):
        K.ring("accent", "spine_05", p(8.5, 17, z), (0, 0, 1), 5.2, 0.8, 22)
    for z in (126, 136.8):
        K.ring("glow", "spine_05", p(8.5, 17, z), (0, 0, 1), 4.9, 0.55, 22)
    K.ball("glow", "spine_05", p(8.5, 17, 147), 2.6)
    # Lightning-bolt hip plates and calf conductors.
    K.slab("primary", "pelvis", [p(18, -5, 102), p(18, 5, 102), p(20.5, 2.5, 92), p(20.8, 7, 92), p(22.5, -4, 76), p(21.4, -0.5, 88), p(20.8, -6, 88)], p(1.6, 0, 0.3), 0.25)
    K.tube("accent", calf, p(19.8, 1, 40), p(18.6, 1, 16), 1.0, 1.0, 10)
    K.tube("glow", calf, p(19.3, 1, 32), p(19.0, 1, 24), 1.35, 1.35, 10)
    # Forked helmet antennae.
    K.slab("primary", "head", [p(7.6, -5, 173), p(8.6, 1, 174), p(14.5, 8, 186), p(12.4, 7.6, 187), p(16.5, 14, 198), p(9.8, 9, 184), p(11.4, 8.6, 183), p(7.8, 2, 176)], p(0.9, 0, 0), 0.12)


def tempest_centre(K, P):
    # A bolt down the breastplate, core reactor behind.
    K.slab("glow", "spine_05", [(2.8, -17.6, 147), (-3.6, -19.4, 136.5), (0.2, -19.4, 136.5), (-2.6, -19.6, 126), (4.0, -19.2, 139), (0.4, -19.2, 139)], (0, -1.2, 0), 0.05)
    K.ring("accent", "spine_05", (0, 15.5, 133), (0, 1, 0), 4.6, 1.0)
    K.ball("glow", "spine_05", (0, 15.5, 133), 3.4)
    K.slab("secondary", "head", [(0, -13, 174), (0, -9, 182), (0, 8, 185), (0, 10, 178), (0, -2, 178)], (1.2, 0, 0), 0.2)


SIDES = {"Paragon": paragon_side, "Bulwark": bulwark_side, "Phantom": phantom_side, "Solaris": solaris_side, "Tempest": tempest_side}
CENTRE = {"Paragon": paragon_centre, "Bulwark": bulwark_centre, "Phantom": phantom_centre, "Solaris": solaris_centre, "Tempest": tempest_centre}
