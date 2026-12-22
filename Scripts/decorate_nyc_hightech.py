"""Dresses NYC_Modern as a near-future New York: LED edge strips and crown bands on the towers, red aviation
beacons, and animated holographic ad screens on street-facing walls.

  python E:/RPG/Scripts/make_holo_ads.py           (ad art, once)
  UnrealEditor.exe E:/RPG/HeroVerse.uproject -ExecutePythonScript="E:/RPG/Scripts/decorate_nyc_hightech.py"
  (the full editor: line traces find nothing in a level freshly loaded by the -run=pythonscript commandlet)

Run after make_nyc_modern_map.py. Everything placed here is tagged HiTech (outliner folders crash the headless editor);
re-running removes the previous dressing first. Placement is seeded, so the same city comes out each time.
"""
import glob
import math
import os
import random

import unreal

LEVEL = "/Game/Maps/NYC_Modern"
ADS_SRC = "E:/RPG/SourceArt/City/Ads"
CITY = "/Game/City"
TAG = "HiTech"

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
rng = random.Random(2049)


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


# --------------------------------------------------------------------------------------------------
# Assets: ad textures, the hologram material, glow instances

def import_ads():
    textures = []
    for path in sorted(glob.glob(os.path.join(ADS_SRC, "T_*.png"))):
        name = os.path.splitext(os.path.basename(path))[0]
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", path)
        task.set_editor_property("destination_path", CITY + "/Ads")
        task.set_editor_property("destination_name", name)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        asset_tools.import_asset_tasks([task])
        tex = unreal.load_asset(CITY + "/Ads/" + name)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
        eal.save_loaded_asset(tex)
        textures.append(tex)
    return textures


