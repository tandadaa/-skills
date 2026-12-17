---
name: douyin-video-ref-download
description: 下载抖音视频做逐帧复盘参考的完整工作流（绕过 a_bogus 反爬）。当用户发来抖音分享链接并要求下载、学习、逐帧分析、复盘对标视频时使用。
agent_created: true
---

# 抖音视频下载复盘工作流

## 依赖与环境（2026-10 实测可用）
- **下载器**：技能自带 `./dl_douyin.py`，仅需 `requests`（本机 venv 已确认 `requests 2.34.2` 可用；缺失则 `pip install requests`）。
- **复盘工具链**：本机 venv 的 `python.exe` + `imageio_ffmpeg` 提供的 `ffmpeg`（路径用下方「自动发现」写法，避免硬编码失效）。
- **网络**：公共 demo 实例走 `api.douyin.wtf`；国内直连通常可用，偶发 `HTTP 000` 重试即可。
- `dl_douyin.py` 除视频外会顺手存一张全幅海报 `<输出>.poster.jpg`（取 `media.covers[2]`），复盘可直接当视觉锚。

## 背景：为什么 yt-dlp 行不通（2026-10 实测）
- 抖音 web 接口 `aweme/v1/web/aweme/detail` 强制要求浏览器端实时计算的 `a_bogus` 签名，yt-dlp 未实现（tiktok.py 内为 TODO）→ 报 "Fresh cookies needed"，**给全量登录 cookie 也没用**。
- `document.cookie` 取不到 HttpOnly 的 `ttwid`；Edge 127+ cookie 库有 App-Bound DPAPI 加密，外部进程解不开。
- 分享页 SSR 是纯 SPA，HTML 里无播放地址。
- 结论：**直接走 douyin.wtf 公共 API（服务端算签名），不要在 cookie/yt-dlp 上耗时间。**

## 没有链接时怎么自己找片（2026-10 验证）
- douyin.wtf 的 88 个端点里**没有搜索接口**，不能按片名搜抖音。
- 可行路径：WebSearch `《片名》 抖音/AI短剧/红果` → 虎扑/NGA/贴吧/高登等论坛帖经常直接贴 `v.douyin.com` 短链 → 交给 `dl_douyin.py`。
- 找不到直链的片（红果 App 独占/抖音精选独家）：改用 WebSearch 挖百科+深度专访做**元数据级复盘**（复盘注明来源等级：实测帧 > 元数据）。
- YouTube 镜像（港台媒体常转载）：本机 yt-dlp 走代理会 502，不可依赖。

## 可行路径（douyin.wtf v5.1.2 API）
1. 解析短链拿视频 ID（可选）：`curl -sIL "https://v.douyin.com/xxx/" | grep -i location`
2. 拿演示账号：`GET https://api.douyin.wtf/api/v1/auth/demo` → 返回 username/password
3. 登录拿会话 cookie：
   `curl -c session.txt -H "Content-Type: application/json" -d '{"username":"demo","password":"<demo密码>"}' https://api.douyin.wtf/api/v1/auth/login`
4. 提交解析（异步，202）：
   `curl -b session.txt "https://api.douyin.wtf/api/v1/douyin/video?url=<url编码后的分享链接>"`
   ⚠️ 不要加 `wait=true`（wait 是 float 秒数，传 true 会 400）。
5. 轮询任务（每 5-6s）：
   `curl -b session.txt https://api.douyin.wtf/api/v1/tasks/<task_id>` → `state: pending→running→done`
6. 从 `data.data.media.video.url` 取直链下载：
   `curl -L -H "Referer: https://www.douyin.com/" -o out.mp4 "<直链>"`
   大文件用 `-C -` 断点续传（直链 1 小时左右过期，过期就重新解析）。

