"""Imports the elevated railway (blender_build_elevated.py) into /Game/City/Elevated: its print texture, its materials M_El_Solid, M_El_Glass and M_El_Print, then the meshes with Nanite, box collision
and materials by slot name.

  .\\Scripts\\test\\go.ps1 -Mats import_elevated.py          (HV_ONLY=Rail,Beam for some meshes, HV_ONLY=none for the materials alone)

The posters and the grunge textures are the street kit's in /Game/City/Street, which must exist (build_street_kit_materials.py).

Importing AGAIN while a constructor of the game loads the railway (CityLandmarks does) ends in "Assertion failed: !IsRooted()". Run it from a project without the game then: copy
HeroVerse.uproject beside itself, take "Modules" out of the copy and start import_batch.py with that one (HV_BATCH=import_elevated.py)."""
import glob
import json
import os

import unreal

unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
DEST, STREET = "/Game/City/Elevated", "/Game/City/Street"
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt/City/Elevated/")
SLOTS = {"St_Solid": DEST + "/M_El_Solid", "St_Glass": DEST + "/M_El_Glass", "El_Print": DEST + "/M_El_Print", "St_AdA": STREET + "/MI_St_AdA", "St_AdB": STREET + "/MI_St_AdB"}


LAMPS = {   # pieces with working lamps: their rows (see solid_material)
    "Rail": dict(RowA=(500, 0, -122, 1000), HowA=(2.2, 500, 0, 0)),
    "Station": dict(RowA=(250, 322, -20, 500), HowA=(2.2, 1250, 0, 0), RowB=(0, 330, 396, 300), HowB=(0.5, 1430, 0, 0)),
}


def bring(path, folder, name, options=None):
    task = unreal.AssetImportTask()
    for key, value in dict(filename=path, destination_path=folder, destination_name=name, automated=True, replace_existing=True, save=False, options=options).items():
        if value is not None:
            task.set_editor_property(key, value)
    tools.import_asset_tasks([task])
    return unreal.load_asset(folder + "/" + name)


class Mat:
    """A material of this kit, built from scratch every time."""
    def __init__(self, name, nanite=True):
        path = DEST + "/" + name
        self.name, self.y = name, 0
        self.m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        self.m.set_editor_property("used_with_instanced_static_meshes", True)
        self.m.set_editor_property("used_with_nanite", nanite)

    def node(self, kind, **props):
        self.y += 90
        n = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + kind), -900, self.y)
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def link(self, src, dst, pin):
        src, out = src if isinstance(src, tuple) else (src, "")
        assert mel.connect_material_expressions(src, out, dst, pin), (self.name, pin)

    def scalar(self, name, value): return self.node("ScalarParameter", parameter_name=name, default_value=value)

    def vector(self, name, *value):
        """All four numbers of a vector parameter."""
        v, whole = self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value)), self.node("AppendVector")
        self.link(v, whole, "A")
        self.link((v, "A"), whole, "B")
        return whole

    def uv(self, i): return self.node("TextureCoordinate", coordinate_index=i)

    def night(self): return self.node("CollectionParameter", collection=unreal.load_asset("/Game/City/MPC_City"), parameter_name="Night")

    def texture(self, tex, at, color=False):
        kind = unreal.MaterialSamplerType
        n = self.node("TextureSample", texture=tex, sampler_type=kind.SAMPLERTYPE_COLOR if color else kind.SAMPLERTYPE_LINEAR_COLOR, sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        self.link(at, n, "UVs" if "UVs" in [str(x) for x in mel.get_material_expression_input_names(n)] else "Coordinates")
        return n

    def custom(self, size, code, more=(), **inputs):
        """HLSL; more = extra outputs as (name, size)."""
        kind = lambda s: getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % s)
        c = self.node("Custom", code=code, output_type=kind(size), description=self.name)
        pins, extra = [], []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        c.set_editor_property("inputs", pins)
        for name, s in more:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", kind(s))
            extra.append(o)
        if extra:
            c.set_editor_property("additional_outputs", extra)
        for name, src in inputs.items():
            self.link(src, c, name)
        return c

    def place(self, x):
        """Where a point on the piece's own x axis stands in the world."""
        space = unreal.MaterialPositionTransformSource
        n = self.node("TransformPosition", transform_source_type=space.TRANSFORMPOSSOURCE_INSTANCE, transform_type=space.TRANSFORMPOSSOURCE_WORLD)
        self.link(self.node("Constant3Vector", constant=unreal.LinearColor(x, 0, 0, 0)), n, "")
        return n

    def done(self, src, **pins):
        """pins: material input = output of src, "" for the main one."""
        for key, pin in pins.items():
            assert mel.connect_material_property(src, pin, getattr(unreal.MaterialProperty, "MP_" + key)), (self.name, key)
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)
        unreal.log("HeroVerse: built " + self.name)
        return self.m


