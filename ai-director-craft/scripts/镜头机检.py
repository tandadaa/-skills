#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分镜镜头机检 —— 按《镜头语言.md》规则核查

检查项：
  L1  三件套齐全（机位 / 焦段 / 景别 + 运镜）
  L2  每段运镜 ≤3 次
  L3  禁用手法（过肩 / 顶拍 / Zoom / 甩镜）
  L4  环绕幅度 ≤120°
  L5  无连续三个同景别
  L6  有大特写手部风险（全景+手 / 手部特写）
  L7  运镜无叙事动机标注（有「意图」或「角度意图」说明）
  L8a 负向描述扫描（不要/避免/禁止… + 防乱码索要笔画词）
  L8b 轴线 / 方向软检（出画→入画方向一致性、对话视线方向）

解析兼容三种分镜格式：
  格式 A：  ### SEG01-03 … **机位**：… **运镜**：…
  格式 B（脚本模式）：  ## SEG01 … 【镜1】00:00–00:02.5 · 大特写 · CAM1 静镜 ★
  格式 C（速查表模式）：| 镜 | 机位 | 焦段 | 景别 | 运镜 | 运镜意图 |
  CAM 机位锁（CAM1–CAM4）视为已定机位/焦段，不误判缺项。

L8 为 🟡推导补充（来自通用分镜 Skill，未实测），仅出黄灯提示，不阻断。
"""

import re
import os
import sys

BANNED = [
    # 2026-10-14 修：OTS 从 BANNED 移出 —— 它与 L9（言情片必须有 OTS）直接冲突，
    # 造成言情项目死锁（写 OTS→L3 红，不写→L9 黄）。改由下方 L3b 按项目类型条件判定。
    (r"顶\s*拍|鸟\s*瞰|90\s*度俯", "顶拍（结构畸变）"),
    (r"[Zz]oom|推拉镜头|变\s*焦", "Zoom（AI 实现为整帧拉伸，一眼假）→ 改用 Push in"),
    (r"甩\s*镜|whip\s*pan", "甩镜（中间帧全糊）→ 改用硬切"),
]

# L8a 负向描述：强禁止动词 + 防乱码索要笔画词。
# 注：刻意不含 bare「无/没有」，避免把分镜叙事里的"无人抬头""没有抬头"误判。
NEG_CN = r"不要|避免|禁止|切勿|切忌|杜绝|无需|不许|不得|不能有|避免有"
NEG_EN = r"unreadable|characters|handwriting|legible writing|\bavoid\b|\bwithout\b|\bfree of\b|\babsent\b|\blacks\b|\bno longer\b"

SHOT_SIZES = ["大远景", "远景", "全景", "中景", "中近景", "近景", "特写", "大特写"]
# 2026-11-07 修：中文表按长度降序匹配。原表把「特写」排在「大特写」前、
# 「中景」排在「中近景」前，`"特写" in "大特写"` 为真 → 「大特写」永远被认成「特写」，
# 「中近景」被认成「中景」。L6 手部大特写检查因此永不触发（假绿）。
SHOT_SIZES_CN_ORDERED = sorted(SHOT_SIZES, key=len, reverse=True)

# 英文景别（H3 六段式正文是英文）。顺序敏感：长词必须在前，
# 否则 "extreme close-up" 会被 "close-up" 抢先、报成「特写」。
SHOT_SIZES_EN = [
    ("extreme close-up", "大特写"), ("extreme close up", "大特写"),
    ("macro close-up", "大特写"), ("macro close up", "大特写"), ("macro shot", "大特写"),
    ("extreme macro", "大特写"), ("super macro", "大特写"),
    ("medium close-up", "中近景"), ("medium close up", "中近景"),
    ("extreme wide shot", "大远景"), ("extreme wide", "大远景"), ("establishing shot", "大远景"),
    ("wide shot", "远景"), ("long shot", "远景"),
    ("full shot", "全景"), ("full body shot", "全景"), ("three-shot", "全景"),
    # 镜头型号（two-shot / OTS 等）：写的是"几个人在画内"，景别仍由焦段隐含。
    # 不收录会被判成「三件套缺景别」（实测《墨未干》SEG03/04 的 50mm medium two-shot 全中）。
    ("medium two-shot", "中景"), ("medium two shot", "中景"),
    ("two-shot", "中景"), ("two shot", "中景"),
    ("over-the-shoulder", "中近景"), ("over the shoulder", "中近景"),
    ("reaction shot", "近景"), ("insert shot", "特写"),
    ("medium shot", "中景"), ("mid shot", "中景"), ("mid-shot", "中景"),
    ("close-up", "特写"), ("close up", "特写"),
]
MOVING = ["推近", "推", "拉", "摇", "移", "环绕", "跟随", "下降", "上移", "手持", "升降"]
# 英文运镜（同上：H3 正文英文）。只收"机器在动"的词，不含 static/locked——
# 静止镜写 static 不算运镜，混进来会把 L2 次数算高。
#
# 2026-11-11 修实测误报（E01 v8 快切稿）：原表按裸子串匹配，把「人物/物件动作」
# 当成镜头运动，L2 假红。真实例：
#   her gaze ... rises to the door / One thread of dark blood rises at her throat /
#   the wrist tendon rises / Lu Zhao rises and halts / her eyes keep tracking it
# 按 镜头语言.md §67「镜头自己乱动，像呼吸不像运动」的原意，这些都不该计入。
# 修法只收紧「什么算运镜」的解析，不改 L2 的 ≤3 阈值、不改任何稿子内容。
# ⚠️ 中文 MOVING 表仍是子串匹配（"推开/推门" 有同类隐患），本轮稿为英文 H3，
#    未动中文表以免影响其他项目；挂账待中文稿实测再修。
MOVING_EN_CLEAN = [
    "push-in", "push in", "pushes in", "pull-back", "pull back", "pulls back",
    "dolly", "truck", "whip pan", "handheld", "crane", "cranes", "zoom",
    "pan", "pans", "tilt", "tilts", "orbit", "orbits",
]
MOVING_EN_AMBIG = ["tracking", "tracks", "rises", "descends", "sweeps", "follows", "arc"]
# 歧义词只有落在「明确镜头主语」或「明确运镜句引导」的同一分句里才算机器在动。
# 不收裸 shot：实测 "lands over the shot" 是声音落在画面上，不是镜头在动。
CAM_MOVE_SUBJ = re.compile(
    r"\b(?:camera|camera rig|lens|the view|the image|tracking shot|"
    r"a (?:quick|short|small|slow|snap|sudden|hard|gentle) "
    r"(?:arc|tilt|pan|truck|push|pull|rise|sweep|tracking))\b", re.I)
# 兼容旧调用方（若有脚本直接引用 MOVING_EN）
MOVING_EN = MOVING_EN_CLEAN + MOVING_EN_AMBIG


def parse_format_a(text):
    shots = []
    for m in re.finditer(
        r"### (SEG\d\d)-(\d\d).*?\*\*机位\*\*：([^\n]+)\n(.*?)(?=\n### |\n---|\Z)",
        text, re.S):
        seg, num, cam, body = m.group(1), m.group(2), m.group(3), m.group(4)
        yun = re.search(r"\*\*运镜\*\*：([^\n]+)", body)
        yun = yun.group(1) if yun else ""
        motive = bool(re.search(r"\*\*(?:角度)?意图\*\*|\*\*表演要点\*\*", body))
        shots.append({
            "id": f"{seg}-{num}", "seg": seg, "cam": cam,
            "yun": yun, "body": body, "motive": motive,
        })
    return shots


def parse_format_b(text):
    """脚本模式：## SEGxx 段头 + 【镜N】行。机位=CAMx 锁位。"""
    shots = []
    hdr = [(m.start(), m.group(1)) for m in re.finditer(r"^##\s*SEG(\d+)", text, re.M)]
    if not hdr:
        return shots
    for m in re.finditer(r"【镜(\d+)】([^\n]*)", text):
        pos = m.start()
        seg = next((s for p, s in reversed(hdr) if p < pos), None)
        if seg is None:
            continue
        line = m.group(2)
        cam_match = re.search(r"(CAM[\w]*)", line)
        cam_token = cam_match.group(1) if cam_match else ""
        yun_match = re.search(r"CAM[\w]*\s*([^·\n★]+)", line)
        yun = (yun_match.group(1).strip() if yun_match else "").rstrip("★").strip()
        motive = bool(re.search(r"意图|要点|动机", line))
        shots.append({
            "id": f"SEG{seg}-{m.group(1)}", "seg": f"SEG{seg}",
            "cam": line, "yun": yun, "body": line, "motive": motive,
        })
    return shots


