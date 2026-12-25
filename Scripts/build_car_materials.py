"""Builds the materials of the street traffic in /Game/City/Cars and imports their one texture, T_CarSigns.

M_CarPaint      clear coat over solid or metallic paint, road dirt low down. Colour: PerInstanceCustomData 0-2 (linear RGB); all zero or
                absent = the instance's own BaseColor. MI_CarPaint_<Name> holds the default per model.
M_CarGlass      opaque and glossy; draws seats, dashboard and the windows opposite behind the pane. MI_CarGlass_<Name> holds the cabin's size.
M_CarTrim, M_CarChrome, M_CarRubber          vertex red and green pick the finish, see LOOK in blender_build_cars.py
M_CarLightHead, M_CarLightTail               scaled by Night in MPC_City; the tail also by PerInstanceCustomData 3 = braking (0..1)
M_CarSign       lettering, plates, taxi light and LED boards from T_CarSigns (masked)

  HV_BATCH=build_car_materials.py   (see import_batch.py; run before import_cars.py)
"""
import json
import os

import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/City/Cars", unreal.MaterialProperty
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "City", "Cars").replace("\\", "/")
NIGHT = unreal.load_asset("/Game/City/MPC_City")
B, SM = unreal.BlendMode, unreal.MaterialShadingModel

NOISE = """struct FN {
  float h(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float n(float3 x) { float3 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
    return lerp(lerp(lerp(h(i), h(i + float3(1,0,0)), f.x), lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), f.x), f.y),
                lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), f.x), lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), f.x), f.y), f.z); }
  float fbm(float3 x) { return n(x) * 0.55 + n(x * 2.1 + 3.7) * 0.29 + n(x * 4.3 + 9.1) * 0.16; }
} N;
"""


class Mat:
    """A material written from scratch each time; nodes by class name, maths as HLSL."""

    def __init__(self, name, shading=SM.MSM_DEFAULT_LIT, blend=B.BLEND_OPAQUE):
        path = FOLDER + "/" + name
        self.name = name
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        for k, v in dict(blend_mode=blend, shading_model=shading, two_sided=False, used_with_nanite=True, used_with_instanced_static_meshes=True).items():
            self.m.set_editor_property(k, v)
        self.y = 0

    def node(self, kind, **props):
        self.y += 90
        n = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, name, value): return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def vector(self, name, *value):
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

    def part(self, src, mask):
        n = self.node("ComponentMask", r="r" in mask, g="g" in mask, b="b" in mask, a="a" in mask)
        assert mel.connect_material_expressions(src, "", n, ""), (self.name, mask)
        return n

    def out(self, src, key, pin=""):
        assert mel.connect_material_property(src, pin, getattr(P, "MP_" + key)), (self.name, key)

    def turned(self, src, a, b):
        """Vector from one space to another: "WORLD" or "INSTANCE" (the vehicle's own axes)."""
        n = self.node("Transform", transform_source_type=getattr(unreal.MaterialVectorCoordTransformSource, "TRANSFORMSOURCE_" + a),
                      transform_type=getattr(unreal.MaterialVectorCoordTransform, "TRANSFORM_" + b))
        assert mel.connect_material_expressions(src, "", n, ""), self.name
        return n

    def held(self, src):
        """The same brightness in the picture whatever the camera's exposure: for lamps that must read at noon as well."""
        n, a = self.node("EyeAdaptationInverse"), self.node("Constant", r=1.0)
        pins = mel.get_material_expression_input_names(n)
        assert mel.connect_material_expressions(src, "", n, pins[0]) and mel.connect_material_expressions(a, "", n, pins[1])
        return n

    def vertex(self):
        v = self.node("VertexColor")
        return self.custom(4, "return float4(C, A);", C=(v, ""), A=(v, "A"))

    def night(self): return self.node("CollectionParameter", collection=NIGHT, parameter_name="Night")
    def place(self): return self.node("LocalPosition")
    def braking(self): return self.node("PerInstanceCustomData", data_index=3, const_default_value=0.0)

    def done(self):
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        unreal.log("HeroVerse: built " + self.name)
        return self.m


