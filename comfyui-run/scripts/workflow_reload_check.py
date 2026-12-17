#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""workflow_reload_check.py — 工作流 JSON 改动→reload 纪律校验

问题根因：你反复忘在 ComfyUI 浏览器里手动 reload 修改后的 workflow JSON，
导致 stale-config（跑的是旧图、旧节点、旧模型）。本脚本不改任何东西，
只打印「文件指纹」，让你一眼确认「我 reload 的是这个 mtime 之后的版本吗」。

用法：
  python workflow_reload_check.py <workflow.json> [<workflow.json> ...]
输出：每个文件 = 路径 / 大小 / 修改时间(mtime) / sha256 前12位 / 节点数(粗略) + 一句话纪律提醒
退出码：0
"""
import sys, os, hashlib, json, datetime


def fingerprint(path):
    if not os.path.exists(path):
        return None
    st = os.stat(path)
    size = st.st_size
    mtime = datetime.datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
    h = hashlib.sha256()
    node_cnt = None
    try:
        with open(path, 'rb') as f:
            data = f.read()
        h.update(data)
        try:
            obj = json.loads(data.decode('utf-8', 'ignore'))
            # 粗略数节点：ComfyUI 工作流 nodes 是对象数组
            nodes = obj.get('nodes') if isinstance(obj, dict) else None
            if isinstance(nodes, list):
                node_cnt = len(nodes)
        except Exception:
            pass
    except Exception:
        return None
    return {
        'size': size, 'mtime': mtime,
        'sha': h.hexdigest()[:12], 'nodes': node_cnt,
    }


def main():
    if len(sys.argv) < 2:
        print('用法: python workflow_reload_check.py <workflow.json> [...]')
        sys.exit(2)
    print('=== 工作流 reload 纪律校验（只读，不修改）===')
    for p in sys.argv[1:]:
        fp = fingerprint(p)
        if not fp:
            print('  ✗ 文件不存在或不可读: %s' % p)
            continue
        node_txt = ('  节点数=%d' % fp['nodes']) if fp['nodes'] is not None else ''
        print('  📄 %s' % p)
        print('     大小=%d B  mtime=%s  sha256=%s%s' % (fp['size'], fp['mtime'], fp['sha'], node_txt))
    print()
    print('⚠️ 纪律：改完 workflow JSON 后，必须在 ComfyUI 浏览器里手动点「刷新/重新加载」或重开页面。')
    print('   AI 不会自动 reload —— 跑出来是旧配置 = stale-config，先核对本页 mtime 是否晚于你最后改动。')
    sys.exit(0)


if __name__ == '__main__':
    main()
