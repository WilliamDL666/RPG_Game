"""Simulates fire, smoke and dust with Mantaflow and renders them as 8x8 flipbooks for the power effects.

  blender -b --factory-startup -P Scripts/blender_sim_fx.py -- <blast|flame|dust> <cache dir> <out.npz> [resolution] [tile] [samples]

Every frame is rendered three times, each colour channel holding one light:
  light 1: R = fire, G = lit from above, B = lit from the left
  light 2: R = lit from the right, G = lit from below, B = lit from the camera
  motion:  the simulation's own velocity, seen from the camera
Scripts/pack_fx.py turns the result into textures; the game's material lights and colours them.
"""
import math
import os
import random
import sys
import time

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
kind, cache, out = argv[:3]
res, tile, samples = (int(argv[i]) if len(argv) > i else d for i, d in ((3, 128), (4, 256), (5, 96)))
GRID = 8
# frames simulated, first frame shown, frames kept, domain size, domain centre, width of the picture, picture centre
SETUP = {
    "blast": dict(end=68, first=2, keep=64, size=(4.6, 4.6, 4.6), at=(0, 0, 0.45), wide=3.7, look=0.42),
    "flame": dict(end=122, first=42, keep=80, size=(2.0, 2.0, 3.0), at=(0, 0, 1.3), wide=2.5, look=1.14),
    "dust": dict(end=68, first=2, keep=64, size=(4.6, 4.6, 3.2), at=(0, 0, 0.9), wide=3.9, look=0.62),
}[kind]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, SETUP["end"]
random.seed({"blast": 11, "flame": 5, "dust": 8}[kind])


def source(at, radius, velocity, stop, fuel, density, heat, normal=0.0):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=at)
    blob = bpy.context.object
    blob.hide_render = True
    m = blob.modifiers.new("Fluid", "FLUID")
    m.fluid_type = "FLOW"
    f = m.flow_settings
    f.flow_type = "BOTH" if fuel else "SMOKE"
    f.flow_behavior = "INFLOW"
    if fuel:
        f.fuel_amount = fuel
    f.density, f.temperature = density, heat
    f.use_initial_velocity = True
    f.velocity_coord = velocity
    f.velocity_normal = normal
    f.use_inflow = True
    if stop:
        f.keyframe_insert("use_inflow", frame=1)
        f.use_inflow = False
        f.keyframe_insert("use_inflow", frame=stop)
    return blob


if kind == "blast":
    # A lumpy charge thrown outwards, with a few fast fingers that tear through the front of the fireball.
    for i in range(46):
        a, z = i * 2.4, 1 - 2 * (i + 0.5) / 46
        r = math.sqrt(1 - z * z)
        v = (r * math.cos(a), r * math.sin(a), z)
        d = 0.34 * random.uniform(0.3, 1.0)
        fast = i % 6 == 0
        speed = random.uniform(9.5, 13.5) if fast else random.uniform(3.0, 8.0)
        source([d * c for c in v], random.uniform(0.06, 0.1) if fast else random.uniform(0.09, 0.19),
               [c * speed for c in v], random.choice((4, 5)) if fast else random.choice((4, 5, 6, 7)), random.uniform(0.9, 1.5), 1.5, 1.9, 1.5)
elif kind == "flame":
    for i in range(16):
        a, d = i * 2.4, 0.42 * math.sqrt((i + 0.5) / 16)
        blob = source((d * math.cos(a), d * math.sin(a), 0.05), random.uniform(0.07, 0.13), (0, 0, random.uniform(1.0, 2.2)), 0, random.uniform(0.6, 1.0), 0.06, 1.8)
        # Every jet wanders, so the fire never settles into a cone.
        for f in range(1, SETUP["end"] + 8, 7):
            blob.location = (d * math.cos(a) + random.uniform(-0.12, 0.12), d * math.sin(a) + random.uniform(-0.12, 0.12), 0.05)
            blob.keyframe_insert("location", frame=f)
