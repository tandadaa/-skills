#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""剧本转站位骨架.py — factory 剧本 md → novel-staging 三件骨架（script/outline/art）

## 为什么需要它

novel-staging（开场站位）的输入链断点修复（2026-11-07 盘点短板 A1）：
novel-staging 的 seed/validate 吃 novel-script 的 script.json + novel-art 的
art.json + novel-outline 的 outline.json，但这三个技能已关包——每次排站位都
要**手工**备三份 JSON（SKILL.md §输入要求注明"无输入时手工准备"）。

factory（唯一剧本权威）产出的是单集剧本 **markdown**（`[场景]：内景·地点·时段`
+ `[人物]：名（定位）`），不是 JSON。本脚本把 md 确定性解析成三件骨架，
输入链从 factory 直通 novel-staging，不再手工。

## 解析规则（对应 factory v4.9.1 examples/ep01-longwang-demo.md 实格式）

- 集：`第【N】集：...` 头；同文件多集按头切分，头之后的场景归该集。
- 场景：`[场景]：内景·地点·时段` → 按 `·` 切；地点=第2段，时段=末段
  （仅当属于 {夜,深夜,凌晨,清晨,早晨,日,白天,正午,午间,黄昏,傍晚,下午,上午}）。
- 人物：`[人物]：林辰（隐忍龙王）、陈峰（...）` → 拆顿号/逗号，取 `（` 前为名。
- sceneId = 地点名原文（novel-staging 用它做 opaque key，与 art.json id 对齐）。
- 人物 id：C01… 按**全输入首次出现顺序**分配（同名同 id）；outline 记 id→名。

## 产出（默认写到 <剧本所在目录>/staging/，--outdir 覆盖）

    script.json   {source, lang, episodes:[{ep, scenes:[{sceneId, characters, lighting}]}]}
    outline.json  {characters:[{id, name}]}
    art.json      {scenes:[{id, name}]}   ← 骨架：只有地点，锚点/提示词由
                    认图阶段（read-pass.md）补——图里看不到的不写

## 用法

    python 剧本转站位骨架.py 第01集.md 第02集.md ...     # 多文件
    python 剧本转站位骨架.py 剧本目录/                    # 目录（扫 *.md）
    python 剧本转站位骨架.py 剧本.md --eps 1-3           # 只要 1~3 集
    python 剧本转站位骨架.py 剧本.md --verify            # 生成后用 node seed 冒烟

纪律：**只报不判**——解析成功与否如实计数；退出码恒 0（错误走 RESULT_RED 文本），
供 drama_runner parse_result 消费，不破坏门禁。
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys

RESULT_RED = 0
RESULT_YELLOW = 0

TIME_WORDS = {"夜", "深夜", "凌晨", "清晨", "早晨", "日", "白天", "正午",
              "午间", "黄昏", "傍晚", "下午", "上午"}

RE_EP = re.compile(r"第\s*【\s*(\d+)\s*】\s*集")
RE_SCENE = re.compile(r"^\s*[\[【]\s*场景\s*[\]】]\s*[:：]\s*(.+)$", re.M)
RE_CAST = re.compile(r"^\s*[\[【]\s*人物\s*[\]】]\s*[:：]\s*(.+)$", re.M)
# ---- 无 [场景]：行时的两个回退分支（2026-11-07 补）----
# 真实项目几乎不写 factory 的 `[场景]：内景·地点·时段`：
#   ① 分镜剧本把场景写在头部 meta `**场景**：1 场·造办处验物房（≤2 场）`，
#      正文按 `### S01 · 00:00–00:10 · 【第 1 挡 …】` 分段；
#   ② H3 投喂稿按 `[Shot N]` 分段，场景只有在 subject_definitions 的 <Subject N> 里。
# 旧版只认 ① 的正规写法 → 实测《墨未干》真实分镜剧本解析 0 场景、直接红，
# 等于这一步只对 factory 自产格式成立（A1 接线等于半断）。
RE_SEG_HEAD = re.compile(r"^\s*#{2,4}\s*(S\d+|SEG\d+)\s*[·:：].*$", re.M)
RE_META_SCENE = re.compile(r"\*\*\s*场景\s*\*\*\s*[:：]\s*(.+)$", re.M)
RE_SPEAKER = re.compile(r"^\s*`?#\s*语者\s*[:：]\s*`?\s*(.+?)\s*`?\s*$", re.M)


def red(msg):
    global RESULT_RED
    RESULT_RED += 1
    print("  [红] %s" % msg)


