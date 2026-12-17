# -*- coding: utf-8 -*-
"""
drama_runner.py — AI 短剧统一流水线编排器（薄层）

把 short-drama-pipeline 的阶段路由从「提示」变成「真能一键跑通」：
  init   : 建项目骨架（15 个阶段 / 16 个唯一目录，3' 复用 3_投喂 + manifest.json + 运行日志）
  run    : 对某阶段产物跑对应 check 脚本，解析 ASCII 结果标记，红灯拦停
  status : 打印 manifest（各阶段文件 / 红黄 / 状态）
  next   : 给出下一个该做的阶段
  verify : 把各阶段已存在的产物一次性跑完对应 check 并汇总

设计原则：本脚本只做「串联 + 拦停 + 记录」，不重新发明任何机检逻辑；
所有判断权在各技能自己的 check 脚本。权威映射见 registry.json / SCOPE.md。
结果标记一律认 ASCII（RESULT_RED= / RESULT_YELLOW= / RESULT_PIPELINE=），
解析不到时退回「退出码非 0 即红 / 命中 FAIL 计数」，绝不默认通过。
"""
import os
import re
import sys
import json
import subprocess
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)            # short-drama-pipeline
SKILLS_DIR = os.path.dirname(SKILL_ROOT)      # ~/.workbuddy/skills
PY = sys.executable

# 格式契约（2026-11-07）：检查器声明「我吃什么」，路由层按声明裁决。
# 缺失时 fail-open（所有检查器照跑）+ 大声告警——不许因为少一个模块就悄悄少跑门。
if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:
    import 格式契约 as 契约
except Exception as _e:                        # noqa: BLE001
    契约 = None
    print("⚠ 格式契约.py 未加载（%s）→ 跳过格式裁决，全部检查器照跑。" % _e)

FOLDERS = {
    "0": "0_需求", "0.5": "0.5_扒剧", "0'": "0_诊断",
    "1": "1_剧本", "1.5": "1.5_站位", "1'": "1_闸门", "1.8": "1.8_角色",
    "2": "2_镜头", "2'": "2_闸门", "3": "3_投喂", "3'": "3_投喂", "3.5": "3.5_出图", "3.6": "3.6_段缝",
    "4": "4_生成", "4'": "4_验片", "4.5": "4.5_配音", "5": "5_质检", "6": "6_发布",
}


def sd(name):
    return os.path.join(SKILLS_DIR, name)


