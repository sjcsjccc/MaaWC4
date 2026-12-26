@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [1/3] 同步最新资源到 Android 打包目录...
.\.venv\Scripts\python.exe -c "import shutil; from pathlib import Path; dst=Path('android/pi_assets/resource'); shutil.rmtree(dst, ignore_errors=True); shutil.copytree('assets/resource', dst, ignore=shutil.ignore_patterns('__pycache__','*.pyc'))"
if errorlevel 1 goto :fail

echo [2/3] 编译 arm64-v8a 正式签名版 MaaWC4 APK...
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

echo [3/3] 导出成品 APK 到 release\MaaWC4-android-arm64-v8a-v0.2.1.apk...
if not exist "release" mkdir "release"
copy /Y "android\MaaFwApp\app\build\outputs\apk\release\app-release.apk" "release\MaaWC4-android-arm64-v8a-v0.2.1.apk" >nul
echo.
echo 打包成功: %~dp0release\MaaWC4-android-arm64-v8a-v0.2.1.apk
pause
exit /b 0

:fail
echo 打包失败，请检查上方日志。
pause
exit /b 1
