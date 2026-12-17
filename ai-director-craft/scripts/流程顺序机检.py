# -*- coding: utf-8 -*-
"""
流程顺序机检 · 项目级（不是文本级）
=====================================
2026-11-08 第四十七轮（如何写脚本 · 工序与顺序门禁）落地。
⚠ 轮次校订：第四十六轮已被「长度预算层 / 外学第十二批」占用（见自学沉淀 2615 行、
学习主线 §2.31），本轮是**第四十七轮 / 外学第十三批**。

【为什么单独立一个机检】
现有 15+ 个机检全部在判「**这一份文本质量好不好**」。
没有一个是判「**这一层产物是不是按序产生了**」。
于是「没大纲就写正文」「没场次表就填分镜」这类错误，
所有文本机检都会绿灯 —— 这是**流程越级**，一类独立缺陷。

【最重要的一条本机事实】（别写成"我们缺分场知识"）
`forest-laoli-h3/references/script-layer.md` 里已有一整套
「分集卡 → 分场（冲突目标/空间/入场/出场状态/时长预算）→ 台词 → 节拍 → 拆段表」。
但它在 SCOPE 表里被定位为「H3 防崩专项补充层」，主链写剧本不加载它。
→ **能力装在非权威层 = 等于没有**。本轮是「权威归位」，不是「从零发明」。

【双轨，不可混判】
外部七步（真人短剧）：梗概→大纲→人物→分集台账→**分场大纲**→单集正文→精修
本机 AI 漫剧轨：立项锁→分集→**分场/分段表**→分镜剧本→H3投喂稿→图槽资产→机检验片
《墨未干》真项目走 AI 轨（8段×10s / Ref2VA），没有 500-800 字正文是**合法的**，
按真人轨判就会误报 —— §13.5：方向性错误比漏报更贵。

【真稿归因修订 147–154 · 2026-11-08 第四十七轮】
142–146 已在同轮上半场 `续学五十六 §八` 归因（权威悬空 / 段块层级 / 判据极性 /
自检样本污染 / 门禁维度错配），此处不重编。
§13.5 硬纪律：判据必须先在真稿上跑一遍，每条报警人工归因。
六个真项目（《墨未干》/《一页宋纸》/《一畦春》/《AI漫剧_工程资产》/《规则降临》/《活到放学》）
跑下来，首轮 9 条报警里 **6 条是判据自己错了**；收窄后复跑又暴露 3 处内部不一致：

  147 文件名指纹「大纲」太宽 →《墨未干》`05_外部大纲评审卡.md` 被当分集大纲
      （该文件开头明写「本卡不是创作动作」）。→ 评审类反例 + L2 正则收窄。
  148 未排除归档目录 →《一页宋纸》`_废弃_旧版/SEG01_最后一天.md` 被当现行分场表，
      连带误报 Y2b。→ collect 不收废弃/备份/旧版/模板/references（149→71 份）。
  149 段块正则不认本机 SEG 体例，含三个子项：
      a 独立产物是 `分段/` 目录（一段一文件）而非单文件；
      b 标题是 `# SEG01 · 00–10s`（带 `# ` 前缀、秒位 `00–10s`）；
      c 三要素写作 `duration / 本段推进·功能 / 段尾问题`。
      → 合并同目录 SEG 文件 + 放宽标题前缀 + 补本机词表。
  150 「一句话梗概」词表漏 `一句话设定` →《一畦春》立项包第 5 行明明有却报 Y3。
  151 轨特征把「方法论引用」（付费墙 / validate_episode / 每集N字）当体例证据
      → 收窄为 `[场景]：` / `[人物]：` / `△` 三个真标记（真人特征 5→3、1→0）。
  152 工程资产/试片库不是剧本生产项目 →《AI漫剧_工程资产》208 份文件被硬判缺分集。
      → 准入守卫，未显式 --track 时退 2 不硬判。
  153 Y5 大小写敏感、L7 却用 re.I → 同一份 HTML 的 `pass`（表演门禁 0 红 /
      check_h3 0 红）被 L7 认成「有机检台账」、被 Y5 判「写完没检」——
      **判据自己跟自己打架**。→ 统一 re.I，两层共用同一份证据。
  154 轨混淆按「全项目特征数」判 → 把「正文层 factory + 投喂层 H3」这组
      **合法分层**（§14.3）当混淆。→ 粒度收到「同一份文件内」才报。

  归因结论：**真缺陷只剩两类** ——
    ① 缺独立分场/分段表（《墨未干》《一畦春》，分场决策全内嵌在正文头部）；
    ② 缺分镜层直接投喂（《一畦春》L4 ✘ → L5 ✔）。
  《一页宋纸》修完判据后 **0 红 0 黄**：它是四个 AI 轨项目里唯一把
  12 段拆成独立 `分段/SEG01..12` 目录的 —— 本轮结论的正面反证。
  非剧本项目三个（工程资产 / 规则降临 / 活到放学）全部退 2 不硬判。

用法：
  python 流程顺序机检.py <项目目录> [--track auto|live|ai]
  python 流程顺序机检.py --selftest
输出末行：RESULT_RED=N RESULT_YELLOW=M
退出码：0=通过 1=有红 2=体例不匹配（不是项目/样例碎片，明确不硬判）
"""
import os, re, sys, argparse, tempfile

