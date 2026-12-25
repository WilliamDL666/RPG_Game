"""Photographs for the street kit's posters: small studio sets rendered in Cycles. All brands are invented.

  .\\Scripts\\test\\blender.ps1 blender_build_street_kit.py -- ads            (add names for some sets only: can bottle watch phones bike cans)
Then  python Scripts/make_street_textures.py ads  sets the type on them. Runs inside blender_build_street_kit.py and uses its names.
"""
RAW = os.path.join(OUT, "Photos")
os.makedirs(RAW, exist_ok=True)


def substance(name, color, rough=0.4, metal=0.0, glow=0.0, clear=0.0, coat=0.0, ior=1.45, picture=None, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for key, v in (("Base Color", (*color, 1)), ("Roughness", rough), ("Metallic", metal), ("Emission Color", (*color, 1)), ("Emission Strength", glow), ("Transmission Weight", clear), ("Coat Weight", coat), ("IOR", ior),
                   ("Subsurface Weight", sss)):
        s.inputs[key].default_value = v
    if picture:
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(picture)
        m.node_tree.links.new(t.outputs[0], s.inputs["Base Color"])
    return m


def solid_mesh(name, verts, faces, mat, smooth=True, uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set("use_smooth", [smooth] * len(faces))
    if uv:
        layer = me.uv_layers.new(name="UV")
        for p in me.polygons:
            for l in p.loop_indices:
                layer.data[l].uv = uv(me.vertices[me.loops[l].vertex_index].co, p)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def turned(name, profile, mat, at=(0, 0, 0), sides=128, rot=(0, 0, 0), wrap=None):
    v, f = [], []
    n = sides + 1 if wrap else sides
    for r, h in profile:
        v += [(r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), h) for i in range(n)]
    for j in range(len(profile) - 1):
        for i in range(sides):
            k = i + 1 if wrap else (i + 1) % sides
            f.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
    ob = solid_mesh(name, v, f, mat)
    if wrap:
        lo, hi = wrap
        layer = ob.data.uv_layers.new(name="UV")
        for p in ob.data.polygons:
            for l in p.loop_indices:
                i = ob.data.loops[l].vertex_index
                layer.data[l].uv = ((i % n) / sides, (v[i][2] - lo) / (hi - lo))
    ob.location, ob.rotation_euler = at, [math.radians(a) for a in rot]
    return ob


def block(name, size, mat, at=(0, 0, 0), rot=(0, 0, 0), bevel=0.2, segments=6):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at, rotation=[math.radians(a) for a in rot])
    ob = bpy.context.object
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b = ob.modifiers.new("b", "BEVEL")
    b.width, b.segments, b.harden_normals = bevel, segments, True
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat)
    return ob


def softbox(at, look_at, size, power, color=(1, 1, 1)):
    l = bpy.data.lights.new("L", "AREA")
    l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", size[0], size[1], power, color
    ob = bpy.data.objects.new("L", l)
    ob.location = at
    ob.rotation_euler = (Vector(look_at) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)


def backdrop(bottom, top, glow=0.0, y=60, size=400):
    """A wall with a gradient that curves into the floor."""
    m = bpy.data.materials.new("sweep")
    m.use_nodes = True
    t = m.node_tree
    s = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    co, sep, ramp = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeMapRange")
    n = t.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    rgba = [i for i in n.inputs if i.type == "RGBA"]
    rgba[0].default_value, rgba[1].default_value = (*bottom, 1), (*top, 1)
    t.links.new(co.outputs["Object"], sep.inputs[0])
    t.links.new(sep.outputs[2], ramp.inputs[0])
    ramp.inputs["From Max"].default_value = 60
    t.links.new(ramp.outputs[0], next(i for i in n.inputs if i.identifier == "Factor_Float"))
    out = next(o for o in n.outputs if o.type == "RGBA")
    t.links.new(out, s.inputs["Base Color"])
    t.links.new(out, s.inputs["Emission Color"])
    s.inputs["Emission Strength"].default_value = glow
    s.inputs["Roughness"].default_value = 0.35
    pts = [(-120, 0)] + [(y - 30 + 30 * math.sin(a), 30 - 30 * math.cos(a)) for a in [math.pi / 2 * i / 24 for i in range(25)]] + [(y, 260)]
    v = [(x, a, b) for a, b in pts for x in (-size, size)]
    solid_mesh("sweep", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(pts) - 1)], m)


