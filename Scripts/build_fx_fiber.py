"""Builds the nanofibre materials in /Game/HeroVerse/Cinema, for the lines AFiberLoom draws (Source/HeroVerse/Private/FiberLine.cpp).

M_Fiber      the braid itself: fine filaments, silver, clear and graphite strands, light running through them under load
M_FiberGlow  the light that spills off a loaded line, and the spark where one fires or bites

What the vertices carry:  UV0 = metres along the strand, 0..1 round it   UV1 = seed (+2 for a loose hair), shade between the strands
                          colour = load / 1.5, dissolve, tone (0 silver, 0.5 clear, 1 graphite), opacity

Run in the editor's python commandlet:  HV_BATCH=build_fx_fiber.py  (see import_batch.py)"""
import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/HeroVerse/Cinema", unreal.MaterialProperty


class Mat:
    def __init__(self, name, blend, shading, two_sided):
        path = FOLDER + "/" + name
        self.name = name
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        self.m.set_editor_property("blend_mode", blend)
        self.m.set_editor_property("shading_model", shading)
        self.m.set_editor_property("two_sided", two_sided)
        self.y = 0

    def node(self, kind, **props):
        self.y += 90
        n = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def custom(self, size, code, **inputs):
        c = self.node("Custom", code=code, output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size))
        pins = []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        c.set_editor_property("inputs", pins)
        for name, src in inputs.items():
            src, out = src if isinstance(src, tuple) else (src, "")
            assert mel.connect_material_expressions(src, out, c, name), (self.name, name)
        return c

    def out(self, src, key):
        assert mel.connect_material_property(src, "", getattr(P, "MP_" + key)), (self.name, key)

    def exposed(self, src, amount):
        """Holds the brightness against the camera's exposure, so it reads the same at noon and at night."""
        n, a = self.node("EyeAdaptationInverse"), self.node("Constant", r=amount)
        pins = mel.get_material_expression_input_names(n)
        assert mel.connect_material_expressions(src, "", n, pins[0]) and mel.connect_material_expressions(a, "", n, pins[1])
        return n

    def vertex(self):
        v = self.node("VertexColor")
        return self.custom(4, "return float4(C, A);", C=(v, ""), A=(v, "A"))

    def done(self):
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        unreal.log("HeroVerse: built " + self.name)


# The filaments a strand is made of: ten round it, laid at a slant. They fade before they are too fine to draw.
LAY = """struct FL {
  float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
  float n(float2 x) { float2 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
    return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y); }
  float beat(float s, float t, float sharp) { return pow(0.5 + 0.5 * cos(6.2831853 * (s / 2.3 - t * 7.0)), sharp); }
} F;
float hair = step(1.5, K.x), seed = frac(K.x);
float f = UV.y * 10 + UV.x * 15 + seed * 7, near = saturate(1.25 - 1.6 * fwidth(f)) * (1 - hair);
float g = frac(f) * 2 - 1, groove = pow(abs(g), 3) * near;
"""
TONE = """float3 silver = float3(0.66, 0.70, 0.74), ice = float3(0.36, 0.55, 0.66), coal = float3(0.030, 0.038, 0.050);
float3 body = V.b < 0.5 ? lerp(silver, ice, V.b * 2) : lerp(ice, coal, V.b * 2 - 1);
float vary = 0.82 + 0.36 * F.n(float2(floor(f) * 3.7, UV.x * 9 + seed * 31));
"""

m = Mat("M_Fiber", unreal.BlendMode.BLEND_MASKED, unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, False)
m.m.set_editor_property("tangent_space_normal", False)
for flag in ("has_pixel_animation", "b_has_pixel_animation"):
    try:
        m.m.set_editor_property(flag, True)
        break
    except Exception:
        pass
