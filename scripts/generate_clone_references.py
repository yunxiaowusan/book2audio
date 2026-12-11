"""MiniMax TTS 音色参考音频批量生成脚本

使用 MiniMax Speech-2.8-hd WebSocket 流式 API 为所有系统音色生成同一句话的参考音频，
用于 VoxCPM2 语音克隆。

用法:
    python scripts/generate_clone_references.py
    python scripts/generate_clone_references.py --list-only
    python scripts/generate_clone_references.py --voice-id male-qn-qingse
    python scripts/generate_clone_references.py --lang zh
    python scripts/generate_clone_references.py --concurrency 3
"""
import os
import sys
import json
import time
import asyncio
import argparse
import ssl
from pathlib import Path
from typing import List, Dict, Optional

try:
    import websockets
except ImportError:
    print("[ERROR] 请先安装 websockets: pip install websockets")
    sys.exit(1)

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "zhongzi" / "clone"

# 默认参考文本（约40字，8-10秒）
DEFAULT_TEXT = "清晨的阳光穿过古老的窗棂，洒在青石板上，微风轻拂过庭院里的桂花树，带来淡淡的花香。"

# MiniMax WebSocket API
WS_URL = "wss://api.minimaxi.com/ws/v1/t2a_v2"
MODEL = "speech-2.8-hd"

