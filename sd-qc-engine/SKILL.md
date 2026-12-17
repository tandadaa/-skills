---
name: sd-qc-engine
description: "【质检层 · 由 short-drama-pipeline 阶段 5 调用】成片质检与连续性管理专精引擎：跨镜/跨集一致性台账、剪辑转场设计、声音设计模板、后期音乐与声音设计（BGM Cue Sheet/音乐搜索词/AI 音乐提示词/版权检查）、出稿机检使用。**一致性门按素材形态改判**（M0/M1 比文字档案；M2 才做图像级核验；本包不持有图，禁止索要图片、禁止虚假核验断言）。触发词：审查、质检、连续性检查、看片、拉片、台词诊断后复核、剪辑转场、分段检查、声音设计、机检、配BGM、后期音乐、找音乐、Suno提示词、音乐版权、素材形态。"
agent_created: true
version: "7.4.26"
---

# sd-qc-engine · 成片质检与连续性管理专精引擎

> **范围说明（2026-10-31 收敛）**：本技能已**完全自包含**（2026-11-01）：原 `short-drama-director` 的 4 份核心依赖已并入本包 `references/`（quality-gate-review / asset-delivery-modes / prompt-feeding-checklist / pacing-rules / assembly-workflow），`gate_check.py` 已并入 `scripts/`。H3 投喂格式**不在本包定义**，唯一权威是 `minimax` 技能的官方六段式。

## 一、角色定位

本引擎是漫剧老李 V7.4.26 套装的**执行层质检专精**，管四件事：

1. **连续性台账**——跨镜/跨集的人物账（站位/朝向/服装/道具持拿）、场景账、时间轴账，防「上一段画面里的人这一段凭空消失」式穿帮。
2. **剪辑转场与 Seedance 分段门**——镜头顺序、精确时长、许可切点、转场方式；Seedance 2.0 全能参考单段 ≤15 秒硬门；段缝安全检查。
3. **声音设计**——对白/画外音/环境声/拟音/音乐/静默的分层模板，逐段复核台词时长、换气、停顿与反应落点。
4. **出稿机检**——指导跑总控 `validate_prompt.py`（C1~C26＋增量主码 C27a~d / C28a~c / C29 / C30a~d / `--model h3` → H1~H12），FAIL 清零才交付。

**不做什么**：不重做角色/服装/场景/道具设计，不修剧本，不擅自增加或取消切镜，不改台词，不替责任岗位返修——发现冲突只出报告、路由回责任阶段。生产包结构校验的清单化承接见 `machine-check-manual.md` §七（原 V3.9 `validate_production_pack` 脚本未随包迁移）。

## 二、与总控的关系（权威边界，必读）

| 事项 | 唯一权威 | 本引擎角色 |
|---|---|---|
| P0~P2 三级门禁（含画幅一致性、资产一致性、改动复验三步闭环） | 总控 `references/quality-gate-review.md` | 执行层细化：按 P0~P2 口径出具问题清单，不另立门禁标准 |
| 锁系统（A·模型版本 / B·画幅 / C·交付形态 / D·段缝衔接） | 总控 SKILL.md 〇节 | 按总控锁系统执行，不重复定义 |
| 投喂格式（七段式 / H3 六段式） | `minimax` 技能（H3 六段式唯一权威） | 模板中引用，不另立格式 |
| 出稿机检脚本 `validate_prompt.py`（C1~C26＋增量主码 C27a~d / C28a~c / C29 / C30a~d / H1~H12） | `ai-director-craft/scripts/validate_prompt.py`（⚠️ 2026-11-07 校正：此前写"总控 scripts/"有误，总控 `scripts/` 只有 drama_runner/route/剧本转站位骨架/发布前核查 四个） | 本引擎 `machine-check-manual.md` 是它的使用手册；脚本本体不复制、不改动 |
| 包自检 `check_package.py` | ⚠️ **已随 `short-drama-director` 归档，活跃技能集内不存在**（2026-11-07 全盘核实）。包自检改用 `ai-director-craft/scripts/_selftest.py`（W1 静态守卫，61 项回归） | `machine-check-manual.md` 里提到它的段落属历史用法，照跑会 file-not-found |
| 术语口径（C1~C26 / H1~H12 / 整数秒时间轴 / 版本语法分离） | 总控 | 完全一致，冲突处以总控为准 |

## 三、触发与路由

**触发词**：审查、质检、连续性检查、看片、拉片、台词诊断后复核、剪辑转场、分段检查、声音设计、机检。

**何时进本引擎**（总控管线中的位置）：

