# -*- coding: utf-8 -*-
# ============================================================================
# 2026-11-15 第六十八轮修正（量具错，不是稿子错）：
#   ① strip_html 原来用 `<[^>]+>` 剥标签，把 H3 的占位符 `<Subject N>` / `<Picture N>` / `<d>`
#      一起当 HTML 标签吃掉 → **系统性低报 248–291 字符**。实测七份稿：E02_SEG02 真值 7103
#      却被判 6864 = **假绿**。修法＝剥标签前先把这三个占位符换成哨兵、剥完还原。
#   ② 新增 **J-B1 余额判据**（绝对量）：固定开销 ≤ 7000 − DD 下限。原「占比 ≤55%」降为读数，
#      因为占比的分母（总长）正是自己要控的变量，属自指；且角色一多必然红，不是缺陷。
#   ③ 新增 `--split N` 预算预演。**修正 §198 的算术**：每个生成单元各有 7000 额度，
#      拆段不是「一份额度被 N 均分」，`7000 − N×固定开销` 维度不成立。
#   ④ 口径统一：提交正文 = ```text 围栏内；块外 `#` 头注释不进 prompt，也不再计入 L1。
# 判据依据与旧口径见下方原 docstring（保留不删）。
# ============================================================================
# canonical（2026-11-08d · 晚间回看吸收）：本文件是「H3 prompt 长度预算闸门」的唯一真相源。
# 桌面 重燃/03w_长度预算机检.py 是同日 21:59 的项目快照，保留不动；改判据改这里。
# 接线四件：registry.json → ai-director-craft.checks 登记；
#           唯一 gate = 流水线.py（Step 2.7' 合排稿自动分流，红黄计入 RESULT_PIPELINE）；
#           一键体检.py 不跑但必须打印 SKIP（防静默假绿）；
#           _selftest.py W5 静态守卫锁死，文档承诺会漂移、守卫不会。
# 为什么接线：脚本 21:59 造出，22:28 交付稿带 19 个 RED 落地，
#   而 logs/机检汇总.md 22:26/22:29 两次仍写「0 红 0 黄 OK」——
#   那两次绿灯来自顺序门禁与 LoRA 审计，不含本闸门（翻车库 155/156 同型）。
# 判据依据（官方 7000 字符硬上限 / 本地 ComfyUI 不拦 / DD 350–500 words）见下方原 docstring。
# ============================================================================
"""
03w_长度预算机检.py —— H3 prompt 长度预算闸门（2026-11-08 第四十六轮）

**为什么要有这道闸门（内核 §183）**

1. **官方硬上限 7000 字符**，超了是 **rejected（拒绝），不是 truncated（截断）**。
   来源（4 个独立源交叉）：
   - MiniMax H3 API 文档：`Prompts cap at 7,000 characters on the create endpoint`
   - minimax-h3-spec 校验规则：`prompt is 7412 characters, limit is 7000` →
     `Prompt over the character ceiling | Cut to under 7,000 characters`
   - dev.to 实测：`Prompt length: Up to 7,000 characters. Longer prompts are rejected, not truncated.`
   - Atlas Cloud 中文整理：`提示詞長度 7000 個字元`

2. **⚠️ 本地 ComfyUI 不拦这个**（本轮实测）：
   `comfy/text_encoders/minimax.py` 的 `tokenize_with_weights` 只在**单个文本段**
   tokenize 出多批时抛 `MiniMax H3 text segment exceeds the supported prompt length.`；
   **整条 prompt 的字符总数没有任何检查，也没有任何截断**。
   → **本地跑得通 ≠ 稿子可交付**。上云会被直接拒绝。
   → 这是「工具也会骗你」的第 N 例。

3. **官方对 detailed_description 的建议长度是 350–500 个英文字（words，不是 characters）**
   （aigen.tw 整理的官方六段式规格：「detailed_description 建議 350~500 個英文字」）。
   ⚠️ 抄工序不能抄交付格式（§139/§183）：**拿 500 字符当基准去算倍数是错的**，
   词数 ≈ 字符数 ÷ 6，350 词 ≈ 2100 字符。

**本闸门判什么（全部可机械判定，不含开集词表）**

| 级别 | 判据 | 依据 |
|---|---|---|
| **L1** | 整条 prompt 字符数 > 7000 | 官方硬上限（RED） |
| **L2** | detailed_description 词数 > 500 | 官方建议 350–500 词（RED，超 1.6x 起） |
| **L3** | 同一句在文件里重复 ≥4 次 | boilerplate 复制（YELLOW）——复制即浪费预算 |
| **L4** | 解析 0 个六段式块 | fail-closed（RED） |
| **L5** | 某段画风总述里的灯位从句与该段场景不符 | 样板把场景光也复制了（YELLOW） |

**L5 的判定方式**：画风总述里 `lit by X in CG three-point lighting` 的 X 与该段
`subject_definitions` 里声明的场景/时间关键词矛盾时报（如冷宫段写 `warm hall light`）。

fail-closed：解析 0 块 → RED（不报"OK"）。

用法：
  python 03w_长度预算机检.py <H3包.html>
  python 03w_长度预算机检.py --words <文件>      # 只看逐段长度表
"""
import io
import os
import re
import sys
import html
import collections

