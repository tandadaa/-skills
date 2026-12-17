#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skeleton_guard.py — H3 投喂稿 10 铁律检测器（镜头级细节门禁）

按 R1 前因后果 / R2 动作·对白·语气·站位·镜头说明(含运镜决策表) / R3 下一步+动机 /
   R4 画面丰富(含画面六层密度) / R5 人物真实感·情绪逻辑·反AI感 / R6 镜头链·逻辑轨 /
   R7 节奏·爽点·钩子 / R8 爆款流量 / R9 群像景深构图 /
   R10 音频清晰·广播处理 / R11 全局剧情链 / R12 群像反应匹配事件阶段 / R13 空间连续性·走位锁定 /
   R14 制作规格·去小作坊 / R15 动作去棉花感·节拍闭环·受击 / R16 构图与景别纪律·权力几何·群戏 逐条报红黄。
   R15/R16 吸收自 ai-director-craft/references/动作戏_去棉花感.md、电影画面六层.md、运镜自动调用规范.md
   及已关包 short-drama-director/references/blocking-direction.md、camera-specs-15rules.md 的实操规范。
用法:  python3 skeleton_guard.py <script.md>
退出码: 0=0红0黄通过   1=有红或黄   2=用法错误

启发式门禁，非完美检测器；红项必须修，黄项建议修。
"""
import sys, re, os

RED, YELLOW = [], []

def add_red(s): RED.append(s)
def add_yellow(s): YELLOW.append(s)
def count_han(s): return len(re.findall(r'[\u4e00-\u9fff]', s))

# 画幅（项目专用）：'9:16' 竖屏（默认，短视频完播率）| '16:9' 横屏（电影感）
# 两个都接受；仅当两种画幅都未声明时才提示，避免横屏项目被误杀。
ASPECT = '9:16'
ASPECT_OK = ['9:16', '16:9']

# 动机词（中英双语）
MOTIVE = ['为什么', '为了', '因为', '目的', '奉命', '受命', '接', '找', '处理', '取', '送',
          '护送', '撤离', '调查', '任务', '去', '打算', '需要', '必须',
          'flee', 'escape', 'deliver', 'protect', 'because', 'mission', 'hand', 'board', 'avoid']
# 地点/事件词（触发"前因"要求）
EVENT_LOC = ['机场', '车站', '医院', '地铁', '家中', '家里', '门口', '巷', '楼', '隧道', '站台', '通道',
             'station', 'subway', 'platform', 'tunnel', 'train car', 'carriage', 'street']
EVENT_MEET = ['遇到', '遇见', '碰见', '撞见', '看见', '发现', '蚀者',
              'meets', 'encounters', 'runs into', 'run into', 'bumps into', 'bump into', 'spots']
# 摘要式跳接
SUMMARY_MARKERS = ['然后', '接着', '之后', '最后', '就这样', '后来', '随后', '转眼']
# 动作方式词（中英双语）
ACTION_VERB = ['攥', '扶', '拽', '推', '蹲', '站', '走', '跑', '转', '盯', '看', '摸', '掏', '举',
               '挡', '扑', '倒', '踉跄', '俯', '侧', '靠', '扣', '抵', '锁', '贴', '探', '缩',
               'clench', 'grip', 'pull', 'push', 'lean', 'shield', 'lower', 'tug', 'shift', 'turn',
               'blink', 'curl', 'press', 'slide', 'step', 'guide', 'crouch', 'reach', 'grab']
# 语气词（中英双语）
TONE = ['压低声音', '低声', '吼', '喊', '颤', '冷', '急', '嗤', '笑', '咬', '嘶', '喃喃', '厉声',
        '轻声', '哽', '喘', '哑', 'lowers his voice', 'whisper', 'shout', 'flat', 'cold',
        'urgent', 'forced', 'cheerful', 'light tone', 'snaps', 'mutters', 'breathes']
# 角度站位词（中英双语）
ANGLE = ['eye-line', 'eye contact', '侧身', '正对', '俯', '仰', '机位', '站位', '背对', '贴近',
         '隔开', '前景', '中景', '近景', '特写', '9:16', '16:9', '框', 'side angle', 'front', 'top-down',
         'over shoulder', 'foreground', 'close-up', 'medium', 'profile']
# 镜头说明：景别（中英双语）
SHOT_SIZE = ['远景', '全景', '中景', '近景', '特写', '大特写', '过肩', '主观', 'POV', '中近景',
             'CLOSE-UP', 'CU', 'MEDIUM', 'MS', 'WIDE', 'EXTREME CLOSE', 'ECU', 'OVER SHOULDER', 'OS']
# 镜头说明：运镜/机位运动（中英双语）
CAM_MOVE = ['推', '拉', '摇', '移', '跟', '手持', '固定', '升降', '环绕', '缓推', '急推', '平摇', '横移',
            'handheld', 'push', 'pull', 'pan', 'track', 'dolly', 'fixed', 'steady', 'slow push', 'whip', 'crane',
            'static', 'locked-off', 'rack focus', 'over-the-shoulder', 'low-angle', 'slow push-in', 'arc shot',
            'high-angle', 'orbit']
# 下一步词
NEXT = ['接下来', '准备', '打算', '要去', '随后去', '下一步', '于是', '便', '先去', '再', '拐进', '发车',
        'next', 'move to', 'head to', 'then', 'plan to']
# 感官可视元素（中英双语）
VISUAL = ['光', '影', '血', '烟', '手', '眼', '脸', '灯', '尘', '雾', '风', '汗', '包', '钥匙',
          '闸', '门', '窗', '墙', '地', '冷', '暗', '红', '绿',
          'light', 'shadow', 'blood', 'smoke', 'hand', 'eye', 'face', 'lamp', 'dust', 'fog',
          'wind', 'sweat', 'door', 'window', 'wall', 'floor', 'cold', 'dark', 'red', 'green',
          'tile', 'reflection', 'gaze', 'chest', 'jaw']

# R4 画面六层（电影画面六层.md 吸收）：介质 / 空间层次 / 磨损杂物
MEDIUM = ['尘', '汽', '烟', '水', '雾', '蒸汽', '白气', '雨痕', '反射', 'dust', 'steam', 'breath',
          'fog', 'mist', 'vapor', 'reflection', 'rain', 'condensation']
FORE_BACK = ['前景', '背景', '纵深', '遮挡', 'foreground', 'background', 'depth', 'occlu',
             'behind', 'in front', '景深']
WEAR_JUNK = ['磨秃', '掉漆', '翘边', '发黄', '褪色', '磨损', '脏', '污', '胶带', '车票', '水瓶',
             '塑料袋', '杂物', 'worn', 'faded', 'cracked', 'scuff', 'torn', 'stain', 'grime',
             'ticket', 'bottle', 'bag', 'scratch']

# ---------- R5 人物真实感 ----------
# 情绪/生理反应（真实人类在突发下的反应，中英双语）
EMOTION_REACT = ['怕', '慌', '怒', '怯', '颤', '犹豫', '缩', '僵', '愣', '呼吸', '咽', '咬唇',
                 '别过脸', '躲', '绷', '汗', '抿', '瞪', '惊', '恐', '怯懦', '发抖', '屏息',
                 '喉', '瞳孔', '脸色', '失神', '冷', '红眼', '攥紧', '指节',
                 'breath', 'blink', 'flinch', 'tremble', 'swallow', 'jaw', 'tense', 'pale',
                 'widened', 'shudder', 'gasp', 'freeze']
# 自主思想/算计/好恶/恶（中英双语）
AGENDA = ['算计', '试探', '隐瞒', '私心', '权衡', '假笑', '将计就计', '留一手', '顺势', '戒备',
          '冷笑', '盘算', '琢磨', '防备', '利用', '戒', '藏', '掂量', '使坏', '阴', '暗自',
          '打定主意', '悄悄', '假意',
          'calculating', 'scheme', 'hidden', 'guarded', 'wary', 'conceal', 'feign', 'plot', 'cunning']
# 突发情境触发词
SUDDEN = ['蚀者', '突', '撞见', '危险', '枪', '扑', '袭', '崩', '塌', '追',
          'zombie', 'infected', 'rifle', 'gunshot', 'muzzle', 'pounce', 'lunges', 'attacks', 'danger']

# R15 动作去棉花感（动作戏_去棉花感.md 吸收）
ACTION_COMBAT = ['扑', '咬', '打', '拳', '踢', '击', '砍', '劈', '剑', '刀', '腿', '挥', '撞', '砸',
                 'kick', 'punch', 'hit', 'strike', 'sword', 'blade', 'fight', 'slash', 'chop',
                 'lunge', 'swing', 'attack']
ACTION_DENSITY = ['follow through', 'recoil', 'impact', 'contact', '余波', '受力', '急停',
                  'stops dead', 'without pausing', 'pose is never held', 'hips rotate',
                  'wrist snaps', 'force travels']
ACTION_FREEZE = ['stops dead', 'stop dead', 'freeze', 'locked', 'holds still', '凝固', '定住', '定格', '锁死']
# R16 构图与景别纪律（camera-specs-15rules / 电影画面六层 吸收）
MID_SHOT = ['中景', 'medium shot', 'mid shot']
SIDE_90 = ['90°', '90度', '正侧', '正侧面', 'side-on', 'side on', 'profile shot']
# 生硬/站定凝视（项目铁律禁止）
STIFF = ['站定', '凝视', '呆看', '呆立', '伫立', '木然', '无动于衷']
# 逻辑轨：结果动作 vs 前置原因（先倒后扶）
LOGIC_EFFECT = ['扶', '救', '护', '搀', '拉起', '接住', '挡', '背起', '托住',
                'shield', 'shields', 'save', 'saves', 'pull up', 'catch', 'catches',
                'support', 'carry', 'block', 'holds up']
LOGIC_CAUSE = ['倒', '伤', '危', '跌', '坠', '扑', '撞', '滑', '跪', '瘫', '蚀', '袭', '崩', '栽',
               'falls', 'fall', 'collapse', 'wound', 'wounded', 'stumble', 'stumbles', 'drop', 'drops',
               'pounce', 'pounces', 'lunge', 'lunges', 'strike', 'strikes', 'slam', 'bite', 'bitten',
               'attacks', 'sag', 'crumple', 'crisis', 'danger', 'threat']

# ---------- R4 静态持物鬼畜 / R5 同框微动作 ----------
# 反复揣/摆弄（鬼畜动作，红）
FIDGET_LOOP = [r'put .{0,20} in (and|or) out', r'in (and|or) out of', r'fidget', r'来回', r'反复揣', r'揣进掏出', r'反复塞']
# 持物动词 + 地点（模型会把动词当反复执行，黄）
OBJ_HOLD_VERB = ['clench', 'clenches', 'grip', 'grips', 'hold', 'holds', 'shove', 'stuff',
                 'press', '搁在', '压在', '抵住', '揣', '塞', '攥', '握']
OBJ_LOC = ['pocket', 'thigh', 'chest', 'waist', '兜', '腿侧', '胸口', '腰', '怀里']
# 微动作生命感（同框人物防人偶）
MICRO_LIFE = ['呼吸', '眨眼', 'blink', 'breath', '踉跄', '重心', '飘移', '视线', 'shift', 'weight',
              '蜷', '攥紧', '吞咽', '别过脸', '喉头', '屏息', 'tug', 'jaw', '肩绷', '微动',
              'rise and fall', 'tugs', 'shifts', 'breathing']
# 同框第二人指示
COFRAME = ['at his side', 'at her side', 'beside', 'next to', '一旁', '旁边', '身边', '并肩', '身旁', '靠在']

# ---------- R7 节奏·爽点·钩子 ----------
# 张力/看点信号（威胁/突袭/对峙/抉择/反转/情绪爆发/视觉冲击）
TENSION = ['威胁', '逼近', '突袭', '扑', '袭', '对峙', '抉择', '反转', '暴露', '背叛', '爆发', '危急',
           '悬念', '惊', '崩', '塌', '追', '危险', '冲突', '怒', '吼', '血',
           'threat', 'lurk', 'ambush', 'approach', 'charge', 'clash', 'choice', 'betray',
           'expose', 'erupt', 'crisis', 'tension', 'hook', 'cliffhanger', 'unresolved',
           'creep', 'looming', 'snarl', 'panic', 'confront']
# 纯过场走位（无信息空镜，黄提示砍）
PAD_WALK = ['走去', '行走', '赶路', '沿', '路', '步行', '往里走', '走过去', '穿过', 'walk', 'march',
            'stroll', 'head down', 'make his way', 'along the']
# 段尾悬念钩子信号
HOOK = ['?', '？', '未', '是否', '不知', '逼近', '远处', '声响', '下一步', '还没', '仍', '究竟',
        'unresolved', 'what', 'whether', 'still', 'not yet', 'lurking', 'approaching', 'echoes']
# 信息差钩子信号（观众知、角色不知；豁免"缺看点"黄）
INFO_GAP = ['观众', '镜头先', '只有镜头', '无人察觉', '没人发现', '尚不知', '却不知', '浑然不觉',
            '浑然不知', ' unaware', 'oblivious', 'unsuspecting', 'only the camera', 'unseen by',
            'not noticed', 'ignorant', 'blind to', 'still asleep to', '异常', '异样']
# ---------- R8 爆款流量 ----------
# 强人设标签（观众秒记，黄提示缺标签）
TAG = ['懦', '狠', '怂', '霸', '冷酷', '护女', '护犊', '逃', '算计', '作死', '贪婪', '作精',
       '狠人', '懦夫', '怂包', '疯', '痴', '憨', '毒', '腹黑', 'coward', 'ruthless', 'schemer',
       'tyrant', 'flee', 'obsessed', 'cunning']
# 完播升级/下一个更狠（段尾钩子）
ESCAL = ['更狠', '逼近', '即将', '马上', '骤', '裂', '扑来', '升级', '闻', '气味', '突变', '加剧',
         '下一个', '再狠', 'looming', 'closer', 'about to', 'next threat', 'escalat', 'worse']
# 精彩维度1：威胁必须擦过/指向主角（非孤立路人），否则惊吓≠精彩
THREAT_PROTAG = ['擦过', '抓向', '伸向', '探向', '指向他', '伸向他', '勾了', '勾向', '险些', '差点',
                 '擦肩', '差一步', '迈过', '脚尖', '鞋尖', '脚后跟', 'grazes', 'reaches for him',
                 'almost touches', 'brushes his', 'claw at his', 'toward his foot']
# 精彩维度2：共情锤（让观众对主角产生爱/恨/疼之一），否则人设立不住留不住
EMPATHY = ['躲开他的手', '避开', '偏头避开', '不敢看', '缩', '红绳', '去年', '三年前', '失约', '牌桌',
           '喉头滚', '手僵', '攥紧他', '抚', '心疼', '愧', '躲', '别过脸', 'flinch', 'avoids his touch',
           'wrist band', 'last year', 'three years', 'broken promise', 'throat', 'hesitates']
# 精彩维度3：计时炸弹写进画面（不上这趟就完蛋），否则紧迫感不足
TICKING = ['末班车', '最后', '今晚', '倒计时', '再不走', '赶不上', '追', '车灯扫', '广播', '开出前',
           'last train', "tonight's", 'countdown', 'before it leaves', 'chasing', 'headlights',
           'no other', 'final']
# R9 群像与景深构图：视频不能只有主角孤帧，公开场景须交代环境与人群
# 公开场景类型（这些场景才需群像；私密2人戏不强制）
SCENE_PUBLIC = ['站台', '月台', '车厢', '车站', '街道', '广场', '大厅', '集市', '商场', '地铁',
                '候车', '站', '街头', 'platform', 'train car', 'station', 'street', 'square', 'hall']
# 群演/路人/人群
CROWD = ['路人', '群演', '乘客', '人群', '站台人', '车厢满', '满座', '旅客', '围观', '行人', '通勤',
         'background crowd', 'commuters', 'passersby', 'other passengers', 'full car', 'crowd',
         '人群', '站务', '旅客']
# 景深/虚影拍法（主角清晰+背景虚化）
DEPTH_BOK = ['虚影', '浅景深', '景深', '虚化', '柔焦', 'bokeh', 'soft focus', '背景虚', 'blur',
             'defocus', 'shallow depth', 'out of focus', 'blurred background']
# 远景/全景建立镜头（交代环境规模）
WIDE = ['远景', '全景', '大全景', 'establishing', 'wide shot', 'wide', '大广']
# R10 音频清晰·广播处理：广播/喇叭播报须吐字清晰 + 叠克制喇叭刺啦声
BROADCAST = ['广播', '喇叭', '播报', '车站广播', '公共广播', 'PA', 'announcement',
             'station voice', 'loudspeaker', 'platform broadcast', 'public address',
             'speaker blares', 'broadcast', 'paging']
AUDIO_CLEAR = ['吐字清晰', '清晰', '可懂', 'intelligible', 'clear speech', 'enunciat',
               'crisp', 'audible', '听得清', 'clearly spoken', 'articulated', 'clearly']
AUDIO_STATIC = ['刺啦', '沙沙', '电流', '杂音', 'crackle', 'static', 'hiss', 'speaker fizz',
                'PA noise', 'fuzz', 'electric', 'hum', '失真']

# ---------- R11 全局剧情链（整剧/整段：场景·人物·环境·剧情成链，不限于某一镜） ----------
# 场景环境描写词（每个新场景先写周围环境，画面落地）
SCENE_ENV = ['环境', '四周', '周遭', '周围', '车站', '站台', '车厢', '房间', '走廊', '楼道', '大厅',
             '街道', '巷', '楼梯', '门', '窗', '墙', '地', '尘', '雾', '光', '锈', '潮', '铁锈',
             'surrounding', 'environment', 'around', 'station', 'car', 'room', 'hall', 'street',
             'tunnel', 'wall', 'floor', 'dust', 'dim', 'rust', 'fog', 'corridor', 'ceiling', 'shaft']
# 冲突词（每段至少一个冲突/对峙/危机/威胁）
# 2026-11-07 补：原表只有 11 中 + 11 英，全是"双方对抗"词，漏掉「制度性威胁」这一整族。
# 实测《墨未干》SEG01：整段冲突是「三日后验不明→籍没+流放三千里」（三日死线+抄家流放），
# 只因正文写成 three-day deadline / exile 而判「整剧无冲突」红——这不是稿件没冲突，
# 是词表只认街斗、不认律条。补 4 族：时限压力 / 制度惩罚 / 强制审问 / 杀伐。
CONFLICT_WORD = ['冲突', '对峙', '争执', '危机', '威胁', '危险', '僵持', '交锋', '矛盾', '摊牌',
                 # 时限压力
                 '死线', '期限', '倒计时', '来不及', '误期',
                 # 制度惩罚（律条/门规/契约型冲突）
                 '流放', '籍没', '抄家', '问罪', '加罪', '定罪', '治罪', '罪名', '杖责', '连坐',
                 '逐出', '夺职', '罢官', '废黜', '夷族',
                 # 强制审问 / 逼迫
                 '逼问', '逼供', '审问', '盘问', '质问', '胁迫', '要挟', '施压',
                 # 杀伐
                 '处死', '斩首', '问斩', '赐死', '灭口',
                 'conflict', 'standoff', 'clash', 'crisis', 'threat', 'confrontation',
                 'showdown', 'tension', 'face-off',
                 # deadline / 时限
                 'deadline', 'countdown', 'time limit', 'out of time',
                 # 制度惩罚
                 'exile', 'exiled', 'confiscat', 'forfeit', 'punish', 'sentence', 'convict',
                 'charged with', 'found guilty', 'behead', 'executed', 'execution', 'banish',
                 # 强制审问 / 逼迫
                 'interrogat', 'coerce', 'extort', 'blackmail', 'pressured', 'under pressure',
                 ]
# 解决/化解/脱身/反制/逆转（冲突须收束且带看点，不能悬空）
RESOLVE_WORD = ['解决', '化解', '脱身', '反制', '逆转', '破局', '突围', '制服', '甩开', '逼退',
                '稳住', '逃生', '反将', '解围', '挣脱', '挡下', '击退', '拆穿',
                'resolve', 'defuse', 'escape', 'escapes', 'escaped', 'counter', 'turn the',
                'break through', 'subdue', 'survive', 'fend off', 'outwit', 'dodge',
                'shake off', 'hold off', 'overpower', 'seal off', 'shut it off', 'jams it']
# 移动/去向词（人物去某地/赶路/转场）
DIRECTION_MOVE = ['去', '往', '前往', '拐', '奔', '冲向', '走向', '赶往', '奔赴', 'head',
                  'go to', 'make for', 'toward', 'into the', 'down the', 'head to',
                  'toward the', 'off to', 'make his way']

# ---------- R12 群像反应匹配事件阶段（丧尸冲脸，群众不能还坐着玩手机） ----------
# 公共强攻击信号（丧尸已扑咬/拖人/攻击——此刻群众必须惊恐反应）
ATTACK_STRONG = ['lunges at', 'lunge at', 'pounces', 'pounced', 'bites into', 'bites down',
                 'bites her neck', 'bites his neck', 'drags her out', 'drags him out',
                 'attacks', 'tears into', 'mauls', '袭击', '撕咬',
                 '扑向', '扑了上来', '猛地扑', '咬住', '拖走', '座椅上拖出', '拖出座位']
# 人群"无视/玩手机/坐定"信号（仅信息差阶段可用；攻击阶段同段出现即矛盾）
OBLIVIOUS_CROWD = ['on his phone', 'on her phone', 'on their phones', '刷手机', '低头玩手机',
                   '低头刷', 'scrolling', 'oblivious', '浑然不觉', '浑然不知', 'unsuspecting',
                   'still seated', 'remain seated', 'sitting still', '坐着不动']

# ---------- R13 空间连续性·走位锁定（防"串车厢/无锚点穿行"） ----------
# 连续穿行 / 找座 / 走进 类松散走位（模型易生成"走一整节车厢/从另一车厢走进来"）
LOOSE_WALK = ['walk in', 'walks in', 'walk through', 'walks through', 'walk into', 'walks into',
              'walking through', 'find a seat', 'squeeze in', 'step inside', 'steps inside',
              'enter the car', 'enters the car', '穿过车厢', '走进车厢', '找座', '挤进']
# 站位锚点（停在哪/握什么/面向哪——锁定空间位置）
POS_ANCHOR = ['door', 'doors', 'strap', 'handle', 'seat', 'window', 'aisle', 'by the', 'beside',
              'at his side', 'frame left', 'frame right', 'facing', '靠', '车门', '座椅', '扶手',
              '吊环', '窗', '一侧', '末端', '面向']

# ---------- R14 制作规格·去小作坊感（画幅/光线/色调/表演） ----------
# 光线/氛围词（缺则平光小作坊）
LIGHT_ATMO = ['light', 'lights', 'shadow', 'backlight', 'backlit', 'rim', 'haze', 'fog', 'glow',
              'dim', 'dark', 'grade', 'fluorescent', 'lamp', '光', '影', '逆光', '雾', '暗',
              '冷', '暖', '灯', '薄雾']
# 微笑（恐怖/危机段忌廉价傻笑）
SMILE = ['smile', 'smiles', 'smiling', 'grin', '微笑', '笑']
TENSE_SMILE = ['forced', 'tense', 'tight', 'stiff', '勉强', '紧绷', '苦笑', 'not reach', 'doesn\'t reach',
               '强撑', '未达眼底', '僵笑', '挤']

# 统一转小写，配合上方 dd.lower()，实现中英双语大小写无关匹配
for _name in ('MOTIVE', 'EVENT_LOC', 'EVENT_MEET', 'SUMMARY_MARKERS', 'ACTION_VERB', 'TONE',
              'ANGLE', 'SHOT_SIZE', 'CAM_MOVE', 'NEXT', 'VISUAL', 'EMOTION_REACT', 'AGENDA',
              'STIFF', 'LOGIC_EFFECT', 'LOGIC_CAUSE', 'OBJ_HOLD_VERB', 'OBJ_LOC', 'MICRO_LIFE',
              'COFRAME', 'FIDGET_LOOP', 'TENSION', 'PAD_WALK', 'HOOK', 'INFO_GAP', 'TAG', 'ESCAL',
              'THREAT_PROTAG', 'EMPATHY', 'TICKING', 'SCENE_PUBLIC', 'CROWD', 'DEPTH_BOK', 'WIDE',
              'BROADCAST', 'AUDIO_CLEAR', 'AUDIO_STATIC', 'SCENE_ENV', 'CONFLICT_WORD',
              'RESOLVE_WORD', 'DIRECTION_MOVE', 'ATTACK_STRONG', 'OBLIVIOUS_CROWD',
              'LOOSE_WALK', 'POS_ANCHOR', 'LIGHT_ATMO', 'SMILE', 'TENSE_SMILE',
              'MEDIUM', 'FORE_BACK', 'WEAR_JUNK', 'ACTION_COMBAT', 'ACTION_DENSITY',
              'ACTION_FREEZE', 'MID_SHOT', 'SIDE_90'):
    _lst = globals().get(_name)
    if isinstance(_lst, list):
        globals()[_name] = [x.lower() if isinstance(x, str) else x for x in _lst]


def analyze(text):
    fields, cur = {}, None
    field_re = re.compile(
        r'^(subject_definitions|summary|retention_analysis|detailed_description|overall_soundscape|non_diegetic_music)\s*[:：]\s*(.*)$', re.I)
    for line in text.splitlines():
        m = field_re.match(line.strip())
        if m:
            cur = m.group(1).lower()
            fields.setdefault(cur, [])
            if m.group(2).strip():
                fields[cur].append(m.group(2).strip())
        elif cur is not None:
            fields[cur].append(line)

    dd = '\n'.join(fields.get('detailed_description', [])).lower()
    summ = '\n'.join(fields.get('summary', []))
    sd = '\n'.join(fields.get('subject_definitions', []))
    ret = '\n'.join(fields.get('retention_analysis', []))
    han_dd = count_han(dd)
    len_dd = len(dd.strip())
    has_dlg = '<d>[' in dd
    has_event = any(w in dd + summ for w in EVENT_LOC + EVENT_MEET)
    has_motive = any(m in dd + sd + ret for m in MOTIVE)

    # ---------- R1 前因后果 ----------
    if has_event and not has_motive:
        add_red('R1 前因后果缺失：出现在此地/遇到人，但未交代"为什么来/来干什么"（subject_definitions 或本段点明动机）')
    if re.search(r'(遇到|遇见|碰见|旁边|身边|一同|和.{0,4}一起|还有)', dd) and \
       not re.search(r'(对.{0,8}说|朝.{0,8}|问.{0,8}|向.{0,8}|陆衡|小杨|Subject|[一-龥]{2,4}(?:说|问|盯|看|倒|扶))', dd):
        add_yellow('R1 画面都有谁未点明：提及他人但未具名，需写清在场角色身份')
    if not has_dlg:
        add_red('R1 未写"说了什么"：detailed_description 无 <d>[中文对白]</d> 锁定块')
    elif not re.search(r'(对.{0,8}说|朝.{0,8}|问.{0,8}|向.{0,8}|speaks to|says to|to (her|him|xiao|lao)|asks|tells)', dd, re.I):
        add_yellow('R1 "跟谁说话"未写明：对白块需标注听话对象（对X说/朝X）')
    if not any(v in dd for v in ACTION_VERB):
        add_yellow('R1 未写"做了什么"：detailed_description 缺少可见动作描写')
    for mk in SUMMARY_MARKERS:
        if re.search(r'[。\n]\s*' + mk, dd) or dd.startswith(mk):
            add_red(f'R1 摘要式跳接「{mk}」：必须替换为可见桥接动作（先倒后扶等），禁止一句话切场景')

    # ---------- R2 动作·对白·语气·角度站位·镜头说明 ----------
    if has_dlg and not any(v in dd for v in ACTION_VERB):
        add_red('R2 缺动作细节：有对白但无"做了什么动作/动作怎么做"')
    if has_dlg and not any(t in dd for t in TONE):
        add_yellow('R2 缺说话语气：对白需标注语气（压低声音/吼/颤/冷/急…）')
    if has_dlg and not any(a in dd for a in ANGLE):
        add_yellow('R2 缺说话角度站位：需写 eye-line/站位/侧身/正对/机位等')
    if not any(s in dd for s in SHOT_SIZE):
        add_red('R2 缺镜头说明：未标注景别(特写/近景/中景/全景/远景)，AI 出片无构图依据')
    if not any(c in dd for c in CAM_MOVE):
        add_yellow('R2 缺运镜说明：未写运镜(推/拉/摇/移/跟/手持/static)，画面易静止像PPT')
    # R2 运镜决策表：滥用/均衡稀释（运镜自动调用规范.md）
    move_distinct = set(c for c in CAM_MOVE if c in dd)
    if len(move_distinct) >= 3:
        add_yellow('R2 运镜滥用(均衡稀释)：段内出现≥3种运镜关键词，应按剧情需要每镜只挂一个(运镜自动调用规范决策表)；日常/反应用 static/locked-off 不写')

    # ---------- R3 下一步 + 动机 ----------
    has_next = any(n in dd + ret for n in NEXT)
    if has_event and not has_next:
        add_yellow('R3 缺下一步：本段未交代"接下来去干什么"')
    elif has_next and not has_motive:
        add_yellow('R3 下一步缺动机：写了要去哪但没写"为什么去做这件事"')

    # ---------- R4 画面丰富 ----------
    if len_dd < 200:
        add_red(f'R4 画面贫乏：detailed_description 仅 {len_dd} 字符(中英计)，需写丰富（>=350字符）')
    elif len_dd < 350:
        add_yellow(f'R4 画面偏薄：detailed_description {len_dd} 字符，建议 >=350 字符写丰富')
    vis = sum(1 for v in VISUAL if v.lower() in dd.lower())
    if vis < 3:
        add_yellow(f'R4 感官细节少：仅 {vis} 个可视元素，需补充光/影/手/眼/血/前景等')
    if dd and len(summ.strip()) > len_dd * 1.5:
        add_red('R4 summary 长于 detailed_description：细节应下沉到 detailed_description')
    # R4 静态持物鬼畜检测
    fidget_hit = None
    for pat in FIDGET_LOOP:
        m = re.search(pat, dd, re.I)
        if m:
            pre = dd[max(0, m.start() - 25):m.start()].lower()
            if not re.search(r'\b(not|no|never|不|别|禁止|没有)\b', pre):
                fidget_hit = m.group(0)
                break
    if fidget_hit:
        add_red(f'R4 静态持物鬼畜：检测到反复揣/摆弄「{fidget_hit}」— 静态持物须写"手持不动(still)"，禁止 in and out/来回/fidget')
    elif any(v in dd.lower() for v in OBJ_HOLD_VERB) and any(l in dd.lower() for l in OBJ_LOC) \
            and not ('still' in dd.lower() or '不动' in dd or '保持' in dd):
        add_yellow('R4 静态持物用了「动词+地点」(如 clench against pocket)：模型可能反复执行该动作；改"已握在手/压在腿侧、保持不动"并补"不放入/取出、不摆弄"')
    # R4 画面六层（电影画面六层.md 吸收）：介质 / 空间层次 / 磨损杂物（仅对较充实段校验，避免短镜误报）
    if len_dd >= 300:
        if not any(w in dd for w in MEDIUM):
            add_yellow('R4 缺介质(画面六层)：无尘/汽/烟/水/反射等"让光看得见"的介质词，画面易假；每镜至少一种(呼吸白气/玻璃反射/浮尘)')
        if not any(w in dd for w in FORE_BACK):
            add_yellow('R4 缺空间层次(画面六层)：无前景/背景/纵深/遮挡词，画面易平；每镜≥2层(前景遮挡+中景主体+背景纵深)')
        if not any(w in dd for w in WEAR_JUNK):
            add_yellow('R4 缺生活痕迹(画面六层)：无磨损/杂物词(磨秃/掉漆/车票/水瓶)，画面像影棚；每镜2磨损+1杂物')

    # ---------- R5 人物真实感·情绪逻辑·反AI感 ----------
    emo = any(e in dd for e in EMOTION_REACT)
    sudden = any(s in dd for s in SUDDEN)
    if sudden and not emo:
        add_red('R5 缺真实情绪反应：突发情境下人物无害怕/恐惧/犹豫/颤等真实反应，像AI木偶')
    for st in STIFF:
        if st in dd:
            add_red(f'R5 生硬AI感：「{st}」——突发威胁下无1秒内反应，画面僵（项目铁律禁站定凝视）')
    if not any(a in dd + sd for a in AGENDA):
        add_yellow('R5 人物无自主思想/算计：纯执行任务，缺好恶/小聪明/恶，像工具人')
    if has_dlg and not emo:
        add_yellow('R5 画面生硬：有对白但缺微动作/非语言反应(吞咽/别过脸/肩绷)，易一眼假AI感')
    # R5 同框人物微动作（防人偶）
    micro = sum(1 for w in MICRO_LIFE if w in dd.lower())
    coframe = any(c in dd.lower() for c in COFRAME)
    if coframe and micro == 0:
        add_yellow('R5 同框第二人无微动作：画面有"at his side/一旁/身边"等同框人却无生命感词(呼吸/眨眼/重心/视线飘移)，配角必变人偶；给每人 micro-life')
    elif len_dd >= 200 and micro == 0:
        add_yellow('R5 画面可能缺微动作生命感：无呼吸/眨眼/重心/视线飘移等 micro-life，人物易僵；建议补 micro-life')

    # ---------- R6 镜头链 · 逻辑轨 ----------
    eff = any(e in dd for e in LOGIC_EFFECT)
    cau = any(c in dd for c in LOGIC_CAUSE)
    if eff and not cau:
        add_red('R6 逻辑轨断裂：出现"扶/护/救/挡"等结果动作却无前置"倒/伤/袭"等原因（先倒后扶），因果不成立')
    shot_marks = re.findall(r'【?\s*Shot\s*\d', dd, re.I)
    if has_event and len(shot_marks) < 2 and '镜' not in dd:
        add_yellow('R6 镜头链缺失：事件段应拆成逐镜链（按 ASPECT 画幅），保证上一镜动作被下一镜接住')

    # ---------- R15 动作去棉花感·节拍闭环·受击（动作戏_去棉花感.md 吸收） ----------
    combat = any(w in dd for w in ACTION_COMBAT)
    if combat:
        if not any(w in dd for w in ACTION_DENSITY):
            add_yellow('R15 打戏缺动作密度(棉花感风险)：有打斗/动作信号却无动力链/余波词(follow through/recoil/impact/contact/余波/受力/急停)，易匀速飘；按四段速度曲线(反向预备→动力链→接触变形→余波)写')
        freeze = any(w in dd for w in ACTION_FREEZE)
        no_antifreeze = ('without pausing' in dd) or ('pose is never held' in dd) \
                        or ('the body is always in transition' in dd)
        if freeze and not no_antifreeze:
            add_yellow('R15 定格陷阱风险：有 stops dead/定格 但缺静止禁令(without pausing / pose is never held)，实测易姿势锁死3.2s；必加写下场+静止禁令+时间锚点')
    # ---------- R16 构图与景别纪律·权力几何·群戏（camera-specs-15rules / 电影画面六层 吸收） ----------
    if any(w in dd for w in MID_SHOT) and any(w in dd for w in SIDE_90):
        add_yellow('R16 中景禁90°正侧(街机横版感)：中景/全景配90°正侧拍，改30-60°斜角建立纵深；仅近景/特写允许90°侧拍')
    if combat:
        _shot_freq = {s: dd.count(s) for s in ['特写', '近景', '中景', '中近景', '全景', '远景']}
        _heavy = [s for s, c in _shot_freq.items() if c >= 3]
        if _heavy:
            add_yellow(f'R16 景别平板：打戏段「{_heavy[0]}」出现≥3次，缺景别阶梯跃迁(极微距特写→中景位移→宏观全景→过肩定格)')

    # ---------- R7 节奏·爽点·钩子 ----------
    tension = sum(1 for t in TENSION if t in dd)
    info_gap = any(g in dd for g in INFO_GAP)
    has_conflict_dlg = has_dlg and any(w in dd for w in ['吼', '怒', '冷', 'snap', 'shout',
                                                         'cold', 'urgent', '急', '嘶', '低声', 'whisper'])
    if tension == 0 and not has_conflict_dlg and not info_gap:
        add_yellow('R7 缺看点/钩子：整段无张力信号(威胁/突袭/对峙/抉择/反转/爆发)且非信息差钩子，观众无继续欲望；建议开头抛钩子(异常/冲突/观众知角色不知)或段尾留悬念')
    # 纯过场废镜头
    if any(w in dd for w in PAD_WALK) and not has_dlg and tension == 0:
        add_yellow('R7 可能废镜头：出现纯走位/过场(行走/赶路)且无对白无张力推进，建议砍或并入动作镜头')
    # 段尾悬念钩子（与 R3 下一步互补：无下一步也无钩子信号 → 提示）
    tail = dd[-140:]
    has_hook = any(h in tail for h in HOOK)
    if not has_hook and not has_next:
        add_yellow('R7 段尾未留悬念钩子：末镜无未解悬念(威胁逼近/反问/未知声响/目标未完)，观众无点下一段的欲望')

    # ---------- R8 爆款流量（短视频命脉，优先级最高） ----------
    # 黄金3秒：开头强刺激（张力或信息差信号在段首 ~80 字符内）
    head = dd[:80]
    head_hit = any(t in head for t in TENSION) or any(g in head for g in INFO_GAP)
    if not head_hit:
        add_yellow('R8 缺黄金3秒：开头80字符无强刺激(冲突/奇观/血/异常/观众知角色不知)，平稳陈述开场观众3秒划走；开头直接炸')
    # 强人设标签
    if not any(t in (sd + dd) for t in TAG):
        add_yellow('R8 缺强人设标签：主角无一眼记牢的标签(懦夫/狠人/护女/作死…)，观众难秒站队；subject_definitions 给标签')
    # 完播钩子(下一个更狠)
    if not any(e in tail for e in ESCAL) and not has_next:
        add_yellow('R8 缺完播钩子：段尾无"下一个更狠"升级信号(逼近/即将/突变/气味/升级)，难逼出再看一集')
    # 精彩维度1：威胁须擦过/绑主角（惊吓≠精彩，孤炸路人甲留不住人）
    threat_stranger = ('乘客' in dd or '路人' in dd or '有人被' in dd) and not any(
        p in dd for p in THREAT_PROTAG)
    if not any(p in dd for p in THREAT_PROTAG) and not info_gap:
        add_yellow('R8 威胁未绑主角：开场强刺激却只炸路人/孤立异常，无"擦肩死神/抓向他/差一步"——惊吓≠精彩，观众对无名氏零共情；把威胁擦过主角自己')
    elif threat_stranger:
        add_yellow('R8 威胁未绑主角：炸的是"乘客/路人"孤立受害者，缺"擦过主角/抓向他/险些"的擦肩死神感，观众难共情')
    # 精彩维度2：共情锤（立人设靠"痛"不靠"标签"）
    if not any(e in dd for e in EMPATHY):
        add_yellow('R8 缺共情锤：全段无让观众爱/恨/疼主角的痛点(躲开他的手/去年失约/褪色红绳/喉头滚)，人设易塌、观众留不住')
    # 精彩维度3：计时炸弹写进画面（不上这趟就完蛋的紧迫感）
    if not any(t in dd for t in TICKING):
        add_yellow('R8 缺计时炸弹：无"末班车/今晚最后/广播/追/车灯扫"等紧迫信号写进画面，动机弱、不逼人')

    # ---------- R9 群像与景深构图（视频不能只有主角孤帧） ----------
    # 公开场景才需群像；私密2人戏不强制
    has_public = any(s in (dd + summ) for s in SCENE_PUBLIC)
    has_crowd = any(c in dd for c in CROWD)
    has_depth = any(d in dd for d in DEPTH_BOK)
    has_wide = any(w in dd for w in WIDE)
    if has_public and not has_crowd and not has_depth and not has_wide:
        add_yellow('R9 缺群像/环境规模：公开场景(站台/车厢/街道)全段只有主角孤帧，无背景群演也无远景交代环境；用浅景深虚影(主角清晰+路人虚化)或穿插远景建立人群')
    if (has_wide or '全景' in dd or '远景' in dd) and not has_crowd:
        add_yellow('R9 远景空镜无群演：远景/全景应带路人/人群交代环境规模与"信息差钩子"载体，否则仍是孤帧；远景里补几个虚影路人')

    # ---------- R10 音频清晰·广播处理 ----------
    # 含广播/喇叭播报：须让观众听清字(吐字清晰) + 叠一点点正常的喇叭刺啦声(真实感，别太满)
    broadcast_hit = any(b in (dd + summ + sd) for b in BROADCAST)
    if broadcast_hit:
        sound = '\n'.join(fields.get('overall_soundscape', [])).lower()
        clear_ok = any(c in sound for c in AUDIO_CLEAR)
        static_ok = any(s in sound for s in AUDIO_STATIC)
        if not clear_ok and not static_ok:
            add_yellow('R10 广播音频处理缺失：含广播/喇叭但 overall_soundscape 未写「吐字清晰(可懂)」也未写「一点点喇叭刺啦声(电流)」；广播须观众听清字、叠克制杂音增强真实感')
        elif not clear_ok:
            add_yellow('R10 广播须吐字清晰：overall_soundscape 未写播报清晰可懂(观众听清字)，补「吐字清晰/clearly spoken/enunciated」')
        elif not static_ok:
            add_yellow('R10 广播缺真实感杂音：可叠「一点点正常的喇叭刺啦声(电流/crackle/static)」增强真实感，克制别盖过人声')

    # ---------- R11 全局剧情链（整剧/整段：场景·人物·环境·剧情成链，不限于某一镜） ----------
    # 六节点：N1出场动机链(去哪+为什么) / N2环境描写 / N3途中遭遇(遇谁+说什么+发生什么) /
    #         N4冲突(什么冲突+什么人物) / N5解决+看点(怎么解决+爽点) / N6转场链(解决完又该干嘛)
    # 说明：单段是整剧链条上的一个环节，冲突可"留钩子"暂不解决；N5/N6 仅对"整剧/多段脚本"强校验，
    #       避免逼每个开场段都提前解决钩子（那会毁掉完播）。单段只查 N1-N4。
    move_cnt = sum(1 for w in DIRECTION_MOVE if w in dd.lower())
    env_hit = sum(1 for w in SCENE_ENV if w in dd.lower())
    # N4 冲突判定 = 显式申报 ∪ 关键词命中 ∪ 张力标记
    # 2026-11-07：关键词永远追不上中文表述变体（实测《墨未干》SEG02 的冲突写成
    # 「沾一次加一等」，词表有「加罪」也不命中；再补也只会补成一张无穷词表）。
    # 按「可判定的写进生成器、要判断的留在手上」：给显式申报出口，人写下冲突即算交付；
    # 没写才退回词表扫。这不是放宽——申报是人做的判断，比猜词更可靠。
    _declared_conflict = bool(re.search(
        r"^\s*(?:#+\s*)?(?:冲突|本段麻烦|段内冲突|conflict)\s*[:：]\s*\S", text, re.M | re.I))
    conf_hit = _declared_conflict or any(w in dd for w in CONFLICT_WORD) or tension >= 1
    resolve_hit = any(w in dd for w in RESOLVE_WORD)
    meet_hit = any(w in dd for w in EVENT_MEET)
    # 是否为"整剧/多段脚本"：H3 格式下整剧=重复出现 detailed_description 字段块（单段只有 1 个）
    seg_lines = re.findall(r'^\s*detailed_description\s*[:：]', text, re.I | re.M)
    is_multi = len(seg_lines) >= 2
    # N1 出场动机链：有人移动/到某地却未交代"去哪+为什么去"
    if (has_event or move_cnt >= 1) and not has_motive:
        add_red('R11 缺出场动机链(节点N1)：人物去某地/移动却未交代"去哪+为什么去"，观众不知其目的；在 subject_definitions 或段首写明目的')
    # N2 环境描写：长稿零环境落地感
    if len_dd >= 400 and env_hit < 2:
        add_yellow('R11 缺环境描写(节点N2)：长稿未交代场景周围环境(车站/车厢/房间/灯光/墙地/尘雾/潮)，画面缺落地感；每到一个新场景先写四周')
    # N3 途中遭遇：移动却途中无遭遇事件+对白（像瞬移）
    if move_cnt >= 1 and not meet_hit and has_dlg:
        add_yellow('R11 旅程空转(节点N3)：人物移动/赶路却未在途中遇到谁、发生什么(无遭遇事件+对白)，像瞬移；补"路上遇到X+说了什么+发生什么"')
    # N4 冲突：整剧/整段零冲突
    # N4 冲突：降为黄（2026-11-07）
    # 原为红灯「每段至少安排一个冲突」——两个问题：
    # ① 与库内《爆款节奏对标》四挡功能表冲突：不是每段都要交锋，操作/说明/结算档
    #    本就没有对抗（实测《墨未干》SEG05 全段在教观众"墨怎么浮起来"，红得毫无意义）。
    # ② 「有没有冲突」是叙事判断，关键词只能猜（SEG02 写成「沾一次加一等」，
    #    词表有「加罪」也不命中）。按「机检只查形式、判断留给人」→ 不该红。
    # 出口：稿里写 `# 冲突: xxx` 即视为已判（人做的判断比猜词可靠）；
    #       没写才退回词表扫，扫不到给黄提醒人确认，不拦停。
    if not conf_hit:
        add_yellow('R11 未检出冲突(节点N4)：本段未见冲突/对峙/危机/制度性威胁词，'
                   '若本段是操作/说明/结算档可忽略；若本该有交锋，请补冲突动作，'
                   '或在稿内写 `# 冲突: …` 显式申报')
    # N5/N6 仅对整剧/多段脚本强校验（单段冲突留钩子属正常）
    if is_multi:
        # N5 解决+看点：整剧有冲突却全程无解决收束
        if conf_hit and not resolve_hit:
            add_yellow('R11 冲突未解决(节点N5)：整剧有冲突但无"解决/化解/脱身/反制/逆转"收束，冲突悬空无看点；补解决方式+爽点')
        # N6 转场链：整剧解完无"下一步/转场"钩子收束
        if resolve_hit and not has_next and not has_hook:
            add_yellow('R11 缺转场链(节点N6)：冲突解决后未交代"又该干什么/下一步去哪"，整剧收束即断；末段带"下一步/转场"钩住后续')
        # 多段剧本的链式连续性：每段解完须接下一场
        if not has_next:
            add_yellow('R11 多段断片：检测到 ≥2 个场景/段，须保证每段冲突解决后接"下一步/转场"钩住下一段，否则断片（A场解完的危机B场须接住）')

    # ---------- R14c 画幅声明（通用：9:16 / 16:9 都接受，仅缺声明才提示） ----------
    # 横屏(16:9)项目不应被误杀为"废片"；只检查是否声明了任一画幅，防止生成端分辨率设错。
    # 2026-11-03 修：画幅声明除了正文三段，也要认稿头（`> **画幅**：竖屏 9:16`）。
    # 原来只扫 dd/summ/sd，项目把画幅写在 markdown 稿头就会误报"缺画幅声明"。
    _aspect_declared = any(a in (dd + summ + sd + text).lower() for a in ASPECT_OK)
    if not _aspect_declared:
        add_yellow(f'R14 缺画幅声明：须声明 {ASPECT_OK} 之一（本项目 ASPECT={ASPECT}），生成端分辨率设错会直接废片')

    # ---------- R12 群像反应匹配事件阶段（丧尸冲脸，群众不能还坐着玩手机） ----------
    # 逐段（按 summary 切段，覆盖 detailed + overall_soundscape + non_diegetic_music）：
    # 公共强攻击 + 人群玩手机/浑然不觉 同段并存 → 矛盾，红
    _seg_blocks = re.split(r'(?m)^summary\s*[:：]', text, flags=re.I)[1:]
    for _idx, _blk in enumerate(_seg_blocks, 1):
        _lb = _blk.lower()
        if any(a in _lb for a in ATTACK_STRONG) and any(o in _lb for o in OBLIVIOUS_CROWD):
            add_red(f'R12 群像反应错位（第{_idx}段）：丧尸已扑咬/攻击，同段却写"路人刷手机/浑然不觉/坐着"，会生成"丧尸冲脸群众还玩手机"的一眼假画面；攻击段群像须惊恐反应(尖叫/逃窜/捶门/抱头蜷缩)，仅事件未暴露前才可"浑然不觉"')
            break

    # ---------- R13 空间连续性·走位锁定 / R14 制作规格·去小作坊 ----------
    for _idx, _blk in enumerate(_seg_blocks, 1):
        _lb = _blk.lower()
        # R13 松散连续穿行（易生成"串车厢/走一整节"）
        _hit_walk = [w for w in LOOSE_WALK if w in _lb]
        if _hit_walk:
            add_yellow(f'R13 走位过散（第{_idx}段）：出现「{_hit_walk[0]}」类连续穿行动作，模型易生成"走一整节车厢/从另一车厢走进来"的空间bug；改为锁死站位锚点(停在车门内/手握吊环/面向某侧/紧靠谁)')
        # R14a 廉价傻笑（恐怖/危机段忌招牌微笑）
        if any(s in _lb for s in SMILE) and not any(t in _lb for t in TENSE_SMILE):
            add_yellow(f'R14 表情廉价（第{_idx}段）：段内有笑却非"强撑/紧绷/未达眼底"，恐怖危机段忌招牌傻笑(小作坊感)；改为 forced/tense smile')
        # R14b 缺光线/氛围层次（平光小作坊）
        if (count_han(_blk) + len(_blk)) > 200 and not any(l in _lb for l in LIGHT_ATMO):
            add_yellow(f'R14 缺光线/氛围（第{_idx}段）：无光/影/逆光/雾/暗/色调词，易平光小作坊；补动机光、明暗对比、薄雾或冷绿偏色')


def selftest():
    """双向反向验证（2026-11-08 全技能体检 H8 缺口补齐）。

    不造「好稿全绿」样本（66 处判据，好稿极难全绿，硬造＝假绿）；
    改为只验证**一条判据**（R1 摘要式跳接）的四种状态：
      能抓 / 会漏（词表退化） / 抓得回（还原） / 缺陷消失就不报（清掉文本）。
    """
    base = ("subject_definitions: 林辰，站台上\n"
            "summary: 他遇到蚀者\n"
            "detailed_description: 他站着看。然后冲过去。接着倒下。之后跑了。\n"
            "overall_soundscape: 无\n"
            "non_diegetic_music: 无\n")
    cleaned = base.replace("。然后冲过去", "，先蹲下再冲过去") \
                  .replace("。接着倒下", "，扶住栏杆倒下") \
                  .replace("。之后跑了", "，转身跑向通道")

    def run(text):
        RED.clear(); YELLOW.clear()
        analyze(text)
        return list(RED)

    def has_skip(reds):
        return any('R1 摘要式跳接' in r for r in reds)

    checks = []
    r0 = run(base)
    checks.append(('注入缺陷能抓', has_skip(r0) and len(r0) >= 3))
    saved = list(SUMMARY_MARKERS)
    SUMMARY_MARKERS[:] = []
    r1 = run(base)
    checks.append(('词表退化会漏', not has_skip(r1) and len(r1) < len(r0)))
    SUMMARY_MARKERS[:] = saved
    r2 = run(base)
    checks.append(('还原抓得回', has_skip(r2) and len(r2) == len(r0)))
    r3 = run(cleaned)
    checks.append(('缺陷消失不报', not has_skip(r3) and len(r3) < len(r0)))

    for name, ok in checks:
        print('  %s %s' % ('PASS' if ok else 'FAIL', name))
    passed = sum(1 for _, ok in checks if ok)
    print('RESULT_SELFTEST=%s（%d/%d）' % ('PASS' if passed == len(checks) else 'FAIL',
                                          passed, len(checks)))
    print('RESULT_RED=%d RESULT_YELLOW=0' % (0 if passed == len(checks) else 1))
    return 0 if passed == len(checks) else 1


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == '--selftest':
        sys.exit(selftest())
    if len(sys.argv) < 2:
        print('用法: python3 skeleton_guard.py <h3_script.md>')
        sys.exit(2)
    p = sys.argv[1]
    if not os.path.exists(p):
        print('文件不存在:', p); sys.exit(2)
    analyze(open(p, encoding='utf-8').read())
    print('=== skeleton_guard 结果（R1-R16）===')
    print(f'红(必须修): {len(RED)}  黄(建议修): {len(YELLOW)}')
    print('RESULT_RED=%d RESULT_YELLOW=%d' % (len(RED), len(YELLOW)))
    for r in RED: print('  [红]', r)
    for y in YELLOW: print('  [黄]', y)
    if not RED and not YELLOW:
        print('  0红0黄：16 条铁律达标')
    sys.exit(1 if RED else 0)