else:
    # Dirt kicked up and outwards from the ground.
    for i in range(40):
        a, d = i * 2.4, 0.5 * math.sqrt((i + 0.5) / 40)
        out_way, lift = random.uniform(2.0, 6.5), random.uniform(1.2, 6.5) * (1.15 - d)
        source((d * math.cos(a), d * math.sin(a), -0.35), random.uniform(0.07, 0.17), (out_way * math.cos(a), out_way * math.sin(a), lift), random.choice((4, 5, 6, 8)), 0, random.uniform(0.8, 1.6), 0.0, 0.8)

bpy.ops.mesh.primitive_cube_add(size=1, location=SETUP["at"])
domain = bpy.context.object
domain.scale = SETUP["size"]
m = domain.modifiers.new("Fluid", "FLUID")
m.fluid_type = "DOMAIN"
d = m.domain_settings
d.domain_type = "GAS"
d.resolution_max = res
d.use_adaptive_domain = False
d.use_noise, d.noise_scale, d.noise_strength, d.noise_pos_scale = True, 2, 0.9, 2.0
d.cache_directory = cache
d.cache_type = "ALL"
d.cache_frame_start, d.cache_frame_end = 1, SETUP["end"]
if kind == "blast":
    d.alpha, d.beta, d.vorticity, d.time_scale = 0.25, 0.75, 0.42, 0.85
    d.burning_rate, d.flame_smoke, d.flame_vorticity = 0.40, 3.2, 0.9
    d.flame_ignition, d.flame_max_temp = 1.4, 3.0
    d.use_dissolve_smoke, d.dissolve_speed = True, 140
elif kind == "flame":
    d.alpha, d.beta, d.vorticity, d.time_scale = 0.05, 2.6, 0.3, 0.9
    d.burning_rate, d.flame_smoke, d.flame_vorticity = 0.42, 0.22, 0.7
    d.flame_ignition, d.flame_max_temp = 1.5, 3.0
    d.use_dissolve_smoke, d.dissolve_speed = True, 26
    d.use_collision_border_bottom = True
else:
    d.alpha, d.beta, d.vorticity, d.time_scale = -0.12, 0.0, 0.5, 0.8
    d.use_dissolve_smoke, d.dissolve_speed = True, 95
    d.use_collision_border_bottom = True
t = time.time()
bpy.context.view_layer.objects.active = domain
with bpy.context.temp_override(object=domain, active_object=domain, selected_objects=[domain], scene=scene):
    bpy.ops.fluid.bake_all()
print("FX %s baked in %.0f s" % (kind, time.time() - t), flush=True)


# ---- looks
class Look:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.t.nodes.clear()
        self.end = self.new("OutputMaterial")

    def new(self, what, **inputs):
        n = self.t.nodes.new("ShaderNode" + what)
        for k, v in inputs.items():
            n.inputs[k].default_value = v
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def math(self, op, a, b):
        n = self.new("Math")
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def grid(self, name, out="Fac"):
        n = self.new("Attribute")
        n.attribute_name = name
        return n.outputs[out]

    def add(self, *shaders):
        a = shaders[0]
        for b in shaders[1:]:
            n = self.new("AddShader")
            self.link(a, n.inputs[0])
            self.link(b, n.inputs[1])
            a = n.outputs[0]
        self.link(a, self.end.inputs["Volume"])


def body(fire):
    look = Look("Fire" if fire else "Smoke")
    density, flame = look.grid("density"), look.grid("flame")
    thick = {"blast": 24.0, "flame": 9.0, "dust": 13.0}[kind]
    # Burning gas hides what burns behind it: without this a fireball is a flat glow instead of a rolling surface.
    matter = look.math("ADD", look.math("MULTIPLY", density, thick), look.math("MULTIPLY", flame, {"blast": 10.0, "flame": 2.5, "dust": 0.0}[kind]))
    scatter, absorb = look.new("VolumeScatter", Color=(0.88, 0.88, 0.88, 1)), look.new("VolumeAbsorption", Color=(0.4, 0.4, 0.4, 1))
    look.link(matter, scatter.inputs["Density"])
    look.link(look.math("MULTIPLY", matter, 0.16 if kind != "dust" else 0.08), absorb.inputs["Density"])
    parts = [scatter.outputs[0], absorb.outputs[0]]
    if fire and kind != "dust":
        emit = look.new("Emission", Color=(1, 0, 0, 1))
        look.link(look.math("MULTIPLY", look.math("POWER", flame, 2.6), {"blast": 26.0, "flame": 9.0}[kind]), emit.inputs["Strength"])
        parts.append(emit.outputs[0])
    look.add(*parts)
    return look.m


