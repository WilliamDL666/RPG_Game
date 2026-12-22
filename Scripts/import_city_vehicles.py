"""Imports the flying vehicles built by blender_build_vehicles.py into /Game/City/Vehicles as static meshes.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_city_vehicles.py"

Materials are made at runtime by ASkyTraffic from the slot names (Veh_Body, Veh_LightRed, ...), so none are imported.
"""
import unreal

SRC = "E:/RPG/SourceArt/City/Vehicles/%s.fbx"
DEST = "/Game/City/Vehicles"
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

for name in ("SM_AirCar", "SM_Drone"):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    data = ui.get_editor_property("static_mesh_import_data")
    data.set_editor_property("combine_meshes", True)
    data.set_editor_property("auto_generate_collision", False)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", SRC % name)
    task.set_editor_property("destination_path", DEST)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("options", ui)
    asset_tools.import_asset_tasks([task])
    mesh = unreal.load_asset(DEST + "/" + name)
    if mesh:
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)  # the commandlet does not save imports by itself
        slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
        unreal.log("HeroVerse: imported %s, slots %s, bounds %s" % (name, slots, mesh.get_bounds().box_extent))
    else:
        unreal.log_error("HeroVerse: %s import failed" % name)
