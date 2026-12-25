"""Materials, noise and meshes of the energy powers (repulsor, shockwave, blink, disc, telekinesis), all named *_En* in /Game/HeroVerse/Cinema.

M_EnDust    a real volume of street dust: marched through 3D noise, shadowed by itself, lit by the sun and the effect's own lamp
M_EnBeam    white-hot lines, turbulent sheath, glints, slivers and sparks     M_EnAir     bent air, nothing else
M_EnVeil    dust and grit falling off facades                                 M_EnPlate   torn asphalt wearing the street's own picture
M_EnBed     the dirt under it (decal)      M_EnHot  a spot cooling from white to black (decal)     M_EnRubble  stones and slag
M_EnPhase   a body cut into upright slices  M_EnShell  the lens round a held object                 M_EnBlade  the disc

First  python Scripts/make_fx_energy.py  and  .\\Scripts\\test\\blender.ps1 blender_build_energy.py  (once), then in the commandlet: HV_BATCH=build_fx_energy.py.
HV_EN=M_EnDust,M_EnBeam rebuilds only those; HV_EN=mats all materials without the imports."""
import os

import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/HeroVerse/Cinema", unreal.MaterialProperty
B, SM, SPACE = unreal.BlendMode, unreal.MaterialShadingModel, unreal.MaterialPositionTransformSource
ONLY = [s for s in os.environ.get("HV_EN", "").split(",") if s]


def fetch(path, name, options=None):
    task = unreal.AssetImportTask()
    for k, v in dict(filename=path, destination_path=FOLDER, destination_name=name, automated=True, replace_existing=True, save=False).items():
        task.set_editor_property(k, v)
    if options: task.set_editor_property("options", options)
    tools.import_asset_tasks([task])
    return unreal.load_asset(FOLDER + "/" + name)


if not ONLY:
    flat = fetch("E:/RPG/SourceArt/FX/T_EnNoise.png", "T_EnNoise")
    for k, v in dict(srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS).items():
        flat.set_editor_property(k, v)
    eal.save_loaded_asset(flat)
    path = FOLDER + "/VT_EnNoise"
    vol = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset("VT_EnNoise", FOLDER, unreal.VolumeTexture, unreal.VolumeTextureFactory())
    for k, v in dict(source2d_tile_size_x=128, source2d_tile_size_y=128, source2d_texture=flat, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_BC7,
                     lod_group=unreal.TextureGroup.TEXTUREGROUP_EFFECTS, never_stream=True).items():
        vol.set_editor_property(k, v)
    eal.save_loaded_asset(vol)
    unreal.log("HeroVerse: noise volume %s x %s x %s" % (vol.blueprint_get_size_x() if hasattr(vol, "blueprint_get_size_x") else "?", 128, 128))
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    for name in ("SM_EnRubble0", "SM_EnRubble1", "SM_EnRubble2", "SM_EnRubble3", "SM_EnDisc"):
        ui = unreal.FbxImportUI()
        for key, value in dict(import_mesh=True, import_as_skeletal=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, import_materials=False, import_textures=False).items():
            ui.set_editor_property(key, value)
        data = ui.get_editor_property("static_mesh_import_data")
        data.set_editor_property("combine_meshes", True)
        data.set_editor_property("auto_generate_collision", False)
        data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
        mesh = fetch("E:/RPG/SourceArt/FX/Energy/%s.fbx" % name, name, ui)
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", True)
        nanite.set_editor_property("max_edge_length_factor", 1.0)   # or loose flat parts vanish at a distance
        mesh.set_editor_property("nanite_settings", nanite)
        eal.save_loaded_asset(mesh)
        unreal.log("HeroVerse: imported %s, half size %s" % (name, mesh.get_bounds().box_extent))

NOISE_TEX = unreal.load_asset(FOLDER + "/VT_EnNoise")


class Mat:
    """One material made of custom HLSL nodes."""
    def __init__(self, name, blend=None, shading=None, two_sided=True, domain=None, **props):
        path = FOLDER + "/" + name
        self.name = name
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        if domain: self.m.set_editor_property("material_domain", domain)
        if blend: self.m.set_editor_property("blend_mode", blend)
        if shading: self.m.set_editor_property("shading_model", shading)
        self.m.set_editor_property("two_sided", two_sided)
        for k, v in props.items(): self.m.set_editor_property(k, v)
        self.y = 0

    def node(self, kind, **props):
        self.y += 90
        n = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for k, v in props.items(): n.set_editor_property(k, v)
        return n

    def scalar(self, name, value): return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def vector4(self, name, *value):
        v = self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value))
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

    def split(self, src):
        """float4 to colour and opacity."""
        for key, on in (("EMISSIVE_COLOR", (True, True, True, False)), ("OPACITY", (False, False, False, True))):
            n = self.node("ComponentMask", r=on[0], g=on[1], b=on[2], a=on[3])
            mel.connect_material_expressions(src, "", n, "")
            self.out(n, key)

    def exposed(self, src, amount=0.9):
        """Holds the brightness against the camera's exposure, so an effect reads the same at noon and at night."""
        n, a = self.node("EyeAdaptationInverse"), self.node("Constant", r=amount)
        pins = mel.get_material_expression_input_names(n)
        assert mel.connect_material_expressions(src, "", n, pins[0]) and mel.connect_material_expressions(a, "", n, pins[1])
        return n

    def unit(self, amount=0.9): return self.exposed(self.node("Constant3Vector", constant=unreal.LinearColor(1, 1, 1, 1)), amount)

    def vertex(self):
        v = self.node("VertexColor")
        return self.custom(4, "return float4(C, A);", C=(v, ""), A=(v, "A"))

    def noise(self): return self.node("TextureObject", texture=NOISE_TEX, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    def eyes(self):
        """Lets custom code read the picture so far and its albedo: the light that falls on a place is one divided by the other (PROBE)."""
        return dict(Seen=self.node("SceneColor", input_mode=unreal.MaterialSceneAttributeInputMode.OFFSET_FRACTION), Bare=(self.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_BASE_COLOR), "Color"))

    def uv(self, i=0): return self.node("TextureCoordinate", coordinate_index=i)

    def still(self):
        """World position before any offset."""
        return self.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)

    def local(self, target):
        n = self.node("TransformPosition", transform_source_type=SPACE.TRANSFORMPOSSOURCE_WORLD, transform_type=target)
        mel.connect_material_expressions(self.still(), "", n, "")
        return n

    def done(self):
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        unreal.log("HeroVerse: built " + self.name)


