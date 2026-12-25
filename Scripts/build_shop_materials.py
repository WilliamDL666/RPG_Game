"""Textures and materials of the shop fronts, in /Game/City/Shops (all opaque, all Nanite, all driven by "Night" in /Game/City/MPC_City).

  .\\Scripts\\test\\go.ps1 -Mats build_shop_materials.py,import_shops.py

M_ShopInterior  the windows. The pane is an ordinary shiny opaque surface; what shines through it is a painted room (T_ShopRooms) with its depth
                (T_ShopRooms_D). The shader follows the view ray into that depth, so the shop has real parallax several metres deep, while
                the pane itself still gets true reflections. No translucency, no geometry behind the glass.
                For Lumen the pane is a plain lamp in the colours of its room: that light falls on the pavement at night.
M_ShopSign      T_ShopSigns x tint; atlas alpha x tint alpha says how strongly a pixel shines after dark
M_ShopMetal     tint; alpha 0 = paint, 1 = bare metal        M_ShopStone  four stones from one sheet, picked by the tint's alpha
M_ShopWood      planed boards x tint                         M_ShopGlass  tinted glass without a room behind it
"""
import os
import sys

import unreal

SCRIPTS = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Scripts")
SOURCE = os.path.join(os.path.dirname(SCRIPTS), "SourceArt", "City", "Shops")
mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/City/Shops", unreal.MaterialProperty
NIGHT = unreal.load_asset("/Game/City/MPC_City")
TC, ST = unreal.TextureCompressionSettings, unreal.MaterialSamplerType

# The table of shops lives in shop_kit.py, which needs Blender: take the plain part of it.
text = open(os.path.join(SCRIPTS, "shop_kit.py"), encoding="utf-8").read()
kit = {}
exec(text[text.index("# ---- the shops:"):], kit)
SHOPS, PLANES, LAYOUT, HEAD, EYE, EYE_Z, GLASS_Y = (kit[k] for k in ("SHOPS", "PLANES", "atlas_layout", "HEAD", "EYE", "EYE_Z", "GLASS_Y"))
LAYOUT = LAYOUT()

ONLY = [n for n in os.environ.get("HV_ONLY", "").split(",") if n]   # HV_ONLY=M_ShopInterior: build these materials only, leave the textures alone
TEX = {}
for name, srgb, mode, sampler in (("T_ShopSigns", True, TC.TC_BC7, ST.SAMPLERTYPE_COLOR), ("T_ShopRooms", False, TC.TC_BC7, ST.SAMPLERTYPE_LINEAR_COLOR), ("T_ShopRooms_D", False, TC.TC_GRAYSCALE, ST.SAMPLERTYPE_LINEAR_GRAYSCALE),
                                  ("T_ShopStone_D", True, TC.TC_BC7, ST.SAMPLERTYPE_COLOR), ("T_ShopStone_N", False, TC.TC_NORMALMAP, ST.SAMPLERTYPE_NORMAL),
                                  ("T_ShopWood_D", True, TC.TC_BC7, ST.SAMPLERTYPE_COLOR), ("T_ShopWood_N", False, TC.TC_NORMALMAP, ST.SAMPLERTYPE_NORMAL)):
    if ONLY:
        TEX[name] = (unreal.load_asset(FOLDER + "/" + name), sampler)
        continue
    task = unreal.AssetImportTask()
    for k, v in dict(filename=os.path.join(SOURCE, name + ".png"), destination_path=FOLDER, destination_name=name, automated=True, replace_existing=True, save=False).items(): task.set_editor_property(k, v)
    tools.import_asset_tasks([task])
    t = unreal.load_asset(FOLDER + "/" + name)
    t.set_editor_property("srgb", srgb)
    t.set_editor_property("compression_settings", mode)
    t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD if not name.endswith("_N") else unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    if name == "T_ShopRooms": t.set_editor_property("never_stream", True)   # read deep inside a shader: the streamer cannot know how sharp it has to be
    if name == "T_ShopRooms_D":   # halfway between two depths there is nothing
        t.set_editor_property("filter", unreal.TextureFilter.TF_NEAREST)
        t.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    eal.save_loaded_asset(t)
    TEX[name] = (t, sampler)
    unreal.log("HeroVerse: texture %s %dx%d" % (name, t.blueprint_get_size_x(), t.blueprint_get_size_y()))


