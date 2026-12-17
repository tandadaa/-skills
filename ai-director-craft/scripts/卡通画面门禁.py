#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""卡通画面门禁 —— 严禁出卡通/二次元/Q版画面，红灯阻塞。

用法:
    python 卡通画面门禁.py <文件1.md> [文件2.md ...]

为什么单独成门禁（2026-11-07 用户指令「把卡通画面写进门禁，严格要求不要卡通画面」）：
  此前全套机检没有一条查画风，Negative 里只有零散几个反卡通词，风格头也只是文字约定。
  「3D 国漫半写实」两端都不许滑：上界禁真人实拍/照片写实，下界禁赛璐璐/手绘线/
  2D 动漫眼/Q 版六头身。只写 stylized 这类画风类别名而不落可判定参数，
  实测出圆颅大眼的卡通脸 —— 故把「五件参数 + 夹逼句 + Negative 反卡通词」全部编译成红灯。

判据分四层（K1-K3 红，K4 黄）：
  K1 正向提示词区出现卡通词根 → 红。夹逼句 / CG 观感句 / **单点锁否定式**（NO cel shading、
     NO toon shading、nothing between live-action and anime）白名单，避免把防卡通的句子判成卡通。
  K2 六段式块缺五件可判定参数 / **防真人锁（单点锁 或 夹逼句二选一）** / CG 观感锁 / Continuity lock → 红。
     ⚠️ 2026-11-15 收编：旧版把「between photorealistic live-action and 2D cel-shaded anime」
     列为**必填**，与 h3_submit_gate 的 F1（区间句＝漂移源，必删）直接打架。
     现改为 A 维度只验「有没有防真人锁」，F1 单独验「别用授权式区间句当这个锁」。
  K3 Negative 缺反卡通词根，或六段式稿完全没有 Negative 块 → 红。
     ⚠️ 2026-11-11 H3 适配：MiniMax H3 Ref2VA 官方六段式只有六段，没有 Negative 段，
        且本机 Ref2VA 工作流的 KSampler 负向是 ConditioningZeroOut(正向)，独立负向词悬空。
        对 H3 稿硬要「必须有 Negative 块」＝逼人往模型收不到的地方塞字，制造假绿。
        与 check_h3.py 对 H7 的豁免同一机制（格式不适用 → 改判替代证据，不静默跳过）：
        当且仅当**每个**六段式块的正向正文都带 K1 白名单保护的
        「实拍↔赛璐璐夹逼句 + CG 观感锁」（K2 已按块强检）时，K3 打印黄灯 SKIP，
        并写明替代证据；任一块缺任一句 → 仍然报红。非 H3 稿逻辑一字未动。
  K4 正向区出现 atmospheric / moody / cinematic / volumetric lighting → 黄（泛光词稀释材质参数）。

适用范围（不误伤）：只对「含正向提示词代码块」且「声明了画风/含 detailed_description」
的文件强检；中文分镜剧本、交付台账、JSON 分镜表一律 SKIP 并打印，不静默。
输出契约（两个编排器都读）：
    一键体检.py 读  红灯 N · 黄灯 M
    流水线.py   读  RESULT_RED=N RESULT_YELLOW=M
