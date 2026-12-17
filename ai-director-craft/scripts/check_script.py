#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_script.py — 剧本体检自动扫描器 v3

用途：交付前自动扫描剧本硬伤，配合《剧本体检表》六关人工复核。
规则（治「只有型没内容 / 不精彩 / AI 感重」）：
  A. 情绪词裸奔 —— 出现情绪词但**同句无任何物理动作** → 红
  B. 结果动词裸奔 —— 「跑了/走了/冲过去/看着他」等结果动词无过程展开 → 黄
  C. 动作过程不足 —— 动作句可见动作 < 2 个 → 黄
  D. 丰富度不足 —— 动作已够（≥2 动词）但零微表情·零肢体微动作·零环境互动（平铺）→ 黄
  E. AI 套路细节 —— 出现"指节发白/喉结滚/下颌绷紧/肩膀垮"等 generic tell → 黄（禁用，换人性化行为）

v1 保留规则：
  1. 占位符残留（TODO/待补/XXX/【】空）
  2. AI 味平均化词（站定/凝视/齐声/同时/一起/纷纷/众人）
  3. 因果倒置风险词（扶/拉起/搀扶 —— 检查前文是否有"倒/躺/跪"）
  4. 断头隐患（埋了"伏笔/预示/暗藏"但全文无"回收/兑现"）
  5. 情绪副词（升级为规则 A）

用法：
  python3 check_script.py <剧本文件> [-v]
  python3 check_script.py 规则降临_H3六段式.txt

