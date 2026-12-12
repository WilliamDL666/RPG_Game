"""Builds a cartoon hero on the UE mannequin skeleton, so every mannequin animation plays on it as-is.

  blender.exe -b --python E:/RPG/Scripts/blender_build_toon_hero.py -- <Hero> <output.fbx>
  Hero: SpiderMan | IronMan | Hulk | CaptainAmerica

Needs SourceArt/Toon/SKM_Manny.fbx (Scripts/export_mannequin.py). Everything is in centimeters and the
character faces -Y, as the mannequin does. The body is a skin-modifier tube along the bones, plus a big
cartoon head, mitten hands and per-hero details; weights blend between nearby bone segments.
Material slots are named Toon_<Color> (lit paint) or Glow_<Color> (emissive); import_toon_hero.py
creates matching Unreal materials. A black inverted-hull outline is added as slot Toon_Outline.
"""
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERO, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
MANNY = "E:/RPG/SourceArt/Toon/SKM_Manny.fbx"

PALETTE = {
    "Red": (0.75, 0.04, 0.05), "Blue": (0.05, 0.12, 0.5), "White": (0.9, 0.9, 0.9), "Black": (0.02, 0.02, 0.02),
    "Gold": (0.85, 0.6, 0.15), "Green": (0.18, 0.5, 0.12), "Purple": (0.3, 0.08, 0.4), "Skin": (0.85, 0.6, 0.45),
    "Navy": (0.04, 0.08, 0.3), "DarkRed": (0.45, 0.02, 0.03), "Cyan": (0.4, 0.9, 1.0), "Outline": (0.0, 0.0, 0.0),
    "Brown": (0.25, 0.12, 0.05), "DarkGreen": (0.08, 0.28, 0.06), "Silver": (0.6, 0.62, 0.66),
}

# Body bulk per hero: torso, arm, leg and head scale.
BULK = {
    "SpiderMan": dict(torso=1.0, arm=1.0, leg=1.0, head=1.0, hand=1.0),
    "IronMan": dict(torso=1.15, arm=1.2, leg=1.15, head=1.0, hand=1.15),
    "Hulk": dict(torso=1.45, arm=1.6, leg=1.35, head=0.95, hand=1.5),
    "CaptainAmerica": dict(torso=1.1, arm=1.1, leg=1.05, head=1.0, hand=1.05),
}[HERO]

# --------------------------------------------------------------------------------------------------
# Scene and skeleton

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"
bpy.context.scene.unit_settings.scale_length = 0.01
bpy.ops.import_scene.fbx(filepath=MANNY)
arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
for ob in list(bpy.context.scene.objects):
    if ob is not arm:
        bpy.data.objects.remove(ob, do_unlink=True)
for pose_bone in arm.pose.bones:
    pose_bone.matrix_basis = Matrix.Identity(4)
P = {b.name: (arm.matrix_world @ b.head_local).copy() for b in arm.data.bones}


def mat(name):
    """Material slot by palette name; Glow_ prefix for emissive ones."""
    full = name if name.startswith(("Toon_", "Glow_")) else "Toon_" + name
    m = bpy.data.materials.get(full)
    if not m:
        m = bpy.data.materials.new(full)
        color = (*PALETTE[full.split("_", 1)[1]], 1.0)
        m.diffuse_color = color
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = color
        if full.startswith("Glow_"):
            bsdf.inputs["Emission Color"].default_value = color
            bsdf.inputs["Emission Strength"].default_value = 5.0
    return m


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def assign(ob, material):
    ob.data.materials.clear()
    ob.data.materials.append(material)
    return ob


# --------------------------------------------------------------------------------------------------
# Body: one skin-modifier tube along the bone chains

