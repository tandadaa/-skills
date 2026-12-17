#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""表演形机检.py —— 补上形式机检的盲区：八拍齐不齐 · 每拍有没有"形" · 情绪有没有落成动作 · 台词归属镜 · 单镜动作密度

用法:
    python 表演形机检.py <file.txt|md> [more.md ...]

设计动机（实测翻车）:
  - take 00141：归雾吞噬段被裹者「没反应」——稿子只写 `he leaps up, the chair crashing backward`，
    漏了八拍 ④呼救的"形"（嘴大张 + 呼救），也没写痛苦的形。形式机检全绿，人眼才发现。
  - take 00140：台词堆在段尾 → 模型自由安放 → 「别笑了」被排到黑雾吞噬之后，提醒变马后炮。

判定（红灯=阻塞）:
  P1 归雾段缺拍          —— 文件声明了八拍范围（`# 八拍: 1-4`），但其中某一拍的关键词全找不到
  P2 拍点没"形"          —— ④呼救缺「嘴大张/呼救」形；⑥钻体缺**张力**动作（脊柱僵直/下颌咬紧/手指蜷曲）
  P3 情绪无动作          —— 同镜出现情绪词（agony/terror/panic…）却找不到任何身体动作词（=「没反应」）
  P4 台词归属镜不符      —— 文件声明 `# DLG_SHOT: 1,3,3`，但某句 <d> 实际不在对应镜内
  P7 呼救没写时长        —— ④呼救缺「一个字、≤1 秒」的时长约束（实测 00142：一个字拖 5.5 秒）
  P8 呼救没写衰减        —— ④呼救缺「由强到弱、不许二度回峰」的包络描述（实测 00142：起70%→中54%→尾48%，3.25s 回峰 66%）
  P9 验规反应写反了      —— 真规则被写成「松口气 / 眼睛一亮」（真规则是新枷锁，不是好消息）
  P10 开场少了"为什么"   —— 开场段里「处罚」出现在「规则交代」之前（或规则没交代）→ 观众看不懂他为什么被罚
  P11 群像没有"私有动作" —— 群像镜头里没有与剧情无关的小动作 → 背景冻住、一眼假（实测：学生区 9 秒帧间差异仅 7.78）
  P11b 私有动作同质化   —— 同一个私有动作在段内重复 ≥2 次 → 一屋子人做同一个动作（AI 味；用户最深恶痛绝的一项）
  P12 只有"持有"没有"用" —— 道具/身体只是被拿着（holding/clutching）→ 摆拍感
  P13 控制态出现"位移"   —— 被雾裹住却蹦跳/起身/走动（leaps/thrash/stands up）→ 浮夸，且毁掉「由强到弱」的衰减线（实测 00146：站起来走到过道中间）
  P14 prompt 混入 markdown —— 正文里出现 ** 粗体 / ## 标题（主稿强调标记漏进投喂正文）
  P15 缺「观众须知」      —— 文件头没写 `# 观众须知: <本段交付的唯一新信息>` → 治「三四十秒还不知道在干嘛」
  P16 缺「悬置问题」      —— 文件头没写 `# 悬置问题: <观众被问了什么/本段回答哪一问>` → 治「段内都对，串起来只是情绪陈述」
  P17 动作只有意图没结果  —— 关键动作写了「伸手/靠近/举起」但没有可见的结果 → 因果链断在半空（实测 00179：手停在镜前一指宽就切走，冲击感为零）
黄灯（确认即可）:
  P5 台词落在末镜        —— 未声明归属镜时，台词落在最后一镜（有「该前移」风险）
  P6 单镜动作偏多        —— 单镜 ≥4 个大幅动作（关键动作有被挤掉的风险）
