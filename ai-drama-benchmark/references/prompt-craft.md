# 导演词库 · Prompt 写作手法提炼（prompt-craft）

> 来源：雾山精神病院Ⅱ(T5)、速魔(预告)、造神计划、韩国丧尸(韩制)、白礼纪(强写实刑侦)、無昼(真人参考) 六部片逐帧复盘；§1.8 补充「川树」运镜教学短片。
> 用途：写 H3 六段式 `detailed_description` 时**直接抄用**的英文短语库 + 手法决策规则。每条手法 = 观察证据 → prompt 写法。
> 原则：**不要写"电影感"这种空词**——所有手法都落到镜头、光、色、物、时的具体描述上。

---

## 0. 总纲：好 prompt 导演的 5 条铁律（六部片共性反推）

1. **每个镜头只干一件事**：揭示一个线索 / 传递一个情绪 / 完成一个动作。六个手法堆一个镜头 = AI 均衡稀释、全都不像。
2. **名词优先于形容词**：写 `a rusted red mailbox dripping dark liquid` 而不是 `a creepy box`。AI 对具体名词的还原度远高于情绪形容词。
3. **恐惧靠遮挡不靠怪物**：全部标杆的怪物揭示都是分级暴露（声→痕→局部→全貌）。prompt 里先写遮挡物（门缝/雨刷/毛玻璃），再写局部（一只眼/半张脸），最后才给全貌。
4. **道具是叙事货币**：关键道具（信箱/手机屏/纹身/病号卡）必须给独立微距特写镜头，≥1.5s，且前后镜头有因果衔接（线索链）。
5. **光即世界观**：不同世界/阵营/危险等级用色温区分，不靠字幕解释。prompt 里光要写到光源类型和位置（`a single warm tungsten bulb off-frame left`），不写 `dramatic lighting`。

---

## 一、镜头语法词库

### 1.1 极限浅景深微距特写（速魔/無昼/白礼纪）
- **观察**：速魔雨夜挡把、無昼锈蚀信箱、白礼纪纹身与手机屏——道具特写占全片镜头数的 15-25%，是节奏的"标点"。
- **prompt 写法**：
  - `extreme macro close-up on a rusted red mailbox, razor-thin depth of field, only the mail slot in focus, background dissolving into soft bokeh`
  - `shallow focus insert shot of a trembling hand gripping the gear shift, raindrops scattering across the lens`
- **决策规则**：一条线索/道具首次出现 → 给 1 个微距特写（≥1.5s）；同道具再次出现 → 只给中景，不再重复特写（省 AI 一致性预算）。

### 1.2 大光斑散景背景（速魔）
- **观察**：速魔夜景对话镜头，背景路灯全部化成大颗圆形光斑，人物半剪影。
- **prompt 写法**：`large circular bokeh orbs from distant street lamps filling the background, subject in half-silhouette, night portrait lens look`
- **适用**：夜戏对白——既掩盖 AI 背景穿帮，又天然有电影感。**AI 性价比最高的手法之一**。

### 1.3 竖空间恐怖构图（末日丧尸/韩国丧尸）
- **观察**：楼梯间仰拍、竖井俯瞰——垂直线条压缩画面，人物在竖框里显得渺小。
- **prompt 写法**：`low-angle shot looking up a narrow concrete stairwell, vertical lines compressing the frame, tiny figure dwarfed by the shaft above`
- **决策规则**：任何"追逐/逃亡/被注视"段落优先选竖向空间（楼梯/电梯井/窄巷），不要平地——竖空间 AI 废片率低且天然压迫。

### 1.4 门缝/遮挡物构图（無昼）
- **观察**：無昼"双门开一条缝、人影在缝中"镜头，恐惧全靠遮挡。
- **prompt 写法**：`seen through a narrow gap between half-open rusted doors, a dark figure barely visible in the slit of light, 90% of the frame occupied by door surfaces`
- **适用**：怪物登场前的最后一个镜头。

