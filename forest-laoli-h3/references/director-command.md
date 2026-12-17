# 导演指令：把「画面里有什么」写成「摄影机怎么拍」

> 病因来自成片拉片取证：一部 28 分钟 AI 生成长片（1920×1080、30fps、前 180 秒 66 个切点 / ASL 2.67s），画面有明显「电影感」，而我们自己格式满分的稿子出来是平光片。
> 差距不在格式，在**写作层级**：我们写的是场面，人家写的是拍摄。
> 本文只管**落字**。选档仍归 `camera-four-axis-h3.md`，格式归 `h3-format.md`。

---

## 一、病灶：我们写的是场面，不是拍摄

拿一份格式满分、机检 0/0 的合格稿举证（`[Shot 1]` 原文）：

```
Wide shot, 45-degree side angle, static; inside <Subject 3>, <Subject 1> stands in the doorway
on the left with a handkerchief held in her right hand, <Subject 2> sits behind the desk on the
right with his head down over a letter, a single oil lamp on the desk throws warm light from the
right side of the room, the bookshelf stands dark behind him.
```

这段话**没有一处是错的**，机检也挑不出毛病。但它交付给 H3 的是四件事：景别、水平角、谁在哪、有个灯。

H3 拿到这四件事，只能给出**平均答案**：标准人眼高度、均匀布光、无前景、无纵深。

对比人家成片的同一类镜头（开场第 0 帧）写出来应该是什么：

```
The camera sits on the wet asphalt, the puddle filling the bottom third of the picture, its
surface holding a broken reflection of the bridge; two figures stand thirty meters out, small
against the concrete span, their outlines the darkest thing in the frame; the sky is the only
light source and it is flat and grey, so nothing casts a shadow and the far treeline dissolves
into the same grey.
```

差别不在词多词少（两段都是 60 多词），在**问的问题不同**：

| 我们问 | 人家问 |
|---|---|
| 画面里有什么 | 摄影机放在哪、多高、多远 |
| 光从哪来 | 光落在哪、哪里黑、差多少 |
| 人站在哪 | 画面最近处是什么、中景是谁、远景是什么 |
| 她做了什么 | 她的重心怎么移、哪里先接触、反作用往哪去 |

**一句话**：H3 同时干「演员」和「摄影」两份活。我们只给了演员指令（谁、在哪、做什么），没给摄影指令（机位、光、景深、构图）。所以它演得对，但拍得平。

---

## 二、五条改写律

### 律 1 · 机位必须有物理高度

八档表里的「平视 / 微仰 / 微俯」只有三档，且六档都落在平视，写出来全场一个高度。**换成身体刻度**：

| 高度词 | 画面效果 | 什么时候用 |
|---|---|---|
| `on the ground` / `at ankle height` | 地面压满下半屏，人物变巨物 | 开场、威胁、巨物、摔倒 |
| `at knee height` | 仰视，腿长，压迫 | 逼近、权力差、走来的瞬间 |
| `at waist height` | 轻微仰视，最接近「被推着走」的体感 | 跟拍、动作段 |
| `at chest height` | 中性偏仰，对话主力 | 常规对话 |
| `at eye level` | 平等，最安全也最平 | 摊牌、对视、只在这一刻用 |
| `above head height` / `at ceiling` | 俯视，人被压小 | 孤立、失败、被围 |

写法进分号前：`the camera sits at knee height two meters from the doorway, angled 45 degrees to her left`。

**高度是免费的情绪**：同一个「她抬头」，齐胸拍是倔强，过头顶拍是绝望。不写高度，H3 一律给齐胸。

### 律 2 · 光要写「落差」，不是写「光源」

现在写 `a single oil lamp throws warm light from the right` —— 只交代了光源，没交代结果，出来是「整体微暖」。

**必须写出三件事**：唯一光源是谁、亮部到什么程度、暗部黑到什么程度。

