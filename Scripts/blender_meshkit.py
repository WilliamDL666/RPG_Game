"""Shape kit shared by the scripts that build static meshes from simple solids (landmarks, robot gear)."""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


class Kit:
    """Collects simple shapes into one mesh, one material slot per colour."""

    def __init__(self):
        self.bm = bmesh.new()
        self.slots = []

    def add(self, material, make, bevel=0.0, smooth=False):
        if material not in self.slots:
            self.slots.append(material)
        part = bmesh.new()
        make(part)
        if bevel:
            bmesh.ops.bevel(part, geom=list(part.edges), offset=bevel, segments=2, affect="EDGES", profile=0.6)
        bmesh.ops.recalc_face_normals(part, faces=part.faces)
        for f in part.faces:
            f.material_index = self.slots.index(material)
            f.smooth = smooth
        mesh = bpy.data.meshes.new("part")
        part.to_mesh(mesh)
        part.free()
        self.bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)

    def box(self, material, at, size, bevel=2.0, yaw=0.0, pitch=0.0):
        m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(pitch), 4, "Y") @ Matrix.Diagonal((*size, 1))
        self.add(material, lambda b: bmesh.ops.create_cube(b, size=1.0, matrix=m), min(bevel, min(size) * 0.3))

    def tube(self, material, a, b, r0, r1=None, sides=16, smooth=True):
        a, b = Vector(a), Vector(b)
        m = Matrix.Translation((a + b) / 2) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        self.add(material, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r0, radius2=r0 if r1 is None else r1,
                                                            depth=(b - a).length, matrix=m), smooth=smooth and sides > 8)

    def lathe(self, material, at, profile, sides=40, axis=Z, smooth=True):
        """Spins (radius, height) points about an axis; closes back on itself, so profiles are rings or solids."""
        turn = Matrix.Translation(at) @ Vector(axis).to_track_quat("Z", "Y").to_matrix().to_4x4()

        def make(b):
            loops = [[b.verts.new(turn @ Vector((math.cos(2 * math.pi * i / sides) * max(r, 0.01), math.sin(2 * math.pi * i / sides) * max(r, 0.01), h)))
                      for i in range(sides)] for r, h in profile]
            for p, q in zip(loops, loops[1:] + loops[:1]):
                for i in range(sides):
                    j = (i + 1) % sides
                    b.faces.new((p[i], p[j], q[j], q[i]))
        self.add(material, make, smooth=smooth)

    def ring(self, material, at, r, thick, tall, axis=Z, sides=48):
        self.lathe(material, at, [(r - thick, -tall / 2), (r, -tall / 2), (r, tall / 2), (r - thick, tall / 2)], sides, axis, False)

    def loft(self, material, sections, sides=24, power=0.6):
        """Body through (x, half width, bottom z, top z) sections with rounded-box outlines."""
        def make(b):
            rings = []
            for x, w, z0, z1 in sections:
                ring = []
                for i in range(sides):
                    c, s = math.cos(2 * math.pi * i / sides), math.sin(2 * math.pi * i / sides)
                    ring.append(b.verts.new((x, w * math.copysign(abs(c) ** power, c), (z0 + z1) / 2 + (z1 - z0) / 2 * math.copysign(abs(s) ** power, s))))
                rings.append(ring)
            b.faces.new(list(reversed(rings[0])))
            b.faces.new(rings[-1])
            for p, q in zip(rings, rings[1:]):
                for i in range(sides):
                    j = (i + 1) % sides
                    b.faces.new((p[i], p[j], q[j], q[i]))
        self.add(material, make, smooth=True)

    def blob(self, material, at, r, seed, squash=0.85):
        """A clump of foliage: folded leaves scattered through a ball, facing roughly outwards."""
        for shade in range(2):
            rng = random.Random(seed * 2 + shade)

            def make(b):
                for _ in range(max(26, int(r * 1.5))):
                    d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0.15, 1))).normalized()
                    c = Vector(at) + Vector((d.x, d.y, d.z * squash)) * r * rng.uniform(0.45, 1.12)
                    n = (d + Vector((rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), rng.uniform(0, 0.8)))).normalized()
                    u = n.orthogonal().normalized()
                    u = (Matrix.Rotation(rng.uniform(0, 6.28), 3, n) @ u) * rng.uniform(9, 15)
                    w = n.cross(u) * 0.42
                    v = [b.verts.new(p) for p in (c - u, c + w + n * 2.5, c + u, c - w + n * 2.5)]
                    b.faces.new((v[0], v[1], v[2]))
                    b.faces.new((v[0], v[2], v[3]))
            self.add("LeafSun" if shade else "Leaf", make)

    def tree(self, at, height, seed):
        at, rng = Vector(at), random.Random(seed)
        top = at + Z * height * 0.55 + X * rng.uniform(-14, 14)
        self.tube("Bark", at, top, height * 0.028, height * 0.018, 8)
        for i in range(9):
            a = i * 2.4
            out = Vector((math.cos(a), math.sin(a), 0)) * height * rng.uniform(0.08, 0.23)
            c = top + out + Z * height * rng.uniform(0.0, 0.33)
            if i < 5:
                self.tube("Bark", at + (top - at) * rng.uniform(0.6, 0.95), c, height * 0.012, height * 0.006, 6)
            self.blob("Leaf", c, height * rng.uniform(0.11, 0.17), seed * 10 + i)


