#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""asset_manifest_check.py — Ref2VA 参考图「资产契约」校验 + 骨架生成

## 补的是什么真空环

stage 3.5 原来只有 ref2va_slot_check：它只校验 H3 稿**内部**的 Subject/Picture
编号自洽（定义没定义、编号连不连续、槽位号配不配对）。但真正会崩的是另一件事：

    **9 张参考图到底产没产？放在哪？哪个文件对应哪个槽位？**

没有任何环节负责这个 → 渲染前不查，就是烧完一轮 16GB VRAM 才发现 slot 4 没图，
H3 自己编一张脸出来（换脸 / 分身 / 融脸）。

## 契约文件

    <项目>/assets/ref2va/index.json

```json
{
  "episode": "EP01",
  "aspect": "9:16",
  "slots": [
    {"slot": 1, "type": "subject", "ref": "<Subject 1>", "name": "沈知微",
     "file": "slot1_shenzhiwei.png", "source": "comfyui", "status": "ready"}
  ]
}
```

`file` 相对 index.json 所在目录（也可写绝对路径）。`source` 记来源
（comfyui / minimax / manual / 其它），便于回溯这张脸是哪轮生成的。

## 用法

    # 1) 从 H3 稿生成骨架（列出这段到底要哪几张图，file 留空等你填）
    python asset_manifest_check.py <H3稿.md> --init

    # 2) 出图后校验（文件在不在 / 槽位够不够 / 稿里引用有没有漏登记）
    python asset_manifest_check.py <H3稿.md>

    # 3) 显式指定契约与资产目录
    python asset_manifest_check.py seg01.md --manifest out/index.json --assets-dir out/

