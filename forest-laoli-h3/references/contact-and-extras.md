# 双人肢体接触与背景路人（Contact & Extras · 第 23 轮补）

> **适用**：两人之间有身体/手部接触（递物、指物、扶肩、抓腕、牵手、拥抱、推搡、格挡、挽臂），或画面里出现背景路人/群演。
> **定位**：单人手部高危见 `motion-verbs.md §七`；本文件只管**两人之间**的接触与背景人影。单人多指、多手多道具仍走 D30 / D52。
> **口径纪律**：正文只写正向物理量；排除项（多指、融合、复制脸）一律走 negative 字段，不进正文（C5 / H13）。

---

## 一、为什么双人接触是比单人手更弱的区

单人手已经是各模型最弱部位；**两人贴近、接触、叠加**时再叠一层 attribute merge：

- 两手在同一帧叠加 → 粘连、穿模、手位互换、长出第三只手；
- 两身贴近 → 头发/衣服颜色互渗，轮廓融成一团；
- 接触过程被演成持续体 → 模型自己补纠缠微动。

外部多源一致（Sora 2 / Veo 3.1 / Kling / Hailuo / Seedance，2026-06~11）：握手、拥抱、递物这类**两人接触**的失败率显著高于单人动作；纠缠型接触（十指相扣、紧抱、贴身推搡）在视频模型上仍是 coin flip，优先用静态定姿图 + I2VA，不要让视频模型从文字凭空发明接触姿势。

---

## 二、接触风险分级

| 级别 | 接触类型 | 投喂策略 |
|---|---|---|
| **低风险** | 隔物递接（信封/杯子/纸在中间）、指同一物件、并肩站立、错身而过 | 可在一镜内写，接触点挂具名物件 |
| **中风险** | 扶肩、抓腕、拉衣袖、牵手（松握）、挽臂 | 写清身份+方向+落点；接触镜 ≤2s；能切两拍就切 |
| **高风险** | 拥抱/紧抱、十指相扣、贴身推搡/格挡、搂腰、面对面贴身纠缠 | **先出静态定姿参考图再 I2VA**；正文只写小幅余韵（轻晃、手臂收紧一次）；不写纠缠过程；必要时拆两镜 |

> 判据一句话：**接触点离得越近、叠得越久、手指越纠缠，风险越高。**

---

## 三、双人接触六条物理写法

### 1. 身份与方向先行，禁无归属并列句

✗ `the two people hug` / `they hold hands`（无归属并列 → 融合混色，同 D01 并列主体句式的双人版）。

✓ 先定谁、哪只手、落到对方哪里：

```
<Subject 1> lifts her right hand and closes it around his wrist; his left shoulder stays angled toward her.
```

每个接触动词前都要有具名主语；两人同框时每个动作各带各的主语（中文省主语，英文必须补，见 `prompt-syntax.md` 中文转英文四坑）。

### 2. 接触点优先挂具名物件，不手叠手

递物/交接让物件留在两手之间，两手不直接叠加：

```
✓ the envelope lies between their hands, her fingers let go and his fingers close over it
✗ their hands meet and pass the paper between them
```

抓腕/扶肩/挽臂写清落点：`her hand rests on his upper arm`，不写 `she touches him`。

### 3. 纠缠型接触降级为结果态，或拆两拍

- **拥抱/紧抱**：先在资产层出一张两人定姿静态图（手臂位置、两张脸都对），再用 I2VA 只演小幅余韵（`their shoulders settle once, her hair shifts`）；正文不写"抱上去"的过程。
- **递物拆两镜**：前镜 A 松手在前，后镜 B 接手在后，用切镜把两手叠加帧分开；不要在一镜里完成交接全过程。
- **持续体改完成态**：`holding each other` ✗ → `their arms are around each other, settled` ✓（停手用完成态，见 `motion-verbs.md §三`）。

### 4. 接触镜景别放宽、时长压短

- 接触点占画 ≥10% 才保得住；手部微距纠缠 = 多指融合高危（同 `prop-visibility-budget.md` 占画高阈值）。
- 接触镜 ≤2 秒；超过就切刀，不要让接触状态在镜内被反复演。
- 接触动作只给一次位移/一次接触，第二个接触动作该切镜（一镜一位移，见 `motion-verbs.md §四`）。

