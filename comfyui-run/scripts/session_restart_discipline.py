#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""session_restart_discipline.py — 按段数计数的 ComfyUI 重启纪律（待启动③的执行器）

为什么需要：长 session 累积会让 32GB RAM 分页池耗尽（Win32 1450）+ CUDA pool
fragmentation，表现为生成到中段突然崩 / 软死锁 / 黑屏。经验纪律是「每 3–5 段主动
重启 ComfyUI」，而不是等它崩。comfy_health.py 是「当下体检」，本脚本是「段数计数器
+ 重启提醒」——它在你每生成一段后 +1，到阈值就强制提醒你重启，重启后 reset。

状态文件（默认 ~/.workbuddy/comfyui_session_state.json）：
  {"segments": N, "last_restart": ISO, "session_start": ISO}

用法：
  python session_restart_discipline.py record            # 生成完一段后 +1
  python session_restart_discipline.py record --n 3     # 一次补记 3 段
  python session_restart_discipline.py status           # 查当前段数 + 是否该重启
  python session_restart_discipline.py reset            # 重启 ComfyUI 后清零
  python session_restart_discipline.py --state <path> ...  # 指定状态文件（测试用）
阈值：WARN=3（黄，建议重启）  MAX=5（红，必须重启）
退出码：0=健康  1=已达阈值需重启
"""
import sys, os, json, argparse, datetime

DEFAULT_STATE = os.path.join(os.path.expanduser('~'), '.workbuddy', 'comfyui_session_state.json')
WARN = 3
MAX = 5


def _now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _load(state):
    if os.path.exists(state):
        try:
            with open(state, 'r', encoding='utf-8') as f:
                d = json.load(f)
            d.setdefault('segments', 0)
            return d
        except Exception:
            pass
    return {'segments': 0, 'last_restart': _now(), 'session_start': _now()}


def _save(state, d):
    os.makedirs(os.path.dirname(state) or '.', exist_ok=True)
    with open(state, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def cmd_record(state, n):
    d = _load(state)
    d['segments'] += n
    _save(state, d)
    print('已记录 +%d 段 → 本 session 累计 %d 段' % (n, d['segments']))
    _report(d['segments'])
    sys.exit(_code(d['segments']))


def cmd_status(state):
    d = _load(state)
    print('本 session 累计段数: %d  （阈值 黄=%d / 红=%d）' % (d['segments'], WARN, MAX))
    print('  上次重启: %s' % d.get('last_restart'))
    print('  session 开始: %s' % d.get('session_start'))
    _report(d['segments'])
    sys.exit(_code(d['segments']))


def cmd_reset(state):
    d = {'segments': 0, 'last_restart': _now(), 'session_start': _now()}
    _save(state, d)
    print('✅ 已清零（应在 ComfyUI 重启后执行）。本 session 重新计数。')
    sys.exit(0)


def _report(seg):
    if seg >= MAX:
        print('🔴 已达 %d 段：必须立刻重启 ComfyUI，清 CUDA pool fragmentation / 分页池，否则中段易崩。' % seg)
    elif seg >= WARN:
        print('🟡 已达 %d 段：建议重启 ComfyUI（长 session RAM/显存碎片累积）。' % seg)
    else:
        print('✅ 段数在安全区（< %d），可继续。' % WARN)


def _code(seg):
    return 1 if seg >= WARN else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('action', choices=['record', 'status', 'reset'])
    ap.add_argument('--n', type=int, default=1, help='record 时一次记几段')
    ap.add_argument('--state', default=DEFAULT_STATE)
    args = ap.parse_args()
    if args.action == 'record':
        cmd_record(args.state, args.n)
    elif args.action == 'status':
        cmd_status(args.state)
    elif args.action == 'reset':
        cmd_reset(args.state)


if __name__ == '__main__':
    main()
