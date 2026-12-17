#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_role_card.py — 角色设定卡四格版式机检（2026-11-08 · 《凤血重燃》v3 实证）

为什么需要这个脚本：
  v3 里 8 个角色有 7 个正面格用「裁切法」（FRAMED FROM THE COLLARBONE DOWN），
  **只有陆昭那一份在改稿时被改回了「带头版」（WITH HEAD）**，
  01:12 出的 Krea2 图正面格因此带上了头 —— 版式对、尺寸对、正面还是带头。
  这就是 §140「改 A 会静默改坏 B」的现场复现。

  ⚠️ 2026-11-08 实跑四次后的**定案**（内核 §182）：
    「裁切法」在 Krea2 2ST 上**做不到** —— 中文裁切 / 中文正向替代主体 / 英文裁切，**三种写法全失败**。
    真正的元凶是**「四格角色设定卡」这个模板先验**：每一格都是带头全身/半身，
    我们对第 2 格的「不带头」是**局部例外**，局部例外出不过整体模板。
    **→ 能拆就拆**：正面服装身形格**单独出一张 9:16 竖幅图**（锁骨取景、无头），已验成功。
    另：本链负向节点是 ConditioningZeroOut(正向)，**独立负面段里的排除项根本没进采样器**。

  本判据据此改成：**四格卡的正面格允许带头**（L2 改为「不许同时出现两种写法」），
  **但必须另有单格裁切图的入口**（L5：文档里要有 9:16 单幅裁切图的说明/提示词）。

判据（全部 fail-closed）：
  L1 版式锁：必须出现「恰好 4 个人物 / EXACTLY four panels」类锁定句
  L2 正面格裁切：第 2 格必须含裁切标志（COLLARBONE DOWN / 裁到锁骨），
     且**不得**出现 WITH HEAD / 带头 标志
  L3 正面格零头词：第 2 格正文里不得出现 head/face/neck/头/脸/脖子（作为描述）
  L4 排除项进正向：正面格的排除声明必须落在**正向**段，不是独立负面段
  L5 负向段声明：若文档写了「负向/负面」段，必须同时有「写进正向」的提示
  L6 解析 0 个角色 → RED
  L7 自相矛盾（2026-11-08 补）：同一第 2 格既写 WITH HEAD 又写 no head / no hair /
     no face → 模型不知道听哪句，必挑一句执行（《凤血重燃》v3 实测 3 个角色中招）
  L8 被否决元素禁否定（2026-11-08 补）：no crown / no diadem / no tiara / no headdress /
     no headpiece —— 否定词会把该概念拉进画面（SKILL.md 五次实证），
     被否决元素连否定形式都不许出现在正文

用法：
  python check_role_card.py "《凤血重燃》人物参考图提示词集_v3.html"
  python check_role_card.py <file.html> --json
  python check_role_card.py <file.html> --extract      # 打印每个角色的第2格原文
