# 声音层：分段生成里唯一连续的东西

> 画面每一段都是零记忆重画的，会漂。**声音不会漂。**
> 所以声音是你手里最强的"这是同一条片子"的证据——也是最容易被写成噪音的一层。

---

## 一、三层必须分开（官方口径，混了会互相打架）

H3 是三字段结构，声音分三层，**每一层只能写它自己的东西**：

| 层 | 装什么 | 写在哪 |
|---|---|---|
| **同步事件声** | 门砸、纸拍在桌上、杯子落地、椅子刮地、台词 | **时间轴（镜行）里** |
| **持续环境声** | 底噪、雨、车流、压缩机、灯管 | `overall_soundscape` |
| **观众独享配乐** | 只有观众听得到、角色听不到的音乐 | `non_diegetic_music` |

**一句话判据：点事件 → 时间轴；持续状态 → soundscape。**

官方明确警告：**同一个声音写在两个字段，模型会收到互相竞争的声音指令**——结果是配乐像场景里的物体、台词被重复一遍、音效出现在错误的秒。

**所以下面这种写法是错的**（我们以前一直这么写）：

```
overall_soundscape: A flat slap of paper on hardwood; one heel settling on the floor; the room tone low.
```

`a flat slap of paper` 是**点事件**，该在镜行里；`the room tone low` 才是 soundscape 的活。

正确的分工：

```
[Shot 1] ... her hand drives the envelope flat onto the wood with a flat slap ...
overall_soundscape: A fluorescent tube buzzing above the counter; a refrigerator compressor running behind the shelves; the room holding a low empty hum.
```

---

## 二、`overall_soundscape` 怎么写（1-4 句，一段连续文字）

官方口径：概括**环境音 + 物理动作音 + 非语言人声**——风、雨、交通、脚步、布料摩擦、撞击、呼吸、喘、笑。

**三条硬规矩**：

1. **必须有底噪**。每个空间有**声音指纹**——灯管嗡、压缩机、远处车流、水管、风穿过窗缝。
   **没有底噪 = 真空 = 假。** 观众说不出来哪里不对，但就是"不像真的在屋里"。
2. **不写对白、不写画面内音乐**（收音机、电视、手机铃声属于时间轴）。
3. **不写情绪**。`tense` / `oppressive` / `eerie` 这些是结论，不是声音。

**结构**：底噪先立 → 物理持续声跟上 → 一句收住。

```
overall_soundscape: A fluorescent tube buzzing above the counter; a refrigerator compressor running behind the shelves; a coat sleeve brushing the counter edge; the store holding a low empty hum under all of it.
```

**只有一种情况写 `N/A`**：全片段要求绝对静音。而绝对静音几乎总是错的——见第四节。

---

## 三、`non_diegetic_music` 怎么写（1-3 句）

官方口径，写死：**乐器 + 速度 + 节奏 + 强弱变化**。

**明确禁止**：抽象情绪词，以及解释配乐的情绪功能。

| ✗ | ✓ |
|---|---|
| `sad piano music` | `sparse piano notes at a slow tempo, joined by sustained low strings` |
| `tense strings building` | `a low cello held under the shot, rising two steps before it stops` |
| `epic orchestral score` | `low brass at a slow tempo, one hit on the cut, then silence` |

### 短剧默认 `N/A`

三条理由：

1. AI 生成的配乐质量普遍**廉价**，一进来就掉档
2. 配乐会跟台词**抢频段**，中文台词本来就密
3. **63% 的观众静音刷**，配乐不提供任何信息

**什么时候才该有**：片头 3 秒立调、爆点前 2 秒推、集末定格压住。**其余留白。**

---

## 四、静音是武器，但要用"near-silence"

Walter Murch 的说法叫 **emotional breath（情绪呼吸）**：

> 张力上升 → 峰值 → **短静默** → 新张力或释放。
> **停顿是逗号，不是句号。**

关键在：**真正的全静音很少用，因为它假。** 用的是 **near-silence**——把底噪压下去，不是抽空。

