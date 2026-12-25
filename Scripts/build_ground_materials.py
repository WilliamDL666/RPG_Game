"""Builds the street materials in /Game/City/Ground from the textures of make_ground_textures.py.

M_Asphalt     roads: aggregate, polished wheel tracks, tar sealing, patches, oil, damp and puddles. Follows the world, so slabs of any size join up
M_RoadPaint   the same road with worn paint on it, so chips show the asphalt below (MI_Paint_White / _Yellow / _Bus / _Bike / _Iron)
M_Crosswalk   the thicker, more worn paint of crossings and stop lines
M_Sidewalk    concrete flags with tooled joints, gum and stains (MI_Sidewalk_World for slabs without flag UVs, MI_Kerb granite, MI_Tactile warning plates)
M_StreetBits  leaves, litter and iron lids: vertex colours and the same weather
MPC_Ground    Wet: 0 dry, 0.22 a fair day, 0.6 hosed down for the camera in the evening, 1 rain (set by CityAtmosphere; 0.05 without it)

What the meshes tell the materials (blender_build_ground.py): UV1.y = metres from the middle of the road, vertex green 0 = has traffic lanes,
vertex red = 0 at the edge of paint to 1 three centimetres inside it. A mesh without any of this still works.

Run in the editor's python commandlet:  HV_BATCH=build_ground_materials.py  (HV_GROUND_TEXTURES=0 skips the textures, =Wear,Grime imports those)"""
import os

import unreal

mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
FOLDER, P = "/Game/City/Ground", unreal.MaterialProperty
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt/City/Ground")
TC, ST = unreal.TextureCompressionSettings, unreal.MaterialSamplerType

# name: (compression, sRGB, sampler)
TEXTURES = {
    "Asphalt_BC": (TC.TC_BC7, True, ST.SAMPLERTYPE_COLOR), "Asphalt_N": (TC.TC_NORMALMAP, False, ST.SAMPLERTYPE_NORMAL),
    "Concrete_BC": (TC.TC_BC7, True, ST.SAMPLERTYPE_COLOR), "Concrete_N": (TC.TC_NORMALMAP, False, ST.SAMPLERTYPE_NORMAL),
    "Granite_BC": (TC.TC_BC7, True, ST.SAMPLERTYPE_COLOR), "Granite_N": (TC.TC_NORMALMAP, False, ST.SAMPLERTYPE_NORMAL),
    "Wear": (TC.TC_BC7, False, ST.SAMPLERTYPE_LINEAR_COLOR), "Grime": (TC.TC_BC7, False, ST.SAMPLERTYPE_LINEAR_COLOR),
    "Paint": (TC.TC_BC7, False, ST.SAMPLERTYPE_LINEAR_COLOR),
    # Not block compressed: the edge of every puddle is a threshold in this one, and blocks would show.
    "Macro": (TC.TC_VECTOR_DISPLACEMENTMAP, False, ST.SAMPLERTYPE_LINEAR_COLOR)}


def textures(only):
    for key, (pack, srgb, _) in TEXTURES.items():
        if only != ["1"] and key not in only: continue
        name = "T_Gr_" + key
        task = unreal.AssetImportTask()
        for k, v in dict(filename="%s/%s.png" % (SRC, name), destination_path=FOLDER, destination_name=name, automated=True, replace_existing=True, save=False).items():
            task.set_editor_property(k, v)
        tools.import_asset_tasks([task])
        tex = unreal.load_asset(FOLDER + "/" + name)
        tex.set_editor_property("srgb", srgb)
        tex.set_editor_property("compression_settings", pack)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if key.endswith("_N") else unreal.TextureGroup.TEXTUREGROUP_WORLD)
        eal.save_loaded_asset(tex)
        unreal.log("HeroVerse: texture %s %d" % (name, tex.blueprint_get_size_x()))


textures(os.environ.get("HV_GROUND_TEXTURES", "1").split(","))