LIMIT_CHARS = 7000          # 官方硬上限
DD_WORDS_MAX = 500          # 官方建议 350–500 words
DD_WORDS_MIN = 350
DUP_THRESHOLD = 4           # 同一句重复 ≥4 次 = boilerplate

# ---- J-B1 余额判据（2026-11-15）----
# 7000 是绝对上限；一个单元里「除 DD 以外」的固定开销不能把正文挤到官方下限以下。
# DD 下限 350 词 ≈ 2100 字符（英文 6 字符/词，本库 7 份稿实测 5.9–6.3）。
CHARS_PER_WORD = 6
RESERVE_MIN = DD_WORDS_MIN * CHARS_PER_WORD        # 2100
FIXED_MAX = LIMIT_CHARS - RESERVE_MIN              # 4900
# 旧口径 J-B1（固定开销占比 ≤55%）降为「读数」，不再判红——见文件头 2026-11-15 第 ② 条。
RATIO_REPORT = 0.55
GPU_MIN_PER_UNIT = 11.7     # 本机 H3 单次实测（分钟），用于 --split 算力账

FIELDS = ["subject_definitions", "summary", "retention_analysis",
          "detailed_description", "overall_soundscape", "non_diegetic_music"]

# H3 占位符：不是 HTML 标签，剥标签时必须保住（否则低报，见文件头第 ① 条）
H3_PLACEHOLDER = re.compile(r"<(?:Subject|Picture)\s*\d+>|<d>|</d>")

# 场景 → 应该用哪类光（用于 L5）
# ⚠️ 2026-11-08 修正（重要）：这张表**逐段比对**，不是全局 grep。
# 早先版本我用「全局统计 lit by X 出现次数」得出「13 段冷宫都写着 warm hall light」
# —— **那是错的**：那 13 段是 E02/E03 的**花厅段**（暖厅光对花厅是对的），
# 冷宫段（块1-5）实测灯位是 `cold moonlight`，晨戏段（块6-8）是 `warm morning daylight`。
# 教训同 §168：**先给每个东西一个身份，再去数它** —— 拿全局计数当逐段检查，
# 会把「这盏灯在这个场景对不对」问成「这盏灯出现了几次」。
SCENE_LIGHT = [
    # (场景关键词正则, 该场景**不该**用的光, 提示)
    (r"cold palace|dim night|moonlit|night", r"warm hall light|warm afternoon|warm morning daylight",
     "冷宫/夜戏"),
    (r"boudoir|morning|wake|awake", r"warm hall light|warm afternoon|cold moonlight",
     "闺房/晨戏"),
    (r"flower hall|tea table|afternoon", r"cold moonlight|warm morning daylight",
     "花厅/午后"),
]


def submitted_of(raw):
    """提交正文 = ```text 围栏内的内容；无围栏则整份文件。

    2026-11-15：提交器 `_run_h3.py` 已同步改为取围栏内（块外的 `#` 头注释是人看的，不进 prompt）。
    两台闸门必须同分母 —— 否则出现「长度闸 6672 绿 / 提交器 7030 红」这种双口径对不上。
    """
    m = re.search(r"```text\s*(.*?)```", raw, re.S)
    return (m.group(1) if m else raw).strip()


