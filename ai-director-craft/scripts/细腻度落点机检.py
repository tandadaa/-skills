# -*- coding: utf-8 -*-
"""细腻度落点机检（独立闸门 · 2026-11-15 立）

触发：用户「画面不够细腻」。查实两条可归因病灶（见 references/H3十秒段_生产口径装配单.md §四）：
  ① 材质参数只在 detailed_description 总述段一次性声明，镜头正文零落点
     —— §189「H3 视觉指令提及次数＝渲染权重」；§124「细节要脏，水准要齐」。
  ② 总述段明文授权「暗部无信息 / 均匀铺尘」—— 判断力内核 §125/§126/§129。

判据只判结构（有没有写出来），不判用词好坏（写得对不对归人眼）。
  D1 每个 [Shot N] 段内至少有 1 个镜头级材质/纹理物证名词   → 缺镜报红
  D2 总述段出现明文「暗部抹平」短语                          → 红
  D3 总述段出现明文「均匀铺尘」短语                          → 红
  fail-closed：解析 0 镜 / 无 detailed_description → RED，不静默放过。

用法：
  python 细腻度落点机检.py <稿子.md> [...]
  python 细腻度落点机检.py --selftest      # 合成已知答案稿双向验
末尾打印 RESULT_RED=N；退出码 1 = 有红。

⚠️ 本闸**不挂主闸 h3_submit_gate.py**：存量 10 稿多为「只在总述段写材质」的旧口径，
   挂上去会全红。是否升级为主闸维度 H，等用户拍板（见装配单 §四 挂账）。
"""
import io
import os
import re
import sys

FIELDS = ["subject_definitions", "summary", "retention_analysis",
          "detailed_description", "overall_soundscape", "non_diegetic_music"]
RE_FIELD = re.compile(r"^\s*(" + "|".join(FIELDS) + r")\s*:\s*(.*)$", re.M)
RE_SHOT = re.compile(r"\[Shot\s+(\d+)\]", re.I)

# 镜头级材质/纹理物证（开放词表，可扩；只判存在性，不判质量）
RE_TEX = re.compile(
    r"\b(paper|fibrous|fibre|fiber|fibres|fibers|deckled|ink|woven|twill|slub|weave|"
    r"hair strands?|pores?|fuzz|crease|worn|grain|metallic thread|texture|"
    r"surface detail|lit plane|brush washer)\b", re.I)

# 明文把暗部抹成「没有可读信息」（§125 暗档独大 / §129 密度断崖）
RE_FLAT_DARK = re.compile(
    r"lost in darkness|sit well below mid-grey|falls into deep shadow|"
    r"swallowed by darkness|no detail in the shadows", re.I)

# 均匀铺尘（§126：要三层粒径/虚化梯度，不要全画面等浓度一层灰）
RE_FLAT_DUST = re.compile(
    r"fine dust drifts through the beam|dust drifts evenly|"
    r"a layer of dust covers", re.I)


def split_fields(text):
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^\s*(" + "|".join(FIELDS) + r")\s*:\s*(.*)$", line)
        if m:
            cur = m.group(1)
            out[cur] = m.group(2)
        elif cur:
            out[cur] += "\n" + line
    return out


def check_text(text):
    """返回 (reds, notes)。reds 为红字串列表。"""
    reds, notes = [], []
    fields = split_fields(text)
    dd = fields.get("detailed_description")
    if not dd or not dd.strip():
        return ["无 detailed_description 或为空 → fail-closed RED"], notes

    idx = [(m.start(), m.group(1)) for m in RE_SHOT.finditer(dd)]
    pre = dd[:idx[0][0]] if idx else dd
    shots = []
    for i, (pos, num) in enumerate(idx):
        end = idx[i + 1][0] if i + 1 < len(idx) else len(dd)
        shots.append((num, dd[pos:end]))

    if not shots:
        reds.append("解析到 0 个 [Shot N] → fail-closed RED（不许静默放过）")

    # D1 每镜至少 1 个镜头级材质锚
    missing = [n for n, body in shots if not RE_TEX.search(body)]
    if missing:
        reds.append("D1 镜头级材质锚缺失：Shot %s（材质只在总述段声明 → 渲染权重落不到镜内，§189）"
                    % ", ".join(missing))
    else:
        notes.append("D1 %d/%d 镜有镜头级材质锚" % (len(shots), len(shots)))

    # D2 / D3 总述段明文授权
    d2 = RE_FLAT_DARK.findall(pre)
    if d2:
        reds.append("D2 总述段明文抹平暗部 %s → 暗档独大/密度断崖（§125/§129）" % sorted(set(x.lower() for x in d2)))
    d3 = RE_FLAT_DUST.findall(pre)
    if d3:
        reds.append("D3 总述段均匀铺尘 %s → 要三层粒径梯度（§126）" % sorted(set(x.lower() for x in d3)))
    return reds, notes


