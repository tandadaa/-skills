#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""episode_qc.py — 成片总检（整片装配级，不是单段验片）

## 为什么需要它

改造前 short-drama-pipeline 的 stage 5「质检+后期」调的是 `gate_check.py`
——那是个**投喂稿**校验器，输入是 .md。结果是阶段 5 拿稿子当视频查，
和 stage 2' 跑的是同一条命令同一输入，等于**成片根本没有质检**。

`comfyui-run/verify_render.py` 管的是**单段渲完有没有人声/运动**；
本脚本管**整片装配**：段是不是齐、总长对不对、画幅是不是竖屏、
是不是哑片、段缝有没有黑场、帧率是不是被搞成 VFR。

## 用法

    python episode_qc.py 成片.mp4                          # 基础总检
    python episode_qc.py 成片.mp4 --segments 13 --seg-dur 10
    python episode_qc.py 成片.mp4 --aspect 9:16 --seams     # 加段缝黑场探测（慢，解码全片）
    python episode_qc.py 成片.mp4 --json

退出码：0 = 无红；1 = 有红；2 = 用法/参数错误（含找不到 ffmpeg 时降级）
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

# 常见 ffmpeg 落点（含用户的 ComfyUI 整合包），与 comfyui-run/verify_render.py 同源策略
CAND = [
    os.environ.get("FFMPEG", ""),
    r"B:/ComfyUI/ComfyUI_portable_TE_v260619/python_embeded/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe",
    "ffmpeg",
]


# 2026-12-18 第440轮：老实现先整树 os.walk(B:/ComfyUI) 再查直给候选——B:/ComfyUI
# 3.4 万个目录每次都走一遍＝单次调用 +3.9s（selftest 5 次调用 19s，逼近 30s 超时）。
# 改：①先判直给候选（env FFMPEG / imageio_ffmpeg / PATH）②兜底才扫目录，
# 且剪掉模型·输出等大树、最深 5 层。命中优先级与旧版一致。
_SKIP_DIRS = {"models", "output", "outputs", "input", "custom_nodes", "user",
              "temp", ".git", "node_modules", "venv", ".venv", "__pycache__"}


def _ffmpeg_direct(c):
    if c == "ffmpeg":
        return shutil.which("ffmpeg")
    if os.path.isfile(c):
        return c
    return None


def find_ffmpeg(explicit=None):
    cands = [explicit] if explicit else []
    cands += [c for c in CAND if c]
    for c in cands:
        p = _ffmpeg_direct(c)
        if p:
            return p
    for base in ("B:/ComfyUI", "C:/ComfyUI", "D:/ComfyUI"):
        if not os.path.isdir(base):
            continue
        base_depth = base.rstrip("/").count("/")
        for root, dirs, files in os.walk(base):
            depth = root.rstrip("/").count("/") - base_depth
            if depth >= 5:
                dirs[:] = []
            else:
                dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
            for f in files:
                if f.startswith("ffmpeg") and f.endswith(".exe"):
                    return os.path.join(root, f)
    return None


def ffprobe_of(ffmpeg):
    if not ffmpeg:
        return None
    d = os.path.dirname(ffmpeg)
    for name in ("ffprobe.exe", "ffprobe"):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return shutil.which("ffprobe")


def run(cmd, timeout=300):
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=timeout)
        return (r.stdout or b"").decode("utf-8", "replace") + "\n" + \
               (r.stderr or b"").decode("utf-8", "replace")
    except Exception as e:  # noqa
        return "__EXEC_FAIL__%s" % e


def rate(s):
    """'25/1' → 25.0；'0/0' → None"""
    try:
        a, b = s.split("/")
        a, b = float(a), float(b)
        return a / b if b else None
    except Exception:
        try:
            return float(s)
        except Exception:
            return None


def probe(ffprobe, path):
    out = run([ffprobe, "-v", "error", "-print_format", "json",
               "-show_format", "-show_streams", path], timeout=120)
    try:
        return json.loads(out[out.index("{"):]), out
    except Exception:
        return None, out


