#!/bin/bash
# curl 版抖音下载器 —— python-requests 与本机代理 TLS 握手不兼容时的兜底
# 落盘全程用工作区路径，避免 Windows /tmp 跨进程不持久
# 用法: dl_douyin_curl.sh "<抖音链接>" <输出.mp4>
URL="$1"
OUT="$2"
BASE="https://api.douyin.wtf"
PY="C:/Users/谭/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
UA="Mozilla/5.0"
CURL="curl -sS --retry 3 --retry-delay 5 --retry-all-errors --max-time 45 -H User-Agent:$UA"
WSDIR="C:/Users/谭/.workbuddy/_tmp"
mkdir -p "$WSDIR"
export WSDIR

[ -z "$URL" ] && { echo "用法: $0 <抖音链接> <输出.mp4>"; exit 2; }
[ -z "$OUT" ] && OUT="douyin_curl_out.mp4"

echo "== 1. 解析短链 =="
REAL=$(curl -sL --max-time 25 -o /dev/null -w '%{url_effective}' "$URL")
echo "REAL=$REAL"
[ -z "$REAL" ] && REAL="$URL"

echo "== 2. demo 账号 =="
DEMO_JSON=$($CURL "$BASE/api/v1/auth/demo")
USER=$(printf '%s' "$DEMO_JSON" | "$PY" -c "import sys,json;print(json.load(sys.stdin)['data']['username'])")
PASS=$(printf '%s' "$DEMO_JSON" | "$PY" -c "import sys,json;print(json.load(sys.stdin)['data']['password'])")
echo "USER=$USER"

echo "== 3. 登录 =="
LOGIN=$($CURL -c "$WSDIR/dy_curl_sess.txt" -H "Content-Type: application/json" -d "{\"username\":\"$USER\",\"password\":\"$PASS\"}" "$BASE/api/v1/auth/login")
echo "LOGIN_OK=$(printf '%s' "$LOGIN" | "$PY" -c "import sys,json;print(json.load(sys.stdin).get('success'))" 2>/dev/null)"

echo "== 4. 提交解析 =="
ENC=$("$PY" -c "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1],safe=''))" "$REAL")
SUB=$($CURL -b "$WSDIR/dy_curl_sess.txt" "$BASE/api/v1/douyin/video?url=$ENC")
TASK=$(printf '%s' "$SUB" | "$PY" -c "import sys,json;print(json.load(sys.stdin)['data']['task_id'])")
echo "TASK=$TASK"

echo "== 5. 轮询 =="
RAW=""
for i in $(seq 1 40); do
  POLL=$($CURL -b "$WSDIR/dy_curl_sess.txt" "$BASE/api/v1/tasks/$TASK")
  STATE=$(printf '%s' "$POLL" | "$PY" -c "import sys,json;print(json.load(sys.stdin).get('data',{}).get('state',''))" 2>/dev/null)
  echo "poll $i: $STATE"
  if [ "$STATE" = "done" ]; then
    printf '%s' "$POLL" > "$WSDIR/dy_task.json"
    RAW="$WSDIR/dy_task.json"
    break
  fi
  if [ "$STATE" = "failed" ]; then
    echo "解析失败: $POLL"; exit 1
  fi
  sleep 5
done
[ -n "$RAW" ] || { echo "轮询超时"; exit 1; }

echo "== 6. 提取直链 =="
"$PY" - <<'PYEOF'
import json,sys,os
d=json.load(open(os.path.join(os.environ['WSDIR'],'dy_task.json'),encoding='utf-8'))
# 尝试多种可能的结构
def find_url(o,path=[]):
    if isinstance(o,dict):
        for k,v in o.items():
            if k in ("url",) and isinstance(v,str) and v.startswith("http"):
                return v
            r=find_url(v,path+[k])
            if r: return r
    elif isinstance(o,list):
        for it in o:
            r=find_url(it,path)
            if r: return r
    return None
vurl=find_url(d)
title=None
try: title=d['data']['data'].get('title') or d.get('data',{}).get('title')
except: pass
# 同时定位 media.video.url（douyin.wtf 常见结构）
mv=None
try: mv=d['data']['data']['media']['video']['url']
except: pass
src=vurl or mv
open(os.path.join(os.environ['WSDIR'],'dy_vurl.txt'),'w').write(src or "")
print("TITLE=",title)
print("VURL=",(src or "")[:160])
PYEOF

VURL=$(cat "$WSDIR/dy_vurl.txt")
[ -z "$VURL" ] && { echo "未提取到直链，原始 JSON 已存 dy_task.json"; exit 1; }

echo "== 7. 下载视频 =="
curl -sS -L --retry 5 --retry-delay 8 --retry-all-errors -C - --max-time 900 -H "Referer: https://www.douyin.com/" -o "$OUT" "$VURL"
ls -la "$OUT"

echo "== 8. 海报 =="
PURL=$("$PY" -c "
import json,os
d=json.load(open(os.path.join(os.environ['WSDIR'],'dy_task.json'),encoding='utf-8'))
def find_covers(o):
    if isinstance(o,dict):
        if isinstance(o.get('covers'),list): return o['covers']
        for v in o.values():
            r=find_covers(v)
            if r: return r
    elif isinstance(o,list):
        for it in o:
            r=find_covers(it)
            if r: return r
    return None
cov=find_covers(d) or []
if not cov: print(''); raise SystemExit
c = cov[2] if len(cov)>2 else cov[-1]
# 2026-11-08 实测：covers 元素是 dict（{'url','urls','width','height'}），
# 旧版直接当字符串 → curl 报 'nested brace in position'，海报永远下不下来。
print(c.get('url') if isinstance(c,dict) else c)
")
if [ -n "$PURL" ]; then
  curl -sS -L --max-time 60 -H "Referer: https://www.douyin.com/" -o "${OUT%.mp4}.poster.jpg" "$PURL" && echo "poster -> ${OUT%.mp4}.poster.jpg"
fi
echo "== 完成 =="
