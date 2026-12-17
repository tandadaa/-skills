# -*- coding: utf-8 -*-
"""
人物灵魂与质感机检.py  —— 第 52 轮网学落地判据
=================================================
范围：剧本 / 脚本层的「反转质量 · 画面质感 · 群像各自算盘」。
输入：剧本层 markdown（factory 单集剧本体 / 场景描写 / 追看驱动卡旁附稿）。
极性：
  R1 反转提示词禁令  正向（命中即报，词表清空会漏）
  R2 反转须有前置伏笔 反向（必需字段，清空会误杀）
  V1 情绪形容词直述  正向（命中即报，词表清空会漏）
  G1 群像笼统反应    正向（命中即报，词表清空会漏）
纪律：SKIP ≠ PASS；无反转标记时 R1/R2 静默跳过；无动作行时 V1 打印 SKIP；
      无多人反应语境时 G1 跳过。不进默认内容 gate（role=ondemand）。
调用：python 人物灵魂与质感机检.py <文件...> [--selftest]
"""
import sys, os, re, io

# ---------- 词表（集中，便于退化测试） ----------
# R1：反转揭示处的"揭破提示词"（作者跳出来说"原来"）
REVEAL_TELL = ["原来", "没想到", "其实", "万万没想到", "谁料", "殊不知",
               "真相竟是", "说出来你可能不信", "居然", "竟然", "竟是"]
# R2：伏笔标记（反转前必须有一个）
FORESHADOW_MARK = [r"\[伏笔\]", r"\[埋\]", r"早有伏笔", r"前面那枚", r"埋下.*伏笔", r"伏笔[:：]"]
# 反转标记
REVERSE_MARK = [r"\[反转\]", r"反转镜[:：]\s*Shot", r"功能[:：]转折", r"^反转[:：]",
                r"【反转】", r"反转[:：]"]
# V1：情绪状态"-地"副词（直接定义感受）
EMO_ADV = ["悲伤地", "忧伤地", "愤怒地", "生气地", "紧张地", "恐惧地", "害怕地", "绝望地",
           "难过地", "痛苦地", "欣喜地", "高兴地", "开心地", "恼火地", "慌乱地", "无助地",
           "委屈地", "嫉妒地", "怯怯地", "茫然地"]
# V1：情绪状态形容词裸奔（不靠动作，直接定义）
EMO_ADJ = [r"充满了(忧伤|恐惧|压迫感|悲伤|愤怒|绝望|孤独|悲凉)",
           r"显得(很|十分|格外|有些|有点)(悲伤|愤怒|恐惧|忧伤|紧张|无助|落寞)",
           r"一脸(悲伤|茫然|恐惧|错愕|忧伤|凄凉)",
           r"眼中满是(恐惧|泪水|悲伤|绝望)",
           r"神情(忧伤|落寞|黯然|凄然|惶然)"]
# G1：群体笼统反应（统领词 + 反应动词）
GROUP_VB = ["愣", "惊", "呆", "望", "看", "沉默", "恐惧", "退缩", "退", "怔", "傻", "木", "僵", "慌"]
GROUP_LEAD = r"(都|全|人人|个个|所有人|大家|个个都|全都|全员|齐刷刷|不约而同|异口同声|无一例外)"
# 统领词后紧跟这些字 = 程度/状态副词（"全在/都是/都有/都不"），不是群体主语，跳过
DEGREE_AFTER = "在是有的部过不很更"
INDIV_MARK = r"(甲|乙|丙|丁|[A-Da-d]|有的|各自|分别|一个.{0,4}另一个|有人.{0,4}有人)"

RED, YELLOW = 0, 0
REPORT = []


def add_red(tag, msg):
    global RED; RED += 1; REPORT.append("【%s】🔴 %s" % (tag, msg))


def add_yellow(tag, msg):
    global YELLOW; YELLOW += 1; REPORT.append("【%s】🟡 %s" % (tag, msg))


def strip_dialogue_and_brackets(text):
    """去掉角色台词引号内容与【】场记标记，只留动作行可扫部分。"""
    t = text
    # 去成对引号台词（中文「」“”‘’）
    t = re.sub(r"[「『][^」』]*[」』]", "", t)
    t = re.sub(r"[\u201c\u201d][^\u201c\u201d]*[\u201c\u201d]", "", t)
    # 去【...】场记/机检标记（保留 [反转]/[伏笔] 由专门逻辑处理，这里仅去其它）
    return t


def has_reverse(text):
    return any(re.search(p, text, re.M) for p in REVERSE_MARK)


def has_foreshadow_before(text, first_rev_pos):
    head = text[:first_rev_pos]
    return any(re.search(p, head) for p in FORESHADOW_MARK)