# check 元组 = (label, cmd模板, s_skill, s2_skill, soft)
# 模板占位符：{F}=产物文件  {S}=s_skill 的 scripts 目录  {S2}=s2_skill 的 scripts 目录  {SCRIPT}=配套脚本
STAGES = [
    {"id": "0", "skill": "short-drama-pipeline", "name": "需求解析",
     "gate": "锁画幅/题材参数 + 五问卡落表", "manual": True, "optional": False, "checks": [
        ("五问卡落表完整性", '{PY} "{S}/scripts/五问卡检查.py" "{F}"',
         "ai-director-craft", None, False),
        ("判断证据表质量(软)", '{PY} "{S}/scripts/判断证据机检.py" "{F}"',
         "ai-director-craft", None, True),
    ]},
    # 2026-11-09 第五十轮接线审计：FOLDERS 里早有 `0.5_扒剧` / `0_诊断` 两个目录，
    # STAGES 却没有对应阶段 —— init 建空目录、next 永不提示、verify 永不跑，
    # short-drama-teardown 与甩片诊断两条轨「挂在注册表上却进不了线」。
    # 补成 optional：有产物才跑硬门，没产物不拦主链（与 1.5/1.8/3.6 同规格）。
    {"id": "0.5", "skill": "short-drama-teardown", "name": "扒剧/取片(可选轨)",
     "gate": "逐字稿忠实度 V1~V5（字幕 ↔ 逐字稿一一对应）", "manual": False,
     "optional": True, "checks": [
        ("扒剧逐字稿忠实度 V1~V5", '{PY} "{S}/scripts/逐字稿校验.py" --srt "{F}" --script "{SCRIPT}"',
         "short-drama-teardown", None, False),
    ]},
    {"id": "0'", "skill": "ai-director-craft", "name": "甩片诊断(废片→翻车实证库)",
     "gate": "判断证据表质量（诊断轨硬门；stage 0 那条只是软门，输入不同不双计）",
     "manual": False, "optional": True, "checks": [
        ("判断证据机检(诊断轨硬门)", '{PY} "{S}/scripts/判断证据机检.py" "{F}"',
         "ai-director-craft", None, False),
    ]},
    {"id": "1", "skill": "short-drama-factory", "name": "剧本创作",
     "gate": "E1~E26 + S1~S8", "manual": False, "optional": False, "checks": [
        ("factory E1~E26", '{PY} "{S}/scripts/validate_episode.py" "{F}" --format {FMT}',
         "short-drama-factory", None, False),
        ("ai-director-craft 剧本层机检(script_check)", '{PY} "{S}/scripts/script_check.py" "{F}"',
         "ai-director-craft", None, False),
        # A1 断链修复（2026-11-07）：剧本 md → novel-staging 三件骨架（script/outline/art）。
        # soft：解析告警不拦停；已存在的骨架默认跳过（防覆盖认图/排位手工成果）。
        # --outdir 必须落项目里（2026-11-07 修）：缺省是「源剧本同级 staging/」，
        # 那会把产物写进真实项目目录旁边，污染源码区且 runner 找不到。
        ("剧本→站位骨架(直通 novel-staging)", '{PY} "{S}/scripts/剧本转站位骨架.py" "{F}" --outdir "{PROJ}/1.5_站位"',
         "short-drama-pipeline", None, True),
    ]},
    {"id": "1.5", "skill": "novel-staging", "name": "开场站位(群戏触发)",
     "gate": "8 道门", "manual": False, "optional": True, "checks": [
        ("novel-staging checkup", 'node "{S}/scripts/novel-staging.mjs" checkup "{F}" --script "{SCRIPT}"',
         "novel-staging", None, False),
    ]},
    {"id": "1'", "skill": "ai-director-craft", "name": "闸门1 生成前强制卡",
     "gate": "因果三问+台词意图三问", "manual": True, "checks": []},
    # 2026-11-08 审计接线（角色资产轨）：此前 role-prompt-craft 装在磁盘上，
    # 既不在 registry 也不在 STAGES —— 角色卡是「做完没人接、做错没门禁」的悬空手艺。
    # 下游 stage 3.5 只校「槽位齐不齐、图在不在」，不校「角色词本身对不对」，
    # 所以必须单独立阶段，否则《凤血重燃》那类四格卡返工只能靠人眼。
    # optional：纯扒剧 / 无角色设计的项目可跳，不因此拦停；有产物则硬门照拦。
    {"id": "1.8", "skill": "role-prompt-craft", "name": "角色资产(设定卡/提示词)",
     "gate": "四格版式 0 红 + 资产索引齐", "manual": False, "optional": True, "checks": [
        ("角色卡四格版式(check_role_card)", '{PY} "{S}/scripts/check_role_card.py" "{F}"',
         "role-prompt-craft", None, False),
        ("角色资产归整(sync_assets, 软：只是索引/快照体检，不判角色好坏)",
         '{PY} "{S}/scripts/sync_assets.py"', "role-prompt-craft", None, True),
    ]},
    {"id": "2", "skill": "h3-shot-detail", "name": "镜头级细节",
     "gate": "R1~R16", "manual": False, "optional": False, "checks": [
        ("h3-shot-detail R1~R16", '{PY} "{S}/scripts/skeleton_guard.py" "{F}"',
         "h3-shot-detail", None, False),
        ("forest-laoli-h3 防崩 H29-H33(硬拦停)", '{PY} "{S2}/scripts/h3_lint.py" "{F}" --duration {DUR} --skip H4,H5,H6,H7',
         None, "forest-laoli-h3", False),
        # 2026-11-08 补接线：喂稿可拍性预检.py 早在 registry 里登记，但
        # 格式契约没登记、runner 没挂、回归集没跑 —— 典型的「做完了没人接」悬空。
        # P1~P5 判的是英文 H3 喂稿的物理可拍性（总述段实体/单镜动作数/过程动词/
        # 材质冲突/可读小字），来自第一次真成片验片的 5 类实际翻车。
        ("喂稿可拍性预检 P1~P5", '{PY} "{S}/scripts/喂稿可拍性预检.py" "{F}"',
         "ai-director-craft", None, False),
    ]},
    {"id": "2'", "skill": "sd-qc-engine", "name": "闸门2 H3机检",
     "gate": "0红0黄", "manual": False, "optional": False, "checks": [
        ("sd-qc gate_check --model h3", '{PY} "{S}/scripts/gate_check.py" "{F}" --model h3 --mode M1',
         "sd-qc-engine", None, False),
    ]},
    {"id": "3", "skill": "minimax", "name": "投喂 H3六段式",
     "gate": "格式唯一权威(check_h3) + 叙事 + 内容", "manual": False, "optional": False, "checks": [
        ("H3 六段式校验(check_h3 唯一权威)", '{PY} "{S}/scripts/check_h3.py" "{F}"',
         "ai-director-craft", None, False),
        ("叙事审查(因果/台词意图红线)", '{PY} "{S}/scripts/叙事审查.py" "{F}"',
         "ai-director-craft", None, False),
        ("H3 内容机检(h3_content_check 五合一)", '{PY} "{S}/scripts/h3_content_check.py" "{F}"',
         "ai-director-craft", None, False),
    ]},
    # 2026-11-06 接线（审计发现「双门禁断裂」）：此前 一键体检.py 只在
    # ai-director-craft/SKILL.md 与 流水线.py 里被要求，总控 STAGES 从不调用，
    # 近 5 轮新增的 EB1/CC/SA 等检查器在「按总控交付」这条路全部落空。
    # 独立成阶段而非塞进 stage 3：不与 stage 3 已有的 check_h3 / 叙事审查 重复计红，
    # 且不动现有 17 个调用（零回归风险）。产物复用 3_投喂 目录，不新增放文件的地方。
    {"id": "3'", "skill": "ai-director-craft", "name": "闸门3 文字层十件套",
     "gate": "一键体检 10 件 + 爆款率，0 红（JSON 分镜表自动分流）", "manual": False, "optional": False, "checks": [
        ("一键体检(文字层十件套)", '{PY} "{S}/scripts/一键体检.py" "{F}"',
         "ai-director-craft", None, False),
    ]},
    {"id": "3.5", "skill": "minimax", "name": "参考图生成(Ref2VA)",
     "gate": "Ref2VA 参考图≤9槽位齐备 + 图已落盘", "manual": False, "optional": False, "checks": [
        ("Ref2VA 槽位一致性(ref2va_slot_check)", '{PY} "{S2}/scripts/ref2va_slot_check.py" "{F}"',
         "minimax", "ai-director-craft", False),
        ("Ref2VA 资产契约(asset_manifest_check)", '{PY} "{S}/scripts/asset_manifest_check.py" "{F}"',
         "minimax", None, False),
    ]},
    {"id": "3.6", "skill": "ai-director-craft", "name": "段缝一致性(连续剧)",
     "gate": "相邻段逻辑承接/四锚一致", "manual": False, "optional": True, "checks": [
        ("跨段连续性机检(continuity_check)", '{PY} "{S}/scripts/continuity_check.py" "{F}" "{SCRIPT}"',
         "ai-director-craft", None, False),
    ]},
    {"id": "4", "skill": "comfyui-run", "name": "生成执行",
     "gate": "有人声/运动", "manual": True, "checks": []},
    {"id": "4'", "skill": "comfyui-run", "name": "渲后验片",
     "gate": "有人声/运动 + 成片无病", "manual": False, "optional": False, "checks": [
        ("comfyui verify_render", '{PY} "{S}/scripts/verify_render.py" "{F}"',
         "comfyui-run", None, False),
        ("生成后体检(成片病)", '{PY} "{S}/scripts/生成后体检.py" "{F}"',
         "ai-director-craft", None, False),
        ("文字稳定性(画面字蠕动)", '{PY} "{S}/scripts/文字稳定性.py" "{F}"',
         "ai-director-craft", None, False),
    ]},
    {"id": "4.5", "skill": "minimax", "name": "配音(TTS)",
     "gate": "TTS 音频齐备", "manual": True, "checks": []},
    {"id": "5", "skill": "sd-qc-engine", "name": "成片质检+后期",
     "gate": "段数×时长对得上 / 有音轨 / 画幅 / 响度", "manual": False, "optional": False, "checks": [
        ("sd-qc episode_qc(成片总检,输入是视频不是稿)", '{PY} "{S}/scripts/episode_qc.py" "{F}" {EXTRA}',
         "sd-qc-engine", None, False),
    ]},
    {"id": "6", "skill": "short-drama-pipeline", "name": "发布",
     "gate": "发布前核查红灯归零 + 人工确认上传", "manual": True, "checks": [
        ("发布前核查(时长/画幅/首尾静止)", '{PY} "{S}/scripts/发布前核查.py" "{F}"',
         "short-drama-pipeline", None, False),
    ]},
]

