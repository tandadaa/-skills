#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成后体检.py —— 量已生成视频，抓"文字层看不出来、只有成片才暴露"的病

用法:
    python 生成后体检.py <video.mp4> [more.mp4 ...]

为什么要它（实测）:
  - take 00144（空镜开场）：稿子全绿，但成片前 8 秒运动能量只有 0.3–2.5 = 死片；
    摇镜根本没发生；音频第一声还晚了 1.3 秒。这类病**生成前机检永远抓不到**。
  - take 00098（好片对照）：前 3 秒运动能量 19.0、音频 0.0s 开口。

检查项（红灯=必须重做）:
  V1 前 3 秒运动能量     —— 应 ≥8；<3 = 开场死片（没人动、没运镜）
  V2 音频起始延迟       —— 首个发声秒数，开场镜应 ≤1.0s
  V3 最长连续声音段     —— 应 ≤4.0s；>5.0s = 有一整段没被掐断的声音，听感"拖"（实测呼救拖 5.4s）
  V4 全程运动能量均值   —— 应 ≥5；<3 = 整段偏死
  V5 暗部实体区间       —— 只报数（用于核对归雾/黑雾落位），不判红
  V7 台词落点偏移       —— 需 --cues；设计时刻 vs 实际发声段，|偏移|>0.6s 判红

为什么要 V7（00062 实测）:
  稿子里写死 At 00:02.000 / 00:03.800 / 00:08.400，模型对时钟码的服从度只有 ±0.5s，
  实测三句分别落在 2.5 / 4.2 / 9.3 —— 最后一句晚了 0.9s，落在人物已经跪稳之后，
  "我知道"从"顶着说"变成"跪完补一句"。这类病文字层与画面层都看不出来，只有对时码才暴露。
