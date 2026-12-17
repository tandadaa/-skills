# 提示词句法：怎么把"想拍的"写成"能演的"

> **形容词写的是你的反应，名词和机位写的是原因。**
> 你写 `tense`，模型不知道 tense 长什么样；你写 `handheld, tight on the eyes, hard side light`，它就知道。

这一篇管的是**句子怎么组织**。
词级黑名单在 `h3-lexicon-cleanup.md`（哪些词不能用），机位语法在 `h3-shot-grammar.md`（机位怎么选）。
本篇只管一件事：**同样正确的词，按什么顺序、什么语态、什么句式摆进去。**

---

## 一、六块结构（Hailuo 官方口径）

官方博客把任何一条能用的提示词拆成六块：

| 块 | 回答什么 |
|---|---|
| 1 Subject | 这是谁 / 什么 |
| 2 Action | 它做的**那一件**事 |
| 3 Setting | 在哪，周围有什么 |
| 4 Camera | 摄影机做什么 |
| 5 Lighting | 光从哪来，会不会变 |
| 6 Style | 质感（介质、调子、颗粒） |

**排列骨架**：

```
[机位] 主体 + 动作, 在什么环境, 光怎么写, 质感
```

**官方只强调两条顺序规则**（其余顺序没差）：

1. **机位放在"动作发生的位置"** —— 一个连续运动的镜头，机位在句首
2. **主体 + 动作必须在"装饰"之前** —— 模型要先知道在发生什么，再知道怎么打光

> 一句话记住：**前面放意义，结尾放质感。**

---

## 二、我们是图生视频：承重墙不一样

官方原话：

> In image-to-video your start frame already answers subject and setting — the prompt's job shifts to **action, camera and what must stay constant**. Same anatomy, different load-bearing walls.

**首帧已经把 Subject 和 Setting 答完了。**

所以一段镜行的活只剩三件：

| 还剩下的 | 为什么 |
|---|---|
| **动作** | 首帧是静止的，动是唯一新增信息 |
| **机位** | 首帧没答，不写模型就自己选（常选慢推） |
| **什么不能变** | 不钉住，"她"会漂、"桌子"会挪 |

**唯一要写的第 4 件：光。** 因为光是**镜级**的——正打和反打的光位本来就不同，每镜必须重写。

**推论（这是 H37 的理据）**：镜行里**不重复描写长相**。
`<Subject 1>` 是"她"，首帧和参考图已经锁了脸、发、衣服。再写一遍 `her short black bob` 只会和参考图打架，还白占词。

---

## 三、长不等于强：40 词六块 > 100 词一块

官方一句狠话：

> **十二个风格形容词仍然只是一个块，它们互相竞争，同时让动作和机位没有定义。40 词的六块提示词打败 100 词的一块提示词。**

**Length isn't structure.**（长不是结构）

两个删词测试，写完就过一遍：

1. **删掉这个词，画面会变吗？** 不会 → 噪音，删
2. **哪个可见细节还没被决定？** 那是模型会自己瞎补的地方，补上

---

## 四、一词一义：同义词堆叠 = 噪音

```
big huge enormous massive          → 读起来是噪音，不是强度
beautiful gorgeous stunning        → 被平均成"糊"
sad melancholic mournful           → 只剩一个模糊的丧
```

**要强调，换可见证据，不叠形容词。**

| 想表达 | 不要写 | 写 |
|---|---|---|
| 她很美 | `beautiful` | `the lamp catching the fine hair along her jaw` |
| 他很累 | `exhausted` | `his shoulders held two centimetres lower than his neck allows` |
| 很紧张 | `tense` | `his thumb rubbing the same spot on the table edge, again` |

---

## 五、只说"是什么"，不说"不是什么"

官方原话：

> **Models follow presence better than absence.**（模型跟随"存在"，不跟随"缺席"）

| 不要写 | 写 |
|---|---|
| `no camera movement` | `the camera stays completely still` |
| `don't move the background` | `everything else stays still` |
| `she does not look at him` | `her eyes stay on the window` |
| `he is not smiling` | `his mouth stays flat` |
| `without sound` | `the room is silent` |

**为什么**：`not look at him` 里 `look at him` 这几个 token 仍然在条件里，模型照样会让他俩对视。

真要排除的（水印、乱码、多余手指）→ 走 negative prompt 字段，**不要塞正文**。

---

## 六、句序 = 时序（H3 最硬的一条）

模型**按文本顺序演**。一句话里的分句顺序，就是屏幕上的动作顺序。

| 想拍的 | 怎么写 |
|---|---|
| 先看，再动 | 两个分句：`her eyes come off the envelope. then her hand reaches for it.` |
| 边看边动 | 一个分句 + while/as：`her hand reaches for it while her eyes stay on his` |
| 动作的余韵（不是第二个动作） | 写完成态 + 残留：`her hand comes to rest on the wood, the fingers still spread` |

