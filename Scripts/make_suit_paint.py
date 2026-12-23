"""The suits' paint: draws a tiling panel-line normal map and mask (python make_suit_paint.py), and inside the editor imports them
and builds /Game/HeroVerse/Materials/M_SuitPaint (clear-coated metal, parameters Color, Metallic, Roughness, Rim)."""
import os

DIR = "E:/RPG/SourceArt/Hero/Paint"
try:
    import unreal
except ImportError:
    unreal = None


def draw():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    N, rng = 1024, np.random.default_rng(7)
    lines, tone, bolts = Image.new("L", (N, N), 255), Image.new("L", (N, N), 128), Image.new("L", (N, N), 0)
    dl, dt, db = ImageDraw.Draw(lines), ImageDraw.Draw(tone), ImageDraw.Draw(bolts)

    def split(x0, y0, x1, y1, depth):
        w, h = x1 - x0, y1 - y0
        if depth == 0 or min(w, h) < 120:
            dt.rectangle([x0, y0, x1, y1], fill=int(rng.integers(100, 156)))
            c = int(rng.choice([0, 0, 26, 40]))  # some panels have a cut corner
            pts = [(x0 + c, y0), (x1, y0), (x1, y1 - c), (x1 - c, y1), (x0, y1), (x0, y0 + c), (x0 + c, y0)]
            dl.line(pts, fill=0, width=5)
            if rng.random() < 0.45:
                for bx, by in ((x0 + 22, y1 - 22), (x1 - 22, y0 + 22)):
                    db.ellipse([bx - 6, by - 6, bx + 6, by + 6], fill=255)
            if rng.random() < 0.22 and w > 150 and h > 110:  # a vent
                for k in range(4):
                    y = y0 + h * 0.35 + k * 14
                    dl.line([(x0 + w * 0.3, y), (x0 + w * 0.7, y)], fill=0, width=5)
            return
        if w > h:
            m = int(x0 + w * rng.uniform(0.32, 0.68)); split(x0, y0, m, y1, depth - 1); split(m, y0, x1, y1, depth - 1)
        else:
            m = int(y0 + h * rng.uniform(0.32, 0.68)); split(x0, y0, x1, m, depth - 1); split(x0, m, x1, y1, depth - 1)

    split(0, 0, N, N, 5)
    soft = lambda im, r: np.asarray(im.filter(ImageFilter.GaussianBlur(r)), float) / 255
    height = soft(lines, 1.6) * 1.0 + soft(bolts, 1.8) * 0.8
    gx, gy = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 2.2, (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 2.2
    n = np.dstack([-gx, -gy, np.ones_like(gx)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255).astype("uint8")).save(DIR + "/T_SuitPaint_N.png")
    grime = np.clip(0.5 + 0.5 * sum(np.asarray(Image.fromarray((rng.random((s, s)) * 255).astype("uint8")).resize((N, N), Image.BICUBIC), float) / 255 - 0.5 for s in (8, 32, 128)), 0, 1)
    mask = np.dstack([soft(lines, 1.2), grime, np.asarray(tone, float) / 255])
    Image.fromarray((mask * 255).astype("uint8")).save(DIR + "/T_SuitPaint_M.png")


def build():
    mel, eal, tools = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
    folder, tex = "/Game/HeroVerse/Materials", {}
    for name in ("T_SuitPaint_N", "T_SuitPaint_M"):
        task = unreal.AssetImportTask()
        for k, v in (("filename", "%s/%s.png" % (DIR, name)), ("destination_path", folder), ("destination_name", name), ("automated", True), ("replace_existing", True)):
            task.set_editor_property(k, v)
        tools.import_asset_tasks([task])
        t = tex[name[-1]] = unreal.load_asset(folder + "/" + name)
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if name.endswith("N") else unreal.TextureCompressionSettings.TC_MASKS)
        eal.save_loaded_asset(t)
    path = folder + "/M_SuitPaint"
    m = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset("M_SuitPaint", folder, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    P = unreal.MaterialProperty

    def node(kind, x, y, **props):
        n = mel.create_material_expression(m, getattr(unreal, "MaterialExpression" + kind), x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(a, out, b, into):
        assert mel.connect_material_expressions(a, out, b, into), (a, out, b, into)

    def op(kind, x, y, a, b, ao="", bo=""):
        n = node(kind, x, y)
        link(a, ao, n, "A"); link(b, bo, n, "B")
        return n

    color = node("VectorParameter", -1200, 0, parameter_name="Color", default_value=unreal.LinearColor(0.1, 0.2, 0.5, 1))
    metal = node("ScalarParameter", -1200, 220, parameter_name="Metallic", default_value=0.8)
    rough = node("ScalarParameter", -1200, 320, parameter_name="Roughness", default_value=0.3)
    rim = node("ScalarParameter", -1200, 420, parameter_name="Rim", default_value=0.35)
    mask = node("TextureSampleParameter2D", -1200, 540, parameter_name="Mask", texture=tex["M"], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    normal = node("TextureSampleParameter2D", -1200, 820, parameter_name="Normal", texture=tex["N"], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    # Each panel is a slightly different shade, and the seams between them are dark.
    shade = node("LinearInterpolate", -800, 40, const_a=0.72, const_b=1.28)
    link(mask, "B", shade, "Alpha")
    seam = node("LinearInterpolate", -800, 180, const_a=0.12, const_b=1.0)
    link(mask, "R", seam, "Alpha")
    painted = op("Multiply", -400, 0, op("Multiply", -600, 0, color, shade), seam)
    mel.connect_material_property(painted, "", P.MP_BASE_COLOR)
    mel.connect_material_property(metal, "", P.MP_METALLIC)
    worn = node("LinearInterpolate", -800, 340, const_a=0.75, const_b=1.45)
    link(mask, "G", worn, "Alpha")
    mel.connect_material_property(op("Multiply", -400, 320, rough, worn), "", P.MP_ROUGHNESS)
    mel.connect_material_property(normal, "", P.MP_NORMAL)
    # The clear coat keeps its defaults (full, glossy). A faint edge light so the figure reads against dark streets.
    edge = node("Fresnel", -800, 640, exponent=4.0, base_reflect_fraction=0.0)
    lifted = node("Add", -700, 760, const_b=0.06)
    link(color, "", lifted, "A")
    mel.connect_material_property(op("Multiply", -300, 640, op("Multiply", -500, 640, edge, lifted), rim), "", P.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    unreal.log("HeroVerse: M_SuitPaint built")


if unreal:
    build()
else:
    os.makedirs(DIR, exist_ok=True)
    draw()
