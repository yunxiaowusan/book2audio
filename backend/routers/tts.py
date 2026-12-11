"""语音合成路由（v2 - 接入 arq 任务队列）

设计：
- start_tts / regenerate_segment 走 arq enqueue（API 进程只发任务）
- 状态查询从 Redis 读（跨进程共享）
- 长合成逻辑全部在 tts/pipeline.py + tts/segment_manager.py
- 本文件只保留路由层
"""
import asyncio
import json
import os
from pathlib import Path
from typing import Optional

import soundfile as sf
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from ..config import ROOT_DIR
from ..storage.db_store import store
from ..auth.dependencies import get_current_user
from ..auth.dependencies import UserInfo as User
from ..tasks import (
    JOB_SYNTHESIZE_CHAPTER,
    JOB_SYNTHESIZE_SEGMENT,
    REDIS_SETTINGS,
)
from ..tasks.redis_client import progress_key
from ..tasks.synthesis import read_progress
from ..tts.merger import (
    assemble_segments_with_pauses,
    get_silence_path,
    merge_chapter,
)
from ..tts.voxcpm_synthesizer import is_model_loaded

router = APIRouter(tags=["tts"])


# ── 模型管理 ──

@router.get("/model/status")
async def model_status():
    """获取模型加载状态"""
    return {"loaded": is_model_loaded(), "loading": False, "error": None}


@router.post("/model/warmup")
async def model_warmup(background_tasks: BackgroundTasks):
    """预热模型（建议在合成前调用）"""
    from ..tts.voxcpm_synthesizer import get_synthesizer
    async def _warm():
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, lambda: get_synthesizer())
    background_tasks.add_task(_warm)
    return {"status": "warming_up", "message": "模型加载已启动（约2分钟）"}


# ── 章节合成（arq enqueue） ──

async def _enqueue_synthesis(novel_id: str, chapter_id: int, user_id: str) -> str:
    """把章节合成任务塞进 arq 队列，返回 task_id

    幂等：相同 novel+chapter 的任务在排队或运行时不允许重复提交
    """
    from arq import create_pool
    redis = await create_pool(REDIS_SETTINGS)
    try:
        job = await redis.enqueue_job(
            JOB_SYNTHESIZE_CHAPTER,
            novel_id, chapter_id, user_id,
            _job_id=f"tts:{novel_id}:{chapter_id}",
        )
        if job is None:
            raise HTTPException(status_code=409, detail="该章节正在合成中，请勿重复提交")
        return f"tts:{novel_id}:{chapter_id}"
    finally:
        await redis.close()


@router.post("/novels/{novel_id}/tts/{chapter_id}")
async def start_tts(
    novel_id: str,
    chapter_id: int,
    user: User = Depends(get_current_user),
):
    """开始语音合成（arq 任务）"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    if not store.get_synthesis_data(novel_id, chapter_id, owner_id=user.id):
        # 兼容旧数据
        json_file = ROOT_DIR / "data" / "synthesis" / novel_id / f"chapter_{chapter_id}.json"
        if not json_file.exists():
            raise HTTPException(status_code=404, detail="语音合成JSON不存在，请先进行结构化")

    task_id = await _enqueue_synthesis(novel_id, chapter_id, user.id)
    return {"task_id": task_id, "status": "pending"}


@router.get("/novels/{novel_id}/tts/{chapter_id}/status")
async def get_tts_status(
    novel_id: str,
    chapter_id: int,
    user: User = Depends(get_current_user),
):
    """获取合成任务状态（从 Redis 读）"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    progress = read_progress(novel_id, chapter_id)
    if progress:
        return {
            "task_id": f"tts:{novel_id}:{chapter_id}",
            "status": progress.get("status", "running"),
            "progress": int(progress.get("progress", 0)),
            "current_step": progress.get("current_step", ""),
            "error": progress.get("error"),
        }

    # Redis 没状态 → 看本地是否已有合成产物
    audio_file = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}.wav"
    if audio_file.exists():
        return {
            "task_id": f"tts:{novel_id}:{chapter_id}",
            "status": "completed",
            "progress": 100,
            "current_step": "合成完成",
        }

    return {
        "task_id": f"tts:{novel_id}:{chapter_id}",
        "status": "not_started",
        "progress": 0,
        "current_step": "未开始",
    }


