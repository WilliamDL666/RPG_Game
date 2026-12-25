# HeroVerse

UE 5.6 第三人称开放世界超级英雄原型。主角可从 19 个能力里自选 4 个，可变身巨人，也能召唤并驾驶一台独立的机甲。

> 接手开发请先看 `Docs/HANDOFF_GPT.md`。仓库里没有商城资源（纽约环境包、格斗动作库），恢复方法见该文件。

## 打开
双击 `HeroVerse.uproject`。启动关卡是 `/Game/Maps/NYC_Manhattan`，按 Play 即可。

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
| 鼠标左键 | 主角连续点击打出五段拳脚连击，空中点击使出回旋踢。念力悬举时点击砸地。机甲飞行中为掌心炮 |
| Shift + 鼠标左键 | 主角在地面以升拳起手。命中后，在升拳动作结束前再按左键追击 |
| 鼠标右键 | 移动能力：人形为蛛丝摆荡 / 机甲为开关飞行 / 巨人为蓄力大跳 |
| Q / E / R / T | 当前绑定的 4 个能力 |
| B | 换上下一套战甲（典范 / 壁垒 / 夜影 / 曜日 / 风暴，加成各不相同） |
| Tab | 能力与战甲菜单：点击能力再点击按键，或鼠标指着能力直接按 Q/E/R/T |
| F | 靠近已落地的机甲登机。在人形机甲着地后下机 |
| G | 驾驶时在人形机甲与垂直起降战机之间变形 |
| V | 从巨人恢复人形。驾驶时兼容 F 的下机操作 |
| C | 机甲切换追尾视角 / 座舱视角 |
| 鼠标中键 / X（机甲） | 臂炮三连发 / 地面踩踏，空中为俯冲下砸 |
| Esc | 暂停菜单：画质、渲染分辨率、全屏、垂直同步、音量、鼠标灵敏度、天气、语言、按键设置、保存并退出 |
| N | 快进到一天中的下一个时段 |
| L | 中文 / English 切换（保存在 GameUserSettings.ini） |
| Space / Shift / Ctrl | 跳跃（飞行中上升）/ 冲刺 / 闪避（飞行中下降） |
| X / 鼠标中键 | 高空俯冲 / 蛛丝弹射（人形） |

手柄：RB 攻击，LB 蛛丝弹射，LT 俯冲，RT 移动能力，X/Y 能力，Back 能力菜单，十字键下变回、左上下机、右变形，右摇杆按下切换视角。

## 主角与能力
主角是 `AHero_Prime`（Paragon），自带蛛丝摆荡和爬墙。能力池共 19 个，任选 4 个绑到 Q/E/R/T。

| 类别 | 能力 |
|---|---|
| 蛛丝 | 蛛丝拉拽、蛛丝突进、蛛网束缚、蛛网爆发（终极） |
| 时间 | 时间暂停（除自己外全部静止 5 秒）、瞬移 |
| 能量 | 能量飞盘、冲击波、能量光束 |
| 形态与召唤 | 巨人形态、巨型机甲 |
| 念力 | 念力、重力井 |
| 移动 | 自由飞行 |

- 新存档默认 Q 蛛丝拉拽、E 时间暂停、R 巨人形态、T 巨型机甲。已保存的绑定优先。原技能编号 0–10 保持不变。
- 念力（11）可以举起前方的敌人或可移动物体，最多悬浮 5.5 秒。再次按技能键向准星方向投掷，或按左键垂直砸地。第一次有效碰撞会造成范围伤害，反弹不会重复结算。普通静态布景无法举起。
- 投出的箱子直接命中敌人时基础伤害为 50。投出敌人时脱手伤害为 16，撞击时自身再受 34，直接被撞的敌人受 50。砸地时被举的敌人先受 14，触地再受 48。周围目标按距离衰减，最终扣血受防御和剩余生命限制。
- 自由飞行（12）用同一技能键起飞或退出。WASD 移动，空格上升，Ctrl 下降，Shift 加速。
- 重力井（13）持续 3 秒，将附近可见的敌人和物理物体向中心吸引，最后结算伤害。
- 巨人形态与主角按比例继承生命，巨人有 300 生命、怒气条、重砸、冲撞、雷霆一击和狂暴。

## 驾驶 Vanguard

在开阔地释放巨型机甲。机器从空中降落，主角仍可步行。靠近后按 F 开舱，主角跳入并坐在 `mech_seat` 上，舱盖关闭后获得控制权。C 切换座舱与跟随镜头。

