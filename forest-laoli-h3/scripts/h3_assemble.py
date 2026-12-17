#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
h3_assemble.py —— H3 分段成片：多段 mp4 拼接 + 从投喂稿生成精准 SRT

为什么不用剪映「识别字幕」：
  AI 短剧的人名、门派、术语 ASR 必错，而投喂稿里的 <d>[Chinese] …</d> 是准确原文。
  本脚本按每段 mp4 的**真实时长**累加偏移（不读稿子里声称的 seconds），
  所以字幕和画面对齐，进剪映后基本不用校时。

用法:
  python h3_assemble.py 稿子.md --dir ./段视频
  python h3_assemble.py 稿子.md --dir ./段视频 --out 第01集.mp4
  python h3_assemble.py 稿子.md --dir ./段视频 --dry-run      # 只看时间轴，不拼不写

参数:
  稿子.md        多段合稿（每段以 `## 标题` 开头）或单段稿（无 `##`）
  --dir          放分段 mp4 的目录，按文件名自然排序后与稿子段序一一对应
  --out          输出视频路径，默认 <dir 的上级>/成片.mp4，同名 .srt 一起产出
  --aspect       9:16（默认）/ 16:9，只在需要重编码时决定画布
  --fps          目标帧率，默认 30
  --dry-run      只解析并打印时间轴，不拼接、不写文件
  --no-srt       只拼视频，不生成字幕

退出码: 0 成功 / 1 执行失败 / 2 输入问题
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# 画布尺寸
CANVAS = {"9:16": (1080, 1920), "16:9": (1920, 1080)}

SHOT_RE = re.compile(r"^\[Shot\s+(\d+)\](?:\s+At\s+(\d{2}):(\d{2})\.(\d{3}),)?", re.M)
DIALOG_RE = re.compile(r"<d>(?:\[[^\]]*\]\s*)?(.*?)</d>", re.S)


# ---------------------------------------------------------------- ffmpeg

def find_ffmpeg():
    """优先用 imageio_ffmpeg 自带的二进制，找不到再退回 PATH。"""
    try:
        import imageio_ffmpeg
        p = imageio_ffmpeg.get_ffmpeg_exe()
        if p and os.path.exists(p):
            return p
    except Exception:
        pass
    return shutil.which("ffmpeg") or "ffmpeg"


def run(cmd, quiet=True):
    p = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if p.returncode != 0:
        tail = "\n".join((p.stderr or "").strip().splitlines()[-6:])
        raise RuntimeError(f"ffmpeg 失败（{p.returncode}）:\n{tail}")
    return p