@router.get("/novels/{novel_id}/chapters/status")
async def get_chapters_batch_status(
    novel_id: str,
    user: User = Depends(get_current_user),
):
    """批量获取章节的结构化和合成状态"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    chapters = store.get_chapters(novel_id, owner_id=user.id)
    if not chapters:
        return []

    result = []
    for ch in chapters:
        ch_id = ch["id"]
        synthesis_data = store.get_synthesis_data(novel_id, ch_id, owner_id=user.id)
        audio_file = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{ch_id}.wav"
        result.append({
            "id": ch_id,
            "title": ch["title"],
            "structured": synthesis_data is not None,
            "synthesized": audio_file.exists(),
        })
    return result


# ── 音频获取 ──

@router.get("/novels/{novel_id}/tts/{chapter_id}/audio")
async def get_audio(
    novel_id: str,
    chapter_id: int,
    format: str = "wav",
    background_tasks: BackgroundTasks = None,
    user: User = Depends(get_current_user),
):
    """获取章节音频文件（wav/mp3）"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    from fastapi.responses import FileResponse

    audio_file = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}.wav"
    if not audio_file.exists():
        raise HTTPException(status_code=404, detail="音频文件不存在")

    if format == "mp3":
        import shutil
        import subprocess
        import tempfile
        temp_fd, temp_path = tempfile.mkstemp(suffix=".mp3", prefix=f"ch{chapter_id}_")
        os.close(temp_fd)
        try:
            ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
            subprocess.run(
                [ffmpeg, "-y", "-i", str(audio_file), "-codec:a", "libmp3lame", "-q:a", "2", temp_path],
                capture_output=True, check=True,
            )
            if background_tasks:
                background_tasks.add_task(os.unlink, temp_path)
            return FileResponse(temp_path, media_type="audio/mpeg")
        except Exception:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise

    return FileResponse(str(audio_file), media_type="audio/wav")


@router.get("/novels/{novel_id}/tts/{chapter_id}/audio/segment/{segment_idx}")
async def get_segment_audio(
    novel_id: str,
    chapter_id: int,
    segment_idx: int,
    user: User = Depends(get_current_user),
):
    """获取单个段落的音频文件"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    from fastapi.responses import FileResponse

    seg_file = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}_segments" / f"segment_{segment_idx:04d}.wav"
    if not seg_file.exists():
        raise HTTPException(status_code=404, detail="段落音频不存在")

    return FileResponse(str(seg_file), media_type="audio/wav")


@router.get("/novels/{novel_id}/tts/{chapter_id}/segments")
async def get_segment_audio_list(
    novel_id: str,
    chapter_id: int,
    user: User = Depends(get_current_user),
):
    """获取章节所有段落的音频状态"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    segments_dir = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}_segments"
    synthesis_data = store.get_synthesis_data(novel_id, chapter_id, owner_id=user.id)
    if not synthesis_data:
        synthesis_file = ROOT_DIR / "data" / "synthesis" / novel_id / f"chapter_{chapter_id}.json"
        if not synthesis_file.exists():
            raise HTTPException(status_code=404, detail="结构化数据不存在")
        with open(synthesis_file, "r", encoding="utf-8") as f:
            synthesis_data = json.load(f)

    segments = synthesis_data.get("segments", [])
    result = []
    for i, seg in enumerate(segments):
        seg_info = {
            "index": i,
            "type": seg.get("type", ""),
            "speaker": seg.get("speaker", ""),
            "has_audio": False,
            "audio_url": None,
            "duration_sec": None,
            "text_preview": (seg.get("text", "") or "")[:80],
        }
        seg_file = segments_dir / f"segment_{i:04d}.wav"
        if seg_file.exists():
            try:
                info = sf.info(str(seg_file))
                duration = info.duration
            except Exception:
                duration = None
            seg_info["has_audio"] = True
            seg_info["audio_url"] = f"/api/novels/{novel_id}/tts/{chapter_id}/audio/segment/{i}"
            seg_info["duration_sec"] = round(duration, 1) if duration else None

        if seg.get("type") == "dialogue":
            seg_info["speaker"] = seg.get("speaker", "")
            seg_info["emotion"] = seg.get("emotion", "")

        result.append(seg_info)

    return result


