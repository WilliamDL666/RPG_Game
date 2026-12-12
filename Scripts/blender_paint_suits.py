"""Paints hero suit textures for the UE5 mannequin (SKM_Manny_Simple), straight onto its UVs.

  blender.exe -b --python E:/RPG/Scripts/blender_paint_suits.py

How: bake the rest-pose position and normal of every texel of both mannequin material slots
(0 = head/arms/legs, 1 = torso) with Cycles, then colour each texel in numpy from rules over
body regions (nearest bone), patterns (web lines, armour seams, stripes) and decals (eyes,
emblems, arc reactor). Writes SourceArt/Suits/T_Suit_<Hero>_<slot>_D.png (colour) and _MRE.png
(R metallic, G roughness, B emissive mask) plus a preview render per hero.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix

MANNY = "E:/RPG/SourceArt/Toon/SKM_Manny.fbx"
OUT = "E:/RPG/SourceArt/Suits"
SIZE = 2048
os.makedirs(OUT, exist_ok=True)

# --------------------------------------------------------------------------------------------------
# Scene: the mannequin in its rest pose (centimetres, facing -Y)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.scale_length = 0.01
bpy.ops.import_scene.fbx(filepath=MANNY)
arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
body = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o.name.endswith("LOD0"))
for ob in list(bpy.context.scene.objects):
    if ob not in (arm, body):
        bpy.data.objects.remove(ob, do_unlink=True)
for pb in arm.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
P = {b.name: np.array(arm.matrix_world @ b.head_local) for b in arm.data.bones}
print("HeroVerse: slots", [m.name for m in body.data.materials], "verts", len(body.data.vertices))

# --------------------------------------------------------------------------------------------------
# Bake position and normal per texel, per material slot

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 1
scene.cycles.device = "CPU"
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = body
body.select_set(True)


def bake(kind):
    """Returns one float image per slot holding world position ('POS') or normal ('NRM') per texel."""
    images = []
    for i, m in enumerate(body.data.materials):
        img = bpy.data.images.new("%s_%d" % (kind, i), SIZE, SIZE, alpha=True, float_buffer=True)
        img.generated_color = (0, 0, 0, 0)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        emit = nt.nodes.new("ShaderNodeEmission")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(geo.outputs["Position" if kind == "POS" else "Normal"], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.nodes.active = tex
        images.append(img)
    bpy.ops.object.bake(type="EMIT", margin=6, use_clear=True)
    return [np.array(img.pixels[:], dtype=np.float32).reshape(SIZE, SIZE, 4) for img in images]


pos_maps = bake("POS")
nrm_maps = bake("NRM")
print("HeroVerse: baked")

# --------------------------------------------------------------------------------------------------
# Body regions

def seg(a, b):
    return (P[a], P[b])


SEGMENTS = {
    "pelvis": seg("pelvis", "spine_01"), "spine_01": seg("spine_01", "spine_02"), "spine_02": seg("spine_02", "spine_03"),
    "spine_03": seg("spine_03", "spine_04"), "spine_04": seg("spine_04", "spine_05"), "spine_05": seg("spine_05", "neck_01"),
    "neck": seg("neck_01", "head"), "head": (P["head"], P["head"] + np.array([0, 0, 20.0])),
}
for s in ("l", "r"):
    tip = P["hand_" + s] + (P["hand_" + s] - P["lowerarm_" + s]) / np.linalg.norm(P["hand_" + s] - P["lowerarm_" + s]) * 12
    SEGMENTS.update({
        "clavicle_" + s: seg("clavicle_" + s, "upperarm_" + s), "upperarm_" + s: seg("upperarm_" + s, "lowerarm_" + s),
        "lowerarm_" + s: seg("lowerarm_" + s, "hand_" + s), "hand_" + s: (P["hand_" + s], tip),
        "thigh_" + s: seg("thigh_" + s, "calf_" + s), "calf_" + s: seg("calf_" + s, "foot_" + s),
        "foot_" + s: (P["foot_" + s], P["ball_" + s] + np.array([0, -8.0, 0])),
    })
NAMES = list(SEGMENTS)


def nearest_segment(p):
    """Index into NAMES of the closest bone segment, plus distance along it (cm) and the closest point."""
    best = np.full(len(p), 1e9)
    idx = np.zeros(len(p), dtype=np.int32)
    along = np.zeros(len(p))
    foot = np.zeros_like(p)
    for i, n in enumerate(NAMES):
        a, b = SEGMENTS[n]
        ab = b - a
        t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-6), 0, 1)
        q = a + t[:, None] * ab
        d = np.linalg.norm(p - q, axis=1)
        better = d < best
        best[better] = d[better]
        idx[better] = i
        along[better] = (t * np.linalg.norm(ab))[better]
        foot[better] = q[better]
    return idx, along, foot


def lines(value, period, width):
    """1 near multiples of `period` (a stripe `width` wide), 0 elsewhere; soft edges."""
    d = np.abs((value / period + 0.5) % 1.0 - 0.5) * period
    return np.clip(1.0 - (d - width * 0.5) / 0.35, 0, 1)


def ellipse(x, z, cx, cz, rx, rz, angle=0.0):
    c, s = math.cos(angle), math.sin(angle)
    dx, dz = x - cx, z - cz
    u, v = dx * c + dz * s, -dx * s + dz * c
    return (u / rx) ** 2 + (v / rz) ** 2


def mix(base, color, amount):
    return base * (1 - amount[:, None]) + np.array(color)[None, :] * amount[:, None]


# --------------------------------------------------------------------------------------------------
# Hero rules: each fills colour (linear RGB), metallic, roughness and emissive for the texels it gets.

HEAD_C = P["head"] + np.array([0, -1.0, 9.0])  # roughly the centre of the skull


def web_pattern(p, center, pole=np.array([0, -1.0, 0]), spokes=14, ring=5.0, width=0.32):
    """Spider-Man's web: meridians radiating from `pole` around `center`, plus concentric rings."""
    d = p - center
    r = np.linalg.norm(d, axis=1) + 1e-6
    u = np.cross(pole, [0, 0, 1.0]); u /= np.linalg.norm(u)
    w = np.cross(pole, u)
    polar = np.arccos(np.clip((d @ pole) / r, -1, 1))
    az = np.arctan2(d @ w, d @ u)
    arc = az * r * np.sin(polar)
    spoke = lines(az * spokes / (2 * math.pi), 1.0, width / np.maximum(r * np.sin(polar) * 2 * math.pi / spokes, 0.5))
    rings = lines(polar * r, ring, width)
    return np.maximum(spoke, rings)