def probe(ff, path):
    """读时长/分辨率/帧率/有无音轨。ffmpeg 没有 ffprobe，用 -i 的 stderr 解析。"""
    p = subprocess.run([ff, "-hide_banner", "-i", str(path)],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    s = p.stderr or ""
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", s)
    if not m:
        raise RuntimeError(f"读不出时长: {path}")
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    v = re.search(r"Video:\s*([\w-]+).*?(\d{2,5})x(\d{2,5})", s)
    if not v:
        raise RuntimeError(f"没有视频流: {path}")
    fps_m = re.search(r"([\d.]+)\s+fps", s)
    has_audio = "Audio:" in s
    # 音频参数不一致时 -c copy 会把时长拉长（实测 44100 mono 混 48000 stereo 多出 5s），
    # 所以采样率和声道也要验。
    asr = int(re.search(r"(\d+)\s*Hz", s).group(1)) if has_audio else 0
    ach = 2 if re.search(r"stereo", s) else 1
    return {
        "path": str(path),
        "duration": dur,
        "codec": v.group(1),
        "w": int(v.group(2)),
        "h": int(v.group(3)),
        "fps": float(fps_m.group(1)) if fps_m else 0.0,
        "audio": has_audio,
        "asr": asr,
        "ach": ach,
    }


# ---------------------------------------------------------------- 稿子解析

def parse_script(text):
    """返回 [{title, shots:[{at, lines:[...]}]}]。

    段 = `## ` 开头的标题；没有标题就是单段。段内按 [Shot N] 切，
    `At 00:04.000` 缺省为 0（首镜按规矩无时间戳）。
    """
    text = text.replace("\r\n", "\n")
    heads = list(re.finditer(r"^##\s+(.+?)\s*$", text, re.M))
    segs = []
    if heads:
        for i, h in enumerate(heads):
            body = text[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(text)]
            segs.append({"title": h.group(1).strip(), "body": body})
    else:
        segs.append({"title": Path("稿子").stem, "body": text})

    out = []
    for seg in segs:
        body = seg["body"]
        # 只在 detailed_description 里找镜头；没有该字段就整段找
        m = re.search(r"^detailed_description\s*$", body, re.M)
        scope = body[m.end():] if m else body
        marks = list(SHOT_RE.finditer(scope))
        shots = []
        for j, mk in enumerate(marks):
            at = 0.0
            if mk.group(2):
                # H3 镜行时间戳是「分:秒.毫秒」（At 00:04.000 = 第 4 秒），
                # 不是「时:分:秒」——按后者解析会把 4s 算成 240s。
                at = (int(mk.group(2)) * 60 + int(mk.group(3))
                      + float(mk.group(4)) / 1000)
            end = marks[j + 1].start() if j + 1 < len(marks) else len(scope)
            chunk = scope[mk.end(): end]
            lines = [re.sub(r"\s+", " ", x).strip() for x in DIALOG_RE.findall(chunk)]
            lines = [x for x in lines if x]
            shots.append({"at": at, "lines": lines})
        if not any(s["lines"] for s in shots):
            # 没有台词也要保留段，保证段序与视频一一对应
            pass
        out.append({"title": seg["title"], "shots": shots})
    return out


# ---------------------------------------------------------------- SRT

def srt_time(t):
    if t < 0:
        t = 0
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_srt(segments, durations, lead=0.05, tail=0.10, min_len=0.60):
    """按「段偏移 + 镜内比例」生成条目。末镜结束取该段视频真实时长。"""
    entries = []
    offset = 0.0
    for seg, dur in zip(segments, durations):
        shots = seg["shots"]
        for j, sh in enumerate(shots):
            start = sh["at"]
            end = shots[j + 1]["at"] if j + 1 < len(shots) else dur
            if end <= start:
                end = min(start + 0.5, dur)
            lines = sh["lines"]
            if not lines:
                continue
            # 字幕别贴着切点：头后挪一点、尾前收一点
            s0 = start + lead
            e0 = max(end - tail, s0 + 0.2)
            if len(lines) == 1:
                entries.append((offset + s0, offset + e0, lines[0]))
            else:
                total = sum(len(x) for x in lines) or 1
                t = s0
                span = e0 - s0
                for ln in lines:
                    d = span * len(ln) / total
                    entries.append((offset + t, offset + t + d, ln))
                    t += d
        offset += dur

    # 单条太短会被平台吞掉，向后借一点（不越过下一条）
    fixed = []
    for i, (s, e, txt) in enumerate(entries):
        nxt = entries[i + 1][0] if i + 1 < len(entries) else e
        if e - s < min_len:
            e = min(s + min_len, max(nxt - 0.02, s + 0.2))
        fixed.append((s, e, txt))

    blocks = []
    for i, (s, e, txt) in enumerate(fixed, 1):
        blocks.append(f"{i}\n{srt_time(s)} --> {srt_time(e)}\n{txt}\n")
    return "\n".join(blocks), len(fixed)


# ---------------------------------------------------------------- 拼接

def natural_key(p):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", p.name)]


def needs_normalize(info, target_w, target_h, target_fps, ref=None):
    if info["codec"] not in ("h264", "avc1"):
        return True
    if (info["w"], info["h"]) != (target_w, target_h):
        return True
    if not info["audio"]:
        return True
    if info["fps"] and abs(info["fps"] - target_fps) > 0.05:
        return True
    # 以第一段为基准，音频参数必须全对齐，否则 copy 拼接会拉长时长
    if ref is not None:
        if info["asr"] != ref["asr"] or info["ach"] != ref["ach"]:
            return True
    return False


def normalize(ff, src, dst, w, h, fps):
    """统一到目标画布：等比缩放 + 黑边补足 + 统一帧率 + 缺音轨补静音。"""
    info = probe(ff, src)
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
          f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,fps={fps},setsar=1")
    cmd = [ff, "-y", "-i", str(src)]
    if not info["audio"]:
        # 静音源必须给死时长，否则无限流会把成片拉长（实测多出 5s）
        cmd += ["-f", "lavfi", "-i",
                f"anullsrc=channel_layout=stereo:sample_rate=48000:d={info['duration'] + 1:.3f}"]
    cmd += ["-map", "0:v:0", "-map", "0:a:0" if info["audio"] else "1:a:0"]
    cmd += ["-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-ar", "48000", "-ac", "2",
            "-t", f"{info['duration']:.3f}", "-shortest", str(dst)]
    run(cmd)


def concat_copy(ff, clips, out):
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                     encoding="utf-8", newline="\n") as f:
        for c in clips:
            # concat demuxer 的路径分隔符统一用 /
            f.write("file '" + Path(c).as_posix().replace("'", r"'\''") + "'\n")
        listfile = f.name
    try:
        run([ff, "-y", "-f", "concat", "-safe", "0", "-i", listfile,
             "-c", "copy", "-movflags", "+faststart", str(out)])
    finally:
        os.unlink(listfile)