```
the room tone drops until only the lamp filament is audible
```

而不是：

```
N/A
```

**near-silence 的四种写法**（都可直接抄）：

| 目的 | 写法 |
|---|---|
| 重要揭示前 | `the street noise drops away until only her breathing is left` |
| 紧张对话中 | 撤配乐（`non_diegetic_music: N/A`），保留 soundscape |
| 特写内心 | `only the fabric of her sleeve and one intake of breath` |
| 让一句台词独自待着 | 不给音乐，只给底噪 |

**铁律：静默只能用在张力已经建立之后。** 没有铺垫的静默 = 观众以为播放器卡了。

---

## 五、小声音比大声音更不安

这是最反直觉的一条。

想要不安，**不要**写爆炸。写一个**不该出现的小声音**：

- 隔壁一声金属轻响
- 水管滴一下
- 地板某处"咔"了一下
- 灯管闪了一下同时嗡声断了半拍

观众会自己去找声源——**这就把注意力钉住了**。

反过来，一声巨响只能用一次，第二次就免疫。

---

## 六、五个病（对号入座）

| 病 | 症状 | 修法 |
|---|---|---|
| **真空** | 画面在屋里，声音只有对白 | 补底噪（灯/机/风/远处） |
| **点事件错层** | `slap / slam / bang` 写在 soundscape | 移到镜行，跟在动作后面 |
| **双重台词** | 同一句话在两处出现 | soundscape 只留环境和呼吸 |
| **写情绪** | `tense / eerie / lonely` | 换成具体声源 |
| **段间一样** | 每段 soundscape 结构雷同 | 换底噪，或换"最响的那一层" |

---

## 七、竖屏三条（跟横屏不一样）

1. **手机外放听不见低频。** 别靠 sub-bass 压气氛——小屏上它只是耗电。
2. **63% 静音观看。** 声音**不能承载关键信息**。凡是靠"旁白交代剧情"的段落，静音观看就废了——信息必须进画面。
3. **声音要比画面早半拍。** 切点前声音已经起来了，切过去观众就觉得在同一个空间。

---

## 八、跨段：声音是唯一的连续层

段与段之间是硬切，画面会换、光会变、脸会漂。**但底噪可以一直是同一个。**

写法：把上一段 `overall_soundscape` 的**第一层底噪**，原样搬到下一段。

```
段01: A fluorescent tube buzzing above the counter; ...
段02: The same fluorescent tube buzzing above the counter; ...
```

`the same` 这三个字，是段间连贯最便宜的手段。

**进阶**：让声音**跨过切点**——上一段结尾声音起，下一段开头声音落。画面切了，耳朵没切，观众感觉是一场戏。

---

## 八·补、配音选声与跨段绑声（后期对接）

> 本包稿子只管"谁开口、什么音色反差、哪句挂哪个槽"；具体 TTS 选声/分轨是后期流程。这里把稿面口径和后期配音对上，避免跨段变声、同性别串声。

1. **全片角色名册，一人一声**：每个开口角色定一个 `voice_id`，跨段绑同一声音版本；对接上游 `h3-short-drama-director/references/library/post/continuity-ledger.md` 的声音身份账。电话/免提另一端的角色，在其他段有图就绑同一槽，跨段声音接续（`dialogue-density.md` 声音槽位）。
2. **稿面声学描写就是选声标签**：`low quiet slow` / `high reedy quick` 这类音高·音质·语速反差，直接作为后期选声的八轴标签（音高/音色/语速/表现力/年龄/性别/角色/语气）。同性别两个开口者必须在这几轴上拉开（H26）；角色 A 不继承角色 B 的语气、节奏、口音。
3. **情绪走场次，基线引同一版**：同一段内只做情绪调制，声音基线（音色/语速底子）引用角色同一版本；跨段不许换声线。
4. **后期 TTS 对口型仍受嘴部阈值约束**：配音回贴画面时，归属判断仍按 `dialogue-speaker-lock.md` 嘴部占画高阈值；5s 级段 ASR 只验字不验人，9s 段声分离后按发声块时间码核归属。
5. **克隆授权边界**：克隆真人声音必须有授权，肖像与声音同权；优先从预设音色库选声，不擅自克隆他人声音。

