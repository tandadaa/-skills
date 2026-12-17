# 特效物理可控性（火/烟/血/水/灰 · 第389轮 · 豆包第65轮）

> **豆包核心：特效的问题不是「特效不够大」，是「特效没有物理因果」。火是一连串从燃料到空气的变化，血体现表面张力和重力，烟由源点、密度和方向决定。**

---

## 一、总纲：特效是「世界对人物动作的反应」，不是独立主角

- **★三拍链：人的动作 → 特效受力结果 → 人的反应。**
  - **缺第一拍 → 特效是贴图**（火自己烧，没人在动它）
  - **缺第三拍 → 特效是屏保**（火烧了，人没反应）
- 与快节奏兼容：特效四段本身即节奏（点火小 / 蔓延中 / 变大爆 / 熄灭静），正好填 8 秒拱形。
- 与人人有事兼容：**特效只服务主角动作，配角的私事动作不产生特效**（否则满屏火）。

---

## 二、★四参数（缺一即崩，缺失后果极其精准）

| 参数 | 必须写什么 | 少写的后果 |
|---|---|---|
| **尺寸** | 参照物 + 比例 | **变成一团不变的东西** |
| **方向** | 沿着什么、朝谁、从哪到哪 | **变成静态纹理** |
| **速度** | 物理动词 | **变成慢动作或静止** |
| **持续时间** | 起止状态 / 事件端点 | **变成循环** |

- **尺寸参照物库**：手掌、手指、烛火、米粒、硬币、针、指甲、桌面、门框。
- **禁写「大/小」**，写「手掌高、两指宽、针尖细、米粒大、硬币大」。
- **★持续时间不写秒，写事件端点**：「烧到她拇指前两厘米，停住」「掌心压下去，火缩成蓝点」「纸烧到一半，火自己矮下去」。
- **待验**：能指出尺寸参照物？能画出方向箭头？能说出开始和结束状态？缺一个重写。

---

## 三、★修饰公式：主语 + 接触 + 量 + 结果

- 不写「火大」→ 写「火有手掌高」
- 不写「蔓延」→ 写「火沿撕边爬到她拇指前两厘米」
- 不写「灭了」→ 写「掌心压下去，火从指缝挤出，缩成蓝点」

**禁复合名词**（`blade of light` → H3 给你一把发光剑，因为 blade 被解析成剑、light 被解析成发光材质）。**要写光源+介质+落点**：`a narrow beam of light cuts through the smoke and lands on the wall as a bright spot.`

**禁无主语无量运动**（「贴地低掠」→ 没有主语、高度、接触、结果）。**要写**：`the blade tip passes two centimeters above the floor; dust lifts in a line; the tip leaves a scratch on the floorboards.`

---

## 四、★接触帧公式：A 碰到 B → B 变形或位移 → A 反作用

**一句里写完，不写「0.3 秒后」。** 借「写受力结果比写时间有效」（camera-movement §），对特效同样成立。

| 接触 | 受力结果（材料专属） |
|---|---|
| 手掌压火 | 火被压扁，从指缝两侧挤出两舌，缩成蓝点；掌心先白后红；烟从拇指和食指之间逃出 |
| 刀碰皮肤 | 皮肤先凹，再开一条细线；血珠在末端聚成一滴；不是喷 |
| 印落纸 | 纸被压下去，红泥向印边挤出一圈边；纸纤维压平；提印时有轻微黏连 |

- **受力结果必须材料专属**：火会扁会挤；皮肤会凹会开会聚珠；纸会压平会吸泥会粘印。
- **禁「火灭了 / 血流出 / 印上了」**，写**怎么灭、怎么流、怎么上**。
- **待验**：遮住特效，能否从材料/身体看到接触结果；有无前后状态；反应在同一帧或下一帧。没有＝没碰到。

---

## 五、火：四段状态序列

| 阶段 | 火的状态 | 尺寸参照 | 方向 |
|---|---|---|---|
| 点火 | 蓝白小点 | 米粒大 | 在纸角 |
| 蔓延 | 细橙线 | 两指宽 | 沿撕边爬 |
| 变大 | 火舌/火片 | 手掌高 | 向上 |
| 熄灭 | 压扁缩成蓝点 | 指缝宽 | 从指缝挤出 |

- **火舌边缘写「舌尖」和「回缩」**：`火舌舔到纸边，舌尖卷过焦边，又缩回去；纸边先亮成橙线，再黑下去。`
- **手背拍火**：`火头被拍偏，火星向两边散开，落在桌面上，亮一下，灭了。`
- **★整段可复制**：`纸角先亮起一个米粒大的蓝白点；火舌变成两指宽的橙线，沿撕边往她拇指爬；橙线打开成手掌高的火片，半张纸卷起、发黑；她的掌心压下去，火被压扁，从指缝两侧挤出，缩成蓝点，烟从指缝里逃出来。`

---

## 六、烟：五类 + 三条铁律

