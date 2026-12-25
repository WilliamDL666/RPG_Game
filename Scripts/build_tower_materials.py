"""Builds the skyline's materials in /Game/City/Towers from the textures of make_tower_textures.py.

  HV_BATCH=build_tower_materials.py  (see import_batch.py; HV_TOWER_TEX=0 skips the texture import)

M_TowerGlass  opaque glass: mirrors the sky with a slight tilt, bow and waviness per pane; behind it rooms by interior mapping (ceiling lights, blinds,
              furniture, back walls from T_TwrRooms); after dark about a third of the rooms are lit, offices by whole floors ("Night" in MPC_City)
M_TowerWall   stone, brick, concrete, metal and roofs: one tiling surface along the wall, clouds of tone, rain streaks under every ledge
M_TowerLeaf   hedges and trees
MI_Twr_<skin> the instances the meshes use; slot names -> skins are in SourceArt/City/Towers/towers.json

How the mesh talks to these materials (UV0..UV2) is written at the top of blender_build_towers.py. Unreal turns V round, hence the 1 - y below.
Every building differs by PerInstanceRandom and its position, so one mesh can stand in the city many times."""
import os

import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/City/Towers", unreal.MaterialProperty
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(ROOT, "SourceArt", "City", "Towers", "Textures")
MPC = unreal.load_asset("/Game/City/MPC_City")
ST, TC = unreal.MaterialSamplerType, unreal.TextureCompressionSettings

TEX = {}
for file in sorted(os.listdir(SRC)):
    name = os.path.splitext(file)[0]
    if not file.endswith(".png"):
        continue
    if os.environ.get("HV_TOWER_TEX", "1") == "1" or not eal.does_asset_exist(FOLDER + "/" + name):
        task = unreal.AssetImportTask()
        for k, v in dict(filename=os.path.join(SRC, file), destination_path=FOLDER, destination_name=name, automated=True, replace_existing=True, save=False).items():
            task.set_editor_property(k, v)
        tools.import_asset_tasks([task])
        t = unreal.load_asset(FOLDER + "/" + name)
        t.set_editor_property("srgb", name.endswith("_D") or name == "T_TwrRooms")
        t.set_editor_property("compression_settings", TC.TC_NORMALMAP if name.endswith("_N") else TC.TC_BC7)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if name.endswith("_N") else unreal.TextureGroup.TEXTUREGROUP_WORLD)
        eal.save_loaded_asset(t)
    TEX[name] = unreal.load_asset(FOLDER + "/" + name)


class Mat:
    def __init__(self, name):
        path = FOLDER + "/" + name
        self.name = name
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        for k, v in dict(blend_mode=unreal.BlendMode.BLEND_OPAQUE, two_sided=False, tangent_space_normal=False, used_with_nanite=True, used_with_instanced_static_meshes=True).items():
            self.m.set_editor_property(k, v)
        self.y = 0

    def node(self, kind, **props):
        self.y += 90
        n = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, name, value): return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def vector(self, name, *value): return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value))

    def custom(self, size, code, more=None, **inputs):
        """HLSL node; `more` names extra outputs and their sizes."""
        kind = lambda n: getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % n)
        c = self.node("Custom", code=code, output_type=kind(size))
        pins = []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        c.set_editor_property("inputs", pins)
        extra = []
        for name, n in (more or {}).items():
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", kind(n))
            extra.append(o)
        if extra:
            c.set_editor_property("additional_outputs", extra)
        for name, src in inputs.items():
            src, out = src if isinstance(src, tuple) else (src, "")
            assert mel.connect_material_expressions(src, out, c, name), (self.name, name)
        return c

    def out(self, src, key, pin=""):
        assert mel.connect_material_property(src, pin, getattr(P, "MP_" + key)), (self.name, key)

    def link(self, a, b, pin, out=""):
        assert mel.connect_material_expressions(a, out, b, pin), (self.name, pin)

    def seed(self):
        """A number per building: instances by their random, single actors by where they stand."""
        return self.custom(1, "float3 O = WSDemote(At); return frac(R * 7.313 + frac(sin(dot(floor(O.xy / 50), float2(12.9898, 78.233))) * 43758.5453));", R=self.node("PerInstanceRandom"), At=self.node("ObjectPositionWS"))

    def done(self):
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        s = mel.get_statistics(self.m)
        unreal.log("HeroVerse: built %s, %d pixel instructions, %d samplers" % (self.name, s.num_pixel_shader_instructions, s.num_samplers))


