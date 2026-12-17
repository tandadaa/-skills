#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
场级机检.py —— 叙事场粒度 / 转折 / 转场载体 三合一判据（§184 + §185）
=====================================================================
【为什么有它】
  我们库内的粒度阶梯是 `集 → 段 → 镜`，外部工业体例是
  `beat → scene(叙事场) → shooting unit(物理场) → sequence → act`。
  **中间少一级**：我们把「集」当成「场」在用 →
  一集只装一个转折 → 必然挤 → 台词装不满时长。
  真稿实测（《凤血重燃》60 集）：每集恰好 1 个回合，回合台词中位 278 字，
  而外部一个叙事场只要 40–80 字 → 超 3.5–7 倍。

【它查什么（六条独立判据，不同层级不许互相顶替）】
  G1  叙事场数 / 单集预算      —— 粒度够不够细（§184）
  G2  叙事场有没有转折          —— 每场是否发生价值位移（§184 / McKee value shift）
  G3  物理场切换有无转场载体    —— 切点是不是有地方落（§184 §159）
  G4  转折与悬念是不是同一格    —— 主动 vs 被动（§185）
  G5  场间连接词类型           —— AND THEN vs BUT/THEREFORE（§184）
  G6  △ 动作行混入台词         —— AI 会把动作当台词念出来（§2.33）
  G7  单场连续 ≥3 个「然后/接着」—— 流水账、缺因果推力（§通用写法 §B）

【三条硬纪律（本脚本自己必须做到）】
  1. **判结构不判用词**：G2 判的是「有/没有转折标记 + 标记落在哪一格」，
     不判「转折写得好不好」—— 那是人眼的活（§180 第四关：表达闭包性）。
  2. **不同层级分开判**：G1 管叙事场（节奏），G3 管物理场（预算）。
     两者都叫「场」但不是一回事，绝不合并成一个数（§15.6）。
  3. **fail-closed**：解析不到任何场次 → 报 RED（不是「静默 0 红」）。
     判据漏了和稿子没病，机器上长得一样 —— 那是最贵的两种失败（§13.5）。

【输入】
  吃「剧本层」文本：.md / .txt / .html（从 HTML 抽正文行）
  一个文件 = 一集；一个目录 = 逐个文件当集处理
  认这些场次体例（任一种都能认，认不出就 RED 而不是放过）：
    【场 1-1】 / 【场1-1】 / 【场次 1-1】 / [场景一] / [场景] / 【场】/ 【回合】
    —— 最后两个是**弱标记**（可能只是一节标题），会降级为「需人工确认」黄灯。

【用法】
  python 场级机检.py <文件或目录...> [--min-scenes N] [--max-scenes N]
                                            [--max-per-scene-chars N]
                                            [--no-transition] [--json]
  退出码：0 = 无红灯；1 = 有红灯；2 = 用法/输入错误

【阈值从哪来（可改，但要知道出处）】
  叙事场数 5–10 / 集：竖屏 60–90 秒平台口径（小程序 5–8 / 抖音 6–8 /
    快手星芒 7–10 / 红果 7–10；横屏 10–15）。**不是定律，随单集时长变**。
  每场 40–80 字：10–18 秒 × 4.5 字/秒（我们自己的语速基线，§141）。
  单场台词上限默认按「时长折算」自适应，见 --max-per-scene-chars。

【作者留话】
  这三条判据里，G1/G3/G4/G5/G6/G7 都能机器判；**G2 的"转折写得好不好"不能**。
  脚本的价值是「逼你把转折写出来」，不是「替你判断转折对不对」。