## 坑位清单
- **★ `requests` 走代理必超时，curl 兜底秒回（2026-11-08 再次实测确认）**：`dl_douyin.py` 访问 `api.douyin.wtf` 稳定 `ReadTimeout`（连 `auth/demo` 都拿不到），**同代理 curl 同秒回 200**。**默认直接用 `dl_douyin_curl.sh`**。已把 `dl_douyin.py` 的 timeout 从 20s 提到 60s 并加一次重试，能扛一部分但仍不稳 —— **不是网络问题，是 python TLS 客户端与该代理不兼容**。
- **★ `media.covers[]` 元素是 dict 不是 URL 字符串（2026-11-08 修）**：旧代码 `covers[2]` 直接当字符串喂 curl → 报 `curl: (3) nested brace in position 331`，**海报永远下不下来，而且不报错**（脚本还打印了 "poster ->"）。实际结构是 `{'url':..., 'urls':[...], 'width':..., 'height':...}`。**修法**：取 `covers[2]['url']`。两个下载器（py 版 + curl 版）均已修。
- **★ 海报 URL 查找要递归，不能硬编码路径（2026-11-08 修）**：不同接口版本 covers 的位置不同（`data.data.media.covers` / `data.data.covers` / 更深嵌套），写死必失效 → 改为递归查找第一个 `covers` 列表。
- **抽帧判据不是「漫剧不抽帧」，是「画面是否真静止」（2026-11-08 修正）**：原坑位把「动态漫类不抽帧」写成了品类规则。**实测游戏 CG 完全可抽**：30.12s / 1080×1920 / 30fps，`select='gt(scene,0.30)'` 拿到 **7 次硬切**，时间墙 + 高分辨率关键帧全部正常。**真正抽不出帧的是画面真静止的动态漫**（漫画分镜 + 微动效）。→ 判据改成「先试抽，抽不出再降级」。
- **短链必须先解析**：直接把 `v.douyin.com/xxx/` 传给 API 会报 `INVALID_PARAM missing content_id`。先 `curl -sL` 跟随重定向拿真实地址（`www.iesdouyin.com/share/video/<ID>/` 或 `www.douyin.com/video/<ID>`），再传给 API。**技能已自带 `./dl_douyin.py`（与 SKILL.md 同目录，已内置短链解析+熔断重试+下载+封面图），换任何工作区都能直接用**，用法：`python ./dl_douyin.py "<任意抖音链接>" [输出.mp4]`（输出文件与封面图落在脚本同目录）。**若报超时改用 `./dl_douyin_curl.sh "<链接>" <输出.mp4>`**（纯 curl 走 API 全流程 + 本地 python 只做 JSON 解析，不走网络）。
- **熔断**：公共 demo 实例可能报 `ENDPOINT_CIRCUIT_OPEN`（state=failed, retryable）→ 等 retry_after 秒重提即可，一般 2-3 分钟。
- 旧版接口 `/api/hybrid/video_data` 已 404，别再用。
- 环境 cdn 某些时刻对 *.douyin.wtf 瞬断（HTTP 000），重试即可。
- **动态漫（motion comic）类视频不要抽帧**：画面是漫画分镜+配音+微动效，基本无硬切 → `scene detection` 阈值压到 0.01 仍 0 帧，定时采样也会 Conversion failed。复盘直接吃 API 元数据（title/desc/author/stats/duration_ms）+ 封面图（`media.covers[2]` 全幅海报最清晰），不抽帧。
- **上游坏文件兜底（H.264 PPS 损坏）**：若下载流报 `non-existing PPS` / `Decode error rate 1 exceeds maximum`，且**重下两次字节完全一致**=上游/CDN 缓存了坏文件，本机 ffmpeg（ignore_err/重封装/annexb/按帧号取）全失效 → 放弃抽帧，改用 `media.covers[2]`（obj 全幅海报）做视觉锚；`media.video.url` 与 `streams[0].url` 同源 CDN，不可救。封面图本机模型无法像素级审阅，只作交付给用户看的视觉锚，文本复盘严格基于元数据。
- **python-requests 代理 TLS 握手超时（2026-10-08 实测）**：requests 走本机代理对 api.douyin.wtf 稳定 SSL 握手超时（20-30s），**同代理 curl 秒回 200** —— python TLS 客户端与该代理不兼容，非网络问题；NO_PROXY=*/去代理直连也读超时，别在 requests 上耗。兜底：`./dl_douyin_curl.sh "<链接>" <输出.mp4>`（纯 curl 走 API 全流程 + 本地 python 只做 JSON 解析，不走网络）。
- **死短链识别**：`v.douyin.com` 短链 302 到裸 `www.douyin.com`（Location 无 video id）+ 跟随 GET 404 = **链接已过期/复制缺字**，换 UA/去尾斜杠/直接喂 API 全部无效。直接请用户从 App 重新复制分享链接，别猜短码。
- **★ douyin.wtf 整站宕机（2026-10-14 实测，两次连续踩到）**：`api.douyin.wtf/api/v1/auth/demo` 与 `/health` 返 **HTTP 530 + 正文 `error code: 1033`**，主站 `douyin.wtf` 直接 **000 超时**；同时 `dl_douyin_curl.sh` 会卡在空 task_id 轮询 40 次、`dl_douyin.py` 抛 `ReadTimeout`。
  **判定**：530/1033 = Cloudflare Tunnel 源站不可达（**服务商侧故障**，不是我们的代理/网络）——`--noproxy '*'` 直连同样超时即可确认。**别在重试上耗**（等 2 分钟再来一次，仍 530 就换路径）。
  **降级路径（实测可用，30 秒拿到"标题+封面+链接"）**：
  1. `curl -sL -o /dev/null -w '%{url_effective}' "<短链>"` → 拿 `www.douyin.com/video/<ID>`
  2. `WebFetch https://www.douyin.com/video/<ID>` → 能返回 **标题全文 + 封面图 URL（douyinpic CDN，带签名）**
  3. `curl -L -H "Referer: https://www.douyin.com/" -o cover.jpg "<封面URL>"` → 下载封面（实测 30KB / HTTP 200）
  4. **用 Read 工具看图**（本机模型可读图）→ 封面上的大字标题常有信息量（本次封面直接写着「1秒钟 解决人物场景一致性 #技术全景」）
  ⚠️ 这一步只能拿到**元数据 + 封面**，**拿不到视频本体与口播** → 复盘必须标注"元数据级"，**不许拿同题材第三方文章冒充实测**。