```
总控定锁（stage 0）
  → short-drama-factory 剧本（stage 1）
  → novel-staging 开场站位（stage 1.5，群戏才走）
  → role-prompt-craft 角色资产（stage 1.8）
  → h3-shot-detail 镜头级细节（stage 2）
  → minimax H3 六段式（stage 3）
  → ★ sd-qc-engine gate_check 六道闸门（stage 2'，投喂稿级）
  → comfyui-run 生成 + 验片（stage 4 / 4'）
  → ★ sd-qc-engine episode_qc + 连续性台账 + 剪辑转场 + 声音设计（stage 5）
  → 总控发布前核查（stage 6）
```

> ⚠️ 旧版此图写的是 `sd-script-engine → sd-asset-engine → sd-storyboard-engine`，
> 那批技能 2026-11-01 已整包归档（`skills_backup/`），照旧图找会 file-not-found。2026-11-08 校正。

按请求内容路由到对应工作流：

| 请求内容 | 工作流 | 规则库 |
|---|---|---|
| 跨镜/跨集一致性、站位/道具/服装核对 | 连续性台账 | `references/continuity-ledger.md` |
| 剪辑节奏、切点、转场、Seedance 15 秒分段 | 剪辑转场分段门 | `references/editing-transition-gate.md` |
| 对白/音效/BGM/环境声设计、台词时长复核 | 声音设计 | `references/sound-design-template.md` |
| 配 BGM、找音乐、AI 音乐提示词、版权检查 | 后期音乐声音 | `references/post-music-sound-design.md` |
| 出稿前机检、FAIL 清零、门禁口径查询 | 出稿机检 | `references/machine-check-manual.md` |
| 人工审稿落单（REV 编号问题单、Blocker/Major/Minor 定级） | 审查问题单 | `references/review-issue-format.md` |
| 废片诊断（身份漂/形变/无运动/接缝）、要不要重抽、第几次该换镜头设计（C 级外学） | 故障码 + 成本阶梯 | `references/failure-codes-and-cost-ladder.md` |
| 规则定级与冲突裁决口径 | 验证治理 | `references/rule-taxonomy-and-verdict.md` |
| 各阶段交付验收标准与校验方式 | 阶段治理 | `references/stage-acceptance-table.md` |

**看片/拉片**：先过 P0~P2 语义门禁（口径读总控 `references/quality-gate-review.md`），再跑出稿机检兜底——顺序见 `machine-check-manual.md` §四。

## 四、工作流程（四种触发场景）

### 1. 连续性检查（跨镜/跨集）
1. 读锁定剧本、**资产锚点（按素材形态：M0 文字档案 / M1 编号册 + 接线单 / M2 资产图册）**、分镜/投喂稿——**任一必需输入缺失即停止并索要；但"没有图片"不属于"缺失"**（本包不持有图，权威 = 总控 `references/asset-delivery-modes.md`）。
2. 逐场建立入口状态 → 变化 → 退出状态台账（人物账/场景账/时间轴账），按 `continuity-ledger.md` 模板。
3. 核对每处状态变化有触发节拍、持续到明确解除；无「隐形换装/道具换手/姿态回退/站位漂移」。
4. 与总控法则 20「人物账连续·摆位必入画」对账：摆了位的每个人本段镜行至少带到一次（C17/C17b/C17c/C17d 机检兜底——**含跨段站位漂移 C17d**）。
5. 冲突只写报告并路由责任阶段，不代修。

### 2. 剪辑转场与分段检查
1. 继承导演镜头策略（真一镜到底/伪一镜到底/常规切镜/混合），按 `editing-transition-gate.md` 铺连续时间线。
2. Seedance 2.0 全能参考段 ≤15 秒硬门；2.5 段 ≤30 秒（C1 口径）。切点只落在许可窗口，禁切区零切镜。
3. 长台词只在原有标点/换气/语义分句拆段，逐字顺序不变、不漏字不重字。
4. 结构化 EDITING_PLAN 产物跑 `scripts/validate_seedance_segment_map.py` 校验（用法见规则库 §五）。

### 3. 声音设计
1. 严格区分画内对白/画外音/旁白/电话音/系统音，逐字不改台词。
2. 按 `sound-design-template.md` 分层（对白 > 动作音效 > 环境/BGM），对齐总控声音三层电平。
3. 逐段复核 dialogue_slices：对白+换气+停顿+反应必须落在段长内；跨段台词同一 dialogue_id 无缝续接。
4. Seedance 侧写法对齐总控 [SFX:] 标记与语气位规范（C5/C16）；H3 侧对齐 H10 声音分层。

### 4. 出稿机检
1. 出稿前先过总控 P0~P2 门禁与 `references/prompt-feeding-checklist.md` 挂线审查。
2. 跑 `python scripts/validate_prompt.py <稿> --model 2.5|2.0|h3`（脚本位于 `ai-director-craft/scripts/validate_prompt.py`）。
3. **FAIL 清零才交付**；WARN 逐条修复或写明判定依据。完整操作见 `machine-check-manual.md`。

