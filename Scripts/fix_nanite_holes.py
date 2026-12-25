"""Stops Nanite from dropping window panes and wall panels at a distance.

  HV_BATCH=fix_nanite_holes.py   HV_ROOTS=/Game/NYC1950,/Game/NewYorkCity   (HV_ONLY=SM_NYCB_18,SM_BWall for names that start so,
  or HV_LIST=file.json with the package names: all 1500 meshes take an hour, the 240 the city uses ten minutes)

The buildings of both New York packs are made of thousands of loose, flat quads. Collapsing one corner of a loose quad stays in its
plane, so the simplifier counts it as free and leaves half a window (a triangle) or no wall at all twenty metres away.
MaxEdgeLengthFactor 1 makes the error at least the distance a corner has moved, which is what the eye sees. Local assets only
(the packs are not in the repository): run it again after installing them."""
import json
import os

import unreal

FACTOR = float(os.environ.get("HV_FACTOR", "1"))
only = tuple(n for n in os.environ.get("HV_ONLY", "").split(",") if n)
wanted = set(json.load(open(os.environ["HV_LIST"]))) if os.environ.get("HV_LIST") else None
eal = unreal.EditorAssetLibrary
paths = os.environ.get("HV_ROOTS", "/Game/NYC1950,/Game/NewYorkCity").split(",")
registry = unreal.AssetRegistryHelpers.get_asset_registry()
registry.scan_paths_synchronous(paths, True)
found = registry.get_assets(unreal.ARFilter(class_paths=[unreal.TopLevelAssetPath("/Script/Engine", "StaticMesh")], package_paths=paths, recursive_paths=True))
changed = kept = 0
for i, data in enumerate(found):
    if only and not str(data.asset_name).startswith(only):
        continue
    if wanted is not None and str(data.package_name) not in wanted:
        continue
    mesh = data.get_asset()
    settings = mesh.get_editor_property("nanite_settings")
    if not settings.get_editor_property("enabled") or abs(settings.get_editor_property("max_edge_length_factor") - FACTOR) < 1e-4:
        kept += 1
        continue
    settings.set_editor_property("max_edge_length_factor", FACTOR)
    mesh.set_editor_property("nanite_settings", settings)
    eal.save_loaded_asset(mesh, only_if_is_dirty=False)
    changed += 1
    if changed % 40 == 0:
        unreal.log("HeroVerse: %d changed, %d of %d seen" % (changed, i, len(found)))
        unreal.SystemLibrary.collect_garbage()
unreal.log("HeroVerse: nanite holes: %d meshes rebuilt with factor %g, %d left as they were" % (changed, FACTOR, kept))
