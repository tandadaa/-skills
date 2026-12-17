# -*- coding: utf-8 -*-
"""
判据证据分级扫描器（第394轮后 · 用户"库里很多没验过，不能当标准答案"令）

规则（保守，宁降不升）：
  以文件的 ## / ### 标题为条目单元，扫该节正文的证据信号：
    - 独立复现 >=3 次        -> A  （可当默认口径，仍可推翻）
    - 独立复现 2 次 / 本机真跑 / A/B 臂对照 / 量具 / 抽帧 / ASR -> B（用前现验）
    - 待验 / 构想 / 未本机验 / n=0 / 纯外学无本机跑 -> C（纯假设）
    - 有轮次但只有泛"实测"词 -> B（弱证据，标记 weak）
    - 无任何实证信号           -> D（纸面/原则/规格，最不可信）
    - 元信息/历史全景/修订史/目录 -> N-A（不适用）
  外学是"来源"不是"证据"：标题带外学但正文有本机真跑信号 -> B；只有外学无真跑 -> C。

输出：
  references/判据证据总台账.md  （查库第一入口，按等级分组）
  references/判据证据总台账.json（机器可读）

重跑：python evidence_grade.py [库根路径]
"""
import os, re, json, sys, collections

REF = sys.argv[1] if len(sys.argv) > 1 else r"C:/Users/谭/.workbuddy/skills/forest-laoli-h3/references"
OUT_MD = os.path.join(REF, "判据证据总台账.md")
OUT_JSON = os.path.join(REF, "判据证据总台账.json")

HEAD_RE = re.compile(r'^(#{2,3})\s+(.*)$')
ROUND_RE = re.compile(r'第\s*(\d{2,4})\s*轮')
REPRO_DEC = re.compile(r'([三四五两二]|\d+)\s*次独立复现')
REPRO_ANY = re.compile(r'独立复现')
TRUE_RUN = re.compile(r'真跑|[二三四五六]臂|A/B\s*(?:臂|两|对照)|A\s+vs\s+B|对照|量具|抽帧|ASR|ffmpeg|起句|MAE|余弦相似')
WEAK_TEST = re.compile(r'实测|实证|用户确认|实跑|已验')
EXTERNAL = re.compile(r'外学|外网|external|对标|豆包第')
PENDING = re.compile(r'待验|构想|推测|假设|未本机|未验|n=0|纯理论|尚未')
META = re.compile(r'历史全景|修订|目录|索引|变更记录|changelog|如何|读法|说明|总览|前言|附录', re.I)


def grade_of(title, body):
    t = (title or '') + '\n' + (body or '')
    rounds = [int(x) for x in ROUND_RE.findall(t)]
    last_round = max(rounds) if rounds else None

    # 元信息条目不参与分级
    if META.search(title) and not (TRUE_RUN.search(t) or REPRO_ANY.search(t)):
        return 'N-A', '—', last_round, '元信息/说明，非判据'

    # 待验/构想优先（即使带轮次也不当证据）
    if PENDING.search(t) and not REPRO_ANY.search(t) and not TRUE_RUN.search(t):
        return 'C', '0', last_round, '标待验/构想/未本机验'

    # 独立复现次数
    m = REPRO_DEC.search(t)
    if m:
        s = m.group(1)
        cn = {'三':3,'四':4,'五':5,'两':2,'二':2}
        n = cn.get(s, int(s) if s.isdigit() else 0)
        if n >= 3:
            return 'A', str(n), last_round, f'独立复现>=3次({s}次)'
        return 'B', str(n), last_round, f'独立复现{n}次(未达3)'
    if REPRO_ANY.search(t):
        return 'B', '>=2', last_round, '有"独立复现"字样但未写次数'

    # 本机真跑信号（外学是来源，不算反证）
    if TRUE_RUN.search(t):
        sig = '真跑/对照/量具信号'
        if EXTERNAL.search(t):
            sig += '（含外学来源，已本机跑）'
        return 'B', '1(或A/B臂)', last_round, sig

    # 只有泛实测词 + 轮次
    if WEAK_TEST.search(t) and last_round:
        return 'B', '1(弱)', last_round, '仅轮次+泛实测词，弱证据'

    # 纯外学无本机跑
    if EXTERNAL.search(t):
        return 'C', '0', last_round, '仅外学/对标，无本机真跑信号'

    return 'D', '—', last_round, '无实证信号（原则/规格/纸面陈述）'


