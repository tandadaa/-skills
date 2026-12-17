#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
喂稿可拍性预检.py —— 把「YZ_H3__00061 真成片验片」暴露的 5 类不可拍错编译成机检。

来源：判断力内核 §二十四（2026-11-05 首次真成片验片）。那条结论是拍出来的，不是推的：
四个事件，实拍丢了两个、走形一个、过度一个。本脚本只查「不用观众、不用实拍就能判死」的部分。

用法：
    python 喂稿可拍性预检.py 稿件.txt
    python 喂稿可拍性预检.py 稿件.txt --quiet   # 只打印问题

退出码：0 = 无 FLAG；1 = 有 FLAG（按红灯处理）

五项判据：
  P1 总述段 = 会被拍成一个独立镜头（只禁实体清单；光位/介质不禁）
  P2 单镜动作 > 2 = 只保住最显眼的那个静态，因果丢失
  P3 过程动词 = 模型只实现末端状态，中途过程不拍
               （2026-11-11 例外：视线转移 "Her eyes lift from X and settle on Y"
                 自带末端落点，属视线纪律，不是物件搬运，按主语豁免；
                 同一镜里同时出现真·物件过程动词仍报红）
  P4 材质冲突 = 同一物两种材质/颜色，模型会两个都画
  P5 可读小字 = 近景必成伪汉字，要么虚化要么给真字
