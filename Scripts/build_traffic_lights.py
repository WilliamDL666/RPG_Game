"""Two materials of the traffic: /Game/City/Cars/M_CarGlow, the light of the moving cars on the road at night, and M_CarBurnt, a burnt-out shell.

An additive card lies on the asphalt in front of and behind every car (AStreetTraffic::Shine); it multiplies the light with the colour of
what lies under it, so road markings and wet patches show up as they would under a real lamp. The few cars closest to the camera get real
spot lights on top. PerInstanceCustomData 0 = 0 headlights, 1 tail lights; 1 = strength.

  .\\Scripts\\test\\go.ps1 -Mats build_traffic_lights.py
"""
import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, NAME, P = "/Game/City/Cars", "M_CarGlow", unreal.MaterialProperty


def blank(name, **props):
    path = FOLDER + "/" + name
    m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    for key, value in props.items():
        m.set_editor_property(key, value)
    return m


mat = blank(NAME, blend_mode=unreal.BlendMode.BLEND_ADDITIVE, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True,
            used_with_instanced_static_meshes=True, disable_depth_test=False)


def node(kind, y, **props):
    n = mel.create_material_expression(mat, getattr(unreal, "MaterialExpression" + kind), -700, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def custom(size, code, **inputs):
    c = node("Custom", 0, code=code, output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size))
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    c.set_editor_property("inputs", pins)
    for name, src in inputs.items():
        assert mel.connect_material_expressions(src, "", c, name), name
    return c


ground = node("SceneTexture", 100, scene_texture_id=unreal.SceneTextureId.PPI_BASE_COLOR)
light = custom(3, """// L: the engine's 1 m plane, x away from the car. Distances in centimetres.
float x = L.x / 100 + 0.5, y = L.y / 50, a; float3 tone;
if (Kind < 0.5) {
  float d = x * 1500, s = y * 420, w = 50 + d * 0.20;
  a = exp(-pow((s - 60) / w, 2)) + exp(-pow((s + 60) / w, 2));
  a *= smoothstep(20, 300, d) * exp(-max(d - 300, 0) / 380) * smoothstep(1500, 900, d) * smoothstep(1, 0.72, abs(y));
  tone = float3(0.90, 0.95, 1.0) * Head;
} else {
  float d = x * 420, s = y * 210, w = 74 + d * 0.32;
  a = exp(-pow(s / w, 2)) * smoothstep(-10, 45, d) * exp(-d / 105) * smoothstep(420, 230, d) * smoothstep(1, 0.7, abs(y));
  tone = float3(1.0, 0.016, 0.010) * Tail;
}
return tone * a * Power * Night * (Ground.rgb + 0.012);""",
               L=node("LocalPosition", 200), Ground=ground, Kind=node("PerInstanceCustomData", 300, data_index=0, const_default_value=0.0),
               Power=node("PerInstanceCustomData", 400, data_index=1, const_default_value=0.0),
               Night=node("CollectionParameter", 500, collection=unreal.load_asset("/Game/City/MPC_City"), parameter_name="Night"),
               Head=node("ScalarParameter", 600, parameter_name="Head", default_value=0.3), Tail=node("ScalarParameter", 700, parameter_name="Tail", default_value=0.5))
assert mel.connect_material_property(light, "", P.MP_EMISSIVE_COLOR)
mel.recompile_material(mat)
eal.save_loaded_asset(mat)
unreal.log("HeroVerse: built " + NAME)

# Soot, bare steel already rusting where the fire was hottest, pale ash on whatever faces up.
mat = blank("M_CarBurnt", blend_mode=unreal.BlendMode.BLEND_OPAQUE, shading_model=unreal.MaterialShadingModel.MSM_DEFAULT_LIT, two_sided=False,
            used_with_instanced_static_meshes=True, used_with_nanite=True)
look = custom(4, """struct FN {
  float h(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float n(float3 x) { float3 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
    return lerp(lerp(lerp(h(i), h(i + float3(1,0,0)), f.x), lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), f.x), f.y),
                lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), f.x), lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), f.x), f.y), f.z); }
  float fbm(float3 x) { return n(x) * 0.52 + n(x * 2.1 + 3.7) * 0.28 + n(x * 4.3 + 9.1) * 0.20; }
} N;
float big = N.fbm(L * 0.022 + 5), mid = N.fbm(L * 0.075), fine = N.fbm(L * float3(0.5, 0.5, 0.22));
float rust = smoothstep(0.50, 0.68, big * 0.65 + mid * 0.35 + 0.06 * fine), ash = saturate(Nrm.z * 1.3 - 0.25) * smoothstep(0.45, 0.75, mid * 0.6 + fine * 0.4);
float3 c = lerp(0.005, 0.014, fine);
c = lerp(c, lerp(float3(0.052, 0.020, 0.009), float3(0.110, 0.044, 0.018), fine), rust * 0.8);
c = lerp(c, 0.075, ash * 0.45);
return float4(c, 1 - max(rust, ash));""", L=node("LocalPosition", 1000), Nrm=node("VertexNormalWS", 1100))
for mask, key in (("rgb", P.MP_BASE_COLOR), ("a", P.MP_METALLIC)):
    part = node("ComponentMask", 1200, r="r" in mask, g="g" in mask, b="b" in mask, a="a" in mask)
    assert mel.connect_material_expressions(look, "", part, "") and mel.connect_material_property(part, "", key)
assert mel.connect_material_property(node("Constant", 1300, r=0.93), "", P.MP_ROUGHNESS)
mel.recompile_material(mat)
eal.save_loaded_asset(mat)
unreal.log("HeroVerse: built M_CarBurnt")
