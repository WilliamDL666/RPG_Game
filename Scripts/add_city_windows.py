"""Turns the painted windows of the old film-set buildings into glass.

  .\\Scripts\\test\\go.ps1 -Mats add_city_windows.py

The New York pack paints its windows into the facade textures: near-black and glossy, so by day whole streets of it are black holes. This adds two
custom nodes to the pack's facade master (M_Main01, local only: the pack is not in the repository). Both find that painted glass by its colour and gloss:
  "HeroVerse glass"    makes it a real mirror for the sky and the houses across the street
  "HeroVerse windows"  shows the rooms behind: a wall, a ceiling with its lamps, blinds. "Night" in /Game/City/MPC_City (driven by ACityClock) lights them
Safe to run again: it rewrites its own nodes. To undo, extract the pack again.
"""
import unreal

mel, eal = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
MP, OUT = unreal.MaterialProperty, unreal.CustomMaterialOutputType
MASTER, MPC = "/Game/NewYorkCity/Materials/M_Main01", "/Game/City/MPC_City"
WINDOWS, GLASS = "HeroVerse windows", "HeroVerse glass"

# Painted glass: dark, glossy, upright. Below the first floor only on things as large as a house, or black bins and lamp posts would be windows too.
FIND = """
float3 P = WSDemote(WP);
float Lum = dot(BC, float3(0.21, 0.72, 0.07));
float Pane = (1 - smoothstep(0.010, 0.030, Lum)) * (1 - smoothstep(0.25, 0.45, Rough)) * step(abs(N.z), 0.35);
Pane *= Size > 900 ? smoothstep(45, 75, P.z) : smoothstep(380, 520, P.z) * step(300, Size);
"""
MIRROR = FIND + """
float Lean = frac(sin(dot(floor(P.xz / float2(155, 172)) + floor(P.y / 155), float2(12.9898, 78.233))) * 43758.5453);
OutRough = lerp(Rough, 0.05 + 0.06 * Lean, Pane);
OutMetal = lerp(Metal, 1, Pane);
return lerp(BC, float3(0.17, 0.195, 0.21) * (0.85 + 0.3 * Lean), Pane);
"""
ROOMS = FIND + """
if (Pane <= 0.001) return float3(0, 0, 0);
float3 T = normalize(float3(-N.y, N.x, 0) + float3(1e-5, 0, 0));
bool Shop = P.z < 420;
float2 Cell = Shop ? float2(620, 420) : float2(310, 345);
float2 G = float2(dot(P, T), Shop ? P.z : P.z - 420) / Cell, Room = floor(G) + (Shop ? 91 : 0), F = frac(G);
float Face = floor(N.x * 2.5 + 0.5) * 3.1 + floor(N.y * 2.5 + 0.5) * 5.7;
float A = frac(sin(dot(Room, float2(12.9898, 78.233)) + Face) * 43758.5453);
float B = frac(sin(dot(Room, float2(39.3468, 11.135)) + Face) * 24634.6345);
float C = frac(sin(dot(Room, float2(7.137, 51.77)) + Face) * 9631.77);
float Floor = frac(sin(Room.y * 7.13 + Face) * 9631.77);
float Lit = step(A, Shop ? 0.75 : Floor > 0.86 ? 0.75 : Floor > 0.5 ? 0.38 : 0.2);
float3 Tone = B > 0.76 ? float3(0.55, 0.78, 1.0) : lerp(float3(1.0, 0.52, 0.2), float3(1.0, 0.76, 0.46), B);
// The room is a box: follow the view ray to the wall, floor or ceiling it meets.
float3 D = float3(-dot(V, T), -V.z, max(dot(V, N), 0.05));
D.xy += step(abs(D.xy), 1e-4) * 3e-4;      // before the far corner is chosen: a ray along an axis must not meet the wall behind it, exp(-At.z) would be endless light
float3 S = float3(D.x > 0 ? Cell.x : 0, D.y > 0 ? Cell.y : 0, 420 + 500 * C), At = float3(F * Cell, 0);
float3 K = (S - At) / D;
float Near = max(min(K.x, min(K.y, K.z)), 0);
At += D * Near;
float3 Wall = lerp(float3(0.52, 0.47, 0.40), float3(0.40, 0.44, 0.47), C);
float Lamp = 0;
if (Near >= K.z) Wall *= (0.55 + 0.45 * At.y / Cell.y) * (step(0.12, frac(At.x / Cell.x * 2 + B)) * 0.25 + 0.75) * (At.y < 110 + 90 * B && frac(At.x / 190 + A) < 0.62 ? 0.35 : 1);
else if (Near >= K.y) { Lamp = D.y > 0 ? step(abs(frac(At.x / 155) - 0.5), 0.36) * step(abs(frac(At.z / 240) - 0.5), 0.07) : 0; Wall *= D.y > 0 ? 0.8 : 0.35; }
else Wall *= 0.6;
float Power = Lit * lerp(0.05, 1, Night) * (0.45 + 0.55 * B) * (Shop ? 1.25 : 1) * Boost;
float Day = 0.055 * (1 - Night) * exp(-At.z / 260);
float3 Col = Wall * (Tone * Power * 0.55 + Day * float3(0.86, 0.95, 1.08)) + Lamp * Tone * Power * 1.6;
// Blinds, on some panes all the way down.
float Drop = C < 0.42 && !Shop ? step(1 - C * 2.2, F.y) : 0;
Col = lerp(Col, float3(0.46, 0.45, 0.42) * (0.8 + 0.2 * step(0.5, frac(P.z / 7))) * (Day * 1.6 + 0.05 * (1 - Night) + Tone * Power * 0.4), Drop);
// Lumen photographs every wall straight on for its bounce light: give it the room's average instead of one ray.
#if LUMEN_CARD_CAPTURE
Col = Wall * 0.7 * (Tone * Power * 0.55 + 0.055 * (1 - Night) * 0.45);
#endif
return Col * Pane * 0.82;
"""