**三个动作塞一句 = 挤成一坨。** 官方明确警告：避免"一个短镜头里塞几个不相关的动作"。

**一条实用换算**：一个镜行里，**能演的主动作最多两个**。三个就是该切一刀了（见 `references/director-cutting.md`）。

---

## 七、主动语态：主体在前，动词紧跟

```
the envelope is pressed by her hand      → 模型搞不清谁在动
her hand presses the envelope            → 清楚
```

`<Subject N>` 绑定的是**动作主语**。被动句把主语推到最后，模型会把动作分给画面里最显眼的那个人。

**规则**：一个分句里，`<Subject N>` 之后紧跟动词，中间只允许放一个短状语（`still`, `again`, `twice`）。

```
<Subject 1> still presses the envelope flat        ✓
<Subject 1>, after a long pause during which the lamp flickers, presses the envelope    ✗
```

---

## 八、程度词换成可数的物理量

`a little` / `slightly` / `a bit` / `somewhat` —— 模型不知道多少，结果就是**抖**。

| 不要写 | 写 |
|---|---|
| `shakes slightly` | `shakes once` |
| `moves a little closer` | `moves ten centimetres closer` |
| `after a moment` | `after two seconds` |
| `a few fingers` | `two fingers` |
| `steps back a bit` | `steps back half a pace` |
| `slightly behind him` | `a step behind him` |

**能被数出来的量，模型才演得准。**

---

## 九、名词要能被画成分镜

自检一句话：**这句话能不能画成一张分镜？画不出来就是废词。**

| 画不出来 | 画得出来 |
|---|---|
| `she feels betrayed` | `her jaw sets and her eyes stop moving` |
| `he is intimidating` | `he stands close enough that she has to tilt her head back` |
| `the room feels cold` | `her breath comes out white` |
| `the atmosphere is heavy` | `the lamp hums and neither of them moves` |

---

## 十、中文转英文的四个坑

| 坑 | 中文 | 错误译法 | 正确写法 |
|---|---|---|---|
| **"地"字副词** | 轻轻地放下 | `puts it down gently` | `sets it down until the paper just touches the wood, then lets go` |
| **成语 / 比喻** | 如遭雷击 | `like being struck by lightning` | 会被画成闪电 → `her whole body stops, then her hand comes up to her mouth` |
| **程度副词** | 狠狠地盯着 | `stares fiercely` | `her eyes stay on his and her chin drops` |
| **主语省略** | 看了一眼，转身走了 | `looks once, turns and leaves`（谁？） | `<Subject 1> looks once, turns and leaves` |

**中文省主语，英文必须补。** 一句话里出现两个人时，每个动词前都要有明确的主语。

---

## 十一、自检七条

1. 这个镜行里，**主体 + 动作**是不是在光和质感之前？
2. 机位是不是写在"动作发生的位置"（句首或 `the camera cuts to` 之后）？
3. 有没有重复描写长相？（首帧已经答了，重复就是打架）
4. 有没有同义词堆叠？三个形容词是不是在说同一件事？
5. 有没有 `not / no / without` 开头的句子？（改成正面陈述）
6. 程度词是不是都换成了可数的量？（`once` / `10 cm` / `two fingers`）
7. 每句话能不能画成一张分镜？画不出来的删掉。

---

## 十二、同一条镜行的两版

### 坏版（信息全在，但读起来像愿望）

```
[Shot 2] At 00:03.200, the camera cuts to a beautiful, tense close-up of the man, cinematic lighting, he looks at her with a mix of anger and hurt, slightly shaking, the atmosphere is heavy, 8k ultra detailed, masterpiece.
```

问题：`beautiful / tense / cinematic / heavy / 8k / masterpiece` 全是**你的反应**；`looks at her` 是抽象动作；`a mix of anger and hurt` 画不出来；`slightly` 不知道多少。

### 好版（同样的意图，全部落到可见）

```
[Shot 2] At 00:03.200, the camera cuts to a hand-span from him, level with his chin; the lamp behind his left shoulder, his brow lit and his eye sockets going dark; his eyes come up off the desk and stop on her face, his jaw setting, his thumb rubbing the same spot on the desk edge twice; the desk and the lamp staying in place.
```

差别不在长短，在**每一句都能拍**。

---

## 十三、画面转译层（本文的"用词"另一半，另见 `visual-translation.md`）

本篇管"句子怎么组织"（顺序/语态/句式），**画面转译**管"词怎么选"（抽象→具体、强动词、缩小范畴、感官质感、可拍性测试、一句话一个信息、主体锚定）。同一件事的词汇面，见 `visual-translation.md`。
