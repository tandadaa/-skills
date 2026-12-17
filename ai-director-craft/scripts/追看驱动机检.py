#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
追看驱动机检.py —— 期待链 / 信息差 / 钩子未完成 / 场景战术（第 51 轮网学）
=========================================================================
【为什么有它】
  库里四层判据（粒度 G / 手艺 X / 行级 X / 工序 Y）全在查「稿子本身」，
  只有一条人眼自问在查「观众为什么继续看」：总闸的「受众此刻在预测什么」。
  `翻车实证库.md` 第 1985 行挂着原话：
    「机检只查形式（体量/气口/动作密度/钩子等级），
      **没有任何一条查「受众此刻在预测什么」**」。
  → 本脚本把这句话做成可验收字段（P7），并补齐上游的追看链与场景战术格。

【它查什么（八条，每条只管自己一维）】
  P1  【大期待】存在且落集 ≤ 2          —— 反向·必需字段（缺→报）
  P2  【小期待】阶段任务 ≥ 2             —— 反向·必需字段
  P3  每阶段【信息差】三主体齐全         —— 反向·必需字段
  P4  连续 ≥3 阶段同一信息差组合         —— 正向·坏词命中（套路化）
  P5  【钩子】命中闭合词＝高潮没切开      —— 正向·坏词命中
  P6  【计划】每场标直接/间接；连续 ≥3 场间接 —— 反向＋正向（观众一直猜谜）
  P7  每阶段【观众问题】且含预测类词      —— 反向·好词表（找不到好产物→报）
  P8  0 有效输入（解析不到阶段块）        —— fail-closed，禁止判通过

【判据极性（做退化测试别用反了，§第49轮教训）】
  正向（P4/P5）「命中坏词→报」：词表清空 → **漏报**。
  反向·好词表（P7）「找不到好产物→报」：好词表清空 → **误杀**；万能匹配才漏报。
  反向·必需字段（P1/P2/P3/P6）：要求集合清空 → **漏报**。
  → --selftest 的 D1–D6 对三种形态各做「退化 → 还原」双向验证，
    基线样本必须真全绿，否则整套自检是假绿（第 49 轮踩过）。

【输入边界】
  吃**追看驱动卡**（设计卡），不吃剧本正文、不吃模板/规范文档。
  范围外输入明确打印 SKIP（不是静默放过）；若所有输入都被 SKIP → 报红。
  字段权威：ai-director-craft/references/追看驱动卡模板.md

【用法】
  python 追看驱动机检.py <卡.md...> [--json]
  python 追看驱动机检.py --selftest
  退出码：0=无红；1=有红；2=用法/输入错误

【接入】
  按需门禁：流水线.py <稿> --expect <卡>  →  step_ondemand_gates
  不塞进默认内容 gate：存量真稿没有这些字段，硬塞会把回归集全打红。

【作者留话】
  机检只逼你把设计写出来：P7 绿 = 「写出了一个预测问题」，
  不等于「观众真会这么预测」。后者要拉片 / 成片数据验。
