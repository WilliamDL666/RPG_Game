"""Imports the painted hero suits (blender_paint_suits.py) and builds their materials for the UE5 mannequin.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_suits.py"

M_HeroSuit: colour from the suit texture darkened by the mannequin's own AO, metal/rough/emissive from the
suit MRE texture, and the mannequin's normal map, so the suit keeps every seam and plate of the body.
Instances: /Game/Characters/Suits/MI_Suit_<Hero>_<slot> (slot 0 = head/arms/legs, 1 = torso).
"""
import os

import unreal

SRC = "E:/RPG/SourceArt/Suits"
FOLDER = "/Game/Characters/Suits"
HEROES = ["SpiderMan", "IronMan", "Hulk", "CaptainAmerica", "Paragon"]
MANNY_TEX = "/Game/Characters/Mannequins/Textures/Manny/"
EMISSIVE = {"IronMan": 30.0}

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def log(msg):
    unreal.log("HeroVerse: " + msg)


def import_texture(name, srgb):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", os.path.join(SRC, name + ".png"))
    task.set_editor_property("destination_path", FOLDER)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    asset_tools.import_asset_tasks([task])
    tex = unreal.load_asset(FOLDER + "/" + name)
    if not srgb:
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    eal.save_loaded_asset(tex)
    return tex


def texture_param(m, name, x, y, sampler):
    node = mel.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
    node.set_editor_property("parameter_name", name)
    node.set_editor_property("sampler_type", sampler)
    return node


def build_master():
    path = "/Game/HeroVerse/Materials/M_HeroSuit"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    m = asset_tools.create_asset("M_HeroSuit", "/Game/HeroVerse/Materials", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    base = texture_param(m, "Suit", -900, -200, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    base.set_editor_property("texture", unreal.load_asset(FOLDER + "/T_Suit_SpiderMan_0_D"))
    mre = texture_param(m, "SuitMRE", -900, 100, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    mre.set_editor_property("texture", unreal.load_asset(FOLDER + "/T_Suit_SpiderMan_0_MRE"))
    normal = texture_param(m, "BodyNormal", -900, 400, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    normal.set_editor_property("texture", unreal.load_asset(MANNY_TEX + "T_Manny_01_BN"))
    mra = texture_param(m, "BodyMRA", -900, 700, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    mra.set_editor_property("texture", unreal.load_asset(MANNY_TEX + "T_Manny_01_MRA"))
    mra.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    # Colour * lerp(1, AO, 0.7): the body's own ambient occlusion deepens the seams.
    ao = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -550, 600)
    one = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -750, 550)
    one.set_editor_property("r", 1.0)
    alpha = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -750, 650)
    alpha.set_editor_property("r", 0.7)
    mel.connect_material_expressions(one, "", ao, "A")
    mel.connect_material_expressions(mra, "B", ao, "B")
    mel.connect_material_expressions(alpha, "", ao, "Alpha")
    shaded = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -350, -150)
    mel.connect_material_expressions(base, "RGB", shaded, "A")
    mel.connect_material_expressions(ao, "", shaded, "B")

    strength = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -750, 250)
    strength.set_editor_property("parameter_name", "EmissiveStrength")
    strength.set_editor_property("default_value", 0.0)
    glow_mask = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -550, 200)
    mel.connect_material_expressions(mre, "B", glow_mask, "A")
    mel.connect_material_expressions(strength, "", glow_mask, "B")
    glow = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -350, 200)
    mel.connect_material_expressions(base, "RGB", glow, "A")
    mel.connect_material_expressions(glow_mask, "", glow, "B")

    mel.connect_material_property(shaded, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(mre, "R", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(mre, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


for hero in HEROES:
    for slot in (0, 1):
        import_texture("T_Suit_%s_%d_D" % (hero, slot), True)
        import_texture("T_Suit_%s_%d_MRE" % (hero, slot), False)
master = build_master()

for hero in HEROES:
    for slot in (0, 1):
        name = "MI_Suit_%s_%d" % (hero, slot)
        if eal.does_asset_exist(FOLDER + "/" + name):
            eal.delete_asset(FOLDER + "/" + name)
        mi = asset_tools.create_asset(name, FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, master)
        mel.set_material_instance_texture_parameter_value(mi, "Suit", unreal.load_asset(FOLDER + "/T_Suit_%s_%d_D" % (hero, slot)))
        mel.set_material_instance_texture_parameter_value(mi, "SuitMRE", unreal.load_asset(FOLDER + "/T_Suit_%s_%d_MRE" % (hero, slot)))
        mel.set_material_instance_texture_parameter_value(mi, "BodyNormal", unreal.load_asset(MANNY_TEX + "T_Manny_0%d_BN" % (slot + 1)))
        mel.set_material_instance_texture_parameter_value(mi, "BodyMRA", unreal.load_asset(MANNY_TEX + "T_Manny_0%d_MRA" % (slot + 1)))
        mel.set_material_instance_scalar_parameter_value(mi, "EmissiveStrength", EMISSIVE.get(hero, 0.0))
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi)
    log("suit materials for " + hero)
