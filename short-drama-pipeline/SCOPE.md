# 技能范围与收敛（SCOPE）

> **2026-11-08 全审计版**。当前 **活跃 12 · 已归档 4 组**。归档不删文件，`skills_backup/` 里可随时取回。
> **硬规则：任何创作动作必须先加载技能，未加载不得动笔。**
> **完整时机表（含「什么时候不该用」）**：`references/技能使用时机表.md`

## 一、当前活跃 12（含必加载时机）

| # | 技能 | 层 | 职责 | 必加载时机 | 输入 → 输出 |
|---|---|---|---|---|---|
| 1 | `short-drama-pipeline` | 总控 | 阶段路由 / 闸门 / 冲突裁决 | **任何创作动作第一步** | 需求 → 调用链 |
| 2 | `ai-director-craft` | 想法 | 五问卡 / 十问 / 诊断纪律 / 翻车实证库 / 打戏补强 / 资产出图词（场景·道具） | **落笔前**、甩片诊断 | 需求 → 想法落表 |
| 3 | `short-drama-factory` | 剧本 | 立项 → 大纲 → 分集 → 单集（E1~E26 / S1~S8 机检） | 写剧本 / 小说改编 | 想法 → 剧本 |
| 4 | **`role-prompt-craft`** | **角色资产** | **角色提示词唯一入口：三词族路由 → 内核三问 → 十一维选词 → 四格设定卡 → 机检（2026-11-08 入流水线）** | **出角色卡 / 改角色 / 生图前** | **角色内核 → 可复制提示词 + 设定卡** |
| 5 | `h3-shot-detail` | 镜头 | H3 镜头级细节 R1~R16 + 骨架机检 | 写分镜 / H3 投喂稿 | 剧本 → 镜头稿 |
| 6 | `novel-staging` | 站位 | 开场站位：认图 → 俯视平面 → 程序写走位句（8 道门禁 + 可拖 HTML 报告） | **群戏 / 多人同场 / 座位关系** | script.json → staging.json + 走位句 |
| 7 | `minimax` | 格式 | H3 六段式格式唯一权威 + 媒体生成脚本 + Ref2VA 图槽契约 | **投喂前** | 镜头稿 → H3 提示词 |
| 8 | `comfyui-run` | 执行 | 模型选型 / VRAM triage / workflow 重载 / 渲后验片 | 出片、卡死、**验片** | 提示词 → 成片 + 验片报告 |
| 9 | `sd-qc-engine` | 质检+后期 | 一致性台账 / 剪辑转场 / 声音设计 / BGM / **素材三态装配 + 缺口镜回流** | 出片后 | 成片素材 → 质检报告 + 装配方案 |
| 10 | `short-drama-teardown` | 扒剧+取片 | 成片 → 逐字稿 → 还原剧本 → 骨架卡；**含抖音下载器** | 扒剧 / 拉片 / 取参考片 | 视频 → 骨架卡 |
| 11 | `ai-drama-benchmark` | 标杆 | 题材参数 / 双轨节奏 / 视觉统一 / 导演词库 | 选题 / 对标 | 需求 → 参数 |
| 12 | `forest-laoli-h3` | H3 补充 | H3 防崩专项（穿门融化 / 同框分身 / 物理死锁 / 门窗状态锁）+ `h3_lint.py` H29–H33 | H3 成片前防崩 | 镜头稿 → 防崩清单 |

> **补充权威（2026-11-03 收编 · 2026-11-08 入表）**：`forest-laoli-h3` 见上表第 12 行，定位为 **H3 防崩专项补充层**——只提供词根清洗 / 门窗状态锁 / 穿门融化 / 同框分身 / 物理死锁等「成片前防崩」规则与 `h3_lint.py` 的 H29–H33 子项；**H3 六段式格式权威仍归 `minimax`，镜头级细节权威仍归 `h3-shot-detail`，角色提示词权威归 `role-prompt-craft`**，四者不冲突。其 `h3_lint.py` 作为补充机检（`drama_runner` 里标 `soft`，不替代 `check_h3.py` / `gate_check.py` 的拦停权）。

**非技能参考资料（不占名额、不被自动加载、按需读）**：

