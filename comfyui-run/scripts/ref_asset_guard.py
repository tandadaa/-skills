#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ref_asset_guard.py — 出片内嵌 prompt 的「参考图 × 投喂稿」归属核对

背景（2026-11-16 · YZ_H3__00151 实证）：
  用户反馈「所有片段都看不懂」。抽帧+转写以为是创作层病，回读成片 PNG
  内嵌 prompt 才发现：文本是《除名》S04（沈拾/香案/陈灰/铜印，证据齐全），
  但 ref_image 挂的是《凤血重燃》红衣女四格定妆拼版 Krea2-...png，
  workflow 里还躺着 宇文渊.png / 陆萦.png 等上一项目的旁路节点。
  同批 00147–00152 连续 6 段全是这张错图 → 批量错配，不是单段失误。

关键纪律：**出片不对先回读实际投喂 prompt / 内嵌 workflow 做 A/B diff，
再谈模型、再谈创作层**。本脚本就是这一步的机器载体，不判「戏好不好看」，
只判客观可查的资产归属。

原理：ComfyUI 出片 PNG 的 info["prompt"] 内嵌了本次真实提交的 graph，
  - Text 节点 → 投喂正文（可识别项目/角色）
  - MiniMaxH3ReferenceToVideo.ref_images.ref_image_N → 连线到 LoadImage
  - workflow 节点里 mode=4 的 LoadImage → 旁路残留（stale 线索）

用法：
  python3 ref_asset_guard.py <成片.png|目录> [--expect 项目名] [--map map.json]
                              [--json report.json] [--strict]
  --expect   本批应为哪个项目（权威口径；不给则从文本推断）
  --map      项目→{chars,refs} 映射 JSON；不给则用内置默认（可覆盖）
  --strict   把 UNKNOWN / STALE 也升为红灯（默认只红灯=MISMATCH）
退出码：0=无错配 1=有 MISMATCH/严格模式红 2=用法或环境错误

