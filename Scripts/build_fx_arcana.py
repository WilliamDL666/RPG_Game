"""Imports the solid pieces (blender_build_fx_meshes.py) and builds the materials of the later powers, all in /Game/HeroVerse/Cinema.

M_ArIce    real refraction with depth: single layer water, so crystals hide each other properly     M_ArFrost  frost creeping over the street
M_ArBlade  brushed steel with a white-hot edge       M_ArSweep  the arc behind a moving edge      M_ArBolt   lightning that holds up in sunlight
M_ArAegis  a field seen only by what it bends        M_ArWell   a black hole: light is marched round it, disc and all
M_ArWisp   dust and vapour in ribbons, lit by the sun                M_ArShade  light drained from the ground
M_ArSlab   torn-up street    M_ArCrater  the hollow it left          M_ArHull   the mech's own paint with its lights on a dimmer

HV_BATCH=build_fx_arcana.py in the editor's python commandlet (go.ps1 -Mats build_fx_arcana.py). HV_MATS=M_ArWell,M_ArIce limits it, HV_MESH=0 skips the import."""
import glob
import os

import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, SRC, P = "/Game/HeroVerse/Cinema", "E:/RPG/SourceArt/FX/Arcana", unreal.MaterialProperty
B, SM = unreal.BlendMode, unreal.MaterialShadingModel
ONLY = [n for n in os.environ.get("HV_MATS", "").split(",") if n]


def setp(o, **props):
    for k, v in props.items():
        o.set_editor_property(k, v)
    return o


# ---------------------------------------------------------------- meshes and the frost picture
if os.environ.get("HV_MESH", "1") != "0":
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    for path in sorted(glob.glob(SRC + "/SM_Fx*.fbx")):
        name = os.path.splitext(os.path.basename(path))[0]
        ui = setp(unreal.FbxImportUI(), import_mesh=True, import_as_skeletal=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, import_materials=False, import_textures=False)
        setp(ui.get_editor_property("static_mesh_import_data"), combine_meshes=True, auto_generate_collision=False, generate_lightmap_u_vs=False)
        tools.import_asset_tasks([setp(unreal.AssetImportTask(), filename=path, destination_path=FOLDER, destination_name=name, automated=True, replace_existing=True, options=ui)])
        mesh = unreal.load_asset(FOLDER + "/" + name)
        if not mesh:
            unreal.log_error("HeroVerse: %s import failed" % name)
            continue
        # Water and glass cannot be Nanite; the opaque pieces are.
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.enabled = "Slab" in name or "Blade" in name
        nanite.max_edge_length_factor = 1.0
        mesh.set_editor_property("nanite_settings", nanite)
        eal.save_loaded_asset(mesh)
        b = mesh.get_bounds()
        unreal.log("HeroVerse: mesh %s at %s size %s" % (name, b.origin, b.box_extent))
    tools.import_asset_tasks([setp(unreal.AssetImportTask(), filename=SRC + "/T_ArFrost.png", destination_path=FOLDER, destination_name="T_ArFrost", automated=True, replace_existing=True)])
    eal.save_loaded_asset(setp(unreal.load_asset(FOLDER + "/T_ArFrost"), srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_MASKS,
                               lod_group=unreal.TextureGroup.TEXTUREGROUP_EFFECTS, never_stream=True))
FROST = unreal.load_asset(FOLDER + "/T_ArFrost")