| 资产 | 位置 | 用途 |
|---|---|---|
| 创意机制库 284 | `~/.workbuddy/creative-mechanisms/INDEX.md` | 这场戏不知该怎么拍时，grep 找 Creative DNA 机制 |
| 打戏补强 8 份 | `ai-director-craft/references/打戏补强/` | 定档 R1/R2/R3 + 11 环动力链 + 冲击帧 + 创意转场 |
| **AI 剧本与脚本创作 · 实操手册**（2026-11-08 入库） | `short-drama-pipeline/references/AI剧本与脚本创作_实操手册.html` ＋ `AI剧本与脚本创作_索引卡.md` | **学习 / 查口径冲突 / 带人练一轮**：三层文体对照、5 处过期口径、E1–E26 · S1–S8 · D1–D8 · R1–R16 汇总、四步练习闭环。grep 走索引卡，人读走 html |

> 手册是**教学汇编，不产生新规则**：不占技能名额、不进 §三 必加载矩阵、不接 `drama_runner`、不改 `registry.json`。任何硬规则冲突回 `references/规则归属矩阵.md §六` 与各技能 `SKILL.md` 原文裁定。

配套脚本（不属于技能，但同属交付链）：
- ~~`空中封锁_H3/skeleton_guard_en.py`：H3 英文-body fork，R1–R18~~ **⚠️ 2026-11-11 审计：该文件在磁盘上不存在，是死链，已划掉。** R1–R18 口径现由 `h3-shot-detail/SKILL.md`、`forest-laoli-h3/scripts/h3_lint.py` 与各单点机检脚本承接；本行仅存历史出处，不要再按路径找文件。
- `comfyui-run/scripts/verify_render.py`：渲后验片
- `sd-qc-engine/scripts/gate_check.py`：六道闸门（`--model h3`）

## 二、已归档（2026-11-01 合并，不删文件）

| 原技能 | 去向 | 理由 |
|---|---|---|
| `duanju-jianji` | → `sd-qc-engine/references/`（`assembly-workflow.md` / `pacing-rules.md`） | 仅 2 份通用剪辑知识，与 sd-qc-engine 的剪辑转场重叠 |
| `douyin-video-ref-download` | → `short-drama-teardown`（`references/douyin-download.md` + `scripts/dl_douyin.py` 等 4 个） | 本质是工具脚本不是技能；取片与扒剧本是同一条动作的前后步 |
| `xiaoluo-ai-drama` | → `skills_backup/merged-out-20261101/` | 已移出；**11 份资产出图词并入 `ai-director-craft/references/资产出图词/`**，其余 8 份重复弃用 |
| `short-drama-director` + 12 个 `sd-*` | → `skills_backup/20261031/`（5 份核心依赖已并入 `sd-qc-engine`） | Seedance 2.5/2.0 的 12 子技能体系，H3 项目用不上 |

**归档位置**：
- `skills_backup/20261031/` —— manju-laoli 全套原件
- `skills_backup/merge-20261101-200427/` —— 本次合并前的完整快照
- `skills_backup/merged-out-20261101/` —— 移出的两个技能

**需要时怎么办**：从 `skills_backup/` 拷回 `skills/` 即可，不要重新下载。核心依赖已自包含进 `sd-qc-engine`，正常不需要。

## 三、必加载矩阵（硬规则 · 未加载不得动手）

| 任务 | 必加载顺序 |
|---|---|
| 写剧本 / 大纲 / 改编 | `short-drama-pipeline` → `ai-director-craft` → `short-drama-factory` |
| **角色卡 / 人物提示词 / 定妆图** | **`short-drama-pipeline` → `role-prompt-craft`**（先定词族，别混画风） |
| **画风判档 / 定妆图进 Ref2VA 槽** | **`short-drama-pipeline` → `ai-director-craft`（画风铁律 §八）→ `role-prompt-craft`（出图词）→ `comfyui-run`（ref 槽 + 提交守卫）** |
| 写分镜 / H3 投喂稿 | `short-drama-pipeline` → `ai-director-craft` → `h3-shot-detail` → `minimax` |
| 群戏 / 座位关系 | 上链 + `novel-staging`（在 `h3-shot-detail` 之前） |
| 出片 / 卡死 / 显存溢出 | `comfyui-run` |
| 出片后验片 | `comfyui-run`（verify_render）→ `ai-director-craft`（看抽帧做诊断） |
| 扒剧 / 拉片 / 取参考片 | `short-drama-pipeline` → `short-drama-teardown`（含下载器）→ `ai-drama-benchmark` |
| 质检 / 后期 / 声音 | `short-drama-pipeline` → `sd-qc-engine` → `ai-director-craft` |
| 选题 / 对标 | `short-drama-pipeline` → `ai-drama-benchmark` |

