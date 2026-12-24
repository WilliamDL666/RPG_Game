"""Builds the film-look effect materials in /Game/HeroVerse/Cinema (import SourceArt/FX/T_Blast.png first; this does it).

M_Blaze    simulated fire and smoke sprites, any hue      M_Strand / M_Current  energy lines and streams with a white-hot core
M_Shard    solid rock and ice                             M_Lava                the burning rock of a meteor
M_Shield   the hexagonal energy dome                      M_Scorch              glowing cracks, soot or frost on the ground
M_Lens     screen: shock waves bend the picture, blur and colour fringes on impact

Run in the editor's python commandlet:  HV_BATCH=build_cinema.py  (see import_batch.py)"""
import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/HeroVerse/Cinema", unreal.MaterialProperty
NIGHT = unreal.load_asset("/Game/City/MPC_City")

task = unreal.AssetImportTask()
for k, v in dict(filename="E:/RPG/SourceArt/FX/T_Blast.png", destination_path=FOLDER, destination_name="T_Blast", automated=True, replace_existing=True, save=False).items():
    task.set_editor_property(k, v)
tools.import_asset_tasks([task])
blast = unreal.load_asset(FOLDER + "/T_Blast")
blast.set_editor_property("srgb", False)
blast.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
blast.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
blast.set_editor_property("never_stream", True)
eal.save_loaded_asset(blast)


class Mat:
    def __init__(self, name, blend=None, shading=None, two_sided=True, domain=None):
        path = FOLDER + "/" + name
        self.name = name
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        if domain: self.m.set_editor_property("material_domain", domain)
        if blend: self.m.set_editor_property("blend_mode", blend)
        if shading: self.m.set_editor_property("shading_model", shading)
        self.m.set_editor_property("two_sided", two_sided)
        self.y = 0

    def node(self, kind, **props):
        self.y += 90
        n = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, name, value): return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def vector(self, name, *value): return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value))

    def vector4(self, name, *value):
        v = self.vector(name, *value)
        return self.custom(4, "return float4(C, A);", C=(v, ""), A=(v, "A"))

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

    def out(self, src, key, pin=""):
        assert mel.connect_material_property(src, pin, getattr(P, "MP_" + key)), (self.name, key)

    def exposed(self, src, amount):
        """Holds the brightness against the camera's exposure, so an effect reads the same at noon and at night."""
        n, a = self.node("EyeAdaptationInverse"), self.node("Constant", r=amount)
        pins = mel.get_material_expression_input_names(n)
        assert mel.connect_material_expressions(src, "", n, pins[0]) and mel.connect_material_expressions(a, "", n, pins[1])
        return n

    def vertex(self):
        """Vertex colour as one float4."""
        v = self.node("VertexColor")
        return self.custom(4, "return float4(C, A);", C=(v, ""), A=(v, "A"))

    def night(self):
        return self.node("CollectionParameter", collection=NIGHT, parameter_name="Night")

    def done(self):
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        unreal.log("HeroVerse: built " + self.name)


B, SM = unreal.BlendMode, unreal.MaterialShadingModel
NOISE = """struct FN {
  float h(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float n(float3 x) { float3 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
    return lerp(lerp(lerp(h(i), h(i + float3(1,0,0)), f.x), lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), f.x), f.y),
                lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), f.x), lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), f.x), f.y), f.z); }
  float fbm(float3 x) { return n(x) * 0.55 + n(x * 2.1 + 3.7) * 0.29 + n(x * 4.3 + 9.1) * 0.16; }
} N;
"""

