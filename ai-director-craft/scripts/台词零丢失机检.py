# -*- coding: utf-8 -*-
"""
台词零丢失机检.py · 「剧本 ↔ 投喂稿」台词对照校验器（H3 适配版）
用法：
    python 台词零丢失机检.py --script <剧本.md> --feed <投喂稿.md> [--names 角色A,角色B] [--thr 0.55]
    python 台词零丢失机检.py --self-test

来源：manju-laoli-skill V7.5.0-SLIM sd-feed-engine/scripts/script_feed_diff.py（MIT），
      2026-11-10 由本工作区 H3 适配——投喂侧解析从 Seedance 七段式改为 H3 <d>[角色]台词</d>，
      并支持角色名自动识别；4-gram 覆盖率与最长公共子串逻辑连同其已修 bug（超短台词
      包含判定 / 纯标点台词原文匹配 / 台词内嵌引号贪婪截断）一并保留。

目的：拦截「台词零擅删契约」（references/manju补强/台词零擅删契约_精要.md）的机械侧——
      投喂稿可以压动作行、并镜头，但剧本台词不得凭空缺失。
      缺失即报 FAIL（退出码 2）；弱匹配人工复核（退出码 1）。
"""
import re, sys, io, argparse, os

if __name__ == '__main__' and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')


def norm(s):
    """归一化：去标点/空白，只留汉字字母数字"""
    return re.sub(r'[^\u4e00-\u9fffA-Za-z0-9]', '', s)


# ---------- 剧本侧 ----------

def detect_names(txt):
    """自动识别角色名：剧本行前缀出现 >=1 次的 `角色（提示）：` / `角色：` 引导词。"""
    cnt = {}
    for m in re.finditer(r'^([^\s：:【（《「"\'0-9]{1,15})（[^）]*）\s*[:：]', txt, re.M):
        cnt[m.group(1)] = cnt.get(m.group(1), 0) + 1
    for m in re.finditer(r'^([^\s：:【（《「"\'0-9]{1,15})\s*[:：]\s*["「]', txt, re.M):
        cnt[m.group(1)] = cnt.get(m.group(1), 0) + 1
    # 排除常见非角色引导词
    for bad in ('台词', '旁白', '声音', '画外', 'OS', '镜头', '画面', '注意', '说明'):
        cnt.pop(bad, None)
    return [n for n, c in cnt.items() if c >= 1]


def parse_script(path, names=None):
    """抽上游台词：(角色, 提示, 台词原文)。支持剧本格式与分镜稿格式；names 为空则自动识别。"""
    with io.open(path, encoding='utf-8', errors='ignore') as source:
        txt = source.read()
    if not names:
        names = detect_names(txt)
    if not names:
        raise SystemExit('❌ 剧本侧未识别到任何角色名，请用 --names 手动指定（逗号分隔）')
    out = []
    name_pat = '|'.join(re.escape(n) for n in names)
    # 分镜稿格式：台词：角色（提示）："..."
    if re.search(r'^台词：', txt, re.M):
        for m in re.finditer(r'^台词：(.+)$', txt, re.M):
            seg = m.group(1)
            for q in re.finditer(r'(' + name_pat + r')(（[^）]*）)?[:：]"(.*)"', seg):
                out.append((q.group(1), (q.group(2) or '').strip('（）'), q.group(3)))
        return out
    # 剧本格式：角色（提示）：台词
    for m in re.finditer(r'^(' + name_pat + r')(（[^）]*）)?\s*[:：](.+)$', txt, re.M):
        t = m.group(3).strip().strip('「」"')
        if not t or t.startswith('▲') or t.startswith('△'):
            continue
        out.append((m.group(1), (m.group(2) or '').strip('（）'), t))
    return out


# ---------- 投喂侧（H3 适配）----------

