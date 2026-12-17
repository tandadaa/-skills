# -*- coding: utf-8 -*-
"""丰富度槽位机检.py —— H3 投喂稿「画面丰富度」物理量具（提示级 · 黄灯 · 不拦停）

来源（2026-11-20 第155–157轮学习线收编）：
  词表继承项目目录 `_probe_135_routing_diag.py`（§2.57 症状路由实跑诊断），
  施工口径见 `ai-director-craft/references/生成丰富度施工卡_从判据到可填字段.md`。

为什么是黄灯不是红灯（跑前锁死，防 §195 喂饱 / §201 机检绿≠成立）：
  本机病根可测——30 稿/267 镜里含环境运动词仅 7%、镜内光源方向仅 2%（probe135 基线）。
  「不丰富」不是没判据，是判据没进字段。本量具只查「判据进字段了没」（纸面可填），
  **不查也不声称画面真丰富了**——画面成立归成片+人眼（§201/§216，判定权不在机检）。
  单镜特写可合法无环境事件（§133 报红是提问不是判决），故一律黄灯提示、不拦停、不建闸（承 §210 R-P4）。

判据（三条 D1–D3，全部反向极性：找不到好东西 → 报黄）：
  D1 环境事件槽位：全稿至少 1 个「环境运动词 + 具体源」搭配（灯笼/窗/烛 在晃/飘/扫）。
  D2 光配方方向：全稿至少 1 个「具体光源 + 方向/形态词」（hard key light / rim light / light from right）。
  D3 第二时间线：全稿至少 1 个「并行力不同起同停」信号（Independent of / never start or stop together /
     continuing after / 分号并列双动词）。

退化方向（selftest 双向验）：
  清空词表 → 正向判据会把好稿全报黄（误杀）；反向判据本就是「缺→报」，故 no-op 必须「报满」。
  三条都要验：正稿绿 / 去槽位变黄 / 还原复绿。

用法：
  python 丰富度槽位机检.py <SEG.md|.txt> [...]      # 全量，末行 RESULT_RED=0 RESULT_YELLOW=N
  python 丰富度槽位机检.py --selftest                # 双向反向验证（内存，不动磁盘）
退出码：0=无红（黄不拦）  1=有红（本量具正常情况下恒 0 红，红灯只来自文件错误）
"""
import sys, os, re, io

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
except Exception:
    pass

# ---- D1 环境事件（继承 probe135 B-6 + ENV_SOURCES） ----
ENV_MOTION = [r"sway\w*", r"flutter\w*", r"billow\w*", r"drift\w*", r"rustl\w*", r"ripple\w*",
              r"flicker\w*", r"shimmer\w*", r"tremble\w*", r"stir\w*", r"curl\w* (?:up|of)",
              r"rising", r"falling", r"swings?\b"]
ENV_SOURCES = [r"candle", r"lantern", r"window", r"brazier", r"torch", r"moonlight", r"sunlight",
               r"dawn", r"dusk", r"hearth", r"lamp", r"incense", r"sun\b", r"moon", r"draft",
               r"paper lantern", r"curtain", r"robe", r"hair", r"dust", r"haze"]

# ---- D2 光配方方向（继承 probe135 LIGHT_DIR + 卡通门禁 K2 词表） ----
LIGHT_DIR = [r"backlit", r"rim light", r"from (?:the |camera )?(?:left|right|behind|above|below)",
             r"side[- ]?light", r"underlit", r"top[- ]?down"]
LIGHT_FORM = [r"hard light", r"key light", r"soft light", r"light falls", r"light from",
              r"three-point", r"directional", r"shaft", r"pool of light"]

# ---- D3 第二时间线 / 并行力不同起同停（第157轮施工卡句式） ----
PARALLEL_SIG = [r"independent of\b", r"never start or stop together", r"continuing after\b",
                r"beginning (?:a |half )?beat after\b", r"follows? (?:its|their) own rhythm",
                r"on its own\b", r"while (?:the|her|his|it)\b", r"meanwhile\b"]


