"""Builds the weather materials: M_Rain (falling streaks that wrap round the camera) and M_Wet (a decal that wets everything
facing up around the player: darker, glossy, with puddles).   Run in the editor's python commandlet."""
import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/HeroVerse/Materials", unreal.MaterialProperty


def fresh(name):
    path = FOLDER + "/" + name
    m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)

    def node(kind, y, **props):
        n = mel.create_material_expression(m, getattr(unreal, "MaterialExpression" + kind), -800, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n
    return m, node


def custom(m, node, y, code, out, **inputs):
    c = node("Custom", y, code=code, output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % out))
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    c.set_editor_property("inputs", pins)
    for name, (src, pin) in inputs.items():
        assert mel.connect_material_expressions(src, pin, c, name), name
    return c


def done(m, name):
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    unreal.log("HeroVerse: built " + name)


# ---- rain. Each streak carries its place in a unit box in UV1 and UV2; the shader wraps the box round the camera.
m, node = fresh("M_Rain")
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property("two_sided", True)
uv0, uv1, uv2 = (node("TextureCoordinate", 100 * i, coordinate_index=i) for i in range(3))
time = node("Time", 320)
cam = node("CameraPositionWS", 400)
amount = node("ScalarParameter", 480, parameter_name="Amount", default_value=0.0)
tint = node("VectorParameter", 560, parameter_name="Tint", default_value=unreal.LinearColor(0.6, 0.7, 0.8, 1))
wpo = custom(m, node, 0, """float3 L = float3(1800, 1800, 1100);
float3 h = float3(A.x, A.y, B.x);
float3 moving = h - Cam / L;
moving.z -= T * (1.15 + 0.35 * h.x);
moving.x += T * 0.10;
return (frac(moving) - 0.5) * L - (h - 0.5) * L;""", 3, A=(uv1, ""), B=(uv2, ""), T=(time, ""), Cam=(cam, ""))
mel.connect_material_property(wpo, "", P.MP_WORLD_POSITION_OFFSET)
mel.connect_material_property(tint, "", P.MP_EMISSIVE_COLOR)
fade = custom(m, node, 700, "return (1 - abs(U.x * 2 - 1)) * sin(U.y * 3.14159) * step(H.y, Amount) * 0.28 * smoothstep(90, 420, D);", 1, U=(uv0, ""), H=(uv2, ""), Amount=(amount, ""), D=(node("PixelDepth", 780), ""))
mel.connect_material_property(fade, "", P.MP_OPACITY)
done(m, "M_Rain")

# ---- wet ground
m, node = fresh("M_Wet")
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
pos = node("WorldPosition", 0)
time = node("Time", 80)
amount = node("ScalarParameter", 160, parameter_name="Amount", default_value=0.0)
SHARED = """float3 n = normalize(cross(ddx(W), ddy(W)));
float up = saturate((abs(n.z) - 0.75) * 6);
float2 q = W.xy / 420;
float a = 0, s = 0.5;
for (int i = 0; i < 4; i++) {
  float2 c = floor(q), f = frac(q); f = f * f * (3 - 2 * f);
  float4 k = frac(sin(float4(dot(c, float2(12.99, 78.23)), dot(c + float2(1, 0), float2(12.99, 78.23)), dot(c + float2(0, 1), float2(12.99, 78.23)), dot(c + 1, float2(12.99, 78.23)))) * 43758.5);
  a += s * lerp(lerp(k.x, k.y, f.x), lerp(k.z, k.w, f.x), f.y); s *= 0.5; q = q * 2.03 + 7.1;
}
float puddle = smoothstep(0.62 - 0.20 * Amount, 0.70 - 0.16 * Amount, a);
"""
rough = custom(m, node, 0, SHARED + "return lerp(0.30, 0.04, puddle);", 1, W=(pos, ""), Amount=(amount, ""))
alpha = custom(m, node, 300, SHARED + "return up * Amount * lerp(0.45, 0.88, puddle);", 1, W=(pos, ""), Amount=(amount, ""))
mel.connect_material_property(node("Constant3Vector", 500, constant=unreal.LinearColor(0.012, 0.014, 0.017, 1)), "", P.MP_BASE_COLOR)
mel.connect_material_property(rough, "", P.MP_ROUGHNESS)
mel.connect_material_property(alpha, "", P.MP_OPACITY)
done(m, "M_Wet")
