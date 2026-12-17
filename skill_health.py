# -*- coding: utf-8 -*-
"""全技能体检器 · skill_health.py（2026-11-08 第四十九轮 · 跨技能元守卫）

放在 `~/.workbuddy/skills/` 根，**不属于任何一个技能**，因为它查的是技能之间的关系。

## 为什么要有它（本次审计逼出来的）

全库规模见每次运行的 STATS（H1/H2/H5），**不在注释里写死数字**（2026-11-11 实测
已从上轮的 303 篇 md / 88 py 涨到 333 篇 / 97 py，写死即过期）。
单点检查器一大堆，但**没有任何一个入口会定期查「技能库本身」**：
- 上一轮刚修过 `INDEX.md` 是「唯一地图」，这轮又查出 **11 篇未登记** —— 修的是「点」，没修「面」；
- `role-prompt-craft/SKILL.md` 把项目级脚本写成技能内裸命令，藏了很久没人发现（2026-11-10 已根治：脚本+词库收编进技能内、改 `__file__` 定位，H4 现应保持 0 红）；
- 一批高频核心门禁（check_h3.py / 镜头机检.py / 流水线.py …）**全无自检入口**，
  改坏了没有任何自动测试会报警（与「修误报造出假绿」同族风险）。

→ **元短板：所有单点修复都会复发，因为没有常驻的全库核对。**

**2026-11-11 第二轮修订（用户「技能库是不是太多/有无负累」审计）**：
上一版 `RESULT_RED=0 YELLOW=0`，但人工审计查出 H5 只扫顶层、H7 把说明性提及当有效引用、
H8 带门槛且不拦新增、H3 不递归 tests/ —— **全绿是假绿**。本轮不改判据数量，只修口径与极性，
并在 `--selftest` 里为每处新口径补「注入要抓 / 退化要漏 / 还原复绿」的反向验证。

## 十一项检查

| ID | 查什么 | 极性 | 级别 |
|---|---|---|---|
| H1 | SKILL.md frontmatter（name/description） | 缺失触发 | 红 |
| H2 | 全量 .py 内存编译（不写 __pycache__） | 命中触发 | 红 |
| H3 | 自检入口批量实跑（**递归 scripts/**，含 tests/） | 命中触发 | 红 |
| H4 | 主链**可执行命令**引用的脚本是否存在 | 缺失触发 | 红 |
| H5 | INDEX 唯一地图**递归**覆盖率 + 数字双口径实算 | 缺失触发 | 黄（漏登记/目录无登记）/ 红（数字矛盾） |
| H6 | registry / 格式契约 / 统一入口 三方一致性 | 缺失触发 | 红 |
| H7 | 悬空脚本（区分接线源 vs 仅说明性提及，递归 tests/） | 缺失触发 | 黄 |
| H8 | 核心门禁自检缺口：已有挂台账 / **新增报红** / 过期报红 | 命中触发 | 台账 / 红 |
| H9 | 白名单自检（白名单不能偷偷长大） | 命中触发 | 红 |
| H10 | 知识库撞号：已登记走台账 / **新撞号报红** | 命中触发 | 台账 / 红 |
| H11 | 已知冲突台账（含 H8 门禁台账）：条数锁死、理由齐全、不过期 | 缺失触发 | 红 |
| H12 | 技能接线覆盖：每个登记技能至少进一条 TASKS 链（或显式标 ondemand 说明理由） | 缺失触发 | 红 |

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

# 2026-11-18：H3 自检的解释器兜底。体检器可能被系统 python 拉起（无 numpy 等第三方依赖），
# 而个别自检脚本（逐帧探针/生成后体检）依赖 numpy。遇到 ModuleNotFoundError 时用带依赖的
# WorkBuddy python 重跑一次：重跑 PASS = 环境问题（记 note），仍失败 = 脚本真红。
# 只作为「依赖缺失时的兜底」，不改变正常路径的解释器选择。
FALLBACK_PY = Path.home() / ".workbuddy" / "binaries" / "python" / "envs" / "default" / "Scripts" / "python.exe"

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
    "run_tests.py": ("", "forest-laoli-h3/scripts/tests/ 下，无参数即跑 29 个 H3 lint 用例；H3 递归后纳入实跑"),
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

# (f) H8 核心门禁自检缺口台账（2026-11-11 全库审计基线 31 条；2026-11-12 出账 1 条）
# 判据：无自检入口（_selftest_arg(p) is None）＋ 有 ≥2 处红黄判据 ＋ 文件名出现在主链登记源。
# 与 H10 同款「显式挂账」：已有缺口照常打印 NOTE（不隐瞒、不拦），
# 任何**新增**的核心门禁无自检立刻报红；补了自检必须同步删台账（否则报「台账过期」）。
# 条数由 KNOWN_GATE_CAP 锁死、H11 校验，不许静默长大来洗白新缺口。
KNOWN_GATE_GAPS = set()   # 2026-11-12 第八批：hook_体检注入 + 剧本转站位骨架 出账 → 台账清零
KNOWN_GATE_CAP = 0        # 清零后任何新增核心门禁无自检立刻报红，不再有「既有债」缓冲

# (c) H8 非门禁白名单：**不是欠债，是本来就不是判据**。每条必须写清理由，
#     防止拿它当橡皮擦把真缺口洗成"不是门禁"。
#     进这里的条件：无红黄判据、无 PASS/FAIL 语义、失败靠异常/HTTP 状态自然退出。
H8_NOT_GATES = {
    'minimax/scripts/minimax_image.py':
        'MiniMax 图像 API 调用器：无判据；失败走 HTTP/SystemExit，产出空缺由 asset_manifest_check 的 K4 兜',
    'minimax/scripts/minimax_video.py':
        'MiniMax 视频 API 调用器：无判据；轮询失败/超时/无 download_url 均 SystemExit',
}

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
            # 2026-11-24 补第四种写法：`sys.argv[1] in ("selftest", "--selftest")`
            # 原三条只覆盖「flag 在左」，把这种合法入口判成「无自检」——
            # 出片前对账机检.py 因此被 H8 误报「新增门禁无自检」（实跑 --selftest 是 PASS 的）。
            re.search(r"sys\.argv\[1\]\s+in\s*\([^)]{0,200}?['\"]%s['\"]" % re.escape(flag), t) or
            re.search(r"a\.%s\b" % re.escape(flag.lstrip("-").replace("-", "_")), t)
        ):
            return flag
    return None


def h3_selftests(root, quick=False):
    # 2026-11-11：改为递归。此前只扫 */scripts/*.py，
    # forest-laoli-h3/scripts/tests/run_tests.py 的 29 个用例从未被库级体检实跑（假绿）。
    pys = sorted(p for p in root.glob("*/scripts/**/*.py") if "__pycache__" not in str(p))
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
            # 依赖缺失兜底：用体检器自身解释器跑若缺第三方库（numpy 等），
            # 换带依赖的 WorkBuddy python 重跑；通过=环境问题记 note，不制造假红。
            if r.returncode != 0 and "ModuleNotFoundError" in err and FALLBACK_PY.exists():
                try:
                    r2 = subprocess.run([str(FALLBACK_PY), str(p)] + ([arg] if arg else []),
                                        capture_output=True, text=True,
                                        encoding="utf-8", errors="replace", timeout=30)
                    if r2.returncode == 0:
                        note("[H3] %s 自检在兜底解释器下 PASS（体检器解释器缺依赖，非脚本缺陷）" % p.name)
                        continue
                    err = (r2.stderr or err).strip()
                    r = r2  # 重跑仍失败 → 用重跑结果报真红
                except Exception as e2:
                    note("[H3] %s 兜底解释器重跑失败 %s（保留原判）" % (p.name, e2))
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
    → 换一棵技能树就报「唯一地图不存在」（假红）。唯一地图是**每个技能各自一份**。
    2026-11-11 修订（全库审计逼出来的三处假绿）：
      ① **递归**：原只扫 `references/*.md`，子目录 35 篇永远进不了「唯一地图」，
         而 INDEX 又自称「全部文档的唯一地图」→ 覆盖率 141/141 是假绿。
         现改 rglob；顶层仍要求逐名登记，子目录允许**目录级登记**
         （INDEX 里出现目录名且附近有「子目录 / N 份 / 目录」标注），两者都不满足才报黄。
      ② **数字双口径**：除头部「N 篇含本索引」，正文「别通读全部 N 篇」这类第二口径
         也按实算校验，防止同一文件 142 / 139 / 177 三个数字互相打架。
      ③ **适用单位对齐**：real = 递归后全部 md（含 INDEX 自己），与「全部文档」同义。
      极性不变：漏登记报黄，数字矛盾报红。
    """
    idxs = sorted(root.glob("*/references/INDEX.md"))
    if not idxs:
        add_red("[H5] 全库找不到任何 `*/references/INDEX.md`（唯一地图缺失）")
        return 1
    bad, total, registered, nested, dirlevel = 0, 0, 0, 0, 0
    for idx in idxs:
        tag = idx.parent.parent.name
        t = read(idx)
        base = idx.parent
        all_md = [p for p in base.rglob("*.md") if "__pycache__" not in str(p)]
        top = sorted(p for p in all_md if p.parent == base and p.name != "INDEX.md")
        sub = sorted(p for p in all_md if p.parent != base and p.name != "INDEX.md")
        nested += len(sub)
        dirs = sorted({p.parent.name for p in sub})
        # 目录级登记：目录名出现在 INDEX，且紧邻上下文含「子目录 / N 份 / 目录」
        registered_dirs = set()
        for d in dirs:
            for m in re.finditer(re.escape(d), t):
                if re.search(r"子目录|\d+\s*份|目录", t[m.start():m.start() + 60]):
                    registered_dirs.add(d)
                    break
        dirlevel += len(registered_dirs)
        mentioned = set(os.path.basename(x) for x in re.findall(r"`([^`\n]+\.md)`", t))
        missing = [p.name for p in top if p.name not in mentioned]
        missing += [str(p.relative_to(base)).replace("\\", "/") for p in sub
                    if p.parent.name not in registered_dirs and p.name not in mentioned]
        for d in dirs:
            if d not in registered_dirs:
                add_yellow("[H5] %s/INDEX.md 子目录 `%s/` 无目录级登记 —— %d 篇按图找不到"
                           % (tag, d, sum(1 for p in sub if p.parent.name == d)))
        ghosts = sorted(mentioned - set(p.name for p in all_md) - set(INDEX_GHOST_ALLOW))
        total += len(top) + len(sub)
        registered += len(top) + len(sub) - len(missing)
        for m in missing:
            add_yellow("[H5] %s/INDEX.md 未登记 `%s` —— 按图找不到＝等于没入库" % (tag, m))
        for g in ghosts:
            add_red("[H5] %s/INDEX.md 提到 `%s` 但磁盘没有，且不在合规标注白名单" % (tag, g))
            bad += 1
        real = len(all_md)  # 含 INDEX 自己
        head = t.split("\n")[0]
        m = re.search(r"（(\d+)\s*篇", head)
        declared = int(m.group(1)) if m else -1
        if declared != real:
            add_red("[H5] %s/INDEX.md 头部声明 %d 篇，递归实算 %d 篇（含本索引，含子目录）"
                    % (tag, declared, real))
            bad += 1
        # 第二口径：正文里「全部 N 篇 / 共 N 篇」也必须与实算一致
        for mm in re.finditer(r"(?:全部|共)\s*(\d+)\s*篇", t):
            n = int(mm.group(1))
            if n != real:
                add_red("[H5] %s/INDEX.md 第二口径「%d 篇」与递归实算 %d 篇矛盾（同一张图不许两个数字）"
                        % (tag, n, real))
                bad += 1
    STATS["H5_refs"] = total
    STATS["H5_registered"] = registered
    STATS["H5_nested"] = nested
    STATS["H5_dir_registered"] = dirlevel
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
    """悬空脚本判定（2026-11-11 收紧口径）。

    旧判据把 `*/references/*.md` 的说明性提及也算「有效引用」→
    `sd_core.py` 只在说明文档被提到就判绿，接线缺失被吃掉（假绿）。
    现分两类源：
      · **接线源** = SKILL.md / SCOPE.md / registry.json / scripts/**/*.py（可执行或登记）
      · **说明源** = references/**/*.md（只证明「有人写过它」，不证明「有人调它」）
    只出现在说明源 → 报「仅说明性提及」黄；两类都没有 → 报「完全悬空」黄。
    同时递归 scripts 子目录，不再漏 tests/。悬空仍报黄不拦（避免把既有债变成永久红灯）。
    """
    wire, prose = "", ""
    for pat in ["*/SKILL.md", "*/SCOPE.md", "*/registry.json", "*/scripts/**/*.py"]:
        for p in root.glob(pat):
            if "__pycache__" not in str(p):
                wire += read(p)
    for p in root.glob("*/references/**/*.md"):
        if "__pycache__" not in str(p):
            prose += read(p)
    orphans, mention_only = [], []
    for p in sorted(root.glob("*/scripts/**/*.py")):
        if "__pycache__" in str(p) or p.name.startswith("_"):
            continue
        rel = str(p.relative_to(root)).replace("\\", "/")
        if p.name in wire:
            continue
        if p.name in prose:
            mention_only.append(rel)
        else:
            orphans.append(rel)
    STATS["H7_orphans"] = len(orphans)
    STATS["H7_mention_only"] = len(mention_only)
    for o in orphans:
        add_yellow("[H7] 完全悬空脚本 %s —— 接线源与说明源都没有它" % o)
    for o in mention_only:
        add_yellow("[H7] 仅说明性提及 %s —— references 里写过，但没有任何 SKILL/契约/脚本调用它" % o)
    return 0  # 悬空报黄不拦