# ---- the sign atlas
task = unreal.AssetImportTask()
for k, v in dict(filename=SRC + "/T_CarSigns.png", destination_path=FOLDER, destination_name="T_CarSigns", automated=True, replace_existing=True, save=False).items():
    task.set_editor_property(k, v)
tools.import_asset_tasks([task])
SIGNS = unreal.load_asset(FOLDER + "/T_CarSigns")
SIGNS.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
SIGNS.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
SIGNS.set_editor_property("never_stream", True)   # until the fine levels arrive the lettering would be black boxes
eal.save_loaded_asset(SIGNS)

# ---- paint
m = Mat("M_CarPaint", SM.MSM_CLEAR_COAT)
V, L = m.vertex(), m.place()
inst = m.node("PerInstanceCustomData3Vector", data_index=0, const_default_value=unreal.LinearColor(0, 0, 0, 0))
both = m.custom(4, NOISE + """// rgb = colour, a = dirt
float3 c = (Own > 0.5 || dot(Inst, 1) < 0.0004) ? Base.rgb : Inst;
c = lerp(c, Second.rgb, V.r);
float metal = Metal * (1 - V.r) * (1 - smoothstep(0.42, 0.56, dot(c, float3(0.3, 0.5, 0.2))));   // white is a solid paint
float big = N.fbm(L * float3(0.022, 0.022, 0.05)), fine = N.fbm(L * float3(0.16, 0.16, 0.07) + 7);
float splash = saturate((78 - L.z + (big - 0.5) * 80) / 78);
float dirt = saturate(Dirt * (splash * splash * (0.25 + 1.1 * fine) + 0.10 * big * fine));
// Metallic paint: bright where it faces the eye, deep where it turns away, with flakes that show up close.
float facing = saturate(dot(Nrm, Eye));
c *= lerp(1, lerp(0.42, 1.30, pow(facing, 1.3)), metal);
float px = Depth / (View.ViewToClip[0][0] * View.ViewSizeAndInvSize.x * 0.5);
float flake = N.h(floor(L / 0.09));
c *= 1 + metal * (flake * flake - 0.33) * 0.9 * saturate(0.09 / px);
c = lerp(c, float3(0.115, 0.098, 0.080), dirt);
return float4(c * lerp(0.85, 1, smoothstep(0, 0.4, V.a)), dirt);""", V=V, L=L, Inst=inst, Base=m.vector("BaseColor", 0.36, 0.37, 0.385, 1), Second=m.vector("SecondColor", 0.018, 0.018, 0.019, 1),
               Metal=m.scalar("Metallic", 0.55), Own=m.scalar("IgnoreInstanceColor", 0.0), Dirt=m.scalar("Dirt", 0.5), Nrm=m.node("VertexNormalWS"), Eye=m.node("CameraVectorWS"), Depth=m.node("PixelDepth"))
look = m.custom(2, """float d = C.a, lum = dot(C.rgb, float3(0.3, 0.5, 0.2)), metal = 0.62 * Metal * (1 - V.r) * (1 - smoothstep(0.42, 0.56, lum));
// Under a full coat the engine gives every non-metal its own dull 5 % mirror, whatever the specular pin says: black paint turns grey. Metal has none.
metal = lerp(1, metal, smoothstep(0.015, 0.10, lum));
return float2(lerp(0.32, 0.90, d), metal * (1 - d));""", C=both, V=V, Metal=m.scalar("Metallic", 0.55))
m.out(m.part(both, "rgb"), "BASE_COLOR")
m.out(m.part(look, "r"), "ROUGHNESS")
m.out(m.part(look, "g"), "METALLIC")
# The coat keeps the engine's defaults (full, roughness 0.1): Python cannot reach its two pins.
m.out(m.custom(1, "return lerp(0.6, 1, smoothstep(0, 0.4, V.a));", V=V), "AMBIENT_OCCLUSION")
PAINT = m.done()