FRAME = """float3 T = abs(N.z) > 0.9 ? float3(1, 0, 0) : normalize(float3(-N.y, N.x, 0)); float3 B = cross(N, T);
"""
HASH = """struct FH { float h(float2 p, float s) { float3 q = frac(float3(p.xyx) * float3(0.1031, 0.1030, 0.0973) + s * 0.731); q += dot(q, q.yzx + 33.33); return frac((q.x + q.y) * q.z); } } R;
"""

# ---------------------------------------------------------------- glass
m = Mat("M_TowerGlass")
uv0, uv1, uv2 = [m.node("TextureCoordinate", coordinate_index=i) for i in range(3)]
where, normal, eye, dist, seed = m.node("WorldPosition"), m.node("VertexNormalWS"), m.node("CameraVectorWS"), m.node("PixelDepth"), m.seed()
night = m.node("CollectionParameter", collection=MPC, parameter_name="Night")
noise = m.node("TextureObject", texture=TEX["T_TwrNoise"], sampler_type=ST.SAMPLERTYPE_LINEAR_COLOR)
rooms = m.node("TextureObject", texture=TEX["T_TwrRooms"], sampler_type=ST.SAMPLERTYPE_COLOR)

pane = m.custom(3, HASH + FRAME + """float3 P = WSDemote(WP);
float2 q = float2(UV1.x, 1 - UV1.y), id = floor(q);
q -= id + 0.5;
float3 h = float3(R.h(id, Seed), R.h(id, Seed + 3.1), R.h(id, Seed + 7.7));
// Most panes sit true, a few lean; sealed panes bulge or suck in with the weather; rolled glass is never quite flat.
float2 lean = (h.xy - 0.5) * 2;
float2 slope = lean * abs(lean) * Tilt - q * (h.z - 0.35) * Bow;
float calm = saturate(1 - Dist / 45000);
if (calm > 0) slope += (Texture2DSampleLevel(Noise, NoiseSampler, float2(dot(P, T), P.z) / 1900 + h.xy, 2 + 5 * (1 - calm)).ra - 0.5) * Wave * calm;
return normalize(N + T * slope.x + B * slope.y);""", UV1=uv1, WP=where, N=normal, Dist=dist, Seed=seed, Noise=noise, Tilt=m.scalar("Tilt", 0.016), Bow=m.scalar("Bow", 0.022), Wave=m.scalar("Wave", 0.02))

