"""Builds the giant mech as hard-surface parts on the UE mannequin skeleton: modern, realistic styling.

  blender.exe -b --python E:/RPG/Scripts/blender_build_mech.py

A dark load-bearing frame (struts, joints, pistons) carries layered armor plates with panel lines, vents,
sensors and light strips. Every part is its own closed solid bound to exactly one bone, so nothing stretches
or sticks together when it moves, and every mannequin animation plays on it without retargeting.
Needs SourceArt/Toon/SKM_Manny.fbx (Scripts/export_mannequin.py). Centimetres, facing -Y, like the mannequin.
Writes SourceArt/MechBuilt/SKM_MechBuilt.fbx and preview renders next to it. Material slots are named
Mech_<Name>; import_built_mech.py makes the matching Unreal materials.
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

MANNY = "E:/RPG/SourceArt/Toon/SKM_Manny.fbx"
OUT_DIR = "E:/RPG/SourceArt/MechBuilt"
os.makedirs(OUT_DIR, exist_ok=True)

# name: (colour, metallic, roughness, glow)
MATERIALS = {
    "Armor": ((0.52, 0.55, 0.58), 0.35, 0.42, 0.0),      # painted ceramic-grey plating
    "ArmorDark": ((0.10, 0.115, 0.135), 0.55, 0.40, 0.0),  # gunmetal secondary plating
    "Frame": ((0.028, 0.03, 0.035), 0.95, 0.45, 0.0),     # bare dark structure and joints
    "Steel": ((0.55, 0.56, 0.58), 1.00, 0.22, 0.0),       # polished piston rods, barrels
    "Hazard": ((0.85, 0.36, 0.04), 0.30, 0.50, 0.0),      # small warning markings
    "Glass": ((0.015, 0.03, 0.045), 0.90, 0.06, 0.0),     # canopy and sensor lenses
    "GlowCyan": ((0.25, 0.85, 1.00), 0.0, 0.3, 14.0),
    "GlowOrange": ((1.00, 0.45, 0.10), 0.0, 0.3, 12.0),
}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.01
bpy.ops.import_scene.fbx(filepath=MANNY)
arm = next(o for o in scene.objects if o.type == "ARMATURE")
for ob in list(scene.objects):
    if ob is not arm:
        bpy.data.objects.remove(ob, do_unlink=True)
P = {b.name: (arm.matrix_world @ b.head_local).copy() for b in arm.data.bones}

materials = {}
for name, (color, metallic, roughness, glow) in MATERIALS.items():
    m = bpy.data.materials.new("Mech_" + name)
    m.diffuse_color = (*color, 1.0)
    m.metallic = metallic
    m.roughness = roughness
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if glow > 0:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = glow * 0.35  # preview only; Unreal gets its own glow value
    materials[name] = m

parts = []
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
FRONT = -Y


# --------------------------------------------------------------------------------------------------
# Building blocks

def finish(bm, name, material, bone, bevel=0.8, panel=0.0):
    """Optional recessed panel lines on the big faces, bevelled edges, smooth shading with hard creases,
    then an object bound wholly to one bone."""
    if panel > 0:
        big = sorted(bm.faces, key=lambda f: f.calc_area(), reverse=True)[:4]
        big = [f for f in big if f.calc_area() > panel * panel * 60]
        if big:
            grooves = bmesh.ops.inset_individual(bm, faces=big, thickness=panel, depth=0.0)
            bmesh.ops.inset_individual(bm, faces=big, thickness=panel * 0.35, depth=-panel * 0.4)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", profile=0.6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for edge in bm.edges:
        edge.smooth = len(edge.link_faces) == 2 and edge.calc_face_angle(0.0) < math.radians(32)
    for face in bm.faces:
        face.smooth = True
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(materials[material])
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    ob.vertex_groups.new(name=bone).add([v.index for v in mesh.vertices], 1.0, "REPLACE")
    parts.append(ob)
    return ob


def frame(a, b):
    """Axes for a part running from a to b: local Z along it, local Y pointing backward (+Y world) and local X to the
    mech's left (+X world), each as far as the direction allows. (May be mirrored; normals are recalculated.)"""
    z = (b - a).normalized()
    y = Y - z * Y.dot(z)
    if y.length < 0.2:
        y = Z - z * Z.dot(z)
    y.normalize()
    x = X - z * X.dot(z) - y * X.dot(y)
    if x.length < 0.2:
        x = z.cross(y)
    x.normalize()
    return Matrix((x, y, z)).transposed()


