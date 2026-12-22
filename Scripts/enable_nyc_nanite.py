"""Turns on Nanite for the 1950s NYC pack's static meshes (UE4-era assets ship without it).

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/enable_nyc_nanite.py"

Without Nanite the city's thousands of meshes overflow virtual shadow map marking and push draw calls past
3000 at street level. Meshes using translucent materials (glass, water) stay as they are.
"""
import unreal

import os
ROOT = os.environ.get("HV_NANITE_ROOT", "/Game/NYC1950")  # /Game/NewYorkCity for the modern pack
eal = unreal.EditorAssetLibrary
registry = unreal.AssetRegistryHelpers.get_asset_registry()

SKIP_BLEND = (unreal.BlendMode.BLEND_TRANSLUCENT, unreal.BlendMode.BLEND_ADDITIVE, unreal.BlendMode.BLEND_MODULATE)


def is_translucent(mesh):
    for slot in mesh.static_materials:
        material = slot.material_interface
        base = material.get_base_material() if material else None
        if base and base.get_editor_property("blend_mode") in SKIP_BLEND:
            return True
    return False


filter = unreal.ARFilter(class_paths=[unreal.TopLevelAssetPath("/Script/Engine", "StaticMesh")],
                         package_paths=[ROOT], recursive_paths=True)
assets = registry.get_assets(filter)
enabled = skipped = already = 0
for i, data in enumerate(assets):
    mesh = data.get_asset()
    settings = mesh.get_editor_property("nanite_settings")
    if settings.enabled:
        already += 1
        continue
    if is_translucent(mesh):
        skipped += 1
        continue
    settings.enabled = True
    mesh.set_editor_property("nanite_settings", settings)
    eal.save_loaded_asset(mesh, only_if_is_dirty=False)
    enabled += 1
    if i % 100 == 0:
        unreal.log("HeroVerse: nanite %d / %d" % (i, len(assets)))

unreal.log("HeroVerse: nanite enabled on %d meshes, %d translucent skipped, %d already on" % (enabled, skipped, already))
