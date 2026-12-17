#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
接线覆盖机检.py —— 跨技能「阶段 ↔ 职责 ↔ 门禁」拓扑守卫（short-drama-pipeline）

## 为什么要有它（2026-11-09 第五十轮 · 全技能接线审计逼出来的）

上一轮补的是「技能库本身坏没坏」（skill_health.py 查单体：frontmatter / 编译 /
自检 / INDEX / 白名单）。但**没有一个入口查「它们有没有被接起来、各管哪一段」**：

  · drama_runner.FOLDERS 有 `0.5_扒剧` / `0_诊断` 两个目录，STAGES 里却没有
    对应阶段 → init 建空目录、next 永不提示、verify 永不跑，两个技能挂在注册表上却进不了线；
  · 两条编排链（drama_runner 闸门链 / 流水线.py 执行链）各调各的脚本，
    交集只有 5 个，谁漏了门没人知道；
  · 46 个会输出 RESULT_RED 的门禁型脚本，20 个没登记进 registry ——
    route.py --check 只看「登记过的」，于是看不出漏；
  · skill_health.py（元守卫）造出来之后没有 hook / CI 调它，等于查了也没人看。

→ **元短板：单体全绿 ≠ 链是通的。** 本守卫把「接线」变成可机检的字面事实。

## 八项判据（全部查拓扑，不查内容好坏）

| ID | 查什么 | 极性 |
|---|---|---|
| K0 | 每个 registry.checks 条目都有显式 role（gate/ondemand/selftest） | 缺失触发 |
| K1 | FOLDERS ↔ STAGES 双向一致（不许空目录 / 无目录阶段） | 差异触发 |
| K2 | 每个技能至少认领一个真实存在的阶段；每个阶段至少有一个认领技能 | 缺失触发 |
| K3 | 每个阶段有门禁：非 manual 必须 checks 非空；manual 空 checks 必须声明 manual_gate | 缺失触发 |
| K4 | role=gate 的检查器至少被一条编排链真调用 | 缺失触发 |
| K5 | 链上调用的脚本磁盘必须存在（防野指针） | 缺失触发 |
| K6 | 磁盘门禁型脚本（RESULT_RED + CLI）必须登记，例外须写理由且数量锁死 | 缺失触发 |
| K7 | 元守卫 skill_health.py 必须被编排链调用 + registry meta_gates 登记 | 缺失触发 |
| K8 | 两条编排链在 registry.chains 里声明 scope / owns_inputs，且唯一入口只有一个 | 缺失触发 |

判据极性提醒：K0/K2/K3/K4/K5/K6/K7/K8 都是**反向/缺失触发**——
把词表清空会「全部误杀」，把词表填满成万能匹配才会「漏报」。
`--selftest` 对每一条做「注入缺陷 → 抓 / 还原 → 抓回」双向验证，且基线必须**真全绿**。

## 用法

    python 接线覆盖机检.py                     # 全量，末行 RESULT_RED=N RESULT_YELLOW=M
    python 接线覆盖机检.py --json              # 结构化，供 hook / CI 消费
    python 接线覆盖机检.py --selftest          # 双向反向验证（临时镜像，不动真库）
    python 接线覆盖机检.py --root <技能树根目录>