if not eal.does_asset_exist(FOLDER + "/MPC_Ground"):
    tools.create_asset("MPC_Ground", FOLDER, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
WET = unreal.load_asset(FOLDER + "/MPC_Ground")
known = list(WET.get_editor_property("scalar_parameters"))
wet = known[0] if known else unreal.CollectionScalarParameter()      # the same parameter again: materials hold on to it by its hidden id
wet.set_editor_property("parameter_name", "Wet")
wet.set_editor_property("default_value", 0.05)
WET.set_editor_property("scalar_parameters", [wet])
eal.save_loaded_asset(WET)


class Mat:
    def __init__(self, name):
        path = FOLDER + "/" + name
        self.name = name
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        for flag in ("used_with_nanite", "used_with_instanced_static_meshes"):
            self.m.set_editor_property(flag, True)
        self.m.set_editor_property("tangent_space_normal", False)
        self.y = 0

    def node(self, kind, **props):
        self.y += 90
        n = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, name, value): return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def vector(self, name, *value): return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value))

    def tex(self, key, param=None):
        props = dict(texture=unreal.load_asset(FOLDER + "/T_Gr_" + key), sampler_type=TEXTURES[key][2])
        return self.node("TextureObjectParameter", parameter_name=param, **props) if param else self.node("TextureObject", **props)

    def link(self, src, node, pin):
        src, out = src if isinstance(src, tuple) else (src, "")
        assert mel.connect_material_expressions(src, out, node, pin), (self.name, pin)

    def switch(self, name, yes, no):
        s = self.node("StaticSwitchParameter", parameter_name=name, default_value=False)
        self.link(yes, s, "True")
        self.link(no, s, "False")
        return s

    def axis(self):
        """The road's own forward direction in the world, so wear runs along the street whichever way the slab is turned. Instance space:
        the city is one actor with thousands of instances, and "local" would be that actor, not the slab."""
        t = self.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        self.link(self.node("Constant3Vector", constant=unreal.LinearColor(1, 0, 0, 1)), t, "")
        return t

    def surface(self, code, **inputs):
        """One custom node for the whole surface: base colour as the result, the rest as extra pins."""
        c = self.node("Custom", code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        pins, extra = [], []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        for name, size in (("Rough", 1), ("Bump", 3), ("Spec", 1), ("Shade", 1)):
            out = unreal.CustomOutput()
            out.set_editor_property("output_name", name)
            out.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size))
            extra.append(out)
        c.set_editor_property("inputs", pins)
        c.set_editor_property("additional_outputs", extra)
        for name, src in inputs.items():
            self.link(src, c, name)
        for pin, key in (("return", "BASE_COLOR"), ("Rough", "ROUGHNESS"), ("Bump", "NORMAL"), ("Spec", "SPECULAR"), ("Shade", "AMBIENT_OCCLUSION")):
            assert mel.connect_material_property(c, pin, getattr(P, "MP_" + key)), (self.name, key)
        return c

    def world(self):
        return dict(WP=self.node("WorldPosition"), VN=self.node("VertexNormalWS"), Wet=self.node("CollectionParameter", collection=WET, parameter_name="Wet"))

    def done(self):
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        s = mel.get_statistics(self.m)
        unreal.log("HeroVerse: built %s, %d pixel instructions, %d samples" % (self.name, s.num_pixel_shader_instructions, s.num_pixel_texture_samples))