人形机甲保留五段连击、推进、护盾、主炮、臂炮、踩踏和飞行。右键切换飞行。G 启动约 1.6 秒的双向变形。战机使用更高的巡航及加速速度，左键发射双束，空格与 Ctrl 控制高度。按 G 恢复人形后，右键退出飞行或按住 Ctrl 降落，再按 F 下机。地面机甲可再次登机，闲置 90 秒后离开。机甲独立拥有 600 生命，损毁后弹出驾驶员并重新计算召唤冷却。

### 资产与重建

- `SourceArt/Vanguard/Vanguard.blend` 保存独立部件、刚性绑定与动作。比例按 UE 人偶制作，在游戏中整体放大 4 倍。模型约高 7.28 米，有 783 个独立封闭部件、68,892 个三角面和 34 根附加骨骼。四张 2048² 贴图分别提供底色、法线、ORM 和自发光。
- `Scripts/blender_build_vtol.py` 从 `SourceArt/Toon/SKM_Manny.fbx` 创建可编辑工程并导出网格和动画 FBX。运行会覆盖同目录下生成的文件，手工修改前请另存副本。加 `-- --mesh-only` 只重建网格，配合 `import_vanguard.py -newOnly` 可跳过已有动画；导弹发射口的位置写在 `AHero_Flyer::MissileTube`，改动导弹舱后要同步。
- 用 Python 运行 `Scripts/vanguard_audio.py` 生成音效。运行 UE Python 命令脚本 `Scripts/import_vanguard.py` 将资源导入 `/Game/Characters/Vanguard`。共用 `SK_Mannequin`。工程已包含生成物，游玩时无需重建。
- `HeroFX` 使用 Niagara 的定向、径向和爆发粒子，并通过程序化网格绘制光带、力场和施法图形。14 段 `Cast_*` 动作位于同一资产目录。

### 游戏截图测试

`Scripts/test/run.ps1` 检测到正在使用的本项目游戏或编辑器时会拒绝启动，不按进程名结束其他会话。请勿在游玩时运行。脚本默认进入纽约地图，`-Prototype` 使用测试地图。截图由独立游戏进程生成，输出到 `Saved/Shots`。测试命令 `HvAssign` 仅在该测试进程中改变技能栏。

```powershell
.\Scripts\test\run.ps1 -Prototype -Extra '-Loadout=0,4,5,6 -Lang=zh' -Script '3=HvPower 3|5.3=HvApproach|7.5=HvBoard|10=HvView|11=HvView|12=HvFold' -Shots 'HvPower 3:2:parked','HvBoard:1.6:pilot','HvView:0.5:inside','HvFold:1:folding','HvFold:2.3:vtol'
```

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
- `Hero_Prime`：主角和 19 个能力，施法效果在 `HeroPowers.cpp`，雷链、陨星、光刃、护罩、冰霜在 `Hero_Arcana.cpp`（特效 `PowerArcana.cpp`）。`HeroSuits`：五套战甲的加成与换装，外形和配色在 `Scripts/suit_catalog.py`。`Hero_Swinger`：它继承的蛛丝移动。`Hero_Flyer`：巨型机甲。`Hero_Brute`：巨人。
  `Hero_Agile` 和 `HeroShield`：旧的盾牌英雄，现在只用它的盾牌做能量飞盘。
- `TimeStop`：时间暂停（`UTimeStop` 世界子系统）。`HeroLocale`：中英文词表，HUD 的 `Text()` 统一过一遍。
- `EnemyCharacter`：APEX 机器人。`CivilianCharacter`：行人。
- `HeroPlayerController`：输入、变身（`RequestTransform` / `RevertForm`）、能力绑定与保存、能力菜单、掉落保护。
  调试用控制台命令：`HvPower 0-3`、`HvMenu`、`HvAssign 槽 能力序号`、`HvRevert`、`HvLang`、`HvView`、`HvLook`；
  启动参数 `-HvScript="15=HvPower 3|18=HvApproach|20=HvBoard|23=HvView"` 可以按秒数自动执行，用来截图验证。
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

## 补充动作
额外的格斗、翻滚、倒地和起身动作由 `Scripts/retarget_more.py` 重定向到 `Content/MartialArtsFightGame/UE5`（商城资源，不入库），必须用完整编辑器运行：`.\Scripts\test\editor_script.ps1 retarget_more.py`。