STAGE_BY_ID = {s["id"]: s for s in STAGES}

# 权威门（2026-11-07）：格式不匹配时，补充门可以让路，权威门不许让路。
# 例：stage 3 闸门写的是「格式唯一权威(check_h3)」，若因输入是合排稿而跳过，
# 本阶段就不能算过 —— 否则「没检查」被包装成「检查通过」。
# 只列那些「跳了就等于本阶段没把关」的检查器；单检查器阶段已由全 SKIP 守卫覆盖。
REQUIRED_CHECKERS = {
    "3": ["check_h3.py"],
}


def load_manifest(project):
    p = os.path.join(project, "manifest.json")
    if not os.path.isfile(p):
        return {}
    with io_open(p, encoding="utf-8") as f:
        return json.load(f)


def save_manifest(project, m):
    p = os.path.join(project, "manifest.json")
    with io_open(p, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)


def io_open(path, mode="r", encoding="utf-8"):
    import io as _io
    return _io.open(path, mode, encoding=encoding)


def parse_result(out, rc):
    """多源解析 check 脚本的红/黄结果。

    优先级：
      1) 标准 ASCII 标记：RESULT_RED=N / RESULT_YELLOW=M（最稳，优先）
      2) 本地化摘要计数：红(必须修):N / 黄(建议修):N / FAIL=N / WARN=N
      3) 兜底：无计数时看关键词 + 退出码（含 FAIL→红；仅 WARN/建议→黄；
         其余 rc!=0→红）。绝不默认通过。
    """
    # 1) 标准标记优先
    m = re.search(r"RESULT_RED=(\d+)", out)
    red = int(m.group(1)) if m else None
    m = re.search(r"RESULT_YELLOW=(\d+)", out)
    yellow = int(m.group(1)) if m else None
    if red is not None or yellow is not None:
        return (red or 0), (yellow or 0)
    # 2) 本地化摘要计数
    red = 0
    yellow = 0
    m = re.search(r"红\(必须修\)[:：]\s*(\d+)", out)
    if m:
        red = int(m.group(1))
    m = re.search(r"FAIL[ =:]+(\d+)", out)
    if m:
        red = max(red, int(m.group(1)))
    m = re.search(r"黄\(建议修\)[:：]\s*(\d+)", out)
    if m:
        yellow = int(m.group(1))
    m = re.search(r"WARN[ =:]+(\d+)", out)
    if m:
        yellow = max(yellow, int(m.group(1)))
    # 3) 兜底：无计数时
    if red == 0 and yellow == 0:
        # ★ 先把「计数为 0 的提及」洗掉（2026-11-07 修）：旧实现在兜底分支里数 FAIL 字样，
        # 于是 gate_check 打印「汇总：FAIL=0 WARN=0」「0 FAIL 0 WARN」时被数成 2 条红 ——
        # 路由层自己造红。凡是 `FAIL=0` / `0 FAIL` 这种「说了但没发生」的字样一律先抠掉。
        _scrub = re.sub(r"\b(FAIL|WARN)\b\s*[=:]\s*0\b", " ", out)
        _scrub = re.sub(r"\b0\s+(FAIL|WARN)\b", " ", _scrub)
        if rc != 0 or re.search(r"\bFAIL\b", _scrub):
            fails = len(re.findall(r"\bFAIL\b", _scrub))
            reds = len(re.findall(r"\[红\]|🔴|红\(必须修\)", _scrub))
            if fails or reds:
                red = max(1, fails + reds)
            elif re.search(r"\[黄\]|🟡|WARN|预警|建议修|建议换|建议压|建议补", _scrub):
                yellow = 1
            elif rc != 0:
                red = 1
    return red, yellow