"""
import re
import sys

# ---------- P1：会被拍成镜头的实体（光、尘、雾不在此列） ----------
ENTITY_NOUNS = [
    "queue screen", "led screen", "monitor", "clock", "sign", "poster",
    "cabinet", "cabinets", "glass", "partition", "barrier", "window",
    "stack of", "pile of", "row of", "shelf", "shelves", "desk", "chair",
    "plant", "door", "corridor", "lamp", "ceiling light", "camera",
]
# ---------- P2：动作动词（一个镜里 >2 个就要拆） ----------
# 注意：只收「人/身体部位做主语」的动词。名词同形词（pen tip / the set of his jaw /
# a split opens in the paper）不算动作——2026-11-05 首次自测即在这三处误报，故收紧。
ACTION_VERBS = [
    r"\breach(?:es|ed)?\s+(?:for|out|into|toward)\b", r"\breaches\b", r"\breached\b",
    r"\btakes?\s+(?:the|his|her|it|a)\b", r"\btook\s+(?:the|his|her|it|a)\b",
    r"\blifts?\s+(?:the|his|her|its|away|from)\b",
    r"\bslides?\s+(?:the|his|her|it|out|after|across)\b",
    r"\bturns?\s+(?:the|his|her|it|around|toward|to)\b",
    r"\bpushes?\s+(?:the|his|her|it|toward|across|back)\b",
    r"\bpins?\s+(?:his|her|the|it)\b",
    r"\bdraws?\s+(?:his|her|a|the)\b",
    r"\bsets?\s+(?:it|the|his|her|down)\b",
    r"\bopens?\s+(?:his|her|their)\b",
    r"\bcloses?\s+(?:his|her|the|it)\b",
    r"\bpicks?\s+(?:up|the|his|her)\b",
    r"\btips?\s+(?:it|out|over|the band)\b",
    r"\brolls?\s+(?:the|his|her|it)\b",
    r"\bdrops?\s+(?:the|his|her|it)\b",
    r"\bwalks?\s+(?:in|out|toward|to|across|past)\b",
    r"\bleans?\s+(?:in|forward|over|toward)\b",
    r"\bsigns?\s+(?:the|his|her|it)\b",
]
# ---------- P3：过程动词（模型不拍中间过程） ----------
PROCESS_PATTERNS = [
    r"\btakes? off\b", r"\btook off\b", r"\bpulls? off\b", r"\bpulled off\b",
    r"\bslides? out of\b", r"\bslid out of\b", r"\blifts? from\b", r"\bcame free\b",
    r"\bcomes free\b", r"\bbegins? to\b", r"\bbegan to\b", r"\bstarts? to\b",
    r"\bstarted to\b", r"\bremoves?\b", r"\bremoved\b", r"\bpeels? off\b",
]
# ---------- P4：材质词 ----------
MATERIALS = [
    "gold", "silver", "platinum", "rose gold", "brass", "copper",
    "white gold", "steel band", "jade", "pearl",
]
# ---------- P5：可读文字风险 ----------
TEXT_RISK = [
    "printed", "print", "letters", "lettering", "handwriting", "words",
    "rows", "characters", "headline", "title", "label", "numbers",
]
TEXT_SAFE = ["blur", "soft", "unreadable", "illegible", "grey lines", "gray lines"]


def split_fields(text):
    """按六段式字段名切块，返回 {field: content}"""
    names = ["subject_definitions", "summary", "retention_analysis",
             "detailed_description", "overall_soundscape", "non_diegetic_music"]
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^\s*(" + "|".join(names) + r")\s*:\s*(.*)$", line)
        if m:
            cur = m.group(1)
            out[cur] = m.group(2)
        elif cur:
            out[cur] = out.get(cur, "") + "\n" + line
    return out


def split_shots(desc):
    """拆镜头：返回 [(镜号, 分号前, 分号后)]"""
    idx = [(m.start(), int(m.group(1))) for m in re.finditer(r"\[Shot (\d+)\]", desc)]
    shots = []
    for i, (pos, num) in enumerate(idx):
        end = idx[i + 1][0] if i + 1 < len(idx) else len(desc)
        seg = desc[pos:end]
        body = re.sub(r"^\[Shot \d+\]", "", seg)
        if ";" in body:
            head, tail = body.split(";", 1)
        else:
            head, tail = "", body
        tail = re.sub(r"<d>.*?</d>", " ", tail, flags=re.S)
        shots.append((num, head.strip(), tail.strip()))
    return shots, (desc[:idx[0][0]] if idx else desc)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    quiet = "--quiet" in sys.argv
    if not args:
        print("用法: python 喂稿可拍性预检.py 稿件.txt")
        return 2
    path = args[0]
    with open(path, encoding="utf-8", errors="ignore") as f:
        text = f.read()

    fields = split_fields(text)
    desc = fields.get("detailed_description", "")
    flags = []

    # ---------- P1 总述段 ----------
    shots, pre = split_shots(desc) if desc else ([], "")
    pre_clean = re.sub(r"<d>.*?</d>", " ", pre, flags=re.S)
    hits = [n for n in ENTITY_NOUNS if n in pre_clean.lower()]
    if len(hits) >= 2:
        flags.append(("P1", "总述段含 %d 个实体 %s → 这段会被当成一个独立镜头拍，抢走 Shot 1 的位置"
                      "（§24.3①）。处方：只留光位+介质，实体写进 <Subject N> 或具体 shot"
                      % (len(hits), hits[:5])))

    # ---------- P2 单镜动作数 ----------
    # 用单条交替式匹配：同一处只算一次（分开遍历会把 "reaches for" 算成两个动作）
    ACT_RE = re.compile("|".join(ACTION_VERBS), re.I)
    for num, _head, tail in shots:
        acts = [m.group(0) for m in ACT_RE.finditer(tail)]
        if len(acts) > 2:
            flags.append(("P2", "Shot %d 有 %d 个动作 %s → 只保住最显眼那个静态（§24.3③）。处方：拆镜，"
                                "或把非核心动作改成静态状态（lies / rests / stays）"
                          % (num, len(acts), acts[:5])))

    # ---------- P3 过程动词 ----------
    # 2026-11-11 修 P3 假阳：视线转移「Her eyes lift from X and settle on Y」不是
    # 物件搬运。P3 管的是「模型只实现末端状态，中途过程不拍」（takes off / removes /
    # lifts from a surface）；视线句自带末端落点（settle on），属视线纪律。
    # 按「主语」逐命中豁免、不按整句豁免：同一镜里若还有真·物件过程动词，仍报红。
    # 注意：`lids?` 不能裸写，否则 "The lid lifts from the box"（盒盖）也会被当成
    # 眼皮豁免 → 真过程动词漏检（2026-11-11 反向验实测）。只认眼部主语。
    GAZE_SUBJ = re.compile(
        r"\b(?:eyes?|gaze|pupils?|eyelids?|(?:upper|lower)\s+lids?)\s+$", re.I)
    LIFT_FROM = r"\blifts? from\b"
    for num, head, tail in shots:
        # 2026-11-11 补 fail-open：旧版只扫分号后的 tail，分号前（机位句+前半动作）
        # 出现过程动词会整条漏检。P3 管的是整镜，不该被一个分号切开。
        scan = (head or "") + "\n" + tail
        hit = None
        for p in PROCESS_PATTERNS:
            for m in re.finditer(p, scan, re.I):
                if p == LIFT_FROM and GAZE_SUBJ.search(scan[max(0, m.start() - 24):m.start()]):
                    continue
                hit = m.group(0)
                break
            if hit:
                break
        if hit:
            flags.append(("P3", "Shot %d 用过程动词「%s」→ 模型只实现末端状态，中间过程不拍（§24.3②）。"
                                "处方：直接写末端状态（lies on / is already signed）"
                          % (num, hit)))

    # ---------- P4 材质冲突 ----------
    body_l = desc.lower()
    mats = [m for m in MATERIALS if m in body_l]
    if len(mats) >= 2:
        flags.append(("P4", "正文出现 %d 种材质 %s → 模型会两个都画（一人两枚戒指即此因，§24.5）。"
                            "处方：材质只在一处定义一次" % (len(mats), mats)))

    # ---------- P5 可读小字 ----------
    # 词边界匹配：早期用子串，`brows`（眉毛）命中 `rows` → 假红一次。
    # 凡词表型检查都要防这个：短词（rows/label/print）几乎必然被别的词包住。
    for num, _head, tail in shots:
        tl = tail.lower()
        risk = [w for w in TEXT_RISK if re.search(r"\b" + re.escape(w) + r"\b", tl)]
        safe = any(re.search(r"\b" + re.escape(w) + r"\b", tl) for w in TEXT_SAFE)
        if risk and not safe:
            flags.append(("P5", "Shot %d 出现可读文字线索 %s 且无虚化 → 近景必成伪汉字（§24.5）。"
                                "处方：blurs into soft grey lines，或给真字" % (num, risk[:4])))

    # ---------- 输出 ----------
    if not quiet:
        print("=" * 66)
        print("喂稿可拍性预检（§二十四 · 5 项）  %s" % path)
        print("=" * 66)
        print("镜头数 %d ｜ 总述段 %d 字" % (len(shots), len(pre_clean.strip())))
        for num, _h, t in shots:
            print("  Shot %d 正文 %d 词" % (num, len(re.findall(r"[A-Za-z][A-Za-z'-]*",
                                                             re.sub(r"<[^>]+>", " ", t)))))
        print("-" * 66)

    if flags:
        for code, msg in flags:
            print("[FLAG] %-3s %s" % (code, msg))
        print("-" * 66)
        print("结果：%d 项 FLAG —— 这些都是实拍会丢事件的地方，先改再投喂。" % len(flags))
        # 兼容「一键体检.py」的结果行格式，便于并入总门禁
        print("红灯 %d · 黄灯 0" % len(flags))
        return 1

    print("结果：PASS 0 FLAG —— 5 项可拍性判据全过。")
    print("提醒：本脚本只管「拍得出来」，不管「好不好看」。后者按 §十四只能测。")
    print("红灯 0 · 黄灯 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
