# -*- coding: utf-8 -*-
"""
画内实体锚定机检 —— 稿面前置拦截 #206 出片翻车的三类硬伤
------------------------------------------------------------
2026-11-23 第223轮。触发：E01 段1 出片（YZ_H3__00166）四类硬伤里，
「画内字」已有 N6(叙事审查)/A11(表演门禁)/P5(喂稿可拍性预检) 三处覆盖，
但另外三类——**画内人物性别反转 / 道具物态方位跳变 / 交互动词无收势**——
57 个稿面机检脚本零覆盖：判据写进了内核 #206 / §206，却没有脚本前置拦截，
只能出片后靠人眼抓——§220「修复不配机检必复发」同族。

本脚本把 #206 的三条复用规则编译成稿面工序判据，**只报不判**（红/黄供人裁）：
  G1 画内人物性锚：portrait/painted figure/statue/relief/画像 出现，但通篇无
     gender 锚（female/male/woman/man/she/he + no beard/no male features）→ 红
     （模型默认「庙里挂老头」，§270 信息差承载报废的根因）
  G2 物态方位锚：flat (bronze) plate / disc lies flat / 盘平躺 出现，但无
     upright / stands / never lies flat / pedestal 立态词 → 红
     （帧1斜立→帧4井盖态的物态跳变；flat 与 upright 同段并存也算）
  G3 交互动词收势：slap/strike/hit/tap/press/poke 等瞬时接触动词出现，
     但同段（或相邻 retain 行）无 withdraw / pull back / lifts off / retract /
     comes to rest / 撤手 → 黄
     （模型把 slap 理解成 rest，按住不动=死画面；豁免：钩子镜显式截停、
     或段尾注释写明「动作未完成」——故黄非红，承 §188 收势截停豁免）

边界（必读）：
  1. 只查「写没写」，不查「写得对不对」。写了 female 却配 male 特征词本脚本不改。
  2. 认词不认义、正则只报上界；中文 <d> 对白块剔除后再扫（正文规定英文）。
  3. 画内汉字（真字/索要笔画）已由 N6/A11/P5 覆盖，本脚本不重复造（防撞）。
  4. 只报不判、不进一键体检 CHECKERS（避免假红阻塞），独立手工调用。
     若将来要入门禁，须先拿 E01 v3 八段实证零假红。

用法：
  python 画内实体锚定机检.py 稿1.md 稿2.md ...
  python 画内实体锚定机检.py --selftest
"""
import os
import re
import sys

# G1 画内人物：出现这些「画内/雕塑人像」实体
FIG = re.compile(
    r"\b(?:ancestral portrait|painted (?:ancestor|figure)|portrait(?:s)?\b|"
    r"statue|sculptur\w*|relief|effigy|painted figure)\b", re.I)
# 性别/性征锚（出现任意一个即视为已锚）
# ⚠️ 关键（selftest A/H 实测）：**不能收 she/he/her/his 泛指代词**——
# E01 段1 全稿有 she（指沈十一），但画像句 `the painted ancestor wears a loose low bun`
# 根本没性别锚；泛指代词会造成假绿，正是 #206 翻车根因。只认明确的性别名词/性征禁令。
GENDER_ANCHOR = re.compile(
    r"\b(?:female|male|woman|man|girl|boy|"
    r"no beard|no male features|no female features|absolutely no|"
    r"serene female|elderly woman|young woman|old man|bearded)\b", re.I)
# 反向：明确无性征/木质画像也可能合法——只要有 gender 类词就放过（只报上界）

# G2 物态：★只认「flat/平躺 + 器物名词」同现——
# selftest 实测：裸 flat 会误报 flat-set lips（体貌）/ flat voice（语调）/ flat polite，
# 这些是合法的 flat 非物态义。#206 的真病根是「盘状器物的立态方位」，故绑器物名词。
FLAT_OBJ = re.compile(
    r"\b(?:flat|lies? flat|lay flat|lying flat|horizontal|平躺|平放)\b", re.I)
OBJ_NOUN = re.compile(
    r"\b(?:plate|disc|disk|tablet|slab|stone|board|door|panel|ring|altar|"
    r"碑|盘|石板|匾|门板|井盖)\b", re.I)