def parse_format_c(text):
    """格式 C（速查表模式）：markdown 表格，表头含「机位」+「景别」。

    例：
      | 镜 | 机位 | 焦段 | 景别 | 运镜 | 运镜意图 |
      |---|---|---|---|---|---|
      | 1 | 平视 | 24mm 广角 | 中景 | 缓慢推近 | 逼近他的脸，把观众锁进主观 |
    """
    shots = []
    lines = text.splitlines()
    # 就近段号：取表格之前最近一个含 SEG\d+ 的标题，否则记为 TBL
    seg_pos = [(i, m.group(1))
               for i, l in enumerate(lines)
               for m in [re.search(r"SEG\s*(\d+)", l)] if m]

    def is_sep(s):
        return (s.lstrip().startswith("|")
                and set(s.replace("|", "").replace("-", "").replace(":", "").strip()) == set())

    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not (any("机位" in c for c in cells) and any("景别" in c for c in cells)):
            continue
        if i + 1 >= len(lines) or not is_sep(lines[i + 1]):
            continue

        def col(*names):
            for n in names:
                for k, c in enumerate(cells):
                    if c == n:
                        return k
            return None

        k_id, k_cam = col("镜", "镜号", "镜头"), col("机位")
        k_fl, k_size = col("焦段", "焦距", "镜头焦距"), col("景别")
        k_yun, k_mot = col("运镜"), col("运镜意图", "意图", "角度意图")

        seg = "TBL"
        for p, sid in seg_pos:
            if p < i:
                seg = f"SEG{sid}"

        for row in lines[i + 2:]:
            if not row.lstrip().startswith("|"):
                break
            rc = [c.strip() for c in row.strip().strip("|").split("|")]
            if len(rc) < len(cells):
                continue
            sid = rc[k_id] if k_id is not None and k_id < len(rc) else str(len(shots) + 1)
            cam = " ".join(rc[k] for k in (k_cam, k_fl, k_size)
                           if k is not None and k < len(rc))
            yun = rc[k_yun] if k_yun is not None and k_yun < len(rc) else ""
            mot = rc[k_mot] if k_mot is not None and k_mot < len(rc) else ""
            shots.append({
                "id": f"{seg}-{sid}", "seg": seg, "cam": cam, "yun": yun,
                "body": row, "motive": bool(re.search(r"意图|动机|为了|锁进|逼", mot)),
            })
        # 2026-10-14 修 BUG：原为 break「只取第一张符合的速查表」——
        # 多段合排稿（格式 C）只会检查第一段，后续段静默漏检（假绿）。
        # 改为全部解析；数据行不会命中「机位+景别」表头条件，不会误判。
    return shots