"""

import io
import os
import re
import sys
import json

# ── 词表（模块级，--selftest 会临时退化再还原，验证极性）──────────────
# 正向：命中即报（钩子被写成了「已办完」）
CLOSED_WORDS = ["终于", "圆满", "真相大白", "尘埃落定", "从此", "一切都结束了",
                "解决了", "松了口气", "大团圆", "如愿以偿", "水落石出", "大获全胜"]
# 反向·好词表：找不到即报（观众问题必须是个真的预测）
PREDICT_WORDS = ["什么时候", "何时", "会不会", "是不是", "是谁", "谁能", "能不能",
                 "多久", "究竟", "到底", "要不要", "为何", "怎么", "第几集",
                 "该不该", "哪一步", "多久以后"]
# 反向·必需字段：每阶段必须有
REQUIRED_FIELDS = ["small", "q", "gap", "hook"]

RE_STAGE = re.compile(r"^\s*##\s*阶段\s*([^\s·]+)")
RE_BIG = re.compile(r"【\s*大期待\s*】\s*(.+)")
RE_BIG_EP = re.compile(r"第\s*([0-9一二三四五六七八九十]+)\s*集")
RE_SMALL = re.compile(r"【\s*小期待\s*】\s*(.+)")
RE_Q = re.compile(r"【\s*观众问题\s*】\s*(.+)")
RE_GAP = re.compile(r"【\s*信息差\s*】\s*(.+)")
RE_HOOK = re.compile(r"【\s*钩子\s*】\s*(.+)")
RE_PLAN = re.compile(r"【\s*计划\s*】\s*(直接|间接)")
RE_KNOW = re.compile(r"(观众|主角|配角)\s*[=：]\s*(不知|知)")
RE_CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
             "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}

DOC_MARKERS = ("模板", "规范", "手册", "说明", "索引", "总纲", "规则", "README", "readme")


def ep_to_int(s):
    if s.isdigit():
        return int(s)
    return RE_CN_NUM.get(s, 99)


def read_lines(path):
    raw = io.open(path, encoding="utf-8", errors="replace").read()
    return raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def is_out_of_scope(path, lines):
    """范围判定（不是质量判定）：模板/说明文档不当设计卡扫。"""
    base = os.path.basename(path)
    if any(m in base for m in DOC_MARKERS):
        return True
    head = [l.strip() for l in lines[:20] if l.strip()]
    md_hits = sum(1 for l in head
                  if l.startswith("#") or l.startswith(">") or l.startswith("|")
                  or l.startswith("- ") or l.startswith("```"))
    return md_hits >= 8


def parse_card(lines):
    """把设计卡切成 meta + 阶段块列表。

    阶段块以 `## 阶段 NN` 起头；大期待在第一个阶段块之前（头部）也算。
    计划行按全文出现顺序收集（跨阶段连续才算「连续场」，符合语义）。
    """
    meta = {"big": None, "big_ep": None, "plans": [], "stages": []}
    cur = None

    def new_stage(label):
        return {"label": label, "small": None, "q": None, "gap": None,
                "hook": None, "gap_tuple": None, "plan_seen": []}

    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        m = RE_STAGE.match(s)
        if m:
            if cur:
                meta["stages"].append(cur)
            cur = new_stage(m.group(1))
            continue
        mb = RE_BIG.search(s)
        if mb:
            meta["big"] = mb.group(1).strip()
            me = RE_BIG_EP.search(meta["big"])
            meta["big_ep"] = ep_to_int(me.group(1)) if me else None
        mp = RE_PLAN.search(s)
        if mp:
            meta["plans"].append(mp.group(1))
            if cur:
                cur["plan_seen"].append(mp.group(1))
        if cur is None:
            continue
        ms = RE_SMALL.search(s)
        if ms:
            cur["small"] = ms.group(1).strip()
        mq = RE_Q.search(s)
        if mq:
            cur["q"] = mq.group(1).strip()
        mg = RE_GAP.search(s)
        if mg:
            cur["gap"] = mg.group(1).strip()
            d = {k: v for k, v in RE_KNOW.findall(mg.group(1))}
            cur["gap_tuple"] = (d.get("观众"), d.get("主角"), d.get("配角"))
        mh = RE_HOOK.search(s)
        if mh:
            cur["hook"] = mh.group(1).strip()

    if cur:
        meta["stages"].append(cur)
    return meta


def longest_run(seq, value):
    best = run = 0
    for x in seq:
        run = run + 1 if x == value else 0
        best = max(best, run)
    return best


def check_card(meta):
    """对一张卡跑 P1–P8。返回 (reds, facts)。"""
    reds = []
    stages = meta["stages"]
    facts = {"stages": len(stages), "plans": len(meta["plans"]),
             "big_ep": meta["big_ep"]}

    # ── P8 fail-closed：0 有效输入禁止判通过 ─────────────────
    if not stages:
        reds.append("[P8] 解析不到任何 `## 阶段` 块 —— **0 有效输入，禁止判『通过』**。"
                    "本脚本吃的是追看驱动卡（设计卡），不是剧本正文；"
                    "字段见 references/追看驱动卡模板.md")
        return reds, facts

    # ── P1 大期待（卡级必需字段；不受阶段要求表退化影响）─────
    if not meta["big"]:
        reds.append("[P1] 缺 `【大期待】` —— 主角全剧终极目标没写出来，"
                    "后面所有钩子都是无本之木（红果 06 期：先立期待，再设悬念，最后才是钩子）")
    elif meta["big_ep"] is None:
        reds.append("[P1] `【大期待】` 没写落在第几集 —— 无法验收「最晚第二集直白展现」")
    elif meta["big_ep"] > 2:
        reds.append("[P1] 大期待落在第 %d 集（> 2）—— 不要藏、不要绕、不要让观众猜；"
                    "最晚第二集必须直白展现" % meta["big_ep"])

    # ── P2 小期待阶段链 ────────────────────────────────────
    smalls = [s for s in stages if s["small"]]
    facts["smalls"] = len(smalls)
    if "small" in REQUIRED_FIELDS and len(smalls) < 2:
        reds.append("[P2] 只有 %d 个 `【小期待】`（要求 ≥2）—— 大目标没拆成阶段任务，"
                    "观众没有「离胜利又近一步」的可验收增量" % len(smalls))

    # ── P3 信息差三主体 + P7 观众问题（逐阶段）────────────
    gap_missing, q_missing, q_flat, hook_missing = [], [], [], []
    for i, s in enumerate(stages, 1):
        lab = s["label"]
        t = s["gap_tuple"]
        if "gap" in REQUIRED_FIELDS and (not s["gap"] or not t or any(v is None for v in t)):
            gap_missing.append(lab)
        if "q" in REQUIRED_FIELDS:
            if not s["q"]:
                q_missing.append(lab)
            elif not any(w in s["q"] for w in PREDICT_WORDS):
                q_flat.append(lab)
        if "hook" in REQUIRED_FIELDS and not s["hook"]:
            hook_missing.append(lab)

    if gap_missing:
        reds.append("[P3] %d 个阶段 `【信息差】` 没写全三主体（观众/主角/配角 = 知|不知）：%s"
                    % (len(gap_missing), ", ".join(gap_missing[:4])))
    facts["gap_missing"] = len(gap_missing)

    if hook_missing:
        reds.append("[P5] %d 个阶段缺 `【钩子】` —— 每集结尾没有推力（红果 06 期）"
                    % len(hook_missing))

    if q_missing:
        reds.append("[P7] %d 个阶段缺 `【观众问题】` —— 答不出「受众此刻在预测什么」，"
                    "这一阶段没有可追的东西（补翻车实证库挂账）" % len(q_missing))
    if q_flat:
        reds.append("[P7] %d 个阶段的 `【观众问题】` 不是预测问题（缺 什么时候/会不会/是谁/能不能…）：%s "
                    "—— 写成了陈述或形容，观众无从预测"
                    % (len(q_flat), ", ".join(q_flat[:4])))
    facts["q_missing"] = len(q_missing)
    facts["q_flat"] = len(q_flat)

    # ── P4 信息差组合机械轮换（正向·连续重复）──────────────
    tuples = [s["gap_tuple"] for s in stages]
    best = 0
    if any(t is not None for t in tuples):
        run = 0
        last = None
        for t in tuples:
            if t is not None and all(v is not None for v in t) and t == last:
                run += 1
            else:
                run = 1 if (t is not None and all(v is not None for v in t)) else 0
            last = t
            best = max(best, run)
    facts["max_gap_repeat"] = best
    if best >= 3:
        reds.append("[P4] 连续 %d 个阶段用同一信息差组合 —— 观众摸出套路，悬念失效；"
                    "按三元四模型（A 解谜 / B 身份觉醒 / C 降维 / D 期待打脸）机械轮换" % best)

    # ── P5 钩子闭合词（正向·坏词命中）──────────────────────
    closed = []
    for s in stages:
        if s["hook"] and any(w in s["hook"] for w in CLOSED_WORDS):
            closed.append(s["label"])
    if closed:
        reds.append("[P5] %d 个阶段 `【钩子】` 把事办完了（命中闭合词：%s）—— "
                    "把高潮「切开」，一半留到下一集；让观众处在『即将得到但还没得到』"
                    % (len(closed), ", ".join(closed[:4])))
    facts["closed_hooks"] = len(closed)

    # ── P6 场景战术：直接/间接（反向＋正向）────────────────
    plans = meta["plans"]
    facts["indirect"] = plans.count("间接")
    if not plans:
        reds.append("[P6] 全卡没有一条 `【计划】直接|间接` —— 场景战术格全空："
                    "库里四层判据都查「谁要什么／谁在挡」，没人查「他用什么计划去拿」")
    else:
        streak = longest_run(plans, "间接")
        facts["max_indirect_streak"] = streak
        if streak >= 3:
            reds.append("[P6] 连续 %d 场都用「间接计划」（潜台词）—— 观众一直在猜谜。"
                        "直接计划是短剧默认值；间接只用于人物说不出口且场内/下一场必揭破"
                        % streak)

    return reds, facts


GOOD_CARD = """# 《墨未干》· 追看驱动卡