def make(name): return not ONLY or name in ONLY or "mats" in ONLY


# The colour and brightness of hot metal, 0 cold to 1 white hot (3500 K).
HOT = """struct FHot { float3 at(float f) { f = saturate(f); float t = 0.95 + 2.55 * f * f; float3 w = float3(0.610, 0.550, 0.465), c = pow(w, -5) * exp(-14.388 / (w * t));
  c /= c.r; return c * 13 * pow(f, 1.9) * smoothstep(0.03, 0.22, f); }
  float h(float2 p) { return frac(sin(dot(p, float2(12.9898, 78.233))) * 43758.5453); } } Hot;
"""

# Light that falls on what the camera sees at a place of the picture. The 0.06 stands for the gloss every surface adds to its own colour.
PROBE = """struct FPr { float3 e(float2 uv) { return DecodeSceneColorForMaterialNode(uv) / (SceneTextureLookup(uv, 5, false).rgb + 0.06); } } Pr;
"""

# ---- dust --------------------------------------------------------------------------------------------------------------------------------------
# Form = front radius, width, height, age. Look = density, erosion, seed, mode (0 a sheet driven outwards, 1 a rising plume). Tone = albedo, reach of the box.
if make("M_EnDust"):
    m = Mat("M_EnDust", B.BLEND_ALPHA_COMPOSITE, SM.MSM_UNLIT, two_sided=False, disable_depth_test=True)
    DUST = PROBE + """struct FDust {
  float R, W, H, T, D, E, Z; float2 Lean;
  float sq(float x) { return x * x; }
  float hg(float c, float g) { float k = 1 + g * g - 2 * g * c; return (1 - g * g) / (k * sqrt(k)); }
  float sheet(Texture3D V, SamplerState S, float3 p, bool fine) {
    float r = max(length(p.xy), 1); float2 d = p.xy / r;
    // It never closes to a ring: it breaks out in tongues of different reach and height, with bare street between them.
    float4 a = V.SampleLevel(S, float3(d * 0.42 + Z, 0.37 + Z), 0), b = V.SampleLevel(S, float3(d * 1.15 + Z * 3, 0.71), 0);
    float x = (r - R) / W + (a.b - 0.5) * 0.9 + (b.b - 0.5) * 0.35;
    if (x > 0.12 || x < -1.5) return 0;
    float tongue = smoothstep(0.10, 0.62, a.r * 0.65 + b.g * 0.35) * saturate(1 - length(Lean) + dot(d, Lean));
    float head = exp2(-sq((x + 0.2) / 0.2)), roll = (x + 0.2) * W, zc = p.z - H * 0.35, sa, ca;
    sincos(T * 2.4 * exp(-sq((x + 0.2) / 0.3)), sa, ca);
    // The noise rides with the front, stretches as the ring grows, and rolls forward at the head. Drawn out along the way it runs.
    float3 q = float3(d * (0.45 * R + 170 + (roll * ca + zc * sa) * 0.5), (zc * ca - roll * sa * 0.5) * 2.4);
    float4 n = V.SampleLevel(S, q / 300 + Z, 0);
    float top = H * (0.12 + 0.7 * head * (0.55 + 0.45 * tongue) + 0.3 * smoothstep(-1.5, -0.25, x)) * (0.35 + 0.95 * n.r);
    float s = saturate((top - p.z) / (H * 0.42)) * smoothstep(0.12, -0.12, x) * smoothstep(-1.48, -0.5, x) * tongue;
    if (!fine) return saturate(s - E * 0.35) * D;
    if (s <= 0.002) return 0;
    float4 k = V.SampleLevel(S, q * float3(1, 1, 1.3) / 104 + n.a * 0.35, 0), m = V.SampleLevel(S, q / 39 + k.a * 0.2, 0);
    return saturate(s - (1 - s * 0.6) * E * (1.45 - k.g * 0.55 - k.r * 0.5 - m.g * 0.5) * 1.3) * D;
  }
  float plume(Texture3D V, SamplerState S, float3 p, bool fine) {
    float u = p.z / H;
    if (u < 0 || u > 1.1) return 0;
    p.xy -= float2(0.55, 0.3) * u * u * H * 0.3;
    float3 q = float3(p.xy, p.z - W * T) / (R * 5.5) + Z;
    float4 n = V.SampleLevel(S, q, 0);
    p.xy += (float2(n.a, n.b) - 0.5) * R * (0.4 + 1.8 * u);
    float wide = R * (0.42 + 0.95 * pow(u, 0.7));
    float s = saturate((1 - length(p.xy) / wide) * 1.7) * smoothstep(0, 0.05, u) * smoothstep(1.1, 0.45, u);
    if (!fine) return saturate(s - E * 0.3) * D;
    if (s <= 0.002) return 0;
    float4 k = V.SampleLevel(S, q * 2.7 + n.a * 0.2, 0), m = V.SampleLevel(S, q * 7.3 + k.a * 0.15, 0);
    return saturate(s - (1 - s * 0.75) * E * (1.35 - k.r * 0.85 - n.r * 0.45 - m.g * 0.3) * 1.5) * D;
  }
  float at(Texture3D V, SamplerState S, float3 p, bool fine, float mode) { [branch] if (mode > 0.5) return plume(V, S, p, fine); return sheet(V, S, p, fine); }
} F;
F.R = Form.x; F.W = Form.y; F.H = Form.z; F.T = Form.w; F.D = Look.x; F.E = Look.y; F.Z = Look.z;
float mode = Look.w;
float3 ZL = Nrm.xyz, XL = normalize(cross(abs(ZL.z) > 0.9 ? float3(0, 1, 0) : float3(0, 0, 1), ZL)), YL = cross(ZL, XL);
F.Lean = float2(cos(At.w), sin(At.w)) * Nrm.w;
float3 ray = WP - Eye; float far = length(ray); ray /= far;
float end = far * SceneZ / max(PixZ, 1);
float3 o = Eye - At.xyz; o = float3(dot(o, XL), dot(o, YL), dot(o, ZL));
float3 d = float3(dot(ray, XL), dot(ray, YL), dot(ray, ZL));
float3 L = float3(dot(SunDir.xyz, XL), dot(SunDir.xyz, YL), dot(SunDir.xyz, ZL)), U = float3(XL.z, YL.z, ZL.z);
// Only the stretch of the ray inside the ring is marched.
float Ro = mode > 0.5 ? F.R * 1.9 + F.H * 0.35 : F.R + F.W * 0.75, Ri = mode > 0.5 ? 0 : max(0, F.R - F.W * 2.1), Ht = F.H * (mode > 0.5 ? 1.1 : 1.8);
float a = max(dot(d.xy, d.xy), 1e-5), b = dot(o.xy, d.xy), c = dot(o.xy, o.xy), q = b * b - a * (c - Ro * Ro);
if (q <= 0) return 0;
q = sqrt(q);
float iz = 1 / (abs(d.z) < 1e-4 ? 1e-4 : d.z), z0 = (Ht - o.z) * iz, z1 = -o.z * iz;
float t0 = max(max((-b - q) / a, min(z0, z1)), 0), t1 = min(min((-b + q) / a, max(z0, z1)), end);
if (t1 <= t0) return 0;
float m0 = t1, m1 = t1, qi = b * b - a * (c - Ri * Ri);
if (qi > 0 && Ri > 0) { qi = sqrt(qi); m0 = clamp((-b - qi) / a, t0, t1); m1 = clamp((-b + qi) / a, t0, t1); }
float L1 = m0 - t0, len = L1 + t1 - m1;
if (len < 0.5) return 0;
float4 rows[4] = { S0, S1, S2, S3 };
// The light on the dust is the light on the street round it, read off the picture at ten spots of ground: shade and sun apart.
// Whatever the hour, the weather or the exposure, it then belongs to the place. Harmonic means, so a lamp or a glowing crack does not count for much.
float3 dark = 0, bright = 0; float nd = 0, nb = 0;
for (int j = 0; j < 10; j++) {
  float an = j * 0.6283 + F.Z * 6, rad = (j & 1) ? Ro + 70 : max(Ro * 0.6, 100); float2 e = float2(cos(an), sin(an));
  float3 spot = At.xyz + (XL * e.x + YL * e.y) * rad + ZL * 2;
  float4 clip4 = mul(float4(spot - Eye + ResolvedView.TranslatedWorldCameraOrigin, 1), ResolvedView.TranslatedWorldToClip);
  if (clip4.w < 40) continue;
  float2 ndc = clip4.xy / clip4.w;
  if (any(abs(ndc) > 0.97)) continue;
  float2 uv = ndc * ResolvedView.ScreenPositionScaleBias.xy + ResolvedView.ScreenPositionScaleBias.wz;
  if (abs(CalcSceneDepth(uv) - clip4.w) > 24 + clip4.w * 0.03) continue;
  // Paint and tactile paving would tint it: only grey ground counts.
  float3 bare = SceneTextureLookup(uv, 5, false).rgb; float top = max(bare.r, max(bare.g, bare.b));
  if (top - min(bare.r, min(bare.g, bare.b)) > 0.35 * top) continue;
  // Nor does anything that shines by itself: brighter than the sun could make it, or without the red that daylight always has.
  float3 got = Pr.e(uv); float peak = max(got.r, max(got.g, got.b));
  if (peak > 1.6 * max(SunCol.r, max(SunCol.g, SunCol.b)) + Ex.r || got.r < 0.33 * peak) continue;
  float3 part = 1 / (got + 0.0005 * Ex);
  int2 ri = int2(saturate(e * rad / Tone.w * 0.5 + 0.5) * 3 + 0.5);
  if (rows[ri.y][ri.x] > 0.5) { bright += part; nb++; } else { dark += part; nd++; } }
dark = nd > 0 ? nd / dark : nb > 0 ? 0.25 * nb / bright : Ex * float3(0.075, 0.08, 0.09);
// Cracks and gaps between slabs count among the spots; dust in a lit street is never as black as they are.
dark = max(dark, Ex * float3(0.32, 0.29, 0.26));
bright = nb > 0 ? max(nb / bright - dark, 0) / max(L.z, 0.2) : min(SunCol.rgb * 0.4, Ex * float3(0.24, 0.225, 0.20)); // nothing sunny in sight: a dull cloud, never a glowing one
const int N = 20;
float ds = len / N, jit = InterleavedGradientNoise(Parameters.SvPosition.xy, View.StateFrameIndexMod8);
float cosa = dot(d, L), phase = 0.6 * F.hg(cosa, 0.58) + 0.55 * F.hg(cosa, -0.12);
float3 sum = 0; float tr = 1;
float3 lamp = LampAt.xyz - At.xyz; lamp = float3(dot(lamp, XL), dot(lamp, YL), dot(lamp, ZL));
for (int i = 0; i < N; i++) {
  float s = (i + jit) * ds, t = s < L1 ? t0 + s : m1 + s - L1;
  float3 p = o + d * t;
  float den = F.at(Vol, VolSampler, p, true, mode);
  if (den < 1e-5) continue;
  // Never a wall in front of the lens or of the hero's back.
  den *= saturate((t - 90) / 420);
  float tau = den * F.H * 0.34 + F.at(Vol, VolSampler, p + L * F.H * 0.45, false, mode) * F.H * 0.95;
  float over = F.at(Vol, VolSampler, p + U * F.H * 0.34, false, mode) * F.H * 0.7 + den * F.H * 0.22;
  float sunlit = (0.66 * exp(-tau) + 0.34 * exp(-tau * 0.2)) * phase;
  // Which parts of the cloud stand in the sun: sixteen rays traced when the effect began.
  float2 g = saturate(p.xy / Tone.w * 0.5 + 0.5) * 3; int2 gi = min(int2(g), 2); float2 gf = g - gi;
  sunlit *= lerp(lerp(rows[gi.y][gi.x], rows[gi.y][gi.x + 1], gf.x), lerp(rows[gi.y + 1][gi.x], rows[gi.y + 1][gi.x + 1], gf.x), gf.y);
  float3 to = lamp - p; float away = dot(to, to) / max(LampAt.w * LampAt.w, 1);
  float3 lit = bright * sunlit + dark * (0.30 + 0.95 * exp(-over)) + Ex * LampCol.rgb * F.sq(saturate(1 - away));
  float al = 1 - exp(-den * ds);
  sum += tr * al * lit; tr *= 1 - al;
  if (tr < 0.015) break;
}
return float4(sum * Tone.rgb, 1 - tr);"""
    whole = m.custom(4, DUST, WP=m.node("WorldPosition"), Eye=m.node("CameraPositionWS"), SceneZ=m.node("SceneDepth"), PixZ=m.node("PixelDepth"), Vol=m.noise(), Ex=m.unit(0.88), **m.eyes(),
                     At=m.vector4("At", 0, 0, 0, 0), Nrm=m.vector4("Nrm", 0, 0, 1, 0), Form=m.vector4("Form", 300, 200, 80, 0.3), Look=m.vector4("Look", 0.06, 0.4, 0, 0),
                     Tone=m.vector4("Tone", 0.30, 0.25, 0.2, 800), SunDir=m.vector4("SunDir", 0.3, 0.4, 0.85, 0), SunCol=m.vector4("SunCol", 3, 2.8, 2.5, 0),
                     LampAt=m.vector4("LampAt", 0, 0, 0, 1), LampCol=m.vector4("LampCol", 0, 0, 0, 0), **{"S%d" % i: m.vector4("Shade%d" % i, 1, 1, 1, 1) for i in range(4)})
    m.split(whole)
    m.done()