def kit(name): return unreal.load_asset(STREET + "/Textures/T_St_" + name)


def solid_material():
    """The street kit's M_St_Solid (build_street_kit_materials.py) with calmer paint, a lighter shade under the girders, two more finishes for the train (7 brushed steel, 8 enamel: grime only
    low down and in thin runs) and the warm pools that the working lamps throw on the steel around them at night: RowA / RowB = first lamp x, y, z and the step, RowALimit = |x| of the last."""
    m = Mat("M_El_Solid")
    uv0, vc, chance = m.uv(0), m.node("VertexColor"), m.node("PerInstanceRandom")
    near = m.custom(2, "return UV * 0.5 + R * float2(3.7, 5.3);", UV=uv0, R=chance)
    far = m.custom(2, "return UV * 0.13 + R * float2(7.1, 2.9) + 0.31;", UV=uv0, R=chance)
    soft = m.custom(2, "return UV * 0.21 + 0.17;", UV=uv0)
    solid = m.custom(3, """D0.y = 1 - D0.y; D1.y = 1 - D1.y; Fin.y = 1 - Fin.y;   // the FBX importer turns V over
float f = floor(Fin.x + 0.01), rough = (Fin.x - f) / 0.95, wear = Fin.y;
float3 paint = pow(abs(V), 2.2), c = paint;
float e = min(min(D0.x, D0.y), min(D1.x, D1.y));
float edge = exp2(-e / (0.35 + 1.1 * G2.r)), wall = saturate(1 - abs(N.z) * 1.5);
float worn = wear * (0.8 + 0.5 * R);
float k = worn * (0.72 * edge + 0.09 * smoothstep(0.6, 1, G2.r)), chip = 0, metal = 0, spec = 0.5;
float3 rust = lerp(float3(0.16, 0.055, 0.020), float3(0.050, 0.026, 0.016), G1.r);
float2 bump = (Rel.ba - 0.502) * 2;
bool coach = f > 6.5;
if (f < 0.5) {                                  // paint: chips along the edges, rust creeping out of them, runs below; smooth but for the chips
  chip = smoothstep(1 - k, 1.05 - k, G1.g);
  float halo = smoothstep(1 - k * 1.7, 1 - k, G1.g);
  c = lerp(paint, dot(paint, 0.333) * 0.5 + paint * 0.6, 0.25 * G2.r);
  c = lerp(c, rust, halo * 0.45);
  c = lerp(c, lerp(0.20, rust, smoothstep(0.30, 0.60, G1.r)), chip);
  c *= 1 - 0.45 * G1.b * wall * smoothstep(0.45, 0.95, G2.r) * saturate(worn * 1.6);
  metal = chip * 0.4; bump = bump * 0.55 * max(chip, halo * 0.4) + (Soft.ba - 0.502) * 0.16; rough += 0.2 * chip + 0.05 * (G1.a - 0.5);
} else if (f < 1.5) {                           // zinc
  float bloom = 0.45 * smoothstep(0.55, 1, G2.r) * (0.5 + G1.r);
  c = lerp(paint * (0.78 + 0.38 * Gr.b), 0.36, bloom);
  metal = 0.78 - 0.7 * bloom; rough += 0.20 * (Gr.b - 0.5) + 0.3 * bloom; bump *= 0.08;
} else if (f < 2.5) {                           // stainless
  c = paint * (0.90 + 0.16 * Gr.g);
  metal = 1; rough += 0.20 * (Gr.g - 0.5) + 0.10 * smoothstep(0.45, 0.9, G1.r) * (0.4 + G1.b); bump *= 0.04;
} else if (f < 3.5) {                           // plastic, rubber, cloth
  c = paint * (0.92 + 0.12 * G1.a); bump *= 0.06; rough += 0.08 * (G1.r - 0.5);
} else if (f < 4.5) {                           // iron
  c = lerp(lerp(paint * 0.8, rust, 0.6 * smoothstep(0.45, 0.95, G1.r)), 0.38, edge * worn * 0.85);
  metal = 0.35 + 0.5 * edge * worn; rough = lerp(rough, 0.32, edge * worn); bump *= 0.40;
} else if (f < 5.5) {                           // concrete
  c = paint * (0.50 + 0.72 * Gr.a) * (1 - 0.30 * G1.b * wall * G2.r);
  c = lerp(c, c * 1.35 + 0.03, edge * worn * step(0.5, G1.g));
  rough += 0.1 * (Gr.a - 0.5); spec = 0.35;
} else if (f < 6.5) {                           // wood
  c = paint * (0.36 + 1.0 * Gr.r);
  c = lerp(c, dot(c, 0.333) * float3(1.12, 1.08, 1.0), worn * (0.35 + 0.5 * G2.r));
  bump = (Rel.rg - 0.502) * 1.7; rough += 0.12 * (0.5 - Gr.r); spec = 0.35;
} else {                                        // the train
  float steel = f < 7.5 ? 1 : 0;
  float low = smoothstep(104, 46, L.z) * (0.45 + 0.55 * G1.g);
  float run = smoothstep(0.55, 0.95, G1.b) * smoothstep(0.45, 0.85, G2.r) * wall;
  float grime = saturate(wear * (0.9 * low + 0.5 * run) + 0.12 * low);
  c = lerp(paint * lerp(1, 0.94 + 0.11 * Gr.g, steel), float3(0.092, 0.086, 0.077), 0.5 * grime);
  metal = steel * (1 - 0.75 * grime); rough += steel * 0.10 * (Gr.g - 0.5) + 0.28 * grime; bump *= 0.015 * steel;
}
// Dirt: in the corners, splashed up from the pavement, dust on top.
float splash = L.z < -2 || coach ? 0 : exp2(-max(L.z, 0) / 16) * (0.25 + 0.9 * G1.r) * wall;
float dirt = coach ? 0.35 * (1 - A) : saturate(Corner * (1 - A) * (0.45 + 0.85 * G1.r) + 0.42 * splash + 0.13 * G2.r * G2.r);
c = lerp(c, c * 0.34 + float3(0.026, 0.022, 0.018), dirt * 0.8);
float dust = saturate(N.z * 1.6 - 0.6) * (0.10 + 0.32 * G1.r) * (coach || (f > 1.5 && f < 2.5) ? 0.35 : 1);
c = lerp(c, float3(0.17, 0.155, 0.135), dust);
rough = lerp(rough * (coach ? 1 : 0.88 + 0.24 * G1.r), 0.92, saturate(dirt * 0.8 + dust));
Metal = metal * (1 - saturate(dirt * 0.8 + dust));
Rough = clamp(rough, 0.09, 1);
Spec = spec * (1 - 0.5 * dirt);
Norm = float3(bump, 1);
Shade = lerp(0.55, 1, A);
Glow = 0;
float4 row[2] = {RowA, RowB};
float2 how[2] = {HowA.xy, HowB.xy};             // strength, |x| of the last lamp
for (int i = 0; i < 2; i++) {
  if (how[i].x <= 0) continue;
  float x = clamp(row[i].x + round((L.x - row[i].x) / row[i].w) * row[i].w, -how[i].y, how[i].y);
  float3 to = float3(x, row[i].yz) - L;
  float r2 = dot(to, to);
  Glow += how[i].x * saturate(0.12 + 0.88 * dot(LN, to) / sqrt(r2 + 1)) / (1 + r2 / 3600) * exp2(-r2 / 60000);
}
Glow *= Night * c * Tone.rgb * lerp(0.4, 1, A);
return max(c, 0.004);""", (("Metal", 1), ("Rough", 1), ("Spec", 1), ("Norm", 3), ("Shade", 1), ("Glow", 3)),
                     V=(vc, ""), A=(vc, "A"), D0=m.uv(1), D1=m.uv(2), Fin=m.uv(3), G1=(m.texture(kit("Grunge"), near), "RGBA"), G2=(m.texture(kit("Grunge"), far), "RGBA"), Gr=(m.texture(kit("Grain"), uv0), "RGBA"),
                     Rel=(m.texture(kit("Relief"), uv0), "RGBA"), Soft=(m.texture(kit("Relief"), soft), "RGBA"), N=m.node("VertexNormalWS"), LN=local_normal(m), L=m.node("LocalPosition"), R=chance, Night=m.night(),
                     Corner=m.scalar("Corner", 0.75), RowA=m.vector("RowA", 0, 0, 0, 1000), HowA=m.vector("HowA", 0, 1e5, 0, 0), RowB=m.vector("RowB", 0, 0, 0, 1000), HowB=m.vector("HowB", 0, 1e5, 0, 0), Tone=m.vector("Tone", 1, 0.72, 0.42, 1))
    return m.done(solid, BASE_COLOR="", METALLIC="Metal", ROUGHNESS="Rough", SPECULAR="Spec", NORMAL="Norm", AMBIENT_OCCLUSION="Shade", EMISSIVE_COLOR="Glow")


