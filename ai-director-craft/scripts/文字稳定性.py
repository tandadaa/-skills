#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""文字稳定性.py —— 量"画面里的字有没有在爬"（逐帧蠕动 = 当年翻车的那个病）

用途：配合 `03_文字渲染测试.md` 的受控实验。要求被量的镜头**是静止镜头**（不推不摇）。

用法:
    python 文字稳定性.py <video.mp4> [--box x,y,w,h] [--out 输出目录]
    --box 用归一化坐标 0~1，默认 0.30,0.08,0.40,0.30（上半幅中央）
    例:  --box 0.35,0.12,0.30,0.22   （正对榜单顶部两行）

输出:
    ① 文字区逐帧差异：均值 / 峰值 / 峰值帧号   ← 静止镜头下应接近 0；峰值高 = 在爬
    ② 全画面逐帧差异：均值（用来判断镜头是不是真的没动）
    ③ 裁出 4 帧存盘，肉眼核对字形有没有变形/少笔

判据（首轮先用本机基线，别硬套阈值）:
    - 全画面均值 < 2   → 镜头确实是静止的，数据可用
    - 文字区峰值 ≤ 全画面均值 × 1.5  → 文字稳定（没有比周围更"活"）
    - 文字区峰值 ≫ 全画面均值        → 文字在爬（哪怕字形是对的）
"""
import argparse
import os
import subprocess
import sys

try:
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:                       # 2026-11-07：不再硬依赖 imageio_ffmpeg
    import shutil as _shutil            # 优先 PATH 上的 ffmpeg（本机 ~/bin/ffmpeg.exe）
    FF = _shutil.which("ffmpeg") or "ffmpeg"
import numpy as np

W, H = 672, 378          # 分析用的缩放尺寸（够看字形，够快）


def load_frames(src):
    p = subprocess.run([FF, "-v", "error", "-i", src, "-vf", f"scale={W}:{H}",
                        "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    buf = np.frombuffer(p.stdout, dtype=np.uint8)
    n = len(buf) // (W * H)
    if n < 3:
        return None
    return buf[: n * W * H].reshape(n, H, W).astype(np.int16), n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--box", default="0.30,0.08,0.40,0.30")
    ap.add_argument("--out", default="_textstab")
    a = ap.parse_args()

    if not os.path.exists(a.video):
        print(f"找不到文件: {a.video}")
        return 1
    fr = load_frames(a.video)
    if fr is None:
        print("读取失败或帧数不足")
        return 1
    frames, n = fr

    x, y, w, h = [float(v) for v in a.box.split(",")]
    x0, y0 = int(x * W), int(y * H)
    x1, y1 = min(W, x0 + int(w * W)), min(H, y0 + int(h * H))
    box = frames[:, y0:y1, x0:x1]

    d_all = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    d_box = np.abs(np.diff(box, axis=0)).mean(axis=(1, 2))
    fps = 24.0

    print("=" * 62)
    print(f"文字稳定性: {os.path.basename(a.video)}　帧数 {n}")
    print(f"文字区 box（像素）: x{x0}-{x1}  y{y0}-{y1}")
    print("-" * 62)
    print(f"全画面逐帧差异  均值 {d_all.mean():6.2f}　峰值 {d_all.max():6.2f}")
    print(f"文字区逐帧差异  均值 {d_box.mean():6.2f}　峰值 {d_box.max():6.2f}"
          f"　峰值帧 {int(d_box.argmax() / fps * 10) / 10}s")
    # 剔除剪辑切点帧（全画面同时在动），再比中位数——峰值法会被切点带跑
    keep = d_all < 25
    box_nc, all_nc = (d_box[keep], d_all[keep]) if keep.any() else (d_box, d_all)
    med_box, med_all = float(np.median(box_nc)), float(np.median(all_nc))
    ratio = med_box / max(med_all, 1e-6)
    print("-" * 62)
    print(f"去切点后中位数：文字区 {med_box:.2f}　全画面 {med_all:.2f}　比 {ratio:.2f}")
    _red = 0
    _yel = 0
    if d_all.mean() < 2:
        print("✅ 镜头静止，数据可用")
    else:
        _yel += 1
        print(f"🟡 镜头有运动（全画面均值 {d_all.mean():.1f}）——本脚本要求**静止镜**，"
              "结论仅供参考；换一个真的不动的镜再测")
    if ratio <= 1.5:
        print(f"✅ 文字区没有比周围更『活』（比 {ratio:.2f} ≤ 1.5）→ 文字稳定")
    else:
        _red += 1
        print(f"🔴 文字区明显比周围活（比 {ratio:.2f} > 1.5）→ 文字在爬/在变，逐帧不稳定")
    print("-" * 62)

    os.makedirs(a.out, exist_ok=True)
    for i, f in enumerate(np.linspace(0, n - 1, 4).astype(int)):
        sub = subprocess.run([FF, "-v", "error", "-i", a.video, "-vf",
                              f"select='eq(n\\,{f})',scale={W}:{H},crop={x1 - x0}:{y1 - y0}:{x0}:{y0}",
                              "-frames:v", "1", "-y", os.path.join(a.out, f"crop{i}_f{f}.png")],
                             capture_output=True)
    print(f"已裁出 4 帧（文字区）→ {a.out}/crop*_f*.png　→ 肉眼核对：字形有没有变形、少笔、串字")
    print("=" * 62)
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (_red, _yel))
    return 1 if _red else 0


if __name__ == "__main__":
    sys.exit(main())
