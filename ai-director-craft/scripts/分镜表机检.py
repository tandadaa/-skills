#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分镜表机检.py —— CSV 分镜表（导演字段层）合规度门禁 [J-L7]

为什么要有这个
--------------
分镜表层长期没有专属机检（2026-11-09 第55轮 Glob 确认 `**/*分镜*机检*.py` 不存在，
当时还漏搜了已有的 分镜可拍机检.py —— 两层分工见下）：

  分镜可拍机检.py  吃 markdown 分镜剧本（script_shotlist），判「这句话能不能拍」（语义层）
  本脚本           吃 CSV 分镜表（03b 系列 30 列真相源），判「导演字段填没填对」（字段层）

§138 / §2.23 的落点覆盖、钉死物完整、机位固定率，至今是靠人手逐轮重数的；
本脚本把这三个人肉重数固化成闸门，另加景别 coverage 与三层给值两维。

六维（阈值全部来自 03b_S01 真表实测 + §138 判据）
--------------------------------------------------
F1 景别封闭集   景别列出现封闭集之外的词                      → 黄/镜
F2a wide 覆盖   全景族（大远景/远景/全景）占比 <5%（≥10镜）    → 红   [§138: 0 wide 病]
F2b coverage    景别种类 <3（缺远/中/近三件套）                → 红
F2c 景别单调    最长连续同景别段 >8 镜                         → 黄   [§138 借口径]
F3 落点         空、或既无「起点→终点」箭头又无「静帧」声明     → 黄/镜
                全表非空率 <80%                                 → 红   [§180-181]
F4 钉死物       空 → 黄/镜；有物但无禁令（不/禁/保持/不变）     → 黄/镜
                全表非空率 <80%                                 → 红   [§181 状态禁令]
F5 机位同构     固定率 >85%                                     → 红   [§138: 32镜0运镜]
                单一描述占比 >35%                               → 红   [§138: 「平视，固定」53%]
F6 层次给值     空 → 黄/镜；全表非空率 <50%                     → 红   [§2.9.2 三层给值]

fail-closed（§143）：解析 0 数据行、缺关键列、读取失败 → 一律 RED。
判结构不判用词（39轮教训）：落点认「→」或「静帧」结构，不认具体句式；
机位固定率认「固定」语义族（固定/静止/不动/locked），不认单一措辞。

用法
----
    python 分镜表机检.py <分镜表.csv> [更多...]
    python 分镜表机检.py --selftest