> **未经上述加载链，不得直接动笔或动脚本。违反 = 返工。**

## 四、四道闸门（不可跳过）

| 闸门 | 内容 | 谁把关 |
|---|---|---|
| 0 · 想法 | 五问卡：谁 / 要什么 / 卡在哪 / 怎么翻 / 钩子 | `ai-director-craft` |
| 1 · 文本 | factory E1~E26 + 台账 S1~S8 | `short-drama-factory` |
| 2 · H3 | `skeleton_guard.py` R1~R16 + `check_h3.py` + `gate_check.py --model h3`，**0 红** | `h3-shot-detail` / `sd-qc-engine` |
| 2c' · 丰富度（**提示级·不拦停**） | `丰富度槽位机检.py` D1 环境事件/D2 光配方方向/D3 第二时间线，黄灯提示；**不建闸、不进 0 红判据**（§210 R-P4 全人判，画面成立归人眼 §201） | `ai-director-craft`（`流水线.py` Step 2c' 自动跑） |
| 3 · 成片 | `verify_render.py`（有人声 / 有运动）+ 人眼抽帧 | `comfyui-run` + `ai-director-craft` |

> 闸门 2 的 **0 红 ≠ 能看**；"有没有人声 / 有没有看点"由闸门 3 管。

### 四道闸门之外 · 项目级顺序门禁（2026-11-08 第四十七轮补）

四道闸门判的都是「**这一份文本质量好不好**」；没有一道判
「**这一层产物是不是按序产生了**」。于是「没大纲就写正文」「没场次表就填分镜」
这类**流程越级**，所有文本机检都会绿灯。

```bash
python "~/.workbuddy/skills/ai-director-craft/scripts/流程顺序机检.py" <项目目录> [--track ai|live]
```

| 轨 | 七层顺序 | 权威 |
|---|---|---|
| 真人短剧 | 选题/一句话 → 全剧大纲 → 人物 → 分集台账 → **分场大纲** → 单集正文 → 精修机检 | `short-drama-factory` Step 0~6 |
| AI 漫剧 / H3 | 立项锁 → 分集 → **分场/分段表** → 分镜剧本 → H3 投喂稿 → 图槽资产 → 机检验片 | `short-drama-factory` **Step 2.5** + `ai-director-craft/references/分场分段表模板.md`（A/B 双轨，**唯一执行权威**） |

**刻意不接进 `drama_runner.py` / `格式契约.py`**：那两者管的是
「检查器 ↔ **单个文件**的体例匹配」，本脚本吃的是「**项目目录**的产物拓扑」，
不是一个维度，硬塞进 `accepts` 表反而会把目录误登记成一种文件格式。
→ **门禁维度不同，就不要共用一张契约表。** 本门禁由 Step 2.5 的命令显式调用，
并已接进 `ai-director-craft/scripts/流水线.py` 的**目录分流**（传入项目目录即自动跑，
红黄计入 `RESULT_PIPELINE`）——编排层按输入类型分流，不等于把目录塞进契约表。

> **权威收口（二次审计修订）**：`forest-laoli-h3/references/script-layer.md` §二/§五 只是
> **历史素材出处**。该技能在 §一 定位为「H3 防崩专项补充层」、必加载矩阵的「写剧本」链
> 不含它，把它列为执行权威＝引用一个读不到的文件，本轮诊断的悬空会原样复发。
> 唯一执行权威是 `ai-director-craft/references/分场分段表模板.md`（在写剧本必加载链内）。

> 判据极性提醒：本脚本查的是「**找不到好产物 → 报**」（反向判据）。
> 与 `分镜可拍机检.py` 的「**命中坏词 → 报**」（正向判据）**相反**：
> 词表清空时，前者会把好项目**全部误杀**，后者才会漏报。做退化测试别用反了。

