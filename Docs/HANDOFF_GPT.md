# HeroVerse 交接文档（给接手的 AI / 开发者）

你接手的是一个 UE 5.6 C++ 第三人称开放世界超级英雄游戏原型，项目在用户电脑的 `E:\RPG`，仓库 `https://github.com/WilliamDL666/RPG_Game`。
先通读本文件和根目录的 `README.md`，再动手。用户用中文交流，所有回复用中文。

---

## 1. 用户要的东西（本轮任务）

用户原话：**"我要机甲变形，我可以坐到机甲里面去操控，然后还有超级英雄的技能"**，并希望你**先出参考图，再建模**。

拆成三个任务，按顺序做，每做完一个先给用户看截图再继续：

### 任务 A：可驾驶机甲（坐进去操控）
现在的"巨型机甲"是一个**形态切换**：按技能后主角被直接替换成机甲角色（`AHero_Flyer`），主角本人消失了。用户要的是**主角真的坐进去**：

- 机甲是世界里一个独立存在的单位（建议新类 `AMechPawn`，从 `AHero_Flyer` 拆出战斗与飞行逻辑）。
- 召唤：主角放"巨型机甲"技能后，机甲从天空降落到附近（落地冲击、烟尘），**停在原地等主角上去**。
- 登机：主角走到机甲旁按 **F**：座舱盖/胸甲打开（动画），主角跳上去坐进座舱（短动画或镜头过渡），舱盖关闭，控制权交给机甲。主角挂在座舱骨骼插槽上，从外面透过座舱玻璃能隐约看到。
- 驾驶：沿用现有机甲的全部操作（连击、导弹、推进、护盾、主炮、臂炮、踩踏、飞行、C 切换座舱视角）。座舱第一人称要看到真实的座舱内部模型，不是现在 HUD 上画的四个黑角。
- 下机：按 **F** 舱盖打开，主角跳出来落地，控制权回到主角；机甲留在原地（可以再次登机），一段时间不用会自动飞走/解体。
- 机甲被打爆：主角被弹射出来，机甲进入冷却。

### 任务 B：机甲变形
机甲要有**两种形态并能互相变形**，变形过程是看得见的机械动画（装甲板翻转、四肢折叠、部件滑动），约 1–2 秒：

- **人形模式**：现在的所有近战与武器。
- **载具模式**：用户没指定，**先问用户**要哪种；建议是**垂直起降战机（VTOL）**，因为机甲本来就会飞，变成战机做高速巡航和空中扫射最顺。备选：装甲车/重型摩托（地面高速）。
- 两种形态的操控、速度、武器要有明显区别，变形要有音效、镜头震动和特效。
- 变形必须在模型制作阶段就设计好（见第 4 节），不能事后用代码硬凑。

### 任务 C：超级英雄技能
主角 `AHero_Prime`（代号 Paragon）已有 11 个能力（见 README），但**没有施法动作、特效很简陋**。要做的：

1. 给每个能力配上施法动作（项目里有格斗动作库，见第 3 节）和像样的特效。
2. 新增几个更有"超级英雄感"的能力，建议（做之前和用户确认）：
   - **念力**：隔空举起汽车、箱子、敌人并扔出去。
   - **飞行**：主角本人也能飞（不靠机甲）。
   - **雷电**：连锁闪电在多个敌人间跳跃。
   - **力场护盾**：可以挡子弹并反弹。
   - **重力井**：把一片区域的敌人吸到一起。
3. 能力升级：同一能力可以升级（伤害、范围、冷却）。

### 任务 D（之后，先别做）：玩法循环
游戏现在**没有玩法目标**，用户明确指出过。之前给用户的提案是"夺回城市"：城里有若干 APEX 据点，打掉据点解放街区，全部解放后出首领；变身/召唤机甲靠战斗充能、有持续时间；每解放一个据点解锁新能力。任务 A–C 完成后再和用户确认并实现。

---

## 2. 用户的偏好（必须遵守）

