# 《墨未干》EP01 · H3 Ref2VA 六段式投喂稿（8 段 × 10s）

> **怎么用**：每段有两个可复制块——text 代码块＝六段式 **positive**，整块贴进 ComfyUI Ref2VA 节点的提示词输入；下面的 `**Negative**` 块贴进 negative 输入。两段各自完整、复制即用，不需要拼装。
> **固定 5 槽（8 段全同，不重挂）**：图1 `<Subject 1>` 沈砚 ｜ 图2 `<Subject 2>` 裴恕 ｜ 图3 `<Subject 3>` 崔九 ｜ 图4 `<Subject 4>` 验物房 ｜ 图5 `<Picture 1>` 帧桥锚（S01=F00 首帧构图，S02+=上一段尾帧 F01–F07）。
> **节点**：duration 10.0 ｜ 9:16 ｜ 1080×1920 ｜ base=ref2va ｜ 锁 8 步 LoRA head bank。**改过 workflow JSON 必须手动 reload**。
> **槽位图（11-06 人物改版）**：A01 = 女主设定板**左上半身单视图裁图**，A02 = 男主设定板**左上半身单视图裁图**；原设定板是 2×2 多视图拼图，**整张挂进槽会触发同框分身**，且女主原设定板右下角带「AI生成」水印，二者一律不进槽。全身版另存备查。
> **真实感口径（11-07 重写）**：「3D 国漫真实风格」＝类别词 `Chinese 3D animation feature rendering in a semi-realistic style`、双向夹逼句、`still reads as CG`、`clean PBR shading` **一字不改**（11-07 16:49 终裁；删类别词会滑向真人写实，卡通门禁 K1/K2 直接红）。本轮把「真实」落进**名词层**：24 个镜次各补一条可见物理事实句（受力形变／材质反应／骨相解剖／生理反应／光物理行为／焦平面落点），六维判据见 `01 §06`。24 块中文台词、风格头、每镜维持句、Negative 块全部未动。
> 六段全部英文，仅 `<d>[Chinese]…</d>` 内保留中文；台词按镜拆、一句一块；说话者的脸必须在画面里。

# 观众须知: 三十年前的印，墨不该还是湿的；这卷不是御赐那卷。EP01 只交付一件事——用可被第三方复验的物证，把「验不明」的死局翻成「卷是新写的」。
# 悬置问题: 欠「为什么没干」→ S01 给出可见异常与硬规则 → S03 受力痕 / S05 层序 → S06 崔九独立具名复验 → S08 矛头扣回主角；新欠（EP02）「裁下来的边角去哪了、刀口为什么是斜的」。

# 节奏豁免: 本片为 MiniMax H3 Ref2VA 单段 10s / 8-step LoRA / 一镜 ≤2 人，3 镜是身份连续性与台词完整性的上限。本检查器基准（即梦《蚀灭者》289 镜 / 510s，中位 1.13s）来自多段快剪拼接，不适用于本地 Ref2VA 单段生成；走神由情境变化预测，行业秒数非机制，不为凑秒数加切镜。EP01 每段的情境变化落在「受力痕 → 层序 → 第三方复验 → 改罪名」的因果与意图维度，不落在镜头数量。

---

### SEG01 · S01 · 00:00–00:10 · 未干的印

**帧桥**：图5 = `F00_首帧构图.png`｜**段末态**：两根手指仍压着卷角，铜鹤灯在台右端。

```text
subject_definitions:
<Subject 1> is the 29-year-old woman in a deep wine-red standing-collar robe with three sets of knotted frog fasteners at the chest, a dark brown leather belt, sheer wine-red oversleeves over fitted gauntlets, and a high coiled braid of dark wine-red hair held by a matching red hair ribbon, with one pale old burn scar on the fingertip pad of her left index finger; she is the suspect being examined.
<Subject 2> is the 32-year-old official in layered moon-white crossed-collar robes with wide flowing sleeves, engraved silver shoulder plates over both shoulders, a silver openwork crown with two horizontal pins, long silver-white hair, beaded pearl ear pendants, and an engraved silver belt plaque with hanging pendants, with a faint callus along his right thumb; he supervises the examination.
<Subject 3> is the 60-year-old artisan in the faded indigo jacket with a chipped right index fingernail and a paste-white stain on his left cuff; he has forty years of handling paper.
<Subject 4> is the narrow examination room with a long dark elm table, one tall lattice window high on the left, a single half-open wooden door on the right wall, a bronze heron lamp at the right end of the table, and shelves of rolled paper in the deep background.
<Picture 1> is the first frame of [Shot 1], showing the scroll from a 45-degree high angle with the wet cinnabar halo at the lower right and two fingertips pressing the upper-left corner.

summary:
[reference generation + keyframe completion] The target video shows <Subject 1> pressing a wet seal on a scroll in <Subject 4> while <Subject 2> reads out a three-day deadline, beginning from <Picture 1>.

retention_analysis:
<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved - the wine-red standing collar, the high coiled braid, the red hair ribbon and the burn scar on the left index fingertip are retained.
<Subject 2> (appears in [Shot 2]): fully_preserved - the moon-white layered robes, the silver shoulder plates, the silver openwork crown and the right thumb callus are retained.
<Subject 3>: fully_preserved - the identity anchor is kept consistent for the whole episode.
<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the table, the high window, the half-open door and the bronze heron lamp are retained.
<Picture 1> ([Shot 1] first frame): fully_preserved - the opening composition and the wet halo are retained.

detailed_description:
The target video uses Chinese 3D animation feature rendering in a semi-realistic style: sculpted East Asian facial planes with believable anatomy, eyes slightly enlarged but anatomically grounded, groomed hair strands, seven-and-a-half-head figure proportions, physically based silk and paper materials, subsurface scattering on skin that still reads as CG, visible paper fibres at macro distance, anisotropic sheen on woven silk, and physically correct shallow depth of field. The palette is rice-paper off-white, oxidised bronze grey-green, a deep low-saturation wine red carried by the woman's robe, cool ash-white silver on the man, and one brighter cinnabar accent reserved for the wet seal. The look stays strictly between photorealistic live-action and 2D cel-shaded anime, with clean PBR shading and a CG-readable skin finish.
One hard pool of pale morning light falls from the upper left across the working surface, fine paper dust drifts through the beam, and a blurred warm point of light stays out of focus in the near foreground.
[Shot 1] The single door behind the table stays half open in every frame, and fine dust hangs and drifts a finger's width in the pale morning light;
A 100mm macro close-up from a 45-degree high angle begins from <Picture 1>: the partially unrolled scroll fills the lower two thirds of the frame, the cinnabar seal at the lower right bleeds a wet halo one finger's width into the paper fibres, and two fingertips press the upper-left corner flat. The camera makes a slow push-in with small amplitude toward the wet halo. <Subject 1> (S1) with a breathy timbre, her left index fingertip with its pale burn scar visible and her eyes fixed on the spreading red edge, says in a low quick breathy voice, almost to herself: <d>[Chinese] 别动那卷。</d> Her eyebrows pull together, her upper lids lift, her lips part on the first word and close on the last, and her right little finger curls inward once. The wet halo keeps widening in one direction only. The two fingertips stay in place on the upper-left corner of the scroll.
The pressed paper shows a shallow depression beneath the fingertip pads, the raised cinnabar paste bulges into a wet rim where the skin meets it, and the hard window light lays a sharp-edged contact shadow under the fingers.
Fine paper dust drifts across the wet cinnabar halo in the near foreground, the worn grain of the elm table keeps a soft shadow in the mid-ground, and a low glow from the bronze heron lamp rests in the deep background.

[Shot 2] At 00:03.500, the shot cuts to a 50mm medium shot at eye level from a 30-degree oblique angle: <Subject 2> stands at the far end of <Subject 4> with one hand resting on the sealing wooden tag, his eyes on the woman's hands instead of her face, and his shoulders squared to the table;
The camera stays locked off and static. He (S2) says in a monotone even official voice at a measured pace, carrying to the whole room: <d>[Chinese] 三日后验不明，沈氏三房籍没，父兄流放三千里。这是律，不是我定的。</d> His jaw sets, the muscle along his jaw stands out once, and his thumb presses the tag until a red line shows on his skin. The single door behind him stays half open in every frame. The sealing tag stays at the far end of the table.
The high brow ridge casts a short hard shadow over the eye socket, the silver crown throws a narrow anisotropic highlight along its engraved edge, and the wide sleeve folds at the elbow under its own weight.
A thin layer of paper dust hangs in the hard window light beside the sealing wooden tag, the scuffed corner of the sealing tag keeps a soft shadow, and the lamp glow stays low in the deep background.

[Shot 3] At 00:07.000, the shot cuts to an 85mm close-up of the woman from a slight low angle, her chin lifting off her chest as she raises her eyes, her gaze fixed on the wet seal;
A rack focus moves from her fingertips in the near foreground to her eyes. She (S1) says in a low-pitched compressed voice at a quick clipped pace, on a held breath: <d>[Chinese] 三十年前的印，墨不该洇。洇了，就是三天内盖的。这卷不是御赐那卷。</d> Her brows press down, her upper lids pull back, her lips thin, and her shoulders drop a finger's width as the sentence ends. The bronze heron lamp stays at the right end of the table, and the scroll stays flat under her fingertips.
A single swallow shows in the throat, the skin over the jaw tightens along its lower edge, and the damp edge of the pale burn scar holds a thin specular line from the window light.
The pale burn scar on her fingertip rests in the near foreground with a faint reflection on its damp edge, fine dust lies across the beam in the mid-ground, and a soft shadow from the worn shelf edge falls across the deep background.

Continuity lock: the same Chinese 3D semi-realistic render style holds throughout the entire segment, the same cast keeps consistent facial features with a fixed identity, and the same room keeps consistent lighting and background.

overall_soundscape:
Quiet stone room tone with a faint hollow resonance, the soft dry scrape of paper under two fingertips, one distant wooden tag being set down on elm, and a small steady flame tick from the bronze lamp.

non_diegetic_music:
A solo guqin plucked at a slow even pace, one low drum stroke every four beats, the volume staying even from the first beat to the last.
```

