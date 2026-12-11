@echo off
cd /d "%~dp0"

echo ========================================
echo   Novel TTS - Start All Services
echo ========================================
echo.

if not exist "venv312\Scripts\python.exe" (
    echo [ERROR] venv312 not found
    pause
    exit /b 1
)

if not exist "config.json" (
    echo [ERROR] config.json not found
    pause
    exit /b 1
)

echo Reading ports from config.json...
for /f %%i in ('powershell -Command "(Get-Content config.json -Encoding UTF8 | ConvertFrom-Json).server.admin_port"') do set ADMIN_PORT=%%i
for /f %%i in ('powershell -Command "(Get-Content config.json -Encoding UTF8 | ConvertFrom-Json).server.api_port"') do set API_PORT=%%i
for /f %%i in ('powershell -Command "(Get-Content config.json -Encoding UTF8 | ConvertFrom-Json).server.payment_port"') do set PAYMENT_PORT=%%i
for /f %%i in ('powershell -Command "(Get-Content config.json -Encoding UTF8 | ConvertFrom-Json).server.user_frontend_port"') do set USER_FE_PORT=%%i
for /f %%i in ('powershell -Command "(Get-Content config.json -Encoding UTF8 | ConvertFrom-Json).server.admin_frontend_port"') do set ADMIN_FE_PORT=%%i
echo   API Backend:     port %API_PORT%
echo   Django Admin:    port %ADMIN_PORT%
echo   Payment Service: port %PAYMENT_PORT%
echo   User Frontend:   port %USER_FE_PORT%
echo   Admin Frontend:  port %ADMIN_FE_PORT%
echo.

echo [1/6] Starting Redis (arq queue + synthesis progress)...
if exist ".tools\redis\redis-server.exe" (
    start "Redis" cmd /k "cd .tools\redis && redis-server.exe"
    timeout /t 2 /nobreak >nul
) else (
    echo   [WARN] .tools\redis\redis-server.exe not found - skipping.
    echo          TTS synthesis needs Redis + arq worker; see tests\e2e\tts_e2e.py header.
)

echo [2/6] Starting User Frontend + API Backend (ports %USER_FE_PORT% + %API_PORT%)...
start "User-Frontend+API" cmd /k "cd user-frontend && npm run dev:full"
timeout /t 5 /nobreak >nul

echo [3/6] Starting Django Admin (port %ADMIN_PORT%)...
start "Django-Admin" cmd /k "cd admin_backend && ..\venv312\Scripts\python.exe manage.py runserver 0.0.0.0:%ADMIN_PORT% --noreload"
timeout /t 5 /nobreak >nul

echo [4/6] Starting Payment Service (port %PAYMENT_PORT%)...
start "Payment-Service" cmd /k "cd payment_service && ..\venv312\Scripts\python.exe main.py"
timeout /t 3 /nobreak >nul

echo [5/6] Starting arq Worker (TTS synthesis consumer)...
start "arq-Worker" cmd /k "venv312\Scripts\python.exe -m arq backend.tasks.WorkerSettings"
timeout /t 3 /nobreak >nul

echo [6/6] Starting Admin Frontend (port %ADMIN_FE_PORT%)...
start "Admin-Frontend" cmd /k "cd admin-frontend && npm run dev"
timeout /t 3 /nobreak >nul

echo.
echo ========================================
echo   All services started!
echo ========================================
echo.
echo   User Frontend:   http://localhost:%USER_FE_PORT% (含 API Backend)
echo   Admin Frontend:  http://localhost:%ADMIN_FE_PORT%
echo   Django Admin:    http://localhost:%ADMIN_PORT%
echo   Payment Service: http://localhost:%PAYMENT_PORT%
echo   Redis:           127.0.0.1:6379 (arq 队列 + 合成进度)
echo   arq Worker:      TTS 合成任务消费者
echo.
echo   User Login:      13800138000 / 123456
echo   Admin Login:     admin / 123456
echo.
echo   Press any key to close this window.
echo ========================================
pause >nul
