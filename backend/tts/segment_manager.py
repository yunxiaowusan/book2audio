"""段落级原子重生成

设计要点：
- 旧文件先复制为 .bak（不动原文件，保留 fallback）
- 新文件生成到临时路径，校验通过再原子 rename
- 任一步骤失败 → 旧文件不受影响
- 让"试错成本"为零：用户点"重新生成"但效果更差时，无损撤销
"""
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional

import soundfile as sf

from ..config import ROOT_DIR
from ..storage.db_store import store
from .constants import (
    CLONE_PROMPT_TEXT,
    DEFAULT_NARRATION_VOICE_ID,
    VOICE_DIR,
    VOXCPM_CFG_VALUE,
    VOXCPM_INFERENCE_TIMESTEPS,
    VOXCPM_SAMPLE_RATE,
)
from .injection import build_synthesis_text
from .voxcpm_synthesizer import _generate_lock, get_synthesizer


def _get_narration_voice_id(novel_id: str, owner_id: Optional[str]) -> str:
    """从 novel 记录读旁白音色 ID"""
    novel = store.get_novel(novel_id, owner_id=owner_id)
    if novel:
        v = novel.get("narration_voice_id")
        if v:
            return v
    return DEFAULT_NARRATION_VOICE_ID


def _resolve_voice_id(seg: dict, voice_map: dict, narration_voice_id: str) -> str:
    """根据段落类型 + 说话人选音色 ID"""
    if seg["type"] == "narration":
        return narration_voice_id
    if seg["type"] == "dialogue":
        speaker = seg.get("speaker")
        return (seg.get("voice_id") or voice_map.get(speaker) or "").strip()
    return (seg.get("voice_id") or "").strip()


def _resolve_ref_audio(voice_id: str) -> Optional[str]:
    """取参考音频路径（不存在返回 None）"""
    if not voice_id:
        return None
    p = VOICE_DIR / f"{voice_id}.wav"
    return str(p) if p.exists() else None


def regenerate_segment_atomic(
    novel_id: str,
    chapter_id: int,
    segment_idx: int,
    owner_id: Optional[str] = None,
) -> bool:
    """原子重生成单段落

    流程：
        1. 备份旧文件 → segment_NNNN.bak（仅当旧文件存在）
        2. 合成新音频 → segment_NNNN.wav.tmp
        3. 校验新文件大小 + 时长
        4. 原子 rename：tmp → segment_NNNN.wav
        5. 失败回滚：删 tmp，保留旧文件

    Args:
        novel_id: 小说 ID
        chapter_id: 章节 ID
        segment_idx: 段落索引
        owner_id: 用户 ID

    Returns:
        True 成功 / False 失败（失败时旧文件未变）
    """
    audio_dir = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}_segments"
    audio_dir.mkdir(parents=True, exist_ok=True)
    target = audio_dir / f"segment_{segment_idx:04d}.wav"
    backup = audio_dir / f"segment_{segment_idx:04d}.bak"
    tmp_path: Optional[Path] = None

    try:
        # ── 1. 备份旧文件（如果存在） ──
        if target.exists():
            try:
                shutil.copy2(str(target), str(backup))
            except OSError:
                pass  # 备份失败不致命

        # ── 2. 拿段落数据 + 选音色 ──
        synth_data = store.get_synthesis_data(novel_id, chapter_id, owner_id=owner_id)
        if not synth_data:
            # 兼容旧数据
            json_file = ROOT_DIR / "data" / "synthesis" / novel_id / f"chapter_{chapter_id}.json"
            if not json_file.exists():
                return False
            with open(json_file, "r", encoding="utf-8") as f:
                synth_data = json.load(f)
        segments = synth_data.get("segments", [])
        if segment_idx < 0 or segment_idx >= len(segments):
            return False

        seg = segments[segment_idx]
        if seg.get("type") == "pause":
            return False  # pause 段不合成

        characters = store.get_characters(novel_id, owner_id=owner_id)
        voice_map = {c.get("main_name"): c.get("voice_id") for c in characters}
        narration_voice_id = _get_narration_voice_id(novel_id, owner_id)

        voice_id = _resolve_voice_id(seg, voice_map, narration_voice_id)
        ref_audio = _resolve_ref_audio(voice_id)

        synthesis_text = build_synthesis_text(seg)
        if not synthesis_text:
            return False

        # ── 3. 合成到临时文件 ──
        synthesizer = get_synthesizer()
        if synthesizer is None:
            return False

        # 用 NamedTemporaryFile 在目标目录里建 .tmp（保证同 fs 原子 rename）
        fd, tmp_str = tempfile.mkstemp(
            dir=str(audio_dir),
            prefix=f"segment_{segment_idx:04d}_",
            suffix=".tmp.wav",
        )
        os.close(fd)
        tmp_path = Path(tmp_str)

        with _generate_lock:
            if ref_audio:
                audio = synthesizer.model.generate(
                    text=synthesis_text,
                    prompt_wav_path=ref_audio,
                    prompt_text=CLONE_PROMPT_TEXT,
                    reference_wav_path=ref_audio,
                    cfg_value=VOXCPM_CFG_VALUE,
                    normalize=True,
                    inference_timesteps=VOXCPM_INFERENCE_TIMESTEPS,
                )
            else:
                audio = synthesizer.model.generate(
                    text=synthesis_text,
                    cfg_value=VOXCPM_CFG_VALUE,
                    normalize=True,
                    inference_timesteps=VOXCPM_INFERENCE_TIMESTEPS,
                )

        import numpy as np
        if isinstance(audio, np.ndarray):
            sf.write(str(tmp_path), audio, VOXCPM_SAMPLE_RATE)
        else:
            import torchaudio
            torchaudio.save(str(tmp_path), audio.unsqueeze(0), VOXCPM_SAMPLE_RATE)

        # ── 4. 校验 ──
        if not tmp_path.exists() or tmp_path.stat().st_size < 1024:
            raise RuntimeError(f"合成文件异常：size={tmp_path.stat().st_size if tmp_path.exists() else 0}")

        # 校验 wav 可读 + 时长合理
        try:
            info = sf.info(str(tmp_path))
            if info.duration < 0.1:  # 0.1 秒以下视为异常
                raise RuntimeError(f"合成音频过短：{info.duration:.2f}s")
        except Exception as e:
            raise RuntimeError(f"生成的音频文件无法读取：{e}")

        # ── 5. 原子 rename（新文件就位） ──
        os.replace(str(tmp_path), str(target))
        tmp_path = None  # 已 rename，不需要再清理

        # 成功 → 删 .bak
        if backup.exists():
            try:
                os.unlink(str(backup))
            except OSError:
                pass

        return True

    except Exception as e:
        print(f"[ERROR] 段落 {segment_idx} 重生成失败: {e}")
        import traceback
        traceback.print_exc()
        # 失败回滚：tmp 已自动被 finally 清理；旧文件未动
        return False
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                os.unlink(str(tmp_path))
            except OSError:
                pass


def restore_segment_backup(
    novel_id: str,
    chapter_id: int,
    segment_idx: int,
) -> bool:
    """从 .bak 恢复旧版音频（手动撤销）

    Args:
        novel_id, chapter_id, segment_idx: 同上

    Returns:
        True 成功 / False 没有可恢复的备份
    """
    audio_dir = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}_segments"
    target = audio_dir / f"segment_{segment_idx:04d}.wav"
    backup = audio_dir / f"segment_{segment_idx:04d}.bak"
    if not backup.exists():
        return False
    try:
        os.replace(str(backup), str(target))
        return True
    except OSError as e:
        print(f"[ERROR] 恢复备份失败: {e}")
        return False
