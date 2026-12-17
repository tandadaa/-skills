---
name: minimax
description: "MiniMax 媒体生成（视频/图/配音/音乐）。当用户需要调用 MiniMax 生成 AI 视频、角色与场景资产图、TTS 配音或 BGM 时使用；内置 ComfyUI MiniMax H3 全参考（图生视频）工作流的提示词适配。"
version: 1.1.1
license: MIT
metadata:
  category: media
  author: 谭大王
---

# MiniMax 媒体生成技能

封装 MiniMax 官方 API 脚本（视频 / 图 / 配音 / 音乐）+ **H3 全参考（图生视频）工作流**的提示词适配。

## 能力总览
| 能力 | 脚本 | 模型 | 模式 |
|---|---|---|---|
| 文生视频 T2V | `scripts/minimax_video.py` | MiniMax-Hailuo-2.3 / 02 / T2V-01 | 异步（建任务→轮询→下载）|
| 文生图 | `scripts/minimax_image.py` | image-01 | 同步 |
| TTS 配音 | `scripts/minimax_tts.py` | speech-2.8-hd / 2.6 | 同步 |
| 音乐 | `scripts/minimax_music.py` | music-2.5+ | 同步 |

**资产契约（不是生成能力，是生成前置闸）**：`scripts/asset_manifest_check.py`
Ref2VA 参考图容易出的崩法不是"没写槽位"，是**槽位写着、图根本没产**，H3 就自己编一张脸。
契约文件 `<项目>/assets/ref2va/index.json`（slot / type / ref / name / file / source / status）：

```
python scripts/asset_manifest_check.py <H3稿.md> --init   # 1) 按稿生成"这段要哪几张图"骨架
# 2) 按槽位出图 → 填 file、status=ready
python scripts/asset_manifest_check.py <H3稿.md>          # 3) 校验：槽位≤9 / 文件真在 / 稿内引用已登记
```
（稿件声明「素材形态：M0」时不喂图，本闸自动放行。）

## 环境
需要环境变量 `MINIMAX_API_KEY`（必填）与 `MINIMAX_API_BASE`：
- 大陆：`https://api.minimaxi.com/v1`
- 海外：`https://api.minimax.io/v1`
详见 `references/env-setup.md`。

## 官方用法参考
- 视频：`references/minimax-video-guide.md`（含 `[Push in]` 等运镜命令、时长/分辨率限制）
- 图：`references/minimax-image-guide.md`（含 9:16 等比例、seed、批量）
- 配音：`references/minimax-tts-guide.md` + `references/minimax-voice-catalog.md`（voice 按性别/年龄/语言选，emotion + `<#秒#>` 换气）
- 音乐：`references/minimax-music-guide.md`
- CLI 速查：`references/minimax-cli-reference.md`
- **H3 全参考官方提示词规范**（来自 ModelScope `MiniMax/MiniMax-H3` 仓库 `docs/`）：
  - `references/h3-base-prompt-guide.md`（T2V/I2V/FL2VA/L2VA 基础格式）
  - `references/h3-ref2va-prompt-guide.md`（Ref2VA 全参考六段式格式）

## H3 全参考（图生视频）提示词适配 · ComfyUI 工作流

官方定义见 ModelScope `MiniMax/MiniMax-H3` 仓库 `docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`（全参考 / **Ref2VA** 模式）+ `docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md`（T2V/I2V/FL2VA/L2VA 基础格式）。**本技能 `references/` 已存本地副本，实际文件名是 `h3-ref2va-official-en.txt` / `h3-base-official-en.txt`**（2026-11-07 校正：此前按上游 docs 名引用，本地按这两个名字找）。

> **你截图里的 ComfyUI 多图参考节点 = 官方 Ref2VA（Full-Reference）模式。** 下面这套六段式就是把官方格式直接喂进该节点。

### 模式解码（来自仓库 docs + scripts/readme）
| 模式 | 含义 | 你的工作流 |
|---|---|---|
| T2VA | 纯文生视频 | — |
| I2VA | 首帧图生视频 | — |
| FL2VA | 首末帧图生视频 | — |
| L2VA | 末帧图生视频 | — |
| **R2VA / Ref2VA** | **多参考 / 全参考图生视频** | ✅ 你用的 |

