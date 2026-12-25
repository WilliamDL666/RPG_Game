"""Retargets further MartialArtsFightGame clips onto the UE5 mannequin, leaving the existing copies alone, and writes
every clip's joint positions (30 per second) to Saved/clips.json so strike timing can be read off (see clip_sheet.py).

  UnrealEditor.exe E:/RPG/HeroVerse.uproject -ExecutePythonScript="E:/RPG/Scripts/retarget_more.py"
"""
import json

import unreal

SRC, OUT, SUFFIX = "/Game/MartialArtsFightGame/Anims", "/Game/MartialArtsFightGame/UE5", "_UE5"
MORE = ["Volume2/attacks_kick4", "Volume2/attacks_kick5", "Volume2/attacks_Jump_kick02"] + ["Volume2/attacks_combo%d" % i for i in range(1, 8)] + [
    "Volume1/Volume1_combo", "Volume1/Volume1_MT_kick01", "Volume1/Volume1_MT_kick02", "Volume1/Volume1_MT_kneekick01", "Volume1/Volume1_MT_Elbow_L",
    "Volume2/Inplace_Jump_atk1", "Volume2/Inplace_Jump_atk2", "Volume2/Inplace_Jump_atk3", "Volume2/Inplace_Jump_atk4",
    "Volume2/Inplace_Jump3", "Volume2/Inplace_Jump4", "Volume2/Inplace_Jump5", "Volume2/down_roll_front_rise", "Volume2/idle03",
    "Volume2/knockdown_up_03", "Volume2/down_rise_Inplace2", "Volume2/down_down_rise_Inplace"]
eal = unreal.EditorAssetLibrary
registry = unreal.AssetRegistryHelpers.get_asset_registry()
ue4 = unreal.load_asset(SRC + "/Skeleton/SK_Mannequin")
ue5 = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")
rtg = unreal.load_asset(OUT + "/RTG_UE4_To_UE5")
where = {str(d.asset_name): d for d in registry.get_assets_by_path(SRC, recursive=True)}


def log(msg):
    unreal.log("HeroVerse: " + str(msg))


names = []
for item in MORE:
    name = item.split("/")[-1]
    if eal.does_asset_exist("%s/%s%s" % (OUT, name, SUFFIX)):
        names.append(name)
        continue
    if name not in where:
        log("missing " + name)
        continue
    try:
        unreal.IKRetargetBatchOperation.duplicate_and_retarget([where[name]], ue4, ue5, rtg, "", "", "", SUFFIX, False)
    except Exception as e:  # clips with extra tracks raise, but are written all the same
        log("%s: %s" % (name, str(e)[:100]))
    names.append(name)
strays = [d for d in registry.get_assets_by_path("/Game", recursive=True) if str(d.asset_name).endswith(SUFFIX) and str(d.package_path) != OUT]
unreal.AssetToolsHelpers.get_asset_tools().rename_assets([unreal.AssetRenameData(d.get_asset(), OUT, str(d.asset_name)) for d in strays])
eal.save_directory(OUT, only_if_is_dirty=True)
log("moved %d" % len(strays))

CHAIN = {"pelvis": "root", "spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02", "spine_04": "spine_03", "spine_05": "spine_04",
         "neck_01": "spine_05", "neck_02": "neck_01", "head": "neck_02"}
for s in "lr":
    CHAIN.update({"clavicle_" + s: "spine_05", "upperarm_" + s: "clavicle_" + s, "lowerarm_" + s: "upperarm_" + s, "hand_" + s: "lowerarm_" + s,
                  "thigh_" + s: "pelvis", "calf_" + s: "thigh_" + s, "foot_" + s: "calf_" + s, "ball_" + s: "foot_" + s})
KEEP = ["pelvis", "spine_03", "neck_01", "head"] + [b + s for s in ("_l", "_r") for b in ("upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball")]
out = {"_joints": KEEP}
lib = unreal.AnimationLibrary
for path in eal.list_assets(OUT, recursive=False):
    clip = unreal.load_asset(path.split(".")[0])
    if not isinstance(clip, unreal.AnimSequence):
        continue
    length, rows = clip.get_play_length(), []
    for i in range(int(length * 30) + 1):
        t, pose = min(length - 0.001, i / 30.0), {}
        pose["root"] = lib.get_bone_pose_for_time(clip, "root", t, False)
        for bone, parent in CHAIN.items():
            pose[bone] = unreal.MathLibrary.compose_transforms(lib.get_bone_pose_for_time(clip, bone, t, False), pose[parent])
        rows.append([[round(v) for v in (pose[b].translation.x, pose[b].translation.y, pose[b].translation.z)] for b in KEEP])
    out[clip.get_name().replace(SUFFIX, "")] = rows
json.dump(out, open("E:/RPG/Saved/clips.json", "w"))
log("clips %d" % (len(out) - 1))
