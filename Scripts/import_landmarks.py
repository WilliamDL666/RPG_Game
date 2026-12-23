"""Imports the landmarks built by blender_build_landmarks.py into /Game/City/Landmarks as static meshes.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_landmarks.py"     (HV_ONLY=SM_Radar* for some)

Also the robots' gear (blender_build_apex_gear.py) into /Game/Characters/Apex/Gear.
ACityLandmarks and AEnemyCharacter make the materials at runtime from the slot names. Collision is the mesh itself, so heroes can
stand under the station canopy, on the train and between the garden beds.
"""
import glob
import os

import unreal

unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

found = []
for folder, target in (("City/Landmarks", "/Game/City/Landmarks"), ("Apex/Gear", "/Game/Characters/Apex/Gear")):
    found += [(p, target) for p in sorted(glob.glob("E:/RPG/SourceArt/%s/%s.fbx" % (folder, os.environ.get("HV_ONLY", "SM_*"))))]
for path, DEST in found:
    name = os.path.splitext(os.path.basename(path))[0]
    ui = unreal.FbxImportUI()
    for key, value in (("import_mesh", True), ("import_as_skeletal", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH),
                       ("import_materials", False), ("import_textures", False)):
        ui.set_editor_property(key, value)
    data = ui.get_editor_property("static_mesh_import_data")
    data.set_editor_property("combine_meshes", True)
    data.set_editor_property("auto_generate_collision", name == "SM_Crate")
    task = unreal.AssetImportTask()
    for key, value in (("filename", path), ("destination_path", DEST), ("destination_name", name), ("automated", True), ("replace_existing", True), ("options", ui)):
        task.set_editor_property(key, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset(DEST + "/" + name)
    if not mesh:
        unreal.log_error("HeroVerse: %s import failed" % name)
        continue
    mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    if name == "SM_Crate":   # it falls and is thrown, which needs a simple shape
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
    unreal.log("HeroVerse: imported %s, slots %s, bounds %s" % (name, slots, mesh.get_bounds().box_extent))