## 生成材质
```
"F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/create_materials.py"
```

## 重新生成关卡
```
"F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/create_city_level.py"
```

## 城市（NYC_Manhattan，默认地图）
按曼哈顿街网规划的一片街区：4 条大道、5 条街、348 栋楼、沿街店铺、后院、远景天际线、车流和高架铁路，中间是原来的影视街。
1. `python Scripts/plan_manhattan.py` 算出全部位置，写到 `SourceArt/City/Plan/plan.json`，并画一张 `plan.png` 平面图。换布局只改这个脚本。
2. `Scripts/build_manhattan.py`（命令行编辑器）按规划写关卡，约 10 秒。`HV_STAGES=Road,Props` 只重做一部分。`NYC_Modern` 只读不改。
3. 模型：`blender_build_towers / street_kit / ground / cars / shops / elevated.py` 用后台 Blender 建模，对应的 `import_*.py` 导入，`build_*_materials.py` 生成材质。所有导入都要设 `nanite_settings.max_edge_length_factor = 1`，否则 Nanite 会吃掉窗户和墙面；商城包用 `Scripts/fix_nanite_holes.py` 补一次。
4. 车流是 `AStreetTraffic`：红绿灯、让行、停放的车、行人过街，车可以被推开、举起、撞毁和点燃。`HvTraffic 0-3` 调密度。
5. 高架铁路在 `CityLandmarks.cpp`，开局按空地摆柱子、车站和电梯。
6. 材质里画假房间时，方向为零的分量要先挪开再选远角，并在 `LUMEN_CARD_CAPTURE` 下返回房间平均色，否则 Lumen 会得到无穷亮的窗户，把整条街照白。
7. 引擎缓存丢失后（启动要十分钟、日志里反复出现 `Building static mesh`），运行 `.\Scripts\test\fill_cache.ps1` 一次补齐。

## 影视街底图（NYC_Modern）
现代高科技纽约。底图来自现代纽约环境包（`Content/NewYorkCity`，商城资源，不在仓库里；用户本机 `E:\RPG\New York City.zip`，`python Scripts/extract_nyc_modern.py` 解压）。
1. `Scripts/enable_nyc_nanite.py`（`HV_NANITE_ROOT=/Game/NewYorkCity`）给包里的网格开 Nanite。
2. `Scripts/make_nyc_modern_map.py`（命令行编辑器）复制包里的地图为 `/Game/Maps/NYC_Modern`，删掉烘焙光照用的灯光，换成 Lumen 实时光照（午后阳光、天空大气、体积雾、调色），在中央街道放出生点。
3. `python Scripts/make_holo_ads.py` 画虚构品牌的全息广告图；`Scripts/decorate_nyc_hightech.py` **必须在完整编辑器里跑**（`UnrealEditor.exe ... -ExecutePythonScript=`，命令行模式下射线检测无效），给高楼加 LED 边线、楼顶灯带、航空警示灯和朝向街道的动态全息屏。所有装饰都先用射线确认贴着真实墙面和楼顶，带 `HiTech` 标签，重跑会先清掉旧的。
4. 空中交通：`Scripts/blender_build_vehicles.py` 建飞行汽车和送货无人机，`Scripts/import_city_vehicles.py` 导入；`ASkyTraffic`（游戏模式自动生成）开局用球形扫掠找不穿楼的航线，分低空、楼间、楼顶以上三层。
旧的 1950 年代地图 `NYC_HeroCity` 已不再使用。

## 任务、等级与存档
`AMissionDirector` 轮流给出四种任务：解救人质、拦截信使、守住中继站、摧毁巨像（Boss）。站点只选在露天街面上。完成任务和击毁机器人得经验，等级上限 25，每级攻击 +2%。
进度存在 `Saved/SaveGames/HeroVerse.sav`；测试加 `-TestSave` 会改用 `HeroVerseTest`，不碰玩家存档。

## 声音与天气
`ACityAtmosphere` 管理音乐、环境声和天气。平静和战斗两段音乐同速、同调、等长，一起播放，靠音量交叉淡化。脚步声由脚骨落地触发。
- `python Scripts/make_audio.py` 合成全部 wav（到 `SourceArt/Audio`，不入库），同一脚本在编辑器命令行里运行则导入到 `/Game/Audio`。
- `Scripts/build_weather.py` 生成 `M_Rain`（跟随镜头循环的雨丝）和 `M_Wet`（打湿朝上表面并积水的贴花）。
- 设置（`FHeroSettings`）与按键都存在 GameUserSettings.ini 的 `[HeroVerse]` 段。调试命令：`HvWeather 1 晴 / 2 雨 / 3 雾`，`HvPause 0 / 1 按键页 / -1 关闭`。