"""

import io
import os
import re
import sys
import json

# ── 体例识别（三层，各查各的，绝不合并成一个数）────────────
# ⚠️ 这是本判据最容易犯错的��：**「场」这个词在真实体例里指两种东西**（§184 §15.6）
#   叙事场 scene      = 一个 turn（节奏单位）→ 查 G1/G2/G4/G5
#   物理场 shooting   = 一个内/外景+时段（预算单位）→ 查 G3
#   回合 beat         = 集内节拍（重燃的 A1·档1）→ 只用于定位，不当叙事场
# 真稿实测（《凤血重燃》可拍摄版）三条体例事实，本判据据此修过一轮：
#   ① 场次标记**不必在行首**（HTML 抽出来首行是 `"1">第【1】集：【…】`）
#   ② `[场景]` 后面**可以没有编号**（`[场景] 内景·冷宫偏殿·夜`）
#   ③ `【回合】` 常与时长/物证**挤在同一行**（`【时长】64 秒｜【回合】A1·档1｜【物证】…`）
#   → 匹配用 search（不要求行首），三类标记分开认。

# 叙事场：必须带编号（`【场 1-1】`/`【场次 1-1】`）→ 强标记
# ⚠️ 体例合并（2026-11-09 · 重燃真稿实跑抓到的静默失效）：
#   重燃 / 多数 AI 漫剧用 `[场景一]` / `[场景二]`（方括号 + 汉字或阿拉伯序号）当叙事场单位，
#   旧版只认全角 `【场 1-1】` → `[场景一]` 只命中 RE_SCENE_PHYSICAL（物理场），
#   整集落不进任何叙事场块 → scenes 为空 → G1/G2/G3/G7 全误报。
#   → 本方括号 + 序号的形式也认作强叙事场（纯增量，不影响旧 `【场 1-1】` 口径）。
#   `[场景] 内景·…`（无序号）仍只算物理场（地点头），不升格 —— 那是地点不是 beat。
RE_SCENE_NARRATIVE = re.compile(
    r"【\s*(?:场次?|场景次)\s*[0-9]+(?:[-–—.][0-9]+)?\s*】"            # A：【场 1-1】 / 【场次 1-1】
    r"|\[\s*场景\s*[0-9一二三四五六七八九十百零〇]+\s*\]"                  # B：[场景一] / [场景2]（AI 漫剧体例）
)
# 叙事场弱标记：无编号（`【场】`）→ 可能只是节标题，只报黄不报红
RE_SCENE_NARRATIVE_WEAK = re.compile(r"【\s*(?:场次?|场景次)\s*】")
# 物理场：`[场景]` / `[场景一]` / `[场景 内景·…]` → 查转场载体用
# ⚠️ 体例合并（2026-11-08 冲突审查）：本判据必须同时认 **两套物理场体例**，
#   否则会跟已有判据 `脚本行级机检.py` 的 X5 打架（§15.8）：
#     A. `[场景] 内景·冷宫偏殿·夜`      ← 重燃等 AI 漫剧体例
#     B. `[场景]：内景·顶级私人会所·夜`  ← factory 单集剧本体例（X5 查的就是这个）
#   之前只认 A → 跑 factory 体例时物理场恒为 0 → G3 静默失效（**工具静默失效比漏报更贵**）。
RE_SCENE_PHYSICAL = re.compile(
    r"\[\s*场景[^】\]]{0,30}\]"                      # A：[场景] / [场景一]
    r"|[【\[]\s*场景\s*[】\]]\s*[:：]\s*[^\n]{0,40}"  # B：【场景】：内景·…·夜
)
# 回合/节拍：集内小节拍，**不是叙事场**
RE_BEAT = re.compile(r"【\s*回合\s*】")

RE_DUR = re.compile(r"【\s*时长\s*】\s*(\d+)")
RE_SCENE_SEC = re.compile(r"^\s*\[?\s*(?:场\s*)?([0-9]+(?:\.[0-9]+)?)\s*秒")

# 转折/悬念标记词（判「结构」不判「写得好」）
RE_TURN = re.compile(
    r"(转折|turn|她主动|主动(?:做出|选择|决定)|决定|抉择|拍板|反将|将计就计|亮牌|摊牌|翻脸|反转|翻盘|识破|揭穿|拿下|应下|应允|应下|承诺|答应|赌|押|摊牌)"
)
RE_HOOK = re.compile(
    r"(悬念|钩子|hook|断章|cliffhanger|黑屏|未解|还没说完|话音未落|来不及|突然(?:出现|想起|认出))"
)
RE_TRANSITION = re.compile(r"(转场|叠化|淡入|淡出|黑场|闪白|硬切|切黑|画面转)")

# AND THEN 型（时间并列，动能会泄）/ BUT-THEREFORE 型（因果）
RE_AND_THEN = re.compile(r"(然后|接着|随后|于是|之后|紧接着|跟着|与此同时)")
RE_BUT_THERE = re.compile(r"(但是|但|却|因此|所以|反而|不料|竟然|然而|原来|于是乎|岂料)")

# G7 流水账指纹：连续 AND/THEN 连接词（不含「于是」——它可表因果，归 BUT/THEREFORE 组）。
# 三个及以上连续出现 = 「然后…然后…然后」时间罗列、缺因果推力（§通用写法 §B）。
RE_THEN_STREAK = re.compile(r"(然后|接着|随后|之后|紧接着|跟着|与此同时|然后就|接着就)")
# 因果推力词：出现即打断上面的连续链（表明这一句在推动因果，不是单纯罗列）。
RE_CAUSAL = re.compile(r"(因为|所以|因此|但|却|反而|不料|竟然|然而|原来|于是乎|岂料|为了|致使|导致|结果)")

# △ 动作行（AI 漫剧体例）—— 必须与台词行分离
RE_ACTION_LINE = re.compile(r"^\s*[△▲]")

# 台词行：角色名（可带语气括号）：内容
RE_DIALOG = re.compile(r"^\s*[^（(【\[]{1,12}[（(][^）)]{0,20}[）)]\s*[:：]\s*(.+)$")
RE_DIALOG_PLAIN = re.compile(r"^\s*([^：:【\[△▲]{1,12})\s*[:：]\s*(.+)$")
RE_MONO = re.compile(r"^\s*[【\[]\s*独白")

DEFAULT_MIN_SCENES = 5
DEFAULT_MAX_SCENES = 10
DEFAULT_MAX_CHARS = 90          # 单场台词字上限（10–18s × 4.5 + 余量）
DEFAULT_SPEED = 4.5             # 字/秒（§141 语速基线）


def strip_html(text):
    """把 HTML 正文抽成纯文本行。"""
    if "<main" in text:
        text = text[text.index("<main"):]
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", text, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</(p|div|h[1-6]|li|tr)>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    text = text.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
    return text


def read_lines(path):
    raw = io.open(path, encoding="utf-8", errors="replace").read()
    if path.lower().endswith((".html", ".htm")):
        raw = strip_html(raw)
    return [ln.rstrip() for ln in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")]


def parse_scenes(lines):
    """把一集的文本切成叙事场块 + 记录物理场位置。

    返回 (scenes, meta)：
      scenes = [{"label","strong","lines","dlg_chars","acts","turns","hooks",
                 "transitions","and_then","but_there","mixed",
                 "phys_before": 本场之前出现的物理场数, "phys_in": 本场内物理场数}]
      meta   = {"dur": 秒 or None, "title": str, "phys_total": int, "beat_total": int}
    """
    scenes = []
    meta = {"dur": None, "title": "", "phys_total": 0, "beat_total": 0}
    cur = None
    phys_seen = 0
    streak = 0          # G7 流水账：连续 AND/THEN 链计数（见下方 in_block 更新）
    # ⚠️ 全局台词/动作/转折计数：**不挂在叙事场块上**。
    #   第一版把台词挂在 scene 里，结果「没有叙事场」时全部台词掉进 (集头) 被丢弃，
    #   台词数报 0 —— 而「台词 0」这件事本身就是最响的报警，不该被解析层吃掉。
    #   （本轮真稿实跑抓到的自伤：判据把自己的证据弄没了）
    meta["dlg_chars"] = 0
    meta["acts"] = 0
    meta["turns"] = []
    meta["hooks"] = []
    meta["mixed"] = 0
    meta["same_line"] = 0
    meta["phys_marks"] = []      # 物理场标记的行序号
    meta["tr_marks"] = []        # 转场载体的行序号

    def new_scene(label, strong):
        return {"label": label, "strong": strong, "lines": [], "dlg_chars": 0,
                "acts": 0, "turns": [], "hooks": [], "transitions": 0,
                "and_then": 0, "but_there": 0, "mixed": 0, "same_line": 0,
                "then_streak_max": 0,
                "phys_before": phys_seen, "phys_in": 0}

    for lineno, ln in enumerate(lines):
        s = ln.strip()
        if not s:
            continue
        if "【时长】" in s:
            m = RE_DUR.search(s)
            if m:
                meta["dur"] = int(m.group(1))
        if s.startswith("第") and "集" in s and not meta["title"]:
            meta["title"] = s[:40]

        # ── 物理场：先判，因为它也可能同时是叙事场标记 ──
        phys_marks = RE_SCENE_PHYSICAL.findall(s)
        for pm in phys_marks:
            phys_seen += 1
            meta["phys_total"] += 1
            meta["phys_marks"].append(lineno)
            if cur is not None:
                cur["phys_in"] += 1

        # ── 回合/节拍：集内小节拍，不是叙事场 ──
        if RE_BEAT.search(s):
            meta["beat_total"] += 1

        # ── 叙事场 ──
        m = RE_SCENE_NARRATIVE.search(s)
        if m:
            if cur:
                scenes.append(cur)
            cur = new_scene(m.group(0).strip(), True)
            streak = 0
            for pm in phys_marks:
                cur["phys_in"] += 1
            continue
        m = RE_SCENE_NARRATIVE_WEAK.search(s)
        if m:
            if cur:
                scenes.append(cur)
            cur = new_scene(m.group(0).strip(), False)
            streak = 0
            continue

        if cur is None:
            # 场次标记之前的内容（标题/梗概），单独记一块，避免丢信息
            cur = new_scene("(集头)", True)
            cur["lines"].append(ln)
            continue

        # ⚠️ 只统计**场次区块内**的行（第 4 版修的）：
        #   之前不看区块，文档里的说明文字（如「一场一个任务…＋一个转折」这种散文）
        #   会被当成剧本内容 → G4 误报「转折和悬念同行」。
        #   **判据的输入边界必须划清**：剧本内容 vs 说明文字（§16.8 判据之间不许互相打架的同型）。
        cur["lines"].append(ln)
        in_block = not cur["label"].startswith("(集头)")
        # ── G7 流水账连续链计数（§通用写法 §B）──
        # ⚠️ 必须放在 RE_ACTION_LINE 的 continue 之前：△ 动作行也会被「然后」链命中，
        # 若放在 continue 之后，△ 行的链计数会被跳过（S8 自检踩到的自伤）。
        if in_block:
            if RE_THEN_STREAK.search(s) and not RE_CAUSAL.search(s):
                streak += 1
                cur["then_streak_max"] = max(cur["then_streak_max"], streak)
            else:
                streak = 0
        if RE_ACTION_LINE.match(s):
            cur["acts"] += 1
            meta["acts"] += 1
            # △ 行里带台词 → AI 会把动作当台词念出来
            # ⚠️ 先剥掉开头的摄影标注块【…】（里面常有 `焦点：簪尖` 这种冒号，
            #   那是摄影参数不是台词 —— 重燃真稿实跑 G6=15 几乎全是这种误报）。
            #   只在「括号之外」还出现「冒号 + 句末标点」才判混台词。
            # ⚠️ 缓解（2026-11-09）：△ 行里若是「画面书写物」（X字：…/X文：…），
            # 那是画面上的字不是配音台词（E05 v3「药方…被划去的字：桂枝，忌孕初期」误报 G6），跳过。
            body = re.sub(r"【[^】]*】", "", s)
            _is_scene_text = re.search(r"[字词话文信书诗匾联碑签符纸]\s*[:：]", body)
            if not _is_scene_text and re.search(r"[：:].*[？?！!。]", body):
                cur["mixed"] += 1
                meta["mixed"] += 1
            continue
        if RE_TRANSITION.search(s):
            cur["transitions"] += 1
            meta["tr_marks"].append(lineno)
        # turn / hook 的**同行共现**才是「同一瞬间」的证据（§185）。
        # ⚠️ 同一场里分别出现【转折】和【断章】是**正常的** ——
        #   外部口径要的是「转折在 60% 处、悬念在最后 5 秒」，是**位置**分开不是**场次**分开。
        #   第一版判「同一场」→ 把合规稿也判红了（本轮负对照抓到的自伤）。
        # ⚠️ 第 5 版修正：上一版把转折/悬念统计**完全**限制在叙事场块内 →
        #   真稿（没有【场 N-M】、只有【回合】）的转折标记全被过滤 → G2 从 40 掉到 0（假绿）。
        #   正确做法：**结构标记行本身是信号**（`【转折】`/`【悬念】`/`【断章】`/`【钩子】`），
        #   不依赖它落在哪个块里；而**散文里的"转折"二字**才需要过滤。
        #   → 用「行首是结构标记」来区分二者，而不是用「在不在块内」。
        s_marker = bool(re.match(r"^\s*[【\[]\s*(?:转折|悬念|钩子|断章|turn|hook)", s))
        t_here = RE_TURN.search(s) if (in_block or s_marker) else None
        h_here = RE_HOOK.search(s) if (in_block or s_marker) else None
        if t_here:
            cur["turns"].append((t_here.group(0), s[:60]))
            meta["turns"].append((t_here.group(0), s[:60]))
        if h_here:
            cur["hooks"].append((h_here.group(0), s[:60]))
            meta["hooks"].append((h_here.group(0), s[:60]))
        if t_here and h_here:
            cur["same_line"] += 1
            meta["same_line"] += 1
        if in_block:
            if RE_AND_THEN.search(s):
                cur["and_then"] += 1
            if RE_BUT_THERE.search(s):
                cur["but_there"] += 1
        # 台词字数
        # ⚠️ 修复（2026-11-09 修 G1c 口径）：括号注释行（中文（ / 英文 ( 开头，
        # 如「（衔接核对：…）」「（v3：…）」）不是台词，但 RE_DIALOG_PLAIN 会把它当台词计入，
        # 导致 G1c 假红（E05 v3 实测两处括号注释被计入 123 字虚高）。行首括号直接跳过统计。
        if s.startswith("（") or s.startswith("("):
            pass
        else:
            d = RE_DIALOG.match(s)
            if d:
                n_ch = len(re.sub(r"\s", "", d.group(1)))
                cur["dlg_chars"] += n_ch
                meta["dlg_chars"] += n_ch
            elif not RE_MONO.match(s):
                d2 = RE_DIALOG_PLAIN.match(s)
                if d2 and not s.startswith("【"):
                    n_ch = len(re.sub(r"\s", "", d2.group(2)))
                    cur["dlg_chars"] += n_ch
                    meta["dlg_chars"] += n_ch

    if cur:
        scenes.append(cur)
    # 「集头」不算一场
    scenes = [sc for sc in scenes if sc["label"] != "(集头)"]
    return scenes, meta


RE_EP_HEAD = re.compile(r"^\s*第\s*[【\[]?\s*([0-9]+)\s*[】\]]?\s*集")


def split_episodes(lines):
    """把一份文件按「第 N 集」标题切成多集。

    为什么需要它（§184 的第二个真稿事实）：
      一份剧本 HTML 里装着几十集；不切集就算体量，会把「全剧台词」当「单集台词」，
      上限算出来是天文数字 → G1c 误报。
      **判据的适用单位必须和稿子的适用单位一致**，否则数出来的不是稿子的数。

    切不出来（文件里没有集标题）→ 返回 [(None, lines)]，即当作单集处理。
    """
    heads = []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s:
            continue
        m = RE_EP_HEAD.match(s)
        if m:
            heads.append((i, m.group(1)))
    if len(heads) < 2:
        return [(None, lines)]
    out = []
    for k, (i, eid) in enumerate(heads):
        j = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        out.append((eid, lines[i:j]))
    return out


DOC_MARKERS = ("模板", "规范", "标准", "手册", "指南", "说明", "笔记", "总览", "索引",
               "清单", "检查表", "机检", "规则", "参考", "README", "readme")


def is_doc_like(path, lines):
    """判断输入是不是「说明性文档」而不是「剧本」。

    判据只看**文件名 + 首屏内容**，两条任一命中即算文档：
      ① 文件名含 模板/规范/标准/手册/指南/笔记/索引/清单/检查表/规则…等文档词
      ② 开头 30 行里出现 Markdown 标题（`#` / `##`）或引用块（`>`）—— 剧本不会有这些
    ⚠️ **这是范围判定，不是质量判定** → 不报红不报黄，打印「跳过」并说明（§16.8）。
    """
    base = os.path.basename(path)
    for m in DOC_MARKERS:
        if m in base:
            return True
    head = [l.strip() for l in lines[:30] if l.strip()]
    md_hits = sum(1 for l in head
                  if l.startswith("#") or l.startswith(">") or l.startswith("```")
                  or l.startswith("|") or l.startswith("- "))
    return md_hits >= 5


def check_episode(scenes, meta, args):
    """对单集跑 G1–G5。返回 (reds, yellows, facts)。"""
    reds, yellows = [], []
    facts = {}

    # ⚠️ G0 判据顺序（���轮真稿实跑踩的坑）：**先看有没有任何可识别的场标记**，
    #   再谈「解析成功」。第一版把「有物理场但没叙事场」也报成 G0「解析不到场次」，
    #   反而掩盖了真病 —— 真病恰恰就是「有物理场、没有叙事场」。
    #   G0 只在**三类标记都没有**时报（那才是真的没认出来体例）。
    if not scenes and meta.get("phys_total", 0) == 0 and meta.get("beat_total", 0) == 0:
        reds.append("[G0] 解析不到任何场次标记（叙事场/物理场/回合都没有）—— "
                    "稿子没病还是判据没认出来体例，机器上看不出区别，"
                    "按 fail-closed 报红（§13.5）")
        return reds, yellows, facts

    strong = [sc for sc in scenes if sc["strong"]]
    weak = [sc for sc in scenes if not sc["strong"]]
    n = len(scenes)
    phys_total = meta.get("phys_total", 0)
    beat_total = meta.get("beat_total", 0)
    facts["scenes"] = n
    facts["strong"] = len(strong)
    facts["dur"] = meta.get("dur")
    facts["dlg_chars"] = meta.get("dlg_chars", 0)
    facts["physical_scenes"] = phys_total
    facts["beats"] = beat_total

    if weak:
        yellows.append("[G0b] %d 个场次只有弱标记（`【场】`/`【场次】` 无编号）—— "
                       "无法确定它是不是一个叙事场，请人工确认" % len(weak))

    # ── G1 叙事场数 ────────────────────────────────────────
    lo = args.min_scenes if args.min_scenes is not None else DEFAULT_MIN_SCENES
    hi = args.max_scenes if args.max_scenes is not None else DEFAULT_MAX_SCENES
    facts["scene_budget"] = [lo, hi]
    if n == 0:
        # 「一个叙事场都没有」= 集被当成场用，这是最典型的缺一级形态
        if phys_total >= 1:
            reds.append("[G1] 全集没有叙事场标记，却有 %d 个物理场 —— "
                        "「集」被当成「场」在用：一集只装一个转折，必然挤（§184）。"
                        "改法：切场，不是加字数" % phys_total)
        else:
            reds.append("[G1] 全集既无叙事场也无物理场标记 —— 体例未识别（fail-closed）")
    elif n < lo:
        reds.append("[G1] 叙事场只有 %d 个（预算 %d–%d）—— 一个单位同时扛「整集」和"
                    "「一场」两种义务，必然挤（§184）。改法：切场，不是加字数" % (n, lo, hi))
    elif n > hi:
        yellows.append("[G1b] 叙事场 %d 个 > 上限 %d —— 场太碎，观众跟不上" % (n, hi))

    # ── G2 每场有没有转折 ──────────────────────────────────
    no_turn = []
    for sc in scenes:
        if not sc["turns"]:
            no_turn.append(sc["label"])
    facts["scenes_without_turn"] = len(no_turn)
    facts["turns_total"] = len(meta.get("turns", []))
    facts["hooks_total"] = len(meta.get("hooks", []))
    if n == 0 and facts["turns_total"] == 0:
        # ⚠️ 口径说明（第 6 版修的）：
        #   这里只认**结构标记**（`【转折】`/`【turn】` 行）。
        #   早期版本把台词里的口语动词（决定/摊牌/亮牌…）也算作转折 → 报 40 条；
        #   收紧后只认显式标记 → 报 57 条。**两个数都是真的，量的东西不同**：
        #     40 = "这一集有转折的**迹象**"（可能藏在台词里）
        #     57 = "这一集**写出了**转折"（可验收的字段）
        #   → **本判据只管后者**（§185 的价值就是逼你把 turn 写出来）。
        #   前者是人眼的事，不该由机检代劳。
        reds.append("[G2] 全集没有**显式转折标记**（`【转折】`行）—— "
                    "§185 要求 turn 有独立格子（主角主动做的改变）。"
                    "注意：台词里可能有转折的迹象，但机检只判「有没有写出来」；"
                    "「转折对不对」要人眼看")
    # ⚠️ G2 的第三版（本轮负对照逼出来的）：**「没有转折的场」不全是废场**。
    #   外部口径：红果是「70% 推进剧情 + 30% 情绪渲染」，**纯情绪场观众爱看**；
    #   小程序是「90% 推进剧情」（几乎不要情绪场）。
    #   → 所以「没转折」只该报**黄灯**（提醒你确认场型），
    #   只有**连着两场以上**没转折、且中间没有推进标记，才升级为红。
    #   第一版（缺转折=红）把合规稿打成筛子；第二版（过半=红）仍误报；
    #   第三版按场型分流才对。
    #   判据只认「有没有写出来」，不判「转折对不对」——后者要人眼（§180 第四关）。
    facts["no_turn_ratio"] = (len(no_turn) / n) if n else 0
    if n and no_turn:
        # 连续没转折的场次（相邻 2 场以上都无转折）= 动能断档
        streak, best = 0, 0
        for sc in scenes:
            if sc["turns"]:
                streak = 0
            else:
                streak += 1
                best = max(best, streak)
        facts["max_no_turn_streak"] = best
        if best >= 2:
            reds.append("[G2] 连续 %d 场没有转折标记（全场 %d/%d 场无转折：%s）—— "
                        "连续两场没有变化就是「动能断档」，观众会掉线（§184）。"
                        "注意：脚本只判「有没有写出来」，「转折对不对」要人眼看"
                        % (best, len(no_turn), len(scenes),
                           ", ".join(no_turn[:4]) + ("…" if len(no_turn) > 4 else "")))
        else:
            yellows.append("[G2b] %d/%d 个叙事场没有转折标记（%s）—— "
                           "若是情绪渲染场则合法（红果口径 70%%推进+30%%情绪渲染）；"
                           "若本该推进剧情，那它就是「延迟」，该合并"
                           % (len(no_turn), len(scenes), ", ".join(no_turn[:3])))

    # ── G3 切点载体 ────────────────────────────────────────
    # ⚠️ 本条的**语义**在第三版才想清楚（前两版都在错的地方打转）：
    #   「物理场」= 换了个地方；「叙事场」= 换了个**场**（有转折）。
    #   **换地方 ≠ 换场**（§184）。所以：
    #     - 物理场边界**不必每处都要**切点载体 —— 同一叙事场里换地方是正常的；
    #     - 真正的病是「换了地方，却一次接缝痕迹都没有」。
    #   → 判据改成**整集级**：换了 ≥2 个物理场却 0 个载体 → 红；有载体但不全 → 黄。
    #   **不是逐个边界查** —— 逐边界判会把合规稿打成筛子（本轮自检 S1 抓到的自伤）。
    tr_total = sum(sc["transitions"] for sc in scenes)
    facts["transitions"] = tr_total
    facts["phys_boundaries"] = max(0, phys_total - 1)
    if phys_total >= 2:
        if tr_total == 0:
            reds.append("[G3] 全集换了 %d 个物理场，却 0 个切点载体 —— "
                        "换场时没有任何接缝痕迹，只能靠段落边界硬切（§184 §159）。"
                        "这是载体缺失不是素材缺失：在换场处加一行 `[转场]` 即可"
                        % phys_total)
        elif tr_total < facts["phys_boundaries"]:
            # 2026-11-10 实跑修正（E01 v6 真稿）：旧实现是 `else: 无条件黄`，
            # 与本判据上方注释「有载体但不全 → 黄」相反 —— 只要 phys_total>=2
            # 且写满 [转场] 也照样报黄，属于判据自造的假黄。
            # 修法：只有「切点载体数 < 物理场边界数」才提示补落点。
            yellows.append("[G3b] 全集换了 %d 个物理场（%d 处边界），只有 %d 个切点载体 —— "
                           "换场处建议都标一行 `[转场]`（接缝要有落点）"
                           % (phys_total, facts["phys_boundaries"], tr_total))


    # ── G4 转折与悬念是不是同一格 ──────────────────────────
    same = [sc["label"] for sc in scenes if sc["same_line"]]
    facts["turn_and_hook_same_line"] = len(same)
    facts["turn_and_hook_same_scene"] = sum(1 for sc in scenes if sc["turns"] and sc["hooks"])
    if same:
        reds.append("[G4] %d 处转折和悬念写在同一行（%s）—— 转折是主角主动做的改变，"
                    "悬念是世界强加的问题；同瞬间＝这集只剩一个事件和一个黑屏（§185）"
                    % (len(same), ", ".join(same[:3])))
    else:
        # 同一场里分别有转折和悬念 = 正常（位置分开即可）。但只有一个钩子格 = 可能两者都没落实
        if n and facts["turn_and_hook_same_scene"] == n and n == 1:
            yellows.append("[G4b] 全集只有 1 场，且转折与悬念都在这一场 —— "
                           "确认它们在**不同位置**（转折 ≈60%、悬念 ≈95%），而不是同一瞬间")

    # ── G5 场间连接词 ──────────────────────────────────────
    a_t = sum(sc["and_then"] for sc in scenes)
    b_t = sum(sc["but_there"] for sc in scenes)
    facts["and_then"] = a_t
    facts["but_there"] = b_t
    if a_t > b_t and a_t >= 2:
        yellows.append("[G5] AND THEN 型连接 %d 处 > BUT/THEREFORE 型 %d 处 —— "
                       "「然后」接场会泄动能：下一场该回答上一场的问题，不是换新问题（§184）"
                       % (a_t, b_t))

    # ── 单场体量（结构合理性）────────────────────────────
    maxc = args.max_per_scene_chars
    if maxc is None and meta.get("dur"):
        # 按单集时长折算：一场 ≈ 10–18 秒 → 字数 ≈ 秒数 × 4.5 × 1.2，
        # 再除以「本集应有的叙事场数」（不是实际解析出的场数 —— 那是循环论证）
        # ⚠️ 修复（2026-11-09 修 G1c 口径）：按**实际叙事场数 n** 折算单场体量上限，
        # 不再用 min(n, lo) 把 n≥lo 的稿子锁死在 lo 场均分（那会让 8 场稿子单场上限虚高到 ÷5）。
        eff_n = max(1, n)
        maxc = int(meta["dur"] * DEFAULT_SPEED * 1.2 / eff_n)
    if maxc:
        facts["max_per_scene_chars"] = maxc
        if n == 0:
            # 没有叙事场 → 拿全集台词跟「一个场的体量」比，等价于问：
            # 「这一集是不是把一整集塞进了一个场的格子里」
            total = meta.get("dlg_chars", 0)
            if total > maxc:
                reds.append("[G1c] 全集台词 %d 字 > 单场体量上限 %d 字 —— "
                            "一集当一场用，超 %.1f 倍（§184）"
                            % (total, maxc, total / max(1, maxc)))
        else:
            fat = [sc for sc in scenes if sc["dlg_chars"] > maxc]
            if fat:
                worst = max(fat, key=lambda s: s["dlg_chars"])
                reds.append("[G1c] %d 个叙事场台词超体量上限 %d 字（最重：%s = %d 字）—— "
                            "一场塞太多＝这一场同时干了几件事（§184 §161）"
                            % (len(fat), maxc, worst["label"], worst["dlg_chars"]))

    # ── 附带：△ 行混入台词（AI 漫剧格式硬伤）────────────
    mixed = sum(sc["mixed"] for sc in scenes)
    if mixed:
        reds.append("[G6] %d 处 △ 动作行里混进了台词 —— AI 会把动作当台词念出来（§2.33）" % mixed)

    # ── G7 流水账：连续「然后/接着」链（§通用写法 §B）────
    # ⚠️ 判据只管"有没有因果推进"，不判"因果对不对"（后者人眼）。
    # 与 G5 不打架：G5 查 AND/THEN **总量** > BUT/THEREFORE 总量（比值）；
    #   G7 查**连续** AND/THEN 链 ≥3（节奏指纹）—— 两条不同维度。
    # 仅当 n>0 时按场判（无场次时 G1 已覆盖"集当场用"）；连续链计数在 parse 里按场累计。
    if n > 0:
        worst = max((sc["then_streak_max"] for sc in scenes), default=0)
        facts["max_then_streak"] = worst
        if worst >= 3:
            reds.append("[G7] 单场出现连续 %d 个「然后/接着」型连接，缺因果推力 —— "
                        "把'然后'换成'因为所以'（§通用写法 §B）：剧情是流水账时换完立刻收紧" % worst)

    return reds, yellows, facts


class NS(object):
    """参数容器（模块级，便于 --selftest 复用）。"""
    min_scenes = None
    max_scenes = None
    max_per_scene_chars = None
    json = False


def parse_args(argv):
    ns = NS()
    opts = {"--min-scenes": "min_scenes", "--max-scenes": "max_scenes",
            "--max-per-scene-chars": "max_per_scene_chars"}
    for flag, attr in opts.items():
        if flag in argv:
            i = argv.index(flag)
            if i + 1 < len(argv):
                setattr(ns, attr, int(argv[i + 1]))
    ns.json = "--json" in argv
    return ns


def selftest():
    """自检：合成已知答案的样本，判据必须报对（§166 三关：灵敏度/特异性/尺度不变）。

    每条用例都写明**期望**，跑不出期望就说明判据自己坏了。
    """
    cases = []

    def mk(name, body, expect_red, expect_yellow=None):
        cases.append((name, body, expect_red, expect_yellow))

    # S1 合规稿：5 场、每场有转折、有转场 → 0 红
    # ⚠️ 自检样本的设计纪律（两版都踩过）：
    #   ① **每个样本只触发它要测的那一条** —— 第一版 S3/S4/S5 只写 2 场 → 顺带触发 G1
    #      → 实得 2 红 ≠ 期望 1 红。**期望值写错，等于判据自己骗自己。**
    #   ② **样本必须用「叙事场 + 物理场」双标记** —— 只用物理场标记会触发 G1（没叙事场），
    #      那样测的就不是 G3 了。**测 G3 就要让 G1/G2 安静。**
    #   ③ 合成样本要能**随输入变红变绿**（§13.6）：同一稿加转折标记就该从红变绿。

    # S1 合规稿：5 场、每场有转折、有转场 → 0 红
    good = """第【1】集：【t】
