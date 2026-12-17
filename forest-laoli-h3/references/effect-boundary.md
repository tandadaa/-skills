# 效果词执行边界：哪些光学效果文字驱动不了 + 效果词→物理量翻译表

> **定位**：只评估「改正文文字、不动 ComfyUI 节点、不后期」的前提下，H3 能执行什么。节点参数、后期调色、合成特效不在本表范围。
> **真机前提（2026-12-04 实测）**：本地 H3 Ref2VA、竖屏 928×1664、3 图配置。第 19 轮的虚化三层可见结果写法，机检 H35 WARN 消失、禁词全清，但成片里白傀肩、脸、身后石墙**全清晰**——**文本层过关 ≠ 成片生效**。这套配置下景深/虚化是独立硬关，文字单方面开不起来。
> **总原理**：H3 只执行「物理量在不在」（谁在哪、什么朝向、光从哪来、什么物在动），不执行镜头光学效果词（虚化、模糊、光晕、畸变）。想达到某个观感，先把观感翻译成物理量，再落字。

---

## 一、逐项判定表（能生效 / 条件生效 / 空转 / 反效果）

| # | 效果词（正文常见写法） | 判定 | 成片表现 | 等价物理量替代（正向例句） |
|---|---|---|---|---|
| 1 | 前景/背景虚化：`blurred foreground / out of focus / soft focus / bokeh / shallow focus` | **空转（当前配置硬关）** | 实测三层可见结果写法成片肩、脸、石墙全清晰；模型不做前后景清晰度差 | 纵深靠前中后景**实体分层**，不靠柔化：近景一件实体占画面边缘 `a bronze censer sits in the near foreground at the lower right`；主体在中景 `she stays in the middle ground`；后方写成平涂色块与压暗 `the wall behind her falls into plain dark stone`；要突出主体，镜行头给 `close-up` |
| 2 | 景深元词：`depth of field / focal plane / focus plane / depth of focus` | **空转（元词）** | 模型把它当摄影说明书，不产生光学结果；豁免风格句里出现也不保证出景深 | 同 #1：实体遮挡 + 前后景位置 + 光比；元词不进镜行正文（`h3-lexicon-cleanup.md §二`） |
| 3 | 焦点转移：`rack focus / the focus moves from … to …` | **条件生效** | 一镜限一次；前后景在构图里分得清时，视线/落点转移能被执行；不承诺光学柔化 | `her eyes stop on the black stone in front, then lift to his face`；前后两个落点必须在画面里有明确位置，禁只写 `focus shifts` 不给落点 |
| 4 | 动态模糊：`motion blur / motion smear / blur on movement / shutter drag / speed blur` | **空转偏反效果** | 模型不做快门拖影；这类词容易被当抖动、拖影瑕疵，边缘发毛；外部 negative 词表反向把 `motion blur` 当噪点抑制 | 速度感靠**位移幅度 + 时长量词 + 朝向**：`he turns within half a second, his shoulder cutting across the frame`；动感来自主体朝前方的位移与运镜幅度，不靠模糊拖尾 |
| 5 | 光晕/轮廓光：`bloom / halo / glow around the figure / lens flare / glowing rim / light bleeding` | **反效果** | 写高光柔化、光晕会把镜面、漆面、金属上的**整片反光删掉**（实测）；裸写 `glows` 还会让道具自发光（D25） | 轮廓分离靠**逆光一色差**：`he is backlit, his face one tone darker than the light behind him`；反光只留一条可见反光线 `the blade edge catches a thin white line of daylight`；禁在反光物上叠柔化/光晕词 |
| 6 | 抽象粒子：`particles / particle effects / magic dust / sparkles / floating embers` | **空转** | 抽象粒子名词不产生可见介质；`particles` 词根可能被随便补点东西 | 换成**可见介质实体**，写清是什么物、在哪、怎么动：`thin smoke crosses the beam, its cone visible` / `dust motes hang still in the light` / `steam rises from the cup`；介质物必须挂在一个光源或支撑物上 |
| 7 | 镜头畸变/规格：`fisheye / wide-angle distortion / anamorphic / tilt-shift / chromatic aberration / vignetting` | **空转** | 模型不换镜头、不改光学规格；透视与边缘压暗只能靠机位和光位 | 透视靠机位高度与距离：贴地 `on the ground`、齐胸 `at chest height`、齐颌 `at eye level`（`director-command.md` 机位高度条）；边缘压暗靠光位 `everything outside the lamp pool falls into deep shadow`，不写 `vignette` |
| 8 | 高光柔化：`soften the highlight / soft glow on the surface / diffused reflection` | **反效果** | 作用在反光物上的柔化词会把反光整片删掉 | 区分两种 `soft`：**光质**可写（`soft light` 指硬/软交界，合法）；**反光柔化**不写。要反光弱，写材质本色与朝向 `the jade pendant, pale green, turned toward the window` |

