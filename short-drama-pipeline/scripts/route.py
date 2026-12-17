# -*- coding: utf-8 -*-
"""
route.py — AI 短剧流水线路由器

用法：
  python route.py --list            列出全部技能与分工
  python route.py --check           校验注册表与磁盘一致（漏登记/目录缺失）+ 版本对齐（注册表版本↔SKILL.md实际版本）
  python route.py --tasks           列出内置任务链
  python route.py <任务名>          打印该任务的标准调用链与机检命令

设计原则：本脚本只做“路由与提示”，不生产内容；权威仍以各技能 SKILL.md 为准。
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)            # short-drama-pipeline
SKILLS_DIR = os.path.dirname(SKILL_ROOT)      # ~/.workbuddy/skills
REGISTRY = os.path.join(SKILL_ROOT, "registry.json")

# 短剧域扫描范围：这三类前缀 + 显式命名
# ⚠️ 2026-11-08 审计修正：SCOPE_EXTRA 漏了 role-prompt-craft，
#    导致 --check 报「磁盘 11 · 全量对齐」的假绿（实际磁盘 12，角色资产技能是孤儿）。
#    新增技能后必须同步此处，否则 --check 永远发现不了它。
SCOPE_PREFIX = ("short-drama-", "sd-")
SCOPE_EXTRA = ("ai-director-craft", "ai-drama-benchmark", "minimax",
               "h3-shot-detail", "comfyui-run", "novel-staging", "forest-laoli-h3",
               "role-prompt-craft", "drama-hit-and-proof")

TASKS = {
    "写剧本": [
        ("short-drama-pipeline", "定六道锁：赛道 / 素材来源 / 模型 / 画幅 / 交付 / 段缝", None),
        ("ai-director-craft", "落笔前过 §00b 五条 + §00c 十问", "references/生成前强制卡.md"),
        ("short-drama-factory", "立项 → 大纲 → 分集 → 单集（v4.9.1）", "SKILL.md"),
        ("short-drama-factory", "机检 E1~E26", "scripts/validate_episode.py <单集.md> --format long"),
        ("short-drama-factory", "台账机检 S1~S8", "scripts/validate_series.py <台账.md>"),
        ("drama-hit-and-proof", "回击台词打靶（禁自证、主语非「我」）+ 技术型爽剧因果三问",
         "SKILL.md §一 / §六"),
    ],
    "站位": [
        ("novel-staging", "认图：每个地点认出 4~20 件能站能坐的东西", "references/read-pass.md"),
        ("novel-staging", "seed 骨架（要 script/art/outline 三个 json）",
         "scripts/novel-staging.mjs seed <script.json> --art <art.json> --outline <outline.json>"),
        ("novel-staging", "排站位：谁在哪侧、坐还是站、面朝哪", "references/staging-pass.md"),
        ("novel-staging", "8 道质量门全过", "scripts/novel-staging.mjs checkup <staging.json> --script <script.json>"),
        ("novel-staging", "出开场走位句（分镜第一段照抄）", "scripts/novel-staging.mjs blocking <staging.json>"),
        ("novel-staging", "可拖动 HTML 报告（导回 staging.json）", "scripts/novel-staging.mjs render <staging.json> --html"),
    ],
    "分镜": [
        ("ai-director-craft", "五问卡：谁 / 要什么 / 卡在哪 / 怎么翻 / 钩子", "references/生成前强制卡.md"),
        ("ai-director-craft", "这场戏不知怎么拍时：查 284 个 Creative DNA 机制",
         "~/.workbuddy/creative-mechanisms/INDEX.md"),
        ("h3-shot-detail", "镜头级细节 R1~R16", "SKILL.md"),
        ("minimax", "H3 六段式（仅 H3 时）", "SKILL.md"),
        ("h3-shot-detail", "骨架机检", "scripts/skeleton_guard.py <稿.md>"),
    ],
    "投喂": [
        ("minimax", "H3 六段式格式（唯一权威）", "SKILL.md"),
        ("ai-director-craft", "H3 正文机检（六段式唯一入口；h3_body_check 已废弃为别名）",
         "scripts/check_h3.py <SEG.md>"),
        ("h3-shot-detail", "R1~R16 骨架机检", "scripts/skeleton_guard.py <稿.md>"),
        ("drama-hit-and-proof", "核心视觉四层证据链（起点→过程→参照→结果）+ 时长装不装得下算账",
         "SKILL.md §二 / §五"),
        ("forest-laoli-h3", "H1–H38 生存门（含 H36 图槽越界 / H37 首帧槽位 / H38 接话时序）",
         "scripts/h3_lint.py <SEG.md>"),
        ("forest-laoli-h3", "A1–A7 表演质量门（先过 A 再跑 H）", "scripts/acting_gate.py <SEG.md>"),
    ],
    "角色卡": [
        ("role-prompt-craft", "零号：先定词族（A 古风白底 / B 3D国漫四视图 / C 凤血 PBR），"
                              "三族画风层禁止混用", "SKILL.md"),
        ("role-prompt-craft", "内核三问：是谁 / 什么弧光 / 与他人的区隔（独占锚）", "SKILL.md"),
        ("role-prompt-craft", "十一维选词 + 结构层 ≥6 维差异化（换发色=换皮，判废）",
         "references/《角色提示词想象方法论·学习笔记》.md"),
        ("role-prompt-craft", "版式：2048×1152 横版，左上半身特写 + 右正/侧/背一排，"
                              "逐格编号 [panel N/4] + 左大右小尺寸差", "SKILL.md"),
        ("role-prompt-craft", "禁词表：被否决元素（冠/链…）连否定形式都不出现在正文",
         "SKILL.md"),
        ("role-prompt-craft", "交付：每段提示词带一键复制按钮", "scripts/add_copy_buttons.py <file.html>"),
        ("role-prompt-craft", "机检：四格版式 0 红", "scripts/check_role_card.py <角色提示词集.html>"),
        ("role-prompt-craft", "归整：资产索引 + 快照同步", "scripts/sync_assets.py"),
        ("minimax", "出图后登记 Ref2VA 图槽（≤9 槽，图必须真落盘）",
         "scripts/asset_manifest_check.py <H3稿.md> --init"),
    ],
    "资产": [
        ("role-prompt-craft", "角色提示词（角色卡四格版）→ 见「角色卡」链", None),
        ("ai-director-craft", "场景 / 道具出图词（11 份资产出图词库）", "references/资产出图词/"),
        ("minimax", "图槽登记与校验", "scripts/asset_manifest_check.py <H3稿.md>"),
    ],
    "出图": [
        ("role-prompt-craft", "角色提示词（角色卡四格版）→ 见「角色卡」链", None),
        ("ai-director-craft", "场景 / 道具出图词", "references/资产出图词/"),
        ("comfyui-run", "本地出图：工作流改完必 reload，别用 stale 配置", "SKILL.md"),
    ],
    "画风": [
        ("ai-director-craft", "先判档：3D国漫真实风＝档位，CG＝工艺，不是二选一", "references/画风钉死铁律_严禁卡通_实战校准.md"),
        ("ai-director-craft", "默认口径卡 §八：图定档 ~90% / 文定锁 ~10%，类别名逐字", "references/画风钉死铁律_严禁卡通_实战校准.md"),
        ("role-prompt-craft", "出图词只写类别名逐字 + 五件参数 + 排除项", "SKILL.md"),
        ("comfyui-run", "出图后核资产归属与宽高比", "scripts/ref_asset_guard.py"),
    ],
    "定妆图": [
        ("role-prompt-craft", "四格卡 2048×1152 横版（角色设定卡，不是 ref 槽图）", "SKILL.md"),
        ("role-prompt-craft", "另出 9:16 竖版单角色定妆图（r≈0.5625，骨相/痣/簪/袍全锚）", "SKILL.md"),
        ("ai-director-craft", "提交前画风口径自检（历史句/缺类别名/结构/音频）", "scripts/h3_submit_gate.py <SEG.md>"),
        ("comfyui-run", "ref 槽只收 9:16；横图先裁竖再进槽", "SKILL.md"),
    ],
    "拉片": [
        ("short-drama-teardown", "取本地视频（有链接时）", "scripts/dl_douyin.py <链接>"),
        ("short-drama-teardown", "双通道门禁 → 逐字稿 → 还原剧本 → 骨架卡", "SKILL.md"),
        ("ai-drama-benchmark", "参数入库 / 题材对照", "SKILL.md"),
    ],
    "质检": [
        ("ai-director-craft", "诊断纪律：抽帧+听音先行，元数据只作佐证", "SKILL.md"),
        ("sd-qc-engine", "一致性台账 / 声音设计 / BGM", "SKILL.md"),
        ("ai-director-craft", "文字层十件套机检（含爆款率；总控 stage 3'）", "scripts/一键体检.py <稿.md>"),
        ("sd-qc-engine", "素材三态盘点 / 缺口镜回流 / 剪辑节奏", "references/assembly-workflow.md"),
    ],
    "验片": [
        ("comfyui-run", "渲后验片：音轨/音量/静音/人声粗判/运动量/抽帧", "scripts/verify_render.py <mp4>"),
        ("ai-director-craft", "看抽帧做内容诊断", "SKILL.md"),
    ],
    "全流程": [
        ("short-drama-pipeline", "0 定锁（赛道/来源/模型/画幅/交付/段缝）", None),
        ("ai-director-craft", "1 想法：五问卡落表 + 生成前强制卡（闸门1）", None),
        ("short-drama-factory", "2 剧本（E1~E26）", "scripts/validate_episode.py"),
        ("novel-staging", "3 开场站位（群戏/座位关系才走，8 道门）", None),
        ("role-prompt-craft", "4 角色资产：词族 → 内核三问 → 十一维 → 四格卡 → 机检", None),
        ("h3-shot-detail", "5 镜头级细节（R1~R16）", None),
        ("minimax", "6 H3 六段式（格式唯一权威）", None),
        ("ai-director-craft", "7 文字层十件套（stage 3'，0 红）", "scripts/一键体检.py"),
        ("minimax", "8 Ref2VA 图槽（≤9 槽，图真落盘）", "scripts/asset_manifest_check.py"),
        ("comfyui-run", "9 生成执行（每 3-5 段 restart）", None),
        ("comfyui-run", "10 渲后验片", "scripts/verify_render.py"),
        ("sd-qc-engine", "11 成片质检 + 声音/装配", None),
        ("short-drama-pipeline", "12 发布前核查 + 人工确认", "scripts/发布前核查.py"),
    ],
}


def load():
    import json
    with io.open(REGISTRY, encoding="utf-8") as f:
        return json.load(f)


def read_skill_version(skill_dir):
    """读 SKILL.md 前 40 行的 version: 字段，返回归一化版本串（去 V/v 与引号），读不到返回 None。"""
    p = os.path.join(SKILLS_DIR, skill_dir, "SKILL.md")
    if not os.path.isfile(p):
        return None
    try:
        with io.open(p, encoding="utf-8") as f:
            for i, ln in enumerate(f):
                if i >= 40:
                    break
                s = ln.strip()
                if s.lower().startswith("version"):
                    val = s.split(":", 1)[1].strip().strip('"').strip("'")
                    return val.lstrip("Vv")
    except Exception:
        return None
    return None


def norm(v):
    return (v or "").strip().lstrip("Vv")


def cmd_list(reg):
    groups = {g["id"]: g for g in reg["groups"]}
    print("AI 短剧技能注册表 v%s · %d 个目录\n" % (reg["registry_version"], len(reg["skills"])))
    for gid, g in groups.items():
        items = [s for s in reg["skills"] if s["group"] == gid]
        if not items:
            continue
        print("【%s】%s" % (g["name"], g["desc"]))
        for s in items:
            print("  %-28s v%-8s 阶段%s  管：%s" % (
                s["dir"], s.get("version", "-"),
                ",".join(s.get("stages", [])), "、".join(s.get("owns", []))))
        print()


def cmd_check(reg):
    reg_dirs = {s["dir"] for s in reg["skills"]}
    disk = set()
    for d in os.listdir(SKILLS_DIR):
        p = os.path.join(SKILLS_DIR, d)
        if not os.path.isdir(p):
            continue
        if d.startswith(SCOPE_PREFIX) or d in SCOPE_EXTRA:
            disk.add(d)

    missing = sorted(reg_dirs - disk)
    orphan = sorted(disk - reg_dirs)

    print("注册 %d · 磁盘 %d" % (len(reg_dirs), len(disk)))
    if missing:
        print("[MISSING] 注册了但磁盘不存在：")
        for m in missing:
            print("   -", m)
    if orphan:
        print("[ORPHAN] 磁盘存在但未登记（漏装进流水线）：")
        for o in orphan:
            print("   -", o)
    if not missing and not orphan:
        print("[OK] 全量对齐：所有短剧技能都已登记，无孤儿、无缺件")

    # 版本对齐：注册表 version 与 SKILL.md 实际 version 比对（仅对声明了版本号的技能）
    version_mismatch = []
    for s in reg["skills"]:
        rv = norm(s.get("version"))
        if rv in ("", "-"):
            continue
        dv = read_skill_version(s["dir"])
        if dv is None:
            continue
        if dv != rv:
            version_mismatch.append((s["dir"], rv, dv))
    if version_mismatch:
        print("[VERSION] 注册表版本与 SKILL.md 实际版本不一致（版本漂移）：")
        for d, rv, dv in version_mismatch:
            print("   - %s  注册表=%s  SKILL.md=%s" % (d, rv, dv))
    else:
        print("[OK] 版本对齐：注册表版本与 SKILL.md 实际版本全部一致")

    bad = bool(missing or orphan or version_mismatch)
    return 0 if not bad else 1


def cmd_tasks():
    print("内置任务链：")
    for k in TASKS:
        print("  ", k)
    print("\n用法：python route.py <任务名>")


def cmd_task(name):
    if name not in TASKS:
        print("未知任务：%s" % name)
        cmd_tasks()
        return 2
    print("任务：%s\n" % name)
    for i, (skill, action, cmd) in enumerate(TASKS[name], 1):
        print("%d. [%s] %s" % (i, skill, action))
        if not cmd:
            continue
        base = os.path.join(SKILLS_DIR, skill)
        parts = cmd.split()
        head = parts[0]
        rest = " ".join(parts[1:])
        # 绝对路径/家目录路径不拼技能前缀
        if head.startswith("~") or (len(head) > 1 and head[1] == ":"):
            abs_head = os.path.expanduser(head)
            if not abs_head.startswith("~"):
                abs_head = abs_head.replace("/", os.sep)
        else:
            abs_head = os.path.join(base, head.replace("/", os.sep))
        if head.endswith(".py"):
            print(('   -> python "%s" %s' % (abs_head, rest)).rstrip())
        elif head.endswith(".mjs") or head.endswith(".js"):
            print(('   -> node "%s" %s' % (abs_head, rest)).rstrip())
        else:
            print('   -> 读 "%s"' % abs_head)
    print("\n闸门：红灯 > 0 不许交付；黄灯逐条写明理由。")
    return 0


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    reg = load()
    if args[0] == "--list":
        cmd_list(reg)
        return 0
    if args[0] == "--check":
        return cmd_check(reg)
    if args[0] == "--tasks":
        cmd_tasks()
        return 0
    return cmd_task(args[0])


if __name__ == "__main__":
    sys.exit(main())
