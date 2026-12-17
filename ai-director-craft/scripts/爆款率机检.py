#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""爆款率机检.py —— 第一次把"好看"变成数字（补「质」这一层的空白）

依据：`references/画面吸引力与爆款执行.md` §五 爆款率审计表

背景（为什么要这个脚本）：
  此前的机检全在查**合规**（H3 格式/镜头/因果/表演形/连贯性/钩子），
  没有一条能量化"这一秒吸不吸引人"——于是出现「形式满分 + 平庸」：
  实测 31 段 0 红 0 黄，仍出三段废片。
  本脚本把审计表里**能从 prompt 文本算出来**的 5 项变成机器检查，
  剩下 4 项（前3秒划走成本/每10秒钩子/结尾社交货币/情绪主打）仍须人眼。

用法:
    python 爆款率机检.py <SEG文件...>        # 例：python 爆款率机检.py H3_SEGS/SEG*.md

判定（默认全黄——这是"质量提示"，不是"合规门禁"）:
  B1 特写占比 <50%        —— 小屏上中景/全景的脸只有几十像素，信息量趋近于零
  B2 群戏/大场面镜头       —— AI 最烂 + 观众最不看重的部分，应 <10%
  B3 缺「观众须知」         —— 与 P15 对齐：这一段观众必须知道什么
  B4 相邻段信息没推进       —— 两段观众须知高度重复 = 剧情在原地踏步（跨文件检查）
  B5 反应镜头 <1           —— "拍反应不拍事件"：每段至少一个镜头给脸/表情
  B6 无主体镜头            —— 整镜没有人物 = 空镜，不承载坐标