look = m.custom(3, HASH + FRAME + """float3 P = WSDemote(WP);
float kind = floor(UV2.x * 0.1 + 0.001), wide = UV2.x - kind * 10, tall = 1 - UV2.y;
F0 = Mirror; Metal = 1;
float grain = Texture2DSampleLevel(Noise, NoiseSampler, float2(dot(P, T), P.z) / 700, 1 + log2(1 + Dist / 1500)).r;
Rough = 0.035 + 0.07 * grain * grain;
[branch] if (kind > 3.5) {
  [branch] if (kind > 4.5) { F0 = float3(0.42, 0.50, 0.49); Metal = 0; Rough = 0.32; return 0; }      // frosted
  float3 tint = tall < 1.5 ? float3(1, 0.03, 0.015) : tall < 2.5 ? float3(0.72, 0.86, 1) : float3(1, 0.66, 0.36);
  F0 = float3(0.5, 0.5, 0.5); Metal = 0; Rough = 0.4;
  return tint * lerp(0.35, tall < 1.5 ? 14 : 3.2, Night); }

// What stands across the street: Lumen loses it a few hundred metres out, so the mirror is dimmed where a neighbour would hide the sky.
float nv = saturate(dot(PN, V));
float3 mir = reflect(-V, PN);
float reach = 3400 / max(dot(mir, N), 0.12);
float2 far = float2(dot(P.xy + mir.xy * reach, T.xy) / 2900 + Seed * 40, P.z + mir.z * reach);
float house = floor(far.x), roofline = 3000 + 15000 * pow(R.h(float2(house, 5), Seed), 1.7);
float2 win = abs(frac(float2(far.x * 9, far.y / 380)) - 0.5);
float hidden = smoothstep(roofline + 60, roofline - 60, far.y) * smoothstep(0.0, 0.02, frac(far.x)) * smoothstep(1.0, 0.98, frac(far.x));
F0 *= 1 - Ghost * hidden * (win.x < 0.3 && win.y < 0.28 ? 0.62 : 0.85) * smoothstep(0.02, 0.25, dot(mir, N));
[branch] if (kind > 1.5 && kind < 2.5) { F0 *= 0.80; return 0; }                                         // spandrel panels

float2 r = float2(UV0.x, 1 - UV0.y), cell = floor(r), f = r - cell;
bool home = kind > 0.5 && kind < 1.5, hall = kind > 2.5;
float a = R.h(cell, Seed), b = R.h(cell, Seed + 1.7), c = R.h(cell, Seed + 4.3), g = R.h(float2(cell.y, 11), Seed + 2.9), e = R.h(float2(cell.y, 23), Seed + 6.1);

// Who is still in: offices work by floors, homes by rooms; every room has its own hour.
float share = hall ? 1 : home ? 0.37 : g > 0.80 ? 0.93 : g > 0.55 ? 0.46 : g > 0.25 ? 0.13 : 0.03;
float on = step(a, share) * (hall ? 1 : smoothstep(b * 0.7, b * 0.7 + 0.25, Night) * 0.97 + (home ? 0.03 : 0.5) * step(b, 0.62) * (1 - Night));
float w = home ? c * 0.55 : saturate(e * 1.25 - 0.1 + (c - 0.5) * 0.15);
float3 lamp = w < 0.5 ? lerp(float3(1, 0.50, 0.19), float3(1, 0.70, 0.40), w * 2) : lerp(float3(1, 0.84, 0.62), float3(0.74, 0.90, 1), w * 2 - 1);
if (home && c > 0.93) lamp = float3(0.35, 0.55, 1);                                                        // a television
float power = on * lerp(0.10, Glow, Night) * (home ? 0.35 + 0.9 * b * b : hall ? 0.42 : 0.65 + 0.5 * c);
float day = Daylight * (1 - Night) + 0.004;

float3 col;
float gone = saturate(Dist / 60000 - 0.5);
float3 flat = float3(0.30, 0.29, 0.28) * (lamp * power * 1.15 + day * 0.45);
// Lumen photographs every wall straight on for its bounce light: a ray into the room says nothing there, the room's average does.
#if LUMEN_CARD_CAPTURE
gone = 1;
#endif
[branch] if (gone > 0.99) col = flat;
else {
  float3 d = float3(-dot(V, T), -dot(V, B), max(dot(V, N), 0.03));
  d.xy += step(abs(d.xy), 1e-4) * 3e-4;      // before the far corner is chosen: a ray along an axis must not meet the wall behind it, exp(-deep) would be endless light
  float3 p = float3(f.x * wide, f.y * tall, 0), s = float3(d.x > 0 ? wide : 0, d.y > 0 ? tall : 0, hall ? 9 : home ? 3.2 + 2.5 * c : 4.5 + 6 * e);
  float3 t = (s - p) / d;
  float k = max(min(t.x, min(t.y, t.z)), 0);
  float3 at = p + d * k;
  float pix = 2 / (View.ViewToClip[0][0] * View.ViewSizeAndInvSize.x);
  float lod = clamp(log2((Dist * 0.01 + k) * pix * 512 / wide), 0, 6), edge = exp2(lod) / 1024;
  float row = home ? 1 : 0;
  float3 paint = home ? lerp(float3(0.62, 0.55, 0.46), float3(0.50, 0.56, 0.58), b) : lerp(float3(0.66, 0.66, 0.64), float3(0.42, 0.45, 0.48), b * b), alb;
  float wash = 1, bulb = 0;
  if (k >= t.z) {
    float2 uv = clamp(float2(at.x / wide, 1 - at.y / tall), edge, 1 - edge);
    if (hall) {      // lobby: timber slats and stone in turn, washed from a cove under the ceiling
      float bay = frac(at.x / 3.1 + c), slab = step(0.012, frac(at.x / 1.03)) * step(0.02, frac(at.y / 1.35));
      alb = bay < 0.42 ? float3(0.27, 0.15, 0.075) * (0.45 + 0.55 * step(0.3, frac(at.x * 7))) : lerp(float3(0.36, 0.33, 0.29), float3(0.20, 0.21, 0.23), b) * (0.6 + 0.4 * slab);
      wash = 0.16 + 1.15 * exp(-(tall - at.y) * 0.9) + 0.3 * exp(-abs(at.y - 0.15) * 3);
    } else alb = Texture2DSampleLevel(Rooms, RoomsSampler, (float2(floor(c * 4), row) + uv) * 0.25, lod).rgb;
    if (!hall) wash = 0.62 + 0.5 * at.y / tall;
  } else if (k >= t.y) {
    if (d.y > 0) {
      alb = float3(0.74, 0.74, 0.72);
      float2 fix = abs(frac(home ? float2(at.x / wide, at.z / 3.4) : at.xz / float2(b > 0.5 ? 1.5 : 3, b > 0.5 ? 2.4 : 1.6)) - 0.5);
      bulb = home ? step(length(fix * float2(wide, 3.4)), 0.24) : step(fix.x, b > 0.5 ? 0.40 : 0.44) * step(fix.y, 0.055);
      wash = 0.75;
    } else { alb = home ? float3(0.30, 0.19, 0.11) : lerp(float3(0.10, 0.11, 0.13), float3(0.30, 0.28, 0.25), b); wash = 0.75; }
  } else { alb = paint; wash = 0.55 + 0.45 * at.y / tall; }
  float deep = at.z;
  if (hall) {
    if (k < t.z && k >= t.y && d.y <= 0) { alb = lerp(float3(0.17, 0.16, 0.15), float3(0.07, 0.07, 0.075), step(0.5, frac(at.x / 2.4 + floor(at.z / 1.2) * 0.5))); wash = 0.4 + 0.5 * exp(-(s.z - at.z) * 0.5); }
    if (k < t.z && k >= t.y && d.y > 0) { alb = float3(0.46, 0.44, 0.41); wash = 0.45; bulb = step(length(frac(at.xz / 1.8) - 0.5), 0.055) * 1.6; }
    float td = 6.4 / d.z, tc = 3.6 / d.z;
    float3 q = p + d * td;
    if (td < k && q.y < 1.12 && abs(q.x - wide * 0.5) < min(wide * 0.3, 1.9)) { alb = q.y > 1.05 ? float3(0.6, 0.58, 0.55) : float3(0.10, 0.075, 0.055); wash = 0.5; bulb = step(q.y, 0.10) * 0.35; deep = q.z; }
    q = p + d * tc;
    if (tc < k && min(q.x, wide - q.x) < 0.26 && min(q.x, wide - q.x) > -0.01) { alb = float3(0.40, 0.38, 0.35); wash = 0.35 + 0.8 * exp(-(tall - q.y) * 1.1); bulb = 0; deep = q.z; }
  }
  float tf = (0.7 + 1.1 * a) / d.z;
  if (!hall && tf < k) {
    float3 q = p + d * tf;
    float2 uv = clamp(float2(q.x / wide, 1 - q.y / tall), edge, 1 - edge);
    float4 thing = Texture2DSampleLevel(Rooms, RoomsSampler, (float2(floor(b * 4), 2 + row) + uv) * 0.25, lod);
    alb = lerp(alb, thing.rgb, thing.a); wash = lerp(wash, 0.7, thing.a); bulb *= 1 - thing.a; deep = lerp(deep, q.z, thing.a);
  }
  col = alb * (lamp * power * wash * 1.35 + day * float3(0.86, 0.95, 1.08) * exp(-deep * 0.42)) + bulb * lamp * power * 3.5;

  // Blinds come down from the window head, some all the way; behind them a lit room only glows.
  float pull = home ? (c < 0.55 ? c * 1.9 : 0) : (R.h(floor(float2(UV1.x, cell.y)), Seed) < BlindShare ? 0.12 + 0.6 * R.h(cell, Seed + 8.8) * R.h(floor(float2(UV1.x, cell.y)), Seed + 5.2) + 0.28 * step(0.93, b) : 0);
  float bottom = Head - pull * (Head - 0.16);
  if (!hall && pull > 0.02) {
    float cover = smoothstep(bottom - 0.004, bottom + 0.004, f.y);
    float slat = lerp(0.72 + 0.28 * abs(frac(f.y * tall * 18) - 0.5) * 2, 0.86, saturate(Dist / 3500 - 0.4));
    float3 cloth = home ? lerp(float3(0.62, 0.58, 0.50), float3(0.45, 0.47, 0.50), a) : lerp(float3(0.20, 0.20, 0.195), float3(0.42, 0.405, 0.365), a);
    col = lerp(col, cloth * slat * (day * 2.1 + lamp * power * 0.62), cover * 0.96);
  }
  col = lerp(col, flat, gone);
}
float f0 = dot(F0, 0.333);
return col * Through * (1 - (f0 + (1 - f0) * pow(1 - nv, 5)));""", more=dict(F0=3, Rough=1, Metal=1), UV0=uv0, UV1=uv1, UV2=uv2, WP=where, N=normal, PN=pane, V=eye, Dist=dist, Night=night, Seed=seed, Noise=noise, Rooms=rooms,
                Mirror=m.vector("Mirror", 0.30, 0.34, 0.37, 1), Through=m.vector("Through", 0.8, 0.88, 0.9, 1), Glow=m.scalar("Glow", 1.15), Daylight=m.scalar("Daylight", 0.065), Head=m.scalar("Head", 0.88),
                BlindShare=m.scalar("BlindShare", 0.45), Ghost=m.scalar("Ghost", 0.55))
