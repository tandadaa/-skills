# -*- coding: utf-8 -*-
"""
gate_check.py · 六道闸门校验器（判定口径修正 · 闸门6 扩展素材形态）
用法：python gate_check.py <投喂稿.md> [--model 2.5|2.0|h3] [--assets N] [--mode M0|M1|M2|auto] [--tol 0.8]
设计依据：sd-feed-engine/references/feed-mode-and-gates.md §二（六道闸门）
定位：人工前置闸门的机器化兜底，与总控 scripts/validate_prompt.py（C1~C26＋增量主码 C27~C30 机检）互补。

修正（2026-10-08 · 用户实测反馈）：
  旧版闸门2 用「标准档中值 (need_fast+need_slow)/2」判定念不念得完，
  等于假设演员只能按 4~4.5 字/秒念 → 把大量能快念完的台词误判成"念不完"，
  进而误触发"精简台词"。
  现改为：**判定基准 = 最快档 6 字/秒**（`字数÷6 + 停顿`）。
    镜长 ≥ 该值 → 一定念得完，合规，不得判超载；
    只有连 6 字/秒 都塞不进 → 才是真念不完（WARN）。
    介于两者之间（最快能过、标准档不够）→ 仅 INFO「需快念」，非缺陷、不触发精简。
  语速档只由"节奏维"语气词决定；音质/力度词（压着嗓子/嘶哑/沉声）不必然慢。

闸门 6 扩展（素材形态一致性 · 权威 = 总控 references/asset-delivery-modes.md）：
  本包**不持有图**——图由用户在外部平台生成并持有。素材形态三档 M0/M1/M2（默认 M1）。
  闸门 6 = 6A 编号一致性 + 6B 素材形态一致性：
    未声明形态 → WARN；M0 稿内出现图号 → FAIL（形态违约）；
    M1 有图号但无《素材接线单》→ WARN；稿内图号 ∉ 接线单图号 → FAIL；
    出现"已核验/核对一致"类断言而形态非 M2 → FAIL（虚假核验）。
"""
import re, sys, io, os, argparse

if __name__ == '__main__' and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# ---------- 语速表 ----------
# 只有"节奏维"词才真正决定语速档；"压着嗓子/嘶哑/沉声"是音质力度描述，不必然慢。
SPEED_BANDS = [
    (r'耳语|气声|一字一顿|一字一停|一字一句|拖长|断续|哽咽|抽气', 2.5, 3.5, '慢速重音（节奏维慢）'),
    (r'低语|低声|压抑|嘶哑|沉声|沉冷|宣判|喃喃|放缓', 3.5, 4.5, '偏慢'),
    (r'争吵|吼|喊|嚷|咆哮|抢话|慌乱|急促|连珠|语速快', 5.0, 6.0, '快速/争吵/抢话'),
]
SPEED_DEFAULT = (3.5, 6.0, '标准~高速（判定按 6 字/秒）')

PAUSE = [('，', 0.2), ('、', 0.2), ('。', 0.4), ('？', 0.4), ('！', 0.4), ('…', 0.8), ('——', 0.6)]

# ---------- 闸门5 单组图片上限（★2026-10-17 分档修复）----------
# 病根：原实现写死 `if len(figs) > 9`，**不读 --model**，与文档闸门5（H3≤9 / 2.5≤30 / 2.0 单图）
# 脱节 → 双向误判：2.5 挂 10~30 张被误杀（文档允许 30），2.0 挂 2~9 张被漏放。
# 2.0 取值依据：官方参考图槽为「单参考图锁形象、无首尾帧」，但粉丝实测（2026-10-17）
#   平台侧多锚点上传 3~4 张资产图可跑通 → 机检暂取保守值 9，避免既压死实测工作流又放过滥用。
# 权威 = sd-feed-engine/references/feed-mode-and-gates.md 闸门5 与
#        short-drama-director/references/asset-delivery-modes.md 数量上限段。
IMG_LIMIT_BY_MODEL = {'2.5': 30, '2.0': 9, 'h3': 9, 'jimeng': 9}
IMG_LIMIT_DEFAULT = 9


def img_limit(model, override=0):
    """闸门5 上限解算：显式覆盖优先，否则按 A 锁模型分档。"""
    return override if override else IMG_LIMIT_BY_MODEL.get(model, IMG_LIMIT_DEFAULT)


def img_gate_check(nfig, model, override=0):
    """闸门5 判定：返回 (是否超限, 上限)。★2026-10-17 抽出为纯函数，供 self-test 双向验证。"""
    lim = img_limit(model, override)
    return (nfig > lim, lim)


def parse_units(text):
    """切分投喂单元，返回 [(标题, 代码框正文)]，兼容 ## 【投喂单元...】 / ### 段N... / ### 第N段... / 代码框内含【画幅风格】"""
    unit_hdr_re = re.compile(r'^(?:##\s*【投喂单元[^\n]*|###+\s*(?:第\s*\d+\s*段|段\s*\d+)[^\n]*)', re.M)
    matches = list(unit_hdr_re.finditer(text))
    units = []
    if matches:
        for i, m in enumerate(matches):
            title = m.group(0).lstrip('#').strip()
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            chunk = text[start:end]
            fm = re.search(r'```(?:text|prompt)?\s*\n(.*?)```', chunk, re.S)
            if fm and '【画幅风格】' in fm.group(1):
                units.append((title, fm.group(1)))
            elif '【画幅风格】' in chunk and '【时间轴分镜】' in chunk:
                units.append((title, chunk.strip()))
    if not units:
        # 兜底：直接扫描所有包含【画幅风格】与【时间轴分镜】的代码框或段落
        for idx, fm in enumerate(re.finditer(r'```(?:text|prompt)?\s*\n(.*?)```', text, re.S), 1):
            if '【画幅风格】' in fm.group(1) and '【时间轴分镜】' in fm.group(1):
                units.append((f'段{idx}', fm.group(1)))
    return units


# 兼容三形态时码（MM:SS-MM:SS / Xs-Ys / N-N秒）与全半角【镜头N】及「镜号在前/时码在前」双语序
GC_TIME_RE = re.compile(
    r'(\d{1,2}):(\d{2})(?:[.:](\d{1,2}))?\s*[-~～→]\s*(\d{1,2}):(\d{2})(?:[.:](\d{1,2}))?'
    r'|(\d+(?:\.\d+)?)\s*s\s*[-~～→]\s*(\d+(?:\.\d+)?)\s*s'
    r'|(?:\A|(?<=[\s\[【\]】]))\s*([0-9]|[1-5]\d)(?:\.\d+)?\s*[-~～→]\s*([0-9]|[1-5]\d)(?:\.\d+)?秒',
    re.I)
