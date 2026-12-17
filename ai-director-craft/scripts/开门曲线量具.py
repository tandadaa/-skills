# -*- coding: utf-8 -*-
"""
开门曲线量具.py —— 从成片客观读「门的开合速度曲线」

为什么要这个：
    预判日志 P2 写死「门慢而重出不来」，但"慢"和"重"不能靠嘴说。
    门缝是一条垂直亮带，缝越宽 → 画面中央区域亮像素越多。
    逐帧统计该区域亮度，就得到一条可比较的曲线：
      · 匀速直线 → 门是被"拉"开的，没有重量
      · 前段平、中段陡、后段平（S 形） → 启动有迟滞、末段有惯性
      · 长时间平后突然跳 → 门是"变"出来的，不是"推"开的

用法：
    python 开门曲线量具.py <video.mp4> [--json]

输出：每帧亮度序列摘要（首帧/末帧/最大跳变/跳变位置/是否存在停滞段）
"""
import subprocess, sys, json, argparse

def probe_size(mp4):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width,height", "-of", "csv=p=0", mp4],
                         capture_output=True, text=True).stdout.strip()
    w, h = out.split(",")[:2]
    return int(w), int(h)

def frames_brightness(mp4, w, h):
    # 取门缝区域：横向中间 34%、纵向顶部 12%~62%（避开石阶与人物头部以下）
    cw, ch = int(w * 0.34), int(h * 0.50)
    cx, cy = int(w * 0.33), int(h * 0.12)
    cmd = ["ffmpeg", "-v", "error", "-i", mp4,
           "-vf", "crop=%d:%d:%d:%d,scale=32:32,format=gray" % (cw, ch, cx, cy),
           "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    p = subprocess.run(cmd, capture_output=True)
    raw = p.stdout
    n = len(raw) // (32 * 32)
    vals = []
    for i in range(n):
        chunk = raw[i*1024:(i+1)*1024]
        vals.append(sum(chunk) / 1024.0)
    return vals

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fps", type=float, default=24.0)
    a = ap.parse_args()

    w, h = probe_size(a.video)
    vals = frames_brightness(a.video, w, h)
    if not vals:
        sys.exit("RED: 读不到帧")
    n = len(vals)
    dur = n / a.fps

    d = [vals[i+1] - vals[i] for i in range(n-1)]
    mx = max(d); mn = min(d)
    mx_i = d.index(mx)

    # 分 10 段看均值，识别停滞与突变
    seg = max(1, n // 10)
    means = [sum(vals[i:i+seg]) / len(vals[i:i+seg]) for i in range(0, n - seg + 1, seg)][:10]

    # 停滞段：连续 >= 0.4s 亮度变化 < 1.0
    flat_runs, run = [], 0
    for dv in d:
        if abs(dv) < 1.0:
            run += 1
        else:
            if run >= int(0.4 * a.fps):
                flat_runs.append(run / a.fps)
            run = 0
    if run >= int(0.4 * a.fps):
        flat_runs.append(run / a.fps)

    res = {
        "video": a.video, "frames": n, "dur": round(dur, 3),
        "b0": round(vals[0], 1), "b_last": round(vals[-1], 1),
        "b_max": round(max(vals), 1), "b_min": round(min(vals), 1),
        "max_jump": round(mx, 1), "max_jump_at": round(mx_i / a.fps, 2),
        "min_jump": round(mn, 1), "min_jump_at": round((d.index(mn)) / a.fps, 2),
        "decile_means": [round(x, 1) for x in means],
        "flat_runs_ge_0.4s": [round(x, 2) for x in flat_runs],
        "t50_at": round(next((i for i, v in enumerate(vals) if v >= (min(vals)+max(vals))/2), 0) / a.fps, 2),
        "t90_at": round(next((i for i, v in enumerate(vals) if v >= min(vals) + 0.9*(max(vals)-min(vals))), 0) / a.fps, 2),
    }
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("开门曲线: %s" % a.video)
        print("  %d 帧 / %.2fs ｜ 亮度 首 %.1f → 末 %.1f ｜ 范围 %.1f~%.1f"
              % (n, dur, res["b0"], res["b_last"], res["b_min"], res["b_max"]))
        print("  最大单帧跳变 %+.1f @ %.2fs ｜ 最大回落 %+.1f @ %.2fs"
              % (res["max_jump"], res["max_jump_at"], res["min_jump"], res["min_jump_at"]))
        print("  十分位均值: %s" % res["decile_means"])
        print("  达标一半(50%%) @ %.2fs ｜ 达标九成(90%%) @ %.2fs" % (res["t50_at"], res["t90_at"]))
        print("  停滞段(>=0.4s, |Δ|<1.0): %s" % (res["flat_runs_ge_0.4s"] if res["flat_runs_ge_0.4s"] else "无"))

if __name__ == "__main__":
    main()
