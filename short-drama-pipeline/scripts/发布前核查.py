#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发布前核查.py — stage 6 发布闸门的机检（时长/画幅/首尾静止/人工清单）

## 为什么需要它

2026-11-07 技能库盘点：stage 6「发布」是空壳闸门（checks: []，仅人工确认上传），
而第五~七轮外学的发布规则（单集 ≤90s 建议 / ≤3min 硬限 / 9:16 / 结尾静止冻结
预警 / 前 3 秒禁交代）只躺在 ai-director-craft §2.10–2.14 的 references 里，
没有任何执行落点。本脚本把**可机器判定的部分**接进闸门，不可判定的部分输出
**人工确认清单**（只列不判，绝不代替人拍板）。

## 检查项

自动判定（红/黄）：
  1. 单集时长：≤90s 绿（建议值，90s 完播概率是 3min+ 的 2.7 倍）
                90–180s 黄（完播腰斩风险）
                >180s 红（抖音单集 ≤3min 硬限）
  2. 画幅：非竖屏（w/h 偏离 9:16 超过 5%）→ 红
  3. 分辨率下限：宽 <720 → 黄
  4. 结尾冻结：末尾 ≥0.4s 几乎静止 → 黄
     （"结尾静止冻结"＝生成 artifact 外学预警 #3；刻意空白钩可人工放行）
  5. 开头迟滞：前 3s 内 ≥1.5s 静止或黑屏 → 黄（前 3 秒禁交代/黑屏＝划走）

人工清单（只打印，不计数）：AI 标识双轨、备案、封面钩子、合集承接、发布时段、
付费卡点位置（如走 IAP 模式）。

## 用法

    python 发布前核查.py 成片.mp4
    python 发布前核查.py 成片.mp4 --dur-limit 90 --json
    python 发布前核查.py --batch 成片目录/                 # 整季扫描（*.mp4），汇总表
    python 发布前核查.py --batch 成片目录/ --dur-limit 90

退出码：0 = 正常完成（无论红黄，结果看 RESULT_RED/RESULT_YELLOW 与退出码 1）
        1 = 有红灯；2 = 用法/参数错误（文件不存在等）
