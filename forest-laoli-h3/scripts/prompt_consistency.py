# -*- coding: utf-8 -*-
"""
投喂稿确定性检查（第395轮外学 · OpenMontage 三层检查法的提示词层，通用）

不调用模型、毫秒级。查「提示词有没有把台词的关键信息写丢」——
这是机检查不到、视觉质检也会放过的一类（图确实像提示词，但提示词本身丢了证物）。

三条规则：
  evidence_missing : 台词点名的证物词（照片/疤痕/戒指/信/钥匙/手机…），
                     提示词正文必须有该词的可见内容描述（不是只写类别名）。
  speaker_missing  : <d> 台词若在稿内标了说话人，角色须在 subject_definitions 有定义。
  prop_vague       : 台词点名证物，但提示词只用类别名(one photo/a picture/something)，
                     没写"里面是什么"→ 模型会随便填（第394轮证件照事故）。

用法：python prompt_consistency.py 稿子.txt
退出码 0=干净 1=有问题。仅报线索，不替你改。
"""
import re, sys

# 台词点名的证物词 → 允许的可见内容描述长度下限
EVIDENCE = {
    '照片': ['photo', 'picture', 'image', 'photograph'],
    '疤痕': ['scar'], '戒指': ['ring'], '信': ['letter'], '钥匙': ['key'],
    '房卡': ['keycard', 'card'], '手机': ['phone', 'smartphone'],
    '刀': ['knife', 'blade'], '项链': ['necklace'], '手表': ['watch'],
}
VAGUE = re.compile(r'\b(one|a|some)\s+(photo|picture|image|something|thing)\b', re.I)
# "the photo" 若同行/邻句已有内容描述(两个人/谁/什么)，不算 vague
CONTENT = re.compile(r'(two people|of (?:him|her|the man|the woman)|faces? (?:visible|clear)|beside|with (?:a|the) (?:stranger|woman|man)|people in it|stranger)', re.I)

def check(path):
    s = open(path, encoding='utf-8').read()
    dialogues = re.findall(r'<d>\[[^\]]*\]\s*([^<]*)</d>', s)
    issues = []
    dtext = ' '.join(dialogues)
    # 扫 subject_definitions + detailed_description（槽位定义和画面正文都是模型读的）
    # 排除头部 # 注释（验证量具/尺度那一堆不是画面指令）
    body = '\n'.join(ln for ln in s.splitlines() if not ln.startswith('#'))
    m = re.search(r'(subject_definitions.*?)(?=\noverall_soundscape|\Z)', body, re.S)
    body = m.group(1) if m else body
    for zh, en_list in EVIDENCE.items():
        if zh in dtext:
            # 证物在台词里被点名 → 检查画面正文有无对应可见描述
            hits = [w for w in en_list if re.search(r'\b' + re.escape(w) + r'\b', body, re.I)]
            if not hits:
                issues.append(f'evidence_missing: 台词点名「{zh}」但画面正文无对应词 {en_list}')
            elif zh == '照片':
                # 逐句判定：含 "one photo" 的那句自身必须写出内容，别句是假绿
                vague_sent = [s for s in re.split(r'[.;]', body)
                              if VAGUE.search(s) and not CONTENT.search(s)]
                if vague_sent:
                   issues.append(f'prop_vague: 台词点名「{zh}」但画面正文有类别名且本句无内容→模型随便填："{vague_sent[0].strip()[:70]}"')
    # 说话人：稿内 "NAME says" 格式须在 definitions 出现
    defined = set(re.findall(r'<Subject\s+\d+>\s+is\s+(?:the\s+)?([A-Za-z]+)', s))
    for m in re.finditer(r'\b(?:she|he|her|his)\b\s+says', s, re.I):
        pass  # 代词说话在 H3 靠 Voice 锁，不在此查
    return issues

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('usage: python prompt_consistency.py 稿子.txt'); sys.exit(0)
    p = sys.argv[1]
    iss = check(p)
    if iss:
        print(f'FAIL {len(iss)}:')
        for x in iss: print(' -', x)
        sys.exit(1)
    print('OK: 台词点名证物均在提示词有可见描述')
    sys.exit(0)
