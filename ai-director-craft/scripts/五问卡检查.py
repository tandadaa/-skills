#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""五问卡检查脚本 —— 落表完整性机检

用法:
    python 五问卡检查.py<五问卡.md 或 .txt>
    python 五问卡检查.py <文件> --json

检查项:
    C1  表格存在且有表头
    C2  每镜行五问全部非空
    C3  时长字段为数字且总量非零
    C4  时长方差非零（PPT 检测）
    C5  五问列数正确
    C6  红灯（空值/未填）

退出码: 0 = 通过; 1 = 有红灯
"""

import os
import sys
import re
import json
import statistics


QUESTIONS = ["Q1", "Q2", "Q3", "Q4", "Q5"]


def parse_table(lines):
    """抽取 markdown 表格为 list[list[str]]，跳过分隔行"""
    rows = []
    for ln in lines:
        s = ln.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        # 跳过 |---|---| 分隔行
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        rows.append(cells)
    return rows


def find_five_q_table(rows):
    """定位五问卡表头：同时含 Q1..Q5 与'镜号'"""
    for i, r in enumerate(rows):
        joined = " ".join(r)
        if all(q in joined for q in QUESTIONS):
            return i, r
    return None, None


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1

    path = sys.argv[1]
    if not os.path.exists(path):
        print("❌ 文件不存在：%s" % path)
        print("   用法：python %s <文件>")
        return 2
    as_json = "--json" in sys.argv

    try:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"[红灯] 找不到文件: {path}")
        return 1

    rows = parse_table(lines)
    header_idx, header = find_five_q_table(rows)

    issues = []          # (code, level, msg)
    shots = []           # (shot_id, duration)

    if header_idx is None:
        issues.append(("C1", "🔴", "未找到五问卡表头（需同时含 镜号/时长/Q1/Q2/Q3/Q4/Q5）"))
    else:
        ncol = len(header)
        col = {}
        for name in ["镜号", "时长"] + QUESTIONS:
            for k, c in enumerate(header):
                if c.startswith(name):
                    col[name] = k
                    break

        missing = [n for n in ["镜号", "时长"] + QUESTIONS if n not in col]
        if missing:
            issues.append(("C5", "🔴", f"表头缺列: {', '.join(missing)}"))
        else:
            # 遇到新的非表格内容或非镜号行即停止，避免误吃文档里的其它表格
            for r in rows[header_idx + 1:]:
                sid_raw = r[col["镜号"]] if len(r) > col["镜号"] else ""
                # 镜头行判定：镜号须形如 S01-01 / SH01 / 01 等编号
                if not re.search(r"\d", sid_raw):
                    break
                if len(r) <= max(col.values()):
                    issues.append(("C5", "🔴",
                                   f"行列数不足: {' | '.join(r[:4])}..."))
                    continue
                sid = sid_raw
                # 空值检查
                empties = [q for q in QUESTIONS
                           if not r[col[q]].strip() or r[col[q]].strip() in {"-", "—", "N/A"}]
                if empties:
                    issues.append(("C2", "🔴", f"{sid}: {', '.join(empties)} 未填"))
                # 时长解析
                m = re.search(r"(\d+(?:\.\d+)?)", r[col["时长"]])
                if not m:
                    issues.append(("C3", "🔴", f"{sid}: 时长非数字 → {r[col['时长']]!r}"))
                else:
                    shots.append((sid, float(m.group(1))))

    # 时长方差检测
    durations = [d for _, d in shots]
    if len(durations) >= 2:
        mean = statistics.mean(durations)
        var = statistics.pvariance(durations)
        if var == 0:
            issues.append(("C4", "🔴",
                           f"零时长方差——全段均为 {mean:g}s，PPT 味，确定性失败"))
        else:
            sd = var ** 0.5
            cv = sd / mean if mean else 0
            if cv < 0.10 and mean > 0:
                issues.append(("C4", "🟡",
                               f"时长方差过小（CV={cv:.1%}），建议 ≥10%，当前各段: "
                               + ", ".join(f"{d:g}" for d in durations)))
    elif len(durations) < 2:
        issues.append(("C4", "🟡", f"仅解析到 {len(durations)} 个镜头，无法验方差"))

    # 输出
    if as_json:
        print(json.dumps({
            "file": path,
            "shot_count": len(shots),
            "total_duration": round(sum(durations), 2) if durations else 0,
            "passed": not any(lv == "🔴" for _, lv, _ in issues),
            "issues": [{"code": c, "level": l, "message": m} for c, l, m in issues],
        }, ensure_ascii=False, indent=2))
    else:
        print(f"== 五问卡检查: {path} ==")
        print(f"解析镜头数: {len(shots)}|  总时长: {sum(durations):g}s" if durations
              else "未解析到镜头数")
        print("-" * 46)
        if not issues:
            print("✅ 全部通过")
        for code, lv, msg in issues:
            print(f"{lv} {code}  {msg}")
        print("-" * 46)
        red = sum(1 for _, l, _ in issues if l == "🔴")
        yellow = sum(1 for _, l, _ in issues if l == "🟡")
        print(f"红灯 {red} · 黄灯 {yellow}")

    _red = sum(1 for _, lv, _ in issues if lv == "🔴")
    _yel = sum(1 for _, lv, _ in issues if lv == "🟡")
    if not as_json:
        print(f"RESULT_RED={_red} RESULT_YELLOW={_yel}")
    return 1 if _red else 0


if __name__ == "__main__":
    sys.exit(main())