# H3 六段式字段头：用于把一个 [Shot N] 块截到下一个字段为止
_H3_FIELDS = (r"subject_definitions|summary|retention_analysis|detailed_description"
              r"|overall_soundscape|non_diegetic_music")


def parse_format_d(text):
    """格式 D（H3 六段式英文投喂稿）：[Shot N] 英文镜头描述。

    为什么必须加这个格式（2026-11-07 实测）：H3 官方规范要求正文英文，镜头写成
        [Shot 1] ... A 100mm macro close-up from a 45-degree high angle begins from <Picture 1>: ...
    旧版三种格式全部吃中文标记（[镜头N] / 【镜N】 / 中文表头），对英文稿一律解析 0 镜
    → L0 固定报红。《墨未干》EP01 八个真实 SEG 全红，而同一次 check_h3 报 0 红 1 黄。
    即：这是解析器缺语种分支，不是稿子有问题。跳过（SKIP）只能止住假红，等于放弃
    对英文稿的镜头语言核查；补上解析才能真正查 L1~L7。
    """
    shots = []
    dd_pos = [m.start() for m in re.finditer(r"detailed_description\s*:", text)]
    # 只认「行首 [Shot N]」= 镜头定义。正文里的 `<Subject 1> (appears in [Shot 1], [Shot 3])`
    # 是引用，不锚行首会重复计入（实测 SEG01 3 镜被算成 11 镜）。
    markers = list(re.finditer(r"^[ \t]*\[Shot\s*(\d+)\]", text, re.M))
    for i, m in enumerate(markers):
        # 块范围：本 [Shot N] 之后 → 下一个 [Shot] 或下一个 H3 字段头
        end = len(text)
        if i + 1 < len(markers):
            end = markers[i + 1].start()
        fld = re.search(r"^\s*(?:%s)\s*:" % _H3_FIELDS, text[m.end():end], re.M)
        if fld:
            end = m.end() + fld.start()
        block = text[m.end():end].strip()
        if not block:
            continue
        seg = sum(1 for p in dd_pos if p < m.start()) or 1
        # cam 字段：块内第一行同时带景别或焦段或机位角度的行（英文稿常把环境描述
        # 写在 [Shot N] 同一行的前半段，真正的镜头规格在下一行）。
        cam_line = ""
        for line in block.splitlines():
            if shot_size(line) or re.search(r"\d+\s*mm|angle|eye level|overhead", line, re.I):
                cam_line = line.strip()
                break
        if not cam_line:
            cam_line = block.splitlines()[0]
        shots.append({
            "id": f"S{seg}-{m.group(1)}", "seg": f"S{seg}",
            "cam": cam_line, "yun": block, "body": block,
            "motive": bool(re.search(
                r"motive|intent|in order to|so that|to reveal|to show|to make the", block, re.I)),
        })
    return shots


