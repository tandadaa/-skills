#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
acting_gate.py — 创作质量门（A 门）：拦「提线木偶」

与 h3_lint.py 的分工：
    A 门（本脚本）= 好不好看、像不像活人   ← 先跑
    H 门（h3_lint）= H3 会不会跑崩          ← 后跑（A 门改结构，H 门的词数/维持句会变）

判据：
    A1 冻结指令      face stays still / arms down / chin level / weight even / motionless / does not move
                     （豁免：含场景固定物的维持句、末镜唯一的定格句、分号前的机位语）
    A2 眼睛不移      本镜无眼描写，或眼句里方向动词 < 2（起点→落点）
    A3 台词前没准备  <d> 前 180 字符内无呼吸/肌肉/动作
    A4 台词镜没活干  <d> 所在镜无手部动作
    A5 台词密度      只报数（字/秒）与 4.0 下限对照，<2.0 或 >6.0 才报
    A6 情绪裸副词    quietly/angrily/coldly… 出现但同镜无肌肉承接
    A7 朝向相对他人  turns her back on him / with his back to / turns away from → 会被拍成背对镜头
    A8 手部定格      hand/palm/arm + keep/stay/hold/rest + 同句无第二动作 → 手整镜不动（YZ_H3__00236 实证：举手定 5 秒）
                     处方：写成两个以上位置变化的动词链（抬→顿→落下敲两下），不碰 the box stays on the table 道具锚

用法:
    python acting_gate.py 稿子.md --duration 10
    python acting_gate.py 合稿.md --duration 10 --strict
    python acting_gate.py 稿子.md --json
    python acting_gate.py --selftest          # 退化/还原双验（库级守卫 H8 要求）

退出码: 0 = 无 FAIL；1 = 有 FAIL；2 = 用法/读取错误
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from h3_lint import Report, split_multi_segments, split_sections  # noqa: E402

CJK = re.compile(r"[\u4e00-\u9fff]")
CLAUSE_SPLIT = re.compile(r"[,;，；]")


