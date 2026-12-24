"""Runs several import scripts in one commandlet start (starting the editor is the slow part).

  set HV_BATCH=import_hero_armor.py,import_ui_textures.py
  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_batch.py"
"""
import os
import traceback

import unreal

for name in os.environ["HV_BATCH"].split(","):
    path = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Scripts", name.strip())
    try:
        exec(compile(open(path, encoding="utf-8").read(), path, "exec"), {"__name__": "__main__", "__file__": path})
        unreal.log("HeroVerse: batch done " + name)
    except Exception:
        unreal.log_error("HeroVerse: batch FAILED %s\n%s" % (name, traceback.format_exc()))
