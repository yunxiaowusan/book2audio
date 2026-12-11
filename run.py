"""应用入口：启动 FastAPI 服务器"""
import os
import sys

# PyInstaller 打包后，工作目录需要切换到解压目录
if getattr(sys, 'frozen', False):
    os.chdir(sys._MEIPASS)

# 显式导入 app，确保 PyInstaller 能找到 backend 包
from backend.main import app
from backend.config import config
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=config.get("server", {}).get("api_port", 8001),
        reload=False
    )