def block(name, material, bone, a, b, near, far, bevel=0.8, grow=(0.0, 0.0), shift=(0.0, 0.0), far_shift=None, panel=0.0):
    """A tapered box from a to b. near/far are (width, depth) at each end; grow extends past the ends; shift moves it
    in its own frame (x = toward the mech's left, y = backward); far_shift skews the far end for sloped armor."""
    rot = frame(a, b)
    length = (b - a).length
    far_shift = shift if far_shift is None else far_shift
    bm = bmesh.new()
    corners = []
    for z, (w, d), (ox, oy) in ((-grow[0], near, shift), (length + grow[1], far, far_shift)):
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            corners.append(bm.verts.new(a + rot @ Vector((sx * w * 0.5 + ox, sy * d * 0.5 + oy, z))))
    for quad in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        bm.faces.new([corners[i] for i in quad])
    return finish(bm, name, material, bone, bevel, panel)


def box(name, material, bone, center, size, bevel=0.8, taper=(1.0, 1.0), panel=0.0, lean=(0.0, 0.0)):
    """Upright box; taper scales the top face in X and Y; lean shifts the top (x, backward)."""
    half_z = size[2] * 0.5
    return block(name, material, bone, center - Z * half_z, center + Z * half_z, (size[0], size[1]),
                 (size[0] * taper[0], size[1] * taper[1]), bevel, far_shift=lean, panel=panel)


def drum(name, material, bone, center, axis, radius, length, sides=18, bevel=0.4, end_radius=None):
    """A cylinder or cone frustum (joints, barrels, nozzles, bolts) centred on a point."""
    axis = Vector(axis).normalized()
    rot = frame(center - axis, center + axis)
    end_radius = radius if end_radius is None else end_radius
    bm = bmesh.new()
    rings = []
    for z, r in ((-length * 0.5, radius), (length * 0.5, end_radius)):
        rings.append([bm.verts.new(center + rot @ Vector((math.cos(2 * math.pi * i / sides) * r, math.sin(2 * math.pi * i / sides) * r, z)))
                      for i in range(sides)])
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[1])))
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((rings[0][j], rings[0][i], rings[1][i], rings[1][j]))
    return finish(bm, name, material, bone, bevel)


def rod(name, material, bone, a, b, radius, sides=10):
    return drum(name, material, bone, (a + b) * 0.5, b - a, radius, (b - a).length, sides=sides, bevel=0.15)


def piston(name, bone, a, b, radius=1.6):
    """Hydraulic cylinder: a dark sleeve over a polished rod. Both ends ride on the same bone."""
    mid = a.lerp(b, 0.55)
    rod(name + "Sleeve", "Frame", bone, a, mid, radius)
    rod(name + "Rod", "Steel", bone, mid, b, radius * 0.55)


def vents(name, bone, center, across, up, out, width, height, count=4):
    """A recessed grille: a dark backing with slats."""
    across, up, out = Vector(across).normalized(), Vector(up).normalized(), Vector(out).normalized()
    block(name + "Back", "Frame", bone, center - up * height * 0.5, center + up * height * 0.5, (width, 1.2), (width, 1.2), bevel=0.2)
    for i in range(count):
        at = center + up * ((i + 0.5) / count - 0.5) * height + out * 0.9
        block(name + "Slat", "ArmorDark", bone, at - across * width * 0.46, at + across * width * 0.46, (height / count * 0.5, 1.6),
              (height / count * 0.5, 1.6), bevel=0.15)


