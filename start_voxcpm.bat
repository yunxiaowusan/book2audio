@echo off
cd /d "%~dp0"

title Novel TTS Server
echo Novel TTS Server - http://localhost:58000
echo.

if not exist "venv312\Scripts\python.exe" (
    echo [ERROR] venv312 not found
    pause
    exit /b 1
)

if "%MINIMAX_API_KEY%"=="" (
    echo [WARN] MINIMAX_API_KEY not set
)

venv312\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 58000

echo Server stopped
pause
