"""Builds /Game/Maps/NYC_Modern from the modern New York City pack (Content/NewYorkCity), lit for Lumen.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/make_nyc_modern_map.py"

The pack's map is built for baked lighting. Its sun, sky light, fogs, post volume, lightmass volume, cinematic
camera and the spot/point lights placed for the bake are removed and replaced by one movable rig set to a
late afternoon: warm sun 32 degrees up (high enough to reach the streets between the towers), real-time sky light, sky atmosphere, volumetric height fog and a filmic grade.
That light suits the high-tech dressing (decorate_nyc_hightech.py) whose emissive strips and screens need a
darker sky to read. A PlayerStart goes on an open street tile near the middle of the city.
"""
import math

import unreal

SOURCE = "/Game/NewYorkCity/Maps/NewYorkCity"
TARGET = "/Game/Maps/NYC_Modern"

eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


if eal.does_asset_exist(TARGET):
    eal.delete_asset(TARGET)
eal.duplicate_asset(SOURCE, TARGET)
les.load_level(TARGET)
world = unreal.EditorLevelLibrary.get_editor_world()

REMOVE = (unreal.DirectionalLight, unreal.SkyLight, unreal.ExponentialHeightFog, unreal.PostProcessVolume, unreal.SkyAtmosphere,
          unreal.VolumetricCloud, unreal.CineCameraActor, unreal.LightmassImportanceVolume, unreal.SpotLight, unreal.PointLight,
          unreal.PlayerStart)
removed = 0
for actor in eas.get_all_level_actors():
    name = actor.get_class().get_name()
    if isinstance(actor, REMOVE) or name in ("AtmosphericFog", "SphereReflectionCapture"):
        eas.destroy_actor(actor)
        removed += 1
for actor in eas.get_all_level_actors():
    if actor.get_components_by_class(unreal.DirectionalLightComponent):
        eas.destroy_actor(actor)
        removed += 1
log("removed %d baked-lighting / camera actors" % removed)

# Everything left is lit live now: make sure nothing still expects lightmaps.
moved = 0
for actor in eas.get_all_level_actors():
    if isinstance(actor, unreal.StaticMeshActor):
        comp = actor.static_mesh_component
        if comp.get_editor_property("mobility") != unreal.ComponentMobility.STATIC:
            continue
        comp.set_editor_property("cast_shadow", True)
        moved += 1
log("checked %d static meshes" % moved)

# City extent (skip skydome-sized meshes).
lo = unreal.Vector(1e9, 1e9, 1e9)
hi = unreal.Vector(-1e9, -1e9, -1e9)
floors = []
for actor in eas.get_all_level_actors():
    if not isinstance(actor, unreal.StaticMeshActor):
        continue
    origin, extent = actor.get_actor_bounds(False)
    if extent.x > 50000 or extent.y > 50000:
        continue
    lo = unreal.Vector(min(lo.x, origin.x - extent.x), min(lo.y, origin.y - extent.y), min(lo.z, origin.z - extent.z))
    hi = unreal.Vector(max(hi.x, origin.x + extent.x), max(hi.y, origin.y + extent.y), max(hi.z, origin.z + extent.z))
    mesh = actor.static_mesh_component.static_mesh
    if mesh and mesh.get_name() == "SM_Floor5M":
        floors.append(origin)
center = (lo + hi) * 0.5
log("city bounds %s .. %s" % (lo, hi))


def open_sky(point):
    """True if nothing but the floor tile itself is above this street point."""
    start = unreal.Vector(point.x, point.y, point.z + 20000)
    end = unreal.Vector(point.x, point.y, point.z - 200)
    hit = unreal.SystemLibrary.line_trace_single(world, start, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [],
                                                 unreal.DrawDebugTrace.NONE, True)
    if not hit:
        return None
    impact = hit.to_tuple()[4]
    return impact if abs(impact.z - point.z) < 120 else None


floors.sort(key=lambda p: (p.x - center.x) ** 2 + (p.y - center.y) ** 2)
start_point = None
for p in floors[:400]:
    ground = open_sky(p)
    if ground:
        start_point = ground
        break
if not start_point:
    start_point = unreal.Vector(center.x, center.y, 300)
    log("no open street found near the middle; PlayerStart dropped from above")
start = eas.spawn_actor_from_class(unreal.PlayerStart, start_point + unreal.Vector(0, 0, 120), unreal.Rotator(0, 0, 0))
log("PlayerStart at %s" % start.get_actor_location())


def spawn(cls, loc, rot=None):
    return eas.spawn_actor_from_class(cls, loc, rot or unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))


# --- Late-afternoon lighting rig ---
sun = spawn(unreal.DirectionalLight, center + unreal.Vector(0, 0, 20000), unreal.Rotator(roll=0.0, pitch=-32.0, yaw=-40.0))
sun_light = sun.get_component_by_class(unreal.DirectionalLightComponent)
sun_light.set_mobility(unreal.ComponentMobility.MOVABLE)
sun_light.set_editor_property("atmosphere_sun_light", True)
sun_light.set_editor_property("intensity", 10.0)
sun_light.set_editor_property("light_color", unreal.Color(255, 228, 196, 255))
sun_light.set_editor_property("use_temperature", False)

spawn(unreal.SkyAtmosphere, center)
sky = spawn(unreal.SkyLight, center + unreal.Vector(0, 0, 5000))
sky_light = sky.get_component_by_class(unreal.SkyLightComponent)
sky_light.set_mobility(unreal.ComponentMobility.MOVABLE)
sky_light.set_editor_property("real_time_capture", True)
sky_light.set_editor_property("intensity", 1.6)

fog = spawn(unreal.ExponentialHeightFog, center + unreal.Vector(0, 0, -400))
fog_comp = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
fog_comp.set_editor_property("fog_density", 0.0045)
fog_comp.set_editor_property("fog_height_falloff", 0.35)
fog_comp.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.10, 0.16, 0.30, 1.0))
for prop, value in (("enable_volumetric_fog", True), ("volumetric_fog_scattering_distribution", 0.6),
                    ("volumetric_fog_extinction_scale", 0.6)):
    try:
        fog_comp.set_editor_property(prop, value)
    except Exception as error:
        log("fog setting %s skipped: %s" % (prop, error))

cloud = spawn(unreal.VolumetricCloud, center)

post = spawn(unreal.PostProcessVolume, center)
post.set_editor_property("unbound", True)
s = post.get_editor_property("settings")
for prop, value in (
        ("auto_exposure_bias", -0.2),
        ("bloom_intensity", 1.1), ("bloom_threshold", 1.6),
        ("color_saturation", unreal.Vector4(1.05, 1.05, 1.05, 1.0)), ("color_contrast", unreal.Vector4(1.05, 1.05, 1.05, 1.0)),
        ("color_gain_highlights", unreal.Vector4(1.04, 1.0, 0.96, 1.0)),
        ("vignette_intensity", 0.35), ("film_grain_intensity", 0.08), ("scene_fringe_intensity", 0.25),
        ("lumen_scene_lighting_quality", 1.0), ("lumen_final_gather_quality", 1.0)):
    try:
        s.set_editor_property("override_" + prop, True)
        s.set_editor_property(prop, value)
    except Exception as error:
        log("post setting %s skipped: %s" % (prop, error))
post.set_editor_property("settings", s)

les.save_current_level()
log("created %s with %d actors" % (TARGET, len(eas.get_all_level_actors())))
