#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
G3 口型锁检查器 v2 —— 《凤血重燃》H3 投喂稿通用关卡（SEG 感知 + VO 感知）
=========================================================================
根因（翻车 #176 / #177 / 用户强约束）：MiniMax H3 的 lip-sync 绑定【画面主脸】，
【不绑定】声线标签 / 说话人身份。因此——
  只要“说话人 ≠ 画面主脸”或“镜头里另有角色的脸比说话人更抢”，
  就会串脸 / 串台词 / 口型滞后（00122 男声配女脸、00123 陆昭声配陆萦嘴）。

v2 改进（相对 v1）：
  1) SEG 感知：报告带 [SEGxx Shot N]，不再跨 8 个 SEG 把 Shot 编号混在一起。
  2) VO 感知：区分“镜内开口”与“off-screen voiceover”。off-screen 说话人不需
     是动嘴主脸，但必须被声明 off-screen / not in frame，且镜内其他人闭嘴。
  3) 修掉弱判定：说话人自身的 <Subject N> / 角色名不再被当成“竞争主脸”。

校验规则（每条带 (Sx) 台词的镜头必须全部满足）：
  G3-1  该镜必须包含一行 `G3 LIP-SYNC LOCK`
  G3-2  镜内开口说话人 M 必须被 LOCK 声明为 “the only face / the only one
        mouthing / is the only face in frame”，且锁定的 <Subject M> 与 (SM) 一致
  G3-3  镜头里出现【非 M】的角色（<Subject K> 或角色名），LOCK 必须显式写
        “lips closed / not speaking / out of frame / hand-only / no on-screen
        lips move” 之一，否则判定“竞争主脸未约束”
  G3-4  （结构红线）一镜内【镜内开口】说话人 > 1 → 一镜多语者，必须拆成独立 shot
  G3-5  （VO 镜）若某说话人标记为 off-screen/voiceover，LOCK 必须声明其
        off-screen / not in frame（且镜内主脸闭嘴），否则按 G3-3 处理

用法：
  python3 g3_lipsync_check.py <prompt.html|.md>
  python3 g3_lipsync_check.py <prompt.html|.md> --fix
  退出码 0 = 全过；非 0 = 有报红（不交付）。