"""
import os
import subprocess
import sys
import wave

try:
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:                       # 2026-11-07：不再硬依赖 imageio_ffmpeg
    import shutil as _shutil            # 优先 PATH 上的 ffmpeg（本机 ~/bin/ffmpeg.exe）
    FF = _shutil.which("ffmpeg") or "ffmpeg"
import numpy as np

W, H = 336, 192


def probe(src):
    info = subprocess.run([FF, "-i", src], capture_output=True, text=True, errors="ignore").stderr
    dur = 10.0
    for ln in info.split("\n"):
        if "Duration" in ln:
            hh, mm, ss = ln.split("Duration:")[1].split(",")[0].strip().split(":")
            dur = int(hh) * 3600 + int(mm) * 60 + float(ss)

    p = subprocess.run([FF, "-v", "error", "-i", src, "-vf", f"scale={W}:{H}",
                        "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    buf = np.frombuffer(p.stdout, dtype=np.uint8)
    n = len(buf) // (W * H)
    if n < 2:
        return None
    fr = buf[:n * W * H].reshape(n, H, W)
    fps = n / dur
    mot = np.abs(np.diff(fr.astype(np.int16), axis=0)).mean(axis=(1, 2))   # 相邻帧平均绝对差（全画面）
    dark = (fr < 45).mean(axis=(1, 2))                                     # 暗部占比
    # 局部运动：4×3 网格取每帧最活跃的格子（抓"全局均值低、但人在一小块里大动"）
    gh, gw = H // 3, W // 4
    cells = []
    for r in range(3):
        for c in range(4):
            sub = fr[:, r * gh:(r + 1) * gh, c * gw:(c + 1) * gw].astype(np.int16)
            cells.append(np.abs(np.diff(sub, axis=0)).mean(axis=(1, 2)))
    local = np.array(cells).max(axis=0) if cells else mot
    # 排除剪辑切点：切镜时全画面都在动（mot 极高）；"人在一小块区域里动"是 mot 低、local 高
    if len(mot):
        keep = mot < 25
        local_nc = local[keep] if keep.any() else local
    else:
        local_nc = local

    wav = src + ".probe.wav"
    subprocess.run([FF, "-v", "error", "-y", "-i", src, "-ac", "1", "-ar", "16000", "-f", "wav", wav],
                   capture_output=True)
    sr, a = 0, np.zeros(0, dtype=np.float32)
    if os.path.exists(wav):
        try:
            with wave.open(wav) as w:
                sr = w.getframerate()
                a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        finally:
            os.remove(wav)
    # 2026-11-12 修 BUG：无音轨的片子 ffmpeg 不产 wav，原版直接 wave.open 抛
    # FileNotFoundError 崩栈 —— 而「哑片」恰恰是最该给出结论的场景之一
    # （静音裁切 / 忘了挂音频 / 抽帧工具没带 -c:a）。
    # 原来还有第二层崩：sr 取不到时 win=0，`range(..., 0)` 会 ValueError。
    # 这里提前收口：画质类 V1/V4/V5 照判，声音类 V2 由 check() 判红（无音轨=无开场声）。
    if sr <= 0 or len(a) == 0:
        return dict(dur=dur, fps=fps, mot=mot, dark=dark, onset=None, decay=float("nan"),
                    block=None, longest=0.0, merged=[], peak=0.0, local=local,
                    local_nc=local_nc, runs=[], no_audio=True)

    win = int(sr * 0.05)
    rms = np.array([float(np.sqrt((a[i:i + win] ** 2).mean())) for i in range(0, len(a) - win, win)])
    thr = float(rms.max()) * 0.10 if len(rms) else 0.0
    runs, cur = [], None
    for i, v in enumerate(rms):
        if v > thr and cur is None:
            cur = i
        elif v <= thr and cur is not None:
            if i - cur >= 2:
                runs.append((cur * 0.05, i * 0.05))
            cur = None
    if cur is not None:
        runs.append((cur * 0.05, len(rms) * 0.05))
    # 合并间隔 <0.4s 的声音段
    merged = []
    for s, e in runs:
        if merged and s - merged[-1][1] < 0.4:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    onset = merged[0][0] if merged else None
    # V3 关注"最长连续声音段"（>5s = 拖/没掐断，实测 00142 呼救拖 5.4s）
    longest = max((e - s for s, e in merged), default=0.0)
    # 衰减比只作 ℹ️ 参考（第一段持续声音内的头尾比）
    decay = float("nan")
    block = next((m for m in merged if m[1] - m[0] >= 0.8), None)
    if block:
        s0, e0 = block
        seg = a[int(s0 * sr):int(e0 * sr)]
        w25 = max(1, int(sr * 0.25))
        r25 = np.array([float(np.sqrt((seg[i:i + w25] ** 2).mean())) for i in range(0, len(seg) - w25, w25)])
        if len(r25) >= 4:
            head, tail = float(r25[:max(1, len(r25) // 4)].mean()), float(r25[-max(1, len(r25) // 4):].mean())
            decay = tail / head if head > 1e-6 else 1.0
    return dict(dur=dur, fps=fps, mot=mot, dark=dark, onset=onset, decay=decay,
                block=block, longest=longest, merged=merged, peak=float(rms.max()),
                local=local, local_nc=local_nc, runs=runs)


def check(src, r, cues=None):
    print("=" * 62)
    print(f"生成后体检: {os.path.basename(src)}")
    print("-" * 62)
    fps = r["fps"]
    head = r["mot"][: int(3.0 * fps)].mean() if len(r["mot"]) > 3 else r["mot"].mean()
    mean_mot = float(r["mot"].mean())
    red = 0

    def line(tag, ok, ok_msg, bad_msg, yellow=False):
        nonlocal red
        mark = "✅" if ok else ("🟡" if yellow else "🔴")
        if not ok and not yellow:
            red += 1
        print(f"{mark} {tag}: {ok_msg if ok else bad_msg}")

    line("V1 前3秒运动能量", head >= 5,
         f"{head:.1f}（≥5 合格）",
         f"{head:.1f} —— 开场是死片：没人动 / 运镜没执行（对照：好片 7.7–19，废片 1.1）",
         yellow=(3 <= head < 5))
    if r["onset"] is None:
        if r.get("no_audio"):
            # 无音轨 ≠ 「台词没开口」：这是**没有声音轨道**，台词一句都没进来
            line("V2 音频起始延迟", False, "",
                 "全片无音轨（哑片）—— 台词/环境声一句都没进成片，必须重出或补挂音频")
        else:
            line("V2 音频起始延迟", False, "", "全片没检出人声/发声")
    else:
        line("V2 音频起始延迟", r["onset"] <= 1.0,
             f"{r['onset']:.1f}s（≤1.0s 合格）",
             f"{r['onset']:.2f}s —— 开场声音晚了"
             + ("（画外音可后期对齐；对嘴型的台词要重做）" if r["onset"] <= 2.0 else "（太久，建议重做）"),
             yellow=(1.0 < r["onset"] <= 2.0))
    if r.get("no_audio"):
        # 无音轨时「最长连续声音段 0.0s」会打出 ✅ —— 等于用「没有声音」证明「声音不拖」。
        # V2 已判红，这里不再叠红，但必须显式说明本项未测（SKIP ≠ PASS）。
        print("ℹ️ V3 最长连续声音段: 跳过（无音轨，无声音可测）")
    elif r["longest"] > 5.0:
        line("V3 最长连续声音段", False, "",
             f"{r['longest']:.1f}s —— 有一整段没被掐断的声音 = 听感「拖」（实测废片：呼救拖 5.4s）")
    elif r["longest"] > 4.0:
        line("V3 最长连续声音段", False, "",
             f"{r['longest']:.1f}s —— 偏长，确认这段里该不该有停顿",
             yellow=True)
    else:
        line("V3 最长连续声音段", True, f"{r['longest']:.1f}s（≤4.0s 合格）", "")
    if r["decay"] == r["decay"]:
        b = r["block"]
        print(f"ℹ️ 首段声音 {b[0]:.1f}–{b[1]:.1f}s 的头尾能量比 {r['decay']:.2f}"
              f"（<0.5 = 由强到弱；这是参考值，最终要按那一声的**意图**人工判断）")
    line("V4 全程运动能量均值", mean_mot >= 5,
         f"{mean_mot:.1f}（≥5 合格）",
         f"{mean_mot:.1f} —— 整段偏死（实测废片 1.5，好片 8+）", yellow=(3 <= mean_mot < 5))
    # V6 局部运动（纯参考：看哪一镜最"动"；**抓不到"浮夸"**——浮夸是"动得不对"，不是"动得快"）
    lm = float(r["local_nc"].max()); lmean = float(r["local_nc"].mean())
    print(f"ℹ️ V6 局部运动（去切点帧·最活跃格）: 峰值 {lm:.1f} / 均值 {lmean:.1f}"
          "　（只作参考：表演**尺度**问题——该不该站起来、该不该挥臂——量不出来，靠人眼 + 稿子层 P13）")
    # V5 只报数
    d = r["dark"]
    seg = [(i / fps, (i + 1) / fps) for i in range(len(d)) if d[i] > 0.40]
    print(f"ℹ️ V5 暗部实体区间（暗部>40%）: {f'{seg[0][0]:.1f}–{seg[-1][1]:.1f}s' if seg else '无'}"
          f"　| 峰值暗部 {d.max() * 100:.0f}%")

    # V7 台词落点偏移：设计时刻 vs 实际发声段
    # 两个坑（都实测踩过）:
    #  a) 用细粒度 runs 会"一句话被切成几段"，5 句对成 9 段；
    #  b) 贪心取最近会把第 4 句的尾音错配给第 5 句 → 必须先做 0.25s 合并，再按**时间顺序单调**匹配。
    if cues:
        raw = sorted((s, e) for s, e in r["runs"] if e - s >= 0.12)
        phrases = []
        for s, e in raw:
            if phrases and s - phrases[-1][1] < 0.25:
                phrases[-1] = (phrases[-1][0], e)
            else:
                phrases.append((s, e))
        ptr = 0
        worst = 0.0
        print(f"V7 台词落点（设计 {len(cues)} 句 / 实际检出 {len(phrases)} 个发声块）")
        for i, cue in enumerate(cues):
            cand = [k for k in range(ptr, len(phrases))]
            if not cand:
                print(f"  🔴 第{i+1}句 @{cue:.2f}s —— 后面没有发声块了（句数多于实际发声）")
                red += 1
                continue
            # 段覆盖优先：cue 落进某个块（含 0.25s 容差）就算零偏移
            cover = next((k for k in cand if phrases[k][0] - 0.25 <= cue <= phrases[k][1] + 0.25), None)
            if cover is not None:
                k, off = cover, 0.0
            else:
                dmin, k = min((abs(phrases[k][0] - cue), k) for k in cand)
                if dmin > 1.5:
                    print(f"  🔴 第{i+1}句 @{cue:.2f}s —— 最近发声在 {phrases[k][0]:.2f}s，差 {dmin:.2f}s，判定为**缺句**")
                    red += 1
                    continue
                off = phrases[k][0] - cue
            ptr = k + 1
            s, e = phrases[k]
            worst = max(worst, abs(off))
            mark = "✅" if abs(off) <= 0.3 else ("🟡" if abs(off) <= 0.6 else "🔴")
            if mark == "🔴":
                red += 1
            print(f"  {mark} 第{i+1}句 设计 {cue:.2f}s → 实际 {s:.2f}–{e:.2f}s"
                  f"  偏移 {off:+.2f}s  时长 {e-s:.2f}s")
        extra = list(range(ptr, len(phrases)))
        if extra:
            print(f"  ℹ️ 末尾还有 {len(extra)} 块发声未被设计引用："
                  + "、".join(f"{phrases[k][0]:.2f}s" for k in extra[:6]))
        print(f"  ℹ️ 最大绝对偏移 {worst:.2f}s　"
              "（>0.3s 就会听出「话赶不上动作 / 动作做完了才开口」）")

    print("-" * 62)
    print(f"红灯 {red}")
    print("=" * 62)
    # 2026-11-12 修 BUG：这里原打印 `RESULT_RED={red} RESULT_YELLOW=0`，
    # 多文件时 stdout 会出现 N 条 RESULT，上游 re.search 取**第一处**只读到第一个文件
    # （与 发布前核查.py 同一类：RESULT 行必须全局唯一）。
    # 改成本文件的局部读数；机器契约只由 main() 末尾那一条 RESULT 承载。
    print(f"单文件红灯={red}")
    return red


def _selftest():
    """
    自检针对本脚本的失效模式（判据阈值不在此验，那些数字是实测标定的）：
      A  有音轨 + 有运动 → 0 红（好样本必绿）
      B  无音轨哑片 → 不许抛栈、V2 判红（2026-11-12 修的 wave.open 崩栈回归锁）
      C  文件不存在 → 计红（原为静默 0 红）
      D  多文件 → RESULT 行全片唯一且等于总计（原每文件打一条，上游取第一处会读低）
      E  非视频文件 → 计红且不抛栈
    """
    import shutil
    import tempfile

    ok = fail = 0

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  " + name)
        else:
            fail += 1
            print("  FAIL  " + name + ("   ← " + detail if detail else ""))

    def run(args):
        p = subprocess.run([sys.executable, os.path.abspath(__file__)] + args,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="ignore", timeout=900)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def results(out):
        return [(int(a), int(b)) for a, b in
                re.findall(r"RESULT_RED=(\d+)\s+RESULT_YELLOW=(\d+)", out)]

    import re
    td = tempfile.mkdtemp(prefix="postqc_")
    ff = shutil.which("ffmpeg")
    good = os.path.join(td, "good.mp4")
    mute = os.path.join(td, "mute.mp4")
    junk = os.path.join(td, "junk.mp4")
    with open(junk, "w", encoding="utf-8") as f:
        f.write("这不是视频")

    if not ff:
        print("  SKIP  A/B/D 需要 ffmpeg 造样本，本机未找到（不影响 C/E）")
    else:
        # 合规样本：高帧间差（noise allf=t）→ V1/V4 过；正片就有声（sine 全程）→ V2/V3 过
        subprocess.run([ff, "-y", "-f", "lavfi", "-i", "testsrc=duration=3:size=270x480:rate=24",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                        "-vf", "noise=alls=70:allf=t", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", good],
                       capture_output=True, timeout=180)
        subprocess.run([ff, "-y", "-f", "lavfi", "-i",
                        "testsrc=duration=3:size=270x480:rate=24",
                        "-pix_fmt", "yuv420p", mute],
                       capture_output=True, timeout=180)

        rc, out = run([good])
        rs = results(out)
        case("A 有音轨有运动 → 0 红、rc=0",
             bool(rs) and rs[0] == (0, 0) and rc == 0, "rc=%s 红=%s" % (rc, rs))

        rc, out = run([mute])
        rs = results(out)
        case("B 无音轨哑片 → 不抛栈、V2 判红",
             "Traceback" not in out and bool(rs) and rs[0][0] >= 1
             and "无音轨" in out and rc == 1,
             "rc=%s Traceback=%s 红=%s" % (rc, "Traceback" in out, rs))

        rc, out = run([good, mute])
        rs = results(out)
        case("D 多文件 → RESULT 唯一且等于总计",
             len(rs) == 1 and rs[0] == results(run([mute])[1])[0] and rc == 1,
             "RESULT 条数=%d 红=%s" % (len(rs), rs))

    rc, out = run([os.path.join(td, "查无此片.mp4")])
    rs = results(out)
    case("C 文件不存在 → 计红且 rc=1（原静默 0 红）",
         bool(rs) and rs[0][0] >= 1 and rc == 1, "rc=%s 红=%s" % (rc, rs))

    rc, out = run([junk])
    rs = results(out)
    case("E 非视频文件 → 计红不抛栈",
         "Traceback" not in out and bool(rs) and rs[0][0] >= 1,
         "rc=%s 红=%s" % (rc, rs))

    print()
    if fail:
        print("SELFTEST %d/%d PASS  %d FAIL" % (ok, ok + fail, fail))
        return 1
    print("SELFTEST %d/%d PASS" % (ok, ok))
    return 0


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cues = None
    for a in sys.argv[1:]:
        if a.startswith("--cues="):
            cues = [float(x) for x in a.split("=", 1)[1].split(",") if x.strip()]
    if cues is None:
        for i, a in enumerate(sys.argv):
            if a == "--cues" and i + 1 < len(sys.argv):
                cues = [float(x) for x in sys.argv[i + 1].split(",") if x.strip()]
                args = [x for x in args if x != sys.argv[i + 1]]
    if not args:
        print(__doc__)
        return 1
    total = 0
    for src in args:
        if not os.path.exists(src):
            # 2026-11-12 修 BUG：原为 print + continue，红数不增 —— 路径写错/文件被清理
            # 时输出「总计：红灯 0」＝「校验不了算通过」。
            print(f"== 找不到文件: {src}（未体检，按红处理） ==")
            total += 1
            continue
        r = probe(src)
        if r is None:
            print(f"== 读取失败: {src}（解不到帧，按红处理） ==")
            total += 1
            continue
        total += check(src, r, cues)
    print(f"\n总计：红灯 {total}")
    print(f"RESULT_RED={total} RESULT_YELLOW=0")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
