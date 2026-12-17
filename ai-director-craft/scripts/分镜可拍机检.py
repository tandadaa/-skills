#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分镜可拍机检.py —— 「剧本 → 分镜剧本」转换层的可拍摄性门禁

为什么要有这个
--------------
本机检查链原本是「剧本层 → H3 投喂稿层」，**中间的分镜剧本层（script_shotlist）
没有任何专属检查器**。而这一层恰恰是"剧本转脚本"这一步的产物 —— 也就是
「文学叙述」变成「可拍摄指令」的那次转换。

转换失败不会报错，只会让下游 H3 拿到一堆拍不出来的描述：
    "她很害怕"（心理）→ AI 画不出「害怕」
    "远处传来警笛声"（纯听觉）→ AI 画不出「警笛声」
    "因为她迟到所以被骂"（因果连接词）→ AI 画不出「所以」
    "多年以后"（非具象时空）→ AI 画不出「多年以后」
这些在 H3 层查不出来（check_h3 / skeleton_guard 判的是格式与镜头骨架，
不判「这句能不能拍」），在剧本层也查不出来（factory 剧本允许文学叙述）。

本脚本判的就是这一件事：**这句话能不能拍？**

八条规则
--------
D1 心理动词族    仿佛/似乎/好像/心想/意识到/明白/顿悟/回忆/想起/感到/觉得… → 红
D2 纯听觉族      声音很轻/回声悠长/背景音乐渐起/寂静无声/听不清…        → 红
D3 因果连接词    因为…所以/虽然…但是/尽管…却/由于…因此…                  → 黄
D4 非具象时空    多年以后/多年后/时光流逝/多年以前/回忆里/梦境中…          → 红
D5 一镜多动作    同一镜头行出现 ≥2 个动作动词（→ 或逗号并列）              → 黄
D6 双重焦点变化  同一镜头行既有景别切换又有焦点变化（rack focus）           → 黄
D7 竖屏硬约束    竖屏稿缺 9:16 / 顶部留白 / 底部字幕带 等硬约束词           → 黄
D8 覆盖不足      整稿景别种类 < 3（缺 wide/medium/close 三件套）            → 黄

用法
----
    python 分镜可拍机检.py <分镜剧本.md> [更多...]
    python 分镜可拍机检.py --selftest
退出码：0=0红0黄  1=有红或黄  2=用法错误
输出末行：RESULT_RED=N RESULT_YELLOW=M

体例
----
吃 `script_shotlist`（`### Sxx · 时间码` 段头 + `# 语者:` 行）。
段内三件套是它的固定体例：
    `# 本段麻烦:` / `# 观众须知:` / `# 悬置问题:` / `# 语者:`
    `- **发生什么**：` / `- **谁说什么**：` / `- **镜头给谁**：`
「发生什么」与「镜头给谁」是**画面描述区**（判 D1~D7）；
「谁说什么」是**台词区**（台词里的"仿佛""好像"是角色口语，不判）；
`# 台词意图三问:` 里的潜台词是**不可拍区**（本来就该是抽象的，不判）。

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


# ---------------------------------------------------------------- 词表

# D1 心理动词族 —— 内部状态伪装成动作（industry「realizes / remembers / knows」同源）
PSY_WORDS = [
    "仿佛", "似乎", "好像", "宛如", "犹如", "好似",
    "心想", "暗想", "心里想", "想着",
    "意识到", "忽然明白", "突然明白", "才明白", "明白了", "明白过来",
    "顿悟", "恍然大悟", "幡然醒悟",
    "回忆", "想起", "忆起", "记得", "记忆里", "脑海中",
    "感到", "感觉到", "觉得", "以为", "认定",
    "明白", "领悟", "意识", "察觉", "反应过来",
]
# 这些词在「心理」语境里不可拍，但有可拍例外（下面单列）
PSY_EXEMPT_CTX = ["不假思索", "不加思索"]

# D2 纯听觉族 —— 声音本身不是画面，除非有可见的声源
PURE_AUDIO = [
    "声音很轻", "很轻的声音", "声音很响", "很响的声音",
    "回声悠长", "回音", "余音", "绕梁",
    "背景音乐渐起", "音乐渐起", "渐强", "渐弱", "戛然而止",
    "寂静无声", "一片寂静", "鸦雀无声",
    "听不清", "听不清在", "声音模糊",
    "声响", "声浪", "轰鸣声", "哗啦一声",
]

# D3 因果连接词 —— 逻辑不是画面
CAUSAL = [
    "因为", "所以", "由于", "因此",
    "虽然", "但是", "尽管", "却",
    "如果", "那么", "除非", "即使",
]

