# -*- coding: utf-8 -*-
"""
回归.py — 真实稿回归集（2026-11-07 双轨制 · 2026-11-08 改）

为什么要有这个
--------------
第五轮体检的四个真断，全是靠「拿真实稿跑一遍」才暴露的；光读文档、光跑 self-test 都发现不了。
self-test 验的是「逻辑没写错」，回归集验的是「对真实产物给出的结果有没有变」。
两者不互相替代：
    self-test 全绿 ≠ 对真稿判得对（假红照样全绿）
    回归基线全绿 ≠ 内容没问题（基线里红 3 也是合规基线，变了才要解释）

双轨制（2026-11-08）
------------------
原版回归集把样本直接锚在**活稿**上（@MWG/...），于是稿子一改基线就飘。
实测证据：baseline 生成于 11-07 14:22，而《墨未干》分镜剧本 11-07 18:38 改过、
SEG01/SEG05 11-07 18:52 改过 → 回归报 3 条漂移，逐条查证是**稿子变了**，
检查器字节根本没动（mtime 13:52/13:55 早于基线）。
→ 这类漂移是噪声，不是信号。信号应该是「检查器行为变了」。

于是拆成两轨：
    锚定轨(anchor)  跑**冻结副本**（regression/fixtures/live/）。副本不改，
                    基线永远可比。改了检查器 → 这里报漂移 = 真信号。
    活稿轨(live)    跑项目活稿，只做**巡检**：把红/黄数与上次快照比，
                    但**不因稿子本身被改而报回归失败**，只标「稿子已变」。

判据
----
    FORMAT   格式判定变了（最常见的隐性回归：给检查器补解析时把别人挤掉）
    DRIFT    红/黄计数变了（锚定轨 = 真回归；活稿轨 = 需归因）
    SKIP→RUN / RUN→SKIP  契约裁决变了（改了契约表必看）
    MISSING  样本文件不在了（可选样本只提示，必需样本算失败）
    INPUT    活稿文件哈希变了（=稿子被改，不是检查器回归）

用法
----
    python 回归.py                 # 跑全部，与基线对比（双轨）
    python 回归.py --update        # 重写基线（只在确认新结果正确后跑）
    python 回归.py --freeze        # 把活稿当前内容刷进冻结副本（确认稿子改动无误后跑）
    python 回归.py --only mwg_seg01
    python 回归.py --fmt-only      # 只验格式判定，不跑检查器（秒级）
    python 回归.py --live-only     # 只跑活稿轨（项目交付前巡检）
    python 回归.py --list
"""
import io
import json
import os
import shutil
import subprocess
import sys
import hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)            # short-drama-pipeline
SKILLS_DIR = os.path.dirname(SKILL_ROOT)      # ~/.workbuddy/skills
REG_DIR = os.path.join(SKILL_ROOT, "regression")
CORPUS = os.path.join(REG_DIR, "corpus.json")
BASELINE = os.path.join(REG_DIR, "baseline.json")
FREEZE_DIR = os.path.join(REG_DIR, "fixtures", "live")

if HERE not in sys.path:
    sys.path.insert(0, HERE)
import 格式契约 as 契约                          # noqa: E402
from drama_runner import parse_result, PY       # noqa: E402


# ---------------------------------------------------------------- 工具

def load_json(p, default=None):
    if not os.path.isfile(p):
        return default
    with io.open(p, encoding="utf-8") as f:
        return json.load(f)


def save_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with io.open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def sha256(path):
    """文件内容哈希 —— 双轨判据的仲裁者。

    同一份输入 → 同一份结果。输入变了导致的结果变化，不该记在检查器头上。
    """
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 16), b""):
                h.update(chunk)
    except OSError:
        return ""
    return h.hexdigest()


def build_checker_index():
    """扫全部技能 scripts 目录，建 basename → 绝对路径。重名时先到先得并记录。"""
    idx = {}
    dup = {}
    for d in sorted(os.listdir(SKILLS_DIR)):
        sp = os.path.join(SKILLS_DIR, d, "scripts")
        if not os.path.isdir(sp):
            continue
        for fn in os.listdir(sp):
            if not fn.endswith((".py", ".mjs", ".js")):
                continue
            if fn in idx:
                dup.setdefault(fn, [idx[fn]]).append(os.path.join(sp, fn))
                continue
            idx[fn] = os.path.join(sp, fn)
    return idx, dup


def resolve(path, roots):
    """@root/xxx → 绝对路径。"""
    if not path.startswith("@"):
        return path
    name, _, rest = path[1:].partition("/")
    base = roots.get(name)
    if not base:
        return path
    return os.path.join(base, rest.replace("/", os.sep))