class Mat:
    def __init__(self, name):
        path = FOLDER + "/" + name
        self.name, self.y = name, 0
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        for flag in ("used_with_nanite", "used_with_instanced_static_meshes"): self.m.set_editor_property(flag, True)

    def node(self, kind, **props):
        self.y += 90
        n = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for k, v in props.items(): n.set_editor_property(k, v)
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

    def out(self, src, key, pin=""): assert mel.connect_material_property(src, pin, getattr(P, "MP_" + key)), (self.name, key)

    def texture(self, name):
        t, sampler = TEX[name]
        return self.node("TextureObject", texture=t, sampler_type=sampler)

    def scalar(self, name, value): return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def tint(self):
        """Mesh tint, brought from its stored form to light, with alpha."""
        v = self.node("VertexColor")
        return self.custom(4, "return float4(pow(max(C, 0), 2.2), A);", C=(v, ""), A=(v, "A"))

    def night(self): return self.node("CollectionParameter", collection=NIGHT, parameter_name="Night")

    def local(self):
        """Position inside this very copy of the mesh, in centimetres."""
        t = self.node("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD, transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
        assert mel.connect_material_expressions(self.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS), "", t, "")
        return t

    def local_view(self):
        """Direction from the surface to the camera, in the same space."""
        t = self.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_INSTANCE)
        assert mel.connect_material_expressions(self.node("CameraVectorWS"), "", t, "")
        return t

    def done(self):
        if ONLY and self.name not in ONLY: return   # changed in memory only
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        unreal.log("HeroVerse: built " + self.name)


# Street dirt: noise that hangs together over a whole wall, thicker towards the pavement.
DIRT = """struct FD {
  float h(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float n(float3 x) { float3 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
    return lerp(lerp(lerp(h(i), h(i + float3(1,0,0)), f.x), lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), f.x), f.y),
                lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), f.x), lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), f.x), f.y), f.z); }
  float at(float3 p) { float a = n(p * float3(0.05, 0.05, 0.012)) * 0.6 + n(p * 0.13) * 0.4;
    return saturate((a - 0.42) * 1.5) * 0.35 + saturate(a * 1.5 - p.z / 45) * 0.55; }
} D;
"""