RED, YELLOW, NOTES = [], [], []

# 148：归档/非产物路径。废稿里的「分场表」不是现行产物，读进来会把缺层洗成有层。
ARCHIVE_RE = re.compile(
    r"(^|/)(_废弃|_bak|_backup|旧版|_archive|_tmp|backup|归档|references|模板|sample|示例)",
    re.I)
# 147：评审/检查类文档是对别人稿子打分，不是本项目自己产出的层。
NEG_FN_RE = re.compile(r"评审卡|评卡|评审表|review|checklist|验收卡", re.I)
# 152：工程资产/试片/部署库不是「剧本生产项目」，硬判七层必然误报。
NON_SCRIPT_PROJECT_RE = re.compile(r"工程资产|试片|探针|部署|实验|_probes|assets|工作流", re.I)

def add_red(s):
    RED.append(s)

def add_yellow(s):
    YELLOW.append(s)

def note(s):
    NOTES.append(s)


# ---------------------------------------------------------------------------
# 层定义：每层用「文件名证据」+「内容证据」双指纹，双证据任一命中即算存在。
# 只靠文件名太脆（真项目文件名很自由），只靠内容会把正文里提到的词当产物。
# ---------------------------------------------------------------------------
def L(name, fn, body, why):
    return {"name": name, "fn": fn, "body": body, "why": why}

TRACKS = {
    "ai": [
        L("L1 立项锁（一句话/五问/六道锁）", r"立项|五问|锁卡|brief",
          r"五问卡|六道锁|赛道\s*=|一句话[：:]|全季集数|规格[：:]",
          "没有立项锁，后面所有层都没有共同约束，改稿时无仲裁依据"),
        # 147：原 r"分集|大纲|outline|集卡" 里的裸「大纲」会把评审卡/外部评审文档
        # 当成自己的分集产物。收窄为分集/集卡/EPxx，并保留内容证据兜底。
        L("L2 分集（每集一句话 + 钩子等级）", r"分集|集卡|EP\d+.*大纲|大纲.*分集|outline|集规划",
          r"###\s*EP\d+|第【?\d+】?集|全季集数|每集一句话|钩子.*L[1-5]|L[1-5].*钩子",
          "分集是「每集完成什么」的唯一清单，缺了就只能边写边想"),
        # 149 只改「段块解析」（在 Y2b），不改 L3 内容指纹：
        # 集级标记（【本集时长】12段×10s）是正文头部注记，放进 L3 就会把「内嵌」洗成「有独立产物」，
        # 恰好抹掉本轮要抓的真缺陷。内容指纹仍只认分场五要素类标记。
        L("L3 分场/分段表（独立施工图）", r"分场|场次|分段|拆段|breakdown|staging",
          r"【场\s*\d|【冲突目标】|【入场状态】|【出场状态】|【时长预算】|拆段表|段\d+\s*·\s*\d+s",
          "正文前的最后一道工序。分场决策必须能独立改动，不能内嵌在正文里"),
        L("L4 分镜剧本", r"分镜|shotlist|镜头",
          r"###\s*S\d+\s*·|#\s*语者|#\s*本段麻烦|发生什么[：:]",
          "AI 轨的「正文」是分镜剧本，不是 factory 单集文学稿"),
        L("L5 H3 投喂稿", r"H3|投喂|six|prompt",
          r"subject_definitions|retention_analysis|<Picture\s*1>|六段式|overall_soundscape",
          "喂生成器的最终文本"),
        L("L6 图槽/资产契约", r"资产|图槽|manifest|assets|参考图",
          r"图槽|槽位|Ref2VA|资产清单|asset_manifest|<Subject\s*\d+>",
          "Ref2VA 槽位一次钉死，缺了会在生成时临时决定 → 脸崩"),
        L("L7 机检/验片台账", r"机检|台账|交付说明|体检|验收|qc|report",
          r"RESULT_RED|0红|机检台账|校验记录|验片|闸门|PASS|FAIL",
          "写完没检 = 不知道自己写了什么"),
    ],
    "live": [
        L("L1 选题 / 一句话梗概", r"立项|选题|梗概|brief",
          r"一句话[：:]|选题[：:]|核心冲突[：:]|电梯演讲",
          "种子不行，长出来的树也好不到哪儿去"),
        L("L2 全剧大纲（结构+回合+卡点）", r"大纲|结构|outline",
          r"付费墙|卡点|单元链|往返回合|第[一二三四]幕|起承转合",
          "大纲 = 剧本一半工作量；没大纲动笔 = 闭着眼睛开车"),
        L("L3 人物（小传/人物圣经）", r"人物|角色|character|bible",
          r"人物小传|人物圣经|character-bible|深层动机|人物关系[：:]",
          "角色得先活起来，否则台词全是同一个腔调"),
        L("L4 分集规划 + 连续性台账", r"分集|台账|ledger|集卡",
          r"每集一句话|伏笔账|人物账|道具状态账|世界观规则账|###\s*EP\d+|无台账不开写",
          "factory 硬规则：无台账不开写"),
        L("L5 分场大纲（独立施工图）", r"分场|场次|breakdown",
          r"【场\s*\d|【冲突目标】|场次编排|线索交织|悬念设置|结构比例",
          "剧本正文前的最后一道工序，六要点逐场过一遍"),
        L("L6 单集正文", r"EP\d+|单集|第\d+集|剧本",
          r"\[场景\][：:]|\[人物\][：:]|^\s*△\s",
          "500~800 字/集，第一集可到 1000 字"),
        L("L7 精修与机检记录", r"精修|机检|医生|qc|台账",
          r"台词七维|问题卡|E1~E26|RESULT_RED|机检记录|validate_episode",
          "写完没精修没机检，等于交初稿"),
    ],
}

