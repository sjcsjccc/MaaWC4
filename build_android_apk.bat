@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo 未找到虚拟环境 .venv\Scripts\python.exe，请先执行: python -m venv .venv ^&^& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    goto :fail
)
echo [1/4] 同步最新资源到 Android 打包目录...
.\.venv\Scripts\python.exe -c "import shutil; from pathlib import Path; dst=Path('android/pi_assets/resource'); shutil.rmtree(dst, ignore_errors=True); shutil.copytree('assets/resource', dst, ignore=shutil.ignore_patterns('__pycache__','*.pyc'))"
if errorlevel 1 goto :fail

echo [2/4] 同步 Android interface.json 并映射临时盘符...
.\.venv\Scripts\python.exe tools\package_release.py --sync-android-interface
if errorlevel 1 goto :fail
set "BUILD_VERSION_NAME="
for /f "delims=" %%V in ('.\.venv\Scripts\python.exe -c "import json; from pathlib import Path; print(json.loads(Path(\"android/pi_assets/interface.json\").read_text(encoding=\"utf-8\"))[\"version\"])"') do set "BUILD_VERSION_NAME=%%V"
if not defined BUILD_VERSION_NAME goto :fail
.\.venv\Scripts\python.exe tools\update_defaults.py android android\MaaFwApp
if errorlevel 1 goto :fail
set "SUBST_DRIVE="
for %%D in (Z Y X W V U T S R Q P O N M L K J I H G F E D) do (
    if not defined SUBST_DRIVE (
        if not exist "%%D:\" (
            subst %%D: "%~dp0android" >nul 2>&1
            if not errorlevel 1 set "SUBST_DRIVE=%%D:"
        )
    )
)
if not defined SUBST_DRIVE (
    echo 无法找到空闲盘符用于 subst 映射，请释放一个盘符后重试。
    goto :fail
)
set "ANDROID_HOME=%SUBST_DRIVE%\sdk"
set "GRADLE_USER_HOME=%SUBST_DRIVE%\.gradle"

echo [3/4] 交叉编译轻量原生导出组件 libwc4export.so (arm64-v8a, 动态链接 libc++_shared.so)...
.\.venv\Scripts\python.exe tools\build_native_agent.py --android-home "%ANDROID_HOME%" --source "%SUBST_DRIVE%\native_agent\wc4_export_agent.cpp" --so-dir "%SUBST_DRIVE%\MaaFwApp\app\src\main\jniLibs\arm64-v8a" --out "%SUBST_DRIVE%\agent-dist\arm64-v8a\jniLibs\libwc4export.so"
if errorlevel 1 goto :fail

echo 编译 arm64-v8a 正式签名版 MaaWC4 APK...
pushd "%SUBST_DRIVE%\MaaFwApp"
call .\gradlew.bat :app:assembleRelease --no-daemon -Pbuild.versionName=%BUILD_VERSION_NAME%
set "BUILD_ERR=%ERRORLEVEL%"
popd
subst %SUBST_DRIVE% /D >nul 2>&1
set "SUBST_DRIVE="
if not "%BUILD_ERR%"=="0" goto :fail

set "APK_NAME=MaaWC4-android-arm64-v8a-v%BUILD_VERSION_NAME%.apk"
echo [4/4] 导出成品 APK 到 release\%APK_NAME%...
if not exist "release" mkdir "release"
copy /Y "android\MaaFwApp\app\build\outputs\apk\release\app-release.apk" "release\%APK_NAME%" >nul
if errorlevel 1 goto :fail
echo.
echo 打包成功: %~dp0release\%APK_NAME%
pause
exit /b 0

:fail
if defined SUBST_DRIVE subst %SUBST_DRIVE% /D >nul 2>&1
echo 打包失败，请检查上方日志。
pause
exit /b 1
