#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
_selftest.py —— 机检规则回归套件（常驻，改规则后必须跑）

原则（来自踩过的坑）：验证新规则必须先「脏输入命中」+「净输入不误报」，
否则就是假绿。本套件用临时副本造脏/净样本，断言每条规则：
    - 脏输入：期望的机检码必须出现在输出里
    - 净输入：该码必须不出现（防误报）

用法:
    python _selftest.py            # 跑全部规则回归
    python _selftest.py --quiet    # 只打印失败

退出码: 0 = 全过；1 = 有失败（方便接 CI / 改规则后自检）
"""

import io
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")

QUIET = "--quiet" in sys.argv

results = []


def run_script(name, args):
    try:
        r = subprocess.run([PY, os.path.join(HERE, name)] + args,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="ignore", timeout=180, env=ENV)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"__EXEC_FAIL__{e}"


def write_tmp(name, content):
    p = os.path.join(tempfile.gettempdir(), name)
    io.open(p, "w", encoding="utf-8").write(content)
    return p


def load_runner():
    """跨技能加载 short-drama-pipeline/scripts/drama_runner.py（回归 parse_result）。

    为什么跨技能：红/黄解析逻辑在总控里，改坏了这里最该先知道。
    """
    p = os.path.join(os.path.dirname(os.path.dirname(HERE)),
                     "short-drama-pipeline", "scripts", "drama_runner.py")
    if not os.path.isfile(p):
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location("drama_runner_ut", p)
    m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
    except Exception:
        return None
    return m


def check(name, cond, detail=""):
    results.append((name, cond, detail))
    if not QUIET or not cond:
        mark = "✅" if cond else "❌"
        print(f"  {mark} {name}" + (f"  ← {detail}" if (detail and not cond) else ""))


def code_fired(out, code):
    """只匹配「真的违规行」（🟡/🔴 + 码），不匹配摘要里的说明文字。"""
    return bool(re.search(r"[🟡🔴]\s*" + code + r"\b", out))


# ---------------- 样本脚手架 ----------------
SEG_TMPL = """# 测试剧 EP01 SEG01 官方H3六段式
# 观众须知: {vmk}
# 连贯性: 1
# 开场钩子: 1

subject_definitions:
- Subject 1: a student.

detailed_description:
{shots}

overall_soundscape:
silence.

non_diegetic_music:
none.
"""


def seg(vmk, shots, lock=""):
    body = SEG_TMPL.format(vmk=vmk, shots=shots)
    if lock:
        body = body.replace("detailed_description:\n",
                            "detailed_description:\n" + lock + "\n")
    return body


PROJECT_TMPL = """# 测试剧 立项包

### EP01 — 测试集一
{hook}

### EP02 — 测试集二
【钩子】L4 认知颠覆 —— 她从门缝里看见他在签字

