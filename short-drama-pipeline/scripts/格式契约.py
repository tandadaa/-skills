# -*- coding: utf-8 -*-
"""
格式契约.py — 检查器 ⇄ 输入的格式契约（唯一权威，2026-11-07）

为什么要有这个文件
------------------
第五轮体检拿《墨未干》EP01 真稿跑全流程，四个真断同一个病根：
    检查器只认一种格式，却被挂到另一种格式上，认不出时不报 SKIP 而报红。
假红淹掉真红 —— stage 1 / 3 / 3' 三个硬闸门在真实稿子上全部卡死，
而真正的红灯（SEG08 `extreme close-up of her left hand`，库里铁律禁止的手部大特写）
反而没人看。逐个补解析器只是治标（补到第四个还会漏第五个），
治本是让每个检查器**声明自己吃什么**，路由层按声明裁决。

只做三件事
----------
    detect(path)              输入是什么格式（带证据，可人工复核）
    verdict(checker, path)    这个检查器吃不吃 → RUN / SKIP
    explain(kind)             人话

纪律（四条，别改）
------------------
1. 只判「吃不吃得进」，不判「内容好不好」。内容判断永远留在检查器里。
2. SKIP 必须带理由与证据打印，绝不静默（静默 = 悄悄放松门禁）。
3. 未声明的检查器默认 RUN；格式置信度低时也 RUN。
   路由层宁可多跑一个门，不许因为本表漏写就少跑一个。
4. 「整阶段全 SKIP」在 runner 侧不算 PASS（防假绿），见 drama_runner.run_stage。

用法
----
    python 格式契约.py <文件>                 # 打印该文件的格式判定与证据
    python 格式契约.py <文件> --checkers       # 打印各检查器对本文件的裁决
    python 格式契约.py --list                 # 列出全部契约声明
    python 格式契约.py --self-test            # 自检（不依赖任何外部稿件）
"""
import os
import re
import sys

# ---------------------------------------------------------------- 格式清单

KINDS = {
    "video": "成片视频",
    "h3_seg": "单段 H3 六段式（SEGxx.md）",
    "h3_rollup": "多段合排 H3 稿（≥2 个六段式单元）",
    "h3_units": "sd-qc 投喂单元稿（【画幅风格】+【时间轴分镜】容器）",
    "shotlist_cn": "中文分镜脚本（[镜头N] / 【镜N】 / ### SEGxx-xx）",
    "script_shotlist": "分镜剧本（### S01 · 00:00–00:10 段式 + `# 语者:`）",
    "script_factory": "factory 单集剧本（[场景]：/ [人物]：/ △镜头行）",
    "outline": "分集大纲（### EP01 — 标题 + 【钩子】）",
    "json_storyboard": "JSON 分镜表 / 状态台账",
    "json_staging": "novel-staging 三件骨架（script/outline/art/staging.json）",
    "unknown": "认不出（内容既不像稿也不像表）",
    "missing": "文件不存在",
    "empty": "空文件",
}

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".flv", ".ts"}

# 检测用的正则（全部锚行首；正文里的引用不算，见 镜头机检 的 [Shot N] 教训）
RE_H3_UNIT = re.compile(r"detailed_description\s*[:：]", re.I)
RE_SHOT_EN = re.compile(r"^[ \t]*\[[ \t]*Shot[ \t]*\d+[ \t]*\]", re.M)
RE_SHOT_CN = re.compile(r"^[ \t]*[\[【][ \t]*镜(?:头)?[ \t]*\d+", re.M)
RE_SEG_CN = re.compile(r"^[ \t]*#{2,4}[ \t]*SEG[ \t]*\d+", re.M | re.I)
RE_S_HEAD = re.compile(r"^[ \t]*#{2,4}[ \t]*S[ \t]*\d+[ \t]*[·・\-—.]", re.M)
# factory 体例的指纹是「[场景]：值」这种带冒号的成对行；
# 光有【场景】不算（实测《沈家别墅》用它当分节标题，误判成 factory 会把剧本门禁装到分镜稿上）
RE_FACTORY_SCENE = re.compile(r"^[ \t]*[\[【][ \t]*场景[ \t]*[\]】][ \t]*[:：]", re.M)
RE_FACTORY_CAST = re.compile(r"^[ \t]*[\[【][ \t]*人物[ \t]*[\]】][ \t]*[:：]", re.M)
RE_EP_HEAD = re.compile(r"^[ \t]*#{1,4}[ \t]*EP[ \t]*\d+", re.M | re.I)
RE_HOOK = re.compile(r"【[ \t]*钩子[ \t]*】")
RE_SPEAKER = re.compile(r"^[ \t]*`?#[ \t]*语者", re.M)