def holo_material():
    path = CITY + "/M_HoloScreen"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    m = asset_tools.create_asset("M_HoloScreen", CITY, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("two_sided", True)

    def node(cls, x, y):
        return mel.create_material_expression(m, cls, x, y)

    def binop(cls, a, b, x, y, a_out="", b_out=""):
        n = node(cls, x, y)
        mel.connect_material_expressions(a, a_out, n, "A")
        mel.connect_material_expressions(b, b_out, n, "B")
        return n

    def const(v, x, y):
        n = node(unreal.MaterialExpressionConstant, x, y)
        n.set_editor_property("r", v)
        return n

    uv = node(unreal.MaterialExpressionTextureCoordinate, -1400, 0)
    tex = node(unreal.MaterialExpressionTextureSampleParameter2D, -1100, 0)
    tex.set_editor_property("parameter_name", "Tex")
    mel.connect_material_expressions(uv, "", tex, "UVs")
    tint = node(unreal.MaterialExpressionVectorParameter, -1100, 250)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    intensity = node(unreal.MaterialExpressionScalarParameter, -1100, 400)
    intensity.set_editor_property("parameter_name", "Intensity")
    intensity.set_editor_property("default_value", 6.0)

    v = node(unreal.MaterialExpressionComponentMask, -1400, 600)
    v.set_editor_property("r", False)
    v.set_editor_property("g", True)
    v.set_editor_property("b", False)
    v.set_editor_property("a", False)
    mel.connect_material_expressions(uv, "", v, "")
    time = node(unreal.MaterialExpressionTime, -1400, 800)

    # Fine scanlines drifting upward: 0.86..1.0.
    lines = binop(unreal.MaterialExpressionAdd, binop(unreal.MaterialExpressionMultiply, v, const(160.0, -1250, 700), -1100, 650),
                  binop(unreal.MaterialExpressionMultiply, time, const(1.5, -1250, 850), -1100, 800), -950, 700)
    sine = node(unreal.MaterialExpressionSine, -800, 700)
    mel.connect_material_expressions(lines, "", sine, "")
    scan = binop(unreal.MaterialExpressionAdd, binop(unreal.MaterialExpressionMultiply, sine, const(0.07, -800, 820), -650, 700),
                 const(0.93, -650, 820), -500, 700)
    # A bright band sweeping down the screen every few seconds.
    sweep_pos = binop(unreal.MaterialExpressionAdd, v, binop(unreal.MaterialExpressionMultiply, time, const(0.22, -1250, 1000), -1100, 950),
                      -950, 950)
    frac = node(unreal.MaterialExpressionFrac, -800, 950)
    mel.connect_material_expressions(sweep_pos, "", frac, "")
    band = node(unreal.MaterialExpressionPower, -650, 950)
    mel.connect_material_expressions(frac, "", band, "Base")
    mel.connect_material_expressions(const(24.0, -800, 1050), "", band, "Exp")
    sweep = binop(unreal.MaterialExpressionAdd, binop(unreal.MaterialExpressionMultiply, band, const(0.9, -650, 1050), -500, 950),
                  const(1.0, -500, 1050), -350, 950)

    color = binop(unreal.MaterialExpressionMultiply, tex, tint, -800, 100, "RGB", "")
    lit = binop(unreal.MaterialExpressionMultiply, color, intensity, -600, 150)
    shaded = binop(unreal.MaterialExpressionMultiply, lit, scan, -300, 300)
    final = binop(unreal.MaterialExpressionMultiply, shaded, sweep, -150, 400)
    mel.connect_material_property(final, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def instance(name, parent, vectors=(), scalars=(), textures=()):
    path = CITY + "/Instances/" + name
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mi = asset_tools.create_asset(name, CITY + "/Instances", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in vectors:
        mel.set_material_instance_vector_parameter_value(mi, k, v)
    for k, v in scalars:
        mel.set_material_instance_scalar_parameter_value(mi, k, v)
    for k, v in textures:
        mel.set_material_instance_texture_parameter_value(mi, k, v)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    return mi


textures = import_ads()
holo = holo_material()
glow = unreal.load_asset("/Game/HeroVerse/Materials/M_Glow")
STRIPS = {
    "Cyan": unreal.LinearColor(0.15, 0.75, 1.0, 1), "White": unreal.LinearColor(0.85, 0.92, 1.0, 1),
    "Magenta": unreal.LinearColor(1.0, 0.12, 0.6, 1), "Amber": unreal.LinearColor(1.0, 0.5, 0.1, 1),
}
strip_mats = {k: instance("MI_Strip_" + k, glow, [("Color", c)], [("Intensity", 18.0)]) for k, c in STRIPS.items()}
beacon_mat = instance("MI_Beacon", glow, [("Color", unreal.LinearColor(1.0, 0.04, 0.02, 1))], [("Intensity", 60.0)])
screens = [instance("MI_Holo_" + t.get_name().replace("T_", ""), holo, scalars=[("Intensity", 5.0)], textures=[("Tex", t)]) for t in textures]
wide_screens = [m for m in screens if "_Ad_" in m.get_name()]
tall_screens = [m for m in screens if "_Banner_" in m.get_name()]
log("assets: %d screens, %d strip colours" % (len(screens), len(strip_mats)))

# --------------------------------------------------------------------------------------------------
# Level

les.load_level(LEVEL)
world = unreal.EditorLevelLibrary.get_editor_world()
for actor in eas.get_all_level_actors():
    if actor.actor_has_tag(TAG):
        eas.destroy_actor(actor)

CUBE = unreal.load_asset("/Engine/BasicShapes/Cube")
SPHERE = unreal.load_asset("/Engine/BasicShapes/Sphere")
placed = {"strips": 0, "bands": 0, "beacons": 0, "screens": 0}


def place(mesh, material, location, scale, yaw=0.0, label="HiTech"):
    # spawn_actor_from_class + set_static_mesh: the object-spawning and labelling calls crash the headless editor.
    actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, location, unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
    comp = actor.static_mesh_component
    comp.set_static_mesh(mesh)
    actor.set_actor_scale3d(scale)
    comp.set_material(0, material)
    comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", False)
    actor.tags = [TAG, label]
    return actor

def trace(start, end, ignore):
    return unreal.SystemLibrary.line_trace_single(world, start, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore,
                                                  unreal.DrawDebugTrace.NONE, True)


player_start = next(a.get_actor_location() for a in eas.get_all_level_actors() if isinstance(a, unreal.PlayerStart))

towers, seen = [], set()
for actor in eas.get_all_level_actors():
    if not isinstance(actor, unreal.StaticMeshActor) or actor.actor_has_tag(TAG):
        continue
    origin, extent = actor.get_actor_bounds(False)
    top = origin.z + extent.z
    if extent.z < 2500 or top < 6000 or min(extent.x, extent.y) < 400 or max(extent.x, extent.y) > 6000:
        continue
    key = (round(origin.x / 50), round(origin.y / 50), round(top / 50))
    if key in seen:
        continue
    seen.add(key)
    towers.append((actor, origin, extent))
towers.sort(key=lambda t: (t[1].x - player_start.x) ** 2 + (t[1].y - player_start.y) ** 2)
log("%d towers to dress" % len(towers))

for index, (actor, o, e) in enumerate(towers):
    t_rng = random.Random(index * 7919 + 13)
    base, top = o.z - e.z, o.z + e.z
    color = t_rng.choice(["Cyan", "Cyan", "White", "White", "Magenta", "Amber"])
    corners = [(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]

    # Many towers aren't boxes (setbacks, crowns, spires), so check the real geometry at each corner before
    # hanging anything on it: the roof height right there, and that a wall really is at the corner.
    def hit_z(hit):
        return hit.to_tuple()[4].z if hit else None

    def roof_at(x, y):
        return hit_z(trace(unreal.Vector(x, y, top + 3000), unreal.Vector(x, y, base), []))

    def wall_at(sx, sy, z):
        outside = unreal.Vector(o.x + sx * (e.x + 150), o.y + sy * (e.y + 150), z)
        inside = unreal.Vector(o.x + sx * (e.x - 150), o.y + sy * (e.y - 150), z)
        hit = trace(outside, inside, [])
        return bool(hit) and hit.to_tuple()[9] == actor

    corner_roof = {}
    for sx, sy in corners:
        z = roof_at(o.x + sx * (e.x - 60), o.y + sy * (e.y - 60))
        if z is not None and z > base + (top - base) * 0.55 and wall_at(sx, sy, base + (z - base) * 0.5):
            corner_roof[(sx, sy)] = z
    flat_top = len(corner_roof) == 4 and max(corner_roof.values()) - min(corner_roof.values()) < 300
    roof = min(corner_roof.values()) if corner_roof else None

    # Vertical LED edges, each up to its own corner's roof.
    if corner_roof and t_rng.random() < 0.75:
        start = base + max(600.0, e.z * 0.08)
        for (sx, sy), z in corner_roof.items():
            length = z - start - 40
            if length < 1500:
                continue
            at = unreal.Vector(o.x + sx * (e.x + 6), o.y + sy * (e.y + 6), start + length * 0.5)
            place(CUBE, strip_mats[color], at, unreal.Vector(0.14, 0.14, length / 100.0), label="LED_Edge")
            placed["strips"] += 1

    # Crown: two light bands wrapped round a flat top.
    if flat_top and t_rng.random() < 0.6:
        for k, drop in enumerate((90, 260)):
            z = roof - drop
            for axis in ("x", "y"):
                for s in (-1, 1):
                    if axis == "x":
                        at, scale = unreal.Vector(o.x + s * (e.x + 6), o.y, z), unreal.Vector(0.12, e.y * 2 / 100.0, 0.18)
                    else:
                        at, scale = unreal.Vector(o.x, o.y + s * (e.y + 6), z), unreal.Vector(e.x * 2 / 100.0, 0.12, 0.18)
                    place(CUBE, strip_mats[color if k == 0 else "White"], at, scale, label="LED_Crown")
                    placed["bands"] += 1

    # Floor bands every few storeys on a few showpiece box towers.
    if flat_top and t_rng.random() < 0.2:
        step = t_rng.choice([1200.0, 1600.0])
        z = base + 1500
        while z < roof - 400:
            for axis in ("x", "y"):
                for s in (-1, 1):
                    if axis == "x":
                        at, scale = unreal.Vector(o.x + s * (e.x + 5), o.y, z), unreal.Vector(0.08, e.y * 2 / 100.0, 0.08)
                    else:
                        at, scale = unreal.Vector(o.x, o.y + s * (e.y + 5), z), unreal.Vector(e.x * 2 / 100.0, 0.08, 0.08)
                    place(CUBE, strip_mats[color], at, scale, label="LED_Floor")
                    placed["bands"] += 1
            z += step

    # Aviation beacons sitting on the real roof at each corner, plus the top of any spire.
    if top > 8000:
        for (sx, sy), z in corner_roof.items():
            place(SPHERE, beacon_mat, unreal.Vector(o.x + sx * (e.x - 60), o.y + sy * (e.y - 60), z + 35), unreal.Vector(0.5, 0.5, 0.5), label="Beacon")
            placed["beacons"] += 1
        peak = roof_at(o.x, o.y)
        if peak is not None and (not corner_roof or peak > max(corner_roof.values()) + 500):
            place(SPHERE, beacon_mat, unreal.Vector(o.x, o.y, peak + 35), unreal.Vector(0.7, 0.7, 0.7), label="Beacon")
            placed["beacons"] += 1
    # Holo screens on street-facing walls of the towers near the action.
    if index < 70:
        faces = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        t_rng.shuffle(faces)
        for fx, fy in faces:
            width = (e.y if fx else e.x) * 2
            if width < 1200:
                continue
            probe_z = base + 1400
            face = unreal.Vector(o.x + fx * (e.x + 30), o.y + fy * (e.y + 30), probe_z)
            hit = trace(face, face + unreal.Vector(fx * 2500, fy * 2500, 0), [actor])
            if hit:
                continue  # another building is right in front
            tall = t_rng.random() < 0.35 or width < 2000
            if tall:
                w = min(width * 0.28, 900.0)
                h = w * 3.0
                material = t_rng.choice(tall_screens)
            else:
                w = min(width * 0.75, 3200.0)
                h = w * 9.0 / 16.0
                material = t_rng.choice(wide_screens)
            z = base + 900 + h * 0.5 + t_rng.uniform(0, max(0.0, min(e.z * 2 - h - 1500, 2500)))
            along = t_rng.uniform(-0.15, 0.15) * width
            at = unreal.Vector(o.x + fx * (e.x + 45) + (along if not fx else 0), o.y + fy * (e.y + 45) + (along if fx else 0), z)
            # The cube's +X face carries the texture the right way round when it faces outward.
            yaw = math.degrees(math.atan2(fy, fx))
            screen = place(CUBE, material, at, unreal.Vector(0.03, w / 100.0, h / 100.0), yaw=yaw, label="HoloScreen")
            placed["screens"] += 1
            break

# --------------------------------------------------------------------------------------------------
# Street level: holo kiosks along the sidewalks and small holo signs on shop walls.

CYL = unreal.load_asset("/Engine/BasicShapes/Cylinder")
pillar_mat = unreal.load_asset("/Game/HeroVerse/Materials/M_Solid")
pillar_mi = instance("MI_KioskBody", pillar_mat, [("Color", unreal.LinearColor(0.03, 0.035, 0.045, 1))], [("Metallic", 0.85), ("Roughness", 0.3)])
ring_mats = [strip_mats["Cyan"], strip_mats["Magenta"], strip_mats["Amber"]]


def street_points():
    """Outdoor ground points: floor tiles with open sky above, a few metres apart."""
    points, cells = [], set()
    for actor in eas.get_all_level_actors():
        if not isinstance(actor, unreal.StaticMeshActor) or actor.actor_has_tag(TAG):
            continue
        mesh = actor.static_mesh_component.static_mesh
        if not mesh or mesh.get_name() not in ("SM_Floor5M", "SM_floor_01"):
            continue
        o = actor.get_actor_location()
        if abs(o.z) > 200:
            continue
        cell = (round(o.x / 2500), round(o.y / 2500))
        if cell in cells:
            continue
        down = trace(unreal.Vector(o.x, o.y, o.z + 8000), unreal.Vector(o.x, o.y, o.z - 300), [])
        if not down or abs(down.to_tuple()[5].z - o.z) > 60:
            continue  # something overhead: indoors or under an awning
        cells.add(cell)
        points.append(down.to_tuple()[5])
    return points


points = street_points()
rng.shuffle(points)
log("%d open street points" % len(points))
kiosks = signs = 0
for p in points:
    # Which way is a wall? Look round at shop-front height.
    walls = []
    for yaw in range(0, 360, 90):
        d = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
        hit = trace(p + unreal.Vector(0, 0, 350), p + unreal.Vector(0, 0, 350) + d * 1400, [])
        if hit:
            walls.append((hit.to_tuple()[3], d, hit.to_tuple()[5], hit.to_tuple()[7]))
    walls.sort(key=lambda w: w[0])
    if walls and walls[0][0] > 250 and signs < 60:
        # A sign on the nearest wall, facing back toward the street, above the shop windows.
        dist, d, at, normal = walls[0]
        if abs(normal.z) < 0.2:
            tall = rng.random() < 0.4
            w, h = (170.0, 510.0) if tall else (420.0, 236.0)
            spot = at + normal * 12 + unreal.Vector(0, 0, (h * 0.5 + 120) if tall else 260)
            yaw = math.degrees(math.atan2(normal.y, normal.x))
            place(CUBE, rng.choice(tall_screens if tall else wide_screens), spot, unreal.Vector(0.02, w / 100.0, h / 100.0), yaw=yaw, label="HoloSign")
            signs += 1
    if (not walls or walls[0][0] > 500) and kiosks < 28:
        # A kiosk in the open: dark pillar, glowing base ring, a floating screen turned to the nearest wall's street.
        yaw = rng.uniform(0, 360)
        place(CYL, pillar_mi, p + unreal.Vector(0, 0, 130), unreal.Vector(0.32, 0.32, 2.6), label="Kiosk")
        ring = rng.choice(ring_mats)
        place(CYL, ring, p + unreal.Vector(0, 0, 4), unreal.Vector(1.1, 1.1, 0.04), label="KioskRing")
        place(CYL, ring, p + unreal.Vector(0, 0, 262), unreal.Vector(0.36, 0.36, 0.05), label="KioskRing")
        place(CUBE, rng.choice(tall_screens + wide_screens), p + unreal.Vector(0, 0, 420), unreal.Vector(0.02, 2.8, 1.6), yaw=yaw, label="KioskScreen")
        place(CUBE, rng.choice(wide_screens), p + unreal.Vector(0, 0, 380), unreal.Vector(0.02, 1.9, 1.07), yaw=yaw + 180, label="KioskScreen")
        kiosks += 1
placed["street signs"] = signs
placed["kiosks"] = kiosks

# --------------------------------------------------------------------------------------------------
# Backdrop: a ring of the pack's own towers beyond the playable city, so the skyline goes on to the horizon
# instead of ending in a white void. Tagged Backdrop (CityInfo leaves it out of the map, bounds and minimap).

BACKDROP = "Backdrop"
for actor in eas.get_all_level_actors():
    if actor.actor_has_tag(BACKDROP):
        eas.destroy_actor(actor)
city_lo = unreal.Vector(1e9, 1e9, 0)
city_hi = unreal.Vector(-1e9, -1e9, 0)
skyline = {}
for actor in eas.get_all_level_actors():
    if not isinstance(actor, unreal.StaticMeshActor) or actor.actor_has_tag(TAG):
        continue
    o, e = actor.get_actor_bounds(False)
    if e.x > 50000 or e.y > 50000:
        continue
    city_lo = unreal.Vector(min(city_lo.x, o.x - e.x), min(city_lo.y, o.y - e.y), 0)
    city_hi = unreal.Vector(max(city_hi.x, o.x + e.x), max(city_hi.y, o.y + e.y), 0)
    mesh = actor.static_mesh_component.static_mesh
    if mesh and e.z * 2 > 4000 and 800 < max(e.x, e.y) < 12000 and min(e.x, e.y) > 400:
        skyline.setdefault(mesh.get_name(), (mesh, actor.static_mesh_component.get_materials()))
towers_src = list(skyline.values())
log("backdrop from %d tower meshes, city %s .. %s" % (len(towers_src), city_lo, city_hi))

ground_mi = instance("MI_BackdropGround", pillar_mat, [("Color", unreal.LinearColor(0.035, 0.037, 0.04, 1))], [("Metallic", 0.0), ("Roughness", 0.85)])
b_rng = random.Random(77)
centre = (city_lo + city_hi) * 0.5
half = (city_hi - city_lo) * 0.5
ring_in, ring_out = 2500.0, 150000.0
# Ground under the ring, a little below street level so nothing z-fights with the city's own floor.
ground = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(centre.x, centre.y, -30), unreal.Rotator(0, 0, 0))
ground.static_mesh_component.set_static_mesh(CUBE)
ground.set_actor_scale3d(unreal.Vector((half.x + ring_out) * 2 / 100.0, (half.y + ring_out) * 2 / 100.0, 0.5))
ground.static_mesh_component.set_material(0, ground_mi)
ground.tags = [BACKDROP]
taken = []
count = 0
for attempt in range(3000):
    if count >= 420:
        break
    # Denser near the city, thinning out toward the horizon.
    dist = ring_in + (ring_out - ring_in) * (b_rng.random() ** 2.2)
    side = b_rng.random() * 4
    if side < 1:
        x, y = centre.x + b_rng.uniform(-half.x - dist, half.x + dist), centre.y + half.y + dist
    elif side < 2:
        x, y = centre.x + b_rng.uniform(-half.x - dist, half.x + dist), centre.y - half.y - dist
    elif side < 3:
        x, y = centre.x + half.x + dist, centre.y + b_rng.uniform(-half.y - dist, half.y + dist)
    else:
        x, y = centre.x - half.x - dist, centre.y + b_rng.uniform(-half.y - dist, half.y + dist)
    mesh, mats = b_rng.choice(towers_src)
    scale = b_rng.uniform(0.9, 1.6) * (1.0 + dist / ring_out * 0.8)
    radius = max(mesh.get_bounds().box_extent.x, mesh.get_bounds().box_extent.y) * scale
    if any((x - tx) ** 2 + (y - ty) ** 2 < (radius + tr + 600) ** 2 for tx, ty, tr in taken):
        continue
    taken.append((x, y, radius))
    yaw = b_rng.choice([0.0, 90.0, 180.0, 270.0])
    actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, 0), unreal.Rotator(0, 0, yaw))
    comp = actor.static_mesh_component
    comp.set_static_mesh(mesh)
    for i, m in enumerate(mats):
        comp.set_material(i, m)
    actor.set_actor_scale3d(unreal.Vector(scale, scale, scale * b_rng.uniform(0.9, 1.4)))
    # Sit it on the ground: the mesh pivot is not always at its base.
    o, e = actor.get_actor_bounds(False)
    actor.set_actor_location(unreal.Vector(x, y, -(o.z - e.z)), False, False)
    comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    actor.tags = [BACKDROP]
    count += 1
placed["backdrop towers"] = count

les.save_current_level()
log("dressed: %s" % placed)
