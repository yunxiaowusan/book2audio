@echo off
chcp 65001 >nul
echo ========================================
echo VoxCPM2 本地语音模型安装脚本
echo ========================================
echo.

echo 正在检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo Python未安装，请先安装Python 3.10+
    pause
    exit /b 1
)

echo 正在检查pip...
pip --version >nul 2>&1
if errorlevel 1 (
    echo pip未安装，请先安装pip
    pause
    exit /b 1
)

echo.
echo 请选择下载方式:
echo 1. 从魔塔社区下载（推荐，国内速度快）
echo 2. 从HuggingFace下载
echo 3. 从GitHub克隆
echo.
set /p choice="请输入选项 (1/2/3): "

if "%choice%"=="1" (
    echo.
    echo 正在从魔塔社区下载...
    echo.
    python download_voxcpm2.py
) else if "%choice%"=="2" (
    echo.
    echo 正在从HuggingFace下载...
    echo.
    pip install voxcpm
) else if "%choice%"=="3" (
    echo.
    echo 正在从GitHub克隆...
    echo.
    if not exist "VoxCPM" (
        git clone https://github.com/OpenBMB/VoxCPM.git
    )
    cd VoxCPM
    pip install -e .
    cd ..
) else (
    echo 无效的选项，请重新运行
    pause
    exit /b 1
)

echo.
echo ========================================
echo 安装完成！
echo ========================================
echo.
echo 使用方法：
echo 1. Python API:
echo    import voxcpm
echo    voxcpm.tts("你好，世界！", output="demo.wav")
echo.
echo 2. 命令行:
echo    voxcpm tts --text "你好，世界！" --output demo.wav
echo.
echo 3. 网页演示:
echo    cd VoxCPM
echo    python app.py
echo.
echo 注意：首次运行会自动下载模型权重（约4GB）
echo ========================================

pause