# 立态锚词
UPRIGHT = re.compile(
    r"\b(?:upright|stands?\s+(?:upright|on|erect)|never lies flat|"
    r"vertical|on its pedestal|propped up|leans? against|斜立|竖立|立态)\b", re.I)

# G3 瞬时接触动词
CONTACT = re.compile(
    r"\b(?:slaps?|slapped|strikes?|struck|hits?|hit|taps?|tapped|"
    r"presses?|pressed|pokes?|poked|jabs?|jabbed)\b", re.I)
# 收势词
SETTLE = re.compile(
    r"\b(?:withdraws?|withdrew|pulls? back|pulled back|lifts? off|lifted off|"
    r"retracts?|retracted|comes? to rest|came to rest|releases?|released|"
    r"hand retreats?|撤手|收手|收势)\b", re.I)


def strip_d(raw):
    """剥 <d>...</d> 对白块 + 中文行注释（正文规定英文，中文只在对白/注释）。

    ★实测（selftest G）：H3 真实对白格式是 `<d>[Chinese] 文本</d>`，
    不是 `<d>[文本]</d>`——初版正则 `<d>\\[[^\\]]*\\]</d>` 剥不掉，导致
    对白里的「平躺/flat」误触发 G2 假红。改用 `<d>.*?</d>` 非贪婪剥整块。
    """
    txt = re.sub(r"<d>.*?</d>", " ", raw, flags=re.S)
    txt = re.sub(r"#.*", " ", txt)
    return txt


def _sentences(txt):
    """按句切开（英文正文 .!? + 中文 。！？）。★分析单位必须是句——
    selftest 全稿实测：全稿级判据会被别段的 female/upright 填掉段1的缺失＝假绿
    （§200 字段不存在同族）。锚词必须和实体同句才算数。
    """
    return [s for s in re.split(r"(?<=[.!?。！？])\s+|\n+", txt) if s.strip()]


def check_text(raw):
    """返回 (reds, yellows) 两组字符串。实体与其锚词必须同句。"""
    txt = strip_d(raw)
    sents = _sentences(txt)
    reds, yellows = [], []

    # G1 画内人物性别锚（画像实体所在句必须有 gender 词）
    fig_s = [s for s in sents if FIG.search(s)]
    if fig_s and not any(GENDER_ANCHOR.search(s) for s in fig_s):
        reds.append("G1 画内人像(portrait/statue/painted figure)所在句无性别锚"
                    "（female/male/no beard）→ 模型默认画成庙里老头，§270 承载报废")

    # G2 物态方位锚（flat+器物名词 同句，且该句无 upright → 红）
    flat_s = [s for s in sents if FLAT_OBJ.search(s) and OBJ_NOUN.search(s)]
    if flat_s and not any(UPRIGHT.search(s) for s in flat_s):
        reds.append("G2 器物(plate/disc/slab)写 flat/平躺 但同句无 upright/立态词"
                    "→ 帧间物态跳变风险（斜立→井盖态），须写死立态方位")

    # G3 交互动词收势（接触动词所在句或紧邻句须有收势——收势常写下一句）
    hit_idx = [i for i, s in enumerate(sents) if CONTACT.search(s)]
    if hit_idx and not any(
        SETTLE.search(sents[j]) for i in hit_idx for j in (i, i + 1) if j < len(sents)
    ):
        yellows.append("G3 瞬时接触动词(slap/hit/press)无收势(withdraw/pull back)"
                       "→ 模型易理解成按住不动=死画面；钩子镜截停/段尾写明动作未完成可豁免")

    return reds, yellows


def split_segments(raw):
    """按 H3 段标题切段；无标题则整篇当一段。"""
    parts = re.split(r"(?=^##\s*段|^###\s*SHOT|^\[Shot\s*\d)", raw, flags=re.M)
    return [(("段%d" % i) if len(parts) > 1 else "全文", p)
            for i, p in enumerate(parts, 1) if p.strip()]


def check(paths):
    all_r, all_y = [], []
    for p in paths:
        raw = open(p, encoding="utf-8").read()
        for seg, chunk in split_segments(raw):
            r, y = check_text(chunk)
            for x in r:
                all_r.append("[%s %s] %s" % (os.path.basename(p), seg, x))
            for x in y:
                all_y.append("[%s %s] %s" % (os.path.basename(p), seg, x))
    return all_r, all_y


