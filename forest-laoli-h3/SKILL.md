---
name: forest-laoli-h3
description: "【H3 防崩专项 + 词根清洗 + A 门表演质量 + 成片量具 · 2026-12-13 吸收 v2.23.2 增量】forest-laoli-h3（漫剧老李）贡献：① `h3_lint.py` H1–H42 机检（含 H36 图槽越界 / H37 首帧槽位 / H38 接话时序 WARN）+ 34 回归用例；② A 门表演质量门禁 `acting_gate.py`（木偶病）、`render_audit.py`（成片三拍+冻结量具）、`seam_check.py`、`h3_assemble.py`；③ H3 词根级清洗、门窗状态锁、画外动作隔离、同框/依托物唯一锁、氛围层六件套。⚠️ 格式权威归 `minimax`、镜头/分镜权威归 `h3-shot-detail`、剧本层归 `short-drama-factory` Step 2.5、创作层打靶/证据链归 `drama-hit-and-proof`；本技能**不写剧本、不做分镜设计、不搬「H3 唯一权威」抬头**。触发词：H3 崩了、H3 出废片、废片诊改、H3 门禁、A 门表演、木偶病、成片量具、首帧槽位、词根清洗、四区肌肉、FACS、情绪配方、H3 投喂稿机检、漫剧老李、forest laoli、H3 六段式字段、Ref2VA 图槽、越轴、站位锁、H3 竖屏短剧。"
agent_created: true
version: "2.1.1+h2.23.2增量"
---

# forest-laoli-h3 · H3 防崩专项 + 词根清洗 (v2.1.1 + 2026-12-13 增量)

> **权威边界（2026-11-03 收编 · 2026-11-08 剧本层移交 · 2026-11-11 压薄 · 2026-12-13 增量吸收）**
> 本技能贡献：`h3_lint.py`（H1–H42 机检 + 34 用例）、四个生成/验片脚本（A 门/量具/段缝/组装）、H3 防崩词根纪律、表演/声音/物证知识层 refs。
> **格式权威归 `minimax`｜镜头/分镜权威归 `h3-shot-detail`｜剧本层归 `short-drama-factory` Step 2.5 + `ai-director-craft/references/分场分段表模板.md`｜创作层打靶与证据链归 `drama-hit-and-proof`**。冲突一律以上述为准；本技能不在「写剧本」必加载链里。
> **2026-12-13 吸收 v2.23.2 增量（经验证 34/34 全绿）**：H36 图槽越界 / H37 `<Picture 1>` 恒首帧 / H38 接话时序 WARN；4 脚本 `acting_gate.py` `h3_assemble.py` `seam_check.py` `render_audit.py`；35 篇 refs（表演意图/木偶门/声音层/物证可见性/导演三层/色彩等）。**包里的「H3 唯一权威 + 6 包路由」声明不搬**——与本地权威锁冲突。备份在 `C:/Users/谭/WorkBuddy/2026-12-13-17-46-09/_技能库备份_2026-12-13/`。
> v2.1.1 的六阶段 / G0 六锁 / 模式路由 / 二十一条铁律 / H1–H36 全表 / 逆向诊改流程已**整包迁入** `references/历史全景.md`（全文未删一字，按需读，不作生成依据）。
> `references/` 早期 20 篇为历史素材：`h3-format.md`、`h3-shot-grammar.md` 已废弃；`script-layer.md` 只留历史出处；`camera-movement.md` 的「唯一权威」抬头已作废。这些文件不物理搬走——全库有 30+ 处跨技能引用，搬走即断链。

## ★零、判据证据分级（2026-12-15 用户令 · 查库第一入口）

> 用户清算：「库里很多判据我都没检查过，不能当标准答案。」本技能会出错、库不等于对。

- **查任何判据前 → 先看 `references/判据证据总台账.md`**（`scripts/evidence_grade.py` 扫描全部 64 文件 857 条生成，可重跑（数字随库增长，以台账实时输出为准））。"库里有"不等于"对"，机检全绿不等于戏成立。
- **四级口径**：
  - **A** 本机 ≥3 次独立复现 → 可当默认口径，仍可被新证据推翻。
  - **B** 本机单次真跑/A-B 对照/仅轮次+泛实测（弱） → **用前现验**（重跑或人眼），禁直接当尺。
  - **C** 待验/构想/纯外学无本机跑 → 禁当尺，除非先本机跑过。
  - **D** 纸面原则/规格/陈述无实证信号 → 当线索不当尺。
- **当前分布（2026-12-16 重跑快照，重跑为准）**：A 0 / B 139 / C 32 / D 685 / N-A 1。**A=0 是关键发现**：没有任何一条判据在正文里写明"≥3 次独立复现"——证据声明与判据正文是分离的，记忆里说的"三次复现"没落回判据文件。
- **外学≠证据**：标题带"外学/外网/豆包第X轮"只是来源；正文有本机真跑才升 B，只有外学无真跑判 C。
- **新增判据 → 必须在正文内写证据三要素**（轮次 / 样本量 / 是否本机跑），否则扫描器一律判 D。写不出这三样，不许入库当判据。
- **重跑**：`python scripts/evidence_grade.py`（无参数用默认库根）。

## 一、还剩什么可用