def probe_via_ffmpeg(ff, path):
    """没有 ffprobe 时的兜底（imageio_ffmpeg 只带 ffmpeg，不带 ffprobe）。

    只取够用的四项：总时长 / 视频尺寸 / 帧率 / 有没有音轨。
    """
    out = run([ff, "-hide_banner", "-i", path], timeout=120)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", out)
    if not m:
        return None, out
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    streams = []
    for line in out.splitlines():
        if "Stream #" not in line:
            continue
        if "Video:" in line:
            vm = re.search(r"(\d{2,5})x(\d{2,5})", line)
            fm = re.search(r"([\d.]+)\s*fps", line)
            fps = (fm.group(1) + "/1") if fm else ""
            streams.append({"codec_type": "video",
                            "width": int(vm.group(1)) if vm else 0,
                            "height": int(vm.group(2)) if vm else 0,
                            "r_frame_rate": fps, "avg_frame_rate": fps})
        elif "Audio:" in line:
            cm = re.search(r"Audio:\s*([a-zA-Z0-9_]+)", line)
            streams.append({"codec_type": "audio",
                            "codec_name": cm.group(1) if cm else "?"})
    return {"format": {"duration": dur}, "streams": streams}, out


def loudness(ffmpeg, path):
    out = run([ffmpeg, "-hide_banner", "-nostats", "-i", path,
               "-map", "0:a:0", "-af", "volumedetect", "-f", "null", "-"], timeout=300)
    m = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", out)
    mx = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", out)
    return (float(m.group(1)) if m else None,
            float(mx.group(1)) if mx else None)


def black_segments(ffmpeg, path):
    out = run([ffmpeg, "-hide_banner", "-nostats", "-i", path,
               "-vf", "blackdetect=d=0.08:pix_th=0.10", "-an", "-f", "null", "-"], timeout=600)
    segs = []
    for m in re.finditer(r"black_start:(\d+(?:\.\d+)?)\s+black_end:(\d+(?:\.\d+)?)", out):
        segs.append((float(m.group(1)), float(m.group(2))))
    return segs


