"""
打包脚本：将小说朗读软件打包为 Windows 部署目录

使用方法：
    python build_exe.py

输出目录 dist/novel-tts/ 可直接拷贝到其他 Windows 机器运行。
包含 VoxCPM2 本地模型（约 4.7GB）、音色库、前端文件、Python 运行时。
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist" / "novel-tts"


def clean():
    for d in ["build", "dist"]:
        p = ROOT / d
        if p.exists():
            print(f"清理: {p}")
            shutil.rmtree(p, ignore_errors=True)


def get_model_path():
    """查找 VoxCPM2 模型路径"""
    candidates = [
        ROOT / "models" / "OpenBMB" / "VoxCPM2",
        Path.home() / ".cache" / "modelscope" / "hub" / "models" / "OpenBMB" / "VoxCPM2",
    ]
    for p in candidates:
        if (p / "model.safetensors").exists():
            return p
    return None


def check_prerequisites():
    print("===== 环境检查 =====")
    model = get_model_path()
    if not model:
        print("[ERROR] 找不到 VoxCPM2 模型！请先运行 install_voxcpm2.bat 下载模型。")
        print("        模型应位于: ~/.cache/modelscope/hub/models/OpenBMB/VoxCPM2/")
        return False
    print(f"[OK] VoxCPM2 模型: {model}")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("[WARN] ffmpeg 未安装，将无法导出 MP3 格式")
    else:
        print(f"[OK] ffmpeg: {ffmpeg}")

    api_key = os.environ.get("MINIMAX_API_KEY", "")
    if not api_key:
        print("[WARN] MINIMAX_API_KEY 未设置，LLM 功能将不可用")
    else:
        print(f"[OK] MINIMAX_API_KEY: 已设置 ({len(api_key)} 字符)")

    return True


def build_exe():
    """用 PyInstaller 打包 exe"""
    print("\n===== PyInstaller 打包 =====")

    hidden_imports = [
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.middleware.wsgi",
        "multipart.multipart",
        "safetensors.torch",
        "soundfile._soundfile",
        "pydantic.json",
        "fastapi.staticfiles",
        "fastapi.responses",
        "starlette.middleware.cors",
        "voxcpm",
    ]

    datas = []

    # 前端静态文件（打包到 BUNDLE_DIR = _MEIPASS）
    frontend = ROOT / "frontend"
    if frontend.exists():
        datas.append((str(frontend), "frontend"))
        print(f"[OK] 前端文件: {frontend}")

    # VoxCPM2 模型（打包到 _MEIPASS/models/）
    model_path = get_model_path()
    if model_path:
        datas.append((str(model_path), "models/OpenBMB/VoxCPM2"))
        print(f"[OK] 模型打包: {model_path}")

    # 配置文件
    for cfg in ["config.json", "chapter_rules.json", "exportTxtTocRule.json"]:
        p = ROOT / cfg
        if p.exists():
            datas.append((str(p), "."))
            print(f"[OK] 配置: {cfg}")

    # ffmpeg
    for bin_name in ["ffmpeg.exe", "ffprobe.exe"]:
        path = shutil.which(bin_name)
        if path:
            datas.append((path, "."))

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", "novel-tts",
        "--onedir",
        "--console",
        "--clean",
        "--noconfirm",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
    ]

    for mod in hidden_imports:
        cmd.extend(["--hidden-import", mod])

    # 排除不必要模块（减小体积）
    excludes = ["tkinter", "matplotlib", "scipy", "PIL", "notebook", "pandas",
                "IPython", "jupyter", "zmq", "qt", "PyQt", "PySide"]
    for mod in excludes:
        cmd.extend(["--exclude-module", mod])

    for src, dst in datas:
        cmd.extend(["--add-data", f"{src}{os.pathsep}{dst}"])

    cmd.append(str(ROOT / "run.py"))

    print(f"\n执行: PyInstaller --onedir ...")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print(f"\n[ERROR] PyInstaller 打包失败，返回码: {result.returncode}")
        sys.exit(1)

    print("[OK] PyInstaller 打包完成")


def copy_runtime_files():
    """复制运行时需要的文件到 dist 目录"""
    print("\n===== 复制运行时文件 =====")
    DIST.mkdir(parents=True, exist_ok=True)

    # 音色库
    zhongzi = ROOT / "zhongzi"
    if zhongzi.exists():
        dst = DIST / "zhongzi"
        if not dst.exists():
            shutil.copytree(zhongzi, dst)
            print(f"[OK] 音色库: {dst}")
        else:
            print(f"[SKIP] 音色库已存在")

    # 数据目录模板（空目录）
    for d in ["uploads", "chapters", "characters", "synthesis", "audio"]:
        (DIST / "data" / d).mkdir(parents=True, exist_ok=True)
    print(f"[OK] 数据目录: {DIST / 'data'}")

    # 启动脚本
    bat = DIST / "启动小说朗读.bat"
    bat.write_text("""@echo off
chcp 65001 >nul
title 小说朗读软件
echo ========================================
echo   小说朗读软件 - Novel TTS
echo ========================================
echo.
echo   前端地址: http://localhost:8001
echo   API文档: http://localhost:8001/docs
echo.
echo   按 Ctrl+C 停止服务
echo ========================================
echo.

:: 检查 API Key
if "%MINIMAX_API_KEY%"=="" (
    echo [WARNING] 未设置 MINIMAX_API_KEY 环境变量
    echo   请设置: set MINIMAX_API_KEY=你的API密钥
    echo   LLM 智能分析功能将不可用
    echo.
)

:: 启动
novel-tts.exe
pause
""", encoding="utf-8")
    print(f"[OK] 启动脚本: {bat}")

    # 使用说明
    readme = DIST / "部署说明.txt"
    readme.write_text("""========================================
  小说朗读软件 - 部署说明
========================================

系统要求：
  - Windows 10/11 64位
  - NVIDIA 显卡，显存 >= 8GB
  - 已安装 NVIDIA 显卡驱动

使用方法：
  1. 双击「启动小说朗读.bat」
  2. 浏览器打开 http://localhost:8001
  3. 上传 .txt 小说文件开始使用

首次启动时模型加载需要约 2 分钟，请耐心等待。

LLM 智能分析（人物识别、结构化等）：
  需要 MiniMax API Key，设置环境变量：
    set MINIMAX_API_KEY=你的API密钥
  或在启动前设置系统环境变量。

数据存储：
  所有数据保存在 data/ 目录下。
  卸载时删除整个文件夹即可。

技术支持：
  查看日志: 启动窗口会显示运行日志
  API文档: http://localhost:8001/docs

========================================
""", encoding="utf-8")
    print(f"[OK] 说明文件: {readme}")


def main():
    print("=" * 60)
    print("  小说朗读软件 - 打包工具")
    print("=" * 60)
    print()

    if not check_prerequisites():
        sys.exit(1)

    clean()
    build_exe()
    copy_runtime_files()

    # 计算总大小
    total_size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
    print(f"\n===== 打包完成 =====")
    print(f"  输出目录: {DIST}")
    print(f"  总大小:   {total_size / (1024**3):.1f} GB")
    print(f"  启动方式: 双击 {DIST / '启动小说朗读.bat'}")
    print()
    print(f"  部署：将 {DIST.name} 整个文件夹拷贝到目标机器即可。")
    print("=" * 60)


if __name__ == "__main__":
    main()