---

## 八·补二、语气的声学参数与 TTS / 口型可吃边界

> 八·补 讲选声绑槽；本节补"一句台词的语气由哪些可命名声学环节构成、哪些视频模型 / TTS 真能吃到"。语速分档见 `dialogue-density.md §三`，本节不重复。**本节只管声音通道；脸与身体的情绪表达见 `acting-facs.md §八`。**

### 1. 六个可命名声学环节

稿面语气标签由这六轴拼成，不写"情绪饱满 / 语气自然 / 有灵魂"这类模型不执行的结论词：

1. **平均音高**：高 / 低 / 稳
2. **音高范围**：宽（起伏大）/ 窄（平、压着）
3. **轮廓与尾音**：升 / 降 / 平；尾音硬落 / 渐沉 / 上扬 / 飘
4. **语速**：对接密度篇慢 4.0 / 常态 5.0 / 快 5.5–5.8
5. **音量力度 + 起音**：响 / 轻、靠前 / 靠后；起音快击（怒、急）/ 慢起（悲、忍）
6. **发声方式（音质）**：气声 `breathy`、紧 `strained`、平 `flat`、哑 `hoarse`、尖细 `reedy`、暖 `warm`、薄 `thin`、发颤 `trembling`

### 2. 情绪 → 音质细化对照

在密度篇五轴表之外补发声方式与起音：

| 情绪 | 音质 / 发声 | 起音 | 音高范围 |
|---|---|---|---|
| **怒** | 紧、硬、压迫，辅音咬死 | 快击 | 窄而跳；冷怒压低，hot anger 更高更跳 |
| **惧** | 气声、发颤、虚 | 快而碎 | 窄、变化小 |
| **悲** | 轻、略带气声、疲惫 | 慢起慢收 | 窄、下沉 |
| **喜** | 亮、靠前、松弛 | 快而顺 | 宽、起伏 |
| **隐忍 / 沉思** | 压低、靠后、平 | 慢 | 窄 |
| **惊** | 屏息后短音，气顶上来 | 突起 | 一瞬拉开 |

### 3. TTS / 口型可吃边界（关键）

- **口型（画面嘴部）只对音节时长、开合、辅音负责**；音高、气声、音色、颤音、尾音走向主要走 TTS 选声与情绪调制，**不改变嘴型**。不要为了"听起来害怕"在画面段另写嘴部动作。
- **稿面能写**：语速档、音量力度、靠前 / 靠后、气声 / 紧 / 平 / 哑 / 颤等音质词、起音快慢、尾音走向——写在 `<d>` 前一句语气位；**不进 soundscape**（否则变环境音或表情，对接 `acting-facs.md §六`）。
- **稿面不写**：具体 Hz、音分、jitter / shimmer、HNR 等声学测量值——这些是后期 TTS 调参，投喂稿不承担。
- **情绪标签只选训练见过的情绪**；强度分档：弱 0.3 / 自然 0.6 / 强 1.0。

### 4. 落地模板（当…→做…，可直接抄进镜行）

- **当**角色压着火对峙 **→ 做**：`her voice low and tight, the consonants bitten off, a hard falling cadence on the last word: <d>…</d>`
- **当**角色强撑悲伤 **→ 做**：`her voice slow and breathy, coming from the back of the throat, the line trailing off low: <d>…</d>`
- **当**角色慌乱害怕 **→ 做**：`her voice thin and trembling, short uneven bursts, breath catching between words: <d>…</d>`
- **当**角色平静坚定 **→ 做**：`her voice even and firm, steady pitch, a clean falling end to the line: <d>…</d>`

### 5. 验收