def check_file(path):
    with io.open(path, "r", encoding="utf-8", errors="ignore") as f:
        return check_text(f.read())


# ---------------- 合成已知答案稿 · 双向验 ----------------
_ST_PRE_OK = (
    "A rendered 3D CG frame. One hard pool of light falls from the upper left. "
    "Two large out-of-focus dust motes drift close to the lens, fine suspended particles fill the middle "
    "of the beam, and the far end fades gradually into shadow. The mid-ground stays readable as separated "
    "low-contrast shapes; the lit plane, the mid-tone shapes and one dark recess give three brightness steps. "
    "The skin still reads as CG, never airbrushed, with no harsh specular hotspots and nothing between "
    "live-action and anime."
)
_ST_S1 = ("[Shot 1] (0.0-1.5s) A macro close-up: the paper fibres show along the deckled edge and the fresh "
          "ink sits raised above the dry old stroke. The cut lands on the stopped fingertip.")
_ST_S2 = ("[Shot 2] (1.5-4.0s) A medium: the rim light picks out individual hair strands and a faint slub in "
          "the woven collar. Her fingertip stops dead on the tablet.")


def _doc(pre, s1, s2, with_shots=True):
    body = "detailed_description:\n" + pre + "\n\n"
    if with_shots:
        body += s1 + "\n\n" + s2 + "\n\n"
    return "```text\n" + body + "overall_soundscape:\nroom tone.\n```"


def _selftest():
    ok, fail = 0, 0

    def case(name, doc, want_red):
        nonlocal ok, fail
        reds, _ = check_text(doc)
        got = len(reds) > 0
        good = (got == want_red)
        print("  %s  %-52s reds=%d" % ("PASS" if good else "FAIL", name, len(reds)))
        if good:
            ok += 1
        else:
            fail += 1

    # 正常态
    case("N1 正常稿：镜内有材质锚 + 暗部有层次 + 三层尘", _doc(_ST_PRE_OK, _ST_S1, _ST_S2), False)
    case("N2 去油/画风否定式不误报（特异性）",
         _doc(_ST_PRE_OK + " No cel shading, no ink outline, no photographic grain.", _ST_S1, _ST_S2), False)
    # 各退化态
    case("D1 抽掉全部镜头级材质锚 → 红",
         _doc(_ST_PRE_OK,
              "[Shot 1] (0.0-1.5s) A macro close-up: the tablet fills the frame and no face is in it. "
              "The cut lands on the stopped fingertip.",
              "[Shot 2] (1.5-4.0s) A medium: her face is the only face in frame. "
              "Her fingertip stops dead on the tablet."), True)
    case("D2 恢复「lost in darkness」→ 红",
         _doc(_ST_PRE_OK + " The far wall and the book shelves are lost in darkness.", _ST_S1, _ST_S2), True)
    case("D3 恢复「fine dust drifts through the beam」→ 红",
         _doc(_ST_PRE_OK + " Fine dust drifts through the beam.", _ST_S1, _ST_S2), True)
    case("D4 恢复「large areas sit well below mid-grey」→ 红",
         _doc(_ST_PRE_OK + " Large areas of the frame sit well below mid-grey.", _ST_S1, _ST_S2), True)
    case("D5 抽掉 [Shot N] 全标记 → fail-closed 红",
         _doc(_ST_PRE_OK, _ST_S1, _ST_S2, with_shots=False), True)
    case("D6 无 detailed_description → fail-closed 红",
         "```text\nsummary:\nA woman reads a tablet.\n```", True)
    print("\nSELFTEST %d/%d %s" % (ok, ok + fail, "PASS" if fail == 0 else "FAIL"))
    return 0 if fail == 0 else 1


def main():
    argv = sys.argv[1:]
    if "--selftest" in argv:
        return _selftest()
    paths = [a for a in argv if not a.startswith("--")]
    if not paths:
        print(__doc__)
        return 2
    all_reds = []
    for p in paths:
        if not os.path.exists(p):
            print("[红] 文件不存在: %s" % p)
            all_reds.append(p)
            continue
        reds, notes = check_file(p)
        print("===== %s =====" % os.path.basename(p))
        for n in notes:
            print("  [note] %s" % n)
        for r in reds:
            print("  [红] %s" % r)
        if not reds:
            print("  0 红")
        all_reds += reds
    print("RESULT_RED=%d" % len(all_reds))
    return 1 if all_reds else 0


if __name__ == "__main__":
    sys.exit(main())
