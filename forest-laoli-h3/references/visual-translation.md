# 画面转译层 · 从「想法」到「可拍的画面」（治「写得都对，但模型理解歪了」）

> **定位**：前面管"写什么内容"（表演 / 调度 / 钩子），本文管"怎么用词"——把脑子里的画面，翻译成模型能"照做"的语言。核心判据一条（编剧铁律）：**相机拍不到的，别写**（`If a camera cannot capture it, it does not belong in the script.`）。

---

## 一、可拍性测试：每句话问「相机能拍到吗？」

编剧的动作线只写"角色在做什么"，不写"在想什么、感觉什么"——因为观众看不到想法，只看得到行动。**内部想法、背景故事、编辑评论、抽象陈述（"房间感觉危险"）一律不能写。**

- ❌ `she feels a knot in her stomach`（胃里打结，拍不到）
- ✅ `she pauses, pats the spot on her hip, then frantically pats her pockets`（拍得到）

**规律**：写完一句话，问"这能拍成画面吗？"不能 → 删掉或改写成可见动作。

---

## 二、抽象 → 具体：抽象词是滤镜，具体名词是画面

抽象名词（爱 / 恐惧 / 自由 / 愤怒 / 幸福）没有标准画面，模型只能套通用滤镜；具体名词（杯子 / 烟雾 / 沙砾 / 苹果）直接可画。

- ❌ `the room feels dangerous`（抽象，模型套阴影+皱眉）
- ✅ `a single bulb swings, the cellar stairs drop into black`（具体，直接可画）

**对照**：爱→玫瑰、舒适→咖啡、愤怒→`slams her fist on the table`。**想要什么情绪，写成"什么可见的东西制造了它"。**

---

## 三、强动词：一个动词顶「动词＋副词」

具体强动词自带画面，动词＋副词是稀释。

- ❌ `He runs quickly` / `She takes the letter`
- ✅ `He sprints` / `She snatches the letter`

**规律**：看到"动词＋副词"，把副词删掉，换一个更狠的动词。`snatch / sweep / jerk / slam / snap` 比 `take + quickly` 有力。

---

## 四、缩小范畴：从大类到个体

范畴越小，画面越清晰——"生物 → 狗 → 黑拉布拉多 → 一只没了尾巴的老母黑拉布拉多"。

- ❌ `a woman` / `a cup`
- ✅ `an elderly woman with silver hair pulled into a neat bun` / `a thin clear rim, half full of water`

**规律**：主体、道具都往下缩一层，给 1–2 个能"挑出来"的特征。

---

## 五、感官与质感：材质、空气、光的具体名词

画面"活不活"靠质感——写材质（`weathered bark`）、空气（`wisps of hair flutter in a gentle breeze`、`a tiny wisp of steam rises`）、光（`soft morning sunlight streams through a window`）。

**规律**：主体动作之外，补一处材质 + 一处空气/蒸汽，画面立刻有"肉"。

---

## 六、一句话一个信息

一个镜块只放一个机位 + 一个动作 + 一个光位（`one camera setup, one subject action, one lighting recipe at a time`）。一句塞多个信息，模型每个都打折。

**规律**：一个分句 = 一个可见事实。发现一句里有两个动作，拆两句或切镜。

---

## 七、主体锚定：2–3 个识别特征

主体给 2–3 个"识别特征"（银发盘髻、蝴蝶发夹、蕾丝裙），跨镜不漂、不被拽跑。

**规律**：每个 `<Subject N>` 定义里写死 2–3 个特征，正文不重复描写长相（重复会和参考图打架）。

---

## 八、六块骨架：先意义，后质感

`[机位] + 主体动作 + 环境 + 光 + 质感`——前面放"发生什么"，结尾放"怎么打光、什么质感"。

- ✅ `Medium, camera at waist height; she pushes up from the sofa, one heel slipping; one soft cool window light lands on the left side of her face`

**规律**：主体动作永远在装饰之前，模型先知道"发生什么"，再知道"怎么打光"。

---

## 自检五问（这句词能不能被画出来）

1. 这句话，相机拍得到吗？（拍不到 = 删 / 改写）
2. 抽象词换成具体名词了吗？
3. 副词删掉、换成强动词了吗？
4. 主体往下缩了一层、给了识别特征吗？
5. 一句里只塞了一个信息吗？
