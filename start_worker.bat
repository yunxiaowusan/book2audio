@echo off
chcp 65001 >nul
REM ========================================================
REM  arq worker 启动脚本
REM  监听 Redis 队列，拉取章节合成 / 段落重生成任务
REM  单 worker 串行执行（GPU 互斥）
REM ========================================================
cd /d %~dp0
title VoxCPM2 TTS Worker

if not exist venv312\Scripts\python.exe (
    echo [ERROR] 未找到 venv312\Scripts\python.exe，请先创建虚拟环境
    pause
    exit /b 1
)

echo.
echo ========================================================
echo  启动 arq worker...
echo  Redis: %REDIS_HOST%:%REDIS_PORT%
echo ========================================================
echo.

.\venv312\Scripts\python.exe -m arq backend.tasks.WorkerSettings

if errorlevel 1 (
    echo.
    echo [ERROR] worker 异常退出，5 秒后重启...
    timeout /t 5 /nobreak >nul
    goto :start
)

:start
echo [重启] 重新拉起 worker...
.\venv312\Scripts\python.exe -m arq backend.tasks.WorkerSettings
