#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
h3_content_check.py —— H3 内容机检统一入口（收敛方案·簇1）

把原本分散的 5 个 H3 detailed_description 机检聚合成一个入口，
解决「ai-director-craft 27 脚本碎片化」里最大的重叠簇：

  - 镜头机检.py       （分镜镜头核查，镜头语言.md）
  - 表演形机检.py     （八拍/形/情绪动作）
  - 内容密度机检.py   （画面内容/动作/镜头密度）
  - 物理指涉机检.py   （可实现性门禁）
  - 节奏预算检查.py   （镜头长度必崩区）

用法：python h3_content_check.py <H3稿...>
退出码：0=通过  1=有红灯（任一子项红即拦）
输出末行：RESULT_RED=N RESULT_YELLOW=M
"""
import os, sys, re, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
# 硬门禁：红即拦
SUBS = ["镜头机检.py", "表演形机检.py", "内容密度机检.py",
        "物理指涉机检.py", "节奏预算检查.py"]


def parse(out, rc):
    m = re.search(r"RESULT_RED=(\d+)", out)
    red = int(m.group(1)) if m else None
    m = re.search(r"RESULT_YELLOW=(\d+)", out)
    yellow = int(m.group(1)) if m else None
    if red is not None or yellow is not None:
        return red or 0, yellow or 0
    red = yellow = 0
    m = re.search(r"红\(必须修\)[:：]\s*(\d+)", out)
    if m:
        red = int(m.group(1))
    m = re.search(r"FAIL[ =:]+(\d+)", out)
    if m:
        red = max(red, int(m.group(1)))
    m = re.search(r"黄\(建议修\)[:：]\s*(\d+)", out)
    if m:
        yellow = int(m.group(1))
    m = re.search(r"WARN[ =:]+(\d+)", out)
    if m:
        yellow = max(yellow, int(m.group(1)))
    if red == 0 and yellow == 0:
        if rc != 0 or re.search(r"\bFAIL\b", out):
            reds = len(re.findall(r"\[红\]|🔴|红\(必须修\)", out))
            fails = len(re.findall(r"\bFAIL\b", out))
            if fails or reds:
                red = max(1, fails + reds)
            elif re.search(r"\[黄\]|🟡|WARN|预警|建议修|建议换|建议压|建议补", out):
                yellow = 1
            elif rc != 0:
                red = 1
    return red, yellow


def main():
    files = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not files:
        print("用法: python h3_content_check.py <H3稿...>")
        return 2
    tot_red = tot_yel = 0
    for f in files:
        print("=" * 62)
        print("H3 内容机检: %s" % f)
        print("-" * 62)
        for sub in SUBS:
            path = os.path.join(HERE, sub)
            if not os.path.isfile(path):
                print("  ⚠ 缺失子机检: %s" % sub)
                tot_red += 1
                continue
            try:
                r = subprocess.run([sys.executable, path, f],
                                   capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
            except Exception as e:  # noqa
                print("  ✗ %s 执行异常: %s" % (sub, e))
                tot_red += 1
                continue
            out = (r.stdout or "") + "\n" + (r.stderr or "")
            red, yel = parse(out, r.returncode)
            for line in out.splitlines():
                s = line.strip()
                if s and ("🔴" in s or "🟡" in s or "红" in s or "黄" in s
                          or "✅" in s or "通过" in s) and len(s) < 120:
                    print("  [%s] %s" % (sub.replace(".py", ""), s))
            tot_red += red
            tot_yel += yel
            print("  —— %s: 红=%d 黄=%d" % (sub, red, yel))
    print("=" * 62)
    print("H3 内容机检汇总: 红=%d 黄=%d" % (tot_red, tot_yel))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (tot_red, tot_yel))
    if tot_red > 0:
        print("🛑 存在红灯，拦截（进下一阶段前修复）")
    else:
        print("✅ 内容机检通过" if tot_yel == 0 else "⚠ 有黄灯，建议复核")
    return 1 if tot_red > 0 else 0


def _selftest():
    """自检：聚合解析必须真读到子项红数；子机检缺失必须计红拦截。

    2026-11-12 新增。调度器类脚本的风险不是判错，是**把上游红灯吞掉**
    （parse 返回 None 当 0）或**子脚本缺失静默跳过**——这两条都单独验。
    """
    import contextlib
    import importlib.util
    import io as _io
    import shutil
    import tempfile

    here = os.path.abspath(__file__)
    ok = fail = 0

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  %s" % (name, detail))

    # ---- 1) parse 单元：红数不许被吞 ----
    case("A parse RESULT_RED=3 → 3", parse("RESULT_RED=3 RESULT_YELLOW=2", 0) == (3, 2))
    case("B parse 中文「红(必须修): 5」→ 5", parse("红(必须修): 5\n黄: 1", 0)[0] == 5)
    case("C parse 只有 FAIL=2 → 抬头到红", parse("FAIL=2", 1)[0] == 2)
    case("D parse 空输出 → (0,0) 且不崩", parse("", 0) == (0, 0))

    # ---- 2) 子机检缺失 → fail-closed 计红 ----
    tmp = tempfile.mkdtemp(prefix="h3cc_st_")
    try:
        good = os.path.join(tmp, "x.md")
        _io.open(good, "w", encoding="utf-8").write("subject_definitions:\n<Subject 1> a woman\n")
        spec = importlib.util.spec_from_file_location("h3cc", here)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        old_subs, old_argv = mod.SUBS, sys.argv
        mod.SUBS = ["绝对不存在的子机检.py"]
        sys.argv = ["h3_content_check.py", good]
        buf = _io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = mod.main()
        finally:
            mod.SUBS, sys.argv = old_subs, old_argv
        out = buf.getvalue()
        case("E 子机检缺失 → 计红并拦截（不静默跳过）",
             rc == 1 and "缺失子机检" in out, "rc=%s" % rc)
        case("E2 缺失时 RESULT_RED ≥1", re.search(r"RESULT_RED=[1-9]", out) is not None, "")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # ---- 3) 坏稿端到端：必须拦住 ----
    tmp2 = tempfile.mkdtemp(prefix="h3cc_st2_")
    try:
        bad = os.path.join(tmp2, "bad.md")
        _io.open(bad, "w", encoding="utf-8").write("这不是六段式稿子。\n")
        old_argv = sys.argv
        sys.argv = ["h3_content_check.py", bad]
        buf = _io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = mod.main()
        finally:
            sys.argv = old_argv
        out = buf.getvalue()
        case("F 坏稿 → rc=1 且汇总红 >0", rc == 1 and re.search(r"RESULT_RED=[1-9]", out) is not None,
             "rc=%s" % rc)
    finally:
        shutil.rmtree(tmp2, ignore_errors=True)

    print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(_selftest())
    sys.exit(main())
