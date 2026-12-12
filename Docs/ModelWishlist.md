# 全游戏建模清单 + 概念图提示词

按优先级排。每一项写了：现在游戏里用的是什么、需要什么、出图提示词、建模要求。
巨型机甲单独在 `MechModelBrief.md` 里，这里不重复。

## 统一风格（每条提示词前都加这一段）

城市是 1950 年代的纽约，所以整体走"复古未来"：主角和敌人的科技感是 50 年代想象中的未来，和街景放在一起不突兀。

```
Retro-futuristic sci-fi set in 1950s New York, clean stylized-realistic game art, readable silhouettes, hard-surface details with rounded 1950s industrial shapes, slightly worn materials, original design, no existing franchise characters or logos.
```

三视图类的提示词统一加这一句（建模必需）：

```
Orthographic turnaround sheet: front, side and back views at the same scale on one ground line, A-pose with arms 45 degrees down, flat neutral studio lighting, plain light grey background, no perspective, technical model sheet for 3D modeling.
```

## 全游戏不出现真人

所有角色都不做真人的脸、皮肤和头发，避免写实人物和机器人、机甲放在一起显得割裂：
主角全身包在战衣和头盔里；敌人和市民都是机器人。每条角色提示词里都已经带了这条限制。

## 通用建模要求（人形角色）