# D4 非具象时空 —— AI 画不出时间跨度
ABSTRACT_TIME = [
    "多年以后", "多年后", "多年以前", "多年之前",
    "几年以后", "几年后", "数年后", "十年后", "十年后",
    "时光流逝", "时间流逝", "岁月流逝", "光阴",
    "回忆里", "梦境中", "梦中", "回忆中",
    "前世", "很久以前", "很久之后",
]

# D7 竖屏构图硬约束词（任一命中即认为已声明）
VERTICAL_HINTS = [
    "9:16", "9比16", "9：16",
    "vertical", "竖屏",
    "顶部留白", "上方留白", "顶留白",
    "底部留白", "字幕带", "字幕避让", "字幕区", "下方留白",
    "上三分", "三分位", "安全区",
    "眼睛在画面", "脸落", "脸位", "视高",
]

# D5 动作动词（用于数「一镜多动作」）—— 只取明确的身体动作
ACTION_VERBS = [
    "转身", "回头", "抬头", "低头", "起身", "坐下", "站起", "起立",
    "推开", "拉上", "关上", "打开", "合上", "掀开", "盖上", "按下",
    "递给", "接过", "拿起", "放下", "抓住", "松开", "攥", "推",
    "走向", "走近", "跑向", "退开", "跨出", "踏入", "迈",
    "抬手", "伸手", "俯身", "弯腰", "侧身", "转身", "起身",
    "皱眉", "挑眉", "瞪", "眨眼", "闭眼", "睁眼", "点头", "摇头",
    "收回", "按住", "抚过", "划过", "敲", "拍", "端起", "放下",
]

# 镜头切分箭头（分镜剧本里用 → 分镜）
ARROW = re.compile(r"[→➔>➤]")

# D6 焦点变化词
FOCUS_WORDS = ["rack focus", "rack-focus", "变焦", "拉焦", "移焦", "变焦拉焦", "对焦转移", "焦点转移"]
# D6 景别切换词
SIZE_WORDS = ["特写", "近景", "中景", "中近景", "全景", "远景", "大远景", "微距", "极特写", "大特写"]


# ---------------------------------------------------------------- 解析

def parse_segments(raw):
    """切出分镜剧本的段落。

    返回 [(段号, 段标题, [(标签, 正文), ...])]。
    标签形如 '发生什么' / '谁说什么' / '镜头给谁'；`# xxx:` 行标签保留原样。
    """
    segs = []
    cur = None
    for line in raw.splitlines():
        m = re.match(r"^[ \t]*#{2,4}[ \t]*S[ \t]*(\d+)[ \t]*[·・\-—.](.*)$", line)
        if m:
            cur = (m.group(1), m.group(2).strip(), [])
            segs.append(cur)
            continue
        if cur is None:
            continue
        s = line.strip()
        if not s:
            continue
        # `- **发生什么**：xxx` / `- **谁说什么**：xxx` / `- **镜头给谁`：xxx`
        m2 = re.match(r"^[-*+]\s*\*\*(.+?)\*\*\s*[:：]\s*(.*)$", s)
        if m2:
            cur[2].append((m2.group(1).strip(), m2.group(2).strip()))
            continue
        # `# 语者:` / `# 本段麻烦:` 等说明行
        m3 = re.match(r"^`?#\s*([^:：]+)\s*[:：]\s*(.*)$", s)
        if m3:
            cur[2].append(("#" + m3.group(1).strip(), m3.group(2).strip()))
            continue
        # 无标签的续行（接上一条正文）
        if cur[2]:
            tag, body = cur[2][-1]
            cur[2][-1] = (tag, (body + " " + s).strip())
        else:
            cur[2].append(("", s))
    return segs


def picture_area(items):
    """画面描述区：'发生什么' + '镜头给谁'（可拍摄区）。"""
    out = []
    for tag, body in items:
        if tag in ("发生什么", "镜头给谁"):
            out.append((tag, body))
    return out


def dialogue_area(items):
    """台词区：'谁说什么'（角色口语，抽象词合法）。"""
    for tag, body in items:
        if tag == "谁说什么":
            return body
    return ""


# ---------------------------------------------------------------- 规则

def _hits(text, words):
    """命中词表，返回命中词；**子串重叠只报最长的那个**。

    「意识到」被「意识」重复命中、「明白了」被「明白」重复命中 ——
    同一个病只该报一次，否则噪声翻倍。
    """
    hits = []
    rest = text
    for w in sorted(words, key=len, reverse=True):
        if w in rest:
            hits.append(w)
            rest = rest.replace(w, "　" * len(w))
    return hits