# ---------------------------------------------------------------------------------------------------- the windows
W, H = 8192.0, 4096.0
names = sorted(SHOPS, key=lambda n: SHOPS[n]["slot"])
rects = lambda kind: ", ".join("float4(%.7f, %.7f, %.7f, %.7f)" % (x / W, y / H, w / W, h / H) for x, y, w, h in (LAYOUT[n][kind] for n in names))
ROOM = """static const float4 Full[%d] = { %s };
static const float4 Back[%d] = { %s };
static const float2 Size[%d] = { %s };
static const float4 Flat[%d] = { %s };
int slot = clamp((int)Id.x, 0, %d);
float2 size = Size[slot];
const float EYE = %.1f, EYEZ = %.1f, TOP = %.1f;
// The room: x to the right seen from the street, y into the shop from the main glass, z up.
float3 p = float3(size.x - L.x, L.y - (%.1f), L.z);
#if LUMEN_CARD_CAPTURE
// What the window throws on the pavement: the room's light, without the walk through it.
float2 flat = Full[slot].xy + Full[slot].zw * saturate(float2(p.x / size.x, 1 - p.z / TOP));
float3 mean = T.SampleLevel(TSampler, flat, 7).rgb;
return float4(mean * mean * 5, 150);
#else
float3 d = normalize(float3(C.x, max(-C.y, 0.03), -C.z));
d = float3(d.xz / d.y, 1).xzy;
d = normalize(float3(d.x, sqrt(1 + 0.2 * dot(d.xz, d.xz)), d.z));   // looks along the wall are bent inwards: the painting has nothing for them
if (p.y < 0) p += d * (-p.y / d.y);
struct FR {
  float2 seen(float3 q, float4 r, float w) { float k = 600.0 / (600.0 + max(q.y, 0));
    return r.xy + r.zw * saturate(float2(0.5 + (q.x / w - 0.5) * k, 1 - (%.1f + (q.z - %.1f) * k) / %.1f)); }
  float noise(float2 at) { return frac(52.9829189 * frac(dot(at, float2(0.06711056, 0.00583715)))); }
  // How much of q lies on a cut-out that stands at depth y: the depth picture says which one it is, the alpha of the colours has its fine outline.
  float leaf(Texture2D D, SamplerState S, Texture2D C, SamplerState CS, float3 q, float4 r, float w, float y, float mip) {
    float2 at = seen(q, r, w);
    float4 far = floor(round(D.GatherRed(S, (floor(at * float2(4096, 2048) - 0.5) + 1) / float2(4096, 2048)) * 65535) / 16) * 600.0 / 4095.0;
    return any(abs(far - y) < 0.6) ? C.SampleLevel(CS, at, mip).a / 0.9 - 0.1111 : 0;
  }
  // How far into the shop the painting reaches at q, how thick the thing there is, and at an outline: 1 = its near side, -1 = its far side.
  // Slopes are smooth; an outline runs straight between the pixels of the depth picture, with a little dice, new every frame, for the temporal
  // anti-aliasing to turn into a clean edge. Cut-outs (the planes a and b) are holes here: they were met exactly before the walk began.
  float3 deep(Texture2D D, SamplerState S, float3 q, float4 r, float w, float dice, float jump, float4 a, float4 b) {
    float2 g = seen(q, r, w) * float2(4096, 2048) - 0.5, i = floor(g), f = g - i;
    float4 code = round(D.GatherRed(S, (i + 1) / float2(4096, 2048)) * 65535);
    float4 far = floor(code / 16), fat = code - far * 16, part = float4(1 - f.x, f.x, f.x, 1 - f.x) * float4(f.y, f.y, 1 - f.y, 1 - f.y), on = 0;
    far *= 600.0 / 4095.0;
    [unroll] for (int n = 0; n < 4; n++) on += step(abs(far - a[n]), 0.6) + step(abs(far - b[n]), 0.6);
    float4 hole = saturate(on) * step(fat, 0.5);
    float throwIt = 0.5 + (dice - 0.5) * 0.4, gone = dot(part, hole);
    if (gone > throwIt) return float3(2000, 2.5, 0);
    part *= 1 - hole;
    float4 hi = far - hole * 1e4, lo = far + hole * 1e4;
    float top = max(max(hi.x, hi.y), max(hi.z, hi.w)), low = min(min(lo.x, lo.y), min(lo.z, lo.w)), rim = 0;
    if (top - low > jump) {
      float4 close = step(far * 2, top + low);
      rim = dot(part, close) > throwIt * dot(part, 1) ? 1 : -1;
      part *= rim > 0 ? close : 1 - close;
    }
    part /= max(dot(part, 1), 1e-5);
    float t = dot(fat, part) / 15;
    return float3(dot(far, part), 2.5 + 87.5 * t * t, rim);
  }
} R;
float2 pix = Parameters.SvPosition.xy + 5.588238 * View.StateFrameIndexMod8;
float2 dice = float2(R.noise(pix), R.noise(pix.yx + 47.3));
p = clamp(p, 0.5, float3(size.x, size.y, TOP) - 0.5);
float3 far = select(d > 0, float3(size.x, size.y, TOP) - p, p) / max(abs(d), 1e-4);
float reach = min(far.x, min(far.y, far.z));
float t = reach, flank = 1, edge = 0, skin = 0;
bool found = false;
float4 rect;
#define DEEP(q) R.deep(T_D, T_DSampler, q, rect, size.x, dice.x, layer ? 40 : 26, Flat[slot * 2], Flat[slot * 2 + 1])
float grain = 2 / max(View.ViewToClip[0][0] * View.ViewSizeAndInvSize.x, 1);   // cm on the screen's pixel, for every cm of distance
// The cut-outs first: leaves and lamps stand on a few planes, and where the ray goes through one of those is known.
float stop = 1e6;
[loop] for (int leafy = 0; leafy < 8 && stop > 1e5; leafy++) {   // not "c": outside Nanite the name lives on after the loop and clashes with the colour
  float y = Flat[slot * 2 + leafy / 4][leafy %% 4], go = (y - p.y) / d.y;
  if (y < 0 || go > reach) break;
  if (go < 0) continue;
  float mip = clamp(log2(max((Dist + go) * grain * 1200 / (600 + y), 0.25)) - 0.4, 0, 6);
  if (R.leaf(T_D, T_DSampler, T, TSampler, p + d * go, Full[slot], size.x, y, mip) > 0.5 + (dice.x - 0.5) * lerp(0.25, 0.9, saturate(mip))) { stop = go; skin = y; }
}
// Steps of equal length in the painting: many along the wall, few straight ahead. The first one is thrown too, so what a step just misses is a soft edge and no saw.
float y0 = 600 + p.y, y1 = y0 + d.y * reach, shift = frac(dice.x * 13.7);
float way = length((R.seen(p + d * reach, Full[slot], size.x) - R.seen(p, Full[slot], size.x)) * float2(4096, 2048));
way /= max(5, (Dist + reach * 0.5) * grain * 2);
// Two pictures: the whole room, then the room without its loose things, for the rays that slip past them.
[loop] for (int layer = 0; layer < (stop < 1e5 ? 1 : 2) && !found; layer++) {
  int steps = clamp((int)ceil(way / (layer + 1)), 10, layer ? 56 : 112);
  float now = 0, last = -1;
  rect = layer ? Back[slot] : Full[slot];
  [loop] for (int i = 1; i <= steps + 1; i++) {
    float before = now, u = min((i - shift) / steps, 1);
    if (before > stop) break;
    now = reach * u * y0 / lerp(y1, y0, u);
    float3 a = p + d * now, s = DEEP(a);
    float under = a.y - s.x, slab = max(s.y, (now - before) * d.y * 1.15 + 2.5);
    bool through = last < -0.5;   // in front of it a step ago
    last = under;
    if (under > -0.5 && (through || under < slab)) {
      float lo = before, hi = now;
      [loop] for (int n = 0; n < 5; n++) {
        float mid = (lo + hi) * 0.5;
        a = p + d * mid;
        s = DEEP(a);
        under = a.y - s.x;
        if (under > -0.5 && (through || under < max(slab, s.y))) hi = mid; else lo = mid;
      }
      a = p + d * hi;
      s = DEEP(a);
      under = a.y - s.x;
      // The far side of an outline is left to the second picture, which has the wall there without the thing in front of it.
      if (layer ? under < max(s.y, 1.5 + (now - before) * d.y / 24) || i > steps : under < max(s.y, 1.5 + (now - before) * d.y / 24) && s.z >= 0) {
        t = hi;
        found = true;
        edge = s.z;
        skin = s.x;
        flank = lerp(1, 0.72, smoothstep(2, 10, under));   // the side of a box, which the painter never saw: its front, in shade
        break;
      }
    }
  }
}
#undef DEEP
if (stop < 1e5 && (!found || t > stop - 0.5)) { t = stop; edge = 0; flank = 1; }
else stop = 1e6;
bool whole = all(rect == Full[slot]);
float3 q = p + d * t;
float k = 600.0 / (600.0 + q.y);
float mip = clamp(log2(max((Dist + t) * grain * (whole ? 2.0 : 1.0) * k, 0.25)) - 0.4, 0, 6);
// Colours of an outline are mixed with what lies behind it: take them from just inside, if the thing is wide enough to have an inside.
float2 at = R.seen(q, rect, size.x), go = (R.seen(q + d * 4, rect, size.x) - at) * float2(8192, 4096);
go *= (edge < 0 ? -1 : 1) * max(abs(edge), saturate((1 - flank) * 14)) * (whole ? 4 : 3) / max(length(go), 3);
float2 inside = at + go / float2(8192, 4096);
if (abs(floor(round(T_D.Load(int3(inside * float2(4096, 2048), 0)).r * 65535) / 16) * 600.0 / 4095.0 - skin) < 25) at = inside;
// Beside a cut-out the paint of its outline is not the wall's: step away from it, and where there is no room for that take the second picture.
if (whole && stop > 1e5 && T.SampleLevel(TSampler, at, mip).a > 0.13) {
  float2 pixel = exp2(mip) / float2(8192, 4096), up;
  up.x = T.SampleLevel(TSampler, at + float2(pixel.x * 1.5, 0), mip).a - T.SampleLevel(TSampler, at - float2(pixel.x * 1.5, 0), mip).a;
  up.y = T.SampleLevel(TSampler, at + float2(0, pixel.y * 1.5), mip).a - T.SampleLevel(TSampler, at - float2(0, pixel.y * 1.5), mip).a;
  at -= up / max(length(up), 1e-3) * pixel * 2.5;
  float2 spare = R.seen(q, Back[slot], size.x);
  if (T.SampleLevel(TSampler, at, mip).a > 0.13 && abs(floor(round(T_D.Load(int3(spare * float2(4096, 2048), 0)).r * 65535) / 16) * 600.0 / 4095.0 - q.y) < 12) { at = spare; mip = max(mip - 1, 0); }
}
float3 c = T.SampleLevel(TSampler, at, mip).rgb;
return float4(c * c * 5 * flank, q.y);
#endif""" % (len(names), rects("full"), len(names), rects("back"), len(names), ", ".join("float2(%d, %d)" % (SHOPS[n]["w"], SHOPS[n]["d"]) for n in names),
             len(names) * 2, ", ".join("float4(%d, %d, %d, %d)" % tuple((tuple(PLANES.get(n, ())) + (-99,) * 8)[k:k + 4]) for n in names for k in (0, 4)), len(names) - 1,
             EYE, EYE_Z, HEAD, GLASS_Y, EYE_Z, EYE_Z, HEAD)
