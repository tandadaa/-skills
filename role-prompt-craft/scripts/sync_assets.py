# -*- coding: utf-8 -*-
"""角色资产归整校验。用户 2026-11-07 指令「以后生图或者有新的，你也一块规整一下」。

检查五件事：canonical 路径在不在 / .md 原文与 .html 展示版是否齐全且内容未丢 /
有没有未登记的新角色资产（只提示不判红）/ 双词族机检是否 0 红 /
C 族 v4 画风串自检（禁摄影向残留词、品类锚、一键复制按钮）。
只读，不移动、不删除任何文件。
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(r"C:\Users\谭\.workbuddy\skills\role-prompt-craft")
DESK = Path(r"C:\Users\谭\Desktop\重燃")
WS = Path(r"C:\Users\谭\WorkBuddy\2026-11-05-00-20-56")
# 2026-11-10 收编：WS 只留历史实跑资产（23MB Krea2 画廊）；机检链已自包含进技能
CANON = ROOT / "references"   # 4 个词库/基准卡的唯一 canonical

# 2026-11-07 22:15：桌面 .md 全转 .html 展示版，技能内 .md 成为唯一原文 canonical。
# 格式不同不做 md5，改为校验展示版仍含关键锚词（防转换丢内容）。
PAIRS = [
    (ROOT / "references" / "《角色提示词想象方法论·学习笔记》.md",
     DESK / "《角色提示词想象方法论·学习笔记》.html",
     ("十一维", "独占锚", "SOP")),
    (ROOT / "references" / "《凤血重燃》人物参考图提示词集_v3.md",
     DESK / "《凤血重燃》人物参考图提示词集_v3.html",
     ("十一维", "陆昭", "还原度100%", "FRAMED FROM THE COLLARBONE DOWN")),
]

REQUIRED = [
    ROOT / "SKILL.md",
    ROOT / "references" / "资产索引.md",
    ROOT / "references" / "链路实证_Krea2.md",
    ROOT / "references" / "画风纠偏_3D国漫真实风.md",
    DESK / "《凤血重燃》男主_3D国漫真实风_四视图提示词.html",
    DESK / "《凤血重燃》AI漫剧立项与剧本v1.html",
    DESK / "《凤血重燃》完整剧本60集.html",
    DESK / "《凤血重燃》整合H3提示词包.html",
    DESK / "角色参考图",
    CANON / "角色提示词库.md",
    CANON / "角色提示词_base版.md",
    CANON / "角色提示词_3D国漫四视图词族.md",
    CANON / "古风设定卡_基准卡.md",
    ROOT / "scripts" / "check_role_diff.py",
]

# 2026-11-10：WS 的 23MB Krea2 实跑资产降级为「可选留档」——缺了不判红，
# 它们不是活跃链，收进技能包只会把体积翻倍。
OPTIONAL_WS = [WS / "古风设定卡_Krea2两阶段_可Load.json", WS / "build_krea2_gallery.py", WS / "Krea2_角色卡对照"]

REGISTERED = ({p.name for p in REQUIRED} | {o.name for o, _, _ in PAIRS}
              | {v.name for _, v, _ in PAIRS}
              | {"E01.html", "E02.html", "E03.html"})
KEYWORDS = ("角色", "提示词", "设定卡", "词族", "基准", "定妆", "参考图")


def md5(path):
    return hashlib.md5(path.read_bytes()).hexdigest()


red = []

print("=== 1. canonical 路径 ===")
for p in REQUIRED + [o for o, _, _ in PAIRS] + [v for _, v, _ in PAIRS]:
    if p.exists():
        print(f"  OK   {p}")
    else:
        print(f"  MISS {p}")
        red.append(f"缺失：{p}")

print("\n--- 1b. 历史实跑资产（可选，缺了不判红）---")
for p in OPTIONAL_WS:
    print(f"  {'OK  ' if p.exists() else '--  '} {p.name}  {'留档在' if p.exists() else '已不存在（不影响机检链）'}")
print("\n=== 2. .md 原文 ⇄ .html 展示版（锚词校验，不做 md5） ===")
for origin, view, anchors in PAIRS:
    if not (origin.exists() and view.exists()):
        continue
    text = view.read_text(encoding="utf-8", errors="replace")
    missing = [a for a in anchors if a not in text]
    if missing:
        print(f"  LOST {view.name}  缺锚词 {missing} → 转换可能丢内容")
        red.append(f"展示版内容缺失：{view.name} {missing}")
    else:
        print(f"  OK   {origin.name} ⇄ {view.name}  锚词 {len(anchors)}/{len(anchors)}")

print("\n=== 3. 未登记的角色类文件（只提示，不判红） ===")
unregistered = []
for base in (DESK, WS):
    if not base.exists():
        continue
    for p in sorted(list(base.glob("*.md")) + list(base.glob("*.html"))):
        if p.name not in REGISTERED and any(k in p.name for k in KEYWORDS):
            unregistered.append(p)
if unregistered:
    for p in unregistered:
        print(f"  ?    {p}")
    print("  ↑ 多为 11-05～11-06 历史试水产物；若是新资产，按 SKILL.md §五 登记进 资产索引.md")
else:
    print("  无")

print("\n=== 4. 双词族机检 ===")
script = ROOT / "scripts" / "check_role_diff.py"
if script.exists():
    r = subprocess.run([sys.executable, str(script)], cwd=str(script.parent),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"RESULT_RED=(\d+)", r.stdout)
    n = int(m.group(1)) if m else -1
    for line in r.stdout.strip().splitlines():
        if line.startswith(("A_ROLE_COUNT", "RESULT_RED")):
            print(f"  {line}")
    if n != 0:
        red.append(f"机检未过：RESULT_RED={n}")
        for line in r.stdout.splitlines():
            if "RED:" in line:
                print(f"  {line.strip()}")
else:
    red.append("机检脚本不存在")
    print("  MISS check_role_diff.py")

print("\n=== 5. C 族 v4 画风串自检（2026-11-08 真人感翻车纠偏） ===")
# 只扫可投喂代码块；说明文字里把禁词当例子列举是合法的，不算命中。
PHOTO = ("shallow depth of field", "cinematic soft studio lighting",
         "believable facial anatomy", "live-action-adjacent",
         "subsurface-scattering porcelain skin")
ANCHOR = "A single rendered still frame from a high-end Chinese 3D donghua series"
for p in (ROOT / "references" / "画风纠偏_3D国漫真实风.md",
          DESK / "《凤血重燃》男主_3D国漫真实风_四视图提示词.html"):
    if not p.exists():
        continue
    txt = p.read_text(encoding="utf-8", errors="replace")
    if p.suffix == ".html":
        blocks = re.findall(r"<pre\b[^>]*>\s*<code>(.*?)</code>", txt, re.S)
    else:
        blocks = re.findall(r"```\s*\n(.*?)\n```", txt, re.S)
    body = "\n".join(blocks)
    bad = [w for w in PHOTO if w in body]
    if bad:
        red.append(f"v4 代码块残留摄影向词：{p.name} {bad}")
        print(f"  BAD  {p.name}  {bad}")
    elif not blocks:
        red.append(f"v4 无可投喂代码块：{p.name}")
    else:
        print(f"  OK   {p.name}  代码块 {len(blocks)} 段 / 摄影向词 0")
    if p.suffix == ".html":
        if ANCHOR not in body:
            red.append(f"v4 品类锚缺失：{p.name}")
            print(f"  BAD  {p.name}  缺品类锚")
        nbtn = txt.count("一键复制本段提示词")
        if nbtn != len(blocks):
            red.append(f"一键复制按钮 {nbtn} ≠ 代码块 {len(blocks)}：{p.name}")
            print(f"  BAD  {p.name}  按钮 {nbtn} ≠ 代码块 {len(blocks)}")

print("\n=== 6. canonical ⇄ 源工作区历史快照（md5 对账，只提示不判红）===")
drift, absent = [], []
for n in ["角色提示词库.md", "角色提示词_3D国漫四视图词族.md",
          "古风设定卡_基准卡.md", "角色提示词_base版.md"]:
    a, b = CANON / n, WS / n
    if not b.exists():
        absent.append(n); continue
    if md5(a) != md5(b):
        drift.append(n)
if absent:
    print(f"  --   源工作区已无 {len(absent)} 份快照（历史区可整体不存在，不算病）: {absent}")
if drift:
    print(f"  WARN 分叉 {len(drift)} 份（以技能内 canonical 为准，源工作区只是历史快照）: {drift}")
else:
    print(f"  OK   4 份与历史快照逐字节一致（未分叉）")

print(f"\nRESULT={'RED ' + str(len(red)) if red else 'OK'}")
for x in red:
    print("  RED:", x)
sys.exit(1 if red else 0)
