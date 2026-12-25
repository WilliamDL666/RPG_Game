"""Builds the materials of the car interiors in /Game/City/Cars/Cab and imports their three textures (make_cab_textures.py).

M_Cab           every surface inside: vertex red / 32 is the finish (FINISH in blender_build_cabs.py), green its tone, blue how much daylight
                reaches the point, alpha the shade in corners. MI_Cab_<Model> holds the colours of a model.
M_CabDisplay    the instrument pane, drawn by the shader. Speed (km/h, below zero = reverse), Charge 0..1, Boost 0..1,
                Night 0..1 (below zero = follow the city's clock). The map is the real one: it reads where the car stands and which way it looks.
                MI_CabDisplay_<Model> holds the size of the pane.

  HV_BATCH=build_cab_materials.py   (see import_batch.py; run before import_cabs.py)
"""
import json
import os

import unreal

ROOT_ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
_path = os.path.join(ROOT_, "Scripts", "build_car_materials.py")
if not os.path.exists(_path):       # a work copy without it: the one beside the linked SourceArt
    _path = os.path.join(os.path.dirname(os.path.realpath(os.path.join(ROOT_, "SourceArt"))), "Scripts", "build_car_materials.py")
exec(compile(open(_path, encoding="utf-8").read().split("# ---- the sign atlas")[0], _path, "exec"))     # the Mat class and NOISE
FOLDER = "/Game/City/Cars/Cab"
SRC = os.path.join(ROOT_, "SourceArt", "City", "Cars", "Cab").replace("\\", "/")


def picture(name, kind):
    task = unreal.AssetImportTask()
    for k, v in dict(filename=SRC + "/" + name + ".png", destination_path=FOLDER, destination_name=name, automated=True, replace_existing=True, save=False).items():
        task.set_editor_property(k, v)
    tools.import_asset_tasks([task])
    t = unreal.load_asset(FOLDER + "/" + name)
    t.set_editor_property("srgb", False)
    t.set_editor_property("compression_settings", kind)
    t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    t.set_editor_property("never_stream", True)       # small, and always seen from very near
    eal.save_loaded_asset(t)
    return t


HIDE = picture("T_CabHide", unreal.TextureCompressionSettings.TC_BC7)
WEAVE = picture("T_CabWeave", unreal.TextureCompressionSettings.TC_BC7)
GLYPHS = picture("T_CabGlyphs", unreal.TextureCompressionSettings.TC_GRAYSCALE)