"""
import re
import sys

# 可见文字（榜单/门牌/试卷…）不是台词：<d> 前有这些动词时按"画面文字"处理
# 注意：`shows` 不能裸用。实测 `the paste below the scrape shows grey`（显出色）会在
# <d> 前 90 字符内命中，把正经台词误判成「画面可见文字」而整句跳过 → 台词少算一句。
VISIBLE_TEXT_VERB = (r"\b(?:printed|prints?|stamped|painted|spells?|"
                     r"reads|reading|displays?)\b|"
                     r"\bshows?\b\s+(?:the\s+)?(?:words?|text|letters?|characters?|"
                     r"sign|label|line of|caption|title)\b|"
                     r"\bshowing\b\s+(?:the\s+)?(?:words?|text|letters?|characters?|"
                     r"sign|label|line of|caption|title)\b")
# ---------- 归雾八拍 ----------
BEATS = {
    1: ("开裂", [r"crack\s+(?:tears|splits|opens)", r"hairline crack", r"air splits open",
                 r"tears open in the (?:empty )?air"]),
    2: ("渗出", [r"mist\s+(?:seeps|pours|crawls|drips)", r"seeps out", r"pours down"]),
    3: ("裹身", [r"(?:wraps|envelops|engulfs|flashes over and wraps)\s+(?:his|her|its|the)",
                 r"wraps his head", r"head and shoulders"]),
    4: ("呼救", [r"mouth wide open", r"scream(?:s|ing)? for help", r"cry(?:ing)? for help",
                 r"shout(?:s|ing)? for help", r"screaming\b"]),
    5: ("失声", [r"sound is torn away", r"only muffled", r"muffled whimpering", r"no sound comes out"]),
    6: ("钻体", [r"forces itself into", r"drill(?:s|ing) into", r"pouring into a skin"]),
    7: ("夺舍", [r"stiffens", r"arms dropping limp", r"head tilts? slightly wrong", r"go(?:es)? slack",
                 r"stops? at once", r"head tilting slightly wrong"]),
    8: ("消失", [r"simply gone", r"empty seat", r"recedes|\bseals\b"]),
}
# 需要的"身体动作"（张力向——不是位移向！实测 00146：把"蹬腿/肩膀抽"当范例 → 生成出浮夸蹦跳）
BODY_REQUIRED = {
    4: ("呼救", [r"mouth wide open", r"scream", r"cry(?:ing)? for help", r"tearing at", r"claw(?:s|ing)"]),
    6: ("钻体", [r"arches", r"jerk", r"heels drumming", r"chest heav",
                 r"bows forward", r"shudder", r"trembl", r"body bow",
                 r"rigid", r"stiffen", r"clench", r"cords standing", r"fingers curling",
                 r"spine snapped", r"tension"]),
}

# ---------- 控制态（被雾裹住/被控制）：只准"张力"，禁"位移" ----------
CONTROL_HINT = [r"wrapped .{0,24}mist", r"the mist forces itself", r"pinned .{0,16}(?:chair|seat)",
                r"goes rigid", r"in the black mist"]
DISPLACEMENT_BAD = [r"\b(?:he|she)\s+leaps?\b", r"\b(?:he|she)\s+jumps?\b", r"\b(?:he|she)\s+springs?\b",
                    r"\bthrash", r"\bflail", r"\b(?:he|she)\s+kicks?\b", r"heels drumming",
                    r"swings? (?:his|her) arms?", r"\b(?:he|she)\s+walks?\b",
                    r"\b(?:he|she)\s+staggers?\b", r"\b(?:he|she)\s+bolts?\b", r"\b(?:he|she)\s+runs?\b",
                    r"\b(?:he|she)\s+stands? up\b", r"\b(?:he|she)\s+rises?\b",
                    r"\bbounces?\b", r"convuls"]
TENSION_GOOD = [r"rigid", r"stiffen", r"clench", r"cords standing", r"fingers curling",
                r"shudder", r"tremor", r"spine snapped", r"beneath the mist"]

# 呼救时长约束（④只能一个字、≤1 秒，随即掐断进"呜呜"）
DURATION_OK = [r"under a second", r"less than a second", r"one syllable", r"single syllable",
               r"clipped off", r"is clipped", r"being clipped", r"cut off (?:at once|within)",
               r"half a second", r"for under", r"no more than a second"]

# 呼救衰减约束（必须"由强到弱"，且不许二度回峰）
DECAY_OK = [r"decay", r"drains? out", r"fading", r"\bfades\b", r"weakens?", r"dies (?:away|down)",
            r"loses? its power", r"tapering", r"only weakens", r"never rises", r"no second surge"]

# 开场信息：规则必须先于处罚被观众知道（角色可以不知道，观众必须知道）
OPEN_MARK = [r"reads Rule", r"broadcast voice", r"reads the rule", r"\bRule One\b", r"\bRule Two\b",
             r"announces", r"reads aloud"]
PUNISH_MARK = [r"crack\s+tears open", r"hairline crack", r"black mist", r"swallow", r"wraps his head",
               r"simply gone", r"forces itself into"]

# 验规反应方向：真规则不是好消息，禁写成"松口气"
VERIFY_HINT = [r"\bfrost\b", r"filament", r"verif", r"blank papers", r"rule papers"]
RELIEF_BAD = [r"\brelie(?:f|ved)\b", r"\bsighs? with relief\b", r"\beyes? light up\b",
              r"\bexhales? with relief\b", r"\bnods? (?:satisfied|approvingly)\b"]

# 反生硬：群像镜头必须有"私有动作"（与剧情无关的小动作，让背景活起来）
# ⚠️ 只认「群演信号词」——class/students/classmates/rows 这类明确指代一群人的词。
# 走廊(corridor)/房间(room)是**地点**不是群演，去掉，否则"空走廊"会被误判成群像镜头。
CROWD_WORD = [r"\bthe class\b", r"\bstudents\b", r"\bclassmates?\b", r"\bthe rows\b", r"\brows of\b",
              r"\ba crowd\b"]
PRIVATE_BUSINESS = [r"flicks? the cap", r"turns? a pen", r"fidget", r"taps?", r"slouch", r"yawns?",
                    r"rubs? (?:his|her)", r"chews?", r"draw(?:s|ing)? on (?:his|her) eraser",
                    r"folds? the corner", r"flips? a page", r"tucks? (?:his|her|both) feet",
                    r"props? (?:his|her) chin", r"stretches?", r"pulls? (?:his|her) sleeve",
                    r"shifts? (?:his|her) weight", r"lines? (?:his|her) pencils", r"keeps? writing",
                    r"half-asleep", r"mid-turn", r"on the page", r"turns? a page", r"sips? from",
                    r"scratches?", r"trembl", r"pockets? (?:his|her)", r"by the sleeve",
                    r"without looking up", r"not looking up", r"compares? heights",
                    r"stacks? (?:their|his|her)", r"under the desk"]

# P11b 反同质化专用子集：**纯小动作**才查"一屋子人做同一个"。
# 叙述性/状态性词（keeps writing / on the page / without looking up / mid-turn …）不查——
# 同一个人在不同镜头里做同一件事是合理的，查了全是误报。
PRIVATE_ACTIONS_STRICT = [r"flicks? the cap", r"turns? a pen", r"fidget", r"taps?", r"slouch",
                          r"yawns?", r"rubs? (?:his|her)", r"chews?",
                          r"draw(?:s|ing)? on (?:his|her) eraser", r"folds? the corner",
                          r"flips? a page", r"tucks? (?:his|her|both) feet",
                          r"props? (?:his|her) chin", r"stretches?", r"pulls? (?:his|her) sleeve",
                          r"shifts? (?:his|her) weight", r"lines? (?:his|her) pencils",
                          r"sips? from", r"scratches?"]

# 反摆拍：道具必须"正在被使用"，不是"被拿着"（肢体要真的在动，不是摆姿势）
STATIC_HOLD = [r"\bholding\b", r"\bholds\b", r"\bin (?:his|her) hand\b", r"\bclutching\b",
               r"\bclutched\b", r"\bcarrying\b", r"\bhas (?:a|the) \w+ in (?:his|her) hand\b"]
USE_VERB = [r"\bmoves? across\b", r"\bwrites?\b", r"\bwriting\b", r"\bdraw(?:s|ing)?\b", r"\bscrolls?\b",
            r"\bdrags?\b", r"\bflicks?\b", r"\btaps?\b", r"\bflips?\b", r"\bturns? (?:the|a) page\b",
            r"\bpresses?\b", r"\blifts?\b", r"\bslides?\b", r"\bsweeps?\b", r"\bwipes?\b", r"\brips?\b",
            r"\bsnaps?\b", r"\bsips? from\b", r"\bscrapes?\b", r"\bclicks?\b", r"\bshaking on the page\b",
            r"\bunder the (?:nib|tip)\b", r"\bsmudg"]
# 镜头停留不算"拿东西"（避免把 the shot holds 误判成摆拍）
HOLD_SAFE = [r"shot holds", r"camera holds", r"holds for (?:a|one|two)", r"held frame",
             r"the shot holds", r"holds on (?:his|her|the)",
             # 张力写法：门把手/灯/人「停住不动」是表演，不是拿道具摆拍
             r"it holds", r"holds still", r"holds position", r"holds its place",
             r"the (?:knob|door|light|glow) holds", r"holds,? then", r"holds for two seconds",
             # 屏息（holding her breath）= 恐惧长在身体上，是张力不是摆拍
             r"holding (?:her|his|their|the) breath", r"holding breath",
             # 段尾连续性锁句「the same visual style holds throughout」是元数据，不是摆拍
             r"style holds", r"holds throughout", r"visual style holds"]

# ---------- 情绪 vs 动作 ----------
EMOTION = [r"agony", r"agoniz", r"in pain", r"painful", r"terror", r"terrified", r"panic",
           r"despair", r"grief", r"anguish", r"hopeless", r"dread", r"horrified", r"fear"]
ACTION = [r"arches?", r"convuls", r"jerk", r"trembl", r"shudder", r"stiffen", r"flinches?",
          r"recoils?", r"staggers?", r"buckles?", r"clench", r"grips?", r"clamps?", r"claws?",
          r"tearing at", r"heels drumming", r"chest heav", r"bows forward", r"collaps", r"slumps?",
          r"kneels?", r"leaps?", r"jumps?", r"stands? up", r"rises?", r"covers? (?:her|his) (?:ears|mouth|face)",
          r"press(?:es|ing) back", r"leans? away", r"drops?", r"falls?", r"crashes?", r"grabs?", r"pulls?",
          r"pushes?", r"reaches?", r"steps? (?:in|back|out)", r"backs? off", r"turns? (?:to|away)"]

MAJOR_ACTION = [r"\bleaps?\b", r"\bjumps?\b", r"\bstands? up\b", r"\brises?\b", r"\bcrashe?s?\b",
                r"\bfalls?\b", r"\bslumps?\b", r"\bstaggers?\b", r"\bsnatches?\b", r"\bgrabs?\b",
                r"\bclamps?\b", r"\bpulls?\b", r"\bpushes?\b", r"\bthrows?\b", r"\bslams?\b",
                r"\bsweeps?\b", r"\brips?\b", r"\bwipes?\b", r"\bjerk", r"\bconvuls", r"\bstiffens?\b",
                r"\bbows forward\b", r"\bfreezes?\b", r"\bflinches?\b", r"\brecoils?\b", r"\bclaws?\b",
                r"\btearing at\b", r"\bscrambles?\b", r"\bdashes?\b", r"\bruns?\b", r"\bbolts?\b",
                r"\bknocks?\b", r"\bseizes?\b", r"\bshakes?\b"]

DD_PAT = re.compile(r"detailed_description:\s*\n(.*?)(?=\n\s*##|\n\s*overall_soundscape|\Z)", re.S | re.I)


def extract_blocks(text):
    """返回 [(块内容, 块起始行号, 块在全文中的字符位置)]"""
    out = []
    for m in re.finditer(r"```text\s*\n(.*?)```", text, re.S):
        out.append((m.group(1), text.count("\n", 0, m.start(1)) + 1, m.start(1)))
    if not out:
        # 裸文件（整份就是一段 prompt，无围栏）：块起点取 detailed_description 的位置。
        # 否则起点为 0，而 decls_for_blocks 的条件是 prev < p < pos，文件头的
        # `# DLG_SHOT:` / `# 八拍:` / `# 开场钩子:` 声明（p > 0）永远归不到这一块。
        mo = re.search(r"^\s*detailed_description\s*:", text, re.M | re.I)
        out = [(text, 1, mo.start() if mo else 0)]
    return out


def group_decls(text, pattern):
    """返回 [(声明位置, 解析值列表)]，按位置升序 —— 每个声明服务于其后第一个 prompt 块"""
    out = []
    for m in re.finditer(pattern, text):
        out.append((m.start(), [int(x) for x in re.findall(r"\d+", m.group(1))]))
    return out


def decls_for_blocks(block_positions, decls):
    """声明只服务"紧跟其后"的那一个 prompt 块：
    仅当声明位置落在「上一块起点」与「本块起点」之间时，才归属本块。"""
    out = []
    for i, pos in enumerate(block_positions):
        prev = block_positions[i - 1] if i > 0 else -1
        val = None
        for p, v in decls:
            if prev < p < pos:
                val = v
        out.append(val)
    return out


def split_shots(dd):
    shots, cur, buf, line0 = [], None, [], None
    for i, ln in enumerate(dd.split("\n")):
        m = re.match(r"\s*\[Shot\s*([^\]]+)\]", ln)
        if m:
            if cur is not None:
                shots.append((cur, "\n".join(buf), line0))
            cur, buf, line0 = m.group(1).strip(), [ln], i + 1
        elif cur is not None:
            buf.append(ln)
    if cur is not None:
        shots.append((cur, "\n".join(buf), line0))
    return shots


def shot_no(name):
    m = re.match(r"(\d+)", name)
    return int(m.group(1)) if m else 0


def count_hits(patterns, text):
    return sum(1 for p in patterns if re.search(p, text, re.I))


def check_block(block, base, beat_decl, dlg_decl, open_decl, results, fenced=True, guiyan_ctx=False):
    # P14 prompt 正文混入 markdown 语法（仅查 ```text 围栏内的投喂稿；主稿/合订本允许 markdown）
    if fenced and re.search(r"\*\*|__|\n#{1,3}\s", block):
        results.append(("P14", "🔴", base,
                        "prompt 正文里混进了 markdown 语法（** 粗体 / ## 标题）——投喂时会变成噪声",
                        "把主稿里的强调标记去掉：`[Shot N]` 正文必须是纯文本"))

    m = DD_PAT.search(block)
    if not m:
        return
    dd = m.group(1)
    dd_line = base + block.count("\n", 0, m.start(1))
    shots = split_shots(dd)
    if not shots:
        return

    # ---- P1/P2 八拍 ----
    if beat_decl and len(beat_decl) >= 2:
        lo, hi = beat_decl[0], beat_decl[1]
        for b in range(lo, hi + 1):
            if b not in BEATS:
                continue
            label, pats = BEATS[b]
            if count_hits(pats, dd) == 0:
                results.append(("P1", "🔴", dd_line,
                                f"归雾八拍缺拍：第 {b} 拍「{label}」（本段声明 {lo}-{hi}）",
                                "补这一拍的关键词；只写「跳起/被裹住」模型不会自己补"))
        for b, (label, pats) in BODY_REQUIRED.items():
            if lo <= b <= hi and count_hits(pats, dd) == 0:
                results.append(("P2", "🔴", dd_line,
                                f"第 {b} 拍「{label}」没写「形」——找不到可拍的身体动作",
                                "把情绪落成**张力**（不是位移）：嘴大张呼救 / 下颌咬紧 / 脖筋绷起 / "
                                "手指蜷曲 / 脊柱僵直 / 一次细颤"))
        # P7 呼救时长（只要本段里出现呼救，就必须带时长约束——④在 SEG01 尾、SEG02 头都会渲染）
        if count_hits(BEATS[4][1], dd) and count_hits(DURATION_OK, dd) == 0:
            results.append(("P7", "🔴", dd_line,
                            "呼救拍没写「时长约束」——「救」拖长的直接原因（实测 00142：一个字拖了 5.5 秒）",
                            "补 `a single syllable, under a second`；"
                            "并把失声镜的 `At` 提到 ~00:01.000，用剪辑点把喊声切掉"))
        # P8 呼救衰减（由强到弱，不许二度回峰）
        if count_hits(BEATS[4][1], dd) and count_hits(DECAY_OK, dd) == 0:
            results.append(("P8", "🔴", dd_line,
                            "呼救拍没写「由强到弱」的衰减——平铺或回峰都会听成拖拉（实测 00142：起70%→中54%→尾48%，3.25s 还回峰 66%）",
                            "补 `at full voice, already decaying as it leaves him` ＋ "
                            "`the sound only weakens from here, it never rises again`"))

    # ---- P3 情绪无动作 + P6 动作密度 ----
    for name, stext, sline in shots:
        abs_line = dd_line + sline - 1
        if count_hits(EMOTION, stext) and count_hits(ACTION, stext) == 0:
            hit = next((p for p in EMOTION if re.search(p, stext, re.I)), "")
            results.append(("P3", "🔴", abs_line,
                            f"[Shot {shot_no(name)}] 有情绪词「{hit}」但没有任何身体动作 = 观众看到的会是「没反应」",
                            "情绪必须落成一个可拍的动作（弓背/抽搐/抓/退/捂）"))
        n_major = count_hits(MAJOR_ACTION, stext)
        if n_major >= 4:
            results.append(("P6", "🟡", abs_line,
                            f"[Shot {shot_no(name)}] 单镜 {n_major} 个大幅动作，关键动作有被挤掉的风险",
                            "拆镜或删次要动作（如手机滑落这类可省的）"))
        # P11 反生硬：群像镜头缺"私有动作"
        if count_hits(CROWD_WORD, stext) and count_hits(PRIVATE_BUSINESS, stext) == 0:
            results.append(("P11", "🟡", abs_line,
                            f"[Shot {shot_no(name)}] 群像镜头没有任何「私有动作」——背景人物会冻住（一眼假）",
                            "给至少 2 个人加与剧情无关的小动作（转笔/抠橡皮/抖腿/托腮打瞌睡/翻页角），"
                            "其余用 still facing front / has not turned 兜住"))
        # P11b 反同质化（段级，只报一次）—— 见循环外
        # P12 反摆拍：道具/身体只有"持有"，没有"在使用"
        if (count_hits(STATIC_HOLD, stext) and count_hits(USE_VERB, stext) == 0
                and count_hits(HOLD_SAFE, stext) == 0):
            hit = next((p for p in STATIC_HOLD if re.search(p, stext, re.I)), "")
            results.append(("P12", "🟡", abs_line,
                            f"[Shot {shot_no(name)}] 只有「持有」没有「在用」（命中「{hit}」）——人物在摆拍，不是在做事情",
                            "把名词改成动词+结果：笔尖在纸上移动/纸页在翻/屏幕在滑/粉笔灰在掉/"
                            "手指在收、手腕在转、肩膀跟着动"))

    # ---- P11b 私有动作同质化（段级，只报一次）----
    # 同一个「私有小动作」在本段出现 ≥2 次 → 一屋子人做同一个动作（AI 味）
    # 只查"纯小动作"词：叙述性动作（keeps writing / on the page…）不查——
    # 同一个人在不同镜头里做同一件事是合理的，查了全是误报。
    homo = []
    for pat in PRIVATE_ACTIONS_STRICT:
        hits = re.findall(pat, dd, re.I)
        if len(hits) >= 2:
            w = re.search(pat, dd, re.I).group(0)
            homo.append(f"`{w}`×{len(hits)}")
    if homo:
        results.append(("P11b", "🟡", dd_line,
                        "「私有动作」同质化：" + "、".join(homo[:3]) +
                        " —— 一屋子人做同一个动作，正是你最反感的 AI 味",
                        "把其中一个换成另一个人的独有动作（同词库内换：转笔→抠橡皮/撕纸角/抖腿/托腮）；"
                        "**若确认是同一个人在不同镜头里做同一件事，可忽略本条**"))

    # ---- P4/P5 台词归属 ----
    actual = []
    for name, stext, _ in shots:
        for dm in re.finditer(r"<d>", stext):
            before = stext[:dm.start()][-90:]
            if re.search(VISIBLE_TEXT_VERB, before, re.I) and not re.search(r"\(S\d+\)", before):
                continue  # 画面可见文字，不算台词
            actual.append(shot_no(name))
    if dlg_decl:
        want = dlg_decl
        for i, (w, a) in enumerate(zip(want, actual)):
            if w != a:
                results.append(("P4", "🔴", dd_line,
                                f"第 {i+1} 句台词声明在 [Shot {w}]，实际落在 [Shot {a}]",
                                "把 <d> 移到它发生的那一镜之后；台词的触发因不能晚于台词"))
        if len(want) != len(actual):
            results.append(("P4", "🔴", dd_line,
                            f"台词数不符：声明 {len(want)} 句，实际 {len(actual)} 句",
                            "同步 `# DLG_SHOT:` 声明"))
    elif actual and actual[-1] == shot_no(shots[-1][0]) and len(shots) >= 3:
        results.append(("P5", "🟡", dd_line,
                        f"台词落在最后一镜 [Shot {actual[-1]}]，未声明 `# DLG_SHOT:`——有「该前移」风险",
                        "确认这句是否该在更早的镜；确认后在文件头补 `# DLG_SHOT:` 声明"))

    # ---- P10 开场信息（规则必须先于处罚被观众知道）----
    # 仅归雾/规则降临项目适用：开场钩子段若没有「规则宣告」却有「惩罚信号」→ 观众看不懂。
    # 非归雾项目（悬疑/言情等）不跑此条，否则 `swallow`(吞光) 等通用词会被误判为「雾吞噬」。
    if open_decl and guiyan_ctx:
        first_pun = min([mm.start() for p in PUNISH_MARK for mm in re.finditer(p, dd, re.I)] or [10 ** 9])
        first_open = min([mm.start() for p in OPEN_MARK for mm in re.finditer(p, dd, re.I)] or [10 ** 9])
        if first_open > first_pun:
            results.append(("P10", "🔴", dd_line,
                            "开场里「处罚」出现在「规则交代」之前（或规则完全没交代）——观众看不懂他为什么被罚",
                            "把规则宣告提到处罚之前（广播念规则 / 白纸贴黑板 + 给即将违规的人，写明他没听见）"))

    # ---- P13 控制态不许位移（被雾裹住的人只能有张力，不能蹦跳/起身/走动）----
    if count_hits(CONTROL_HINT, dd):
        bad = next((p for p in DISPLACEMENT_BAD if re.search(p, dd, re.I)), None)
        if bad:
            results.append(("P13", "🔴", dd_line,
                            f"控制态出现「位移」动作（命中「{bad}」）——被雾裹住却蹦跳/起身/走动 = 浮夸，"
                            "且把「由强到弱」整条衰减线毁掉（实测 00146：站起来走到过道中间）",
                            "改成**张力**写法：pinned in his seat / goes rigid / spine snapped straight / "
                            "jaw clenched / cords standing out / fingers curling / a fine shudder；"
                            "明写 `He does not rise.`"))
        elif count_hits(TENSION_GOOD, dd) == 0:
            results.append(("P13", "🟡", dd_line,
                            "控制态没写「张力」——观众看不出他被控制住了",
                            "补：goes rigid / jaw clenched / cords standing out / fingers curling / a fine shudder"))

    # ---- P9 验规反应方向（真规则 = 新枷锁，不是好消息）----
    if count_hits(VERIFY_HINT, dd) and count_hits(RELIEF_BAD, dd):
        hit = next((p for p in RELIEF_BAD if re.search(p, dd, re.I)), "")
        results.append(("P9", "🔴", dd_line,
                        f"验规段写成「松口气」类反应（命中「{hit}」）——真规则不是好消息，是必须遵守的新枷锁",
                        "真 = 冷四拍：起→顿→算（视线扫教室数人头）→收；禁 relief / eyes light up / 点头"))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    total_bad = 0
    total_yellow = 0
    for path in sys.argv[1:]:
        try:
            text = open(path, encoding="utf-8", errors="ignore").read()
        except Exception as e:
            print(f"== 读取失败: {path} ({e}) ==")
            continue
        print("=" * 62)
        print(f"表演形机检: {path}")
        print("-" * 62)
        results = []
        beat_decls = group_decls(text, r"#\s*八拍[:：]\s*(\d+\s*[-–]\s*\d+)")
        dlg_decls = group_decls(text, r"#\s*DLG_SHOT[:：]\s*([\d,\s]+)")
        open_decls = group_decls(text, r"#\s*开场钩子[:：]\s*(\d+)")
        blocks = extract_blocks(text)
        pos_list = [p for _, _, p in blocks]
        beat_by_blk = decls_for_blocks(pos_list, beat_decls)
        dlg_by_blk = decls_for_blocks(pos_list, dlg_decls)
        open_by_blk = decls_for_blocks(pos_list, open_decls)
        fenced = bool(re.search(r"```text", text))
        # 归雾/规则降临项目才跑 P10（规则→惩罚顺序）。非归雾项目（悬疑/言情）不跑，
        # 否则通用词 swallow(吞光)/black mist 等会被误判为「雾吞噬」。
        # ⚠️ 负向前瞻 (?<!非) 防止「非归雾」子串被误判为归雾项目。
        guiyan_ctx = bool(beat_decls) or bool(re.search(r"(?<!非)归雾|规则降临", text, re.I))
        for (block, base, _), bd, dd_, od in zip(blocks, beat_by_blk, dlg_by_blk, open_by_blk):
            check_block(block, base, bd, dd_, od, results, fenced=fenced, guiyan_ctx=guiyan_ctx)
        # ---- P15 观众须知（治"三四十秒还不知道在干嘛"）----
        # 每段投喂前必须写一句话：这一段观众必须知道什么。写不出来 = 这段在凑时长。
        if fenced:
            mw = re.search(r"#\s*观众须知[:：][ \t]*(.+)", text)
            if not mw or not mw.group(1).strip():
                results.append(("P15", "🟡", 1,
                                "缺「观众须知」声明——**这一段观众必须知道什么？**（写不出来 = 这段在凑时长）",
                                "文件头加 `# 观众须知: <一句话，本段交付的唯一新信息>`，"
                                "例：`# 观众须知: 他发现她每天在马路对面等他`"))
            elif len(mw.group(1).strip()) < 8:
                results.append(("P15", "🟡", 1,
                                "「观众须知」太短/太空（少于 8 字），等于没写",
                                "写到能拍成画面的程度：谁 + 知道了什么 / 发生了什么变化"))
        # ---- P16 悬置问题（治"段内都对，串起来只是情绪陈述"）----
        # 观众须知 = 这段必须让观众知道什么（看懂）
        # 悬置问题 = 这段必须回答/推进哪个待解的问题（想看下去）
        # 两个都要写，缺一不可。
        if fenced:
            mq = re.search(r"#\s*悬置问题[:：][ \t]*(.+)", text)
            if not mq or not mq.group(1).strip():
                results.append(("P16", "🟡", 1,
                                "缺「悬置问题」声明——**观众被问了什么问题？本段回答哪一问？**"
                                "（答不出 = 这段是氛围段，删掉或合并）",
                                "文件头加 `# 悬置问题: <观众此刻欠的答案 → 本段推进到哪一步>`，"
                                "例：`# 悬置问题: 镜子里的人去哪了 → 本段给出规则与旧手印这个反常细节`"))
            elif len(mq.group(1).strip()) < 8:
                results.append(("P16", "🟡", 1,
                                "「悬置问题」太短/太空（少于 8 字），等于没写",
                                "写成「观众欠的答案 → 本段给到哪一步」，"
                                "别写成场景描述（「车来了，她没上」是结论不是问题）"))
            # P16b 观众须知与悬置问题不能写成同一句（抄一遍交差）
            if mq and mw:
                a = re.sub(r"[\s，。,、；;：:→\-—…·]+", "", mw.group(1))
                b = re.sub(r"[\s，。,、；;：:→\-—…·]+", "", mq.group(1))
                if a and b and (a == b or a in b or b in a):
                    results.append(("P16", "🟡", 1,
                                    "「观众须知」和「悬置问题」写的是同一件事——抄一遍交差",
                                    "观众须知=这**段**观众必须**知道**什么（看懂）；"
                                    "悬置问题=这**段**必须**回答/推进**哪个待解问题（想看下去）"))
        # ---- P17 动作只有意图没有结果（治"因果链断在半空"）----
        # 实测 00179：手停在镜前一指宽就切走——只有意图没有结果，冲击感为零。
        # 判据：出现「悬置型动作动词」但同段内没有对应的结果信号。
        if fenced:
            intent_v = re.compile(
                r"\b(?:reaches? (?:for|out|toward[s]?)|extends? (?:a|his|her|their)?\s*hand|"
                r"raises? (?:a|his|her|their) (?:hand|arm)|"
                r"touches?|puts? (?:a|his|her|their) (?:hand|finger)|"
                r"hovers? (?:a|his|her|their) (?:hand|finger)|"
                r"stops? (?:a|his|her|their) (?:hand|finger)|"
                r"hesitates?|pauses? (?:mid|with))\b", re.I)
            result_v = re.compile(
                r"\b(?:breaks?|cracks?|splinters?|shatters?|ripples?|dims? inward|"
                r"deforms?|warps?|sinks? (?:in|into|below|past)|drags?|pulls?|"
                r"engulfs?|swallows?|absorbs?|collapses?|spills?|drips?|"
                r"snaps?|twists?|disappears?|vanishes?|fades?|stains?|"
                r"leaves? (?:a|his|her|their)?\s*\w*\s*(?:print|mark|stain|smear|handprint)|"
                r"handprint|imprint|ripple)\b", re.I)
            body = re.search(r"```text(.*?)```", text, re.S)
            if body:
                bt = body.group(1)
                if intent_v.search(bt) and not result_v.search(bt):
                    results.append(("P17", "🟡", 1,
                                    "动作只有意图、没有可见结果——因果链断在半空"
                                    "（实测 00179：手停在镜前一指宽就切走，冲击感为零）",
                                    "把「伸手/靠近/举起」补成 **意图 → 过程 → 结果** 三段，"
                                    "且「果」要落在**本段**（不许推到下一段开头）"))
        if not results:
            print("  ✅ 八拍齐 · 每拍有形 · 情绪有动作 · 台词归属镜正确")
        else:
            results.sort(key=lambda r: (0 if r[1] == "🔴" else 1, r[2]))
            for code, lv, ln, msg, fix in results:
                print(f"{lv} {code}  L{ln}: {msg}")
                print(f"        → {fix}")
        red = sum(1 for r in results if r[1] == "🔴")
        yellow = sum(1 for r in results if r[1] == "🟡")
        total_bad += red
        total_yellow += yellow
        print("-" * 62)
        print(f"红灯 {red} · 黄灯 {yellow}")
        print("=" * 62)
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (total_bad, total_yellow))
    return 1 if total_bad else 0


if __name__ == "__main__":
    sys.exit(main())
