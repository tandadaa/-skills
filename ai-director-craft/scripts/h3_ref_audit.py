#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
h3_ref_audit.py —— H3 参考图 vs subject_definitions 对账（产出后验证）
================================================================
立规矩（2026-11-14 · 由 YZ_H3__00131 翻车驱动）：
  用户用 ComfyUI GUI 直跑，bypass 了宇文渊 / 陆萦等「别的参考图」节点，
  以为图就没了；但 Ref2VA 的 ref_image 输入大量走
  LoadImage -> SetNode -> GetNode 三层间接接线，且有一条 ref_image_2
  直连被旁路的 LoadImage。ComfyUI 对「无输入的源节点 bypass」行为不稳，
  SetNode 又缓存旧值 —— 结果未出场角色的特征仍被喂进纯女主镜头，
  生出暗部幽灵脸 / 镜中性别错乱 / 过渡丢人。

本脚本从【已产出的 mp4 或 payload json】提取内嵌 workflow，溯源
Ref2VA 的 ref_image 输入，与六段式稿 subject_definitions 定义角色对账：
  · 工作流内出现的参考图，其角色若未在 subject_definitions 定义 → RED
  · bypass(mode=4) 的参考图仍可能进入 Ref2VA → 强制标注、不静默
  · 未提供六段式稿时只列参考图清单，提示人工核对（不制造假红）

fail-closed：解析不到 Ref2VA / 无 links 仍尽力报红，不假装通过。

用法：
  python h3_ref_audit.py <video.mp4 | payload.json> [--prompt 六段式稿.md]
                          [--alias 陆昭:LuZhao,宇文渊:YuwenYuan]
  python h3_ref_audit.py --selftest
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

# ── 已知角色中英文别名（图名核心 -> subject 英文标签）。用户可用 --alias 追加。
KNOWN_ALIASES = {
    "陆昭": "Lu Zhao", "宇文渊": "Yuwen Yuan", "陆萦": "Lu Ying",
    "阿绾": "Awan", "周氏": "Zhou", "孙嬷嬷": "Sun", "稳婆": "Wenpo",
    "陆府": "Lu mansion", "玉簪": "jade hairpin",
}


def normalize_img(name):
    """图文件名 -> 核心词：去路径 / 扩展名 / pasted 前缀 / 空白，转小写。"""
    if not name:
        return ""
    n = name.replace("\\", "/").split("/")[-1]
    n = re.sub(r"\.\w+$", "", n)          # 去扩展名
    n = re.sub(r"^pasted/", "", n)
    return n.strip().lower()


def _fix_path(p):
    """把 msys/git-bash 风格 /x/... 转成 Windows X:/...，Windows 原路径原样返回。"""
    m = re.match(r"^/([a-zA-Z])/(.*)$", p)
    return (m.group(1).upper() + ":/" + m.group(2)) if m else p


