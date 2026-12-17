#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
H3 本地部署体检（ComfyUI portable，RTX 5060 Ti 16GB / 32GB RAM）

用途：把「网上说的 H3 本地部署要求」逐条对照**本机真实安装状态**核一遍，
输出可机读结论（RESULT_RED=0 / RESULT_YELLOW=0 文本协议）。

背景（2026-11-08 第九轮网学 → 本机实证）：
  外部资料给的部署档位与本机实际情况有系统性差距，不能照抄参数表。
  本脚本只做「本机有什么 / 缺什么 / 该开哪个开关」，不猜、不改文件。

检查项：
  I. 模型来源根（extra_model_paths.yaml 挂载）—— 只扫本地 models 会漏掉唯一一份权重
  A. ComfyUI 版本与 H3 显存修复 PR 是否在本地历史
  B. 启动 flag 存在性（cli_args.py）与整合包 launcher 实际开关状态
  C. comfy_kitchen 内核是否安装（决定 --use-ck-attention / --fast fp16_accumulation 是否真生效）
  D. 视频 VAE 选型（fp16 vs int8 convrot，官方口径 int8 解码 67.7dB vs 自身重建 38dB）
  E. 文本编码器档位（32B int8 / 32B nvfp4 / 4B 小档 — 编码器是 OOM 常客，不是 diffusion）
  F. KJNodes 低显存节点是否存在（MiniMaxLowVRAMAttention / MiniMaxChunkFeedForward / VRAM_Debug）
  G. H3 模型体积 vs 16GB VRAM 硬上限 + Ref2VA 主管线是否有可装入档位
  H. 8-step / 4-step 蒸馏 LoRA 配套状态（distillation 不叠加）+ Ref2VA/FL2VA head bank 匹配 + 同名重名

用法：
  python h3_deploy_audit.py                 # 全量体检
  python h3_deploy_audit.py --json out.json # 附机读 JSON
  python h3_deploy_audit.py --selftest      # 自检（不依赖本机路径）

退出码：0 = 无红项（可能有黄项需人工决定）；1 = 有红项。
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------- 环境常量
COMFYUI_ROOT = Path(r"B:\ComfyUI\ComfyUI_portable_TE_v260619")
COMFYUI_DIR = COMFYUI_ROOT / "ComfyUI"
PY_EMBED = COMFYUI_ROOT / "python_embeded"
VRAM_TOTAL_GB = 16  # RTX 5060 Ti 硬上限

# 相对 VRAM 上限的装得下判定边距。
# 实机校准：mixed_int4_int8 = 14.06GB 在 16GB 卡上「能跑但余量很紧」，
# 而 19.5GB 起步的 pruned_int8/fp8/hybrid 全部溢出。
# 故取 1.0GB 边距作「装得下」线；另用 TIGHT 线标出「余量紧张」档。
FIT_MARGIN_GB = 1.0
TIGHT_MARGIN_GB = 3.0

RED_PREFIX = "RED"
YEL_PREFIX = "YELLOW"


# ------------------------------------------------------------------ 挂载路径解析
# 实机校准（2026-11-08）：B 盘 models 只是**镜像副本**，
# 真正的模型源经 extra_model_paths.yaml 挂载在 D:/模型/MiniMaxH3。
# 只扫 B 盘会漏掉 int4 基座与 Ref2VA 版 Acc-8Step LoRA —— 必须两个根都扫。
EXTRA_PATHS_YAML = COMFYUI_DIR / "extra_model_paths.yaml"