def local_normal(m):
    """The normal in the piece's own space."""
    n = m.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_INSTANCE)
    m.link(m.node("VertexNormalWS"), n, "")
    return n


def instance(name, parent, **vectors):
    path = DEST + "/" + name
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for key, value in vectors.items():
        mel.set_material_instance_vector_parameter_value(mi, key, unreal.LinearColor(*value))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)


def glass_material():
    """Panes in frames: clean, a little green, brighter at a glance; faint marks of running water, dirt along the lower 15 cm and in the corners, a dark green line where the glass is cut."""
    m = Mat("M_El_Glass", nanite=False)
    m.m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    marks = m.texture(kit("Grunge"), m.custom(2, "return UV * float2(0.55, 0.16);", UV=m.uv(0)))
    pane = m.custom(3, """D0.y = 1 - D0.y; D1.y = 1 - D1.y;             // the FBX importer turns V over
float side = min(D0.x, D0.y), low = D1.x, e = min(side, min(D1.x, D1.y));
float water = 0.035 * smoothstep(0.55, 0.95, G.b);
float dirt = 0.30 * exp2(-low / 5) * (0.4 + 0.6 * G.g) + 0.22 * exp2(-side / 4) * exp2(-min(D1.x, D1.y) / 6);
float cut = smoothstep(1.3, 0.5, e);
Alpha = saturate(0.15 + 0.62 * F + water + dirt + 0.55 * cut);
Rough = 0.04 + 0.6 * dirt + 0.4 * water;
return lerp(lerp(float3(0.030, 0.062, 0.052), float3(0.20, 0.19, 0.165), saturate((water + dirt) * 3)), float3(0.012, 0.075, 0.050), cut);""", (("Alpha", 1), ("Rough", 1)),
                    G=(marks, "RGBA"), F=m.node("Fresnel", exponent=4.0, base_reflect_fraction=0.05), D0=m.uv(1), D1=m.uv(2))
    assert mel.connect_material_property(m.node("Constant", r=0.9), "", unreal.MaterialProperty.MP_SPECULAR)
    m.done(pane, BASE_COLOR="", OPACITY="Alpha", ROUGHNESS="Rough")


