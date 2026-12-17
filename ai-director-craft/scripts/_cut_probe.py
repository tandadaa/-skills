# -*- coding: utf-8 -*-
"""_cut_probe.py — 切点/舞台窗口/表演拍数 量具（第275轮 A/B）
用法: python _cut_probe.py <mp4> <out.json> [--face x,y,w,h]
输出:
  cuts        硬切点时间（帧差峰值 > 全局中位数 k 倍）
  shots       每镜起止与时长
  beat_curve  逐帧运动量（灰度平均绝对差）
  beats       某个窗口内被判定为"一次独立变化"的峰（局部极大 + 超阈），给拍数与时刻
  luma        窗口内平均亮度曲线（判"脸沉"是否有明度变化）
设计纪律：切点检测只认"整帧突变"，不吃人物微动；拍数检测在窗口内做，不做全片。
"""
import sys, json
import cv2, numpy as np


def main():
    mp4 = sys.argv[1]
    outp = sys.argv[2]
    # --face 可选：只在该矩形内算拍数（不给则用整帧）
    face = None
    if "--face" in sys.argv:
        i = sys.argv.index("--face")
        face = [int(v) for v in sys.argv[i + 1].split(",")]

    cap = cv2.VideoCapture(mp4)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    h, w = frames[0].shape[:2]

    grays = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in frames]
    diff = [0.0] + [float(np.abs(grays[i] - grays[i - 1]).mean()) for i in range(1, len(grays))]
    diff = np.array(diff)

    # 切点：帧差 > 中位数的 6 倍 且 > 8（避免暗片误判），并做 5 帧内非极大抑制
    med = float(np.median(diff[1:])) if len(diff) > 2 else 0.0
    thr = max(8.0, med * 6)
    cuts = []
    i = 1
    while i < len(diff):
        if diff[i] > thr:
            j = int(np.argmax(diff[max(1, i - 2): min(len(diff), i + 3)])) + max(1, i - 2)
            cuts.append({"frame": int(j), "t": round(j / fps, 3), "diff": round(float(diff[j]), 2)})
            i = j + 4
        else:
            i += 1
    # 相邻切点 <0.15s 合并
    merged = []
    for c in cuts:
        if merged and c["t"] - merged[-1]["t"] < 0.15:
            if c["diff"] > merged[-1]["diff"]:
                merged[-1] = c
        else:
            merged.append(c)
    cuts = merged

    bounds = [0.0] + [c["t"] for c in cuts] + [round(len(frames) / fps, 3)]
    shots = [{"idx": k + 1, "start": bounds[k], "end": bounds[k + 1],
              "dur": round(bounds[k + 1] - bounds[k], 3)} for k in range(len(bounds) - 1)]

    out = {
        "file": mp4.split("/")[-1], "frames": len(frames), "fps": round(fps, 3),
        "size": [w, h], "dur": round(len(frames) / fps, 3),
        "diff_median": round(med, 3), "cut_threshold": round(thr, 2),
        "cuts": cuts, "shots": shots,
        "beat_curve": [round(float(x), 2) for x in diff],
    }

    # 拍数：对最长的一镜（默认最后第二镜，即指定窗口）做局部极大计数
    if face:
        x, y, fw, fh = face
        sub = [g[y:y + fh, x:x + fw] for g in grays]
    else:
        sub = grays
    subdiff = [0.0] + [float(np.abs(sub[i] - sub[i - 1]).mean()) for i in range(1, len(sub))]
    out["sub_diff"] = [round(float(v), 2) for v in subdiff]
    out["sub_luma"] = [round(float(g.mean()), 2) for g in sub]

    json.dump(out, open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("帧数 %d  fps %.3f  时长 %.3fs" % (len(frames), fps, len(frames) / fps))
    print("切点：", [(c["t"], c["diff"]) for c in cuts])
    print("分镜：", [(s["idx"], s["start"], s["end"], s["dur"]) for s in shots])


if __name__ == "__main__":
    main()
