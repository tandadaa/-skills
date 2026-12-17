# 动作动词：为什么"一个动作一直重复，显得很 AI"

> **模型会"演"你给的动词。**
> 给**状态动词**，它演成"摆住 + 随机微动"；给**位移动词**，它才演一件真正发生的事。

---

## 一、病灶：那个"微动"是你逼出来的

你写 `she presses the envelope`。

模型必须让"压"这个动作**持续整个镜头** → 手压在信封上不动 → 但画面不能死 → **它自己加微动**：指尖抽一下、手腕晃一下、手指张合一下。

观众看到的就是：**一个动作在原地反复，显得又 AI 又傻。**

**这不是模型笨，是你给了它一个没有终点的动词。**

---

## 二、动词只有两类

| 类型 | 例子 | 模型行为 |
|---|---|---|
| **状态 / 持续** | press, hold, grip, rest on, lean, stare, watch, stand, sit, wait, keep, stay | **摆住 + 随机微动** |
| **位移 / 一次性** | slide, push, pull, draw, sweep, lift, drop, turn, step, tear, set down, knock once | **有始有终的一次动作** |

### 唯一判据

> **这个动词能不能拆成"起点 → 终点"？**
> 能 → 安全。不能 → 会被演成静止 + 微动。

`pressing` 拆不出终点。
`slides it across the wood` 有起点（桌这头）和终点（桌那头）。

---

## 三、"停手"要写完成态，不能写持续体

这是最实用的一条。

| ✗ 会被演成持续 + 微动 | ✓ 只摆不动 |
|---|---|
| `her hand still flat on the envelope` | `her hands are at her sides` |
| `she holds the envelope down` | `her hand has come back to her side` |
| `he keeps his palm on the desk` | `his palm is on the desk, his fingers loose` |

**区别在于"要不要演"。**
持续体动词（`pressing / holding / keeping`）逼模型去演一个过程；**状态描述（`are / is / has come to`）只要摆**。

---

## 四、一镜只给一次位移

- **一个**位移动词
- 最多加一个余韵（`the paper still sliding`、`the sleeve settling`）
- 第二个位移 = 该切刀了

```
✓ <Subject 1> slides the envelope across the wood, the paper dragging
✗ <Subject 1> slides the envelope across the wood, presses it flat, and pulls her hand back
```

---

## 五、切在"还在动"的时候

这一句是治"重复"的钥匙：

```
the hand still moving when the shot cuts
```

模型重复动作，常常是因为**它以为必须把动作做完**。你明确告诉它"这个镜头不要求做完"，它就不会为了收尾而多做一遍。

这也是 `director-cutting.md` 里"动作切在 60-70%"在语言层的实现。

---

## 六、分清两种微动：脸可以，手不行

| | 微动 | 判断 |
|---|---|---|
| **脸** | 眼睑、嘴角、鼻孔、下颌 | **要**（这是表演，`acting-recipes` 全在讲这个） |
| **手** | 指尖、手腕、指节 | **不要**（这是抖动） |

所以：`his jaw tightening once` ✓
`her fingertips shaking once` ✗ —— **主动写微动＝教模型抖**

---

## 七、高危险区：手

手是 H3 最弱的部位，三件事同时成立时必糊：

1. **手占画面中心** → 细节全暴露在弱项上
2. **手压在平面上** → 接触面大面积重叠，边缘信息最复杂 → 毛
3. **手做精细动作**（捏、捻、剥、系）→ 手指粘连

**解法**：

- 手只做**大位移**：推、拉、放、抽、递、扔
- **手的镜头不超过 2 秒**
- 让手**在动**——运动中糊是运动模糊（自然），静止时糊是脏
- **持物近景（脸 + 物同框）超 2 秒时必须分拍**：纯手特写 ≤2s；脸物同框可超 2s，但动作要拆 2–3 拍——起手位移（摩挲 / 翻过 / 按到胸口）→ 状态落点（璧面光起 / 绳结绷紧 / 滑出掌心）→ 末拍视线或反应脸。整镜保持同一持物姿势 = 站桩，不通过（2026-12-06 返工取证：捧璧 6.6s 同姿势，帧间差 mean 1.6–1.9）。

---

## 八、自检五条

1. 每个镜行的主动作，拆得出"起点 → 终点"吗？
2. 有没有 `pressing / holding / gripping / resting on / keeping` 这类持续体？
3. 有没有**主动写手部微动**（`shaking once`、`twitching`、`fingers moving`）？
4. 一个镜行里有几次位移？
5. 手在画面中心待了几秒？
6. 持物近景 >2s 时，拆得出 2–3 拍动作（起手 → 落点 → 末拍反应）吗？

---

## 九、同一镜的两版

### 会傻的版本

```
[Shot 1] ... her right hand comes down into the top edge and drives the envelope flat onto the wood with a flat slap, her fingers spreading and pressing until the knuckles pale, the tips of them shaking once ...
```

四个问题：`drives flat`（往下砸，终点在桌面，之后就是"压住"）、`pressing`（持续体）、`shaking once`（主动教它抖）、**三个动作**。

成片会是：手下来 → 压住 → 手指抽动 → 停 1.5 秒 → 再抽一下。

### 干净的版本

```
[Shot 1] ... her hand comes into the top edge already flat and slides the envelope across the wood toward him, the paper dragging, her fingers staying spread and her wrist straight, the hand still moving when the shot cuts ...
```

一个位移（横穿桌面）、有方向（朝着他）、有终点但**不要求在镜内到达**（`still moving when the shot cuts`）。
成片会是：一只手平着把信封推过去，推到一半就切。

**同样的态度，完全不同的观感。**