def run_check(label, tmpl, s_skill, s2_skill, soft, filepath, script_path, fmt, dur, extra="", project=""):
    """跑单个检查器。返回 (red, yellow, out, skipped)。

    skipped=True 表示格式契约判定「这个检查器吃不下这种输入」，未执行。
    跳过不等于通过：run_stage 里整阶段全跳要单独判 SKIP，不许落 PASS。
    """
    s_dir = sd(s_skill) if s_skill else ""
    s2_dir = sd(s2_skill) if s2_skill else ""
    cmd = tmpl.format(PY=PY, F=filepath, S=s_dir, S2=s2_dir,
                      SCRIPT=script_path or "", FMT=fmt or "auto", DUR=dur or 10,
                      EXTRA=extra or "", PROJ=project or "")
    # ★ 格式契约裁决（2026-11-07）：吃不下就不跑，并说清为什么。
    if 契约 is not None and filepath:
        v = 契约.verdict(tmpl, filepath)
        if v["action"] == "SKIP":
            return 0, 0, ("⏭ [格式契约] %s 未执行 —— 输入是 %s（%s）\n   理由：%s"
                          % (v["checker"], v["fmt"]["kind"], v["fmt"]["ev"], v["why"])), True
    import shutil
    if cmd.strip().startswith("node") or "node " in cmd:
        if shutil.which("node") is None:
            return 0, 1, ("⚠ node 未安装（novel-staging 为 Node 运行时）。站位检查跳过——这是可选阶段，"
                          "不影响主线。若要启用请安装 Node.js 并加入 PATH。"), False
    print("  >> [%s] %s" % (label, cmd))
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")   # 子进程中文输出别按 cp936 编
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env)
    except Exception as e:  # noqa
        return 1, 0, "执行异常: %s" % e, False
    out = (r.stdout or "") + "\n" + (r.stderr or "")
    red, yellow = parse_result(out, r.returncode)
    if soft and red > 0:
        return 0, yellow, out, False  # 补充机检不拦停，仅记录黄
    return red, yellow, out, False