# 轨判定：先看 H3 硬特征，再看 factory 正文体例。都不像 → 不硬判。
AI_SIGNALS = [r"subject_definitions", r"retention_analysis", r"<Picture\s*1>",
              r"六段式", r"Ref2VA", r"10s/段", r"段\s*×\s*10s", r"H3\s*投喂"]
# 151：轨特征只认「体例标记」，不认「方法论词」。
# 原来把 付费墙 / validate_episode / 每集N字 也算真人轨特征，可这些词
# 在 AI 轨项目的方法论笔记里同样会出现 → 假「轨混淆」。删掉，只留三个真标记。
LIVE_SIGNALS = [r"\[场景\][：:]", r"\[人物\][：:]", r"^\s*△\s"]


def detect_track(files_text):
    blob = "\n".join(files_text)
    ai_hit = sum(1 for p in AI_SIGNALS if re.search(p, blob, re.M | re.I))
    live_hit = sum(1 for p in LIVE_SIGNALS if re.search(p, blob, re.M | re.I))
    if ai_hit >= 2 and ai_hit > live_hit:
        return "ai", ai_hit, live_hit
    if live_hit >= 2 and live_hit > ai_hit:
        return "live", ai_hit, live_hit
    if ai_hit > live_hit:
        return "ai", ai_hit, live_hit
    if live_hit > ai_hit:
        return "live", ai_hit, live_hit
    return "unknown", ai_hit, live_hit


def layer_present(layer, fnames, bodies):
    """双指纹：文件名命中 OR 内容命中。返回 (bool, 证据串)

    147：评审/检查类文档是对别人稿子打分，不是本项目自己产出的层；
    文件名与内容两条通道都要排除，否则评审卡里引用的 `### EP01` 会再次把 L2 点亮。
    """
    for f in fnames:
        if NEG_FN_RE.search(f):
            continue
        if re.search(layer["fn"], f, re.I):
            return True, "文件名 `%s`" % f
    for f, body in bodies.items():
        if NEG_FN_RE.search(f) or ARCHIVE_RE.search(f):
            continue
        m = re.search(layer["body"], body, re.M | re.I)
        if m:
            return True, "`%s` 命中 %s" % (f, m.group(0)[:24])
    return False, ""


# ---------------------------------------------------------------------------
# 判据
# ---------------------------------------------------------------------------
def _effective_blob(bodies):
    """只拼「现行产物」文本。147/148：评审卡与废稿里的字不能当本项目证据。"""
    return "\n".join(v for k, v in bodies.items()
                     if not NEG_FN_RE.search(k) and not ARCHIVE_RE.search(k))


def check_y1_order(track, present, names):
    """Y1 流程越级：最高层已产出，但上游有层没产出。

    分级（安全侧）：缺 1~2 层 = 黄（提醒补）；缺 >=3 层 = 红（跨太多层）。
    理由：短剧项目常有不写正式人物小传的做法，硬判红会误杀；
    但连大纲+分集+分场全跳、直接交正文，等于闭眼开车，必须拦。
    """
    highest = max([i for i, p in enumerate(present) if p] or [-1])
    if highest < 1:
        return
    miss = [i for i in range(highest) if not present[i]]
    if not miss:
        return
    desc = "、".join(names[i] for i in miss)
    if len(miss) >= 3:
        add_red("[Y1] 已产出 %s，但上游连缺 %d 层（%s）—— 跨层太多，"
                "等于没画图纸就施工。先补齐上游再往下写。"
                % (names[highest], len(miss), desc))
    else:
        add_yellow("[Y1] 已产出 %s，但上游缺 %d 层（%s）：%s"
                   % (names[highest], len(miss), desc,
                      "；".join(TRACKS[track][i]["why"] for i in miss)))