# ---- fire and smoke. UV.x = hue number + 0..1 across the sprite; colour = heat, density, soot..dust, frame
m = Mat("M_Blaze", B.BLEND_ALPHA_COMPOSITE, SM.MSM_UNLIT)
tex = m.node("TextureObject", texture=blast, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
uv, v = m.node("TextureCoordinate"), m.vertex()
near, far, night = m.node("PixelDepth"), m.node("SceneDepth"), m.night()
both = m.custom(4, """float hue = floor(UV.x);
float2 q = float2(frac(UV.x), 1 - UV.y);
float f = V.a * 63, f0 = floor(f), f1 = min(f0 + 1, 63);
float2 dx = ddx(UV) / 8, dy = ddy(UV) / 8;
float4 a = Tex.SampleGrad(TexSampler, (q + float2(fmod(f0, 8), floor(f0 / 8))) / 8, dx, dy);
float4 b = Tex.SampleGrad(TexSampler, (q + float2(fmod(f1, 8), floor(f1 / 8))) / 8, dx, dy);
float4 t = lerp(a, b, f - f0);
float soft = saturate((Far - Near) / 70) * saturate((Near - 50) / 170);
float h = t.r * t.r * V.r * (hue > 0.5 ? 1.05 : 1.3);
float3 c = pow(h, float3(1.0, 1.75, 2.9)) * float3(7.5, 4.0, 1.9);
if (hue > 3.5) c = float3(c.b, c.r * 0.72 + c.g * 0.3, c.r * 1.1);
else if (hue > 2.5) c = float3(c.b, c.r, c.g * 0.8 + c.r * 0.25);
else if (hue > 1.5) c = float3(c.r * 0.62 + c.g * 0.3, c.g * 0.35 + c.b * 0.5, c.r * 1.35);
else if (hue > 0.5) c = float3(c.b + c.r * 0.04, c.g * 0.85 + c.r * 0.22, c.r * 1.4);
float alpha = saturate(t.a * 1.15) * V.g;
float3 body = lerp(float3(0.055, 0.05, 0.05), float3(0.60, 0.52, 0.43), V.b);
float3 light = t.g * float3(1.5, 1.38, 1.2) + t.b * float3(0.34, 0.42, 0.55);
float3 smoke = body * light * lerp(1.0, 0.16, Night);
return float4((c + smoke * alpha) * soft, alpha * soft);""", Tex=tex, UV=uv, V=v, Near=near, Far=far, Night=night)
rgb, a = m.node("ComponentMask", r=True, g=True, b=True, a=False), m.node("ComponentMask", r=False, g=False, b=False, a=True)
mel.connect_material_expressions(both, "", rgb, "")
mel.connect_material_expressions(both, "", a, "")
m.out(m.exposed(rgb, 0.88), "EMISSIVE_COLOR")
m.out(a, "OPACITY")
m.done()

# ---- energy lines: soft coloured halo, coloured shoulder, white-hot thread
m = Mat("M_Strand", B.BLEND_ADDITIVE, SM.MSM_UNLIT)
uv, v, t = m.node("TextureCoordinate"), m.vertex(), m.node("Time")
glow = m.custom(3, """float x = abs(UV.y * 2 - 1);
float halo = exp2(-6 * x * x), shoulder = exp2(-30 * x * x), core = exp2(-150 * x * x);
float run = 0.82 + 0.3 * sin(UV.x * 31 - T * 23) * sin(UV.x * 13 + T * 9);
float3 hot = lerp(V.rgb, 1, 0.62);
float3 c = V.rgb * (halo * 0.75 + shoulder * 2.4) + hot * core * 8 * V.a * run;
return c * V.a * (1 - smoothstep(0.72, 1, x));""", UV=uv, V=v, T=t)
m.out(m.exposed(glow, 0.9), "EMISSIVE_COLOR")
m.done()

# ---- streams and flares (UV.x between 2 and 3 is a flare)
m = Mat("M_Current", B.BLEND_ADDITIVE, SM.MSM_UNLIT)
uv, v, t = m.node("TextureCoordinate"), m.vertex(), m.node("Time")
near, far = m.node("PixelDepth"), m.node("SceneDepth")
glow = m.custom(3, NOISE + """float soft = saturate((Far - Near) / 45);
float3 hot = lerp(V.rgb, 1, 0.45);
if (UV.x > 1.5) {
  float2 p = (UV - float2(2.5, 0.5)) * 2;
  float r = dot(p, p), edge = 1 - smoothstep(0.5, 1, r);
  return (V.rgb * (exp2(-9 * r) * 0.22 + exp2(-46 * r) * 1.0) + hot * exp2(-320 * r) * 6 * V.a) * V.a * edge * lerp(0.35, 1, soft);
}
float d = 2 * UV.y - 1;
float3 q = float3(UV.x * 5.5 - T * 5.2, d * 1.9, T * 1.4);
float warp = N.fbm(q) - 0.5;
float f = N.fbm(q * float3(1.4, 1.7, 1) + warp * 2.6);
float w = d + warp * 0.75;
float veil = exp2(-5 * w * w) * smoothstep(0.30, 0.80, f);
float vein = pow(saturate(1 - abs(f - 0.5) * 7), 3) * exp2(-4 * d * d);
float ridge = exp2(-60 * w * w) * smoothstep(0.25, 0.6, f);
float ends = smoothstep(0, 0.05, UV.x) * (1 - smoothstep(0.55, 1, UV.x)) * (1 - smoothstep(0.6, 1, abs(d)));
return (V.rgb * (veil * 2.3 + vein * 1.9) + hot * ridge * 2.4 * V.a) * V.a * ends * soft;""", UV=uv, V=v, T=t, Near=near, Far=far)
m.out(m.exposed(glow, 0.9), "EMISSIVE_COLOR")
m.done()

# ---- solid pieces. Vertex alpha: under a half is rock (0 cold, 0.5 molten), above is ice. UV.y runs up a crystal.
m = Mat("M_Shard", B.BLEND_OPAQUE, SM.MSM_DEFAULT_LIT)
uv, v, pos = m.node("TextureCoordinate"), m.vertex(), m.node("WorldPosition")
fres = m.node("Fresnel", exponent=2.6, base_reflect_fraction=0.03)
m.out(m.custom(3, NOISE + "float ice = step(0.55, V.a); float g = N.fbm(P / 9); return lerp(V.rgb * (1.1 + 2.6 * g), V.rgb * lerp(0.35, 1.0, UV.y) * (0.8 + 0.4 * g), ice);", V=v, UV=uv, P=pos), "BASE_COLOR")
m.out(m.custom(1, NOISE + "return lerp(0.88, 0.05 + 0.22 * smoothstep(0.45, 0.75, N.fbm(P / 6)), step(0.55, V.a));", V=v, P=pos), "ROUGHNESS")
m.out(m.custom(1, "return lerp(0.4, 1, step(0.55, V.a));", V=v), "SPECULAR")
shine = m.custom(3, NOISE + """float ice = step(0.55, V.a);
float heat = saturate(V.a * 2) * (1 - ice), g = N.fbm(P / 7);
float molten = heat * smoothstep(0.62 - heat * 0.4, 0.8, g + heat * 0.25);
float3 lava = pow(molten, float3(1, 2.2, 4)) * float3(9, 3.2, 0.9);
float3 cold = float3(0.05, 0.42, 0.85) * (F * 1.7 + pow(UV.y, 3) * 0.5 + 0.05 + 0.35 * pow(saturate(1 - abs(g - 0.5) * 9), 2));
return lava + cold * ice;""", V=v, UV=uv, P=pos, F=fres)
m.out(m.exposed(shine, 0.8), "EMISSIVE_COLOR")
m.done()

# ---- meteor: the engine sphere pushed into a boulder, burning in its cracks
m = Mat("M_Lava", B.BLEND_OPAQUE, SM.MSM_DEFAULT_LIT, two_sided=False)
local = m.node("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
               transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
mel.connect_material_expressions(m.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS), "", local, "")
normal, heat = m.node("VertexNormalWS"), m.scalar("Heat", 1.0)
m.out(m.custom(3, NOISE + "return Nrm * (N.fbm(L / 26) - 0.5) * 46;", L=local, Nrm=normal), "WORLD_POSITION_OFFSET")
m.out(m.custom(3, NOISE + "return lerp(0.012, 0.09, N.fbm(L / 7)).xxx * float3(1, 0.86, 0.8);", L=local), "BASE_COLOR")
m.out(m.node("Constant", r=0.92), "ROUGHNESS")
lava = m.custom(3, NOISE + """float a = N.fbm(L / 17), b = N.fbm(L / 8 + 5);
float vein = pow(saturate(1 - abs(a - 0.5) * 7.5), 2) + 0.6 * pow(saturate(1 - abs(b - 0.5) * 8), 3);
return pow(saturate(vein) * H, float3(1, 1.9, 3.4)) * float3(15, 6, 2.2);""", L=local, H=heat)
m.out(m.exposed(lava, 0.82), "EMISSIVE_COLOR")
m.done()

# ---- energy dome
m = Mat("M_Shield", B.BLEND_ADDITIVE, SM.MSM_UNLIT)
local = m.node("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
               transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
mel.connect_material_expressions(m.node("WorldPosition"), "", local, "")
hue, hit = m.vector4("Hue", 0.25, 0.85, 1, 1), m.vector4("Hit", 0, 0, 1, 9)
dome = m.custom(3, NOISE + """float3 n = normalize(L);
float rim = pow(1 - abs(dot(normalize(Nrm), normalize(Cam))), 2.6);
float3 w = pow(abs(n), 9); w /= w.x + w.y + w.z;
float cell = 0, id = 0;
float2 planes[3] = { n.yz, n.xz, n.xy };
for (int i = 0; i < 3; i++) {
  float2 p = planes[i] * 6.2, s = float2(1, 1.7320508);
  float2 a = fmod(p + 60 * s, s) - s * 0.5, b = fmod(p + 60 * s + s * 0.5, s) - s * 0.5;
  float2 g = dot(a, a) < dot(b, b) ? a : b;
  float2 k = abs(g);
  float e = max(dot(k, s * 0.5), k.x);
  cell += w[i] * smoothstep(0.40, 0.495, e);
  float2 c = p - g;
  id += w[i] * frac(sin(dot(c, float2(12.98, 78.23))) * 4375.5);
}
float ang = acos(clamp(dot(n, normalize(Hit.xyz)), -1, 1));
float ring = exp(-pow((ang - Hit.w * 3.2) * 6, 2)) * saturate(1 - Hit.w * 1.4);
float band = exp(-pow((n.z - (frac(T * 0.42) * 3 - 1.5)) * 6, 2));
float flick = pow(0.5 + 0.5 * sin(T * 2.6 + id * 40), 6);
float touch = pow(saturate(1 - (Far - Near) / 38), 3);
float glow = rim * 1.5 + cell * (0.16 + rim * 1.7 + band * 0.9 + ring * 5) + flick * 0.14 + ring * 1.1 + touch * 2.6;
float3 hot = lerp(Hue.rgb, 1, saturate(rim * 0.45 + ring + touch * 0.5));
return hot * glow * Hue.a;""", L=local, Nrm=m.node("VertexNormalWS"), Cam=m.node("CameraVectorWS"), T=m.node("Time"), Hue=hue, Hit=hit, Near=m.node("PixelDepth"), Far=m.node("SceneDepth"))
m.out(m.exposed(dome, 0.8), "EMISSIVE_COLOR")
m.done()

# ---- what a blow leaves on the ground
m = Mat("M_Scorch", B.BLEND_TRANSLUCENT, SM.MSM_DEFAULT_LIT, two_sided=False, domain=unreal.MaterialDomain.MD_DEFERRED_DECAL)
uv, heat, fade, glow, frost, seed = m.node("TextureCoordinate"), m.scalar("Heat", 0.0), m.scalar("Fade", 1.0), m.vector4("Glow", 1, 0.25, 0.04, 1), m.scalar("Frost", 0.0), m.scalar("Seed", 0.0)
CRACK = NOISE + """float2 p = UV * 2 - 1; float r = length(p);
float2 q = p * (6.5 - 2.2 * r) + Seed; q += (float2(N.fbm(float3(p * 5, Seed)), N.fbm(float3(p * 5 + 9, Seed))) - 0.5) * 0.9;
float2 c = floor(q); float d1 = 9, d2 = 9;
for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
  float2 k = c + float2(x, y); float2 o = frac(sin(float2(dot(k, float2(127.1, 311.7)), dot(k, float2(269.5, 183.3)))) * 43758.5);
  float d = length(k + o - q); if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) d2 = d; }
float g = N.fbm(float3(p * 7, Seed + 3));
float reach = 1 - smoothstep(0.35, 0.95, r + (g - 0.5) * 0.7);
float crack = (1 - smoothstep(0.015, 0.10 * (1.25 - r), d2 - d1)) * reach;
"""
pins = dict(UV=uv, Seed=seed, Frost=frost, Heat=heat, Fade=fade)
m.out(m.custom(3, CRACK + "return lerp(lerp(0.03, 0.006, crack).xxx * (0.6 + g), float3(0.62, 0.80, 0.93) * (0.7 + 0.5 * g), Frost) + 0 * (Heat + Fade);", **pins), "BASE_COLOR")
m.out(m.custom(1, CRACK + "return lerp(0.85, 0.12 + 0.3 * g, Frost) + 0 * (Heat + Fade);", **pins), "ROUGHNESS")
m.out(m.custom(1, CRACK + "float soot = saturate(reach * (0.35 + g)); return saturate(lerp(max(soot * 0.85, crack), reach * (0.45 + 0.7 * g), Frost)) * Fade + 0 * Heat;", **pins), "OPACITY")
ember = m.custom(3, CRACK + "float hot = crack * saturate(Heat * 1.6 - r * 0.8) + 0.12 * Heat * reach * g; return (Glow.rgb * hot * 9 + pow(hot, 3) * 5) * Fade + 0 * Frost;", Glow=glow, **pins)
m.out(m.exposed(ember, 0.8), "EMISSIVE_COLOR")
m.done()

# ---- the lens. Shock0..3 = screen x, y, radius (screen heights), strength; Blur = centre x, y, smear, colour fringe
m = Mat("M_Lens", None, None, two_sided=False, domain=unreal.MaterialDomain.MD_POST_PROCESS)
m.m.set_editor_property("blendable_location", unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_BLOOM)
scene = m.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
place = m.node("ScreenPosition")
shocks = {"S%d" % i: m.vector4("Shock%d" % i, 0.5, 0.5, 0, 0) for i in range(4)}
look = m.custom(3, """float2 vp = View.ViewSizeAndInvSize.xy; float aspect = vp.x / vp.y;
float2 bend = 0; float4 s[4] = { S0, S1, S2, S3 };
for (int i = 0; i < 4; i++) {
  float2 d = (UV - s[i].xy) * float2(aspect, 1); float r = length(d) + 1e-4;
  float w = 0.018 + 0.16 * s[i].z, x = (r - s[i].z) / w;
  bend -= d / r * s[i].w * exp(-x * x) * (0.75 + 0.25 * sin(x * 5));
}
float2 at = UV + bend / float2(aspect, 1);
float2 pull = (B.xy - at) * B.z, fringe = (at - 0.5) * B.w + bend * 0.35;
float start = frac(sin(dot(UV * vp, float2(12.9898, 78.233))) * 43758.5);
float3 sum = 0, weight = 0;
for (int k = 0; k < 9; k++) {
  float t = (k + start) / 9, e = t * 2 - 1;
  float3 tone = saturate(float3(1.2 * e + 0.55, 1 - abs(e) * 0.9, 0.55 - 1.2 * e));
  float2 u = clamp(at + pull * t + fringe * e, View.ViewSizeAndInvSize.zw, 1 - View.ViewSizeAndInvSize.zw);
  sum += SceneTextureLookup(ViewportUVToSceneTextureUV(u, 14), 14, false).rgb * tone; weight += tone;
}
// The raw lookup is pre-exposed, and the engine pre-exposes the result again.
return sum / weight * View.OneOverPreExposure + 0 * Scene.rgb;""", UV=(place, "ViewportUV"), Scene=(scene, "Color"), B=m.vector4("Blur", 0.5, 0.5, 0, 0), **shocks)
m.out(look, "EMISSIVE_COLOR")
m.done()