def _read(path, limit=800000):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read(limit)
    except Exception:
        return ""


def _fmt(kind, conf, ev):
    return {"kind": kind, "conf": round(conf, 2), "ev": ev}


def detect(path):
    """判定输入格式。返回 {kind, conf, ev}；conf<0.6 时调用方不得据此跳过。"""
    p = str(path or "")
    if not p:
        return _fmt("missing", 0.0, "空路径")
    ext = os.path.splitext(p)[1].lower()
    if ext in VIDEO_EXT:
        return _fmt("video", 1.0, "扩展名 %s" % ext)
    if not os.path.isfile(p):
        return _fmt("missing", 0.0, "文件不存在：%s" % p)

    raw = _read(p)
    if not raw.strip():
        return _fmt("empty", 0.95, "文件无内容")

    # --- JSON：先按扩展名锁死，再看结构键（沿用 一键体检 的判据，防「以 { 开头的 md」误判）
    if ext == ".json" or (raw.lstrip().startswith(("{", "[")) and
                          re.search(r'"(?:segments|shots|units|tier|status|状态准入|episodes|characters|scenes|art)"\s*:', raw)):
        base = os.path.basename(p).lower()
        staging_names = ("script.json", "outline.json", "art.json", "staging.json")
        if base in staging_names:
            return _fmt("json_staging", 0.95, "文件名 %s 属站位三件骨架" % base)
        if re.search(r'"(?:episodes|characters|scenes)"\s*:', raw) and not re.search(r'"(?:segments|units)"\s*:', raw):
            return _fmt("json_staging", 0.7, "JSON 含 episodes/characters/scenes 结构键")
        return _fmt("json_storyboard", 0.9, "JSON 且含 segments/shots/units/tier/status 等表结构键")

    # --- sd-qc 投喂单元容器：闸门2 六道闸门是按这套中文标记写的，不是 H3 六段式
    if re.search(r"^[ \t]*#{1,3}[ \t]*【?[ \t]*投喂单元", raw, re.M) or \
            ("【画幅风格】" in raw and "【时间轴分镜】" in raw):
        return _fmt("h3_units", 0.9, "含【投喂单元】/【画幅风格】+【时间轴分镜】容器标记")

    # --- H3 六段式：按 detailed_description 出现次数分段（合排稿 vs 单段）
    n_unit = len(RE_H3_UNIT.findall(raw))
    if n_unit == 1:
        marker = "（正文有 [Shot N]）" if RE_SHOT_EN.search(raw) else ""
        return _fmt("h3_seg", 0.95, "检出 1 个 detailed_description 单元%s" % marker)
    if n_unit >= 2:
        return _fmt("h3_rollup", 0.95, "检出 %d 个 detailed_description 单元（合排稿）" % n_unit)

    # --- 中文分镜脚本：镜标记 / SEG 段头任一成立（镜头机检 的 format A/B/C）
    if RE_SHOT_CN.search(raw):
        return _fmt("shotlist_cn", 0.85, "行首 [镜头N] / 【镜N】")
    if RE_SEG_CN.search(raw):
        return _fmt("shotlist_cn", 0.85, "行首 ### SEGxx 段头")

    # --- 分镜剧本：### Sxx · 时间码（且带 `# 语者:` 行，这是它的体例指纹）
    if RE_S_HEAD.search(raw) and RE_SPEAKER.search(raw):
        return _fmt("script_shotlist", 0.9, "行首 ### Sxx · … + `# 语者:` 行")
    if RE_S_HEAD.search(raw):
        return _fmt("script_shotlist", 0.7, "行首 ### Sxx · …（无 `# 语者:` 行，置信度降级）")

    # --- factory 单集剧本：[场景]：/ [人物]： 行是它的体例指纹
    if RE_FACTORY_SCENE.search(raw) or RE_FACTORY_CAST.search(raw):
        return _fmt("script_factory", 0.9, "行首 [场景]/[人物] 行")

    # --- 分集大纲：必须同时有 ### EPnn 标题 + 【钩子】标记
    if RE_EP_HEAD.search(raw) and RE_HOOK.search(raw):
        return _fmt("outline", 0.9, "### EPnn 标题 + 【钩子】标记")
    if RE_EP_HEAD.search(raw):
        return _fmt("outline", 0.6, "### EPnn 标题（无【钩子】，置信度降级）")

    return _fmt("unknown", 0.3, "以上体例指纹全不命中（按纪律 3 不据此跳过任何检查器）")


