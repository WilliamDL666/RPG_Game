"""Imports the mech built by blender_build_mech.py onto the UE mannequin skeleton.

Because it shares SK_Mannequin, the stock ABP_Unarmed and every mannequin / martial-arts clip play on it as-is.
Slots Mech_<Name> get instances of M_Solid (painted metal); Mech_Glow<Colour> get emissive M_Glow instances.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_built_mech.py"
"""
import unreal

SOURCE = "E:/RPG/SourceArt/MechBuilt/SKM_MechBuilt.fbx"
FOLDER = "/Game/Characters/MechBuilt"
NAME = "SKM_MechBuilt"

# Same table as blender_build_mech.py: colour, metallic, roughness, glow.
MATERIALS = {
    "Armor": ((0.52, 0.55, 0.58), 0.35, 0.42, 0.0),
    "ArmorDark": ((0.10, 0.115, 0.135), 0.55, 0.40, 0.0),
    "Frame": ((0.028, 0.03, 0.035), 0.95, 0.45, 0.0),
    "Steel": ((0.55, 0.56, 0.58), 1.00, 0.22, 0.0),
    "Hazard": ((0.85, 0.36, 0.04), 0.30, 0.50, 0.0),
    "Glass": ((0.015, 0.03, 0.045), 0.90, 0.06, 0.0),
    "GlowCyan": ((0.25, 0.85, 1.00), 0.0, 0.3, 14.0),
    "GlowOrange": ((1.00, 0.45, 0.10), 0.0, 0.3, 12.0),
}

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


def paint_master():
    # Plain painted metal (Color / Metallic / Roughness). A wear layer driven by rest-pose position was tried here,
    # but the material would not compile for skeletal meshes, so the plating is clean for now.
    return unreal.load_asset("/Game/HeroVerse/Materials/M_Solid")


def instance(slot, master):
    key = slot.replace("Mech_", "")
    color, metallic, roughness, glow = MATERIALS[key]
    mi = asset_tools.create_asset("MI_" + slot, FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    if glow > 0:
        mel.set_material_instance_parent(mi, unreal.load_asset("/Game/HeroVerse/Materials/M_Glow"))
        mel.set_material_instance_scalar_parameter_value(mi, "Intensity", glow)
    else:
        mel.set_material_instance_parent(mi, master)
        mel.set_material_instance_scalar_parameter_value(mi, "Metallic", metallic)
        mel.set_material_instance_scalar_parameter_value(mi, "Roughness", roughness)
    mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(color[0], color[1], color[2], 1))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    return mi


if eal.does_directory_exist(FOLDER):
    eal.delete_directory(FOLDER)

ui = unreal.FbxImportUI()
ui.set_editor_property("import_mesh", True)
ui.set_editor_property("import_as_skeletal", True)
ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
ui.set_editor_property("skeleton", unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin"))
ui.set_editor_property("import_materials", False)
ui.set_editor_property("import_textures", False)
ui.set_editor_property("import_animations", False)
ui.set_editor_property("create_physics_asset", False)
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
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
    log("mech import failed")
else:
    master = paint_master()
    slots = []
    for old in mesh.get_editor_property("materials"):
        slot_name = str(old.get_editor_property("material_slot_name"))
        slot = unreal.SkeletalMaterial()
        slot.set_editor_property("material_slot_name", slot_name)
        slot.set_editor_property("material_interface", instance(slot_name, master))
        slots.append(slot)
    mesh.set_editor_property("materials", slots)
    mesh.set_editor_property("physics_asset", unreal.load_asset("/Game/Characters/Mannequins/Rigs/PA_Mannequin"))
    eal.save_loaded_asset(mesh)
    extent = mesh.get_bounds().box_extent
    log("built mech: skeleton %s, height %.0f cm, slots %s" % (
        mesh.get_editor_property("skeleton").get_name(), extent.z * 2, [str(s.get_editor_property("material_slot_name")) for s in slots]))