汇总行只打印一次，避免一键体检的 PAT 多文件累加。
退出码: 0 = 红 0, 1 = 有红灯。
"""
import io
import os
import re
import sys

# ---- 白名单：这两句是防卡通/防真人滑移的夹逼句，本身含 anime / photorealistic ----
# 只替换精确短语，绝不吃整句/整逗号区间：
# 实测 11-07 自测 T1/T4 把 cartoon / stylized 塞在夹逼句后半句，整句白名单会把它们一起吞掉 → 漏检。
WHITELINE = re.compile(r"between\s+photorealistic live-action and 2D cel-shaded anime", re.I)
WHITE_CG = re.compile(r"still reads as CG", re.I)
# 2026-11-15 单点锁否定式：这些词是「排除卡通/排除真人」，不是「要卡通」。
# 只替换精确短语，绝不吃整句（11-07 T1/T4 漏检教训：整句白名单会把塞进来的 cartoon 一起吞掉）。
WHITE_NEG = re.compile(
    r"\bNO\s+(?:cel shading|ink outline|toon shading|flat 2D illustration look)\b"
    r"|nothing between live-action and anime"
    r"|not photographed live-action skin", re.I)
WHITE_SINGLELOCK = re.compile(r"rendered CG throughout", re.I)
# 2026-11-15 14:57：项目画风 DNA §18.4 的正式类别名含 `stylized`。
# K1 把「裸 stylized」判红有实测依据（11-07：只写 stylized 不落可判定参数 → 圆颅大眼卡通脸），
# 但正式类别名是**整句绑定式锚**（3D + Chinese + donghua + realism 全绑），且本稿五件参数全在位。
# 故只放行这一句精确短语，绝不放行裸 stylized，也绝不吃整句（承 11-07 T1/T4 漏检教训）。
WHITE_STYLE_CATEGORY = re.compile(
    r"stylized\s+3D\s+Chinese\s+animation\s+\(donghua\)\s+realism", re.I)

# ---- K1 正向区卡通词根（命中即红） ----
CARTOON = [
    r"\bcartoon(?:y|s|ish)?\b", r"\btoon(?:y|s)?\b", r"\bcel[- ]?shad(?:ed|ing)\b",
    r"\banime\b", r"\bchibi\b", r"\bkawaii\b", r"\bQ[- ]?version\b", r"Q\s*版",
    r"\bPixar\b", r"\bDisney\b", r"\bbig[- ]head(?:ed)?\b",
    r"\boversized (?:head|eyes|irises)\b", r"\bdoll[- ]?like\b",
    r"\bflat[- ](?:shad(?:ing|ed)|colou?rs?|blocks?)\b",
    r"\bbold outlines?\b", r"\bthick outlines?\b",
    r"\bhand[- ]drawn (?:line|outline|look)", r"\blinework\b",
    r"\bstyliz(?:ed|ation)\b", r"\bstylised\b", r"\btoy[- ]?like\b",
    r"\bclaymation\b", r"\bvector art\b", r"\bsticker style\b",
    r"\b(?:6|six)[- ]head\b", r"\bsimplified (?:features|faces?)\b",
    r"卡通", r"赛璐璐", r"二次元", r"动漫眼", r"手绘线", r"大头娃娃",
]
CARTOON_RE = [(w, re.compile(w, re.I)) for w in CARTOON]

# ---- K2 五件可判定参数 + 两句锁（按块查） ----
REQUIRED = [
    ("成人比例", r"seven-and-a-half-head|seven[- ]head|adult proportions|realistic human proportions"),
    ("解剖成立", r"believable anatomy|anatomically grounded|anatomically correct"),
    ("材质微细节", r"physically based|PBR|paper fibres|anisotropic sheen|material"),
    ("光源形态", r"hard pool of|soft light|hard light|key light|light falls|light from|three-point"),
    ("物理景深", r"depth of field"),
    ("防真人锁（单点锁 或 实拍↔赛璐璐夹逼）",
     r"between photorealistic live-action and 2D cel-shaded anime|rendered CG throughout"),
    ("CG 观感锁", r"still reads as CG"),
    ("Continuity lock", r"Continuity lock\s*:|continuity lock\s*:"),
]
REQUIRED_RE = [(n, re.compile(p, re.I)) for n, p in REQUIRED]

# ---- K3 Negative 必备反卡通词 ----
NEG_REQUIRED = [
    ("cartoon/toon", r"cartoon|toon"),
    ("cel shading", r"cel[- ]?shad"),
    ("anime eyes / chibi / Q版 / 大头", r"anime eyes|oversized anime|chibi|Q\s*版|big[- ]head"),
    ("hand-drawn outlines", r"hand[- ]drawn outlines?|linework"),
    ("candy colors / 高饱和", r"candy colors|high saturation"),
]
NEG_RE = [(n, re.compile(p, re.I)) for n, p in NEG_REQUIRED]

HAZE = re.compile(r"\batmospheric\b|\bmoody\b|\bcinematic\b|volumetric lighting", re.I)
FENCE = re.compile(r"^```([A-Za-z0-9]*)\s*\n(.*?)^```\s*$", re.M | re.S)
SEG_MARK = re.compile(r"^detailed_description\s*:", re.M)
H3_DECL = re.compile(r"^detailed_description\s*:", re.M)
# 未用代码块包裹、直接写成纯文本行的 Negative 段（2026-11-11 补）
PLAIN_NEG = re.compile(r"^\s*(?:Negative|负向(?:提示词)?|反向提示词)\s*[:：]\s*(.*)$", re.M | re.I)
STYLE_MARK = re.compile(r"semi-realistic|Chinese 3D animation|3D 国漫半写实|风格头|视觉圣经|The target video uses", re.I)


def collect(text):
    """返回 (positive_blocks, negative_blocks)，每项 (起始行号, 内容)。"""
    pos, neg = [], []
    for m in FENCE.finditer(text):
        lang, body = m.group(1), m.group(2)
        if lang and lang.lower() not in ("text", ""):
            continue                      # bash / python / json 块不是提示词
        line = text.count("\n", 0, m.start()) + 1
        head = text[max(0, m.start() - 220):m.start()]
        # 2026-11-11 修 fail-open：六段式正文永远是「正向块」。
        # 旧版只看 fence 前 220 字里有没有 "Negative"：一旦稿子里出现假的
        # Negative 标签，正向块被整块误判成负向块 → pos 为空 → applicable=False
        # → 静默 0红0黄 SKIP，等于「看不懂的稿子一律算合格」。
        if SEG_MARK.search(body):
            pos.append((line, body))
            continue
        (neg if re.search(r"Negative", head, re.I) else pos).append((line, body))
    return pos, neg


def strip_whitelist(s):
    s = WHITE_STYLE_CATEGORY.sub(" ", s)
    return WHITE_NEG.sub(" ", WHITE_CG.sub(" ", WHITELINE.sub(" ", s)))


def check(path):
    reds, yellows = [], []
    text = io.open(path, encoding="utf-8", errors="ignore").read()
    pos, neg = collect(text)
    has_seg = any(SEG_MARK.search(b) for _, b in pos)
    applicable = bool(pos) and (has_seg or STYLE_MARK.search(text))

    print("=" * 64)
    print("卡通画面门禁: %s" % path)
    print("-" * 64)
    if not applicable:
        if H3_DECL.search(text):
            reds.append("K0 声明了 H3 六段式正文（detailed_description）却没解析到任何正向代码块 → "
                        "输入边界失败，禁止静默放过（fail-closed）")
            print("  [红] " + reds[0])
            return reds, []
        print("  ⤵️  SKIP（无正向提示词块，或该文档未声明画风）→ 中文分镜稿/台账不投喂，不制造假红")
        return [], []

    print("  适用：正向块 %d · Negative 块 %d · 六段式块 %s" %
          (len(pos), len(neg), "是" if has_seg else "否"))

    # K1 正向区卡通词根
    for lineno, body in pos:
        cleaned = strip_whitelist(body)
        for word, pat in CARTOON_RE:
            for hit in pat.finditer(cleaned):
                # 命中处行号 = 块起始行 + 命中前的换行数（白名单替换后行数不变）
                ln = lineno + cleaned.count("\n", 0, hit.start())
                reds.append("K1 正向区卡通词根 [%s] 第 %d 行附近：%s" %
                            (word, ln, hit.group(0).strip()))
    # K4 泛光词（黄）
    for lineno, body in pos:
        for hit in HAZE.finditer(body):
            ln = lineno + body.count("\n", 0, hit.start())
            yellows.append("K4 泛画风光词 [%s] 第 %d 行；项目 §06 禁该类词" % (hit.group(0), ln))

    # K2 六段式块五件参数
    if has_seg:
        for i, (lineno, body) in enumerate([p for p in pos if SEG_MARK.search(p[1])], 1):
            miss = [n for n, pat in REQUIRED_RE if not pat.search(body)]
            if miss:
                reds.append("K2 六段式块 #%d（第 %d 行起）缺可判定参数：%s" %
                            (i, lineno, " / ".join(miss)))

        # K3 Negative 反卡通词 / H3 六段式适配（2026-11-11，详见文件头 K3 说明）
        seg_blocks = [b for _, b in pos if SEG_MARK.search(b)]
        h3_guard = bool(seg_blocks) and all(
            WHITE_CG.search(b) and (WHITELINE.search(b) or WHITE_SINGLELOCK.search(b))
            for b in seg_blocks)
        # 兼容纯文本 Negative 段：旧版只认 fenced 块，写「Negative: xxx」而不包代码块时
        # neg 为空 → 走 H3 SKIP 黄灯，词不全也不报，属于假绿。
        plain_neg = []
        for pm in PLAIN_NEG.finditer(text):
            plain_neg.append(pm.group(1) + "\n" + text[pm.end():].split("\n\n", 1)[0])
        neg_all = "\n".join([b for _, b in neg] + plain_neg)
        if neg_all.strip():
            miss = [n for n, pat in NEG_RE if not pat.search(neg_all)]
            if miss:
                reds.append("K3 Negative 缺反卡通词根：%s" % " / ".join(miss))
        elif h3_guard:
            yellows.append("K3 SKIP(格式不适用)：H3 Ref2VA 官方六段式无 Negative 段；"
                           "每个六段式块的正向正文都带防真人锁（单点锁或夹逼句）与 CG 观感锁，"
                           "K2 已按块强检 → 不重复索要模型收不到的段落")
        else:
            reds.append("K3 六段式稿没有任何 Negative 块 → 卡通词无处拦")
    elif neg:
        joined = "\n".join(b for _, b in neg)
        miss = [n for n, pat in NEG_RE if not pat.search(joined)]
        if miss:
            reds.append("K3 Negative 缺反卡通词根：%s" % " / ".join(miss))

    for r in reds:
        print("  [红] " + r)
    for y in yellows:
        print("  [黄] " + y)
    if not reds and not yellows:
        print("  ✅ 正向区无卡通词根 · 五件参数齐全 · Negative 反卡通词齐全")
    return reds, yellows


_ST_GOOD = """```text
subject_definitions:
<Subject 1> Lu Zhao, a twenty-two years old woman, adult proportions, a seven-and-a-half-head figure, believable anatomy, a narrow oval face, straight brows, dark almond eyes, a small nose, full lips. She wears a vermilion-red robe. physically based materials, depth of field. Light from frame left. The skin still reads as CG, not photographed live-action skin; it is rendered CG throughout, with NO cel shading, NO ink outline, NO toon shading and nothing between live-action and anime. Continuity lock: same face, same robe, same candlelight in every shot.

summary: A dying woman tests the man who poisoned her.

retention_analysis: Keep the same face and the same robe.

detailed_description:
[Shot 1] (0.0-5.0s) Camera at chest height. Her right hand comes to rest against her own collar.

overall_soundscape: room tone.

non_diegetic_music: none.
```