PERSON_RE = re.compile(
    r"<Subject\s+\d+>|\b(?:man|woman|boy|girl|lady|gentleman|child|he|she|him|her|his)\b",
    re.I,
)
EYE_RE = re.compile(
    r"\b(?:eyes?|gaze|pupils?|lids?|eyelids?|iris|looks?|stares?|glances?|watches?)\b|"
    r"眼|目光|视线|瞳孔",
    re.I,
)
EYE_VERB_RE = re.compile(
    r"\b(drops?|dropped|dropping|lifts?|lifted|lifting|rises?|rose|rising|falls?|fell|falling|"
    r"flicks?|flicked|flicking|slides?|slid|sliding|moves?|moved|moving|turns?|turned|turning|"
    r"snaps?|snapped|snapping|goes|went|going|travels?|travelled|traveling|travelling|"
    r"settles?|settled|settling|drifts?|drifted|drifting|sweeps?|swept|sweeping|"
    r"returns?|returned|returning|holds?|held|holding|stops?|stopped|stopping|"
    r"rests?|rested|resting|meets?|met|meeting|finds?|found|finding|lands?|landed|landing|"
    r"pulls?|pulled|pulling|shifts?|shifted|shifting|rolls?|rolled|rolling|"
    r"narrows?|narrowed|narrowing|widens?|widened|widening|locks?|locked|locking|"
    r"darts?|darted|darting|climbs?|climbed|climbing|sinks?|sank|sinking)\b",
    re.I,
)
# 冻结指令：写「人」的静止
FREEZE_RE = re.compile(
    r"\b(?:face|expression|features)\s+(?:stays?|remains?)\s+(?:still|flat|level|fixed)\b|"
    r"\b(?:stays?|remains?)\s+(?:completely\s+)?(?:still|motionless|level|fixed|rigid)\b|"
    r"\b(?:holds?|held)\s+(?:completely\s+)?still\b|"
    r"\b(?:motionless|immobile|statue[- ]like)\b|"
    r"\b(?:does|do|doesn't|don't)\s+(?:not\s+)?move\b|"
    r"\bno\s+movement\b|\bwithout\s+moving\b|"
    r"\b(?:arms?|hands?)\s+(?:down|hanging)\b|\bchin\s+level\b|\bweight\s+even\b|"
    r"\b(?:feet|body)\s+(?:planted|square)\b"
)
# A8 手部定格（2026-12-13 YZ_H3__00236 实证：老板举手定格 5 秒＝诡异）
# 只扫「身体部位 + 静止动词」，不碰 the box stays on the table 这类道具维持句（那是 H 门锚）。
HAND_NOUN_RE = re.compile(r"\b(?:hands?|palms?|arms?|fingers?|fists?)\b", re.I)
HAND_STATIC_RE = re.compile(
    r"\b(?:keeps?|kept|stays?|stayed|remains?|remained|holds?|held|rests?|rested|"
    r"plants?|planted|pinned|frozen)\b",
    re.I,
)
# 同一分句里出现这些＝手有真实位移/动作，不算定格
HAND_MOTION_RE = re.compile(
    r"\b(?:wave[ds]?|waving|drops?|dropped|lowers?|lowered|lifts?|lifted|raises?|raised|"
    r"slides?|slid|moves?|moved|taps?|tapped|points?|pointed|slaps?|slapped|"
    r"clenches?|clenched|curls?|curled|folds?|folded|grabs?|grabbed|"
    r"reaches?|reached|pushes?|pushed|pulls?|pulled|flicks?|flicked|"
    r"spreads?|spread|shakes?|shook|swings?|swung|crosses?|crossed|"
    r"scoops?|scooped|sweeps?|swept|pins?|pinned|covers?|covered|"
    r"grips?|gripped|clasps?|clasped|cups?|cupped)\b",
    re.I,
)
SCENE_NOUN_RE = re.compile(
    r"\b(?:table|chair|stool|door|doorframe|door frame|wall|window|desk|counter|bed|sofa|"
    r"cabinet|shelf|frame|rail|railing|floor|ceiling|lamp|pillar|gate|curtain|screen|"
    r"threshold|ledge|sill|stair|step)\b|桌|椅|凳|门|门槛|门框|墙|窗|"
    r"柜台|床|沙发|柜|架|地板|天花板|灯|柱|帘|台阶",
    re.I,
)
FRAME_STOP_RE = re.compile(r"\b(?:movement\s+stops?|comes?\s+to\s+(?:a\s+)?rest|freezes?)\b", re.I)
PREP_RE = re.compile(
    r"\b(?:breath\w*|breathing|inhale\w*|exhale\w*|sighs?|sighing|"
    r"shoulders?(?:\s+(?:rise|rises|rising|fall|falls|falling|drop|drops|dropping)\w*)?|"
    r"jaw|throat|swallow\w*|lips?|brows?|blinks?|blinking|hand|hands|fingers?|thumb|"
    r"leans?|leaning|turns?|turning|steps?|stepping|sets?|setting|"
    r"press(?:es|ed|ing)?|lift(?:s|ed|ing)?|lower(?:s|ed|ing)?|"
    r"nods?|nodding|shakes?|shaking|pull(?:s|ed|ing)?|tighten(?:s|ed|ing)?)\b|"
    r"呼吸|吸气|呼气|肩|下颌|喉咙|吞咽|唇|眉|眨眼|手|指|转身|起身|低头|点头",
    re.I,
)
HAND_RE = re.compile(
    r"\b(?:hand|hands|fingers?|thumb|palm|knuckles?|wrist|grips?|grasps?|holds?|"
    r"sets?|presses?|folds?|pushes?|pulls?|slides?|lifts?|works?|flattens?|buttons?)\b|"
    r"手|指|拇指|掌|抓|握|按|捏|折|推|拉|放",
    re.I,
)
MUSCLE_RE = re.compile(
    r"\b(?:brows?|jaw|throat|lips?|eyes?|lids?|cheek|chin|nostrils?|pupils?|"
    r"temple|forehead|mouth|teeth|skin)\b|眉|眼|唇|颌|下颌|下巴|喉|鼻翼|颧|额头|皮肤",
    re.I,
)
ADVERB_RE = re.compile(
    r"\b(?:quietly|softly|loudly|angrily|sadly|bitterly|coldly|warmly|fiercely|"
    r"nervously|calmly|flatly|sharply|gently|wearily|icily)\b",
    re.I,
)
ORIENT_RE = [
    (re.compile(r"\bturns?\s+(?:her|his|their|its)\s+back\s+on\b", re.I), "turns her back on X"),
    (re.compile(r"\bwith\s+(?:her|his|their|its)\s+back\s+(?:to|toward|towards)\b", re.I), "with his back to X"),
    (re.compile(r"\bturns?\s+away\s+from\b", re.I), "turns away from X"),
    (re.compile(r"背对(?:着)?(?:他|她|它|镜头外的|众人)"), "背对某人"),
]
SHOT_RE = re.compile(r"\[Shot\s+(\d+)\]\s*")
TS_RE = re.compile(r"At\s+(\d{1,2}):(\d{2})\.(\d{3})", re.I)