### ComfyUI 图槽 → 官方参考标签映射
> 全参考节点**最多 9 个图槽**，人物类可放 4~5 个；每段基础 5 槽，群像集扩到 9。

- 图1（人物主图，四视图/线稿最佳）→ `<Subject 1>`（人物一致性强锚）
- 图2（人物变体 / 配角）→ `<Subject 2>`（表情/姿态特写锁特定表演；群像段扩为多人物槽）
- 图3（场景参考）→ `<Subject 3>`（场景一致性强锚）
- 图4（首帧构图，可选）→ `<Picture 1>`（视频首帧/关键帧锚点；省略则 `summary` 去 `keyframe completion`）
- 图5（风格/光照参考）→ `<Subject N>`（半真人动漫调性锚；retention 用 `weak_reference`）
- 图6–9（群像扩展）→ 同框配角 / 道具 / 备用，封顶 9 槽

### 官方 Ref2VA 六段式提示词结构（直接喂 ComfyUI 节点文本，**全英文**）
对话/歌词/可见文字保留原语言放进 `<d>`，顺序固定：
1. `subject_definitions` — 定义参考内容与其标签（`<Subject N>`/`<Picture N>`/`<Video N>`/`<Audio N>`）
2. `summary` — 一句摘要 + 方括号任务类型前缀，如 `[reference generation]` / `[reference generation + keyframe completion]`
3. `retention_analysis` — 每条参考如何保留：`fully_preserved` / `partially_preserved` / `attribute_transfer` / `weak_reference`
4. `detailed_description` — 主体（生成任务 350–500 英文词）。开头 1–2 句定风格；`[Shot 1]` 无时间戳，后续 `[Shot N] At MM:SS.mmm, ...`；**只写动作+运镜+情绪+光影，不写外貌词**（由参考图锁定）
5. `overall_soundscape` — 环境音/物理音（1–4 句）
6. `non_diegetic_music` — 仅观众能听见的 BGM（1–3 句，无则 N/A）

### 必用标签与运镜词汇
- 说话人稳定 ID：`(S1)(S2)`，多人同说 `(S1,S2)`；画外音 `says in an off-screen voiceover`（其后注明 lips remain closed）
- 对话/歌词：`<d>[Language] 原文</d>`，逐字保留不改写；跨切 `<scenetrans>`；被结尾截断 `<cutoff>`
- 运镜写法 = 自然英文动作句（非堆叠标签）：`The camera pushes in with small amplitude at slow speed toward ...`
  - 类型：Zoom In/Out, Push In/Pull Out, Pan Left/Right, Truck Left/Right, Tilt Up/Down, Pedestal Up/Down, Arc Shot, Tracking Shot, Static Shot, Shake Slightly/Strongly, POV, Roll Clockwise/Counterclockwise
  - 幅度：`with small/large amplitude`；速度：`at slow/fast speed`（中幅/常速可省）

### 官方 h3-prompt-writing 技能同步（2026-10-24 首次核验 · 2026-11-01 复验）

> **来源（2026-11-01 订正）**：`github.com/MiniMax-AI/MiniMax-H3` → `skills/h3-prompt-writing`
> （MiniMax H3 Community License）。
> ⚠️ 此前记为 ModelScope，**不准确**：ModelScope 镜像 `MiniMax/MiniMax-H3` 只有 `docs/`，
> **没有 `skills/` 目录**。官方 skill 只发在 GitHub。两份 guard 文档在两边内容一致，但 skill 包（SKILL.md + Tips）只在 GitHub。
>
> **结论：不单独安装**——该技能的 `references/base-en.txt`（15773 B）与 `ref-en.txt`（23553 B）与本技能
> `h3-base-official-en.txt` / `h3-ref2va-official-en.txt` **MD5 逐字节一致**
> （`f63d793a7efc62a9e97302cce14b79ba` / `18415f88d84f552a02e38e93e57ce08e`），属同一份官方指南；重复安装只会产生两套权威。
> 同仓其余 8 个风格技能依赖 MiniMax Hub（`hub_*` 工具 / canvas 节点），**不可移植到通用 agent**，不要装。

