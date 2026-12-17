#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
一键体检.py —— 一条命令跑完短剧交付前的全部机检。

用法:
    python 一键体检.py <文件1> [文件2] ...
    （项目目录不要喂给本脚本，走 `流水线.py <项目目录>` —— 见下方「项目级顺序门禁」）

跑的检查器（文字层）：
    check_script.py 剧本硬伤·情绪裸奔·AI套路细节  目标 0 红（A 情绪裸奔红；B/C/D/E 黄）
    check_h3.py    六段式形式合规   目标 0 红 0 黄（★仅单段 SEG 文件；合排稿自动跳过，见下）
    镜头机检.py     机位/景别/运镜    目标 0 红
    叙事审查.py     因果·台词意图·casting·黑雾·禁字  目标 0 红
    表演形机检.py   八拍齐否·每拍有形·情绪有没有落成动作·台词归属镜·呼救时长与衰减·验规反应方向·开场信息顺序  目标 0 红
    喂稿可拍性预检.py  §24 五类不可拍错（总述段/单镜动作/过程动词/材质/小字）  目标 0 红
    朝向机检.py     朝向是否相对镜头·蹲姿机位高度  目标 0 红
    反转边界机检.py  §18.10 EBA：反转后第一镜禁无关空镜/转场/环境总述  目标 0 红
    抽卡档位机检.py  分镜成本预检：C 类占比上限 / 三段式改写申报 / 申报覆盖  目标 0 红
    状态准入机检.py  §24.9 f/r/a：未过校验的上一镜不许被后续镜继承  目标 0 红
    卡通画面门禁.py  禁卡通画面：正向词根/五件参数/夹逼句/Negative 反卡通词  目标 0 红
另自动附：爆款率机检.py（质层量化，SEG 文件）+ P15/B3 去重；--post 再加生成后体检。

输入分流（2026-11-06 接总控 stage 3' 时补）：
    JSON 分镜表 / 状态台账不是投喂稿，文字层 8 件扫它会固定产出假红假黄
    （实测 分镜表_EP03.json：镜头机检假红 1、check_script 把 JSON 键当正文假黄 35）。
    故 .json 只跑本身吃 JSON 的 抽卡档位机检.py + 状态准入机检.py，
    其余明确打印跳过（不静默），RESULT 契约与退出码不变。

项目级顺序门禁（2026-11-08 第四十七轮二次归整）:
    它吃「项目目录的产物拓扑」，本脚本吃「单个文件」，维度不同 → 不共用入口。
    **唯一 gate 命令是 `流水线.py <项目目录>`**（Step 0' 按输入类型自动分流，
    registry `project_gates` 已登记），本脚本**不重复接第三个入口**。
    但按总控 SKILL 硬规则「SKIP 必须打印理由，绝不静默」：
    本脚本跑完只判文字层，必须明确打印「顺序门禁未跑」＋补跑命令，
    否则 0 红会被误读成「连工序层也过了」＝静默假绿。

判定:
    红灯全 0 → ✅ 通过（黄灯需逐条确认）
    任一红灯 > 0 → ❌ 阻塞，必须修完重跑

