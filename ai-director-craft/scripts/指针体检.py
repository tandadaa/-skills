# -*- coding: utf-8 -*-
"""
指针体检（第220轮新增 · 防止"行号当章节号"复发）
====================================================
背景：沉淀 L4057 记录——旧轮次曾把内核行号当 § 号写进正文（§469/§675/§863/§1386…），
当时修过一轮；第213-219轮又复发（§2367/§4404/§7025/§4594/§6406/§6429/§7279），
第220轮修复后新增本机检兜底。

检什么（对指定 md 文件）：
  1. 怪编号：引用 §N（N>=1000 且非区间定义、非 §N.x 子编号）——大概率是行号误写。
  2. 活断链：引用 §N（24<=N<=300）但内核（或本文件）无对应定义
     ——已排除"历史映射记录"（同一上下文带 → 箭头的不算）。

不检什么：
  - 带小数点的子编号（§2.64/§227.6/§0.1）——另一层体系。
  - §2.xx/§3.xx（主线/装配单自己的编号空间）。
  - 中文数字章节引用（§二十三 等）。
  - 区间定义 §238–§240 覆盖的号。

用法：
  python 指针体检.py                     # 默认检核心六文件
  python 指针体检.py <file.md> [...]     # 检指定文件
  python 指针体检.py --selftest          # 自检（应报 2 例已知病句）

退出码：0 = 全绿；1 = 有活断链/怪编号。
只报不修（修复须人工定位真实章节，见内核 §269 工具≠数据）。
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # 技能库根目录
KERNEL = os.path.join(ROOT, "references", "判断力内核_H3第一性原理.md")

DEFAULT_FILES = [
    KERNEL,
    os.path.join(ROOT, "SKILL.md"),
    os.path.join(ROOT, "references", "H3十秒段_生产口径装配单.md"),
    os.path.join(ROOT, "references", "翻车实证库.md"),
    os.path.join(ROOT, "references", "AI国漫_学习主线.md"),
    os.path.join(ROOT, "references", "AI编剧每日自学沉淀.md"),
]

CN_DIGIT = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
            "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def cnum(s):
    """中文数字 → int（支持 一~九十九）。"""
    if s in CN_DIGIT:
        return CN_DIGIT[s]
    if s == "十":
        return 10
    if s.startswith("十"):
        rest = s[1:]
        return 10 + CN_DIGIT.get(rest, 0) if rest in CN_DIGIT else None
    if s.endswith("十"):
        return CN_DIGIT.get(s[0], 0) * 10 or None
    if "十" in s:
        a, b = s.split("十", 1)
        if a in CN_DIGIT and (b == "" or b in CN_DIGIT):
            return CN_DIGIT[a] * 10 + (CN_DIGIT.get(b, 0) if b else 0)
    return None


def kernel_defs(text):
    """从内核文本提取全部已定义编号（阿拉伯区间展开 + 子编号 + 中文数字章节）。"""
    defs = set()
    for line in re.findall(r"^#{2,4} .*$", text, re.M):
        for a, b in re.findall(r"§(\d+)(?:[–\-]§?(\d+))?", line):
            defs.add(int(a))
            if b:
                defs.update(range(int(a), int(b) + 1))
        m = re.match(r"^#{2,4} §?([一二三四五六七八九十]+)、", line)
        if m:
            n = cnum(m.group(1))
            if n:
                defs.add(n)
    # 行首独立定义（**§N ... / §N：）
    for line in re.findall(r"^(?:\*\*)?§\d+.*$", text, re.M):
        a, b = re.match(r"^(?:\*\*)?§(\d+)(?:[–\-]§?(\d+))?", line).groups()
        defs.add(int(a))
        if b:
            defs.update(range(int(a), int(b) + 1))
    # 子编号 §N.x 的宿主 N
    defs |= {int(x) for x in re.findall(r"§(\d+)\.\d", text)}
    return defs


def is_history_context(ctx):
    """历史映射记录（→ 箭头指向新编号）不算断链。"""
    return "→" in ctx or "已修复归档" in ctx


def check_file(path, defs):
    """返回 (怪编号列表, 活断链列表)，元素 = (编号, 上下文片段)。"""
    text = io.open(path, encoding="utf-8").read()
    weird, dangling = [], []
    for m in re.finditer(r"§(\d+)(?![\d.–\-])", text):
        n = int(m.group(1))
        ctx = text[max(0, m.start() - 30):m.end() + 40].replace("\n", " ")
        if n >= 1000:
            if not is_history_context(ctx):
                weird.append((n, ctx))
        elif 24 <= n <= 300 and n not in defs:
            if not is_history_context(ctx):
                dangling.append((n, ctx))
    return weird, dangling


def dup_titles(text, strict=False):
    """第三类检查（第224轮补）：同一顶级章节编号出现 ≥2 次＝重号 bug。

    背景：第223轮同一天写了两条都叫 §272（判据到机检断层 / 视频运动冲击），
    主线两条都叫 §2.83——断链全绿（都有定义），重号却让引用指向歧义。

    ★假红防线（§223 教训：机检造假红比漏报更坏）：库内已有大量**合法派生重号**
    ——§183 附则 / §202 补例标注（明写"不新开根"）/ §214 撞号修订指针（历史已知）
    ——这些是同主题追加，不是 bug。只认「两条都是 `## §N` 顶级标题、
    且标题里都无派生标记（附则/补例/补注/续/修订/不新开根）」才算真撞车。
    strict=True 用于 selftest/对照（不做派生豁免）。
    返回 [(编号, [标题行...]), ...] 仅真撞车项。
    """
    DERIVED = re.compile(r"附则|补例|补注|补充|续[：:]|不新开根|修订|勘误|更正|后段")
    # 已被人发现并写入「撞号修订指针」的历史遗留（如 §214）——有裁定，不报
    ADJUDICATED = re.compile(r"撞号[\]】]?\s*\]|撞号修订|§%s 撞号")
    seen = {}
    for line in text.splitlines():
        # 只顶级 ##（### 子标题是派生）；编号后允许空格/冒号/无分隔（第224轮自验补：
        # `## §301：标题` 与 `## §302标题` 是合法写法，旧正则 \s 会漏报这两种重号）
        m = re.match(r"^##\s*§(\d+(?:\.\d+)?)\s*(.*)$", line)
        if m:
            seen.setdefault(m.group(1), []).append(line.strip()[:100])
    out = []
    for n, lines in seen.items():
        if len(lines) < 2:
            continue
        if not strict:
            if any(DERIVED.search(x) for x in lines):
                continue   # 有派生标记 → 同主题追加，合法
            if re.search(r"§" + re.escape(n) + r"\s*撞号", text):
                continue   # 正文有撞号修订指针 → 历史已裁定，合法
        out.append((n, lines))
    return out


def selftest():
    """三例：行号当章节号、真断链、重号（第224轮补）。"""
    fake_kernel = "\n".join([
        "## §24 测试章节甲",
        "## §238–§240 区间章节",
        "## 三十三、中文数字章节",
    ])
    defs = kernel_defs(fake_kernel)
    assert 24 in defs and 239 in defs and 240 in defs and 33 in defs, "定义解析失败"

    bad1 = "证据见 §2367 的说法"          # 行号当章节号 → 怪编号
    bad2 = "承 §99 的判据"               # 无定义无箭头 → 活断链
    ok1 = "§1442→§二十四（历史映射记录）"  # 带箭头 → 豁免
    ok2 = "与 §238–§240 同族"            # 区间引用 → 应有定义

    weird1, dang1 = check_text(bad1, defs)
    weird2, dang2 = check_text(bad2, defs)
    weird3, dang3 = check_text(ok1, defs)
    weird4, dang4 = check_text(ok2, defs)

    assert len(weird1) == 1 and weird1[0][0] == 2367, f"病句1应报怪编号2367，得{weird1}"
    assert len(dang2) == 1 and dang2[0][0] == 99, f"病句2应报活断链99，得{dang2}"
    assert not weird3 and not dang3, f"映射记录应豁免，得{weird3}/{dang3}"
    assert not weird4 and not dang4, f"区间引用应豁免，得{weird4}/{dang4}"

    # 第224轮：重号——两条 §272 标题必须报，正文里的 §272 引用不计入
    dup_kernel = "\n".join([
        "## §272 判据到机检的落地断层",
        "正文引用 §272 不算重号",
        "## §272 视频段运动冲击",
        "## §273 唯一标题",
    ])
    dups = dup_titles(dup_kernel)
    assert len(dups) == 1 and dups[0][0] == "272" and len(dups[0][1]) == 2, f"重号检查失败: {dups}"
    assert dup_titles(fake_kernel) == [], "唯一编号不应报重号"
    # 派生重号豁免（§183 附则 / §202 补例 同族）——防假红
    derived_kernel = "\n".join([
        "## §183 长度预算", "## §183 附则：否定词", "## §202 主条", "### §202 补例标注（不新开根）",
    ])
    assert dup_titles(derived_kernel) == [], f"派生重号应豁免: {dup_titles(derived_kernel)}"
    assert len(dup_titles(derived_kernel, strict=True)) == 1, "strict 模式应仍报派生重号"
    # 第224轮自验回归：编号后冒号/无空格写法也须报重号
    for sep in ["：", ":", ""]:
        odd = "## §310%s标题甲\n## §310%s标题乙" % (sep, sep)
        assert len(dup_titles(odd)) == 1, f"分隔符 {sep!r} 的重号漏报: {dup_titles(odd)}"
    print("selftest PASS（怪编号/活断链/映射豁免/区间豁免/重号/派生豁免/分隔符边界 七路断言全过）")


def check_text(text, defs):
    """对一段文本跑检查（selftest 用）。"""
    weird, dangling = [], []
    for m in re.finditer(r"§(\d+)(?![\d.–\-])", text):
        n = int(m.group(1))
        ctx = text[max(0, m.start() - 30):m.end() + 40].replace("\n", " ")
        if n >= 1000:
            if not is_history_context(ctx):
                weird.append((n, ctx))
        elif 24 <= n <= 300 and n not in defs:
            if not is_history_context(ctx):
                dangling.append((n, ctx))
    return weird, dangling


def main():
    if "--selftest" in sys.argv:
        selftest()
        return
    files = [a for a in sys.argv[1:] if not a.startswith("-")] or DEFAULT_FILES
    ktext = io.open(KERNEL, encoding="utf-8").read()
    defs = kernel_defs(ktext)
    print(f"内核定义编号（含区间展开/中文数字）: {len(defs)} 个")
    total = 0
    # 第224轮：重号检查（断链查不出"两个都叫§272"——都有定义，引用却有歧义）
    dups = dup_titles(ktext)
    for n, lines in dups:
        total += 1
        print(f"[FAIL] 内核重号 §{n}（{len(lines)} 处标题定义）:")
        for line in lines:
            print(f"    {line}")
    for f in files:
        if not os.path.exists(f):
            print(f"  [跳过] 文件不存在: {f}")
            continue
        weird, dangling = check_file(f, defs)
        total += len(weird) + len(dangling)
        status = "OK" if not (weird or dangling) else "FAIL"
        print(f"[{status}] {os.path.relpath(f, ROOT)}  怪编号:{len(weird)}  活断链:{len(dangling)}")
        for n, ctx in weird[:5]:
            print(f"    怪编号 §{n}: …{ctx}…")
        for n, ctx in dangling[:5]:
            print(f"    活断链 §{n}: …{ctx}…")
    print("=== 指针体检:", "PASS 全绿" if total == 0 else f"FAIL 共{total}处", "===")
    sys.exit(0 if total == 0 else 1)


if __name__ == "__main__":
    main()
