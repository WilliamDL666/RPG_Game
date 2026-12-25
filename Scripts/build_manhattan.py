"""Builds /Game/Maps/NYC_Manhattan from the plan: the film-set core of NYC_Modern in the middle of a real street grid.

  python Scripts/plan_manhattan.py
  .\\Scripts\\test\\go.ps1 -Mats build_manhattan.py            the whole level
  $env:HV_STAGES='Road,Props'; .\\Scripts\\test\\go.ps1 -Mats build_manhattan.py      only these parts of an existing level

NYC_Modern is only read. Everything becomes instances of one ACityBlocks actor (thousands of actors cost game time and memory).
Meshes named in the plan that do not exist yet are skipped and listed.
"""
import collections
import json
import math
import os
import time

import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()).replace("\\", "/")
SOURCE, TARGET = "/Game/Maps/NYC_Modern", "/Game/Maps/NYC_Manhattan"
eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
with open(ROOT + "/SourceArt/City/Plan/plan.json") as f:
    plan = json.load(f)
STAGES = [s for s in os.environ.get("HV_STAGES", "").split(",") if s]
TREES = ["/Game/NYC1950/Meshes/Foliage/" + n for n in plan.get("trees", [])]
began = time.time()


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


def load(path):
    return unreal.load_asset(path) if eal.does_asset_exist(path) else None


def on_core(comp, at):
    """Advertising screens stay where they hang on a building that stays; the old light strips all go."""
    ad = comp and any(m and m.get_name().startswith("MI_Holo") for m in comp.get_materials())
    return ad and any(b[0] - 150 < at.x < b[2] + 150 and b[1] - 150 < at.y < b[3] + 150 and b[4] > at.z for b in plan["core_solid"])


def fill_floor(floors):
    """The film set only had ground where its cameras looked: pave the rest of its blocks, and put a base under the whole city and its horizon."""
    lot, tar = load("/Game/City/Ground/SM_Gr_Lot"), load("/Game/City/Ground/M_Asphalt")
    flat = unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0)
    slab = lambda x0, y0, x1, y1, z: unreal.Transform(unreal.Vector((x0 + x1) / 2.0, (y0 + y1) / 2.0, z), flat, unreal.Vector((x1 - x0) / 4000.0, (y1 - y0) / 4000.0, 1.0))
    x0, y0, x1, y1 = plan["core"]
    edge, main = plan["road"] + plan["walk"], plan["streets"][2]
    step, paved = 100.0, 0
    for lo, hi, z, mats in ((y0, main - edge, 13.0, []), (main - edge, main + edge, -8.0, [tar]), (main + edge, y1, 13.0, [])):
        nx, ny = int(round((x1 - x0) / step)), max(1, int(round((hi - lo) / step)))
        dx, dy = (x1 - x0) / nx, (hi - lo) / ny
        free = [[True] * nx for _ in range(ny)]
        for f in floors:
            # A cell counts as covered when its middle is.
            for j in range(max(0, int(math.ceil((f[1] - lo) / dy - 0.5))), min(ny, int(math.floor((f[3] - lo) / dy - 0.5)) + 1)):
                for i in range(max(0, int(math.ceil((f[0] - x0) / dx - 0.5))), min(nx, int(math.floor((f[2] - x0) / dx - 0.5)) + 1)):
                    free[j][i] = False
        where = []
        for j in range(ny):
            for i in range(nx):
                if not free[j][i]:
                    continue
                w = 1
                while i + w < nx and w < 60 and free[j][i + w]:
                    w += 1
                h = 1
                while j + h < ny and h < 60 and all(free[j + h][i:i + w]):
                    h += 1
                for b in range(j, j + h):
                    free[b][i:i + w] = [False] * w
                where.append(slab(x0 + i * dx, lo + j * dy, x0 + (i + w) * dx, lo + (j + h) * dy, z))
                paved += w * h * dx * dy / 10000.0
        if where:
            blocks.add_batch("Core", lot, where, [m for m in mats if m], True, 0.0, False)
    far, cell = 140000.0, 20000.0
    n = int(far * 2 / cell)
    blocks.add_batch("Core", lot, [slab(-far + a * cell, -far + b * cell, -far + (a + 1) * cell, -far + (b + 1) * cell, -45.0) for a in range(n) for b in range(n)], [tar] if tar else [], True, 0.0, False)
    log("paved %.0f square metres the old set had left open, %d old floors" % (paved, len(floors)))


fresh = not STAGES or not eal.does_asset_exist(TARGET)
if fresh:
    if eal.does_asset_exist(TARGET):
        eal.delete_asset(TARGET)
    eal.duplicate_asset(SOURCE, TARGET)
les.load_level(TARGET)
blocks = next((a for a in eas.get_all_level_actors() if a.get_class().get_name() == "CityBlocks"), None)
if not blocks:
    blocks = eas.spawn_actor_from_class(unreal.CityBlocks, unreal.Vector(0, 0, 0))