| 用途 | 读哪里 |
|---|---|
| H3 稿子出废片 / 一直卡着 | `references/diagnose.md`（50 条症状 + 四维排查树）、`references/spatial-anchor-and-hold.md`（H28–H33 真机取证） |
| 出稿前逐项打勾 / 能不能交 | `references/checklist.md`（62 项）、`references/gates.md`（P0/P1/P2） |
| 国漫 3D 平光片 / 没氛围 | `references/atmosphere-and-light.md`（三层分工 + 段首六件套） |
| 交付剥壳 / 图槽防错位 | `references/delivery.md` |
| **段间接不上 / 十段拼长镜头 / 换场假 / 重跑一段后面全崩** | **`references/seam-same-frame.md`**（七步法：末帧写死→逐字复述→真末帧喂首帧槽→链式生成→五项验收→反向核对→黑帧换场；含本机尾帧节点50/404/406 接线与提交器旁路实录） |
| 词根黑名单与五遍清洗 | `references/h3-lexicon-cleanup.md` |
| **像木偶 / 表情不动 / 手没事干 / 手举着定格不动**（A 门质量，区别于 H 门生存） | `references/acting-puppet-gate.md` + `scripts/acting_gate.py`（A1–A8；**A8 手部定格**：hand/palm/arm + keep/stay/hold 且无第二动作 → 手整镜不动，YZ_H3__00236 实证举手定 5 秒）；意图层 `acting-intention.md`、听戏链 `acting-listen.md` |
| **首帧槽位 / `<Picture 1>` 是不是人物** | `references/first-frame-slot-and-beat-length.md`（H37 依据：Picture 1 恒首帧，人物从 Picture 2 起） |
| **物证/微动作写不准、读不出**（量词精度 vs 景别覆盖） | `references/prop-visibility-budget.md`（12-04 Z3 实跑：1mm 在画外无效，靠景别覆盖不靠量词） |
| **段间声音断 / 声音当噪音** | `references/sound-design.md`（三层分开，声音是零记忆重画里唯一连续的东西） |
| **导演级：机位物理高度 / 镜级光位 / 调度权力 / 三刀剪辑** | `references/director-command.md` / `director-blocking.md` / `director-cutting.md` |
| **成片验片：三拍分层 / 冻结检测** | `scripts/render_audit.py`；段缝 `scripts/seam_check.py`；组装 `scripts/h3_assemble.py` |
| 格式 / 分镜设计 / 剧本 | **不要在这里读** → `minimax` / `h3-shot-detail` / `short-drama-factory`；台词打靶与视觉证据链 → `drama-hit-and-proof` |

## 二、命令（复制即用）

```bash
python scripts/h3_lint.py 稿子.md --duration 12          # H1–H42 生存门
python scripts/ksr_director_gate.py 稿子.md              # K1–K7 导演判断门（C级外学·只查写没写）
python scripts/acting_gate.py 稿子.md                     # A1–A8 表演质量门（先过 A 再跑 H）
python scripts/seam_check.py 稿子.md                      # 段缝提示（文本层）
python scripts/render_audit.py --help                     # 成片三拍 + 冻结量具
python scripts/tests/run_tests.py                        # 34 用例零放水基线
python scripts/tests/check_docs.py                       # 改规则后必跑
```

- 第 5 条 = 34 用例零放水基线；第 6 条 = 改规则后必跑（机检码缺号 / 条目数漂移 / 引用死链 / 旧版残留）。库级体检 `skills/skill_health.py` H3 已递归实跑第 5 条。
- **顺序纪律**：A 门会改结构（补动作、拆镜），改完 H 门词数与维持句全变——先 A 后 H。
- 多段合稿自动切段；`--aspect 16:9` 仅在用户书面明确要横屏、且项目文件写明例外时传。
- FAIL 必须清零；WARN 逐条修正或在交付说明写清理由。退出码 0/1/2 可接 CI。
- 上游 v3.3.1 合入（2026-12-16）：H39 台词悬空/吞尾、H40 音视槽规格、H41 防硬烧字幕、H42 道具归属锁，**全为 C 级外学·只 WARN**。H39/H42 默认开（既有 34 用例基线不受影响）；H41 默认关，需 `--subtitle-guard` 显式开启；H40 仅 json 带 audios/videos 时触发。上游 H38=台词指向性，本地 H38=接话时序，同名不同物，各自保留。

## 三、防崩五条（真机实证，H29–H33）

1. 人绝不穿过门洞/窗洞/有框开口（半透明融化）；未开门段全程锁 `stays shut and latched`。
2. 段末有开门/关门变化 → `retention_analysis` 标 `partially_preserved`，段首锚点只锁墙面与固定家具。
3. 一镜最多两人，第二人禁写旁观动词；同段无显式走位时依托物与方位严禁跳变（防「一左一右两个林昭」）。
4. 门外敲门/脚步严禁写进 `detailed_description` 正文，只放 `overall_soundscape`（防门内人自己敲门）。
5. 禁「全蹲 `crouches on his heels` + 窄缝穿物动态过程」（卡 76% 与成片冻帧），改半蹲 + 物品已静置的结果态。

## 四、画幅

**画幅项目契约**：9:16 是唯一默认，禁 `auto` / 段间混用；16:9 仅在用户书面明确要横屏、且项目文件写明例外时启用，不能由执行方按「推荐档」自行切档。跨技能裁定见 `short-drama-pipeline/references/规则归属矩阵.md §六`。
