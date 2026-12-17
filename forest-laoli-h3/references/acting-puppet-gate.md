# 表演投喂 · 木偶病与 A 门（投喂转译层）

> **定位**：本文管最后一公里——四区肌肉、听戏链、动作预算全都对，压进 10 秒英文段之后仍然出来一具提线木偶：站直、嘴动、脸不动、手没事干。
> **分工**：`h3_lint.py`（H1–H38）是**真机生存门**，管"H3 会不会跑崩"；本文配 `acting_gate.py` 是**创作质量门（A 门）**，管"像不像活人"。**先过 A 门再跑 H 门**——A 门会改结构（补动作、拆镜），改完 H 门的词数与维持句全变。
> 来源：2026-11 分支的 `表演门禁.py` A1–A6 + `表演投喂_木偶病与补偿律.md`，按本包口径重写（豁免、密度、与四区肌肉接口均已本地化）。

---

## 一、先认三个硬事实

| 事实 | 后果 |
|---|---|
| H3 音色平调，无重音、无情绪起伏 | **语气救不回来**：情绪只能靠句子更短更狠 / 画面替它演 / 后期音效 |
| 采样会收敛到分布中心（few-step 蒸馏） | 模型**默认就演平均值**；不给超额偏移量，出来一定是中性脸 |
| 台词密时头部要稳，头部稳＝身体锁 | 但**口型只占嘴，不占身体**：呼吸、重心、手上的活、眼的巡视是并行跑的 |

**一句话**：木偶问题不是"表情不够"，是**你写的是状态，不是变化**。

---

## 二、补偿律：写七分，演三分

| 你想要的最终效果 | 需要写的强度 | 写法 |
|---|---|---|
| 几乎不动（内心戏） | 写"动一下" | `her lower lids tighten` |
| 动一下 | 动 + 方向 + 时机 | `her eyes drop to the badge, then lift past it to the window` |
| 明显情绪 | 哪块肌肉 + 幅度 + 停半拍 | `her upper lip lifts off her teeth and holds for half a beat` |
| 爆发 | **别用脸，用身体和镜头** | `her forearm sweeps the whole stack off the table edge` |

**边界（很重要）**：补偿 ≠ 加量。**每条通道只给一个动作**。写五个脸部动作（挑眉+抿嘴+眯眼+鼻翼+咬肌）→ 模型不知听哪个 → 平均成面无表情，比不写更糟。少而准 + 超额幅度。

---

## 三、四通道（比四区肌肉多两条）

四区（眉/眼/口/颌）管脸；**活人还要手和息**。每镜四通道各给一笔：

| 通道 | 管什么 | 缺了会怎样 | 写法 |
|---|---|---|---|
| **脸 Face** | 一块肌肉的具体动作 | 面瘫 | `her jaw slides forward a fraction` |
| **眼 Eye** | 起点 → 落点（必须移动） | 玻璃眼珠、死盯 | `her gaze drops to the stamp, then snaps up to the doorway` |
| **手 Hand** | Business：手边那件活 | 站着没事干 = 人偶 | `her thumb works the paper strip flat against the spine` |
| **息 Breath** | 一次吸气/呼气/气息断 | 没有生命体征 | `a shallow breath goes in and stops` |

> 三条铁律：
> 1. **禁静态词**：`stays / remains / level / holds still / does not move` 是冻结指令，模型照做——**但维持句与定格句例外**（见 §五）。
> 2. **眼睛每镜必须动一次**：眼球微动是"活着"最强的信号，比任何表情都有效。
> 3. **手必须有活干，且活与台词说的不是同一件事**——这个错位才是表演。

### 三·补、Moving hold：静止镜底下的二级运动基准

**定义**：大姿势锁住不动，底下持续跑小二级运动（呼吸起伏、重量微移、眨眼、视线落点、手边压力）；二级运动全停、一帧帧完全冻住，观众读到的是"死物"而不是"暂停"。静止镜靠底下的漂移活着，不靠摆一个大动作。

外部参照基准（写稿参照系；眨眼频次/呼吸幅度的真机阈值待自有样片回填，不照搬外部绝对数，对接 `quality-gate.md`）：

| 二级运动 | 外部参照 | 情绪走向 | 写法落点 |
|---|---|---|---|
| 眨眼 | 对话中自然眨眼约 10.5–32.5 次/分（约每 1.8–5.7s 一次）；松弛亲和约 18 次/分（≈每 3.3s 一次） | 疲劳/悲伤慢眨、半眨眼松弛；紧张/兴奋快眨；长眨眼失神/恐惧 | 上睑主导、下睑跟上；下 3–5 帧、短暂停留、上 2–4 帧（30fps）；70ms 短眨（2 帧）读成闪烁，不写 |
| 呼吸 | 躯干小幅 ease-in-out 起伏，肩/锁骨/鼻息可见 | 屏息=压住；变浅=绷紧；缓缓呼出=松开 | `his shoulders rise with a breath and stay up` |
| 视线/手边 | 一次视线起点→落点；一处指尖/掌面压力 | 盯住=算；移开=忍 | 眼周与手边压力属允许微动（`seam-same-frame.md` 清单） |