退出码：0 = 无红；1 = 有红（不许进渲染）；2 = 用法/读取错误
"""

import argparse
import io
import json
import os
import re
import sys

MAX_SLOTS = 9          # H3 单段参考图上限

SUBJ_RE = re.compile(r"<Subject\s+(\d+)>")
PIC_RE = re.compile(r"<Picture\s+(\d+)>")
DEF_RE = re.compile(r"<Subject\s+(\d+)>\s*is\s+([^\n]+)", re.I)
PICDEF_RE = re.compile(r"<Picture\s+(\d+)>\s*is\s+([^\n]+)", re.I)
ASPECT_RE = re.compile(r"(9\s*[:：]\s*16|16\s*[:：]\s*9|1\s*[:：]\s*1|4\s*[:：]\s*3|3\s*[:：]\s*4)")


def read_text(path):
    with io.open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def text_block(md):
    """只取 ```text 围栏块；没有围栏就用全文（兼容裸稿）。"""
    blocks = re.findall(r"```(?:text|txt|markdown)?\s*\n(.*?)```", md, re.S)
    if not blocks:
        return md
    return max(blocks, key=len)


def parse_prompt(path):
    """从 H3 稿抽出 定义 / 引用 / 画幅。"""
    block = text_block(read_text(path))
    subj_def = {}
    for m in DEF_RE.finditer(block):
        subj_def.setdefault(int(m.group(1)), m.group(2).strip()[:40])
    pic_def = {}
    for m in PICDEF_RE.finditer(block):
        pic_def.setdefault(int(m.group(1)), m.group(2).strip()[:40])
    subj_ref = sorted(set(int(x) for x in SUBJ_RE.findall(block)))
    pic_ref = sorted(set(int(x) for x in PIC_RE.findall(block)))
    am = ASPECT_RE.search(block) or ASPECT_RE.search(read_text(path))
    aspect = re.sub(r"\s+", "", am.group(1)).replace("：", ":") if am else None
    return {
        "subject_def": subj_def,
        "picture_def": pic_def,
        "subject_ref": subj_ref,
        "picture_ref": pic_ref,
        "aspect": aspect,
        "block": block,
    }


def build_skeleton(prompt, doc_path):
    """按稿件生成 index.json 骨架：该段需要哪几张图，一目了然。"""
    slots = []
    # Subject 槽位：优先按定义顺序；没定义的按引用顺序兜底
    subj_ids = sorted(set(list(prompt["subject_def"].keys()) + prompt["subject_ref"]))
    for i, sid in enumerate(subj_ids, start=1):
        slots.append({
            "slot": i,
            "type": "subject",
            "ref": "<Subject %d>" % sid,
            "name": prompt["subject_def"].get(sid, ""),
            "file": "",
            "source": "",
            "status": "missing",
        })
    # Picture 槽位：接在 Subject 之后（H3 的 <Picture N> 与 <Subject N> 各自编号，
    # 但都吃同一份 9 槽预算，故槽位号接着排，ref 保留原编号便于对稿）
    base = len(slots)
    for j, pid in enumerate(sorted(set(list(prompt["picture_def"].keys()) + prompt["picture_ref"])), start=1):
        slots.append({
            "slot": base + j,
            "type": "picture",
            "ref": "<Picture %d>" % pid,
            "name": prompt["picture_def"].get(pid, ""),
            "file": "",
            "source": "",
            "status": "missing",
        })
    return {
        "episode": os.path.splitext(os.path.basename(doc_path))[0],
        "source_prompt": os.path.basename(doc_path),
        "aspect": prompt["aspect"] or "9:16",
        "slots": slots,
        "_note": "file 填相对本文件所在目录的图片路径；出图后把 status 改 ready 再跑本校验。",
    }


def resolve_file(entry, assets_dir):
    f = (entry.get("file") or "").strip()
    if not f:
        return None
    if os.path.isabs(f):
        return f
    return os.path.join(assets_dir, f)


def check_manifest(manifest, prompt, assets_dir):
    reds, yellows, oks = [], [], []

    slots = manifest.get("slots") or []
    if not isinstance(slots, list):
        return ["K1 index.json 的 slots 不是数组——契约损坏"], [], []

    # --- K2 槽位上限 ---
    if len(slots) > MAX_SLOTS:
        reds.append("K2 槽位 %d 个 > H3 上限 %d——必须砍掉 %d 个，否则后端直接丢参考图"
                    % (len(slots), MAX_SLOTS, len(slots) - MAX_SLOTS))
    else:
        oks.append("K2 槽位数 %d ≤ %d" % (len(slots), MAX_SLOTS))

    # --- K3 编号唯一 / 连续 ---
    nums = []
    for s in slots:
        try:
            nums.append(int(s.get("slot")))
        except (TypeError, ValueError):
            reds.append("K3 槽位号非法：%r" % (s.get("slot"),))
    dup = sorted({n for n in nums if nums.count(n) > 1})
    if dup:
        reds.append("K3 槽位号重复：%s" % dup)
    elif nums and sorted(nums) != list(range(1, len(nums) + 1)):
        yellows.append("K3 槽位号不连续：%s（建议重排为 1..%d，避免后端填错槽）"
                       % (sorted(nums), len(nums)))
    else:
        oks.append("K3 槽位号唯一且连续")

    # --- K4 文件真实存在 ---
    missing = []
    empty = []
    for s in slots:
        p = resolve_file(s, assets_dir)
        if p is None:
            empty.append(s.get("slot"))
        elif not os.path.isfile(p):
            missing.append((s.get("slot"), s.get("file")))
    if empty:
        reds.append("K4 槽位 %s 的 file 为空——图还没产/没登记" % (empty,))
    if missing:
        reds.append("K4 槽位 %s 的文件不存在（相对资产目录 %s）" % (missing, assets_dir))
    if not empty and not missing and slots:
        oks.append("K4 %d 个槽位文件齐备" % len(slots))

    # --- K5 稿件引用必须已登记 ---
    reg_subj = set()
    reg_pic = set()
    for s in slots:
        ref = (s.get("ref") or "").strip()
        m = SUBJ_RE.fullmatch(ref)
        if m:
            reg_subj.add(int(m.group(1)))
            continue
        m = PIC_RE.fullmatch(ref)
        if m:
            reg_pic.add(int(m.group(1)))
    lost_s = [n for n in prompt["subject_ref"] if n not in reg_subj]
    lost_p = [n for n in prompt["picture_ref"] if n not in reg_pic]
    if lost_s:
        reds.append("K5 稿件引用了 <Subject %s> 但 index.json 未登记——该角色没图，H3 会自己编脸"
                    % lost_s)
    if lost_p:
        reds.append("K5 稿件引用了 <Picture %s> 但 index.json 未登记——该场景/道具没图"
                    % lost_p)
    if not lost_s and not lost_p and (prompt["subject_ref"] or prompt["picture_ref"]):
        oks.append("K5 稿件引用全部已登记（Subject %s / Picture %s）"
                   % (prompt["subject_ref"], prompt["picture_ref"]))

    # --- K6 登记了却没用到（白占额度）---
    unused_s = [n for n in sorted(reg_subj) if n not in prompt["subject_ref"]]
    unused_p = [n for n in sorted(reg_pic) if n not in prompt["picture_ref"]]
    if unused_s or unused_p:
        yellows.append("K6 登记了但稿件未引用：Subject %s / Picture %s——白占 9 槽额度"
                       % (unused_s, unused_p))

    # --- K7 类型匹配 ---
    bad_type = []
    for s in slots:
        ref = (s.get("ref") or "").strip()
        t = (s.get("type") or "").strip().lower()
        if SUBJ_RE.fullmatch(ref) and t not in ("subject", "角色", "character"):
            bad_type.append((s.get("slot"), ref, t))
        if PIC_RE.fullmatch(ref) and t not in ("picture", "场景", "道具", "scene", "prop"):
            bad_type.append((s.get("slot"), ref, t))
    if bad_type:
        yellows.append("K7 类型与 ref 不匹配（slot, ref, type）：%s" % bad_type)

    # --- K8 画幅一致 ---
    m_aspect = re.sub(r"\s+", "", str(manifest.get("aspect") or ""))
    if prompt["aspect"] and m_aspect and prompt["aspect"] != m_aspect:
        yellows.append("K8 画幅不一致：index=%s，稿件=%s" % (m_aspect, prompt["aspect"]))
    elif prompt["aspect"]:
        oks.append("K8 画幅一致：%s" % prompt["aspect"])

    # --- K9 状态 ---
    not_ready = [s.get("slot") for s in slots if (s.get("status") or "ready") != "ready"]
    if not_ready:
        yellows.append("K9 槽位 %s 状态非 ready——确认是否还没定稿" % (not_ready,))

    # --- K10 同源图片复用提示（同一 file 挂了多个槽位）---
    files = [s.get("file") for s in slots if s.get("file")]
    dupf = sorted({f for f in files if files.count(f) > 1})
    if dupf:
        yellows.append("K10 同一图片文件挂了多个槽位：%s——确认是刻意复用还是填错" % dupf)

    return reds, yellows, oks


def find_project(start):
    """从稿件目录向上找 manifest.json；找到即视为项目根（资产放 <项目>/assets/ref2va）。"""
    d = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(d, "manifest.json")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def _selftest():
    """
    自检锁「九张图到底产没产」这条链的每个红出口：
      A  --init 从稿生成骨架（Subject/Picture 各自排槽）且不误报红
      B  契约缺失 → K1 红、rc=1（这就是烧废片那一步）
      C  file 为空 → K4 红（骨架刚生成的常态）
      D  稿引用 <Subject 3> 未登记 → K5 红（H3 会自己编脸）
      E  槽位 10 个 > 9 → K2 红
      F  四槽全齐 → 0 红（好样本必绿）
      G  稿件声明「素材形态 M0」→ K0 放行 0 红（锁住这条有意放行，防被误改）
      H  index.json 损坏 → K1 红、rc=1
      I  稿件不存在 → rc=2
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

    def run(args):
        p = subprocess.run([sys.executable, os.path.abspath(__file__)] + args,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="ignore", timeout=180)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def reds(out):
        m = re.search(r"RESULT_RED=(\d+)", out)
        return int(m.group(1)) if m else None

    td = tempfile.mkdtemp(prefix="asset_")
    doc = os.path.join(td, "SEG01_v1.md")
    with io.open(doc, "w", encoding="utf-8") as f:
        f.write("```text\n"
                "<Subject 1> is Shen Zhiwei, a thin woman in a grey robe.\n"
                "<Subject 2> is Chen Yan, a young eunuch.\n"
                "<Picture 1> is a cold palace corridor at night.\n"
                "<Picture 2> is a bronze basin.\n"
                "aspect ratio 9:16 vertical frame.\n"
                "```\n")
    man = os.path.join(td, "assets", "ref2va", "index.json")

    rc, out = run([doc, "--manifest", man, "--init"])
    man_d = {}
    if os.path.isfile(man):
        with io.open(man, encoding="utf-8") as f:
            man_d = json.load(f)
    slots = man_d.get("slots", [])
    case("A --init 生成 4 槽（2 Subject + 2 Picture）+ 画幅 9:16 且 0 红",
         rc == 0 and len(slots) == 4 and man_d.get("aspect") == "9:16" and reds(out) == 0,
         "rc=%s 槽=%d aspect=%s 红=%s" % (rc, len(slots), man_d.get("aspect"), reds(out)))

    # B 契约缺失（换个目录跑校验，不走 --init）
    rc, out = run([doc, "--manifest", os.path.join(td, "nope", "index.json")])
    case("B 契约不存在 → K1 红、rc=1", "K1" in out and reds(out) == 1 and rc == 1,
         "rc=%s 红=%s" % (rc, reds(out)))

    # C 刚生成的骨架 file 全空 → K4 红
    rc, out = run([doc, "--manifest", man])
    case("C file 为空 → K4 红", "K4" in out and (reds(out) or 0) >= 1, "红=%s" % reds(out))

    def write_manifest(name, mutate):
        p = os.path.join(td, "m_%s.json" % name)
        with io.open(man, encoding="utf-8") as f:
            d = json.load(f)
        mutate(d)
        with io.open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        return p

    png = os.path.join(td, "a.png")
    with open(png, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")

    def all_ready(d):
        d["aspect"] = "9:16"
        for s in d["slots"]:
            s["file"] = os.path.basename(png)
            s["status"] = "ready"

    # D 稿里引用 Subject 3，index 只登记 1/2
    doc3 = os.path.join(td, "SEG02_v1.md")
    with io.open(doc3, "w", encoding="utf-8") as f:
        f.write("```text\n<Subject 1> is A.\n<Subject 3> is C.\naspect 9:16\n```\n")
    m_d = write_manifest("d", all_ready)
    rc, out = run([doc3, "--manifest", m_d])
    case("D 稿引用 <Subject 3> 未登记 → K5 红", "K5" in out and (reds(out) or 0) >= 1,
         "红=%s" % reds(out))

    # E 槽位超额（10 > 9；注意原骨架只有 4 槽，要补到 10 才越界）
    def too_many(d):
        all_ready(d)
        for n in range(5, 11):
            d["slots"].append({"slot": n, "type": "picture", "ref": "<Picture %d>" % n,
                               "name": "", "file": os.path.basename(png), "status": "ready"})
    rc, out = run([doc, "--manifest", write_manifest("e", too_many)])
    case("E 10 槽 > 上限 9 → K2 红", "K2" in out and (reds(out) or 0) >= 1, "红=%s" % reds(out))

    # F 全齐 → 0 红
    rc, out = run([doc, "--manifest", write_manifest("f", all_ready)])
    case("F 四槽齐备 → 0 红、rc=0", reds(out) == 0 and rc == 0, "rc=%s 红=%s" % (rc, reds(out)))

    # G M0 放行（有意设计：纯提示词不喂参考图）
    docm0 = os.path.join(td, "SEG03_v1.md")
    with io.open(docm0, "w", encoding="utf-8") as f:
        f.write("素材形态：M0（纯提示词）\n```text\n<Subject 1> is A.\n```\n")
    rc, out = run([docm0, "--manifest", os.path.join(td, "never.json")])
    case("G 素材形态 M0 → K0 放行 0 红、rc=0",
         "K0" in out and reds(out) == 0 and rc == 0, "rc=%s 红=%s" % (rc, reds(out)))

    # H 契约损坏
    badm = os.path.join(td, "bad.json")
    with io.open(badm, "w", encoding="utf-8") as f:
        f.write("{不是 json")
    rc, out = run([doc, "--manifest", badm])
    case("H index.json 损坏 → K1 红、rc=1",
         "K1" in out and reds(out) == 1 and rc == 1, "rc=%s 红=%s" % (rc, reds(out)))

    # I 稿件不存在
    rc, out = run([os.path.join(td, "查无此稿.md")])
    case("I 稿件不存在 → rc=2", rc == 2, "rc=%s" % rc)

    print()
    if fail:
        print("SELFTEST %d/%d PASS  %d FAIL" % (ok, ok + fail, fail))
        return 1
    print("SELFTEST %d/%d PASS" % (ok, ok))
    return 0


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    ap = argparse.ArgumentParser(description="Ref2VA 参考图资产契约校验 / 骨架生成")
    ap.add_argument("prompt", help="H3 六段式稿件（.md/.txt）")
    ap.add_argument("--manifest", default=None,
                    help="index.json 路径（默认 <稿件目录>/assets/ref2va/index.json）")
    ap.add_argument("--assets-dir", default=None, help="图片基准目录（默认 index.json 所在目录）")
    ap.add_argument("--init", action="store_true", help="从稿件生成 index.json 骨架")
    ap.add_argument("--force", action="store_true", help="--init 时覆盖已存在的 index.json")
    args = ap.parse_args()

    if not os.path.isfile(args.prompt):
        print("稿件不存在：%s" % args.prompt, file=sys.stderr)
        return 2

    doc_dir = os.path.dirname(os.path.abspath(args.prompt))
    root = find_project(doc_dir) or doc_dir
    manifest_path = args.manifest or os.path.join(root, "assets", "ref2va", "index.json")
    assets_dir = args.assets_dir or os.path.dirname(os.path.abspath(manifest_path))

    prompt = parse_prompt(args.prompt)

    # ---------- 骨架生成 ----------
    if args.init:
        if os.path.exists(manifest_path) and not args.force:
            print("已存在契约文件：%s\n如需重建请加 --force（会覆盖）。" % manifest_path, file=sys.stderr)
            return 2
        skel = build_skeleton(prompt, args.prompt)
        os.makedirs(os.path.dirname(os.path.abspath(manifest_path)), exist_ok=True)
        with io.open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(skel, f, ensure_ascii=False, indent=2)
        print("=== 已生成资产契约骨架 ===")
        print("文件：%s" % manifest_path)
        print("这段共需 %d 张参考图（H3 上限 %d）：" % (len(skel["slots"]), MAX_SLOTS))
        for s in skel["slots"]:
            print("  slot %-2s %-14s %-16s %s"
                  % (s["slot"], s["type"], s["ref"], s["name"] or "(未命名)"))
        print()
        print("下一步：")
        print("  1) 按槽位出图，存到 %s" % assets_dir)
        print("  2) 把文件名填进 index.json 的 file，status 改 ready")
        print("  3) 跑 python %s \"%s\"" % (os.path.basename(__file__), args.prompt))
        print("RESULT_RED=0 RESULT_YELLOW=0")
        return 0

    # ---------- 校验 ----------
    print("=== Ref2VA 资产契约校验 ===")
    print("稿件：%s" % args.prompt)
    print("契约：%s" % manifest_path)

    # 素材形态 M0 = 纯提示词、不喂参考图 → 本环节不适用，直接放行（不制造假红）
    head = read_text(args.prompt)[:2000]
    if re.search(r"素材形态\s*[:：]\s*M0", head):
        print()
        print("  ✅ K0 稿件声明「素材形态 M0（纯提示词）」——不喂参考图，本环节不适用")
        print("RESULT_RED=0 RESULT_YELLOW=0")
        return 0

    if not os.path.isfile(manifest_path):
        print()
        print("🔴 K1 资产契约不存在——参考图环节完全没闭环（这就是会烧废片的那一步）")
        print()
        print("修法：先跑骨架生成，再按槽位出图：")
        print("  python %s \"%s\" --init" % (os.path.basename(__file__), args.prompt))
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1

    try:
        with io.open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except Exception as e:
        print("🔴 K1 index.json 解析失败：%s" % e)
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1

    reds, yellows, oks = check_manifest(manifest, prompt, assets_dir)

    for m in oks:
        print("  ✅ %s" % m)
    for m in yellows:
        print("  🟡 %s" % m)
    for m in reds:
        print("  🔴 %s" % m)

    print()
    print("—— 红 %d ｜ 黄 %d ——" % (len(reds), len(yellows)))
    if reds:
        print("红未清零不许进渲染：缺图/超槽位/H3 会自己编角色脸，白烧一轮 GPU。")
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(reds), len(yellows)))
    return 1 if reds else 0


if __name__ == "__main__":
    sys.exit(main())