def check_psy(seg_id, seg_no, tag, body):
    """D1 心理动词族。"""
    for w in _hits(body, PSY_WORDS):
        if any(e in body for e in PSY_EXEMPT_CTX) and w in ("意识到", "觉得"):
            continue
        add_red("[D1] S%s %s：心理动词「%s」不可拍 —— 改成可见的微表情/肢体动作"
                % (seg_no, tag, w))


def check_pure_audio(seg_id, seg_no, tag, body):
    """D2 纯听觉族。"""
    for w in _hits(body, PURE_AUDIO):
        add_red("[D2] S%s %s：纯听觉「%s」不可拍 —— 改成画面触发元素"
                "（谁的反应 + 可见的声源动作）" % (seg_no, tag, w))


def check_causal(seg_id, seg_no, tag, body):
    """D3 因果连接词。"""
    for w in _hits(body, CAUSAL):
        add_yellow("[D3] S%s %s：因果/转折连接词「%s」是逻辑不是画面 —— "
                   "拆成前后两个镜头（先给因，再给果）" % (seg_no, tag, w))


def check_abstract_time(seg_id, seg_no, tag, body):
    """D4 非具象时空。"""
    for w in _hits(body, ABSTRACT_TIME):
        add_red("[D4] S%s %s：非具象时空「%s」画不出 —— "
                "用转场卡/字幕/具体道具承接" % (seg_no, tag, w))


def check_multi_action(seg_id, seg_no, tag, body):
    """D5 一镜多动作 —— AI 视频模型一个 clip 只吃一个主动作。

    ⚠ 判据边界（本轮实跑踩坑）：
    「镜头给谁」一行里有多个 `→` **不是缺陷** —— 那是分镜链，一行写完整场镜序是
    本体例（真稿《墨未干》每个「镜头给谁」都有 2~3 个 →）。`→` 是**剪辑点**，
    不是 clip 内的连续动作。
    真正不可拍的是：**一个镜头单元（→ 之间）里塞了 ≥2 个动作动词** ——
    那才是让模型在同一个 clip 里连续演两件事，必崩。
    """
    if tag != "镜头给谁":
        return
    units = [u for u in ARROW.split(body) if u.strip()]
    for u in units:
        verbs = _hits(u, ACTION_VERBS)
        if len(verbs) >= 2:
            add_yellow("[D5] S%s %s：同一镜内 %d 个动作（%s）—— "
                       "拆镜或只留一个主动作" % (seg_no, tag, len(verbs), "、".join(verbs[:3])))


def check_double_focus(seg_id, seg_no, tag, body):
    """D6 景别自相矛盾 —— 同一镜头单元里出现两个不同景别词。

    ⚠ 判据边界（本轮实跑踩坑）：
    「近景 + rack focus」**不是冲突** —— 近景是该镜的景别，rack focus 是该镜内的
    拉焦，这正是好 technique。真正的冲突是**一个镜头里既说特写又说全景**：
    模型只能选一个，选错就是废片。
    """
    if tag != "镜头给谁":
        return
    for u in ARROW.split(body):
        # coverage 补拍标记（"全景兜底"）不是景别冲突 —— 它说的是另拍一条，不是本镜
        u_clean = re.sub(r"(全景|远景|大远景|中景|近景|特写)?(兜底|备选|备用|补拍|另拍)", "", u)
        sizes = [w for w in SIZE_WORDS if w in u_clean]
        # 「中近景」与「近景」「中景」是同族，命中一个就不再算另一个
        sizes = _dedup_size(sizes)
        if len(sizes) >= 2:
            add_yellow("[D6] S%s %s：同一镜内 %d 个景别（%s）—— "
                       "一镜只能一个景别，拆镜或择一"
                       % (seg_no, tag, len(sizes), "、".join(sizes)))
        # 景别切换与焦点变化挤在同一个 clip：模型两头都做不好
        focus_hit = next((w for w in FOCUS_WORDS if w in u), None)
        if focus_hit and len(sizes) >= 1 and _has_switch_marker(u):
            add_yellow("[D6] S%s %s：景别切换与焦点变化（%s）同镜 —— "
                       "二选一，要么切景别要么拉焦" % (seg_no, tag, focus_hit))


def _has_switch_marker(u):
    """单元内是否有「景别切换」的显式标记（拉开 / 推近到 / 切到 …）。"""
    return bool(re.search(r"(拉开|推近到|推近|拉远|切到|切回|变(成|为))", u))


