"""Imports the traversal clips (blender_build_traversal_anims.py) onto SK_Mannequin as /Game/Characters/Hero/Anims/Trav_*.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_traversal_anims.py"
"""
import unreal

SRC = "E:/RPG/SourceArt/Hero/Anims/%s.fbx"
DEST = "/Game/Characters/Hero/Anims"
eal = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
skeleton = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")

import os
NAMES = [n for n in os.environ.get("HV_CLIPS", "Trav_Swing,Trav_WallIdle,Trav_WallCrawl").split(",") if n]
for name in NAMES:
    # Import over an existing clip: hero classes reference it, and force-deleting it crashes the commandlet.
    ui = unreal.FbxImportUI()
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION)
    ui.set_editor_property("import_mesh", False)
    ui.set_editor_property("import_animations", True)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("skeleton", skeleton)
    data = ui.get_editor_property("anim_sequence_import_data")
    data.set_editor_property("import_bone_tracks", True)
    data.set_editor_property("use_default_sample_rate", True)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", SRC % name)
    task.set_editor_property("destination_path", DEST)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("options", ui)
    asset_tools.import_asset_tasks([task])
    # The importer may append the take name; find whatever it made and settle it under the clean name.
    made = [p for p in eal.list_assets(DEST, recursive=False) if name in p and "AnimSequence" in str(unreal.EditorAssetLibrary.find_asset_data(p).asset_class_path.asset_name)]
    if made and not eal.does_asset_exist(DEST + "/" + name):
        eal.rename_asset(made[0].split(".")[0], DEST + "/" + name)
    anim = unreal.load_asset(DEST + "/" + name)
    if anim:
        eal.save_loaded_asset(anim)
        unreal.log("HeroVerse: imported %s, %.2f s" % (name, anim.get_play_length()))
    else:
        unreal.log_error("HeroVerse: %s import failed (found %s)" % (name, made))