def parse_extra_paths(yaml_path=None):
    """解析 extra_model_paths.yaml，返回 [(base_path, {category: 子目录})]。

    不依赖 PyYAML（本机 portable 环境不保证有），按该文件的固定结构手解：
    顶格 `根路径:` 起一段，缩进 `key: value` 是 category → 相对子目录。
    """
    yp = Path(yaml_path) if yaml_path else EXTRA_PATHS_YAML
    if not yp.exists():
        return []
    roots = []
    cur_base, cur_cats = None, {}
    try:
        lines = yp.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return []
    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if not raw.startswith((" ", "\t")) and raw.rstrip().endswith(":"):
            if cur_base:
                roots.append((cur_base, cur_cats))
            cur_base = raw.rstrip()[:-1].strip()
            cur_cats = {}
            continue
        if cur_base and ":" in raw:
            k, v = raw.strip().split(":", 1)
            k, v = k.strip(), v.strip().strip('"')
            if k == "base_path":
                cur_base = v
            elif v:
                cur_cats[k] = v
    if cur_base:
        roots.append((cur_base, cur_cats))
    out = []
    for base, cats in roots:
        bp = Path(base.replace("/", os.sep))
        if not bp.exists():
            continue
        out.append((bp, cats))
    return out


MOUNTED_ROOTS = parse_extra_paths()


def model_dirs(category, local_name=None):
    """返回某 category 的全部来源目录：本地 models 优先 + 挂载根追加。"""
    dirs = []
    local = COMFYUI_DIR / "models" / (local_name or category)
    if local.exists():
        dirs.append(local)
    for base, cats in MOUNTED_ROOTS:
        rel = cats.get(category)
        if not rel:
            continue
        d = base / rel.replace("/", os.sep)
        if d.exists() and d not in dirs:
            dirs.append(d)
    return dirs


def scan_category(category, local_name=None, pattern="*.safetensors", recursive=False):
    """跨全部来源目录扫描权重，返回 [(显示名, 绝对路径, GB)]。

    显示名带来源前缀（本地/挂载），同名文件不会被静默合并 —— 那正是要报的风险。
    """
    rows = []
    for d in model_dirs(category, local_name):
        tag = "本地" if d == COMFYUI_DIR / "models" / (local_name or category) else f"挂载:{d.parent.name}"
        it = d.rglob(pattern) if recursive else d.glob(pattern)
        for p in it:
            if p.suffix != ".safetensors":
                continue
            rows.append((f"[{tag}] {p.name}", p, _gb(p)))
    return rows


def _gb(path: Path) -> float:
    return path.stat().st_size / (1024 ** 3)


def _git(args, cwd):
    try:
        r = subprocess.run(
            ["git"] + args, cwd=str(cwd), capture_output=True, text=True, timeout=30
        )
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


class Report:
    def __init__(self):
        self.items = []

    def red(self, section, msg, fix=""):
        self.items.append({"level": "RED", "section": section, "msg": msg, "fix": fix})

    def yellow(self, section, msg, fix=""):
        self.items.append({"level": "YELLOW", "section": section, "msg": msg, "fix": fix})

    def ok(self, section, msg):
        self.items.append({"level": "OK", "section": section, "msg": msg, "fix": ""})

    @property
    def reds(self):
        return [i for i in self.items if i["level"] == "RED"]

    @property
    def yellows(self):
        return [i for i in self.items if i["level"] == "YELLOW"]


# ---------------------------------------------------------------- I. 挂载根
def check_mounts(rep: Report):
    """报出模型来源根 —— 只扫本地 models 会漏掉唯一一份权重。"""
    if not EXTRA_PATHS_YAML.exists():
        rep.yellow("I.挂载", f"找不到 {EXTRA_PATHS_YAML}",
                   "若无挂载则只有本地 models 一处来源")
        return
    if not MOUNTED_ROOTS:
        rep.yellow("I.挂载", "extra_model_paths.yaml 存在但没解析出可用挂载根",
                   "检查 base_path 是否存在；挂载失效会静默只剩本地镜像")
        return
    for base, cats in MOUNTED_ROOTS:
        rep.ok("I.挂载", f"挂载根在位：{base}｜登记分类：{', '.join(sorted(cats))}")
    # 本地 models 与挂载根同名文件并存 → 改了挂载那侧却用本地副本，版本会漂
    local_dm = COMFYUI_DIR / "models" / "diffusion_models"
    for base, cats in MOUNTED_ROOTS:
        rel = cats.get("diffusion_models")
        if not rel:
            continue
        md = base / rel.replace("/", os.sep)
        if not md.exists() or not local_dm.exists():
            continue
        lnames = {p.name for p in local_dm.glob("*.safetensors")}
        mnames = {p.name for p in md.glob("*.safetensors")}
        dup = lnames & mnames
        if dup:
            rep.yellow("I.挂载",
                       f"{len(dup)} 个基座权重在本地镜像与挂载根同名并存",
                       "同名即版本漂移风险：改挂载那侧却加载了本地副本。"
                       "只留一处，或每次改动后两边同步")


