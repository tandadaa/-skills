#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
拉片自动化.py —— 一条链接，出一张「视觉指纹表」

它做什么
  1) 下载（可选，抖音短链走 douyin-video-ref-download 的 curl 链路）
  2) 切镜（ffmpeg scene detect）→ 镜头表
  3) 每镜取两点帧，量：亮度/对比/饱和/色温/边缘密度/人脸面积/运动
  4) 出 markdown 报告 + CSV

为什么要有它
  人眼抽 48 镜归纳规律 = 抽样猜测。289 镜全量测量才叫证据。
  「像不像电影」里有很大一部分是可测的：镜头长度、运动密度、虚化率、暗调率、有脸率。

用法
  python 拉片自动化.py --video "D:\\x.mp4"
  python 拉片自动化.py --url "https://v.douyin.com/xxxx/" 
  python 拉片自动化.py --video x.mp4 --out 报告.md --workdir ./_review

依赖
  cv2 + numpy（本机在 ComfyUI 内嵌 python 里有；脚本会自动切换过去）
  ffmpeg（优先 imageio_ffmpeg，其次 ComfyUI 内置，其次 PATH）
"""
import os, sys, re, csv, json, math, shutil, argparse, subprocess, tempfile, statistics as st
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

# ---------- 依赖自举 ----------
CV_PY_CANDIDATES = [
    r"B:\ComfyUI\ComfyUI_portable_TE_v260619\python_embeded\python.exe",
    r"C:\ComfyUI\python_embeded\python.exe",
]
FF_CANDIDATES = [
    r"B:\ComfyUI\ComfyUI_portable_TE_v260619\python_embeded\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe",
]
DL_SCRIPT = os.path.expanduser(
    r"~\.workbuddy\skills\douyin-video-ref-download\dl_douyin_curl.sh")


def has_cv2():
    try:
        import cv2  # noqa
        import numpy  # noqa
        return True
    except Exception:
        return False


def reexec_if_needed():
    if has_cv2():
        return
    for p in CV_PY_CANDIDATES:
        if os.path.exists(p) and os.path.abspath(p) != os.path.abspath(sys.executable):
            rc = subprocess.call([p, os.path.abspath(__file__)] + sys.argv[1:])
            sys.exit(rc)
    print("× 缺少 cv2 / numpy，且没找到可用内嵌 python。")
    print("  办法：用带 cv2 的 python 运行，或 pip install opencv-python numpy")
    sys.exit(2)


def find_ffmpeg():
    try:
        import imageio_ffmpeg
        p = imageio_ffmpeg.get_ffmpeg_exe()
        if os.path.exists(p):
            return p
    except Exception:
        pass
    for p in FF_CANDIDATES:
        if os.path.exists(p):
            return p
    p = shutil.which('ffmpeg')
    if p:
        return p
    raise RuntimeError('找不到 ffmpeg')


# ---------- 工具 ----------
def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding='utf-8', errors='ignore', **kw)


def probe(ff, video):
    out = sh([ff, '-i', video]).stderr
    dur = re.search(r'Duration:\s*(\d+):(\d+):(\d+\.\d+)', out)
    sec = 0.0
    if dur:
        sec = int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3))
    v = re.search(r'Video:.*?(\d{2,5})x(\d{2,5})', out)
    fps = re.search(r'(\d+(?:\.\d+)?)\s*fps', out)
    br = re.search(r'bitrate:\s*(\d+)\s*kb/s', out)
    return {
        'duration': round(sec, 2),
        'w': int(v.group(1)) if v else 0,
        'h': int(v.group(2)) if v else 0,
        'fps': float(fps.group(1)) if fps else 30.0,
        'kbps': int(br.group(1)) if br else 0,
    }


def detect_cuts(ff, video, thr=0.30):
    p = sh([ff, '-i', video, '-vf', f"select='gt(scene,{thr})',showinfo", '-f', 'null', '-'])
    ts = [float(x) for x in re.findall(r'pts_time:([0-9.]+)', p.stderr)]
    return [0.0] + [t for t in ts if t > 0.05]


def download(url, out_path):
    if not os.path.exists(DL_SCRIPT):
        raise RuntimeError(f'找不到下载脚本：{DL_SCRIPT}')
    bash = shutil.which('bash') or r'C:\Program Files\Git\bin\bash.exe'
    r = subprocess.run([bash, DL_SCRIPT, url, out_path], capture_output=True,
                       text=True, encoding='utf-8', errors='ignore')
    if not os.path.exists(out_path):
        raise RuntimeError('下载失败：\n' + (r.stdout or '')[-800:] + (r.stderr or '')[-400:])


def pctl(v, p):
    if not v:
        return 0.0
    v = sorted(v)
    k = max(0, min(len(v) - 1, int(len(v) * p) - 1))
    return v[k]


def imread_u(path):
    """Unicode 安全读图：cv2.imread 在 Windows 上打不开含中文的绝对路径，
    必须走 np.fromfile + imdecode。"""
    import numpy as np
    import cv2
    try:
        buf = np.fromfile(path, dtype=np.uint8)
        if buf.size == 0:
            return None
        return cv2.imdecode(buf, cv2.IMREAD_COLOR)
    except Exception:
        return None


# ---------- 主分析 ----------
def analyse(video, workdir, fps_sample=4.0):
    import cv2
    import numpy as np

    ff = find_ffmpeg()
    info = probe(ff, video)
    os.makedirs(workdir, exist_ok=True)
    frames_dir = os.path.join(workdir, 'frames')
    os.makedirs(frames_dir, exist_ok=True)

    cuts = detect_cuts(ff, video)
    total = info['duration'] or (cuts[-1] if cuts else 0)
    shots = []
    for i, t in enumerate(cuts):
        nxt = cuts[i + 1] if i + 1 < len(cuts) else total
        if nxt - t > 0.05:
            shots.append((t, nxt))
    low_confidence = len(shots) < 5

    # 抽帧（一次过）
    for f in os.listdir(frames_dir):
        os.remove(os.path.join(frames_dir, f))
    sh([ff, '-y', '-v', 'error', '-i', video,
        '-vf', f'fps={fps_sample},scale=480:-2', '-q:v', '3',
        os.path.join(frames_dir, 'f_%05d.jpg')])
    files = sorted(os.listdir(frames_dir))
    nframes = len(files)

    def fidx(t):
        return max(1, min(nframes, int(round(t * fps_sample)) + 1))

    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

    rows = []
    for k, (a, b) in enumerate(shots):
        d = b - a
        t1 = a + d * 0.45
        t2 = min(a + d * 0.85, b - 0.06)
        p1 = os.path.join(frames_dir, f'f_{fidx(t1):05d}.jpg')
        p2 = os.path.join(frames_dir, f'f_{fidx(t2):05d}.jpg')
        im1, im2 = imread_u(p1), imread_u(p2)
        if im1 is None:
            continue
        hsv = cv2.cvtColor(im1, cv2.COLOR_BGR2HSV)
        L = cv2.cvtColor(im1, cv2.COLOR_BGR2GRAY)
        r_, b_ = im1[:, :, 2].mean(), im1[:, :, 0].mean()
        edges = cv2.Canny(L, 60, 160)
        faces = cascade.detectMultiScale(L, 1.1, 5, minSize=(28, 28))
        fa = max([(w * h) / (im1.shape[0] * im1.shape[1]) for (x, y, w, h) in faces], default=0.0)
        mot = (float(np.abs(im2.astype(np.int16) - im1.astype(np.int16)).mean())
               if im2 is not None else 0.0)
        rows.append({
            '镜': k + 1, '入点': round(a, 2), '时长': round(d, 2),
            '亮度': round(float(L.mean()), 1), '对比': round(float(L.std()), 1),
            '饱和': round(float(hsv[:, :, 1].mean()), 1), '色温RB': round(float(r_ - b_), 1),
            '边缘密度': round(float(edges.mean() / 255 * 100), 2),
            '人脸数': int(len(faces)), '最大脸面积%': round(fa * 100, 1),
            '运动量': round(mot, 2),
        })

    return {'info': info, 'shots': rows, 'cuts': cuts, 'low_confidence': low_confidence,
            'nframes': nframes}


def summarize(res, name):
    rows = res['shots']
    n = len(rows)
    d = [r['时长'] for r in rows]
    br = [r['亮度'] for r in rows]
    ed = [r['边缘密度'] for r in rows]
    ct = [r['色温RB'] for r in rows]
    mo_all = [(r['运动量'], r['时长']) for r in rows]
    mo = [m for m, du in mo_all if du >= 0.5]          # 短镜两帧同图，剔除
    faces = [r for r in rows if r['人脸数'] > 0]
    big = [r for r in faces if r['最大脸面积%'] >= 12]

    # 最密集 30 秒窗口
    fastest = None
    if n >= 10:
        best = -1
        for i in range(n):
            t0 = rows[i]['入点']
            win = [r for r in rows if t0 <= r['入点'] < t0 + 30]
            if len(win) > best:
                best = len(win)
                fastest = win
    return {
        'n': n, 'median_d': st.median(d), 'asl': st.mean(d),
        'p10_d': pctl(d, .1), 'p90_d': pctl(d, .9),
        'median_br': st.median(br), 'dark': sum(1 for x in br if x < 60) / n,
        'median_ed': st.median(ed), 'soft': sum(1 for x in ed if x < 3) / n,
        'median_ct': st.median(ct),
        'face_rate': len(faces) / n, 'big_face_rate': len(big) / n,
        'median_mo': st.median(mo) if mo else 0,
        'moving_rate': (sum(1 for x in mo if x > 5) / len(mo)) if mo else 0,
        'fastest': fastest, 'mo_n': len(mo),
    }


def verdicts(s, n):
    out = []
    if s['median_d'] > 2.5:
        out.append(f"🔴 中位镜头 {s['median_d']:.2f}s，超出 2.5s 预算——先拆镜，改措辞无用。")
    elif s['median_d'] > 1.8:
        out.append(f"🟡 中位镜头 {s['median_d']:.2f}s，偏长；对标 1.13s 还有压缩空间。")
    else:
        out.append(f"✅ 中位镜头 {s['median_d']:.2f}s，节奏在电影级区间。")

    if s['soft'] > 0.5:
        out.append(f"✅ 虚化/空景率 {s['soft']*100:.0f}%——大面积虚化是常态，AI 细节错误有地方藏。")
    elif s['soft'] < 0.15:
        out.append(f"🟡 虚化/空景率仅 {s['soft']*100:.0f}%——画面过实，AI 崩坏无处可藏。")

    if s['face_rate'] < 0.25:
        out.append(f"ℹ️ 有脸率 {s['face_rate']*100:.0f}%（大脸 {s['big_face_rate']*100:.0f}%）——"
                   f"这是**不靠脸**的片子，靠运动与光。竖屏人物剧不适用这条。")
    else:
        out.append(f"ℹ️ 有脸率 {s['face_rate']*100:.0f}%（大脸 {s['big_face_rate']*100:.0f}%）——以人物为主。")

    out.append(f"ℹ️ 亮度中位 {s['median_br']:.0f}/255，暗镜(＜60)占 {s['dark']*100:.0f}%；"
               f"色温中位 {s['median_ct']:+.1f}（正值偏暖）。")
    if s['moving_rate'] > 0.8:
        out.append(f"ℹ️ {s['moving_rate']*100:.0f}% 的镜头有明显运动——「一直在动」，不是站位说话。")
    return out


def write_report(res, name, path, out_csv):
    s = summarize(res, name)
    r = res['shots']
    with open(out_csv, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(r[0].keys()))
        w.writeheader()
        w.writerows(r)

    i = res['info']
    L = []
    L.append(f"# 拉片自动化 · {name}\n")
    L.append(f"> {datetime.now():%Y-%m-%d %H:%M} ｜ 全量测量，非抽样\n")
    L.append(f"- 规格：{i['w']}×{i['h']} · {i['fps']:g}fps · {i['duration']:.1f}s · {i['kbps']} kb/s")
    L.append(f"- 镜头数：**{s['n']}** ｜ ASL **{s['asl']:.2f}s** ｜ 中位 **{s['median_d']:.2f}s**"
             f"（p10 {s['p10_d']:.2f}s / p90 {s['p90_d']:.2f}s）")
    if res['low_confidence']:
        L.append("\n> ⚠️ 检测到的镜头数过少，可能是动态漫/长镜视频，切分结果不可靠。\n")

    L.append("\n## 一、视觉指纹\n")
    L.append("| 指标 | 值 | 读法 |\n|---|---|---|")
    L.append(f"| 亮度中位 | {s['median_br']:.0f}/255 | 越低越暗调 |")
    L.append(f"| 边缘密度中位 | {s['median_ed']:.2f}% | 越低＝虚化/空景越多 |")
    L.append(f"| 虚化/空景率 | {s['soft']*100:.0f}% | 边缘密度＜3% 的镜头占比 |")
    L.append(f"| 有脸率 | {s['face_rate']*100:.0f}% | Haar 检出，属下限 |")
    L.append(f"| 大脸率 | {s['big_face_rate']*100:.0f}% | 脸≥12% 画面 |")
    L.append(f"| 运动指数中位 | {s['median_mo']:.0f} | 指数非物理量，只作相对比较 |")
    L.append(f"| 有色温 | {s['median_ct']:+.1f} | 正值偏暖 |")

    L.append("\n## 二、自动判定\n")
    for v in verdicts(s, s['n']):
        L.append(f"- {v}")

    if s['fastest']:
        fw = s['fastest']
        L.append(f"\n## 三、最快段落（自动识别，{fw[0]['入点']:.0f}–{fw[-1]['入点']+fw[-1]['时长']:.0f}s）\n")
        fd = [x['时长'] for x in fw]
        fm = [x['运动量'] for x in fw if x['时长'] >= 0.5]
        L.append(f"- {len(fw)} 镜 / 30s ｜ 中位 {st.median(fd):.2f}s ｜ 运动 {st.median(fm):.0f}"
                 if fm else f"- {len(fw)} 镜 / 30s ｜ 中位 {st.median(fd):.2f}s")

    L.append("\n## 四、可信度备注\n")
    L.append("- 运动指数跨切点会飙高（实测可到 98），只能看分位数与相对倍数，**不能设绝对阈值**。")
    L.append("- ＜0.5s 的镜头该指标无效（两帧落同一张图），统计时已剔除。")
    L.append("- Haar 人脸在风格化写实脸上会漏检，有脸率是本片**下限**。")

    L.append("\n## 五、镜头表（前 40 镜，全量见 CSV）\n")
    L.append("| 镜 | 入点 | 时长 | 亮度 | 边缘 | 脸面积% | 运动 |\n|---|---|---|---|---|---|---|")
    for x in r[:40]:
        L.append(f"| {x['镜']} | {x['入点']} | {x['时长']} | {x['亮度']} | "
                 f"{x['边缘密度']} | {x['最大脸面积%']} | {x['运动量']} |")

    open(path, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    return s


def default_workdir():
    """默认工作目录：当前目录已在 _review 里就直接用，否则建一个 _review（避免 _review/_review 嵌套）。"""
    base = os.path.abspath(os.getcwd())
    if os.path.basename(base).lower() == '_review':
        return base
    return os.path.join(base, '_review')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', default='')
    ap.add_argument('--url', default='')
    ap.add_argument('--out', default='')
    ap.add_argument('--workdir', default='')
    a = ap.parse_args()

    reexec_if_needed()

    if not a.video and not a.url:
        print('要么 --video <本地文件>，要么 --url <抖音链接>')
        sys.exit(2)

    video = a.video
    stem = 'video'
    if a.url:
        workdir = a.workdir or default_workdir()
        os.makedirs(workdir, exist_ok=True)
        video = os.path.join(workdir, 'dl.mp4')
        print(f'→ 下载 {a.url}')
        download(a.url, video)
        stem = 'douyin'
    if not os.path.exists(video):
        print(f'× 文件不存在：{video}')
        sys.exit(2)

    stem = os.path.splitext(os.path.basename(video))[0] or stem
    workdir = a.workdir or os.path.dirname(os.path.abspath(video))
    out_md = a.out or os.path.join(workdir, f'{stem}_拉片.md')
    out_csv = os.path.join(workdir, f'{stem}_shots.csv')

    print(f'→ 分析 {video}')
    res = analyse(video, workdir)
    if not res['shots']:
        print('× 没读到任何镜头数据。常见原因：路径含中文导致读图失败、或视频无法解码。')
        sys.exit(3)
    s = write_report(res, os.path.basename(video), out_md, out_csv)

    print()
    print('=' * 56)
    print(f'镜头 {s["n"]} ｜ ASL {s["asl"]:.2f}s ｜ 中位 {s["median_d"]:.2f}s')
    print(f'亮度 {s["median_br"]:.0f}/255 ｜ 虚化率 {s["soft"]*100:.0f}% ｜ '
          f'有脸率 {s["face_rate"]*100:.0f}%（大脸 {s["big_face_rate"]*100:.0f}%）')
    print(f'运动指数中位 {s["median_mo"]:.0f} ｜ 色温 {s["median_ct"]:+.1f}')
    print('-' * 56)
    for v in verdicts(s, s['n']):
        print(' ', v)
    print('=' * 56)
    print(f'报告：{out_md}')
    print(f'数据：{out_csv}')


if __name__ == '__main__':
    main()
