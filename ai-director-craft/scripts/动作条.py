#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
动作条.py —— 验片的中分辨率工具（内核 §三十四 / §三十五）

用法:
    python 动作条.py 成片.mp4 [输出前缀]

它做三件事:
    1. 自动检测硬切点，把片子切成镜
    2. 每镜内抽 12 格连续帧，拼成一张横条（间隔约 0.15-0.25s）
    3. 每镜按 6 等分统计运动强度，按内核 §35.4 的判据判"驼峰镜"

为什么需要它:
    接触表每 0.33s 一帧，10 秒只有 30 帧(占 1/10)，看不出两帧之间怎么动。
    镜内 12 格才能看见"动作有没有推进"和"物体是否凭空出现"。

退出码:
    0 = 无驼峰镜     1 = 存在驼峰镜(需改稿)     2 = 读不到文件
"""
import sys, os, subprocess
import numpy as np
import cv2

K = 12          # 每镜抽几格
SMALL = (186, 332)
CUT_K = 2.5     # 硬切判定: 差分 > 均值 + K*标准差


def read_frames(path):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return None, None, None
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)
    cap.release()
    return frames, fps, len(frames)


def find_cuts(gray_diff):
    if len(gray_diff) < 10:
        return []
    thr = gray_diff.mean() + CUT_K * gray_diff.std()
    idx = [i for i, v in enumerate(gray_diff) if v > thr and v > 25]
    # 相邻帧合并
    merged = []
    for i in idx:
        if merged and i - merged[-1] <= 2:
            continue
        merged.append(i)
    return merged


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = sys.argv[1]
    prefix = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(os.path.basename(src))[0]
    if not os.path.exists(src):
        print('找不到文件:', src)
        return 2

    frames, fps, n = read_frames(src)
    if not frames:
        print('解码失败:', src)
        return 2
    print('%s  %.3ffps  %d 帧  %.3fs  %dx%d' % (
        os.path.basename(src), fps, n, n / fps, frames[0].shape[1], frames[0].shape[0]))

    small = [cv2.resize(f, SMALL) for f in frames]
    gray = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in small]
    diff = np.array([np.abs(gray[i] - gray[i - 1]).mean() for i in range(1, n)])

    cuts = find_cuts(diff)
    bounds = [0] + [c + 1 for c in cuts] + [n]
    bounds = sorted(set(bounds))
    shots = [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1) if bounds[i + 1] - bounds[i] > 4]

    print('检出 %d 镜:' % len(shots))
    for i, (a, b) in enumerate(shots, 1):
        print('  Shot%d  %.2f - %.2fs  (%.2fs)' % (i, a / fps, (b - 1) / fps, (b - a) / fps))
    print()

    # ---- 每镜动作条 ----
    for si, (a, b) in enumerate(shots, 1):
        k = min(K, max(2, b - a))
        picks = [a + int((b - 1 - a) * t / (k - 1)) for t in range(k)]
        row = []
        for f in picks:
            im = small[f].copy()
            cv2.putText(im, '%.2fs' % (f / fps), (4, 16),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 255, 255), 1)
            im = cv2.copyMakeBorder(im, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(255, 255, 255))
            row.append(im)
        bar = np.hstack(row)
        out = '%s_动作条_Shot%d.jpg' % (prefix, si)
        cv2.imencode('.jpg', bar, [int(cv2.IMWRITE_JPEG_QUALITY), 90])[1].tofile(out)
        print('写出', out)

    # ---- 六等分运动表 ----
    print()
    print('镜内 6 等分运动强度（判据: 最低段/峰值<40% 的段数>=2 → 驼峰镜）')
    print('%-7s %s   %6s  %s' % ('镜', ' '.join('%6s' % ('段%d' % (i + 1)) for i in range(6)), '峰值', '判定'))
    bad = 0
    peaks = []
    for si, (a, b) in enumerate(shots, 1):
        seg = diff[a:b - 1]
        if len(seg) < 6:
            continue
        w = len(seg) // 6
        vals = [seg[i * w:(i + 1) * w].mean() for i in range(6)]
        peak = max(vals)
        peaks.append(peak)
        flat = sum(1 for v in vals if v < peak * 0.4)
        tail = vals[-1] / peak if peak > 0 else 1.0
        tags = []
        if flat >= 2:
            tags.append('驼峰(静止%d段)' % flat)
        if tail < 0.4:
            tags.append('尾部泄气(末段%.0f%%)' % (tail * 100))
        verdict = ' + '.join(tags) if tags else 'OK'
        if tags:
            bad += 1
        print('Shot%-3d %s   %6.2f  %s' % (si, ' '.join('%6.2f' % v for v in vals), peak, verdict))

    # ---- 全片 ----
    print()
    print('全片: 差分均值 %.2f 中位 %.2f  冻住(<2.0) %.0f%%  极冻(<1.0) %.0f%%' % (
        diff.mean(), np.median(diff), (diff < 2).mean() * 100, (diff < 1).mean() * 100))
    if len(peaks) >= 2:
        trend = '递减' if peaks[-1] < peaks[0] * 0.6 else '持平/上升'
        print('各镜峰值 %s → 走势%s' % (
            ' '.join('%.1f' % p for p in peaks), trend))
        if peaks[-1] < max(peaks) * 0.35:
            print('⚠ 末镜峰值仅全片最高的 %.0f%%，落点会空 —— 优先重写末镜' % (peaks[-1] / max(peaks) * 100))

    print()
    if bad:
        print('结果: %d 个驼峰镜，需改稿（见内核 §三十五）' % bad)
        return 1
    print('结果: 无驼峰镜')
    return 0


if __name__ == '__main__':
    sys.exit(main())