def run_stage(project, stage_id, filepath, script_path=None, ok=False, fmt="auto", dur=10, extra=""):
    st = STAGE_BY_ID.get(stage_id)
    if not st:
        print("未知阶段: %s" % stage_id)
        return 2

    # ★ 输入前置预检（2026-11-07）：此前传错路径时下游脚本各自瞎报（stage 1.5/3.6 实测），
    #   红灯来源不明。现在先卡路径，不进任何检查器。
    if filepath and not os.path.isfile(filepath):
        print("🛑 阶段 %s（%s）输入文件不存在：%s" % (stage_id, st["name"], filepath))
        print("   先核对路径（用绝对路径），本次未执行任何检查器，未写 manifest。")
        return 2
    if script_path and not os.path.isfile(script_path):
        print("🛑 阶段 %s（%s）配套文件不存在：%s" % (stage_id, st["name"], script_path))
        print("   本次未执行任何检查器，未写 manifest。")
        return 2

    total_red = 0
    total_yellow = 0
    logs = []
    skipped = []
    skipped_keys = []

    for (label, tmpl, s_skill, s2_skill, soft) in st["checks"]:
        red, yellow, out, was_skip = run_check(label, tmpl, s_skill, s2_skill, soft,
                                               filepath, script_path, fmt, dur, extra, project)
        if was_skip:
            skipped.append(label)
            skipped_keys.append(契约.checker_key(tmpl) if 契约 else label)
        total_red += red
        total_yellow += yellow
        logs.append("==== %s | red=%d yellow=%d%s ====\n%s"
                    % (label, red, yellow, " SKIP" if was_skip else "", out[-1500:]))

    if st["checks"]:
        with io_open(os.path.join(project, "pipeline.log"), "a", encoding="utf-8") as f:
            f.write("\n\n### stage %s %s%s @ %s\n" % (
                stage_id, st["name"], "（人工闸门机检）" if st["manual"] else "", _now()))
            f.write("\n".join(logs))

    # ★ 全 SKIP 守卫（2026-11-07）：整阶段没有一个检查器适配这个输入 → 不许落 PASS。
    #   这是防假绿的最后一环：前面契约层每次跳过都打印理由，但若全跳还报 PASS，
    #   等于把「没检查」包装成「检查通过」。
    all_skip = bool(st["checks"]) and len(skipped) == len(st["checks"])
    if all_skip:
        fp = 契约.detect(filepath) if 契约 else {"kind": "?", "ev": "契约模块缺失"}
        m = load_manifest(project)
        m[stage_id] = {"file": filepath or "", "status": "SKIP(无适配门禁)",
                       "red": 0, "yellow": 0, "skipped": skipped,
                       "gate": st["gate"], "ts": _now()}
        save_manifest(project, m)
        print("⏭ 阶段 %s（%s）没有任何适配的检查器 —— 未判通过，也未判失败。" % (stage_id, st["name"]))
        print("   输入被判为 %s（%s）。跳过的检查器：%s" % (fp["kind"], fp["ev"], "、".join(skipped)))
        print("   这不是绿灯：本阶段实质上没有门禁。要么换对格式的产物，要么给这种格式配检查器。")
        return 3

    # ★ 权威门守卫（2026-11-07）：补充门可以让路，权威门不让。
    missed_required = [k for k in REQUIRED_CHECKERS.get(stage_id, []) if k in skipped_keys]
    if missed_required:
        fp = 契约.detect(filepath) if 契约 else {"kind": "?", "ev": "契约模块缺失"}
        m = load_manifest(project)
        m[stage_id] = {"file": filepath or "", "status": "SKIP(权威门禁未执行)",
                       "red": total_red, "yellow": total_yellow, "skipped": skipped,
                       "gate": st["gate"], "ts": _now()}
        save_manifest(project, m)
        print("⏭ 阶段 %s（%s）的权威门禁未执行：%s" % (stage_id, st["name"], "、".join(missed_required)))
        print("   输入被判为 %s（%s）。本阶段不能判过 —— 闸门写的就是这条门。" % (fp["kind"], fp["ev"]))
        print("   若是合排稿，请拆成逐段 SEGxx.md 分别跑 stage 3。")
        return 3

    if st["manual"]:
        # 人工闸门：机检照跑（2026-11-07 改造——此前 manual 直接跳过 checks，
        # stage 6 发布闸门形同虚设）；红灯时不许人工放行。
        m = load_manifest(project)
        rec = {"file": filepath or "", "red": total_red, "yellow": total_yellow,
               "gate": st["gate"], "ts": _now()}
        if skipped:
            rec["skipped"] = skipped
        if ok and total_red > 0:
            rec["status"] = "BLOCKED(人工放行被机检否决)"
            m[stage_id] = rec
            save_manifest(project, m)
            print("🛑 阶段 %s（%s）机检红灯 %d 条 → 不许人工放行！先清零红灯。" % (stage_id, st["name"], total_red))
            return 2
        if not ok:
            rec["status"] = "待人工确认"
            m[stage_id] = rec
            save_manifest(project, m)
            if total_red > 0:
                print("阶段 %s（%s）人工闸门机检红灯 %d 条（黄 %d）——先清零再 --ok 放行。" % (stage_id, st["name"], total_red, total_yellow))
            else:
                print("阶段 %s（%s）为人工闸门（机检红 %d / 黄 %d），已记录「待人工确认」。带 --ok 可标记通过。" % (stage_id, st["name"], total_red, total_yellow))
            return 0
        rec["status"] = "PASS(人工)"
        m[stage_id] = rec
        save_manifest(project, m)
        print("阶段 %s（%s）已人工标记通过（机检红 %d / 黄 %d）。" % (stage_id, st["name"], total_red, total_yellow))
        return 0

    status = "BLOCKED" if total_red > 0 else "PASS"
    m = load_manifest(project)
    rec = {"file": filepath, "status": status, "red": total_red, "yellow": total_yellow,
           "gate": st["gate"], "ts": _now()}
    if skipped:
        rec["skipped"] = skipped
    m[stage_id] = rec
    save_manifest(project, m)
    if total_red > 0:
        print("🛑 阶段 %s（%s）红灯 %d 条 → 拦停！先清零再进下一阶段。" % (stage_id, st["name"], total_red))
        print("    黄灯 %d 条（需逐条写明理由）。详见 pipeline.log" % total_yellow)
        if skipped:
            print("    （另有 %d 个检查器因格式不匹配跳过：%s）" % (len(skipped), "、".join(skipped)))
        return 1
    print("✅ 阶段 %s（%s）通过：红 0 / 黄 %d。" % (stage_id, st["name"], total_yellow))
    if skipped:
        print("    （%d 个检查器因格式不匹配跳过：%s —— 这些门本阶段没把关）"
              % (len(skipped), "、".join(skipped)))
    return 0


