#!/usr/bin/env python3
"""
analyze_video.py — AI 短剧标杆复盘·一键节奏分析

用法：
  python analyze_video.py "<视频.mp4>" [输出目录] [scene阈值]

产出（输出目录）：
  shots/scene.log        镜头切分日志（ffmpeg scene detection）
  sheets/sheet_XX.jpg    时间墙拼版（1帧/10s，9x9）
  打印：镜头数 / ASL / 中位 / 长度分布 / Top 长间隙(集间候选)

依赖：本机 venv 的 imageio_ffmpeg（自动发现 ffmpeg）。
前置：视频已用 douyin-video-ref-download 技能下载到本地。
"""
import os, re, sys, subprocess, statistics

def find_ffmpeg():
    try:
        import imageio_ffmpeg
        return os.path.join(os.path.dirname(imageio_ffmpeg.__file__),
                            'binaries', 'ffmpeg-win-x86_64-v7.1.exe')
    except Exception:
        return 'ffmpeg'

def run(cmd):
    print('$', ' '.join(cmd[:4]) + (' ...' if len(cmd) > 4 else ''))
    subprocess.run(cmd, check=True)

def _run_scene(ff, video, log, thr):
    with open(log, 'w', encoding='utf-8') as f:
        p = subprocess.run([ff, '-i', video, '-vf', f"select='gt(scene,{thr})',showinfo",
                            '-fps_mode', 'vfr', '-vsync', 'drop', '-f', 'null', '-'],
                           stderr=subprocess.PIPE, text=True)
        f.write(p.stderr)

def analyze_log(log_path):
    txt = open(log_path, encoding='utf-8', errors='ignore').read()
    ts = sorted(float(m) for m in re.findall(r'pts_time:([\d.]+)', txt))
    n = len(ts)
    if n == 0:
        print('\n==== 节奏数据 ====')
        print('镜头数 = 0（scene detection 未切出硬切；多为强转场/叠化或动态漫）')
        print('处理：不再计算 ASL；直接读时间墙 + 均匀关键帧做视觉复盘即可。')
        return 0, 0, 0, {}
    total = ts[-1] if ts else 0
    asl = total / n if n else 0
    lens = [ts[i+1]-ts[i] for i in range(n-1)]
    med = statistics.median(lens) if lens else 0
    b = {'<=2s': 0, '2-4s': 0, '4-6s': 0, '6-10s': 0, '>10s': 0}
    for l in lens:
        if l <= 2: b['<=2s'] += 1
        elif l <= 4: b['2-4s'] += 1
        elif l <= 6: b['4-6s'] += 1
        elif l <= 10: b['6-10s'] += 1
        else: b['>10s'] += 1
    gaps = sorted([(ts[i+1]-ts[i], ts[i], ts[i+1]) for i in range(n-1)], reverse=True)
    print('\n==== 节奏数据 ====')
    print(f'镜头数 = {n}')
    print(f'总时长 = {total/60:.1f} min ({total:.1f}s)')
    print(f'ASL    = {asl:.2f}s   中位 = {med:.2f}s')
    print('长度分布:', b)
    pct = {k: f'{100*v/n:.0f}%' for k, v in b.items()}
    print('分布占比:', pct)
    print('\nTop 集间长间隙候选 (episode boundaries):')
    for g, a, b2 in gaps[:18]:
        print(f'  gap={g:6.1f}s  {a/60:5.1f} -> {b2/60:5.1f} min')
    return n, asl, med, b

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    video = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(video)[0] + '_复盘'
    thr = sys.argv[3] if len(sys.argv) > 3 else '0.35'
    os.makedirs(os.path.join(out, 'shots'), exist_ok=True)
    os.makedirs(os.path.join(out, 'sheets'), exist_ok=True)
    ff = find_ffmpeg()
    # 1) 镜头切分：scene detection；0 镜则降阈值重试（竖屏/强转场常见）
    log = os.path.join(out, 'shots', 'scene.log')
    ts = []
    for tr in [thr, '0.15', '0.05']:
        _run_scene(ff, video, log, tr)
        with open(log, encoding='utf-8', errors='ignore') as f:
            ts = sorted(float(m) for m in re.findall(r'pts_time:([\d.]+)', f.read()))
        if ts:
            if tr != thr:
                print(f'  (阈值 {thr} 未切出，已降到 {tr} 重试成功)')
            break
    # 2) 时间墙
    run([ff, '-i', video, '-vf', 'fps=1/10,scale=480:270,tile=9x9',
         '-fps_mode', 'passthrough', '-q:v', '4',
         os.path.join(out, 'sheets', 'sheet_%02d.jpg'), '-y'])
    # 3) 分析
    analyze_log(log)
    print('\n时间墙已生成:', os.path.join(out, 'sheets'))
    print('下一步：读时间墙 + 关键帧归纳视觉锚/镜头语言/结构，按 classification.md 四轴定类归档。')

if __name__ == '__main__':
    main()
