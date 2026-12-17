#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
崩坏谱逐帧探针（ai-director-craft · 只读 / 只报不判 / 不进门禁）
============================================================
用途：对一段 AI 视频成片做**逐帧时序**扫描，验证 §2.4 崩坏谱 / §三十八 崩坏三机制
      （M1 压缩近似 / M2 时序注意力无对象追踪 / M3 统计运动非物理）的抽帧判据
      是否能被读出来。

    设计纪律（与 参考职责探针.py 同路线）：
  - 只读输入视频，不修改任何文件。
  - 只**报告**可疑帧区间，不做语义判定（是否真废由人看）。
  - 默认退出码 0，不进 一键体检 CHECKERS，不破坏门禁契约。
  - 结果行以 RESULT_ 开头，避免被门禁正则误双计。
  - 核心判据纯 cv2 + numpy；**可选**重模型补验（mediapipe Tasks API）仅在
    --mediapipe 且对应 .task 模型存在时启用，默认关闭以保轻量。
    身份/手崩的精确 embedding 判据仍可作降级接口，检测不到时输出 NEED_MODEL
    提示，绝不假报错、绝不假数据。

两种模式：
  - 抽样模式（默认 / --frames N）：均匀抽 N 帧，只在抽样点之间算相邻判据。
        ⚠ 已知局限：抽样间隔大（如 0.5s）会把正常运镜误判为 M2_jump 假阳。
        仅用于快速预览，不可用于销账结论。
  - 全帧模式（--full）：逐帧扫描全片（间隔 1 帧）算相邻 SSIM / 颜色矩 / 高频能量差，
        报告**真实帧号 + 连续区间合并**。销账 §三十八 必须用此模式。

M1/M2/M3 降级判据映射：
  M1 线条抖动(boil)   → 梯度幅值差异(相邻帧 Sobel 梯度，对亚像素/Canny 噪声钝感)：清晰度稳 + 梯度差异稳健离群=boil；
                        模糊(blur)靠 gDiff 低天然排除（根除「把糊当抖」），整体平移靠 sn>=2 排除
  M2 帧间跳变         → 相邻帧 SSIM 骤降（全帧）→ 物体消失 / 大切 / 时序不连续 候选
  M2 风格漂移         → 每帧 RGB 颜色矩相邻帧欧氏距离（全帧）→ 风格漂 候选
  M3 运动不连续       → 光流幅值序列异常突变（--motion 才跑，慢）→ 鬼畜 / 卡顿 候选
  M2 身份漂移(补验)   → mediapipe FaceLandmarker 脸部几何漂移（--mediapipe，启发式，主脸尺寸过滤）
  M1 手崩(补验)       → mediapipe HandLandmarker 多指/手部丢失（--mediapipe，启发式，主手尺寸过滤）
  注：以上两槽位默认（无 --mediapipe 或 .task 缺失）仍降级为 NEED_MODEL 提示，绝不假报错/假数据。
      启用后判据为「几何启发式」非 embedding 真匹配，国漫/动画脸召回低、假阳高，仅作可疑帧提示，销账必人眼复核。

