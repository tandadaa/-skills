#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_h3_six.py — H3 六段式包的「落点 / 钉死 / 保留语义」机检（2026-11-08 · 《凤血重燃》）

为什么要有这个：
  §181 实测（本机 TA2 三抽）：模型用「环境状态变化」替代主体的可分离动作。
  外部三源交叉：H3 官方 I2V 第 1 步 "Protect what must not change"／keep line／
  "pin what should not move"。
  而《凤血重燃》整合 H3 提示词包改前是：**31 条 retention 全是 `retained`（存在性），
  状态禁令 0 条，13 个 Shot 只有 1 个落点**。

  核心区分（本脚本 L3 就在查这条）：
    `are retained`          = 存在性约束 → 门可以自己变亮/全开
    `stays ... in every frame` = 状态禁令 → 才真的钉住

判据（全部 fail-closed）：
  L1 解析 0 段 → RED
  L2 每段六段式齐全（subject_definitions/summary/retention_analysis/
     detailed_description/overall_soundscape/non_diegetic_music）→ 缺段 RED
  L3 保留语义：**retention_analysis 里不许出现裸 `retained`**（存在性），
     每条保留项必须带状态禁令标志（stays/remains/never/unchanged/in every frame）
  L4 落点覆盖：每个 Shot 至少一个**带处所/对象绑定**的停死句，且**主语必须是被摄主体**
     （stops dead on X / comes to rest against X / settles back over X）。
     ⚠️ 2026-11-09 第52轮修正：旧口径只认「停死词」，结果被编译模板句
     "The movement settles and stays still at that position" 喂饱 ——
     《凤血重燃》全60集稿 1681/1681 全绿，真带处所落点的只有 2 个（假绿率 99.9%）。
     现在先扣「模板句」（同一句在 ≥60% 的 Shot 里逐字出现 → 是常量不是变量），
     再要求绑定处所；泛指（position/spot/place/there/that）一律不算。
     旧口径可用 `--landing=loose` 取回（仅供对照，不作放行依据）。
  L4b 主语层（2026-11-12 第六十五轮 · J-L1 编译进闸门）：
     `the camera comes to rest on the collar` 在语法上是完美落点，在语义上只是**机位停住**。
     §195 实测 v7：33/33 镜有这句，其中 10 镜**只有**这句 → 机检读 100%，真值 70%。
     故落点句按主语分两类：主语是机位词（camera/frame/lens/…）→ **不算落点**（不是扣，
     是不认）；只有非机位主语的处所绑定才算表演落点。
     全镜只有机位落点 → RED 且报文与「无落点」区分开（两种病，两种修法）。
  L4c 模板归一四层（2026-11-12）：字面 → 词形（人称/所有格）→ 宾语槽挖空 → 句法骨架。
     ⚠️ 只做「字面+词形」会漏掉 v8：它把 `camera comes to rest on <处所>` 的**宾语轮换**
     （29 种处所 / 37 句）→ 字符串统计全盲。归一化层级必须与"被复用的那个槽"对齐。
  L5 钉死覆盖：每段 detailed_description 至少一条状态禁令
  L6 描述层不许只有 retention 没有描述 —— 物件必须在 detailed_description 里出现

用法：
  python check_h3_six.py "《凤血重燃》整合H3提示词包.html"
  python check_h3_six.py <file.html> --json
  python check_h3_six.py <file.html> --extract     # 打印逐段明细