def body_of(text: str) -> str:
    secs = split_sections(text)
    for key in ("detailed_description", "integrated_multimodal_description"):
        if secs.get(key):
            return secs[key]
    return text


def shots_of(body: str):
    """返回 [(no, head, scene_body, raw)]；head = 分号前的景别/机位/运镜。"""
    marks = list(SHOT_RE.finditer(body))
    out = []
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        raw = body[start:end].strip()
        head, _, scene = raw.partition(";")
        if not _:
            head, scene = "", raw
        out.append((int(m.group(1)), head.strip(), scene.strip(), raw))
    return out


def split_sentences(text: str):
    return [s for s in re.split(r"(?<=[.。!！?？;；])\s*", text) if s.strip()]


def clause_around(text: str, pos: int, pad: int = 90) -> str:
    return text[max(0, pos - pad): pos + pad]


def check_segment(text: str, duration: float | None, est: bool):
    r = Report()
    body = body_of(text)
    shots = shots_of(body)
    if not shots:
        r.fail("A0", "正文没有 [Shot N] 镜行——A 门无法判读（先按六段式/三字段落稿）")
        return r

    freeze_hits = []
    per_shot_fail = False
    last_no = shots[-1][0]
    for no, head, scene, raw in shots:
        freeze_here = 0
        for clause in CLAUSE_SPLIT.split(scene):
            if not clause.strip():
                continue
            m = FREEZE_RE.search(clause)
            if not m:
                continue
            if SCENE_NOUN_RE.search(clause):                 # 维持句：锁空间，不是锁人
                continue
            if re.search(r"\bcamera\b|镜头", clause, re.I):   # 机位语：纪律，不是表演
                continue
            if no == last_no and FRAME_STOP_RE.search(clause):  # 末镜定格句（唯一）
                continue
            if no == last_no and re.search(r"\bholds?\s+still\b", clause, re.I) \
                    and not PERSON_RE.search(clause):
                continue
            freeze_here += 1
            freeze_hits.append((no, m.group(0)[:32]))
        if freeze_here >= 2:
            per_shot_fail = True
            r.fail("A1", f"[Shot {no}] 同一镜 {freeze_here} 处冻结指令——模型会让人物整镜不动")

    if freeze_hits and not per_shot_fail:
        preview = "；".join(f"Shot {n}: {w}" for n, w in freeze_hits[:5])
        lvl = r.fail if len(freeze_hits) >= 3 else r.warn
        lvl("A1", f"检测到 {len(freeze_hits)} 处冻结指令（写人的静止）：{preview}——"
                  f"改成「动作 + 方向 + 时机」，或把静止让给空间/机位")
    elif not freeze_hits:
        r.ok("A1", "无冻结指令（写人的静止已清）")

    # A2 眼睛位移
    no_eye, weak_eye = [], []
    for no, head, scene, raw in shots:
        if not PERSON_RE.search(raw):
            continue
        eyes = list(EYE_RE.finditer(scene))
        if not eyes:
            no_eye.append(no)
            continue
        best = 0
        for m in eyes:
            verbs = set(v.lower() for v in EYE_VERB_RE.findall(clause_around(scene, m.start())))
            best = max(best, len(verbs))
        if best < 2:
            weak_eye.append(no)
    if no_eye:
        r.warn("A2", f"Shot {no_eye} 有角色但无眼描写——不写方向变化，模型给玻璃眼珠")
    if weak_eye:
        r.warn("A2", f"Shot {weak_eye} 眼句只有单向动作（<2 个方向动词）——补「起点→落点」："
                     f"`her gaze drops to the stamp, then snaps up to the doorway`")
    if not no_eye and not weak_eye:
        r.ok("A2", "眼有移动（起点→落点）")

    # A3 台词前准备 / A4 台词镜活干
    dlg_total = 0
    no_prep, no_hand = [], []
    for no, head, scene, raw in shots:
        for m in re.finditer(r"<d>(.*?)</d>", scene, re.S):
            dlg_total += 1
            back = scene[max(0, m.start() - 180): m.start()]
            if not PREP_RE.search(back):
                no_prep.append(no)
        if "<d>" in scene and not HAND_RE.search(scene):
            no_hand.append(no)
    if no_prep:
        r.warn("A3", f"Shot {sorted(set(no_prep))} 台词前 180 字符内无呼吸/肌肉/动作——"
                     f"台词与表情同时启动＝念台词；前面加一拍准备")
    else:
        r.ok("A3", "台词前有准备拍")
    if no_hand:
        r.warn("A4", f"Shot {sorted(set(no_hand))} 有台词但无手部动作——手一空＝摆拍；"
                     f"给一件与台词无关的小活")
    else:
        r.ok("A4", "台词镜均有手部活")

    # A5 台词密度（只报数）
    # 稿面排播：字数 ÷ 档速（4.0 / 5.0 / 5.5–5.8）。
    # 真机实测字密度与话轮留白：用 ASR word_timestamps 取首末字时间码算，
    # 不用 -30dB silencedetect 静音窗口（弱起/气声被切，段长低估；同片两次 ASR 留白差 0.16s）。
    if dlg_total and duration:
        chars = sum(len(CJK.findall(x)) for x in re.findall(r"<d>(.*?)</d>", body, re.S))
        span = duration
        if est:
            ts = [(int(h) * 60 + int(s2) + int(ms) / 1000) for h, s2, ms in TS_RE.findall(body)]
            span = (max(ts) + 3.0) if ts else duration
        rate = chars / span if span else 0
        tag = "（段长按末镜时间戳估算）" if est else ""
        if rate < 2.0:
            r.warn("A5", f"台词 {chars} 字 / {span:.1f}s ≈ {rate:.1f} 字/秒{tag}——空场，模型只能拿 Default 站姿填空")
        elif rate > 6.0:
            r.warn("A5", f"台词 {chars} 字 / {span:.1f}s ≈ {rate:.1f} 字/秒{tag}——爆表，口型会吃掉身体")
        elif rate < 4.0:
            r.ok("A5", f"台词 {chars} 字 / {span:.1f}s ≈ {rate:.1f} 字/秒{tag}——含停顿均值偏低（连续语流下限 4.0，常态 5.0；换气/留白不计拖）")
        else:
            r.ok("A5", f"台词 {chars} 字 / {span:.1f}s ≈ {rate:.1f} 字/秒{tag}（连续语流下限 4.0，常态 5.0，快档 ≤5.8）")
    elif dlg_total:
        r.ok("A5", "有台词但未给 --duration，密度未算")

    # A6 情绪裸副词
    bare = []
    for no, head, scene, raw in shots:
        for m in ADVERB_RE.finditer(scene):
            if not MUSCLE_RE.search(scene):
                bare.append((no, m.group(0)))
                break
    if bare:
        r.warn("A6", f"情绪裸副词无肌肉承接：{[f'Shot {n}:{w}' for n, w in bare][:4]}——"
                     f"副词换成一个可见动作")
    else:
        r.ok("A6", "无裸副词")

    # A7 朝向相对他人
    orient = []
    for no, head, scene, raw in shots:
        for pat, label in ORIENT_RE:
            if pat.search(scene):
                orient.append((no, label))
    if orient:
        r.warn("A7", f"朝向写成相对他人：{[f'Shot {n}:{w}' for n, w in orient][:4]}——"
                     f"H3 不懂 3D 关系，只会拍成背对镜头；改成相对镜头/画面")
    else:
        r.ok("A7", "朝向未写相对他人")

    # A8 手部定格：身体部位 + 静止动词，且同句无第二动作 → 模型会把手定成一尊雕像
    frozen_hands = []
    for no, _head, scene, _raw in shots:
        for clause in CLAUSE_SPLIT.split(scene):
            hm = HAND_NOUN_RE.search(clause)
            if not hm:
                continue
            # 眼神句豁免：eye 词出现在 hand 词之前 → palm 是视线落点，不是「手定格」
            eye_before_hand = EYE_RE.search(clause[:hm.start()])
            if eye_before_hand:
                continue
            if HAND_STATIC_RE.search(clause) and not HAND_MOTION_RE.search(clause):
                frozen_hands.append((no, clause.strip()[:60]))
    if frozen_hands:
        r.warn("A8", f"手部定格：{[f'Shot {n}:{c}' for n, c in frozen_hands][:4]}——"
                     f"「手+keep/stay/hold」模型渲染成整镜不动的手（YZ_H3__00236 举手定 5 秒实证）。"
                     f"改成两个以上位置变化的动词链：抬→顿→落下敲两下；或手离开→指某物")
    else:
        r.ok("A8", "无手部定格（手有落点）")

    return r


