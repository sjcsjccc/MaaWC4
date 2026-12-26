@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   MaaWC4 - 1943 挑战征服 古巴挂机跳过脚本
echo ============================================
echo 按 Ctrl+C 可随时安全停止。
echo.
.\.venv\Scripts\python.exe tools\run_cli.py --task WC4_Conquest1943Cuba
pause
