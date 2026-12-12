# HeroVerse

UE 5.6 第三人称开放世界超级英雄原型：一个主角，从能力池里自选 4 个能力，其中两个是变身（巨人、巨型机甲）。

> 接手开发请先看 `Docs/HANDOFF_GPT.md`。仓库里没有商城资源（纽约环境包、格斗动作库），恢复方法见该文件。

## 打开
双击 `HeroVerse.uproject`。启动关卡是 `/Game/Maps/NYC_HeroCity`，按 Play 即可。

## 编译（重要）
这台机器上 Visual Studio 的安装登记丢了（`C:\ProgramData\Microsoft\VisualStudio\Packages` 为空），UE 找不到编译器。
编译器文件本身还在，所以用 AutoSDK 目录把 UE 指过去：

```
set UE_SDKS_ROOT=E:\RPG\Saved\AutoSDK
"F:\Epic Games\UE_5.6\Engine\Build\BatchFiles\Build.bat" HeroVerseEditor Win64 Development -Project="E:/RPG/HeroVerse.uproject" -WaitMutex
```

`E:\RPG\Saved\AutoSDK\HostWin64\Win64\VS2022\14.38.33130` 是指向 VS2022 MSVC 14.38 的目录联接。
在编辑器里直接点编译、或者双击 .uproject 时提示要重新编译，都会因为找不到编译器而失败；用 Visual Studio Installer 修复 VS 2022 后可恢复正常。

## 操作
| 按键 | 作用 |
|---|---|
| WASD / 鼠标 | 移动 / 视角 |
| 鼠标左键 | 普通攻击（连击，自动吸附最近的敌人）；机甲飞行中为掌心炮 |
| 鼠标右键 | 移动能力：人形为蛛丝摆荡 / 机甲为开关飞行 / 巨人为蓄力大跳 |
| Q / E / R / T | 当前绑定的 4 个能力 |
| Tab | 能力菜单：点击能力再点击按键，或鼠标指着能力直接按 Q/E/R/T |
| V | 从巨人 / 机甲变回人形 |
| C | 机甲切换追尾视角 / 座舱视角 |
| 鼠标中键 / X（机甲） | 臂炮三连发 / 地面踩踏，空中为俯冲下砸 |
| L | 中文 / English 切换（保存在 GameUserSettings.ini） |
| Space / Shift / Ctrl | 跳跃（飞行中上升）/ 冲刺 / 闪避（飞行中下降） |
| X / 鼠标中键 | 高空俯冲 / 蛛丝弹射（人形） |

手柄：RB 攻击，LB 蛛丝弹射，LT 俯冲，RT 移动能力，X/Y 能力，Back 能力菜单，十字键下变回，右摇杆按下切换视角。

## 主角与能力
主角是 `AHero_Prime`（Paragon），自带蛛丝摆荡和爬墙。能力池共 11 个，任选 4 个绑到 Q/E/R/T：

| 类别 | 能力 |
|---|---|
| 蛛丝 | 蛛丝拉拽、蛛丝突进、蛛网束缚、蛛网爆发（终极） |
| 时间 | 时间暂停（除自己外全部静止 5 秒）、瞬移 |
| 能量 | 能量飞盘、冲击波、能量光束 |
| 形态 | 巨人形态、巨型机甲 |

- **巨人形态**（`AHero_Brute`）：同一个人放大，不换皮肤；300 生命，怒气条，重砸 / 冲撞 / 雷霆一击 / 狂暴。
- **巨型机甲**（`AHero_Flyer`）：主角 4 倍大小（约 7.7 m），装甲部件飞来合体；600 生命，飞行、导弹、推进、护盾、胸口主炮，落地踩踏。
  模型是 `Scripts/blender_build_mech.py` 在 Blender 里程序化拼出的写实机甲（226 个刚性部件，直接建在 UE 人偶骨骼上，所有人偶和格斗动作直接可用），`Scripts/import_built_mech.py` 导入到 `/Game/Characters/MechBuilt`。
  `AHero_Flyer` 优先用它；没有时退回 `/Game/Characters/Mech`（用户交付的 Tripo 模型，`SourceArt/Mech` 和 `SourceArt/Mech_v2`，经 `blender_fix_rig.py` + `import_hero.py` 导入，一体蒙皮会拉伸，已不推荐），再没有就用方块占位。
  机甲动作：五段近战连击（刺拳、勾拳、上勾拳、踢、蓄力重拳）、空中回旋踢、导弹齐射（无目标时打准星处）、推进冲撞（撞飞路径上的敌人）、
  胸口主炮（先聚能再发射）、臂炮、踩踏和空中下砸。特效都用 `AHeroFX` 的光束和冲击环拼：脚步震动、起飞气浪、飞行尾焰、加速音爆环、
  拳击命中环、护盾吸收闪光、弹出时的光柱。调试命令 `HvAct attack|dive|zip|move|jump|charge`。
- 三种形态共用一条生命（按比例换算）；任何形态下倒下都回到出生点、变回人形。脱战 6 秒后每秒回复 3% 生命。

## 界面皮肤
界面美术来自用户交付的概念图（`SourceArt/UI/New`，现代全息风格）。`Scripts/slice_ui_skin.py` 把素材图切成单个部件、黑底转透明，
并切出 19 个白色图标和 3 张形态头像；`Scripts/import_ui_textures.py` 导入到 `/Game/UI/Skin`、`/Game/UI/Icons`、`/Game/UI/Portraits`。
`HeroHUD` 里的 `Skin()` / `Sprite()` / `Slice9()` / `SkinBar()` 用这些贴图画面板、横幅、能力按钮、键帽、血条、小地图外圈和能力菜单卡片；
贴图缺失时自动退回原来的线框画法。准星、命中标记、目标点、勾选框、小地图箭头和敌人点、出手警示、画面外威胁弧线、敌人血条、区域标签也都来自素材（`11-hud-small-elements.png`，按固定像素框切）。