def yellow(msg):
    global RESULT_YELLOW
    RESULT_YELLOW += 1
    print("  [黄] %s" % msg)


def parse_scene_value(raw):
    """'内景·顶级私人会所·夜' → (location, lighting)。地点取第2段；时段只认词表。"""
    parts = [p.strip() for p in raw.strip().strip("。").split("·") if p.strip()]
    if not parts:
        return None, None
    if len(parts) == 1:
        return parts[0], None
    lighting = parts[-1] if parts[-1] in TIME_WORDS else None
    location = parts[1] if len(parts) >= 2 else parts[-1]
    return location, lighting


def parse_cast(raw):
    """'林辰（隐忍龙王）、陈峰（嚣张富二代）' → ['林辰', '陈峰']。"""
    names = []
    for chunk in re.split(r"[、，,;；]", raw.strip()):
        c = chunk.strip()
        if not c:
            continue
        name = re.split(r"[（(]", c)[0].strip()
        if name:
            names.append(name)
    return names


def _clean_meta_location(raw):
    """'1 场·造办处验物房（≤2 场）' → '造办处验物房'。"""
    s = raw.strip()
    s = re.split(r"[（(]", s)[0].strip()          # 去括号备注
    if "·" in s:
        parts = [p.strip() for p in s.split("·") if p.strip()]
        # 末段常用「夜/日」等时段词，不是地点
        if parts and parts[-1] in TIME_WORDS:
            parts = parts[:-1]
        if len(parts) >= 2:
            s = parts[-1]
        elif parts:
            s = parts[0]
    s = re.sub(r"^\d+\s*场\s*", "", s)              # 去「1 场」
    return s.strip() or None


def _cast_from_speakers(raw):
    """'`S1 沈砚 / S2 裴恕`' → ['沈砚', '裴恕']。

    反引号必须剥：分镜剧本常写成 `` `# 语者:` S1 沈砚 / S2 裴恕 ``，
    冒号后紧跟闭包反引号，不剥会解析出「` S1 沈砚」这种脏名字，
    人物表随人数翻倍（实测《墨未干》6 人实为 3 人，生成了 C01~C06 两条重复档）。
    """
    names = []
    for chunk in re.split(r"[/／、，,;；]", raw.strip()):
        c = chunk.replace("`", "").strip()
        c = re.sub(r"^\s*S\d+\s*", "", c)
        c = re.split(r"[（(]", c)[0].strip()
        if c and c not in names:
            names.append(c)
    return names


def _parse_by_segments(body, ep, source_name, warnings, names_in_order):
    """无 [场景]：行时的回退解析：按 `### Sxx` 段头切，地点取头部 **场景** meta。

    返回 scene 列表（结构同主分支）；完全解析不出时返回 []，由调用方报警。
    """
    meta = RE_META_SCENE.search(body)
    loc = _clean_meta_location(meta.group(1)) if meta else None

    heads = list(RE_SEG_HEAD.finditer(body))
    if not heads:
        # 没有段头：整集当一个场景（能拿到 meta 地点才有意义）
        if not loc:
            return []
        spk = RE_SPEAKER.search(body)
        cast = _cast_from_speakers(spk.group(1)) if spk else []
        for n in cast:
            if n not in names_in_order:
                names_in_order.append(n)
        warnings.append("%s 第%d集 无段头，整集按 1 个场景处理（地点：%s）"
                        % (source_name, ep, loc))
        return [{"ep": ep, "scene": 1, "sceneId": loc,
                 "characters": cast, "lighting": None}]

    if not loc:
        warnings.append("%s 第%d集 找到 %d 个段头但无 **场景**：meta，地点留空待人工补"
                        % (source_name, ep, len(heads)))
        loc = "待补场景"

    out = []
    for si, hm in enumerate(heads):
        end = heads[si + 1].start() if si + 1 < len(heads) else len(body)
        block = body[hm.end():end]
        spk = RE_SPEAKER.search(block)
        cast = _cast_from_speakers(spk.group(1)) if spk else []
        if not cast:
            c2 = RE_CAST.search(block)
            if c2:
                cast = parse_cast(c2.group(1))
        if not cast:
            warnings.append("%s 第%d集段%d（%s）无 # 语者：行，出场人物为空"
                            % (source_name, ep, si + 1, loc))
        for n in cast:
            if n not in names_in_order:
                names_in_order.append(n)
        out.append({"ep": ep, "scene": si + 1, "sceneId": loc,
                    "characters": cast, "lighting": None})
    return out