m.out(look, "EMISSIVE_COLOR", "return"); m.out(look, "BASE_COLOR", "F0"); m.out(look, "ROUGHNESS", "Rough"); m.out(look, "METALLIC", "Metal"); m.out(pane, "NORMAL")
m.done()
GLASS = m.m

# ---------------------------------------------------------------- walls
m = Mat("M_TowerWall")
uv0, uv1 = [m.node("TextureCoordinate", coordinate_index=i) for i in range(2)]
where, normal, seed, dist = m.node("WorldPosition"), m.node("VertexNormalWS"), m.seed(), m.node("PixelDepth")
tile = m.custom(2, "return UV / Metres + floor(Seed * 7) * 0.25 * float2(1, 0);", UV=uv0, Metres=m.scalar("Metres", 4.8), Seed=seed)   # V runs down the wall after the import, as in the pictures
skin = m.node("TextureSampleParameter2D", parameter_name="Skin", texture=TEX["T_TwrStone_D"], sampler_type=ST.SAMPLERTYPE_COLOR)
bump = m.node("TextureSampleParameter2D", parameter_name="Bumps", texture=TEX["T_TwrStone_N"], sampler_type=ST.SAMPLERTYPE_NORMAL)
m.link(tile, skin, "UVs"); m.link(tile, bump, "UVs")
PLANE = """float3 P = WSDemote(WP); bool lying = abs(N.z) > 0.6; float2 W = lying ? P.xy : float2(dot(P.xy, normalize(float2(-N.y, N.x) + 1e-5)), P.z);
"""
broad = m.node("TextureSample", texture=TEX["T_TwrNoise"], sampler_type=ST.SAMPLERTYPE_LINEAR_COLOR)
rain = m.node("TextureSample", texture=TEX["T_TwrNoise"], sampler_type=ST.SAMPLERTYPE_LINEAR_COLOR)
m.link(m.custom(2, PLANE + "return W / 2700 + Seed;", WP=where, N=normal, Seed=seed), broad, "UVs")
m.link(m.custom(2, PLANE + "return lying ? W / 600 : float2(W.x / 420, UV1.x * 0.035);", WP=where, N=normal, UV1=uv1), rain, "UVs")
wall = m.custom(3, """float3 P = WSDemote(WP);
float tone = 1 - UV1.y, below = max(UV1.x, 0);
float3 c = Skin.rgb * 2 * lerp(TintA, TintB, Seed);
c = lerp(c, Joint * (0.7 + 0.6 * Skin.r), A * JointShare);
c *= (1 + (tone - 0.5) * 0.9) * (1 + (Broad.r - 0.5) * Clouds) * (1 + (Broad.a - 0.5) * Clouds * 0.35);
// Rain washes soot down from every ledge in streaks; the foot of the wall and undersides stay dirty, flat tops gather dust.
float up = saturate(N.z * 2 - 1), down = saturate(-N.z * 2 - 1);
float run = exp(-below * 0.30) * smoothstep(0.10, 0.65, below) * smoothstep(0.55, 0.85, Rain.g) + 0.22 * exp(-below * 2.2) * (0.5 + Rain.g) + 0.22 * smoothstep(0.55, 0.9, Broad.r + (Rain.r - 0.5) * 0.4);
float dirt = saturate(Dirt * lerp(run + 0.45 * exp(-max(P.z, 0) / 160) * (0.5 + Rain.a * 0.5), 0.35 + 0.3 * Rain.a, max(up, down)));
c = lerp(c, c * float3(0.36, 0.33, 0.30), dirt);
c = lerp(c, float3(0.24, 0.23, 0.21), up * Dirt * 0.35);
Rough = saturate(Roughness + (0.5 - Skin.g) * 0.35 + dirt * 0.22 + A * 0.1);
Metal = Metallic * (1 - 0.6 * dirt) * (1 - 0.5 * up * Dirt);
return c;""", more=dict(Rough=1, Metal=1), WP=where, N=normal, UV1=uv1, Seed=seed, Skin=(skin, "RGB"), A=(skin, "A"), Broad=(broad, "RGBA"), Rain=(rain, "RGBA"),
                TintA=m.vector("TintA", 0.5, 0.46, 0.4, 1), TintB=m.vector("TintB", 0.5, 0.46, 0.4, 1), Joint=m.vector("Joint", 0.3, 0.29, 0.27, 1), JointShare=m.scalar("JointShare", 0.5),
                Clouds=m.scalar("Clouds", 0.45), Dirt=m.scalar("Dirt", 0.7), Roughness=m.scalar("Roughness", 0.8), Metallic=m.scalar("Metallic", 0.0))