def sampled(m, texture, uv):
    n = m.node("TextureSample", texture=texture, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    assert mel.connect_material_expressions(uv, "", n, "UVs"), (m.name, texture.get_name())
    return m.custom(4, "return float4(C, A);", C=(n, "RGB"), A=(n, "A"))


AVENUES, STREETS = (-36500, -19500, 8400, 25400), (-17500, -10000, 267, 12000, 21500)       # as in plan_manhattan.py
LANES = ((-10600, -16150, -11350), (-1800, -16150, -11350), (-11000, 13350, 20150), (-2200, 13350, 20150), (-28300, -16150, -11350), (-28300, 13350, 20150), (16900, -16150, -11350), (16900, 13350, 20150))
roads = "\n".join(["r = min(r, abs(w.x - (%d.0)) - 900);" % a for a in AVENUES] + ["r = min(r, abs(w.y - (%d.0)) - 900);" % a for a in STREETS]
                  + ["r = min(r, max(abs(w.x - (%d.0)) - 420, max(%d.0 - w.y, w.y - (%d.0))));" % q for q in LANES])

# ---- everything but the pane
m = Mat("M_Cab")
V, UV, depth, L = m.vertex(), m.node("TextureCoordinate", coordinate_index=0), m.node("PixelDepth"), m.place()
side = m.turned(m.node("VertexNormalWS"), "WORLD", "INSTANCE")
# The baked shade sits in the corners of the mesh: on black gloss its falloff would show as teeth, on pillar cloth as blotches.
ID = "int id = (int)floor(V.r * 32 + 0.5);\nif (id == 8) V.a = max(V.a, 0.85); else if (id == 5) V.a = lerp(V.a, 0.95, 0.45);\n"
# How large the grain is differs by finish: tiles per metre.
hide = sampled(m, HIDE, m.custom(2, ID + "return UV * (id < 2 ? 21 : id == 6 ? 7 : id == 11 ? 1.6 : 9.0);", V=V, UV=UV))
cloth = sampled(m, WEAVE, m.custom(2, ID + "return UV * (id == 4 ? 13 : id == 5 ? 27 : id == 16 ? 21 : id == 6 ? 5 : 2.3);", V=V, UV=UV))
night = m.night()
shared = dict(V=V, UV=UV, H=hide, W=cloth, Depth=depth, Seat=m.vector("Seat", 0.23, 0.105, 0.05, 0.0), Strip=m.vector("Strip", 0.10, 0.055, 0.03, 0.0))
HEAD = ID + """float px = Depth / (View.ViewToClip[0][0] * View.ViewSizeAndInvSize.x * 0.5) / 100;   // metres to a pixel
bool woven = Seat.a > 0.5, brushed = Strip.a > 0.5;
// Holes: punched leather every 3.4 mm, the loudspeaker's grille every 2.2 mm. x = hole, yz = its slope.
float3 hole = 0;
[branch] if (id == 17 || (id == 4 && !woven)) {
  float step_ = id == 17 ? 0.0022 : 0.0034, r = id == 17 ? 0.34 : 0.165;
  float2 g = UV / step_; g.x += frac(floor(g.y) * 0.5); float2 f = frac(g) - 0.5; float d = length(f), a = saturate(1.6 - px / step_ * 3);
  hole.x = lerp(r * r * 3.14, saturate((r - d) / max(px / step_, 0.03) + 0.5), a);
  hole.yz = f / max(d, 0.01) * smoothstep(r + 0.12, r, d) * smoothstep(r - 0.16, r, d) * a; }
"""
base = m.custom(4, NOISE + HEAD + """float3 c = Upper.rgb; float rough = 0.6, cloud = H.a - 0.5, mark = W.a;
if (id == 0) { rough = 0.60 + 0.10 * cloud; }
else if (id == 1) { c = Upper.rgb * 1.3; rough = 0.60 + 0.10 * cloud; }
else if (id == 2) { c = Upper.rgb * 1.15 * lerp(0.75, 1, H.b); rough = lerp(0.60, 0.44, H.b) + 0.08 * cloud; }
else if (id == 3) { c = Seat.rgb * lerp(0.62, 1, H.b) * (1 + 0.16 * cloud); rough = lerp(0.62, 0.42, H.b) + 0.08 * cloud; }
else if (id == 4) {
  if (woven) { c = Seat.rgb * 0.95 * lerp(0.45, 1.08, W.b); rough = 0.92; }
  else { c = Seat.rgb * 0.90 * lerp(0.62, 1, H.b) * lerp(1, 0.10, hole.x); rough = lerp(0.50, 0.95, hole.x); } }
else if (id == 5) { c = Roof.rgb * lerp(0.72, 1.05, W.b); rough = 0.95; }
else if (id == 6) { float n = N.fbm(float3(UV * 900, 3)); c = Upper.rgb * 1.3 * lerp(0.55, 1.35, n) + 0.010 * saturate(cloud * 3); rough = 1; }
else if (id == 7) { c = Thread.rgb; rough = 0.72; }
else if (id == 8) { c = 0.0055 + 0.012 * mark; rough = 0.09 + 0.30 * mark; }
else if (id == 9) { c = float3(0.50, 0.505, 0.515); rough = 0.27 + 0.10 * mark; }
else if (id == 10) { c = 0.80; rough = 0.06 + 0.15 * mark; }
else if (id == 11) {
  float2 q = abs(Side.y) > 0.7 ? L.xz : L.yz;   // centimetres from the mesh itself (texture coordinates are too coarse for a grain), which runs along the door and the dashboard
  if (brushed) { c = Strip.rgb; rough = 0.30 + 0.14 * lerp(0.5, N.n(float3(q.x * 0.35, q.y * 30, 2)), saturate(0.00013 / px - 0.4)); }
  else {
    float w = q.y * 0.8 + 3.2 * N.fbm(float3(q.x * 0.035, q.y * 0.30, 5)), ring = 0.62 * N.n(float3(q.x * 0.05, w * 2.1, 1)) + 0.38 * lerp(0.5, N.n(float3(q.x * 0.09, w * 4.6, 6)), saturate(0.0014 / px - 0.5)),
      fine = lerp(0.5, N.n(float3(q.x * 0.22, w * 7, 8)), saturate(0.0007 / px - 0.5));      // every layer fades before its lines are narrower than three pixels, else they break into blocks
    float pore = smoothstep(0.60, 0.80, N.n(float3(q.x * 1.1, q.y * 12, 3))) * saturate(0.00033 / px - 0.5);
    c = Strip.rgb * lerp(0.40, 1.55, saturate(ring * 1.5 - 0.25)) * lerp(0.80, 1.15, fine) * (1 - 0.55 * pore); rough = 0.36 + 0.22 * pore + 0.08 * cloud; } }
else if (id == 12) { c = 0.017; rough = 0.80; }
else if (id == 13) { c = V.g > 0.5 ? float3(0.62, 0.62, 0.60) : float3(0.20, 0.22, 0.24); rough = 0.30; }
else if (id == 14) { c = 0.86; rough = 0.02; }
else if (id == 15) { c = 0.62; rough = 0.45; }
else if (id == 16) { c = 0.028 * lerp(0.5, 1.2, W.b); rough = 0.70; }
else if (id == 17) { c = lerp(0.045, 0.002, hole.x); rough = lerp(0.42, 1, hole.x); }
else if (id == 19) { c = 0.002; rough = 0.06; }
else { c = 0.004; rough = 0.85; }
return float4(c * lerp(0.55, 1, smoothstep(0.05, 0.75, V.a)), saturate(rough));""", Upper=m.vector("Upper", 0.022, 0.023, 0.026, 1), Roof=m.vector("Roof", 0.36, 0.35, 0.33, 1), Thread=m.vector("Thread", 0.40, 0.20, 0.10, 1), L=L, Side=side, **shared)
m.out(m.part(base, "rgb"), "BASE_COLOR")
m.out(m.part(base, "a"), "ROUGHNESS")
m.out(m.custom(1, ID + "return id == 9 ? 0.92 : id == 10 || id == 14 ? 1 : id == 11 && Strip.a > 0.5 ? 0.9 : id == 17 ? 0.35 : 0;", V=V, Strip=shared["Strip"]), "METALLIC")
m.out(m.custom(1, ID + "return (id == 8 ? 0.36 : id < 2 ? 0.22 : id == 19 ? 0.30 : id == 5 || id == 6 || id == 18 || (id == 4 && Seat.a > 0.5) ? 0.12 : id == 12 || id == 16 ? 0.22 : 0.36) * smoothstep(0.0, 0.5, V.a);", V=V, Seat=shared["Seat"]), "SPECULAR")
m.out(m.custom(3, HEAD + """float2 h = H.rg * 2 - 1, w = W.rg * 2 - 1, n = 0;
if (id < 2) n = h * 0.32;
else if (id == 2 || id == 3) n = h * 0.42;
else if (id == 4) n = woven ? w * 0.60 : h * 0.42 + hole.yz * 0.8;
else if (id == 5) n = w * 0.45;
else if (id == 6) n = h * 0.5 + w * 0.5;
else if (id == 16) n = w * 0.35;
else if (id == 17) n = hole.yz * 0.7;
return normalize(float3(n, 1));""", **shared), "NORMAL")
# Lumen sees a car's thin roof only roughly: the baked share of open sky keeps the footwells and the roof lining dark.
m.out(m.custom(1, ID + "return saturate(V.a * lerp(Inner, 1, smoothstep(0, 0.34, V.b)));", V=V, Inner=m.scalar("DarkestCorner", 0.30)), "AMBIENT_OCCLUSION")
# The inner mirror is the picture of a camera at the back, as modern cars have it. It is drawn from the plan of the streets: the canyon behind, its houses,
# the road with its lines, the sky. (Lumen's own reflection shows only blots through the small rear window, and a second view of the city would cost milliseconds.)
where, bump = m.node("WorldPosition"), m.node("PixelNormalWS")
behind = m.custom(3, NOISE + ID + """
#if LUMEN_CARD_CAPTURE
return 0;
#else
[branch] if (id != 19) return 0;
struct FR { float d(float2 w) { float r = 1e6;
  """ + roads + """
  return r; } } Road;
float3 R = reflect(normalize(P - Eye), normalize(Face)); R = normalize(Back + (R - Back) * 1.8);      // a wider picture than plain glass would give
float len = max(length(R.xy), 1e-3), slope = R.z / len; float2 d = R.xy / len;
float t = 0; [loop] for (int i = 0; i < 32; i++) { float s = 440 - Road.d(P.xy + d * t); if (s < 6 || t > 42000) break; t += max(s, 30); }
float2 w = P.xy + d * t; float r0 = Road.d(w), z = P.z + slope * t;
bool flat_ = abs(Road.d(w + float2(40, 0)) - r0) > abs(Road.d(w + float2(0, 40)) - r0);      // a wall that looks east or west
float u = flat_ ? w.y : w.x, lot = floor(u / 2300), across = floor((flat_ ? w.x : w.y) / 2600 + 0.5);
float h = N.h(float3(lot, across, 3)), h2 = N.h(float3(lot, across, 9)), tall = 1300 + 6500 * h * h, grain = t * 0.0011 / max(abs(flat_ ? d.x : d.y), 0.03);
float3 haze = lerp(float3(0.60, 0.70, 0.82), float3(0.040, 0.055, 0.090), Night);
float3 c = lerp(haze * 1.08, lerp(float3(0.20, 0.38, 0.72), float3(0.010, 0.018, 0.045), Night), saturate(R.z * 1.7));
if (t < 42000 && z < tall) {
  float3 stone = h2 < 0.34 ? float3(0.27, 0.15, 0.11) : h2 < 0.7 ? float3(0.36, 0.33, 0.28) : float3(0.13, 0.17, 0.21);
  float2 q = float2(u / 320, z / 370), f = abs(frac(q) - 0.5); float k = saturate(110 / grain - 0.4);
  float win = lerp(0.36, step(f.x, 0.27) * step(f.y, 0.33), k), lit = lerp(0.35, step(0.62, N.h(float3(floor(q), lot))), k);
  if (z < 420) { win = 0.75; lit = 0.8; }
  c = stone * (flat_ ? 0.75 : 1.15) * lerp(1, 0.42, win) * lerp(1, 0.07, Night) + win * lit * Night * float3(0.80, 0.52, 0.25) * 0.55;
  c = lerp(c, haze, 1 - exp(-t / 45000)); }
if (slope < 0) { float g = max(P.z, 1) / -slope; if (g < t) {
  w = P.xy + d * g; r0 = Road.d(w); float a = r0 + 900, wide = g * 0.0011;
  float3 k = r0 > 0 ? float3(0.36, 0.35, 0.33) : float3(0.15, 0.155, 0.16) * (0.85 + 0.3 * N.fbm(float3(w / 260, 1)));
  k = lerp(k, float3(0.62, 0.42, 0.05), saturate((9 - abs(a - 14)) / max(wide, 1) + 0.5) * saturate(26 / wide));
  k = lerp(k, 0.62, saturate((7 - abs(a - 640)) / max(wide, 1) + 0.5) * saturate(20 / wide));
  c = lerp(k * lerp(1, 0.16, Night), haze, 1 - exp(-g / 45000)); } }
c = lerp(c, c * c * 2.1, 0.45);      // glass and a tinted rear window take the paleness out
return c * lerp(0.85, 0.75, Night);
#endif""", V=V, P=where, Eye=m.node("CameraPositionWS"), Night=night,
                  Face=m.turned(m.part(m.vector("MirrorFace", -0.93, 0.30, -0.18, 0), "rgb"), "INSTANCE", "WORLD"), Back=m.turned(m.node("Constant3Vector", constant=unreal.LinearColor(-0.9995, 0, -0.030, 1)), "INSTANCE", "WORLD"))
# What the eye still makes out in the shade of the cabin: a soft light from the windows that the picture's exposure does not swallow.
light = m.custom(3, ID + """if (id == 13) return V.g > 0.5 ? Lamps * float3(1, 0.86, 0.68) : Glow.rgb * lerp(0.10, 0.75, Night) * Glow.a;
if (id == 15) return lerp(0.015, 0.22, Night) * float3(0.85, 0.93, 1);
if (id == 19) return Behind;
#if LUMEN_CARD_CAPTURE
return 0;
#else
if (id == 10 || id == 14) return 0;
float open = lerp(0.58, 1, smoothstep(0, 0.40, V.b)) * V.a * (0.72 + 0.28 * Nw.z);
if (id == 9 || (id == 11 && Strip.a > 0.5)) open *= 0.42;      // metal lives from what it mirrors, else it looks like white plastic
return (min(Base.rgb, 0.45) + 0.024) * open * lerp(Day, Late, Night) * float3(0.96, 1.0, 1.05);
#endif""", V=V, Night=night, Glow=m.vector("Glow", 0.10, 0.55, 0.95, 1), Lamps=m.scalar("ReadingLamps", 0.0), Behind=behind, Strip=shared["Strip"], Base=base, Nw=bump, Day=m.scalar("ShadeDay", 0.62), Late=m.scalar("ShadeNight", 0.48))
m.out(m.held(light), "EMISSIVE_COLOR")
CAB = m.done()

# ---- the pane. Centimetres on the glass: x from the driver's middle to the passenger, y up from the middle.
m = Mat("M_CabDisplay")
UV, L, depth = m.node("TextureCoordinate", coordinate_index=0), m.place(), m.node("PixelDepth")
dark = m.custom(1, "return Own < -0.5 ? City : saturate(Own);", Own=m.scalar("Night", -1.0), City=m.night())
where = m.custom(3, "return W - T;", W=m.node("WorldPosition"), T=m.turned(L, "INSTANCE", "WORLD"))
ahead = m.turned(m.node("Constant3Vector", constant=unreal.LinearColor(1, 0, 0, 0)), "INSTANCE", "WORLD")
glyph = m.node("TextureObject", texture=GLYPHS, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
draw = m.custom(3, NOISE + """struct FP {
  Texture2D T; SamplerState S; float px;   // px: centimetres to a pixel
  float icon(float2 p, float2 c, float size, int i) {     // one sign of the atlas, its cell size centimetres wide
    float2 q = (p - c) / size + 0.5; if (any(q < 0.01) || any(q > 0.99)) return 0;
    q.y = 1 - q.y; float d = T.SampleLevel(S, (float2(i % 8, i / 8) + q) / float2(8, 4), 0).r - 0.5;
    return saturate(0.5 + d * 32.0 / 128.0 * size / px); }
  // A whole number, its last digit's middle at c when Right, else centred on c.
  float number(float2 p, float2 c, float size, float v, bool right) {
    int k = (int)floor(max(v, 0) + 0.5), n = k > 99 ? 3 : k > 9 ? 2 : 1; float w = size * 0.545, o = 0;
    float x = right ? c.x : c.x + (n - 1) * 0.5 * w;
    [loop] for (int i = 0; i < n; i++) { o = max(o, icon(p, float2(x - i * w, c.y), size, k % 10)); k /= 10; }
    return o; }
  float rect(float2 p, float2 c, float2 h, float r) { float2 q = abs(p - c) - h + r; float d = length(max(q, 0)) + min(max(q.x, q.y), 0) - r; return d; }
  float fill(float d) { return saturate(0.5 - d / px); }
  float line_(float d, float w) { return saturate(0.5 + (w * 0.5 - abs(d)) / px) * saturate(w / px + 0.25); }
};
FP F; F.T = Tex; F.S = TexSampler;
float2 p = float2(UV.x, 1 - UV.y) * 100;
F.px = max(length(ddx(p)), length(ddy(p))) * 0.75 + 1e-4;
float hh = Span.z, x0 = Span.x, x1 = Span.y;
float3 white = float3(0.86, 0.93, 1.0), cool = Accent.rgb, warm = float3(1.0, 0.42, 0.08), c;
// Ground: a deep blue that lifts a little behind the instruments.
c = lerp(float3(0.0035, 0.0055, 0.0090), float3(0.010, 0.020, 0.034), exp(-dot(p / float2(20, 6), p / float2(20, 6))));
c *= 1 - 0.5 * saturate(abs(p.y) / hh - 0.4);

// ---- driver: speed in the middle, gear on the left, charge and range on the right, boost underneath
float v = abs(Speed), bo = saturate(Boost), ch = saturate(Charge);
float3 dial = lerp(white, lerp(cool, warm, 0.75), bo * 0.55);
c += dial * F.number(p, float2(0, 0.95), 8.2, v, false);
c += white * 0.45 * F.icon(p, float2(0, -2.35), 2.7, 10);
float back = Speed < -0.5;
[loop] for (int g = 0; g < 4; g++) {      // P R N D
  bool on = g == (back > 0.5 ? 1 : 3);
  float2 q = float2(-16.4 + g * 1.9, 2.3);
  c += (on ? (back > 0.5 ? warm : cool) * 1.3 : white * 0.16) * F.icon(p, q, on ? 2.7 : 2.2, 13 + g); }
c += float3(0.10, 0.85, 0.35) * Dark * 0.8 * F.icon(p, float2(-16.2, -0.5), 1.9, 20);
c += white * 0.22 * F.icon(p, float2(-13.6, -0.5), 1.8, 23);
c += white * 0.22 * F.icon(p, float2(-11.0, -0.5), 1.8, 22);
float low = smoothstep(0.22, 0.12, ch);
float3 juice = lerp(cool, warm * 1.1, low);
float cell = F.rect(p, float2(13.6, 2.35), float2(3.5, 0.95), 0.45);
c += white * 0.40 * F.line_(cell, 0.09);
c += white * 0.40 * F.fill(F.rect(p, float2(17.45, 2.35), float2(0.16, 0.42), 0.1));
float lit = F.fill(F.rect(p, float2(13.6, 2.35), float2(3.22, 0.68), 0.25)) * step(p.x, 10.38 + 6.44 * ch) * step(0.10, frac((p.x - 10.38) / 0.644));
c += juice * 0.85 * lit;
c += white * 0.95 * F.number(p, float2(12.5, -0.15), 2.9, ch * 100, true) + white * 0.45 * F.icon(p, float2(14.2, -0.18), 2.0, 11);
c += white * 0.45 * F.number(p, float2(12.5, -2.15), 2.2, ch * 480, true) + white * 0.30 * F.icon(p, float2(14.3, -2.20), 2.1, 12);
// Boost: a row of fine bars that grow and warm towards the end.
float bx = (p.x + 10.0) / 20.0, seg = frac(bx * 40), tall = lerp(0.22, 0.62, saturate(bx));
float bar = step(0, bx) * step(bx, 1) * saturate((0.30 - abs(seg - 0.5)) * 0.5 / F.px + 0.5) * saturate((tall - abs(p.y + 4.05 - tall + 0.35)) / F.px + 0.5);
float full = step((floor(bx * 40) + 0.5) / 40, bo);
c += bar * lerp(white * 0.07, lerp(cool, warm, saturate(bx * 1.5 - 0.35)) * 1.25, full);
c += lerp(white * 0.25, warm * 1.2, step(0.02, bo)) * F.icon(p, float2(-11.6, -3.95), 1.5, 18);

// ---- the map: heading up, the car in its lower third
float m0 = 21.5, m1 = min(x1 - 1.3, 61);
[branch] if (m1 - m0 > 12 && p.x > m0 - 1 && p.x < m1 + 1) {
  float2 mid = float2((m0 + m1) * 0.5, 0), half_ = float2((m1 - m0) * 0.5, hh - 0.75);
  float frame = F.rect(p, mid, half_, 1.1), in_ = F.fill(frame);
  float2 q = p - mid - float2(0, -half_.y * 0.42);
  float scale = 2100, wp = F.px * scale;
  float2 fwd = normalize(Ahead.xy + 1e-5), rgt = float2(-fwd.y, fwd.x), w = Where.xy + (fwd * q.y + rgt * q.x) * scale;
  float r = 1e6;
  """ + roads + """
  float park = max(max(-14900 - w.x, w.x + 10200), max(900 - w.y, w.y - 5200));   // the plaza
  // Houses: lots of different depth and brightness, set back from the kerb.
  float2 lot = floor(w / float2(2350, 2700)), in_lot = frac(w / float2(2350, 2700));
  float h = N.h(float3(lot, 7)), gap = min(min(in_lot.x, 1 - in_lot.x) * 2350, min(in_lot.y, 1 - in_lot.y) * 2700);
  float house = saturate((gap - 130) / wp + 0.5) * saturate((r - 520) / wp + 0.5) * step(0.10, h);
  float3 k = float3(0.012, 0.020, 0.030);
  k = lerp(k, lerp(float3(0.020, 0.034, 0.052), float3(0.040, 0.066, 0.098), h), house);
  k = lerp(k, float3(0.012, 0.055, 0.038), saturate(-park / wp + 0.5) * saturate(r / wp));
  float road = saturate(0.5 - (r - 60) / wp);
  k = lerp(k, float3(0.105, 0.135, 0.170), road);
  k += cool * 0.30 * saturate(1 - abs(q.x) / 0.32) * step(0, q.y) * road * (0.55 + 0.45 * step(0.5, frac(q.y * 0.9)));      // the way ahead
  k += float3(0.05, 0.06, 0.07) * saturate(0.5 - (abs(r + 900) - 26) / wp) * step(0.5, frac((w.x + w.y) / 900)) * road;
  float halo = exp(-dot(q, q) * 0.55);
  k += cool * halo * 0.35;
  k = lerp(k, white * 1.1, F.icon(q, 0, 2.5, 21));
  k *= 1 - 0.45 * saturate((abs(p.x - mid.x) - half_.x + 4) / 4);
  c = lerp(c, k, in_);
  c += white * 0.10 * F.line_(frame, 0.07); }

// ---- the passenger's side: the skyline in quiet bars, lit after dark
[branch] if (x1 > 72 && p.x > 63) {
  float e = saturate((p.x - 63) / 6) * saturate((x1 - 1.0 - p.x) / 5), sky = saturate((p.y + hh) / (2 * hh));
  float3 k = lerp(lerp(float3(0.030, 0.062, 0.092), float3(0.070, 0.030, 0.020), Dark), float3(0.006, 0.010, 0.018), pow(sky, 0.7));
  [loop] for (int i = 0; i < 3; i++) {
    float wide = 1.05 + 0.45 * i, u = p.x / wide + i * 3.7, id = floor(u), hgt = 0.18 + 0.60 * N.h(float3(id, i, 2)) * (1 - 0.18 * i), top = -hh + 2 * hh * hgt;
    float in_ = saturate((top - p.y) / F.px + 0.5) * saturate((0.5 - abs(frac(u) - 0.5) - 0.05) * wide / F.px + 0.5);
    float2 cellw = float2(frac(u) * 5, (p.y + hh) * 3.0), ce = abs(frac(cellw) - 0.5);
    float win = step(0.62, N.h(float3(floor(cellw) + id * 9, i))) * step(ce.x, 0.28) * step(ce.y, 0.25);
    k = lerp(k, lerp(float3(0.022, 0.040, 0.060), float3(0.006, 0.010, 0.017), i / 2.0) + win * lerp(cool * 0.03, float3(0.42, 0.25, 0.10), Dark) * (0.4 + 0.3 * i), in_); }
  c = lerp(c, k, e); }
return c * lerp(Day, After, Dark);""", Tex=glyph, UV=UV, Where=where, Ahead=ahead, Dark=dark, Speed=m.scalar("Speed", 0.0), Charge=m.scalar("Charge", 0.82), Boost=m.scalar("Boost", 0.0),
                Span=m.vector("Span", -26, 100, 5.3, 0), Accent=m.vector("Accent", 0.10, 0.62, 1.0, 1), Day=m.scalar("DayLevel", 1.15), After=m.scalar("NightLevel", 0.55))
m.out(m.held(draw), "EMISSIVE_COLOR")
m.out(m.custom(3, "return 0;"), "BASE_COLOR")
m.out(m.scalar("GlassRough", 0.05), "ROUGHNESS")
m.out(m.scalar("GlassShine", 0.22), "SPECULAR")          # coated against reflections
PANE = m.done()

# ---- the windscreen: a breath of dust where the wipers do not reach. Not lit, one layer, nothing in the wiped field, so that the street is never veiled.
m = Mat("M_CabGlass", SM.MSM_UNLIT, B.BLEND_TRANSLUCENT)
m.m.set_editor_property("two_sided", True)
V, UV, dark = m.vertex(), m.node("TextureCoordinate", coordinate_index=0), m.night()
grime = m.custom(1, NOISE + """struct FW { float z(float2 p, float4 w, float deg) {
  float2 q = p - w.xy, k = w.zw - w.xy; float L = length(k); k /= max(L, 1e-3); float2 e = sign(deg) * float2(-k.y, k.x);
  float d = length(q), a = atan2(dot(q, e), dot(q, k)), full = radians(abs(deg));
  return smoothstep(L * 0.20, L * 0.24, d) * (1 - smoothstep(L * 1.0, L * 1.012, d)) * smoothstep(-0.05, -0.01, a) * (1 - smoothstep(full, full + 0.03, a)); } } W;
float2 p = float2(UV.x, 1 - UV.y);
float clean = saturate(max(W.z(p, W1, Swing.x), W.z(p, W2, Swing.y)));
float cloud = N.fbm(float3(p * 7, 1)), fine = N.n(float3(p * 260, 2)), run = N.n(float3(p.x * 38, p.y * 3, 6));
float dust = lerp(0.35, 1, cloud) * lerp(0.6, 1.25, fine) * lerp(0.75, 1.15, run);
return saturate((Dust * (1 - clean) + Edge * V.r * V.r * (1 - 0.6 * clean)) * dust);""", V=V, UV=UV, W1=m.vector("Wiper1", 0.52, 0.995, 0.04, 1.055), W2=m.vector("Wiper2", -0.02, 1.015, -0.5, 1.045), Swing=m.vector("Swing", -105, -105, 0, 0),
                 Dust=m.scalar("Dust", 0.055), Edge=m.scalar("EdgeDust", 0.10))
m.out(grime, "OPACITY")
m.out(m.held(m.custom(3, "return lerp(float3(0.78, 0.80, 0.80), float3(0.16, 0.15, 0.15), Night);", Night=dark)), "EMISSIVE_COLOR")
PANEL = m.done()

# ---- one set of colours per model: upper hide, seats (4th: 1 = cloth), roof, thread, strip (4th: 1 = brushed metal), light
LOOKS = {
    "Sedan": ((0.020, 0.021, 0.024), (0.215, 0.092, 0.040, 0), (0.34, 0.33, 0.31), (0.46, 0.25, 0.13), (0.115, 0.058, 0.028, 0), (0.10, 0.55, 0.95)),
    "Taxi": ((0.022, 0.023, 0.025), (0.070, 0.074, 0.082, 1), (0.30, 0.30, 0.29), (0.72, 0.34, 0.015), (0.42, 0.43, 0.45, 1), (0.95, 0.50, 0.08)),
    "SUV": ((0.017, 0.019, 0.025), (0.42, 0.375, 0.31, 0), (0.42, 0.40, 0.37), (0.60, 0.55, 0.46), (0.060, 0.040, 0.030, 0), (0.55, 0.78, 1.0)),
    "Pickup": ((0.022, 0.021, 0.020), (0.052, 0.042, 0.036, 0), (0.20, 0.20, 0.20), (0.66, 0.20, 0.045), (0.30, 0.31, 0.33, 1), (1.0, 0.32, 0.06)),
    "Van": ((0.030, 0.032, 0.035), (0.055, 0.062, 0.074, 1), (0.34, 0.34, 0.33), (0.18, 0.20, 0.22), (0.20, 0.21, 0.22, 1), (0.30, 0.65, 0.95)),
    "Truck": ((0.030, 0.032, 0.034), (0.050, 0.060, 0.058, 1), (0.32, 0.32, 0.31), (0.20, 0.40, 0.29), (0.20, 0.21, 0.21, 1), (0.25, 0.80, 0.55)),
    "Bus": ((0.034, 0.036, 0.040), (0.032, 0.060, 0.125, 1), (0.44, 0.44, 0.43), (0.20, 0.30, 0.45), (0.24, 0.25, 0.26, 1), (0.35, 0.65, 1.0)),
}
facts = json.load(open(SRC + "/cab.json")) if os.path.exists(SRC + "/cab.json") else {}


def child(name, parent, vectors):
    path = FOLDER + "/" + name
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in vectors.items():
        mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*(tuple(v) + (1.0,))[:4]))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)


for name, (upper, seat, roof, thread, strip, glow) in LOOKS.items():
    look = dict(Upper=upper, Seat=seat, Roof=roof, Thread=thread, Strip=strip, Glow=glow)
    at = facts.get(name, {}).get("mirror")
    if at:                                   # the face of the inner mirror: half way between the driver's eye and straight back
        a = unreal.Vector(*facts[name]["eye"]).subtract(unreal.Vector(*at)).normal().add(unreal.Vector(-0.9995, 0, -0.030)).normal()
        look["MirrorFace"] = (a.x, a.y, a.z, 0)
    child("MI_Cab_" + name, CAB, look)
    span = facts.get(name, {}).get("display")
    if span:
        child("MI_CabDisplay_" + name, PANE, dict(Span=(span[0] * 100, span[1] * 100, span[2] * 100 / 2, 0)))
    wipe = facts.get(name, {}).get("wipers")
    if wipe:
        child("MI_CabGlass_" + name, PANEL, dict(Wiper1=[q / 100 for q in wipe[0][:4]], Wiper2=[q / 100 for q in wipe[1][:4]], Swing=(wipe[0][4], wipe[1][4], 0, 0)))
unreal.log("HeroVerse: cab materials ready, panes for " + ", ".join(facts))
