#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ref2va_wiring_check.py — 参考图「稿本声明」与「工作流实接」对账（2026-11-06 新建）

为什么要有这个脚本
------------------
2026-11-06 早间自学实测：`_S01v2–v17` 十六版稿本全部写着「图1 苏禾｜图2 田婶｜图8 粥棚（3/9）」，
但拉 ComfyUI `/history` 的 23 次运行 payload，`MiniMaxH3ReferenceToVideo` 节点每次只有
`ref_images.ref_image_0` 一个键，整个 graph 里只有一个 `LoadImage`，指向
`pasted/image (44).png`（一张红衣宫殿图，与本剧无关）。

而既有的 `ref2va_slot_check.py` **只读稿本的 ```text 块**——它校验的是"我写了几个槽"，
不是"它吃进了几个槽"。于是它永远绿，而实拍永远只有一张错图。

本脚本补的就是这条对账：
  声明面（稿本）  vs  执行面（ComfyUI history 的 graph）

用法
----
  python ref2va_wiring_check.py --history _hist_now.json --prompt _S01v16_一勺江山_砸碗.txt
  python ref2va_wiring_check.py --history _hist_now.json          # 只报实接，不比对
  python ref2va_wiring_check.py --history a.json b.json --prompt p.txt

判定
----
  🔴 W1 实接槽数 < 声明槽数
  🔴 W2 声明了 slot N，但实接的最大槽位 < N
  🔴 W3 实接图来自 `pasted/`（随手粘贴，不是项目资产）——这类图最容易一挂就是十几版
  🟡 W4 稿本「图槽」表头与 subject_definitions 的 `reference slot N` 不一致
  🟡 W5 整个 graph 只有 1 个 LoadImage（说明多槽在结构上不可能，不是忘了连）

退出码：0=通过  1=有红
"""
import sys, os, re, json, argparse


def load_history(path):
    """ComfyUI /history 返回 {run_id: {'prompt': [num, id, graph, extra, outputs]}}"""
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    runs = []
    for rid, item in data.items():
        graph = None
        pr = item.get('prompt') if isinstance(item, dict) else None
        if isinstance(pr, list) and len(pr) > 2 and isinstance(pr[2], dict):
            graph = pr[2]
        elif isinstance(item, dict) and isinstance(item.get('workflow'), dict):
            graph = None  # 只要 API 格式，UI 格式没有接线信息
        if not graph:
            continue
        nodes = {k: v for k, v in graph.items() if isinstance(v, dict) and 'class_type' in v}
        runs.append((rid, nodes))
    return runs


def wiring_of(nodes):
    """找到 H3 参考节点，返回 (wired{slot:int->filename}, n_loadimage)"""
    h3 = None
    for _, n in nodes.items():
        if n.get('class_type') == 'MiniMaxH3ReferenceToVideo':
            h3 = n
            break
    if h3 is None:
        return None, None
    wired = {}
    for k, v in h3.get('inputs', {}).items():
        m = re.match(r'ref_images\.ref_image_(\d+)$', k)
        if not m:
            continue
        slot = int(m.group(1)) + 1          # 键是 0-based，稿本写的是 1-based
        fn = '?'
        if isinstance(v, list) and len(v) == 2:
            src = nodes.get(str(v[0]), {})
            fn = src.get('inputs', {}).get('image', '?')
        wired[slot] = fn
    n_load = sum(1 for n in nodes.values() if n.get('class_type') == 'LoadImage')
    return wired, n_load


def declared_of(text):
    """稿本声明：'# 图槽：图1 苏禾｜图2 田婶｜图8 粥棚（3/9）' + 'reference slot N'"""
    header = []
    for line in text.splitlines():
        if '图槽' in line and '图' in line:
            header += [int(x) for x in re.findall(r'图\s*(\d+)', line)]
    body = [int(x) for x in re.findall(r'reference\s+slot\s+(\d+)', text)]
    return sorted(set(header)), sorted(set(body))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--history', nargs='+', required=True)
    ap.add_argument('--prompt', default=None)
    args = ap.parse_args()

    declared, body_slots = None, None
    if args.prompt:
        if not os.path.exists(args.prompt):
            print('✗ 稿本不存在: %s' % args.prompt); sys.exit(1)
        txt = open(args.prompt, 'r', encoding='utf-8', errors='replace').read()
        declared, body_slots = declared_of(txt)
        print('稿本声明：图槽表头 %s ／ subject_definitions %s'
              % (declared or '无', body_slots or '无'))
        print()

    total_red = total_yellow = 0
    seen = set()
    for hp in args.history:
        if not os.path.exists(hp):
            print('✗ 不存在: %s' % hp); continue
        runs = load_history(hp)
        print('=== %s（%d 次运行）===' % (os.path.basename(hp), len(runs)))
        for rid, nodes in runs:
            wired, n_load = wiring_of(nodes)
            if wired is None:
                print('  %s  非 Ref2VA 图（跳过）' % rid[:8]); continue
            sig = (tuple(sorted(wired.items())), n_load)
            is_new = sig not in seen
            if not is_new:
                print('  %s  与前面完全同构（%d 槽：%s）'
                      % (rid[:8], len(wired), ', '.join('图%d=%s' % (k, v) for k, v in sorted(wired.items()))))
                continue
            seen.add(sig)
            print('  %s  实接 %d 槽：%s ｜ LoadImage 节点 %d 个'
                  % (rid[:8], len(wired),
                     ', '.join('图%d=%s' % (k, os.path.basename(str(v))) for k, v in sorted(wired.items())),
                     n_load))

            if declared is not None:
                if len(wired) < len(declared):
                    print('    🔴 W1 实接 %d 槽 < 声明 %d 槽（声明 %s）'
                          % (len(wired), len(declared), declared)); total_red += 1
                if wired and declared and max(wired) < max(declared):
                    print('    🔴 W2 声明到图%d，实接最大只到图%d' % (max(declared), max(wired))); total_red += 1
            for k, v in wired.items():
                if 'pasted/' in str(v):
                    print('    🔴 W3 图%d 来自粘贴缓存 %s（不是项目资产）' % (k, v)); total_red += 1
            if n_load == 1 and (declared is None or len(declared) > 1):
                print('    🟡 W5 graph 里只有 1 个 LoadImage——多槽在结构上不成立，不是"忘了连"'); total_yellow += 1
        print()

    if declared is not None and body_slots is not None and declared and body_slots:
        if declared != body_slots:
            print('🟡 W4 图槽表头 %s ≠ subject_definitions 声明 %s' % (declared, body_slots)); total_yellow += 1

    print('RESULT_RED=%d RESULT_YELLOW=%d' % (total_red, total_yellow))
    sys.exit(1 if total_red else 0)


if __name__ == '__main__':
    main()