### 1.5 横屏素材装竖屏（韩国丧尸）
- **观察**：韩制横屏剧上下加黑边/模糊延展投放抖音。
- **决策规则**：本地管线直接生成 9:16 时不需此手法；但若引用横屏素材，用 `pillarbox with blurred edge extension` 而不是纯黑边。

### 1.6 长镜沉浸（白礼纪）
- **观察**：白礼纪 >10s 镜头占 34%——夜路车戏、行走在空间里的跟拍长镜，用真实感换密度。
- **prompt 写法**：`slow dolly follow behind the character walking through a dark underground parking garage, uninterrupted take, ambient sound only, no cuts`
- **决策规则**：每集允许 1-2 个 >8s 的长镜做"呼吸拍"，只用于①空间介绍②情绪沉淀③结尾定格。快切段里绝不插长镜。

### 1.7 运动模糊+雨夜（速魔）
- **prompt 写法**：`heavy rain at night, motion-blurred headlights streaking past, wet asphalt mirroring red taillights, camera whipping with the car turn`

### 1.8 电影感运镜八式（川树 · 每条自带叙事功能）★弱编码器友好

> 来源：抖音「川树拍点啥」《8个AI运镜提示关键词》（46.6s 教学短片，ID `iXiZbIJUfb0`）。
> 价值不在"怎么拍"，而在**每条都给了叙事功能**——运镜不再是炫技，是叙事工具。
> 第 8 式来源说明：音频转写只抓到 7 条明确条目，第 8 式只在画面字幕上——屏幕底部字幕原句为「大导演昆丁的最爱」（昆丁=昆汀·塔伦蒂诺），即昆汀招牌的**低角度仰拍**（从下往上拍，放大人物的"大"与压迫感）。OCR 自 `拉片_0930.mp4` 37.6–38.5s 帧确认。

| # | 运镜 | 英文关键词（直接抄） | 叙事功能 | 移植《活到放学》 |
|---|---|---|---|---|
| 1 | 双腿插开 | `low-angle shot framed between the parted legs` | 给对手压迫感 | ❌ 不收（动作片语法，校园规则怪谈风格不符） |
| 2 | 过腰 | `waist-level shot, camera at hip height, a prop crossing the foreground` | **让道具与人物产生关联** | ✅ 发绳 / 手抄本 / 断笔尖 的关联镜头 |
| 3 | 过肩 | `over-the-shoulder shot` | 两人对话 | ✅ SEG09 钱磊×赵鸣、SEG15 江砚×苏昭 |
| 4 | 反向包抄 | `arc shot travelling from behind the subject around to the front` | **制造局势反转** | ✅ SEG15 苏昭掉马（由背绕正） |
| 5 | 上帝视角俯拍 | `high-angle god's-eye view looking down` | 增加临场感 | ⚠️ 仅 SEG06 蒙太奇用一次 |
| 6 | 环绕运镜 | `360-degree orbit around the subject` | 把观众视线/情绪/节奏同时圈在画面中心；**隐喻无法逃脱** | ⚠️ 只在归雾钻体那一下给半圈，别全程（违反"镜头稳、不晃、灯不暗"纪律） |
| 7 | 虚实交切换 | `rack focus, focus pulling from the foreground to the background` | **转移视线 / 发现线索 / 埋伏笔** | ✅ 首选：江砚验真、SEG13 空教室发现苏昭 |
| 8 | 大导演昆丁的最爱（低角度仰拍） | `low-angle shot, camera positioned below the subject looking up, exaggerating height` | **放大人物的压迫感 / 主导感**（昆汀招牌：从下往上拍，让人显得"大"） | ⚠️ 偶用：只在"规则显形 / 灵者压场"那一下给威压感，别当常态（破坏"太正常的教室"美学） |

**决策规则**：
- 一个镜头**只挂一个运镜关键词**，不要 `orbit + rack focus + low angle` 堆一起（AI 均衡稀释）。
- 运镜关键词**放在该镜头描述的最前面**（弱编码器对开头权重最高）。
- 悬疑/惊悚题材优先用 **7（rack focus）** 和 **4（reverse arc）**：两者都不需要大幅运动，最贴"静态美学"，且废片率最低。
- 何时**自动**挂哪个（按剧情需要，不强制每条都挂）→ 见 `ai-director-craft/references/运镜自动调用规范.md`（调用纪律 + 与 build_segments.py 透传衔接）。

