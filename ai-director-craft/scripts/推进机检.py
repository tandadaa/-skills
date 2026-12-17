# -*- coding: utf-8 -*-
"""
推进机检 —— 治「三十秒了，还不知道主角在干嘛」。

2026-11-04 用户原话：
    「现在你最主要的问题是，剧情开始30秒了，还不知道主角在干嘛，推进不了剧情。也让观众看不明白」

病根不在镜头，在结构：
    前三段（30 秒）我写了三个各自成立的漂亮段落，没有一个共同的"她现在最怕什么"。
    旧版三段 = 数桶（奇观）／带垃圾（人情）／水费（数字），观众看完 30 秒说不出她想干什么。

所以把"推进"变成每段必须申报的四件事，跑机检：
    功能      本段在开场结构里干哪一拍的活（世界异常/主角资源/代价/外部威胁/…）
    观众新知道 这一段结束时，观众比上一段多知道的具体信息（不许和上一段是同一件事）
    处境 Δ    这一段结束时她更险了还是更松了：-1 变坏 / 0 没变 / +1 变好
    段尾问题   这一段留下的、观众想追的那个问题（换了段就得换问题）

规则：
    R1 四字段齐全                                  缺 → 🔴
    R2 功能在词表内                                不在 → 🟡
    R3 前 3 段三拍齐全（世界异常＋外部威胁＋资源/代价）  缺 → 🔴
    R4 相邻段「观众新知道」是同一件事（3-gram ≥ 0.55）   → 🟡
    R5 前 3 段出现 Δ=+1（主角开局就赢，观众没压力）      → 🔴
    R6 段尾问题为空或与相邻段重复                     → 🟡
    R7 连续两段 Δ=0（原地踏步）                       → 🟡
    R8 全段 Δ 都是 0                                 → 🔴

用法：
    python 推进机检.py <H3_SEGS 目录>
    python 推进机检.py <H3_SEGS 目录> --quiet

末尾输出 RESULT_RED / RESULT_YELLOW。
"""
import sys, os, io, re, glob

if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

FUNCS = ["世界异常", "主角资源", "代价", "外部威胁", "反击", "升级", "转折", "结算", "收束"]
OPENING = 3          # 前三段 = 前 30 秒
DUP_SIM = 0.55


def norm(s):
    s = re.sub(r"[（(].*?[)）]", "", s)
    s = re.sub(r"[\s，。、；：！？“”‘’（）《》·\-—…]+", "", s)
    return s


def grams(s, n=3):
    s = norm(s)
    return set(s[i:i + n] for i in range(max(0, len(s) - n + 1)))


def jac(a, b):
    ga, gb = grams(a), grams(b)
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / len(ga | gb)


def parse(path):
    t = open(path, encoding="utf-8").read()
    def grab(key):
        m = re.search(r"[-*]\s*" + key + r"\s*[：:]\s*(.+)", t)
        if not m:
            return None
        return re.sub(r"\*\*|__|`", "", m.group(1)).strip()
    func = grab("功能")
    know = grab("观众新知道")
    delta = grab(r"处境\s*Δ")
    tail = grab("段尾问题")
    d = None
    if delta is not None:
        m = re.search(r"([+-]?\d+)", delta)
        d = int(m.group(1)) if m else None
    return {"file": os.path.basename(path), "func": func, "know": know,
            "delta": d, "delta_raw": delta, "tail": tail}


_ST_SEGS = [
    ("SEG01.md", "世界异常", "这座冷宫里没人能活着走出去", -1, "她怎么才能活过今晚"),
    ("SEG02.md", "主角资源", "她袖中藏着一枚淬毒的翡翠玉簪", -1, "她敢不敢把这枚簪子用出去"),
    ("SEG03.md", "外部威胁", "太子今夜三更会独自来偏殿", -1, "他到底什么时候动手"),
]


def _seg_text(func, know, delta, tail):
    return ("- 功能：%s\n- 观众新知道：%s\n- 处境 Δ：%+d\n- 段尾问题：%s\n"
            % (func, know, delta, tail))