输出：红=硬伤必改 / 黄=疑似需人工确认 / 绿=通过
退出码：有红则返回 1，否则 0
"""

import sys
import re
import os

RED = "\033[91m"
YEL = "\033[93m"
GRN = "\033[92m"
DIM = "\033[2m"
RST = "\033[0m"

# ── 占位符 ──
PLACEHOLDER = ["TODO", "待补", "待填", "XXXX", "……(略)", "（略）", "【】", "???"]

# ── AI 味平均化词 ──
AI_FLAT = ["站定", "凝视", "齐声", "同时", "一起", "纷纷", "众人", "所有人", "大家一起"]
# 平均化词的"豁免上下文"（命中则不算平均化，避免误报空间/连词用法）
AI_FLAT_EXEMPT = {
    "一起": ["在一起", "叠在一起", "落在一起", "贴在一起", "连在一起", "挤在一起",
             "到一起", "到一起", "在一起", "加在一起", "混在一起"],
    "同时": ["同一时间", "同时发生"],
}

# ── 因果倒置：动作需要前置状态 ──
# 2026-10-14 校准：「扶」的前置状态 = **可见的需求状态**，不止"倒"——
# 老人拄拐/站不稳/跛行/受伤同样是合法前置（「扶需先倒」是丧尸片铁律的特例，
# 通则应为"搭手必须有可见的需求依据"，否则一切搀扶老人的日常戏全误报）。
CAUSAL = {
    "扶": ["倒", "躺", "跪", "跌", "倒在地上", "倒下", "站不稳", "拄", "跛", "受伤"],
    "拉起": ["倒", "躺", "坐在地上", "跌"],
    "搀扶": ["倒", "躺", "站不稳", "跛", "受伤"],
    "递": ["伸手", "空手", "手上"],
}

# 因果倒置豁免上下文（同 AI_FLAT_EXEMPT 机制）：
# 「扶手」是车内固定装置，不是"扶人"——公交/地铁场景否则全误报。
# 「递话筒」是"传递话头"的固定口语，不是"递东西"——戏剧/审讯场景全误报
#（实测 2026-10-21《失踪者》SEG01 台词清单「为 SEG02 她的提问递话筒」被误报红灯）。
CAUSAL_EXEMPT = {
    "扶": ["扶手"],
    "递": ["递话筒", "递话", "递给", "递上", "递出", "递过", "传递"],
}

# ── 情绪词（心理层，拍不出来）──
EMO_WORDS = ["紧张", "害怕", "恐惧", "悲伤", "愤怒", "生气", "无奈", "焦急",
             "惊恐", "开心", "高兴", "难过", "犹豫", "纠结", "害怕地", "紧张地",
             "悲伤地", "愤怒地", "无奈地", "默默地", "静静地", "焦急地", "惊恐地"]

# ── 物理动作库（用于判定「有内容」）──
# 含「人性化」常用动词（攥/勒/摩挲/理/托/搁…），避免把好描写误判为"动作偏薄"
PHYS_VERBS = ["扣", "抓", "握", "捏", "抬", "低", "转", "退", "迈", "跑", "走",
              "蹲", "站", "坐", "爬", "缩", "撞", "扯", "推", "拉", "扑", "抖",
              "咽", "咬", "眨", "盯", "看", "伸", "缩", "背", "贴", "捂", "挥",
              "蹭", "挪", "摔", "跪", "趴", "仰", "倾", "侧", "回", "点", "摇",
              "攥", "勒", "陷", "托", "搁", "捋", "掖", "挽", "拢", "掐", "抠",
              "抚", "理", "划", "戳", "按", "展", "折", "拧", "摩挲", "对齐"]
# 生理细节词（也算"可见内容"）
PHYS_DETAIL = ["指节", "呼吸", "口水", "下巴", "额头", "汗",
               "手抖", "发抖", "僵", "抽", "颤", "青筋", "牙关"]

# ── 英文词根（2026-11-05 补）──
# 病根：本脚本原为中文剧本设计，PHYS_VERBS / FACIAL_MICRO 全是中文词。
# 跑英文 H3 投喂稿时 count_phys 几乎恒为 0：规则 A 从不触发，规则 C 只在
# 「台词里带中文动词」的行半触发，于是把一镜四个动作数成 1 个，报假黄
#（实测 Shot 3 有 rises/lifts/turns/breaks/slumps）。补英文词根后按词根计数。
PHYS_EN = re.compile(
    r"\b(?:ris(?:e|es|ing)|rose|stand(?:s|ing)?|stood|sit(?:s|ting)?|sat|"
    r"crouch(?:es|ing)?|squat(?:s|ting)?|kneel(?:s|ing)?|knelt|"
    r"drop(?:s|ped)?|fall(?:s|ing)?|fell|lean(?:s|ed|ing)?|"
    r"step(?:s|ped)?|walk(?:s|ed|ing)?|retreat(?:s|ed)?|spin(?:s|ning)?|spun|"
    r"lift(?:s|ed)?|rais(?:e|es|ed)|hold(?:s|ing)?|held|"
    r"grip(?:s|ped)?|grab(?:s|bed)?|pinch(?:es|ed)?|scrap(?:e|es|ed)|"
    r"wipe(?:s|d)?|rub(?:s|bed)?|press(?:es|ed)?|push(?:es|ed)?|pull(?:s|ed)?|"
    r"reach(?:es|ed)?|turn(?:s|ed)?|swing(?:s)?|swung|throw(?:s)?|threw|"
    r"smash(?:es|ed)?|point(?:s|ed)?|pick(?:s|ed)?|place(?:s|d)?|"
    r"hang(?:s|ing)?|hung|clench(?:es|ed)?|"
    r"look(?:s|ed|ing)?|watch(?:es|ed)?|star(?:e|es|ed)|glanc(?:e|es|ed)|"
    r"blink(?:s|ed)?|swallow(?:s|ed)?|bites?|"
    r"shak(?:e|es|ing|ook)|trembl(?:e|es|ing)|"
    r"pin(?:s|ned)?|draw(?:s|ing)?|drew|drawn|catch(?:es)?|caught|"
    r"opens?|opened|comes?|came|puts?|slides?|slid|rests?|rested|"
    r"cross(?:es|ed)?|tears?|tore|torn|roll(?:s|ed)?|"
    r"breaks?|broke(?:n)?|slump(?:s|ed)?|settl(?:e|es|ed)|spill(?:s|ed)?)\b", re.I)

MICRO_EN = re.compile(
    r"\b(?:brows?|eyelids?|jaws?|lips?|cheeks?|chin|throat|pupils?|nostrils?|"
    r"teeth|mouth|knuckles?|fingertips?|fingers?|thumb|wrist|shoulders?|spine|"
    r"knees?|heels?|ankles?|cuffs?|sleeves?|breath(?:ing)?|trembl\w*|shaking)\b", re.I)

ENV_EN = re.compile(
    r"\b(?:against|touch(?:es|ed)?|brush(?:es|ed)?|knock(?:s|ed)?|kick(?:s|ed)?|"
    r"lean(?:s|ed)? on|press(?:es|ed)? against|rest(?:s|ed)? on)\b", re.I)

# ── 微表情 / 肢体微动作 / 环境互动（用于规则 D 丰富度）──
# 这些是"细节层"的非套路特征词（注意：禁用"发白/喉结滚/下颌绷紧"等套路 tell，见 AI_DETAIL_CLICHE）。
FACIAL_MICRO = ["眉心", "眉头", "眉骨", "眉尾", "眉梢", "眼角", "眼尾", "眼白",
                "瞳孔", "嘴角", "唇角", "下巴", "鼻翼", "喉头", "法令", "睫毛",
                "牙关", "耳根", "脸白", "脸红", "失了血色", "失神", "失焦",
                "抿住", "抿紧", "脸色", "目光钉", "眼神"]
BODY_MICRO = ["重心", "指尖", "指节", "指腹", "手腕", "肘", "肩线", "肩膀耸",
              "单侧肩", "脊椎", "后颈", "膝盖", "踝", "脚尖", "脚背", "脚跟",
              "胯", "腰", "呼吸", "屏息", "咽了", "咽口", "吞咽", "无意识",
              "下意识", "小动作", "摩挲", "掐进", "碾地", "蹭"]
ENV_INTERACT = ["撞", "碰", "踢", "踩", "磕", "刮", "绊", "扶住", "靠着", "贴着",
                "攥出", "捏出", "泼", "响", "吱呀", "脆响", "咔", "晃", "抖"]

# ── AI 套路细节黑名单（规则 E，禁用）──
# 这些是 LLM 最爱但"正确却空"的 generic tell：套谁身上都对，没有灵魂、AI 感重。
# 出现即标黄，必须换成人性化具体行为（从物件/情境长出）。
AI_DETAIL_CLICHE = ["指节发白", "指尖发白", "手指发白", "眉心拧成结", "眉心皱成川字",
                    "喉结滚了一下", "喉结上下滚动", "下颌绷紧", "下颌线绷直",
                    "肩膀垮下来", "肩膀微微一垮", "瞳孔骤缩", "瞳孔一点点缩紧",
                    "咬肌鼓起", "腮帮子硬", "嘴角抿成一条线", "呼吸一滞", "屏住呼吸"]

# F 解释性台词：用台词解释画面本该自己说的事（治"看不懂"的另一种形态——
# 不是没给信息，是给的方式偷懒：该用画面演的，改用嘴说）
EXPLAIN_WORDS = ["因为", "所以", "其实", "我想告诉你", "你知道吗", "听我说",
                 "事情是这样的", "实话告诉你", "你别怪我", "我也是为你好"]

# ── 结果动词（只有结果，没有过程）──
# 注意：「发现/意识到/感觉到」为中性叙述引子，不单独报（除非整句无动作，由规则C兜底）
RESULT_VERBS = ["跑了", "走了", "冲过去", "冲了出去", "离开了", "看着他", "看着它",
                "逃了"]

# ── 伏笔 ──
FORESHADOW = ["伏笔", "预示", "暗藏", "埋下", "铺垫"]
PAYOFF = ["回收", "兑现", "呼应", "揭晓"]


def split_sentences(line):
    """按中文标点切句（逗号也切，避免「紧张，跑了」漏判）"""
    parts = re.split(r"[。！？；!?;，,]", line)
    return [p.strip() for p in parts if p.strip()]


def count_phys(sentence):
    """统计句中物理动作/生理细节命中数（中文词表 + 英文词根）"""
    n = sum(1 for v in PHYS_VERBS if v in sentence)
    n += sum(1 for d in PHYS_DETAIL if d in sentence)
    n += len(PHYS_EN.findall(sentence))
    return n


def detail_score(raw):
    """统计「细节层」特征命中：返回 (微表情数, 肢体微动作数, 环境互动数)"""
    micro = sum(1 for w in FACIAL_MICRO + BODY_MICRO if w in raw)
    micro += len(MICRO_EN.findall(raw))
    env = sum(1 for w in ENV_INTERACT if w in raw)
    env += len(ENV_EN.findall(raw))
    return micro, env


def is_meta(raw):
    """判断是否为元数据行（节拍表/状态卡/说明），跳过内容类检查"""
    s = raw.strip()
    if not s:
        return True
    # 标题行/节拍表行/状态卡行
    # 2026-10-14 补：「#」开头的 markdown 标题/参数块行算元数据——
    # H3 投喂稿的 # 参数区（时长/DLG_SHOT/帧桥/观众须知/基线）不是剧本内容，
    # 里面的字（如标题「扶奶奶」）不该触发内容类规则。
    meta_prefix = ("【", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9",
                   "S10", "S11", "S12", "S13", "|", "①", "②", "③", "④", "⑤", "⑥", "#")
    if s.startswith(meta_prefix):
        return True
    # 2026-10-21 补：markdown 引用块（> 开头）= 说明/注释区，不是剧本正文。
    # 「负向词按段定制」的覆盖说明、「本段覆盖说明」这类注释必须排除，
    # 否则说明文字会被当正文扫出「动作过程偏薄」等假黄灯（实测 7 条假黄）。
    if s.startswith(">"):
        return True
    # 节拍表：形如 "S1 钩子 ..."
    if re.match(r"^S\d+\s", s):
        return True
    # 键值型元数据
    if re.match(r"^(【|第|共|全片|伏笔|埋|回收|上段|本段|结束|道具|剧情|人物)", s):
        return True
    # 剧名标题行（含《》，或以"短剧/剧名"开头且不含标点动作序列）
    if "《" in s and "》" in s and len(s) < 40:
        return True
    if re.match(r"^.*(短剧|剧名|第[一二三四五六七八九十\d]+集)", s) and len(s) < 40 and "。" not in s:
        return True
    return False


def scan(path, verbose=False):
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    text = "".join(lines)

    reds, yels = [], []

    # 2026-10-21 补：标出「代码块内」的行号。
    # H3 投喂稿的正文只在 ```text 代码块里，块外是说明区（负向词覆盖说明、
    # 台词清单、逻辑校验…）。说明区里的文字（如「→ **门关上、车开走**」这种箭头解释）
    # 不是剧本正文，不该触发「动作过程偏薄」「动作平铺无细节」等内容类规则
    #（实测误伤 5 条黄灯）。**内容类规则只扫代码块内**。
    _in_fence = False
    _fence_lines = set()
    _any_fence = False
    for _i, _ln in enumerate(lines, 1):
        if _ln.strip().startswith("```"):
            _in_fence = not _in_fence
            _any_fence = True
            continue
        if _in_fence:
            _fence_lines.add(_i)
    # 纯剧本稿（没有代码块）→ 全文都算正文，兜底不做限制
    if not _any_fence:
        _fence_lines = set(range(1, len(lines) + 1))

    # 是否为「分行镜头式」稿件（H3 六段式）：有 [Shot N] 行时，内容类规则只认这些行
    _has_shot = bool(re.search(r"\[Shot\s*\d+\]", text))

    for i, line in enumerate(lines, 1):
        raw = line.rstrip("\n")
        if not raw.strip():
            continue

        # 0 元数据行：只做占位符/断头检查，跳过内容类规则
        meta = is_meta(raw)
        _is_shot_line = bool(re.match(r"\s*\[Shot\s*\d+\]", raw))

        # 1 占位符
        for p in PLACEHOLDER:
            if p in raw:
                reds.append((i, f"占位符残留「{p}」", raw.strip()[:60]))

        if meta:
            continue

        # 1b 不在 prompt 正文块内 → 跳过内容类规则（说明区）
        if i not in _fence_lines:
            continue

        # 2 AI 味（带豁免上下文）
        for w in AI_FLAT:
            if w in raw:
                exempts = AI_FLAT_EXEMPT.get(w, [])
                if any(ex in raw for ex in exempts):
                    continue  # 命中豁免，跳过
                yels.append((i, f"平均化词「{w}」（确认是否群戏同质化）", raw.strip()[:60]))

        # 3 因果倒置
        for act, prereqs in CAUSAL.items():
            if act in raw:
                # 豁免上下文（如「扶手」「递话筒」）——**就近匹配**：
                # 豁免词必须出现在动作词附近（同一子句内），
                # 否则一行里既有「递纸巾」又有「递给」时会整行豁免（漏报）。
                exs = CAUSAL_EXEMPT.get(act, [])
                exempted = False
                for ex in exs:
                    for m in re.finditer(re.escape(ex), raw):
                        # 动作词与豁免词的字符距离 ≤ 6 视为同一子句
                        for am in re.finditer(re.escape(act), raw):
                            if abs(am.start() - m.start()) <= 6:
                                exempted = True
                                break
                        if exempted:
                            break
                    if exempted:
                        break
                if exempted:
                    continue  # 豁免上下文（如「扶手」「递话筒」）
                head = "".join(lines[:i])
                if not any(pq in head for pq in prereqs):
                    reds.append((i, f"因果倒置风险：「{act}」前文未出现前置状态",
                                 raw.strip()[:60]))

        # 逐句检查（规则 A / B / C）
        # A/B 按逗号细切（抓情绪裸奔、结果动词）；C 按整行算（避免误报）
        for sent in split_sentences(raw):
            phys = count_phys(sent)

            # A 情绪词裸奔 → 红
            hit_emo = [w for w in EMO_WORDS if w in sent]
            if hit_emo and phys == 0:
                reds.append((i, f"情绪裸奔：「{hit_emo[0]}」同句无任何物理动作 → 必须外化",
                             sent[:60]))
                continue

            # B 结果动词裸奔 → 黄
            hit_res = [w for w in RESULT_VERBS if w in sent]
            if hit_res:
                yels.append((i, f"结果动词「{hit_res[0]}」→需展开为过程（≥3动作+环境反馈）",
                             sent[:60]))

        # E AI 套路细节（黑名单）→ 黄：出现"指节发白/喉结滚/下颌绷紧"等 generic tell
        # 这些正确但空、AI 感重，必须换成人性化具体行为（从物件/情境长出）
        hit_cliche = [w for w in AI_DETAIL_CLICHE if w in raw]
        cliche_hit = False
        if hit_cliche:
            yels.append((i, f"AI 套路细节「{hit_cliche[0]}」→ 换成人性化具体行为（见《表演细节层》黑名单）",
                         raw.strip()[:60]))
            cliche_hit = True

        # C 动作过程偏薄 → 黄（按整行统计，避免逗号切碎误报）
        # 只对「镜头行」生效：H3 六段式里 summary / retention / Constraint / soundscape
        # 都是长行，扫进来会把说明文字当成动作不足（实测一次误报 3 条）。
        # 触发条件用 whole_phys>0 而非「有中文动词」——否则英文稿整段漏检。
        whole_phys = count_phys(raw)
        if (_is_shot_line or not _has_shot) and 0 < whole_phys < 2:
            yels.append((i, f"动作过程偏薄（整行可见动作 {whole_phys} 个）→建议补到 ≥2",
                         raw.strip()[:60]))

        # D 丰富度（细节层）→ 黄：动作已够（whole_phys≥2）但零微表情/肢体微动作/环境互动
        # 即"粗动词平铺，无血肉"，需补 1 个从物件/情境长出的具体细节（见 references/表演细节层.md）
        # 已命中规则 E（套路细节）则跳过，避免重复
        if (_is_shot_line or not _has_shot) and whole_phys >= 2 and not cliche_hit:
            micro, env = detail_score(raw)
            if micro == 0 and env == 0:
                hint = "（可补：手对身边物件做了什么 / 一个感官或视线细节）" if verbose else ""
                yels.append((i, f"动作平铺无细节（无微表情·肢体微动作·环境互动）→补 1 个情境细节{hint}",
                             raw.strip()[:60]))

        # F 解释性台词 → 黄：用台词解释画面本该自己说的事（观众没被画面说服）
        # 只查**引号内**的词——说明文字里的"因为/所以"不是台词（实测：立项包三处误报）
        quoted = " ".join(re.findall(r"[「『\"'][^」』\"']{2,80}[」』\"']", raw))
        if quoted:
            hit_exp = [w for w in EXPLAIN_WORDS if w in quoted]
            if hit_exp:
                yels.append((i, f"解释性台词「{hit_exp[0]}」→ 观众没被画面说服，你在用台词补；"
                                f"改成让画面/动作自己说（见《导演思维对照卡》编剧七条③）",
                             raw.strip()[:60]))

    # 4 断头检查
    # ⚠️ 这是**全片级**规则：逐段投喂单文件里不可能兑现伏笔，套上去必是假红
    #    （2026-10-14 实测：抢我第一的人 SEG07 被误判红灯）。逐段稿直接跳过。
    is_segment = bool(re.search(r"SEG\d{1,3}", os.path.basename(path))) or bool(
        re.search(r"^#\s*(八拍|DLG_SHOT|连贯性|开场钩子|文字实验|时长)\s*[:：]", text, re.M))
    if is_segment:
        pass
    elif any(f in text for f in FORESHADOW) and not any(p in text for p in PAYOFF):
        reds.append((0, "疑似断头：全文有「伏笔/预示」类词，但无「回收/兑现」类词", "全片级"))

    # ── 输出 ──
    print(f"\n{'='*60}")
    print(f"剧本体检 v3 · {os.path.basename(path)} · 共 {len(lines)} 行")
    print(f"{'='*60}")

    if reds:
        print(f"\n{RED}【红 · 硬伤必改】{len(reds)} 处{RST}")
        for ln, msg, ctx in reds:
            tag = f"L{ln}" if ln else "全片"
            print(f"  {RED}●{RST} [{tag}] {msg}")
            if ctx:
                print(f"      {DIM}{ctx}{RST}")
    else:
        print(f"\n{GRN}【红】0 处 ✔{RST}")

    if yels:
        print(f"\n{YEL}【黄 · 人工确认】{len(yels)} 处{RST}")
        for ln, msg, ctx in yels:
            print(f"  {YEL}○{RST} [L{ln}] {msg}")
            if verbose and ctx:
                print(f"      {DIM}{ctx}{RST}")
    else:
        print(f"\n{GRN}【黄】0 处 ✔{RST}")

    print(f"\n{'='*60}")
    if reds:
        status = f"{RED}未通过（{len(reds)} 红）{RST}"
    elif yels:
        status = f"{YEL}待复核（{len(yels)} 黄，0 红）{RST}"
    else:
        status = f"{GRN}通过（0 红 0 黄）{RST}"
    print(f"结论：{status}")
    # ── 统一机器可读行 ──
    # 供 一键体检.py / hook / CI 解析。中文正则跨进程编码不一致时会整段失效，
    # 故除中文行外必须同时输出 ASCII 标记（详见 user memory「跨进程三大坑」）。
    print(f"红灯 {len(reds)} · 黄灯 {len(yels)}")
    print(f"RESULT_RED={len(reds)} RESULT_YELLOW={len(yels)}")
    print(f"{'='*60}\n")

    return 1 if reds else 0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    verbose = "-v" in sys.argv or "--verbose" in sys.argv
    if not args:
        print(__doc__)
        sys.exit(2)
    path = args[0]
    if not os.path.isfile(path):
        print(f"文件不存在：{path}")
        sys.exit(2)
    sys.exit(scan(path, verbose))


if __name__ == "__main__":
    main()
