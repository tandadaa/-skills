# -*- coding: utf-8 -*-
"""角色提示词库机检 + base 版派生。红 > 0 不许交付。"""
import re, sys, os, itertools, pathlib

# 2026-11-10 收编（体检挂账 2）：机检链自包含，任意 cwd / 换项目都可跑。
# 词库与基准卡在技能 references/ 内 = 唯一 canonical；
# 源工作区 2026-11-05-00-20-56 的同名文件仅历史快照（sync_assets.py §6 做 md5 对账）。
BASE = pathlib.Path(__file__).resolve().parent.parent / "references"
LIB = BASE / "角色提示词库.md"
CARD = BASE / "古风设定卡_基准卡.md"
OUT = BASE / "角色提示词_base版.md"

# 2026-11-12：路径可注入，**仅供 --selftest 在临时副本上跑双向验证**。
# 不设这三个环境变量时，行为与改动前逐字一致（默认值就是原三条路径）。
if os.environ.get("ROLE_LIB"):
    LIB = pathlib.Path(os.environ["ROLE_LIB"])
    CARD = pathlib.Path(os.environ.get("ROLE_CARD") or (BASE / "古风设定卡_基准卡.md"))
    OUT = pathlib.Path(os.environ.get("ROLE_OUT") or (BASE / "_selftest_out.md"))


def _selftest():
    """自检：好库必绿、删掉「右手/左手」绑定后 R13 必红、且**不污染真库**。

    2026-11-12 新增。这个脚本模块级执行并且会 write_text 派生 base 版，
    所以自检的第一要务是证明它只写临时目录——否则「补自检」本身成了事故源。
    """
    import shutil, subprocess, tempfile, hashlib
    here = os.path.abspath(__file__)
    try:
        src_lib = LIB.read_text(encoding="utf-8")
        src_card = CARD.read_text(encoding="utf-8")
    except OSError as e:
        print("SKIP 读不到基准文件：%s（SKIP ≠ PASS）" % e)
        return 2

    real_out = BASE / "角色提示词_base版.md"
    before = (hashlib.md5(real_out.read_bytes()).hexdigest() if real_out.exists() else "-")

    tmp = tempfile.mkdtemp(prefix="rolediff_st_")
    ok = fail = 0

    def run(lib_text, tag, blib_path=None):
        d = os.path.join(tmp, tag)
        os.makedirs(d, exist_ok=True)
        lib = os.path.join(d, "lib.md")
        card = os.path.join(d, "card.md")
        out = os.path.join(d, "out.md")
        pathlib.Path(lib).write_text(lib_text, encoding="utf-8")
        pathlib.Path(card).write_text(src_card, encoding="utf-8")
        env = dict(os.environ, ROLE_LIB=lib, ROLE_CARD=card, ROLE_OUT=out)
        if blib_path:
            env["ROLE_BLIB"] = blib_path
        r = subprocess.run([sys.executable, here], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env)
        return r.returncode, (r.stdout or ""), out

    blib_src = BASE / "角色提示词_3D国漫四视图词族.md"
    blib_txt = blib_src.read_text(encoding="utf-8") if blib_src.exists() else ""

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  %s" % (name, detail))

    try:
        rc, out, opath = run(src_lib, "good")
        case("A 真库副本 → 0 红", rc == 0 and "RESULT_RED=0" in out,
             "rc=%s %s" % (rc, out.strip().splitlines()[-1:] or ""))
        case("A2 base 版派生到临时目录", os.path.isfile(opath), opath)

        # 坏样本：抹掉 B 族的手部绑定词（R13 判据原文要求「右手/左手」+ 专属物动作）
        if blib_txt:
            bad_blib = blib_txt.replace("右手", "手部").replace("左手", "手部")
            if bad_blib == blib_txt:
                raise AssertionError("B 库内已没有「右手/左手」字样，R13 锚点失效，先更新自检")
            bpath = os.path.join(tmp, "blib_bad.md")
            pathlib.Path(bpath).write_text(bad_blib, encoding="utf-8")
            rc, out, _ = run(src_lib, "bad", blib_path=bpath)
            case("B 抹掉手部绑定 → R13 红", rc == 1 and "R13" in out,
                 "rc=%s" % rc)
        else:
            case("B 跳过：B 词族库不存在（SKIP ≠ PASS）", False, "缺 %s" % blib_src)

        # 关键：自检跑完，真库的 base 版必须一个字节都没变
        after = (hashlib.md5(real_out.read_bytes()).hexdigest() if real_out.exists() else "-")
        case("C 自检不污染真库 base 版", before == after, "%s -> %s" % (before, after))

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if "--selftest" in sys.argv:
    sys.exit(_selftest())