face = m.custom(3, FRAME + "float2 s = Bump.xy * Strength * saturate(1.3 - Dist / 9000); return normalize(N * max(Bump.z, 0.2) + T * s.x - B * s.y);", N=normal, Bump=(bump, "RGB"), Strength=m.scalar("Strength", 1.0), Dist=dist)
m.out(wall, "BASE_COLOR", "return"); m.out(wall, "ROUGHNESS", "Rough"); m.out(wall, "METALLIC", "Metal"); m.out(face, "NORMAL")
m.done()
WALLS = m.m

# ---------------------------------------------------------------- leaves
m = Mat("M_TowerLeaf")
uv1, normal, seed = m.node("TextureCoordinate", coordinate_index=1), m.node("VertexNormalWS"), m.seed()
leaf = m.custom(3, "float t = saturate(1 - UV1.y); return lerp(float3(0.012, 0.028, 0.008), lerp(float3(0.085, 0.16, 0.030), float3(0.13, 0.15, 0.035), Seed), t * t);", UV1=uv1, Seed=seed)
soft = m.custom(3, "return normalize(N + float3(0, 0, 0.9));", N=normal)
m.out(leaf, "BASE_COLOR"); m.out(soft, "NORMAL"); m.out(m.node("Constant", r=0.62), "ROUGHNESS")
m.done()