> **判读口径**：判定以本地 3 图 Ref2VA 竖屏真机为准；换配置（图数、画幅、节点模型）后某条可能变化，按 §四 验证方法重测，不凭外网词表下结论。

---

## 二、效果词 → 物理量翻译表（想达到什么观感，就写什么物理量）

| 想达到的观感 | 失效写法（别进正文） | 可执行物理量（正向落字） |
|---|---|---|
| 突出主体、把背景压下去 | 浅景深 / 背景虚化 / bokeh | 镜行头 `close-up`；近景一件实体遮挡；主体受光、后方压暗成平涂色块；前后景位置写清 |
| 速度感、紧张感 | motion blur / speed blur / 拖影 | 位移幅度 + 时长量词（`within half a second`）；主体朝前方移动；运镜幅度给距离+时长（`sliding forward 12 cm over three seconds on a rail`） |
| 人物从背景里分离出来 | halo / bloom / glowing rim / 轮廓光 | 逆光 + 一色明暗差；一条材质反光线；背景压暗 |
| 空气感、贵气 | particles / magic dust / 氛围粒子 | 具体介质物（烟/尘/蒸汽）+ 穿过光束 + 位置；介质挂在光源上 |
| 画面边缘聚焦中心 | vignetting / 暗角 | 灯池内亮、池外压暗的光位句；主体放在亮处 |
| 广角张力 / 压迫透视 | fisheye / wide-angle distortion / 畸变 | 低机位近距仰拍（贴地/齐胸高度）+ 主体靠近镜头 |
| 反光物质感 | 柔化反光 / 光晕 / 受光发亮 | 材质本色 + 朝向 + 一条细反光线；谁转动了它、朝向哪里 |

---

## 三、触发器（当…→做…，配反例）

1. **当**稿子里出现虚化/景深/失焦词，想让背景柔下去 **→ 做**：删掉光学词，换成实体前景 + 前后景位置 + 光比压暗；**反例**：`shallow depth of field, the background softly blurred`（成片全清晰，词白写）。
2. **当**要速度感 **→ 做**：给位移幅度、时长量词、朝向；**反例**：`fast motion with motion blur`（拖影发毛，速度感没出来）。
3. **当**要人物轮廓从背景里跳出来 **→ 做**：逆光一色差 + 一条反光线；**反例**：`a glowing halo around her shoulders`（反光被整片删掉，肩膀平成一片）。
4. **当**要空气介质 **→ 做**：写具体介质物（烟/尘/汽）及其位置与运动；**反例**：`particles floating in the air`（抽象粒子空转）。
5. **当**要边缘压暗或广角透视 **→ 做**：光位压暗 / 机位高度与距离；**反例**：`vignette` / `fisheye distortion`（模型不换镜头，词不产生结果）。
6. **当**机检禁词清完、H35 WARN 消失 **→ 不代表**效果已生效；必须按 §四 抽帧核对成片物理量。

---

## 四、验证方法（能出片才算数）

1. **控制变量**：同一份稿只改效果词有无，跑两版对比；不要一次同时改光位、前景、机位，否则分不清是哪条起的作用。
2. **抽首中尾三帧**，逐项核对：
   - 前后景有没有可见的清晰度/明暗/位置分层（没有 = 虚化空转）；
   - 动体边缘有没有异常拖影、发毛（有 = 动态模糊反效果）；
   - 反光物上还留不留着那条反光线（反光整片消失 = 柔化反效果）；
   - 暗部是压暗的色块还是死黑/灰；
   - 空气里有没有可指认的介质物（烟/尘/汽），不是抽象亮点。
3. **文本层不算数**：禁词清零、H35 过、格式满分都只是稿子合格；观感是否成立只看抽帧物理量。
4. **配置变更重测**：图槽张数、画幅、节点模型换了之后，本表判定要重新抽帧确认，不沿用上一版结论。

---

## 五、与既有规则的分工

- 虚化/焦点词根清洗与三层可见结果写法：`h3-lexicon-cleanup.md §二·补`（本表补「当前配置硬关、不承诺成片生效」的实测结论）。
- 氛围六件套（光位/介质/前景/材质高光）：`atmosphere-and-light.md §二`。
- 机位物理高度与光比落差：`director-command.md` 五条导演改写律。
- 道具自发光反效果：`diagnose.md D25`；光学效果词整体空转/反效果：`diagnose.md D55`。