# ---- glass with a cabin behind it. Everything in the vehicle's own axes: x forward, y to the right, z up, centimetres.
m = Mat("M_CarGlass")
L = m.place()
ray = m.turned(m.custom(3, "return -Eye;", Eye=m.node("CameraVectorWS")), "WORLD", "INSTANCE")
cabin = m.custom(4, NOISE + """struct FCab {
  float4 A, B, C;   // A dash x, half width, seat height, roof height; B sill of the windows, rows, first row x, spacing; C wall x (0 none), bus, rear end x
  float box(float3 p, float3 b, float r) { float3 q = abs(p) - b + r; return length(max(q, 0)) + min(max(q.x, max(q.y, q.z)), 0) - r; }
  float seats(float3 p) {   // the two nearest rows: with one only, a ray jumps through the back of the next seat
    float r = (B.z - p.x) / B.w, i = clamp(round(r), 0, B.y - 1), k = clamp(i + (r > i ? 1 : -1), 0, B.y - 1);
    return min(seat(p, i), seat(p, k)); }
  float seat(float3 p, float i) {
    p.x -= B.z - B.w * i;
    p.y = abs(p.y) - (C.y > 0.5 ? A.y - 46 : 38);
    p.z -= A.z;
    if (C.y > 0.5) { float s = box(float3(p.x + 20 + p.z * 0.16, abs(p.y) - 22, p.z - 32), float3(4, 20, 34), 4); return min(s, box(p + float3(0, 0, 4), float3(21, 42, 5), 4)); }
    float back = box(float3(p.x + 27 + (p.z - 28) * 0.24, p.y, p.z - 29), float3(6.5, 23, 31), 6);
    float head = box(float3(p.x + 40, p.y, p.z - 71), float3(4.5, 12, 8.5), 4);
    return min(min(back, head), box(p + float3(0, 0, 8), float3(27, 24, 9), 6)); }
  float pole(float3 p) { p.x = frac(p.x / 160) * 160 - 80; p.y = abs(p.y) - 40; return length(p.xy) - 1.7; }
  float map(float3 p) {
    float d = seats(p);
    d = min(d, box(p - float3(A.x + 32, 0, B.x - 13), float3(34, A.y, 14), 8));
    if (C.y < 0.5) {
      float3 w = p - float3(A.x - 9, -38, B.x - 3); w.x += w.z * 0.42;
      d = min(d, length(float2(length(w.yz) - 17.5, w.x * 0.92)) - 1.6); }
    if (C.x != 0) d = min(d, box(p - float3(C.x, 0, A.z + 30), float3(2, A.y, C.y > 0.5 ? 1 : 62), 1));
    if (C.y > 0.5) d = min(d, pole(p));
    return d; }
};
FCab K; K.A = A; K.B = Bb; K.C = C;
bool bus = C.y > 0.5;
float3 d = normalize(Ray), p = L + d * 3;
// Where the ray leaves the cabin: its side walls, roof or ends.
float3 lo = float3(C.z, -A.y, 12), hi = float3(A.x + 70, A.y, A.w);
float3 e = max((lo - p) / d, (hi - p) / d);
float end = max(min(e.x, min(e.y, e.z)), 0);
float3 q = p + d * end;
bool roof = q.z > A.w - 1, side = abs(q.y) > A.y - 1.5;
// The street beyond the windows opposite: dark road, dim fronts, no detail; at night a few lights.
float az = atan2(d.y, d.x);
float3 beyond = lerp(float3(0.026, 0.027, 0.029), float3(0.105, 0.113, 0.122) * (0.45 + 1.0 * N.n(float3(az * 9, az * 21, 2))), smoothstep(-0.12, 0.16, d.z));
float3 c; float lamp;   // colour by day, brightness in the picture at night
if (bus) {
  float top = A.w - 36, strip = 1 - smoothstep(0, 5, abs(abs(q.y) - 66) - 7);
  float k = floor(q.x / 96), u = frac(q.x / 96), h = N.h(float3(k, q.y > 0 ? 3 : 8, 5));
  // Advertising cards above the windows: a few colours, a headline, two lines of small print, a picture at one end.
  float3 ad = h < 0.3 ? float3(0.06, 0.12, 0.22) : h < 0.6 ? float3(0.42, 0.41, 0.38) : h < 0.8 ? float3(0.30, 0.10, 0.06) : float3(0.09, 0.18, 0.16);
  float v = (q.z - top - 3) / 28, w = frac(h * 37), inkA = step(abs(v - 0.62), 0.13) * step(abs(u - 0.30), 0.10 + 0.12 * w), inkB = (step(abs(v - 0.34), 0.035) + step(abs(v - 0.22), 0.035)) * step(abs(u - 0.32), 0.08 + 0.16 * frac(w * 7));
  inkA *= step(0.18, frac(u * 23 + w)); inkB *= step(0.25, frac(u * 61 + w));
  ad = lerp(ad, h < 0.6 && h > 0.3 ? 0.05 : 0.62, saturate(inkA + inkB * 0.7));
  ad = u > 0.70 ? lerp(ad.zxy * 0.8, ad.yzx * 1.3 + 0.05, N.n(float3(u * 14, v * 3, h * 50))) : ad;
  if (roof) { c = 0.42; lamp = lerp(0.34, 1.7, strip) * (0.9 + 0.1 * smoothstep(0.02, 0.05, abs(frac(q.x / 150) - 0.5))); }
  else if (q.z < 13) { c = 0.05; lamp = 0.05; }
  else if (side && q.z > top) { bool gap = u < 0.03 || q.z > A.w - 5 || q.z < top + 3; c = gap ? 0.10 : ad; lamp = gap ? 0.16 : 0.42 * (0.75 + 0.25 * N.n(float3(q.x * 0.11, q.z * 0.17, h * 9))); }
  else if (q.z > Bb.x + 8 && (side ? abs(frac(q.x / 140) - 0.5) > 0.03 : q.x > 0)) {
    float2 g = float2(az * 26, d.z * 22), f = abs(frac(g) - 0.5);   // lit windows over there
    float win = step(0.80, N.h(float3(floor(g), 4))) * step(f.x, 0.30) * step(f.y, 0.24) * smoothstep(0.0, 0.1, d.z);
    c = beyond; lamp = 0.012 + 0.16 * win * N.h(float3(floor(g), 9)); }
  else { c = float3(0.24, 0.25, 0.26); lamp = 0.20 * smoothstep(-20, 130, q.z) + 0.03; } }
else {
  bool open = !roof && q.z > Bb.x + 3 && q.z < A.w - 7;
  c = roof ? float3(0.060, 0.058, 0.055) : open ? beyond : float3(0.014, 0.014, 0.015); lamp = 0;
  // Pillars across the way, one per row of seats.
  if (open && side) c *= smoothstep(4, 6, abs(frac((q.x - Bb.z + 26) / Bb.w + 0.5) - 0.5) * Bb.w); }
// Seats, dashboard, wheel, poles: only near enough to be seen.
float far = saturate((Depth - 2600) / 1600);
[branch] if (far < 1) {
  float t = 0, s = 9; int i = 0;
  [loop] for (; i < 44 && t < end; i++) { s = K.map(p + d * t); if (s < 0.5 + t * 0.006) break; t += max(s, 1.0); }
  if (t < end && s < 4) {   // a ray that ran out of steps between the rows has hit nothing
    t += K.map(p + d * t); t += K.map(p + d * t);   // onto the surface, else the steps show as contour lines
    q = p + d * t;
    float up = saturate((q.z - 20) / (A.w - 20)), lit = saturate(K.map(q + float3(0, 0, 3)) / 3) * 0.6 + 0.4;   // open space above the point
    float3 k = lerp(float3(0.030, 0.029, 0.030), Cloth.rgb, step(q.x, A.x - 32)) * lit * (0.35 + 0.9 * up);
    float g = step(A.x - 3, q.x) * step(Bb.x - 12, q.z) * step(abs(q.y + 38), 15);
    if (bus) {
      bool rod = K.pole(q) < 1.6;
      float facing = saturate(dot(normalize(float2(frac(q.x / 160) * 160 - 80, (abs(q.y) - 40) * sign(q.y))), -normalize(d.xy)));
      if (rod) k = float3(0.50, 0.33, 0.035) * (0.30 + 0.70 * facing);
      g = rod ? 0.10 + 0.42 * facing * facing : 0.26 * lit * (0.3 + 0.9 * up); }
    c = lerp(k, c, far); lamp = lerp(g, lamp, far); } }
c *= bus ? Tint * 0.55 : Tint;
return float4(c, bus ? lamp / max(max(c.r, max(c.g, c.b)), 0.001) : lamp);""", L=L, Ray=ray, Depth=m.node("PixelDepth"), A=m.vector("Cabin", 60, 66, 46, 137), Bb=m.vector("Seats", 97, 2, -2, 88), C=m.vector("Extra", 0, 0, -170, 0),
                 Cloth=m.vector("Cloth", 0.075, 0.072, 0.07, 1), Tint=m.scalar("Tint", 0.42))
