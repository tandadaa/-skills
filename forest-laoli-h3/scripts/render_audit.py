#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
render_audit.py — 成片量具（像素层 · 只报不判）

跑完片之后用，补 h3_lint（文本层）与 h3_assemble（拼接/SRT）之间的空白：
    1) 三拍视觉分层：把片子按时间三等分，比较每拍的 YAVG 均值与帧间运动量
       —— 组间差过小 = 三拍几乎一样 = 疑似"一个景别到底"（单调的画面证据）
    2) 冻结检测：freezedetect 抓连续静止段（H3 卡死/冻帧的直接证据）
    3) 基础规格：时长 / 分辨率 / 帧率 / 帧数

只报数，不判艺术。数值只给"单调/冻帧"提供可复核的物理证据，成立性交人眼。

依赖：ffmpeg（优先 --ffmpeg，其次 PATH，其次常见安装路径）

用法:
    python render_audit.py 成片.mp4
    python render_audit.py 段01.mp4 段02.mp4 --beats 3
    python render_audit.py 成片.mp4 --ffmpeg C:\\Users\\你\\bin\\ffmpeg.exe --json

退出码: 0 = 正常出报告；2 = 找不到 ffmpeg / 读不了片
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

COMMON = [
    r"C:\Users\{user}\bin\ffmpeg.exe",
    r"C:\ffmpeg\bin\ffmpeg.exe",
    r"B:\ComfyUI\ffmpeg.exe",
    r"B:\ComfyUI\ComfyUI_portable_TE_v260619\ffmpeg.exe",
    "/usr/local/bin/ffmpeg",
    "/opt/homebrew/bin/ffmpeg",
]


def find_ffmpeg(explicit=None):
    if explicit and Path(explicit).exists():
        return explicit
    w = shutil.which("ffmpeg")
    if w:
        return w
    import os
    for pat in COMMON:
        p = pat.format(user=os.environ.get("USERNAME", ""))
        if Path(p).exists():
            return p
    return None


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="ignore")


def probe(ff, video):
    r = run([ff, "-hide_banner", "-i", video])
    txt = (r.stderr or "") + (r.stdout or "")
    info = {"duration": None, "size": None, "fps": None}
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    if m:
        info["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", txt)
    if m:
        info["size"] = f"{m.group(1)}x{m.group(2)}"
    m = re.search(r"(\d+(?:\.\d+)?)\s*fps", txt)
    if m:
        info["fps"] = float(m.group(1))
    return info


def yavg_series(ff, video):
    """返回 [(t, YAVG)]；用 signalstats + metadata=print。"""
    cmd = [ff, "-hide_banner", "-nostats", "-i", video,
           "-vf", "signalstats,metadata=print:file=-", "-an", "-f", "null", "-"]
    r = run(cmd)
    txt = (r.stdout or "") + "\n" + (r.stderr or "")
    out, t = [], None
    for line in txt.splitlines():
        mt = re.search(r"pts_time:([\d.]+)", line)
        if mt:
            t = float(mt.group(1))
            continue
        my = re.search(r"lavfi\.signalstats\.YAVG=([\d.]+)", line)
        if my and t is not None:
            out.append((t, float(my.group(1))))
    return out


def freezes(ff, video, min_dur=0.5):
    cmd = [ff, "-hide_banner", "-nostats", "-i", video,
           "-vf", f"freezedetect=n=0.001:d={min_dur}", "-map", "0:v", "-f", "null", "-"]
    r = run(cmd)
    txt = (r.stderr or "") + "\n" + (r.stdout or "")
    segs, start, dur = [], None, None
    for line in txt.splitlines():
        ms = re.search(r"freeze_start:\s*([\d.]+)", line)
        md = re.search(r"freeze_duration:\s*([\d.]+)", line)
        me = re.search(r"freeze_end:\s*([\d.]+)", line)
        if ms:
            start = float(ms.group(1))
        elif md:
            dur = float(md.group(1))
        elif me:
            end = float(me.group(1))
            segs.append((start if start is not None else max(0.0, end - (dur or 0.0)), end))
            start, dur = None, None
    if start is not None:
        segs.append((start, (start + dur) if dur else None))
    return segs