> **★ 治「H3 看不懂提示词」的关键用法**
> 这些关键词是**短名词短语**，正是被量化到 nvfp4 的弱文本编码器最容易抓取的形式。
> 写 `Over-the-shoulder shot. Rack focus to the blackboard.` 远比写 42 词的复合长句有效。
> 凡是模型"不听话"的镜头，先把它拆成 `机位关键词 + 一句一动作`，再跑。

> **交叉引用**：导演侧运镜转场规范见 `short-drama-director/references/camera-transitions-6types.md`，空间机位/轴线见 `spatial-topview-camera.md`——本八式聚焦"单一镜头的运动语法（挂哪个关键词）"，与之一致、互补不冲突。H3 投喂稿的六段式结构校验以 `ai-director-craft/check_h3.py` 为唯一权威。

---

## 二、光影词库

### 2.1 点光源低照度夜戏（白礼纪——本次最强写实来源）
- **观察**：白礼纪全片极暗，唯一光源常是手电/车灯/一支蜡烛/远处路灯，画面 80% 沉在黑里。
- **prompt 写法**：
  - `near-black night scene, the only light sources: a flashlight beam from off-frame right and the glow of distant highway lamps, 80% of the frame in deep shadow`
  - `single warm candle flame lighting one side of an old man's face, the rest of the room falling into darkness`
- **决策规则**：写实刑侦/恐怖夜戏一律"每镜头 ≤2 个光源"，并在 prompt 里写明每个光源的类型、颜色、方位。**光源越少，AI 越写实。**

### 2.2 青橙对撞（白礼纪/首尔尸线）
- **prompt 写法**：`cold teal moonlight ambience against a single warm orange practical light, cinematic teal-orange contrast kept subtle and naturalistic`

### 2.3 红色环境光=危险信号（雾山/無昼/首尔尸线）
- **观察**：三个片不约而同把"红色环境光整体染色"作为危险段开关。
- **prompt 写法**：`the entire corridor bathed in deep red emergency lighting, red light reflecting off wet floor`
- **决策规则**：红光只给"危险正在发生"的段落。红光出现 = 观众条件反射紧张，不滥用。

### 2.4 战术手电光束戏（末日丧尸）
- **prompt 写法**：`a tactical flashlight beam cutting through dust-filled darkness, volumetric light cone, the beam sweeping slowly across a wall of missing-person posters`

### 2.5 屏幕光源（白礼纪/雾山）
- **prompt 写法**：`a phone screen glowing 23:21 in the dark, cold blue screen light upward onto the character's face`
- **适用**：深夜独处/收到消息/倒计时——屏幕光同时完成照明与信息交代。

---

## 三、色彩基调词库

| 基调 | 观察来源 | prompt 短语 |
|---|---|---|
| 高去饱和战争灰 | 造神计划 | `heavily desaturated cold grey palette, almost monochromatic battlefield, only blood and fire keep saturation` |
| 粗野主义混凝土 | 造神计划 | `brutalist concrete megabunker, raw board-formed concrete walls, monumental cold architecture` |
| 雪山基地双色调 | 造神计划 | `snow-covered mountain research base, white snow against black concrete structures, high-contrast winter palette` |
| 青蓝夜戏写实 | 白礼纪 | `deep blue night grade, practical light sources only, naturalistic low-key cinematography` |
| 暖乡土日光 | 丧尸村(T4) | `warm natural daylight, rural Chinese village textures, earthen walls and green fields` |
| 双世界双色调 | 雾山(T5) | `World A: cold blue night palette / World B: warm creamy daylight — color temperature itself tells the audience which world we are in` |

---

## 四、恐怖/悬疑专用手法