def assemble(ff, clips, out, aspect, fps):
    """参数全一致 → 无损直拼；有任何一段不一致 → 全部标准化再拼。

    注意是「全部」：copy 段与重编码段混拼时，音频参数不同会让成片被拉长，
    所以一旦要动就全动，不为省一次编码留隐患。
    """
    w, h = CANVAS[aspect]
    infos = [probe(ff, c) for c in clips]
    ref = infos[0]
    bad = [i for i in infos if needs_normalize(i, w, h, fps, ref)]
    if not bad:
        print(f"  参数一致（{ref['w']}x{ref['h']} @ {ref['fps']:g}fps，"
              f"{ref['asr']}Hz/{'立体声' if ref['ach'] == 2 else '单声道'}）→ 无损直拼，不重新编码")
        concat_copy(ff, clips, out)
        return "copy"

    print(f"  {len(bad)}/{len(clips)} 段参数不一致 → 全部统一到 {w}x{h} @ {fps:g}fps "
          f"48kHz 立体声后拼接")
    tmpdir = Path(tempfile.mkdtemp(prefix="h3asm_"))
    try:
        norm = []
        for i, c in enumerate(clips, 1):
            dst = tmpdir / f"n{i:02d}.mp4"
            print(f"    标准化 {Path(c).name} …")
            normalize(ff, c, dst, w, h, fps)
            norm.append(str(dst))
        concat_copy(ff, norm, out)
        return "reencode"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="H3 分段成片：拼接 + 精准 SRT")
    ap.add_argument("script", help="投喂稿 .md（多段合稿或单段）")
    ap.add_argument("--dir", required=True, help="分段 mp4 所在目录")
    ap.add_argument("--out", help="输出视频路径")
    ap.add_argument("--aspect", default="9:16", choices=["9:16", "16:9"])
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--dry-run", action="store_true", help="只打印时间轴")
    ap.add_argument("--no-srt", action="store_true", help="不生成字幕")
    args = ap.parse_args()

    sp = Path(args.script)
    if not sp.is_file():
        print(f"[错] 稿子不存在: {sp}"); return 2
    d = Path(args.dir)
    if not d.is_dir():
        print(f"[错] 视频目录不存在: {d}"); return 2

    clips = sorted([p for p in d.iterdir()
                    if p.suffix.lower() in (".mp4", ".mov", ".mkv")], key=natural_key)
    if not clips:
        print(f"[错] {d} 里没有 mp4"); return 2

    segments = parse_script(sp.read_text(encoding="utf-8", errors="replace"))
    if len(segments) != len(clips):
        print(f"[错] 段数对不上：稿子 {len(segments)} 段，视频 {len(clips)} 个")
        print("     稿子段序 / 视频文件：")
        for i in range(max(len(segments), len(clips))):
            a = segments[i]["title"] if i < len(segments) else "—"
            b = clips[i].name if i < len(clips) else "—"
            print(f"       {i+1}. {a:<28} {b}")
        return 2

    ff = find_ffmpeg()
    try:
        probe(ff, clips[0])
    except Exception as e:
        print(f"[错] ffmpeg 不可用：{e}"); return 1

    print(f"\n稿子 {sp.name}：{len(segments)} 段 / 视频 {len(clips)} 个\n")
    print(f"{'#':<3}{'段标题':<26}{'视频':<22}{'时长':>7}{'累计起点':>10}")
    print("-" * 70)
    durations, offset = [], 0.0
    for i, (seg, c) in enumerate(zip(segments, clips), 1):
        info = probe(ff, c)
        durations.append(info["duration"])
        print(f"{i:<3}{seg['title'][:24]:<26}{c.name[:20]:<22}"
              f"{info['duration']:>6.2f}s{offset:>9.2f}s")
        offset += info["duration"]
    print("-" * 70)
    print(f"整片时长 {offset:.2f}s，镜头 {sum(len(s['shots']) for s in segments)} 个，"
          f"台词 {sum(len(sh['lines']) for s in segments for sh in s['shots'])} 条\n")

    srt_text, n_sub = build_srt(segments, durations)
    print(f"字幕 {n_sub} 条：")
    for line in srt_text.strip().split("\n\n")[:3]:
        print("  " + line.replace("\n", " | "))
    if n_sub > 3:
        print(f"  … 其余 {n_sub - 3} 条")
    print()

    if args.dry_run:
        print("[dry-run] 未拼接、未写文件")
        return 0

    out = Path(args.out) if args.out else d.parent / "成片.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    print(f"拼接 → {out}")
    try:
        mode = assemble(ff, [str(c) for c in clips], out, args.aspect, args.fps)
    except Exception as e:
        print(f"[错] 拼接失败：{e}"); return 1
    print(f"  完成（{mode}），{out.stat().st_size / 1024 / 1024:.1f} MB")

    if not args.no_srt:
        srt_path = out.with_suffix(".srt")
        srt_path.write_text(srt_text, encoding="utf-8-sig")
        print(f"字幕 → {srt_path}")
    print("\n下一步：把成片 mp4 + srt 一起拖进剪映，字幕轨会自动对齐。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
