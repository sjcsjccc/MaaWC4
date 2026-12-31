@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo 未找到虚拟环境 .venv\Scripts\python.exe，请先参考 README.md 创建虚拟环境并安装依赖。
    pause
    exit /b 1
)
echo ============================================
echo   MaaWC4 - 1943 挑战征服 古巴挂机跳过脚本
echo ============================================
echo 按 Ctrl+C 可随时安全停止。
echo.
.\.venv\Scripts\python.exe tools\run_cli.py --task WC4_Conquest1943Cuba
pause
