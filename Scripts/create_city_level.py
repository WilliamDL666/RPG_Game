"""Creates /Game/Maps/CityPrototype: sky lighting, a player start and the grey-box city.

Run headless:
  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/create_city_level.py"
Re-running rebuilds the map from scratch.
"""
import unreal

MAP_PATH = "/Game/Maps/CityPrototype"

level_subsystem = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actor_subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

if unreal.EditorAssetLibrary.does_asset_exist(MAP_PATH):
    unreal.EditorAssetLibrary.delete_asset(MAP_PATH)

if not level_subsystem.new_level(MAP_PATH):
    raise RuntimeError("Could not create " + MAP_PATH)


def spawn(actor_class, location, rotation=None):
    rotation = rotation or unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0)
    return actor_subsystem.spawn_actor_from_class(actor_class, location, rotation)


sun = spawn(unreal.DirectionalLight, unreal.Vector(0, 0, 5000), unreal.Rotator(roll=0.0, pitch=-40.0, yaw=30.0))
sun_light = sun.get_component_by_class(unreal.DirectionalLightComponent)
sun_light.set_mobility(unreal.ComponentMobility.MOVABLE)
sun_light.set_editor_property("atmosphere_sun_light", True)
sun_light.set_editor_property("intensity", 8.0)

spawn(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))

sky = spawn(unreal.SkyLight, unreal.Vector(0, 0, 3000))
sky_light = sky.get_component_by_class(unreal.SkyLightComponent)
sky_light.set_mobility(unreal.ComponentMobility.MOVABLE)
sky_light.set_editor_property("real_time_capture", True)

fog = spawn(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
fog.get_component_by_class(unreal.ExponentialHeightFogComponent).set_editor_property("fog_density", 0.0008)

spawn(unreal.VolumetricCloud, unreal.Vector(0, 0, 0))

post = spawn(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
post.set_editor_property("unbound", True)
# Cartoon grade: punchier colour and contrast, slightly darker exposure so the bright sky doesn't wash things out.
settings = post.get_editor_property("settings")
settings.set_editor_property("override_color_saturation", True)
settings.set_editor_property("color_saturation", unreal.Vector4(1.3, 1.3, 1.3, 1.0))
settings.set_editor_property("override_color_contrast", True)
settings.set_editor_property("color_contrast", unreal.Vector4(1.15, 1.15, 1.15, 1.0))
settings.set_editor_property("override_auto_exposure_bias", True)
settings.set_editor_property("auto_exposure_bias", -0.6)
post.set_editor_property("settings", settings)

spawn(unreal.PlayerStart, unreal.Vector(0, 0, 200))

city_class = unreal.load_class(None, "/Script/HeroVerse.CityGenerator")
spawn(city_class, unreal.Vector(0, 0, 0))

level_subsystem.save_current_level()
unreal.log("HeroVerse: created " + MAP_PATH)
