"""合成相关 arq 任务

设计要点：
- 任务函数是 async（arq 要求），但实际工作在 run_in_executor 里跑（因为 voxcpm 是阻塞调用）
- 进度状态写入 Redis Hash，前端通过 /api/novels/.../tts/.../status 读
- 失败时 arq 自动重试（max_tries=2）
- arq 0.28 ctx 是 dict，'_ctx' 保留以匹配 arq 签名（实际不用，所有 IO 走自己的 Redis 客户端）
"""
import asyncio
import traceback

from ..storage.db_store import store  # noqa: F401 — 保持模块级 import 给后续用
from ..sse import notify_event
from .redis_client import make_sync_redis, progress_key


# ── 进度状态读写（同步 Redis，run_in_executor 里调用） ──

_sync_redis = None


def _get_sync_redis():
    """惰性初始化同步 Redis 客户端（每 worker 进程一个）"""
    global _sync_redis
    if _sync_redis is None:
        _sync_redis = make_sync_redis()
    return _sync_redis


def write_progress(novel_id: str, chapter_id: int, **fields):
    """写进度到 Redis（供前端轮询 / SSE 用）"""
    r = _get_sync_redis()
    key = progress_key(novel_id, chapter_id)
    if fields:
        r.hset(key, mapping={k: str(v) for k, v in fields.items()})
    r.expire(key, 86400)  # 1 天过期


def read_progress(novel_id: str, chapter_id: int) -> dict:
    """读进度"""
    r = _get_sync_redis()
    return r.hgetall(progress_key(novel_id, chapter_id)) or {}


# ── 任务定义 ──

async def synthesize_chapter_task(
    _ctx,
    novel_id: str,
    chapter_id: int,
    owner_id: str,
):
    """合成整章（带 checkpoint）

    Args:
        _ctx: arq 上下文（保留参数位）
        novel_id: 小说 ID
        chapter_id: 章节 ID
        owner_id: 用户 ID（数据隔离用）
    """
    from ..tts.pipeline import run_synthesis_with_checkpoint

    write_progress(novel_id, chapter_id,
                   status="running", current_step="加载合成器", progress=5)
    notify_event("tts_started", {"novel_id": novel_id, "chapter_id": chapter_id})

    try:
        loop = asyncio.get_running_loop()
        # 进度回调：同步函数里写 Redis
        def progress_cb(pct, step):
            write_progress(novel_id, chapter_id, progress=pct, current_step=step)

        await loop.run_in_executor(
            None,
            run_synthesis_with_checkpoint,
            novel_id, chapter_id, owner_id, progress_cb,
        )

        write_progress(novel_id, chapter_id,
                       status="completed", progress=100, current_step="合成完成")
        notify_event("tts_completed", {"novel_id": novel_id, "chapter_id": chapter_id})

    except Exception as e:
        err = str(e)[:300]
        write_progress(novel_id, chapter_id,
                       status="failed", error=err, current_step="合成失败")
        notify_event("tts_failed", {"novel_id": novel_id, "chapter_id": chapter_id, "error": err})
        traceback.print_exc()
        raise  # 让 arq 知道失败，决定是否重试


async def synthesize_segment_task(
    _ctx,
    novel_id: str,
    chapter_id: int,
    segment_idx: int,
    owner_id: str,
):
    """重新生成单段落（原子操作）

    Args:
        _ctx: arq 上下文
        novel_id: 小说 ID
        chapter_id: 章节 ID
        segment_idx: 段落索引
        owner_id: 用户 ID
    """
    from ..tts.segment_manager import regenerate_segment_atomic

    write_progress(novel_id, chapter_id,
                   status="running",
                   current_step=f"生成段落 {segment_idx}",
                   progress=10)

    try:
        loop = asyncio.get_running_loop()
        ok = await loop.run_in_executor(
            None, regenerate_segment_atomic,
            novel_id, chapter_id, segment_idx, owner_id,
        )
        status = "completed" if ok else "failed"
        write_progress(novel_id, chapter_id,
                       status=status, progress=100,
                       current_step=f"段落 {segment_idx} {'完成' if ok else '失败'}")
    except Exception as e:
        write_progress(novel_id, chapter_id,
                       status="failed", error=str(e)[:300],
                       current_step=f"段落 {segment_idx} 异常")
        traceback.print_exc()
        raise
