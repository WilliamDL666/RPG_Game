"""Writes every static mesh of NYC_Modern (name, bounds) to Saved/nyc_modern_meshes.json for offline layout work."""
import json
import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/NYC_Modern")
rows = []
for a in eas.get_all_level_actors():
    if not isinstance(a, unreal.StaticMeshActor):
        continue
    mesh = a.static_mesh_component.static_mesh
    o, e = a.get_actor_bounds(False)
    r = a.get_actor_rotation()
    rows.append([mesh.get_name() if mesh else "", round(o.x), round(o.y), round(o.z), round(e.x), round(e.y), round(e.z), round(r.yaw)])
for a in eas.get_all_level_actors():
    if isinstance(a, unreal.PlayerStart):
        p = a.get_actor_location()
        rows.append(["__PlayerStart", round(p.x), round(p.y), round(p.z), 0, 0, 0, 0])
json.dump(rows, open("E:/RPG/Saved/nyc_modern_meshes.json", "w"))
unreal.log("TOWERS wrote %d meshes" % len(rows))
