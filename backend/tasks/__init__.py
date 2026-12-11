"""arq 任务定义 + Worker 配置

启动 worker：
    python -m arq backend.tasks.WorkerSettings

或在 Windows 下：
    start_worker.bat
"""
from arq.connections import RedisSettings

from ..config import config
from .synthesis import synthesize_chapter_task, synthesize_segment_task


def _build_redis_settings() -> RedisSettings:
    return RedisSettings(
        host=config.redis_host,
        port=config.redis_port,
        password=config.redis_password or None,
        database=config.redis_db,
    )


REDIS_SETTINGS = _build_redis_settings()

# Job 名常量（API 端 enqueue 用）
JOB_SYNTHESIZE_CHAPTER = "synthesize_chapter_task"
JOB_SYNTHESIZE_SEGMENT = "synthesize_segment_task"


class WorkerSettings:
    """arq Worker 配置

    关键隔离配置：
    - max_jobs=1：单 worker 进程内串行，避免 GPU 抢用
    - job_timeout=3600：单章最多 1 小时
    - max_tries=2：失败重试 1 次
    """
    functions = [synthesize_chapter_task, synthesize_segment_task]
    redis_settings = REDIS_SETTINGS

    # ── 隔离关键配置 ──
    max_jobs = 1                # 单 worker 串行（GPU 互斥）
    job_timeout = 3600          # 单章 1 小时超时
    health_check_interval = 30  # 30s 心跳
    retry_jobs = True
    max_tries = 2

    keep_result = 86400         # job 结果保留 1 天

    # ── 启动 / 关闭钩子 ──
    async def on_startup(ctx):
        """Worker 启动时预热 VoxCPM2 模型"""
        from ..tts.voxcpm_synthesizer import get_synthesizer
        try:
            synth = get_synthesizer()
            if synth is None:
                print("[Worker] WARNING: VoxCPM2 模型预热失败")
            else:
                print("[Worker] VoxCPM2 模型预热完成")
        except Exception as e:
            print(f"[Worker] VoxCPM2 预热异常: {e}")

    async def on_shutdown(ctx):
        """Worker 关闭时清理"""
        print("[Worker] 关闭中...")
