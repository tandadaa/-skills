import os
# -*- coding: utf-8 -*-
"""
朝向机检 · 相对他者 vs 相对镜头
------------------------------------------------------------
2026-11-05 v12 实证：稿里写 `turns her back on the dying man`（背对死人），
实拍 2.67–7.67s 主角整整 5 秒背影——模型不懂 3D 关系，只能理解"背对镜头"。

规则：H3 的朝向必须写成相对镜头（camera）或相对画面（frame），
      凡是"相对另一个人/物体"的朝向动词，都会退化成背对镜头。

用法：python 朝向机检.py 稿本.txt
"""
import re
import sys

# 相对他者的朝向（危险）
# 第三项 True = 硬错，不受"同镜已有镜头朝向词"降级（背对某人不可能同时正面朝镜头）
REL_OTHER = [
    (r"turns? (?:her|his|their) back on", "背对某人 → 会被拍成背对镜头", True),
    (r"with (?:her|his|their) back (?:to|toward)", "背对某物 → 同上", True),
    (r"turns? away from", "转开 → 会被拍成背对镜头", True),
    (r"(?:faces?|facing|turns? to face) (?:the|him|her|them)\b(?!.*(?:camera|frame|lens))",
     "面向某人/某物（未声明相对镜头）→ 朝向不确定", False),
    (r"away from (?:the|him|her)", "背离某人 → 朝向不确定", False),
]

# 相对镜头/画面（安全）
REL_CAM = re.compile(
    r"(?:camera|lens|frame|viewer|three[- ]quarter|profile|front(?:al)?|"
    r"toward (?:the )?(?:right|left|upper|lower)|to (?:the )?(?:right|left) of frame|"
    r"facing (?:the )?camera|eye level)",
    re.I,
)

# 机位高度缺失（蹲/坐/跪主体）
LOW_SUBJ = re.compile(r"\b(?:crouch|kneel|sits?|sitting|squat)\w*", re.I)
CAM_HEIGHT = re.compile(r"(?:at|eye level|level with).*?(?:m\b|metre|meter)|"
                        r"(?:camera|shot|angle)\D{0,20}(?:low|high|level|eye)", re.I)


def check(path):
    raw = open(path, encoding="utf-8").read()
    lines = [l for l in raw.split("\n") if not l.lstrip().startswith("#")]
    body = "\n".join(lines)
    shots = re.split(r"\n(?=\[Shot \d+\])", body)
    red, yellow = [], []
    for blk in shots:
        m = re.match(r"\[Shot (\d+)\]", blk.strip())
        if not m:
            continue
        n = m.group(1)
        low = blk.strip().lower()
        for pat, why, hard in REL_OTHER:
            for hit in re.finditer(pat, low):
                s = max(0, hit.start() - 25)
                ctx = blk[s:hit.end() + 35].replace("\n", " ")
                # 硬错（背对/转开）不受同镜镜头词降级；软错才看是否已声明相对镜头
                if hard or not REL_CAM.search(blk):
                    red.append(f"[Shot {n}] {why}：…{ctx}…")
                else:
                    yellow.append(f"[Shot {n}] 朝向写的是他者：…{ctx}…（本镜已有镜头朝向词，可能被覆盖）")
        if LOW_SUBJ.search(blk) and not CAM_HEIGHT.search(blk):
            yellow.append(f"[Shot {n}] 主体蹲/坐/跪，但机位高度没写（易拍成俯视头顶）")
    return red, yellow


_ST_GOOD = """[Shot 1] Medium close-up, camera at chest height, 40mm lens, static. She turns to the right of frame, her eyes level.

[Shot 2] Wide shot, low angle, 24mm lens. He faces the camera and lifts his left hand.
"""


def _selftest():
    """自检：相对他者的朝向必红、相对镜头必绿、蹲跪缺机位高必黄。

    2026-11-12 新增。v12 实证是「turns her back on the dying man」被拍成
    整整 5 秒背影——所以硬错（背对/转开）必须红，且不受同镜镜头词降级。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="orient_st_")
    ok = fail = 0
    n = [0]

    def run(text=None, path=None):
        if path is None:
            n[0] += 1
            path = os.path.join(tmp, "c%02d.txt" % n[0])
            open(path, "w", encoding="utf-8").write(text)
        r = subprocess.run([sys.executable, here, path], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "")

    def case(name, text, want_red, must=(), path=None):
        nonlocal ok, fail
        rc, out = run(text, path)
        m = re.search(r"RESULT_RED=(\d+)", out)
        reds = int(m.group(1)) if m else -1
        hit = [c for c in must if c in out]
        good = (reds == 0 if want_red == 0 else reds >= want_red) and len(hit) == len(must)
        if good:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  rc=%s reds=%s 命中=%s" % (name, rc, reds, hit))

    try:
        case("A 相对镜头朝向 → 0 红", _ST_GOOD, 0)
        case("B turns her back on → 硬错红",
             "[Shot 1] Medium shot. She turns her back on the dying man.\n", 1, ("背对",))
        case("C faces him 无镜头词 → 红",
             "[Shot 1] Medium shot. She faces him across the bed.\n", 1, ("朝向不确定",))
        case("D 蹲跪没写机位高度 → 黄",
             "[Shot 1] Medium shot. She kneels beside the bed and turns to the right of frame.\n",
             0, ("机位高度",))
        rc, out = run(path=os.path.join(tmp, "nope.txt"))
        if rc == 2:
            ok += 1
            print("  PASS  E 文件不存在 → rc=2")
        else:
            fail += 1
            print("  FAIL  E 文件不存在  rc=%s" % rc)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(_selftest())
    if len(sys.argv) < 2:
        print("用法: python 朝向机检.py 稿本.txt")
        sys.exit(2)
    if not os.path.exists(sys.argv[1]):
        print("❌ 文件不存在：%s" % sys.argv[1])
        print("   用法：python 朝向机检.py <稿本.txt>")
        sys.exit(2)
    r, y = check(sys.argv[1])
    print("=" * 56)
    print("朝向机检:", sys.argv[1])
    print("-" * 56)
    for x in r:
        print("🔴", x)
    for x in y:
        print("🟡", x)
    print("-" * 56)
    print(f"红灯 {len(r)} · 黄灯 {len(y)}")
    # 2026-11-12 补：库级契约要求标准 RESULT 行，供 流水线.py 精确汇总。
    # 旧版只有「红灯 N · 黄灯 M」，下游只能靠退出码猜红数。
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(r), len(y)))
    sys.exit(1 if r else 0)