def parse_md(text, source_name):
    """一篇剧本 md → (episodes, names_in_order, warnings)。"""
    episodes = []
    names_in_order = []
    warnings = []

    # 按集头切分：无集头时整篇归 ep=1
    headers = list(RE_EP.finditer(text))
    if not headers:
        warnings.append("%s 无「第【N】集」头，整篇按第 1 集处理" % source_name)
        blocks = [(1, text)]
    else:
        blocks = []
        for i, m in enumerate(headers):
            end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
            blocks.append((int(m.group(1)), text[m.end():end]))

    for ep, body in blocks:
        # 场景块：每个 [场景] 头到下一个 [场景] 头为一块
        scene_heads = list(RE_SCENE.finditer(body))
        if not scene_heads:
            got = _parse_by_segments(body, ep, source_name, warnings, names_in_order)
            if got:
                episodes.extend(got)
                continue
            warnings.append("%s 第%d集 无 [场景]：行，也未找到 ### Sxx 段头 / **场景** meta，整集跳过"
                            % (source_name, ep))
            continue
        for si, sm in enumerate(scene_heads):
            end = scene_heads[si + 1].start() if si + 1 < len(scene_heads) else len(body)
            block = body[sm.end():end]
            loc, lighting = parse_scene_value(sm.group(1))
            if not loc:
                warnings.append("%s 第%d集场景%d 地点解析失败，跳过" % (source_name, ep, si + 1))
                continue
            cast = parse_cast(RE_CAST.search(block).group(1)) if RE_CAST.search(block) else []
            if not cast:
                warnings.append("%s 第%d集场景%d（%s）无 [人物]：行，出场人物为空" % (source_name, ep, si + 1, loc))
            for n in cast:
                if n not in names_in_order:
                    names_in_order.append(n)
            episodes.append({
                "ep": ep,
                "scene": si + 1,
                "sceneId": loc,
                "characters": cast,
                "lighting": lighting,
            })
    return episodes, names_in_order, warnings


def build_docs(all_eps, all_names, source_desc, eps_filter=None):
    """→ (script_doc, outline_doc, art_doc)。"""
    if eps_filter is not None:
        all_eps = [s for s in all_eps if s["ep"] in eps_filter]

    # 按集聚合场景（保持文件内顺序）；scene 序号按集内重排
    by_ep = {}
    for s in all_eps:
        by_ep.setdefault(s["ep"], []).append(s)
    episodes_json = []
    for ep in sorted(by_ep):
        scenes = []
        for i, s in enumerate(by_ep[ep]):
            sc = {"sceneId": s["sceneId"], "characters": list(s["characters"])}
            if s["lighting"]:
                sc["lighting"] = s["lighting"]
            scenes.append(sc)
        episodes_json.append({"ep": ep, "scenes": scenes})

    id_of = {n: "C%02d" % (i + 1) for i, n in enumerate(all_names)}
    script_doc = {"source": source_desc, "lang": "zh", "episodes": episodes_json}
    outline_doc = {"characters": [{"id": id_of[n], "name": n} for n in all_names]}

    # art 骨架：地点按首次出现顺序去重
    loc_order = []
    for s in all_eps:
        if s["sceneId"] not in loc_order:
            loc_order.append(s["sceneId"])
    art_doc = {"scenes": [{"id": loc, "name": loc} for loc in loc_order]}
    return script_doc, outline_doc, art_doc


