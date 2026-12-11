"""arq 共享 Redis 客户端工厂（API 进程 + Worker 进程都用）"""
import redis.asyncio as aioredis
import redis as sync_redis

from ..config import config


def make_async_redis():
    """创建异步 Redis 客户端（API 端 enqueue 用）"""
    return aioredis.Redis(
        host=config.redis_host,
        port=config.redis_port,
        password=config.redis_password or None,
        db=config.redis_db,
        decode_responses=True,
    )


def make_sync_redis():
    """创建同步 Redis 客户端（Worker 内 run_in_executor 里写进度用）"""
    return sync_redis.Redis(
        host=config.redis_host,
        port=config.redis_port,
        password=config.redis_password or None,
        db=config.redis_db,
        decode_responses=True,
    )


# ── 进度键命名约定 ──
def progress_key(novel_id: str, chapter_id: int) -> str:
    return f"tts:progress:{novel_id}:{chapter_id}"
