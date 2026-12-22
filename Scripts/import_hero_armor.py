"""Imports Paragon's armour (blender_build_hero_armor.py) onto SK_Mannequin as /Game/Characters/Hero/SKM_HeroArmor.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_hero_armor.py"

The hero wears it as a second skeletal mesh that follows the body's pose (AHeroCharacter::UseArmor).
Slots Armor_* get M_Solid instances (painted metal), Glow_* get M_Glow instances.
"""
import unreal

SOURCE = "E:/RPG/SourceArt/Hero/SKM_HeroArmor.fbx"
FOLDER = "/Game/Characters/Hero"
NAME = "SKM_HeroArmor"
# colour, metallic, roughness (Armor_*) or colour, intensity (Glow_*)
LOOK = {
    "Armor_Navy": ((0.02, 0.045, 0.12), 0.75, 0.3), "Armor_Silver": ((0.6, 0.63, 0.68), 0.95, 0.24),
    "Armor_Black": ((0.012, 0.014, 0.018), 0.6, 0.2), "Armor_Gold": ((0.85, 0.55, 0.16), 1.0, 0.25),
    "Glow_Cyan": ((0.25, 0.85, 1.0), 3.5),
}
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


def material(slot):
    path = FOLDER + "/MI_" + slot
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mi = asset_tools.create_asset("MI_" + slot, FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    look = LOOK.get(slot, LOOK["Armor_Navy"])
    if slot.startswith("Glow"):
        mel.set_material_instance_parent(mi, unreal.load_asset("/Game/HeroVerse/Materials/M_Glow"))
        mel.set_material_instance_scalar_parameter_value(mi, "Intensity", look[1])
    else:
        mel.set_material_instance_parent(mi, unreal.load_asset("/Game/HeroVerse/Materials/M_Solid"))
        mel.set_material_instance_scalar_parameter_value(mi, "Metallic", look[1])
        mel.set_material_instance_scalar_parameter_value(mi, "Roughness", look[2])
    c = look[0]
    mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(c[0], c[1], c[2], 1))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    return mi


if eal.does_asset_exist(FOLDER + "/" + NAME):
    eal.delete_asset(FOLDER + "/" + NAME)
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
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
task.set_editor_property("filename", SOURCE)
task.set_editor_property("destination_path", FOLDER)
task.set_editor_property("destination_name", NAME)
task.set_editor_property("automated", True)
task.set_editor_property("replace_existing", True)
task.set_editor_property("options", ui)
asset_tools.import_asset_tasks([task])

mesh = unreal.load_asset(FOLDER + "/" + NAME)
if not mesh:
    unreal.log_error("HeroVerse: armour import failed")
else:
    slots = []
    for old in mesh.get_editor_property("materials"):
        name = str(old.get_editor_property("material_slot_name"))
        slot = unreal.SkeletalMaterial()
        slot.set_editor_property("material_slot_name", name)
        slot.set_editor_property("material_interface", material(name))
        slots.append(slot)
    mesh.set_editor_property("materials", slots)
    eal.save_loaded_asset(mesh)
    log("armour imported: skeleton %s, slots %s, height %.0f" % (mesh.get_editor_property("skeleton").get_name(),
        [str(s.get_editor_property("material_slot_name")) for s in slots], mesh.get_bounds().box_extent.z * 2))