### EP03 — 测试集三
【钩子】L3 选择 —— 他必须选跟谁走
"""


# ---------------- 测试用例 ----------------
def tests():
    print("回归套件 · 脏输入必须命中 / 净输入必须静默")
    print("-" * 60)

    # --- 反转边界 EB1：§18.10 第 3 条（脏命中 / 净静默 / 不双计） ---
    V = "观众必须知道这一段发生了什么重要的事"
    REV = "[Shot 1] A close-up of <Subject 1>; she says the sheet is a photocopy. [反转]"
    p_eb_dirty = write_tmp("st_eb1_dirty.md", seg(
        vmk=V, shots=REV + "\n[Shot 2] 空镜：走廊无人，灯灭了。"))
    p_eb_fade = write_tmp("st_eb1_fade.md", seg(
        vmk=V, shots=REV + "\n[Shot 2] Fade to black. The room goes quiet."))
    p_eb_env = write_tmp("st_eb1_env.md", seg(
        vmk=V, shots=REV + "\n[Shot 2] The corridor is empty. Cold light lies across the concrete."))
    p_eb_clean = write_tmp("st_eb1_clean.md", seg(
        vmk=V, shots=REV + "\n[Shot 2] At 00:03.400, the shot cuts to a medium close-up of "
                          "<Subject 2>; her chin comes up."))
    p_eb_answer = write_tmp("st_eb1_answer.md", seg(
        vmk=V, shots=REV + "\n[Shot 2] The blank paper lies flat under the lamp."))
    p_eb_none = write_tmp("st_eb1_none.md", seg(
        vmk=V, shots="[Shot 1] A close-up of her face.\n[Shot 2] 空镜：走廊。"))
    for label, p in (("空镜", p_eb_dirty), ("转场", p_eb_fade), ("环境总述", p_eb_env)):
        out = run_script("反转边界机检.py", [p])
        check("EB1 脏输入命中（反转后%s）" % label, code_fired(out, "EB1"), out[-220:])
    out = run_script("反转边界机检.py", [p_eb_clean])
    check("EB1 净输入静默（H3 常规换镜句不误报）", not code_fired(out, "EB1"), "误报 EB1")
    out = run_script("反转边界机检.py", [p_eb_answer])
    check("EB1 答案物件特写豁免（EBA 正解）", not code_fired(out, "EB1"), "误杀合法结算")
    out = run_script("反转边界机检.py", [p_eb_none])
    check("EB1 无反转点申报不报红", not code_fired(out, "EB1"), "无申报却报红")
    dup = len(re.findall(r"红灯\s*\d+\s*·\s*黄灯\s*\d+", run_script("反转边界机检.py", [p_eb_dirty])))
    check("EB1 单文件结果行不双计（一键体检累加用）", dup == 1, "命中 %d 次" % dup)

    # --- 抽卡档位 CC1–CC4：分镜成本预检（脏命中 / 净静默 / 真实误报 / 不双计） ---
    import json as _json
    def cc_json(tiers, trip=True):
        shots = []
        for t in tiers:
            sh = {"frame": "a close-up of <Subject 1>", "body": "She lifts the paper."}
            if t:
                sh["tier"] = t
            if t == "C" and trip:
                sh["triptych"] = True
            shots.append(sh)
        return _json.dumps({"segments": [{"no": 1, "shots": shots}]}, ensure_ascii=False)
    def cc_table(tiers):
        rows = ["# 分镜表", "", "| 镜号 | 内容 | 抽卡档位 | 三段式 |", "| --- | --- | --- | --- |"]
        for i, t in enumerate(tiers, 1):
            rows.append("| %02d | 她推开纸 | %s | %s |" % (i, t or "—", "是" if t == "C" else "—"))
        return "\n".join(rows) + "\n"
    p_cc_dirty = write_tmp("st_cc1_dirty.json", cc_json(["C"] * 5 + ["A"] * 5))
    p_cc_table = write_tmp("st_cc1_table.md", cc_table(["C"] * 5 + ["A"] * 5))
    for label, p in (("JSON", p_cc_dirty), ("md 表格", p_cc_table)):
        out = run_script("抽卡档位机检.py", [p])
        check("CC1 脏输入命中（%s C 类 50%%）" % label, code_fired(out, "CC1"), out[-220:])
    p_cc_clean = write_tmp("st_cc1_clean.json", cc_json(["C"] * 2 + ["A"] * 8))
    check("CC1 净输入静默（C 类 20% + 三段式齐全）",
          not code_fired(run_script("抽卡档位机检.py", [p_cc_clean]), "CC1"), "误报 CC1")
    p_cc_none = write_tmp("st_cc3_none.md", "# 分镜\n\n[Shot 1] She lifts the paper.\n[Shot 2] He nods.\n")
    check("CC3 零申报文戏不报码（不制造假黄）",
          not re.search(r"[🟡🔴]\s*CC\d", run_script("抽卡档位机检.py", [p_cc_none])), "假黄")
    p_cc_risk = write_tmp("st_cc3_risk.md", "# 分镜\n\n[Shot 1] 打斗与爆炸，剑气横扫千军万马。\n")
    out = run_script("抽卡档位机检.py", [p_cc_risk])
    check("CC3 零申报 + 高成本词命中且不报红",
          code_fired(out, "CC3") and not code_fired(out, "CC1"), out[-200:])
    p_cc_key = write_tmp("st_cc3_key.md", "# 分镜\n\n[Shot 1] Steel keys crash together; she lifts the card.\n")
    check("CC3 钥匙碰撞声不误报（EP03 实测）",
          not re.search(r"[🟡🔴]\s*CC\d", run_script("抽卡档位机检.py", [p_cc_key])), "误报")
    dup = len(re.findall(r"红灯\s*\d+\s*·\s*黄灯\s*\d+", run_script("抽卡档位机检.py", [p_cc_dirty])))
    check("CC 单文件结果行不双计（一键体检累加用）", dup == 1, "命中 %d 次" % dup)

    # --- 状态准入 SA1–SA4：§24.9 f/r/a 三闸门（脏命中 / 净静默 / 现成桥日志 / 跨文件） ---
    p_sa_dirty = write_tmp("st_sa1_dirty.md",
                           "[Shot 3] 状态准入: FAIL 校验: 未过\n[Shot 4] 继承: Shot 3\n")
    out = run_script("状态准入机检.py", [p_sa_dirty])
    check("SA1 脏输入命中（准入被拒仍被继承）", code_fired(out, "SA1"), out[-220:])
    p_sa_clean = write_tmp("st_sa1_clean.md",
                           "[Shot 3] 状态准入: PASS 校验: 通过\n[Shot 4] 继承: Shot 3\n")
    check("SA1 净输入静默（全 PASS 不误报）",
          not code_fired(run_script("状态准入机检.py", [p_sa_clean]), "SA1"), "误报 SA1")
    p_sa_none = write_tmp("st_sa_none.md",
                          "# 分镜\n\n[Shot 1] Steel keys crash together; she lifts the card.\n"
                          "[Shot 2] 首帧锚: 上段末帧截图，人物仍站在门边\n")
    check("SA 零申报静默跳过（真实稿不假红假黄）",
          not re.search(r"[🟡🔴]\s*SA\d", run_script("状态准入机检.py", [p_sa_none])), "假警")
    p_sa_bridge = write_tmp("st_sa_bridge.txt",
                            "  S3 尾帧 → S4 首帧 : SSIM=0.312  ❌ 断裂\n")
    check("SA1 直接吃 --check-bridge 断裂行（零新增字段）",
          code_fired(run_script("状态准入机检.py", [p_sa_bridge]), "SA1"), "未识别现成桥日志")
    p_sa_weak = write_tmp("st_sa_weak.txt",
                          "  S7 尾帧 → S8 首帧 : SSIM=0.52  ⚠️ 偏弱\n")
    check("SA4 SSIM 偏弱只给黄不判红",
          not code_fired(run_script("状态准入机检.py", [p_sa_weak]), "SA1"), "偏弱误判红")
    p_sa_prev = write_tmp("st_sa_prev.md", "[Shot 5] 状态准入: FAIL\n")
    p_sa_next = write_tmp("st_sa_next.md", "[Shot 6] 继承: Shot 5\n")
    check("SA1 跨文件状态对齐（上段拒 → 下段继承）",
          code_fired(run_script("状态准入机检.py", [p_sa_prev, p_sa_next]), "SA1"), "跨文件漏检")
    p_sa_anon_a = write_tmp("st_sa_anon_a.md", "状态准入: FAIL 校验: 未过\n")
    p_sa_anon_b = write_tmp("st_sa_anon_b.md", "首帧锚: 上段末帧截图，人物仍站在门边\n")
    check("SA1 整段级无编号跨文件（真实段缝形态）",
          code_fired(run_script("状态准入机检.py", [p_sa_anon_a, p_sa_anon_b]), "SA1"),
          "整段级漏检")
    dup = len(re.findall(r"红灯\s*\d+\s*·\s*黄灯\s*\d+",
                         run_script("状态准入机检.py", [p_sa_dirty])))
    check("SA 单文件结果行不双计（一键体检累加用）", dup == 1, "命中 %d 次" % dup)

    # --- 爆款率 B1：特写占比 ---
    p_b1_dirty = write_tmp("st_b1_dirty.md", seg(
        vmk="观众必须知道这一段发生了什么重要的事",
        shots="[Shot 1] A wide shot of the classroom.\n[Shot 2] The teacher writes on the board.\n[Shot 3] A full shot of the front row."))
    p_b1_clean = write_tmp("st_b1_clean.md", seg(
        vmk="观众必须知道这一段发生了什么重要的事",
        shots="[Shot 1] A close-up of her face; she blinks.\n[Shot 2] The teacher writes on the board.\n[Shot 3] A close-up of his hands trembling."))
    out = run_script("爆款率机检.py", [p_b1_dirty])
    check("B1 脏输入命中（0 特写）", code_fired(out, "B1"), out[-200:] if not code_fired(out, "B1") else "")
    out = run_script("爆款率机检.py", [p_b1_clean])
    check("B1 净输入静默（2/3 特写）", not code_fired(out, "B1"), "误报 B1")

    # --- 爆款率 B3：观众须知过短 ---
    p_b3_dirty = write_tmp("st_b3_dirty.md", seg(
        vmk="短",
        shots="[Shot 1] A close-up of her face.\n[Shot 2] He turns a pen.\n[Shot 3] A close-up of his hands."))
    p_b3_clean = write_tmp("st_b3_clean.md", seg(
        vmk="观众必须知道这一段钱磊因为没听见规则而付出了代价",
        shots="[Shot 1] A close-up of her face.\n[Shot 2] He turns a pen.\n[Shot 3] A close-up of his hands."))
    out = run_script("爆款率机检.py", [p_b3_dirty])
    check("B3 脏输入命中（须知<8字）", code_fired(out, "B3"), out[-200:] if not code_fired(out, "B3") else "")
    out = run_script("爆款率机检.py", [p_b3_clean])
    check("B3 净输入静默（须知足够长）", not code_fired(out, "B3"), "误报 B3")

    # --- 表演形 P11b：私有动作同质化 ---
    p_p11b_dirty = write_tmp("st_p11b_dirty.md", seg(
        vmk="观众必须知道这一段发生了什么重要的事",
        shots="[Shot 1] One student turns a pen while the teacher talks.\n[Shot 2] Another student turns a pen by the window.\n[Shot 3] A close-up of the board."))
    p_p11b_clean = write_tmp("st_p11b_clean.md", seg(
        vmk="观众必须知道这一段发生了什么重要的事",
        shots="[Shot 1] One student turns a pen while the teacher talks.\n[Shot 2] Another student picks at his nail by the window.\n[Shot 3] A close-up of the board."))
    out = run_script("表演形机检.py", [p_p11b_dirty])
    check("P11b 脏输入命中（两人都转笔）", code_fired(out, "P11b"), out[-200:] if not code_fired(out, "P11b") else "")
    out = run_script("表演形机检.py", [p_p11b_clean])
    check("P11b 净输入静默（动作各异）", not code_fired(out, "P11b"), "误报 P11b")

    # --- check_script F：解释性台词 ---
    p_f_dirty = write_tmp("st_f_dirty.md", "场一\n[Shot 1] 她站起来。\n苏昭说：「其实我不是不想帮你，因为我知道你难受。」\n")
    p_f_clean = write_tmp("st_f_clean.md", "场一\n[Shot 1] 她站起来。\n苏昭说：「我不想帮你。」\n")
    out = run_script("check_script.py", [p_f_dirty])
    check("F 脏输入命中（引号内『因为』）", "解释性台词" in out, out[-200:] if "解释性台词" not in out else "")
    out = run_script("check_script.py", [p_f_clean])
    check("F 净输入静默（无解释词）", "解释性台词" not in out, "误报 F")

    # --- 连贯性 C1：缺正向锁定句（连贯性只认 ```text 围栏块，故用围栏样本）---
    C1_TMPL = """# 测试剧 EP01 SEG01 官方H3六段式