def strip_html(s):
    """剥 HTML 标签，但**必须保住 H3 占位符**。

    2026-11-15 第六十八轮实测：旧版用 `<[^>]+>` 一刀切，把 `<Subject 1>`（11 字符）、
    `<Picture 1>`、`<d>` 全当 HTML 标签替换成 1 个换行 → 七份稿低报 248–291 字符；
    `E02_SEG02` 真值 7103 被判 6864（假绿）。占位符是**要发给 API 的正文**，不是标记。
    """
    held = []

    def _hold(m):
        held.append(m.group(0))
        return "\x00%d\x00" % (len(held) - 1)

    s = H3_PLACEHOLDER.sub(_hold, s)
    s = re.sub(r"<script.*?</script>", "", s, flags=re.S)
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "\n", s)
    s = html.unescape(s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: held[int(m.group(1))], s)
    return re.sub(r"\n{3,}", "\n\n", s)


def blocks_of(t):
    """按 `^subject_definitions:` 切出每个六段式块。"""
    out = []
    pos = 0
    while True:
        m = re.search(r"^subject_definitions\s*:", t[pos:], re.M)
        if not m:
            break
        st = pos + m.start()
        m2 = re.search(r"^subject_definitions\s*:", t[st + 10:], re.M)
        en = st + 10 + m2.start() if m2 else len(t)
        out.append((st, en, t[st:en]))
        pos = st + 10
    return out


def field_of(body, key):
    m = re.search(key + r"\s*:(.*?)(?=\n\s*(?:" + "|".join(FIELDS) + r")\s*:|\Z)",
                  body, re.S)
    return m.group(1).strip() if m else ""


HEAD_PAT = re.compile(r"(E\d\d\s*·\s*段\s*\d[^\n]{0,40}|E\d\d[^\n]{0,60}|《[^\n]{0,60}》|\d+\.\s*E\d\d[^\n]{0,50})")


def head_of(t, st):
    r"""取块前最近的**章节标题**（只认 E\d\d · 段 / E\d\d / 《》/ N. E\d\d 形式）。
    ⚠️ 2026-11-08 修：早先版本取「块前最后一行非空」，结果把
    overall_soundscape 的音乐描述当成了段标题 —— 判据自己的输出必须先自证。
    """
    chunk = t[max(0, st - 800):st]
    ms = list(HEAD_PAT.finditer(chunk))
    if ms:
        return ms[-1].group(0).strip()[:42]
    return "(无标题)"


def words(s):
    return len(s.split())


# ---------------------------------------------------------------- 自检
def _mk_block(dd, sd="A thin woman in a grey robe."):
    return ("subject_definitions:\n<Subject 1> %s\n\n"
            "summary: A test block for the length gate.\n\n"
            "retention_analysis: Keep the same face and the same robe.\n\n"
            "detailed_description:\n%s\n\n"
            "overall_soundscape: room tone.\n\n"
            "non_diegetic_music: none.\n" % (sd, dd))


def _dd_n_words(n):
    """造 n 词左右的 dd，每句都带 Shot 号保证不触发 L3 重复判据。"""
    out, i = [], 1
    while len(" ".join(out).split()) < n:
        out.append("[Shot %d] The camera holds a steady frame on her face as the cold light "
                   "slides across the room and she turns her head slowly toward the left "
                   "edge of the frame without a single word." % i)
        i += 1
    return " ".join(out)


