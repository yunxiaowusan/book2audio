"""FastAPI应用入口"""
import json
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

from .routers import upload, analyze, synthesize, playback, tts, voices, auth, user
from .config import ROOT_DIR, BUNDLE_DIR, config
from .chapter_rules import get_rules
from .sse import notify_event, sse_stream  # noqa: F401 — re-export for other modules


# 创建FastAPI应用
app = FastAPI(
    title="小说朗读软件",
    description="基于MiniMax API的小说朗读软件，支持人名识别、音色分配和语音合成",
    version="2.0.0"
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# 注册路由
app.include_router(upload.router, prefix="/api")
app.include_router(analyze.router, prefix="/api")
app.include_router(synthesize.router, prefix="/api")
app.include_router(playback.router, prefix="/api")
app.include_router(tts.router, prefix="/api")
app.include_router(voices.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(user.router, prefix="/api")


@app.get("/api/health")
async def health_check():
    """健康检查接口"""
    return {"status": "ok", "message": "服务运行正常"}


@app.get("/api/config")
async def get_config():
    """获取配置信息"""
    # 复用模块顶部的 config 实例
    return {
        "chapter_pattern": config.chapter_pattern,
        "test_chapters": config.test_chapters,
        "tts_concurrency": config.tts_concurrency,
        "minimax_model": config.llm_model,
        "tts_model": config.tts_model
    }


@app.get("/api/chapter-rules")
async def get_chapter_rules():
    """获取章节匹配规则列表"""
    return get_rules()


@app.get("/api/events")
async def sse_events(request: Request):
    """SSE 事件流，后端有状态变化时主动推送给前端"""
    return StreamingResponse(sse_stream(request), media_type="text/event-stream")


# 挂载前端静态文件（CSS、JS等）— frozen模式下从 BUNDLE_DIR 读取
frontend_dir = BUNDLE_DIR / "frontend"
if not frontend_dir.exists():
    frontend_dir = ROOT_DIR / "frontend"
if frontend_dir.exists():
    app.mount("/css", StaticFiles(directory=str(frontend_dir / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(frontend_dir / "js")), name="js")


@app.get("/")
async def serve_frontend():
    """提供前端页面"""
    index_path = frontend_dir / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "前端页面不存在"}


@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    # 确保数据目录存在
    data_dirs = [
        "data/uploads",
        "data/audio"
    ]
    for d in data_dirs:
        (ROOT_DIR / d).mkdir(parents=True, exist_ok=True)

    # 初始化认证数据库
    from .auth.models import init_db
    init_db()

    # 初始化小说数据库
    from .models import init_novel_db
    init_novel_db()

    print("Novel TTS Server Started v2.0.0")
    print(f"Frontend: http://localhost:{config.user_frontend_port}")
    print(f"API Docs: http://localhost:{config.api_port}/docs")
