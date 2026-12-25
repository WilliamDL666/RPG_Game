"""Three materials of the player's own car (DriveCar.cpp). The first two multiply what lies under them, so they need no light of their own.

/Game/City/Cars/M_CarSkid, the rubber sliding tyres leave on the road (ASkidMarks). U runs across the strip, V along it in units of 60 cm,
vertex alpha is how much rubber there is.
/Game/City/Cars/M_CarShade, the dark under the car: in the shade of the towers there is no sun to draw it, and without it the car floats.
Custom primitive data 0 strength, 1 and 2 length and width of the car in cm; the plane is 60 cm larger all round.
/Game/City/Cars/M_CarBeam, its headlights on the road at night: a card of 60 x 20 m in front of the car that adds light in the colour of the
road, as M_CarGlow does for the traffic, but with the reach a driver sees over his own roof. Custom primitive data 0 strength.

  .\\Scripts\\test\\go.ps1 -Mats build_drive.py
"""
import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/City/Cars", unreal.MaterialProperty


def blank(name, blend=unreal.BlendMode.BLEND_MODULATE):
    path = FOLDER + "/" + name
    m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    for key, value in dict(blend_mode=blend, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True).items():
        m.set_editor_property(key, value)
    return m


def inputs(node, *names):
    pins = []
    for name in names:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)


mat = blank("M_CarSkid")
uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -900, 0)
tone = mel.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -900, 200)
look = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -500, 0)
look.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
look.set_editor_property("code", """struct FN {
  float h(float2 p) { p = frac(p * float2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return frac((p.x + p.y) * p.x); }
  float n(float2 x) { float2 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
    return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y); }
} N;
float u = UV.x, v = UV.y;
// Soft shoulders that press harder than the middle, the grooves of the tread, and rubber that comes off in streaks.
float edge = smoothstep(0.0, 0.16, u) * smoothstep(1.0, 0.84, u);
float press = 0.72 + 0.28 * smoothstep(0.25, 0.42, abs(u - 0.5));
float tread = 1 - 0.38 * smoothstep(0.30, 0.50, abs(frac(u * 4 + 0.5) - 0.5));
float streak = 0.62 + 0.38 * N.n(float2(u * 26, v * 1.4)) ;
float worn = smoothstep(0.10, 0.55, N.n(float2(u * 7, v * 5.0)) * 0.6 + N.n(float2(u * 31, v * 23.0)) * 0.4 + 0.12);
float a = Rubber * edge * press * tread * streak * worn;
return 1 - saturate(a * 0.86) * float3(0.94, 0.96, 1.0);""")
inputs(look, "UV", "Rubber")
assert mel.connect_material_expressions(uv, "", look, "UV")
assert mel.connect_material_expressions(tone, "A", look, "Rubber")
assert mel.connect_material_property(look, "", P.MP_EMISSIVE_COLOR)
mel.recompile_material(mat)
eal.save_loaded_asset(mat)
unreal.log("HeroVerse: built M_CarSkid")

mat = blank("M_CarShade")
look = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -500, 0)
look.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
look.set_editor_property("code", """float2 p = (UV - 0.5) * float2(Long + 120, Wide + 120), box = float2(Long, Wide) * 0.5 - 45;
float2 q = abs(p) - box;
float d = length(max(q, 0)) + min(max(q.x, q.y), 0) - 45;   // cm outside the outline of the body, corners rounded
float a = smoothstep(46, -44, d);
a = a * a * (3 - 2 * a) * 0.74;
return 1 - a * Strong * float3(1.0, 0.985, 0.96);""")
inputs(look, "UV", "Strong", "Long", "Wide")
assert mel.connect_material_expressions(mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -900, 0), "", look, "UV")
for i, (name, usual) in enumerate((("Strong", 1.0), ("Long", 480.0), ("Wide", 185.0))):
    data = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, 150 + 150 * i)
    data.set_editor_property("parameter_name", name)
    data.set_editor_property("default_value", usual)
    data.set_editor_property("use_custom_primitive_data", True)
    data.set_editor_property("primitive_data_index", i)
    assert mel.connect_material_expressions(data, "", look, name)
assert mel.connect_material_property(look, "", P.MP_EMISSIVE_COLOR)
mel.recompile_material(mat)
eal.save_loaded_asset(mat)
unreal.log("HeroVerse: built M_CarShade")

mat = blank("M_CarBeam", unreal.BlendMode.BLEND_ADDITIVE)
look = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -500, 0)
look.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
look.set_editor_property("code", """float d = UV.x * 6000, s = (UV.y - 0.5) * 2000;           // cm along the road and across it
float w = 62 + d * 0.21;                                   // two lamps that open into one light
float a = exp(-pow((s - 62) / w, 2)) + exp(-pow((s + 62) / w, 2));
float reach = 2100 + 700 * smoothstep(-150, 350, s);       // dipped beams look further along the kerb than at the oncoming lane
a *= smoothstep(20, 560, d) / (1 + pow(d / reach, 3)) * smoothstep(6000, 4200, d) * smoothstep(1000, 640, abs(s));
return float3(0.90, 0.95, 1.0) * a * Head * Strong * Night * (Ground.rgb + 0.012);""")
inputs(look, "UV", "Ground", "Strong", "Night", "Head")
assert mel.connect_material_expressions(mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -900, 0), "", look, "UV")
ground = mel.create_material_expression(mat, unreal.MaterialExpressionSceneTexture, -900, 150)
ground.set_editor_property("scene_texture_id", unreal.SceneTextureId.PPI_BASE_COLOR)
assert mel.connect_material_expressions(ground, "", look, "Ground")
night = mel.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, -900, 300)
night.set_editor_property("collection", unreal.load_asset("/Game/City/MPC_City"))
night.set_editor_property("parameter_name", "Night")
assert mel.connect_material_expressions(night, "", look, "Night")
for i, (name, usual) in enumerate((("Strong", 1.0), ("Head", 0.5))):
    data = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, 450 + 150 * i)
    data.set_editor_property("parameter_name", name)
    data.set_editor_property("default_value", usual)
    if name == "Strong":
        data.set_editor_property("use_custom_primitive_data", True)
        data.set_editor_property("primitive_data_index", 0)
    assert mel.connect_material_expressions(data, "", look, name)
assert mel.connect_material_property(look, "", P.MP_EMISSIVE_COLOR)
mel.recompile_material(mat)
eal.save_loaded_asset(mat)
unreal.log("HeroVerse: built M_CarBeam")
