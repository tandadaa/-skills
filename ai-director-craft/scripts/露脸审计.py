#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""露脸审计.py —— 量"这句话说出来的时候，观众能不能看清一张脸"

用法:
    python 露脸审计.py <video.mp4> --cues 2.50,4.25,6.05,7.10,9.35 [--pad 0.3]
    （cues 用 生成后体检.py --cues ... 报出的**实际**发声起点，不是设计时刻）

依赖 opencv-python。若系统 python 没有，用 ComfyUI 自带的：
    B:/ComfyUI/ComfyUI_portable_TE_v260619/python_embeded/python.exe 露脸审计.py ...

为什么要有它（00062 实测）:
  稿子写「台词：说话人脸必须可见」，S01 四镜里田婶那两句是全段情绪高点，
  成片给她的是 3/4 侧后视角、眼睛垂向地面——侧脸轮廓在，表情不在。
  Haar 报 0%，人眼能看到"有个人"，两边都没错，错的是**没有量化口径**。
  本脚本给的量是"正脸可辨识面积"，只回答"脸读不读得到"，不判艺术选择。

判读口径（重要，防误杀）:
  · 检测不到 ≠ 违规。侧脸、背影、远景、物件特写都是导演选择。
  · 🔴 只在"连续 ≥3.0s 无脸"且该段**含台词**时才有意义。
  · 峰值 <1.2% 画面积 = 观众要靠猜才知道那是谁（9:16 竖屏约 130×130 px @720p）。
"""
import os
import sys

try:
    import cv2
    import numpy as np
except ImportError:
    sys.exit("需要 opencv-python。用 ComfyUI 自带解释器跑：\n"
             "  B:/ComfyUI/ComfyUI_portable_TE_v260619/python_embeded/python.exe <本脚本> ...")

TH = 1.2          # 人脸框面积占画面积 % 阈值：低于此视为"读不到脸"
LONG_Noface = 3.0  # 连续无脸告警长度


def audit(src, cues, pad=0.3):
    casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    prof = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")
    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS)
    areas = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        H, W = g.shape
        best = 0.0
        for c in (casc, prof):
            for (x, y, w, h) in c.detectMultiScale(g, 1.12, 5, minSize=(28, 28)):
                best = max(best, (w * h) / float(W * H) * 100.0)
        areas.append(best)
    cap.release()
    if not areas:
        return None
    dur = len(areas) / fps

    print("=" * 62)
    print("露脸审计: %s" % os.path.basename(src))
    print("  帧数 %d / %.2fs / %dx%d 检测" % (len(areas), dur, W, H))
    print("-" * 62)

    # 最长连续无脸段
    runs, cur = [], None
    for i, a in enumerate(areas):
        if a < TH and cur is None:
            cur = i
        elif a >= TH and cur is not None:
            runs.append((cur / fps, i / fps))
            cur = None
    if cur is not None:
        runs.append((cur / fps, len(areas) / fps))
    runs.sort(key=lambda x: -(x[1] - x[0]))
    total_no = sum(e - s for s, e in runs)
    print("ℹ️ 无脸累计 %.2fs（占 %.0f%%）；最长无脸段：" % (total_no, 100 * total_no / dur))
    for s, e in runs[:4]:
        hit = "　⚠️ 该段含台词" if any(s - 0.2 <= c <= e + 0.2 for c in cues) else ""
        print("     %.2f – %.2fs（%.2fs）%s" % (s, e, e - s, hit))

    print("-" * 62)
    print("按台词窗口（cue ± %.2fs 起，+0.6s 收）:" % pad)
    bad = 0
    for i, c in enumerate(cues):
        s, e = max(0.0, c - pad), min(dur, c + 0.6)
        idx = list(range(int(s * fps), max(int(s * fps) + 1, int(e * fps))))
        idx = [k for k in idx if k < len(areas)]
        seg = [areas[k] for k in idx]
        if not seg:
            continue
        peak = max(seg)
        okpct = 100.0 * sum(1 for a in seg if a >= TH) / len(seg)
        # 峰值过阈但只在个别帧过 = 一闪而过，仍然读不到 → 判黄不判绿
        if peak < 0.6:
            mark = "🔴"
        elif peak < TH:
            mark = "🟡"
        elif okpct >= 60:
            mark = "✅"
        else:
            mark = "🟡"
        if mark == "🔴":
            bad += 1
        print("  %s 第%d句 @%.2f–%.2fs  峰值 %.2f%% 画面积  达阈帧 %3.0f%%"
              % (mark, i + 1, s, e, peak, okpct))
    print("-" * 62)
    print("🔴 %d 句说话时读不到一张脸。复核方法：回原尺寸帧看该句时间点的单帧，" % bad)
    print("   确认是「刻意侧后/远景」还是「模型自己把机位放远了」——后者要重做。")
    print("RESULT_FACE_RED=%d" % bad)
    return bad


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cues, pad = [], 0.3
    for i, a in enumerate(sys.argv):
        if a == "--cues" and i + 1 < len(sys.argv):
            cues = [float(x) for x in sys.argv[i + 1].split(",") if x.strip()]
            args = [x for x in args if x != sys.argv[i + 1]]
        if a.startswith("--cues="):
            cues = [float(x) for x in a.split("=", 1)[1].split(",") if x.strip()]
        if a == "--pad" and i + 1 < len(sys.argv):
            pad = float(sys.argv[i + 1])
            args = [x for x in args if x != sys.argv[i + 1]]
    if not args:
        print(__doc__)
        return 1
    return 1 if audit(args[0], cues, pad) else 0


if __name__ == "__main__":
    sys.exit(main())