GC_SHOT_NO_RE = re.compile(r'[\[【]?\s*镜头\s*(\d+)\s*[\]】]?')


def frac_to_sec(frac):
    """秒的小数位 → 秒值（★2026-10-14 Agent 修复：统一小数秒口径）。

    `5`→0.5 · `50`→0.5 · `05`→0.05 —— **按位数换算，不写死 ÷100**。
    原实现写 `fr / 100.0`，把 1 位小数 `.5` 算成 0.05：`00:03.5` → 3.05s。
    闸门 2（字数÷6 对镜长）靠这里的秒值判定，口径错会让边缘稿误放行/误拦截。
    本口径须与总控 `scripts/sd_core.frac_to_sec`、`validate_prompt._frac_to_sec` 三处一致。
    """
    if not frac:
        return 0.0
    return int(frac) / (10 ** len(frac))


def parse_shots(body):
    """解析镜行，返回 [(镜号, 起秒, 止秒, 全行)]，兼容 MM:SS(.s) / Xs-Ys / N-N秒 与全半角镜号。"""
    shots = []
    auto_no = 0
    for line in body.splitlines():
        tm = GC_TIME_RE.search(line)
        if not tm:
            continue
        if tm.group(1) is not None:
            s = int(tm.group(1)) * 60 + int(tm.group(2)) + frac_to_sec(tm.group(3))
            e = int(tm.group(4)) * 60 + int(tm.group(5)) + frac_to_sec(tm.group(6))
        elif tm.group(7) is not None:
            s, e = float(tm.group(7)), float(tm.group(8))
        else:
            s, e = float(tm.group(9)), float(tm.group(10))
        sm = GC_SHOT_NO_RE.search(line)
        auto_no += 1
        no = int(sm.group(1)) if sm else auto_no
        shots.append((no, s, e, line))
    return shots


def parse_lines(body):
    """解析台词，返回 [(角色, 语气, 台词, 全行)]"""
    out = []
    # 修正：引号定界改非贪婪 `(.*?)"】` —— 台词内嵌引号（如「先认一句"我做得够好了"」）
    # 会把旧的 `[^"]*` 截断或整句漏检（静默失检）。新式以「"】」为唯一收尾锚点。
    pattern = r'【([^【】（(:：\n]+?)(?:[（(]([^）)\n]*)[）)])?\s*[:：]\s*["“](.*?)["”]\s*】'
    for m in re.finditer(pattern, body):
        out.append((m.group(1).strip(), (m.group(2) or '').strip(), m.group(3), m.group(0)))
    return out


# ---------- 闸门 6B · 素材形态（权威 = 总控 references/asset-delivery-modes.md） ----------
MODE_DECL = re.compile(r'素材形态[：:]\s*[（(]?\s*(M[012])')
# ★审计补丁P1：放宽标题前缀——「## 五·补 A｜素材接线单」「### 素材接线单（M1 必备）」同为合规写法，
#   旧正则只认「## 素材接线单」开头，导致带章节序号的稿被判「未附接线单」（实测假告警）。
WIRING_HEAD = re.compile(r'^#{2,3}\s*[^\n]{0,12}素材接线单[^\n]*\n', re.M)
# "已核验/核对一致"类虚假核验断言（排除否定与禁止语境）
FAKE_VERIFY = re.compile(r'(?<![未不])已核验|(?<![未不])核对一致|(?<![未不])核验通过|已与《?资产图册》?一致')
NEG_CTX = re.compile(r'未|不|禁止|不得|没有|无核验|仅适用|非')


def split_wiring(text):
    """把整份交付拆成 (提示词正文, 接线单段)。接线单段不计入稿内图号判定。"""
    m = WIRING_HEAD.search(text)
    if not m:
        return text, ''
    rest = text[m.end():]
    nxt = re.search(r'^##\s', rest, re.M)
    end = m.end() + nxt.start() if nxt else len(text)
    return text[:m.start()] + text[end:], text[m.start():end]


def check_asset_mode(text, mode_arg, fails, warns):
    """闸门 6B：素材形态一致性。返回实际生效形态。"""
    decl = MODE_DECL.search(text)
    if mode_arg in (None, '', 'auto'):
        if decl:
            mode = decl.group(1)
        else:
            mode = 'M1'
            warns.append('闸门6B 未声明素材形态（首行应写「素材形态：M0/M1/M2」）——'
                         '形态未定，本次按默认 M1 判定；未声明不得交付')
    else:
        mode = mode_arg.upper()
        if not decl:
            warns.append(f'闸门6B 未声明素材形态，本次按命令行 --mode {mode} 判定——'
                         '交付稿首行仍须补声明')
        elif decl.group(1) != mode:
            warns.append(f'闸门6B 声明形态 {decl.group(1)} 与 --mode {mode} 不一致，'
                         f'按声明 {decl.group(1)} 判定——请核对')
            mode = decl.group(1)

    prompt_text, wiring_text = split_wiring(text)
    figs_prompt = sorted(set(int(x) for x in re.findall(r'图(\d+)', prompt_text)))
    figs_wiring = sorted(set(int(x) for x in re.findall(r'图(\d+)', wiring_text)))

    if mode == 'M0' and figs_prompt:
        fails.append(f'闸门6B 形态违约：声明 M0（纯提示词）却出现图号 {figs_prompt}'
                     '——图号槽位与 M0 互斥，须删净或改声明 M1')
    if mode == 'M1' and figs_prompt:
        if not wiring_text:
            warns.append(f'闸门6B 形态违约：M1 稿件引用图号 {figs_prompt} 但未附《素材接线单》'
                         '——接线单是 M1 交付必备件（§ 素材接线单）')
        else:
            oob = [f for f in figs_prompt if f not in figs_wiring]
            if oob:
                fails.append(f'闸门6B 稿内图号 {oob} 不在《素材接线单》内'
                             '——用户会去挂一张不存在的图')
            if '不控制' not in wiring_text:
                warns.append('闸门6B 接线单缺少「不控制什么」列/说明'
                             '——一张图被当多张用是主要污染源')
    if mode in ('M0', 'M1'):
        for i, line in enumerate(text.split('\n'), 1):
            if FAKE_VERIFY.search(line) and not NEG_CTX.search(line):
                fails.append(f'闸门6B 虚假核验断言（第 {i} 行，形态 {mode}）'
                             '——本包看不到图，不得声称已核验/与资产图册一致')
                break
    return mode