# ---------------------------------------------------------------- road and road paint
ROAD = """
float2 ax = normalize(Axis.xy + float2(1e-4, 0)), bx = float2(-ax.y, ax.x);
float2 p = float2(dot(WP.xy, ax), dot(WP.xy, bx));            // centimetres along and across the road
float px = max(length(fwidth(p)) * 0.6, 0.3);
float4 m1 = Texture2DSample(M, MSampler, p / 6400), m2 = Texture2DSample(M, MSampler, p / float2(2710, -2710) + 0.37);
float tone = m1.r + m2.r - 1;

// ---- where the wheels run: two polished tracks per lane, drips of oil between them, grit along the kerb
float lat = abs(Lat) * 100 + (m2.a - 0.5) * 30, lanes = (1 - Flag) * step(lat, 655);
float off = abs(frac(lat / 320) * 320 - 160);
float rut = lanes * smoothstep(58, 16, abs(off - 84)) * (0.55 + m1.a), mid = lanes * smoothstep(56, 10, off);
float skid = lanes * smoothstep(0.63, 0.73, m2.r) * smoothstep(14, 8, abs(off - 84 - 24 * (m1.b - 0.5))) * saturate(0.2 + 1.2 * m2.a);   // rubber left by hard braking
float gut = (1 - Flag) * smoothstep(735, 893, lat);

// ---- the road's history: two layers from different parts of town take turns, so nothing repeats in sight
float region = smoothstep(0.42, 0.58, m1.b * 0.65 + m2.b * 0.35);
float4 w = lerp(Texture2DSample(W, WSampler, p / 2400), Texture2DSample(W, WSampler, p / float2(-3050, 2760) + float2(0.31, 0.55)), region);
float sharp = 24 / px;
float tar = saturate((w.r - 0.5 - 0.30 * smoothstep(0.66, 0.78, m2.b)) * sharp + 0.5);
float crack = saturate((w.g - 0.5) * sharp + 0.5) * (1 - tar) * min(1, 1.6 / px);
float age = w.b - 0.5, oil = saturate(w.a * (0.12 + 1.25 * mid) * (1.5 - m1.b));

// ---- stone and bitumen
float4 d = Texture2DSample(D, DSampler, p / 200);
float grain = Texture2DSample(D, DSampler, p.yx / 1130 + 0.21).a - 0.54;
float2 n1 = Texture2DSample(N, NSampler, p / 200).rg * 2 - 1;
float3 base = d.rgb * Bright * (1 + 0.30 * tone + 0.45 * grain) * exp2((age > 0 ? 1.7 : 2.6) * age) * (1 + 0.22 * rut - 0.24 * mid) * (1 - 0.62 * skid);
base = lerp(base, float3(0.052, 0.045, 0.037) * (0.6 + 0.9 * d.a), gut * 0.55);
base = lerp(base, float3(0.010, 0.0095, 0.009), oil * 0.85);
base = lerp(base, float3(0.0125, 0.0125, 0.013) * (1 + grain), tar * 0.93);
base *= 1 - 0.8 * crack;
float rough = 0.90 - 0.10 * d.a - 0.12 * rut + 0.10 * age - 0.34 * oil + 0.06 * gut - 0.15 * skid;
rough = lerp(rough, 0.50, tar);
float bump = (1 - 0.72 * tar) * (1 - 0.40 * oil) * (1 - 0.30 * rut);
float thirst = 1, stone = lerp(d.a, 0.42, tar * 0.8);
"""

PAINT = """
// ---- paint: gone first where wheels cross it, at its edges, and on the tallest stones
float4 q = Texture2DSample(Q, QSampler, p / 300 + 0.13);
float gone = Wear * (0.55 + 0.9 * m1.b) + TyreWear * rut + 0.42 * (1 - Edge) * (1 - Edge) + 0.10 * tone;
float keep = saturate((q.r * 0.78 + (1 - d.a) * 0.22 - gone) * 7 + 0.5) * step(0.004, Edge);
keep *= 1 - 0.75 * saturate((q.g - 0.5) * 6 / px + 0.5) * min(1, 0.5 / px);
float3 coat = Paint.rgb * (1.06 - 0.62 * q.b * Dirt - 0.20 * rut * Dirt - 0.30 * oil) * (0.90 + 0.18 * d.a);
base = lerp(base, coat, keep * Paint.a);
rough = lerp(rough, 0.62 + 0.15 * q.b, keep);
bump *= 1 - 0.55 * keep;
stone = lerp(stone, 0.60 + 0.2 * d.a, keep);
thirst = 1 - 0.55 * keep;
"""

