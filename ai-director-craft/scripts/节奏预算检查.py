#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
节奏预算检查.py —— 镜头长度是不是在"必崩区"

依据（实测）：《蚀灭者》EP05（即梦工作室）289 镜 / 510s
    ASL 1.77s · 中位 1.13s · 66% ≤2s · 26% <0.5s

为什么单独立一个检查器：镜头长度是「看起来专业」的最大单一来源，
比措辞重要得多。中位 >2.5s 是结构性问题，改形容词救不回来。

⚠️ 2026-11-21 第165轮分层修订（判据打架裁定，内核行400）：
    本脚本原基准（289镜/510s）来自**成片层**（后期人工剪成），
    直接套在**生成段层**会把官方合法的 2–3 镜段全部判死——
    官方 Ref2VA 口径：单段 2–3 镜合法，成片快节奏靠多条段拼接后期剪。
    修法：镜数分层——1 镜黄（一镜到底）／2–3 镜合法（不提示）／
    ≥4 镜黄（违反官方口径，例外需 E 版四条件）；中位 >2.5s 红只对
    ≥4 镜段生效，2–3 镜段降黄灯注记。

规则（2026-11-21 第165轮修订后）：
    >5s            红（任何层数；H3 一镜撑不住 3s 表演）
    >3s            黄（对话正反打/氛围慢镜可接受，但全片配额 ≤15%）
    中位 >2.5s     红（镜数 ≥4 时才是结构性问题）／黄（2–3 镜段＝官方合法格式，注记不拦）
    单段 1 镜      黄（一镜到底放大弱点）
    单段 2–3 镜    合法（官方口径，不提示）
    单段 ≥4 镜     黄（违反官方 2–3 镜口径；例外四条件：每镜状态/意图真变、≤5 镜、机位全不同、首跑人眼巡检——E 版五镜实证可行）
    >3s 占比 >15%  黄

豁免：文件头写 `# 节奏豁免: <理由>` → 长镜红降为黄（用于单镜实验）

