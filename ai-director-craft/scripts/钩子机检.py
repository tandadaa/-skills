#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""钩子机检.py —— 把「每集钩子必须≥L3」从口号变成红灯

依据：`references/剧本craft.md`（吸收自外部编剧 skill）
  钩子分级 L1 好奇 / L2 担忧 / L3 选择 / L4 认知颠覆 / L5 情感卷入
  硬指标：每集 ≥L3；**第 1 集 ≥L4**；**中点集 ≥L4**；**最低点集（75% 处）≥L5**

用法:
    python 钩子机检.py <分集大纲.md> [more.md ...]

分集大纲里必须这样标（写法约定）:
    ### EP01 — 第二
    【钩子】L4 认知颠覆 —— 她从门缝里看见他在签字
    （也兼容：钩子：L4 认知颠覆 / **钩子**：L4 · 认知颠覆 / 【钩子】L4-认知颠覆）

判定:
  H1 缺等级或类型        🔴  每集都要标
  H2 等级不达标          🔴  见上表；季集数少时阈值自动放宽（<3 集只查 L3）
  H3 类型连续两集重复    🟡  类型轮换（信息断崖/选择悬置/意外闯入/局势颠覆/情感破碎）
  H4 全季类型 <3 种      🟡
  H5 钩子没写具体画面    🟡  等级类型之后应有一句"能拍出来"的描述