- **画面里不要出现真人**：主角全身包在战衣头盔里，敌人和市民都是机器人。写实真人和机器人放在一起会割裂。
- **风格：现代科技、写实**。不要卡通、不要玩具感、不要低多边形方块感。
- **界面：现代全息风格**（深蓝半透明玻璃、青色光边、切角），素材在 `SourceArt/UI/New`。
- 用户**看实际效果判断**：每做完一步都要在游戏里截图自己先看，再给用户；**没亲眼验证的东西必须明说没验证**，不要说"应该可以"。
- 用户对之前的问题很不满：模型"身体都连在一起"、动作"上天"、特效"太垃圾"、"没有玩法"。别重复这些坑（见第 5 节）。

---

## 3. 环境与工作方式

| 项目 | 位置 |
|---|---|
| 引擎 | `F:\Epic Games\UE_5.6` |
| Blender 5.2 | `E:\Steam\steamapps\common\Blender\blender.exe` |
| 项目 | `E:\RPG\HeroVerse.uproject`，C++ 模块 `HeroVerse` |
| 显卡 | RTX 4060 Laptop 8GB，后台程序常占掉 5GB，显存很紧 |

### 编译
这台机器的 Visual Studio 安装登记丢了，UE 找不到编译器。必须这样编译（**先关掉编辑器和游戏**，否则 Live Coding 锁文件）：
```
set UE_SDKS_ROOT=E:\RPG\Saved\AutoSDK
"F:\Epic Games\UE_5.6\Engine\Build\BatchFiles\Build.bat" HeroVerseEditor Win64 Development -Project="E:/RPG/HeroVerse.uproject" -WaitMutex
```
`Saved\AutoSDK\HostWin64\Win64\VS2022\14.38.33130` 是指向 `C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Tools\MSVC\14.38.33130` 的目录联接（Saved 不在仓库里，丢了就用 `mklink /J` 重建）。

### 编辑器脚本
- 不需要界面的操作（导入贴图、改资源）：`UnrealEditor-Cmd.exe E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/xxx.py"`
- 需要 Slate 的操作（IK 重定向、骨骼网格导出）：`UnrealEditor.exe E:\RPG\HeroVerse.uproject -ExecutePythonScript="E:/RPG/Scripts/xxx.py"`（脚本跑完编辑器自动关闭）。
- 用 PowerShell 跑；Git Bash 会把 `/Game/...` 路径改坏。
- 蒙皮网格的材质必须开 `used_with_skeletal_mesh`，否则游戏里是灰色默认材质。
- 材质里不要用 `PreSkinnedPosition` 驱动像素着色（编译失败、整台机甲变黑，踩过）。

### 自动测试与截图（很重要）
你没法按键盘玩游戏，用这套办法验证：
```
powershell -File Scripts/test/run.ps1 -Script "15=HvPower 3|20=HvAct attack" -Shots "HvPower 3:2:mech","HvAct attack:0.4:punch"
```
截图在 `Saved\Shots`。游戏内调试命令（`AHeroPlayerController`）：
`HvPower 0-3`（放 Q/E/R/T）、`HvAct attack|dive|zip|move|jump|charge`、`HvMenu`、`HvAssign 槽 能力序号`、`HvRevert`、`HvView`、`HvLang`、`HvLook 偏航 俯仰`、`HvArm 镜头距离`。
新功能请顺手加对应的 `Hv*` 命令，方便测试。
**注意：`run.ps1` 开始和结束都会关掉游戏，用户在玩的时候绝对不要跑。**

### 动作资源
- UE5 人偶动画：`/Game/Characters/Mannequins/Anims`。
- 格斗动作库：`/Game/MartialArtsFightGame/UE5/*_UE5`（29 个，已重定向到人偶骨骼，`HeroCombat::FindMartialAnim()` 读取）。**这是付费商城资源，没有上传到公开仓库**，只在用户本机。仓库里没有它时战斗会退回人偶自带的攻击动作。
- 有任何骨骼建在 UE 人偶骨骼（`SK_Mannequin`）上的模型，都能直接用以上所有动画，不需要重定向。