【时长】60 秒
【场 1-1】[场景] 内景·书房·日
【转折】她主动把账本推出去
△ 她推过桌面。
【场 1-2】[场景] 内景·门外·日
【转折】他反悔关门
△ 门合拢。
【转场】画面硬切
【场 1-3】[场景] 内景·庭院·夜
【转折】她决定推门
△ 她推门。
【场 1-4】[场景] 内景·回廊·夜
【转折】她改了方向
△ 雨落。
【场 1-5】[场景] 内景·柴房·夜
【转折】她认出香是谁点的
△ 香还烫手。
【断章】香是新的。
"""
    mk("S1 合规稿（5场/每场转折/有转场）→ 0红", good, 0)

    # S2 叙事场数不足 → G1 红
    few = """第【1】集：【t】
【时长】60 秒
【场 1-1】[场景] 内景·书房·日
【转折】她主动推出去
△ 她推过桌面。
【场 1-2】[场景] 内景·门外·日
【转折】他反悔

【转场】画面硬切
△ 门合拢。
"""
    mk("S2 叙事场只有2个 → G1红", few, 1)

    # S3 物理场切换无转场载体 → G3 红
    notr = """第【1】集：【t】
【时长】60 秒
【场 1-1】[场景] 内景·甲·日
【转折】她主动把账本推出去
△ 她推过桌面。
【场 1-2】[场景] 内景·乙·日
【转折】他反悔关门
△ 门合拢。
【场 1-3】[场景] 内景·丙·夜
【转折】她决定追出去
△ 她跑出门。
【场 1-4】[场景] 内景·丁·夜
【转折】她看见脚印
△ 泥地上有印。
【场 1-5】[场景] 内景·戊·夜
【转折】她认出是谁
△ 是他的鞋印。
"""
    mk("S3 物理场切换但无转场载体 → G3红", notr, 1)

    # S4 转折与悬念同行 → G4 红
    same = """第【1】集：【t】