WATER = """
// ---- water finds the low ground first, and there the gaps between the stones
float bowl = m1.g * 0.55 + m2.g * 0.45, more = 0.10 * rut + 0.24 * gut + 0.08 * crack - 0.10 * tar + (age < -0.12 ? 0.05 : 0), low = bowl + more;
// Damp spreads wider and softer than the water that feeds it (the same map, a metre blurred); a hard edge all over the road looks like camouflage.
// The tall stones and the wheel tracks dry first.
float wide = Texture2DSampleLevel(M, MSampler, p / 6400, max(4, log2(px / 6.25))).g * 0.55 + Texture2DSampleLevel(M, MSampler, p / float2(2710, -2710) + 0.37, max(4, log2(px / 2.65))).g * 0.45;
float moist = (lerp(wide, bowl, 0.27) + more) * 0.62 + m1.b * 0.20 + m2.b * 0.18;
float damp = saturate((moist - lerp(0.90, 0.10, saturate(Wet * 1.15)) - 0.10 * (stone - 0.5) - 0.26 * rut * (1 - Wet)) * lerp(8, 3.2, saturate(Wet * 2)) + 0.5) * saturate(Wet * 12);
float depth = (low - lerp(1.03, 0.55, Wet - 0.35 * Wet * (1 - Wet))) * 9;
damp = max(damp, saturate(depth * 0.4 + 1) * saturate(Wet * 12));     // every puddle sits in a dark margin of its own; without it puddles look like ink from the air
float pool = saturate((depth - stone) * lerp(4, 1.4, saturate(px * 0.15 - 0.1)) + 0.4) * saturate(Wet * 12);
base *= lerp(1, lerp(0.82, lerp(0.60, 0.42, Wet), thirst), damp);
base = lerp(base, base * 0.72 + float3(0.0015, 0.0018, 0.0017), pool);
rough = lerp(rough, 0.62 - 0.22 * Wet - 0.14 * (1 - stone) - 0.05 * rut, damp);
rough = lerp(rough, 0.035, pool);
bump *= (1 - 0.42 * damp) * (1 - pool);
float2 sway = (Texture2DSample(N, NSampler, p / 1900 + 0.4).rg * 2 - 1);
float2 slope = n1 * bump + sway * (0.10 * damp + 0.006) * (1 - 0.9 * pool);
[branch] if (Wet > 0.72) {     // rain rings on standing water
  float2 g = p / 17, c = floor(g), f = frac(g) - 0.5;
  float r = frac(sin(dot(fmod(c, 289), float2(12.9898, 78.233))) * 43758.5);
  float t = frac(Time * (0.9 + 0.5 * r) + r * 7), len = length(f) + 1e-3, wave = (len - t * 0.46) * 60;
  slope += f / len * sin(wave) * exp(-wave * wave * 0.05) * (1 - t) * pool * 0.22 * smoothstep(0.72, 0.95, Wet) * saturate(4 / px); }
"""

FINISH = """
float3 T = normalize(Along - VN * dot(Along, VN)), B = cross(VN, T);
Bump = normalize(T * slope.x + B * slope.y + VN * sqrt(saturate(1 - dot(slope, slope))));
Rough = saturate(rough);
Spec = lerp(lerp(0.20, 0.30 + 0.2 * Wet, damp), 0.28, pool);     // dry stone shades its own gloss: with a full highlight sunlit asphalt turns white at a flat angle
Shade = lerp(lerp(0.62, 1, stone), 1, max(pool, saturate(px * 0.4 - 0.3))) * (1 - 0.3 * crack);
return saturate(base);"""


