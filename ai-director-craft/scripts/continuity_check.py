#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
continuity_check.py —— 跨段连续性机检统一入口（收敛方案·簇2）

聚合原本分散的 2 个连续性机检：

  - 段缝比对.py     （上一段末镜与本段首镜的承接是否成立）
  - 连贯性机检.py   （跨段一致性·四锚法 C1–C7）

用法：python continuity_check.py <SEG稿...>   （多段一起传，跨段才生效）
退出码：0=通过  1=有红灯
输出末行：RESULT_RED=N RESULT_YELLOW=M
"""
import os, sys, re, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SUBS = ["段缝比对.py", "连贯性机检.py"]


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
    files = [a for a in sys.argv[1:] if a and not a.startswith("-")]
    if not files:
        print("用法: python continuity_check.py <SEG稿...>")
        return 2
    tot_red = tot_yel = 0
    print("=" * 62)
    print("跨段连续性机检: %d 个文件" % len(files))
    print("-" * 62)
    for sub in SUBS:
        path = os.path.join(HERE, sub)
        if not os.path.isfile(path):
            print("  ⚠ 缺失子机检: %s" % sub)
            tot_red += 1
            continue
        try:
            r = subprocess.run([sys.executable, path] + files,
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
    print("跨段连续性机检汇总: 红=%d 黄=%d" % (tot_red, tot_yel))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (tot_red, tot_yel))
    if tot_red > 0:
        print("🛑 存在红灯，拦截")
    else:
        print("✅ 连续性机检通过" if tot_yel == 0 else "⚠ 有黄灯，建议复核")
    return 1 if tot_red > 0 else 0


def _selftest():
    """自检：聚合解析不许吞红（含「输出为空但退出码≠0」的兜底）。

    2026-11-12 新增。本脚本的 parse 有三层兜底（RESULT 行 / 中文红黄 / rc），
    最容易坏的是最后一层：子脚本崩了、stdout 空、rc=1 时若不抬红，整段放行。
    """
    import contextlib
    import importlib.util
    import io as _io
    import shutil
    import tempfile
    import types

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="cont_st_")
    ok = fail = 0

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  %s" % (name, detail))

    # ---- parse 单元 ----
    case("A RESULT_RED=2 → 2", parse("RESULT_RED=2 RESULT_YELLOW=1", 0) == (2, 1))
    case("B 中文「红(必须修): 3」→ 3", parse("红(必须修): 3\n黄(建议修): 2", 0) == (3, 2))
    case("C 只有 WARN=4 → 黄 4", parse("WARN=4", 0)[1] == 4)
    case("D 输出为空但 rc=1 → 红 ≥1（不许吞）", parse("", 1)[0] >= 1, "得到 %s" % (parse("", 1),))
    case("E 输出为空 rc=0 → 0 红", parse("", 0) == (0, 0))

    spec = importlib.util.spec_from_file_location("cont", here)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    class FakeR:
        def __init__(self, red):
            self.returncode = 1 if red else 0
            self.stdout = "RESULT_RED=%d RESULT_YELLOW=0" % red
            self.stderr = ""

    def run_mod(subs, fake_red):
        p = os.path.join(tmp, "s%02d.md" % (len(os.listdir(tmp)) + 1))
        _io.open(p, "w", encoding="utf-8").write("[Shot 1] x\n")
        old_subs, old_argv, old_sp = mod.SUBS, sys.argv, mod.subprocess
        mod.SUBS, sys.argv = list(subs), ["continuity_check.py", p]
        mod.subprocess = types.SimpleNamespace(run=lambda *a, **k: FakeR(fake_red))
        buf = _io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = mod.main()
        finally:
            mod.SUBS, sys.argv, mod.subprocess = old_subs, old_argv, old_sp
        return rc, buf.getvalue()

    try:
        rc, out = run_mod(["段缝比对.py"], 2)
        case("F 子机检红 2 → 拦停 rc=1", rc == 1 and re.search(r"RESULT_RED=2\b", out) is not None,
             "rc=%s" % rc)

        rc, out = run_mod(["段缝比对.py"], 0)
        case("G 子机检全绿 → rc=0", rc == 0 and re.search(r"RESULT_RED=0\b", out) is not None,
             "rc=%s" % rc)

        rc, out = run_mod(["绝对不存在的子机检.py"], 0)
        case("H 子机检缺失 → 计红拦截", rc == 1 and "缺失子机检" in out, "rc=%s" % rc)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(_selftest())
    sys.exit(main())