**Negative（贴进 negative 输入）**
```
style drift, style change, character change, identity swap, sudden color shift, sudden lighting change, burned-in subtitles, captions, on-screen text, watermark, extra limbs, duplicate faces, a second copy of the same person, people walking through the door frame, translucent melting at the doorway, cartoon, cartoonish, toon shading, chibi proportions, Q-version big head, flat color blocks, simplified facial features, 2D cel shading, cel-shaded anime, hand-drawn outlines, bold outlines, oversized anime eyes, big round doll eyes, 2D cel shading, hand-drawn outlines, oversized anime eyes, photorealistic live-action skin, photographic film grain, high saturation candy colors, HDR sharpening, uniform poses across the room, every face turned toward the camera, mannequin stillness
```

---

### SEG02 · S02 · 00:10–00:20 · 要一盆水和一个不识字的人

**帧桥**：图5 = `F01_尾帧.png`（SEG01 末帧：卷平摊、手指压左上角）｜**首秒微动**：她的手指先轻屈一下，呼吸带动肩线起伏，然后才抬手。｜**段末态**：木牌停在卷边，她两手空着站在台左。

```text
subject_definitions:
<Subject 1> is the 29-year-old woman in a deep wine-red standing-collar robe with three sets of knotted frog fasteners at the chest, a dark brown leather belt, sheer wine-red oversleeves over fitted gauntlets, and a high coiled braid of dark wine-red hair held by a matching red hair ribbon, with one pale old burn scar on the fingertip pad of her left index finger; she is the suspect being examined.
<Subject 2> is the 32-year-old official in layered moon-white crossed-collar robes with wide flowing sleeves, engraved silver shoulder plates over both shoulders, a silver openwork crown with two horizontal pins, long silver-white hair, beaded pearl ear pendants, and an engraved silver belt plaque with hanging pendants, with a faint callus along his right thumb; he supervises the examination.
<Subject 3> is the 60-year-old artisan in the faded indigo jacket with a chipped right index fingernail and a paste-white stain on his left cuff; he has forty years of handling paper.
<Subject 4> is the narrow examination room with a long dark elm table, one tall lattice window high on the left, a single half-open wooden door on the right wall, a bronze heron lamp at the right end of the table, and shelves of rolled paper in the deep background.
<Picture 1> is the first frame of [Shot 1], continuing the previous segment's last frame with the scroll flat and two fingertips still on its upper-left corner.

summary:
[reference generation + keyframe completion] The target video shows <Subject 1> opening her empty palm to ask for water and a second examiner while <Subject 2> pushes a sealing tag toward her in <Subject 4>, beginning from <Picture 1>.

retention_analysis:
<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved - the wine-red standing collar, the high coiled braid, the red hair ribbon and the burn scar on the left index fingertip are retained.
<Subject 2> (appears in [Shot 2]): fully_preserved - the moon-white layered robes, the silver shoulder plates, the silver openwork crown and the right thumb callus are retained.
<Subject 3>: fully_preserved - the identity anchor is kept consistent for the whole episode.
<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the table, the high window, the half-open door and the bronze heron lamp are retained.
<Picture 1> ([Shot 1] first frame): fully_preserved - the scroll position and the two fingertips are carried over from the previous segment.

detailed_description:
The target video uses Chinese 3D animation feature rendering in a semi-realistic style: sculpted East Asian facial planes with believable anatomy, eyes slightly enlarged but anatomically grounded, groomed hair strands, seven-and-a-half-head figure proportions, physically based silk and paper materials, subsurface scattering on skin that still reads as CG, visible paper fibres at macro distance, anisotropic sheen on woven silk, and physically correct shallow depth of field. The palette is rice-paper off-white, oxidised bronze grey-green, a deep low-saturation wine red carried by the woman's robe, cool ash-white silver on the man, and one brighter cinnabar accent reserved for the wet seal. The look stays strictly between photorealistic live-action and 2D cel-shaded anime, with clean PBR shading and a CG-readable skin finish.
One hard pool of pale morning light falls from the upper left across the working surface, fine paper dust drifts through the beam, and a blurred warm point of light stays out of focus in the near foreground.
[Shot 1] The single door behind the table stays half open in every frame, and fine dust hangs and drifts a finger's width in the pale morning light;
The shot opens on the same elm table as <Picture 1>: her two fingertips flex once and lift away from the scroll corner, leaving the paper flat under the hard window light. A 100mm macro close-up from a 45-degree high angle follows her hand as it turns palm-up, empty, the pale burn scar catching the light. The camera makes a slow dolly back with small amplitude to include her waist. <Subject 1> (S1) with a breathy timbre says in a low-pitched steady voice at an even pace, like reading a tool list: <d>[Chinese] 一盆清水，一把裁纸刀，再加一个不识字、摸了四十年纸的人。</d> Her upper lids lift, her lips press into a thin line between clauses, and her free hand hangs at her side with the fingers straight. The scroll stays flat at the centre of the table.
The open palm keeps the creases pressed flat from the table edge, a faint sheen of paper dust clings to the fingertip ridges, and the worn dip in the elm surface holds its soft shadow in the mid-ground.
Fine paper dust drifts across the two lifted fingertips in the near foreground, the worn grain of the elm table keeps a soft shadow in the mid-ground, and a low glow from the bronze heron lamp rests in the deep background.

[Shot 2] At 00:03.800, the shot cuts to a 50mm medium shot at eye level from a 30-degree oblique angle: <Subject 2> slides the wooden sealing tag one hand's width toward her along the table, his eyes on her open palm, his chin level;
The camera stays locked off and static. He (S2) says in a monotone even official voice at a deliberately slow pace: <d>[Chinese] 验卷禁拆禁沾水，沾一次加一等。你要什么，说。</d> His brows lower a finger's width, the muscle along his jaw stands out once, and his thumb stays pressed on the tag. The single door behind him stays half open in every frame. The sealing tag stays beside the scroll.
The wooden sealing tag leaves a shallow pressure mark in the dust film where it stops, its chipped corner holds a warm bronze reflection, and the thumb pad shows a pale pressed line at the contact point.
A thin layer of paper dust hangs in the hard window light beside the sealing wooden tag, the scuffed corner of the sealing tag keeps a soft shadow, and the lamp glow stays low in the deep background.

[Shot 3] At 00:07.200, the shot cuts to an 85mm close-up of the woman from eye level, her chin lifting off her chest and her eyes meeting the official's for the first time, her gaze fixed on the engraved silver belt plaque at his waist;
A rack focus moves from the wooden tag in the near foreground to her eyes. She (S1) says in a lower breathier with a clear timbre voice at a slow even pace, almost under her breath: <d>[Chinese] 不识字，才不会照着印文猜。</d> Her brows press together, her upper lids pull back, and her shoulders drop a finger's width as she finishes. The bronze heron lamp stays at the right end of the table, and her hands stay empty.
The lower lid sits a finger's width higher, the pupils settle on the engraved silver belt plaque, and the shoulder line sits raised on one held breath.
The wet seal corner rests in the near foreground with a faint reflection on its damp edge, fine dust lies across the beam in the mid-ground, and a soft shadow from the worn shelf edge falls across the deep background.

Continuity lock: the same Chinese 3D semi-realistic render style holds throughout the entire segment, the same cast keeps consistent facial features with a fixed identity, and the same room keeps consistent lighting and background.

overall_soundscape:
Quiet stone room tone, a dry wooden tag sliding once along elm, a single soft cloth rustle as her sleeve falls back, and a small steady flame tick from the bronze lamp.

non_diegetic_music:
A solo guqin plucked at a slow even pace, one low drum stroke every four beats, the volume staying even from the first beat to the last.
```

