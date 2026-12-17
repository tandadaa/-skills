#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_docs.py —— 文档自洽检查（不改稿、不跑机检，只查文档之间有没有对不上）

每次改规则/加机检码/改条目数之后跑一遍：
    python scripts/tests/check_docs.py

查什么：
  1. 机检码 H1–H<N> 有没有缺号，文档里的区间表述是否落后于代码
  2. 文档声称的条目数（checklist 项数 / gates P0·P1 / 用例数）与实际是否一致
  3. 文档互相引用的 .md / .py / .json 是否存在（死链）
  4. 是否还残留已删除能力的表述（生产机、队列、桥接脚本）
  5. 命令行帮助里的 H 码区间是否已更新
  6. 跨 5 个技能包：段长 4-15 / 按情绪节拍拆段的旧口径残留，各包入口引用是否可解析
  7. 总控 references 顶层：H1-H36/37、62 项、D01-D50 旧码残留
  8. 语速旧口径：4.6 字/秒只许留在 CHANGELOG
     （前五项只扫本包；总控 references 有 1.7 万行，只扫本包会漏）

退出码：全过 = 0；有问题 = 1。
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LINT = ROOT / "scripts" / "h3_lint.py"
TESTS = ROOT / "scripts" / "tests"

problems = []


def check(name, ok, detail=""):
    print(("  OK    " if ok else "  BAD   ") + name + (("  :: " + str(detail)) if not ok else ""))
    if not ok:
        problems.append((name, detail))


def read(p):
    return p.read_text(encoding="utf-8", errors="replace")


