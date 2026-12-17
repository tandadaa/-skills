#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
12 节拍情绪曲线绘制器 —— emotion-beat-curve.md 的落地脚本。

文档引用：references/emotion-beat-curve.md §三「绘制高保真折线图（PNG），标注对峙区/高潮区/反击区」。

用法：
  python3 generate_emotion_curve.py --demo                 # 用文档标准分值画示例图
  python3 generate_emotion_curve.py scores.json [-o out.png]
  python3 generate_emotion_curve.py --scores 3.5,5.2,...   # 12 个逗号分隔分值
  python3 generate_emotion_curve.py --selftest             # 判据双向反向验证

输入 scores.json 格式（任一）：
  {"beats": [3.5, 5.2, ...]}                 # 12 个 0~10 分值
  [3.5, 5.2, ...]
  {"节拍": [{"分值": 3.5}, ...]}

降级：matplotlib 不可用时自动改输出 ASCII 折线图 + 诊断表（不硬崩）。
"""
import sys
import os
import json
import argparse

# 文档 §一 标准参考分值（取区间中值），作为 --demo 与 selftest 基线
STANDARD = [3.5, 5.25, 6.75, 6.75, 4.25, 8.25, 9.1, 6.25, 9.65, 8.25, 6.75, 4.75]
BEAT_NAMES = ["悬疑起势", "冲突破局", "动作硬刚", "极限对峙", "惊悚发酵", "危机陷阱",
              "搏杀高潮", "绝境边缘", "反击反杀", "终局清算", "余波震荡", "悬念收尾"]
# 区域标注（文档 §一「剧作区域」+ §三要求标注的三区）
ZONES = {4: "对峙区", 7: "高潮区", 9: "反击区"}


def load_scores(args):
    if args.demo:
        return list(STANDARD)
    if args.scores:
        parts = [p.strip() for p in args.scores.split(",") if p.strip()]
        try:
            return [float(p) for p in parts]
        except ValueError:
            raise ValueError("--scores 必须是逗号分隔的数字")
    if args.json:
        with open(args.json, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return [float(x) for x in data]
        if isinstance(data, dict):
            for key in ("beats", "scores", "节拍", "values"):
                if key in data:
                    beats = data[key]
                    out = []
                    for b in beats:
                        if isinstance(b, dict):
                            b = b.get("分值", b.get("score", b.get("value")))
                        out.append(float(b))
                    return out
        raise ValueError("JSON 需为数组或含 beats/scores/节拍 键的对象")
    raise ValueError("需给 --demo / --scores / JSON 文件之一")


def validate(scores):
    """返回 (ok, errors)。判据来自 emotion-beat-curve.md §二。"""
    errs = []
    if len(scores) != 12:
        errs.append(f"节拍数={len(scores)}，应为 12")
    if any(not (0 <= s <= 10) for s in scores):
        errs.append("存在超出 0~10 的分值")
    if len(scores) == 12:
        if scores[0] < 3.0:
            errs.append("C1 黄金3秒：第1节拍 <3.0（文档 §二.2）")
        peaks = sum(1 for s in scores if s >= 9.0)
        if peaks < 2:
            errs.append(f"C2 波峰波谷：≥9.0 波峰仅 {peaks} 次，需≥2（文档 §二.1）")
        if scores[8] < 9.5:
            errs.append("C3 第9节拍大反转：<9.5（文档 §二.3）")
        # 持续平庸：全片落在 5~6 窄带
        if all(5.0 <= s <= 6.0 for s in scores):
            errs.append("C4 持续平庸：全片 5~6 平铺（文档 §二.1）")
    return (len(errs) == 0), errs


def ascii_chart(scores):
    """无 matplotlib 时的降级可视化：横向条形 + 区域标注。"""
    lines = ["12 节拍情绪曲线（ASCII 降级版）", "=" * 46]
    for i, s in enumerate(scores, 1):
        bar = "█" * int(round(s * 3))
        zone = f"  ← {ZONES[i]}" if i in ZONES else ""
        lines.append(f"{i:2d} {BEAT_NAMES[i-1]:4s} {s:4.1f} |{bar}{zone}")
    return "\n".join(lines)


def draw_png(scores, out_path):
    """matplotlib 折线图；返回 True 成功 / False 不可用。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib import font_manager
    except Exception:
        return False
    # 中文自动探测（Windows 用 SimHei/YaHei，Linux 用 Noto/WenQuanYi，mac 用 Arial Unicode）
    avail = {f.name for f in font_manager.fontManager.ttflist}
    for font in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "WenQuanYi Micro Hei",
                 "Arial Unicode MS", "PingFang SC"):
        if font in avail:
            plt.rcParams["font.sans-serif"] = [font]
            plt.rcParams["axes.unicode_minus"] = False
            break
    xs = list(range(1, len(scores) + 1))
    fig, ax = plt.subplots(figsize=(12, 5.2), dpi=150)
    ax.plot(xs, scores, "-o", color="#c0392b", linewidth=2.2, markersize=6, zorder=3)
    ax.fill_between(xs, scores, alpha=0.12, color="#c0392b")
    for i, s in enumerate(scores, 1):
        ax.annotate(f"{s:.1f}", (i, s), textcoords="offset points", xytext=(0, 8),
                    ha="center", fontsize=8)
        if i in ZONES:
            ax.axvspan(i - 0.5, i + 0.5, alpha=0.16, color="#f39c12", zorder=0)
            ax.annotate(ZONES[i], (i, s), textcoords="offset points", xytext=(0, -20),
                        ha="center", fontsize=8, color="#d35400", weight="bold")
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{i}\n{n}" for i, n in enumerate(BEAT_NAMES, 1)], fontsize=7)
    ax.set_ylim(0, 10.5)
    ax.set_ylabel("情绪张力 (0~10)")
    ax.set_title("12 节拍全片情绪张力曲线")
    ax.grid(axis="y", alpha=0.3)
    ax.axhline(9.0, color="#c0392b", linestyle="--", alpha=0.35, linewidth=1)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return True


