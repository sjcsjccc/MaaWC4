@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
echo [1/4] 同步最新资源到 Android 打包目录...
.\.venv\Scripts\python.exe -c "import shutil; from pathlib import Path; dst=Path('android/pi_assets/resource'); shutil.rmtree(dst, ignore_errors=True); shutil.copytree('assets/resource', dst, ignore=shutil.ignore_patterns('__pycache__','*.pyc'))"
if errorlevel 1 goto :fail

echo [2/4] 同步 Android interface.json 并映射临时盘符...
.\.venv\Scripts\python.exe tools\package_release.py --sync-android-interface
if errorlevel 1 goto :fail
set "BUILD_VERSION_NAME="
for /f "delims=" %%V in ('.\.venv\Scripts\python.exe -c "import json; print(json.load(open('android/pi_assets/interface.json', encoding='utf-8'))['version'])"') do set "BUILD_VERSION_NAME=%%V"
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
set "NDK_VER=28.2.13676358"
if not exist "%ANDROID_HOME%\ndk\%NDK_VER%" (
    for /f "delims=" %%N in ('dir /b /ad /on "%ANDROID_HOME%\ndk" 2^>nul') do set "NDK_VER=%%N"
)
set "NDK_BIN=%ANDROID_HOME%\ndk\%NDK_VER%\toolchains\llvm\prebuilt\windows-x86_64\bin"
set "NDK_CXX=%NDK_BIN%\aarch64-linux-android24-clang++.cmd"
set "NDK_READELF=%NDK_BIN%\llvm-readelf.exe"
set "NDK_NM=%NDK_BIN%\llvm-nm.exe"
set "AGENT_SO_DIR=%SUBST_DRIVE%\MaaFwApp\app\src\main\jniLibs\arm64-v8a"
set "AGENT_OUT_DIR=%SUBST_DRIVE%\agent-dist\arm64-v8a\jniLibs"
if not exist "%NDK_CXX%" (
    echo 未找到 NDK 编译器: %NDK_CXX%
    goto :fail
)
if not exist "%AGENT_SO_DIR%\libMaaAgentServer.so" (
    echo 未找到 libMaaAgentServer.so: %AGENT_SO_DIR%\libMaaAgentServer.so
    goto :fail
)
if not exist "%AGENT_OUT_DIR%" mkdir "%AGENT_OUT_DIR%"
call "%NDK_CXX%" -std=c++17 -O2 -Wall -Wextra -fPIE -pie -Wl,-z,max-page-size=16384 -Wl,--build-id=sha1 -o "%AGENT_OUT_DIR%\libwc4export.so" "%SUBST_DRIVE%\native_agent\wc4_export_agent.cpp" -L"%AGENT_SO_DIR%" -lMaaAgentServer
if errorlevel 1 goto :fail
"%NDK_READELF%" -d "%AGENT_OUT_DIR%\libwc4export.so" | findstr /C:"libMaaAgentServer.so" >nul
if errorlevel 1 (
    echo libwc4export.so 缺少 NEEDED: libMaaAgentServer.so
    goto :fail
)
"%NDK_READELF%" -d "%AGENT_OUT_DIR%\libwc4export.so" | findstr /C:"libc++_shared.so" >nul
if errorlevel 1 (
    echo libwc4export.so 缺少 NEEDED: libc++_shared.so
    goto :fail
)
"%NDK_NM%" -D --defined-only -C "%AGENT_OUT_DIR%\libwc4export.so" | findstr /R /C:"use_facet" /C:"__cxa_throw" >nul
if not errorlevel 1 (
    echo libwc4export.so 异常导出了 libc++/libc++abi 运行时符号!
    goto :fail
)

echo 编译 arm64-v8a 正式签名版 MaaWC4 APK...
pushd "%SUBST_DRIVE%\MaaFwApp"
call .\gradlew.bat :app:assembleRelease --no-daemon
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