def body_nodes():
    s = BULK
    toe = lambda side: P["ball_" + side] + Vector((0, -7, 0))
    nodes = {
        # name: (position, radius x, radius y)
        "pelvis": (P["pelvis"] + Vector((0, 0, -3)), 17 * s["torso"], 12 * s["torso"]),
        "waist": (P["spine_02"], 15 * s["torso"], 11 * s["torso"]),
        "ribs": (P["spine_04"], 20 * s["torso"], 13 * s["torso"]),
        "chest": (P["spine_05"] + Vector((0, -1, -2)), 24 * s["torso"], 14 * s["torso"]),
        "neck": (P["neck_02"], 7 * s["torso"], 7 * s["torso"]),
    }
    for side in ("l", "r"):
        sign = 1 if side == "l" else -1
        hand_dir = (P["hand_" + side] - P["lowerarm_" + side]).normalized()
        nodes.update({
            "shoulder_" + side: (P["upperarm_" + side] + Vector((-1 * sign, 0, 1)), 8.5 * s["arm"], 8.5 * s["arm"]),
            "bicep_" + side: (P["upperarm_" + side].lerp(P["lowerarm_" + side], 0.5), 6.8 * s["arm"], 6.4 * s["arm"]),
            "elbow_" + side: (P["lowerarm_" + side], 5.4 * s["arm"], 5.4 * s["arm"]),
            "forearm_" + side: (P["lowerarm_" + side].lerp(P["hand_" + side], 0.35), 5.9 * s["arm"], 5.5 * s["arm"]),
            "wrist_" + side: (P["hand_" + side] - hand_dir * 1.5, 4.2 * s["arm"], 4.2 * s["arm"]),
            "hip_" + side: (P["thigh_" + side] + Vector((0, 0, -2)), 10.5 * s["leg"], 10.5 * s["leg"]),
            "quad_" + side: (P["thigh_" + side].lerp(P["calf_" + side], 0.4) + Vector((0, -1, 0)), 10.8 * s["leg"], 10.2 * s["leg"]),
            "knee_" + side: (P["calf_" + side], 7 * s["leg"], 7 * s["leg"]),
            "shin_" + side: (P["calf_" + side].lerp(P["foot_" + side], 0.3) + Vector((0, 1.2, 0)), 7.8 * s["leg"], 8.2 * s["leg"]),
            "ankle_" + side: (P["foot_" + side] + Vector((0, 0, 1)), 6 * s["leg"], 6 * s["leg"]),
            "ball_" + side: (P["ball_" + side] + Vector((0, 0, 3.5)), 6.5 * s["leg"], 4.2 * s["leg"]),
            "toe_" + side: (toe(side) + Vector((0, -1, 3.5)), 5.5 * s["leg"], 3.8 * s["leg"]),
        })
    edges = [("pelvis", "waist"), ("waist", "ribs"), ("ribs", "chest"), ("chest", "neck")]
    for side in ("l", "r"):
        edges += [("chest", "shoulder_" + side), ("shoulder_" + side, "bicep_" + side), ("bicep_" + side, "elbow_" + side),
                  ("elbow_" + side, "forearm_" + side), ("forearm_" + side, "wrist_" + side),
                  ("pelvis", "hip_" + side), ("hip_" + side, "quad_" + side), ("quad_" + side, "knee_" + side),
                  ("knee_" + side, "shin_" + side), ("shin_" + side, "ankle_" + side),
                  ("ankle_" + side, "ball_" + side), ("ball_" + side, "toe_" + side)]
    return nodes, edges


def build_body():
    nodes, edges = body_nodes()
    names = list(nodes)
    me = bpy.data.meshes.new("Body")
    me.from_pydata([nodes[n][0] for n in names], [(names.index(a), names.index(b)) for a, b in edges], [])
    ob = link(bpy.data.objects.new("Body", me))
    ob.modifiers.new("Skin", "SKIN")
    for i, n in enumerate(names):
        me.skin_vertices[0].data[i].radius = (nodes[n][1], nodes[n][2])
    me.skin_vertices[0].data[names.index("pelvis")].use_root = True
    sub = ob.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 2
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    return ob


