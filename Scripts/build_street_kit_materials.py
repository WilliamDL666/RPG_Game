"""Builds the materials of the street kit in /Game/City/Street and imports their textures (painted by make_street_textures.py).

M_St_Solid      everything opaque: painted metal, zinc, stainless, plastic, iron, concrete and wood, told apart by UV3.x (see street_shapes.py)
M_St_Print      signs, screens and lamps from one atlas; UV3.y = light, scaled by Night in MPC_City, below zero it burns by day too
M_St_Ad         lit posters, instances MI_St_AdA..D (2:3) and MI_St_AdWide, MI_St_AdWideB (billboard)
M_SignalLens    instances MI_SignalRed / Amber / Green: glows while PerInstanceCustomData 0 equals Lens (0 red, 1 amber, 2 green)
M_St_PedLens    PerInstanceCustomData 0: 0 hand, 1 blinking hand and countdown, 2 walking figure
M_St_Stairwell  a stair shaft seen through a flat quad, for pavements without a hole
M_St_Glass, M_St_Leaf

  .\\Scripts\\test\\go.ps1 -Mats build_street_kit_materials.py,import_street_kit.py"""
import os

import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/City/Street", unreal.MaterialProperty
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt/City/Street/Textures/")
CITY = unreal.load_asset("/Game/City/MPC_City")
B, SM, ST = unreal.BlendMode, unreal.MaterialShadingModel, unreal.MaterialSamplerType

T = {}
for name in ("Grunge", "Grain", "Relief", "Print", "Lens", "AdA", "AdB", "AdC", "AdD", "AdWide", "AdWideB"):
    asset, color = "T_St_" + name, name.startswith(("Print", "Ad"))
    if not os.path.exists(SRC + asset + ".png"):
        unreal.log_warning("HeroVerse: no " + asset)
        continue
    task = unreal.AssetImportTask()
    for k, v in dict(filename=SRC + asset + ".png", destination_path=FOLDER + "/Textures", destination_name=asset, automated=True, replace_existing=True, save=False).items():
        task.set_editor_property(k, v)
    tools.import_asset_tasks([task])
    tex = T[name] = unreal.load_asset(FOLDER + "/Textures/" + asset)
    tex.set_editor_property("srgb", color)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
    if name == "Print":   # signs stay crisp a little longer
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SHARPEN2)
    eal.save_loaded_asset(tex)


class Mat:
    def __init__(self, name, blend=None, shading=None, two_sided=False, nanite=True):
        path = FOLDER + "/" + name
        self.name = name
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        if blend: self.m.set_editor_property("blend_mode", blend)
        if shading: self.m.set_editor_property("shading_model", shading)
        self.m.set_editor_property("two_sided", two_sided)
        self.m.set_editor_property("used_with_instanced_static_meshes", True)
        self.m.set_editor_property("used_with_nanite", nanite)
        self.y = 0

    def node(self, kind, **props):
        self.y += 90
        n = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(self, src, dst, pin):
        src, out = src if isinstance(src, tuple) else (src, "")
        assert mel.connect_material_expressions(src, out, dst, pin), (self.name, pin)

    def scalar(self, name, value): return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def vector(self, name, *value): return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value))

    def uv(self, i): return self.node("TextureCoordinate", coordinate_index=i)

    def night(self): return self.node("CollectionParameter", collection=CITY, parameter_name="Night")

    def texture(self, name, at, param=None):
        color = name.startswith(("Print", "Ad"))
        kind = "TextureSampleParameter2D" if param else "TextureSample"
        n = self.node(kind, texture=T[name], sampler_type=ST.SAMPLERTYPE_COLOR if color else ST.SAMPLERTYPE_LINEAR_COLOR, sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        if param: n.set_editor_property("parameter_name", param)
        self.link(at, n, "UVs" if "UVs" in [str(x) for x in mel.get_material_expression_input_names(n)] else "Coordinates")
        return n

    def custom(self, size, code, more=(), **inputs):
        """HLSL; more = extra outputs as (name, size)."""
        kind = lambda s: getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % s)
        c = self.node("Custom", code=code, output_type=kind(size), description=self.name)
        pins = []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        c.set_editor_property("inputs", pins)
        extra = []
        for name, s in more:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", kind(s))
            extra.append(o)
        if extra: c.set_editor_property("additional_outputs", extra)
        for name, src in inputs.items():
            self.link(src, c, name)
        return c

    def out(self, src, key, pin=""):
        assert mel.connect_material_property(src, pin, getattr(P, "MP_" + key)), (self.name, key)

    def done(self):
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        unreal.log("HeroVerse: built " + self.name)
        return self.m


