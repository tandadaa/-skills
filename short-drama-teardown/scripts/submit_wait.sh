#!/bin/bash
# wait= 直返式提交：绕过被限流的 /tasks/ 轮询端点
OUT="C:/Users/谭/WorkBuddy/2026-10-08-00-05-50/瞒天过海_郑威独白.mp4"
BASE="https://api.douyin.wtf"
WSDIR="C:/Users/谭/WorkBuddy/2026-10-08-00-05-50"
PY="C:/Users/谭/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
UA="Mozilla/5.0"
SESS="$WSDIR/dy_curl_sess.txt"
REAL="https://www.douyin.com/video/7524606812922940722?previous_page=web_code_link"

ENC=$("$PY" -c "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1],safe=''))" "$REAL")

echo "== 提交+wait=60 直返 =="
curl -sS --retry 2 --retry-delay 8 --max-time 75 -H "User-Agent: $UA" -b "$SESS" "$BASE/api/v1/douyin/video?url=$ENC&wait=30" -o "$WSDIR/wait_test.json" -w "HTTP %{http_code} size=%{size_download}\n"

echo "== 检查返回 =="
"$PY" - <<'PYEOF'
import json
p=r"C:/Users/谭/WorkBuddy/2026-10-08-00-05-50/wait_test.json"
import os
if not os.path.exists(p):
    print("无响应文件"); raise SystemExit
raw=open(p,encoding='utf-8',errors='ignore').read()
print("raw len=",len(raw))
try:
    d=json.loads(raw)
except Exception as e:
    print("JSON解析失败:",e); raise SystemExit
print("state=",d.get('data',{}).get('state'))
def find_url(o):
    if isinstance(o,dict):
        for k,v in o.items():
            if k=="url" and isinstance(v,str) and v.startswith("http"): return v
            r=find_url(v)
            if r: return r
    elif isinstance(o,list):
        for it in o:
            r=find_url(it)
            if r: return r
    return None
vurl=find_url(d)
try:
    if not vurl: vurl=d['data']['data']['media']['video']['url']
except: pass
open(r"C:/Users/谭/WorkBuddy/2026-10-08-00-05-50/瞒天过海_vurl.txt","w").write(vurl or "")
print("VURL=",(vurl or "")[:160])
PYEOF

VURL=$(cat "$WSDIR/瞒天过海_vurl.txt")
[ -z "$VURL" ] && { echo "未拿到直链"; exit 1; }
echo "== 下载视频 =="
curl -sS -L --retry 5 --retry-delay 8 --retry-all-errors -C - --max-time 900 -H "Referer: https://www.douyin.com/" -o "$OUT" "$VURL"
ls -la "$OUT"
echo "== 完成 =="