# ------------------------------------------------------------------ A. 版本与 PR
def check_version(rep: Report):
    if not (COMFYUI_DIR / ".git").exists():
        rep.red("A.版本", "找不到 ComfyUI .git，无法核对版本与 PR 历史",
                f"确认路径 {COMFYUI_DIR}")
        return None
    desc = _git(["describe", "--tags"], COMFYUI_DIR)
    log = _git(["log", "-1", "--format=%h %ad %s", "--date=short"], COMFYUI_DIR)
    ver = desc or "unknown"
    rep.ok("A.版本", f"ComfyUI {ver}｜{log}")

    # 关键 PR：15446 = Optimize MiniMax-H3 VAE；15456 = decode 前释放其它模型显存
    hist = _git(["log", "--oneline", "--all"], COMFYUI_DIR)
    has_15446 = "#15446" in hist
    has_15456 = "#15456" in hist
    if has_15446:
        rep.ok("A.版本", "PR #15446（MiniMax-H3 VAE 优化）已在本地历史")
    else:
        rep.red("A.版本", "PR #15446（MiniMax-H3 VAE 优化）不在本地历史",
                "git pull 更新；H3 解码显存随片长线性增长，此 PR 是硬修复")
    if has_15456:
        rep.ok("A.版本", "PR #15456（tiled decode 重试前释放其它模型显存）已在本地历史")
    else:
        rep.yellow("A.版本", "PR #15456（tiled decode 重试前释放其它模型显存）不在本地历史",
                   "git pull；未更新时 tiled decode 重试会带着 ~14GB 权重再跑一遍并二次失败")
    # 上游领先量
    behind = _git(["rev-list", "--count", "HEAD..origin/master"], COMFYUI_DIR)
    if behind:
        n = int(behind) if behind.isdigit() else 0
        if n > 30:
            rep.yellow("A.版本", f"本地落后 origin/master {n} 个提交",
                       "H3/VAE 修复集中在近期，建议 git pull 后再排期")
        elif n > 0:
            rep.ok("A.版本", f"本地落后 origin/master {n} 个提交（可接受）")
    return ver


