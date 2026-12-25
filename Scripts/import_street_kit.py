"""Imports the street kit built by blender_build_street_kit.py into /Game/City/Street: Nanite on, materials by slot name, box collision from the UBX_ parts.

  .\\Scripts\\test\\go.ps1 -Mats build_street_kit_materials.py,import_street_kit.py          (HV_ONLY=Lamp,Hydrant for some; materials first, they are looked up here)
"""
import glob
import os

import unreal

unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
eal = unreal.EditorAssetLibrary
DEST = "/Game/City/Street"
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt/City/Street/")
FLAT = ("Manhole", "StormGrate", "VentGrate", "CellarDoor", "BusShelter_Glass")   # nothing to bump into
SLOTS = {"St_SignalRed": "MI_SignalRed", "St_SignalAmber": "MI_SignalAmber", "St_SignalGreen": "MI_SignalGreen"}
only = os.environ.get("HV_ONLY", "")

for path in sorted(glob.glob(SRC + "SM_St_*.fbx")):
    name = os.path.splitext(os.path.basename(path))[0]
    short = name[6:]
    if only and short not in only.split(","):
        continue
    ui = unreal.FbxImportUI()
    for key, value in (("import_mesh", True), ("import_as_skeletal", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH), ("import_materials", False), ("import_textures", False)):
        ui.set_editor_property(key, value)
    data = ui.get_editor_property("static_mesh_import_data")
    for key, value in (("combine_meshes", True), ("auto_generate_collision", False), ("one_convex_hull_per_ucx", True), ("generate_lightmap_u_vs", False), ("remove_degenerates", True),
                       ("build_nanite", short != "BusShelter_Glass"), ("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE),
                       ("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS), ("normal_generation_method", unreal.FBXNormalGenerationMethod.MIKK_T_SPACE)):
        data.set_editor_property(key, value)
    task = unreal.AssetImportTask()
    for key, value in (("filename", path), ("destination_path", DEST), ("destination_name", name), ("automated", True), ("replace_existing", True), ("options", ui)):
        task.set_editor_property(key, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset(DEST + "/" + name)
    if not mesh:
        unreal.log_error("HeroVerse: %s import failed" % name)
        continue
    slots = [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("static_materials")]
    missing = []
    for i, slot in enumerate(slots):
        slot = slot.split(".")[0]
        for asset in (SLOTS.get(slot, ""), "MI_" + slot, "M_" + slot):
            if asset and eal.does_asset_exist(DEST + "/" + asset):
                mesh.set_material(i, unreal.load_asset(DEST + "/" + asset))
                break
        else:
            missing.append(slot)
    settings = mesh.get_editor_property("nanite_settings")
    if short != "BusShelter_Glass":
        settings.enabled = True
        settings.set_editor_property("max_edge_length_factor", 1.0)      # panels and signs are loose quads: without this they vanish in the distance, see fix_nanite_holes.py
        mesh.set_editor_property("nanite_settings", settings)
    body = mesh.get_editor_property("body_setup")
    if body:
        geometry = body.get_editor_property("agg_geom")
        count = len(geometry.get_editor_property("box_elems")) + len(geometry.get_editor_property("convex_elems"))
        # Simple shapes answer everything: the hulls are close enough for feet, thrown cars and camera sweeps alike.
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX if count or short in FLAT else unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    else:
        count = -1
    eal.save_loaded_asset(mesh)
    bounds = mesh.get_bounds()
    unreal.log("HeroVerse: imported %s, %d triangles, slots %s, %d collision shapes, centre %s, half size %s%s" % (
        name, mesh.get_num_triangles(0), ",".join(slots), count, bounds.origin.to_tuple(), bounds.box_extent.to_tuple(), ", NO MATERIAL FOR " + ",".join(missing) if missing else ""))
