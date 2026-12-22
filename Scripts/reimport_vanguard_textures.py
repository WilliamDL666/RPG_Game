"""Re-imports the Vanguard colour and ORM textures after repaint_vanguard.py, keeping their texture settings."""
import unreal

eal = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
for name, srgb, compression in (("T_Vanguard_D", True, unreal.TextureCompressionSettings.TC_DEFAULT),
                                ("T_Vanguard_ORM", False, unreal.TextureCompressionSettings.TC_MASKS)):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", "E:/RPG/SourceArt/Vanguard/%s.png" % name)
    task.set_editor_property("destination_path", "/Game/Characters/Vanguard")
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    asset_tools.import_asset_tasks([task])
    tex = unreal.load_asset("/Game/Characters/Vanguard/" + name)
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", compression)
    eal.save_loaded_asset(tex)
    unreal.log("HeroVerse: reimported %s" % name)
