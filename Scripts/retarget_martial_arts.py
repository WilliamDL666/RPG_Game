"""Retargets the chosen MartialArtsFightGame animations (UE4 mannequin) onto the UE5 mannequin.

Run in the full editor (retargeter setup needs Slate; the editor closes when this returns):
  UnrealEditor.exe E:/RPG/HeroVerse.uproject -ExecutePythonScript="E:/RPG/Scripts/retarget_martial_arts.py"

Output: /Game/MartialArtsFightGame/UE5/<Anim>_UE5, used by the heroes' combos and the enemies' reactions.
"""
import unreal

SRC = "/Game/MartialArtsFightGame/Anims"
OUT = "/Game/MartialArtsFightGame/UE5"
WORK = "/Game/MartialArtsFightGame/Retarget"
SUFFIX = "_UE5"
ANIMS = [
    # Spider-Man: kicks and an aerial finisher
    "Volume2/attacks_kick1", "Volume2/attacks_kick2", "Volume2/attacks_Jump_kick01", "Volume1/Volume1_MT_airspinkick",
    # Iron Man: punches
    "Volume2/attacks_punch1", "Volume2/attacks_punch2", "Volume2/attacks_punch3",
    # Hulk: heavy blows and a stomp
    "Volume2/attacks_punch_chargestyle", "Volume2/attacks_punch4", "Volume1/Volume1_cross_uppercut", "Volume1/Volume1_footpress",
    # Captain America: boxing
    "Volume1/Volume1_jab_L", "Volume1/Volume1_jab_cross", "Volume2/attacks_Jump_UpperCut01", "Volume2/attacks_kick3",
    # Dodges
    "Volume2/avoid_Front", "Volume2/avoid_back", "Volume2/avoid_Left", "Volume2/avoid_Right",
    # Hit reactions, knockdowns, deaths
    "Volume2/hit_light_front", "Volume2/hit_head_front", "Volume2/hit_body_front", "Volume2/hitstrong_body_front",
    "Volume2/knockdown_down_01", "Volume2/down_rise_Inplace1",
    "Volume2/Dead1", "Volume2/Dead2", "Volume2/Dead3", "Volume2/Dead4",
]

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
registry = unreal.AssetRegistryHelpers.get_asset_registry()


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


def make_ik_rig(name, mesh):
    path = WORK + "/" + name
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    rig = asset_tools.create_asset(name, WORK, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    ctrl = unreal.IKRigController.get_controller(rig)
    ctrl.set_skeletal_mesh(mesh)
    ctrl.apply_auto_generated_retarget_definition()
    eal.save_loaded_asset(rig)
    return rig


ue4 = unreal.load_asset(SRC + "/Skeleton/SK_Mannequin")
ue5 = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")
log("source mesh %s, target %s" % (ue4, ue5))
src_rig = make_ik_rig("IK_UE4Mannequin", ue4)
dst_rig = make_ik_rig("IK_UE5Manny", ue5)

rtg_path = WORK + "/RTG_UE4_To_UE5"
if eal.does_asset_exist(rtg_path):
    eal.delete_asset(rtg_path)
rtg = asset_tools.create_asset("RTG_UE4_To_UE5", WORK, unreal.IKRetargeter, unreal.IKRetargetFactory())
ctrl = unreal.IKRetargeterController.get_controller(rtg)
ctrl.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, src_rig)
ctrl.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, dst_rig)
if hasattr(ctrl, "add_default_ops"):
    ctrl.add_default_ops()
ctrl.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
# UE4 mannequin binds in a T-pose-ish A-pose different from UE5's; align the target to the source.
ctrl.auto_align_all_bones(unreal.RetargetSourceOrTarget.TARGET)
eal.save_loaded_asset(rtg)

# Clear old copies, then retarget.
if eal.does_directory_exist(OUT):
    eal.delete_directory(OUT)
for data in registry.get_assets_by_path("/Game", recursive=False):
    if str(data.asset_name).endswith(SUFFIX):
        eal.delete_asset(str(data.package_name))
sources = []
for a in ANIMS:
    path = SRC + "/" + a
    data = registry.get_asset_by_object_path(path + "." + a.split("/")[-1])
    if data.is_valid():
        sources.append(data)
    else:
        log("missing " + path)
# One at a time: a few clips carry extra tracks (center_of_mass) that make the batch raise; skip just those.
results = []
for data in sources:
    try:
        results += list(unreal.IKRetargetBatchOperation.duplicate_and_retarget([data], ue4, ue5, rtg, "", "", "", SUFFIX, False))
    except Exception as e:
        log("skipped %s: %s" % (data.asset_name, str(e)[:120]))
# A clip that raised may still have been written; pick up every copy by name.
results = [d for d in registry.get_assets_by_path("/Game", recursive=True) if str(d.asset_name).endswith(SUFFIX)
           and str(d.package_path) != OUT]
log("retargeted %d" % len(results))

# The copies land next to their sources or in /Game; save them, then move them all into OUT in one rename.
copies = []
for data in results:
    eal.save_asset(str(data.package_name), only_if_is_dirty=False)
    copies.append(data)
renames = [unreal.AssetRenameData(d.get_asset(), OUT, str(d.asset_name)) for d in copies if str(d.package_path) != OUT]
log("moving %d: %s" % (len(renames), asset_tools.rename_assets(renames)))
redirectors = [d.get_asset() for p in ("/Game", SRC + "/Volume1", SRC + "/Volume2")
               for d in registry.get_assets_by_path(p, recursive=False) if str(d.asset_class_path.asset_name) == "ObjectRedirector"]
if redirectors:
    asset_tools.fixup_referencers(redirectors, False)
eal.save_directory(OUT, only_if_is_dirty=False)
log("now in %s: %d assets" % (OUT, len(eal.list_assets(OUT, recursive=False))))
