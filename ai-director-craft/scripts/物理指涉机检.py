#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
物理指涉机检.py —— 写稿后的「可实现性」门禁

只管一件事：你写的东西，在画面里物理上做不做得到、指涉上说不说得通。
不管文采、不管结构、不管情绪——那些归别的检查器。

五类检查：
  C7  撞词（CONFLATE）    ：主体名词被拿去当动词/修饰，模型会把两者混成一个
  C8  亚像素（SUBPIXEL）  ：细物体占不到 2px 又无对比/高光/投影 → 等于没写
  C9  液体流态（FLUID）    ：持续液流无断裂描述 → 必出胶
  C10 道具未建立（PROP）   ：动作里首次出现的道具，模型生成不出来，动作会被吞
  C11 内部矛盾（CONFLICT） ：全局风格与本镜机位打架

用法：
    python 物理指涉机检.py <SEG.md> [更多.md ...]
输出契约（主编排器 RED_PAT 依赖）：
    RESULT_RED=N RESULT_YELLOW=M
"""
import sys, os, re, math, argparse

# ---------- 可调参数 ----------
FRAME_W = 928          # 竖屏输出宽度（改分辨率时同步）
HFOV_DEG = 50.0        # 水平视场角
ASSUMED_DIST_M = 3.0   # 未写距离时，假定物体离机 3m
DEFAULT_GAUGE_MM = 2.0 # 未写粗细时，假定 2mm

PX_RED = 1.5           # 低于此值：亚像素，必然消失
PX_OK = 2.5            # 高于此值：肉眼可读

# 可被误用为动词的「材质名词」——凡主体定义里出现，就在正文里查撞词
MATERIAL_NOUNS = ['sheet', 'cloth', 'paper', 'film', 'board', 'screen',
                  'curtain', 'veil', 'canvas', 'foil', 'tape', 'card']

# 细物体（只收固体承载物；thread/filament 多为水丝或发丝，误报率高，不收）
THIN_OBJECTS = ['wire', 'string', 'cord', 'cable', 'rope']

# 液体与流态
LIQUID_WORDS = ['water', 'blood', 'sweat', 'tea', 'wine', 'oil', 'milk', 'rain', 'liquid']
STREAM_VERBS = ['sheets off', 'sheet off', 'pours', 'pouring', 'streams', 'streaming',
                'gushes', 'spills out in a steady', 'runs in a steady']
BREAKUP_CUES = ['breaks into', 'break into', 'break apart', 'droplet', 'separate drops',
                'single drop', 'drips', 'dripping', 'splash crown', 'crown', 'spray',
                'spatters', 'rings the', 'ring spreading', 'necks']

# 一次性道具（动作里凭空出现＝必被吞）
PROPS = ['clothespin', 'peg', 'knife', 'cigarette', 'lighter', 'phone', 'key',
         'letter', 'photo', 'cup', 'glass', 'bowl', 'towel', 'umbrella', 'scissors']
PROP_INTRO_VERBS = ['takes', 'take', 'picks up', 'pulls out', 'draws', 'grabs',
                    'produces', 'fishes out', 'holds up']

WORDNUM = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
           'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10}


def read(path):
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        return f.read()


def get_sections(text):
    """返回 (subject_definitions, detailed_description, 全片时长秒)"""
    m = re.search(r'subject_definitions\s*:\s*(.*?)(?=summary\s*:)', text, re.S | re.I)
    sdef = m.group(1) if m else ''
    m = re.search(r'detailed_description\s*:\s*(.*?)(?=overall_soundscape\s*:)', text, re.S | re.I)
    dd = m.group(1) if m else ''
    m = re.search(r'时长\s*(\d+(?:\.\d+)?)\s*s', text)
    total = float(m.group(1)) if m else 10.0
    return sdef, dd, total


def split_shots(dd, total):
    """返回 [(镜号, 正文, 时长秒), ...]"""
    marks = list(re.finditer(r'\[Shot\s+(\d+)\]', dd, re.I))
    out = []
    for i, mk in enumerate(marks):
        start = mk.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(dd)
        body = dd[start:end].strip()
        tm = re.search(r'At\s+(\d{1,2}):(\d{2})\.(\d{3})', body)
        if tm:
            t = int(tm.group(1)) * 60 + int(tm.group(2)) + int(tm.group(3)) / 1000.0
        else:
            t = 0.0
        out.append([int(mk.group(1)), body, t, None])
    for i, rec in enumerate(out):
        nxt = out[i + 1][2] if i + 1 < len(out) else total
        rec[3] = max(0.3, round(nxt - rec[2], 3))
    return [(n, b, d) for n, b, _t, d in out]


def gauge_mm(sdef, body, obj=''):
    """粗细：先找数字，再找英文数字词，最后认 'thick X' 这类定性描述。"""
    txt = sdef + ' ' + body
    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:mm|millimetres?|millimeters?)', txt, re.I)
    if m:
        return float(m.group(1))
    for w, v in WORDNUM.items():
        if re.search(rf'\b{w}\s+millimetres?\b', txt, re.I):
            return float(v)
    if obj and re.search(rf'\bthick\s+(?:\w+\s+)?{obj}', body, re.I):
        return 4.0
    return DEFAULT_GAUGE_MM


def pixel_size(d_mm, dist_m=ASSUMED_DIST_M):
    half = math.radians(HFOV_DEG / 2.0)
    frac = (d_mm / 1000.0) / (2.0 * dist_m * math.tan(half))
    return frac * FRAME_W


def audit(path):
    text = read(path)
    sdef, dd, total = get_sections(text)
    if not dd.strip():
        return {'path': path, 'reds': [f'没抽到 detailed_description（文件不合格）'], 'yellows': []}
    shots = split_shots(dd, total)
    reds, yellows = [], []
    sdef_l = sdef.lower()

    # ---- C7 撞词 ----
    mats = [m for m in MATERIAL_NOUNS if m in sdef_l]
    for m in mats:
        # 只认动词形态（-s / -ed / -ing）。裸单数 + 介词是「名词+介词」，不是撞词。
        for pat in (rf'\b{m}s\s+(off|down|across|over|through|out|up)\b',
                    rf'\b{m}ed\b', rf'\b{m}ing\b'):
            hit = re.search(pat, dd, re.I)
            if hit:
                reds.append(f'C7 撞词：「{hit.group(0)}」把主体名词 {m} 当动词用了；'
                            f'模型会把两者混成同一个东西（水会做成布/膜）。换掉这个动词。')
                break

    # ---- C8 亚像素 ----
    for num, body, _dur in shots:
        low = body.lower()
        for t in THIN_OBJECTS:
            if t not in low:
                continue
            d = gauge_mm(sdef, body, t)
            px = pixel_size(d)
            rescue_keys = ['brick', 'dark', 'highlight', 'shadow', 'silhouette',
                           'against the wall', 'against the']
            rescue = any(k in low for k in rescue_keys)
            if px < PX_RED:
                reds.append(f'C8 [Shot {num}] 亚像素：{d:g}mm 的 {t} 在 {ASSUMED_DIST_M:g}m 处'
                            f'约 {px:.2f}px，写多少遍都画不出来。加粗、拉近，或先别让它进画。')
            elif px < PX_OK and not rescue:
                yellows.append(f'C8 [Shot {num}] {d:g}mm 的 {t} 约 {px:.2f}px，勉强可读；'
                               f'需给它暗背景/高光/投影，否则会融掉。')
            break

    # ---- C9 液体流态 ----
    for num, body, _dur in shots:
        low = body.lower()
        if not any(w in low for w in LIQUID_WORDS):
            continue
        verb = next((v for v in STREAM_VERBS if v in low), None)
        if verb and not any(k in low for k in BREAKUP_CUES):
            reds.append(f'C9 [Shot {num}] 液体流态：写了「{verb}」但整镜没有断裂描述'
                        f'（breaks into drops / droplets / splash crown / rings）。必出胶。')

    # ---- C10 道具未建立 ----
    established = sdef_l
    seen = established
    for num, body, _dur in shots:
        low = body.lower()
        for p in PROPS:
            if re.search(rf'\b{p}s?\b', low) and not re.search(rf'\b{p}s?\b', seen):
                if any(re.search(rf'{v}\s+(?:a\s+|the\s+)?(?:\w+\s+){{0,2}}{p}', low)
                       for v in PROP_INTRO_VERBS):
                    reds.append(f'C10 [Shot {num}] 道具未建立：{p} 第一次出现就在动作里被使用；'
                                f'模型生成不出没建立过的小道具，这个动作会被整段吞掉。')
        seen += ' ' + low

    # ---- C11 内部矛盾 ----
    style = dd.split('[Shot')[0].lower()
    if 'handheld' in style:
        for num, body, _dur in shots:
            if re.search(r'locked-off|locked off|\bstatic\b|fixed camera', body, re.I):
                reds.append(f'C11 内部矛盾：风格句写 handheld，但 [Shot {num}] 是锁定机位；'
                            f'模型会两头都不听。二选一。')
                break
    for num, body, _dur in shots:
        low = body.lower()
        has_move = bool(re.search(r'push[- ]in|dolly|\btrack(?:ing)?\b|tilt|arc |crane|handheld|rack focus|pulls? back|reframe', low))
        has_static = bool(re.search(r'locked-off|locked off|\bstatic\b|fixed camera', low))
        if has_move and has_static:
            yellows.append(f'C11 [Shot {num}] 同一镜里既写运镜又写锁定，读起来矛盾。')

    return {'path': path, 'reds': reds, 'yellows': yellows,
            'nshots': len(shots), 'total': total}


_ST_GOOD = """detailed_description:
[Shot 1] (0.0-5.0s) She stands still on the wooden floor.