def beats(series, n):
    if not series:
        return []
    t0, t1 = series[0][0], series[-1][0]
    span = max(t1 - t0, 1e-6)
    buckets = [[] for _ in range(n)]
    for t, y in series:
        idx = min(n - 1, int((t - t0) / span * n))
        buckets[idx].append(y)
    res = []
    for b in buckets:
        if not b:
            res.append(None)
            continue
        diffs = [abs(b[i] - b[i - 1]) for i in range(1, len(b))]
        res.append({"mean": sum(b) / len(b), "motion": sum(diffs) / len(diffs) if diffs else 0.0,
                    "frames": len(b)})
    return res


def audit_one(ff, video, n):
    info = probe(ff, video)
    series = yavg_series(ff, video)
    bs = beats(series, n)
    frz = freezes(ff, video)

    means = [b["mean"] for b in bs if b]
    layer_gap = (max(means) - min(means)) if len(means) >= 2 else None
    motions = [b["motion"] for b in bs if b]
    motion_mean = sum(motions) / len(motions) if motions else None

    notes = []
    if layer_gap is not None:
        if layer_gap < 3:
            notes.append(f"三拍均值差 {layer_gap:.1f}（<3）——三拍几乎同一亮度层，疑似一个景别/一种光到底")
        else:
            notes.append(f"三拍均值差 {layer_gap:.1f}——有分层")
    if motion_mean is not None and motion_mean < 0.4:
        notes.append(f"帧间运动量 {motion_mean:.2f} 很低——画面可能接近静止")
    if frz:
        total = sum((e if e is not None else (info["duration"] or 0)) - s for s, e in frz)
        notes.append(f"冻结 {len(frz)} 段，累计 {total:.1f}s——查 H33（全蹲+窄缝穿物）/ 卡死")

    return {
        "file": str(video),
        "duration": info["duration"],
        "size": info["size"],
        "fps": info["fps"],
        "frames": len(series),
        "beats": bs,
        "layer_gap": layer_gap,
        "motion_mean": motion_mean,
        "freezes": frz,
        "notes": notes,
    }


def main():
    ap = argparse.ArgumentParser(description="成片量具：三拍分层 + 冻结检测")
    ap.add_argument("videos", nargs="+", help="mp4 路径（可多个）")
    ap.add_argument("--beats", type=int, default=3, help="拍数（默认 3）")
    ap.add_argument("--ffmpeg", default=None, help="ffmpeg 路径")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    ff = find_ffmpeg(args.ffmpeg)
    if not ff:
        print("找不到 ffmpeg：请用 --ffmpeg 指定，或把它放进 PATH。", file=sys.stderr)
        return 2

    reports = []
    for v in args.videos:
        p = Path(v)
        if not p.exists():
            print(f"片不存在：{p}", file=sys.stderr)
            return 2
        reports.append(audit_one(ff, p, args.beats))

    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
        return 0

    for rep in reports:
        print(f"== {Path(rep['file']).name}")
        print(f"   时长 {rep['duration']}s ｜ {rep['size']} ｜ {rep['fps']} fps ｜ 采样 {rep['frames']} 帧")
        for i, b in enumerate(rep["beats"], 1):
            if not b:
                print(f"   拍{i}: 无采样")
                continue
            print(f"   拍{i}: YAVG {b['mean']:5.1f} ｜ 运动 {b['motion']:.2f} ｜ {b['frames']} 帧")
        if rep["layer_gap"] is not None:
            print(f"   三拍均值差 {rep['layer_gap']:.1f} ｜ 平均帧间运动 {rep['motion_mean']:.2f}")
        if rep["freezes"]:
            seg = "、".join(
                f"{s:.1f}-{(e if e is not None else (rep['duration'] or 0)):.1f}s"
                for s, e in rep["freezes"]
            )
            print(f"   冻结段：{seg}")
        for n in rep["notes"]:
            print(f"   · {n}")
        print()

    print("（像素层只报数：差多少、冻多久。单调与冻帧成不成立，交人眼与对照参考片判。）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
