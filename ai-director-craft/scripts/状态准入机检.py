#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
状态准入机检.py —— 把 §24.9「未过校验的上一镜不许作为本镜起点」编译成红灯。

来源（判断力内核 §24.9，2026-11-06 第五轮 · ATAS / arXiv 2610.20571）：
    ATAS 把 f(成片许可) / r(配准到共享坐标) / a(状态准入) 分开判，只有全 1
    才把观测写进 W_{t+1}，否则 W_{t+1}=W_t。原文「A rejected observation
    remains in the film but is not state evidence」。
    → 一镜校验没过，它可以留在成片里，但**不许被后续镜头继承**
      （不许从它取尾帧／末态／参考图／道具外观）。
    本地实例：翻车实证库.md:160 蚂蚁字／乱码随参考图进 Ref2VA 被当成
    「道具长这样」，污染后续所有镜头 —— 正是 f=1, r=0 却让它当了状态。

**不新增必填字段**。只读已有的申报与已有的工具输出：
  1) 显式申报（稿内 / 台账 / 帧桥卡）：
       `状态准入: FAIL|PASS`  /  `校验: 未过|回炉|FAIL|PASS`
       `校验准入: f=1 r=0 a=0` （三闸门，缺 a 只给黄 SA2）
  2) `extract_lastframe.py --check-bridge` 的现成输出（无需改造工具）：
       `S3 尾帧 → S4 首帧 : SSIM=0.312  ❌ 断裂`
       → 上游 S3 准入被拒，且这行本身就申报了「S4 继承 S3 尾帧」。
       SSIM <0.4 = 拒；0.4–0.6 = 偏弱黄；>0.6 = 过。
  3) JSON 台账：shots[] 里 `film_review` / `registration` /
       `state_admission`（任一 0 → 拒）、`inherit_from`（继承来源）。
  4) Md 表格台账：表头含「准入／校验／继承」的行。

继承声明（任意一种即认）：
    `继承: Shot 3` / `inherit_from: 3` / `起点: 上镜尾帧` /
    `首帧锚: 上段末帧` / `last_S3.png` / `--check-bridge` 衔接行。

四个码：
  🔴 SA1  准入被拒的单元被后续单元继承（跨文件按段号／镜号对齐）
  🟡 SA2  三闸门申报缺 `a`（状态准入）字段 → 无法判定，提示补全
  🟡 SA3  被拒单元没写替代起点（起点重置／re-anchor／母版静帧／独立首帧）
  🟡 SA4  SSIM 0.4–0.6 偏弱（不拒，但别当硬锚）
  ⏭️      全文零准入申报 → 静默跳过，0 红 0 黄（不制造 cry-wolf）

判定边界（可判定的进生成器，要判断的留手上）：
  ✔ 只查「校验结论是什么、谁继承了谁」；这一镜到底该不该回炉，机器不判。
  ✔ 不读自己写的 prompt 当校验结论（§134 自证陷阱）：准入必须来自
    独立信号（SSIM／人工申报／台账），不来自稿子里的「接得上」自述。
  ✘ 不自动改稿、不抽帧、不联网、不调模型。

用法：
    python 状态准入机检.py <SEG.md|台账.json|bridge 日志.txt> [...]
    python 状态准入机检.py --selftest

