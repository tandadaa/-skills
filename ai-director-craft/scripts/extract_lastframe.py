#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_lastframe.py — 帧桥抽帧工具

用途：为「连续剧情 / 尾帧接首帧」机制自动抽取视频帧。
     上一段的尾帧 → 下一段的首帧参考（Ref2VA image slot）。

功能：
  1. 单文件抽尾帧 / 首帧
  2. 批量抽（按文件名排序，自动 S1→S2→S3 命名）
  3. 抽指定时间点
  4. 批量检查：每段尾帧 vs 下段首帧 是否接得上（像素差粗检）

依赖：ffmpeg（环境已预装 ffmpeg 优先；若无则提示安装）

用法：
  # 抽单个视频的最后一帧
  python3 extract_lastframe.py last.mp4

  # 抽首个/最后帧（自定义输出名）
  python3 extract_lastframe.py S1.mp4 -o last_S1.png

  # 批量：对一个目录里所有 mp4 抽尾帧，命名 last_<原名>.png
  python3 extract_lastframe.py ./output --batch

  # 抽指定时间点（秒）
  python3 extract_lastframe.py S1.mp4 -t 5.0

  # 检查接续：尾帧 vs 下段首帧 差值
  python3 extract_lastframe.py ./output --check-bridge

输出：png 文件 + 控制台报告
"""

import sys
import os
import subprocess
import argparse
import glob


def run(cmd, **kw):
    return subprocess.run(cmd, shell=isinstance(cmd, str),
                          capture_output=True, text=True, **kw)


def ffprobe_duration(path):
    """取视频时长（秒）"""
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path])
    try:
        return float(r.stdout.strip())
    except (ValueError, AttributeError):
        return None


def ffprobe_size(path):
    """取分辨率"""
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height",
             "-of", "csv=s=x:p=0", path])
    return r.stdout.strip()


def extract_frame(video, out_png, mode="last", t=None):
    """
    抽帧
    mode: last / first / time
    """
    if mode == "last":
        # 取最后一帧（用 -sseof 从结尾回退，保证拿到最后一帧）
        cmd = ["ffmpeg", "-y", "-sseof", "-0.05", "-i", video,
               "-vsync", "0", "-q:v", "2", "-frames:v", "1", out_png]
    elif mode == "first":
        cmd = ["ffmpeg", "-y", "-i", video, "-frames:v", "1", out_png]
    elif mode == "time":
        cmd = ["ffmpeg", "-y", "-ss", str(t), "-i", video,
               "-frames:v", "1", out_png]
    else:
        raise ValueError(f"未知 mode: {mode}")

    r = run(cmd)
    ok = os.path.isfile(out_png)
    return ok, (r.stderr or "")[-300:]


def bridge_diff(png_a, png_b):
    """粗检两帧像素差（用 ffmpeg 的 SSIM 或简单文件比对）"""
    if not (os.path.isfile(png_a) and os.path.isfile(png_b)):
        return None
    r = run(["ffmpeg", "-i", png_a, "-i", png_b,
             "-lavfi", "ssim", "-f", "null", "-"])
    out = (r.stderr or "")
    import re
    m = re.search(r"All:([\d.]+)", out)
    if m:
        return float(m.group(1))
    return None


def main():
    ap = argparse.ArgumentParser(description="帧桥抽帧工具")
    ap.add_argument("target", help="视频文件 或 目录")
    ap.add_argument("-o", "--out", help="输出 png 路径（单文件模式）")
    ap.add_argument("-t", "--time", type=float, help="抽指定时间点（秒）")
    ap.add_argument("--first", action="store_true", help="抽首帧而非尾帧")
    ap.add_argument("--batch", action="store_true", help="批量模式（目录）")
    ap.add_argument("--check-bridge", action="store_true", help="检查尾帧/首帧接续度")
    ap.add_argument("--outdir", default="frames", help="批量输出目录（默认 frames/）")
    args = ap.parse_args()

    if not os.path.exists(args.target):
        print(f"路径不存在：{args.target}")
        sys.exit(2)

    # ── 批量检查接续 ──
    if args.check_bridge:
        vids = sorted(glob.glob(os.path.join(args.target, "*.mp4")))
        if len(vids) < 2:
            print("需要至少 2 个 mp4 才能检查接续")
            sys.exit(2)
        tmp = "/tmp/_bridge"
        os.makedirs(tmp, exist_ok=True)
        print(f"\n{'='*60}\n帧桥接续检查 · {len(vids)} 段\n{'='*60}")
        for i in range(len(vids) - 1):
            a, b = vids[i], vids[i + 1]
            fa = os.path.join(tmp, f"t_last_{i}.png")
            fb = os.path.join(tmp, f"t_first_{i+1}.png")
            extract_frame(a, fa, "last")
            extract_frame(b, fb, "first")
            ssim = bridge_diff(fa, fb)
            na, nb = os.path.basename(a), os.path.basename(b)
            if ssim is None:
                print(f"  {na} → {nb} : 无法比对")
            else:
                tag = "✅ 接得上" if ssim > 0.6 else ("⚠️ 偏弱" if ssim > 0.4 else "❌ 断裂")
                print(f"  {na} 尾帧 → {nb} 首帧 : SSIM={ssim:.3f}  {tag}")
        print(f"{'='*60}\n")
        print("提示：SSIM>0.6 通常视觉可接受；<0.4 需回炉重做该衔接或加强身份锚点。\n")
        return

    # ── 批量抽帧 ──
    if os.path.isdir(args.target):
        vids = sorted(glob.glob(os.path.join(args.target, "*.mp4")))
        if not vids:
            print(f"目录下没有 mp4：{args.target}")
            sys.exit(2)
        os.makedirs(args.outdir, exist_ok=True)
        print(f"\n{'='*60}\n批量抽帧 · {len(vids)} 个视频\n{'='*60}")
        mode = "first" if args.first else "last"
        for v in vids:
            base = os.path.splitext(os.path.basename(v))[0]
            prefix = "first" if args.first else "last"
            out = os.path.join(args.outdir, f"{prefix}_{base}.png")
            ok, err = extract_frame(v, out, mode)
            dur = ffprobe_duration(v)
            size = ffprobe_size(v)
            if ok:
                print(f"  ✅ {base}  ({dur:.2f}s, {size})  →  {out}")
            else:
                print(f"  ❌ {base}  失败：{err[-120:]}")
        print(f"{'='*60}\n")
        return

    # ── 单文件 ──
    video = args.target
    if args.out:
        out = args.out
    else:
        base = os.path.splitext(os.path.basename(video))[0]
        if args.time is not None:
            out = f"frame_{base}_{args.time}s.png"
        elif args.first:
            out = f"first_{base}.png"
        else:
            out = f"last_{base}.png"

    if args.time is not None:
        mode = "time"
    elif args.first:
        mode = "first"
    else:
        mode = "last"

    dur = ffprobe_duration(video)
    size = ffprobe_size(video)
    ok, err = extract_frame(video, out, mode, args.time)

    print(f"\n{'='*60}")
    print(f"帧桥抽帧 · {os.path.basename(video)}")
    print(f"{'='*60}")
    if dur is not None:
        print(f"  时长：{dur:.2f}s   分辨率：{size}")
    if ok:
        print(f"  模式：{mode}" + (f" @ {args.time}s" if mode == 'time' else ""))
        print(f"  ✅ 已输出 → {out}")
        print(f"\n  Ref2VA 用法：把 {out} 放进下一段的 LoadImage 槽（首帧锚点 A），")
        print(f"  同时必须再放一张「角色定妆图」当身份锚点 B，防误差滚雪球。")
    else:
        print(f"  ❌ 抽帧失败：{err}")
        sys.exit(1)
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