m.out(m.part(cabin, "rgb"), "BASE_COLOR")
m.out(m.custom(1, "return 0.035;"), "ROUGHNESS")
m.out(m.custom(1, "return 0.62;"), "SPECULAR")
m.out(m.held(m.custom(3, "return Night * C.a * (Bus > 0.5 ? C.rgb * float3(1, 0.95, 0.86) : float3(0.03, 0.10, 0.14)) * Light;", C=cabin, Night=m.night(), Bus=m.scalar("Bus", 0), Light=m.scalar("CabinLight", 1.0))), "EMISSIVE_COLOR")
GLASS = m.done()

# ---- plain finishes
m = Mat("M_CarTrim")
V, L = m.vertex(), m.place()
c = m.custom(4, NOISE + """float n = N.fbm(L * 0.12), k = saturate((55 - L.z + (n - 0.5) * 60) / 55);
float3 c = lerp(float3(0.021, 0.021, 0.022), float3(0.006, 0.006, 0.007), V.r);
float dust = saturate(k * k * 0.5 * n * 2 * (1 - V.r * 0.7) + V.g * 0.65);
c = lerp(c, float3(0.085, 0.074, 0.062), dust * 0.75);
return float4(c * lerp(0.35, 1, V.a), lerp(lerp(0.58, 0.07, V.r), 0.92, dust));""", V=V, L=L)
m.out(m.part(c, "rgb"), "BASE_COLOR"); m.out(m.part(c, "a"), "ROUGHNESS"); m.out(m.custom(1, "return lerp(0.25, 0.5, V.r);", V=V), "SPECULAR"); m.out(m.part(V, "a"), "AMBIENT_OCCLUSION")
m.done()