【时长】60 秒
【场 1-1】[场景] 内景·书房·日
【转折】【断章】她主动推出去，同时门被推开
△ 她推过桌面，门也开了。
【场 1-2】[场景] 内景·门外·日
【转折】他反悔

【转场】画面硬切
△ 门合拢。
【场 1-3】[场景] 内景·庭院·夜
【转折】她决定追出去
△ 她跑出门。
【场 1-4】[场景] 内景·回廊·夜
【转折】她看见脚印
△ 泥地上有印。
【场 1-5】[场景] 内景·柴房·夜
【转折】她认出是谁
△ 是他的鞋印。
"""
    mk("S4 转折与悬念同行 → G4红", same, 1)

    # S5 △ 行混入台词 → G6 红
    mixed = """第【1】集：【t】
【时长】60 秒
【场 1-1】[场景] 内景·书房·日
【转折】她主动推出去
△ 她推过桌面。她轻声说：我认了。
【场 1-2】[场景] 内景·门外·日
【转折】他反悔

【转场】画面硬切
△ 门合拢。
【场 1-3】[场景] 内景·庭院·夜
【转折】她决定追出去
△ 她跑出门。
【场 1-4】[场景] 内景·回廊·夜
【转折】她看见脚印
△ 泥地上有印。
【场 1-5】[场景] 内景·柴房·夜
【转折】她认出是谁
△ 是他的鞋印。
"""
    mk("S5 △行混入台词 → G6红", mixed, 1)

    # S6 连续两场无转折 → G2 红
    streak = """第【1】集：【t】
