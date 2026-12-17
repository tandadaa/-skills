#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
script_check.py —— 剧本层机检统一入口（收敛方案·簇3）

聚合原本分散在剧本层的 4 个机检：

  - check_script.py    （剧本体检自动扫描器 v3，结构/语病/节奏综合）
  - 钩子机检.py        （每集钩子必须≥L3）
  - 爆款率机检.py      （好看量化；软指标，仅记黄不拦，供人工参考）
  - 分镜可拍机检.py    （分镜剧本层「这句话能不能拍」D1~D8；2026-11-08 接）
  - 脚本行级机检.py    （剧本层「写法层」X1~X6：认知起点/场景标/括号/独白/落地性；2026-11-08 接）

用法：python script_check.py <剧本稿...>
退出码：0=通过  1=有红灯（爆款率不计入红）
输出末行：RESULT_RED=N RESULT_YELLOW=M
"""
import os, sys, re, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SUBS = ["check_script.py", "钩子机检.py", "爆款率机检.py", "分镜可拍机检.py",
        "脚本行级机检.py"]
SOFT_SUBS = {"爆款率机检.py"}  # 软指标：只记黄，不拦停
# 只吃「分镜剧本」体例的子机检（2026-11-08）：分镜可拍机检判的是
# 「### Sxx 段头 + # 语者: 行」这套体例里的可拍摄性。喂 factory 单集剧本
# 会固定报 D0「解析到 0 段」—— 那是体例不匹配，不是稿子的错。
SHOTLIST_ONLY_SUBS = {"分镜可拍机检.py"}
# 只吃「factory 单集剧本」体例的子机检（2026-11-08）：脚本行级机检判的是
# 「[场景]：内景·地点·夜」这套体例里的写法层。喂分镜剧本会固定报
# 「体例不匹配」并退 2 —— 那是体例不匹配，不是稿子的错。
SCRIPT_ONLY_SUBS = {"脚本行级机检.py"}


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
        print("用法: python script_check.py <剧本稿...>")
        return 2
    tot_red = tot_yel = 0
    for f in files:
        print("=" * 62)
        print("剧本层机检: %s" % f)
        print("-" * 62)
        # ★ 输入类型分流（2026-11-07）：钩子机检.py 吃的是【分集大纲】
        # （`### EP01 — 标题` 起块 + 块内 `【钩子】L4 …`），而本脚本吃的是
        # 【单集剧本】。两者不兼容时钩子机检固定报 H1「解析不到任何集」红——
        # 实测 short-drama-factory 自己的官方样例 examples/ep01-longwang-demo.md
        # （validate_episode PASSED）在这里被拦，等于 stage 1 无路可走。
        # 故：稿内没有分集大纲块时跳过钩子机检并明说（不静默），
        # 分集大纲另跑 `钩子机检.py <大纲文件>`。
        try:
            _txt = open(f, encoding="utf-8", errors="ignore").read()
        except Exception:
            _txt = ""
        # 判据只认「分集大纲块头」`### EP01 — 标题`。不能只凭 `【钩子】` 三个字：
        # 单集剧本/分镜稿的断章行会写 `` `# 断章:` 【钩子】L4 … ``（实测《墨未干》L147），
        # 那是本集断章，不是分集大纲，误判成大纲就会把单集稿送进钩子机检、固定报红。
        has_outline = bool(re.search(r"^\s*###\s*EP\s*\d+", _txt, re.M))
        # 分镜剧本体例指纹：`### Sxx · 时间码` 段头（行首）+ `# 语者:` 行
        has_shotlist = bool(re.search(r"^\s*#{2,4}\s*S\d+\s*[·・\-—.]", _txt, re.M)) and \
            bool(re.search(r"^\s*`?#\s*语者", _txt, re.M))
        # factory 单集剧本体例指纹：`[场景]：内景·地点·夜` 场景行
        has_script = bool(re.search(r"^\s*[【\[]\s*场景\s*[】\]]\s*[:：]", _txt, re.M))
        for sub in SUBS:
            if sub == "钩子机检.py" and not has_outline:
                print("  ⏭️  钩子机检.py  单集剧本跳过（本稿无分集大纲块）"
                      "→ 分集大纲另跑 `钩子机检.py <大纲.md>`")
                continue
            if sub in SHOTLIST_ONLY_SUBS and not has_shotlist:
                print("  ⏭️  %s  分镜剧本体例跳过（本稿无 `### Sxx` 段头 + `# 语者:` 行）"
                      % sub.replace(".py", ""))
                continue
            if sub in SCRIPT_ONLY_SUBS and not has_script:
                print("  ⏭️  %s  单集剧本体例跳过（本稿无 `[场景]：…` 场景行）"
                      % sub.replace(".py", ""))
                continue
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
            soft = sub in SOFT_SUBS
            for line in out.splitlines():
                s = line.strip()
                if s and ("🔴" in s or "🟡" in s or "红" in s or "黄" in s
                          or "✅" in s or "通过" in s) and len(s) < 120:
                    print("  [%s] %s" % (sub.replace(".py", ""), s))
            if soft:
                tot_yel += yel  # 软指标只记黄
                print("  —— %s(软): 红=%d 黄=%d [不拦停]" % (sub, red, yel))
            else:
                tot_red += red
                tot_yel += yel
                print("  —— %s: 红=%d 黄=%d" % (sub, red, yel))
    print("=" * 62)
    print("剧本层机检汇总: 红=%d 黄=%d" % (tot_red, tot_yel))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (tot_red, tot_yel))
    if tot_red > 0:
        print("🛑 存在红灯，拦截")
    else:
        print("✅ 剧本层机检通过" if tot_yel == 0 else "⚠ 有黄灯（含爆款率建议），建议复核")
    return 1 if tot_red > 0 else 0


def _selftest():
    """自检：软指标不拦停 / 硬门禁必拦 / 体例分流不误报 / 缺子机检计红。

    2026-11-12 新增。调度器最危险的是**把该拦的放过去**：
      ① 软指标（爆款率）报红却计成黄 → 用户以为"好看度不足"能上线；
      ② 体例分流写成静默 skip → 单集剧稿被当成"全绿"。
    两条都用假子进程返回精确验证，不依赖真实子脚本的当前状态。
    """
    import contextlib
    import importlib.util
    import io as _io
    import shutil
    import tempfile
    import types

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="scriptchk_st_")
    ok = fail = 0

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  %s" % (name, detail))

    # ---- 1) parse 单元 ----
    case("A parse RESULT_RED=3 → 3", parse("RESULT_RED=3 RESULT_YELLOW=2", 0) == (3, 2))
    case("B parse 空输出 → (0,0)", parse("", 0) == (0, 0))

    spec = importlib.util.spec_from_file_location("scchk", here)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    class FakeR:
        def __init__(self, red):
            self.returncode = 1 if red else 0
            self.stdout = "RESULT_RED=%d RESULT_YELLOW=0" % red
            self.stderr = ""

    def run_mod(subs, text, fake_red):
        p = os.path.join(tmp, "s%02d.md" % (len(os.listdir(tmp)) + 1))
        _io.open(p, "w", encoding="utf-8").write(text)
        old_subs, old_argv, old_sp = mod.SUBS, sys.argv, mod.subprocess
        mod.SUBS, sys.argv = list(subs), ["script_check.py", p]
        mod.subprocess = types.SimpleNamespace(run=lambda *a, **k: FakeR(fake_red))
        buf = _io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = mod.main()
        finally:
            mod.SUBS, sys.argv, mod.subprocess = old_subs, old_argv, old_sp
        return rc, buf.getvalue()

    try:
        # 软指标：爆款率报红 3，不许拦停
        rc, out = run_mod(["爆款率机检.py"], "[场景]：内景·房间·夜\n", 3)
        case("C 软指标红 3 → 不拦停（rc=0）", rc == 0 and "软" in out, "rc=%s" % rc)
        case("C2 软指标红计入黄而不是红",
             re.search(r"RESULT_RED=0\b", out) is not None, out.strip()[-80:])

        # 硬门禁：钩子机检报红必须拦
        rc, out = run_mod(["钩子机检.py"], "### EP01 — 标题\n【钩子】L1 弱钩\n", 2)
        case("D 硬门禁红 2 → 拦停（rc=1）", rc == 1 and re.search(r"RESULT_RED=2\b", out) is not None,
             "rc=%s" % rc)

        # 体例分流：无分集大纲块时钩子机检 SKIP，不报红
        rc, out = run_mod(["钩子机检.py"], "[场景]：内景·房间·夜\n某人：走吧。\n", 2)
        case("E 无大纲块 → 钩子机检 SKIP 且不报红",
             rc == 0 and "跳过" in out and re.search(r"RESULT_RED=0\b", out) is not None,
             "rc=%s" % rc)

        # 缺失子机检 → 计红
        rc, out = run_mod(["绝对不存在的子机检.py"], "[场景]：内景·房间·夜\n", 0)
        case("F 子机检缺失 → 计红拦截", rc == 1 and "缺失子机检" in out, "rc=%s" % rc)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(_selftest())
    sys.exit(main())