Negative 提示词：
```text
cartoon, toon, cel shading, anime eyes, chibi, hand-drawn outlines, linework, candy colors, high saturation.
```
"""


def _selftest():
    """自检：K1/K2/K3 红出口 + K4 只黄 + 文件不存在必须计红。

    2026-11-12 新增，并守住本轮修的 BUG：main 里文件不存在时
    原为 `print(...); continue` → all_r 不增 → 退出码 0（校验不了的稿子算通过）。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="cartoon_st_")
    ok = fail = 0
    n = [0]

    def run(text=None, path=None):
        if path is None:
            n[0] += 1
            path = os.path.join(tmp, "c%02d.md" % n[0])
            io.open(path, "w", encoding="utf-8").write(text)
        r = subprocess.run([sys.executable, here, path], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "")

    def case(name, text, want_red, codes=()):
        nonlocal ok, fail
        rc, out = run(text)
        m = re.search(r"RESULT_RED=(\d+)", out)
        reds = int(m.group(1)) if m else -1
        hit = [c for c in codes if re.search(r"\b%s\b" % c, out)]
        good = (reds == 0 if want_red == 0 else reds >= want_red) and len(hit) == len(codes)
        if good:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  rc=%s reds=%s 命中=%s" % (name, rc, reds, hit))

    try:
        case("A 合规稿 → 0 红", _ST_GOOD, 0)

        case("B 正向区写 cartoon → K1",
             _ST_GOOD.replace("She wears a vermilion-red robe.",
                              "She wears a vermilion-red robe in cartoon style."),
             1, ("K1",))

        case("C 缺 K2 可判定参数 → K2",
             _ST_GOOD.replace("seven-and-a-half-head", "head")
                     .replace("believable anatomy", "anatomy")
                     .replace("physically based", "good")
                     .replace("depth of field", "blur")
                     .replace("Light from frame left", "Light")
                     .replace("still reads as CG", "good")
                     .replace("Continuity lock:", "Lock:"),
             1, ("K2",))

        case("D Negative 缺反卡通词 → K3",
             _ST_GOOD.replace(
                 "cartoon, toon, cel shading, anime eyes, chibi, hand-drawn outlines, "
                 "linework, candy colors, high saturation.",
                 "blurry, low quality"),
             1, ("K3",))

        # E 泛光词只黄不红（K4 极性）
        rc, out = run(_ST_GOOD.replace("Light from frame left", "Cinematic light from frame left"))
        if re.search(r"RESULT_RED=0\b", out) and "K4" in out:
            ok += 1
            print("  PASS  E 泛光词 cinematic → K4 黄不红")
        else:
            fail += 1
            print("  FAIL  E K4 极性  %s" % out.strip()[-100:])

        # F 文件不存在 → 计红（本轮修的 BUG）
        rc, out = run(path=os.path.join(tmp, "nope.md"))
        if rc == 1 and re.search(r"RESULT_RED=[1-9]", out) is not None:
            ok += 1
            print("  PASS  F 文件不存在 → 计红不静默放行")
        else:
            fail += 1
            print("  FAIL  F 文件不存在  rc=%s" % rc)

        # 2026-11-15：旧夹逼句稿在本门禁仍应 0 红（漂移归 h3_submit_gate 的 F1 管，不双重报）
        _legacy = _ST_GOOD.replace(
            "The skin still reads as CG, not photographed live-action skin; it is rendered CG throughout, "
            "with NO cel shading, NO ink outline, NO toon shading and nothing between live-action and anime.",
            "She sits between photorealistic live-action and 2D cel-shaded anime, and still reads as CG.")
        case("G 旧夹逼句稿 → 卡通门禁 0 红（F1 管漂移，不双重报）", _legacy, 0)

        # 2026-11-15 14:57 双向验：正式类别名放行；裸 stylized 与「白名单后塞卡通词」仍红。
        # 修误报极易造假绿，三条缺一不可（正常 True / 各退化 False）。
        _cat = ("The target video is a rendered 3D CG frame: "
                "stylized 3D Chinese animation (donghua) realism. ")
        case("H1 DNA §18.4 正式类别名 → 0 红（绑定式锚，非裸 stylized）",
             _ST_GOOD.replace("She wears a vermilion-red robe.",
                              _cat + "She wears a vermilion-red robe."), 0)
        case("H2 裸 stylized 3D render → 仍 K1 红（门禁没被削弱）",
             _ST_GOOD.replace("She wears a vermilion-red robe.",
                              "A stylized 3D render. She wears a vermilion-red robe."),
             1, ("K1",))
        case("H3 类别名后半句塞 cartoon → 仍 K1 红（精确短语不吃整句，承 T1/T4）",
             _ST_GOOD.replace("She wears a vermilion-red robe.",
                              _cat + "in cartoon style. She wears a vermilion-red robe."),
             1, ("K1",))

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    all_r, all_y = [], []
    for p in args:
        if not os.path.exists(p):
            # 2026-11-12 修 BUG：原为 print + continue，文件不存在时 all_r 不增、
            # 退出码 0 —— 「校验不了的稿子算通过」。改为按红处理。
            print("  ⚠️  文件不存在: %s" % p)
            all_r.append("文件不存在（未校验，按红处理）: %s" % p)
            continue
        r, y = check(p)
        all_r += r
        all_y += y
    print("=" * 64)
    print("卡通画面门禁：红灯 %d · 黄灯 %d" % (len(all_r), len(all_y)))
    print("  判据 K1 正向卡通词 / K2 五件参数+防真人锁+CG锁 / K3 Negative 反卡通词 为红灯；"
          "K4 泛光词为黄灯。区间句漂移由 h3_submit_gate F1 单独管。")
    print("  机检查不出「渲出来像不像卡通」——抽帧人眼仍必须看。")
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(all_r), len(all_y)))
    sys.exit(1 if all_r else 0)


if __name__ == "__main__":
    main()