def _dedup_size(sizes):
    """同族景别词只算一个。

    同族关系：
      极特写 / 大特写 / 特写  → 特写族
      中近景 / 近景          → 近景族
      中景                   → 中景族
      大远景 / 远景 / 全景   → 全景族
      微距                   → 微距族
    「特写」与「极特写」同镜不是冲突 —— 前者是后者的上位表述。
    """
    fam = []
    for s in sizes:
        if s in ("极特写", "大特特写", "大特写", "特写"):
            f = "特写族"
        elif s in ("中近景", "近景"):
            f = "近景族"
        elif s == "中景":
            f = "中景族"
        elif s in ("大远景", "远景", "全景"):
            f = "全景族"
        elif s == "微距":
            f = "微距族"
        else:
            f = s
        if f not in fam:
            fam.append(f)
    return fam


def check_vertical(seg_id, seg_no, tag, body, whole, state):
    """D7 竖屏硬约束缺失 —— 全稿只判一次（每段都判会炸成噪声）。"""
    if tag != "镜头给谁":
        return
    if state.get("d7"):
        return
    if not any(h in whole for h in VERTICAL_HINTS):
        state["d7"] = True
        add_yellow("[D7] 全稿：缺竖屏构图硬约束词（9:16 / 竖屏 / 顶部留白 / 字幕带 / "
                   "眼睛视高 …）—— 竖屏不是横屏裁切，写进镜头卡")


def check_coverage(segs):
    """D8 覆盖不足 —— 全稿景别种类 < 3。"""
    sizes = set()
    for _sid, _title, items in segs:
        for tag, body in picture_area(items):
            for w in SIZE_WORDS:
                if w in body:
                    sizes.add(w)
    if segs and len(sizes) < 3:
        add_yellow("[D8] 全稿：景别只有 %d 种（%s）—— 缺 coverage 三件套"
                   "（远/中/近各一），剪辑时无替代镜头可用"
                   % (len(sizes), "、".join(sorted(sizes)) or "无"))


# ---------------------------------------------------------------- 主流程

def scan(path, verbose=False):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            raw = f.read()
    except Exception as e:
        add_red("[D0] 读取失败：%s" % e)
        return

    segs = parse_segments(raw)
    if not segs:
        add_red("[D0] 解析到 0 段 —— 本稿没有 `### Sxx · 时间码` 段头，"
                "或体例不是分镜剧本（script_shotlist）")
        return

    state = {}
    for sid, title, items in segs:
        for tag, body in picture_area(items):
            check_psy(sid, sid, tag, body)
            check_pure_audio(sid, sid, tag, body)
            check_causal(sid, sid, tag, body)
            check_abstract_time(sid, sid, tag, body)
            check_multi_action(sid, sid, tag, body)
            check_double_focus(sid, sid, tag, body)
            check_vertical(sid, sid, tag, body, raw, state)

    check_coverage(segs)

    if verbose:
        print("解析到 %d 段：%s" % (len(segs), "、".join(s[0] for s in segs)))


def main():
    args = [a for a in sys.argv[1:]]
    if "--selftest" in args:
        return selftest()
    files = [a for a in args if not a.startswith("-")]
    if not files:
        print(__doc__)
        return 2

    for path in files:
        print("=" * 66)
        print("分镜可拍机检：%s" % path)
        print("-" * 66)
        before_r, before_y = len(RED), len(YELLOW)
        scan(path, verbose=True)
        for line in RED[before_r:]:
            print("  [红] %s" % line)
        for line in YELLOW[before_y:]:
            print("  [黄] %s" % line)
        dr, dy = len(RED) - before_r, len(YELLOW) - before_y
        if not dr and not dy:
            print("  ✅ 可拍摄性通过（%s）" % os.path.basename(path))
        else:
            print("  —— 红=%d 黄=%d" % (dr, dy))

    print("=" * 66)
    print("分镜可拍机检汇总: 红=%d 黄=%d" % (len(RED), len(YELLOW)))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(RED), len(YELLOW)))
    if RED:
        print("🛑 存在不可拍描述，拦截")
    else:
        print("✅ 可拍摄性通过" if not YELLOW else "⚠ 有黄灯（可拍但建议拆）")
    return 1 if (RED or YELLOW) else 0


# ---------------------------------------------------------------- 自检