m = Mat("M_CarChrome")
V, L = m.vertex(), m.place()
c = m.custom(4, NOISE + """float n = N.fbm(L * 0.3);
float3 c = lerp(float3(0.78, 0.79, 0.80), float3(0.46, 0.47, 0.49), V.r) * lerp(1, 0.30, V.g);
// Even finish: a roughness that wavers around 0.4 gives blotches, that is where traced reflections stop.
return float4(c * (0.94 + 0.12 * n) * lerp(0.4, 1, V.a), lerp(lerp(0.07, 0.27, V.r), 0.50, V.g) + 0.03 * n);""", V=V, L=L)
# Wheels and tubes are half painted silver: as pure metal they turn black in the shade of a street, with nothing bright to mirror.
m.out(m.part(c, "rgb"), "BASE_COLOR"); m.out(m.part(c, "a"), "ROUGHNESS"); m.out(m.custom(1, "return lerp(1, 0.68, max(V.r, V.g));", V=V), "METALLIC"); m.out(m.part(V, "a"), "AMBIENT_OCCLUSION")
m.done()

m = Mat("M_CarRubber")
V, L = m.vertex(), m.place()
c = m.custom(4, NOISE + """float n = N.fbm(L * 0.22), dust = saturate(n * 1.5 - 0.42);
return float4(lerp(float3(0.014, 0.014, 0.015), float3(0.040, 0.037, 0.034), dust * 0.5) * lerp(0.4, 1, V.a), lerp(0.74, 0.95, dust));""", V=V, L=L)
m.out(m.part(c, "rgb"), "BASE_COLOR"); m.out(m.part(c, "a"), "ROUGHNESS"); m.out(m.custom(1, "return 0.15;"), "SPECULAR"); m.out(m.part(V, "a"), "AMBIENT_OCCLUSION")
m.done()