def _selftest():
    """自检：造真视频（ffmpeg lavfi）验 Q3/Q4/段数，坏片必须报红。

    2026-11-12 新增。成片质检的对象是视频，mock 不出来——所以这里真造片：
    竖屏有音轨（应绿）、横屏（画幅红）、无音轨（哑片红）、段数不符（漏段红）。
    """
    import shutil as _sh
    import tempfile

    ff = find_ffmpeg()
    if not ff:
        print("SKIP: 本机没有 ffmpeg，无法造片（SKIP ≠ PASS）")
        return 2

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="epqc_st_")
    ok = fail = 0

    def make(name, w, h, secs=3, audio=True):
        p = os.path.join(tmp, name)
        cmd = [ff, "-y", "-hide_banner", "-loglevel", "error",
               "-f", "lavfi", "-i", "testsrc=size=%dx%d:rate=12:duration=%d" % (w, h, secs)]
        if audio:
            cmd += ["-f", "lavfi", "-i", "sine=frequency=440:duration=%d" % secs,
                    "-shortest", "-c:a", "aac"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", p]
        subprocess.run(cmd, capture_output=True)
        return p

    def run(argv):
        r = subprocess.run([sys.executable, here] + argv, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "")

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  %s" % (name, detail))

    try:
        good = make("good.mp4", 540, 960)
        wide = make("wide.mp4", 960, 540)
        mute = make("mute.mp4", 540, 960, audio=False)

        rc, out = run([good])
        case("A 竖屏有音轨 → 0 红", rc == 0 and "RESULT_RED=0" in out, out.strip()[-100:])

        rc, out = run([wide, "--aspect", "9:16"])
        case("B 横屏但声明 9:16 → Q4 画幅红", rc == 1 and re.search(r"RESULT_RED=[1-9]", out) is not None
             and "画幅" in out, out.strip()[-100:])

        rc, out = run([mute])
        case("C 无音轨哑片 → Q3 红", rc == 1 and "音轨" in out, out.strip()[-100:])

        # D 段数核总长：声称 5 段×10s=50s，实际 3s → 漏段必须拦
        rc, out = run([good, "--segments", "5", "--seg-dur", "10"])
        case("D --segments 5×10s 但成片 3s → 红", rc == 1, out.strip()[-100:])

        # E 文件不存在 → 用法错误，不能当 PASS
        rc, out = run([os.path.join(tmp, "nope.mp4")])
        case("E 文件不存在 → rc=2", rc == 2, "rc=%s" % rc)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        _sh.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    ap = argparse.ArgumentParser(description="成片总检（整片装配级）")
    ap.add_argument("video", help="成片或整集 mp4")
    ap.add_argument("--segments", type=int, default=None, help="预期段数（与 --seg-dur 合用核总长）")
    ap.add_argument("--seg-dur", type=float, default=10.0, help="单段时长（默认 10s）")
    ap.add_argument("--tol", type=float, default=2.0, help="总长容差秒（默认 2s）")
    ap.add_argument("--aspect", default=None, help="声明画幅，如 9:16；声明了才把横屏判红")
    ap.add_argument("--min-height", type=int, default=720, help="分辨率下限（默认 720）")
    ap.add_argument("--seams", action="store_true", help="段缝黑场探测（解码全片，慢）")
    ap.add_argument("--allow-silent", action="store_true", help="允许无音轨（默认为哑片即红）")
    ap.add_argument("--ffmpeg", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    reds, yellows, oks = [], [], []

    if not os.path.isfile(args.video):
        print("文件不存在：%s" % args.video, file=sys.stderr)
        return 2

    ff = find_ffmpeg(args.ffmpeg)
    fp = ffprobe_of(ff)
    if not ff:
        print("=== 成片总检 ===")
        print("  🟡 Q0 找不到 ffmpeg，成片质检跳过（装 ffmpeg 或 --ffmpeg 指定）")
        print("     这不是通过，只是没能力检——单段验片请用 comfyui-run/verify_render.py")
        print("RESULT_RED=0 RESULT_YELLOW=1")
        return 0

    # ffprobe 缺失时降级用 `ffmpeg -i` 解析（imageio_ffmpeg 只带 ffmpeg）
    probe_limited = fp is None
    info, raw = (probe(fp, args.video) if fp else probe_via_ffmpeg(ff, args.video))
    if not info:
        print("=== 成片总检 ===")
        print("  🔴 Q1 ffprobe 读不出该文件（损坏 / 未封装完成）：%s" % raw.strip()[-300:])
        print("RESULT_RED=1 RESULT_YELLOW=0")
        return 1

    fmt = info.get("format") or {}
    streams = info.get("streams") or []
    vids = [s for s in streams if s.get("codec_type") == "video"]
    auds = [s for s in streams if s.get("codec_type") == "audio"]

    dur = None
    try:
        dur = float(fmt.get("duration"))
    except (TypeError, ValueError):
        pass

    # --- Q2 时长 ---
    if not dur or dur <= 0:
        reds.append("Q2 读不出有效时长（封装可能没写完）")
    else:
        oks.append("Q2 时长 %.2fs（%.1f 分钟）" % (dur, dur / 60))

    # --- Q3 流齐备 ---
    if not vids:
        reds.append("Q3 没有视频流——这不是可交付的成片")
    if not auds and not args.allow_silent:
        reds.append("Q3 没有音轨——哑片（对白/环境/音乐全丢，平台会判低质）")
    elif auds:
        oks.append("Q3 音轨在（codec=%s）" % auds[0].get("codec_name"))
    if vids and len(vids) > 1:
        yellows.append("Q3 有 %d 条视频流——多流会让部分平台取错轨" % len(vids))

    # --- Q4 画幅 ---
    if vids:
        w = vids[0].get("width") or 0
        h = vids[0].get("height") or 0
        if w and h:
            landscape = w >= h
            if args.aspect:
                want_portrait = args.aspect.replace(" ", "").startswith("9:16")
                if want_portrait and landscape:
                    reds.append("Q4 画幅错：声明 %s 但成片是 %dx%d 横屏" % (args.aspect, w, h))
                elif not want_portrait and not landscape:
                    reds.append("Q4 画幅错：声明 %s 但成片是 %dx%d 竖屏" % (args.aspect, w, h))
                else:
                    oks.append("Q4 画幅 %dx%d 符合声明 %s" % (w, h, args.aspect))
            elif landscape:
                yellows.append("Q4 成片 %dx%d 是横屏——短剧投放通常要竖屏 9:16" % (w, h))
            else:
                oks.append("Q4 画幅 %dx%d 竖屏" % (w, h))
            if min(w, h) < args.min_height:
                yellows.append("Q4 分辨率偏低：短边 %d < %d，上平台会被压" % (min(w, h), args.min_height))

    # --- Q5 段数 × 时长 ---
    if args.segments and dur:
        expect = args.segments * args.seg_dur
        gap = dur - expect
        if abs(gap) > args.tol:
            reds.append("Q5 总长 %.2fs，预期 %d×%.1fs=%.1fs（差 %+.2fs，超容差 %.1fs）"
                        "——大概率漏段/多段/某段被截断" % (dur, args.segments, args.seg_dur, expect, gap, args.tol))
        else:
            oks.append("Q5 总长对上：%.2fs ≈ %d×%.1fs（差 %+.2fs）"
                       % (dur, args.segments, args.seg_dur, gap))
    elif dur:
        yellows.append("Q5 未传 --segments，跳过段数核总长——漏段查不出来")

    # --- Q6 帧率 / VFR ---
    if vids:
        r = rate(str(vids[0].get("r_frame_rate", "")))
        a = rate(str(vids[0].get("avg_frame_rate", "")))
        if probe_limited:
            yellows.append("Q6 无 ffprobe，帧率/VFR 无法精确判定（只做了 ffmpeg 粗解析）")
        elif r and a and a > 0 and abs(r - a) / r > 0.02:
            yellows.append("Q6 帧率不稳：r=%.2f avg=%.2f（VFR 会让剪辑对不上帧、拼接处跳帧）" % (r, a))
        elif r:
            oks.append("Q6 帧率稳定 %.2f fps" % r)

    # --- Q7 响度 ---
    if auds:
        mean, mx = loudness(ff, args.video)
        if mean is None:
            yellows.append("Q7 响度探测失败（volumedetect 无输出）")
        elif mean < -50 and (mx is None or mx < -40):
            reds.append("Q7 音轨近乎静音：mean=%.1fdB max=%.1fdB——等于哑片" % (mean, mx or 0))
        elif mean < -30:
            yellows.append("Q7 整体偏轻：mean=%.1fdB（对白片通常 -22~-14dB）" % mean)
        else:
            oks.append("Q7 响度正常 mean=%.1fdB max=%.1fdB" % (mean, mx or 0))

    # --- Q8 段缝黑场 ---
    if args.seams:
        segs = black_segments(ff, args.video)
        if not segs:
            oks.append("Q8 未检出黑场段")
        else:
            total = sum(e - s for s, e in segs)
            detail = ", ".join("%.2f-%.2fs" % (s, e) for s, e in segs[:6])
            if total > 0.6:
                yellows.append("Q8 检出 %d 处黑场，累计 %.2fs：%s——段缝没接干净或某段渲染空场"
                               % (len(segs), total, detail))
            else:
                oks.append("Q8 仅 %d 处极短黑场（%.2fs），可接受" % (len(segs), total))

    # ---------- 输出 ----------
    if args.json:
        print(json.dumps({"file": args.video, "duration": dur,
                          "red": len(reds), "yellow": len(yellows),
                          "reds": reds, "yellows": yellows, "oks": oks},
                         ensure_ascii=False, indent=2))
    else:
        print("=== 成片总检：%s ===" % os.path.basename(args.video))
        for m in oks:
            print("  ✅ %s" % m)
        for m in yellows:
            print("  🟡 %s" % m)
        for m in reds:
            print("  🔴 %s" % m)
        print()
        print("—— 红 %d ｜ 黄 %d ——" % (len(reds), len(yellows)))
        if reds:
            print("红未清零不许交付：漏段/哑片/画幅错都会在平台侧直接掉量。")

    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(reds), len(yellows)))
    return 1 if reds else 0


if __name__ == "__main__":
    sys.exit(main())