def road(name, paint=None):
    m = Mat(name)
    vc = m.node("VertexColor")
    lateral = m.node("ComponentMask", r=False, g=True, b=False, a=False)
    m.link(m.node("TextureCoordinate", coordinate_index=1), lateral, "")
    pins = dict(m.world(), Axis=m.axis(), Lat=lateral, Flag=(vc, "G"), D=m.tex("Asphalt_BC"), N=m.tex("Asphalt_N"), W=m.tex("Wear"), M=m.tex("Macro"),
                Bright=m.scalar("Bright", 1.25), Time=m.node("Time"))
    code = ROAD
    if paint:
        colour = m.vector("Paint", *paint["colour"])
        pins.update(Edge=(vc, "R"), PaintRGB=(colour, ""), PaintA=(colour, "A"), Q=m.tex("Paint"), Wear=m.scalar("Wear", paint["wear"]),
                    TyreWear=m.scalar("TyreWear", paint["tyre"]), Dirt=m.scalar("Dirt", paint["dirt"]))
        code += "float4 Paint = float4(PaintRGB, PaintA);\n" + PAINT
    code = code + "float3 Along = float3(ax, 0);\n" + WATER + FINISH
    m.surface(code, **pins)
    m.done()
    return m


# ---------------------------------------------------------------- pavement
WALK = """
float2 ax = normalize(Axis.xy + float2(1e-4, 0)), bx = float2(-ax.y, ax.x);
float2 p = float2(dot(WP.xy, ax), dot(WP.xy, bx));
float px = max(length(fwidth(p)) * 0.6, 0.25);
float4 m1 = Texture2DSample(M, MSampler, p / 6400), m2 = Texture2DSample(M, MSampler, p / float2(2710, -2710) + 0.37);
float tone = m1.r + m2.r - 1;
float2 q = OwnUV > 0.5 ? UV * 100 : p, gx = ddx(q), gy = ddy(q);

// ---- each flag was poured on its own day: its own tone, its own piece of the texture
float2 size = float2(FlagX, FlagY), f = frac(UV), e = min(f, 1 - f) * size, wide = max(fwidth(UV) * size, 0.2);
float2 centre = floor((WP.xy - ax * (f.x - 0.5) * size.x - bx * (f.y - 0.5) * size.y) / 9 + 0.5);
centre = fmod(centre + 28900, 289);
float4 r = Flags * frac(sin(float4(dot(centre, float2(12.9898, 78.233)), dot(centre, float2(39.346, 11.135)), dot(centre, float2(73.156, 52.235)), dot(centre, float2(27.17, 61.31)))) * 43758.5453);
float flag = Flags > 0 ? 1 + (r.x - 0.5) * 0.24 - 0.22 * step(0.87, r.y) + 0.20 * step(r.y, 0.06) : 0.82 + 0.36 * Stone;
float4 d = Texture2DSampleGrad(D, DSampler, q / 300 * Scale + r.zw, gx / 300 * Scale, gy / 300 * Scale);
float2 n1 = Texture2DSampleGrad(N, NSampler, q / 300 * Scale + r.zw, gx / 300 * Scale, gy / 300 * Scale).rg * 2 - 1;
float4 g = Texture2DSample(G, GSampler, q / 600 + 0.17);

// ---- tooled joints with a smooth trowelled margin
float2 cut = saturate((max(0.6, wide * 0.5) - e) / wide + 0.5) * min(1, 1.2 / wide);
float joint = Flags * max(cut.x, cut.y), near = min(e.x, e.y);
float margin = Flags * smoothstep(6.6, 5.8, near) * saturate(3 / px);
float crack = saturate((g.b - 0.5) * 12 / px + 0.5) * min(1, 0.5 / px) * Flags;
float gum = g.r * Grime * saturate(0.35 + m2.b), stain = g.g * Grime;

float3 base = d.rgb * Tint.rgb * flag * (1 + 0.42 * tone) * (1 + 0.07 * margin);
base *= 1 - 0.42 * stain * (0.6 + 0.8 * m1.b);
base = lerp(base, float3(0.032, 0.031, 0.031), gum * 0.78);
base *= (1 - 0.72 * joint) * (1 - 0.65 * crack) * (1 - 0.4 * g.a * Grime);
float rough = RoughDry + 0.08 * (d.a - 0.5) - 0.06 * margin - 0.16 * gum + 0.08 * stain;
float bump = (1 - 0.7 * margin) * (1 - 0.8 * gum);
float2 lip = Flags * sign(f - 0.5) * smoothstep(1.7, 0.5, e) * saturate(1.4 / wide - 0.4) * 0.55;

// ---- water: concrete drinks it and goes dark, then it stands in joints and hollows
float up = saturate(VN.z * 4 - 2.8);
float bowl = m1.g * 0.55 + m2.g * 0.45, more = 0.16 * joint + 0.05 * (r.y - 0.5), low = bowl + more;
float soak = Texture2DSampleLevel(M, MSampler, p / 6400, max(4, log2(px / 6.25))).g * 0.55 + Texture2DSampleLevel(M, MSampler, p / float2(2710, -2710) + 0.37, max(4, log2(px / 2.65))).g * 0.45;
float damp = saturate(((lerp(soak, bowl, 0.27) + more) * 0.62 + m1.b * 0.20 + m2.b * 0.18 - lerp(0.90, 0.10, saturate(Wet * 1.15)) - 0.10 * (d.a - 0.5)) * lerp(7, 3, saturate(Wet * 2)) + 0.5) * saturate(Wet * 12) * (0.55 + 0.45 * up);
float depth = (low - lerp(1.02, 0.60, Wet - 0.35 * Wet * (1 - Wet))) * 8;
damp = max(damp, saturate(depth * 0.4 + 1) * saturate(Wet * 12) * up);
float pool = saturate((depth - d.a) * lerp(4, 1.4, saturate(px * 0.15 - 0.1)) + 0.4) * saturate(Wet * 12) * up;
base *= lerp(1, lerp(0.64, 0.48, Wet), damp);
base = lerp(base, base * 0.7, pool);
rough = lerp(rough, 0.62 - 0.22 * Wet - 0.10 * (1 - d.a) - 0.05 * margin, damp);
rough = lerp(rough, 0.04, pool);
bump *= (1 - 0.35 * damp) * (1 - pool);
float2 sway = Texture2DSample(N, NSampler, p / 2300 + 0.4).rg * 2 - 1;
float2 slope = n1 * bump + lip * (1 - 0.8 * pool) + sway * 0.16 * damp * (1 - pool);
float stone = saturate(0.45 + d.a - 0.6 * joint);
float3 Along = Axis;
"""