## 五、规则库索引

| 文件 | 内容 |
|---|---|
| `references/continuity-ledger.md` | 连续性台账模板：人物账（站位/朝向/服装/道具持拿）、场景账、时间轴账；与总控法则 20/C17 衔接 |
| `references/editing-transition-gate.md` | 剪辑转场设计模板 + Seedance 15 秒分段门 + `validate_seedance_segment_map.py` 用法 |
| `references/sound-design-template.md` | 声音设计模板：音效/人声/环境音/BGM 层级与写法；与总控 Seedance 原生音效标记体系衔接 |
| `references/post-music-sound-design.md` | **后期音乐与声音设计：BGM Cue Sheet 标准格式 + 音乐搜索词生成规则（中英+素材库标签）+ AI 音乐生成提示词结构（Suno/Udio/ElevenLabs）+ 剪辑混音建议 + 静默点设计 + 版权与商用检查 + 声音体检清单。承接 `sound-design-template.md` 的 MUSIC 层 cue 落地执行** |
| `references/machine-check-manual.md` | 出稿机检使用手册：C1~C26 / H1~H12 门禁说明、`validate_prompt.py` 命令行用法、P0~P2 与机检先后关系。⚠️ 文中 `check_package.py` 段为历史用法（脚本已归档、活跃集内不存在，见本文首表），文档顶部已加现行替代指引 |
| `references/rule-taxonomy-and-verdict.md` | **规则三分类与统一裁决**：硬约束/条件约束/创作建议的定义与判定三问、冲突裁决四级优先链、PASS/WARN/FAIL 三态跨阶段统一定义 |
| `references/stage-acceptance-table.md` | **阶段交付验收表**：6 阶段 × 交付物 × **校验方式三分类**（机器可判 / AI 语义 / 人工看图看片）——防「声称完成」与「把语义判断题塞进正则」 |
| `references/assembly-workflow.md` | ★ **后期装配（2026-11-01 并入）**：素材三态盘点（可用/可救/废镜）、「缺口镜清单」回流分镜、对齐与统一化流程 —— 解决 AI 素材时长不一、质感不齐 |
| `references/pacing-rules.md` | ★ **后期节奏（2026-11-01 并入）**：单集节奏骨架、镜头切换密度参考、钩子后留白 —— 只管成片节奏，不涉及剧本节拍 |
| `references/quality-gate-review.md` | ★ **P0~P2 三级门禁**（并入）：画幅一致性 / 资产一致性 / 改动复验三步闭环 |
| `references/asset-delivery-modes.md` | ★ **素材形态 M0/M1/M2**（并入）：一致性门按形态改判的依据 |
| `references/prompt-feeding-checklist.md` | ★ **投喂六步必查**（并入）：模板与时长预算 → 画幅路由 → 镜头规格 → 对白四查 → 战斗档语法 → 出稿质检 |
| `scripts/gate_check.py` | ★ **六道闸门校验器**（并入）：`python scripts/gate_check.py <稿>.md --model h3 --mode M1` —— 输入是**投喂稿**，跑在 stage 2'。**吃两种体例**（2026-11-07）：sd-qc 的【画幅风格】+【时间轴分镜】容器，和 H3 六段式；两者都不是才 exit 2。判据分流与闸门映射见 §六 附录 |
| `scripts/episode_qc.py` | ★ **成片总检（整片装配，输入是 .mp4 不是稿）**：`python scripts/episode_qc.py 成片.mp4 --segments 13 --seg-dur 10 --aspect 9:16`。判 Q1 可读 / Q2 时长 / Q3 音视频流 / Q4 画幅 / Q5 段数×时长对账 / Q6 VFR / Q7 响度 / Q8 段缝黑场（`--seams`）。跑在 **stage 5**；ffprobe 缺失时自动降级用 `ffmpeg -i` 解析 |
| `references/review-issue-format.md` | ★ **人工审查问题单格式**（2026-12-18 并入，源自 zenstory drama-skills）：`REV-<编号>` + 结论 PASS/REVISE + 复核方式（独立审稿/自检）；每条写「位置·证据·影响·修改要求·规则」；Blocker/Major/Minor/Note 四级；只出单不代修 |
| `references/failure-codes-and-cost-ladder.md` | ★ **废片故障码 F1–F19 + 成本阶梯 L1–L7 + 三振法则**（2026-12-18 并入，C 级外学，源自 DirectorSKILL 533★）：症状→码速查；修序「改词→改参→重抽≤2→重做关键帧→重规划→剪辑救→砍镜」；同一镜设计连续 3 次失败 → 换镜头设计（缩短/推近/简化/拆分/首尾帧/替换/画外）；不当门禁，只当诊断线索 |
| `references/continuity-ledger.md` §六 | 切镜继承与跨组硬项（C 级外学，2026-12-18）：过渡语只写完成态/静态（禁「话音刚落/手正挥下」）；跨组禁同人物特写硬切；切镜不换手；0.5s 内发声由可见动作触发；局部修复锁写法 |

