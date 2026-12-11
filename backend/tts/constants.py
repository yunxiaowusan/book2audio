"""tts 模块共享常量

所有 TTS 相关的硬编码常量集中在这里，避免散落各处。
"""
from pathlib import Path
from ..config import ROOT_DIR


# VoxCPM2 prompt 用文本（用于 prompt_wav_path + prompt_text 一致性）
# 来自 tts.py 原代码第 58 行
CLONE_PROMPT_TEXT = (
    "清晨的阳光穿过古老的窗棂，"
    "洒在青石板上，微风轻拂过庭院里的桂花树，带来淡淡的花香。"
)

# 默认旁白音色 ID（novel 没有指定时 fallback）
DEFAULT_NARRATION_VOICE_ID = "audiobook_male_1"

# VoxCPM2 推理固定参数
VOXCPM_SAMPLE_RATE = 48000
VOXCPM_CFG_VALUE = 2.7
VOXCPM_INFERENCE_TIMESTEPS = 15
VOXCPM_RETRY_BADCASE_RATIO = 1.5

# 音色参考音频目录（zhongzi/clone/{voice_id}.wav）
VOICE_DIR: Path = ROOT_DIR / "zhongzi" / "clone"
