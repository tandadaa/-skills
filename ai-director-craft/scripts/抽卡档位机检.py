#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
抽卡档位机检.py —— 把「场景奇观便宜、动作奇观贵」编译成分镜成本预检。

外部实测（2026-11-06 外部复盘，某修仙题材团队自述）：
    420 镜抽 2060 次，废片率 74%；对话镜 3–4 次可用，打斗/特效单镜最高 16 次。
    5 分钟理论 88–256 元、实际 500–1400 元。
    → 平均 2060/420 ≈ 4.9 次/镜。按 A≈3.5、C≈16 反推，C 类盈亏平衡占比 ≈11%。
    本脚本默认上限 20%（留余量给关键场），可用 --max-c-ratio 或稿内声明覆盖。

档位申报（**不新增必填字段**，不申报就静默跳过，避免 cry-wolf）：
  · JSON 分镜表：shots[] 里加 "tier": "A|B|C"（兼容「抽卡档位/档位/cost_tier」）
  · Markdown 表格：表头含「档位/抽卡/tier」的列，数据行写 A/B/C
  · SEG 稿：[Shot N] 块内写 `档位: C` / `[档位 C]` / `tier: C`
  · 三段式改写申报："triptych": true / "beats": [...]（≥3 项）/ 正文写 [三段式]

四个码：
  🔴 CC1  C 类占比 > 上限（分母＝全部镜头，未申报按非 C 计，防止靠少报稀释）
  🟡 CC2  C 类镜头未申报三段式改写 → 汇总 1 条，列镜号
  🟡 CC3  全文零申报但检出高成本动作词 → 成本预检未生效，提示标档位
  🟡 CC4  档位申报覆盖 <80% → 占比可能失真

判定边界（可判定的进生成器，要判断的留手上）：
  ✔ 只查「申报了没有、占比多少」；三拍内容写得对不对、这个镜头该定 A 还是 C，机器不判。
  ✘ 不判「这个动作到底贵不贵」——那是导演的成本判断，不是文本判定。
  ✘ 不自动改稿、不调模型、不联网。

用法：
    python 抽卡档位机检.py <分镜表.json|SEG.md> [...]
    python 抽卡档位机检.py --max-c-ratio 0.25 <文件>
    python 抽卡档位机检.py --selftest