# ---------------------------------------------------------------- H8
def _external_test_covers(p, root):
    """外部回归测试覆盖 = 有自检（2026-11-12 口径修正）。

    旧 H8 只认脚本自带 `--selftest`，于是 `h3_lint.py`（42 处判据、29 个用例
    全在 run_tests.py 里、H3 每次库级体检都实跑）被算成「无自检」：台账虚高
    一条，还会逼人给它塞一个只 print PASS 的空壳入口 —— 那是新假绿。
    判据收紧为三条**同时**成立，任一不满足就不出账：
      ① 测试文件在 tests/ 目录下（不是正文里随便提一句）；
      ② 测试文件本身是 H3 会实跑的自检入口（「有测试但从不跑」仍是假绿）；
      ③ 测试文件点名 `<被检脚本名>.py`（精确到扩展名）。
    """
    for t in root.glob("*/scripts/**/*.py"):
        st = str(t).replace("\\", "/")
        if "__pycache__" in st or t == p or "/tests/" not in st:
            continue
        if _selftest_arg(t) is None:
            continue
        if p.name in read(t):
            return t.name
    return ""


def h8_gate_selftest_gap(root):
    """核心门禁自检缺口（2026-11-11：显式台账 + 新增报红，沿用 H10 成熟做法）。

    旧判据三处假绿：
      ① `if _selftest_arg(p)` 把返回 `""`（无参数自检，如 回归.py）误算成「无自检」；
      ② `hits >= 3` 门槛漏掉纯编排门禁（一键体检.py / 流水线.py）；
      ③ 只挂一条汇总黄，新增缺口也不拦，黄灯逐渐变背景噪音。
    新判据：无自检（`is None`）＋ ≥2 处红黄判据 ＋ 文件名出现在主链登记源 ＝ 核心门禁。
    已有 31 条逐条打印 NOTE 台账（不隐瞒、不拦）；**任何新增一律红灯**；
    台账条目若已补自检或不再接线 → 报「台账过期」，逼人工同步删，不许留假账。
    """
    wire = ""
    for pat in ["*/SKILL.md", "*/SCOPE.md", "*/registry.json", "*/scripts/*.py"]:
        for p in root.glob(pat):
            if "__pycache__" not in str(p):
                wire += read(p)
    gate_re = re.compile(r"add_red|RED\.append|红\)|add_yellow|YELLOW\.append|FAIL|result_red|RESULT_RED", re.I)
    gaps = []
    covered = []
    for p in sorted(root.glob("*/scripts/*.py")):
        if "__pycache__" in str(p) or p.name.startswith(H8_SKIP_PREFIX):
            continue
        rel = str(p.relative_to(root)).replace("\\", "/")
        if rel in H8_NOT_GATES:
            note("[H8-非门禁] %-52s %s" % (rel, H8_NOT_GATES[rel]))
            continue
        if _selftest_arg(p) is not None:   # 修正："" 是合法「无参数自检」，不是没有
            continue
        cover = _external_test_covers(p, root)
        if cover:                          # 有实跑的外部回归覆盖，直接出账
            covered.append((p.name, cover))
            continue
        t = read(p)
        hits = len(gate_re.findall(t))
        if hits < 2 or p.name not in wire:
            continue
        gaps.append((str(p.relative_to(root)).replace("\\", "/"), hits))
    names = {n for n, _ in gaps}
    new = sorted(names - KNOWN_GATE_GAPS)
    stale = sorted(KNOWN_GATE_GAPS - names)
    STATS["H8_gate_gaps"] = len(gaps)
    STATS["H8_ledger"] = len(KNOWN_GATE_GAPS)
    STATS["H8_covered_by_tests"] = len(covered)
    for n, t in covered:
        note("[H8-覆盖] %-30s 由 %s 回归覆盖（H3 实跑，非空壳）" % (n, t))
    for n, h in gaps:
        note("[H8-台账] 无自检 %-56s %2d 处判据（既有债，待补 --selftest）" % (n, h))
    for n in new:
        add_red("[H8] **新增**核心门禁无自检 `%s` —— 不在台账里，必须补 --selftest" % n)
    for n in stale:
        add_red("[H8] 台账 `%s` 已过期：已有自检或不再接线，人工修复后须同步删台账" % n)
    return 0


