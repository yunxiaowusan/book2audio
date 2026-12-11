"""合成文本构建：音标注入 + 情感标签注入

设计：
- 多音字由 LLM 在结构化阶段输出 pronunciations 字段（结构化而非污染正文）
- 情感标签走 VoxCPM2 支持的 prompt 标签（白名单约束，避免 LLM 自由发挥）
- 转换过程纯字符串处理，不调外部 API，单段 < 1ms
"""
import re


# ── VoxCPM2 实际可识别的情感标签（白名单） ──
# 调优策略：先用一线常见情感，覆盖白话小说 80% 场景；
# 后续根据实际合成效果扩/缩
EMOTION_WHITELIST: set[str] = {
    # 基础情感
    "neutral", "happy", "sad", "angry", "surprised", "afraid",
    "disgusted", "calm",
    # 强度副词
    "excited", "serious", "gentle", "tender",
    # 特殊语态
    "whisper", "shouting", "cold", "warm", "proud", "shy",
    # 戏剧化
    "dramatic", "mysterious",
}


# ── 拼音转换（带声调字母 → 数字声调） ──

_TONE_MAP = {
    "ā": "a1", "á": "a2", "ǎ": "a3", "à": "a4",
    "ē": "e1", "é": "e2", "ě": "e3", "è": "e4",
    "ī": "i1", "í": "i2", "ǐ": "i3", "ì": "i4",
    "ō": "o1", "ó": "o2", "ǒ": "o3", "ò": "o4",
    "ū": "u1", "ú": "u2", "ǔ": "u3", "ù": "u4",
    "ǖ": "v1", "ǘ": "v2", "ǚ": "v3", "ǜ": "v4", "ü": "v0",
}


def pinyin_to_digital(pinyin: str) -> str:
    """`zhòng` → `zhong4`，`le` (无声调) → `le5`

    声调字母替换为基础字母，声调数字追加到音节末尾。
    （LLM 输出 pronunciations 是一字一音，按单音节处理即可）
    """
    if not pinyin:
        return ""
    base = []
    tone = None
    for ch in pinyin:
        mapped = _TONE_MAP.get(ch)
        if mapped is not None:
            base.append(mapped[0])  # 基础字母
            tone = mapped[1]          # 声调数字（取最后一个，多音节取末音）
        else:
            base.append(ch)
    s = "".join(base)
    if tone is not None:
        return s + tone
    # 整串无声调 → 视为轻声
    return s + "5"


def normalize_emotion(emotion: str) -> str:
    """情感标签归一化到白名单

    - 去空白、转小写
    - 命中白名单直接返回
    - 常见同义词映射
    - 不在白名单 → 返回空串（不注入标签）
    """
    if not emotion:
        return ""
    e = emotion.strip().lower()
    if e in EMOTION_WHITELIST:
        return e
    # 常见同义词映射
    synonyms = {
        "laugh": "happy", "laughing": "happy",
        "cry": "sad", "crying": "sad", "tearful": "sad",
        "rage": "angry", "furious": "angry",
        "shout": "shouting", "scream": "shouting", "yell": "shouting",
        "quiet": "whisper", "soft": "gentle", "kind": "gentle",
        "cold-hearted": "cold", "ruthless": "cold",
        "warm-hearted": "warm", "passionate": "excited",
        "amazed": "surprised", "shocked": "surprised",
    }
    mapped = synonyms.get(e, "")
    return mapped if mapped in EMOTION_WHITELIST else ""


# ── 音标注入 ──

def inject_pronunciations(text: str, pronunciations: list) -> str:
    """在多音字后插入括号注音

    Args:
        text: 原文（已从 LLM 输出）
        pronunciations: [{char: "重", pinyin: "zhòng"}, ...]

    Returns:
        注音后的文本（仅替换第一次出现，避免重复注音）
    """
    if not text or not pronunciations:
        return text
    out = text
    for pron in pronunciations:
        char = pron.get("char", "")
        pinyin = pron.get("pinyin", "")
        if not char or not pinyin or char not in out:
            continue
        digital = pinyin_to_digital(pinyin)
        # 只替换第一次出现的位置
        out = out.replace(char, f"{char}({digital})", 1)
    return out


# ── 主入口 ──

def build_synthesis_text(seg: dict) -> str:
    """构建给 TTS 的最终文本：音标 + 情感标签

    Args:
        seg: 单段落 dict
            {
                "type": "narration" | "dialogue",
                "text": "...",
                "emotion": "..." (LLM 原始输出，未 normalize),
                "pronunciations": [...] (LLM 输出，结构化音标)
            }

    Returns:
        给 VoxCPM2 的最终文本，例如：
        "[gentle]重(zhong4)量可不轻。"
    """
    text = seg.get("text", "")
    if not text:
        return ""

    # 1. 音标注入（结构化数据，不污染 LLM 输出）
    text = inject_pronunciations(text, seg.get("pronunciations", []))

    # 2. 情感标签注入（白名单 normalize）
    emotion = normalize_emotion(seg.get("emotion", ""))
    if emotion:
        return f"[{emotion}]{text}"
    return text


# ── 测试入口 ──

if __name__ == "__main__":
    # 简单自测
    seg1 = {
        "type": "dialogue",
        "text": "这个重量可不轻。",
        "pronunciations": [{"char": "重", "pinyin": "zhòng"}],
        "emotion": "gentle",
    }
    seg2 = {
        "type": "narration",
        "text": "她轻声说道，长长的巷子里没有回声。",
        "pronunciations": [],
        "emotion": "calm",
    }
    seg3 = {
        "type": "dialogue",
        "text": "啊！",
        "emotion": "FURIOUS",  # 测同义词
    }
    seg4 = {
        "type": "dialogue",
        "text": "他为了这事奔波了三天三夜。",
        "emotion": "  ExcIted  ",  # 测大小写空白
    }
    seg5 = {
        "type": "dialogue",
        "text": "普通对话",
        "emotion": "玄学情感",  # 不在白名单
    }
    for s in [seg1, seg2, seg3, seg4, seg5]:
        print(f"  {s['text']!r:40s} → {build_synthesis_text(s)!r}")
