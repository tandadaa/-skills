#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
seam_check.py — 段缝提示器（文本层 · 不判成立性）

对齐「上一段末镜」与「本段首镜」，列出：
    承接锚点（两侧都提到）—— 好，说明接得上
    遗留状态（只在上一段）—— 需确认：下段是否该交代它去哪了
    新引入（只在本段）  —— 需确认：下段是否交代了它从哪来
    硬冲突（开/关、拳/掌、站/坐）—— 大概率是"上段末帧被下段首帧否定"

它只生成"要你确认的清单"，**不判这一刀顺不顺**；接缝成立性最终交人眼与五项验收
（景别 / 机位高度 / 光向 / 朝向 / 道具位置），见 references/seam-same-frame.md。

用法:
    python seam_check.py 本段.md --prev 上段.md
    python seam_check.py 本段.md --prev 上段.md --json

退出码: 0 = 正常（无论 OK/WARN）；2 = 输入问题
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from h3_lint import split_sections  # noqa: E402

SHOT_RE = re.compile(r"\[Shot\s+(\d+)\]\s*")

# 分类状态词（只取"能改变接缝成立性"的可见状态）
CATS = {
    "手": [
        r"\bfist\b", r"\bfists\b", r"\bclench(?:ed|es)?\b", r"\bknuckles?\b",
        r"\bpalm\b", r"\bpalms\b", r"\bfingers? spread\b", r"\bopen hand\b",
        r"\bright hand\b", r"\bleft hand\b", r"\bboth hands\b",
    ],
    "门": [
        r"\bdoor (?:is )?open\b", r"\bopen door\b", r"\bdoor opens?\b", r"\bdoor swings? open\b",
        r"\bshut\b", r"\bclosed\b", r"\blatched\b", r"\bajar\b",
    ],
    "姿态": [
        r"\bstands?\b", r"\bstanding\b", r"\bsits?\b", r"\bseated\b", r"\bsitting\b",
        r"\bkneels?\b", r"\bkneeling\b", r"\blies?\b", r"\blying\b",
        r"\bcrouches?\b", r"\bbends? (?:from|at)\b",
    ],
    "道具": [
        r"\bphone\b", r"\bcup\b", r"\bteacup\b", r"\bknife\b", r"\benvelope\b",
        r"\bphotograph\b", r"\bphoto\b", r"\bletter\b", r"\bkey\b", r"\bbag\b",
        r"\bumbrella\b", r"\bbowl\b", r"\bteapot\b", r"\bpaper\b", r"\bcandle\b",
        r"\blantern\b", r"\bsword\b", r"\bneedle\b",
    ],
    "视线": [
        r"\beyes? on\b", r"\bgaze (?:on|at)\b", r"\blooks? (?:at|down|up)\b",
        r"\blids?\b", r"\bpupils?\b",
    ],
    "光": [
        r"\bbacklit\b", r"\blight from\b", r"\bwindow behind\b", r"\blamp above\b",
        r"\bin shadow\b", r"\brim light\b", r"\bsilhouette\b",
    ],
    "景别": [
        r"\bextreme close[- ]?up\b", r"\bclose[- ]?up\b", r"\bmedium close[- ]?up\b",
        r"\bmedium shot\b", r"\bwide shot\b", r"\bfull shot\b", r"\bestablishing\b",
    ],
}

CONFLICT_PAIRS = [
    ("门", [r"\bdoor (?:is )?open\b|\bopen door\b|\bdoor opens?\b|\bdoor swings? open\b"],
     [r"\bshut\b|\bclosed\b|\blatched\b"]),
    ("手", [r"\bfist\b|\bfists\b|\bclench(?:ed|es)?\b"],
     [r"\bpalm\b|\bpalms\b|\bfingers? spread\b|\bopen hand\b"]),
    ("姿态", [r"\bstands?\b|\bstanding\b"], [r"\bsits?\b|\bseated\b|\bsitting\b|\bkneels?\b|\bkneeling\b|\blies?\b|\blying\b"]),
]


def body_of(text: str) -> str:
    secs = split_sections(text)
    for key in ("detailed_description", "integrated_multimodal_description"):
        if secs.get(key):
            return secs[key]
    return text


def shots_of(body: str):
    marks = list(SHOT_RE.finditer(body))
    out = []
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        raw = body[start:end].strip()
        head, _, scene = raw.partition(";")
        out.append((int(m.group(1)), (scene if _ else raw).strip()))
    return out


def tokens(text: str):
    got = {}
    for cat, pats in CATS.items():
        s = set()
        for p in pats:
            for m in re.finditer(p, text, re.I):
                s.add(re.sub(r"\s+", " ", m.group(0).lower()))
        if s:
            got[cat] = s
    return got


