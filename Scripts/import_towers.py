"""Imports the skyline (blender_build_towers.py) into /Game/City/Towers: Nanite, materials by slot, collision from the boxes and hulls in the file.

  HV_BATCH=build_tower_materials.py,import_towers.py  (see import_batch.py; HV_ONLY=SM_Tower_01,SM_Mid_03 for some)

towers.json next to the sources lists width, depth, height, roofs to land on and the skin of every slot."""
import json
import os

import unreal

unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
FOLDER, eal = "/Game/City/Towers", unreal.EditorAssetLibrary
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "City", "Towers")
book = json.load(open(os.path.join(SRC, "towers.json"), encoding="utf-8"))
only = [n for n in os.environ.get("HV_ONLY", "").split(",") if n]

for name, info in sorted(book.items()):
    if only and name not in only:
        continue
    ui = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, import_materials=False, import_textures=False, automated_import_should_detect_type=False).items():
        ui.set_editor_property(k, v)
    data = ui.get_editor_property("static_mesh_import_data")
    for k, v in dict(combine_meshes=True, auto_generate_collision=False, one_convex_hull_per_ucx=True, generate_lightmap_u_vs=False, remove_degenerates=True, build_nanite=True, reorder_material_to_fbx_order=True,
                     normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, vertex_color_import_option=unreal.VertexColorImportOption.IGNORE).items():
        try:
            data.set_editor_property(k, v)
        except Exception as error:
            unreal.log_warning("HeroVerse: %s not set: %s" % (k, error))
    task = unreal.AssetImportTask()
    for k, v in dict(filename=os.path.join(SRC, name + ".fbx"), destination_path=FOLDER, destination_name=name, automated=True, replace_existing=True, save=False, options=ui).items():
        task.set_editor_property(k, v)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset(FOLDER + "/" + name)
    if not mesh:
        unreal.log_error("HeroVerse: %s import failed" % name)
        continue
    slots = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
    for i, slot in enumerate(slots):
        skin = info["slots"].get(slot)
        mesh.set_material(i, unreal.load_asset(FOLDER + ("/M_TowerLeaf" if skin == "Leaf" else "/MI_Twr_" + str(skin))))
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", True)
    nanite.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)      # only Lumen's cards and ray tests ever see it
    nanite.set_editor_property("fallback_percent_triangles", 0.03)
    mesh.set_editor_property("nanite_settings", nanite)
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    eal.save_loaded_asset(mesh)
    box = mesh.get_bounding_box()
    geo = body.get_editor_property("agg_geom")
    unreal.log("HeroVerse: %s %s boxes %d hulls %d, %s .. %s" % (name, slots, len(geo.get_editor_property("box_elems")), len(geo.get_editor_property("convex_elems")),
                                                                 [round(v) for v in (box.min.x, box.min.y, box.min.z)], [round(v) for v in (box.max.x, box.max.y, box.max.z)]))
