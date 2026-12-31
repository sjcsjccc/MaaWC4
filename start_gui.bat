@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo 未找到虚拟环境 .venv\Scripts\python.exe，请先参考 README.md 创建虚拟环境并安装依赖。
    pause
    exit /b 1
)
.\.venv\Scripts\python.exe tools\sync_gui.py
if errorlevel 1 (
    pause
    exit /b 1
)
if not exist "gui\MFAAvalonia.exe" (
    echo 未找到 gui\MFAAvalonia.exe，请先将 MFAAvalonia 发布文件放入 gui 目录。
    pause
    exit /b 1
)
start "" /D "%~dp0gui" "%~dp0gui\MFAAvalonia.exe"
