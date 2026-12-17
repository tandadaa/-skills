#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""脚本行级机检.py —— 「写法层」门禁：认知起点 · 场景标��� · 括号载体 · 独白 · 落地性

为什么要有这个（2026-11-08 第四十五轮）
----------------------------------------
本机已有三层检查器，各管一段，**中间没接上**：

    check_script.py        剧本层内容层（规则 A~F：情绪副词/动作偏薄/细节薄/套路 tell/解释性台词）
    分镜可拍机检.py        分镜层可拍摄性（D1~D8：这句能不能拍）
    check_h3.py            H3 投喂稿格式层（六段式/镜头骨架）

**唯独没人判「写法层」** —— 也就是"这一行剧本本身合不合格"：
    - 场景标题写全了没有（内外景 / 地点 / 时间，缺一后面全乱）
    - 观众第一次看到这个人时，看不看得到他在干什么
    - 人物前史有没有在正文里建立过，还是编剧默认观众知道（**上帝视角**）
    - 括号提示是不是只剩情绪词，演员接不住
    - 是不是一个人连说一大段（工业规范：长独白拖节奏）
    - 物理场(换地方)是不是多到拍不出来（落地性：每加一场 ≈ 多一天拍摄）
      ⚠️ 这是**物理场**，不是叙事场。叙事场(节奏单位，5–10/集)由 场级机检.py 的 G1 查（§184）

这些不是"内容好不好看"的问题，是**格式与逻辑契约**的问题 ——
拍不出来、看不懂、演员演不动，与写得好不好无关。

六条规则
--------
X1 场景标三要素缺失   场景行缺「内/外景」或「时间」                     → 黄
X2 上帝视角·前情锚定  台词指代观众不可能知道的前史，正文前文无锚点     → 黄
X3 括号只剩情绪       括号内无动作/画面载体，只剩情绪或态度词          → 黄
X4 单人长独白         同一人连续 ≥4 句且合计 ≥60 字                     → 黄
X5 物理场数超档位预算 物理场(换地方)超上限（标准/漫剧 2，长档 3）        → 黄
X6 首次出场无动作     角色首次出现即台词，之前正文无任何建立性动作      → 黄

工业规范对照（来源见 references/创作技巧_续学五十五_脚本行级写法与改稿手法_实战校准.md）
------------------------------------------------------------------------------
- X1 ← 场景标题三要素（INT./EXT. + 地点 + 时间）
- X2 ← 红果官方编剧教程 08「上帝视角」：编剧知道前史，观众从正文第一行才知道
- X3 ← 工业剧本格式：括号提示**不承载情绪方向**，只承载交付方式
- X4 ← 工业剧本格式：长 monologues 拖节奏
- X5 ← 红果官方编剧教程 08「经济账」：每增一场景 ≈ 多一天拍摄
- X6 ← 红果官方编剧教程 08「观众认知起点」＋ 工业规范首次出场大写标身份

用法
----
    python 脚本行级机检.py <单集剧本.md> [更多...]
    python 脚本行级机检.py --selftest
退出码：0=0红0黄  1=有红或黄  2=用法错误/体例不匹配
输出末行：RESULT_RED=N RESULT_YELLOW=M

体例
----
主吃 **factory 单集剧本体例**：
    `[场景]：内景·顶级私人会所·夜`
    `陈峰（吐出烟圈｜嗤笑）：跪下！……`     ← 角色（画面词｜语气词）：台词
    `△ 特写：点燃的雪茄狠狠摁在林辰洗得发白的衣领上。`  ← 动作行
    `△ 四名保镖暴起扑上，林辰反手抓住领头手腕顺势一拧。`
体例不匹配（解析不到场景行）→ 明确报「体例不匹配」并退 2，**不硬判**。
（教训来自通用层 §13.5：判据的方向性错误——把合规判成违规——比漏报更贵。）

