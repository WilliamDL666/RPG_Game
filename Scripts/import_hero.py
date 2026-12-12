"""Imports a rigged hero FBX (Mixamo skeleton, e.g. from Tripo) and retargets the mannequin animations onto it.

Set HERO_NAME (e.g. SpiderMan, IronMan). Expects E:/RPG/SourceArt/<HERO_NAME>/<HERO_NAME>_Fixed.fbx, made by
blender_fix_rig.py from the raw export, with the raw export's .fbm texture folder next to it.

Produces, in /Game/Characters/<HERO_NAME>:
  SKM_<HERO_NAME> (+ skeleton, physics asset), M_<HERO_NAME> and its textures
  IK_Mannequin, IK_<HERO_NAME>, RTG_Mannequin_To_<HERO_NAME>
  ABP_Unarmed_<HERO_NAME> and retargeted copies of the animations it uses

Retargeter setup needs Slate, so run it in the full editor (it closes when the script returns):
  set HERO_NAME=IronMan
  UnrealEditor.exe E:/RPG/HeroVerse.uproject -ExecutePythonScript="E:/RPG/Scripts/import_hero.py"
"""
import glob
import os

import unreal

HERO = os.environ["HERO_NAME"]
SOURCE_DIR = "E:/RPG/SourceArt/" + HERO
FOLDER = "/Game/Characters/" + HERO
SUFFIX = "_" + HERO

MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
ANIM_ASSETS = [
    "/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed",
    "/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle",
    "/Game/Characters/Mannequins/Anims/Unarmed/Jog/MF_Unarmed_Jog_Fwd",
    "/Game/Characters/Mannequins/Anims/Unarmed/Jump/MM_Fall_Loop",
]

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


def clean():
    # Start from scratch: earlier runs may have left copies in /Game or in the folder.
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    for data in registry.get_assets_by_path("/Game", recursive=False):
        if str(data.asset_name).endswith(SUFFIX):
            eal.delete_asset(str(data.package_name))
    if eal.does_directory_exist(FOLDER):
        eal.delete_directory(FOLDER)


def import_texture(path, name, srgb=True, normal=False):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path)
    task.set_editor_property("destination_path", FOLDER)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    asset_tools.import_asset_tasks([task])
    texture = unreal.load_asset(FOLDER + "/" + name)
    if normal:
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    texture.set_editor_property("srgb", srgb and not normal)
    eal.save_loaded_asset(texture)
    return texture