**版本基线（复验时对照这段，先判断要不要联网）**：

| 项 | 值 |
|---|---|
| 官方 `h3-prompt-writing` 最后一次提交 | **2026-08-11** `docs(h3-prompt-writing): add tips for better results` |
| 该目录提交历史 | 2026-08-05 创建 → 08-09 澄清 agent-portable → 08-11 加 Tips（仅三次） |
| 本地首次同步 | 2026-10-24（比官方末次改动晚 2 个多月，已是最新） |
| 本地复验 | **2026-11-01**：base/ref 双 MD5 一致，SKILL.md 4 条 Tips 已全部吸收 |
| 结论 | **已同步，无需重复核验**；除非官方提交历史出现 2026-08-11 之后的新条目 |

> 核验方法（要重跑时照做）：① `api.github.com/repos/MiniMax-AI/MiniMax-H3/commits?path=skills/h3-prompt-writing`
> 看有没有新提交；② 拉 `raw.githubusercontent.com/.../skills/h3-prompt-writing/references/{base-en,ref-en}.txt` 做 md5sum 比对。
> 两步都不需要下载整仓。

**从该技能吸收的输出规则（叠加在六段式之上）**：

1. **时长必须对齐**：`detailed_description` 描述的总时长要匹配请求的视频长度（官方支持 **4–15 秒**）；写 10 秒就按 10 秒排镜头，不要写出 20 秒的信息量。
2. **参考标签全程一致**：`<Picture 1>` / `<Video 1>` / `<Audio 1>` / `<Subject N>` 在所有段落里指同一个东西，中途不得重新编号。
3. **宁具体勿抽象**：少用 "cinematic / beautiful / stunning" 这类词，直接写光从哪来、手在做什么、镜头怎么移——形容词对模型不产生画面。
4. **关键帧要交代连接方式**：I2VA / FL2VA / L2VA 必须说明首帧/末帧如何接入时间线（从哪一帧开始、到哪一帧收、中间怎么过去）。
5. **禁写成剧情梗概**：`detailed_description` 是按播放顺序的镜头描述，不是故事摘要；每个镜头都要有构图、主体、环境、动作、运镜、声音、参考内容生效点。

### 实操约束（本地 16G 显存 + 你的生产约定）
- **运动控「连续小幅」**：避免大转场/换装/瞬移；中等幅度转身/抬眼可。
- **特效分层**：金光、系统UI、灵麦抽芽、战神金翼标 `[FX]`，走后期合成（AE/即梦），不在图生视频 prompt 硬求。
- **时长**：5s×3 段拼 15s；单段 15s 易爆显存。9:16，人物放中下 1/3，头顶留天。
- **配音（2026-11-06 口径裁定，唯一裁定源见 `short-drama-pipeline/references/规则归属矩阵.md §六`）**：声音层全部由 H3 `<d>[Chinese]…</d>` 生成，**不做单独 TTS 块、不做后期配音替换**；一段有多句时**按镜拆、一句一个 `<d>`**，不合并进同一 prompt 块。台词量 **45–70 字/10s**。旧句里只有「合并进同一块」这半句作废；「不拆 TTS」仍现行。

