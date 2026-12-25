"""Glass for the houses of the old town pack, whose dark panes are plain black paint.

  .\\Scripts\\test\\go.ps1 -Mats build_house_glass.py

M_HouseGlass (in /Game/City/Look, free of the pack) mirrors sky and street and shows a room behind every window; it needs no texture coordinates, so it fits any wall.
build_manhattan.py puts it on every house slot that build_house_glass.py lists in SourceArt/City/Plan/house_glass.json (opaque materials with Glass in their name).
"""
import json
import os

import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
MP, OUT = unreal.MaterialProperty, unreal.CustomMaterialOutputType
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
PLAN = os.path.join(ROOT, "SourceArt/City/Plan")
FOLDER, NAME = "/Game/City/Look", "M_HouseGlass"

source = open(os.path.join(ROOT, "Scripts/add_city_windows.py"), encoding="utf-8").read()
rooms = source[source.index('ROOMS = FIND + """') + 18:]
rooms = "float3 P = WSDemote(WP); float Pane = 1;" + rooms[:rooms.index('"""')]
mirror = """float3 P = WSDemote(WP);
float Lean = frac(sin(dot(floor(P.xz / float2(118, 152)) + floor(P.y / 118), float2(12.9898, 78.233))) * 43758.5453);
Rough = 0.05 + 0.07 * Lean;
return float3(0.15, 0.17, 0.18) * (0.85 + 0.3 * Lean);"""

path = FOLDER + "/" + NAME
m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(NAME, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
mel.delete_all_material_expressions(m)
for flag in ("used_with_nanite", "used_with_instanced_static_meshes"):
    m.set_editor_property(flag, True)


def node(kind, y, **props):
    n = mel.create_material_expression(m, getattr(unreal, "MaterialExpression" + kind), -700, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def custom(code, y, links, more=()):
    n = node("Custom", y, code=code, output_type=OUT.CMOT_FLOAT3)
    ins, outs = [], []
    for name in links:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        ins.append(i)
    for name in more:
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", name)
        o.set_editor_property("output_type", OUT.CMOT_FLOAT1)
        outs.append(o)
    n.set_editor_property("inputs", ins)
    n.set_editor_property("additional_outputs", outs)
    for name, a in links.items():
        assert mel.connect_material_expressions(a, "", n, name), name
    return n


where, normal, eye = node("WorldPosition", 0), node("VertexNormalWS", 100), node("CameraVectorWS", 200)
night = node("CollectionParameter", 300, collection=unreal.load_asset("/Game/City/MPC_City"), parameter_name="Night")
boost = node("ScalarParameter", 400, parameter_name="WindowBoost", default_value=2.6)
inside = custom(rooms, 500, dict(WP=where, N=normal, V=eye, Night=night, Boost=boost))
face = custom(mirror, 700, dict(WP=where), ("Rough",))
assert mel.connect_material_property(inside, "", MP.MP_EMISSIVE_COLOR) and mel.connect_material_property(face, "return", MP.MP_BASE_COLOR) and mel.connect_material_property(face, "Rough", MP.MP_ROUGHNESS)
assert mel.connect_material_property(node("Constant", 900, r=1.0), "", MP.MP_METALLIC)
mel.recompile_material(m)
eal.save_loaded_asset(m)

with open(os.path.join(PLAN, "plan.json")) as f:
    plan = json.load(f)
found, seen = {}, {}
for mesh_path in sorted({h["mesh"] for h in plan["houses"]} | {k.split("|")[1] for k in plan["sets"] if k.startswith("Horizon")}):
    if "NYCB" not in mesh_path:
        continue
    for i, slot in enumerate(unreal.load_asset(mesh_path).get_editor_property("static_materials")):
        mat = slot.get_editor_property("material_interface")
        if not mat or "glass" not in mat.get_name().lower():
            continue
        base = mat.get_base_material()
        solid = base.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_OPAQUE
        seen.setdefault("%s of %s, %s" % (mat.get_name(), base.get_name(), "solid" if solid else "see-through"), []).append(mesh_path.rsplit("_", 1)[1])
        if solid:
            found.setdefault(mesh_path, []).append(i)
for k, v in sorted(seen.items()):
    unreal.log("HeroVerse: house glass %s: %s" % (k, " ".join(v)))
with open(os.path.join(PLAN, "house_glass.json"), "w") as f:
    json.dump(found, f, indent=1)
unreal.log("HeroVerse: %d houses get new glass" % len(found))
