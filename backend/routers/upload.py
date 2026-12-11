"""文件上传路由"""
import json
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends

from ..storage.db_store import store
from ..config import ROOT_DIR
from ..auth.dependencies import get_current_user
from ..auth.dependencies import UserInfo as User

router = APIRouter(tags=["upload"])

# 最大文件大小限制：100MB
MAX_FILE_SIZE = 100 * 1024 * 1024


def _load_voice_map() -> dict:
    """加载全局 voice_map.json（旁白音色校验用）"""
    p = ROOT_DIR / "zhongzi" / "clone" / "voice_map.json"
    if not p.exists():
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _validate_narration_voice(voice_id: str) -> str:
    """校验 voice_id 是否是合法的旁白音色

    Returns:
        通过校验的 voice_id（默认回退 audiobook_male_1）

    Raises:
        HTTPException 400 找不到 voice_id 或 category 不是 narration
    """
    fallback = "audiobook_male_1"
    if not voice_id:
        return fallback
    vm = _load_voice_map()
    info = vm.get(voice_id)
    if not info or not isinstance(info, dict):
        raise HTTPException(status_code=400, detail=f"音色 {voice_id} 不存在")
    if info.get("category") != "narration":
        raise HTTPException(status_code=400, detail=f"音色 {voice_id} 不是旁白专用音色")
    return voice_id


@router.post("/upload")
async def upload_novel(
    file: UploadFile = File(...),
    narration_voice_id: str = Form("audiobook_male_1"),
    user: User = Depends(get_current_user),
):
    """上传小说文件

    Args:
        file: 上传的文件（.txt格式）
        narration_voice_id: 旁白音色 ID（必须是 voice_map 中 category=narration 的）
        user: 当前登录用户

    Returns:
        小说信息（含 narration_voice_id）
    """
    # 校验旁白音色（失败抛 400）
    narration_voice_id = _validate_narration_voice(narration_voice_id)

    # 验证文件类型
    if not file.filename.endswith(".txt"):
        raise HTTPException(status_code=400, detail="只支持.txt格式的文件")

    # 读取文件内容
    content = await file.read()

    # 验证文件大小
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"文件大小超过限制（最大 {MAX_FILE_SIZE // (1024*1024)}MB）")

    # 验证文件内容为有效 UTF-8 文本
    try:
        content = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="文件编码错误，仅支持 UTF-8 编码的 .txt 文件")

    # 保留段落结构，只合并过多的空行
    import re
    content = re.sub(r'\n{3,}', '\n\n', content)

    # 转回 bytes 保存
    content = content.encode("utf-8")

    # 保存文件
    file_id = store.save_uploaded_file(content, file.filename)

    # 创建小说信息（关联当前用户）
    novel_data = {
        "id": file_id,
        "title": file.filename.replace(".txt", ""),
        "file_size": len(content),
        "status": "uploaded",
        "narration_voice_id": narration_voice_id,
    }

    # 保存到数据库，关联用户
    store.save_novel(novel_data, owner_id=user.id)

    return {
        "id": file_id,
        "title": novel_data["title"],
        "total_chapters": 0,
        "file_size": len(content),
        "status": "uploaded",
        "narration_voice_id": narration_voice_id,
        "owner_id": user.id,
    }


@router.get("/novels")
async def list_novels(
    user: User = Depends(get_current_user),
):
    """获取当前用户的小说列表"""
    novels = store.list_novels(owner_id=user.id)
    return [n for n in novels]


@router.get("/novels/{novel_id}")
async def get_novel_info(
    novel_id: str,
    user: User = Depends(get_current_user),
):
    """获取小说信息"""
    novel = store.get_novel(novel_id, owner_id=user.id)
    if not novel:
        raise HTTPException(status_code=404, detail="小说不存在")
    return novel


@router.delete("/novels/{novel_id}")
async def delete_novel(
    novel_id: str,
    user: User = Depends(get_current_user),
):
    """删除小说"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    # 取消相关任务（arq 在 Redis 里有 job_id，单独处理）
    try:
        from arq import create_pool
        from ..tasks import REDIS_SETTINGS
        import asyncio

        async def _cancel_redis_jobs():
            redis = await create_pool(REDIS_SETTINGS)
            try:
                # arq job_id 格式：tts:{novel_id}:{chapter_id} / seg:{novel_id}:{chapter_id}:{idx}
                patterns = [f"tts:{novel_id}:", f"seg:{novel_id}:"]
                for prefix in patterns:
                    # arq 在 sorted set 'arq:result' 存活跃 job 引用
                    job_ids = await redis.zrange("arq:result", 0, -1)
                    for jid in job_ids:
                        if any(prefix in jid for prefix in patterns):
                            await redis.zrem("arq:result", jid)
            finally:
                await redis.close()

        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.create_task(_cancel_redis_jobs())
            else:
                loop.run_until_complete(_cancel_redis_jobs())
        except RuntimeError:
            asyncio.run(_cancel_redis_jobs())
    except Exception as e:
        print(f"[WARNING] 取消 Redis 任务失败: {e}")

    # 兼容旧代码：从内存 dict 取消（如果有）
    try:
        from .analyze import task_statuses, auto_synthesize_tasks, design_voice_tasks
        from .analyze import task_statuses_lock, auto_synthesize_tasks_lock, design_voice_tasks_lock
        related_task_ids = [
            f"analyze_{novel_id}",
            f"auto_{novel_id}",
            f"design_voices_{novel_id}",
        ]
        for d, lock in [
            (task_statuses, task_statuses_lock),
            (auto_synthesize_tasks, auto_synthesize_tasks_lock),
            (design_voice_tasks, design_voice_tasks_lock),
        ]:
            with lock:
                for task_id in related_task_ids:
                    if task_id in d:
                        d[task_id]["status"] = "cancelled"
                        d[task_id]["error"] = "小说已删除"
    except Exception as e:
        print(f"[WARNING] 取消内存 dict 任务失败: {e}")

    store.delete_novel(novel_id, owner_id=user.id)
    return {"message": "删除成功"}


@router.put("/novels/{novel_id}/narration-voice")
async def update_narration_voice(
    novel_id: str,
    payload: dict,
    user: User = Depends(get_current_user),
):
    """更新小说的旁白音色

    Body: {"voice_id": "audiobook_male_1"}

    校验：voice_id 必须存在于 voice_map.json 且 category == "narration"。
    """
    voice_id = (payload or {}).get("voice_id", "").strip()
    if not voice_id:
        raise HTTPException(status_code=400, detail="缺少 voice_id")

    # 校验旁白音色
    voice_id = _validate_narration_voice(voice_id)

    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    ok = store.update_novel(novel_id, {"narration_voice_id": voice_id}, owner_id=user.id)
    if not ok:
        raise HTTPException(status_code=500, detail="更新失败")

    return {"message": "旁白音色已更新", "narration_voice_id": voice_id}