def _selftest():
    """自检：L1/L2/L3/L4 逐条命中 + 合规稿 0 红。

    2026-11-12 新增。L4 是 fail-closed 守卫（解析 0 块必须报红），
    L1 是官方硬上限（超了上云直接 rejected，不是 truncated），两条都不许静默放过。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="lenbudget_st_")
    ok = fail = 0
    n = [0]

    def run(text=None, path=None):
        if path is None:
            n[0] += 1
            path = os.path.join(tmp, "c%02d.txt" % n[0])
            io.open(path, "w", encoding="utf-8").write(text)
        r = subprocess.run([sys.executable, here, path], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "")

    def case(name, text, want_red, codes=(), want_yellow=False):
        nonlocal ok, fail
        rc, out = run(text)
        m = re.search(r"RESULT_RED=(\d+)", out)
        reds = int(m.group(1)) if m else -1
        hit = [c for c in codes if re.search(r"\b%s\b" % c, out)]
        good = (reds == 0 if want_red == 0 else reds >= want_red) and len(hit) == len(codes)
        if want_yellow:
            good = good and "RESULT_YELLOW" in out and not re.search(r"RESULT_YELLOW=0\b", out)
        if good:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  rc=%s reds=%s 命中=%s" % (name, rc, reds, hit))

    try:
        good_dd = _dd_n_words(420)
        case("A 合规稿（dd≈420 词）→ 0 红", _mk_block(good_dd), 0)

        # B 超官方硬上限 7000 字符（注意：英文短词多，1300 词只有约 6800 字符，
        #   够不到硬顶，所以这里按 1600 词造，约 8100 字符）
        case("B 总长 >7000 字符 → L1", _mk_block(_dd_n_words(1600)), 1, ("L1",))

        # C dd 超 500 词建议上限
        case("C dd 620 词 → L2 红", _mk_block(_dd_n_words(620)), 1, ("L2",))

        # D 解析 0 块 → fail-closed
        case("D 无六段式块 → L4（fail-closed）",
             "这是一段普通文本，没有六段式字段头。\n", 1, ("L4",))

        # E 同句重复 ≥4 次 → L3 黄（预算浪费，不阻塞但要报）
        dup_sent = "The same boilerplate sentence repeats itself here."
        case("E 同句重复 5 次 → L3",
             _mk_block((dup_sent + " ") * 5 + _dd_n_words(360)), 0, ("L3",), want_yellow=True)

        # F 用法错误 → rc=2
        rc, out = run(path=os.path.join(tmp, "nope.txt"))
        if rc == 2:
            ok += 1
            print("  PASS  F 文件不存在 → rc=2")
        else:
            fail += 1
            print("  FAIL  F 文件不存在  rc=%s" % rc)

        # G 占位符不许被当 HTML 标签吃掉（2026-11-15 回归：这是假绿的来源）
        #   造一段：正文 1080 词（≈5450 字符）+ 160 个 `<Picture 1>`（1760 字符）
        #   真值 ≈7210 > 7000 必报 L1；若占位符被吃掉则只剩 ≈5610，会漏报。
        dd_tags = _dd_n_words(1080) + " " + ("<Picture 1> " * 160)
        case("G 占位符计入长度（真值≈7210 → L1）", _mk_block(dd_tags), 1, ("L1",))

        # H J-B1 余额判据：固定开销 >4900 而总长仍 <7000（旧口径只查 L1 会放过）
        long_sd = "<Subject 1> is " + ("a tall woman with a narrow jaw and a still face, " * 90) + "done."
        blk_h = ("subject_definitions:\n%s\n\n"
                 "summary: A test block.\n\n"
                 "retention_analysis: %s\n\n"
                 "detailed_description:\n%s\n\n"
                 "overall_soundscape: room tone.\n\n"
                 "non_diegetic_music: none.\n"
                 % (long_sd, "Keep the same face. " * 30, _dd_n_words(320)))
        case("H 固定开销 >4900 但总长 <7000 → J-B1", blk_h, 1, ("J-B1",))

        # I --split 预算预演必须打印每单元额度（口径回归：N 不瓜分 7000）
        sp = os.path.join(tmp, "c_split.txt")
        io.open(sp, "w", encoding="utf-8").write(_mk_block(_dd_n_words(420)))
        r = subprocess.run([sys.executable, here, sp, "--split", "2"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        if "每单元正文额度" in (r.stdout or "") and r.returncode == 0:
            ok += 1
            print("  PASS  I --split 2 打印每单元额度")
        else:
            fail += 1
            print("  FAIL  I --split 2  rc=%s" % r.returncode)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 1:
        print("用法: python 03w_长度预算机检.py <H3包.html>")
        return 2
    path = args[0]
    if not os.path.exists(path):
        print("❌ 文件不存在：%s" % path)
        print("   用法：python 03w_长度预算机检.py <H3包.html>")
        return 2

    raw = io.open(path, encoding="utf-8", errors="ignore").read()
    # .md/.txt：只解析围栏内正文（= 提交器实际发送的部分）；.html：整份按块解析
    t = strip_html(raw if path.lower().endswith((".html", ".htm")) else submitted_of(raw))
    blocks = blocks_of(t)

    red, yellow, notes = [], [], []

    # ---- L4 fail-closed ----
    if not blocks:
        print("RED L4 解析到 0 个六段式块（fail-closed）")
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1

    # ---- L1 / L2 / J-B1 / L5 逐块 ----
    lens = []
    for st, en, body in blocks:
        L = {k: field_of(body, k) for k in FIELDS}
        tot = sum(len(v) for v in L.values())
        ddw = words(L["detailed_description"])
        fixed = tot - len(L["detailed_description"])   # 除 DD 外的固定开销
        nshot = len(re.findall(r"\[Shot \d+\]", L["detailed_description"]))
        head = head_of(t, st)
        lens.append((head, tot, ddw, nshot, L, fixed))

        if tot > LIMIT_CHARS:
            red.append("L1 %s：总长 %d 字符 > 官方上限 %d（超 %d，%0.1f%%）—— 上云会被拒绝"
                       % (head, tot, LIMIT_CHARS, tot - LIMIT_CHARS,
                          (tot - LIMIT_CHARS) / LIMIT_CHARS * 100))
        if ddw > DD_WORDS_MAX:
            red.append("L2 %s：detailed_description %d 词 > 官方建议上限 %d 词（%.1fx）"
                       % (head, ddw, DD_WORDS_MAX, ddw / DD_WORDS_MAX))
        elif ddw < DD_WORDS_MIN:
            yellow.append("L2 %s：detailed_description 仅 %d 词 < 官方建议下限 %d 词（可能内容不足）"
                          % (head, ddw, DD_WORDS_MIN))

        # J-B1 余额判据（绝对量，2026-11-15 新增）：
        # 固定开销吃掉的部分，不能把正文挤到官方下限以下。占比只报不判。
        if fixed > FIXED_MAX:
            reserve = LIMIT_CHARS - fixed
            red.append("J-B1 %s：固定开销 %d 字符 > 上限 %d —— 正文只剩 %d 字符（≈%d 词），"
                       "低于官方下限 %d 词；先砍重复层，或减实体数"
                       % (head, fixed, FIXED_MAX, max(0, reserve),
                          max(0, reserve) // CHARS_PER_WORD, DD_WORDS_MIN))

        # L5 灯位与场景是否矛盾
        # ⚠️ 口径：只看**画风总述里的灯位从句**（`lit by X in CG three-point lighting`），
        #    不看描述层里角色真正被照亮的方式 —— 后者本来就是每段各写。
        sd = L["subject_definitions"]
        for scene_pat, bad_pat, scene_name in SCENE_LIGHT:
            if re.search(scene_pat, sd, re.I):
                m2 = re.search(r"lit by ([^,]{3,40}?) in CG three-point lighting",
                               L["detailed_description"], re.I)
                if m2 and re.search(bad_pat, m2.group(1), re.I):
                    yellow.append("L5 %s：%s 的画风总述写着 `%s`（样板把场景光也复制了）"
                                  % (head, scene_name, m2.group(1)))

    # ---- L3 boilerplate 重复 ----
    cnt = collections.Counter()
    for _, _, _, _, L, _ in lens:
        for s in re.split(r"(?<=\.)\s+", L["detailed_description"]):
            s = s.strip()
            if len(s) >= 15:
                cnt[s] += 1
    waste = 0
    for s, c in cnt.most_common():
        if c < DUP_THRESHOLD:
            continue
        w = (c - 1) * (len(s) + 1)
        waste += w
        yellow.append("L3 同一句重复 ×%d（%d 字，浪费 %d 字符）：%s"
                      % (c, len(s), w, s[:70]))
    if waste:
        notes.append("L3 boilerplate 浪费合计 %d 字符" % waste)

    # ---- L1w 提交正文口径（2026-11-15 新增）----
    # 提交器 `_run_h3.py` 发的是**围栏内正文**（块外 `#` 头注释不进 prompt）；
    # 它自己的静态守卫（L189）也按这个长度判 7000。所以 L1（字段和）不够，还要报 L1w。
    # 仅对纯文本稿启用（.html 包按块交付，全文长度无意义）。
    if not path.lower().endswith((".html", ".htm")):
        submitted = submitted_of(raw)
        field_sum = sum(x[1] for x in lens)
        if len(submitted) > LIMIT_CHARS:
            red.append("L1w 提交正文 %d 字符 > %d（字段和 %d，字段间标签 %d）"
                       % (len(submitted), LIMIT_CHARS, field_sum,
                          len(submitted) - field_sum))

    # ---- 输出 ----
    if "--words" in sys.argv:
        print("%-40s %8s %7s %6s %9s %8s %6s" % ("段", "总字符", "DD词", "Shot", "字符/Shot", "固定开销", "占比"))
        for head, tot, ddw, nshot, _, fixed in lens:
            print("%-40s %8d %7d %6d %9.0f %8d %5.0f%%"
                  % (head, tot, ddw, nshot, tot / max(1, nshot), fixed, fixed / max(1, tot) * 100))
        print()
        over = [x for x in lens if x[1] > LIMIT_CHARS]
        print("共 %d 块｜超 %d 块（%d）｜总长均值 %.0f｜最大 %d｜固定开销上限 %d"
              % (len(lens), len(over), LIMIT_CHARS,
                 sum(x[1] for x in lens) / len(lens), max(x[1] for x in lens), FIXED_MAX))
        return 0

    # ---- --split N 预算预演（2026-11-15 新增）----
    # 口径：**每个生成单元各有自己的 7000 额度**，N 不瓜分额度。
    #   每单元可用正文 = 7000 − 固定开销（这是唯一的可行性条件，与 N 无关）
    #   N 决定的是「同一场戏要付几次算力 + 几次固定开销」
    if "--split" in sys.argv:
        try:
            N = int(sys.argv[sys.argv.index("--split") + 1])
        except (IndexError, ValueError):
            print("用法: --split N（N=同一场戏拆成几个生成单元）")
            return 2
        print("═" * 72)
        print("拆段预算预演：N=%d 个生成单元" % N)
        print("═" * 72)
        for head, tot, ddw, nshot, _, fixed in lens:
            quota = LIMIT_CHARS - fixed
            dd_len = tot - fixed
            chars_per_shot = dd_len / max(1, nshot)
            cap_shots = quota / max(1, chars_per_shot)
            print("段：%s" % head)
            print("  固定开销/单元 %d｜每单元正文额度 %d 字符（≈%d 词）"
                  % (fixed, quota, quota // CHARS_PER_WORD))
            print("  当前 DD %d 字符 / %d 镜 = %.0f 字符/镜 → 该额度约可容 %.1f 镜"
                  % (dd_len, nshot, chars_per_shot, cap_shots))
            print("  N=%d 总算力 %.1f 分钟｜总字符 %d（各单元各自 ≤7000，不是共享一个池）"
                  % (N, N * GPU_MIN_PER_UNIT, N * (fixed + dd_len)))
            if quota < RESERVE_MIN:
                print("  判定：**该段固定开销已超上限**（余额 %d < %d）→ 拆 N 段也救不了，"
                      "必须先砍重复层或减实体" % (quota, RESERVE_MIN))
            elif cap_shots < nshot:
                print("  判定：按当前密度，每单元只装得下 %.1f 镜 < 现有 %d 镜 → 拆成 %d 段才装得下"
                      % (cap_shots, nshot, N))
            else:
                print("  判定：不拆也装得下（额度 %d ≥ 现有正文 %d）→ 拆段只买「更短单镜」，不买容量"
                      % (quota, dd_len))
        print("─" * 72)
        print("算力账：每单元 %.1f 分钟（本机实测），N 份额外固定开销 = N×(固定开销) 字符的注意力税"
              % GPU_MIN_PER_UNIT)
        return 0

    print("═" * 72)
    print("文件：%s" % os.path.basename(path))
    print("六段式块：%d 段" % len(lens))
    over = [x for x in lens if x[1] > LIMIT_CHARS]
    print("超 7000 字符：%d 段（%s）"
          % (len(over), ", ".join(x[0][:18] for x in over) or "无"))
    print("总长：均值 %.0f｜最大 %d｜DD 词数均值 %.0f"
          % (sum(x[1] for x in lens) / len(lens), max(x[1] for x in lens),
             sum(x[2] for x in lens) / len(lens)))
    print("固定开销：均值 %d｜上限 %d（= 7000 − %d 词×%d 字符）｜占比均值 %.0f%%（只报不判）"
          % (sum(x[5] for x in lens) / len(lens), FIXED_MAX, DD_WORDS_MIN, CHARS_PER_WORD,
             sum(x[5] for x in lens) / max(1, sum(x[1] for x in lens)) * 100))
    print("═" * 72)
    for r in red:
        print("RED    " + r)
    for y in yellow:
        print("YELLOW " + y)
    for n in notes:
        print("·      " + n)
    print("─" * 72)
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(red), len(yellow)))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
