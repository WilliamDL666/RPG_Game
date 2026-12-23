"""Imports the hero suits (blender_build_hero_armor.py) onto SK_Mannequin as /Game/Characters/Hero/SKM_Suit_<Name>.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_hero_armor.py"

The hero wears it as a second skeletal mesh that follows the body's pose (AHeroCharacter::UseArmor).
Slots Armor_* get M_Solid instances (painted metal), Glow_* get M_Glow instances.
"""
import unreal

import os
import sys

sys.path.insert(0, "E:/RPG/Scripts")
import suit_catalog as catalog

# HV_STYLE=Phantom,Solaris imports just those suits (default: all five).
# HV_STYLE=apex imports the APEX robots' shell (SourceArt/Apex/SKM_ApexArmor.fbx -> /Game/Characters/Apex).
APEX = os.environ.get("HV_STYLE") == "apex"
# colour, metallic, roughness (Armor_*) or colour, intensity (Glow_*)
LOOK = {
    "Armor_Navy": ((0.02, 0.045, 0.12), 0.75, 0.3), "Armor_Silver": ((0.6, 0.63, 0.68), 0.95, 0.24),
    "Armor_Black": ((0.012, 0.014, 0.018), 0.6, 0.2), "Armor_Gold": ((0.85, 0.55, 0.16), 1.0, 0.25),
    "Glow_Cyan": ((0.25, 0.85, 1.0), 3.5),
    "Armor_Gunmetal": ((0.07, 0.075, 0.085), 0.85, 0.32), "Armor_Hazard": ((0.8, 0.28, 0.03), 0.3, 0.45),
    "Armor_Dark": ((0.015, 0.016, 0.02), 0.7, 0.4), "Glow_Red": ((1.0, 0.08, 0.03), 4.0),
}
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


def material(folder, name, slot, look):
    path = folder + "/" + name
    # Reuse the asset: hero classes hold on to these, and deleting something they reference crashes the commandlet.
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else asset_tools.create_asset(
        name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    if slot.startswith("Glow"):
        mel.set_material_instance_parent(mi, unreal.load_asset("/Game/HeroVerse/Materials/M_Glow"))
        mel.set_material_instance_scalar_parameter_value(mi, "Intensity", look[1])
    else:
        mel.set_material_instance_parent(mi, unreal.load_asset("/Game/HeroVerse/Materials/" + ("M_SuitPaint" if slot.startswith("Suit_") else "M_Solid")))
        mel.set_material_instance_scalar_parameter_value(mi, "Metallic", look[1])
        mel.set_material_instance_scalar_parameter_value(mi, "Roughness", look[2])
    c = look[0]
    mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(c[0], c[1], c[2], 1))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    return mi


def bring_in(source, folder, name, prefix, looks):
    ui = unreal.FbxImportUI()
    for key, value in (("import_mesh", True), ("import_as_skeletal", True), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH),
                       ("skeleton", unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")), ("import_materials", False),
                       ("import_textures", False), ("import_animations", False), ("create_physics_asset", False)):
        ui.set_editor_property(key, value)
    task = unreal.AssetImportTask()
    for key, value in (("filename", source), ("destination_path", folder), ("destination_name", name), ("automated", True),
                       ("replace_existing", True), ("options", ui)):
        task.set_editor_property(key, value)
    asset_tools.import_asset_tasks([task])
    mesh = unreal.load_asset(folder + "/" + name)
    if not mesh:
        unreal.log_error("HeroVerse: %s import failed" % name)
        return
    slots = []
    for old in mesh.get_editor_property("materials"):
        slot_name = str(old.get_editor_property("material_slot_name"))
        slot = unreal.SkeletalMaterial()
        slot.set_editor_property("material_slot_name", slot_name)
        slot.set_editor_property("material_interface", material(folder, prefix + slot_name, slot_name, looks[slot_name]))
        slots.append(slot)
    mesh.set_editor_property("materials", slots)
    eal.save_loaded_asset(mesh)
    log("armour %s: slots %s, height %.0f" % (name, [str(s.get_editor_property("material_slot_name")) for s in slots], mesh.get_bounds().box_extent.z * 2))


unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
if APEX:
    bring_in("E:/RPG/SourceArt/Apex/SKM_ApexArmor.fbx", "/Game/Characters/Apex", "SKM_ApexArmor", "MI_", LOOK)
else:
    for style in os.environ.get("HV_STYLE", ",".join(catalog.SUITS)).split(","):
        suit = catalog.SUITS[style]
        bring_in("E:/RPG/SourceArt/Hero/%s.fbx" % suit["mesh"], "/Game/Characters/Hero", suit["mesh"], "MI_%s_" % style,
                 {catalog.SLOT[role]: suit[role] for role in catalog.ROLES})
