#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
逐字稿校验.py —— 扒剧引擎的「忠实度门禁」

为什么要有它
  teardown 的链路是：字幕 → srt_to_script.py → 逐字稿（人工/模型分说话人、合并、纠错）。
  最后这一步没有任何校验：漏了句没人知道，编了一句也没人知道，
  同一个人被拆成两个名字更没人知道。而下游的剧本、分镜全建立在这份逐字稿上——
  扒错了，一路错到底。

它做什么（拿原始字幕当唯一基准）
  V1 漏句      ：字幕里有、逐字稿里找不到 → 漏
  V2 无源句    ：逐字稿里有、字幕里找不到 → 编造/改写过度
  V3 碎片说话人：某人名下 ≤2 句 → 极可能是同人裂变（换角度/变形态被拆成新角色）
  V4 复读      ：连续重复句 → ASR 卡带或合并错误
  V5 断层      ：字幕相邻间隔 > 3.5s → 疑似漏字幕或纯动作段，需定点复核

用法
  python 逐字稿校验.py --srt 字幕.srt --script 逐字稿.md
  python 逐字稿校验.py --selftest

输出
  忠实度（%）、问题清单、RESULT_RED= / RESULT_YELLOW=
"""
import sys, os, re, argparse, difflib
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

CJK = re.compile(r'[\u4e00-\u9fff]')
KEEP = re.compile(r'[\u4e00-\u9fffa-zA-Z0-9]')
TS = re.compile(r'(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})')


def norm(s):
    """只保留汉字与字母数字，抹掉标点空格，便于比对。"""
    return ''.join(KEEP.findall(s or '')).lower()


def parse_srt(path):
    raw = open(path, 'r', encoding='utf-8-sig', errors='ignore').read().replace('\r\n', '\n')
    cues = []
    for blk in re.split(r'\n\s*\n', raw):
        m = TS.search(blk)
        if not m:
            continue
        start = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000
        end = int(m.group(5)) * 3600 + int(m.group(6)) * 60 + int(m.group(7)) + int(m.group(8)) / 1000
        text = blk[m.end():].strip()
        text = re.sub(r'<[^>]+>', '', text)          # 去 <i> 之类
        text = re.sub(r'\{\\[^}]*\}', '', text)       # 去 ASS 覆盖码
        text = text.replace('\n', ' ')
        if norm(text):
            cues.append({'start': start, 'end': end, 'text': text, 'norm': norm(text)})
    return cues


def parse_script(path):
    """从逐字稿里抽句子 + 说话人。容忍模板差异：只要有人名标签和时间码就抓。"""
    lines = open(path, 'r', encoding='utf-8-sig', errors='ignore').read().split('\n')
    out = []
    in_code = False
    for ln in lines:
        s = ln.strip()
        if s.startswith('```'):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not s or s.startswith(('#', '|', '>', '---', '【', '〔')):
            continue
        if s.startswith('*') and s.endswith('*') and len(s) < 20:
            continue
        speaker = ''
        m = re.match(r'^\[([^\]]{1,12})\]\s*(.*)$', s)              # [角色名] 台词
        if m:
            speaker, s = m.group(1), m.group(2)
        else:
            m = re.match(r'^\**([\u4e00-\u9fffA-Za-z0-9·（）()]{1,14})\**\s*[:：]\s*(.*)$', s)  # 角色名：台词
            if m:
                cand = m.group(1)
                if cand not in ('字幕提取通道', '进场门禁通道', '本集性质', '片名', '总时长', '扒稿日期'):
                    speaker, s = cand, m.group(2)
        s = re.sub(r'^\d{1,2}:\d{2}(:\d{2})?[.,]?\d{0,3}\s*', '', s)   # 去行首时间码
        s = re.sub(r'^[（(][^）)]{0,12}[）)]\s*', '', s)                 # 去 (OS) 之类
        for sent in re.split(r'[。！？!?…；;]+', s):
            sent = sent.strip(' “”"\'、，,')
            if len(norm(sent)) >= 2:
                out.append({'speaker': speaker, 'text': sent, 'norm': norm(sent)})
    return out


def best_match(target, pool, pool_norm_blob):
    """先做包含判断（快），再做相似度（准）。返回 (命中与否, 最高相似度)。"""
    if target in pool_norm_blob:
        return True, 1.0
    best = 0.0
    n = len(target)
    for p in pool:
        if not p:
            continue
        # 长度差太远的跳过，省时间
        if abs(len(p) - n) > max(6, n * 0.8):
            continue
        r = difflib.SequenceMatcher(None, target, p).ratio()
        if r > best:
            best = r
            if best >= 0.92:
                break
    return best >= 0.70, best


def audit(srt_path, script_path):
    cues = parse_srt(srt_path)
    sents = parse_script(script_path)
    reds, yellows = [], []

    if not cues:
        return {'reds': ['字幕文件没解析出任何一句（检查格式是否 SRT/VTT）'], 'yellows': [],
                'stats': {}}
    if not sents:
        return {'reds': ['逐字稿没解析出任何一句（检查格式）'], 'yellows': [], 'stats': {}}

    cue_norms = [c['norm'] for c in cues]
    sent_norms = [s['norm'] for s in sents]
    cue_blob = '\u0000'.join(cue_norms)
    sent_blob = '\u0000'.join(sent_norms)

    # V1 漏句
    missing = []
    for c in cues:
        ok, r = best_match(c['norm'], sent_norms, sent_blob)
        if not ok:
            missing.append((c['start'], c['text']))
    miss_rate = len(missing) / len(cues)

    # V2 无源句
    invented = []
    for s in sents:
        ok, r = best_match(s['norm'], cue_norms, cue_blob)
        if not ok:
            invented.append((s['speaker'], s['text']))
    inv_rate = len(invented) / len(sents)

    # V3 碎片说话人
    by_spk = Counter(s['speaker'] for s in sents if s['speaker'])
    frag = [k for k, v in by_spk.items() if v <= 2]

    # V4 连续复读
    dup = []
    for i in range(1, len(sents)):
        if sents[i]['norm'] == sents[i - 1]['norm'] and len(sents[i]['norm']) >= 3:
            dup.append(sents[i]['text'])

    # V5 断层
    gaps = []
    for i in range(1, len(cues)):
        g = cues[i]['start'] - cues[i - 1]['end']
        if g > 3.5:
            gaps.append((cues[i - 1]['end'], g))

    # 判定
    if miss_rate > 0.05:
        reds.append(f'V1 漏句 {len(missing)}/{len(cues)} = {miss_rate*100:.1f}%（阈值 5%）'
                    f'——逐字稿缺内容，下游剧本会直接缺情节')
    elif missing:
        yellows.append(f'V1 漏句 {len(missing)}/{len(cues)} = {miss_rate*100:.1f}%（<5%，可接受但要复核）')

    if inv_rate > 0.03:
        reds.append(f'V2 无源句 {len(invented)}/{len(sents)} = {inv_rate*100:.1f}%（阈值 3%）'
                    f'——逐字稿出现字幕里没有的内容，属于编造或改写过度')
    elif invented:
        yellows.append(f'V2 无源句 {len(invented)}/{len(sents)} = {inv_rate*100:.1f}%（<3%）')

    if frag:
        yellows.append(f'V3 碎片说话人 {len(frag)} 个（名下 ≤2 句）：' + '、'.join(frag[:8]) +
                       ' —— 优先怀疑「同人裂变」（换角度/变形态被拆成新角色）')

    if dup:
        yellows.append(f'V4 连续复读 {len(dup)} 处：' + ' / '.join(dup[:3]))

    if gaps:
        ratio = len(gaps) / max(1, len(cues) - 1)
        msg = (f'V5 字幕断层 {len(gaps)} 处（>3.5s），最长 {max(g for _, g in gaps):.1f}s'
               f'——可能是漏字幕，也可能是纯动作段，需定点复核')
        (reds if ratio > 0.25 else yellows).append(msg)

    fidelity = max(0.0, 1 - miss_rate) * max(0.0, 1 - inv_rate)
    return {'reds': reds, 'yellows': yellows,
            'stats': {'cues': len(cues), 'sents': len(sents), 'speakers': len(by_spk),
                      'missing': missing, 'invented': invented, 'frag': frag, 'dup': dup,
                      'gaps': gaps, 'fidelity': fidelity}}


def report(r, srt_path, script_path):
    st = r['stats']
    print('=' * 62)
    print(f'逐字稿校验: {os.path.basename(script_path)}  ←基准→  {os.path.basename(srt_path)}')
    print('-' * 62)
    if not st:
        for x in r['reds']:
            print(f'  🔴 {x}')
        print(f'\nRESULT_RED={len(r["reds"])} RESULT_YELLOW={len(r["yellows"])}')
        return
    print(f'  字幕 {st["cues"]} 句 · 逐字稿 {st["sents"]} 句 · 说话人 {st["speakers"]} 人')
    print(f'  忠实度 {st["fidelity"]*100:.1f}%  '
          f'（漏 {len(st["missing"])} · 无源 {len(st["invented"])}）')
    print('-' * 62)
    for x in r['reds']:
        print(f'  🔴 {x}')
    for x in r['yellows']:
        print(f'  🟡 {x}')
    if not r['reds'] and not r['yellows']:
        print('  ✅ 通过：无漏句 / 无编造 / 无碎片说话人 / 无复读')
    if st['missing']:
        print('-' * 62)
        print('  漏句样例（前 8）：')
        for t, txt in st['missing'][:8]:
            print(f'    {int(t//60):02d}:{int(t%60):02d}  {txt[:48]}')
    if st['invented']:
        print('-' * 62)
        print('  无源句样例（前 8）：')
        for spk, txt in st['invented'][:8]:
            print(f'    [{spk or "未标"}] {txt[:48]}')
    print('=' * 62)


def selftest():
    import tempfile
    d = tempfile.mkdtemp()
    srt = os.path.join(d, 't.srt')
    scr = os.path.join(d, 't.md')
    srt_txt = """1