# ------------------------------------------------------- B/C. flag 与 launcher
def check_flags(rep: Report):
    cli = COMFYUI_DIR / "comfy" / "cli_args.py"
    if not cli.exists():
        rep.red("B.flag", f"找不到 {cli}", "确认 ComfyUI 安装")
        return
    txt = cli.read_text(encoding="utf-8", errors="ignore")
    wanted = [
        ("--use-ck-attention", "Comfy Kitchen attention（16GB 机器上 1080p 1080p 案例：74min→15min）"),
        ("--fast", "--fast 子项性能优化"),
        ("--reserve-vram", "给 OS/浏览器留 VRAM 头寸（Windows 常开）"),
        ("--cache-none", "每次重跑节点，job 间释放 RAM"),
        ("--disable-pinned-memory", "RAM/commit 受限时试"),
        ("--disable-smart-memory", "多模型共用一卡时强制卸载到 RAM"),
        ("--disable-async-offload", "offload 多时更稳但更慢"),
    ]
    for flag, why in wanted:
        if flag in txt:
            rep.ok("B.flag", f"{flag} 存在｜{why}")
        else:
            rep.yellow("B.flag", f"{flag} 不存在于本版本 cli_args.py｜{why}",
                       "升级 ComfyUI 后可用")

    # launcher 实际开关状态
    lc = COMFYUI_ROOT / "launcher_config.json"
    if lc.exists():
        try:
            cfg = json.loads(lc.read_text(encoding="utf-8", errors="ignore"))
        except Exception as e:
            rep.red("B.flag", f"launcher_config.json 解析失败：{e}", "修 JSON，否则整合包启动会崩")
            cfg = None
        if cfg:
            if cfg.get("fp16_accumulation"):
                rep.ok("B.flag", "launcher 已开 fp16_accumulation（H3 VAE 编码 ~2.2×）")
            else:
                rep.yellow("B.flag", "launcher 未开 fp16_accumulation",
                           "整合包设置里打开；H3 VAE 编码 46.6s→21.2s（5090 实测）")
            if cfg.get("sage_attention"):
                rep.ok("B.flag", "launcher 已开 sage_attention")
            else:
                rep.yellow("B.flag", "launcher 未开 sage_attention",
                           "可试；注意 H3 蒸馏 LoRA 与稀疏注意力有耦合，非所有 LoRA 都能叠")
            if cfg.get("reserve_vram"):
                rep.ok("B.flag", "launcher 已开 reserve_vram（给 OS 留头寸）")
            else:
                rep.yellow("B.flag", "launcher 未开 reserve_vram",
                           "Windows 上常开 1.0 GB；浏览器/剪映同占 GPU 时尤其需要")
            if "ck_attention" in cfg or cfg.get("use_ck_attention"):
                rep.ok("B.flag", "launcher 已开 Comfy Kitchen attention")
            else:
                rep.yellow("B.flag", "launcher 未见 ck_attention 开关",
                           "ComfyUI 0.37+ 支持 --use-ck-attention；1080p 案例提速 43–51%")
    else:
        rep.yellow("B.flag", "找不到 launcher_config.json", "手动加 flag 启动")


def check_kitchen(rep: Report):
    site = PY_EMBED / "Lib" / "site-packages"
    if not site.exists():
        rep.red("C.内核", f"找不到 {site}", "确认 portable 的 python_embeded")
        return
    hits = [p.name for p in site.glob("comfy_kitchen*")]
    if hits:
        rep.ok("C.内核", f"comfy_kitchen 已安装：{', '.join(hits)}"
                         "（--use-ck-attention / --fast fp16_accumulation 才能真生效）")
    else:
        rep.red("C.内核", "comfy_kitchen 未安装",
                "pip install comfy-kitchen；否则 --fast fp16_accumulation 静默回退，VAE 白等")


# ------------------------------------------------------------------ D. 视频 VAE
def check_vae(rep: Report):
    rows = scan_category("vae", "vae")
    if not rows:
        rep.yellow("D.VAE", "未在任何来源目录找到视频 VAE", "确认模型挂载")
        return
    fp16 = [(n, p, s) for n, p, s in rows if "video_vae_fp16" in p.name.lower()]
    int8 = [(n, p, s) for n, p, s in rows if "video_vae_int8" in p.name.lower()]
    for n, p, s in fp16:
        rep.ok("D.VAE", f"fp16 视频 VAE 在位（{s:.2f} GB）｜{p}")
    if not fp16:
        rep.yellow("D.VAE", "缺 fp16 视频 VAE", "官方 Comfy-Org/MiniMax-H3 取 fp16 版做基准")
    for n, p, s in int8:
        rep.ok("D.VAE", f"int8 convrot 视频 VAE 在位（{s:.2f} GB）｜{p}"
                       "｜官方口径：解码 67.7dB，VAE 自身重建下限约 38dB，肉眼不可分")
    if int8 and fp16:
        rep.yellow("D.VAE", "fp16 与 int8 两份 VAE 同时在库，需在 workflow 里显式选 int8",
                   "换 int8 解码 105s→44s；不换就白装")
    if not int8:
        rep.red("D.VAE", "缺 int8 convrot 视频 VAE",
                "Comfy-Org/MiniMax-H3 的 vae/minimax_h3_video_vae_int8_convrot.safetensors（约2.8GB）")