启发式门禁，非完美检测器；红项必须修，黄项建议修。
"""
import os
import re
import sys

RED, YELLOW = [], []


def add_red(s):
    RED.append(s)


def add_yellow(s):
    YELLOW.append(s)


# ── 体例解析 ────────────────────────────────────────────────────────────
SCENE_RE = re.compile(
    r"^\s*[【\[]\s*场景\s*[】\]]\s*[:：]\s*(.+?)\s*$"
)
# 台词行：角色名（可选括号提示）：台词内容。角色名 2~6 个汉字/字母
DIALOG_RE = re.compile(
    r"^\s*([^\s#\-*【\[（(：:]{1,8})\s*(?:[（(]([^）)]*)[）)])?\s*[:：]\s*(.+?)\s*$"
)
ACTION_RE = re.compile(r"^\s*△\s*(.+?)\s*$")


def parse_script(text):
    """解析 factory 单集剧本体例，返回 (scenes, lines)

    scenes: [(行号, 场景行原文)]
    lines : [(行号, kind, payload)]
            kind ∈ {"action", "dialog", "other"}
            payload: action → 动作文本
                    dialog → (角色名, 括号提示 or "", 台词文本)
    """
    scenes, lines = [], []
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip():
            continue
        m = SCENE_RE.match(line)
        if m:
            scenes.append((i, m.group(1).strip()))
            lines.append((i, "other", {"raw": line}))
            continue
        m = ACTION_RE.match(line)
        if m:
            lines.append((i, "action", {"text": m.group(1).strip()}))
            continue
        m = DIALOG_RE.match(line)
        if m:
            name, paren, said = m.group(1), m.group(2) or "", m.group(3).strip()
            # 角色名需像人名：不含标点、长度 1~8
            if name and not re.search(r"[。，、；：？！“”‘’（）()\[\]【】<>—…·]", name):
                lines.append((i, "dialog", {"name": name, "paren": paren, "said": said}))
                continue
        lines.append((i, "other", {"raw": line}))
    return scenes, lines


# ── 词表 ────────────────────────────────────────────────────────────────
# X1：场景标题三要素
INT_EXT_TOKENS = ["内景", "外景", "内外景", "内", "外", "INT", "EXT", "INT./EXT"]
TIME_TOKENS = ["日", "夜", "白天", "黄昏", "清晨", "早晨", "凌晨", "傍晚", "深夜",
               "午后", "正午", "午夜", "DAY", "NIGHT", "DAWN", "DUSK", "MORNING",
               "LATER", "CONTINUOUS"]
# X2：关系型前情指代（**假设观众已知**这一类才会触发上帝视角）
# ⚠️ 2026-11-08 归因修正：初版把「三年前/当年」也算引用型，误报 factory 好稿
#   「三年前你陈家跪着求我救命」—— 那一句**本身就是前情的交代**，不是引用。
#   区分：引用型 = 预设「你我之间已经有过这件事」（你答应过／那次／我们之间）；
#   交代型 = 这句正在把事情讲出来（三年前 X）→ 观众当场知道，不报。
BACKREF_TOKENS = ["你答应过", "我说过", "你还记得", "还记得吗", "那件事",
                  "那次", "上次那", "我们之间", "老规矩", "你说过",
                  "你怎么答应", "答应我的"]
# 每类引用型的锚点：前文出现其中任一，才算观众有渠道知道
BACKREF_ANCHOR = {
    "你答应过": ["答应", "承诺", "字据", "婚约", "契约", "合同", "约"],
    "我说过": ["说过", "讲过", "提过", "说过要"],
    "你还记得": ["记得", "那次", "从前", "以前", "一直"],
    "还记得吗": ["记得", "那次", "从前", "以前", "一直"],
    "那件事": ["那件事", "当年", "那次", "从前", "以前", "一直"],
    "那次": ["那次", "当年", "那年", "从前", "以前", "记得"],
    "上次那": ["上次", "那回", "从前", "以前"],
    "我们之间": ["我们", "婚约", "三年", "从前", "以前", "一直"],
    "老规矩": ["老规矩", "规矩", "规矩是", "一向"],
    "你说过": ["说过", "讲过", "提过"],
    "你怎么答应": ["答应", "承诺", "婚约", "约"],
    "答应我的": ["答应", "承诺", "字据", "婚约", "约"],
}
# 通用锚点（任何引用型都接受：正文里出现过具体凭证/事件物证）
ANCHOR_TOKENS = ["字据", "婚约", "契约", "合同", "赌约", "条约", "欠条", "证据",
                 "卷宗", "验状", "令牌", "印记", "录音", "照片", "字据", "当票",
                 "包袱", "断指", "玉佩", "簪子", "木牌", "胶", "名单"]

# X3：纯情绪/态度词（没有动作载体）
# ⚠️ 2026-11-08 归因修正：本表必须与 TONE_WORDS（语气位）严格分开。
#   原因：初版把"冷笑"当纯情绪，但 CARRIER_TOKENS 里有"笑"，先剔载体词会把
#   "冷笑"剔成"冷"——顺序反了，好稿（冷笑）就误报。改为三步判定：
#   ①剔语气位 → ②命不命中情绪词 → ③剔情绪词后是否还有画面载体。
FEEL_WORDS = ["冷笑", "愤怒", "恼火", "高兴", "开心", "悲伤", "伤心",
              "难过", "绝望", "害怕", "恐惧", "紧张", "焦虑", "崩溃", "狂怒",
              "怒喝", "斥责", "嘲讽", "讥讽", "不屑", "轻蔑", "得意", "惊慌",
              "狂喜", "狂笑", "苦笑", "微笑", "玩味", "意味深长", "不悦",
              "不耐", "心软", "犹豫", "迟疑"]
# ⚠️ 2026-11-08 真稿归因修正：「嗤笑/讥诮/冷声/厉声」这类是**语气位**
#   （说这句话时的声音质感），不是纯情绪词 —— 工业规范允许括号承载交付方式。
#   初版把它们放在 FEEL_WORDS，factory 长档真稿「陈峰（嗤笑）」被判红/黄 → 误报。
#   现在移到 TONE_WORDS：只作为语气位，不触发 X3。
# 语气位词（承载"怎么说"，不是"说什么"，本身不算画面载体也不触发 X3）
TONE_WORDS = ["厉声", "冷声", "柔声", "轻声", "大声", "颤声", "嘶哑", "沙哑",
              "急声", "沉声", "低语", "呢喃", "气声", "高声", "哑声", "尖声",
              "闷声", "嗤笑", "讥诮", "冷笑声", "干笑", "强笑", "苦笑一声",
              "压低", "放轻", "一字一顿", "逐字", "越来越", "声音极低",
              "声音很低", "语速快", "语速慢", "快速", "缓慢", "低吼", "暴喝",
              "嗤之以鼻", "发颤"]
# 画面/动作载体词（括号里有这些 → 演员接得住，判据不报）
CARRIER_TOKENS = ["抱", "退", "前", "后", "抬", "低", "俯", "仰", "转", "握", "抓",
                  "推", "拉", "拍", "指", "按", "踩", "扔", "摔", "碎", "咬",
                  "咳", "笑", "哭", "喊", "叫", "吸", "吐", "吞", "顿", "停",
                  "挪", "端", "伸", "屈", "搓", "摸", "捏", "起", "站", "坐",
                  "跪", "倒", "跑", "走", "进", "入", "出", "摊", "举", "垂",
                  "眼睛", "手", "指", "肩", "身", "脸", "唇", "喉", "眉", "脚",
                  "头", "背", "腰", "膝", "眼", "目", "腮", "颌", "额", "掌", "臂",
                  "烟", "杯", "桌", "门", "窗", "纸", "刀", "碗", "灯", "令", "牌",
                  "褶", "绳", "链", "血", "泪",
                  # ⚠️ 2026-11-08 真稿归因补：factory ep01 真实写法
                  #   「林辰（掸了掸袖口｜冷笑）」——「掸袖口」是动作载体，
                  #   初版载体表漏「掸」导致好稿误报。补齐常见动作载体。
                  "掸", "拂", "擦", "拭", "整", "别", "甩", "抖", "抖开",
                  "甩开", "翻", "掏", "摸出", "举起", "落地", "扶", "搀",
                  "扯", "拽", "拖", "顶", "撞", "踢", "踩住", "趴", "俯身",
                  "躬", "欠身", "起身", "站起", "转身", "回头", "低头", "仰头",
                  "皱眉", "挑眉", "抿", "抿唇", "舔", "咬住", "含", "吹",
                  "划", "划开", "撕", "撕开", "折", "叠", "铺", "掀", "盖",
                  "合", "扣", "系", "解", "拧", "旋", "转了", "拨", "划掉",
                  "攥", "揉", "捶", "擂", "拍掉", "拂开", "撑", "扶住", "按住"]


# ── 各条判据 ────────────────────────────────────────────────────────────
def _has_carrier(paren):
    """括号提示里是否有动作/画面载体词（三步判定，见词表注释）。"""
    p = (paren or "").strip()
    if not p:
        return False
    for w in TONE_WORDS:          # ① 剔语气位
        p = p.replace(w, "")
    for w in FEEL_WORDS:          # ② 剔情绪词
        p = p.replace(w, "")
    for w in CARRIER_TOKENS:      # ③ 还剩载体？
        if w in p:
            return True
    return False


def _is_emotion_only(paren):
    """括号里只剩情绪/态度词（剔语气位与情绪词后无画面载体）。"""
    p = (paren or "").strip()
    if not p:
        return False
    for w in TONE_WORDS:
        p = p.replace(w, "")
    hits = [w for w in FEEL_WORDS if w in p]
    if not hits:
        return False
    for w in hits:
        p = p.replace(w, "")
    for w in CARRIER_TOKENS:
        if w in p:
            return False   # 还有载体 → 不算纯情绪
    return True


def check_x1_scene_header(scenes, lines):
    """X1 场景标题三要素：内外景 + 地点 + 时间"""
    for ln, head in scenes:
        miss = []
        if not any(t in head for t in INT_EXT_TOKENS):
            miss.append("内/外景")
        if not any(t in head for t in TIME_TOKENS):
            miss.append("时间")
        # 地点：去掉内外景词与时间词后还有实词
        rest = head
        for t in INT_EXT_TOKENS + TIME_TOKENS:
            rest = rest.replace(t, "")
        rest = re.sub(r"[·．\.\-—–\s]", "", rest)
        if len(rest) < 2:
            miss.append("地点")
        if miss:
            add_yellow("[X1] 第%d行 场景标题缺「%s」：%s" % (ln, "、".join(miss), head))


def check_x2_godview(lines):
    """X2 上帝视角：关系型前情引用，正文前文无锚点

    判定要点（2026-11-08 归因后）：
    - 只判**关系型引用**（预设「你我之间已经有过这件事」），不判交代型。
    - 锚点看**整稿已出现的具体物证/人名/事件词**，不只看固定窗口 ——
      前情可能在更早的场景建立过，窗口是死区。
    - 同一段内若这句台词**自己带出了事件内容**（如「你答应过把城南那间铺子给我」），
      观众当场知道 → 不报。
    """
    # 整稿锚点池
    pool = []
    for _, kind, p in lines:
        if kind == "action":
            pool.append(p.get("text", ""))
        elif kind == "dialog":
            pool.append(p.get("said", "") + " " + p.get("name", ""))
    pool_text = " ".join(pool)

    for i, (ln, kind, p) in enumerate(lines):
        if kind != "dialog":
            continue
        said = p["said"]
        for tok in BACKREF_TOKENS:
            if tok not in said:
                continue
            # 这句自己带出了事件内容 → 交代型，不报
            # ⚠️ 归因修正：初版只看「去掉引用词后还剩几个字」，导致
            #   「你还记不记得你答应过我什么」去掉「你答应过」后剩「你还记不记得我什么。」（8字）
            #   被误判成"自带内容"→ 漏报。改为：先剥掉**所有**引用词与
            #   疑问填充词，剩下还有实词才算自带内容。
            rest = said
            for t in BACKREF_TOKENS:
                rest = rest.replace(t, "")
            for filler in ["你还记不记得", "记不记得", "还记得", "我什么", "什么",
                           "了吗", "吗", "呢", "吧", "了", "的", "你", "我",
                           "？", "?", "。", "，", ",", " "]:
                rest = rest.replace(filler, "")
            self_contained = len(rest) >= 4
            # 前文锚点
            anchors = BACKREF_ANCHOR.get(tok, []) + ANCHOR_TOKENS
            # 在这句之前的正文里找锚点
            prev = []
            for j in range(0, i):
                _, k2, p2 = lines[j]
                if k2 == "action":
                    prev.append(p2.get("text", ""))
                elif k2 == "dialog":
                    prev.append(p2.get("said", "") + " " + p2.get("name", ""))
            prev_text = " ".join(prev)
            anchored = any(a in prev_text for a in anchors)
            # 本句自带交代内容 → 不报
            self_contained = len(rest) >= 6
            if not anchored and not self_contained:
                add_yellow(
                    "[X2] 第%d行 %s 的台词用「%s」指代一段前情，但正文此前未建立该信息"
                    "——观众无从知道（上帝视角）。要么在前面补一句交代，"
                    "要么把这句改成自带内容的直给。" % (ln, p["name"], tok)
                )
            break  # 一句只报一次


def check_x3_paren(lines):
    """X3 括号提示只剩情绪词，无动作载体"""
    for ln, kind, p in lines:
        if kind != "dialog":
            continue
        paren = p["paren"]
        if not paren:
            continue
        if _is_emotion_only(paren):
            add_yellow(
                "[X3] 第%d行 %s 的括号提示「%s」只有情绪/态度词，没有动作或画面载体"
                "——演员接不住，改为「画面词｜语气词」。" % (ln, p["name"], paren)
            )


def check_x4_monologue(lines):
    """X4 单人长独白：同一人连续 ≥4 句且合计 ≥60 字

    「连续」= 相邻两行都是同一人的台词（中间插动作行即打断）。
    """
    run_name, run_words, run_start, run_count = None, 0, 0, 0
    last_ln = 0
    for ln, kind, p in lines:
        if kind != "dialog":
            if kind != "action":
                run_name, run_words, run_count, run_start = None, 0, 0, 0
            else:
                # 动作行打断连续独白，但保留计数以便下一句接上时重新起算
                run_name, run_words, run_count, run_start = None, 0, 0, 0
            continue
        if p["name"] == run_name and ln == last_ln + 1:
            run_words += len(p["said"])
            run_count += 1
        else:
            run_name, run_words, run_count, run_start = p["name"], len(p["said"]), 1, ln
        last_ln = ln
        if run_count >= 4 and run_words >= 60:
            add_yellow(
                "[X4] 第%d行 %s 连续说 %d 句共 %d 字 —— 长独白拖节奏，拆成爆点或插动作。"
                % (run_start, run_name, run_count, run_words)
            )
            run_name, run_words, run_count, run_start = None, 0, 0, 0


def check_x5_scene_budget(scenes, lines, fmt=None):
    """X5 场景数超档位预算

    ⚠️ 层级澄清（2026-11-08 冲突审查 · §184/§15.8）：
      本条查的是**物理场**（shooting unit，= 预算单位，换不换地方），
      阈值 2（标准/漫剧）/ 3（长档）来自红果官方「经济账」：**每加一场 ≈ 多一天拍摄**。
      **它跟新判据 `场级机检.py` 的 G1（叙事场数，节奏单位，5–10/集）不是同一个数**：
        - 物理场 ≤ 2–3 个（**省预算**）
        - 叙事场 5–10 个（**省节奏**）
      两者**方向相反但不冲突**：一个限制"换几个地方"，一个要求"切成几段叙事"。
      **一条戏可以只在一个物理场里演完，却有 5 个叙事场**（McKee：换地点≠换场）。
      → 因此**两个判据可以在同一份稿上同时跑**，红黄**不重复计**（维度不同，见 §15.6）。
    """
    n = len(scenes)
    limit = 3  # 长档
    if fmt == "standard" or fmt == "manju":
        limit = 2
    if n > limit:
        add_yellow(
            "[X5] 物理场（换地方）%d 个 > 档位上限 %d —— 每加一场 ≈ 多一天拍摄（落地性经济账）。"
            "⚠️ 这是**物理场**不是叙事场；叙事场数由 场级机检.py 的 G1 查（5–10/集），两者不同轴。"
            % (n, limit)
        )


def check_x6_first_appearance(lines):
    """X6 角色首次出场无建立性动作

    判定要点（2026-11-08 两轮归因后）：
    - 「建立性动作」= **动作行里出现过该角色名**（不强求是主语）。
    - 只报**该角色在全书第一次开口**且此前无任何动作行提到他/她。
    - **排除非角色说话人**：内心独白/旁白/画外音/群声（voice）不是角色，
      它们本来就没有建立性动作（真稿 factory 长档「内心独白：…」被误报）。
    - 已建立过的角色不重复报。
    """
    # 非角色说话人标记（这些不是"角色首次出场"）
    NON_CHARACTER = ["内心独白", "旁白", "画外音", "独白", "OS", "O.S.", "VO",
                     "V.O.", "群声", "众人", "路人", "画外", "字幕"]
    established = set()   # 已被动作行建立过的角色（全书级）
    for ln, kind, p in lines:
        if kind == "action":
            for name in _names_in(p.get("text", "")):
                established.add(name)
        elif kind == "dialog":
            name = p["name"]
            if name in NON_CHARACTER:
                continue
            if name not in established:
                add_yellow(
                    "[X6] 第%d行 %s 首次出现就是开口说话，之前正文无任何动作行提到他/她"
                    "——观众第一眼看不到这个人在干什么。补一条建立性动作行。"
                    % (ln, name)
                )
                established.add(name)


def _collect_names(lines):
    names = []
    for _, kind, p in lines:
        if kind == "dialog" and p["name"] not in names:
            names.append(p["name"])
    return names


def _names_in(text):
    hits = []
    for n in _ALL_NAMES:
        if n in text:
            hits.append(n)
    return hits


_ALL_NAMES = []


# ── 主流程 ──────────────────────────────────────────────────────────────
def scan(path, fmt=None):
    global _ALL_NAMES, RED, YELLOW
    RED, YELLOW = [], []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    scenes, lines = parse_script(text)
    if not scenes:
        # 体例不匹配 → 不硬判
        print("[体例不匹配] %s：未解析到「[场景]：…」场景行，跳过本检查器。" % os.path.basename(path))
        return None
    _ALL_NAMES = _collect_names(lines)
    check_x1_scene_header(scenes, lines)
    check_x2_godview(lines)
    check_x3_paren(lines)
    check_x4_monologue(lines)
    check_x5_scene_budget(scenes, lines, fmt)
    check_x6_first_appearance(lines)
    return (scenes, lines)


def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    files = [a for a in args if not a.startswith("-")]
    if not files:
        print("用法: python 脚本行级机检.py <单集剧本.md> [...] | --selftest")
        return 2
    fmt = None
    for a in args:
        if a.startswith("--format="):
            fmt = a.split("=", 1)[1]
    total_red = total_yellow = 0
    matched = 0
    for f in files:
        print("=" * 62)
        print("脚本行级机检: %s" % f)
        print("-" * 62)
        r = scan(f, fmt)
        if r is None:
            continue
        matched += 1
        for s in RED:
            print("[红] %s" % s)
        for s in YELLOW:
            print("[黄] %s" % s)
        print("  红 %d 条 / 黄 %d 条" % (len(RED), len(YELLOW)))
        total_red += len(RED)
        total_yellow += len(YELLOW)
    print("=" * 62)
    if matched == 0:
        print("RESULT_RED=0 RESULT_YELLOW=0  (无匹配体例的稿件)")
        return 2
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (total_red, total_yellow))
    return 1 if (total_red or total_yellow) else 0


# ── 自检 ────────────────────────────────────────────────────────────────
GOOD = """第【1】集：【龙王令·开局羞辱】
[场景]：内景·顶级私人会所·夜
[人物]：林辰（隐忍龙王）、陈峰（嚣张富二代）、苏清雪（未婚妻）