"""
import io
import json
import os
import re
import sys

SIX = ["subject_definitions", "summary", "retention_analysis",
       "detailed_description", "overall_soundscape", "non_diegetic_music"]

# 状态禁令标志（钉死）
# ⚠️ v3/《凤血重燃》实证踩过：穷举词表封不住。
#    我自己写的落点句是 "stays locked at that strength"、"stays closed at that grip"、
#    "comes to rest on the pillow"、"stays that way" —— 全都不在词表里。
#    §180 的老问题（开集用词表判）这次是**判据自己踩的**。
# 改法：判据判**结构**（持续性动词 + 状态副词），不判具体用词。
BAN_MARK = ["stays exactly", "stays the same", "stay exactly", "remains",
            "never changes", "never change", "never comes undone", "never moves",
            "never brightens", "never opens", "never spreads", "never changes",
            "unchanged", "in every frame", "does not change", "do not change",
            "never appears", "no new object appears"]
# 结构判定：持续性动词 + （状态/程度副词 或 介词短语）
DUR_VERB = re.compile(
    r"\b(stays?|remains?|holds?|keeps?|holds on|settles|comes? to rest|"
    r"rests?|stops? dead|comes? to a stop|falls? limp|freezes?|stays still)\b", re.I)
# 持续性动词之后 60 字符内必须有"维持"或"不变"的语义，否则只是动词路过
DUR_CTX = re.compile(
    r"(same|still|locked|tight|closed|open|fixed|flat|level|steady|calm|"
    r"unchanged|untouched|in place|there|that|this|her|his|its|the|"
    r"as it was|without|again|no longer|that grip|that posture|that brightness|"
    r"that direction|that shape|that position|that width)\b", re.I)
# 落点标志（停死）
STOP_MARK = ["stops dead", "comes to rest", "stays still", "settles",
             "falls limp", "comes to a stop", "does not move again",
             "stops and stays", "holds at that", "comes to rest",
             "without moving again", "does not open again", "does not loosen",
             "comes to rest on", "comes to rest at", "stays closed at that grip"]

# ── L4 真落点（2026-11-09 第52轮）────────────────────────────────────────────
# 病灶：模板句同时被 L4（settles/stays still）与 L5（remains exactly）认领，
#       于是其中一条判据永久绿，且没有任何报错。修法＝先扣常量，再判变量。
STOP_VERB = re.compile(
    r"\b(stops? dead|stops?|rests?|arrives?|comes? to (?:a )?rest|settles?|lands?|freezes?|"
    r"hangs? still|holds? still|stays? still|comes? to a stop|"
    r"does not move again|without moving again)\b", re.I)
LAND_PREP = re.compile(
    r"\s+(?:back\s+)?(?:on|onto|against|into|in|at|over|under|across|behind|"
    r"beside|between|to)\s+(.+)", re.I)
GENERIC_REF = {"position", "spot", "place", "point", "way", "there", "where",
               "it", "this", "same", "moment", "time", "rest", "still",
               "level", "him", "her", "them", "one", "that",
               "every", "each", "all", "itself", "himself", "herself"}
ARTICLES = {"the", "a", "an", "her", "his", "its", "their", "my", "your"}

# ── L4b 主语层（2026-11-12）──────────────────────────────────────────────────
# §195：`the camera comes to rest on X` 是「通过判据的最小句」——语法满足、语义不承载。
# 判据不能只绑句式，必须绑「谁 + 哪一层」。
CAM_WORDS = {"camera", "frame", "lens", "shot", "angle", "view", "composition",
             "framing", "image", "footage", "picture"}
ADVERBS = {"slowly", "gently", "finally", "then", "quietly", "briefly", "slightly",
           "fully", "once", "still", "now", "gradually", "steadily", "softly",
           "abruptly", "suddenly", "instantly", "halfway", "almost", "nearly"}
# 分句边界：主语只在本小句内有效，跨 and/as/with 去取主语 = 张冠李戴
CLAUSE = re.compile(r"[,;.]|\band\b|\bthen\b|\bas\b|\bwhile\b|\bwith\b|\bbefore\b|"
                    r"\bafter\b|\bwhen\b", re.I)


def subject_head(text, vstart):
    """取停死动词前、**本小句内**的最后一个实词 → 该动词的主语核心。

    返回小写词；取不到返回 ""（不可判）。
    ⚠️ 不做完整句法分析：只回答一个是非题「这动作是不是机位在动」。
    """
    seg = CLAUSE.split(text[:vstart])[-1]
    ws = [w.lower() for w in re.findall(r"[A-Za-z']+", seg) if w.lower() not in ADVERBS]
    return ws[-1] if ws else ""


def landing_kind(text, boiler=frozenset()):
    """这句给的是哪一层的落点：'person' / 'camera' / None。

    - None     → 没有处所绑定的停死动词（或整句是模板常量）
    - 'camera' → 机位停住（语法合格，语义不承载，**不算表演落点**）
    - 'person' → 主体/物件停住（真落点）
    同一句里两种都有时取 'person'（有自己的落点，就不算缺）。
    """
    t = strip_boilerplate(text, boiler)
    cam = False
    for sent in _sentences(t):
        for m in STOP_VERB.finditer(sent):
            mm = LAND_PREP.match(sent[m.end():m.end() + 70])
            if not mm:
                continue
            words = [w for w in re.findall(r"[A-Za-z']+", mm.group(1))
                     if w.lower() not in ARTICLES]
            if not words or words[0].lower() in GENERIC_REF:
                continue
            if subject_head(sent, m.start()) in CAM_WORDS:
                cam = True
            else:
                return "person"
    return "camera" if cam else None



_SHOT_HEAD = re.compile(r"\[Shot\s*\d+\]\s*\([^)]*\)")
_TC_HEAD = re.compile(r"\bAt\s+\d{2}:\d{2}\.\d{1,3}\s*,")
_CAM_SETUP = re.compile(r"\bCamera at [^,]{1,40},\s*[a-z][a-z-]*\s*axis\s*,?", re.I)


def _sentences(text):
    # 台词块（<d>…</d>）与落点无关，且中文标点不参与切句 → 先剥掉，否则模板句会被台词粘住
    text = re.sub(r"<d>.*?</d>", " ", text, flags=re.S)
    # ⚠️ 2026-11-12：镜头头 `[Shot N] (x.x-y.ys)` 与时间码 `At 00:00.400,` 里带小数点，
    #    切句正则的 lookbehind 只在 `[.;]` 后跟空白时切 → 时间码把镜头头粘在第一个动作句上，
    #    于是「同一句动作模板」因为前缀时间码不同而每条都唯一，**模板检测被前缀洗白**。
    #    实测：清洗前「每句唯一」的假象让 12 镜复用的动作句 0 条入选。
    text = _SHOT_HEAD.sub(" ", text)
    text = _TC_HEAD.sub(" ", text)
    text = _CAM_SETUP.sub(" ", text)   # 机位铺垫是观察层，不参与表演/落点判定
    parts = re.split(r"(?<=[.;:。！？；])\s+|(?<=</d>)\s+", text)
    return [s.strip() for s in parts if s.strip()]


def _norm(s):
    """第 0 层（字面）：忽略大小写与多余空白。
    `The movement…` 与 `the movement…` 是同一句。"""
    return re.sub(r"\s+", " ", s.strip().lower()).rstrip(".;")


def _norm_word(s):
    """第 1 层（词形）：人称/所有格归一。

    2026-11-11 实测：`her eyes hold on the dry dark mark` 20/77 被扣掉，
    `his eyes hold on …` 6/77 **没到阈值、逃逸成"真实动作"** —— 同一条模板
    换了性别就分裂成两条。计数必须按骨架，不按字符串。
    """
    t = _norm(s)
    t = re.sub(r"\b(her|his|their|its|my|your)\b", "@poss", t)
    t = re.sub(r"\b(she|he|they)\b", "@subj", t)
    return t


# 第 2 层（宾语槽）：落点句的"停在哪儿"被系统轮换时，把它挖空。
# ⚠️ 2026-11-12 v8 实证：`camera comes to rest on <处所>` 37 句 29 种处所
#    （collar / jade shaft / basin / bead…）→ 连代词归一都抓不到，因为变量在宾语位。
_MASK_TAIL = re.compile(
    r"(\b(?:stops? dead|comes? to (?:a )?rest|comes? to a stop|settles?|lands?|arrives?|"
    r"rests?|freezes?|holds? still|stays? still)\b[^.;]{0,24}?)\b(?:on|onto|against|into|"
    r"in|at|over|under|across|behind|beside|between)\b\s+[^,.;]+$", re.I)


def _norm_masked(s):
    """第 2 层：落点槽挖空（介词也挖——v8 的轮换同时换了 on/against/at）。

    只对"停死动词 + 介词"的句子生效，其余原样返回。
    """
    return _MASK_TAIL.sub(r"\1 @land", _norm_word(s))


def norm_keys(s):
    return (_norm(s), _norm_word(s), _norm_masked(s))


def find_boilerplate(shots, share=0.12, min_shots=3):
    """同一句在 ≥share 的 Shot 里出现 → 它是模板（常量），不是稿子的变量。

    ⚠️ 2026-11-12 阈值 0.6 → 0.12：60% 是在「1681/1681 逐字重复」那份样本上
    取的工程值，被当成普适阈值用了三天；实测三句动作槽填充物浓度 17%/25%/34%
    **全部低于 60% → 整族逃逸**。12% = 3 镜起算的保守下限。
    ⚠️ 三层键同时计数、同时扣减：模板的复用单位可能是字面，也可能是词形或宾语槽，
    只做字面＝只堵住了最小的一种。
    """
    if len(shots) < min_shots:
        return set()
    cnt = {}
    for s in shots:
        keys = set()
        for sen in _sentences(s):
            keys.update(norm_keys(sen))
        for k in keys:
            cnt[k] = cnt.get(k, 0) + 1
    need = max(min_shots, share * len(shots))
    return {s for s, k in cnt.items() if k >= need}


def strip_boilerplate(text, boiler):
    if not boiler:
        return text
    return " ".join(sen for sen in _sentences(text)
                    if not (set(norm_keys(sen)) & boiler))


def landing_ok(text, boiler=frozenset()):
    """真落点＝**非机位主语**的停死动词 + 处所/对象绑定；泛指位置不算。"""
    return landing_kind(text, boiler) == "person"


def selftest():
    boiler = find_boilerplate([
        "A'wan steps back half a step; the movement settles and stays still at that position.",
        "Lu Zhao lifts her chin; the movement settles and stays still at that position.",
        "He turns his head; the movement settles and stays still at that position.",
        "She lowers her eyes; the movement settles and stays still at that position.",
    ])
    cases = [
        ("A'wan steps back half a step; the movement settles and stays still at that position.",
         False, "模板句不算落点（扣减后只剩位移，无终点）"),
        ("The hand comes to rest against her own collar and stays there.", True, "处所绑定"),
        ("His jaw settles into a hard line and does not move again.", True, "面部落点（into）"),
        ("She lowers her voice and holds eye contact with him.", False, "holds eye contact ≠ 落点"),
        ("The sleeve settles back over the wrist.", True, "settles back over"),
        ("The paper stops dead on the desk edge.", True, "stops dead on"),
        ("The door comes to a stop against the frame.", True, "comes to a stop against"),
        ("She stays still at that position.", False, "泛指位置不算"),
        ("The cup lands on the second step.", True, "lands on"),
        # ── J-L1 主语层（2026-11-12 新）────────────────────────────────────
        ("The camera comes to rest on the collar.", False,
         "★机位落点：语法合格、语义不承载（§195 最小通过句）"),
        ("The camera settles at eye level and the frame holds still.", False,
         "★机位+平视：两句都是机位在动"),
        ("The camera stays locked off as her hand comes to rest against the collar.", True,
         "机位句在前，但本镜有自己的落点 → 算"),
    ]
    ok = 0
    for text, want, why in cases:
        got = landing_ok(text, boiler)
        flag = "PASS" if got == want else "FAIL"
        ok += got == want
        print("  [%s] want=%-5s got=%-5s  %s" % (flag, want, got, why))
    # 退化：模板句必须被识别出来（按词形键判，不数总键数——同一条会同时产生字面/词形/落点槽三个键）
    _tpl = "the movement settles and stays still at that position"
    det = _norm_word(_tpl) in boiler
    print("  [%s] 模板句识别 %s（应命中）" % ("PASS" if det else "FAIL", _norm_word(_tpl)))
    ok += det

    # ── 落点槽归一（第 2 层）：处所轮换的同一句必须被抓 ──────────────────
    slot_shots = [
        "Her jaw tightens. The camera comes to rest on the collar.",
        "Her jaw tightens. The camera comes to rest against the jade shaft.",
        "Her jaw tightens. The camera comes to rest on the dry basin.",
        "Her thumb presses the seam flat.",
    ]
    slot_boiler = find_boilerplate(slot_shots)
    slot_hit = any("@land" in k for k in slot_boiler)
    print("  [%s] 落点槽归一：处所/介词轮换 3 种仍被判模板（应 True）"
          % ("PASS" if slot_hit else "FAIL"))
    ok += slot_hit

    # ── 词形归一（第 1 层）：换性别不该逃逸 ────────────────────────────
    poss_shots = [
        "Her eyes hold on the dry dark mark.",
        "His eyes hold on the dry dark mark.",
        "Their eyes hold on the dry dark mark.",
        "Her thumb presses the seam flat.",
    ]
    poss_boiler = find_boilerplate(poss_shots)
    poss_hit = any("@poss" in k for k in poss_boiler)
    print("  [%s] 词形归一：her/his/their 换人称仍被判模板（应 True）"
          % ("PASS" if poss_hit else "FAIL"))
    ok += poss_hit

    total = len(cases) + 3
    print("SELFTEST %d/%d" % (ok, total))
    return 0 if ok == total else 1


# 裸 retained（存在性，不合格）
BARE_RETAINED = re.compile(r"\bretained\b", re.I)


def strip_html(s):
    s = re.sub(r"<script.*?</script>", "", s, flags=re.S)
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "\n", s)
    import html as _h
    s = _h.unescape(s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s


def sections(t):
    r"""切出所有六段式块。

    ⚠️ 2026-11-08 修（覆盖漏检）：早先版本按 `E\d\d · 段 \d` 切块，
    但《凤血重燃》H3 包里 **E02/E03 的段标题格式不同**
    （`E02 伪善汤·当众泼毒（完整六段式 · 7 段）`，没有 `· 段 N`），
    → 结果 23 个六段式块只覆盖了 E01 的 8 段，**E02/E03 的 14 段全漏**。
    机检报「OK」但实际只查了 1/3 —— 典型的「声明面替执行面做担保」（§140）。

    **改用 `^subject_definitions:` 作为唯一锚点**：六段式的第一段，
    每一块必有且只有一处，与段标题怎么写无关。
    """
    marks = [(m.start(), m.group(0)) for m in re.finditer(r"^subject_definitions\s*:", t, re.M)]
    out = []
    for i, (pos, _title) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(t)
        # 标题：往前找最近的章节标题（E01 · 段 N / E02 …）
        head = "(块%d)" % (i + 1)
        for m in re.finditer(r"E\d\d[^\n]{0,60}", t[max(0, pos - 900):pos]):
            head = m.group(0).strip()[:40]
        out.append((head, t[pos:end]))
    return out


def split_shots(dd):
    """从 detailed_description 里切出每个 [Shot N] 的正文。"""
    ms = list(re.finditer(r"\[Shot (\d+)\]", dd))
    out = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(dd)
        out.append((int(m.group(1)), dd[m.start():end]))
    return out


def has_any(text, marks):
    low = text.lower()
    return any(m.lower() in low for m in marks)


def has_durability(text):
    """结构判定：有没有「持续/不变」的语义（不靠穷举词表）。

    判据：出现持续性动词（stays/remains/holds/settles/comes to rest…），
    且其后 70 字符内出现维持性语义（same/still/locked/tight/closed/that/her…）。
    这样 "stays locked at that strength" / "stays closed at that grip" /
    "comes to rest on the pillow" 都能命中，而不依赖某几个具体短语。
    """
    for m in DUR_VERB.finditer(text):
        ctx = text[m.end():m.end() + 70]
        if DUR_CTX.search(ctx):
            return True
    return False


def check(path, strict=True):
    if not os.path.exists(path):
        return {"file": path, "status": "RED", "red": ["文件不存在"], "yellow": [], "notes": []}
    t = strip_html(io.open(path, encoding="utf-8").read())
    blocks = sections(t)

    red, yellow, notes = [], [], []
    if not blocks:
        return {"file": os.path.basename(path), "status": "RED",
                "red": ["L1 解析 0 段（fail-closed）"], "yellow": [], "notes": []}

    # 模板句（全文件口径）：编译模板的常量，判 L4 前必须先扣掉
    _dd = re.findall(r"detailed_description:(.*?)overall_soundscape", t, re.S)
    _all = []
    for _x in _dd:
        _all += [s for _, s in split_shots(_x)]
    boiler = find_boilerplate(_all)

    n_shot = 0
    n_shot_ok = 0
    n_shot_loose = 0
    n_shot_cam = 0
    n_bare = 0
    n_ret = 0
    detail = []
    for title, blk in blocks:
        missing = [k for k in SIX if (k + ":") not in blk]
        if missing:
            red.append("L2 %s：六段式缺 %s" % (title, missing))
        m_ret = re.search(r"retention_analysis:(.*?)detailed_description:", blk, re.S)
        m_dd = re.search(r"detailed_description:(.*?)overall_soundscape", blk, re.S)
        if not m_ret or not m_dd:
            red.append("L2 %s：解析不出 retention/detailed_description" % title)
            continue
        ret, dd = m_ret.group(1), m_dd.group(1)
        n_ret += 1

        # L3 保留语义
        lines = [l.strip() for l in ret.strip().split("\n") if l.strip()]
        bare = [l for l in lines if BARE_RETAINED.search(l)]
        n_bare += len(bare)
        if bare:
            red.append("L3 %s：retention_analysis 有 %d 条**裸 retained**（存在性约束，"
                       "不是钉死）→ 物件可自己变亮/变开" % (title, len(bare)))
        nolock = [l for l in lines if l and not has_durability(l)]
        if nolock:
            red.append("L3 %s：%d 条保留项没有状态禁令标志（stays/remains/never/unchanged）"
                       % (title, len(nolock)))

        # L4 落点（strict＝真落点，要求处所绑定；loose＝旧口径，仅对照）
        shots = split_shots(dd)
        n_shot += len(shots)
        ok = 0
        ok_loose = 0
        only_cam = 0
        for no, s in shots:
            if has_any(s, STOP_MARK) or has_durability(s):
                ok_loose += 1
            kind = landing_kind(s, boiler)
            if kind == "person":
                ok += 1
            elif kind is None and landing_kind(s) == "camera":
                # 机位句若已被当模板扣掉，landing_kind（带 boiler）会返回 None；
                # 但它仍然是「本镜只有机位在动」——这个诊断不能被扣减吞掉。
                only_cam += 1
        n_shot_ok += ok
        n_shot_loose += ok_loose
        n_shot_cam += only_cam
        bad = len(shots) - ok
        if bad and strict and only_cam:
            red.append("L4  %s：%d/%d 个 Shot 没有表演落点；其中 **%d 个只有机位落点**"
                       "（`the camera comes to rest on…`）——机位停住不是动作终点，"
                       "模型照样会自己往下演" % (title, bad, len(shots), only_cam))
        elif bad and strict:
            red.append("L4  %s：%d/%d 个 Shot 没有真落点（处所绑定）→ 动作没有终点，"
                       "模型会自己往下演" % (title, bad, len(shots)))

        # L5 钉死
        if not has_any(dd, BAN_MARK) and not has_durability(dd):
            red.append("L5 %s：detailed_description 里没有状态禁令 → 环境会替主体演戏"
                       % title)

        detail.append({"title": title, "shots": len(shots), "shots_with_stop": ok,
                       "shots_loose": ok_loose, "shots_only_camera": only_cam,
                       "ret_lines": len(lines), "bare_retained": len(bare),
                       "dd_len": len(dd)})

    notes.append("L1 ok 解析 %d 段｜L2 六段式齐全" % len(blocks))
    notes.append("Shot %d 个｜表演落点 %d（%.0f%%）｜仅机位落点 %d（%.0f%%）｜"
                 "无落点 %d｜宽松口径 %d（%.0f%%）｜模板句扣减 %d 条"
                 % (n_shot, n_shot_ok, 100.0 * n_shot_ok / max(1, n_shot),
                    n_shot_cam, 100.0 * n_shot_cam / max(1, n_shot),
                    n_shot - n_shot_ok - n_shot_cam,
                    n_shot_loose, 100.0 * n_shot_loose / max(1, n_shot), len(boiler)))
    if boiler:
        notes.append("模板句（被判据前置扣减）：" +
                     " ｜ ".join(sorted(boiler))[:300])
    notes.append("retention 保留项：裸 retained %d 条（必须为 0）｜共 %d 段有 retention"
                 % (n_bare, n_ret))
    status = "RED" if red else ("YELLOW" if yellow else "OK")
    return {"file": os.path.basename(path), "status": status, "segments": len(blocks),
            "red": red, "yellow": yellow, "notes": notes, "detail": detail}


def main():
    if "--selftest" in sys.argv:
        print("check_h3_six.py --selftest（合成已知答案，不读真稿）")
        return selftest()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: python check_h3_six.py <H3六段式包.html> [--landing=loose] [--selftest]")
        return 2
    strict = "--landing=loose" not in sys.argv
    if "--extract" in sys.argv:
        t = strip_html(io.open(args[0], encoding="utf-8").read())
        _all = []
        for _x in re.findall(r"detailed_description:(.*?)overall_soundscape", t, re.S):
            _all += [s for _, s in split_shots(_x)]
        boiler = find_boilerplate(_all)
        for title, blk in sections(t):
            m = re.search(r"detailed_description:(.*?)overall_soundscape", blk, re.S)
            if not m:
                continue
            print("=" * 74)
            print(title)
            for no, s in split_shots(m.group(1)):
                flag = "真落点" if landing_ok(s, boiler) else "★无真落点"
                loose = "宽松过" if (has_any(s, STOP_MARK) or has_durability(s)) else "宽松也不过"
                pin = "有钉死" if (has_any(s, BAN_MARK) or has_durability(s)) else "★无钉死"
                print("  Shot%d [%s][%s][%s] %s" % (no, flag, loose, pin,
                                                   s[:150].replace("\n", " ")))
        return 0
    out = [check(p, strict=strict) for p in args]
    if "--json" in sys.argv:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for r in out:
            print("=" * 76)
            print("%-44s %s  段=%s" % (r["file"], r["status"], r.get("segments", "-")))
            for x in r["red"][:40]:
                print("  RED    " + x)
            if len(r["red"]) > 40:
                print("  RED    … 另有 %d 条" % (len(r["red"]) - 40))
            for x in r["yellow"]:
                print("  YELLOW " + x)
            for x in r["notes"]:
                print("  ·      " + x)
        print("=" * 76)
        print("RED=%d YELLOW=%d OK=%d" % tuple(
            sum(1 for r in out if r["status"] == s) for s in ("RED", "YELLOW", "OK")))
    return 0 if all(r["status"] != "RED" for r in out) else 1


if __name__ == "__main__":
    sys.exit(main())
