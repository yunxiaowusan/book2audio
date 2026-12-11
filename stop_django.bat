@echo off
echo Stopping Django Admin...
taskkill /FI "WINDOWTITLE eq Django-Admin*" /F >nul 2>&1
if %errorlevel%==0 (
    echo Django Admin stopped.
) else (
    echo Django Admin was not running.
)
pause