def motion():
    look = Look("Motion")
    matter = look.math("ADD", look.math("MULTIPLY", look.grid("density"), 14.0), look.math("MULTIPLY", look.grid("flame"), 8.0))
    split, join = look.new("SeparateXYZ"), look.new("CombineColor")
    look.link(look.grid("velocity", "Vector"), split.inputs[0])
    for axis, pin in ((0, 0), (2, 1)):
        look.link(look.math("ADD", look.math("MULTIPLY", split.outputs[axis], 0.02), 0.5), join.inputs[pin])
    join.inputs[2].default_value = 1.0
    emit, absorb = look.new("Emission"), look.new("VolumeAbsorption", Color=(0, 0, 0, 1))
    look.link(join.outputs[0], emit.inputs["Color"])
    look.link(matter, emit.inputs["Strength"])
    look.link(matter, absorb.inputs["Density"])
    look.add(emit.outputs[0], absorb.outputs[0])
    return look.m


FIRE, SMOKE, MOTION = body(True), body(False), motion()
domain.data.materials.clear()
domain.data.materials.append(FIRE)

scene.world = bpy.data.worlds.new("Dark")
scene.world.use_nodes = True
next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = 0.0


def sun(colour, *turn):
    bpy.ops.object.light_add(type="SUN", rotation=[math.radians(a) for a in turn])
    lamp = bpy.context.object
    lamp.data.color, lamp.data.energy, lamp.data.angle = colour, 4.0, math.radians(12)
    return lamp


# A sun shines along its own -Z. The camera looks along +Y with +X to the right.
SET1 = [sun((0, 1, 0), 0, 0, 0), sun((0, 0, 1), 0, -90, 0)]                             # above, left
SET2 = [sun((1, 0, 0), 0, 90, 0), sun((0, 1, 0), 180, 0, 0), sun((0, 0, 1), 90, 0, 0)]  # right, below, camera
bpy.ops.object.camera_add(location=(0, -12, SETUP["look"]), rotation=(math.pi / 2, 0, 0))
cam = bpy.context.object
cam.data.type, cam.data.ortho_scale = "ORTHO", SETUP["wide"]
scene.camera = cam

r, c = scene.render, scene.cycles
r.engine = "CYCLES"
r.film_transparent = True
r.image_settings.file_format = "OPEN_EXR"
r.image_settings.color_mode = "RGBA"
r.image_settings.color_depth = "16"
scene.view_settings.view_transform = "Raw"
c.use_denoising = True
c.volume_bounces = 3
prefs = bpy.context.preferences.addons["cycles"].preferences
for device in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = device
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = dev.type == device
        c.device = "GPU"
        break
    except TypeError:
        continue


def shoot(look, lamps, size, spp, name):
    domain.data.materials[0] = look
    for lamp in SET1 + SET2:
        lamp.hide_render = lamp not in lamps
    r.resolution_x = r.resolution_y = size
    c.samples = spp
    r.filepath = os.path.join(cache, name + ".exr")
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(r.filepath)
    img.colorspace_settings.name = "Non-Color"
    px = np.array(img.pixels[:], np.float32).reshape(size, size, 4)[::-1]
    bpy.data.images.remove(img)
    return px


keep = SETUP["keep"]
one, two = (np.zeros((keep, tile, tile, 4), np.float16) for _ in range(2))
flow = np.zeros((keep, 128, 128, 4), np.float16)
t = time.time()
for i in range(keep):
    scene.frame_set(SETUP["first"] + i)
    one[i] = shoot(FIRE, SET1, tile, samples, "a")
    two[i] = shoot(SMOKE, SET2, tile, samples, "b")
    flow[i] = shoot(MOTION, [], 128, 16, "m")
    if i % 8 == 0:
        print("FX %s frame %d, max %s, %.0f s" % (kind, i, one[i].reshape(-1, 4).max(0), time.time() - t), flush=True)
np.savez_compressed(out, one=one, two=two, flow=flow, wide=SETUP["wide"])
print("FX %s rendered in %.0f s" % (kind, time.time() - t), flush=True)
