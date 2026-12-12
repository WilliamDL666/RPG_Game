# 巨型机甲：概念图提示词 + 建模规格

给出图的人用第一部分，给建模的人用第二部分。游戏里现在用灰橙色方块占位，模型做好后直接替换。

## 游戏里这台机甲是什么

- 主角召唤并驾驶的大型机甲，**高约 7.7 米**（主角身高的 4 倍），人形双足。
- 召唤时装甲部件从四周和空中飞来，脚先、头最后，一块块锁到机体上（约 1.3 秒）。
- 能力：双臂机炮 / 掌心光束、肩部导弹齐射、胸口主炮、背部和脚底推进器（可飞行）、能量护盾、落地踩踏。
- 两种视角：追尾视角，和头部座舱的第一人称视角。
- 配色建议与主角战衣统一：**深蓝灰机体 + 银白装甲板 + 青色发光线**，少量橙色警示色。想换风格只改提示词里的配色那一句即可。

---

## 第一部分：概念图提示词

所有提示词共用下面这段"设定"，放在每条的最前面，保证各张图是同一台机甲。

**共用设定（英文，直接粘贴）**

```
A 7.7-meter-tall humanoid piloted combat mech, heavy but athletic proportions, broad armored shoulders with built-in missile pods, thick forearms with integrated cannons, glowing circular main cannon in the center of the chest, compact armored head with a wide visor that is the cockpit window, large thruster pack on the back, thrusters in the soles of the feet, human-like joints at shoulders, elbows, wrists, hips, knees and ankles, hard-surface mechanical design with clearly separated armor plates over a dark inner frame. Color scheme: dark navy-gunmetal hull, pale silver-white armor plates, thin glowing cyan energy lines, small orange hazard accents. Clean sci-fi game art, not Iron Man, not Gundam, original design.
```

**共用设定（中文对照）**

```
一台 7.7 米高的人形有人驾驶战斗机甲，厚重但矫健的比例，宽大的装甲肩部内置导弹舱，粗壮的前臂内置机炮，胸口正中是发光的圆形主炮，紧凑的装甲头部带一条宽护目镜（即座舱窗），背部大型推进器背包，脚底有推进器，肩、肘、腕、髋、膝、踝为类人关节，硬表面机械设计，装甲板与深色内骨架清晰分离。配色：深蓝灰机体，银白装甲板，细的青色发光能量线，少量橙色警示色。干净的科幻游戏美术风格，不是钢铁侠，不是高达，原创设计。
```

### 1. 主设定图（定风格，先出这张）

```
[共用设定] Full body hero shot, three-quarter front view, standing in a 1950s New York street at dusk, a 1.8 m human standing next to its foot for scale, dramatic rim light, highly detailed concept art, 16:9.
```

### 2. 三视图（建模最重要的一张）

```
[共用设定] Orthographic character turnaround sheet: front view, side view, back view, all at the same scale and aligned on the same ground line, A-pose with arms 45 degrees down and legs slightly apart, flat neutral studio lighting, plain light grey background, no perspective distortion, no dramatic shadows, technical model sheet for 3D modeling.
```

要求出图的人：三个视图必须等高对齐、A 字站姿、无透视。出不齐就分三张单独出，每张加 `single orthographic front view`（或 side / back）。

### 3. 背面 3/4 视图

```
[共用设定] Three-quarter back view, full body, showing the back thruster pack, shoulder missile pod hatches and the back of the legs, neutral lighting, plain grey background.
```

### 4. 部件拆解图（对应召唤合体动画）

```
[共用设定] Exploded view diagram, all armor parts separated and floating apart but in their correct relative positions: head, upper chest, lower torso, pelvis, left and right shoulder pods, upper arms, forearms, hands, thighs, shins, feet, back thruster pack. Each part clearly isolated with a small gap, flat lighting, plain grey background, technical illustration.
```

### 5. 细节特写（每条单独出一张）

```
[共用设定] Close-up detail sheet of the head: front, side and three-quarter views, wide visor cockpit window, sensor antennas, the hatch seam where the pilot enters. Plain grey background.
```

```
[共用设定] Close-up detail sheet of one forearm and hand: integrated cannon barrel, palm energy emitter glowing cyan, articulated armored fingers, shown open hand and fist. Plain grey background.
```

```
[共用设定] Close-up detail sheet of the chest and shoulders: glowing circular main cannon in the chest, shoulder missile pods shown closed and open with missiles visible. Plain grey background.
```

```
[共用设定] Close-up detail sheet of one leg and foot: armored thigh and shin, knee joint mechanics, wide stabilizing foot, thruster nozzles in the sole shown from below. Plain grey background.
```