"""
import io
import json
import os
import re
import sys

# 正面格裁切标志
# ⚠️ 只认**裁切指令**，不认"提及锁骨"的说明句 ——
#    定案后第 2 格是带头版，但会带一句「锁骨以下的正面服装细节另出一张 9:16 竖幅单图」，
#    那句里的"锁骨"不是裁切指令。2026-11-08 修。
CROP_MARK_EN = ["FRAMED FROM THE COLLARBONE DOWN", "cropped at the collarbone",
                "head falls OUTSIDE"]
CROP_MARK_CN = ["画框裁到锁骨以下", "裁到锁骨以下", "取景自锁骨起"]
# 正面格「带头」标志（出现即失败）
HEAD_MARK_EN = ["FRONT view — WITH HEAD", "FRONT view - WITH HEAD",
                "FRONT view WITH HEAD"]
HEAD_MARK_CN = ["正面全身，带头", "正面全身,带头", "带头，正对镜头"]
# 裁切格里的排除声明（正向）
# ⚠️ 不能用整串匹配（v3 实证踩过）：负对照里删掉整串会让判据失效。
# 改成**逐词判定**——每个词单独命中才算过。
CROP_NEG_EN = ["no head in the front panel", "NO head", "NO face", "NO neck"]
CROP_NEG_CN = ["没有头", "没有脸", "没有脖子", "不要在第 2 格正面格里画头"]

# 单格裁切图的入口标志（2026-11-08 定案：四格卡正面格带头 + 另出单格图）
SINGLE_PANEL_MARK = ["9:16", "9x16", "Portrait", "竖幅", "单格", "单独出图",
                     "STANDALONE", "single panel", "单张"]

# 版式锁定标志（v3 实证：英文侧用 TOTAL PANELS / EXACTLY four panels，中文侧用「恰好 4 个人物」「共 4 格」）
LAYOUT_EN = ["EXACTLY four panels", "exactly four panels", "TOTAL PANELS: 4",
             "TOTAL PANELS:4", "exactly four figures"]
LAYOUT_CN = ["恰好 4 个人物", "恰好4个人物", "共 4 格", "共4格", "恰好 4 个画面"]

# 负向段悬空的提示
NEG_HANG_EN = ["negative node", "ConditioningZeroOut", "negative prompt",
               "独立负面", "negative segment"]
NEG_HANG_FIX = ["写进正向", "写进正向段", "into the positive", "positive block"]

# L7 自相矛盾：同一格里既声明带头、又声明无头/无发
CONTRADICT = ["no head", "no hair", "no face", "没有头", "没有脸", "没有头发"]
# L8 被否决元素的否定式（否定会召来该概念，见 SKILL.md「不要在 prompt 里写不要某物」）
BAN_NEG = ["no crown", "no diadem", "no tiara", "no headdress", "no headpiece",
           "no phoenix crown", "no hairpiece", "不要冠", "不要凤冠", "不戴冠", "不要头饰"]


def strip_html(s):
    s = re.sub(r"<script.*?</script>", "", s, flags=re.S)
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "\n", s)
    import html as _h
    s = _h.unescape(s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s


def find_role_blocks(t):
    """按 'NN · 名字（' 切块，返回 [(编号, 名字, 块文本)]。"""
    marks = list(re.finditer(r"\n(\d\d) · ([^\n（(]{2,14})[（(]", t))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(t)
        out.append((m.group(1), m.group(2).strip(), t[m.start():end]))
    return out


def panel2_text(block):
    """抽出该角色块的第 2 格正文（英文 + 中文两处）。

    ⚠️ 2026-11-08 修：只从 `[panel 2/4]` / `【第 2 格` 这两个**标记所在的那一行**取，
    不要扫全块 —— 块里若另有「服装身形单图」一节（内含 COLLARBONE DOWN 等词），
    扫全块会把那一节误当成第 2 格 → 报「两种写法并存」的假阳性。
    """
    segs = []
    for pat in (r"\[panel 2/4[^\n]*", r"【第 2 格[^\n]*"):
        for m in re.finditer(pat, block):
            segs.append(m.group(0))
    return segs


def check(path):
    if not os.path.exists(path):
        return {"file": path, "status": "RED", "red": ["文件不存在"], "yellow": [], "notes": []}
    raw = io.open(path, encoding="utf-8").read()
    t = strip_html(raw)

    red, yellow, notes = [], [], []
    blocks = find_role_blocks(t)
    if not blocks:
        return {"file": os.path.basename(path), "status": "RED",
                "red": ["L6 解析 0 个角色（fail-closed）"], "yellow": [], "notes": []}

    n_crop = n_head = 0
    n_layout_ok = 0
    detail = []
    for no, name, blk in blocks:
        p2 = panel2_text(blk)
        if not p2:
            yellow.append("%s %s：找不到第 2 格" % (no, name))
            continue
        has_crop = any(k in seg for seg in p2 for k in CROP_MARK_EN + CROP_MARK_CN)
        has_head = any(k in seg for seg in p2 for k in HEAD_MARK_EN + HEAD_MARK_CN)
        neg_in_pos = any(k in seg for seg in p2 for k in CROP_NEG_EN + CROP_NEG_CN)
        # 逐词判定：头/脸/脖子 三个维度各自要有一句排除。
        # ⚠️ v3 实证踩过两次：
        #   ① 整串匹配会被"删掉整串"骗过 → 改成逐词
        #   ② 「任一格有排除声明就算过」会让"中文格删空、英文格还在"溜过去
        #      → 改成**每个第2格段各自**都要有
        def _hit(seg, words):
            low = seg.lower()
            for w in words:
                wlow = w.lower()
                idx = low.find(wlow)
                while idx >= 0:
                    tail = low[idx + len(wlow): idx + len(wlow) + 1]
                    if tail == "" or not tail.isalpha():
                        return True
                    idx = low.find(wlow, idx + 1)
            return False

        NEG_WORDS = {
            "head": ["没有头", "NO head", "no head in the front panel"],
            "face": ["没有脸", "NO face", "no face in the front panel"],
            "neck": ["没有脖子", "NO neck", "no neck in the front panel"],
        }
        # 每个第2格段单独判
        seg_neg = []
        for seg in p2:
            miss = [k for k, ws in NEG_WORDS.items() if not _hit(seg, ws)]
            seg_neg.append(miss)
        missing_all = sorted({k for m in seg_neg for k in m})
        n_neg_ok = 3 - len(missing_all)
        # 第2格里出现"头/脸"作为描述词（裁切句自带 NO head 除外）
        head_words = []
        for seg in p2:
            for w in ("head", "face", "neck", "头发", "脸", "脖子"):
                for mm in re.finditer(re.escape(w), seg, re.I):
                    seg_ctx = seg[max(0, mm.start() - 14):mm.start() + 8]
                    # 允许否定语境
                    if re.search(r"\bNO\b|不要|没有|no ", seg_ctx, re.I):
                        continue
                    head_words.append((w, seg_ctx.strip()))
        # L7 同段自相矛盾（逐段判，不跨段传染）：既 WITH HEAD 又 no head
        for seg in p2:
            if any(k in seg for k in HEAD_MARK_EN + HEAD_MARK_CN):
                hits = [k for k in CONTRADICT if k in seg.lower()]
                if hits:
                    red.append("L7 %s %s：正面格同一句里既写『WITH HEAD/带头』又写『%s』"
                               "→ 自相矛盾，模型必挑一句执行" % (no, name, "/".join(hits)))
                    break
        # L8 被否决元素禁否定：no crown / no headdress… 否定会召来该概念
        for seg in p2:
            hits = [k for k in BAN_NEG if k in seg.lower()]
            if hits:
                red.append("L8 %s %s：正面格出现『%s』——被否决元素连否定形式都不能写，"
                           "否定词会把该概念拉进画面；改成正面指定『要什么』"
                           % (no, name, "/".join(hits)))
                break

        detail.append({"no": no, "name": name, "crop": has_crop, "head": has_head,
                       "neg_in_pos": not missing_all, "neg_missing": missing_all,
                       "head_words": head_words[:4]})
        if has_head and has_crop:
            # 两种写法并存 = 真错（不知道该执行哪个）
            red.append("L2 %s %s：正面格同时出现**带头版**和**裁切版**两种写法 → 必错" % (no, name))
        elif has_head:
            n_head += 1
        elif has_crop:
            n_crop += 1
        else:
            red.append("L2 %s %s：正面格既没裁切也没带头标志（写法不明）" % (no, name))
        if has_crop and missing_all:
            red.append("L4 %s %s：裁切版没把『无%s』写进**正向**第2格（缺 %s）——"
                       "本链负向节点悬空，写独立负面段无效"
                       % (no, name, "/".join(missing_all), "/".join(missing_all)))
        if has_head:
            # 带头版（四格卡的正面格）→ 改判：必须另有单格裁切图的入口
            if not any(k in blk for k in SINGLE_PANEL_MARK):
                red.append("L4 %s %s：四格卡正面格改成带头版后，**必须另出单格裁切图**"
                           "（9:16 竖幅／锁骨取景），否则服装身形比例无处可看" % (no, name))
        # L1 每个角色块都必须自带版式锁，且锁里必须带数字 4
        blk_layout = False
        for k in LAYOUT_EN + LAYOUT_CN:
            if k in blk:
                blk_layout = True
                break
        # 更严：锁里必须出现 "4" 这个数字（防止 "TOTAL PANELS: several" 之类蒙过）
        if blk_layout:
            nums = re.findall(r"(?:PANELS|格|人物|figures|panels)[^\d]{0,4}(\d)", blk)
            if not any(n == "4" for n in nums):
                blk_layout = False
        if not blk_layout:
            red.append("L1 %s %s：本角色块里没有『恰好 4 格/个人物』的版式锁定句"
                       % (no, name))
        n_layout_ok += 1 if blk_layout else 0

    # L1 全文件级版式锁（弱检查：块级检查已覆盖，这里只兜底）
    has_layout = any(k in t for k in LAYOUT_EN + LAYOUT_CN)
    if not has_layout:
        red.append("L1 全文找不到版式锁定句（恰好 4 个人物 / EXACTLY four panels）")

    # L5 负向悬空提示
    if any(k in t for k in NEG_HANG_EN) and not any(k in t for k in NEG_HANG_FIX):
        yellow.append("L5 文档提到负向段/负向节点，但没写『排除项要写进正向』——本链负向节点悬空，独立负面段是白写")

    notes.append("L1 ok 版式锁定：块级 %d/%d 角色自带｜L6 ok 解析 %d 个角色"
                 % (n_layout_ok, len(blocks), len(blocks)))
    notes.append("正面格：裁切版 %d／带头版 %d（定案：带头版须配单格裁切图）" % (n_crop, n_head))
    status = "RED" if red else ("YELLOW" if yellow else "OK")
    return {"file": os.path.basename(path), "status": status, "roles": len(blocks),
            "red": red, "yellow": yellow, "notes": notes, "detail": detail}


_ST_ROLE = """TOTAL PANELS: 4