"""
import sys, re, html

def unescape(s):
    return html.unescape(s)

# 角色名（用于“竞争主脸”识别，仅人物有脸）
NAME_RE = re.compile(r"\b(Lu Zhao|Lu Ying|Yuwen Yuan|A Wan)\b", re.I)
# 角色名 → Subject ID 规范映射（本项目固定卡司），用于把“竞争主脸”名字归到对应 Subject
CANON = {"lu zhao": "1", "lu ying": "3", "yuwen yuan": "4", "a wan": "6"}

def parse_subjects(text):
    """返回 {N: name} 与 人物 Subject 集合 char_ids（道具/场景 Subject 不当脸）"""
    subj = {}
    char_ids = set()
    for m in re.finditer(r"<Subject\s+(\d+)>\s+is\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", text):
        n, name = m.group(1), m.group(2)
        subj[n] = name
        seg = text[m.start():m.start()+400]
        if re.search(r"woman|man|maid|young|girl|boy|aristocrat|crown\s+prince|servant|queen|prince", seg, re.I):
            char_ids.add(n)
    return subj, char_ids

SEG_RE = re.compile(r"SEG\s*\d+", re.I)

def split_seg_shots(text):
    """返回 [(seg_label, shot_no, body)]，SEG 上下文由最近的前置 SEG 标记决定。"""
    shots = []
    cur_seg = "PREAMBLE"
    cur_no = None
    cur_lines = []
    for ln in text.split("\n"):
        sm = SEG_RE.search(ln)
        if sm:
            # 关闭上一个镜
            if cur_no is not None:
                shots.append((cur_seg, cur_no, "\n".join(cur_lines)))
                cur_no = None; cur_lines = []
            cur_seg = sm.group(0).upper().replace(" ", "")
            continue
        m = re.match(r"\s*\[Shot\s+(\d+)\]", ln)
        if m:
            if cur_no is not None:
                shots.append((cur_seg, cur_no, "\n".join(cur_lines)))
            cur_no = m.group(1)
            cur_lines = [ln]
        else:
            if cur_no is not None:
                cur_lines.append(ln)
    if cur_no is not None:
        shots.append((cur_seg, cur_no, "\n".join(cur_lines)))
    return shots

OFFSCREEN_RE = re.compile(r"off[-\s]?screen|voice[\s-]?over", re.I)

def check_file(path):
    raw = open(path, encoding="utf-8").read()
    text = unescape(raw)
    subj, char_ids = parse_subjects(text)
    shots = split_seg_shots(text)
    issues = []
    spoken_shots = 0
    for seg, no, body in shots:
        # 找本镜所有带声线的台词，并判断各自是否 off-screen
        dls = list(re.finditer(r"\(S(\d+)\)\s*<d>\[Chinese\](.*?)</d>", body))
        if not dls:
            continue
        spoken_shots += 1
        has_lock = "G3 LIP-SYNC LOCK" in body
        lock_body = ""
        if has_lock:
            lm = re.search(r"G3 LIP-SYNC LOCK[: ]*(.*?)(?:\.|$)", body, re.S)
            lock_body = (lm.group(1) if lm else "")
        # 逐句判断 off-screen
        on_screen = []   # 镜内开口说话人
        off_screen = []  # off-screen voiceover 说话人
        for d in dls:
            sx = d.group(1)
            pre = body[max(0, d.start()-160):d.start()]
            if OFFSCREEN_RE.search(pre):
                off_screen.append(sx)
            else:
                on_screen.append(sx)
        on_screen_set = sorted(set(on_screen))
        off_screen_set = sorted(set(off_screen))

        # G3-1
        if not has_lock:
            issues.append((seg, no, f"G3-1 缺失：镜内 (S{'/'.join(on_screen_set+off_screen_set)}) 台词但无 G3 LIP-SYNC LOCK 行"))
            continue

        # G3-4 一镜多语者（镜内开口 > 1）
        if len(on_screen_set) > 1:
            issues.append((seg, no, f"G3-4 一镜多语者：镜内开口说话人={on_screen_set}，必须拆成独立 shot（每人一个主镜+锁）"))
            # 仍继续校验锁，避免漏报
        # G3-5 VO：off-screen 说话人须被声明 off-screen/not in frame
        for sx in off_screen_set:
            declared_off = re.search(r"off[-\s]?screen|not in frame|voice[\s-]?over", lock_body, re.I)
            if not declared_off:
                issues.append((seg, no, f"G3-5 VO 漏声明：说话人 {subj.get(sx,'Subject'+sx)}(S{sx}) 为 off-screen voiceover，但 LOCK 未写 off-screen / not in frame"))
        # 确定“动嘴主脸” M：镜内开口唯一说话人；若镜内开口=0（纯VO）则无 M
        M = on_screen_set[0] if len(on_screen_set) == 1 else None
        if M is not None:
            speaker = subj.get(M, "Subject"+M)
            # G3-2
            ok2 = (f"<Subject {M}>" in lock_body and
                   re.search(r"only (face|one mouthing|one mouth)|the only face in frame|is the only", lock_body, re.I))
            if not ok2:
                issues.append((seg, no, f"G3-2 错位：镜 {no} 的 LOCK 未把镜内开口说话人 {speaker}(S{M}) 声明为唯一动嘴主脸"))
            # G3-3 竞争主脸约束（排除 M 自身，名字按 CANON 归到 Subject）
            others = (set(re.findall(r"<Subject\s+(\d+)>", body)) & char_ids) - {M}
            names = set(n.lower() for n in NAME_RE.findall(body))
            name_subjs = {CANON.get(n) for n in names if CANON.get(n)}
            competitors = (others | name_subjs) - {M}
            if competitors:
                guarded = re.search(r"lips closed|not speaking|out of frame|hand-only|lip[s]? firmly closed|no on-screen lips move", lock_body, re.I)
                if not guarded:
                    extra = "Subject " + ",".join(sorted(c for c in competitors if c.isdigit())) if any(c.isdigit() for c in competitors) else ""
                    name_only = [n for n in sorted(names) if CANON.get(n) in competitors]
                    if name_only:
                        extra += (" " if extra else "") + "/".join(name_only)
                    issues.append((seg, no, f"G3-3 竞争主脸未约束：镜 {no} 出现非 M 角色 {extra}，但 LOCK 未写 closed/not speaking/out of frame/hand-only"))
        else:
            # 纯 VO（镜内无人开口）或一镜多语者：要求“无镜内动嘴”声明 + 镜内主脸闭嘴
            if len(on_screen_set) == 0:
                ok_vo = re.search(r"no on-screen lips move|off[-\s]?screen voiceover|not in frame", lock_body, re.I)
                if not ok_vo:
                    issues.append((seg, no, f"G3-5 VO 漏声明：镜 {no} 为 off-screen voiceover，LOCK 须声明 no on-screen lips move / off-screen，且镜内主脸闭嘴"))
    return subj, char_ids, spoken_shots, issues

def build_lock(line, subj, char_ids):
    """为单行 shot 构造 G3 LOCK（不重复添加）。返回 (lock_text, mode) 或 None。"""
    if "G3 LIP-SYNC LOCK" in line:
        return None, None
    dls = list(re.finditer(r"\(S(\d+)\)\s*<d>\[Chinese\](.*?)</d>", line))
    if not dls:
        return None, None
    # 判断 off-screen
    on_screen, off_screen = [], []
    for d in dls:
        sx = d.group(1)
        pre = line[max(0, d.start()-160):d.start()]
        (off_screen if OFFSCREEN_RE.search(pre) else on_screen).append(sx)
    on_set = sorted(set(on_screen)); off_set = sorted(set(off_screen))
    if len(on_set) > 1:
        return None, "MULTI"  # 一镜多语者，自动补锁解不了，需人工拆
    speaker = subj.get(on_set[0], "Subject"+on_set[0]) if on_set else None
    others = (set(re.findall(r"<Subject\s+(\d+)>", line)) & char_ids)
    if on_set:
        others -= {on_set[0]}
    names = set(n.lower() for n in NAME_RE.findall(line))
    name_subjs = {CANON.get(n) for n in names if CANON.get(n)}
    if on_set:
        name_subjs -= {on_set[0]}
    # 把名字并入 others（统一为 Subject ID 处理）
    others |= name_subjs
    if not on_set:
        # 纯 VO：镜内无人开口
        guard = f" G3 LIP-SYNC LOCK: off-screen voiceover only; no on-screen lips move; "
        extras = [f"<Subject {o}> keeps lips firmly closed and does not speak" for o in sorted(others)]
        return guard + ("; ".join(extras) + "." if extras else "all on-screen subjects' lips stay closed."), "VO"
    # 单镜内开口
    guard = f" G3 LIP-SYNC LOCK: <Subject {on_set[0]}> ({speaker}) is the only face in frame and the only one mouthing; "
    extras = [f"<Subject {o}> keeps lips firmly closed and does not speak" for o in sorted(others)]
    for sx in off_set:
        extras.append(f"(S{sx}) is off-screen voiceover, not in frame, lips closed")
    return guard + ("; ".join(extras) + "." if extras else "no other subject's lips move."), "SOLE"

def fix_file(path):
    raw = open(path, encoding="utf-8").read()
    text = unescape(raw)
    subj, char_ids = parse_subjects(text)
    out_lines = []
    fixed = 0
    skipped_multi = []
    for ln in raw.split("\n"):
        uln = unescape(ln)
        if re.match(r"\s*\[Shot\s+(\d+)\]", uln) and re.search(r"\(S\d+\)\s*<d>\[Chinese\]", uln):
            lock, mode = build_lock(uln, subj, char_ids)
            if lock:
                lock = lock.replace("<", "&lt;").replace(">", "&gt;")
                ln = ln.rstrip() + lock
                fixed += 1
            elif mode == "MULTI":
                skipped_multi.append(ln.strip()[:40])
        out_lines.append(ln)
    open(path, "w", encoding="utf-8").write("\n".join(out_lines))
    return fixed, skipped_multi

def main():
    if len(sys.argv) < 2:
        print("用法: python3 g3_lipsync_check.py <prompt.html|.md> [--fix]")
        sys.exit(2)
    path = sys.argv[1]
    fix = "--fix" in sys.argv
    if fix:
        n, multi = fix_file(path)
        print(f"[--fix] 已为 {n} 个开口镜补 G3 LIP-SYNC LOCK（一镜多语者 {len(multi)} 个需人工拆镜）")
        if multi:
            print("  跳过的多语者镜（首 40 字）:")
            for m in multi:
                print("    -", m)
    subj, char_ids, spoken, issues = check_file(path)
    print(f"文件: {path}")
    print(f"识别角色槽: {subj}")
    print(f"含台词镜头数: {spoken}    报红: {len(issues)}")
    if issues:
        print("\n--- G3 报红（渲染前必须修）---")
        for seg, no, msg in issues:
            print(f"  [{seg} Shot {no}] {msg}")
        sys.exit(1)
    else:
        print("\n✅ G3 全过：每句台词的镜内开口说话人都被锁成唯一动嘴主脸（VO 镜已声明 off-screen）。")
        sys.exit(0)

if __name__ == "__main__":
    main()
