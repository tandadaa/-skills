#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_tests.py —— h3_lint.py 的基线测试（36 个用例 · 零放水严格对齐）

每次改完 h3_lint.py 或相关规则后跑一遍：
    python scripts/tests/run_tests.py

退出码：全部与期望一致 = 0；任一不符 = 1。
"""

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LINT = HERE.parent / "h3_lint.py"

# (文件名, 时长, 期望 FAIL 数, 期望 WARN 数, 用途说明, 画幅声明)
#
# H37（首帧槽位）上线后的基线口径：
#   · case01 / case18 已迁到新图槽口径（Picture 1 = 段首帧，人物从 Picture 2 起），H37 判 PASS；
#   · 其余含参考图的用例保留旧口径（Picture 1 = 人物），各 +1 条 H37 WARN——
#     这是**预期的迁移提示**，不是放水：它们确实还是旧口径，改成新口径才算真修好。
#   · case30 覆盖 H37 的 FAIL 分支：旧口径 + summary 声明 keyframe completion。
CASES = [
    ("case01_ref2va_ok.md", 12, 0, 5, "六段式合规稿（新图槽口径 Picture 1=首帧）· H20 密度 + H24 维持句 + H27 定格 + H35 氛围层", "9:16"),
    ("case02_t2va_ok.md", 8, 0, 5, "三字段合规稿（格式）· H20 密度 + H24 维持句 + H27 定格 + H35 氛围层", "9:16"),
    ("case03_style_line_ok.md", 8, 0, 4, "开场风格句放行（depth of field / film grain）· H24/H27 + H35 提示", "9:16"),
    ("case04_style_line_bad.md", 8, 1, 3, "风格句掺否定根 no grain + 元描述根 composition + H35", "9:16"),
    ("case05_general_bad.md", 20, 11, 9, "综合违规稿 · 中文正文/栏名/@/超时长/台词入声 + H35", None),
    ("case06_camera_bad.md", 12, 2, 11, "运镜违规稿 · 升格/Hit-Stop/滑动变焦/特写横移/位移+变焦 + H35", "9:16"),
    ("case07_dialogue_density_ok.md", 12, 0, 5, "台词密度正例 · 4镜4句/填充83%/20句每分钟（长镜与缺维持句按新规提示）+ H37 旧图槽口径提示", "9:16"),
    ("case08_prop_floating_bad.md", 4, 0, 5, "道具悬浮反例 · 锅只写 at its center 未写支撑 → H22 + H24 + H27 + H35 + H37", "9:16"),
    ("case09_prop_grounded_ok.md", 4, 0, 1, "道具接地正例 · stove standing on the table + 氛围层三件齐 + H37 旧图槽口径提示", "9:16"),
    ("case10_spatial_anchor_ok.md", 8, 0, 1, "空间锚点正例 · 座位固定 + 维持句 + 一镜一主角动作 + H37 旧图槽口径提示", "9:16"),
    ("case11_spatial_anchor_bad.md", 8, 1, 5, "空间锚点反例 · 109 词镜 + 八连动作 + 无维持句 → H23 FAIL / H20+H24+H27+H35+H37", "9:16"),
    ("case12_same_sex_voice_bad.md", 8, 0, 5, "同性别多说话人反例 · 两女声雷同 H26 + 密度 H20 + 同镜重复标签 H30 + H35 + H37", "9:16"),
    ("case13_spatial_bloat_bad.md", 15, 0, 3, "空间尺度膨胀反例 · wall of + photograph wall → H28 + H35 + H37", "9:16"),
    ("case14_negation_in_dialogue.md", 15, 0, 5, "实测场01原稿反例 · H29穿门融化 + H30旁观复制 + H32抢鞋柜分身 + H35 + H37", "9:16"),
    ("case15_repeat_speaker_no_voice.md", 15, 0, 3, "实测场02原稿反例 · H31a 画外敲门写进正文致男主自己敲门 + H35 + H37", "9:16"),
    ("case16_two_men_opposite_voices.md", 15, 0, 3, "实测场04原稿反例 · H31b 开门段死锁闭合门致分裂双扇门 + H35 + H37", "9:16"),
    ("case17_freeze_and_premature_door_bad.md", 15, 0, 3, "实测场03原稿反例 · H33 全蹲+窄缝穿物冻帧死锁 + H35 + H37", "9:16"),
    ("case18_multiseg_repaired_ok.md", 15, 0, 0, "多段合稿标杆（4 场全修复）（新图槽口径）· 多段切分 + H1~H37 全绿零告警（含氛围层六件套）", "9:16"),
    ("case19_aspect_16x9_ok.md", 8, 0, 5, "16:9 横屏正例 · H14 判为「横屏档·实测可用」不报错（v2.0 去 9:16 死锁）", None),
    ("case20_aspect_mixed_bad.md", 8, 1, 5, "画幅混用反例 · 同稿出现 9:16 与 16:9 → H14 FAIL（段缝必崩）", None),
    ("case21_aspect_auto_bad.md", 8, 1, 5, "画幅 auto 反例 · aspect_ratio 写 auto → H14 FAIL（禁把画幅决定权交给模型）", None),
    ("case22_ref2va_payload_ok.json", 12, 0, 6, "载荷 JSON 正例 · images 4 张对齐 Picture 1-4 → H36 未越界（读 images 数组）+ H37", "9:16"),
    ("case23_payload_overflow_bad.json", 12, 1, 6, "省图反例 · 正文引用 Picture 4 但只给 2 张 → H36 越界 FAIL（槽位前移/卡死）+ H37", "9:16"),
    ("case24_stripped_single_seg_ok.md", 12, 0, 6, "剥壳单段稿 · 字段名纯文本独占一行不得被误切两段（与 case01 同源，仍为旧口径）+ H37", "9:16"),
    ("case25_bom_ok.md", 12, 0, 6, "UTF-8 BOM 稿（记事本/Excel 导出默认）· BOM 不得粘在首字段名上导致假 FAIL + H37", "9:16"),
    ("case26_fullwidth_mixed_bad.md", 12, 1, 7, "全角冒号混用反例 · 9：16 与 16:9 并存 → H14 FAIL（v2.0.2 前此写法会被静默漏检）+ H37", None),
    ("case27_aspect_x_form_ok.md", 12, 0, 7, "16x9 写法正例 · 归一化为 16:9 通过，另给「写法不规范」WARN + H37", None),
    ("case28_manifest_ok.json", None, 0, 6, "清单数组格式（delivery.md §四）· 自动读同目录 .txt + 取 aspect + 查 H36 + H37", None),
    ("case29_manifest_shorted_bad.json", None, 1, 6, "清单省图反例 · 清单 images 只给 3 张但正文到 Picture 4 → H36 FAIL + H37", None),
    ("case30_legacy_slot_keyframe_bad.md", 12, 1, 5, "旧图槽口径反例 · Picture 1 给了人物 + summary 声明 keyframe completion → H37 FAIL（声明与图槽自相矛盾）", "9:16"),
    ("case31_director_level_ok.md", 12, 0, 0, "导演级范例 · 机位物理高度（贴地/齐胸/齐颌）+ 镜级光位翻转（正打逆光↔反打顺光）+ 前景遮挡 + 动作物理链 + 相邻镜换位，对照 references/director-command.md", "9:16"),
    ("case32_blocking_level_ok.md", 12, 0, 0, "调度级范例 · 站坐高度差写权力、影子爬梯两级、视线落点写到物件、三镜各司一职、末镜落在物件的意义，对照 references/director-blocking.md", "9:16"),
    ("case33_cutting_level_ok.md", 7, 0, 0, "剪辑级范例 · 三刀各有职能（动作切在伸手途中 / 信息切在刀落台面 / 台词切在说完后留表情）、插入镜压到 1.0s、末镜不给完成态（手伸向刀停在半路），对照 references/director-cutting.md", "9:16"),
    ("case34_t2va_silent_ok.md", 8, 0, 3, "T2VA 静场豁免 · 字段前写 [silent ensemble] 后 H20 不设台词下限（1 句/8s 不再报填充不足），仍保留 H24/H27/H35 三条提示", "9:16"),
    ("case35_h43_physical_bad.md", 7, 0, 1, "H43 物理一致性反例 · 无因声音(the sound of a chime) + 同时动作(simultaneously) + 凭空道具(cigarette lighter) + 定义外新衣(scarf) → 聚合成 1 条 H43 WARN（截前 3 条）", "9:16"),
    ("case36_h43_physical_ok.md", 7, 0, 0, "H43 物理一致性正例 · 对照 case33：声有源(with a dull knock of steel on wood) / 无同时堆叠 / 道具在定义 / 服装在定义 → H43 PASS", "9:16"),
]

COUNT_RE = re.compile(r"FAIL\s+(\d+)\s*｜\s*WARN\s+(\d+)")


def run(case_path: Path, duration, aspect=None):
    cmd = [sys.executable, str(LINT), str(case_path)]
    if duration is not None:          # 载荷自带 target.duration_seconds 时不必传
        cmd += ["--duration", str(duration)]
    if aspect:
        cmd += ["--aspect", aspect]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = proc.stdout + proc.stderr
    m = COUNT_RE.search(out)
    if not m:
        return -1, -1, out
    return int(m.group(1)), int(m.group(2)), out


def main():
    bad = 0
    print(f"{'用例':38}{'期望':>10}{'实际':>10}  结果")
    print("-" * 78)
    for name, duration, exp_f, exp_w, note, aspect in CASES:
        path = HERE / name
        if not path.exists():
            print(f"{name:38}  [缺文件]")
            bad += 1
            continue
        got_f, got_w, raw = run(path, duration, aspect)
        ok = (got_f == exp_f and got_w == exp_w)
        mark = "✓" if ok else "✗"
        print(f"{name:38}{f'{exp_f}/{exp_w}':>10}{f'{got_f}/{got_w}':>10}  {mark} {note}")
        if not ok:
            bad += 1
            for line in raw.splitlines():
                if line.startswith("[FAIL]") or line.startswith("[WARN]"):
                    print("    ", line)
    print("-" * 78)
    if bad:
        print(f"失败：{bad} 个用例与基线不符。")
        return 1
    print(f"全部 {len(CASES)} 个用例 100% 严丝合缝通过（零放水）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
