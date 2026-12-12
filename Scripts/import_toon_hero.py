"""Imports cartoon heroes built by blender_build_toon_hero.py onto the UE mannequin skeleton.

Because they share SK_Mannequin, the stock ABP_Unarmed and every mannequin animation work as-is.
Material slots Toon_<Color> get an M_Toon instance (lit + rim light), Glow_<Color> an emissive M_Glow instance,
Toon_Outline a flat black M_Solid instance.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_toon_hero.py"
"""
import unreal

HEROES = ["SpiderMan", "IronMan", "Hulk", "CaptainAmerica"]
SOURCE = "E:/RPG/SourceArt/Toon/SKM_Toon_%s.fbx"
FOLDER = "/Game/Characters/Toon"
MATERIALS = FOLDER + "/Materials"

PALETTE = {
    "Red": (0.75, 0.04, 0.05), "Blue": (0.05, 0.12, 0.5), "White": (0.9, 0.9, 0.9), "Black": (0.02, 0.02, 0.02),
    "Gold": (0.85, 0.6, 0.15), "Green": (0.18, 0.5, 0.12), "Purple": (0.3, 0.08, 0.4), "Skin": (0.85, 0.6, 0.45),
    "Navy": (0.04, 0.08, 0.3), "DarkRed": (0.45, 0.02, 0.03), "Cyan": (0.4, 0.9, 1.0), "Outline": (0.0, 0.0, 0.0),
    "Brown": (0.25, 0.12, 0.05), "DarkGreen": (0.08, 0.28, 0.06), "Silver": (0.6, 0.62, 0.66),
}
METALLIC = {"Gold": 0.8, "Silver": 0.9}

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


def toon_master():
    """M_Toon: lit paint with a soft coloured rim light, the cartoon look. Built once."""
    path = "/Game/HeroVerse/Materials/M_Toon"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    m = asset_tools.create_asset("M_Toon", "/Game/HeroVerse/Materials", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    color = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -700, 0)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", unreal.LinearColor(0.5, 0.5, 0.5, 1))
    rough = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 200)
    rough.set_editor_property("parameter_name", "Roughness")
    rough.set_editor_property("default_value", 0.55)
    metal = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 300)
    metal.set_editor_property("parameter_name", "Metallic")
    rim_strength = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 450)
    rim_strength.set_editor_property("parameter_name", "Rim")
    rim_strength.set_editor_property("default_value", 0.35)
    fresnel = mel.create_material_expression(m, unreal.MaterialExpressionFresnel, -700, 550)
    fresnel.set_editor_property("exponent", 3.0)
    tint = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -450, 450)
    mel.connect_material_expressions(color, "", tint, "A")
    mel.connect_material_expressions(fresnel, "", tint, "B")
    rim = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 450)
    mel.connect_material_expressions(tint, "", rim, "A")
    mel.connect_material_expressions(rim_strength, "", rim, "B")
    spec = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -450, 250)
    spec.set_editor_property("r", 0.25)
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(rim, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def material_for(slot_name, hero):
    """Shared material instance per slot name, e.g. Toon_Red -> MI_Toon_Red."""
    path = MATERIALS + "/MI_" + slot_name
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    kind, color_name = slot_name.split("_", 1)
    mi = asset_tools.create_asset("MI_" + slot_name, MATERIALS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    if kind == "Glow":
        parent = unreal.load_asset("/Game/HeroVerse/Materials/M_Glow")
    elif color_name == "Outline":
        parent = unreal.load_asset("/Game/HeroVerse/Materials/M_Solid")
    else:
        parent = toon_master()
    mel.set_material_instance_parent(mi, parent)
    r, g, b = PALETTE[color_name]
    mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(r, g, b, 1))
    if kind == "Glow":
        mel.set_material_instance_scalar_parameter_value(mi, "Intensity", 8.0)
    else:
        mel.set_material_instance_scalar_parameter_value(mi, "Metallic", METALLIC.get(color_name, 0.0))
        mel.set_material_instance_scalar_parameter_value(mi, "Roughness", 1.0 if color_name == "Outline" else 0.55)
        if color_name != "Outline":
            # A thin rim only; more washes the colours out under the bright sky.
            mel.set_material_instance_scalar_parameter_value(mi, "Rim", 0.1)
            mel.set_material_instance_scalar_parameter_value(mi, "Roughness", 0.7)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    return mi


def import_hero(hero):
    name = "SKM_Toon_" + hero
    if eal.does_asset_exist(FOLDER + "/" + name):
        eal.delete_asset(FOLDER + "/" + name)

    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("skeleton", unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin"))
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("create_physics_asset", False)

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", SOURCE % hero)
    task.set_editor_property("destination_path", FOLDER)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("options", ui)
    asset_tools.import_asset_tasks([task])

    mesh = unreal.load_asset(FOLDER + "/" + name)
    if not mesh:
        log("%s: import failed" % hero)
        return
    slots = []
    for old in mesh.get_editor_property("materials"):
        slot_name = str(old.get_editor_property("material_slot_name"))
        slot = unreal.SkeletalMaterial()
        slot.set_editor_property("material_slot_name", slot_name)
        slot.set_editor_property("material_interface", material_for(slot_name, hero))
        slots.append(slot)
    mesh.set_editor_property("materials", slots)
    mesh.set_editor_property("physics_asset", unreal.load_asset("/Game/Characters/Mannequins/Rigs/PA_Mannequin"))
    eal.save_loaded_asset(mesh)
    extent = mesh.get_bounds().box_extent
    log("%s: skeleton %s, height %.0f cm, slots %s" % (
        hero, mesh.get_editor_property("skeleton").get_name(), extent.z * 2, [str(s.get_editor_property("material_slot_name")) for s in slots]))


if eal.does_directory_exist(MATERIALS):
    eal.delete_directory(MATERIALS)
for hero in HEROES:
    import_hero(hero)
red = unreal.load_asset(MATERIALS + "/MI_Toon_Red")
log("check MI_Toon_Red Color = %s" % mel.get_material_instance_vector_parameter_value(red, "Color"))