△ 特写：点燃的雪茄狠狠摁在林辰洗得发白的衣领上，青烟直冒。
△ 中景：陈峰搂着苏清雪，把一杯掺了烟灰的脏水推到桌边，包厢内保镖环立。
陈峰（吐出烟圈｜嗤笑）：跪下！把这杯脏水喝干净。
林辰（右手垂在身侧握成拳｜声音极低）：三年前你陈家跪着求我救命。
"""

BAD_X1 = """第【1】集：【测试】
[场景]：会所
[人物]：林辰

△ 林辰低头看表。
林辰（抬头｜低声）：你来了。
"""

BAD_X2 = """第【1】集：【测试】
[场景]：内景·会所·夜
[人物]：林辰

△ 林辰抬头看向门口。
林辰（垂手｜低声）：你还记不记得你答应过我什么。
"""

BAD_X3 = """第【1】集：【测试】
[场景]：内景·会所·夜
[人物]：林辰

△ 林辰坐在沙发正中。
林辰（冷笑）：你以为你是谁。
"""

BAD_X4 = """第【1】集：【测试】
[场景]：内景·会所·夜
[人物]：林辰

△ 林辰靠在墙边。
林辰（沉声）：我当年离开这座城市的时候谁也没有告诉。
林辰（沉声）：我把所有的钱都留在了这个柜子里整整十年没有人动过。
林辰（沉声）：我以为只要我走得足够远就再也不会有人找到我的下落。
林辰（沉声）：可是他们还是找来了而且带来了我父亲留给我的那只箱子。
"""

BAD_X6 = """第【1】集：【测试】
[场景]：内景·会所·夜
[人物]：林辰