### 5. 接触后身体关系给正向不变式

谁在前谁在后、谁的肩在哪侧、谁的脸朝哪，写死防两身互换：

```
he stands in front of her, his back half turned to the camera; she stays a step behind his left shoulder.
```

朝向只写相对镜头/画面，不写背对某人/某窗（朝向陷阱，见 `acting-puppet-gate.md §四`）。

### 6. 高风险接触的兜底路线

当拥抱/贴身动作在视频模型上反复融：
1. 出静态定姿图 → I2VA 演余韵（首选）；
2. 改成不接触的等价调度：并肩、前后错位、视线交接、物件传递；
3. 接触瞬间切走（动作切在 60-70%），用反打反应镜接住，接触本身不给正面帧。

---

## 四、背景路人 / 群演投喂写法

### 1. 背景人不列 `<Subject N>`、不给旁观动作

- 背景人影不挂主体标签（挂了就变第二主体，同前景无名物不挂 Subject 的纪律）；
- 不给旁观动词（`watches / looks at / turns to him`）——第二人带动态词是图层复制诱因（H30 / D46）；
- 只写静止轮廓、背影、侧脸虚化：

```
✓ a blurred figure in the far background stays still; backs of seated students fill the lower rows
✗ several students watch her walk past
```

### 2. 背景人不参与动作链、不跟视线

- 不写背景人跟随主角的视线、移动、反应；
- 背景人影不给面部描述（不给可辨脸的要求）；群面/可辨路人进 negative 字段；
- 一镜主角 ≤2；背景只做层次，不抢视觉重心（一镜一个视觉重心，见 `director-blocking.md §一`）。

### 3. 群像戏的分层顺序

多人场面按 **空间 → 时间 → 优先级** 写：先钉站位（前景主角 / 后景轮廓），再分谁在这镜动、谁静着，最后才是背景；不要给所有人同等动作权重，注意力一摊薄就多人抢戏、互相串动作。

---

## 五、抽帧验证法

接触镜/群像镜出片后，抽接触前后各一帧 + 接触峰值帧核对：

| 核对项 | 合格 | 穿帮 |
|---|---|---|
| 接触点 | 两手/两身边界清楚，落点对应所写部位 | 融合成一团、穿模、手位互换、第三只手 |
| 归属 | 每只手/每个肢体有明确归属 | 一只手悬空无归属、长在错误的人身上（D52） |
| 混色 | 头发/衣服各是各的色 | 颜色互渗、轮廓融成一片 |
| 背景 | 路人是静止轮廓/背影，不抢重心 | 背景复制出主角同款脸/服装、路人转头抢戏 |
| 手型 | 整手可见，无指尖微距纠缠 | 多指、粘连、指尖变形（D30） |

> 接触融合、手位互换、背景复制脸这类病，文本层机检判不出，必须抽帧看；脚本只做词法与结构层检查。

---

## 六、negative 字段清单（不进正文）

> 仅在工具支持独立 negative 字段时填；不支持的客户端不要把这些词塞进正文。控制在 5 项左右，堆太多反而稀释信号。

- 接触/肢体：`extra fingers, fused hands, merged limbs, duplicated arm, melted contact`
- 背景/复制：`duplicated face, crowd of distinct faces, cloned person`
- 排除项一律不写成正文否定句；正文用正向维持句替代（`the other figure stays still in the back`）。

---

## 七、反例对账

| ✗ 坏写法 | 问题 | ✓ 改法 |
|---|---|---|
| `they hug tightly by the door` | 无归属并列 + 持续体纠缠 | 静态定姿图 I2VA；`his arms are around her, settled; her shoulder rests against his chest` |
| `she grabs his arm and pulls him` | 接触过程 + 第二个位移同镜 | 拆两镜；前镜手落上臂，后镜他被带向门边；一镜一位移 |
| `several onlookers watch and whisper` | 背景人带旁观动作与视线 | `blurred figures in the back, still`；群面进 negative |
| `their hands reach for the cup together` | 两手同帧叠加抢一件道具 | 杯留在桌面，一只手来拿；另一只手写空放膝上 |