输出契约：红灯 N · 黄灯 M ＋ RESULT_RED=N RESULT_YELLOW=M
退出码：0 = 无红；1 = 有红；2 = 参数错
"""
import io
import json
import os
import re
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 单元编号统一成整数键：SEG03 / S3 / Shot 3 / 表格首列 3 → 3
UNIT_RE = re.compile(
    r"(?:SEG|S|Shot|shot|镜号|段)\s*[:：#]?\s*0*(\d+)|"
    r"\[\s*Shot\s*0*(\d+)\s*\]", re.I)
BLOCK_RE = re.compile(
    r"(?:^|\n)\s*(?:#{1,4}\s*)?(?:"
    r"\[\s*Shot\s*(\d+)\s*\]|"
    r"(SEG\s*\d+)|"
    r"(【\s*帧桥[^】]*S\s*(\d+)[^】]*】)|"
    r")\s*", re.M)

STATUS_KEYS = ("状态准入", "准入", "state_admission", "admission")
REVIEW_KEYS = ("校验", "film_review", "review", "配准", "registration")
INHERIT_KEYS = ("继承", "inherit_from", "起点", "首帧锚", "继承来源", "inherit")
ALT_RE = re.compile(
    r"起点重置|改用身份锚点|改用母版|re-?anchor|母版静帧|独立首帧|"
    r"起点\s*[:：]\s*(?:独立|新建|不继承)|不继承上一段|重置状态", re.I)
DENY_RE = re.compile(r"\b(?:FAIL|DENY|REJECT|NO|0)\b|未过|回炉|拒绝|断裂|不许继承", re.I)
PASS_RE = re.compile(r"\b(?:PASS|OK|ALLOW|1)\b|通过|放行|准入通过", re.I)
TRIGATE_RE = re.compile(
    r"\bf\s*=\s*([01])(?:\D{0,12}\br\s*=\s*([01]))?(?:\D{0,12}\ba\s*=\s*([01]))?", re.I)
SSIM_LINE_RE = re.compile(
    r"([A-Za-z]*\d+)\s*尾帧\s*(?:→|->)\s*([A-Za-z]*\d+)\s*首帧\s*[:：]\s*"
    r"SSIM\s*=\s*([0-9.]+)\s*(✅|⚠️|❌)?", re.I)
INHERIT_NUM_RE = re.compile(
    r"(?:继承|inherit_from|inherit|last_S)\s*[:：=]?\s*(?:Shot\s*)?0*(\d+)|"
    r"last_S0*(\d+)\.png", re.I)
INHERIT_VAGUE_RE = re.compile(
    r"(?:继承|起点|首帧锚|inherit_from|inherit)\s*[:：=]\s*"
    r"(?:上镜|上一镜|上一段|上段|前一镜|前一段|上镜尾帧|上段末帧|上一段末帧)", re.I)


def read(path):
    try:
        return io.open(path, encoding="utf-8", errors="ignore").read()
    except Exception:
        return ""


def unit_key(token):
    """把 SEG03 / S3 / Shot 3 / '3' 统一成整数键。"""
    if token is None:
        return None
    m = re.search(r"0*(\d+)", str(token))
    return int(m.group(1)) if m else None


class Unit(object):
    def __init__(self, key, text, source):
        self.key = key
        self.text = text
        self.source = source
        self.status = "unknown"       # deny / pass / unknown / weak
        self.inherits = []            # 继承来源键；None = 泛称「上一镜」
        self.tri_missing_a = False
        self.has_alt = bool(ALT_RE.search(text))

    @property
    def label(self):
        return "单元#%s" % (self.key if self.key is not None else "?")


def split_blocks(text, source):
    """按 [Shot N] / SEGnn / 帧桥卡切块；无锚点时整文一块。"""
    marks = []
    for m in BLOCK_RE.finditer(text):
        key = unit_key(m.group(1) or m.group(2) or m.group(4) or m.group(0))
        marks.append((m.start(), key))
    if not marks:
        return [Unit(None, text, source)]
    out = []
    for i, (pos, key) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        out.append(Unit(key, text[pos:end], source))
    return out


def apply_status(unit, text):
    """从块文本里读准入结论。返回是否确实读到申报。"""
    declared = False
    for key in STATUS_KEYS:
        m = re.search(re.escape(key) + r"\s*[:：=]\s*([^\s,，;；|]+)", text, re.I)
        if not m:
            continue
        declared = True
        val = m.group(1)
        if DENY_RE.search(val) and not PASS_RE.search(val.upper().replace("未过", "")):
            unit.status = "deny"
        elif re.match(r"^(?:0|FAIL|DENY|REJECT|未过|回炉|拒绝|断裂)$", val, re.I):
            unit.status = "deny"
        elif PASS_RE.search(val):
            unit.status = "pass"
        else:
            unit.status = "deny" if DENY_RE.search(val) else "unknown"
        break
    for key in REVIEW_KEYS:
        m = re.search(re.escape(key) + r"\s*[:：=]\s*([^\n|]+)", text, re.I)
        if not m:
            continue
        declared = True
        val = m.group(1)
        if unit.status == "unknown":
            if "未过" in val or "回炉" in val or re.search(r"\bFAIL\b|\b0\b", val, re.I):
                unit.status = "deny"
            elif re.search(r"\bPASS\b|\bOK\b|通过|放行", val, re.I):
                unit.status = "pass"
        break
    tm = TRIGATE_RE.search(text)
    if tm:
        declared = True
        f = tm.group(1)
        r = tm.group(2)
        a = tm.group(3)
        if a is None:
            unit.tri_missing_a = True
        vals = [v for v in (f, r, a) if v is not None]
        if "0" in vals:
            unit.status = "deny"
        elif a is not None and all(v == "1" for v in vals):
            unit.status = "pass"
    return declared


def apply_inherit(unit, text):
    """从块文本里读继承声明；泛称「上一镜」记 None。"""
    if INHERIT_VAGUE_RE.search(text):
        unit.inherits.append(None)
    for m in INHERIT_NUM_RE.finditer(text):
        k = unit_key(m.group(1) or m.group(2))
        if k is not None and k not in unit.inherits:
            unit.inherits.append(k)
    # md 表格「继承来源」列：| 4 | 3 | 这种由表头判定，见 parse_table
    return bool(unit.inherits)


def parse_text(text, source):
    """返回 (units, had_declaration)。也吃 --check-bridge 日志。"""
    blocks = split_blocks(text, source)
    had = False
    for u in blocks:
        if apply_status(u, u.text):
            had = True
        apply_inherit(u, u.text)

    # --check-bridge 日志：一行就是一个「下游继承上游尾帧」的申报。
    for m in SSIM_LINE_RE.finditer(text):
        up, down = unit_key(m.group(1)), unit_key(m.group(2))
        try:
            ssim = float(m.group(3))
        except ValueError:
            continue
        had = True
        tag = "deny" if ssim < 0.4 else ("weak" if ssim <= 0.6 else "pass")
        if (m.group(4) or "") == "❌":
            tag = "deny"
        uu = Unit(up, m.group(0), source)
        uu.status = tag
        # 同一上游行重复出现时，取更严的那个
        for old in blocks:
            if old.key == up and old.status in ("deny", "weak"):
                if old.status == "deny" or tag == "deny":
                    uu.status = "deny"
                break
        uu.inherits = []
        blocks.append(uu)
        du = Unit(down, m.group(0), source)
        du.status = "unknown"
        du.inherits = [up]
        blocks.append(du)

    # md 表格台账：表头含「继承」列时，按列读值
    header = None
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        low = [c.lower() for c in cells]
        if header is None:
            if any(("准入" in c or "校验" in c or "继承" in c or "admission" in c
                    or "inherit" in c) for c in cells) and any(
                        ("镜号" in c or "段" in c or "shot" in c or "unit" in c) for c in cells):
                header = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        if len(cells) != len(header):
            continue
        key = unit_key(cells[0])
        if key is None:
            continue
        u = Unit(key, line, source)
        # 拼回「表头: 值」再喂状态解析，否则只有值认不出哪一列是准入
        joined = " ".join("%s: %s" % (h, c) for h, c in zip(header, cells))
        had = apply_status(u, joined) or had
        for i, col in enumerate(header):
            if "继承" in col or "inherit" in col.lower():
                v = cells[i]
                k = unit_key(v)
                if k is not None:
                    u.inherits.append(k)
                elif re.search(r"上(?:一)?(?:镜|段)", v):
                    u.inherits.append(None)
        blocks.append(u)
    return blocks, had


def parse_json(text, source):
    try:
        data = json.loads(text)
    except Exception:
        return [], False
    groups = []
    if isinstance(data, dict):
        if isinstance(data.get("shots"), list):
            groups.append(data["shots"])
        if isinstance(data.get("segments"), list):
            for sg in data["segments"]:
                if isinstance(sg, dict) and isinstance(sg.get("shots"), list):
                    groups.append(sg["shots"])
    elif isinstance(data, list):
        groups.append(data)
    units, had = [], False
    for shots in groups:
        for i, sh in enumerate(shots, 1):
            if not isinstance(sh, dict):
                continue
            u = Unit(unit_key(sh.get("shot") or sh.get("id") or i), json.dumps(sh, ensure_ascii=False), source)
            vals = []
            declared = False
            for k in ("state_admission", "admission", "状态准入", "准入"):
                if k in sh:
                    declared = True
                    vals.append(str(sh[k]))
            for k in ("film_review", "review", "校验", "registration", "配准"):
                if k in sh:
                    declared = True
                    vals.append(str(sh[k]))
            had = had or declared
            joined = " ".join(vals)
            if re.search(r"\b(?:0|false|fail|deny|reject)\b|未过|回炉|拒绝", joined, re.I):
                u.status = "deny"
            elif re.search(r"\b(?:1|true|pass|ok|allow)\b|通过|放行", joined, re.I):
                u.status = "pass"
            for k in ("inherit_from", "inherit", "继承", "继承来源", "起点", "首帧锚"):
                if k in sh:
                    v = sh[k]
                    kk = unit_key(str(v))
                    u.inherits.append(kk)  # 泛称 → None
            u.has_alt = u.has_alt or bool(re.search(
                r"重置|re-?anchor|母版|独立|不继承", json.dumps(sh, ensure_ascii=False), re.I))
            units.append(u)
    return units, had


def collect(paths):
    units, had_any = [], False
    for p in paths:
        text = read(p)
        if not text.strip():
            continue
        base = os.path.basename(p)
        if p.lower().endswith(".json"):
            us, had = parse_json(text, base)
        else:
            us, had = parse_text(text, base)
        # 文件名自带段号时，给无编号的单元补一个键（跨文件对齐用）
        fk = unit_key(re.search(r"SEG\s*0*(\d+)|S\s*0*(\d+)", base, re.I).group(0)) if re.search(
            r"SEG\s*\d+|S\s*\d+", base, re.I) else None
        for u in us:
            if u.key is None and fk is not None:
                u.key = fk
        units.extend(us)
        had_any = had_any or had
    return units, had_any


def audit(units, had_any):
    """返回 (reds, yellows) 文本列表。"""
    reds, yellows = [], []
    if not had_any:
        return reds, yellows     # 静默跳过：零申报不制造 cry-wolf

    # 同一 key 的状态取最严（deny > weak > unknown > pass）
    rank = {"pass": 0, "unknown": 1, "weak": 2, "deny": 3}
    state, alt_state = {}, {}
    for u in units:
        if u.key is None:
            continue
        if u.key not in state or rank.get(u.status, 1) > rank.get(state[u.key], 0):
            state[u.key] = u.status
        alt_state[u.key] = alt_state.get(u.key, False) or u.has_alt

    ordered = []
    for u in units:
        if u.key is not None and u.key not in ordered:
            ordered.append(u.key)
    ordered.sort()

    def status_of(u):
        # 有编号的按全局裁决取，无编号的按自身申报（整段级稿子没有镜号）
        return state.get(u.key, u.status) if u.key is not None else u.status

    def red_sa1(u, who):
        reds.append(
            "🔴 SA1 %s（%s）继承了准入被拒的 %s —— f/r/a 未全过，"
            "不许从它取尾帧／末态／参考图／道具外观；"
            "可留在成片里，但起点须改用身份锚点或母版静帧"
            % (u.label, u.source, who))

    # SA1：被拒单元被继承。同一继承点只报一次，防双计。
    seen = set()
    for idx, u in enumerate(units):
        for src in u.inherits:
            if src is not None:
                if state.get(src) == "deny" and (idx, "K%s" % src) not in seen:
                    seen.add((idx, "K%s" % src))
                    red_sa1(u, "单元#%s" % src)
                continue
            # 泛称「上一镜/上一段末帧」：先按编号找前一单元；
            # 无编号体系（整段级申报）时退回「出现顺序里最近一个已有裁决的上游」，
            # 这样跨文件「上段 FAIL + 下段声明首帧锚=上段末帧」也能被拦住。
            prev_keys = [k for k in ordered if u.key is not None and k < u.key]
            if prev_keys:
                target = prev_keys[-1]
                if state.get(target) == "deny" and (idx, "K%s" % target) not in seen:
                    seen.add((idx, "K%s" % target))
                    red_sa1(u, "上一单元#%s" % target)
                continue
            for prev in reversed(units[:idx]):
                st = status_of(prev)
                if st not in ("deny", "pass", "weak"):
                    continue
                if st == "deny" and (idx, "ORD") not in seen:
                    seen.add((idx, "ORD"))
                    red_sa1(u, "上一段／上一镜（%s）" % prev.source)
                break
    # SA2 / SA3 / SA4
    missing_a = sorted({u.key for u in units if u.tri_missing_a and u.key is not None})
    if missing_a:
        yellows.append("🟡 SA2 三闸门申报缺 a（状态准入）：%s —— 无法判定，补齐 a=0/1"
                       % "、".join("#%s" % k for k in missing_a))
    denied = sorted(k for k, v in state.items() if v == "deny")
    no_alt = [k for k in denied if not alt_state.get(k)]
    anon_denied = [u for u in units if u.key is None and u.status == "deny" and not u.has_alt]
    if no_alt or anon_denied:
        labels = ["#%s" % k for k in no_alt]
        labels += ["无编号单元(%s)" % u.source for u in anon_denied[:3]]
        if len(anon_denied) > 3:
            labels.append("等 %d 处" % len(anon_denied))
        yellows.append("🟡 SA3 被拒单元 %s 未声明替代起点 —— 补写 `起点重置` / "
                       "`改用身份锚点` / `母版静帧`，否则下一段会误继承"
                       % "、".join(labels))
    weak = sorted(k for k, v in state.items() if v == "weak")
    if weak:
        yellows.append("🟡 SA4 SSIM 偏弱（0.4–0.6）：%s —— 不是拒绝，但别当硬锚，"
                       "加强身份锚点后再接" % "、".join("#%s" % k for k in weak))
    return reds, yellows


def audit_file(path):
    return audit(*collect([path]))


def selftest():
    import random
    prefix = "st_sa_%d_" % random.randint(1000, 9999)
    suffix = [0]
    cases = []

    def w(content, ext=".md"):
        suffix[0] += 1
        p = os.path.join(tempfile.gettempdir(), prefix + str(suffix[0]) + ext)
        io.open(p, "w", encoding="utf-8").write(content)
        return p

    def r(p):
        return audit_file(p)

    # 1 显式 FAIL + 显式继承
    p = w("[Shot 3] 状态准入: FAIL 校验: 未过\n[Shot 4] 继承: Shot 3\n")
    rr, _ = r(p)
    cases.append(("显式 FAIL 被继承 → SA1 红", any("SA1" in x for x in rr)))

    # 2 三闸门 r=0 + last_S3.png
    p = w("[Shot 3] 校验准入: f=1 r=0 a=0\n[Shot 4] 首帧锚: last_S3.png\n")
    rr, _ = r(p)
    cases.append(("三闸门 r=0 + last_S3.png → SA1 红", any("SA1" in x for x in rr)))

    # 3 --check-bridge 日志（现成工具输出，零新增字段）
    p = w("  S3 尾帧 → S4 首帧 : SSIM=0.312  ❌ 断裂\n", ".txt")
    rr, _ = r(p)
    cases.append(("--check-bridge 断裂行 → SA1 红", any("SA1" in x for x in rr)))

    # 4 净：全 PASS + 继承
    p = w("[Shot 3] 状态准入: PASS 校验: 通过\n[Shot 4] 继承: Shot 3\n")
    rr, yy = r(p)
    cases.append(("净样本全 PASS 不误报", not rr and not any("SA3" in x for x in yy)))

    # 5 净：零申报 + 继承词 → 静默跳过（防 cry-wolf）
    p = w("[Shot 3] Steel keys crash together; she looks at the door.\n"
          "[Shot 4] 首帧锚: 上段末帧截图，人物仍站在门边\n")
    rr, yy = r(p)
    cases.append(("零申报静默跳过（真实稿不假红）", not rr and not yy))

    # 6 跨文件
    pa = w("[Shot 5] 状态准入: FAIL 起点重置: 改用身份锚点\n")
    pb = w("[Shot 6] 继承: Shot 5\n")
    us, had = collect([pa, pb])
    rr, yy = audit(us, had)
    cases.append(("跨文件准入被拒仍继承 → SA1 红", any("SA1" in x for x in rr)))

    # 7 SA2：三闸门缺 a
    p = w("[Shot 3] 校验准入: f=1 r=1\n[Shot 4] 状态准入: PASS 继承: Shot 3\n")
    rr, yy = r(p)
    cases.append(("三闸门缺 a → SA2 黄", any("SA2" in x for x in yy)))

    # 8 SA3：deny 但已写替代起点 → 不再提示
    p = w("[Shot 3] 状态准入: FAIL 起点重置：改用身份锚点\n"
          "[Shot 4] 状态准入: PASS\n")
    rr, yy = r(p)
    cases.append(("已声明替代起点 → 无 SA3", not any("SA3" in x for x in yy)))

    # 9 JSON 台账
    doc = {"shots": [{"shot": 3, "state_admission": 0, "film_review": 1},
                     {"shot": 4, "inherit_from": 3}]}
    p = w(json.dumps(doc, ensure_ascii=False), ".json")
    rr, _ = r(p)
    cases.append(("JSON 台账 deny+inherit → SA1 红", any("SA1" in x for x in rr)))

    # 10 md 表格台账
    p = w("| 镜号 | 状态准入 | 继承来源 |\n| --- | --- | --- |\n"
          "| 3 | FAIL | - |\n| 4 | PASS | 3 |\n")
    rr, _ = r(p)
    cases.append(("md 表格台账 → SA1 红", any("SA1" in x for x in rr)))

    # 11 SA4：偏弱不判红
    p = w("  S7 尾帧 → S8 首帧 : SSIM=0.52  ⚠️ 偏弱\n", ".txt")
    rr, yy = r(p)
    cases.append(("SSIM 偏弱只给 SA4 黄", not rr and any("SA4" in x for x in yy)))

    # 12 SSIM 净
    p = w("  S7 尾帧 → S8 首帧 : SSIM=0.81  ✅ 接得上\n", ".txt")
    rr, yy = r(p)
    cases.append(("SSIM 通过零告警", not rr and not yy))

    pa2 = w("状态准入: FAIL 校验: 未过\n")
    pb2 = w("首帧锚: 上段末帧截图，人物仍站在门边\n")
    us, had = collect([pa2, pb2])
    rr2, yy2 = audit(us, had)
    cases.append(("整段级无编号跨文件申报 → SA1 红", any("SA1" in x for x in rr2)))

    # 13 泛称继承命中前一个 deny 单元
    p = w("[Shot 3] 状态准入: FAIL 起点重置: 母版静帧\n"
          "[Shot 4] 起点: 上一段末帧\n")
    rr, _ = r(p)
    cases.append(("泛称「上一段末帧」→ 命中前一 deny 单元", any("SA1" in x for x in rr)))

    ok = True
    for name, got in cases:
        print(("  ✅ " if got else "  ❌ ") + name)
        ok = ok and got
    print("SELFTEST %s (%d/%d)" % ("PASS" if ok else "FAIL",
                                   sum(1 for _, g in cases if g), len(cases)))
    return 0 if ok else 1


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    if "--selftest" in args:
        return selftest()
    paths = [a for a in args if not a.startswith("--")]
    if not paths:
        print(__doc__)
        return 2

    total_r, total_y = [], []
    print("=" * 64)
    print("状态准入机检 · §24.9 f/r/a 三闸门（未过校验的上一镜不许被继承）")
    print("-" * 64)
    for p in paths:
        if not os.path.exists(p):
            print("  ⚠️  跳过（不存在）: %s" % p)
            continue
        _, had = collect([p])
        if not had:
            print("  ⏭️  %s：无准入申报，静默跳过（不制造假红）" % os.path.basename(p))
        else:
            print("  · %s：检出准入申报" % os.path.basename(p))
    # 跨文件按段号／镜号对齐后再判：上一段被拒、下一段照样继承，
    # 逐文件各跑一次是查不出来的（这正是本地最容易漏的一类污染）。
    units, had_any = collect(paths)
    if had_any:
        total_r, total_y = audit(units, True)
    else:
        total_r, total_y = [], []
    for x in total_r:
        print("  " + x)
    for x in total_y:
        print("  " + x)
    if had_any and not total_r and not total_y:
        print("  ✅ 准入链成立（f/r/a 全过或未被继承）")
    print("-" * 64)
    print("判定：%s" % ("❌ 阻塞（状态准入被违反）" if total_r else "✅ 通过"))
    print("※ 只查「校验结论 + 谁继承了谁」；该不该回炉仍要人拍。")
    # 单文件「红灯 N · 黄灯 M」只出现 1 次（一键体检累加用）
    print("红灯 %d · 黄灯 %d" % (len(total_r), len(total_y)))
    print("RESULT_RED=%d RESULT_YELLOW=%d" % (len(total_r), len(total_y)))
    return 1 if total_r else 0


if __name__ == "__main__":
    sys.exit(main())