def _now():
    return __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def cmd_self_test():
    """路由层自检：结果解析 + 格式契约联动。这两个东西错了，全部红灯都不可信。"""
    cases = [
        ("汇总：FAIL=0  WARN=0  INFO=0", 0, (0, 0)),
        ("六道闸门全过（0 FAIL 0 WARN）", 0, (0, 0)),
        ("RESULT_RED=3 RESULT_YELLOW=2", 0, (3, 2)),
        ("FAIL 9 条\nWARN 3 条", 1, (9, 3)),
        ("未找到投喂单元", 2, (1, 0)),
        ("红(必须修): 4\n黄(建议修): 1", 1, (4, 1)),
        ("全部通过", 0, (0, 0)),
    ]
    bad = 0
    print("— parse_result（结果标记解析）—")
    for out, rc, want in cases:
        got = parse_result(out, rc)
        ok = got == want
        bad += 0 if ok else 1
        print("  %s %-40r rc=%d → %s" % ("✅" if ok else "❌", out[:40], rc, got))
    print("— 格式契约（模块可加载 + 能裁决）—")
    if 契约 is None:
        print("  ❌ 格式契约.py 未加载")
        bad += 1
    else:
        print("  ✅ 已加载，声明 %d 个检查器契约" % len(契约.CONTRACTS))
        print("  ✅ 未声明检查器默认放行：%s" % 契约.verdict("__不存在__.py", __file__)["action"])
    print("— 阶段表完整性 —")
    miss = [s["id"] for s in STAGES if s["id"] not in FOLDERS]
    # ⚠️ 2026-11-08：此前这里写死「15 阶段」，加 stage 1.8 后仍报 15 —— 数不准＝假绿。
    # 改成动态计数，以后加阶段不必记得回来改文案。
    print("  %s %d 阶段目录映射%s" % ("✅" if not miss else "❌", len(STAGES),
                                    "" if not miss else "缺：" + ",".join(miss)))
    bad += 1 if miss else 0
    # ★ 接线覆盖率守卫（2026-11-09）：阶段数对得上 ≠ 技能真接上了。
    # registry.meta_gates 写明本 self-test 会调它，这里必须真调，不许只写声明。
    print("— 跨技能接线覆盖率（K0~K8）—")
    wg = os.path.join(SKILLS_DIR, "short-drama-pipeline", "scripts", "接线覆盖机检.py")
    if not os.path.isfile(wg):
        print("  ❌ 接线覆盖机检.py 不存在（库级守卫被删）")
        bad += 1
    else:
        try:
            r = subprocess.run([PY, wg], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=300)
            out = (r.stdout or "") + (r.stderr or "")
            m = re.search(r"RESULT_RED=(\d+)\s+RESULT_YELLOW=(\d+)", out)
            if m and int(m.group(1)) == 0:
                print("  ✅ 接线拓扑 0 红（黄 %d）" % int(m.group(2)))
            else:
                print("  ❌ 接线拓扑有红 / 未输出结果：" + out.strip()[-300:])
                bad += 1
        except Exception as e:
            print("  ❌ 接线覆盖机检执行失败：%s" % e)
            bad += 1
    print("\n%s（%d 项失败）" % ("self-test PASS" if bad == 0 else "self-test FAIL", bad))
    return 0 if bad == 0 else 1