| 旧写法 | 导演写法 |
|---|---|
| `warm light from the right side` | `the lamp is the only source; her right cheek is bright enough to show skin texture, her left side falls to near-black, the wall behind her disappears` |
| `bright room` | `daylight floods the window and the interior sits two shades darker than the glass` |
| `moody lighting` | `one hard pool of amber light on the floor; everything outside the pool is unlit` |
| `soft light` | `the light comes through a wet window, so it has no edge and nothing in the room casts a shadow` |

**禁写档数**（`-2 stops`、`f/2.8`、`35mm` 是工程词，H8/H13 拦），**只写看得见的结果**（`near-black`、`disappears`、`two shades darker`、`no edge`）。

**关键：光是镜级的，不是段级的。** 铁律 21 的段首六件套只管「这一场的光环境」；具体每一镜，主光方向随摄影机走——正打她顺光、反打他逆光。全段共用一个段首光位，等于一场戏只打了一盏灯。

判据：**同一段里，正打和反打的光位描述不该是同一句。** 反打时写 `the window is now behind him, his face in shadow, the rim of his ear lit`。

### 律 3 · 画面最近处必须有东西（前景）

平片的第一特征是「没有前景」：人站中景、背景在后、画面像贴在墙上。

有前景 = 三层（前 / 中 / 远），无前景 = 一层。**这一条几乎不花词**：

| 旧 | 新 |
|---|---|
| `she stands in the doorway` | `a wooden door frame fills the left edge; she stands in the opening beyond it` |
| `the truck on the road` | `wet asphalt and a puddle fill the bottom third, the truck small above the water line` |
| 无 | `the near shoulder of a man fills the lower right corner, out of focus` |

**什么可以当前景**：门框、窗框、肩膀、后脑勺、桌角、草叶、雨丝、水洼、玻璃反光、车辆 A 柱、帘子边。

**注意别撞机检**：前景物体不写 `<Subject N>` 标签（会变成第二个主体），只写无名的可见实体（`a wooden door frame edge`）；`blurred + 抽象物` 不当前景（见 `effect-boundary.md` §1）。

### 律 4 · 动作写物理链，不写结果

`she walks three steps to the front of the desk and sets it down` —— 三个「结果」。H3 对结果只给一个定格姿势，对过程才给连续动作。

| 旧（结果） | 新（物理链） |
|---|---|
| `she sets the handkerchief down` | `her hand comes down, the cloth flattens on the wood, her fingers stay flat for a beat, then lift` |
| `he falls off the truck` | `his boot leaves the step, his weight tips forward, his shoulder hits the road first, then he slides` |
| `she turns around` | `her hips turn first, her shoulders follow, her hair swings across her cheek and settles` |
| `he sits down` | `his knees bend, his weight goes back, the chair takes him with a short scrape` |

**判据**：能不能数出「几个身体部位依次变化」。数得出 = 有物理链；只有一个动词 = 只有结果。

**上限**：单镜动作链 ≤2 个动作（见 `camera-four-axis-h3.md §六`），物理链是「把 1 个动作拆成 3 个身体变化」，不是加动作。

### 律 5 · 相邻两镜，观众的站位必须变

八档表档 2（`Medium shot, 45-degree side angle, static`）是对话主力，结果是四镜同一个 45° 平视——观众站在一个位置看完整场，像幻灯片。

**硬判据**：一段内如果所有镜头的「水平角 + 高度」完全相同，这段不合格。至少相邻两镜在一个坐标上不同。

| 旧 | 新 |
|---|---|
| 四镜全 45° 平视 | 镜1 贴地仰 / 镜2 正后 45° 齐胸 / 镜3 侧面齐眼 / 镜4 过肩齐胸 |
| 只靠景别推近变化 | 景别推近只在「同一情绪内部推进」时用；**换情绪必换站位** |

**省力做法**：换嘴切镜时，正打用 `at chest height, 45 degrees to her left`，反打用 `at chest height, 45 degrees to his right, the window behind him` —— 一句话同时换了水平角和光位，两个坐标都变。