内置 --selftest：用合成帧验证 boil / jump 判据能抓到注入的异常，不靠真片。
"""
import sys, os, re, argparse
import numpy as np
import cv2

N_FRAMES = 20          # 默认抽帧数，对标销账方案「抽 20 帧」
BOIL_Z   = 2.5         # boil：高频能量差局部离群阈值（标准差倍数）
JUMP_THR = 0.80        # jump：相邻帧 SSIM 低于此值判骤降
STYLE_DRIFT = 0.06     # style：颜色矩相邻帧欧氏距离阈值

SLOT = ('M1_boil', 'M2_jump', 'M2_style', 'M3_motion', 'M2_identity', 'M1_hand')


def _gray(f):
    return cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)


def high_freq_energy(frame):
    return float(np.std(cv2.Laplacian(_gray(frame), cv2.CV_64F)))


def ssim_neighbor(a, b):
    """简化 SSIM（亮度/对比/结构），返回 0..1。"""
    a = _gray(a).astype(np.float64)
    b = _gray(b).astype(np.float64)
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    mu_a, mu_b = a.mean(), b.mean()
    sa, sb = a.var(), b.var()
    cov = ((a - mu_a) * (b - mu_b)).mean()
    num = (2 * mu_a * mu_b + c1) * (2 * cov + c2)
    den = (mu_a ** 2 + mu_b ** 2 + c1) * (sa + sb + c2)
    return float(num / den) if den else 0.0


def color_moments(frame):
    f = frame.astype(np.float64) / 255.0
    out = []
    for c in range(3):
        ch = f[:, :, c]
        out.extend([ch.mean(), ch.std()])
    return np.array(out)  # 6 维 RGB mean/std


def motion_magnitude(prev, cur):
    flow = cv2.calcOpticalFlowFarneback(_gray(prev), _gray(cur), None,
                                        0.5, 3, 15, 3, 5, 1.2, 0)
    mag = np.sqrt(flow[:, :, 0] ** 2 + flow[:, :, 1] ** 2)
    return float(np.mean(mag))


def _shift_bin(img, dx, dy):
    """把二值图按整数像素平移（边界外补 0，不循环）。"""
    h, w = img.shape
    out = np.zeros_like(img)
    sy0, sy1 = max(0, dy), min(h, h + dy)
    sx0, sx1 = max(0, dx), min(w, w + dx)
    ty0, ty1 = sy0 - dy, sy1 - dy
    tx0, tx1 = sx0 - dx, sx1 - dx
    if ty1 > ty0 and tx1 > tx0:
        out[ty0:ty1, tx0:tx1] = img[sy0:sy1, sx0:sx1]
    return out


def edge_pos_inconsistency(a, b, max_shift=4):
    """边缘位置一致性（M1_boil v2 核心，纯 cv2+numpy）。
    判别 boil(边缘位置跳) vs blur(清晰度变但位置不动)：
      - 缩小到长边<=256 抗噪提速，取 Canny 边缘并轻微膨胀(抗 blur 细边消失)
      - 算相邻帧边缘 XOR 比例 xor_raw；再在 ±max_shift 位移网格上找最小 XOR(对齐)
      - shift_norm = 最佳对齐位移的 L2 范数；xor_score = xor_raw - xor_aligned
      - boil:  shift_norm>=1 且 xor_score 大(差异主要由位移解释)
      - blur:  shift_norm≈0 → xor_score≈0(差异非位移可解释，不报)
    返回 (shift_norm, xor_raw, xor_aligned, xor_score)。
    """
    tw = 192
    long = max(a.shape[1], a.shape[0])
    if long > tw:
        sc = tw / float(long)
        a = cv2.resize(a, (int(a.shape[1] * sc), int(a.shape[0] * sc)))
        b = cv2.resize(b, (int(b.shape[1] * sc), int(b.shape[0] * sc)))
    k = np.ones((2, 2), np.uint8)
    ea = cv2.dilate(cv2.Canny(_gray(a), 50, 150), k, 1) > 0
    eb = cv2.dilate(cv2.Canny(_gray(b), 50, 150), k, 1) > 0
    denom = max(int((ea.sum() + eb.sum()) / 2), 1)
    xor_raw = float(np.logical_xor(ea, eb).sum()) / denom
    best = (0, 0); best_xor = xor_raw
    for dy in range(-max_shift, max_shift + 1):
        for dx in range(-max_shift, max_shift + 1):
            if dx == 0 and dy == 0:
                continue
            sh = _shift_bin(eb.astype(np.uint8), dx, dy) > 0
            x = float(np.logical_xor(ea, sh).sum()) / denom
            if x < best_xor:
                best_xor = x; best = (dx, dy)
    shift_norm = float(np.hypot(best[0], best[1]))
    return shift_norm, xor_raw, best_xor, xor_raw - best_xor


def _grad_mag(f):
    """灰度图的 Sobel 梯度幅值（连续值，对亚像素/线宽抖动钝感）。"""
    g = _gray(f).astype(np.float64)
    gx = cv2.Sobel(g, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_64F, 0, 1, ksize=3)
    return np.sqrt(gx ** 2 + gy ** 2)


def grad_diff(a, b):
    """梯度幅值归一化差异（边缘位置一致性度量，M1_boil v4 核心）。
    相比 Canny 二值 XOR，对亚像素/线宽/Canny 噪声钝感，仅对「边缘几何位置跳」敏感：
      - 静止镜头正常细节 → gDiff 低（median 量级，属基线噪声）
      - 局部线条抖(boil) → 线条位置跳 → gDiff 高
      - 模糊(blur)       → 边缘变弱但位置不动 → gDiff 低（靠此天然排除「把糊当抖」）
    返回归一化均值差异（0..~1）。
    """
    tw = 192
    long = max(a.shape[1], a.shape[0])
    if long > tw:
        sc = tw / float(long)
        a = cv2.resize(a, (int(a.shape[1] * sc), int(a.shape[0] * sc)))
        b = cv2.resize(b, (int(b.shape[1] * sc), int(b.shape[0] * sc)))
    ga, gb = _grad_mag(a), _grad_mag(b)
    denom = max(float(ga.mean() + gb.mean()), 1e-9)
    return float(np.abs(ga - gb).mean()) / denom


def _merge_runs(idxs):
    """把帧号列表（整数或 (帧号,值) 元组）合并成连续区间字符串。"""
    if not idxs:
        return '—'
    idxs = sorted(set(int(x[0] if isinstance(x, tuple) else x) for x in idxs))
    runs, s, p = [], idxs[0], idxs[0]
    for x in idxs[1:]:
        if x == p + 1:
            p = x
        else:
            runs.append((s, p)); s = p = x
    runs.append((s, p))
    return ', '.join(('%d' % a) if a == b else ('%d-%d' % (a, b)) for a, b in runs)


# ---------- 重模型补验（mediapipe Tasks API，可选，需 .task 模型文件） ----------
# 设计纪律：默认不加载；仅当 --mediapipe 且模型文件存在时才跑。
# 否则 M2_identity / M1_hand 维持 NEED_MODEL 降级提示，绝不假报错/假数据。
# 注意：mediapipe 人脸/手模型均用真实照片训练，对国漫/动画脸召回偏低，
#       以下判据为「几何启发式」补验，非 embedding 真身份匹配，销账务必人眼复核。
import os as _os
_SCRIPT_DIR = _os.path.dirname(_os.path.abspath(__file__))
MODEL_DIR = _os.path.join(_SCRIPT_DIR, 'models')
HAND_MODEL = _os.path.join(MODEL_DIR, 'hand_landmarker.task')
FACE_MODEL = _os.path.join(MODEL_DIR, 'face_landmarker.task')

_MP = None  # 懒加载缓存：None=未试 / False=不可用 / tuple=可用
import tempfile as _tempfile
# 缓存目录必须是纯 ASCII（mediapipe C++ 层打不开含中文路径的文件；
# 用户目录 C:\Users\谭\... 含中文，故不用 tempfile.gettempdir()）。
_MP_MODEL_CACHE = r'C:\Windows\Temp\ai_director_mp_models'


def _ascii_model_path(model_path):
    """mediapipe 的 C++ 层无法打开含非 ASCII（如中文用户名）的路径，
    遇到此类路径时复制到 ASCII 临时目录再返回；纯 ASCII 路径原样返回。带缓存避免重复拷贝。"""
    if not _os.path.exists(model_path):
        return model_path
    if model_path.isascii():
        return model_path
    try:
        _os.makedirs(_MP_MODEL_CACHE, exist_ok=True)
        dst = _os.path.join(_MP_MODEL_CACHE, _os.path.basename(model_path))
        if not _os.path.exists(dst) or _os.path.getsize(dst) != _os.path.getsize(model_path):
            import shutil
            shutil.copyfile(model_path, dst)
        return dst
    except Exception:
        return model_path


def _load_mp():
    """懒加载 mediapipe 模块；不可用返回 None。"""
    global _MP
    if _MP is not None:
        return _MP if _MP else None
    try:
        import mediapipe as mp
        _MP = mp
    except Exception:
        _MP = False
    return _MP if _MP else None


def _make_detector(model_path, kind):
    """按 kind 建 HandLandmarker / FaceLandmarker；模型缺失返回 None。"""
    mp = _load_mp()
    if mp is None or not _os.path.exists(model_path):
        return None
    asset = _ascii_model_path(model_path)
    from mediapipe.tasks import python as tasks_python
    from mediapipe.tasks.python import vision
    base = tasks_python.BaseOptions(model_asset_path=asset)
    if kind == 'hand':
        opt = vision.HandLandmarkerOptions(
            base_options=base, num_hands=2, running_mode=vision.RunningMode.IMAGE,
            min_hand_detection_confidence=0.7, min_hand_presence_confidence=0.7,
            min_tracking_confidence=0.6)
        return vision.HandLandmarker.create_from_options(opt)
    opt = vision.FaceLandmarkerOptions(
        base_options=base, num_faces=4, running_mode=vision.RunningMode.IMAGE,
        output_face_blendshapes=False, output_facial_transformation_matrixes=False,
        min_face_detection_confidence=0.7, min_face_presence_confidence=0.7,
        min_tracking_confidence=0.6)
    return vision.FaceLandmarker.create_from_options(opt)


def _mp_image(mp, frame):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)


# 手部 21 关键点：指尖 / PIP 关节
_HAND_TIPS = (4, 8, 12, 16, 20)
_HAND_PIPS = (3, 6, 10, 14, 18)

# 仅跟踪主角色（足够大的脸/手），过滤背景小脸/小手的抖动误报
MIN_FACE_W = 0.08   # 主脸归一化包围盒宽下限（占帧宽比例）
MIN_HAND_W = 0.06


def _bbox_w(lm):
    xs = [p.x for p in lm]
    return max(xs) - min(xs)


def _dominant_face(faces):
    """返回最大的脸；若最大脸归一化宽 < MIN_FACE_W（背景小脸）则忽略返回 None。"""
    if not faces:
        return None
    dom = max(faces, key=_bbox_w)
    return dom if _bbox_w(dom) >= MIN_FACE_W else None


def _count_extended_fingers(lm):
    """数伸展手指数（地标归一化 x,y）。>5 即不可能 → 多指/并指 artifact。"""
    def d(a, b):
        return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5
    wrist = lm[0]
    return sum(1 for tip, pip in zip(_HAND_TIPS, _HAND_PIPS)
               if d(lm[tip], wrist) > d(lm[pip], wrist) * 1.05)


def _face_sig(lm):
    """主脸几何签名：中心 / 尺寸 / 比例（眼距·鼻长）。用于跨帧漂移比对。"""
    xs = [p.x for p in lm]; ys = [p.y for p in lm]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = (x1 - x0), (y1 - y0)
    eye = ((lm[33].x - lm[263].x) ** 2 + (lm[33].y - lm[263].y) ** 2) ** 0.5
    nose = ((lm[1].x - lm[168].x) ** 2 + (lm[1].y - lm[168].y) ** 2) ** 0.5
    return ((x0 + x1) / 2, (y0 + y1) / 2, w, h,
            (eye / w if w > 1e-4 else 0.0), (nose / h if h > 1e-4 else 0.0))


def hand_collapse(flags_out, frames, detector, mp):
    """M1_hand：手部崩坏补验（启发式）。多指 artifact 或单帧手部丢失 → 候选。
    仅跟踪足够大的手（>=MIN_HAND_W），过滤画面角落小手的抖动误报。"""
    prev = None
    for i, fr in enumerate(frames):
        try:
            res = detector.detect(_mp_image(mp, fr))
            hands = res.hand_landmarks or []
        except Exception:
            hands = []
        hands = [h for h in hands if _bbox_w(h) >= MIN_HAND_W]
        nh = len(hands)
        if any(_count_extended_fingers(h) > 5 for h in hands):
            flags_out.append((i, 'extra_finger'))
        elif prev is not None and prev > 0 and nh == 0:
            flags_out.append((i, 'hand_drop'))
        prev = nh


def face_drift(flags_out, frames, detector, mp, ssim_seq=None):
    """M2_identity：脸部几何漂移补验（启发式，非 embedding）。
    仅跟踪主脸（足够大）；主脸几何签名在连续帧大跳变且非切镜 → 漂移候选；
    主脸邻帧有、当前无 → 丢脸候选；背景小脸抖动一律忽略。"""
    prev = None
    prev_has = False
    for i, fr in enumerate(frames):
        try:
            res = detector.detect(_mp_image(mp, fr))
            faces = res.face_landmarks or []
        except Exception:
            faces = []
        dom = _dominant_face(faces)
        if dom is None:
            if prev_has:
                flags_out.append((i, 'face_drop'))  # 主脸丢失
            prev = None; prev_has = False; continue
        s = _face_sig(dom)
        if prev is not None:
            dpos = ((s[0] - prev[0]) ** 2 + (s[1] - prev[1]) ** 2) ** 0.5
            dsz = abs(s[2] - prev[2]) + abs(s[3] - prev[3])
            dratio = abs(s[4] - prev[4]) + abs(s[5] - prev[5])
            is_cut = (ssim_seq is not None and (i - 1) < len(ssim_seq)
                      and ssim_seq[i - 1] < JUMP_THR)
            if (dpos > 0.08 or dsz > 0.12 or dratio > 0.05) and not is_cut:
                flags_out.append((i, 'geom_drift'))
        prev = s; prev_has = True


# ---------- 抽样模式（向后兼容，仅预览） ----------
def sample_frames(path, n):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return [], 0.0, 0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    idxs = sorted(set(int(round(i * (total - 1) / max(1, n - 1))) for i in range(n))) if total > 1 else [0]
    frames, last = [], -1
    for fi in idxs:
        if fi < 0 or (total and fi >= total):
            continue
        if fi != last:
            cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, fr = cap.read()
        if ok:
            frames.append(fr); last = fi
    cap.release()
    return frames, fps, total


def analyze_sample(frames, mp_ctx=None):
    res = {k: {'flags': [], 'note': ''} for k in SLOT}
    n = len(frames)
    if n < 2:
        res['M1_boil']['note'] = '帧数不足，无法判'
        return res
    # M1_boil v4：梯度幅值差异（边缘位置一致性，对 Canny/亚像素噪声钝感）。
    # 根除「把糊当抖」：blur 时清晰度降 → stable 排除；且 blur 的 gDiff 低，天然不报。
    # 仅报 清晰度稳(stable) + 梯度差异稳健离群 的帧（局部线条跳候选）。
    g_seq, g_idx, g_ok = [], [], []
    for i in range(1, n):
        a, b = frames[i - 1], frames[i]
        ha, hb = high_freq_energy(a), high_freq_energy(b)
        stable = abs(ha - hb) <= 0.15 * max(ha, hb, 1e-9)
        gg = grad_diff(a, b)
        g_seq.append(gg); g_idx.append(i); g_ok.append(stable)
    stable_g = [x for x, ok in zip(g_seq, g_ok) if ok]
    if len(stable_g) >= 3:
        arr = np.array(stable_g); med = np.median(arr)
        mad = np.median(np.abs(arr - med)) * 1.4826 + 1e-9
        thr = max(BOIL_Z * mad, 0.15)
        for i, (gg, ok) in enumerate(zip(g_seq, g_ok)):
            if ok and gg > thr:
                res['M1_boil']['flags'].append((g_idx[i], round(gg, 3)))
    else:
        res['M1_boil']['note'] = '清晰度稳定段不足，boil 跳过'
    for i in range(1, n):
        s = ssim_neighbor(frames[i - 1], frames[i])
        if s < JUMP_THR:
            res['M2_jump']['flags'].append((i, round(s, 3)))
    cm = np.array([color_moments(f) for f in frames])
    for i in range(1, n):
        d = float(np.linalg.norm(cm[i] - cm[i - 1]))
        if d > STYLE_DRIFT:
            res['M2_style']['flags'].append((i, round(d, 4)))
    mv = np.array([motion_magnitude(frames[i - 1], frames[i]) for i in range(1, n)])
    mmu, msd = mv.mean(), mv.std() + 1e-9
    for i, v in enumerate(mv):
        if abs(v - mmu) > BOIL_Z * msd and v > mmu:
            res['M3_motion']['flags'].append((i + 1, round(v, 2)))
    if mp_ctx:
        hand_det, face_det, mp = mp_ctx
        hand_collapse(res['M1_hand']['flags'], frames, hand_det, mp)
        face_drift(res['M2_identity']['flags'], frames, face_det, mp)
    if not res['M1_hand']['flags']:
        res['M1_hand']['note'] = ('✓ 未见' if mp_ctx else
            'NEED_MODEL: 未启用 --mediapipe 或 hand_landmarker.task 缺失')
    if not res['M2_identity']['flags']:
        res['M2_identity']['note'] = ('✓ 未见' if mp_ctx else
            'NEED_MODEL: 未启用 --mediapipe 或 face_landmarker.task 缺失')
    return res


# ---------- 全帧模式（销账用，逐帧扫描） ----------
def analyze_full(path, with_motion=False, mp_ctx=None):
    """逐帧扫描全片，报告真实帧号 + 连续区间。返回 (res, meta)。"""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return None, {'readable': False}
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    res = {k: {'flags': [], 'note': ''} for k in SLOT}
    hf_seq, mv_seq, ssim_seq = [], [], []
    edge_scores, edge_idx, edge_sn, edge_stable = [], [], [], []
    cm_prev = None
    prev = None
    prev_hf = 0.0
    mp_hand, mp_face, mp_mp = mp_ctx if mp_ctx else (None, None, None)
    mp_prev_hands = None
    mp_prev_face = None
    i = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        hf = high_freq_energy(fr)
        hf_seq.append(hf)
        if prev is not None:
            s = ssim_neighbor(prev, fr)
            ssim_seq.append(s)
            if s < JUMP_THR:
                res['M2_jump']['flags'].append(i)
            d = float(np.linalg.norm(color_moments(fr) - cm_prev)) if cm_prev is not None else 0.0
            if d > STYLE_DRIFT:
                res['M2_style']['flags'].append(i)
            # boil v4：清晰度稳 + 无大平移 + 梯度差异稳健离群 → 局部线条抖
            sn, xr, xa, xs = edge_pos_inconsistency(prev, fr, 4)
            stable = abs(prev_hf - hf) <= 0.15 * max(prev_hf, hf, 1e-9)
            gg = grad_diff(prev, fr)
            edge_scores.append(gg)
            edge_idx.append(i)
            edge_sn.append(sn)
            edge_stable.append(stable)
            if with_motion:
                mv = motion_magnitude(prev, fr)
                mv_seq.append(mv)
        # 重模型补验（mediapipe）：每帧跑，不存全帧以省内存
        if mp_hand is not None:
            try:
                hres = mp_hand.detect(_mp_image(mp_mp, fr))
                hands = hres.hand_landmarks or []
            except Exception:
                hands = []
            hands = [h for h in hands if _bbox_w(h) >= MIN_HAND_W]
            nh = len(hands)
            if any(_count_extended_fingers(h) > 5 for h in hands):
                res['M1_hand']['flags'].append(i)
            elif mp_prev_hands is not None and mp_prev_hands > 0 and nh == 0:
                res['M1_hand']['flags'].append(i)  # 单帧手部丢失
            mp_prev_hands = nh
        if mp_face is not None:
            try:
                fres = mp_face.detect(_mp_image(mp_mp, fr))
                faces = fres.face_landmarks or []
            except Exception:
                faces = []
            dom = _dominant_face(faces)  # 仅跟踪主脸，过滤背景小脸抖动误报
            if dom is not None:
                s = _face_sig(dom)
                if mp_prev_face is not None:
                    dpos = ((s[0] - mp_prev_face[0]) ** 2 + (s[1] - mp_prev_face[1]) ** 2) ** 0.5
                    dsz = abs(s[2] - mp_prev_face[2]) + abs(s[3] - mp_prev_face[3])
                    dratio = abs(s[4] - mp_prev_face[4]) + abs(s[5] - mp_prev_face[5])
                    is_cut = bool(ssim_seq) and ssim_seq[-1] < JUMP_THR
                    if (dpos > 0.08 or dsz > 0.12 or dratio > 0.05) and not is_cut:
                        res['M2_identity']['flags'].append(i)  # 几何漂移（非切镜）
                mp_prev_face = s
            else:
                if mp_prev_face is not None:
                    res['M2_identity']['flags'].append(i)  # 主脸丢失
                mp_prev_face = None
        cm_prev = color_moments(fr)
        prev_hf = hf
        prev = fr
        i += 1
    cap.release()

    # boil v4：梯度幅值差异判据（根除「把糊当抖」）。
    # boil = 清晰度稳 + 无大平移(sn<2) + 梯度差异稳健离群；blur = 清晰度降 排除；整体平移 = sn>=2 排除。
    stable_pairs = [(fi, sn, gg) for fi, sn, gg, ok in
                    zip(edge_idx, edge_sn, edge_scores, edge_stable) if ok]
    if len(stable_pairs) >= 3:
        sg = np.array([gg for _, _, gg in stable_pairs])
        med = np.median(sg); mad = np.median(np.abs(sg - med)) * 1.4826 + 1e-9
        thr = max(BOIL_Z * mad, 0.15)
        for fi, sn, gg in stable_pairs:
            if sn < 2.0 and gg > thr:
                res['M1_boil']['flags'].append(fi)  # 真实帧号
    else:
        res['M1_boil']['note'] = '清晰度稳定段不足，boil 跳过'
    # M3 motion：光流幅值序列向上突变（稳健 MAD 判定，连续突变不掩盖）
    if with_motion and len(mv_seq) >= 3:
        mv = np.array(mv_seq)
        med = np.median(mv)
        mad = np.median(np.abs(mv - med)) * 1.4826 + 1e-9
        mv_mean = mv.mean()
        thr = max(BOIL_Z * mad, 0.08 * mv_mean)
        for k, v in enumerate(mv):
            if (abs(v - med) > thr) and (v > thr):
                res['M3_motion']['flags'].append(k + 1)

    if not res['M1_hand']['flags']:
        res['M1_hand']['note'] = ('✓ 未见' if mp_hand is not None else
            'NEED_MODEL: 未启用 --mediapipe 或 hand_landmarker.task 缺失')
    if not res['M2_identity']['flags']:
        res['M2_identity']['note'] = ('✓ 未见' if mp_face is not None else
            'NEED_MODEL: 未启用 --mediapipe 或 face_landmarker.task 缺失')
    meta = {'readable': True, 'total': total, 'fps': fps, 'W': W, 'H': H, 'sampled': i}
    return res, meta


# ---------- 输出 ----------
def _report_slot(k, res):
    flags, note = res[k]['flags'], res[k]['note']
    if k in ('M2_identity', 'M1_hand'):
        if flags:
            print('  %-12s ⚠ 候选  帧区间: %s  (n=%d)' % (k, _merge_runs(flags), len(flags)))
        else:
            print('  %-12s [降级] %s' % (k, note))
        return len(flags)
    if flags:
        print('  %-12s ⚠ 候选  帧区间: %s  (n=%d)' % (k, _merge_runs(flags), len(flags)))
    else:
        print('  %-12s ✓ 未见' % k)
    return len(flags)


def _build_mp_ctx(args):
    """按 --mediapipe 建检测器；模型缺失则对应槽位维持降级。"""
    if not getattr(args, 'mediapipe', False):
        return None
    mp = _load_mp()
    if mp is None:
        print('  ⚠ --mediapipe 已启用但 mediapipe 未安装（Python3.13 需 --no-deps 借现有 cv2）；跳过')
        return None
    hand_det = _make_detector(HAND_MODEL, 'hand')
    face_det = _make_detector(FACE_MODEL, 'face')
    if hand_det is None:
        print('  ⚠ hand_landmarker.task 缺失（放至 %s）；M1_hand 维持降级' % MODEL_DIR)
    if face_det is None:
        print('  ⚠ face_landmarker.task 缺失（放至 %s）；M2_identity 维持降级' % MODEL_DIR)
    if hand_det is None and face_det is None:
        return None
    return (hand_det, face_det, mp)


def report(path, res, meta, mode):
    print('=' * 64)
    print('文件 :', os.path.basename(path))
    print('模式 : %s' % mode)
    if not meta.get('readable'):
        print('  ⚠ 无法读取'); print('  RESULT_FLAGS=0  RESULT_NEED_MODEL=2'); return 0
    print('参数 : 总帧 %d / 扫描 %d / fps %.2f / %sx%s' %
          (meta['total'], meta['sampled'], meta['fps'], meta['W'], meta['H']))
    print('-' * 64)
    counts = {k: _report_slot(k, res) for k in SLOT}
    print('-' * 64)
    tf = sum(counts.values())
    idc = counts['M2_identity']; hdc = counts['M1_hand']
    print('RESULT_FLAGS=%d  (M1_boil=%d M2_jump=%d M2_style=%d M3_motion=%d M2_identity=%d M1_hand=%d)'
          % (tf, counts['M1_boil'], counts['M2_jump'], counts['M2_style'], counts['M3_motion'], idc, hdc))
    need = sum(1 for k in ('M2_identity', 'M1_hand') if res[k]['note'].startswith('NEED_MODEL'))
    if need:
        print('RESULT_NEED_MODEL=%d  (M2_identity, M1_hand 需 --mediapipe + .task 模型)' % need)
    return tf


def run_file(path, args):
    mp_ctx = _build_mp_ctx(args)
    if args.full:
        res, meta = analyze_full(path, with_motion=args.motion, mp_ctx=mp_ctx)
        return report(path, res, meta, '全帧(--full)')
    frames, fps, total = sample_frames(path, args.frames)
    if not frames:
        print('=' * 64); print('文件 :', os.path.basename(path))
        print('  ⚠ 无法读取'); print('  RESULT_FLAGS=0  RESULT_NEED_MODEL=2'); return 0
    res = analyze_sample(frames, mp_ctx=mp_ctx)
    print('=' * 64); print('文件 :', os.path.basename(path)); print('模式 : 抽样(%d帧)' % len(frames))
    print('参数 : 抽帧 %d / 总帧 %d / fps %.2f / %sx%s' %
          (len(frames), total, fps, frames[0].shape[1], frames[0].shape[0]))
    print('-' * 64)
    counts = {k: _report_slot(k, res) for k in SLOT}
    print('-' * 64)
    tf = sum(counts.values())
    idc = counts['M2_identity']; hdc = counts['M1_hand']
    print('RESULT_FLAGS=%d  (M1_boil=%d M2_jump=%d M2_style=%d M3_motion=%d M2_identity=%d M1_hand=%d)'
          % (tf, counts['M1_boil'], counts['M2_jump'], counts['M2_style'], counts['M3_motion'], idc, hdc))
    need = sum(1 for k in ('M2_identity', 'M1_hand') if res[k]['note'].startswith('NEED_MODEL'))
    if need:
        print('RESULT_NEED_MODEL=%d  (M2_identity, M1_hand 需 --mediapipe + .task 模型)' % need)
    print('  ⚠ 抽样模式间隔大，M2_jump 可能假阳，销账请用 --full')
    return tf


# ---------- 内置自检 ----------
def _selftest():
    h, w = 64, 64
    # 底色 + 两条竖线（边缘清晰），构造静止段基准
    base = np.full((h, w, 3), 30, dtype=np.uint8)
    base[:, 20:22, :] = 230
    base[:, 44:46, :] = 200
    frames = [base.copy() for _ in range(14)]
    # 注入 boil：帧 4/5 把竖线右移 2px（边缘位置跳）—— 应报
    b1 = base.copy(); b1[:, 18:20, :] = 230; b1[:, 20:22, :] = 30
    b2 = base.copy(); b2[:, 22:24, :] = 230; b2[:, 20:22, :] = 30
    frames[4] = b1; frames[5] = b2
    # 注入 blur：帧 8/9 高斯模糊（边缘位置不变，仅变宽变弱）—— 不应报（根除「把糊当抖」）
    frames[8] = cv2.GaussianBlur(base, (7, 7), 2.5)
    frames[9] = cv2.GaussianBlur(base, (7, 7), 2.5)
    # 注入 jump：帧 11 整帧翻白
    frames[11] = np.full((h, w, 3), 255, dtype=np.uint8)
    res = analyze_sample(frames)
    boil_idxs = [fi for fi, _ in res['M1_boil']['flags']]
    boil_ok = len(boil_idxs) >= 1
    blur_leak = any(i in (8, 9) for i in boil_idxs)  # 模糊帧不应出现在 boil
    jump_ok = len(res['M2_jump']['flags']) >= 1
    print('SELFTEST(抽样) boil=%d jump=%d blur_leak=%s -> %s' % (
        len(boil_idxs), len(res['M2_jump']['flags']), blur_leak,
        'PASS' if (boil_ok and jump_ok and not blur_leak) else 'FAIL'))
    import tempfile, os as _os
    fd, tmp = tempfile.mkstemp(suffix='.mp4'); _os.close(fd)
    vw = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*'mp4v'), 24, (w, h))
    for f in frames:
        vw.write(f)
    vw.release()
    res2, meta2 = analyze_full(tmp)
    _os.remove(tmp)
    boil_frames = set(res2['M1_boil']['flags']) if res2 else set()
    blur_leak2 = (8 in boil_frames) or (9 in boil_frames)
    jump_ok2 = res2 and (11 in set(res2['M2_jump']['flags']))
    print('SELFTEST(全帧) boil=%d jump=%d blur_leak=%s -> %s' % (
        len(boil_frames), len(res2['M2_jump']['flags']) if res2 else -1, blur_leak2,
        'PASS' if (res2 and boil_frames and jump_ok2 and not blur_leak2) else 'FAIL'))
    return 0 if (boil_ok and jump_ok and not blur_leak and res2 and boil_frames and jump_ok2 and not blur_leak2) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('paths', nargs='*', help='mp4 文件或目录')
    ap.add_argument('--frames', type=int, default=N_FRAMES, help='抽样模式抽帧数')
    ap.add_argument('--full', action='store_true', help='全帧逐帧扫描（销账用）')
    ap.add_argument('--motion', action='store_true', help='全帧模式额外跑光流（慢）')
    ap.add_argument('--mediapipe', action='store_true',
                   help='启用 mediapipe 补验 identity/hand（需 hand_landmarker.task / face_landmarker.task）')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args()
    if args.selftest:
        return _selftest()
    if not args.paths:
        print('用法: 崩坏谱逐帧探针.py <file.mp4|dir> [--full] [--motion] [--mediapipe] [--frames 20] [--selftest]')
        return 0
    for p in args.paths:
        if os.path.isdir(p):
            for f in sorted(os.listdir(p)):
                if f.lower().endswith('.mp4'):
                    run_file(os.path.join(p, f), args)
        else:
            run_file(p, args)
    return 0


if __name__ == '__main__':
    sys.exit(main())
