#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""判断证据机检 —— 查《判断证据表.md》的记录质量

用法:
    python 判断证据机检.py <判断证据表.md>
    python 判断证据机检.py <文件> --json

检查项:
    J1  表格存在且有表头
    J2  每条记录七列全部非空
    J3  病因归属是合法枚举（覆盖不足 / 规则写错 / 验证缺失 / 假问题）
    J4  证据栏有具体位置（帧号 / 镜号 / 行号 / 时间码）
    J5  证据栏禁止空话词（有点、很、感觉、似乎、有点假…）
    J6  结论必须是「判定」而非「猜测」（含验证词：验证/实测/重跑/未验证）
    J7  病型分布统计（关键输出）

退出码: 0 = 通过; 1 = 有红灯
"""

import sys
import os
import re
import json
import collections

# 三种病 + 一种假问题（假问题是必要的：不是每次不对劲都是真病）
VALID_DISEASES = {
    "覆盖不足": "规则没覆盖到这类问题 → 补规则覆盖面",
    "规则写错": "规则本身是错的 → 改规则，不是加规则",
    "验证缺失": "推导出的规则没跑过 → 去跑，别继续加",
    "假问题": "其实没问题，是验收标准太严 → 改标准，不是改作品",
}

# 空话词：这些出现在证据栏说明还没真的观察到
HOLLOW_WORDS = [
    "有点", "有些", "很", "感觉", "似乎", "好像", "微微", "稍微",
    "不太对", "怪怪的", "说不清", "说不上", "不太行", "差点",
]

# 验证状态词
VERIFY_WORDS = ["已验证", "验证过", "实测", "重跑", "未验证", "待验证", "已重跑"]

# 证据定位词：具体位置的标志
LOCATOR_WORDS = [
    "SEG", "Shot", "镜", "帧", "行", "秒", "s)", "s，", "0.", "@",
]


def parse(text):
    """解析 markdown 表格，返回记录列表"""
    rows = []
    lines = text.split("\n")

    # 找表头
    header_idx = None
    for i, ln in enumerate(lines):
        if ln.strip().startswith("|") and "病型" in ln and "证据" in ln:
            header_idx = i
            break
    if header_idx is None:
        return None, None

    # 读表头列名
    header = [c.strip() for c in lines[header_idx].strip().strip("|").split("|")]

    # 跳过分隔行
    start = header_idx + 1
    if start < len(lines) and re.match(r"^\s*\|[\s\-:|]+\|\s*$", lines[start]):
        start += 1

    for ln in lines[start:]:
        if not ln.strip().startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) < len(header):
            cells += [""] * (len(header) - len(cells))
        rows.append(dict(zip(header, cells)))
    return header, rows


def check(header, rows):
    issues = []

    def red(level, code, row, msg):
        issues.append({"level": level, "code": code, "row": row, "msg": msg})

    if not rows:
        red("🔴", "J1", "-", "表格里没有记录。判断力只能靠记录累积，空表等于没开始。")
        return issues

    for idx, r in enumerate(rows, start=1):
        tag = r.get("镜号/位置") or r.get("镜号") or f"#{idx}"
        vals = list(r.values())

        # 占位行跳过（待补 / 空行）
        if all((not v or v in ("-", "—", "待补", "TBD")) for v in vals):
            continue

        # J2 全列非空
        for k, v in zip(header, vals):
            if not v or v in ("-", "—", "待填", "TBD"):
                red("🔴", "J2", tag, f"「{k}」空着。空值不产生判断力。")

        # J3 病型枚举
        dis = (r.get("病型归属") or r.get("病型") or "").strip()
        if dis and dis not in VALID_DISEASES:
            red("🔴", "J3", tag,
                f"病型「{dis}」不在枚举里。合法值只有：{' / '.join(VALID_DISEASES)}")

        # J4 证据有具体定位
        ev = (r.get("证据（具体位置）") or r.get("证据") or "").strip()
        if ev and not any(w in ev for w in LOCATOR_WORDS):
            red("🔴", "J4", tag,
                f"证据「{ev[:24]}…」没有具体位置。要写镜号/帧号/行号/时间码，不能只描述。")

        # J5 证据栏空话
        if ev:
            hit = [w for w in HOLLOW_WORDS if w in ev]
            if hit:
                red("🔴", "J5", tag,
                    f"证据栏含空话词 {hit}。「有点/感觉/似乎」= 还没真的观察到，换成看得见的现象。")

        # J6 结论有验证状态（先看「验证状态」独立列；没有该列时才回落到结论列）
        con = (r.get("结论") or "").strip()
        status = (r.get("验证状态") or "").strip()
        if not status and con and not any(w in con for w in VERIFY_WORDS):
            red("🟡", "J6", tag,
                f"「验证状态」列空，且结论「{con[:20]}…」里没有验证词"
                f"（{'/'.join(VERIFY_WORDS[:3])}…）。推断不是判断。")

    return issues


def stats(rows):
    counter = collections.Counter()
    total = 0
    for r in rows:
        vals = list(r.values())
        if all((not v or v in ("-", "—", "待补", "TBD")) for v in vals):
            continue
        total += 1
        d = (r.get("病型归属") or r.get("病型") or "").strip()
        if d:
            counter[d] += 1
    return dict(counter), total


def diagnose(counter, total):
    """根据病型分布给诊断结论"""
    if not total:
        return "还没有记录。"

    lines = []
    for d, n in sorted(counter.items(), key=lambda x: -x[1]):
        pct = n / total * 100
        lines.append((d, n, pct))

    top = lines[0]
    diagnosis = {
        "覆盖不足": "→ **补规则覆盖面**。你的问题在「没想到这一类」，不是「写错了」。继续加规则是正解。",
        "规则写错": "→ **改规则，不是加规则**。你在用错误的规则生成废片，再多规则只会错得更整齐。这是三种病里最危险的一种。",
        "验证缺失": "→ **停止加规则，去跑片**。你的体系已经够厚了，缺的是证据。规则不是想出来的，是跑出来的。",
        "假问题": "→ **改验收标准，不是改作品**。你在拿自己定的严格标准审自己。回头问：这条铁律有真人影视为据吗？",
    }

    out = [f"主病型：**{top[0]}**（{top[1]}/{total} 条，{top[1]/total*100:.0f}%）",
           diagnosis.get(top[0], "→ 病型混合，继续记录到 20 条以上再看分布。")]

    # 单一病型占比过高预警
    if top[1] / total > 0.7 and total >= 5:
        out.append(f"⚠️ **单一病型占比 {top[1]/total*100:.0f}%。** "
                   f"这通常意味着你只在处理自己擅长发现的那类问题，"
                   f"另几类是盲区 —— 盲区不会被自查发现。")

    if total < 20:
        out.append(f"（记录 {total} 条。**满 20 条**后分布才有意义，"
                   f"之前不要下结论。）")
    return "\n".join(out)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    path = sys.argv[1]
    if not os.path.exists(path):
        print(f"❌ 文件不存在：{path}")
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    header, rows = parse(text)
    if header is None:
        print("❌ 没找到「病型归属」+「证据」表头。确认用的是《判断证据表.md》的格式。")
        sys.exit(1)

    issues = check(header, rows)
    counter, total = stats(rows)

    if "--json" in sys.argv:
        print(json.dumps({
            "total": total,
            "distribution": counter,
            "diagnosis": diagnose(counter, total),
            "issues": issues,
        }, ensure_ascii=False, indent=2))
        sys.exit(1 if any(i["level"] == "🔴" for i in issues) else 0)

    print("=" * 62)
    print("  判断证据机检")
    print("=" * 62)
    print(f"文件：{os.path.basename(path)}")
    print(f"记录：{total} 条\n")

    print("【病型分布】")
    if counter:
        for d, n in sorted(counter.items(), key=lambda x: -x[1]):
            bar = "█" * n
            note = VALID_DISEASES.get(d, "")
            print(f"  {d:6s} {n:3d} 条  {bar}")
            print(f"         {note}")
    else:
        print("  （空）")

    print("\n【诊断】")
    for ln in diagnose(counter, total).split("\n"):
        print(f"  {ln}")

    print("\n【逐条检查】")
    if not issues:
        print("  ✅ 全部通过")
    else:
        cur_row = None
        for it in issues:
            if it["row"] != cur_row:
                print(f"\n  {it['level']} {it['row']}")
                cur_row = it["row"]
            print(f"    [{it['code']}] {it['msg']}")

    reds = sum(1 for i in issues if i["level"] == "🔴")
    yellows = sum(1 for i in issues if i["level"] == "🟡")
    print("\n" + "=" * 62)
    print(f"  🔴 {reds} 项   🟡 {yellows} 项")
    print("=" * 62)

    if reds == 0 and yellows == 0 and total > 0:
        print("\n✅ 这批记录合格。判断力开始累积了。\n")

    # 与流水线.py 的 RED_PAT 对齐，便于被主编排器统一捕获
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (reds, yellows))

    sys.exit(1 if reds else 0)


if __name__ == "__main__":
    main()