def ellipsoid(name, center, radii, material, segments=24):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments // 2, radius=1.0)
    bmesh.ops.scale(bm, vec=radii, verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return assign(link(bpy.data.objects.new(name, me)), material)


def ellipsoid_along(name, a, b, radius, material, bulge=1.0, segments=20):
    """An ellipsoid stretched between points a and b (a muscle or a limb plate)."""
    axis = b - a
    ob = ellipsoid(name, Vector(), (radius, radius * bulge, axis.length * 0.5), material, segments)
    rot = Vector((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix().to_4x4()
    ob.data.transform(Matrix.Translation((a + b) * 0.5) @ rot)
    return ob


def ring(name, center, axis, radius, thickness, material, segments=28):
    """A torus around `axis` (a cuff, belt or collar)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    minor = 8
    rows = []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        row = []
        for j in range(minor):
            b = 2 * math.pi * j / minor
            r = radius + thickness * math.cos(b)
            row.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, thickness * math.sin(b))))
        rows.append(row)
    for i in range(segments):
        for j in range(minor):
            bm.faces.new((rows[i][j], rows[(i + 1) % segments][j], rows[(i + 1) % segments][(j + 1) % minor], rows[i][(j + 1) % minor]))
    rot = Vector((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix()
    bmesh.ops.rotate(bm, cent=Vector(), matrix=rot, verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return assign(link(bpy.data.objects.new(name, me)), material)


def tube(name, points, radius, material, sides=5):
    """A thin tube through `points` (web lines, seams)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(points):
        d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        u = d.orthogonal().normalized()
        w = d.cross(u)
        rings.append([bm.verts.new(p + (u * math.cos(2 * math.pi * k / sides) + w * math.sin(2 * math.pi * k / sides)) * radius)
                      for k in range(sides)])
    for i in range(len(rings) - 1):
        for k in range(sides):
            bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][(k + 1) % sides], rings[i][(k + 1) % sides]))
    bm.to_mesh(me)
    bm.free()
    return assign(link(bpy.data.objects.new(name, me)), material)