### 四道闸门之上 · 库级元守卫与接线拓扑（2026-11-09 第五十轮补）

四道闸门判「这一份文本质量好不好」，项目级顺序门禁判「这一层产物按序产生了没」，
但**没有任何一道判「工具链自己坏没坏、12 个技能有没有被接起来」**：
第四十九轮造出 `skill_health.py` 却没 hook/CI 调它；`FOLDERS` 有 `0.5_扒剧`／`0_诊断`
两个目录而 `STAGES` 没有阶段（两轨永远进不了线）；46 个门禁型脚本里 20 个没进注册表。

| 层 | 守卫 | 查什么 | 谁调（唯一接线） |
|---|---|---|---|
| 库级单体 | `skill_health.py`（skills 根） | H1~H11：frontmatter／编译／自检／INDEX／注册表／白名单／**撞号台账** | `流水线.py` **Step -1** |
| 库级拓扑 | `接线覆盖机检.py`（本技能 scripts/） | K0~K8：阶段↔职责↔门禁、gate 可达、元守卫可达 | `流水线.py` **Step -1** ＋ `drama_runner.py self-test` |

两者都是**红灯阻塞**，都只读，都带双向反向验证（17/17 与 8/8）。
`--skip-health` 可显式跳过，但会打印「不判通过，只记跳过」——SKIP ≠ PASS。

**两条链各司其职（registry.chains 机器可读）**：
- `drama_runner.py` = **阶段闸门链**：按 manifest 顺序对**单文件产物**跑门禁、红灯拦停、写 manifest；是阶段顺序的唯一权威（`sole_gate_chain`）。
- `流水线.py` = **执行编排链**：按**输入类型**自动分流，补齐目录拓扑／多输入／本机环境／库级元守卫这些单文件链跑不到的门禁；不持有阶段顺序权威。
- 两者不重复自称唯一；`project_gates.single_entry_policy` 说的是**项目级顺序门禁的唯一调用入口**，与 `sole_gate_chain` 同名不同层级（冲突审查已裁定）。

`registry.json → skills[].check_roles` 给每条检查器标 `gate`（编排器必调、红灯拦停）／
`ondemand`（工具·生成器·诊断，显式调起）／`selftest`（守卫·回归，批量自检调起）——这就是「各司其职」的机器可读表，
K0 强制每条都有角色、K4 强制每条 gate 至少被一条**真调用链**执行（registry 声明不算，防「登记了就算接上」）。

## 五、权威不重叠（冲突裁决顺序）

1. 剧本 → `short-drama-factory`
2. 镜头细节 → `h3-shot-detail`
3. H3 格式 → `minimax`（官方六段式）
4. 站位 → `novel-staging`（staging.json）
5. 机检脚本 → 各技能 `scripts/`
6. 质检/后期 → `sd-qc-engine`

## 六、维护纪律

- 新增技能 → 先登记 `registry.json`（dir / group / stages / owns / not / entry / checks / version / track），再写 SKILL.md。
- 版本号写 SKILL.md 前 40 行 `version:`；`route.py --check` 会比对漂移。
- **不新增「总控 / 全流程」入口**；要加新入口，先合并旧的。
- 机检只验字面，不验事理；凡是「想法 / 逻辑」问题，必须过 `ai-director-craft` 的生成前强制卡，不能指望机检。
- **合并优先于新增**：功能重叠先做吸收，再考虑装新的。
- **新增检查器必须三件齐**（2026-11-09 第五十轮）：① 登记 `registry.json → skills[].checks` ＋ `check_roles`（gate/ondemand/selftest）；
  ② 至少接进一条**真调用链**（runner STAGES / 流水线 run / 一键体检 CHECKERS / 二级 SUBS）；
  ③ 跑 `接线覆盖机检.py`（K4/K6 会当场抓「登记了却跑不到」「野生门禁」）。
  只写文档不算接线——`接线覆盖机检.py` 刻意**不把 registry 声明当调用**。
- **并发写入后必须同步 INDEX 头部篇数**：H5 按 `len(references/*.md)+1` 实算，多一份文档不改数字就报红；
  已接 `流水线.py` Step -1，每次跑执行链都会核对。