if fresh:
    x0, y0, x1, y1 = plan["core"]
    gone, kept, groups = 0, 0, collections.OrderedDict()
    for actor in eas.get_all_level_actors():
        kind = actor.get_class().get_name()
        if kind not in ("StaticMeshActor", "DecalActor", "Emitter"):
            continue
        origin, extent = actor.get_actor_bounds(False)
        inside = x0 - 60 < origin.x < x1 + 60 and y0 - 60 < origin.y < y1 + 60
        tags = [str(t) for t in actor.tags]
        comp = actor.static_mesh_component if kind == "StaticMeshActor" else None
        mesh = comp.static_mesh if comp else None
        name = mesh.get_name() if mesh else ""
        # Loose stone towers and everything clipped to them go; the plan puts real blocks there.
        if "Backdrop" in tags or not inside or (comp and (not mesh or name.startswith("SM_MerBuilding"))) or ("HiTech" in tags and not on_core(comp, origin)):
            eas.destroy_actor(actor)
            gone += 1
            continue
        if not comp or comp.get_editor_property("mobility") != unreal.ComponentMobility.STATIC:
            kept += 1
            continue
        mats = tuple(m.get_path_name() if m else "" for m in comp.get_materials())
        solid = comp.get_collision_enabled() != unreal.CollisionEnabled.NO_COLLISION
        key = (mesh.get_path_name(), mats, solid, bool(comp.get_editor_property("cast_shadow")))
        groups.setdefault(key, []).append((actor.get_actor_transform(), actor))
    merged = 0
    floors = []          # what the old set already has underfoot: x0, y0, x1, y1

    def footprint(b, t):
        pts = [t.transform_location(unreal.Vector(x, y, b.max.z)) for x in (b.min.x, b.max.x) for y in (b.min.y, b.max.y)]
        return (min(q.x for q in pts), min(q.y for q in pts), max(q.x for q in pts), max(q.y for q in pts))

    # The old main street gets the same asphalt and markings as the rest of the city.
    slab = load("/Game/City/Ground/SM_Gr_Road_4000")
    for key in [k for k in groups if slab and k[0].endswith(".SM_Road01")]:
        items = groups.pop(key)
        b = unreal.load_asset(key[0]).get_bounding_box()
        where = []
        for t, actor in items:
            middle = t.transform_location(unreal.Vector((b.min.x + b.max.x) / 2.0, (b.min.y + b.max.y) / 2.0, b.max.z))
            yaw = t.rotation.rotator().yaw
            ahead = unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw).get_forward_vector() if hasattr(unreal.Rotator, "get_forward_vector") else unreal.MathLibrary.get_forward_vector(unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
            long, wide = (b.max.x - b.min.x) * t.scale3d.x, (b.max.y - b.min.y) * t.scale3d.y
            log("old road slab at %s yaw %.0f, %.0f x %.0f" % (middle.to_tuple(), yaw, long, wide))
            floors.append(footprint(b, t))
            where.append(unreal.Transform(middle - ahead * (long / 2.0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), unreal.Vector(long / 4000.0, wide / 1800.0, 1.0)))
            eas.destroy_actor(actor)
        blocks.add_batch("Core", slab, where, [], True, 0.0, True)
        for name in ("CentreLine_4000", "LaneDash_4000"):
            paint = load("/Game/City/Ground/SM_Gr_" + name)
            if paint:
                blocks.add_batch("Core", paint, where, [], False, 30000.0, False)
    for (path, mats, solid, shadow), items in groups.items():
        mesh = unreal.load_asset(path)
        blocks.add_batch("Core", mesh, [t for t, _ in items], [unreal.load_asset(m) if m else None for m in mats], solid, 0.0, shadow)
        b = mesh.get_bounding_box()
        size = (b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z)
        if size[2] < 80.0 and size[0] * size[1] > 250000.0 and min(t.translation.z for t, _ in items) < 100.0:
            log("floor %s x%d %.0f %.0f %.0f %s" % (path.rsplit(".", 1)[-1], len(items), size[0], size[1], size[2], [m.rsplit(".", 1)[-1] for m in mats]))
        if size[2] < 80.0:
            for t, _ in items:
                f = footprint(b, t)
                if -60.0 < t.translation.z < 60.0 and (f[2] - f[0]) * (f[3] - f[1]) > 40000.0:
                    floors.append(f)
        for _, actor in items:
            eas.destroy_actor(actor)
        merged += len(items)
    fill_floor(floors)
    log("core: %d actors became %d batches, %d kept, %d removed (%.0f s)" % (merged, len(groups), kept, gone, time.time() - began))

missing = collections.Counter()
done = collections.Counter()
if STAGES:
    for stage in STAGES:
        blocks.clear_group(stage)
glass_list = ROOT + "/SourceArt/City/Plan/house_glass.json"
PANES = json.load(open(glass_list)) if os.path.exists(glass_list) else {}      # which slots of the old houses are black paint instead of glass, see build_house_glass.py
PANE = load("/Game/City/Look/M_HouseGlass") if PANES else None
for key, places in plan["sets"].items():
    group, path, solid, cull, shadow = key.split("|")
    if STAGES and group not in STAGES:
        continue
    if path.startswith("TREE"):
        path = TREES[int(path[4:]) % len(TREES)] if TREES else ""
    mesh = load(path) if path else None
    if not mesh:
        missing[path or key] += len(places)
        continue
    where = [unreal.Transform(unreal.Vector(p[0], p[1], p[2]), unreal.Rotator(roll=0.0, pitch=0.0, yaw=p[3]), unreal.Vector(p[4], p[5], p[6])) for p in places]
    own = []
    if group == "Trees":      # leaves that let the light through, see build_tree_materials.py
        for slot in mesh.get_editor_property("static_materials"):
            mat = slot.get_editor_property("material_interface")
            own.append((load("/Game/NYC1950/HeroVerse/%s_City" % mat.get_name()) if mat else None) or mat)
    elif PANE and path in PANES:
        own = [PANE if i in PANES[path] else slot.get_editor_property("material_interface") for i, slot in enumerate(mesh.get_editor_property("static_materials"))]
    blocks.add_batch(group, mesh, where, own, solid == "1", float(cull), shadow == "1")
    done[group] += len(places)



# The traffic reads its grid, the closed stretches and the parked cars from the level.
if hasattr(unreal, "StreetTraffic") and (not STAGES or "Traffic" in STAGES):
    for old in eas.get_all_level_actors():
        if isinstance(old, unreal.StreetTraffic):
            eas.destroy_actor(old)
    traffic = eas.spawn_actor_from_class(unreal.StreetTraffic, unreal.Vector(0, 0, 0))
    traffic.set_actor_label("StreetTraffic")
    traffic.set_grid(plan["avenues"], plan["streets"], plan["road"])
    x0, _, x1, _ = plan["core"]
    traffic.close_segment(False, plan["streets"][2], x0, x1, True)      # the old main street belongs to people
    for p in plan["parked"]:
        tone = plan["paints"][p[5]] if p[4] else [0.82, 0.40, 0.012]
        traffic.add_parked(unreal.Transform(unreal.Vector(p[0], p[1], p[2]), unreal.Rotator(roll=0.0, pitch=0.0, yaw=p[3]), unreal.Vector(1, 1, 1)), p[4], unreal.LinearColor(tone[0], tone[1], tone[2], 1.0))
    log("traffic: %d parked cars" % len(plan["parked"]))


def box(lo, hi):
    b = unreal.Box()
    b.set_editor_property("min", unreal.Vector(*lo))
    b.set_editor_property("max", unreal.Vector(*hi))
    b.set_editor_property("is_valid", True)
    return b


boxes = [box((h["foot"][0], h["foot"][1], 0.0), (h["foot"][2], h["foot"][3], h["top"])) for h in plan["houses"]]
boxes += [box((b[0], b[1], 0.0), (b[2], b[3], b[4])) for b in plan["core_solid"] if b[4] > 900.0 and b[2] - b[0] >= 300.0 and b[3] - b[1] >= 300.0]
blocks.set_editor_property("buildings", boxes)
edge = plan["road"] + plan["walk"]
blocks.set_editor_property("playable", box((plan["avenues"][0] - edge, plan["streets"][0] - edge, -200.0), (plan["avenues"][-1] + edge, plan["streets"][-1] + edge, 20000.0)))
blocks.set_editor_property("rails", [unreal.Vector(*p) for p in plan["rails"]])
at = lambda l, v: unreal.Vector(l["centre"], v, l["z"]) if l["vertical"] else unreal.Vector(v, l["centre"], l["z"])
blocks.set_editor_property("rail_frames", [at(l, v) for l in plan["lines"] for v in l["frames"]])
blocks.set_editor_property("rail_stops", [at(l, v) for l in plan["lines"] for v in l["stations"]])
blocks.set_editor_property("lamps", [unreal.Vector(*p) for p in plan["lamps"]])

# Materials have to be told that instances and Nanite use them, or the game shows grey clay instead of them.
USES = (("used_with_instanced_static_meshes", unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES), ("used_with_nanite", unreal.MaterialUsage.MATUSAGE_NANITE))
seen, told, plain = set(), [], collections.Counter()
for comp in blocks.get_components_by_class(unreal.InstancedStaticMeshComponent):
    mesh = comp.static_mesh
    nanite = mesh and mesh.get_editor_property("nanite_settings").get_editor_property("enabled")
    mats = comp.get_materials()
    if mesh and not nanite:
        plain["%s (%d parts)" % (mesh.get_path_name().split(".")[0], len(mats))] += comp.get_instance_count()
    for mat in mats:
        base = mat.get_base_material() if mat else None
        if not base or base.get_path_name() in seen or not base.get_path_name().startswith("/Game/"):
            continue
        seen.add(base.get_path_name())
        changed = False
        for prop, use in USES:
            if not base.get_editor_property(prop):
                unreal.MaterialEditingLibrary.set_material_usage(base, use)
                changed = True
        if changed:
            eal.save_loaded_asset(base, only_if_is_dirty=False)
            told.append(base.get_name())
log("%d base materials, %d told about instances: %s" % (len(seen), len(told), told))
log("without Nanite: %s" % plain.most_common(60))
les.save_current_level()
log("placed %s; missing %s" % (dict(done), dict(missing)))
log("level saved after %.0f s" % (time.time() - began))