def check_r1(text):
    """反转标记段内（标记行 + 后 2 行）出现揭破提示词 → 红。"""
    lines = text.splitlines()
    triggered = 0
    for i, ln in enumerate(lines):
        if any(re.search(p, ln) for p in REVERSE_MARK):
            window = "\n".join(lines[i:i + 3])  # 标记行 + 后两行（揭示区）
            for w in REVEAL_TELL:
                if w in window:
                    triggered += 1
                    add_red("R1", "反转揭示处出现揭破提示词「%s」——真反转靠伏笔回收与动作，不靠作者喊" % w)
                    break
    return triggered


def check_r2(text):
    """有反转标记但前文无伏笔标记 → 黄。"""
    if not has_reverse(text):
        return 0
    first = None
    for i, ln in enumerate(text.splitlines()):
        if any(re.search(p, ln) for p in REVERSE_MARK):
            first = i; break
    if first is None:
        return 0
    pos = 0
    for i, ln in enumerate(text.splitlines()):
        if i == first:
            break
        pos += len(ln) + 1
    if not has_foreshadow_before(text, pos):
        add_yellow("R2", "标了反转却无前置伏笔标记（[伏笔]/[埋]/早有伏笔）——天降反转，补伏笔")
        return 1
    return 0


def check_v1(text):
    """动作行出现情绪形容词直述 → 红。对白行（引号内）豁免。"""
    # 先剥离引号台词，避免角色台词被误伤
    scan = strip_dialogue_and_brackets(text)
    if not scan.strip():
        REPORT.append("【V1】⏭️ SKIP（无可扫动作行）")
        return 0
    hit = 0
    for w in EMO_ADV:
        if w in scan:
            hit += 1
            add_red("V1", "情绪副词直述「%s」——换成可见微动作（蹭鼻尖/捏瘪杯子/手指蜷起）" % w)
    for p in EMO_ADJ:
        m = re.search(p, scan)
        if m:
            hit += 1
            add_red("V1", "情绪形容词裸奔「%s」——删掉，用具体行为承载" % m.group(0))
    return hit


def check_g1(text):
    """多人场景群体笼统反应未拆 → 黄。已拆成各自不同反应（甲/乙/有的…有的）的不拦。
    统领词后紧跟程度/状态副词（全在/都是/都不…）视为非群体主语，跳过。"""
    hit = 0
    for m in re.finditer(GROUP_LEAD + r".{0,6}(" + "|".join(GROUP_VB) + r")", text):
        lead = m.group(1)
        pos = m.start(1) + len(lead)
        nxt = text[pos:pos + 1]
        if nxt in DEGREE_AFTER:  # "全在/都是/都有/都不" —— 程度/状态副词，不是群体主语
            continue
        ctx = m.group(0)
        after = text[m.end():m.end() + 40]
        if re.search(INDIV_MARK, after):  # 已拆成个体分化
            continue
        hit += 1
        add_yellow("G1", "群体笼统反应「%s…」未拆成各自不同反应（参考 h3-shot-detail R12 拆群像）" % ctx[:10])
    return hit


def run_on_text(text, label=""):
    global RED, YELLOW, REPORT
    RED, YELLOW, REPORT = 0, 0, []
    if label:
        print("=== %s ===" % label)
    check_r1(text); check_r2(text); check_v1(text); check_g1(text)
    for r in REPORT:
        print(r)
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (RED, YELLOW))
    return RED


def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        selftest()
        return
    files = [a for a in args if not a.startswith("--")]
    if not files:
        print("用法：python 人物灵魂与质感机检.py <剧本文件...> [--selftest]")
        print("RESULT_RED=0 RESULT_YELLOW=0")
        return
    tot_r = tot_y = 0
    for f in files:
        if not os.path.isfile(f):
            print("【P8】🔴 文件不存在：%s" % f); tot_r += 1; continue
        t = io.open(f, encoding="utf-8", errors="ignore").read()
        run_on_text(t, os.path.basename(f))
        tot_r += RED; tot_y += YELLOW
    print("\n=== 合计 ===")
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (tot_r, tot_y))
    sys.exit(1 if tot_r > 0 else 0)


# ---------------- 自检（双向反向：退化→还原） ----------------
GOOD = """【场景】审讯室，夜。
△ 林淑芬把那把豁口木勺在掌心转了转，筷子尖在碗沿敲了三下才放下。
[伏笔] 当年穷时一人一口分粥，她一直留着这把勺。
甲愣住，手里的杯子悬在半空没处放。
乙悄悄往后挪了半步，鞋跟抵住墙。
丙低头把手机亮度调暗。
[反转]
△ 她没说卖房的事，只把木勺推到他面前，指腹蹭过缺口。
"""

BAD_R1 = GOOD.replace("[反转]\n△ 她没说卖房的事",
                       "[反转]\n△ 原来她一直留着这把勺，其实真相是她怕自己先病倒。")

BAD_R2 = GOOD.replace("[伏笔] 当年穷时一人一口分粥，她一直留着这把勺。\n", "")

BAD_V1 = GOOD.replace("△ 林淑芬把那把豁口木勺在掌心转了转，筷子尖在碗沿敲了三下才放下。",
                      "△ 林淑芬悲伤地低下头，充满了忧伤。")

