#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
发声块量具.py —— 从成片音轨客观数「到底念出了几句台词」（第263轮立）

为什么要这个量具：
    以前验台词靠 AudioTranscribe 转写。转写只回答「文字在不在」，不回答
    「念了几句、每句多长、气口多大、尾巴空了多久」。261/262 两轮就是因为
    只做转写，才连续两轮看不出「Shot2 里那句被跳过后还空转 1.5s」——
    把「时间不够」误判成根因，方向错了一整轮。

做法：
    雨声铺满全片，普通 silencedetect 在 -30dB 找不到任何静音段。
    先带通 300–3400Hz（人声基频与共振峰主区）再按 -22dB / 0.28s 判静音，
    实测与 ASR 数出的句数吻合（262 得 5 块＝6 句，其中两句合并）。

用法：
    python 发声块量具.py <video.mp4> [--thr -22] [--gap 0.28] [--json]
输出：
    每个发声块的 起止/时长，以及 块数/首块/末块/尾部静默/发声占比
"""
import subprocess, sys, re, json, argparse


def probe_duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'default=nw=1:nk=1', path],
                         capture_output=True, text=True).stdout.strip()
    return float(out) if out else 0.0


def detect(path, thr=-22, gap=0.28, band=(300, 3400)):
    dur = probe_duration(path)
    af = 'highpass=f=%d,lowpass=f=%d,silencedetect=noise=%ddB:d=%s' % (band[0], band[1], thr, gap)
    p = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af', af, '-f', 'null', '-'],
                       capture_output=True, text=True)
    log = p.stderr
    starts = [float(x) for x in re.findall(r'silence_start:\s*([\d.]+)', log)]
    ends = [float(x) for x in re.findall(r'silence_end:\s*([\d.]+)', log)]

    sil = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else dur
        sil.append((s, e))

    blocks, cur = [], 0.0
    for s, e in sil:
        if s - cur > 0.12:
            blocks.append((cur, s))
        cur = max(cur, e)
    if dur - cur > 0.12:
        blocks.append((cur, dur))

    tail = dur - blocks[-1][1] if blocks else dur
    speech = sum(b - a for a, b in blocks)
    return {
        'path': path, 'duration': round(dur, 3), 'blocks': [(round(a, 3), round(b, 3)) for a, b in blocks],
        'n': len(blocks),
        'onset': round(blocks[0][0], 3) if blocks else None,
        'last_end': round(blocks[-1][1], 3) if blocks else None,
        'tail_silence': round(tail, 3),
        'speech_total': round(speech, 3),
        'speech_ratio': round(speech / dur, 3) if dur else 0,
        'thr': thr, 'gap': gap,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--thr', type=int, default=-22)
    ap.add_argument('--gap', type=float, default=0.28)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    r = detect(a.video, a.thr, a.gap)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return
    print('发声块量具: %s' % r['path'])
    print('  时长 %.3fs ｜ 块数 %d ｜ 首块 %.2fs ｜ 末块止 %.2fs' %
          (r['duration'], r['n'], r['onset'] or 0, r['last_end'] or 0))
    print('  总发声 %.2fs（占 %.0f%%）｜ 尾部静默 %.2fs' %
          (r['speech_total'], r['speech_ratio'] * 100, r['tail_silence']))
    for i, (s, e) in enumerate(r['blocks'], 1):
        print('   #%d  %.2f → %.2f  (%.2fs)' % (i, s, e, e - s))


if __name__ == '__main__':
    main()
