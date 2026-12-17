#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""角色圣经打包器.py — 角色参考图集的规格编排与缺图追踪

## 为什么需要它

2026-11-07 技能库盘点：资产层只有 11 份小逻**单件模板**（三视图/表情/服装各一份），
而"每主角 8–12 张成套、表情 3–5、不可变 vs 可变两层、缺角度＝模型即兴"的
角色圣经规格（`references/AI国漫_学习主线.md` §2.8.1）只停留在文字，
没有打包清单和缺图追踪——情绪戏脸漂（成片里要哭/怒时模型自创肌肉运动）
的根因正是参考集里没有预置表情样本。

本工具三件事：
  1. `--init`  生成角色 JSON 打包清单（lead 12 槽 / support 6 槽，逐槽挂小逻模板）
  2. `--check` 按规格核查：成套数量/表情覆盖/不可变清单/文件真实存在 → 红/黄
  3. `--plan`  打印建议生成顺序（槽位 → 小逻模板绝对路径），照着跑即可

纪律：**只报不判**——退出码恒 0，红黄计数走 RESULT_RED/RESULT_YELLOW 文本供
上层（如流水线机检）解析，不拦停任何东西。

## 用法

    python 角色圣经打包器.py --init role.json --name 沈知微 --tier lead
    python 角色圣经打包器.py --check role.json
    python 角色圣经打包器.py --plan  role.json

    # 生成一张图后，把状态与文件路径回填：
    python 角色圣经打包器.py --set role.json --slot expr_anger --file B:/assets/沈知微/expr_anger.png
