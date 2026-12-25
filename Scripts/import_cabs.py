"""Imports the car interiors built by blender_build_cabs.py into /Game/City/Cars/Cab: SM_CarCab_<Model>, SM_CarCab_Wheel_Car, SM_CarCab_Wheel_Big.

  HV_BATCH=build_cab_materials.py,import_cabs.py   (see import_batch.py; HV_ONLY=Taxi,Bus for some)

Nanite, no collision (SM_CarCab_Glass_<Model>, the windscreen, is an ordinary mesh). Slots: M_Cab = the inside, M_CarPaint = the bonnet and the door mirrors, M_CabDisplay = the instrument pane.
"""
import glob
import json
import os

import unreal

SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "City", "Cars", "Cab").replace("\\", "/")
CARS = "/Game/City/Cars"
DEST = CARS + "/Cab"
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
eal = unreal.EditorAssetLibrary
only = [n for n in os.environ.get("HV_ONLY", "").split(",") if n]

for path in sorted(glob.glob(SRC + "/SM_CarCab_*.fbx")):
    name = os.path.splitext(os.path.basename(path))[0]
    wheel, glass, model = "_Wheel_" in name, "_Glass_" in name, name.split("_")[-1]
    if only and (("Wheels" if wheel else model) not in only):
        continue
    ui = unreal.FbxImportUI()
    for key, value in (("import_mesh", True), ("import_as_skeletal", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH), ("import_materials", False), ("import_textures", False)):
        ui.set_editor_property(key, value)
    data = ui.get_editor_property("static_mesh_import_data")
    for key, value in (("combine_meshes", True), ("auto_generate_collision", False), ("generate_lightmap_u_vs", False), ("build_nanite", True), ("remove_degenerates", True),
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
    nanite.enabled = not glass                               # Nanite draws nothing translucent; the sheet has 1000 triangles
    nanite.set_editor_property("position_precision", 7)      # 1/128 cm: a thread is half a millimetre thick, half a metre from the eye
    nanite.set_editor_property("normal_precision", 14)
    nanite.set_editor_property("max_edge_length_factor", 1.0)
    nanite.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
    nanite.set_editor_property("fallback_percent_triangles", 0.04)
    mesh.set_editor_property("nanite_settings", nanite)
    slots = [str(slot.get_editor_property("material_slot_name")) for slot in mesh.get_editor_property("static_materials")]
    # The two wheels are shared: the car's wears the sedan's colours until the game gives it the colours of the car it sits in.
    model = {"Car": "Sedan", "Big": "Truck"}.get(model, model) if wheel else model
    want = {"M_Cab": DEST + "/MI_Cab_" + model, "M_CabDisplay": DEST + "/MI_CabDisplay_" + model, "M_CarPaint": CARS + "/MI_CarPaint_" + model, "M_CabGlass": DEST + "/MI_CabGlass_" + model}
    missing = []
    for i, key in enumerate(slots):
        look = unreal.load_asset(want.get(key, DEST + "/" + key))
        if look:
            mesh.set_material(i, look)
        if not look or mesh.get_material(i) != look:
            missing.append(key)
    body = mesh.get_editor_property("body_setup")
    if body:
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)    # there is none: rays pass
    eal.save_loaded_asset(mesh)
    box = mesh.get_bounding_box()
    unreal.log("HeroVerse: %s, slots %s%s, %s .. %s" % (name, slots, " MISSING " + ",".join(missing) if missing else "", tuple(round(v, 1) for v in box.min.to_tuple()), tuple(round(v, 1) for v in box.max.to_tuple())))
unreal.log("HeroVerse: cabs imported")
