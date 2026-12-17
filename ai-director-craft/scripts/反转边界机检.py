#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
反转边界机检.py —— 把「判断力内核 §18.10 第 3 条」可判定的部分编译成机检。

规则（Swallow 2009 EBA / Schwan 2000 / Radvansky 2014）：
    反转 = 预测误差尖峰 = 事件边界 = 全段最贵的记忆编码位。
    边界后第一帧给「无关空镜／转场／环境总述」，等于把最贵的位置交给零信息。
    → 反转后第一镜必须是：人物反应 / 动作 / 对白 / 反转的答案物件。

判定边界（重要，别越界）：
  ✔ 机检只管「镜与镜之间」——反转镜的下一镜（段末时＝下一段首镜）。
  ✘ 同一镜内后半段忽然空掉、或「这个反转到底算不算反转」，机器判不了，留人眼。
  ✘ 「功能：转折」是作者申报的转折段，不等于自动判定反转成立；机检只信申报，
    不猜剧情。这条正对应「反转 vs 信息揭示」：判断留手上，判定进生成器。

反转点识别（按优先序，不新增必填字段）：
  1. 镜内标记  [反转] / 【反转】 / [REVEAL] / <REVEAL>  → 该镜为反转镜
  2. 申报行    反转镜: Shot 2  /  reversal shot: 2      → 指定镜号
  3. 段级申报  **本段推进** 里的「- 功能：转折」（推进机检.py 已有字段）
                                                    → 本段末镜为反转点，查下一段首镜
  4. 以上都没有 → 跳过（不报红，不逼着加字段 → 避免 cry-wolf）；
     若正文出现反转语义词，给 1 条 🟡 EB2 提示「标一下反转点才能检」。

段末跨段：同目录按 SEG 编号自动找下一份；合排稿按下一个 detailed_description 单元。
只读、不改稿、不出网络。

「无关」的判定（防止把合法结算误杀）：
  首镜无人物 ∧ 无对白 ∧ 无动作 ∧ 无反转答案物件，才可能被判空；
  答案物件（纸/戒指/名单/印章…）＝把要记住的东西放在边界上，是 EBA 的正解，豁免。
  ⚠️ H3 常规换镜句 "the shot cuts to a medium close-up of <Subject 2>" 不是转场，
     只有 fade to black / cut to black / dissolve / 黑屏 / 淡出 这类纯效果词才算。

用法：
    python 反转边界机检.py <稿件.md|.txt> [...]
    python 反转边界机检.py --selftest     # 内置脏/净回归