【时长】60 秒
【场 1-1】[场景] 内景·书房·日
【转折】她主动推出去
△ 她推过桌面。
【场 1-2】[场景] 内景·门外·日

【转场】画面硬切
△ 门合拢。
【场 1-3】[场景] 内景·庭院·夜
△ 雨落。
【场 1-4】[场景] 内景·回廊·夜
【转折】她改了方向
△ 她转身。
【场 1-5】[场景] 内景·柴房·夜
【转折】她认出香是谁点的
△ 香还烫手。
"""
    mk("S6 连续2场无转折 → G2红", streak, 1)

    # S7 单一情绪场（只 1 场）→ 场数不足 G1 红（不得报 G4）
    mk("S7 只有1场（情绪渲染场）→ G1红", good.split("【场 1-2】")[0] + """【断章】香是新的。
""", 1)

    # S8 流水账：单场连续 3 个「然后」→ G7 红；其余 G1–G6 必须安静（5 场/每场转折/有转场）
    # ⚠️ 自检样本纪律：每个样本只触发它要测的那一条。
    #   这里 5 场、每场有【转折】、有 1 个【转场】→ G1/G2/G3/G4/G6 全静默；
    #   G5 会亮黄（a_t=3 > b_t=0）但不报红，不影响 exp_red。
    #   三行「然后」必须**分三行**写（streak 按行累计，一行里 3 个然后只算 1）。
    flow = """第【1】集：【t】