# ── 段落重生成 / 恢复（arq enqueue） ──

@router.post("/novels/{novel_id}/tts/{chapter_id}/segment/{segment_idx}")
async def regenerate_segment(
    novel_id: str,
    chapter_id: int,
    segment_idx: int,
    body: dict = None,
    user: User = Depends(get_current_user),
):
    """重新生成单段落（异步任务）"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    # 段落重生成前先把可能的 text/speaker/emotion 修改持久化到 DB
    if body:
        synth_data = store.get_synthesis_data(novel_id, chapter_id, owner_id=user.id)
        if synth_data:
            segments = synth_data.get("segments", [])
            if 0 <= segment_idx < len(segments):
                modified = False
                if body.get("speaker") is not None:
                    segments[segment_idx]["speaker"] = body["speaker"]; modified = True
                if body.get("voice_id") is not None:
                    segments[segment_idx]["voice_id"] = body["voice_id"]; modified = True
                if body.get("emotion") is not None:
                    segments[segment_idx]["emotion"] = body["emotion"]; modified = True
                if body.get("text") is not None:
                    segments[segment_idx]["text"] = body["text"]; modified = True
                if modified:
                    store.save_synthesis_data(novel_id, chapter_id, segments, owner_id=user.id)

    from arq import create_pool
    redis = await create_pool(REDIS_SETTINGS)
    try:
        job = await redis.enqueue_job(
            JOB_SYNTHESIZE_SEGMENT,
            novel_id, chapter_id, segment_idx, user.id,
            _job_id=f"seg:{novel_id}:{chapter_id}:{segment_idx}",
        )
        if job is None:
            raise HTTPException(status_code=409, detail="该段落正在生成中")
    finally:
        await redis.close()

    return {"task_id": f"seg:{novel_id}:{chapter_id}:{segment_idx}", "status": "running"}


@router.post("/novels/{novel_id}/tts/{chapter_id}/segment/{segment_idx}/restore")
async def restore_segment_backup(
    novel_id: str,
    chapter_id: int,
    segment_idx: int,
    user: User = Depends(get_current_user),
):
    """恢复段落音频备份（撤销上次重新生成）"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    from ..tts.segment_manager import restore_segment_backup as _restore
    ok = _restore(novel_id, chapter_id, segment_idx)
    if not ok:
        raise HTTPException(status_code=404, detail="没有可恢复的备份")
    return {"message": "已恢复旧版音频"}


# ── 合并 ──

@router.post("/novels/{novel_id}/tts/{chapter_id}/merge")
async def merge_segments(
    novel_id: str,
    chapter_id: int,
    user: User = Depends(get_current_user),
):
    """合并章节所有段落音频为最终 WAV"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    synth_data = store.get_synthesis_data(novel_id, chapter_id, owner_id=user.id)
    if not synth_data:
        synth_file = ROOT_DIR / "data" / "synthesis" / novel_id / f"chapter_{chapter_id}.json"
        if not synth_file.exists():
            raise HTTPException(status_code=404, detail="结构化数据不存在")
        with open(synth_file, "r", encoding="utf-8") as f:
            synth_data = json.load(f)

    segments = synth_data.get("segments", [])
    segments_dir = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}_segments"
    if not segments_dir.exists():
        raise HTTPException(status_code=400, detail="请先生成段落音频")

    paths = assemble_segments_with_pauses(segments_dir, segments)
    if not paths:
        raise HTTPException(status_code=400, detail="没有可合并的音频文件")

    output_dir = ROOT_DIR / "data" / "audio" / novel_id
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"chapter_{chapter_id}.wav"

    if not merge_chapter(paths, str(output_file)):
        raise HTTPException(status_code=500, detail="音频合并失败")

    store.update_chapter_audio(novel_id, chapter_id, str(output_file), owner_id=user.id)

    return {
        "message": "合并完成",
        "audio_url": f"/api/novels/{novel_id}/tts/{chapter_id}/audio",
    }