def parse(text):
    shots = parse_format_a(text)
    if not shots:
        shots = parse_format_b(text)
    if not shots:
        shots = parse_format_c(text)
    if not shots:
        shots = parse_format_d(text)
    return shots


def shot_size(cam):
    for s in SHOT_SIZES_CN_ORDERED:
        if s in cam:
            return s
    low = cam.lower()
    for pat, tag in SHOT_SIZES_EN:
        if pat in low:
            return tag
    return None


def is_moving(yun):
    if not yun:
        return False
    head = yun.split("（")[0]
    if any(k in head for k in MOVING):
        return True
    low = head.lower()
    # 无歧义词改词边界匹配：原裸子串会把 pan 命中 expand / arc 命中 search。
    for k in MOVING_EN_CLEAN:
        if re.search(r"\b" + re.escape(k) + r"\b", low):
            return True
    # 歧义词逐分句判：同分句里必须有明确镜头主语 / 运镜句引导才算机器在动。
    # 分句用 . ; 切开，避免 "Camera at chest height." 的 camera 串到后面的 gaze rises。
    for clause in re.split(r"[.;]", low):
        if any(re.search(r"\b" + re.escape(k) + r"\b", clause)
               for k in MOVING_EN_AMBIG) and CAM_MOVE_SUBJ.search(clause):
            return True
    return False


# ---------------------------------------------------------------- 自检样本
# 合规标杆稿（0 红）。改判据前先跑 --selftest，别让自检变成"写死的过期断言"。
_ST_GOOD = """detailed_description:
[Shot 1] (0.0-5.0s) A medium close-up from a low angle, 40mm lens, the camera static. She looks frame left, her eyes level, one hand gripping the porcelain cup.
[Shot 2] (5.0-10.0s) A wide shot from a high angle, 24mm lens, the camera holds still. He looks frame right, his shoulders square. She looks frame left at the height of his chin.

overall_soundscape: room tone.
"""