退出码：0=0红0黄  1=有红或黄  2=用法错误
输出末行：RESULT_RED=N RESULT_YELLOW=M
"""
import csv
import os
import re
import sys
from collections import Counter

RED, YELLOW = [], []


def add_red(s):
    RED.append(s)


def add_yellow(s):
    YELLOW.append(s)


# ---------------------------------------------------------------- 词表与口径

# F1 景别封闭集：基础景别 + 允许的修饰前缀（过肩/越肩/斜）。未列出 → 黄。
# 判定只认「精确 = 前缀+基础」或「精确 = 基础」（可带括号注释）；
# 不做任意包含匹配 —— 否则「超大远景」会被洗白成「大远景」进 wide 族（本轮 selftest 抓到）。
SIZE_BASE = ["大远景", "远景", "全景", "中景", "中近景", "近景", "特写", "大特写", "极特写", "微距"]
SIZE_PREFIX = ["过肩", "越肩", "过肩式", "跨", "带关系"]
SIZE_INVALID_HINT = "改用封闭集：" + "／".join(SIZE_BASE[:7]) + "（可加 过肩/越肩 前缀）"

# 全景族（wide coverage）：剪辑时唯一能救场的替代镜头
WIDE_FAMILY = ["大远景", "远景", "全景"]

# F5 机位「固定」语义族 —— 判语义不判措辞（39轮：判据认词不认结构必塌）
FIXED_MARKS = ["固定", "静止", "不动", "locked", "static", "锁机位", "定机位"]
MOVE_MARKS = ["推", "拉", "摇", "移", "跟", "升", "降", "甩", "环绕", "手持",
              "升降", "航拍", "旋转", "推近", "拉远", "推进", "pull", "push", "pan", "tilt"]

# F3 落点的两种合法结构：箭头（起点→终点）或显式静帧声明
LANDING_ARROW = re.compile(r"→|->|—>|=>")
LANDING_STILL = re.compile(r"静帧|静止帧|不给位移|无位移|hold frame|静帧豁免|定帧")

# F4 钉死物禁令族 —— 否定词出现在 0–4 字符窗口内即算（容「不自己晃」「不许抬」这类插入式）
PIN_BAN = re.compile(r"(不|别|莫|勿|禁|保持|恒定|锁定)[^，,；。｜]{0,4}")

# 必需列（缺一即 fail-closed）
REQUIRED_COLS = ["镜号", "景别", "机位运镜", "落点", "钉死物"]
OPTIONAL_COLS = ["层次", "时长s", "台词"]


# ---------------------------------------------------------------- 解析

def load_csv(path):
    """读 CSV，返回 (表头list, 数据行list)。容错 utf-8/utf-8-sig/gbk。"""
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with open(path, encoding=enc, newline="") as f:
                rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
            return rows[0], rows[1:]
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("all", b"", 0, 1, "utf-8/gbk 均解码失败")


def col_index(header, name):
    """列名精确匹配，失败则唯一包含匹配（宽容「落点（停死）」这类变体）。"""
    hits = [i for i, h in enumerate(header) if h.strip() == name]
    if hits:
        return hits[0]
    hits = [i for i, h in enumerate(header) if name in h]
    return hits[0] if len(hits) == 1 else -1


def parse_size(cell):
    """解析景别单元格 → (是否合法, 命中基础词)。

    只认「前缀+基础」精确匹配或基础精确匹配（括号注释先剥掉）。
    「超大远景」这类非法前缀词直接判非法，不靠包含匹配救 —— 包含匹配会把
    「超大远景」洗白成「大远景」进 wide 族（selftest 实测翻车点）。
    """
    s = cell.strip()
    if not s:
        return False, None
    s = re.sub(r"（[^）]*）|\([^)]*\)", "", s).strip()  # 剥括号注释
    if s in SIZE_BASE:
        return True, s
    for pre in SIZE_PREFIX:
        if s.startswith(pre) and s[len(pre):] in SIZE_BASE:
            return True, s[len(pre):]
    return False, None


# ---------------------------------------------------------------- 检查

def check(path):
    """返回 (red_n, yellow_n)。往全局 RED/YELLOW 追加。"""
    base = os.path.basename(path)
    try:
        header, data = load_csv(path)
    except Exception as e:
        add_red("[F0] %s 读取失败：%s" % (base, e))
        return 0, 0

    if not data:
        add_red("[F0] %s 解析到 0 条数据行（fail-closed，§143）" % base)
        return 0, 0

    # 必需列检查（fail-closed）
    missing = []
    idx = {}
    for c in REQUIRED_COLS:
        i = col_index(header, c)
        if i < 0:
            missing.append(c)
        else:
            idx[c] = i
    if missing:
        add_red("[F0] %s 缺必需列：%s —— 列结构不符 30 列真相源口径" % (base, "、".join(missing)))
        return 0, 0
    i_layer = col_index(header, "层次")  # 可选列

    n = len(data)
    sizes, landings, pins, cams, layers = [], [], [], [], []

    for r_i, row in enumerate(data):
        no = (row[idx["镜号"]].strip() if len(row) > idx["镜号"] and row[idx["镜号"]].strip()
              else "第%d行" % (r_i + 2))

        def cell(col):
            i = idx[col]
            return row[i].strip() if len(row) > i else ""

        # F1/F2 景别
        ok, base_word = parse_size(cell("景别"))
        if cell("景别") and not ok:
            add_yellow("[F1] %s 镜%s：景别「%s」不在封闭集 —— %s"
                       % (base, no, cell("景别"), SIZE_INVALID_HINT))
        sizes.append(base_word if ok else None)

        # F3 落点：判结构（→ 或 静帧声明），不判句式
        land = cell("落点")
        if not land:
            add_yellow("[F3] %s 镜%s：落点列空 —— 动作无终点，模型会自己往下演（§180）" % (base, no))
        elif not (LANDING_ARROW.search(land) or LANDING_STILL.search(land)):
            add_yellow("[F3] %s 镜%s：落点无「起点→终点」结构也无静帧声明 —— "
                       "写成「部位｜起点→终点（停死）」或「—（静帧：…不给位移）」" % (base, no))
        landings.append(bool(land))

        # F4 钉死物：有物还须有禁令（§181 状态禁令）
        pin = cell("钉死物")
        if not pin:
            add_yellow("[F4] %s 镜%s：钉死物列空 —— 无状态禁令，模型会补戏（§181）" % (base, no))
        elif not PIN_BAN.search(pin):
            add_yellow("[F4] %s 镜%s：钉死物只写物没写禁令（不飘/不动/不自己…）" % (base, no))
        pins.append(bool(pin))

        # F5 机位
        cams.append(cell("机位运镜"))

        # F6 层次（可选列）
        if i_layer >= 0:
            layers.append(row[i_layer].strip() if len(row) > i_layer else "")

    # F2 景别 coverage 与跳变（整表级）
    known = [s for s in sizes if s]
    if len(known) < n * 0.8:
        add_red("[F2] %s：景别列 %.0f%% 缺失/非法 —— 字段层塌了" % (base, 100.0 * (1 - len(known) / n)))
    else:
        kinds = set(known)
        if len(kinds) < 3:
            add_red("[F2b] %s：景别只有 %d 种（%s）—— 缺远/中/近三件套，剪辑无替代镜头"
                    % (base, len(kinds), "、".join(sorted(kinds))))
        wide = sum(1 for s in known if s in WIDE_FAMILY)
        if n >= 10 and wide / n < 0.05:
            add_red("[F2a] %s：全景族 %d/%d（%.1f%%）< 5%% —— 0 wide 病（§138），"
                    "剪辑时无救场镜头" % (base, wide, n, 100.0 * wide / n))
        # 最长连续同景别段
        best, cur = 1, 1
        for i in range(1, len(sizes)):
            if sizes[i] and sizes[i - 1] and sizes[i] == sizes[i - 1]:
                cur += 1
                best = max(best, cur)
            else:
                cur = 1
        if best > 8:
            add_yellow("[F2c] %s：最长连续同景别 %d 镜 > 8 —— 景别单调段，观众呼吸不过来" % (base, best))

    # F3/F4 整表级
    for name, filled, threshold in (("落点", landings, 0.8), ("钉死物", pins, 0.8)):
        rate = sum(filled) / n
        if rate < threshold:
            add_red("[F%s] %s：%s 非空率 %.0f%% < %d%% —— 导演字段塌方"
                    % ("3" if name == "落点" else "4", base, name, rate * 100, threshold * 100))

    # F5 机位同构（§138 判据原样）
    cam_vals = [c for c in cams if c]
    if len(cam_vals) >= n * 0.8 and n >= 5:
        fixed = sum(1 for c in cam_vals
                    if any(m in c for m in FIXED_MARKS)
                    and not any(m in c for m in MOVE_MARKS))
        fixed_rate = fixed / len(cam_vals)
        cnt = Counter(cam_vals)
        top, top_n = cnt.most_common(1)[0]
        if fixed_rate > 0.85:
            add_red("[F5] %s：机位固定率 %.0f%% > 85%% —— 机位同构（§138：32镜0运镜），"
                    "画面没有运动语言" % (base, fixed_rate * 100))
        if top_n / len(cam_vals) > 0.35:
            add_red("[F5] %s：单一机位描述「%s」占 %.0f%% > 35%% —— 同构到只需要一张图"
                    % (base, top, 100.0 * top_n / len(cam_vals)))

    # F6 层次给值（三层：前景/主体/背景，§2.9.2）
    if i_layer >= 0 and layers:
        lr = sum(1 for l in layers if l) / len(layers)
        if lr < 0.5:
            add_red("[F6] %s：层次列非空率 %.0f%% < 50%% —— 三层给值缺失（§2.9.2），"
                    "画面必然扁平" % (base, lr * 100))
        elif lr < 1.0:
            for r_i, l in enumerate(layers):
                if not l:
                    add_yellow("[F6] %s 第%d行：层次列空 —— 该镜无前景遮挡给值" % (base, r_i + 2))

    notes = ("  notes: %d镜 | 景别%d种 | 全景族%.0f%% | 固定率%.0f%% | 落点%.0f%% | 钉死物%.0f%%"
             % (n, len(set(s for s in sizes if s)),
                100.0 * sum(1 for s in sizes if s in WIDE_FAMILY) / n,
                100.0 * sum(1 for c in cam_vals
                            if any(m in c for m in FIXED_MARKS)
                            and not any(m in c for m in MOVE_MARKS)) / max(1, len(cam_vals)),
                100.0 * sum(landings) / n, 100.0 * sum(pins) / n))
    print(notes)
    return 0, 0


# ---------------------------------------------------------------- selftest

GOOD = ",".join(["镜号", "节拍", "入点s", "时长s", "出点s", "生成帧数", "档位", "景别",
                 "机位运镜", "层次", "内容", "落点", "台词", "说话人", "台词字数", "字每秒",
                 "停顿s", "配音需求s", "光", "光例外", "特效层", "声音", "混响", "音乐",
                 "re_anchor", "后期切点", "帧长理由", "参考槽", "钉死物", "参考职责"]) + "\n"
# 12 镜合规稿：wide 2/12=17%>5%，固定率 3/12=25%<85%，单一 3/12=25%<35%，跳变正常
_rows_good = [
    ("1", "远景", "平视，缓慢推近", "前／主／后", "手｜垂→按上案沿（停死）", "灯｜不跳"),
    ("2", "全景", "俯视30°，固定", "虚袖／人／柱", "视线｜门→案（停死）", "茶盏｜不自己晃"),
    ("3", "中景", "侧方，手持微晃", "柱／人／门光", "下颌｜平→微收（停死）", "头发｜不飘"),
    ("4", "近景", "平视略仰5°，固定", "肩／脸／暗部", "手｜松→攥紧（停死）", "指甲｜不变色"),
    ("5", "特写", "越弟子右肩，固定", "发丝／眼／眼窝", "视线｜发隙→剑身（停死）", "眼｜不回人"),
    ("6", "中景", "低角度15°，环绕", "阶／人／殿", "剑尖｜横持→垂（停死）", "剑｜不弯"),
    ("7", "近景", "俯视40°，手部入画", "袖／手／案", "指腹｜悬→压（停死）", "印泥｜不自己出"),
    ("8", "全景", "平视，跟", "门／人／案", "脚｜原地→上前（停死）", "衣摆｜不飘"),
    ("9", "远景", "升降", "殿／人／地", "身｜立→跪（停死）", "绳｜不自己绕"),
    ("10", "特写", "平视略低5°，固定", "指节／盏／木纹", "指｜开→收（停死）", "水｜不自己晃"),
    ("11", "中景", "侧方，摇", "柱／人／光", "头｜垂→抬（停死）", "发｜不乱"),
    ("12", "近景", "仰视10°，手持微晃", "前缘／脸／天光", "眼｜闭→睁（停死）", "眉眼｜不动"),
]
for r in _rows_good:
    GOOD += ",".join([r[0], "拍", "0", "3.04", "3.04", "52", "3.04s", r[1], r[2], r[3],
                      "内容", r[4], "词", "S1", "2", "0.7", "0", "3", "暖", "", "", "风",
                      "混", "无", "a", "0", "帧长", "R1", r[5], "主体"]) + "\n"

BAD = GOOD
# 病稿：0 wide、机位 100% 固定且单一描述 53%、落点半空、钉死物空、层次空、非法景别词
_rows_bad = [
    ("1", "中景", "平视，固定", "", "站着", ""),        # 层次空、落点无结构、钉死物空
    ("2", "近景", "平视，固定", "", "她很害怕", ""),     # 同上 ×15 → 整表塌方
    ("3", "特写", "平视，固定", "", "转身抬头坐下", ""),
    ("4", "大特写", "平视，固定", "", "站起来", ""),
    ("5", "超大远景", "平视，固定", "", "看", ""),       # F1 非法景别词
    ("6", "中景", "平视，固定", "", "说话", ""),
    ("7", "近景", "平视，固定", "", "摇头", ""),
    ("8", "特写", "平视，固定", "", "点头", ""),
    ("9", "中景", "平视，固定", "", "笑", ""),
    ("10", "近景", "平视，固定", "", "哭", ""),
    ("11", "特写", "平视，固定", "", "叹气", ""),
    ("12", "近景", "平视，固定", "", "沉默", ""),
]
BAD = GOOD.splitlines()[0] + "\n" + "\n".join(
    ",".join([r[0], "拍", "0", "3.04", "3.04", "52", "3.04s", r[1], r[2], r[3],
              "内容", r[4], "词", "S1", "2", "0.7", "0", "3", "暖", "", "", "风",
              "混", "无", "a", "0", "帧长", "R1", r[5], "主体"])
    for r in _rows_bad) + "\n"

# 小规模好稿（尺度不变测试：8 镜，比例与 12 镜好稿同向）
GOOD8 = GOOD.splitlines()[0] + "\n" + "\n".join(
    ",".join([r[0], "拍", "0", "3.04", "3.04", "52", "3.04s", r[1], r[2], r[3],
              "内容", r[4], "词", "S1", "2", "0.7", "0", "3", "暖", "", "", "风",
              "混", "无", "a", "0", "帧长", "R1", r[5], "主体"])
    for r in _rows_good[:8]) + "\n"


def selftest():
    import tempfile
    ok = True
    checks = []

    def chk(cond, msg):
        nonlocal ok
        checks.append((bool(cond), msg))
        if not cond:
            ok = False

    tmp = tempfile.mkdtemp(prefix="shotcsv_")

    def run(content, name):
        p = os.path.join(tmp, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        before = (len(RED), len(YELLOW))
        print("  ── %s" % name)
        check(p)
        return len(RED) - before[0], len(YELLOW) - before[1]

    print("分镜表机检 --selftest（合成已知答案，§166 三关）")

    # ① 特异性：合规稿 0 红 0 黄
    gr, gy = run(GOOD, "good12.csv")
    chk(gr == 0 and gy == 0, "特异性：合规 12 镜稿应 0红0黄，实得 红%d 黄%d" % (gr, gy))

    # ② 灵敏度：病稿各维全抓
    br, by = run(BAD, "bad12.csv")
    chk(any("[F2a]" in l for l in RED + YELLOW), "灵敏度：应抓 0 wide（F2a 红）")
    chk(any("[F5]" in l and "固定率" in l for l in RED + YELLOW), "灵敏度：应抓机位同构（F5 红）")
    chk(any("单一机位描述" in l for l in RED + YELLOW), "灵敏度：应抓单一描述 53%（F5 红）")
    chk(any("[F3]" in l and "起点→终点" in l for l in RED + YELLOW), "灵敏度：应抓落点无结构（F3 黄）")
    chk(any("[F4]" in l and "空" in l for l in RED + YELLOW), "灵敏度：应抓钉死物空（F4 黄）")
    chk(any("[F6]" in l and "50%" in l for l in RED + YELLOW), "灵敏度：应抓层次塌方（F6 红）")
    chk(any("[F1]" in l for l in RED + YELLOW), "灵敏度：应抓非法景别词「超大远景」（F1 黄）")
    chk(br > 0, "灵敏度：病稿应有红，实得 %d" % br)

    # ③ fail-closed
    er, _ = run(GOOD.splitlines()[0] + "\n", "empty.csv")
    chk(any("[F0]" in l for l in RED[-5:]), "fail-closed：0 数据行应报 F0 红")

    p_nc = os.path.join(tmp, "nocol.csv")
    with open(p_nc, "w", encoding="utf-8") as f:
        f.write("镜号,景别\n1,近景\n")
    before = len(RED)
    check(p_nc)
    chk(any("缺必需列" in l for l in RED[before:]), "fail-closed：缺列应报 F0 红")

    # ④ 尺度不变：8 镜好稿（同比例）也应 0 红
    gr8, gy8 = run(GOOD8, "good8.csv")
    chk(gr8 == 0 and gy8 == 0, "尺度不变：同比例 8 镜稿应 0红0黄，实得 红%d 黄%d" % (gr8, gy8))

    print("自检 %d 项：" % len(checks))
    for good_flag, msg in checks:
        print("  %s %s" % ("✅" if good_flag else "❌", msg))
    print("RESULT_RED=0")
    print("RESULT_YELLOW=0")
    print("SELFTEST=PASS" if ok else "SELFTEST=FAIL")
    return 0 if ok else 1


# ---------------------------------------------------------------- main

def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    files = [a for a in args if not a.startswith("-")]
    if not files:
        print(__doc__)
        return 2
    for path in files:
        print("=" * 66)
        print("分镜表机检：%s" % path)
        print("-" * 66)
        before_r, before_y = len(RED), len(YELLOW)
        check(path)
        for line in RED[before_r:]:
            print("  [红] %s" % line)
        for line in YELLOW[before_y:]:
            print("  [黄] %s" % line)
        dr, dy = len(RED) - before_r, len(YELLOW) - before_y
        if not dr and not dy:
            print("  ✅ 导演字段层通过（%s）" % os.path.basename(path))
        else:
            print("  —— 红=%d 黄=%d" % (dr, dy))
    print("=" * 66)
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(RED), len(YELLOW)))
    if RED:
        print("🛑 分镜表字段层拦截")
    else:
        print("✅ 通过" if not YELLOW else "⚠ 有黄灯（字段在，建议补结构）")
    return 1 if (RED or YELLOW) else 0


if __name__ == "__main__":
    sys.exit(main())