def scan_file(path):
    lines = open(path, encoding='utf-8').read().splitlines()
    items, cur = [], None
    for ln in lines:
        m = HEAD_RE.match(ln)
        if m:
            if cur: items.append(cur)
            cur = {'level': len(m.group(1)), 'title': m.group(2).strip(), 'body': []}
        elif cur is not None:
            cur['body'].append(ln)
    if cur: items.append(cur)

    out = []
    fn = os.path.basename(path)
    for it in items:
        # 跳过纯元信息标题（一级 # 已在 HEAD_RE 外）
        title = it['title']
        if title.lower().startswith(('如何读','读法','目录','更新日志')):
            continue
        body = '\n'.join(it['body'])
        g, n, rnd, why = grade_of(title, body)
        out.append({'file': fn, 'title': title, 'level': it['level'],
                    'grade': g, 'n': n, 'round': rnd, 'why': why,
                    'chars': len(body)})
    return out


def main():
    files = sorted(f for f in os.listdir(REF) if f.endswith('.md') and not f.startswith('判据证据总台账'))
    allitems = []
    for f in files:
        allitems += scan_file(os.path.join(REF, f))

    cnt = collections.Counter(x['grade'] for x in allitems)
    order = ['A','B','C','D','N-A']

    md = []
    md.append('# 判据证据总台账（机器初筛 · 非标准答案）\n')
    md.append('> **查库第一入口（仅限 `forest-laoli-h3/references`）**。任何判据在用前先看这里的等级。\n')
    md.append('> 🚩 **覆盖边界**：本台账只扫 `forest-laoli-h3/references` 下的 md（当前 64 篇）。'
              '全库 13 个技能约 409 篇 md，其余 12 个技能（含 `ai-director-craft/references` 205 篇）'
              '**不在扫描范围、无证据分级**，不得因「台账里没有」就推断判据无效或有效。\n')
    md.append('> ⚠️ 等级是脚本按正文证据词**保守初筛**（宁降不升），不是重新验过。'
              'A 级＝本机≥3次独立复现，可当默认口径但仍可推翻；'
              'B 级＝本机单次真跑/对照，用前现验；'
              'C 级＝待验/构想/纯外学，禁当尺；'
              'D 级＝纸面原则无实证，最不可信。'
              '**「库里有」≠「对」。**\n')
    md.append(f'> 扫描：{len(files)} 文件 / {len(allitems)} 条目 · 生成 by `evidence_grade.py` · 可重跑\n')
    md.append('\n## 分布\n')
    md.append('| 等级 | 条目数 | 含义 | 用前动作 |\n|---|---|---|---|\n')
    meaning = {'A':'本机≥3次独立复现','B':'本机单次真跑/对照/弱实测','C':'待验/构想/纯外学','D':'纸面原则无实证','N-A':'元信息非判据'}
    act = {'A':'可当默认口径，仍可推翻','B':'现验（重跑或人眼）','C':'禁用，除非本机跑过','D':'禁用，当线索不当尺','N-A':'—'}
    for g in order:
        md.append(f'| {g} | {cnt.get(g,0)} | {meaning[g]} | {act[g]} |\n')

    for g in ['A','B','C','D']:
        md.append(f'\n## {g} 级\n')
        md.append('| 文件 | 节 | 样本量 | 最后轮 | 证据依据 |\n|---|---|---|---|---|\n')
        sel = [x for x in allitems if x['grade'] == g]
        sel.sort(key=lambda x: (x['file'], x['title']))
        for x in sel:
            t = x['title'].replace('|','/')[:90]
            md.append(f"| {x['file']} | {t} | {x['n']} | {x['round'] or '—'} | {x['why']} |\n")

    open(OUT_MD, 'w', encoding='utf-8').write(''.join(md))
    json.dump({'counts': dict(cnt), 'items': allitems}, open(OUT_JSON,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
    print('scanned', len(files), 'files /', len(allitems), 'items')
    print('grades', dict(cnt))
    print('md ->', OUT_MD)


if __name__ == '__main__':
    main()
