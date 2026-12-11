@echo off

echo Stopping all services...

taskkill /FI "WINDOWTITLE eq User-Frontend+API*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Django-Admin*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Payment-Service*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Admin-Frontend*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq arq-Worker*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Redis*" /F >nul 2>&1

echo.
echo All services stopped.
pause
