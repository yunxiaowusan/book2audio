"""播放路由"""
import os
import threading
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..storage.db_store import store

router = APIRouter(tags=["playback"])

# 全本音频缓存锁
_novel_audio_locks = {}
_novel_audio_locks_lock = threading.Lock()


def _get_novel_audio_lock(novel_id: str) -> threading.Lock:
    """获取小说音频生成锁"""
    with _novel_audio_locks_lock:
        if novel_id not in _novel_audio_locks:
            _novel_audio_locks[novel_id] = threading.Lock()
        return _novel_audio_locks[novel_id]


@router.get("/novels/{novel_id}/audio/full")
async def get_full_novel_audio(novel_id: str):
    """获取完整小说音频

    Args:
        novel_id: 小说ID

    Returns:
        音频文件
    """
    # 获取所有章节
    chapters = store.get_chapters(novel_id)
    if not chapters:
        raise HTTPException(status_code=404, detail="没有找到章节")

    # 检查所有章节音频是否存在
    chapter_paths = []
    for chapter in chapters:
        audio_path = store.get_chapter_audio_path(novel_id, chapter["id"])
        if not os.path.exists(audio_path):
            raise HTTPException(
                status_code=400,
                detail=f"章节 {chapter['id']} 的音频尚未合成"
            )
        chapter_paths.append(audio_path)

    output_dir = store.data_dir / "audio" / novel_id
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = str(output_dir / "full_novel.flac")

    # 检查缓存：如果全本音频已存在且比所有章节音频都新，直接返回
    if os.path.exists(output_path):
        full_audio_mtime = os.path.getmtime(output_path)
        all_chapters_newer = any(
            os.path.getmtime(chapter_path) > full_audio_mtime
            for chapter_path in chapter_paths
        )
        if not all_chapters_newer:
            return FileResponse(
                output_path,
                media_type="audio/flac",
                filename=f"{novel_id}_full.flac"
            )

    # 使用锁防止并发生成
    audio_lock = _get_novel_audio_lock(novel_id)
    if not audio_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="全本音频正在生成中，请稍后重试")

    try:
        # 合并所有章节音频
        from ..tts.merger import merge_chapters
        merge_chapters(chapter_paths, output_path)

        return FileResponse(
            output_path,
            media_type="audio/flac",
            filename=f"{novel_id}_full.flac"
        )
    finally:
        audio_lock.release()
