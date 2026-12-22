"""Prints what a level contains: actor classes, lights, bounds, tallest meshes, player starts.

  set HV_LEVEL=/Game/NewYorkCity/Maps/NewYorkCity
  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/inspect_level.py"
"""
import collections
import os

import unreal

LEVEL = os.environ.get("HV_LEVEL", "/Game/NewYorkCity/Maps/NewYorkCity")
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les.load_level(LEVEL)
actors = eas.get_all_level_actors()
classes = collections.Counter(a.get_class().get_name() for a in actors)
unreal.log("LEVEL %s: %d actors" % (LEVEL, len(actors)))
for name, count in classes.most_common(40):
    unreal.log("LEVEL   %5d %s" % (count, name))

lo = [1e18] * 3
hi = [-1e18] * 3
meshes = collections.Counter()
tall = []
for a in actors:
    if isinstance(a, unreal.StaticMeshActor):
        comp = a.static_mesh_component
        mesh = comp.static_mesh
        if mesh:
            meshes[mesh.get_name()] += 1
        origin, extent = a.get_actor_bounds(False)
        if extent.x > 50000 or extent.y > 50000:
            continue
        for i, (o, e) in enumerate(((origin.x, extent.x), (origin.y, extent.y), (origin.z, extent.z))):
            lo[i] = min(lo[i], o - e)
            hi[i] = max(hi[i], o + e)
        tall.append((origin.z + extent.z, mesh.get_name() if mesh else "?", round(extent.x), round(extent.y)))
unreal.log("LEVEL bounds min %s max %s" % ([round(v) for v in lo], [round(v) for v in hi]))
tall.sort(reverse=True)
for t in tall[:15]:
    unreal.log("LEVEL tall %s" % (t,))
for name, count in meshes.most_common(25):
    unreal.log("LEVEL mesh %4d %s" % (count, name))
for a in actors:
    if isinstance(a, (unreal.PlayerStart, unreal.Light, unreal.SkyLight, unreal.ExponentialHeightFog, unreal.PostProcessVolume,
                      unreal.SkyAtmosphere)) or "Sky" in a.get_class().get_name():
        unreal.log("LEVEL special %s %s at %s" % (a.get_class().get_name(), a.get_actor_label(), a.get_actor_location()))