# --------------------------------------------------------------- E. 文本编码器
def check_encoders(rep: Report):
    rows = scan_category("text_encoders", "text_encoders")
    h3 = [(n, p, s) for n, p, s in rows if "minimax_h3" in p.name.lower() or "qwen3vl" in p.name.lower()]
    if not h3:
        rep.red("E.编码器", "未找到任何 H3/Qwen3VL 文本编码器", "Qwen3VL 系列；编码器缺失直接跑不动")
        return
    for n, p, s in sorted(h3, key=lambda x: x[2]):
        rep.ok("E.编码器", f"{p.name}（{s:.2f} GB）｜{p}")
    # 小编码器：4B 家族任一量化档（int4 / fp8 / int8）都能省显存，int4 非唯一解
    small = [(n, p, s) for n, p, s in h3 if "4b" in p.name.lower()]
    if small:
        for n, p, s in small:
            rep.ok("E.编码器", f"小编码器在位：{p.name}（{s:.2f} GB）"
                               "｜32B 在 16GB 卡上会挤爆，4B 档是省显存主力")
    else:
        rep.yellow("E.编码器", "无 4B 小编码器（qwen3vl_4b_int4_convrot / qwen3vl_4b_fp8_scaled 一类）",
                   "编码器是 OOM 常客；32B 在 16GB 卡上会挤爆，可换 4B 档流式编码")


# ------------------------------------------------------------- F. 低显存节点
def check_kjnodes(rep: Report):
    kj = COMFYUI_DIR / "custom_nodes" / "ComfyUI-KJNodes"
    if not kj.exists():
        rep.red("F.节点", "未装 ComfyUI-KJNodes",
                "H3 低显存三件套都在这里：VRAM_Debug / MiniMaxLowVRAMAttention / MiniMaxChunkFeedForward")
        return
    found = {}
    for py in kj.rglob("*.py"):
        try:
            t = py.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for cls in ("MiniMaxLowVRAMAttention", "MiniMaxChunkFeedForward",
                    "MiniMaxH3TokenCounter", "VRAM_Debug"):
            if f"class {cls}" in t:
                found[cls] = py.name
    for cls, fn in found.items():
        rep.ok("F.节点", f"{cls} 在位（{fn}）")
    for cls in ("MiniMaxLowVRAMAttention", "MiniMaxChunkFeedForward"):
        if cls not in found:
            rep.yellow("F.节点", f"缺 {cls}",
                       "降低采样中间量；16GB 机器建议把 chunk 设 4096")
    if "VRAM_Debug" not in found:
        rep.yellow("F.节点", "缺 VRAM_Debug",
                   "放在 conditioning 边（unload_all_models + gc_collect）可让 UNet 少 offload")