TAIL = "2D半写实厚涂插画，古风立绘，细线排线发丝，水墨感线描与厚涂结合，手绘质感，非3D非照片，"
VIEWS = "所有视角保持完全一致的容貌、发型、服饰与配色："
END = "柔光平铺，无强阴影，纯白留白，无场景，高清设定集排版，超高细节，8k。"
DIMS = ["骨相", "体态", "发型结构", "廓形", "独占锚", "视线表情", "色系"]
BAN = ["气质", "高贵", "倾城", "仙气", "绝世", "气场", "绝美", "不凡", "同上", "见第", "TODO", "占位"]
red = []
txt = LIB.read_text(encoding="utf-8")
card = CARD.read_text(encoding="utf-8")

# 00 基准原文是否未动
m00 = re.search(r"```\s*\n(古风美男.+?)\n```", card, re.S)
if not m00:
    red.append("R0 基准卡里找不到 00 号原文")
baseline = m00.group(1) if m00 else ""
if baseline and ("2D半写实厚涂插画" not in baseline or "非3D非照片" not in baseline):
    red.append("R0 基准原文画风尾被动过")

# 分段抽角色
secs = list(re.finditer(r"^## (\d{2}) · (.+?)$", txt, re.M))
roles = {}
for i, m in enumerate(secs):
    num, name = m.group(1), m.group(2).strip()
    if num == "00":
        continue
    body = txt[m.end(): secs[i + 1].start() if i + 1 < len(secs) else len(txt)]
    code = re.search(r"```\s*\n(.+?)\n```", body, re.S)
    if not code:
        red.append(f"R1 {num} 缺 sheet 全文代码块")
        continue
    s = code.group(1).strip()
    dims = {}
    for d in DIMS:
        dm = re.search(r"^- " + d + r"｜(.+?)$", body, re.M)
        if not dm:
            red.append(f"R2 {num} 缺维度声明：{d}")
        else:
            dims[d] = dm.group(1).strip()
    detail = re.search(r"局部细节特写（([^）]*)）", s)
    roles[num] = dict(name=name, sheet=s, dims=dims,
                      detail=detail.group(1) if detail else "", body=body)

CHROMA = ("绛", "赭", "烟青", "灰竹", "秋香", "檀褐", "红", "黄", "蓝", "紫", "绿", "青", "褐")
ACHROMA = ("银白灰", "墨黑到铁灰")

for num, r in roles.items():
    s = r["sheet"]
    if "完整角色设定参考图，纯白背景，角色设计表，多视图网格排版。包含同一角色的五个画面：脸部特写、正面全身立绘、侧面全身立绘、背面全身立绘、局部细节特写（" not in s:
        red.append(f"R1 {num} 排版头被改动")
    if VIEWS not in s:
        red.append(f"R1 {num} 一致性声明句被改动")
    if not s.startswith(("古风",)):
        red.append(f"R1 {num} 身份词异常")
    if TAIL not in s:
        red.append(f"R1 {num} 画风尾被改动")
    if END not in s:
        red.append(f"R1 {num} 收尾句被改动")
    if "极低饱和" not in s:
        red.append(f"R7 {num} sheet 缺「极低饱和」色系句")
    for w in BAN:
        if w in s:
            red.append(f"R3 {num} 代码块内出现禁词／占位：{w}")
    # 声明的色相必须真落进 sheet
    declared_chroma = [c for c in CHROMA if c in r["dims"].get("色系", "")]
    if declared_chroma and not any(c in s for c in declared_chroma):
        red.append(f"R7 {num} 声明的色相 {declared_chroma} 没写进 sheet")

