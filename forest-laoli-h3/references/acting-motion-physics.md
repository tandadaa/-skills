# 表演动作物理 · 预备 / 跟随 / 次级 / 缓入缓出（动画十二原则 for H3）

> **定位**：木偶感的最后一块拼图。`acting-puppet-gate.md` 管"有没有生命体征"（四通道），`acting-facs.md` 管"情绪长在哪块肌肉"（四区），本文管**动作在时间轴上怎么开始、怎么结束、中间怎么走**。
> **一句话**：之前我们补的是"人有没有在动"，本文补的是"动作像不像活人"——活人不会零帧起跳、不会匀速、不会全身同时停。

---

## 一、预备（Anticipation）：动作前先反向蓄力

人不会零帧起跳。坐下前先顿一下，起身前先把手往下沉，推门先往后收一下。

- ❌ `she pushes down and rises`
- ✅ `her weight shifts onto both hands, then she pushes down`

**规律**：写主动作前，先写一个反方向的小动作。幅度小、时长短，但必须有。起身/坐下/转身/出拳/站起，凡是"发力"的动作都要预备。

---

## 二、跟随与重叠（Follow-through & Overlapping）：松件晚半拍，眼先带头

身体停，头发、裙摆、耳坠、袖口**不停**，再往前甩一点才回。不同部位不同速度：**眼先动 → 头跟上 → 肩最后 → 衣发再晚半拍**。

- ❌ `she turns and stops`
- ✅ `her eyes move first, her head follows, then her shoulders; her hair and hem settle a beat after she stops`

**规律**：每写一个「停」，就跟一句「什么还晚半拍才落定」。古装发冠、面纱、长袖、耳坠是天然的重叠动作载体——停住的瞬间，让纱继续飘一下。**转头/转身把「眼先动」写死在最前面**。

---

## 三、次级动作（Secondary action）：与主线错位的旁支

主线是起身，次线是拇指还在捻裙摆；主线是说话，次线是手指在桌上划圈。次线不能压过主线，但必须和主线**不是同一件事**。

- ❌ `she stands and smooths her dress`（两件事都围着「站」转，等于没加）
- ✅ `she rises, her thumb still worrying the hem`（起身是主线，捻裙摆是旁支）

> 与 `acting-puppet-gate.md` 病 3 的接口：病 3 是「手要有活干」，本文把它通用化——旁支动作可挂手以外的任何部位（脚、膝、指、肩），关键是**方向与主线错开**，用 `still / quietly` 挂住。

---

## 四、缓入缓出（Ease in / Ease out）：动作不是匀速

AI 最大的假，是启停匀速。真人的动作先慢、中段快、结尾再慢。

- ❌ `she rises at an even pace`（匀速＝机械）
- ✅ `she rises slowly at first, quickening through the middle, then slowing as she straightens`

**规律**：长动作（起身、转身、坐下）必写速度曲线；短动作（点头、抬手）不必。重力驱动的动作（硬币倒、水珠滑、蜡往下流）走缓出——先慢后快。

---

## 五、情绪弧线：不写稳态，写「前 → 拐点 → 后」

不要 `she looks happy`，要三段。

- ❌ `she smiles`
- ✅ `she starts guarded, then a genuine smile breaks through in the last third, her posture relaxing`

**规律**：一镜只给**一个**情绪节拍，别让脸在三秒里过两个状态。给模型「起点、拐点、终点」，它才知道往哪演。多阶段转折仍按 `acting-facs.md` §五拆镜，不在单镜内堆。

---

## 六、缺陷与不对称：打破 AI 的完美面具

AI 爱把五官做得绝对对称、皮肤磨到零瑕疵，这就是「AI 味」。主动写不对称和瑕疵。

- ❌ `perfect skin, a symmetrical face`
- ✅ `one brow sits a touch higher than the other; a single strand of hair falls loose over her ear; the skin holds faint texture`

**规律**：写一个不对称（眉、袖口、领口各挑一处）+ 一处皮肤质感。禁用 `perfect / flawless / smooth / porcelain`（磨皮词，见 h3-lexicon-cleanup）。

---

## 七、重量感四步（Wind-up → Exertion → Inertia → Stop）

「漂浮感」不是物体真在飘，是**运动没有重量**。重量不是一条，是四步的组合：