def check_y2_breakdown(track, bodies, fnames, present, idx):
    """Y2 分场/分段表必须是**独立产物**，且逐场有五要素。

    核心（本轮最值钱）：分场决策如果只内嵌在分镜剧本/正文头部，
    改稿时无法「先改场次、再改正文」—— 那就不是工序，只是注记。
    """
    bfield = 4 if track == "live" else 2
    # 独立产物 = 有专门文件名 或 有独立文件含【场/拆段表】
    independent = False
    src = ""
    for f in fnames:
        if re.search(TRACKS[track][bfield]["fn"], f, re.I):
            independent, src = True, f
            break
    if not independent:
        for f, body in bodies.items():
            if NEG_FN_RE.search(f) or ARCHIVE_RE.search(f):
                continue
            if (re.search(r"【场\s*\d|【冲突目标】|拆段表", body)
                    and not re.search(r"###\s*S\d+|\[场景\][：:]|subject_definitions", body)):
                independent, src = True, f
                break

    if not independent:
        # 内嵌证据：分镜剧本/正文里有分场信息，但没有独立文件
        embedded = any(re.search(r"#\s*本段麻烦|15\s*秒四挡|【冲突目标】|分场", b)
                       for f, b in bodies.items()
                       if not NEG_FN_RE.search(f) and not ARCHIVE_RE.search(f))
        if embedded:
            add_yellow("[Y2] 分场/分段决策**内嵌在正文里**（有 `# 本段麻烦` / 四挡推进等注记），"
                       "但没有独立场次表文件 —— 这不是一道工序，改稿时无法先改场次再改正文。"
                       "补一份独立《分场/分段表》并挂进主链。")
        else:
            add_yellow("[Y2] 缺独立《分场/分段表》产物：%s"
                       % TRACKS[track][bfield]["why"])
        return

    # 有独立产物 → 逐场查五要素
    text = bodies.get(src, "")
    if not text:
        for f, body in bodies.items():
            if src in f or f in src:
                text = body
                break
    # 149a：《一页宋纸》形态 —— 独立产物不是「一个文件」，是一个 `分段/` 目录，
    # 每段一个 `SEG01_xxx.md`。只看命中的第一份就会误报「解析不到任何段块」。
    if re.search(r"SEG\d+", src, re.I) or "/分段/" in src:
        segdir = os.path.dirname(src)
        parts = [v for k, v in bodies.items()
                 if os.path.dirname(k) == segdir and re.search(r"SEG\d+", k, re.I)]
        if len(parts) > 1:
            text = "\n".join(parts)
    # 分块只按【场】；「拆段表」是分场表的下级结构，不能平级拿五要素去要求它。
    # 2026-11-08 真项目反证归因：初版把 `段01 · 10s` 也当场次块 → 补了正确场次表
    # 反而报 Y2b 误报。层级搞混比漏报更贵（§13.5）。
    blocks = re.split(r"(?=【场\s*\d)", text, flags=re.M)
    blocks = [b for b in blocks if re.search(r"【场\s*\d", b)]
    if not blocks:
        # 降级：没有【场】块时，才按「段」块判「段三要素」
        # 149：本机分段体例有两种 —— `段01 · 10s` 与 `SEG01_` / `第【01】集`。
        # 只认前者会把《一页宋纸》这类 SEG 体例的现行拆段表判成「解析不到」。
        # 149b：本机标题是 Markdown 的 `# SEG01 · 00–10s · 最后一天`，
        # 行首有 `# ` 且秒位写成 `00–10s`。原正则要求行首直接 `SEG01 · 10s` → 全漏。
        HEAD = r"^\s*(?:#{1,3}\s*)?(?:段|SEG)\d+\s*[·_：:\-]|^\s*第【?\d+】?集"
        segs = re.split(r"(?=%s)" % HEAD, text, flags=re.M)
        segs = [s for s in segs if re.search(HEAD, s, re.M)]
        if not segs:
            add_yellow("[Y2b] `%s` 里解析不到任何场次/段块（需要 `【场 12-3】` / "
                       "`段01 · 15s` / `# SEG01 · 00–10s` 格式）" % src)
            return
        bad = []
        for n, b in enumerate(segs, 1):
            # 149c：本机段三要素写法是 `duration / 本段推进·功能 / 段尾问题`
            miss = [label for label, pat in
                    [("时长", r"\d+\s*s|\d+\s*秒|duration"),
                     ("功能", r"功能|本段推进|story job"),
                     ("段缝", r"段缝|断章|卡点|段尾问题|下一段|钩子")]
                    if not re.search(pat, b, re.I)]
            if miss:
                bad.append("第%d段缺 %s" % (n, "/".join(miss)))
        if bad:
            add_yellow("[Y2b] 拆段表逐段三要素不全（共 %d 段）：%s"
                       % (len(segs), "；".join(bad[:6])))
        return
    REQUIRED = [("冲突目标", r"冲突目标|谁要什么"), ("空间/固定物", r"空间|固定物|场景"),
                ("入场状态", r"入场状态|起始态"), ("出场状态", r"出场状态|结束态"),
                ("时长预算", r"时长预算|\d+\s*s|\d+\s*秒")]
    bad = []
    for n, b in enumerate(blocks, 1):
        miss = [label for label, pat in REQUIRED if not re.search(pat, b)]
        if miss:
            bad.append("第%d场缺 %s" % (n, "/".join(miss)))
    if bad:
        add_yellow("[Y2b] 独立场次表逐场五要素不全（共 %d 场）：%s"
                   % (len(blocks), "；".join(bad[:6])))


# 可退化词表（模块级，便于双向反向验证：清空后必须漏得掉）
LEDGER_PATS = [r"伏笔账", r"人物账", r"道具状态账", r"台账", r"段缝", r"态帧桥",
               r"槽位写死", r"continuity", r"代价台账", r"悬置链"]
