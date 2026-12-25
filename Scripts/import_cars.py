"""Imports the vehicles built by blender_build_cars.py into /Game/City/Cars: SM_Car_<Name> and SM_Car_Wheel_<Name>.

  HV_BATCH=build_car_materials.py,import_cars.py   (see import_batch.py; HV_ONLY=Taxi,Bus for some)

Nanite, one convex hull per body, materials by slot name; paint and glass use the model's own instance (MI_CarPaint_<Name>, MI_CarGlass_<Name>).
"""
import glob
import os

import unreal

SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "City", "Cars").replace("\\", "/")
DEST = "/Game/City/Cars"
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
eal = unreal.EditorAssetLibrary
only = [n for n in os.environ.get("HV_ONLY", "").split(",") if n]

for path in sorted(glob.glob(SRC + "/SM_Car_*.fbx")):
    name = os.path.splitext(os.path.basename(path))[0]
    model = name.split("_")[-1]
    if only and model not in only:
        continue
    ui = unreal.FbxImportUI()
    for key, value in (("import_mesh", True), ("import_as_skeletal", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH), ("import_materials", False), ("import_textures", False)):
        ui.set_editor_property(key, value)
    data = ui.get_editor_property("static_mesh_import_data")
    for key, value in (("combine_meshes", True), ("auto_generate_collision", False), ("one_convex_hull_per_ucx", True), ("generate_lightmap_u_vs", False), ("build_nanite", True), ("remove_degenerates", True),
                       ("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS), ("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)):
        data.set_editor_property(key, value)
    task = unreal.AssetImportTask()
    for key, value in (("filename", path), ("destination_path", DEST), ("destination_name", name), ("automated", True), ("replace_existing", True), ("options", ui)):
        task.set_editor_property(key, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset(DEST + "/" + name)
    if not mesh:
        unreal.log_error("HeroVerse: %s import failed" % name)
        continue
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.enabled = True
    nanite.set_editor_property("position_precision", 5)      # 1/32 cm: shut lines and lettering are only millimetres deep
    nanite.set_editor_property("normal_precision", 12)
    nanite.set_editor_property("max_edge_length_factor", 1.0)   # else loose flat parts (plates, signs, panes) vanish a few dozen metres away
    nanite.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
    nanite.set_editor_property("fallback_percent_triangles", 0.12)
    mesh.set_editor_property("nanite_settings", nanite)
    slots = [str(slot.get_editor_property("material_slot_name")) for slot in mesh.get_editor_property("static_materials")]
    missing = []
    for i, key in enumerate(slots):   # not by writing to the list above: Python only gets copies of its structs
        own = {"M_CarPaint": "MI_CarPaint_" + model, "M_CarGlass": "MI_CarGlass_" + model}.get(key, key)
        look = unreal.load_asset(DEST + "/" + own)
        if look:
            mesh.set_material(i, look)
        if not look or mesh.get_material(i) != look:
            missing.append(key)
    body = mesh.get_editor_property("body_setup")
    if body:
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    eal.save_loaded_asset(mesh)
    hulls = len(body.get_editor_property("agg_geom").get_editor_property("convex_elems")) if body else 0
    box = mesh.get_bounding_box()
    unreal.log("HeroVerse: %s, %d slots%s, %d hulls, %s .. %s" % (name, len(slots), " MISSING " + ",".join(missing) if missing else "", hulls,
               tuple(round(v, 1) for v in box.min.to_tuple()), tuple(round(v, 1) for v in box.max.to_tuple())))
