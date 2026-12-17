# 《雾山精神病院Ⅱ》07 深度复盘（T5 定义样本）

> 复盘对象：抖音《雾山精神病院Ⅱ》第七集（国庆档"内容正式进入高潮"集，创作者：吃药都要可乐送）
> 证据等级：节奏 = 实测帧数据（analyze_video.py, threshold 0.35）；视觉/结构 = 时间墙 + 24 张关键帧逐帧观察。时长 7 分 36 秒 / **1280×720 横屏 16:9** / 30fps。
> 产物：`benchmark/wushan_ep7_复盘/`（scene.log + 时间墙 + keyframes/）

## 0. 基本信息

| 项 | 值 |
|---|---|
| 题材 | 医院怪谈 + **双世界悬疑**（平行世界 A/B，人体实验 + 怪物泄露） |
| 世界结构 | **同一地点两个世界版本**：雾山精神病院【B世界】（日间明亮）↔ 雾山病院【A世界】（夜间战术行动）；研究基地【B世界】（实验室阴谋）↔ 深夜工厂【A世界】（货运/袭击） |
| 画幅 | 16:9 横屏（抖音横屏剧/红果向，非 9:16） |
| 关键场景 | 日间病房群像、教室查房、高科技实验室（西方面孔 VIP）、研究基地走廊、深夜工厂、运输容器（约束带人体）、怪物袭击、血红积水 |
| 怪物 | 青筋遍布的苍白人形（特效化妆/CG 混合），俯身压制构图 |

## 1. 节奏数据（实测）

- 总镜头切换：91 次（7.6 分钟），**ASL 5.00s，中位 3.33s**
- 分布：**≤2s 12% / 2-4s 47% / 4-6s 16% / 6-10s 11% / >10s 12%**
- 对比五部标杆：归墟 46%/12%、尸线 24%/26%、apoc 32%/14%、丧尸村 40%/7% —— 本片 **≤2s 快切占比最低**：悬疑流不靠快切轰炸，靠信息差推进
- 特征：**2-4s 中速切是绝对主力（47%）**——每 2-4 秒释放一条新信息（线索/反应/地点变化）；>10s 长镜（12%）全部留给黑暗氛围、大雾车灯、结尾定格
- Top 长间隙：32.6s（6.7→7.3min 结尾定格段）、23.6s（6.0→6.4min 怪物袭击后余韵长镜）、20.7s（2.4→2.8min 病房群像长镜）

## 2. 视觉锚（时间墙 + 关键帧归纳）

1. **世界导航标题卡**（本片签名）：「地点【X世界】」白色粗体 + 英文小字，两种形态——纯黑底卡（研究基地【B世界】）与叠场景卡（精神病院卡叠病人特写 / 工厂卡叠车灯 / A世界病院卡叠战术靴下车）。**每次换世界必打卡，观众零迷路**。
2. **双世界双色调**：B世界 = 日间奶白暖调（病房/教室/走廊，自然光）；A世界 = 冷蓝黑夜色（工厂/夜路/战术行动）。观众靠色温即可分辨世界，标题卡只是盖章确认。
3. **红色危险段**：袭击 aftermath 用血红泛光淹没画面（赤脚踩进红色积水特写）——与归墟"红=危险"同规则，但这里是**环境光整体染色**而非点缀。
4. **怪物半遮掩揭示**：先声音/先痕迹/后局部（俯身剪影、青筋皮肤）， victim 地面仰视 POV；全貌镜头极短——AI 生成一致性预算最省的恐怖拍法。
5. **道具特写线索链**：记录板清单、证件包拉链、约束带扣具、银色手提箱、车内手表特写——每条线索给 ≥1.5s 独立特写，观众可以"跟着查案"。
6. **喜剧减压阀**：恐怖剧里病房笑脸病人 + 护士的轻喜剧拍——高压段的呼吸位。
7. **结尾静态定格群像**：四人背身立于黑夜水田边，长镜不动收尾——悬念钩子。

## 3. 可复用方法论（T5 双世界·解谜流）