# ============================================================================
# H3 六段式适配（2026-11-07）
# ============================================================================
# 病根：闸门 0~6 原本只认本 skill 的【画幅风格】+【时间轴分镜】容器。H3 六段式走
# MiniMax 官方另一套结构，parse_units 切不出单元 → main 直接 exit 2（「未找到投喂单元」）。
# 于是总控 stage 2' 对 H3 稿只能报 SKIP(无适配门禁)。
#
# 「闸门不存在」比「闸门报红」危险一个量级：前者让一份没被任何闸门看过的稿子
# 一路绿灯到出片。所以这里把六道闸门映射到 H3 结构上——**能映射的映射，映不射的
# 换等价判据，不假跑、不空转**。
#
#   闸门0 结构完整性 → 六字段齐全 + 字段顺序 + <d> 配对 + [Shot N] 从 1 连续
#   闸门1 节奏档位   → 单段镜数（1 镜太慢 / ≥6 镜太碎）+ 镜长雷同；认「节奏豁免」申报
#   闸门2 台词时长   → 段级：字数 ÷ 7 字/秒 对段长（基准换算见 H3_CHARS_PER_SEC）
#   闸门3 字数上限   → H3 不吃 1900/2000 词数档 → 换判「非 <d> 区禁中文」（H3 fields 英文铁律）
#   闸门4 可投喂语义 → 跨段引用话术（单段生成看不到上一段）
#   闸门5 图片上限   → <Picture N> 去重数 ≤ 分档上限
#   闸门6A 编号一致  → Subject / Picture 从 1 连续 + 引用不越界
#   闸门6B 素材形态  → H3 无 M0/M1/M2 概念 → 换判「Picture 有定义 + retention 覆盖全部 Subject」
#
# 闸门3 基准换算：sd-qc 的 1900/2000 字是**中文投喂单元**的词数上限，H3 prompt 是英文、
# 且技能库明确「词数不硬卡 500」，直接套会误杀。换判中文字段值——这是 H3 官方规范里
# 的硬性要求（fields 英文，仅 <d>[Chinese]…</d> 块允许中文），比词数有意义得多。
#
# 闸门2 基准换算：中文投喂单元用 6 字/秒（新闻播报速度）。H3 单段 10s 的实测舒适区是
# 45~70 字（技能库铁律「台词 45–70 字/10s」），上限 70/10 = 7 字/秒。故 H3 取 7.0，
# 不是 6.0——照抄 6.0 会把库里明确允许的 70 字/10s 判成超标。
H3_FIELDS = ('subject_definitions', 'summary', 'retention_analysis',
             'detailed_description', 'overall_soundscape', 'non_diegetic_music')
H3_CHARS_PER_SEC = 7.0      # 最快档：70 字 / 10s（库内铁律上限）
H3_COMFORT_PER_SEC = 5.5    # 舒适档：55 字 / 10s（再快需标注快念，非缺陷）
H3_IMPOSSIBLE_PER_SEC = 9.0  # 物理极限：中文配音上限约 8~9 字/秒，超此值不是「快念」能救的

# 段头：# SEG01 · S01 · 00:00–00:10 · 标题（合订稿）或 ### 第1段 / ### 段1
RE_H3_SEG_HEAD = re.compile(r'^#{1,4}\s*((?:SEG|EP)?\s*\d+[^\n]*)$', re.M)
RE_H3_FENCE = re.compile(r'```(?:text|prompt)?\s*\n(.*?)```', re.S)
RE_H3_SPAN = re.compile(r'(\d{1,2}):(\d{2}(?:\.\d+)?)\s*[-–—~～]\s*(\d{1,2}):(\d{2}(?:\.\d+)?)')
# 只认行首的 [Shot N] 定义。正文里的 (appears in [Shot 1]) 是**引用**，锚行首会把
# 3 镜算成 11 镜（镜头机检 踩过同一个坑）。
RE_H3_SHOT_DEF = re.compile(r'^\[Shot\s*(\d+)\]', re.M)
RE_H3_AT = re.compile(r'\bAt\s+(\d{1,2}):(\d{2})(?:\.(\d{1,3}))?')
# 台词块：<d>[Chinese] …</d>；方括号语言标记可省
RE_H3_D = re.compile(r'<d>\s*(?:\[[A-Za-z]+\])?\s*(.*?)</d>', re.S)
RE_H3_EXEMPT = re.compile(r'节奏豁免')
# 跨段引用（单段生成看不到上一段，这类话术是无效指令）
H3_XSEG_PHRASES = ['previous segment', 'last segment', 'as in the previous', 'continuing from the previous',
                   'same as before', 'like the last shot', '上一段', '上段', '承接上一', '接上一段', '接上一分镜',
                   '与上段相同', '延续上段']


def is_h3(text):
    """判是不是 H3 六段式。至少 subject_definitions 与 detailed_description 同在才算。"""
    if '【画幅风格】' in text:
        return False
    return bool(re.search(r'^\s*subject_definitions\s*:', text, re.M)
                and re.search(r'^\s*detailed_description\s*:', text, re.M))


def _sec(mm):
    """At MM:SS.mmm → 秒。"""
    s = int(mm.group(1)) * 60 + int(mm.group(2))
    if mm.group(3):
        s += int(mm.group(3)) / (10 ** len(mm.group(3)))
    return s


def parse_h3_units(text):
    """切 H3 单元 → [(标题, 段长秒, 正文)]。

    以「含 subject_definitions 的代码框」为准（比段头可靠：单段 SEG 文件没有 ###）。
    段头只用来取标题与段长（合订稿段头写 00:00–00:10）。
    """
    heads = [(m.start(), m.group(1).strip()) for m in RE_H3_SEG_HEAD.finditer(text)]
    units = []
    for fm in RE_H3_FENCE.finditer(text):
        body = fm.group(1)
        if 'subject_definitions' not in body:
            continue
        title, dur = 'H3段%d' % (len(units) + 1), 10.0
        for pos, raw in heads:
            if pos < fm.start():
                title = raw
            else:
                break
        sp = RE_H3_SPAN.search(title)
        if sp:
            s = int(sp.group(1)) * 60 + float(sp.group(2))
            e = int(sp.group(3)) * 60 + float(sp.group(4))
            if e > s:
                dur = round(e - s, 3)
        units.append((title, dur, body))
    return units