# ---- light. UV1 = kind, seed; UV2.x = brightness; vertex alpha fades. ------------------------------------------------------------------------
# 0 line   1 turbulent sheath (UV.x in metres)   2 glint   3 upright sliver   4 spark (red = temperature, UV.x 1 at the head)
if make("M_EnBeam"):
    m = Mat("M_EnBeam", B.BLEND_ADDITIVE, SM.MSM_UNLIT)
    glow = m.custom(3, HOT + """float k = K.x, y = UV.y * 2 - 1, yy = y * y; float3 c = 0, white = lerp(V.rgb, 1, 0.82);
if (k < 0.5) c = V.rgb * (exp2(-7 * yy) * 0.16 + exp2(-34 * yy) * 0.9) + white * exp2(-220 * yy) * 9;
else if (k < 1.5) {
  // Drawn out along the shot: a jet, not lightning.
  float4 n = Vol.SampleLevel(VolSampler, float3(UV.x * 0.075 - T * 3.1, y * 0.20 + K.y, T * 0.7 + K.y), 0);
  float w = y + (n.a - 0.5) * 0.55;
  float4 q = Vol.SampleLevel(VolSampler, float3(UV.x * 0.13 - T * 5.2, w * 0.62 + K.y * 2, T * 1.1 + K.y * 3), 0);
  float f = pow(saturate(1 - abs(q.b - 0.5) * 5), 3), g = pow(saturate(1 - abs(n.b - 0.5) * 6), 3), env = exp2(-6 * w * w) * (1 - smoothstep(0.6, 1, abs(y)));
  c = (V.rgb * (f * 1.7 + g * 1.3 + 0.10 * n.r) + white * f * g * 5) * env; }
else if (k < 2.5) { float2 p = UV * 2 - 1; float r = dot(p, p); c = (V.rgb * (exp2(-11 * r) * 0.09 + exp2(-70 * r) * 0.6) + white * exp2(-700 * r) * 10) * (1 - smoothstep(0.4, 1, r)); }
else if (k < 3.5) {
  float n = Vol.SampleLevel(VolSampler, float3(K.y, UV.x * 0.8, K.y * 7 + T * 1.5), 0).b, ends = smoothstep(0, 0.1, UV.x) * smoothstep(1, 0.9, UV.x);
  c = (V.rgb * (exp2(-4 * yy) * 0.55 + exp2(-16 * yy) * 1.6) + white * exp2(-60 * yy) * 5 * smoothstep(0.46, 0.7, n)) * ends; }
else if (k < 4.5) c = Hot.at(V.r) * exp2(-7 * yy) * smoothstep(0, 0.55, UV.x) * (1 - smoothstep(0.8, 1, abs(y)));
else c = V.rgb * (exp2(-7 * yy) * 0.22 + exp2(-40 * yy) * 1.3);
return c * V.a * K2.x * lerp(0.15, 1, saturate((Far - Near) / 10));""", UV=m.uv(), K=m.uv(1), K2=m.uv(2), V=m.vertex(), T=m.node("Time"), Near=m.node("PixelDepth"), Far=m.node("SceneDepth"), Vol=m.noise())
    m.out(m.exposed(glow), "EMISSIVE_COLOR")
    m.done()