## 战斗规则
- 伤害 = 攻击伤害 × 攻击力 × 100 / (100 + 防御)。
- 敌人（APEX 机器人）：近战士兵、远程枪手、重装兵。出手前头顶出现红色「!」，画面外的攻击用准星周围的红色弧线提示。
- 开局在出生点 45–90 m 外放 5 支小队；场上少于 14 个敌人时，每 20 秒在远处补一支。

## 代码结构（Source/HeroVerse）
- `CombatCharacter`：英雄和敌人共用的战斗基类，负责生命、防御、硬直、击退、无敌帧和打击停顿。
- `HeroCombat`：范围攻击、射线攻击、找敌人，以及伤害数字和连击数（`UCombatFeed`）。
- `HeroCharacter`：英雄基类：镜头、移动、连招、闪避、能力池（`Abilities`）与按键绑定（`Loadout`）、变身过场。
- `Hero_Prime`：主角和 11 个能力。`Hero_Swinger`：它继承的蛛丝移动。`Hero_Flyer`：巨型机甲。`Hero_Brute`：巨人。
  `Hero_Agile` 和 `HeroShield`：旧的盾牌英雄，现在只用它的盾牌做能量飞盘。
- `TimeStop`：时间暂停（`UTimeStop` 世界子系统）。`HeroLocale`：中英文词表，HUD 的 `Text()` 统一过一遍。
- `EnemyCharacter`：APEX 机器人。`CivilianCharacter`：行人。
- `HeroPlayerController`：输入、变身（`RequestTransform` / `RevertForm`）、能力绑定与保存、能力菜单、掉落保护。
  调试用控制台命令：`HvPower 0-3`、`HvMenu`、`HvAssign 槽 能力序号`、`HvRevert`、`HvLang`、`HvView`、`HvLook`；
  启动参数 `-HvScript="15=HvPower 3|20=HvView"` 可以按秒数自动执行，用来截图验证。
- `HeroGameMode`：灯光、箱子、敌人小队和行人。`CityInfo` / `CityGenerator`：城市信息。`HeroHUD`：全部界面。

## 卡通英雄模型（旧方案，已不用）
四个英雄都是用 Blender 脚本生成的卡通模型，直接绑定在 UE 人偶骨骼（SK_Mannequin）上，所以人偶的动画蓝图和所有动画都能直接用，不需要重定向。
1. 导出人偶骨骼（只需一次，需要完整编辑器）：
```
"F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe" E:\RPG\HeroVerse.uproject -ExecutePythonScript="E:/RPG/Scripts/export_mannequin.py"
```
2. 生成模型（Hero 可选 SpiderMan / IronMan / Hulk / CaptainAmerica）。身材比例、配色、细节都在 `Scripts/blender_build_toon_hero.py` 开头的 BULK、PALETTE 和各英雄函数里：
```
E:\Steam\steamapps\common\Blender\blender.exe -b --python E:/RPG/Scripts/blender_build_toon_hero.py -- SpiderMan E:/RPG/SourceArt/Toon/SKM_Toon_SpiderMan.fbx
```
3. 关闭编辑器后导入 UE（四个一起导入，材质自动生成）：
```
"F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_toon_hero.py"
```
预览渲染和检查：`Scripts/blender_inspect.py`。生成模型时会同时渲染一张头像 `SourceArt/Toon/Portrait_<英雄名>.png`。

### HUD 头像与技能图标
```
python E:/RPG/Scripts/make_ui_textures.py
"F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_ui_textures.py"
```
第一步把 Blender 头像裁成六边形，并画出 16 个技能图标（白色线稿，HUD 按冷却和能量状态着色），存到 `SourceArt/UI`；第二步导入到 `/Game/UI`。英雄构造函数里的 `SetUIArt()` 负责挂上这些贴图。

之前 Tripo 模型的导入流程（`blender_fix_rig.py` + `import_hero.py`）仍保留，C++ 里对应的函数是 `UseImportedModel`。

## 生成材质
```
"F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/create_materials.py"
```

## 重新生成关卡
```
"F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/create_city_level.py"
```

## 城市（NYC_HeroCity，默认地图）
- 来源：1950s NYC Environment Megapack（Content/NYC1950），由 `Scripts/make_nyc_map.py` 复制 NYC_Level_WC 生成，替换为单一太阳 + 天空大气 + 实时天光 + 云 + 薄雾 + 卡通调色。
- 运行时 `HeroGameMode` 会关掉子关卡里残留的多余太阳（Sun4_5 / Sun5 / Sun7 / Sun_Opposite3/4）。
- `UCityInfo` 扫描大型静态网格作为建筑（约 1193 栋），给小地图、区域名、最高楼目标和刷怪落点用。
- 行人：`ACivilianCharacter`，约 28 人围绕玩家循环生成，附近有战斗（敌人仇恨或伤害数字）时逃跑。
- 掉落保护：掉进河里或跑出城市边界，会传回最后站过的街面。
- Nanite：`Scripts/enable_nyc_nanite.py` 已给包里 1173 个网格开启 Nanite（62 个半透明的跳过）。屏幕上仍有 VSM non-Nanite 警告，来源待查。

## 已知限制
- 爬墙和飞行没有专用动画，暂用跑步/待机动画代替。
- 楼群暂时不参与导航网格；敌人和行人直接朝目标移动，不走寻路。
- NYC 包里的物理车辆蓝图（PhysX）在 5.6 中无法驾驶。