def parse_h3_shots(body, dur):
    """切 [Shot N] → [(镜号, 起秒, 止秒, 全文)]。

    时码 `At 00:03.500` 是软切点提示但仍是唯一可用的时间锚。缺时码时：首镜从 0 起，
    后续镜沿用前一镜起点（不臆造均分——均分会把台词时长判定变成猜的）。
    """
    defs = list(RE_H3_SHOT_DEF.finditer(body))
    if not defs:
        return []
    starts = []
    for i, m in enumerate(defs):
        nxt = defs[i + 1].start() if i + 1 < len(defs) else len(body)
        at = RE_H3_AT.search(body, m.start(), nxt)
        if at:
            starts.append(_sec(at))
        elif i == 0:
            starts.append(0.0)
        else:
            starts.append(None)
    for i, v in enumerate(starts):
        if v is None:
            starts[i] = starts[i - 1] if i else 0.0
    shots = []
    for i, m in enumerate(defs):
        s = starts[i]
        e = starts[i + 1] if i + 1 < len(starts) else dur
        if e <= s:            # 时码写反或末镜超段长 → 兜到段尾，不静默给 0 秒
            e = max(dur, s)
        text = body[m.start():(defs[i + 1].start() if i + 1 < len(defs) else len(body))]
        shots.append((int(m.group(1)), s, e, text))
    return shots


def h3_dialogue(body):
    """取全部 <d> 台词净文本。"""
    return [d.strip() for d in RE_H3_D.findall(body)]


def _h3_chars(line):
    """台词字数：与 speech_seconds 同口径（汉字 + 字母数字，标点不计）。"""
    return len(re.findall(r'[\u4e00-\u9fff\w]', line))