def selftest():
    """判据双向反向验证：基线全过 + 三类判据各退化一次必须报红。"""
    cases = []
    ok, errs = validate(STANDARD)
    cases.append(("基线标准分值", ok and not errs))
    # 反向 1：第1节拍降到 2.0 → C1 必红
    bad1 = list(STANDARD); bad1[0] = 2.0
    ok1, e1 = validate(bad1)
    cases.append(("C1 黄金3秒退化", (not ok1) and any("C1" in x for x in e1)))
    # 反向 2：砍掉第9节拍峰值 → C3 必红
    bad3 = list(STANDARD); bad3[8] = 7.0
    ok3, e3 = validate(bad3)
    cases.append(("C3 第9节拍退化", (not ok3) and any("C3" in x for x in e3)))
    # 反向 3：全片平铺 → C4 必红
    flat = [5.5] * 12
    ok4, e4 = validate(flat)
    cases.append(("C4 持续平庸退化", (not ok4) and any("C4" in x for x in e4)))
    # 反向 4：节拍数错 → 红
    ok5, _ = validate([3.5] * 11)
    cases.append(("节拍数退化", not ok5))
    passed = sum(1 for _, r in cases if r)
    for name, r in cases:
        print(f"  [{'PASS' if r else 'FAIL'}] {name}")
    print(f"SELFTEST {passed}/{len(cases)}")
    sys.exit(0 if passed == len(cases) else 1)


def main():
    ap = argparse.ArgumentParser(description="12 节拍情绪曲线绘制器")
    ap.add_argument("json", nargs="?", help="分值 JSON 文件")
    ap.add_argument("--demo", action="store_true", help="用文档标准分值")
    ap.add_argument("--scores", help="12 个逗号分隔分值")
    ap.add_argument("-o", "--out", default="emotion_curve.png", help="PNG 输出路径")
    ap.add_argument("--selftest", action="store_true", help="判据双向反向验证")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    try:
        scores = load_scores(args)
    except Exception as e:
        print(f"[ERROR] 读入分值失败: {e}", file=sys.stderr)
        sys.exit(2)
    ok, errs = validate(scores)
    print(f"节拍数: {len(scores)}  合同判定: {'PASS' if ok else 'RED'}")
    for e in errs:
        print(f"  [RED] {e}")
    # 无论判据是否过，都画图（诊断图照样有价值）
    png_ok = draw_png(scores, args.out)
    if png_ok:
        print(f"PNG 已生成: {os.path.abspath(args.out)}")
    else:
        print("[WARN] matplotlib 不可用，降级 ASCII：")
        print(ascii_chart(scores))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
