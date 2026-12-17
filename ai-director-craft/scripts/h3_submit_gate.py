#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
h3_submit_gate.py —— H3 提示词「提交前」综合门禁（画风 + 结构 + 音频 + 去油/真实感 + 参考图 + 画风单点锁 + 白话直给）
============================================================================
立规矩（2026-11-09 · 用户拍板）：写 H3 六段式提示词，必须过本闸才交付 / 才跑视频。
目的：堵住两轮翻车根因 ——
  · YZ_H3__00105 出「真人实拍感 / 朝代混搭 / 横版」→ 画风闸对裸 markdown 是 SKIP 假绿
  · 稳婆 / 嬷嬷同频 → 同镜头多老妇开口 + 无独立声线

七道独立判据（A 画风 / B 结构 / C 音频 / D 参考图对账 / E 去油·真实感 / F 画风单点锁 / G 白话直给），全部 fail-closed（解析不到任何段 / 格式不对 → 直接 RED，不再 SKIP 假绿）：

  A. 画风（卡通画面门禁升级版，复用其 K1-K4 逻辑）
     - H3 文件**必须有 ```text 围栏块**，否则直接 RED（杜绝「无块 → SKIP → RED=0 假绿」）。
     - 有块则照常查 K1 卡通词根 / K2 五件参数+夹逼+CG锁 / K3 Negative 反卡通词 / K4 泛光词。

  B. 结构（复用 check_h3_six 的 L1-L6）
     - 六段式齐全 + 落点（处所绑定）/ 钉死（状态禁令）/ 无裸 retained。

  C. 音频（新增轻量门禁，纯文本正则，不依赖模型）
     - C1 同 Shot ≥2 角色开口 → YELLOW（提示核对声线，避免同频）
     - C2 开口角色未声明声线标签（VOICE: …）→ YELLOW
     -   C3 老年/侍女类角色（稳婆/嬷嬷/丫鬟/婆子/奴才/老仆）开口且未标 SILENT → RED（硬堵双老妇同频）

  D. 参考图对账（产出后验证，2026-11-14 新增）：读 mp4 / payload json 内嵌 workflow，
     溯源 Ref2VA 的 ref_image 输入，与 subject_definitions 定义角色对账。
       · 未定义角色出现在参考图 → RED（图定人物机制会把其特往纯女主镜头里塞，
         生暗部幽灵脸 / 镜中性别错乱 / 过渡丢人 —— YZ_H3__00131 翻车根因）
       · bypass(mode=4) 的参考图仍可能经 SetNode 缓存 / 直连进入 Ref2VA → 强制标注、不静默
     补上 GUI 直跑绕过 _run_h3.py 提交前守卫的缺口；--prompt 指定六段式稿以提取角色。

  E. 去油 / 真实感机检（2026-11-15 新增）：扫描 ```text 围栏块内的塑料/油腻/过度完美必禁词
     （颧骨油光 / 锐利眼高光 / 浓调色 / 完美皮肤词）。命中即 RED 并附替换写法；
     故意放过 §五 皮肤包的眶上缘薄油，且排除 "no warm LUT overlay" 等否定式，避免误伤去油稿。

  F. 画风单点锁（2026-11-15 新增）：治「一会真人风格，一会 3D 真实风格」的段间漂移。
     - F1 授权式区间句（sits/stays between photorealistic live-action and 2D cel-shaded anime）→ RED：
       它把风格从「点」改成「区间」，H3 每次采样在真人端↔动漫端取点 → 漂移被写进每次投喂。
     - F2 缺防真人锁（still reads as CG / rendered CG throughout）→ RED
     - F3 缺渲染类别名（3D Chinese animation / donghua / rendered CG）→ RED
     - F4 缺反卡通禁令（NO cel shading / NO ink outline / NO toon shading）→ RED
     排除式 `nothing between live-action and anime` 是否定、不是授权，故意放过（权威模板原文含此句）。
     权威：references/画风钉死铁律_严禁卡通_实战校准.md §七（三条旧说法冲突收编）。
  G. 白话直给（2026-11-15 新增）：只扫 `<d>[Chinese] ... </d>` 中文台词块，命中古装/文言敬语词 → RED。
     治「台词偏文言文、观众看不懂」。权威：short-drama-factory v4.9
     `references/dialogue-doctor-anti-ai.md` 维度5/6/7（物证+结论同轮直给 / 设定词当句翻成人话 / 快慢变速）。
     ⚠️ 冲突裁定早在 2026-11-11 就有（`ai-director-craft/references/dialogue-doctor-7d.md` 头部），
     但 E01/E02 十稿仍写成文言腔 —— 证明「裁定只写在文档里、没进机检」＝执行层照样失守。
     故本维度是把既有裁定落成字段，不是新增规则。只禁「腔调词」，不禁设定词（圣旨/宗谱/太子妃合法，
     但必须当句给出利害后果，见 v4.9 维度6）。静场段无中文台词 → 合法 0 红；有 `<d>[Chinese]` 却解析不到块 → RED。

用法：
  python h3_submit_gate.py <H3提示词文件 ...>
  python h3_submit_gate.py <file> --json
输出契约（与流水线对齐）：
  末尾打印 RESULT_RED=N RESULT_YELLOW=M；退出码 1 = 有红灯，0 = 全过。