def instance(name, parent, scalars=(), vectors=(), textures=()):
    path = FOLDER + "/" + name
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in scalars: mel.set_material_instance_scalar_parameter_value(mi, k, v)
    for k, v in vectors: mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    for k, v in textures: mel.set_material_instance_texture_parameter_value(mi, k, v)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)


# ---- the one material that dresses nearly everything
m = Mat("M_St_Solid")
uv0, vc, chance = m.uv(0), m.node("VertexColor"), m.node("PerInstanceRandom")
near = m.custom(2, "return UV * 0.5 + R * float2(3.7, 5.3);", UV=uv0, R=chance)
far = m.custom(2, "return UV * 0.13 + R * float2(7.1, 2.9) + 0.31;", UV=uv0, R=chance)
g1, g2, grain, relief = m.texture("Grunge", near), m.texture("Grunge", far), m.texture("Grain", uv0), m.texture("Relief", uv0)
place = m.node("LocalPosition")
solid = m.custom(3, """D0.y = 1 - D0.y; D1.y = 1 - D1.y; Fin.y = 1 - Fin.y;   // the FBX importer turns V over
float f = floor(Fin.x + 0.01), rough = (Fin.x - f) / 0.95, wear = Fin.y;
float3 paint = pow(abs(V), 2.2), c = paint;
float e = min(min(D0.x, D0.y), min(D1.x, D1.y));
float edge = exp2(-e / (0.35 + 1.1 * G2.r)), wall = saturate(1 - abs(N.z) * 1.5);
float worn = wear * (0.8 + 0.5 * R);
float k = worn * (0.72 * edge + 0.09 * smoothstep(0.6, 1, G2.r)), chip = 0, metal = 0, spec = 0.5;
float3 rust = lerp(float3(0.16, 0.055, 0.020), float3(0.050, 0.026, 0.016), G1.r);
float2 bump = (Rel.ba - 0.502) * 2;
if (f < 0.5) {                                  // paint: chips along the edges, rust creeping out of them, runs below
  chip = smoothstep(1 - k, 1.05 - k, G1.g);
  float halo = smoothstep(1 - k * 1.7, 1 - k, G1.g);
  c = lerp(paint, dot(paint, 0.333) * 0.5 + paint * 0.6, 0.25 * G2.r);
  c = lerp(c, rust, halo * 0.45);
  c = lerp(c, lerp(0.20, rust, smoothstep(0.30, 0.60, G1.r)), chip);
  c *= 1 - 0.45 * G1.b * wall * smoothstep(0.45, 0.95, G2.r) * saturate(worn * 1.6);
  metal = chip * 0.4; bump *= 0.30 + 0.5 * chip; rough += 0.2 * chip + 0.10 * (G1.a - 0.5);
} else if (f < 1.5) {                           // zinc: crystals, and the chalky bloom of age
  float bloom = 0.45 * smoothstep(0.55, 1, G2.r) * (0.5 + G1.r);
  c = lerp(paint * (0.78 + 0.38 * Gr.b), 0.36, bloom);
  metal = 0.78 - 0.7 * bloom; rough += 0.20 * (Gr.b - 0.5) + 0.3 * bloom; bump *= 0.12;
} else if (f < 2.5) {                           // stainless: brushed, with the smears of hands and rain
  c = paint * (0.90 + 0.16 * Gr.g);
  metal = 1; rough += 0.20 * (Gr.g - 0.5) + 0.20 * smoothstep(0.45, 0.9, G1.r) * (0.4 + G1.b); bump *= 0.05;
} else if (f < 3.5) {                           // plastic, rubber, cloth
  c = paint * (0.92 + 0.12 * G1.a); bump *= 0.10; rough += 0.12 * (G1.r - 0.5);
} else if (f < 4.5) {                           // iron: rust in the hollows, polished where shoes and tyres pass
  c = lerp(lerp(paint * 0.8, rust, 0.6 * smoothstep(0.45, 0.95, G1.r)), 0.38, edge * worn * 0.85);
  metal = 0.35 + 0.5 * edge * worn; rough = lerp(rough, 0.32, edge * worn); bump *= 0.55;
} else if (f < 5.5) {                           // concrete and stone
  c = paint * (0.50 + 0.72 * Gr.a) * (1 - 0.30 * G1.b * wall * G2.r);
  c = lerp(c, c * 1.35 + 0.03, edge * worn * step(0.5, G1.g));
  rough += 0.1 * (Gr.a - 0.5); spec = 0.35;
} else {                                        // wood, silvering as it ages
  c = paint * (0.36 + 1.0 * Gr.r);
  c = lerp(c, dot(c, 0.333) * float3(1.12, 1.08, 1.0), worn * (0.35 + 0.5 * G2.r));
  bump = (Rel.rg - 0.502) * 1.7; rough += 0.12 * (0.5 - Gr.r); spec = 0.35;
}
// Dirt: in the corners, splashed up from the pavement, dust on top.
float splash = L.z < -2 ? 0 : exp2(-max(L.z, 0) / 16) * (0.25 + 0.9 * G1.r) * wall;
float dirt = saturate(1.2 * (1 - A) * (0.40 + 0.95 * G1.r) + 0.42 * splash + 0.13 * G2.r * G2.r);
c = lerp(c, c * 0.30 + float3(0.026, 0.022, 0.018), dirt * 0.82);
float dust = saturate(N.z * 1.6 - 0.6) * (0.10 + 0.32 * G1.r) * (f > 1.5 && f < 2.5 ? 0.35 : 1);
c = lerp(c, float3(0.17, 0.155, 0.135), dust);
rough = lerp(rough * (0.84 + 0.32 * G1.r), 0.92, saturate(dirt * 0.8 + dust));
Metal = metal * (1 - saturate(dirt * 0.8 + dust));
Rough = clamp(rough, 0.09, 1);
Spec = spec * (1 - 0.5 * dirt);
Norm = float3(bump, 1);
Shade = lerp(0.45, 1, A);
return max(c, 0.004);""", (("Metal", 1), ("Rough", 1), ("Spec", 1), ("Norm", 3), ("Shade", 1)),
                 V=(vc, ""), A=(vc, "A"), D0=m.uv(1), D1=m.uv(2), Fin=m.uv(3), G1=(g1, "RGBA"), G2=(g2, "RGBA"), Gr=(grain, "RGBA"), Rel=(relief, "RGBA"),
                 N=m.node("VertexNormalWS"), L=place, R=chance)
