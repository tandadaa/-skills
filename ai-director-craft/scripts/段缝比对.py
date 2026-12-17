#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
段缝比对.py —— 检查上一段末镜与本段首镜的承接是否成立。

用途:
    短剧分段生成时，段与段之间最容易断：上段留下一个状态，下段像没发生过。
    本脚本把「上段末态」与「本段初态」的状态词拉出来对齐，列出：
      · 承接锚点（两侧都提到）—— 好，说明接得上
      · 遗留状态（只在上一段）—— 需确认：下段是否该交代它去哪了
      · 新引入（只在本段）   —— 需确认：下段是否交代了它从哪来

用法:
    python 段缝比对.py <本段文件> --prev <上一段文件>

判定:
    RESULT_SEAM=OK    两侧有共同锚点，且无「凭空消失/凭空出现」类遗留
    RESULT_SEAM=WARN  存在需人工确认的遗留或新引入项

注意: 这是「提示清单生成器」，不是判定器。它列出要你确认的地方，
      最终「这一刀接得顺不顺」仍要人拍板 —— 和机检抓不到因果是同一个道理。

2026-11-06 补「状态准入标记」（判断力内核 §24.9）：
      上段若报 `状态准入: FAIL` / `校验: 未过` / `SSIM<0.4 ❌ 断裂`，
      本段又声明「首帧锚 = 上段末帧 / last_S{n}.png / 继承」，本脚本会打印
      🔴 提示行 + `RESULT_ADMISSION=CHECK`，但**不改变自身 rc 与 RESULT_RED**
      （保持提示器定位，不破坏 continuity_check 的既有契约）。
      硬判定在 `状态准入机检.py`（SA1 红灯，已并入一键体检），它跨文件按段号对齐。
