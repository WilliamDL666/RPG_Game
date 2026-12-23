"""Builds Paragon's armour as a skinned mesh on the UE5 mannequin skeleton, worn over the painted suit.

  HV_STYLE=<Paragon|Bulwark|Phantom|Solaris|Tempest|apex>  blender.exe -b --python E:/RPG/Scripts/blender_build_hero_armor.py

The suits (colours, helmet faces, hard-surface parts) are described in suit_catalog.py.

Every plate is cut from the mannequin's own surface: the faces of a body region are copied, pushed out along
their normals and given thickness. So the plates fit the body exactly, and because they keep the body's skin
weights they move with it (no gaps opening at the joints, nothing floating). Plates are split into segments by
thin gaps for a manufactured look. Material slots: Armor_Navy, Armor_Silver, Armor_Black, Armor_Gold, Glow_Cyan.

Writes SourceArt/Hero/SKM_Suit_<Name>.fbx (mannequin armature + armour mesh) and preview renders of the suited hero.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

MANNY = "E:/RPG/SourceArt/Toon/SKM_Manny.fbx"
SUITS = "E:/RPG/SourceArt/Suits"
# HV_STYLE=apex builds the APEX robots' shell instead (SourceArt/Apex/SKM_ApexArmor.fbx): full coverage, one red eye slit.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import suit_catalog as catalog

STYLE = os.environ.get("HV_STYLE", "Paragon")
SUIT = catalog.SUITS.get(STYLE)
OUT = "E:/RPG/SourceArt/Apex" if STYLE == "apex" else "E:/RPG/SourceArt/Hero"
MESH_NAME = "SKM_ApexArmor" if STYLE == "apex" else SUIT["mesh"]
os.makedirs(OUT, exist_ok=True)

MATERIALS = {
    "Armor_Navy": ((0.025, 0.05, 0.13), 0.75, 0.28, 0.0),
    "Armor_Silver": ((0.62, 0.65, 0.70), 0.95, 0.22, 0.0),
    "Armor_Black": ((0.012, 0.014, 0.018), 0.6, 0.18, 0.0),
    "Armor_Gold": ((0.85, 0.55, 0.16), 1.0, 0.25, 0.0),
    "Glow_Cyan": ((0.25, 0.85, 1.0), 0.0, 0.3, 12.0),
    "Armor_Gunmetal": ((0.07, 0.075, 0.085), 0.85, 0.32, 0.0),
    "Armor_Hazard": ((0.8, 0.28, 0.03), 0.3, 0.45, 0.0),
    "Armor_Dark": ((0.015, 0.016, 0.02), 0.7, 0.4, 0.0),
    "Glow_Red": ((1.0, 0.08, 0.03), 0.0, 0.3, 12.0),
}

if SUIT:
    MATERIALS = {}
    for role in catalog.ROLES:
        look = SUIT[role]
        MATERIALS[catalog.SLOT[role]] = (look[0], 0.0, 0.3, 12.0) if role == "glow" else (look[0], look[1], look[2], 0.0)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.scale_length = 0.01
bpy.ops.import_scene.fbx(filepath=MANNY)
arm = next(o for o in scene.objects if o.type == "ARMATURE")
body = next(o for o in scene.objects if o.type == "MESH" and o.name.endswith("LOD0"))
for ob in list(scene.objects):
    if ob not in (arm, body):
        bpy.data.objects.remove(ob, do_unlink=True)
for pb in arm.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
P = {b.name: (arm.matrix_world @ b.head_local).copy() for b in arm.data.bones}

materials = {}
for name, (color, metal, rough, glow) in MATERIALS.items():
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    try:
        bsdf.inputs["Coat Weight"].default_value = 0.6 if "Armor" in name else 0.0
    except KeyError:
        pass
    if glow:
        bsdf.inputs["Emission Color"].default_value = (*color, 1)
        bsdf.inputs["Emission Strength"].default_value = glow * 0.25
    materials[name] = m

# Rest-pose world positions, normals and the dominant bone family of every body vertex.
world = body.matrix_world
normal_world = world.to_3x3().inverted().transposed()
mesh = body.data
V = np.array([tuple(world @ v.co) for v in mesh.vertices])
group_names = {g.index: g.name for g in body.vertex_groups}


def family(name):
    """Fold twist and finger bones into the limb they belong to."""
    for key in ("head", "neck", "clavicle", "upperarm", "lowerarm", "thigh", "calf", "ball", "foot", "pelvis"):
        if key in name:
            side = "_l" if name.endswith("_l") else "_r" if name.endswith("_r") else ""
            return key + side
    if name.startswith("spine"):
        return name[:8]
    if any(k in name for k in ("thumb", "index", "middle", "ring", "pinky", "hand")):
        return "hand" + ("_l" if name.endswith("_l") else "_r")
    return name


FAM = []
for v in mesh.vertices:
    best = max(v.groups, key=lambda g: g.weight) if len(v.groups) else None
    FAM.append(family(group_names[best.group]) if best else "")

head_c = P["head"] + Vector((0, -1.0, 9.0))


def side_of(x):
    return "_l" if x > 0 else "_r"


def along(p, a, b):
    """0 at bone a, 1 at bone b."""
    ab = b - a
    return (p - a).dot(ab) / ab.length_squared


# ---------------------------------------------------------------- Regions: face predicates over (centre, normal, families)
def region_rules():
    rules = []

    def add(name, material, offset, thickness, test, gap=None):
        # Lit parts ride on top of the plate under them, so everything grows by the same amount.
        rules.append(dict(name=name, material=catalog.SLOT[SUIT["helmet"] if name == "Helmet" else catalog.PLATE[material]], offset=offset * (0.55 + 0.45 * SUIT["bulk"]),
                          thickness=thickness if "Glow" in material else thickness * SUIT["bulk"], test=test, gap=gap))

    def face_z(c):
        return c.z - head_c.z

    # One shell over the whole head (covering the painted face), a wide visor at eye level on top of it, and a
    # silver faceplate below the visor.
    if True:
        rules.append(dict(name="Under", material=catalog.SLOT["under"], offset=0.12, thickness=0.2, test=lambda c, n, f: "head" not in f and "neck" not in f, gap=None))
    is_visor = lambda c, n, f: "head" in f and catalog.visor(STYLE, face_z(c), c, n)
    add("Helmet", "Armor_Black", 1.2, 0.9, lambda c, n, f: "head" in f or ("neck" in f and c.z > P["head"].z - 3))
    add("Visor", "Glow_Cyan", 2.2, 0.5, is_visor)
    add("Jaw", "Armor_Silver", 2.2, 0.9, lambda c, n, f: "head" in f and n.y < -0.45 and -10.5 < face_z(c) < -5.2 and abs(c.x) < 5.0)
    add("Crest", "Armor_Silver", 1.9, 0.6, lambda c, n, f: "head" in f and abs(c.x) < 1.3 and face_z(c) > 4.0)

    chest_top = P["spine_05"].z + 6
    add("Chest", "Armor_Navy", 1.0, 1.0, lambda c, n, f: f in ("spine_04", "spine_05") and n.y < -0.15 and c.z < chest_top and c.z > P["spine_04"].z - 2,
        gap=("z", P["spine_04"].z + 9, 0.7))
    add("Back", "Armor_Navy", 1.0, 1.0, lambda c, n, f: f in ("spine_04", "spine_05") and n.y > 0.25 and c.z > P["spine_04"].z - 4)
    if STYLE == "Paragon":
        add("Emblem", "Glow_Cyan", 2.2, 0.3, lambda c, n, f: f in ("spine_04", "spine_05") and n.y < -0.5 and abs(c.x) / 3.6 + abs(c.z - (P["spine_05"].z - 4)) / 5.0 < 1.0)
    add("Abs", "Armor_Black", 0.8, 0.8, lambda c, n, f: f in ("spine_01", "spine_02", "spine_03") and n.y < -0.55 and abs(c.x) < 9.5,
        gap=("z", 0.0, 0.6, 4.6))
    add("Belt", "Armor_Silver", 0.9, 0.9, lambda c, n, f: f in ("pelvis", "spine_01") and P["pelvis"].z + 1 < c.z < P["pelvis"].z + 6)

    for s in ("_l", "_r"):
        sh, el, wr = P["upperarm" + s], P["lowerarm" + s], P["hand" + s]
        add("Shoulder" + s, "Armor_Silver", 1.6, 1.3, lambda c, n, f, s=s, sh=sh: (f in ("clavicle" + s, "upperarm" + s))
            and (c - sh).length < 11.5 and (n.z > -0.2), gap=None)
        add("UpperArm" + s, "Armor_Navy", 0.9, 0.8, lambda c, n, f, s=s, sh=sh, el=el: f == "upperarm" + s and 0.35 < along(c, sh, el) < 0.85
            and (Vector((n.x, n.y, 0)).length > 0.3) and n.x * (1 if s == "_l" else -1) > 0.1)
        add("Gauntlet" + s, "Armor_Silver", 0.9, 1.0, lambda c, n, f, s=s, el=el, wr=wr: f == "lowerarm" + s and 0.3 < along(c, el, wr) < 0.97,
            gap=("along", (el, wr), 0.62, 0.035))
        add("WristLight" + s, "Glow_Cyan", 1.95, 0.25, lambda c, n, f, s=s, el=el, wr=wr: f == "lowerarm" + s and 0.88 < along(c, el, wr) < 0.93)
        add("Knuckles" + s, "Armor_Black", 0.7, 0.6, lambda c, n, f, s=s: f == "hand" + s and n.z > 0.35)

        hip, knee, ankle = P["thigh" + s], P["calf" + s], P["foot" + s]
        out = 1 if s == "_l" else -1
        add("ThighFront" + s, "Armor_Navy", 1.0, 1.0, lambda c, n, f, s=s, hip=hip, knee=knee: f == "thigh" + s and 0.15 < along(c, hip, knee) < 0.85 and n.y < -0.2,
            gap=("along", (hip, knee), 0.5, 0.02))
        add("ThighSide" + s, "Armor_Silver", 1.8, 0.9, lambda c, n, f, s=s, hip=hip, knee=knee, out=out: f == "thigh" + s
            and 0.1 < along(c, hip, knee) < 0.75 and n.x * out > 0.55)
        add("ThighBack" + s, "Armor_Navy", 0.9, 0.9, lambda c, n, f, s=s, hip=hip, knee=knee: f == "thigh" + s and 0.3 < along(c, hip, knee) < 0.8 and n.y > 0.35,
            gap=("along", (hip, knee), 0.58, 0.02))
        add("CalfBack" + s, "Armor_Silver", 1.0, 0.9, lambda c, n, f, s=s, knee=knee, ankle=ankle: f == "calf" + s and 0.12 < along(c, knee, ankle) < 0.68 and n.y > 0.35)
        add("Knee" + s, "Armor_Silver", 1.7, 1.2, lambda c, n, f, s=s, knee=knee: f in ("thigh" + s, "calf" + s) and (c - knee).length < 8.5 and n.y < -0.25)
        add("Shin" + s, "Armor_Navy", 1.0, 1.0, lambda c, n, f, s=s, knee=knee, ankle=ankle: f == "calf" + s and 0.18 < along(c, knee, ankle) < 0.82 and n.y < 0.0,
            gap=("along", (knee, ankle), 0.5, 0.02))
        add("ShinLight" + s, "Glow_Cyan", 1.65, 0.25, lambda c, n, f, s=s, knee=knee, ankle=ankle, out=out: f == "calf" + s
            and 0.3 < along(c, knee, ankle) < 0.75 and n.x * out > 0.82)
        add("Boot" + s, "Armor_Silver", 0.8, 0.9, lambda c, n, f, s=s, knee=knee, ankle=ankle: f in ("foot" + s, "ball" + s)
            or (f == "calf" + s and along(c, knee, ankle) > 0.82))
    return rules


def apex_rules():
    """The APEX robot shell: plates everywhere, hazard-orange shoulders and knees, a single red eye slit."""
    rules = []

    def add(name, material, offset, thickness, test, gap=None):
        rules.append(dict(name=name, material=material, offset=offset, thickness=thickness, test=test, gap=gap))

    def face_z(c):
        return c.z - head_c.z

    is_eye = lambda c, n, f: "head" in f and n.y < -0.3 and -3.8 < face_z(c) < -1.9 and abs(c.x) < 6.0
    add("Head", "Armor_Gunmetal", 1.4, 1.0, lambda c, n, f: "head" in f or "neck" in f)
    add("Eye", "Glow_Red", 2.5, 0.4, is_eye)
    add("Torso", "Armor_Gunmetal", 1.1, 1.1, lambda c, n, f: f in ("spine_03", "spine_04", "spine_05"), gap=("z", P["spine_04"].z + 5, 0.7))
    add("Core", "Glow_Red", 2.4, 0.3, lambda c, n, f: f in ("spine_04", "spine_05") and n.y < -0.5 and (Vector((c.x, c.z)) - Vector((0, P["spine_05"].z - 6))).length < 3.2)
    add("Waist", "Armor_Dark", 0.8, 0.8, lambda c, n, f: f in ("spine_01", "spine_02", "pelvis"), gap=("z", 0.0, 0.6, 4.0))
    for s in ("_l", "_r"):
        sh, el, wr = P["upperarm" + s], P["lowerarm" + s], P["hand" + s]
        hip, knee, ankle = P["thigh" + s], P["calf" + s], P["foot" + s]
        add("Shoulder" + s, "Armor_Hazard", 2.2, 1.4, lambda c, n, f, s=s, sh=sh: f in ("clavicle" + s, "upperarm" + s) and (c - sh).length < 12.5 and n.z > -0.3)
        add("UpperArm" + s, "Armor_Dark", 0.9, 0.8, lambda c, n, f, s=s, sh=sh, el=el: f == "upperarm" + s and along(c, sh, el) > 0.3)
        add("Forearm" + s, "Armor_Gunmetal", 1.1, 1.1, lambda c, n, f, s=s: f == "lowerarm" + s, gap=("along", (el, wr), 0.5, 0.03))
        add("Hand" + s, "Armor_Dark", 0.6, 0.6, lambda c, n, f, s=s: f == "hand" + s)
        add("Thigh" + s, "Armor_Gunmetal", 1.1, 1.1, lambda c, n, f, s=s, hip=hip, knee=knee: f == "thigh" + s and along(c, hip, knee) < 0.86,
            gap=("along", (hip, knee), 0.45, 0.02))
        add("Knee" + s, "Armor_Hazard", 1.9, 1.2, lambda c, n, f, s=s, knee=knee: f in ("thigh" + s, "calf" + s) and (c - knee).length < 8.5 and n.y < -0.2)
        add("Shin" + s, "Armor_Gunmetal", 1.1, 1.1, lambda c, n, f, s=s, knee=knee, ankle=ankle: f == "calf" + s and along(c, knee, ankle) > 0.14)
        add("Foot" + s, "Armor_Dark", 0.9, 1.0, lambda c, n, f, s=s: f in ("foot" + s, "ball" + s))
    return rules


def in_gap(c, gap):
    """Thin bands with the faces removed: the panel lines between plate segments."""
    if not gap:
        return False
    if gap[0] == "z":
        if len(gap) == 3:
            return abs(c.z - gap[1]) < gap[2]
        _, start, width, period = gap
        return (c.z % period) < width
    _, (a, b), at, half = gap
    return abs(along(c, a, b) - at) < half


# One clean base surface that every plate is cut from. The body's vertices are split along its UV seams, which left
# false edges in the middle of plates: weld them, then iron out the mannequin's own panel lines (hands and feet keep
# their shape). Bone families travel with the mesh as face data, so they survive welding and subdividing.
FAMILIES = sorted(set(FAM))
base = bmesh.new()
base.from_mesh(mesh)
base.transform(world)
fam_layer = base.faces.layers.int.new("fam")
for face in base.faces:
    fams = [FAM[v.index] for v in face.verts]
    face[fam_layer] = FAMILIES.index(max(sorted(set(fams)), key=fams.count))
bmesh.ops.remove_doubles(base, verts=base.verts, dist=0.02)
soft = [v for v in base.verts if not v.is_boundary and not any(FAMILIES[f[fam_layer]][:4] in ("hand", "foot", "ball") for f in v.link_faces)]
head_only = [v for v in soft if all("head" in FAMILIES[f[fam_layer]] for f in v.link_faces)]
for _ in range(7):
    bmesh.ops.smooth_vert(base, verts=soft, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
for _ in range(14):
    bmesh.ops.smooth_vert(base, verts=head_only, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
base.normal_update()
surface = BVHTree.FromBMesh(base)
base_mesh = bpy.data.meshes.new("ArmorBase")
base.to_mesh(base_mesh)
print("HeroVerse: base %d -> %d verts" % (len(mesh.vertices), len(base.verts)))
base.free()
FINE = ("Visor", "Emblem", "Jaw", "Crest", "WristLight", "ShinLight", "Eye", "Core")

parts = []
# The suits take only the undersuit from here; their plates are drawn in suit_forge.py.
for rule in (apex_rules() if STYLE == "apex" else [r for r in region_rules() if r["name"] == "Under"]):
    bm = bmesh.new()
    bm.from_mesh(base_mesh)
    layer = bm.faces.layers.int["fam"]

    def wanted():
        out = set()
        for face in bm.faces:
            c = face.calc_center_median()
            if rule["test"](c, face.normal, FAMILIES[face[layer]]) and not in_gap(c, rule["gap"]):
                out.add(face)
        return out

    # Refine around the region first, so the cut follows the intended outline instead of the body's big triangles.
    near = wanted()
    if not near:
        print("HeroVerse: region %s is empty" % rule["name"])
        bm.free()
        continue
    for _ in range(2):
        near |= {g for f in near for v in f.verts for g in v.link_faces}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in near], context="FACES")
    whole = rule["name"] == "Under"  # covers everything: no outline worth refining
    if not whole:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=3 if rule["name"].split("_")[0] in FINE else 1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.normal_update()
    keep_set = wanted()
    # Clean the outline: drop triangles that stick out, fill notches.
    for _ in range(4):
        beside = {f: [g for e in f.edges for g in e.link_faces if g is not f] for f in bm.faces}
        keep_set.update([f for f in bm.faces if f not in keep_set and sum(g in keep_set for g in beside[f]) >= 2
                         and not in_gap(f.calc_center_median(), rule["gap"])])
        keep_set.difference_update([f for f in list(keep_set) if sum(g in keep_set for g in beside[f]) < 2])
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep_set], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # Relax the outline: boundary vertices move toward the middle of their boundary neighbours, the band of vertices
    # behind them evens out along with them (or the triangles there would fold), and everything snaps back onto the body.
    bm.normal_update()
    ring_of = {v: [e.other_vert(v) for e in v.link_edges if e.is_boundary] for v in bm.verts if v.is_boundary}
    band, front = set(), set(ring_of)
    for _ in range(6):
        front = {e.other_vert(v) for v in front for e in v.link_edges} - set(ring_of) - band
        band |= front
    around = {v: [e.other_vert(v) for e in v.link_edges] for v in band}
    for step in range(0 if whole else 24 if rule["name"].split("_")[0] in FINE else 45):
        moves = {v: (r[0].co + r[1].co) * 0.5 if len(r) == 2 else sum((e.co for e in r), Vector()) / len(r) for v, r in ring_of.items()}
        moves.update({v: sum((o.co for o in near_v), Vector()) / len(near_v) for v, near_v in around.items()})
        for v, target in moves.items():
            v.co = v.co.lerp(target, 0.5)
        if step % 5 == 4:
            for v in moves:
                hit = surface.find_nearest(v.co)[0]
                if hit:
                    v.co = hit
    for v in list(ring_of) + list(band):
        hit = surface.find_nearest(v.co)[0]
        if hit:
            v.co = hit
    # Push out along the smoothed normals, then give the plate its thickness (outer shell + inner shell + rim).
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * (rule["offset"] + 0.35)  # the smoothed base sits slightly inside the body
    shell = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    new_verts = [e for e in shell["geom"] if isinstance(e, bmesh.types.BMVert)]
    for v in new_verts:
        v.co += v.normal * rule["thickness"]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.transform(world.inverted())
    data = bpy.data.meshes.new(rule["name"])
    bm.to_mesh(data)
    bm.free()
    data.materials.clear()
    data.materials.append(materials[rule["material"]])
    for poly in data.polygons:
        poly.use_smooth = True
        poly.material_index = 0
    ob = bpy.data.objects.new(rule["name"], data)
    scene.collection.objects.link(ob)
    ob.matrix_world = body.matrix_world
    # Copy the body's skin weights onto the plate (nearest body vertex in rest pose).
    from mathutils.kdtree import KDTree
    if "kd" not in globals():
        globals()["kd"] = KDTree(len(V))
        for i, p in enumerate(V):
            kd.insert(Vector(p), i)
        kd.balance()
    for g in body.vertex_groups:
        ob.vertex_groups.new(name=g.name)
    for v in data.vertices:
        p = ob.matrix_world @ v.co
        _, index, _ = kd.find(p)
        for g in mesh.vertices[index].groups:
            ob.vertex_groups[g.group].add([v.index], g.weight, "REPLACE")
    parts.append(ob)
    print("HeroVerse: %-14s %5d faces" % (rule["name"], len(data.polygons)))

# ---------------------------------------------------------------- Wreckage: the same plates as loose static pieces
# Each chunk is baked in body space with its origin on a bone, so the game can put it exactly where the limb was.
if STYLE == "apex" and os.environ.get("HV_CHUNKS"):
    CHUNKS = {"Head": ("head", ("Head", "Eye")), "Torso": ("spine_04", ("Torso", "Core")), "Waist": ("pelvis", ("Waist",))}
    for s in ("_l", "_r"):
        CHUNKS["Shoulder" + s] = ("upperarm" + s, ("Shoulder" + s, "UpperArm" + s))
        CHUNKS["Forearm" + s] = ("lowerarm" + s, ("Forearm" + s, "Hand" + s))
        CHUNKS["Thigh" + s] = ("thigh" + s, ("Thigh" + s,))
        CHUNKS["Shin" + s] = ("calf" + s, ("Knee" + s, "Shin" + s, "Foot" + s))
    by_name = {ob.name: ob for ob in parts}
    os.makedirs(OUT + "/Chunks", exist_ok=True)
    for chunk, (bone, names) in CHUNKS.items():
        copies = []
        for n in names:
            ob = bpy.data.objects.new("tmp_" + n, by_name[n].data.copy())
            scene.collection.objects.link(ob)
            ob.data.transform(Matrix.Translation(-P[bone]) @ body.matrix_world)
            copies.append(ob)
        bpy.ops.object.select_all(action="DESELECT")
        for ob in copies:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = copies[0]
        bpy.ops.object.join()
        ob = copies[0]
        ob.name = ob.data.name = "SM_Wreck_" + chunk
        dec = ob.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = 0.05
        bpy.ops.object.modifier_apply(modifier=dec.name)
        bpy.ops.export_scene.fbx(filepath="%s/Chunks/SM_Wreck_%s.fbx" % (OUT, chunk), use_selection=True, object_types={"MESH"},
                                 apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE")
        print("HeroVerse: chunk %s %d faces" % (chunk, len(ob.data.polygons)))
        bpy.data.objects.remove(ob, do_unlink=True)
    raise SystemExit


# ---------------------------------------------------------------- Hard-surface parts, each fixed to one bone
class Kit:
    """Bevelled closed solids. Points are rest-pose centimetres."""

    def __init__(self):
        self.objects = []

    def solid(self, role, bone, verts, faces, bevel):
        bm = bmesh.new()
        vs = [bm.verts.new(v) for v in verts]
        for f in faces:
            bm.faces.new([vs[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel:
            edges = [e for e in bm.edges if e.calc_face_angle(0) > 0.45]
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
        if bm.calc_volume(signed=True) < 0:
            bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        bm.transform(world.inverted())
        data = bpy.data.meshes.new("part")
        bm.to_mesh(data)
        bm.free()
        data.materials.append(materials[catalog.SLOT[role]])
        ob = bpy.data.objects.new("part", data)
        scene.collection.objects.link(ob)
        ob.matrix_world = body.matrix_world
        ob.vertex_groups.new(name=bone).add(range(len(data.vertices)), 1.0, "REPLACE")
        self.objects.append(ob)

    def loft(self, role, bone, rings, bevel=0.3):
        n, h = len(rings[0]), len(rings) - 1
        faces = [list(range(n))[::-1], list(range(h * n, (h + 1) * n))]
        faces += [[j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i] for j in range(h) for i in range(n)]
        self.solid(role, bone, [v for ring in rings for v in ring], faces, bevel)

    def oct(self, c, w, d, x=Vector((1, 0, 0)), y=Vector((0, 1, 0)), cut=0.32):
        k = 1 - cut
        return [Vector(c) + x * (w * 0.5 * a) + y * (d * 0.5 * b)
                for a, b in ((-k, -1), (k, -1), (1, -k), (1, k), (k, 1), (-k, 1), (-1, k), (-1, -k))]

    def slab(self, role, bone, outline, depth, bevel=0.25):
        self.loft(role, bone, [[Vector(v) for v in outline], [Vector(v) + Vector(depth) for v in outline]], bevel)

    def block(self, role, bone, c, size, bevel=0.25):
        c, (w, d, h) = Vector(c), size
        self.loft(role, bone, [self.oct(c + Vector((0, 0, z)), w, d, cut=0.12) for z in (-h / 2, h / 2)], bevel)

    @staticmethod
    def frame(axis):
        z = Vector(axis).normalized()
        x = z.cross(Vector((0, 0, 1)) if abs(z.z) < 0.9 else Vector((0, 1, 0))).normalized()
        return x, z.cross(x), z

    def tube(self, role, bone, a, b, r0, r1, seg=16):
        a, b = Vector(a), Vector(b)
        x, y, _ = self.frame(b - a)
        self.loft(role, bone, [[c + (x * math.cos(2 * math.pi * i / seg) + y * math.sin(2 * math.pi * i / seg)) * r for i in range(seg)]
                               for c, r in ((a, r0), (b, r1))], 0.12)

    def ball(self, role, bone, c, r, seg=16):
        c = Vector(c)
        self.loft(role, bone, [[c + Vector((math.cos(2 * math.pi * i / seg) * math.sin(t), math.sin(2 * math.pi * i / seg) * math.sin(t), -math.cos(t))) * r
                                for i in range(seg)] for t in (0.2, 0.6, 1.0, 1.4, 1.75, 2.1, 2.5, 2.94)], 0)

    def ring(self, role, bone, c, axis, radius, thick, seg=28):
        c = Vector(c)
        x, y, z = self.frame(axis)
        verts, faces = [], []
        for i in range(seg):
            out = x * math.cos(2 * math.pi * i / seg) + y * math.sin(2 * math.pi * i / seg)
            for k in range(6):
                t = 2 * math.pi * k / 6
                verts.append(c + out * (radius + math.cos(t) * thick) + z * (math.sin(t) * thick))
            faces += [[i * 6 + k, i * 6 + (k + 1) % 6, ((i + 1) % seg) * 6 + (k + 1) % 6, ((i + 1) % seg) * 6 + k] for k in range(6)]
        self.solid(role, bone, verts, faces, 0)

    def along(self, role, bone, a, b, stations, bevel):
        """Octagonal sleeve round a limb: (fraction along it, width, depth) per station."""
        a, b = Vector(a), Vector(b)
        x, y, _ = self.frame(b - a)
        self.loft(role, bone, [self.oct(a.lerp(b, t), w, d, x, y) for t, w, d in stations], bevel)

    def fin(self, role, bone, a, b, out, start, end, lift, height, width, sweep):
        """A blade standing off a limb. sweep leans its tip back (negative) or forward, in blade heights."""
        a, b = Vector(a), Vector(b)
        z = (b - a).normalized()
        o = Vector(out)
        o = (o - z * o.dot(z)).normalized()
        side = z.cross(o) * width
        p0, p1 = a.lerp(b, start), a.lerp(b, end)
        lean = z * (sweep * height)
        outline = [p0 + o * lift, p1 + o * lift, p1 + o * (lift + height * 0.45) + lean * 0.3, p0.lerp(p1, 0.35) + o * (lift + height) + lean]
        self.loft(role, bone, [[v - side * 0.5 for v in outline], [v + side * 0.5 for v in outline]], min(0.2, width * 0.2))


kit = Kit()
if SUIT:
    import suit_forge
    suit_forge.forge(kit, STYLE, surface, P, world, body, materials, catalog.SLOT)
    catalog.build_parts(STYLE, kit, P)

# ---------------------------------------------------------------- Join, bind, export
bpy.ops.object.select_all(action="DESELECT")
for ob in parts:
    ob.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
armor = parts[0]
armor.name = armor.data.name = MESH_NAME
armor.parent = arm
armor.matrix_parent_inverse = arm.matrix_world.inverted()
# Robots come many at a time: thin the shell out (the plates are smooth, so they keep their shape).
ratio = float(os.environ.get("HV_DECIMATE", "0.09" if STYLE == "apex" else "0.14"))
if ratio < 1.0:
    dec = armor.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = ratio
    bpy.context.view_layer.objects.active = armor
    bpy.ops.object.modifier_apply(modifier=dec.name)
def box_uv(ob, whole):
    """UVs for the paint's panel detail: a flat projection along the axis a plate faces most, 32 cm to the tile."""
    m = ob.matrix_world
    turn = m.to_3x3()
    co = [m @ v.co for v in ob.data.vertices]
    layer = ob.data.uv_layers.get("UVMap") or ob.data.uv_layers.new(name="UVMap")
    facing = Vector((0, 0, 0))
    for poly in ob.data.polygons:
        n = turn @ poly.normal
        facing += Vector((abs(n.x), abs(n.y), abs(n.z))) * poly.area
    for poly in ob.data.polygons:
        n = facing if whole else Vector([abs(c) for c in turn @ poly.normal])
        axis = max(range(3), key=lambda k: n[k])
        for li in poly.loop_indices:
            c = co[ob.data.loops[li].vertex_index]
            layer.data[li].uv = ((c.x, c.y, c.z)[(axis + 1) % 3 if axis != 1 else 0] / 32, (c.z if axis != 2 else c.x) / 32)


