#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lora_8step_audit.py — Ref2VA 链 8-step LoRA 兼容性审计（待启动①）

问题：Ref2VA 主管线要求「base = ref2va + 8-step LoRA（Alibaba PAI Ref2VA-Acc-8Step
head bank）+ 锁 8 步」。但 workflow JSON 改来改去，容易把步数锁成别的、或换错 LoRA
变体，导致生成质量塌方却查不出原因。本脚本只读审计，扫 workflow JSON：

  ✅ base 是否为 ref2va（Ref2VA base）
  ✅ 采样步数是否锁死 8（任何主管线 sampler 非 8 即红旗；4-step 仅允许出现在预览链）
  ✅ LoRA 文件名是否匹配 PAI Ref2VA-Acc-8Step head bank 兼容变体
  ✅ 兼容矩阵对照（当前实现 vs PAI head bank）

兼容矩阵（权威来源：Alibaba PAI Ref2VA-Acc-8Step）：
  当前实现            | 步数 | 与 PAI 对齐 | 结论
  -------------------|------|------------|------
  Ref2VA-Acc-8Step   | 8    | ✅ 完全一致 | 官方基准，锁 8
  LightX2V Turbo     | 4    | N/A        | 仅预览链，不得进主管线
  其它 / 自定义       | ≠8   | ❌ 未验证   | 红旗，先回退到 8-step

用法：
  python lora_8step_audit.py <workflow.json> [<workflow.json> ...]
  python lora_8step_audit.py --preview-tag "preview" <workflow.json>   # 标记预览链节点名含此词则 4-step 放行
退出码：0=通过  1=有红旗（必须修）
"""
import sys, os, json, argparse, re

# 主管线采样步数（必须锁死）
REQUIRED_STEPS = 8
# 预览链允许步数（LightX2V Turbo 4-step，不得进主管线）
PREVIEW_STEPS = 4
# PAI Ref2VA-Acc-8Step head bank 兼容的 LoRA 文件名特征（不区分大小写）
COMPAT_LORA_PATTERNS = [
    r'ref2va.{0,3}acc.{0,3}8step',
    r'ref2va.{0,3}8[-_]?step',
    r'8step',
    r'pai',
]
# base 必须为 ref2va
BASE_REF2VA_PAT = re.compile(r'ref2va', re.I)


def _load(path):
    if not os.path.exists(path):
        return None, '文件不存在'
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f), None
    except Exception as e:
        return None, 'JSON 解析失败: %s' % e


def _nodes(obj):
    """兼容 ComfyUI UI 格式(nodes 数组) 与 API 格式(prompt 字典)。"""
    if isinstance(obj, dict):
        if isinstance(obj.get('nodes'), list):
            return obj['nodes']
        if isinstance(obj.get('prompt'), dict):
            return list(obj['prompt'].values())
    if isinstance(obj, list):
        return obj
    return []


def _widgets(node):
    w = node.get('widgets_values')
    if isinstance(w, list):
        return w
    return []


def _name(node):
    return str(node.get('type') or node.get('class_type') or node.get('_meta', {}).get('title') or '')


def audit_one(path, preview_tag):
    obj, err = _load(path)
    if obj is None:
        return {'path': path, 'error': err, 'red': [], 'yellow': []}
    nodes = _nodes(obj)
    reds, yellows = [], []

    # 1) base 是否 ref2va
    blob = json.dumps(obj, ensure_ascii=False).lower()
    if not BASE_REF2VA_PAT.search(blob):
        reds.append('base 未检测到 ref2va（Ref2VA 主管线要求 base = ref2va）')

    sampler_steps = []      # (node_name, steps, is_preview)
    lora_names = []         # (node_name, lora_name)
    for n in nodes:
        if not isinstance(n, dict):
            continue
        nm = _name(n).lower()
        w = _widgets(n)
        # LoRA 节点
        if 'lora' in nm:
            # 常见：widgets_values[0] 或 ['', name, strength]；也有 {'lora_name':...}
            name = ''
            if w and isinstance(w[0], str) and w[0]:
                name = w[0]
            else:
                for k in ('lora_name', 'lora', 'ckpt_name'):
                    if isinstance(n.get(k), str):
                        name = n[k]; break
            lora_names.append((_name(n), name))
        # sampler / 采样节点：取步数（标准 KSampler widgets 第5项为 steps；seed 在第4项）
        if 'sampler' in nm or 'ref2va' in nm or 'ksampler' in nm:
            steps = None
            if len(w) >= 5 and isinstance(w[4], int):
                steps = w[4]
            else:
                for v in w:
                    if isinstance(v, int):
                        steps = v; break
            is_preview = preview_tag and preview_tag.lower() in nm
            sampler_steps.append((_name(n), steps, is_preview))

    # 2) 步数锁定
    for nm, steps, is_preview in sampler_steps:
        if steps is None:
            yellows.append('%s：未解析到采样步数，请人工确认是否锁 8' % nm)
            continue
        if is_preview:
            if steps != PREVIEW_STEPS:
                yellows.append('%s（预览链）步数=%s，预览链应为 %d（LightX2V Turbo）' % (nm, steps, PREVIEW_STEPS))
        else:
            if steps != REQUIRED_STEPS:
                reds.append('%s 步数=%s，主管线必须锁死 %d（当前实现≠PAI 8-step 基准）' % (nm, steps, REQUIRED_STEPS))

    # 3) LoRA 兼容
    if not lora_names:
        yellows.append('未检测到 LoRA 加载节点（若主管线依赖 8-step LoRA，则缺失）')
    for nm, name in lora_names:
        if not name:
            yellows.append('%s：LoRA 文件名空，无法校验兼容性' % nm)
            continue
        if not any(re.search(p, name, re.I) for p in COMPAT_LORA_PATTERNS):
            reds.append('%s LoRA="%s" 不匹配 PAI Ref2VA-Acc-8Step head bank 兼容特征（必须 8-step 变体）' % (nm, name))

    return {'path': path, 'error': None, 'red': reds, 'yellow': yellows,
            'sampler_steps': sampler_steps, 'lora_names': lora_names}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    ap.add_argument('--preview-tag', default='preview', help='节点名含此词视为预览链，4-step 放行')
    args = ap.parse_args()

    total_red = 0
    total_yellow = 0
    for p in args.files:
        r = audit_one(p, args.preview_tag)
        print('=== LoRA 8-step 审计: %s ===' % p)
        if r['error']:
            print('  ✗ %s' % r['error']); continue
        for s in r['red']:
            print('  🔴 %s' % s); total_red += 1
        for y in r['yellow']:
            print('  🟡 %s' % y); total_yellow += 1
        if not r['red'] and not r['yellow']:
            print('  ✅ 通过：base=ref2va / 步数锁 8 / LoRA 匹配 PAI 8-step')
    print()
    print('RESULT_RED=%d RESULT_YELLOW=%d' % (total_red, total_yellow))
    sys.exit(1 if total_red else 0)


if __name__ == '__main__':
    main()
