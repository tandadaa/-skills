---
name: comfyui-run
description: "ComfyUI 本地执行层纪律与诊断（RTX 5060 Ti 16GB / 32GB RAM）。覆盖：H3 部署体检（挂载根/版本PR/启动flag/comfy_kitchen/VAE/编码器/模型体积/蒸馏LoRA 九组检查）、模型选型（ref2va mixed 14.06GB 默认 / int4 10.56GB 保底，其余 19.5GB+ 溢出）、VRAM 溢出 triage、workflow JSON 改完必 reload 防 stale-config、长 session 分段重启（每3-5段）、Win32 1450 / CUDA 碎片排查、ComfyUI 卡死一键诊断。当用户说 ComfyUI 卡死/显存溢出/爆显存/跑不动H3/部署体检/权重装哪了/改了工作流没生效/生成出来是旧的/stale/分页池耗尽/重启一下 时启用。与 short-drama-pipeline 阶段4（生成执行）对接——pipeline 管'写什么'，本技能管'怎么跑出来'。"
---

# ComfyUI 本地执行层（生成执行纪律 + 诊断）

> **定位**：整条 AI 短剧流水线里唯一管「把提示词真正跑成视频」的环节。上层（`short-drama-pipeline` 阶段4、`minimax` 六段式）产出提示词，本技能管**本地 ComfyUI 执行**——模型装不装得下、溢出怎么办、改完工作流为什么没生效、卡死了怎么救。

## 启用时机
- 用户说：ComfyUI 卡死 / 显存溢出 / 爆显存 / 跑不动 H3 / 改了工作流没生效 / 生成出来是旧的 / stale-config / 分页池耗尽 / 重启一下 / 跑不动了 / 部署体检 / 权重装哪了 / 模型选哪个
- 任何「写完了提示词，要本地出片」的前置体检
- **改完 ComfyUI 配置/换模型/挪权重后 → 必跑 `h3_deploy_audit.py`**

## 环境常量（改这里，别散落到各脚本）
```
COMFYUI_ROOT   = B:\ComfyUI\ComfyUI_portable_TE_v260619\        # ✅已核实
COMFYUI_DIR    = B:\ComfyUI\ComfyUI_portable_TE_v260619\ComfyUI\ # ✅已核实
MODEL_MOUNT    = D:\模型\MiniMaxH3\                              # ✅已核实（extra_model_paths.yaml 挂载）
                  # ⚠️ 这才是模型权威源；B:\...\ComfyUI\models 只是镜像副本
                  # ⚠️ 只扫本地 models 会漏掉唯一一份 int4 基座 + Ref2VA 版 Acc-8Step
MODELS_ROOT    = (经 extra_model_paths.yaml 挂载)                # ⚠️[需确认] 首次用前核实
OUTPUT_DIR     = B:\ComfyUI\ComfyUI_portable_TE_v260619\ComfyUI\output  # ⚠️[需确认]
COMFYUI_PORT   = 8188
VRAM_TOTAL_GB  = 16      # RTX 5060 Ti 硬上限
RAM_GB         = 32      # 瓶颈项；OC 6000 曾 WHEA/BSOD，已降 5600/5400 稳定
PYTHON         = C:\Users\谭\.workbuddy\binaries\python\envs\default\Scripts\python.exe
FFMPEG         = 自动探测（B:/ComfyUI/**/imageio_ffmpeg/binaries/ffmpeg*.exe 或 PATH；见 verify_render.find_ffmpeg)
PROXY          = http://127.0.0.1:57998
```
> 脚本里的常量与此一致；路径若变，同步改 `scripts/comfy_health.py` 顶部 + 本文件。

## 〇、部署体检（改配置后必跑，别凭记忆）
```bash
python scripts/h3_deploy_audit.py              # 全量体检
python scripts/h3_deploy_audit.py --selftest   # 自检
```
输出 `RESULT_RED=N` / `RESULT_YELLOW=N` / `RESULT_STATUS=`，9 组检查：**挂载根 / 版本 PR / 启动 flag / comfy_kitchen / VAE / 编码器 / 低显存节点 / 模型体积 / 蒸馏 LoRA**。

它专抓三类「肉眼看不出来」的错：
1. **权重只装在镜像里** — int4 保底档、Ref2VA 版 Acc-8Step 只在 D 盘挂载根
2. **同名文件多路径并存** — ComfyUI 下拉框按「子目录/文件名」区分，**选错那份不是你要的蒸馏且不报错**
3. **head bank 挂错版本** — 主管线 base=ref2va 挂 FL2VA 版 = 步数对但质量不对