def limb_web(along, angle_arc):
    return np.maximum(lines(along, 6.0, 0.3), lines(angle_arc, 4.5, 0.3))


def limb_angle(p, foot, name):
    """Arc length around a limb (cm), for longitudinal lines."""
    a, b = SEGMENTS[name]
    axis = (b - a) / np.linalg.norm(b - a)
    ref = np.cross(axis, [0, -1.0, 0]); ref /= max(np.linalg.norm(ref), 1e-6)
    ref2 = np.cross(axis, ref)
    v = p - foot
    return np.arctan2(v @ ref2, v @ ref) * np.linalg.norm(v, axis=1)


def paint(hero, p, n, idx, along, foot):
    names = np.array(NAMES)[idx]
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    count = len(p)
    col = np.zeros((count, 3)); metal = np.zeros(count); rough = np.full(count, 0.5); emis = np.zeros(count)
    is_head = (names == "head") | ((names == "neck") & (z > 158))
    is_torso = np.isin(names, ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck"]) & ~is_head
    is_upper = np.char.startswith(names, "upperarm") | np.char.startswith(names, "clavicle")
    is_fore = np.char.startswith(names, "lowerarm")
    is_hand = np.char.startswith(names, "hand")
    is_thigh = np.char.startswith(names, "thigh")
    is_calf = np.char.startswith(names, "calf")
    is_foot = np.char.startswith(names, "foot")
    front = n[:, 1] < -0.35

    # Arc length around whichever limb each texel belongs to (for limb patterns).
    around = np.zeros(count)
    for name in NAMES:
        sel = idx == NAMES.index(name)
        if sel.any() and name not in ("head", "neck") and not name.startswith(("pelvis", "spine")):
            around[sel] = limb_angle(p[sel], foot[sel], name)

    face_x, face_z = x, z - HEAD_C[2]

    if hero == "SpiderMan":
        RED, BLUE, BLACK, WHITE = (0.55, 0.02, 0.025), (0.02, 0.06, 0.32), (0.01, 0.01, 0.012), (0.9, 0.9, 0.9)
        red = is_head | is_hand | is_fore | (is_torso & ((np.abs(x) < 10) | (z > 133))) | (is_calf & (z < 38)) | is_foot
        red |= is_upper & (n[:, 2] > 0.1)
        red |= is_torso & (z > 93) & (z < 99)  # belt line
        col[:] = BLUE
        col[red] = RED
        rough[:] = 0.45
        # Web lines over all the red.
        web = np.zeros(count)
        web[is_head] = web_pattern(p[is_head], HEAD_C, spokes=16, ring=3.4, width=0.28)
        tor = red & is_torso
        web[tor] = web_pattern(p[tor], np.array([0, 0, 130.0]), spokes=18, ring=5.0)
        limb = red & ~is_head & ~is_torso
        web[limb] = limb_web(along[limb], around[limb])
        col = mix(col, BLACK, web * red)
        # Big white eye lenses with black rims.
        for s in (1, -1):
            e = ellipse(face_x, face_z, 3.2 * s, 2.2, 2.6, 3.5, math.radians(28 * s))
            on = is_head & (y < HEAD_C[1] - 4)
            col = mix(col, BLACK, ((e < 1.55) & on).astype(float))
            col = mix(col, WHITE, ((e < 1.0) & on).astype(float))
            rough[(e < 1.0) & on] = 0.2
        # Spider emblem on chest and back.
        chest = is_torso & (np.abs(y) > 6)
        spider = (ellipse(x, z, 0, 128, 1.6, 3.4) < 1) | (ellipse(x, z, 0, 133, 1.1, 1.3) < 1)
        for ang, length in ((40, 9), (15, 8), (-15, 8), (-40, 9)):
            for s in (1, -1):
                a = math.radians(ang)
                tt = np.clip((x * s * math.cos(a) + (z - 129.5) * math.sin(a)) / length, 0, 1)
                dist = np.hypot(x * s - tt * length * math.cos(a), (z - 129.5) - tt * length * math.sin(a))
                spider |= (dist < 0.45) & (tt > 0.05)
        col = mix(col, BLACK, (chest & spider & front).astype(float))
        col = mix(col, RED, (chest & spider & (n[:, 1] > 0.35)).astype(float))

    elif hero == "IronMan":
        RED, GOLD, DARK, CYAN = (0.42, 0.015, 0.02), (0.75, 0.45, 0.08), (0.04, 0.03, 0.03), (0.35, 0.85, 1.0)
        col[:] = RED
        metal[:] = 0.9
        rough[:] = 0.28
        gold = is_fore | (is_torso & front & (np.abs(x) < 10) & (z > 101) & (z < 124)) | (is_thigh & front & (np.abs(x) > 6))
        gold |= is_head & (y < HEAD_C[1] - 3) & (face_z < 7) & (face_z > -9) & (np.abs(face_x) < 6.5)  # faceplate
        gold |= (is_calf & front & (z > 38) & (z < 50))  # knee plates
        col[gold] = GOLD
        # Armour seams: rings along limbs, horizontal bands on the torso, outline of the faceplate.
        seams = np.zeros(count)
        limbs = ~is_head & ~is_torso
        seams[limbs] = lines(along[limbs], 9.0, 0.35)
        seams[is_torso] = lines(z[is_torso], 7.5, 0.3) * (np.abs(x[is_torso]) > 10)
        col = mix(col, DARK, seams * 0.9)
        # Eye slits and mouth line on the faceplate.
        for s in (1, -1):
            slit = (ellipse(face_x, face_z, 2.9 * s, 2.0, 1.8, 0.45, math.radians(-12 * s)) < 1) & is_head & (y < HEAD_C[1] - 4)
            col[slit] = CYAN
            emis[slit] = 1.0
        mouth = is_head & (y < HEAD_C[1] - 4) & (np.abs(face_z + 5.5) < 0.25) & (np.abs(face_x) < 3)
        col[mouth] = DARK
        # Arc reactor and palm repulsors glow.
        reactor = is_torso & front & (ellipse(x, z, 0, 135, 3.4, 3.4) < 1)
        ring = is_torso & front & (ellipse(x, z, 0, 135, 4.6, 4.6) < 1) & ~reactor
        col[ring] = (0.6, 0.6, 0.65)
        col[reactor] = CYAN
        emis[reactor] = 1.0
        palm = is_hand & (n[:, 2] < -0.6)
        col[palm] = CYAN
        emis[palm] = 0.8

    elif hero == "Hulk":
        GREEN, DARKG, PURPLE, BLACK, WHITE = (0.09, 0.28, 0.05), (0.04, 0.14, 0.025), (0.17, 0.03, 0.22), (0.015, 0.015, 0.015), (0.85, 0.85, 0.8)
        # Skin darkens in hollows and toward the extremities a touch.
        shade = np.clip(0.75 + 0.25 * n[:, 2], 0.6, 1.0)
        col[:] = np.array(GREEN)[None, :] * shade[:, None]
        rough[:] = 0.6
        hem = 66 + 3.5 * np.sin(np.arctan2(y, x) * 9) + 2.0 * np.sin(np.arctan2(y, x) * 23)
        shorts = (np.isin(names, ["pelvis", "spine_01"]) & (z < 103)) | (is_thigh & (z > hem))
        col[shorts] = PURPLE
        rough[shorts] = 0.85
        # Torn edge darker.
        edge = is_thigh & (np.abs(z - hem) < 0.8)
        col[edge] = (0.08, 0.01, 0.1)
        hair = is_head & ((face_z > 5.5) | ((y > HEAD_C[1] + 2) & (face_z > -2)))
        col[hair] = BLACK
        rough[hair] = 0.8
        for s in (1, -1):
            brow = is_head & (y < HEAD_C[1] - 4) & (ellipse(face_x, face_z, 3.3 * s, 4.0, 3.0, 0.9, math.radians(-18 * s)) < 1)
            col[brow] = DARKG
            eye = is_head & (y < HEAD_C[1] - 4) & (ellipse(face_x, face_z, 3.0 * s, 2.0, 1.5, 0.75) < 1)
            col[eye] = WHITE
        lips = is_head & (y < HEAD_C[1] - 4) & (ellipse(face_x, face_z, 0, -5.5, 2.6, 0.45) < 1)
        col[lips] = DARKG

    elif hero == "CaptainAmerica":
        BLUE, NAVY, RED, WHITE, SKIN, BROWN, SILVER = (0.03, 0.08, 0.38), (0.015, 0.03, 0.14), (0.5, 0.02, 0.03), (0.85, 0.85, 0.85), (0.62, 0.38, 0.27), (0.18, 0.08, 0.03), (0.55, 0.57, 0.6)
        col[:] = BLUE
        rough[:] = 0.5
        # Darker side panels on the torso.
        side = is_torso & (np.abs(x) > 12)
        col[side] = NAVY
        stripes = is_torso & front & (z > 99) & (z < 120)
        stripe_red = ((np.floor((x + 40) / 3.2)).astype(int) % 2) == 0
        col[stripes & stripe_red] = RED
        col[stripes & ~stripe_red] = WHITE
        # Five-point star: even-odd point-in-polygon test against its 10 corners.
        cx, cz, R = 0.0, 133.0, 5.5
        corners = [(cx + (R if i % 2 == 0 else R * 0.42) * math.cos(math.pi / 2 + i * math.pi / 5),
                    cz + (R if i % 2 == 0 else R * 0.42) * math.sin(math.pi / 2 + i * math.pi / 5)) for i in range(10)]
        inside = np.zeros(count, dtype=bool)
        for i in range(10):
            (x1, z1), (x2, z2) = corners[i], corners[(i + 1) % 10]
            crosses = ((z1 > z) != (z2 > z)) & (x < (x2 - x1) * (z - z1) / (z2 - z1 + 1e-9) + x1)
            inside ^= crosses
        star = is_torso & front & inside
        col[star] = WHITE
        belt = is_torso & (z > 95) & (z < 99)
        col[belt] = BROWN
        buckle = belt & front & (np.abs(x) < 3)
        col[buckle] = SILVER
        metal[buckle] = 0.9
        gloves = is_hand | (is_fore & (along > np.array([np.linalg.norm(SEGMENTS[nm][1] - SEGMENTS[nm][0]) for nm in names[is_fore]]).mean() * 0.55 if is_fore.any() else is_fore))
        col[gloves] = RED
        boots = (is_calf & (z < 40)) | is_foot
        col[boots] = RED
        rough[boots | gloves] = 0.4
        # Helmet with an open face, a white "A" and little wings.
        face = is_head & (y < HEAD_C[1] - 3) & (face_z < 4.5)
        col[face] = SKIN
        rough[face] = 0.6
        for s in (1, -1):
            eye = is_head & (y < HEAD_C[1] - 4) & (ellipse(face_x, face_z, 3.0 * s, 2.4, 1.3, 1.0) < 1)
            col[eye] = (0.95, 0.95, 0.95)
            pupil = is_head & (y < HEAD_C[1] - 4) & (ellipse(face_x, face_z, 3.0 * s, 2.4, 0.6, 0.6) < 1)
            col[pupil] = (0.02, 0.03, 0.08)
            wing = is_head & (np.abs(x) > 6.5) & (np.sign(x) == s) & (ellipse(y - HEAD_C[1], face_z, 0.5, 4.0, 4.0, 2.2) < 1)
            col[wing] = WHITE
        a_mark = is_head & (y < HEAD_C[1] - 3) & (face_z > 6) & (face_z < 11.5)
        a_shape = (np.abs(np.abs(face_x) - (11.5 - face_z) * 0.33) < 0.5) | ((np.abs(face_z - 7.8) < 0.45) & (np.abs(face_x) < 1.4))
        col[a_mark & a_shape] = WHITE

    elif hero == "Paragon":
        # The player's own hero: dark tech suit, navy shoulders, pale gauntlets and boots, glowing cyan trim and visor.
        BASE, NAVY, PALE, CYAN, SILVER = (0.018, 0.022, 0.035), (0.03, 0.075, 0.22), (0.72, 0.75, 0.8), (0.2, 0.85, 1.0), (0.5, 0.52, 0.56)
        col[:] = BASE
        rough[:] = 0.42
        chevron = 124.0 - np.abs(x) * 0.7  # the navy yoke ends in a V on chest and back
        yoke = (is_torso & (z > chevron)) | is_upper
        col[yoke] = NAVY
        trim = is_torso & (np.abs(z - chevron) < 0.55)
        fore_len = np.array([np.linalg.norm(SEGMENTS[nm][1] - SEGMENTS[nm][0]) for nm in names])
        gauntlet = is_hand | (is_fore & (along > fore_len * 0.35))
        boots = (is_calf & (z < 36)) | is_foot
        col[gauntlet | boots] = PALE
        metal[gauntlet | boots] = 0.55
        rough[gauntlet | boots] = 0.3
        trim |= is_fore & (np.abs(along - fore_len * 0.35) < 0.5)
        trim |= is_calf & (np.abs(z - 36.4) < 0.5)
        # A thin light line down the outside of each leg.
        side = (is_thigh | (is_calf & (z > 37))) & (n[:, 0] * np.sign(x) > 0.94)
        trim |= side
        belt = is_torso & (z > 95) & (z < 98)
        col[belt] = SILVER
        metal[belt] = 0.9
        # Chest emblem: a diamond ring with a core.
        d = np.abs(x) / 4.6 + np.abs(z - 134.0) / 6.2
        emblem = is_torso & front & (((d > 0.7) & (d < 1.0)) | (d < 0.34))
        trim |= emblem
        col[trim] = CYAN
        emis[trim] = 1.0
        # Mask: one wide glowing visor, a pale crest over the top, a lighter jaw plate.
        jaw = is_head & (y < HEAD_C[1] - 3) & (face_z < 0.0)
        col[jaw] = (0.06, 0.07, 0.09)
        crest = is_head & (np.abs(x) < 1.1) & (face_z > 4.6)
        col[crest] = PALE
        visor = is_head & (y < HEAD_C[1] - 2.5) & (np.abs(face_z - 2.2) < 1.7 - np.abs(face_x) * 0.08) & (np.abs(face_x) < 7.2)
        col[visor] = CYAN
        emis[visor] = 1.0
        rough[visor] = 0.15

    return col, metal, rough, emis


# --------------------------------------------------------------------------------------------------
# Paint all heroes, both slots

def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def save_png(path, rgb, alpha=None):
    img = bpy.data.images.new(os.path.basename(path), SIZE, SIZE, alpha=True)
    px = np.ones((SIZE, SIZE, 4), dtype=np.float32)
    px[..., :3] = rgb
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


# HV_HEROES=Paragon repaints just one.
HEROES = os.environ.get("HV_HEROES", "SpiderMan,IronMan,Hulk,CaptainAmerica,Paragon").split(",")
regions = []
for slot in range(len(pos_maps)):
    pm, nm = pos_maps[slot], nrm_maps[slot]
    covered = pm[..., 3].ravel() > 0.5
    p = pm[..., :3].reshape(-1, 3)[covered].astype(np.float64)
    nr = nm[..., :3].reshape(-1, 3)[covered].astype(np.float64)
    nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-6)
    idx, along, foot = nearest_segment(p)
    regions.append((covered, p, nr, idx, along, foot))
    print("HeroVerse: slot %d covers %d texels" % (slot, covered.sum()))