def bolts(bone, center, across, up, out, width, height, radius=0.9):
    for sx in (-1, 1):
        for sz in (-1, 1):
            drum("Bolt", "Frame", bone, center + Vector(across) * sx * width * 0.5 + Vector(up) * sz * height * 0.5, out, radius, 0.8, sides=6, bevel=0.1)


# --------------------------------------------------------------------------------------------------
# Torso: frame core, layered chest, canopy, backpack

pelvis, chest, head, neck = P["pelvis"], P["spine_05"], P["head"], P["neck_01"]
waist = (pelvis + chest) * 0.5

box("PelvisCore", "Frame", "pelvis", pelvis + Z * 1, (30, 22, 16), taper=(0.85, 0.9))
box("PelvisArmor", "Armor", "pelvis", pelvis + FRONT * 12 + Z * 1, (22, 5, 15), taper=(0.6, 1.0), panel=1.0)
box("Codpiece", "ArmorDark", "pelvis", pelvis + FRONT * 12.5 + Z * -11, (9, 6, 12), taper=(1.6, 1.0))
box("RearSkirt", "ArmorDark", "pelvis", pelvis + Y * 12 + Z * -3, (24, 4, 18), taper=(0.75, 1.0), panel=1.0)
for s in (1, -1):
    box("HipArmor", "Armor", "pelvis", pelvis + X * s * 19 + Z * -1, (7, 22, 19), taper=(1.0, 0.75), panel=1.0, lean=(s * 2.5, 0))
    drum("HipActuator", "Frame", "pelvis", pelvis + X * s * 14 + Z * 0, X, 7.5, 6)

# Waist: stacked abdominal segments around a spine column, so the torso can twist and bend.
drum("SpineColumn", "Frame", "spine_02", waist + Z * -3, Z, 7, 28, sides=14)
for k in range(3):
    box("AbPlate", "ArmorDark", "spine_02", waist + FRONT * 8 + Z * (-12 + 8.5 * k), (20 + 4 * k, 5, 7), taper=(1.08, 1.0), bevel=0.6)
    for s in (1, -1):
        box("FlankPlate", "ArmorDark", "spine_02", waist + X * s * (11 + 1.5 * k) + Z * (-12 + 8.5 * k), (4, 16, 7), bevel=0.6)
for s in (1, -1):
    piston("WaistPiston", "spine_02", waist + X * s * 8 + Y * 7 + Z * -15, waist + X * s * 9 + Y * 9 + Z * 12, 1.4)

# Chest: a wedge that is deepest and widest at the shoulders.
cc = chest + Z * -7
block("ChestCore", "Frame", "spine_05", cc - Z * 17, cc + Z * 17, (38, 26), (56, 34), bevel=1.2)
# Front armor in three pieces: a sloped upper glacis either side of the canopy, and a lower plate.
block("ChestLower", "Armor", "spine_05", cc + FRONT * 15 + Z * -17, cc + FRONT * 20 + Z * -1, (34, 5), (46, 6), bevel=0.8, panel=1.2)
for s in (1, -1):
    block("ChestGlacis", "Armor", "spine_05", cc + X * s * 17 + FRONT * 20 + Z * -1, cc + X * s * 20 + FRONT * 15 + Z * 19, (20, 6), (22, 7),
          bevel=0.9, panel=1.2)
    vents("ChestIntake", "spine_05", cc + X * s * 18 + FRONT * 23.4 + Z * 3, X, Z, FRONT, 12, 7, count=4)
    box("SideArmor", "ArmorDark", "spine_05", cc + X * s * 29 + Z * 2, (5, 26, 26), taper=(1.0, 1.15), panel=1.0)
    box("Hazard", "Hazard", "spine_05", cc + X * s * 23 + FRONT * 21.2 + Z * 15, (7, 1, 1.6), bevel=0.15)