### 4.1 恐惧分级暴露（雾山——规则降临直接移植）
- **四级**：①先给**声音**（抓挠声/呼吸声）②再给**痕迹**（血手印/抓痕）③再给**局部**（一只眼/半张脸/手指）④最后才给**全貌**（1 个镜头， immediately cut away）。
- **prompt 组合示例**：
  - L1: `close-up of a door, faint scratching sound from the other side, the doorknob slowly turning`
  - L2: `five bloody scratch marks gouged into a metal locker door, still wet`
  - L3: `a single pale eye visible through the cracked door gap, unblinking`
  - L4: `the creature fully revealed for one second under strobing light — then hard cut to black`
- **决策规则**：一集内每级只出现一次，L4 全集最多 1 次。

### 4.2 感染/异变过程渐变（韩国丧尸）
- **观察**：眼部超微距感染特写——血管扩散/瞳孔变色，用"过程"代替"跳吓"。
- **prompt 写法**：`extreme close-up of a human eye, thin red blood vessels slowly creeping across the white, iris darkening, micro detail skin texture`
- **适用**：AI 逐段生成天然适配"渐变"——比一次性怪物全貌废片率低一个数量级。

### 4.3 道具线索链（雾山）
- **规则**：每个关键线索 = 独立微距特写 ≥1.5s，且镜头顺序构成因果：`发现道具 → 特写细节 → 角色反应 → 新方向`。
- **prompt 模板**：`insert macro shot of a patient wristband, room number 304 clearly legible, shallow depth of field, held for a beat`

### 4.4 怪物设计锚点（速魔/無昼）
- **观察**：速魔"巨眼占满画面"的局部揭示比怪物全貌更恐怖；無昼的怪物始终在动态模糊中。
- **prompt 写法**：`a single colossal eye filling the frame, wet reflective surface, pupil contracting` / `the creature never fully in focus, always partially hidden by rain, steam or motion blur`

---

## 五、节奏与结构手法

### 5.1 快切配比实测（六部数据）
| 片 | ASL | 中位 | ≤2s 占比 | 定位 |
|---|---|---|---|---|
| 造神计划 | 2.09s | 1.67s | 66% | 战争/爆发段天花板 |
| 韩国丧尸 | 5.32s | 2.90s | 36% | 恐怖+情感混合 |
| 雾山Ⅱ | 5.00s | 3.33s | 12% | 解谜信息流 |
| 速魔 | 5.70s | 4.03s | — | 预告节奏 |
| 白礼纪 | 29.73s | 3.92s | — | 长镜沉浸（>10s 占 34%） |

- **决策规则**：动作段抄造神计划（≤2s 占 60%+）；解谜段抄雾山（2-4s 为主）；氛围段抄白礼纪（>8s 长镜）。**按场景功能选轨，不取全局平均**（见 dualtrack-pacing.md）。

### 5.2 静态定格收尾（雾山/韩国丧尸）
- 每段/每集最后一个镜头：群像静止定格 2-3s + 悬念字幕/音效钩子。
- **prompt 写法**：`all characters frozen mid-reaction, static held frame, subtle ambient sound, no camera movement, 3 seconds`

### 5.3 集间长间隙 = 喘息+钩子
- 实测各片集与集之间都有 >20s 的氛围长镜（风景/空镜/角色独处），既是喘息也是下集钩子。合集类（無昼）间隙可达 280s——平台合集的标准间隔结构。

### 5.4 世界导航标题卡（雾山）
- 换世界/换地点/时间跳跃必打：`「地点【X世界】」`竖排大字卡 1-1.5s。防迷路成本极低、收益极高。

---

## 六、字幕与声音

- **双语小字幕**（速魔/韩国丧尸/首尔尸线）：中文主字幕 + 底部小号英文，位置统一画面下沿 1/6 处。韩式质感来源之一。
- **音效钩子**：段落最后 0.5s 塞一声非画面内音效（金属刮擦/心跳/低频轰），下一钩子在 2-3 镜内兑现。
- **H3 soundscape 写法**：`overall_soundscape` 里把钩子音写明：`a single metallic scrape from an unknown source at the very end, held in silence`

---

## 七、直接套用：《规则降临》组合示例