不造假绿：识别不出项目的图一律报 UNKNOWN（需人工确认），绝不自动判 OK。
"""
import os, re, sys, json, glob, argparse

# 内置默认映射：只放已从实证确认的，宁可 UNKNOWN 不硬判 OK
DEFAULT_MAP = {
    "projects": {
        "除名": {
            "chars": ["沈拾", "陆敬", "陈九", "崔家", "验单", "焙", "灵前那炉", "安魂香"],
            "refs": ["沈拾.png", "陆敬.png"],
        },
        "凤血重燃": {
            "chars": ["陆昭", "陆萦", "宇文渊", "阿绾", "太子妃"],
            # 2026-11-16 实证：Krea2-2ST-20261106023440_00001_.png 是红衣女+红伞
            # 四格定妆拼版（ViewImage 逐格确认），且同 workflow 旁路挂着宇文渊/陆萦。
            # 登记为凤血资产后，喂给《除名》文本会直接判 MISMATCH，不再漏报。
            "refs": ["陆昭.png", "陆萦.png", "宇文渊.png",
                     "Krea2-2ST-20261106023440_00001_.png"],
        },
    },
    # 通用/无名拼版图：无项目归属，默认 UNKNOWN（除非被某项目 refs 显式登记）
    "generic_patterns": [r"Krea2-2ST-", r"pasted/image", r"^ComfyUI_"],
}


def load_map(path):
    if path:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return DEFAULT_MAP


def read_embedded(png):
    """返回 (prompt_graph, workflow_graph)；读不到返回 (None,None)"""
    try:
        from PIL import Image
        im = Image.open(png)
        info = im.info or {}
        pr = json.loads(info["prompt"]) if "prompt" in info else None
        wf = json.loads(info["workflow"]) if "workflow" in info else None
        return pr, wf
    except Exception:
        return None, None


def extract(pr, wf):
    """抽出：投喂正文 / 实际接入的 ref 图 / 旁路残留图"""
    text = ""
    refs = []
    if pr:
        for node in pr.values():
            for v in node.get("inputs", {}).values():
                if isinstance(v, str) and len(v) > 800:
                    if len(v) > len(text):
                        text = v
        for node in pr.values():
            if "ReferenceToVideo" not in node.get("class_type", ""):
                continue
            for k, v in node.get("inputs", {}).items():
                if isinstance(v, list) and "ref_image" in k:
                    src = pr.get(str(v[0]), {})
                    refs.append(src.get("inputs", {}).get("image", "?"))
    stale = []
    if wf:
        for n in wf.get("nodes", []):
            if n.get("type") == "LoadImage" and n.get("mode") == 4:
                w = n.get("widgets_values") or []
                if w and isinstance(w[0], str) and w[0] not in ("None", ""):
                    stale.append(w[0])
    return text, refs, stale


def project_of_text(text, cfg):
    hits = {}
    for name, spec in cfg["projects"].items():
        n = sum(text.count(c) for c in spec.get("chars", []))
        if n:
            hits[name] = n
    if not hits:
        return None, 0
    best = max(hits, key=hits.get)
    return best, hits[best]


def project_of_ref(ref, cfg):
    for name, spec in cfg["projects"].items():
        for r in spec.get("refs", []):
            if r.lower() in ref.lower() or ref.lower() in r.lower():
                return name
    return None


def is_generic(ref, cfg):
    return any(re.search(p, os.path.basename(ref)) for p in cfg.get("generic_patterns", []))


def check_one(png, args, cfg):
    pr, wf = read_embedded(png)
    if pr is None:
        return {"file": os.path.basename(png), "verdict": "NO_META",
                "detail": "PNG 无内嵌 prompt（非 ComfyUI 出片或元数据被剥）"}
    text, refs, stale = extract(pr, wf)
    txt_proj, hits = project_of_text(text, cfg)
    expect = args.expect or txt_proj
    rows, red = [], False
    for ref in refs:
        rp = project_of_ref(ref, cfg)
        if expect and rp and rp != expect:
            v = "MISMATCH"; red = True
        elif expect and rp == expect:
            v = "OK"
        elif is_generic(ref, cfg) or rp is None:
            v = "UNKNOWN"   # 不硬判 OK
        else:
            v = "UNKNOWN"
        rows.append({"ref": ref, "ref_project": rp or "?", "verdict": v})
    # 文本项目与 --expect 冲突也是硬信号
    if args.expect and txt_proj and txt_proj != args.expect:
        red = True
        rows.append({"ref": "(投喂正文)", "ref_project": txt_proj,
                     "verdict": "MISMATCH", "detail": f"正文像「{txt_proj}」，但声明 expect={args.expect}"})
    # 旁路残留中出现别的项目图
    stale_foreign = []
    if expect and stale:
        for s in stale:
            sp = project_of_ref(s, cfg)
            if sp and sp != expect:
                stale_foreign.append(f"{s}({sp})")
    if not rows:
        rows.append({"ref": "(无 ref 连线)", "ref_project": "?", "verdict": "UNKNOWN"})
    has_unknown = any(r["verdict"] == "UNKNOWN" for r in rows)
    # 优先级：MISMATCH(红) > UNKNOWN(不造假绿) > STALE(仅提示) > OK
    if red:
        verdict = "MISMATCH"
    elif has_unknown:
        verdict = "UNKNOWN"
    elif stale_foreign:
        verdict = "STALE"
    else:
        verdict = "OK"
    if args.strict and verdict in ("UNKNOWN", "STALE"):
        red = True
    return {"file": os.path.basename(png), "text_project": txt_proj or "?",
            "expect": expect or "?", "verdict": verdict, "red": red,
            "rows": rows, "stale_foreign": stale_foreign}


def main():
    ap = argparse.ArgumentParser(description="出片参考图 × 投喂稿 归属核对")
    ap.add_argument("target", help="成片 PNG 或目录")
    ap.add_argument("--expect", help="本批应为哪个项目（权威口径）")
    ap.add_argument("--map", help="项目→{chars,refs} 映射 JSON")
    ap.add_argument("--json", help="报告写到此路径")
    ap.add_argument("--strict", action="store_true", help="UNKNOWN/STALE 也升红")
    args = ap.parse_args()
    try:
        cfg = load_map(args.map)
    except Exception as e:
        print("映射加载失败:", e); return 2

    if os.path.isdir(args.target):
        files = sorted(glob.glob(os.path.join(args.target, "*.png")))
    else:
        files = [args.target]
    if not files:
        print("没有可检查的 PNG"); return 2

    results = [check_one(p, args, cfg) for p in files]
    # 人读表
    print("文件            | 声明项目 | 正文项目 | 判定     | 实际 ref 图")
    print("-" * 100)
    for r in results:
        refs = ", ".join(f"{os.path.basename(x['ref'])}[{x['ref_project']}:{x['verdict']}]"
                         for x in r.get("rows", []))
        print(f"{r['file']:15} | {r.get('expect','?'):8} | {r.get('text_project','?'):8} "
              f"| {r['verdict']:8} | {refs[:70]}")
        if r.get("stale_foreign"):
            print(f"{'':15}   ⚠ workflow 旁路残留别项目图: {', '.join(r['stale_foreign'][:5])}")
        if r.get("detail"):
            print(f"{'':15}   {r['detail']}")
    reds = [r for r in results if r.get("red")]
    unknown = [r for r in results if r["verdict"] == "UNKNOWN"]
    stale = [r for r in results if r["verdict"] == "STALE"]
    print("-" * 100)
    print(f"总计 {len(results)} | MISMATCH红 {len(reds)} | UNKNOWN {len(unknown)} | STALE {len(stale)}")
    if reds:
        print("红线：以下出片的参考图与投喂正文跨项目，画面必然对不上 → 换回本角色定妆图并 reload workflow 重渲")
        for r in reds:
            print("   -", r["file"])
    if unknown:
        print("提示：UNKNOWN 不是通过，是「认不出归属、需人工确认」——别当绿灯。")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print("报告:", args.json)
    return 1 if reds else 0


if __name__ == "__main__":
    sys.exit(main())