# ---- bent air. UV1 = kind (0 curved shell, 1 shimmer), strength ----------------------------------------------------------------------------------
if make("M_EnAir"):
    m = Mat("M_EnAir", B.BLEND_ADDITIVE, SM.MSM_UNLIT, refraction_method=unreal.RefractionMode.RM_2D_OFFSET)
    m.out(m.node("Constant3Vector", constant=unreal.LinearColor(0, 0, 0, 0)), "EMISSIVE_COLOR")
    m.out(m.custom(2, """float2 off;
if (K.x < 0.5) { float nv = abs(dot(N, C)); off = float2(dot(N, View.ViewRight), dot(N, View.ViewUp)) * nv * (1 - nv * nv) * 2.6 * smoothstep(0, 0.25, UV.y) * smoothstep(1, 0.75, UV.y); }
else { float y = UV.y * 2 - 1; float4 n = Vol.SampleLevel(VolSampler, float3(UV.x * 0.55 - T * 2.6, y * 0.35, T * 0.9), 0), k = Vol.SampleLevel(VolSampler, float3(UV.x * 1.7 - T * 4.1, y * 0.9, T * 1.7 + 0.4), 0);
  off = (float2(n.a, n.b) - 0.5 + (float2(k.b, k.a) - 0.5) * 0.6) * exp2(-5 * y * y) * (1 - smoothstep(0.7, 1, abs(y))); }
return off * K.y * V.a * min(1.6, 420 / max(Near, 60)) * saturate((Near - 40) / 120);""", UV=m.uv(), K=m.uv(1), V=m.vertex(), N=m.node("VertexNormalWS"), C=m.node("CameraVectorWS"), T=m.node("Time"), Near=m.node("PixelDepth"), Vol=m.noise()), "REFRACTION")
    m.done()