【大期待】第1集｜沈砚要在三日内自证经卷印泥未干、洗清死罪

## 阶段 01 · EP01–03
【小期待】拿到复验权，让第三方接手验纸
【观众问题】观众此刻在预测什么：她会不会在复验前被裴恕换掉工具
【信息差】观众=知 | 主角=不知 | 配角=知
【钩子】崔九拈起那点胶，抬眼，话没说完
【场 1-1】【计划】直接
【场 1-2】【计划】直接
【场 1-3】【计划】间接（揭破点：段07 当场认输却立刻换罪名）

## 阶段 02 · EP04–08
【小期待】追出印泥来源，把疑点引到内府
【观众问题】观众此刻在预测什么：到底是谁把未干的印泥带进验物房
【信息差】观众=不知 | 主角=知 | 配角=不知
【钩子】名册翻到最后一页，指尖停住，镜头切黑
【场 2-1】【计划】直接
【场 2-2】【计划】直接
【场 2-3】【计划】直接

## 阶段 03 · EP09–15
【小期待】当众复验，逼嫡母认下封棺令
【观众问题】观众此刻在预测什么：她能不能在殿上让第三方自己说出层序
【信息差】观众=知 | 主角=知 | 配角=不知
【钩子】封蜡被挑破一角，里面那张纸还没抽出
【场 3-1】【计划】直接
【场 3-2】【计划】间接（揭破点：本场末亮牌）
【场 3-3】【计划】直接
"""


def run_text(text):
    meta = parse_card(text.split("\n"))
    return check_card(meta)


def selftest():
    """双向反向验证：灵敏度 + 特异性 + 两种极性的退化/还原。"""
    print("═" * 78)
    print("追看驱动机检 · 自检（合成已知答案样本 + 双向反向退化）")
    print("═" * 78)
    ok = 0
    total = 0

    def check(name, cond, detail=""):
        nonlocal ok, total
        total += 1
        ok += 1 if cond else 0
        print("  %s %-52s %s" % ("PASS" if cond else "FAIL", name[:52], detail))

    def nred(text):
        r, _f = run_text(text)
        return len(r)

    # ── 基线必须真全绿（假绿防线）──
    base = nred(GOOD_CARD)
    check("基线合规卡 → 0 红", base == 0, "实得 %d" % base)

    # ── 灵敏度：每条判据各造一个只触发它自己的坏样本 ──
    cases = [
        ("P1 缺大期待", GOOD_CARD.replace(
            "【大期待】第1集｜沈砚要在三日内自证经卷印泥未干、洗清死罪", ""), 1, "[P1]"),
        ("P1 大期待落到第4集", GOOD_CARD.replace("【大期待】第1集｜", "【大期待】第4集｜"), 1, "[P1]"),
        ("P2 小期待只剩1个", GOOD_CARD.replace(
            "【小期待】追出印泥来源，把疑点引到内府", "").replace(
            "【小期待】当众复验，逼嫡母认下封棺令", ""), 1, "[P2]"),
        ("P3 信息差缺一主体", GOOD_CARD.replace(
            "【信息差】观众=知 | 主角=不知 | 配角=知", "【信息差】观众=知 | 主角=不知"), 1, "[P3]"),
        ("P5 钩子写成了闭合", GOOD_CARD.replace(
            "【钩子】崔九拈起那点胶，抬眼，话没说完", "【钩子】真相大白，尘埃落定，众人松了口气"), 1, "[P5]"),
        ("P7 观众问题写成陈述", GOOD_CARD.replace(
            "【观众问题】观众此刻在预测什么：她会不会在复验前被裴恕换掉工具",
            "【观众问题】气氛很紧张"), 1, "[P7]"),
        ("P8 0 有效输入", "# 这不是卡\n随便写两行\n没有阶段块", 1, "[P8]"),
    ]
    for name, body, exp, tag in cases:
        r, _ = run_text(body)
        check(name, len(r) == exp and any(x.startswith(tag) for x in r),
              "期望 %d 实得 %d" % (exp, len(r)))

    # P4：三阶段同组合（改 2、3 的知情值成与 1 相同）
    p4 = GOOD_CARD.replace("【信息差】观众=不知 | 主角=知 | 配角=不知",
                           "【信息差】观众=知 | 主角=不知 | 配角=知")
    p4 = p4.replace("【信息差】观众=知 | 主角=知 | 配角=不知",
                    "【信息差】观众=知 | 主角=不知 | 配角=知")
    r, _ = run_text(p4)
    check("P4 连续3阶段同信息差组合", len(r) == 1 and r[0].startswith("[P4]"),
          "实得 %d" % len(r))

    # P6：连续 3 场间接（把 2-1/2-2/2-3 都改间接）
    p6 = GOOD_CARD.replace("【场 2-1】【计划】直接", "【场 2-1】【计划】间接")
    p6 = p6.replace("【场 2-2】【计划】直接", "【场 2-2】【计划】间接")
    p6 = p6.replace("【场 2-3】【计划】直接", "【场 2-3】【计划】间接")
    r, _ = run_text(p6)
    check("P6 连续3场间接计划", len(r) == 1 and r[0].startswith("[P6]"),
          "实得 %d" % len(r))

    # P6 空计划
    p6b = re.sub(r"【场 [^\n]*】【计划】(?:直接|间接)[^\n]*", "", GOOD_CARD)
    r, _ = run_text(p6b)
    check("P6 全卡无计划标注", any(x.startswith("[P6]") for x in r), "实得 %d" % len(r))

    # ── 双向反向验证（D1–D6）：三种极性形态各退化再还原 ──
    global CLOSED_WORDS, PREDICT_WORDS, REQUIRED_FIELDS
    bad_hook = GOOD_CARD.replace(
        "【钩子】崔九拈起那点胶，抬眼，话没说完", "【钩子】真相大白，尘埃落定")
    no_q = GOOD_CARD.replace(
        "【观众问题】观众此刻在预测什么：她会不会在复验前被裴恕换掉工具", "")
    flat_q = GOOD_CARD.replace(
        "【观众问题】观众此刻在预测什么：她会不会在复验前被裴恕换掉工具",
        "【观众问题】气氛很紧张")

    print("  ── 极性退化 / 还原 ──")
    # D1 正向坏词表清空 → 必须漏报
    saved_closed = list(CLOSED_WORDS)
    CLOSED_WORDS.clear()
    d1 = nred(bad_hook)
    check("D1 正向·闭合词表清空 → 漏报", d1 == 0, "红 %d→%d" % (1, d1))
    CLOSED_WORDS.extend(saved_closed)
    d2 = nred(bad_hook)
    check("D2 正向·还原 → 抓回", d2 == 1, "红 %d" % d2)

    # D3 反向好词表清空 → 必须误杀（好卡也被打红）
    saved_pred = list(PREDICT_WORDS)
    PREDICT_WORDS.clear()
    d3 = nred(GOOD_CARD)
    check("D3 反向·预测好词表清空 → 误杀", d3 >= 1, "红 0→%d" % d3)
    PREDICT_WORDS.extend(saved_pred)
    d4 = nred(GOOD_CARD)
    check("D4 反向·还原 → 好卡回绿", d4 == 0, "红 %d" % d4)

    # D5 反向·必需字段清空 → 缺字段样本漏报（用「整条缺观众问题」样本，
    #     它只走必需字段支路；3→2 个小期待不触发 P2，别拿它当样本）
    saved_req = list(REQUIRED_FIELDS)
    REQUIRED_FIELDS.clear()
    d5 = nred(no_q)
    check("D5 反向·必需字段清空 → 漏报", d5 == 0, "红 %d→%d" % (1, d5))
    REQUIRED_FIELDS.extend(saved_req)
    d6 = nred(no_q)
    check("D6 反向·还原 → 抓回", d6 == 1, "红 %d" % d6)

    # D7/D8 反向·好词表的另一半：万能匹配 → 漏报；还原 → 抓回。
    # 用「字段在、内容不是预测」样本，隔离掉必需字段支路，测的才真是好词表。
    saved_pred2 = list(PREDICT_WORDS)
    PREDICT_WORDS[:] = [""]
    d7 = nred(flat_q)
    check("D7 反向·好词表万能匹配 → 漏报", d7 == 0, "红 %d→%d" % (1, d7))
    PREDICT_WORDS[:] = saved_pred2
    d8 = nred(flat_q)
    check("D8 反向·还原 → 抓回", d8 == 1, "红 %d" % d8)

    print("─" * 78)
    print("自检 %d/%d 通过" % (ok, total))
    print("RESULT_SELFTEST=%s" % ("PASS" if ok == total else "FAIL"))
    print("RESULT_RED=%d RESULT_YELLOW=0" % (total - ok))
    return 0 if ok == total else 1


def main():
    argv = sys.argv[1:]
    if "--selftest" in argv:
        return selftest()
    files = [a for a in argv if not a.startswith("--")]
    if not files:
        print(__doc__)
        return 2

    all_red, report = 0, []
    effective = 0
    for path in files:
        if not os.path.isfile(path):
            print("× 找不到：%s" % path)
            all_red += 1
            report.append({"file": path, "reds": ["[P8] 输入路径不存在（fail-closed）"]})
            continue
        lines = read_lines(path)
        if is_out_of_scope(path, lines):
            print("⏭ 跳过（非设计卡 · 模板/规范/说明类）：%s" % path)
            report.append({"file": path, "skipped": True, "reds": []})
            continue
        effective += 1
        meta = parse_card(lines)
        reds, facts = check_card(meta)
        all_red += len(reds)
        report.append({"file": path, "reds": reds, "facts": facts})

    # 0 有效输入：明确判红，不拿 SKIP 当 PASS
    if effective == 0:
        all_red += 1
        report.append({"file": "(全局)", "reds": [
            "[P8] 0 有效输入（全部被跳过或路径不存在）—— 禁止判『通过』；"
            "SKIP ≠ PASS"]})

    if "--json" in argv:
        report.append({"result_red": all_red, "result_yellow": 0,
                       "effective_inputs": effective})
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        return 1 if all_red else 0

    print("═" * 90)
    print("追看驱动机检 · 期待链 / 信息差 / 钩子未完成 / 场景战术（第 51 轮）")
    print("═" * 90)
    for r in report:
        print("─" * 90)
        print(r["file"] + ("  [SKIP]" if r.get("skipped") else ""))
        f = r.get("facts")
        if f:
            print("  阶段 %s｜计划标注 %s｜大期待落集 %s｜信息差最长连重复 %s｜最长连续间接 %s"
                  % (f.get("stages"), f.get("plans"), f.get("big_ep"),
                     f.get("max_gap_repeat"), f.get("max_indirect_streak", 0)))
        for x in r.get("reds", []):
            print("  ✗ %s" % x)
        if not r.get("reds") and not r.get("skipped"):
            print("  ✓ 通过（只代表设计写出来了，不代表观众真会照此预测）")
    print("─" * 90)
    print("有效输入 %d｜红灯 %d ／ 黄灯 0" % (effective, all_red))
    print("RESULT_RED=%d RESULT_YELLOW=0" % all_red)
    return 1 if all_red else 0


if __name__ == "__main__":
    sys.exit(main())