退出码：0=无红  1=有红。**只读**：不修改任何技能文件（selftest 只写临时目录）。
"""
import argparse
import ast
import io
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parent.parent  # short-drama-pipeline/scripts → skills

RED, YELLOW, NOTES, STATS = [], [], [], {}

ROLES = ("gate", "ondemand", "selftest")
# 出现在链解析里的「占位名」不是野指针，是自检用例 / 文档里刻意用的反例
PLACEHOLDER = {"__不存在__.py", "不存在的检查器.py", "xxx.py"}
# 真调用链：只有这些链里的字符串代表「编排器真的会执行这个脚本」。
# 格式契约.CONTRACTS 与 registry.*_gates 是**声明**，不是执行 ——
# 把它们当可达，等于「登记了就算接上了」，正是本轮要治的假绿。
EXEC_CHAINS = ("drama_runner", "流水线", "一键体检", "二级分流")


def add_red(s):
    RED.append(s)


def add_yellow(s):
    YELLOW.append(s)


def note(s):
    NOTES.append(s)


def read(p):
    try:
        return io.open(str(p), encoding="utf-8", errors="ignore").read()
    except Exception:
        return ""


def script_names(txt):
    return set(re.findall(r"[\w\u4e00-\u9fff\-]+\.(?:py|mjs)", txt))


# ------------------------------------------------------------------ 解析层
def load_registry(root):
    p = root / "short-drama-pipeline" / "registry.json"
    try:
        return json.loads(read(p))
    except Exception as e:
        add_red("[K-1] registry.json 读不了 / 不是合法 JSON：%s" % e)
        return {}


def parse_runner(root):
    """AST 静态解析 drama_runner.py 的 FOLDERS / STAGES，不执行它的代码。

    用 importlib 会连真实 格式契约 一起载进来（selftest 临时镜像会串味），
    故只读语法树取字面量。
    """
    p = root / "short-drama-pipeline" / "scripts" / "drama_runner.py"
    src = read(p)
    if not src:
        add_red("[K-1] drama_runner.py 不存在或读不了")
        return {}, []
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        add_red("[K-1] drama_runner.py 语法错误：%s" % e)
        return {}, []
    out = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id in ("FOLDERS", "STAGES", "REQUIRED_CHECKERS"):
                try:
                    out[t.id] = ast.literal_eval(node.value)
                except Exception:
                    add_red("[K-1] drama_runner.%s 不是字面量，静态守卫读不出来" % t.id)
    return out.get("FOLDERS", {}), out.get("STAGES", [])


def block_after(src, marker, open_ch, close_ch):
    """取 `marker` 之后第一个配对括号块（含起止）。用于精确读 CHECKERS / CONTRACTS。"""
    i = src.find(marker)
    if i < 0:
        return ""
    j = src.find(open_ch, i)
    if j < 0:
        return ""
    depth = 0
    for k in range(j, len(src)):
        if src[k] == open_ch:
            depth += 1
        elif src[k] == close_ch:
            depth -= 1
            if depth == 0:
                return src[j:k + 1]
    return ""


def chain_scripts(root, stages, reg):
    """返回 {链名: {脚本名}}，只认**真调用**，不把 docstring 里的提及算进去（防假绿）。"""
    chains = {}

    # 链 1：drama_runner.STAGES —— 每条 check 元组的命令模板
    s = set()
    for st in stages:
        for chk in st.get("checks", []):
            if len(chk) > 1:
                s |= script_names(chk[1])
    chains["drama_runner"] = s

    # 链 2：流水线.py —— 所有 run()/run_comfy()/run_skill()/run_root() 参数里的 .py，
    #        以及 build 链里的 os.path.join(HERE, "xxx.py")。只认调用参数，不认 docstring。
    p = read(root / "ai-director-craft" / "scripts" / "流水线.py")
    calls = set()
    for m in re.finditer(r"\brun(?:_comfy|_skill|_root)?\(([^)]*)\)", p):
        calls |= set(re.findall(r"\"([\w\u4e00-\u9fff\-]+\.py)\"", m.group(1)))
    calls |= set(re.findall(r"os\.path\.join\(HERE,\s*\"([\w\u4e00-\u9fff\-]+\.py)\"\)", p))
    chains["流水线"] = calls

    # 链 3：一键体检 CHECKERS 列表块 + 内部 os.path.join(HERE, ...) 真调用（爆款率自动附挂）
    yj = read(root / "ai-director-craft" / "scripts" / "一键体检.py")
    blk = block_after(yj, "CHECKERS =", "[", "]")
    yj_calls = set(re.findall(r"\"([\w\u4e00-\u9fff\-]+\.py)\"", blk))
    yj_calls |= set(re.findall(r"os\.path\.join\(HERE,\s*\"([\w\u4e00-\u9fff\-]+\.py)\"\)", yj))
    chains["一键体检"] = yj_calls

    # 链 4：格式契约 CONTRACTS（只取字典块的 key）
    fc = read(root / "short-drama-pipeline" / "scripts" / "格式契约.py")
    blk = block_after(fc, "CONTRACTS =", "{", "}")
    chains["格式契约"] = set(re.findall(r"\"([\w\u4e00-\u9fff\-]+\.py)\"\s*:", blk))

    # 链 5：registry 显式声明的项目级 / 库级门禁（仅声明，不计入 EXEC_CHAINS）
    s = set()
    for g in reg.get("project_gates", []) + reg.get("meta_gates", []):
        s |= script_names(str(g.get("entry", "")))
    chains["registry_gates"] = s

    # 链 6：二级分流 —— script_check.py / 一键体检.py 内部的 SUBS/CHECKERS 列表。
    # 这两个脚本是「编排器里的编排器」，只解析一级链会漏掉 D1~D8 / X1~X6 等子机检。
    s2 = set()
    for p in sorted(root.glob("*/scripts/*.py")):
        if ".bak" in p.name:
            continue
        t = read(p)
        for m in re.finditer(
                r"^[A-Z_]*(?:SUBS|CHECKERS)[A-Z_]*\s*=\s*\[(.*?)\]", t, re.M | re.S):
            s2 |= set(re.findall(r"\"([\w\u4e00-\u9fff\-]+\.py)\"", m.group(1)))
    chains["二级分流"] = s2 - PLACEHOLDER
    return chains


def disk_scripts(root):
    """返回 {脚本名: [相对路径]}，只收 */scripts/*.py|mjs（排除 .bak）。"""
    out = {}
    for p in sorted(root.glob("*/scripts/*")):
        if not p.is_file() or p.suffix not in (".py", ".mjs") or ".bak" in p.name:
            continue
        out.setdefault(p.name, []).append(str(p.relative_to(root)).replace("\\", "/"))
    return out


def root_scripts(root):
    """skills 根下的跨技能脚本（skill_health.py 这类元守卫故意不放在任何 scripts/ 里）。"""
    return {p.name: p.name for p in root.glob("*.py")
            if p.is_file() and ".bak" not in p.name}


# 2026-11-12 修假阳性：原判据是 `"RESULT_RED" in t`，把「自检里比对 RESULT 字符串」
# 也算成「本脚本输出 RESULT」——于是给脚本补 --selftest 之后，它反而被报成「野生门禁」。
# 与 H7「提及 ≠ 接线」同族：判据必须认**输出形态**，不认字面出现。
_EMITS_RESULT = re.compile(r"print\s*\([^)]{0,200}?RESULT_RED", re.S)


def gate_like_scripts(root, disk):
    """磁盘上「像门禁」的脚本：**真的打印** RESULT_RED 且有 CLI 入口。

    只扫 `*/scripts/*.py`：skills 根的库级守卫由 K7 / meta_gates 单独管，
    拿内容门禁的登记规则去要求它，会把「层级不同」误判成「野生」。
    """
    out = set()
    for name, paths in disk.items():
        if not name.endswith(".py"):
            continue
        t = read(root / paths[0])
        if _EMITS_RESULT.search(t) and ("argparse" in t or "sys.argv" in t):
            out.add(name)
    return out


# ------------------------------------------------------------------ 判据层
def scan(root):
    RED.clear(); YELLOW.clear(); NOTES.clear(); STATS.clear()
    reg = load_registry(root)
    folders, stages = parse_runner(root)
    disk = disk_scripts(root)
    all_disk = set(disk) | set(root_scripts(root))
    chains = chain_scripts(root, stages, reg)
    skills = reg.get("skills", [])
    stage_ids = [str(s.get("id", "")) for s in stages]
    stage_set = set(stage_ids)
    all_chain = set().union(*chains.values()) if chains else set()
    exec_union = set().union(*[chains.get(k, set()) for k in EXEC_CHAINS]) if chains else set()
    STATS["K_stages"] = len(stages)
    STATS["K_skills"] = len(skills)
    STATS["K_disk_scripts"] = len(disk)
    STATS["K_gate_like"] = len(gate_like_scripts(root, disk))
    STATS["K_chain_calls"] = len(all_chain)
    STATS["K_exec_calls"] = len(exec_union)

    # ---- K0 每个登记的检查器都要有显式角色（各司其职的机器可读表） ----
    declared = set()
    role_of = {}
    for sk in skills:
        roles = sk.get("check_roles", {})
        for c in sk.get("checks", []):
            base = os.path.basename(str(c).split()[0]) if str(c).strip() else ""
            declared.add(base)
            r = roles.get(str(c), roles.get(base))
            if r not in ROLES:
                add_red("[K0] %s 的 `%s` 没声明 role（gate/ondemand/selftest）"
                        % (sk.get("dir", "?"), c))
            else:
                role_of[base] = r
    STATS["K0_registered"] = len(declared)

    # ---- K1 阶段目录 ↔ 阶段表双向一致 ----
    fk = set(folders.keys())
    miss_stage, miss_folder = sorted(fk - stage_set), sorted(stage_set - fk)
    if miss_stage or miss_folder:
        add_red("[K1] 阶段/目录不一致：有目录没阶段 %s；有阶段没目录 %s"
                % (miss_stage or "无", miss_folder or "无"))

    # ---- K2 技能认领阶段 & 阶段有人主导 ----
    # 「主导」以 drama_runner.STAGES[].skill 为准（不是 registry.skills[].stages）：
    # 后者写的是「这个技能参与了哪些阶段」，forest-laoli-h3 之类补充层会跨 2/3/4，
    # 拿它当阶段归属会把「参与」误判成「没主」（伪冲突，同名不同层级）。
    skill_dirs = {sk.get("dir", "") for sk in skills}
    for sk in skills:
        ss = [str(x) for x in sk.get("stages", [])]
        if not ss:
            add_red("[K2] 技能 `%s` 没认领任何阶段（挂不上流水线）" % sk.get("dir", "?"))
        for sid in ss:
            if sid not in stage_set:
                add_red("[K2] 技能 `%s` 认领了不存在的阶段 `%s`" % (sk.get("dir", "?"), sid))
    owner_by_stage = {}
    orphan_stage = []
    for st in stages:
        sid = str(st.get("id", ""))
        owner = st.get("skill", "")
        owner_by_stage[sid] = owner
        if not owner or owner not in skill_dirs:
            orphan_stage.append(sid)
    if orphan_stage:
        add_red("[K2] 这些阶段没有 registry 里登记的主导技能（谁负责不清）：%s"
                % sorted(orphan_stage))
    STATS["K2_stage_owners"] = len(set(owner_by_stage.values()))

    # ---- K3 每阶段有门禁 ----
    manual_gates = reg.get("manual_gates", {})
    for st in stages:
        sid = str(st.get("id", ""))
        chk = st.get("checks", [])
        if chk:
            continue
        if st.get("manual"):
            why = manual_gates.get(sid, "")
            if not why or len(why) < 8:
                add_red("[K3] 人工阶段 `%s` 机检为空且没写 manual_gate 理由（等于无门禁）" % sid)
        else:
            add_red("[K3] 非人工阶段 `%s` 一个检查器都没有（等于无门禁）" % sid)

    # ---- K4 role=gate 必须可达（只认真调用链，声明不算） ----
    unreachable = []
    for name, r in sorted(role_of.items()):
        if r == "gate" and name not in exec_union:
            unreachable.append(name)
    STATS["K4_gate_total"] = sum(1 for r in role_of.values() if r == "gate")
    STATS["K4_unreachable"] = len(unreachable)
    for n in unreachable:
        add_red("[K4] role=gate 的 `%s` 没被任何编排链调用（登记了却跑不到）" % n)

    # ---- K5 链上无野指针 ----
    wild = sorted(n for n in all_chain - PLACEHOLDER if n not in all_disk)
    STATS["K5_wild"] = len(wild)
    for n in wild:
        add_red("[K5] 编排链调用了磁盘上不存在的 `%s`（野指针）" % n)

    # ---- K6 门禁型脚本不野生 ----
    allow = reg.get("standalone_allow", {})
    gate_like = gate_like_scripts(root, disk)
    undeclared = sorted(gate_like - declared - set(allow.keys()))
    STATS["K6_undeclared"] = len(undeclared)
    for n in undeclared:
        add_red("[K6] 门禁型 `%s` 输出 RESULT_RED 却没登记进 registry（野生门禁）" % n)
    if len(allow) > reg.get("standalone_allow_cap", 4):
        add_red("[K6] standalone_allow 白名单 %d 条超过上限 %d —— 不许静默长大"
                % (len(allow), reg.get("standalone_allow_cap", 4)))
    for n, why in allow.items():
        if not why or len(why) < 8:
            add_red("[K6] 白名单 `%s` 没写理由 —— 不许静默放宽" % n)
        if n in declared:
            add_red("[K6] 白名单 `%s` 其实已登记，白名单该清了" % n)

    # ---- K7 元守卫可达 ----
    meta = reg.get("meta_gates", [])
    has_meta = any("skill_health.py" in str(g.get("entry", "")) for g in meta)
    if "skill_health.py" not in exec_union:
        add_red("[K7] 元守卫 skill_health.py 没被任何**真调用链**执行（只在 registry 声明里 = 接线悬空）")
    if not has_meta:
        add_red("[K7] registry.meta_gates 没登记 skill_health.py（接线没有权威记录）")
    if not (root / "skill_health.py").exists():
        add_red("[K7] skills 根下没有 skill_health.py（元守卫被删/被塞进单技能）")

    # ---- K8 两链分工声明 ----
    ch = reg.get("chains", {})
    for need in ("drama_runner", "流水线"):
        c = ch.get(need, {})
        if not c.get("scope") or not c.get("owns_inputs"):
            add_red("[K8] registry.chains 缺 `%s` 的 scope / owns_inputs 分工声明" % need)
    # 注意层级：`sole_gate_chain`（阶段顺序的唯一权威）≠ project_gates 里的
    # `single_entry_policy`（项目级顺序门禁的唯一调用入口）。同名不同物，别混判。
    sole = [k for k, v in ch.items() if v.get("sole_gate_chain")]
    if len(sole) > 1:
        add_red("[K8] 有 %d 条链自称唯一闸门链（%s）—— 重复入口复发" % (len(sole), sole))
    if not sole:
        add_yellow("[K8] 没有任何链声明 sole_gate_chain（阶段顺序权威未指名）")

    return {"red": list(RED), "yellow": list(YELLOW), "notes": list(NOTES), "stats": dict(STATS)}


def report(res, quiet=False):
    if not quiet:
        print("=" * 72)
        print("接线覆盖机检 · 阶段 ↔ 职责 ↔ 门禁")
        print("=" * 72)
        for k in sorted(res["stats"]):
            print("  %-24s %s" % (k, res["stats"][k]))
        print("-" * 72)
        for s in res["notes"]:
            print("  · " + s)
        for s in res["red"]:
            print("  🔴 " + s)
        for s in res["yellow"]:
            print("  🟡 " + s)
        print("-" * 72)
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(res["red"]), len(res["yellow"])))
    return 1 if res["red"] else 0


# ------------------------------------------------------------------ selftest
MIRROR_FILES = [
    "short-drama-pipeline/registry.json",
    "skill_health.py",
]


def build_mirror(root, dst):
    """构造最小镜像：registry + 所有 scripts/*.py（不复制 assets/references/模型）。"""
    dst.mkdir(parents=True, exist_ok=True)
    for rel in MIRROR_FILES:
        src = root / rel
        if src.exists():
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(src), str(dst / rel))
    for p in sorted(root.glob("*/scripts/*")):
        if p.is_file() and p.suffix in (".py", ".mjs") and ".bak" not in p.name:
            rel = p.relative_to(root)
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(p), str(dst / rel))


def selftest(root):
    """双向反向验证：基线真全绿 → 每条注入要抓 → 还原要抓回。"""
    tmp = Path(tempfile.mkdtemp(prefix="wiring_guard_"))
    mirror = tmp / "skills"
    try:
        build_mirror(root, mirror)
        base = scan(mirror)
        if base["red"]:
            print("❌ 基线自身不是全绿 —— 守卫不许在带病基线上做验证。")
            for s in base["red"][:8]:
                print("   " + s)
            return 1
        print("✅ 基线真全绿（0 红）")

        def readm(rel):
            return read(mirror / rel)

        def writem(rel, txt):
            io.open(str(mirror / rel), "w", encoding="utf-8").write(txt)

        REG = "short-drama-pipeline/registry.json"
        RUN = "short-drama-pipeline/scripts/drama_runner.py"
        PIPE = "ai-director-craft/scripts/流水线.py"

        # patch 返回 (注入后的红标签集合, 还原后的红标签集合)
        def probe(tag, rel, old, new, kid, extra=None):
            orig = readm(rel)
            if old not in orig:
                print("❌ %s 注入锚点找不到：`%s`（守卫与真实文件脱节）" % (tag, old[:50]))
                return False
            writem(rel, orig.replace(old, new, 1))
            if extra:
                extra()
            injected = scan(mirror)["red"]
            got = any(s.startswith("[%s]" % kid) for s in injected)
            writem(rel, orig)
            if extra:
                undo = getattr(extra, "undo", None)
                if undo:
                    undo()
            restored = scan(mirror)["red"]
            clean = not any(s.startswith("[%s]" % kid) for s in restored)
            ok = got and clean
            print("  %s %-34s 注入抓到=%-5s 还原抓回=%-5s" %
                  ("✅" if ok else "❌", tag, got, clean))
            if not got:
                print("      注入后红灯：" + "；".join(injected[:3]))
            if not clean:
                print("      还原后仍红：" + "；".join(restored[:3]))
            return ok

        results = []
        # K1：目录表删一项 → 阶段/目录不一致
        results.append(probe("K1 删阶段目录", RUN,
                             '"0.5": "0.5_扒剧", ', "", "K1"))
        # K2：技能认领不存在的阶段
        reg0 = json.loads(readm(REG))
        for sk in reg0["skills"]:
            if sk["dir"] == "short-drama-teardown":
                sk["stages"] = ["9.9"]
        orig_reg = readm(REG)
        writem(REG, json.dumps(reg0, ensure_ascii=False, indent=2))
        inj = scan(mirror)["red"]
        got = any(s.startswith("[K2]") for s in inj)
        writem(REG, orig_reg)
        clean = not any(s.startswith("[K2]") for s in scan(mirror)["red"])
        print("  %s K2 认领不存在阶段          注入抓到=%-5s 还原抓回=%-5s"
              % ("✅" if got and clean else "❌", got, clean))
        results.append(got and clean)
        # K3：删掉某个人工阶段的 manual_gate 理由
        reg1 = json.loads(orig_reg)
        reg1["manual_gates"].pop("4", None)
        writem(REG, json.dumps(reg1, ensure_ascii=False, indent=2))
        inj = scan(mirror)["red"]
        got = any(s.startswith("[K3]") for s in inj)
        writem(REG, orig_reg)
        clean = not any(s.startswith("[K3]") for s in scan(mirror)["red"])
        print("  %s K3 人工阶段无门禁          注入抓到=%-5s 还原抓回=%-5s"
              % ("✅" if got and clean else "❌", got, clean))
        results.append(got and clean)
        # K4：把长度预算闸门从唯一链上摘掉（换成解析不到的调用名，不制造野指针）
        results.append(probe("K4 gate 不可达", PIPE,
                             'run("长度预算机检.py", [f])',
                             'run_disabled("长度预算机检.py", [f])', "K4"))
        # K5：链上出现野指针
        results.append(probe("K5 链上野指针", PIPE,
                             'run("内容密度机检.py", segs)',
                             'run("野指针机检_不存在.py", segs)', "K5"))
        # K6：新增一个未登记的门禁型脚本
        wild_rel = "ai-director-craft/scripts/野生门禁.py"
        wild_txt = ("import argparse, sys\n"
                    "if __name__ == '__main__':\n"
                    "    argparse.ArgumentParser().parse_args()\n"
                    "    print('RESULT_RED=0 RESULT_YELLOW=0')\n")
        writem(wild_rel, wild_txt)
        inj = scan(mirror)["red"]
        got = any(s.startswith("[K6]") and "野生门禁.py" in s for s in inj)
        (mirror / wild_rel).unlink()
        clean = not any(s.startswith("[K6]") and "野生门禁.py" in s
                        for s in scan(mirror)["red"])
        print("  %s K6 野生门禁                  注入抓到=%-5s 还原抓回=%-5s"
              % ("✅" if got and clean else "❌", got, clean))
        results.append(got and clean)
        # K7：把元守卫从编排链摘掉
        results.append(probe("K7 元守卫断线", PIPE,
                             'run_root("skill_health.py"',
                             'run_root_disabled("skill_health.py"', "K7"))
        # K8：删掉两链分工声明
        reg2 = json.loads(orig_reg)
        reg2.pop("chains", None)
        writem(REG, json.dumps(reg2, ensure_ascii=False, indent=2))
        inj = scan(mirror)["red"]
        got = any(s.startswith("[K8]") for s in inj)
        writem(REG, orig_reg)
        clean = not any(s.startswith("[K8]") for s in scan(mirror)["red"])
        print("  %s K8 分工声明被删            注入抓到=%-5s 还原抓回=%-5s"
              % ("✅" if got and clean else "❌", got, clean))
        results.append(got and clean)

        passed = sum(1 for x in results if x)
        print("\n接线守卫自检：%d/%d 通过" % (passed, len(results)))
        print("RESULT_SELFTEST=%s" % ("PASS" if passed == len(results) else "FAIL"))
        return 0 if passed == len(results) else 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description="跨技能接线覆盖率机检")
    ap.add_argument("--root", default=str(DEFAULT_ROOT), help="技能树根目录")
    ap.add_argument("--json", action="store_true", help="结构化输出")
    ap.add_argument("--selftest", action="store_true", help="双向反向验证")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    if a.selftest:
        return selftest(root)
    res = scan(root)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 1 if res["red"] else 0
    return report(res)


if __name__ == "__main__":
    sys.exit(main())
