# MaaWC4 — 《世界征服者4》自动化助手

基于 **[MaaFramework](https://github.com/MaaXYZ/MaaFramework)** 构建的《世界征服者4》（World Conqueror 4，谷歌国际服 `com.easytech.wc4.android`）图像识别与自动化助手，同时提供 **Windows 桌面版（MFAAvalonia）** 与 **Android 手机版（MaaFwApp + Shizuku 免 Root）**。

> **免责声明**：本项目仅基于外部画面图像识别与系统模拟触控，用于学习 MaaFramework 自动化框架与技术交流，**不修改游戏内存、不篡改游戏客户端、不拦截或伪造网络封包**。请遵守游戏用户协议，使用本项目产生的一切风险由使用者自行承担。

---

## 已实测可用功能

- **1943 挑战征服 · 古巴挂机跳过至结算**（纯 JSON Pipeline，零 Python 依赖，支持从主大厅 / 征服页 / 战场内 / 结算页任意位置启动）：
  - 自动切「挑战」模式、选「1943」、定位并双重校验选中 **古巴（哈瓦那）** 开局（古巴国旗与快进按钮启用 `green_mask` 掩码抗干扰）
  - 自动清理开局简报、各国参战、历史事件与「是否结束当前回合？」等全部弹窗
  - AI 回合自动点击左下角 **`>>` 加速按钮**，大幅缩短每回合耗时（实测单局约 10 分钟躺赢）
  - 自动识别 `VICTORY` / `FAILURE` 结算并退回征服地图（可选单局停止、指定局数或无限循环），内置 `on_error` 闪退/超时自动拉起续跑（最多连续自愈 3 次）
  - **实时挂机战报统计**：每局结算及任务结束时通过双端原生组件（Windows `wc4export.exe` / Android `libwc4export.so` / Python Agent）自动统计「完成局数 / 胜负场次 / 胜率 / 总耗时 / 平均每把耗时 / 异常自愈次数」，通过 `focus` 推送至界面日志并写入 `cuba_stats.json` 与 `cuba_stats.md`（Android 写入 `/sdcard/Download/MaaWC4_cuba_stats.*`）
  - 已适配 **16:9 模拟器** 与 **20:9 全面屏手机**
- **启动游戏 / 日常收菜**：自动启动游戏清弹窗、进入统治领取奇观与已完成派遣奖励、一键自动派遣空闲任务，并可通过多选框自由勾选商店每日免费精英礼包、每日任务/精英战令、成就、战争与挑战征服通行证奖励。
- **自动入侵**：自动遍历统治界面的入侵关卡，按步/坦/炮/海兵种部署最高级部队、识别头像上对应兵种主将，开启 AI 自动战斗与加速直至结算，支持战后自动补兵、失败自动跳过下一场（或重试 1 次后再跳过/停止）及异常超时/闪退自愈。
- **账号 Box 全量盘点（103 将领 + 实机星级技能 + 47 精英部队）**：
  - 纯 JSON Pipeline 零 Python 依赖识别指挥官等级、103 位将领拥有情况、每位已拥有将领的实机星级与 49 种技能/等级，以及 47 种精英部队解锁与等级（Lv.1~Lv.12）
  - Windows 独立版内置原生 C++ 导出组件 `wc4export.exe`（自动回退 PowerShell）写出 `account_box.json`、`account_box.md` 与一键发帖/问 AI 精简卡片 `account_box_card.md`；Android 版通过内置轻量原生组件 `libwc4export.so` 直接机端写出 `/sdcard/Download/MaaWC4_account_box.json`、`.md` 与 `_card.md`
  - 提供离线工具 `tools/box_advisor.py`（支持将已有 `account_box.json` 转换为社区求助卡片、自定义目标 AI 配将提示词、低 Token 紧凑 JSON（适配大模型 / MaaMCP）及零依赖矢量 SVG 战力卡片）与 `tools/parse_android_log.py`（解析手机端 `maafw_logs_*.zip`）
- **客户端体验与多语言**：支持 PI v2 **任务分组（`group`）**、**一键预设（`preset`：每日一条龙 / 古巴通宵挂机 / 单局挂机 / Box 全量盘点）**、**全局切页节奏（`global_option`）**、MFAAvalonia 内置使用公告及 **中英双语界面（`languages`）**；默认资源包面向中文界面（`谷歌国际服 (中文)`），`Global (English)`（`assets/resource/en_us/`）为轻量叠加层，核心流程主要复用语言无关模板。

---

## 快速开始

前往本仓库的 **Releases** 页面下载对应平台的成品包：

### 一、Windows 电脑版（模拟器挂机，解压即用）

1. 下载 `MaaWC4-win-x64-v*.zip` 并解压到**不含特殊字符的目录**。
2. 在安卓模拟器（支持 **MuMu 12 / 雷电 9 / 蓝叠 5 / 夜神 / 逍遥**，其中 MuMu 12 与雷电自动支持高速内存截图）中：
   - 设置 **16:9 横屏分辨率**（如 `1920×1080` 或 `1280×720`）；
   - 在模拟器设置中开启 **ADB 调试**（MuMu 12 默认开启）。
3. 双击 `MFAAvalonia.exe` 打开图形界面（需系统已安装 [.NET 10 Runtime](https://dotnet.microsoft.com/download/dotnet/10.0)）：
   - 刷新并选中你的模拟器设备；
   - 勾选 **「1943挑战征服-古巴挂机跳过」**（右侧可设置重复次数或开启无限循环）；
   - 点击 **开始** 即可全自动挂机。

### 二、Android 手机版（免 Root，支持后台虚拟屏挂机）

1. 下载 `MaaWC4-android-arm64-v8a-v*.apk` 安装到 Android 9+（64 位）手机。
2. 安装并激活 **[Shizuku](https://shizuku.rikka.app/)**（开发者选项开启「USB 调试」与「无线调试」，通过配对码启动；**小米 / 红米澎湃 OS 务必同时开启「USB 调试（安全设置）」**）。
3. 在 Shizuku 中授权 **MaaWC4**。
4. 打开 **MaaWC4**，授予通知权限与电池无限制白名单，选择 **Shizuku** 等待连接成功：
   - **推荐「后台模式（720P 虚拟屏）」**：同时勾选 **「启动游戏」** 和 **「1943挑战征服-古巴挂机跳过」**，后台默默挂机、前台照常使用手机（启动前请先划掉前台运行中的世征4）。
   - **「前台模式」**：直接操作当前屏幕，支持悬浮球控制，已兼容 20:9 全面屏。

---

## 更新与旧版迁移

新版默认在启动时访问 [GitHub Releases](https://github.com/sjcsjccc/MaaWC4/releases) 检查更新。发现新版本后，Windows 点击「更新」即可更新 MaaWC4 资源并重启。Android 点击下载后还需在系统安装器确认安装。软件关闭时不会推送通知。

**从 v0.2.10 及更早版本升级**时，旧客户端可能收不到首次提醒。可以在更新设置中将下载源切换为 GitHub 并手动检查更新。Windows 要启用新版客户端的默认配置逻辑，请退出程序、备份 `config` 并用新版完整 ZIP 覆盖原目录，保留原配置。Android 请使用同签名新版 APK 覆盖安装，无需卸载。

新版会为没有保存更新源的旧配置使用 GitHub。已保存的更新源、自动检查和下载偏好继续生效。如果仍显示 Mirror 酱，请手动切换至 GitHub。关闭过启动检查的用户需要自行重新开启。

## 开发者本地构建与扩展

```powershell
# 1. 创建虚拟环境并安装依赖（对齐 MFAAvalonia v2.16.6 的 MaaFramework v5.14.3）
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. 运行工程自检与 Pipeline 校验
.\.venv\Scripts\python.exe -m pytest -v

# 3. 多模拟器截屏与 720p 模板裁切工具（支持 --emulator mumu|ldplayer|bluestacks|nox|memu）
.\.venv\Scripts\python.exe tools\capture.py --list
.\.venv\Scripts\python.exe tools\capture.py --out debug\captures\screen.png --grid
.\.venv\Scripts\python.exe tools\capture.py --crop debug\captures\screen.png --roi 1202,646,68,68 --save battle\btn_next_turn.png

# 4. 本地命令行调试单个 Pipeline 节点（支持多模拟器筛选与设备列表）
.\.venv\Scripts\python.exe tools\run_cli.py --list-devices
.\.venv\Scripts\python.exe tools\run_cli.py --task WC4_Conquest1943Cuba --emulator mumu
```

- **可视化 Pipeline 维护**：仓库内置 `.vscode/extensions.json` 与 `.vscode/settings.json`，使用 VS Code 打开仓库并安装推荐扩展 **Maa Pipeline Support (`nekosu.maa-support`)** 后，即可用内置 **MaaPipelineEditor (MPE)** 可视化浏览/编辑 `invasion.json`、`daily.json`、`conquest_1943_cuba.json` 的节点拓扑、跳转与 ROI 预览
- **社区配将卡片 / AI / MaaMCP 导出**：`.\.venv\Scripts\python.exe tools\box_advisor.py account_box.json --format markdown|card|ai-prompt|compact-json|svg`（支持 `--goal "1943挑战征服速通"`）
- 打包 PC / 纯资源包 / Android 发布包：`.\.venv\Scripts\python.exe tools\package_release.py`（仅打跨平台纯资源包 `MaaWC4-resource-v*.zip` 加 `--resource-only`）
- 单独编译原生导出组件：`.\.venv\Scripts\python.exe tools\build_native_agent.py`（Android `libwc4export.so`）或 `--target windows`（Windows `wc4export.exe`）
- 按需一键安装/清理官方 PP-OCRv4 模型：`.\.venv\Scripts\python.exe tools\setup_ocr.py`（支持 `--locale en_us` / `--status` / `--clean`）
- 离线解析手机端日志生成带完整属性表的账号 Box：`.\.venv\Scripts\python.exe tools\parse_android_log.py <maafw_logs_*.zip>`
- 本地重新编译 Android APK：双击 [build_android_apk.bat](build_android_apk.bat)（需预先准备好 `android\sdk`、`android\MaaFwApp` 与对应版本的 MaaFramework 原生库，推荐直接通过 GitHub Actions 工作流构建）

双端发布使用 [工作流](.github/workflows/release.yml) 中固定的 GUI 源码版本。编译前运行 `python tools/update_defaults.py windows desktop` 或 `python tools/update_defaults.py android android/MaaFwApp`，会在对应上游源码目录就地调整更新源默认值。Android 本地脚本已包含此步骤，版本读取自 `android/pi_assets/interface.json`，请勿在本地 `local.properties` 中保留旧的 `build.versionName`。Windows 若直接打包未修改的上游 GUI，只有首次安装模板生效，已有配置的缺省值仍由旧 GUI 决定。

---

## 项目开发者

MaaWC4 由 [@sjcsjccc](https://github.com/sjcsjccc) 和 [@MORTEN-Gaming](https://github.com/MORTEN-Gaming) 共同开发。

## 开源协议与致谢

本项目采用 **[GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE)** 开源发布。

衷心感谢以下优秀开源项目（点击查看各自源码与许可证）：
- **[MaaFramework](https://github.com/MaaXYZ/MaaFramework)**（LGPL-3.0）— 图像识别与自动化核心框架
- **[MFAAvalonia](https://github.com/MaaXYZ/MFAAvalonia)**（GPL-3.0）— Windows / 跨平台桌面图形界面外壳
- **[MaaFwApp](https://github.com/Aliothmoon/MaaFwApp)**（AGPL-3.0）— Android 图形界面外壳与后台虚拟屏实现
- **[Shizuku](https://github.com/RikkaApps/Shizuku)** — Android 免 Root 权限管理
