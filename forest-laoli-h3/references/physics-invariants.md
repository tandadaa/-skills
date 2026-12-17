# 物理不变量 · 液体 / 织物 / 风 / 亚像素

> **用途**：写投喂稿之前，把"看起来像"换成"必须怎么动"。物理学不是修辞，是约束——每条都能直接写成镜行里的一句硬条件。
> **与现有铁律的接口**：本文是 H22「道具物理接地」的上一层（接地管"支撑面"，本文管"材质怎么动"）；亚像素一节是 `why-it-looks-dead.md`「小于画面 5% 的物件」的算术版。
> **反面教材**：水像胶水、铁丝凭空消失、中间动作被吞——不是模型不会，是写的物理条件自相矛盾。

---

## 一、液体：先判"哪一流态"，再写形容词

| 流态 | 物理条件 | 画面特征 | 适用 |
|---|---|---|---|
| **滴落 drip** | 表面张力主导，出流尺寸 < 毛细长度 ≈ 2.7 mm（水） | 液滴在最低点胀大→脱离→下落，珠与珠之间是空气 | 湿布沥水、屋檐滴水、血从下巴滴 |
| **细流 stream** | 出流尺寸 > 毛细长度，但落差小 | 水柱下落中**变细**，几厘米内断裂成珠 | 拧毛巾、水龙头小开 |
| **液膜 film** | 含表面活性剂（皂/蛋白/高分子）或高黏度 | 连续薄片、有拉丝、不断裂 | 只在明确要胶/浆/蛋清/皂膜时用 |

**判据一句话**：**水不断成珠 ＝ 不是水。**

必须写进镜行的液体不变量（任选 2–3 条，不要全塞）：

1. 变细：`the stream narrows as it falls, thinning to half its width before it breaks`
2. 断裂：`the column necks and breaks into separate drops within a hand's width of the hem`
3. 珠间有空气：`single drops, each with clear air between it and the next`
4. 落点三件套：`each drop dimples the surface, throws up a small crown that collapses, and leaves a ring spreading outward`
5. 清透：`colourless water`——**皂垢/泡沫/奶白只放盆沿或液面边缘，绝不放进液流**（表面活性剂会稳定液膜，一写就成膜）

禁用：与主体同名的动词（床单场景写 `sheets off` 会撞词 → 改 `runs off in threads` / `breaks into drops`）；单写 `smooth / silky / flowing`；`thick / creamy / milky`；只写 `splashing` 而无溅冠涟漪。

---

## 二、湿织物：质量、含水率、滑移

| 量 | 参考值 | 画面含义 |
|---|---|---|
| 双人床单干重 | 0.8–1.2 kg | — |
| 棉吸水率 | 自重 1.5–2.5 倍 | 湿床单 2–3 kg |
| 沥水时间 | 分钟级，非秒级 | **水是持续滴，不是一次倒完** |
| 湿棉对钢摩擦系数 μ | 0.2–0.3 | 沿铁丝的重力分量极易超过摩擦 → **自己往下滑** |

必须写进镜行的织物不变量：

1. 重量可见：`she lifts with her legs, her back arching`（不是手臂硬提）
2. 持续沥水：`water keeps coming off the hem in slow separate drops while she works`
3. **滑移**（最易漏、极有效）：`the wet cloth slides along the wire under its own weight, and she catches it before the hem reaches the ground`——一举解决"布凭空挂住"，并让衣夹从装饰变成**受力件**
4. 衣夹处变形：`the fabric bunches and pulls into a point at the peg`
5. 悬链线：`the wire sags under the wet weight`（挂上前后各提一次，才有"载荷"）

---

## 三、风：给数量级，不给形容词

- 动压 `q = ½ρv²`：v = 6 m/s → q ≈ 22 Pa；1.8 m² 布面 → 约 40 N（≈4 kg 力）。
- 合法写法：`a gust pushes the sheet into a full belly, snaps it taut, then lets it fall slack`
- **不要**只写 `the wind blows` / `windy`：无载荷描述＝无运动。
- 风要写**三段**：推鼓 → 绷紧（角上受力，夹子绷住）→ 松垮。

---

## 四、光学：先算它占几个像素，再决定拍不拍

角分辨率估算：`像素数 ≈ (物体尺寸 / 距离) × (画面宽像素 / 水平视场角弧度)`

| 物体 | 尺寸 | 距离 | 928 px 宽 / HFOV≈50° | 结论 |
|---|---|---|---|---|
| 铁丝 | 2 mm | 3 m | ≈0.7 px | **亚像素 → 画不出来** |
| 铁丝 | 2 mm | 1 m | ≈2.1 px | 勉强可读 |
| 铁丝 | 6 mm | 3 m | ≈2.1 px | 可读 |
| 木衣夹 | 30 mm | 1 m | ≈32 px | 清晰 |

**可读性三条件（缺一即消失）**：
1. **≥2 px**：加粗、拉近，或二者其一
2. **对比**：别对着亮天空——放到深色墙面前；细线对着天必然融掉
3. **高光或投影**：金属丝需要一个镜面高光点，或一条落在墙上的影子，否则没有形状

> 细线的定律：**不是"写没写"，是"能不能被看见"。写十遍 `rusted wire`，只要它只有 0.7 px，就等于没写。**

**短剧常踩的三样**：雨丝（要写密度与风向，不要写 `rain`）、发丝（特写里才写，中景写＝糊）、簪/针/线（要么特写加粗，要么只写它的影子）。

---

## 五、写稿前的物理五问（30 秒可过）

1. 这液体是**滴 / 流 / 膜**哪一种？我写的特征符合它的物理条件吗？
2. 它**断裂**了吗？珠与珠之间有没有空气？
3. 落点有没有**溅冠 + 涟漪**？颜色是不是清透？
4. 有重量的东西**载荷**表现出来了吗（背弓、铁丝下垂、布料在夹子处变形）？会不会**滑移**？
5. 细小的东西**占几个像素**？对着什么背景？有没有高光或影子？

**答不上第 1、2、5 条，就别开生成。**
