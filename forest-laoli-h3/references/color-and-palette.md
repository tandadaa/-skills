# 色彩：分段生成里最先漂的那一层

> 分段生成的头号杀手不是脸漂，是**色漂**。
> 观众说不出哪里不对，就是"不像同一条片子"——因为第 1 段偏黄、第 3 段偏蓝。

---

## 一、先有色彩剧本，再有一句提示词

Pixar 每部片开拍前先做 **color script（色彩剧本）**：把整片的情绪弧画成一排色块，不画动作、不画构图，只画"这一段是什么颜色"。

`Up` 前十二分钟：暖黄粉橙 → 慢慢变冷 → 妻子死后几乎**去色** → 灰蓝。
`Cars 3`：明亮 → 变暗 → 撞车 → 冬日灰。

我们做短剧不用画，但**开拍前必须能答出三行**：

1. 开场是什么调？（暖/冷、饱和/去色）
2. 中段怎么变？
3. 爆点是什么调？

答不出来 = 全片会漂。

### 最强的色彩手段：禁掉一个颜色，直到那一刻

`Wall-E` 全片前 30 分钟**不允许出现绿色**。所以那株植物出现时，观众是真的"看见"了它。

我们可以用的版本：**一部片子里只允许一个暖色物件**（一盏台灯、一件红毛衣、一个手机屏），其余全冷。它入画 = 有事要发生。

**禁色的力量远大于加色。**

---

## 二、70 / 20 / 10：一个主色，一个辅色，一个点缀

> 主色占画面约 **70%**，辅色 **20%**，点缀 **10%**。
> **三个以上等强度的色相 = 噪音。**

这条可以直接写进每一段的段首。例：

```
cool grey concrete and steel at 70%, a dull sodium amber at 20%, one warm skin highlight at 10%
```

### 二·补、70/20/10 与 60-30-10 的裁决（2026-12-13）

两套不是互相打架，是**作用域不同**。以前没写清，才会在同一段里同时出现两组百分比。

| 公式 | 管什么 | 面积指什么 | 用在哪 |
|---|---|---|---|
| **70/20/10** | **画面总面积 / 光色** | 整个画框的像素面积 | 环境、主光、暗部、肤色高光、关键道具入画 |
| **60-30-10** | **美术三色** | 服装 / 家具 / 道具这三类元素的内部面积 | 角色服装、家具陈设、道具组合 |

**三条硬规矩**：

1. **先声明作用域**：写 `画面配比 70/20/10` 或 `美术配比 60-30-10`，不许只丢一组数字。
2. **同一段只写一套**：同一段里同时写 70/20/10 和 60-30-10，H3 会收到互相竞争的面积指令；观众也会觉得“颜色打架”。
3. **百分比是作者侧**：H3 正文写**颜色锚点 + 面积词**（`most of the frame` / `a single` / `one`），不写 `70%`。数字留在策划卡里，不进出图稿。

**判据**：遮住百分比，只看颜色锚点和面积词，能不能排出“主 / 辅 / 点缀”？能＝配比已经进画面；不能＝数字只是装饰。

---

## 三、对比先于色彩

一句最有用的话：

> **平的画面，加多少颜色都只是"穿着戏服的平画面"。**

诊断法：**在脑子里把饱和度关掉**。

- 画面还有层次 → 色彩才有地方站
- 一片糊 → 你在用颜色掩盖明暗问题，先修光

所以顺序永远是：**黑位 → 高光 → 色相**，不能倒过来。

---

## 四、不要写 `cinematic`：写环境锚点（Hailuo 官方）

官方专门写过一篇讲这个，说得很直接：

> AI 不是在想"氛围"，它在**平衡像素值**。过度提示 `orange and teal`，它会过补偿——出来是"油炸"的。

这叫 **subtractive prompting（减法提示）**：不写色彩词，写**产生那个色彩的环境**。

| 想要 | 不要写 | 写 |
|---|---|---|
| 冷 | `cool tones` | `dusk light through frosted glass` / `a cool fluorescent tube overhead` / `pre-dawn haze` |
| 暖 | `warm tones` | `a warm tungsten desk lamp` / `late sun through a window` / `candlelight on the table` |
| 高饱和 | `vivid, saturated` | `a red neon sign` / `a painted market wall` |

