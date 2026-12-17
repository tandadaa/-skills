#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
参考职责探针.py —— 只读：查参考槽有没有「配套职责句」（2026-11-06 第七轮）

为什么做这个
------------
MiniMax 官方开源公告：H3-Base-Ref2VA 支持 ≤9 图 / ≤3 参考视频（2–15s 每段、
总 ≤15s）/ ≤3 音频 / 混合 ≤12 文件；但把多模态输入解析成 Context Intermediate
Representation 的 H3-Context-IR **是托管服务、未随开源发布**。
→ 本地 H3-Base 没有官方的「参考职责解释器」，职责必须自己写进 prompt：
   `Use Picture 1 for the character and Video 1 for motion and camera.`
不写 = 模型自己猜谁管身份、谁管运动 = 串味（§134 自证陷阱在参考层的实例）。

本探针只回答一个问题：**声明了的槽，有没有在文本里被点名派活。**

边界（刻意设计，别改）
----------------------
* **不接门禁**：不进 `一键体检.py` 的 CHECKERS，不产红灯/黄灯，不阻塞交付。
* **不判语义**：只报「这个槽周围找不到任何职责词」，不判职责写得对不对、
  也不判这个镜该不该挂 V1 —— 那是导演判断（CC3 同源）。
* **不双计**：结果行是 `RESULT_MISSING=N RESULT_DECLARED=M`，刻意避开
  「红灯 N · 黄灯 M」格式，防被父进程 PAT 正则误当机检结果收进去。
* **零申报静默跳过**：全文没有槽位标签就打 SKIP，不制造假红。
* 退出码默认恒 0；只有 `--strict` 且 missing>0 才返回 1（给想挂 CI 的人用）。

用法
----
  python 参考职责探针.py SEG01.md [SEG02.md ...]
  python 参考职责探针.py <目录>              # 递归扫 .md/.txt/.csv/.json
  python 参考职责探针.py --strict SEG01.md
  python 参考职责探针.py --selftest         # 内置 7 条回归，不落盘

支持的声明形态
--------------
  `<Picture 1>` / `<Video 1>` / `图1` / `图 8` / `P1` / `V1` / `reference slot 3`
  CSV：列名 `参考槽` + `参考职责`（`继承段级` = 合法，不计入缺失）