# ---------------------------------------------------------------- 契约表
# 键 = 检查器文件名（basename）。accepts = 能吃的格式。why = 越界时会打印的理由。
# 只登记 runner 真调 + 回归集要跑的脚本；其余未登记的按纪律 3 默认放行。

CONTRACTS = {
    # ---------- 剧本线 ----------
    "validate_episode.py": {
        "accepts": ["script_factory"],
        "why": "E1~E26 判的是 factory 单集剧本体例（[场景]/[人物]/△镜头行/断章卡点）。"
               "分镜剧本是另一套体例，硬扫会固定报「E1 正文体量 0」+「E6 缺断章卡点」两条结构性假红 —— "
               "那不是稿子的错，是门禁装错了位置。分镜剧本请走 script_check.py + 镜头机检.py。",
    },
    "script_check.py": {
        "accepts": ["script_factory", "script_shotlist", "outline"],
        "why": "吃剧本正文。内部按有无分集大纲块自行分流：大纲走钩子机检，单集跳过（不静默）。"
               "实测 factory 样例 0 红 22 黄、墨未干分镜剧本 0 红 45 黄，两种体例都成立。",
    },
    "剧本转站位骨架.py": {
        "accepts": ["script_factory", "script_shotlist"],
        "why": "两种剧本体例都能抽场景/人物（2026-11-07 补 ### Sxx 回退解析 + 语者行解析）。",
    },
    "分镜可拍机检.py": {
        "accepts": ["script_shotlist"],
        "why": "D1~D8 判的是「分镜剧本层」的可拍摄性 —— 这句话能不能拍："
               "心理动词族 / 纯听觉族 / 因果连接词 / 非具象时空 / 一镜多动作 / "
               "景别自相矛盾 / 竖屏硬约束缺失 / coverage 不足。"
               "只吃 script_shotlist（### Sxx 段头 + # 语者: 行）；"
               "factory 单集剧本允许文学叙述，H3 投喂稿判的是格式与镜头骨架，"
               "两者都不该被这条门禁扫。",
    },
    "脚本行级机检.py": {
        "accepts": ["script_factory"],
        "why": "X1~X6 判的是「单集剧本层」的写法契约 —— "
               "X1 场景标三要素（内/外景+地点+时间）/ "
               "X2 上帝视角（关系型前情引用但正文无锚点）/ "
               "X3 括号提示只剩情绪词（工业规范：括号承载交付方式）/ "
               "X4 单人长独白（≥4句且≥60字）/ "
               "X5 场景数超档位预算（落地性经济账）/ "
               "X6 角色首次开口前无建立性动作（观众认知起点）。"
               "只吃 script_factory（[场景]：内景·地点·夜 + 角色（…）：台词 + △ 动作行）；"
               "体例不匹配时明确跳过并退 2，绝不硬判。"
               "⚠ 与「分镜可拍机检.py」不是同一件事：那把判中文分镜剧本层的不可拍描述，"
               "这把判单集剧本层的写法契约（认知起点/落地性/格式）。",
    },
    "钩子机检.py": {
        "accepts": ["outline"],
        "why": "钩子机检吃的是分集大纲（### EPnn + 【钩子】L4 …），不是单集剧本。"
               "拿单集剧本喂它会固定报「H1 解析不到任何集」——script_check.py 已内置分流，"
               "本检查器只应显式喂大纲。",
    },
    # ---------- H3 线 ----------
    "check_h3.py": {
        "accepts": ["h3_seg"],
        "why": "六段式格式校验只认单段 SEG。合排稿会固定报一批「字段缺失/顺序错」假红"
               "（《凤骨》EP01 实测 12 红里 11 红来自这里）。合排稿请逐段拆开跑。",
    },
    "skeleton_guard.py": {
        "accepts": ["h3_seg"],
        "why": "R1~R16 判的是 H3 六段式镜头骨架（shot 标记 + 时长预算 + 冲突节点）。",
    },
    "喂稿可拍性预检.py": {
        "accepts": ["h3_seg"],
        "why": "P1~P5 判的是英文 H3 喂稿的「拍得出来吗」（总述段实体清单 / 单镜动作数 / "
               "过程动词 / 材质冲突 / 可读小字）—— 它要读 detailed_description + [Shot N] 切镜，"
               "没有这两个就等于没输入。合排稿逐段跑。"
               "⚠ 与「分镜可拍机检.py」不是同一件事：那把判**中文分镜剧本层**的不可拍描述"
               "（心理/听觉/因果/时空/竖屏/coverage），这把判**英文 H3 喂稿**的物理可拍性。",
    },
    "h3_lint.py": {
        "accepts": ["h3_seg"],
        "why": "H29-H33 防崩子项扫 H3 正文。",
    },
    "gate_check.py": {
        "accepts": ["h3_units", "h3_seg", "h3_rollup"],
        "why": "两种投喂体例都吃：sd-qc 的中文投喂单元容器，和 H3 六段式（2026-11-07 补适配）。"
               "H3 下六道闸门全部映射：0 六字段齐全+顺序+<d>配对+[Shot N]连续 / 1 镜数档位（认「节奏豁免」申报）"
               " / 2 台词字数对段长（两级：超最快档 warn、超物理极限 fail） / 3 换判非 <d> 区禁中文"
               " / 4 动作区跨段引用 / 5 <Picture N> ≤9 / 6A Subject、Picture 编号连续且无野引用"
               " / 6B Picture 有定义 + retention 覆盖全部 Subject。两种都不像才 exit 2。",
    },
    "h3_content_check.py": {
        "accepts": ["h3_seg"],
        "why": "五合一，首件就是 check_h3.py —— 合排稿必假红，连带另外四件一起淹掉。",
    },
    "叙事审查.py": {
        "accepts": ["h3_seg", "h3_rollup"],
        "why": "读全篇因果/台词意图/casting，合排稿同样成立。",
    },
    "镜头机检.py": {
        "accepts": ["h3_seg", "h3_rollup", "shotlist_cn"],
        "why": "2026-11-07 补齐格式 D（英文 [Shot N] + 英文景别/运镜表），"
               "现在中英分镜与 H3 稿都能解析；唯独认不出「既无镜标记又无 detailed_description」的散文稿。",
    },
    "ref2va_slot_check.py": {
        "accepts": ["h3_seg"],
        "why": "槽位一致性从 H3 稿的 subject_definitions 抠角色/道具。",
    },
    "asset_manifest_check.py": {
        "accepts": ["h3_seg"],
        "why": "从 H3 稿生成或核对 assets/ref2va/index.json。",
    },
    "continuity_check.py": {
        "accepts": ["h3_seg", "h3_rollup"],
        "why": "相邻段承接 / 四锚比对，合排稿天然适用。",
    },
    "一键体检.py": {
        "accepts": ["h3_seg", "h3_rollup", "json_storyboard"],
        "why": "自带细粒度分流（JSON 只跑抽卡档位+状态准入两件；合排稿跳过 check_h3），"
               "所以契约层放行。文字层十件套是针对投喂稿写的，中文分镜脚本喂进去会整片假红。",
    },
    # ---------- 视频线 ----------
    "verify_render.py": {"accepts": ["video"], "why": "渲后验片，输入必须是成片。"},
    "生成后体检.py": {"accepts": ["video"], "why": "抽帧 / 音轨 / 静音段体检，输入必须是成片。"},
    "文字稳定性.py": {"accepts": ["video"], "why": "逐帧比画面字是否蠕动，输入必须是成片。"},
    "episode_qc.py": {"accepts": ["video"], "why": "整片总检（段数×时长/音轨/画幅/响度），输入必须是成片。"},
    "发布前核查.py": {"accepts": ["video"], "why": "时长 / 画幅 / 首尾静止，输入必须是成片。"},
    # ---------- 站位 ----------
    "novel-staging.mjs": {
        "accepts": ["json_staging"],
        "why": "checkup 吃 staging.json + script.json 三件骨架。",
    },
}