def main():
    lint_src = read(LINT)

    print("\n[1] 机检码区间")
    # 所有被当作机检码抛出的字面量：r.fail("Hxx") / rep.fail("Hxx") / getattr(rep, level)("Hxx")
    # 用「带引号的 H 码字面量」统一抓，避免漏掉 getattr 与循环体里的写法
    thrown = sorted({int(x) for x in re.findall(r'"H(\d{1,2})"', lint_src)})
    top = max(thrown) if thrown else 0
    missing = [i for i in range(1, top + 1) if i not in thrown]
    check(f"H1–H{top} 无缺号", not missing, f"缺 {missing}")

    print("\n[2] 文档中的区间表述不落后于代码")
    stale = {}
    for doc in [ROOT / "SKILL.md"] + sorted((ROOT / "references").glob("*.md")):
        s = read(doc)
        for m in re.finditer(r"H1\s*[-–~]\s*H(\d+)", s):
            n = int(m.group(1))
            # 只拦「像全表声明」的旧区间（H1–H30 以上）；H1-H3 / H4-H7 这类
            # 分组小标题是合法写法，不报。
            if 25 <= n < top:
                stale.setdefault(doc.name, []).append(m.group(0))
    check(f"无低于 H{top} 的区间表述", not stale, stale)

    print("\n[3] 条目数自洽")
    ck = read(ROOT / "references" / "checklist.md")
    ids = list(dict.fromkeys(re.findall(r"\|\s*\*{0,2}([A-I]\d{1,2})\*{0,2}\s*\|", ck)))
    claim = re.search(r"（(\d+)\s*项", ck.split("\n")[0])
    check(f"checklist 实际 {len(ids)} 项 = 头部声称 {claim.group(1) if claim else '?'}",
          claim and int(claim.group(1)) == len(ids))

    g = read(ROOT / "references" / "gates.md")
    for tag, pat, claimpat in [
        ("P0", r"^\|\s*\*{0,2}P0-\d+", r"P0 门禁（阻断，共 (\d+) 条）"),
        ("P1", r"^\|\s*\*{0,2}P1-\d+", r"P1 门禁（自动修，共 (\d+) 条）"),
    ]:
        real = len(re.findall(pat, g, re.M))
        c = re.search(claimpat, g)
        check(f"gates {tag} 实际 {real} = 声称 {c.group(1) if c else '?'}",
              c and int(c.group(1)) == real)

    rt = read(TESTS / "run_tests.py")
    n_reg = len(re.findall(r'^\s*\(\s*"case', rt, re.M))
    n_disk = len(list(TESTS.glob("case*")))
    c = re.search(r"(\d+)\s*个用例", rt)
    check(f"run_tests 登记 {n_reg} = 声称 {c.group(1) if c else '?'} = 磁盘 {n_disk}",
          c and int(c.group(1)) == n_reg == n_disk)
    sk = read(ROOT / "SKILL.md")
    cs = re.search(r"(\d+)\s*用例零放水基线", sk)
    check(f"SKILL.md 声称用例数 {cs.group(1) if cs else '?'} = 实际 {n_reg}",
          cs and int(cs.group(1)) == n_reg)

    print("\n[4] 交互引用无死链")
    exist = {p.name for p in ROOT.rglob("*") if p.is_file()}
    dead = {}
    for doc in [ROOT / "SKILL.md"] + sorted((ROOT / "references").glob("*.md")):
        s = read(doc)
        # 只查「本包内」引用：前缀为空或 references/ 才算；带别的包名前缀（如
        # `sd-xuanhuan-engine/references/xxx.md`）是跨包溯源标注，不算死链。
        for m in re.finditer(r"((?:[\w\-]+/)*)([a-zA-Z0-9][a-zA-Z0-9_\-]*\.(?:md|py|json))", s):
            prefix, n = m.group(1), m.group(2)
            if prefix not in ("", "references/", "scripts/", "scripts/tests/"):
                continue
            if n not in exist:
                dead.setdefault(doc.name, set()).add(n)
    # 包外溯源文件属历史标注，不算死链，单独放行
    external_ok = {
        "camera-action-specs.md", "short-drama-camera-system.md", "shot-economy-and-acting.md",
        "camera-specs-15.md", "camera-system.md", "model-adapters.md", "zh-CN.md",
    }
    dead = {k: sorted(v - external_ok) for k, v in dead.items()}
    dead = {k: v for k, v in dead.items() if v}
    check("包内引用文件都存在", not dead, dead)

    print("\n[5] 无已删除能力的残留表述")
    banned = ["h3-bridge", "production-handoff", "h3pm ", "投喂跑片"]
    hit = {}
    for doc in [ROOT / "SKILL.md"] + sorted((ROOT / "references").glob("*.md")):
        s = read(doc)
        for b in banned:
            if b in s:
                hit.setdefault(doc.name, []).append(b)
    check("无生产机/桥接残留", not hit, hit)

    print("\n[6] CLI 帮助区间")
    p = subprocess.run([sys.executable, str(LINT), "-h"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    check(f"帮助里写的是 H1~H{top}", f"H1~H{top}" in (p.stdout or ""))

    print("\n[7] 跨包口径与死链（5 个技能全扫）")
    # 前面六项只扫本包；总控的 references/library 有 1.7 万行，改口径时最容易漏。
    pkgs = [ROOT] + [ROOT.parent / n for n in (
        "h3-short-drama-director", "minimax",
        "cinematic-drama-prompt", "douyin-video-ref-download")]
    pkgs = [p for p in pkgs if p.is_dir()]

    # 7.1 已废止口径：本项目段长 5-15、由分镜脚本定，不按情绪节拍推。
    #     4-15 只在「官方 / 兜底 / 机检 / CHANGELOG」这类语境里合法。
    allow = ("官方", "兜底", "机检", "CHANGELOG", "Seedance", "历史", "旧口径", "原包")
    drift = {}
    for pkg in pkgs:
        for doc in sorted(pkg.rglob("*.md")):
            if doc.name == "CHANGELOG.md":
                continue  # 变更记录必须能引用旧口径才能说清改了什么
            for i, line in enumerate(read(doc).splitlines(), 1):
                if any(a in line for a in allow):
                    continue
                if re.search(r"4\s*[-–~]\s*15", line):
                    drift.setdefault(f"{pkg.name}/{doc.name}", []).append(f"L{i} 段长写 4-15")
                if re.search(r"按(情绪)?节拍(重切|拆)", line):
                    drift.setdefault(f"{pkg.name}/{doc.name}", []).append(f"L{i} 按节拍拆段")
    check("5 包无 4-15 / 按节拍拆 的旧口径残留", not drift, drift)

    # 7.3 总控旧码：H1-H36/H1-H37、62 项、D01-D50 都是 forest 旧版口径。
    #     只扫总控入口与 references 顶层；library 是历史知识库，单独放行。
    stale_code = {}
    director = ROOT.parent / "h3-short-drama-director"
    if director.is_dir():
        docs = [director / "SKILL.md"] + sorted((director / "references").glob("*.md"))
        for doc in docs:
            if not doc.exists() or doc.name == "CHANGELOG.md":
                continue
            s = read(doc)
            for pat, label in (
                (r"H1\s*[-–~]\s*H3[67]", "H1-H36/37"),
                (r"62\s*项", "62 项"),
                (r"D01\s*[-–~]\s*D50", "D01-D50"),
            ):
                if re.search(pat, s):
                    stale_code.setdefault(f"h3-short-drama-director/{doc.name}", []).append(label)
    check("总控无 H1-H36/37 / 62 项 / D01-D50 旧码", not stale_code, stale_code)

    # 7.4 语速旧口径：2026-12-13 用户拍板回到 4.0 字/秒下限；4.6 只允许留在 CHANGELOG。
    stale_speed = {}
    speed_pkgs = [ROOT, ROOT.parent / "h3-short-drama-director"]
    for pkg in speed_pkgs:
        if not pkg.is_dir():
            continue
        docs = [pkg / "SKILL.md"] + sorted((pkg / "references").rglob("*.md"))
        for doc in docs:
            if not doc.exists() or doc.name == "CHANGELOG.md":
                continue
            for i, line in enumerate(read(doc).splitlines(), 1):
                if re.search(r"4\.6\s*字/秒|下限\s*4\.6|慢档?\s*4\.6|÷\s*4\.6", line):
                    stale_speed.setdefault(f"{pkg.name}/{doc.name}", []).append(f"L{i}")
    check("无 4.6 字/秒旧口径残留（只许在 CHANGELOG）", not stale_speed, stale_speed)

    # 7.2 各包入口 SKILL.md 的路径引用必须能找到。入口是每次必读的，指错路代价最大。
    #     本包没有但别的包有 = 跨包引用（合法但路径该写明），全 5 包都没有 = 真死链。
    all_names = set()
    for pkg in pkgs:
        all_names |= {p.name for p in pkg.rglob("*") if p.is_file()}
    for pkg in pkgs:
        local = {p.name for p in pkg.rglob("*") if p.is_file()}
        dead, cross = {}, {}
        s = read(pkg / "SKILL.md")
        for m in re.finditer(r"(?:\.\./[A-Za-z0-9_\-]+/)?(?:references|scripts|library)/[A-Za-z0-9_\-/]*\.(?:md|py|json)", s):
            if m.group(0).startswith("../"):
                continue  # 显式写了包名的跨包引用，路径正确
            name = m.group(0).rsplit("/", 1)[-1]
            if name not in all_names:
                dead.setdefault("SKILL.md", set()).add(name)
            elif name not in local:
                cross.setdefault("SKILL.md", set()).add(name)
        check(f"{pkg.name} 入口引用都指向真实文件", not dead, dead)
        if cross:
            n = sum(len(v) for v in cross.values())
            print(f"  INFO  {pkg.name} 入口有 {n} 处跨包引用（文件在别的包里，路径宜写明包名）")

    print("\n" + "=" * 66)
    if problems:
        print(f"文档自检：{len(problems)} 项不一致")
        return 1
    print("文档自检：全部一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