# ---- what comes down the walls. UV1 = kind (0 veil, 1 grit), seed; UV = across, down -------------------------------------------------------------
if make("M_EnVeil"):
    m = Mat("M_EnVeil", B.BLEND_ALPHA_COMPOSITE, SM.MSM_UNLIT)
    m.split(m.custom(4, PROBE + """float al; float x = UV.x * 2 - 1;
if (K.x > 0.5) al = (1 - x * x) * smoothstep(0, 0.3, UV.y) * smoothstep(1, 0.6, UV.y);
else {
  float4 n = Vol.SampleLevel(VolSampler, float3(UV.x * 0.55 + K.y, UV.y * 0.30 - T * 0.36, K.y * 3 + T * 0.03), 0);
  float4 k = Vol.SampleLevel(VolSampler, float3(UV.x * 2.1 + n.a * 0.2, UV.y * 0.55 - T * 0.85, K.y * 5), 0);
  al = saturate(n.r * 1.5 + k.r * 0.7 - 0.95) * (1 - smoothstep(0.25, 1, abs(x + (n.b - 0.5) * 0.6))) * smoothstep(0, 0.12, UV.y) * (1 - smoothstep(0.35, 1, UV.y)); }
al = saturate(al * V.a) * saturate((Far - Near) / 14);
if (al < 0.002) return 0;
// Lit like the wall it runs down.
float2 at = SvPositionToBufferUV(Parameters.SvPosition), e = 14 * View.BufferSizeAndInvSize.zw;
float3 light = 5 / (1 / (Pr.e(at) + 0.001 * Ex) + 1 / (Pr.e(at + e) + 0.001 * Ex) + 1 / (Pr.e(at - e) + 0.001 * Ex) + 1 / (Pr.e(at + e * float2(1, -1)) + 0.001 * Ex) + 1 / (Pr.e(at + e * float2(-1, 1)) + 0.001 * Ex));
return float4(V.rgb * min(light, Ex * 3) * al, al);""", **m.eyes(), UV=m.uv(), K=m.uv(1), V=m.vertex(), T=m.node("Time"), Near=m.node("PixelDepth"), Far=m.node("SceneDepth"), Vol=m.noise(), Ex=m.unit()))
    m.done()