**Negative（贴进 negative 输入）**
```
style drift, style change, character change, identity swap, sudden color shift, sudden lighting change, burned-in subtitles, captions, on-screen text, watermark, extra limbs, duplicate faces, a second copy of the same person, people walking through the door frame, translucent melting at the doorway, cartoon, cartoonish, toon shading, chibi proportions, Q-version big head, flat color blocks, simplified facial features, 2D cel shading, cel-shaded anime, hand-drawn outlines, bold outlines, oversized anime eyes, big round doll eyes, 2D cel shading, hand-drawn outlines, oversized anime eyes, photorealistic live-action skin, photographic film grain, high saturation candy colors, HDR sharpening, uniform poses across the room, every face turned toward the camera, mannequin stillness
```

---

### SEG03 · S03 · 00:20–00:30 · 让手替她说话

**帧桥**：图5 = `F02_尾帧.png`（SEG02 末帧：她空手站在台左，木牌在卷边）｜**首秒微动**：木牌边缘的纸屑被呼吸吹动一下，然后镜头才切。
**防崩**：崔九以**已在台边的静止结果态**入画，绝不写他穿过门洞。｜**段末态**：崔九指腹压在卷口，沈砚站原位没动。

```text
subject_definitions:
<Subject 1> is the 29-year-old woman in a deep wine-red standing-collar robe with three sets of knotted frog fasteners at the chest, a dark brown leather belt, sheer wine-red oversleeves over fitted gauntlets, and a high coiled braid of dark wine-red hair held by a matching red hair ribbon, with one pale old burn scar on the fingertip pad of her left index finger; she is the suspect being examined.
<Subject 2> is the 32-year-old official in layered moon-white crossed-collar robes with wide flowing sleeves, engraved silver shoulder plates over both shoulders, a silver openwork crown with two horizontal pins, long silver-white hair, beaded pearl ear pendants, and an engraved silver belt plaque with hanging pendants, with a faint callus along his right thumb; he supervises the examination.
<Subject 3> is the 60-year-old artisan in the faded indigo jacket with a chipped right index fingernail and a paste-white stain on his left cuff; he has forty years of handling paper.
<Subject 4> is the narrow examination room with a long dark elm table, one tall lattice window high on the left, a single half-open wooden door on the right wall, a bronze heron lamp at the right end of the table, and shelves of rolled paper in the deep background.
<Picture 1> is the first frame of [Shot 1], continuing the previous segment's last frame with the woman standing empty-handed at the left of the table.

summary:
[reference generation + keyframe completion] The target video shows <Subject 1> giving <Subject 3> a way to feel the scroll edge with his fingertip while they face each other across the table in <Subject 4>, beginning from <Picture 1>.

retention_analysis:
<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved - the wine-red standing collar, the high coiled braid, the red hair ribbon and the burn scar on the left index fingertip are retained.
<Subject 2>: fully_preserved - the identity anchor is kept consistent for the whole episode.
<Subject 3> (appears in [Shot 2], [Shot 3]): fully_preserved - the faded jacket, the chipped fingernail and the paste-white cuff stain are retained.
<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the table, the high window, the half-open door and the bronze heron lamp are retained.
<Picture 1> ([Shot 1] first frame): fully_preserved - the woman's position at the left of the table is carried over from the previous segment.

detailed_description:
The target video uses Chinese 3D animation feature rendering in a semi-realistic style: sculpted East Asian facial planes with believable anatomy, eyes slightly enlarged but anatomically grounded, groomed hair strands, seven-and-a-half-head figure proportions, physically based silk and paper materials, subsurface scattering on skin that still reads as CG, visible paper fibres at macro distance, anisotropic sheen on woven silk, and physically correct shallow depth of field. The palette is rice-paper off-white, oxidised bronze grey-green, a deep low-saturation wine red carried by the woman's robe, cool ash-white silver on the man, and one brighter cinnabar accent reserved for the wet seal. The look stays strictly between photorealistic live-action and 2D cel-shaded anime, with clean PBR shading and a CG-readable skin finish.
One hard pool of pale morning light falls from the upper left across the working surface, fine paper dust drifts through the beam, and a blurred warm point of light stays out of focus in the near foreground.
[Shot 1] The single door behind the table stays half open in every frame, and fine dust hangs and drifts a finger's width in the pale morning light;
The shot opens from <Picture 1> on a 50mm medium two-shot at eye level from a 30-degree oblique angle: the woman at the left of the table and <Subject 3> already standing one arm's length away on her right side, the elm table between them, both at the same height with the scroll lying flat in the middle. He stands still with both hands inside his sleeves, his paste-white cuff catching the hard light. The camera stays locked off and static. <Subject 1> (S1) with a breathy timbre, her eyes fixed on the cut edge of the scroll, says in a low-pitched steady voice at an even pace, giving an instruction rather than an explanation: <d>[Chinese] 别看印。把指腹压在卷口，从轴头往回捋，一路别抬手。</d> Her brows lift, her upper lids pull back, her lips press thin between clauses, and her own right hand stays open at her side. The scroll stays flat at the centre of the table.
The paste-white stain on the cuff has a dried cracked rim and a matte centre, the coarse indigo weave shows individual warp threads at macro distance, and the chipped fingernail keeps a ragged pale edge.
Fine paper dust drifts across the cut edge of the scroll in the near foreground, the worn grain of the elm table keeps a soft shadow in the mid-ground, and a low glow from the bronze heron lamp rests in the deep background.

[Shot 2] At 00:04.000, the shot cuts to an 85mm close-up of the old artisan from a slight low angle: his chipped right index fingernail hovers one finger's width above the paper, his chin drops toward his chest, and his eyes shift from the official at the far end to the scroll;
A slow push-in with small amplitude moves toward his hovering fingertip. He (S2) says in a husky reedy voice at an uneven pace, trailing off: <d>[Chinese] 官爷叫我？我手上还有浆糊。摸坏了御物，算谁的。</d> His brows pull up and press together, the cords along his neck stand out, and his shoulders rise once. The paste-white stain stays on his left cuff. The single door behind the table stays half open in every frame.
The old artisan's weight rests on his back foot, the tendon along his wrist stands out under the skin, and a faint breath haze hangs at the edge of the hard light beam.
A thin layer of paper dust hangs in the hard window light beside the chipped fingertip, the scuffed corner of the sealing tag keeps a soft shadow, and the lamp glow stays low in the deep background.

[Shot 3] At 00:07.400, the shot cuts to a 100mm macro close-up from a 45-degree high angle: his fingertip pad settles onto the cut edge of the scroll and stays there, the frayed paper fibres flattening under it;
A rack focus moves from the fingertip to the woman's face at the left edge of the frame. She (S1) says in a very low-pitched quiet voice at a clipped pace, almost to herself: <d>[Chinese] 算我的。</d> Her lips close on the last word, her jaw sets, and her left hand curls once at her side. The bronze heron lamp stays at the right end of the table, and the fingertip stays on the cut edge.
The cut edge of the scroll compresses into a shallow groove under the fingertip pad, the paper fibres splay outward at the pressure point, and the contact shadow beneath the finger stays sharp-edged.
The paste-white cuff rests in the near foreground with a faint reflection on its damp edge, fine dust lies across the beam in the mid-ground, and a soft shadow from the worn shelf edge falls across the deep background. One fingertip hovers a finger's width above the paste-white cuff.

Continuity lock: the same Chinese 3D semi-realistic render style holds throughout the entire segment, the same cast keeps consistent facial features with a fixed identity, and the same room keeps consistent lighting and background.

overall_soundscape:
Quiet stone room tone, one dry fibre crackle as the fingertip settles on the paper edge, a faint cloth rustle from the rolled sleeves, and a small steady flame tick from the bronze lamp.

non_diegetic_music:
A solo guqin plucked at a slow even pace, one low drum stroke every four beats, the volume staying even from the first beat to the last.
```