def run_one(checker_path, sample_path, args=None):
    # args：corpus 里按检查器名给额外参数（如 gate_check.py 跑 H3 稿要 --model h3，
    # 否则闸门5 用 2.5 的 30 图上限，会把 H3 的 9 图上限测成假绿）
    cmd = [PY, checker_path, sample_path] + list(args or [])
    cwd = os.path.dirname(checker_path)
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", cwd=cwd, env=env, timeout=300)
    except subprocess.TimeoutExpired:
        return None, "TIMEOUT"
    out = (r.stdout or "") + "\n" + (r.stderr or "")
    red, yellow = parse_result(out, r.returncode)
    return (red, yellow), out


# ---------------------------------------------------------------- 主流程

def freeze_corpus(corpus, roots):
    """把活稿当前内容刷进冻结副本。

    只在「确认稿子改动无误」后跑。冻结副本一旦建立就不再随稿子变动，
    它是回归集的**锚**——锚不能随风飘。

    目标文件名取 corpus 里 anchor 路径的 basename（保持与 anchor 字段一致），
    否则会出现「冻结出 SEG05.md 而 anchor 指向 mwg_seg05.md」的两份同名不同源。
    """
    os.makedirs(FREEZE_DIR, exist_ok=True)
    frozen = []
    for s in corpus["samples"]:
        live = s.get("live")
        if not live:
            continue
        src = resolve(live, roots)
        if not os.path.isfile(src):
            print("   ! 活稿缺失，跳过：%s" % src)
            continue
        anchor = s.get("anchor")
        name = os.path.basename(resolve(anchor, roots)) if anchor else os.path.basename(live)
        dst = os.path.join(FREEZE_DIR, name)
        shutil.copyfile(src, dst)
        frozen.append((s["id"], dst))
    return frozen


def track_paths(sample, roots):
    """返回 [(轨名, 路径)]。锚定轨恒定，活稿轨可变。"""
    out = []
    anchor = sample.get("anchor")
    if anchor:
        out.append(("anchor", resolve(anchor, roots)))
    live = sample.get("live")
    if live:
        out.append(("live", resolve(live, roots)))
    if not out:
        out.append(("anchor", resolve(sample["path"], roots)))
    return out