- **机检 / 抽帧**：抽发声块中点帧，核对嘴部开合与音节数匹配；语气音质词落在 `<d>` 前一句而非 soundscape；稿面无 Hz / 数值类测量词。
- **人眼 / 耳判**：一句里音高走向、气声、起音与情绪方向一致（怒紧硬、悲轻慢、惧颤虚）；跨段同一角色音色基线没换；嘴部没被强行配声音情绪。

---

## 九、自检六条

1. `overall_soundscape` 里有**底噪**吗？还是只有事件声？
2. 有没有 `slap / slam / bang / knock` 这类**点事件**混进 soundscape？（该在镜行）
3. 有没有对白或画面内音乐被写进 soundscape？（会双重）
4. 有没有 `tense / eerie / oppressive` 这类**情绪词**？
5. 配乐是不是默认 `N/A`？如果不是，这段确实需要音乐吗？
6. 这段的底噪，和上一段是**同一个**吗？

---

## 十、同一段的两版

### 坏版（三层混成一锅）

```
overall_soundscape: A tense atmosphere; the envelope slaps down loudly; she says something threatening; ominous music builds.
non_diegetic_music: Dark, suspenseful, dramatic.
```

四个错：`tense` 是情绪不是声音；`slaps` 是点事件（该在镜行）；`she says something` 是对白（该在时间轴）；`ominous / dark / suspenseful` 全是情绪词。

### 好版（三层各归各位）

**镜行里**：

```
[Shot 1] ... her hand drives <Subject 4> flat onto the wood with a flat slap, the paper skidding a centimetre ...
```

**soundscape**：

```
A lamp filament ticking above the desk; a clock running somewhere behind the wall; the dry creak of the desk taking the weight; the room holding a low hum under it.
```

**配乐**：

```
N/A
```

差别不在写得多，在**每一样声音都知道自己该住在哪一层**。

---

## 十一、声音主观镜头：让观众听见他所听见

> 前三节管“声音住在哪一层”，本节管“声音是谁的耳朵”。
> 画面可以拍一个盲人的脸，但观众要知道他听见了什么；**声音不进入他的主观，盲人就只是一个戴墨镜的人**。

### 1. 四条硬规矩

1. **一个动机，重复三次**：鞋跟、拐杖、门铃、钥匙串——全片只选一个，第一次建立、第二次变调、第三次兑现。动机太多＝没有动机。
2. **点事件进时间轴，持续声进 soundscape**：鞋跟落地、拐杖点地、门铃响是点事件；店里的灯管嗡、街上的车流是底噪。不要把动机只写进 `overall_soundscape`，否则它会被当环境声平均掉。
3. **声音先过切点半拍**：上一位说话人还没闭嘴，鞋跟已经响在画外；切过去，观众已经被声音拽到下一个空间。**画面切了，耳朵没切**。
4. **角色看不见/背对/隔门时，声音承载信息，台词不重复**：他听见鞋跟，就知道她走到哪；不要再让另一个人说“她走了”。**声音给信息，台词给态度**。

### 2. 动机表（可直接选）

| 动机 | 第一次 | 第二次 | 第三次 |
|---|---|---|---|
| **鞋跟** | 画外一声，人物停住 | 三步靠近，停在他面前 | 远去，声音变小，他仍朝着声音的方向 |
| **拐杖** | 点地一声，建立“他在探路” | 点在门槛上，声音变空 | 点在水里，声音变闷 |
| **门铃** | 开门前响，观众先知道有人 | 没人开门，铃又响一次 | 门开了，铃还在响，人已经走了 |
| **钥匙串** | 腰间轻响，说明身份 | 放在桌上，金属碰木 | 被人拿走，只剩桌面空响 |

### 3. H3 落地写法

```
[Shot 1] ... a heel clicks once on the stone, off-screen right; her head turns toward it before the cut ...
[Shot 2] ... the same heel clicks three times, closer, then stops at the edge of the frame ...
overall_soundscape: The same fluorescent tube buzzing above the counter; a refrigerator compressor running behind the shelves; the street holding a low hum under it.
```

