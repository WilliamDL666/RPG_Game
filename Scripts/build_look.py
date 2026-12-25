"""Builds the look of the city in /Game/City/Look, both used by ACityClock: the film print colour table T_FilmPrint,
and M_LampLight, the light of every street lamp in one draw call.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/build_look.py"
  python Scripts/build_look.py sheet.png          a before/after chart without the editor

A 16x16x16 table (256x16 pixels: red to the right, green down, one tile per blue) applied after the tone curve. It does
what a print stock does and the colour wheels cannot: strong colours get deeper instead of brighter, colour thins out
in the darkest and lightest parts, blues lean to cyan, greens to olive, and skin and concrete stay where they are.
"""
import math
import os
import struct
import sys
import zlib

SIZE = 16


def to_linear(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def to_gamma(v):
    v = min(1.0, max(0.0, v))
    return v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def to_lab(r, g, b):
    """Oklab: lightness, green-red, blue-yellow."""
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def from_lab(L, a, b):
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def bump(hue, centre, width):
    """1 at a hue in degrees, fading to 0 either side."""
    d = abs((hue - centre + 180) % 360 - 180)
    return 1 - smooth(0, width, d)


def film(r, g, b):
    L, A, B = to_lab(to_linear(r), to_linear(g), to_linear(b))
    chroma, hue = math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360
    # The curve of the print: a soft toe that never quite reaches black, a firmer middle, a rounded top.
    L = L + 0.055 * math.sin(2 * math.pi * (L - 0.5)) * 0.5 * (1 - 0.35 * smooth(0.0, 0.35, 0.35 - L))
    L = 0.035 + L * 0.957
    # Dye density: a strong colour takes light away. A sign turns deep red, not pink.
    L -= 0.30 * chroma * chroma * smooth(0.35, 0.8, L)
    # Colour thins out at both ends of the scale.
    keep = 0.62 + 0.38 * smooth(0.06, 0.34, L)
    keep *= 1 - 0.30 * smooth(0.82, 1.0, L)
    # Olive greens, cyan skies, slightly calmer yellows; skin (40-70 degrees) is left alone.
    keep *= 1 - 0.20 * bump(hue, 142, 42) - 0.10 * bump(hue, 100, 25) - 0.08 * bump(hue, 262, 40)
    hue += -9 * bump(hue, 142, 45) - 9 * bump(hue, 262, 42) + 3 * bump(hue, 25, 25)
    chroma *= keep
    A, B = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
    # Dark parts lean to teal and light parts to a warm white, by an amount you notice only when it is gone.
    dark, light = 1 - smooth(0.12, 0.52, L), smooth(0.62, 0.98, L)
    A += -0.0065 * dark + 0.0010 * light
    B += -0.0075 * dark + 0.0100 * light
    return [to_gamma(v) for v in from_lab(L, A, B)]


def png(path, width, height, pixels):
    raw = b"".join(b"\0" + bytes(pixels[y * width * 3:(y + 1) * width * 3]) for y in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as out:
        out.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                  + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def table(path):
    pixels = []
    for g in range(SIZE):
        for b in range(SIZE):
            for r in range(SIZE):
                pixels += [round(v * 255) for v in film(r / 15, g / 15, b / 15)]
    png(path, SIZE * SIZE, SIZE, pixels)


LAMP = """// The light of a street lamp on whatever stands under it, worked out from the picture behind this cylinder. One draw call for the whole city.
float3 P = Parameters.WorldPosition_CamRelative * (Depth / max(Parameters.SvPosition.w, 1));
float3 Head = At + DFHackToFloat(ResolvedView.PreViewTranslation);
float fade = smoothstep(Near.x, Near.y, length(Head) / min(High / 800, 1)); // closer than that a real light of the pool does it
float3 L = Head - P;
float d2 = dot(L, L), d = sqrt(d2), reach = High * 2.6;
L /= d;
float cone = saturate((L.z - 0.375) / 0.508);                     // the same hood as the real lamps: 28 to 68 degrees
if (fade <= 0 || cone <= 0 || d > reach) return 0;
float window = saturate(1 - pow(d / reach, 4));
float lux = High * High / d2 * cone * cone * window * window * fade;
float3 N = normalize(Normal.xyz), V = -normalize(P), H = normalize(V + L);
float nl = saturate(dot(N, L)), nh = saturate(dot(N, H)), a = max(Rough.r * Rough.r, 0.02), a2 = a * a;
float t = nh * nh * (a2 - 1) + 1;
float gloss = min(a2 / (3.14159 * t * t) * 0.25 / max(a, 0.12) * 0.045, 6);
return Tone * lux * nl * (Base.rgb / 3.14159 + gloss);"""
# The eye is never inside a cylinder that draws, so its near side with the ordinary depth test skips everything hidden behind houses.
FOLD = """// A lamp that is a real light at the moment folds its cylinder up to nothing.
float3 Head = At + DFHackToFloat(ResolvedView.PreViewTranslation);
return length(Head) / min(High / 800, 1) <= Near.x ? Head - Parameters.WorldPosition : 0;"""


def lamps():
    import unreal
    mel, eal, folder = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, "/Game/City/Look"
    path = folder + "/M_LampLight"
    m = unreal.load_asset(path) if eal.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_LampLight", folder, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    for name, value in dict(blend_mode=unreal.BlendMode.BLEND_ADDITIVE, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=False, disable_depth_test=False,
                            used_with_instanced_static_meshes=True, translucency_pass=unreal.MaterialTranslucencyPass.MTP_BEFORE_DOF).items():
        m.set_editor_property(name, value)
    count = [0]

    def node(kind, **props):
        count[0] += 120
        n = mel.create_material_expression(m, getattr(unreal, "MaterialExpression" + kind), -700, count[0])
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    scene = lambda which: (node("SceneTexture", scene_texture_id=which), "Color")
    ids = unreal.SceneTextureId
    pins = dict(Depth=(node("SceneDepth"), ""), Base=scene(ids.PPI_BASE_COLOR), Normal=scene(ids.PPI_WORLD_NORMAL), Rough=scene(ids.PPI_ROUGHNESS),
                At=(node("PerInstanceCustomData3Vector", data_index=0), ""), High=(node("PerInstanceCustomData", data_index=3, const_default_value=850.0), ""),
                Tone=(node("VectorParameter", parameter_name="Tone", default_value=unreal.LinearColor(0, 0, 0, 0)), ""),
                Near=(node("VectorParameter", parameter_name="Near", default_value=unreal.LinearColor(4500, 6500, 0, 0)), ""))
    for title, body, used, goal in (("LampLight", LAMP, list(pins), "MP_EMISSIVE_COLOR"), ("LampFold", FOLD, ["At", "High", "Near"], "MP_WORLD_POSITION_OFFSET")):
        code = node("Custom", output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, description=title, code=body)
        names = []
        for name in used:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            names.append(pin)
        code.set_editor_property("inputs", names)
        for name in used:
            src, out = pins[name]
            assert mel.connect_material_expressions(src, out, code, name), name
        assert mel.connect_material_property(code, "", getattr(unreal.MaterialProperty, goal)), title
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    unreal.log("HeroVerse: built M_LampLight")


def build():
    import unreal
    lamps()
    folder = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Look")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "T_FilmPrint.png")
    table(path)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path)
    task.set_editor_property("destination_path", "/Game/City/Look")
    task.set_editor_property("destination_name", "T_FilmPrint")
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = unreal.load_asset("/Game/City/Look/T_FilmPrint")
    texture.set_editor_property("srgb", False)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_COLOR_LOOKUP_TABLE)
    texture.set_editor_property("never_stream", True)
    unreal.EditorAssetLibrary.save_loaded_asset(texture)
    unreal.log("HeroVerse: film print %dx%d" % (texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[-1].endswith(".png"):
        table(sys.argv[-1])
    else:
        build()
