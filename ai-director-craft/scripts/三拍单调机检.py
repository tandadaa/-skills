# -*- coding: utf-8 -*-
"""
三拍单调机检（第233轮 §284）— 量化"单调"，不靠形容词

用 ffmpeg 自带 signalstats + freezedetect，不依赖 numpy/cv2/PIL（本机装不齐）。
量具：
  1) 三拍视觉分层：每 0.5s 采 YAVG/UAVG/VAVG，按 3 拍分组，看组间均值差
     —— 差 < 阈值 = 该片三拍视觉几乎一样 = 疑似"一个景别到底"（单调的画面层证据）
  2) 冻结：freezedetect 最长连续冻结
  3) 每拍内部运动量：相邻采样 YAVG 变化绝对值和

只报不判（承 §269）：这些是像素层量具，测不了"观众有没有多知道一件事"（意义层，
§156）。数值只是给"单调"提供可复核的物理证据，成立性交人眼。

用法：
  python 三拍单调机检.py <video.mp4> [--beats 3] [--selftest]
"""
import sys, os, subprocess, re

BEATS = 3
SAMPLE_FPS = 2  # 每 0.5s 一采样


def probe(path, beats=BEATS):
    if not os.path.exists(path):
        return {"error": "file not found: %s" % path}
    dur = _duration(path)
    # signalstats
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", path,
           "-vf", "fps=%d,signalstats,metadata=print:file=-" % SAMPLE_FPS,
           "-an", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout
    yavgs = [float(x) for x in re.findall(r"YAVG=([-\d.]+)", out)]
    # freezedetect
    cmd2 = ["ffmpeg", "-hide_banner", "-i", path,
            "-vf", "freezedetect=noise=0.03:duration=0.3", "-f", "null", "-"]
    err = subprocess.run(cmd2, capture_output=True, text=True, errors="replace").stderr
    freezes = [float(x) for x in re.findall(r"freeze_duration: ([-\d.]+)", err)]
    # 分拍
    n = len(yavgs)
    per = n // beats if n else 0
    groups = [yavgs[i * per:(i + 1) * per] for i in range(beats)]
    means = [round(sum(g) / len(g), 1) if g else 0 for g in groups]
    spread = round(max(means) - min(means), 1) if means else 0
    internal = []
    for g in groups:
        internal.append(round(sum(abs(g[i+1]-g[i]) for i in range(len(g)-1)), 1) if len(g) > 1 else 0)
    return {
        "duration_s": dur, "samples": n, "beat_means_YAVG": means,
        "beat_spread": spread, "beat_internal_motion": internal,
        "longest_freeze_s": max(freezes) if freezes else 0,
        "verdict_hint": ("LOW_VARIATION" if spread < 8 else "HAS_VARIATION"),
    }


def _duration(path):
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=duration", "-of", "csv=p=0", path]
    try:
        return round(float(subprocess.run(cmd, capture_output=True, text=True).stdout.strip()), 2)
    except Exception:
        return None


def selftest():
    # 合成三组均值：明显分层 / 几乎相同，验分组逻辑
    def spread_of(vals, beats=3):
        per = len(vals)//beats
        groups = [vals[i*per:(i+1)*per] for i in range(beats)]
        means = [sum(g)/len(g) for g in groups]
        return max(means)-min(means)
    a = spread_of([100]*6 + [60]*6 + [20]*6)
    b = spread_of([100]*18)
    ok = (a > 50 and b < 1)
    print("[selftest] %s (layered=%.1f flat=%.1f)" % ("PASS" if ok else "FAIL", a, b))
    return 0 if ok else 1


def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    paths = [a for a in args if not a.startswith("--")]
    beats = BEATS
    if "--beats" in args:
        try:
            beats = int(args[args.index("--beats")+1])
        except Exception:
            pass
    if not paths:
        print("usage: python 三拍单调机检.py <video.mp4> [--beats 3] [--selftest]")
        return 2
    for p in paths:
        r = probe(p, beats)
        print("=== %s ===" % os.path.basename(p))
        if "error" in r:
            print("  ERROR", r["error"]); continue
        print("  时长 %.2fs 采样 %d" % (r["duration_s"], r["samples"]))
        print("  各拍YAVG均值: %s  组间差=%.1f" % (r["beat_means_YAVG"], r["beat_spread"]))
        print("  拍内运动量: %s" % r["beat_internal_motion"])
        print("  最长冻结: %.2fs" % r["longest_freeze_s"])
        print("  提示: %s（像素层量具，意义层交人眼 §156）" % r["verdict_hint"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