# 观众须知: 观众必须知道这一段发生了什么重要的事
# 连贯性: 1

```text
subject_definitions:
- Subject 1: a student.

detailed_description:
[Shot 1] A close-up of her face.
[Shot 2] He turns a pen.
{lock}

overall_soundscape:
silence.

non_diegetic_music:
none.
```
"""
    p_c1_dirty = write_tmp("st_c1_dirty.md", C1_TMPL.format(lock=""))
    p_c1_clean = write_tmp("st_c1_clean.md", C1_TMPL.format(
        lock="continuity lock: same visual style and consistent facial features."))
    out = run_script("连贯性机检.py", [p_c1_dirty])
    check("C1 脏输入命中（无锁定句）", code_fired(out, "C1"), out[-200:] if not code_fired(out, "C1") else "")
    out = run_script("连贯性机检.py", [p_c1_clean])
    check("C1 净输入静默（有锁定句）", not code_fired(out, "C1"), "误报 C1")

    # --- 钩子 H1：缺等级 ---
    p_h1_dirty = write_tmp("st_h1_dirty.md", PROJECT_TMPL.format(
        hook="【钩子】认知颠覆 —— 她看见他在签字"))
    p_h1_clean = write_tmp("st_h1_clean.md", PROJECT_TMPL.format(
        hook="【钩子】L4 认知颠覆 —— 她从门缝里看见他在签字"))
    out = run_script("钩子机检.py", [p_h1_dirty])
    check("H1 脏输入命中（无 Lx 等级）", "H1" in out, out[-200:] if "H1" not in out else "")
    out = run_script("钩子机检.py", [p_h1_clean])
    check("H1 净输入静默（有 L4）", "H1" not in out, "误报 H1")

    # --- 一键体检 A+F：质层自动跑 + P15/B3 去重 ---
    # SEG 无观众须知声明（围栏块内）→ 表演形 P15 + 爆款率 B3 都应触发，去重后只计一次
    gate = """# 测试剧 EP01 SEG01 官方H3六段式
# 观众须知:
# 连贯性: 1

```text
subject_definitions:
- Subject 1: a student.

detailed_description:
[Shot 1] A close-up of her face; she blinks.
[Shot 2] He turns a pen.

overall_soundscape:
silence.

non_diegetic_music:
none.
```
"""
    p_gate = write_tmp("st_gate.md", gate)
    out = run_script("一键体检.py", [p_gate])
    check("一键体检 A：质层已自动跑（出现『爆款率机检』行）", "爆款率机检" in out,
          "质层没被自动调用")
    check("一键体检 F：观众须知同源告警已合并提示", "已合并" in out,
          out[-400:] if "已合并" not in out else "")

    # ================= G 组：统一入口「真分派」契约 =================
    # 收敛成聚合器后最容易出的错：入口跑通了、子机检没跑 → 假绿。
    H3_FULL = """# 测试剧 EP01 SEG01 官方H3六段式