def print_material():
    """Signs, screens, lamps and the lit inside of the train. Works like M_St_Print (UV3 = roughness, light; below zero the light burns by day too) and picks the wording by the place of the
    instance: the atlas holds four names of stations and two of lines below each other, the frames count along the line, and the numbers of the cars go by the way they point."""
    atlas = bring(SRC + "Textures/T_El_Print.png", DEST + "/Textures", "T_El_Print")
    atlas.set_editor_property("srgb", True)
    atlas.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
    atlas.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SHARPEN2)
    eal.save_loaded_asset(atlas)
    cells = json.load(open(SRC + "Textures/atlas.json"))["cells"]
    m = Mat("M_El_Print")
    figure = "".join("else if (at.x > %d && at.x < %d && at.y > %d && at.y < %d) at.x += 28 * (%s);\n" % (x - 1, x + 29, y - 1, y + 41, digit) for (x, y, _, _), digit in (
        (cells["fig0"], "bent / 10"), (cells["fig1"], "bent % 10"), (cells["fig2"], "car / 10"), (cells["fig3"], "car % 10")))
    uv = m.custom(2, """float3 p = WSDemote(P), d = WSDemote(Q) - p;
bool high = p.z > 1400;                                  // the upper line
float2 at = UV * 2048;
int bent = int(abs(high ? p.x + 60000 : p.y + 60000) / 1000 + 0.5) %% 100;
int car = d.x > 50 ? 12 : d.x < -50 ? 27 : d.y > 50 ? 5 : 31;
if (at.y < 799) at.y += 200 * (high ? (p.x > -5000 ? 3 : 2) : (p.y > 2000 ? 1 : 0)) * (at.x < 2045);
else if (at.y > 802 && at.y < 938 && at.x < 2046) at.y += high ? 140 : 0;
else if (at.x > %d && at.x < %d && at.y > %d && at.y < %d) at += high ? float2(%d, %d) : 0;
%sreturn at / 2048;""" % (cells["tag"][0] - 1, cells["tag"][0] + 221, cells["tag"][1] - 1, cells["tag"][1] + 123, cells["tagV"][0] - cells["tag"][0], cells["tagV"][1] - cells["tag"][1], figure),
                  UV=m.uv(0), P=m.place(0), Q=m.place(100))
    colour = m.node("VertexColor")
    grunge = m.texture(kit("Grunge"), m.custom(2, "return L.xy / 210 + float2(L.z / 260, L.z / 190);", L=m.node("LocalPosition")))
    ink = m.custom(3, """Fin.y = 1 - Fin.y;   // the FBX importer turns V over
float3 c = Art * pow(abs(V), 2.2);
bool cabin = Fin.y < -0.01 && Fin.y > -0.99;                              // the lining of trains and lifts: not a lamp itself, its alpha is the light that falls on it
float d = cabin ? 0.08 * G.r : saturate((1 - A) * 0.9 + 0.30 * G.b * G.r + 0.12 * G.r) * (abs(Fin.y) > 0.01 ? 0.35 : 1);
Rough = lerp(Fin.x * (0.8 + 0.4 * G.r), 0.85, d * 0.7);
float dark = lerp(Boost, LampBoost, smoothstep(12, 20, abs(Fin.y)));   // signs stay readable, bare lamps may dazzle
float rim = lerp(0.5, 1, saturate(dot(N, E)));
Glow = cabin ? c * float3(1, 0.95, 0.87) * (-Fin.y / 0.6) * A * lerp(CabinDay, CabinNight, Night) : c * (max(Fin.y, 0) * Night * dark + max(-Fin.y, 0) * lerp(DayBoost, dark, Night)) * rim * lerp(0.4, 1, A);
return lerp(c, c * 0.35 + 0.012, d * 0.8) * (cabin ? lerp(0.25, 0.8, A) : 1);""", (("Rough", 1), ("Glow", 3)), Art=(m.texture(atlas, uv, True), "RGB"), V=(colour, ""), A=(colour, "A"), G=(grunge, "RGBA"), Fin=m.uv(3),
                   N=m.node("VertexNormalWS"), E=m.node("CameraVectorWS"), Night=m.night(),
                   Boost=m.scalar("Boost", 0.3), LampBoost=m.scalar("LampBoost", 1.0), DayBoost=m.scalar("DayBoost", 0.4), CabinDay=m.scalar("CabinDay", 0.34), CabinNight=m.scalar("CabinNight", 0.20))
    m.done(ink, BASE_COLOR="", ROUGHNESS="Rough", EMISSIVE_COLOR="Glow")