# Canopy: dark glass in a frame, with the reactor light below it.
block("CanopyFrame", "ArmorDark", "spine_05", cc + FRONT * 20 + Z * 0, cc + FRONT * 14 + Z * 20, (15, 6), (13, 8), bevel=0.8)
block("Canopy", "Glass", "spine_05", cc + FRONT * 22 + Z * 2, cc + FRONT * 17 + Z * 18, (11, 3), (9.5, 3), bevel=0.5)
drum("ReactorHousing", "Frame", "spine_05", cc + FRONT * 21.5 + Z * -9, Y, 5.2, 4, sides=24)
drum("Reactor", "GlowCyan", "spine_05", cc + FRONT * 23.4 + Z * -9, Y, 3.6, 1, sides=24, bevel=0.2)
# Shoulder yoke the arms hang from, and collar armor.
drum("ShoulderYoke", "Frame", "spine_05", chest + Z * 3, X, 6.5, 70, sides=16)
for s in (1, -1):
    block("Collar", "Armor", "spine_05", chest + X * s * 8 + Z * 9, chest + X * s * 26 + Z * 13, (14, 26), (10, 20), bevel=0.9, panel=1.0)

# Backpack: reactor housing with two vectoring thrusters and a sensor mast.
back = cc + Y * 22 + Z * 4
box("BackCore", "ArmorDark", "spine_05", back, (30, 14, 36), taper=(0.85, 0.9), panel=1.2)
vents("BackVent", "spine_05", back + Y * 7.4 + Z * 6, X, Z, Y, 18, 10, count=5)
for s in (1, -1):
    pod = back + X * s * 21 + Y * 3 + Z * -2
    block("ThrusterPod", "Armor", "spine_05", pod + Z * 16, pod + Z * -14, (13, 15), (10, 12), bevel=1.0, panel=1.0)
    drum("ThrusterBell", "Frame", "spine_05", pod + Z * -19, -Z, 4.5, 9, end_radius=6.5, sides=20)
    drum("ThrusterGlow", "GlowOrange", "spine_05", pod + Z * -22.5, Z, 5, 1, bevel=0.15)
    box("Stabilizer", "ArmorDark", "spine_05", pod + X * s * 8 + Y * 5 + Z * 14, (2, 12, 26), taper=(1.0, 0.35), bevel=0.4)
rod("SensorMast", "Frame", "spine_05", back + X * -12 + Z * 18, back + X * -12 + Z * 48, 0.7, sides=8)
box("SensorHead", "ArmorDark", "spine_05", back + X * -12 + Z * 44, (2.4, 4, 5), bevel=0.3)

# Head: a small sensor unit sunk between the collars.
hc = head + Z * 6
drum("Neck", "Frame", "neck_01", (neck + head) * 0.5, Z, 5, 9, sides=14)
box("HeadCore", "ArmorDark", "head", hc, (13, 17, 11), taper=(0.8, 0.85), bevel=1.0)
block("Brow", "Armor", "head", hc + FRONT * 5 + Z * 4, hc + Y * 9 + Z * 7, (14, 3.5), (11, 3), bevel=0.6)
box("Faceplate", "Armor", "head", hc + FRONT * 8 + Z * -3.5, (9, 3, 5), taper=(1.25, 1.0), bevel=0.5)
box("Visor", "GlowCyan", "head", hc + FRONT * 8.8 + Z * 1.2, (11, 1.4, 1.8), bevel=0.3)
for s in (1, -1):
    drum("EarSensor", "Frame", "head", hc + X * s * 7.2 + Z * 0.5, X, 3.2, 2.5, sides=14)
    drum("EarLens", "Glass", "head", hc + X * s * 8.5 + Z * 0.5, X, 2.0, 0.6, sides=14, bevel=0.1)
rod("HeadAntenna", "Frame", "head", hc + X * 6 + Y * 5 + Z * 4, hc + X * 7 + Y * 8 + Z * 22, 0.45, sides=6)

# --------------------------------------------------------------------------------------------------
# Arms and legs

