"""Imports the street pieces built by blender_build_ground.py into /Game/City/Ground, with Nanite, their materials and their collision.

  HV_BATCH=build_ground_materials.py,import_ground.py  (materials first; HV_ONLY=SM_Gr_Zebra for some)"""
import glob
import os

import unreal

FOLDER = "/Game/City/Ground"
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt/City/Ground")
SLOTS = {"Asphalt": "M_Asphalt", "PaintWhite": "MI_Paint_White", "PaintYellow": "MI_Paint_Yellow", "PaintBus": "MI_Paint_Bus", "PaintBike": "MI_Paint_Bike", "Crosswalk": "M_Crosswalk",
         "Sidewalk": "M_Sidewalk", "Kerb": "MI_Kerb", "Tactile": "MI_Tactile", "Litter": "M_StreetBits", "Iron": "MI_Iron"}
SOLID = ("Road", "Cross", "Lot", "Walk")
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

for path in sorted(glob.glob("%s/%s.fbx" % (SRC, os.environ.get("HV_ONLY", "SM_Gr_*")))):
    name = os.path.splitext(os.path.basename(path))[0]
    ui = unreal.FbxImportUI()
    for key, value in (("import_mesh", True), ("import_as_skeletal", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH), ("import_materials", False), ("import_textures", False)):
        ui.set_editor_property(key, value)
    data = ui.get_editor_property("static_mesh_import_data")
    for key, value in (("combine_meshes", True), ("auto_generate_collision", False), ("generate_lightmap_u_vs", False), ("remove_degenerates", True), ("build_nanite", True),
                       ("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS), ("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)):
        data.set_editor_property(key, value)
    task = unreal.AssetImportTask()
    for key, value in (("filename", path), ("destination_path", FOLDER), ("destination_name", name), ("automated", True), ("replace_existing", True), ("options", ui)):
        task.set_editor_property(key, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset(FOLDER + "/" + name)
    if not mesh:
        unreal.log_error("HeroVerse: %s import failed" % name)
        continue
    slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
    for i, slot in enumerate(slots):
        mesh.set_material(i, unreal.load_asset(FOLDER + "/" + SLOTS[slot.split(".")[0]]))
    # Paint lies 6 mm above the road. Automatic precision would snap both to a coarser grid and they would fight; 1/64 cm keeps them apart.
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.enabled = True
    nanite.set_editor_property("position_precision", 6)
    nanite.set_editor_property("normal_precision", 12)
    nanite.set_editor_property("fallback_percent_triangles", 1.0)
    nanite.set_editor_property("max_edge_length_factor", 1.0)      # flat strips would collapse to triangles in the distance, see fix_nanite_holes.py
    mesh.set_editor_property("nanite_settings", nanite)
    solid = name.split("_")[2] in SOLID or name.startswith("SM_Gr_Walk")
    body = mesh.get_editor_property("body_setup")
    # The mesh itself is the floor; paint, leaves and lids have no body at all.
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if solid else unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    mesh.set_editor_property("light_map_coordinate_index", 0)
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    b = mesh.get_bounding_box()
    unreal.log("HeroVerse: imported %s, slots %s, x %.0f..%.0f y %.0f..%.0f z %.1f..%.1f" % (
        name, slots, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z))
unreal.log("HeroVerse: ground import done")