def mesh(path):
    name = os.path.splitext(os.path.basename(path))[0]
    glass = name.endswith("_Glass")
    ui = unreal.FbxImportUI()
    for key, value in (("import_mesh", True), ("import_as_skeletal", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH), ("import_materials", False), ("import_textures", False)):
        ui.set_editor_property(key, value)
    data = ui.get_editor_property("static_mesh_import_data")
    for key, value in (("combine_meshes", True), ("auto_generate_collision", False), ("one_convex_hull_per_ucx", True), ("generate_lightmap_u_vs", False), ("remove_degenerates", True),
                       ("build_nanite", not glass), ("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE),
                       ("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS), ("normal_generation_method", unreal.FBXNormalGenerationMethod.MIKK_T_SPACE)):
        data.set_editor_property(key, value)
    made = bring(path, DEST, name, ui)
    if not made:
        unreal.log_error("HeroVerse: %s import failed" % name)
        return
    slots = [str(s.get_editor_property("material_slot_name")).split(".")[0] for s in made.get_editor_property("static_materials")]
    missing = []
    for i, slot in enumerate(slots):
        asset = SLOTS.get(slot, STREET + "/M_" + slot)
        if slot == "St_Solid" and name[6:] in LAMPS:
            asset = DEST + "/MI_" + name[3:]
        if eal.does_asset_exist(asset):
            made.set_material(i, unreal.load_asset(asset))
        else:
            missing.append(slot)
    if not glass:
        settings = made.get_editor_property("nanite_settings")
        settings.enabled = True
        settings.set_editor_property("max_edge_length_factor", 1.0)      # loose quads vanish in the distance without this, see fix_nanite_holes.py
        made.set_editor_property("nanite_settings", settings)
    count, body = 0, made.get_editor_property("body_setup")
    if body:
        shapes = body.get_editor_property("agg_geom")
        count = len(shapes.get_editor_property("box_elems")) + len(shapes.get_editor_property("convex_elems"))
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)       # panes have no shape: the frames stop a hero
    eal.save_loaded_asset(made)
    b = made.get_bounding_box()
    unreal.log("HeroVerse: imported %s, %d triangles, slots %s, %d collision shapes, %s to %s%s" % (
        name, made.get_num_triangles(0), ",".join(slots), count, [round(v) for v in b.min.to_tuple()], [round(v) for v in b.max.to_tuple()], ", NO MATERIAL FOR " + ",".join(missing) if missing else ""))


only = [n for n in os.environ.get("HV_ONLY", "").split(",") if n]
print_material()
glass_material()
solid = solid_material()
for key, rows in LAMPS.items():
    instance("MI_El_" + key, solid, **rows)
for path in sorted(glob.glob(SRC + "SM_El_*.fbx")):
    if not only or os.path.splitext(os.path.basename(path))[0][6:] in only:
        mesh(path)