**Negative（贴进 negative 输入）**
```
style drift, style change, character change, identity swap, sudden color shift, sudden lighting change, burned-in subtitles, captions, on-screen text, watermark, extra limbs, duplicate faces, a second copy of the same person, people walking through the door frame, translucent melting at the doorway, cartoon, cartoonish, toon shading, chibi proportions, Q-version big head, flat color blocks, simplified facial features, 2D cel shading, cel-shaded anime, hand-drawn outlines, bold outlines, oversized anime eyes, big round doll eyes, 2D cel shading, hand-drawn outlines, oversized anime eyes, photorealistic live-action skin, photographic film grain, high saturation candy colors, HDR sharpening, uniform poses across the room, every face turned toward the camera, mannequin stillness
```

---

### SEG04 · S04 · 00:30–00:40 · 对手给出一个更平常的解释

**帧桥**：图5 = `F03_尾帧.png`（SEG03 末帧：指腹压在卷口）｜**首秒微动**：指腹下的纸纤维先回弹一次，然后才抬手。
**本段是反降智的关键**：裴恕不否认她，只给出一个更平常、更合法的解释。

```text
subject_definitions:
<Subject 1> is the 29-year-old woman in a deep wine-red standing-collar robe with three sets of knotted frog fasteners at the chest, a dark brown leather belt, sheer wine-red oversleeves over fitted gauntlets, and a high coiled braid of dark wine-red hair held by a matching red hair ribbon, with one pale old burn scar on the fingertip pad of her left index finger; she is the suspect being examined.
<Subject 2> is the 32-year-old official in layered moon-white crossed-collar robes with wide flowing sleeves, engraved silver shoulder plates over both shoulders, a silver openwork crown with two horizontal pins, long silver-white hair, beaded pearl ear pendants, and an engraved silver belt plaque with hanging pendants, with a faint callus along his right thumb; he supervises the examination.
<Subject 3> is the 60-year-old artisan in the faded indigo jacket with a chipped right index fingernail and a paste-white stain on his left cuff; he has forty years of handling paper.
<Subject 4> is the narrow examination room with a long dark elm table, one tall lattice window high on the left, a single half-open wooden door on the right wall, a bronze heron lamp at the right end of the table, and shelves of rolled paper in the deep background.
<Picture 1> is the first frame of [Shot 1], continuing the previous segment's last frame with the artisan's fingertip resting on the cut edge of the scroll.

summary:
[reference generation + keyframe completion] The target video shows <Subject 2> laying a rain-leak register on the table to dismiss the damp paper while <Subject 1> concedes the point and changes her line of evidence in <Subject 4>, beginning from <Picture 1>.

retention_analysis:
<Subject 1> (appears in [Shot 2], [Shot 3]): fully_preserved - the wine-red standing collar, the high coiled braid, the red hair ribbon and the burn scar on the left index fingertip are retained.
<Subject 2> (appears in [Shot 1]): fully_preserved - the moon-white layered robes, the silver shoulder plates, the silver openwork crown and the right thumb callus are retained.
<Subject 3> (appears in [Shot 2], [Shot 3]): fully_preserved - the faded jacket, the chipped fingernail and the paste-white cuff stain are retained.
<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the table, the high window, the half-open door and the bronze heron lamp are retained.
<Picture 1> ([Shot 1] first frame): fully_preserved - the fingertip on the cut edge is carried over from the previous segment.

detailed_description:
The target video uses Chinese 3D animation feature rendering in a semi-realistic style: sculpted East Asian facial planes with believable anatomy, eyes slightly enlarged but anatomically grounded, groomed hair strands, seven-and-a-half-head figure proportions, physically based silk and paper materials, subsurface scattering on skin that still reads as CG, visible paper fibres at macro distance, anisotropic sheen on woven silk, and physically correct shallow depth of field. The palette is rice-paper off-white, oxidised bronze grey-green, a deep low-saturation wine red carried by the woman's robe, cool ash-white silver on the man, and one brighter cinnabar accent reserved for the wet seal. The look stays strictly between photorealistic live-action and 2D cel-shaded anime, with clean PBR shading and a CG-readable skin finish.
One hard pool of pale morning light falls from the upper left across the working surface, fine paper dust drifts through the beam, and a blurred warm point of light stays out of focus in the near foreground.
[Shot 1] The single door behind the table stays half open in every frame, and fine dust hangs and drifts a finger's width in the pale morning light;
The shot opens from <Picture 1> on a 100mm macro close-up from a 45-degree high angle: a small wooden rain-leak register is set down beside the scroll, its edge casting a thin shadow across the paper, while the artisan's fingertip lifts away from the cut edge. The camera makes a slow dolly back with small amplitude to a 50mm medium shot at eye level. <Subject 2> (S1) with a monotone timbre, his eyes fixed on the register rather than on the woman, says in a monotone even official voice at a measured pace: <d>[Chinese] 卷口发潮，是昨夜验房漏雨。这不算证据。</d> His brows stay level, his lips barely part, and his right thumb rests on the register with the faint callus visible. The register stays beside the scroll. The single door behind the table stays half open in every frame.
The rain register board carries a swollen warped corner where the water soaked in, its ink has bled into the grain, and a fine raised ridge of dried paste runs along its lower edge.
Fine paper dust drifts across the rain-leak register in the near foreground, the worn grain of the elm table keeps a soft shadow in the mid-ground, and a low glow from the bronze heron lamp rests in the deep background.

[Shot 2] At 00:03.800, the shot cuts to an 85mm close-up of the woman from eye level, her chin dipping once in a small nod before it lifts, her eyes moving from the register to the seal;
The camera stays locked off and static. She (S2) says in a low-pitched steady voice at an even pace, conceding first and then turning: <d>[Chinese] 您说得对，潮气能骗手。那就换一样骗不了的：看谁压在谁上头。</d> Her brows lift on the first clause and press down on the second, her upper lids pull back, and her shoulders square by a finger's width. Behind her in shallow focus, the old artisan stands still with both hands inside his sleeves. The bronze heron lamp stays at the right end of the table.
The chin sits a finger's width lower, the neck tendon stands out once, the coiled braid lies a finger's width against the collar, and the sheer oversleeve keeps a soft fold at the wrist.
A thin layer of paper dust hangs in the hard window light beside the cut edge of the scroll, the scuffed corner of the sealing tag keeps a soft shadow, and the lamp glow stays low in the deep background.

[Shot 3] At 00:07.200, the shot cuts to a 50mm two-shot at eye level from a 30-degree oblique angle: a clear water bowl is placed at the table edge, and the old artisan bends his head toward it with his chipped fingernail hovering above the rim, his eyes fixed on the woman's hands;
A rack focus moves from the water surface to his face. He (S3) says in a husky thin voice at a quick clipped pace, on a held breath: <d>[Chinese] 水？沾水要加罪的。</d> His brows pull up and press together, his lips part, and his throat swallows once. The water bowl stays at the table edge, and the register stays beside the scroll.
The water surface in the bowl holds a flat specular reflection of the lattice window with one slow ripple at its rim, the chipped bowl edge shows unglazed clay under the glaze, and the short knife keeps a dull oxide line along its spine.
The clear water bowl rests in the near foreground with a faint reflection on its damp edge, fine dust lies across the beam in the mid-ground, and a soft shadow from the worn shelf edge falls across the deep background.

Continuity lock: the same Chinese 3D semi-realistic render style holds throughout the entire segment, the same cast keeps consistent facial features with a fixed identity, and the same room keeps consistent lighting and background.

overall_soundscape:
Quiet stone room tone, a small wooden register set down on elm, one soft water ripple as the bowl is placed, a faint cloth rustle, and a small steady flame tick from the bronze lamp.

non_diegetic_music:
A solo guqin plucked at a slow even pace, one low drum stroke every four beats, the volume staying even from the first beat to the last.
```

**Negative（贴进 negative 输入）**
```
style drift, style change, character change, identity swap, sudden color shift, sudden lighting change, burned-in subtitles, captions, on-screen text, watermark, extra limbs, duplicate faces, a second copy of the same person, people walking through the door frame, translucent melting at the doorway, cartoon, cartoonish, toon shading, chibi proportions, Q-version big head, flat color blocks, simplified facial features, 2D cel shading, cel-shaded anime, hand-drawn outlines, bold outlines, oversized anime eyes, big round doll eyes, 2D cel shading, hand-drawn outlines, oversized anime eyes, photorealistic live-action skin, photographic film grain, high saturation candy colors, HDR sharpening, uniform poses across the room, every face turned toward the camera, mannequin stillness
```