def build_all(BUILD, out, look, prefix, axes=None):
    """Builds, exports (<name>.fbx) and previews every entry of BUILD; HV_ONLY=a,b limits it."""
    os.makedirs(out, exist_ok=True)
    for name, build in BUILD.items():
        if name not in os.environ.get("HV_ONLY", name).split(","):
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.unit_settings.system = "METRIC"
        scene.unit_settings.scale_length = 0.01
        kit = Kit()
        build(kit)
        mesh = bpy.data.meshes.new(name)
        kit.bm.to_mesh(mesh)
        for slot in kit.slots:
            color, metal, rough, glow = look[slot]
            m = bpy.data.materials.new(prefix + slot)
            m.use_nodes = True
            shader = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            shader.inputs["Base Color"].default_value = (*color, 1)
            shader.inputs["Metallic"].default_value = metal
            shader.inputs["Roughness"].default_value = rough
            shader.inputs["Emission Color"].default_value = (*color, 1)
            shader.inputs["Emission Strength"].default_value = glow * 0.4
            mesh.materials.append(m)
        ob = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(ob)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(out, name + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_ALL", bake_anim=False, mesh_smooth_type="FACE", **(axes or {}))
        box = [Vector(c) for c in ob.bound_box]
        low, high = Vector(map(min, *box)), Vector(map(max, *box))
        print("HeroVerse: %s, %d triangles, %s to %s" % (name, sum(len(p.vertices) - 2 for p in mesh.polygons), tuple(map(round, low)), tuple(map(round, high))))

        # A quick look from the front corner.
        middle, size = (low + high) / 2, (high - low).length
        if name == "SM_Pylon":
            middle, size = Vector((0, 0, -300)), 900
        world = bpy.data.worlds.new("W")
        world.use_nodes = True
        next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.32, 0.38, 0.46, 1)
        scene.world = world
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sun.data.energy = 3
        sun.rotation_euler = (0.7, 0.35, 0.6)
        scene.collection.objects.link(sun)
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        cam.data.clip_end = 20000
        cam.location = middle + Vector((0.8, 0.95 if name != "SM_Station" else -0.95, 0.5)).normalized() * size * 1.25
        cam.rotation_euler = (middle - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(cam)
        scene.camera = cam
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 12
        scene.cycles.use_denoising = True
        scene.render.resolution_x, scene.render.resolution_y = 660, 440
        scene.render.filepath = os.path.join(out, "Preview_%s.png" % name)
        bpy.ops.render.render(write_still=True)
