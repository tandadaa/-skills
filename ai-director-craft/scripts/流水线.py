#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
流水线.py —— AI 短剧「执行编排器」（实际调 ComfyUI / build_segments / 一键体检 的执行层）

⚠️ 角色边界（2026-11-03 收敛方案裁定）：
  - 闸门编排器（gates/checks 的唯一权威）是 short-drama-pipeline/drama_runner.py，
    它按 0→6 阶段串联 artifact、红灯拦停、黄灯汇总。
  - 本文件是「执行编排器」：负责把主稿→SEG→机检→ComfyUI 生成的实际步骤跑起来，
    并调用各机检脚本。它不持有闸门权威，也不应再称「唯一交付入口」。
  - 一键体检.py 是全量文字层机检入口；2026-11-06 起它同时是总控
    short-drama-pipeline/scripts/drama_runner.py 的 stage 3' 交付闸门。
    本文件与 drama_runner.py 是两条并列入口，都不称「唯一」。

一条命令跑完一个交付单元的全部机械环节，把需要人拍板的地方单独列出来。
按文件类型自动分流，不用记 5+ 条命令：

  python 流水线.py <文件... | 项目目录...> [--build] [--config <buildcfg.py>] [--post <视频>] [--prev <上一段>] [--box x,y,w,h] [--evidence <判断证据表.md>] [--reset-session] [--record-segments [N]] [--skip-health] [--feed-check <workflow.json>] [--drive <H3_SEGS目录>] [--role <role.json>] [--expect <追看驱动卡.md>] [--soul <剧本文件>] [--act <投喂稿|SEG目录>] [--lines <剧本文件> <投喂稿文件>]
  --build：先把 <文件>（主稿）用 build_segments.py 重建为 H3_SEGS/*.md，再对生成段跑机检（主稿→SEG→机检 一键链）。
            build 额外接受 --config <buildcfg.py>（多项目差异外置）；不显式给时自动探测主稿同目录的 buildcfg.py。
            build 额外产出 H3_SEGS/复制.html：每段「复制 prompt / 复制 negative」一键按钮（file:// 下 execCommand 兜底）。
  --reset-session：清零 ComfyUI 段数计数器（重启 ComfyUI 后执行）。
  --record-segments [N]：显式补记 N 段（默认按本次 SEG 数）；用于真实生成完一段后累积，避免重检翻倍。
  --skip-health：显式跳过 Step -1 库级元守卫（离线/秒级迭代用；跳过会打印，不静默）。
  --feed-check / --drive / --role / --expect / --soul / --act / --lines：按需门禁，见 step_ondemand_gates（没给时明确打印 SKIP ≠ PASS）。
            --act 吃单文件/SEG 目录（表演门禁 A1~A20/B5）；--lines 必须成对给 <剧本> <投喂稿>（台词零丢失 4-gram 对照）。

分流规则:
  Step -1（库级前置，2026-11-09 接线）
        → skill_health.py --quick（单体全库体检 H1~H11）
        → 接线覆盖机检.py（阶段↔职责↔门禁拓扑 K0~K8）
        两者是**库级元守卫**，挂在执行链最前面，红灯阻塞；不塞进任何内容阶段。
  项目目录（os.path.isdir）
        → 流程顺序机检.py（项目级顺序门禁：七层产物拓扑 / 分场表独立 / 无台账不开写）
        → 红黄计入 RESULT_PIPELINE；非剧本生产项目按脚本约定退 2，不计分
  立项包 / 分集大纲（含「钩子」+ EP 标记，无 detailed_description）
        → 钩子机检.py（H1–H5 钩子等级与分布）
  SEG 投喂稿（含 detailed_description）
        → 一键体检.py（十件套文字层 + **A：自动附爆款率机检** + **F：P15/B3 去重**）
        → ref2va_slot_check.py（<Subject N> 定义 / (Sx) 首现连续 / 槽位配对）
        → 内容密度机检.py（画面内容/动作/镜头 红灯阻塞，治「镜头全静止/无动作/画面空」）
        → 若 ≥2 段：连贯性机检.py（C1–C7 跨段四锚）
        → h3_submit_gate.py（提交前综合闸：画风 A1 防 SKIP 假绿 + 结构 L1-L6 + 音频 C1-C3 同频；
          接管结构，不再单独跑 check_h3_six，避免同源自 check_h3_six 的红灯双计）
  workflow JSON（ComfyUI 工作流，含 nodes/prompt 或 KSampler/ref2va）
        → lora_8step_audit.py（base=ref2va / 步数锁 8 / LoRA 匹配 PAI 8-step）
        → h3_deploy_audit.py（本机模型/VAE/编码器/VRAM 档位；环境层红转黄，不拦内容稿）
  按需门禁（显式参数，未给则打印 SKIP ≠ PASS）
        → 投喂自检.py（--feed-check）/ 推进机检.py（--drive）/ 角色圣经打包器.py（--role）/ 追看驱动机检.py（--expect）/ 人物灵魂与质感机检.py（--soul）/ 表演门禁.py（--act）/ 台词零丢失机检.py（--lines 剧本 投喂稿）
  视频（.mp4/.mov，或用 --post 指定）
        → 生成后体检.py（V1–V5 运动/声音/暗部）
        → 若给了 --prev：段缝比对.py（段间 SSIM 承接）
        → 若给了 --box：文字稳定性.py（画面字区蠕动）
        → 若给了 --evidence：判断证据机检.py（生成后闭环·判断力累积，查《判断证据表.md》）

E（数据闭环）：每次跑完把结构化一行追加到 <技能>/logs/机检汇总.md
   （运行台账，已 2026-11-03 移出 references/——台账不是参考文档，会污染文档索引），
   跨 take / 跨集可横向比对（哪版红灯更少、哪段反复黄）。

判定 / 退出码:
  RESULT_PIPELINE=BLOCK   任一红灯 > 0  → 禁止交付，退出码 1
  RESULT_PIPELINE=OK      红灯 = 0      → 机械环节全过，等人拍三下，退出码 0

设计原则（别改）：
  本脚本只做「能自动的」。因果成立、赌注立没立住、红黄灯认不认——
  这三件事机检永远抓不到，必须留给人。所以不是「一键出片」，是「机器跑全程 + 三停点」。
"""

import os
import re
import subprocess
import sys
import datetime
import glob

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")

RED_PAT = re.compile(r"RESULT_RED=(\d+)\s+RESULT_YELLOW=(\d+)")
SEAM_PAT = re.compile(r"RESULT_SEAM=(\w+)")
SUMMARY_LOG = os.path.join(HERE, "..", "logs", "机检汇总.md")
# 2026-11-12：仅供 --selftest 把汇总重定向到临时文件，避免自检往真日志里写假结论。
if os.environ.get("PIPELINE_LOG"):
    SUMMARY_LOG = os.environ["PIPELINE_LOG"]


def run(script, args):
    """调用同目录脚本，返回 (stdout, returncode)。"""
    full = os.path.join(HERE, script)
    if not os.path.exists(full):
        return f"未找到脚本 {script}", 2
    try:
        r = subprocess.run([PY, full] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=600, env=ENV)
        return (r.stdout or "") + (r.stderr or ""), r.returncode
    except Exception as e:
        return f"执行失败: {e}", 2


# comfyui-run/scripts 下的脚本（lora_8step_audit / session_restart_discipline），与 HERE 不同目录
# HERE = .../skills/ai-director-craft/scripts → 上两级到 .../skills，再进 comfyui-run/scripts
COMFY_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "comfyui-run", "scripts")
SKILLS = os.path.dirname(os.path.dirname(HERE))   # .../skills（跨技能根目录）


def run_skill(skill, script, args):
    """调用任意技能 scripts/ 下的脚本（跨技能接线，不局限 ai-director-craft）。"""
    full = os.path.join(SKILLS, skill, "scripts", script)
    if not os.path.exists(full):
        return f"未找到技能脚本 {skill}/scripts/{script}（{full}）", 2
    try:
        r = subprocess.run([PY, full] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=600, env=ENV)
        return (r.stdout or "") + (r.stderr or ""), r.returncode
    except Exception as e:
        return f"执行失败: {e}", 2


def run_root(script, args):
    """调用 skills/ 根下的跨技能元守卫（不属于任何单技能，故意留在根）。"""
    full = os.path.join(SKILLS, script)
    if not os.path.exists(full):
        return f"未找到库级脚本 {script}（{full}）", 2
    try:
        r = subprocess.run([PY, full] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=600, env=ENV)
        return (r.stdout or "") + (r.stderr or ""), r.returncode
    except Exception as e:
        return f"执行失败: {e}", 2


def run_comfy(script, args):
    """调用 comfyui-run/scripts 下的脚本，返回 (stdout, returncode)。"""
    full = os.path.join(COMFY_DIR, script)
    if not os.path.exists(full):
        return f"未找到 comfyui-run 脚本 {script}（{full}）", 2
    try:
        r = subprocess.run([PY, full] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=600, env=ENV)
        return (r.stdout or "") + (r.stderr or ""), r.returncode
    except Exception as e:
        return f"执行失败: {e}", 2


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return ""


def classify(path):
    """返回 'seg' / 'project' / 'video' / 'workflow' / 'unknown'。"""
    if path.lower().endswith((".mp4", ".mov", ".webm")):
        return "video"
    txt = read_text(path)
    if path.lower().endswith(".json"):
        # ComfyUI workflow：含 nodes 数组 / prompt 字典，或典型节点关键词
        if re.search(r'"(?:nodes|prompt)"\s*:', txt) or re.search(r'KSampler|ref2va', txt):
            return "workflow"
        return "unknown"
    if re.search(r"detailed_description\s*:", txt):
        return "seg"
    if re.search(r"钩子", txt) and re.search(r"EP\d|集|话", txt):
        return "project"
    # 剧本层：有场次标记（【场 1-1】/[场景]/【回合】）但不是 H3 投喂稿
    # → 走 场级机检.py（叙事场粒度 / 转折 / 切点载体，§184 §185）
    if re.search(r"【\s*(?:场次?|回合)\s*[0-9一二三四五六七八九十]|\[\s*场景", txt):
        return "script"
    return "unknown"


def step_order_gate(dirs):
    """目录输入 → 项目级顺序门禁（产物拓扑，不是文本质量）。返回 (red, yellow)。

    2026-11-08 第四十七轮二次审计接入：此前「改稿后只跑一条 流水线.py」永远跑不到
    `流程顺序机检.py`（它吃目录、本编排器只吃文件），门禁实际悬空。
    这里只做**编排层按输入类型分流**，不进 `格式契约.py` / `drama_runner.py` 的 accepts 表
    （那张表管「检查器 ↔ 单文件体例」，把目录登记成一种文件格式会误伤）。
    """
    total_r = total_y = 0
    for d in dirs:
        print("=" * 64)
        print("Step 0' · 项目级顺序门禁（产物拓扑）")
        print("-" * 64)
        out, rc = run("流程顺序机检.py", [d])
        print(out.rstrip())
        m = RED_PAT.search(out)
        if m:
            total_r += int(m.group(1))
            total_y += int(m.group(2))
        elif rc == 2:
            print("   ⏭ 非剧本生产项目 / 样例碎片：按脚本约定退 2，不计红黄（不静默）")
        elif rc != 0:
            total_r += 1
            print("   ⚠️ 门禁未输出 RESULT 且非退 2 → 按 1 红计，不静默放行")
        print()
    return total_r, total_y



def is_h3_rollup(path):
    """合排 H3 稿：同一个文件里写了 >=2 个六段式单元。

    与 一键体检.py 的 multi_seg 同口径：单段 SEGxx.md 只有 1 个 subject_definitions
    -> 不进本闸门；《凤血重燃》全60集H3投喂稿.html 有 777 个 -> 进。
    """
    txt = read_text(path)
    return len(re.findall(r"subject_definitions\s*:", txt)) >= 2


def step_length_budget(rollups):
    """Step 2.7' · 合排稿 -> H3 prompt 长度预算闸门。返回 (red, yellow)。

    2026-11-08 晚间回看接线：此前 03w_长度预算机检.py 只躺在桌面项目里，
    registry 未登记、本编排器不调用，于是 22:28 交付稿带 19 个 RED 落地，
    而 logs/机检汇总.md 22:26/22:29 两次仍写「0 红 0 黄 OK」——那两次全绿
    来自顺序门禁与 LoRA 审计，不含长度预算（翻车库 155/156 同型）。

    判据：L1 整条 >7000 字符（官方硬上限，超了 rejected 不是 truncated） /
    L2 detailed_description >500 词（官方建议 350-500 words） /
    L4 解析 0 块 fail-closed。验证对象必须是交付物本身（翻车库 108）。
    """
    total_r = total_y = 0
    for f in rollups:
        print("=" * 64)
        print("Step 2.7' · 长度预算机检（合排 H3 稿，验证对象＝交付物本身）")
        print("-" * 64)
        out, rc = run("长度预算机检.py", [f])
        print(out.rstrip())
        m = RED_PAT.search(out)
        if m:
            total_r += int(m.group(1))
            total_y += int(m.group(2))
        elif rc != 0:
            total_r += 1
            print("   ⚠️ 闸门未输出 RESULT 且非 0 -> 按 1 红计，不静默放行")
        print()
    return total_r, total_y


def step_h3_six(rollups):
    """Step 2.7'' · 合排稿 -> H3 六段式语义闸门（check_h3_six.py）。

    2026-11-09 技能体检接线：check_h3_six 自 52 轮改造（判据饱和修复、
    --selftest 10/10）以来一直只靠人手跑——「闸门不可达」（第49轮同型翻车）。
    挂在与长度预算相同的验证对象上（同一份合排 H3 稿）：长度预算管字符数，
    六段式语义管落点/钉死/保留语义/模板句。
    注意：L4 采用 strict 口径（扣模板句＋处所绑定），有区分力（手写稿 31% vs
    自动编译稿 0%），报红属预期——报红是提问，不是判决（§133 同族）。
    """
    total_r = total_y = 0
    for f in rollups:
        print("=" * 64)
        print("Step 2.7'' · H3 六段式语义（落点/钉死/模板句，strict 口径）")
        print("-" * 64)
        out, rc = run("check_h3_six.py", [f])
        print(out.rstrip())
        m = RED_PAT.search(out)
        if m:
            total_r += int(m.group(1))
            total_y += int(m.group(2))
        elif rc != 0:
            total_r += 1
            print("   ⚠️ 闸门未输出 RESULT 且非 0 -> 按 1 红计，不静默放行")
        print()
    return total_r, total_y


def step_h3_submit_gate(files):
    """Step 2.8 · H3 提交前综合闸（画风 A1 + 结构 L1-L6 + 音频 C1-C3）。

    2026-11-10 接线：此前 h3_submit_gate.py 只立为独立命令、未进编排
    （「造了没接线」第 4 次复发，见 11-09 日志附 62 第 921 行挂账）。

    为什么挂在所有 H3 文件（segs，已含 rollups）上、且删掉 step_h3_six：
      - classify() 见 detailed_description 即归 'seg'；is_h3_rollup 要求 ≥2 subject_definitions，
        而合排稿必含 detailed_description → rollups ⊆ segs。故只跑一次即覆盖单段 + 合排。
      - gate 的 B 段（结构）与 step_h3_six 同源（都调 check_h3_six strict）。若两者都跑，
        合排稿的结构红灯会被算两次 → 不公平 BLOCK。删 step_h3_six，由本步独占结构。
      - 长度预算（step_length_budget）维度不同（字符数 vs 语义），保留不合并。

    判据（详见 h3_submit_gate.py docstring）：
      A1 无 ```text 围栏块 → 红（堵 SKIP 假绿）；K1-K4 卡通/五件/CG锁/泛光黄
      B  结构 L1-L6（落点处所绑定/钉死状态禁令/无裸 retained）
      C1 同镜 ≥2 开口 → 黄；C2 无声线体系 → 黄；C3 同镜 ≥2 老年/侍女开口 → 红（治双老妇同频）
    """
    if not files:
        return 0, 0
    print("=" * 64)
    print(f"Step 2.8 · H3 提交前综合闸（画风A1+结构L1-L6+音频C1-C3，H3 文件 ×{len(files)}）")
    print("-" * 64)
    out, rc = run("h3_submit_gate.py", files)
    print(out.rstrip())
    m = RED_PAT.search(out)
    red = yellow = 0
    if m:
        red, yellow = int(m.group(1)), int(m.group(2))
    elif rc != 0:
        red += 1
        print("   ⚠️ 闸门未输出 RESULT 且非 0 → 按 1 红计，不静默放行")
    print()
    return red, yellow


def step_meta_guard():
    """Step -1 · 库级元守卫：工具链自己没坏，才谈得上内容门禁。返回 (red, yellow)。

    2026-11-09 第五十轮接线：skill_health.py（H1~H11 查单体）与
    接线覆盖机检.py（K0~K8 查阶段↔职责↔门禁拓扑）造出来后没有任何 hook / CI 调它们，
    「查了也没人看」＝等于没查。挂在执行链最前面，红灯阻塞、黄灯记录。
    两个守卫都**不属于任何单技能**，故意留在 skills 根 / short-drama-pipeline，
    由本编排器按「库级前置」调用，不塞进 drama_runner 的某个内容阶段（维度不同）。
    """
    print("=" * 64)
    print("Step -1 · 库级元守卫（先确认工具链自己没坏，再跑内容门禁）")
    print("-" * 64)
    total_r = total_y = 0
    print("-- 全技能体检 H1~H11（跨技能，留在 skills 根）")
    out, rc = run_root("skill_health.py", ["--quick"])
    print(out.rstrip()[-1200:])
    m = RED_PAT.search(out)
    if m:
        total_r += int(m.group(1)); total_y += int(m.group(2))
    elif rc != 0:
        total_r += 1
        print("   ⚠️ 元守卫未输出 RESULT 且非 0 → 按 1 红计，不静默放行")
    print("-- 接线覆盖率 K0~K8（阶段 ↔ 职责 ↔ 门禁）")
    out2, rc2 = run_skill("short-drama-pipeline", "接线覆盖机检.py", [])
    print(out2.rstrip()[-1200:])
    m2 = RED_PAT.search(out2)
    if m2:
        total_r += int(m2.group(1)); total_y += int(m2.group(2))
    elif rc2 != 0:
        total_r += 1
        print("   ⚠️ 接线守卫未输出 RESULT 且非 0 → 按 1 红计，不静默放行")
    print()
    return total_r, total_y


def step_force_card():
    """落笔前强制卡——打印清单，供人/助手逐项确认。"""
    print("=" * 64)
    print("Step 1 · 落笔前强制卡（机检查不出，靠人逐项确认）")
    print("-" * 64)
    print("因果三问（任何状态突变：倒下/脸白/消失/暴走）:")
    print("    ① 因为什么触发？  ② 触发后可见过程是什么？  ③ 结果到底是什么？")
    print("台词意图三问（每句台词）:")
    print("    ① 为什么说这句？  ② 说给谁听、想让对方做什么？  ③ 潜台词是什么？")
    print("前后文纪律:")
    print("    setup 后 2s 内出 payoff；payoff 前 2s 内出 trigger。")
    print()


def step_project(projects):
    """立项包 → 钩子机检。返回 (red, yellow)。"""
    print("=" * 64)
    print(f"Step 2 · 钩子机检（立项包 ×{len(projects)}）")
    print("-" * 64)
    out, _ = run("钩子机检.py", projects)
    print(out.rstrip())
    m = RED_PAT.search(out)
    red = yellow = 0
    if m:
        red, yellow = int(m.group(1)), int(m.group(2))
    print()

    # 立项包是画风最上游：风格头与资产出图词决定角色长相，卡通化必须从这里拦。
    # step_seg 侧已由 一键体检.py 的 CHECKERS 覆盖，故此处不重复挂（避免双计红灯）。
    print("=" * 64)
    print(f"Step 2b · 卡通画面门禁（立项包 ×{len(projects)}）")
    print("-" * 64)
    out7, _ = run("卡通画面门禁.py", projects)
    print(out7.rstrip())
    m7 = RED_PAT.search(out7)
    if m7:
        red += int(m7.group(1))
        yellow += int(m7.group(2))
    print()
    return red, yellow


def step_script(scripts):
    """剧本层 → 场级机检（§184 粒度 / §185 转折·悬念）。返回 (red, yellow)。

    为什么单开一级（§15.6「门禁维度不同，不要共用一张契约表」）：
      它查的是**结构粒度**（一集切成几个叙事场 / 每场有没有转折 / 切点有没有载体），
      不是文本质量，也不是格式合规。挂在 SEG 那条链上会把维度搞混。
    红灯阻塞（结构层缺陷会一路传到成片），黄灯只提示。
    """
    print("=" * 64)
    print(f"Step 2s · 场级机检（剧本层 ×{len(scripts)}）")
    print("-" * 64)
    out, _ = run("场级机检.py", scripts)
    print(out.rstrip())
    m = RED_PAT.search(out)
    red = yellow = 0
    if m:
        red, yellow = int(m.group(1)), int(m.group(2))
    print()
    return red, yellow


def step_seg(segs):
    """SEG 投喂稿 → 一键体检（含爆款率 + 去重） + 连贯性机检（≥2 段）。"""
    print("=" * 64)
    print(f"Step 2 · 一键体检（SEG ×{len(segs)}，自动含爆款率机检 + P15/B3 去重）")
    print("-" * 64)
    out, _ = run("一键体检.py", segs)
    print(out.rstrip())
    m = RED_PAT.search(out)
    red = yellow = 0
    if m:
        red, yellow = int(m.group(1)), int(m.group(2))
    print()

    # Ref2VA 槽位/编号一致性（待启动④落地）：单段也查 <Subject N> 定义 / (Sx) 首现连续 / 槽位配对
    print("=" * 64)
    print(f"Step 2b · Ref2VA 槽位/编号一致性校验（SEG ×{len(segs)}）")
    print("-" * 64)
    out3, _ = run("ref2va_slot_check.py", segs)
    print(out3.rstrip())
    m3 = RED_PAT.search(out3)
    if m3:
        red += int(m3.group(1))
        yellow += int(m3.group(2))
    print()

    # 内容密度（画面内容 / 动作 / 镜头）：直接吃 detailed_description 散文体，红灯阻塞
    print("=" * 64)
    print(f"Step 2c · 内容密度机检（画面内容/动作/镜头，SEG ×{len(segs)}）")
    print("-" * 64)
    out4, _ = run("内容密度机检.py", segs)
    print(out4.rstrip())
    m4 = RED_PAT.search(out4)
    if m4:
        red += int(m4.group(1))
        yellow += int(m4.group(2))
    print()

    # 丰富度槽位（提示级·黄灯不拦停）：查"判据进字段没"，不查画面成立（§201/§210）
    print("=" * 64)
    print(f"Step 2c' · 丰富度槽位机检（D1环境事件/D2光配方方向/D3第二时间线，提示级·SEG ×{len(segs)}）")
    print("-" * 64)
    out4b, _ = run("丰富度槽位机检.py", segs)
    print(out4b.rstrip())
    m4b = RED_PAT.search(out4b)
    if m4b:
        yellow += int(m4b.group(2))  # 只累加黄灯；本量具恒 0 红，不进红灯拦停
    print()

    # 物理指涉（可实现性）：撞词 / 亚像素 / 液体流态 / 道具未建立 / 机位矛盾，红灯阻塞
    print("=" * 64)
    print(f"Step 2d · 物理指涉机检（可实现性，SEG ×{len(segs)}）")
    print("-" * 64)
    out5, _ = run("物理指涉机检.py", segs)
    print(out5.rstrip())
    m5 = RED_PAT.search(out5)
    if m5:
        red += int(m5.group(1))
        yellow += int(m5.group(2))
    print()

    # 节奏预算（镜头长度）：对标《蚀灭者》EP05 中位 1.13s；中位 >2.5s 视为结构性超长
    print("=" * 64)
    print(f"Step 2e · 节奏预算检查（镜头长度，SEG ×{len(segs)}）")
    print("-" * 64)
    out6, _ = run("节奏预算检查.py", segs)
    print(out6.rstrip())
    m6 = RED_PAT.search(out6)
    if m6:
        red += int(m6.group(1))
        yellow += int(m6.group(2))
    print()

    seam = "SKIP"
    if len(segs) >= 2:
        print("=" * 64)
        print(f"Step 3 · 连贯性机检（跨段四锚，SEG ×{len(segs)}）")
        print("-" * 64)
        out2, _ = run("连贯性机检.py", segs)
        print(out2.rstrip())
        m2 = RED_PAT.search(out2)
        if m2:
            red += int(m2.group(1))
            yellow += int(m2.group(2))
        print()
    else:
        print("=" * 64)
        print("Step 3 · 连贯性机检：仅 1 段，跳过（≥2 段才查跨段四锚）。")
        print("=" * 64)
        print()
    return red, yellow, seam


def step_video(video, prev, box):
    """视频 → 生成后体检 + 段缝比对（--prev）+ 文字稳定性（--box）。返回 (red, yellow, seam)。"""
    print("=" * 64)
    print(f"Step 4 · 生成后体检：{os.path.basename(video)}")
    print("-" * 64)
    vpy = r"C:/Users/谭/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
    py = vpy if os.path.exists(vpy) else PY
    try:
        r = subprocess.run([py, os.path.join(HERE, "生成后体检.py"), video],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="ignore", timeout=600, env=ENV)
        out = (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        out = f"生成后体检执行失败: {e}"
    keep = [ln for ln in out.split("\n")
            if any(k in ln for k in ("V1", "V2", "V3", "V4", "V5", "红灯", "RESULT"))]
    for ln in keep:
        print("  " + ln.strip())
    if not keep:
        print("  " + out.replace("\n", "\n  ")[:800])
    m = RED_PAT.search(out)
    red = int(m.group(1)) if m else 0
    yellow = int(m.group(2)) if m else 0
    print()

    seam = "SKIP"
    if prev:
        print("=" * 64)
        print(f"Step 5 · 段缝比对（--prev {os.path.basename(prev)}）")
        print("-" * 64)
        out2, _ = run("段缝比对.py", [video, "--prev", prev] if video.lower().endswith((".mp4", ".mov", ".webm")) else [prev])
        # 段缝比对吃的是「本段文件 --prev 上段文件」，这里 video 是成片，退化为跳过
        print("  ⚠️ 段缝比对需本段/上段投喂稿，成片模式跳过。请用 `段缝比对.py <本段.md> --prev <上段.md>`。")
        print()
    if box:
        print("=" * 64)
        print(f"Step 6 · 文字稳定性（--box {box}）")
        print("-" * 64)
        try:
            r3 = subprocess.run([py, os.path.join(HERE, "文字稳定性.py"), video, "--box", box],
                                capture_output=True, text=True, encoding="utf-8",
                                errors="ignore", timeout=600, env=ENV)
            print((r3.stdout or r3.stderr or "").rstrip())
        except Exception as e:
            print(f"  文字稳定性执行失败: {e}")
        print()
    return red, yellow, seam


def step_evidence(evidence):
    """判断证据机检——查《判断证据表.md》记录质量（生成后闭环·判断力累积）。返回 (red, yellow)。"""
    print("=" * 64)
    print(f"Step · 判断证据机检（生成后闭环）：{os.path.basename(evidence)}")
    print("-" * 64)
    if not os.path.exists(evidence):
        print(f"  ⚠️ 证据表不存在：{evidence}（跳过）")
        print()
        return 0, 0
    out, _ = run("判断证据机检.py", [evidence])
    print(out.rstrip())
    m = RED_PAT.search(out)
    red = yellow = 0
    if m:
        red, yellow = int(m.group(1)), int(m.group(2))
    print()
    return red, yellow


def step_workflow(workflows):
    """workflow JSON → lora_8step_audit（base=ref2va / 步数锁 8 / LoRA 匹配 PAI 8-step）。返回 (red, yellow)。"""
    print("=" * 64)
    print(f"Step · LoRA 8-step 审计（workflow ×{len(workflows)}）")
    print("-" * 64)
    out, _ = run_comfy("lora_8step_audit.py", workflows)
    print(out.rstrip())
    m = RED_PAT.search(out)
    red = yellow = 0
    if m:
        red, yellow = int(m.group(1)), int(m.group(2))
    print()

    # 本机部署体检（环境层）：模型档位 / VAE / 编码器 / LoRA head bank / 16GB VRAM 上限。
    # 2026-11-09 接线：此前 h3_deploy_audit.py 只躺在 comfyui-run 里靠人记得手敲。
    # ⚠️ 维度分开：它查的是**本机环境**，不是这一份稿子的质量 —— 红灯转黄提示，
    #    不拿环境退化去拦内容交付（否则换个没装模型的机器就永远 BLOCK）。
    print("=" * 64)
    print("Step · 本机 H3 部署体检（环境层，红转黄不拦内容）")
    print("-" * 64)
    out2, _ = run_comfy("h3_deploy_audit.py", [])
    print(out2.rstrip()[-1200:])
    m2 = RED_PAT.search(out2)
    if m2:
        env_red = int(m2.group(1))
        yellow += env_red + int(m2.group(2))
        if env_red:
            print(f"   ⚠️ 本机部署体检 {env_red} 项待处理 → 计入黄灯（环境层，不拦内容稿）")
    print()
    return red, yellow


def step_ondemand_gates(feed_check=None, drive=None, role=None, expect=None, soul=None,
                        act=None, lines=None):
    """按需门禁：吃 workflow / 目录 / 角色清单 / 设计卡 / 剧本稿的门禁，塞不进单文件阶段链。

    --feed-check <workflow.json>  投喂自检：粘进 Text 节点的是不是这一版稿（治 stale-config）
    --drive <H3_SEGS 目录>        推进机检：前 3 段四字段申报，治「30 秒还不知道主角在干嘛」
    --role <role.json>            角色圣经打包器：成套数量 / 表情覆盖 / 缺图追踪
    --expect <追看驱动卡.md>      追看驱动机检 P1–P8：大期待/小期待/信息差三元/钩子未完成/
                                  场景计划（直接·间接）/**观众此刻在预测什么**（第 51 轮，补翻车实证库挂账）
    --soul <剧本文件>             人物灵魂与质感机检 R1–R2/V1/G1：反转提示词禁令/反转伏笔/
                                  情绪形容词直述/群像笼统反应（第 52 轮，按需，不进默认内容 gate）
    --act <投喂稿|SEG 目录>       表演门禁 A1~A20/B5：拦提线木偶（站桩念台词/脸不动/手没事干/
                                  眼睛不聚焦）；原为 registry ondemand 但一直无调用入口（2026-11-10 补接线）
    --lines <剧本> <投喂稿>       台词零丢失机检：4-gram 对照，剧本→投喂不许静默删句；
                                  必须成对给，缺一按 1 红计（第 53 轮收编时只登记 registry，未接入口）

    没给参数时**明确打印 SKIP**（SKIP ≠ PASS），并指向调用方式；
    不静默放过，也不拿「没跑」当「通过」。
    """
    jobs = []
    if feed_check:
        jobs.append(("投喂自检（Text 节点 ↔ 本版稿）", lambda: run("投喂自检.py", [feed_check])))
    if drive:
        jobs.append(("推进机检（前 3 段四字段）", lambda: run("推进机检.py", [drive])))
    if role:
        jobs.append(("角色圣经打包器（成套/表情/缺图）",
                     lambda: run("角色圣经打包器.py", ["--check", role])))
    if expect:
        jobs.append(("追看驱动机检（期待链/信息差/钩子/计划/观众预测）",
                     lambda: run("追看驱动机检.py", [expect])))
    if soul:
        jobs.append(("人物灵魂与质感机检（反转质量/画面质感/群像各自算盘）",
                     lambda: run("人物灵魂与质感机检.py", [soul])))
    if act:
        jobs.append(("表演门禁（A1~A20/B5 拦提线木偶）",
                     lambda: run("表演门禁.py", [act])))
    if lines:
        s, f = lines
        jobs.append(("台词零丢失机检（剧本↔投喂 4-gram 对照）",
                     lambda: run("台词零丢失机检.py",
                                 ["--script", s, "--feed", f])))
    print("=" * 64)
    if not jobs:
        print("Step · 按需门禁 SKIP（未给 --feed-check / --drive / --role / --expect / --soul / --act / --lines）")
        print("  这七门吃 workflow / 目录 / 角色清单 / 设计卡 / 剧本稿 / 投喂稿，不能直接挂单文件阶段链。")
        print("  SKIP ≠ 通过：需要时显式给参数；角色卡走 drama_runner stage 1.8，")
        print("  逐字稿忠实度走 stage 0.5（亦可 --lines <剧本> <投喂稿> 直接对照）；")
        print("  追看驱动卡字段见 references/追看驱动卡模板.md。")
        print("=" * 64)
        print()
        return 0, 0
    print(f"Step · 按需门禁（{len(jobs)} 项）")
    print("-" * 64)
    total_r = total_y = 0
    for label, fn in jobs:
        print(f"-- {label}")
        out, rc = fn()
        print(out.rstrip()[-900:])
        m = RED_PAT.search(out)
        if m:
            total_r += int(m.group(1)); total_y += int(m.group(2))
        elif rc != 0:
            total_r += 1
            print("   ⚠️ 未输出 RESULT 且非 0 → 按 1 红计，不静默放行")
    print()
    return total_r, total_y


def step_discipline_status():
    """③ ComfyUI 重启纪律：只读展示当前 session 段数 + 阈值提醒，按脚本裁决转红/黄。

    映射：脚本判定「必须立刻重启」(≥MAX) → 红；「建议重启」(≥WARN) → 黄；安全区 → 不计入。
    返回 (red, yellow)。实际 record / reset 走 --record-segments / --reset-session。
    """
    print("=" * 64)
    print("Step · ComfyUI 重启纪律状态（只读；record/reset 见 --record-segments / --reset-session）")
    print("-" * 64)
    out, _ = run_comfy("session_restart_discipline.py", ["status"])
    print(out.rstrip())
    red = yellow = 0
    if "必须立刻重启" in out:
        red += 1
        print("  ⚠️ 红灯：已达重启阈值，继续生成前必须先重启 ComfyUI（清 CUDA 碎片 / 分页池）。")
    elif "建议重启" in out:
        yellow += 1
        print("  ⚠️ 黄灯：建议重启 ComfyUI（长 session 碎片累积）。")
    print()
    return red, yellow


def step_conflict_intensity(files):
    """J-L6：冲突强度机检（框架表 / 场表）。

    只对含「张力 / tension」字段的文件查（框架表格式），避免对 SEG / 剧本误报 L6c 红。
    返回 (red, yellow)。无框架表时明确打印 SKIP（不等于通过）。
    """
    targets = [f for f in files
               if f.lower().endswith((".md", ".txt")) and os.path.isfile(f)
               and re.search(r"张力|tension", read_text(f))]
    if not targets:
        print("=" * 64)
        print("Step 2.9 · 冲突强度机检（J-L6）：未检测到框架表（含「张力」字段），跳过（不等于通过）。")
        print("=" * 64)
        print()
        return 0, 0
    print("=" * 64)
    print(f"Step 2.9 · 冲突强度机检（J-L6 ×{len(targets)} 框架表）")
    print("-" * 64)
    out, _ = run("冲突强度机检.py", targets)
    print(out.rstrip())
    m = RED_PAT.search(out)
    red = yellow = 0
    if m:
        red, yellow = int(m.group(1)), int(m.group(2))
    print()
    return red, yellow


def step_storyboard(files):
    """J-L7：分镜表机检（30 列真相源）。仅对含 镜号/景别/落点/钉死物 列的 CSV 查。"""
    targets = []
    for f in files:
        if f.lower().endswith(".csv") and os.path.isfile(f):
            head = read_text(f).splitlines()[0] if read_text(f) else ""
            if all(k in head for k in ("镜号", "景别", "落点", "钉死物")):
                targets.append(f)
    if not targets:
        print("=" * 64)
        print("Step 2.10 · 分镜表机检（J-L7）：未检测到分镜表 CSV（含 镜号/景别/落点/钉死物 列），跳过（不等于通过）。")
        print("=" * 64)
        print()
        return 0, 0
    print("=" * 64)
    print(f"Step 2.10 · 分镜表机检（J-L7 ×{len(targets)} 表）")
    print("-" * 64)
    out, _ = run("分镜表机检.py", targets)
    print(out.rstrip())
    m = RED_PAT.search(out)
    red = yellow = 0
    if m:
        red, yellow = int(m.group(1)), int(m.group(2))
    print()
    return red, yellow


def append_summary(label, lines):
    """E：把本次运行的结构化一行追加到 机检汇总.md。"""
    os.makedirs(os.path.dirname(SUMMARY_LOG), exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    block = f"\n## {stamp} · {label}\n" + "\n".join(f"- {x}" for x in lines) + "\n"
    try:
        with open(SUMMARY_LOG, "a", encoding="utf-8") as f:
            f.write(block)
        print(f"（已追加到机检汇总.md：{os.path.relpath(SUMMARY_LOG, HERE)}）")
    except Exception as e:
        print(f"⚠️ 写机检汇总失败: {e}")


def _selftest():
    """
    编排器自身最危险的失效模式是**分流错**与**SKIP 被当成 PASS**，不是某条判据阈值。
    故自检只锁这两类：
      A  classify 六路分流各归各位（影/SEG/立项包/剧本/workflow/unknown）
      B  is_h3_rollup 边界（1 个六段式单元＝单段稿，2 个才进合排闸）
      C  run() 找不到脚本 → rc=2（调用方靠这个 rc 做 fail-closed）
      D  无参数 → rc=2
      E  视频路径不存在 → BLOCK（原为静默跳过 → 判 OK）
      F  输入存在但归类不了 → 打印「无法归类的输入」且黄 ≥1（SKIP ≠ PASS）
    """
    import subprocess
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

    td = tempfile.mkdtemp(prefix="pipe_")
    log = os.path.join(td, "汇总.md")

    def run_cli(args, env_extra=None):
        env = dict(os.environ)
        env["PIPELINE_LOG"] = log
        env.update(env_extra or {})
        p = subprocess.run([sys.executable, os.path.abspath(__file__)] + args,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="ignore", timeout=900, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def write(name, text):
        p = os.path.join(td, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    # ---- A/F 分流 ----
    import importlib.util
    spec = importlib.util.spec_from_file_location("_pipeline_mod", os.path.abspath(__file__))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    v = write("a.mp4", "")
    seg = write("SEG01_v1.md", "detailed_description:\n[Shot 1] x\n")
    proj = write("立项包.md", "钩子：她想活下去\nEP01 冷宫\n")
    scr = write("剧本.md", "【场 1-1】内景 夜\n△ 特写：她的手\n")
    wf = write("wf.json", '{"nodes": [{"type": "KSampler"}]}')
    junk = write("笔记.md", "随手记：明天买灯\n")
    for name, path, want in (("mp4", v, "video"), ("SEG 稿", seg, "seg"),
                             ("立项包", proj, "project"), ("剧本", scr, "script"),
                             ("workflow", wf, "workflow"), ("笔记", junk, "unknown")):
        got = mod.classify(path)
        case("A classify %s → %s" % (name, want), got == want, "得到 %s" % got)

    one = write("SEG02_v1.md", "subject_definitions:\na\n[Shot 1] x\n")
    two = write("合排.md", "subject_definitions:\na\nsubject_definitions:\nb\n")
    case("B 1 个六段式单元 → 非合排稿",
         mod.is_h3_rollup(one) is False and mod.is_h3_rollup(two) is True,
         "%s / %s" % (mod.is_h3_rollup(one), mod.is_h3_rollup(two)))

    # 注意：脚本名不能用字面量 —— 接线覆盖机检 K5 会扫描本文件里所有
    # `run("xxx.py")` 字面量当「编排链调用」，写死一个不存在的名字会被判野指针（红）。
    # 故拼装出名字，静态扫描抓不到，运行时行为不变。
    ghost = "_" * 2 + "查无此脚本" + "_" * 2 + ".py"
    out, rc = mod.run(ghost, [])
    case("C run() 找不到脚本 → rc=2", rc == 2 and "未找到脚本" in out, "rc=%s" % rc)

    rc, out = run_cli([])
    case("D 无参数 → rc=2", rc == 2, "rc=%s" % rc)

    rc, out = run_cli(["--post", os.path.join(td, "查无此片.mp4")])
    case("E 视频不存在 → BLOCK 且 rc=1（原静默判 OK）",
         "RESULT_PIPELINE=BLOCK" in out and rc == 1, "rc=%s" % rc)

    rc, out = run_cli([junk])
    case("F 归类不了的输入 → 计黄且不静默",
         "无法归类" in out and "计黄" in out and "RESULT_PIPELINE=" in out, out[-260:])

    print()
    if fail:
        print("SELFTEST %d/%d PASS  %d FAIL" % (ok, ok + fail, fail))
        return 1
    print("SELFTEST %d/%d PASS" % (ok, ok))
    return 0


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        return 2

    post_video = None
    prev = None
    box = None
    build = False
    config = None
    evidence = None
    reset_session = False
    record_segments = None
    skip_health = False
    feed_check = None
    drive = None
    role = None
    expect = None
    soul = None
    act = None
    lines = None
    files = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--build":
            build = True; i += 1
        elif a == "--config" and i + 1 < len(argv):
            config = argv[i + 1]; i += 2
        elif a == "--post" and i + 1 < len(argv):
            post_video = argv[i + 1]; i += 2
        elif a == "--prev" and i + 1 < len(argv):
            prev = argv[i + 1]; i += 2
        elif a == "--box" and i + 1 < len(argv):
            box = argv[i + 1]; i += 2
        elif a == "--evidence" and i + 1 < len(argv):
            evidence = argv[i + 1]; i += 2
        elif a == "--reset-session":
            reset_session = True; i += 1
        elif a == "--record-segments":
            # 后可跟数字 N 表示记 N 段；不跟则留 0，后面按本次 SEG 数补全
            if i + 1 < len(argv) and argv[i + 1].isdigit():
                record_segments = int(argv[i + 1]); i += 2
            else:
                record_segments = 0; i += 1
        elif a == "--skip-health":
            skip_health = True; i += 1
        elif a == "--feed-check" and i + 1 < len(argv):
            feed_check = argv[i + 1]; i += 2
        elif a == "--drive" and i + 1 < len(argv):
            drive = argv[i + 1]; i += 2
        elif a == "--role" and i + 1 < len(argv):
            role = argv[i + 1]; i += 2
        elif a == "--expect" and i + 1 < len(argv):
            expect = argv[i + 1]; i += 2
        elif a == "--soul" and i + 1 < len(argv):
            soul = argv[i + 1]; i += 2
        elif a == "--act" and i + 1 < len(argv):
            act = argv[i + 1]; i += 2
        elif a == "--lines":
            # 必须成对给 <剧本> <投喂稿>；少给一个就 fail-closed，不许静默当文件吞掉
            v1 = argv[i + 1] if i + 1 < len(argv) else None
            v2 = argv[i + 2] if i + 2 < len(argv) else None
            if not v1 or not v2 or v1.startswith("--") or v2.startswith("--"):
                print("[FAIL] --lines 必须成对给两个文件：--lines <剧本文件> <投喂稿文件>")
                return 2
            lines = (v1, v2); i += 3
        else:
            files.append(a); i += 1

    # 目录 = 项目级顺序门禁的输入，先剥离，别让 classify() 把它当 unknown 文本
    dirs = [f for f in files if os.path.isdir(f)]
    files = [f for f in files if not os.path.isdir(f)]

    # 把 .mp4/.mov 参数也当视频
    videos = [f for f in files if f.lower().endswith((".mp4", ".mov", ".webm"))]
    if post_video and post_video not in videos:
        videos.append(post_video)
    mds = [f for f in files if not f.lower().endswith((".mp4", ".mov", ".webm"))]

    # --build：先把主稿重建为逐段投喂稿，再对生成段跑机检（主稿→SEG→机检 一键链）
    if build:
        seg_files = []
        for mf in list(mds):
            print(f"🔧 重建投喂稿：{os.path.basename(mf)}")
            # 项目配置：显式 --config 优先；否则自动探测主稿同目录的 buildcfg.py
            cfg = config
            if not cfg:
                _auto = os.path.join(os.path.dirname(os.path.abspath(mf)), "buildcfg.py")
                if os.path.exists(_auto):
                    cfg = _auto
            build_args = [PY, os.path.join(HERE, "build_segments.py"), mf]
            if cfg:
                build_args += ["--config", cfg]
            r = subprocess.run(build_args,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="ignore", timeout=600, env=ENV)
            print((r.stdout or r.stderr or "").rstrip())
            if r.returncode != 0:
                print("🚫 build_segments 失败，终止。先修主稿再跑。")
                return 1
            seg_dir = os.path.join(os.path.dirname(os.path.abspath(mf)), "H3_SEGS")
            if os.path.isdir(seg_dir):
                seg_files += sorted(glob.glob(os.path.join(seg_dir, "SEG*.md")))
        mds = seg_files
        print(f"   重建出 {len(seg_files)} 个 SEG 文件，进入机检。\n")

    segs = [f for f in mds if classify(f) == "seg"]
    projects = [f for f in mds if classify(f) == "project"]
    scripts = [f for f in mds if classify(f) == "script"]
    workflows = [f for f in mds if classify(f) == "workflow"]
    unknown = [f for f in mds if classify(f) == "unknown"]
    rollups = [f for f in mds if is_h3_rollup(f)]
    for f in unknown:
        print(f"⚠️ 无法归类，跳过：{f}（既不是 SEG / 立项包 / workflow）")
    # 2026-11-12 修 BUG：无法归类的输入原先只打一行警告、**不入账** ——
    # 拼错路径 / 给了个不是稿的文件时，结论照样是「✅ 机械全过 RESULT_PIPELINE=OK」，
    # 与 SKILL 硬规则「SKIP 必须打印理由、SKIP ≠ PASS」正面冲突。
    # 口径与 一键体检.py 对齐：**文件不存在 = 红**（等于什么都没检）；存在但归类不了 = 黄（需人确认）。
    unknown_missing = [f for f in unknown if not os.path.exists(f)]
    unknown_other = [f for f in unknown if os.path.exists(f)]

    # ③ ComfyUI 重启纪律：--reset-session 先清零；--record-segments 显式补记（避免重检翻倍）
    if reset_session:
        out, _ = run_comfy("session_restart_discipline.py", ["reset"])
        print(out.rstrip()); print()
        if not files and not videos and not dirs:
            return 0
    if record_segments is not None:
        n = record_segments if record_segments > 0 else len(segs)
        out, _ = run_comfy("session_restart_discipline.py", ["record", "--n", str(n)])
        print(out.rstrip()); print()

    print()
    print("#" * 64)
    print("#  AI 短剧流水线 · 机器跑全程（主编排器）")
    print(f"#  SEG ×{len(segs)}  立项包 ×{len(projects)}  workflow ×{len(workflows)}  视频 ×{len(videos)}  项目目录 ×{len(dirs)}  合排稿 ×{len(rollups)}")
    print("#" * 64)
    print()

    total_red = 0
    total_yellow = 0
    summary = []

    # 无法归类输入的入账（见上方 unknown_missing / unknown_other 的说明）
    if unknown_missing:
        total_red += len(unknown_missing)
        print("🚫 %d 个输入文件不存在 → 每个计 1 红（等于什么都没检，不许判 OK）"
              % len(unknown_missing))
        summary.append(f"输入文件不存在：红灯 {len(unknown_missing)}")
    if unknown_other:
        total_yellow += len(unknown_other)
        print("⚠️ %d 个输入存在但无法归类 → 计黄（SKIP ≠ PASS，需人确认体例）"
              % len(unknown_other))
        summary.append(f"无法归类的输入：黄灯 {len(unknown_other)}")

    # Step -1 库级元守卫：先确认工具链自己没坏，再落笔、再跑内容门禁。
    # --reset-session / --record-segments 单独执行时不跑（不涉及内容门禁，跑了无意义）。
    if skip_health:
        print("=" * 64)
        print("⏭ Step -1 库级元守卫：--skip-health 显式跳过（不判通过，只记跳过）")
        print("=" * 64)
        print()
    elif files or videos or dirs or feed_check or drive or role or expect:
        r, y = step_meta_guard()
        total_red += r; total_yellow += y
        summary.append(f"库级元守卫（技能体检+接线覆盖率）：红灯 {r} · 黄灯 {y}")

    step_force_card()

    if dirs:
        r, y = step_order_gate(dirs)
        total_red += r; total_yellow += y
        summary.append(f"项目级顺序门禁：红灯 {r} · 黄灯 {y}（目录 ×{len(dirs)}）")

    if projects:
        r, y = step_project(projects)
        total_red += r; total_yellow += y
        summary.append(f"钩子机检：红灯 {r} · 黄灯 {y}")

    if scripts:
        r, y = step_script(scripts)
        total_red += r; total_yellow += y
        summary.append(f"场级机检（叙事场粒度/转折/切点载体）：红灯 {r} · 黄灯 {y}")

    if segs:
        r, y, _ = step_seg(segs)
        total_red += r; total_yellow += y
        summary.append(f"一键体检+Ref2VA槽位+内容密度+连贯性：红灯 {r} · 黄灯 {y}")


    if rollups:
        r, y = step_length_budget(rollups)
        total_red += r; total_yellow += y
        summary.append(f"长度预算机检：红灯 {r} · 黄灯 {y}（合排稿 ×{len(rollups)}）")

    # H3 提交前综合闸：画风 A1 + 结构 L1-L6 + 音频 C1-C3。
    # segs 已包含 rollups（classify 见 detailed_description 即归 seg，rollups 多段必含之），
    # 故只跑一次；结构由本步独占（删 step_h3_six，避免同源自 check_h3_six 的红灯双计）。
    if segs:
        r, y = step_h3_submit_gate(segs)
        total_red += r; total_yellow += y
        summary.append(f"H3提交前综合闸（画风+结构+音频）：红灯 {r} · 黄灯 {y}（H3 文件 ×{len(segs)}）")

    if workflows:
        r, y = step_workflow(workflows)
        total_red += r; total_yellow += y
        summary.append(f"LoRA 8-step 审计：红灯 {r} · 黄灯 {y}")

    # ③ ComfyUI 重启纪律状态：每次跑都展示当前段数 + 阈值提醒（只读，避免重检翻倍）
    dr, dy = step_discipline_status()
    total_red += dr; total_yellow += dy
    if dr or dy:
        summary.append(f"ComfyUI重启纪律：红灯 {dr} · 黄灯 {dy}")

    if videos:
        for v in videos:
            if not os.path.exists(v):
                # 2026-11-12 修 BUG：原为 print + continue，红数不增 —— 「--post 路径写错」
                # 会得到「✅ 机械全过 RESULT_PIPELINE=OK」，等于没体检的片子算过。
                print(f"🚫 视频不存在: {v} → 计 1 红（未体检，不许判 OK）")
                total_red += 1
                summary.append(f"生成后[{os.path.basename(v)}]：红灯 1（文件不存在）")
                continue
            r, y, _ = step_video(v, prev, box)
            total_red += r; total_yellow += y
            summary.append(f"生成后[{os.path.basename(v)}]：红灯 {r} · 黄灯 {y}")

    # 生成后闭环：判断证据机检（给了 --evidence 才跑）
    if evidence:
        r, y = step_evidence(evidence)
        total_red += r; total_yellow += y
        summary.append(f"判断证据机检：红灯 {r} · 黄灯 {y}")

    # 按需门禁：吃 workflow / 目录 / 角色清单 / 设计卡 / 剧本稿 / 投喂稿，没给参数会明确打印 SKIP（不等于通过）
    r, y = step_ondemand_gates(feed_check, drive, role, expect, soul, act, lines)
    total_red += r; total_yellow += y
    if feed_check or drive or role or expect or soul or act or lines:
        summary.append(f"按需门禁（投喂自检/推进/角色圣经/追看驱动/人物灵魂/表演门禁/台词零丢失）：红灯 {r} · 黄灯 {y}")

    # J-L6 / J-L7（2026-11-10 接入，灭「造了没接」第 5 次复发）
    if files:
        r, y = step_conflict_intensity(files)
        total_red += r; total_yellow += y
        if r or y:
            summary.append(f"冲突强度机检（J-L6）：红灯 {r} · 黄灯 {y}")
    if files:
        r, y = step_storyboard(files)
        total_red += r; total_yellow += y
        if r or y:
            summary.append(f"分镜表机检（J-L7）：红灯 {r} · 黄灯 {y}")

    # 交付汇总 + 三停点
    print("=" * 64)
    print("交付汇总")
    print("-" * 64)
    print(f"机检:   红灯 {total_red} · 黄灯 {total_yellow}")
    summary.append(f"合计：红灯 {total_red} · 黄灯 {total_yellow}")

    if total_red > 0:
        print()
        print("🚫 红灯未清零 → 禁止交付。修完必须重跑本命令。")
        print("RESULT_PIPELINE=BLOCK")
        summary.append("结论：BLOCK（红灯未清零）")
        append_summary("流水线", summary)
        print("=" * 64)
        return 1

    print()
    print("✅ 机械环节全过。剩下三下必须人拍：")
    print("    ① 结构钩子成不成 —— 这一集的钩子有没有让人想往下看")
    print("    ② 关键节拍赌注立没立住 —— 打戏/对峙的赌注是什么、押在谁身上")
    print("    ③ 交付前红黄灯认不认 —— 黄灯逐条确认可否接受，写明理由")
    print()
    if total_yellow:
        print(f"⚠️ 有 {total_yellow} 条黄灯待逐条确认（黄灯不阻塞，但必须写理由）。")
    print("RESULT_PIPELINE=OK")
    summary.append("结论：OK（机械全过，待三停点人拍）")
    append_summary("流水线", summary)
    print("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