pins = dict(UV=m.node("TextureCoordinate"), K=m.node("TextureCoordinate", coordinate_index=1), V=m.vertex())
nrm, tan, cam, t = m.node("VertexNormalWS"), m.node("VertexTangentWS"), m.node("CameraVectorWS"), m.node("Time")
bump = "float3 n = normalize(N + cross(normalize(T3), normalize(N)) * (g * 0.75 * near)); if (dot(n, Cam) < 0) n = normalize(n - 1.02 * dot(n, Cam) * Cam);"
lay = dict(N=nrm, T3=tan, Cam=cam)
m.out(m.custom(3, LAY + TONE + "return body * vary * lerp(1, 0.4, groove) * lerp(0.22, 1, K.y);", **pins), "BASE_COLOR")
m.out(m.custom(3, LAY + bump + "return n + 0 * V.rgb;", **pins, **lay), "NORMAL")
m.out(m.custom(1, LAY + "return lerp(0.30, 0.52, V.b) + 0.16 * groove + 0.1 * F.n(float2(UV.x * 40, floor(f)));", **pins), "ROUGHNESS")
m.out(m.node("Constant", r=0.75), "SPECULAR")
m.out(m.custom(1, "return lerp(0.25, 1, K.y);", K=pins["K"]), "AMBIENT_OCCLUSION")
# Sun behind the line shines through it, most through the clear strand.
m.out(m.custom(3, LAY + TONE + "return lerp(float3(0.34, 0.40, 0.44), float3(0.30, 0.62, 0.74), saturate(1 - abs(V.b - 0.5) * 2)) * saturate(1.6 - 1.6 * V.b) * K.y * vary;", **pins), "SUBSURFACE_COLOR")
glow = m.custom(3, LAY + bump + """float load = V.r * 1.5, facing = saturate(dot(n, Cam)), rim = pow(1 - facing, 3);
float clear = saturate(1 - abs(V.b - 0.5) * 2), beat = F.beat(UV.x, T, 12);
float inside = lerp(0.20, 1.0, clear) * saturate(1.7 - 1.7 * V.b + clear) * (0.45 + 0.55 * facing) + groove * 0.35 * (1 - V.b);
float3 cool = float3(0.24, 0.66, 1.0), hot = float3(0.72, 0.93, 1.0);
return (lerp(cool, hot, beat * 0.7) * load * inside * (0.07 + 0.95 * beat) + cool * 0.022 * (1 - V.b) + float3(0.45, 0.72, 0.95) * rim * 0.045) * lerp(0.4, 1, K.y) * (1 - V.g);""", T=t, **pins, **lay)
m.out(m.exposed(glow, 0.9), "EMISSIVE_COLOR")
m.out(m.custom(1, LAY + """float grain = F.n(float2(UV.x * lerp(3.2, 2.5, hair) + seed * 50, seed * 9)) * 0.85 + F.n(float2(UV.x * lerp(12, 7, hair), floor(UV.y * 3) + seed * 5)) * 0.15;
float whole = step(V.g * 1.08, grain + 0.04);
float2 px = Parameters.SvPosition.xy + 5.588238 * View.StateFrameIndexMod8;
float dots = frac(52.9829189 * frac(dot(px, float2(0.06711056, 0.00583715))));
return whole * (V.a > 0.96 ? 1 : step(dots + 0.02, V.a));""", **pins), "OPACITY_MASK")
m.done()

m = Mat("M_FiberGlow", unreal.BlendMode.BLEND_ADDITIVE, unreal.MaterialShadingModel.MSM_UNLIT, True)
glow = m.custom(3, """float3 cool = float3(0.16, 0.56, 1.0), hot = float3(0.70, 0.92, 1.0);
float soft = saturate((Far - Near) / 30);
if (K.x > 0.5) {
  float2 p = UV * 2 - 1; float r = dot(p, p), edge = 1 - smoothstep(0.5, 1, r);
  return (cool * (exp2(-8 * r) * 0.22 + exp2(-40 * r) * 0.8) + hot * exp2(-240 * r) * 3.5) * V.a * edge * lerp(0.4, 1, soft); }
float d = abs(UV.y * 2 - 1), beat = pow(0.5 + 0.5 * cos(6.2831853 * (UV.x / 2.3 - T * 7.0)), 7);
float halo = exp2(-7 * d * d) * (1 - smoothstep(0.7, 1, d)), core = exp2(-55 * d * d);
return (cool * halo * (0.02 + 0.30 * beat) + hot * core * 0.30 * beat) * V.r * 1.5 * V.a * (1 - V.g) * soft;""",
    UV=m.node("TextureCoordinate"), K=m.node("TextureCoordinate", coordinate_index=1), V=m.vertex(), T=m.node("Time"), Near=m.node("PixelDepth"), Far=m.node("SceneDepth"))
m.out(m.exposed(glow, 0.9), "EMISSIVE_COLOR")
m.done()