def pavement():
    m = Mat("M_Sidewalk")
    uv = m.node("TextureCoordinate")
    flags = m.node("Divide")
    where = m.node("WorldPosition")
    flat = m.node("ComponentMask", r=True, g=True, b=False, a=False)
    m.link(where, flat, "")
    m.link(flat, flags, "A")
    m.link(m.node("Constant", r=150.0), flags, "B")
    own = m.switch("OwnUV", m.node("Constant", r=1.0), m.node("Constant", r=0.0))
    axis = m.switch("OwnUV", m.node("VertexTangentWS"), m.switch("WorldFlags", m.node("Constant3Vector", constant=unreal.LinearColor(1, 0, 0, 1)), m.axis()))
    m.surface(WALK + FINISH, **dict(m.world(), Axis=axis, UV=m.switch("WorldFlags", flags, uv), OwnUV=own, Stone=(m.node("VertexColor"), "G"),
              D=m.tex("Concrete_BC", "Detail"), N=m.tex("Concrete_N", "DetailNormal"), M=m.tex("Macro"), G=m.tex("Grime"), Tint=m.vector("Tint", 0.66, 0.66, 0.66, 1),
              Flags=m.scalar("Flags", 1), FlagX=m.scalar("FlagX", 142.857), FlagY=m.scalar("FlagY", 145), Scale=m.scalar("DetailScale", 1),
              RoughDry=m.scalar("RoughDry", 0.86), Grime=m.scalar("Grime", 1)))
    m.done()
    return m


