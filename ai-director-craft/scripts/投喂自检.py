# -*- coding: utf-8 -*-
"""
投喂自检 —— 跑之前确认：这一次进模型的文字，到底是不是我写的那一段。

解决的问题（2026-11-04 实测）：
    连夜跑出十条片，画面是火盆、是教室、是别人的剧，而稿子在硬盘上好好的。
    模型没有错，错的是「喂进去的那一格文字」不是这一段的稿。
    ComfyUI 的 Text 节点粘错了、粘到了没接线的死节点、或忘了 reload，
    出来的片子照样很漂亮——漂亮得让你以为是自己写崩了。

用法：
    python 投喂自检.py                              # 自动找最近改动的 workflow + 当前目录 H3_SEGS
    python 投喂自检.py <workflow.json>              # 指定 workflow
    python 投喂自检.py <workflow.json> <SEG目录>     # 指定稿子目录

判据：
    🚩 红 —— 装的根本不是本项目的稿（最像的一段相似度 < 0.45），或没有任何长文本进模型
    🟡 黄 —— 像是本项目的稿，但不像当前版本（0.45 ~ 0.80），可能粘的是旧版
    ✅ 绿 —— 明确对上某一段（≥ 0.80）

末尾输出 RESULT_RED / RESULT_YELLOW，供流水线解析。
"""
import sys, os, io, re, json, glob, time

if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

WF_DIRS = [
    r"B:/ComfyUI/ComfyUI_portable_TE_v260619/ComfyUI/user/default/workflows",
]
MIN_LEN = 180          # 短于此的文本节点不算"投喂正文"
RED_SIM, GREEN_SIM = 0.45, 0.80


def norm(s):
    s = s.lower()
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[，。、；：！？“”‘’（）《》·\-—…]", "", s)
    return s.strip()


def grams(s, n=3):
    s = norm(s)
    return set(s[i:i + n] for i in range(max(0, len(s) - n + 1)))


def sim(a, b):
    ga, gb = grams(a), grams(b)
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / len(ga | gb)


def find_seg_dir():
    """当前目录没 H3_SEGS 时，去几个常用项目根下找最近改动的那个"""
    here = os.path.join(os.getcwd(), "H3_SEGS")
    if os.path.isdir(here):
        return here
    roots = [r"C:/Users/谭/WorkBuddy", r"C:/Users/谭/Desktop"]
    hits = []
    for r in roots:
        for dp, dn, fn in os.walk(r):
            if dp.count(os.sep) - r.count(os.sep) > 3:
                dn[:] = []
                continue
            if os.path.basename(dp) == "H3_SEGS":
                if glob.glob(os.path.join(dp, "SEG*.md")):
                    hits.append((max(os.path.getmtime(p) for p in glob.glob(os.path.join(dp, "*.md"))), dp))
    return max(hits)[1] if hits else here


def latest_workflow():
    cands = []
    for d in WF_DIRS:
        cands += glob.glob(os.path.join(d, "*.json"))
    if not cands:
        return None
    return max(cands, key=os.path.getmtime)


def load_nodes(path):
    d = json.load(open(path, encoding="utf-8"))
    return d.get("nodes", d if isinstance(d, list) else []), d.get("links", [])


def text_nodes(nodes):
    out = []
    for n in nodes:
        wv = n.get("widgets_values")
        txt = None
        if isinstance(wv, str):
            txt = wv
        elif isinstance(wv, list):
            for x in wv:
                if isinstance(x, str) and len(x) > len(txt or ""):
                    txt = x
        if txt and len(txt.strip()) >= MIN_LEN:
            out.append({"id": n.get("id"), "type": n.get("type"),
                        "title": n.get("title"), "text": txt.strip()})
    return out


def out_links(node_id, links):
    """这个节点有没有往别处接线（有 = 模型能看到）"""
    c = 0
    for l in links:
        if isinstance(l, list) and len(l) > 1 and l[1] == node_id:
            c += 1
    return c


def body(text):
    """取出六段式正文（subject_definitions 之后），因为投喂时通常只粘这一段"""
    i = text.find("subject_definitions")
    if i < 0:
        return text
    tail = text[i:]
    m = re.search(r"\n#{1,3}\s", tail[1:])
    return tail[:m.start() + 1] if m else tail


def load_segs(seg_dir):
    segs = []
    for p in sorted(glob.glob(os.path.join(seg_dir, "*.md"))):
        base = os.path.basename(p)
        if base.startswith("00"):        # 投喂说明之类，不是稿
            continue
        full = open(p, encoding="utf-8").read()
        segs.append((base, full, body(full)))
    return segs


_ST_SEG = """```text
subject_definitions:
<Subject 1> Lu Zhao, a twenty-two years old woman in a vermilion-red robe, believable anatomy, dark almond eyes, a small nose, full lips. She lies on the carved wooden bed and her right hand rests against her own collar. Continuity lock: same face, same robe.

summary: A dying woman tests the man who poisoned her across the bed.

retention_analysis: Keep the same face, the same robe and the same candlelight in every shot.

detailed_description:
[Shot 1] (0.0-5.0s) Camera at chest height. Her right hand comes to rest against her own collar. She says: <d>[Chinese] 这一世我先看清他，再看他手里这盏灯。</d>

overall_soundscape: room tone, the candle wick ticking.

non_diegetic_music: none.
```
"""