1. **标题卡 = 世界观导航**：多世界/多线叙事的防迷路装置，同时制造"同一地点的另一世界版本"细思恐极感。成本为零（一张字卡），信息增益最大。
2. **每个世界锁死一套色板**：色温本身承担叙事分工（表世界暖白/里世界冷黑），标题卡只做确认——观众三集后不用看卡也知道在哪。
3. **道具特写 = 解谜货币**：悬疑的"公平性"靠线索可见性维持；每条线索一个干净特写，观众与角色同步推理。
4. **恐惧分级暴露**：声音→痕迹→局部→全貌四阶释放；全貌镜头短、构图遮掩——既省 AI 一致性预算又比直给更吓人。
5. **2-4s 中速切承载信息流**：悬疑不学 T1 快切奇观，学"每 3 秒一条新信息"——切镜频率服务于解谜节奏。
6. **恐怖里塞喜剧拍**：紧张段插入轻松 insert（笑脸病人），情绪张弛防止脱敏。
7. **长镜只给氛围与定格**：>10s 镜头全部用于黑暗/大雾/结尾悬念，不用于对话。

## 4. 与 T1-T4 的关系（归档依据）

- **全新类型 T5**，三轴全部差异化：
  - vs T1（归墟）：末日奇观→**悬疑解谜**；快切奇观→**中速信息流**；同用红色危险色但本片为环境整体染色
  - vs T2（首尔尸线）：群像情绪→**设定解谜**；慢镜情绪→**中速推进+氛围长镜**
  - vs T3/T4：丧尸动作容器→**怪谈+科幻双世界容器**
- 自有增量：世界导航标题卡、双世界双色调、道具线索链、恐惧分级暴露
- **结论：定类 T5「悬疑双世界·解谜流」，ASL 5.00s / 中位 3.33s / 2-4s 占 47% 为该类基准参数。**

## 5. 与《规则降临·子时规则》的移植（相关度最高的一档标杆）

规则降临 = 规则怪谈 + 解密搭档陆衡——与 T5 同构度最高，可直接抄的四处：

1. 「表世界/里世界」标题卡 → 规则具象化前后用「地点【表】/【里】」卡切换，解决 13 段连续时间线里"观众在哪"的问题
2. 道具线索链 → 陆衡解密线的视觉货币：每条规则线索给独立特写 ≥1.5s
3. 恐惧分级暴露 → 规则怪谈的"违规后果"先声后影后全貌，省 Ref2VA 多参考一致性预算
4. 2-4s 信息流 + 结尾定格 → 每段收尾用 3s 静态悬念帧替代 explosion cut

### H3 六段式示范片段（移植示例，可直接改写使用）

```
subject_definitions: 林晚（20s female, patient uniform, wary eyes with steady eye contact when speaking）; 陆衡（25s male, black jacket, calm decryptor, prop-focused gaze）
summary: 林晚 discovers the rule-clue on an old clipboard in the day hospital (B-world warm white), then the scene is claimed by the night version (A-world cold blue) of the same corridor.
retention_analysis: open on prop closeup (clipboard list) for puzzle fairness; hold the two-shot dialogue at 3s cut rate releasing one clue per cut; end on a 4s static wide of both backs at the corridor end as the segment hook.
detailed_description: Warm white daylight ward, closeup 1.5s of a clipboard checklist with one line circled in red; cut to two-shot, Lin Wan and Lu Heng lean over the clipboard, whispering with steady eye contact, medium shot 3s; insert closeup of Lu Heng's eyes narrowing at the list 2s; cut wide — the same corridor now flooded in cold blue night light, the daylight gone, 4s static hold, their backs to camera, a red EXIT sign glowing above the far door.
overall_soundscape: low hospital ambience, distant trolley wheels, paper rustle close to mic; a single fluorescent flicker buzz at the world-flip cut.
non_diegetic_music: sparse low piano note entering only at the world-flip, silence elsewhere.
<d>[Chinese] 陆衡（压低声音）：「第七条规则，被划掉的不是名字，是时间。」</d>
```