def conflicts(prev_t, curr_t):
    out = []
    for cat, a_pats, b_pats in CONFLICT_PAIRS:
        a = prev_t.get(cat, set())
        b = curr_t.get(cat, set())
        hit_a = [x for x in a if any(re.search(p, x, re.I) for p in a_pats)]
        hit_b = [x for x in b if any(re.search(p, x, re.I) for p in b_pats)]
        rev_a = [x for x in a if any(re.search(p, x, re.I) for p in b_pats)]
        rev_b = [x for x in b if any(re.search(p, x, re.I) for p in a_pats)]
        if hit_a and hit_b:
            out.append(f"{cat}：上段 {hit_a} → 本段 {hit_b}")
        if rev_a and rev_b:
            out.append(f"{cat}：上段 {rev_a} → 本段 {rev_b}")
    return out


def main():
    ap = argparse.ArgumentParser(description="段缝提示器（文本层）")
    ap.add_argument("path", help="本段 md/txt")
    ap.add_argument("--prev", required=True, help="上一段 md/txt")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    cur_p, prev_p = Path(args.path), Path(args.prev)
    for p in (cur_p, prev_p):
        if not p.exists():
            print(f"文件不存在：{p}", file=sys.stderr)
            return 2
    try:
        cur = cur_p.read_text(encoding="utf-8-sig")
        prev = prev_p.read_text(encoding="utf-8-sig")
    except Exception as e:
        print(f"读取失败：{e}", file=sys.stderr)
        return 2

    prev_shots, cur_shots = shots_of(body_of(prev)), shots_of(body_of(cur))
    if not prev_shots or not cur_shots:
        print("任一段没有 [Shot N] 镜行，无法比对", file=sys.stderr)
        return 2

    cur_body = body_of(cur)
    first_m = SHOT_RE.search(cur_body)
    head = cur_shots[0][1]
    prefix = (cur_body[:first_m.start()] if first_m else "") + head
    tail = prev_shots[-1][1]
    prev_t, cur_t = tokens(tail), tokens(head)

    anchor = sorted(set(prev_t) & set(cur_t))
    left_over, new_in = {}, {}
    for cat in set(prev_t) | set(cur_t):
        a, b = prev_t.get(cat, set()), cur_t.get(cat, set())
        if a - b:
            left_over[cat] = sorted(a - b)
        if b - a:
            new_in[cat] = sorted(b - a)

    carried = bool(re.search(r"carried over|same frame edges|carry over|from the previous shot", prefix, re.I))
    conf = conflicts(prev_t, cur_t)

    warns = []
    if not carried:
        warns.append("本段首镜缺首帧承接句——补 `the first frame is carried over from the previous shot exactly, same frame edges, same lens, same light, same pose`")
    for c in conf:
        warns.append(f"接缝硬冲突 → {c}（末帧是下段首帧的物理前提，反推上段末镜改姿势）")
    for cat, vals in left_over.items():
        warns.append(f"遗留未交代（{cat}）：{vals}——确认下段是否该交代它去哪了")

    result = "WARN" if warns else "OK"

    if args.json:
        print(json.dumps({
            "prev": str(prev_p), "cur": str(cur_p),
            "prev_last_shot": prev_shots[-1][0], "cur_first_shot": cur_shots[0][0],
            "carried_over_sentence": carried,
            "anchors": anchor, "left_over": left_over, "new_in": new_in,
            "conflicts": conf, "result": f"RESULT_SEAM={result}",
        }, ensure_ascii=False, indent=2))
    else:
        print(f"上段末镜 Shot {prev_shots[-1][0]}  ↔  本段首镜 Shot {cur_shots[0][0]}")
        print(f"[{'OK' if carried else 'WARN'}] 首帧承接句：{'有' if carried else '缺（文字层未声明同一帧）'}")
        print(f"承接锚点（两侧都有）：{anchor or '无'}")
        if left_over:
            print("遗留（只在上一段）：")
            for k, v in left_over.items():
                print(f"  · {k}: {v}")
        if new_in:
            print("新引入（只在本段）：")
            for k, v in new_in.items():
                print(f"  · {k}: {v}")
        if conf:
            print("硬冲突：")
            for c in conf:
                print(f"  ! {c}")
        print()
        for w in warns:
            print(f"[WARN] {w}")
        print(f"RESULT_SEAM={result}")
        print("（提示清单，不判成立性；五项验收仍要人眼过：景别/机位高度/光向/朝向/道具位置）")

    return 0


if __name__ == "__main__":
    sys.exit(main())
