@echo off
cd /d "%~dp0"

echo ========================================
echo   Initialize Django Admin Backend
echo ========================================
echo.

if not exist "venv312\Scripts\python.exe" (
    echo [ERROR] venv312 not found
    pause
    exit /b 1
)

echo [1/3] Running migrations...
cd admin_backend
..\venv312\Scripts\python.exe manage.py migrate
if errorlevel 1 (
    echo [ERROR] Migration failed
    pause
    exit /b 1
)

echo.
echo [2/3] Creating admin user...
..\venv312\Scripts\python.exe manage.py shell -c "
from apps.system.models import AdminUser
from django.contrib.auth.hashers import make_password
if not AdminUser.objects.filter(username='admin').exists():
    AdminUser.objects.create(username='admin', password=make_password('123456'), name='Super Admin', is_superuser=True, is_active=True)
    print('Admin user created: admin/123456')
else:
    print('Admin user already exists')
"

echo.
echo [3/3] Done!
echo.
echo   Default admin account: admin / 123456
echo.
pause