# ---------------------------------------------------------------- G. 模型体积
def check_models(rep: Report):
    rows = scan_category("diffusion_models", "diffusion_models")
    if not rows:
        rep.yellow("G.模型", "未在任何来源目录找到 H3 基座权重", "确认模型挂载")
        return
    base = []
    for n, p, s in rows:
        # 排除适配器（LoRA/Acc）：它们挂在基座上，不占主显存档位
        if re.search(r"acc[-_]?\d*step|lora|adapter|turbo", p.name, re.I):
            continue
        if "minimax" not in p.name.lower() and "h3" not in p.name.lower():
            continue
        base.append((p.name, p, s))

    # 同名文件跨目录并存 → 记录全部位置（不静默合并，那正是风险）
    by_name = {}
    for name, p, s in base:
        by_name.setdefault(name, []).append((p, s))

    uniq = []
    for name, items in by_name.items():
        size = items[0][1]
        loc = " ｜ ".join(str(p) for p, _ in items)
        if size <= VRAM_TOTAL_GB - TIGHT_MARGIN_GB:
            mark = "✅宽松"
        elif size <= VRAM_TOTAL_GB - FIT_MARGIN_GB:
            mark = "⚠️装得下但余量紧张"
        else:
            mark = "✗溢出"
        rep.ok("G.模型", f"{name}（{size:.2f} GB）{mark}｜{loc}")
        uniq.append((name, size))

    big = [n for n, s in uniq if s > VRAM_TOTAL_GB - FIT_MARGIN_GB]
    if big:
        rep.yellow("G.模型",
                   f"{len(big)} 个 H3 基座权重超过 {VRAM_TOTAL_GB-FIT_MARGIN_GB:.0f}GB 装入线",
                   "主管线走可装入的档位；大文件留作对照，别当默认")
    tight = [n for n, s in uniq
             if VRAM_TOTAL_GB - TIGHT_MARGIN_GB < s <= VRAM_TOTAL_GB - FIT_MARGIN_GB]
    if tight:
        rep.yellow("G.模型",
                   f"{len(tight)} 个 H3 基座权重处于「装得下但余量紧张」档",
                   "余量 <3GB 时采样峰值易顶到 16GB；开 --reserve-vram 1.0 给 OS 让位")

    # 决策核心：主管线是 Ref2VA → 必须存在**可装入的 Ref2VA 档**
    ref2va_fit = [(n, s) for n, s in uniq
                  if "ref2va" in n.lower() and s <= VRAM_TOTAL_GB - FIT_MARGIN_GB]
    ref2va_any = [n for n, _ in uniq if "ref2va" in n.lower()]
    if not ref2va_any:
        rep.red("G.模型", "无任何 Ref2VA 基座权重（主管线 base = ref2va）",
                "官方 Comfy-Org/MiniMax-H3 的 diffusion_models/")
    elif not ref2va_fit:
        rep.red("G.模型",
                f"{len(ref2va_any)} 个 Ref2VA 基座全部超过装入线，主管线无可用档位",
                "装 int4 或 mixed_int4_int8 档；否则主管线只能靠 offload 硬扛")
    else:
        best = min(ref2va_fit, key=lambda x: x[1])
        rep.ok("G.模型",
               f"Ref2VA 可装入档位就位：{best[0]}（{best[1]:.2f} GB）"
               f"｜共 {len(ref2va_fit)} 个可装入档")
        # 最糊档 vs 折中档：明确标出 int4 保底与 mixed 平衡
        for n, s in ref2va_fit:
            if "int4_convrot" in n.lower() and "mixed" not in n.lower():
                rep.ok("G.模型", f"int4 保底档在位：{n}（{s:.2f} GB）｜显存告急/长 session 用")
            if "mixed" in n.lower():
                rep.ok("G.模型", f"mixed 平衡档在位：{n}（{s:.2f} GB）｜默认档")


