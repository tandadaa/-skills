#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""model_pick.py — H3 Ref2VA 模型选型顾问（RTX 5060 Ti 16GB / 32GB RAM）

依据「画质优先」还是「稳定优先」给出推荐模型 + offload 建议 + 工作链配置。
数据来源：2026-11-08 本机磁盘实测体积（见 references/model_matrix.md）。

用法：
  python model_pick.py                  # 默认：平衡推荐
  python model_pick.py --mode quality  # 画质优先（mixed_int4_int8）
  python model_pick.py --mode stable   # 稳定优先（int4）
  python model_pick.py --mode overflow # 当前已溢出，给降级方案
  python model_pick.py --check         # 只查推荐档位在本机是否真实存在（跨挂载根）
退出码：0=给出推荐；1=推荐档位在本机找不到（该去挂载/下载）
"""
import argparse
import os
import sys
from pathlib import Path

COMFYUI_DIR = Path(r"B:\ComfyUI\ComfyUI_portable_TE_v260619\ComfyUI")
EXTRA_YAML = COMFYUI_DIR / "extra_model_paths.yaml"

# ---------------------------------------------------------------- 挂载根解析
def parse_extra_paths():
    """解析 extra_model_paths.yaml → [(base, {cat: 子目录})]（与 h3_deploy_audit 同逻辑）"""
    if not EXTRA_YAML.exists():
        return []
    roots, cur_base, cur_cats = [], None, {}
    try:
        lines = EXTRA_YAML.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return []
    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if not raw.startswith((" ", "\t")) and raw.rstrip().endswith(":"):
            if cur_base:
                roots.append((cur_base, cur_cats))
            cur_base, cur_cats = raw.rstrip()[:-1].strip(), {}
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
        if bp.exists():
            out.append((bp, cats))
    return out


def find_weight(filename, category="diffusion_models"):
    """跨本地 models + 挂载根找权重，返回 (路径 or None, [全部路径])"""
    hits = []
    local = COMFYUI_DIR / "models" / category
    if local.exists():
        hits += list(local.rglob(filename))
    for base, cats in parse_extra_paths():
        rel = cats.get(category)
        if not rel:
            continue
        d = base / rel.replace("/", os.sep)
        if d.exists():
            hits += list(d.rglob(filename))
    return (hits[0] if hits else None), hits


# ------------------------------------------------------- 实测模型谱（2026-11-08）
MODELS = {
    'hybrid': {
        'file': 'minimax_h3_hybrid_fl2va_ref2va_b25-49-int8.safetensors',
        'size_gb': 19.53, 'fits_16gb': False,
        'quality': '★★★★★ 最佳', 'stability': '✗ 超 16GB 触发软死锁/溢出',
        'note': '主管线画质首选但装不下，必须 offload 补偿或降级',
    },
    'pruned_int8': {
        'file': 'minimax_h3_ref2va_pruned_int8_convrot.safetensors',
        'size_gb': 19.53, 'fits_16gb': False,
        'quality': '★★★★☆', 'stability': '✗ 仍溢出 16GB',
        'note': '比 hybrid 略小，仍装不下；同档还有 fp8_scaled(19.52GB)',
    },
    'mixed': {
        'file': 'MiniMax_H3_Ref2VA_pruned_mixed_int4_int8_convrot.safetensors',
        'size_gb': 14.06, 'fits_16gb': True,
        'quality': '★★★☆☆ 折中（推荐平衡档）', 'stability': '△ 可装入，偶尔抖动',
        'note': '画质/稳定平衡点。⚠️ 只在 D 盘挂载根，B 盘镜像里没有',
    },
    'int4': {
        'file': 'minimax_h3_ref2va_pruned_int4_convrot.safetensors',
        'size_gb': 10.56, 'fits_16gb': True,
        'quality': '★★☆☆☆ 最糊但最稳', 'stability': '✅ 最稳，糊/脸崩/残影风险低',
        'note': '显存告急或长 session 翻车时的保底。⚠️ 只在 D 盘挂载根',
    },
}

CHAIN = {
    'ref2va_base': 'ref2va（base = ref2va）',
    'lora': '8-step LoRA：Alibaba PAI **Ref2VA**-Acc-8Step head bank + 锁 8 步（专用节点装，普通 LoRALoader 会静默丢蒸馏）',
    'preview': 'LightX2V Turbo 4-step on FL2VA preview chain（预览链，非主管线）',
    'slots': '视频工作流上限：9 个图参考槽 / 每段 4–5 角色槽',
    'encoder': '文本编码器换 4B 档（qwen3vl_4b_fp8_scaled, 4.88GB）；32B 档 14.6–25.3GB 会挤爆 16GB',
    'vae': '视频 VAE 显式选 int8 convrot（2.95GB），别用 fp16（4.85GB）',
}

REC = {
    'quality': ('mixed', '画质优先 → mixed_int4_int8（14.06GB 实测可装入，画质折中）。hybrid/pruned 19.5GB 装不下，强行 offload 反而拖慢且仍可能溢出。'),
    'stable':  ('int4', '稳定优先 → int4（10.56GB 最稳）。代价是糊/脸崩/残影，靠 prompt + workflow 纪律（eye-line/eye contact/Ref2VA 图主导）回填画质。'),
    'overflow':('int4', '当前已溢出 → 立刻切 int4 保底，并重启 ComfyUI 清 VRAM 碎片；事后评估是否回到 mixed。'),
    'balanced':('mixed', '平衡 → 默认 mixed_int4_int8；若连续翻车或长 session，降级 int4。'),
}


def report(key, advice):
    m = MODELS[key]
    print('=== H3 模型选型顾问（16GB 显存）===')
    print('推荐档位: %s' % key)
    print('→ %s' % advice)
    print()
    print('【推荐模型】')
    print('  文件: %s' % m['file'])
    print('  大小: %.2fGB（实测）  装得下16GB: %s' % (m['size_gb'], '是' if m['fits_16gb'] else '否'))
    print('  画质: %s' % m['quality'])
    print('  稳定: %s' % m['stability'])
    print('  备注: %s' % m['note'])
    found, hits = find_weight(m['file'])
    print('  本机位置: %s' % (found if found else '❌ 找不到（挂载未生效或未下载）'))
    if len(hits) > 1:
        print('  ⚠️ 同名文件 %d 处并存（改一处只生效一处）：' % len(hits))
        for h in hits:
            print('     - %s' % h)
    print()
    print('【工作链固定配置】')
    for k, v in CHAIN.items():
        print('  %s: %s' % (k, v))
    print()
    print('【offload 副作用提示】')
    print('  32GB RAM 瓶颈下 offload 对 few-step 采样有额外时延 + 稳定性副作用；')
    print('  建议每 3–5 段重启 ComfyUI 清 CUDA pool fragmentation / 分页池。')
    print('RESULT_RECOMMEND_MODEL=%s' % m['file'])
    print('RESULT_FITS_16GB=%s' % ('1' if m['fits_16gb'] else '0'))
    print('RESULT_MODEL_FOUND=%s' % ('1' if found else '0'))
    return 0 if found else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['quality', 'stable', 'overflow', 'balanced'], default='balanced')
    ap.add_argument('--check', action='store_true', help='只查本机是否有可装入的 Ref2VA 档位')
    args = ap.parse_args()

    if args.check:
        print('=== 可装入的 Ref2VA 档位核查（装入线 15GB）===')
        any_found = False
        for key in ('mixed', 'int4'):
            m = MODELS[key]
            found, hits = find_weight(m['file'])
            mark = '✅在位' if found else '❌缺失'
            print('  %s  %s  %.2fGB  %s' % (key, m['file'], m['size_gb'], mark))
            if found:
                any_found = True
                for h in hits:
                    print('        %s' % h)
        print('RESULT_ANY_REF2VA_FIT=%s' % ('1' if any_found else '0'))
        return 0 if any_found else 1

    key, advice = REC[args.mode]
    return report(key, advice)


if __name__ == '__main__':
    sys.exit(main())