| 类型 | 源 | 颜色/密度 |
|---|---|---|
| 青烟 | 阴燃纸边 | 蓝灰、薄 |
| 黑烟 | 油/树脂/塑料 | 黑、厚 |
| 浓烟 | 大火/封闭空间 | 灰黑、厚 |
| 烟柱 | 稳定火源 | 灰、中 |
| 余烟 | 刚熄灭 | 灰白、极薄 |

- **①必须有源点**：写「从焦边升起」，不写「画面有烟」
- **②密度要变化**：细线→变粗→散开→断
- **③吃光**：侧光下蓝灰，逆光下亮边，黑烟挡住背景
- **★可复制**：`焦边升起一根针尖细的蓝灰烟线，升到一半被她的呼吸吹弯；烟线变粗，散成一片薄纱，又被烛光照亮边缘。`

---

## 七、血：五形态（不血腥）

| 形态 | 写法 |
|---|---|
| 一滴 | `a drop the size of a rice grain bead; it holds, then runs 1 cm` |
| 一线 | `a thin line from the brow to the jaw; it slows at the cheekbone` |
| 一片 | `a patch the size of a coin; the edge uneven; the center darkens` |
| 溅脸 | `three tiny droplets on the cheekbone; one streak from the eye corner` |
| 渗衣 | `the linen darkens in a circle; the edge is a dark ring; the cloth sticks to the skin` |

- **禁「血喷出来」**：写「皮肤先凹，再开一条细线；血珠在末端聚成一滴，不是喷」。
- **脸上禁整脸血**，写「三滴、一道」反而真。
- **★可复制**：`刀锋碰到她前臂，皮肤先凹下去，再开出一条细红线；血不是喷，是在线的下端聚成一粒米大的珠；珠子停了一下，沿手臂往下走了一厘米。`

---

## 八、水/雨/湿：写表面和吸收

| 形态 | 写法 |
|---|---|
| 桌渍 | `a spill the size of a palm; the edge is irregular; the candle reflects as a broken highlight; the paper under it cockles` |
| 衣湿 | `the water darkens the fabric from the shoulder down; a tide line; the cloth sticks to the skin; a drop falls from the cuff` |
| 雨脸 | `small drops on the forehead and lashes; one runs from the brow to the mouth; the hair is plastered in strands` |
| 雨丝 | `thin diagonal threads against the dark door; drops bounce on the step as tiny crowns` |

- **关键：写边界和吸收**——纸上水让纸起皱变深；衣上水有潮线贴皮肤；脸上雨是少量、路径、发丝，不是一层亮膜。
- **★可复制**：`桌上有一摊手掌大的水渍，边缘不规则；烛火在水里碎成一段一段的亮；水下的纸边已经翘起来。`

---

## 九、灰与烬：写结构和重量

| 形态 | 写法 |
|---|---|
| 纸灰 | `the sheet keeps its shape for a beat, then collapses; gray-white edges, black center; a red ember line` |
| 飞灰 | `a flake the size of a fingernail lifts, turns once, drifts; it breaks when it touches the table` |
| 火丝 | `red-orange points in the black ash; they pulse when air moves` |
| 灰痕 | `a gray smudge on the back of her hand; she brushes it, it spreads` |

- 纸灰要先保持形状再塌；飞灰要轻、会转、会碎；火丝要呼吸、有空气才亮。
- **★可复制**：`烧完的纸还保持了一拍的形状，边缘灰白，中间黑；一条红线沿着纸边亮着；她的手指一碰，纸塌成几片灰，一片灰抬起来，转了一圈，落在桌上碎了。`

---

## 十、★H3 特效词表（先用 / 慎用）

| 目标 | 先用 | 慎用 |
|---|---|---|
| 点火 | `a small blue point; a match-head flame; a thin orange line` | fire |
| 蔓延 | `licks along the torn edge; crawls toward her thumb; curls over the edge` | spread |
| 变大 | `flares up; lengthens; opens into a palm-wide sheet` | big flame |
| 变小 | `shrinks; gutters; lowers to a blue point` | dies |
| 熄灭 | `pressed flat; squashed out between fingers; snuffed out; pinched out` | extinguish |
| 烟 | `a thin thread of blue-gray smoke; a black billow; a smoke column` | smoke |
| 血 | `a single drop beads; runs down; soaks into; a thin line` | blood |
| 水 | `a spill; a wet patch; soaks; beads; drips` | water |
| 灰 | `ash flakes; a fragile ash sheet; embers; glowing edges` | ash |

- **H3 吃**：具体名词 + 物理动词 + 接触 + 参照物 + 状态变化
- **H3 不吃**：抽象复合词、文学压缩、没有量的运动、没有主语的形容词
- **待验（最精炼）**：每个词做单变量实跑；**出团块 → 换「状态序列 + 参照物」；出错对象 → 删复合名词、写物理动作；没有运动 → 加接触、方向、端点。**

- **边界**：豆包外学判据；第389轮 D1（火四段）真跑验证，其余特效为文本判据；n=1 单 seed。