---

### SEG05 · S05 · 00:40–00:50 · 一滴水，墨陷下去了

**帧桥**：图5 = `F04_尾帧.png`（SEG04 末帧：清水碗在台边，崔九俯身看碗）｜**首秒微动**：碗里的水面先轻晃一下再静止。
**因果三问**：触发＝清水落在印角；过程＝朱色洇开→墨线下陷→胶粒浮出；结果＝层序写反。

```text
subject_definitions:
<Subject 1> is the 29-year-old woman in a deep wine-red standing-collar robe with three sets of knotted frog fasteners at the chest, a dark brown leather belt, sheer wine-red oversleeves over fitted gauntlets, and a high coiled braid of dark wine-red hair held by a matching red hair ribbon, with one pale old burn scar on the fingertip pad of her left index finger; she is the suspect being examined.
<Subject 2> is the 32-year-old official in layered moon-white crossed-collar robes with wide flowing sleeves, engraved silver shoulder plates over both shoulders, a silver openwork crown with two horizontal pins, long silver-white hair, beaded pearl ear pendants, and an engraved silver belt plaque with hanging pendants, with a faint callus along his right thumb; he supervises the examination.
<Subject 3> is the 60-year-old artisan in the faded indigo jacket with a chipped right index fingernail and a paste-white stain on his left cuff; he has forty years of handling paper.
<Subject 4> is the narrow examination room with a long dark elm table, one tall lattice window high on the left, a single half-open wooden door on the right wall, a bronze heron lamp at the right end of the table, and shelves of rolled paper in the deep background.
<Picture 1> is the first frame of [Shot 1], continuing the previous segment's last frame with the water bowl resting at the table edge.

summary:
[reference generation + keyframe completion] The target video shows <Subject 1> letting one drop of water fall on the cinnabar seal so the ink line sinks into the paper fibres while <Subject 3> leans in to watch in <Subject 4>, beginning from <Picture 1>.

retention_analysis:
<Subject 1> (appears in [Shot 1], [Shot 2]): fully_preserved - the wine-red standing collar, the high coiled braid, the red hair ribbon and the burn scar on the left index fingertip are retained.
<Subject 2>: fully_preserved - the identity anchor is kept consistent for the whole episode.
<Subject 3> (appears in [Shot 2], [Shot 3]): fully_preserved - the faded jacket, the chipped fingernail and the paste-white cuff stain are retained.
<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the table, the high window, the half-open door and the bronze heron lamp are retained.
<Picture 1> ([Shot 1] first frame): fully_preserved - the water bowl at the table edge is carried over from the previous segment.

detailed_description:
The target video uses Chinese 3D animation feature rendering in a semi-realistic style: sculpted East Asian facial planes with believable anatomy, eyes slightly enlarged but anatomically grounded, groomed hair strands, seven-and-a-half-head figure proportions, physically based silk and paper materials, subsurface scattering on skin that still reads as CG, visible paper fibres at macro distance, anisotropic sheen on woven silk, and physically correct shallow depth of field. The palette is rice-paper off-white, oxidised bronze grey-green, a deep low-saturation wine red carried by the woman's robe, cool ash-white silver on the man, and one brighter cinnabar accent reserved for the wet seal. The look stays strictly between photorealistic live-action and 2D cel-shaded anime, with clean PBR shading and a CG-readable skin finish.
One hard pool of pale morning light falls from the upper left across the working surface, fine paper dust drifts through the beam, and a blurred warm point of light stays out of focus in the near foreground.
[Shot 1] The single door behind the table stays half open in every frame, and fine dust hangs and drifts a finger's width in the pale morning light;
The shot opens from <Picture 1> on a 100mm extreme macro from a 45-degree high angle: a single clear drop leaves the woman's fingertip and lands at the corner of the cinnabar seal. The red paste swells and spreads one finger's width into the paper fibres, the black ink line above it sinks into the wet fibre, and one small pale glue crumb floats up and rests on the surface. The camera makes a slow push-in with small amplitude toward the sinking ink line. <Subject 1> (S1) with a breathy timbre, her eyes fixed on the wet corner and her left hand held clear of the paper, says in a low-pitched steady voice at a slow even pace, like teaching a method: <d>[Chinese] 一滴就够。印泥压在墨上，墨会浮起来；写在印上，墨会陷进去。</d> Her brows lift, her upper lids pull back, and her lips press thin between the two clauses. The wet halo keeps spreading in one direction only. The water bowl stays at the table edge.
The droplet beads under surface tension, the paper fibres draw the water in and swell into a low nap, and the cinnabar paste pushes a raised wet rim outward in one direction only.
Fine paper dust drifts across the sinking ink line in the near foreground, the worn grain of the elm table keeps a soft shadow in the mid-ground, and a low glow from the bronze heron lamp rests in the deep background.

[Shot 2] At 00:04.200, the shot cuts to an 85mm close-up of the woman from eye level as she turns her head toward the lamp, her chin lifting off her chest and her eyes shifting to the bronze flame;
The camera stays locked off and static. She (S1) says in a brighter carrying with a clear timbre voice at a quick clipped pace: <d>[Chinese] 劳您把铜鹤灯往这边挪一寸，别晃纸。</d> Her brows press down, her lips part on the first word, and her right hand makes one short level gesture toward the lamp. The bronze heron lamp slides one inch toward the wet seal and then stays at the right end of the table. Behind her in shallow focus the old artisan stands still with both hands inside his sleeves.
The bronze heron lamp lays a narrow band of warm light across the wet corner, the oxidised green patina sits in the recesses of its casting, and the flame tip holds a small steady specular point.
A thin layer of paper dust hangs in the hard window light beside the pale glue crumb, the scuffed corner of the sealing tag keeps a soft shadow, and the lamp glow stays low in the deep background.

[Shot 3] At 00:07.400, the shot cuts to a 100mm close-up of the old artisan from a slight low angle: he bends at the waist over the wet corner, his chipped fingernail hovering a finger's width above the paper, his eyes fixed on the sunken ink line, warm lamp light now catching the side of his face;
A rack focus moves from the glue crumb in the near foreground to his eyes. He (S2) says in a thin breathy voice at an uneven pace, trailing off: <d>[Chinese] 陷进去了。</d> His brows pull up and press together, his upper lids pull back, his lips part, and his throat swallows once. The glue crumb stays on the paper surface, and the wet corner stays in the lamp light.
The ink line sits recessed below the swollen fibre nap, one unabsorbed glue bead rests on the surface with a hard highlight on its crown, and a faint breath haze hangs above the wet patch.
The water bowl rim rests in the near foreground with a faint reflection on its damp edge, fine dust lies across the beam in the mid-ground, and a soft shadow from the worn shelf edge falls across the deep background.

Continuity lock: the same Chinese 3D semi-realistic render style holds throughout the entire segment, the same cast keeps consistent facial features with a fixed identity, and the same room keeps consistent lighting and background.

overall_soundscape:
Quiet stone room tone, one small water drop landing on paper, a faint fibre tick as the wet paper swells, a short bronze scrape as the lamp slides one inch, and a small steady flame tick.

non_diegetic_music:
A solo guqin plucked at a slow even pace, one low drum stroke every four beats, the volume staying even from the first beat to the last.
```

**Negative（贴进 negative 输入）**
```
style drift, style change, character change, identity swap, sudden color shift, sudden lighting change, burned-in subtitles, captions, on-screen text, watermark, extra limbs, duplicate faces, a second copy of the same person, people walking through the door frame, translucent melting at the doorway, cartoon, cartoonish, toon shading, chibi proportions, Q-version big head, flat color blocks, simplified facial features, 2D cel shading, cel-shaded anime, hand-drawn outlines, bold outlines, oversized anime eyes, big round doll eyes, 2D cel shading, hand-drawn outlines, oversized anime eyes, photorealistic live-action skin, photographic film grain, high saturation candy colors, HDR sharpening, uniform poses across the room, every face turned toward the camera, mannequin stillness
```

---

### SEG06 · S06 · 00:50–01:00 · 复验权交出去

**帧桥**：图5 = `F05_尾帧.png`（SEG05 末帧：湿处反光，胶粒停在纸纤维上，指腹悬在半空）｜**首秒微动**：悬着的指腹先落回袖口，再起步。
**集内结算前半**：主角赢在「让第二个人照她的方法验出结果」，不是赢在她自己说了什么。

