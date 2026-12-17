# ComfyUI 运行核对 · 精要（h3-skills-bundle 收编）

> **来源**：h3-skills-bundle `comfyui-local.md` 精要化，2026-11-10 收编。
> **为什么精要化不原样收**：原文件按它作者机器写（v0.35.2、C 盘路径、推荐 19.5GB pruned_int8 权重）。
> 本机唯一运维权威是 `comfyui-run/references/model_matrix.md`（实测 5060 Ti 16GB：19.5GB 档**溢出**，
> 默认档 = mixed int4/int8 14.06GB，保底 = int4 10.56GB；模型真身在 `D:\模型\MiniMaxH3\`，
> ComfyUI 本体在 `B:\ComfyUI\ComfyUI_portable_TE_v260619`）。两处冲突一律以 model_matrix 为准。
> 本页只收 model_matrix 没有的**运行期真空项**。

## 一、帧数网格 `17k+5`（原库无此条，纯增量）

- 帧数必须落在 **`17k+5`**：73 / 124 / 192 / 277…
- **非法值被静默向上吸附**：填 61 帧会拿到 73 帧，**不报错**，但毁掉口型对齐与时长规划
- 124 帧 ≈ 5 秒 @24fps；每次排片先算好落点，别让吸附替你做决定

## 二、双 VAE 缺一不可

- 视频 VAE + **音频 VAE** 都必须接：漏音频 VAE → 出**无声视频且不报错**
- 验片时「文件大小 + 时长」双检（同 seed 缓存假出片的通用对策，见 `../翻车实证库.md`）

## 三、图槽标签按连接顺序编号

- ComfyUI 节点标签按**连接顺序**编号（`<Picture 1>`…，本机槽位契约以 `minimax` 格式权威 + `ref2va_slot_check.py` 为准）
- **中途删参考必须重排后面所有标签**，否则静默指向错的人——画面「换人」先查这里，别先怀疑模型
- 模板示例提示词提到的标签若没接对应输入：要么补 Load 节点，要么删标签

## 四、Turbo 加速（存在性备查）

- 官方有 turbo LoRA（FL2VA 8 步 / Ref2VA 4 步），社区实测 20 步 69s → 4 步 21s 且相似度保持
- **先用默认步数跑通再加 turbo**；是否引入由 `comfyui-run` 实测后定，本页只备查

## 五、其余运维口径的归属（防双权威）

| 话题 | 唯一权威 |
|---|---|
| 权重选型 / 显存档位 / VAE 档位 | `comfyui-run/references/model_matrix.md` |
| 出片后验片 | `comfyui-run/scripts/verify_render.py` |
| H3 格式 / 标签语法 | `minimax`（C1–C4） |
| 槽位资产契约 | `minimax/scripts/asset_manifest_check.py`（K1–K10） |
| 本机翻车实证 | `../翻车实证库.md` |