def cmd_init(project):
    if not os.path.isdir(project):
        os.makedirs(project)
    for sid, folder in FOLDERS.items():
        d = os.path.join(project, folder)
        if not os.path.isdir(d):
            os.makedirs(d)
    # 参考图资产目录：Ref2VA 槽位图落这里，index.json 契约由 asset_manifest_check --init 生成
    for extra in ("assets/ref2va",):
        d = os.path.join(project, extra)
        if not os.path.isdir(d):
            os.makedirs(d)
    save_manifest(project, {})
    with io_open(os.path.join(project, "pipeline.log"), "w", encoding="utf-8") as f:
        f.write("# AI 短剧流水线运行日志 @ %s\n" % _now())
    print("已初始化项目骨架：%s" % os.path.abspath(project))
    print("阶段目录：")
    for sid, folder in FOLDERS.items():
        print("  %s %s → %s/" % (sid, STAGE_BY_ID.get(sid, {}).get("name", ""), folder))
    print("  (资产) Ref2VA 参考图 + index.json 契约 → assets/ref2va/")
    print("\n用法：把每阶段产物放进对应目录，然后 `python drama_runner.py run <阶段id> <产物文件>`")


def find_file_for_stage(project, stage_id):
    folder = os.path.join(project, FOLDERS.get(stage_id, stage_id))
    if not os.path.isdir(folder):
        return None
    exts = (".md", ".txt", ".json", ".mp4", ".mov", ".srt")
    names = sorted(os.listdir(folder))
    # 3' 是文字层闸门：目录里混放分镜表 .json 时，按文件名字典序会先命中 json，
    # 一键体检随即走 JSON 分流（只跑两件）→ 十件套静默不跑 = 假绿。
    # 故本阶段按扩展名优先级取稿；其余阶段维持原字典序，避免影响 stage 5 取视频。
    if stage_id == "3'":
        for ext in (".md", ".txt", ".json"):
            for fn in names:
                if fn.lower().endswith(ext):
                    return os.path.join(folder, fn)
        return None
    for fn in names:
        if fn.lower().endswith(exts):
            return os.path.join(folder, fn)
    return None


def cmd_status(project):
    m = load_manifest(project)
    print("%-5s %-22s %-16s %-5s %-5s %s" % ("阶段", "名称", "状态", "红", "黄", "文件"))
    print("-" * 86)
    for st in STAGES:
        sid = st["id"]
        rec = m.get(sid) or {}
        line = "%-5s %-22s %-16s %-5s %-5s %s" % (
            sid, st["name"][:22], rec.get("status", "—"),
            rec.get("red", "-"), rec.get("yellow", "-"),
            os.path.basename(rec.get("file", "")) or "")
        print(line)
        if rec.get("skipped"):
            print("      ⏭ 跳过（格式不匹配）：%s" % "、".join(rec["skipped"]))
    blocked = [s["id"] for s in STAGES if (m.get(s["id"]) or {}).get("status") == "BLOCKED"]
    if blocked:
        print("\n🛑 拦停阶段：%s — 清零后再继续。" % ", ".join(blocked))
    no_gate = [s["id"] for s in STAGES if str((m.get(s["id"]) or {}).get("status", "")).startswith("SKIP")]
    if no_gate:
        print("\n⏭ 无适配门禁阶段：%s — 这些阶段没有真正把关（不是绿灯）。" % ", ".join(no_gate))


