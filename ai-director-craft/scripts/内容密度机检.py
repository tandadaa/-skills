#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内容密度机检.py —— H3 detailed_description 散文体「画面内容 / 动作 / 镜头」红灯门禁（待启动补充）

根因（实测）：`镜头机检.py` 只解析「分镜表」格式（机位/焦段/景别/运镜列），而真实 H3 稿是
`detailed_description` 里的 `[Shot N]` 散文。前者对实际产出是真空的；`skeleton_guard` 的 R2/R4
即便跑到了也只是黄灯不阻塞，稀内容被一眼放过。本脚本直接吃散文体，把你点名的三样做成红灯：

  C1 镜头动作：每段至少要有真实运镜。整段 0 运镜 → 红（用户原话「镜头动作全无」）；
               单镜既无运镜词也无显式 static/locked-off 说明 → 黄（镜头方向缺失）。
  C2 动作行为：每镜至少 1 个具体肢体动作动词（攥/抵/踉跄/悬停/落…），只有站/走/转/看等弱动词 → 红。
  C3 画面内容（电影画面六层）：每镜在 {空间层, 介质, 磨损杂物, 光源} 四类中至少占 2 类；
               0 类 → 红（空镜），1 类 → 黄（稀薄）。

解析：抽 `detailed_description:` 到 `overall_soundscape:` 之间的 ```text 块，按 `[Shot N]` 切镜。
用法：
  python 内容密度机检.py <SEG.md> [<SEG.md> ...]
退出码：0=通过  1=有红旗（画面/动作/镜头任一缺失）
"""
import sys, os, re, argparse

# ---- C1 镜头动作 ----
CAM_MOVE = [
    'push-in', 'push in', 'dolly', 'dolly back', 'track', 'tracking', 'pan ', 'pan,',
    'tilt', 'tilts up', 'tilt up', 'arc shot', 'arc ', 'crane', 'handheld', 'rack focus',
    'reverse arc', 'reframe', 'camera pulls back', 'pulls back to', 'pull out',
    'slow push', 'low-angle shot', 'low angle', '前推', '后拉', '缓推', '推进', '拉远',
    '横移', '平移', '侧跟', '跟随', '环绕', '升', '降', '手持', '摇', '移', '推近', '拉',
    '低角度上摇',
]
CAM_STATIC = ['static', 'locked-off', 'locked off', '固定', '静止', '不动', 'still',
              '锁死', 'fixed camera', 'camera completely still']

# ---- C2 动作行为（具体肢体动作；弱动词单独不算） ----
ACTION_STRONG = [
    'reach', 'reaches', 'grip', 'grips', 'clench', 'clenches', 'grasp', 'grabs', 'grabbed',
    'pull', 'pulls', 'push', 'pushes', 'lift', 'lifts', 'lifted', 'drop', 'drops',
    'stumble', 'stumbles', 'lurch', 'lurches', 'duck', 'brace', 'slam', 'slams', 'shove',
    'shoves', 'crumple', 'stagger', 'recoil', 'flinch', 'press', 'presses', 'dig', 'wipe',
    'wipes', 'fumble', 'sway', 'lunge', 'lunges', 'brush', 'brushes', 'hover', 'hovers',
    'rise', 'rises', 'stride', 'strides', 'knock', 'knocks', 'scatter', 'scatters',
    'tremble', 'trembles', 'choke', 'chokes', 'cough', 'squeeze', 'squeezes', 'whiten',
    'freeze', 'freezes', 'step', 'steps', 'part', 'parts', 'fog', 'fogs', 'snap', 'snaps',
    'slide', 'slides', 'tuck', 'tucks', 'brace', 'braced', 'lurch', 'lingers', '伸出',
    '攥', '抓', '握', '踉跄', '扑', '拽', '按', '撑', '砸', '推', '拉', '抬', '落', '抖',
    '绷', '别过脸', '屏息', '蜷', '缩', '撞', '箍', '抵', '探', '缩回', '悬停', '落下',
    '拂', '蹭', '跺', '蹭过',
]

# ---- C3 画面内容（电影画面六层） ----
CAT_SPATIAL = ['前景', '中景', '背景', '纵深', 'foreground', 'background', 'mid-ground',
               'midground', 'layer', '近景', '特写', '中景']
CAT_MEDIUM = ['尘', '汽', '烟', '水', '反射', '雾', '光晕', '尘粒', 'condensation', 'dust',
              'breath', 'fog', 'reflection', 'steam', 'rain', 'vapor', 'moisture', 'sweat',
              '白气', '水汽']
CAT_WEAR = ['磨秃', '掉漆', '翘边', '发黄', '褪色', '裂', '破', '旧', '包浆', '卷边', '半瓶',
            '车票', '水瓶', '塑料袋', '胶带', 'worn', 'cracked', 'peeling', 'faded', 'scuffed',
            'dingy', 'dented', 'tack', 'chalk', 'toppled', 'scuff', '磨损', '划痕']
CAT_LIGHT = ['主光', '逆光', '轮廓光', '侧光', '顶光', 'key light', 'backlight', 'rim light',
             '冷白', '荧光', '钠黄', '阴影', '明暗', 'green-white', 'fluorescent', 'strobe',
              'strobing', 'glow', 'glows', 'shadow', 'shadows', 'cold light', '逆光', '侧光']

# 2026-11-11 补：英文 H3 稿里这些就是六层的具体载体，旧词表只认中文，
# 于是「An 85mm close-up insert / morning light band / chipped saucer / candle smoke」
# 全被判成 0/4 层。只补具体画面层，不补泛词（防 C3 洗绿）。
CAT_SPATIAL += ['close-up', 'medium shot', 'wide shot', 'insert', 'two-shot', 'frame edge']
CAT_MEDIUM  += ['smoke', 'candle smoke', 'powder', 'ripple', 'wisp']
CAT_WEAR    += ['chipped', 'nicked', 'yellowed', 'worn end', 'frayed']
CAT_LIGHT   += ['light band', 'morning light', 'candle side-light', 'moonlight',
                'candlelight', 'side-backlight']


def _extract_detailed(md):
    """抽出 detailed_description 到 overall_soundscape 之间的文本块。"""
    m = re.search(r"detailed_description\s*:\s*(.*?)(?=overall_soundscape\s*:)", md, re.S | re.I)
    if not m:
        # 退化：只找 ```text 块里含 [Shot 的
        blk = re.search(r"```text\s*(.*?)```", md, re.S)
        return blk.group(1) if blk else ""
    return m.group(1)


def _split_shots(block):
    parts = re.split(r"\[Shot\s*(\d+)\]", block)
    # parts[0] 是前导文本，之后每两项为 (编号, 内容)
    shots = []
    for i in range(1, len(parts), 2):
        num = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ""
        shots.append((int(num) if num.isdigit() else num, body))
    return shots


def audit_one(path):
    if not os.path.exists(path):
        return {'path': path, 'error': '文件不存在', 'reds': [], 'yellows': [], 'nmoves': 0}
    md = open(path, 'r', encoding='utf-8', errors='replace').read()
    block = _extract_detailed(md)
    if not block.strip():
        return {'path': path, 'error': '未解析到 detailed_description 段落', 'reds': [], 'yellows': [], 'nmoves': 0}
    shots = _split_shots(block)
    if not shots:
        return {'path': path, 'error': 'detailed_description 内未找到 [Shot N]', 'reds': [], 'yellows': [], 'nmoves': 0}

    reds, yellows = [], []
    nmoves = 0

    # ---- 快切镜组（2026-11-11）----------------------------------------
    # 判据 C2/C3 原按「单个电影长镜」建：要求每镜都有肢体动作 + 电影画面六层。
    # 抖音快切里两个 1.1s 短镜是同一个动作的「起 / 反应」，0.4s 闪帧是冲击帧，
    # 单独判必然误报。判据的适用单位必须和稿子的适用单位一致 → 两两合并成镜组再判。
    # SKIP ≠ PASS：合并数显式打印；整组真的没动作/没层，照样报红（反向验见 _内部_快切反向验）。
    def _dur(b):
        m = re.search(r"\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)s\)", b)
        return (float(m.group(2)) - float(m.group(1))) if m else None
    durs = [_dur(b) for _n, b in shots]
    short = sum(1 for d in durs if d is not None and d <= 1.5)
    # 只在「短镜占多数」的快切稿启用镜组；电影长镜稿（如 v7 全 2.4s）按原口径单镜判，
    # 否则合并会把本来该报红的长镜洗绿。
    fastcut = bool(durs) and short >= len(durs) * 0.6
    groups, buf, grouped = [], [], 0
    if fastcut:
        for _n, b in shots:
            buf.append(b)
            if len(buf) == 2:
                groups.append((len(groups) + 1, " ".join(buf)))
                grouped += len(buf)
                buf = []
        if buf:
            groups.append((len(groups) + 1, " ".join(buf)))
            grouped += len(buf)
    else:
        groups = list(shots)
    if fastcut and grouped and len(groups) < len(shots):
        print("  ⤵️  SKIP(快切镜组)：%d 个短镜合并为 %d 组判 C1/C2/C3；"
              "整组无动作/无层仍报红，不静默放过" % (grouped, len(groups)))

    for num, body in groups:
        low = body.lower()
        tag = f"[Shot {num}]"

        # ---- C1 镜头动作 ----
        has_move = any(k in low for k in CAM_MOVE)
        has_static = any(k in low for k in CAM_STATIC)
        if has_move:
            nmoves += 1
        elif not has_static:
            yellows.append(f"{tag} 无镜头方向：既无运镜词也无 static/locked-off 说明（写清推/拉/摇/移/跟/手持/rack focus 或明示固定）")
        # 单镜具体运镜词命中但仅为 static 的，方向已知，不报错

        # ---- C2 动作行为 ----
        n_action = sum(1 for k in ACTION_STRONG if k in low)
        if n_action == 0:
            reds.append(f"{tag} 无具体肢体动作：只有站/走/转/看等弱动词，缺攥/抵/踉跄/悬停/落等可见动作（C2）")

        # ---- C3 画面内容（六层） ----
        cats = 0
        if any(k in low for k in CAT_SPATIAL):
            cats += 1
        if any(k in low for k in CAT_MEDIUM):
            cats += 1
        if any(k in low for k in CAT_WEAR):
            cats += 1
        if any(k in low for k in CAT_LIGHT):
            cats += 1
        if cats == 0:
            reds.append(f"{tag} 画面内容空（0/4 层）：无空间层/介质/磨损杂物/光源，未过电影画面六层（C3）")
        elif cats == 1:
            yellows.append(f"{tag} 画面内容稀薄（1/4 层）：仅一类，缺空间/介质/磨损/光源中的多数（C3）")

    # ---- C1b 整段零运镜（用户原话「镜头动作全无」） ----
    if nmoves == 0:
        reds.append(f"整段 0 运镜：{len(shots)} 个镜头全静止，必须至少给 1 个真实运镜（slow push-in / rack focus / arc / 低角度上摇…）")

    return {'path': path, 'error': None, 'reds': reds, 'yellows': yellows, 'nmoves': nmoves,
            'nshots': len(shots)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    args = ap.parse_args()
    total_red = 0
    total_yellow = 0
    for p in args.files:
        r = audit_one(p)
        print('=== 内容密度机检: %s ===' % p)
        if r['error']:
            print('  ✗ %s' % r['error'])
            continue
        print('  镜头数 %d · 真实运镜 %d' % (r['nshots'], r['nmoves']))
        for x in r['reds']:
            print('  🔴 %s' % x); total_red += 1
        for y in r['yellows']:
            print('  🟡 %s' % y); total_yellow += 1
        if not r['reds'] and not r['yellows']:
            print('  ✅ 通过：镜头有运镜 / 每镜有动作 / 画面过六层')
    print()
    print('RESULT_RED=%d RESULT_YELLOW=%d' % (total_red, total_yellow))
    sys.exit(1 if total_red else 0)


if __name__ == '__main__':
    main()