SELFTEST_GOOD = """# 测试稿 · 合格分镜剧本

### S01 · 00:00–00:10 · 【第 1 挡 抓人立事】

`# 本段麻烦:` 她手里的卷轴不对。
`# 语者:` S1 沈砚 / S2 裴恕

- **发生什么**：两根指腹压住卷角，纸面在压点塌出一道浅凹；朱砂印泥被挤出一圈湿亮凸边。
- **真实感锚**：受力＝指腹压点纸面浅凹。
- **谁说什么**：沈砚（S1，低）「别动那卷。」｜裴恕（S2，平）「这是律。」
- **镜头给谁**：9:16 竖屏，眼睛在画面 55%，底部留字幕带；100mm 微距、45° 俯拍 → 50mm 中景、平视。

### S02 · 00:10–00:20 · 【第 1 挡 抓人立事】

`# 语者:` S1 沈砚

- **发生什么**：她把手从卷上收回，掌心的压痕还没弹回。
- **谁说什么**：沈砚（S1，平稳）「一盆清水。」
- **镜头给谁**：85mm 近景，平视，焦点落在她眼睛。

### S03 · 00:20–00:30 · 【第 2 挡 正面交锋】

`# 语者:` S1 沈砚 / S2 崔九

- **发生什么**：崔九停在台边一臂远，指腹悬在卷口上方一指宽，就是不落。
- **谁说什么**：崔九（S2，沙）「官爷叫我？」
- **镜头给谁**：50mm 中景 → 85mm 近景，全景兜底。
"""

SELFTEST_BAD = """# 测试稿 · 不可拍分镜剧本

### S01 · 00:00–00:10 · 【第 1 挡 抓人立事】

`# 语者:` S1 沈砚

- **发生什么**：她仿佛意识到危险，仿佛很害怕；多年以后她还在回忆这件事。因为她迟到，所以她被骂了。远处传来警笛声，声音很轻。
- **谁说什么**：沈砚（S1，低）「别动那卷。」｜沈砚（S2）「好像有人在看。」｜沈砚（S3）「因为我知道。」
- **镜头给谁**：特写拉开到全景，焦点 rack focus 到眼睛，转身抬头。

### S02 · 00:10–00:20 · 【第 2 挡 正面交锋】

`# 语者:` S1 沈砚

- **发生什么**：她推开门，抬手，关灯。
- **谁说什么**：沈砚（S1）「走。」
- **镜头给谁**：中景。
"""


def selftest():
    import tempfile
    ok = True
    checks = []

    def chk(cond, msg):
        nonlocal ok
        checks.append((bool(cond), msg))
        if not cond:
            ok = False

    tmp = tempfile.mkdtemp(prefix="dchk_")
    good = os.path.join(tmp, "good.md")
    bad = os.path.join(tmp, "bad.md")
    with open(good, "w", encoding="utf-8") as f:
        f.write(SELFTEST_GOOD)
    with open(bad, "w", encoding="utf-8") as f:
        f.write(SELFTEST_BAD)

    # 合格稿 → 0 红
    RED.clear(); YELLOW.clear()
    scan(good)
    chk(len(RED) == 0, "合格稿应 0 红，实得 %d：%s" % (len(RED), RED[:3]))
    chk(len(YELLOW) == 0, "合格稿应 0 黄，实得 %d：%s" % (len(YELLOW), YELLOW[:3]))

    # 不合格稿 → 各族都抓到
    RED.clear(); YELLOW.clear()
    scan(bad)
    joined = "\n".join(RED + YELLOW)
    for tag in ["D1", "D2", "D3", "D4", "D5", "D6"]:
        chk(tag in joined, "应抓到 %s，实得：%s" % (tag, joined[:300]))
    chk(any("[D1]" in x for x in RED), "D1 应为红")
    chk(any("[D2]" in x for x in RED), "D2 应为红")
    chk(any("[D4]" in x for x in RED), "D4 应为红")
    chk(any("[D3]" in x for x in YELLOW), "D3 应为黄")

    # 台词区的抽象词不该被当成不可拍
    RED.clear(); YELLOW.clear()
    scan(bad)
    d1_lines = [x for x in RED if "[D1]" in x]
    chk(not any("谁说什么" in x for x in d1_lines),
        "台词区抽象词不应判 D1：%s" % d1_lines)

    # 非分镜剧本体例 → D0 红
    RED.clear(); YELLOW.clear()
    other = os.path.join(tmp, "other.md")
    with open(other, "w", encoding="utf-8") as f:
        f.write("# 只是个大纲\n\n随便写点东西。\n")
    scan(other)
    chk(any("[D0]" in x for x in RED), "非分镜剧本体例应报 D0")

    print("自检 %d 项：" % len(checks))
    for good_flag, msg in checks:
        print("  %s %s" % ("✅" if good_flag else "❌", msg))
    print("RESULT_RED=0")
    print("RESULT_YELLOW=0")
    print("SELFTEST=PASS" if ok else "SELFTEST=FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