- **当**一镜要人物站住/坐定、画面又不能死 **→ 做**：大姿势摆住，底下挂一次呼吸起伏 + 一次眨眼或视线落点 + 一处手边压力；不写全身静止，也**不主动写手部抖动/抽搐**（`motion-verbs.md`：主动写手部微动＝教模型抖；脸可以微动，手不行）。
- **验收**：抽帧 + 帧间运动看静止镜是否有持续二级漂移；连续多帧运动量≈0 且无眨眼/呼吸 = 冻结嫌疑（对接 D49、`quality-gate.md` 冻结段）。眨眼频次只按外部参照对照松紧，真机下限在自有样片分布上标定。

### 三·补二、头锁只属于静默镜：说话镜头随语流小幅转动（第 327 轮实测）

**实测**：说话过程中她的脸宽占比从 0.375 收到 0.312——说话镜头随语流自然带头部小幅转动与脸位偏移，不是钉在一个头位上念词。

- **结论**：`head still` / `only the eyes move` 这类头锁**只挂静默反应镜**（听者、旁观、内心一瞬）；**说话镜不写头锁**，允许头部随语流的小幅转动、脸在画面里的小幅偏移。
- **当**一镜是人物开口说话 **→ 做**：头位留转动余量，镜行不压 `holds her head still`；头部大位移（转身、甩头）仍按动作切处理，不在一句台词内连续打转。
- **边界**：静默镜里要锁头才挂维持句；说话镜把头锁写进去，出来是脖子僵住的念稿人偶。

---

## 四、六条病 + 改法

### 病 1 · 静态冻结（10 秒被压成一个姿势）
- ❌ `Her chin stays level and her eyes stay down on it.`
- 病因：`stays` 是时长为整段的静止指令；视频模型靠"变化"驱动时间。
- ✅ `Her eyes stay down on the badge for a beat, then lift and go past it to the shuttered window.`
- 判据：把这句话给摄影师，他会让演员保持不动 10 秒吗？会 → 改。

### 病 2 · 台词和表情同时启动（＝读台词）
- ❌ `says quietly: <d>今天最后一天。</d>`
- 病因：真人是听到 → 身体先反应 0.3–0.5s → 才开口。
- ✅ 台词前写一拍准备：`a shallow breath goes in and stops, then she says, her chin lifting a fraction: <d>…</d>`
- 加码：台词后写余韵 `after the last syllable her jaw stays open a beat, then she presses her lips together`。**收尾比开头更像活人**。

### 病 3 · 手没事干（最致命的木偶特征）
- ❌ `her right hand still resting on the badge`
- ✅ 给一件跟台词无关的小活：`her right hand flat on the badge, fingers spread, pressing it down as if the plastic might slide away`
- ⚠️ 与本包 `motion-verbs.md` 的接口：手是糊片高危区——**活要"大位移或压住平面"，不做精细动作；手镜 ≤2 秒**。二者不冲突：有活 ≠ 做细活。

### 病 4 · 眼睛不聚焦、不移动
- ❌ `her eyes stay down`（全片"目光"词 20 处、38 句台词）
- ✅ 起点 + 落点 + 时机：`her gaze drops to the stamp, holds, then snaps up to the doorway`
- 特写加码：`her pupils flick left as the door sound lands`

### 病 5 · 听的人死了（呆滞感的大头）
观众以为"呆"是说的人，其实一半是听的人。
- ✅ 每段至少 1 个 reaction：`<Subject 3>'s shoulders jump and his chin comes off the books at the word`
- 位置：写在**台词之后、切镜之前**，给 0.3 秒。

### 病 6 · 台词要么空转要么塞爆（上下限是一对）
- 下限：10 秒只有 1 句 13 字 → 8.7 秒空白 → 最僵（实测反证：台词最密的 SEG08 反而是唯一没人说"木偶"的）。
- 上限：一句塞 8 个动作（3 秒）→ 抽帧只有 3 个执行，2.07 秒那只手**手指数量和形状是错的**。
- ✅ 一句一动作；把"过程"折成"结果状态"；台词密时靠**并行的身体活**兜住，不是靠删台词。
- **密度口径**：台词语速下限 **4.0 字/秒**、常态 **5.0**（快档 ≤5.8、封顶 6.0；`dialogue-density.md`）。**A5 只报数不判**：低于 4.0 提示偏慢，高于 6.0 报爆表，不擅自改台词量。

---

## 五、A 门判据（`scripts/acting_gate.py`）