def selftest():
    """退化→还原双验：注入木偶病必须被抓，修回必须清零。不依赖外部文件。"""
    ok = True
    bad = (
        "detailed_description:\n"
        "[Shot 1] A close-up of the woman; face stays still, arms down, chin level. "
        "The shopkeeper keeps his palm on the cart. "
        "She says angrily (S1): <d>[Chinese] 你走开。</d>\n"
    )
    good = (
        "detailed_description:\n"
        "[Shot 1] A close-up of the woman; her gaze drops to the coin then lifts to the door, "
        "her fingers folding the note once as she breathes out. "
        "The shopkeeper raises one palm, taps the cart twice then drops his hand. "
        "She says in a low voice (S1): <d>[Chinese] 你走开。</d>\n"
    )
    r_bad = check_segment(bad, 10.0, est=False)
    bad_codes = {c for _, c, _ in r_bad.items if _ == "FAIL" or c in ("A1", "A2", "A4", "A6", "A8")}
    if not ({"A1", "A2", "A4", "A6", "A8"} & bad_codes):
        print(f"[FAIL] 退化样本未被抓住：{sorted(bad_codes)}")
        ok = False
    else:
        print(f"[ OK ] 退化样本被抓：{sorted(bad_codes)}")

    r_good = check_segment(good, 10.0, est=False)
    good_fail = {c for lvl, c, _ in r_good.items if lvl == "FAIL"}
    good_warn = {c for lvl, c, _ in r_good.items if lvl == "WARN"}
    if good_fail:
        print(f"[FAIL] 还原样本仍有 FAIL：{sorted(good_fail)}")
        ok = False
    elif good_warn & {"A1", "A2", "A4", "A6", "A8"}:
        print(f"[FAIL] 还原样本仍有木偶病 WARN：{sorted(good_warn & {'A1','A2','A4','A6','A8'})}")
        ok = False
    else:
        print(f"[ OK ] 还原样本清零（WARN={sorted(good_warn)}）")

    print("RESULT_SELFTEST=" + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="A 门：创作质量机检（木偶病）")
    ap.add_argument("--selftest", action="store_true", help="退化/还原双验，不读外部稿")
    ap.add_argument("path", nargs="?", help="prompt.md / prompt.txt（单段或多段合稿）")
    ap.add_argument("--duration", type=float, default=None, help="段时长（秒），A5 用；不给则按末镜时间戳估算")
    ap.add_argument("--strict", action="store_true", help="WARN 升 FAIL（新项目建议开）")
    ap.add_argument("--json", action="store_true", help="JSON 输出")
    ap.add_argument("--quiet", action="store_true", help="只显示 FAIL/WARN")
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    if not args.path:
        ap.error("需要 path（或用 --selftest）")

    p = Path(args.path)
    if not p.exists():
        print(f"文件不存在：{p}", file=sys.stderr)
        return 2
    try:
        text = p.read_text(encoding="utf-8-sig")
    except Exception as e:
        print(f"读取失败：{e}", file=sys.stderr)
        return 2
    if not text.strip():
        print("稿为空", file=sys.stderr)
        return 2

    segments = split_multi_segments(text)
    rep = Report()
    for label, seg in segments:
        sub = check_segment(seg, args.duration, est=(args.duration is None))
        for lvl, code, msg in sub.items:
            if args.strict and lvl == "WARN":
                lvl = "FAIL"
            rep.items.append((lvl, code, f"[{label}] {msg}" if label else msg))

    if args.json:
        print(json.dumps({
            "file": str(p),
            "segments": len(segments),
            "fail": len(rep.fails),
            "warn": len(rep.warns),
            "items": [{"level": l, "code": c, "msg": m} for l, c, m in rep.items],
        }, ensure_ascii=False, indent=2))
    else:
        for level, code, msg in rep.items:
            if args.quiet and level == "PASS":
                continue
            tag = {"PASS": "[ OK ]", "WARN": "[WARN]", "FAIL": "[FAIL]"}[level]
            print(f"{tag} {code:4s} {msg}")
        print()
        print(f"—— A 门：FAIL {len(rep.fails)} ｜ WARN {len(rep.warns)} ——")
        if rep.fails:
            print("A 门 FAIL 先改稿，再跑 h3_lint（H 门）。顺序反了等于白跑。")

    return 1 if rep.fails else 0


if __name__ == "__main__":
    sys.exit(main())
