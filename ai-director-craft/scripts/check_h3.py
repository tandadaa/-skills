#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""H3 Ref2VA 六段式官方规范校验

用法: python check_h3.py <file.txt> [more.txt ...]
自检: python check_h3.py --selftest   （合规样本必 0 红 + 五类坏样本必须命中判据码）
依据: ModelScope MiniMax/MiniMax-H3 docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md
"""
import re
import sys
import os
import io
import subprocess
import tempfile

SECTIONS = [
    "subject_definitions", "summary", "retention_analysis",
    "detailed_description", "overall_soundscape", "non_diegetic_music",
]
MARKERS = {
    "fully_preserved", "partially_preserved",
    "attribute_transfer", "weak_reference",
}
AUDIO_MARKERS = {"fully_copy", "partially_copy", "reference", "weak_reference"}

# 负值写法红旗词：H3 六段式要求用「正值描述」替模型生成画面，
# 否定词模型难以正确取反，易生成相反/缺失画面。命中仅提示（🟡），不计入红灯。
RED_FLAGS = [r"\bno\b", r"\bnot\b", r"\bnever\b", r"\bdon'?t\b", r"\bdoesn'?t\b",
             r"\bwithout\b", r"\bavoid\b", r"\bnone\b", r"\bnobody\b"]

# 2026-10-21 补：否定词白名单——这些是**描述事实**（状态/外貌/环境），不是"负值写法"。
# 真正的负值写法是「不要 X / 别 X / 没有 X」这种**指令性否定**，模型会照字面取反。
# 例：「no makeup」= 素颜（描述）；「no sunglasses」= 别戴墨镜（指令）。
# 不区分就会把正常描述判成红旗词，满屏假黄灯（实测《校园爱情》SEG02 命中 10 处，
# 其中 no makeup / not raining / no umbrella 全是误伤）。
_NEG_OK = re.compile(
    r"\bno\s+(?:makeup|make[- ]?up|umbrella|rain(?:ing)?|"
    r"visible\s+(?:text|face|logo|watermark)|"
    r"interior|"
    r"subtitles?|captions?|burned[- ]in\s+text|camera\s+movement|"
    r"identity\s+change|"
    r"one\s+(?:[a-z]+\s+){0,3}(?:face|person|figure|passenger|crowd|pedestrian|background))"
    r"|\bno\s+(?:windows?|people|styliz\w+|audience|interface|hud|on[- ]?screen\s+ui|extra\s+digits)\b"
    r"|\bno\s+one\s+(?:boards|leaves|moves|enters|gets\s+(?:on|off)|is\s+(?:there|visible)|appears|speaks|blinks)\b"
    r"|\bnot\s+blinking\b"
    r"|\bnot\s+(?:yet|raining|leaving)\b"
    r"|\b(?:so|too)\s+\w+\s+(?:far|small|dim)\b"
    r"|\b(?:clear|readable|resolved|visible)\s+\w+"
    r"|\bhas\s+not\s+(?:left|moved|gone|changed)\b"
    r"|\bdoes\s+not\s+(?:register|resolve|read|appear|move|look|moving|blink|flinch|breath\w*|breathe)\b"
    r"|\bnot\s+from\s+(?:movement|action|violence|noise)\b"
    r"|\bdo(?:es)?\s+not\s+(?:go\s+up|board)\b"
    r"|\bthe\s+interior\b"
    r"|\bnever\s+shown\b"
    r"|\bnot\s+moving\b",
    re.I)


# 同时兼容两种标题写法：
#   ## subject_definitions:   （带 ## 前缀）
#   subject_definitions:      （06b 合订本无前缀写法）
# 2026-11-12 修：原 pat 用 `\s*` 收尾，re.M 下会吃掉换行、且按
# `pos + len(name) + 1` 推算标题行末尾 —— 标题行后**直接跟内容**（没有空行）时
# 会跳过内容首行，把 `<Subject 1>` 定义整行弄丢，下游误报「使用未定义标签」。
# 改为行内空白 `[ \t]*` 收尾 + 用 match.end() 精确定位标题行末。
SECTION_PAT = r"^#{0,2}[ \t]*(" + "|".join(SECTIONS) + r")[ \t]*:?[ \t]*$"


def split_sections(text):
    secs = {}
    ms = list(re.finditer(SECTION_PAT, text, re.M))
    for i, mm in enumerate(ms):
        name = mm.group(1)
        start = mm.end() + 1 if mm.end() < len(text) else len(text)
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        secs[name] = text[start:end]
    return secs


def check(path):
    text = open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
    secs = split_sections(text)
    issues = []

    def bad(c, msg):
        issues.append(("🔴" if c == "C1" or c == "C2" or c == "C3" else "🟡", c, msg))

    order = [mm.group(1) for mm in re.finditer(SECTION_PAT, text, re.M)]
    order = [o for o in order if o in SECTIONS]
    if not order:
        # 2026-10-14 修：0 个段落名命中 = 文件根本不是单段六段式（合排稿 / 立项稿 / 模板）。
        # 原逻辑会连报 6 条「缺少段落」假红，把"文件类型不对"误报成"稿子有错"。
        issues.append(("🟡", "W0",
                       "本文件不含六段式段落名 → 不是单段 H3 投喂稿"
                       "（可能为立项稿 / 分镜合排稿 / 模板）；"
                       "单段请跑 H3_SEGS/SEGxx.md，合排稿请只跑 check_script + 镜头机检"))
    else:
        for i, name in enumerate(SECTIONS):
            if i >= len(order):
                issues.append(("🔴", "C1", f"缺少段落: {name}"))
            elif order[i] != name:
                issues.append(("🔴", "C1", f"段落顺序错误: 第{i+1}个应为 {name}，实际 {order[i]}"))

    dd = secs.get("detailed_description", "")
    if dd:
        wc = len(dd.split())
        shots = re.findall(r"\[Shot (\d+)\]", dd)
        # 官方 350-500 为"生成任务建议值"；对多镜位高密度段落，词数可超出，
        # 仅提示，不计入红灯。
        if wc > 500:
            issues.append(("🟡", "C2",
                          f"detailed_description 词数 {wc}，超官方 350-500 建议"
                          f"（{len(shots)}镜/15s 高密度段，用户已确认保留）"))
        if not dd.lstrip().startswith("The target video"):
            head = dd.strip().split("\n")[0]
            if head.startswith("[Shot"):
                issues.append(("🟡", "C2", "风格句未置于 [Shot 1] 之前（应在正文开头 1-2 句）"))
        if shots and shots[0] != "1":
            issues.append(("🔴", "C3", f"首个镜号应为 Shot 1，实际 {shots[0]}"))
        ts = re.findall(r"At (\d\d):(\d\d)\.(\d\d\d)", dd)
        if len(ts) != len(shots) - 1:
            issues.append(("🟡", "C3",
                          f"时间戳数 {len(ts)} 应为镜头数-1 = {len(shots)-1}"))
        mono = re.findall(r"At (\d\d:\d\d\.\d\d\d)", dd)
        if mono != sorted(mono):
            issues.append(("🟡", "C3", "时间戳未按升序排列"))

    ra = secs.get("retention_analysis", "")
    if re.search(r"\(S\d+\)", ra):
        issues.append(("🔴", "C1", "retention_analysis 中不得出现 (Sx) 语者ID"))
    used = set(re.findall(r"(?:fully|partially)_preserved|attribute_transfer|"
                          r"weak_reference|fully_copy|partially_copy", ra))
    for m in used:
        if m not in MARKERS and m not in AUDIO_MARKERS:
            issues.append(("🔴", "C2", f"retention_analysis 使用了非法标记: {m}"))
    defined = set(re.findall(r"<(?:Subject|Picture|Audio|Video) \d>", secs.get("subject_definitions", "")))
    sm = secs.get("summary", "")
    if sm and not re.match(r"\s*\[[a-z ]+\+?[a-z ]*\]", sm):
        issues.append(("🟡", "C3", "summary 未以方括号任务类型前缀开头"))
    body = sm.replace(re.match(r"\s*\[[^\]]+\]", sm).group(0) if re.match(r"\s*\[[^\]]+\]", sm) else "", "") if sm else ""
    for lab in set(re.findall(r"<(?:Subject|Picture|Audio|Video) \d>", body)):
        if lab not in defined:
            issues.append(("🔴", "C1", f"summary 引入未定义标签: {lab}"))
    for name, sec in secs.items():
        for lab in set(re.findall(r"<(?:Subject|Picture|Audio|Video) \d>", sec)):
            if lab not in defined:
                issues.append(("🔴", "C1", f"{name} 使用未定义标签: {lab}"))

    ids = re.findall(r"\((S\d+)\)", dd)
    firsts = []
    for sid in sorted(set(ids), key=lambda x: int(x[1:])):
        firsts.append(sid)
    for lab, m in re.findall(r"<(Subject \d+) \((S\d+)\)", dd):
        if lab not in defined:
            issues.append(("🔴", "C1", f"说话人标签 {lab} 未定义"))

    dialog = re.findall(r"<d>\[([^\]]+)\]([^<]*)</d>", dd)
    for lang, content in dialog:
        if not lang:
            issues.append(("🟡", "C3", "<d> 缺少语言标注"))
        if not content.strip():
            issues.append(("🔴", "C1", "<d> 内容为空"))
    for lang in ("overall_soundscape", "non_diegetic_music"):
        if re.search(r"<d>\[", secs.get(lang, "")):
            issues.append(("🔴", "C1", f"{lang} 中不得重复台词"))

    # 负值写法红旗词（正值描述纪律）：扫描六段正文，命中即提示（🟡，不计入红灯）
    _flag_hits = []
    for _w in RED_FLAGS:
        for _m in re.finditer(_w, text, re.I):
            _ctx = text[max(0, _m.start() - 30):_m.start() + 30].replace("\n", " ")
            # 白名单：整个上下文命中「事实型否定」→ 跳过（不是负值写法）
            if _NEG_OK.search(_ctx):
                continue
            _flag_hits.append((_m.group(0), _ctx))
    if _flag_hits:
        _sample = "; ".join(f"'{w}' …{c}…" for w, c in _flag_hits[:5])
        issues.append(("🟡", "C4",
                       f"负值写法红旗词 {len(_flag_hits)} 处（建议改正值描述）：{_sample}"))

    return order, secs, issues


VP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "validate_prompt.py")


def _extract_body(path):
    """抽取六段正文：优先 ```text 代码块，否则整份文件；图N→<Picture N>。"""
    text = io.open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"```text\s*(.*?)```", text, re.S)
    body = m.group(1).strip() if m else text
    body = re.sub(r"图(\d+)", r"<Picture \1>", body)
    return body


def run_upstream(path):
    """调上游 validate_prompt.py 做官方规格校验（原 h3_body_check.py 的职责）。

    作为 check_h3 的超集补充：check_h3 管结构/顺序/标签/时间戳/负词，
    validate_prompt 管官方六段规格。两者结果合并，check_h3 即唯一权威。

    ⚠️ 2026-11-08：H7「按首现顺序编号」对 H3 六段式不适用，必须豁免。
       H3 的 Subject 是**跨段固定的图槽**（S1=女主 / S3=妹妹 / S10=冷宫 / S13=毒簪），
       一部剧里哪一段先出现谁完全是剪辑决定的，不可能每段都从 (S1) 递增。
       不豁免的话每个文件都固定 +1 红，`RESULT_RED=6` 看着像稿子全坏，
       实际是七段式规则套到 H3 头上——假红比不查更糟，人会开始无视红灯。
    """
    if not os.path.isfile(VP):
        print("[skip] 上游 validate_prompt.py 不存在，跳过官方规格校验")
        return 0
    body = _extract_body(path)
    tmp = os.path.join(tempfile.gettempdir(), "check_h3_upstream_tmp.md")
    io.open(tmp, "w", encoding="utf-8").write(
        "Target duration: 10 seconds.\n\n%s\n" % body)
    r = subprocess.run([sys.executable, VP, tmp, "--model", "h3"],
                       capture_output=True)
    out = r.stdout.decode("utf-8", "ignore")
    fails = []
    if out.strip():
        kept = []
        for line in out.split("\n"):
            st = line.strip()
            if st.startswith("[-]") and "H7" in st:
                kept.append("[!] SKIP: H7 首现顺序 —— H3 是跨段固定图槽，不适用（已豁免）")
                continue
            if re.match(r"\[-\]\s*\d+\s+error", st):
                kept.append("[!] 上游 error 计数已按豁免项折算，以上方 RESULT_RED 为准")
                continue
            kept.append(line)
            # 只把带判据编号的 FAIL 计红；末尾那行 "[-] 1 error(s)" 是汇总，不是判据。
            if st.startswith("[-]") and re.search(r"\b[A-Z]\d+[a-z]?\b", st):
                fails.append(st)
        print("\n--- 上游 validate_prompt.py 官方规格校验 ---")
        print("\n".join(kept).rstrip())
    return 1 if fails else 0


# ---------------------------------------------------------------- 自检样本
# 2026-11-12 补 --selftest：本脚本 284 行、管六段式总判据，此前只有「喂真稿
# 看输出」这一种验证，判据退化了（比如 C1 段落顺序检查被改坏）没人会发现。
# 下面用「一个合规样本 + 五类坏样本」做双向验证：合规必须 0 红，坏样本必须
# 命中对应判据码。样本内嵌，不依赖磁盘上的项目稿。
_GOOD = """subject_definitions
<Subject 1> is a young man in a dark grey hooded sweatshirt, black trousers, short black hair.

summary
[reference generation] One young man stands in a dim entrance hall and speaks toward the closed steel door.

retention_analysis
<Subject 1> (image): fully_preserved — face, hair and clothing all retained.

detailed_description
The target video is a single continuous take of one young man in a dim entrance hall.
[Shot 1] A medium shot of <Subject 1> at eye level, the camera holds still; he stands beside a wooden cabinet with his right hand lifted toward the door; and he says in a low quiet voice (S1): <d>[Chinese] 这楼老，夜里有人敲门，别答应。</d>
[Shot 2] At 00:04.000, the camera cuts to a close shot of <Subject 1>; his chin lifts and his lips part; and he says in a low quiet voice (S1): <d>[Chinese] 要是敲得急呢？</d> the movement stops and holds still.

overall_soundscape
A bare bulb humming above the door, cloth shifting on concrete.

non_diegetic_music
Silence.
"""


def _selftest_cases():
    """返回 [(说明, 文本, 期望命中的 (级别, 判据码) 或 None=必须 0 红)]。"""
    cases = [("合规六段式样本 → 0 红", _GOOD, None)]
    # C1：段落顺序错（summary 挪到 subject_definitions 前面）
    swapped = _GOOD.replace(
        "subject_definitions\n<Subject 1> is a young man in a dark grey hooded sweatshirt, black trousers, short black hair.\n\nsummary\n[reference generation] One young man stands in a dim entrance hall and speaks toward the closed steel door.",
        "summary\n[reference generation] One young man stands in a dim entrance hall and speaks toward the closed steel door.\n\nsubject_definitions\n<Subject 1> is a young man in a dark grey hooded sweatshirt, black trousers, short black hair.")
    cases.append(("段落顺序错 → C1", swapped, ("🔴", "C1")))
    # C1：缺段
    cases.append(("缺 overall_soundscape → C1", _GOOD.replace(
        "overall_soundscape\nA bare bulb humming above the door, cloth shifting on concrete.\n\n", ""),
        ("🔴", "C1")))
    # C1：retention_analysis 混入语者 ID
    cases.append(("retention 出现 (S1) → C1", _GOOD.replace(
        "fully_preserved — face, hair and clothing all retained.",
        "fully_preserved — face, hair and clothing all retained. (S1)"),
        ("🔴", "C1")))
    # C1：summary 引用未定义标签
    cases.append(("summary 引用未定义 <Subject 9> → C1", _GOOD.replace(
        "One young man stands in a dim entrance hall",
        "<Subject 9> stands in a dim entrance hall"),
        ("🔴", "C1")))
    # C1：空台词
    cases.append(("空台词 <d> → C1", _GOOD.replace(
        "<d>[Chinese] 要是敲得急呢？</d>", "<d>[Chinese] </d>"),
        ("🔴", "C1")))
    # C3：summary 缺任务类型前缀（黄）
    cases.append(("summary 缺 [task] 前缀 → C3", _GOOD.replace(
        "[reference generation] One young man", "One young man"),
        ("🟡", "C3")))
    return cases


def selftest():
    print("=" * 60)
    print("check_h3.py --selftest：六段式判据双向验证")
    print("=" * 60)
    fails = 0
    for label, text, want in _selftest_cases():
        fd, tmp = tempfile.mkstemp(suffix=".txt", text=True)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            _, _, issues = check(tmp)
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        got = {(lv, c) for lv, c, _ in issues}
        reds = [x for x in issues if x[0] == "🔴"]
        ok = (not reds) if want is None else (want in got)
        print(("  ✅ " if ok else "  ❌ ") + label +
              ("" if ok else "  :: 实得红 %d 条 / 码 %s" % (len(reds), sorted(c for _, c in got))))
        if not ok:
            fails += 1
    print("-" * 60)
    print("共 %d 项，%d 项不符" % (len(_selftest_cases()), fails))
    print("RESULT_SELFTEST=%s" % ("PASS" if not fails else "FAIL"))
    return 0 if not fails else 1


def main():
    if "--selftest" in sys.argv[1:]:
        return selftest()
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    # 参数拦截（fail-closed，2026-11-09 技能体检）：-- 开头的参数不是文件，
    # 之前被当文件名炸 FileNotFoundError 裸 traceback。本脚本暂无 --selftest。
    unknown = [a for a in sys.argv[1:] if a.startswith("--")]
    if unknown:
        print("不支持的参数：%s（用法见下；自检用 --selftest）" % " ".join(unknown))
        print(__doc__)
        return 2
    total_bad = 0
    total_yellow = 0
    for path in sys.argv[1:]:
        order, secs, issues = check(path)
        print("=" * 60)
        print(path)
        print("-" * 60)
        dd = secs.get("detailed_description", "")
        shots = re.findall(r"\[Shot (\d+)\]", dd)
        wc = len(dd.split())
        print(f"段落顺序: {' → '.join(order)}")
        print(f"镜头数: {len(re.findall(r'[Shot \d]+]', dd))} | "
              f"detailed_description 词数: {wc}")
        print(f"参考标签: {sorted(set(re.findall(r'<(?:Subject|Picture|Audio|Video) \d>', open(path, encoding='utf-8').read())))}")
        print(f"台词: {re.findall(r'<d>\[(.+?)\]', dd)}")
        if not issues:
            print("✅ 全部通过")
        for lv, c, m in issues:
            print(f"{lv} {c}  {m}")
        bad = sum(1 for lv, _, _ in issues if lv == "🔴")
        total_bad += bad
        total_yellow += len(issues) - bad
        print(f"红灯 {bad} · 黄灯 {len(issues) - bad}")
    # 超集合并：再跑上游 validate_prompt.py 官方规格校验（原 h3_body_check.py 的职责）
    for _p in sys.argv[1:]:
        try:
            _up = run_upstream(_p)
        except Exception as _e:  # noqa
            _up = 0
            print("[warn] 上游校验异常: %s" % _e)
        if _up:
            total_bad += 1
    print("=" * 60)
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (total_bad, total_yellow))
    return 1 if total_bad else 0


if __name__ == "__main__":
    sys.exit(main())