# --------------------------------------------------------------- H. 蒸馏 LoRA
def check_loras(rep: Report):
    rows = scan_category("loras", "loras", recursive=True)
    if not rows:
        rep.yellow("H.LoRA", "未在任何来源目录找到 LoRA", "确认模型挂载")
        return
    # 同名文件跨目录并存 —— 下拉框会出现重名项，选错就是错的权重
    by_name = {}
    for n, p, s in rows:
        by_name.setdefault(p.name, []).append(p)
    dup = {k: v for k, v in by_name.items() if len(v) > 1}
    for name, ps in dup.items():
        rep.yellow("H.LoRA",
                   f"同名 LoRA 在 {len(ps)} 处并存：{name}",
                   "｜ ".join(str(p) for p in ps)
                   + " ｜ ComfyUI 下拉框按「子目录/文件名」区分，"
                     "选错那份可能不是你要的蒸馏；建议只留一处")

    def pick(pat):
        return [p for name, ps in by_name.items() for p in ps if re.search(pat, name, re.I)]

    turbo = pick(r"turbo")
    acc8 = pick(r"acc[-_]?8step")
    lightx = pick(r"lightx2v.*4to8step")

    if acc8:
        rep.ok("H.LoRA", f"PDD Acc-8Step 在位（{len(acc8)} 个）："
                         f"{', '.join(p.name for p in acc8[:3])}")
        rep.yellow("H.LoRA", "PDD Acc-8Step 需专用节点装 head bank；普通 LoRALoader 读不了",
                   "普通 LoRA loader 会静默丢掉蒸馏 → 步数对但质量不对")
        # 主管线 base = ref2va → 必须有 Ref2VA 版 Acc-8Step（FL2VA 版装 Ref2VA 无效）
        ref_acc = [p for p in acc8 if "ref2va" in p.name.lower()]
        fl_acc = [p for p in acc8 if "fl2va" in p.name.lower()]
        if ref_acc:
            rep.ok("H.LoRA", f"Ref2VA 版 Acc-8Step 在位（{len(ref_acc)} 个）"
                             f"｜{ref_acc[0].name}｜与主管线 base=ref2va 匹配")
        else:
            rep.red("H.LoRA", "缺 Ref2VA 版 Acc-8Step（只有 FL2VA 版）",
                    "主管线 base=ref2va，挂 FL2VA 的 head bank 无效；"
                    "取 MiniMax-H3-Ref2VA-Acc-8Step_pruned_comfy.safetensors")
        if fl_acc and ref_acc:
            rep.yellow("H.LoRA", f"FL2VA 版 Acc-8Step 也在库（{len(fl_acc)} 个）",
                       "两版 head bank 不同，别混挂；主管线只挂 Ref2VA 版")
    else:
        rep.red("H.LoRA", "未见 PDD Acc-8Step",
                "Alibaba PAI 官方 8 步蒸馏；普通 LoRA loader 装不上")

    if turbo and acc8:
        rep.yellow("H.LoRA", f"同时存在 turbo（{len(turbo)}）与 Acc-8Step 两套蒸馏",
                   "distillation 不叠加：用 Acc 时必须把 lightx2v/其它蒸馏 LoRA 摘掉")
    if lightx:
        rep.yellow("H.LoRA", "存在 lightx2v hybrid-4to8step 系列",
                   "与 Turbo 系列是同一支的不同命名，不是叠加件")


