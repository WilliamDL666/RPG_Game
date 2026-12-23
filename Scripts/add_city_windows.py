"""Lights the city's windows after dark.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/add_city_windows.py"

The New York pack paints its windows into the facade textures: near-black and glossy. This adds one custom node to
the pack's facade master (M_Main01, local only: the pack is not in the repository) that finds that glass, splits the
wall into rooms in world space and lights a random share of them, scaled by "Night" in /Game/City/MPC_City, which
ACityClock drives. Safe to run again: it rewrites its own node. To undo, extract the pack again.
"""
import unreal

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty
MASTER = "/Game/NewYorkCity/Materials/M_Main01"
MPC = "/Game/City/MPC_City"
MARK = "HeroVerse windows"

CODE = """
float3 P = WSDemote(WP);
float Lum = dot(BC, float3(0.21, 0.72, 0.07));
float Glass = (1 - smoothstep(0.010, 0.030, Lum)) * (1 - smoothstep(0.25, 0.45, Rough));
Glass *= step(abs(N.z), 0.35) * smoothstep(380, 520, P.z) * Night;
if (Glass <= 0.001) return float3(0, 0, 0);
float3 T = normalize(cross(float3(0, 0, 1), N));
float2 G = float2(dot(P, T) / 310.0, P.z / 345.0);
float2 Room = floor(G);
float2 F = frac(G);
float Face = floor(N.x * 2.5 + 0.5) * 3.1 + floor(N.y * 2.5 + 0.5) * 5.7;
float A = frac(sin(dot(Room, float2(12.9898, 78.233)) + Face) * 43758.5453);
float B = frac(sin(dot(Room, float2(39.3468, 11.135)) + Face) * 24634.6345);
float Floor = frac(sin(Room.y * 7.13 + Face) * 9631.77);
float Lit = step(A, Floor > 0.86 ? 0.75 : 0.26);
float3 Tone = B > 0.76 ? float3(0.55, 0.78, 1.0) : lerp(float3(1.0, 0.52, 0.2), float3(1.0, 0.76, 0.46), B);
float Blind = B < 0.3 ? 0.35 + 0.65 * step(0.45, F.y) : 1.0;
return Tone * Lit * Glass * Blind * (0.45 + 0.55 * B) * lerp(0.55, 1.15, F.y) * Boost;
"""

if not eal.does_asset_exist(MPC):
    unreal.AssetToolsHelpers.get_asset_tools().create_asset("MPC_City", "/Game/City", unreal.MaterialParameterCollection,
                                                            unreal.MaterialParameterCollectionFactoryNew())
mpc = unreal.load_asset(MPC)
if not mpc.get_editor_property("scalar_parameters"):
    night = unreal.CollectionScalarParameter()
    night.set_editor_property("parameter_name", "Night")
    night.set_editor_property("default_value", 0.0)
    mpc.set_editor_property("scalar_parameters", [night])
eal.save_loaded_asset(mpc)

master = unreal.load_asset(MASTER)
node = mel.get_material_property_input_node(master, MP.MP_EMISSIVE_COLOR)
if node and node.get_editor_property("desc") != MARK:
    raise RuntimeError("M_Main01 already has an emissive input that is not ours")
if not node:
    node = mel.create_material_expression(master, unreal.MaterialExpressionCustom, -300, 500)
    node.set_editor_property("desc", MARK)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for name in ("BC", "Rough", "WP", "N", "Night", "Boost"):
        entry = unreal.CustomInput()
        entry.set_editor_property("input_name", name)
        inputs.append(entry)
    node.set_editor_property("inputs", inputs)
    color = mel.get_material_property_input_node(master, MP.MP_BASE_COLOR)
    rough = mel.get_material_property_input_node(master, MP.MP_ROUGHNESS)
    where = mel.create_material_expression(master, unreal.MaterialExpressionWorldPosition, -700, 500)
    normal = mel.create_material_expression(master, unreal.MaterialExpressionVertexNormalWS, -700, 600)
    night = mel.create_material_expression(master, unreal.MaterialExpressionCollectionParameter, -700, 700)
    night.set_editor_property("collection", mpc)
    night.set_editor_property("parameter_name", "Night")
    boost = mel.create_material_expression(master, unreal.MaterialExpressionScalarParameter, -700, 800)
    boost.set_editor_property("parameter_name", "WindowBoost")
    boost.set_editor_property("default_value", 3.0)
    links = [mel.connect_material_expressions(a, out, node, to) for a, out, to in (
        (color, "RGB", "BC"), (rough, "G", "Rough"), (where, "", "WP"), (normal, "", "N"), (night, "", "Night"), (boost, "", "Boost"))]
    links.append(mel.connect_material_property(node, "", MP.MP_EMISSIVE_COLOR))
    if not all(links):
        raise RuntimeError("could not wire the window node: %s" % links)
node.set_editor_property("code", CODE)
mel.recompile_material(master)
eal.save_loaded_asset(master)
unreal.log("HeroVerse: window lights in %s, %d nodes" % (MASTER, mel.get_num_material_expressions(master)))