输出契约：红灯 N · 黄灯 M ＋ RESULT_RED=N RESULT_YELLOW=M
退出码：0 = 无红；1 = 有红；2 = 参数错
"""
import io
import json
import os
import re
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DEFAULT_MAX_C_RATIO = 0.20
MIN_COVERAGE = 0.80

TIER_KEYS = ("tier", "抽卡档位", "档位", "cost_tier", "抽卡", "cost")
TRIP_KEYS = ("triptych", "three_beat", "三段式", "threebeats", "beats")
TIER_VAL_RE = re.compile(r"\b([ABC])\b", re.I)
LIMIT_RE = re.compile(r"(?:抽卡档位上限|C类占比上限|max[_-]?c[_-]?ratio)\s*[:：=]\s*(0?\.\d+|1(?:\.0+)?)", re.I)
SHOT_RE = re.compile(r"^\s*\[Shot\s*([^\]]+)\]", re.I)
MD_TIER_RE = re.compile(
    r"(?:抽卡档位|档位|tier|cost_tier)\s*[:：=]?\s*\[?\s*([ABC])\b|\[档位\s*([ABC])\]", re.I)
HEAD_TIER_RE = re.compile(r"档位|抽卡|tier|cost_tier", re.I)
HEAD_TRIP_RE = re.compile(r"三段式|triptych|三拍", re.I)
TRIP_TEXT_RE = re.compile(
    r"三段式|三拍|triptych|末端状态[\s\S]{0,40}?反应[\s\S]{0,40}?结果", re.I)
# 只用于「零申报」时的软提示，绝不单独构成红灯
EXPENSIVE_RE = re.compile(
    r"打斗|群战|千军万马|特效|爆炸|剑气|法术|施法|变身|腾空|飞剑|追逐|撞车|车祸|"
    r"崩塌|暴风雪|大场面|连续动作|光效|粒子|混战|"
    r"\b(?:battle|fight|explosion|swordplay|magic|spell|vfx|chase|"
    r"car\s+crash|collision|transformation|army|crowd\s+combat|particle\s+effect)\b", re.I)
# 刻意不收裸 crash / collapse：实测 EP03「Steel keys crash together」是钥匙碰撞声，
# 不是撞车；人瘫坐也会写 collapse。CC3 只是软提示，宁可漏也别 cry-wolf。


# ---------------- 读取与解析 ----------------
def read(path):
    try:
        return io.open(path, encoding="utf-8", errors="ignore").read()
    except Exception:
        return ""


def norm_tier(val):
    if val is None:
        return None
    if isinstance(val, (list, dict)):
        val = " ".join(str(x) for x in (val if isinstance(val, list) else val.values()))
    m = TIER_VAL_RE.search(str(val).upper())
    return m.group(1).upper() if m else None


def trip_from_obj(obj):
    for k in TRIP_KEYS:
        if k not in obj:
            continue
        v = obj[k]
        if isinstance(v, bool):
            if v:
                return True
        elif isinstance(v, (int, float)):
            if v:
                return True
        elif isinstance(v, list):
            if len(v) >= 3:
                return True
        elif isinstance(v, str):
            if v.strip() and v.strip().lower() not in ("no", "false", "否", "0", "none", ""):
                return True
    return False


def parse_json_obj(data):
    """返回 [(镜号, 档位 or None, 是否申报三段式)]；兼容顶层 shots 与 segments[].shots[]。"""
    out = []
    groups = []
    if isinstance(data, dict):
        if isinstance(data.get("segments"), list):
            for i, s in enumerate(data["segments"], 1):
                groups.append(("S%s" % (s.get("no", i) if isinstance(s, dict) else i),
                               s.get("shots", []) if isinstance(s, dict) else []))
        if not groups and isinstance(data.get("shots"), list):
            groups.append(("S1", data["shots"]))
    elif isinstance(data, list):
        groups.append(("S1", data))
    for gname, shots in groups:
        if not isinstance(shots, list):
            continue
        for i, sh in enumerate(shots, 1):
            if not isinstance(sh, dict):
                out.append(("%s-Shot%s" % (gname, i), None, False))
                continue
            tier = None
            for k in TIER_KEYS:
                if k in sh:
                    tier = norm_tier(sh[k])
                    if tier:
                        break
            body = " ".join(str(sh.get(k, "")) for k in ("frame", "cam", "body", "note", "备注"))
            out.append(("%s-Shot%s" % (gname, i), tier,
                        trip_from_obj(sh) or bool(TRIP_TEXT_RE.search(body))))
    return out


def split_shots_md(body):
    shots, cur, buf = [], None, []
    for ln in body.split("\n"):
        m = SHOT_RE.match(ln)
        if m:
            if cur is not None:
                shots.append((cur, "\n".join(buf)))
            cur, buf = m.group(1).strip(), [ln]
        elif cur is not None:
            buf.append(ln)
    if cur is not None:
        shots.append((cur, "\n".join(buf)))
    return shots


def parse_md_table(text):
    """表头含「档位/tier」的 markdown 表格 → [(镜号, 档位, 三段式)]；无表返回 []。"""
    rows = [ln for ln in text.split("\n") if ln.strip().startswith("|")]
    if len(rows) < 2:
        return []
    tier_col = trip_col = None
    start = None
    for i, ln in enumerate(rows):
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if tier_col is None and any(HEAD_TIER_RE.search(c) for c in cells):
            tier_col = next(j for j, c in enumerate(cells) if HEAD_TIER_RE.search(c))
            for j, c in enumerate(cells):
                if HEAD_TRIP_RE.search(c):
                    trip_col = j
            start = i + 1
            break
    if tier_col is None:
        return []
    out = []
    for n, ln in enumerate(rows[start:], 1):
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if not cells or all(re.fullmatch(r":?-{2,}:?", c or "") for c in cells):
            continue
        val = cells[tier_col] if tier_col < len(cells) else ""
        trip = False
        if trip_col is not None and trip_col < len(cells):
            cv = cells[trip_col].strip().lower()
            trip = bool(cv) and cv not in ("否", "no", "-", "0", "false")
        if not trip:
            trip = bool(TRIP_TEXT_RE.search(ln))
        out.append(("表行%s" % n, norm_tier(val), trip))
    return out


def parse_md(text):
    table = parse_md_table(text)
    if table and any(t for _, t, _ in table):
        return table, "markdown 表格「档位」列"
    shots = split_shots_md(text)
    out = []
    for lbl, blk in shots:
        m = MD_TIER_RE.search(blk)
        tier = norm_tier(m.group(1) or m.group(2)) if m else None
        out.append(("Shot%s" % lbl, tier, bool(TRIP_TEXT_RE.search(blk))))
    if shots and any(t for _, t, _ in out):
        return out, "[Shot N] 块内档位申报"
    # 表格存在但没填档位：仍按表格行数当分母，避免「只报 1 镜」稀释占比
    if table:
        return table, "markdown 表格「档位」列（未填）"
    return out, "[Shot N] 块"


# ---------------- 判定 ----------------
def audit_file(path, max_ratio=DEFAULT_MAX_C_RATIO):
    text = read(path)
    reds, yellows, notes = [], [], []
    lim_m = LIMIT_RE.search(text)
    if lim_m:
        max_ratio = float(lim_m.group(1))

    if path.lower().endswith(".json"):
        try:
            data = json.loads(text)
        except Exception as e:
            return [], ["🟡 CC0 JSON 解析失败（%s）→ 本项跳过，不判红" % str(e)[:60]], []
        shots, src = parse_json_obj(data), "JSON 分镜表 shots[]"
    else:
        shots, src = parse_md(text)

    if not shots:
        return [], [], ["⏭️  未识别到镜头行（表格数据行 / [Shot N] / shots[]）→ 跳过"]

    total = len(shots)
    declared = [(sid, t, tri) for sid, t, tri in shots if t]
    c_shots = [(sid, tri) for sid, t, tri in declared if t == "C"]
    coverage = len(declared) / float(total)
    ratio = len(c_shots) / float(total)

    if not declared:
        hits = sorted(set(m.group(0) for m in EXPENSIVE_RE.finditer(text)))[:4]
        if hits:
            yellows.append(
                "🟡 CC3 全文零档位申报，但检出高成本动作词（%s）→ 抽卡成本预检未生效。"
                "处方：分镜表加「抽卡档位」列（A 3–4 / B 5–8 / C 12–16），或 shots[] 加 tier；"
                "别等出片后才发现打斗镜抽了 16 次。" % "、".join(hits))
        else:
            notes.append("⏭️  无档位申报且无高成本动作词 → 跳过（不逼加字段，避免假红）")
        notes.append("   来源：%s ｜ 镜头总数 %d" % (src, total))
        return reds, yellows, notes

    notes.append("   来源：%s ｜ 镜头 %d ｜ 申报 %d ｜ C 类 %d（%.0f%%）｜ 上限 %.0f%%"
                 % (src, total, len(declared), len(c_shots), ratio * 100, max_ratio * 100))

    if ratio > max_ratio:
        reds.append(
            "🔴 CC1 C 类占比 %.0f%%（%d/%d）超过上限 %.0f%% → 这不是画质问题，是成本与废片率问题"
            "（实测 420 镜抽 2060 次、废片率 74%%，对话镜 3–4 次 / 打斗特效单镜 16 次）。"
            "处方：超标的 C 镜一律改成「末端状态静帧 → 反应镜 → 结果镜」三段，"
            "动作靠剪辑和声音补、不拍过程（§24 + 续学 45 一镜限流的成本版）；"
            "或把该镜降档并写明它为什么不贵。" % (ratio * 100, len(c_shots), total, max_ratio * 100))

    no_trip = [sid for sid, tri in c_shots if not tri]
    if no_trip:
        shown = "、".join(no_trip[:6]) + (" 等 %d 镜" % len(no_trip) if len(no_trip) > 6 else "")
        yellows.append(
            "🟡 CC2 C 类镜头 %d 个未申报三段式改写（%s）→ 处方：加 `\"triptych\": true` 或 `[三段式]`，"
            "写明末端状态／反应／结果三拍分别给什么。机检只查申报，三拍写得对不对留人眼。"
            % (len(no_trip), shown))

    if coverage < MIN_COVERAGE:
        yellows.append(
            "🟡 CC4 档位申报覆盖 %.0f%%（%d/%d）< %.0f%% → C 类占比可能被未申报镜头稀释。"
            "处方：补齐其余镜头档位；分母是全部镜头，靠少报躲 CC1 无效。"
            % (coverage * 100, len(declared), total, MIN_COVERAGE * 100))
    return reds, yellows, notes


# ---------------- 内置回归 ----------------
def json_doc(c_tiers, trip=True, extra_head=""):
    shots = []
    for i, t in enumerate(c_tiers, 1):
        sh = {"frame": "a close-up of <Subject 1>", "cam": "locked off",
              "body": "She lifts the paper and reads it."}
        if t:
            sh["tier"] = t
        if t == "C" and trip:
            sh["triptych"] = True
        shots.append(sh)
    return json.dumps({"ep": "TEST", "segments": [{"no": 1, "shots": shots}]},
                      ensure_ascii=False, indent=1)


def md_table_doc(tiers, trip=True):
    lines = ["# 分镜表", "", "| 镜号 | 内容 | 抽卡档位 | 三段式 |",
             "| --- | --- | --- | --- |"]
    for i, t in enumerate(tiers, 1):
        flag = "是" if (t == "C" and trip) else "—"
        lines.append("| %02d | 她抬手把纸推开 | %s | %s |" % (i, t or "—", flag))
    return "\n".join(lines) + "\n"


def md_shot_doc(tiers, trip=True):
    buf = ["# SEG 测试", "detailed_description:"]
    for i, t in enumerate(tiers, 1):
        mark = " [三段式]" if (t == "C" and trip) else ""
        buf.append("[Shot %d] A close-up of <Subject 1>; she lifts the paper.%s 档位: %s"
                   % (i, mark, t or "A"))
    return "\n".join(buf) + "\n\noverall_soundscape:\nsilence.\n"


def selftest():
    d = tempfile.mkdtemp(prefix="cc_tier_")

    def w(name, content):
        p = os.path.join(d, name)
        io.open(p, "w", encoding="utf-8").write(content)
        return p

    cases = []
    many_c = ["C"] * 5 + ["A"] * 5
    few_c = ["C"] * 2 + ["A"] * 8

    # 1 脏：JSON C 类 50% → CC1
    p = w("t1.json", json_doc(many_c))
    r, y, _ = audit_file(p)
    cases.append(("脏：JSON C 类 50% → CC1 红", bool(r) and "CC1" in r[0]))
    # 2 脏：markdown 表格 C 类 50% → CC1
    p = w("t2.md", md_table_doc(many_c))
    r, y, _ = audit_file(p)
    cases.append(("脏：md 表格 C 类 50% → CC1 红", bool(r) and "CC1" in r[0]))
    # 3 脏：[Shot N] 块内申报
    p = w("t3.md", md_shot_doc(many_c))
    r, y, _ = audit_file(p)
    cases.append(("脏：SEG [Shot N] 档位申报生效", bool(r) and "CC1" in r[0]))
    # 4 净：C 类 20%（=上限）且都申报三段式 → 0 红 0 黄
    p = w("t4.json", json_doc(few_c))
    r, y, _ = audit_file(p)
    cases.append(("净：C 类 20% 不超上限且三段式齐全 → 全静默", not r and not y))
    # 5 净：零申报且无高成本词 → 静默（不制造假红）
    p = w("t5.md", "# 分镜\n\n| 镜号 | 内容 |\n| --- | --- |\n| 01 | 她把纸推开 |\n| 02 | 他点头 |\n")
    r, y, _ = audit_file(p)
    cases.append(("净：零申报文戏 → 不报红不报黄", not r and not y))
    # 6 黄：零申报但检出高成本词 → CC3，且不得报红
    p = w("t6.md", "# 分镜\n\n[Shot 1] 打斗与爆炸，剑气横扫千军万马。\n[Shot 2] 她抬手。\n")
    r, y, _ = audit_file(p)
    cases.append(("黄：零申报 + 打斗/爆炸 → CC3 且不报红", not r and any("CC3" in x for x in y)))
    # 7 黄：C 镜未申报三段式 → CC2
    p = w("t7.json", json_doc(few_c, trip=False))
    r, y, _ = audit_file(p)
    cases.append(("黄：C 镜缺三段式申报 → CC2", not r and any("CC2" in x for x in y)))
    # 8 黄：覆盖不足 → CC4（只申报 2/10）
    p = w("t8.json", json_doc(["C"] + [None] * 9))
    r, y, _ = audit_file(p)
    cases.append(("黄：申报覆盖 10% → CC4", any("CC4" in x for x in y)))
    # 9 净：稿内上限声明覆盖默认值
    p = w("t9.md", "抽卡档位上限: 0.60\n" + md_table_doc(many_c))
    r, y, _ = audit_file(p)
    cases.append(("净：稿内上限 0.60 覆盖默认 0.20", not r))
    # 10 净：未申报行也计入分母，不能靠少报稀释
    p = w("t10.md", md_table_doc(["C"] * 5 + [None] * 5))
    r, y, _ = audit_file(p)
    cases.append(("脏：未申报行计入分母（5/10 仍超上限）", bool(r) and "CC1" in r[0]))
    # 11 三段式列写「是」可豁免 CC2
    p = w("t11.md", md_table_doc(few_c, trip=True))
    r, y, _ = audit_file(p)
    cases.append(("净：表格三段式列豁免 CC2", not any("CC2" in x for x in y)))
    # 12 输出契约：真跑一次本脚本，单文件「红灯 N · 黄灯 M」只出现 1 次（一键体检累加用）
    import subprocess
    p = w("t1.json", json_doc(many_c))
    try:
        out = subprocess.run([sys.executable, os.path.abspath(__file__), p],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="ignore", timeout=60)
        raw = (out.stdout or "") + (out.stderr or "")
    except Exception:
        raw = ""
    dup = len(re.findall(r"红灯\s*\d+\s*[·・]\s*黄灯\s*\d+", raw))
    cases.append(("契约：单文件结果行不双计", dup == 1))
    # 13 净：真实误报回归 —— EP03「Steel keys crash together」是钥匙声，不是撞车
    p = w("t13.md", "# 分镜\n\n[Shot 1] Steel keys crash together; she lifts the card. "
                    "A shoe drags on concrete.\n")
    r, y, _ = audit_file(p)
    cases.append(("净：钥匙碰撞声不误报 CC3（EP03 实测）", not r and not y))

    ok = True
    for name, cond in cases:
        print(("  ✅ " if cond else "  ❌ ") + name)
        ok = ok and cond
    print("-" * 60)
    print("RESULT_SELFTEST=%s（%d/%d）" % ("PASS" if ok else "FAIL",
                                          sum(1 for _, c in cases if c), len(cases)))
    return 0 if ok else 1


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    if "--selftest" in args:
        return selftest()
    max_ratio = DEFAULT_MAX_C_RATIO
    if "--max-c-ratio" in args:
        i = args.index("--max-c-ratio")
        try:
            max_ratio = float(args[i + 1])
        except (IndexError, ValueError):
            print("--max-c-ratio 需要一个 0–1 的小数")
            return 2
        del args[i:i + 2]
    paths = [a for a in args if not a.startswith("--")]
    if not paths:
        print(__doc__)
        return 2
    total_r = total_y = 0
    for path in paths:
        if not os.path.isfile(path):
            print("== 跳过（文件不存在）: %s ==" % path)
            continue
        reds, yellows, notes = audit_file(path, max_ratio)
        print("=" * 66)
        print("抽卡档位机检（分镜成本预检 · CC1–CC4）: %s" % path)
        print("-" * 66)
        for n in notes:
            print("  " + n)
        for x in reds:
            print("  " + x)
        for x in yellows:
            print("  " + x)
        if not reds and not yellows:
            print("  ✅ 抽卡档位无红灯")
        print("红灯 %d · 黄灯 %d" % (len(reds), len(yellows)))
        print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(reds), len(yellows)))
        total_r += len(reds)
        total_y += len(yellows)
    # 刻意不写「红灯 N · 黄灯 M」格式：一键体检.py 用该格式正则累加，
    # 总计行若命中会把单文件结果双计（见 反转边界机检.py 同一处注释）。
    print("总计：红 %d / 黄 %d" % (total_r, total_y))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (total_r, total_y))
    return 1 if total_r else 0


if __name__ == "__main__":
    sys.exit(main())