```
[共用设定] Close-up of the back thruster pack: main nozzles, folding stabilizer fins, shown idle and firing with cyan-white exhaust. Plain grey background.
```

### 6. 座舱内部（第一人称视角用）

```
First-person view from the pilot seat inside the head cockpit of a 7.7-meter combat mech, looking out through a wide visor window at a 1950s New York street far below, dark armored canopy frame around the edges of the view, holographic cyan HUD readouts, two control sticks at the bottom edge, compact and functional military interior, dark navy-gunmetal with cyan lights, 16:9.
```

### 7. 召唤合体分镜

```
[共用设定] Storyboard of four panels showing the summoning sequence: 1) a fully armored, helmeted hero in a dark suit (no visible face or skin) raises one arm, armor parts streak down from the sky; 2) feet and legs lock into place around the hero while the dark inner frame grows; 3) torso, arms and shoulder pods clamp on with sparks; 4) the head closes, visor lights up cyan, shockwave on the ground. Consistent design across panels.
```

### 8. 配色与材质板

```
[共用设定] Material and color callout sheet: swatches of dark navy-gunmetal painted metal, pale silver-white armor plate, black rubberized joint covers, glowing cyan emissive strips, orange hazard markings, bare steel at worn edges. Each swatch labeled, plus one small full-body view showing where each material is used.
```

---

## 第二部分：建模规格

### 最省事的做法：刚性分件，不用蒙皮

机甲是硬表面，每块装甲跟着一根骨骼动就行，**不需要刷权重**。游戏用的是 UE5 标准人形骨架，动画全部现成。

1. 参考骨架：`E:\RPG\SourceArt\Toon\SKM_Manny.fbx`（UE5 Manny，A 字站姿，身高约 1.9 米）。导入建模软件当参考。
2. 机甲按这个骨架的**关节位置**来摆：肩、肘、腕、髋、膝、踝、颈的转轴要和参考骨架的关节重合。体型可以比人壮很多（肩更宽、四肢更粗），但关节点不能挪。
3. 尺寸二选一，告诉我用的哪种即可：
   - 按参考骨架原尺寸建（约 1.9 米），游戏里放大 4 倍；
   - 按真实尺寸建（约 7.7 米，即参考骨架放大 4 倍）。
4. 拆成下面 18 个独立物体，按名字命名。左右对称的部件做一边镜像即可。

| 物体名 | 跟随的骨骼 | 内容 |
|---|---|---|
| `Mech_head` | head | 头部 + 护目镜座舱 |
| `Mech_spine_05` | spine_05 | 上胸（含胸口主炮） |
| `Mech_spine_03` | spine_03 | 腹部 / 下躯干，背部推进器背包也挂在这块或上胸 |
| `Mech_pelvis` | pelvis | 髋部 |
| `Mech_clavicle_l` / `_r` | clavicle | 肩甲 + 导弹舱 |
| `Mech_upperarm_l` / `_r` | upperarm | 上臂 |
| `Mech_lowerarm_l` / `_r` | lowerarm | 前臂 + 机炮 |
| `Mech_hand_l` / `_r` | hand | 手（可以做成握拳或半张开的固定姿势） |
| `Mech_thigh_l` / `_r` | thigh | 大腿 |
| `Mech_calf_l` / `_r` | calf | 小腿 |
| `Mech_foot_l` / `_r` | foot | 脚 + 脚底推进器 |

5. 相邻部件在关节处要互相遮挡（球形关节罩、重叠的护甲），这样关节弯曲时不会露缝。身体里面我会放一层深色骨架兜底。

### 面数和贴图

- 总面数 15 万三角面以内比较稳妥；项目开了 Nanite，高一些也可以。
- PBR 贴图：BaseColor、Normal、ORM（R 环境光遮蔽 / G 粗糙度 / B 金属度）、Emissive（青色发光线和主炮）。2 到 3 套 4K 材质即可，例如机体、装甲板、发光与细节。
- 发光部分单独画在 Emissive 里，游戏里可以让它在合体完成的一刻亮起。

### 交付

- 一个 FBX（或 .blend），所有部件在**组装好的 A 字站姿**下，各自是独立物体，名字如上表。
- 贴图文件夹。
- 放到 `E:\RPG\SourceArt\Mech\` 后告诉我，我来处理轴心、导入和替换占位方块。

### 可选

- 座舱内框：一个从驾驶位往外看的舱框模型（只需要围绕视野边缘的一圈），用于第一人称视角。现在是 HUD 上画的简易边框。
- 头像：一张机甲头部正面的方形渲染图，用作界面上的形态图标。
