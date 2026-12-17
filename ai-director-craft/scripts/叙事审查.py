#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
叙事审查.py —— 把「因果三问 / 台词意图三问」变成机器可查的红线。

用法:
    python 叙事审查.py <文件1> [文件2] ...

设计原则:
  - 只扫描 ```text 代码块内的真实提示词，中文说明/文档不参与判定（避免误报）。
  - 镜头级判定只在 detailed_description 区间内进行（避免 retention_analysis 干扰）。
  - 启发式结果一律附行号，并标注需人工确认。

红灯（阻塞，必须改）:
  N1 状态突变无因     —— 人物倒下/脸白/消失，同镜或上一镜没有触发动作
  N2 台词无说话人     —— <d> 台词之前没有 (S1) 之类语者 ID
  N3 群体反应集合描述  —— all students / the whole class + scream/panic
  N5 黑雾长出五官     —— 黑雾附近出现 face/eyes（排除 no face 等正确约束）
  N6 画面索要笔画     —— characters / handwriting / legible / 汉字 等违禁词
黄灯（确认即可）:
  N4 群演未声明性别   —— 出现 students 但整段未写 mixed-gender
  N7 台词缺前情       —— <d> 之前几乎没有动作描述（台词悬空风险）
  N8 VO 镜无视觉落点  —— 整镜只有 <d>，没有画面动作
"""

import re
import sys

# 可见文字（榜单/门牌/试卷…）不是台词：<d> 前有这些动词时按"画面文字"处理
VISIBLE_TEXT_VERB = (r"\b(?:printed|prints?|shows?|showing|stamped|painted|spells?|"
                     r"reads|reading|displays?)\b")

# 状态突变用正则，避免 "faint white frost" 这类形容词被误判成"昏倒"
STATE_PATTERNS = [
    # 负向回看：排除 "belief collapsing"(信念崩塌) / "the mist collapses"(雾团收拢)
    (r"(?<!belief )(?<!mist )\bcollaps(?:e|es|ed|ing)\b", "collapse"),
    (r"\bslumps?\b", "slump"),
    (r"\bfaints\b|\bfainted\b", "faint"),
    (r"\bcrumpl(?:e|es|ed|ing)\b", "crumple"),
    (r"\bgoes limp\b", "goes limp"),
    (r"\bturns? pale\b|\bpales\b", "turns pale"),
    (r"\bdisappear(?:s|ed)?\b", "disappear"),
    (r"\bvanish(?:es|ed)?\b", "vanish"),
    (r"\bdissolve(?:s|ed)?\b", "dissolve"),
    (r"\bis erased\b", "is erased"),
    (r"\b(?:she|he|they|<Subject\s*\d+>)\s+(?:\w+\s+){0,3}faint\b", "faint"),
    (r"倒下|瘫倒|昏迷|消失|脸白|脸色发白", "状态突变(中文)"),
]

TRIGGER = [
    "after", "because", "once", "when", "following", "having",
    "touches", "touched", "touch", "brushes", "brushed", "grazes",
    "picks up", "picked up", "opens her mouth", "opens his mouth",
    "violates", "violated", "breaks", "tears", "torn", "from inside",
    "wraps", "wrapped", "envelops", "engulfs", "seizes", "swallows",
    "触碰", "碰到", "划过", "捡起", "开口", "违反", "撕开", "裹住", "吞噬",
]

CROWD_COLLECTIVE = [
    "all students", "every student", "the whole class", "the entire class",
    "everyone", "everybody", "the class", "students panic", "students scream",
    "the class screams", "全班",
]
CROWD_EMOTION = ["scream", "screams", "screaming", "panic", "panics",
                 "cry out", "cries out", "shriek", "尖叫", "惊恐"]

# 反同步写法白名单：句中出现这些，说明作者已明确写出「其余人还没反应」，
# 属于正确的个体链写法，N3 不判红灯。
CROWD_SAFE = [
    "not reacted", "have not reacted", "has not reacted",
    "have not turned", "has not turned", "not yet",
    "still face front", "still facing front", "faces front",
    "unaware", "only two or three", "only a few",
    "before anyone else", "no one else", "nobody else",
    "one boy", "one girl", "a single student",
]

GENDER_OK = ["mix of boys and girls", "mixed-gender", "mixed gender",
             "boys and girls", "male and female students", "男女"]

TEXT_BAN = ["unreadable marks", "characters", "handwriting", "legible writing",
            "汉字", "标语", "字迹"]
# 有真字时只查这些：它们在描述「笔画怎么长」，不是在说「这是字」
TEXT_BAN_HARD = ["unreadable marks", "handwriting", "hand-written", "scrawled",
                 "scrawl", "scribbl", "strokes", "illegible"]
# `characters` 作"人物"义时合法（一致性锁定句常用），查禁字前先遮罩这些短语
TEXT_BAN_SAFE = ["the same characters", "same characters", "main characters",
                 "both characters", "all characters", "each character keeps",
                 "chinese characters", "pencil characters"]

MIST_WORDS = ["mist", "fog", "darkness"]

# 五官：只认"黑雾自己有五官"或"长出脸"，避免把角色的 her eye / still face 误判
PAT_FACE = re.compile(
    r"\bits\s+(?:face|eyes|eye|features|mouth)\b"
    r"|\b(?:face|eyes)\s+(?:forms?|formed|appears?|appeared|emerges?)\b"
    r"|\bforms?\s+a\s+(?:face|human)\b"
    r"|\bhuman\s+face\b|\bfacial\s+features\b",
    re.I,
)

FACE_SAFE = ["no face", "no eyes", "faceless", "without a face",
             "never gaining", "never gains", "gains no", "no readable shape",
             "no discernible", "no facial", "eye-level", "eye level"]


def extract_prompt_blocks(text):
    out = []
    for m in re.finditer(r"```text\s*\n(.*?)```", text, re.S):
        out.append((m.group(1), text.count("\n", 0, m.start(1)) + 1))
    if not out:
        out = [(text, 1)]
    return out


def get_detailed_description(block, base_line):
    m = re.search(
        r"detailed_description:\s*\n(.*?)(?=\n\s*##|\n\s*overall_soundscape|\Z)",
        block, re.S | re.I)
    if not m:
        return None, base_line
    dd = m.group(1)
    dd_line = base_line + block.count("\n", 0, m.start(1))
    return dd, dd_line


def split_shots(dd):
    lines = dd.split("\n")
    shots, cur_name, cur_buf, cur_line = [], None, [], None
    for i, ln in enumerate(lines):
        m = re.match(r"\s*\[Shot\s*([^\]]+)\]", ln)
        if m:
            if cur_name is not None:
                shots.append((cur_name, "\n".join(cur_buf), cur_line))
            cur_name, cur_buf, cur_line = m.group(1).strip(), [ln], i + 1
        elif cur_name is not None:
            cur_buf.append(ln)
    if cur_name is not None:
        shots.append((cur_name, "\n".join(cur_buf), cur_line))
    return shots


def has_trigger(text):
    low = text.lower()
    return any(t.lower() in low for t in TRIGGER)


def check_block(block, base_line, results, text_exp=False):
    low = block.lower()
    dd, dd_line = get_detailed_description(block, base_line)

    if dd:
        prev = ""
        for name, stext, sline in split_shots(dd):
            abs_line = dd_line + sline - 1
            low_s = stext.lower()

            # N1 状态突变无因（先剥掉 <d> 台词，台词里的"消失"不算视觉突变）
            n1_text = re.sub(r"<d>.*?</d>", " ", stext)
            for pat, label in STATE_PATTERNS:
                if re.search(pat, n1_text, re.I):
                    if not (has_trigger(stext) or has_trigger(prev)):
                        results.append((
                            "N1", "🔴", abs_line,
                            f"[Shot {name}] 状态突变「{label}」未见触发动作",
                            "必须答三问：因什么触发 / 可见过程 / 结果是什么；"
                            "在本镜或上一镜补触碰·违反·撕开·裹住等因果动作"))
                    break

            # 台词相关
            dblocks = list(re.finditer(r"<d>(.*?)</d>", stext, re.S))
            visual = re.sub(r"<d>.*?</d>", " ", stext)
            n_vis_words = len(re.findall(r"[A-Za-z]{3,}", visual))

            for dm in dblocks:
                d_abs = abs_line + stext.count("\n", 0, dm.start())
                before = stext[max(0, dm.start() - 140):dm.start()]
                if re.search(VISIBLE_TEXT_VERB, before, re.I) and not re.search(r"\(S\d+\)", before):
                    pass  # 画面可见文字（榜单/门牌/试卷），不是台词，无需语者 ID
                elif not re.search(
                        r"\(S\d+\)|\b(?:say|says|speak|speaks|ask|asks|replies|reply"
                        r"|whispers?|murmurs?|calls|reads|announces)\b", before, re.I):
                    results.append((
                        "N2", "🔴", d_abs,
                        f"[Shot {name}] 台词「{dm.group(1)[:22]}…」缺少语者 ID",
                        "台词前补 (S1) / (S2) 语者标记"))
                lead = stext[:dm.start()]
                if len(re.findall(r"[A-Za-z]{3,}", lead)) < 8:
                    results.append((
                        "N7", "🟡", d_abs,
                        f"[Shot {name}] 台词前几乎没有动作/前情（悬空风险）",
                        "补前情动作，或确认前镜已给足上下文"))

            if dblocks and n_vis_words <= 8:
                results.append((
                    "N8", "🟡", abs_line,
                    f"[Shot {name}] 整镜只有 VO，无画面动作",
                    "补画面动作，让 VO 在 2s 内有可见 payoff"))

            # N3 群体反应集合描述
            # 例外：若已明确写出「其余人尚未反应 / 只有两三个转头」，
            # 这正是反同步的正确写法（个体链），不判红灯。
            if not any(s in low_s for s in CROWD_SAFE):
                for c in CROWD_COLLECTIVE:
                    if c.lower() in low_s:
                        for e in CROWD_EMOTION:
                            if e.lower() in low_s:
                                results.append((
                                    "N3", "🔴", abs_line,
                                    f"[Shot {name}] 群体反应集合描述「{c}」+「{e}」",
                                    "改个体链：谁先看到 → 谁先说 → 谁传播 → 单人尖叫"))
                                break
                        break

            # N5 黑雾五官
            for mw in MIST_WORDS:
                hit_once = False
                for mm in re.finditer(re.escape(mw), low_s):
                    window = low_s[max(0, mm.start() - 40):mm.start() + 140]
                    if any(s in window for s in FACE_SAFE):
                        continue
                    if PAT_FACE.search(window):
                        results.append((
                            "N5", "🔴", abs_line,
                            f"[Shot {name}] 黑雾附近出现五官描述（违反 no face / no eyes）",
                            "删五官；若本意是禁止，写成 no face / no eyes / faceless"))
                        hit_once = True
                        break
                if hit_once:
                    break

            prev = stext

    # N4 群演性别（整段级）
    if re.search(r"\bstudents\b", low) and not any(g.lower() in low for g in GENDER_OK):
        results.append((
            "N4", "🟡", base_line,
            "本段出现 students 但未声明 mixed-gender —— H3 默认全男",
            "写 a mix of boys and girls in blue-and-white track suits"))

    # N6 画面索要笔画
    # 2026-11-04 修订：**给真字是正常做法，不再是「受控实验」**。
    #   有真中文的镜 → 只查硬禁词（那些在描述「笔画怎么长」，不是在说"这是字"）
    #   没真中文的镜 → 查全部（那是给模型「留白 or 乱写」的二选一，它一定选乱写）
    # 白名单：`characters` 在"人物"义上合法（一致性锁定句常用 the same characters）。
    if dd:
        for _n, _st, _sl in split_shots(dd):
            has_real = bool(re.search(r'"[^"\n]*[\u4e00-\u9fff][^"\n]*"', _st))
            _low = _st.lower()
            for safe in TEXT_BAN_SAFE:
                _low = _low.replace(safe, "x" * len(safe))
            for b in (TEXT_BAN_HARD if has_real else TEXT_BAN):
                m = re.search(re.escape(b), _low)
                if m:
                    results.append((
                        "N6", "🟡" if (text_exp and not has_real) else "🔴",
                        dd_line + _sl - 1,
                        f"命中「{b}」—— " + ("已经给了真字，就别再描述笔画怎么长" if has_real
                                             else "没给真字却在索要像字的笔画 → 它一定写乱"),
                        "给了真字就删掉这些词，保留 `holding identical in every frame`"
                        if has_real else
                        "要么把中文写进双引号（+ 镜头 static + holding identical in every frame），"
                        "要么只描写形态：every ruled line is empty"))


def main():
    if len(sys.argv) < 2:
        print("用法: python 叙事审查.py <文件1> [文件2] ...")
        sys.exit(1)

    total_red = 0
    total_yellow = 0
    for path in sys.argv[1:]:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        except Exception as e:
            print(f"== 读取失败: {path} ({e}) ==")
            continue

        print("=" * 62)
        print(f"叙事审查: {path}")
        print("-" * 62)

        text_exp = bool(re.search(r"#\s*文字实验[:：]\s*1", text))
        results = []
        for block, base_line in extract_prompt_blocks(text):
            check_block(block, base_line, results, text_exp=text_exp)

        if not results:
            print("  ✅ 无叙事红线命中")
        else:
            results.sort(key=lambda r: (0 if r[1] == "🔴" else 1, r[2]))
            for code, lvl, ln, msg, fix in results:
                print(f"{lvl} {code}  L{ln}: {msg}")
                print(f"        → {fix}")

        red = sum(1 for r in results if r[1] == "🔴")
        yellow = sum(1 for r in results if r[1] == "🟡")
        total_red += red
        total_yellow += yellow
        print("-" * 62)
        print(f"红灯 {red} · 黄灯 {yellow}")
        print("=" * 62)

    print("RESULT_RED=%d RESULT_YELLOW=%d" % (total_red, total_yellow))
    return 1 if total_red else 0


if __name__ == "__main__":
    sys.exit(main())
