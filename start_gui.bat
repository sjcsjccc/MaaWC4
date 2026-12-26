@echo off
chcp 65001 >nul
cd /d "%~dp0"
.\.venv\Scripts\python.exe tools\sync_gui.py
start "" /D "%~dp0gui" "%~dp0gui\MFAAvalonia.exe"
