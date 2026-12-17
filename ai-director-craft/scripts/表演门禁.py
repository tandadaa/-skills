#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""表演门禁.py —— 拦「提线木偶」：站桩念台词、脸不动、手没事干、眼睛不聚焦

用法:
    python 表演门禁.py <投喂目录|单个md|多个md>

设计动机（2026-11-04 实拍 YZ_H3__00044）:
  SEG09《折反了》出片后人物像提线木偶。回读实际投喂的 prompt，发现源头不是模型，
  是稿子里自己写的冻结指令：
      "her weight even on both feet, her arms down, her chin level"
      "Her face stays still."
  模型忠实执行了。第 7–9 秒帧间差异 1.51 → 0.92（几乎完全静止）。
  → 规则：**脸不动、手不干活、眼不移，必须先被文字拦下。**

判定（红灯=阻塞）:
  A1 冻结指令     —— face stays still / motionless / holds still / weight even / arms down / chin level
  A2 眼睛不移     —— 某镜没有眼睛描写，或方向动词 <2（起点→落点至少两个）
  A3 台词前没准备 —— <d> 前 180 字符内无呼吸/肌肉/动作（=台词和表情同时启动=念台词）
  A4 台词镜没活干 —— <d> 所在镜内无手部动作（手一空=摆拍）
  A5 台词太稀     —— 本段字数/秒 < 3.5（10 秒说不到 35 字）＝空场，模型只能拿 Default 站姿填空
  A6 情绪裸副词   —— quietly/angrily/sadly… 出现但同镜无肌肉动作承接
  A7 听的人死了   —— 多角色段里有一方全程零动作描写
  A8 身体空转     —— 台词密集镜（>35 字）里手部动作 <2 次且无位移＝嘴在说、身上没活
  A12 脸没写全    —— 人物定义缺 眼／鼻／唇／眉／年龄 任一项（只写 "a narrow face" = 把脸交给模型的平均值）
  A13 年龄会漂    —— 设定 <42 岁，定义里却出现 weathered/gaunt/haggard/sunken… 年龄会被拉过四十
  A14 皮肤没要    —— 本段有人物，全段却无 pores/lashes separate/lip lines/fine hairs/sheen of oil
  A15 视线落点黄灯 —— 「travel to her face」提示确认在不在画内；画外须补方向/高度/距离
  A16 垂眼≠闭眼   —— 写了 eyes drop 却没写眼皮还睁着，且这一镜要说话 → 出片是闭眼演台词
                      → few-step 采样用平滑渐变填脸，出来是蜡（2026-11-04 00045 两张脸实证）
  A17 额头别画纹   —— <42 岁脸卡出现 line/crease/wrinkle/fold → 出片满额横沟；≥55 岁须锁条数+浅度
                      否定式（unlined / no wrinkles）也算：模型只读进 forehead+line，照样画
  A18 伤口会自愈   —— 定义里有伤，某个镜头却没写伤口锚 → 该镜按参考图重绘成干净版，
                      伤口在剪辑点上自己愈合（2026-11-08 00082：段1 全段 wound 0 次，0.7s 后胸口全干净）
  A19 衣服换色     —— 正文出现定义里没有的衣色（定义 vermilion-red，正文写 white robe）→ 模型另造一件，
                      身上的伤/血/污跟着搬到新衣服上（00082 满屏白丝织物，血洞画在白布上）
  A20 retention 定格 —— retention 对「伤/血/汗/污」写 stays exactly the same / never changes
                      → 本意保身份，实际把正在流血的东西定格成静态贴图

⚠️ 2026-11-04 修正（用户：「谁家短剧 30 秒才说两句话」）:
  旧 A5 把「台词 >3 句 / >50 字」判红，理由是「口型挤掉表演算力」——**这是错误归因**。
  反证：SEG03 只有 1 句 13 字，10 秒里 8.7 秒空白，出片恰恰最僵。
  真机制：口型只占嘴，不占身体。呼吸/重心/手上的活/眼的巡视并行运行，
  台词被删掉时这些也一起被删，模型只能落到 Default 站姿（正面、垂手、脸朝前）。
  → 门槛从「少说话」改成「说话时身上必须有活」：**台词放开，A8 兜底**。

黄灯（确认即可）:
  B1 单镜缺通道   —— 脸/眼/手/息四通道缺任一
  B2 台词无动作锚 —— says: 后直接接 <d>
  B3 全段无余韵   —— 台词后 120 字符内无任何动作（说完就切=读完就走）
  B4 密度偏低     —— 3.5 ≤ 字数/秒 < 4.5（可接受，但节奏偏拖）