[panel 2/4] FRAMED FROM THE COLLARBONE DOWN. NO head, NO face, NO neck. The robe collar sits at the collarbone.

【第 2 格】画框裁到锁骨以下。没有头，没有脸，没有脖子。
"""

_ST_GOOD = "角色提示词集\n\n01 · 沈知微（女主）\n\n" + _ST_ROLE + "\n02 · 陈砚（男主）\n\n" + _ST_ROLE


def _selftest():
    """自检：合规卡必 OK + L2/L4/L6 逐条命中。

    2026-11-12 新增。L6 是 fail-closed（解析 0 角色必须 RED），
    L4 是「负向节点悬空」的唯一执行落点，两条都不许静默放过。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="rolecard_st_")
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

    def case(name, text, want_red, codes=()):
        nonlocal ok, fail
        rc, out = run(text)
        m = re.search(r"RED=(\d+)", out)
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
        case("A 合规卡（2 角色）→ 0 红", _ST_GOOD, 0)

        # B 裁切段删掉「NO head」→ 负向节点悬空，L4 必红
        case("B 裁切段缺 NO head → L4",
             _ST_GOOD.replace("NO head, ", ""), 1, ("L4",))

        # C 同一格既带头又裁切 → 模型不知执行哪句
        case("C 带头+裁切并存 → L2",
             _ST_GOOD.replace("[panel 2/4] FRAMED FROM THE COLLARBONE DOWN.",
                              "[panel 2/4] FRONT view — WITH HEAD, FRAMED FROM THE COLLARBONE DOWN."),
             1, ("L2",))

        # D 带头版但没给单格裁切图入口 → 服装身形无处可看
        case("D 带头版无单格图 → L4",
             ("角色提示词集\n\n01 · 沈知微（女主）\n\nTOTAL PANELS: 4\n\n"
              "[panel 2/4] FRONT view — WITH HEAD. The robe collar sits at the collarbone.\n"
              "【第 2 格】正面全身，带头。\n"),
             1, ("L4",))

        # E fail-closed：解析 0 角色必须 RED，不能算合格
        case("E 无角色块 → L6（fail-closed）", "这里没有任何角色分块。\n", 1, ("L6",))

        # F 文件不存在 → 判 RED（fail-closed，比用法错误更严：不静默放过）
        rc, out = run(path=os.path.join(tmp, "nope.txt"))
        if rc == 1 and "文件不存在" in out:
            ok += 1
            print("  PASS  F 文件不存在 → RED（fail-closed）")
        else:
            fail += 1
            print("  FAIL  F 文件不存在  rc=%s" % rc)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: python check_role_card.py <角色提示词集.html>")
        return 2
    if "--extract" in sys.argv:
        t = strip_html(io.open(args[0], encoding="utf-8").read())
        for no, name, blk in find_role_blocks(t):
            print("=" * 70)
            print("%s %s" % (no, name))
            for seg in panel2_text(blk):
                print("  ", seg[:400])
        return 0
    out = [check(p) for p in args]
    if "--json" in sys.argv:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for r in out:
            print("=" * 74)
            print("%-40s %s  角色=%s" % (r["file"], r["status"], r.get("roles", "-")))
            for x in r["red"]:
                print("  RED    " + x)
            for x in r["yellow"]:
                print("  YELLOW " + x)
            for x in r["notes"]:
                print("  ·      " + x)
        print("=" * 74)
        print("RED=%d YELLOW=%d OK=%d" % tuple(
            sum(1 for r in out if r["status"] == s) for s in ("RED", "YELLOW", "OK")))
    return 0 if all(r["status"] != "RED" for r in out) else 1


if __name__ == "__main__":
    sys.exit(main())