"""
import argparse
import csv
import io
import json
import os
import re
import sys

# 槽位标签。按 (kind, num) 去重：同一槽在全文任意一处被派过活即算通过，
# 否则「图槽表头」这种资产登记行会被重复报。
SLOT = re.compile(
    r"<\s*(Picture|Video)\s*(\d+)\s*>"              # g1,g2  <Picture 1>
    r"|\b(Picture|Video)\s+(\d+)\b"                 # g3,g4  Use Picture 1 for ...（官方示例的裸词写法）
    r"|图\s*(\d+)"                                   # g5     图1 / 图 8
    r"|(?<![A-Za-z0-9])(P|V)(\d+)(?![A-Za-z0-9])"   # g6,g7  P1 / V1
    r"|reference\s+slot\s+(\d+)"                     # g8     reference slot 3
    , re.I)

# 职责词（只做宽召回，不判对错）。中英并列，覆盖三通道分工的常用说法。
ROLE = re.compile(
    r"defines?|controls?|use[sd]?\s+[^\n]{0,60}?\s+for\b|serves?\s+as|anchors?|"
    r"identity|character|costume|\blook\b|"
    r"motion|camera|layout|staging|animation|trajectory|contacts?|occlusion|"
    r"environment|background|props?\b|"
    r"身份|定妆|母版|骨相|负责|只用于|锚点?|走位|运动|运镜|相机|时空|遮挡|"
    r"接触点|环境|场景|道具|光照|材质|声音|派活|管",
    re.I)

SUFFIX = ('.md', '.txt', '.csv', '.json')
INHERIT = '继承段级'


def _slots_of(line):
    """返回该行出现的 (kind, num) 集合。kind 归一为 P / V 两类。

    `<Picture N>` / `图N` / `P N` / `reference slot N` 都是图片槽 → 'P'；
    `<Video N>` / `V N` 是视频槽 → 'V'。归一后才能跨行按槽号合并，
    否则同一槽在表头写「图1」、正文写「<Picture 1>」会被算成两个。
    """
    found = set()
    for m in SLOT.finditer(line):
        if m.group(1):
            kind = 'P' if m.group(1).lower() == 'picture' else 'V'
            num = m.group(2)
        elif m.group(3):
            kind = 'P' if m.group(3).lower() == 'picture' else 'V'
            num = m.group(4)
        elif m.group(5):
            kind, num = 'P', m.group(5)
        elif m.group(6):
            kind, num = m.group(6).upper(), m.group(7)
        else:
            kind, num = 'P', m.group(8)
        found.add((kind, str(int(num))))
    return found


def audit_text(text):
    """逐行找标签，**只在同一行内**找职责词；按槽号去重。

    为什么不用 ±1 行窗口：实测「# 图槽：图1 苏禾｜图2 田婶｜图8 粥棚」这种
    资产登记行，下一行若写着 `Use Picture 1 for the character identity`，
    ±1 窗口会让图2/图8 也沾到职责词而假绿。派活必须点名，所以只认同行。
    """
    declared, assigned = set(), set()
    for line in text.splitlines():
        slots = _slots_of(line)
        if not slots:
            continue
        declared |= slots
        body = SLOT.sub(' ', line)  # 去掉标签本身，防 "Picture/Video" 被当职责词
        if ROLE.search(body):
            assigned |= slots
    return declared, assigned


def audit_csv(text):
    """CSV 专用：参考槽非「继承段级」时，参考职责必须有内容。"""
    declared, assigned, detail = set(), set(), []
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
    except Exception:
        return set(), set(), []
    if not rows or '参考槽' not in (rows[0].keys() if rows else {}):
        return set(), set(), []
    for idx, r in enumerate(rows, 1):
        slot = (r.get('参考槽') or '').strip()
        duty = (r.get('参考职责') or '').strip()
        if not slot or slot == INHERIT:
            continue
        for s in _slots_of(slot):
            declared.add(('row%s' % idx,) + s)
            if duty and duty != INHERIT:
                assigned.add(('row%s' % idx,) + s)
            else:
                detail.append('第%d行(镜%s) 参考槽=%s 但参考职责为空' % (
                    idx, r.get('镜号', '?'), slot))
    return declared, assigned, detail


def audit_one(path):
    if not os.path.isfile(path):
        return {'path': path, 'error': '文件不存在', 'declared': 0, 'missing': []}
    try:
        text = io.open(path, 'r', encoding='utf-8', errors='replace').read()
    except Exception as e:
        return {'path': path, 'error': str(e), 'declared': 0, 'missing': []}

    ext = os.path.splitext(path)[1].lower()
    if ext == '.json':
        # JSON 里通常把投喂稿塞在字符串字段中：整体当文本扫一遍即可
        declared, assigned = audit_text(text)
        detail = []
    elif ext == '.csv':
        declared, assigned, detail = audit_csv(text)
    else:
        declared, assigned = audit_text(text)
        detail = []

    missing = sorted(declared - assigned)
    labels = []
    for m in missing:
        if len(m) == 3:  # CSV 行标记
            labels.append('%s:%s%s' % (m[0], m[1], m[2]))
        else:
            kind, num = m
            labels.append('<Picture %s>' % num if kind == 'P' else '<Video %s>' % num)
    return {'path': path, 'error': None, 'declared': len(declared),
            'missing': labels, 'detail': detail}


def collect(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            for root, _, files in os.walk(p):
                for fn in sorted(files):
                    if fn.lower().endswith(SUFFIX):
                        out.append(os.path.join(root, fn))
        else:
            out.append(p)
    return out


def selftest():
    """内置 7 条回归：净/脏/零申报/视频槽/CSV/中文职责/防双计。"""
    cases = []

    clean = ("Use Picture 1 for the character identity.\n"
             "Use Video 1 for motion and camera.\n"
             "Use Picture 2 for the environment.\n")
    d, a = audit_text(clean)
    cases.append(('T1 净样本：三槽都派活', len(d - a) == 0 and len(d) == 3))

    dirty = ("# 图槽：图1 苏禾｜图2 田婶｜图8 粥棚（3/9）\n"
             "Use Picture 1 for the character identity.\n"
             "<Picture 8> sits on the table.\n")
    d, a = audit_text(dirty)
    # 图2 从未被派活；图8 在同一行也没职责词 → 2 个缺失；图1 被派活
    cases.append(('T2 脏样本：漏派活的槽被抓出', len(d - a) == 2 and len(d) == 3))

    d, a = audit_text('# 本段无参考图，纯文生视频。\nShe lifts the cup.\n')
    cases.append(('T3 零申报静默跳过', len(d) == 0))

    dv, av = audit_text('<Video 1> is loaded.\nNo other note.\n')
    cases.append(('T4 视频槽漏派活被抓出', ('V', '1') in (dv - av)))

    csv_clean = ('镜号,参考槽,参考职责\n'
                 '1,继承段级,段级已派活\n'
                 '2,V1+P1,V1:走位+相机时机｜P1:身份\n')
    d, a, det = audit_csv(csv_clean)
    cases.append(('T5 CSV：继承段级不报、显式槽已派活不报', len(d - a) == 0 and len(d) == 2))

    csv_dirty = ('镜号,参考槽,参考职责\n'
                 '1,继承段级,段级已派活\n'
                 '2,V1+P1,\n')
    d, a, det = audit_csv(csv_dirty)
    cases.append(('T6 CSV：显式槽职责空 → 报 1 条且带行号', len(d - a) == 2 and bool(det)))

    zh = '图1 管身份｜图2 负责环境｜V1 走位与相机时机\n'
    d, a = audit_text(zh)
    cases.append(('T7 中文职责词同样识别', len(d - a) == 0 and len(d) == 3))

    ok = True
    for name, cond in cases:
        print('  %s %s' % ('✅' if cond else '❌', name))
        ok = ok and cond
    # 防双计：本脚本源码里不得出现「红灯 N · 黄灯 M」这种会被父进程吃掉的摘要格式
    src = io.open(os.path.abspath(__file__), 'r', encoding='utf-8').read()
    guard = not re.search(r"红灯\s*\\d|print\(['\"]红灯", src)
    print('  %s T8 防双计：结果行不产出「红灯 N · 黄灯 M」' % ('✅' if guard else '❌'))
    ok = ok and guard
    print('RESULT_SELFTEST=%s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description='只读参考职责探针（不接门禁、不判语义）')
    ap.add_argument('paths', nargs='*')
    ap.add_argument('--strict', action='store_true', help='有漏派活时返回退出码 1')
    ap.add_argument('--selftest', action='store_true', help='跑内置回归')
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    if not args.paths:
        ap.print_help()
        return 0

    total_declared, total_missing = 0, 0
    for p in collect(args.paths):
        r = audit_one(p)
        print('=== 参考职责探针（只读）: %s ===' % p)
        if r['error']:
            print('  ✗ %s' % r['error'])
            continue
        if r['declared'] == 0:
            print('  SKIP 无参考槽声明（零申报不制造假红）')
            continue
        print('  声明槽位 %d 个' % r['declared'])
        for x in r['detail']:
            print('  [MISS] %s' % x)
        for x in r['missing']:
            print('  [MISS] %s 周围找不到任何职责词' % x)
        n = len(r['missing']) + len(r['detail'])
        if n == 0:
            print('  ✅ 全部槽位都在文本里被点名派过活')
        else:
            print('  → 只报「没派活」，不判职责对不对。示例：'
                  'Use Picture 1 for the character and Video 1 for motion and camera.')
        total_declared += r['declared']
        total_missing += n
    print()
    print('RESULT_MISSING=%d RESULT_DECLARED=%d' % (total_missing, total_declared))
    print('（只读探针，不进 CHECKERS；--strict 才影响退出码）')
    return 1 if (args.strict and total_missing) else 0


if __name__ == '__main__':
    sys.exit(main())