"""
import io
import os
import re
import sys

DD_PAT = re.compile(r"detailed_description:\s*\n(.*?)(?=\n\s*##|\n\s*overall_soundscape|\Z)", re.S | re.I)
VMK_PAT = re.compile(r"#\s*观众须知[:：][ \t]*(.+)")
SEGNUM_RE = re.compile(r"SEG(\d{1,3})", re.I)

# 景别词库（按 prompt 里常见的写法收）
CLOSE_WORDS = [r"close[- ]up", r"close shot", r"close on", r"extreme close", r"tight close",
               r"tight on", r"macro", r"detail shot"]
MEDIUM_WORDS = [r"medium shot", r"medium close", r"mid shot", r"medium two-shot", r"two-shot"]
WIDE_WORDS = [r"wide shot", r"full shot", r"long shot", r"establishing", r"wide from",
              r"panorama", r"master shot", r"full-body"]
CROWD_WORDS = [r"all students", r"the whole class", r"the class", r"everyone", r"the crowd",
               r"group of", r"crowd of", r"all of them"]
REACT_WORDS = [r"her eyes", r"his eyes", r"their eyes", r"expression", r"her face", r"his face",
               r"their face", r"stares", r"looks at", r"gaze", r"reacts", r"does not register",
               r"a crease", r"brow", r"eyes cross", r"eyes lift", r"eyes meet",
               # 受控反应也是反应（「笔不停」「不抬头」这类）
               r"keeps (?:writing|moving|working)", r"does not look", r"without looking",
               r"pauses", r"stops mid", r"freezes", r"goes still", r"holds still",
               r"swallows", r"breathes", r"exhales", r"tightens", r"loosens"]
PERSON_WORDS = [r"<Subject", r"\bhe\b", r"\bshe\b", r"\bher\b", r"\bhis\b", r"\bthey\b",
                r"\bhim\b", r"Xu Wan", r"Zhou Yu", r"Su Zhao", r"Jiang Yan", r"Li Xin",
                r"Qian Lei", r"Zheng Yao", r"figure", r"silhouette", r"person", r"man", r"woman",
                r"boy", r"girl", r"student", r"teacher"]
# 承载信息的环境/事件物件——镜里没人物但有这些，是「有功能的镜头」不是废空镜
OBJECT_WORDS = [r"paper", r"chalk", r"mist", r"crack", r"glow", r"shadow", r"door", r"light",
                r"dust", r"rain", r"window", r"blackboard", r"reflection", r"phone", r"screen",
                r"list", r"notice", r"ticket", r"bus", r"bench", r"pavement"]


def split_shots(dd):
    shots, cur, buf = [], None, []
    for ln in dd.split("\n"):
        m = re.match(r"\s*\[Shot\s*([^\]]+)\]", ln)
        if m:
            if cur is not None:
                shots.append((cur, "\n".join(buf)))
            cur, buf = m.group(1).strip(), [ln]
        elif cur is not None:
            buf.append(ln)
    if cur is not None:
        shots.append((cur, "\n".join(buf)))
    return shots


def count(patterns, text):
    return sum(1 for p in patterns if re.search(p, text, re.I))


def similarity(a, b):
    """两个观众须知的重复度（字符集合 Jaccard，简单但够用）"""
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def audit(path, text, results, metrics):
    name = os.path.basename(path)
    m = DD_PAT.search(text)
    if not m:
        results.append((path, "🟡", "B0", f"{name}：解析不到 detailed_description，跳过"))
        return None
    dd = m.group(1)
    shots = split_shots(dd)
    if not shots:
        return None
    n = len(shots)
    close = sum(1 for _, s in shots if count(CLOSE_WORDS, s) > 0)
    wide = sum(1 for _, s in shots if count(WIDE_WORDS, s) > 0)
    crowd = sum(1 for _, s in shots if count(CROWD_WORDS, s) > 0)
    react = sum(1 for _, s in shots if count(REACT_WORDS, s) > 0)
    empty = sum(1 for _, s in shots if count(PERSON_WORDS, s) == 0)
    # 没人物但承载信息（纸/粉笔/雾/手机/榜单…）的镜头算「有功能」，不算废空镜
    dead = sum(1 for _, s in shots if count(PERSON_WORDS, s) == 0 and count(OBJECT_WORDS, s) == 0)
    ratio = close / n
    # 画幅感知：16:9 横屏脸更大，门槛放宽到 35%；竖屏（默认）保持 50%
    need = 0.35 if re.search(r"16\s*[:：x×]\s*9", text[:400]) else 0.5
    vmk = VMK_PAT.search(text)
    vmk_text = vmk.group(1).strip() if vmk else ""
    hook = 1 if re.search(r"#\s*开场钩子[:：]\s*1", text) else 0

    metrics.append({"name": name, "n": n, "close": close, "wide": wide, "crowd": crowd,
                    "react": react, "empty": empty, "dead": dead, "ratio": ratio,
                    "need": need, "vmk": vmk_text, "hook": hook})

    if ratio < need:
        results.append((path, "🟡", "B1",
                        f"{name}：特写占比 {ratio*100:.0f}%（{close}/{n}）<{need*100:.0f}%"
                        f"（{'16:9 横屏' if need == 0.35 else '竖屏'}门槛）—— 观众看不到表情 = 白拍"))
    if crowd:
        results.append((path, "🟡", "B2",
                        f"{name}：出现 {crowd} 个群戏/大场面镜头（AI 最烂 + 观众最不看重）—— 建议改特写或删"))
    if len(vmk_text) < 8:
        results.append((path, "🟡", "B3",
                        f"{name}：缺/过短「观众须知」—— 这一段观众必须知道什么？写不出来 = 凑时长"))
    if react == 0:
        # 归雾段（声明了八拍）脸上裹着雾，反应只能落在身体张力上——换一套词
        body = count([r"jaw", r"spine", r"cords", r"shudder", r"rigid", r"clench", r"fingers curl"],
                     dd) if re.search(r"#\s*八拍[:：]", text) else 0
        if body == 0:
            results.append((path, "🟡", "B5",
                            f"{name}：0 个反应镜头 —— 「拍反应不拍事件」，每段至少给一次脸/表情/受控反应"))
    if dead:
        results.append((path, "🟡", "B6",
                        f"{name}：{dead} 个镜头既无人物也无信息物件（废空镜）—— 空镜不承载坐标"))
    return metrics[-1]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    results, metrics = [], []
    for path in sys.argv[1:]:
        try:
            text = io.open(path, encoding="utf-8").read()
        except Exception as e:
            print(f"== 读取失败: {path} ({e}) ==")
            continue
        audit(path, text, results, metrics)

    print("=" * 66)
    print(f"爆款率机检 · 共 {len(metrics)} 段")
    print("-" * 66)
    print(f"{'段':<12}{'镜数':>4}{'特写':>5}{'占比':>7}{'反应':>5}{'群戏':>5}{'空镜':>5}  观众须知")
    for d in metrics:
        print(f"{d['name']:<12}{d['n']:>4}{d['close']:>5}{d['ratio']*100:>6.0f}%"
              f"{d['react']:>5}{d['crowd']:>5}{d['dead']:>5}  {d['vmk'][:22]}")

    # B4 相邻段信息没推进（跨段）
    for a, b in zip(metrics, metrics[1:]):
        if a["vmk"] and b["vmk"]:
            sim = similarity(a["vmk"], b["vmk"])
            if sim >= 0.6:
                results.append((b["name"], "🟡", "B4",
                                f"{a['name']} → {b['name']} 观众须知重复度 {sim*100:.0f}% —— "
                                f"**相邻两段信息没推进，剧情在原地踏步**"))

    # C：整集弧线（量化部分）—— 跨集层不再只是"相邻去重"
    if len(metrics) >= 2:
        n = len(metrics)
        covered = sum(1 for d in metrics if len(d["vmk"]) >= 8)
        hooks = sum(d["hook"] for d in metrics)
        b4 = sum(1 for x in results if x[2] == "B4")
        print("-" * 66)
        print(f"整集弧线（量化）: 段数 {n} ｜ 观众须知覆盖 {covered}/{n}（{covered*100//n}%）"
              f" ｜ 开场钩子声明 {hooks} 段 ｜ 相邻重复(B4) {b4} 处")
        print("  ⚠️ 主观弧线机检碰不到，必须人眼：张力是否逐级爬升 / 开局承诺结尾是否兑现"
              " / 每10秒是否有钩子 / 情绪主打是否只一个")

    print("-" * 66)
    if not results:
        print("  ✅ 能量化的 5 项全过（B1 特写占比 / B2 群戏 / B3 观众须知 / B5 反应镜 / B6 空镜）")
    for _, lvl, code, msg in results:
        print(f"{lvl} {code}  {msg}")

    red = sum(1 for x in results if x[1] == "🔴")
    yel = len(results) - red
    print("-" * 66)
    # 机检分：5 项里过的项数
    passed = 5 - len({x[2] for x in results if x[2] in ("B1", "B2", "B3", "B5", "B6")})
    print(f"机检分：{passed}/5 ｜ 红灯 {red} · 黄灯 {yel}")
    print("⚠️ 审计表还有 4 项**必须人眼**：前3秒划走成本 / 每10秒钩子 / 结尾社交货币 / 情绪只主打一个")
    print("   机检 5/5 + 人眼 4/4 = 8–9 项达标 = 有爆款相；≤5 项 = 凑时长片")
    print(f"RESULT_RED={red} RESULT_YELLOW={yel}")
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
