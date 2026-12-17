# 段内环境演变：天气 / 光转 / 介质变化（Environment Change · 第 24 轮补）

> **适用**：一段之内天气、光线、雾气、风势、烛火等环境状态要发生变化（雨变大、光从日转暮、风暴积聚、雾升起、烛火增减、雪堆积）。
> **定位**：稳态环境（恒定雨/雪/雾/光位）的写法见 `atmosphere-and-light.md` 六件套；本文件只管**一段内的状态演变**。风/雨/织物/液体的物理载荷见 `physics-invariants.md`。
> **口径纪律**：正文只写正向物理量；环境演变不抢人物主动作预算；演变元素先进锚点卡/参考图，防自造（D53）。

---

## 一、先分两类：稳态 vs 演变

| 类型 | 段内状态 | 写法 |
|---|---|---|
| **稳态环境** | 雨一直下、雾一直浮、光位全程不变 | 按六件套写一次段首环境句即可，镜行不重复 |
| **演变环境** | 雨势加大、天色转暮、风转强、雾升起又落、烛火明灭 | **一段内只做一拍演变**；写成时间序列；演变落无对白镜 |

> 判据：观众在这段里要感到"环境变了"吗？不感到 → 按稳态写；要感到 → 按下文演变写。

---

## 二、演变一拍原则

1. **一段内环境只变一次状态**：一段 5–15s 塞两次以上环境转折（雨变大又停、天黑又亮），模型排不开序列，容易自造天气件或把人物带漂。多段演变拆到不同生成段。
2. **演变落在无对白反应镜**：环境变化不压台词、不压主动作；承载演变的镜给静场/反应镜，主动作仍只有一个（一镜一主动作，见 `motion-verbs.md §四`）。
3. **演变用时间序列写，不写空泛情绪词**：
   - 序列骨架：`first …, then …, the scene falls back …`
   - 闪电/骤亮：`For the first two seconds the room stays dark; then a single flash lights the wall in hard white; the room falls back to dark.`
   - 光转暮：`the daylight dims gradually, the lamp above the desk becoming the brightest source`
   - 风暴积聚：`the wind picks up, the sheet snapping harder, then settling`
4. **精确秒点不可靠**：模型对"第几秒变"命中不稳；闪电/骤亮这类时序事件靠多版生成选落点，不要把卡点写进唯一一版稿当铁律。

---

## 三、变与不变的分工

环境演变是**背景层**，人物层必须单独锁住：

- **变**：天气密度/方向、光的方向与强度、介质增减；
- **不变**：人物身份、服装、姿态、依托物、左右站位——用正向维持句逐镜锁（H24），不跟着环境变；
- **环境不占动作预算**：镜行仍 ≤70 词（H23/H25），环境句放段首六件套；演变描述只在承载镜补一笔，不堆介质形容词。

```
✓ [Shot 2] Close shot, eye level, static; she sits still behind the desk, her hand around the red pen; outside the rain thickens, drops streaking the glass; the lamp keeps its steady pool on the paper.
✗ [Shot 2] Stormy winds howl as the dark clouds gather and the lightning flashes while she looks up nervously.
```

坏版问题：空泛天气词（stormy/windy）无载荷、一串环境事件抢动作、还掺了心理结论词 `nervously`。

---

## 四、天气与介质载荷纪律

禁空泛词根（无载荷 = 无运动，同 `physics-invariants.md` 风段）：

| ✗ 空泛词 | ✓ 载荷写法 |
|---|---|
| `heavy rain` / `raining hard` | `steady medium-sized drops, streaking the glass diagonally with the wind`（密度 + 方向；`heavy rain` 易糊成整片灰雾、看不到滴） |
| `windy` / `the wind blows` | `a gust snaps the sheet once, then the fabric settles`（风段 + 一次性结果） |
| `foggy` / `mist everywhere` | `thin fog crosses the beam, its cone visible; the lower rows stay blurred`（介质位置 + 可见条件） |
| `snowing heavily` | `fine snow drifting across the frame in a side wind, settling on the desk edge` |

- 发丝、雨丝、细线只在特写里写；中景写 = 糊（`physics-invariants.md` 亚像素可读性三条件）。
- 雨/雾的可见度靠光比与介质位置给，不靠形容词；逆光雨幕、尘粒在光束里可见，平光下介质写了也看不出。
- 雷电、骤亮是事件声 + 光事件：雷声进 `overall_soundscape`，闪光进镜行光事件，不混层（声音三层分工，见 `sound-design.md §一`）。

---

## 五、演变元素先入锚点卡

演变要用到的天气件/介质件（雨帘、雾层、雪堆、烛光增减）先写进空间锚点卡或场景参考图；正文不出现锚点卡外的背景件（D53）。确需新环境件，先补锚点卡与参考图，再落字。

- 首帧/参考图里的天气状态要与本段演变起点一致；终点状态靠本段演，不靠图。
- 跨段环境连贯：上段末的雨势/光位，下段首镜复述同一环境句（`the same steady rain against the glass`），`the same` 是段间连贯最便宜的手段（`sound-design.md §跨段`）。

---

## 六、抽帧验证法

承载演变的镜抽前后两帧 + 演变峰值帧核对：

| 核对项 | 合格 | 穿帮 |
|---|---|---|
| 序列 | 环境按 first→then→回退 的次序演变 | 天气件凭空出现/消失、次序颠倒 |
| 载荷 | 雨滴/雾/风有密度方向与可见条件 | 只剩灰雾、糊成一片、介质看不见 |
| 人物 | 服装/姿态/依托物未随环境漂变 | 环境一变人物换衣换姿、站位漂走 |
| 自造件 | 演变元素都在锚点卡/参考图内 | 背景自造窗户、树、帷幔等天气伴随件（D53） |
| 光比 | 演变后亮部暗部仍有落差 | 平光一片、暗部死灰 |

> 环境演变是否成立，文本层机检判不出，必须抽帧看序列与载荷；脚本只做词法与结构检查。

---

## 七、反例对账

| ✗ 坏写法 | 问题 | ✓ 改法 |
|---|---|---|
| 一段里雨变大、闪电、天黑、风停全写 | 一段多拍演变，模型排不开 | 拆段；本段只留一拍（雨变厚），其余进下一段 |
| `a violent storm breaks over the city` | 空泛天气词无载荷，还抢主动作 | `rain thickens against the glass, drops streaking sideways; the lamp stays bright on the paper` |
| 演变镜里塞主角大动作 + 天气转折 + 一句台词 | 一镜多任务，预算摊薄 | 演变落反应镜；主动作与台词分镜 |
| 背景冒出锚点卡没有的雨棚/飘雪树 | 锚点卡外件自造（D53） | 先补锚点卡/场景图，再写天气伴随件 |
| 首帧图是晴天，本段开场就暴雨 | 起点状态与图不符 | 首帧/参考图对齐演变起点；终点靠本段演 |
