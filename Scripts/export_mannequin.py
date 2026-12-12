"""Exports the UE mannequin (mesh + skeleton) to FBX so Blender can build cartoon heroes on the same bones.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/export_mannequin.py"
"""
import unreal

OUT = "E:/RPG/SourceArt/Toon/SKM_Manny.fbx"

task = unreal.AssetExportTask()
task.set_editor_property("object", unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"))
task.set_editor_property("filename", OUT)
task.set_editor_property("automated", True)
task.set_editor_property("replace_identical", True)
task.set_editor_property("prompt", False)
task.set_editor_property("exporter", unreal.SkeletalMeshExporterFBX())
options = unreal.FbxExportOption()
options.set_editor_property("ascii", False)
task.set_editor_property("options", options)
ok = unreal.Exporter.run_asset_export_task(task)
unreal.log("HeroVerse: mannequin export %s -> %s" % (ok, OUT))