- 第一次只给**一声**，不要给完整脚步；观众会自己找声源。
- 第二次给**方向与距离**：`off-screen right` / `three steps closer` / `stops at the edge of the frame`。
- 第三次给**变化**：声音变闷/变空/消失；不要重复第一次的原句。

### 4. 四个病

| 病 | 症状 | 修法 |
|---|---|---|
| **动机太多** | 鞋跟、拐杖、门铃、风声全在响 | 全片只留一个，其他降成底噪 |
| **只写 soundscape** | 鞋跟写在环境声里，成片听不出方向 | 点事件移到时间轴，跟在动作后面 |
| **声音解释画面** | 画面已经看见她走了，声音还在说“她走了” | 声音给画面没有的信息（她走到哪/停在哪） |
| **用声音扛关键剧情** | 63% 静音观看时信息全丢 | 关键信息仍要进画面；声音只做情绪与方向 |

### 5. 自检四条

1. 这个段落的“声音动机”是什么？只说得出“环境声”＝没有动机。
2. 动机第一次出现时，是不是**一声**就够？给多了，观众就不找了。
3. 声音有没有**先于画面**半拍？画面和声音同时起，主观感就弱。
4. 关掉画面只听声音，能不能说出“这是谁的耳朵、他在哪个空间”？说不出＝声音还是环境声。

---

## 十二、声音地标与动作声打点

> §十一 管“声音是谁的耳朵”；本节管“声音是不是这个地方的”和“声音是不是这一拍的”。
> 两件事：**地点专属声（地标）** 与 **动作点声（打点）**。

### 1. 声音地标：地点专属声不是环境声

- **定义**：关掉画面，只听声音，能说出“这是哪”的那一个声。
- **数量**：全片 3-5 个，不要 19 个；一个地点一个主地标。
- **写法**：每镜最多一个地标；点事件进时间轴，持续声进 `overall_soundscape`。
- **判据**：把地标换成通用环境声，地点是否变成“任何老街 / 任何店”？是＝不是地标。

| 地点 | 地标 | 第一次 | 第二次 | 第三次 |
|---|---|---|---|---|
| **胡同** | 自行车链条 / 铃 | 一声链条 | 铃从画外靠近 | 铃声远去 |
| **店铺** | 门铃 | 开门一响 | 没人开门铃又响 | 门开了铃还在响，人走了 |
| **老楼** | 空调外机 | 低频嗡 | 嗡声断半拍 | 嗡声恢复，人已走 |
| **清晨街** | 扫帚 | 一下刮地 | 三下靠近 | 声音停在门口 |

### 2. 动作声打点：声音是节拍器

- 每个点声必须有**可见成因**：铃在门框上、拐杖在手里、鞋跟在地上、鞋盒在桌上。
- 一镜最多一个点声；点声跟在动作后面，不单独占一句。
- 点声可以**先于画面半拍**（§十一），但必须有方向 / 距离。
- **判据**：关掉声音，能否从画面看出这个声音的成因？不能＝声音是贴上去的。

| 动作 | 点声 | 写法 |
|---|---|---|
| **开门** | 门铃 | `the brass bell above the door swings once and gives one short ring` |
| **拄拐** | 拐杖点地 | `the cane's rubber tip taps the stone twice` |
| **试鞋** | 鞋跟落地 | `her heel settles on the stone with one dry click` |
| **成交 / 拒绝** | 鞋盒盖 | `the cardboard lid closes with a flat tap` |

### 3. 三个病

| 病 | 症状 | 修法 |
|---|---|---|
| **地标太多** | 每镜都有新声音 | 全片只留 3-5 个，其他降底噪 |
| **点声无因** | 声音响但画面没动作 | 补可见成因，或删声音 |
| **声音解释画面** | 画面已经看见，声音还在说 | 声音给画面没有的信息（方向 / 距离 / 变化） |

### 4. 自检

1. 这个地点的主地标是什么？说不出＝没有。
2. 全片地标超过 5 个吗？
3. 每个点声有可见成因吗？
4. 点声和持续声分开了吗？
5. 关画面只听声，能说出“这是哪”吗？