输出契约：红灯 N · 黄灯 M ＋ RESULT_RED=N RESULT_YELLOW=M
退出码：0 = 无红；1 = 有红；2 = 参数错
"""
import io
import os
import re
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ---------------- 词表 ----------------
DD_RE = re.compile(r"detailed_description\s*:", re.I)
SHOT_RE = re.compile(r"^\s*\[Shot\s*([^\]]+)\]", re.I)
TAG_RE = re.compile(r"\[(?:反转|REVEAL|TWIST)\]|【(?:反转|REVEAL)】|<REVEAL>", re.I)
DECL_RE = re.compile(r"(?:反转镜|reversal\s*shot)\s*[:：]\s*(?:Shot\s*)?(\d+)", re.I)
FUNC_RE = re.compile(r"功能\s*[：:]\s*([^\s\n（(]+)")
DIALOG_RE = re.compile(r"<d>.*?</d>", re.S | re.I)

# 纯转场效果（刻意不含 "cut to a ..."，那是 H3 的常规换镜句）
TRANS_RE = re.compile(
    r"fade[s]?\s+(?:to\s+black|out)|cut\s+to\s+black|dissolve|wipe\s+to|"
    r"\btransition\b|blank\s+(?:frame|screen)|黑屏|淡出|切黑|转场|溶接|渐黑|黑场|画面全黑",
    re.I)
EMPTY_RE = re.compile(
    r"空镜|无人物|无人(?:镜|空)?|empty\s+(?:shot|room|corridor|frame|hall)|"
    r"establishing\s+(?:shot|view)|no\s+(?:one|figure)\s+(?:is\s+)?(?:in|on|visible)|"
    r"场景空镜|环境镜头", re.I)

PERSON_RE = re.compile(
    r"<Subject\s*\d+>|\b(?:he|she|his|her|him|they|them|the\s+(?:woman|man|girl|boy|"
    r"clerk|guard|figure|silhouette|person))\b|他|她|他们|人物|有人|脸|眼|手", re.I)
ACTION_RE = re.compile(
    r"\b(?:reaches|lifts|turns|looks|steps|grabs|snaps|pulls|holds|blinks|breathes|"
    r"presses|opens|closes|folds|rolls|walks|leans|speaks|says|stares|nods|shakes|"
    r"drops|picks|slides|swallows|freezes|pauses|reacts|clenches|curls)\b|"
    r"抬|转|抓|放|看|走|递|抽|按|抖|停|退|跪|扶|说|伸手|低头|抬头|点头|眨|呼吸", re.I)
# 反转的答案物件：边界上给这个是 EBA 正解，不算「无关空镜」
ANSWER_RE = re.compile(
    r"\b(?:paper|sheet|ring|key|photo|letter|seal|stamp|badge|ticket|list|notice|"
    r"phone|screen|signature|scar|receipt|card|document|file|needle|vial)\b|"
    r"纸|页|戒指|钥匙|照片|信|印|章|证件|票|名单|手机|屏幕|签名|疤|字据|卡|档案", re.I)
ENV_WORDS = [
    "corridor", "ceiling", "concrete", "cabinet", "lamp", "light", "shadow",
    "dust", "rain", "window", "door", "floor", "wall", "smoke", "mist", "fog",
    "sky", "street", "room", "table", "silence", "darkness", "air",
    "走廊", "天花板", "水泥", "柜", "灯", "光", "影", "尘", "雨", "窗", "门",
    "地面", "墙", "雾", "天空", "街", "屋", "桌", "空气", "静", "黑",
]
SEMANTIC_RE = re.compile(
    r"turns?\s+out|is\s+revealed|reveals?\s+that|the\s+truth\s+is|"
    r"原来|竟是|居然|没想到|其实", re.I)


# ---------------- 解析 ----------------
def read(path):
    try:
        return io.open(path, encoding="utf-8", errors="ignore").read()
    except Exception:
        return ""


def split_shots(body):
    """返回 [(镜号, 镜文本)]；与 爆款率机检.py / 喂稿可拍性预检.py 同构。"""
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


def parse_units(text, path):
    """按 detailed_description 切单元；head = 本单元申报区（不含上一单元的申报）。"""
    marks = list(DD_RE.finditer(text))
    units = []
    for i, m in enumerate(marks):
        prev_end = marks[i - 1].end() if i > 0 else 0
        head = text[prev_end:m.start()]
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():end]
        cut = re.search(r"\n\s*overall_soundscape\s*:", body, re.I)
        if cut:
            body = body[:cut.start()]
        units.append({"head": head, "body": body, "idx": i, "path": path})
    return units


def find_next_seg(path):
    """同目录按 SEG 编号找下一份；找不到返回 None（静默跳过，不报警）。"""
    d = os.path.dirname(os.path.abspath(path))
    m = re.search(r"SEG(\d+)", os.path.basename(path), re.I)
    if not m:
        return None
    cur = int(m.group(1))
    best = None
    try:
        names = os.listdir(d)
    except Exception:
        return None
    for fn in names:
        if not fn.lower().endswith((".md", ".txt")) or fn.startswith("_"):
            continue
        mm = re.search(r"SEG(\d+)", fn, re.I)
        if mm and int(mm.group(1)) > cur and (best is None or int(mm.group(1)) < best[0]):
            best = (int(mm.group(1)), fn)
    return os.path.join(d, best[1]) if best else None


def first_shot_of(text):
    units = parse_units(text, "<next>")
    if not units:
        return None
    shots = split_shots(units[0]["body"])
    return shots[0] if shots else None


# ---------------- 判定 ----------------
def classify_first_shot(body):
    """返回 None（合法）或 (类别, 证据片段)。"""
    if not body or not body.strip():
        return ("空帧", "首镜正文为空")
    clean = DIALOG_RE.sub(" ", body)
    has_dialogue = bool(DIALOG_RE.search(body))
    short = " ".join(clean.split())[:90]

    if TRANS_RE.search(clean):
        return ("转场", short)

    has_answer = bool(ANSWER_RE.search(clean))
    if EMPTY_RE.search(clean) and not has_answer:
        return ("空镜", short)

    has_person = bool(PERSON_RE.search(clean))
    has_action = bool(ACTION_RE.search(clean))
    if not (has_person or has_action or has_dialogue or has_answer):
        low = clean.lower()
        env_hits = sum(1 for w in ENV_WORDS if w in low)
        if env_hits >= 2:
            return ("环境总述（%d 个环境词，无人物/动作/对白）" % env_hits, short)
    return None


def reversal_points(unit, shots):
    """返回 [(镜号, 来源)]；按优先序，段级申报只作兜底。"""
    pts, seen = [], set()
    for lbl, blk in shots:
        if TAG_RE.search(blk) and lbl not in seen:
            pts.append((lbl, "镜内 [反转] 标记"))
            seen.add(lbl)
    for m in DECL_RE.finditer(unit["head"] + "\n" + unit["body"]):
        lbl = m.group(1)
        if lbl not in seen and any(l == lbl for l, _ in shots):
            pts.append((lbl, "反转镜申报 Shot %s" % lbl))
            seen.add(lbl)
    if not pts:
        funcs = FUNC_RE.findall(unit["head"])
        if funcs and funcs[-1].startswith("转折") and shots:
            pts.append((shots[-1][0], "本段申报「功能：转折」（段末）"))
    return pts


def target_after(unit, units, path, lbl):
    """反转镜后的首镜：同段下一镜 → 下一合排单元首镜 → 下一 SEG 文件首镜。"""
    shots = split_shots(unit["body"])
    for i, (l, _) in enumerate(shots):
        if l != lbl:
            continue
        if i + 1 < len(shots):
            return shots[i + 1], "同段 Shot %s" % shots[i + 1][0]
        break
    if unit["idx"] + 1 < len(units):
        nxt = units[unit["idx"] + 1]
        ns = split_shots(nxt["body"])
        if ns:
            return ns[0], "下一单元 Shot %s" % ns[0][0]
    np = find_next_seg(path)
    if np and os.path.isfile(np):
        shot = first_shot_of(read(np))
        if shot:
            return shot, "下一段 %s Shot %s" % (os.path.basename(np), shot[0])
    return None, None


def audit_file(path):
    text = read(path)
    units = parse_units(text, path)
    reds, yellows, notes = [], [], []
    if not units:
        return reds, yellows, ["⏭️  无 detailed_description → 跳过（本项只查投喂稿）"]

    all_points = 0
    for unit in units:
        shots = split_shots(unit["body"])
        if not shots:
            continue
        pts = reversal_points(unit, shots)
        all_points += len(pts)
        for lbl, src in pts:
            shot, where = target_after(unit, units, path, lbl)
            if shot is None:
                notes.append("⏭️  %s → 段末且未找到下一段文件，跳过（跑整集目录时会自动覆盖）" % src)
                continue
            hit = classify_first_shot(shot[1])
            if hit:
                kind, ev = hit
                reds.append(
                    "🔴 EB1 反转后首镜（%s，来源 %s）是「%s」→ 边界后第一帧是全段最贵的编码位，"
                    "却给了零信息（§18.10 EBA）。处方：换成人物反应 / 动作 / 对白 / 反转的答案物件特写。"
                    "首镜：%s…" % (where, src, kind, ev))
            else:
                notes.append("✅ %s（来源 %s）→ 后续首镜 %s 有信息，放行" % (where, src, shot[0]))

    if all_points == 0:
        narrative = DIALOG_RE.sub(" ", text)
        if SEMANTIC_RE.search(narrative):
            yellows.append(
                "🟡 EB2 检出反转语义词，但全文没有反转点申报 → 机检无法定位边界，EB1 未生效。"
                "处方：在反转镜行加 [反转]，或写「反转镜: Shot N」，或「- 功能：转折」。")
        else:
            notes.append("⏭️  未检出反转点申报 → 跳过（不逼加字段，避免假红）")
    return reds, yellows, notes


# ---------------- 内置回归 ----------------
TMPL = """# 测试剧 SEG{n} 官方H3六段式
{head}
detailed_description:
{shots}

