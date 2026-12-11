"""TTS 合成 Pipeline

替代 routers/tts.py 里的 _run_tts_sync 逻辑，搬到独立模块便于 arq worker 调用。

核心特性：
- 段级 checkpoint：每段 WAV 文件存在即跳过，重启自动续跑
- 旁白音色从 novel 记录读（不再硬编码 audiobook_male_1）
- 音标 + 情感标签通过 injection.build_synthesis_text 注入
- 失败段收集 → 末尾统一重试一次
- 合成完成 → 调 merger.merge_chapter 合并
"""
import json
import os
from pathlib import Path
from typing import Callable, List, Optional

import numpy as np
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
from .merger import assemble_segments_with_pauses, merge_chapter
from .voxcpm_synthesizer import _generate_lock, get_synthesizer


ProgressCallback = Optional[Callable[[int, str], None]]


def _get_narration_voice_id(novel_id: str, owner_id: Optional[str]) -> str:
    """从 novel 记录读旁白音色 ID（向后兼容旧小说无此字段）"""
    novel = store.get_novel(novel_id, owner_id=owner_id)
    if novel:
        v = novel.get("narration_voice_id")
        if v:
            return v
    return DEFAULT_NARRATION_VOICE_ID


def _resolve_voice_id(seg: dict, voice_map: dict, narration_voice_id: str) -> str:
    if seg["type"] == "narration":
        return narration_voice_id
    if seg["type"] == "dialogue":
        speaker = seg.get("speaker")
        return (seg.get("voice_id") or voice_map.get(speaker) or "").strip()
    return (seg.get("voice_id") or "").strip()


def _resolve_ref_audio(voice_id: str) -> Optional[str]:
    if not voice_id:
        return None
    p = VOICE_DIR / f"{voice_id}.wav"
    return str(p) if p.exists() else None


def _has_existing_segment(seg_dir: Path, seg_idx: int) -> bool:
    """判断段落是否已合成（>1KB 视为有效）"""
    f = seg_dir / f"segment_{seg_idx:04d}.wav"
    return f.exists() and f.stat().st_size > 1024


def _safe_cuda_empty():
    try:
        import torch
        torch.cuda.empty_cache()
    except Exception:
        pass


def _synthesize_one(
    synth,
    text: str,
    ref_audio: Optional[str],
) -> np.ndarray:
    """调用 VoxCPM2 合成一段音频

    Returns:
        numpy 数组（audio samples）
    """
    with _generate_lock:
        if ref_audio:
            return synth.model.generate(
                text=text,
                prompt_wav_path=ref_audio,
                prompt_text=CLONE_PROMPT_TEXT,
                reference_wav_path=ref_audio,
                cfg_value=VOXCPM_CFG_VALUE,
                normalize=True,
                inference_timesteps=VOXCPM_INFERENCE_TIMESTEPS,
            )
        return synth.model.generate(
            text=text,
            cfg_value=VOXCPM_CFG_VALUE,
            normalize=True,
            inference_timesteps=VOXCPM_INFERENCE_TIMESTEPS,
        )


