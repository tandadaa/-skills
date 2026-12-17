# -*- coding: utf-8 -*-
"""全技能体检器 · skill_health.py（2026-11-08 第四十九轮 · 跨技能元守卫）

放在 `~/.workbuddy/skills/` 根，**不属于任何一个技能**，因为它查的是技能之间的关系。

## 为什么要有它（本次审计逼出来的）

12 个技能 / 303 篇 md / 88 个 py，单点检查器一大堆（回归 16 轨、静态守卫 65 项、
各脚本自检 29 个），但**没有任何一个入口会定期查「技能库本身」**：
- 上一轮刚修过 `INDEX.md` 是「唯一地图」，这轮又查出 **11 篇未登记** —— 修的是「点」，没修「面」；
- `role-prompt-craft/SKILL.md` 把项目级脚本写成技能内裸命令，藏了很久没人发现（2026-11-10 已根治：脚本+词库收编进技能内、改 `__file__` 定位，H4 现应保持 0 红）；
- 13 个高频核心门禁（check_h3.py / 镜头机检.py / 流水线.py …）**全无自检入口**，
  改坏了没有任何自动测试会报警（与「修误报造出假绿」同族风险）。

→ **元短板：所有单点修复都会复发，因为没有常驻的全库核对。**

## 十一项检查

| ID | 查什么 | 极性 | 级别 |
|---|---|---|---|
| H1 | SKILL.md frontmatter（name/description） | 缺失触发 | 红 |
| H2 | 全量 .py 内存编译（不写 __pycache__） | 命中触发 | 红 |
| H3 | 自检入口批量实跑 + 结果解析 | 命中触发 | 红 |
| H4 | 主链**可执行命令**引用的脚本是否存在 | 缺失触发 | 红 |
| H5 | INDEX 唯一地图覆盖率 + 头部数字 | 缺失触发 | 黄（漏登记）/ 红（数字矛盾） |
| H6 | registry / 格式契约 / 统一入口 三方一致性 | 缺失触发 | 红 |
| H7 | 完全悬空脚本（无人引用） | 缺失触发 | 黄 |
| H8 | 核心门禁自检缺口台账（不是缺陷，是可视化） | —— | 台账 |
| H9 | 白名单自检（白名单不能偷偷长大） | 命中触发 | 红 |
| H10 | 知识库撞号：已登记走台账 / **新撞号报红** | 命中触发 | 台账 / 红 |
| H11 | 已知冲突台账：条数锁死、理由齐全、条目不过期 | 缺失触发 | 红 |

**H10 修订（2026-11-09）**：4 条已知撞号是真实缺陷，但重编会断掉写进别处的引用，
上一轮选择「永久挂 4 黄」——结果全库体检永远不能全绿，黄灯逐渐变成背景噪音。
本轮改成**显式台账**：4 条已知项照常打印（NOTE，不消失、不隐瞒），
但任何**新**撞号立刻报红；台账条数由 H11 锁死为 4，不许静默长大，
也不许悄悄删（冲突被人工统一后必须同步清台账，否则报「台账过期」）。
→ 判据没被削弱，反而更严：新增冲突从「黄」升为「红」。

## 判据极性（沿用通用层 §15.4 / 15.9）

H2/H3/H4/H6/H9 是**正向/命中触发**；H1/H5/H7 是**反向/缺失触发**。
退化方向相反：清空词表 → 正向**漏报**、反向**全报误杀**。
`--selftest` 对两种极性分别做退化实验，不许只测一种。

## 用法

    python skill_health.py                    # 全量体检，末行 RESULT_RED=N RESULT_YELLOW=M
    python skill_health.py --quick            # 跳过 H3（批量自检），秒级
    python skill_health.py --json             # 结构化输出，供 hook / CI 消费
    python skill_health.py --selftest         # 判据双向反向验证（临时目录，不动真库）
    python skill_health.py --root <目录>      # 指向另一棵技能树（selftest 用）

退出码：0=无红  1=有红  2=体例不匹配/参数错。
**只读**：不修改任何技能文件，不写 __pycache__，不落盘（除 --json 到 stdout）。
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE if (HERE / "ai-director-craft" / "SKILL.md").exists() else Path.home() / ".workbuddy" / "skills"

RED, YELLOW, NOTES, STATS = [], [], [], {}


def add_red(s):
    RED.append(s)


def add_yellow(s):
    YELLOW.append(s)


def note(s):
    NOTES.append(s)


def read(p):
    try:
        return io.open(str(p), encoding="utf-8", errors="replace").read()
    except Exception:
        return ""


# ---- 显式白名单：每一条都要写理由，H9 会查它有没有偷偷长大 ----
# (a) 自检入口白名单：--check 是业务参数不是自检，只有这些例外算自检命令
SELFTEST_CMD_OVERRIDE = {
    "route.py": ("--check", "route.py --check 是「注册表版本对齐」自检，不是业务参数"),
    "validate_episode.py": ("--self-test", "args[0] == '--self-test' 手写解析，无 argparse"),
    "validate_series.py": ("--self-test", "args[0] == '--self-test' 手写解析，无 argparse"),
    "格式契约.py": ("--self-test", "argv[0] == '--self-test' 手写解析，无 argparse"),
    "drama_runner.py": ("self-test", "args.cmd == 'self-test' 子命令式自检"),
    "回归.py": ("", "无参数即跑全量双轨回归（rc=0 表示与基线一致）"),
    "_selftest.py": ("", "无参数即跑 65 项跨技能静态守卫"),
}
# (b) H4 命令扫描的合法例外：这些是文档里**明确标注**的项目级 / 外部 / 已归档引用
CMD_REF_ALLOW = (
    "项目级", "已归档", "已移出", "已关包", "不单独安装", "历史出处", "不作第二真相源",
    "fork", "工作区", "归档",
)
# (c) INDEX 里提到但磁盘没有的合规标注（跨技能引用 / 已移出台账）
INDEX_GHOST_ALLOW = {
    "script-layer.md": "跨技能引用 forest-laoli-h3，行内已标「仅历史出处，不作第二真相源」",
    "机检汇总.md": "运行台账，行内已标「已移出 → ../logs/」",
}
# (e) 已知编号冲突台账（H10/H11）：只登记**真查出来、且不能自动重编**的旧账。
# 条数由 KNOWN_CONFLICT_CAP 锁死；每条必须写理由；冲突被人工统一后必须同步删条目。
# 这是「显式挂账」不是「白名单放行」：任何不在表里的新撞号一律报红。
KNOWN_NUMBERING_CONFLICTS = {
    "sec:二十四": "翻车库两轮并发写入各起一个「二十四」章节；重编会断掉已写进别处的引用，挂账待人工统一（第四十九轮）",
    "item:157": "条目 157 在 ^157. 与 ### 157. 两种体例各出现一次，指向两条不同结论，不自动重编",
    "item:158": "条目 158 在两种体例各出现一次（同 157 的并发写入成因），引用可能指错，挂账待人工统一",
    "item:159": "条目 159 在两种体例各出现一次；另与「累计 159/163/170」三口径相关，须一并人工裁定",
}
KNOWN_CONFLICT_CAP = 4

# (d) H8 台账排除：纯工具/构建脚本不算核心门禁
H8_SKIP_PREFIX = ("_", "build_", "extract_", "add_", "sync_", "dl_", "拉片自动化")

SELFTEST_FLAGS = ("--selftest", "--self-test", "self-test")


# ---------------------------------------------------------------- H1
def h1_frontmatter(root):
    skills = sorted(root.glob("*/SKILL.md"))
    bad = []
    for p in skills:
        t = read(p)
        m = re.match(r"^---\s*\n(.*?)\n---", t, re.S)
        if not m:
            bad.append("%s 无 frontmatter" % p.parent.name)
            continue
        body = m.group(1)
        if not re.search(r"^name\s*:", body, re.M):
            bad.append("%s 缺 name" % p.parent.name)
        if not re.search(r"^description\s*:", body, re.M):
            bad.append("%s 缺 description" % p.parent.name)
    STATS["H1_skills"] = len(skills)
    for b in bad:
        add_red("[H1] " + b)
    return len(bad)


# ---------------------------------------------------------------- H2
def h2_compile(root):
    import warnings
    pys = sorted(p for p in root.glob("*/scripts/**/*.py") if "__pycache__" not in str(p))
    bad, n = [], 0
    for p in pys:
        n += 1
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                compile(read(p), str(p), "exec")
            except SyntaxError as e:
                bad.append("%s 第%s行 %s" % (p.relative_to(root), e.lineno, e.msg))
            except Exception as e:
                bad.append("%s %s" % (p.relative_to(root), e))
        for w in caught:
            if issubclass(w.category, SyntaxWarning):
                add_yellow("[H2] %s 第%s行 编译告警 %s（不拦，但建议改 raw string / 双反斜杠）"
                           % (p.relative_to(root), w.lineno, str(w.message)[:80]))
    STATS["H2_py"] = n
    for b in bad:
        add_red("[H2] 语法错误 " + b)
    return len(bad)


# ---------------------------------------------------------------- H3
def _selftest_arg(path):
    """只认真正注册了自检开关的脚本；`--check` 默认不算（业务参数）。

    2026-11-08 首跑归因：初版只认 `add_argument("--selftest")` 与
    `"--selftest" in sys.argv`，**漏掉全库最常见的写法**
    `args = sys.argv[1:]; if "--selftest" in args:`
    → 把 `分镜可拍机检.py`(14/14)、`脚本行级机检.py`(7/7) 误判成「无自检」。
    修法：脚本里同时出现 **flag 字符串** 与 **sys.argv / argparse / add_argument**
    即认定有自检入口。仍然不认 `--check`（除非在显式白名单里），
    避免把业务参数当自检（本次审计 29 个入口里 2 个就是这样误报的）。
    """
    name = path.name
    if name in SELFTEST_CMD_OVERRIDE:
        return SELFTEST_CMD_OVERRIDE[name][0]
    t = read(path)
    has_argv = bool(re.search(r"sys\.argv|argparse|add_argument", t))
    for flag in SELFTEST_FLAGS:
        if flag in t and has_argv and (
            re.search(r"add_argument\(\s*['\"]%s" % re.escape(flag), t) or
            re.search(r"['\"]%s['\"]\s+in\s+" % re.escape(flag), t) or
            re.search(r"sys\.argv\[1\]\s*==\s*['\"]%s['\"]" % re.escape(flag), t) or
            re.search(r"a\.%s\b" % re.escape(flag.lstrip("-").replace("-", "_")), t)
        ):
            return flag
    return None


def h3_selftests(root, quick=False):
    pys = sorted(p for p in root.glob("*/scripts/*.py") if "__pycache__" not in str(p))
    targets = [(p, _selftest_arg(p)) for p in pys]
    targets = [(p, a) for p, a in targets if a is not None]
    STATS["H3_selftest_scripts"] = len(targets)
    if quick:
        note("[H3] --quick 跳过 %d 个自检" % len(targets))
        return 0
    bad = 0
    for p, arg in targets:
        try:
            cmd = [sys.executable, str(p)] + ([arg] if arg else [])
            r = subprocess.run(cmd, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=30)
            err = (r.stderr or "").strip()
            out = (r.stdout or "").strip()
            # 体例不匹配主动退 2 是合法 SKIP，不算失败
            if r.returncode == 2 and ("跳过" in out or "SKIP" in out or "不匹配" in out):
                note("[H3] SKIP %s（体例不匹配，rc=2）" % p.name)
                continue
            if r.returncode != 0 or (err and "Warning" not in err):
                add_red("[H3] %s 自检异常 rc=%d %s | %s" %
                        (p.name, r.returncode, out.splitlines()[-1][:80] if out else "", err[:100]))
                bad += 1
        except subprocess.TimeoutExpired:
            add_red("[H3] %s 自检超时 30s" % p.name)
            bad += 1
        except Exception as e:
            add_red("[H3] %s 自检执行失败 %s" % (p.name, e))
            bad += 1
    return bad


# ---------------------------------------------------------------- H4
def h4_command_refs(root):
    """只查 SKILL.md 里**可执行命令**引用的脚本：
       (a) `python xxx.py` 裸文件名 → 必须在该技能 scripts/ 下
       (b) `python scripts/xxx.py` / `scripts/xxx.py` 路径 → 必须存在

    刻意不查：说明性引用、项目级路径、占位符、外部工作区绝对路径、已归档标注。
    本次审计的 56 条「找不到」里 54 条属于这些，全部是人眼误报；
    历史真缺陷是 `role-prompt-craft` 的裸命令 `check_role_diff.py`（本判据照它写的）；
    2026-11-10 该脚本已收编进技能 `scripts/`，H4 现在应保持 0 红。
    """
    bad, checked = [], 0
    for md in sorted(list(root.glob("*/SKILL.md")) + list(root.glob("*/SCOPE.md"))):
        skill_dir = md.parent
        for ln, line in enumerate(read(md).split("\n"), 1):
            if any(k in line for k in CMD_REF_ALLOW):
                continue
            if "http" in line or "<" in line or "*" in line or "..." in line:
                continue
            for m in re.finditer(r"`?python\s+([^\s`]+\.py)`?", line):
                ref = m.group(1).replace("\\", "/")
                if "/" in ref and not ref.startswith("scripts/"):
                    continue  # 绝对路径 / 项目级路径，由各自 sync 脚本管
                checked += 1
                target = skill_dir / (ref if "/" in ref else "scripts/" + ref)
                if not target.exists():
                    bad.append("%s:%d `python %s` → %s 不存在（若属项目级请在该行写明「项目级」）"
                               % (md.relative_to(root), ln, ref, target.name))
    STATS["H4_cmds_checked"] = checked
    for b in bad:
        add_red("[H4] " + b)
    return len(bad)


# ---------------------------------------------------------------- H5
def h5_index(root):
    """查所有 `*/references/INDEX.md` 的覆盖率与头部数字。

    2026-11-08 归因：初版把路径写死 `ai-director-craft/references/INDEX.md`
    → 换一棵技能树就报「唯一地图不存在」（假红）。唯一地图是**每个技能各自一份**，
    不该绑死某个技能名。
    """
    idxs = sorted(root.glob("*/references/INDEX.md"))
    if not idxs:
        add_red("[H5] 全库找不到任何 `*/references/INDEX.md`（唯一地图缺失）")
        return 1
    bad, total, registered = 0, 0, 0
    for idx in idxs:
        tag = idx.parent.parent.name
        t = read(idx)
        actual = set(p.name for p in idx.parent.glob("*.md")) - {"INDEX.md"}
        mentioned = set(os.path.basename(x) for x in re.findall(r"`([^`\n]+\.md)`", t))
        missing = sorted(actual - mentioned)
        ghosts = sorted(mentioned - actual - set(INDEX_GHOST_ALLOW))
        total += len(actual); registered += len(actual) - len(missing)
        for m in missing:
            add_yellow("[H5] %s/INDEX.md 未登记 `%s` —— 按图找不到＝等于没入库" % (tag, m))
        for g in ghosts:
            add_red("[H5] %s/INDEX.md 提到 `%s` 但磁盘没有，且不在合规标注白名单" % (tag, g))
            bad += 1
        head = t.split("\n")[0]
        m = re.search(r"（(\d+)\s*篇", head)
        declared = int(m.group(1)) if m else -1
        real = len(actual) + 1  # 含 INDEX 自己
        if declared != real:
            add_red("[H5] %s/INDEX.md 头部声明 %d 篇，实际 %d 篇（含本索引）" % (tag, declared, real))
            bad += 1
    STATS["H5_refs"] = total
    STATS["H5_registered"] = registered
    return bad


# ---------------------------------------------------------------- H6
def h6_registry(root):
    disk = set(p.name for p in root.glob("*/scripts/*.py"))
    # 2026-11-09：库级元守卫（skill_health.py）故意留在 skills 根，不属于任何单技能。
    # registry.meta_gates 会引用它；不把根的 py 算进「存在的脚本」会造出一条假红，
    # 但**仍逐字比对**，拼错名字照样报 —— 只扩位置，不放宽判据。
    disk |= set(p.name for p in root.glob("*.py"))
    bad = 0
    reg = root / "short-drama-pipeline" / "registry.json"
    if reg.exists():
        try:
            d = json.loads(read(reg))
            pys = set(re.findall(r"[\w\u4e00-\u9fff]+\.py", json.dumps(d, ensure_ascii=False)))
            for x in sorted(pys - disk):
                add_red("[H6] registry 引用不存在的脚本 `%s`" % x)
                bad += 1
        except Exception as e:
            add_red("[H6] registry.json 解析失败 %s" % e)
            bad += 1
    for rel, pattern in [
        ("ai-director-craft/scripts/script_check.py", r"SUBS\s*=\s*\[(.*?)\]"),
        ("ai-director-craft/scripts/一键体检.py", r"CHECKERS\s*=\s*\[(.*?)\]"),
    ]:
        p = root / rel
        if not p.exists():
            continue
        m = re.search(pattern, read(p), re.S)
        for name in re.findall(r'["\']([^"\']+\.py)["\']', m.group(1)) if m else []:
            if name not in disk:
                add_red("[H6] %s 登记 `%s` 但磁盘没有" % (p.name, name))
                bad += 1
    contract = root / "short-drama-pipeline" / "scripts" / "格式契约.py"
    if contract.exists():
        for name in re.findall(r'"([\w\u4e00-\u9fff]+\.py)"\s*:', read(contract)):
            if name not in disk:
                add_red("[H6] 格式契约登记 `%s` 但磁盘没有" % name)
                bad += 1
    return bad


# ---------------------------------------------------------------- H7
def h7_orphans(root):
    alltext = ""
    for pat in ["*/SKILL.md", "*/SCOPE.md", "*/references/*.md", "*/scripts/*.py", "*/registry.json"]:
        for p in root.glob(pat):
            alltext += read(p)
    orphans = []
    for p in sorted(root.glob("*/scripts/*.py")):
        if "__pycache__" in str(p) or p.name.startswith("_"):
            continue
        if p.name not in alltext:
            orphans.append(str(p.relative_to(root)).replace("\\", "/"))
    STATS["H7_orphans"] = len(orphans)
    for o in orphans:
        add_yellow("[H7] 悬空脚本 %s —— 没有任何 SKILL/索引/契约/脚本提到它" % o)
    return 0  # 悬空报黄不拦


# ---------------------------------------------------------------- H8
def h8_gate_selftest_gap(root):
    """台账，不是缺陷：列出「高频、红判据多、却没有自检入口」的核心门禁。"""
    gaps = []
    for p in sorted(root.glob("*/scripts/*.py")):
        if "__pycache__" in str(p) or p.name.startswith(H8_SKIP_PREFIX):
            continue
        if _selftest_arg(p):
            continue
        t = read(p)
        hits = len(re.findall(r"add_red|RED\.append|红\)|add_yellow|YELLOW\.append", t))
        if hits >= 3:
            gaps.append((str(p.relative_to(root)).replace("\\", "/"), hits))
    STATS["H8_no_selftest_core"] = len(gaps)
    for name, hits in gaps:
        note("[H8] 无自检 %-56s %2d 处判据" % (name, hits))
    if gaps:
        add_yellow("[H8] %d 个高频核心门禁无自检入口（改坏了没人自动报警）—— "
                   "已列入台账，按判据数从多到少补 --selftest" % len(gaps))
    return 0


# ---------------------------------------------------------------- H9
def h9_whitelist(root):
    bad = 0
    for k, v in SELFTEST_CMD_OVERRIDE.items():
        found = list(root.glob("*/scripts/" + k))
        if not found:
            add_red("[H9] 自检白名单里的 `%s` 已不存在，白名单该清了" % k)
            bad += 1
        if not v[1] or len(v[1]) < 8:
            add_red("[H9] 自检白名单 `%s` 没写理由 —— 不许静默放宽" % k)
            bad += 1
    for name, why in INDEX_GHOST_ALLOW.items():
        if not why or len(why) < 8:
            add_red("[H9] INDEX 合规标注 `%s` 没写理由 —— 不许静默放宽" % name)
            bad += 1
    # 体检器自身不许被塞进某个技能（它必须留在跨技能根）
    if (root / "ai-director-craft" / "scripts" / "skill_health.py").exists():
        add_red("[H9] skill_health.py 被塞进单技能目录 —— 它查的是技能之间的关系，必须留在 skills 根")
        bad += 1
    return bad


# 存**函数名字符串**而不是函数对象：selftest 做 no-op 退化时必须能替换 globals()
CHECKS = [
    ("H1 frontmatter", "h1_frontmatter"),
    ("H2 py_compile", "h2_compile"),
    ("H3 selftest", None),          # 需 quick 参数，单独调
    ("H4 主链命令引用", "h4_command_refs"),
    ("H5 INDEX 覆盖率", "h5_index"),
    ("H6 注册表一致性", "h6_registry"),
    ("H7 悬空脚本", "h7_orphans"),
    ("H8 自检缺口台账", "h8_gate_selftest_gap"),
    ("H9 白名单自检", "h9_whitelist"),
    ("H10 知识库编号", "h10_knowledge_numbering"),
    ("H11 已知冲突台账", "h11_known_conflict_ledger"),
]


def run_checks(root, skip_h3=True):
    """按 CHECKS 跑一遍（动态解析函数名）；返回红/黄标签集合。"""
    for _name, fname in CHECKS:
        if fname is None:
            continue
        fn = globals().get(fname)
        if fn is None:
            add_red("[H0] 检查器 `%s` 不存在" % fname)
            continue
        try:
            fn(root)
        except Exception as e:
            add_red("[%s] 检查器自身异常：%s" % (_name.split()[0], e))
    return set(s.split("]")[0] + "]" for s in RED + YELLOW)



def run_all(root, quick=False, quiet=False):
    RED.clear(); YELLOW.clear(); NOTES.clear(); STATS.clear()
    run_checks(root)
    if not quick:
        h3_selftests(root)
    return print_report(root, quiet)


def print_report(root, quiet=False):
    if not quiet:
        print("=" * 72)
        print("全技能体检 · %s" % root)
        print("=" * 72)
        for k in sorted(STATS):
            print("  %-26s %s" % (k, STATS[k]))
        print("-" * 72)
        for n in NOTES:
            print("  · " + n)
        for s in RED:
            print("  🔴 " + s)
        for s in YELLOW:
            print("  🟡 " + s)
        print("-" * 72)
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(RED), len(YELLOW)))
    return 1 if RED else 0


# ---------------------------------------------------------------- H10
def h10_knowledge_numbering(root):
    """查知识库章节号 / 条目号 / 累计声明的一致性。

    2026-11-08 第四十九轮首跑归因（写进翻车库 170）：
    - 初版把所有 `^## 中文数字、` 当章节号 → 把两轮拉片复盘的**文内小节**
      「一、二…六」也算进去，6 条全是误报。→ 收窄为**只认带「累计 N 条」的实证章节**。
    - 初版只扫 `^157. `，漏掉并发段用的 `### 157.` 三级标题 → **真冲突没抓到**。
      → 两种格式都扫。
    - 真冲突：`## 二十四` 出现 2 次；条目 157/158/159 各出现 2 次；
      累计声明 159 / 163 / 170 三个口径。
    **只报黄不重编**：重编既有条目会断掉写进别处的引用，须人工决定。
    """
    from collections import Counter
    kb = root / "ai-director-craft" / "references" / "翻车实证库.md"
    if not kb.exists():
        note("[H10] SKIP：本技能树无翻车实证库，不判编号一致性（SKIP ≠ PASS）")
        return 0
    t = read(kb)
    # 只认「实证章节」：标题里带「累计 N 条」
    heads = re.findall(r"^## ([\u4e00-\u9fff]+)、[^\n]*?累计\s*(\d+)\s*条", t, re.M)
    secs = [h[0] for h in heads]
    dup_sec = [k for k, v in Counter(secs).items() if v > 1]
    # 条目号两种体例都要认
    nums = re.findall(r"^(\d{3})\. ", t, re.M) + re.findall(r"^### (\d{3})\. ", t, re.M)
    dup_num = [k for k, v in Counter(nums).items() if v > 1]
    declared = [int(h[1]) for h in heads]
    STATS["H10_sections"] = len(heads)
    STATS["H10_items"] = len(nums)
    STATS["H10_dup_sections"] = len(dup_sec)
    STATS["H10_dup_items"] = len(dup_num)
    STATS["H10_ledgered"] = 0
    for s in dup_sec:
        key = "sec:%s" % s
        if key in KNOWN_NUMBERING_CONFLICTS:
            STATS["H10_ledgered"] += 1
            note("[H10-台账] 已知撞号 `%s`：%s" % (key, KNOWN_NUMBERING_CONFLICTS[key]))
        else:
            add_red("[H10] **新增**章节号撞号 `## %s` 出现 %d 次 —— 不在台账里，必须立刻处理"
                    % (s, Counter(secs)[s]))
    for n in sorted(dup_num):
        key = "item:%s" % n
        if key in KNOWN_NUMBERING_CONFLICTS:
            STATS["H10_ledgered"] += 1
            note("[H10-台账] 已知撞号 `%s`：%s" % (key, KNOWN_NUMBERING_CONFLICTS[key]))
        else:
            add_red("[H10] **新增**条目号撞号 `%s.` 出现 %d 次 —— 不在台账里，必须立刻处理"
                    % (n, Counter(nums)[n]))
    if declared != sorted(declared):
        add_red("[H10] 各段「累计 N 条」声明非单调递增 %s —— 同一本账出现多个新口径"
                % declared)
    return 0  # 台账不拦；新撞号走红灯


# ---------------------------------------------------------------- H11
def h11_known_conflict_ledger(root):
    """已知冲突台账自身不许烂掉：条数锁死 / 理由齐全 / 条目不过期。

    2026-11-09：上一轮把 4 条真冲突永久挂黄，结果全库体检永远不能全绿。
    本轮改成台账后，必须防三种退化：① 偷偷加条目把新冲突洗白；
    ② 理由被清空（等于无检索键的放行）；③ 人工统一了冲突却没删台账（假账）。
    """
    from collections import Counter
    bad = 0
    STATS["H11_ledger"] = len(KNOWN_NUMBERING_CONFLICTS)
    if len(KNOWN_NUMBERING_CONFLICTS) != KNOWN_CONFLICT_CAP:
        add_red("[H11] 已知冲突台账 %d 条 ≠ 锁定 %d 条 —— 不许静默长大/缩小"
                % (len(KNOWN_NUMBERING_CONFLICTS), KNOWN_CONFLICT_CAP))
        bad += 1
    for k, why in KNOWN_NUMBERING_CONFLICTS.items():
        if not why or len(why) < 8:
            add_red("[H11] 台账条目 `%s` 没写足理由 —— 不许静默放宽" % k)
            bad += 1
    kb = root / "ai-director-craft" / "references" / "翻车实证库.md"
    if not kb.exists():
        note("[H11] SKIP：本技能树无翻车实证库，不判台账新鲜度（SKIP ≠ PASS）")
        return bad
    t = read(kb)
    # 台账绑定的是**这一本**翻车库：用编号指纹确认，避免把 mini 自检夹具
    # （或别的项目同名文件）误判成「台账过期」。
    if "二十四" not in t and not any(x in t for x in ("157.", "158.", "159.")):
        note("[H11] SKIP：该知识库不含台账编号（非同一本账），不判新鲜度")
        return bad
    heads = re.findall(r"^## ([\u4e00-\u9fff]+)、[^\n]*?累计\s*(\d+)\s*条", t, re.M)
    secs = [h[0] for h in heads]
    dup_sec = {k for k, v in Counter(secs).items() if v > 1}
    nums = re.findall(r"^(\d{3})\. ", t, re.M) + re.findall(r"^### (\d{3})\. ", t, re.M)
    dup_num = {k for k, v in Counter(nums).items() if v > 1}
    for k in KNOWN_NUMBERING_CONFLICTS:
        if k.startswith("sec:") and k[4:] not in dup_sec:
            add_red("[H11] 台账 `%s` 已过期：撞号不再存在，人工统一后必须同步删台账" % k)
            bad += 1
        if k.startswith("item:") and k[5:] not in dup_num:
            add_red("[H11] 台账 `%s` 已过期：撞号不再存在，人工统一后必须同步删台账" % k)
            bad += 1
    return bad


# ------------------------------------------------------------------ selftest
def selftest():
    """临时 mini 技能树：基线必须**真全绿**，注入要抓、退化要漏、还原要抓回。

    2026-11-08 首版假绿复盘（写进翻车库）：初版基线自己报 2 红，
    而断言只检查「expect 标签都在」→ 空 expect 恒 PASS；
    退化测试又因 CHECKS 缓存函数对象而根本没生效 → 12/12 全是假绿。
    修法：① 基线断言红黄都为 0 ② CHECKS 动态解析 ③ 增加 forbid 断言。
    """
    root = Path(tempfile.mkdtemp(prefix="skill_health_"))
    ok, fail = 0, 0

    def build(with_front=True, broken_py=False, index_full=True, bad_cmd=False,
              reg_ghost=False, orphan=False, kb_conflict=False):
        shutil.rmtree(root, ignore_errors=True)
        root.mkdir(parents=True)
        for s in ["alpha", "beta"]:
            d = root / s; (d / "scripts").mkdir(parents=True); (d / "references").mkdir()
            fm = "---\nname: %s\ndescription: demo\n---\n\n" % s if with_front else "# no frontmatter\n"
            (d / "SKILL.md").write_text(fm + "# demo\n\n`python scripts/checker.py`\n", encoding="utf-8")
            checker = "\n".join([
                "# -*- coding: utf-8 -*-", "import sys", "args = sys.argv[1:]",
                "if '--selftest' in args:", "    print('SELFTEST PASS'); sys.exit(0)",
                "print('RESULT_RED=0')",
            ]) + "\n"
            if broken_py:
                checker = "def broken(:\n"
            (d / "scripts" / "checker.py").write_text(checker, encoding="utf-8")
        ad = root / "alpha" / "references"
        (ad / "doc_a.md").write_text("# a\n", encoding="utf-8")
        (ad / "doc_b.md").write_text("# b\n", encoding="utf-8")
        rows = ("| `doc_a.md` | KEEP |\n| `doc_b.md` | KEEP |\n" if index_full
                else "| `doc_a.md` | KEEP |\n")
        (ad / "INDEX.md").write_text(
            "# 索引（3 篇含本索引 · 1 簇）\n\n## C1 · demo\n| 文档 | 状态 |\n|---|---|\n" + rows,
            encoding="utf-8")
        pl = root / "short-drama-pipeline"; (pl / "scripts").mkdir(parents=True)
        # H9 白名单要求 route.py 存在
        (pl / "scripts" / "route.py").write_text("x=1\n", encoding="utf-8")
        reg = {"skills": ["checker.py"] + (["ghost.py"] if reg_ghost else [])}
        (pl / "registry.json").write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")
        # H9 会核对自检白名单里的每个脚本都存在；H7 会查它们有没有被文档提到。
        # 夹具按真库形态造齐，避免「测试树不完整」被误当成判据缺陷。
        for stub in SELFTEST_CMD_OVERRIDE:
            (pl / "scripts" / stub).write_text("x=1\n", encoding="utf-8")
        (pl / "SKILL.md").write_text(
            "---\nname: pipeline\ndescription: demo\n---\n\n" +
            " ".join("`scripts/%s`" % k for k in SELFTEST_CMD_OVERRIDE) + "\n",
            encoding="utf-8")
        if bad_cmd:
            (root / "alpha" / "SKILL.md").write_text(
                "---\nname: alpha\ndescription: demo\n---\n\n`python nonexistent.py`\n",
                encoding="utf-8")
        if orphan:
            (root / "beta" / "scripts" / "lonely.py").write_text("x=1\n", encoding="utf-8")
        if kb_conflict:
            kr = root / "ai-director-craft" / "references"; kr.mkdir(parents=True, exist_ok=True)
            (kr / "翻车实证库.md").write_text(
                "## 一、甲实证（累计 3 条）\n1. a\n2. b\n3. c\n\n"
                "## 一、乙实证（累计 6 条）\n### 1. d\n### 2. e\n### 3. f\n",
                encoding="utf-8")
        return root

    def scan(label, expect=(), forbid=()):
        nonlocal ok, fail
        RED.clear(); YELLOW.clear(); NOTES.clear(); STATS.clear()
        tags = run_checks(root)
        good = all(x in tags for x in expect) and all(x not in tags for x in forbid)
        # 无 expect/forbid 的基线必须**真全绿**（这是初版假绿的直接修补）
        if not expect and not forbid:
            good = good and len(RED) == 0 and len(YELLOW) == 0
        print("  %-40s 红%d 黄%d %-34s %s" %
              (label, len(RED), len(YELLOW), str(sorted(tags)), "PASS" if good else "FAIL"))
        if good: ok += 1
        else: fail += 1
        return tags

    print("=== A 基线（必须真全绿） ===")
    build(); scan("好库（应 0红0黄，H10 无库则 SKIP）")

    print("\n=== B 注入缺陷（应抓，且只抓对应项） ===")
    build(with_front=False); scan("去 frontmatter → H1", ("[H1]",))
    build(broken_py=True);   scan("语法错脚本 → H2", ("[H2]",))
    build(index_full=False); scan("INDEX 漏登记 → H5", ("[H5]",))
    build(bad_cmd=True);     scan("裸命令指向不存在 → H4", ("[H4]",))
    build(reg_ghost=True);   scan("registry 幽灵脚本 → H6", ("[H6]",))
    build(orphan=True);      scan("悬空脚本 → H7", ("[H7]",))
    build(kb_conflict=True); scan("知识库章节/条目撞号 → H10", ("[H10]",))

    print("\n=== C 正向判据 H4：退化应漏 / 还原应抓回 ===")
    build(bad_cmd=True)
    orig = globals()["h4_command_refs"]
    globals()["h4_command_refs"] = lambda r: 0
    scan("H4 no-op → 必须漏 [H4]", forbid=("[H4]",))
    globals()["h4_command_refs"] = orig
    scan("还原 H4 → 抓回", expect=("[H4]",))

    print("\n=== D 反向判据 H5：清空登记应报满 / 还原复绿 ===")
    build()
    real_read = globals()["read"]
    globals()["read"] = lambda p: (
        "# 索引（3 篇含本索引 · 1 簇）\n\n## C1\n| 文档 |\n|---|\n"
        if str(p).endswith("INDEX.md") else real_read(p))
    scan("INDEX 清空 → 报 [H5]", expect=("[H5]",))
    globals()["read"] = real_read
    scan("还原 → 复绿")

    print("\n=== E 白名单不许静默长大 ===")
    orig_wl = dict(INDEX_GHOST_ALLOW)
    INDEX_GHOST_ALLOW["随便一个文件.md"] = ""
    scan("加无理由白名单 → H9", expect=("[H9]",))
    INDEX_GHOST_ALLOW.clear(); INDEX_GHOST_ALLOW.update(orig_wl)

    print("\n=== F 已知冲突台账 H11：不长大 / 不放宽 / 新撞号必红 ===")
    build()
    orig_ledger = dict(KNOWN_NUMBERING_CONFLICTS)
    KNOWN_NUMBERING_CONFLICTS["item:999"] = "随便加一条把新冲突洗白"
    scan("台账多一条 → H11", expect=("[H11]",))
    KNOWN_NUMBERING_CONFLICTS.clear(); KNOWN_NUMBERING_CONFLICTS.update(orig_ledger)
    KNOWN_NUMBERING_CONFLICTS["sec:二十四"] = ""
    scan("台账理由被清空 → H11", expect=("[H11]",))
    KNOWN_NUMBERING_CONFLICTS.clear(); KNOWN_NUMBERING_CONFLICTS.update(orig_ledger)
    scan("还原台账 → 复绿")
    # H10 从「黄」升「红」：新撞号必须落在 RED 里，不能只挂台账 NOTE
    build(kb_conflict=True)
    RED.clear(); YELLOW.clear(); NOTES.clear(); STATS.clear()
    run_checks(root)
    is_red = any(s.startswith("[H10]") for s in RED)
    print("  %-40s %s" % ("新增撞号 → H10 必须红灯（非黄）", "PASS" if is_red else "FAIL"))
    if is_red:
        ok += 1
    else:
        fail += 1

    shutil.rmtree(root, ignore_errors=True)
    print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (0 if fail == 0 else 1, 0))
    return 0 if fail == 0 else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="全技能体检器（只读）")
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--quick", action="store_true", help="跳过 H3 批量自检")
    ap.add_argument("--json", action="store_true", help="结构化输出")
    ap.add_argument("--selftest", action="store_true", help="判据双向反向验证")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    root = Path(a.root)
    if not (root / "ai-director-craft" / "SKILL.md").exists() and not a.json:
        print("⏭️  [体例不匹配] %s 不像技能库根目录（缺 ai-director-craft/SKILL.md）→ SKIP，不是 PASS" % root)
        return 2
    if a.json:
        RED.clear(); YELLOW.clear(); NOTES.clear(); STATS.clear()
        run_checks(root)
        if not a.quick:
            h3_selftests(root)
        print(json.dumps({"root": str(root), "red": RED, "yellow": YELLOW,
                          "notes": NOTES, "stats": STATS}, ensure_ascii=False, indent=2))
        return 1 if RED else 0
    return run_all(root, quick=a.quick)


if __name__ == "__main__":
    sys.exit(main())