△ 落地窗外车灯扫过天花板，空调外机在响。
林辰（垂手｜低声）：你来晚了。
"""


def selftest():
    import tempfile
    cases = []

    def mk(content):
        fd, p = tempfile.mkstemp(suffix=".md")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        return p

    # 1 好稿 → 全绿
    p = mk(GOOD)
    scan(p)
    cases.append(("好稿全绿", len(RED) == 0 and len(YELLOW) == 0,
                  "红%d 黄%d" % (len(RED), len(YELLOW))))
    os.unlink(p)

    # 2 X1 场景标缺要素
    p = mk(BAD_X1)
    scan(p)
    cases.append(("X1 场景标缺要素", any("X1" in s for s in YELLOW),
                  "黄: %s" % [s for s in YELLOW if "X1" in s]))
    os.unlink(p)

    # 3 X2 上帝视角
    p = mk(BAD_X2)
    scan(p)
    cases.append(("X2 上帝视角", any("X2" in s for s in YELLOW),
                  "黄: %s" % [s for s in YELLOW if "X2" in s]))
    os.unlink(p)

    # 4 X3 括号纯情绪
    p = mk(BAD_X3)
    scan(p)
    cases.append(("X3 括号纯情绪", any("X3" in s for s in YELLOW),
                  "黄: %s" % [s for s in YELLOW if "X3" in s]))
    os.unlink(p)

    # 5 X4 长独白
    p = mk(BAD_X4)
    scan(p)
    cases.append(("X4 长独白", any("X4" in s for s in YELLOW),
                  "黄: %s" % [s for s in YELLOW if "X4" in s]))
    os.unlink(p)

    # 6 X6 首次出场无动作
    p = mk(BAD_X6)
    scan(p)
    cases.append(("X6 首现无动作", any("X6" in s for s in YELLOW),
                  "黄: %s" % [s for s in YELLOW if "X6" in s]))
    os.unlink(p)

    # 7 体例不匹配 → 不硬判
    fd, p = tempfile.mkstemp(suffix=".md")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("# 这是一个 H3 投喂稿\n[Shot 1]\nfoo\n")
    r = scan(p)
    cases.append(("体例不匹配不硬判", r is None, "scan=%r" % (r,)))
    os.unlink(p)

    ok = 0
    for name, passed, detail in cases:
        mark = "PASS" if passed else "FAIL"
        if passed:
            ok += 1
        print("[%s] %s  (%s)" % (mark, name, detail))
    print("-" * 50)
    print("自检 %d/%d 通过" % (ok, len(cases)))
    return 0 if ok == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