## 拿到 mp4 后的复盘流水线（本机 venv）
> 路径为机器相关，下面用「自动发现」写法避免硬编码失效；若需手写，把用户名 `谭` 换成你自己的。
```bash
# 自动发现（推荐）：venv python 固定，ffmpeg 由 imageio_ffmpeg 提供
PY="C:/Users/谭/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
FF="$("$PY" -c "import imageio_ffmpeg,os;print(os.path.join(os.path.dirname(imageio_ffmpeg.__file__),'binaries','ffmpeg-win-x86_64-v7.1.exe'))")"
echo "FF=$FF"; echo "PY=$PY"
# 元数据（无 ffprobe，用 ffmpeg -i）
"$FF" -i video.mp4 2>&1 | grep -E "Duration|Stream"
# 镜头切分关键帧（每切镜一帧 + showinfo 时间戳）
"$FF" -i video.mp4 -vf "select='gt(scene,0.30)',showinfo,scale=960:-1" -fps_mode vfr -q:v 3 frames/shot_%03d.jpg -y 2> scene.log
# 节奏统计：ASL / 急切镜占比（解析 scene.log 的 pts_time）
# 时间墙总览（每5秒一格，9x9 拼版，多页用 %02d）
"$FF" -i video.mp4 -vf "fps=1/5,scale=240:135,tile=9x9" -fps_mode passthrough -q:v 4 sheet_%02d.jpg -y
```
用 Read 工具读时间墙 + 抽样关键帧（字幕可读）→ 出四维复盘（分镜节奏/运镜/台词环境/面部表情）。
分析类短视频(≤10min)：1fps 太多，用 scene detection + 时间墙；台词看关键帧全分辨率。

## 复盘报告固定产出
对比矩阵（时长/ASL/急切镜占比/节奏曲线）+ 四维拆解 + 可抄方法论 + H3 六段式示范片段（英文描述 + `<d>[Chinese]…</d>`）+ 移植三点结论。