# ---------------------------------------------------------------- instances
def instance(name, parent, scalars=None, vectors=None, textures=None):
    path = FOLDER + "/MI_Twr_" + name
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset("MI_Twr_" + name, FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.clear_all_material_instance_parameters(mi)
    mel.set_material_instance_parent(mi, parent)
    for k, v in (scalars or {}).items(): mel.set_material_instance_scalar_parameter_value(mi, k, v)
    for k, v in (vectors or {}).items(): mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1))
    for k, v in (textures or {}).items(): mel.set_material_instance_texture_parameter_value(mi, k, v)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)


for name, mirror, through, extra in (
        ("Silver", (0.33, 0.37, 0.40), (0.72, 0.80, 0.82), {}),
        ("Blue", (0.24, 0.33, 0.40), (0.62, 0.78, 0.86), {}),
        ("BronzeGlass", (0.30, 0.20, 0.125), (0.72, 0.54, 0.38), dict(BlindShare=0.7)),
        ("Smoke", (0.135, 0.145, 0.155), (0.62, 0.62, 0.62), {}),
        ("Clear", (0.13, 0.145, 0.15), (0.92, 0.95, 0.94), dict(Head=0.86)),
        ("Green", (0.20, 0.29, 0.27), (0.66, 0.84, 0.76), {}),
        ("Old", (0.10, 0.115, 0.12), (0.86, 0.90, 0.86), dict(Head=0.80, BlindShare=0.6, Tilt=0.03, Wave=0.035))):
    instance(name, GLASS, extra, dict(Mirror=mirror, Through=through))