# ---- lamps. Red = main beam, green = daytime strip, neither = clear plastic and reflector.
m = Mat("M_CarLightHead")
V, night = m.vertex(), m.night()
ahead = m.turned(m.node("Constant3Vector", constant=unreal.LinearColor(1, 0, 0, 0)), "INSTANCE", "WORLD")
eye, nrm = m.node("CameraVectorWS"), m.node("VertexNormalWS")
m.out(m.custom(3, "return lerp(float3(0.42, 0.44, 0.47), float3(0.80, 0.82, 0.85), saturate(V.r + V.g)) * lerp(0.3, 1, V.a);", V=V), "BASE_COLOR")
m.out(m.custom(1, "return lerp(0.55, 0.0, saturate(V.r + V.g));", V=V), "METALLIC")
m.out(m.custom(1, "return lerp(0.14, 0.05, V.r);", V=V), "ROUGHNESS")
beam = m.custom(3, """float on = saturate(dot(normalize(Ahead), Eye)), core = pow(saturate(dot(Nrm, Eye)), 2);
return (V.r * (Night * Beam * (0.5 + 1.3 * on + 9 * pow(on, 10)) * (0.35 + 0.65 * core) + 0.04) + V.g * (Night * Strip + Day)) * float3(0.92, 0.96, 1.0);""",
                V=V, Night=night, Ahead=ahead, Eye=eye, Nrm=nrm, Beam=m.scalar("Beam", 1.0), Strip=m.scalar("Strip", 1.6), Day=m.scalar("DayStrip", 0.7))
m.out(m.held(beam), "EMISSIVE_COLOR")
m.done()

# Red = how strongly the lens glows, green = its colour: 0 red, 0.5 amber, 1 clear.
m = Mat("M_CarLightTail")
V, night, brake = m.vertex(), m.night(), m.braking()
eye, nrm = m.node("CameraVectorWS"), m.node("VertexNormalWS")
tone = "float3 tone = V.g < 0.25 ? float3(1, 0.008, 0.012) : V.g < 0.75 ? float3(1, 0.24, 0.01) : float3(0.8, 0.82, 0.85);\n"
# Moulded optics: small prisms in the lens, seen from a few metres.
cells = m.custom(1, """float px = Depth / (View.ViewToClip[0][0] * View.ViewSizeAndInvSize.x * 0.5);
float2 g = abs(frac(float2(L.x + L.y, L.z) / 1.3) - 0.5) * 2;
return lerp(1, 0.55 + 0.9 * (1 - max(g.x, g.y)), saturate(0.3 / px - 0.3));""", L=m.place(), Depth=m.node("PixelDepth"))
m.out(m.custom(3, tone + "return (V.g > 0.75 ? tone * 0.7 : tone * lerp(0.10, 0.42, V.r)) * lerp(0.35, 1, V.a) * Cells;", V=V, Cells=cells), "BASE_COLOR")
m.out(m.custom(1, "return 0.09;"), "ROUGHNESS")
m.out(m.custom(1, "return 0.65;"), "SPECULAR")
glow = m.custom(3, tone + """float red = V.g < 0.25, bar = saturate((V.r - 0.35) / 0.65), face = 0.4 + 0.6 * saturate(dot(Nrm, Eye));
return tone * red * face * (lerp(0.13 * Cells, 1, bar) * Night * Running + lerp(0.42 * Cells, 1, bar) * saturate(Stop) * Brake);""",
                V=V, Night=night, Nrm=nrm, Eye=eye, Cells=cells, Stop=brake, Running=m.scalar("Running", 1.1), Brake=m.scalar("Brake", 2.6))