### 单段模板（官方六段式 + 图槽映射）
```
【ComfyUI 节点输入】
图1（人物·<Subject 1>）：[苏禾_四视图/线稿]
图2（场景·<Subject 2>）：[公堂_场景概念图]
图3（首帧·<Picture 1>，可选）：[公堂_苏禾跪雪构图帧]
duration: 5.0 | 9:16

subject_definitions:
<Subject 1> is the young woman in 图1, with long dark hair, a worn grey prison robe, a thin blood line at the lip.
<Subject 2> is the open tribunal hall in 图2, snow on the floor, wooden pillars, hanging lanterns.
<Picture 1> is the first frame of [Shot 1], showing the woman kneeling in snow.

summary:
[reference generation + keyframe completion] The target video shows <Subject 1> enduring a flogging in <Subject 2>, beginning from <Picture 1>.

retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - hair, robe, blood line retained.
<Subject 2>: fully_preserved - hall layout, snow, lanterns retained.
<Picture 1>: fully_preserved - opening composition retained.

detailed_description:
The target video uses a cinematic, semi-real anime style with cold backlit snow and warm candle rim-light.
[Shot 1] A medium shot establishes <Subject 1> kneeling in snow inside <Subject 2>. A guard raises a wooden staff and strikes her shoulder; she grunts, spits a thin blood line, slowly lifts her head and curls her lips into a cold smile. Snow drifts in backlit wind as warm candlelight catches her bloodied cheek. The camera pushes in with small amplitude at slow speed toward her lips. <Subject 1> (S1), in a suppressed then cold voice, says: <d>[中文] 杀我？可边关三万军民的口粮，你们打算靠喝西北风撑过这个冬天？</d>

overall_soundscape:
Wind whips through the hall with soft snow hiss; wood staff impact and a faint grunt; fabric rustle as she shifts.

non_diegetic_music:
A low tense drum pulse at slow tempo, no swell.

【运动约束】小幅连续运动，无换装/瞬移。
【特效层】[FX] 系统面板金光（后期）
【台词/独白】[台词]（苏禾·压抑转冷笑）"杀我？<#0.8#> 可边关三万军民的口粮……"  @苏禾-音色（冷狠；speed≈0.95）
```

> ⚠️ 模板里的 `【台词/独白】` 后期录制块与 `<d>[中文]` 标签均为**旧版示例，已废弃**；现行写法见下方修订记录 + `short-drama-pipeline/references/规则归属矩阵.md §六`。模板原文保留不删（修订史本身是判断依据）。

## 修订记录（2026-11-05 · 提示词写法自学核验）

> 本节为**追加修订**，上方模板原文保留不删（修订史本身是判断依据）。以下三处经官方指南 + 多源交叉验证 + 本地实测规范确认为过期/错误，投喂时以本节为准。

1. **对白语言标签**：模板里的 `<d>[中文] …</d>` **改为 `<d>[Chinese] …</d>`**。官方 base / ref 指南与多份第三方拆解一致：`<d>` 内只放「语言英文全名 + 逐字原文」，中文写 `[Chinese]`、英文 `[English]`、日文 `[Japanese]`；双引号留给**画面上看得见的字**（招牌/字幕），不用于包台词。依据：`references/h3-base-prompt-guide.md §4.4`、MiniMax H3 官方 Prompt Guide、aigen.tw 中文拆解。
2. **「台词/独白合并进同一 prompt 块」已废弃**（见本文件 §实操约束倒数第一条）——⚠️ 同句里的「不拆 TTS / 不做后期配音替换」**仍然现行**，作废的只有「合并」这半句（2026-11-06 口径裁定，见 `规则归属矩阵.md §六`）。按 `ai-director-craft/references/H3台词与声音规范.md §五`：**按镜拆、一句一块**；一个 `<d>` 塞多句会被 H3 拆成多段乱停顿。同规范另立两条硬约束：说话者的**脸必须可见**（`flat off-screen voiceover with lips closed` 是呆片第一成因，只在真·画外音时用，且必须紧跟 `while his lips remain completely closed`）；10 秒段台词 **45–70 字**（低于 45 字＝空场）。
3. **六段全部用英文**：官方 ref2va 指南 §1「Write all six rewrite sections in English」，只有 `<d>` 内对白/歌词与画内可见文字保留原语言。`subject_definitions` 也在此列——合稿开头的「全局 subject_definitions」若用中文写，投喂前须翻成英文。
4. **`non_diegetic_music` 禁抽象情绪词**：官方明确「do not use abstract mood words or explain the emotional function of the score」。只写乐器、速度、节奏、强弱变化；`under tension / hanging / restrained / epic / sad` 一律换成物理描述。

## 安全
脚本 MIT 授权，仅向 MiniMax 官方 API 发 HTTPS 请求，读取 `MINIMAX_API_KEY` 环境变量，写入用户指定输出路径，无额外网络或命令执行风险。