| 码 | 查什么 | 默认 | `--strict` |
|---|---|---|---|
| **A1** | 冻结指令（`face stays still` / `arms down` / `chin level` / `weight even` / `motionless` / `does not move`） | 单处 WARN；**同一镜 ≥2 处直接 FAIL** | WARN 全升 FAIL |
| **A2** | 眼不移：本镜无眼描写，或方向动词 <2（起点→落点） | WARN | FAIL |
| **A3** | 台词前没准备：`<d>` 前 180 字符内无呼吸/肌肉/动作 | WARN | FAIL |
| **A4** | 台词镜没活干：`<d>` 所在镜无手部动作 | WARN | FAIL |
| **A5** | 台词密度：只打印实测字/秒与 4.0 下限对照；<2.0 或 >6.0 才报 | WARN | WARN |
| **A6** | 情绪裸副词（`quietly / angrily / coldly…`）出现但同镜无肌肉承接 | WARN | FAIL |
| **A7** | 朝向写成"相对他人"（`turns her back on him` / `with her back to` / `turns away from`） | WARN | FAIL |

### A1 的豁免（必须开，否则和本包自相矛盾）

三类别豁免，脚本按句判：

1. **维持句**：句中出现场景固定物（`table / chair / stool / door / doorframe / wall / window / desk / counter / bed / sofa / cabinet / shelf / frame / rail / threshold / ledge / sill / stair / step`）→ 这是 H24 要求的空间维持句，不是冻结指令。
2. **定格句**：**只豁免末镜**，且 `movement stops` / `holds still` 只能出现一次（H27）。
3. **机位语**：分号前镜行头里的 `the camera holds still` 不算表演。

> 判据一句话：**静态词写"人"是冻结，写"空间/机位"是纪律。**

### A7 的改法（朝向只能写相对镜头）

H3 不懂 3D 关系，只懂"背对镜头"。实测：写 `turns her back on the dying man`，实拍 2.67–7.67s 整整 5 秒纯背影。

| ❌ 相对他人 | ✅ 相对镜头/画面 |
|---|---|
| `turns her back on him` | `her back fills the left third of the frame, her shoulder blade toward the lens` |
| `with his back to the window` | `he stands three-quarters away from the camera, the window behind him` |
| `turns away from her` | `her head turns to frame right, her face leaving the light` |

---

## 六、每段上台前 7 问

1. 这镜有没有一个**正在进行的事**（截图给没看过的人，他能说出"正在发生什么"吗）？
2. 眼睛动了没有——起点和落点各在哪？
3. 手在干什么，和台词说的是同一件吗（应该不是）？
4. 台词前有没有一拍准备，后面有没有余韵？
5. 脸只给了一块肌肉，还是糊了五块（糊五块＝面瘫）？
6. 这一镜的静态词，写的是人还是空间？
7. 听的人有没有一个 reaction，位置在台词之后、切镜之前？

> 七问有一问答不上，先改稿再跑 `acting_gate.py`，别看机检绿灯就投。

---

## 七、动作时间轴物理（本文不管，另见 `acting-motion-physics.md`）

四通道（脸/眼/手/息）管「有没有生命体征」，但动作**在时间轴上怎么开始、怎么结束、中间怎么走**，归 `acting-motion-physics.md`：**预备（反向蓄力）→ 跟随与重叠（松件晚半拍、眼先带头）→ 次级动作（与主线错位的旁支）→ 缓入缓出（先慢中快尾慢）**。写完四通道后，再过一遍那四条，才是「骨架 → 活人」的最后一公里。

---

## 八、动作为什么存在（本文不管，另见 `acting-intention.md`）

动作物理解决「像不像真」，**意图**解决「活不活」——木偶做动作，活人追目标。写每一镜前先定三行（目标动词 / 障碍 / 战术动作），稿面只写战术动作，目标与障碍不进稿但定方向，见 `acting-intention.md`。

---

## 九、潜台词与身体泄漏（本文不管，另见 `acting-subtext.md`）

四通道管「有没有生命体征」，意图管「为什么动」，**潜台词**管「嘴上和心里是不是两套」——口是心非靠两个身体部位给相反信号（脸演想让人看见的，手/脚泄漏藏不住的）；动作前先给「眼先看 / 气先停」的接收拍；反常规情绪表达破 AI 标准表情脸。见 `acting-subtext.md`。

---

## 十、视频表演层（本文不管，另见 `screen-acting.md`）

潜台词管「心里有没有东西」，**镜头前微相**管「在镜头前有没有戏」——逐刻反应（动作是刺激激出来的因果链）、思想先于动作（延迟一拍）、近景克制（一处变化）、微相学（小指/喉结/鼻翼）、层次（多部位一起活）、**次级动作=手边业务（丰富画面内容的直接答案）**、动作节奏=情绪、宁缺毋滥。见 `screen-acting.md`。

---

## 十一、多人动作戏（本文不管，另见 `multi-actor-action.md`）

单人「像不像活人」解决后，**多人**管「观众该看谁」——焦点唯一（一镜一个主动作者）、焦点接力（动作 A→B→C 传）、视线网（汇聚或传导不发散）、拆组（四人以上退成反应群）、高低分层、攻守结构（谁攻谁守谁犹豫）、切在动作上（攻击反应分镜）、身体有重量+打法差异化。见 `multi-actor-action.md`。