def _selftest():
    """自检：装对了必绿、粘错了必红、没接线/没正文必红。

    2026-11-12 新增。这个脚本守的是「进模型的那一格文字到底是不是我写的」，
    最容易假绿的两处：① 所有文本节点都没接线却仍报通过；② 相似度阈值被改松。
    """
    import json as _json
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="feed_st_")
    seg_dir = os.path.join(tmp, "segs")
    os.makedirs(seg_dir, exist_ok=True)
    open(os.path.join(seg_dir, "SEG01.md"), "w", encoding="utf-8").write(_ST_SEG)
    ok = fail = 0
    n = [0]

    def mk_wf(text, wired=True):
        n[0] += 1
        p = os.path.join(tmp, "wf%02d.json" % n[0])
        d = {"nodes": [{"id": 5, "type": "TextEncode", "widgets_values": [text]}],
             "links": ([[1, 5, 0, 6, 0, "STRING"]] if wired else [])}
        open(p, "w", encoding="utf-8").write(_json.dumps(d))
        return p

    def run(argv):
        r = subprocess.run([sys.executable, here] + argv, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "")

    def case(name, wf, want_red, must=()):
        nonlocal ok, fail
        rc, out = run([wf, seg_dir])
        m = re.search(r"RESULT_RED=(\d+)", out)
        reds = int(m.group(1)) if m else -1
        hit = [c for c in must if c in out]
        good = (reds == 0 if want_red == 0 else reds >= want_red) and len(hit) == len(must)
        if good:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  rc=%s reds=%s 命中=%s" % (name, rc, reds, hit))

    try:
        body_txt = body(_ST_SEG)
        case("A 装的是本目录这一段 → 绿", mk_wf(body_txt), 0, ("✅",))

        case("B 装了完全无关的文字 → 红",
             mk_wf("The quick brown fox jumps over the lazy dog. " * 6), 1, ("不是本目录的稿",))

        # C 没有任何够长的文本节点
        case("C 文本节点太短（<180）→ 红", mk_wf("too short"), 1, ("没有任何长文本节点",))

        # D 有长文本但没接线 → 红（粘在死节点上等于没粘）
        case("D 长文本节点没接线 → 红", mk_wf(body_txt, wired=False), 1, ("都没有接线",))

        # E workflow 不存在 → 红
        rc, out = run([os.path.join(tmp, "nope.json"), seg_dir])
        if rc == 1 and "找不到 workflow" in out:
            ok += 1
            print("  PASS  E workflow 不存在 → 红")
        else:
            fail += 1
            print("  FAIL  E workflow 不存在  rc=%s" % rc)

        # F 稿目录不存在 → 红
        rc, out = run([mk_wf(body_txt), os.path.join(tmp, "nodir")])
        if rc == 1 and "找不到稿子目录" in out:
            ok += 1
            print("  PASS  F 稿目录不存在 → 红")
        else:
            fail += 1
            print("  FAIL  F 稿目录不存在  rc=%s" % rc)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    wf = args[0] if args else latest_workflow()
    seg_dir = args[1] if len(args) > 1 else find_seg_dir()

    print("=" * 66)
    print("[投喂自检] 跑之前先看一眼：这次进模型的是哪一段")
    print("=" * 66)
    if not wf or not os.path.exists(wf):
        print("🚩 找不到 workflow json。手动指定：python 投喂自检.py <workflow.json>")
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1
    print("workflow : %s" % wf)
    print("          （%s · %.0f KB）" % (time.strftime("%m-%d %H:%M", time.localtime(os.path.getmtime(wf))),
                                        os.path.getsize(wf) / 1024))
    if not os.path.isdir(seg_dir):
        print("🚩 找不到稿子目录：%s" % seg_dir)
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1
    segs = load_segs(seg_dir)
    print("稿子目录 : %s（%d 段）" % (seg_dir, len(segs)))
    print("-" * 66)

    nodes, links = load_nodes(wf)
    tn = text_nodes(nodes)
    if not tn:
        print("🚩 这个 workflow 里没有任何长文本节点 —— 模型拿不到提示词")
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1

    print("文本节点 %d 个：" % len(tn))
    live = []
    for t in sorted(tn, key=lambda x: -len(x["text"])):
        n_out = out_links(t["id"], links)
        head = re.sub(r"\s+", " ", t["text"])[:56]
        if n_out:
            live.append(t)
            mark = "→ 已接线，模型看得到  ★"
        else:
            mark = "→ 没有输出连线，粘在这里等于没粘  ⚠"
        print("  id=%-5s %5d 字  %s" % (t["id"], len(t["text"]), mark))
        print("           开头：%s…" % head)

    if not live:
        print("🚩 所有长文本节点都没有接线 —— 这次跑的不是文字驱动的这一段")
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1

    print("-" * 66)
    red = yellow = 0
    for t in live:
        rank = sorted(((max(sim(t["text"], f), sim(t["text"], b)), name) for name, f, b in segs),
                      reverse=True)[:3]
        best, bestf = rank[0] if rank else (0.0, "?")
        tag = "✅" if best >= GREEN_SIM else ("🟡" if best >= RED_SIM else "🚩")
        if tag == "🚩":
            red += 1
        elif tag == "🟡":
            yellow += 1
        print("%s id=%s 最像 → %s   相似度 %.2f" % (tag, t["id"], bestf, best))
        if tag != "✅" and len(rank) > 1:
            print("     次选：%s（后两名用于判断是不是粘错段）"
                  % " · ".join("%s %.2f" % (b, s) for s, b in rank[1:]))
        if tag == "🚩":
            print("     ⚠ 装的不是本目录的稿。要么粘错了项目，要么这是上一部剧留下的文字。")
        elif tag == "🟡":
            print("     ⚠ 像本项目的稿但不是这一版。核对段号，别把旧版当新版跑。")

    print("-" * 66)
    print("[结论] 红 %d · 黄 %d" % (red, yellow))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (red, yellow))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
