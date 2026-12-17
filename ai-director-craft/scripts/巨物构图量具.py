#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
巨物构图量具.py —— 量"巨物美学"的可判定成分，输出可与原片对标。

用法:
    python 巨物构图量具.py <video.mp4> [--w 96] [--h 170] [--json out.json]

输出四组读数（逐帧统计后分段汇总）:
  1) 框强度 frame_ratio = 内圈平均亮度 / 外圈平均亮度
     >1 表示"暗前景框住亮中央"（叶隙框景/桥洞框景成立）
  2) 粉色占比 pink_pct —— 巨型莲花是否真的在画面里（占全部像素百分比，峰值）
  3) 绿色占比 green_pct —— 荷塘植被量
  4) 垂直亮度分布 v_top / v_mid / v_bot —— 判断"叶林在上、亮水在下"的层次是否成立

不做主观评价，只出数字。判据由人定。
"""
import argparse, json, subprocess, sys
import numpy as np


def read_frames(path, w, h):
    cmd = ["ffmpeg", "-v", "error", "-i", path,
           "-vf", f"scale={w}:{h},format=rgb24", "-f", "rawvideo", "-"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        print("ffmpeg 读取失败:", p.stderr.decode("utf-8", "ignore")[:400])
        sys.exit(2)
    buf = np.frombuffer(p.stdout, dtype=np.uint8)
    n = buf.size // (w * h * 3)
    if n == 0:
        print("没有读到帧")
        sys.exit(2)
    return buf[: n * w * h * 3].reshape(n, h, w, 3).astype(np.float32), n


def masks(h, w):
    """外圈 = 距边 18% 的边框带；内圈 = 中央 50%"""
    yy, xx = np.mgrid[0:h, 0:w]
    outer = (yy < h * 0.18) | (yy > h * 0.82) | (xx < w * 0.18) | (xx > w * 0.82)
    inner = (yy > h * 0.25) & (yy < h * 0.75) & (xx > w * 0.25) & (xx < w * 0.75)
    return outer, inner


def rgb_to_hsv_light(rgb):
    """numpy 版：返回 h(0-360) s(0-1) v(0-1)，输入 (...,3) 0-255"""
    r, g, b = rgb[..., 0] / 255.0, rgb[..., 1] / 255.0, rgb[..., 2] / 255.0
    mx = np.max(rgb, axis=-1) / 255.0
    mn = np.min(rgb, axis=-1) / 255.0
    df = mx - mn + 1e-9
    h = np.zeros_like(mx)
    m = (mx == r)
    h[m] = ((g - b)[m] / df[m]) % 6
    m = (mx == g) & ~(mx == r)
    h[m] = ((b - r)[m] / df[m]) + 2
    m = (mx == b) & ~(mx == r) & ~(mx == g)
    h[m] = ((r - g)[m] / df[m]) + 4
    h = h * 60.0
    s = np.where(mx > 1e-6, df / (mx + 1e-9), 0.0)
    return h, s, mx


def analyse(path, w=96, h=170):
    fr, n = read_frames(path, w, h)
    fps = 24.0
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                              "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", path],
                             capture_output=True, text=True).stdout.strip()
        if "/" in out:
            a, b = out.split("/")
            fps = float(a) / float(b)
    except Exception:
        pass

    outer, inner = masks(h, w)
    lum = fr.mean(axis=-1)  # 0-255

    rows = []
    for i in range(n):
        f = fr[i]
        L = lum[i]
        o = L[outer].mean()
        c = L[inner].mean()
        hh, ss, vv = rgb_to_hsv_light(f)
        # 粉色：色相 300-360 或 0-20，饱和度>0.18，亮度>0.35
        pink = (((hh >= 300) | (hh <= 20)) & (ss > 0.18) & (vv > 0.35))
        # 绿色：60-180
        green = ((hh >= 60) & (hh <= 180) & (ss > 0.12) & (vv > 0.12))
        rows.append(dict(
            t=round(i / fps, 3),
            frame_ratio=round(float(c / (o + 1e-6)), 3),
            pink_pct=round(float(pink.mean() * 100), 3),
            green_pct=round(float(green.mean() * 100), 2),
            v_top=round(float(L[: h // 3].mean()), 1),
            v_mid=round(float(L[h // 3: 2 * h // 3].mean()), 1),
            v_bot=round(float(L[2 * h // 3:].mean()), 1),
            lum=round(float(L.mean()), 1),
        ))

    def seg(a, b):
        sel = [r for r in rows if a <= r["t"] < b]
        if not sel:
            return None
        return {k: round(float(np.mean([r[k] for r in sel])), 3) for k in
                ("frame_ratio", "pink_pct", "green_pct", "v_top", "v_mid", "v_bot", "lum")}

    dur = rows[-1]["t"] if rows else 0
    res = dict(
        file=path, frames=n, fps=round(fps, 3), duration=round(dur, 3),
        head=seg(0, 1.5),
        body=seg(1.5, max(1.6, dur - 2.0)),
        tail=seg(max(0, dur - 2.0), dur + 1),
        peak_pink=max((r["pink_pct"] for r in rows), default=0),
        peak_pink_t=max(rows, key=lambda r: r["pink_pct"])["t"] if rows else None,
        max_frame_ratio=max((r["frame_ratio"] for r in rows), default=0),
        min_frame_ratio=min((r["frame_ratio"] for r in rows), default=0),
        rows=rows,
    )
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--w", type=int, default=96)
    ap.add_argument("--h", type=int, default=170)
    ap.add_argument("--json")
    a = ap.parse_args()
    r = analyse(a.video, a.w, a.h)

    print(f"文件 {r['file']}")
    print(f"帧数 {r['frames']}  fps {r['fps']}  时长 {r['duration']}s")
    print()
    head = "段位"
    print(f"{head:<8}{'框强度':>9}{'粉%':>8}{'绿%':>8}{'上亮':>8}{'中亮':>8}{'下亮':>8}{'总亮':>8}")
    for name, key in (("起幅", "head"), ("中段", "body"), ("末段", "tail")):
        s = r[key]
        if not s:
            continue
        print(f"{name:<8}{s['frame_ratio']:>9.3f}{s['pink_pct']:>8.3f}{s['green_pct']:>8.2f}"
              f"{s['v_top']:>8.1f}{s['v_mid']:>8.1f}{s['v_bot']:>8.1f}{s['lum']:>8.1f}")
    print()
    print(f"粉色峰值 {r['peak_pink']:.3f}%  出现在 {r['peak_pink_t']}s")
    print(f"框强度 区间 [{r['min_frame_ratio']:.3f}, {r['max_frame_ratio']:.3f}]")
    print()
    print("读数口径：框强度 = 中央50%区平均亮度 / 边框18%带平均亮度；>1.25 视为暗前景框成立。")
    print("          粉% 为全画面粉红色相像素占比；巨莲可辨一般 ≥0.30%。")
    if a.json:
        import io
        io.open(a.json, "w", encoding="utf-8").write(json.dumps(r, ensure_ascii=False, indent=1))
        print(f"JSON 落盘 {a.json}")


if __name__ == "__main__":
    main()