def check_h3(text, a, fails, warns, infos):
    """H3 六段式版六道闸门。返回单元数。"""
    units = parse_h3_units(text)
    exempt = bool(RE_H3_EXEMPT.search(text))
    lim = img_limit(a.model, a.img_limit)

    print(f'投喂单元：{len(units)} 段（H3 六段式）  |  闸门2 判定基准：{H3_CHARS_PER_SEC} 字/秒'
          f'（库内铁律 45–70 字/10s 上限）  |  闸门6B：Picture 定义 + retention 覆盖'
          f'  |  节奏豁免：{"认" if exempt else "无"}\n')

    for ui, (title, dur, body) in enumerate(units, 1):
        # ---- 闸门0 · 结构完整性 ----
        pos = {}
        for f in H3_FIELDS:
            m = re.search(r'^\s*' + f + r'\s*:', body, re.M)
            if not m:
                fails.append(f'闸门0 段{ui}：缺字段 {f}:')
            else:
                pos[f] = m.start()
        if len(pos) == len(H3_FIELDS):
            order = [f for f, _ in sorted(pos.items(), key=lambda kv: kv[1])]
            if order != list(H3_FIELDS):
                fails.append(f'闸门0 段{ui}：字段顺序错（实为 {" > ".join(order)}）'
                             f'——官方六段式顺序固定，错序会被解析成别的字段')
        if body.count('<d>') != body.count('</d>'):
            fails.append(f'闸门0 段{ui}：<d>/</d> 数量不等（{body.count("<d>")} vs {body.count("</d>")}）'
                         f'——台词块未闭合会让后面所有英文被念出来')
        shots = parse_h3_shots(body, dur)
        if not shots:
            fails.append(f'闸门0 段{ui}：无 [Shot N] 镜头定义 —— H3 靠它切镜，一个都没有等于没分镜')
        else:
            nums = [n for n, _, _, _ in shots]
            if nums != list(range(1, len(nums) + 1)):
                fails.append(f'闸门0 段{ui}：镜号不连续 {nums}（应从 1 起连续）')

        dl = h3_dialogue(body)
        chars = sum(_h3_chars(d) for d in dl)
        pics = sorted({int(x) for x in re.findall(r'<Picture\s*(\d+)>', body)})
        subs = sorted({int(x) for x in re.findall(r'<Subject\s*(\d+)>', body)})
        print(f'--- 段{ui}: {title}')
        print(f'    镜数={len(shots)}  段长={dur}s  台词={len(dl)} 句/{chars} 字'
              f'  Subject={subs}  Picture={pics}')

        # ---- 闸门1 · 节奏档位 ----
        if not exempt:
            if len(shots) == 1 and dur >= 8:
                warns.append(f'闸门1 段{ui}：{dur}s 只有 1 镜（one-take）'
                             f'——若非刻意长镜，观众注意力在第 3 秒就开始掉；需写「节奏豁免」申报')
            if len(shots) >= 6:
                warns.append(f'闸门1 段{ui}：{dur}s 切 {len(shots)} 镜（均 {dur / len(shots):.1f}s）'
                             f'——H3 单段内切太多，模型跟不上且身份连续性会掉')
            if len(shots) >= 4:
                from collections import Counter
                lens = [round(e - s, 2) for _, s, e, _ in shots]
                top = Counter(lens).most_common(1)[0]
                if top[1] / len(lens) >= 0.7 and len(set(lens)) > 1:
                    warns.append(f'闸门1 段{ui}：镜长雷同（{top[0]}s × {top[1]}/{len(lens)}）')
        else:
            infos.append(f'闸门1 段{ui}：已申报节奏豁免，跳过镜数档位判定（豁免本身需人眼认账）')

        # ---- 闸门2 · 台词时长（段级）----
        budget = H3_CHARS_PER_SEC * (dur + a.tol)
        comfort = H3_COMFORT_PER_SEC * dur
        # 两级判定：超最快档 = warn（靠快念能救）；超物理极限 = FAIL（只能删台词）。
        # 只有 warn 级时，一份 110 字/10s 的稿子照样全绿放行——那是 fail-open。
        if chars > H3_IMPOSSIBLE_PER_SEC * dur:
            fails.append(f'闸门2 段{ui}：台词 {chars} 字 / {dur}s = {chars / dur:.1f} 字/秒，'
                         f'超物理极限 {H3_IMPOSSIBLE_PER_SEC} 字/秒 → 任何配音员都念不完，必须删台词')
        elif chars > budget:
            warns.append(f'闸门2 段{ui}：台词 {chars} 字 / {dur}s = {chars / dur:.1f} 字/秒，'
                         f'超最快档 {H3_CHARS_PER_SEC} 字/秒（上限约 {budget:.0f} 字）→ 真念不完')
        elif chars > comfort:
            infos.append(f'闸门2 段{ui}：台词 {chars} 字 / {dur}s = {chars / dur:.1f} 字/秒，'
                         f'需快念（非缺陷，但配音要按快档选人）')
        # 镜级分布：有 At 时码时给到秒，供导演核对表演余量
        for no, s, e, stext in shots:
            sdl = h3_dialogue(stext)
            if not sdl:
                continue
            sc = sum(_h3_chars(d) for d in sdl)
            need = sc / H3_CHARS_PER_SEC
            if need > (e - s) + a.tol:
                infos.append(f'闸门2 段{ui} 镜头{no}：{len(sdl)} 句 {sc} 字需 {need:.1f}s，'
                             f'时码段仅 {e - s:.1f}s（时码是软提示，段级未超标即不判红）')

        # ---- 闸门3 · 换判据：非 <d> 区禁中文 ----
        stripped = RE_H3_D.sub(' ', body)
        cjk_out = re.findall(r'[\u4e00-\u9fff]', stripped)
        if cjk_out:
            sample = ''.join(cjk_out[:12])
            fails.append(f'闸门3 段{ui}：<d> 之外出现 {len(cjk_out)} 个汉字（如「{sample}」）'
                         f'——H3 六段式字段必须英文，中文只许待在 <d>[Chinese]…</d> 内')

        # ---- 闸门4 · 跨段引用 ----
        # 只查**动作/声音描述区**（detailed_description 之后）。subject_definitions 与
        # retention_analysis 里的「continuing the previous segment's last frame」是
        # **图片 provenance 注释**——那张图本身就是上一段末帧，模型看图即得信息，
        # 不需要回忆上一段。把元信息当无效指令判红，会误杀正确的尾帧链写法（实测
        # 《墨未干》SEG02~08 全中，7 段假红）。真无效指令长这样：
        # 「she repeats the gesture from the previous segment」——模型既没上一段视频
        # 也没上一段的动作文本，纯瞎猜。
        m_dd = re.search(r'^detailed_description\s*:', body, re.M)
        act = body[m_dd.start():] if m_dd else body
        low = act.lower()
        for bad in H3_XSEG_PHRASES:
            if bad in low:
                fails.append(f'闸门4 段{ui}：动作描述区含跨段引用「{bad}」——'
                             f'单段生成看不到上一段，这是无效指令（图片 provenance 注释不算）')

        # ---- 闸门5 · 图片上限 ----
        if len(pics) > lim:
            fails.append(f'闸门5 段{ui}：引用 {len(pics)} 个 <Picture N> > {lim}（model={a.model} 上限）')

        # ---- 闸门6A · 编号一致性 ----
        if pics and pics != list(range(1, len(pics) + 1)):
            fails.append(f'闸门6A 段{ui}：<Picture N> 编号不连续 {pics}（应从 Picture 1 起连续）')
        if subs and subs != list(range(1, len(subs) + 1)):
            fails.append(f'闸门6A 段{ui}：<Subject N> 编号不连续 {subs}（应从 Subject 1 起连续）')
        # 引用不越界：正文提到但没定义
        def_block = body.split('summary:', 1)[0]
        defined_sub = {int(x) for x in re.findall(r'<Subject\s*(\d+)>', def_block)}
        defined_pic = {int(x) for x in re.findall(r'<Picture\s*(\d+)>', def_block)}
        ghost_sub = [n for n in subs if n not in defined_sub]
        ghost_pic = [n for n in pics if n not in defined_pic]
        if ghost_sub:
            fails.append(f'闸门6A 段{ui}：引用了未定义的 <Subject {ghost_sub}>'
                         f'——模型会凭空造一个人出来')
        if ghost_pic:
            fails.append(f'闸门6A 段{ui}：引用了未定义的 <Picture {ghost_pic}>'
                         f'——用户会去挂一张不存在的图')

        # ---- 闸门6B · 换判据：接线等价物 ----
        if not defined_pic and pics:
            fails.append(f'闸门6B 段{ui}：有 <Picture N> 引用但 subject_definitions 无 Picture 定义行')
        for n in sorted(defined_pic):
            ln = re.search(r'^<Picture\s*%d>[^\n]*' % n, body, re.M)
            if ln and len(ln.group(0)) < 40:
                warns.append(f'闸门6B 段{ui}：<Picture {n}> 定义过短（{len(ln.group(0))} 字符）'
                             f'——首帧构图没写清，模型会自由发挥')
        # retention 覆盖：定义了却没写保留策略 = 跨镜一致性没落地
        ret_m = re.search(r'^retention_analysis\s*:(.*?)(?=^detailed_description\s*:)', body, re.M | re.S)
        ret = ret_m.group(1) if ret_m else ''
        missing = [n for n in sorted(defined_sub) if not re.search(r'<Subject\s*%d>' % n, ret)]
        if missing:
            fails.append(f'闸门6B 段{ui}：Subject {missing} 已定义但 retention_analysis 无保留条目'
                         f'——这段的身份一致性没有落地契约，跨镜必漂')

    return len(units)


def speech_seconds(line, tone):
    """估算台词秒数 → (最快可行, 最慢舒适, 字数, lo, hi)
    need_fast = n/hi + pause  ← ★判定基准（V7.3.0：hi 通常 = 6 字/秒）
    need_slow = n/lo + pause  ← 舒适参考
    """
    lo, hi = SPEED_DEFAULT[0], SPEED_DEFAULT[1]
    for pat, a, b, _ in SPEED_BANDS:
        if re.search(pat, tone):
            lo, hi = a, b
            break
    n = len(re.findall(r'[\u4e00-\u9fff\w]', line))
    pause = sum(line.count(c) * p for c, p in PAUSE)
    return n / hi + pause, n / lo + pause, n, lo, hi


