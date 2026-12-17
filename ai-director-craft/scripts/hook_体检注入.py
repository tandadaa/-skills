#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
PostToolUse hook —— 写完短剧稿自动跑一键体检，并把结果注入 Agent 上下文。

设计原则:
  1. **fail-open**: 任何异常都静默退出（exit 0），绝不阻塞工作流。
  2. **只扫短剧稿**: 按路径关键词 + 扩展名过滤，避免对无关文件产生噪音。
  3. **红灯才大段注入**: 通过时只回一行摘要，红灯时才把完整报告塞进上下文。

输出: JSON，使用 additionalContext 把体检结果追加到工具结果之后。
"""

import json
import os
import re
import subprocess
import sys
import time

LOG = os.environ.get("HOOK_LOG") or r"C:\Users\谭\.workbuddy\hook_debug.log"
# 2026-11-12：仅供 --selftest 把解析失败时落盘的原始 payload 重定向到临时文件，
# 避免自检覆盖真 hook_last_raw.txt（默认值不变）。
LAST_RAW = os.environ.get("HOOK_LAST_RAW") or r"C:\Users\谭\.workbuddy\hook_last_raw.txt"


def log(msg):
    """调试日志：记录 hook 是否被调用、走到哪一步。失败也不影响主流程。"""
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
    except Exception:
        pass

# 命中这些关键词的路径才体检（避免对所有 md/txt 产生噪音）
KEYWORDS = ["投喂稿", "重映射", "剧本", "分镜", "活到放学", "H3", "点名", "蚀轨"]
EXTS = (".txt", ".md")

# 黑名单：这些位置/文件名是**规范、说明、模板类文档**，不是投喂稿。
# 2026-10-13 踩坑：`skills/ai-director-craft/references/H3台词与声音规范.md`
# 命中关键词 "H3" → 被当成六段式稿机检，报红灯 6。规范文档写在 skills/ 下，
# 永远不该进投喂稿机检。同坑 2026-10-12 已踩一次（EP01_机检黄灯说明.md 红灯 8）。
SKIP_DIRS = ("\\skills\\", "/skills/", "\\references\\", "/references/",
             "\\__pycache__\\", "/__pycache__/", "\\.workbuddy\\memory\\",
             "/.workbuddy/memory/", "\\.workbuddy\\backup\\", "/.workbuddy/backup/")
SKIP_NAME_KEYS = ("规范", "说明", "清单", "模板", "实证库", "README",
                  "路由表", "全景", "审查报告", "作业指导书", "圣经",
                  "大纲", "总览", "纪律", "复盘", "范本", "拉片")

# 兜底用：从任意文本里扫 Windows 绝对路径（允许单/双反斜杠与正斜杠混写）
PATH_RE = re.compile(r'[A-Za-z]:[\\/][^\x00"\'<>|\r\n]*?\.(?:txt|md)', re.I)

PAT = re.compile(r"红灯\s*(\d+)\s*[·・]\s*黄灯\s*(\d+)")

# 单段 H3 六段式头（用于判别文件是不是「单段投喂稿」）
_H3_SECTIONS = ("subject_definitions", "summary", "retention_analysis",
                "detailed_description", "overall_soundscape", "non_diegetic_music")


def emit(msg):
    """
    输出必须是 Node 端能 JSON.parse 的纯文本。
    实测坑：Windows 下 Python stdout 默认 GBK，中文会被 Node 按 UTF-8 读成
    坏字节导致解析失败 → 强制 UTF-8 + ensure_ascii 双保险。
    """
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    body = {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": msg,
        },
        # 冗余字段：不同版本读取位置不同，多写一份无害
        "additionalContext": msg,
        "systemMessage": msg,
    }
    print(json.dumps(body, ensure_ascii=True))


def parse_payload(raw):
    """
    四级降级解析（实测 WorkBuddy 发的 payload 含原生单反斜杠 Windows 路径，
    json.loads 必然失败，所以绝不能只靠 JSON）：
      1. 严格 json.loads
      2. 修补未转义反斜杠后重试
      3. 正则抠 "tool_name" / "file_path" 字段
      4. 兜底：直接从整段文本里扫「真实存在的 .txt/.md 绝对路径」
    """
    for stage, txt in (("严格", raw), ("修补", re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", raw))):
        try:
            d = json.loads(txt)
            if isinstance(d, dict):
                log(f"{stage}解析成功")
                return d
        except Exception as e:
            log(f"{stage}解析失败({e})")

    # 每次都落盘，方便离线复盘真实 payload 长什么样
    try:
        with open(LAST_RAW, "w", encoding="utf-8", errors="replace") as f:
            f.write(raw)
    except Exception:
        pass

    d = {}
    m = re.search(r'"tool_name"\s*:\s*"([^"]+)"', raw)
    if m:
        d["tool_name"] = m.group(1)
    m = re.search(r'"file_path"\s*:\s*"((?:[^"\\]|\\.)*)"', raw)
    if m:
        d["tool_input"] = {"file_path": m.group(1).replace("\\\\", "\\")}
        log("正则兜底抠到 file_path 字段")
        return d

    # 兜底：扫文本里所有 Windows 绝对路径，取第一个真实存在的目标文件
    cands = []
    for m in PATH_RE.finditer(raw):
        p = m.group(0).replace("\\\\", "\\").replace("/", "\\")
        cands.append(p)
        if os.path.exists(p) and p.lower().endswith(EXTS):
            log(f"兜底扫描命中路径: {p}")
            d.setdefault("tool_name", "Edit")
            d["tool_input"] = {"file_path": p}
            return d
    log(f"兜底扫描未命中（候选={cands[:3]}）")
    return d


def main():
    log(f"=== 启动 · argv={sys.argv}")
    # 关键：必须按二进制读再强制 UTF-8 容错解码。
    # 实测 stdin 默认用系统 ANSI(GBK) 解码会产生非法字符，导致后续
    # json.loads 在第 86 列报 Invalid \escape，且写文件时抛编码异常。
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    except Exception as e:
        log(f"stdin 读取失败: {e}")
        return
    log(f"stdin 长度={len(raw)} · 前200字符 >>>{raw[:200]}<<<")
    payload = parse_payload(raw) if raw.strip() else {}
    if not isinstance(payload, dict):
        payload = {}

    tool = str(payload.get("tool_name", ""))
    log(f"被调用 · tool_name={tool!r} · payload长度={len(raw)}")
    if tool not in ("Write", "Edit", "NotebookEdit", "MultiEdit"):
        log(f"跳过：工具名不匹配 ({tool})")
        return

    ti = payload.get("tool_input") or {}
    path = ti.get("file_path") or ti.get("path") or ti.get("notebook_path") or ""
    if not path:
        log("跳过：tool_input 里没有 file_path，键=" + str(list(ti.keys())))
        return
    path = str(path)
    log(f"路径={path}")

    if not path.lower().endswith(EXTS):
        log("跳过：扩展名不匹配")
        return
    # 黑名单：规范/说明/模板类文档不是投喂稿，机检会误报红灯
    low = path.lower()
    if any(sd in low for sd in SKIP_DIRS):
        log("跳过：位于技能/参考/记忆目录，非投喂稿")
        return
    if any(k in os.path.basename(path) for k in SKIP_NAME_KEYS):
        log("跳过：文件名属规范/说明类文档")
        return
    if not any(k in path for k in KEYWORDS):
        log("跳过：路径不含短剧关键词")
        return
    if not os.path.exists(path):
        log("跳过：文件不存在")
        return

    # 单段判别：机检脚本（尤其 镜头机检 / 叙事审查 / 表演形机检）按「单段 H3 投喂稿」设计，
    # 对多段合排主稿 / 合订本会误报大量黄灯噪音（实测分镜主稿一次扫出 18 条），且浪费算力。
    # 仅当文件含「六段头齐全且各恰好一次」时才跑一键体检；其余（分镜主稿 / 合订本 / 模板）跳过。
    try:
        _txt = open(path, encoding="utf-8", errors="replace").read()
        _c = {s: len(re.findall(r"^#{0,3}\s*" + s + r"\s*:?\s*$", _txt, re.M))
              for s in _H3_SECTIONS}
        _single = all(v == 1 for v in _c.values())
    except Exception:
        _single = True  # 读不到就按单段处理，fail-open 不误杀
    if not _single:
        log(f"跳过：六段头计数={_c}（非单段 H3 投喂稿），机检按单段设计")
        return

    log("通过过滤，开始跑一键体检")

    here = os.path.dirname(os.path.abspath(__file__))
    checker = os.path.join(here, "一键体检.py")
    if not os.path.exists(checker):
        return

    # 关键：子进程 stdout 在 Windows 上默认走系统 ANSI(GBK)，父进程按 UTF-8
    # 解码会把中文整段吞掉（errors=ignore），导致中文正则匹配不到 → 假绿。
    # 强制子进程用 UTF-8 输出。
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"

    try:
        r = subprocess.run(
            [sys.executable, checker, path],
            capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=180,
            env=env,
        )
        out = (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        log(f"体检执行失败: {e}")
        return
    log(f"体检完成 · 输出长度={len(out)}")

    # 取值优先级：ASCII 机器标记 > 中文「总计」行 > 逐行累加。
    # 三者都取不到时必须报「未知」，绝不能默认当全绿（假绿 = 漏检放行）。
    reds = yellows = None
    m_ascii = re.search(r"RESULT_RED=(\d+)\s+RESULT_YELLOW=(\d+)", out)
    m_total = re.search(r"总计[：:]\s*红灯\s*(\d+)\s*[·・]\s*黄灯\s*(\d+)", out)
    if m_ascii:
        reds = int(m_ascii.group(1))
        yellows = int(m_ascii.group(2))
    elif m_total:
        # 注意：直接逐行累加会把「总计」行重复计一次（实测 3 被算成 6）
        reds = int(m_total.group(1))
        yellows = int(m_total.group(2))
    else:
        reds = yellows = 0
        for m in PAT.finditer(out):
            reds += int(m.group(1))
            yellows += int(m.group(2))
        if not PAT.search(out):
            log("⚠️ 未解析到体检结果（不可视为通过）")
            emit(
                "【一键体检】⚠️ 体检脚本输出解析失败，**不可视为通过**，"
                "请手动执行 `一键体检.py <文件>` 复核。\n\n原始输出：\n"
                + out.strip()[:800]
            )
            return
    log(f"判定 reds={reds} yellows={yellows} → 注入上下文")

    if reds > 0:
        emit(
            "【一键体检 · 自动机检】❌ 存在红灯，禁止交付：\n\n"
            + out.strip()
            + "\n\n→ 必须修完重跑 `一键体检.py`，红灯清零才算完成。"
        )
    elif yellows > 0:
        emit(f"【一键体检】✅ 红灯 0 · 黄灯 {yellows}（黄灯需逐条确认是否可接受）")
    else:
        emit("【一键体检】✅ 全绿通过。")


def _selftest():
    """
    hook 的失效模式不是"判错"，是**过滤错**与**解析错**：
      过滤太松 → 每次写规范文档都被机检误报（报警疲劳 → 真红被无视）；
      过滤太紧 → 真投喂稿写完不体检（静默漏检，比误报危险）。
    所以自检逐条锁过滤链 + 四级降级解析：
      A  工具名不匹配（Read）→ 不输出
      B  路径在 skills/ references/ 下 → 不输出
      C  文件名含「规范」类字样 → 不输出
      D  路径不含短剧关键词 → 不输出
      E  多段合排稿（六段头计数 >1）→ 不输出
      F  单段投喂稿 → 输出可 JSON.parse 的 additionalContext
      G  原生单反斜杠（json.loads 必炸）→ 正则兜底仍能抠出 file_path
    """
    import json as _json
    import subprocess
    import tempfile

    ok = fail = 0

    def case(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  PASS  " + name)
        else:
            fail += 1
            print("  FAIL  " + name + ("   ← " + detail if detail else ""))

    td = tempfile.mkdtemp(prefix="hook_")
    logp = os.path.join(td, "hook.log")

    def run(stdin_text):
        env = dict(os.environ)
        env["HOOK_LOG"] = logp
        env["HOOK_LAST_RAW"] = os.path.join(td, "raw.txt")
        p = subprocess.run([sys.executable, os.path.abspath(__file__)],
                           input=stdin_text, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600, env=env)
        return p.returncode, (p.stdout or "")

    def payload(tool, path):
        return _json.dumps({"tool_name": tool, "tool_input": {"file_path": path}},
                           ensure_ascii=False)

    def write(name, text):
        d = os.path.join(td, "投喂稿")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    SIX = ("subject_definitions:\n[Subject 1] is A\nsummary:\nx\n"
           "retention_analysis:\nx\ndetailed_description:\n[Shot 1] x\n"
           "overall_soundscape:\nx\nnon_diegetic_music:\nx\n")

    rc, out = run(payload("Read", "C:/x/投喂稿/SEG01_v1.md"))
    case("A 工具名不匹配 → 不注入", rc == 0 and out.strip() == "", repr(out[:80]))

    rc, out = run(payload("Edit", "C:/x/skills/ai-director-craft/references/剧本H3.md"))
    case("B 在 skills/references 下 → 不注入", rc == 0 and out.strip() == "", repr(out[:80]))

    p_c = write("剧本规范.md", SIX)
    rc, out = run(payload("Edit", p_c))
    case("C 文件名含「规范」→ 不注入", rc == 0 and out.strip() == "", repr(out[:80]))

    rc, out = run(payload("Edit", os.path.join(td, "随便记.md")))
    case("D 路径无短剧关键词 → 不注入", rc == 0 and out.strip() == "", repr(out[:80]))

    p_e = write("合排.md", SIX + SIX)
    rc, out = run(payload("Edit", p_e))
    case("E 多段合排稿 → 不注入（机检按单段设计）", rc == 0 and out.strip() == "",
         repr(out[:200]))

    # F 真跑一次一键体检（约数秒），锁「单段稿必须进体检」这条不漏
    p_f = write("SEG01_v1.md", SIX)
    rc, out = run(payload("Write", p_f))
    body = {}
    try:
        body = _json.loads(out) if out.strip() else {}
    except Exception as e:
        body = {"_parse_error": str(e)}
    case("F 单段投喂稿 → 输出可解析的 additionalContext",
         rc == 0 and "additionalContext" in body and "一键体检" in str(body.get("additionalContext")),
         repr(out[:200]))

    # G 原生单反斜杠：json.loads 必失败，必须靠正则兜底
    raw = '{"tool_name": "Edit", "tool_input": {"file_path": "%s"}}' % p_c.replace("/", "\\")
    rc, out = run(raw)
    logged = ""
    if os.path.exists(logp):
        with open(logp, encoding="utf-8", errors="replace") as f:
            logged = f.read()
    # 注意：实测这条 payload 走到的是第 2 级（修补未转义反斜杠）而不是第 3 级正则，
    # 故断言「路径被正确解析出来」而不是「命中某一级」—— 级数是实现细节，
    # 真正要守的是「Windows 原样单反斜杠不丢路径」。
    case("G 单反斜杠非法 JSON → 仍解析出正确 file_path",
         "路径=" in logged and "剧本规范.md" in logged, logged[-220:])

    print()
    if fail:
        print("SELFTEST %d/%d PASS  %d FAIL" % (ok, ok + fail, fail))
        return 1
    print("SELFTEST %d/%d PASS" % (ok, ok))
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(_selftest())
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