def cmd_next(project):
    m = load_manifest(project)
    for st in STAGES:
        rec = m.get(st["id"])
        if not rec or rec.get("status") not in ("PASS", "PASS(人工)"):
            # 可选轨（扒剧 / 站位 / 角色资产 / 诊断 / 段缝）没产物时不该卡住主链：
            # 它们本来只在「这条轨真跑了」时才需要过门；有产物则照常提示。
            if st.get("optional") and not find_file_for_stage(project, st["id"]):
                continue
            print("下一步做：阶段 %s（%s）｜闸门：%s" % (st["id"], st["name"], st["gate"]))
            print("  产物放：%s/  手动：`python drama_runner.py run %s <文件>`"
                  % (FOLDERS.get(st["id"], st["id"]), st["id"]))
            return 0
    print("全部阶段已通过 ✅")
    return 0


def cmd_verify(project):
    m = load_manifest(project)
    overall_red = 0
    no_gate = []
    for st in STAGES:
        sid = st["id"]
        if st["manual"]:
            continue
        fp = find_file_for_stage(project, sid)
        companion = None
        if sid == "0.5":
            # 扒剧忠实度门禁吃**两个文件**（原始字幕当基准 + 逐字稿）。
            # find_file_for_stage 只返回单文件，故这里在编排层补配套，
            # 缺任一半都明确记「无门禁」，不许静默当作过了。
            folder = os.path.join(project, FOLDERS[sid])
            fs = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
            srts = [x for x in fs if x.lower().endswith((".srt", ".vtt"))]
            mds = [x for x in fs if x.lower().endswith((".md", ".txt"))]
            if srts and mds:
                fp = os.path.join(folder, srts[0])
                companion = os.path.join(folder, mds[0])
            else:
                print("· 阶段 0.5 需成对产物（字幕 .srt + 逐字稿 .md），缺一半 → 记为无门禁")
                no_gate.append(sid)
                continue
        if not fp:
            print("· 阶段 %s 无产物，跳过" % sid)
            continue
        rc = run_stage(project, sid, fp, companion)
        rec = load_manifest(project).get(sid, {})
        overall_red += rec.get("red", 0)
        # ★ SKIP 阶段不是绿（2026-11-07）：它 red=0 但不代表过关，
        #   旧版 verify 会把它一起算成「全绿」，等于把「没检查」报告成「检查通过」。
        if str(rec.get("status", "")).startswith("SKIP") or rc == 3:
            no_gate.append(sid)
    if overall_red > 0:
        print("\n🛑 verify 发现红灯，详见 pipeline.log 与 status。")
        return 1
    if no_gate:
        print("\n⏭ verify 通过（无红），但 %d 个阶段没有真正把关：%s —— 不是全绿。"
              % (len(no_gate), ", ".join(no_gate)))
        return 3
    print("\n✅ verify 全绿。")
    return 0


def main():
    ap = argparse.ArgumentParser(description="AI 短剧统一流水线编排器")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("init", help="建项目骨架")
    p.add_argument("project", help="项目目录路径")

    p = sub.add_parser("run", help="跑某阶段 check")
    p.add_argument("stage_id")
    p.add_argument("file")
    p.add_argument("--project", help="项目根目录(含 manifest.json)；缺省从文件向上查找")
    p.add_argument("--ok", action="store_true", help="人工闸门标记通过")
    p.add_argument("--script", help="配套脚本(如 staging 的 script.json)")
    p.add_argument("--fmt", default="auto", help="factory 机检档位")
    p.add_argument("--dur", default=10, type=int, help="h3_lint 时长档")
    p.add_argument("--extra", default="", help="透传给 check 的额外参数，如 stage5: \"--segments 13 --aspect 9:16\"")

    p = sub.add_parser("status", help="打印 manifest")
    p.add_argument("project")

    p = sub.add_parser("next", help="下一个该做的阶段")
    p.add_argument("project")

    p = sub.add_parser("verify", help="跑全部已存在产物")
    p.add_argument("project")

    sub.add_parser("self-test", help="路由层自检（结果解析 / 格式契约 / 阶段表）")

    args = ap.parse_args()
    if not args.cmd:
        ap.print_help()
        return 2
    if args.cmd == "self-test":
        return cmd_self_test()
    if args.cmd == "init":
        return cmd_init(args.project)
    if args.cmd == "status":
        return cmd_status(args.project)
    if args.cmd == "next":
        return cmd_next(args.project)
    if args.cmd == "verify":
        return cmd_verify(args.project)
    if args.cmd == "run":
        project = args.project or find_project(os.path.dirname(os.path.abspath(args.file)))
        if not project:
            print("找不到项目根(无 manifest.json)。请用 --project 指定 init 出来的目录。")
            return 2
        return run_stage(project, args.stage_id, args.file, args.script, args.ok, args.fmt, args.dur, args.extra)
    return 2


def find_project(start):
    d = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(d, "manifest.json")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


if __name__ == "__main__":
    sys.exit(main())
