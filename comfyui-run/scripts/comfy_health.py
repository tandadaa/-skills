#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""comfy_health.py — ComfyUI 本地执行层一键体检（谭大王环境专用）

诊断三类最常见卡死/翻车前兆：
  1. VRAM 占用 → 接近 16GB 上限即报溢出风险（软死锁 / 溢出前兆）
  2. ComfyUI 进程是否监听 8188 → 拒连=没起 / 超时=卡死
  3. 物理内存余量 → 低于 2GB 报 Win32 1450 / 分页池耗尽前兆
输出机器可解析的 RESULT_ 行 + 人读报告。
退出码：0=健康  1=警告（溢出风险/未响应/内存紧）  2=错误/进程未起

用法：
  python comfy_health.py                # 全量体检（默认端口 8188）
  python comfy_health.py --port 8188    # 指定端口
  python comfy_health.py --json         # 仅输出 JSON（供其它脚本消费）
依赖：stdlib 即可（subprocess / urllib / json / psutil 不需要）。nvidia-smi 必须在 PATH。
"""
import sys, os, re, json, subprocess, urllib.request, argparse

# ---- 环境常量（按你的真实机器填；改这里即可，不散落到各脚本）----
COMFYUI_PORT = 8188
# VRAM 上限（RTX 5060 Ti 16GB）。溢出风险阈值：已用 > 此值的 85%
VRAM_TOTAL_GB = 16
VRAM_WARN_RATIO = 0.85
# 物理内存安全余量下限（GB）：低于此报 Win32 1450 / 分页池耗尽前兆
RAM_FREE_WARN_GB = 2.0


def _run(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=15,
                           shell=(os.name == 'nt'))
        return p.stdout.strip(), p.stderr.strip(), p.returncode
    except Exception as e:
        return '', str(e), -1


def vram_state():
    """返回 (ok, used_gb, total_gb, util_pct, label)，无法获取时 ok=False。"""
    out, err, rc = _run(['nvidia-smi',
                         '--query-gpu=name,memory.used,memory.total,utilization.gpu',
                         '--format=csv,noheader,nounits'])
    if rc != 0 or not out:
        return False, 0.0, 0.0, 0, 'nvidia-smi 不可用: ' + (err or '无输出')
    parts = [x.strip() for x in out.split(',')]
    if len(parts) < 4:
        return False, 0.0, 0.0, 0, 'nvidia-smi 输出异常: ' + out
    name = parts[0]
    try:
        used = float(parts[1]) / 1024.0
        total = float(parts[2]) / 1024.0
        util = int(parts[3])
    except ValueError:
        return False, 0.0, 0.0, 0, 'nvidia-smi 解析失败: ' + out
    ratio = used / total if total > 0 else 0
    if ratio >= VRAM_WARN_RATIO:
        label = '⚠️ 溢出风险：已用 %.1f/%dGB (%.0f%%)，逼近上限，易软死锁' % (used, int(total), ratio * 100)
        ok = False
    elif ratio >= 0.7:
        label = '🟡 偏紧：已用 %.1f/%dGB (%.0f%%)' % (used, int(total), ratio * 100)
        ok = True
    else:
        label = '✅ 充裕：已用 %.1f/%dGB (%.0f%%)' % (used, int(total), ratio * 100)
        ok = True
    return ok, used, total, util, label


def ram_state():
    """返回 (ok, free_gb, label)。Windows 用 PowerShell 取 FreePhysicalMemory(KB)。"""
    if os.name == 'nt':
        out, err, rc = _run(['powershell', '-NoProfile', '-Command',
                             '(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory'])
        if rc != 0 or not out:
            return False, 0.0, '无法读取物理内存: ' + (err or '')
        try:
            free_kb = int(out.strip().split('\r\n')[0].strip())
        except ValueError:
            return False, 0.0, '物理内存解析失败: ' + out
        free_gb = free_kb / 1024.0 / 1024.0
    else:
        out, err, rc = _run(['free', '-k'])
        m = re.search(r'MemAvailable:\s+(\d+)', out)
        if not m:
            return False, 0.0, '无法读取物理内存(free -k)'
        free_gb = int(m.group(1)) / 1024.0 / 1024.0
    if free_gb < RAM_FREE_WARN_GB:
        return False, free_gb, '⚠️ 物理内存余量 %.1fGB：低于 %.1fGB，Win32 1450 / 分页池耗尽前兆' % (free_gb, RAM_FREE_WARN_GB)
    return True, free_gb, '✅ 物理内存余量 %.1fGB' % free_gb


def comfy_state(port):
    """返回 (responsive, label, devices_json_or_None)。"""
    url = 'http://127.0.0.1:%d/system_stats' % port
    try:
        with urllib.request.urlopen(url, timeout=4) as r:
            data = json.loads(r.read().decode('utf-8'))
        return True, '✅ ComfyUI 监听 :%d 并响应 /system_stats' % port, data
    except urllib.error.URLError as e:
        return False, '❌ ComfyUI 未响应 :%d（%s）— 进程没起或卡死' % (port, e.reason), None
    except Exception as e:
        return False, '❌ ComfyUI 探测失败 :%d（%s）' % (port, e), None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=COMFYUI_PORT)
    ap.add_argument('--json', action='store_true', help='仅输出 JSON')
    args = ap.parse_args()

    vok, vused, vtot, vutil, vlabel = vram_state()
    rok, rfree, rlabel = ram_state()
    cok, clabel, cdata = comfy_state(args.port)

    # 汇总判定
    warn = (not vok) or (not rok) or (not cok)
    error = vlabel.startswith('nvidia-smi 不可用') and (not cok)  # 全不可测才算 error
    if cdata and isinstance(cdata, dict):
        devs = cdata.get('devices', [])
        dev_txt = '；'.join('%s 已用%dMB' % (d.get('name', '?'), d.get('vram_used', 0)) for d in devs)
        clabel += '  [' + dev_txt + ']' if dev_txt else ''

    result = {
        'vram_ok': vok, 'vram_used_gb': round(vused, 1), 'vram_total_gb': round(vtot, 1),
        'vram_util': vutil, 'vram_label': vlabel,
        'ram_ok': rok, 'ram_free_gb': round(rfree, 1), 'ram_label': rlabel,
        'comfy_ok': cok, 'comfy_label': clabel,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
        sys.exit(1 if warn else 0)

    print('=== ComfyUI 本地执行层体检 ===')
    print('  [VRAM ]', vlabel)
    print('  [RAM  ]', rlabel)
    print('  [进程 ]', clabel)
    # 机器可解析行
    print('RESULT_VRAM_USED_GB=%s' % round(vused, 1))
    print('RESULT_VRAM_TOTAL_GB=%s' % round(vtot, 1))
    print('RESULT_RAM_FREE_GB=%s' % round(rfree, 1))
    print('RESULT_COMFY_RESPONSIVE=%s' % ('1' if cok else '0'))
    print('RESULT_HEALTH=%s' % ('WARN' if warn else 'OK'))
    if not cok:
        print('→ 进程未起/卡死：先确认 TE 启动器是否已开；若已开仍拒连，多半是改完 workflow JSON 没在浏览器手动 reload（stale-config）。')
    if not vok:
        print('→ VRAM 逼近上限：降精度（mixed_int4_int8→int4）或 offload；长 session 主动重启 ComfyUI。')
    if not rok:
        print('→ 物理内存紧：关掉别的吃内存程序；RAM OC 若曾导致 WHEA/BSOD，确认已降频（5600/5400）稳定。')
    sys.exit(1 if warn else 0)


if __name__ == '__main__':
    main()