"""

import argparse
import json
import os
import sys

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_TPL_DIR = os.path.normpath(os.path.join(_SCRIPT_DIR, "..", "references", "资产出图词"))

# 槽位规格：slot -> (标签, 小逻模板, 层)
# 层: core=全员必须有 | full=仅 lead 必须有 | extra=加分项
SLOTS = [
    ("front_full",    "正面全身",   "小逻-角色三视图.md",   "core"),
    ("side_full",     "侧面全身",   "小逻-角色三视图.md",   "core"),
    ("back_full",     "背面全身",   "小逻-角色三视图.md",   "full"),   # 背对镜头不乱画衣服结构（§2.8.3）
    ("face_closeup_1", "脸部特写1", "小逻-角色设定图.md",   "core"),
    ("face_closeup_2", "脸部特写2", "小逻-角色设定图.md",   "full"),
    ("expr_neutral",  "表情-平静",  "小逻-角色表情设定.md", "core"),
    ("expr_anger",    "表情-怒",    "小逻-角色表情设定.md", "core"),
    ("expr_sad",      "表情-哀",    "小逻-角色表情设定.md", "full"),
    ("expr_shock",    "表情-惊",    "小逻-角色表情设定.md", "full"),
    ("expr_smile",    "表情-喜",    "小逻-角色表情设定.md", "extra"),
    ("outfit_A",      "服装A全套",  "小逻-角色服装设定.md", "core"),
    ("outfit_B",      "服装B全套",  "小逻-角色服装设定.md", "full"),
    ("pose_action",   "动作姿态",   "小逻-角色动作设定.md", "extra"),
]

IMMUTABLE_KEYS = ["发际线", "眉型", "耳廓", "痣位/疤痕", "瞳色", "骨相要点"]
VARIABLE_KEYS = ["服装A", "服装B", "妆容", "发型变化"]

EXPR_SLOTS = [s for s in SLOTS if s[0].startswith("expr_")]


def new_profile(name, tier):
    prof = {
        "name": name,
        "tier": tier,  # lead | support
        "immutable": {k: "" for k in IMMUTABLE_KEYS},
        "variable": {k: "" for k in VARIABLE_KEYS},
        "sheets": [
            {"slot": s, "label": lb, "template": tp, "layer": ly,
             "status": "missing", "file": ""}
            for (s, lb, tp, ly) in SLOTS
        ],
    }
    if tier == "support":
        for sh in prof["sheets"]:
            if sh["layer"] in ("full", "extra"):
                sh["layer"] = "optional"
    return prof


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, prof):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(prof, f, ensure_ascii=False, indent=1)


def check(prof):
    reds, yellows = [], []
    tier = prof.get("tier", "lead")
    sheets = prof.get("sheets", [])
    gen = [s for s in sheets if s.get("status") == "generated"]
    n_gen = len(gen)
    expr_gen = [s for s in gen if s["slot"].startswith("expr_")]

    # 不可变清单必须填满（身份锚——不可变特征缺失＝模型即兴）
    empty_imm = [k for k, v in prof.get("immutable", {}).items() if not str(v).strip()]
    if empty_imm:
        reds.append("不可变特征未填：%s（身份锚缺失＝模型按平均值即兴）" % "、".join(empty_imm))

    # 成套数量
    if tier == "lead":
        if n_gen < 8:
            reds.append("lead 角色已生成 %d/12 张，规格要求 ≥8 张（缺的角度＝模型瞎猜）" % n_gen)
        elif n_gen < 12:
            yellows.append("lead 角色 %d/12 张——满套 12 张，缺：%s" % (
                n_gen, "、".join(s["slot"] for s in sheets if s["status"] != "generated")))
        # 背面/侧面必须在（转身结构漂）
        for must in ("side_full", "back_full"):
            if not any(s["slot"] == must and s["status"] == "generated" for s in sheets):
                reds.append("缺 %s——背/侧视图缺席＝背对镜头时服装结构自创（§2.8.3 同栈实证）" % must)
    else:
        if n_gen < 4:
            yellows.append("support 角色已生成 %d 张（建议 ≥4：正/侧/脸特写/服装A）" % n_gen)

    # 表情覆盖（情绪戏脸漂根因）
    need_expr = 3 if tier == "lead" else 1
    if len(expr_gen) < need_expr:
        (reds if tier == "lead" else yellows).append(
            "表情样本 %d/%d——成片要哭/怒/惊，参考集没预置＝模型强情绪时自创肌肉运动（脸漂根因）"
            % (len(expr_gen), need_expr))

    # 服装 ≥1
    if not any(s["slot"].startswith("outfit_") and s["status"] == "generated" for s in sheets):
        reds.append("缺服装全套参考——换装只切造型集、身份集不动的前提是造型集存在")

    # 文件真实存在性
    for s in gen:
        fp = s.get("file", "")
        if not fp:
            reds.append("槽位 %s 标记 generated 但未填文件路径" % s["slot"])
        elif not os.path.isfile(fp):
            reds.append("槽位 %s 文件不存在：%s" % (s["slot"], fp))

    # 报告
    print("== 角色圣经核查: %s（tier=%s）" % (prof.get("name", "?"), tier))
    print("  已生成 %d/%d 张；表情 %d/%d" % (n_gen, len(sheets), len(expr_gen), len(EXPR_SLOTS)))
    for m in reds:
        print("  [红] %s" % m)
    for m in yellows:
        print("  [黄] %s" % m)
    if not reds and not yellows:
        print("  [绿] 规格达标")
    missing = [s["slot"] for s in sheets if s["status"] != "generated"]
    if missing:
        print("  缺图槽位：%s" % "、".join(missing))
    print("\nRESULT_RED=%d" % len(reds))
    print("RESULT_YELLOW=%d" % len(yellows))
    return len(reds), len(yellows)


def plan(prof):
    print("== 角色圣经生成计划: %s" % prof.get("name", "?"))
    print("  顺序原则：身份集（三视图/脸特写）→ 表情集 → 造型集 → 姿态；"
          "身份集定稿前不要开表情（脸锚不稳＝表情全废）\n")
    order = [s for s in prof["sheets"]]
    for i, sh in enumerate(order, 1):
        tp = os.path.join(_TPL_DIR, sh["template"])
        flag = "✓" if sh["status"] == "generated" else " "
        print("  %s %2d. %-16s %-10s ← %s%s" % (
            flag, i, sh["slot"], sh["label"], tp,
            "" if os.path.isfile(tp) else "  ⚠ 模板文件缺失"))
    print("\n  逐槽出图后回填：python 角色圣经打包器.py --set %s --slot <slot> --file <png>" %
          prof.get("_path", "role.json"))


def _selftest():
    """
    本脚本纪律是「只报不判」（退出码恒 0），故自检一律断言 **RESULT 文本**，
    不断言退出码 —— 锁的是判据有没有真的报出来，不是它拦不拦停。
      A  --init lead → 13 槽
      A2 --init support → full/extra 层降级为 optional
      B  不可变特征空 → 红
      C  lead 只 3 张 → 红（<8）
      D  缺 side_full/back_full → 红（§2.8.3 转身结构）
      E  lead 表情 <3 → 红（脸漂根因）
      F  标 generated 但文件不存在 → 红
      G  --set 未知槽位 → rc=2
      H  --init 缺 --name → rc=2
    """
    import re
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

    def run(args):
        p = subprocess.run([sys.executable, os.path.abspath(__file__)] + args,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="ignore", timeout=120)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def reds(out):
        m = re.search(r"RESULT_RED=(\d+)", out)
        return int(m.group(1)) if m else None

    td = tempfile.mkdtemp(prefix="bible_")
    lead = os.path.join(td, "lead.json")
    sup = os.path.join(td, "support.json")
    png = os.path.join(td, "expr_anger.png")

    rc, out = run(["--init", lead, "--name", "沈知微", "--tier", "lead"])
    prof = load(lead) if os.path.exists(lead) else {}
    case("A --init lead → 13 槽", rc == 0 and len(prof.get("sheets", [])) == 13,
         "rc=%s 槽=%d" % (rc, len(prof.get("sheets", []))))

    run(["--init", sup, "--name", "陈砚", "--tier", "support"])
    layers = {s["layer"] for s in load(sup)["sheets"]}
    case("A2 support → full/extra 降为 optional",
         layers <= {"core", "optional"} and "optional" in layers, str(sorted(layers)))

    # B 不可变特征空（新档默认全空）
    rc, out = run(["--check", lead])
    case("B 不可变特征全空 → 红", (reds(out) or 0) >= 1 and "不可变特征未填" in out,
         "红=%s" % reds(out))

    # 造一张"已填满不可变 + 指定槽位已生成"的档，逐项打开判据
    _seq = [0]

    def mk(gen_slots, fill_imm=True, files_ok=True):
        _seq[0] += 1
        p = os.path.join(td, "case_%02d.json" % _seq[0])
        run(["--init", p, "--name", "测试", "--tier", "lead"])
        d = load(p)
        if fill_imm:
            d["immutable"] = {k: "样例值" for k in IMMUTABLE_KEYS}
        if files_ok:
            with open(png, "w", encoding="utf-8") as f:
                f.write("x")
        for sh in d["sheets"]:
            if sh["slot"] in gen_slots:
                sh["status"] = "generated"
                sh["file"] = png if files_ok else os.path.join(td, "查无此图.png")
        save(p, d)
        return p

    # C lead 3 张
    rc, out = run(["--check", mk(["front_full", "face_closeup_1", "expr_anger"])])
    case("C lead 只 3 张 → 红（<8）", (reds(out) or 0) >= 1 and "≥8" in out, "红=%s" % reds(out))

    # D 够数量但缺 side/back —— 用 8 张不含 side/back 的槽位
    eight = ["front_full", "face_closeup_1", "face_closeup_2", "expr_neutral",
             "expr_anger", "expr_sad", "expr_shock", "outfit_A"]
    rc, out = run(["--check", mk(eight)])
    case("D 缺 side/back → 红（§2.8.3）", "缺 side_full" in out or "缺 back_full" in out,
         out[-400:])

    # E 表情不足：6 张里只有 1 个表情
    rc, out = run(["--check", mk(["front_full", "side_full", "back_full",
                                  "outfit_A", "outfit_B", "expr_neutral"])])
    case("E lead 表情 1/3 → 红（脸漂根因）", "表情样本 1/3" in out, out[-400:])

    # F 文件不存在
    rc, out = run(["--check", mk(eight + ["side_full", "back_full"], files_ok=False)])
    case("F 标 generated 但文件不存在 → 红", "文件不存在" in out, out[-400:])

    # G/H 用法错误
    rc, _ = run(["--set", lead, "--slot", "不存在的槽", "--file", png])
    case("G --set 未知槽位 → rc=2", rc == 2, "rc=%s" % rc)
    rc, _ = run(["--init", os.path.join(td, "x.json")])
    case("H --init 缺 --name → rc=2", rc == 2, "rc=%s" % rc)

    print()
    if fail:
        print("SELFTEST %d/%d PASS  %d FAIL" % (ok, ok + fail, fail))
        return 1
    print("SELFTEST %d/%d PASS" % (ok, ok))
    return 0


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    ap = argparse.ArgumentParser(description="角色圣经打包器（编排+追踪，只报不判）")
    ap.add_argument("--init")
    ap.add_argument("--name", default="")
    ap.add_argument("--tier", default="lead", choices=["lead", "support"])
    ap.add_argument("--check")
    ap.add_argument("--plan")
    ap.add_argument("--set")
    ap.add_argument("--slot")
    ap.add_argument("--file", default="")
    args = ap.parse_args()

    if args.init:
        if not args.name:
            print("用法错误：--init 需要配 --name 角色名")
            return 2
        prof = new_profile(args.name, args.tier)
        save(args.init, prof)
        print("已生成打包清单：%s（%s / %s，%d 槽）" % (
            args.init, args.name, args.tier, len(prof["sheets"])))
        return 0

    target = args.check or args.plan or args.set
    if not target:
        ap.print_help()
        return 2
    if not os.path.isfile(target):
        print("文件不存在：%s" % target)
        return 2
    prof = load(target)
    prof["_path"] = target

    if args.check:
        check(prof)
    elif args.plan:
        plan(prof)
    elif args.set:
        if not args.slot:
            print("用法错误：--set 需要配 --slot")
            return 2
        hit = False
        for sh in prof["sheets"]:
            if sh["slot"] == args.slot:
                sh["status"] = "generated" if args.file else "missing"
                sh["file"] = args.file
                hit = True
        if not hit:
            print("未知槽位：%s（合法槽位见 --plan）" % args.slot)
            return 2
        save(target, prof)
        print("已回填 %s → %s" % (args.slot, args.file or "(missing)"))
        check(prof)
    return 0


if __name__ == "__main__":
    sys.exit(main())