- 骨架：UE5 标准人形骨架（参考文件 `E:\RPG\SourceArt\Toon\SKM_Manny.fbx`），A 字站姿，关节位置对齐。这样现有的走跑跳、格斗、受击、死亡动画全部直接能用。
- 主角的战衣是软质的，需要蒙皮（刷权重）；硬壳机器人可以像机甲一样做成按骨骼分件的刚性部件，不用刷权重。
- 贴图：BaseColor、Normal、ORM（R 遮蔽 / G 粗糙 / B 金属）、Emissive。
- 交付：FBX + 贴图，放到 `E:\RPG\SourceArt\<名字>\`，我来导入。

---

## 第一优先：每一秒都在看的东西

### 1. 主角 Paragon

- 现在：UE 自带的人形模特，身上是程序画的战衣贴图，没有自己的脸和体型。
- 需要：一个完整的主角模型。巨人形态直接用同一个模型放大，不用另做。
- 面数 4–6 万三角面，4K 贴图 2 套（身体、头部）。

主设定图：

```
[统一风格] Full body concept art of an original superhero, athletic build, fully covered from head to toe with no exposed skin and no visible face, sleek dark navy and charcoal tech suit with segmented flexible armor panels, pale silver-white gauntlets and boots, thin glowing cyan energy lines along the chest chevron, forearms and outer legs, a diamond-shaped cyan emblem on the chest, full-face helmet with one wide glowing cyan visor and a pale crest line over the top, web-shooter devices on both wrists, confident standing pose, three-quarter front view, 1950s New York rooftop at dusk.
```

三视图：

```
[统一风格] The same superhero, fully covered with no exposed skin and no visible face: dark navy and charcoal tech suit, silver-white gauntlets and boots, glowing cyan trim lines, diamond chest emblem, full-face helmet with a wide cyan visor, wrist web-shooters. [三视图那一句]
```

头部和手部特写：

```
[统一风格] Detail sheet of the hero's helmet: front, side, three-quarter and back views, wide cyan visor, pale crest line, panel seams, neck seal. Second row: gauntlet and wrist web-shooter device, open hand and fist. Plain grey background.
```

### 2. 敌人：APEX 机器人（3 种）

- 现在：三种都是染成深色的人形模特，只靠大小和胸口灯的颜色区分。
- 需要：三个一眼能分清的轮廓。都用标准人形骨架；硬壳机器人可以做成刚性分件。
- 每个 2–3 万三角面，2K–4K 贴图 1 套。出手前头顶会有红色警示，所以眼部或胸口留一块能发红光的区域。

士兵（近战，数量最多，中等体型）：

```
[统一风格] Humanoid combat robot foot soldier, human height, slim riveted steel body with rounded 1950s appliance-like shapes, dark gunmetal plating, single horizontal red glowing eye slit, exposed piston joints at elbows and knees, heavy armored fists for punching, a small glowing orange-red light in the chest, factory stencil markings "APEX". [三视图那一句]
```

枪手（远程，较瘦，手臂就是枪）：

```
[统一风格] Humanoid ranged combat robot, human height, lighter and thinner than a foot soldier, right forearm replaced by a retro ray-gun rifle with cooling fins and a glass tube, left hand normal, antenna and targeting scope on the head, dark gunmetal plating with yellow warning stripes, single yellow glowing eye lens, yellow chest light. [三视图那一句]
```

重装兵（比人高 30%，很宽，砸地攻击）：

```
[统一风格] Heavy humanoid assault robot, 30 percent taller than a human and twice as wide, massive rounded shoulders, oversized hammer-like forearms for ground slams, short thick legs, small armored head sunk between the shoulders with a red visor slit, thick black-and-steel boiler-plate armor, exhaust stacks on the back, glowing red chest furnace. [三视图那一句]
```

### 3. 巨型机甲

见 `MechModelBrief.md`。

---

## 第二优先：让世界像样

### 4. 市民机器人（代替行人）

- 现在：染色的人形模特在街上走，打起来会逃跑。
- 需要：4 个民用机器人循环使用，之后靠换色增加变化。要和 APEX 一眼分得开：市民机器人圆润、浅色、暖色灯；APEX 棱角、深色、红灯。
- 标准人形骨架，硬壳，可以做成按骨骼分件的刚性部件。每个 1–1.5 万三角面（街上同时有二十多个），2K 贴图。

```
[统一风格] Character lineup of four friendly civilian service robots living in 1950s New York, human height and humanoid proportions, rounded enamel-painted bodies like vintage appliances and cars, soft warm amber eye lights, no human faces or skin: 1) an office-clerk robot in cream and chrome with a painted-on tie and a hat-shaped head dome; 2) a shop-assistant robot in pastel mint with an apron-shaped front plate; 3) a dock-worker robot in faded yellow with broad shoulders and a flat cap-shaped head plate; 4) a newspaper-delivery robot in sky blue with a satchel compartment on the hip. Clearly different silhouettes, non-threatening. [三视图那一句，每个单独出一张]
```

### 5. 敌人空投舱（增援出现的方式）

- 现在：增援小队直接凭空出现在远处。
- 需要：一个从天上砸下来、舱门打开放出机器人的空投舱。静态模型即可，舱门单独做成一个物体方便我做开门动画。
- 1.5 万三角面以内。

```
[统一风格] Robot drop pod, a 3-meter-tall teardrop-shaped steel capsule with retro rocket fins, scorched heat-shield base, three door panels that fold outward like petals, red warning lights, "APEX" stencil, shown closed in flight and open on the ground with an empty interior rack for four robots. Front, side and top views plus an open view. Plain grey background.
```

### 6. 机甲导弹和敌人子弹

- 现在：发光的小球和光束。
- 需要：很小的两个模型，几百面即可。

```
[统一风格] Small prop sheet: 1) a short stubby missile with four fins and a cyan glowing exhaust ring, navy and silver; 2) a red-orange energy bolt projectile shaped like an elongated teardrop. Side and three-quarter views, plain grey background.
```

### 7. 能量飞盘

- 现在：用的是旧盾牌（红白蓝圆盾），和主角不搭。
- 需要：一个直径约 60 厘米的能量盘。

```
[统一风格] A thrown energy disc weapon, 60 cm across, thin dark navy metal ring with a hexagonal cyan energy field stretched inside it, three small silver emitter nodes on the rim, shown front, side and three-quarter views, plain grey background.
```

---

## 第三优先：有了更好，没有也能玩

### 8. 敌方据点 / 首领

目前没有首领战和据点，只有满街刷的小队。如果要加目标感：

```
[统一风格] A giant APEX command robot boss, 12 meters tall, hunched four-legged walker body with a rotating turret head, large red cyclops lens, two crane-like arms ending in claws, smokestacks, armored belly hatch that opens to release smaller robots, heavy riveted steel painted black with red stripes. [三视图那一句]
```

```
[统一风格] An APEX robot outpost built in a 1950s New York street: a steel antenna tower with a glowing red beacon, sandbag-like metal barricades, a generator with thick cables, two robot charging racks. Three-quarter view and top-down layout view.
```

### 9. 机甲座舱内框

第一人称视角时围在画面四周的舱框。现在是界面上画的四个黑角。提示词在 `MechModelBrief.md` 第 6 条。

### 10. 蛛丝与发射器

蛛丝现在是一根发光的线，属于特效而不是模型，不用出图。腕部发射器已经包含在主角模型里。

---

## 不需要做的

- 城市建筑、街道、路灯、长椅、广告牌、车辆：1950s NYC 资源包里都有。
- 木箱：包里有，现在用的是引擎自带方块，我可以直接换成包里的。
- 界面图标和头像：我这边用程序画；模型做好后我会重新渲染头像。

## 建议的出图顺序

1. 主角主设定图 → 定下整体风格，后面每张都拿它当风格参考图。
2. 主角三视图、机甲三视图。
3. 三种敌人的三视图。
4. 市民机器人、空投舱、小道具。