QC_PATS = r"RESULT_RED|0红|机检台账|校验记录|验片|闸门|PASS|FAIL|机检记录"
# 150：补本机常见写法 `> 一句话设定：**…**` / `一句话梗概` / `核心设定：`
LOGLINE_PATS = (r"一句话[：:*]|一句话设定|一句话故事|一句话梗概|"
                r"logline|核心概念[：:]|核心设定[：:]")


def check_y3_logline(bodies):
    """Y3 一句话梗概：所有层的共同种子。"""
    blob = _effective_blob(bodies)
    if not re.search(LOGLINE_PATS, blob, re.I):
        add_yellow("[Y3] 项目里找不到「一句话梗概」—— 外部八步把它当种子："
                   "「连一句话都憋不出来，后面的事基本就不用干了」。"
                   "补一行 `一句话：<谁><在什么背景下><要干什么>`。")


def check_y4_ledger(bodies, present, highest, track):
    """Y4 无台账不开写（factory 硬规则），AI 轨等价物 = 图槽/段缝状态锁。"""
    if highest < 3:
        return
    blob = _effective_blob(bodies)
    if not any(re.search(p, blob, re.I) for p in LEDGER_PATS):
        add_yellow("[Y4] 已有正文/分镜层，但全项目找不到连续性台账或等价物"
                   "（伏笔账/道具状态账/段缝态帧桥/图槽锁）—— 违反「无台账不开写」。")


def check_y5_qc(bodies, present, highest):
    """Y5 写完未检。

    153：原写法大小写敏感，而 `layer_present` 判 L7 用的是 `re.M | re.I`。
    结果同一份 HTML 里的小写 `pass`（"表演门禁 0 红 / check_h3 0 红"）
    被 L7 认成「有机检台账」，却被 Y5 判成「写完没检」—— **自己跟自己打架**。
    统一为 re.I，两层共用同一份证据。
    """
    if highest < 4:
        return
    blob = _effective_blob(bodies)
    if not re.search(QC_PATS, blob, re.I):
        add_yellow("[Y5] 已产出高层交付物，但找不到任何机检/验片记录 —— "
                   "写完没检 = 不知道自己写了什么。")


def check_y7_track_mix(bodies, ai_hit, live_hit):
    """Y7 轨混淆 —— 154：只判「同一份文件内」混体例，不判跨文件分层。

    原判据把全项目特征数一加：AI 6 / 真人 3 → 报「轨混淆」。
    但《一页宋纸》《一畦春》是 **正文层用 factory `[场景]：` + 投喂层用 H3**，
    这恰恰是第四十五轮刚立的「分层纪律」，是合法分层不是混淆。
    → 把粒度从「项目」收到「单文件」：只有同一份文档里两层体例打架才报。
    """
    mixed = []
    for f, b in bodies.items():
        if NEG_FN_RE.search(f) or ARCHIVE_RE.search(f):
            continue
        a = sum(1 for p in AI_SIGNALS if re.search(p, b, re.M | re.I))
        l = sum(1 for p in LIVE_SIGNALS if re.search(p, b, re.M | re.I))
        if a >= 1 and l >= 1:
            mixed.append(f)
    if mixed:
        add_yellow("[Y7] **同一份文件**里同时出现 AI 轨与真人轨体例标记（%s）—— "
                   "两层文档混写在一份里，改稿时无法只改其中一层。"
                   "拆成「正文层 / 投喂层」两份文件；跨文件分层是合法的，不判。"
                   % "、".join(mixed[:3]))


def collect(project):
    """只读扫描项目目录（不递归进 _内部_ 之外的深层；最多 200 个文本）。"""
    fnames, bodies = [], {}
    if os.path.isfile(project):
        fnames = [os.path.basename(project)]
        try:
            bodies[fnames[0]] = open(project, encoding="utf-8", errors="ignore").read()
        except Exception as e:
            bodies[fnames[0]] = ""
        return fnames, bodies
    for root, dirs, files in os.walk(project):
        if len(bodies) >= 200:
            break
        for f in files:
            if not f.lower().endswith((".md", ".txt", ".json", ".yaml", ".csv",
                                      ".html", ".log")):
                continue
            p = os.path.join(root, f)
            rel = os.path.relpath(p, project).replace("\\", "/")
            # 148：废稿 / 备份 / 模板 / 参考资料不是现行产物，读进来会把「缺层」洗成「有层」
            if ARCHIVE_RE.search(rel):
                continue
            fnames.append(rel)
            try:
                bodies[rel] = open(p, encoding="utf-8", errors="ignore").read()
            except Exception:
                bodies[rel] = ""
    return fnames, bodies


