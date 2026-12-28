@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
echo [1/3] 同步最新资源到 Android 打包目录...
.\.venv\Scripts\python.exe -c "import shutil; from pathlib import Path; dst=Path('android/pi_assets/resource'); shutil.rmtree(dst, ignore_errors=True); shutil.copytree('assets/resource', dst, ignore=shutil.ignore_patterns('__pycache__','*.pyc'))"
if errorlevel 1 goto :fail

echo [2/3] 编译 arm64-v8a 正式签名版 MaaWC4 APK...
set "BUILD_VERSION_NAME="
for /f "delims=" %%V in ('.\.venv\Scripts\python.exe -c "import json; print(json.load(open('android/pi_assets/interface.json', encoding='utf-8'))['version'])"') do set "BUILD_VERSION_NAME=%%V"
if not defined BUILD_VERSION_NAME goto :fail
.\.venv\Scripts\python.exe tools\update_defaults.py android android\MaaFwApp
if errorlevel 1 goto :fail
subst M: /D >nul 2>&1
subst M: "%~dp0android"
set "ANDROID_HOME=M:\sdk"
set "GRADLE_USER_HOME=M:\.gradle"
pushd "M:\MaaFwApp"
call .\gradlew.bat :app:assembleRelease --no-daemon
set "BUILD_ERR=%ERRORLEVEL%"
popd
subst M: /D >nul 2>&1
if not "%BUILD_ERR%"=="0" goto :fail

set "APK_NAME=MaaWC4-android-arm64-v8a-v%BUILD_VERSION_NAME%.apk"
echo [3/3] 导出成品 APK 到 release\%APK_NAME%...
if not exist "release" mkdir "release"
copy /Y "android\MaaFwApp\app\build\outputs\apk\release\app-release.apk" "release\%APK_NAME%" >nul
if errorlevel 1 goto :fail
echo.
echo 打包成功: %~dp0release\%APK_NAME%
pause
exit /b 0

:fail
echo 打包失败，请检查上方日志。
pause
exit /b 1