for side in ("l", "r"):
    s = 1 if P["upperarm_" + side].x > 0 else -1
    out = X * s
    shoulder, elbow, wrist = P["upperarm_" + side], P["lowerarm_" + side], P["hand_" + side]
    upper, fore, hand_b, clav = "upperarm_" + side, "lowerarm_" + side, "hand_" + side, "clavicle_" + side
    arm_dir = (elbow - shoulder).normalized()
    fore_dir = (wrist - elbow).normalized()
    fore_rot = frame(elbow, wrist)
    # In a limb's own frame, +x is the mech's left, so "outward" flips with the side.
    o = s

    # Pauldron: sloped layered shoulder armor with a missile rack on top.
    drum("ShoulderBall", "Frame", upper, shoulder, Y, 8.5, 15, sides=20)
    block("Pauldron", "Armor", clav, shoulder + out * -4 + Z * 13, shoulder + out * 17 + Z * 5, (28, 9), (22, 8), bevel=1.1, panel=1.3)
    block("PauldronSkirt", "ArmorDark", clav, shoulder + out * 13 + Z * 8, shoulder + out * 19 + Z * -9, (24, 5), (18, 4), bevel=0.8, panel=1.0)
    block("PauldronStripe", "Hazard", clav, shoulder + out * 2 + Z * 13.4 + FRONT * 12.6, shoulder + out * 13 + Z * 9.2 + FRONT * 10.4, (1.6, 1), (1.6, 1), bevel=0.15)
    rack = shoulder + out * 3 + Y * 4 + Z * 19
    box("MissileRack", "ArmorDark", clav, rack, (15, 20, 8), bevel=0.7, panel=0.9)
    for row in range(2):
        for col in range(3):
            tube = rack + FRONT * 10.2 + X * (col - 1) * 4.4 + Z * (row - 0.5) * 3.6
            drum("MissileTube", "Frame", clav, tube, Y, 1.7, 1.2, sides=12, bevel=0.12)
            drum("MissileTip", "Hazard", clav, tube + FRONT * 0.4, Y, 1.1, 0.8, sides=12, bevel=0.1, end_radius=0.5)

    # Upper arm: structural strut with armor on the outside.
    rod("UpperStrut", "Frame", upper, shoulder + arm_dir * 6, elbow - arm_dir * 5, 5.2, sides=14)
    block("UpperArmor", "Armor", upper, shoulder, elbow, (5, 15), (4.5, 12), bevel=0.8, grow=(-9, -8), shift=(o * 6.5, 0), panel=1.0)
    block("UpperInner", "ArmorDark", upper, shoulder, elbow, (4, 12), (4, 10), bevel=0.6, grow=(-11, -9), shift=(-o * 5.5, 0))
    piston("BicepPiston", upper, shoulder + arm_dir * 9 + Y * 6, elbow - arm_dir * 6 + Y * 5.5, 1.3)
    drum("Elbow", "Frame", fore, elbow, Y, 6.5, 15, sides=20)
    drum("ElbowCap", "Steel", fore, elbow, Y, 3, 16, sides=12, bevel=0.2)

    # Forearm: weapon housing with armor shell and twin cannon barrels.
    block("ForearmCore", "Frame", fore, elbow, wrist, (13, 14), (14, 15), bevel=0.9, grow=(-6, -1))
    block("ForearmShell", "Armor", fore, elbow, wrist, (6, 17), (7, 19), bevel=0.9, grow=(-5, 1), shift=(o * 7.5, 0), panel=1.2)
    block("ForearmTop", "ArmorDark", fore, elbow, wrist, (14, 5), (15, 5), bevel=0.7, grow=(-8, -2), shift=(0, -8.5), panel=0.9)
    block("ForearmLight", "GlowCyan", fore, elbow, wrist, (0.7, 1.6), (0.7, 1.6), bevel=0.12, grow=(-10, -5), shift=(o * 10.8, 0))
    gun = (elbow + wrist) * 0.5 + fore_rot @ Vector((0, 10.5, 0))
    block("GunHousing", "ArmorDark", fore, gun - fore_dir * 12, gun + fore_dir * 6, (9, 6), (9, 6), bevel=0.6, panel=0.8)
    for k in (-1, 1):
        barrel = gun + fore_rot @ Vector((k * 2.3, 0.4, 0))
        rod("Barrel", "Steel", fore, barrel + fore_dir * 4, barrel + fore_dir * 21, 1.5, sides=12)
        drum("Muzzle", "Frame", fore, barrel + fore_dir * 21, fore_dir, 2.0, 3, sides=12, bevel=0.15)
    drum("WristRing", "Frame", hand_b, wrist, fore_dir, 6, 3.5, sides=20)

    # Hand: palm, three fingers and a thumb, all solid with the hand bone.
    finger_root = P.get("middle_01_" + side, wrist + fore_dir * 9)
    hand_dir = (finger_root - wrist).normalized()
    hand_rot = frame(wrist, finger_root)
    block("Palm", "Frame", hand_b, wrist, finger_root, (5.5, 11), (5, 12), bevel=0.6, grow=(-1.5, 1))
    block("HandGuard", "Armor", hand_b, wrist, finger_root, (2.2, 10), (2.2, 10), bevel=0.4, grow=(-1, 0.5), shift=(o * 3.6, 0), panel=0.6)
    for k in (-1, 0, 1):
        base = finger_root + hand_rot @ Vector((0, k * 3.7, 0.8))
        knuckle = base + hand_dir * 5.5
        curl = (hand_dir * 0.75 + hand_rot @ Vector((-o * 0.65, 0, 0))).normalized()
        block("FingerA", "ArmorDark", hand_b, base, knuckle, (3.2, 3.2), (3, 3), bevel=0.3)
        drum("FingerJoint", "Frame", hand_b, knuckle, hand_rot @ Vector((0, 1, 0)), 1.7, 3.3, sides=10, bevel=0.1)
        block("FingerB", "ArmorDark", hand_b, knuckle, knuckle + curl * 5, (3, 3), (2.4, 2.6), bevel=0.3)
    thumb = wrist + hand_dir * 3 + hand_rot @ Vector((-o * 1.5, -6.5, 0))
    block("Thumb", "ArmorDark", hand_b, thumb, thumb + (hand_dir + hand_rot @ Vector((-o * 0.7, -0.5, 0))).normalized() * 7, (3.2, 3.2), (2.4, 2.4), bevel=0.3)

    # ---- Leg ----
    hip, knee, ankle = P["thigh_" + side], P["calf_" + side], P["foot_" + side]
    thigh, calf, foot = "thigh_" + side, "calf_" + side, "foot_" + side
    thigh_dir, shin_dir = (knee - hip).normalized(), (ankle - knee).normalized()

    drum("HipBall", "Frame", thigh, hip, X, 8, 13, sides=20)
    rod("ThighStrut", "Frame", thigh, hip + thigh_dir * 5, knee - thigh_dir * 5, 6.2, sides=14)
    block("ThighFront", "Armor", thigh, hip, knee, (17, 7), (13, 6), bevel=1.0, grow=(-6, -8), shift=(0, -8.5), panel=1.3)
    block("ThighSide", "Armor", thigh, hip, knee, (5, 17), (4.5, 13), bevel=0.9, grow=(-9, -9), shift=(o * 9, 0), panel=1.1)
    block("ThighRear", "ArmorDark", thigh, hip, knee, (13, 5), (11, 5), bevel=0.7, grow=(-10, -9), shift=(0, 8))
    piston("HamstringPiston", thigh, hip + thigh_dir * 10 + Y * 9.5 + out * -3, knee - thigh_dir * 6 + Y * 8 + out * -3, 1.5)
    drum("Knee", "Frame", calf, knee, X, 7.5, 17, sides=20)
    drum("KneePin", "Steel", calf, knee, X, 3, 18.5, sides=12, bevel=0.2)
    block("KneeGuard", "Armor", calf, knee + FRONT * 8.5 + Z * 7, knee + FRONT * 10.5 + Z * -9, (12, 5), (10, 4), bevel=0.8, panel=0.9)

    # Greave: large shin armor flaring toward the ankle, with a booster on the calf.
    block("ShinCore", "Frame", calf, knee, ankle, (13, 14), (14, 16), bevel=0.9, grow=(-7, -3))
    block("Greave", "Armor", calf, knee, ankle, (16, 7), (21, 9), bevel=1.1, grow=(-11, 0), shift=(0, -8.5), far_shift=(0, -10), panel=1.4)
    block("GreaveSide", "Armor", calf, knee, ankle, (5, 16), (6, 20), bevel=0.9, grow=(-10, 1), shift=(o * 9, 0), far_shift=(o * 11.5, 0), panel=1.1)
    block("GreaveInner", "ArmorDark", calf, knee, ankle, (4, 14), (4.5, 17), bevel=0.7, grow=(-11, 0), shift=(-o * 8.5, 0), far_shift=(-o * 10, 0))
    block("ShinLight", "GlowCyan", calf, knee, ankle, (0.7, 1.6), (0.7, 1.6), bevel=0.12, grow=(-16, -9), shift=(o * 11.7, -2), far_shift=(o * 14.1, -2))
    block("CalfBooster", "ArmorDark", calf, knee, ankle, (12, 9), (14, 11), bevel=0.9, grow=(-9, -7), shift=(0, 12), panel=1.0)
    booster = knee.lerp(ankle, 0.82) + Y * 13
    drum("BoosterBell", "Frame", calf, booster, shin_dir, 3.6, 5, end_radius=4.8, sides=16)
    drum("BoosterGlow", "GlowOrange", calf, booster + shin_dir * 2.6, shin_dir, 3.6, 0.6, bevel=0.1)
    for k in (-1, 1):
        piston("AnklePiston", calf, knee.lerp(ankle, 0.55) + Y * 4 + X * k * 6.5, ankle + Y * 6 + X * k * 6.5 + Z * 1, 1.2)

    # Foot: sole, split toe armor, heel spur and ankle guard.
    drum("Ankle", "Frame", foot, ankle, X, 5.8, 17, sides=18)
    ground = Vector((ankle.x, ankle.y, 0.0))
    box("Sole", "Frame", foot, ground + FRONT * 5 + Z * 2.2, (17, 34, 4.4), taper=(0.92, 0.95), bevel=0.7)
    for k in (-1, 1):
        block("Toe", "Armor", foot, ground + X * k * 4.6 + FRONT * 8 + Z * 9, ground + X * k * 5 + FRONT * 24 + Z * 4.5, (8.4, 7), (8.6, 4.5),
              bevel=0.8, panel=0.9)
    box("Instep", "ArmorDark", foot, ground + FRONT * 5 + Z * 7.5, (15, 14, 7), taper=(0.8, 0.8), bevel=0.8)
    block("HeelSpur", "Armor", foot, ground + Y * 8 + Z * 9, ground + Y * 15 + Z * 3.5, (11, 6), (9, 5), bevel=0.7, panel=0.8)
    for k in (-1, 1):
        box("AnkleGuard", "Armor", foot, ankle + X * k * 9.6 + Z * 1, (2.5, 13, 12), taper=(1.0, 0.7), bevel=0.6, panel=0.8)