overall_soundscape:
silence.

non_diegetic_music:
none.
"""


def selftest():
    d = tempfile.mkdtemp(prefix="eb1_")
    def w(name, content):
        p = os.path.join(d, name)
        io.open(p, "w", encoding="utf-8").write(content)
        return p

    cases = []
    base_head = "- 功能：铺垫\n"
    def seg(shots, head=base_head, n=1):
        return TMPL.format(n=n, head=head, shots=shots)

    rev = "[Shot 1] A close-up of <Subject 1>; she says the paper is a photocopy. [反转]"
    # 1 脏：空镜
    p = w("SEG01_dirty.md", seg(rev + "\n[Shot 2] 空镜：走廊无人，灯灭了。"))
    r, _, _ = audit_file(p)
    cases.append(("脏：反转后空镜 → EB1", bool(r) and "EB1" in r[0]))
    # 2 脏：转场
    p = w("SEG01_fade.md", seg(rev + "\n[Shot 2] Fade to black. The room goes quiet."))
    r, _, _ = audit_file(p)
    cases.append(("脏：反转后转场 → EB1", bool(r) and "EB1" in r[0]))
    # 3 脏：环境总述
    p = w("SEG01_env.md", seg(
        rev + "\n[Shot 2] The corridor is empty. Cold light lies across the concrete. "
              "The cabinet wall goes to black."))
    r, _, _ = audit_file(p)
    cases.append(("脏：反转后环境总述 → EB1", bool(r) and "EB1" in r[0]))
    # 4 净：H3 常规换镜句不得误报
    p = w("SEG01_cut.md", seg(
        rev + "\n[Shot 2] At 00:03.400, the shot cuts to a medium close-up of <Subject 2> "
              "in the doorway; her chin comes up."))
    r, _, _ = audit_file(p)
    cases.append(("净：the shot cuts to <Subject> 不误报", not r))
    # 5 净：反转答案物件特写（EBA 正解）豁免
    p = w("SEG01_answer.md", seg(
        rev + "\n[Shot 2] The blank paper lies flat under the lamp, its cut edges machine-straight."))
    r, _, _ = audit_file(p)
    cases.append(("净：答案物件特写豁免", not r))
    # 6 净：无反转点不报红
    p = w("SEG01_none.md", seg("[Shot 1] A close-up of her face.\n[Shot 2] 空镜：走廊。"))
    r, _, _ = audit_file(p)
    cases.append(("净：无申报不报红", not r))
    # 7 跨段：段末申报「功能：转折」→ 下一 SEG 首镜空镜
    p1 = w("SEG10_turn.md", seg("[Shot 1] She snaps the sheet open; her eyes lift. [反转]",
                               head="- 功能：转折\n", n=10))
    p2 = w("SEG11_next.md", seg("[Shot 1] 空镜：走廊无人，灯灭了。\n[Shot 2] She steps in.",
                                head="- 功能：结算\n", n=11))
    # p1 用显式标记且是段末镜 → 自动跨到 p2
    r, _, _ = audit_file(p1)
    cases.append(("跨段：段末反转 → 下一段首镜空镜命中", bool(r) and "EB1" in r[0]))
    # 8 段级申报兜底
    p3 = w("SEG20_turn.md", seg("[Shot 1] She snaps the sheet open.",
                                head="**本段推进**\n- 功能：转折\n"))
    p4 = w("SEG21_next.md", seg("[Shot 1] 空镜：走廊无人。", head="- 功能：结算\n"))
    r, _, _ = audit_file(p3)
    cases.append(("段级申报：功能：转折 兜底生效", bool(r) and "EB1" in r[0]))
    # 9 合排稿（多个 detailed_description 单元）：跨单元而不是跨文件
    comp = """# 合排稿

