#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
生成结果登记.py —— 把每次出片变成可统计的数据

为什么要它：机检全绿不等于出片可用。唯一可信的指标是「一次过片率」，
而这个指标只能靠登记每次真实生成的结果算出来。不登记＝永远靠印象。

用法：
  登记一条（出片后立刻记，别攒）：
    python 生成结果登记.py add --seg 03_晾衣服_H3六段式_v3.md ^
        --video "B:\\ComfyUI\\...\\YZ_H3__00006-audio.mp4" ^
        --verdict fail --codes C7,C9,C8,C10 --note "水像胶水；中间动作被吞"

  看统计：
    python 生成结果登记.py stats

  verdict：pass（一条过）/ partial（要重跑但有可用部分）/ fail（不可用）
  建议 codes 用机检的编号（C7 撞词 / C8 亚像素 / C9 液体流态 / C10 道具未建立 /
  C11 机位矛盾 / N1 状态突变无触发 / N2 台词缺语者 / X 其他）
"""
import sys, os, csv, argparse, datetime
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(os.path.dirname(HERE), 'references', '生成结果登记表.csv')
# 2026-11-12：仅供 --selftest 注入临时表，避免自检往真表里写脏数据（默认值不变）。
if os.environ.get('RESULT_CSV'):
    CSV_PATH = os.environ['RESULT_CSV']
FIELDS = ['date', 'prompt_ver', 'seg_file', 'video', 'verdict', 'codes', 'note']


def load():
    if not os.path.exists(CSV_PATH):
        return []
    with open(CSV_PATH, 'r', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def save(rows):
    os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)
    with open(CSV_PATH, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in FIELDS})


def ver_of(name):
    import re
    m = re.search(r'v(\d+)', os.path.basename(name), re.I)
    return f'v{m.group(1)}' if m else 'v1'


def cmd_add(a):
    rows = load()
    rows.append({
        'date': a.date or datetime.date.today().isoformat(),
        'prompt_ver': a.ver or ver_of(a.seg),
        'seg_file': os.path.basename(a.seg),
        'video': a.video,
        'verdict': a.verdict,
        'codes': ','.join(c.strip().upper() for c in (a.codes or '').split(',') if c.strip()),
        'note': a.note or '',
    })
    save(rows)
    print(f'已登记：{os.path.basename(a.seg)} → {a.verdict}（累计 {len(rows)} 条）')


def cmd_stats(_a):
    rows = load()
    if not rows:
        print('还没有登记。出片后先 add 一条。')
        return
    n = len(rows)
    c = Counter(r['verdict'] or 'unknown' for r in rows)
    once = c['pass']
    print('=' * 58)
    print(f'生成结果统计 · 共 {n} 次')
    print('-' * 58)
    print(f'  一次过片率：{once}/{n} = {once / n * 100:.0f}%')
    print(f'  部分可用：{c["partial"]}    不可用：{c["fail"]}')
    print('-' * 58)
    code = Counter()
    for r in rows:
        for x in (r.get('codes') or '').split(','):
            if x.strip():
                code[x.strip()] += 1
    if code:
        print('  缺陷频次（降序，越高越该优先堵）：')
        for k, v in code.most_common():
            bar = '█' * max(1, round(v / n * 20))
            print(f'    {k:<4} {v:>3} 次  {bar}')
    print('-' * 58)
    byver = Counter(r.get('prompt_ver') or '?' for r in rows)
    if byver:
        print('  按稿本：' + '  '.join(f'{k}:{v}' for k, v in sorted(byver.items())))
    print('=' * 58)


def _selftest():
    """
    本脚本是**登记器不是门禁**（不产出红黄），自检验的是「数据不丢不乱」：
      A 空表 stats 不崩、给的是人话提示
      B add 一条 → 表里恰好 1 行，字段名与 FIELDS 完全一致（列序错会让历史表错位）
      C codes 大小写/空格归一（` c7 , c9 ` → `C7,C9`）
      D ver_of 从文件名取版本，取不到回落 v1
      E 一次过片率算术正确（1 pass / 3 次 = 33%）
      F 自检不碰真表（跑前跑后真表 md5 一致）
    """
    import hashlib
    import tempfile

    ok = fail = 0

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  " + name)
        else:
            fail += 1
            print("  FAIL  " + name + ("   ← " + detail if detail else ""))

    def md5(p):
        if not os.path.exists(p):
            return "absent"
        with open(p, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()

    real = os.path.join(os.path.dirname(HERE), 'references', '生成结果登记表.csv')
    real_before = md5(real)

    td = tempfile.mkdtemp(prefix="reg_")
    global CSV_PATH
    CSV_PATH = os.path.join(td, "t.csv")

    # A 空表：stats 只给提示，不 ZeroDivisionError
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        cmd_stats(None)
    case("A 空表 stats → 不崩且有提示", "还没有登记" in buf.getvalue(), buf.getvalue()[:80])

    # B 一条 add：列序必须与 FIELDS 逐字一致
    class _A:
        seg = "03_晾衣服_H3六段式_v3.md"
        video = "x.mp4"
        verdict = "fail"
        codes = " c7 , c9 ,, c8 "
        note = "水像胶水"
        ver = ""
        date = "2026-11-12"
    with redirect_stdout(io.StringIO()):
        cmd_add(_A())
    rows = load()
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        head = next(csv.reader(f))
    case("B add → 1 行且列序=FIELDS", len(rows) == 1 and head == FIELDS,
         "行数=%d 列=%s" % (len(rows), head))

    # C codes 归一
    case("C codes 归一（小写/空格/空项）", rows[0]['codes'] == "C7,C9,C8", rows[0]['codes'])

    # D 版本号推断
    case("D ver_of 取文件名版本 / 回落 v1",
         ver_of("03_晾衣服_H3六段式_v3.md") == "v3" and ver_of("没版本.md") == "v1",
         "%s / %s" % (ver_of("03_晾衣服_H3六段式_v3.md"), ver_of("没版本.md")))

    # E 过片率算术
    for v in ("pass", "fail"):
        class _B(_A):
            verdict = v
        with redirect_stdout(io.StringIO()):
            cmd_add(_B())
    buf = io.StringIO()
    with redirect_stdout(buf):
        cmd_stats(None)
    case("E 一次过片率 1/3 = 33%", "33%" in buf.getvalue() and "共 3 次" in buf.getvalue(),
         buf.getvalue()[:200])

    # F 真表未被写
    case("F 自检不污染真表", md5(real) == real_before,
         "%s → %s" % (real_before, md5(real)))

    print()
    if fail:
        print("SELFTEST %d/%d PASS  %d FAIL" % (ok, ok + fail, fail))
        return 1
    print("SELFTEST %d/%d PASS" % (ok, ok))
    return 0


def main():
    if '--selftest' in sys.argv[1:]:
        return _selftest()
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('add', help='登记一条生成结果')
    p.add_argument('--seg', required=True)
    p.add_argument('--video', default='')
    p.add_argument('--verdict', required=True, choices=['pass', 'partial', 'fail'])
    p.add_argument('--codes', default='')
    p.add_argument('--note', default='')
    p.add_argument('--ver', default='')
    p.add_argument('--date', default='')
    p.set_defaults(func=cmd_add)

    q = sub.add_parser('stats', help='看统计')
    q.set_defaults(func=cmd_stats)

    a = ap.parse_args()
    a.func(a)


if __name__ == '__main__':
    sys.exit(main())   # 2026-11-12：改 sys.exit(main()) 让 --selftest 返回码可传出