def box(name, center, size, material, rotation=Matrix.Identity(3)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.rotate(bm, cent=Vector(), matrix=rotation, verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    return assign(link(bpy.data.objects.new(name, me)), material)


def disc(name, center, radius, depth, material, normal=Vector((0, -1, 0)), segments=32, points=0, inner=0.4):
    """Flat cylinder (or a star with `points` tips) facing `normal`."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    if points:
        ring = []
        for i in range(points * 2):
            a = math.pi / 2 + i * math.pi / points
            r = radius if i % 2 == 0 else radius * inner
            ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, 0)))
        face = bm.faces.new(ring)
        ext = bmesh.ops.extrude_face_region(bm, geom=[face])
        bmesh.ops.translate(bm, vec=(0, 0, depth), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
    else:
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius, radius2=radius, depth=depth)
    rot = Vector((0, 0, 1)).rotation_difference(normal).to_matrix()
    bmesh.ops.rotate(bm, cent=Vector(), matrix=rot, verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    return assign(link(bpy.data.objects.new(name, me)), material)


# --------------------------------------------------------------------------------------------------
# Build the base figure

body = build_body()
head_center = P["head"] + Vector((0, -2.5, 11)) * BULK["head"]
head_r = 15.0 * BULK["head"]
head = ellipsoid("Head", head_center, (head_r * 0.92, head_r * 0.95, head_r * 1.05), mat("Red"))
hands = {}
thumbs = {}
for side in ("l", "r"):
    d = (P["hand_" + side] - P["lowerarm_" + side]).normalized()
    sign = 1 if side == "l" else -1
    hands[side] = ellipsoid("Hand_" + side, P["hand_" + side] + d * 4.5, Vector((5.4, 4.6, 6.8)) * BULK["hand"], mat("Red"))
    # Thumb pointing forward and in.
    thumbs[side] = ellipsoid_along("Thumb_" + side, P["hand_" + side] + d * 2 + Vector((-1.5 * sign, -3.5, 0)) * BULK["hand"],
                                   P["hand_" + side] + d * 6 + Vector((-2.5 * sign, -6.0, 0)) * BULK["hand"], 1.9 * BULK["hand"], mat("Red"))

# Muscle shapes over the tube body: chest, shoulders, traps. They're painted and skinned like the body.
muscles = []
chest_z = P["spine_05"].z - 4
for sign in (1, -1):
    muscles.append(ellipsoid("Pec%d" % sign, Vector((8.5 * sign * BULK["torso"], P["spine_05"].y - 8.5 * BULK["torso"], chest_z)),
                             Vector((9.5, 3.6, 7.0)) * BULK["torso"], mat("Red")))
    side = "l" if sign == 1 else "r"
    muscles.append(ellipsoid("Delt%d" % sign, P["upperarm_" + side] + Vector((2 * sign, 0, 1.5)), Vector((8.0, 8.0, 8.5)) * BULK["arm"], mat("Red")))
muscles.append(ellipsoid("Traps", P["neck_01"] + Vector((0, 2, -3)), Vector((14, 7, 6)) * BULK["torso"], mat("Red")))


def surface(target, x, z, y_from=-200.0):
    """First hit on `target` casting from the front (-Y) toward +Y at (x, z)."""
    deps = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(target, deps)
    hit, normal, _, _ = tree.ray_cast(Vector((x, y_from, z)), Vector((0, 1, 0)))
    return (hit, normal) if hit else (Vector((x, -10, z)), Vector((0, -1, 0)))


def nearest_bone_name(pt):
    best, best_d = None, 1e9
    for name, (a, b) in SEGMENTS.items():
        d = segment_distance(pt, a, b)
        if d < best_d:
            best, best_d = name, d
    return best


def segment_distance(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-6)))
    return (p - (a + ab * t)).length


SEGMENTS = {
    "pelvis": (P["pelvis"], P["spine_01"]), "spine_01": (P["spine_01"], P["spine_02"]),
    "spine_02": (P["spine_02"], P["spine_03"]), "spine_03": (P["spine_03"], P["spine_04"]),
    "spine_04": (P["spine_04"], P["spine_05"]), "spine_05": (P["spine_05"], P["neck_01"]),
    "neck_01": (P["neck_01"], P["neck_02"]), "neck_02": (P["neck_02"], P["head"]),
    "head": (P["head"], P["head"] + Vector((0, 0, 20))),
}
for side in ("l", "r"):
    hand_tip = P["hand_" + side] + (P["hand_" + side] - P["lowerarm_" + side]).normalized() * 10
    SEGMENTS.update({
        "clavicle_" + side: (P["clavicle_" + side], P["upperarm_" + side]),
        "upperarm_" + side: (P["upperarm_" + side], P["lowerarm_" + side]),
        "lowerarm_" + side: (P["lowerarm_" + side], P["hand_" + side]),
        "hand_" + side: (P["hand_" + side], hand_tip),
        "thigh_" + side: (P["thigh_" + side], P["calf_" + side]),
        "calf_" + side: (P["calf_" + side], P["foot_" + side]),
        "foot_" + side: (P["foot_" + side], P["ball_" + side]),
        "ball_" + side: (P["ball_" + side], P["ball_" + side] + Vector((0, -8, 0))),
    })


def paint_all(rule):
    """Paint the body and every muscle / thumb with one rule."""
    for ob in [body] + muscles + list(thumbs.values()):
        paint(ob, rule)


def paint(ob, rule):
    """Per-face material from rule(face_center, nearest_bone) -> palette name."""
    slots = {}
    ob.data.materials.clear()
    for poly in ob.data.polygons:
        c = ob.matrix_world @ poly.center
        name = rule(c, nearest_bone_name(c))
        if name not in slots:
            slots[name] = len(ob.data.materials)
            ob.data.materials.append(mat(name))
        poly.material_index = slots[name]


# --------------------------------------------------------------------------------------------------
# Hero looks. Each returns a list of (object, bone) details that move rigidly with one bone.

def side_of(bone):
    return bone.rsplit("_", 1)[-1] if bone[-2:] in ("_l", "_r") else ""


def eye(name, x_sign, tilt, size, rim_color, lens_color):
    hit, n = surface(head, x_sign * head_r * 0.36, head_center.z + head_r * 0.12)
    rot = Matrix.Rotation(math.radians(tilt * x_sign), 3, "Y")
    # The rim is wider but flatter and sits behind the lens, so it reads as a border.
    lens = ellipsoid(name, hit + n * 0.4, Vector(size), mat(lens_color))
    rim = ellipsoid(name + "_Rim", hit - n * 0.2, Vector((size[0] * 1.25, size[1] * 0.7, size[2] * 1.25)), mat(rim_color))
    for ob in (lens, rim):
        for v in ob.data.vertices:
            v.co = hit + rot @ (v.co - hit)
    return [(lens, "head"), (rim, "head")]


def web_lines(target, center, radius):
    """Spider-Man's web pattern: meridians from the front of the mask plus rings around it, laid on the surface."""
    deps = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(target, deps)
    pole = Vector((0, -1, 0.15)).normalized()
    u = pole.orthogonal().normalized()
    w = pole.cross(u)

    def on_surface(polar, azimuth):
        d = (pole * math.cos(polar) + (u * math.cos(azimuth) + w * math.sin(azimuth)) * math.sin(polar)).normalized()
        hit = tree.ray_cast(center + d * radius * 2.5, -d)[0]
        return (hit + d * 0.15) if hit else center + d * radius

    lines = []
    for k in range(12):
        az = 2 * math.pi * k / 12
        lines.append(tube("WebM%d" % k, [on_surface(math.radians(t), az) for t in range(4, 160, 6)], 0.22, mat("Black")))
    for j, polar in enumerate((22, 44, 66, 90, 115, 140)):
        pts = [on_surface(math.radians(polar), 2 * math.pi * i / 48) for i in range(49)]
        lines.append(tube("WebR%d" % j, pts, 0.2, mat("Black")))
    return lines


def spider_man():
    def rule(c, bone):
        if bone.startswith(("foot", "ball")) or (bone.startswith("calf") and c.z < 30):
            return "Red"
        if bone.startswith(("thigh", "calf", "pelvis")):
            return "Blue"
        if bone.startswith(("spine", "neck", "clavicle")):
            return "Red" if abs(c.x) < 9 or c.z > 128 else "Blue"
        if bone.startswith("upperarm"):
            return "Blue"
        return "Red"
    paint_all(rule)
    parts = eye("EyeL", 1, 25, (4.4, 1.2, 5.8), "Black", "White") + eye("EyeR", -1, 25, (4.4, 1.2, 5.8), "Black", "White")
    parts += [(w, "head") for w in web_lines(head, head_center, head_r)]
    # Black spider emblem on the chest.
    hit, n = surface(body, 0, 133)
    emblem = [ellipsoid("SpiderBody", hit + n * 0.4, (3.2, 1.4, 6.0), mat("Black")),
              ellipsoid("SpiderHead", hit + n * 0.4 + Vector((0, 0, 7)), (2.0, 1.2, 2.0), mat("Black"))]
    for i, (angle, length) in enumerate([(35, 14), (15, 12), (-15, 12), (-40, 14)]):
        for sign in (1, -1):
            a = math.radians(angle)
            direction = Vector((math.cos(a) * sign, 0, math.sin(a)))
            rot = Vector((1, 0, 0)).rotation_difference(direction).to_matrix()
            emblem.append(box("SpiderLeg%d%d" % (i, sign), hit + n * 0.3 + direction * length * 0.5,
                              (length, 1.2, 0.9), mat("Black"), rot))
    return parts + [(e, "spine_05") for e in emblem]


def iron_man():
    def rule(c, bone):
        # Gold abdomen plate and forearms on a red suit.
        if bone.startswith(("spine_02", "spine_03", "spine_04")) and c.y < -4 and abs(c.x) < 11 and 100 < c.z < 122:
            return "Gold"
        if bone.startswith("lowerarm"):
            return "Gold"
        return "Red"
    paint_all(rule)
    hit, n = surface(head, 0, head_center.z - 1)
    plate = ellipsoid("Faceplate", hit + n * -2.2, (head_r * 0.62, 2.8, head_r * 0.78), mat("Gold"))
    eyes = []
    for sign in (1, -1):
        h, nn = surface(plate, sign * 3.6, head_center.z + 2.5)
        eyes.append(box("Eye%d" % sign, h + nn * 0.2, (3.6, 1.0, 1.1), mat("Glow_Cyan"),
                        Matrix.Rotation(math.radians(-12 * sign), 3, "Y")))
    hit, n = surface(body, 0, 134)
    reactor = [disc("ReactorRing", hit + n * 0.2, 4.2, 1.2, mat("Gold"), n), disc("Reactor", hit + n * 0.8, 3.0, 1.2, mat("Glow_Cyan"), n)]
    pads = [ellipsoid("Pauldron_" + s, P["upperarm_" + s] + Vector((0, 0, 3)), Vector((8.5, 8.5, 6.5)) * BULK["arm"], mat("Red"))
            for s in ("l", "r")]
    for hand in hands.values():
        assign(hand, mat("Red"))
    # Mouth slit and chin line on the faceplate, armour cuffs, knee plates, belt, palm repulsors.
    h, nn = surface(plate, 0, head_center.z - head_r * 0.42)
    mouth = box("Mouth", h + nn * 0.15, (6.0, 0.8, 0.5), mat("Black"))
    extras = [(mouth, "head")]
    for side in ("l", "r"):
        d = (P["hand_" + side] - P["lowerarm_" + side]).normalized()
        extras.append((ring("Gauntlet_" + side, P["hand_" + side] - d * 4, d, 4.7 * BULK["arm"], 1.2, mat("Gold")), "lowerarm_" + side))
        extras.append((ring("Boot_" + side, P["foot_" + side] + Vector((0, 0, 9)), Vector((0, 0, 1)), 7.0 * BULK["leg"], 1.5, mat("Gold")), "calf_" + side))
        extras.append((ellipsoid("Knee_" + side, P["calf_" + side] + Vector((0, -6.5, 1)) * 1.0, Vector((5.5, 2.5, 5.5)) * BULK["leg"], mat("Gold")), "calf_" + side))
        extras.append((disc("Palm_" + side, P["hand_" + side] + d * 5 + Vector((0, 0, -4.5)), 1.8, 0.6, mat("Glow_Cyan"), Vector((0, 0, -1))), "hand_" + side))
    extras.append((ring("Belt", P["pelvis"] + Vector((0, 0, 3)), Vector((0, 0, 1)), 16.2 * BULK["torso"], 1.3, mat("Black")), "pelvis"))
    return ([(plate, "head")] + [(e, "head") for e in eyes] + [(r, "spine_05") for r in reactor]
            + [(pads[0], "upperarm_l"), (pads[1], "upperarm_r")] + extras)


def hulk():
    def rule(c, bone):
        # Torn shorts: a jagged hem around each thigh.
        hem = 64 + 4 * math.sin(math.atan2(c.y, c.x) * 7)
        if bone.startswith("pelvis") or (bone.startswith("thigh") and c.z > hem):
            return "Purple"
        return "Green"
    paint_all(rule)
    assign(head, mat("Green"))
    for hand in hands.values():
        assign(hand, mat("Green"))
    hair = ellipsoid("Hair", head_center + Vector((0, 1.5, head_r * 0.25)), (head_r * 0.97, head_r * 0.97, head_r * 0.85), mat("Black"))
    # Angry slanted brows, a heavy jaw.
    brow_y = surface(head, 0, head_center.z + head_r * 0.3)[0].y - 0.5
    brows = [box("Brow%d" % s, Vector((s * head_r * 0.3, brow_y, head_center.z + head_r * 0.3)), (head_r * 0.48, 3, 2.2), mat("DarkGreen"),
                 Matrix.Rotation(math.radians(-18 * s), 3, "Y")) for s in (1, -1)]
    jaw = ellipsoid("Jaw", head_center + Vector((0, -head_r * 0.35, -head_r * 0.55)), (head_r * 0.75, head_r * 0.55, head_r * 0.4), mat("Green"))
    brow = brows[0]
    extra_parts = [(brows[1], "head"), (jaw, "head")]
    eyes = []
    for sign in (1, -1):
        h, n = surface(head, sign * head_r * 0.33, head_center.z + head_r * 0.12)
        eyes.append(ellipsoid("Eye%d" % sign, h + n * 0.2, (2.2, 1.0, 1.4), mat("White")))
    return [(hair, "head"), (brow, "head")] + [(e, "head") for e in eyes] + extra_parts


def captain_america():
    def rule(c, bone):
        if bone.startswith(("foot", "ball")) or (bone.startswith("calf") and c.z < 32):
            return "Red"
        if bone.startswith("lowerarm") and (c - P["hand_" + side_of(bone)]).length < 9:
            return "Red"
        # Classic red and white stripes down the front of the abdomen.
        if bone.startswith(("spine_01", "spine_02", "spine_03", "pelvis")) and 98 < c.z < 120 and c.y < -3:
            return "Red" if int((c.x + 40) // 4.5) % 2 == 0 else "White"
        return "Blue"
    paint_all(rule)

    def head_rule(c, bone):
        if c.y < head_center.y - head_r * 0.3 and c.z < head_center.z + head_r * 0.3:
            return "Skin"
        return "Blue"
    paint(head, head_rule)
    for hand in hands.values():
        assign(hand, mat("Red"))
    hit, n = surface(body, 0, 134)
    star = disc("Star", hit + n * 0.2, 6.5, 1.0, mat("White"), n, points=5)
    hit, n = surface(head, 0, head_center.z + head_r * 0.45)
    # A white "A" on the helmet: two slanted legs and a bar.
    letter = box("HelmetA1", hit + n * 0.3 + Vector((-1.1, 0, 0)), (0.9, 1.0, 4.2), mat("White"), Matrix.Rotation(math.radians(18), 3, "Y"))
    letter2 = box("HelmetA2", hit + n * 0.3 + Vector((1.1, 0, 0)), (0.9, 1.0, 4.2), mat("White"), Matrix.Rotation(math.radians(-18), 3, "Y"))
    letter3 = box("HelmetA3", hit + n * 0.35 + Vector((0, 0, -0.4)), (2.2, 1.0, 0.7), mat("White"))
    belt = ring("Belt", P["pelvis"] + Vector((0, 0, 2)), Vector((0, 0, 1)), 16.4 * BULK["torso"], 1.5, mat("Brown"))
    buckle = box("Buckle", surface(body, 0, P["pelvis"].z + 2)[0] + Vector((0, -1.5, 0)), (5, 1.5, 3.5), mat("Silver"))
    cuffs = []
    for side in ("l", "r"):
        d = (P["hand_" + side] - P["lowerarm_" + side]).normalized()
        cuffs.append((ring("Glove_" + side, P["hand_" + side] - d * 6, d, 4.8 * BULK["arm"], 1.3, mat("Red")), "lowerarm_" + side))
        cuffs.append((ring("Boot_" + side, P["foot_" + side] + Vector((0, 0, 24)), Vector((0, 0, 1)), 7.4 * BULK["leg"], 1.6, mat("Red")), "calf_" + side))
    wings = [ellipsoid("Wing%d" % s, head_center + Vector((s * head_r * 0.92, 0, head_r * 0.15)), (0.8, 4.5, 2.6), mat("White"))
             for s in (1, -1)]
    eyes = []
    for sign in (1, -1):
        h, n = surface(head, sign * head_r * 0.32, head_center.z + head_r * 0.12)
        eyes.append(ellipsoid("Eye%d" % sign, h + n * 0.2, (1.6, 0.8, 2.0), mat("Black")))
    return ([(star, "spine_05"), (letter, "head"), (letter2, "head"), (letter3, "head"), (belt, "pelvis"), (buckle, "pelvis")]
            + [(w, "head") for w in wings] + [(e, "head") for e in eyes] + cuffs)


details = {"SpiderMan": spider_man, "IronMan": iron_man, "Hulk": hulk, "CaptainAmerica": captain_america}[HERO]()
for side in ("l", "r"):
    # Thumbs wear whatever the hand wears.
    assign(thumbs[side], hands[side].data.materials[0])

# --------------------------------------------------------------------------------------------------
# Skin weights

DEFORM = list(SEGMENTS)


def add_groups(ob):
    for name in DEFORM:
        if name not in ob.vertex_groups:
            ob.vertex_groups.new(name=name)


def smooth_weights(ob, falloff=3.0, reach=7.0):
    """Blend between the closest bone segments so joints bend smoothly."""
    add_groups(ob)
    for v in ob.data.vertices:
        p = ob.matrix_world @ v.co
        dists = sorted((segment_distance(p, *SEGMENTS[n]), n) for n in DEFORM)
        nearest = dists[0][0]
        picked = [(math.exp(-(d - nearest) / falloff), n) for d, n in dists[:3] if d - nearest < reach]
        total = sum(w for w, _ in picked)
        for w, n in picked:
            ob.vertex_groups[n].add([v.index], w / total, "REPLACE")


def rigid_weights(ob, bone):
    add_groups(ob)
    ob.vertex_groups[bone].add([v.index for v in ob.data.vertices], 1.0, "REPLACE")


smooth_weights(body)
for ob in muscles:
    smooth_weights(ob)
rigid_weights(head, "head")
for side, hand in hands.items():
    rigid_weights(hand, "hand_" + side)
    rigid_weights(thumbs[side], "hand_" + side)
for ob, bone in details:
    rigid_weights(ob, bone)

# --------------------------------------------------------------------------------------------------
# Join, outline, bind and export

bpy.ops.object.select_all(action="DESELECT")
parts = [body, head] + list(hands.values()) + list(thumbs.values()) + muscles + [d[0] for d in details]
for ob in parts:
    ob.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
hero = body
hero.name = "SKM_Toon_" + HERO
hero.data.name = hero.name

# Inverted-hull outline: a slightly inflated copy with flipped faces, drawn only from behind.
hero.data.materials.append(mat("Outline"))
outline_index = len(hero.data.materials) - 1
bm = bmesh.new()
bm.from_mesh(hero.data)
bm.normal_update()
dup = bmesh.ops.duplicate(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces))
new_verts = [e for e in dup["geom"] if isinstance(e, bmesh.types.BMVert)]
new_faces = [e for e in dup["geom"] if isinstance(e, bmesh.types.BMFace)]
for v in new_verts:
    v.co += v.normal * 0.6
bmesh.ops.reverse_faces(bm, faces=new_faces)
for f in new_faces:
    f.material_index = outline_index
bm.to_mesh(hero.data)
bm.free()

hero.parent = arm
modifier = hero.modifiers.new("Armature", "ARMATURE")
modifier.object = arm

counts = {}
for poly in hero.data.polygons:
    counts[hero.data.materials[poly.material_index].name] = counts.get(hero.data.materials[poly.material_index].name, 0) + 1
print("HeroVerse: %s built: %d verts, %d faces, slots %s" % (HERO, len(hero.data.vertices), len(hero.data.polygons), counts))

bpy.ops.export_scene.fbx(
    filepath=OUT,
    use_selection=False,
    object_types={"ARMATURE", "MESH"},
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_ALL",
    add_leaf_bones=False,
    bake_anim=False,
    use_mesh_modifiers=False,
)
print("HeroVerse: exported " + OUT)

# Portrait for the HUD: a 3/4 head-and-shoulders shot on a transparent background.
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "MATERIAL"
scene.display.shading.show_backface_culling = True
scene.display.shading.show_cavity = True
scene.display.shading.show_specular_highlight = True
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 512
arm.hide_render = True
cam = bpy.data.objects.new("PortraitCam", bpy.data.cameras.new("PortraitCam"))
scene.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = head_r * 4.4
look = head_center + Vector((0, 0, -head_r * 0.55))
cam.location = look + Vector((-0.4, -1.0, 0.05)).normalized() * 200
cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam
portrait = OUT.replace("SKM_Toon_", "Portrait_").replace(".fbx", ".png")
scene.render.filepath = portrait
bpy.ops.render.render(write_still=True)
print("HeroVerse: portrait " + portrait)