def _selftest():
    """
    本脚本纪律是「只报不判」（rc 恒 0），故自检断言 **RESULT 文本与产物内容**。
    锁的是解析链，因为这链条一错，站位就排在错的地点上：
      A  单集剧本 → 集/场/人物/时段解析正确（sceneId=地点、lighting=时段词）
      B  art.json 只出地点（骨架，不编锚点）
      C  无 [场景] 行 → 红 ≥1（零场景不许当成功）
      D  输入不存在 → 红 ≥1
      E  --eps 过滤生效（多集文件只取指定集）
      F  骨架已存在且无 --force → 不重写（认图后手工成果不被清掉）
    """
    import hashlib
    import subprocess
    import tempfile

    ok = fail = 0

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  " + name)
        else:
            fail += 1
            print("  FAIL  " + name + ("   ← " + detail if detail else ""))

    def run(args):
        p = subprocess.run([sys.executable, os.path.abspath(__file__)] + args,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=180)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def reds(out):
        m = re.search(r"RESULT_RED=(\d+)", out)
        return int(m.group(1)) if m else None

    def load(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)

    td = tempfile.mkdtemp(prefix="staging_")
    one = os.path.join(td, "第01集.md")
    with open(one, "w", encoding="utf-8") as f:
        f.write("第【1】集：冷宫\n\n"
                "[场景]：内景·冷宫偏殿·夜\n[人物]：沈知微（主角）、陈砚（太监）\n\n"
                "沈知微：姐姐莫怕。\n\n"
                "[场景]：外景·宫道·黄昏\n[人物]：沈知微（主角）\n")
    out_dir = os.path.join(td, "out")

    rc, out = run([one, "--outdir", out_dir])
    sc = load(os.path.join(out_dir, "script.json"))
    ol = load(os.path.join(out_dir, "outline.json"))
    art = load(os.path.join(out_dir, "art.json"))
    eps = sc.get("episodes", [])
    scenes = eps[0]["scenes"] if eps else []
    case("A 单集剧本 → 1 集 2 场 + 时段词",
         rc == 0 and reds(out) == 0 and len(eps) == 1 and len(scenes) == 2
         and scenes[0]["sceneId"] == "冷宫偏殿" and scenes[0]["lighting"] == "夜"
         and scenes[1]["sceneId"] == "宫道" and scenes[1]["lighting"] == "黄昏",
         "集=%d 场=%d %s" % (len(eps), len(scenes), scenes))
    case("A2 人物 id 按首次出现顺序 C01/C02",
         [c["id"] for c in ol.get("characters", [])] == ["C01", "C02"]
         and [c["name"] for c in ol["characters"]] == ["沈知微", "陈砚"],
         str(ol.get("characters")))
    case("B art.json 只出地点（2 个）", len(art.get("scenes", [])) == 2, str(art))

    # C 零场景
    bad = os.path.join(td, "无场景.md")
    with open(bad, "w", encoding="utf-8") as f:
        f.write("第【1】集：随便\n\n这里没有任何场景行。\n")
    rc, out = run([bad, "--outdir", os.path.join(td, "o2")])
    case("C 无 [场景] 行 → 红 ≥1", (reds(out) or 0) >= 1, "红=%s" % reds(out))

    # D 输入不存在
    rc, out = run([os.path.join(td, "查无此稿.md")])
    case("D 输入不存在 → 红 ≥1", (reds(out) or 0) >= 1, "红=%s" % reds(out))

    # E --eps 过滤
    two = os.path.join(td, "第01-02集.md")
    with open(two, "w", encoding="utf-8") as f:
        f.write("第【1】集：A\n[场景]：内景·甲地·夜\n[人物]：甲（主角）\n\n"
                "第【2】集：B\n[场景]：内景·乙地·日\n[人物]：乙（配角）\n")
    o3 = os.path.join(td, "o3")
    rc, out = run([two, "--outdir", o3, "--eps", "2"])
    e3 = load(os.path.join(o3, "script.json")).get("episodes", [])
    case("E --eps 2 只留第 2 集", len(e3) == 1 and e3[0]["ep"] == 2, str([e["ep"] for e in e3]))

    # F 已存在骨架不被覆盖
    sp = os.path.join(out_dir, "script.json")
    d = load(sp)
    d["_selftest_marker"] = "keep-me"
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    before = hashlib.md5(open(sp, "rb").read()).hexdigest()
    rc, out = run([one, "--outdir", out_dir])
    after = hashlib.md5(open(sp, "rb").read()).hexdigest()
    case("F 骨架已存在 + 无 --force → 不重写（保留手工成果）",
         before == after and "已存在" in out, "md5 %s→%s" % (before[:8], after[:8]))

    print()
    if fail:
        print("SELFTEST %d/%d PASS  %d FAIL" % (ok, ok + fail, fail))
        return 1
    print("SELFTEST %d/%d PASS" % (ok, ok))
    return 0


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    ap = argparse.ArgumentParser(description="factory 剧本 md → novel-staging 三件骨架")
    ap.add_argument("inputs", nargs="+", help="剧本 md 文件/目录（目录扫 *.md）")
    ap.add_argument("--outdir", default=None, help="输出目录（默认 <首个输入>/staging/）")
    ap.add_argument("--eps", default=None, help="只要某几集，如 1-3 或 1,3,5")
    ap.add_argument("--force", action="store_true", help="覆盖已存在的骨架（默认跳过——认图后 art.json 已含手工成果，防清掉）")
    ap.add_argument("--verify", action="store_true", help="生成后用 node novel-staging.mjs seed 冒烟")
    args = ap.parse_args()

    print("== 剧本→站位骨架 ==")

    # 收集 md 文件
    md_files = []
    for p in args.inputs:
        if os.path.isdir(p):
            md_files.extend(sorted(glob.glob(os.path.join(p, "*.md"))))
        elif os.path.isfile(p):
            md_files.append(p)
        else:
            red("输入不存在：%s" % p)
    if not md_files:
        red("没有可处理的 md 文件")
        _finish()
        return 0
    if any(f.lower().endswith(".json") for f in md_files):
        yellow("输入含 .json——本脚本只吃 factory 剧本 md；stage 1.5 已有 script.json 时无需转换")

    eps_filter = None
    if args.eps:
        eps_filter = set()
        for part in args.eps.split(","):
            if "-" in part:
                a, b = part.split("-", 1)
                eps_filter.update(range(int(a), int(b) + 1))
            elif part.strip().isdigit():
                eps_filter.add(int(part))

    all_eps, all_names, all_warnings = [], [], []
    _ep_seen = {}
    for f in md_files:
        try:
            with open(f, encoding="utf-8") as fh:
                text = fh.read()
        except Exception as e:
            red("读取失败 %s: %s" % (f, e))
            continue
        eps, names, warns = parse_md(text, os.path.basename(f))
        for s in eps:
            if s["ep"] in _ep_seen and _ep_seen[s["ep"]] != os.path.basename(f):
                yellow("第 %d 集同时出现在 %s 和 %s——按集头合并为同一集（若两文件是不同集，请核对集头编号）"
                       % (s["ep"], _ep_seen[s["ep"]], os.path.basename(f)))
            _ep_seen.setdefault(s["ep"], os.path.basename(f))
        all_eps.extend(eps)
        for n in names:
            if n not in all_names:
                all_names.append(n)
        all_warnings.extend(warns)
        print("  解析 %s：%d 个场景" % (os.path.basename(f), len(eps)))

    for w in all_warnings:
        yellow(w)
    if not all_eps:
        red("零场景解析结果——检查剧本格式（须有 [场景]： 行）")
        _finish()
        return 0

    script_doc, outline_doc, art_doc = build_docs(
        all_eps, all_names, os.path.basename(md_files[0]), eps_filter)

    outdir = args.outdir or os.path.join(os.path.dirname(os.path.abspath(md_files[0])), "staging")
    os.makedirs(outdir, exist_ok=True)
    _skip_any = False
    for fname, doc in (("script.json", script_doc), ("outline.json", outline_doc), ("art.json", art_doc)):
        path = os.path.join(outdir, fname)
        if os.path.exists(path) and not args.force:
            yellow("%s 已存在，跳过（--force 覆盖；认图/排位后重跑 stage 1 不会清掉手工成果）" % path)
            _skip_any = True
            continue
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=1)
        print("  写出 %s" % path)
    if _skip_any and not args.force:
        print("  （部分骨架已存在未重写；如需强制重生成加 --force）")

    n_sc = sum(len(e["scenes"]) for e in script_doc["episodes"])
    print("  汇总：%d 集 / %d 场 / %d 地点 / %d 人物"
          % (len(script_doc["episodes"]), n_sc, len(art_doc["scenes"]), len(outline_doc["characters"])))

    # 冒烟：node seed 走一遍确认 schema 兼容
    if args.verify:
        ns = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "novel-staging", "scripts", "novel-staging.mjs")
        ns = os.path.abspath(ns)
        if os.path.isfile(ns):
            cmd = ["node", ns, "seed", os.path.join(outdir, "script.json"),
                   "--art", os.path.join(outdir, "art.json"),
                   "--outline", os.path.join(outdir, "outline.json")]
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
                if r.returncode == 0 and "locations" in (r.stdout or ""):
                    print("  [绿] node seed 冒烟通过（staging 骨架 schema 兼容）")
                else:
                    red("node seed 冒烟失败：rc=%d %s" % (r.returncode, ((r.stderr or r.stdout or "")[-200:])))
            except FileNotFoundError:
                yellow("node 未安装，冒烟跳过（骨架仍按 schema 手工核对）")
        else:
            yellow("找不到 novel-staging.mjs，冒烟跳过")

    _finish()
    return 0


def _finish():
    print("RESULT_RED=%d" % RESULT_RED)
    print("RESULT_YELLOW=%d" % RESULT_YELLOW)


if __name__ == "__main__":
    sys.exit(main())
