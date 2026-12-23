"""Imports the APEX wreckage pieces as static meshes with simple collision into /Game/Characters/Apex/Wreck.

  HV_STYLE=apex HV_CHUNKS=1 blender.exe -b --python E:/RPG/Scripts/blender_build_hero_armor.py
  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_apex_wreck.py"
"""
import glob
import os

import unreal

DEST = "/Game/Characters/Apex/Wreck"
eal = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
for path in sorted(glob.glob("E:/RPG/SourceArt/Apex/Chunks/SM_Wreck_*.fbx")):
    name = os.path.splitext(os.path.basename(path))[0]
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    data = ui.get_editor_property("static_mesh_import_data")
    data.set_editor_property("combine_meshes", True)
    data.set_editor_property("auto_generate_collision", True)
    task = unreal.AssetImportTask()
    for key, value in (("filename", path), ("destination_path", DEST), ("destination_name", name), ("automated", True),
                       ("replace_existing", True), ("options", ui)):
        task.set_editor_property(key, value)
    asset_tools.import_asset_tasks([task])
    mesh = unreal.load_asset(DEST + "/" + name)
    if not mesh:
        unreal.log_error("HeroVerse: %s import failed" % name)
        continue
    for i, m in enumerate(mesh.get_editor_property("static_materials")):
        mi = unreal.load_asset("/Game/Characters/Apex/MI_" + str(m.get_editor_property("material_slot_name")))
        if mi:
            mesh.set_material(i, mi)
        else:
            unreal.log_error("HeroVerse: no material for slot %s" % m.get_editor_property("material_slot_name"))
    eal.save_loaded_asset(mesh)
    b = mesh.get_bounds()
    unreal.log("HeroVerse: imported %s origin %s extent %s" % (name, b.origin, b.box_extent))
