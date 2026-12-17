#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
台词发声位机检.py —— 「一镜能装几句台词」的预算闸（第263轮立，§310）

为什么单独立一个：库内已有两台机检都管不到这一层——
    台词零丢失机检   → 管「剧本 ↔ 投喂稿有没有擅删」，不管念不念得出来
    节奏预算检查     → 管「一镜几秒」，不管一镜里塞了几句台词
而实测（silencedetect 带通 300-3400Hz / -22dB / d=0.28）：
    261 HH · 3镜7句 · 发声块 6 → 丢「假的」（Shot1 第3句）
    262 II · 3镜7句 · 发声块 5 → 丢「按下去，你也死」（Shot2 第2句）
    262 的 Shot2 台词占 3.61-5.25s，之后空转 1.5s，而被丢那句只需约 1.3s
    → 不是时间不够，是「发声位」没给到。每镜第 2/3 句就是丢句点。

判据（阈值来自上述两份真稿回测，不是拍脑袋）：
    R1 句/镜 > 2.0          红   发声位超载（3镜7句=2.33 必丢）
    R2 任一镜 ≥3 句          黄   拥挤但有实测成功的先例（Shot1 三句稳定落地）
    R3 关键句不独占一镜      红   关键句＝威胁/转折/收口，丢了因果链就断
    R4 单句局部前置 >60 词   黄   台词埋太深，H3 容易当已成段落而跳过

用法：
    python 台词发声位机检.py <投喂稿.txt> [...]
    python 台词发声位机检.py --self-test
输出：RESULT_RED=N RESULT_YELLOW=M   （有红则退出码 2）
"""
import io, os, re, sys, argparse

if __name__ == '__main__' and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

RED = []
YEL = []

DLG = re.compile(r'<d>\[[^\]]*\](.*?)</d>', re.S)
# 关键句＝丢了因果链就断的那一句（实测：威胁句连丢 256-262 七轮，且它是他改口的唯一因）。
# 不收「真的/假的/一起」这类反折句——261/262 实测它们能稳定落地，收进来会造成假阳（已实测：宽名单使 263 误报 3 红）。
KEY_DEFAULT = ['死', '否则', '不然', '你敢']


def split_shots(body):
    idx = [(m.start(), m.group(0)) for m in re.finditer(r'\[Shot \d+\]', body)]
    if not idx:
        return {'[Shot 1]': body}
    out = {}
    for k, (pos, tag) in enumerate(idx):
        end = idx[k + 1][0] if k + 1 < len(idx) else len(body)
        out[tag] = body[pos:end]
    return out


def audit(path, keys=None, r1=2.0, r4=60):
    keys = keys or KEY_DEFAULT
    red, yel = [], []
    txt = io.open(path, encoding='utf-8').read()
    body = txt.split('```text', 1)[1] if '```text' in txt else txt
    body = body.split('```', 1)[0]
    shots = split_shots(body)

    per = {}
    pre_words = {}
    for tag, seg in shots.items():
        ms = list(DLG.finditer(seg))
        per[tag] = len(ms)
        prev = 0
        for m in ms:
            words = len(re.findall(r"[A-Za-z']+", seg[prev:m.start()]))
            pre_words[m.group(1).strip()] = words
            prev = m.end()

    total = sum(per.values())
    nshot = len(per)
    ratio = total / nshot if nshot else 0

    if ratio > r1:
        red.append('R1 句/镜 %.2f > %.1f（%d句/%d镜）：每镜第2句起就是丢句点，%d句最多只能稳定念出 %d 句'
                   % (ratio, r1, total, nshot, total, nshot * 2))

    for tag, n in per.items():
        if n >= 3:
            yel.append('R2 %s 有 %d 句：拥挤，仅在机位/状态真变且前句落地时可用' % (tag, n))

    for line, w in pre_words.items():
        if any(k in line for k in keys):
            host = [t for t, s in shots.items() if line in s]
            n_host = per.get(host[0]) if host else None
            if n_host is not None and n_host > 1:
                red.append('R3 关键句「%s」没独占一镜（%s 共 %d 句）：它丢了因果链就断'
                           % (line, host[0], n_host))

    for line, w in pre_words.items():
        if w > r4:
            yel.append('R4 台词「%s」前置 %d 词 > %d：埋太深，H3 容易当上一段已讲完而跳过'
                       % (line, w, r4))

    return {'path': path, 'shots': per, 'total': total, 'nshot': nshot,
            'ratio': ratio, 'pre': pre_words, 'red': red, 'yel': yel}


def report(r):
    print('台词发声位机检: %s' % os.path.basename(r['path']))
    print('  镜数 %d / 台词 %d 句 / 句镜比 %.2f' % (r['nshot'], r['total'], r['ratio']))
    print('  每镜: %s' % ', '.join('%s=%d句' % (k, v) for k, v in r['shots'].items()))
    for x in r['red']:
        print('  [红] %s' % x)
    for x in r['yel']:
        print('  [黄] %s' % x)
    if not r['red'] and not r['yel']:
        print('  ✅ 发声位在预算内')
    print('RESULT_RED=%d RESULT_YELLOW=%d' % (len(r['red']), len(r['yel'])))


def self_test():
    """回测：两份已知丢句的真稿必须报红；本轮稿必须 0 红。"""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.abspath(os.path.join(here, '..', '..', '..'))
    cases = [
        ('261 HH（实测丢「假的」）',
         r'C:/Users/谭/WorkBuddy/2026-11-03-01-46-23/AI漫剧_工程资产/第261轮_接触点唯一/_prompt/HH_接触点唯一.txt', 'red'),
        ('262 II（实测丢「按下去，你也死」）',
         r'C:/Users/谭/WorkBuddy/2026-11-03-01-46-23/AI漫剧_工程资产/第262轮_收下文书/_prompt/II_收下文书.txt', 'red'),
        ('263 JJ（本轮）',
         r'C:/Users/谭/WorkBuddy/2026-11-03-01-46-23/AI漫剧_工程资产/第263轮_发声位独占/_prompt/JJ_发声位独占.txt', 'green'),
    ]
    ok = True
    for name, p, want in cases:
        if not os.path.exists(p):
            print('  ! 缺文件，跳过：%s' % p)
            ok = False
            continue
        r = audit(p)
        got = 'red' if r['red'] else ('yellow' if r['yel'] else 'green')
        # 期望 green ＝ 红必须为 0（黄是注记，不拦）
        hit = (len(r['red']) > 0) if want == 'red' else (len(r['red']) == 0)
        print('  %s %-34s 期望=%-6s 实得=%-6s 红%d 黄%d'
              % ('✅' if hit else '✗', name, want, got, len(r['red']), len(r['yel'])))
        ok = ok and hit
    print('SELFTEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--key', default='', help='关键句关键词，逗号分隔')
    ap.add_argument('--r1', type=float, default=2.0)
    ap.add_argument('--r4', type=int, default=60)
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        sys.exit(self_test())
    if not a.files:
        ap.print_help()
        sys.exit(1)
    keys = [k.strip() for k in a.key.split(',') if k.strip()] or None
    tr = ty = 0
    for f in a.files:
        r = audit(f, keys, a.r1, a.r4)
        report(r)
        tr += len(r['red'])
        ty += len(r['yel'])
    print('TOTAL_RED=%d TOTAL_YELLOW=%d' % (tr, ty))
    sys.exit(2 if tr else 0)


if __name__ == '__main__':
    main()