## 打包
```
set UE_SDKS_ROOT=E:\RPG\Saved\AutoSDK
"F:\Epic Games\UE_5.6\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun -project="E:/RPG/HeroVerse.uproject" -noP4 -platform=Win64 -clientconfig=Shipping -build -cook -stage -pak -iostore -compressed -prereqs -archive -archivedirectory="E:/RPG/Packaged"
```
代码按名字加载的资源目录写在 `Config/DefaultGame.ini` 的 `DirectoriesToAlwaysCook`，新增这类目录时要补上。`Packaged/` 不入库。

## 昼夜与战斗表现

- **昼夜**：`ACityClock` 控制太阳、月光、天光、雾、曝光和路灯，一整天约 24 分钟；按 **N** 快进到下一个时段（早晨 / 下午 / 黄昏 / 夜晚）。
  - 每个时段的太阳、天光、两层雾、曝光、对比和颜色都写在 `CityClock.cpp` 的 `FSkyKey` 表里，雨和雾是叠在上面的另外几行。`HvTime 17.7`、`HvWeather 2`、`HvKey 名字=值` 可以在游戏里试，`HvKey` 单独输入还原。
  - 太阳低于 4 度时阴影方向不再继续变平（否则整条街的阴影每帧重画，慢 3 毫秒），天空仍按真实角度变色。特效要用太阳方向时调用 `ACityClock::GetSun`，不要读灯光的朝向。
  - 路灯位置从关卡里的灯杆模型读出，最近的 24 盏是真灯，其余用 `M_LampLight` 画在地面上。新的灯杆模型要在 `Heads[]` 里加一行。胶片色表和路灯材质由 `Scripts/build_look.py` 生成。
  - 默认按 85% 分辨率渲染再锐化，画面几乎一样，每帧省 2 毫秒以上；设置菜单里可以改回 100%。
- **敌人残骸**：APEX 机器人死亡后核心过载并炸成 11 块物理残骸（`ARobotWreck`）。重建：`HV_STYLE=apex HV_CHUNKS=1` 运行 `blender_build_hero_armor.py`，再运行 `import_apex_wreck.py`。
- **夜间窗灯**：`Scripts/add_city_windows.py`（编辑器 Python 命令脚本）给本地城市包的 `M_Main01` 加上随机亮灯的房间，由 `/Game/City/MPC_City` 的 `Night` 参数控制。城市包不在仓库里，换电脑后需要重跑一次。
- **电影镜头与特效**：
  - `AHeroCinema`（玩家的 CameraManager）负责特写镜头 `Shoot`、慢动作 `Slow`、镜头震动 `AddTrauma`、冲击波折射和径向模糊 `Impact`，以及调色、景深和补光。两次特写至少隔 5 秒；暂停菜单的“电影镜头”可关闭特写和慢动作。
  - 爆炸、火焰和扬尘来自 Blender Mantaflow 流体模拟。先用 `Scripts/blender_sim_fx.py` 模拟并渲染 `blast`、`flame`、`dust` 三种，再用 `Scripts/pack_fx.py` 打包到 `SourceArt/FX`，每种三张 8×8 帧贴图：`_A`（R 热量、G 顶光、B 左光、A 不透明度）、`_B`（R 右光、G 底光、B 正面光）、`_M`（到下一帧的位移）。命令和参数写在两个脚本的开头。
  - `M_Blaze` 按黑体辐射给火上色，用位移贴图在帧间过渡，烟尘按当时太阳的方向、颜色和爆炸自身的光受光（`APowerEffect::LightSmoke`、`ACityClock::GetSun`）。`M_Ice` 是会折射街景的冰。
  - 画法在 `PowerCanvas.h`：`Blaze` 火球，`Puff` 烟尘，`Flame` 循环火焰，`Fork` 和 `Arc` 闪电，`Crystal` 冰柱。整段特效用 `APowerEffect::Blast`（爆炸）、`Shower`（火花），扬尘用 `AEnergyFx::Dust`；地面焦痕和裂纹用 `AGroundScar::Leave`；火上方的热浪用 `AHeroCinema::Heat`。
  - `APowerEffect` 的网格分段依次是冰、光线、光尘、气流、火烟、碎石，`Materials()` 的顺序必须与它一致。
  - 特效材质由 `Scripts/build_cinema.py` 生成到 `Content/HeroVerse/Cinema`，运行 `.\Scripts\build_cinema.ps1` 重建。`M_Lens` 用 `SceneTextureLookup` 直接采样，必须自己乘 `View.OneOverPreExposure`，否则每次冲击都会闪白。
  - 开场黑幕后 `AHeroCinema::Rehearse` 会把每种特效材质（包括地面贴花）画一遍，新增材质要加进 `APowerEffect::Materials()`。改过材质后第一次用编辑器运行时，着色器还在编译，个别特效会暂时不显示。
  - 特效灯光在 `APowerEffect::Glow` 里按太阳亮度调暗，夜里不会照亮整条街；同一时间只有一盏爆炸光投射阴影。
  - 能量光束、冲击波、闪现、飞盘和念力由 `AEnergyFx` 绘制（`EnergyFx.cpp` 是共用工具，`EnergyPowers.cpp`、`EnergyQuake.cpp` 是各能力，`EnergyDisc.cpp` 是飞盘本体）。材质和网格用 `build_fx_energy.py` 重建：在编辑器命令脚本里设 `HV_BATCH=build_fx_energy.py`，`HV_EN=mats` 只重建材质。
  - 这组特效的灯光强度以画面为准：`Lamp` 的 1 表示旁边的白纸刚好曝光到白，白天黑夜一样。扬尘的颜色从周围路面的实际受光读出，改了城市光照不用再调。
  - 着色器只在材质第一次出现在画面里时才编译，之前贴花会显示成白方块、光束完全不显示。`AEnergyFx::TickWarm` 在开局 12 秒内把每种材质画成镜头前的一个小点；新增 `M_En*` 材质时要加进去。