def self_test():
    """闸门自身解析自检（★2026-10-14 Agent 新增）。

    锁两类「静默失效」：① 小数秒解算（`.5` 曾被算成 0.05s）；② 投喂单元切分。
    这两类一旦失手，闸门会照打 PASS——假 PASS 比假 FAIL 危险一个量级。
    """
    ok = 0
    if frac_to_sec('5') != 0.5 or frac_to_sec('50') != 0.5 or frac_to_sec('05') != 0.05 \
       or frac_to_sec(None) != 0.0:
        print('FAIL self-test: frac_to_sec 位数换算错误（.5 应为 0.5s，.05 应为 0.05s）'); ok = 1
    sh = parse_shots('【时间轴分镜】\n'
                     '00:00-00:04 [镜头1] 中景。甲。\n'
                     '00:04-00:08 [镜头2] 近景。甲。\n'
                     '00:08-00:10.5 [镜头3] 特写。甲。\n'
                     '00:10.5-00:15 [镜头4] 全景。甲。')
    if len(sh) != 4:
        print(f'FAIL self-test: parse_shots 应解析 4 镜，实得 {len(sh)}（丢镜即本用例拦截目标）'); ok = 1
    elif abs(sh[2][2] - 10.5) > 1e-9 or abs(sh[3][1] - 10.5) > 1e-9:
        print(f'FAIL self-test: 00:10.5 应解为 10.5s（旧缺陷为 10.05s），实得 {sh[2][2]}'); ok = 1
    unit_md = ('## 【投喂单元 1/1 · 段1】\n'
               '```text\n【画幅风格】16:9 横屏\n【时间轴分镜】\n'
               '00:00-00:04 [镜头1] 中景 · 平视 · 固定。甲开口。声音：无。台词：【甲：“你好。”】\n'
               '```\n')
    us = parse_units(unit_md)
    if len(us) != 1 or '【画幅风格】' not in us[0][1]:
        print(f'FAIL self-test: parse_units 应切出 1 个投喂单元，实得 {len(us)}'); ok = 1
    # ★2026-10-17 闸门5 分档双向用例（原实现写死 >9，两向都会判错）
    #   误杀向：2.5 挂 12 张，文档允许 30 → 必须判合规（旧实现 FAIL）
    if img_gate_check(12, '2.5')[0]:
        print('FAIL self-test: 闸门5 在 model=2.5 挂 12 图应合规（上限 30），旧写死 9 会误杀'); ok = 1
    elif not img_gate_check(31, '2.5')[0]:
        print('FAIL self-test: 闸门5 在 model=2.5 挂 31 图应超限（上限 30），实判合规'); ok = 1
    #   漏放向：2.0 挂 12 张，上限 9 → 必须判超限（旧实现只到 >9 才拦，2~9 张全放过）
    if not img_gate_check(12, '2.0')[0]:
        print('FAIL self-test: 闸门5 在 model=2.0 挂 12 图应超限（上限 9），实判合规'); ok = 1
    elif img_gate_check(5, '2.0')[0]:
        print('FAIL self-test: 闸门5 在 model=2.0 挂 5 图应合规（粉丝实测 ≥3 可跑通），实判超限'); ok = 1
    elif not img_gate_check(10, 'h3')[0]:
        print('FAIL self-test: 闸门5 在 model=h3 挂 10 图应超限（上限 9），实判合规'); ok = 1
    elif img_gate_check(40, '2.5', 40)[0]:
        print('FAIL self-test: 闸门5 --img-limit 覆盖失效（40 应放行 40 图）'); ok = 1

    # ★2026-11-07 H3 六段式适配用例
    #   锁三件事：① 只认行首 [Shot N] 定义（正文引用不能当定义，否则镜数虚高）
    #            ② At 时码算出真镜长（闸门2 段级+镜级都靠它）
    #            ③ <d> 外汉字要被抓到（这是 H3 版闸门3 换的判据）
    h3_txt = (
        '### SEG01 · S01 · 00:00–00:10 · 测试\n\n```text\n'
        'subject_definitions:\n'
        '<Subject 1> is the woman in a deep wine-red robe with a burn scar on her left index fingertip, long enough to pass.\n\n'
        'summary:\n[reference generation] <Subject 1> presses a seal, beginning from <Picture 1>.\n\n'
        'retention_analysis:\n'
        '<Subject 1> (appears in [Shot 1]): fully_preserved - the wine-red robe and the burn scar are retained.\n'
        '<Picture 1> ([Shot 1] first frame): fully_preserved - the opening composition is retained.\n\n'
        'detailed_description:\n'
        'Chinese 3D animation rendering with sculpted facial planes and physically based silk.\n'
        '[Shot 1] A 100mm macro close-up from a 45-degree high angle begins from <Picture 1>: the scroll fills the frame.\n'
        '<d>[Chinese] 别动那卷。</d> Her brows pull together.\n\n'
        '[Shot 2] At 00:03.500, the shot cuts to a 50mm medium shot at eye level: <Subject 1> lifts her chin.\n'
        '<d>[Chinese] 这卷不是御赐那卷。</d> Her jaw sets.\n\n'
        '[Shot 3] At 00:07.000, the shot cuts to an 85mm close-up of the woman from a slight low angle.\n'
        '<d>[Chinese] 墨不该洇。</d>\n\n'
        'overall_soundscape:\nQuiet stone room tone with a faint hollow resonance.\n\n'
        'non_diegetic_music:\nA solo guqin plucked at a slow even pace.\n```\n')
    if not is_h3(h3_txt):
        print('FAIL self-test: is_h3 应认出六段式样例'); ok = 1
    if is_h3('## 【投喂单元 1/1】\n```text\n【画幅风格】16:9\n```'):
        print('FAIL self-test: is_h3 误把 sd-qc 投喂单元判成 H3'); ok = 1
    hu = parse_h3_units(h3_txt)
    if len(hu) != 1 or abs(hu[0][1] - 10.0) > 1e-6:
        print(f'FAIL self-test: parse_h3_units 应切 1 段/10s，实得 {len(hu)} 段'
              f'{" / %ss" % hu[0][1] if hu else ""}'); ok = 1
    hs = parse_h3_shots(hu[0][2], hu[0][1]) if hu else []
    if len(hs) != 3:
        print(f'FAIL self-test: parse_h3_shots 应切 3 镜，实得 {len(hs)}'
              f'（正文 reference 里的 [Shot 1] 被当定义就会多算）'); ok = 1
    elif abs(hs[0][1]) > 1e-9 or abs(hs[0][2] - 3.5) > 1e-9 or abs(hs[2][2] - 10.0) > 1e-9:
        print(f'FAIL self-test: H3 时码解算错（应为 0~3.5 / 3.5~7 / 7~10），实得 '
              f'{[(round(a, 2), round(b, 2)) for _, a, b, _ in hs]}'); ok = 1
    hd = h3_dialogue(hu[0][2]) if hu else []
    if len(hd) != 3 or hd[0] != '别动那卷。':
        print(f'FAIL self-test: h3_dialogue 应取 3 句且首句「别动那卷。」，实得 {hd[:3]}'); ok = 1
    if sum(_h3_chars(d) for d in hd) != 4 + 8 + 4:
        print(f'FAIL self-test: H3 台词字数口径错（应 4+8+4=16 字，标点不计），实得 '
              f'{sum(_h3_chars(d) for d in hd)}'); ok = 1
    # <d> 外汉字必须被抓到（闸门3 换的判据）
    bad_h3 = h3_txt.replace('sculpted facial planes', '雕刻感面部结构')
    if not re.findall(r'[\u4e00-\u9fff]', RE_H3_D.sub(' ', parse_h3_units(bad_h3)[0][2])):
        print('FAIL self-test: <d> 外汉字漏检（H3 版闸门3 会假绿）'); ok = 1
    # 闸门4 双向用例：Picture 的 provenance 注释不抓；动作描述区的跨段引用要抓
    import io as _io, contextlib, types
    _ns = types.SimpleNamespace(model='h3', tol=0.8, img_limit=0, assets=9)
    _prov = h3_txt.replace(
        '<Picture 1> is the first frame of [Shot 1]',
        "<Picture 1> is the first frame of [Shot 1], continuing the previous segment's last frame")
    _f1, _w1, _i1 = [], [], []
    with contextlib.redirect_stdout(_io.StringIO()):
        check_h3(_prov, _ns, _f1, _w1, _i1)
    if any('闸门4' in x for x in _f1):
        print('FAIL self-test: 闸门4 把 Picture 的 provenance 注释当跨段引用'
              '（会误杀尾帧链写法，实测《墨未干》7 段假红）'); ok = 1
    _bad4 = h3_txt.replace('Her jaw sets.', 'She repeats the gesture from the previous segment.')
    _f2, _w2, _i2 = [], [], []
    with contextlib.redirect_stdout(_io.StringIO()):
        check_h3(_bad4, _ns, _f2, _w2, _i2)
    if not any('闸门4' in x for x in _f2):
        print('FAIL self-test: 闸门4 漏检动作描述区的跨段引用（模型会去猜上一段）'); ok = 1
    # 闸门2 两级判定：超最快档只 warn，超物理极限必须 FAIL
    #   （只有 warn 级时，110 字/10s 的稿子照样全绿放行 = fail-open）
    _long = h3_txt.replace('<d>[Chinese] 别动那卷。</d>',
                           '<d>[Chinese] ' + '这是一句非常长的台词' * 10 + '</d>')
    _f3, _w3, _i3 = [], [], []
    with contextlib.redirect_stdout(_io.StringIO()):
        check_h3(_long, _ns, _f3, _w3, _i3)
    if not any('闸门2' in x for x in _f3):
        print('FAIL self-test: 闸门2 对超物理极限台词未判 FAIL（100+ 字/10s 会全绿放行）'); ok = 1

    if not ok:
        print('[+] gate_check self-test PASSED')
    return ok


