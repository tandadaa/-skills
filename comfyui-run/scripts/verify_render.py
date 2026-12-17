#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_render.py — 渲后验片：一眼看出"这段到底有没有人声 / 有没有事件"

背景（2026-10-28 实证）：
  生成的 01-01 是 10s 静默广角巡场，画面里"两个太静的人"渲不出来，
  音频只有环境声（mean -37.4dB），转录为空 —— 但文本机检 0红0黄。
  说明：文本 gate 验不了成片。渲完必须验片。

本脚本用 ffmpeg 只读探测，不依赖 numpy/PIL：
  1) 时长 / 分辨率 / 帧率 / 有无音轨
  2) 音量均值/峰值 + 静音占比（silencedetect）
  3) 语音频带(300-3400Hz)能量 vs 全频 → 粗判"有无人声"
  4) 画面运动量（tblend=difference + signalstats YAVG）→ 判"静态长镜/有事件"
  5) 抽 N 帧到输出目录，供人眼复核
输出：人读报告 + 可选 JSON。退出码 0=通过, 1=有预警, 2=用法/环境错误。

用法:
  python3 verify_render.py <video.mp4> [--frames 6] [--out DIR] [--json report.json]
"""
import os, re, sys, json, glob, argparse, subprocess

FFMPEG_KNOWN = [
    r'B:/ComfyUI/ComfyUI_portable_TE_v260619/python_embeded/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe',
]


def find_ffmpeg(explicit=None):
    cands = [explicit, os.environ.get('FFMPEG')] + FFMPEG_KNOWN
    for base in (r'B:/ComfyUI', r'C:/ComfyUI'):
        cands += glob.glob(base + '/*/python_embeded/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg*.exe')
    cands.append('ffmpeg')
    for c in cands:
        if not c:
            continue
        if c == 'ffmpeg' or os.path.exists(c):
            return c
    return None


def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout.decode('utf-8', 'ignore'), p.stderr.decode('utf-8', 'ignore')


def probe(ff, path):
    _, _, err = run([ff, '-hide_banner', '-i', path])
    out = {'duration': None, 'width': None, 'height': None, 'fps': None, 'has_audio': False}
    m = re.search(r'Duration:\s*(\d+):(\d+):(\d+\.\d+)', err)
    if m:
        h, mi, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
        out['duration'] = round(h * 3600 + mi * 60 + s, 2)
    m = re.search(r'Video:.*?(\d{2,5})x(\d{2,5})', err)
    if m:
        out['width'], out['height'] = int(m.group(1)), int(m.group(2))
    m = re.search(r'(\d+(?:\.\d+)?)\s*fps', err)
    if m:
        out['fps'] = float(m.group(1))
    out['has_audio'] = bool(re.search(r'Stream #\d+:\d+.*Audio:', err))
    return out


def volumedetect(ff, path, extra_filter=None):
    af = (extra_filter + ',') if extra_filter else ''
    _, _, err = run([ff, '-hide_banner', '-i', path, '-af', af + 'volumedetect', '-f', 'null', '-'])
    mean = mx = None
    m = re.search(r'mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB', err)
    if m:
        mean = float(m.group(1))
    m = re.search(r'max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB', err)
    if m:
        mx = float(m.group(1))
    return mean, mx


def silence(ff, path, noise='-30dB', dur=0.5):
    _, _, err = run([ff, '-hide_banner', '-i', path,
                     '-af', f'silencedetect=noise={noise}:d={dur}', '-f', 'null', '-'])
    starts = [float(x) for x in re.findall(r'silence_start:\s*(-?\d+(?:\.\d+)?)', err)]
    durs = [float(x) for x in re.findall(r'silence_duration:\s*(-?\d+(?:\.\d+)?)', err)]
    return {'silence_total': round(sum(durs), 2), 'silence_max': round(max(durs), 2) if durs else 0.0,
            'silence_count': len(durs)}


def motion(ff, path, fps=2):
    # 帧差(0-255)：越大运动越多。用 signalstats 的 YAVG 读每帧平均差
    _, _, err = run([ff, '-hide_banner', '-i', path, '-vf',
                     f'fps={fps},tblend=all_mode=difference,signalstats,'
                     'metadata=print:key=lavfi.signalstats.YAVG', '-f', 'null', '-'])
    vals = [float(x) for x in re.findall(r'lavfi\.signalstats\.YAVG=([\d.]+)', err)]
    if not vals:
        return {'motion_mean': None, 'motion_max': None, 'frames': 0}
    vals_sorted = sorted(vals)
    return {'motion_mean': round(sum(vals) / len(vals), 2),
            'motion_max': round(vals_sorted[-1], 2),
            'frames': len(vals)}


def extract_frames(ff, path, outdir, n=6):
    os.makedirs(outdir, exist_ok=True)
    for f in glob.glob(os.path.join(outdir, 'vr_*.jpg')):
        try:
            os.remove(f)
        except OSError:
            pass
    dur = probe(ff, path)['duration'] or 10.0
    if n <= 0 or dur <= 0:
        return []          # --frames 0 = 不抽帧；0 除会崩（2026-11-06 修）
    step = max(dur / n, 0.1)
    made = []
    for i in range(n):
        t = round(step * i + 0.05, 2)
        out = os.path.join(outdir, f'vr_{i+1:02d}.jpg')
        rc, _, _ = run([ff, '-hide_banner', '-loglevel', 'error', '-ss', str(t), '-i', path,
                        '-frames:v', '1', '-q:v', '3', out, '-y'])
        if rc == 0 and os.path.exists(out):
            made.append(out)
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--frames', type=int, default=6)
    ap.add_argument('--out', default=None)
    ap.add_argument('--json', default=None)
    ap.add_argument('--ffmpeg', default=None)
    a = ap.parse_args()

    ff = find_ffmpeg(a.ffmpeg)
    if not ff:
        print('找不到 ffmpeg：用 --ffmpeg 指定，或设置环境变量 FFMPEG'); return 2
    if not os.path.exists(a.video):
        print('文件不存在:', a.video); return 2

    p = probe(ff, a.video)
    rep = {'file': a.video, **p}

    if p['has_audio']:
        mean, mx = volumedetect(ff, a.video)
        s_mean, _ = volumedetect(ff, a.video, 'highpass=f=300,lowpass=f=3400')
        sil = silence(ff, a.video)
        rep.update({'mean_db': mean, 'max_db': mx, 'speech_band_db': s_mean, **sil})
        delta = None
        if mean is not None and s_mean is not None:
            delta = round(s_mean - mean, 1)
        rep['speech_delta_db'] = delta
        # 阈值按 2 个实测样本标定（00022 无对白 / 00024 有对白）：
        #   无对白: mean -37.4, max -18.3, silence 0s
        #   有对白: mean -31.8, max -12.1, silence 2.4s(max 1.26)
        # 语音带能量比区分不了（-4.9 vs -6.1），决定性是"峰值 + 换气停顿"。
        rep['speech_likely'] = bool(
            (mx is not None and mx > -15) or
            (mean is not None and mean > -35 and (rep.get('silence_max') or 0) >= 0.8)
        )
    else:
        rep.update({'speech_likely': False})

    if p['duration']:
        rep.update(motion(ff, a.video))

    outdir = a.out or os.path.join(os.path.dirname(os.path.abspath(a.video)), '_verify_frames')
    frames = extract_frames(ff, a.video, outdir, a.frames)
    rep['frames'] = frames

    # ---- 人读报告 ----
    print('=== 渲后验片 ===')
    print(f"文件: {a.video}")
    print(f"时长: {rep.get('duration')}s  分辨率: {rep.get('width')}x{rep.get('height')}  帧率: {rep.get('fps')}")
    print(f"音轨: {'有' if rep['has_audio'] else '无'}")
    warns = []
    if not rep['has_audio']:
        print('音量: —')
        warns.append('无音轨：绝对没有对白/声音')
    else:
        print(f"音量: mean {rep.get('mean_db')} dB / max {rep.get('max_db')} dB")
        print(f"静音: 共 {rep.get('silence_total')}s（最长 {rep.get('silence_max')}s）")
        print(f"语音带: {rep.get('speech_band_db')} dB（比全频 {rep.get('speech_delta_db')} dB）")
        print(f"→ 人声粗判: {'可能有人声' if rep.get('speech_likely') else '基本无人声（仅环境/音乐）'}"
              f"（粗判，最终以 ASR 转录为准）")
        if not rep.get('speech_likely'):
            warns.append('粗判无人声：短剧开场无对白=没人看（需转录确认）')
        if (rep.get('mean_db') or 0) < -35:
            warns.append(f"整体音量偏低({rep.get('mean_db')}dB)，人声可能被压")
    if rep.get('motion_mean') is not None:
        mm = rep['motion_mean']
        tag = '镜头有运动' if mm >= 5 else ('低运动' if mm >= 2 else '近乎静态长镜')
        print(f"画面运动量: {mm}（0-255，峰值 {rep.get('motion_max')}）→ {tag}"
              f"（只代表画面在动，不代表有事件）")
        if mm < 2:
            warns.append('画面近乎静态：10s 内没有可见事件，观众 3 秒划走')
    print(f"抽帧: {len(frames)} 张 → {outdir}")
    if warns:
        print('结论: 预警 —— ' + '；'.join(warns))
    else:
        print('结论: 通过（有声音信号、画面有运动）')

    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump(rep, f, ensure_ascii=False, indent=2)
        print('JSON ->', a.json)
    return 1 if warns else 0


if __name__ == '__main__':
    sys.exit(main())