---

## 三、词预算：不是加字，是换字

单镜 ≤70 词是硬约束（H23 >75 WARN、H25 >100 FAIL）。上面五条全塞进去必超。**必须先删后加**。

**可删的（不产生任何画面）**
- 抽象评价：`beautiful / cinematic / dramatic / intense / moody / atmospheric`
- 心理结论：`she looks sad / he seems angry / with a complex expression`
- 冗余形容词：`a beautiful young woman`、`the wooden wooden desk`
- 每镜重复的维持句之外的第二遍环境描述

**必留的（唯一产生画面的）**
- 机位高度与距离
- 光的三件事（唯一源 / 亮部 / 暗部）
- 一处前景
- 动作的物理链

**每镜最多带 3 个要素**，按优先级取：

1. 机位高度 —— 必带
2. 前景 —— 进新空间、外景、第一镜必带；反打可省
3. 光比 —— 有明确主光时必带
4. 物理链 —— 有动作时必带
5. 换位 —— 靠相邻镜对比实现，不额外占词

**换算示范（同一镜，58 词 → 68 词，信息量翻倍）**

旧：
```
[Shot 2] At 00:03.000, the camera cuts to a medium shot, 45-degree side angle, the camera
slides forward 12 cm over three seconds on a rail; she walks three steps to the front of the
desk and sets the handkerchief down on the bare wood, her fingers staying on the cloth for a
beat before she pulls her hand back.
```

新：
```
[Shot 2] At 00:03.000, the camera cuts to chest height three meters back, 45 degrees to her
left, sliding forward 12 cm over three seconds on a rail; the near desk corner blurs across
the lower right; she steps into the lamp light, her weight rolling onto the front foot each
step, then her hand comes down, the cloth flattens on the wood, her fingers staying flat for
a beat.
```

多了：高度（chest height）、距离（three meters back）、前景（near desk corner）、光比（steps into the lamp light）、物理链（weight rolling onto the front foot）。
少了：`medium shot`（被高度+距离替代）、`on the bare wood`（被 `flattens` 替代）、`before she pulls her hand back`（收在 `staying flat` 的余味上）。

---

## 四、三个场景的完整镜行

### 4.1 外景动作（低机位 + 前景 + 扬尘）

```
[Shot 1] The camera sits on the ground at the edge of the asphalt, a puddle filling the bottom
third, its surface shaking with each impact; thirty meters out a white container truck comes
through the rain, its front wheels throwing up a sheet of grey water, the treeline behind it
already swallowed by the same grey.
```

### 4.2 室内对话（正反打，光位随人翻转）

```
[Shot 1] The camera is at chest height two meters from the desk, 45 degrees to her left, the
near edge of the desk dark across the lower frame; the window is behind her and it is the only
light, so her hair burns at the rim while her face stays half in shadow.

[Shot 2] At 00:02.400, the camera cuts to the reverse, at chest height two meters back, 45
degrees to his right; the window is now behind him, his face in shadow, the rim of his ear lit,
his eyes the only thing catching the light.
```

### 4.3 特写情绪（贴脸 + 光斜切 + 微动）

```
[Shot 3] At 00:06.100, the camera is a hand-span from her cheek, level with her chin, holding
still; a single lamp from her right cuts across her face so the left side of her jaw goes black,
one strand of hair moving against her cheek, her pupils pulling tight, her lips parting with
the breath going out of her.
```

---

## 五、出稿自检五问（每镜过一遍）

1. 这一镜**摄影机多高**？写了「平视」等于没写。
2. 这一镜**哪里黑**？只写了光、没写暗部，就是平光。
3. 画面**最近处**有东西吗？没有就是一层纸。
4. 动作能**数出三个身体部位**吗？数不出就是只有一个结果。
5. 跟上一镜比，**观众的站位**换了哪个坐标？

五问全过、机检 0 FAIL，才叫「格式对且拍得好看」。只过机检，只是「格式对」。
