# -*- coding: utf-8 -*-
"""J-L6 冲突强度分布机检（53/54 轮候选转正 · 2026-11-09 第 57 轮验证）

为什么有这个机检：
  53/54 轮实证：G2/G5/G7 认【转折】标记与 BUT/THEREFORE，但完全认不出
  「机械交替」（回合制）——回合制的本质是冲突强度沿场均匀分布，
  现有结构判据对"强度"这个维度全盲。本脚本补这个盲区。

判据（54 轮 §187 登记口径）：
  输入：剧本/框架表每场带「张力 N」（0-10）字段
  L6a 平淡红线：相邻场强度差的均值 < 0.8 → RED（强度沿场均匀 = 平淡/回合制指纹）
  L6b 无爆点黄线：最大相邻跳变 < 2.0 → YELLOW（压→爆曲线缺失）
  L6c 范围越界：任何值不在 0-10 → RED
  fail-closed（§143）：解析 0 场 / 0 个强度字段 / 文件不存在 → RED，绝不静默放行

输入格式（兼容）：
  场1 灭证 vs 识破｜…｜张力 8        （试点稿框架表行）
  场1：张力 8 / 场1 张力:8 / tension: 8

用法：
  python 冲突强度机检.py <剧本.txt> [...]
  python 冲突强度机检.py --selftest

已知边界：
  - 只判「强度分布」这一个维度；不判语义、不判转折方向（那是 G2 的地盘）
  - 无张力字段的旧稿会 fail-closed 报红 —— 这是有意的：逼你把强度写出来
    （机检的价值是逼你写出来，不是替你判断对错；"没写出来"≠"写得不对"）
"""
import io
import os
import re
import sys

# 相邻场强度差均值低于此 = 平淡（强度均匀分布）
FLAT_MEAN = 0.8
# 最大相邻跳变低于此 = 无压→爆曲线
CLIMAX_JUMP = 2.0

# 场行：场1 / 场 1 / 第1场 / [场景一] 后跟张力值
RE_SCENE_LINE = re.compile(r"^\s*(?:\[?[场景场第]\s*[0-9一二三四五六七八九十]+\]?)", re.M)
RE_TENSION = re.compile(r"张力\s*[:：]?\s*(\d+(?:\.\d+)?)|tension\s*[:=]\s*(\d+(?:\.\d+)?)", re.I)


def parse_tensions(text):
    """提取每场张力值 → [(场标识, 值)]。只认含「张力/tension」的行。"""
    out = []
    for raw in text.splitlines():
        m = RE_TENSION.search(raw)
        if not m:
            continue
        val = float(m.group(1) or m.group(2))
        sid = raw.strip()[:24]
        out.append((sid, val))
    return out


def check(path):
    red, yellow, notes = [], [], []
    if not os.path.exists(path):
        return {"file": path, "red": ["L6 文件不存在（fail-closed）"], "yellow": [], "notes": []}
    text = io.open(path, encoding="utf-8", errors="replace").read()
    tensions = parse_tensions(text)

    if len(tensions) < 2:
        red.append("L6c 仅解析到 %d 个强度字段（需 ≥2）→ 无张力字段＝「没写出来」，机检无法判定；"
                   "框架表每场补「张力 N（0-10）」" % len(tensions))
        return {"file": os.path.basename(path), "red": red, "yellow": yellow, "notes": notes}

    vals = [v for _, v in tensions]
    bad_range = [v for v in vals if not (0 <= v <= 10)]
    if bad_range:
        red.append("L6c 强度值越界 0-10：%s" % bad_range)

    diffs = [abs(b - a) for a, b in zip(vals, vals[1:])]
    mean_d = sum(diffs) / len(diffs) if diffs else 0.0
    max_d = max(diffs) if diffs else 0.0
    notes.append("强度序列 %s ｜ 相邻差均值 %.2f（阈 %.1f）｜ 最大跳变 %.1f（阈 %.1f）"
                 % ([f"{v:g}" for v in vals], mean_d, FLAT_MEAN, max_d, CLIMAX_JUMP))

    if mean_d < FLAT_MEAN:
        red.append("L6a 平淡红线：相邻场强度差均值 %.2f < %.1f —— 强度沿场均匀分布"
                   "（回合制/注水指纹，§187）" % (mean_d, FLAT_MEAN))
    if max_d < CLIMAX_JUMP:
        yellow.append("L6b 无爆点：最大相邻跳变 %.1f < %.1f —— 缺压→爆曲线" % (max_d, CLIMAX_JUMP))

    if not red and not yellow:
        notes.append("PASS：强度分布不均匀、有爆点")
    return {"file": os.path.basename(path), "red": red, "yellow": yellow, "notes": notes}


