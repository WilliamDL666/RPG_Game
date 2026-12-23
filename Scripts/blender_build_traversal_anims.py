"""Authors the hero's traversal animations on the UE5 mannequin skeleton: web swing, wall crawl idle, wall crawl.

  blender.exe -b --python E:/RPG/Scripts/blender_build_traversal_anims.py

Poses are set by aiming each limb bone along a direction given in the mannequin's bind space (facing -Y, Z up),
rotating joints about their real pivots, as blender_build_vtol.py does for the cast clips. The wall crawl is posed
on all fours on flat ground: AHero_Swinger turns the mesh so its "up" is the wall normal, which puts it on the wall.

Writes SourceArt/Hero/Anims/Trav_*.fbx (armature only, baked) and preview renders; import_traversal_anims.py
brings them in as /Game/Characters/Hero/Anims/Trav_*.
"""
import math
import os

import bpy
from mathutils import Matrix, Quaternion, Vector as V

MANNY = "E:/RPG/SourceArt/Toon/SKM_Manny.fbx"
OUT = "E:/RPG/SourceArt/Hero/Anims"
os.makedirs(OUT, exist_ok=True)
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.scale_length = 0.01
bpy.ops.import_scene.fbx(filepath=MANNY)
arm = next(o for o in sc.objects if o.type == "ARMATURE")
body = next(o for o in sc.objects if o.type == "MESH" and o.name.endswith("LOD0"))
for ob in list(sc.objects):
    if ob not in (arm, body):
        bpy.data.objects.remove(ob, do_unlink=True)
for b in arm.pose.bones:
    b.rotation_mode = "QUATERNION"
P = {b.name: (arm.matrix_world @ b.head_local).copy() for b in arm.data.bones}


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)


def reset():
    for bone in arm.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)


def limb(name, target, direction, parent=None):
    """Aim bone `name` (toward its child `target`) along `direction` in bind space; parent = the rotation already
    applied above it (so the aim stays a world-space aim). Returns this bone's world delta for its children."""
    bone = arm.pose.bones[name]
    aim = (P[target] - P[name]).normalized()
    delta = aim.rotation_difference(V(direction).normalized())
    rest = arm.data.bones[name].matrix_local.to_quaternion()
    bone.rotation_quaternion = rest.inverted() @ (parent.inverted() @ delta if parent else delta) @ rest
    return delta


def spine(upper, neck_counter=None):
    """Bend the trunk at spine_01 by `upper` (a world rotation); keep the head looking ahead with the neck."""
    s = arm.data.bones["spine_01"].matrix_local.to_quaternion()
    arm.pose.bones["spine_01"].rotation_quaternion = s.inverted() @ upper @ s
    if neck_counter is not None:
        n = arm.data.bones["neck_01"].matrix_local.to_quaternion()
        arm.pose.bones["neck_01"].rotation_quaternion = n.inverted() @ neck_counter @ upper.inverted() @ n


def pelvis_offset(offset):
    bp = arm.pose.bones["pelvis"]
    bp.location = bp.bone.matrix_local.to_quaternion().inverted() @ V(offset)


SIDES = (("l", 1), ("r", -1))


# ---------------------------------------------------------------- Swing: right hand up on the line, legs tucked
def swing(t):
    phase = math.sin(2 * math.pi * t)
    upper = (rot(X, -10 + 6 * phase)).to_quaternion()            # a slight arch back, rocking with the swing
    spine(upper, rot(X, 14).to_quaternion())
    for d, s in SIDES:
        if d == "r":
            q = limb("upperarm_r", "lowerarm_r", (-0.18, -0.12, 1.0), upper)       # web arm straight up
            r = limb("lowerarm_r", "hand_r", (-0.08, -0.18, 1.0), q)
            limb("hand_r", "middle_01_r", (0.0, -0.25, 1.0), r)
        else:
            q = limb("upperarm_l", "lowerarm_l", (0.55, 0.35 - 0.15 * phase, -0.75), upper)   # free arm back for balance
            r = limb("lowerarm_l", "hand_l", (0.35, -0.35, -0.6), q)
            limb("hand_l", "middle_01_l", (0.2, -0.6, -0.5), r)
        tuck = 0.55 + 0.2 * phase * s                                                # legs scissor through the swing
        q = limb("thigh_" + d, "calf_" + d, (0.12 * s, -tuck, -0.8))
        r = limb("calf_" + d, "foot_" + d, (0.05 * s, 0.75, -0.65), q)
        limb("foot_" + d, "ball_" + d, (0.05 * s, -0.4, -0.9), r)