def scan(project, track="auto", quiet=False):
    RED.clear(); YELLOW.clear(); NOTES.clear()
    if not os.path.exists(project):
        print("🛑 路径不存在：%s" % project)
        return 2
    fnames, bodies = collect(project)
    if not fnames:
        print("⏭ 不是项目：目录下没有任何 .md/.txt/.json 文本产物 —— 不硬判")
        return 2
    blob = _effective_blob(bodies)
    # 样例碎片守卫：单个文件且既不像项目（无层结构）也不声明集数 → 不硬判
    detected, ai_hit, live_hit = detect_track([blob])
    if len(fnames) < 2 and not re.search(r"全季集数|共\s*\d+\s*集|项目|立项", blob):
        print("⏭ 单文件样例/碎片，不是项目目录 —— 流程顺序机检不硬判（退 2）")
        return 2
    # 152：工程资产 / 试片 / 部署 / 实验库不是剧本生产项目，硬判七层必然误报。
    # 《AI漫剧_工程资产》208 份文件里根本没有「全季分集」这一层，报缺分集是拿错尺子。
    if (track == "auto" and os.path.isdir(project)
            and NON_SCRIPT_PROJECT_RE.search(os.path.basename(os.path.normpath(project)))):
        print("⏭ 工程资产/试片/部署库，不是剧本生产项目 —— 不硬判（退 2）；"
              "确需检查请显式 --track ai|live")
        return 2
    if track == "auto":
        track = detected
    if track not in ("ai", "live"):
        print("⏭ 无法判定轨道（AI 漫剧 %d / 真人短剧 %d 特征都不足）—— "
              "请显式 --track ai|live，不硬判" % (ai_hit, live_hit))
        return 2

    names = [x["name"] for x in TRACKS[track]]
    present, evs = [], []
    for layer in TRACKS[track]:
        ok, ev = layer_present(layer, fnames, bodies)
        present.append(ok); evs.append(ev)

    if not quiet:
        print("轨道：%s（AI特征 %d / 真人特征 %d）｜文件 %d 份"
              % ("AI 漫剧" if track == "ai" else "真人短剧", ai_hit, live_hit, len(fnames)))
        for i, n in enumerate(names):
            print("  %s %-32s %s" % ("✔" if present[i] else "✘", n, evs[i][:46]))
        print()

    highest = max([i for i, p in enumerate(present) if p] or [-1])
    check_y1_order(track, present, names)
    check_y2_breakdown(track, bodies, fnames, present, None)
    check_y3_logline(bodies)
    check_y4_ledger(bodies, present, highest, track)
    check_y5_qc(bodies, present, highest)
    check_y7_track_mix(bodies, ai_hit, live_hit)

    for s in RED:
        if not quiet:
            print("🔴 " + s)
    for s in YELLOW:
        if not quiet:
            print("🟡 " + s)
    if not quiet:
        print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(RED), len(YELLOW)))
    return 1 if RED else 0