# ---------------------------------------------------------------- leaves, litter, iron
BITS = """
float2 p = WP.xy;
float low = Texture2DSample(M, MSampler, p / 6400).g * 0.55 + Texture2DSample(M, MSampler, p / float2(2710, -2710) + 0.37).g * 0.45;
float4 d = Texture2DSample(D, DSampler, p / 170);
float damp = saturate((low - 0.85 + Wet * 1.95) * 2.6) * saturate(Wet * 12);
float3 base = VC * VC * Tint.rgb * (0.72 + 0.55 * d.a);          // vertex colours are stored as square roots
base *= lerp(1, 0.55, damp);
Rough = lerp(RoughDry + 0.2 * (d.a - 0.5), 0.27, damp);
Bump = normalize(VN + float3(Texture2DSample(N, NSampler, p / 170).rg * 2 - 1, 0) * Relief * (1 - 0.4 * damp));
Spec = 0.5;
Shade = 1;
return base;"""


def bits():
    m = Mat("M_StreetBits")
    m.m.set_editor_property("two_sided", True)
    m.surface(BITS, **dict(m.world(), VC=m.node("VertexColor"), D=m.tex("Granite_BC"), N=m.tex("Granite_N"), M=m.tex("Macro"), Tint=m.vector("Tint", 1, 1, 1, 1),
              RoughDry=m.scalar("RoughDry", 0.75), Relief=m.scalar("Relief", 0.3)))
    metal = m.scalar("Metallic", 0.0)
    assert mel.connect_material_property(metal, "", P.MP_METALLIC)
    m.done()
    return m


def instance(name, parent, scalars={}, vectors={}, textures={}, switches={}):
    path = FOLDER + "/" + name
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent.m)
    mel.clear_all_material_instance_parameters(mi)
    for k, v in switches.items(): mel.set_material_instance_static_switch_parameter_value(mi, k, v)
    for k, v in scalars.items(): assert mel.set_material_instance_scalar_parameter_value(mi, k, v) is not None
    for k, v in vectors.items(): mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    for k, v in textures.items(): mel.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(FOLDER + "/T_Gr_" + v))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)


road("M_Asphalt")
line = road("M_RoadPaint", dict(colour=(0.58, 0.58, 0.55, 1), wear=0.24, tyre=0.16, dirt=0.75))
instance("MI_Paint_White", line)
instance("MI_Paint_Yellow", line, dict(Wear=0.22), dict(Paint=(0.60, 0.315, 0.022, 1)))
instance("MI_Paint_Bus", line, dict(Wear=0.10, TyreWear=0.16, Dirt=0.8), dict(Paint=(0.215, 0.030, 0.022, 0.94)))
instance("MI_Paint_Bike", line, dict(Wear=0.10, TyreWear=0.0, Dirt=0.8), dict(Paint=(0.030, 0.150, 0.066, 0.94)))
road("M_Crosswalk", dict(colour=(0.60, 0.60, 0.57, 1), wear=0.18, tyre=0.24, dirt=0.80))
walk = pavement()
instance("MI_Sidewalk_World", walk, dict(FlagX=150, FlagY=150), {}, {}, dict(WorldFlags=True))
instance("MI_Kerb", walk, dict(Flags=0, DetailScale=3.0, RoughDry=0.72, Grime=0.35), dict(Tint=(0.80, 0.81, 0.84, 1)), dict(Detail="Granite_BC", DetailNormal="Granite_N"), dict(OwnUV=True))
instance("MI_Tactile", walk, dict(Flags=0, DetailScale=2.0, RoughDry=0.70, Grime=0.8), dict(Tint=(1.55, 0.86, 0.10, 1)), {}, dict(OwnUV=True))
stuff = bits()
instance("MI_Iron", stuff, dict(Metallic=0.55, RoughDry=0.50, Relief=0.35))
unreal.log("HeroVerse: ground materials done")