# 官方系统音色列表（来源：https://platform.minimaxi.com/docs/guides/speech-voices）
OFFICIAL_VOICES = [
    # 中文 (普通话) - 58个
    {"voice_id": "male-qn-qingse", "name": "青涩青年音色", "lang": "zh"},
    {"voice_id": "male-qn-jingying", "name": "精英青年音色", "lang": "zh"},
    {"voice_id": "male-qn-badao", "name": "霸道青年音色", "lang": "zh"},
    {"voice_id": "male-qn-daxuesheng", "name": "青年大学生音色", "lang": "zh"},
    {"voice_id": "female-shaonv", "name": "少女音色", "lang": "zh"},
    {"voice_id": "female-yujie", "name": "御姐音色", "lang": "zh"},
    {"voice_id": "female-chengshu", "name": "成熟女性音色", "lang": "zh"},
    {"voice_id": "female-tianmei", "name": "甜美女性音色", "lang": "zh"},
    {"voice_id": "male-qn-qingse-jingpin", "name": "青涩青年音色-beta", "lang": "zh"},
    {"voice_id": "male-qn-jingying-jingpin", "name": "精英青年音色-beta", "lang": "zh"},
    {"voice_id": "male-qn-badao-jingpin", "name": "霸道青年音色-beta", "lang": "zh"},
    {"voice_id": "male-qn-daxuesheng-jingpin", "name": "青年大学生音色-beta", "lang": "zh"},
    {"voice_id": "female-shaonv-jingpin", "name": "少女音色-beta", "lang": "zh"},
    {"voice_id": "female-yujie-jingpin", "name": "御姐音色-beta", "lang": "zh"},
    {"voice_id": "female-chengshu-jingpin", "name": "成熟女性音色-beta", "lang": "zh"},
    {"voice_id": "female-tianmei-jingpin", "name": "甜美女性音色-beta", "lang": "zh"},
    {"voice_id": "clever_boy", "name": "聪明男童", "lang": "zh"},
    {"voice_id": "cute_boy", "name": "可爱男童", "lang": "zh"},
    {"voice_id": "lovely_girl", "name": "萌萌女童", "lang": "zh"},
    {"voice_id": "cartoon_pig", "name": "卡通猪小琪", "lang": "zh"},
    {"voice_id": "bingjiao_didi", "name": "病娇弟弟", "lang": "zh"},
    {"voice_id": "junlang_nanyou", "name": "俊朗男友", "lang": "zh"},
    {"voice_id": "chunzhen_xuedi", "name": "纯真学弟", "lang": "zh"},
    {"voice_id": "lengdan_xiongzhang", "name": "冷淡学长", "lang": "zh"},
    {"voice_id": "badao_shaoye", "name": "霸道少爷", "lang": "zh"},
    {"voice_id": "tianxin_xiaoling", "name": "甜心小玲", "lang": "zh"},
    {"voice_id": "qiaopi_mengmei", "name": "俏皮萌妹", "lang": "zh"},
    {"voice_id": "wumei_yujie", "name": "妩媚御姐", "lang": "zh"},
    {"voice_id": "diadia_xuemei", "name": "嗲嗲学妹", "lang": "zh"},
    {"voice_id": "danya_xuejie", "name": "淡雅学姐", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Reliable_Executive", "name": "沉稳高管", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_News_Anchor", "name": "新闻女声", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Mature_Woman", "name": "傲娇御姐", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Unrestrained_Young_Man", "name": "不羁青年", "lang": "zh"},
    {"voice_id": "Arrogant_Miss", "name": "嚣张小姐", "lang": "zh"},
    {"voice_id": "Robot_Armor", "name": "机械战甲", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Kind-hearted_Antie", "name": "热心大婶", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_HK_Flight_Attendant", "name": "港普空姐", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Humorous_Elder", "name": "搞笑大爷", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Gentleman", "name": "温润男声", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Warm_Bestie", "name": "温暖闺蜜", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Male_Announcer", "name": "播报男声", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Sweet_Lady", "name": "甜美女声", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Southern_Young_Man", "name": "南方小哥", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Wise_Women", "name": "阅历姐姐", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Gentle_Youth", "name": "温润青年", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Warm_Girl", "name": "温暖少女", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Kind-hearted_Elder", "name": "花甲奶奶", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Cute_Spirit", "name": "憨憨萌兽", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Radio_Host", "name": "电台男主播", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Lyrical_Voice", "name": "抒情男声", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Straightforward_Boy", "name": "率真弟弟", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Sincere_Adult", "name": "真诚青年", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Gentle_Senior", "name": "温柔学姐", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Stubborn_Friend", "name": "嘴硬竹马", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Crisp_Girl", "name": "清脆少女", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Pure-hearted_Boy", "name": "清澈邻家弟弟", "lang": "zh"},
    {"voice_id": "Chinese (Mandarin)_Soft_Girl", "name": "柔和少女", "lang": "zh"},
    # 中文 (粤语) - 6个
    {"voice_id": "Cantonese_ProfessionalHost（F)", "name": "专业女主持", "lang": "zh-yue"},
    {"voice_id": "Cantonese_GentleLady", "name": "温柔女声", "lang": "zh-yue"},
    {"voice_id": "Cantonese_ProfessionalHost（M)", "name": "专业男主持", "lang": "zh-yue"},
    {"voice_id": "Cantonese_PlayfulMan", "name": "活泼男声", "lang": "zh-yue"},
    {"voice_id": "Cantonese_CuteGirl", "name": "可爱女孩", "lang": "zh-yue"},
    {"voice_id": "Cantonese_KindWoman", "name": "善良女声", "lang": "zh-yue"},
    # 英文 - 17个
    {"voice_id": "Santa_Claus", "name": "Santa Claus", "lang": "en"},
    {"voice_id": "Grinch", "name": "Grinch", "lang": "en"},
    {"voice_id": "Rudolph", "name": "Rudolph", "lang": "en"},
    {"voice_id": "Arnold", "name": "Arnold", "lang": "en"},
    {"voice_id": "Charming_Santa", "name": "Charming Santa", "lang": "en"},
    {"voice_id": "Charming_Lady", "name": "Charming Lady", "lang": "en"},
    {"voice_id": "Sweet_Girl", "name": "Sweet Girl", "lang": "en"},
    {"voice_id": "Cute_Elf", "name": "Cute Elf", "lang": "en"},
    {"voice_id": "Attractive_Girl", "name": "Attractive Girl", "lang": "en"},
    {"voice_id": "Serene_Woman", "name": "Serene Woman", "lang": "en"},
    {"voice_id": "English_Trustworthy_Man", "name": "Trustworthy Man", "lang": "en"},
    {"voice_id": "English_Graceful_Lady", "name": "Graceful Lady", "lang": "en"},
    {"voice_id": "English_Aussie_Bloke", "name": "Aussie Bloke", "lang": "en"},
    {"voice_id": "English_Whispering_girl", "name": "Whispering girl", "lang": "en"},
    {"voice_id": "English_Diligent_Man", "name": "Diligent Man", "lang": "en"},
    {"voice_id": "English_Gentle-voiced_man", "name": "Gentle-voiced man", "lang": "en"},
    # 日文 - 15个
    {"voice_id": "Japanese_IntellectualSenior", "name": "Intellectual Senior", "lang": "ja"},
    {"voice_id": "Japanese_DecisivePrincess", "name": "Decisive Princess", "lang": "ja"},
    {"voice_id": "Japanese_LoyalKnight", "name": "Loyal Knight", "lang": "ja"},
    {"voice_id": "Japanese_DominantMan", "name": "Dominant Man", "lang": "ja"},
    {"voice_id": "Japanese_SeriousCommander", "name": "Serious Commander", "lang": "ja"},
    {"voice_id": "Japanese_ColdQueen", "name": "Cold Queen", "lang": "ja"},
    {"voice_id": "Japanese_DependableWoman", "name": "Dependable Woman", "lang": "ja"},
    {"voice_id": "Japanese_GentleButler", "name": "Gentle Butler", "lang": "ja"},
    {"voice_id": "Japanese_KindLady", "name": "Kind Lady", "lang": "ja"},
    {"voice_id": "Japanese_CalmLady", "name": "Calm Lady", "lang": "ja"},
    {"voice_id": "Japanese_OptimisticYouth", "name": "Optimistic Youth", "lang": "ja"},
    {"voice_id": "Japanese_GenerousIzakayaOwner", "name": "Generous Izakaya Owner", "lang": "ja"},
    {"voice_id": "Japanese_SportyStudent", "name": "Sporty Student", "lang": "ja"},
    {"voice_id": "Japanese_InnocentBoy", "name": "Innocent Boy", "lang": "ja"},
    {"voice_id": "Japanese_GracefulMaiden", "name": "Graceful Maiden", "lang": "ja"},
    # 韩文 - 50个
    {"voice_id": "Korean_SweetGirl", "name": "Sweet Girl", "lang": "ko"},
    {"voice_id": "Korean_CheerfulBoyfriend", "name": "Cheerful Boyfriend", "lang": "ko"},
    {"voice_id": "Korean_EnchantingSister", "name": "Enchanting Sister", "lang": "ko"},
    {"voice_id": "Korean_ShyGirl", "name": "Shy Girl", "lang": "ko"},
    {"voice_id": "Korean_ReliableSister", "name": "Reliable Sister", "lang": "ko"},
    {"voice_id": "Korean_StrictBoss", "name": "Strict Boss", "lang": "ko"},
    {"voice_id": "Korean_SassyGirl", "name": "Sassy Girl", "lang": "ko"},
    {"voice_id": "Korean_ChildhoodFriendGirl", "name": "Childhood Friend Girl", "lang": "ko"},
    {"voice_id": "Korean_PlayboyCharmer", "name": "Playboy Charmer", "lang": "ko"},
    {"voice_id": "Korean_ElegantPrincess", "name": "Elegant Princess", "lang": "ko"},
    {"voice_id": "Korean_BraveFemaleWarrior", "name": "Brave Female Warrior", "lang": "ko"},
    {"voice_id": "Korean_BraveYouth", "name": "Brave Youth", "lang": "ko"},
    {"voice_id": "Korean_CalmLady", "name": "Calm Lady", "lang": "ko"},
    {"voice_id": "Korean_EnthusiasticTeen", "name": "Enthusiastic Teen", "lang": "ko"},
    {"voice_id": "Korean_SoothingLady", "name": "Soothing Lady", "lang": "ko"},
    {"voice_id": "Korean_IntellectualSenior", "name": "Intellectual Senior", "lang": "ko"},
    {"voice_id": "Korean_LonelyWarrior", "name": "Lonely Warrior", "lang": "ko"},
    {"voice_id": "Korean_MatureLady", "name": "Mature Lady", "lang": "ko"},
    {"voice_id": "Korean_InnocentBoy", "name": "Innocent Boy", "lang": "ko"},
    {"voice_id": "Korean_CharmingSister", "name": "Charming Sister", "lang": "ko"},
    {"voice_id": "Korean_AthleticStudent", "name": "Athletic Student", "lang": "ko"},
    {"voice_id": "Korean_BraveAdventurer", "name": "Brave Adventurer", "lang": "ko"},
    {"voice_id": "Korean_CalmGentleman", "name": "Calm Gentleman", "lang": "ko"},
    {"voice_id": "Korean_WiseElf", "name": "Wise Elf", "lang": "ko"},
    {"voice_id": "Korean_CheerfulCoolJunior", "name": "Cheerful Cool Junior", "lang": "ko"},
    {"voice_id": "Korean_DecisiveQueen", "name": "Decisive Queen", "lang": "ko"},
    {"voice_id": "Korean_ColdYoungMan", "name": "Cold Young Man", "lang": "ko"},
    {"voice_id": "Korean_MysteriousGirl", "name": "Mysterious Girl", "lang": "ko"},
    {"voice_id": "Korean_QuirkyGirl", "name": "Quirky Girl", "lang": "ko"},
    {"voice_id": "Korean_ConsiderateSenior", "name": "Considerate Senior", "lang": "ko"},
    {"voice_id": "Korean_CheerfulLittleSister", "name": "Cheerful Little Sister", "lang": "ko"},
    {"voice_id": "Korean_DominantMan", "name": "Dominant Man", "lang": "ko"},
    {"voice_id": "Korean_AirheadedGirl", "name": "Airheaded Girl", "lang": "ko"},
    {"voice_id": "Korean_ReliableYouth", "name": "Reliable Youth", "lang": "ko"},
    {"voice_id": "Korean_FriendlyBigSister", "name": "Friendly Big Sister", "lang": "ko"},
    {"voice_id": "Korean_GentleBoss", "name": "Gentle Boss", "lang": "ko"},
    {"voice_id": "Korean_ColdGirl", "name": "Cold Girl", "lang": "ko"},
    {"voice_id": "Korean_HaughtyLady", "name": "Haughty Lady", "lang": "ko"},
    {"voice_id": "Korean_CharmingElderSister", "name": "Charming Elder Sister", "lang": "ko"},
    {"voice_id": "Korean_IntellectualMan", "name": "Intellectual Man", "lang": "ko"},
    {"voice_id": "Korean_CaringWoman", "name": "Caring Woman", "lang": "ko"},
    {"voice_id": "Korean_WiseTeacher", "name": "Wise Teacher", "lang": "ko"},
    {"voice_id": "Korean_ConfidentBoss", "name": "Confident Boss", "lang": "ko"},
    {"voice_id": "Korean_AthleticGirl", "name": "Athletic Girl", "lang": "ko"},
    {"voice_id": "Korean_PossessiveMan", "name": "Possessive Man", "lang": "ko"},
    {"voice_id": "Korean_GentleWoman", "name": "Gentle Woman", "lang": "ko"},
    {"voice_id": "Korean_CockyGuy", "name": "Cocky Guy", "lang": "ko"},
    {"voice_id": "Korean_ThoughtfulWoman", "name": "Thoughtful Woman", "lang": "ko"},
    {"voice_id": "Korean_OptimisticYouth", "name": "Optimistic Youth", "lang": "ko"},
]


def get_api_key(args_api_key: str = None) -> str:
    api_key = args_api_key or os.environ.get("MINIMAX_API_KEY", "")
    if not api_key:
        print("[ERROR] 未找到 API Key，请设置 MINIMAX_API_KEY 环境变量或使用 --api-key 参数")
        sys.exit(1)
    return api_key


def load_extra_voices_from_map() -> List[Dict]:
    voice_map_path = PROJECT_ROOT / "zhongzi" / "clone" / "voice_map.json"
    if not voice_map_path.exists():
        return []
    with open(voice_map_path, "r", encoding="utf-8") as f:
        voice_map = json.load(f)
    official_ids = {v["voice_id"] for v in OFFICIAL_VOICES}
    extra = []
    for voice_id, info in voice_map.items():
        if voice_id.startswith("custom_"):
            continue
        if voice_id not in official_ids:
            extra.append({"voice_id": voice_id, "name": info.get("name", ""), "lang": "zh"})
    return extra


def load_raw_voice_ids() -> Dict[str, str]:
    """从 voice_list_raw.json 加载 name → numeric_voice_id 映射"""
    raw_path = DEFAULT_OUTPUT_DIR / "voice_list_raw.json"
    if not raw_path.exists():
        return {}
    with open(raw_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    mapping = {}
    for v in data.get("data", {}).get("voice_list", []):
        name = v.get("voice_name", "")
        if name:
            mapping[name] = v.get("voice_id", "")
    return mapping


def get_all_voices(lang_filter: str = None) -> List[Dict]:
    """获取所有系统音色（优先从 API 抓取的 voice_catalog_system.json）"""
    catalog_path = DEFAULT_OUTPUT_DIR / "voice_catalog_system.json"
    raw_id_map = load_raw_voice_ids()

    if catalog_path.exists():
        with open(catalog_path, "r", encoding="utf-8") as f:
            catalog = json.load(f)
        voices = [{"voice_id": vid, "name": info.get("name", ""), "lang": ""} for vid, info in catalog.items()]
        # 补充 moss/ttv 等不在官方 catalog 中的自定义音色
        extra_voices = load_extra_voices_from_map()
        extra_ids = {v["voice_id"] for v in voices}
        for v in extra_voices:
            if v["voice_id"] not in extra_ids:
                # moss/ttv 音色需要用 raw 文件的数字 voice_id 调用 API
                raw_id = raw_id_map.get(v["name"], "")
                v["raw_voice_id"] = raw_id
                voices.append(v)
    else:
        catalog_path = DEFAULT_OUTPUT_DIR / "voice_catalog_full.json"
        if catalog_path.exists():
            with open(catalog_path, "r", encoding="utf-8") as f:
                catalog = json.load(f)
            voices = [
                {"voice_id": vid, "name": info.get("name", ""), "lang": ""}
                for vid, info in catalog.items()
            ]
        else:
            voices = list(OFFICIAL_VOICES)
            extra = load_extra_voices_from_map()
            official_ids = {v["voice_id"] for v in voices}
            for v in extra:
                if v["voice_id"] not in official_ids:
                    voices.append(v)

    if lang_filter:
        voices = [v for v in voices if lang_filter in v.get("voice_id", "").lower() or lang_filter in v.get("name", "").lower()]
    return voices


async def synthesize_ws(
    api_key: str,
    voice_id: str,
    text: str,
    output_path: Path,
    sample_rate: int = 44100,
    audio_format: str = "wav"
) -> bool:
    """通过 WebSocket 流式合成单个音色的音频"""
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE

    headers = {"Authorization": f"Bearer {api_key}"}

    try:
        ws = await websockets.connect(
            WS_URL, additional_headers=headers, ssl=ssl_context, ping_interval=20
        )
    except Exception as e:
        print(f"  [ERROR] WebSocket 连接失败: {e}")
        return False

    try:
        # 接收连接成功消息
        connected = json.loads(await ws.recv())
        if connected.get("event") != "connected_success":
            print(f"  [ERROR] 连接失败: {connected}")
            return False

        # 发送 task_start
        start_msg = {
            "event": "task_start",
            "model": MODEL,
            "voice_setting": {
                "voice_id": voice_id,
                "speed": 1,
                "vol": 1,
                "pitch": 1,
                "english_normalization": False
            },
            "audio_setting": {
                "sample_rate": sample_rate,
                "bitrate": 256000,
                "format": audio_format,
                "channel": 2
            }
        }
        await ws.send(json.dumps(start_msg))
        response = json.loads(await ws.recv())
        if response.get("event") != "task_started":
            print(f"  [ERROR] 任务启动失败: {response}")
            return False

        # 发送 task_continue
        await ws.send(json.dumps({"event": "task_continue", "text": text}))

        # 接收音频数据
        audio_data = b""
        while True:
            response = json.loads(await ws.recv())

            if "data" in response and "audio" in response["data"]:
                audio_hex = response["data"]["audio"]
                if audio_hex:
                    audio_data += bytes.fromhex(audio_hex)

            if response.get("is_final"):
                break

        # 发送 task_finish
        await ws.send(json.dumps({"event": "task_finish"}))
        await ws.close()

        if not audio_data:
            print(f"  [ERROR] 未收到音频数据")
            return False

        # 保存文件
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(audio_data)

        return True

    except Exception as e:
        print(f"  [ERROR] 合成异常: {e}")
        try:
            await ws.send(json.dumps({"event": "task_finish"}))
            await ws.close()
        except Exception:
            pass
        return False


def generate_one(
    api_key: str,
    voice_id: str,
    text: str,
    output_dir: Path,
    index: int,
    total: int,
    sample_rate: int = 44100,
    audio_format: str = "wav",
    raw_voice_id: str = None
) -> bool:
    """为单个音色生成参考音频

    Args:
        voice_id: 输出文件名（不含扩展名）
        raw_voice_id: 调用 API 时使用的数字 voice_id（moss/ttv 音色需要）
    """
    output_path = output_dir / f"{voice_id}.{audio_format}"
    api_voice_id = raw_voice_id or voice_id

    if output_path.exists() and output_path.stat().st_size > 1000:
        print(f"  [{index}/{total}] {voice_id} - 已存在，跳过")
        return True

    print(f"  [{index}/{total}] {voice_id} - 合成中...", end="", flush=True)

    success = asyncio.run(
        synthesize_ws(api_key, api_voice_id, text, output_path, sample_rate, audio_format)
    )

    if success:
        size_kb = output_path.stat().st_size / 1024
        print(f" OK ({size_kb:.1f}KB)")
    else:
        print(" FAILED")

    return success


def main():
    parser = argparse.ArgumentParser(description="MiniMax TTS 音色参考音频批量生成脚本")
    parser.add_argument("--api-key", help="MiniMax API Key (或设置 MINIMAX_API_KEY 环境变量)")
    parser.add_argument("--voice-id", help="只生成指定音色 (调试用)")
    parser.add_argument("--lang", help="语言过滤: zh/en/ja/ko 等")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--concurrency", type=int, default=1, help="并发数 (默认: 1，WS不建议高并发)")
    parser.add_argument("--text", default=DEFAULT_TEXT)
    parser.add_argument("--sample-rate", type=int, default=44100, help="采样率 (默认: 44100)")
    parser.add_argument("--format", default="wav", choices=["wav", "mp3"], help="音频格式")
    parser.add_argument("--list-only", action="store_true")

    args = parser.parse_args()
    api_key = get_api_key(args.api_key)
    output_dir = Path(args.output_dir)

    print(f"[INFO] MiniMax TTS 音色参考音频生成工具 (WebSocket)")
    print(f"[INFO] 输出目录: {output_dir}")
    print(f"[INFO] 采样率: {args.sample_rate}Hz, 格式: {args.format}")
    print()

    all_voices = get_all_voices(lang_filter=args.lang)
    if not all_voices:
        print("[ERROR] 未获取到任何音色")
        sys.exit(1)

    system_voices = [v for v in all_voices if not v.get("voice_id", "").startswith("custom_")]
    print(f"[INFO] 系统音色总数: {len(system_voices)}")

    if args.voice_id:
        voice_ids = [args.voice_id]
    else:
        voice_ids = [v["voice_id"] for v in system_voices]

    lang_stats = {}
    for v in system_voices:
        lang = v.get("lang", "unknown")
        lang_stats[lang] = lang_stats.get(lang, 0) + 1
    print(f"[INFO] 语言分布: {lang_stats}")

    print(f"\n[VOICE LIST] 共 {len(voice_ids)} 个音色:")
    for i, vid in enumerate(voice_ids[:30], 1):
        print(f"  {i:3d}. {vid}")
    if len(voice_ids) > 30:
        print(f"  ... 还有 {len(voice_ids) - 30} 个音色")

    if args.list_only:
        list_file = output_dir / "voice_list.json"
        output_dir.mkdir(parents=True, exist_ok=True)
        with open(list_file, "w", encoding="utf-8") as f:
            json.dump(system_voices, f, ensure_ascii=False, indent=2)
        print(f"\n[INFO] 音色列表已保存到: {list_file}")
        return

    total = len(voice_ids)
    success_count = 0
    failed_voices = []

    for i, vid in enumerate(voice_ids, 1):
        vd = {v["voice_id"]: v for v in system_voices}.get(vid, {})
        ok = generate_one(
            api_key, vid, args.text, output_dir, i, total,
            args.sample_rate, args.format,
            raw_voice_id=vd.get("raw_voice_id")
        )
        if ok:
            success_count += 1
        else:
            failed_voices.append(vid)
        # WS 连接间隔，避免触发限流
        if i < total:
            time.sleep(1)

    print(f"\n{'='*50}")
    print(f"[DONE] 生成完成")
    print(f"  成功: {success_count}/{total}")
    print(f"  失败: {len(failed_voices)}/{total}")
    if failed_voices:
        print(f"\n[FAILED] 失败的音色:")
        for vid in failed_voices:
            print(f"  - {vid}")

    sys.exit(0 if not failed_voices else 1)


if __name__ == "__main__":
    main()