# --------------------------------------------------------------------------------------------------
# Join, bind, export

bpy.ops.object.select_all(action="DESELECT")
for ob in parts:
    ob.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
mech = parts[0]
mech.name = mech.data.name = "SKM_MechBuilt"
mech.parent = arm
mech.modifiers.new("Armature", "ARMATURE").object = arm

counts = {}
for poly in mech.data.polygons:
    key = mech.data.materials[poly.material_index].name
    counts[key] = counts.get(key, 0) + 1
tris = sum(len(p.vertices) - 2 for p in mech.data.polygons)
print("HeroVerse: mech built from %d parts: %d verts, %d triangles, slots %s" % (len(parts), len(mech.data.vertices), tris, counts))

out = os.path.join(OUT_DIR, "SKM_MechBuilt.fbx")
bpy.ops.export_scene.fbx(filepath=out, use_selection=False, object_types={"ARMATURE", "MESH"}, apply_unit_scale=True,
                         apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False, bake_anim=False, use_mesh_modifiers=False,
                         mesh_smooth_type="EDGE")
print("HeroVerse: exported " + out)

# --------------------------------------------------------------------------------------------------
# Preview renders with real lighting: rest pose from four sides, then a pose to show the parts move as solid pieces.

scene.render.engine = "CYCLES"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 720, 960
scene.render.film_transparent = False
scene.view_settings.view_transform = "Filmic" if "Filmic" in [i.identifier for i in type(scene.view_settings).bl_rna.properties["view_transform"].enum_items] else scene.view_settings.view_transform
world = bpy.data.worlds.new("World")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.045, 0.055, 0.07, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
scene.world = world
floor = bpy.data.meshes.new("Floor")
floor.from_pydata([(-900, -900, 0), (900, -900, 0), (900, 900, 0), (-900, 900, 0)], [], [(0, 1, 2, 3)])
floor_ob = bpy.data.objects.new("Floor", floor)
floor_mat = bpy.data.materials.new("Floor")
floor_mat.use_nodes = True
floor_bsdf = next(n for n in floor_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
floor_bsdf.inputs["Base Color"].default_value = (0.05, 0.055, 0.06, 1.0)
floor_bsdf.inputs["Roughness"].default_value = 0.35
floor.materials.append(floor_mat)
scene.collection.objects.link(floor_ob)
lights = []
for name, kind, energy, size, color in (("Key", "AREA", 900000.0, 260.0, (1.0, 0.96, 0.9)), ("Rim", "AREA", 700000.0, 200.0, (0.6, 0.8, 1.0)),
                                        ("Fill", "AREA", 220000.0, 400.0, (0.8, 0.88, 1.0))):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.size = size
    data.color = color
    light = bpy.data.objects.new(name, data)
    scene.collection.objects.link(light)
    lights.append(light)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens = 70
cam.data.clip_end = 5000
arm.hide_render = True
TARGET = Vector((0, 0, 96))


def aim(ob, at):
    ob.rotation_euler = (at - ob.location).to_track_quat("-Z", "Y").to_euler()


def shoot(name, yaw_deg, pitch_deg=4.0, distance=470.0):
    def around(yaw, pitch, dist):
        y, p = math.radians(yaw_deg + yaw), math.radians(pitch)
        return TARGET + Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))) * dist
    cam.location = around(0, pitch_deg, distance)
    aim(cam, TARGET)
    for light, (yaw, pitch, dist) in zip(lights, ((-40, 35, 520), (150, 30, 520), (60, 10, 600))):  # key, rim, fill
        light.location = around(yaw, pitch, dist)
        aim(light, TARGET)
    scene.render.filepath = os.path.join(OUT_DIR, "Preview_%s.png" % name)
    bpy.ops.render.render(write_still=True)


shoot("front", 0)
shoot("three_quarter", 35, 8)
shoot("side", 90)
shoot("back", 180)

bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")


def turn(bone_name, axis, degrees):
    bone = arm.pose.bones[bone_name]
    pivot = bone.head.copy()
    bone.matrix = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(degrees), 4, axis) @ Matrix.Translation(-pivot) @ bone.matrix
    bpy.context.view_layer.update()


turn("upperarm_r", "X", -70)
turn("lowerarm_r", "X", -40)
turn("upperarm_l", "X", 35)
turn("thigh_l", "X", -35)
turn("calf_l", "X", 45)
turn("thigh_r", "X", 20)
turn("spine_03", "Z", 18)
bpy.ops.object.mode_set(mode="OBJECT")
shoot("pose", 40, 6)
print("HeroVerse: previews in " + OUT_DIR)