### 恢复城市地图
1950 年代纽约环境包（13GB）没有上传。用户本机 `E:\RPG` 根目录有压缩包，恢复：
```
python E:/RPG/Scripts/extract_nyc.py
UnrealEditor-Cmd.exe E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/make_nyc_map.py"
UnrealEditor-Cmd.exe E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/enable_nyc_nanite.py"
```
没有这个包时，把 `Config/DefaultEngine.ini` 的 `GameDefaultMap` 改成 `/Game/Maps/CityPrototype`，游戏会自动生成灰盒城市。

---

## 4. 美术流程：先出参考图，再建模

### 4.1 参考图
先用你的图像生成能力出下面这些图，**给用户确认后**再建模。所有图统一风格：

> Modern realistic military mech, hard-surface, layered armor plates over a dark load-bearing frame, ceramic-grey and gunmetal paint, small orange hazard markings, thin cyan light strips, clean industrial design, no humans visible, plain grey studio background.

1. **人形模式三视图**：正、侧、背，A 字站姿，等高对齐，无透视。高约 7.7 米（主角 4 倍）。胸口是驾驶舱（可打开的舱盖），肩部导弹舱、前臂炮、背部推进器。
2. **载具模式三视图**（用户确认载具类型后）：正、侧、俯视。
3. **变形分镜**：4–6 格，从人形到载具，每一格标注哪些部件怎么动（翻转、折叠、滑入）。这张决定建模时怎么拆件。
4. **登机分镜**：主角（全身战衣头盔）走近 → 舱盖打开 → 跳进座舱 → 舱盖关闭、目镜亮起。
5. **座舱内部**：第一人称视角，从驾驶位向外看，座椅、双摇杆、全息仪表、舱盖玻璃框。
6. **部件拆解图**：所有部件分开悬浮排列，标注名称。
7. **主角技能概念图**：每个新能力一张，表现施法姿势和特效形状、颜色。

### 4.2 建模规则（这些是吃过亏总结出来的）
- **每个部件是独立的封闭实体**，只绑定一根骨骼（刚性绑定，权重 1.0）。**绝对不要整体蒙皮**：之前用 Tripo 生成的一体模型，一动就拉伸，"身体都连在一起"。
- 关节处用球形/圆柱关节，相邻装甲互相遮挡，大角度弯曲时不露空洞。
- **骨架**：人形部分的骨骼名字和位置与 UE 人偶一致（参考 `SourceArt/Toon/SKM_Manny.fbx`），这样所有现成动画直接能用。变形和舱盖需要的额外骨骼加在人偶骨骼下面，统一用 `mech_` 前缀（例如 `mech_hatch`、`mech_wing_l`、`mech_wheel_fl`）。导入时指定 `SK_Mannequin` 作为骨架，UE 会把新骨骼合并进去，旧动画不受影响。
- **变形动画在 Blender 里做**：`Mech_TransformToVehicle`、`Mech_TransformToRobot`、`Mech_HatchOpen`、`Mech_HatchClose`、载具模式的待机/飞行姿势，随 FBX 一起导出。
- 尺寸按人偶原尺寸建（约 1.9 米高），游戏里放大 4 倍；或者直接按 7.7 米建，告诉代码用哪种。
- 面数：人形加载具共 15 万三角面以内。贴图要有颜色、法线、ORM（R 遮蔽 / G 粗糙 / B 金属）、自发光，写实质感要有磨损和边缘高光。
- 现有参考实现：`Scripts/blender_build_mech.py`（程序化拼装的写实机甲，226 个刚性部件，在 Blender 里用脚本建）+ `Scripts/import_built_mech.py`（导入 UE、建材质）。它的结构做法是对的，但外形是几何体拼出来的，**用户嫌不够写实**。新模型应该以参考图为准做得更精细，可以手工建、可以用 Blender MCP，也可以在它基础上大改。
- 导入后在游戏里截图验证：站立、走路、出拳、飞行、变形、登机，各看一遍有没有穿插、拉伸、错位。

