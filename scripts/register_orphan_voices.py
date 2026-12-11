import json, sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
CLONE_DIR = PROJECT_ROOT / "zhongzi" / "clone"

with open(CLONE_DIR / "voice_map.json", encoding='utf-8') as f:
    vm = json.load(f)

wavs = {p.name.replace('.wav','') for p in CLONE_DIR.glob('*.wav')}
vids = set(vm.keys())
orphans = sorted(wavs - vids)

# 根据文件名推断基础信息
VOICE_META = {
    'Arnold':                    ('male','middle','英语','Arnold - 低沉威严'),
    'Attractive_Girl':           ('female','young','英语','迷人女孩 - 甜美活泼'),
    'Cantonese_PlayfulMan':      ('male','young','中文-粤语','活泼男声 - 幽默风趣'),
    'Cantonese_ProfessionalHost（M)': ('male','middle','中文-粤语','专业男主持 - 沉稳大气'),
    'Charming_Lady':             ('female','middle','英语','迷人女士 - 优雅知性'),
    'Charming_Santa':            ('male','elderly','英语','迷人圣诞老人 - 慈祥欢乐'),
    'Cute_Elf':                  ('female','young','英语','可爱精灵 - 俏皮灵动'),
    'English_Trustworthy_Man':   ('male','middle','英语','可信赖男声 - 稳重可靠'),
    'English_Whispering_girl':   ('female','young','英语','耳语女孩 - 轻柔私语'),
    'Grinch':                    ('male','middle','英语','Grinch - 搞怪沙哑'),
    'Rudolph':                   ('male','young','英语','Rudolph - 活泼开朗'),
    'Santa_Claus':               ('male','elderly','英语','Santa Claus - 慈祥洪亮'),
    'Serene_Woman':              ('female','young','英语','宁静女声 - 温柔恬静'),
    'Sweet_Girl':                ('female','young','英语','甜美女孩 - 可爱清新'),
    'audiobook_female_1':        ('female','middle','中文-普通话','有声书女声 - 标准朗读'),
    'audiobook_male_1':          ('male','middle','中文-普通话','有声书男声1 - 标准朗读'),
    'audiobook_male_2':          ('male','middle','中文-普通话','有声书男声2 - 标准朗读'),
    'badao_shaoye':              ('male','young','中文-普通话','霸道少爷 - 强势傲慢'),
    'bingjiao_didi':             ('male','young','中文-普通话','病娇弟弟 - 病态占有'),
    'cartoon_pig':               ('female','child','中文-普通话','卡通猪小琪 - 可爱童趣'),
    'chunzhen_xuedi':            ('male','young','中文-普通话','纯真学弟 - 青涩单纯'),
    'clever_boy':                ('male','child','中文-普通话','聪明男童 - 机灵活泼'),
    'cute_boy':                  ('male','child','中文-普通话','可爱男童 - 稚嫩天真'),
    'danya_xuejie':              ('female','young','中文-普通话','淡雅学姐 - 清雅淡然'),
    'diadia_xuemei':             ('female','young','中文-普通话','嗲嗲学妹 - 撒娇卖萌'),
    'female-chengshu':           ('female','middle','中文-普通话','成熟女性 - 知性优雅'),
    'female-chengshu-jingpin':   ('female','middle','中文-普通话','成熟女性精品 - 知性优雅'),
    'female-shaonv':             ('female','young','中文-普通话','少女音色 - 青春活力'),
    'female-shaonv-jingpin':     ('female','young','中文-普通话','少女音色精品 - 青春活力'),
    'female-tianmei':            ('female','young','中文-普通话','甜美女性 - 温柔甜美'),
    'female-tianmei-jingpin':    ('female','young','中文-普通话','甜美女性精品 - 温柔甜美'),
    'female-yujie':              ('female','middle','中文-普通话','御姐音色 - 成熟冷艳'),
    'female-yujie-jingpin':      ('female','middle','中文-普通话','御姐音色精品 - 成熟冷艳'),
    'junlang_nanyou':            ('male','young','中文-普通话','俊朗男友 - 阳光帅气'),
    'lengdan_xiongzhang':        ('male','young','中文-普通话','冷淡学长 - 高冷寡言'),
    'lovely_girl':               ('female','child','中文-普通话','萌萌女童 - 天真可爱'),
    'male-qn-badao':             ('male','young','中文-普通话','霸道青年 - 强势自信'),
    'male-qn-badao-jingpin':     ('male','young','中文-普通话','霸道青年精品 - 强势自信'),
    'male-qn-daxuesheng':        ('male','young','中文-普通话','大学生青年 - 朝气蓬勃'),
    'male-qn-daxuesheng-jingpin':('male','young','中文-普通话','大学生青年精品 - 朝气蓬勃'),
    'male-qn-jingying':          ('male','young','中文-普通话','精英青年 - 干练专业'),
    'male-qn-jingying-jingpin':  ('male','young','中文-普通话','精英青年精品 - 干练专业'),
    'male-qn-qingse':            ('male','young','中文-普通话','青涩青年 - 清新稚嫩'),
    'male-qn-qingse-jingpin':    ('male','young','中文-普通话','青涩青年精品 - 清新稚嫩'),
    'qiaopi_mengmei':            ('female','young','中文-普通话','俏皮萌妹 - 活泼可爱'),
    'tianxin_xiaoling':          ('female','young','中文-普通话','甜心小玲 - 甜美可人'),
    'wumei_yujie':               ('female','middle','中文-普通话','妩媚御姐 - 成熟魅惑'),
}

AGE_TAG = {'young':'青年', 'middle':'中年', 'elderly':'老年', 'child':'儿童'}

count = 0
for vid in orphans:
    meta = VOICE_META.get(vid)
    if not meta:
        print(f'SKIP (no meta): {vid}')
        continue
    gender, age, lang, name = meta
    vm[vid] = {
        'name': name,
        'description': f'（音色描述不全，谨慎使用）基于文件名推断：{name}。缺少详细音色特征和适用场景信息。',
        'tags': [lang, '标准口音', '男' if gender == 'male' else '女', AGE_TAG[age], '有声书与小说']
    }
    count += 1

with open(CLONE_DIR / "voice_map.json", 'w', encoding='utf-8', newline='\n') as f:
    json.dump(vm, f, ensure_ascii=False, indent=2)

print(f'Registered {count}/{len(orphans)} voices, total={len(vm)}')
