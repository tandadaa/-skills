#!/bin/bash
# 补完脚本：复用已提交 task_id + 已存 cookie，轻量轮询（长超时防限流慢传），拿到直链后下载
TASK="2c59740f-5ca4-456b-b959-fe7ce713ccd1"
OUT="C:/Users/谭/WorkBuddy/2026-10-08-00-05-50/瞒天过海_郑威独白.mp4"
BASE="https://api.douyin.wtf"
WSDIR="C:/Users/谭/WorkBuddy/2026-10-08-00-05-50"
PY="C:/Users/谭/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
UA="Mozilla/5.0"
SESS="$WSDIR/dy_curl_sess.txt"

echo "== 轻量轮询 task=$TASK =="
RAW=""
for i in $(seq 1 15); do
  POLL=$(curl -sS --retry 2 --retry-delay 8 --max-time 180 -H "User-Agent: $UA" -b "$SESS" "$BASE/api/v1/tasks/$TASK")
  STATE=$(printf '%s' "$POLL" | "$PY" -c "import sys,json
try:
    print(json.load(sys.stdin).get('data',{}).get('state',''))
except Exception as e:
    print('')" 2>/dev/null)
  echo "poll $i: state=$STATE"
  if [ "$STATE" = "done" ]; then
    printf '%s' "$POLL" > "$WSDIR/瞒天过海_task.json"
    RAW="$WSDIR/瞒天过海_task.json"
    break
  fi
  if [ "$STATE" = "failed" ]; then
    echo "任务失败: $POLL"; exit 1
  fi
  sleep 15
done
[ -n "$RAW" ] || { echo "轮询未成功（可能仍限流），稍后重试"; exit 1; }

echo "== 提取直链 =="
"$PY" - <<'PYEOF'
import json
d=json.load(open(r"C:/Users/谭/WorkBuddy/2026-10-08-00-05-50/瞒天过海_task.json",encoding='utf-8'))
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
vurl=find_url(d) or (lambda: d['data']['data']['media']['video']['url'])()
open(r"C:/Users/谭/WorkBuddy/2026-10-08-00-05-50/瞒天过海_vurl.txt","w").write(vurl or "")
print("VURL=",(vurl or "")[:160])
PYEOF
VURL=$(cat "$WSDIR/瞒天过海_vurl.txt")
[ -z "$VURL" ] && { echo "未提取到直链"; exit 1; }

echo "== 下载视频 =="
curl -sS -L --retry 5 --retry-delay 8 --retry-all-errors -C - --max-time 900 -H "Referer: https://www.douyin.com/" -o "$OUT" "$VURL"
ls -la "$OUT"
echo "== 完成 =="
