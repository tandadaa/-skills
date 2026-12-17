#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 MiniMax H3 Ref2VA 官方六段式重建投喂稿，产出：
① <OUT>/H3_SEGS/SEG01..NN.md            逐段投喂单文件（官方格式 + 槽位表 + negative）
② <OUT>/<主稿stem>_合订本.md            合订本（每段头标时码 + 人物参考图槽位表）
官方依据：skills/minimax/references/h3-ref2va-prompt-guide.md

用法：
  python build_segments.py <主稿.md> [--out-seg DIR] [--out-merged FILE] [--allow-missing]
                          [--config 项目配置.py]
  不传 <主稿.md> 时默认退回《活到放学》项目主稿（向后兼容）。

⚠️ 多项目支持：下方「项目专属常量 + 行为开关」默认是《活到放学》模板（与重构前逐字节一致）。
换项目时：
  · 把项目差异抽到一个 buildcfg.py（提供下方 _OVERRIDE_KEYS 里的任意键），
  · 调用时加 `--config buildcfg.py`。
这样 build 逻辑只有这一份（单一真源），改一处全项目生效。
"""
import re, os, sys, argparse

# ---- 路径参数化（支持任意项目主稿）----
def _parse_args():
    ap = argparse.ArgumentParser(description="H3 六段式主稿 → 逐段投喂单文件重建器")
    ap.add_argument("src", nargs="?",
                    default=r"C:/Users/谭/Desktop/活到放学/03_EP01_分镜与H3六段式投喂稿_重制版.md",
                    help="主稿 .md（含 ## SEGxx — 段）")
    ap.add_argument("--out-seg", default=None, help="逐段输出目录（默认 <主稿所在目录>/H3_SEGS）")
    ap.add_argument("--out-merged", default=None, help="合订本路径（默认 <主稿stem>_合订本.md）")
    ap.add_argument("--allow-missing", action="store_true", help="允许缺「观众须知」的段（临时放行）")
    ap.add_argument("--config", default=None, help="项目配置 .py（外置项目专属常量与行为开关）")
    return ap.parse_args()

ARGS = _parse_args()
SRC = ARGS.src
BASE = os.path.dirname(os.path.abspath(SRC))
OUT_SEG = ARGS.out_seg or os.path.join(BASE, "H3_SEGS")
if ARGS.out_merged:
    OUT_MERGED = ARGS.out_merged
else:
    _stem = os.path.splitext(os.path.basename(SRC))[0]
    OUT_MERGED = os.path.join(BASE, f"{_stem}_合订本.md")
os.makedirs(OUT_SEG, exist_ok=True)

text = open(SRC, encoding="utf-8").read()

# ---------------- 解析主稿 ----------------
seg_head = re.compile(r"^##\s*SEG(\d+)\s*[—-]\s*(.+)$", re.M)
heads = list(seg_head.finditer(text))
segs = []
for i, m in enumerate(heads):
    num = int(m.group(1)); title = m.group(2).strip()
    start = m.end()
    nxt = re.search(r"^##\s*(?:SEG\d+|全局)", text[start:], re.M)
    end = start + nxt.start() if nxt else len(text)
    segs.append((num, title, text[start:end].strip()))

SECTIONS = ["subject_definitions", "summary", "retention_analysis",
            "detailed_description", "overall_soundscape", "non_diegetic_music"]

def parse_sections(body):
    cur = None; data = {s: "" for s in SECTIONS}; buf = []
    for ln in body.split("\n"):
        m = re.match(r"^\*\*(" + "|".join(SECTIONS) + r")\*\*\s*$", ln)
        if m:
            if cur is not None: data[cur] = "\n".join(buf).strip()
            cur = m.group(1); buf = []
        elif cur is not None:
            if ln.strip().startswith(">") or ln.strip() == "---":
                data[cur] = "\n".join(buf).strip(); cur = None; buf = []; continue
            buf.append(ln)
    if cur is not None: data[cur] = "\n".join(buf).strip()
    return data

def extract_dialogues(body):
    out = []
    for ln in body.split("\n"):
        s = ln.strip()
        if not s.startswith(">"): continue
        inner = s[1:].strip()
        m = re.search(r"(<d>.*?</d>)", inner, re.S)
        if not m: continue
        dialog = m.group(1)
        attr = inner.split("</d>", 1)[1] if "</d>" in inner else ""
        sm = re.search(r"—\s*\(([SNP]\d+|PA)\)\s*(.*)$", attr)
        sid, rest = (sm.group(1), sm.group(2).strip()) if sm else ("PA", "")
        if "," in rest:
            name, note = rest.split(",", 1); name, note = name.strip(), note.strip()
        else:
            name, note = rest, ""
        if sid == "PA": name = "The broadcast voice"
        if not name: name = "A student"
        out.append({"sid": sid, "name": name, "note": note.rstrip(". ").strip(), "dialog": dialog})
    return out

# ===== 项目专属常量（默认 = 《活到放学》模板，与重构前逐字节一致）=====
# 说话人 ID 统一为官方 (Sx)：N1->S7 N2->S8 PA->S9
SID_MAP = {"S1": "S1", "S2": "S2", "S3": "S3", "S4": "S4", "S5": "S5", "S6": "S6",
           "N1": "S7", "N2": "S8", "PA": "S9"}

# 槽位 -> 参考图文件名
SLOT_IMG = {1: "江砚.png", 2: "苏昭.png", 3: "李欣.png", 4: None, 5: "赵鸣.png",
            6: "周正平.png", 8: "道具板.png"}
IMG4 = {"Qian Lei": "钱磊.png", "Zheng Yao": "郑遥.png"}

# 道具类参考在 dd 里的别名（自动打标签用）
ALIASES = {8: ["the kraft notebook", "the attendance grid book", "the notebook grid page",
               "the bitten stub pencil", "the stub pencil", "the grid page"]}

STYLE = ("The target video uses a live-action cinematic horror style: evening-study classroom, "
         "green-white fluorescent tubes, black mirror windows, and a bright, drained color palette.")

# 对白必须内联进「所属镜头」——堆在段尾会被模型自由安放（实测：SEG01 提醒台词被放到黑雾吞噬之后）
DLG_SHOT = {
    1: [1, 3], 2: [1], 3: [3], 4: [3], 5: [1, 3, 3], 6: [1], 7: [2], 9: [2],
    10: [3, 3], 11: [4], 12: [1, 2], 13: [2], 14: [1, 2, 3, 3], 15: [4], 16: [2],
}
# 归雾八拍声明（8 拍跨两段：SEG01=1-3 开裂/渗出/裹身，SEG02=4-8 呼救→...→消失）
BEAT_RANGE = {1: "1-3", 2: "4-8"}

MIST_LAW = ("The black mist has no face, no eyes, no readable shape, and the ceiling lights stay "
            "fully bright throughout.")

# ---- 一致性锁定句 / 首秒微动（吸收自李一帆《AI长视频丝滑连贯的3个方法》· 四锚法） ----
# ④ 锁定句：图锁身份，句锁漂移。正向进 detailed_description 末尾，反向进 negative。
LOCK_POS = ("Continuity lock: the same visual style holds throughout the entire segment, the same cast "
            "keeps consistent facial features with no identity change, and the same environment keeps "
            "consistent lighting and background.")
# ③ 接缝锚：段 2+ 的 [Shot 1] 首秒只做微动，掩盖拼接点
MICRO_TAIL = (" In the first second only micro-movement: a held breath, dust hanging in the light; "
              "the larger action starts after that.")

# ---- 观众须知（`# 观众须知:` 声明 · 治「三四十秒还不知道在干嘛」）----
# 每段必须写一句话：**这一段观众必须知道什么**。写不出来 = 这段在凑时长。
# 缺条目的段 → 拒绝出稿（命令行加 `--allow-missing` 可临时放行）。
# 机检：`表演形机检.py` P15（缺声明/少于 8 字 → 黄灯）
VIEWER_MUST_KNOW = {
    1: "规则一已经被喇叭念出来了，而戴着耳机的钱磊没听见——他马上就要为这句没听见的话付出代价",
    2: "违反规则的人被黑雾裹住，只呼出一个字就消失了——从这一段起，那个座位永远空着",
    3: "全班都看见了却没人敢出声（憋住也是规则）；同时第二张白纸贴上，规则二来了",
    4: "江砚找到了辨真假规的方法（黑丝即假），并且知道了代价：每夜一条",
    5: "假规则开始在人堆里传播，郑遥是那颗种子",
    6: "信了假规的人被夺声——中罚第一次见血",
    7: "苏昭能救人，但每周只有一次，代价是手臂上的白痕与白气",
    8: "不能出声的教室里，他们用笔谈结盟，写完即撕",
    9: "点名点到名字时，名册上那一条变成了黑线",
    10: "放学铃响了，但他从门口回来了（钩子C）",
    11: "辨征的方法：先给一群正常对照，再给一个异常——观众在这里学会怎么认出灵者",
    12: "郑遥的第二剂；规则本身不杀人，杀人的是信",
    13: "广播开始念投票规则——狼人杀正式上膛",
    14: "楼梯间是这栋楼里唯一可以开口的地方",
    15: "赵鸣在黑板上写投票倡议，冲突发生在擦与改之间",
    16: "今天放不了学（题眼：活到放学）",
}

# ---------------- 官方 retention_analysis（逐段） ----------------
RET = {
1: ["<Subject 1> (appears in [Shot 1]): fully_preserved - identity, stained white track jacket and grey tee retained, seated in the third row.",
    "<Subject 3> (appears in [Shot 1]): fully_preserved - shoulder-length hair and the blue hairclip retained.",
    "<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 4]): fully_preserved - bowl cut, unzipped track jacket, hidden earbud and lap phone retained; his leap, the open-mouthed scream for help and the hands tearing at the mist are the closing action.",
    "<Picture 1> ([Shot 1] first frame): fully_preserved - the classroom master still governs the opening composition; the crack opens above <Subject 4>'s desk and the ceiling lights stay fully bright."],
2: ["<Subject 3> (appears in [Shot 1]): fully_preserved - half-risen posture, hand over her own mouth, blue hairclip retained.",
    "<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 3], [Shot 4]): fully_preserved - seated and rigid, wrapped head-to-shoulder in the black mist, bowl cut and unzipped jacket visible beneath it; the cry for help lasts under a second and decays at once into muffled whimpering, and the agony must read as tension and not movement - snapped-straight spine, clenched jaw, cords standing in the neck, fingers curling, one fine shudder, then stillness. He never leaves his seat and never thrashes; the mist keeps no face, no eyes and no readable shape and the ceiling lights stay fully bright.",
    "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: the crack open above the desk, the toppled chair, and the still-playing phone."],
3: ["<Subject 1> (appears in [Shot 1], [Shot 2]): fully_preserved - seated in the third row among the class, stained white track jacket and pen retained.",
    "<Subject 6> (appears in [Shot 4]): fully_preserved - grey suit, glasses, gauze-wrapped right index finger and the paper slips in his hand retained.",
    "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: the empty seat, the rocking chair, and the phone still playing on the floor."],
4: ["<Subject 1> (appears in [Shot 1]): fully_preserved - identity, stained white track jacket and pen retained; [Shot 2] and [Shot 3] are his point of view, so only his grip and breath appear.",
    "<Subject 2> (appears in [Shot 4]): fully_preserved - long hair with air bangs, pale skin and the worn metal pendant retained.",
    "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: the two blank papers on the blackboard and the frozen class."],
5: ["<Subject 1> (appears in [Shot 3], [Shot 4]): fully_preserved - identity, stained white track jacket and pen retained.",
    "<Subject 3> (appears in [Shot 3]): fully_preserved - shoulder-length hair and the blue hairclip retained.",
    "<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 4]): fully_preserved - shoulder-length hair with red butterfly hairclips, unbroken smile and the cupped-palm whisper retained.",
    "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: Su Zhao watching Jiang Yan across the rows."],
6: ["<Subject 4> (appears in [Shot 4]): fully_preserved - shoulder-length hair with red butterfly hairclips and the unbroken smile retained; the no-blink tell begins here.",
    "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: Li Xin and Jiang Yan exchanging looks."],
7: ["<Subject 2> (appears in [Shot 2], [Shot 3], [Shot 4]): fully_preserved - long hair with air bangs, pale skin and the worn pendant retained.",
    "<Subject 3> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - shoulder-length hair, blue hairclip and the collar ring mark retained.",
    "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: the voiceless boy clawing at his throat as the class recoils."],
8: ["<Subject 1> (appears in [Shot 1], [Shot 3], [Shot 4]): fully_preserved - identity, stained white track jacket and the pen hand retained.",
    "<Subject 2> (appears in [Shot 1], [Shot 2], [Shot 3], [Shot 4]): fully_preserved - long hair with air bangs, pale skin and the pendant swaying into frame retained.",
    "<Subject 8> (appears in [Shot 1], [Shot 3]): fully_preserved - the kraft notebook with its attendance grid and the bite-marked stub pencil retained; every ruled line stays empty in-frame.",
    "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: Su Zhao's white breath drifting and Jiang Yan's reflection watching."],
9: ["<Subject 6> (appears in [Shot 1], [Shot 2], [Shot 3], [Shot 4]): fully_preserved - grey suit, glasses and the gauze-wrapped right index finger retained.",
    "<Subject 8> (appears in [Shot 1], [Shot 3], [Shot 4]): fully_preserved - the kraft attendance grid book and the white chalk stubs retained; the grid's ruled lines stay empty except the single black line he draws.",
    "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: the crushed pages in Jiang Yan's pocket and both facing front."],
10: ["<Subject 3> (appears in [Shot 2], [Shot 4]): fully_preserved - shoulder-length hair and the blue hairclip retained.",
     "<Subject 4> (appears in [Shot 2], [Shot 3]): fully_preserved - bowl cut and unzipped track jacket retained; he is back and looks disturbingly normal, with no tell shown yet.",
     "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: the chalk stub at Li Xin's desk corner."],
11: ["<Subject 1> (appears in [Shot 4]): fully_preserved - identity, stained white track jacket and the notebook against his chest retained.",
     "<Subject 4> (appears in [Shot 2], [Shot 3], [Shot 4]): fully_preserved - bowl cut, unzipped track jacket and the water bottle retained; the blinking, shadow-lag and throat tells are the action.",
     "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: Jiang Yan stopped mid-step with his pen half-drawn."],
12: ["<Subject 3> (appears in [Shot 2], [Shot 4]): fully_preserved - shoulder-length hair, blue hairclip and the notebook clutched to her chest retained.",
     "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: Jiang Yan's pale knuckles around the notebook."],
13: ["<Subject 1> (appears in [Shot 4]): fully_preserved - identity, stained white track jacket and upturned face retained.",
     "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: Li Xin staring down the corridor at the laughing huddle."],
14: ["<Subject 1> (appears in [Shot 1], [Shot 3], [Shot 4]): fully_preserved - identity, stained white track jacket and low full voice retained.",
     "<Subject 2> (appears in [Shot 1], [Shot 2], [Shot 3], [Shot 4]): fully_preserved - long hair with air bangs, pale skin and the pendant catching the stairwell light retained.",
     "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: Jiang Yan's eyes and the distant smiling figure."],
15: ["<Subject 1> (appears in [Shot 2], [Shot 3], [Shot 4]): fully_preserved - identity, stained white track jacket and the eraser in hand retained.",
     "<Subject 5> (appears in [Shot 1], [Shot 3], [Shot 4]): fully_preserved - tall frame, wavy hair, red duty armband and the chalk in hand retained.",
     "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: the two separating on the stairwell step."],
16: ["<Subject 1> (appears in [Shot 3], [Shot 4]): fully_preserved - identity, stained white track jacket and the stub pencil frozen mid-air retained.",
     "<Subject 8> (appears in [Shot 3], [Shot 4]): fully_preserved - the notebook grid page retained; fresh strokes appear on it that no hand in the scene drew, and no readable writing resolves.",
     "<Picture 1> ([Shot 1] first frame): fully_preserved - inherited from the previous segment's last frame: the chalk dust hanging between the two boys."],
}

MIXED = ("The classroom holds a mix of boys and girls in the school's blue-and-white track suits.")

NEG = ("frozen static frame with blank stares, no camera movement, group scream in unison,\n"
       "identical crowd reactions, extra fingers, deformed hands, face or eyes inside the black mist,\n"
       "identical poses across the class, every face turned toward the camera,\n"
       "mannequin stillness, uniform posture, lifeless background extras,\n"
       "lights dimming during the mist scene, low-key pure black classroom,\n"
       "no visible text or writing on paper, blackboard or notebook; every ruled line stays empty,\n"
       "burned-in subtitles, captions, on-screen text, karaoke lyrics,\n"
       "watermark, beauty retouching, anime style,\n"
       "style drift, style change, character change, identity swap, sudden color shift, sudden lighting change")

# ===== 行为开关 / 扩展常量（默认 = 项目1 行为；--config 可覆盖）=====
USE_IMG4 = True            # 槽位4 是否走 IMG4 映射（项目1 钱磊/郑遥分段；项目2 直接 SLOT_IMG）
NEG_TEXT = NEG             # 含画面文字的段用的 negative（反乱码）
TEXT_SEGMENTS = set()      # 含"画面可见文字"的段（需 NEG_TEXT + # 文字实验: 1）
NAME_CN = {"Jiang Yan": "江砚", "Su Zhao": "苏昭", "Li Xin": "李欣", "Qian Lei": "钱磊",
           "Zhao Ming": "赵鸣", "Zhou Zhengping": "周正平", "Zheng Yao": "郑遥",
           "The broadcast voice": "广播", "A student": "同学"}   # block 模式对白中文名映射
SID_CN = {}                # inline 模式对白中文名映射（"S1" -> "沈知微" 等）
RETENTION_SOURCE = "dict"  # "dict"=用 RET[num]；"inline"=用主稿 **retention_analysis** 段
DIALOGUE_MODE = "block"    # "block"=从 > 块抽取+按 DLG_SHOT 注入；"inline"=对白已内联在 dd
PROJECT_TITLE = "《活到放学》"
TOTAL_SEGS = 16
SEG_SECONDS = 10
SLOT_ANCHOR_DESC = "首帧锚（上一段末帧；SEG01=教室电影剧照母版）"
MERGED_TITLE = "《活到放学》EP01 · H3 六段式投喂稿合订本"
MERGED_SPEC = "规格：**16 段 × 10s = 160s** ｜ 9:16 ｜ Ref2VA（全参考图生视频）｜ 每段一次生成调用"

# ---- --config 覆盖（单一真源：项目差异外置，逻辑不变）----
_OVERRIDE_KEYS = ["SID_MAP", "SLOT_IMG", "IMG4", "USE_IMG4", "ALIASES", "STYLE", "DLG_SHOT",
                  "BEAT_RANGE", "MIST_LAW", "LOCK_POS", "MICRO_TAIL", "VIEWER_MUST_KNOW", "RET",
                  "MIXED", "NEG", "NEG_TEXT", "TEXT_SEGMENTS", "NAME_CN", "SID_CN",
                  "RETENTION_SOURCE", "DIALOGUE_MODE", "PROJECT_TITLE", "TOTAL_SEGS",
                  "SEG_SECONDS", "SLOT_ANCHOR_DESC", "MERGED_TITLE", "MERGED_SPEC"]
if ARGS.config:
    import importlib.util as _ilu
    _spec = _ilu.spec_from_file_location("buildcfg", ARGS.config)
    _mod = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    for _k in _OVERRIDE_KEYS:
        if hasattr(_mod, _k):
            globals()[_k] = getattr(_mod, _k)

def tc(n):  # 段号 -> "MM:SS"
    s = (n - 1) * SEG_SECONDS
    return f"{s // 60:02d}:{s % 60:02d}"

def clean_pic_desc(desc):
    m = re.match(r"^SEG\d+\s*tail\s*[:：]\s*(.+)$", desc)
    if m:
        return "the previous segment's last frame — " + m.group(1)
    m = re.match(r"^master classroom still\s*[:：]\s*(.+)$", desc)
    if m:
        return "the master classroom still — " + m.group(1)
    return desc

def extract_inline_dialogues(dd):
    """inline 模式：对白已写在 detailed_description 内（<Subject N> (Sx) says: <d>[..]..</d>）。"""
    out = []
    for m in re.finditer(r"\(S(\d)\)[^:：]{0,200}?[:：]\s*<d>\[([^\]]+)\](.*?)</d>", dd, re.S):
        sid, lang, txt = m.group(1), m.group(2), m.group(3).strip()
        out.append({"sid": "S" + sid, "lang": lang, "text": txt})
    return out

built = []
html_cards = []   # 收集 (段号, 标题, prompt六段式, negative) 供「复制.html」一键复制页
# ---- 出稿门槛：每段都必须有「观众须知」----
_missing_vmk = [n for n, _t, _b in segs if not VIEWER_MUST_KNOW.get(n, "").strip()]
if _missing_vmk and not ARGS.allow_missing:
    print("❌ 缺「观众须知」的段：%s" % _missing_vmk)
    print("   在 VIEWER_MUST_KNOW 里为每一段写一句话：**这一段观众必须知道什么？**")
    print("   写不出来 = 这段在凑时长（删掉或重写）。临时放行：python build_segments.py --allow-missing")
    sys.exit(1)

for num, title, body in segs:
    data = parse_sections(body)
    diags = extract_dialogues(body)

    # --- subject_definitions ---
    sd_lines = []
    subjects = []          # [{slot,name,desc}]
    for ln in data["subject_definitions"].split("\n"):
        m = re.match(r"^-\s*`<Subject (\d+)>`\s*(.+)$", ln.strip())
        mp = re.match(r"^-\s*`<Picture (\d+)>`\s*(.+)$", ln.strip())
        if m:
            n = int(m.group(1)); rest = m.group(2).strip().rstrip(".")
            if "," in rest:
                name, desc = rest.split(",", 1); name, desc = name.strip(), desc.strip()
            else:
                name, desc = rest, ""
            subjects.append({"slot": n, "name": name, "desc": desc})
            sd_lines.append(f"<Subject {n}> is {name}, {desc}." if desc else f"<Subject {n}> is {name}.")
        elif mp:
            n = int(mp.group(1)); desc = clean_pic_desc(mp.group(2).strip().rstrip("."))
            sd_lines.append(f"<Picture {n}> is the first frame of [Shot 1], showing {desc}.")
        elif ln.strip():
            sd_lines.append(ln.strip())
    subjects.append({"slot": 0, "name": "Picture 1", "desc": ""})

    # --- summary（官方方括号前缀 + 标签化） ---
    if MIXED:
        sd_lines.insert(0, MIXED)
    summ = re.sub(r"^\[[^\]]+\]\s*", "", data["summary"]).strip()
    for s in subjects:
        if s["slot"] and s["name"] and s["name"] in summ:
            summ = re.sub(rf"\b{re.escape(s['name'])}\b", f"<Subject {s['slot']}>", summ)
    summ = "[reference generation + keyframe completion] " + summ

    # --- detailed_description：去 SPATIAL ANCHOR → 风格句 → 标签化 → 内联对白 ---
    dd = "\n".join(l for l in data["detailed_description"].split("\n")
                   if not l.strip().startswith("SPATIAL ANCHOR")).strip()
    # 官方时间戳格式：[Shot 1] 无时间戳；[Shot N] At MM:SS.mmm
    dd = re.sub(r"\[Shot 1 At [^\]]*\]", "[Shot 1]", dd)
    dd = re.sub(r"\[Shot (\d+) At ([\d:\.]+)\]", r"[Shot \1] At \2", dd)
    # 去 N3 误报陷阱：the classroom 含 the class 子串
    dd = dd.replace("the classroom", "the room")
    if STYLE:
        dd = STYLE + "\n" + dd

    for s in subjects:
        if not s["slot"]:
            continue
        cands = [s["name"]] + ALIASES.get(s["slot"], [])
        for cand in cands:
            if not cand or cand not in dd:
                continue
            # 纯标签替换（不加同位语，避免 "...'s shoulder" 这类语法破损）
            dd = re.sub(re.escape(cand), f"<Subject {s['slot']}>", dd)
            break
    if num in (1, 2):
        dd = dd.rstrip() + "\n" + MIST_LAW

    # 内联对白（官方：(Sx) 挂在主体标签后）——按 DLG_SHOT 插进所属镜，不再堆段尾
    dlg_by_shot = {}
    shot_of = DLG_SHOT.get(num, [])
    if DIALOGUE_MODE == "block":
        for idx, d in enumerate(diags):
            sid = SID_MAP.get(d["sid"], d["sid"])
            note = d["note"]
            for s in subjects:                       # 对白说明里的角色名也标签化
                if s["slot"] and s["name"] and s["name"] in note:
                    note = note.replace(s["name"], f"<Subject {s['slot']}>")
            lab = next((f"<Subject {s['slot']}>" for s in subjects
                        if s["slot"] and s["name"] == d["name"]), None)
            if lab:
                line = f"{lab} ({sid}) says, {note}: {d['dialog']}" if note else \
                       f"{lab} ({sid}) says: {d['dialog']}"
            elif sid == "S9":
                line = f"The broadcast voice ({sid}) says in an off-screen voiceover, lips remain closed: {d['dialog']}"
            else:
                line = f"{d['name']} ({sid}) says, {note}: {d['dialog']}" if note else \
                       f"{d['name']} ({sid}) says: {d['dialog']}"
            target = shot_of[idx] if idx < len(shot_of) else 1
            dlg_by_shot.setdefault(target, []).append(line)

        lines = dd.split("\n")
        shot_tail = {}
        cur = None
        for i, ln in enumerate(lines):
            m = re.match(r"\[Shot (\d+)\]", ln)
            if m:
                cur = int(m.group(1)); shot_tail[cur] = i
            elif cur is not None:
                shot_tail[cur] = i
        for shot_no in sorted(dlg_by_shot, reverse=True):
            pos = shot_tail.get(shot_no, len(lines) - 1) + 1
            lines[pos:pos] = dlg_by_shot[shot_no]
        dd = "\n".join(lines)
        dd = dd.rstrip() + "\n"
    else:
        # inline 模式：对白已在 dd 内，仅收尾不重注入
        dd = dd.rstrip() + "\n"

    # --- 四锚法注入（跨段一致性）---
    # ③ 接缝锚：段 2+ 的 [Shot 1] 补"首秒微动"，掩盖拼接点
    if num >= 2 and "micro-movement" not in dd.lower():
        dd = re.sub(r"(?m)^(\[Shot 1\].*)$",
                    lambda m: m.group(1).rstrip() + MICRO_TAIL, dd, count=1)
    # ④ 锁定句：每段提示词末尾自带一致性约束
    if "continuity lock" not in dd.lower():
        dd = dd.rstrip() + "\n" + LOCK_POS + "\n"

    # --- 槽位表 ---
    slot_rows = ["| 槽位 | 喂入图片 | prompt 标签 |", "|---|---|---|",
                 f"| 0 | {SLOT_ANCHOR_DESC} | `<Picture 1>` |"]
    for s in subjects:
        if not s["slot"]:
            continue
        img = SLOT_IMG.get(s["slot"])
        if USE_IMG4 and s["slot"] == 4:
            img = IMG4.get(s["name"], "钱磊.png / 郑遥.png（核对）")
        slot_rows.append(f"| {s['slot']} | {img} | `<Subject {s['slot']}>` |")
    slot_block = "\n".join(slot_rows)

    # --- 台词模块（后期配音） ---
    if DIALOGUE_MODE == "block":
        dub = []
        for d in diags:
            mm = re.match(r"<d>\[([^\]]+)\](.*?)</d>", d["dialog"], re.S)
            lang, dtext = (mm.group(1), mm.group(2).strip()) if mm else ("", d["dialog"])
            tone = d["note"] if d["note"] else "平读"
            kind = "独白" if ("monologue" in d["note"].lower() or "lips remain closed" in d["note"].lower()) else "台词"
            cn = NAME_CN.get(d["name"], d["name"])
            dub.append(f'[{kind}]（{cn}·{tone}）"{dtext}" @{cn}-音色（{tone}；speed≈0.95）')
        dub_block = "\n".join(dub) if dub else "（本段无对白；只有纸声与环境音）"
    else:
        dub = []
        for d in extract_inline_dialogues(dd):
            cn = SID_CN.get(d["sid"], d["sid"])
            dub.append(f'[台词]（{cn}）"{d["text"]}"')
        dub_block = "\n".join(dub) if dub else "（本段无对白；只有环境音）"

    # --- retention_analysis 来源 ---
    if RETENTION_SOURCE == "dict" and num in RET:
        ra_text = "\n".join(RET[num])
    else:
        ra_text = data["retention_analysis"].strip()

    prompt = "\n".join([
        "subject_definitions:", "\n".join(sd_lines), "",
        "summary:", summ, "",
        "retention_analysis:", ra_text, "",
        "detailed_description:", dd.rstrip(), "",
        "overall_soundscape:", data["overall_soundscape"], "",
        "non_diegetic_music:", "N/A",
    ])

    # --- 逐段单文件 ---
    neg_used = NEG_TEXT if num in TEXT_SEGMENTS else NEG
    decl = []
    if num in BEAT_RANGE:
        decl.append(f"# 八拍: {BEAT_RANGE[num]}")
    if DIALOGUE_MODE == "block" and shot_of:
        decl.append(f"# DLG_SHOT: {','.join(str(x) for x in shot_of)}")
    if num == 1:
        decl.append("# 开场钩子: 1")
    decl.append("# 连贯性: 1")   # 四锚法已注入（锁定句 + 首秒微动）；机检 C1–C4 转红灯
    if num in TEXT_SEGMENTS:
        decl.append("# 文字实验: 1")
    vmk = VIEWER_MUST_KNOW.get(num, "").strip()
    if vmk:
        decl.append(f"# 观众须知: {vmk}")   # P15：这一段观众必须知道什么
    seg_md = "\n".join([
        f"# {PROJECT_TITLE}EP01 · {num:02d}／{TOTAL_SEGS} ｜ {title}",
        f"# 时长 {SEG_SECONDS}s ｜ 时间码 {tc(num)}–{tc(num+1)} ｜ 9:16 ｜ Ref2VA（全参考）",
        f"# 人物参考图槽位（喂图前逐项核对；单段 ≤4 张，只投本段出现的人）",
        *decl,
        "", slot_block, "",
        "## prompt（官方六段式 · 全英文；仅 `<d>[Chinese]` 对白保留中文）", "", "```text",
        prompt,         "```", "",
        "## 台词/独白 · 后期配音", "", dub_block, "",
    ])
    open(os.path.join(OUT_SEG, f"SEG{num:02d}.md"), "w", encoding="utf-8").write(seg_md)
    built.append((num, title, slot_block, prompt, dub_block, decl))
    html_cards.append((num, title, prompt, neg_used))

# ---------------- 合订本 ----------------
parts = []
parts.append(f"# {MERGED_TITLE}")
parts.append("")
parts.append(f"> {MERGED_SPEC}")
parts.append("> 官方依据：MiniMax H3 Ref2VA 六段式（`subject_definitions` / `summary` / `retention_analysis` / `detailed_description` / `overall_soundscape` / `non_diegetic_music`），字段全英文，仅 `<d>[Chinese]…</d>` 对白保留中文")
parts.append("> 用法：每段**上方槽位表**照抄喂图 → 复制该段 ```text 里的六段式正文投喂 → 生成后再做下一段（末帧=下段首帧锚）")
parts.append(f"> 逐段机检过的单文件在 `H3_SEGS/SEG01..{TOTAL_SEGS:02d}.md`；本合订本供阅读/存档")
parts.append("")
parts.append("---")
parts.append("")
for num, title, slot_block, prompt, dub_block, decl in built:
    parts.append(f"## SEG{num:02d} · {title}")
    parts.append("")
    parts.append(f"**时长** {SEG_SECONDS}s ｜ **时间码** {tc(num)}–{tc(num+1)} ｜ **画幅** 9:16 ｜ **模式** Ref2VA")
    if decl:
        parts.append("")
        parts.append("```")
        parts.extend(decl)
        parts.append("```")
    parts.append("")
    parts.append("**人物参考图槽位（喂图前逐项核对）**")
    parts.append("")
    parts.append(slot_block)
    parts.append("")
    parts.append("**prompt（官方六段式）**")
    parts.append("")
    parts.append("```text")
    parts.append(prompt)
    parts.append("```")
    parts.append("")
    parts.append("**台词/独白 · 后期配音**")
    parts.append("")
    parts.append(dub_block)
    parts.append("")
    parts.append("---")
    parts.append("")

open(OUT_MERGED, "w", encoding="utf-8").write("\n".join(parts))

# ---------------- H3 提示词复制页（一键复制 · HTML）----------------
# H3 通道负向是死的（ConditioningZeroOut+cfg1.0），只复制 prompt（六段式正文）即可。点一下即复制到剪贴板；
# file:// 下 clipboard API 可能被禁，用 textarea + execCommand 兜底。
def _esc_html(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

_html_cards = []
for _n, _t, _p, _neg in html_cards:
    _html_cards.append(
        '<section class="seg">\n'
        f'  <h2>SEG{_n:02d} · {_esc_html(_t)}</h2>\n'
        '  <div class="block">\n'
        '    <div class="bar"><span>prompt（六段式 · 粘贴到 H3 prompt 框）</span>'
        f'<button onclick="copyEl(\'p{_n}\',this)">复制 prompt</button></div>\n'
        f'    <pre id="p{_n}">{_esc_html(_p)}</pre>\n'
        '  </div>\n'
        '</section>\n'
    )
_html = (
    '<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    '<title>H3 提示词复制页</title>\n<style>\n'
    'body{font-family:-apple-system,Segoe UI,Microsoft YaHei,sans-serif;background:#0f1115;'
    'color:#e6e6e6;margin:0;padding:24px;line-height:1.5}\n'
    'h1{font-size:20px;margin:0 0 4px}\n'
    '.hint{color:#9aa4b2;font-size:13px;margin:0 0 20px}\n'
    '.seg{border:1px solid #2a2f3a;background:#161a21;border-radius:10px;padding:14px 16px;margin-bottom:18px}\n'
    'h2{font-size:15px;margin:0 0 10px;color:#7fd1ff}\n'
    '.block{margin-bottom:12px}\n'
    '.bar{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}\n'
    '.bar span{font-size:12px;color:#9aa4b2}\n'
    'button{background:#2b6cff;color:#fff;border:0;border-radius:6px;padding:5px 12px;font-size:12px;cursor:pointer}\n'
    'button:hover{background:#1f5bef}\nbutton.ok{background:#27ae60}\n'
    'pre{background:#0b0e13;border:1px solid #232833;border-radius:6px;padding:10px;'
    'font-size:11px;white-space:pre-wrap;word-break:break-word;max-height:320px;overflow:auto;margin:0}\n'
    '</style>\n</head>\n<body>\n'
    '<h1>H3 提示词复制页</h1>\n'
    '<p class="hint">每段复制 prompt（六段式正文，粘贴到 H3 prompt 框）即可。'
    'H3 通道负向是死的（ConditioningZeroOut），无需 negative 框。点击即复制到剪贴板（file:// 下用 execCommand 兜底）。</p>\n'
    + "".join(_html_cards) +
    '<script>\n'
    'function copyEl(id,btn){var el=document.getElementById(id);if(el)copyText(el.textContent,btn);}\n'
    'function copyText(text,btn){if(navigator.clipboard&&window.isSecureContext){'
    'navigator.clipboard.writeText(text).then(function(){flash(btn);}).catch(function(){fb(text,btn);});}'
    'else{fb(text,btn);}}\n'
    'function fb(text,btn){var ta=document.createElement("textarea");'
    'ta.value=text;ta.style.position="fixed";ta.style.opacity="0";'
    'document.body.appendChild(ta);ta.focus();ta.select();'
    'try{document.execCommand("copy");flash(btn);}catch(e){alert("复制失败，请手动选择复制");}'
    'document.body.removeChild(ta);}\n'
    'function flash(btn){if(!btn)return;var o=btn.textContent;'
    'btn.textContent="✓ 已复制";btn.classList.add("ok");'
    'setTimeout(function(){btn.textContent=o;btn.classList.remove("ok");},1200);}\n'
    '</script>\n</body>\n</html>\n'
)
open(os.path.join(OUT_SEG, "复制.html"), "w", encoding="utf-8").write(_html)

print(f"逐段文件 {len(built)} 个 -> {OUT_SEG}")
print(f"合订本 -> {OUT_MERGED}")
print(f"复制页 -> {os.path.join(OUT_SEG, '复制.html')}")