def parse_feed(path):
    """抽 H3 投喂稿台词：(角色, 语气, 台词原文)。
    主格式：<d>[角色]台词</d>（语气可并入方括号后缀，不参与对照）；兼容 [角色·语气] 写法。"""
    with io.open(path, encoding='utf-8', errors='ignore') as source:
        txt = source.read()
    out = []
    for m in re.finditer(r'<d>\s*\[([^\]]+)\](.*?)</d>', txt, re.S):
        role_raw, line = m.group(1).strip(), m.group(2).strip()
        role = re.split(r'[·•|]', role_raw)[0].strip()
        line = re.sub(r'\s+', ' ', line)
        if line:
            out.append((role, '', line))
    if not out:
        # 兜底：裸剧本里 `角色（提示）："台词"` 形式也当投喂侧可对照
        out = _parse_generic_quoted(txt)
    return out


def _parse_generic_quoted(txt):
    out = []
    for m in re.finditer(r'^([^\s：:【（《「"\'0-9]{1,15})(（[^）]*）)?\s*[:：]\s*["「](.+)["」]\s*$', txt, re.M):
        out.append((m.group(1), (m.group(2) or '').strip('（）'), m.group(3)))
    return out


# ---------- 对照核心（沿自 manju，含已修 bug）----------

def ngram_cov(a, b, n=4):
    """a 的 n-gram 有多大比例出现在 b 中（对「长句拆多镜」友好，是缺失判定的主判据）"""
    a, b = norm(a), norm(b)
    if len(a) < n:
        return 1.0 if (a and a in b) else 0.0
    grams = [a[i:i + n] for i in range(len(a) - n + 1)]
    return sum(1 for g in grams if g in b) / len(grams)


def best_match(line, pool, thr=0.55):
    """在 pool 中找与 line 最相似的投喂台词（按最长公共子串比率）"""
    a = norm(line)
    if not a:
        return None, 0.0
    best, score = None, 0.0
    for item in pool:
        b = norm(item[2])
        if not b:
            continue
        # 超短台词（≤3 字，如「嗯。」「怎么？」）走包含判定——最长公共子串会误判 0
        if len(a) <= 3 or len(b) <= 3:
            s = 1.0 if (a in b or b in a) else 0.0
            if s > score:
                best, score = item, s
            continue
        short, long_ = (a, b) if len(a) <= len(b) else (b, a)
        lo, hi = 0, 0
        for i in range(len(short)):
            for j in range(i + 3, len(short) + 1):
                if short[i:j] in long_:
                    if j - i > hi - lo:
                        lo, hi = i, j
        ov = hi - lo
        s = ov / max(len(a), 1)
        if s > score:
            best, score = item, s
    return (best, score) if score >= thr else (None, score)