def skin_set(x): return dict(Skin=TEX["T_Twr%s_D" % x], Bumps=TEX["T_Twr%s_N" % x])


STONE, BRICK, CAST, PLAIN, ROOF = [skin_set(x) for x in ("Stone", "Brick", "Concrete", "Plain", "Roof")]
for name, a, b, tex, s in (
        ("Limestone", (0.50, 0.44, 0.35), (0.44, 0.40, 0.34), STONE, dict(Roughness=0.82, Dirt=0.42)),
        ("LimestoneDark", (0.27, 0.235, 0.19), (0.23, 0.21, 0.185), STONE, dict(Roughness=0.8)),
        ("Travertine", (0.50, 0.42, 0.32), (0.46, 0.41, 0.34), STONE, dict(Roughness=0.45, Dirt=0.4)),
        ("Granite", (0.085, 0.085, 0.09), (0.12, 0.095, 0.085), STONE, dict(Roughness=0.32, Dirt=0.4, JointShare=0.25)),
        ("Terracotta", (0.60, 0.57, 0.49), (0.56, 0.54, 0.50), STONE, dict(Roughness=0.36, Dirt=0.75, JointShare=0.6)),
        ("BrickRed", (0.205, 0.070, 0.045), (0.165, 0.062, 0.046), BRICK, dict(Metres=2.4, Roughness=0.86)),
        ("BrickBuff", (0.40, 0.28, 0.165), (0.34, 0.25, 0.16), BRICK, dict(Metres=2.4, Roughness=0.86, Dirt=0.85)),
        ("BrickGrey", (0.165, 0.160, 0.155), (0.20, 0.17, 0.145), BRICK, dict(Metres=2.4, Roughness=0.84)),
        ("BrickDark", (0.060, 0.056, 0.055), (0.085, 0.060, 0.050), BRICK, dict(Metres=2.4, Roughness=0.8)),
        ("BrickWhite", (0.56, 0.54, 0.50), (0.50, 0.49, 0.47), BRICK, dict(Metres=2.4, Roughness=0.6)),
        ("Concrete", (0.29, 0.28, 0.26), (0.32, 0.30, 0.27), CAST, dict(Roughness=0.86, Dirt=0.5, Clouds=0.6)),
        ("ConcreteDark", (0.20, 0.195, 0.185), (0.22, 0.20, 0.18), CAST, dict(Roughness=0.86, Dirt=0.45, Clouds=0.6)),
        ("ConcreteWhite", (0.57, 0.56, 0.53), (0.52, 0.50, 0.46), CAST, dict(Roughness=0.68, Dirt=0.5, Strength=0.5, Clouds=0.3)),
        ("IronCream", (0.50, 0.47, 0.38), (0.36, 0.40, 0.40), PLAIN, dict(Roughness=0.45, Dirt=0.7)),
        ("GreenPaint", (0.055, 0.105, 0.085), (0.075, 0.055, 0.045), PLAIN, dict(Roughness=0.42, Dirt=0.6)),
        ("WhiteMetal", (0.62, 0.62, 0.60), (0.58, 0.58, 0.57), PLAIN, dict(Roughness=0.42, Dirt=0.35, Clouds=0.15)),
        ("Alu", (0.50, 0.52, 0.54), (0.46, 0.47, 0.48), PLAIN, dict(Roughness=0.36, Metallic=1.0, Dirt=0.35, Clouds=0.2)),
        ("DarkMetal", (0.055, 0.056, 0.060), (0.070, 0.064, 0.058), PLAIN, dict(Roughness=0.40, Metallic=0.4, Dirt=0.3, Clouds=0.25)),
        ("BlackSteel", (0.022, 0.022, 0.024), (0.030, 0.027, 0.024), PLAIN, dict(Roughness=0.42, Metallic=0.2, Dirt=0.3, Clouds=0.25)),
        ("Bronze", (0.105, 0.080, 0.058), (0.075, 0.072, 0.066), PLAIN, dict(Roughness=0.44, Metallic=0.75, Dirt=0.4)),
        ("Brass", (0.42, 0.27, 0.12), (0.36, 0.24, 0.13), PLAIN, dict(Roughness=0.34, Metallic=1.0, Dirt=0.35, Clouds=0.25)),
        ("RoofDark", (0.105, 0.103, 0.10), (0.15, 0.145, 0.135), ROOF, dict(Roughness=0.92, Dirt=0.6, Clouds=0.8)),
        ("RoofPale", (0.34, 0.335, 0.32), (0.27, 0.265, 0.25), ROOF, dict(Roughness=0.9, Dirt=0.7, Clouds=0.8))):
    joint = (0.36, 0.34, 0.30) if tex is BRICK and name not in ("BrickDark", "BrickGrey") else tuple(v * 0.45 for v in a)
    s = dict(dict(JointShare=0.85 if tex is BRICK else 0.5 if tex is not PLAIN and tex is not ROOF else 0.0), **s)
    instance(name, WALLS, s, dict(TintA=a, TintB=b, Joint=joint), tex)
unreal.log("HeroVerse: tower materials done")