参考: references/表演投喂_木偶病与补偿律.md
"""
import io
import os
import re
import sys
import glob

# ---------- 词表 ----------
FREEZE_RED = [
    (r"\bface\s+stays?\s+still\b", "face stays still"),
    (r"\bstays?\s+(?:perfectly\s+)?(?:motionless|still|frozen|rigid)\b", "stays motionless/still"),
    (r"\b(?:motionless|frozen)\b", "motionless/frozen"),
    (r"\beyes?\s+stays?\s+(?:down|level|fixed|on)\b", "eyes stay down/level"),
    (r"\bholds?\s+still\b", "holds still"),
    (r"\bwithout\s+moving\b", "without moving"),
    (r"\bunchanged\b", "unchanged"),
    (r"\bdoes\s+not\s+move\b", "does not move"),
    (r"\bweight\s+even\s+on\s+both\s+feet\b", "weight even on both feet"),
    (r"\b(?:her|his|their)\s+arms?\s+down\b", "arms down"),
    (r"\bchin\s+level\b", "chin level"),
    (r"\bher\s+face\s+(?:is\s+)?(?:blank|empty|still)\b", "face blank/empty"),
]
FREEZE_YELLOW = [
    (r"\bstays?\s+\w+", "单独 stays（确认是「停在某物上」而不是「整个人定住」）"),
    (r"\bremains?\s+\w+", "单独 remains"),
]

EYE = re.compile(r"\b(?:eyes?|gaze|pupil|iris|lids?|glance[ds]?|looks?|stares?|blinks?)\b", re.I)
EYE_MOVE = re.compile(
    r"\b(?:lift|lifts|drop|drops|snap|snaps|slide|slides|travel|travels|move|moves|flick|flicks|"
    r"go|goes|come|comes|cut|cuts|sweep|sweeps|roll|rolls|dart|darts|shift|shifts|fall|falls|"
    r"rise|rises|settle|settles|hold|holds|land|lands|looks?|looking|looked|"
    r"stares?|glances?|drops?)\b", re.I)

HAND = re.compile(r"\b(?:hands?|thumb|thumbs|fingers?|palm|palms|forearm|wrist|knuckles?|grip\w*|"
                  r"clench\w*|press\w*|rub\w*|drag\w*|trace\w*|fold\w*|slip\w*|tuck\w*)\b", re.I)
BREATH = re.compile(r"\b(?:breath\w*|inhale\w*|exhale\w*|sigh\w*|gasp\w*|swallow\w*|chest\s+(?:fill|rise|fall)\w*|"
                    r"nostril\w*|shoulders?\s+(?:lift|rise|drop)\w*)\b", re.I)
FACE_MUSCLE = re.compile(
    r"\b(?:jaw|chin|lips?|mouth|brow\w*|eyelid\w*|lids?|cheek\w*|tendon\w*|muscle\w*|"
    r"nose|nostril\w*|teeth|tongue|throat|neck|temple\w*|laugh\w*|smil\w*|grin\w*|"
    r"frown\w*|wince\w*|sneer\w*|smirk\w*|swallow\w*)\b", re.I)
EMO_ADV = re.compile(
    r"\b(?:quietly|angrily|sadly|firmly|coldly|softly|gently|bitterly|calmly|nervously|"
    r"fiercely|coldly|flatly|wearily|sharply|warmly|anxiously|with\s+emotion)\b", re.I)

SUBJ = re.compile(r"<Subject \d+>")
SHOT = re.compile(r"\[Shot\s+(\d+)\]")
# 位移/姿态改变：台词密集时最有效的非口型动作
MOVE = re.compile(
    r"\b(?:steps?|stepping|walks?|walking|strides?|cross(?:es|ing)?\s+(?:to|the)|"
    r"turns?\s+(?:away|back|to|from|toward|sideways)|turning|"
    r"leans?|leaning|straightens?|rises?|rising|stands?\s+up|sits?\s+down|"
    r"reaches?|reaching|crouches?|kneels?|backs?\s+(?:away|off|up)|"
    r"settles?\s+(?:back|down)|shifts?\s+(?:her|his|their)\s+weight|"
    r"pulls?\s+(?:the|a|her|his)\s+\w+\s+(?:toward|open|out|up|down)|pushes?\s+(?:the|a)\s+\w+\s+(?:away|back|open))\b", re.I)

# ---- A9 用：主动作动词（身体/物体的可见位移，不含眼动·呼吸·下颌） ----
ACT_VERB = re.compile(
    r"\b(?:folds?|folding|drives?|driving|pulls?|pulling|pushes?|pushing|press(?:es|ing)?|"
    r"slides?|sliding|drags?|dragging|shoves?|shoving|tears?|tearing|rips?|ripping|"
    r"peels?|peeling|pinch(?:es|ing)?|creases|creasing|rolls?|rolling|wraps?|wrapping|"
    r"tucks?|tucking|taps?|tapping|flips?|flipping|hooks?|hooking|curls?|curling|"
    r"braces?|bracing|strikes?|striking|grabs?|grabbing|snaps?|snapping|"
    r"picks?\s+up|puts?\s+down|sets?\s+down|reaches?|reaching|"
    r"steps?|stepping|walks?|walking|crosses?|crossing|"
    r"opens?|opening|closes?|closing|stands?\s+up|sits?\s+down|turns?\s+(?:away|back|to|toward|from))\b", re.I)
# 这些词作主语时不算动作（眼动/呼吸/镜头运动是持续参数，不是事件）
MICRO_SUBJ = re.compile(
    r"\b(?:eyes?|gaze|glance|breath\w*|nostrils?|chest|camera|shot|lens|"
    r"jaw|chin|lips?|mouth|brow\w*|eyelid\w*|voice)\b", re.I)
DLG_SUB = re.compile(r"<d>.*?</d>", re.S)

# ---- A10 / B5 用 ----
LIGHT_DIR = re.compile(
    r"\b(?:from\s+frame\s+(?:left|right)|from\s+the\s+(?:left|right)|from\s+(?:behind|above|below)|"
    r"rak(?:e|es|ing)\b|backlit|backlight|key\s+light|rim\s+light|"
    r"lamp\s+(?:sits|stands|throws|rakes)|daylight\s+(?:leaks|falls|comes)|"
    r"light\s+(?:leaks|falls|narrows|spills|throws)|"
    r"falls?\s+to\s+black|goes?\s+to\s+black|dropping\s+to\s+black|"
    r"stops?\s+(?:darker|under)|a\s+stop\s+darker)\b", re.I)
CAM_HEIGHT = re.compile(
    r"\b(?:camera\s+(?:at|dropped\s+to|drops\s+to|sits\s+at)|"
    r"(?:eye|chest|waist|knee|shoulder|tabletop|table)\s+(?:height|level)|"
    r"\w+\s+centimetres?\s+(?:above|from)|"
    r"overhead|high\s+angle|low\s+angle|tilted\s+(?:down|up)|looking\s+down|"
    r"looking\s+up|shot\s+from\s+above|above\s+the\s+(?:wood|table))\b", re.I)

# ---- A11 画面文字纪律（2026-11-04） ----
# H3 能渲中文：实测一整块榜单十来行名字全对，无乱码、无蠕动。
# 出乱码的真机制不是「中文」，是 ①索要「像字的笔画」的词 ②镜头在动 ③没写稳定性声明。
# 所以：给了真字就是对的；用 handwriting / strokes 这类词才是错的（那是在要「像字的东西」）。
TEXT_ON_SCREEN = re.compile(r'"[^"\n]*[\u4e00-\u9fff][^"\n]*"')
TEXT_SEEKING_WORDS = re.compile(
    r"\b(?:handwriting|hand-written|unreadable\s+marks|legible\s+writing|scrawl\w*|"
    r"squiggles?|scribbl\w*|illegible\s+(?:marks|writing)|"
    r"marks?\s+that\s+look\s+like\s+(?:words|characters))\b|\bstrokes\b", re.I)
TEXT_STABLE = re.compile(
    r"identical\s+in\s+every\s+frame|holding\s+identical|"
    r"no\s+(?:shimmer|drift|warp)\w*", re.I)
CAM_STATIC = re.compile(
    r"\b(?:locked\s+off|static|stationary|the\s+camera\s+(?:holds|stays)\s+still)\b", re.I)

# ---- A15 视线落点（2026-11-04 · 00045 返查第二遍） ----
# 症状：写 "His eyes travel to her face"，她在画外 → 出片视线全程停在桌面，
# 头也没转。台词是「看着我说」，画面上他自己都不看她，台词彻底落空。
# 病根：`her face` 是个名词，不是一个位置。模型需要方向 + 高度 + 距离。
LOOK_AT_PERSON = re.compile(
    r"\b(?:eyes?|gaze|glance|look(?:s|ed)?)\b(?:\s+\w+){0,5}?\s+"
    r"(?:to|at|toward|towards)\s+(?:her|his|him)\s+(?:face|eyes|eyes?)\b", re.I)
LOOK_COORD = re.compile(
    r"off\s*frame|frame\s+(?:left|right)|at\s+the\s+height\s+of|feet\s+away|"
    r"across\s+(?:the\s+desk|from\s+him|from\s+her)|above\s+(?:his|her)\s+shoulder|"
    r"\b(?:left|right)\s+of\s+(?:his|her)\b", re.I)

# ---- A16 垂眼 ≠ 闭眼（2026-11-04 · 00046 返查） ----
# 症状：稿子写 "Her eyes drop to the edge of the desk and hold there"，
# 出片 8 帧里 3 帧眼皮是合上的——她在"闭眼听审讯"，像打坐。
# 病根：「向下看」和「闭上眼」在英文里只差一个眼皮的状态词，模型默认选后者。
# 判据：写了向下看，却没有一处交代眼皮还睁着，而这一镜她还要开口说话。
DOWNLOOK = re.compile(
    r"\b(?:eyes?|gaze|glance)\s+(?:drop|drops|dropped|fall|falls|fell|go|goes|went|"
    r"lower|lowers|lowered|sink|sinks|sank)\b|\blook(?:s|ed)?\s+down\b|\beyes?\s+down\b", re.I)
LID_AWAKE = re.compile(
    r"\b(?:lids?|eyelids?)\b|\bstaying\s+up\b|\bstay(?:s|ing)?\s+open\b|\bstill\s+open\b|"
    r"\bhalf[- ]lidded\b|\blashes\s+lowered\b|\bopen\s+and\s+level\b|\bthe\s+irises?\b", re.I)
SPEECH = re.compile(r"\{\{|\<d\>")

# ---- A12/A13/A14 脸（2026-11-04 · 00045 成片返查） ----
# 症状：三集成片两张脸全是蜡，且都比设定老十五岁以上。
# 回读 subject_definitions，发现「脸」总共只写了三个词：
#   "a narrow face" / "a long bony face"
# 模型不知道眼鼻唇长什么样，也不知道这人该多大，
# 于是拿场景语义去猜——"憔悴 + 工装 + 审讯" 猜成四十五，
# "消瘦骨脸 + 连熬两夜" 猜成五十。皮肤没有要求，8 步采样就用平滑渐变填满。
# 三条守则：脸要有五官 · 年龄要能锁住 · 皮肤要显式要。
FACE_ANCHOR = [
    ("eyes",  r"\b(?:eyes?|irises?|lashes|eyelids?|lid\s+fold)\b"),
    ("nose",  r"\b(?:nose|nostrils?|bridge)\b"),
    ("mouth", r"\b(?:lips?|mouth|cupid)\b"),
    ("brow",  r"\b(?:eyebrows?|brows?)\b"),
    ("age",   r"\b(?:twenties|thirties|forties|fifties|sixties|seventies|eighties|"
              r"(?:twenty|thirty|forty|fifty|sixty|seventy|eighty)"
              r"(?:[-\s](?:one|two|three|four|five|six|seven|eight|nine))?\s+years?\s+old|"
              r"\d{2}\s+years\s+old)\b"),
]
# 会把年龄往上拉的词：年轻角色身上出现就是漂移
AGE_DRIFT = re.compile(
    r"\b(?:weathered|gaunt|haggard|sunken|hollow-?(?:eyed|cheeked)|craggy|ravaged|"
    r"heavily\s+lined|deep\s+furrows?|leathery|lined\s+and\s+weathered|"
    r"worn\s+face|aged\s+face)\b", re.I)
# 皮肤质感的实证词：没有这些，8 步采样一定给平滑面
SKIN_PROOF = re.compile(
    r"\b(?:pores?|lashes\s+separate|lip\s+lines?|fine\s+hairs?|sheen\s+of\s+oil|"
    r"texture\s+of\s+(?:real\s+)?skin|skin\s+grain|skin\s+texture|vellus)\b", re.I)

# ---- A17 额头纹路（2026-11-04 · 用户反馈「额头不要太多褶子，看着太假」） ----
# 症状：29 岁的沈知微成片额上三四道横纹，33 岁的陈砚一皱眉整额沟壑，看着像四十五。
# 而这两人的定妆图额头本来就是干净的 —— 图拦不住文，三处文字全是我自己写的：
#   脸卡 "two short lines between the brows" → 模型把它放大成整额一套横纹；
#   脸卡 "her forehead is unlined" → 否定式，模型只读进 forehead + line，照样画；
#   SKIN_PACK "a thin sheen of oil on the forehead" → 点名额头要细节，横纹是最省事的填法。
# 判据：<42 岁不许出现额头纹路词；≥55 岁必须同时锁条数 + 锁浅度；纯否定式一律黄灯。
FOLD_WORD = re.compile(
    r"\b(?:lines?|lined|unlined|crease[sd]?|wrinkles?|wrinkled|furrows?|folds?)\b", re.I)
FOREHEAD_AT = re.compile(r"\bforehead\b", re.I)
COUNT_LOCK = re.compile(r"\b(?:one|two|three|a\s+pair\s+of)\b", re.I)
SHALLOW_LOCK = re.compile(
    r"\b(?:shallow|faint|fine|no\s+deeper\s+than|barely|soft|light)\b", re.I)
NEG_FORM = re.compile(
    r"\b(?:unlined|no\s+(?:lines?|wrinkles?|creases?)|nothing\s+across)\b", re.I)

# ---- A18/A19/A20 状态道具与外观一致性（2026-11-08 · 00082 伤口消失） ----
# 00085 换词：暗痕/血渍在任何描述下都会被渲染成「创口+渗血」，过不了审；改由
# 「衣料被攥皱的褶 + 她的手一直按住的位置」承载伤的位置。判据必须跟着换词，
# 否则正向绿、负向也绿（00082 已踩过一次静默失效）。
WOUND_W = re.compile(
    r"\b(?:wound|punctur\w*|gash|stab\s+wound|laceration|"
    r"dark\s+(?:patch|mark|smudge)|"
    r"bunch\w*\s+(?:silk|cloth|fabric)|bunch\w*\s+out\s+of\s+shape|standing\s+crease|"
    r"pulled\s+out\s+of\s+shape|falls?\s+apart\s+in\s+folds)\b", re.I)
# 触发 A18 的"这段有人受伤"信号。不能只认 wound：00082 原稿定义写的是
# "a vermilion-red robe stained dark at the chest"——一个污渍词，全段 wound 0 次，
# 于是判据认为"本段没伤"直接跳过，伤口该消失还是消失。
INJURY_HINT = re.compile(
    r"\b(?:wound|punctur\w*|gash|laceration|bleed\w*|blood|stain\w*|torn|soaked|"
    r"dark\s+(?:patch|mark|smudge)|crushed\s+(?:silk|weave|fabric)|"
    r"bunch\w*\s+(?:silk|cloth|fabric)|standing\s+crease|"
    r"pulled\s+out\s+of\s+shape|falls?\s+apart\s+in\s+folds)\b", re.I)
COLOR_W = (r"(?:white|black|blue|navy|green|yellow|golden|gold|purple|pink|grey|gray|"
           r"silver|brown|cream|beige|jade|vermilion|crimson|scarlet|ivory|rose)")
GARMENT_W = r"(?:robe|dress|gown|tunic|garment|inner\s+robe)"
MUTABLE_W = re.compile(
    r"\b(?:wound|blood|bleed\w*|stain\w*|sweat\w*|tear|tears|dirt|mud|soaked|damp|wet)\b", re.I)


def fold_hits(sdef):
    """额头附近的纹路词（先剔除 lid fold，那是眼皮不是额头）"""
    t = re.sub(r"\b(?:lid|eyelid)\s+folds?\b", " ", sdef, flags=re.I)
    spans = [(m.start(), m.end()) for m in FOREHEAD_AT.finditer(t)]
    if not spans:
        return []
    out = []
    for m in FOLD_WORD.finditer(t):
        if any(abs(m.start() - (a + b) // 2) <= 110 for a, b in spans):
            out.append(m.group(0).lower())
    return sorted(set(out))


_ONES = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80}


def parse_age(text):
    """从人物定义里读年龄。读不出返回 None。"""
    t = text.lower()
    m = re.search(r"\b(" + "|".join(_TENS) + r")[-\s](" + "|".join(_ONES) + r")\b", t)
    if m:
        return _TENS[m.group(1)] + _ONES[m.group(2)]
    m = re.search(r"\b(" + "|".join(list(_TENS) + list(_ONES)) + r")\s+years?\s+old\b", t)
    if m:
        w = m.group(1)
        return _TENS.get(w) or _ONES.get(w)
    for dec, base in (("twenties", 25), ("thirties", 35), ("forties", 45),
                      ("fifties", 55), ("sixties", 65), ("seventies", 75), ("eighties", 85)):
        if dec in t:
            return base
    m = re.search(r"\b(\d{2})\s+years?\s+old\b", t)
    if m:
        return int(m.group(1))
    return None


def split_subjects(body):
    """把 subject_definitions 切成 [(编号, 定义文本)]"""
    m = re.search(r"subject_definitions:\s*(.*?)(?=\nsummary:)", body, re.S)
    if not m:
        return []
    seg = m.group(1)
    marks = [(int(x.group(1)), x.start()) for x in re.finditer(r"<Subject (\d+)>", seg)]
    out = []
    for i, (no, pos) in enumerate(marks):
        end = marks[i + 1][1] if i + 1 < len(marks) else len(seg)
        out.append((no, seg[pos:end]))
    return out



# 纯物/纯手特写：镜头里没有脸可拍，A2 不适用（不要为了过机检硬写不存在的眼睛）
PURE_HAND = re.compile(
    r"(?:both\s+hands?\s+of|h(?:er|is)\s+(?:left|right)\s+hand|hands?\s+enters?|"
    r"extreme\s+close-?up[^.]{0,80}\bhands?\b)", re.I)
FACE_PRESENT = re.compile(r"\b(?:face|head|chin|eyes?|gaze|brow\w*|throat|neck)\b", re.I)


def seg_seconds(raw, dd):
    """段长：先读 **duration**：10.0，再退回标题 00–10s / 01:20–01:30"""
    m = re.search(r"duration\**\s*[:：]\s*([\d.]+)", raw)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            pass
    m = re.search(r"(\d{1,2}):(\d{2})\s*[–\-~]\s*(\d{1,2}):(\d{2})", raw)
    if m:
        a, b, c, d = (int(x) for x in m.groups())
        return float((c * 60 + d) - (a * 60 + b))
    m = re.search(r"\b(\d{1,2})\s*[–\-~]\s*(\d{1,2})\s*s\b", raw)
    if m:
        return float(int(m.group(2)) - int(m.group(1)))
    return 10.0


def extract_body(text):
    m = re.search(r"```text\s*(.*?)```", text, re.S)
    return (m.group(1).strip(), True) if m else (text.strip(), False)


def split_shots(dd):
    """返回 [(镜号, 起始偏移, 文本)]，偏移相对 dd"""
    marks = [(int(m.group(1)), m.start()) for m in SHOT.finditer(dd)]
    out = []
    for i, (no, pos) in enumerate(marks):
        end = marks[i + 1][1] if i + 1 < len(marks) else len(dd)
        out.append((no, pos, dd[pos:end]))
    return out


def check_file(path):
    raw = io.open(path, encoding="utf-8").read()
    body, fenced = extract_body(raw)
    dd_m = re.search(r"detailed_description:\s*(.*?)(?=\noverall_soundscape:)", body, re.S)
    if not dd_m:
        return [("X1", "🔴", "找不到 detailed_description 段")]
    dd = dd_m.group(1)
    dd_abs = dd_m.start(1)

    res = []
    name = os.path.basename(path)

    # ---- A5 台词密度（下限，不是上限） ----
    shots = split_shots(dd) or [(1, 0, dd)]   # A5 的通道覆盖率要用，先于下方定义
    dlg = re.findall(r"<d>(.*?)</d>", body, re.S)
    dlg_chars = sum(len(re.findall(r"[\u4e00-\u9fff]", d)) for d in dlg)
    secs = seg_seconds(raw, dd)
    rate = dlg_chars / secs if secs else 0.0
    # 2026-11-08 补：动作填充豁免。
    #   A5 的病因写得很清楚——「空场太多 → 模型拿 Default 站姿（正面·垂手·脸朝前）填空」。
    #   但如果这一段每一镜的 脸/眼/手/息 四通道都写满了，画面根本不空，硬塞台词只会挤掉表演。
    #   实测《凤血重燃》E01 段1（中簪将死）：台词 2.1 字/秒，出片的问题不是「没人说话」，
    #   而是「女主中簪零反应」——那是 A7 的活，不该让 A5 顶。
    #   判据：不给单词量开口子（EYE_MOVE 里 go/come/hold 太泛滥），改用**通道覆盖率**——
    #   每镜至少 3 个通道有人在做具体的事，就不算空场。
    # 快切稿适配（2026-11-11）：两个 1.1s 短镜是同一动作的「起 / 反应」，
    # 0.4s 闪帧是视觉冲击帧，四通道按镜组判才不会把好稿打成「空场」。
    # 只在短镜占多数的稿启用；电影长镜稿保持原单镜口径。SKIP 显式打印，不静默。
    def _dur_a5(s):
        m = re.search(r"\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)s\)", s)
        return (float(m.group(2)) - float(m.group(1))) if m else None
    ds = [_dur_a5(st) for _, _, st in shots]
    fast = bool(ds) and sum(1 for d in ds if d is not None and d <= 1.5) >= len(ds) * 0.6
    units, buf = [], []
    if fast:
        for _, _, st in shots:
            buf.append(st)
            if len(buf) == 2:
                units.append(" ".join(buf)); buf = []
        if buf:
            units.append(" ".join(buf))
        print("  ⤵️  SKIP(A5 快切镜组)：%d 镜合并为 %d 组判四通道；"
              "整组通道不满仍报红，不静默放过" % (len(shots), len(units)))
    else:
        units = [st for _, _, st in shots]
    ch_dense = 0
    for stext in units:
        ch = sum([bool(FACE_MUSCLE.search(stext)), bool(EYE.search(stext)),
                  bool(HAND.search(stext)), bool(BREATH.search(stext))])
        if ch >= 3:
            ch_dense += 1
    dense = bool(units) and ch_dense == len(units)
    if rate < 3.5 and not dense:
        res.append(("A5", "🔴", "本段台词 %d 字 / %.1fs = %.1f 字每秒（下限 3.5）：空场太多，"
                              "模型会拿 Default 站姿（正面·垂手·脸朝前）填空 —— 加词，别删词"
                    % (dlg_chars, secs, rate)))
    elif rate < 3.5:
        res.append(("B4b", "🟡", "本段台词 %.1f 字每秒（低于 3.5），但 %d/%d 镜四通道写满 —— "
                                "不算空场，死亡/重伤/独处段可保持" % (rate, ch_dense, len(shots))))
    elif rate < 4.5:
        res.append(("B4", "🟡", "本段 %.1f 字每秒（爽文节奏 5–7）：可接受但偏拖，能再加 5–10 字"
                    % rate))

    # ---- A12/A13/A14 脸（有没有写脸 / 年龄会不会漂 / 皮肤有没有要） ----
    subs = split_subjects(body)
    has_person = False
    for no, sdef in subs:
        age = parse_age(sdef)
        is_person = age is not None or bool(re.search(r"\b(?:woman|man|girl|boy|person|clerk|guard)\b", sdef, re.I))
        if not is_person:
            continue
        has_person = True
        missing = [k for k, pat in FACE_ANCHOR if not re.search(pat, sdef, re.I)]
        if missing:
            res.append(("A12", "🔴", "<Subject %d> 脸缺 %s → 模型只能照场景语义猜长相，猜出来就是蜡人"
                        % (no, "／".join(missing))))
        if age is not None and age < 42:
            drift = sorted(set(d.lower() for d in AGE_DRIFT.findall(sdef)))
            if drift:
                res.append(("A13", "🔴", "<Subject %d> 设定 %d 岁，定义里却写了「%s」→ 年龄会被拉过四十"
                            % (no, age, ",".join(drift))))
        # ---- A17 额头纹路 ----
        folds = fold_hits(sdef)
        if folds:
            if age is not None and age < 42:
                res.append(("A17", "🔴",
                            "<Subject %d> 设定 %d 岁，脸卡却写了额头纹路「%s」→ 出片额上是一套横沟，"
                            "看着比设定老十五岁。年轻靠骨相和脂肪层写，不靠纹路"
                            % (no, age, ",".join(folds))))
            elif not (COUNT_LOCK.search(sdef) and SHALLOW_LOCK.search(sdef)):
                res.append(("A17", "🟡",
                            "<Subject %d> 额头纹路「%s」没锁死条数和浅度（要 one/two + shallow/faint）"
                            "→ 模型会顺着满额画，出来像刻的" % (no, ",".join(folds))))
        else:
            neg = NEG_FORM.search(sdef)
            if neg:
                res.append(("A17", "🟡",
                            "<Subject %d> 用了否定式「%s」写额头。模型只读进 forehead + line，照样画。"
                            "改成正面的形状：one smooth unbroken plane / one smooth plate"
                            % (no, neg.group(0))))
    if has_person and not SKIN_PROOF.search(dd):
        res.append(("A14", "🔴", "本段人物有脸，但全段没有一处皮肤质感词（毛孔／睫毛／唇纹／绒毛／油光）"
                                  "→ 8 步采样会用平滑渐变填脸，出来是蜡"))

    # ---- A18 状态道具跨镜丢失（2026-11-08 · 00082 伤口自己消失） ----
    # 病因：Ref2VA 的参考图决定「人长什么样、穿什么」，那是**基态**。伤口、血、脏污、湿发
    # 都是偏离基态的外观变更，参考图里没有 → 每镜独立重绘时自动回落到干净版。
    # 所以这类状态必须在**每个**含该主体的镜头里重新声明，只写在 subject_definitions 一次不够。
    # 实测 00082：段1 全段 wound/hole 各 0 次，只有 "out of her chest"；出片 0.7s 之后胸口全干净。
    # 00085 新增：正文写了伤/皱褶，但定义层一个都没有 → 这个状态没进基态。
    # 判据原先只看「定义里有伤」才继续，于是把伤从定义挪进动作之后就整条静默失效
    # ——正向绿、负向也绿（负向验证已抓过一次）。所以反向也查一遍。
    if INJURY_HINT.search(dd) and not any(INJURY_HINT.search(sd) for _, sd in subs):
        res.append(("A18", "🔴",
                    "正文写了受伤/皱褶状态，但 subject_definitions 里一个都没有 → 参考图里没有这个状态，"
                    "每镜各画一版（时有时无、位置乱跳）。把「位置+形状」写进定义当基态，例："
                    "the silk at the front of the robe bunched and pulled out of shape below her collarbone"))
    for s_no, sdef in subs:
        if not INJURY_HINT.search(sdef):
            continue
        pname = re.search(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b",
                          sdef.split("<Picture")[0])
        aliases = ["<Subject %d>" % s_no, "(S%d)" % s_no]
        if pname:
            aliases.append(pname.group(1))
        touched, lost = 0, []
        for no, pos, stext in shots:
            if not any(a in stext for a in aliases):
                continue
            touched += 1
            if not WOUND_W.search(stext):
                lost.append(no)
        if touched and lost:
            res.append(("A18", "🔴",
                        "<Subject %d> 定义里有伤，但 Shot %s 里没有伤口锚 → 这些镜头会画成干净版，"
                        "伤口在剪辑点上自己愈合。每镜补一次「位置+状态」："
                        "允许 the bunched silk at her chest／the folds standing up／pulled out of shape／"
                        "standing crease／the place her own hand has been holding；"
                        "禁止 wound／puncture／blood／stain／dark patch／black-red／torn open／gaping／soaked"
                        "（任何颜色词都会渲染成创口渗血，过不了审）"
                        % (s_no, "／".join(map(str, lost)))))

    # ---- A19 服装色冲突（2026-11-08 · "white robe" 把血引到了白布上） ----
    # 实测 00082：定义为 vermilion-red robe，段1 正文写 "lands on the white robe"。
    # 模型无法调和 → 造了一件白袍，伤口跟着转移到白布上（第 1、2 格满屏白丝织物）。
    defined_colors = set()
    for _, sdef in subs:
        for m in re.finditer(r"\b(%s)\s+(?:[\w-]+\s+){0,2}?%s\b" % (COLOR_W, GARMENT_W),
                             sdef, re.I):
            defined_colors.add(m.group(1).lower())
    if defined_colors:
        bad = []
        for m in re.finditer(r"\b(%s)\s+(?:[\w-]+\s+){0,2}?%s\b" % (COLOR_W, GARMENT_W),
                             dd, re.I):
            c = m.group(1).lower()
            if c not in defined_colors:
                bad.append(m.group(0))
        if bad:
            res.append(("A19", "🔴",
                        "正文出现定义里没有的衣服颜色「%s」（定义色：%s）→ 模型会另造一件，"
                        "颜色一换，身上的伤/血/污就跟着搬到新衣服上。改回同色或删掉这句"
                        % ("、".join(sorted(set(bad))[:3]), "／".join(sorted(defined_colors)))))

    # ---- A20 retention 锁死变化中的状态（2026-11-08） ----
    # "her robe stays exactly the same in every frame / the same dark stain at the chest"
    # 本意是保身份，实际是命令模型把「正在流血的伤口」保持成一模一样的静态污渍。
    # 身份＝骨相与服装剪裁不变；正在变化的东西（伤、血、汗、泪、脏污）必须显式豁免。
    # ⚠️ 只查人。道具的「永不变化」是对的——毒簪上的残毒就该 the stain never spreads，
    #    把它判红会逼人去改对的东西（段5/6/7 实测误报）。
    ret_m = re.search(r"retention_analysis:\s*(.*?)(?=\ndetailed_description:)", body, re.S)
    if ret_m:
        sub_map = dict(subs)
        for line in ret_m.group(1).split("\n"):
            m0 = re.match(r"\s*<Subject (\d+)>", line)
            if m0:
                sdef = sub_map.get(int(m0.group(1)), "")
                # 只看定义的主语短语（"<Subject N> is 〇〇 in <Picture"，取到第一个逗号）。
                # 不能扫整条定义——人物定义里本来就写 "a jade hairpin" "a vermilion robe"，
                # 一扫就把人当成道具跳过了（实测 A20 在旧稿上漏报就是这个原因）。
                head = re.split(r",|\s+in\s+<Picture", sdef, 1)[0]
                # fail-closed：只有主语明确是道具/场景才跳过，其余按人查。
                if re.search(r"\b(?:prop|background|scene|setting|chamber|room|hall|palace|"
                             r"hairpin|robe|mirror|bed|curtain|street|forest|dress|gown)\b",
                             head, re.I):
                    continue
            for sent in re.split(r"[.;]\s*", line):
                face_frozen = re.search(
                    r"\bthe\s+face\s+does\s+not\s+change\s+shape\b|\bface\s+stays?\s+(?:still|fixed)\b"
                    r"|\bthe\s+face\s+stays?\s+exactly\s+the\s+same\b", sent, re.I)
                if face_frozen or (
                        re.search(r"(?:stays?\s+exactly\s+the\s+same|never\s+changes?|"
                                  r"does\s+not\s+change\s+shape)", sent, re.I)
                        and MUTABLE_W.search(sent)):
                    res.append(("A20", "🔴",
                                "retention 把会变的东西锁成不变：「%s」→ 模型照字面执行，"
                                "伤口定格成贴图／表情一起冻住。伤/血/汗改成「not held still: "
                                "stays open, never closes, the stain only spreads」；"
                                "脸改成「her features stay the same, her expression is free to move」"
                                % sent.strip()[:70]))
                    break

    # ---- A1 冻结指令（扫全正文） ----
    for pat, label in FREEZE_RED:
        for m in re.finditer(pat, body, re.I):
            s = max(0, m.start() - 60)
            res.append(("A1", "🔴", "冻结指令「%s」：…%s…" % (label, body[s:m.end() + 40].replace("\n", " "))))
            break
    for pat, label in FREEZE_YELLOW:
        for m in re.finditer(pat, body, re.I):
            res.append(("A1", "🟡", "%s：…%s…" % (label, body[max(0, m.start() - 40):m.end() + 30].replace("\n", " "))))
            break

    shots = split_shots(dd)
    if not shots:
        shots = [(1, 0, dd)]

    speaker_shots = {}
    for no, pos, stext in shots:
        # ---- A2 眼睛 ----
        # 没脸可拍就不要求眼睛：纯手部/纯物特写里写眼睛是错规则
        hand_only = not FACE_PRESENT.search(stext)
        eye_hits = EYE.findall(stext)
        moves = set(x.lower() for x in EYE_MOVE.findall(stext))
        if hand_only:
            pass
        elif not eye_hits:
            res.append(("A2", "🔴", "[Shot %d] 零眼睛描写 → 玻璃眼珠" % no))
        elif len(moves) < 2:
            res.append(("A2", "🔴", "[Shot %d] 眼睛方向动词只有 %d 个（%s）→ 需要起点+落点"
                        % (no, len(moves), ",".join(sorted(moves)) or "无")))

        # ---- B1 四通道 ----
        missing = []
        if not FACE_MUSCLE.search(stext):
            missing.append("脸")
        if not EYE.search(stext) and not hand_only:
            missing.append("眼")
        if not HAND.search(stext):
            missing.append("手")
        if not BREATH.search(stext):
            missing.append("息")
        if missing:
            res.append(("B1", "🟡", "[Shot %d] 缺通道：%s" % (no, "／".join(missing))))

        # ---- A3/A4/B2/B3 台词镜 ----
        for dm in re.finditer(r"<d>(.*?)</d>", stext, re.S):
            # 剥掉语者标记链（<Subject N>, a woman with …, (S1), says:）再取窗口——
            # 音色描述占 100+ 字符，不剥掉会把真正的准备动作挤出去。
            # 只剥「紧贴 <d> 且内部无句号」的那一条，否则会把整镜正文都剥没。
            pre_raw = stext[max(0, dm.start() - 420):dm.start()]
            pre = pre_raw
            for m in reversed(list(re.finditer(r"<Subject \d+>", pre_raw))):
                if "." not in pre_raw[m.start():]:
                    pre = pre_raw[:m.start()]
                    break
            pre = pre[-200:]
            has_prepare = bool(BREATH.search(pre) or FACE_MUSCLE.search(pre) or
                               re.search(r"\b(?:pauses?|beat|then|before|once)\b", pre, re.I))
            if not has_prepare:
                res.append(("A3", "🔴", "[Shot %d] 台词前无任何准备（呼吸/肌肉/动作）→ 表情与台词同时启动＝念台词" % no))
            if not HAND.search(stext):
                res.append(("A4", "🔴", "[Shot %d] 台词镜手部零动作 → 手一空就是摆拍" % no))
            # B2 says: 直接接 <d>（A3 已通过说明有准备，不重复报）
            if not has_prepare and re.search(r"\bsays?\s*:\s*<d>", stext):
                res.append(("B2", "🟡", "[Shot %d] says: 直接接台词，无动作锚" % no))
            # B3 余韵
            post = stext[dm.end():dm.end() + 120]
            if not (BREATH.search(post) or FACE_MUSCLE.search(post) or HAND.search(post)
                    or EYE.search(post)):
                res.append(("B3", "🟡", "[Shot %d] 台词后 120 字符无任何动作 → 说完就切＝读完就走" % no))
            # 记录说话者
            who = re.findall(r"<Subject \d+>\s*\(S\d\)", pre)
            if who:
                speaker_shots.setdefault(no, set()).add(who[-1].split(">")[0] + ">")

        # A6 情绪裸副词
        advs = EMO_ADV.findall(stext)
        if advs and not FACE_MUSCLE.search(stext):
            res.append(("A6", "🔴", "[Shot %d] 情绪副词「%s」无肌肉动作承接 → 形容词是结果，不是指令"
                        % (no, ",".join(sorted(set(advs))))))

    # ---- A8 身体空转（密集台词的真正兜底） ----
    # 台词放开以后，唯一会让画面僵的是「嘴在说、身上没活」。
    # 不是删词，是给身体并行任务：手活 / 切镜 / 位移。
    if dlg_chars >= 40:
        hand_total = len(HAND.findall(dd))
        move_hit = bool(MOVE.search(dd))
        if hand_total < 3 and not move_hit:
            res.append(("A8", "🔴", "本段台词 %d 字，全段手部动作仅 %d 次且无位移 → 嘴占满、身上空转"
                        % (dlg_chars, hand_total)))
        elif len(shots) < 2:
            res.append(("A8", "🔴", "本段台词 %d 字全挤在一个机位里 → 密集对话至少切 2 镜"
                        % dlg_chars))
    # 长句：单句超 30 字，句内必须有手活或位移托着，否则气一长人就飘
    for no, pos, stext in shots:
        for dm in re.finditer(r"<d>(.*?)</d>", stext, re.S):
            n = len(re.findall(r"[\u4e00-\u9fff]", dm.group(1)))
            if n > 30:
                around = stext[dm.start():dm.end() + 160]
                if not HAND.search(around) and not MOVE.search(around):
                    res.append(("A8", "🔴", "[Shot %d] 单句 %d 字，句内零手活零位移 → 长句必飘" % (no, n)))

    # ---- A9 动作过载（上限：给它十件事，它只做三件） ----
    # 实拍铁证：旧稿 Shot1 写 8 个事件 / 3 秒 → 模型只执行 3 个，且手指畸形。
    # 写「不动」它 100% 执行，写「动」它按算力打折，打折后落回 Default 站姿。
    # 判据：单句（剥掉台词）主动作 ≤2。微动（眼/息/下颌）不算主动作。
    dd_clean = DLG_SUB.sub(" SPEAKS ", dd)
    for no, pos, stext in shots:
        sent_c_all = DLG_SUB.sub(" SPEAKS ", stext)
        # 景别词 close-up / medium close-up 里的 "close" 不是动作动词；
        # 旧口径把它算进 ACT_VERB 的 closes?，把「特写＋两动作」误判成三动作过载。
        # ⚠️ 占位词不能用 "shot size"：MICRO_SUBJ 含 `shot`，会让同句**所有**动作
        #    都被当成「镜头运动持续参数」跳过 → A9 整条判据假绿（2026-11-11 双向验抓到）。
        #    改用一个既不在 ACT_VERB 也不在 MICRO_SUBJ 的中性词。
        sent_c_all = re.sub(r"\b(?:extreme |medium )?close-up\b|\b\d+\s*mm\b",
                            "optics", sent_c_all, flags=re.I)
        for sent in re.split(r"(?<=[.!?])\s+", sent_c_all.strip()):
            acts = []
            for vm in ACT_VERB.finditer(sent):
                pre = sent[max(0, vm.start() - 32):vm.start()]
                if MICRO_SUBJ.search(pre):
                    continue  # 眼动/呼吸/镜头运动：是持续参数，不是事件
                acts.append(vm.group(0).lower())
            if len(acts) >= 3:
                res.append(("A9", "🔴", "[Shot %d] 单句塞了 %d 个动作（%s …）→ 3 秒做不完，"
                            "模型会丢弃后面的，只留第一个；拆句或删到 2 个"
                            % (no, len(acts), "/".join(acts[:4]))))


    # ---- A10 光源方向 / B5 机位高度（五维参数里最容易漏的两项） ----
    # 不写方向 → 模型猜成均匀柔光 → 画面平；段与段之间光不一致，剪起来像不同天拍的。
    if not LIGHT_DIR.search(dd):
        res.append(("A10", "🔴", "全段没有光源方向（from frame left / raking in / backlit / "
                    "daylight leaks in…）→ 模型会猜成均匀柔光，画面平且与相邻段接不上"))
    for no, pos, stext in shots:
        if not CAM_HEIGHT.search(stext):
            res.append(("B5", "🟡", "[Shot %d] 缺机位高度（camera at chest height / tabletop height / "
                        "eye level / tilted down 20 degrees）→ 模型猜成平视" % no))

    # ---- A11 画面文字纪律 ----
    # 给真字 = 对的做法。用「像字的笔画」的词 = 错的做法。
    # 铁律：绝不给模型「留白 or 乱写」的二选一，它一定选乱写。
    for no, pos, stext in shots:
        has_text = bool(TEXT_ON_SCREEN.search(stext))
        seek = TEXT_SEEKING_WORDS.findall(stext)
        if has_text:
            if not CAM_STATIC.search(stext):
                res.append(("A11", "🔴", "[Shot %d] 画面有中文但机位不是 static → 字会逐帧蠕动（蚂蚁字）。"
                            "加 locked off and static" % no))
            if not TEXT_STABLE.search(stext):
                res.append(("A11", "🔴", "[Shot %d] 画面有中文但没写稳定性声明 → 加 "
                            "holding identical in every frame" % no))
            if seek:
                res.append(("A11", "🔴", "[Shot %d] 已经给了真字，却又写了「索要笔画」的词（%s）→ "
                            "两者打架，模型会去画「像字的东西」。删掉这些词"
                            % (no, "/".join(sorted(set(w.lower() for w in seek))[:3]))))
        elif seek:
            res.append(("A11", "🔴", "[Shot %d] 用「索要笔画」的词（%s）但没给真字 → "
                        "这是「留白 or 乱写」的二选一，它一定选乱写。要么直接写中文进双引号，"
                        "要么换成形态描写（every ruled line is empty）"
                        % (no, "/".join(sorted(set(w.lower() for w in seek))[:3]))))

    # ---- A15 视线落点（黄灯：是不是画外，脚本判不了，留给人确认） ----
    # 「可判定的写进代码，要判断的留在手上」——同框镜看对方当然不用坐标，
    # 所以这里只提示，不阻塞。真正的红灯留给成片验片（抽 8 帧数瞳孔）。
    for no, pos, stext in shots:
        for m in LOOK_AT_PERSON.finditer(stext):
            w0 = max(0, m.start() - 90)
            w1 = min(len(stext), m.end() + 90)
            if not LOOK_COORD.search(stext[w0:w1]):
                res.append(("A15", "🟡",
                            "[Shot %d] 「%s」—— 确认这个人在不在画内。在画外就必须给 "
                            "off frame right + at the height of his own eyes + three feet away，"
                            "并让头跟着转；同框可忽略" % (no, m.group(0)[:46].strip())))

    # ---- A16 垂眼 ≠ 闭眼（说了话还闭着眼，戏就废了） ----
    for no, pos, stext in shots:
        if not DOWNLOOK.search(stext):
            continue
        if LID_AWAKE.search(stext):
            continue
        if SPEECH.search(stext):
            res.append(("A16", "🔴",
                        "[Shot %d] 写了「向下看」却没交代眼皮还睁着，而这一镜他要开口说话 → "
                        "模型会把眼皮合上，变成闭眼演台词。补 the lids staying up / "
                        "the irises still catching the light" % no))
        else:
            res.append(("A16", "🟡",
                        "[Shot %d] 写了「向下看」但没写眼皮状态 → 若这场不是特意要闭眼"
                        "（哭／忍痛／回忆），补 the lids staying up" % no))

    # ---- A7 听者死了 ----
    # 只查人。场景（studio/room）和道具（book/table）本来就不会动
    #
    # ⚠️ 2026-11-08 修盲区（实测《凤血重燃》E01 段1 出片 00081）：
    #   旧版拿 `<Subject 1>` 这个**字面**去正文里搜。但六段式的正文按官方模板写的是
    #   `Lu Zhao (S1)` / `Lu Zhao`，永远不会出现尖括号全称 → 每段 cnt 恒 0 之外的更坏结果：
    #   all_subj 与正文零交集，dead 恒空 → **A7 永不报警，全绿**。
    #   后果：女主中簪、簪子从胸口拔出、黑血滴落，全程零表情零呼吸，A7 照样放行。
    #   修法：别名三路合一 —— `<Subject N>` / `(SN)` / 人名（从 subject_definitions 抽，全大写词判别）。
    #   场景与道具定义全小写开头（the cold palace chamber / the jade poison hairpin），自然被排除。
    SCENE_W = re.compile(r"\b(?:chamber|room|hall|palace|bed|curtain|mirror|window|"
                         r"lattice|corridor|courtyard|street|forest|temple|shop|"
                         r"station|office|car|train|alley)\b", re.I)
    defs = re.findall(r"<Subject (\d+)>\s+is\s+([^\n]{0,160})", body)
    alias = {}
    for sid, d in defs:
        # 2026-11-08 补：画外音角色豁免。只在门外/画外说话、全段不入画的角色，
        # 不可能有「自己的动作」，判她零动作是误伤（实测 E01 段7 陆萦只在门外喊话）。
        # 声明方式：subject_definitions 或 retention_analysis 里给该 Subject 标 voice only / off-screen。
        if re.search(r"<Subject %s>[^\n]{0,60}(?:voice\s*only|off[- ]screen)" % sid, body, re.I):
            continue
        head = d.split("<Picture")[0] if "<Picture" in d else d
        nm = re.search(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b", head)
        pname = nm.group(1) if nm else ""
        is_person = bool(pname) and not SCENE_W.search(head)
        al = ["<Subject %s>" % sid, "(S%s)" % sid]
        if is_person:
            al.append(pname)
        alias["<Subject %s>" % sid] = (al, is_person)
    all_subj = {s for s, (_, p) in alias.items() if p}
    dead = []
    for s in sorted(all_subj):
        # 该主体有没有"自己的"动作：只认**紧邻名字**的动作词，且跳过所有格。
        # ⚠️ 旧版取名字后 200 字符泛搜，会把**别人的手**算到这个角色头上——
        #    实测段1：`she watches Lu Zhao's face ... her own hand presses her sleeve`
        #    陆昭明明是宾语，却被判"有动作"，于是她全程零表情零呼吸照样过关。
        cnt = 0
        for no, pos, stext in shots:
            for a in alias[s][0]:
                for m in re.finditer(re.escape(a), stext):
                    tail = stext[m.end():m.end() + 120]
                    if re.match(r"\s*['’]s\b", tail):   # Lu Zhao's face = 她是宾语，不是她动
                        continue
                    if HAND.search(tail) or FACE_MUSCLE.search(tail) or BREATH.search(tail):
                        cnt += 1
                        break
                if cnt:
                    break
            if cnt:
                break
        if cnt == 0:
            dead.append(s)
    if len(all_subj) > 1 and dead:
        res.append(("A7", "🔴", "以下角色全程零动作（听的时候是背景板）：%s" % "、".join(dead)))

    return res, name


# ---------------------------------------------------------------- 自检样本
# 2026-11-12：合规标杆稿。0 红 0 黄，改它之前先想清楚——任何一条判据的
# 检测口径变了，这里必须同步，否则自检会报「锚点失效」而不是静默放过。
_ST_GOOD = """```text
subject_definitions:
<Subject 1> Lu Zhao, a twenty-two years old young woman, a narrow oval face, straight brows over dark almond eyes with a still level gaze, a straight small nose with narrow nostrils, full lips with a clear cupid bow, skin texture of real skin with fine pores and lashes separate. She wears a vermilion-red robe with cream trim.
<Subject 2> Yuwen Yuan, a twenty-nine years old man, a long bony face, straight heavy brows over grey-blue irises, a high bridge nose, thin lips, skin grain with a faint sheen of oil. He wears a black robe with silver embroidery.

summary: A dying woman and the man who poisoned her test each other across a bed.

retention_analysis: Keep the same faces, the same hairstyles, the same vermilion-red and black robes, the same bed and the same candlelight in every shot.

detailed_description:
[Shot 1] (0.0-5.0s) Camera at chest height, static. Warm candlelight rakes in from frame left and the fine pores across her cheekbones catch it. Lu Zhao lies flat on the carved wooden bed, her dark almond eyes open and level, lids staying up. Her lips part on a slow breath, the breath lifting her chest, then her right hand slides across the sheet and grips the folded silk. She says: <d>[Chinese] 上一世我死于枕边人，这一世我先看清他，再看他手里这盏灯。</d> Her fingers tighten on the silk, the knuckles going pale, and her gaze holds his face across the two feet of air between them.

[Shot 2] (5.0-10.0s) Camera at eye height, a slow push in. The candlelight from frame left, a second dim light behind his shoulder, separate lashes shadowed on his cheek. Yuwen Yuan stands at the foot of the bed, his gaze drops to her hand on the silk, the lids staying up, travels up to her face and settles on her eyes. His jaw muscle jumps once, one slow exhale through his nose, and his left hand curls around the bedpost until the wood creaks. He says: <d>[Chinese] 你看清了又如何，这宫里从来没人能活着走出去，你也不例外。</d> His thumb presses a slow circle into the carved post, his mouth flat and closed, and he does not blink.

overall_soundscape: A low room tone, the candle wick ticking, cloth shifting on the sheet, one creak from the bedpost.

non_diegetic_music: A single low bowed string, sustained, no percussion.
```
"""


def _selftest():
    """自检：内嵌合规标杆稿 + 逐条破坏，验证「好稿必绿、坏稿必红且命中判据码」。

    2026-11-12 新增。不是「跑通不崩就算过」：每条坏样本都断言**精确命中**
    指定判据码，用来抓「正向绿、负向也绿」那类静默失效（00082 伤口消失、
    00085 换词失效都踩过）。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="acting_st_")
    ok = fail = 0
    n = [0]

    def mut(base, old, new):
        if old not in base:
            raise AssertionError("样本锚点已失效（判据口径变了？先更新 _ST_GOOD）: %r" % old[:40])
        return base.replace(old, new, 1)

    def out_of(text):
        n[0] += 1
        p = os.path.join(tmp, "case%02d.md" % n[0])
        io.open(p, "w", encoding="utf-8").write(text)
        r = subprocess.run([sys.executable, here, p], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.stdout or ""

    def case(name, text, want_red, codes=(), forbid=()):
        nonlocal ok, fail
        out = out_of(text)
        m = re.search(r"RESULT_RED=(\d+)", out)
        reds = int(m.group(1)) if m else -1
        hit = [c for c in codes if re.search(r"\b%s\b" % c, out)]
        bad = [c for c in forbid if re.search(r"\b%s\b" % c, out)]
        good = (reds == 0 if want_red == 0 else reds >= want_red) \
            and len(hit) == len(codes) and not bad
        if good:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  reds=%s 命中=%s 误报=%s" % (name, reds, hit, bad))

    try:
        case("A 合规标杆稿 → 0 红", _ST_GOOD, 0)

        # B 皮肤质感词只在 dd 里认（写进 subject_definitions 不算）
        case("B 删 dd 皮肤质感词 → A14",
             mut(mut(_ST_GOOD, "the fine pores across her cheekbones catch it", "the light catches it"),
                 "separate lashes shadowed on his cheek", "a shadow on his cheek"),
             1, ("A14",))

        # C 脸卡缺眉骨锚点
        case("C 删 Subject 1 的 brow → A12",
             mut(_ST_GOOD, "straight brows over dark almond eyes", "dark almond eyes"),
             1, ("A12",))

        # D 台词密度塌到下限以下（A5「加词别删词」）
        #   注意：A5 有「动作填充豁免」——四通道写满就只报 B4b 黄。所以这里必须
        #   同时让通道空着，测的才是 A5 的红出口本体。
        a5_bad = ("""```text
subject_definitions:
<Subject 1> A woman in a red robe.

summary: x

retention_analysis: y

detailed_description:
[Shot 1] (0.0-10.0s) Camera at chest height. A woman sits on a bench. She says: <d>[Chinese] 嗯。</d>

overall_soundscape: room tone.

non_diegetic_music: none.
```
""")
        case("D 台词 1 字/10s 且四通道空 → A5", a5_bad, 1, ("A5",))

        # E 情绪副词无肌肉承接
        a6_bad = ("""```text
subject_definitions:
<Subject 1> A woman in a red robe.

summary: x

retention_analysis: y

detailed_description:
[Shot 1] (0.0-5.0s) Camera at chest height. She says coldly: <d>[Chinese] 你走吧，别回头。</d>

overall_soundscape: room tone.

non_diegetic_music: none.
```
""")
        case("E coldly 无肌肉承接 → A6", a6_bad, 1, ("A6",))

        # F 全段无光源方向
        case("F 删光源方向 → A10",
             mut(mut(_ST_GOOD, "Warm candlelight rakes in from frame left and the fine pores across her cheekbones catch it.",
                     "The fine pores across her cheekbones catch it."),
                 "The candlelight from frame left, a second dim light behind his shoulder, separate lashes shadowed on his cheek.",
                 "Separate lashes shadowed on his cheek."),
             1, ("A10",))

        # G 眼睛描写全删 → A2 玻璃眼珠
        case("G 删眼睛方向动词 → A2",
             mut(_ST_GOOD,
                 "his gaze drops to her hand on the silk, the lids staying up, travels up to her face and settles on her eyes",
                 "he stands still"),
             1, ("A2",))

        # H 找不到 detailed_description → X1 而不是静默 0 红
        case("H 六段式缺 detailed_description → X1",
             "subject_definitions:\n<Subject 1> a woman\n\nsummary: x\n",
             1, ("X1",))

        # I 空文件同样不许静默放行
        case("I 空文件 → 必红", "", 1)

        # J 目录模式要能扫到 SEG*.md（调用链本身）
        seg = os.path.join(tmp, "segdir")
        os.makedirs(seg, exist_ok=True)
        io.open(os.path.join(seg, "SEG01.md"), "w", encoding="utf-8").write(_ST_GOOD)
        r = subprocess.run([sys.executable, here, seg], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        if "SEG01.md" in (r.stdout or "") and "RESULT_RED=0" in (r.stdout or ""):
            ok += 1
            print("  PASS  J 目录模式扫到 SEG*.md 且判 0 红")
        else:
            fail += 1
            print("  FAIL  J 目录模式  %s" % (r.stdout or "")[-160:])

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if "--selftest" in argv[1:]:
        return _selftest()
    if len(argv) < 2:
        print(__doc__)
        return 2
    targets = []
    for a in argv[1:]:
        if os.path.isdir(a):
            targets += sorted(glob.glob(os.path.join(a, "SEG*.md")))
        else:
            targets += sorted(glob.glob(a))
    if not targets:
        print("没有匹配到文件")
        return 2

    total_red = total_yel = 0
    for p in targets:
        out = check_file(p)
        if isinstance(out, tuple) and len(out) == 2 and isinstance(out[0], list):
            res, name = out
        else:
            res, name = out, os.path.basename(p)
        red = [r for r in res if r[1] == "🔴"]
        yel = [r for r in res if r[1] == "🟡"]
        total_red += len(red)
        total_yel += len(yel)
        status = "✅ 通过" if not red else ("🔴 %d 红" % len(red))
        if not red and yel:
            status += " / 🟡 %d 黄" % len(yel)
        print("\n### %s  %s" % (name, status))
        for code, lvl, msg in res:
            print("   %s %-3s %s" % (lvl, code, msg))

    print("\n" + "=" * 60)
    print("合计：🔴 %d 红 ／ 🟡 %d 黄 ／ 文件 %d" % (total_red, total_yel, len(targets)))
    if total_red == 0:
        print("表演门禁：全部通过（木偶病未检出）")
    else:
        print("表演门禁：有阻塞项，改完再投喂")
    # 库级契约：输出标准 RESULT_ 行，供 流水线.py 精确汇总（原只靠退出码=1 红）
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (total_red, total_yel))
    return 0 if total_red == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