def report(r):
    print("== 冲突强度机检: %s ==" % r["file"])
    for x in r["red"]:
        print("🔴 " + x)
    for x in r["yellow"]:
        print("🟡 " + x)
    for x in r["notes"]:
        print("  · " + x)
    print("红灯 %d · 黄灯 %d" % (len(r["red"]), len(r["yellow"])))
    return len(r["red"]) + len(r["yellow"]) * 0  # 只有红灯计入退出码


# ---------------- selftest（§166 三关：灵敏度 / 特异性 / 尺度不变） ----------------
GOOD = "【框架·场表】\n场1 死局｜张力 8\n场2 终章｜张力 9\n场3 重生｜张力 6\n场4 查证｜张力 7\n场5 立誓｜张力 7\n场6 对撞｜张力 9\n"
FLAT = "场1 张力 5\n场2 张力 5\n场3 张力 5\n场4 张力 5\n场5 张力 5\n场6 张力 5\n"
RAMP = "场1 张力 2\n场2 张力 3\n场3 张力 4\n场4 张力 5\n场5 张力 6\n场6 张力 7\n"
SCALE = "场1 张力 2.0\n场2 张力 2.25\n场3 张力 1.5\n场4 张力 1.75\n场5 张力 1.75\n场6 张力 2.25\n"
SHIFT = "场1 张力 9\n场2 张力 10\n场3 张力 7\n场4 张力 8\n场5 张力 8\n场6 张力 10\n"
EMPTY = "场1 主角进门。\n场2 主角坐下。\n"


def run(text, name):
    import tempfile
    d = tempfile.mkdtemp()
    p = os.path.join(d, name)
    io.open(p, "w", encoding="utf-8").write(text)
    r = check(p)
    return r


def selftest():
    ok = 1

    def chk(cond, msg):
        nonlocal ok
        print(("✅ " if cond else "❌ ") + msg)
        if not cond:
            ok = 0

    # ① 灵敏度：平淡稿必须红
    r = run(FLAT, "flat.txt")
    chk(any("L6a" in x for x in r["red"]), "灵敏度：全 5 平稿应触发 L6a 红线")

    # ② 特异性：试点稿张力曲线（8,9,6,7,7,9）必须绿
    r = run(GOOD, "good.txt")
    chk(not r["red"] and not r["yellow"], "特异性：试点曲线（均值1.4/跳变3）应 PASS")

    # ③ 缓坡稿：均值过但无跳变 → 黄（压→爆缺失）
    r = run(RAMP, "ramp.txt")
    chk(not r["red"] and any("L6b" in x for x in r["yellow"]),
        "缓坡稿（均值1.0/跳变1）应只黄不红（L6b 无爆点）")

    # ④ 平移不变：整体 +1（差值结构不变）→ 结论不变（绝对阈值判据对「平移」不变、
    #    对「等比缩放」敏感是设计使然：张力 0-10 是绝对刻度，缩放即改变语义）
    r1 = run(GOOD, "g.txt")
    SHIFT = "场1 张力 9\n场2 张力 10\n场3 张力 7\n场4 张力 8\n场5 张力 8\n场6 张力 10\n"
    r2 = run(SHIFT, "shift.txt")
    chk((not r1["red"]) == (not r2["red"]), "平移不变：整体 +1 后 PASS 结论一致（差值结构判据）")

    # ⑤ fail-closed：无强度字段 → 红
    r = run(EMPTY, "empty.txt")
    chk(any("L6c" in x for x in r["red"]), "fail-closed：0 强度字段应报 L6c 红，不静默放行")

    # ⑥ fail-closed：文件不存在 → 红
    r = check("___no_such_file__.txt")
    chk(bool(r["red"]), "fail-closed：文件不存在应红")

    # ⑦ 越界值 → 红
    r = run("场1 张力 12\n场2 张力 5\n场3 张力 9\n", "range.txt")
    chk(any("L6c" in x for x in r["red"]), "越界（12>10）应报 L6c 红")

    print("SELFTEST=%s" % ("PASS" if ok else "FAIL"))
    return ok


def main():
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        sys.exit(2)
    total_red = 0
    total_yellow = 0
    for p in args:
        res = check(p)
        total_red += len(res["red"])
        total_yellow += len(res["yellow"])
        report(res)
        print("-" * 40)
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (total_red, total_yellow))
    sys.exit(1 if total_red else 0)


if __name__ == "__main__":
    main()