def import_texture_material(mesh):
    # Tripo names its maps tripo_rgb_*, tripo_normal_*, *_metallic, *_roughness.
    fbm = sorted(glob.glob(os.path.join(SOURCE_DIR, "*.fbm")))[0]
    maps = {}
    for path in glob.glob(os.path.join(fbm, "*.*")):
        lower = os.path.basename(path).lower()
        for key, words in (("rgb", ("rgb", "basecolor")), ("normal", ("normal",)), ("metallic", ("metallic",)), ("roughness", ("roughness",))):
            if any(word in lower for word in words):
                maps[key] = path
    log("texture maps: %s" % sorted(maps))

    mel = unreal.MaterialEditingLibrary
    material = asset_tools.create_asset("M_" + HERO, FOLDER, unreal.Material, unreal.MaterialFactoryNew())

    def sample(key, name, y, srgb=True, normal=False):
        node = mel.create_material_expression(material, unreal.MaterialExpressionTextureSample, -500, y)
        node.set_editor_property("texture", import_texture(maps[key], name, srgb, normal))
        if normal:
            node.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        elif not srgb:
            node.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        return node

    base = sample("rgb", "T_%s_D" % HERO, 0)
    mel.connect_material_property(base, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    if "normal" in maps:
        normal = sample("normal", "T_%s_N" % HERO, 250, normal=True)
        mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
    if "metallic" in maps:
        metallic = sample("metallic", "T_%s_M" % HERO, 500, srgb=False)
        mel.connect_material_property(metallic, "R", unreal.MaterialProperty.MP_METALLIC)
    if "metallic" not in maps:
        # No metal map (colour-only export): treat the whole hull as painted metal.
        metal = mel.create_material_expression(material, unreal.MaterialExpressionConstant, -500, 500)
        metal.set_editor_property("r", 0.6)
        mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    if "roughness" in maps:
        roughness = sample("roughness", "T_%s_R" % HERO, 750, srgb=False)
        mel.connect_material_property(roughness, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        constant = mel.create_material_expression(material, unreal.MaterialExpressionConstant, -500, 750)
        constant.set_editor_property("r", 0.45)
        mel.connect_material_property(constant, "", unreal.MaterialProperty.MP_ROUGHNESS)
    # Models made of open shells (split mech parts) would be see-through from behind.
    material.set_editor_property("two_sided", True)
    material.set_editor_property("used_with_skeletal_mesh", True)
    mel.recompile_material(material)
    eal.save_loaded_asset(material)

    # A slot called "Frame" is the dark inner frame blender_fix_rig.py adds under rigid parts.
    frame = None
    if any("frame" in str(old.get_editor_property("material_slot_name")).lower() for old in mesh.get_editor_property("materials")):
        frame = asset_tools.create_asset("M_%s_Frame" % HERO, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        frame.set_editor_property("two_sided", True)
        frame.set_editor_property("used_with_skeletal_mesh", True)
        for prop, value in ((unreal.MaterialProperty.MP_METALLIC, 0.85), (unreal.MaterialProperty.MP_ROUGHNESS, 0.5)):
            node = mel.create_material_expression(frame, unreal.MaterialExpressionConstant, -400, 200 if prop == unreal.MaterialProperty.MP_METALLIC else 350)
            node.set_editor_property("r", value)
            mel.connect_material_property(node, "", prop)
        color = mel.create_material_expression(frame, unreal.MaterialExpressionConstant3Vector, -400, 0)
        color.set_editor_property("constant", unreal.LinearColor(0.03, 0.035, 0.045, 1.0))
        mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.recompile_material(frame)
        eal.save_loaded_asset(frame)

    # Array elements come back as copies, so build fresh slot structs and write the whole array back.
    slots = []
    for old in mesh.get_editor_property("materials"):
        slot = unreal.SkeletalMaterial()
        is_frame = frame and "frame" in str(old.get_editor_property("material_slot_name")).lower()
        slot.set_editor_property("material_interface", frame if is_frame else material)
        slot.set_editor_property("material_slot_name", old.get_editor_property("material_slot_name"))
        slots.append(slot)
    mesh.set_editor_property("materials", slots)
    eal.save_loaded_asset(mesh)
    assigned = [s.get_editor_property("material_interface") for s in mesh.get_editor_property("materials")]
    log("material slots now: %s" % [m.get_name() if m else None for m in assigned])

    # Drop the material and textures the FBX importer made; M_<HERO> replaces them.
    for path in eal.list_assets(FOLDER, recursive=False):
        if "tripo" in path.lower():
            eal.delete_asset(path.split(".")[0])


def import_mesh():
    # Cleaned by Scripts/blender_fix_rig.py (bakes the armature scale, 1.8 m tall).
    fbx = os.path.join(SOURCE_DIR, HERO + "_Fixed.fbx")
    # The legacy FBX importer honours FbxImportUI; make sure Interchange doesn't take over.
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("import_materials", True)
    ui.set_editor_property("import_textures", True)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("create_physics_asset", True)

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", fbx)
    task.set_editor_property("destination_path", FOLDER)
    task.set_editor_property("destination_name", "SKM_" + HERO)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    task.set_editor_property("options", ui)
    asset_tools.import_asset_tasks([task])

    paths = task.get_editor_property("imported_object_paths")
    log("imported: %s" % list(paths))
    mesh = None
    for p in paths:
        obj = unreal.load_asset(p)
        if isinstance(obj, unreal.SkeletalMesh):
            mesh = obj
    if mesh is None:
        raise RuntimeError("No skeletal mesh was imported")
    extent = mesh.get_bounds().box_extent
    modifier = unreal.SkeletonModifier()
    modifier.set_skeletal_mesh(mesh)
    hips = modifier.get_bone_transform("Hips", False)
    log("mesh height = %.1f cm, Hips scale = %.2f" % (extent.z * 2.0, hips.scale3d.x))
    return mesh


def make_ik_rig(name, mesh):
    path = FOLDER + "/" + name
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    rig = asset_tools.create_asset(name, FOLDER, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    ctrl = unreal.IKRigController.get_controller(rig)
    ctrl.set_skeletal_mesh(mesh)
    ctrl.apply_auto_generated_retarget_definition()
    log("%s chains: %s" % (name, [c.chain_name for c in ctrl.get_retarget_chains()]))
    eal.save_loaded_asset(rig)
    return rig


def make_retargeter(source_rig, target_rig):
    name = "RTG_Mannequin_To_" + HERO
    path = FOLDER + "/" + name
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    rtg = asset_tools.create_asset(name, FOLDER, unreal.IKRetargeter, unreal.IKRetargetFactory())
    ctrl = unreal.IKRetargeterController.get_controller(rtg)
    ctrl.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, source_rig)
    ctrl.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, target_rig)
    if hasattr(ctrl, "add_default_ops"):
        ctrl.add_default_ops()
    ctrl.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    # Mixamo rigs bind in a T-pose and the mannequin in an A-pose: line the target pose up with the source.
    ctrl.auto_align_all_bones(unreal.RetargetSourceOrTarget.TARGET)
    eal.save_loaded_asset(rtg)
    return rtg


def retarget_animations(rtg, source_mesh, target_mesh):
    assets = [unreal.AssetRegistryHelpers.get_asset_registry().get_asset_by_object_path(p + "." + p.split("/")[-1]) for p in ANIM_ASSETS]
    results = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
        assets, source_mesh, target_mesh, rtg, "", "", "", SUFFIX, True)
    log("retargeted: %s" % [str(a.package_name) for a in results])
    # The batch op drops the copies in /Game. Save them there first, then move them all in one
    # rename call so every cross-reference (anim blueprint -> blend space -> sequences) follows along.
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    copies = [d for d in registry.get_assets_by_path("/Game", recursive=False) if str(d.asset_name).endswith(SUFFIX)]
    for data in copies:
        eal.save_asset(str(data.package_name), only_if_is_dirty=False)
    renames = []
    for data in copies:
        name = str(data.asset_name)
        target = FOLDER if name.startswith("ABP_") else FOLDER + "/Anims"
        renames.append(unreal.AssetRenameData(data.get_asset(), target, name))
    log("moving %d assets: %s" % (len(renames), asset_tools.rename_assets(renames)))

    redirectors = [d.get_asset() for d in registry.get_assets_by_path("/Game", recursive=False)
                   if str(d.asset_class_path.asset_name) == "ObjectRedirector"]
    if redirectors:
        asset_tools.fixup_referencers(redirectors, False)
        log("fixed up %d redirectors" % len(redirectors))
    eal.save_directory(FOLDER, only_if_is_dirty=False)

    # Extra clips (HV_EXTRA_ANIMS, comma-separated asset paths), one at a time: some martial-arts clips make the
    # batch raise on a curve warning even though the copy is written.
    for path in [x for x in os.environ.get("HV_EXTRA_ANIMS", "").split(",") if x]:
        data = registry.get_asset_by_object_path(path + "." + path.split("/")[-1])
        try:
            unreal.IKRetargetBatchOperation.duplicate_and_retarget([data], source_mesh, target_mesh, rtg, "", "", "", SUFFIX, True)
        except Exception as error:
            log("extra clip %s raised: %s" % (path, error))
    extras = [d for d in registry.get_assets_by_path("/Game", recursive=False) if str(d.asset_name).endswith(SUFFIX)]
    for data in extras:
        eal.save_asset(str(data.package_name), only_if_is_dirty=False)
    if extras:
        asset_tools.rename_assets([unreal.AssetRenameData(d.get_asset(), FOLDER + "/Anims", str(d.asset_name)) for d in extras])
        leftovers = [d.get_asset() for d in registry.get_assets_by_path("/Game", recursive=False)
                     if str(d.asset_class_path.asset_name) == "ObjectRedirector"]
        if leftovers:
            asset_tools.fixup_referencers(leftovers, False)
        eal.save_directory(FOLDER, only_if_is_dirty=False)
        log("extra clips: %s" % [str(d.asset_name) for d in extras])

    blend_space = unreal.load_asset(FOLDER + "/Anims/BS_Idle_Walk_Run" + SUFFIX)
    missing = [i for i, s in enumerate(blend_space.get_editor_property("sample_data")) if not s.get_editor_property("animation")]
    log("blend space samples missing animation: %s" % missing)
    abp = FOLDER + "/ABP_Unarmed" + SUFFIX
    log("anim blueprint present: %s" % eal.does_asset_exist(abp))


def main():
    clean()
    hero_mesh = import_mesh()
    import_texture_material(hero_mesh)
    manny = unreal.load_asset(MANNY)
    source_rig = make_ik_rig("IK_Mannequin", manny)
    target_rig = make_ik_rig("IK_" + HERO, hero_mesh)
    retargeter = make_retargeter(source_rig, target_rig)
    retarget_animations(retargeter, manny, hero_mesh)
    log("bones: %s" % [str(hero_mesh.skeleton.get_reference_pose().get_bone_names()[i]) for i in range(0, 12)])
    log(HERO + " import done")


# -ExecutePythonScript closes the editor by itself once the script returns.
main()