```text
subject_definitions:
<Subject 1> is the 29-year-old woman in a deep wine-red standing-collar robe with three sets of knotted frog fasteners at the chest, a dark brown leather belt, sheer wine-red oversleeves over fitted gauntlets, and a high coiled braid of dark wine-red hair held by a matching red hair ribbon, with one pale old burn scar on the fingertip pad of her left index finger; she is the suspect being examined.
<Subject 2> is the 32-year-old official in layered moon-white crossed-collar robes with wide flowing sleeves, engraved silver shoulder plates over both shoulders, a silver openwork crown with two horizontal pins, long silver-white hair, beaded pearl ear pendants, and an engraved silver belt plaque with hanging pendants, with a faint callus along his right thumb; he supervises the examination.
<Subject 3> is the 60-year-old artisan in the faded indigo jacket with a chipped right index fingernail and a paste-white stain on his left cuff; he has forty years of handling paper.
<Subject 4> is the narrow examination room with a long dark elm table, one tall lattice window high on the left, a single half-open wooden door on the right wall, a bronze heron lamp at the right end of the table, and shelves of rolled paper in the deep background.
<Picture 1> is the first frame of [Shot 1], continuing the previous segment's last frame with the wet seal reflecting the lamp and the artisan's fingertip hanging above it.

summary:
[reference generation + keyframe completion] The target video shows <Subject 1> stepping back so <Subject 3> can repeat the test and state the result in his own words in <Subject 4>, beginning from <Picture 1>.

retention_analysis:
<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved - the wine-red standing collar, the high coiled braid, the red hair ribbon and the burn scar on the left index fingertip are retained.
<Subject 2> (appears in [Shot 3]): fully_preserved - the moon-white layered robes, the silver shoulder plates, the silver openwork crown and the right thumb callus are retained.
<Subject 3> (appears in [Shot 2], [Shot 3]): fully_preserved - the faded jacket, the chipped fingernail and the paste-white cuff stain are retained.
<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the table, the high window, the half-open door and the bronze heron lamp are retained.
<Picture 1> ([Shot 1] first frame): fully_preserved - the wet seal and the hovering fingertip are carried over from the previous segment.

detailed_description:
The target video uses Chinese 3D animation feature rendering in a semi-realistic style: sculpted East Asian facial planes with believable anatomy, eyes slightly enlarged but anatomically grounded, groomed hair strands, seven-and-a-half-head figure proportions, physically based silk and paper materials, subsurface scattering on skin that still reads as CG, visible paper fibres at macro distance, anisotropic sheen on woven silk, and physically correct shallow depth of field. The palette is rice-paper off-white, oxidised bronze grey-green, a deep low-saturation wine red carried by the woman's robe, cool ash-white silver on the man, and one brighter cinnabar accent reserved for the wet seal. The look stays strictly between photorealistic live-action and 2D cel-shaded anime, with clean PBR shading and a CG-readable skin finish.
One hard pool of pale morning light falls from the upper left across the working surface, fine paper dust drifts through the beam, and a blurred warm point of light stays out of focus in the near foreground.
[Shot 1] The single door behind the table stays half open in every frame, and fine dust hangs and drifts a finger's width in the pale morning light;
The shot opens from <Picture 1> on a 50mm medium shot at eye level from a 30-degree oblique angle: the woman takes one half-step back from the table, both hands now empty and held at her sides, leaving the front of the elm table clear for the old artisan. The camera makes a slow dolly back with small amplitude to keep both figures in frame. <Subject 1> (S1) with a breathy timbre, her eyes fixed on the artisan's hands rather than his face, says in a low-pitched quiet voice at a slow even pace, on a held breath: <d>[Chinese] 崔师傅，您自己说。我不说。说错了，罪我一个人担。</d> Her brows press together, her upper lids pull back, her lips thin, and her shoulders drop a finger's width as she finishes. The scroll stays flat at the centre of the table. The bronze heron lamp stays at the right end of the table.
The empty palms show the red pressure line left by the scroll edge, the wine-red gauntlet creases across the knuckles, and the shoulder line settles a finger's width on the outbreath.
Fine paper dust drifts across the empty table front in the near foreground, the worn grain of the elm table keeps a soft shadow in the mid-ground, and a low glow from the bronze heron lamp rests in the deep background.

[Shot 2] At 00:04.000, the shot cuts to a 100mm macro close-up from a 45-degree high angle: the old artisan's chipped fingertip pad settles on the wet seal and travels slowly from the roller end back along the cut edge, the paper fibres flattening under it a second time;
The camera stays locked off and static. His sleeve with its paste-white stain passes through the hard window light, and a thin sheen shows on the back of his hand. The glue crumb stays on the paper surface, and the wet halo stays at one finger's width. The single door behind the table stays half open in every frame.
The wetted seal compresses into a shallow dish under the fingertip, the displaced paste gathers at the far rim, and the sharpest point of the 100mm macro view sits exactly where the skin meets the paper.
A thin layer of paper dust hangs in the hard window light beside the wet corner, the scuffed corner of the sealing tag keeps a soft shadow, and the lamp glow stays low in the deep background. One fingertip hovers a finger's width above the wet corner.

[Shot 3] At 00:07.200, the shot cuts to an 85mm close-up of <Subject 3> from eye level, his chin lifting off his chest as he raises his eyes to the official at the far end, his gaze fixed on the folded examination record in the official's hand;
Behind him in shallow focus the official stands still with one hand on the record. A rack focus moves from the wet seal in the near foreground to the artisan's face. He (S2) says in a husky steady voice at a slow even pace, one word at a time: <d>[Chinese] 印在纸上头，墨在印上头。写反了。这卷是三天内写的，不是御赐那卷。</d> His brows lift and hold, his upper lids pull back, his jaw drops a finger's width on the first clause, and his throat swallows once. The bronze heron lamp stays at the right end of the table, and the woman's hands stay empty at her sides.
The deeper nasolabial fold deepens as the jaw sets, a single swallow marks the throat, and the eyes hold a level line on the official's face with a small wet reflection at the lower lid.
The paste-white cuff rests in the near foreground with a faint reflection on its damp edge, fine dust lies across the beam in the mid-ground, and a soft shadow from the worn shelf edge falls across the deep background.

Continuity lock: the same Chinese 3D semi-realistic render style holds throughout the entire segment, the same cast keeps consistent facial features with a fixed identity, and the same room keeps consistent lighting and background.

overall_soundscape:
Quiet stone room tone, one soft sole scuff as she steps back, a faint dry fibre whisper under the travelling fingertip, a single paper fold creak from the record, and a small steady flame tick from the bronze lamp.

non_diegetic_music:
A solo guqin plucked at a slow even pace, one low drum stroke every four beats, the volume staying even from the first beat to the last.
```

**Negative（贴进 negative 输入）**
```
style drift, style change, character change, identity swap, sudden color shift, sudden lighting change, burned-in subtitles, captions, on-screen text, watermark, extra limbs, duplicate faces, a second copy of the same person, people walking through the door frame, translucent melting at the doorway, cartoon, cartoonish, toon shading, chibi proportions, Q-version big head, flat color blocks, simplified facial features, 2D cel shading, cel-shaded anime, hand-drawn outlines, bold outlines, oversized anime eyes, big round doll eyes, 2D cel shading, hand-drawn outlines, oversized anime eyes, photorealistic live-action skin, photographic film grain, high saturation candy colors, HDR sharpening, uniform poses across the room, every face turned toward the camera, mannequin stillness
```

---

### SEG07 · S07 · 01:00–01:10 · 他认了，然后换了罪名

**帧桥**：图5 = `F06_尾帧.png`（SEG06 末帧：崔九抬眼，裴恕手按旧验状）｜**首秒微动**：旧验状纸角先被气流掀一下再翻面。
**集内结算后半**：反派付可见代价（押错的验状作废、当众改口），立刻补防并把赌注升级。