【时长】60 秒
【场 1-1】[场景] 内景·书房·日
【转折】她主动把账本推出去
△ 她推开椅子。
△ 然后她站起来。
△ 然后她走到门口。
△ 然后她回头看了一眼。
【场 1-2】[场景] 内景·门外·日
【转折】他反悔关门
△ 门合拢。
【转场】画面硬切
【场 1-3】[场景] 内景·庭院·夜
【转折】她决定追出去
△ 她跑出门。
【场 1-4】[场景] 内景·回廊·夜
【转折】她看见脚印
△ 泥地上有印。
【场 1-5】[场景] 内景·柴房·夜
【转折】她认出是谁
△ 是他的鞋印。
"""
    mk("S8 单场连续3个然后（流水账）→ G7红", flow, 1)


    print("═" * 78)
    print("场级机检 · 自检（合成已知答案样本）")
    print("═" * 78)
    ok = 0
    ns = NS()
    for name, body, exp_red, _ in cases:
        lines = body.split("\n")
        eps = split_episodes(lines)
        reds = yellows = 0
        for eid, el in eps:
            sc, meta = parse_scenes(el)
            r, y, f = check_episode(sc, meta, ns)
            reds += len(r); yellows += len(y)
        good = (reds == exp_red)
        ok += 1 if good else 0
        print("  %s %-46s 期望红%d 实得红%d"
              % ("PASS" if good else "FAIL", name[:46], exp_red, reds))
    print("─" * 78)
    print("自检 %d/%d 通过" % (ok, len(cases)))
    print("RESULT_SELFTEST=%s" % ("PASS" if ok == len(cases) else "FAIL"))
    return 0 if ok == len(cases) else 1


def main():
    args = []
    for a in sys.argv[1:]:
        if a.startswith("--"):
            continue
        args.append(a)
    ns = parse_args(sys.argv)

    if "--selftest" in sys.argv:
        return selftest()

    if not args:
        print(__doc__)
        return 2

    files = []
    for a in args:
        if os.path.isdir(a):
            for root, dirs, fs in os.walk(a):
                dirs[:] = [d for d in dirs if not d.startswith(("_", "."))]
                for f in sorted(fs):
                    if f.lower().endswith((".md", ".txt", ".html", ".htm")):
                        files.append(os.path.join(root, f))
        elif os.path.isfile(a):
            files.append(a)
        else:
            print("× 找不到：%s" % a)
            return 2

    if not files:
        print("× 没有可吃的文件")
        return 2

    all_red = all_yellow = 0
    report = []
    for path in files:
        # ⚠️ **输入边界**（第 5 版修的 · 本轮冲突审查逼出来的）：
        #   判据只管**剧本层**。说明性文档（模板/规范/笔记）里也可能有【场 1-1】这种示例，
        #   扫进去就会把示例当真稿判（实测：分场分段表模板.md 被判 G4 误报）。
        #   → 文档类输入**明确跳过并打印说明**，不是静默放过（fail-closed 的反面：这类不是缺陷，是范围外）。
        if is_doc_like(path, read_lines(path)):
            print("⏭ 跳过（非剧本层 · 文档/规范/模板类）：%s" % path)
            report.append({"file": path, "skipped": True, "reds": [], "yellows": [], "facts": []})
            continue
        try:
            lines = read_lines(path)
        except Exception as e:
            print("× 读不了 %s：%s" % (path, e))
            all_red += 1
            continue
        eps = split_episodes(lines)
        reds, yellows, facts = [], [], []
        for eid, ep_lines in eps:
            scenes, meta = parse_scenes(ep_lines)
            r, y, f = check_episode(scenes, meta, ns)
            f["ep"] = eid
            f["ep_total"] = len(eps)
            if eid is not None:
                # 逐集报：把集号带进每条消息，否则 60 集的报警分不清是哪集
                r = ["[第%s集]%s" % (eid, x) for x in r]
                y = ["[第%s集]%s" % (eid, x) for x in y]
            reds += r
            yellows += y
            facts.append(f)
        all_red += len(reds)
        all_yellow += len(yellows)
        report.append({"file": path, "reds": reds, "yellows": yellows, "facts": facts})

    if ns.json:
        # JSON 模式必须输出**纯 JSON**：末尾那行 RESULT_xxx 是给人看的，
        # 混进 JSON 会让下游解析失败（真机实跑踩到：Extra data）。
        # RESULT 行也放进 JSON 结构里（不是另起一行打印）——
        # 否则下游 json.load 会撞 "Extra data"。真机实跑踩到过。
        report.append({"result_red": all_red, "result_yellow": all_yellow})
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
        sys.stdout.write("\n")
        return 1 if all_red else 0
    else:
        print("═" * 96)
        print("场级机检 · 叙事场粒度 / 转折 / 转场载体（§184 + §185）")
        print("═" * 96)
        for r in report:
            print("─" * 96)
            print("%s" % r["file"])
            for f in r["facts"]:
                print("  集%s/%s  叙事场 %s｜物理场 %s｜转场 %s｜台词 %s 字"
                      % (f.get("ep"), f.get("ep_total"), f.get("scenes"),
                         f.get("physical_scenes"), f.get("transitions"),
                         f.get("dlg_chars")))
            for x in r["reds"]:
                print("  ✗ %s" % x)
            for x in r["yellows"]:
                print("  ⚠ %s" % x)
            if not r["reds"] and not r["yellows"]:
                print("  ✓ 通过")
        print("─" * 96)
        print("红灯 %d ／ 黄灯 %d" % (all_red, all_yellow))

    print("RESULT_RED=%d RESULT_YELLOW=%d" % (all_red, all_yellow))
    return 1 if all_red else 0


if __name__ == "__main__":
    sys.exit(main())