def run_compare(script, feed, thr):
    """核心对照：返回 (missing, weak, extra, lines)。script/feed 为 (role, hint, line) 列表。"""
    missing, weak, lines = [], [], []
    feed_all = norm("".join(x[2] for x in feed))
    for i, (role, hint, line) in enumerate(script, 1):
        if not norm(line):
            # 纯标点/符号台词（如「……」沉默标注）：按原文匹配，防误报缺失
            s = 1.0 if line.strip() in "".join(x[2] for x in feed) else 0.0
        else:
            s = ngram_cov(line, feed_all, 4)
        if s < 0.5:
            missing.append((i, role, hint, line, s)); tag = '❌ 缺失'
        elif s < 0.85:
            weak.append((i, role, line, s)); tag = '⚠ 部分覆盖 %.2f' % s
        else:
            tag = '✓ %.2f' % s
        lines.append('%2d. [%s] %s：%s' % (i, tag, role, line[:46]))
    extra = 0
    for role, tone, line in feed:
        if not norm(line):
            if any(line.strip() == x[2].strip() for x in script):
                continue
        elif any(best_match(line, [x], thr)[0] for x in script):
            continue
        found = False
        for x in script:
            bm, _bs = best_match(x[2], [(role, tone, line)], thr)
            if bm:
                found = True
                break
        if not found:
            extra += 1
            lines.append('   + 投喂独有 %s（%s）：%s' % (role, tone, line[:40]))
    return missing, weak, extra, lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--script', required=True)
    ap.add_argument('--feed', required=True)
    ap.add_argument('--names', default=None, help='逗号分隔角色名；缺省自动识别')
    ap.add_argument('--thr', type=float, default=0.55)
    a = ap.parse_args()
    for p in (a.script, a.feed):
        if not os.path.isfile(p):
            print('❌ 文件不存在：%s' % p); sys.exit(3)
    script = parse_script(a.script, a.names.split(',') if a.names else None)
    feed = parse_feed(a.feed)
    print('=== 剧本↔投喂 台词对照（H3 版）===')
    print('剧本：%s（%d 句）' % (os.path.basename(a.script), len(script)))
    print('投喂：%s（%d 句）\n' % (os.path.basename(a.feed), len(feed)))
    missing, weak, extra, lines = run_compare(script, feed, a.thr)
    for ln in lines:
        print(ln)
    print('\n=== 汇总 ===')
    print('剧本 %d 句 / 投喂 %d 句' % (len(script), len(feed)))
    print('❌ 缺失 %d 句 / ⚠ 弱匹配 %d 句 / 投喂独有 %d 句' % (len(missing), len(weak), extra))
    if missing:
        print('\n★ 缺失明细（台词零擅删契约：必须补进投喂稿，或出「精简建议清单」征询用户）：')
        for i, role, hint, line, _s in missing:
            print('   剧本第 %d 句 · %s%s：%s' % (i, role, ('（' + hint + '）') if hint else '', line))
    # 库级契约：所有门禁输出标准 RESULT_ 行，供 流水线.py / 一键体检.py 精确汇总
    # （缺句=红，弱匹配=黄；只靠退出码会把弱匹配误算成 1 红）
    print('RESULT_RED=%d RESULT_YELLOW=%d' % (len(missing), len(weak)))
    sys.exit(2 if missing else (1 if weak else 0))


def self_test():
    ok = True
    def chk(cond, msg):
        nonlocal ok
        if not cond:
            print('FAIL self-test: %s' % msg); ok = False
    chk(norm("你好，世界！A1") == "你好世界A1", "norm 未剥离标点")
    chk(abs(ngram_cov("他推开门走了进去", "他推开门走了进去") - 1.0) < 1e-9, "ngram_cov 自比对不为 1.0")
    chk(ngram_cov("他推开门走了进去", "完全不同的一句话内容") < 0.2, "ngram_cov 对无关句给了不应有的相似度")
    chk(ngram_cov("嗯", "他说嗯了一声") == 1.0, "超短台词包含判定失效")
    hit, _ = best_match("嗯。", [("林风", "", "嗯")])
    chk(hit is not None, "best_match 未匹配到超短台词")
    hit2, _ = best_match("这句话在池子里根本不存在吧", [("林风", "", "今天天气不错")])
    chk(hit2 is None, "best_match 对无关句误匹配")
    # H3 解析
    tmp_h3 = '<d>[沈九]你到底想干什么？</d>\n<d>[老陈·低声]别问了。</d>'
    feed = _parse_generic_quoted("") or []
    import re as _re
    parsed = [(m.group(1), '', m.group(2)) for m in _re.finditer(r'<d>\s*\[([^\]]+)\](.*?)</d>', tmp_h3, _re.S)]
    # 直接测 parse_feed 需要文件；此处测正则本体
    chk(len(parsed) == 2 and parsed[0][0] == '沈九' and parsed[1][0].split('·')[0] == '老陈', "H3 <d> 解析失败")
    # 端到端：全量承接 → 0 缺失
    script = [('沈九', '', '你到底想干什么'), ('老陈', '', '别问了')]
    m1, w1, e1, _ = run_compare(script, parsed, 0.55)
    chk(not m1 and not w1, "全量承接被误报缺失")
    # 端到端：抽掉一句 → 必须抓到
    m2, _w2, _e2, _ = run_compare(script, parsed[:1], 0.55)
    chk(len(m2) == 1 and m2[0][1] == '老陈', "缺句未被抓获（假绿）")
    print('[+] self-test PASSED' if ok else 'FAIL self-test')
    return ok


if __name__ == '__main__':
    if '--self-test' in sys.argv:
        sys.exit(0 if self_test() else 1)
    main()