## SEG01
- 功能：转折
detailed_description:
[Shot 1] She snaps the sheet open. [反转]

overall_soundscape:
silence.

## SEG02
- 功能：结算
detailed_description:
[Shot 1] 空镜：走廊无人，灯灭了。

overall_soundscape:
silence.
"""
    p5 = w("SEG30_compiled.md", comp)
    r, _, _ = audit_file(p5)
    cases.append(("合排稿：跨单元首镜命中", bool(r) and "EB1" in r[0]))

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
    paths = [a for a in args if not a.startswith("--")]
    total_r = total_y = 0
    for path in paths:
        if not os.path.isfile(path):
            print("== 跳过（文件不存在）: %s ==" % path)
            continue
        reds, yellows, notes = audit_file(path)
        print("=" * 66)
        print("反转边界机检（§18.10 · EB1/EB2）: %s" % path)
        print("-" * 66)
        for n in notes:
            print("  " + n)
        for x in reds:
            print("  " + x)
        for x in yellows:
            print("  " + x)
        if not reds and not yellows:
            print("  ✅ 反转边界无红灯")
        print("红灯 %d · 黄灯 %d" % (len(reds), len(yellows)))
        print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(reds), len(yellows)))
        total_r += len(reds)
        total_y += len(yellows)
    # 注意：这一行刻意不写「红灯 N · 黄灯 M」格式。
    # 一键体检.py 用该格式正则累加，若总计行也命中，单文件会被双计（1 红显示成 2 红）。
    print("总计：红 %d / 黄 %d" % (total_r, total_y))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (total_r, total_y))
    return 1 if total_r else 0


if __name__ == "__main__":
    sys.exit(main())