def emit(fails, warns, infos, mode, fmt_label):
    """统一结果输出与退出码（两种格式共用，保证口径一致）。"""
    print()
    print('=== 结果 ===')
    if fails:
        print(f'FAIL {len(fails)} 条：')
        for x in fails:
            print('  ✗', x)
    if warns:
        print(f'WARN {len(warns)} 条：')
        for x in warns:
            print('  !', x)
    if infos:
        print(f'INFO {len(infos)} 条（非缺陷，仅提示）：')
        for x in infos:
            print('  i', x)
    if not fails and not warns:
        print('  六道闸门全过（0 FAIL 0 WARN）')
    print(f'\n汇总：FAIL={len(fails)}  WARN={len(warns)}  INFO={len(infos)}  '
          f'素材形态={mode}  格式={fmt_label}')
    sys.exit(1 if fails else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path', nargs='?')
    ap.add_argument('--model', default='2.5')
    ap.add_argument('--assets', type=int, default=9, help='项目资产库总图数')
    ap.add_argument('--img-limit', type=int, default=0, dest='img_limit',
                    help='闸门5 单组图片上限手动覆盖（0=按 --model 分档：2.5→30 / 2.0→9 / h3→9）。'
                         '2026-10-17 新增：原实现写死 9，不读模型')
    ap.add_argument('--mode', default='auto', choices=['auto', 'M0', 'M1', 'M2', 'm0', 'm1', 'm2'],
                    help='素材形态（V7.3.0）：auto=按交付稿首行「素材形态：Mx」声明判定，'
                         '未声明时按默认 M1 并告警。权威 = references/asset-delivery-modes.md')
    ap.add_argument('--tol', type=float, default=0.8,
                    help='闸门2 判定容差(s)：V7.3.0 以最快档 6 字/秒为判定基准，'
                         '仅当「字数÷6 + 停顿 > 镜长 + tol」才判真念不完。默认 0.8')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()

    if a.self_test:
        sys.exit(self_test())
    if not a.path:
        ap.print_help(); sys.exit(2)

    with open(a.path, encoding='utf-8') as source:
        text = source.read()
    units = parse_units(text)
    h3 = (not units) and is_h3(text)
    if not units and not h3:
        print('未找到投喂单元（## 【投喂单元 N/M】格式），也不是 H3 六段式'
              '（缺 subject_definitions / detailed_description 字段）')
        print('  说明：本脚本吃两种格式——sd-qc 投喂单元容器，或 MiniMax H3 六段式。'
              '两者都不是，说明这份文件不是投喂稿。')
        sys.exit(2)

    warns, fails, infos = [], [], []
    print(f'=== 六道闸门校验 · {os.path.basename(a.path)} · model={a.model}'
          f' · 格式={"H3六段式" if h3 else "sd-qc投喂单元"} ===')

    if h3:
        check_h3(text, a, fails, warns, infos)
        emit(fails, warns, infos, 'M1(H3 多图参考)', 'H3六段式')

    mode = check_asset_mode(text, a.mode, fails, warns)

    print(f'投喂单元：{len(units)} 段  |  闸门2 判定基准：最快档 6 字/秒（V7.3.0）'
          f'  |  素材形态：{mode}（闸门6B · V7.3.0）\n')

    # ---- 闸门 0 · 结构完整性自检（防字符损坏导致下游全漏检）----
    previous_no = None
    for ui, (title, body) in enumerate(units, 1):
        for m in re.finditer(r'【[^】\n]*$', body, re.M):
            fails.append(f'闸门0 段{ui}：【 未闭合（行尾缺 】）→ {m.group(0)[:40]}')
        if body.count('【') != body.count('】'):
            fails.append(f'闸门0 段{ui}：【/】数量不等（{body.count("【")} vs {body.count("】")}）')
        for m in re.finditer(r'台词：【[^】\n]*\n', body):
            fails.append(f'闸门0 段{ui}：台词行未见 】 收尾 → {m.group(0)[:40]}')
        # 镜号连续
        nums = [int(x) for x in GC_SHOT_NO_RE.findall(body)]
        if nums:
            if (nums != list(range(nums[0], nums[0] + len(nums))) or nums[0] < 1
                    or (previous_no is not None and nums[0] not in (1, previous_no + 1))):
                fails.append(f'闸门0 段{ui}：镜号不连续 {nums}')
            previous_no = nums[-1]
        # 七段式必备字段（2026-10-09：【接续状态】尾行已废止，从必备列表移除）
        for f in ['【画幅风格】', '【场景资产】', '【核心人物】', '【站位声明】', '【时间轴分镜】']:
            if f not in body:
                fails.append(f'闸门0 段{ui}：缺字段 {f}')
        if '【接续状态】' in body:
            fails.append(f'闸门0 段{ui}：出现已废止的【接续状态】栏（2026-10-09 废止，机检 C11 反转为残留拦截）')

    for ui, (title, body) in enumerate(units, 1):
        shots = parse_shots(body)
        lines = parse_lines(body)
        dur = (shots[-1][2] - shots[0][1]) if shots else 0
        chars = len(body)
        figs = sorted(set(int(x) for x in re.findall(r'图(\d+)', body)))
        print(f'--- 段{ui}: {title}')
        print(f'    镜数={len(shots)}  段长={dur}s  字数={chars}  引用图号={figs}')

        # 闸门1 节奏档位：10s 以上只有 1-2 镜
        if dur >= 10 and len(shots) <= 2:
            warns.append(f'闸门1 段{ui}：{dur}s 只有 {len(shots)} 镜，需慢节奏白名单或补标点镜')
        # 闸门1b 镜长分布
        if shots:
            lens = [e - s for _, s, e, _ in shots]
            if len(lens) >= 4:
                from collections import Counter
                top = Counter(lens).most_common(1)[0]
                if top[1] / len(lens) >= 0.7:
                    warns.append(f'闸门1 段{ui}：镜长雷同（{top[0]}s × {top[1]}/{len(lens)}）')

        # 闸门2 台词时长（以最快档 6 字/秒为判定基准）
        for role, tone, line, _ in lines:
            if not tone:
                fails.append(f'闸门2 段{ui}：台词缺语气位「{role}」（C16b）')
        for index, (no, s, e, shot_text) in enumerate(shots):
            dialogue = parse_lines(shot_text)
            if not dialogue:
                continue
            needs = [speech_seconds(line, tone) for _, tone, line, _ in dialogue]
            need_fast = sum(item[0] for item in needs)
            mid = sum((item[0] + item[1]) / 2 for item in needs)
            # 只有末镜显式声明定格时扣减；否定定格和普通收尾不扣秒。
            freeze = re.search(r'(?:末|最后)\s*([0-9]+(?:\.[0-9]+)?|一)\s*秒\s*(?:硬)?定格', shot_text)
            reserve = 0.0
            if index == len(shots) - 1 and freeze and not re.search(
                    r'不|非|无|禁止|取消', shot_text[max(0, freeze.start() - 4):freeze.start()]):
                reserve = 1.0 if freeze.group(1) == '一' else float(freeze.group(1))
            budget = max(0.0, e - s - reserve)
            if need_fast > budget + a.tol:
                warns.append(f'闸门2 段{ui} 镜头{no}：{len(dialogue)} 句累计最快需 '
                             f'{need_fast:.1f}s，可用仅 {budget}s → 真念不完')
            elif mid > budget + a.tol:
                infos.append(f'闸门2 段{ui} 镜头{no}：累计最快 {need_fast:.1f}s，'
                             f'标准档需 {mid:.1f}s，可用 {budget}s → 需快念（非缺陷）')

        # 闸门3 字数（★ 2026-10-13：按模型分档 —— 2.5 可吃更长提示词）
        w_soft, w_hard = (2600, 3000) if a.model == '2.5' else (1900, 2000)
        if chars > w_hard:
            fails.append(f'闸门3 段{ui}：字数 {chars} > {w_hard}（model={a.model} 硬上限），必须压缩')
        elif chars > w_soft:
            warns.append(f'闸门3 段{ui}：字数 {chars} 落在 {w_soft + 1}~{w_hard}（model={a.model}），建议压一轮')

        # 闸门4 可投喂语义
        for bad in ['接下一大分镜', '接下一段', '接分镜', '承接上一段', '接上段']:
            if bad in body:
                fails.append(f'闸门4 段{ui}：含交接话术「{bad}」')
        # 参数行应在代码框外
        for bad in ['9:16', '16:9', '21:9', '分辨率', 'aspect_ratio']:
            if re.search(r'(?<!【画幅风格】)…?' + re.escape(bad), body) and bad in ('aspect_ratio', '分辨率'):
                warns.append(f'闸门4 段{ui}：参数「{bad}」疑似留在代码框内')

        # 闸门5 单组图片数（★2026-10-17 改为按 A 锁模型分档，原写死 9 会误杀 2.5）
        over, img_lim = img_gate_check(len(figs), a.model, a.img_limit)
        if over:
            fails.append(f'闸门5 段{ui}：单段引用 {len(figs)} 个图号 > {img_lim}（model={a.model} 上限）')
        elif len(figs) > 9 and a.model == '2.5':
            infos.append(f'闸门5 段{ui}：单段引用 {len(figs)} 个图号（2.5 上限 {img_lim}，合规）'
                         f'——超过 9 张时请确认每张都有明确职责，多余图位会稀释一致性')

        # 闸门6A 编号一致性（图号是否在资产库范围内）
        oob = [f for f in figs if f > a.assets]
        if oob:
            fails.append(f'闸门6A 段{ui}：引用图号 {oob} 超出资产库（共 {a.assets} 图）')

    emit(fails, warns, infos, f'{mode}（闸门6B）', 'sd-qc投喂单元')


if __name__ == '__main__':
    main()