m.out(m.held(glow), "EMISSIVE_COLOR")
m.done()

# ---- signs. Red = lit from inside at night, green = LED board, always on.
m = Mat("M_CarSign", SM.MSM_DEFAULT_LIT, B.BLEND_MASKED)
V, night = m.vertex(), m.night()
tex = m.node("TextureSample", texture=SIGNS, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
m.out(m.custom(3, "return T * lerp(1, 0.25, V.g) * lerp(0.5, 1, V.a);", T=(tex, "RGB"), V=V), "BASE_COLOR")
m.out(m.custom(1, "return lerp(0.50, 0.10, V.g);", V=V), "ROUGHNESS")
m.out(m.custom(1, "return lerp(0.18, 0.5, V.g);", V=V), "SPECULAR")   # else black letters fade to grey across from a sunlit wall
m.out(m.custom(1, "return A;", A=(tex, "A")), "OPACITY_MASK")
lit = m.custom(3, "return T * (V.r * Night * Lamp + V.g * (Board + 0.4 * Night));", T=(tex, "RGB"), V=V, Night=night, Lamp=m.scalar("Lamp", 1.0), Board=m.scalar("Board", 1.7))
m.out(m.held(lit), "EMISSIVE_COLOR")
m.done()

# ---- one paint and one glass instance per model
facts = json.load(open(SRC + "/cars.json"))
LOOKS = {   # default colour, metallic, second colour, dirt
    "Taxi": ((0.70, 0.265, 0.003), 0.0, (0.018, 0.018, 0.019), 0.35, 1), "Sedan": ((0.030, 0.050, 0.095), 0.75, (0.018, 0.018, 0.019), 0.40, 0), "SUV": ((0.008, 0.008, 0.009), 0.45, (0.018, 0.018, 0.019), 0.40, 0),
    "Pickup": ((0.23, 0.010, 0.010), 0.50, (0.018, 0.018, 0.019), 0.70, 0), "Van": ((0.60, 0.595, 0.58), 0.0, (0.018, 0.018, 0.019), 0.70, 0), "Truck": ((0.035, 0.12, 0.085), 0.0, (0.58, 0.58, 0.565), 0.60, 0),
    "Bus": ((0.58, 0.585, 0.58), 0.0, (0.008, 0.045, 0.16), 0.65, 1)}


def child(name, parent, scalars, vectors):
    path = FOLDER + "/" + name
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in scalars.items():
        mel.set_material_instance_scalar_parameter_value(mi, k, v)
    for k, v in vectors.items():
        mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*(tuple(v) + (1.0,))[:4]))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)


for name, fact in facts.items():
    color, metal, second, dirt, own = LOOKS[name]
    child("MI_CarPaint_" + name, PAINT, {"Metallic": metal, "Dirt": dirt, "IgnoreInstanceColor": own}, {"BaseColor": color, "SecondColor": second})
    k = fact["cabin"]
    rows = k["seats"]
    gap = (rows[0] - rows[-1]) / (len(rows) - 1) if len(rows) > 1 else 90.0
    rear = k.get("rear", (k["partition"] - 4) if k.get("partition") and not k.get("bus") else rows[-1] - 60)
    child("MI_CarGlass_" + name, GLASS, {"Bus": k.get("bus", 0), "Tint": 0.34 if name in ("SUV", "Van", "Truck") else 0.42},
          {"Cloth": (0.032, 0.060, 0.125) if k.get("bus") else (0.075, 0.072, 0.07), "Cabin": (k["dash"], k["half"], k["hip"], k["roof"]), "Seats": (k["belt"], len(rows), rows[0], gap), "Extra": (0 if k.get("bus") else k.get("partition", 0), k.get("bus", 0), rear, 0)})
unreal.log("HeroVerse: car materials ready for " + ", ".join(facts))
