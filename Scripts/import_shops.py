"""Imports the shop fronts built by blender_build_shops.py into /Game/City/Shops (HV_ONLY=SM_Shop_Deli,SM_Lobby for some).

  .\\Scripts\\test\\go.ps1 -Mats build_shop_materials.py,import_shops.py

Nanite, the shared M_Shop* materials by slot name, one box of collision per front (the UCX_ part in the file).
"""
import glob
import os

import unreal

unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
DEST = "/Game/City/Shops"
for path in sorted(p for only in os.environ.get("HV_ONLY", "SM_*").split(",") for p in glob.glob(os.path.join(ROOT, "SourceArt", "City", "Shops", only + ".fbx"))):
    name = os.path.splitext(os.path.basename(path))[0]
    ui = unreal.FbxImportUI()
    for key, value in (("import_mesh", True), ("import_as_skeletal", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH), ("import_materials", False), ("import_textures", False)):
        ui.set_editor_property(key, value)
    data = ui.get_editor_property("static_mesh_import_data")
    for key, value in (("combine_meshes", True), ("auto_generate_collision", False), ("generate_lightmap_u_vs", False), ("build_nanite", True), ("remove_degenerates", True),
                       ("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS), ("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)):
        data.set_editor_property(key, value)
    task = unreal.AssetImportTask()
    for key, value in (("filename", path), ("destination_path", DEST), ("destination_name", name), ("automated", True), ("replace_existing", True), ("replace_existing_settings", True), ("options", ui)):
        task.set_editor_property(key, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset(DEST + "/" + name)
    if not mesh:
        unreal.log_error("HeroVerse: %s import failed" % name)
        continue
    slots = []
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        key = str(slot.get_editor_property("material_slot_name")).split(".")[0]
        look = unreal.load_asset(DEST + "/" + key)
        if look: mesh.set_material(i, look)
        slots.append(key if look else "MISSING " + key)
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", True)
    nanite.set_editor_property("max_edge_length_factor", 1.0)   # panes and boards are loose quads: without this Nanite folds them away in the distance
    mesh.set_editor_property("nanite_settings", nanite)
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    box = mesh.get_bounding_box()
    boxes = len(mesh.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("convex_elems"))
    unreal.log("HeroVerse: %s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f, %d hull, %s" % (name, box.min.x, box.max.x, box.min.y, box.max.y, box.min.z, box.max.z, boxes, " ".join(s.replace("M_Shop", "") for s in slots)))