for hero in HEROES:
    for slot, (covered, p, nr, idx, along, foot) in enumerate(regions):
        col, metal, rough, emis = paint(hero, p, nr, idx, along, foot)
        rgb = np.zeros((SIZE * SIZE, 3), dtype=np.float32)
        mre = np.zeros((SIZE * SIZE, 3), dtype=np.float32)
        rgb[covered] = to_srgb(col)
        mre[covered, 0], mre[covered, 1], mre[covered, 2] = metal, rough, emis
        save_png(os.path.join(OUT, "T_Suit_%s_%d_D.png" % (hero, slot)), rgb.reshape(SIZE, SIZE, 3))
        save_png(os.path.join(OUT, "T_Suit_%s_%d_MRE.png" % (hero, slot)), mre.reshape(SIZE, SIZE, 3))
    print("HeroVerse: painted " + hero)

# --------------------------------------------------------------------------------------------------
# Preview: front and back renders with the new colour maps

scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "TEXTURE"
scene.render.resolution_x, scene.render.resolution_y = 600, 900
scene.render.film_transparent = True
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 200
arm.hide_render = True
for hero in HEROES:
    for slot, m in enumerate(body.data.materials):
        nt = m.node_tree
        nt.nodes.clear()
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(OUT, "T_Suit_%s_%d_D.png" % (hero, slot)), check_existing=False)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        nt.nodes.active = tex
    for view, loc, rot in (("front", (0, -400, 95), (math.radians(90), 0, 0)), ("back", (0, 400, 95), (math.radians(90), 0, math.radians(180)))):
        cam.location, cam.rotation_euler = loc, rot
        scene.render.filepath = os.path.join(OUT, "Preview_%s_%s.png" % (hero, view))
        bpy.ops.render.render(write_still=True)
print("HeroVerse: suits done")
