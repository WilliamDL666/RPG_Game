"""Lets light through the leaves of the street trees: the pack's foliage is plain two-sided cardboard.

  .\\Scripts\\test\\go.ps1 -Mats build_tree_materials.py

Copies the leaf materials of the trees in plan.json to /Game/NYC1950/HeroVerse (they derive from the marketplace pack, so they stay out of git) with the
Two Sided Foliage model. build_manhattan.py hands the copies to the trees by name: MI_X -> MI_X_City.
"""
import json
import os

import unreal

mel, eal = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
MP = unreal.MaterialProperty
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
TO = "/Game/NYC1950/HeroVerse/"
log = lambda m: unreal.log("HeroVerse: " + str(m))


def leafy(base):
    """The pack's foliage master with light passing through the leaf."""
    path = TO + base.get_name() + "_City"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    eal.duplicate_asset(base.get_path_name().split(".")[0], path)
    m = unreal.load_asset(path)
    node, pin = mel.get_material_property_input_node(m, MP.MP_BASE_COLOR), mel.get_material_property_input_node_output_name(m, MP.MP_BASE_COLOR)
    log("%s: base colour comes from %s '%s'" % (base.get_name(), node.get_class().get_name() if node else None, pin))
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("two_sided", True)
    tint = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -500, 900)
    tint.set_editor_property("parameter_name", "Through")
    tint.set_editor_property("default_value", unreal.LinearColor(1.35, 1.45, 0.62, 1.0))
    times = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 850)
    ok = mel.connect_material_expressions(node, pin, times, "A") and mel.connect_material_expressions(tint, "", times, "B") and mel.connect_material_property(times, "", MP.MP_SUBSURFACE_COLOR)
    for use in (unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, unreal.MaterialUsage.MATUSAGE_NANITE):
        mel.set_material_usage(m, use)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    log("%s through light: %s" % (path, ok))
    return m


with open(os.path.join(ROOT, "SourceArt/City/Plan/plan.json")) as f:
    trees = json.load(f)["trees"]
masters = {}
for name in trees:
    mesh = unreal.load_asset("/Game/NYC1950/Meshes/Foliage/" + name)
    b = mesh.get_bounding_box()
    ns = mesh.get_editor_property("nanite_settings")
    log("tree %s %.0f x %.0f x %.0f, nanite %s, %d triangles" % (name, b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z, ns.get_editor_property("enabled"), mesh.get_num_triangles(0)))
    for slot in mesh.get_editor_property("static_materials"):
        mat = slot.get_editor_property("material_interface")
        base = mat.get_base_material() if mat else None
        if not base:
            continue
        masked = base.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_MASKED
        log("  slot %s: %s of %s, %s, %s" % (slot.get_editor_property("material_slot_name"), mat.get_name(), base.get_name(), base.get_editor_property("shading_model"), "masked" if masked else "solid"))
        if not masked:
            continue
        key = base.get_path_name()
        if key not in masters:
            masters[key] = leafy(base)
        if isinstance(mat, unreal.MaterialInstanceConstant):
            path = TO + mat.get_name() + "_City"
            if eal.does_asset_exist(path):
                eal.delete_asset(path)
            eal.duplicate_asset(mat.get_path_name().split(".")[0], path)
            mi = unreal.load_asset(path)
            mel.set_material_instance_parent(mi, masters[key])
            mel.update_material_instance(mi)
            eal.save_loaded_asset(mi)
