"""Builds /Game/Maps/NYC_HeroCity from the 1950s NYC megapack level, with the game's own sky and grade.

  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/make_nyc_map.py"

The source level carries five suns, three fogs and two post volumes from its lighting tests; they are all
replaced by one movable sun, a sky atmosphere, a real-time sky light, clouds, thin fog and the cartoon grade
used by the grey-box city. Cinematic cameras from the pack's showcase go too. The pack's PlayerStart stays.
"""
import unreal

SOURCE = "/Game/NYC1950/Levels/NYC_Level_WC"
TARGET = "/Game/Maps/NYC_HeroCity"

eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

if eal.does_asset_exist(TARGET):
    eal.delete_asset(TARGET)
eal.duplicate_asset(SOURCE, TARGET)
les.load_level(TARGET)

REMOVE = (unreal.DirectionalLight, unreal.SkyLight, unreal.ExponentialHeightFog, unreal.PostProcessVolume,
          unreal.SkyAtmosphere, unreal.VolumetricCloud, unreal.CineCameraActor, unreal.AtmosphericFog
          if hasattr(unreal, "AtmosphericFog") else unreal.SkyAtmosphere)
removed = 0
for actor in eas.get_all_level_actors():
    if isinstance(actor, REMOVE):
        eas.destroy_actor(actor)
        removed += 1
# Blueprints (god rays and the like) can carry their own directional light; drop those too.
for actor in eas.get_all_level_actors():
    if actor.get_components_by_class(unreal.DirectionalLightComponent):
        eas.destroy_actor(actor)
        removed += 1
unreal.log("HeroVerse: removed %d lighting / camera actors" % removed)

start = next((a for a in eas.get_all_level_actors() if isinstance(a, unreal.PlayerStart)), None)
center = start.get_actor_location() if start else unreal.Vector(0, 0, 0)


def spawn(cls, loc, rot=None):
    return eas.spawn_actor_from_class(cls, loc, rot or unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))


sun = spawn(unreal.DirectionalLight, center + unreal.Vector(0, 0, 5000), unreal.Rotator(roll=0.0, pitch=-38.0, yaw=35.0))
sun_light = sun.get_component_by_class(unreal.DirectionalLightComponent)
sun_light.set_mobility(unreal.ComponentMobility.MOVABLE)
sun_light.set_editor_property("atmosphere_sun_light", True)
sun_light.set_editor_property("intensity", 8.0)

spawn(unreal.SkyAtmosphere, center)
sky = spawn(unreal.SkyLight, center + unreal.Vector(0, 0, 3000))
sky_light = sky.get_component_by_class(unreal.SkyLightComponent)
sky_light.set_mobility(unreal.ComponentMobility.MOVABLE)
sky_light.set_editor_property("real_time_capture", True)
fog = spawn(unreal.ExponentialHeightFog, center)
fog.get_component_by_class(unreal.ExponentialHeightFogComponent).set_editor_property("fog_density", 0.0008)
spawn(unreal.VolumetricCloud, center)

post = spawn(unreal.PostProcessVolume, center)
post.set_editor_property("unbound", True)
settings = post.get_editor_property("settings")
settings.set_editor_property("override_color_saturation", True)
settings.set_editor_property("color_saturation", unreal.Vector4(1.25, 1.25, 1.25, 1.0))
settings.set_editor_property("override_color_contrast", True)
settings.set_editor_property("color_contrast", unreal.Vector4(1.1, 1.1, 1.1, 1.0))
settings.set_editor_property("override_auto_exposure_bias", True)
settings.set_editor_property("auto_exposure_bias", -0.4)
post.set_editor_property("settings", settings)

if not start:
    spawn(unreal.PlayerStart, unreal.Vector(0, 0, 300))

les.save_current_level()
unreal.log("HeroVerse: created %s with %d actors" % (TARGET, len(eas.get_all_level_actors())))