def _selftest():
    """自检：合规稿必绿 + L0/L1/L2/L3/L6 逐条命中。

    2026-11-12 新增。L0 是 fail-closed 守卫（解析不到镜头必须报红，
    不许把「看不懂」当「没问题」），所以它必须有自己的负向用例。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="cam_st_")
    ok = fail = 0
    n = [0]

    def run(text=None, path=None):
        if path is None:
            n[0] += 1
            path = os.path.join(tmp, "c%02d.md" % n[0])
            open(path, "w", encoding="utf-8").write(text)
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
        case("A 合规分镜稿 → 0 红", _ST_GOOD, 0)

        case("B 缺机位/焦段/景别 → L1",
             "detailed_description:\n[Shot 1] (0.0-5.0s) She holds a cup and turns away.\n",
             1, ("L1",))

        # C 注意口径：L2 数的是「段内有几个**镜头**在运镜」，不是「一个镜头里塞了几个运镜」。
        #   单镜写「推+摇+移+跟」当前**不报红**（已知盲区，见 2026-11-12 审计记录）。
        #   本条用例按既有口径造 4 个动镜，测的是 L2 的红出口本体。
        case("C 一段 4 个动镜 → L2",
             "detailed_description:\n"
             "[Shot 1] (0.0-2.0s) A medium shot from a low angle, 40mm lens. The camera does a slow push in in order to close the gap.\n"
             "[Shot 2] (2.0-4.0s) A medium shot from a low angle, 40mm lens. The camera does a dolly left in order to follow her.\n"
             "[Shot 3] (4.0-6.0s) A medium shot from a low angle, 40mm lens. The camera does a pan right in order to catch him.\n"
             "[Shot 4] (6.0-8.0s) A medium shot from a low angle, 40mm lens. The camera does a truck back in order to show the room.\n",
             1, ("L2",))

        case("D 写 zoom → L3（禁用手法）",
             "detailed_description:\n[Shot 1] (0.0-5.0s) A medium shot from a low angle, 40mm lens, "
             "a slow zoom in order to reveal her hand.\n",
             1, ("L3",))

        case("E 大特写 + 手 → L6（指节必崩）",
             "detailed_description:\n[Shot 1] (0.0-2.0s) An extreme close-up from a high angle, "
             "100mm macro lens, the camera static. Her fingers tighten on the cup, the knuckles pale.\n",
             1, ("L6",))

        # F fail-closed：解析不到任何分镜 → 必须 L0 红，不能静默算合格
        case("F 无分镜标记 → L0（fail-closed）",
             "这只是一段没有分镜标记的文字，没有任何机位、焦段、景别。\n",
             1, ("L0",))

        # G 用法错误 → rc=2，不能当 PASS
        rc, out = run(path=os.path.join(tmp, "nope.md"))
        if rc == 2 and "不存在" in out:
            ok += 1
            print("  PASS  G 文件不存在 → rc=2")
        else:
            fail += 1
            print("  FAIL  G 文件不存在  rc=%s" % rc)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    path = sys.argv[1]
    if not os.path.exists(path):
        print("❌ 文件不存在：%s" % path)
        print("   用法：python %s <文件>")
        return 2
    text = open(path, encoding="utf-8").read()
    shots = parse(text)
    issues = []

    print(f"== 镜头机检: {path} ==")
    print(f"解析镜头数: {len(shots)}")
    print("-" * 62)

    # L0 空解析守卫（2026-11-06 补）：解析到 0 镜时旧版直接往下走、最后报 RED=0，
    # 等于"看不懂的稿子一律算合格"。这不是判据宽松，是 fail-open —— 与 §134 自证陷阱同族。
    # 本脚本的分镜标记是中文（[镜头N]/景别），英文 H3 稿一律解析不到，必须响亮地拒判。
    if len(shots) == 0:
        print("🔴 L0  解析镜头数 0 —— 本稿没有可识别的分镜标记。")
        print("     认四种：A `### SEGxx-nn **机位**：` / B `【镜N】` / C markdown 镜表 /")
        print("     D `[Shot N]`（H3 六段式英文稿）。若你的稿子是四者之外的自造格式，")
        print("     先补解析器再用本脚本当交付证据；不要拿'解析不到'当'镜头没问题'。")
        print("-" * 62)
        print("红灯 1 · 黄灯 0")
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1

    # L1 三件套
    for s in shots:
        miss = []
        if not re.search(r"(俯视|仰拍|平视|仰角|俯拍|低角度|高角度|斜|荷兰)", s["cam"]) and \
           not re.search(r"high[- ]angle|low[- ]angle|eye[- ]level|overhead|top[- ]down"
                         r"|dutch|bird'?s[- ]eye|worm'?s[- ]eye|oblique|from above|from below",
                         s["cam"], re.I):
            # CAM 机位锁视为已定机位
            if not re.search(r"CAM", s["cam"]):
                miss.append("机位高度")
        if not re.search(r"\d+\s*mm|广角|标准|长焦", s["cam"]) and \
           not re.search(r"wide[- ]angle|telephoto|macro lens|normal lens|\d+\s*mm", s["cam"], re.I):
            # CAM 锁位隐含固定焦段，不重复罚
            if not re.search(r"CAM", s["cam"]):
                miss.append("焦段")
        if shot_size(s["cam"]) is None:
            miss.append("景别")
        if not s["yun"]:
            miss.append("运镜")
        if miss:
            issues.append(("L1", "🔴", f"{s['id']}: 三件套缺 {', '.join(miss)}"))

    # L2 每段运镜次数
    for seg in sorted({s["seg"] for s in shots}):
        n = sum(1 for s in shots if s["seg"] == seg and is_moving(s["yun"]))
        if n > 3:
            issues.append(("L2", "🔴", f"{seg}: 运镜 {n} 次，超过上限 3"))
        else:
            print(f"  {seg} 运镜次数: {n} / 3  ✅")

    # L3 禁用手法
    for s in shots:
        blob = s["cam"] + s["yun"] + s["body"]
        for pat, desc in BANNED:
            if re.search(pat, blob):
                issues.append(("L3", "🔴", f"{s['id']}: 命中禁用手法 —— {desc}"))

    # L4 环绕幅度
    for s in shots:
        m = re.search(r"环绕[^\d]{0,6}(\d+)\s*度", s["cam"] + s["yun"] + s["body"])
        if m and int(m.group(1)) > 120:
            issues.append(("L4", "🔴",
                           f"{s['id']}: 环绕 {m.group(1)}° > 120°，转过头人脸变形"))

    # L5 连续三个同景别（段内判定，跨段不误报）
    seg_shots = {}
    for s in shots:
        seg_shots.setdefault(s["seg"], []).append(s)
    for seg, sl in seg_shots.items():
        for i in range(len(sl) - 2):
            a, b, c = sl[i], sl[i + 1], sl[i + 2]
            sa, sb, sc = shot_size(a["cam"]), shot_size(b["cam"]), shot_size(c["cam"])
            if sa and sa == sb == sc:
                issues.append(("L5", "🟡",
                               f"{a['id']}~{c['id']}: 连续三个「{sa}」，缺层次"))

    # L6 手部风险
    # 2026-11-07：判据从「blob 里出现『大特写』三个字」改为「本镜景别真的是大特写」，
    # 并用 shot_size() 统一中英；英文稿 blob 里不会有中文「大特写」，旧版对英文稿永不触发。
    for s in shots:
        blob = s["cam"] + s["body"]
        sz = shot_size(s["cam"])
        has_hand = re.search(r"手|指|掌|\bhands?\b|\bfingers?\b|\bfingertips?\b|\bthumb\b"
                             r"|\bknuckles?\b|\bpalm\b", blob, re.I)
        if sz == "大特写" and has_hand:
            issues.append(("L6", "🔴", f"{s['id']}: 手部大特写，指节必崩"))
        if sz == "全景" and re.search(r"手|指|握|\bhands?\b|\bfingers?\b|\bgrip", blob, re.I):
            issues.append(("L6", "🟡", f"{s['id']}: 全景含手部，有崩手风险"))

    # L7 运镜动机
    for s in shots:
        if is_moving(s["yun"]) and not s["motive"]:
            issues.append(("L7", "🟡", f"{s['id']}: 有运镜但未写「意图/角度意图」"))

    # ---- L8a 负向描述扫描（全文件逐行，🟡推导）----
    for i, line in enumerate(text.splitlines(), 1):
        if '"' in line:  # 跳过台词/引文行，避免把角色台词当提示词负向指令
            continue
        for pat, tag in ((NEG_CN, "负向指令词（不要/避免/禁止…）"),
                         (NEG_EN, "索要笔画/无描述（防乱码铁律相关）")):
            for mm in re.finditer(pat, line, re.I):
                issues.append(("L8a", "🟡",
                               f"L{i}: 命中负向描述「{mm.group(0)}」—— {tag}（请确认是否属提示词指令，而非台词/叙事）"))

    # ---- L8b 轴线 / 方向软检（🟡推导）----
    prev_exit = None
    any_dir = False
    for s in shots:
        blob = s["cam"] + s["body"]
        em = re.search(r"(左|右)出画", blob)
        im = re.search(r"(左|右)入画", blob)
        if em:
            prev_exit = em.group(1)
        elif im and prev_exit:
            enter = im.group(1)
            expected = "右" if prev_exit == "左" else "左"
            if enter != expected:
                issues.append(("L8b", "🟡",
                               f"{s['id']}: 越轴风险——上镜从{prev_exit}出画，本镜从{enter}入画（应{expected}）"))
            prev_exit = None
        if re.search(r"对话|对峙|交流|质问|对质", blob) and \
           not re.search(r"看[左右]|[左右]看|目光[向左右]+|视线[向左右]+", blob):
            issues.append(("L8b", "🟡", f"{s['id']}: 对话/对峙场景未标视线方向（看左/看右），越轴无法核验"))
        if re.search(r"(左|右)(出画|入画)|看[左右]|[左右]看|目光[向左右]+|视线[向左右]+", blob):
            any_dir = True
    if shots and not any_dir:
        issues.append(("L8b", "🟡",
                       "全片未标注 出画/入画/看左/看右，越轴无法机检（建议每镜标注运动/视线方向）"))

    # ---- L9~L11 言情专项（仅在识别为言情项目时启用；恐怖/悬疑片不受影响）----
    romance_hits = re.findall(r"过肩|对视|凝视|心动|暧昧|告白|牵手|拥抱|深情|含情|脸红", text)
    is_romance = bool(re.search(r"#\s*类型[:：]\s*言情", text)) or len(romance_hits) >= 3

    # L3b OTS 条件判定（2026-10-14 修）：OTS 已从 BANNED 移出，改按项目类型判定。
    # 非言情 = 禁用（前景肩畸变 / 后景双脸）；言情 = 核心机位，放行（由下方 L9 管归属）。
    if not is_romance:
        for s in shots:
            if re.search(r"过\s*肩|\bO\.?T\.?S\.?\b|over[\s-]the[\s-]shoulder",
                         s["cam"] + s["yun"] + s["body"], re.I):
                issues.append(("L3", "🔴",
                               f"{s['id']}: 命中禁用手法 —— 过肩 OTS（非言情项目；言情项目此条放行）"))

    if is_romance:
        # L9 过肩镜（OTS）与"归属翻不翻"
        # 2026-10-14 修：原按文本命中数 len(ots) 判断，同一镜头写"过肩 OTS"会被算 2 次 →
        # 单镜误报"归属没翻"。改为按 OTS 镜头数判断。
        ots_shots = [s for s in shots
                     if re.search(r"过\s*肩|\bO\.?T\.?S\.?\b|over[\s-]the[\s-]shoulder",
                                  s["cam"] + s["yun"] + s["body"], re.I)]
        if not ots_shots:
            issues.append(("L9", "🟡",
                           "言情片里没有过肩镜（OTS）—— OTS 是言情核心机位：谁的肩在前景，观众就站谁那边"))
        elif len(ots_shots) >= 2:
            owners = set()
            for s in ots_shots:
                m = re.search(r"过\s*肩[（(]?([^）)｜|，,、\n]{1,8})", s["cam"] + s["body"])
                if m and m.group(1).strip():
                    owners.add(m.group(1).strip())
                for m2 in re.finditer(r"over\s+([A-Z][A-Za-z]+)'?s?\s+shoulder",
                                      s["cam"] + s["body"]):
                    owners.add(m2.group(1))
            if len(owners) <= 1:
                issues.append(("L9", "🟡",
                               f"OTS 归属没翻（{len(ots_shots)} 个 OTS 镜头同侧："
                               f"{sorted(owners) if owners else '未标注'}）——"
                               "一场戏里 OTS 归属应翻一次，翻的那一下就是心动转移点"))
        # L10 双人镜的高度差
        two = re.findall(r"双人|两人|two[-\s]shot|并肩|面对面", text, re.I)
        if two and not re.search(r"坐|站|台阶|高低|一级|俯视|仰视|一个.{0,4}一个", text):
            issues.append(("L10", "🟡",
                           f"双人镜 {len(two)} 处但全片没标高度差 —— 同高 = 平 = 无戏；"
                           "应标「一坐一站 / 一级台阶差」"))
        # L11 广角误用
        for i, line in enumerate(text.splitlines(), 1):
            if re.search(r"广角|24\s?mm|28\s?mm|wide[-\s]angle", line, re.I) and \
               not re.search(r"疏离|隔阂|翻脸|荒唐|群像|环境|全景", line):
                issues.append(("L11", "🟡",
                               f"L{i}: 言情镜头用了广角 —— 长焦压缩空间才让两人看起来更近、世界只剩他们；"
                               "广角会拉开距离并变形脸（除非刻意表现疏离/隔阂）"))

    print("-" * 62)
    if not issues:
        print("✅ 全部通过")
    for code, lv, msg in issues:
        print(f"{lv} {code}  {msg}")
    red = sum(1 for _, l, _ in issues if l == "🔴")
    yellow = len(issues) - red
    print("-" * 62)
    print(f"红灯 {red} · 黄灯 {yellow}")
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (red, yellow))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
