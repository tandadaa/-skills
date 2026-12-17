#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
出片前判据对账机检（第241轮 §292）
=====================================
把 §291「出片前对账硬门」从文字判据升格为机器拦截——连犯四次可达性缺口
（§289 人物 / §291 节奏 / 本轮双人交互），根因是「判据在库却没调」靠自觉查表
靠不住。本脚本在出片前扫 H3 投喂稿，逼五层判据「写出来」，红>0 禁出片。

只查形式（用户纪律：机检只逼你写出来，不判戏成立）。绿 ≠ 戏成立。

用法：
  python 出片前对账机检.py <prompt.txt>        # 对账单个投喂稿
  python 出片前对账机检.py selftest             # 自检（构造正/反例）
"""
import re
import sys
import os

# 五层判据（对应 §288 信息 / §289 人物 / §290 对白 / §291 节奏 / §287 表达）
LAYERS = ["信息§288", "人物§289", "对白§290", "节奏§291", "表达§287"]

# 因果关联词（§290 砍）
CAUSAL = ["因为", "所以", "虽然", "但是", "之所以", "因此", "于是", "然而"]

# 作者旁白（§289 禁——替角色解释）
# 只抓「替角色解释情绪/状态」的旁白；排除画风句 "reads as CG"（§212 同名不同物）
AUTHOR_NARRATION = [r"\breads? as (someone|somebody|a winner|a person|a man|a woman)\b",
                    r"\bthe stillness reads as\b", r"\bthe silence reads as\b",
                    r"\bseems? to (be|know|have) (won|already|fooled|afraid)\b",
                    r"\bas if (he|she) (has|had|already) (won|known|fooled)\b"]

# 精细落点（§287 微表情当落点 = 不可靠）
FINE_LANDING = [r"shoulder (drops?|sags?|slumps?)\s+(an inch|slightly|a little)",
                r"(fingertip|finger) (trembl|quiver|shak)",
                r"pupil", r"corner of (his|her) mouth", r"throat moves"]

# 粗动作落点（§287 该用的）
GROSS_LANDING = [r"\b(shove|shoves|shoved|push|pushes|pushed|snatch|snatches|snatched)\b",
                 r"\b(stand|stands|stood|rise|rises|rose|turn|turns|turned|walk|walks|walked)\b",
                 r"\b(press|presses|pressed|slam|slams|slammed|withdraw|withdraws|withdrew)\b"]

# 双人同框的构图三件（§233）
TWOSHOT_POSITION = [r"relative position", r"\bleft\b.*\bright\b", r"\bright\b.*\bleft\b",
                    r"opposite sides", r"across the table", r"face to face", r"over[- ]the[- ]shoulder",
                    r"over (his|her) shoulder", r"foreground shoulder"]
GAZE_TARGET = [r"gaze", r"\blooks? (across|at|toward|up|down|into)\b", r"\beyes? (meet|on|fixed|aimed)\b",
               r"not toward the camera", r"not at the camera"]
FOCUS_ASSIGN = [r"\b(sharp|in focus)\b.*\b(soft|out of focus|blurred|blur)\b",
                r"\b(soft|out of focus|blurred|blur)\b.*\b(sharp|in focus)\b",
                r"foreground.*(soft|dark|blur)", r"mid-ground.*sharp", r"depth of field"]

# 信息层：第一秒写死答案（§288/§203 病根——观众没有未兑现预测对象）
SPOIL_ANSWER = [r"audience (already )?knows", r"the audience knows", r"viewer (already )?knows",
                r"the question is answered", r"we already know"]
# 底牌锚（观众比某角色多知一件事）
BOTTOM_CARD = [r"audience (sees|watches|can see|knows) .{0,80}(but|not yet|while|whereas)",
               r"knows (it|this|the mark|the seal) is (fake|forged|false)",
               r"though (he|she|nobody) (does not|doesn't|has not|hasn't)"]

# 节奏层钩子（§291 段末留未答问题）
HOOK = [r"unanswered", r"left hanging", r"still open", r"not yet (said|answered|known)",
        r"whether .{0,60}(is left|remains|still)", r"question .{0,40}(open|hanging|unanswered)"]


def has_any(patterns, text, flags=re.I):
    return [p for p in patterns if re.search(p, text, flags)]


def chinese_len(s):
    # 只数中文字符和常见标点，忽略 <d>[Chinese] 标签
    return len(re.findall(r"[\u4e00-\u9fff，。？！、；：]", s))


def check(path):
    if not os.path.isfile(path):
        return None, [("FATAL", "文件不存在: " + path)]
    raw = open(path, encoding="utf-8").read()
    lines = raw.split("\n")
    results = []  # (level, layer, msg)

    def add(level, layer, msg):
        results.append((level, layer, msg))

    # 头部对账凭证（§291：命中判据写进脚本头部注释当执行凭证）
    head = "\n".join(lines[:12])
    for lay in LAYERS:
        if lay.split("§")[0] not in head and lay not in head:
            add("YELLOW", lay, "头部 12 行未声明本层命中凭证（§291 要求写落点清单）")

    # 找 <d> 台词
    dias = re.findall(r"<d>\[Chinese\]\s*(.*?)\s*</d>", raw, re.S)
    # ---- 对白层 §290 ----
    for d in dias:
        n = chinese_len(d)
        if n > 10:
            add("RED", "对白§290", "台词>%d字（%d）：%s" % (10, n, d[:30]))
        c = has_any(CAUSAL, d)
        if c:
            add("RED", "对白§290", "含因果关联词 %s：%s" % (c, d[:30]))

    # ---- 人物层 §289 ----
    nar = has_any(AUTHOR_NARRATION, raw)
    if nar:
        add("RED", "人物§289", "疑似作者旁白（替角色解释）：%s" % nar)
    # 听者反应：有 A 说话，B 是否给可见反应（粗略：台词块后 120 字内有 look/hand/mouth/eyes）
    for m in re.finditer(r"<d>\[Chinese\].*?</d>", raw, re.S):
        after = raw[m.end(): m.end() + 180]
        if not has_any([r"\b(looks?|eyes?|hand|mouth|fingers?|jaw|chin|head)\b"], after):
            add("YELLOW", "人物§289", "台词后未见听者可见反应（木偶病病5）——需人眼确认")

    # ---- 信息层 §288 ----
    spo = has_any(SPOIL_ANSWER, raw)
    if spo:
        add("RED", "信息§288", "第一秒写死答案（观众无未兑现预测对象）：%s" % spo)
    if not has_any(BOTTOM_CARD, raw):
        add("YELLOW", "信息§288", "未见「观众比角色多知」底牌锚——查是否靠氛围撑")

    # ---- 节奏层 §291 ----
    if not has_any(HOOK, raw):
        add("YELLOW", "节奏§291", "未见段末未答钩子——查三拍卡「翻/钩子」是否填")
    nshots = len(re.findall(r"\[Shot\s*\d+\]", raw))
    if nshots < 3:
        add("YELLOW", "节奏§291", "镜头数 %d<3，查三拍立/悬/翻是否排布" % nshots)

    # ---- 表达层 §287 ----
    fine = has_any(FINE_LANDING, raw)
    if fine:
        add("RED", "表达§287", "落点用精细微动作（i2v 不可靠）：%s" % fine)
    if not has_any(GROSS_LANDING, raw):
        add("YELLOW", "表达§287", "未见粗动作落点（起身/推/抽/转身）——查是否全是静/微动作")
    # 双人同框三件（§233）：若脚本有两个 Subject 且写了交互动词，查构图三件
    two_subjects = "<Subject 2>" in raw and "<Subject 1>" in raw
    interact = has_any([r"\b(shove|push|press|snatch|hand|touch|grab)\b.{0,120}\b(hand|paper|seal|sheet|table)\b"], raw)
    if two_subjects and interact:
        miss = []
        if not has_any(TWOSHOT_POSITION, raw):
            miss.append("relative position/过肩")
        if not has_any(GAZE_TARGET, raw):
            miss.append("gaze target")
        if not has_any(FOCUS_ASSIGN, raw):
            miss.append("焦点分配")
        if miss:
            add("RED", "表达§287", "双人交互缺构图三件(§233)：%s ——N片同病（被单人构图引力拉回）" % "、".join(miss))

    return results, (dias, nshots, len(raw))


def selftest():
    cases = []
    # 反例：N 片同病（双人交互 + 无构图三件 + 台词含因果词 + 作者旁白 + 第一秒写死答案）
    bad = """<Subject 1> woman. <Subject 2> man.
    head: 对账 信息§288 人物§289 对白§290 节奏§291 表达§287
    summary: The audience knows he has been fooled. The stillness reads as someone who has already won.
    <d>[Chinese] 因为你不信，所以我把印按下去证明。</d>
    [Shot 1] she shoves the paper under his hand. He does not react.
    [Shot 2] she presses the seal.
    [Shot 3] close-up of her face."""
    p = os.path.join(os.path.dirname(__file__), "_selftest_对账_反例.txt")
    open(p, "w", encoding="utf-8").write(bad)
    r, _ = check(p)
    reds = [x for x in r if x[0] == "RED"]
    cases.append(("反例报红>=4", len(reds) >= 4, len(reds)))
    os.remove(p)

    # 正例：构图三件齐 + 台词短 + 无因果词 + 有钩子 + 粗落点
    good = """<Subject 1> woman. <Subject 2> man.
    head: 对账 信息§288 人物§289 对白§290 节奏§291 表达§287
    summary: The audience sees the nick but he does not, and the question is left hanging.
    <d>[Chinese] 这印是假的。</d>
    [Shot 1] Over-the-shoulder, foreground shoulder soft and dark, he is sharp in the mid-ground, across the table, he looks at her not toward the camera. He shoves the paper.
    [Shot 2] she presses the seal, close-up, the mark stays wet.
    [Shot 3] reverse over her shoulder, 50mm depth of field, he snatches his hand back, whether he changes his word is left unanswered."""
    p2 = os.path.join(os.path.dirname(__file__), "_selftest_对账_正例.txt")
    open(p2, "w", encoding="utf-8").write(good)
    r2, _ = check(p2)
    reds2 = [x for x in r2 if x[0] == "RED"]
    cases.append(("正例红=0", len(reds2) == 0, [(x[1], x[2]) for x in reds2]))
    os.remove(p2)

    for name, ok, detail in cases:
        print(("PASS " if ok else "FAIL ") + name + " :: " + str(detail))
    return all(x[1] for x in cases)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    if sys.argv[1] in ("selftest", "--selftest"):
        ok = selftest()
        print("SELFTEST " + ("PASS" if ok else "FAIL"))
        sys.exit(0 if ok else 1)
    path = sys.argv[1]
    results, meta = check(path)
    if results is None:
        print(results)
        sys.exit(2)
    print("=== 出片前对账机检 :: " + os.path.basename(path) + " ===")
    if meta:
        print("台词 %d 句 / 镜头 %d / 字符 %d" % (len(meta[0]), meta[1], meta[2]))
    red = [r for r in results if r[0] == "RED"]
    yel = [r for r in results if r[0] == "YELLOW"]
    for lv, lay, msg in results:
        print("[%s] %s | %s" % (lv, lay, msg))
    print("--- 汇总: 红 %d / 黄 %d ---" % (len(red), len(yel)))
    if red:
        print("禁出片：红>0（§291 铁律）")
        sys.exit(1)
    print("形式对账通过（绿≠戏成立，仍需人眼+用户裁决）")


if __name__ == "__main__":
    main()
