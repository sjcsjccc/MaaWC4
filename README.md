# MaaWC4 — 《世界征服者4》自动化助手

基于 **[MaaFramework](https://github.com/MaaXYZ/MaaFramework)** 构建的《世界征服者4》（World Conqueror 4，谷歌国际服 `com.easytech.wc4.android`）图像识别与自动化助手，同时提供 **Windows 桌面版（MFAAvalonia）** 与 **Android 手机版（MaaFwApp + Shizuku 免 Root）**。

> **免责声明**：本项目仅基于外部画面图像识别与系统模拟触控，用于学习 MaaFramework 自动化框架与技术交流，**不修改游戏内存、不篡改游戏客户端、不拦截或伪造网络封包**。请遵守游戏用户协议，使用本项目产生的一切风险由使用者自行承担。

---

## 已实测可用功能

- **1943 挑战征服 · 古巴挂机跳过至结算**（纯 JSON Pipeline，零 Python 依赖，支持从主大厅 / 征服页 / 战场内 / 结算页任意位置启动）：
  - 自动切「挑战」模式、选「1943」、定位并双重校验选中 **古巴（哈瓦那）** 开局
  - 自动清理开局简报、各国参战、历史事件与「是否结束当前回合？」等全部弹窗
  - AI 回合自动点击左下角 **`>>` 加速按钮**，大幅缩短每回合耗时（实测单局约 10 分钟躺赢）
  - 自动识别 `VICTORY` 胜利结算并退回征服地图（可选「单局结束」或「自动循环开下一把」）
  - 已适配 **16:9 模拟器** 与 **20:9 全面屏手机**
- **启动游戏 / 日常收菜 / 自动入侵 / 战场局势探测**（基础状态机与自定义 OpenCV 识别器底座已就绪，持续完善中）

---

## 快速开始

前往本仓库的 **Releases** 页面下载对应平台的成品包：

### 一、Windows 电脑版（模拟器挂机，解压即用）

1. 下载 `MaaWC4-win-x64-v*.zip` 并解压到**不含特殊字符的目录**。
2. 在安卓模拟器（推荐蓝叠 BlueStacks / MuMu / 雷电）中：
   - 设置 **16:9 横屏分辨率**（如 `1920×1080` 或 `1280×720`）；
   - 在模拟器设置中开启 **ADB 调试**。
3. 双击 `MFAAvalonia.exe` 打开图形界面（需系统已安装 [.NET 10 Runtime](https://dotnet.microsoft.com/download/dotnet/10.0)）：
   - 刷新并选中你的模拟器设备；
   - 勾选 **「1943挑战征服-古巴挂机跳过」**（右侧可设置重复次数或开启无限循环）；
   - 点击 **开始** 即可全自动挂机。

### 二、Android 手机版（免 Root，支持后台虚拟屏挂机）

1. 下载 `MaaWC4-arm64-v8a-v*.apk` 安装到 Android 9+（64 位）手机。
2. 安装并激活 **[Shizuku](https://shizuku.rikka.app/)**（开发者选项开启「USB 调试」与「无线调试」，通过配对码启动；**小米 / 红米澎湃 OS 务必同时开启「USB 调试（安全设置）」**）。
3. 在 Shizuku 中授权 **MaaWC4**。
4. 打开 **MaaWC4**，授予通知权限与电池无限制白名单，选择 **Shizuku** 等待连接成功：
   - **推荐「后台模式（720P 虚拟屏）」**：同时勾选 **「启动游戏」** 和 **「1943挑战征服-古巴挂机跳过」**，后台默默挂机、前台照常使用手机（启动前请先划掉前台运行中的世征4）。
   - **「前台模式」**：直接操作当前屏幕，支持悬浮球控制，已兼容 20:9 全面屏。

---

## 开发者本地构建与扩展

```powershell
# 1. 创建虚拟环境并安装依赖（对齐 MFAAvalonia v2.16.6 的 MaaFramework v5.14.3）
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. 运行工程自检与 Pipeline 校验
.\.venv\Scripts\python.exe -m pytest -v

# 3. 蓝叠截屏与 720p 模板裁切工具
.\.venv\Scripts\python.exe tools\capture.py --out debug\captures\screen.png --grid
.\.venv\Scripts\python.exe tools\capture.py --crop debug\captures\screen.png --roi 1202,646,68,68 --save battle\btn_next_turn.png

# 4. 本地命令行调试单个 Pipeline 节点
.\.venv\Scripts\python.exe tools\run_cli.py --task WC4_Conquest1943Cuba
```

- 打包 PC / Android 发布包：`.\.venv\Scripts\python.exe tools\package_release.py`
- 本地重新编译 Android APK：双击 [build_android_apk.bat](build_android_apk.bat)

---

## 开源协议与致谢

本项目采用 **[GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE)** 开源发布。

衷心感谢以下优秀开源项目（点击查看各自源码与许可证）：
- **[MaaFramework](https://github.com/MaaXYZ/MaaFramework)**（LGPL-3.0）— 图像识别与自动化核心框架
- **[MFAAvalonia](https://github.com/MaaXYZ/MFAAvalonia)**（GPL-3.0）— Windows / 跨平台桌面图形界面外壳
- **[MaaFwApp](https://github.com/Aliothmoon/MaaFwApp)**（AGPL-3.0）— Android 图形界面外壳与后台虚拟屏实现
- **[Shizuku](https://github.com/RikkaApps/Shizuku)** — Android 免 Root 权限管理