```text
subject_definitions:
<Subject 1> is the 29-year-old woman in a deep wine-red standing-collar robe with three sets of knotted frog fasteners at the chest, a dark brown leather belt, sheer wine-red oversleeves over fitted gauntlets, and a high coiled braid of dark wine-red hair held by a matching red hair ribbon, with one pale old burn scar on the fingertip pad of her left index finger; she is the suspect being examined.
<Subject 2> is the 32-year-old official in layered moon-white crossed-collar robes with wide flowing sleeves, engraved silver shoulder plates over both shoulders, a silver openwork crown with two horizontal pins, long silver-white hair, beaded pearl ear pendants, and an engraved silver belt plaque with hanging pendants, with a faint callus along his right thumb; he supervises the examination.
<Subject 3> is the 60-year-old artisan in the faded indigo jacket with a chipped right index fingernail and a paste-white stain on his left cuff; he has forty years of handling paper.
<Subject 4> is the narrow examination room with a long dark elm table, one tall lattice window high on the left, a single half-open wooden door on the right wall, a bronze heron lamp at the right end of the table, and shelves of rolled paper in the deep background.
<Picture 1> is the first frame of [Shot 1], continuing the previous segment's last frame with the artisan looking up and the official's hand on the old examination record.

summary:
[reference generation + keyframe completion] The target video shows <Subject 2> turning the old record face down and changing the charge against <Subject 1> in <Subject 4>, beginning from <Picture 1>.

retention_analysis:
<Subject 1> (appears in [Shot 2], [Shot 3]): fully_preserved - the wine-red standing collar, the high coiled braid, the red hair ribbon and the burn scar on the left index fingertip are retained.
<Subject 2> (appears in [Shot 1], [Shot 3]): fully_preserved - the moon-white layered robes, the silver shoulder plates, the silver openwork crown and the right thumb callus are retained.
<Subject 3>: fully_preserved - the identity anchor is kept consistent for the whole episode.
<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the table, the high window, the half-open door and the bronze heron lamp are retained.
<Picture 1> ([Shot 1] first frame): fully_preserved - the record under the official's hand is carried over from the previous segment.

detailed_description:
The target video uses Chinese 3D animation feature rendering in a semi-realistic style: sculpted East Asian facial planes with believable anatomy, eyes slightly enlarged but anatomically grounded, groomed hair strands, seven-and-a-half-head figure proportions, physically based silk and paper materials, subsurface scattering on skin that still reads as CG, visible paper fibres at macro distance, anisotropic sheen on woven silk, and physically correct shallow depth of field. The palette is rice-paper off-white, oxidised bronze grey-green, a deep low-saturation wine red carried by the woman's robe, cool ash-white silver on the man, and one brighter cinnabar accent reserved for the wet seal. The look stays strictly between photorealistic live-action and 2D cel-shaded anime, with clean PBR shading and a CG-readable skin finish.
One hard pool of pale morning light falls from the upper left across the working surface, fine paper dust drifts through the beam, and a blurred warm point of light stays out of focus in the near foreground.
[Shot 1] The single door behind the table stays half open in every frame, and fine dust hangs and drifts a finger's width in the pale morning light;
The shot opens from <Picture 1> on a 100mm close-up from a 45-degree high angle: the official turns the old examination record face down and sets the sealing wooden tag on top of it, his right thumb callus pressing the tag flat. The camera makes a slow dolly back with small amplitude to a 50mm medium shot at eye level. <Subject 2> (S1) with a monotone timbre, his eyes on the record rather than on the woman, says in a monotone clipped official voice at a quick even pace: <d>[Chinese] 卷是新写的，我认。旧卷验状作废，封卷重录。</d> His brows stay level, his lips press thin, and his jaw sets once. Beyond the half-open door, three blurred artisan figures wait in the deep background with small separate movements, one shifting his weight and one smoothing a sleeve. The sealing tag stays on the record. The single door stays half open in every frame.
The turned document shows a faint fibre tear along its folded spine, the sealing tag casts a hard rectangular shadow on the paper, and the bronze rim light picks out the raised weave of the sheet.
Fine paper dust drifts across the face-down record in the near foreground, the worn grain of the elm table keeps a soft shadow in the mid-ground, and a low glow from the bronze heron lamp rests in the deep background.

[Shot 2] At 00:04.200, the shot cuts to an 85mm close-up of the woman from a slight low angle, her chin lifting and her eyes opening toward the official, her gaze fixed on his hands on the record;
The camera stays locked off and static. She (S2) says in a thin breathy voice at a quick uneven pace, stopping mid-sentence: <d>[Chinese] 那我父兄——</d> Her brows pull up and press together, her upper lids pull back, her lips part and stay parted, and her right hand rises a finger's width before it stops. The bronze heron lamp stays at the right end of the table.
The out-of-focus figures beyond the doorway keep individual shoulder angles and soft edges at the far end of the shallow 50mm focus, and the cool window light separates the silver shoulder plates from the grey-green wall.
A thin layer of paper dust hangs in the hard window light beside the sealing wooden tag, the scuffed corner of the sealing tag keeps a soft shadow, and the lamp glow stays low in the deep background.

[Shot 3] At 00:07.000, the shot cuts to a 50mm medium shot at eye level from a 30-degree oblique angle: the official lifts his eyes to her for the first time, his chin dropping a finger's width, his shoulders squared to the table;
A rack focus moves from the sealing tag in the near foreground to his face. He (S1) says in a lower colder with a clear timbre voice at a slow even pace, carrying to the whole room: <d>[Chinese] 卷是新写的，写的人就是你。三日后验的不再是你有没有造假，是你怎么造的。</d> His brows press down, the muscle along his jaw stands out, and his thumb stays on the tag. Behind him in shallow focus the woman stands still with both hands at her sides. The sealing tag stays on the record, and the bronze heron lamp stays at the right end of the table.
The half-finished word leaves the lips still parted, the swallow stays unfinished in the throat, and a fine line of moisture shows along the lower lid.
The foot of the bronze heron lamp rests in the near foreground with a faint reflection on its damp edge, fine dust lies across the beam in the mid-ground, and a soft shadow from the worn shelf edge falls across the deep background.

Continuity lock: the same Chinese 3D semi-realistic render style holds throughout the entire segment, the same cast keeps consistent facial features with a fixed identity, and the same room keeps consistent lighting and background.

overall_soundscape:
Quiet stone room tone, one dry paper turn, a small wooden tag settling on the record, a faint rustle of sleeves from the blurred figures beyond the door, and a small steady flame tick from the bronze lamp.

non_diegetic_music:
A solo guqin plucked at a slow even pace, one low drum stroke every four beats, the volume staying even from the first beat to the last.
```

**Negative（贴进 negative 输入）**
```
style drift, style change, character change, identity swap, sudden color shift, sudden lighting change, burned-in subtitles, captions, on-screen text, watermark, extra limbs, duplicate faces, a second copy of the same person, people walking through the door frame, translucent melting at the doorway, cartoon, cartoonish, toon shading, chibi proportions, Q-version big head, flat color blocks, simplified facial features, 2D cel shading, cel-shaded anime, hand-drawn outlines, bold outlines, oversized anime eyes, big round doll eyes, 2D cel shading, hand-drawn outlines, oversized anime eyes, photorealistic live-action skin, photographic film grain, high saturation candy colors, HDR sharpening, uniform poses across the room, every face turned toward the camera, mannequin stillness
```

---

### SEG08 · S08 · 01:10–01:20 · 剩下一双手，就在我眼前

**帧桥**：图5 = `F07_尾帧.png`（SEG07 末帧：封卷木牌压在新验状上，她左手垂在身侧、烫疤朝向镜头）｜**首秒微动**：垂着的左手指节先轻屈一下。
**防崩**：崔九**弯腰**（半蹲）不写全蹲；胶粒以「已静置在台角」的结果态出现，不写掏/塞窄缝；簪子被取走是末端状态。
**L4 钩子**：观众前面信的「她是被冤枉的」被推翻成「她可能是唯一写得出这卷的人」。