if not eal.does_asset_exist(MPC):
    unreal.AssetToolsHelpers.get_asset_tools().create_asset("MPC_City", "/Game/City", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
mpc = unreal.load_asset(MPC)
if not mpc.get_editor_property("scalar_parameters"):
    night = unreal.CollectionScalarParameter()
    night.set_editor_property("parameter_name", "Night")
    night.set_editor_property("default_value", 0.0)
    mpc.set_editor_property("scalar_parameters", [night])
eal.save_loaded_asset(mpc)

master = unreal.load_asset(MASTER)
entry = lambda prop: (mel.get_material_property_input_node(master, prop), mel.get_material_property_input_node_output_name(master, prop))
described = lambda node: node.get_editor_property("desc") if node else ""


def node(kind, x, y, **props):
    n = mel.create_material_expression(master, getattr(unreal, "MaterialExpression" + kind), x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def custom(desc, code, x, y, links, more=()):
    """A custom node fed by links: name -> (node, output)."""
    n = node("Custom", x, y, desc=desc, output_type=OUT.CMOT_FLOAT3, code=code)
    names = []
    for name in links:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        names.append(i)
    n.set_editor_property("inputs", names)
    outs = []
    for name in more:
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", name)
        o.set_editor_property("output_type", OUT.CMOT_FLOAT1)
        outs.append(o)
    n.set_editor_property("additional_outputs", outs)
    bad = [name for name, (a, pin) in links.items() if not mel.connect_material_expressions(a, pin, n, name)]
    if bad:
        raise RuntimeError("could not wire %s of %s" % (bad, desc))
    return n


rooms, _ = entry(MP.MP_EMISSIVE_COLOR)
if rooms and described(rooms) != WINDOWS:
    raise RuntimeError("M_Main01 already has an emissive input that is not ours")
mirror, _ = entry(MP.MP_BASE_COLOR)
if described(mirror) == GLASS:          # a second run: only the code is new
    mirror.set_editor_property("code", MIRROR)
    rooms.set_editor_property("code", ROOMS)
else:
    (color, cpin), (rough, rpin), (metal, mpin) = entry(MP.MP_BASE_COLOR), entry(MP.MP_ROUGHNESS), entry(MP.MP_METALLIC)
    unreal.log("HeroVerse: facade master reads colour %s '%s', roughness %s '%s', metallic %s '%s'" % (color.get_name(), cpin, rough.get_name(), rpin, metal.get_name() if metal else None, mpin))
    if not metal:
        metal, mpin = node("Constant", -700, 1000, r=0.0), ""
    if rooms:
        mel.delete_material_expression(master, rooms)
    where, normal = node("WorldPosition", -900, 500), node("VertexNormalWS", -900, 600)
    dark = node("CollectionParameter", -900, 700, collection=mpc, parameter_name="Night")
    boost = node("ScalarParameter", -900, 800, parameter_name="WindowBoost", default_value=3.0)
    eye, size = node("CameraVectorWS", -900, 900), node("ObjectRadius", -900, 1000)
    base = {"BC": (color, cpin), "Rough": (rough, rpin), "WP": (where, ""), "N": (normal, ""), "Size": (size, "")}
    rooms = custom(WINDOWS, ROOMS, -300, 500, dict(base, V=(eye, ""), Night=(dark, ""), Boost=(boost, "")))
    mirror = custom(GLASS, MIRROR, -300, 100, dict(base, Metal=(metal, mpin)), ("OutRough", "OutMetal"))
    links = [mel.connect_material_property(rooms, "", MP.MP_EMISSIVE_COLOR), mel.connect_material_property(mirror, "return", MP.MP_BASE_COLOR),
             mel.connect_material_property(mirror, "OutRough", MP.MP_ROUGHNESS), mel.connect_material_property(mirror, "OutMetal", MP.MP_METALLIC)]
    if not all(links):
        raise RuntimeError("could not wire the facade master: %s" % links)
mel.recompile_material(master)
eal.save_loaded_asset(master)
unreal.log("HeroVerse: painted windows of %s are glass, %d nodes" % (MASTER, mel.get_num_material_expressions(master)))