# Light that keeps its place on the screen: `gain` is what it would be in the open, but the camera's exposure may neither burn it out (most, ceiling) nor lose it (least).
SCREEN = """#if LUMEN_CARD_CAPTURE
return c * gain * spill;
#else
float e = max(View.PreExposure, 1e-4);
c *= clamp(gain * e, least, most);
float top = max(max(c.r, c.g), c.b);
return c * (ceiling * (1 - exp(-top / ceiling)) / max(top, 1e-4)) / e;
#endif"""
m = Mat("M_ShopInterior")
seen = m.custom(4, ROOM, L=m.local(), C=m.local_view(), Id=m.node("TextureCoordinate", coordinate_index=1), Dist=m.node("PixelDepth"), T=m.texture("T_ShopRooms"), T_D=m.texture("T_ShopRooms_D"))
glow = m.custom(3, """float day = 1 - Night;
float3 c = Seen.rgb * (1 + day * 0.9 * exp(-Seen.w / 70)) * float3(0.93, 0.985, 0.965);   // daylight falls on what stands at the glass
c *= 1 - 0.85 * pow(1 - saturate(dot(Parameters.CameraVector, Parameters.TangentToWorld[2])), 5);   // what the glass reflects does not come through
float gain = lerp(DayLight, NightLight, Night), least = lerp(DayLeast, NightLeast, Night), most = lerp(DayMost, NightMost, Night), ceiling = 1.5, spill = lerp(1, NightSpill, Night);   // spill: what the pavement gets of it
""" + SCREEN, Seen=seen, Night=m.night(), **{k: m.scalar(k, v) for k, v in dict(DayLight=1.0, DayLeast=0.30, DayMost=0.62, NightLight=1.35, NightLeast=0.55, NightMost=0.80, NightSpill=5.0).items()})
m.out(glow, "EMISSIVE_COLOR")
m.out(m.node("Constant3Vector", constant=unreal.LinearColor(0.012, 0.015, 0.015, 1)), "BASE_COLOR")
m.out(m.node("Constant", r=1.0), "SPECULAR")
m.out(m.custom(1, DIRT + "return 0.035 + 0.05 * D.n(L * 0.03) + 0.25 * saturate(D.n(L * float3(0.11, 0.11, 0.05)) - L.z / 60);", L=m.local()), "ROUGHNESS")
# No two panes hang quite alike, and none is quite flat.
m.out(m.custom(3, """float2 r = frac(sin(floor(Id.y) * float2(12.9898, 78.233)) * 43758.5) - 0.5;
float2 w = float2(sin(L.z * 0.021 + r.x * 9) + 0.5 * sin(L.x * 0.05 + L.z * 0.031), sin((L.x + L.y) * 0.024 + r.y * 9) + 0.5 * sin(L.z * 0.043 - L.x * 0.02));
return normalize(float3(r * 0.007 + w * 0.0011, 1));""", Id=m.node("TextureCoordinate", coordinate_index=1), L=m.local()), "NORMAL")
m.done()

