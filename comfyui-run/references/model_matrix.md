# H3 Ref2VA 模型选型矩阵（RTX 5060 Ti 16GB / 32GB DDR5）

> **数据来源分层（重要，勿混用）**
> - 🟢 **本机实测**：2026-11-08 直接读磁盘文件得到的体积/存在性（`h3_deploy_audit.py` 可复跑）
> - 📄 **外部案例**：网上他机跑分（**不是本机实测**，只能当量级参考）
> - ⚠️ 凡标 **[需确认]** 的路径来自记忆脱敏，首次使用前对照你机器核实
>
> 任何时候要当前真值，跑：`python scripts/h3_deploy_audit.py`

## 一、硬件与安装基线
- GPU：RTX 5060 Ti 16GB（Blackwell）— **硬上限 16GB VRAM**
- 内存：32GB DDR5 — **瓶颈项**；OC 6000 曾触发 WHEA / BSOD 0x50/0xEF/Kernel-Power 41，已降频 5600/5400，48h 未复现
- ComfyUI：**v0.38.0-21-g65787d668**（2026-10-01, PR #16645）🟢｜B 盘 TE 整合包
  - 根目录：`B:\ComfyUI\ComfyUI_portable_TE_v260619\` 🟢 已核实
  - **模型真实来源是 D 盘**：`D:\模型\MiniMaxH3\`（经 `extra_model_paths.yaml` 挂载）🟢
    - B 盘 `ComfyUI\models\` 是**镜像副本**，不是权威源
    - ⚠️ 只扫 B 盘会漏掉唯一一份 **int4 基座**和 **Ref2VA 版 Acc-8Step**（实证踩过）
  - `comfy_kitchen 0.2.36` 已装 🟢 → `--use-ck-attention` / `--fast fp16_accumulation` 才能真生效
  - `launcher_config.json`：`fp16_accumulation=true` 🟢、`sage_attention=false`、`reserve_vram=false`

## 二、模型谱 —— 本机磁盘实测体积 🟢

> 装得下线 = 16GB − 1.0GB 边距 = **15GB**；宽松线 = 16GB − 3.0GB = **13GB**

| 文件名 | 实测体积 | 装得下 | 画质 | 稳定 | 决策 |
|---|---|---|---|---|---|
| `minimax_h3_ref2va_int8_convrot` | 31.70 GB | ✗ 溢出 | ★★★★★ | ✗ | 原版，别碰 |
| `minimax_h3_fl2va_int8_convrot` | 31.70 GB | ✗ 溢出 | ★★★★★ | ✗ | 原版，别碰 |
| `minimax_h3_ref2va_pruned_int8_convrot` | 19.53 GB | ✗ 溢出 | ★★★★☆ | ✗ | 超线 |
| `minimax_h3_fl2va_pruned_int8_convrot` | 19.53 GB | ✗ 溢出 | ★★★★☆ | ✗ | 超线 |
| `minimax_h3_ref2va_pruned_fp8_scaled` | 19.52 GB | ✗ 溢出 | ★★★★☆ | ✗ | 超线 |
| `minimax_h3_fl2va_pruned_fp8_scaled` | 19.52 GB | ✗ 溢出 | ★★★★☆ | ✗ | 超线 |
| `minimax_h3_hybrid_fl2va_ref2va_b25-49-int8` | 19.53 GB | ✗ 溢出 | ★★★★★ | ✗ | 超线 |
| `MiniMax_H3_Ref2VA_pruned_mixed_int4_int8_convrot` | **14.06 GB** | ✅ 余量紧张 | ★★★☆☆ 折中 | △ 可装入偶抖 | **默认平衡档** |
| `minimax_h3_ref2va_pruned_int4_convrot` | **10.56 GB** | ✅ 宽松 | ★★☆☆☆ 最糊 | ✅ 最稳 | **保底档**（长 session / 显存告急）|

**结论**：主管线 base = `ref2va`，可装入档只有两个 —— **mixed 14.06GB（默认）** 和 **int4 10.56GB（保底）**。其余 7 个全部溢出，只能留作对照。
⚠️ **int4 与 mixed 只在 D 盘挂载根**，B 盘镜像里没有 int4。装新环境时漏挂 D 盘 = 保底档直接消失。

### 编码器档位（文本编码器是 OOM 常客，不是 diffusion）
| 文件 | 体积 | 位置 | 说明 |
|---|---|---|---|
| `qwen3vl_32b_minimax_h3_int8_convrot` | 25.28 GB | B+D | 太肥，16GB 卡上必挤爆 |
| `qwen3vl_32b_minimax_h3_nvfp4_awq` | 14.61 GB | B+D | 32B 里的省显存选择 |
| `qwen3vl_4b_fp8_scaled` | **4.88 GB** | B | **小编码器**：官方建议换 4B int4，本机是 fp8 档，同样是省显存主力 |

### VAE 档位
| 文件 | 体积 | 位置 | 说明 |
|---|---|---|---|
| `minimax_h3_video_vae_fp16` | 4.85 GB | B+D | 基准 |
| `minimax_h3_video_vae_int8_convrot` | **2.95 GB** | B | **必须在 workflow 里显式选它**，否则白装 |

## 三、四个提速杠杆（外部案例数字 📄，本机未逐条复测）

> 这四条是**速度**不是**画质**；先解决「跑不动」，再谈「抽卡」。
> 📄 均为他机 1080p / 5090 案例，本机增益需实测。

| 杠杆 | 怎么开 | 📄 案例收益 | 备注 |
|---|---|---|---|
| Comfy Kitchen attention | `--use-ck-attention` | 1080p **74min→15min**（提速 43–51%） | 需 comfy_kitchen 已装 🟢；launcher 开关未开 |
| fp16 累加 | `--fast` + launcher `fp16_accumulation` | H3 VAE 编码 **46.6s→21.2s**（~2.2×） | launcher **已开** 🟢 |
| int8 convrot VAE | workflow 里换 VAE 节点 | 解码 **105s→44s** | 两份都在库，必须显式选 🟢 |
| 4B 小编码器 | workflow 里换 text encoder | 省 ~10GB 显存峰值 | 换档后 32B 不用再上 🔴 |

### 其它已存在的加速 flag 🟢（本机 cli_args.py 里都有）
`--reserve-vram`（Windows 常开 1.0GB）｜`--cache-none`（job 间释放 RAM）｜`--disable-pinned-memory`｜`--disable-smart-memory`｜`--disable-async-offload`

### 降级开关的代价（别当免费）
- `sage_attention`：launcher 未开。⚠️ **H3 蒸馏 LoRA 与稀疏注意力有耦合**，不是所有 LoRA 都能叠
- `--disable-async-offload`：offload 多时更稳但更慢
- `--disable-smart-memory`：多模型共用一卡时强制卸载到 RAM —— 在 32GB RAM 机器上会加重分页池压力

## 四、蒸馏 LoRA 配套（**Ref2VA / FL2VA 两版不能混**）🟢

| LoRA | 数量 | 适用链 | 备注 |
|---|---|---|---|
| `MiniMax-H3-Ref2VA-Acc-8Step_pruned_comfy` | 2 | **ref2va（主管线）** | 只在 D 盘；B 盘没有 |
| `MiniMax-H3-FL2VA-Acc-8Step_pruned_comfy` | 4 | fl2va | 与上者 head bank 不同 |
| `minimax_h3_fl2v_lightx2v_turbo_4step_v0.1_comfy` | 2 | 预览链 | 4-step 轻量 turbo |
| `minimax_h3_turbo_v4_step600_ema_pruned_comfyui` | 1 | 4-step | |
| `minimax_h3_dmad_full_dareties_v4_step600` | 1 | 4-step | 只在 D 盘 |
| `MysticXXX_MMH3-V1` | 2 | 通用微调 | 与蒸馏无关 |

**三条硬纪律**
1. **head bank 不通用**：主管线 base=ref2va 就只能挂 Ref2VA 版 Acc-8Step；挂 FL2VA 版 = 步数对但质量不对
2. **普通 LoRALoader 读不了 Acc-8Step**：它要专用节点装 head bank。普通 loader **静默丢掉蒸馏** → 步数对但质量不对（这类「看起来正常」的错最难查）
3. **distillation 不叠加**：用 Acc-8Step 时必须把 lightx2v / turbo / dmad 全部摘掉

### ⚠️ 同名重名风险（本机真实存在）🟢
| 文件名 | 并存处数 |
|---|---|
| `MiniMax-H3-FL2VA-Acc-8Step_pruned_comfy.safetensors` | **3**（B 根 + D 根 + `loras/minimax_h3/`）|
| `MiniMax-H3-Ref2VA-Acc-8Step_pruned_comfy.safetensors` | **2**（D 根 + `loras/minimax_h3/`）|
| `minimax_h3_fl2v_lightx2v_turbo_4step_v0.1_comfy.safetensors` | 2 |
| `MysticXXX_MMH3-V1.safetensors` | 2 |

ComfyUI 下拉框按「子目录/文件名」区分，**同名就是两份不同的权重**。选错那份可能根本不是你要的蒸馏 —— 而且**下拉框长得一样，截图看不出差别**。
→ 纪律：**同一份 LoRA 只留一个路径**。要清理时先确认哪份是权威源（D 盘挂载根），其余移走。

### ⚠️ 基座权重同名并存 🟢
7 个基座在 B 盘镜像与 D 盘挂载根同名并存。改挂载那侧却加载了本地副本 = 版本漂移，且**不报错**。
→ 纪律：**改权重必须改权威源（D 盘）**，改完要么同步 B 盘要么删镜像。

## 五、工作链固定配置（别乱改）
- Ref2VA 链 base = `ref2va`
- 挂载 8-step LoRA：**Alibaba PAI Ref2VA-Acc-8Step head bank + 锁 8 步**（Ref2VA 版，用专用节点）
- 预览链：LightX2V Turbo 4-step on FL2VA preview chain（仅预览，非主管线）
- 视频工作流约束：**9 个图参考槽 max**；**每段 4–5 角色槽**
- 后期 upscale：**1.5× sweet spot**（避免 1.4× 损失 ~14% 分辨率）

## 六、显存溢出 triage（软死锁/溢出时）
1. 先 `comfy_health.py` 看 VRAM 已用% — 逼近 85% 即危险区
2. 降级模型：mixed(14.06) → int4(10.56)，或 hybrid + offload
3. **offload 副作用**：32GB RAM 瓶颈下，offload 增加 few-step 采样时延 + 稳定性波动
4. 重启 ComfyUI 清 CUDA pool fragmentation / 分页池碎片
5. 长 session 分段：每 **3–5 段** restart 一次，别撑到崩
6. 若报 tiled decode 失败：**先查 PR #15456 在不在本地历史**（不在 = 修不了，重试会二次失败）

## 七、画质问题归因顺序（先纪律后硬件）
糊 / 脸崩 / 残影 八成是 **prompt + workflow 纪律**（eye-line、eye contact、Ref2VA 图主导 vs 文主导、采样步数锁定）问题，再归因 int4 降级。别一上来怪硬件。

## 八、部署体检（改完配置先跑一遍）
```bash
python scripts/h3_deploy_audit.py              # 全量体检
python scripts/h3_deploy_audit.py --selftest   # 自检（不依赖本机路径）
```
输出 `RESULT_RED=N` / `RESULT_YELLOW=N` / `RESULT_STATUS=`，覆盖 9 组：挂载根 / 版本 PR / 启动 flag / comfy_kitchen / VAE / 编码器 / 低显存节点 / 模型体积 / 蒸馏 LoRA。