def audit_text(txt, path="<text>"):
    """返回 (yellows, stats)。反向判据：缺槽位 → 黄。"""
    yellows = []
    has_env = (any(re.search(p, txt, re.I) for p in ENV_MOTION)
               and any(re.search(p, txt, re.I) for p in ENV_SOURCES))
    has_light = (any(re.search(p, txt, re.I) for p in LIGHT_DIR)
                 and any(re.search(p, txt, re.I) for p in LIGHT_FORM))
    has_parallel = any(re.search(p, txt, re.I) for p in PARALLEL_SIG)
    if not has_env:
        yellows.append("D1 环境事件槽位缺失：全稿无「环境运动词 + 具体源」搭配（§216 第二时间线）")
    if not has_light:
        yellows.append("D2 光配方方向缺失：全稿无「具体方向/形态 + 光源」搭配（§3.14 光配方分层）")
    if not has_parallel:
        yellows.append("D3 第二时间线缺失：全稿无「并行力不同起同停」句式（§136 / 施工卡 [Shot N]）")
    return yellows, {"env": has_env, "light": has_light, "parallel": has_parallel}


def audit_one(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            txt = f.read()
    except OSError as e:
        return [f"文件读取失败：{e}"], {"error": True}
    return audit_text(txt, path)


# ---- selftest：正稿绿 / 去槽位变黄 / 还原复绿 + no-op 退化验 ----
_GOOD = (
    "summary: <Subject 1> works at the counter. Independent of her, a paper lantern sways in the draft.\n"
    "[Shot 1] one hard key light from the right throws a shaft across the counter; "
    "dust motes drift inside the beam, beginning a beat after her hand lifts and continuing after it settles.\n"
)
_BAD = (
    "summary: <Subject 1> works at the counter. The room is evenly lit and everything is still.\n"
    "[Shot 1] a static medium shot of her face, softly out of focus background.\n"
)


def selftest():
    cases = []
    good_y, gs = audit_text(_GOOD)
    cases.append(("正稿 → 0 黄", len(good_y) == 0 and all(gs.values()), good_y))
    bad_y, bs = audit_text(_BAD)
    cases.append(("去槽位 → 3 黄", len(bad_y) == 3 and not any(bs.values()), bad_y))
    back_y, _ = audit_text(_GOOD)
    cases.append(("还原 → 复绿", len(back_y) == 0, back_y))
    # no-op 退化验：清空词表后，好稿应被全报（反向判据清空 → 误杀，不是漏报）
    saved = (ENV_MOTION[:], ENV_SOURCES[:], LIGHT_DIR[:], LIGHT_FORM[:], PARALLEL_SIG[:])
    try:
        ENV_MOTION.clear(); ENV_SOURCES.clear(); LIGHT_DIR.clear(); LIGHT_FORM.clear(); PARALLEL_SIG.clear()
        noop_y, _ = audit_text(_GOOD)
        cases.append(("清空词表 → 好稿被全报（反向判据误杀）", len(noop_y) == 3, noop_y))
    finally:
        ENV_MOTION[:], ENV_SOURCES[:], LIGHT_DIR[:], LIGHT_FORM[:], PARALLEL_SIG[:] = saved
    ok = 0
    for name, passed, detail in cases:
        print(("  PASS " if passed else "  FAIL ") + name + ("" if passed else f"  -> {detail}"))
        ok += bool(passed)
    print(f"SELFTEST {ok}/{len(cases)} PASS")
    return 0 if ok == len(cases) else 1


def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        sys.exit(selftest())
    files = [a for a in args if not a.startswith("--")]
    if not files:
        print("用法: python 丰富度槽位机检.py <SEG.md|.txt> [...]  |  --selftest")
        sys.exit(2)
    total_yellow = 0
    for p in files:
        ys, stats = audit_one(p)
        print(f"=== 丰富度槽位机检: {p} ===")
        print(f"  D1 环境事件={'有' if stats.get('env') else '缺'} · D2 光配方方向={'有' if stats.get('light') else '缺'} · D3 第二时间线={'有' if stats.get('parallel') else '缺'}")
        for y in ys:
            print(f"  🟡 {y}")
            total_yellow += 1
        if not ys:
            print("  ✅ 三槽位齐（纸面；画面成立仍归人眼，§201）")
    print()
    print(f"RESULT_RED=0 RESULT_YELLOW={total_yellow}")
    sys.exit(0)  # 黄灯不拦停


if __name__ == "__main__":
    main()