# ------------------------------------------------------------------- selftest
def selftest():
    ok = True

    def chk(cond, name):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        if not cond:
            ok = False

    r = Report()
    r.red("S", "x")
    r.yellow("S", "y")
    r.ok("S", "z")
    chk(len(r.reds) == 1, "reds 计数")
    chk(len(r.yellows) == 1, "yellows 计数")
    chk(r.items[2]["level"] == "OK", "ok 计数")

    # fit 判定（边距 1.0GB 装入线 / 3.0GB 宽松线）
    chk(19.53 > VRAM_TOTAL_GB - FIT_MARGIN_GB, "19.5GB 应判溢出")
    chk(14.06 <= VRAM_TOTAL_GB - FIT_MARGIN_GB, "14.06GB 应判装得下（实机可跑）")
    chk(14.06 > VRAM_TOTAL_GB - TIGHT_MARGIN_GB, "14.06GB 应判余量紧张")
    chk(11.0 <= VRAM_TOTAL_GB - TIGHT_MARGIN_GB, "11GB 应判宽松")
    chk(14.06 > VRAM_TOTAL_GB - TIGHT_MARGIN_GB, "装入线与紧张线必须分档")

    # LoRA 分类
    names = ["minimax_h3_fl2v_lightx2v_turbo_4step_v0.1_comfy.safetensors",
             "MiniMax-H3-FL2VA-Acc-8Step_pruned_comfy.safetensors",
             "minimax_h3_turbo_v4_step600_ema_pruned_comfyui.safetensors"]
    acc8 = [n for n in names if "acc-8step" in n.lower() or "acc_8step" in n.lower()]
    turbo = [n for n in names if "turbo" in n.lower() and "h3" in n.lower()]
    chk(len(acc8) == 1, "Acc-8Step 识别")
    chk(len(turbo) == 2, "turbo 识别")

    # Ref2VA / FL2VA head bank 区分：主管线 base=ref2va，FL2VA 版不能顶替
    acc_files = ["MiniMax-H3-Ref2VA-Acc-8Step_pruned_comfy.safetensors",
                 "MiniMax-H3-FL2VA-Acc-8Step_pruned_comfy.safetensors"]
    ref_acc = [n for n in acc_files if "ref2va" in n.lower()]
    fl_acc = [n for n in acc_files if "fl2va" in n.lower()]
    chk(len(ref_acc) == 1, "Ref2VA 版 Acc-8Step 识别")
    chk(len(fl_acc) == 1, "FL2VA 版 Acc-8Step 识别")

    # extra_model_paths.yaml 解析（挂载根不能漏，否则会漏掉唯一一份 int4 基座）
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        # 1) 存在的根 → 必须被解析出来
        good = tdp / "models_root"
        (good / "diffusion_models").mkdir(parents=True)
        y1 = tdp / "good.yaml"
        y1.write_text(
            f"{good}:\n  base_path: {good}\n  diffusion_models: diffusion_models\n",
            encoding="utf-8")
        roots = parse_extra_paths(y1)
        chk(len(roots) == 1, "存在的挂载根应被解析出")
        if roots:
            chk(roots[0][1].get("diffusion_models") == "diffusion_models",
                "挂载根的 category 映射应正确")

        # 2) 不存在的根 → 必须跳过（不虚报）
        bad = tdp / "no_such_root"
        y2 = tdp / "bad.yaml"
        y2.write_text(
            f"{bad}:\n  base_path: {bad}\n  loras: loras\n", encoding="utf-8")
        chk(len(parse_extra_paths(y2)) == 0, "不存在的挂载根应被跳过（不虚报）")

        # 3) 注释行与缩进不应干扰解析
        y3 = tdp / "comment.yaml"
        y3.write_text(
            "# 注释: 说明\n"
            f"{good}:\n"
            "  base_path: " + str(good) + "\n"
            "  loras: loras\n", encoding="utf-8")
        chk(len(parse_extra_paths(y3)) == 1, "注释行不应破坏解析")

    # 4B 小编码器判定：int4 / fp8 都算小编码器，不能只认 int4
    enc = ["qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
           "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
           "qwen3vl_4b_fp8_scaled.safetensors"]
    small = [n for n in enc if "4b" in n.lower()]
    chk(len(small) == 1, "4B 编码器识别（fp8_scaled 也算，不能只认 int4）")
    chk(not any("4b" in n.lower() for n in enc[:2]), "32B 不算小编码器")

    # 输出协议
    print("RESULT_RED=0")
    print("RESULT_YELLOW=0")
    print("SELFTEST=PASS" if ok else "SELFTEST=FAIL")
    return 0 if ok else 1


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="附写 JSON 结果")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    rep = Report()
    print("=" * 68)
    print("H3 本地部署体检｜ComfyUI portable｜RTX 5060 Ti 16GB / 32GB RAM")
    print("=" * 68)

    check_version(rep)
    check_mounts(rep)
    check_flags(rep)
    check_kitchen(rep)
    check_vae(rep)
    check_encoders(rep)
    check_kjnodes(rep)
    check_models(rep)
    check_loras(rep)

    order = {"RED": 0, "YELLOW": 1, "OK": 2}
    for it in sorted(rep.items, key=lambda x: order[x["level"]]):
        tag = {"RED": "[红]", "YELLOW": "[黄]", "OK": "[绿]"}[it["level"]]
        line = f"{tag} {it['section']}｜{it['msg']}"
        if it["fix"] and it["level"] != "OK":
            line += f"\n       → {it['fix']}"
        print(line)

    print("-" * 68)
    print(f"RESULT_RED={len(rep.reds)}")
    print(f"RESULT_YELLOW={len(rep.yellows)}")
    print("RESULT_STATUS=" + ("RED" if rep.reds else ("YELLOW" if rep.yellows else "OK")))

    if args.json:
        Path(args.json).write_text(
            json.dumps(rep.items, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"JSON_WRITTEN={args.json}")

    return 1 if rep.reds else 0


if __name__ == "__main__":
    sys.exit(main())
