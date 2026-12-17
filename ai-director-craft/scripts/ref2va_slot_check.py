#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ref2va_slot_check.py — H3 Ref2VA 参考图槽位 / 角色编号一致性校验（待启动④）

问题（实测踩过）：SEG01 里沈知微=<Subject 1>(S1)、陈苗=<Subject 4>(S4)，但校验器
validate_prompt.py 要求「(Sx) 按首现顺序编号，从 S1 起递增；未发声角色不给 ID」。
本段首现序是 [S1, S4]，跳号 → H7 FAIL，生成前就被卡。根因是参考图槽位号（项目级
占 4）被直接当成了段内说话编号。

本脚本只读审计单个 H3 SEG .md（抽取 ```text 代码块），检查：
  1. 未定义角色：正文引用的 <Subject N> 必须在 subject_definitions 里定义
  2. 首现顺序：(Sx) 说话编号按正文出现顺序必须是 S1, S2, S3... 连续（H7 类）
     ⚠️ 口径冲突（2026-11-11 收编）：本条是「段内临时说话编号」口径；项目若声明
        `# 槽位口径: 全片固定 <Subject N> / (SN)，不按段重编`（《凤血重燃》E01 即此口径，
        旧整合 H3 包里 Lu Zhao=(S1) / Lu Ying=(S3) / Yuwen Yuan=(S4) / A Wan=(S6)），
        则 (Sx) 是**跨段资产 ID**，不按段内首现重编，H7 不适用 → 打印黄灯 SKIP。
        同名不等于同物：两种口径层级不同，不是判据重复，也不能互相覆盖。
        SKIP 时仍强检「每个 (Sx) 都有对应 <Subject x> 定义」，未定义照样红。
  3. 槽位/编号配对：<Subject N> (Sx) 出现时 N 应等于 x

修复方向（不自动改，只报）：把段内第二个出场角色从 <Subject 4>/S4 改为 <Subject 2>/S2
（单段内顺序编号即可，不影响 Ref2VA 参考图——前提是生成时把对应参考图喂到槽位 2）。

用法：
  python ref2va_slot_check.py <SEG文件.md> [<SEG文件.md> ...]