def checker_key(name):
    """从命令模板或路径里取检查器 basename（兼容 Windows 反斜杠与裸文件名）。"""
    s = str(name or "").replace("\\", "/")
    m = re.search(r"/scripts/([^\"'\s]+)", s)
    if m:
        s = m.group(1)
    return os.path.basename(s)


def verdict(checker, path):
    """裁决：这个检查器吃不吃这个输入。返回 {action, fmt, why, checker}。"""
    key = checker_key(checker)
    fmt = detect(path)
    c = CONTRACTS.get(key)

    if c is None:
        return {"action": "RUN", "checker": key, "fmt": fmt,
                "why": "未声明契约 → 默认放行（纪律 3：宁可多跑一个门）"}
    if fmt["kind"] in ("missing", "empty"):
        return {"action": "RUN", "checker": key, "fmt": fmt,
                "why": "输入缺失/为空，交给检查器自己报，不在路由层吞掉"}
    if fmt["kind"] == "unknown" or fmt["conf"] < 0.6:
        return {"action": "RUN", "checker": key, "fmt": fmt,
                "why": "格式置信度低（%s %.2f）→ 不据此跳过" % (fmt["kind"], fmt["conf"])}
    if fmt["kind"] in c["accepts"]:
        return {"action": "RUN", "checker": key, "fmt": fmt, "why": "格式匹配"}
    return {"action": "SKIP", "checker": key, "fmt": fmt, "why": c["why"]}