def run_synthesis_with_checkpoint(
    novel_id: str,
    chapter_id: int,
    owner_id: Optional[str] = None,
    progress_callback: ProgressCallback = None,
) -> dict:
    """带 checkpoint 的章节合成

    Args:
        novel_id, chapter_id: 定位
        owner_id: 数据隔离
        progress_callback: 同步进度回调 (pct, step) -> None

    Returns:
        {"failed": [int], "output": str, "total": int, "synthesized": int}
    """
    def _progress(pct: int, step: str):
        if progress_callback:
            progress_callback(pct, step)

    _progress(5, "加载合成数据")

    # ── 1. 加载合成数据 ──
    synth_data = store.get_synthesis_data(novel_id, chapter_id, owner_id=owner_id)
    if not synth_data:
        # 兼容旧数据：从文件读
        json_file = ROOT_DIR / "data" / "synthesis" / novel_id / f"chapter_{chapter_id}.json"
        if not json_file.exists():
            raise RuntimeError(f"合成数据不存在: {novel_id}/{chapter_id}")
        with open(json_file, "r", encoding="utf-8") as f:
            synth_data = json.load(f)

    segments: List[dict] = synth_data.get("segments", [])
    if not segments:
        raise RuntimeError(f"章节 {chapter_id} 没有段落数据")

    # ── 2. 加载人物 / 旁白音色映射 ──
    characters = store.get_characters(novel_id, owner_id=owner_id)
    voice_map = {c.get("main_name"): c.get("voice_id") for c in characters}
    narration_voice_id = _get_narration_voice_id(novel_id, owner_id)

    # ── 3. 准备合成器与目录 ──
    synth = get_synthesizer()
    if synth is None:
        raise RuntimeError("VoxCPM2 模型加载失败")

    audio_dir = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}_segments"
    audio_dir.mkdir(parents=True, exist_ok=True)

    # ── 4. 逐段合成（checkpoint 跳过已存在的） ──
    total = len(segments)
    failed: List[int] = []
    synthesized_count = 0
    skipped_count = 0

    for i, seg in enumerate(segments):
        # 跳过 pause 段（停顿在 merge 阶段处理）
        if seg.get("type") == "pause":
            continue

        # checkpoint
        if _has_existing_segment(audio_dir, i):
            skipped_count += 1
            _progress(20 + (i / total) * 65, f"跳过已合成 {i+1}/{total}")
            continue

        text = seg.get("text", "")
        if not text:
            continue

        voice_id = _resolve_voice_id(seg, voice_map, narration_voice_id)
        ref_audio = _resolve_ref_audio(voice_id)
        synthesis_text = build_synthesis_text(seg)
        if not synthesis_text:
            continue

        try:
            audio = _synthesize_one(synth, synthesis_text, ref_audio)
            if not isinstance(audio, np.ndarray):
                import torchaudio
                torchaudio.save(
                    str(audio_dir / f"segment_{i:04d}.wav"),
                    audio.unsqueeze(0),
                    VOXCPM_SAMPLE_RATE,
                )
            else:
                sf.write(str(audio_dir / f"segment_{i:04d}.wav"), audio, VOXCPM_SAMPLE_RATE)
            synthesized_count += 1
            _progress(20 + ((i + 1) / total) * 65, f"合成 {i+1}/{total}")
            _safe_cuda_empty()
        except Exception as e:
            err = str(e)[:200]
            print(f"[ERROR] 段落 {i} 合成失败: {err}")
            failed.append(i)
            _safe_cuda_empty()
            continue

    # ── 5. 失败段重试一次（CUDA 错误居多，清缓存可恢复） ──
    if failed:
        _progress(85, f"重试 {len(failed)} 个失败段")
        still_failed = []
        for seg_idx in failed:
            if seg_idx >= len(segments):
                continue
            seg = segments[seg_idx]
            text = seg.get("text", "")
            if not text:
                continue
            voice_id = _resolve_voice_id(seg, voice_map, narration_voice_id)
            ref_audio = _resolve_ref_audio(voice_id)
            synthesis_text = build_synthesis_text(seg)
            try:
                audio = _synthesize_one(synth, synthesis_text, ref_audio)
                if isinstance(audio, np.ndarray):
                    sf.write(str(audio_dir / f"segment_{seg_idx:04d}.wav"), audio, VOXCPM_SAMPLE_RATE)
                else:
                    import torchaudio
                    torchaudio.save(
                        str(audio_dir / f"segment_{seg_idx:04d}.wav"),
                        audio.unsqueeze(0),
                        VOXCPM_SAMPLE_RATE,
                    )
                _safe_cuda_empty()
            except Exception as e:
                print(f"[ERROR] 段落 {seg_idx} 重试仍失败: {str(e)[:100]}")
                still_failed.append(seg_idx)
        failed = still_failed

    # ── 6. 合并音频 ──
    _progress(88, "合并音频")
    output_dir = ROOT_DIR / "data" / "audio" / novel_id
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"chapter_{chapter_id}.wav"
    # 删除旧文件，确保拿到最新合并
    if output_file.exists():
        try:
            os.unlink(str(output_file))
        except OSError:
            pass

    paths = assemble_segments_with_pauses(audio_dir, segments)
    if not paths:
        raise RuntimeError("没有可合并的音频（所有段落失败？）")

    ok = merge_chapter(paths, str(output_file))
    if not ok:
        raise RuntimeError("音频合并失败")

    # ── 7. 更新 DB 记录 ──
    try:
        store.update_chapter_audio(novel_id, chapter_id, str(output_file), owner_id=owner_id)
    except Exception as e:
        # 合并成功但 DB 更新失败不算致命
        print(f"[WARN] 更新 DB 失败: {e}")

    _progress(100, "合成完成")
    return {
        "failed": failed,
        "output": str(output_file),
        "total": total,
        "synthesized": synthesized_count,
        "skipped": skipped_count,
    }