overall_soundscape: room tone.
"""


def _selftest():
    """自检：C9/C10 红出口 + 合规稿零红 + 文件不存在计红 + 退出码契约。

    2026-11-12 新增，并守住本轮修的两个 BUG：
      ① main 恒 return 0（有红退出码仍 0）；
      ② 文件不存在时 open() 直接抛 FileNotFoundError 崩栈。
    """
    import shutil
    import subprocess
    import tempfile

    here = os.path.abspath(__file__)
    tmp = tempfile.mkdtemp(prefix="phys_st_")
    ok = fail = 0
    n = [0]

    def run(text=None, path=None):
        if path is None:
            n[0] += 1
            path = os.path.join(tmp, "c%02d.md" % n[0])
            open(path, "w", encoding="utf-8").write(text)
        r = subprocess.run([sys.executable, here, path], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "", r.stderr or "")

    def case(name, text, want_red, codes=(), want_rc=None):
        nonlocal ok, fail
        rc, (out, err) = run(text)
        m = re.search(r"RESULT_RED=(\d+)", out)
        reds = int(m.group(1)) if m else -1
        hit = [c for c in codes if re.search(r"\b%s\b" % c, out)]
        good = (reds == 0 if want_red == 0 else reds >= want_red) and len(hit) == len(codes)
        if want_rc is not None:
            good = good and rc == want_rc
        if good:
            ok += 1
            print("  PASS  %s" % name)
        else:
            fail += 1
            print("  FAIL  %s  rc=%s reds=%s 命中=%s %s" % (name, rc, reds, hit, err.strip()[:60]))

    try:
        case("A 合规稿 → 0 红", _ST_GOOD, 0, want_rc=0)

        case("B 道具未建立 → C10",
             'detailed_description:\n[Shot 1] (0.0-5.0s) She takes the knife from the table.\n\n'
             'overall_soundscape: room tone.\n',
             1, ("C10",), want_rc=1)

        case("C 液流无断裂 → C9",
             'detailed_description:\n[Shot 1] (0.0-5.0s) Blood pours from the cut and streams down her wrist.\n\n'
             'overall_soundscape: room tone.\n',
             1, ("C9",))

        # D 退出码契约：有红必须 rc=1（本轮修的 BUG）
        case("D 有红 → 退出码 1（不是恒 0）",
             'detailed_description:\n[Shot 1] (0.0-5.0s) She takes the knife from the table.\n\n'
             'overall_soundscape: room tone.\n',
             1, want_rc=1)

        # E 文件不存在 → 计红且不崩栈
        rc, (out, err) = run(path=os.path.join(tmp, "nope.md"))
        if rc == 1 and "文件不存在" in out and "Traceback" not in err:
            ok += 1
            print("  PASS  E 文件不存在 → 计红且不崩栈")
        else:
            fail += 1
            print("  FAIL  E 文件不存在  rc=%s err=%s" % (rc, err.strip()[:60]))

        print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
        return 0 if fail == 0 else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if "--selftest" in sys.argv[1:]:
        return _selftest()
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    args = ap.parse_args()
    tr = ty = 0
    for p in args.files:
        if not os.path.isfile(p):
            # 2026-11-12 修 BUG：原版直接 audit() → read() 抛 FileNotFoundError 崩栈
            print('=' * 62)
            print('  🔴 文件不存在：%s（未校验，按红处理）' % p)
            tr += 1
            continue
        r = audit(p)
        print('=' * 62)
        print(f'物理指涉机检: {r["path"]}')
        if 'nshots' in r:
            print(f'  镜头 {r["nshots"]} · 时长 {r["total"]:g}s')
        print('-' * 62)
        for x in r['reds']:
            print(f'  🔴 {x}')
        for x in r['yellows']:
            print(f'  🟡 {x}')
        if not r['reds'] and not r['yellows']:
            print('  ✅ 通过：无撞词 / 细物可读 / 液体有断裂 / 道具已建立 / 无机位矛盾')
        print(f'红灯 {len(r["reds"])} · 黄灯 {len(r["yellows"])}')
        tr += len(r['reds'])
        ty += len(r['yellows'])
    print(f'\nRESULT_RED={tr} RESULT_YELLOW={ty}')
    # 2026-11-12 修 BUG：旧版恒 return 0，有红也不拦截 →
    # 上游 `&&` 链与 exitcode 判据全部放行。与 RESULT 行双轨契约对齐。
    return 1 if tr else 0


if __name__ == '__main__':
    sys.exit(main())