"""
import io
import re
import sys

LV = {1: "好奇心", 2: "担忧", 3: "选择", 4: "认知颠覆", 5: "情感卷入"}

# ── 钩子类型词表（唯一权威 · 2026-11-08 冲突审查收编）────────────
# 库内曾有三套并行的"悬念类型"词表，各说各的：
#   ① 红果 5-beat 四型：揭露 / 动作 / 抉择 / 身份
#   ② 本文件五型：信息断崖 / 选择悬置 / 意外闯入 / 局势颠覆 / 情感破碎
#   ③ ScreenWeaver 四型：揭露 / 反转 / 倒计时 / 闯入
# **定性结论（别误判成"同一个东西的三套名字"）**：
#   - ①③ 是**同类不同源**：都是"悬念的手法分类" → 真冲突，必须映射到一张表
#   - ② 是**另一维度**：我们自己的钩子分型（按"信息落差形态"命名，机器可判）
#     → 不废它，定为**主表**；外部两套作为**别名映射**收进来。
# **收编办法**：外部类型词 → 主表类型词；判据只认主表，外部词写进稿也能被 H3/H4 认出。
HOOK_KINDS = ["信息断崖", "选择悬置", "意外闯入", "局势颠覆", "情感破碎"]

HOOK_KIND_ALIAS = {
    # 红果 5-beat 四型
    "揭露": "信息断崖", "动作": "意外闯入", "抉择": "选择悬置", "身份": "信息断崖",
    # ScreenWeaver 四型
    "反转": "局势颠覆", "倒计时": "选择悬置", "闯入": "意外闯入",
    # 常见同义写法
    "揭示": "信息断崖", "曝光": "信息断崖", "揭穿": "信息断崖",
    "行动": "意外闯入", "动作钩": "意外闯入", "来人": "意外闯入",
    "选择": "选择悬置", "二选一": "选择悬置",
    "翻转": "局势颠覆", "逆转": "局势颠覆", "反打": "局势颠覆",
    "情感": "情感破碎", "情绪": "情感破碎", "虐点": "情感破碎",
}


def norm_hook_kind(k):
    """把外部/别名类型归一到主表。认不出来就原样返回（让人眼判，不静默吞）。"""
    if not k:
        return ""
    k = k.strip()
    if k in HOOK_KINDS:
        return k
    return HOOK_KIND_ALIAS.get(k, k)


EP_PAT = re.compile(r"^\s{0,4}(?:#{1,4}\s*)?(?:EP|Ep|ep|第)?\s*(\d{1,3})\s*(?:集|话)?\s*[—\-－·:：、\s]", re.M)
HOOK_PAT = re.compile(
    r"钩子[^\nL]{0,12}?L\s*([1-5])\s*[·・、,\-—\s]*([\u4e00-\u9fa5A-Za-z]{2,8})?\s*(?:——|—|–|:|：)?\s*(.{0,80})"
)


def parse(text):
    """返回 [(集号, 等级 or None, 类型 or '', 描述 or '')]"""
    # 先把文本切成"集"块
    marks = list(EP_PAT.finditer(text))
    blocks = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        blocks.append((int(m.group(1)), text[m.start():end]))
    # 去重（同一集号只留第一次，且跳过明显的"第1集/第2集"在正文里的引用）
    seen, eps = set(), []
    for num, blk in blocks:
        if num in seen:
            continue
        h = HOOK_PAT.search(blk)
        if h:
            seen.add(num)
            eps.append((num, int(h.group(1)), (h.group(2) or "").strip(), (h.group(3) or "").strip()))
        elif num not in seen and ("钩子" in blk or "EP" in blk[:20]):
            seen.add(num)
            eps.append((num, None, "", ""))
    eps.sort()
    return eps


def check(path, eps, results, total=None):
    n = len(eps)
    # 全季集数：文件可声明 `# 全季集数: 12`（分集大纲常只给前几集）；否则按本文件解析到的集数
    N = total or n
    (N,) = (N,) if N < 5 else (N,)          # 集数 <5 时中点/最低点无意义，只查第1集与其余集
    if n == 0:
        results.append((path, "🔴", "H1", "解析不到任何集——分集大纲需按 `### EP01 — 标题` 起块，并在块内写 `【钩子】L4 认知颠覆 —— 描述`"))
        return
    mid = max(1, round(N / 2))
    low = max(1, round(N * 0.75)) if N >= 5 else -1
    for num, lv, kind, desc in eps:
        if lv is None:
            results.append((path, "🔴", "H1", f"EP{num:02d}：没标钩子等级与类型（写法：`【钩子】L4 认知颠覆 —— 描述`）"))
            continue
        need = 3
        why = "其余集 ≥L3"
        if num == 1 and N >= 3:
            need, why = 4, "**第 1 集必须 ≥L4**"
        if N >= 5 and num == mid:
            need, why = 4, f"**中点集（EP{mid:02d}）必须 ≥L4**"
        if N >= 5 and num == low:
            need, why = 5, f"**最低点集（EP{low:02d}，75% 处）必须 ≥L5**"
        if lv < need:
            results.append((path, "🔴", "H2", f"EP{num:02d} 钩子 L{lv}（{LV[lv]}）不达标：需 ≥L{need}——{why}"))
        if not kind:
            results.append((path, "🟡", "H1", f"EP{num:02d} 标了 L{lv} 但没写**类型**（%s）"
                             % "、".join(HOOK_KINDS)))
        if len(desc) < 8:
            results.append((path, "🟡", "H5", f"EP{num:02d} 钩子没写具体画面（「能拍出来」的那一句）"))
    # H3 连续同类型
    for a, b in zip(eps, eps[1:]):
        if a[2] and norm_hook_kind(a[2]) == norm_hook_kind(b[2]):
            results.append((path, "🟡", "H3", f"EP{a[0]:02d} 与 EP{b[0]:02d} 钩子类型都是「{a[2]}」——**不能连续两集重复**"))
    kinds = {norm_hook_kind(k) for _, _, k, _ in eps if k}
    if 0 < len(kinds) < 3:
        results.append((path, "🟡", "H4", f"全季只用 {len(kinds)} 种钩子类型（{('、'.join(sorted(kinds)))}）——至少 3 种"))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    allr = []
    for path in sys.argv[1:]:
        try:
            text = io.open(path, encoding="utf-8").read()
        except Exception as e:
            print(f"== 读取失败: {path} ({e}) ==")
            continue
        eps = parse(text)
        import re as _re
        mt = _re.search(r"#\s*全季集数[:：]\s*(\d+)", text)
        r = []
        check(path, eps, r, int(mt.group(1)) if mt else None)
        print("=" * 62)
        print(f"钩子机检: {path}")
        print(f"解析到 {len(eps)} 集：" + "、".join(
            f"EP{n:02d}{'·L' + str(l) if l else '·未标'}" for n, l, _, _ in eps))
        print("-" * 62)
        if not r:
            print("  ✅ 钩子体系达标")
        for _, lvl, code, msg in r:
            print(f"{lvl} {code}  {msg}")
        red = sum(1 for x in r if x[1] == "🔴")
        print("-" * 62)
        print(f"红灯 {red} · 黄灯 {len(r) - red}")
        allr += r
    red = sum(1 for x in allr if x[1] == "🔴")
    yel = len(allr) - red
    print("=" * 62)
    print(f"总计：红灯 {red} · 黄灯 {yel}")
    print(f"RESULT_RED={red} RESULT_YELLOW={yel}")
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