# ---------------------------------------------------------------- Wall crawl: spider crouch on all fours
def crawl(t, moving):
    # Diagonal pairs move together: left hand with right foot, then right hand with left foot.
    stride = (lambda k: math.sin(2 * math.pi * t + k * math.pi)) if moving else (lambda k: 0.0)
    breathe = math.sin(2 * math.pi * t) * (0.0 if moving else 1.0)
    # Hips tip forward, the spine bends the rest of the way: the trunk ends up flat to the wall.
    hips = rot(X, 38).to_quaternion()
    bp = arm.pose.bones["pelvis"]
    pr = bp.bone.matrix_local.to_quaternion()
    bp.rotation_quaternion = pr.inverted() @ hips @ pr
    bp.location = pr.inverted() @ V((0, 14, -65 + 1.5 * breathe))
    bend = rot(X, 44 + 2 * breathe).to_quaternion()
    s1 = arm.data.bones["spine_01"].matrix_local.to_quaternion()
    arm.pose.bones["spine_01"].rotation_quaternion = s1.inverted() @ hips.inverted() @ bend @ hips @ s1
    upper = bend @ hips
    n = arm.data.bones["neck_01"].matrix_local.to_quaternion()
    arm.pose.bones["neck_01"].rotation_quaternion = n.inverted() @ (rot(X, -70).to_quaternion() @ upper.inverted() @ upper) @ n
    for d, s in SIDES:
        hand_step = stride(0 if d == "l" else 1)
        foot_step = stride(1 if d == "l" else 0)
        q = limb("upperarm_" + d, "lowerarm_" + d, (0.78 * s, -0.5 - 0.35 * hand_step, -0.42), upper)     # elbows out
        r = limb("lowerarm_" + d, "hand_" + d, (0.12 * s, -0.45 - 0.25 * hand_step, -0.88), q)
        limb("hand_" + d, "middle_01_" + d, (0.15 * s, -0.95, -0.12), r)
        q = limb("thigh_" + d, "calf_" + d, (0.85 * s, -0.42 - 0.3 * foot_step, 0.12), hips)     # knees out wide
        r = limb("calf_" + d, "foot_" + d, (0.1 * s, 0.8 + 0.1 * foot_step, -0.5), q)
        limb("foot_" + d, "ball_" + d, (0.15 * s, -0.55, -0.82), r)


def clip(name, frames, pose):
    reset()
    arm.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
    sc.frame_start, sc.frame_end = 1, frames + 1
    for i in range(0, frames + 1, 2):
        pose(i / frames)
        bpy.context.view_layer.update()
        for b in arm.pose.bones:
            b.keyframe_insert("location", frame=i + 1, group=b.name)
            b.keyframe_insert("rotation_quaternion", frame=i + 1, group=b.name)
    arm.animation_data.action = None
    reset()
    return name, act, frames


clips = [clip("Trav_Swing", 40, swing),
         clip("Trav_WallIdle", 40, lambda t: crawl(t, False)),
         clip("Trav_WallCrawl", 40, lambda t: crawl(t, True))]

bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
for name, act, frames in clips:
    arm.animation_data.action = act
    sc.frame_start, sc.frame_end = 1, frames + 1
    sc.frame_set(1)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"ARMATURE"},
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False, bake_anim=True,
                             bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_simplify_factor=0.0)
    print("HeroVerse: exported %s (%d frames)" % (name, frames))

# Previews: each pose from the side and three-quarter, the crawl seen "from the wall" (top-down is the wall view).
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.render.resolution_x, sc.render.resolution_y = 500, 500
w = bpy.data.worlds.new("W")
sc.world = w
w.color = (0.2, 0.22, 0.26)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 230
arm.hide_render = True
shots = []
for name, act, frames in clips:
    arm.animation_data.action = act
    for label, loc, target, frame in (("side", (420, 0, 90), (0, 0, 80), 1), ("front", (240, -360, 150), (0, 0, 80), frames // 4 + 1)):
        sc.frame_set(frame)
        cam.location = V(loc)
        cam.rotation_euler = (V(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        path = os.path.join(OUT, "Preview_%s_%s.png" % (name, label))
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        shots.append(path)
print("HeroVerse: previews written")
for name, act, frames in clips[1:]:
    arm.animation_data.action = act
    for f in (1, frames // 4 + 1, 3 * frames // 4 + 1):
        sc.frame_set(f)
        print("HeroVerse: heights %s f%d %s" % (name, f, {b: round((arm.matrix_world @ arm.pose.bones[b].head).z, 1)
              for b in ("pelvis", "spine_05", "head", "hand_l", "hand_r", "middle_01_l", "foot_l", "foot_r", "ball_l", "ball_r", "calf_l")}))