00:00:01,000 --> 00:00:03,000
你可算回来了。

2
00:00:04,000 --> 00:00:06,000
我等你三天了。

3
00:00:12,000 --> 00:00:14,000
这里交给我。

4
00:00:15,000 --> 00:00:17,000
你走吧。
"""
    scr_txt = """# 逐字稿

[涂山瑶] 你可算回来了。
[褐衣男] 我等你三天了。这里交给我。
[独眼] 你走吧。
"""
    open(srt, 'w', encoding='utf-8').write(srt_txt)
    open(scr, 'w', encoding='utf-8').write(scr_txt)
    r = audit(srt, scr)
    st = r['stats']
    ok = True
    # 期望：漏 0、无源 0，但 [独眼] 只有 1 句 → 应报碎片
    if len(st['missing']) != 0:
        print('✗ 漏句应为 0，实际', len(st['missing'])); ok = False
    if len(st['invented']) != 0:
        print('✗ 无源应为 0，实际', len(st['invented'])); ok = False
    if not any('V3' in y for y in r['yellows']):
        print('✗ 应报 V3 碎片说话人'); ok = False
    if not any('V5' in y for y in r['yellows'] + r['reds']):
        print('✗ 应报 V5 断层（4-6s 与 12s 之间 6s 空档）'); ok = False

    # 反例：漏一句 + 编一句
    scr2 = os.path.join(d, 't2.md')
    open(scr2, 'w', encoding='utf-8').write("[甲] 你可算回来了。\n[乙] 我等你整整三天了。\n[丙] 这是我编的一句台词。\n")
    r2 = audit(srt, scr2)
    if len(r2['stats']['invented']) < 1:
        print('✗ 应检出至少 1 句无源'); ok = False
    if not any('V1' in x for x in r2['reds'] + r2['yellows']):
        print('✗ 应检出漏句'); ok = False

    print('SELFTEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--srt', default='')
    ap.add_argument('--script', default='')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if not a.srt or not a.script:
        print('用法: python 逐字稿校验.py --srt 字幕.srt --script 逐字稿.md')
        sys.exit(2)
    r = audit(a.srt, a.script)
    report(r, a.srt, a.script)
    print(f'\nRESULT_RED={len(r["reds"])} RESULT_YELLOW={len(r["yellows"])}')
    sys.exit(1 if r['reds'] else 0)


if __name__ == '__main__':
    main()