if SUIT:
    for ob in kit.objects:
        box_uv(ob, True)
    while armor.data.uv_layers:
        armor.data.uv_layers.remove(armor.data.uv_layers[0])
    box_uv(armor, False)
if kit.objects:
    # The hardware joins after the thinning, so its edges stay crisp.
    bpy.ops.object.select_all(action="DESELECT")
    for ob in kit.objects + [armor]:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = armor
    bpy.ops.object.join()
armor.modifiers.new("Armature", "ARMATURE").object = arm
# Weld the duplicated rim verts so the shading is smooth across each plate edge.
print("HeroVerse: armour %d faces, slots %s" % (len(armor.data.polygons), [m.name for m in armor.data.materials]))

body_visible = body
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
armor.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, MESH_NAME + ".fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False, bake_anim=False,
                         use_mesh_modifiers=False, mesh_smooth_type="FACE")
print("HeroVerse: exported armour")

# ---------------------------------------------------------------- Preview: the painted suit plus the armour, lit
for slot, m in enumerate(body.data.materials if STYLE != "apex" else []):
    path = os.path.join(SUITS, "T_Suit_Paragon_%d_D.png" % slot)
    nt = m.node_tree
    nt.nodes.clear()
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path, check_existing=True)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.45
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

scene.render.engine = "CYCLES"
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 640, 900
w = bpy.data.worlds.new("W")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.36, 0.42, 1)
scene.world = w
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens = 60
arm.hide_render = True
lights = []
for name, energy, color in (("Key", 250000.0, (1, 0.95, 0.9)), ("Rim", 220000.0, (0.5, 0.75, 1.0)), ("Fill", 60000.0, (0.8, 0.85, 1))):
    L = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    L.data.energy = energy
    L.data.size = 120
    L.data.color = color
    scene.collection.objects.link(L)
    lights.append(L)
target = Vector((0, 0, 95))


def aim(ob, at):
    ob.rotation_euler = (at - ob.location).to_track_quat("-Z", "Y").to_euler()


def shoot(name, yaw, dist=420, height=110, at=target, lens=60):
    y = math.radians(yaw)
    cam.data.lens = lens
    cam.location = Vector((math.sin(y) * dist, -math.cos(y) * dist, height))
    aim(cam, at)
    for L, (ly, lz) in zip(lights, ((-45, 220), (150, 200), (70, 100))):
        r = math.radians(yaw + ly)
        L.location = Vector((math.sin(r) * 330, -math.cos(r) * 330, lz))
        aim(L, target)
    scene.render.filepath = os.path.join(OUT, "Preview_%s_%s.png" % (STYLE, name))
    bpy.ops.render.render(write_still=True)


views = os.environ.get("HV_VIEWS", "front,three_quarter,back,head").split(",")  # HV_VIEWS=back renders just that one
for name, args in {"front": (0,), "three_quarter": (35,), "back": (180,)}.items():
    if name in views:
        shoot(name, *args)
if "head" in views:
    shoot("head", 25, dist=120, height=165, at=Vector((0, 0, 158)), lens=70)
print("HeroVerse: previews in " + OUT)