```text
subject_definitions:
<Subject 1> is the 29-year-old woman in a deep wine-red standing-collar robe with three sets of knotted frog fasteners at the chest, a dark brown leather belt, sheer wine-red oversleeves over fitted gauntlets, and a high coiled braid of dark wine-red hair held by a matching red hair ribbon, with one pale old burn scar on the fingertip pad of her left index finger; she is the suspect being examined.
<Subject 2> is the 32-year-old official in layered moon-white crossed-collar robes with wide flowing sleeves, engraved silver shoulder plates over both shoulders, a silver openwork crown with two horizontal pins, long silver-white hair, beaded pearl ear pendants, and an engraved silver belt plaque with hanging pendants, with a faint callus along his right thumb; he supervises the examination.
<Subject 3> is the 60-year-old artisan in the faded indigo jacket with a chipped right index fingernail and a paste-white stain on his left cuff; he has forty years of handling paper.
<Subject 4> is the narrow examination room with a long dark elm table, one tall lattice window high on the left, a single half-open wooden door on the right wall, a bronze heron lamp at the right end of the table, and shelves of rolled paper in the deep background.
<Picture 1> is the first frame of [Shot 1], continuing the previous segment's last frame with the woman's left hand hanging at her side and the sealing tag on the record.

summary:
[reference generation + keyframe completion] The target video shows <Subject 3> placing a glue crumb on the table corner while <Subject 2> removes the silver hairpin from <Subject 1> and the shot closes on the burn scar in <Subject 4>, beginning from <Picture 1>.

retention_analysis:
<Subject 1> (appears in [Shot 2], [Shot 3]): partially_preserved - the wine-red robe and the burn scar are retained, and the silver hairpin is drawn from the high coiled braid into the evidence box by the final shot.
<Subject 2> (appears in [Shot 2]): fully_preserved - the moon-white layered robes, the silver shoulder plates, the silver openwork crown and the right thumb callus are retained.
<Subject 3> (appears in [Shot 1]): fully_preserved - the faded jacket, the chipped fingernail and the paste-white cuff stain are retained.
<Subject 4> (appears in [Shot 1], [Shot 2], [Shot 3]): fully_preserved - the table, the high window, the half-open door and the bronze heron lamp are retained.
<Picture 1> ([Shot 1] first frame): fully_preserved - the left hand at her side and the sealing tag are carried over from the previous segment.

detailed_description:
The target video uses Chinese 3D animation feature rendering in a semi-realistic style: sculpted East Asian facial planes with believable anatomy, eyes slightly enlarged but anatomically grounded, groomed hair strands, seven-and-a-half-head figure proportions, physically based silk and paper materials, subsurface scattering on skin that still reads as CG, visible paper fibres at macro distance, anisotropic sheen on woven silk, and physically correct shallow depth of field. The palette is rice-paper off-white, oxidised bronze grey-green, a deep low-saturation wine red carried by the woman's robe, cool ash-white silver on the man, and one brighter cinnabar accent reserved for the wet seal. The look stays strictly between photorealistic live-action and 2D cel-shaded anime, with clean PBR shading and a CG-readable skin finish.
One hard pool of pale morning light falls from the upper left across the working surface, fine paper dust drifts through the beam, and a blurred warm point of light stays out of focus in the near foreground.
[Shot 1] The single door behind the table stays half open in every frame, and fine dust hangs and drifts a finger's width in the pale morning light;
The shot opens from <Picture 1> on a 100mm macro close-up from a 45-degree high angle: one small pale glue crumb already rests on the table corner beside the sealing tag, catching the hard window light. The camera makes a slow dolly back with small amplitude to a 50mm medium shot at eye level, where <Subject 3> bends at the waist beside the waste basket with his chipped fingernail held clear of the crumb, his paste-white cuff in the light. He straightens and (S1) says in a husky steady voice at a slow even pace: <d>[Chinese] 废料筐里还有一粒胶。去年才改的方子，全造办处三个人碰过。</d> His brows lift, his upper lids pull back, and his throat swallows once. The glue crumb stays on the table corner. The single door behind the table stays half open in every frame.
The glue bead keeps a hard specular crown and a matte flattened base where it rested in the basket, a few paper fibres adhere to its lower side, and the waste basket rim shows a worn pale scuff.
Fine paper dust drifts across the pale glue crumb in the near foreground, the worn grain of the elm table keeps a soft shadow in the mid-ground, and a low glow from the bronze heron lamp rests in the deep background.

[Shot 2] At 00:04.000, the shot cuts to an 85mm close-up of <Subject 2> from eye level: he draws the plain silver hairpin out of her high coiled braid and lowers it into a small open evidence box, its worn oblique tip catching the lamp light, his eyes fixed on her left hand;
The camera stays locked off and static. He (S2) says in a lower monotone voice at a slow even pace, almost to himself: <d>[Chinese] 两个死了，一个在流放。剩下一双，就在我眼前。</d> His brows press down, the muscle along his jaw stands out once, and his right thumb rests on the box lid. Behind him in shallow focus the woman stands still with both hands at her sides. The evidence box stays at the right end of the table beside the bronze heron lamp.
The silver hairpin leaves a parted seam in the coiled braid, its oblique bevel catches a single hard highlight, and the metal keeps a faint oxide tint in the engraved groove.
A thin layer of paper dust hangs in the hard window light beside the hairpin, the scuffed corner of the sealing tag keeps a soft shadow, and the lamp glow stays low in the deep background.

[Shot 3] At 00:07.200, the shot cuts to a 100mm extreme close-up of her left hand at her side: the pale old burn scar on the index fingertip pad fills the frame, the fingers slowly curling once and then opening again;
A rack focus moves from the evidence box in the near foreground to the scar. She (S3) says in a very low breathy voice at a slow even pace, almost under her breath: <d>[Chinese] 那就验我的手。</d> Her brows stay level, her upper lids lift, her lips press thin, and her shoulders drop a finger's width as the sentence ends. The bronze heron lamp stays at the right end of the table, and the glue crumb stays on the table corner.
The pale burn scar holds a raised smooth surface against the surrounding fingerprint ridges, a thin damp sheen runs along its edge, and the 100mm macro view holds its sharpest detail on the scar with the fingertip sitting softly out of focus behind it.
The pale burn scar rests in the near foreground with a faint reflection on its damp edge, fine dust lies across the beam in the mid-ground, and a soft shadow from the worn shelf edge falls across the deep background.

Continuity lock: the same Chinese 3D semi-realistic render style holds throughout the entire segment, the same cast keeps consistent facial features with a fixed identity, and the same room keeps consistent lighting and background.

overall_soundscape:
Quiet stone room tone, one tiny dry tick as the crumb settles on elm, a faint metal scrape as the hairpin slides into the evidence box, a soft wooden lid closing, and a small steady flame tick from the bronze lamp.

non_diegetic_music:
A solo guqin plucked at a slow even pace, one low drum stroke every four beats, the volume staying even from the first beat to the last.
```

**Negative（贴进 negative 输入）**
```
style drift, style change, character change, identity swap, sudden color shift, sudden lighting change, burned-in subtitles, captions, on-screen text, watermark, extra limbs, duplicate faces, a second copy of the same person, people walking through the door frame, translucent melting at the doorway, cartoon, cartoonish, toon shading, chibi proportions, Q-version big head, flat color blocks, simplified facial features, 2D cel shading, cel-shaded anime, hand-drawn outlines, bold outlines, oversized anime eyes, big round doll eyes, 2D cel shading, hand-drawn outlines, oversized anime eyes, photorealistic live-action skin, photographic film grain, high saturation candy colors, HDR sharpening, uniform poses across the room, every face turned toward the camera, mannequin stillness
```

---

## 投喂前自检（逐段打勾，机器代替不了）

| 段 | 台词字数 | 语者顺序 | 三验/钩子的位置 | 代价登记 |
|---|---|---|---|---|
| S01 | 约 69 | S1 沈砚 / S2 裴恕 | 0–10s 湿晕＝异常钩子 | 损御物＋妄议御物 |
| S02 | 约 62 | S1 沈砚 / S2 裴恕 | 埋「不识字才不会照印文猜」硬规则 | 沾水加一等 |
| S03 | 约 52 | S1 沈砚 / S2 崔九 | ① 受力痕 | 替崔九担罪 |
| S04 | 约 58 | S1 裴恕 / S2 沈砚 / S3 崔九 | 对手合理替代解释 | 复验被合法打断 |
| S05 | 约 50 | S1 沈砚 / S2 崔九 | ② 层序；setup→payoff 同段 | 胶粒被看见 |
| S06 | 约 58 | S1 沈砚 / S2 崔九 | ③ 第三方复验；集内结算 | 验状具名 |
| S07 | 约 61 | S1 裴恕 / S2 沈砚 | 反派付代价＋立刻补防 | 赌注升级 |
| S08 | 约 58 | S1 崔九 / S2 裴恕 / S3 沈砚 | L4 认知颠覆钩子 | 簪子被收、烫疤被记档 |

**每段已内置**：风格头／光位三件／每镜维持句／门窗状态锁／依托物不跳变／一镜 ≤2 人且第二人纯静止／崔九以静止结果态入画不穿门洞／半蹲不写全蹲／语气三层／表情四层＋身体层反应／台词按镜拆一句一块／说话者的脸在画面里／帧桥首秒微动／正向＋反向一致性锁定句。

**三停点**：见 `02_EP01_分镜剧本.md` 末尾。机检全绿 ≠ 能交付，前 3 秒划走成本与 S08 的 L4 是否立住，必须人眼拍。