"""

import os
import re
import sys

SECTIONS = [
    "subject_definitions", "summary", "retention_analysis",
    "detailed_description", "overall_soundscape", "non_diegetic_music",
]

# §24.9 状态准入标记：只做提示，硬判定在 状态准入机检.py（SA1）。
# 「未过校验」必须来自独立信号（SSIM／人工申报／台账），不读稿子里的「接得上」自述。
DENY_MARK = re.compile(
    r"状态准入\s*[:：]\s*(?:FAIL|0|未过|回炉|拒绝|断裂)|"
    r"校验准入\s*[:：][^\n]*\b0\b|"
    r"校验\s*[:：]\s*(?:FAIL|未过|回炉|拒绝|断裂)|"
    r"SSIM\s*=\s*0\.[0-3]\d*", re.I)
INHERIT_MARK = re.compile(
    r"首帧锚\s*[:：][^\n]*(?:上段末帧|last_S\d+)|"
    r"起点\s*[:：][^\n]*(?:上一段|上镜|上一镜)|"
    r"继承\s*[:：]|last_S\d+\.png|inherit_from", re.I)

# 状态词库：把英文描述归到可对齐的语义桶。
# 只收「会跨越段缝延续」的可见状态，不收情绪词（情绪无法用词表判定）。
VOCAB = [
    ("道具·伞", ["parasol", "umbrella"]),
    ("道具·剑", ["sword", "blade", "hilt", "edge ", "sheath"]),
    ("道具·衣饰", ["robe", "sash", "belt", "gauze", "tassel"]),
    ("站位·相背", ["back to back", "back-to-back"]),
    ("站位·平台中央", ["centre of the platform", "center of the platform", "mid-platform"]),
    ("环境·云海", ["cloud sea", "cloud bank", "the cloud", "clouds"]),
    ("环境·雾", ["mist", "fog", "haze", "vapour", "vapor"]),
    ("地貌·崖", ["cliff", "ledge", "platform", "stone"]),
    ("姿态·戒备", ["on guard", "wary", "alert", "weapon ready"]),
    ("姿态·垂下", ["lowered", "dropped", "let fall", "hangs down"]),
    ("姿态·举起", ["raised", "lifted", "up "]),
    ("状态·消失", ["gone from the frame", "disappears", "vanished", "dissolved",
                  "no longer visible", "out of frame"]),
    ("状态·消散", ["dispersed", "dissipates", "breaks apart", "scatters", "thins"]),
    ("状态·凝聚", ["condensing", "gathering", "coalescing", "re-forming",
                  "reforming", "swirling inward"]),
    ("状态·静止", ["motionless", "still", "frozen", "does not move", "neither of them moves"]),
]


def split_sections_all(text):
    """返回 [(段名, 内容), ...]，保留同名多区块（合订本一个文件里有多组六段式）。"""
    pat = r"^#{0,2}\s*(" + "|".join(SECTIONS) + r")\s*:?\s*$"
    headers = [(m.start(), m.group(1)) for m in re.finditer(pat, text, re.M)]
    secs = []
    for i, (pos, name) in enumerate(headers):
        # 2026-11-12 修 BUG：原为 `text.find("\n", pos + len(name) + 1)`，
        # 那个 +1 是拿「标题后紧跟一个字符（通常是冒号或空格）」当假设——
        # 遇到裸标题行 `detailed_description`（H3 六段式常见写法，冒号可省）
        # 就会越过本行换行符、把**第一镜整整吞掉**：首镜被错取成 [Shot 2]，
        # 段缝比对拿错镜对齐且**不报错**（静默错位）。改为从行首找换行，与标题后有没有字符无关。
        nl = text.find("\n", pos)
        start = nl + 1 if nl != -1 else len(text)
        end = headers[i + 1][0] if i + 1 < len(headers) else len(text)
        secs.append((name, text[start:end]))
    return secs


def get_shots(path):
    """返回 (首镜, 末镜, 首区块retention, 末区块retention, 区块数)。

    合订本（如 EP02-05 一个文件含多组六段式）的文件级段缝，正确语义是：
      上文件末镜 = 最后一个 detailed_description 区块的最后一镜
      本文件首镜 = 第一个 detailed_description 区块的 [Shot 1]
    之前用 dict 存 section 会只留最后一次出现，把「本文件首镜」错取成
    最后区块的首镜（跨了好几集剧情），产生假阳性——已修。
    """
    text = open(path, encoding="utf-8").read()
    blocks = split_sections_all(text)
    dds = [c for n, c in blocks if n == "detailed_description"]
    rets = [c for n, c in blocks if n == "retention_analysis"]
    if not dds:
        return None, None, "", "", 0

    def _shot(marks, dd, idx, end_idx):
        m = marks[idx]
        e = marks[end_idx].start() if end_idx is not None else len(dd)
        return int(m.group(1)), dd[m.start():e].strip()

    def first_shot(dd):
        marks = list(re.finditer(r"\[Shot (\d+)\]", dd))
        return _shot(marks, dd, 0, 1 if len(marks) > 1 else None) if marks else None

    def last_shot(dd):
        marks = list(re.finditer(r"\[Shot (\d+)\]", dd))
        return _shot(marks, dd, -1, None) if marks else None

    return (first_shot(dds[0]), last_shot(dds[-1]),
            rets[0] if rets else "", rets[-1] if rets else "", len(dds))


def buckets(fragment):
    """把一段文本命中的语义桶找出来。"""
    low = fragment.lower()
    hit = set()
    for name, keys in VOCAB:
        for k in keys:
            if k in low:
                hit.add(name)
                break
    return hit


def subjects(fragment):
    return set(re.findall(r"<(Subject \d+)>", fragment))


def seg_num(path):
    m = re.search(r"SEG(\d+)", os.path.basename(path), re.I)
    return int(m.group(1)) if m else None


def _selftest():
    """
    本脚本是「提示清单生成器」，只产出 OK/WARN/SKIP + 黄计数，不判死。
    自检锁的是**分类器**：四条提示源（段号/主体/状态桶/消失因果）各能不能命中，
    以及 SKIP 与解析失败必须显式区分（SKIP ≠ PASS）。退出码仍恒 0。
    """
    import subprocess
    import tempfile

    ok = fail = 0

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  " + name)
        else:
            fail += 1
            print("  FAIL  " + name + ("   ← " + detail if detail else ""))

    def run(args):
        p = subprocess.run([sys.executable, os.path.abspath(__file__)] + args,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="ignore", timeout=120)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    td = tempfile.mkdtemp(prefix="seam_")

    def write(name, first_body, last_body=None, ret=""):
        p = os.path.join(td, name)
        body = ["detailed_description", "[Shot 1] " + first_body]
        if last_body is not None:
            body.append("[Shot 2] " + last_body)
        if ret:
            body += ["", "retention_analysis", ret]
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(body) + "\n")
        return p

    # 共同锚点：伞 + 雾（两段都写，主体都是 Subject 1）。
    # 注意别用 "still" —— 它命中 VOCAB 的「状态·静止」，只在上一段出现就会被判成遗留。
    prev = write("SEG01_v1.md", "She raises the parasol, mist thick.",
                 "She holds the parasol, mist thick. <Subject 1> waits.")
    cur_ok = write("SEG02_v1.md", "The parasol tilts, mist thick. <Subject 1> steps in.")

    rc, out = run([cur_ok, "--prev", prev])
    case("A 两侧锚点一致 → RESULT_SEAM=OK 且黄 0",
         "RESULT_SEAM=OK" in out and "RESULT_YELLOW=0" in out and rc == 0,
         out[-300:])

    rc, out = run([cur_ok])
    case("B 缺 --prev → RESULT_SEAM=SKIP（SKIP ≠ PASS，显式打印）",
         "RESULT_SEAM=SKIP" in out and rc == 0, out[-200:])

    cur3 = write("SEG03_v1.md", "The parasol tilts, mist thick. <Subject 1> steps in.")
    rc, out = run([cur3, "--prev", prev])
    case("C 段号跳号 SEG01→SEG03 → WARN", "段号不连续" in out and "RESULT_SEAM=WARN" in out,
         out[-300:])

    cur_s2 = write("SEG02_v2.md", "The parasol tilts, mist thick. <Subject 2> steps in.")
    rc, out = run([cur_s2, "--prev", prev])
    case("D 主体无重叠 → WARN", "主体无重叠" in out and "RESULT_SEAM=WARN" in out, out[-300:])

    # 上段末镜有 sword、本段首镜无 → 真·遗留（本段 retention 也没声明）
    prev_sword = write("SEG01_v2.md", "She raises the sword, mist thick.",
                       "The sword lowered, mist thick. <Subject 1> waits.")
    cur_no = write("SEG02_v3.md", "The parasol tilts, mist thick. <Subject 1> steps in.")
    rc, out = run([cur_no, "--prev", prev_sword])
    case("E 遗留状态未接 → WARN", "遗留状态" in out and "RESULT_SEAM=WARN" in out, out[-400:])

    # §24.9 只提示不改契约
    prev_deny = write("SEG01_v3.md", "状态准入: FAIL\nShe raises the parasol, mist thick.",
                      "The parasol, mist thick. <Subject 1> waits.")
    cur_inherit = write("SEG02_v4.md", "首帧锚：上段末帧\nThe parasol, mist thick. <Subject 1>.")
    rc, out = run([cur_inherit, "--prev", prev_deny])
    case("F 上段被拒 + 本段声明继承 → RESULT_ADMISSION=CHECK",
         "RESULT_ADMISSION=CHECK" in out and rc == 0, out[-400:])

    rc, out = run([os.path.join(td, "查无此段.md"), "--prev", prev])
    case("G 本段不存在 → rc=2（不当作 SKIP 放行）", rc == 2, "rc=%s" % rc)

    bad = os.path.join(td, "SEG09_v1.md")
    with open(bad, "w", encoding="utf-8") as f:
        f.write("这不是六段式稿\n")
    rc, out = run([bad, "--prev", prev])
    case("H 解析不到镜头 → rc=2（不静默）", rc == 2 and "无法解析镜头" in out, "rc=%s" % rc)

    print()
    if fail:
        print("SELFTEST %d/%d PASS  %d FAIL" % (ok, ok + fail, fail))
        return 1
    print("SELFTEST %d/%d PASS" % (ok, ok))
    return 0


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2

    prev = None
    cur = None
    i = 0
    while i < len(args):
        if args[i] == "--prev":
            prev = args[i + 1] if i + 1 < len(args) else None
            i += 2
        else:
            cur = args[i]
            i += 1

    if not cur or not os.path.exists(cur):
        print(f"❌ 找不到本段文件: {cur}")
        return 2
    if not prev:
        print("⚠️  未提供上一段（--prev），跳过段缝比对。")
        print("RESULT_SEAM=SKIP")
        return 0
    if not os.path.exists(prev):
        print(f"❌ 找不到上一段文件: {prev}")
        return 2

    prev_first, prev_last, prev_ret_first, prev_ret_last, prev_n = get_shots(prev)
    cur_first, cur_last, cur_ret_first, cur_ret_last, cur_n = get_shots(cur)
    if not prev_last or not cur_first:
        print("❌ 无法解析镜头（请确认是 H3 六段式稿）")
        return 2

    pno, pbody = prev_last
    cno, cbody = cur_first

    print("=" * 64)
    print(f"段缝比对: {os.path.basename(prev)} [末镜 Shot {pno}]  →  "
          f"{os.path.basename(cur)} [首镜 Shot {cno}]")
    if cur_n > 1:
        print(f"· 合订本: 本文件含 {cur_n} 组六段式区块，首镜取第一区块（文件级缝）")
    print("-" * 64)

    warns = []

    # 1 · 段号连续性
    pn, cn = seg_num(prev), seg_num(cur)
    if pn is not None and cn is not None:
        if cn == pn + 1:
            print(f"✅ 段号连续: SEG{pn:02d} → SEG{cn:02d}")
        else:
            print(f"🔴 段号不连续: SEG{pn:02d} → SEG{cn:02d}（中间跳号？）")
            warns.append("段号跳号")

    # 2 · 主体标签（上段末镜若用代词无标签，则不比对，避免噪音）
    ps, cs = subjects(pbody), subjects(cbody)
    if not ps:
        print("· 主体比对跳过: 上段末镜未标注 <Subject N>（用代词叙述）")
    elif ps & cs:
        print(f"✅ 主体承接: 共同出现 {sorted(ps & cs)}")
    else:
        print(f"🟡 主体无重叠: 上段末镜 {sorted(ps)} → 本段首镜 {sorted(cs) or '无'}")
        warns.append("主体无重叠（确认是否有交接）")

    # 3 · 状态桶对齐（retention 声明过的锚点算「有意保留」，不算断点）
    pb, cb = buckets(pbody), buckets(cbody)
    declared_cur = buckets(cur_ret_first)    # 本文件首区块声明保留的状态（跟首镜同区块）
    declared_prev = buckets(prev_ret_last)   # 上文件末区块声明保留的状态（跟末镜同区块）

    both = pb & cb
    soft = (pb - cb) & declared_cur          # 本段首镜没写，但 retention 声明了保留
    real_prev = (pb - cb) - declared_cur     # 真·遗留：上段有、本段既没写也没声明
    new_in = (cb - pb) - declared_prev       # 本段新引入、上段连声明都没有

    if both:
        print(f"✅ 承接锚点: {sorted(both)}")
    if soft:
        print(f"✅ 声明保留（本段首镜未明写，但 retention_analysis 已声明）: {sorted(soft)}")
    if real_prev:
        print(f"🟡 遗留状态（上段末镜有、本段既未写也未声明）: {sorted(real_prev)}")
        warns.append("遗留状态未接")
    if new_in:
        print(f"🟡 新引入（本段首镜有、上段未铺垫）: {sorted(new_in)}")
        warns.append("新引入元素未交代")

    # 4 · 消失/凝聚 特殊性检查（雾灵那次踩过的坑）
    if "状态·消失" in pb and "状态·凝聚" not in cb and "状态·消散" not in cb:
        print("🟡 上段末镜出现「消失」类措辞，本段首镜无「消散/凝聚」过程承接")
        print("   → 确认这是否又是「凭空消失」（因果三问：因什么·可见过程·结果）")
        warns.append("消失类因果待确认")

    # 5 · §24.9 状态准入标记（只提示，不改 rc / RESULT_RED；硬判定见新脚本）
    admission_check = False
    try:
        prev_raw = open(prev, encoding="utf-8", errors="ignore").read()
        cur_raw = open(cur, encoding="utf-8", errors="ignore").read()
        if DENY_MARK.search(prev_raw) and INHERIT_MARK.search(cur_raw):
            admission_check = True
            print("🔴 状态准入：上段有「未过校验」信号，本段仍声明继承上段起点")
            print("   → 不许从它取尾帧／末态／参考图／道具外观；改用身份锚点或母版静帧")
            print("   → 硬判定跑 `python 状态准入机检.py <上段> <本段>`（SA1 红灯）")
    except OSError:
        pass
    if not admission_check:
        print("· 状态准入：未检出上段被拒信号（或本段未声明继承）")

    print("-" * 64)
    if warns:
        print(f"判定: 🟡 需人工确认 {len(warns)} 项 —— {'；'.join(warns)}")
        print("RESULT_SEAM=WARN")
        rc = 0
    else:
        print("判定: ✅ 段缝对齐（有共同锚点，无遗留/新引入断点）")
        print("RESULT_SEAM=OK")
        rc = 0
    print("=" * 64)
    print("※ 本脚本只列提示项，不判「接得顺不顺」——那一下要人拍。")
    print("RESULT_RED=0 RESULT_YELLOW=%d" % len(warns))
    print("RESULT_ADMISSION=%s" % ("CHECK" if admission_check else "OK"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