m.out(solid, "BASE_COLOR")
for pin, key in (("Metal", "METALLIC"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Norm", "NORMAL"), ("Shade", "AMBIENT_OCCLUSION")):
    m.out(solid, key, pin)
m.done()

# ---- print and light
m = Mat("M_St_Print")
vc = m.node("VertexColor")
art = m.texture("Print", m.uv(0))
dirt = m.texture("Grunge", m.custom(2, "return L.xy / 210 + float2(L.z / 260, L.z / 190);", L=m.node("LocalPosition")))
ink = m.custom(3, """Fin.y = 1 - Fin.y;   // the FBX importer turns V over
float3 c = Art * pow(abs(V), 2.2);
float d = saturate((1 - A) * 0.9 + 0.30 * G.b * G.r + 0.12 * G.r) * (abs(Fin.y) > 0.01 ? 0.35 : 1);
Rough = lerp(Fin.x * (0.8 + 0.4 * G.r), 0.85, d * 0.7);
float dark = lerp(Boost, LampBoost, smoothstep(12, 20, abs(Fin.y)));   // signs stay readable, bare lamps may dazzle
Glow = c * (max(Fin.y, 0) * Night * dark + max(-Fin.y, 0) * lerp(DayBoost, dark, Night)) * lerp(0.5, 1, saturate(dot(N, E)));   // milk glass is dimmer at its rim: globes look round
return lerp(c, c * 0.35 + 0.012, d * 0.8);""", (("Rough", 1), ("Glow", 3)), Art=(art, "RGB"), V=(vc, ""), A=(vc, "A"), G=(dirt, "RGBA"), Fin=m.uv(3), N=m.node("VertexNormalWS"), E=m.node("CameraVectorWS"), Night=m.night(), Boost=m.scalar("Boost", 0.3), LampBoost=m.scalar("LampBoost", 1.0), DayBoost=m.scalar("DayBoost", 1.0))
m.out(ink, "BASE_COLOR")
m.out(ink, "ROUGHNESS", "Rough")
m.out(ink, "EMISSIVE_COLOR", "Glow")
m.done()

# ---- lit posters behind glass
if "AdA" in T:
    m = Mat("M_St_Ad")
    uv = m.uv(0)
    art = m.texture("AdA", uv, "Ad")
    ink = m.custom(3, """float2 q = UV * 2 - 1;
float even = 1.08 - 0.22 * dot(q * q, float2(0.6, 0.9));     // the tubes behind the sheet are brightest in the middle
Glow = Art * even * lerp(Day, Dark, Night);
return Art * 0.8;""", (("Glow", 3),), Art=(art, "RGB"), UV=uv, Night=m.night(), Day=m.scalar("DayLight", 0.5), Dark=m.scalar("NightLight", 3.2))
    m.out(ink, "BASE_COLOR")
    m.out(ink, "EMISSIVE_COLOR", "Glow")
    m.out(m.scalar("Gloss", 0.14), "ROUGHNESS")
    m.out(m.scalar("Shine", 0.5), "SPECULAR")
    parent = m.done()
    for name in ("AdA", "AdB", "AdC", "AdD", "AdWide", "AdWideB"):
        if name in T:
            wide = "Wide" in name
            instance("MI_St_" + name, parent, [("Gloss", 0.6 if wide else 0.12), ("Shine", 0.12 if wide else 0.5), ("DayLight", 0.0 if wide else 0.35), ("NightLight", 0.55 if wide else 1.1)], (), [("Ad", T[name])])

# ---- signal lenses
m = Mat("M_SignalLens")
state = m.node("PerInstanceCustomData", data_index=0, const_default_value=0.0)
dots = m.texture("Lens", m.custom(2, "return UV * 1.0;", UV=m.uv(0)))
lens = m.custom(3, """float2 p = (UV - 0.5) * 2.13;
float on = step(abs(State - Lens), 0.5), r = dot(p, p);
float hot = exp2(-1.3 * r);
float3 c = Tone.rgb * (0.35 + 0.65 * F.a) * (0.45 + 0.9 * hot) + pow(saturate(Tone.rgb + 0.25), 2) * hot * hot * 0.35;
Glow = on * c * lerp(Day, Dark, Night) + (1 - on) * Tone.rgb * 0.004;
return lerp(Tone.rgb * 0.045 * (0.4 + F.a) + 0.004, 0.02, on);""", (("Glow", 3),), UV=m.uv(0), State=state, Lens=m.scalar("Lens", 0.0), Tone=m.vector("Tone", 1, 0.02, 0.01, 1), F=(dots, "RGBA"),
                Night=m.night(), Day=m.scalar("DayLight", 26.0), Dark=m.scalar("NightLight", 16.0))
m.out(lens, "BASE_COLOR")
m.out(lens, "EMISSIVE_COLOR", "Glow")
m.out(m.node("Constant", r=0.16), "ROUGHNESS")
lens = m.done()
for i, (name, tone) in enumerate((("Red", (1, 0.018, 0.008)), ("Amber", (1, 0.36, 0.01)), ("Green", (0.01, 1, 0.42)))):
    instance("MI_Signal" + name, lens, [("Lens", float(i))], [("Tone", (*tone, 1))])

m = Mat("M_St_PedLens")
state = m.node("PerInstanceCustomData", data_index=0, const_default_value=0.0)
glyph = m.texture("Lens", m.uv(0))
lens = m.custom(3, """float s = round(State), beat = step(frac(T * 0.95), 0.5);
float hand = s < 0.5 ? 1 : s < 1.5 ? beat : 0, count = s > 0.5 && s < 1.5 ? 1 - beat : 0, man = s > 1.5 ? 1 : 0;
float3 orange = float3(1, 0.23, 0.02), white = float3(0.95, 0.98, 1);
float faint = max(F.r, F.g) * 0.006;
Glow = (orange * (F.r * hand + F.b * count) + white * F.g * man * 0.8) * lerp(Day, Dark, Night) + faint;
return 0.012;""", (("Glow", 3),), F=(glyph, "RGBA"), State=state, T=m.node("Time"), Night=m.night(), Day=m.scalar("DayLight", 20.0), Dark=m.scalar("NightLight", 9.0))
m.out(lens, "BASE_COLOR")
m.out(lens, "EMISSIVE_COLOR", "Glow")
m.out(m.node("Constant", r=0.22), "ROUGHNESS")
m.done()

# ---- the stair shaft behind a flat quad. Same numbers as WELL in blender_build_street_kit.py; Unreal's Y runs the other way.
m = Mat("M_St_Stairwell")
eye = m.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_INSTANCE)   # not local: the pieces are instances
m.link(m.node("CameraVectorWS"), eye, "")
well = m.custom(3, """const float W = 86, Y0 = 242, Y1 = -250, R = 17, S = 27, K = 18, Back = Y1 - 260, Low = -R * K;
float3 p = float3(L.x, -L.y, 0), d = normalize(float3(-Eye.x, Eye.y, -abs(Eye.z) - 0.02));
float t = (d.x > 0 ? W - p.x : -W - p.x) / (abs(d.x) < 1e-4 ? 1e-4 : d.x), u;
int kind = 0;
if (d.y > 0) { u = (Y0 - p.y) / d.y; if (u < t) { t = u; kind = 1; } }
else { u = (Back - p.y) / min(d.y, -1e-4); if (u < t) { t = u; kind = 1; }
       u = (Y1 - p.y) / min(d.y, -1e-4); if (u < t && p.z + d.z * u > -46) { t = u; kind = 2; } }
u = Low / d.z; if (u < t && p.y + d.y * u < Y0 - S * K) { t = u; kind = 3; }
float along = 0;
[loop] for (int i = 0; i < 18; i++) {
  u = -R * (i + 1) / d.z; float y = p.y + d.y * u - (Y0 - S * (i + 1));
  if (u < t && y >= 0 && y <= S) { t = u; kind = 4; along = y; }
  u = (Y0 - S * i - p.y) / (abs(d.y) < 1e-4 ? 1e-4 : d.y); float z = p.z + d.z * u + R * (i + 1);
  if (d.y > 0 && u > 0 && u < t && z >= 0 && z <= R) { t = u; kind = 5; along = z; } }
float3 q = p + d * t, c;
float2 w = kind == 0 ? q.yz : q.xz;
if (kind < 2) {   // white tiles, a teal band, the steel rail running down with the steps
  float2 g = abs(frac(w / float2(15, 7.6) + float2(0.5 * fmod(floor(w.y / 7.6) + 400, 2), 0)) - 0.5);
  float grout = max(smoothstep(0.47, 0.49, g.x), smoothstep(0.44, 0.475, g.y));
  float id = frac(sin(dot(floor(w / float2(15, 7.6)), float2(12.99, 78.23))) * 43758.5);
  c = lerp(float3(0.44, 0.44, 0.40) * (0.78 + 0.22 * id), 0.11, grout);
  // Hands, shoes and leaking water: without the dirt the shaft reads as a white board lying in the pavement.
  float above = q.z - max((q.y - Y0) / S * R, Low), run = frac(sin(floor(w.x / 7 + 0.6 * sin(w.y * 0.03)) * 91.7) * 43758.5);
  c *= lerp(float3(0.30, 0.28, 0.24), 1, smoothstep(-5, 75, above)) * (1 - 0.45 * smoothstep(0.62, 1, run) * smoothstep(-150, 0, q.z));
  c = lerp(c, float3(0.02, 0.20, 0.20), step(abs(q.z - Low - 150), 6) * step(q.y, Y0 - 200));
  float rail = q.z - (max((q.y - Y0) / S * R, Low) + 84);
  if (kind == 0) { c = lerp(c, 0.34, step(abs(rail), 2.4)); c *= 1 - 0.5 * smoothstep(9, 2, abs(rail + 6)) * step(rail, -2.4); }
} else if (kind == 2) {   // the beam over the passage: concrete behind a black enamel strip with the white line of the station signs
  c = 0.17 * (0.8 + 0.2 * exp2(q.z / 20));
  if (abs(q.z + 24) < 15 && abs(q.x) < 80) c = abs(q.z + 13) < 0.9 ? 0.45 : 0.014;
}
else {
  float n = frac(sin(dot(floor(q.xy * 1.7), float2(12.99, 78.23))) * 43758.5);
  c = float3(0.20, 0.19, 0.18) * (0.85 + 0.25 * n) * (0.75 + 0.25 * cos(q.x / W * 1.4));
  if (kind == 4) { c = lerp(c, float3(0.52, 0.34, 0.03), step(abs(along - 6.5), 1.6)); c = lerp(c, 0.13, step(along, 4.2)); c *= 0.55 + 0.45 * smoothstep(S, S - 6, along); }
  if (kind == 5) c *= 0.7 + 0.3 * along / R; }
// Daylight fades with depth; tubes on the ceiling of the passage light it from below, day and night.
float sky = exp2(q.z / 48) * saturate((q.y - Y1 + 90) / 130);
float a = length(q - float3(clamp(q.x, -55, 55), Y1 - 60, -52)), b = length(q - float3(clamp(q.x, -55, 55), Y1 - 180, -52));
float tube = 9000 / (a * a + 3500) + 9000 / (b * b + 3500);
Glow = c * float3(0.88, 0.96, 1) * tube * Lamp * (kind == 2 ? 0.12 : 1);     // the tubes hang behind the beam
return c * sky;""", (("Glow", 3),), L=m.node("LocalPosition"), Eye=eye, Lamp=m.scalar("Lamp", 0.26))
m.out(well, "BASE_COLOR")
m.out(well, "EMISSIVE_COLOR", "Glow")
m.out(m.node("Constant", r=0.9), "ROUGHNESS")
m.out(m.node("Constant", r=0.1), "SPECULAR")
m.done()

# ---- shelter glass: nearly clear, brighter at a glance, wiped by hand
m = Mat("M_St_Glass", B.BLEND_TRANSLUCENT, SM.MSM_DEFAULT_LIT, nanite=False)
m.m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
dirt = m.texture("Grunge", m.uv(0))
edge = m.node("Fresnel", exponent=4.0, base_reflect_fraction=0.04)
pane = m.custom(3, """float smear = 0.10 * smoothstep(0.5, 1, G.r) + 0.10 * G.b * G.r;
Alpha = saturate(0.10 + 0.55 * F + smear);
Rough = 0.05 + 0.5 * smear;
return lerp(float3(0.05, 0.075, 0.07), 0.25, saturate(smear * 3));""", (("Alpha", 1), ("Rough", 1)), G=(dirt, "RGBA"), F=edge)
m.out(pane, "BASE_COLOR")
m.out(pane, "OPACITY", "Alpha")
m.out(pane, "ROUGHNESS", "Rough")
m.out(m.node("Constant", r=0.6), "SPECULAR")
m.done()

# ---- leaves
m = Mat("M_St_Leaf", None, SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
vc = m.node("VertexColor")
leaf = m.custom(3, """float3 c = pow(abs(V), 2.2);
float rib = 1 - 0.25 * smoothstep(0.10, 0.0, abs(UV.x - 0.5));
Through = c * float3(1.1, 1.25, 0.5) * 0.8;
return c * rib * lerp(0.35, 1, A);""", (("Through", 3),), V=(vc, ""), A=(vc, "A"), UV=m.uv(0))
m.out(leaf, "BASE_COLOR")
m.out(leaf, "SUBSURFACE_COLOR", "Through")
m.out(m.node("Constant", r=0.55), "ROUGHNESS")
m.done()
