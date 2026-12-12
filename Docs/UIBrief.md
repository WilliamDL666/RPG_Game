# 界面（UI）重做：概念图提示词 + 素材规格

现在的界面全是代码画的线框和色块，所以显得简陋。重做的路线：先出整屏效果图确认观感，再按部件出素材，我把界面改成用贴图拼。

## 风格：现代科幻全息（已选定）

深蓝半透明玻璃面板、青色细光边、切角、少量银白和橙色点缀，和主角战衣统一。
下面每条提示词都已经带上了这段风格描述，可以整条直接复制。

---

## 第一步：整屏效果图（先出这几张）

### 1. 战斗 HUD 整屏

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. Full-screen 16:9 in-game HUD mockup for a third-person superhero action game, gameplay view of a hero in a dark navy suit on a 1950s New York street shown dimmed behind the UI. Layout: top-left a hexagonal hero portrait with a health bar and a segmented energy bar; below it a compact objectives list with three checkbox lines; top-center a small mode banner and district name; top-right a circular minimap with building footprints, red enemy dots and a player arrow; center a small four-bracket crosshair; bottom-center four large ability buttons in a row labeled Q, E, R, T with icons, circular cooldown rings and one gold ultimate button with a charge ring; bottom-left a small status readout with speed and altitude; bottom-right a form selector with three small portraits labeled Human, Mech, Titan; left-middle a combo counter "x10"; floating damage numbers and a thin enemy health bar with a red exclamation warning above one enemy. Consistent style, readable at 1080p.
```

### 2. 能力选择菜单整屏

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. Full-screen 16:9 power loadout menu for a superhero game over a dimmed, blurred game view. Title "POWERS" top-left with one line of instructions. A grid of eleven power cards in four columns, each card with a hexagonal icon, power name, a two-line description, cooldown and energy cost, a colored category stripe (red for web, purple for time, cyan for energy, gold for form), and a small key badge on equipped cards; one card highlighted as selected with a gold frame. Below the grid a row of four large key slots labeled Q, E, R, T each showing its equipped power. Consistent style, readable at 1080p.
```

### 3. 机甲座舱视角整屏

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. Full-screen 16:9 first-person cockpit HUD of a giant mech, looking down a 1950s New York street from 7 meters up, dark canopy struts framing the corners of the view, a central targeting reticle with horizon lines, weapon readouts for missiles, cannon and shield, an armor integrity bar, energy gauge, altitude and speed tapes on the sides, a small radar. Consistent style with the main HUD.
```

### 4. 标题画面 + 暂停菜单

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. Full-screen 16:9 title screen for a superhero open-world game called "HEROVERSE": a hero in a dark navy suit with a glowing cyan visor crouched on a rooftop edge above 1950s New York at dusk, large logo top-left, a vertical menu on the left: Continue, New Game, Powers, Settings, Language, Quit, with one item highlighted.
```

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. 16:9 pause menu overlay over a dimmed game view: centered panel with Resume, Powers, Controls, Settings, Language toggle (中文 / English), Quit to Title, plus a controls reference list on the right side.
```

---

## 第二步：部件素材（风格定了再出）

每条都要求：**正面平视、纯色背景（纯黑或纯绿，方便抠图）、部件之间留空隙、不要透视、不要文字**（文字由游戏渲染，才能中英文切换）。

### 5. 面板与边框

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. UI asset sheet, each element separated with clear spacing on a plain solid black background, flat front view, no perspective, no text or letters, crisp edges, game-ready. Panel frames: one large rectangular panel, one wide short banner, one small tooltip panel, one card frame in normal, hovered and selected states, one hexagonal portrait frame in active and inactive states, one circular minimap frame with a north marker notch.
```