## 一、模型选型（16GB 装不下主管线）
详见 `references/model_matrix.md`。速查（🟢＝本机磁盘实测）：
| 模型 | 实测体积 | 装得下 | 决策 |
|---|---|---|---|
| ref2va int8 原版 | 31.70 GB | ✗ 溢出 | 别碰 |
| pruned_int8 / fp8 / hybrid | 19.52–19.53 GB | ✗ 溢出 | 超线，留作对照 |
| `MiniMax_H3_Ref2VA_pruned_mixed_int4_int8_convrot` | **14.06 GB** | ✅ 余量紧张 | **默认平衡档** |
| `minimax_h3_ref2va_pruned_int4_convrot` | **10.56 GB** | ✅ 宽松 | **保底档**（最糊最稳） |

⚠️ 后两个**只在 D 盘挂载根**，B 盘镜像里没有 int4。
⚠️ 编码器也占显存：`qwen3vl_32b_*` 14.6–25.3 GB → 换 `qwen3vl_4b_fp8_scaled`（4.88 GB）。

`python scripts/model_pick.py --mode balanced|quality|stable|overflow`
`python scripts/model_pick.py --check` —— 查可装入的 Ref2VA 档位在本机是否真实存在（跨挂载根）

## 二、VRAM 溢出 triage（软死锁/溢出）
1. `python scripts/comfy_health.py` 看 VRAM 已用% — 逼近 **85%** 即危险区
2. 降级：mixed(14.06) → int4(10.56)，或 hybrid + offload
3. **offload 副作用**：32GB RAM 瓶颈下 offload 增时延+波动，不是免费解药
4. 重启 ComfyUI 清 CUDA pool fragmentation / 分页池碎片
5. tiled decode 失败 → **先查 PR #15456 在不在本地历史**（不在 = 重试会二次失败）
6. **跑不动但没爆显存 → 先开提速杠杆，别急着降画质**

### 四个提速杠杆（外部案例 📄，本机增益待实测）
| 杠杆 | 怎么开 | 📄 案例收益 |
|---|---|---|
| Comfy Kitchen attention | `--use-ck-attention` | 1080p **74min→15min**（43–51%）|
| fp16 累加 | launcher `fp16_accumulation`（已开 ✅） | H3 VAE 编码 **46.6s→21.2s**（2.2×）|
| int8 convrot VAE | workflow 里显式换 VAE 节点 | 解码 **105s→44s** |
| 4B 小编码器 | workflow 里换 text encoder | 省 ~10GB 显存峰值 |

⚠️ `sage_attention` launcher 未开 —— **H3 蒸馏 LoRA 与稀疏注意力有耦合**，不是所有 LoRA 都能叠。
⚠️ `--disable-smart-memory` 在 32GB RAM 机器上会加重分页池压力，非必要不开。

## 三、workflow JSON 重载纪律（最高频的坑，但别找错按钮）
> ComfyUI 网页端**没有**叫 "reload workflow JSON" 的按钮（2026-10 用户实测确认）。分两种情况：

**A. 只改提示词文字（最常见）→ 不用重载。**
把新提示词粘进对应文本节点 → Queue 即可。图没变，只是文字变了。

**B. 改了 workflow 的 `.json` 文件本身（加节点/改连线/改默认参数）→ 必须重新载入：**
1. 把 `.json` **拖进** ComfyUI 画布（最稳，替换当前 workflow）；
2. 或顶部菜单 **Open / 打开** → 选该 `.json`；
3. 或在 **Workflows** 侧栏打开（注意：浏览器里 Save 过的是旧版，要从磁盘重新导入覆盖）。

- ⚠️ 菜单里的 **Refresh / 刷新节点定义** 是给自定义节点用的，**不是**重载 workflow。
- ⚠️ 只按 F5 刷新页面，可能加载浏览器里上次保存的 workflow（旧版），不代表读了你改的磁盘文件。

`python scripts/workflow_reload_check.py <workflow.json>` 打印 `mtime + sha256 + 节点数`，帮你确认「载入的是不是这个版本」。

## 四、长 session 分段重启 + Win32 1450
> 原理与两套工具分工见 `references/资源生命周期纪律.md`（2026-11-10 全库盘点接线：此前该文件零引用，等于纪律写了没人找得到）。

- **每 3–5 段** restart ComfyUI 一次，别撑到崩（长 session 累积 Win32 1450 / RAM 分页池耗尽 / CUDA 碎片）
- 物理内存余量 < **2GB** 即 Win32 1450 前兆 → 关吃内存程序；确认 RAM 已降频稳定
- `comfy_health.py` 的 RAM 余量行直接报这个

## 五、ComfyUI 卡死诊断（用户甩「跑不动了」）
`python scripts/comfy_health.py` 一次覆盖三类前兆：
- **VRAM** 逼近上限（溢出前兆）
- **进程** 是否监听 8188（拒连=没起/卡死）
- **RAM** 余量（分页池耗尽前兆）
输出 `RESULT_HEALTH=OK|WARN` 机器可解析。