def stage():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    light_scene(sc, None, True)
    sc.cycles.samples = 200
    sc.world.node_tree.nodes[0].inputs[0].default_value = (0.05, 0.05, 0.06, 1)
    return sc


def take(sc, name, at, look_at, lens, size, focus=None, stop=4.0):
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.lens, cam.data.clip_end = lens, 100000
    cam.location = at
    cam.rotation_euler = (Vector(look_at) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    if focus:
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance, cam.data.dof.aperture_fstop = (Vector(focus) - Vector(at)).length, stop
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = os.path.join(RAW, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("HV photograph", name)


CAN = [(0, 0.9), (2.0, 0.6), (2.35, 0.15), (2.5, 0), (2.6, 0.1), (3.2, 1.2), (3.3, 1.7), (3.3, 10.6), (3.2, 11.1), (2.75, 11.9), (2.72, 12.05), (2.78, 12.2), (2.66, 12.24), (2.55, 11.95), (2.3, 11.9), (0, 11.9)]


def can(at, turn=0, tilt=(0, 0), wet=900, label="can_label.png", seed=1):
    metal = substance("alu", (0.86, 0.86, 0.87), 0.22, 1.0)
    skin = substance("label", (1, 1, 1), 0.25, 0.85, coat=0.4, picture=os.path.join(OUT, "Photos", label))
    root = bpy.data.objects.new("can", None)
    bpy.context.scene.collection.objects.link(root)
    a = turned("ends", CAN, metal)
    b = turned("skin", [(3.215, 1.2), (3.31, 1.7), (3.31, 10.6), (3.215, 11.1)], skin, wrap=(1.2, 11.1))
    tab = block("tab", (0.9, 2.1, 0.09), metal, (0, 0.35, 12.02), bevel=0.04)
    parts = [a, b, tab]
    if wet:
        rng = random.Random(seed)
        v, f = [], []
        for _ in range(wet):
            r = 0.035 + 0.17 * rng.random() ** 3.2
            t, z = rng.uniform(0, 6.283), rng.uniform(1.3, 11.0)
            n, u, w = Vector((math.cos(t), math.sin(t), 0)), Vector((-math.sin(t), math.cos(t), 0)), Vector((0, 0, 1))
            c, base = n * 3.30 + w * z, len(v)
            for j in range(4):
                p = math.pi / 2 * j / 3.4
                for i in range(12):
                    q = 2 * math.pi * i / 12
                    v.append(tuple(c + (u * math.cos(q) + w * math.sin(q) * (1.15 if math.sin(q) > 0 else 1.0)) * r * math.cos(p) + n * r * 0.55 * math.sin(p)))
            for j in range(3):
                f += [(base + j * 12 + i, base + j * 12 + (i + 1) % 12, base + (j + 1) * 12 + (i + 1) % 12, base + (j + 1) * 12 + i) for i in range(12)]
            f.append(tuple(base + 36 + i for i in range(12)))
        parts.append(solid_mesh("dew", v, f, substance("water", (1, 1, 1), 0.0, clear=1.0, ior=1.33)))
    for p in parts:
        p.parent = root
    root.location = at
    root.rotation_euler = (math.radians(tilt[0]), math.radians(tilt[1]), math.radians(turn))
    return root


def ice(at, s, seed):
    rng = random.Random(seed)
    block("ice", (s, s * rng.uniform(0.8, 1.1), s * rng.uniform(0.75, 1.0)), substance("ice", (0.97, 0.99, 1), 0.03, clear=1.0, ior=1.31), at, [rng.uniform(0, 360) for _ in range(3)], s * 0.12, 4)


def set_can():
    sc = stage()
    backdrop((0.95, 0.16, 0.07), (1.0, 0.42, 0.10), 0.25)
    can((0, 0, 0), turn=-5, tilt=(0, 7), wet=1500)
    for i, (x, y, s) in enumerate(((-4.6, -2.4, 2.6), (4.7, -1.6, 2.4), (-3.0, -5.0, 1.8), (3.0, -5.2, 2.1), (6.6, 1.5, 2.8), (-6.8, 1.0, 2.9), (0.4, -5.6, 1.3))):
        ice((x, y, s * 0.45), s, i)
    softbox((-26, -22, 24), (0, 0, 6), (8, 34), 26000)
    softbox((24, -10, 18), (0, 0, 6), (5, 30), 15000, (1, 0.9, 0.8))
    softbox((0, 20, 34), (0, 0, 6), (26, 10), 9000)
    take(sc, "can", (0, -44, 9.5), (0, 0, 7.4), 60, (1024, 1536), (0, -3.2, 7), 5.6)


def set_cans():
    sc = stage()
    backdrop((0.02, 0.22, 0.30), (0.03, 0.42, 0.50), 0.2, 90)
    for i, (x, y, a) in enumerate(((0, 0, -4), (8.4, 2.5, 6), (-8.4, 2.5, -14), (17, 6, 14), (-17, 6, -20))):
        can((x, y, 0), turn=a, wet=1000, label=("can_label.png", "can_label2.png", "can_label3.png")[i % 3], seed=i)
    for i in range(26):
        g = random.Random(i)
        x = g.uniform(-30, 30)
        ice((x, g.uniform(-8, -3.5) + abs(x) * 0.1, 0.9), g.uniform(1.6, 2.8), i)
    softbox((-34, -26, 30), (0, 0, 6), (10, 40), 42000)
    softbox((36, -14, 24), (0, 0, 6), (8, 40), 26000)
    softbox((0, 24, 40), (0, 0, 6), (70, 12), 18000)
    take(sc, "cans", (-6, -72, 10), (-12.5, 0, 6.9), 50, (2048, 940), (0, -3.2, 7), 5.6)


def set_bottle():
    sc = stage()
    backdrop((0.012, 0.010, 0.016), (0.05, 0.022, 0.030), 0.02)
    glass = substance("glass", (1, 1, 1), 0.0, clear=1.0, ior=1.47)
    block("body", (7.4, 3.0, 9.2), glass, (0, 0, 4.7), (0, 0, 16), 0.5, 8)
    block("juice", (6.1, 1.9, 7.0), substance("juice", (1.0, 0.40, 0.08), 0.0, clear=1.0, ior=1.36), (0, 0, 4.3), (0, 0, 16), 0.35, 6)
    gold = substance("gold", (0.95, 0.62, 0.28), 0.18, 1.0)
    turned("neck", [(1.25, 9.2), (1.25, 10.1), (1.1, 10.15), (0, 10.15)], gold)
    block("cap", (3.0, 3.0, 3.4), substance("cap", (0.012, 0.012, 0.014), 0.12, coat=1.0), (0, 0, 11.9), (0, 0, 16), 0.25)
    floor = substance("floor", (0.01, 0.01, 0.012), 0.06, coat=0.5)
    block("floor", (90, 60, 0.2), floor, (0, 0, -0.1), bevel=0.01)
    c, s = math.cos(math.radians(16)), math.sin(math.radians(16))
    block("plate", (3.6, 0.05, 1.7), gold, (1.53 * s, -1.53 * c, 4.4), (0, 0, 16), 0.02)
    softbox((-20, 9, 13), (0, 0, 6), (3, 30), 9000, (1, 0.62, 0.36))
    softbox((21, 5, 13), (0, 0, 6), (3, 30), 7000, (0.75, 0.6, 1))
    softbox((-6, -22, 26), (0, 0, 6), (16, 5), 2400)
    softbox((2, 26, 6), (0, 0, 5), (12, 12), 7500, (1, 0.5, 0.22))
    take(sc, "bottle", (0, -46, 7.6), (0, 0, 7.2), 60, (1024, 1536), (0, -1.5, 5), 4)


def set_watch():
    sc = stage()
    backdrop((0.62, 0.55, 0.47), (0.90, 0.84, 0.76), 0.30, 70)
    steel, dark = substance("steel", (0.75, 0.76, 0.78), 0.20, 1.0), substance("dial", (0.006, 0.035, 0.095), 0.34, 0.35)
    white, amber = substance("lume", (0.92, 0.95, 0.92), 0.4, 0, 0.3), substance("hand", (1.0, 0.36, 0.06), 0.4, 0, 0.2)
    root = bpy.data.objects.new("watch", None)
    sc.collection.objects.link(root)
    parts = [turned("case", [(0, -0.6), (1.75, -0.6), (2.02, -0.4), (2.1, 0), (2.1, 0.28), (2.0, 0.36), (1.98, 0.50), (1.78, 0.62), (1.72, 0.62), (1.70, 0.30), (0, 0.30)], steel),
             turned("dial", [(1.70, 0.31), (1.62, 0.36), (0, 0.36)], dark)]
    for i in range(60):
        a = math.radians(6 * i)
        big = i % 5 == 0
        parts.append(block("mark", (0.11 if big else 0.025, 0.36 if big else 0.10, 0.05), white, (1.40 * math.sin(a) if big else 1.54 * math.sin(a), 1.40 * math.cos(a) if big else 1.54 * math.cos(a), 0.39), (0, 0, -6 * i), 0.01, 2))
    for l, w, a, m, h in ((0.95, 0.15, 305, white, 0.43), (1.40, 0.11, 62, white, 0.47), (1.52, 0.03, 200, amber, 0.51)):
        t = math.radians(a)
        parts.append(block("hand", (w, l + 0.25, 0.03), m, ((l - 0.25) / 2 * math.sin(t), (l - 0.25) / 2 * math.cos(t), h), (0, 0, -a), 0.012, 2))
    parts.append(turned("hub", [(0.13, 0.36), (0.13, 0.55), (0, 0.56)], steel))
    parts.append(turned("crown", [(0, 0), (0.30, 0), (0.33, 0.05), (0.33, 0.35), (0.28, 0.42), (0, 0.42)], steel, (2.05, 0, 0.02), rot=(0, 90, 0)))
    leather, thread = substance("leather", (0.17, 0.065, 0.028), 0.42, coat=0.15), substance("thread", (0.75, 0.62, 0.45), 0.8)
    for s in (1, -1):
        for x in (1.12, -1.12):
            parts.append(block("lug", (0.42, 1.0, 0.42), steel, (x, s * 2.05, -0.12), (s * -18, 0, 0), 0.12, 4))
        n, v, f = 30, [], []
        for i in range(n + 1):   # strap falling away from the case in an arc
            t = i / n
            a = 1.9 * t
            y, z = 1.9 + 4.6 * math.sin(a) * 0.82, -0.05 - 4.6 * (1 - math.cos(a)) * 0.9
            ny, nz = math.sin(a), math.cos(a)
            w, th = 0.98 - 0.12 * t, 0.20 - 0.05 * t
            for x, k in ((-w, 1), (-w * 0.93, 1.25), (w * 0.93, 1.25), (w, 1), (w, -0.2), (-w, -0.2)):
                v.append((x, s * (y + ny * th * k), z + nz * th * k))
        for i in range(n):
            for j in range(6):
                q = (i * 6 + j, i * 6 + (j + 1) % 6, (i + 1) * 6 + (j + 1) % 6, (i + 1) * 6 + j)
                f.append(q if s > 0 else q[::-1])
            if i % 2 and i < n - 2:
                for x in (-0.82, 0.82):
                    a = 1.9 * i / n
                    y, z = 1.9 + 4.6 * math.sin(a) * 0.82, -0.05 - 4.6 * (1 - math.cos(a)) * 0.9
                    parts.append(block("stitch", (0.04, 0.15, 0.04), thread, (x, s * (y + math.sin(a) * 0.235), z + math.cos(a) * 0.235), (-s * math.degrees(a), 0, 0), 0.015, 2))
        parts.append(solid_mesh("strap", v, f, leather))
    for p in parts:
        p.parent = root
    root.rotation_euler = (math.radians(64), math.radians(-9), math.radians(-24))
    root.location = (0, 0, 8.0)
    softbox((-14, -10, 20), (0, 0, 7), (10, 10), 8200)
    softbox((16, -6, 10), (0, 0, 7), (3, 16), 3600)
    softbox((0, 8, 20), (0, 0, 7), (20, 4), 3000)
    take(sc, "watch", (0, -26, 8.6), (0, 0, 7.4), 70, (1024, 1536), (0, -1, 7.4), 5.6)


def set_phones():
    sc = stage()
    backdrop((0.10, 0.05, 0.24), (0.55, 0.16, 0.42), 0.25)
    shell, pad, chrome = substance("shell", (0.90, 0.88, 0.84), 0.28, coat=0.5), substance("pad", (0.10, 0.085, 0.09), 0.7), substance("chrome", (0.85, 0.72, 0.60), 0.16, 1.0)
    root = bpy.data.objects.new("phones", None)
    sc.collection.objects.link(root)
    n, v, f = 60, [], []
    band = lambda a: Vector((8.0 * math.sin(a), 0, 9.6 * math.cos(a) + 1.0))
    for i in range(n + 1):
        a = math.radians(-96 + 192 * i / n)
        c, up = band(a), Vector((math.sin(a), 0, math.cos(a)))
        thick, wide = 0.42 + 0.25 * math.cos(a), 1.5 + 0.5 * math.cos(a)
        for j in range(16):
            t = 2 * math.pi * j / 16
            v.append(tuple(c + up * thick * math.sin(t) + Y * wide * math.copysign(abs(math.cos(t)) ** 0.7, math.cos(t))))
    for i in range(n):
        f += [(i * 16 + j, (i + 1) * 16 + j, (i + 1) * 16 + (j + 1) % 16, i * 16 + (j + 1) % 16) for j in range(16)]
    parts = [solid_mesh("band", v, f, shell)]
    for s in (1, -1):
        r = (0, s * 90, 0)
        parts.append(turned("cup", [(0, 2.3), (2.6, 2.25), (3.5, 1.9), (3.95, 1.1), (4.0, 0.2), (3.7, -0.5), (0, -0.5)], shell, (s * 7.6, 0, 0), rot=r))
        parts.append(turned("ring", [(2.65, 2.24), (2.75, 2.36), (2.9, 2.34), (2.95, 2.12)], chrome, (s * 7.6, 0, 0), rot=r))
        cushion = [(2.0 + 1.0 + 1.05 * math.cos(math.radians(a)), -1.0 - 1.0 * math.sin(math.radians(a))) for a in range(-90, 271, 15)]
        parts.append(turned("cushion", cushion, pad, (s * 7.6, 0, 0), rot=r))
        parts.append(turned("mesh", [(2.4, -0.7), (0, -0.7)], pad, (s * 7.6, 0, 0), rot=r))
        parts.append(block("arm", (0.7, 1.1, 5.6), chrome, (s * 8.1, 0, 3.0), (0, 0, 0), 0.3))
    for p in parts:
        p.parent = root
    root.rotation_euler = (math.radians(-10), math.radians(10), math.radians(38))
    root.location = (0, 0, 9.5)
    softbox((-28, -20, 28), (0, 0, 9), (12, 30), 26000, (1, 0.85, 0.8))
    softbox((28, -6, 14), (0, 0, 9), (6, 32), 20000, (0.65, 0.6, 1))
    softbox((0, 26, 34), (0, 0, 9), (40, 10), 20000, (1, 0.5, 0.7))
    take(sc, "phones", (0, -58, 13), (0, 0, 10.6), 62, (1024, 1536), (2, -5, 9), 5.6)


def set_bike():
    sc = stage()
    k = Kit(3)
    bike(k, 14, 3, True)
    k.shade = [[1.0] * len(f[1]) for f in k.faces]
    me = k.mesh("bike")
    ob = bpy.data.objects.new("bike", me)
    sc.collection.objects.link(ob)
    preview_materials(me, k.slots, 1.0)
    ob.rotation_euler = (0, 0, math.radians(-24))
    road = substance("road", (0.030, 0.030, 0.034), 0.20)
    block("road", (60000, 60000, 1), road, (0, 0, -0.5), bevel=0.01, segments=1)
    g = random.Random(8)
    dark, lit = substance("tower", (0.02, 0.022, 0.035), 0.4), [substance("w%d" % i, c, 0.5, 0, p) for i, (c, p) in enumerate((((1.0, 0.70, 0.38), 6), ((1.0, 0.85, 0.62), 4), ((0.6, 0.8, 1.0), 4)))]
    for i in range(46):
        x, y = g.uniform(-5200, 5200), g.uniform(2600, 6200)
        w, h = g.uniform(260, 620), g.uniform(700, 2500) * (1.35 - abs(x) / 9000)
        block("t", (w, w, h), dark, (x, y, h / 2), bevel=1, segments=1)
        quads, vs = {0: [], 1: [], 2: []}, []
        for _ in range(int(h / 26)):
            a, b = g.uniform(-w / 2 + 15, w / 2 - 45), g.uniform(30, h - 40)
            n = len(vs)
            vs += [(x + a, y - w / 2 - 2, b), (x + a + 24, y - w / 2 - 2, b), (x + a + 24, y - w / 2 - 2, b + 17), (x + a, y - w / 2 - 2, b + 17)]
            quads[g.choice((0, 0, 1, 2))].append((n, n + 1, n + 2, n + 3))
        for j, q in quads.items():
            if q:
                solid_mesh("win", vs, q, lit[j], False)
    for i in range(60):   # street lights out of focus
        x, y = g.uniform(-2600, 2600), g.uniform(700, 3000)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=7, location=(x, y, g.uniform(60, 420)))
        bpy.context.object.data.materials.append(substance("dot%d" % i, g.choice(((1, 0.55, 0.2), (1, 0.75, 0.5), (1, 0.12, 0.06), (0.35, 0.75, 1))), 0.5, 0, 60))
    world = sc.world.node_tree
    back = next(n for n in world.nodes if n.type == "BACKGROUND")
    co, sep, ramp = world.nodes.new("ShaderNodeTexCoord"), world.nodes.new("ShaderNodeSeparateXYZ"), world.nodes.new("ShaderNodeValToRGB")
    world.links.new(co.outputs["Generated"], sep.inputs[0])
    world.links.new(sep.outputs[2], ramp.inputs[0])
    world.links.new(ramp.outputs[0], back.inputs[0])
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.0, (1.0, 0.36, 0.12, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.55, (0.03, 0.05, 0.16, 1)
    e = ramp.color_ramp.elements.new(0.16)
    e.color = (0.55, 0.16, 0.24, 1)
    softbox((-190, -300, 260), (0, 0, 50), (120, 240), 9000000, (1, 0.92, 0.82))
    softbox((320, 160, 160), (0, 0, 50), (60, 260), 6500000, (1, 0.45, 0.18))
    softbox((-300, 210, 200), (0, 0, 50), (60, 260), 3500000, (0.5, 0.6, 1))
    take(sc, "bike", (-60, -640, 60), (-92, 0, 72), 55, (2048, 940), (0, 0, 50), 0.010)


def scatter(name, count, make, mat):
    """One mesh out of many small copies; make(i) gives (verts, faces)."""
    v, f = [], []
    for i in range(count):
        a, b = make(i)
        n = len(v)
        v += [tuple(p) for p in a]
        f += [tuple(n + j for j in q) for q in b]
    return solid_mesh(name, v, f, mat)


def ellipsoid(at, size, rot, rings=5, sides=7, rough=0.0, g=None, square=0):
    v, f = [], []
    for j in range(rings + 1):
        t = math.pi * j / rings
        for i in range(sides):
            a = 2 * math.pi * i / sides
            k = 1 + (g.uniform(-rough, rough) if g else 0)
            q = Vector((math.cos(t), math.sin(t) * math.cos(a), math.sin(t) * math.sin(a)))
            if square:   # towards a brick: cut meat, not beans
                q = q / (sum(abs(c) ** square for c in q) ** (1 / square))
            v.append(Vector(at) + rot @ Vector((size[0] * q.x * k, size[1] * q.y * k, size[2] * q.z * k)))
    for j in range(rings):
        f += [(j * sides + i, j * sides + (i + 1) % sides, (j + 1) * sides + (i + 1) % sides, (j + 1) * sides + i) for i in range(sides)]
    return v, f


def any_turn(g, flat=False):
    from mathutils import Euler
    return Euler((g.uniform(-0.5, 0.5) if flat else g.uniform(0, 6.3), g.uniform(-0.5, 0.5) if flat else g.uniform(0, 6.3), g.uniform(0, 6.3))).to_matrix()


def set_dish(n=0):
    """Platter over rice in a foil tray, seen from the front and above."""
    sc = stage()
    g = random.Random(20 + n)
    block("table", (200, 200, 1), substance("table", ((0.10, 0.045, 0.025), (0.055, 0.05, 0.05), (0.16, 0.12, 0.08))[n], 0.35, coat=0.2), (0, 0, -0.55), bevel=0.01)
    foil = substance("foil", (0.80, 0.80, 0.82), 0.24, 1.0)
    out, w, l = [], 10.5, 7.6
    for (x, y, z) in ((0.86, 0.84, 0.0), (1.0, 1.0, 3.4), (1.07, 1.09, 3.55), (1.08, 1.10, 3.3)):
        ring = rounded_rect(2 * w * x, 2 * l * y, 2.6, 8)
        out.append([(a, b, z + (0.05 * math.sin(i * 2.1) if z > 3 else 0)) for i, (a, b) in enumerate(ring)])
    m = len(out[0])
    v = [p for r in out for p in r]
    f = [(j * m + i, j * m + (i + 1) % m, (j + 1) * m + (i + 1) % m, (j + 1) * m + i) for j in range(3) for i in range(m)]
    solid_mesh("tray", v, f, foil)
    block("bed", (17.6, 12.4, 2.0), substance("bed", (0.80, 0.56, 0.16), 0.6), (0, 0, 1.0), bevel=0.8)
    hill = lambda x, y: 2.3 + 1.1 * max(0, 1 - (x / 10) ** 2 - (y / 7.4) ** 2)
    for j, c in enumerate((((0.90, 0.60, 0.13), (0.95, 0.74, 0.28)), ((0.88, 0.52, 0.09), (0.93, 0.70, 0.30)), ((0.92, 0.84, 0.62), (0.86, 0.62, 0.20)))[n]):
        def grain(i):
            x, y = g.uniform(-9.4, 9.4), g.uniform(-6.7, 6.7)
            return ellipsoid((x, y, hill(x, y) + g.uniform(-0.5, 0.15)), (0.42, 0.105, 0.105), any_turn(g, True))
        scatter("rice", 3000, grain, substance("rice", c, 0.45, sss=0.15))
    if n < 2:   # roasted meat
        for j, c in enumerate(((0.42, 0.16, 0.045), (0.26, 0.085, 0.022), (0.55, 0.26, 0.08)) if n == 0 else ((0.20, 0.075, 0.032), (0.30, 0.12, 0.05), (0.13, 0.05, 0.025))):
            def chunk(i):
                x, y = g.gauss(-3.0, 2.9), g.gauss(0, 3.0)
                x, y = max(-8.8, min(3.6, x)), max(-6, min(6, y))
                return ellipsoid((x, y, hill(x, y) + g.uniform(0.1, 1.5)), (g.uniform(0.55, 1.05), g.uniform(0.40, 0.72), g.uniform(0.22, 0.38)), any_turn(g, True), 8, 12, 0.13, g, 4.5)
            scatter("meat", 58, chunk, substance("meat", c, 0.52, coat=0.10))
    else:       # falafel
        for i in range(9):
            x, y = -7.0 + 3.1 * (i % 3) + g.uniform(-0.3, 0.3), -3.6 + 3.4 * (i // 3) + g.uniform(-0.3, 0.3)
            scatter("ball", 1, lambda _: ellipsoid((x, y, hill(x, y) + 0.8), (1.45, 1.45, 1.25), any_turn(g), 26, 34, 0.035, g), substance("crust%d" % i, (0.22 * g.uniform(0.8, 1.2), 0.095, 0.03), 0.7))
    for c in ((0.16, 0.42, 0.05), (0.34, 0.60, 0.12), (0.62, 0.76, 0.34)):
        def shred(i):
            x, y, a, r = g.gauss(6.4, 1.2), g.gauss(1.8, 2.3), g.uniform(0, 6.3), g.uniform(0.9, 2.0)
            z = hill(x, y) + g.uniform(0.0, 1.3)
            u, up, vv, ff = Vector((math.cos(a), math.sin(a), g.uniform(-0.3, 0.3))), g.uniform(0.2, 0.7), [], []
            side = u.cross(Z).normalized() * g.uniform(0.10, 0.22)
            for k in range(7):
                t = k / 6
                p = Vector((x, y, z)) + u * r * (t - 0.5) + Z * up * math.sin(math.pi * t)
                vv += [p - side + Z * 0.05, p + side]
            return vv, [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(6)]
        scatter("salad", 90, shred, substance("salad", c, 0.35, sss=0.1))
    for i in range(6):
        x, y = 5.4 + 1.3 * (i % 3) + g.uniform(-0.3, 0.3), -4.6 + 1.5 * (i // 3) + g.uniform(-0.3, 0.3)
        tilt = (g.uniform(-22, 22), g.uniform(-22, 22), 0)
        turned("tomato", [(1.05, 0), (1.12, 0.12), (1.05, 0.26)], substance("skin", (0.62, 0.02, 0.012), 0.2, coat=0.6), (x, y, hill(x, y) + 0.7), 40, tilt)
        turned("flesh", [(1.06, 0.255), (0.75, 0.24), (0.7, 0.20), (0.3, 0.20), (0.2, 0.25), (0, 0.25)], substance("flesh", (0.80, 0.10, 0.05), 0.22, coat=0.5), (x, y, hill(x, y) + 0.7), 40, tilt)
    for c, r, seed, wide in (((0.95, 0.93, 0.87), 0.17, 1, 4.6), ((0.60, 0.03, 0.012), 0.09, 5, 3.4)):   # white sauce, hot sauce
        pts = []
        for i in range(90):
            t = i / 89
            x = -8.2 + 11.6 * t
            y = wide * math.sin(t * 27 + seed) * (0.85 + 0.15 * math.sin(t * 11))
            pts.append((x, y, hill(x, y) + (1.55 if n < 2 else 1.75) + 0.2 * math.sin(i * 1.3)))
        cu = bpy.data.curves.new("sauce", "CURVE")
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", r, 6
        sp = cu.splines.new("NURBS")
        sp.points.add(len(pts) - 1)
        for p, q in zip(sp.points, pts):
            p.co = (*q, 1)
            p.radius = g.uniform(0.7, 1.35)
        cu.materials.append(substance("sauce", c, 0.22, coat=0.4, sss=0.05))
        sc.collection.objects.link(bpy.data.objects.new("sauce", cu))
    softbox((-24, 26, 30), (0, 0, 2), (20, 20), 26000, (1, 0.95, 0.88))
    softbox((26, -10, 24), (0, 0, 2), (16, 20), 9000, (1, 0.88, 0.76))
    take(sc, "dish%d" % n, (0, -21, 30), (0, -0.3, 1.2), 50, (1000, 760), (0, -2, 3.5), 5.6)


SETS = {"dish0": lambda: set_dish(0), "dish1": lambda: set_dish(1), "dish2": lambda: set_dish(2), "can": set_can, "cans": set_cans, "bottle": set_bottle, "watch": set_watch, "phones": set_phones, "bike": set_bike}
for w in [w for w in words if w in SETS] or list(SETS):
    SETS[w]()