**场景：陆衡发现规则卡片线索（S 任意段）**
```
1. establishing: slow push-in on a rusted mailbox in an abandoned corridor, red emergency light strobing (雾山红险 + 無昼信箱)
2. macro insert: extreme close-up of a rain-wetted rule card, razor-thin depth of field, the sentence "规则三：子时后不要回应敲门声" in focus (速魔微距 + 道具线索链)
3. reaction: close-up of 陆衡's face lit only by the card's edge glow, single cold practical light source (白礼纪点光源)
4. sound-only escalation: door at the end of the corridor, faint scratching, doorknob turning (恐惧分级 L1)
5. held static frame: 陆衡 frozen mid-step, eyes fixed on the door, 3 seconds, no movement (定格收尾)
```
每镜一个功能；光各归各；恐惧分级推进——此即"把提示词写好的导演"的工作方式。

---

## 八、电影感的核心纠偏（减法 > 堆字数 · 来自《蚀轨》长片实践）

> 实测结论：AI 视频的"电影感"**不靠 prompt 写得多长多全**，靠三件事——① 统一视觉圣经（镜头/调色/黑位/光位全片锁死一致）② 减法写作（一镜一事、黑位压 80%、长停、声音当半条边）③ 参考图质感（Ref2VA 图决定 70% 观感，低照度单光/浅景深/颗粒的实拍感图，不是默认平光渲染）。
> **反模式**：单段塞 4-5 个事件 = TV 覆盖感；每段强制定 2000 词 = 约束越多 AI 越平均化 = 每样来一点的平淡（正是 AI 味来源）；参考图用默认全亮全清晰渲染 = 文字救不回的平光感。
> **正解写法**：`Extreme close-up, shallow DOF, a single [LIGHT] from [DIR] rakes across the face, 80% of frame in shadow, he looks back over his shoulder not at camera, camera holds four seconds, barely breathing.` —— 一个光 + 一个动作 + 一段静默，长度服从情绪不服从字数。
> 完整规范见项目文件 `蚀轨_电影感视觉圣经.md`（光位表/参考图出图模板/声音圣经/场景光位表）。

---

## 九、情感/治愈类导演手法（来自《小狗不会说话·LibTV》）

> 标杆数据：193.6s 竖屏 9:16；硬切检测≈0（阈值降到 0.05 仍近乎 0）；运动能量均值 13.8/255，全程 10-20 平稳无脉冲；亮度 61.9 / 饱和 60.8 / 红蓝比 1.22（暖）。与库内 T1-T8 的"快切脉冲驱动"形成对照——**证明节奏工具随题材切换**。

- **核心 craft：用行动证明情感（show don't tell）**。角色（狗）的爱与忠诚全部由"它做了什么"呈现，而非台词——这正是 AI 剧最该学的一课：模型不擅长演台词，但擅长演"动作 + 后果"。
- **节奏**：放弃快切脉冲，用 `slow continuous take, gentle camera drift, cross-dissolve between emotional beats`；运动能量锚定 10-20/255（温柔活着，不是冻结 2.97 也不是爆发 140.9）。
- **光色**：`soft warm natural light, medium exposure, no low-key shadow play`；暖色偏自然，不堆红色危险色。
- **钩子**：前 3 秒用"一个情感前提的动作"怼脸（狗的某个忠诚举动），而不是 jump-scare 或空镜氛围。
- **结尾**：淡出/定格（本片 190s 后运动掉到 1.1 = 淡出卡），留情绪余韵。
- **跨类型可借鉴**：所有需观众代入情感的段落（告别/守候/救赎/等待）；也治"人物是静止物体、无可见 stakes"通病——让人物每镜都有**可见行动或代价**。
- **prompt 写法要点**：
  - 情感传达：`show the loyalty through action — the dog [具体动作: blocks the door / waits at the threshold / nudges the owner awake], not through dialogue`；每镜一个动作锚点。
  - 节奏：`long unbroken take, the camera barely breathing, cross-dissolve into the next quiet beat`；禁塞快切。
  - 视觉：`warm afternoon light through a window, natural color, gentle grain, no harsh shadow`；中亮调不压黑位。