## 六、画质问题归因顺序（先纪律后硬件）
糊/脸崩/残影 **八成是 prompt + workflow 纪律**（eye-line、eye contact、Ref2VA 图主导 vs 文主导、采样步数锁定），再归因 int4 降级。别一上来怪硬件。

## 七、与流水线接线
- `short-drama-pipeline` 阶段4「生成执行」= 本技能职责范围
- 上层机检（minimax 六段式 / ai-director-craft 流水线.py）全绿 ≠ 出片稳；本技能管「本地跑」这最后一段
- 出片后回 `ai-director-craft` 的 `翻车实证库.md` 记实测（带帧号/VRAM/显存证据）

## 八、渲后验片（出片后必跑，别再靠肉眼）
`python scripts/verify_render.py <video.mp4> [--frames 6] [--out DIR] [--json r.json]`

- 读：时长/分辨率/帧率/有无音轨、mean/max 音量、静音占比、语音带能量
- **人声粗判**：峰值 > -15dB 或（mean > -35dB 且最长静音 ≥ 0.8s）→ 可能有人声；否则基本无人声
- **画面运动量**（帧差 0-255）：< 2 近乎静态长镜
- 抽 N 帧供人眼复核
- 实测校准：00022（无对白）mean -37.4 / max -18.3 / 静音 0s → 判「基本无人声」；00024（有对白）mean -31.8 / max -12.1 / 静音 2.4s → 判「可能有人声」
- ⚠️ 运动量只代表画面在动，**不代表有事件**；"有没有看点"仍需人眼/转录
- ⚠️ 人声是粗判，最终以 ASR 转录为准
- 触发场景：出片后、审片前、怀疑"这段是不是没对白/是空镜"时

## 八·补、资产归属核对（出片"看不懂"时先跑这个，别先归因到创作层）

`python scripts/ref_asset_guard.py <成片.png|目录> --expect <项目名> [--strict] [--json r.json]`

- 读出片 PNG **内嵌的真实提交 graph**（`info["prompt"]` / `info["workflow"]`），抽「投喂正文项目 × 实际 `ref_images` 参考图项目」交叉验；报 MISMATCH / UNKNOWN / STALE（旁路残留别项目图），退出码 1=有错配
- **触发场景（#179 实证）**：观众/自己说"看不懂、不知道几个人在干什么"、画面出现稿子里没有的场景或物件、换项目后第一批出片——**先跑这个排除工程故障，再谈创作层**
- 真实成因样本：《除名》文本挂了《凤血重燃》红衣女四格定妆拼版，连续 6 段（00147–00152）批量错配；投喂稿与提交文本都一字未错，稿子不用改
- ⚠️ `--expect` 是**本批**的权威项目口径，请按批扫，别拿一个 expect 扫全目录（会把别的项目批误判红）
- ⚠️ UNKNOWN ≠ 通过，是"认不出归属、需人工确认"；`--strict` 可把 UNKNOWN/STALE 升红
- 与另两个脚本分工：`workflow_reload_check.py` 管 JSON 指纹/reload 纪律，`verify_render.py` 管成片有无人声/事件，本脚本专管**资产归属**

## 九、脚本清单
| 脚本 | 用途 |
|---|---|
| `scripts/comfy_health.py` | VRAM + 进程 + RAM 一键体检；溢出/卡死/分页池前兆 |
| `scripts/model_pick.py` | 按 quality/stable/overflow 给模型推荐 + 工作链配置 |
| `scripts/workflow_reload_check.py` | workflow JSON 指纹（mtime+sha256+节点数），防 stale-config |
| `scripts/verify_render.py` | 渲后验片：音轨/音量/静音/人声粗判/画面运动量 + 抽帧 |
| `scripts/ref_asset_guard.py` | **资产归属核对**：内嵌 graph 抽「正文项目 × ref 图项目」，抓跨项目错图／旁路 stale 残留（#179） |
| `scripts/lora_8step_audit.py` | **LoRA 8-step 审计**：扫 workflow JSON 查 base 是否 ref2va、采样步数是否锁 8（4 步仅预览链放行）、LoRA 名是否匹配 PAI Ref2VA-Acc-8Step head bank；内嵌兼容矩阵。已接 `流水线.py` 的 workflow 分流 |
| `scripts/session_restart_discipline.py` | **长 session 段数计数器**：`record` 记段 / `status` 查（≥3 黄、≥5 红）/ `reset` 清零。配合"每 3–5 段重启 ComfyUI"纪律；流水线 Step 每次只读展示、`--record-segments` 显式补记 |
| `scripts/h3_deploy_audit.py` | **H3 部署体检**：对照本机真实安装核 9 组（挂载根/版本 PR/启动 flag/comfy_kitchen/VAE/编码器/低显存节点/模型体积/蒸馏 LoRA）。抓「权重只在镜像里」「同名 LoRA 多路径」「head bank 挂错版本」三类隐形错。`--selftest` 自检 |

