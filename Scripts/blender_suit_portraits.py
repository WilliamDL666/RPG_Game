"""Renders HUD portraits of the suited mannequin heroes (after blender_paint_suits.py).

  blender.exe -b --python E:/RPG/Scripts/blender_suit_portraits.py

Writes SourceArt/Toon/Portrait_<Hero>.png, which make_ui_textures.py turns into the hexagon HUD portraits.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

MANNY = "E:/RPG/SourceArt/Toon/SKM_Manny.fbx"
SUITS = "E:/RPG/SourceArt/Suits"
OUT = "E:/RPG/SourceArt/Toon"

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
head = arm.matrix_world @ arm.data.bones["head"].head_local

scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "TEXTURE"
scene.display.shading.show_specular_highlight = True
scene.display.shading.show_cavity = True
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 512
arm.hide_render = True

cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 46
look = head + Vector((0, 0, 2))
cam.location = look + Vector((-0.45, -1.0, 0.1)).normalized() * 300
cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler()

for hero in ("SpiderMan", "IronMan", "Hulk", "CaptainAmerica", "Paragon"):
    for slot, m in enumerate(body.data.materials):
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(SUITS, "T_Suit_%s_%d_D.png" % (hero, slot)), check_existing=False)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        nt.nodes.active = tex
    scene.render.filepath = os.path.join(OUT, "Portrait_%s.png" % hero)
    bpy.ops.render.render(write_still=True)
    print("HeroVerse: portrait " + hero)