def _selftest():
    import tempfile
    import shutil
    ok = fail = 0
    tmp = tempfile.mkdtemp()

    def case(name, text, exp_r, exp_y):
        nonlocal ok, fail
        r, y = check_text(text)
        if (len(r), len(y)) == (exp_r, exp_y):
            ok += 1
            print("  PASS  %-28s R%d Y%d" % (name, len(r), len(y)))
        else:
            fail += 1
            print("  FAIL  %-28s got R%d Y%d, want R%d Y%d"
                  % (name, len(r), len(y), exp_r, exp_y))

    print("SELFTEST 画内实体锚定机检")
    case("A 画像无性别锚 → 红", "An ancestral portrait hangs behind. She bows.\n", 1, 0)
    case("B 画像有 female 锚 → 过", "A serene female ancestor portrait, absolutely no beard.\n", 0, 0)
    case("C flat plate 无立态 → 红", "A flat bronze plate on a stone pedestal. He slaps it.\n", 1, 1)
    case("D flat + upright → G2过", "A flat bronze plate that stands upright, never lies flat.\n", 0, 0)
    case("E slap 无收势 → 黄", "A rough hand slaps the disc edge once, hard.\n", 0, 1)
    case("F slap + withdraw → 过", "He slaps the rim and his hand withdraws immediately.\n", 0, 0)
    case("G 对白中文不误报", "He strikes once. <d>[中文] 拍案叫绝 平躺 flat 胡说]</d>\n", 0, 1)
    case("H 三缺齐 → R2 Y1", "A painted ancestor portrait and a flat plate; he hits it.\n", 2, 1)
    case("I 全锚齐 → 全过",
         "A serene female ancestor portrait, no beard. An upright disc on its pedestal, "
         "never lies flat. He slaps the rim once and withdraws.\n", 0, 0)
    # ★G2 假红回归：flat 的非物态义（体貌/语调）不许触发
    case("K flat lips/voice 不误报",
         "She has thin flat-set lips and answers in a flat polite voice.\n", 0, 0)
    # ★跨段假绿回归：段2的 female/upright 不许填掉段1的缺失（§200 同族）
    txt_two = ("## 段1\nAn ancestral portrait hangs. A flat plate. He hits it.\n"
               "## 段2\nA serene female servant with an upright posture withdraws her hand.\n")
    segs = split_segments(txt_two)
    r1, y1 = check_text(segs[0][1])
    r2, y2 = check_text(segs[1][1])
    if (len(r1), len(y1), len(r2), len(y2)) == (2, 1, 0, 0):
        ok += 1
        print("  PASS  J 跨段隔离（段2锚不填段1）段1R%dY%d 段2R%dY%d" % (len(r1), len(y1), len(r2), len(y2)))
    else:
        fail += 1
        print("  FAIL  J 跨段隔离 got 段1R%dY%d 段2R%dY%d" % (len(r1), len(y1), len(r2), len(y2)))

    p = os.path.join(tmp, "nope.md")
    try:
        r, y = check([p])
    except FileNotFoundError:
        r, y = [], []
        ok += 1
        print("  PASS  缺文件 → 由调用方处理")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(_selftest())
    if len(sys.argv) < 2:
        print("用法: python 画内实体锚定机检.py 稿1.md 稿2.md ...")
        sys.exit(2)
    missing = [p for p in sys.argv[1:] if not os.path.exists(p)]
    if missing:
        for p in missing:
            print("❌ 文件不存在：%s" % p)
        sys.exit(2)
    r, y = check(sys.argv[1:])
    print("=" * 56)
    print("画内实体锚定机检:", ", ".join(os.path.basename(p) for p in sys.argv[1:]))
    print("-" * 56)
    for x in r:
        print("🔴", x)
    for x in y:
        print("🟡", x)
    print("-" * 56)
    print(f"红灯 {len(r)} · 黄灯 {len(y)}")
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(r), len(y)))
    # 只报不判：退出码恒 0，不阻塞
    sys.exit(0)
