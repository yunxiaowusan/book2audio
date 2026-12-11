@echo off
cd /d "%~dp0"

echo ========================================
echo   Django Admin - Start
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

for /f %%i in ('powershell -Command "(Get-Content config.json -Encoding UTF8 | ConvertFrom-Json).server.admin_port"') do set ADMIN_PORT=%%i
echo Starting Django Admin on port %ADMIN_PORT%...
echo.

cd admin_backend
start "Django-Admin" cmd /k "..\venv312\Scripts\python.exe manage.py runserver 0.0.0.0:%ADMIN_PORT%"
echo Django Admin started. Window title: Django-Admin
echo.
pause