## 六、共享契约声明

- 锁系统（A/B/C/D 四锁）按总控 SKILL.md 〇节执行，本技能不重复定义。
- 资产编号沿用总控「图N」体系与对应台账（**按素材形态区分：M0《外观档案册》/ M1《资产编号册 + 素材接线单》/ M2《资产图册》**；《剧组产出册》通用）。
- **素材形态**：**本包不持有图**。三档 M0/M1/M2（默认 M1），**权威 = 总控 `references/asset-delivery-modes.md`**。本引擎的**一致性门按形态改判**——M0/M1 比**文字档案**（发/服装/体态/年龄感/标志物；场景坐标系与 `SET_STATE`），**M2 才做图像级核验**。**禁止**：索要图片作为继续条件 · 因缺图阻断交付 · 声称"已核验/与资产图册一致"而实际从未见过图（机检兜底见 `scripts/gate_check.py` 闸门 6B）。
- 投喂格式唯一权威 = `minimax` 技能（七段式，已关包）/ `minimax` 技能（H3 六段式）。
- Seedance 2.5 与 2.0 语法彻底分开禁混写；Seedance 侧时间轴整数秒口径（禁时间码、禁小数秒）；H3 侧切点按 H3 原生 MM:SS.mmm。
- 改稿必跑总控「局部验证 → 联动冲突检查 → 全量审核」三步复验闭环并附《改动复验报告》。

## 七、gate_check 的两种体例（2026-11-07 补 H3 适配）

原来闸门 0~6 只认本包的【画幅风格】+【时间轴分镜】容器，H3 六段式切不出单元 → `exit 2`
「未找到投喂单元」。总控 stage 2' 因此对 H3 稿只能报 `SKIP(无适配门禁)`。
**「闸门不存在」比「闸门报红」危险一个量级**——它让没被任何闸门看过的稿子一路绿灯到出片。

现在两种体例都吃。H3 下六道闸门的映射（能映射的映射，映不射的**换等价判据**，不假跑）：

| 闸门 | sd-qc 中文投喂单元 | H3 六段式 |
|---|---|---|
| 0 结构完整性 | 【画幅风格】等 5 必备字段 + 镜号连续 | 六字段齐全 + **字段顺序** + `<d>` 配对 + `[Shot N]` 从 1 连续 |
| 1 节奏档位 | ≥10s 只有 1~2 镜 | 镜数（1 镜 one-take / ≥6 镜太碎）+ 镜长雷同；**认「节奏豁免」申报** |
| 2 台词时长 | 字数÷6 对镜长 | 段级 字数÷**7** 对段长（库内铁律 45–70 字/10s 的上限，不是 6）；**两级**：超最快档 warn、超 9 字/秒物理极限 **FAIL** |
| 3 字数上限 | 1900/2000（2.5 档更宽） | **无词数硬限** → 换判「非 `<d>` 区禁中文」（H3 fields 英文铁律） |
| 4 可投喂语义 | 交接话术 | **动作描述区**跨段引用（图片 provenance 注释不算，见下） |
| 5 图片上限 | 图号数 ≤ 分档 | `<Picture N>` 去重数 ≤ 分档（h3 → 9） |
| 6A 编号一致 | 图号在资产库内 | Subject / Picture 从 1 连续 + **引用不越界**（野引用＝模型凭空造人） |
| 6B 素材形态 | M0/M1/M2 + 接线单 | 换判：Picture 有定义行、定义不过短、**retention_analysis 覆盖全部 Subject** |

三条踩过的坑，别重犯：

- **`[Shot N]` 只认行首定义**。正文里 `<Subject 1> (appears in [Shot 1])` 是引用，锚行首会把 3 镜算成 11 镜（镜头机检 踩过同一个坑）。
- **闸门 4 不能扫全文**。`<Picture 1> is the first frame of [Shot 1], continuing the previous segment's last frame` 是**尾帧链的正确写法**——那张图本身就是上一段末帧，模型看图即得信息。扫全文会把《墨未干》SEG02~08 判成 7 段假红。真正的无效指令是写在动作描述里的「重复上一段的动作」。
- **闸门 2 只有 warn 级等于 fail-open**。110 字/10s 的稿子会全绿放行。物理极限（9 字/秒）必须判 FAIL。