def main(argv):
    fmt_only = "--fmt-only" in argv
    update = "--update" in argv
    freeze = "--freeze" in argv
    live_only = "--live-only" in argv
    only = None
    if "--only" in argv:
        i = argv.index("--only")
        if i + 1 < len(argv):
            only = argv[i + 1]

    corpus = load_json(CORPUS)
    if not corpus:
        print("找不到 %s" % CORPUS)
        return 2
    if "--list" in argv:
        for s in corpus["samples"]:
            print("%-22s %-16s %s" % (s["id"], s.get("expect", "?"), s["path"]))
        return 0

    roots = dict(corpus.get("roots", {}))
    # 环境变量可覆盖根目录（换机器/项目搬家时不用改 corpus.json）
    for k in list(roots):
        env = os.environ.get("SD_REG_" + k.upper())
        if env:
            roots[k] = env

    # ---- 冻结：先把活稿刷进副本，再跑，保证锚与基线同代
    if freeze:
        print("冻结中 → %s" % FREEZE_DIR)
        for sid, dst in freeze_corpus(corpus, roots):
            print("   %-18s %s" % (sid, os.path.basename(dst)))
        print()

    idx, dup = build_checker_index()
    baseline = load_json(BASELINE, {}) or {}
    base_samples = baseline.get("samples", {})

    rows = []
    problems = []
    drifts = []      # 真回归：同一输入下结果变了
    inputs = []      # 输入漂移：稿子变了导致的结果变化（不是检查器的锅）
    cur = {}

    for s in corpus["samples"]:
        sid = s["id"]
        if only and sid != only:
            continue
        expect = s.get("expect")
        tracks = track_paths(s, roots)
        if live_only:
            tracks = [t for t in tracks if t[0] == "live"] or tracks

        for track, path in tracks:
            key = sid if track == "anchor" else sid + "@live"
            cur[key] = {"fmt": None, "checkers": {}, "sha": sha256(path),
                        "track": track, "path": path}

            if not os.path.isfile(path):
                rows.append((sid, "-", track + " MISSING", path))
                if not s.get("optional"):
                    problems.append("%s 样本缺失（%s 轨）：%s" % (sid, track, path))
                continue

            det = 契约.detect(path)
            cur[key]["fmt"] = det["kind"]
            if expect and det["kind"] != expect:
                problems.append("%s 格式判定漂移（%s 轨）：期望 %s，实得 %s（%s）"
                                % (sid, track, expect, det["kind"], det["ev"]))
                rows.append((sid, det["kind"], track + " FORMAT≠" + expect, s.get("why", "")[:40]))
            else:
                rows.append((sid, det["kind"], track + " fmt ok",
                             "%s  %.2f" % (det["ev"][:44], det["conf"])))

            if fmt_only:
                continue

            for ck in s.get("checkers", []):
                cp = idx.get(ck)
                if not cp:
                    rows.append(("  └ " + ck, "-", "CHECKER_MISSING", "在 skills 里找不到该脚本"))
                    problems.append("%s 的检查器 %s 不存在" % (sid, ck))
                    continue
                v = 契约.verdict(ck, path)
                if v["action"] == "SKIP":
                    cur[key]["checkers"][ck] = "SKIP"
                    rows.append(("  └ " + ck, "SKIP", track + " 契约跳过", v["why"][:50]))
                    continue
                res, out = run_one(cp, path, s.get("args", {}).get(ck))
                if res is None:
                    rows.append(("  └ " + ck, out, track + " ERROR", ""))
                    problems.append("%s/%s 执行失败：%s" % (sid, ck, out))
                    continue
                red, yellow = res
                cur[key]["checkers"][ck] = [red, yellow]
                rows.append(("  └ " + ck, "红%d黄%d" % (red, yellow), track, ""))

    # ---- 与基线对比：先仲裁「谁变了」
    if base_samples and not fmt_only:
        for key, rec in cur.items():
            sid = key.split("@")[0]
            b = base_samples.get(key)
            if b is None:
                # 旧基线没有 @live 轨 → 对齐到锚定轨的旧记录
                b = base_samples.get(sid)
                if b is None:
                    drifts.append("%s 是新增样本（基线里没有）" % key)
                    continue
            if b.get("sha") and rec.get("sha") and b["sha"] != rec["sha"]:
                # 输入变了 → 结果变化归因给稿子，不记检查器的账
                inputs.append("%s（%s 轨）输入已变：sha %s→%s"
                              % (key, rec["track"], b["sha"][:8], rec["sha"][:8]))
                for ck, val in rec["checkers"].items():
                    bv = (b.get("checkers") or {}).get(ck)
                    if bv is not None and bv != val:
                        inputs.append("    └ %s %s → %s（因稿子变，不计回归）"
                                      % (ck, bv, val))
                continue
            if b.get("fmt") and rec["fmt"] and b["fmt"] != rec["fmt"]:
                drifts.append("%s 格式 %s → %s" % (key, b["fmt"], rec["fmt"]))
            for ck, val in rec["checkers"].items():
                bv = (b.get("checkers") or {}).get(ck)
                if bv is None:
                    drifts.append("%s/%s 新增结果 %s" % (key, ck, val))
                elif bv != val:
                    drifts.append("%s/%s %s → %s" % (key, ck, bv, val))
            for ck in (b.get("checkers") or {}):
                if ck not in rec["checkers"]:
                    drifts.append("%s/%s 本次未产出（原 %s）" % (key, ck, b["checkers"][ck]))

    # ---- 输出
    print("=" * 96)
    print("真实稿回归集 v%s（双轨制）" % corpus.get("version", "?"))
    print("=" * 96)
    for sid, a, b, c in rows:
        print("%-24s %-16s %-16s %s" % (sid, a, b, c))

    if dup:
        print("\n⚠ 检查器重名（回归用的是先扫到的那个）：")
        for k, v in dup.items():
            print("   %s → %s" % (k, " | ".join(v)))

    if inputs:
        print("\nℹ 输入漂移 %d 条（稿子被改导致，不是检查器回归）：" % len(inputs))
        for d in inputs:
            print("   -", d)
        print("   → 确认稿子改动无误后跑 `python 回归.py --freeze --update` 刷新锚与基线")

    if problems:
        print("\n❌ 问题 %d 条：" % len(problems))
        for p in problems:
            print("   -", p)
    if drifts:
        print("\n⚠ 真回归 %d 条（同一输入下结果变了 = 检查器行为变了）：" % len(drifts))
        for d in drifts:
            print("   -", d)
    if not drifts and base_samples and not update and not fmt_only:
        print("\n✅ 与基线一致（%d 个轨）。" % len(cur))

    if update:
        if fmt_only:
            print("\n--fmt-only 模式不写基线。")
        else:
            save_json(BASELINE, {"generated": corpus.get("version"),
                                 "samples": {k: v for k, v in cur.items() if v["checkers"]}})
            print("\n已写入基线：%s" % BASELINE)
        return 0

    bad = bool(problems) or bool(drifts)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