# 色相分布：整批不许都是无彩色
chroma_roles = [n for n, r in roles.items() if any(c in r["dims"].get("色系", "") for c in CHROMA)]
achroma_roles = [n for n, r in roles.items() if any(a in r["dims"].get("色系", "") for a in ACHROMA)]
if len(chroma_roles) < 3:
    red.append(f"R7 有彩色角色仅 {len(chroma_roles)} 个（需 ≥3）：低饱和≠无彩色")
if len(achroma_roles) > 2:
    red.append(f"R7 无彩色角色 {len(achroma_roles)} 个（上限 2）：整批白衣＝同质化")

# 独占锚物件必须进局部细节特写 + 00 号专属物禁复用
# 2026-11-07 修：原代码误缩进在 if len(achroma_roles)>2 分支里，只在整批白衣超标时才检，属漏检
for num, r in roles.items():
    s = r["sheet"]
    if not r["detail"]:
        red.append(f"R4 {num} 局部细节特写括号缺失")
    if "超长拖尾" in s or "长拖尾纱幔铺地" in s:
        red.append(f"R4 {num} 复用了 00 号的专属拖尾（同质化）")
    if "交领层叠" in s:
        red.append(f"R4 {num} 复用了 00 号的交领层叠廓形（同质化）")
    if "立体银质流云肩饰" in s:
        red.append(f"R4 {num} 复用了 00 号的流云肩甲（同质化）")

# 两两差异：7 维至少 6 维不同
for a, b in itertools.combinations(sorted(roles), 2):
    da, db = roles[a]["dims"], roles[b]["dims"]
    if len(da) < 7 or len(db) < 7:
        continue
    same = [d for d in DIMS if da[d] == db[d]]
    if len(DIMS) - len(same) < 6:
        red.append(f"R5 {a} vs {b} 仅 {len(DIMS) - len(same)} 维不同（需 ≥6），相同维：{same}")

# ---------- B 词族（3D 国漫 / BJD 四视图）机检 ----------
# 2026-11-07 从外部标杆词拆出；R8–R14 只管 B 族，不影响 A 族 R1–R7
BLIB = BASE / "角色提示词_3D国漫四视图词族.md"
if os.environ.get("ROLE_BLIB"):          # 2026-11-12：同 ROLE_LIB，仅供 --selftest 注入
    BLIB = pathlib.Path(os.environ["ROLE_BLIB"])