"""
import io
import os
import re
import sys
import importlib.util
import contextlib

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(mod_name, py_path):
    """用 importlib 加载同目录下的中文名脚本，避免 import 中文模块名的问题。"""
    spec = importlib.util.spec_from_file_location(mod_name, py_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cartoon = _load("cartoon_gate", os.path.join(HERE, "卡通画面门禁.py"))
six = _load("h3six", os.path.join(HERE, "check_h3_six.py"))
h3ref = _load("h3ref", os.path.join(HERE, "h3_ref_audit.py"))

# ── 音频检查用到的正则（不依赖模型，纯文本）─────────────────────────
# ⚠️ 2026-11-15 修（第六十八轮收尾 · 实跑 v2 稿时发现的两处结构性错）：
#   ① H3 现行对白格式是 `(S3) <d>[Chinese] 台词</d>` —— 说话人在 <d> **外面**
#      （靠槽位或「X says」标识），<d> 内只有语言标签。旧 RE_DLG_CHAR 从 <d>
#      内部取名字，取到的是 `Chinese] 别拔！`；RE_OLD_SERVANT 因此永不命中
#      → C3「双老妇同频硬堵」自改成该格式起 **一次都没触发过**（红灯形同虚设）。
#   ② 画风句里裸写的 `All <d> dialogue…` 让旧配对正则 `<d>(.*?)</d>` 跨镜吞掉
#      下一处真对白的开标签，该标签随后被 strip_html 当 HTML 吃掉 → 整镜对白消失。
#      改为「按最近的 <d> 配 </d>」，不再依赖最短跨度。
RE_VOICE = re.compile(
    r"VOICE\s*:|vocal\s*:|声线\s*[:：]|voice\s*:"
    r"|(?:his|her|their|its)\s+voice\b", re.I)   # 散文体 "her voice is a low clear…" 同样是声明
RE_OLD_SERVANT = re.compile(
    r"稳婆|嬷嬷|丫鬟|侍女|婆子|奴才|老仆|老妈子|姨娘|陪房"
    r"|matron|midwife|maid|servant|housekeeper|nanny|elderly woman|old woman", re.I)
RE_LANG_TAG = re.compile(
    r"^\s*\[\s*(?:Chinese|English|Mandarin|Cantonese|Japanese|Korean|Thai|Vietnamese)\s*\]\s*", re.I)
RE_SLOT = re.compile(r"\(\s*S(\d+)\s*\)|<Subject\s+(\d+)>", re.I)
RE_HEAD_NAME = re.compile(r"^\s*([^\s：:，,。；;！!？?]{1,12})\s*[：:]")
RE_SAYER = re.compile(
    r"\b([A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-]+)?|She|He|They|she|he|they)\s+"
    r"(?:says|said|asks|asked|answers|answered|replies|replied|whispers|whispered|"
    r"mutters|muttered|calls|called|adds|added)\b")
RE_SILENT = re.compile(r"SILENT", re.I)


def _subject_entries(subj):
    """subject_definitions → {N: 该条全文}，切到下一条 <Subject 前为止。"""
    out = {}
    for part in re.split(r"(?=<Subject\s+\d+>)", subj):
        m = re.match(r"\s*<Subject\s+(\d+)>", part)
        if m:
            out[int(m.group(1))] = part.strip()
    return out


def _name_of(entry):
    """从 <Subject N> 条目里取人名：`is Lu Zhao, …` → Lu Zhao；`is 孙嬷嬷, …` → 孙嬷嬷。"""
    m = re.search(r"\bis\s+([A-Z][A-Za-z'\-]*(?:\s+[A-Z][A-Za-z'\-]*)?)", entry)
    if m:
        return m.group(1)
    m = re.search(r"is\s*([\u4e00-\u9fa5]{2,4})", entry)
    if m:
        return m.group(1)
    return ""


def _dialogs(shot):
    """取 [(start, end, inner)]。按最近的 <d> 配 </d>，防散文裸写的 <d> 吞掉下一句真对白。"""
    out = []
    for m in re.finditer(r"</d>", shot):
        s = shot.rfind("<d>", 0, m.start())
        if s != -1:
            out.append((s, m.start(), shot[s + 3:m.start()]))
    return out

# ── E. 去油 / 真实感机检（2026-11-15 新增）：堵"塑料/油腻/过度完美"必禁词 ──
# 四类必禁（出在 detailed_description / subject_definitions 的 ```text 围栏块内都算）：
#   E1 颧骨油光：sheen of oil across the cheek（锚定 cheek，故意放过 §五 眶上缘薄油）
#   E2 锐利眼高光：crisp catchlights / brightened with
#   E3 浓调色：rich controlled color grading / warm LUT overlay（排除 "no warm LUT overlay" 否定式）
#   E4 过度完美皮肤：flawless / porcelain / airbrushed / perfect skin（与"真实人物纹理"诉求相反）
RE_OIL_CHEEK = re.compile(r"sheen of oil across the cheek", re.I)
RE_OIL_SHARP = re.compile(r"crisp catchlights|brightened with", re.I)
RE_OIL_GRADE = re.compile(r"rich controlled color grading|(?<!no )warm LUT overlay", re.I)
RE_PERFECT_SKIN = re.compile(r"flawless skin|porcelain skin|porcelain complexion|smooth flawless|perfect skin|(?<!never )(?<!not )airbrushed", re.I)

# ── F. 画风单点锁（2026-11-15）：堵「授权式区间句」这个段间漂移源 ──────────
# 见 references/画风钉死铁律_严禁卡通_实战校准.md §七。
# F1 只抓「动词 + between」的授权式；`nothing between ...` / `no ... between ...` 是排除式，不匹配。
RE_STYLE_INTERVAL = re.compile(
    r"\b(?:sits?|stays?|lies?|falls?|hovers?|rests?|lands?)\s+between\b"
    r"|a look that[^.;]{0,80}\bbetween\b", re.I)
RE_STYLE_CATEGORY = re.compile(
    r"3D\s+(?:Chinese\s+)?animation|Chinese\s+3D\s+animation|3D\s+CG|"
    r"CG\s+render|rendered\s+CG|donghua", re.I)
RE_STYLE_ANTILIVE = re.compile(r"still reads as CG|rendered CG throughout|reads as CG", re.I)
RE_STYLE_ANTICARTOON = re.compile(r"no cel shading|no ink outline|no toon shading", re.I)

# ── G. 白话直给（2026-11-15）：只扫中文台词块，拦文言/古装敬语腔 ──────────
# 只收「腔调词」和「该翻译成人话的古语专名」，不收设定词本身（圣旨/宗谱/太子妃合法）。
RE_CLASSICAL_DLG = re.compile(
    r"您|莫怕|可否|一派胡言|死不足惜|名正言顺|魇着|怎的|失魂落魄|"
    r"太医|东宫|鹤顶红|当庭验|谋逆|岂敢|在下|不敢当|之乎者也|"
    r"何其|甚好|罢了|此乃|然则|姑且|免礼|有劳|恕我|请安|抄漏|"
    r"趁热用|这就请|死不足惜", re.I)


# ── A. 画风检查（卡通画面门禁升级版）────────────────────────────────
def style_block(path):
    """返回 (reds, yellows) 或 None（非 H3 文件，SKIP）。
    对 H3 文件：无围栏块直接 RED；有块则复用卡通门禁的 K1-K4 逻辑。"""
    text = io.open(path, encoding="utf-8", errors="ignore").read()
    is_h3 = bool(
        re.search(r"subject_definitions\s*:|detailed_description\s*:|summary\s*:", text, re.M)
        or re.search(r"H3|六段式|提示词|prompt", path, re.I)
    )
    pos, _ = cartoon.collect(text)
    if not pos:
        if is_h3:
            return ["A1 本文件被识别为 H3 提示词，但没有任何 ```text 围栏块 "
                    "→ 画风闸无法检查（SKIP≠PASS 假绿）。必须改成闸门认的围栏格式："
                    "用 ```text 包住正向提示词，且块内含五件可判定参数 + Negative 围栏块"], []
        return None  # 非 H3 文件（中文剧本 / 台账 / JSON 分镜表）→ SKIP，不制造假红
    # 有围栏块：复用卡通门禁逐块检查（K1-K4）。
    # ⚠️ 重定向其 stdout，避免卡通门禁的内部打印与下方 main 的统一打印重复。
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r, y = cartoon.check(path)
    return r, y


# ── A2. banned 模式静态守卫（H3 通道死信息 / 运镜降权）──────────────
# 注：六段式 ```text 围栏【内部】的 `Negative:` 小节是卡通门禁 K3 的反卡通词载体（必留，否则 K3 红），
#     此处只拦【围栏外】的顶层独立 negative_prompt 段落（H3 投喂不读，纯死信息）。
RE_BANNED_MOTION = re.compile(r"slow\s+push[-\s]?in|push-in\b", re.I)
RE_BANNED_NEG_TOP = re.compile(r"^#{1,3}\s*negative_prompt", re.M | re.I)

def banned_pattern_check(path):
    """检测 H3 投喂稿里的 banned 模式（运镜降权词 / 顶层死 negative 段落）。fail-closed。"""
    reds, yellows = [], []
    text = io.open(path, encoding="utf-8", errors="ignore").read()
    # 非 H3 文件（无六段式字段）→ SKIP，不误报
    if not re.search(r"subject_definitions\s*:|detailed_description\s*:|summary\s*:", text, re.M):
        return reds, yellows
    # A2a 降权运镜词：H3 本链不接受运镜指令（§2.37 运镜降权，实测 0 运镜），白写且打架 → 黄
    if RE_BANNED_MOTION.search(text):
        yellows.append("A2 检测到降权运镜词（slow push-in / push-in）→ H3 本链不接受运镜指令"
                       "（§2.37 运镜降权，实测 0 运镜），白写且与画面打架，删掉")
    # A2b 顶层独立 negative 段落（H3 投喂不读，纯死信息）→ 黄
    if RE_BANNED_NEG_TOP.search(text):
        yellows.append("A2 检测到顶层独立 negative_prompt 段落（H3 投喂不读，纯死信息）→ 删掉")
    return reds, yellows


# ── C. 音频检查（新增轻量）────────────────────────────────────────
def audio_check(path):
    """同镜头多角色开口 / 声线标签 / 老年侍女未静音 → 纯文本正则。fail-closed。"""
    reds, yellows = [], []
    raw = io.open(path, encoding="utf-8", errors="ignore").read()
    # ⚠️ 保护 H3 自身的尖括号标记，再 strip。
    #   ① 逐个标签保护（不用 `<d>(.*?)</d>` 配对）：散文里裸写的 `<d>` 会与下一处
    #      真对白的 `</d>` 跨镜配对，真开标签落进"内容"里被 strip_html 吃掉。
    #   ② `<Subject N>` / `<Picture N>` 也必须保：strip_html 的 `<[^>]+>` 会把它们
    #      整颗删掉 → `_subject_entries()` 一个键都取不到，说话人归位直接失效。
    #      （同源病害：长度预算机检 2026-11-15 也栽在"占位符被当 HTML 吃"上。）
    _held = []

    def _hold(m):
        _held.append(m.group(0))
        return "\x01%d\x01" % (len(_held) - 1)

    protected = re.sub(r"<(?:Subject|Picture)\s*\d+>|<d>|</d>", _hold, raw)
    text = re.sub(r"\x01(\d+)\x01", lambda m: _held[int(m.group(1))],
                  six.strip_html(protected))
    segs = six.sections(text)
    if not segs:
        # 解析不到六段式块 → 这道判据无从下手，但音频是 H3 必查项，
        # 若文件确是 H3（有 fencing）却解析不到段，交 B 道 L1 报红，这里不重复报。
        return reds, yellows

    for title, blk in segs:
        # 取 subject_definitions 段（角色 + 声线标签）
        m_subj = re.search(r"subject_definitions\s*:(.*?)summary\s*:", blk, re.S)
        subj = m_subj.group(1) if m_subj else ""
        # 取 detailed_description 段（含 Shot 与 <d> 对白）
        m_dd = re.search(r"detailed_description\s*:(.*?)overall_soundscape", blk, re.S)
        if not m_dd:
            continue
        dd = m_dd.group(1)

        subs = _subject_entries(subj)
        # 本段是否声明了声线体系（任一角色带 VOICE: 或 "her voice is …" 即算，
        # 不靠逐角色切行——切行会被标点截断漏检）
        has_voice_sys = bool(RE_VOICE.search(subj))

        # 切 Shot；无 [Shot N] 标记时整段当一镜处理（如「两段式」文件无 Shot 切片）
        shots = six.split_shots(dd)
        if not shots:
            shots = [(0, dd)]

        # 逐 Shot 查对白开口情况
        for no, shot in shots:
            spk = []          # [(label, entry, sid)]
            for s, _e, inner in _dialogs(shot):
                label = ""
                body = RE_LANG_TAG.sub("", inner)          # 先剥 [Chinese]，它不是人名
                hm = RE_HEAD_NAME.match(body)              # ① <d> 内自带「名字：」
                if hm and not hm.group(1).isdigit():
                    label = hm.group(1)
                sid, entry = None, ""
                for sm in RE_SLOT.finditer(shot, 0, s):    # ② 往回找最近的 (SN) / <Subject N>
                    sid = int(sm.group(1) or sm.group(2))
                if sid is not None:
                    entry = subs.get(sid, "")
                sayer = None
                for ym in RE_SAYER.finditer(shot, 0, s):   # ③ 往回找最近的「X says」
                    sayer = ym.group(1)
                if not label:
                    label = (_name_of(entry)
                             or ("S%d" % sid if sid is not None else "")
                             or sayer or "UNRESOLVED")
                spk.append((label, entry, sid))
            if not spk:
                continue
            names = sorted(set(lb for lb, _x, _y in spk))
            # C1 同镜头多角色开口 → 提示核对声线（避免同频）
            if len(names) >= 2:
                yellows.append("C1 %s Shot%d：同镜头 %d 个角色开口（%s）→ 同频风险，"
                               "请核对各角色已声明不同 VOICE 标签"
                               % (title, no, len(names), " / ".join(names)))
            # C2 开口角色但全段未声明声线体系 → 提示
            if not has_voice_sys:
                yellows.append("C2 %s Shot%d：开口角色（%s）但全段未声明声线（VOICE: 或 "
                               "her voice is…）→ 多老年角色易同频"
                               % (title, no, " / ".join(names)))
            # C2b 全段有声线体系，但本镜某个开口角色自己的条目里没写声线 → 提示
            elif has_voice_sys:
                for lb, entry, sid in spk:
                    if entry and not RE_VOICE.search(entry):
                        yellows.append("C2b %s Shot%d：%s（<Subject %s>）开口但该条目未写声线"
                                       "→ 该角色音色无锚，易被邻角色串味"
                                       % (title, no, lb, sid))
            # C3 双老妇/双侍女同镜头开口 → 硬堵（参考 YZ_H3__00105）
            # 单一个老年角色开口（如稳婆作证）是合理的不拦；两个及以上同开口才是真同频
            old_open = []
            for lb, entry, _sid in spk:
                probe = lb + " " + entry[:80]        # 只探名字 + 同位语区，防室内陈设里的 maid 误伤
                if RE_OLD_SERVANT.search(probe):
                    old_open.append(lb)
            old_open = sorted(set(old_open))
            if len(old_open) >= 2:
                reds.append("C3 %s Shot%d：同镜头 %d 个老年/侍女角色开口（%s）→ 双老妇声线同频"
                            "（参考 YZ_H3__00105），必须只留一个开口、其余标 SILENT 或不写 <d> 行"
                            % (title, no, len(old_open), " / ".join(old_open)))
    return reds, yellows


# ── E. 去油 / 真实感机检（2026-11-15 新增）─────────────────────────
def deoil_check(path):
    """去油 / 真实感机检：扫描 H3 六段式中的塑料/油腻/过度完美必禁词。fail-closed。"""
    reds, yellows = [], []
    text = io.open(path, encoding="utf-8", errors="ignore").read()
    # 非 H3 文件（无六段式字段）→ SKIP，不误报
    if not re.search(r"subject_definitions\s*:|detailed_description\s*:|summary\s*:", text, re.M):
        return reds, yellows
    # 只在 ```text 围栏块内查（避免扫描中文注释/台账）
    blocks = re.findall(r"```text(.*?)```", text, re.S)
    scan = "\n".join(blocks) if blocks else text
    if RE_OIL_CHEEK.search(scan):
        reds.append("E1 去油：颧骨油光（a soft sheen of oil across the cheekbone）→ 塑料/油腻感来源。"
                    "替换为 `matte skin, no specular oil sheen` ＋ 毛孔/绒毛；§五 眶上缘薄油保留")
    if RE_OIL_SHARP.search(scan):
        reds.append("E2 去油：锐利眼高光（crisp catchlights / brightened with）→ 眼珠像玻璃珠。"
                    "替换为 `soft diffuse catchlights, no harsh specular hotspots`")
    if RE_OIL_GRADE.search(scan):
        reds.append("E3 去油：浓调色（rich controlled color grading / warm LUT overlay）→ 上光打磨感。"
                    "替换为 `restrained neutral color grading, true-to-life skin tones, no warm LUT overlay`")
    if RE_PERFECT_SKIN.search(scan):
        reds.append("E4 真实感：过度完美皮肤词（flawless / porcelain / airbrushed / perfect skin）→ "
                    "与「真实人物纹理」诉求相反，必须改成有毛孔/绒毛/微不匀/小瑕疵的真实皮肤")
    return reds, yellows


# ── F. 画风单点锁机检（2026-11-15 新增）─────────────────────────────
def style_lock_check(path):
    """画风单点锁：授权式区间句 / 缺防真人锁 / 缺类别名 / 缺反卡通禁令。fail-closed。

    治「一会真人风格，一会 3D 真实风格」：区间句把风格从点改成区间，
    H3 每次采样在真人端↔动漫端取点 → 段间漂移。权威：画风钉死铁律 §七。
    """
    reds, yellows = [], []
    text = io.open(path, encoding="utf-8", errors="ignore").read()
    if not re.search(r"subject_definitions\s*:|detailed_description\s*:|summary\s*:", text, re.M):
        return reds, yellows  # 非 H3 文件 SKIP
    blocks = re.findall(r"```text(.*?)```", text, re.S)
    scan = "\n".join(blocks) if blocks else text

    if RE_STYLE_INTERVAL.search(scan):
        reds.append("F1 画风漂移源：授权式区间句（sits/stays between photorealistic live-action "
                    "and 2D cel-shaded anime）→ 把风格从「点」改成「区间」，H3 每次采样落点不同。"
                    "改为单点锁：`the skin still reads as CG, not photographed live-action skin; "
                    "it is rendered CG throughout` + `NO cel shading / NO ink outline / NO toon shading` "
                    "+ 排除式 `nothing between live-action and anime`。见 画风钉死铁律 §七")
    if not RE_STYLE_ANTILIVE.search(scan):
        reds.append("F2 缺防真人锁：风格段须显式声明 `still reads as CG` / `rendered CG throughout`，"
                    "否则删掉区间句后会滑向真人写实（翻车实证库 规则 18/29）")
    if not RE_STYLE_CATEGORY.search(scan):
        reds.append("F3 缺渲染类别名：首句须写明 `3D Chinese animation (donghua) realism` 一类类别词，"
                    "删类别词比写错类别词更致命（规则 29）")
    if not RE_STYLE_ANTICARTOON.search(scan):
        reds.append("F4 缺反卡通禁令：风格段须带 `NO cel shading, NO ink outline, NO toon shading`，"
                    "单点锁需三端同时钉死（防真人 + 类别名 + 防卡通）")
    return reds, yellows


# ── G. 白话直给机检（2026-11-15 新增）─────────────────────────────
def vernacular_check(path):
    """只扫 <d>[Chinese] ... </d>，命中古装/文言敬语腔 → RED。静场段合法 0 红。"""
    reds, yellows = [], []
    text = io.open(path, encoding="utf-8", errors="ignore").read()
    if not re.search(r"subject_definitions\s*:|detailed_description\s*:|summary\s*:", text, re.M):
        return reds, yellows  # 非 H3 文件 SKIP
    blocks = re.findall(r"<d>\s*\[Chinese\](.*?)</d>", text, re.S)
    if "<d>[Chinese]" in text and not blocks:
        reds.append("G0 解析异常：文件含 <d>[Chinese] 却解析不到任何完整台词块 → fail-closed")
        return reds, yellows
    hits = []
    for b in blocks:
        for m in RE_CLASSICAL_DLG.finditer(b):
            hits.append(m.group(0))
    if hits:
        reds.append("G1 文言腔台词：中文 <d> 块命中古装/文言词（%s）→ 观众要想一下才懂。"
                    "改为大白话：物证后同句给结论、设定词当句翻成谁死谁活/嫁给谁/丢什么位置，"
                    "见 short-drama-factory v4.9 维度5/6/7" % "、".join(sorted(set(hits))))
    return reds, yellows


# ── 总入口 ───────────────────────────────────────────────────────
def check_file(path):
    out = {"file": path, "reds": [], "yellows": [], "skipped": False}

    # A. 画风
    st = style_block(path)
    if st is None:
        out["skipped"] = True
        return out
    out["reds"] += st[0]
    out["yellows"] += st[1]

    # A2. banned 模式静态守卫（运镜降权词 / 顶层死 negative 段落）
    ar, ay = banned_pattern_check(path)
    out["reds"] += ar
    out["yellows"] += ay

    # B. 结构（复用 check_h3_six 的 L1-L6）。重定向其 stdout，避免与下方统一打印重复。
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = six.check(path)
    if res["status"] == "RED":
        out["reds"] += res["red"]
    elif res["status"] == "YELLOW":
        out["yellows"] += res["yellow"]
    # 落点/钉死覆盖等 notes 一并带出，便于交付前复核
    for n in res.get("notes", []):
        out["yellows"].append("B-note " + n)

    # C. 音频
    cr, cy = audio_check(path)
    out["reds"] += cr
    out["yellows"] += cy

    # E. 去油 / 真实感机检
    er, ey = deoil_check(path)
    out["reds"] += er
    out["yellows"] += ey

    # F. 画风单点锁
    fr, fy = style_lock_check(path)
    out["reds"] += fr
    out["yellows"] += fy

    # G. 白话直给
    gr, gy = vernacular_check(path)
    out["reds"] += gr
    out["yellows"] += gy
    return out


_ST_GOOD = """```text
subject_definitions:
<Subject 1> Lu Zhao, a twenty-two years old woman, adult proportions, a seven-and-a-half-head figure, believable anatomy, a narrow oval face, straight brows, dark almond eyes, a small nose, full lips. She wears a vermilion-red robe. physically based materials, depth of field. Light from frame left. The skin still reads as CG, not photographed live-action skin; it is rendered CG throughout, with NO cel shading, NO ink outline, NO toon shading and nothing between live-action and anime. Continuity lock: same face, same robe, same candlelight in every shot.

summary: A dying woman tests the man who poisoned her.

retention_analysis: Keep the same face, the same robe and the same candlelight.

detailed_description:
[Shot 1] (0.0-5.0s) Camera at chest height. Her right hand comes to rest against her own collar. She says: <d>[Chinese] 这一世我先看清他，再看他手里这盏灯。</d>
[Shot 2] (5.0-10.0s) Camera at eye height. Her left hand settles on the carved wooden bedpost. He says: <d>[Chinese] 你看清了又如何，这宫里没人能活着走出去。</d>

overall_soundscape: room tone, the candle wick ticking.

non_diegetic_music: none.
```

