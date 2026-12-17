#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""连贯性机检.py —— 跨段一致性（四锚法）的红灯

依据：`references/长视频连贯性.md`（吸收自李一帆《AI长视频丝滑连贯的3个方法》）

四锚：① 角色锚（槽位映射）② 场景锚（参数包，只改动作不改场景）
      ③ 接缝锚（末帧续接 + 首秒微动 + 桥接镜 + 段尾落地）④ 锁定句（正/负）

用法:
    python 连贯性机检.py <SEG文件...>          # 例：python 连贯性机检.py H3_SEGS/SEG*.md

判定:
  C1 缺正向一致性锁定句        🟡（声明 `# 连贯性: 1` 后升 🔴）
  C2 negative 缺反向锁定词     🟡（同上）
  C3 段2+ 的 [Shot 1] 没写"继承上段末帧"  🟡（同上）
  C4 段2+ 的 [Shot 1] 没写"首秒微动"      🟡（同上）
  C5 段末镜以高速运动结束      🟡  绝不在甩镜中间结束片段
  C6 全片缺 0.8-1.5s 环境桥接镜 🟡（只报一次）
  C7 同段内场景锚点切换 >1     🟡
"""
import io
import os
import re
import sys

# ---------------- 词库 ----------------
LOCK_POS_KEYS = ["continuity lock", "same visual style", "consistent facial features", "no identity change"]
LOCK_NEG_KEYS = ["style drift", "style change", "character change", "identity swap",
                 "sudden color shift", "sudden lighting change"]
INHERIT_KEYS = ["inherited from the previous", "previous segment", "continues from", "picked up from"]
MICRO_KEYS = ["micro-movement", "micro movement", "only micro", "a slow blink", "one slow blink",
              "dust drifting", "dust hangs", "a slow breath", "breathing", "blink"]
FAST_END_KEYS = ["whip pan", "whip-pan", "rapid pan", "fast zoom", "quick whip", "flings the camera",
                 "snap zoom", "accelerating pan"]
BRIDGE_KEYS = ["dust drifting", "dust hangs", "leaves blow", "leaves blowing", "cloud passes",
               "cloud drifting", "wind moves", "light shifts across", "air shimmers"]
SCENE_KEYS = ["new location", "different room", "another room", "cuts to the corridor",
              "cuts to the stairwell", "cuts to the rooftop", "changes location"]

SHOT1_RE = re.compile(r"\[Shot 1\][^\n]*", re.I)
SHOT_RE = re.compile(r"\[Shot (\d+)\]", re.I)
SEGNUM_RE = re.compile(r"SEG(\d{1,3})", re.I)
DECL_RE = re.compile(r"^#\s*连贯性[:：]\s*1\s*$", re.M)


def blocks(text):
    """返回 (prompt_block, negative_block)"""
    fences = re.findall(r"```[a-zA-Z]*\n(.*?)```", text, re.S)
    prompt = fences[0] if fences else ""
    neg = ""
    m = re.search(r"negative_prompt[^\n]*\n+```[a-zA-Z]*\n(.*?)```", text, re.S)
    if m:
        neg = m.group(1)
    elif len(fences) > 1:
        neg = fences[-1]
    return prompt, neg


def last_shot_text(prompt):
    """取最后一个 [Shot N] 及其后文本"""
    ms = list(SHOT_RE.finditer(prompt))
    if not ms:
        return ""
    return prompt[ms[-1].start():]


def check(path, text, results, declared_files):
    name = os.path.basename(path)
    declared = bool(DECL_RE.search(text))
    prompt, neg = blocks(text)
    if not prompt:
        results.append((path, "🟡", "C0", f"{name}：解析不到 ```text prompt 块，跳过连贯性检查"))
        return declared
    m = SEGNUM_RE.search(name) or SEGNUM_RE.search(path)
    num = int(m.group(1)) if m else 0
    is_cont = num >= 2 or (num == 0 and "SEG01" not in name)

    def hit(keys, s):
        low = s.lower()
        return [k for k in keys if k in low]

    # C1 正向锁定句
    got = hit(LOCK_POS_KEYS, prompt)
    if len(got) < 1:
        results.append((path, "🔴" if declared else "🟡", "C1",
                        f"{name}：缺**正向一致性锁定句**（`Continuity lock: same visual style / consistent facial features / no identity change / consistent lighting and background`）"))
    # C2 反向锁定词
    gotn = hit(LOCK_NEG_KEYS, neg)
    if len(gotn) < 2:
        results.append((path, "🔴" if declared else "🟡", "C2",
                        f"{name}：negative 缺**反向锁定词**（至少 2 个；现在 {len(gotn)} 个）—— `style drift, style change, character change, identity swap, sudden color shift, sudden lighting change`"))
    # C3/C4 接缝锚（非首段）
    # 取所有含 [Shot 1] 的行（subject_definitions 里也有 [Shot 1] 标注，只取第一行会漏）
    s1t = "\n".join(SHOT1_RE.findall(prompt))
    if is_cont:
        if not hit(INHERIT_KEYS, s1t):
            results.append((path, "🔴" if declared else "🟡", "C3",
                            f"{name}：`[Shot 1]` 没写**继承上段末帧**（`inherited from the previous segment's last frame`）"))
        if not hit(MICRO_KEYS, s1t):
            results.append((path, "🔴" if declared else "🟡", "C4",
                            f"{name}：`[Shot 1]` 没写**首秒微动**（呼吸/眨眼/尘埃，然后才上大动作）—— 接缝会露"))
    # C5 段尾高速运动
    tail = last_shot_text(prompt)
    gotf = hit(FAST_END_KEYS, tail)
    if gotf:
        results.append((path, "🟡", "C5",
                        f"{name}：末镜以高速运动结束（{gotf[0]}）—— **绝不在甩镜中间结束片段**，末镜要减速落地"))
    # C7 同段换场景
    gots = hit(SCENE_KEYS, prompt)
    if len(gots) >= 2:
        results.append((path, "🟡", "C7",
                        f"{name}：同段内场景锚点切换 {len(gots)} 次（{('、'.join(gots))}）—— 一段只锁一个场景锚"))
    declared_files.append((name, declared))
    return declared


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    results, declared_files, bridge_files = [], [], []
    any_declared = False
    for path in sys.argv[1:]:
        try:
            text = io.open(path, encoding="utf-8").read()
        except Exception as e:
            print(f"== 读取失败: {path} ({e}) ==")
            continue
        if check(path, text, results, declared_files):
            any_declared = True
        low = text.lower()
        if any(k in low for k in BRIDGE_KEYS):
            bridge_files.append(os.path.basename(path))

    print("=" * 62)
    print(f"连贯性机检（四锚法）· 共 {len(declared_files)} 个文件")
    dec = sum(1 for _, d in declared_files if d)
    print(f"声明 `# 连贯性: 1` 的文件：{dec}/{len(declared_files)}"
          + ("（严格模式：C1–C4 为红灯）" if dec else "（宽松模式：C1–C4 只给黄灯）"))
    print("-" * 62)
    if not results and bridge_files:
        print("  ✅ 四锚齐全（锁定句 / 末帧续接 / 首秒微动 / 段尾落地）")
    for _, lvl, code, msg in results:
        print(f"{lvl} {code}  {msg}")
    if not bridge_files and declared_files:
        print("🟡 C6  全片没有 0.8–1.5s 的**环境桥接镜**（尘埃/落叶/云/光移）——段间硬切会露接缝")
    elif bridge_files:
        print(f"  ✅ C6 已见桥接镜：{('、'.join(bridge_files[:6]))}{'…' if len(bridge_files) > 6 else ''}")
    red = sum(1 for x in results if x[1] == "🔴")
    yel = len(results) - red + (0 if bridge_files else 1 if declared_files else 0)
    print("-" * 62)
    print(f"红灯 {red} · 黄灯 {yel}")
    print(f"RESULT_RED={red} RESULT_YELLOW={yel}")
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