# ---------------------------------------------------------------------------------------------------- signs, lamps, cloth, fruit and flowers
m = Mat("M_ShopSign")
tint, uv = m.tint(), m.node("TextureCoordinate")
ink = m.node("TextureSample", texture=TEX["T_ShopSigns"][0], sampler_type=ST.SAMPLERTYPE_COLOR)
assert mel.connect_material_expressions(uv, "", ink, "UVs")
shine = m.custom(1, "return A * pow(V.a, 1.4);", A=(ink, "A"), V=tint)
m.out(m.custom(3, "return C * V.rgb * lerp(1, 0.35, S);", C=(ink, "RGB"), V=tint, S=shine), "BASE_COLOR")
m.out(m.custom(1, "return lerp(0.62, 0.32, S);", S=shine), "ROUGHNESS")
m.out(m.node("Constant", r=0.4), "SPECULAR")
m.out(m.custom(3, """float3 c = C * V.rgb;
c = (c + 0.06 * dot(c, 0.33)) * S;
float gain = lerp(DayLight, NightLight, Night), least = lerp(DayLeast, NightLeast, Night), most = lerp(DayMost, NightMost, Night), ceiling = 2.6, spill = 1;
""" + SCREEN, C=(ink, "RGB"), V=tint, S=shine, Night=m.night(), **{k: m.scalar(k, v) for k, v in dict(DayLight=1.6, DayLeast=0.25, DayMost=0.70, NightLight=7.0, NightLeast=1.6, NightMost=2.8).items()}), "EMISSIVE_COLOR")
m.done()