## 十、提交前守卫链（2026-11-16 接线 · 项目级脚本，非本技能内置）

阶段 4「生成执行」在真实项目里不是裸 queue，而是三级链，缺一级就等于没拦：

| 顺序 | 命令 | 拦什么 | 失败表现 |
|---|---|---|---|
| ① 文字层提交闸 | `ai-director-craft/scripts/h3_submit_gate.py <SEG.md>` | A 画风（必须有 text 围栏）/ B 结构 L1-L6 / C 音频同频 / D 参考图对账 / E 去油 / F 单点锁 / G 白话 | RED>0 不许提交 |
| ② 提交器 dry-run | `python _run_h3.py --prompt-file ... --refs 角色名=路径 ... --dry-run` | refs 角色对账（缺图 fail-closed）／历史画风句／ref 非 9:16／>7000 字符／aspect_ratio | 打印 `[RED]` 并拒绝提交 |
| ③ 真跑 | 同上去掉 `--dry-run` | 同上（守卫全在联网前） | 打印 `已提交 prompt_id` 才算真提交 |

四条豁免必须逐条显式给，不许一个大开关全放行：
`--allow-unverified-refs`（只放 refs 类）｜`--allow-historical-style`（母本复刻实验专用）｜`--allow-landscape-ref`（横图 ref，00153 即此配置）｜`--allow-local-overlength`（本机链 >7000）。

⚠️ 守卫是项目级脚本：`AI漫剧_工程资产/h3_style_guard.py`（纯函数、无网络）＋ 同目录 `_run_h3.py`。换项目时两件一起带走，否则 import 直接失败。
⚠️ 出片后先跑 `ref_asset_guard.py` 核资产归属，再谈画风对不对——00147–00152 曾连续 6 段挂错项目图，稿子一字没错。

## 十一、UI workflow graph → API prompt graph 转换（2026-11-30 实测 · 换项目/无 history 时用）

场景：ComfyUI 重启后 `/history` 清空，但 mp4 内嵌 workflow 有完整 UI graph（nodes+links）。要把 UI graph 转成 `/prompt` 吃的 API graph，只换文本节点与输出前缀、其余参数不动。

**从 mp4 取 workflow**：ffmpeg metadata 里的 `workflow=` 值会被转义破坏（`#` 转 `\#`）→ 直接从 mp4 二进制找 `{"id":` 起、括号配对扫描到平衡，json.loads。

**四个必踩坑（按顺序修，跳过重复提交）**：

| # | 坑 | 正确写法 |
|---|---|---|
| 1 | rgthree `SetNode`/`GetNode`/`Reroute`/`Note` 是 UI 辅助节点，object_info 查不到 | 建 SetNode 变量名表（name→源节点 slot），GetNode 按名穿透到真节点；Reroute 递归穿透；VIRTUAL 集合全跳过 |
| 2 | bypass(mode=4) 节点被跳过 → 链路断/报 dependency cycle | 穿透 bypass 到最近活跃上游（如 331.model 的真实源在 343→345→344→342→400，接 400） |
| 3 | `BlockSparseAttention.selection` 动态控件（ComfyUI 0.45 `io.ComfyNode`） | API 用**扁平点名**：`selection: "sol-attn"` + `selection.tau: 1.3`；`build_nested_inputs` 按 `dynamic_paths` 重组。写 `selection: {...}` 或 `selection.mode` 都会报 `missing selection` |
| 4 | widget 值按 spec 顺序硬配会错位（H3 采样器 seed 后的 `"randomize"` 是 seed 控件不是 cfg） | H3 节点 `ref_image_size` 从 UI `widgets_values[4]` 直取；`ComfyMathExpression.expression` 单独赋；SaveImage `filename_prefix` 显式补 |

**提交验证**：`POST /prompt` 返回 `node_errors: {}` 才算接受。errors 非 0 时打印每个 `details`，别真跑。被拒任务仍可能进队列 → `POST /queue {"clear":true}` + `/interrupt` 清干净再提交。

**可复用脚本模板**：`C:/Users/谭/WorkBuddy/2026-11-30-03-21-31/_submit_s11.py`（UI graph→API graph 转换器，含上述四处修正）。换项目时改 `UI`/`NEW_TEXT`/`PREFIX` 三处即可。

**实跑成本**：H3 单段 ~15 分钟（低分辨率 8 步 + 高分辨率 4 步 ×~135s）；采样峰值 VRAM 94% 属正常，不要因此降档。