```text
subject_definitions:
<Subject 1> is a student in a grey hoodie, short hair.
<Picture 1> is a classroom at dusk, empty desks.

summary:
[horror + suspense] A student waits alone after class.

retention_analysis:
fully_preserved

detailed_description:
The target video shows a quiet classroom at dusk. [Shot 1] At 00:00.000, a close-up of her face; she blinks once.
[Shot 2] At 00:02.500, she turns her head toward the door.

overall_soundscape:
a clock ticks, distant footsteps.

non_diegetic_music:
low drone.
```
"""
    p_full = write_tmp("st_g_full.md", H3_FULL)

    out = run_script("h3_content_check.py", [p_full])
    fanned = [n for n in ("镜头机检", "表演形机检", "内容密度机检",
                          "物理指涉机检", "节奏预算检查") if n in out]
    check("G1 h3_content_check 真分派子机检（≥4/5）", len(fanned) >= 4,
          f"只调到 {len(fanned)} 个：{fanned}")
    check("G2 h3_content_check 吐 RESULT 契约行",
          "RESULT_RED=" in out and "RESULT_YELLOW=" in out, out[-200:])

    out = run_script("script_check.py", [p_f_clean])
    check("G3 script_check 真分派子机检（check_script + 钩子）",
          "check_script" in out and "钩子机检" in out, out[-250:])
    check("G4 script_check 吐 RESULT 契约行", "RESULT_RED=" in out, out[-200:])

    out = run_script("continuity_check.py", [p_c1_clean, p_c1_clean])
    check("G5 continuity_check 双段不崩（无执行异常）",
          "__EXEC_FAIL__" not in out and "Traceback" not in out, out[-300:])
    check("G6 continuity_check 吐 RESULT 契约行", "RESULT_RED=" in out, out[-200:])

    # ================= P 组：parse_result 多源解析 =================
    runner = load_runner()
    if runner is None:
        check("P0 能加载 drama_runner（跨技能回归）", False, "找不到或导入失败")
    else:
        cases = [
            ("黄-only 不误判红", "红(必须修): 0  黄(建议修): 5\nRESULT_RED=0 RESULT_YELLOW=5", 0, (0, 5)),
            ("标准标记优先于中文摘要", "RESULT_RED=2 RESULT_YELLOW=3\n红灯 9 · 黄灯 9", 1, (2, 3)),
            ("FAIL=N / WARN=N 本地化", "汇总：FAIL=2  WARN=3  INFO=1", 1, (2, 3)),
            ("h3_lint 摘要格式（无等号）", "—— FAIL 0 ｜ WARN 3 ——", 0, (0, 3)),
            ("软信号预警不判红", "结论: 预警 —— 音量偏低", 1, (0, 1)),
            ("致命硬失败", "致命错误：文件损坏", 1, (1, 0)),
        ]
        for name, o, rc, exp in cases:
            got = runner.parse_result(o, rc)
            check("P %s" % name, got == exp, "得到 %s，期望 %s" % (got, exp))

        # ------- W 组：总控接线守卫（2026-11-06，防「双门禁断裂」复发） -------
        # 审计发现：一键体检只在 ai-director-craft 文档里被要求，总控 STAGES
        # 从不调用 → 近 5 轮新增机检在「按总控交付」这条路全部落空。
        # 文档承诺会漂移，静态守卫不会：谁删了那条 check，回归立刻红。
        gate = runner.STAGE_BY_ID.get("3" + chr(39))
        wired = bool(gate) and any("一键体检.py" in t[1] for t in gate["checks"])
        check("W1 总控 STAGES 含 stage 3' 且真调一键体检", wired,
              "断线！总控路线的新机检会全部落空" if not wired else "")
        try:
            import json as _json
            rp = os.path.join(os.path.dirname(os.path.dirname(HERE)),
                              "short-drama-pipeline", "registry.json")
            reg = _json.load(io.open(rp, encoding="utf-8"))
            mem = reg.get("bundles", [{}])[0].get("members", [])
            check("W2 registry 登记十件套成员（10 件）", len(mem) == 10,
                  "实为 %d" % len(mem))
        except Exception as e:
            check("W2 registry 登记十件套成员（10 件）", False, str(e))

        # ------- W3：跨技能口径防漂移（2026-11-06 裁定） -------
        # 台词／画幅／权威命名各有 ≥2 个入口在写「现行结论」，改完仍会漂回去。
        # 只断言两件事：唯一裁定源在；废弃短语没在现行约束区复活。
        # 历史原文（模板 / 规则 2 / 废弃表）允许保留，故按「节」取片段而非全文扫。
        _skills = os.path.dirname(os.path.dirname(HERE))

        def _doc(rel):
            try:
                return io.open(os.path.join(_skills, rel), encoding="utf-8").read()
            except Exception:
                return ""

        matrix = _doc(os.path.join("short-drama-pipeline", "references", "规则归属矩阵.md"))
        check("W3 唯一裁定源 §六 含台词/画幅/权威三条",
              all(k in matrix for k in ("6.1 台词", "6.2 画幅", "6.3 权威命名")),
              "裁定源缺失 → 各入口又会各自复述")

        mm = _doc(os.path.join("minimax", "SKILL.md"))
        constr = mm.split("### 实操约束", 1)[-1].split("### 单段模板", 1)[0]
        check("W3 minimax 现行约束区台词分层生效",
              "按镜拆" in constr and "45–70" in constr
              and "后期统一录制对齐" not in constr
              and "合并进 `detailed_description`" not in constr,
              "旧「合并入同块 / 后期录制」口径复活")

        spec = _doc(os.path.join("ai-director-craft", "references", "H3台词与声音规范.md"))
        check("W3 台词规范规则2 标作废、§五歧义行已修",
              "已于 2026-11-04 作废" in spec and "不在废弃范围" in spec,
              "「≤50 字」会重新变成砍台词依据")

        forest = _doc(os.path.join("forest-laoli-h3", "SKILL.md"))
        check("W3 forest 画幅契约已收紧",
              "项目契约" in forest and "推荐档，不是死锁" not in forest
              and "先验成本低，不是硬约束" not in forest
              and "16:9 也实测可以" not in forest,
              "「推荐档不是硬约束」复活＝自行切横屏开缝")

        pipe = _doc(os.path.join("short-drama-pipeline", "SKILL.md"))
        check("W3 权威三层分名、stage 2' 不再称机检唯一权威",
              "顺序权威" in pipe and "机检唯一权威" not in pipe,
              "双唯一权威复发")

        # ------- W4：入库可达性 + 分场施工图单一真相源（2026-11-08 二次归整） -------
        # 同一件事曾有三种说法：模板自称「唯一执行权威」，factory Step 2.5 与 SCOPE
        # 却把 forest/script-layer.md 并列成权威 → 双源漂移只是时间问题。
        # 另有两类「等于没入库」：新文档没进 INDEX（唯一地图）＝按图找不到；
        # 日常入口不跑也不打印 SKIP ＝ 0 红被误读成工序层也过了（静默假绿）。
        # 文档承诺会漂移，静态守卫不会：下面四条谁改坏，回归立刻红。
        tpl = _doc(os.path.join("ai-director-craft", "references", "分场分段表模板.md"))
        fac = _doc(os.path.join("short-drama-factory", "SKILL.md"))
        scope = _doc(os.path.join("short-drama-pipeline", "SCOPE.md"))
        layer = _doc(os.path.join("forest-laoli-h3", "references", "script-layer.md"))
        idx = _doc(os.path.join("ai-director-craft", "references", "INDEX.md"))
        yj = _doc(os.path.join("ai-director-craft", "scripts", "一键体检.py"))
        check("W4 分场模板是唯一执行权威（四处口径一致）",
              "唯一执行权威" in tpl and "唯一执行权威" in fac
              and "唯一执行权威" in scope and "权威降权" in layer,
              "双源复发：某处又把 script-layer.md 列成执行依据")
        check("W4 factory Step 2.5 与 SCOPE 都指向主链模板",
              "分场分段表模板.md" in fac and "分场分段表模板.md" in scope,
              "权威指回主链读不到的补充层 → 权威悬空复发")
        check("W4 三份新资产已登记进 INDEX（唯一地图）",
              all(k in idx for k in ("分场分段表模板.md",
                                     "续学五十五_脚本行级写法",
                                     "续学五十六_如何写脚本",
                                     "流程顺序机检.py")),
              "文件在、SKILL 指针在，但按唯一地图找不到 ＝ 等于没入库")
        check("W4 一键体检未跑顺序门禁时明确打印 SKIP（且不另造入口）",
              "项目级顺序门禁 SKIP" in yj and "流水线.py" in yj
              and "--project" not in yj,
              "静默假绿复发，或又接了第三个重复入口（翻车库 156）")


    # ------- W5：新建闸门必须可达（2026-11-08 晚间回看接线） -------
    # 同一天第二次「门禁不可达」：闸门 21:59 造出、22:28 交付稿带 19 个 RED
    # 落地，汇总却记 0 红 0 黄 OK（绿灯来自别的检查器）。
    # 文档承诺会漂移，静态守卫不会：锁四件 —— canonical 在技能内 / registry 登记 /
    # 唯一 gate 真调且汇总留痕 / 另一入口明说 SKIP。
    _skills5 = os.path.dirname(os.path.dirname(HERE))
    def _read5(p):
        try:
            return io.open(p, encoding="utf-8", errors="ignore").read()
        except Exception:
            return ""
    gate5 = _read5(os.path.join(_skills5, "ai-director-craft", "scripts", "长度预算机检.py"))
    pipe5 = _read5(os.path.join(HERE, "流水线.py"))
    yj5 = _read5(os.path.join(HERE, "一键体检.py"))
    reg5 = _read5(os.path.join(_skills5, "short-drama-pipeline", "registry.json"))
    check("W5 长度预算闸门 canonical 在技能内且守住 7000 上限",
          "LIMIT_CHARS = 7000" in gate5 and "RESULT_RED" in gate5,
          "闸门退回项目目录 = 换项目就断线")
    # ⚠️ 2026-11-09 第 51 轮修：旧版把版本号写死成 "2026-11-09a"，
    #    本轮正常升版到 b 就误报红 —— **判据锁了易变内容，不是锁结构**。
    #    版本号每次入库必变，锁死它 = 每轮都要记得回来改断言（本轮就漏了）。
    #    正解：锁「字段存在 + 格式合法（YYYY-MM-DD + 可选序号）」，
    #    具体推进由 W8 检查 note 里的轮次标记，两边都不放宽成任意字符串。
    check("W5 registry 已登记长度预算机检",
          '"scripts/长度预算机检.py"' in reg5
          and re.search(r'"registry_version":\s*"\d{4}-\d{2}-\d{2}[a-z]?"', reg5) is not None,
          "磁盘上有、注册表没有 = route.py --check 的假绿；版本字段缺失/格式非法同样判红")
    check("W5 唯一 gate 真调且汇总留痕",
          "step_length_budget" in pipe5 and 'run("长度预算机检.py"' in pipe5
          and "长度预算机检：红灯" in pipe5,
          "接线断了 / 汇总日志不会出现「长度预算」一行")
    check("W5 一键体检未跑该闸门时明确打印 SKIP 且不另造入口",
          "长度预算机检 SKIP" in yj5 and "流水线.py" in yj5,
          "静默假绿复发（翻车库 155/156）")

    # ------- W6：全技能体检 + 本轮四处真修复（2026-11-08 第四十九轮） -------
    # 元短板：一堆单点检查器，却没有一个入口定期查「技能库本身」→
    # 上一轮刚补过 INDEX，这轮又漏登记 11 篇；裸命令悬空藏了很久。
    # 文档承诺会漂移，静态守卫不会。
    sh6 = _read5(os.path.join(_skills5, "skill_health.py"))
    yj6 = _read5(os.path.join(HERE, "一键体检.py"))
    idx6 = _read5(os.path.join(_skills5, "ai-director-craft", "references", "INDEX.md"))
    sg6 = _read5(os.path.join(_skills5, "h3-shot-detail", "scripts", "skeleton_guard.py"))
    rpc6 = _read5(os.path.join(_skills5, "role-prompt-craft", "SKILL.md"))
    check("W6 全技能体检器在 skills 根且 H1~H11 齐全",
          os.path.exists(os.path.join(_skills5, "skill_health.py"))
          and all(("def h%d_" % i) in sh6 for i in range(1, 12)),
          "跨技能元守卫被删 / 被塞进单技能目录 / 缺检查项")
    check("W6 一键体检 0 有效输入判红（拼错路径不许报可交付）",
          "0 个有效输入" in yj6 and "skipped_files" in yj6
          and "禁止判「通过」" in yj6,
          "静默假绿复发：跳过全部文件仍打印🎉全部通过")
    check("W6 剧本层/镜头层分流在（factory 稿不再被 L0 误杀）",
          "skip_lens_for_script" in yj6 and "单集剧本体例跳过" in yj6,
          "分层错配复发：剧本稿被镜头机检解析 0 镜判红")
    check("W6 INDEX 已登记体检器且写明覆盖率机检",
          "skill_health.py" in idx6 and "覆盖率机检" in idx6,
          "新资产没进唯一地图 ＝ 按图找不到 ＝ 等于没入库")
    check("W6 骨架门禁有 --selftest 且四态双向验证",
          "def selftest():" in sg6 and "词表退化会漏" in sg6 and "还原抓得回" in sg6,
          "66 处判据的核心门禁改坏了没人报警")
    # W6′（2026-11-10 升级）：原判据绑死「项目级 / cwd=WS / 别在技能目录里跑裸命令」四个措辞，
    # 只认「外挂＋写全路径」这一种解法；收编自包含后措辞合法消失 → 判据过期假红（99/100）。
    # 改判不变量：硬门命令指向的脚本真实存在 + 脚本 __file__ 自包含 + 4 份 canonical 在位
    # + sync_assets 活跃链不再 cwd=WS。灵敏度：退回硬编码绝对路径即红；特异性：注释提工作区不算。
    _rpcw = os.path.join(_skills5, "role-prompt-craft")
    _crd6 = _read5(os.path.join(_rpcw, "scripts", "check_role_diff.py"))
    _syn6 = _read5(os.path.join(_rpcw, "scripts", "sync_assets.py"))
    _base6 = [l.strip() for l in _crd6.split("\n") if l.strip().startswith("BASE =")]
    check("W6 role-prompt-craft 硬门脚本自包含且文档指向真实文件",
          "python scripts/check_role_diff.py" in rpc6
          and len(_base6) == 1 and "__file__" in _base6[0] and "2026-11-05" not in _base6[0]
          and all(os.path.exists(os.path.join(_rpcw, "references", n)) for n in
                  ("角色提示词库.md", "角色提示词_3D国漫四视图词族.md",
                   "古风设定卡_基准卡.md", "角色提示词_base版.md"))
          and "cwd=str(script.parent)" in _syn6,
          "交付前硬门又指向技能内不存在的裸命令 / 脚本又硬编码外部工作区（换项目即断）")

    # ------- W7：接线拓扑守卫 + 库级元守卫真接进流水线（2026-11-09 第五十轮） -------
    # 元短板：12 个技能各自全绿，却没人查「它们有没有被接起来、各管哪一段」——
    # FOLDERS 有 0.5/0' 目录但 STAGES 没阶段；skill_health.py 造出来后没 hook；
    # 46 个门禁型脚本里 20 个没进注册表。文档承诺会漂移，静态守卫不会。
    import json as _json7
    _sp7 = os.path.join(_skills5, "short-drama-pipeline", "scripts")
    wg7 = _read5(os.path.join(_sp7, "接线覆盖机检.py"))
    rn7 = _read5(os.path.join(_sp7, "drama_runner.py"))
    sh7 = _read5(os.path.join(_skills5, "skill_health.py"))
    pp7 = _read5(os.path.join(HERE, "流水线.py"))
    idx7 = _read5(os.path.join(_skills5, "ai-director-craft", "references", "INDEX.md"))
    try:
        reg7 = _json7.loads(reg5)
    except Exception:
        reg7 = {}
    check("W7 接线覆盖守卫 K0~K8 + 双向自检齐全",
          all(x in wg7 for x in ("def scan(", "[K0]", "[K8]", "def selftest(",
                                 "RESULT_SELFTEST", "EXEC_CHAINS")),
          "守卫被删 / 判据被削 / 把 registry 声明当真调用")
    check("W7 流水线 Step -1 真调两个库级元守卫",
          all(x in pp7 for x in ('run_root("skill_health.py"',
                                 'run_skill("short-drama-pipeline", "接线覆盖机检.py"',
                                 "def step_meta_guard(")),
          "元守卫又变成『造出来没人调』（上一轮挂账）")
    check("W7 drama_runner 补齐 0.5 / 0' 且 self-test 真调守卫",
          all(x in rn7 for x in ('"id": "0.5"', '"id": "0\'"',
                                 "接线覆盖机检.py", "跨技能接线覆盖率")),
          "扒剧/诊断两轨又变空目录；或 registry 写了 called_by 却没真调")
    check("W7 registry 职责表 / 两链分工 / 元守卫登记齐全",
          all(k in reg7 for k in ("chains", "meta_gates", "manual_gates",
                                  "standalone_allow_cap", "role_policy"))
          and all("check_roles" in sk and sk["check_roles"]
                  for sk in reg7.get("skills", [])),
          "「各司其职」只在文档里，机器读不到")
    check("W7 H11 已知冲突台账锁死（4 条，不静默长大）",
          "def h11_known_conflict_ledger" in sh7 and "KNOWN_CONFLICT_CAP = 4" in sh7
          and "H11 已知冲突台账" in sh7,
          "4 条真冲突又被永久挂黄洗成背景噪音，或白名单被放开")
    check("W7 按需门禁未给参数时明确 SKIP ≠ 通过",
          "Step · 按需门禁 SKIP" in pp7 and "SKIP ≠ 通过" in pp7,
          "没跑被包装成通过（翻车库 155/156 同型）")
    check("W7 新资产已进 INDEX 唯一地图",
          "接线覆盖机检.py" in idx7,
          "新守卫没进唯一地图 ＝ 按图找不到 ＝ 等于没入库")
    try:
        r7 = subprocess.run([PY, os.path.join(_sp7, "接线覆盖机检.py")],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="ignore", timeout=180, env=ENV)
        o7 = (r7.stdout or "") + (r7.stderr or "")
        check("W7 接线守卫实跑 0 红 0 黄",
              "RESULT_RED=0" in o7 and "RESULT_YELLOW=0" in o7, o7[-300:])
    except Exception as _e7:
        check("W7 接线守卫实跑 0 红 0 黄", False, str(_e7))

    # 元规则「断言只锁常量」：按需门禁签名会随接线增加参数而变，
    # 只锁「参数名在签名里」，不锁整串签名（第 53 轮 manju 提炼，2026-11-10 落地）。
    def _ondemand_params(text):
        m = re.search(r'def\s+step_ondemand_gates\s*\(([^)]*)\)', text, re.S)
        return m.group(1) if m else ""

    # ------- W8：第 51 轮追看驱动层 + 冲突收编（2026-11-09） -------
    # 元短板：库里四层判据全在查「稿子本身」，只有一句人眼自问在查「观众为什么继续看」；
    # 翻车实证库第 1985 行挂账「没有任何一条机检查受众此刻在预测什么」。
    # 另有 1 个真冲突（潜台词「最高级」vs「短剧不猜谜」）两套相反指令同时挂在库里。
    ref8 = os.path.join(_skills5, "ai-director-craft", "references")
    doc8 = _read5(os.path.join(ref8, "追看驱动与场景战术_通用规则.md"))
    tpl8 = _read5(os.path.join(ref8, "追看驱动卡模板.md"))
    pc8 = _read5(os.path.join(HERE, "追看驱动机检.py"))
    gw8 = _read5(os.path.join(ref8, "剧本脚本通用写法_通用规则.md"))
    kj8 = _read5(os.path.join(ref8, "快节奏大众向创作总则.md"))
    zw8 = _read5(os.path.join(ref8, "抓人五要素.md"))
    check("W8 两份新文档进唯一地图且卡字段权威齐全",
          all(x in idx7 for x in ("追看驱动与场景战术_通用规则.md", "追看驱动卡模板.md"))
          and all(x in tpl8 for x in ("【大期待】", "【小期待】", "【观众问题】",
                                      "【信息差】", "【钩子】", "【计划】")),
          "新卡没登记 / 六字段缺一 = 设计层悬空")
    check("W8 冲突收编三条旧文档指针都在（防两套相反说法复发）",
          "§5.1" in doc8 and "直接计划＝短剧默认" in gw8
          and "快 = 单位时间的价值位移多" in kj8
          and "立项方向" in zw8 and "三元四模型" in zw8,
          "真冲突没收编：潜台词／快节奏／信息差又变回各说各话")
    check("W8 P1–P8 齐 + P7 真把受众预测做成字段 + 0 有效输入判红",
          all(("[P%d]" % i) in pc8 for i in range(1, 9))
          and "PREDICT_WORDS" in pc8 and "0 有效输入" in pc8
          and "CLOSED_WORDS" in pc8,
          "挂账缺口没闭环，或 P8 被改成 SKIP 当 PASS")
    check("W8 registry 版本合法且 note 记了第 51 轮（可追溯，不锁具体值）",
          re.search(r'"registry_version":\s*"\d{4}-\d{2}-\d{2}[a-z]?"', reg5) is not None
          and "第五十一轮网学" in reg5 and "追看驱动机检.py" in reg5,
          "版本字段被删 / 轮次标记没写进 note = 入库无痕迹")
    check("W8 --expect 真接进按需门禁且 registry 标 ondemand",
          all(x in pp7 for x in ("--expect", 'run("追看驱动机检.py"'))
          and "expect=None" in _ondemand_params(pp7)
          and any(sk.get("dir") == "ai-director-craft"
                  and sk.get("check_roles", {}).get("scripts/追看驱动机检.py") == "ondemand"
                  for sk in reg7.get("skills", [])),
          "只写文档没接线，或误塞默认 gate 把存量回归打红")
    try:
        r8 = subprocess.run([PY, os.path.join(HERE, "追看驱动机检.py"), "--selftest"],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="ignore", timeout=120, env=ENV)
        o8 = (r8.stdout or "") + (r8.stderr or "")
        check("W8 追看驱动机检实跑 19/19（三种极性退化→还原）",
              "自检 19/19 通过" in o8 and "RESULT_SELFTEST=PASS" in o8,
              o8[-300:])
    except Exception as _e8:
        check("W8 追看驱动机检实跑 19/19（三种极性退化→还原）", False, str(_e8))

    # ------- W9：第 52 轮 反转质量/画面质感/群像各自算盘 + 冲突审查（2026-11-09） -------
    # 元短板：库里反转只有「轮换矩阵 A~I(结构层)」+「反转后第一镜别空镜(镜头层)」，
    # 没有「反转真不真」的质量判据；画面质感只有分镜层(特写占比/群戏占比)，
    # 没有剧本文字层「用文字造细腻画面」；群像只有分镜层 R12(≥2 种反应)，
    # 没有「每个角色带独立隐藏动机」的上游原则 + 剧本 prose 层拆群体笼统反应。
    ref9 = os.path.join(_skills5, "ai-director-craft", "references")
    doc9 = _read5(os.path.join(ref9, "人物灵魂与画面质感_通用规则.md"))
    tpl9 = _read5(os.path.join(ref9, "人物灵魂卡模板.md"))
    sl9 = _read5(os.path.join(HERE, "人物灵魂与质感机检.py"))
    perf9 = _read5(os.path.join(ref9, "表演细节层.md"))
    rev9 = _read5(os.path.join(_skills5, "ai-director-craft", "scripts", "流水线.py"))
    check("W9 两份新文档进唯一地图（INDEX ≥140 篇口径，随收编递增）",
          all(x in idx7 for x in ("人物灵魂与画面质感_通用规则.md", "人物灵魂卡模板.md"))
          and "篇含本索引" in idx7,
          "新文档没进唯一地图 ＝ 按图找不到 ＝ 等于没入库")
    check("W9 冲突审查 0 真冲突（分层/互补，不重造）",
          "0 真冲突" in doc9
          and "同物三维" in doc9 and "互补词族" in doc9
          and "剧本 prose 层延伸" in doc9,
          "又把同名判据当重复，或没写明层级直接删")
    check("W9 反转质量 R1/R2 与画面质感 V1 与群像 G1 齐全 + 极性纪律写明",
          all(x in sl9 for x in ("REVEAL_TELL", "FORESHADOW_MARK", "EMO_ADV",
                                 "EMO_ADJ", "GROUP_LEAD", "INDIV_MARK"))
          and "R1 反转提示词禁令" in sl9 and "R2 反转须有前置伏笔" in sl9
          and "V1 情绪形容词直述" in sl9 and "G1 群像笼统反应" in sl9
          and "正向（命中即报" in sl9 and "反向（必需字段" in sl9,
          "四判据缺一 或 极性纪律没写（退化测试会假绿）")
    check("W9 --soul 真接进按需门禁 + 不进默认 gate（registry ondemand）",
          all(x in rev9 for x in ("--soul", 'run("人物灵魂与质感机检.py"'))
          and "soul=None" in _ondemand_params(rev9)
          and any(sk.get("dir") == "ai-director-craft"
                  and sk.get("check_roles", {}).get("scripts/人物灵魂与质感机检.py") == "ondemand"
                  for sk in reg7.get("skills", [])),
          "只写文档没接线，或误塞默认 gate 把存量回归打红")
    check("W9 与表演细节层 D/E 互补（不重叠词族）",
          "规则 E" in perf9 and "黑名单" in perf9
          and "E 管" in doc9 and "V1 管" in doc9 and "互补词族" in doc9,
          "V1 与规则 D/E 词族打架，或判据自我矛盾")
    guard9 = _read5(os.path.join(ref9, "生成前强制卡.md"))
    check("W9 第52轮已融进权威卡与视频层（C5 必答 + 去AI味桥接，不腐坏）",
          "人物灵魂与画面质感" in guard9 and "人物灵魂卡模板" in guard9 and "C5" in guard9
          and "去AI味_人物灵魂.md" in doc9 and "视频生成层" in doc9
          and "用在哪" in tpl9,
          "桥接断掉＝按权威卡/路由找不到剧本层规则＝等于没融入")
    try:
        r9 = subprocess.run([PY, os.path.join(HERE, "人物灵魂与质感机检.py"), "--selftest"],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="ignore", timeout=120, env=ENV)
        o9 = (r9.stdout or "") + (r9.stderr or "")
        check("W9 人物灵魂与质感机检实跑 16/16（三种极性退化→还原，无 ❌）",
              r9.returncode == 0 and "自检完成" in o9 and "❌" not in o9, o9[-400:])
    except Exception as _e9:
        check("W9 人物灵魂与质感机检实跑 16/16（三种极性退化→还原，无 ❌）", False, str(_e9))

    # ------- W10 组：manju 补强收编（第 53 轮工作区 · 2026-11-10） -------
    mdir = os.path.join(ref9, "manju补强")
    m_readme = _read5(os.path.join(mdir, "README.md")) if os.path.isdir(mdir) else ""
    m_files = ["crowd-behavior-direction.md", "blocking-direction.md",
               "dialogue-naturalization.md", "故事板七态与出口帧_精要.md",
               "台词零擅删契约_精要.md"]
    m_missing = [f for f in m_files if not os.path.isfile(os.path.join(mdir, f))]
    check("W10 manju补强 6 文件落盘且 README 带来源与冲突审查",
          not m_missing and "V7.5.0-SLIM" in m_readme and "冲突审查" in m_readme and "0 真冲突" in m_readme,
          "缺文件: %s 或 README 来源/冲突结论缺失" % m_missing)
    idx10 = _read5(os.path.join(ref9, "INDEX.md"))
    check("W10 INDEX 登记 manju补强 且头部计数口径在（漏登记=等于没入库）",
          "manju补强" in idx10 and "篇含本索引" in idx10,
          "INDEX 未登记 manju补强 或计数行丢失")
    check("W10 台词零擅删契约与既有规则同向（不与铁律打架）",
          "用户财产" in _read5(os.path.join(mdir, "台词零擅删契约_精要.md"))
          and "帧桥接续" in _read5(os.path.join(mdir, "故事板七态与出口帧_精要.md")),
          "契约措辞或帧桥桥接断掉")
    try:
        r10 = subprocess.run([PY, os.path.join(HERE, "台词零丢失机检.py"), "--self-test"],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="ignore", timeout=120, env=ENV)
        o10 = (r10.stdout or "") + (r10.stderr or "")
        check("W10 台词零丢失机检实跑 self-test PASSED（双向断言：假红/假绿都断）",
              r10.returncode == 0 and "PASSED" in o10, o10[-400:])
    except Exception as _e10:
        check("W10 台词零丢失机检实跑 self-test PASSED（双向断言：假红/假绿都断）", False, str(_e10))

    # ------- W11 组：h3-skills-bundle 收编（第 53 轮工作区 · 2026-11-10） -------
    hdir = os.path.join(ref9, "h3补强")
    h_readme = _read5(os.path.join(hdir, "README.md")) if os.path.isdir(hdir) else ""
    h_files = ["multi-shot-rhythm.md", "rules-and-pitfalls.md", "tri-view-sheet.md",
               "punchy-narrative.md", "diagnosis-layers.md", "comfyui运行核对_精要.md"]
    h_missing = [f for f in h_files if not os.path.isfile(os.path.join(hdir, f))]
    check("W11 h3补强 核心文件落盘且 README 带来源/冲突审查/不抄清单",
          not h_missing and "h3-skills-bundle" in h_readme and "冲突审查" in h_readme
          and "不抄清单" in h_readme and "prompt-skeleton" in h_readme,
          "缺文件: %s 或 README 来源/冲突/不抄理由缺失" % h_missing)
    check("W11 comfyui 精要不与 model_matrix 抢权威（真冲突已裁的证据）",
          "model_matrix" in _read5(os.path.join(hdir, "comfyui运行核对_精要.md"))
          and "17k+5" in _read5(os.path.join(hdir, "comfyui运行核对_精要.md")),
          "精要未声明 model_matrix 权威或帧数网格丢失")
    idx11 = _read5(os.path.join(ref9, "INDEX.md"))
    check("W11 INDEX 登记 h3补强 且不反引子目录文件名（防 H5 幽灵）",
          "h3补强" in idx11 and "篇含本索引" in idx11
          and "`multi-shot-rhythm.md`" not in idx11 and "`tri-view-sheet.md`" not in idx11,
          "INDEX 未登记 h3补强 或计数行丢失或子目录文件名被反引提及")
    mat11 = _read5(os.path.join(ref9, "..", "..", "short-drama-pipeline", "references", "规则归属矩阵.md"))
    check("W11 归属矩阵 §6.4 在（h3补强=认知参考层不出规则码；编排包不装）",
          "6.4" in mat11 and "不出规则码" in mat11 and "整包不装" in mat11,
          "归属矩阵 §6.4 缺失或裁定措辞丢失")

    # ------- W12：全库盘点接线（2026-11-10 · 造了没接收口） -------
    # 元短板：registry 标了 ondemand ≠ 有调用入口。第 53 轮收编的台词零丢失机检
    # 和第 N 轮的表演门禁都「登记了但流水线调不到」＝半接线，按图找不到也等于没入库。
    pipe12 = _read5(os.path.join(HERE, "流水线.py"))
    act12 = _read5(os.path.join(HERE, "表演门禁.py"))
    line12 = _read5(os.path.join(HERE, "台词零丢失机检.py"))
    # 2026-12-18 第439轮：机检脚本总表已从 SKILL.md 拆到 references/机检脚本总表.md（SKILL 114k→72k 瘦身）；
    # W12 管的是"表里别推废弃别名"，故两处合并读，判据意图不变。
    skill12 = _read5(os.path.join(_skills5, "ai-director-craft", "SKILL.md")) + "\n" + _read5(
        os.path.join(_skills5, "ai-director-craft", "references", "机检脚本总表.md"))
    comfy12 = _read5(os.path.join(_skills5, "comfyui-run", "SKILL.md"))
    route12 = _read5(os.path.join(_skills5, "short-drama-pipeline", "references", "技能全景与流水线路由表.md"))
    idx12 = _read5(os.path.join(ref9, "INDEX.md"))
    check("W12 --act / --lines 真接进按需门禁（含签名、run 调用、SKIP 七门）",
          all(x in pipe12 for x in ("--act", "--lines", 'run("表演门禁.py"',
                                    'run("台词零丢失机检.py"', "SKIP ≠ 通过"))
          and "act=None" in _ondemand_params(pipe12)
          and "lines=None" in _ondemand_params(pipe12)
          and "未给 --feed-check / --drive / --role / --expect / --soul / --act / --lines" in pipe12,
          "两门又退回只登记不接线的半接线状态")
    check("W12 --lines 缺一参数 fail-closed（不许静默当文件吞掉）",
          "[FAIL] --lines 必须成对给两个文件" in pipe12 and "return 2" in pipe12,
          "少给一个参数会变成静默放行")
    check("W12 两门输出标准 RESULT_ 行（弱匹配=黄不被误算成红）",
          "RESULT_RED=%d RESULT_YELLOW=%d" in act12
          and "RESULT_RED=%d RESULT_YELLOW=%d" in line12,
          "只靠退出码会让弱匹配黄被当 1 红，统计失真")
    check("W12 两门仍是 ondemand（没被误塞默认内容 gate）",
          all(any(sk.get("dir") == "ai-director-craft"
                  and sk.get("check_roles", {}).get("scripts/" + n) == "ondemand"
                  for sk in reg7.get("skills", []))
              for n in ("表演门禁.py", "台词零丢失机检.py")),
          "误进默认 gate 会打爆存量回归")
    check("W12 按需工具入口表 §八 + 已接线三条件在（造了没接有唯一入口）",
          "## 八、按需工具入口表" in route12 and "8.3" in route12
          and "半接线" in route12 and "minimax_video.py" in route12,
          "14 个人工工具又变成按图找不到")
    check("W12 零引用文档接线（资源生命周期纪律 / 资产出图词）",
          "资源生命周期纪律.md" in comfy12 and "资产出图词/" in idx12,
          "写了没人找得到，或子目录登记被改没")
    check("W12 stale 双权威已消：SKILL 机检总表指向唯一权威 check_h3.py",
          "`scripts/check_h3.py`" in skill12 and "已废弃别名" in skill12
          and "推荐经 `h3_body_check.py` 调用" not in skill12,
          "又让 AI 去跑已废弃别名 = 第二套 H3 校验权威")
    check("W12 断言只锁常量（W8/W9 不再锁整串签名）",
          "def _ondemand_params" in _read5(os.path.join(HERE, "_selftest.py"))
          and "expect=None" in _ondemand_params(pipe12)
          and "soul=None" in _ondemand_params(pipe12),
          "签名一加参数就翻车（第 53 轮提炼的元规则没落地）")

    # ------- J 组：一键体检 JSON 分流（接线前提） -------
    # 未分流时 EP03 分镜表：镜头机检假红 1 + check_script 把 JSON 键当正文假黄 35。
    # 分流只跑 CC/SA 两件；脏 JSON 仍须报红，防止分流把真红一起吞掉。
    import json as _json
    shots_clean = [{"frame": "a close-up", "tier": "A"} for _ in range(4)]
    shots_dirty = []
    for i in range(10):
        sh = {"frame": "a close-up", "tier": "C" if i < 6 else "A"}
        if i < 6:
            sh["triptych"] = True
        shots_dirty.append(sh)
    p_jc = write_tmp("st_yj_json_clean.json", _json.dumps(
        {"ep": "TEST", "segments": [{"no": 1, "shots": shots_clean}]}))
    p_jd = write_tmp("st_yj_json_dirty.json", _json.dumps(
        {"ep": "TEST", "segments": [{"no": 1, "shots": shots_dirty}]}))
    o_jc = run_script("一键体检.py", [p_jc])
    check("J1 净 JSON 分镜表不假红且明确走分流",
          "RESULT_RED=0" in o_jc and "JSON 分镜表/台账" in o_jc, o_jc[-260:])
    o_jd = run_script("一键体检.py", [p_jd])
    check("J2 脏 JSON 分镜表仍报红（分流没吞真红）",
          re.search(r"RESULT_RED=[1-9]", o_jd) is not None, o_jd[-260:])
    p_jm = write_tmp("st_yj_json_guard.md",
                     "detailed_description:\n[Shot 1] She lifts the paper.\n")
    o_jm = run_script("一键体检.py", [p_jm])
    check("J3 md 投喂稿不被误判成 JSON", "JSON 分镜表/台账" not in o_jm, o_jm[-200:])

    # ================= C 组：RESULT 输出契约（静态扫描） =================
    # 历史踩坑：7 个硬闸脚本只打「红灯 N · 黄灯 M」不打 RESULT 行，
    # 兜底解析把黄灯恒判成 0 —— 黄灯机制等于不存在。
    CONTRACT = [
        "check_h3.py", "叙事审查.py", "五问卡检查.py", "判断证据机检.py",
        "check_script.py", "钩子机检.py", "爆款率机检.py",
        "镜头机检.py", "表演形机检.py", "内容密度机检.py",
        "物理指涉机检.py", "节奏预算检查.py",
        "连贯性机检.py", "段缝比对.py", "生成后体检.py", "文字稳定性.py",
        "ref2va_slot_check.py", "h3_content_check.py", "script_check.py",
        "continuity_check.py", "反转边界机检.py", "抽卡档位机检.py",
        "状态准入机检.py", "一键体检.py",
    ]
    lacking = []
    for fn in CONTRACT:
        p = os.path.join(HERE, fn)
        if not os.path.isfile(p):
            lacking.append(fn + "(缺文件)")
            continue
        try:
            src = io.open(p, encoding="utf-8").read()
        except Exception:
            lacking.append(fn + "(读不了)")
            continue
        if "RESULT_RED" not in src:
            lacking.append(fn)
    check("C0 硬闸脚本全带 RESULT 契约（%d 个）" % len(CONTRACT), not lacking,
          "缺：" + ", ".join(lacking))

    # ================= P 组：只读探针（2026-11-06 第七轮） =================
    # 该探针刻意不进 一键体检.py 的 CHECKERS / registry bundles.members，
    # 但仍要回归，防「文件被删了没人知道」+「结果行被门禁正则误收双计」。
    o_p = run_script("参考职责探针.py", ["--selftest"])
    check("P1 参考职责探针内置回归 8/8",
          "RESULT_SELFTEST=PASS" in o_p, o_p[-220:])
    p_zero = write_tmp("st_ref_zero.md",
                       "detailed_description:\n[Shot 1] She lifts the paper.\n")
    o_pz = run_script("参考职责探针.py", [p_zero])
    check("P2 零申报跳过且不产红灯摘要（防双计）",
          "SKIP" in o_pz and "RESULT_MISSING=0" in o_pz
          and not re.search(r"红灯\s*\d+\s*[·・]\s*黄灯", o_pz), o_pz[-220:])

    print("-" * 60)


def main():
    tests()
    passed = sum(1 for _, c, _ in results if c)
    total = len(results)
    print(f"回归结果：{passed}/{total} 通过")
    fails = [n for n, c, _ in results if not c]
    if fails:
        print("失败项：")
        for n in fails:
            print(f"   ❌ {n}")
        print("RESULT_SELFTEST=FAIL")
        return 1
    print("RESULT_SELFTEST=PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
