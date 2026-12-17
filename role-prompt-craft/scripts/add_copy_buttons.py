# -*- coding: utf-8 -*-
"""给提示词 HTML 的每个 <pre><code> 上方插入「一键复制本段提示词」按钮。

用户 2026-11-08 指令：「以后生成的提示词，上面加个一键复制本段提示词。」

用法：
    python add_copy_buttons.py <a.html> [b.html ...]

规则：
- 只处理 `<pre ...><code>` 结构（纯 ASCII 示意图的 <pre> 不加按钮）。
- 幂等：文件里已有 cp-btn 就跳过，不会重复插入。
- 复制取 pre.innerText，HTML 实体（&lt; / &gt;）会还原成真实字符。
- clipboard API 不可用（file:// 老浏览器）时自动降级到 execCommand。

只改写目标 html，不动其它文件。
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CSS = """
/* ---- copy-button v1 ---- */
.cp-bar{ display:flex; justify-content:flex-end; align-items:center; margin:14px 0 -6px; }
.cp-btn{ background:var(--card,#171a21); color:var(--muted,#9aa3b2); border:1px solid var(--line,#262b35);
  border-radius:7px; padding:5px 13px; font-size:12px; font-family:inherit; cursor:pointer;
  transition:background .15s,border-color .15s,color .15s; }
.cp-btn:hover{ color:var(--ink,#e6e9ef); border-color:var(--accent,#7cc4ff); }
.cp-btn.ok{ background:#173a26; border-color:#2f7a4f; color:#b9f0cf; }
.cp-btn .n{ opacity:.55; margin-right:7px; font-variant-numeric:tabular-nums; }
@media print{ .cp-bar{ display:none; } }
"""

JS = """
<script>
(function(){
  function fallback(text, done){
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed'; ta.style.left = '-9999px'; ta.style.top = '0';
    document.body.appendChild(ta);
    ta.focus(); ta.select();
    try { document.execCommand('copy'); done(); }
    catch(e){ alert('复制失败，请手动选中文本复制'); }
    document.body.removeChild(ta);
  }
  window.cpCopy = function(id, btn){
    var pre = document.getElementById(id);
    if(!pre) return;
    var text = (pre.innerText || pre.textContent || '').replace(/\\u00a0/g, ' ');
    var lab = btn.querySelector('.lab') || btn;
    var done = function(){
      var old = lab.textContent;
      btn.classList.add('ok'); lab.textContent = '已复制';
      setTimeout(function(){ btn.classList.remove('ok'); lab.textContent = old; }, 1600);
    };
    if(navigator.clipboard && window.isSecureContext){
      navigator.clipboard.writeText(text).then(done).catch(function(){ fallback(text, done); });
    } else {
      fallback(text, done);
    }
  };
})();
</script>
"""

PRE_CODE = re.compile(r"(<pre\b[^>]*)>(\s*<code)")
# 纯 ASCII 排布图（制表符画框）不是提示词，不加按钮
BOX_CHARS = ("┌", "└", "├", "│", "─", "┐", "┘", "┤", "┬", "┴")
LOOKAHEAD = 300


def _is_box_art(html, end_pos):
    return any(ch in html[end_pos:end_pos + LOOKAHEAD] for ch in BOX_CHARS)


def process(path_str):
    p = Path(path_str)
    if not p.exists():
        print(f"  MISS {p}")
        return False
    html = p.read_text(encoding="utf-8")

    if 'class="cp-btn"' in html or "cpCopy(" in html:
        print(f"  SKIP {p.name}  已含复制按钮")
        return False

    counter = [0]
    pieces, last, n = [], 0, 0
    for m in PRE_CODE.finditer(html):
        head, code_open = m.group(1), m.group(2)
        if "id=" in head or _is_box_art(html, m.end()):
            continue
        counter[0] += 1
        pid = f"prompt-{counter[0]}"
        pieces.append(html[last:m.start()])
        pieces.append(f'{head} id="{pid}">{code_open}')
        last = m.end()
        n += 1
    pieces.append(html[last:])
    html = "".join(pieces)

    if n == 0:
        print(f"  NONE {p.name}  没有可加按钮的 <pre><code> 块")
        return False

    def add_bar(m):
        pid = m.group(1)
        num = pid.rsplit("-", 1)[1]
        bar = (
            f'<div class="cp-bar"><button class="cp-btn" type="button" '
            f'onclick="cpCopy(\'{pid}\',this)">'
            f'<span class="n">#{num}</span>'
            f'<span class="lab">一键复制本段提示词</span></button></div>'
        )
        return bar + m.group(0)

    html, nbar = re.subn(
        r'<pre\b[^>]*id="(prompt-\d+)"[^>]*>(?=\s*<code)', add_bar, html
    )

    if "</style>" in html:
        html = html.replace("</style>", CSS + "</style>", 1)
    else:
        html = html.replace("</head>", f"<style>{CSS}</style></head>", 1)

    if "</body>" in html:
        html = html.replace("</body>", JS + "</body>", 1)
    else:
        html += JS

    p.write_text(html, encoding="utf-8")
    print(f"  OK   {p.name}  插入 {nbar} 个复制按钮")
    return True


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print("用法：python add_copy_buttons.py <a.html> [b.html ...]")
        sys.exit(1)
    for a in args:
        process(a)
