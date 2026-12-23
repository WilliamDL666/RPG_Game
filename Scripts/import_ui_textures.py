"""Imports the HUD portraits and ability icons from SourceArt/UI into /Game/UI as UI textures.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_ui_textures.py"
"""
import glob
import os

import unreal

SRC = "E:/RPG/SourceArt/UI"
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary

count = 0
for path in sorted(glob.glob(os.path.join(SRC, os.environ.get("HV_ONLY", "T_*") + ".png"))):
    name = os.path.splitext(os.path.basename(path))[0]
    folder = "/Game/UI/Portraits" if name.startswith("T_Portrait_") else "/Game/UI/Skin" if name.startswith("T_Skin_") else "/Game/UI/Icons"
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path)
    task.set_editor_property("destination_path", folder)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    asset_tools.import_asset_tasks([task])
    texture = unreal.load_asset(folder + "/" + name)
    # Crisp, uncompressed-looking UI art: no mips, UI group, alpha kept.
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    eal.save_loaded_asset(texture)
    count += 1
unreal.log("HeroVerse: imported %d UI textures" % count)
