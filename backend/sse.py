"""SSE 事件通知 — 独立模块，避免循环导入"""
import asyncio
import json
import threading

_sse_queues: list = []
_sse_queues_lock = threading.Lock()


def notify_event(event_type: str, data: dict):
    msg = {"event": event_type, "data": data}
    dead = []
    with _sse_queues_lock:
        for q in _sse_queues:
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                dead.append(q)
        for q in dead:
            try:
                _sse_queues.remove(q)
            except ValueError:
                pass


async def sse_stream(request):
    """SSE 事件流生成器"""
    q = asyncio.Queue(maxsize=50)
    with _sse_queues_lock:
        _sse_queues.append(q)
    try:
        yield f"data: {json.dumps({'event': 'connected'}, ensure_ascii=False)}\n\n"
        while True:
            if await request.is_disconnected():
                break
            try:
                msg = await asyncio.wait_for(q.get(), timeout=30)
                yield f"data: {json.dumps(msg, ensure_ascii=False)}\n\n"
            except asyncio.TimeoutError:
                yield ":\n\n"
    finally:
        with _sse_queues_lock:
            try:
                _sse_queues.remove(q)
            except ValueError:
                pass