def _selftest():
    """自检：四字段齐全必绿 / 缺申报黑 / 开局就赢（Δ=+1）必红。

    2026-11-12 新增。这个脚本治的是用户原话「30 秒了还不知道主角在干嘛」——
    最容易假绿的是 R1：字段缺失时若解析器返回空串却不报，整段等于没申报却算过。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="adv_st_")
    ok = fail = 0

    def mkdir(tag, segs):
        d = os.path.join(tmp, tag)
        os.makedirs(d, exist_ok=True)
        for name, txt in segs:
            open(os.path.join(d, name), "w", encoding="utf-8").write(txt)
        return d

    def run(d):
        r = subprocess.run([sys.executable, here, d], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "")

    def case(name, d, want_red, codes=()):
        nonlocal ok, fail
        rc, out = run(d)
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
        good = mkdir("good", [(n, _seg_text(f, k, d, t)) for n, f, k, d, t in _ST_SEGS])
        case("A 3 段四字段齐全 + 三拍齐 → 0 红", good, 0)

        # B 缺「段尾问题」
        miss = mkdir("miss", [("SEG01.md", "- 功能：世界异常\n- 观众新知道：没人能活着出去\n- 处境 Δ：-1\n")])
        case("B 缺申报字段 → R1 红", miss, 1, ("R1",))

        # C 开局就赢：前 3 段 Δ=+1
        win = mkdir("win", [(n, _seg_text(f, k, 1, t)) for n, f, k, _, t in _ST_SEGS])
        case("C 前 3 段 Δ=+1 → R5 红（开局没压力）", win, 1, ("R5",))

        # D 空目录 → 必红（fail-closed）
        empty = mkdir("empty", [])
        case("D 空目录 → 必红", empty, 1)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    quiet = "--quiet" in sys.argv
    if not args:
        print("用法：python 推进机检.py <H3_SEGS 目录>")
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1
    d = args[0]
    files = sorted(p for p in glob.glob(os.path.join(d, "SEG*.md")))
    if not files:
        files = sorted(p for p in glob.glob(os.path.join(d, "*.md"))
                       if not os.path.basename(p).startswith("00"))
    print("=" * 66)
    print("推进机检: %s（%d 段）" % (d, len(files)))
    print("=" * 66)
    if not files:
        print("🔴 没有找到 SEG*.md")
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1

    segs = [parse(p) for p in files]
    red = yellow = 0

    # R1 / R2
    for s in segs:
        miss = [k for k, v in
                (("功能", s["func"]), ("观众新知道", s["know"]),
                 ("处境Δ", None if s["delta"] is None else str(s["delta"])), ("段尾问题", s["tail"])) if not v]
        if miss:
            red += 1
            print("🔴 R1 %s 缺申报：%s" % (s["file"], "、".join(miss)))
            print("     → 补「**本段推进**」四行：功能 / 观众新知道 / 处境 Δ / 段尾问题")
        if s["func"]:
            f = re.sub(r"[（(].*?[)）]", "", s["func"]).strip()
            if f[:4] not in FUNCS and f not in FUNCS:
                yellow += 1
                print("🟡 R2 %s 功能「%s」不在词表（%s）" % (s["file"], s["func"], "/".join(FUNCS)))

    ok = [s for s in segs if s["func"] and s["know"] and s["delta"] is not None and s["tail"]]
    if not quiet:
        print("-" * 66)
        for s in segs:
            print("  %-26s 功能 %-6s Δ %-3s 新知道 %s"
                  % (s["file"], (s["func"] or "?")[:6],
                     "?" if s["delta"] is None else ("%+d" % s["delta"]),
                     (s["know"] or "?")[:26]))

    # R3 开场三拍
    head = ok[:OPENING]
    if len(head) >= OPENING:
        fs = [re.sub(r"[（(].*?[)）]", "", s["func"]).strip()[:4] for s in head]
        has_world = "世界异常" in fs
        has_threat = "外部威胁" in fs
        has_means = ("主角资源" in fs) or ("代价" in fs)
        lacking = [n for n, v in (("世界异常", has_world), ("外部威胁", has_threat),
                                  ("主角资源/代价", has_means)) if not v]
        if lacking:
            red += 1
            print("🔴 R3 前 %d 段（前 %d 秒）三拍不齐，缺：%s"
                  % (OPENING, OPENING * 10, "、".join(lacking)))
            print("     当前三拍：%s" % " → ".join(fs))
            print("     → 观众 30 秒内必须知道三件事：世界出了什么事／她凭什么能活／谁在逼她")
    elif len(head) < OPENING and len(segs) >= 3:
        red += 1
        print("🔴 R3 前 %d 段有 %d 段申报不全，无法判断开场三拍" % (OPENING, OPENING - len(head)))

    # R4 相邻段说的是同一件事
    for a, b in zip(ok, ok[1:]):
        sim = jac(a["know"] or "", b["know"] or "")
        if sim >= DUP_SIM:
            yellow += 1
            print("🟡 R4 %s ↔ %s 的「观众新知道」重合 %.2f，两段在说同一件事"
                  % (a["file"], b["file"], sim))

    # R5 开局主角就赢
    for s in head:
        if s["delta"] is not None and s["delta"] > 0:
            red += 1
            print("🔴 R5 %s 处境 Δ=%+d：开场主角在变好，观众没有压力" % (s["file"], s["delta"]))

    # R6 段尾问题为空/重复
    for a, b in zip(ok, ok[1:]):
        if a["tail"] and b["tail"] and jac(a["tail"], b["tail"]) >= 0.7:
            yellow += 1
            print("🟡 R6 %s ↔ %s 段尾问题几乎相同，钩子没换" % (a["file"], b["file"]))

    # R7 原地踏步
    for a, b in zip(ok, ok[1:]):
        if a["delta"] == 0 and b["delta"] == 0:
            yellow += 1
            print("🟡 R7 %s → %s 连续两段 Δ=0，剧情原地踏步" % (a["file"], b["file"]))

    # R8 全段没压力
    if ok and all(s["delta"] == 0 for s in ok):
        red += 1
        print("🔴 R8 全 %d 段处境都没变化，主角没有任何压力" % len(ok))

    print("-" * 66)
    print("红灯 %d · 黄灯 %d" % (red, yellow))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (red, yellow))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
