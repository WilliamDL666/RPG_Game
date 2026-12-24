"""Simulates an explosion (fire and smoke) and packs it into an 8x8 flipbook for the power effects.

  blender -b --factory-startup -P Scripts/blender_sim_blast.py -- <cache dir> <out.png> [resolution]

One render per frame carries every channel the game needs: the fire only emits red, the key light is green and the
sky is blue, so R = fire, G = key light on the smoke, B = ambient light on the smoke, A = opacity. The game's material
colours them, which is how one simulation serves as fire, blue plasma, violet energy or plain dust.
"""
import math
import os
import random
import sys
import time

import bpy
import numpy as np

cache, out = sys.argv[sys.argv.index("--") + 1:][:2]
res = int((sys.argv[sys.argv.index("--") + 3:] or ["112"])[0])
FRAMES, GRID, TILE = 64, 8, 256
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, FRAMES + 2
random.seed(11)

# ---- the charge: a lumpy cluster of blobs that burn for a few frames and are thrown outwards
for i in range(30):
    a, z = i * 2.4, 1 - 2 * (i + 0.5) / 30
    d = 0.36 * random.uniform(0.35, 1.0)
    r = math.sqrt(1 - z * z)
    v = (r * math.cos(a), r * math.sin(a), z)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=random.uniform(0.09, 0.2), location=[d * c for c in v])
    blob = bpy.context.object
    blob.hide_render = True
    m = blob.modifiers.new("Fluid", "FLUID")
    m.fluid_type = "FLOW"
    f = m.flow_settings
    f.flow_type, f.flow_behavior = "BOTH", "INFLOW"
    f.fuel_amount, f.density, f.temperature = 1.1, 1.6, 1.8
    f.use_initial_velocity = True
    speed = random.uniform(4.0, 9.0)
    f.velocity_coord = [c * speed for c in v]
    f.velocity_normal = 1.5
    f.use_inflow = True
    f.keyframe_insert("use_inflow", frame=1)
    f.use_inflow = False
    f.keyframe_insert("use_inflow", frame=random.choice((4, 5, 6)))

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.25))
domain = bpy.context.object
domain.scale = (4.4, 4.4, 4.4)
m = domain.modifiers.new("Fluid", "FLUID")
m.fluid_type = "DOMAIN"
d = m.domain_settings
d.domain_type = "GAS"
d.resolution_max = res
d.use_adaptive_domain = False
d.alpha, d.beta = 0.35, 0.9          # buoyancy from density and from heat
d.vorticity = 0.32
d.burning_rate, d.flame_smoke, d.flame_vorticity = 0.55, 2.4, 0.7
d.flame_ignition, d.flame_max_temp = 1.5, 3.2
d.use_dissolve_smoke, d.dissolve_speed = True, 130
d.time_scale = 0.9
d.cache_directory = cache
d.cache_type = "ALL"
d.cache_frame_start, d.cache_frame_end = 1, FRAMES + 2
t = time.time()
bpy.context.view_layer.objects.active = domain
with bpy.context.temp_override(object=domain, active_object=domain, selected_objects=[domain], scene=scene):
    bpy.ops.fluid.bake_all()
print("BLAST baked in %.0f s" % (time.time() - t), flush=True)

# ---- look
mat = bpy.data.materials.new("Blast")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
N = nt.nodes.new
output, add = N("ShaderNodeOutputMaterial"), N("ShaderNodeAddShader")
scatter, absorb, both, emit = N("ShaderNodeVolumeScatter"), N("ShaderNodeVolumeAbsorption"), N("ShaderNodeAddShader"), N("ShaderNodeEmission")
scatter.inputs["Color"].default_value = (0.86, 0.86, 0.86, 1)
absorb.inputs["Color"].default_value = (0.5, 0.5, 0.5, 1)
emit.inputs["Color"].default_value = (1, 0, 0, 1)


def scaled(name, k, power=1.0):
    a, p, q = N("ShaderNodeAttribute"), N("ShaderNodeMath"), N("ShaderNodeMath")
    a.attribute_name = name
    p.operation, q.operation = "POWER", "MULTIPLY"
    p.inputs[1].default_value, q.inputs[1].default_value = power, k
    nt.links.new(a.outputs["Fac"], p.inputs[0])
    nt.links.new(p.outputs[0], q.inputs[0])
    return q.outputs[0]


thick = scaled("density", 17.0)
nt.links.new(thick, scatter.inputs["Density"])
nt.links.new(scaled("density", 3.0), absorb.inputs["Density"])
nt.links.new(scaled("flame", 7.0, 2.2), emit.inputs["Strength"])
nt.links.new(scatter.outputs[0], both.inputs[0])
nt.links.new(absorb.outputs[0], both.inputs[1])
nt.links.new(both.outputs[0], add.inputs[0])
nt.links.new(emit.outputs[0], add.inputs[1])
nt.links.new(add.outputs[0], output.inputs["Volume"])
domain.data.materials.clear()
domain.data.materials.append(mat)

world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value, bg.inputs[1].default_value = (0, 0, 1, 1), 0.75
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(38), math.radians(34), 0))
bpy.context.object.data.color = (0, 1, 0)
bpy.context.object.data.energy = 5.5
bpy.ops.object.camera_add(location=(0, -12, 0.25), rotation=(math.pi / 2, 0, 0))
cam = bpy.context.object
cam.data.type, cam.data.ortho_scale = "ORTHO", 3.9
scene.camera = cam

r = scene.render
r.engine = "CYCLES"
r.resolution_x = r.resolution_y = TILE
r.film_transparent = True
r.image_settings.file_format = "OPEN_EXR"
r.image_settings.color_mode = "RGBA"
r.image_settings.color_depth = "16"
scene.view_settings.view_transform = "Raw"
c = scene.cycles
c.samples, c.use_denoising = 72, False
c.volume_bounces = 2
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = dev.type == kind
        c.device = "GPU"
        break
    except TypeError:
        continue
sheet = np.zeros((GRID * TILE, GRID * TILE, 4), np.float32)
t = time.time()
for i in range(FRAMES):
    scene.frame_set(i + 2)
    path = os.path.join(cache, "f%02d.exr" % i)
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "Non-Color"
    px = np.array(img.pixels[:], np.float32).reshape(TILE, TILE, 4)
    bpy.data.images.remove(img)
    row = GRID - 1 - i // GRID       # Blender counts rows from the bottom
    sheet[row * TILE:(row + 1) * TILE, (i % GRID) * TILE:(i % GRID + 1) * TILE] = px
    if i % 16 == 0:
        print("BLAST frame", i, "max", px.reshape(-1, 4).max(0), "%.0f s" % (time.time() - t), flush=True)
np.save(out[:-4] + ".npy", sheet)
print("BLAST rendered in %.0f s" % (time.time() - t), flush=True)