1. **Wind-up 蓄力**：先屈膝、降重心、调整抓握。
2. **Exertion 发力**：手臂绷紧、肩膀抬起、速度慢→快。
3. **Inertia 惯性**：物件一旦动起来，衣摆、液体、挂件滞后半拍。
4. **Stop 停止**：放下前减速，接触瞬间身体和物件反冲一下。

- ❌ `a man lifts a heavy crate onto the table`
- ✅ `the man squats, grips the bottom with both hands, tenses his shoulders and back, then lifts slowly; as the crate leaves the ground his body tilts back; on the table the crate sags then levels`

**规律**：凡「搬、提、推、抱、跪、起、坐」这类带重量的动作，四步至少写前两步（蓄力＋发力）。轻物快、重物慢。

---

## 八、Timing 与 Spacing：快慢就是重量和情绪

Timing = 一个动作占多久；Spacing = 中间帧怎么分布（间隔近＝慢，间隔远＝快）。**同一个动作换 timing，意思全变**：

| 头从左转到右的速度 | 观众读到的 |
|---|---|
| 很慢 | 伸脖子 / 疲惫 |
| 稍快 | 摇头说「不」 |
| 极快 | 被打了一棒 / 受惊 |

**规律**：写动作必带速度对比（`slowly → quickening`、`then a sharp snap`）。紧张快、疲惫慢、重物慢、轻物快。速度也是性格。

---

## 九、Arcs（弧线）：生物运动不沿直线

生物运动几乎都沿弧线——关节绕轴转、投掷走抛物线。直线只属于机械。

- ❌ `her arm swings straight up`
- ✅ `her arm sweeps up in an arc from her side`

**规律**：手臂、腿、头、身体的移动写「弧 / 弧线」，不写直线；转体是弧，落座是弧。直上直下＝机器人。

---

## 十、动作四段：预备 → 动作 → 动作反应 → 缓冲回复

之前 §一/§二只讲了「预备→动作→跟随」，完整版中间多一段**动作反应**：

1. **预备**：反向蓄力。
2. **动作**：主动作。
3. **动作反应**：动作瞬间的反弹——落地时身体一震、杯里的水晃一下、衣料一抖。
4. **缓冲回复**：松件晚半拍回落。

- ❌ `she sits down`
- ✅ `she bends her knees first, drops onto the cushion, the cushion compressing under her, then her hair and hem settle a beat after`

**规律**：有「接触/落地/碰撞」的动作，必写第 3 段「动作反应」——这是重量感的落点。

---

## 十一、三关键词法则：姿势 + 重量 + 单个手动作

每个 4–6 秒镜，只写三样：

1. **姿势形容词**（脊柱/肩线）：`slumped` / `rigid` / `tilted`
2. **重量线索**（与重力怎么相处）：`rooted` / `buoyant` / `heavy-set`
3. **单个手部动作**（即时意图）：`clenches a fist` / `rubs the neck` / `fumbles a button`

**约束**：单镜不超过**一个上半身动作 + 一个下半身动作**。写「边走边挥手边点头边笑」＝肢体脱节。

---

## 十二、状态对比：两个能量档位

运动要「真」，得有两个不同能量档位 + 一个明确转换：**静→爆发、紧张→释放、慢→快**。全程一个能量 = 机械。

- ❌ 全程匀速同能量
- ✅ `she stays still, then her hand snaps out in one motion`

**规律**：静镜接爆发、慢接快、紧接松。对比越强，越像活人。

---

## 自检七问（每写一个动作句必过）

1. **有预备吗**？发力的动作前有没有反向蓄力？
2. **有重量四步吗**？搬提推抱类动作写没写「蓄力＋发力」？
3. **停住后有跟随吗**？发/纱/耳坠晚半拍了吗？眼是不是先动？
4. **长动作标缓入缓出吗**？有速度对比吗（Timing）？
5. **走的是弧线吗**？有没有写成直线？
6. **有动作反应吗**？接触/落地那一下有没有反弹？
7. **情绪是肌肉还是形容词？是弧线还是稳态？**

> 负荷红线：一镜一个情绪节拍 + 一个主动作 + 一个次级动作。塞多了模型会平均成面瘫——这与 `acting-puppet-gate.md`「一镜一动作」是同一件事，**别为了血肉把动作数也堆上去**。