### 6. 血条、能量条、冷却环

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. UI asset sheet, each element separated with clear spacing on a plain solid black background, flat front view, no perspective, no text or letters, crisp edges, game-ready. Bars and gauges: an empty health bar frame and its separate red fill, an empty segmented energy bar frame and its separate cyan fill, an orange rage fill variant, a thin enemy health bar frame and fill, a circular cooldown ring in empty and full states, a gold ultimate charge ring in empty and full states.
```

### 7. 能力按钮与键帽

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. UI asset sheet, each element separated with clear spacing on a plain solid black background, flat front view, no perspective, no text or letters, crisp edges, game-ready. Ability button set: a large hexagonal button base in four states (ready, cooling down, not enough energy, ultimate ready with gold glow), a small blank key-cap badge, a small blank gamepad button badge, a selection highlight glow.
```

### 8. 能力图标（19 个）

风格要一致，白色或单色线条，方便游戏里染色。分两张出，每张一行排开。

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. Icon set, simple bold single-color white glyphs on plain black background, consistent line weight, no text, evenly spaced in a grid: 1 a spider web with a pulling arrow; 2 a diagonal dash arrow with speed lines; 3 a full spider web; 4 a web bursting outward; 5 a clock face with a pause symbol; 6 a muscular giant figure with raised arms; 7 a mech robot head with a visor; 8 a spinning disc with a curved motion trail; 9 concentric shockwave rings on the ground; 10 a dotted line ending in an arrow for teleport; 11 a palm firing a beam.
```

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. Icon set, same style: 12 three missiles rising; 13 triple chevron thrust arrows; 14 a hexagon inside a circle energy shield; 15 a chest cannon firing a wide beam; 16 a fist smashing the ground with cracks; 17 a charging shoulder with an arrow; 18 two hands clapping with shock arcs; 19 a lightning bolt rage symbol.
```

### 9. 准星、标记、小元素

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. UI asset sheet, each element separated with clear spacing on a plain solid black background, flat front view, no perspective, no text or letters, crisp edges, game-ready. Small HUD elements: a four-bracket crosshair, a hit-marker X, a diamond objective waypoint marker, a red exclamation attack warning, an off-screen threat arc, a player arrow for the minimap, an enemy dot, a checkbox empty and checked, a combo counter backing plate, a location pin.
```

### 10. 形态头像（3 张）

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. Three hexagonal portrait illustrations, bust shots on dark gradient backgrounds: 1 a hero in a dark navy helmet with a wide glowing cyan visor; 2 the armored head of a giant navy-and-silver mech with a cyan visor cockpit; 3 the same hero helmet seen from below at a towering giant scale with a cyan aura. Consistent lighting and style.
```

### 11. Logo

```
Sleek modern sci-fi holographic game UI, dark translucent navy glass panels with soft blur, thin cyan light edges, angular chamfered corners, small silver-white accents and a sparing warm orange highlight color, generous spacing, crisp minimal iconography, premium AAA action-game look. Game logo design for "HEROVERSE", bold custom lettering, a diamond emblem replacing or sitting behind one letter, cyan glow accents, shown on dark and on light backgrounds, plus a small square emblem-only version for an icon.
```

---

## 字体

AI 出的图里文字不能直接用，字体要单独定，并且需要能免费商用、同时覆盖中英文：

- 中文：思源黑体（Noto Sans SC），标题用粗体。
- 英文标题和数字：Rajdhani 或 Orbitron。正文英文直接用思源黑体自带的拉丁字母即可。

选好后把 .ttf / .otf 放到 `E:\RPG\SourceArt\UI\Fonts\`。

## 交付给我的东西

1. 选定的整屏效果图（第 1–4 条），我按它来排版。
2. 抠好的部件：**透明背景 PNG**，一个部件一个文件。面板和边框尽量四角和边可以拉伸（九宫格），条类的"框"和"填充"分开。
3. 图标：256×256，白色、透明背景，一个图标一个文件。
4. 头像：512×512。
5. 全部放到 `E:\RPG\SourceArt\UI\New\`，文件名随意，我来对应。

如果没人抠图，只给整屏效果图也行：我照着效果图用代码和现有图标尽量还原，但质感会比用真实素材差。