**环境有物理原因，模型才会算出正确的衰减、反射和高光滚降。** 写色彩词，它只会把像素推过去。

**记住这条连带伤害**：`cinematic` 这个词在模型里就绑着 teal & orange。

---

## 五、Teal & Orange 已经在贬值

2010-2020 的特效大片默认。现在用强分割——

> 观众第一反应是"这是滤镜"，不是"这是打光"。

我们的口径：**要做冷暖分离，饱和度只给 5-12%**，只把高光推到暖、阴影推到冷，**中间调保持中性**。

超过这个量，肤色先死（橙脸、橘皮），然后整条片子变成"某年某款预设"。

---

## 六、国漫 3D 半写实的色板（本项目锁定）

这个风格的色彩特征，跟"电影感"不是一回事：

| 部位 | 规则 |
|---|---|
| **高光** | 偏冷（天空/环境的反射） |
| **暗部** | 偏暖（环境反弹，不是死黑） |
| **整体饱和** | 中等偏低（高饱和 = 手游/网大质感） |
| **肤色** | 偏暖但**不黄**，暗部**不脏**（不是灰褐） |
| **对比** | 暗部要真的暗下去，但留住一丝色温 |

**可直接抄的段首色板句**：

```
A matte 3D animation look: highlights leaning cool, shadows holding a faint bounce rather than neutral grey, mid saturation, skin warm at a natural amber, the dark side of every face still carrying colour.
```

这句是**全片固定句**，每段一字不改地复述。

**唯一允许的例外**：如果这场的**唯一光源是冷的**（纯荧光、月光、雪地），把 `a faint bounce` 换成 `a cold bounce`——但**只有这一种情况**允许改，且必须在段首说明光源。默认的暗部反弹是暖的，因为现实里墙、木头、皮肤都会把暖光弹回去。

---

## 七、一致性的唯一解法：每段复述同一句色板

H3 每段**零记忆**。你不复述，它就自己选一个色板——这就是色漂的全部原因。

**做法**：在 `detailed_description` 的段首，把上面那句色板**原样粘贴**，一个字都不改。

段与段之间可以变的只有：光的**方向**、光的**强度**、**有没有新光源**。
**色板本身不许变。**

---

## 八、三条禁忌

1. **不写 `cinematic color grading` / `film look` / `movie tone`** —— 触发的就是 teal & orange 预设，而且是"过补偿"版本
2. **不写色号**（`#FF6B35`、`RGB 255,107,53`）—— 模型不懂，会当成无意义 token
3. **不每段换色调词** —— 段间色漂的头号原因。"这段暖一点"这种自由度，模型会给你放大十倍

---

## 九、自检五条

1. 开拍前那三行（开场调 / 中段变 / 爆点调）能答出来吗？
2. 这一段的主色 / 辅色 / 点缀是什么？是不是只有两个色族在打架？
3. 把饱和度关掉，画面还有层次吗？
4. 光是不是有**物理来源**（窗、灯、天光），还是只有 `warm / cool` 这种词？
5. 这段的段首色板句，和上一段**一模一样**吗？

---

## 十、同一段的两种色板写法

### 坏版（关键词堆叠 = 油炸）

```
A cinematic color grading, teal and orange, moody, film look, high contrast, 8k.
```

问题：`cinematic` 直接触发预设；`teal and orange` 会过补偿；`moody` 是情绪；`8k` 对视频无意义；**没有一个物理光源**。

### 好版（环境锚点 + 70/20/10 + 固定色板）

```
A matte 3D animation look: highlights leaning cool, shadows holding a faint warm bounce, mid saturation, skin warm at a natural amber, the dark side of every face still carrying colour rather than going grey. Cool grey concrete and shelving at seventy percent, a dull sodium amber from the street outside at twenty, one warm pool from the green-shaded lamp at ten; the lamp is the only warm source in the frame.
```

差别不在词多，在**每一个颜色都有一个能说出来的来源**。