Negative 提示词：
```text
cartoon, toon, cel shading, anime eyes, chibi, hand-drawn outlines, linework, candy colors, high saturation.
```
"""

# 油腻稿：在合规稿基础上注入四类必禁词（全部落在 ```text 围栏内）
_ST_OILY = _ST_GOOD.replace(
    "Light from frame left.",
    "Light from frame left, a soft sheen of oil across the cheekbone, crisp catchlights, "
    "rich controlled color grading, flawless skin.")

# 去油 + 真实纹理稿：含 §五 眶上缘薄油 + 各类否定式 + 真实不完美特征，但无任何必禁词
_ST_DEOILED = """```text
subject_definitions:
<Subject 1> Lu Zhao, matte skin with visible pores and faint peach fuzz, a thin sheen of oil on the forehead and the bridge of the nose.

summary: a real woman, not a mannequin.

detailed_description:
The target video uses 3D CG: soft diffuse catchlights, no harsh specular hotspots, restrained neutral color grading, no warm LUT overlay. The skin is a real person's, not a mannequin's: pores, fuzz, faint unevenness and one or two small blemishes stay in, never airbrushed.

[Shot 1] (0.0-3.0s) She says <d>[Chinese] 试试。</d>
```"""

# F 自检：授权式区间句稿 / 单点锁稿（只换风格句，其余同构）
_ST_STYLE_OLD = """```text
subject_definitions:
<Subject 1> Lu Zhao, a woman, matte skin.
summary: a woman holds a tablet.
detailed_description:
The target video uses 3D Chinese animation (donghua) realism; and a look that sits between photorealistic live-action and 2D cel-shaded anime, still reads as CG.
[Shot 1] (0.0-3.0s) Her fingertip stops dead on the overwritten stroke. She says <d>[Chinese] 试试。</d>
overall_soundscape: room tone.
non_diegetic_music: none.
```"""
_ST_STYLE_LOCK = _ST_STYLE_OLD.replace(
    "; and a look that sits between photorealistic live-action and 2D cel-shaded anime, still reads as CG.",
    "; the skin still reads as CG, not photographed live-action skin. "
    "The render sits firmly on the photorealistic CG end of the spectrum — there is "
    "NO cel shading, NO ink outline, NO toon shading, NO flat 2D illustration look, "
    "and nothing between live-action and anime; it is rendered CG throughout.")


# ── C 段自检用稿（2026-11-15）：现行对白格式 = `(SN) 名字 says <d>[Chinese] 台词</d>` ──
_ST_STYLE_TAIL = (
    "adult proportions, a seven-and-a-half-head figure, believable anatomy, "
    "physically based materials, depth of field. The skin still reads as CG, "
    "not photographed live-action skin; it is rendered CG throughout, with NO cel "
    "shading, NO ink outline, NO toon shading and nothing between live-action and anime. "
    "Continuity lock: same face, same robe in every shot.")


def _h3doc(subj_lines, shots):
    return ("```text\nsubject_definitions:\n" + "\n".join(subj_lines)
            + "\n\nsummary: two women argue over a dying girl."
            + "\n\nretention_analysis: keep the same face, the same robe; stays the same."
            + "\n\ndetailed_description:\n" + "\n".join(shots)
            + "\n\noverall_soundscape: room tone.\n\nnon_diegetic_music: none.\n```\n"
            + "\nNegative 提示词：\n```text\ncartoon, toon, cel shading, anime eyes, chibi, "
              "hand-drawn outlines, linework, candy colors, high saturation.\n```\n")


def _selftest():
    """自检：画风/结构/音频三道判据各自的红出口 + 合规稿 0 红。

    2026-11-12 新增。本闸是投喂前最后一道，最怕的是 **SKIP 假绿**：
    没有 ```text 围栏时旧逻辑会「无法检查」直接跳过并报 0 红——所以 A1 这条
    fail-closed 判据必须有独立用例。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="h3gate_st_")
    ok = fail = 0
    n = [0]

    def run(text=None, path=None):
        if path is None:
            n[0] += 1
            path = os.path.join(tmp, "c%02d.md" % n[0])
            io.open(path, "w", encoding="utf-8").write(text)
        r = subprocess.run([sys.executable, here, path], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "")

    def case(name, text, want_red, codes=()):
        nonlocal ok, fail
        rc, out = run(text)
        m = re.search(r"RESULT_RED=(\d+)", out)
        reds = int(m.group(1)) if m else -1
        hit = [c for c in codes if re.search(r"\b%s\b" % c, out)]
        good = (reds == 0 if want_red == 0 else reds >= want_red) and len(hit) == len(codes)
        if good:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  rc=%s reds=%s 命中=%s" % (name, rc, reds, hit))

    try:
        case("A 合规 H3 稿 → 0 红", _ST_GOOD, 0)

        case("B 没有 ```text 围栏 → A1（SKIP 假绿已堵）",
             "subject_definitions:\n<Subject 1> a woman\n\ndetailed_description:\n[Shot 1] x\n",
             1, ("A1",))

        case("C 正向区写 cartoon → K1",
             _ST_GOOD.replace("She wears a vermilion-red robe.",
                              "She wears a vermilion-red robe in a cartoon style."),
             1, ("K1",))

        # D1 有 Negative 块但缺反卡通词 → K3 红
        case("D Negative 缺反卡通词 → K3",
             _ST_GOOD.replace(
                 "cartoon, toon, cel shading, anime eyes, chibi, hand-drawn outlines, "
                 "linework, candy colors, high saturation.",
                 "blurry, low quality, jpeg artifacts"),
             1, ("K3",))
        # D2 H3 官方六段式无 Negative 段：带夹逼句+CG 锁时只报黄 SKIP，不逼人塞
        no_neg = _ST_GOOD.split("Negative 提示词")[0]
        rc, out = run(no_neg)
        if re.search(r"RESULT_RED=0\b", out) and "SKIP" in out:
            ok += 1
            print("  PASS  D2 无 Negative 但带夹逼+CG锁 → 黄灯 SKIP 不报红")
        else:
            fail += 1
            print("  FAIL  D2 无 Negative 的 H3 适配  %s" % out.strip()[-100:])

        case("E 缺 K2 可判定参数 → K2",
             _ST_GOOD.replace("seven-and-a-half-head", "head")
                     .replace("believable anatomy", "anatomy")
                     .replace("physically based", "good")
                     .replace("depth of field", "blur")
                     .replace("Light from frame left", "Light")
                     .replace("still reads as CG", "good")
                     .replace("Continuity lock:", "Lock:"),
             1, ("K2",))

        rc, out = run(path=os.path.join(tmp, "nope.md"))
        case_good = (rc == 1 and re.search(r"RESULT_RED=[1-9]", out) is not None)
        if case_good:
            ok += 1
            print("  PASS  F 文件不存在 → 计红拦截")
        else:
            fail += 1
            print("  FAIL  F 文件不存在  rc=%s" % rc)

        # E 去油 / 真实感：直接单测 deoil_check（隔离其他维度）
        oily = os.path.join(tmp, "oily.md")
        io.open(oily, "w", encoding="utf-8").write(_ST_OILY)
        er, ey = deoil_check(oily)
        if len(er) >= 4 and all(("E%d" % k) in " ".join(er) for k in (1, 2, 3, 4)):
            ok += 1
            print("  PASS  E 油腻+完美皮肤稿 → E1+E2+E3+E4 红")
        else:
            fail += 1
            print("  FAIL  E 油腻稿  reds=%s" % er)

        deoiled = os.path.join(tmp, "deoiled.md")
        io.open(deoiled, "w", encoding="utf-8").write(_ST_DEOILED)
        er2, ey2 = deoil_check(deoiled)
        if len(er2) == 0:
            ok += 1
            print("  PASS  E 去油+真实纹理稿（含§五眶上缘薄油+否定式）→ 0 红，无误伤")
        else:
            fail += 1
            print("  FAIL  E 去油稿误伤  reds=%s" % er2)

        # E 整闸：油腻稿过整个闸应报 E1-E4 红
        case("G 油腻必禁词 → E1-E4 红", _ST_OILY, 4, ("E1", "E2", "E3", "E4"))

        # F 画风单点锁：直接单测（隔离其他维度）+ 整闸
        s_old = os.path.join(tmp, "style_old.md")
        io.open(s_old, "w", encoding="utf-8").write(_ST_STYLE_OLD)
        fr, fy = style_lock_check(s_old)
        if any("F1" in x for x in fr):
            ok += 1
            print("  PASS  F 授权式区间句稿 → F1 红")
        else:
            fail += 1
            print("  FAIL  F 区间句未报 F1  reds=%s" % fr)

        s_lock = os.path.join(tmp, "style_lock.md")
        io.open(s_lock, "w", encoding="utf-8").write(_ST_STYLE_LOCK)
        fr2, fy2 = style_lock_check(s_lock)
        if len(fr2) == 0:
            ok += 1
            print("  PASS  F 单点锁稿（含 nothing between 否定式）→ 0 红，无误伤")
        else:
            fail += 1
            print("  FAIL  F 单点锁稿误伤  reds=%s" % fr2)

        case("H 旧稿区间句 → 整闸 F1 红", _ST_STYLE_OLD, 1, ("F1",))
        # G 白话直给：直接单测（隔离其他维度，避免吃到样板稿基线红）
        _classic = _ST_STYLE_LOCK.replace("[Chinese] 试试。", "[Chinese] 一派胡言！下人抄漏了字。")
        gf = os.path.join(tmp, "g_classic.md")
        io.open(gf, "w", encoding="utf-8").write(_classic)
        gr, gy = vernacular_check(gf)
        if any("G1" in x for x in gr):
            ok += 1; print("  PASS  I 文言腔台词 → G1 红")
        else:
            fail += 1; print("  FAIL  I 文言腔未报 G1  reds=%s" % gr)

        gf2 = os.path.join(tmp, "g_plain.md")
        io.open(gf2, "w", encoding="utf-8").write(_ST_STYLE_LOCK)
        gr2, gy2 = vernacular_check(gf2)
        if len(gr2) == 0:
            ok += 1; print("  PASS  J 大白话台词 → 0 红，无误伤")
        else:
            fail += 1; print("  FAIL  J 白话稿误伤  reds=%s" % gr2)

        _silent = _ST_STYLE_LOCK.replace("<d>[Chinese] 试试。</d>", "")
        gf3 = os.path.join(tmp, "g_silent.md")
        io.open(gf3, "w", encoding="utf-8").write(_silent)
        gr3, gy3 = vernacular_check(gf3)
        if len(gr3) == 0:
            ok += 1; print("  PASS  K 静场无台词 → 0 红（合法静场段）")
        else:
            fail += 1; print("  FAIL  K 静场段误伤  reds=%s" % gr3)

        # ── C 段（2026-11-15 修）：现行 <d>[Chinese] + (SN) 格式下，说话人必须归位 ──
        def _audio(name, doc, fn):
            p = os.path.join(tmp, "%s.md" % name)
            io.open(p, "w", encoding="utf-8").write(doc)
            return fn(p)

        two = _h3doc(
            ["<Subject 1> is 孙嬷嬷, an elderly matron in grey, " + _ST_STYLE_TAIL,
             "<Subject 2> is 王嬷嬷, an elderly matron with thin hair, " + _ST_STYLE_TAIL],
            ["[Shot 1] (0.0-6.0s) A 50mm two-shot. (S1) 孙嬷嬷 says <d>[Chinese] 姑娘，老奴去请太医。</d> "
             "(S2) 王嬷嬷 says <d>[Chinese] 不能去，去了就是死。</d>"])
        r3, y3 = _audio("c3_two", two, audio_check)
        if any("C3" in x for x in r3):
            ok += 1; print("  PASS  L 双老妇同镜头开口（现行对白格式）→ C3 红")
        else:
            fail += 1; print("  FAIL  L 双老妇未报 C3  reds=%s yellows=%s" % (r3, y3))

        one = _h3doc(
            ["<Subject 1> is 孙嬷嬷, an elderly matron in grey, " + _ST_STYLE_TAIL,
             "<Subject 2> is 王嬷嬷, an elderly matron with thin hair, SILENT, " + _ST_STYLE_TAIL],
            ["[Shot 1] (0.0-6.0s) A 50mm two-shot. (S1) 孙嬷嬷 says <d>[Chinese] 姑娘，老奴去请太医。</d>"])
        r4, y4 = _audio("c3_one", one, audio_check)
        if not any("C3" in x for x in r4):
            ok += 1; print("  PASS  M 单老妇开口 → C3 不误伤（合理的不拦）")
        else:
            fail += 1; print("  FAIL  M 单老妇误伤  reds=%s" % r4)

        prose = _h3doc(
            ["<Subject 1> is Lu Zhao, a woman, " + _ST_STYLE_TAIL,
             "<Subject 2> is Lu Ying, a girl, " + _ST_STYLE_TAIL],
            ["[Shot 1] (0.0-6.0s) All <d> dialogue uses plain everyday words. "
             "Lu Zhao says <d>[Chinese] 别拔。</d> Lu Ying says <d>[Chinese] 姐姐别怕。</d>"])
        r5, y5 = _audio("c_dlg", prose, audio_check)
        blob = " ".join(r5 + y5)
        if ("Lu Zhao" in blob and "Lu Ying" in blob
                and "Chinese]" not in blob and "dialogue uses" not in blob):
            ok += 1; print("  PASS  N 裸写 <d> 后真对白仍归位人名（语言标签不再当说话人）")
        else:
            fail += 1; print("  FAIL  N 说话人归位错  %s" % blob[:160])

        vp = _h3doc(
            ["<Subject 1> is Lu Zhao, a woman; her voice is a low clear young-female voice, "
             "natural modern conversational Mandarin, " + _ST_STYLE_TAIL],
            ["[Shot 1] (0.0-6.0s) (S1) Lu Zhao says <d>[Chinese] 别拔。</d>"])
        r6, y6 = _audio("c_voice", vp, audio_check)
        if not any(x.startswith("C2 ") for x in y6):
            ok += 1; print("  PASS  O 散文体声线（her voice is…）→ C2 不报（不强制 VOICE: 冒号）")
        else:
            fail += 1; print("  FAIL  O 散文体声线被误判  yellows=%s" % y6)

        pv = _h3doc(
            ["<Subject 1> is Lu Zhao, a woman; her voice is a low clear young-female voice, "
             "natural modern conversational Mandarin, " + _ST_STYLE_TAIL,
             "<Subject 2> is Lu Ying, a girl with a pale-purple dress, " + _ST_STYLE_TAIL],
            ["[Shot 1] (0.0-6.0s) (S1) Lu Zhao says <d>[Chinese] 别拔。</d> "
             "(S2) Lu Ying says <d>[Chinese] 姐姐别怕。</d>"])
        r7, y7 = _audio("c_voice2", pv, audio_check)
        c2b = [x for x in y7 if x.startswith("C2b")]
        if any("Lu Ying" in x for x in c2b) and not any("Lu Zhao" in x for x in c2b):
            ok += 1; print("  PASS  P 本段有声线体系但某开口条目未写声线 → C2b 只点该角色")
        else:
            fail += 1; print("  FAIL  P C2b 归因错  yellows=%s" % y7)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    argv = sys.argv[1:]
    prompt_file = None
    rest = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--prompt="):
            prompt_file = a.split("=", 1)[1]
        elif a == "--prompt" and i + 1 < len(argv):
            prompt_file = argv[i + 1]
            i += 1
        else:
            rest.append(a)
        i += 1
    args = [a for a in rest if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    prompt_text = None
    if prompt_file and os.path.exists(prompt_file):
        prompt_text = io.open(prompt_file, encoding="utf-8", errors="ignore").read()
    all_r, all_y = [], []
    for p in args:
        if not os.path.exists(p):
            print("  ⚠️ 文件不存在: %s" % p)
            all_r.append("文件不存在: %s" % p)
            continue
        if p.lower().endswith((".mp4", ".json")):
            # D 维度：产出后参考图对账（mp4 内嵌 workflow / payload json）
            reds, yellows, info = h3ref.audit(p, prompt_text)
            print("=" * 72)
            print("D=参考图对账  %s" % p)
            for line in info:
                print("  " + line)
            for x in reds:
                print("  [红] " + x)
            for x in yellows:
                print("  [黄] " + x)
            if not reds and not yellows:
                print("  ✓ 参考图全部命中 subject_definitions")
            all_r += reds
            all_y += yellows
            continue
        r = check_file(p)
        print("=" * 72)
        print("%s%s" % (r["file"], "  （非H3，SKIP）" if r["skipped"] else ""))
        for x in r["reds"]:
            print("  [红] " + x)
        for x in r["yellows"]:
            print("  [黄] " + x)
        if not r["reds"] and not r["yellows"]:
            print("  ✓ 通过（画风 / 结构 / 音频 / 去油 / 画风单点锁 / 白话直给）")
        all_r += r["reds"]
        all_y += r["yellows"]
    print("=" * 72)
    print("H3 提交前综合门禁：红灯 %d · 黄灯 %d" % (len(all_r), len(all_y)))
    print("  A=画风 K1-K4  B=结构 L1-L6  C=音频 C1-C3  D=参考图对账  E=去油/真实感  F=画风单点锁  G=白话直给。黄灯提示、红灯阻塞。")
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(all_r), len(all_y)))
    return 1 if all_r else 0


if __name__ == "__main__":
    sys.exit(main())