退出码：0=通过  1=有红旗（未定义 / 跳号）
"""
import sys, os, re, argparse


def _extract_text_block(md):
    m = re.search(r"```text\s*(.*?)```", md, re.S)
    return m.group(1).strip() if m else None


def _defs(block):
    """subject_definitions 里的 <Subject N> is ... → {N: name}"""
    d = {}
    for mm in re.finditer(r"<Subject\s+(\d+)\>\s+is\s+([^\n]+)", block):
        d[int(mm.group(1))] = mm.group(2).strip()
    return d


def audit_one(path):
    if not os.path.exists(path):
        return {'path': path, 'error': '文件不存在', 'red': [], 'yellow': []}
    md = open(path, 'r', encoding='utf-8', errors='replace').read()
    block = _extract_text_block(md)
    if block is None:
        return {'path': path, 'error': '未找到 ```text 代码块（非单段六段式稿）', 'red': [], 'yellow': []}

    defs = _defs(block)
    reds, yellows = [], []

    # 1) 未定义角色：正文所有 <Subject N> 引用
    referenced = set(int(x) for x in re.findall(r"<Subject\s+(\d+)\>", block))
    for n in sorted(referenced):
        if n not in defs:
            reds.append('正文引用 <Subject %d> 但 subject_definitions 未定义（红旗）' % n)

    # 2) 首现顺序：(Sx) 说话编号按出现顺序去重（统一成 S 前缀再比，避免格式不一致误报）
    tags = re.findall(r"\(S(\d+)\)", block)
    seen = []
    for t in tags:
        if t not in seen:
            seen.append(t)
    seen_s = ['S' + t for t in seen]
    expected = ['S%d' % i for i in range(1, len(seen_s) + 1)]
    fixed_global = bool(re.search(r"槽位口径\s*[:：]\s*全片固定", md))
    if fixed_global:
        # 收编：全片固定槽位口径下，段内首现顺序不适用；但「语者必须有定义」是真不变量。
        yellows.append('H7 SKIP(口径不适用)：本稿声明全片固定 <Subject N> / (SN)；'
                       '首现序列 [%s] 是跨段资产 ID，不按段内 S1,S2… 重编'
                       '（check_h3.py 上游 H7 同源豁免）' % ', '.join(seen_s))
        orphan = sorted(set(int(x) for x in tags) - set(defs))
        if orphan:
            reds.append('全片固定口径下 (Sx) 无对应 subject_definitions 定义：%s'
                        % ', '.join('S%d' % n for n in orphan))
    elif seen_s and seen_s != expected:
        reds.append('(Sx) 首现顺序 = [%s]，应为 [%s]（H7 类：必须从 S1 起连续递增）'
                    % (', '.join(seen_s), ', '.join(expected)))

    # 3) 槽位/编号配对：<Subject N> (Sx)
    for mm in re.finditer(r"<Subject\s+(\d+)\>\s*\(S(\d+)\)", block):
        n, x = int(mm.group(1)), int(mm.group(2))
        if n != x:
            yellows.append('<Subject %d> (S%d) 槽位号与说话编号不一致（建议统一）' % (n, x))

    return {'path': path, 'error': None, 'red': reds, 'yellow': yellows,
            'ndefs': len(defs), 'nref': len(referenced)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    args = ap.parse_args()
    total_red = 0
    total_yellow = 0
    for p in args.files:
        r = audit_one(p)
        print('=== Ref2VA 槽位校验: %s ===' % p)
        if r['error']:
            # 2026-11-12 修 BUG：原为 `print(...); continue`，red 不增 → 文件不存在
            # 或没有 ```text 块时照样 RESULT_RED=0 / 退出码 0，等于「校验不了的稿子算通过」。
            # 改为 fail-closed：读不到 / 解析不了 = 没校验 = 必须计红。
            print('  🔴 %s（未完成校验，按红处理）' % r['error'])
            total_red += 1
            continue
        for x in r['red']:
            print('  🔴 %s' % x); total_red += 1
        for y in r['yellow']:
            print('  🟡 %s' % y); total_yellow += 1
        if not r['red'] and not r['yellow']:
            print('  ✅ 通过：角色已定义 / 编号连续 / 槽位配对一致')
    print()
    print('RESULT_RED=%d RESULT_YELLOW=%d' % (total_red, total_yellow))
    sys.exit(1 if total_red else 0)


_ST_GOOD = """```text
subject_definitions:
<Subject 1> is Lu Zhao, a young woman in a vermilion robe.
<Subject 2> is Yuwen Yuan, a man in a black robe.

summary: Two people test each other.

retention_analysis: Keep the same faces.

detailed_description:
[Shot 1] <Subject 1> (S1) lifts her right hand to the silk. <Subject 2> (S2) watches her face.
```
"""


def _selftest():
    """自检：合规稿必绿 + 未定义/跳号/读不到 逐条命中。

    2026-11-12 新增，并守住本轮修的 BUG：文件不存在 / 无 ```text 块时
    必须计红（旧版只打印 ✗ 就 continue，退出码 0 = 校验不了的稿子算通过）。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="ref2va_st_")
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

    def case(name, text, want_red, codes=(), path=None):
        nonlocal ok, fail
        rc, out = run(text, path)
        m = re.search(r"RESULT_RED=(\d+)", out)
        reds = int(m.group(1)) if m else -1
        hit = [c for c in codes if c in out]
        good = (reds == 0 if want_red == 0 else reds >= want_red) and len(hit) == len(codes)
        if good:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  rc=%s reds=%s 命中=%s" % (name, rc, reds, hit))

    try:
        case("A 合规稿（2 角色连续编号）→ 0 红", _ST_GOOD, 0)

        case("B 引用未定义 <Subject 3> → 红",
             _ST_GOOD.replace("<Subject 2> (S2) watches her face.",
                              "<Subject 2> (S2) watches her face, <Subject 3> waits outside."),
             1, ("未定义",))

        case("C 编号跳号 (S1)→(S3) → 红",
             _ST_GOOD.replace("(S2) watches", "(S3) watches"), 1, ("首现顺序",))

        # D fail-closed：文件不存在必须计红（本轮修的 BUG）
        case("D 文件不存在 → 计红不静默放行", None, 1, ("未完成校验",),
             path=os.path.join(tmp, "nope.md"))

        case("E 无 ```text 块 → 计红", "这不是单段六段式稿，只是普通文字。\n", 1, ("未完成校验",))

        # F 全片固定口径：首现顺序不适用，但未定义的 (Sx) 仍是红
        fixed = ("# 槽位口径: 全片固定 <Subject N> / (SN)\n\n```text\n"
                 "subject_definitions:\n<Subject 1> is Lu Zhao.\n\n"
                 "summary: x\n\ndetailed_description:\n"
                 "[Shot 1] <Subject 1> (S1) lifts a hand. (S9) answers.\n```\n")
        case("F 全片固定口径 + (S9) 无定义 → 红", fixed, 1, ("无对应",))

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    if '--selftest' in sys.argv[1:]:
        sys.exit(_selftest())
    main()