用法：python 节奏预算检查.py <SEG.md> [...]
输出：RESULT_RED=N RESULT_YELLOW=M
"""
import sys, os, re, argparse, statistics as st

BENCH_MEDIAN = 1.13
BENCH_ASL = 1.77
RED_LEN = 5.0
YELLOW_LEN = 3.0
MEDIAN_RED = 2.5
OFFICIAL_MAX_SHOTS = 3   # 2026-11-21 第165轮：官方 2–3 镜口径（内核行400）
LONG_RATIO_MAX = 0.15


def audit(path):
    txt = open(path, 'r', encoding='utf-8', errors='ignore').read()
    m = re.search(r'detailed_description\s*:\s*(.*?)(?=overall_soundscape\s*:)', txt, re.S | re.I)
    dd = m.group(1) if m else txt
    m = re.search(r'时长\s*(\d+(?:\.\d+)?)\s*s', txt)
    if not m:
        # 2026-11-11 修：SEG 标准头写的是 `duration: 7.8`，旧版读不到 → total 兜底 10.0，
        # 末镜被算成 10.0-5.2=4.8s（实际 2.6s），凭空造出「结构性超长」红 / 0.1s 假绿。
        # 机检先得读得懂稿子，再谈判据松紧。
        m = re.search(r'^\s*duration\s*[:：]\s*(\d+(?:\.\d+)?)', txt, re.M | re.I)
    total = float(m.group(1)) if m else 10.0
    exempt = bool(re.search(r'节奏豁免\s*[:：]', txt))

    marks = list(re.finditer(r'\[Shot\s+(\d+)\]', dd, re.I))
    if not marks:
        return {'path': path, 'reds': [f'没解析到 [Shot N]，无法算节奏'], 'yellows': [],
                'lens': [], 'total': total, 'exempt': exempt}

    starts, ranges = [], []
    for i, mk in enumerate(marks):
        seg = dd[mk.end(): marks[i + 1].start() if i + 1 < len(marks) else len(dd)]
        # 2026-11-11：镜头头自报的 (a-b s) 区间是唯一权威；只在缺失时才退回
        # 「At 时间码差值 + 段总长」的旧算法，避免总长猜错连坐末镜。
        rng = re.search(r'\(\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*s\s*\)',
                        dd[mk.end(): mk.end() + 120])
        ranges.append((float(rng.group(1)), float(rng.group(2))) if rng else None)
        tm = re.search(r'At\s+(\d{1,2}):(\d{2})\.(\d{3})', seg)
        t = (int(tm.group(1)) * 60 + int(tm.group(2)) + int(tm.group(3)) / 1000.0) if tm else 0.0
        starts.append(t)
    if ranges and all(r is not None for r in ranges):
        lens = [round(max(0.1, b - a), 2) for a, b in ranges]
        total = ranges[-1][1]
    else:
        lens = []
        for i, t in enumerate(starts):
            nxt = starts[i + 1] if i + 1 < len(starts) else total
            lens.append(round(max(0.1, nxt - t), 2))

    reds, yellows = [], []
    for n, d in zip([int(x.group(1)) for x in marks], lens):
        if d > RED_LEN:
            msg = f'[Shot {n}] {d:g}s 超过 {RED_LEN:g}s 红线——漂移时间过长，任何细节错误都会被看清'
            (yellows if exempt else reds).append(msg + ('（已声明豁免）' if exempt else ''))
        elif d > YELLOW_LEN:
            yellows.append(f'[Shot {n}] {d:g}s 超过 {YELLOW_LEN:g}s——除非是对话正反打/氛围慢镜，否则砍短')

    med = st.median(lens)
    asl = st.mean(lens)
    if med > MEDIAN_RED:
        if len(lens) >= OFFICIAL_MAX_SHOTS + 1:
            # ≥4 镜还结构性超长 = 写了很多镜仍慢，真结构性问题，保留红
            msg = (f'中位镜头 {med:g}s > {MEDIAN_RED:g}s——结构性超长（基准 {BENCH_MEDIAN}s）。'
                   f'这是改措辞救不回来的问题，先拆镜')
            (yellows if exempt else reds).append(msg + ('（已声明豁免）' if exempt else ''))
        else:
            # 2026-11-21 第165轮：2–3 镜段中位超长是官方合法格式的必然结果，降黄灯注记
            yellows.append(f'中位镜头 {med:g}s > {MEDIAN_RED:g}s——但 {len(lens)} 镜段是官方合法格式'
                           f'（2–3 镜的段，内核行400）；成片快节奏靠多条段拼接后期剪，此灯不拦段层交付')

    if total <= 12:
        if len(lens) < 2:
            yellows.append(f'10 秒段只有 {len(lens)} 个镜头——一镜到底在放大所有弱点'
                           f'（H3 一镜撑不住 3 秒表演，超过 5s 另有红线）')
        elif len(lens) > OFFICIAL_MAX_SHOTS:
            yellows.append(f'单段 {len(lens)} 镜超过官方 2–3 镜口径——例外四条件：每镜状态/意图真变、'
                           f'≤5 镜、机位全不同、首跑人眼巡检机位（E 版五镜实证可行，第164轮）')

    long_ratio = sum(1 for d in lens if d > YELLOW_LEN) / len(lens)
    if long_ratio > LONG_RATIO_MAX:
        yellows.append(f'>3s 镜头占 {long_ratio*100:.0f}%（配额 ≤{LONG_RATIO_MAX*100:.0f}%）')

    return {'path': path, 'reds': reds, 'yellows': yellows,
            'lens': lens, 'total': total, 'exempt': exempt,
            'med': med, 'asl': asl}


_ST_GOOD = """```text
duration: 10

detailed_description:
[Shot 1] (0.0-1.25s) A medium shot from a low angle, 40mm lens, static.
[Shot 2] (1.25-2.5s) A close-up from eye level, 50mm lens, static.
[Shot 3] (2.5-3.75s) A wide shot from a high angle, 24mm lens, static.
[Shot 4] (3.75-5.0s) A medium shot from a low angle, 40mm lens, static.
[Shot 5] (5.0-6.25s) A close-up from eye level, 50mm lens, static.
[Shot 6] (6.25-7.5s) A wide shot from a high angle, 24mm lens, static.
[Shot 7] (7.5-8.75s) A medium shot from a low angle, 40mm lens, static.
[Shot 8] (8.75-10.0s) A close-up from eye level, 50mm lens, static.

overall_soundscape: room tone.
```
"""


def _selftest():
    """自检：长镜/结构性超长/解析不到 必红，8 个 1.25s 短镜必绿。

    2026-11-12 新增，并守住本轮修的 BUG：
    main 原来只 print RESULT 却不 sys.exit → 有红退出码仍为 0。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="rhythm_st_")
    ok = fail = 0
    n = [0]

    def run(text=None, path=None):
        if path is None:
            n[0] += 1
            path = os.path.join(tmp, "c%02d.md" % n[0])
            open(path, "w", encoding="utf-8").write(text)
        r = subprocess.run([sys.executable, here, path], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "")

    def case(name, text, want_red, must=(), want_rc=None):
        nonlocal ok, fail
        rc, out = run(text)
        m = re.search(r"RESULT_RED=(\d+)", out)
        reds = int(m.group(1)) if m else -1
        hit = [c for c in must if c in out]
        good = (reds == 0 if want_red == 0 else reds >= want_red) and len(hit) == len(must)
        if want_rc is not None:
            good = good and rc == want_rc
        if good:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  rc=%s reds=%s 命中=%s" % (name, rc, reds, hit))

    try:
        case("A 8 镜 ×1.25s → 0 红", _ST_GOOD, 0)

        one_long = ("```text\nduration: 10\n\ndetailed_description:\n"
                    "[Shot 1] (0.0-6.0s) A long take.\n"
                    "[Shot 2] (6.0-7.0s) A cut.\n[Shot 3] (7.0-8.0s) A cut.\n"
                    "[Shot 4] (8.0-9.0s) A cut.\n[Shot 5] (9.0-10.0s) A cut.\n```\n")
        case("B 单镜 6s → 超红线", one_long, 1, ("红线",))

        mid = ("```text\nduration: 10\n\ndetailed_description:\n"
               "[Shot 1] (0.0-3.3s) A.\n[Shot 2] (3.3-6.6s) B.\n[Shot 3] (6.6-10.0s) C.\n```\n")
        # 2026-11-21 第165轮：3 镜段是官方合法格式，中位 3.3s 降黄灯注记，不再红
        case("C 3 镜段中位 3.3s → 黄灯注记不拦（官方合法格式）", mid, 0, ("官方合法格式",))

        # 2026-11-21 第165轮新增（双向验两翼）：
        # G 正翼：5 镜中位 2.0s（E 版形态）→ 0 红 + 口径黄灯
        five = ("```text\nduration: 10\n\ndetailed_description:\n"
                "[Shot 1] (0.0-2.2s) A.\n[Shot 2] (2.2-4.2s) B.\n[Shot 3] (4.2-6.0s) C.\n"
                "[Shot 4] (6.0-7.8s) D.\n[Shot 5] (7.8-10.0s) E.\n```\n")
        case("G 单段 5 镜中位 2.0s → 0 红 + 官方口径黄灯", five, 0, ("官方 2–3 镜口径",))
        # H 反翼：≥4 镜仍中位超长 → 红保留（结构性问题判据不因分层而失守）
        four_long = ("```text\nduration: 12\n\ndetailed_description:\n"
                     "[Shot 1] (0.0-4.0s) A.\n[Shot 2] (4.0-8.0s) B.\n"
                     "[Shot 3] (8.0-10.0s) C.\n[Shot 4] (10.0-12.0s) D.\n```\n")
        case("H ≥4 镜仍中位超长 → 红保留（双向验）", four_long, 1, ("结构性超长",))

        case("D 无 [Shot N] → 解析不到必红",
             "```text\nduration: 10\n\ndetailed_description:\n这里没有分镜标记。\n```\n",
             1, ("没解析到",))

        # E 退出码契约：有红必须 rc=1（本轮修的 BUG：旧版恒 0）
        case("E 有红 → 退出码 1（不是恒 0）", one_long, 1, want_rc=1)
        case("F 全绿 → 退出码 0", _ST_GOOD, 0, want_rc=0)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    a = ap.parse_args()
    tr = ty = 0
    for p in a.files:
        if not os.path.isfile(p):
            print('=' * 62)
            print('  🔴 文件不存在：%s（未校验，按红处理）' % p)
            tr += 1
            continue
        r = audit(p)
        print('=' * 62)
        print(f'节奏预算检查: {r["path"]}')
        print('-' * 62)
        if r['lens']:
            print(f'  镜头 {len(r["lens"])} · 中位 {r["med"]:.2f}s · ASL {r["asl"]:.2f}s'
                  f'（基准 中位 {BENCH_MEDIAN}s / ASL {BENCH_ASL}s）')
            print(f'  时长序列: ' + ' '.join(f'{d:g}' for d in r['lens']))
        for x in r['reds']:
            print(f'  🔴 {x}')
        for x in r['yellows']:
            print(f'  🟡 {x}')
        if not r['reds'] and not r['yellows']:
            print('  ✅ 节奏在预算内')
        print(f'红灯 {len(r["reds"])} · 黄灯 {len(r["yellows"])}')
        tr += len(r['reds'])
        ty += len(r['yellows'])
    print(f'\nRESULT_RED={tr} RESULT_YELLOW={ty}')
    # 2026-11-12 修 BUG：旧版只打印不含退出码，有红也 return 0 →
    # 上游 `&&` 链与 exitcode 判据全部放行。与「RESULT 行 + 退出码」双轨契约对齐。
    return 1 if tr else 0


if __name__ == '__main__':
    sys.exit(main())