- **编译**：`.\Scripts\test\build.ps1` 编译编辑器目标，只显示错误和结果。
- **预加载**：`AHeroFX::Warm` 在开局载入并持有所有按名字调用的特效和音效，避免第一次爆炸时卡顿。新增这类资源时要加进列表。
- **帧率**：`HvPerf <标签> [帧数]` 把平均、最慢 5%、最差帧和 GPU 耗时写进日志。
- **测试命令**：`HvTime <小时>`（负数等于按 N）、`HvAct kill | wall | climb | swing | unswing`。

## 主角装甲
`Scripts/blender_build_hero_armor.py` 从人偶身体表面按区域裁出装甲板（头盔、面罩、面甲、胸甲、背甲、腹甲、肩甲、护臂、腰带、腿甲、护膝、护胫、战靴、发光徽记和灯条），外推加厚并保留原蒙皮权重，所以贴身且随动作变形不露缝。
`Scripts/import_hero_armor.py` 导入为 `/Game/Characters/Hero/SKM_Suit_<名字>`（共用 SK_Mannequin），`AHeroCharacter::UseArmor()` 作为跟随身体姿势的子网格穿在战衣外面，主角和巨人形态都用。

## 旧城市（NYC_HeroCity，已弃用）
- 来源：1950s NYC Environment Megapack（Content/NYC1950），由 `Scripts/make_nyc_map.py` 复制 NYC_Level_WC 生成，替换为单一太阳 + 天空大气 + 实时天光 + 云 + 薄雾 + 卡通调色。
- 运行时 `HeroGameMode` 会关掉子关卡里残留的多余太阳（Sun4_5 / Sun5 / Sun7 / Sun_Opposite3/4）。
- `UCityInfo` 扫描大型静态网格作为建筑（约 1193 栋），给小地图、区域名、最高楼目标和刷怪落点用。
- 行人：`ACivilianCharacter`，约 28 人围绕玩家循环生成，附近有战斗（敌人仇恨或伤害数字）时逃跑。
- 掉落保护：掉进河里或跑出城市边界，会传回最后站过的街面。
- Nanite：`Scripts/enable_nyc_nanite.py` 已给包里 1173 个网格开启 Nanite（62 个半透明的跳过）。屏幕上仍有 VSM non-Nanite 警告，来源待查。

## 已知限制
- 爬墙和人形机甲悬停仍复用已有动作。主角自由飞行和战机巡航已有独立姿势。
- 楼群暂时不参与导航网格；敌人和行人直接朝目标移动，不走寻路。
- NYC 包里的物理车辆蓝图（PhysX）在 5.6 中无法驾驶。