退出码: 0 = 通过, 1 = 阻塞（方便接 hook / CI）
"""

import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

CHECKERS = [
    ("check_script.py", "剧本硬伤·情绪裸奔·AI套路", False),
    ("check_h3.py", "六段式形式合规", True),
    ("镜头机检.py", "机位/景别/运镜", False),
    ("叙事审查.py", "因果·台词意图·casting", False),
    ("表演形机检.py", "八拍·表演形·台词·验规反应", False),
    # 2026-11-05 并入：§二十四 首次真成片验片（YZ_H3__00061）暴露的 5 类不可拍错。
    # 该片 4 个事件丢 2 个，而当时所有机检全绿 —— 故此项按红灯处理。
    ("喂稿可拍性预检.py", "可拍性：总述段/单镜动作数/过程动词/材质/小字", False),
    # 2026-11-05 新增：v12 写 `turns her back on the dying man`，实拍主角 5 秒背影。
    # 模型没有场景 3D 模型，"背对某人"只能被理解成"背对镜头" → 硬红。
    ("朝向机检.py", "朝向是否相对镜头·蹲姿机位高度", False),
    # 2026-11-06 并入：判断力内核 §18.10 事件边界记忆非对称性（EBA）。
    # 反转后第一帧是全段最贵的编码位；给空镜/转场/环境总述＝把最贵位置交给零信息。
    # 只查「镜与镜之间」，反转成不成立仍留人眼；无反转点申报则静默跳过（不制造假红）。
    ("反转边界机检.py", "反转后首镜禁空镜/转场/环境总述", False),
    # 2026-11-06 并入：外部复盘「场景奇观便宜、动作奇观贵」的分镜成本版。
    # 实测 420 镜抽 2060 次/废片率 74%，对话镜 3–4 次、打斗特效单镜 16 次。
    # 只查档位申报与占比；「这个镜头该定 A 还是 C」是导演判断，不进机器。
    # 无申报静默跳过（CC3 仅在零申报且检出高成本词时给 1 条软黄），不制造假红。
    ("抽卡档位机检.py", "分镜成本：C 类占比/三段式/申报覆盖", False),
    # 2026-11-06 并入：判断力内核 §24.9 信号①实证触发后的第 1 条推论。
    # 一镜校验没过可以留在成片里，但不许被后续镜继承（尾帧/末态/参考图/道具外观）。
    # 直接吃已有的 --check-bridge SSIM 输出与台账申报，不新增必填字段、零申报静默跳过。
    ("状态准入机检.py", "状态准入：未过校验不许被继承", False),
    # 2026-11-07 用户指令「把卡通画面写进门禁，严格要求不要卡通画面」。
    # 此前全套机检零画风检查：只写 stylized 泛词、不落五件可判定参数会出圆颅大眼卡通脸。
    # 覆盖立项包（风格头 / 出图词）与投喂稿（六段式 + Negative）；
    # 中文分镜稿 / 台账 / JSON 表由脚本自行 SKIP 并打印，不制造假红。
    ("卡通画面门禁.py", "禁卡通：正向词根/五件参数/Negative", False),
]

PAT = re.compile(r"红灯\s*(\d+)\s*[·・]\s*黄灯\s*(\d+)")

# 2026-11-12：仅供 --selftest 注入一个「不存在的检查器」，验证「缺子机检必须计红」。
# 不设该环境变量时 CHECKERS 与历史行为逐字相同（零影响）。
_EXTRA_CHECKER = os.environ.get("ONEKEY_EXTRA_CHECKER")
if _EXTRA_CHECKER:
    CHECKERS = CHECKERS + [(_EXTRA_CHECKER, "缺失检查器注入", False)]

# JSON 分镜表/台账只跑这两件（它们本身实现了 JSON 解析；其余检查器按 .md 投喂稿写）。
# 用白名单而不是黑名单：以后新增文字层检查器，默认不会被误喂 JSON。
JSON_ONLY_CHECKERS = {"抽卡档位机检.py", "状态准入机检.py"}


def run_checker(script, path):
    full = os.path.join(HERE, script)
    if not os.path.exists(full):
        return None, None, f"未找到脚本 {script}"
    try:
        r = subprocess.run(
            [PY, full, path],
            capture_output=True, text=True,
            encoding="utf-8", errors="ignore", timeout=120,
        )
        out = (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return None, None, f"执行失败: {e}"

    reds = yellows = 0
    for m in PAT.finditer(out):
        reds += int(m.group(1))
        yellows += int(m.group(2))
    # 兜底：没匹配到就按没有结果处理
    if not PAT.search(out):
        return None, None, "未解析到结果（脚本输出格式可能已变）"
    return reds, yellows, out


VENV_PY = r"C:/Users/谭/.workbuddy/binaries/python/envs/default/Scripts/python.exe"  # 有 imageio_ffmpeg


def post_check(video, log_path=None):
    """生成后体检：跑 生成后体检.py，把 V1–V5 汇总落档（补「数据闭环没闭合」的短板）

    返回红灯数（int，永不为 None）。2026-11-12 修 BUG：原版三条早退分支
    （视频不存在 / 执行失败 / 无视频）都 `return` 了裸 None，main 里
    `total_red += pr` 直接 TypeError 崩栈 —— 恰在「--post 路径写错」这个
    最该给出人话提示的场景下抛栈。
    """
    if not os.path.exists(video):
        # --post 明说了要体检这条片子，读不到 = 未完成校验 = 不许算过
        print(f"== --post 视频不存在: {video}（未体检，按红处理） ==")
        return 1
    py = VENV_PY if os.path.exists(VENV_PY) else PY
    full = os.path.join(HERE, "生成后体检.py")
    try:
        r = subprocess.run([py, full, video], capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=600)
        out = (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        print(f"  ⚠️ 生成后体检执行失败: {e}（未体检，按红处理）")
        return 1
    print("=" * 64)
    print(f"生成后体检: {video}")
    print("-" * 64)
    keep = [ln for ln in out.split("\n")
            if any(k in ln for k in ("V1", "V2", "V3", "V4", "V5", "红灯"))]
    # 2026-11-12 修 BUG：`keep` 原含 "RESULT"，把子脚本自己的 RESULT 行也回显出来，
    # 于是本脚本 stdout 里**第一处** RESULT 是子进程的（post 红数），不是本脚本总计。
    # 上游一律 re.search 取第一处 → 读到的红数偏低。子脚本的「红灯 N」行已够用，
    # 故不再回显其 RESULT 行，保证本脚本输出的第一处 RESULT 就是自己的总计。
    for ln in keep:
        print("  " + ln.strip())
    if not keep:
        print("  （无 V1–V5 输出，原始输出见下）")
        print("  " + out.replace("\n", "\n  ")[:800])
    # 落档
    lp = log_path or os.path.join(os.path.dirname(os.path.abspath(video)), "_机检存档.md")
    import datetime
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    summary = " ｜ ".join(x.strip() for x in keep if "V" in x)[:400]
    with open(lp, "a", encoding="utf-8") as f:
        f.write(f"\n- **{stamp}** `{os.path.basename(video)}` ｜ {summary}\n")
    print("-" * 64)
    print(f"  已追加到: {lp}")
    # 把生成后的红灯算进总判定（否则"文字层全绿、成片翻车"仍会显示可交付）
    post_red = out.count("🔴")
    # 2026-11-12 修 BUG：子进程崩栈时 rc≠0 而输出里一个 🔴 都没有 → post_red=0，
    # 等于「体检脚本自己死了」被判成「片子没问题」（实测：无音轨视频曾触发
    # 生成后体检 的 wave.open 崩栈，这里静默读成 0 红）。未完成校验一律计红。
    if r.returncode != 0 and post_red == 0:
        print("  ⚠️ 生成后体检异常退出（rc=%d）且无红灯可读 → 按红处理" % r.returncode)
        post_red = 1
    return post_red


def run_baokuan(path):
    """质层量化：调用 爆款率机检.py，把 B1–B6 的黄灯并入总判定（A：质层不再是 opt-in）。"""
    full = os.path.join(HERE, "爆款率机检.py")
    if not os.path.exists(full):
        return None, None, ""
    try:
        r = subprocess.run([PY, full, path], capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=120)
        out = (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        print(f"  ⚠️ 爆款率机检执行失败: {e}")
        return None, None, ""
    red = yel = 0
    m = re.search(r"RESULT_RED=(\d+)\s+RESULT_YELLOW=(\d+)", out)
    if m:
        red, yel = int(m.group(1)), int(m.group(2))
    return red, yel, out


def _run_self(args, env_extra=None):
    """自检用：把本脚本当子进程跑一遍（main 里多处 sys.exit，进程内测不了）。"""
    env = dict(os.environ)
    env.update(env_extra or {})
    p = subprocess.run([PY, os.path.abspath(__file__)] + args,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="ignore", timeout=900, env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def _results(out):
    """抠全部 RESULT 行（上游 re.search 只取第一处，自检要能比对第一处与末处）。"""
    return [(int(a), int(b)) for a, b in
            re.findall(r"RESULT_RED=(\d+)\s+RESULT_YELLOW=(\d+)", out)]


def _selftest():
    """
    自检针对**调度器自身的失效模式**，不是子检查器的判据质量：
      A  空稿 → 至少 1 红（空稿不许判通过），且 RESULT 与退出码同轨
      B  JSON 表 → 0 红、rc=0，且分流理由必须打印（不静默放宽）
      C  文件不存在 → 0 个有效输入必须拦停（既有 2026-11-08 修复的回归锁）
      D  注入一个不存在的检查器 → 必须计红（原为静默放行）
      E  --post 指向不存在的视频 → 不许抛栈、必须计红
      F  --post 真视频（有 ffmpeg 时）→ post 红必须并进 RESULT，且第一处==末处
    """
    import shutil
    import tempfile

    ok = fail = 0

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  " + name)
        else:
            fail += 1
            print("  FAIL  " + name + ("   ← " + detail if detail else ""))

    td = tempfile.mkdtemp(prefix="onekey_")
    empty = os.path.join(td, "empty.md")
    open(empty, "w", encoding="utf-8").close()
    table = os.path.join(td, "table.json")
    with open(table, "w", encoding="utf-8") as f:
        f.write('{"segments": []}')
    nope = os.path.join(td, "查无此稿.md")

    # A 空稿：这是「喂了但内容是空的」——子检查器普遍 fail-closed 报红。
    # 注意本用例锁的是**不许判通过**，不是具体红数（红数由子检查器决定）。
    rc, out = _run_self([empty])
    rs = _results(out)
    case("A 空稿 → 不判通过（红≥1 且 rc=1）", bool(rs) and rs[0][0] >= 1 and rc == 1,
         "rc=%s 红=%s" % (rc, rs))

    # B JSON 分镜表/台账：白名单只跑 2 件，且必须打印跳过理由
    rc, out = _run_self([table])
    rs = _results(out)
    case("B JSON 表 → 0 红、rc=0", bool(rs) and rs[0] == (0, 0) and rc == 0,
         "rc=%s 红=%s" % (rc, rs))
    case("B2 JSON 分流理由已打印（不静默）", "JSON 分流跳过" in out, out[-300:])

    # C 0 个有效输入：拼错路径不许被告知「可交付」
    rc, out = _run_self([nope])
    rs = _results(out)
    case("C 文件不存在 → 拦停（红≥1、rc=1、文案点名）",
         rc == 1 and bool(rs) and rs[0][0] >= 1 and "0 个有效输入" in out,
         "rc=%s 红=%s" % (rc, rs))

    # D 缺子检查器：原版 `red is None → continue` 不入账，等于静默放过整项检查。
    #   必须用 .md 样本 —— JSON 表会在进入 run_checker 之前就被白名单分流跳过。
    _, out_a = _run_self([empty])
    rc, out_b = _run_self([empty], {"ONEKEY_EXTRA_CHECKER": "__selftest_不存在的检查器__.py"})
    ra, rb = _results(out_a), _results(out_b)
    case("D 缺子检查器 → 计红且点名（原静默放行）",
         bool(ra) and bool(rb) and rb[0][0] == ra[0][0] + 1 and rc == 1
         and "未完成校验，按红处理" in out_b,
         "红(无注入)=%s 红(注入)=%s rc=%s" % (ra, rb, rc))

    # E --post 视频不存在：原版 post_check 返回 None → total_red += None 崩栈
    rc, out = _run_self(["--post", os.path.join(td, "查无此片.mp4"),
                         "--log", os.path.join(td, "log.md")])
    rs = _results(out)
    case("E --post 视频不存在 → 不抛栈且计红",
         "Traceback" not in out and bool(rs) and rs[0][0] >= 1 and rc == 1,
         "rc=%s Traceback=%s 红=%s" % (rc, "Traceback" in out, rs))

    # F --post 真视频：post 红必须并进 RESULT；且第一处 RESULT 就是总计
    #   （原版把 RESULT 打在 post 之前，且回显子脚本 RESULT → 上游取第一处会读低）
    ff = shutil.which("ffmpeg")
    vid = os.path.join(td, "t.mp4")
    if not ff:
        print("  SKIP  F --post 真视频：本机无 ffmpeg，无法造样本（不影响其他用例）")
    else:
        subprocess.run([ff, "-y", "-f", "lavfi",
                        "-i", "testsrc=size=270x480:rate=24:duration=3",
                        "-pix_fmt", "yuv420p", vid],
                       capture_output=True, timeout=180)
        rc, out = _run_self(["--post", vid, "--log", os.path.join(td, "log.md")])
        rs = _results(out)
        case("F --post 真视频 → post 红并进 RESULT（红≥1）",
             bool(rs) and rs[0][0] >= 1, "红=%s" % (rs,))
        case("F2 第一处 RESULT == 末处（不许回显子脚本 RESULT）",
             len(rs) >= 1 and all(x == rs[-1] for x in rs), "序列=%s" % (rs,))

    print()
    if fail:
        print("SELFTEST %d/%d PASS  %d FAIL" % (ok, ok + fail, fail))
        return 1
    print("SELFTEST %d/%d PASS" % (ok, ok))
    return 0


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        sys.exit(2)
    # 解析 --post <video> / --log <路径>
    post_video, log_path, args = None, None, []
    i = 0
    while i < len(argv):
        if argv[i] == "--post" and i + 1 < len(argv):
            post_video = argv[i + 1]; i += 2
        elif argv[i] == "--log" and i + 1 < len(argv):
            log_path = argv[i + 1]; i += 2
        else:
            args.append(argv[i]); i += 1
    if not args and not post_video:
        print(__doc__)
        sys.exit(2)

    total_red = 0
    total_yellow = 0
    blocked_files = []
    skipped_files = []
    checked_files = 0

    for path in args:
        if not os.path.exists(path):
            print(f"== 跳过（文件不存在）: {path} ==")
            skipped_files.append(path)
            continue
        checked_files += 1

        print("=" * 64)
        print(f"一键体检: {path}")
        print("-" * 64)

        file_red = 0
        file_yellow = 0
        file_codes = set()      # 本文件触发的机检码（F 去重用）
        perf_out = ""
        is_seg = False

        # ★ 文件类型分流（2026-11-05 查漏补缺）
        # 纪律见 SKILL.md「⚠️ 跑对文件」：check_h3.py 只认【单段六段式】SEG 文件。
        # 合排稿（多段投喂稿 / 分镜+多段合排）丢进去会固定报一批「字段缺失/顺序错」
        # 的假红（实测《凤骨》EP01：12 红里 11 红来自这里）。
        # hook 每次改稿自动跑本脚本 → 假红被反复注入 → 真红被淹没（cry-wolf / 报警疲劳）。
        # 故合排稿跳过 check_h3，并明确打印（不静默），逐段稿行为完全不变。
        try:
            _raw = open(path, encoding="utf-8", errors="ignore").read()
        except Exception:
            _raw = ""
        seg_units = len(re.findall(r"detailed_description\s*:", _raw))
        multi_seg = seg_units > 1

        # ★ JSON 分镜表/台账分流（2026-11-06，接总控 stage 3' 的前提）
        # 白名单见 JSON_ONLY_CHECKERS；判据用扩展名 + JSON 结构特征，避免把
        # 以 { 开头的普通 md 误判。跳过必须打印（不静默），否则等于悄悄放松门禁。
        is_json_table = path.lower().endswith(".json") or (
            _raw.lstrip().startswith("{") and
            re.search(r'"(?:segments|shots|units|tier|status|状态准入)"\s*:', _raw))
        if is_json_table:
            print("  ⤵️  输入识别为 JSON 分镜表/台账 → 只跑 抽卡档位机检 + 状态准入机检"
                  "（文字层 8 件 + 爆款率不适用，跳过以防假红假黄）")

        # ★ 剧本层 vs 镜头层分流（2026-11-08 全技能体检抓到的真误杀）
        # `镜头机检.py` 只认四种分镜标记（A `### SEGxx-nn **机位**` / B `【镜N】`
        # / C markdown 镜表 / D 行首 `[Shot N]`）。factory 官方样例 ep01 用的是
        # 「[场景]：内景…」+「△ 特写：」的**单集剧本体例**，解析 0 镜 → L0 硬红。
        # 这不是稿子差，是分层错配：剧本层不写运镜，镜头层本就不该扫它。
        # 只在「明确是剧本体例 且 确实没有分镜标记」时 SKIP，其余稿一律照跑，
        # 避免把「自造格式的分镜稿」悄悄放过（呼应镜头机检 L0 自己的警告）。
        has_shotlist = bool(
            re.search(r"^###\s*SEG\d{2}-\d{2}", _raw, re.M) or
            re.search(r"【镜\d+】", _raw) or
            re.search(r"^\s*\[Shot\s*\d+\]", _raw, re.M | re.I) or
            (re.search(r"\|\s*(?:镜|镜号|镜头)[^|]*\|", _raw) and re.search(r"\|\s*机位", _raw)))
        is_factory_script = bool(
            re.search(r"^第【\d+】集|^\s*[\[【]场景[\]】]\s*[：:]", _raw, re.M))
        skip_lens_for_script = is_factory_script and not has_shotlist

        for script, desc, need_zero_yellow in CHECKERS:
            if is_json_table and script not in JSON_ONLY_CHECKERS:
                print(f"  ⏭️  {script:<14} JSON 分流跳过（该检查器按投喂稿 .md 写）")
                continue
            if script == "check_h3.py" and multi_seg:
                print(f"  ⏭️  {script:<14} 合排稿跳过（检出 {seg_units} 个六段式单元）→ 应逐段跑 SEGxx.md")
                continue
            # check_script.py 是【剧本检查器】，吃的是分集剧本；拿它扫多段投喂稿，
            # 会把稿子自带的统计表/改稿说明当正文（实测《一勺江山》EP01：2 红全是
            # 「合计」行里的"递"与用户反馈引文里的"生气"）。与 check_h3 同源，同法分流。
            if script == "check_script.py" and multi_seg:
                print(f"  ⏭️  {script:<14} 投喂稿跳过（剧本检查器不适用多段六段式稿）→ 剧本走 .md 原稿")
                continue
            if script == "镜头机检.py" and skip_lens_for_script:
                print(f"  ⏭️  {script:<14} 单集剧本体例跳过（无四种分镜标记，"
                      "L0「解析 0 镜」属分层错配非稿子缺陷）")
                print("     ⚠️ 镜头层本次未检：若你认定这是分镜稿，先补解析器再拿本脚本当交付证据")
                continue
            red, yellow, info = run_checker(script, path)
            if red is None:
                # 2026-11-12 修 BUG：原为 `print(...); continue` —— 红数不入账。
                # 「未找到脚本 / 输出格式变了 / 超时」三件事都会被静默放行，
                # 与 卡通画面门禁 / ref2va_slot_check 那两处同一族：
                # **校验不了的稿子算通过**。改成按红拦停（正常输入不会走到这里，
                # 实测空 md / JSON 表 / 真稿三样本均 0 次命中，故零影响）。
                print(f"  ❌ {script:<14} {desc:<22} → {info}（未完成校验，按红处理）")
                file_red += 1
                continue
            if script == "表演形机检.py":
                perf_out = info
            # 收集本文件触发的码（从输出里抠 P15 / B3 等，做 F 去重）
            for code in ("P15",):
                if re.search(rf"(?<![A-Za-z]){code}(?![A-Za-z])", info):
                    file_codes.add(code)
            flag = "✅" if red == 0 and (yellow == 0 or not need_zero_yellow) else (
                "⚠️" if red == 0 else "❌")
            print(f"  {flag} {script:<14} {desc:<22} 红灯 {red} · 黄灯 {yellow}")
            file_red += red
            file_yellow += yellow

        # A：质层（爆款率机检）—— SEG 文件自动跑，不再是 opt-in
        seg_txt = _raw  # 复用上面的读取，避免重复 IO 与两份文本不一致
        if not is_json_table and re.search(r"detailed_description\s*:", seg_txt):
            is_seg = True
            bred, byel, bout = run_baokuan(path)
            if bred is not None:
                for code in ("B1", "B2", "B3", "B4", "B5", "B6"):
                    if re.search(rf"(?<![A-Za-z]){code}(?![A-Za-z])", bout):
                        file_codes.add(code)
                # 2026-11-12 修 BUG：原旗标只看 byel（黄灯），爆款率出红花仍显示 ✅，
                # 与同屏「红灯 N」自相矛盾。与上面 11 件同一口径：有红必 ❌。
                _bf = "❌" if bred else ("✅" if byel == 0 else "⚠️")
                print(f"  {_bf} {'爆款率机检.py':<14} {'质层量化':<22} 红灯 {bred} · 黄灯 {byel}")
                file_red += bred
                file_yellow += byel

        # F：机检重复报去重 —— P15(观众须知缺/短) 与 B3(观众须知短) 同源，合并为一条
        if "P15" in file_codes and "B3" in file_codes:
            file_yellow = max(0, file_yellow - 1)
            print("  ↩️  观众须知相关告警已合并（P15/B3 同源，不重复计黄灯）")

        # 本文件累计推回总账
        total_red += file_red
        total_yellow += file_yellow

        print("-" * 64)
        if file_red == 0:
            print("  判定：✅ 通过（红灯 0；黄灯需逐条确认是否可接受）")
        else:
            print(f"  判定：❌ 阻塞（红灯 {file_red}）—— 修完必须重跑")
            blocked_files.append(path)
        print("=" * 64)

    # ---- 项目级顺序门禁：不接入口，但必须明确打印 SKIP ----
    # 维度不同：本脚本吃「单个文件」，顺序门禁吃「项目目录」；唯一 gate 命令是
    # `流水线.py <项目目录>`（Step 0' 目录分流，registry project_gates 已登记）。
    # 这里**不重复接第三个入口**（翻车库 156：登记/可达/拦停是三件事，
    # 但可达≠每个入口都要接一遍）。按总控 SKILL 硬规则
    # 「SKIP 必须打印理由与证据，绝不静默」，不跑也要明说 ——
    # 否则一键体检 0 红会被误读成「连工序层也过了」＝静默假绿。
    print("  ⏭️  项目级顺序门禁 SKIP：本次只判文字层，不代表「分场表 / 七层产物按序产生」已过。")
    print("     唯一 gate：python 流水线.py <项目目录>（Step 0' 自动分流，不要喂给本脚本）")

    # 2026-11-08 晚间回看：长度预算机检吃「合排 H3 稿」，不进文字层十件套。
    # 不跑也要明说 —— 否则 0 红会被误读成「连 7000 字符上限也过了」。
    print("  ⏭️  长度预算机检 SKIP：本次只判文字层，不代表「合排稿逐段 ≤7000 字符 / DD ≤500 词」已过。")
    print("     唯一 gate：python 流水线.py <合排稿.html>（Step 2.7' 自动分流）")

    print()
    print("=" * 64)
    # ★ 2026-11-08 全技能体检抓到的真 BUG：喂不存在的文件 → 全部跳过 →
    # 仍打印「🎉 全部通过，可交付」+ RESULT_RED=0。拼错路径也会被告知可交付，
    # 与总控「SKIP 必须打印理由 / SKIP ≠ PASS」硬规则正面冲突。
    # 修法：0 个有效输入判红拦停；部分跳过计入黄灯并在结论写明覆盖范围。
    if skipped_files:
        total_yellow += len(skipped_files)
        print("  ⚠️ %d 个输入文件不存在被跳过 → 计入黄灯（SKIP ≠ PASS）；"
              "本次仅覆盖 %d/%d 个文件" %
              (len(skipped_files), checked_files, len(args)))
        for s in skipped_files:
            print("     跳过：%s" % s)
    if checked_files == 0 and not post_video:
        print(f"总计：红灯 1 · 黄灯 {total_yellow}")
        print("RESULT_RED=1 RESULT_YELLOW=%d" % total_yellow)
        print("🚫 0 个有效输入：本次没有体检任何文件，禁止判「通过」。"
              "请核对文件名/路径后重跑。")
        sys.exit(1)
    if post_video:
        pr = post_check(post_video, log_path)
        total_red += pr
        if pr:
            print(f"🚫 生成后体检发现 {pr} 处红灯（文字层全绿也会被这里拦下）")
        print()
    print(f"总计：红灯 {total_red} · 黄灯 {total_yellow}")
    # ASCII 机器标记：hook/CI 只读这一行。
    # 中文正则在跨进程编码不一致时（子进程 GBK、父进程 UTF-8）会整段失效，
    # 曾导致「红灯 23 被判成全绿」的假绿事故，故必须有 ASCII 兜底。
    # 2026-11-12 修 BUG：post 汇总原在**本行之后**，于是 `RESULT_RED=0` 与
    # 最终退出码 1 互相矛盾；上游取第一处 RESULT（drama_runner.py / 发布前核查.py
    # 都是 re.search），会把「成片翻车」判成全绿。故 post 必须先跑再出这一行。
    print(f"RESULT_RED={total_red} RESULT_YELLOW={total_yellow}")
    if total_red == 0:
        if total_yellow:
            print(f"🎉 红灯清零，可交付（黄灯 {total_yellow} 条需逐条确认是否可接受；"
                  "顺序门禁 Y2 属安全侧、报黄不拦停）。")
        else:
            print("🎉 全部通过，可交付。")
        sys.exit(0)
    else:
        print("🚫 存在红灯，禁止交付。阻塞文件：")
        for f in blocked_files:
            print(f"   - {f}")
        sys.exit(1)


if __name__ == "__main__":
    # 2026-11-12：改 sys.exit(main())，让 --selftest 的返回码能传出去。
    # main() 正常路径全部内部 sys.exit，返回 None 的分支不存在，故行为不变。
    sys.exit(main())