BAD_G1 = GOOD.replace("甲愣住，手里的杯子悬在半空没处放。\n乙悄悄往后挪了半步，鞋跟抵住墙。\n丙低头把手机亮度调暗。",
                      "所有人都愣住了，齐刷刷看向门口。")


def nred(text):
    global RED, YELLOW, REPORT
    RED, YELLOW, REPORT = 0, 0, []
    check_r1(text); check_r2(text); check_v1(text); check_g1(text)
    return RED


def nyellow(text):
    global RED, YELLOW, REPORT
    RED, YELLOW, REPORT = 0, 0, []
    check_r1(text); check_r2(text); check_v1(text); check_g1(text)
    return YELLOW


def check(name, cond, info=""):
    print(("✅" if cond else "❌") + " " + name + ("  " + info if info else ""))


def selftest():
    global GROUP_LEAD
    print("=== 人物灵魂与质感机检 --selftest（双向反向验证）===")
    # 基线：好稿 0 红 0 黄
    r0, y0 = nred(GOOD), nyellow(GOOD)
    check("基线 GOOD 0 红 0 黄", r0 == 0 and y0 == 0, "红%d 黄%d" % (r0, y0))

    # R1 正向：注入揭破提示词 → 必红；还原 → 抓回
    rr = nred(BAD_R1)
    check("R1 正向·注入提示词 → 报红", rr >= 1, "红 %d" % rr)
    # 还原：从 BAD_R1 去掉提示词回到 GOOD 形态
    restored = BAD_R1.replace("原来她一直留着这把勺，其实真相是她怕自己先病倒。",
                              "她一直留着这把勺。")
    check("R1 正向·还原 → 抓回 0 红", nred(restored) == 0, "红 %d" % nred(restored))

    # R1 反向：词表清空 → 漏报（退化）；还原 → 复原
    saved = list(REVEAL_TELL); REVEAL_TELL[:] = []
    check("R1 反向·词表清空 → 漏报", nred(BAD_R1) == 0, "红 %d（应 0=漏报）" % nred(BAD_R1))
    REVEAL_TELL[:] = saved
    check("R1 反向·还原 → 报红复原", nred(BAD_R1) >= 1, "红 %d" % nred(BAD_R1))

    # R2 反向：移除伏笔 → 黄；还原 → 抓回
    yy = nyellow(BAD_R2)
    check("R2 反向·移除伏笔 → 报黄", yy >= 1, "黄 %d" % yy)
    check("R2 反向·还原（GOOD 有伏笔）→ 0 黄", nyellow(GOOD) == 0, "黄 %d" % nyellow(GOOD))

    # V1 正向：注入情绪形容词 → 红；还原 → 抓回
    vv = nred(BAD_V1)
    check("V1 正向·注入情绪直述 → 报红", vv >= 1, "红 %d" % vv)
    check("V1 正向·还原（GOOD 无情绪词）→ 0 红", nred(GOOD) == 0, "红 %d" % nred(GOOD))

    # V1 反向：词表清空 → 漏报；还原 → 复原
    sv_adv, sv_adj = list(EMO_ADV), list(EMO_ADJ)
    EMO_ADV[:] = []; EMO_ADJ[:] = []
    check("V1 反向·词表清空 → 漏报", nred(BAD_V1) == 0, "红 %d（应 0=漏报）" % nred(BAD_V1))
    EMO_ADV[:] = sv_adv; EMO_ADJ[:] = sv_adj
    check("V1 反向·还原 → 报红复原", nred(BAD_V1) >= 1, "红 %d" % nred(BAD_V1))

    # V1 不误伤对白：台词里说"我很悲伤"应豁免
    dlg = GOOD + "\n林淑芬：「我其实很悲伤，但我不能说。」\n"
    check("V1 对白豁免（台词里的情绪词不报）", nred(dlg) == 0, "红 %d" % nred(dlg))

    # G1 正向：注入群体笼统反应 → 黄；还原 → 抓回
    gg = nyellow(BAD_G1)
    check("G1 正向·注入群体笼统 → 报黄", gg >= 1, "黄 %d" % gg)
    check("G1 正向·还原（GOOD 已拆各自）→ 0 黄", nyellow(GOOD) == 0, "黄 %d" % nyellow(GOOD))

    # G1 反向：统领词清空 → 漏报；还原 → 复原
    saved_g = GROUP_LEAD
    GROUP_LEAD = r"(XX都XX|YY全YY)"
    check("G1 反向·统领词清空 → 漏报", nyellow(BAD_G1) == 0, "黄 %d（应 0=漏报）" % nyellow(BAD_G1))
    GROUP_LEAD = saved_g
    check("G1 反向·还原 → 报黄复原", nyellow(BAD_G1) >= 1, "黄 %d" % nyellow(BAD_G1))

    print("\n自检完成。RESULT_RED=%d RESULT_YELLOW=%d" % (RED, YELLOW))


if __name__ == "__main__":
    main()