# ---- torn street. Vertex red: 0 the old surface, 0.5 a sheet of paper, 1 a broken edge; green: shade --------------------------------------------
if make("M_EnPlate"):
    m = Mat("M_EnPlate", B.BLEND_OPAQUE, SM.MSM_DEFAULT_LIT, tangent_space_normal=False)
    street = m.node("TextureObjectParameter", parameter_name="Street", texture=unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    look = m.custom(3, """if (V.r < 0.25) { float3 c = lerp(0.11, Street.SampleLevel(StreetSampler, UV, 0).rgb, Has); float rim = saturate((1 - V.g) / 0.16);
  // Ground to powder along the cracks.
  return lerp(c, float3(0.15, 0.135, 0.115), saturate(rim * rim * (Vol.SampleLevel(VolSampler, float3(UV * 9, 0.6), 0).r * 1.8 - 0.35)) * 0.6); }
if (V.r > 0.75) {
  float a = Vol.SampleLevel(VolSampler, float3(UV * float2(0.42, 0.5), V.g), 0).g, b = Vol.SampleLevel(VolSampler, float3(UV * float2(1.3, 1.6), V.g + 0.3), 0).g;
  // Stones set in tar.
  return lerp(float3(0.022, 0.020, 0.019), float3(0.17, 0.155, 0.14), smoothstep(0.52, 0.72, a) * 0.7 + smoothstep(0.6, 0.8, b) * 0.5) * (0.5 + 0.7 * V.g); }
float row = frac(UV.y * 24), col = frac(UV.x * 3), word = Vol.SampleLevel(VolSampler, float3(UV.x * 2.4, floor(UV.y * 24) * 0.171, V.g), 0).g;
float ink = step(0.3, row) * step(row, 0.75) * step(0.06, col) * step(col, 0.94) * step(0.42, word) * step(0.05, UV.x) * step(UV.x, 0.95) * step(0.16, UV.y) * step(UV.y, 0.95);
ink = max(ink, step(0.05, UV.y) * step(UV.y, 0.11) * step(0.1, UV.x) * step(UV.x, 0.8));
return lerp(float3(0.52, 0.50, 0.455), 0.06, ink * 0.75);""", UV=m.uv(), V=m.vertex(), Street=street, Has=m.scalar("Has", 0), Vol=m.noise())
    m.out(look, "BASE_COLOR")
    # Joints, gravel and paint edges stand up out of the picture again.
    m.out(m.custom(3, """float3 n = N * Parameters.TwoSidedSign; float near = saturate(700 / max(Near, 1));
if (V.r < 0.25) { const float e = 1.0 / 1024; const float3 l = float3(0.3, 0.6, 0.1);
  float du = dot(Street.SampleLevel(StreetSampler, UV + float2(e, 0), 0).rgb - Street.SampleLevel(StreetSampler, UV - float2(e, 0), 0).rgb, l);
  float dv = dot(Street.SampleLevel(StreetSampler, UV + float2(0, e), 0).rgb - Street.SampleLevel(StreetSampler, UV - float2(0, e), 0).rgb, l);
  n += float3(dv, -du, 0) * 5 * Has + float3(Vol.SampleLevel(VolSampler, float3(UV * 30, 0.3), 0).bg - 0.5, 0) * 0.45 * near; }
else if (V.r > 0.75) n += (Vol.SampleLevel(VolSampler, float3(UV * float2(0.9, 1.1), V.g), 0).rgb - 0.5) * 1.1 * near;
return normalize(n);""", UV=m.uv(), V=m.vertex(), N=m.node("VertexNormalWS"), Near=m.node("PixelDepth"), Street=street, Has=m.scalar("Has", 0), Vol=m.noise()), "NORMAL")
    m.out(m.node("Constant", r=0.88), "ROUGHNESS")
    m.out(m.node("Constant", r=0.3), "SPECULAR")
    m.done()

# ---- the dirt under the plates (decal). Front = how far the wave has got, 0..1 of the decal ---------------------------------------------------------
if make("M_EnBed"):
    m = Mat("M_EnBed", B.BLEND_TRANSLUCENT, SM.MSM_DEFAULT_LIT, two_sided=False, domain=unreal.MaterialDomain.MD_DEFERRED_DECAL)
    BED = """float2 p = UV * 2 - 1; float r = length(p);
float4 n = Vol.SampleLevel(VolSampler, float3(p * 0.9 + Seed, Seed), 0), g = Vol.SampleLevel(VolSampler, float3(p * 4.7, Seed + 0.5), 0);
float mask = saturate((0.90 + (n.r - 0.5) * 0.34 - r) * 20) * saturate((Front - r) * 25) * Fade;
"""
    pins = dict(UV=m.uv(), Seed=m.scalar("Seed", 0), Front=m.scalar("Front", 1), Fade=m.scalar("Fade", 1), Vol=m.noise())
    m.out(m.custom(3, BED + "return lerp(float3(0.020, 0.017, 0.015), float3(0.115, 0.098, 0.082), g.g * g.g + 0.35 * n.b) + 0 * mask;", **pins), "BASE_COLOR")
    m.out(m.node("Constant", r=0.97), "ROUGHNESS")
    m.out(m.custom(1, BED + "return mask + 0 * g.r;", **pins), "OPACITY")
    m.out(m.exposed(m.custom(3, BED + """if (mask <= 0.001 || Heat <= 0.001) return 0;
float lag = (Front - r) / 0.34, band = exp(-lag * lag) + 0.4 * exp(-r * r * 30);
return float3(1, 0.79, 0.54) * Heat * Heat * band * (0.4 + 4.5 * g.b * g.b) * mask * 1.6;""", Heat=m.scalar("Heat", 0), **pins)), "EMISSIVE_COLOR")
    m.done()

# ---- where the beam or the blade went in (decal). Heat 1 is white -------------------------------------------------------------------------------
if make("M_EnHot"):
    m = Mat("M_EnHot", B.BLEND_TRANSLUCENT, SM.MSM_DEFAULT_LIT, two_sided=False, domain=unreal.MaterialDomain.MD_DEFERRED_DECAL)
    SPOT = """float2 p = (UV * 2 - 1); float4 n = Vol.SampleLevel(VolSampler, float3(p * 0.42 + Seed, Seed), 0), g = Vol.SampleLevel(VolSampler, float3(p * 1.9, Seed + 0.5), 0);
p += (float2(n.a, n.b) - 0.5) * 0.45; float r = length(p);
"""
    pins = dict(UV=m.uv(), Seed=m.scalar("Seed", 0), Vol=m.noise())
    fade = m.scalar("Fade", 1)
    m.out(m.custom(3, SPOT + "return lerp(0.012, 0.05, g.r * g.r).xxx + 0 * r;", **pins), "BASE_COLOR")
    m.out(m.custom(1, SPOT + "return lerp(0.30, 0.85, saturate(r * 2)) + 0 * g.r;", **pins), "ROUGHNESS")
    m.out(m.custom(1, SPOT + "return saturate(1.25 - r * 1.75 + (n.r - 0.5) * 0.7) * Fade;", Fade=fade, **pins), "OPACITY")
    m.out(m.exposed(m.custom(3, SPOT + HOT + "float t = Heat * 1.12 - r * r * (2.6 + 2.2 * (1 - Heat)) - (1 - Heat) * (0.55 - 0.5 * g.b) * 0.8; return Hot.at(t) * Fade * 1.2;", Heat=m.scalar("Heat", 0), Fade=fade, **pins)), "EMISSIVE_COLOR")
    m.done()

# ---- stones and slag. Per instance: 0 temperature, 1 paleness ----------------------------------------------------------------------------------
if make("M_EnRubble"):
    m = Mat("M_EnRubble", B.BLEND_OPAQUE, SM.MSM_DEFAULT_LIT, two_sided=False, used_with_instanced_static_meshes=True, used_with_nanite=True)
    pos, heat, pale = m.local(SPACE.TRANSFORMPOSSOURCE_INSTANCE), m.node("PerInstanceCustomData", data_index=0, const_default_value=0.0), m.node("PerInstanceCustomData", data_index=1, const_default_value=0.4)
    pins = dict(L=pos, H=heat, Vol=m.noise())
    m.out(m.custom(3, """float4 n = Vol.SampleLevel(VolSampler, L / 95, 0), g = Vol.SampleLevel(VolSampler, L / 34 + 0.3, 0);
return lerp(float3(0.030, 0.028, 0.027), float3(0.30, 0.275, 0.24), saturate(Pale * (0.6 + 0.6 * n.r) + (g.g - 0.55) * 0.5)) * lerp(1, 0.25, saturate(H * 3));""", Pale=pale, **pins), "BASE_COLOR")
    m.out(m.custom(1, "return lerp(0.93, 0.4, saturate(H * 2)) + 0 * L.x * Vol.SampleLevel(VolSampler, L, 0).r;", **pins), "ROUGHNESS")
    m.out(m.node("Constant", r=0.3), "SPECULAR")
    m.out(m.exposed(m.custom(3, HOT + "float n = Vol.SampleLevel(VolSampler, L / 60, 0).b; return Hot.at(H * (0.72 + 0.5 * n)) * step(0.02, H);", **pins)), "EMISSIVE_COLOR")
    m.done()

# ---- a body in upright slices. Cut 0 whole .. 1 gone; Way = where the slices are drawn to, Drag how far; Ink = how solid they are --------------------
if make("M_EnPhase"):
    m = Mat("M_EnPhase", B.BLEND_ALPHA_COMPOSITE, SM.MSM_UNLIT, two_sided=True, used_with_skeletal_mesh=True)
    SLICE = """struct FS { float h(float n) { return frac(sin(n * 127.1 + 3.7) * 43758.5453); } } S;
float3 side = normalize(cross(float3(0, 0, 1), Way.xyz)); float3 l = P - At.xyz; float u = dot(l, side) / 1.7, id = floor(u), f = frac(u), h = S.h(id);
"""
    pins = dict(P=m.still(), At=m.vector4("At", 0, 0, 0, 0), Way=m.vector4("Way", 1, 0, 0, 0))
    cut, drag = m.scalar("Cut", 0), m.scalar("Drag", 0)
    m.out(m.custom(3, SLICE + "float go = saturate((Cut * 1.35 - h * 0.35) * 1.2); return Way.xyz * (Drag * go * go * (0.35 + 0.65 * S.h(id + 31))) + float3(0, 0, (S.h(id + 7) - 0.5) * 34 * go) + 0 * f;", Cut=cut, Drag=drag, **pins), "WORLD_POSITION_OFFSET")
    m.split(m.custom(4, SLICE + """float z = l.z / 26 + h * 9 + T * (h - 0.5) * 6, piece = S.h(floor(z) + id * 17), keep = step(Cut, piece * 0.72 + h * 0.28 + 0.001);
float rim = pow(1 - abs(dot(normalize(N), C)), 2.5), line_ = exp2(-60 * (f - 0.5) * (f - 0.5)), burn = smoothstep(0.24, 0.0, piece * 0.72 + h * 0.28 - Cut) * saturate(Cut * 8);
float3 blue = float3(0.10, 0.30, 1.0), hot = float3(0.72, 0.86, 1);
float3 c = blue * (rim * 1.1 + line_ * 0.7 * burn) + hot * line_ * burn * 3 * piece + hot * rim * burn * 0.8;
// The camera flies through what stays behind: gone before it gets there.
float clear = saturate((Near - 170) / 260); clear *= clear;
float solid = Ink * keep * smoothstep(0.5, 0.42, abs(f - 0.5)) * clear;
return float4((c * Light * keep * clear) * Ex + float3(0.010, 0.013, 0.022) * solid * (0.4 + rim), solid);""", N=m.node("VertexNormalWS"), C=m.node("CameraVectorWS"), T=m.node("Time"), Near=m.node("PixelDepth"), Cut=cut, Light=m.scalar("Light", 1), Ink=m.scalar("Ink", 0), Ex=m.unit(), **pins))
    m.done()

# ---- space bent round a held object ----------------------------------------------------------------------------------------------------------------
if make("M_EnShell"):
    m = Mat("M_EnShell", B.BLEND_ADDITIVE, SM.MSM_UNLIT, two_sided=False, refraction_method=unreal.RefractionMode.RM_2D_OFFSET)
    pins = dict(N=m.node("VertexNormalWS"), C=m.node("CameraVectorWS"), T=m.node("Time"), Vol=m.noise())
    power = m.scalar("Power", 1)
    m.out(m.custom(2, """float nv = saturate(dot(N, C)); float4 a = Vol.SampleLevel(VolSampler, N * 0.21 + float3(0, 0, -T * 0.05), 0), b = Vol.SampleLevel(VolSampler, N * 0.26 + float3(T * 0.04, 0, T * 0.09), 0);
float2 off = float2(dot(N, View.ViewRight), dot(N, View.ViewUp)) * nv * (1 - nv * nv) * -2.3 * (0.6 + 0.8 * a.b) * smoothstep(1.0, 0.72, nv);
return (off + (float2(b.a, b.b) - 0.5) * 0.45 * smoothstep(0, 0.4, nv) * smoothstep(1.0, 0.6, nv)) * 0.10 * Power * min(1.6, 420 / max(Near, 60));""", Power=power, Near=m.node("PixelDepth"), **pins), "REFRACTION")
    m.out(m.exposed(m.custom(3, """float nv = saturate(dot(N, C)), edge = pow(1 - nv, 2.2) * smoothstep(0, 0.18, nv);
float4 w = Vol.SampleLevel(VolSampler, N * 0.16 + float3(0, T * 0.02, -T * 0.06), 0);
float2 k = (float2(w.a, w.b) - 0.5) * 0.12;
float a = Vol.SampleLevel(VolSampler, N * 0.05 + float3(k.x + T * 0.012, k.y, -T * 0.02), 0).g, b = Vol.SampleLevel(VolSampler, N * 0.05 + float3(0.3 - k.y, k.x - T * 0.015, 0.4), 0).g;
// Light folded into threads, as on the floor of a pool.
float lines = pow(saturate((min(1 - a, 1 - b) - 0.5) * 3), 2) * 1.6;
return (float3(0.30, 0.78, 0.82) * edge * smoothstep(0.45, 0.8, w.b) * 0.05 + float3(0.62, 0.92, 0.95) * lines * (0.04 + edge * 0.55)) * Power * lerp(0.2, 1, saturate((Far - Near) / 30));""",
        Power=power, Near=m.node("PixelDepth"), Far=m.node("SceneDepth"), **pins)), "EMISSIVE_COLOR")
    m.done()

# ---- the blade ---------------------------------------------------------------------------------------------------------------------------------------
if make("M_EnBlade"):
    m = Mat("M_EnBlade", B.BLEND_OPAQUE, SM.MSM_DEFAULT_LIT, two_sided=False, used_with_nanite=True)
    pins = dict(L=m.local(SPACE.TRANSFORMPOSSOURCE_LOCAL), V=m.vertex(), Vol=m.noise())
    BRUSH = "float r = length(L.xy); float n = Vol.SampleLevel(VolSampler, float3(r * 0.42, atan2(L.y, L.x) * 0.06, 0.3), 0).b, g = Vol.SampleLevel(VolSampler, L / 21, 0).b;\n"
    m.out(m.custom(3, BRUSH + "return lerp(lerp(float3(0.40, 0.41, 0.43), float3(0.72, 0.73, 0.75), V.b + V.r), float3(0.035, 0.037, 0.042), V.g) * (0.72 + 0.5 * n);", **pins), "BASE_COLOR")
    m.out(m.custom(1, BRUSH + "return lerp(0.92, 0.35, V.g) + 0 * n;", **pins), "METALLIC")
    m.out(m.custom(1, BRUSH + "return saturate(lerp(0.30, 0.55, V.g) + (n - 0.5) * 0.25 + (g - 0.5) * 0.12);", **pins), "ROUGHNESS")
    m.out(m.exposed(m.custom(3, HOT + BRUSH + "return Hot.at(V.r * V.r * Heat * (0.75 + 0.4 * g)) * 0.8 + 0 * n;", Heat=m.scalar("Heat", 0), **pins)), "EMISSIVE_COLOR")
    m.done()