# ---------------------------------------------------------------- H9
def h9_whitelist(root):
    bad = 0
    for k, v in SELFTEST_CMD_OVERRIDE.items():
        # 2026-11-11：H3 已递归，白名单存在性检查也必须递归，否则 run_tests.py 会假红
        found = [p for p in list(root.glob("*/scripts/" + k)) + list(root.glob("*/scripts/**/" + k))
                 if "__pycache__" not in str(p)]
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


# ---------------------------------------------------------------- H12
# 2026-12-13 新增：技能「登记了却不在任何 TASKS 链」= 用不上，注册对齐假绿。
# 每个登记技能必须至少进 route.py 的一条 TASKS 链；确需手动调的，写进白名单+理由。
TASK_CHAIN_UNWIRED_ALLOW = {
    # 'skill-dir': '理由（≥8 字，防静默放宽）'
}

def h12_task_chain_wiring(root):
    import json as _json
    import re as _re
    bad = 0
    route = root / "short-drama-pipeline" / "scripts" / "route.py"
    reg = root / "short-drama-pipeline" / "registry.json"
    if not route.exists() or not reg.exists():
        add_red("[H12] route.py / registry.json 缺失，无法判技能接线")
        return 1
    src = read(route)
    m = _re.search(r"TASKS\s*=\s*\{(.*?)\n\}", src, _re.S)
    if not m:
        add_red("[H12] route.py 找不到 TASKS 定义，无法判接线")
        return 1
    wired = set(_re.findall(r'\("([^"]+)",', m.group(1)))
    try:
        skills = _json.loads(read(reg)).get("skills", [])
    except Exception as e:
        add_red("[H12] registry.json 解析失败：%s" % e)
        return 1
    for sk in skills:
        d = sk.get("dir", "")
        if d in wired or d in TASK_CHAIN_UNWIRED_ALLOW:
            continue
        add_red("[H12] 技能 `%s` 已登记但不在任何 TASKS 链——创作时不会被加载（登记假绿）" % d)
        bad += 1
    for d, why in TASK_CHAIN_UNWIRED_ALLOW.items():
        if not why or len(why) < 8:
            add_red("[H12] 免接线白名单 `%s` 没写理由——不许静默放宽" % d)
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
    ("H12 技能接线覆盖", "h12_task_chain_wiring"),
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
    STATS["H11_gate_ledger"] = len(KNOWN_GATE_GAPS)
    if len(KNOWN_GATE_GAPS) != KNOWN_GATE_CAP:
        add_red("[H11] 门禁自检台账 %d 条 ≠ 锁定 %d 条 —— 不许静默长大来洗白新缺口"
                % (len(KNOWN_GATE_GAPS), KNOWN_GATE_CAP))
        bad += 1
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
              reg_ghost=False, orphan=False, kb_conflict=False,
              subdoc_unregistered=False, subdoc_registered=False,
              mention_only=False, gate_no_selftest=False, gate_cover=None,
              tests_subdir=False):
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
        # 2026-11-11：子目录 md 夹具，验证 H5 递归 + 目录级登记
        if subdoc_unregistered or subdoc_registered:
            (ad / "sub").mkdir(exist_ok=True)
            (ad / "sub" / "extra.md").write_text("# extra\n", encoding="utf-8")
        # 头部数字按磁盘实算（夹具自己也遵守「数字不许写死」）
        n_docs = len([p for p in ad.rglob("*.md")]) + 1  # +1 = 即将写入的 INDEX.md
        idx = ("# 索引（%d 篇含本索引 · 1 簇）\n\n## C1 · demo\n| 文档 | 状态 |\n|---|---|\n" % n_docs) + rows
        if subdoc_registered:
            idx += "\n> 子目录 `sub/` 1 份（目录级登记，不逐名反引）\n"
        (ad / "INDEX.md").write_text(idx, encoding="utf-8")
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
        if mention_only:
            # 只在 references 的说明文档里被提到，接线源里没有它 → H7 应报「仅说明性提及」
            (root / "beta" / "references" / "note.md").write_text(
                "# note\n\n见 `lonely2.py` 的说明（这不是调用）\n", encoding="utf-8")
            (root / "beta" / "scripts" / "lonely2.py").write_text("x=1\n", encoding="utf-8")
        if gate_no_selftest or gate_cover:
            # 有红黄判据 + 无自检 + 被主链登记 → H8 要么报「新增门禁无自检」，
            # 要么在有**实跑的外部回归覆盖**时出账（2026-11-12 新口径）。
            (root / "alpha" / "scripts" / "new_gate.py").write_text(
                "add_red('x')\nadd_yellow('y')\n", encoding="utf-8")
            sk = root / "alpha" / "SKILL.md"
            sk.write_text(read(sk) + "\n`scripts/new_gate.py` 是门禁\n", encoding="utf-8")
        if gate_cover:
            td = root / "alpha" / "scripts" / "tests"
            td.mkdir(parents=True, exist_ok=True)
            if gate_cover == "real":
                # run_tests.py 在 SELFTEST_CMD_OVERRIDE 里 → 视为 H3 会实跑
                (td / "run_tests.py").write_text(
                    "LINT = 'new_gate.py'\nprint('SELFTEST PASS')\n", encoding="utf-8")
            else:
                # 有测试文件但从不实跑（无 --selftest、不在白名单）→ 仍是假绿
                (td / "check_gate.py").write_text(
                    "LINT = 'new_gate.py'\nprint('ok')\n", encoding="utf-8")
        if tests_subdir:
            td = root / "beta" / "scripts" / "tests"
            td.mkdir(parents=True, exist_ok=True)
            (td / "run_tests.py").write_text("print('SELFTEST PASS')\n", encoding="utf-8")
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

    # mini 树不是真库：31 条门禁台账在此不适用（判据适用单位要与稿子一致）。
    # 清空台账并把 CAP 同步归零；真库运行时沿用文件顶部那份 31 条。
    _orig_gaps = set(KNOWN_GATE_GAPS)
    _orig_cap = KNOWN_GATE_CAP
    KNOWN_GATE_GAPS.clear()
    globals()["KNOWN_GATE_CAP"] = 0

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
    build(subdoc_unregistered=True); scan("子目录 md 未登记 → H5 递归", ("[H5]",))
    build(subdoc_registered=True);   scan("子目录有目录级登记 → 复绿")
    build(mention_only=True);        scan("仅说明性提及、未接线 → H7", ("[H7]",))
    build(gate_no_selftest=True);    scan("新增门禁无自检 → H8 红", ("[H8]",))
    # 2026-11-12 新口径双向验证：实跑覆盖要出账，假覆盖（从不跑）仍要报红
    build(gate_cover="real");        scan("门禁有实跑回归覆盖 → H8 出账", (), ("[H8]",))
    build(gate_cover="unrun");       scan("有测试但从不跑 → 仍报 H8 红", ("[H8]",))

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

    print("\n=== G 门禁台账：显式挂号复绿 / 台账过期报红 ===")
    build(gate_no_selftest=True)
    KNOWN_GATE_GAPS.add("alpha/scripts/new_gate.py")
    globals()["KNOWN_GATE_CAP"] = 1
    scan("新缺口显式挂号 → 复绿（不隐瞒、不拦）")
    (root / "alpha" / "scripts" / "new_gate.py").unlink()
    scan("脚本已删但台账没删 → H8 过期红", ("[H8]",))
    KNOWN_GATE_GAPS.clear(); globals()["KNOWN_GATE_CAP"] = 0

    print("\n=== H H3 递归：子目录 tests/ 自检入口必须被发现 ===")
    build(); RED.clear(); YELLOW.clear(); NOTES.clear(); STATS.clear()
    h3_selftests(root, quick=True)
    base_n = STATS.get("H3_selftest_scripts", 0)
    build(tests_subdir=True); RED.clear(); YELLOW.clear(); NOTES.clear(); STATS.clear()
    h3_selftests(root, quick=True)
    plus_n = STATS.get("H3_selftest_scripts", 0)
    good = (plus_n == base_n + 1)
    print("  %-40s %s" % ("递归前后自检入口 %d → %d" % (base_n, plus_n), "PASS" if good else "FAIL"))
    if good: ok += 1
    else: fail += 1

    print("\n=== I H5 反向判据：no-op 应漏 / 还原应抓回 ===")
    build(subdoc_unregistered=True)
    orig5 = globals()["h5_index"]
    globals()["h5_index"] = lambda r: 0
    scan("H5 no-op → 必须漏 [H5]", forbid=("[H5]",))
    globals()["h5_index"] = orig5
    scan("还原 H5 → 抓回", expect=("[H5]",))

    # 还原真库台账（本进程即将退出，但别留脏全局给调用方）
    KNOWN_GATE_GAPS.clear(); KNOWN_GATE_GAPS.update(_orig_gaps)
    globals()["KNOWN_GATE_CAP"] = _orig_cap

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