# ---------------------------------------------------------------------------------------------------- metal
m = Mat("M_ShopMetal")
tint, at = m.tint(), m.local()
dirt = m.custom(1, DIRT + "return D.at(L);", L=at)
m.out(m.custom(3, "return lerp(V.rgb, lerp(V.rgb * 0.45, float3(0.05, 0.045, 0.038), 0.5), G * lerp(0.8, 0.5, V.a));", V=tint, G=dirt), "BASE_COLOR")
m.out(m.custom(1, "return V.a;", V=tint), "METALLIC")
# Never below 0.4: smoother things get a traced reflection, and those rays start inside the coarse distance field of the wall and come back black.
m.out(m.custom(1, DIRT + "return saturate(0.41 + 0.07 * D.n(L * 0.09) + 0.30 * G);", G=dirt, L=at), "ROUGHNESS")
m.done()

# ---------------------------------------------------------------------------------------------------- stone
QUARTER = """int kind = (int)round(saturate(V.a) * 3);
float2 g = UV * float2(0.5, -0.5), home = float2(kind % 2, kind / 2) * 0.5;
float2 dx = clamp(ddx(g) * 0.4375, -0.02, 0.02), dy = clamp(ddy(g) * 0.4375, -0.02, 0.02);
float2 at = home + 0.03125 + frac(g) * 0.4375;
"""
m = Mat("M_ShopStone")
tint, uv, at = m.tint(), m.node("TextureCoordinate"), m.local()
dirt = m.custom(1, DIRT + "return D.at(L);", L=at)
look = m.custom(4, QUARTER + "return T.SampleGrad(TSampler, at, dx, dy);", V=tint, UV=uv, T=m.texture("T_ShopStone_D"))
m.out(m.custom(3, "float3 c = K.rgb * V.rgb * 1.15; return lerp(c, c * float3(0.36, 0.33, 0.30), G);", K=look, V=tint, G=dirt), "BASE_COLOR")
m.out(m.custom(1, "return saturate(K.a + 0.30 * G);", K=look, G=dirt), "ROUGHNESS")
m.out(m.custom(3, QUARTER + """float2 n = T.SampleGrad(TSampler, at, dx, dy).rg * 2 - 1;
return normalize(float3(n * float2(1, -1) * 0.9, sqrt(saturate(1 - dot(n, n)))));""", V=tint, UV=uv, T=m.texture("T_ShopStone_N")), "NORMAL")
m.done()

# ---------------------------------------------------------------------------------------------------- wood
m = Mat("M_ShopWood")
tint, at = m.tint(), m.local()
uv = m.custom(2, "return UV * float2(0.5, 2.0);", UV=m.node("TextureCoordinate"))
look, bump = (m.node("TextureSample", texture=TEX[n][0], sampler_type=TEX[n][1]) for n in ("T_ShopWood_D", "T_ShopWood_N"))
for n in (look, bump): assert mel.connect_material_expressions(uv, "", n, "UVs")
dirt = m.custom(1, DIRT + "return D.at(L);", L=at)
m.out(m.custom(3, "float3 c = V.rgb * pow(K, 1.25) * 2.1; return lerp(c, c * 0.42, G);", K=(look, "RGB"), V=tint, G=dirt), "BASE_COLOR")
m.out(m.custom(1, "return saturate(A - 0.08 + 0.35 * G);", A=(look, "A"), G=dirt), "ROUGHNESS")
m.out(bump, "NORMAL", "RGB")
m.done()

# ---------------------------------------------------------------------------------------------------- plain glass
m = Mat("M_ShopGlass")
m.out(m.custom(3, "return V.rgb * 0.35;", V=m.tint()), "BASE_COLOR")
m.out(m.node("Constant", r=0.05), "ROUGHNESS")
m.out(m.node("Constant", r=1.0), "SPECULAR")
m.done()