def explain(kind):
    return KINDS.get(kind, kind)


# ---------------------------------------------------------------- CLI

def _selftest():
    fail = []
    cases = [
        ("video", {"__ext": ".mp4"}, "video"),
        ("h3_seg", {"detailed_description:": 1}, "h3_seg"),
        ("h3_rollup", {"detailed_description:": 3}, "h3_rollup"),
        ("shotlist_cn", {"[镜头1] 中景\n": 1}, "shotlist_cn"),
        ("shotlist_cn", {"【镜1】近景\n": 1}, "shotlist_cn"),
        ("script_shotlist", {"### S01 · 00:00–00:10\n`# 语者:` S1 甲\n": 1}, "script_shotlist"),
        ("script_factory", {"[场景]：内景·房·夜\n[人物]：甲\n": 1}, "script_factory"),
        ("outline", {"### EP01 — 标题\n【钩子】L4 认知颠覆\n": 1}, "outline"),
    ]
    import tempfile
    tmp = tempfile.mkdtemp(prefix="fmt_")
    for want, content, _ in cases:
        if "__ext" in content:
            p = os.path.join(tmp, "x" + content["__ext"])
            open(p, "wb").close()
        else:
            p = os.path.join(tmp, "x.md")
            with open(p, "w", encoding="utf-8") as f:
                for k, n in content.items():
                    f.write(k * n)
        got = detect(p)["kind"]
        if got != want:
            fail.append("detect %-16s 期望 %-16s 实得 %s" % (p, want, got))

    # 契约裁决
    p_h3 = os.path.join(tmp, "seg.md")
    with open(p_h3, "w", encoding="utf-8") as f:
        f.write("detailed_description: [Shot 1] wide shot\n")
    v = verdict("check_h3.py", p_h3)
    if v["action"] != "RUN":
        fail.append("check_h3 对 h3_seg 应 RUN，实得 %s" % v["action"])
    p_sl = os.path.join(tmp, "shotlist.md")
    with open(p_sl, "w", encoding="utf-8") as f:
        f.write("### S01 · 00:00–00:10\n`# 语者:` S1 甲\n")
    v = verdict("validate_episode.py", p_sl)
    if v["action"] != "SKIP":
        fail.append("validate_episode 对 script_shotlist 应 SKIP，实得 %s" % v["action"])
    v = verdict("script_check.py", p_sl)
    if v["action"] != "RUN":
        fail.append("script_check 对 script_shotlist 应 RUN，实得 %s" % v["action"])
    v = verdict("不存在的检查器.py", p_sl)
    if v["action"] != "RUN":
        fail.append("未声明检查器应默认 RUN，实得 %s" % v["action"])
    v = verdict("validate_episode.py", os.path.join(tmp, "nope.md"))
    if v["action"] != "RUN":
        fail.append("输入缺失时应交给检查器报，实得 %s" % v["action"])

    if fail:
        print("格式契约 self-test: FAIL")
        for x in fail:
            print("  ✗", x)
        return 1
    print("格式契约 self-test: 9/9 PASS（detect 8 类 + 契约裁决 5 例）")
    return 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "--self-test":
        return _selftest()
    if argv[0] == "--list":
        print("%-28s %-46s %s" % ("检查器", "能吃的格式", "越界理由（首句）"))
        print("-" * 120)
        for k in sorted(CONTRACTS):
            c = CONTRACTS[k]
            why = c["why"].split("。")[0][:56]
            print("%-28s %-46s %s" % (k, "、".join(c["accepts"]), why))
        print("\n未登记的检查器一律默认放行（纪律 3）。")
        return 0

    path = argv[0]
    fmt = detect(path)
    print("文件：%s" % path)
    print("格式：%s（%s）  置信度 %.2f" % (fmt["kind"], explain(fmt["kind"]), fmt["conf"]))
    print("证据：%s" % fmt["ev"])
    if "--checkers" in argv:
        print("\n%-28s %-6s %s" % ("检查器", "裁决", "理由"))
        print("-" * 110)
        for k in sorted(CONTRACTS):
            v = verdict(k, path)
            print("%-28s %-6s %s" % (k, v["action"], v["why"][:70]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