def load_workflow(path):
    """mp4 用 ffprobe 提取内嵌 workflow；json 直接读。返回 GUI 格式 dict。"""
    path = _fix_path(path)
    if path.lower().endswith(".json"):
        d = json.load(open(path, encoding="utf-8"))
        if "nodes" in d:
            return d
        if "prompt" in d and isinstance(d["prompt"], dict):
            return d["prompt"]
        return d
    # mp4 -> ffprobe 取 format.tags.workflow
    fp = shutil.which("ffprobe") or "ffprobe"
    try:
        out = subprocess.run([fp, "-v", "error", "-show_format", "-of", "json", path],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        fmt = json.loads(out.stdout or "{}").get("format", {})
    except Exception as e:
        raise SystemExit("ffprobe 提取 workflow 失败: %s" % e)
    wf = None
    for k, v in fmt.get("tags", {}).items():
        # 第183轮修复：H3 真出片把 workflow 写在 tag 名 'prompt' 下（GUI 另存才是 workflow）
        if "workflow" in k.lower() or k.lower() == "prompt":
            wf = v
            break
    if not wf:
        raise SystemExit("该 mp4 内未找到内嵌 workflow（非 H3 产出？）")
    return json.loads(wf)


def _node_type(n):
    return n.get("type") or n.get("class_type") or ""


def collect_loadimages(wf):
    """收集工作流内全部 LoadImage 节点的 (图名, mode)。"""
    nodes = wf.get("nodes")
    if nodes is None:                       # API 格式：dict node_id->node
        nodes = [v for v in wf.values() if isinstance(v, dict)]
    res = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        if _node_type(n) == "LoadImage":
            wv = n.get("widgets_values", [])
            # 第183轮修复：API 格式图名在 inputs.image，无 widgets_values
            img = wv[0] if wv else n.get("inputs", {}).get("image")
            if not img or normalize_img(img) in ("none", "null"):
                continue
            # 第183轮修复：API 格式无 mode 字段，默认 0(active)
            res.append({"node": n.get("id"), "image": img, "mode": n.get("mode") if n.get("mode") is not None else 0})
    return res


def find_ref2va_direct(wf):
    """找 Ref2VA 节点，列出其 ref_images.ref_image_N 输入【直接 link】的源图。"""
    nodes = wf.get("nodes")
    links = wf.get("links")
    if nodes is None or links is None:       # API 格式 best-effort
        return _find_ref2va_api(wf)
    nmap = {n["id"]: n for n in nodes if isinstance(n, dict)}
    out = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        t = _node_type(n).lower()
        if "ref2va" in t or "referencetovideo" in t:
            for inp in n.get("inputs", []):
                nm = inp.get("name", "")
                if re.match(r"ref_images\.ref_image_\d+$", nm) and inp.get("type") == "IMAGE":
                    link = inp.get("link")
                    origin = None
                    img = mode = None
                    if link is not None:
                        for l in links:
                            if l[0] == link:
                                origin = l[1]
                                break
                    if origin is not None:
                        on = nmap.get(origin, {})
                        if _node_type(on) == "LoadImage":
                            wv = on.get("widgets_values", [])
                            img = wv[0] if wv else None
                            mode = on.get("mode")
                    out.append({"slot": nm, "image": img, "mode": mode,
                                "origin_type": (_node_type(nmap.get(origin, {})) if origin is not None else None)})
    return out


def _find_ref2va_api(wf):
    """API 格式：inputs 值是 [origin_id, slot] 形式的连接。"""
    out = []
    for nid, n in wf.items():
        if not isinstance(n, dict):
            continue
        t = _node_type(n).lower()
        if "ref2va" in t or "referencetovideo" in t:
            for k, v in n.get("inputs", {}).items():
                if re.match(r"ref_images\.ref_image_\d+$", k) and isinstance(v, list) and len(v) == 2:
                    origin = v[0]
                    on = wf.get(str(origin), {})
                    img = None
                    if _node_type(on) == "LoadImage":
                        wv = on.get("widgets_values", [])
                        # 第183轮修复：API 格式图名在 inputs.image，无 widgets_values
                        img = wv[0] if wv else on.get("inputs", {}).get("image")
                    out.append({"slot": k, "image": img, "mode": on.get("mode") if on.get("mode") is not None else 0,
                                "origin_type": _node_type(on)})
    return out


def extract_subjects(prompt_text):
    """从六段式稿提取 subject_definitions 定义的角色集合（中英）。"""
    subs = set()
    for m in re.finditer(r"<Subject\s*\d+>\s*is\s*([^,;<{\n]+)", prompt_text):
        label = m.group(1).strip()
        subs.add(label)
        for cn in re.findall(r"([\u4e00-\u9fff]{2,6})", label):   # 标签里的中文名
            subs.add(cn)
    for m in re.finditer(r"([\u4e00-\u9fff\w]+)\s*=\s*([A-Za-z]:|/|\\)", prompt_text):
        subs.add(m.group(1))                                      # 角色名=路径 声明
    return subs


def match_subject(norm, subjects, aliases):
    """图名核心 -> 命中的 subject 标签；无则 None。"""
    if not norm:
        return None
    if norm in aliases:
        return aliases[norm]
    for cn, en in aliases.items():
        if norm == cn.lower() or cn.lower() in norm or norm in cn.lower():
            return en
    for s in subjects:
        sl = s.lower()
        if norm in sl or sl in norm:
            return s
    return None


def audit(media_path, prompt_text=None, aliases=None):
    """返回 (reds, yellows, info_lines)。fail-closed。"""
    al = dict(KNOWN_ALIASES)
    if aliases:
        for kv in aliases.split(","):
            if ":" in kv:
                k, v = kv.split(":", 1)
                al[k.strip()] = v.strip()

    wf = load_workflow(media_path)
    limgs = collect_loadimages(wf)
    direct = find_ref2va_direct(wf)
    subs = extract_subjects(prompt_text) if prompt_text else set()

    reds, yellows, info = [], [], []

    # 去重候选：直接 link 的 + 工作流内全部非 muted LoadImage
    cand = {}
    for d in direct:
        norm = normalize_img(d["image"])
        if not norm or norm == "none":
            info.append("  %s：空（未接图）" % d["slot"])
            continue
        c = cand.setdefault(norm, {"images": set(), "modes": set(), "slots": []})
        c["images"].add(d["image"])
        c["modes"].add(d["mode"])
        c["slots"].append(d["slot"])
    for li in limgs:
        if li["mode"] == 1:          # muted = 真禁用，跳过
            continue
        norm = normalize_img(li["image"])
        if not norm:
            continue
        c = cand.setdefault(norm, {"images": set(), "modes": set(), "slots": []})
        c["images"].add(li["image"])
        c["modes"].add(li["mode"])

    if not subs:
        # 没提供六段式稿：只列，不报错
        for norm, c in cand.items():
            tag = "/".join("bypass" if m == 4 else ("active" if m == 0 else "mode%d" % m) for m in c["modes"])
            info.append("  参考图 %s [%s]" % (next(iter(c["images"])), tag))
        yellows.append("D 未提供六段式稿（--prompt），无法对账角色；以上为工作流内参考图清单，"
                       "请人工核对是否均为本段出场角色")
        return reds, yellows, info

    for norm, c in cand.items():
        img = next(iter(c["images"]))
        matched = match_subject(norm, subs, al)
        tag = "/".join("bypass" if m == 4 else ("active" if m == 0 else "mode%d" % m) for m in c["modes"])
        slot_note = (" @ " + ",".join(c["slots"])) if c["slots"] else ""
        defined = bool(matched) and (matched in subs)
        info.append("  %s [%s]%s -> %s%s" % (img, tag, slot_note, matched or "??",
                                             "" if defined else "  [未定义]"))
        if not defined:
            reds.append("D 参考图含未定义角色：%s [%s]%s —— 该角色未出现在 subject_definitions，"
                        "却仍可能经 SetNode/直连进入 Ref2VA。请断开该 ref_image 连接或换空"
                        % (img, tag, slot_note))
    return reds, yellows, info


def _selftest():
    """构造最小 GUI workflow fixture，验证未定义角色 + bypass 都能报红。"""
    fixture = {
        "nodes": [
            {"id": 1, "type": "LoadImage", "widgets_values": ["陆昭.png"], "mode": 0},
            {"id": 2, "type": "LoadImage", "widgets_values": ["宇文渊.png"], "mode": 4},
            {"id": 3, "type": "LoadImage", "widgets_values": [None], "mode": 4},
            {"id": 9, "type": "MiniMaxH3ReferenceToVideo", "inputs": [
                {"name": "ref_images.ref_image_0", "type": "IMAGE", "link": 10},
                {"name": "ref_images.ref_image_1", "type": "IMAGE", "link": 11},
                {"name": "ref_images.ref_image_2", "type": "IMAGE", "link": 12},
            ]},
        ],
        "links": [
            [10, 1, 0, 9, 0, "IMAGE"],
            [11, 2, 0, 9, 1, "IMAGE"],
            [12, 3, 0, 9, 2, "IMAGE"],
        ],
    }
    prompt = ("subject_definitions:\n"
              "<Subject 1> is Lu Zhao, a woman.\n"
              "<Subject 11> is the Lu mansion boudoir.\n")
    tmp = tempfile.mkdtemp(prefix="h3ref_st_")
    jf = os.path.join(tmp, "wf.json")
    json.dump(fixture, open(jf, "w", encoding="utf-8"))
    pf = os.path.join(tmp, "p.md")
    io.open(pf, "w", encoding="utf-8").write(prompt)
    try:
        reds, yellows, info = audit(jf, io.open(pf, encoding="utf-8").read())
        ok = (any("未定义角色" in r and "宇文渊" in r for r in reds)
              and not any("陆昭" in r for r in reds)
              and len(reds) >= 1)
        print("  PASS  未定义角色(宇文渊/bypass) 报红；已定义(陆昭) 不报红" if ok
              else "  FAIL  selftest 未达预期 reds=%s" % reds)
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    argv = sys.argv[1:]
    prompt_file = None
    aliases = None
    rest = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--prompt="):
            prompt_file = a.split("=", 1)[1]
        elif a == "--prompt" and i + 1 < len(argv):
            prompt_file = argv[i + 1]
            i += 1
        elif a.startswith("--alias="):
            aliases = a.split("=", 1)[1]
        else:
            rest.append(a)
        i += 1
    args = [a for a in rest if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    prompt_text = None
    if prompt_file and os.path.exists(prompt_file):
        prompt_text = io.open(prompt_file, encoding="utf-8", errors="ignore").read()
    all_r = all_y = 0
    for p in args:
        p = _fix_path(p)
        if not os.path.exists(p):
            print("  ⚠️ 文件不存在: %s" % p)
            all_r += 1
            continue
        if p.lower().endswith((".mp4", ".json")):
            reds, yellows, info = audit(p, prompt_text, aliases)
            print("=" * 72)
            print("D=参考图对账  %s" % p)
            for line in info:
                print("  " + line)
            for x in reds:
                print("  [红] " + x)
            for x in yellows:
                print("  [黄] " + x)
            if not reds and not yellows:
                print("  ✓ 参考图全部命中 subject_definitions")
            all_r += len(reds)
            all_y += len(yellows)
            continue
        print("  ⚠️ 跳过非 mp4/json 文件（参考图审计只接受视频或 payload）: %s" % p)
    print("=" * 72)
    print("H3 参考图对账：红灯 %d · 黄灯 %d" % (all_r, all_y))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (all_r, all_y))
    return 1 if all_r else 0


if __name__ == "__main__":
    sys.exit(main())