# ---------------------------------------------------------------------------
# 自检：好稿要全绿，坏稿要能抓，词表退化要漏得掉（双向反向验证）
# ---------------------------------------------------------------------------
def _mkproj(spec):
    d = tempfile.mkdtemp(prefix="flowchk_")
    for name, content in spec.items():
        p = os.path.join(d, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
    return d

GOOD_AI = {
    "01_立项包.md": "一句话：现代修复师穿成待罪女官，三日内验明经卷是假的。\n"
                    "五问卡：谁/要什么/卡在哪/怎么翻/钩子。\n全季集数: 12\n规格：9:16 / 10s一段\n",
    "02_分集大纲.md": "全季集数: 12\n### EP01 — 未干的印\n【钩子】L4 认知颠覆\n"
                     "### EP02 — 换纸\n【钩子】L3 意外\n",
    "03_分场分段表.md": "【场 1-1】验物房 / 夜 / 沈砚 · 裴恕\n"
                      "【冲突目标】沈砚要证明印泥未干；裴恕要她认罪\n"
                      "【空间】验台在中央，门在左\n【入场状态】她在门口，他在案后\n"
                      "【出场状态】她退到验台前，他站起来了\n【时长预算】25秒 → 拆2段\n"
                      "拆段表：段01 · 15s · 功能：立规矩\n",
    "04_EP01_分镜剧本.md": "### S01 · 00:00–00:10\n# 本段麻烦: 印泥还在洇\n# 语者: S1 沈砚\n"
                          "- **发生什么**：两根指腹压住卷角\n",
    "05_EP01_H3六段式投喂稿.md": "subject_definitions:\n <Picture 1> 上段尾帧\n"
                               "retention_analysis:\n overall_soundscape:\n 六段式\n",
    "06_资产清单.md": "Ref2VA 图槽：9 槽位写死，<Subject 1> 恒挂\n资产清单.json\n",
    "07_机检台账.md": "RESULT_RED=0 RESULT_YELLOW=0\n机检台账：闸门全绿\n"
                    "段缝：双锚；态帧桥；代价台账\n",
}


def selftest():
    import shutil
    cases = []

    def run(label, spec, track, want_min_yellow=0, want_red=False):
        d = _mkproj(spec)
        RED.clear(); YELLOW.clear(); NOTES.clear()
        rc = scan(d, track=track, quiet=True)
        ok = (not want_red or len(RED) > 0) and len(YELLOW) >= want_min_yellow
        if want_min_yellow == 0 and want_red is False:
            ok = (rc == 0 and len(RED) == 0 and len(YELLOW) == 0)
        cases.append((label, ok, "红%d 黄%d rc=%d" % (len(RED), len(YELLOW), rc)))
        shutil.rmtree(d, ignore_errors=True)

    # 1 好项目：七层齐 + 独立场次表 + 一句话 + 台账 + 机检 → 全绿
    run("S1 完整 AI 轨好项目", GOOD_AI, "ai", 0, False)

    # 2 分场内嵌在分镜剧本里（真《墨未干》形态）→ 报 Y2
    s = dict(GOOD_AI); del s["03_分场分段表.md"]
    run("S2 分场内嵌无独立产物", s, "ai", 1, False)

    # 3 跨层：只有 H3 投喂稿 + 机检，立项/分集/分场/分镜/资产全缺 → 红
    run("S3 跨层越级(缺>=3层)",
        {"x_H3.md": GOOD_AI["05_EP01_H3六段式投喂稿.md"],
         "x_qc.md": GOOD_AI["07_机检台账.md"]}, "ai", 1, True)

    # 4 独立场次表逐场要素不全 → 报 Y2b
    s = dict(GOOD_AI)
    s["03_分场分段表.md"] = "【场 1-1】验物房\n【冲突目标】她要验卷\n"  # 缺空间/入场/出场/时长
    run("S4 场次表五要素不全", s, "ai", 1, False)

    # 5 缺一句话梗概 → 报 Y3
    s = dict(GOOD_AI); s["01_立项包.md"] = "五问卡：谁/要什么/卡在哪\n全季集数: 12\n规格：9:16\n"
    run("S5 缺一句话梗概", s, "ai", 1, False)

    # 6 写完未检 → 报 Y5
    s = dict(GOOD_AI); del s["07_机检台账.md"]
    run("S6 写完未检", s, "ai", 1, False)

    # 7 无台账 → 报 Y4
    s = dict(GOOD_AI)
    s["07_机检台账.md"] = "RESULT_RED=0\n校验记录：全绿\n"  # 不留「台账」二字
    s["06_资产清单.md"] = "Ref2VA 图槽：9\n"
    s["01_立项包.md"] = "一句话：修复师验卷。\n五问卡：五问\n全季集数: 12\n规格：9:16\n"
    s["03_分场分段表.md"] = s["03_分场分段表.md"].replace("拆段表：段01 · 15s · 功能：立规矩\n", "")
    run("S7 无连续性台账", s, "ai", 1, False)

    # 8 体例不匹配：单文件样例 → 退 2 不硬判
    d = tempfile.mkdtemp(prefix="flowchk_")
    with open(os.path.join(d, "sample.md"), "w", encoding="utf-8") as f:
        f.write("[场景]：内景·房·夜\n[人物]：甲\n△ 甲推门。\n")
    RED.clear(); YELLOW.clear(); NOTES.clear()
    rc = scan(d, track="auto", quiet=True)
    cases.append(("S8 单文件样例不硬判", rc == 2, "rc=%d" % rc))
    shutil.rmtree(d, ignore_errors=True)

    # 9 真人轨：完整七层 → 全绿
    GOOD_LIVE = {
        "01_选题.md": "一句话：落魄厨师逆袭米其林主厨。\n选题：都市美食\n",
        "02_全剧大纲.md": "付费墙三级卡点；单元链；往返回合表；第一幕 1-15 集\n",
        "03_人物小传.md": "人物小传：林小满，深层动机：证明父亲没错\n人物关系：\n",
        "04_分集台账.md": "每集一句话\n伏笔账\n人物账\n道具状态账\n### EP01 退婚\n",
        "05_分场大纲.md": "【场 1-1】会所\n【冲突目标】她要退婚；他要她跪\n【空间】沙发在中央\n"
                        "【入场状态】她在门口\n【出场状态】她退到门边\n【时长预算】30秒\n"
                        "场次编排 线索交织 悬念设置 结构比例\n",
        "06_EP01_剧本.md": "[场景]：内景·会所·夜\n[人物]：甲、乙\n△ 甲把杯子放下。\n",
        "07_机检台账.md": "台词七维 问题卡 E1~E26 RESULT_RED=0 机检记录\n",
    }
    run("S9 完整真人轨好项目", GOOD_LIVE, "live", 0, False)

    # ---- 以下 11 项全部来自 2026-11-08 真稿归因（147–154），不是自己造的顺判据样本 ----
    # 10 归档废稿不充当现行产物（148）：《一页宋纸》`_废弃_旧版/` 形态
    s = dict(GOOD_AI); del s["03_分场分段表.md"]
    s["_废弃_旧版/03_分场分段表.md"] = GOOD_AI["03_分场分段表.md"]
    run("S10 废稿不算现行分场表", s, "ai", 1, False)

    # 11 评审卡不算分集（147）：《墨未干》`05_外部大纲评审卡.md` 形态
    s = dict(GOOD_AI); del s["02_分集大纲.md"]
    s["01_立项包.md"] = "一句话：修复师验卷。\n五问卡：五问\n规格：9:16\n"
    s["05_外部大纲评审卡.md"] = "本卡不是创作动作，用来评审外部工具的稿子。\n### EP01 参考\n"
    run("S11 评审卡不算分集", s, "ai", 1, False)

    # 12 一句话设定不误报（150）：《一畦春》立项包第 5 行形态
    s = dict(GOOD_AI)
    s["01_立项包.md"] = s["01_立项包.md"].replace("一句话：", "> 一句话设定：**")
    run("S12 一句话设定不误报", s, "ai", 0, False)

    # 13 双变量退化（§13.6）：注入缺陷要能报 + 清空特征词表后判据必须失效。
    # 「全绿」不是判据可靠的证据，「能变黄且退化为漏」才是。
    s = dict(GOOD_AI); del s["03_分场分段表.md"]
    d = _mkproj(s)
    RED.clear(); YELLOW.clear(); NOTES.clear()
    scan(d, track="auto", quiet=True)
    y_injected = len(YELLOW)
    _a, _l = AI_SIGNALS[:], LIVE_SIGNALS[:]
    AI_SIGNALS[:] = []; LIVE_SIGNALS[:] = []
    RED.clear(); YELLOW.clear(); NOTES.clear()
    rc_degrade = scan(d, track="auto", quiet=True)
    AI_SIGNALS[:] = _a; LIVE_SIGNALS[:] = _l
    cases.append(("S13 双变量退化(注入+清词表)",
                  y_injected >= 1 and rc_degrade == 2,
                  "注入黄%d / 退化rc=%d" % (y_injected, rc_degrade)))
    shutil.rmtree(d, ignore_errors=True)

    # 14 方法论引用不触发轨混淆（151）
    s = dict(GOOD_AI)
    s["08_方法论笔记.md"] = "付费墙三级卡点；validate_episode.py；每集 600 字\n"
    run("S14 方法论词不触发轨混淆", s, "ai", 0, False)

    # 15 工程资产库准入守卫（152）：《AI漫剧_工程资产》208 份文件形态
    d = tempfile.mkdtemp(prefix="flowchk_")
    sub = os.path.join(d, "AI漫剧_工程资产")
    os.makedirs(sub, exist_ok=True)
    with open(os.path.join(sub, "03b_S01分镜表.csv"), "w", encoding="utf-8") as f:
        f.write(GOOD_AI["04_EP01_分镜剧本.md"] + "\n"
                + GOOD_AI["05_EP01_H3六段式投喂稿.md"])
    RED.clear(); YELLOW.clear(); NOTES.clear()
    rc = scan(sub, track="auto", quiet=True)
    cases.append(("S15 工程资产库不硬判", rc == 2, "rc=%d" % rc))
    shutil.rmtree(d, ignore_errors=True)

    # 16 SEG 体例拆段表可解析（149）：《一页宋纸》`SEG01_最后一天.md` 形态
    s = dict(GOOD_AI)
    s["03_分场分段表.md"] = ("SEG01_最后一天 · 10s · 功能：立规矩 · 段缝：断章\n"
                            "SEG02_登记卡 · 10s · 功能：交锋 · 段缝：卡点\n")
    run("S16 SEG体例拆段表可解析", s, "ai", 0, False)

    # 17 分段目录（一段一文件）可解析（149a/b/c）：《一页宋纸》`分段/SEG01..12` 形态
    s = dict(GOOD_AI); del s["03_分场分段表.md"]
    for i in (1, 2):
        s["04_EP01_投喂/分段/SEG%02d_xxx.md" % i] = (
            "# SEG%02d · %d0–%d0s · 第%d段\n" % (i, i - 1, i, i)
            + "**duration**：10.0\n**本段推进**\n- 功能：世界异常\n"
              "- 段尾问题：她敢吗\n")
    run("S17 SEG分段目录可解析", s, "ai", 0, False)

    # 18 小写 pass 算机检记录（153）：两层共用同一份证据，不能自相矛盾
    s = dict(GOOD_AI)
    s["07_机检台账.md"] = ('<span class="pass">表演门禁 0 红</span>\n'
                          '<span class="pass">check_h3 0 红</span>\n段缝：双锚\n')
    run("S18 小写pass算机检记录", s, "ai", 0, False)

    # 19 跨文件分层合法，不报轨混淆（154）
    s = dict(GOOD_AI)
    s["08_正文层.md"] = "[场景]：内景·验物房·夜\n[人物]：沈砚、裴恕\n△ 沈砚把卷角压住。\n"
    run("S19 跨文件分层不报混淆", s, "ai", 0, False)

    # 20 同一份文件里两层体例打架 → 报 Y7（154 反向）
    s = dict(GOOD_AI)
    s["05_EP01_H3六段式投喂稿.md"] += "\n[场景]：内景·验物房·夜\n△ 沈砚把卷角压住。\n"
    run("S20 同文件混体例报Y7", s, "ai", 1, False)

    passed = sum(1 for _, ok, _ in cases if ok)
    for label, ok, detail in cases:
        print("  %s %-26s %s" % ("PASS" if ok else "FAIL", label, detail))
    print("SELFTEST %d/%d" % (passed, len(cases)))
    return 0 if passed == len(cases) else 1


def main():
    ap = argparse.ArgumentParser(description="流程顺序机检（项目级）")
    ap.add_argument("project", nargs="?", help="项目目录")
    ap.add_argument("--track", default="auto", choices=["auto", "live", "ai"])
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.project:
        ap.print_help()
        return 2
    return scan(a.project, track=a.track)


if __name__ == "__main__":
    sys.exit(main())
