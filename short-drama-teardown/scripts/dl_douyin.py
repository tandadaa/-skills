#!/usr/bin/env python3
# 抖音视频下载器（基于 douyin.wtf v5.1.2 公共 API，绕过 a_bogus）
# 用法: dl_douyin.py "<抖音分享链接>" [输出文件名.mp4]
# 依赖: pip install requests  （本机 venv 已确认 requests 2.34.2 可用）
import sys, time, json, urllib.parse, os
try:
    import requests
except ImportError:
    print("缺少依赖 requests，请先: pip install requests")
    sys.exit(2)

BASE = "https://api.douyin.wtf"
HERE = os.path.dirname(os.path.abspath(__file__))
SESSION = os.path.join(HERE, "dy_session.txt")
HEAD = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
# 2026-11-08 实测：本机代理下 api.douyin.wtf 的 python-requests 握手常超时，
# curl 同代理秒回。timeout 给足（30→60）能扛一部分；扛不住就走 dl_douyin_curl.sh。
TIMEOUT = 60


def _get(url, **kw):
    """带一次重试的 GET（网络抖动不致命）。"""
    last = None
    for attempt in range(2):
        try:
            return requests.get(url, timeout=TIMEOUT, **kw)
        except Exception as e:
            last = e
            print("  请求失败(第%d次): %s" % (attempt + 1, e))
            time.sleep(3)
    raise last


def login():
    r = _get(f"{BASE}/api/v1/auth/demo")
    demo = r.json()["data"]
    s = requests.Session()
    s.headers.update(HEAD)
    r = s.post(f"{BASE}/api/v1/auth/login", json={"username": demo["username"], "password": demo["password"]}, timeout=TIMEOUT)
    print("login:", r.json().get("success"))
    return s

def resolve(url):
    # 把 v.douyin.com 短链解析成 iesdouyin 分享页（API 需要内容 ID）
    if "v.douyin.com" in url:
        try:
            r = requests.get(url, headers=HEAD, allow_redirects=True, timeout=25)
            url = r.url
        except Exception as e:
            print("短链解析失败, 请直接传 iesdouyin 分享链接:", e)
    return url

def parse(s, url):
    url = resolve(url)
    enc = urllib.parse.quote(url, safe="")
    r = s.get(f"{BASE}/api/v1/douyin/video?url={enc}", timeout=60)
    d = r.json()
    if not d.get("success"):
        raise RuntimeError(json.dumps(d.get("error"), ensure_ascii=False))
    return d["data"]["task_id"]

def poll(s, tid, tries=40):
    for i in range(tries):
        r = s.get(f"{BASE}/api/v1/tasks/{tid}", timeout=30)
        d = r.json().get("data", {})
        st = d.get("state")
        if st == "done":
            return d["data"]
        if st == "failed":
            err = d.get("error", {})
            if err.get("retryable"):
                wait = err.get("retry_after", 120)
                print(f"  熔断中, 等 {wait}s 重试...")
                time.sleep(wait)
                return None  # 触发外层重提
            raise RuntimeError(json.dumps(err, ensure_ascii=False))
        time.sleep(5)
    raise TimeoutError("轮询超时")

def download(url, out):
    r = requests.get(url, headers={"Referer": "https://www.douyin.com/"}, stream=True, timeout=300)
    total = int(r.headers.get("Content-Length", 0))
    got = 0
    with open(out, "wb") as f:
        for chunk in r.iter_content(1 << 16):
            f.write(chunk); got += len(chunk)
    print(f"  下载 {got}/{total} bytes -> {out}")
    return out

def save_poster(data, base):
    # 顺手存全幅海报（SKILL.md 复盘用 media.covers[2] 全幅最清晰）
    # 2026-11-08 实测：covers 元素是 dict（{'url','urls','width','height'}），不是裸 URL 字符串。
    # 旧版直接当字符串用 → curl 报 "nested brace in position"，海报永远下不下来。
    try:
        covers = (data.get("media") or {}).get("covers") or (data.get("covers")) or []
        if not covers:
            return
        c = covers[2] if len(covers) > 2 else covers[-1]
        url = c.get("url") if isinstance(c, dict) else c
        if not url:
            return
        r = requests.get(url, headers={"Referer": "https://www.douyin.com/"}, timeout=60)
        poster = base + ".poster.jpg"
        with open(poster, "wb") as f:
            f.write(r.content)
        print(f"  封面 -> {poster}")
    except Exception as e:
        print("  封面下载跳过:", e)

def main():
    if len(sys.argv) < 2:
        print("用法: dl_douyin.py <抖音链接> [输出.mp4]")
        return
    url = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    try:
        s = login()
        data = None
        for attempt in range(8):
            tid = parse(s, url)
            print(f"提交解析 task={tid}")
            data = poll(s, tid)
            if data:
                break
            print("  重提解析...")
    except Exception as e:
        # 2026-11-08 实测：本机代理下 python-requests 与 api.douyin.wtf 的 TLS 握手
        # 稳定失败（60s 也扛不住），而同代理 curl 秒回 —— **不是超时问题，是不兼容**。
        # 所以直接自动降级到 curl 版，不在 requests 上耗时间。
        print(f"[降级] requests 路径失败（{type(e).__name__}: {e}）→ 切 curl 版")
        curl_sh = os.path.join(HERE, "dl_douyin_curl.sh")
        if os.path.isfile(curl_sh):
            import subprocess
            rc = subprocess.call(["bash", curl_sh, url, out or "douyin_curl_out.mp4"])
            return rc
        print("找不到 dl_douyin_curl.sh，请手动执行该脚本")
        return 2
    if not data:
        print("解析失败"); return
    title = (data.get("title") or "douyin")[:60]
    print("标题:", title)
    vurl = data["media"]["video"]["url"]
    if not out:
        safe = "".join(c if c.isalnum() else "_" for c in title)[:40]
        out = safe + ".mp4"
    out = os.path.join(HERE, out)
    download(vurl, out)
    save_poster(data, out)

if __name__ == "__main__":
    main()
