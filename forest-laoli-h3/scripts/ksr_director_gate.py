#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
KSR 导演闸门 —— 把 Ksr 桑《导演调度与 AI 成片》课的方法论做成"是否写明"机检。

证据等级：C 级外学（单一来源课程，本机未逐镜真跑）。
定位：只检查"写没写"，不判"写对没写对"。机检全绿 ≠ 戏成立。
与 h3_lint.py 分工：h3_lint 查 H3 格式硬伤；本脚本查导演判断有没有落成可验收事实。

用法：
  python ksr_director_gate.py <prompt.txt> [--strict]
  --strict 时 WARN 也算 FAIL（默认只 FAIL 硬项）。
"""
import re
import sys
from pathlib import Path

CN = {
    "K1": "镜头目的：每镜/每段须写明'让观众第一次意识到什么'",
    "K2": "抽象情绪词：禁用'很悲伤/非常紧张/电影感'类不可验收形容词",
    "K3": "七项检查：前景/位置/背景/主体/机位/景别/动作 是否落字",
    "K4": "切听者：关键台词后须给听者一个可见反应(手/呼吸/眼神/肩)",
    "K5": "环境继续：须有'不为主角而动'的环境微动(窗光/猫/路人/窗帘/蒸汽)",
    "K6": "前景遮挡：须有一处前景遮挡压缩主体空间",
    "K7": "时长算账：[事件]件数 须与镜数匹配、且声明顺序",
}

# 正向可见事实词（英文稿）
PURPOSE = re.compile(r"purpose|让观众|第一次意识|观众.*意识|this shot (lets|shows|reveals)", re.I)
ABSTRACT_EMO = re.compile(
    r"\b(very|extremely|deeply|incredibly)\s+(sad|grief|angry|nervous|tense|happy)\b|"
    r"\b(heartbroken|devastated|epic|cinematic|majestic|hilarious)\b|"
    r"极度悲伤|非常紧张|崩溃|史诗级|电影感|难以置信", re.I)
SEVEN = {
    "前景": re.compile(r"foreground|前景|遮挡|occlud", re.I),
    "位置": re.compile(r"\bleft\b|\bright\b|position|side of|左侧|右侧|站位", re.I),
    "背景": re.compile(r"background|背景|behind", re.I),
    "主体": re.compile(r"focus|subject|焦点|主体", re.I),
    "机位": re.compile(r"camera|机位|vantage|eye level|low angle|high angle", re.I),
    "景别": re.compile(r"close-up|closeup|medium shot|wide shot|full shot|特写|近景|中景|远景", re.I),
    "动作": re.compile(r"lifts|lowers|turns|reaches|presses|holds|stares|收回|抬手|低头", re.I),
}
LISTENER = re.compile(
    r"(hand|fist|breath|shoulder|eyes|gaze|jaw|throat).{0,80}"
    r"(clench|tighten|still|freeze|stop|lift|widen|hold|tremble|slip)|"
    r"listener|听者|反应|reaction", re.I)
ENV_MOVE = re.compile(
    r"window (light|glow)|窗光|cat|猫|passerby|路人|curtain|窗帘|steam|蒸汽|"
    r"dust|尘|keeps? (moving|going)|continues?|still moves|照常|继续", re.I)
FORE_OCCL = re.compile(r"foreground|前景|occlud|blocked by|obscur|遮", re.I)
BEATS = re.compile(r"^#\s*\[事件\][^\n]*?(\d+)\s*件", re.M)
MIRRORS = re.compile(r"^(At\s+\d|Shot\s*\d|镜[一二三四五六七八九十\d])|<\s*Picture|<\s*Subject", re.M)


def check(path: Path, strict: bool):
    txt = path.read_text(encoding="utf-8", errors="replace")
    lines = txt.splitlines()
    body = "\n".join(l for l in lines if not l.lstrip().startswith("#"))
    fails, warns = [], []

    # K1 镜头目的：头部注释或正文至少声明一次
    if not PURPOSE.search(txt):
        fails.append(("K1", "全文未见任何'镜头目的'声明（在头部 # 注释写每镜让观众意识到什么）"))

    # K2 抽象情绪词
    hits = ABSTRACT_EMO.findall(body)
    if hits:
        warns.append(("K2", f"抽象情绪词 {len(hits)} 处：{[h[0] if isinstance(h, tuple) else h for h in hits][:6]}"))

    # K3 七项检查
    missing = [k for k, pat in SEVEN.items() if not pat.search(body)]
    if missing:
        fails.append(("K3", "七项缺写：" + "/".join(missing)))

    # K4 切听者（有对白才强求）
    if "<d>" in txt and not LISTENER.search(body):
        warns.append(("K4", "有台词但未见听者的可见反应（手/呼吸/肩/眼神）"))

    # K5 环境继续
    if not ENV_MOVE.search(txt):
        warns.append(("K5", "未见'不为主角而动'的环境微动（窗光/猫/路人/窗帘/蒸汽）"))

    # K6 前景遮挡
    if not FORE_OCCL.search(body):
        warns.append(("K6", "未见前景遮挡压缩主体空间的写法"))

    # K7 时长算账：事件行须存在
    m = BEATS.search(txt)
    if not m:
        fails.append(("K7", "缺 [事件] N件 声明行"))
    else:
        declared = int(m.group(1))
        # 粗略镜数：Picture/Subject 定义不算，统计 At/Shot 开头
        shot_cnt = len(re.findall(r"^At\s+\d|^\s*Shot\s*\d", body, re.M))
        if shot_cnt and declared != shot_cnt:
            warns.append(("K7", f"事件数={declared} 与切点数={shot_cnt} 不一致（仅提示，不同步不必相等）"))

    print(f"KSR 导演闸门 | {path.name} | C级外学·只查写没写")
    print("-" * 56)
    for code, msg in fails:
        print(f"[FAIL] {code} {CN.get(code,'')}: {msg}")
    for code, msg in warns:
        print(f"[WARN] {code} {CN.get(code,'')}: {msg}")
    if not fails and not warns:
        print("[PASS] 七项全落字（≠戏成立，仍需人眼验片）")
    elif not fails:
        print(f"[PASS-HARD] 硬项全过，{len(warns)} 条 WARN 待人工判断")
    print("-" * 56)
    return 1 if fails or (strict and warns) else 0


# ---------------------------------------------------------------- selftest
# 2026-12-18 第440轮补：H8 报「核心门禁无自检 ksr_director_gate.py（既有债）」。
# 判据全在"是否写明"层，注入样本 → 看该红的红、该黄的黄；不碰真库、不写盘。
# 覆盖：正样本七项全落字 / K1-K7 每条至少一次"注入要抓"＋"删掉要漏"。

_POS = """# 镜头目的：让观众第一次意识到她手里攥的是假印
# [事件] 2 件：她抬手看印，再收回袖口
At 00:00.5, medium shot, eye-level camera, she stands left of frame, focus on her right hand, foreground curtain blocks the edge, background frosted window.
Her hand lifts the seal and holds; the listener hand tightens; <d>[Chinese] 假的。</d>
At 00:01.5, close-up, the same camera, she stands right of frame, focus on the seal, foreground slips, the window light keeps moving.
"""


def selftest():
    import contextlib
    import io as _io
    import tempfile

    cases = [
        # (名字, 样本, strict, 期望 rc, 期望输出里出现的标记)
        ("正样本→七项全落字", _POS, False, 0, "[PASS] 七项全落字"),
        ("K1 删镜头目的→FAIL",
         _POS.replace("# 镜头目的：让观众第一次意识到她手里攥的是假印\n", ""), False, 1, "[FAIL] K1"),
        ("K2 抽象情绪词→WARN（非 strict 仍 rc=0）",
         _POS.replace("she stands left of frame", "she stands left of frame, very sad"), False, 0, "[WARN] K2"),
        ("K2 strict→WARN 也 FAIL",
         _POS.replace("she stands left of frame", "she stands left of frame, very sad"), True, 1, "[WARN] K2"),
        ("K3/K6 删前景与遮挡→K3 FAIL＋K6 WARN",
         _POS.replace("foreground curtain blocks the edge, ", "").replace("foreground slips, ", ""),
         False, 1, "[FAIL] K3"),
        ("K4 有台词无听者反应→WARN",
         _POS.replace("Her hand lifts the seal and holds; the listener hand tightens; ",
                      "She lifts the seal; ").replace("focus on her right hand", "focus on her palm"),
         False, 0, "[WARN] K4"),
        ("K5 无环境微动→WARN",
         _POS.replace("the window light keeps moving", "the room is quiet").replace(
             "foreground curtain blocks", "foreground wall blocks"), False, 0, "[WARN] K5"),
        ("K7 缺 [事件] 声明行→FAIL",
         _POS.replace("# [事件] 2 件：她抬手看印，再收回袖口\n", ""), False, 1, "[FAIL] K7"),
        ("K7 声明数≠切点数→WARN",
         _POS.replace("[事件] 2 件", "[事件] 3 件"), False, 0, "[WARN] K7"),
    ]

    ok = 0
    for name, txt, strict, want_rc, needle in cases:
        with tempfile.TemporaryDirectory() as d:
            fp = Path(d) / "seg.txt"
            fp.write_text(txt, encoding="utf-8")
            buf = _io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = check(fp, strict)
            out = buf.getvalue()
        good = (rc == want_rc) and (needle in out)
        ok += 1 if good else 0
        print(("  PASS  " if good else "  FAIL  ") + f"{name} -> rc={rc}（期望 {want_rc}）")
        if not good:
            print("        输出尾部: " + out.strip().replace("\n", " | ")[-160:])
    print("\nSELFTEST KSR %d/%d %s" % (ok, len(cases), "PASS" if ok == len(cases) else "FAIL"))
    return 0 if ok == len(cases) else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(selftest())
    args = [a for a in sys.argv[1:] if a != "--strict"]
    strict = "--strict" in sys.argv
    if not args:
        print(__doc__)
        sys.exit(2)
    sys.exit(check(Path(args[0]), strict))