音轨/响度/段缝由 stage 5 的 episode_qc 负责，此处不重复。
纯 cv2，无 ffmpeg 依赖。
"""

import argparse
import json
import os
import sys

try:
    import cv2
except ImportError:
    cv2 = None

RESULT_RED = 0
RESULT_YELLOW = 0
REDS = []
YELLOWS = []
MANUALS = []


def red(msg):
    global RESULT_RED
    RESULT_RED += 1
    REDS.append(msg)
    print("  [红] %s" % msg)


def yellow(msg):
    global RESULT_YELLOW
    RESULT_YELLOW += 1
    YELLOWS.append(msg)
    print("  [黄] %s" % msg)


def manual(msg):
    MANUALS.append(msg)
    print("  [人工] %s" % msg)


def probe_video(path):
    """返回 (w, h, fps, frame_count) 或 None。"""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return None
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    if w <= 0 or h <= 0 or fps <= 0 or n <= 0:
        return None
    return w, h, fps, n


def grab_frames(path, start_f, end_f, step=1):
    """读取 [start_f, end_f) 的帧，返回灰度帧列表（可能不足额）。"""
    frames = []
    cap = cv2.VideoCapture(path)
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, start_f))
    idx = start_f
    while idx < end_f:
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        if step > 1:
            g = cv2.resize(g, (g.shape[1] // 4, g.shape[0] // 4))
        frames.append(g)
        idx += step
    cap.release()
    return frames


def static_run(frames, thresh=1.5):
    """返回末尾连续静止帧数（相邻帧均值差 < thresh 视为静止）。"""
    if len(frames) < 2:
        return 0
    run = 0
    for i in range(len(frames) - 1, 0, -1):
        d = float(abs(frames[i].astype(int).mean() - frames[i - 1].astype(int).mean()))
        if d < thresh:
            run += 1
        else:
            break
    return run


def reset_counters():
    global RESULT_RED, RESULT_YELLOW, REDS, YELLOWS, MANUALS
    RESULT_RED = 0
    RESULT_YELLOW = 0
    REDS = []
    YELLOWS = []
    MANUALS = []


def print_manual_checklist():
    """人工清单（只列不判）——batch 模式下全片通用，只打一次。"""
    print("\n  —— 人工确认清单（机检无法判定，发布前逐条过）——")
    manual("AI 标识：显式+隐式双轨，每集明显位置（2026-09-01《人工智能生成合成内容标识办法》）")
    manual("备案：投资 <30 万一般题材走平台通道报省级备案；先备案后上线")
    manual("结尾钩子：本集结束时人物状态是否变化（没变化＝观众感觉被'卡'不是被'钩'）")
    manual("封面与标题：合集承接 / 「第 N 集」标题 / 简介三信息")
    manual("发布时段：情感类晚 8–11 点；悬疑/知识类中午+傍晚通勤")
    manual("付费卡点（如走 IAP）：卡点是否落临界爆发点前 0.01 秒、情绪波形 ≥7 分波峰后")
    manual("音轨/响度/段缝：由 stage 5 episode_qc 负责，此处不重复——确认 stage 5 已 PASS")


def check_video(path, args):
    """对单个成片跑全部自动检查；返回 (red, yellow)。计数器先重置。"""
    reset_counters()
    print("== 发布前核查: %s" % path)

    if cv2 is None:
        # 2026-11-12：不在此处 finish，统一由 main 收尾，避免 RESULT 打印两遍
        red("cv2 未安装，无法机检（本脚本纯 cv2，无 ffmpeg 兜底）")
        return RESULT_RED, RESULT_YELLOW
    if not os.path.isfile(path):
        print("用法错误：文件不存在 %s" % path)
        return -1, 0

    p = probe_video(path)
    if p is None:
        # 2026-11-12 修 BUG：原 `return 1` 与签名 (red, yellow) 不符，
        # batch 模式 `r, y = check_video(...)` 会 TypeError 崩掉——
        # 恰好在「已有片子读不出」这个最需要它继续干活的场景下整批中断。
        red("无法读取视频元数据（损坏或编码不受支持）")
        return 1, 0
    w, h, fps, n = p
    dur = n / fps
    print("  元数据: %dx%d @ %.2ffps, %d 帧, %.2fs" % (w, h, fps, n, dur))

    # 1. 时长
    if dur > args.hard_limit:
        red("时长 %.1fs 超单集硬上限 %ds（抖音 ≤3min 硬限，超限大概率限流/拒收）" % (dur, args.hard_limit))
    elif dur > args.dur_limit:
        yellow("时长 %.1fs 超建议上限 %ds（90s 完播概率是 3min+ 的 2.7 倍，收藏率导向下长集腰斩风险高）"
               % (dur, args.dur_limit))
    else:
        print("  [绿] 时长 %.1fs ≤ %ds" % (dur, args.dur_limit))

    # 2. 画幅 9:16（容差 5%）
    target = 9.0 / 16.0
    ratio = w / float(h)
    if abs(ratio - target) / target > 0.05:
        red("画幅 %dx%d（w/h=%.3f）偏离 9:16（%.3f）超过 5%%——竖屏契约违例" % (w, h, ratio, target))
    else:
        print("  [绿] 画幅竖屏 9:16")

    # 3. 分辨率下限
    if w < 720:
        yellow("分辨率宽 %d < 720（交付分辨率下暴露草稿级伪影；发布端二次压缩后糊感加倍）" % w)

    # 4. 结尾冻结（末尾 1.2s，采样步长自适应）
    tail_n = min(int(round(fps * 1.2)), 60)
    if tail_n >= 4:
        frames = grab_frames(path, n - tail_n, n, step=1)
        s_run = static_run(frames)
        s_sec = s_run / fps
        if s_sec >= 0.4:
            yellow("结尾 %.2fs 几乎静止（外学预警#3「结尾静止冻结」＝生成 artifact；"
                   "若为刻意空白钩可人工放行并记录理由）" % s_sec)
        else:
            print("  [绿] 结尾未见冻结（静止 %.2fs < 0.4s）" % s_sec)

    # 5. 开头迟滞（前 3s：≥1.5s 静止或黑屏 → 黄）
    head_n = min(int(round(fps * 3.0)), 150)
    if head_n >= 4:
        frames = grab_frames(path, 0, head_n, step=1)
        if frames:
            # 黑屏占比
            black = sum(1 for f in frames if float(f.mean()) < 10.0)
            black_sec = black / fps
            if black_sec >= 1.5:
                yellow("开头 %.2fs 黑屏（≥1.5s；黑屏开场＝划走，平台判定低质）" % black_sec)
            # 开头迟滞：前 3s 中前缀静止长度（从第 0 帧起算连续静止）
            head_static = 0
            for i in range(1, len(frames)):
                d = float(abs(frames[i].astype(int).mean() - frames[i - 1].astype(int).mean()))
                if d < 1.5:
                    head_static += 1
                else:
                    break
            hs_sec = head_static / fps
            if hs_sec >= 1.5:
                yellow("开头 %.2fs 画面近乎静止（前 3 秒禁交代——前三秒必须有视觉事件）" % hs_sec)
            elif black_sec < 1.5:
                print("  [绿] 开头 3s 有视觉事件（黑屏 %.2fs / 静止 %.2fs）" % (black_sec, hs_sec))

    return RESULT_RED, RESULT_YELLOW


def _selftest():
    """自检：造**真视频**样本跑 CLI，验证该报红的必红、坏文件不许崩。

    2026-11-12 新增。专门守刚修的两个 BUG：
      ① `check_video` 读不出元数据时曾 `return 1`（签名要二元组），
         batch 模式解包会 TypeError —— 这里放一个损坏 mp4 进 batch 目录，必须不崩。
      ② 单文件模式曾把 RESULT_RED 打印两遍（check_video 内 finish + main 再 finish），
         这里断言只出现一次。
    """
    import subprocess
    import tempfile
    import shutil
    try:
        import numpy as np
    except ImportError:
        print("SKIP: numpy 未安装，无法造视频样本（SKIP ≠ PASS）")
        return 2
    if cv2 is None:
        print("SKIP: cv2 未安装，无法造视频样本（SKIP ≠ PASS）")
        return 2

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="pubcheck_st_")
    ok = fail = 0

    def make(path, w, h, secs, fps=12):
        vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        if not vw.isOpened():
            return False
        for i in range(int(secs * fps)):
            fr = np.full((h, w, 3), 70, np.uint8)
            x = 10 + (i * 9) % max(1, w - 80)      # 持续运动：避开「开头迟滞 / 结尾冻结」黄灯
            cv2.rectangle(fr, (x, 10), (x + 60, 70), (200, 120, 30), -1)
            vw.write(fr)
        vw.release()
        return os.path.isfile(path) and os.path.getsize(path) > 0

    def run(argv):
        r = subprocess.run([sys.executable, here] + argv, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or ""), (r.stderr or "")

    def reds_of(out):
        import re as _re
        m = _re.search(r"RESULT_RED=(\d+)", out)
        return int(m.group(1)) if m else -1

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  %s" % (name, detail))

    try:
        good = os.path.join(tmp, "good_9x16.mp4")
        wide = os.path.join(tmp, "bad_16x9.mp4")
        broken = os.path.join(tmp, "broken.mp4")
        made = make(good, 540, 960, 3.0) and make(wide, 960, 540, 3.0)
        with open(broken, "wb") as fh:
            fh.write(b"not a real mp4 at all" * 64)

        # A 合规 9:16 → 0 红
        rc, out, err = run([good])
        case("A 合规 9:16 竖屏 → 0 红", made and reds_of(out) == 0,
             "rc=%s reds=%s err=%s" % (rc, reds_of(out), err.strip()[:80]))
        case("A2 RESULT 只打印一次（修重复 finish）", out.count("RESULT_RED=") == 1,
             "出现 %d 次" % out.count("RESULT_RED="))

        # B 16:9 → 必须报红且命中画幅
        rc, out, err = run([wide])
        case("B 16:9 横屏 → 画幅判红", reds_of(out) >= 1 and "画幅" in out,
             "reds=%s" % reds_of(out))
        case("B2 有红时退出码=1", rc == 1, "rc=%s" % rc)

        # C 硬限可调：3s 片 + --hard-limit 1 → 超硬限报红
        rc, out, err = run([good, "--hard-limit", "1"])
        case("C --hard-limit 生效 → 超时判红", reds_of(out) >= 1 and "硬上限" in out,
             "reds=%s" % reds_of(out))

        # D 损坏文件单文件模式 → 1 红、不 traceback
        rc, out, err = run([broken])
        case("D 损坏 mp4 → 1 红且不抛栈", reds_of(out) == 1 and "Traceback" not in err,
             "rc=%s reds=%s err=%s" % (rc, reds_of(out), err.strip()[:80]))

        # E batch 混入损坏文件 → 整批不许崩（原 BUG 的回归点）
        batch_dir = os.path.join(tmp, "batch")
        os.makedirs(batch_dir, exist_ok=True)
        shutil.copy(good, os.path.join(batch_dir, "a_good.mp4"))
        shutil.copy(broken, os.path.join(batch_dir, "b_broken.mp4"))
        rc, out, err = run(["--batch", batch_dir])
        case("E batch 含损坏文件 → 不崩且汇总有红",
             "Traceback" not in err and reds_of(out) >= 1,
             "rc=%s reds=%s err=%s" % (rc, reds_of(out), err.strip()[:100]))

        # F 用法错误 → rc=2，不能当 PASS
        rc, out, err = run([os.path.join(tmp, "nope.mp4")])
        case("F 文件不存在 → rc=2（不静默放行）", rc == 2, "rc=%s" % rc)

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description="发布前核查（stage 6 机检）")
    ap.add_argument("video", nargs="?", default=None, help="成片 mp4（单文件模式）")
    ap.add_argument("--batch", default=None, metavar="DIR",
                    help="整季扫描模式：扫目录下全部 *.mp4，逐个检查并出汇总表")
    ap.add_argument("--dur-limit", type=int, default=90, help="单集建议时长上限（秒，默认 90）")
    ap.add_argument("--hard-limit", type=int, default=180, help="单集硬上限（秒，默认 180）")
    ap.add_argument("--json", action="store_true", help="追加 JSON 摘要输出")
    ap.add_argument("--selftest", action="store_true", help="判据双向自检（造真视频样本，验证必红/不崩）")
    args = ap.parse_args()

    if args.selftest:
        return _selftest()

    # —— batch 模式：整季扫描 ——
    if args.batch:
        import glob as _glob
        vids = sorted(_glob.glob(os.path.join(args.batch, "*.mp4")))
        if not vids:
            print("用法错误：目录下没有 *.mp4：%s" % args.batch)
            return 2
        rows = []
        for v in vids:
            r, y = check_video(v, args)
            if r < 0:  # 文件不可读
                red("元数据读取失败（计入红灯）")
                r = 1
            rows.append((os.path.basename(v), r, y))
        print_manual_checklist()

        print("\n—— 整季汇总（%d 个成片）—" % len(rows))
        print("  %-52s %4s %4s" % ("成片", "红", "黄"))
        total_r = total_y = 0
        for name, r, y in rows:
            print("  %-52s %4d %4d %s" % (name[:52], r, y, "❌" if r else ("⚠" if y else "✓")))
            total_r += r
            total_y += y
        print("  合计红 %d / 黄 %d；红灯片优先重渲或人工复核" % (total_r, total_y))
        print("RESULT_RED=%d" % total_r)
        print("RESULT_YELLOW=%d" % total_y)
        if args.json:
            print(json.dumps({"batch": True, "files": [
                {"file": n, "red": r, "yellow": y} for n, r, y in rows]}, ensure_ascii=False))
        return 1 if total_r > 0 else 0

    # —— 单文件模式（原路径）——
    if not args.video:
        print("用法：python 发布前核查.py <成片.mp4> 或 --batch <目录>")
        return 2
    if not os.path.isfile(args.video):
        print("用法错误：文件不存在 %s" % args.video)
        return 2
    check_video(args.video, args)
    print_manual_checklist()
    finish(args)
    return 1 if RESULT_RED > 0 else 0


def finish(args):
    print("\nRESULT_RED=%d" % RESULT_RED)
    print("RESULT_YELLOW=%d" % RESULT_YELLOW)
    if args.json:
        print(json.dumps({
            "red": RESULT_RED, "yellow": RESULT_YELLOW,
            "reds": REDS, "yellows": YELLOWS, "manual": MANUALS,
        }, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