btxt = BLIB.read_text(encoding="utf-8") if BLIB.exists() else ""
bsecs = list(re.finditer(r"^## (B\d{2}) · (.+?)$", btxt, re.M))
broles = {}
for i, m in enumerate(bsecs):
    num, name = m.group(1), m.group(2).strip()
    body = btxt[m.end(): bsecs[i + 1].start() if i + 1 < len(bsecs) else len(btxt)]
    code = re.search(r"```\s*\n(.+?)\n```", body, re.S)
    if not code:
        red.append(f"R8 {num} 缺 sheet 全文代码块")
        continue
    s = code.group(1).strip()
    broles[num] = dict(name=name, sheet=s)

    # R8 画风夹逼：正向段内「拒绝 X」清单
    if s.count("拒绝") < 6 or "二维平面插画" not in s or "真人摄影" not in s:
        red.append(f"R8 {num} 画风夹逼不足：正向段需 ≥6 条「拒绝 X」且堵住 2D／真人两端")
    # R9 材质／光源可判定参数 ≥5 件
    mat = [k for k in ("高精度三维角色建模", "PBR材质", "真实三维发丝", "布料纹理",
                       "金属反射", "柔和环境光", "电影级影棚布光", "无缝摄影棚背景") if k in s]
    if len(mat) < 5:
        red.append(f"R9 {num} 材质／光源仅 {len(mat)} 件（需 ≥5）：画风类别名不算编译")
    # R10 反偏差「不 X」清单
    anti = [k for k in ("不刻意拉长腿部", "不压缩躯干", "不缩短骨盆", "不出现竹竿身材",
                        "不低头", "不歪头", "不侧头", "腰带位于自然腰线") if k in s]
    if len(anti) < 5:
        red.append(f"R10 {num} 反偏差清单仅 {len(anti)} 条（需 ≥5）：声明目标参数后必须堵跑偏方向")
    # R11 一致性维度枚举 ≥5 + 每格任务书
    cm = re.search(r"必须严格保持同一人物的(.+?)完全一致", s, re.S)
    ndim = len(re.split(r"、|，|／", cm.group(1))) if cm else 0
    if ndim < 5:
        red.append(f"R11 {num} 一致性维度仅 {ndim} 项（需 ≥5）")
    if not all(k in s for k in ("正面双手自然下垂", "侧面展示", "背面完整展示")):
        red.append(f"R11 {num} 缺每格任务书：正面／侧面／背面各要写明这一格展示什么")
    # R12 排版数值占比
    if not all(k in s for k in ("16:9", "40%", "60%", "正面全身", "标准侧面全身", "背面全身")):
        red.append(f"R12 {num} 排版缺可判定占比或三视图名称")
    # R13 独占锚（不许纯站桩）
    if not ("右手" in s or "左手" in s) or not re.search(r"指间夹|握住|托一|按住|提一|执一|捏|捧|扶住", s):
        red.append(f"R13 {num} 缺独占锚：一件专属物 + 一个绑定手部动作")
    # R14 两族画风层不许串味
    if "2D半写实厚涂插画" in s or "五个画面" in s or "纯白留白" in s:
        red.append(f"R14 {num} 混入 A 族画风尾／排版头，两族禁止混用")
if re.search(r"^##.*负向", btxt, re.M):
    red.append("R14 B 族出现独立负向段：Krea2 链负向节点悬空，排除项必须写在正向代码块内")

# 派生 base 版
def to_base(s):
    who = re.match(r"^(.+?)，完整角色设定参考图", s).group(1)
    s = re.sub(
        r"^.+?，完整角色设定参考图，纯白背景，角色设计表，多视图网格排版。包含同一角色的五个画面：.*?局部细节特写（[^）]*）。" + VIEWS,
        who + "，完整角色设定参考图，纯白背景。", s, count=1, flags=re.S)
    s = s.replace(TAIL, "正面全身立绘，人物居中，面部清晰对焦。" + TAIL, 1)
    s = s.replace("高清设定集排版", "角色设定集质感", 1)
    return s

lines = ["# 角色提示词 · base 单张版（锁人用）", "",
         "> 由 `check_role_diff.py` 从 `角色提示词库.md` 机械派生，勿手改。",
         "> 832×1248 竖版；出图后走 `QwenEdit2511_local_multiview.json` 出多视图锁一致性。", ""]
for num in sorted(roles):
    b = to_base(roles[num]["sheet"])
    if "多视图网格排版" in b or VIEWS in b:
        red.append(f"R6 {num} base 派生失败：排版头未清除")
    for w in ("高清设定集排版",):
        if w in b:
            red.append(f"R6 {num} base 派生失败：排版尾未替换")
    lines += [f"## {num} · {roles[num]['name']}", "", "```", b, "```", ""]
OUT.write_text("\n".join(lines), encoding="utf-8")

print(f"A_ROLE_COUNT={len(roles)}  B_ROLE_COUNT={len(broles)}")
print(f"BASE_FILE={OUT}")
for n in sorted(roles):
    print(f"  A {n} {roles[n]['name']} | 独占锚: {roles[n]['dims'].get('独占锚','?')[:28]}")
for n in sorted(broles):
    print(f"  B {n} {broles[n]['name']}")
print(f"RESULT_RED={len(red)}")
for x in red:
    print("  RED:", x)
sys.exit(1 if red else 0)
