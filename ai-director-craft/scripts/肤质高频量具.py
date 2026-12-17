#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""肤质高频量具：判断一张人脸是"有毛孔的皮肤"还是"磨皮/瓷面"。

依赖 ffmpeg 解码 + numpy（不依赖 pillow，和其它量具一致的取帧链）。

用法：
    python 肤质高频量具.py <图或视频> --box x,y,w,h [--label 名字] [--json]
    python 肤质高频量具.py <图或视频> --box x,y,w,h --at 16.6      # 视频取该秒的帧

    --box  人脸区域（画面坐标）。不给则取画面中央 40% 的区域（仅用于粗筛）。

四个读数（裁 → 灰度 → 缩放到 256×256，保证可比）：
    lap      拉普拉斯方差：纹理与锐度总量。磨皮脸显著低。
    hf       高频能量占比：FFT 半径 0.18 以外的能量 / 总能量。
    flat     平坦像素占比：5×5 局部标准差 < 3.0 的像素比例。磨皮越高。
    lstd     亮度标准差：整块反差。死黑或过曝都会压低。

纪律：**没有基准的锐度数字没有意义**。判片前先用同一支量具量标杆原片的同一景别，再量自己的。
"""
import argparse
import json
import subprocess
import sys

import numpy as np


def probe_size(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True).stdout.strip()
    w, h = out.split(",")[:2]
    return int(w), int(h)


def load_gray(path, box=None, at=None, size=256):
    W, H = probe_size(path)
    if box:
        x, y, w, h = box
    else:
        w, h = int(W * 0.4), int(H * 0.4)
        x, y = (W - w) // 2, (H - h) // 2
    w -= w % 2
    h -= h % 2
    cmd = ["ffmpeg", "-v", "error"]
    if at is not None and not path.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")):
        cmd += ["-ss", str(at)]
    cmd += ["-i", path, "-frames:v", "1",
            "-vf", f"crop={w}:{h}:{x}:{y},scale={size}:{size}:flags=lanczos",
            "-pix_fmt", "gray", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    if len(raw) < size * size:
        sys.exit("取帧失败：%s" % path)
    a = np.frombuffer(raw[: size * size], dtype=np.uint8).astype(np.float64)
    return a.reshape(size, size), (x, y, w, h)


def local_std(a, k=5):
    pad = k // 2
    p = np.pad(a, pad, mode="reflect")
    c = np.cumsum(np.cumsum(p, 0), 1)
    c2 = np.cumsum(np.cumsum(p * p, 0), 1)

    def boxsum(cum):
        return cum[k:, k:] - cum[:-k, k:] - cum[k:, :-k] + cum[:-k, :-k]

    n = k * k
    s1 = boxsum(c)
    s2 = boxsum(c2)
    var = np.clip(s2 / n - (s1 / n) ** 2, 0, None)
    return np.sqrt(var)


def measure(path, box=None, at=None):
    a, used = load_gray(path, box, at)
    lap = (-4 * a[1:-1, 1:-1] + a[:-2, 1:-1] + a[2:, 1:-1]
           + a[1:-1, :-2] + a[1:-1, 2:])
    f = np.fft.fftshift(np.abs(np.fft.fft2(a - a.mean()))) ** 2
    h, w = f.shape
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((yy - h / 2) / (h / 2)) ** 2 + ((xx - w / 2) / (w / 2)) ** 2)
    ls = local_std(a)
    return {
        "path": path, "box_used": list(used),
        "lap": round(float(lap.var()), 2),
        "hf": round(float(f[r > 0.18].sum() / max(f.sum(), 1e-9)), 5),
        "flat": round(float((ls < 3.0).mean()), 4),
        "lstd": round(float(a.std()), 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--box", default=None, help="x,y,w,h")
    ap.add_argument("--at", type=float, default=None, help="视频取帧秒位")
    ap.add_argument("--label", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    box = None
    if a.box:
        box = tuple(int(v) for v in a.box.split(","))
        if len(box) != 4:
            sys.exit("--box 需要四个整数：x,y,w,h")

    r = measure(a.image, box, a.at)
    if a.label:
        r["label"] = a.label
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        print("%-30s lap=%-9.2f hf=%-8.5f flat=%-7.4f lstd=%.2f"
              % (a.label or a.image, r["lap"], r["hf"], r["flat"], r["lstd"]))


if __name__ == "__main__":
    main()
