# 分镜表转 H3：七列 → 六段式镜行

> **用途**：拿到别人的分镜表 / 拉片表 / 七列表，转成 H3 能拍的镜行。
> **一句话**：七列里只有三列能进正文；“分析”是作者侧，“AI 提示词”只做资产图。
> **来源**：2026-12-12 拉片样本（镜号 / 画面 / 景别 / 运镜 / 分析 / 声音 / ai提示词）。原表不是 H3 投喂稿。

---

## 一、七列映射

| 表列 | 进哪 | 怎么写 | 不要做什么 |
|---|---|---|---|
| **镜号** | `[Shot N] At ...` | 首镜无时间戳；后续严格递增、< 段时长 | 不要把表头“镜号”抄进正文 |
| **画面** | 正文动作链 | 可见状态 + 一个主动作 + 维持句 | 不要写“氛围 / 情绪 / 故事” |
| **景别** | 镜行头 | 景别 + 机位物理高度 | 不要只写“中景”不写高度 |
| **运镜** | 镜行头 | 推拉给距离 + 时长 + 轨道；固定写 `the camera holds still` | 不要写“快速摇移”却没有幅度 |
| **分析** | 作者侧 | 只做改写依据，不进稿 | 不要写“怀旧 / 温馨 / 历史厚重” |
| **声音** | 三层 | 点事件进时间轴；持续进 `overall_soundscape`；配乐进 `non_diegetic_music` | 不要把点声写进 `overall_soundscape` |
| **AI 提示词** | 资产图 | 只做生图关键词 | 不要粘进 H3 正文 |

**删列测试**：删掉“分析”和“AI 提示词”，H3 稿仍能拍＝转成功；不能＝还在靠形容词和关键词。

---

## 二、表里通常缺的六样

1. **机位高度**：地面 / 膝 / 腰 / 胸 / 眼 / 头顶。
2. **光位与光比**：光从哪来、亮部到哪、暗部黑到哪。
3. **前景遮挡**：门框 / 窗框 / 桌角 / 肩 / 后脑勺。
4. **动作链**：起点 → 终点；不要只写结果。
5. **时间轴**：`At` / 段长 / 动作占几秒。
6. **维持句与门窗状态**：每镜末尾锁住什么不变。

缺哪样补哪样；补完再写。表里没写“机位高度”，H3 一律给齐胸平视——这就是“表看着对、片子像 PPT”的根。

---

## 三、抽象术语 → 物理动作

| 术语 | 不要写 | 写成 |
|---|---|---|
| **越轴** | 越轴 / 轴线 / 轴线锁定 | 镜头从她这侧滑到他这侧；她的肩占左前景；他的帽子落到右三分之一 |
| **权力翻转** | 权力翻转 / 压迫感 | 他拄拐站起；她的脚跟后退半步；肩撞到门框 |
| **留白** | 留白 / 不给正面 | 她拇指压住空白卡片边缘；眼睛从上边移到下边；卡片始终背对镜头；下颌收紧 |
| **盲人 POV** | 盲人视角 / 他看着她 | 圆墨镜特写；街景在左镜片滑过；拐杖尖点地两下；头朝门、耳转向声源 |
| **空间压迫** | 压迫感 / 被困 | 门框占左三分之一；她的肩挡掉他半张脸；他背后是墙 |
| **群像** | 五个人 / 一群人 | 门框拆 2+2+1；每镜最多两张脸；第 5 人用画外声 / 半身 / 镜中影 |
| **情绪** | 紧张 / 委屈 / 愤怒 | 眉 / 眼 / 口 / 颌四区肌肉 + 呼吸 / 手 / 重心 |

---

## 四、两个改写例

### 例 1：旧自行车（地点诗）

**表**：

`7｜中景｜固定｜一辆停在阴影中的老式自行车，阳光落在车轮和墙面上｜怀旧氛围，静止画面｜环境低噪，柔和弦乐｜老式自行车，阴影与阳光，砖墙纹理，怀旧氛围，静止画面`

**H3**：

```text
[Shot 3] At 00:06.000, A medium shot at knee height, the camera holds still; an old bicycle leans against the brick wall in the left third, its front wheel inside one hard bar of sunlight, the rest of the frame in shadow; the front wheel ticks once as it settles; the bicycle and the brick wall stay unchanged.
```

**声音**：

```text
overall_soundscape: A distant street hum; a low string note under it; the alley holding a dry echo.
```

**丢掉**：`怀旧氛围` / `静止画面` / `AI 提示词`。  
**补上**：机位高度 / 左三分之一 / 一道硬光 / 一个微小动作 / 维持句 / 声音底层。

### 例 2：老人站起（权力翻转）

**表**：

`88.30-90.06 被突然站起来的老人逼回来｜90.06-91.70 用越轴强化冲突感｜91.70-93.44 王姐的主观墨镜到盲人`

**H3**：

```text
[Shot 4] At 00:04.000, A medium shot from the shop owner's side of the doorway; the blind man plants his cane and rises from the chair; the shop owner's heel rocks back half a step, her shoulder touching the doorframe; the camera slides 40 cm to the right over one second on a rail, her shoulder now filling the left foreground, his hat in the right third; the doorway stays between them.
```

**声音**：

```text
overall_soundscape: The street hum dropping; the shop holding a low empty tone.
```

**注**：这一镜同时有“站起 + 退半步 + 镜头侧移”，容易超动作预算和 70 词。**安全拆法**：镜 4 只拍“他拄拐站起”，镜 5 只拍“她退半步 + 肩撞门框”；镜头侧移放在两镜之间的切点，靠肩位变化实现，不硬写在一个镜行里。

---

## 五、转换自检

1. 表里的“分析”删掉，H3 还能拍吗？
2. “AI 提示词”删掉，H3 还能拍吗？
3. 每镜有机位物理高度吗？
4. 每镜有动作链（起点 → 终点）吗？
5. 点声 / 持续声 / 配乐分开了吗？
6. 抽象词都换成物理动作了吗？
7. 同框超过两人了吗？超了就用门框 / 窗框拆。