class Mat:
    def __init__(self, name, blend=None, shading=None, two_sided=True, domain=None, **props):
        path = FOLDER + "/" + name
        self.name = name
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        # The engine's own loop removes from the list it walks and so leaves every second node behind: go on until none is left.
        for _ in range(40):
            if not mel.get_num_material_expressions(self.m): break
            mel.delete_all_material_expressions(self.m)
        if domain: self.m.set_editor_property("material_domain", domain)
        if blend: self.m.set_editor_property("blend_mode", blend)
        if shading: self.m.set_editor_property("shading_model", shading)
        setp(self.m, two_sided=two_sided, **props)
        self.y = 0

    def node(self, kind, **props):
        self.y += 90
        return setp(mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y), **props)

    def scalar(self, name, value): return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def vector(self, name, *value): return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value))

    def vector4(self, name, *value):
        v = self.vector(name, *value)
        return self.custom(4, "return float4(C, A);", C=(v, ""), A=(v, "A"))

    def custom(self, size, code, more=None, **inputs):
        c = self.node("Custom", code=code, output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size))
        if more:
            c.set_editor_property("additional_outputs", [setp(unreal.CustomOutput(), output_name=k, output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % n)) for k, n in more.items()])
        c.set_editor_property("inputs", [setp(unreal.CustomInput(), input_name=n) for n in inputs])
        for name, src in inputs.items():
            src, out = src if isinstance(src, tuple) else (src, "")
            assert mel.connect_material_expressions(src, out, c, name), (self.name, name)
        return c

    def out(self, src, key, pin=""):
        assert mel.connect_material_property(src, pin, getattr(P, "MP_" + key)), (self.name, key)

    def exposed(self, src, amount, pin=""):
        """Holds the brightness against the camera's exposure, so an effect reads the same at noon and at night."""
        n, a = self.node("EyeAdaptationInverse"), self.node("Constant", r=amount)
        pins = mel.get_material_expression_input_names(n)
        assert mel.connect_material_expressions(src, pin, n, pins[0]) and mel.connect_material_expressions(a, "", n, pins[1])
        return n

    def one(self, amount): return self.exposed(self.node("Constant3Vector", constant=unreal.LinearColor(1, 1, 1, 1)), amount)

    def vertex(self):
        v = self.node("VertexColor")
        return self.custom(4, "return float4(C, A);", C=(v, ""), A=(v, "A"))

    def behind(self, shift, pin=""):
        """The street behind, looked up a little to the side."""
        look = self.node("SceneColor", input_mode=unreal.MaterialSceneAttributeInputMode.OFFSET_FRACTION)
        assert mel.connect_material_expressions(shift, pin, look, mel.get_material_expression_input_names(look)[0])
        return look

    def local(self):
        n = self.node("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                      transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
        mel.connect_material_expressions(self.node("WorldPosition"), "", n, "")
        return n

    def split(self, src, pin=""):
        rgb, a = self.node("ComponentMask", r=True, g=True, b=True, a=False), self.node("ComponentMask", r=False, g=False, b=False, a=True)
        mel.connect_material_expressions(src, pin, rgb, "")
        mel.connect_material_expressions(src, pin, a, "")
        return rgb, a

    def sun(self):
        """Set by the effect from the city clock."""
        return dict(SunDir=self.vector4("SunDir", 0.3, 0.4, 0.85, 0), SunCol=self.vector4("SunCol", 3, 2.8, 2.5, 0), SkyCol=self.vector4("SkyCol", 0.5, 0.6, 0.8, 0))

    def done(self):
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        unreal.log("HeroVerse: built " + self.name)


BUILDERS = []


def material(f):
    BUILDERS.append(f)
    return f


NOISE = """struct FN {
  float h(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float n(float3 x) { float3 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
    return lerp(lerp(lerp(h(i), h(i + float3(1,0,0)), f.x), lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), f.x), f.y),
                lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), f.x), lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), f.x), f.y), f.z); }
  float fbm(float3 x) { return n(x) * 0.55 + n(x * 2.1 + 3.7) * 0.29 + n(x * 4.3 + 9.1) * 0.16; }
} N;
"""


# ---------------------------------------------------------------- ice
# UV.y runs up a column, E.x marks a broken edge, E.y is a number of its own for every face.
@material
def M_ArIce():
    m = Mat("M_ArIce", B.BLEND_OPAQUE, SM.MSM_SINGLE_LAYER_WATER, two_sided=False, tangent_space_normal=False, used_with_instanced_static_meshes=True,
            refraction_method=unreal.RefractionMode.RM_2D_OFFSET)
    ICE = NOISE + """float3 wave = float3(N.fbm(P / 16), N.fbm(P / 16 + 7.7), N.fbm(P / 16 + 15.1)) - 0.5;
float3 fine = float3(N.n(P / 2.3), N.n(P / 2.3 + 5), N.n(P / 2.3 + 11)) - 0.5;
float3 n = normalize(Nrm + wave * 0.16 + fine * 0.022);
float edge = 1 - saturate(abs(dot(n, Cam)));
float spots = N.fbm(P / 21 + 3), grit = N.fbm(P / 3.1);
// Rime at the foot, on broken edges and in a few patches; most of a column is clear.
float frost = saturate(smoothstep(0.30, 0.0, UV.y + (spots - 0.5) * 0.55) * (0.55 + 0.6 * grit) + smoothstep(0.62, 0.78, spots) * 0.42 * grit + E.x * smoothstep(0.42, 0.66, N.fbm(P / 11 + 21)) * (0.10 + 0.45 * grit));
"""
    FLAWS = """float cracks = 0, air = 0;
for (int i = 0; i < 3; i++) {
  float3 p = P - Cam * (5 + i * 10.0);
  float a = N.fbm(p * float3(1, 1, 0.45) / 17 + i * 5.3);
  cracks += pow(saturate(1 - abs(a - 0.5) * 40), 2) * (1 - i * 0.25) * smoothstep(0.50, 0.68, N.fbm(p / 37 + i * 9.1));
  float3 c = p / 4.6 + i * 3.1; float h = N.h(floor(c));
  air += smoothstep(0.40 * h, 0.18 * h, length(frac(c) - 0.5)) * step(0.90, h) * (1 - i * 0.25); }
"""
    pins = dict(UV=m.node("TextureCoordinate"), E=m.node("TextureCoordinate", coordinate_index=1), P=m.node("WorldPosition"), Nrm=m.node("VertexNormalWS"), Cam=m.node("CameraVectorWS"))
    m.out(m.custom(3, ICE + FLAWS + "return lerp(float3(0.46, 0.56, 0.62), float3(0.72, 0.78, 0.82), saturate(frost)) * (0.74 + 0.4 * grit);", **pins), "BASE_COLOR")
    m.out(m.custom(1, ICE + FLAWS + "return saturate(frost * 0.88 + cracks * 0.42 + air * 0.30);", **pins), "OPACITY")
    m.out(m.custom(1, ICE + "return saturate(0.045 + 0.55 * frost + 0.10 * smoothstep(0.45, 0.7, grit));", **pins), "ROUGHNESS")
    m.out(m.node("Constant", r=0.62), "SPECULAR")
    m.out(m.custom(3, ICE + "return n;", **pins), "NORMAL")
    # Every face throws the street somewhere else; the far side of the column adds a second, smaller kick.
    m.out(m.custom(2, ICE + """float3 back = normalize(float3(frac(E.y * 7.13) - 0.5, frac(E.y * 13.7) - 0.5, frac(E.y * 23.3) - 0.5));
float3 k = Nrm * 0.100 + wave * 0.030 + back * 0.045;
return -float2(dot(k, View.ViewRight), -dot(k, View.ViewUp)) * saturate(520 / Near);""", Near=m.node("PixelDepth"), **pins), "REFRACTION")
    water = m.node("SingleLayerWaterMaterialOutput")
    names = mel.get_material_expression_input_names(water)
    zero = m.node("Constant3Vector", constant=unreal.LinearColor(0, 0, 0, 1))
    through = m.custom(3, ICE + """float thick = lerp(1.30, 0.42, UV.y) * (1.15 - 0.65 * edge) * (0.75 + 0.5 * E.y);
return exp(-float3(0.86, 0.36, 0.25) * thick) * (0.92 + 0.22 * E.y);""", **pins)
    for i, src in ((0, zero), (1, zero), (3, through)):
        assert mel.connect_material_expressions(src, "", water, names[i]), names
    # Daylight wandering about inside: strongest looking towards the sun.
    lit = m.custom(3, ICE + """float into = pow(saturate(dot(-Cam, SunDir.xyz) * 0.5 + 0.5), 3);
float3 glow = SunCol.rgb * (0.10 + 0.55 * into) + SkyCol.rgb * 0.8;
return glow * float3(0.017, 0.036, 0.046) * (1 - frost) * (0.5 + pow(edge, 3) * 1.6 + 0.5 * (1 - UV.y));""", **pins, **m.sun())
    m.out(lit, "EMISSIVE_COLOR")
    m.done()


@material
def M_ArFrost():
    m = Mat("M_ArFrost", B.BLEND_TRANSLUCENT, SM.MSM_DEFAULT_LIT, two_sided=False, domain=unreal.MaterialDomain.MD_DEFERRED_DECAL)
    tex = m.node("TextureObject", texture=FROST, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    pins = dict(UV=m.node("TextureCoordinate"), Pic=tex, Reach=m.scalar("Reach", 1.0), Melt=m.scalar("Melt", 0.0))
    CREEP = NOISE + """float2 p = UV * 2 - 1; float r = length(p);
float g = N.fbm(float3(p * 5, 2)), g2 = N.fbm(float3(p * 17, 7));
float2 dx = ddx(UV), dy = ddy(UV);
float4 t = Pic.SampleGrad(PicSampler, UV, dx, dy);
// The front runs ahead along the ferns and lags between them.
float front = Reach * 1.05 - r + (g - 0.5) * 0.30 + t.r * 0.10;
float on = smoothstep(0.0, 0.10, front) * (1 - smoothstep(0.80, 1.0, r + (g - 0.5) * 0.25));
float young = on * (1 - smoothstep(0.02, 0.30, front));
float cover = saturate(t.r * 0.95 + t.g * (0.14 + 0.5 * smoothstep(0.44, 0.66, g)) + young * 0.25);
cover = saturate((cover - Melt * (0.35 + 0.95 * g2)) / max(1 - Melt * 0.6, 0.2)) * on;
"""
    m.out(m.custom(3, CREEP + "return lerp(float3(0.17, 0.225, 0.275), float3(0.34, 0.39, 0.435), saturate(t.r * 1.3 + 0.05)) * (0.72 + 0.34 * t.b) * (0.80 + 0.35 * g2);", **pins), "BASE_COLOR")
    m.out(m.custom(1, CREEP + "return lerp(0.18, 0.55, t.r) - 0.25 * step(0.90, t.b) * t.r;", **pins), "ROUGHNESS")
    m.out(m.custom(1, CREEP + "return cover * 0.80;", **pins), "OPACITY")
    m.out(m.custom(3, CREEP + """float e = 1.0 / 1024;
float hx = Pic.SampleGrad(PicSampler, UV + float2(e, 0), dx, dy).r - Pic.SampleGrad(PicSampler, UV - float2(e, 0), dx, dy).r;
float hy = Pic.SampleGrad(PicSampler, UV + float2(0, e), dx, dy).r - Pic.SampleGrad(PicSampler, UV - float2(0, e), dx, dy).r;
return normalize(float3(-hx, -hy, 1.1));""", **pins), "NORMAL")
    m.done()


# ---------------------------------------------------------------- blades. Lead -1..1 says which edge cuts the air: that one is white hot, the other only warm.
@material
def M_ArBlade():
    m = Mat("M_ArBlade", B.BLEND_OPAQUE, SM.MSM_DEFAULT_LIT, two_sided=False, used_with_instanced_static_meshes=True, used_with_nanite=True)
    pins = dict(UV=m.node("TextureCoordinate"), T=m.node("Time"), Heat=m.scalar("Heat", 0.0), Lead=m.scalar("Lead", 1.0))
    STEEL = NOISE + """float e = 1 - abs(2 * UV.y - 1);          // 0 on the edge, 1 on the spine
float grain = N.n(float3(UV.x * 9, UV.y * 160, 1)) * 0.6 + N.n(float3(UV.x * 31, UV.y * 330, 4)) * 0.4;
float smear = N.fbm(float3(UV.x * 7, UV.y * 5, 9));
float ground = 1 - smoothstep(0.27, 0.33, e);                // the ground bevel is brighter than the flat
float tang = 1 - smoothstep(0.11, 0.13, UV.x);
float groove = (1 - smoothstep(0.045, 0.075, abs(UV.y - 0.52))) * smoothstep(0.20, 0.22, UV.x) * (1 - smoothstep(0.60, 0.66, UV.x));
"""
    m.out(m.custom(3, STEEL + "return lerp(lerp(float3(0.050, 0.053, 0.060), float3(0.150, 0.155, 0.168), ground) * (0.65 + 0.70 * grain), float3(0.012, 0.013, 0.016), max(tang * 0.85, groove)) + 0 * (T + Heat + Lead);", **pins), "BASE_COLOR")
    m.out(m.custom(1, STEEL + "return lerp(0.30 + 0.22 * grain + 0.12 * smear, 0.28 + 0.18 * grain, ground) + tang * 0.25 + 0 * (T + Heat + Lead);", **pins), "ROUGHNESS")
    m.out(m.custom(1, STEEL + "return 1 - 0.5 * tang + 0 * (T + Heat + Lead);", **pins), "METALLIC")
    glow = m.custom(3, STEEL + """float tip = smoothstep(0.14, 0.24, UV.x);
float cut = 0.05 + 0.95 * smoothstep(-0.15, 0.55, (UV.y > 0.5 ? 1 : -1) * Lead);
float thread = exp2(-e * e * 420) * tip * cut, shoulder = exp2(-e * 20) * tip * cut;
float run = 0.82 + 0.36 * N.n(float3(UV.x * 13 - T * 7, 3, T * 2));
// White hot on the edge, cooling through orange within two fingers of steel.
float3 c = float3(1.0, 0.58, 0.20) * thread * 6 * run + float3(1.0, 0.30, 0.055) * shoulder * 0.8 * run * (0.6 + 0.8 * grain);
// Straight from the forge for a moment; the edges hold the heat longest.
float hot = saturate(Heat * (1.25 - 0.4 * smear));
c += (float3(9, 3.4, 1.0) * pow(hot, 4) + float3(2.4, 0.46, 0.05) * pow(hot, 1.6)) * lerp(exp2(-e * 5), 1, hot * hot);
return c;""", **pins)
    m.out(m.exposed(glow, 0.88), "EMISSIVE_COLOR")
    m.done()


# UV.x runs back in time from the blade, UV.y across it from the shoulder to the tip.
@material
def M_ArSweep():
    m = Mat("M_ArSweep", B.BLEND_ALPHA_COMPOSITE, SM.MSM_UNLIT)
    pins = dict(UV=m.node("TextureCoordinate"), V=m.vertex(), T=m.node("Time"), Near=m.node("PixelDepth"), Far=m.node("SceneDepth"))
    sweep = m.custom(4, NOISE + """float lane = N.n(float3(UV.y * 7, UV.x * 1.3, 2));
float die = pow(saturate(1 - UV.x), 1.8);
float rim = exp2(-pow((1 - UV.y) * 26, 2)) * pow(saturate(1 - UV.x), 1.4);
float veil = 0.55 * pow(lane, 3) * pow(saturate(UV.y), 4) * die;
float soft = saturate((Far - Near) / 25) * saturate((Near - 90) / 120);
float start = smoothstep(0.0, 0.05, UV.x);
float3 c = (lerp(V.rgb, 1, 0.20) * rim * 4.0 + V.rgb * veil * 0.7) * start;
return float4(c, saturate(veil * 0.10 + rim * 0.30) * start) * V.a * soft;""", **pins)
    rgb, a = m.split(sweep)
    m.out(m.exposed(rgb, 0.85), "EMISSIVE_COLOR")
    m.out(a, "OPACITY")
    m.done()


# ---------------------------------------------------------------- lightning. The dark violet skirt lets a white core stand out against a sunlit wall.
@material
def M_ArBolt():
    m = Mat("M_ArBolt", B.BLEND_ALPHA_COMPOSITE, SM.MSM_UNLIT)
    pins = dict(UV=m.node("TextureCoordinate"), V=m.vertex(), T=m.node("Time"), Near=m.node("PixelDepth"), Far=m.node("SceneDepth"))
    bolt = m.custom(4, """float x = abs(UV.y * 2 - 1);
float core = 1 - smoothstep(0.075, 0.15, x), shoulder = exp2(-90 * x * x), halo = exp2(-9 * x * x) * (1 - smoothstep(0.7, 1, x));
float run = 0.86 + 0.22 * sin(UV.x * 37 - T * 31) * sin(UV.x * 17 + T * 13);
float power = V.a * V.a;
float3 c = float3(0.86, 0.94, 1.0) * core * (3 + 30 * power) * run + V.rgb * (shoulder * (0.8 + 9 * power) + halo * 0.75 * V.a);
float shade = halo * 0.55 + shoulder * 0.45;
float soft = saturate((Far - Near) / 14);
return float4(c * step(0.004, V.a) * saturate(V.a * 4), saturate(shade * V.a)) * lerp(0.45, 1, soft);""", **pins)
    rgb, a = m.split(bolt)
    m.out(m.exposed(rgb, 0.93), "EMISSIVE_COLOR")
    m.out(a, "OPACITY")
    m.done()


# ---------------------------------------------------------------- the field: curved air. Hit0..2 = direction of a blow from the centre and its age in seconds.
# Everything is worked out on the front face: the ray is followed to the far side of the sphere, so a blow there is seen through it.
@material
def M_ArAegis():
    m = Mat("M_ArAegis", B.BLEND_ALPHA_COMPOSITE, SM.MSM_UNLIT)
    hits = {"H%d" % i: m.vector4("Hit%d" % i, 0, 0, 1, 9) for i in range(3)}
    pins = dict(L=m.local(), Cam=m.node("CameraVectorWS"), Eye=m.node("CameraPositionWS"), Ball=m.vector4("Ball", 0, 0, 0, 178), T=m.node("Time"), Side=m.node("TwoSidedSign"),
                Near=m.node("PixelDepth"), Far=m.node("SceneDepth"), Hue=m.vector4("Hue", 0.25, 0.85, 1, 1), Rise=m.scalar("Rise", 1.0), **hits)
    field = m.custom(3, NOISE + """struct FL {
  // Fine lattice: hexagon walls, thin, with a bead where three of them meet.
  float w;
  float web(float2 p) {
    const float2 s = float2(1, 1.7320508);
    float2 a = fmod(p + 60 * s, s) - s * 0.5, b = fmod(p + 60 * s + s * 0.5, s) - s * 0.5;
    float2 k = abs(dot(a, a) < dot(b, b) ? a : b);
    float e = max(dot(k, s * 0.5), k.x);
    return smoothstep(0.5 - 0.020 - w, 0.5 - 0.006, e) + 0.8 * smoothstep(0.555, 0.577, length(k)); }
  // What the blows do at one point of the field: x lattice, y flash, z ripple.
  float3 blow(float3 n, float4 H[3], out float3 push) {
    float3 sum = 0; push = 0;
    for (int i = 0; i < 3; i++) {
      float age = H[i].w; if (age > 1.3) continue;
      float3 c = normalize(H[i].xyz); float ang = acos(clamp(dot(n, c), -1, 1));
      float3 u = normalize(cross(c, abs(c.z) < 0.9 ? float3(0, 0, 1) : float3(1, 0, 0))), v = cross(c, u);
      float reach = 0.06 + 1.25 * (1 - exp(-3.4 * age)), die = saturate(1 - age / 1.3);
      float inside = 1 - smoothstep(reach - 0.12, reach + 0.02, ang), wave = exp(-pow((ang - reach) * 7, 2));
      float2 q = float2(dot(n, u), dot(n, v)) * ang / max(sin(ang), 0.05) * 15;
      sum.x += web(q) * inside * exp(-ang * ang * 4.2) * die * die * (0.45 + 2.6 * exp(-age * 7) + 0.9 * wave);
      sum.y += exp(-ang * ang * 90) * exp(-age * 12) * 2.6;
      sum.z += wave * die;
      push += normalize(n - c * dot(n, c) + 1e-4) * sin((ang - reach) * 34) * wave * die; }
    return sum; }
} G;
Offset = 0; Solid = 0; Dim = 1;
float3 n = normalize(L), d = -normalize(Cam);
bool within = length(Eye - Ball.xyz) < Ball.w;
if (Side < 0 && !within) return 0;
float4 H[3] = { H0, H1, H2 };
G.w = clamp(Near / Ball.w * 15 * 3 * View.ClipToView[0][0] * View.ViewSizeAndInvSize.z, 0.012, 0.2);  // a line and a half of pixels
float across = saturate(length(n - d * dot(n, d)));                 // 0 in the middle of the ball, 1 on its outline
float3 push, far;
float3 hit = G.blow(n, H, push);
if (!within) {
  float3 other; float through = 2 * abs(dot(n, d));
  float open = saturate((Far - Near - through * Ball.w * dot(d, View.ViewForward)) / 12 + 1);    // the hero stands in front of the far side
  far = G.blow(normalize(n + through * d), H, other) * open; push += other * 0.6 * open; hit += far * float3(0.9, 1, 0.6); }
float slow = N.fbm(n * 2.1 + float3(0, 0, T * 0.22)), quick = N.fbm(n * 9 + float3(T * 0.5, 0, 7));
// It is raised from the ground: nothing above the line yet.
float level = lerp(-1.08, 1.15, Rise), z = n.z + (N.fbm(n * 5 + T * 0.6) - 0.5) * 0.16;
float up = 1 - smoothstep(level - 0.03, level, z), rising = 1 - smoothstep(0.92, 1.0, Rise);
float seam = exp(-pow((z - level) * 26, 2)) * rising, wake = exp(-pow((z - level) * 7, 2)) * rising;
// Bent air: nothing in the middle, most just inside the outline, and there only in places.
float places = smoothstep(0.36, 0.66, slow);
float lens = smoothstep(0.40, 0.84, across) * (1 - smoothstep(0.84, 0.995, across)) * (0.30 + 0.70 * places);
float3 bend = (n - d * dot(n, d)) * (0.0145 * lens + 0.016 * wake) + push * 0.016;
bend += (float3(slow, quick, N.fbm(n * 6 + 13 + T * 0.3)) - 0.5) * (0.007 * lens + 0.010 * wake);
float wide = View.ViewSizeAndInvSize.x * View.ViewSizeAndInvSize.w, close = saturate(620 / max(Near, 1));
Offset = -float2(dot(bend, View.ViewRight), -dot(bend, View.ViewUp) * wide) * (within ? 0.25 : close);
Solid = saturate(smoothstep(0.38, 0.55, across) + hit.z * 2 + wake * 2) * up * saturate((Near - 40) / 60);
// A cold thread of light along the outline, torn into a few arcs that wander.
float torn = smoothstep(0.52, 0.74, slow * 0.72 + quick * 0.28);
float line1 = smoothstep(0.978, 0.996, across) * torn, breath = pow(across, 16) * torn;
Dim = 1 - 0.07 * breath;
float grain = N.fbm(n * 23 + float3(0, 0, T * 1.4));
float touch = 1 - saturate((Far - Near) / 5), foot = touch * touch * smoothstep(0.52, 0.72, grain) * smoothstep(0.42, 0.60, quick);
float3 cold = lerp(Hue.rgb, float3(0.86, 0.94, 1), 0.62);
float3 c = cold * (line1 * 0.80 + breath * 0.030 + foot * 0.60 + seam * 2.2 * smoothstep(0.35, 0.7, grain) + hit.x * 0.85) + lerp(cold, 1, 0.6) * hit.y;
return c * up * Hue.a * (within ? 0.35 : 1) * saturate((Near - 40) / 60);""", more=dict(Offset=2, Solid=1, Dim=1), **pins)
    scene = m.behind(field, "Offset")
    m.out(m.custom(3, "return Scene * Solid * Dim + Light * Glow;", Scene=scene, Solid=(field, "Solid"), Dim=(field, "Dim"), Light=field, Glow=m.one(0.88)), "EMISSIVE_COLOR")
    m.out(field, "OPACITY", "Solid")
    m.done()


# ---------------------------------------------------------------- the well. Drawn on the inside of a shell; every ray is followed through the bent space inside it.
# Hole = centre in the world and horizon radius in cm; Disc = its axis and outer radius in horizon radii.
@material
def M_ArWell():
    m = Mat("M_ArWell", B.BLEND_ALPHA_COMPOSITE, SM.MSM_UNLIT, two_sided=False, disable_depth_test=True)
    pins = dict(WP=m.node("WorldPosition"), Eye=m.node("CameraPositionWS"), Far=m.node("SceneDepth"), T=m.scalar("Clock", 0.0),
                Hole=m.vector4("Hole", 0, 0, 0, 20), Disc=m.vector4("Disc", 0, 0, 1, 6.5), Bright=m.scalar("Bright", 1.0), Shell=m.scalar("Shell", 12.0))
    march = m.custom(3, NOISE + """float Rs = max(Hole.w, 0.05), R0 = Shell;
float3 ro = (Eye - Hole.xyz) / Rs, rd = normalize(WP - Eye);
Offset = 0; Keep = 0; Cover = 0;
float tc = -dot(ro, rd), b = length(ro + rd * tc);
if (b >= R0 || tc < 0) return 0;
float reach = Far / max(dot(rd, View.ViewForward), 0.05) / Rs;      // how far this ray gets before it meets the street
float t = max(tc - sqrt(R0 * R0 - b * b), 0.05);
float3 p = ro + rd * t, v = rd, hv = cross(p, v);
float h2 = dot(hv, hv), len = t, through = 1;
bool stopped = reach < t, fallen = false;
float3 nd = normalize(Disc.xyz), ax = normalize(cross(nd, float3(0.31, 0.17, 0.93))), ay = cross(nd, ax);
float3 sum = 0;
[loop] for (int i = 0; i < 84 && !stopped; i++) {
  float r2 = dot(p, p), r = sqrt(r2);
  if (r < 1.0) { fallen = true; break; }
  if (r > R0 * 1.02 && dot(p, v) > 0) break;
  float side = dot(p, nd);
  float ds = clamp(r * 0.13, 0.05, 1.0);
  if (r < Disc.w * 1.1) ds = min(ds, max(0.12, abs(side) * 0.6 + 0.10));
  v += -1.5 * h2 * p / (r2 * r2 * r) * ds;
  float3 q = p + v * ds;
  len += length(v) * ds;
  if (len > reach && reach < tc) { stopped = true; break; }
  float far = dot(q, nd);
  if (side * far < 0) {
    float3 c = lerp(p, q, side / (side - far)); float rr = length(c);
    if (rr > 2.1 && rr < Disc.w) {
      float edge = smoothstep(2.1, 2.7, rr) * (1 - smoothstep(Disc.w * 0.50, Disc.w, rr));
      float turn = T * 9.0 / pow(rr, 1.5);
      float2 at = float2(dot(c, ax), dot(c, ay)); float cs = cos(turn), sn = sin(turn);
      at = float2(at.x * cs + at.y * sn, -at.x * sn + at.y * cs);
      float streak = N.fbm(float3(at * 0.62, rr * 2.6)) * 0.65 + N.fbm(float3(at * 1.5, rr * 6.5 + 5)) * 0.35;
      float ringlet = 0.30 + 1.0 * N.n(float3(rr * 5.2, 3.3, 1.7));
      float dens = edge * saturate(smoothstep(0.34, 0.72, streak) * 1.2) * ringlet;
      // Gas coming towards us is brighter and whiter, gas going away dimmer and redder.
      float speed = 0.80 / sqrt(max(rr - 0.9, 0.5));
      float dop = 1 / (1 + speed * dot(normalize(cross(nd, c)), normalize(v)));
      float hot = saturate(pow(2.6 / rr, 1.15) * dop);
      float3 tint = lerp(float3(1.0, 0.40, 0.12), lerp(float3(1.0, 0.72, 0.38), float3(1.0, 0.95, 0.88), smoothstep(0.45, 0.95, hot)), smoothstep(0.12, 0.5, hot));
      sum += through * dens * tint * (0.10 + 4.2 * pow(hot, 2.6)) * pow(dop, 2.4);
      through *= 1 - saturate(dens * 0.80); } }
  // Thin glowing haze above and below the disc.
  sum += through * float3(1.0, 0.66, 0.34) * exp(-abs(side) * 7) * smoothstep(1.6, 2.6, r) * (1 - smoothstep(3.0, Disc.w, r)) * ds * 0.10;
  p = q; }
float k = b / R0, window = 1 - smoothstep(0.30, 0.98, k);
if (stopped) { Cover = 1 - through; return sum * Bright; }
if (!fallen) {
  // One distance for everything behind it: the true one jumps from house to house and would tear the picture.
  float3 hitAt = p * Rs + Hole.xyz - Eye + normalize(v) * 900;
  float4 a4 = mul(float4(hitAt, 1), View.TranslatedWorldToClip), b4 = mul(float4(WP - Eye, 1), View.TranslatedWorldToClip);
  float2 off = (a4.xy / max(a4.w, 10) - b4.xy / max(b4.w, 1)) * float2(0.5, -0.5);
  // Off the picture: fold back in.
  float2 uv = b4.xy / b4.w * float2(0.5, -0.5) + 0.5, to = uv + off;
  float2 out1 = max(abs(to - 0.5) - 0.5, 0);
  to = 1 - abs(1 - fmod(abs(to), 2));
  // Street just behind the hole is hardly bent; towards the horizon the light runs out.
  Offset = (to - uv) * window * smoothstep(0, 5, reach - tc);
  Keep = through * lerp(0.03, 1, smoothstep(2.5, R0 * 0.80, b)) * exp(-3 * (out1.x + out1.y)); }
Cover = 1 - smoothstep(0.88, 1.0, k);
return sum * Bright;""", more=dict(Offset=2, Keep=1, Cover=1), **pins)
    scene = m.behind(march, "Offset")
    final = m.custom(3, "return Light * Glow + Scene * Keep * Cover;", Light=march, Keep=(march, "Keep"), Cover=(march, "Cover"), Scene=scene, Glow=m.one(0.80))
    m.out(final, "EMISSIVE_COLOR")
    m.out(march, "OPACITY", "Cover")
    m.done()


# ---------------------------------------------------------------- dust and vapour drawn out in ribbons. V.rgb is its own colour; lit by the sun and sky.
@material
def M_ArWisp():
    m = Mat("M_ArWisp", B.BLEND_ALPHA_COMPOSITE, SM.MSM_UNLIT)
    pins = dict(UV=m.node("TextureCoordinate"), V=m.vertex(), T=m.node("Time"), Near=m.node("PixelDepth"), Far=m.node("SceneDepth"), WP=m.node("WorldPosition"), **m.sun())
    wisp = m.custom(4, NOISE + """float d = 2 * UV.y - 1;
float3 q = float3(UV.x * 5 - T * 2.4, d * 1.3, 0) + WP / 260;
float warp = N.fbm(q * 0.8 + 4) - 0.5;
float f = N.fbm(q * float3(1.3, 2.2, 1) + warp * 2.4);
float grain = N.fbm(WP / 9 + float3(0, 0, T * 2));
float body = smoothstep(0.34, 0.72, f + 0.25 * (grain - 0.5)) * exp2(-4.5 * pow(d + warp * 0.5, 2)) * (1 - smoothstep(0.6, 1, abs(d)));
float ends = smoothstep(0, 0.10, UV.x) * (1 - smoothstep(0.65, 1, UV.x));
float soft = saturate((Far - Near) / 60) * saturate((Near - 120) / 260);
float a = saturate(body * 1.25) * ends * V.a * soft;
float lee = 0.55 + 0.45 * saturate(0.5 - 0.8 * (d + warp) * sign(SunDir.z));
return float4(V.rgb * (SunCol.rgb * 0.25 * lee + SkyCol.rgb * 0.6) * a, a);""", **pins)
    rgb, a = m.split(wisp)
    m.out(rgb, "EMISSIVE_COLOR")
    m.out(a, "OPACITY")
    m.done()


@material
def M_ArShade():
    m = Mat("M_ArShade", B.BLEND_TRANSLUCENT, SM.MSM_DEFAULT_LIT, two_sided=False, domain=unreal.MaterialDomain.MD_DEFERRED_DECAL)
    m.out(m.node("Constant3Vector", constant=unreal.LinearColor(0.004, 0.004, 0.006, 1)), "BASE_COLOR")
    m.out(m.custom(1, "float r = length(UV * 2 - 1); return pow(saturate(1 - r), 1.4) * K;", UV=m.node("TextureCoordinate"), K=m.scalar("Strength", 0.8)), "OPACITY")
    m.done()


# ---------------------------------------------------------------- the street, broken
@material
def M_ArSlab():
    m = Mat("M_ArSlab", B.BLEND_OPAQUE, SM.MSM_DEFAULT_LIT, two_sided=False, used_with_instanced_static_meshes=True, used_with_nanite=True)
    pins = dict(UV=m.node("TextureCoordinate"), P=m.node("WorldPosition"), O=m.node("ObjectPositionWS"), Nrm=m.node("VertexNormalWS"), Side=m.custom(1, "return abs(Parameters.TangentToWorld[2].z);"))
    STONE = NOISE + """float top = smoothstep(0.62, 0.75, Side);
float3 u = float3(UV * 100, 0);
float2 c = u.xy / 1.5; float chips = N.h(float3(floor(c + N.n(u / 2.1)), 3));
float wear = N.fbm(u / 38), dust = N.fbm(P / 21);
float asphalt = saturate(lerp(1 - smoothstep(-0.062, -0.052, -UV.y - 0.115), 1, top));
"""
    m.out(m.custom(3, STONE + """float3 tar = lerp(0.030, 0.075, wear) * float3(1, 0.98, 0.95) + 0.10 * step(0.86, chips) * chips;
float3 base = lerp(0.12, 0.26, N.fbm(u / 9)) * float3(1, 0.95, 0.87) * (0.7 + 0.6 * chips);
float layer = lerp(step(-0.058, UV.y), 1, top);
return lerp(base, tar, layer) + float3(0.10, 0.092, 0.080) * smoothstep(0.45, 0.8, dust) * (0.3 + 0.7 * top) + 0 * (O.x + Nrm.x + asphalt);""", **pins), "BASE_COLOR")
    m.out(m.custom(1, STONE + "return 0.80 + 0.15 * wear + 0 * (O.x + Nrm.x + asphalt + chips + dust);", **pins), "ROUGHNESS")
    m.out(m.node("Constant", r=0.3), "SPECULAR")
    m.done()


@material
def M_ArCrater():
    m = Mat("M_ArCrater", B.BLEND_TRANSLUCENT, SM.MSM_DEFAULT_LIT, two_sided=False, domain=unreal.MaterialDomain.MD_DEFERRED_DECAL)
    pins = dict(UV=m.node("TextureCoordinate"), Seed=m.scalar("Seed", 3.0), Heat=m.scalar("Heat", 0.0), Fade=m.scalar("Fade", 1.0))
    PIT = NOISE + """struct FC {
  // Radial splits crossed by rings, both ragged: how asphalt gives way under a point load.
  float4 cell(float2 q) { float2 c = floor(q); float d1 = 9, d2 = 9, id = 0; float2 o1 = 0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { float2 k = c + float2(x, y);
      float2 o = frac(sin(float2(dot(k, float2(127.1, 311.7)), dot(k, float2(269.5, 183.3)))) * 43758.5);
      float2 e = k + o - q; float d = length(e); if (d < d1) { d2 = d1; d1 = d; id = o.x; o1 = e; } else if (d < d2) d2 = d; }
    return float4(d2 - d1, id, o1); }
} C;
float2 p = UV * 2 - 1; float r = length(p), a = atan2(p.y, p.x);
float g = N.fbm(float3(p * 6, Seed)), g2 = N.fbm(float3(p * 19, Seed + 4));
float2 polar = float2(a * 2.7 + (g - 0.5) * 1.6, pow(r, 0.65) * 5.0 + (g2 - 0.5) * 0.9 + Seed);
float4 cr = C.cell(polar);
float reach = 1 - smoothstep(0.55, 0.98, r + (g - 0.5) * 0.45);
float crack = (1 - smoothstep(0.02, 0.16 * (1.2 - r), cr.x)) * reach;
float pit = 1 - smoothstep(0.10, 0.62, r + (g - 0.5) * 0.16);
"""
    m.out(m.custom(3, PIT + """float3 floorTone = lerp(0.050, 0.020, pit) * float3(1, 0.96, 0.9) * (0.6 + 0.9 * cr.y) + 0.05 * g2;
float3 dust = float3(0.23, 0.21, 0.18) * (0.7 + 0.6 * g2);
float ring = smoothstep(0.35, 0.65, r) * (1 - smoothstep(0.75, 1.0, r));
return lerp(lerp(floorTone, dust, ring * 0.55), 0.004, crack) + 0 * (Heat + Fade);""", **pins), "BASE_COLOR")
    m.out(m.custom(1, PIT + "return 0.88 + 0 * (Heat + Fade + crack);", **pins), "ROUGHNESS")
    m.out(m.custom(1, PIT + "return saturate(max(pit * 0.96, max(crack * 0.97, reach * (0.30 + 0.45 * g)))) * Fade + 0 * Heat;", **pins), "OPACITY")
    # The plates tip towards the middle; the light on them makes the hollow.
    m.out(m.custom(3, PIT + """float2 inward = -p / max(r, 0.02);
float slope = smoothstep(0.0, 0.22, r) * (1 - smoothstep(0.50, 0.70, r)) * 0.85;
float2 tilt = inward * slope + (float2(frac(cr.y * 7.3), frac(cr.y * 17.9)) - 0.5) * 0.55 * reach + cr.zw * crack * 0.7;
return normalize(float3(tilt * float2(1, 1), 1)) + 0 * (Heat + Fade);""", **pins), "NORMAL")
    ember = m.custom(3, PIT + "float hot = pow(crack, 2) * saturate(Heat * 1.5 - r * 1.1); return float3(9, 2.6, 0.5) * hot * Fade;", **pins)
    m.out(m.exposed(ember, 0.8), "EMISSIVE_COLOR")
    m.done()


# ---------------------------------------------------------------- the mech's paint, with its lights on a dimmer and the heat of the fall on its underside
@material
def M_ArHull():
    m = Mat("M_ArHull", B.BLEND_OPAQUE, SM.MSM_DEFAULT_LIT, two_sided=False, used_with_skeletal_mesh=True)
    S = unreal.MaterialSamplerType
    t = {k: m.node("TextureSample", texture=unreal.load_asset("/Game/Characters/Vanguard/T_Vanguard_" + k), sampler_type=s)
         for k, s in (("D", S.SAMPLERTYPE_COLOR), ("ORM", S.SAMPLERTYPE_MASKS), ("N", S.SAMPLERTYPE_NORMAL), ("E", S.SAMPLERTYPE_COLOR))}
    m.out(t["D"], "BASE_COLOR", "RGB")
    m.out(t["ORM"], "AMBIENT_OCCLUSION", "R")
    m.out(t["ORM"], "ROUGHNESS", "G")
    m.out(t["ORM"], "METALLIC", "B")
    m.out(t["N"], "NORMAL", "RGB")
    lamps = m.custom(3, NOISE + """float under = saturate(-Nrm.z * 0.9 + 0.12), g = N.fbm(P / 23);
float hot = saturate(Heat * (under * 1.3 + 0.10) * (0.55 + 0.9 * g));
return E * 3.5 * Power + (float3(2.6, 0.62, 0.08) * pow(hot, 2.6) + float3(3, 2.2, 1.3) * pow(hot, 8)) * Glow;""",
                     E=(t["E"], "RGB"), Nrm=m.node("VertexNormalWS"), P=m.node("WorldPosition"), Power=m.scalar("Power", 1.0), Heat=m.scalar("Heat", 0.0), Glow=m.one(0.8))
    m.out(lamps, "EMISSIVE_COLOR")
    m.done()


for build in BUILDERS:
    if not ONLY or build.__name__ in ONLY:
        build()