### 4.3 特效
现在所有特效都是 `AHeroFX` 里的发光圆柱和圆环拼的，用户评价"太垃圾"。**项目里没有任何粒子资源**。需要：
- 用 Niagara 做真正的粒子特效：爆炸（火球+烟+碎片+冲击波）、枪口火焰、推进器尾焰、命中火花、能量光束、护盾、尘土、变形时的蒸汽和电火花。
- 可以请用户从 Fab 下载免费的 Niagara 特效包（下载需要用户本人操作），或者你自己用 Niagara 搭建。
- 特效要配音效（项目目前没有任何声音）。

---

## 5. 当前状态与已知问题（如实）

做得到的：
- 主角：蛛丝摆荡、爬墙、能力菜单（Tab 选 4 个能力）、时间暂停、巨人形态（同一模型放大）。
- 机甲（形态切换式）：五段连击、导弹、推进冲撞、护盾、主炮、臂炮、踩踏和空中下砸、飞行、座舱视角。
- 敌人：三种 APEX 机器人（目前模型是染黑的人偶），有出手预警、受击/倒地/死亡动作。
- 城市：1950s 纽约地图，行人、小地图、区域名、掉落保护。
- 界面：全息风格 HUD 和能力菜单，中英文切换（L 键）。

问题：
- 机甲模型：程序化拼装，干净但不够写实；没有贴图，只有纯色材质。
- 机甲之前被"弹上天"：原因推断是 4 倍大的碰撞体踩到敌人/行人时被推开。已改成对 Pawn 重叠、踩到的敌人受伤被踢开，但**没有实测**。
- 特效简陋（见 4.3），没有声音。
- 敌人和行人还是染色的人偶，需要换成机器人模型（`Docs/ModelingTasks.md` 有完整清单和规格，`Docs/ModelWishlist.md` 有提示词）。
- 没有玩法循环（任务 D）。
- 屏幕上有 VSM non-Nanite 警告和显存超预算警告。
- 爬墙、飞行没有专用动画。

## 6. 代码地图（Source/HeroVerse）

| 文件 | 作用 |
|---|---|
| `CombatCharacter` | 英雄和敌人共用：生命、防御、硬直、击退、无敌帧、打击停顿 |
| `HeroCharacter` | 英雄基类：镜头、移动、连招、闪避、能力池 `Abilities` 和按键绑定 `Loadout`、变身动画钩子 `PlayTransformIn` |
| `Hero_Prime` | 主角和 11 个能力（继承 `Hero_Swinger` 的蛛丝移动） |
| `Hero_Flyer` | 巨型机甲（目前是"形态"，任务 A 要改成独立可驾驶单位） |
| `Hero_Brute` | 巨人形态 |
| `HeroPlayerController` | 输入（Enhanced Input 全在代码里建）、形态切换 `RequestTransform` / `RevertForm`、能力菜单、调试命令、`-HvScript` |
| `HeroHUD` | 全部界面（Canvas 绘制，皮肤贴图在 `/Game/UI/Skin`） |
| `HeroLocale` | 中英文词表，HUD 文字统一走 `Tr()`；新增文字记得加中文 |
| `TimeStop` | 时间暂停子系统 |
| `EnemyCharacter` / `CivilianCharacter` | 敌人 / 行人 |
| `HeroGameMode` | 灯光、刷怪、行人管理 |
| `CityInfo` | 城市建筑扫描（小地图、刷怪点） |
| `HeroFX` | 现在的简易特效（光束、冲击环），要换成 Niagara |

## 7. 工作要求
- 每个任务开始前用中文向用户简述方案，有歧义的（载具类型、新能力清单）先问。
- 代码风格和现有代码一致（Unreal 命名、英文注释、注释讲原因不讲废话）。
- 每完成一步：编译、用 `Scripts/test/run.ps1` 截图、自己看过、再给用户看，并说清楚哪些看到了、哪些没验证。
- 提交到 `main` 前确认没有把 `Content/NYC1950`、`Content/MartialArtsFightGame`、压缩包等商城资源加进仓库（`.gitignore` 已排除）。
- 更新 `README.md`。
