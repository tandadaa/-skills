# 打戏补强 · 最小闭包（8 份）

> **来源**：`manju-laoli-skill` V7.4.26（MIT）· 用户本地备份 `~/.workbuddy/skills_backup/20261031/`
> **装于**：2026-11-01　**性质**：按需参考，不进默认路由
> **为什么是这 8 份**：原包 128 份 references，本地 2026-11-01 整包吸收时只并进 17 份，
> 打戏/转场/定档三块留下缺口。这 8 份是补这个缺口的最小可运行闭包，96KB。

| 文件 | 管什么 | 什么时候读 |
|---|---|---|
| `tier-and-finisher-system.md` | **R1/R2/R3 动作强度定档** + 视觉巅峰大招与终结技体系（五要素/三幕/运镜11模式/特效生长三段论/呼吸帧） | 开打前先定档；写终结技时 |
| `kinetic-chain-11.md` | **11 环动力链**：意图→蓄力→重心→…→接触→形变→余势。关键重击必须逐环推导 | 写重击/绝杀，感觉"打得飘"时 |
| `impact-physics.md` | 物理碰撞反馈、重量、惯性、材质形变 | 打完人不像被打过 |
| `impact-frame-and-banlist.md` | **冲击帧分级**（白闪/顿帧/镜头震动分档）+ **战斗负面词库** | 打击分量不对；负面词不知道写什么 |
| `core-combat-laws.md` | 打戏核心铁律 | 打戏总纲 |
| `combat-cheatsheet.md` | 打戏速查库 | 赶时间时的速查 |
| `defense-evasion-rules.md` | 防守三态、闪避大幅化 | 有防守/闪避的段 |
| `creative-transition-library.md` | **创意转场手法库**（形状匹配/甩镜/闪白/画中画/大师招），D 锁第④类"技巧型转场" | 段与段之间想接得有设计感 |

## 边界（重要）

这几份原属 `sd-combat-engine` / `short-drama-director`，文内会引用**未随附**的同包文件。
读到悬空引用时，按下面走，不用重装整包：

| 悬空引用 | 怎么办 |
|---|---|
| `segment-splicing.md` | 原包 679 行，讲段缝结构化衔接（D 锁①②③）。本地已有 `帧桥接续.md` + `长视频连贯性.md`，先读这两份 |
| `shot-economy-and-acting.md` | 原包 435 行，镜头经济学 + 神态纪律。本地已有 `表演细节层.md` + `acting-direction.md`，先读这两份 |
| `camera-specs-15rules.md` / `camera-specs-15modes.md` | 已吸收进 `h3-shot-detail` 的 R16（景别阶梯/中景禁90°/受击工具箱），以那边为准 |
| `epic-battlefield-protocols.md` / `xuanhuan-elements-vfx.md` | R3 玄幻大招用，当前丧尸/仙侠项目按需再从备份取 |
| `model-adapters.md` / `platform-safety-compliance-guide.md` | H3 语法以 `minimax` skill 的官方六段式为准；合规以 `short-drama-factory` 16 号令红线为准 |
| 其余 | 完整原包在 `~/.workbuddy/skills_backup/20261031/`，需要哪份直接取 |

## 与本地既有能力的分工

- **`动作戏_去棉花感.md`**（ai-director-craft 原有）= 怎么让动作不软。
- **`招式库_力学可执行版.md`**（原有）= 招式怎么写。
- **本目录** = 定档（打多重）+ 发力链（力怎么传）+ 冲击帧（观众怎么感到重） + 转场（段怎么接）。
- 铁律冲突时：**生成门禁以 `h3-shot-detail` R15/R16 为准**，本目录只提供写作依据。

## ⚠️ 已知冲突：甩镜

`creative-transition-library.md` 把**甩镜（whip pan）**列为创意转场手法之一，
但 `SKILL.md` 三条铁律第 3 条明令**禁用甩镜（AI 必崩）**。

**处置：铁律优先。** 甩镜在本机 H3 管线里不作为可执行选项——
- 需要"快速转向"的观感 → 用**动作连续切**或**遮挡过渡切**替代（在 `camera-transitions-6types.md` 里）。
- 转场库里其余手法（形状匹配 / 闪白 / 画中画 / 动势匹配 / 视线引导）不受影响，可正常取用。
- 这类"人拍可行但 AI 目前不可执行"的手法，读到时自行降级，不要照搬进投喂稿。

