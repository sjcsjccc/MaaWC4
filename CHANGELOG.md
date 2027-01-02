# 更新日志 (Changelog)

本文档记录 **MaaWC4** 的版本变更，发布新版本时 GitHub Actions 会自动提取对应版本号段落作为 GitHub Release 与客户端（手机端 MaaFwApp / 电脑端 MFAAvalonia）的更新说明。

## [v0.3.4] - 2027-01-02

### 新增功能
- **「自动入侵」支持战败自动跳过并继续打下一场**：
  - 「入侵失败处理」新增 **「失败后跳过打下一场」**（设为默认，同步更新每日一条龙预设）与 **「重试1次后跳过打下一场」** 两个选项，纯 JSON Pipeline 实现、免 Python 依赖，Windows 独立版 / Android 手机端 / CLI 通用，彻底避免单个打不过的高难入侵卡死后续全部入侵。
  - 在战败并自动结算/补兵后递增跳过槽位（最多支持连续跳过 5 场失败入侵，兼容同屏【入侵扫荡】行识别、向下 240px 步进翻屏查找、单场模式与战败后每槽独立闪退自愈）；获胜时保持当前跳过槽位以无缝接续下一关，全部跳过或无剩余入侵后安全结束。
  - 同步更新中英双语界面文案与 `README.md` 说明，并新增 5 组 C++ `Tasker` 端到端状态机仿真测试。

### 性能优化
- **将领详情扫描 Pipeline 截图与加载大幅提速**：
  - 重构 `tools/build_detail_pipeline.py` 与 `scan_general_details.json`，移除 57 个中间 `DirectHit` 中转节点并将全部 309 个头像节点汇聚至共享星级入口，同时消除切页节点默认 `pre_delay` 累加；实测单将领截图次数由 65 帧降至 **21 帧（3.1× 提速）**，资源加载耗时由 `1015.6ms` 降至 **`790.1ms`**。
- **视觉识别与本地扫描热路径极限优化**：
  - 将领详情识别（`general_detail.py`）消除整图 720p `BGR→HSV` 转换，并以积分图 + 单次 BLAS SGEMM 批量匹配 49 个技能徽章（`23.24ms → 4.93ms`，**4.7×**）；
  - 离线头像匹配（`general_details_scan.py`）引入 `0.25×` 粗筛 + 多线程精确复核（`1445.86ms → 44.63ms`，**32.4×**）；
  - 战斗 HUD 暗条检测（`battle_hud.py`，**2.6×**）与红蓝单位标记识别（`unit_marker.py` / `tactical_step.py`，**2.0×**）消除冗余色彩转换与临时分配。
- **Python / PowerShell / C++ 日志流式解析与数据加载提速**：
  - `log_parser.py`（`16.40ms → 2.24ms`，**7.3×**）、`cuba_stats.py`（`125.33ms → 9.12ms`，**13.7×**）、`game_data.py`（**5.8×**）、`_common.ps1` 与跨平台原生导出组件 `wc4_export_agent.cpp` 全部升级为单遍流式扫描（C++ 端采用 256KB 缓冲 + `std::string_view` 零拷贝与 O(1) 内存环形缓冲），并为名册/技能/精英目录加载补齐 mtime 缓存。
- **多模拟器端口并发探测**：`tools/emulator.py` 改为 `ThreadPoolExecutor` 并发探测候选 ADB 端口并保持确定性顺序，14 端口探测耗时由 `660.9ms` 降至 **`53.3ms`（12.4×）**。

## [v0.3.3] - 2027-01-02

### 新增功能
- **支持多账号启动【选择账户】弹窗自动登录与全局切换**：
  - 新增 `startup/title_select_account.png` 与 `startup/btn_account_enter.png` 模板，采用标题 + 右侧绿色【进入】按钮联合校验（兼容 16:9 与 20:9 / 全面屏），在 `启动游戏` 以及全部主任务通用归位与闪退自愈流程中自动完成选号登录。
  - 新增中英双语全局选项 **「多账号登录选择」**（默认自动点击第 1 个账户，可在全局设置中切换第 1~4 个账户；当所选序号超出当前设备已有账号数量时自动安全回退点击第 1 个账户，单账号用户无任何影响）。

## [v0.3.2] - 2027-01-02

### 新增功能
- **日常收菜绿色派遣支持多屏自动向下滚动**：
  - 将原固定 6 槽派遣升级为最多 4 屏（首屏 + 向下滚动 3 次）动态扫描流程（兼容 16:9 与 20:9），按绿标纵坐标动态定位并以相对锚点检测倒计时时钟，彻底解决非整数行距滚动错位误点运行中任务的问题。
  - 滚动后自动顺带领取新露出的 `00:00:00` 已完成任务奖励；空闲/达标将领不足时安全关闭弹窗并继续尝试后续低要求任务（单槽 `max_hit: 1` 防原地死循环）；右侧任务栏出现红色入侵或底部无绿色圆标时立刻提前停滑。

### 修复
- **修复「自动入侵」未跳过满百次解锁的【入侵扫荡】行的问题**：
  - 新增纯 JSON 联合识别（检测首个红色入侵图标右侧绿色字样，中英双语通用、免 OCR、兼容 PC 与 Android）：当同屏下方存在普通入侵时直接跳过【入侵扫荡】进入下一关；当当前屏仅见【入侵扫荡】时绝不误点，自动继续向下翻屏查找或于翻满 3 屏后安全结束为 `AllDone`；战败重试分支同步覆盖。

## [v0.3.1] - 2026-12-31

### 新增功能
- **1943 挑战征服（古巴）双端实时挂机战报统计**：
  - Windows 原生组件（`wc4export.exe`）、Android 原生组件（`libwc4export.so`）与 Python Agent 统一新增 `WC4_CubaStatsReport`，每局结算及任务结束（或异常自愈达上限）时通过 `MaaContextOverridePipeline` 动态刷新 `focus` 推送实时累计战报（完成局数 / 胜负场次 / 胜率 / 单局与平均耗时 / 异常自愈次数），同步原子写出 `cuba_stats.json` 与 `cuba_stats.md`（Android 写出 `/sdcard/Download/MaaWC4_cuba_stats.json` 与 `.md`）。
  - 离线日志解析工具 `tools/parse_android_log.py` 新增 `--cuba` 参数，可直接从手机端导出的 `maafw_logs_*.zip` 生成古巴挂机战报。
- **账号 Box 社区求助卡片、AI 配将提示词与 MaaMCP 紧凑导出**：
  - 执行「账号 Box 完整导出」时，Windows / Android / Python 与离线日志解析同步自动生成 `account_box_card.md`（Android：`MaaWC4_account_box_card.md`），内置可直接复制发贴吧 / NGA / B站 / 群聊的精简卡片（按兵种金将优先、自动附注扫描主星与技能简写、精英部队按等级划分 `Lv.5+` 主力梯队）及可直接粘贴给 DeepSeek / ChatGPT / Gemini / Claude 的 AI 配将顾问提示词。
  - 新增离线 CLI 工具 `tools/box_advisor.py`，支持从已有 `account_box.json` 一键生成社区卡片、自定义目标 AI 提示词（`--goal`）、低 Token 紧凑 JSON（`--format compact-json`，便于大模型 / MaaMCP 接入）及零依赖暗色军事风矢量 SVG 战力卡片（`--format svg`）。
- **多模拟器统一 ADB 适配与跨平台 PlayCover 控制器**：
  - 新增统一发现模块 `tools/emulator.py`，支持 **MuMu 12、雷电 9/5/4、蓝叠 5、夜神、逍遥** 与通用 ADB 设备自动发现，优先保留 MaaFramework 原生 `EmulatorExtras` 高速内存截图通道；`tools/run_cli.py` 与 `tools/capture.py` 新增 `--emulator` 筛选与多开列表；原 `tools/bluestacks.py` 保留为兼容层。
  - 跨平台纯资源包（`MaaWC4-resource-v0.3.1.zip`）新增 macOS **PlayCover** 控制器条目，同步更新公告与中英双语配置文案。
- **可视化 Pipeline 维护配置**：
  - 新增 `.vscode/extensions.json` 与 `.vscode/settings.json`，推荐使用官方 **Maa Pipeline Support (`nekosu.maa-support`)** 与内置 **MaaPipelineEditor (MPE)** 可视化浏览/编辑节点拓扑、跳转与 ROI 预览。

## [v0.3.0] - 2026-12-31

### 新增功能
- **Project Interface V2 交互体验全面升级（Windows MFAAvalonia / Android MaaFwApp 双端原生支持）**：
  - **任务分组（`group`）**：按「挂机刷资源」「日常与战备」「账号盘点工具」分组展示，结构更清晰。
  - **一键场景预设（`preset`）**：内置「每日一条龙（收菜 + 入侵）」「1943 古巴通宵无限挂机」「1943 古巴单局挂机」「账号 Box 全量盘点」4 套常用预设，开箱即用。
  - **多选框（`checkbox`）与全局选项（`global_option`）**：将日常收菜的 4 项额外领奖合并为直观的「额外领奖项目」多选框，并新增「全局切页节奏」（标准 / 稳健兼容慢机 / 疾速响应）。
  - **中英双语国际化（`languages`）与内置公告**：新增 `resource/i18n/zh_cn.json` 与 `en_us.json` 全量界面翻译（保留内部任务/选项 ID 兼容旧配置）；新增 MFAAvalonia 客户端内置《使用说明与避坑指南》公告与 GitHub Issue 反馈表单模板。
- **Windows 独立版内置跨平台原生 C++ 导出 Agent（`wc4export.exe`）**：
  - 将原 Android 专用 `wc4_export_agent.cpp` 升级为跨平台实现（UTF-8 中文路径安全读写、`MoveFileExW` 原子替换、动态加载 `MaaAgentServer.dll`），与 Android 端 `libwc4export.so` 共用同一套零 Python 依赖 C++17 导出引擎；`tools/build_native_agent.py` 新增 `--target windows`，CI 自动编译随 PC 包发布（原有 PowerShell 脚本保留作为 `on_error` 兜底）。
- **跨平台纯资源包（`MaaWC4-resource-v0.3.0.zip`）**：
  - `tools/package_release.py` 新增 `--resource-only` 与纯资源包构建，GitHub Releases 同步发布仅含 `interface.json` 与 `resource/` 的轻量资源包，便于快速资源更新及 macOS / Linux / MXU / MaaFwApp 直接导入。
- **PP-OCRv4 一键配置工具与可选 OCR 战场探测**：
  - 新增 `tools/setup_ocr.py` 支持一键下载、校验与清理官方 `MaaCommonAssets` PP-OCRv4 模型（临时目录原子写入防残缺目录报错），并在 `battle_probe.json` 新增可选 `WC4_ProbeBattleTurnOcr` 节点。

### 优化与稳定性加固
- **挂机主循环 `on_error` 闪退/超时自愈**：为 1943 挑战征服古巴与自动入侵主循环接入 `on_error` 自动拉起游戏与归位续跑（最多连续恢复 3 次后安全停机），并将入侵胜/负结算收尾与古巴战败复核改为有限步补点，消除游戏闪退回桌面后的无限空点隐患。
- **全局默认配置、`green_mask` 掩码与 `post_wait_freezes`**：
  - 新增 `assets/resource/base/default_pipeline.json` 将未显式指定轮询间隔的节点提速至 `rate_limit: 500ms`；
  - 为 `conquest/flag_cuba.png` 与 `battle/btn_ai_speedup.png` 制作纯绿背景掩码并启用 `green_mask: true`，彻底屏蔽海洋/城名残字与战场兵种血圈干扰；
  - 将 11 处关键切页长固定等待升级为短延迟 + `post_wait_freezes`，快机提速、慢机不抢跑。
- **导出安全与 CI 进一步收紧**：合并前期跨平台共享黄金样本测试、PowerShell 统一路径分隔符与 JSON/双文件原子写加固，并收紧 CI 权限配置；修复 PC 端默认任务勾选键统一为 PI v2 标准 `default_check`。

## [v0.2.27] - 2026-12-31

### 修复与加固
- **Python Agent 补齐空报告保护与双文件原子暂存**：`ExportAccountBoxAction`、`ExportOwnedGeneralsAction`、`ExportEliteForcesAction` 在未识别到有效数据且未完成扫描时拒绝覆盖原有报告；新增 `atomic_write_pair()` 供账号 Box JSON/Markdown 同步落盘。
- **修复「跳过将领详情」后独立详情扫描串入旧招募数据**：`扫描将领实际技能与星级 = 跳过` 显式跳转至 `WC4_ScanGenDetailsSkipped`，Python / Android C++ / PowerShell 三端日志状态机同步重置阶段状态，并对齐截断日志的合法 ID 与 `Lv.1~12` 校验。
- **修复 Windows PowerShell 相对路径导出崩溃并统一大小写敏感匹配**：`Resolve-MaaDirs` 自动规范化相对路径，全部导出脚本统一 `-cmatch`、收紧精英等级为 `1~12`，并在内存中同时构造 JSON 与 Markdown 后成对原子落盘。
- **加固 Android 原生导出组件（`libwc4export.so`）与 Shell 兜底脚本**：`resolve_log_path()` 改为按修改时间选取最新日志、`build_account_box_md()` 消除无交集时的空明细表头、`export_scan()` 改为双文件暂存写盘（Markdown 失败时保留旧 JSON）；4 个 Android Shell 兜底脚本升级为临时文件原子替换并过滤无效目录 ID 与越界等级；统一 `WC4_GD_ExportJson` 跨平台成功提示。
- **补充回归测试**：新增空报告保护、`WC4_ScanGenDetailsSkipped` 隔离、相对路径 `Resolve-MaaDirs`、非法等级/无效 ID 拦截及全量 `.ps1` UTF-8 BOM 校验。

## [v0.2.26] - 2026-12-31

### 账号扫描与导出
- 修复中断账号 Box 盘点后再单独扫描时，报告可能混入上一次扫描数据的问题。切换账号或中途停止过扫描的用户，建议更新后重新盘点一次。
- Python Agent 按任务隔离将领星级、技能和顶部资源缓存，避免新任务跳过详情或识别失败时沿用旧数据。
- 离线日志解析工具检测不到有效扫描结果时会提示失败，并保留原有的 JSON 和 Markdown 报告。
- 修复将领详情未能写入文件时仍提示成功的问题。Android 原生导出会检查账号 Box 的 JSON 和 Markdown 两份文件是否都写入成功。

### 打包与测试
- Windows 本地打包会排除账号报告、导出目录和相关临时文件，减少分享压缩包时误带个人数据的风险。
- 新增 34 项回归测试，覆盖中断后重扫、无效日志、缓存隔离、写入失败和打包隐私。

## [v0.2.25] - 2026-12-30

### 修复
- **修复 PC 端「账号Box完整导出」丢失实机星级与技能的问题**：
  - Windows 免 Python 独立版 `export_account_box.ps1` 补齐 `WC4_GD_*` 实机详情解析、将 `actual_stars` / `actual_skills` / `actual_details_count` 合并写入 `account_box.json`（`ConvertTo-Json -Depth 12` 避免深层嵌套截断），并在 `account_box.md` 渲染含实机扫描的将领明细表。
  - Python Agent 模式 `ExportGeneralDetailsAction` 与 `ExportAccountBoxAction` 新增日志自动回退解析，确保纯 JSON Pipeline 扫描到的实机详情可完整合入 `owned_generals.json` 与 `account_box.json`/`.md`。
- **修复离线日志解析工具丢失静态属性增强的问题**：`tools/parse_android_log.py` 正确接收 `enrich_account_box()` 返回值，导出的 `account_box.json` 完整包含社区静态数值表（`stats` / `skills` / `stats_available`），并保证纯标准库环境下可无第三方依赖直接导入解析。
- **对齐 Android 原生导出组件（`libwc4export.so`）与 PC 端数据结构及逻辑**：
  - `MaaWC4_account_box.json` 补齐顶层 `summary` 字段、`unlocked_units` 移除多余的 `unlocked` 键、`total_catalog` 动态取实际目录长度、时间戳补齐本地时区偏移；
  - 修复 `MaaWC4_account_box.md` 技能满级判定（`Lv.5 && !upgradeable`，避免勋章加成但仍可升级的技能误标满级）；
  - 修复独立运行详情扫描覆盖丢弃已有将领名单的问题，以及混合日志运行切片边界与缺失 `roster.json`/`catalog.json` 时的原始 ID 回退输出；全部导出写入升级为原子替换。
- **修复 CLI 模式下镜头控制的 720p 坐标系偏移**：`tools/bluestacks.py` 显式对齐 `set_screenshot_target_short_side(720)`，`CameraControlAction` 增加按当前截图分辨率自动缩放滑动坐标。

### 优化
- **PowerShell 导出脚本流式读取与公共层抽取**：新增 `assets/resource/base/scripts/_common.ps1`，将全部 4 个 `export_*.ps1` 改造为 `FileShare.ReadWrite` 流式扫描（大幅降低百 MB 级 `maafw.log` 的内存占用与解析耗时）、统一过滤 `CommandAction` 干扰行并原子写盘。
- **详情扫描 Pipeline 与视觉识别提速**：合并 `scan_general_details.json` 中重复全宽模板匹配的 `WC4_GD_Start`/`WC4_GD_Anchor` 节点；`GeneralDetailRecognizer` 消除整图重复 `BGR→HSV` 转换；`box_export.py` 为数字与徽章模板增加 `@lru_cache`；抽取公共工具层 `agent/custom/_common.py` 与纯标准库 `agent/custom/log_parser.py`。
- **工程化与 CI 加固**：抽取跨平台 NDK 原生 Agent 构建与 ELF 符号检查脚本 `tools/build_native_agent.py` 供本地 `build_android_apk.bat` 与 GitHub Actions 共用；CI 接入 C++ 原生导出契约测试、PowerShell 端到端测试、版本号同步校验及构建缓存，并大幅提速测试套件；同步更新 `README.md` 与 `interface.json` 说明文案。

## [v0.2.24] - 2026-12-29

### 修复
- **修复 Android 端 `libwc4export.so` 启动即闪退（`SIGABRT` / `std::bad_cast`）**：
  - 根因：`.github/workflows/release.yml` 交叉编译 `libwc4export.so` 时误加了 `-static-libstdc++`，而 `libMaaAgentServer.so` / `libMaaUtils.so` 动态链接 `libc++_shared.so`，导致 `linker64 call_constructors()` 期间 `libMaaUtils.so` 的 `ios_base::Init::Init()` 错调 `libwc4export.so` 导出的静态 `std::__ndk1::locale::use_facet` 抛出未捕获 `std::bad_cast`（`exit 134`）。
  - 修复：改为动态链接 NDK `28.2` 的 `libc++_shared.so`，与 `MaaFwApp` APK 内置运行时保持单一 `std::__ndk1` 实例；并在 CI 增加 `llvm-readelf -d` 与 `llvm-nm -D` 断言，防止 `libc++`/`libc++abi` 符号冲突回归。

## [v0.2.23] - 2026-12-29

### 新增
- **Android 端内置超轻量原生导出组件（`libwc4export.so`）**：利用 `MaaFwApp` 官方 `agent.runtimes[].location: nativeLibs` 机制，新增零外部依赖 C++17 导出 Agent（`android/native_agent/wc4_export_agent.cpp`），由 CI 使用 NDK `28.2` 交叉编译为 `arm64-v8a` 单文件二进制（`-static-libstdc++`、16KB 页对齐），绕过 Android 版 MaaFramework 未启用 `Boost.Process` 的限制，在手机上直接写出：
  - `/sdcard/Download/MaaWC4_owned_generals.json`（含实机星级与技能）
  - `/sdcard/Download/MaaWC4_elite_forces.json`
  - `/sdcard/Download/MaaWC4_account_box.json` 与 `MaaWC4_account_box.md`（若 `/sdcard/Download` 不可写自动回落 `../export/`）
- **新增手机日志一键解析脚本 `tools/parse_android_log.py`**：支持直接读取 `maafw_logs_*.zip` 或 `maafw.log` 生成挂载静态属性表的 `account_box.json` 与 `account_box.md`。

### 修复
- **修复 Android 端 `账号Box完整导出` 在将领详情扫描完成后中断的问题**：`WC4_GD_ExportJson` 改为优先调用 `WC4_ExportGeneralDetails`，并补齐 `WC4_GD_ExportWinJson.on_error: ["WC4_GD_ExportSkipped"]` 安全兜底链，确保即使命令行导出不可用也能顺利进入后续精英部队扫描。

## [v0.2.22] - 2026-12-28

### 修复与优化
- **修复纯 JSON 详情扫描动画卡顿时提前中断问题**：将 `WC4_GD_Done`（`DirectHit`）从 `WC4_GD_Entry`、`WC4_GD_OpenFirstFallback`、`WC4_GD_Close`、`WC4_GD_OpenNext`、`WC4_GD_AfterCloseHq` 的 `next` 移至 `on_error`，并将 `WC4_GD_OpenFirst` 中的 `WC4_GD_OpenFirstFallback` 移至 `on_error`，配合 `1500–3000ms` 短 `timeout` 正常等待弹窗开关动画；移除 `WC4_GD_HqAnchor` 不可达的 `WC4_GD_Done`。
- **补齐 `marching → WC4_GD_Close` 兜底**：`WC4_GD_Star_marching_6..1` 与 `WC4_GD_Star_marching_1_Miss` 补全 `["WC4_GD_S1_Present", "WC4_GD_Close"]`，避免 1 号槽未识别到底色时等待 20s 超时。
- **统一 Android 端导出节点说明**：`WC4_GD_ExportAndroidJson` 与 `WC4_GD_ExportJson` 的 `doc` 同步修正为实际输出路径 `/sdcard/Download/MaaWC4_owned_general_details.txt`（原始节点名记录）。
- **同步 `Find-MaafwLog` 至全部 Windows PowerShell 导出脚本**：`export_owned_generals.ps1`、`export_elite_forces.ps1`、`export_account_box.ps1` 均已补齐 `debug\debug\maafw.log` 并按 `LastWriteTime` 倒序选取最新日志。

## [v0.2.21] - 2026-12-28

### 新增
- **将领实际技能与星级扫描全面切换为纯 JSON Pipeline（免 Python）**：新增 `assets/resource/base/pipeline/scan_general_details.json`（906 节点）与双端导出脚本（Windows `export_general_details.ps1` / Android 纯 Toybox `sh`），**PC 独立绿色版与 Android APK 均已开放「扫描将领实际技能与星级」**，无需 Python 环境。
- **49 枚 `40×40` 完整徽章模板库与红/蓝双底分库匹配**：
  - 修正历史 `38×38`（`y=446..484`）偏高裁切截断下半徽章的问题，升级至真实居中框 `y=462..502, hw=20`（`40×40`），蓝底相似技能误匹配上限从 `0.945` 降至 `0.885`，红底从 `0.934` 降至 `0.866`。
  - 新增缺失技能 `armored_tactic_expert`（装甲战术专家）及 `wainwright`（刺刀冲锋 / 丛林战）等真蓝底截图（共 **36 枚真蓝底 + 13 枚边缘条纹校正合成蓝底**）；修复选技能界面残留蓝角标的 `cover` / `guerrilla` / `infantry_leader`。
  - 详情页技能识别按 `Custom`（红底 39 模板）与蓝底（49 模板）分库匹配（阈值 `0.92`），支持白字/绿字 `Lv.1–5` BGR 模板与固定 6 格铜/银/金亮星检测。
- **3 档量化头像匹配（防顺序首命中误配）**：`WC4_GD_FaceT1 (≥0.94)` → `T2 (≥0.88)` → `T3 (≥0.80)` 覆盖全部 103 位将领 `detail_faces/`（并新增 `horton.png` 实机头像覆盖）。

### 修复
- **修复 `export_general_details.ps1` 重复 UTF-8 BOM 与日志选择**：仅保留单个 BOM，兼容 `FaceT[1-3]_*` / `Sk[RB]_*` 节点名，`Find-MaafwLog` 增加 `debug\debug\maafw.log` 并按最新修改时间选取日志。

## [v0.2.20] - 2026-12-28

### 修复与优化
- **修复账号含紫将（未收录氪金将）时的截断与误匹配**：`WC4_ScanOwnedGeneralDetails` 移除按 `len(owned_ids)` 提前终止循环的逻辑，改为统一依据右侧立绘检测自然结束；`assign_unique_generals()` 阈值提升至 `0.76`（拦截未收录将领误配），并新增 `hq/detail_faces/terauchi.png` 覆盖模板以修复招募页裁剪偏紧的寺内寿一识别分（`0.635 → 1.000`）。
- **放宽大号将领扫描上限**：`max_steps` 上限由 `40` 放宽至 `120`，左侧回滑安全上限由 `8` 放宽至 `20`，避免超过 40 将领的账号漏扫。
- **循环关闭弹窗改用动态锚点**：记录上一轮弹窗的实际 `last_cx`，下一轮关闭改点 `last_cx - 437`，兼容非对称挖孔屏/刘海屏。
- **隐藏免 Python 独立版与 Android 端的无效选项**：`tools/package_release.py` 派生 PC 独立绿色版与 Android 配置时自动过滤 `扫描将领实际技能与星级`（源码 `assets/interface.json` 仍保留给 Python Agent 模式）。
- **统一接口与数据结构**：`enrich_account_box()` 同步向 `elite_forces.unlocked_units` 挂载 `stats` / `skills` / `stats_available`；`GeneralDetailRecognizer.analyze()` 改为直接返回 `dict`（与 `BattleHudRecognizer` / `UnitMarkerRecognizer` 一致）。

## [v0.2.19] - 2026-12-28

### 新增
- **接入 WC4 静态数值对照库（`agent/data/`）**：新增清洗同步脚本 `tools/sync_wc4_database.py` 与零依赖查询模块 `agent/custom/game_data.py`，整理去重自 `JVrylle/WC4-Community-Database`（MIT 协议）的 **126 位将领**（覆盖本地 103/103 招募将领及 22 位多阶/神将变体、20 位紫将）、**52 条精锐部队记录**（含 1–12 级属性与碎片花费，保留本地独有 `T-90M`/`AS-90` 占位）及 **138 个将领技能（含官方中文名）/ 143 个精锐技能**。
- **「识别已有将领」集成实机星级与实际技能/等级扫描（路线 B，零 OCR 模型）**：
  - 新增 `WC4_GeneralDetailRecognizer`（`agent/custom/recognizers/general_detail.py`）与 **48 枚**实采 720p 技能内圆模板（`assets/resource/base/image/hq/skills/`），采用金色前景通道 `min(G, R)` 实现蓝底固定技与红底可换技**颜色无关匹配**，并支持白字/绿字（勋章加成）`Lv 1–5` 数字识别、六维当前亮星计数（过滤满星金光合并框）与可升级箭头检测。
  - 新增 `WC4_ScanOwnedGeneralDetails`（`agent/custom/general_details_scan.py`）：关闭招募弹窗后自动滑回最左侧遍历 HQ 已有将领列表，使用确定性立绘检测防左侧过滑与右侧误点空槽 `+` 进招募页，采用全局一对一最高分分配避免头像冲突（蓝叠实机验收 **17/17** 全过、0 未知技能、0 误判），写回 `owned_generals.json` 并与 `WC4_ScanAccountBox` 联动。
  - 双端 `interface.json` 新增 `扫描将领实际技能与星级` 选项（默认开启，免 Python 独立版通过 `on_error` 静默跳过，不影响既有流程）。
- **「账号Box完整导出」报告增强**：`account_box.json` 自动挂载将领与精锐静态属性，`account_box.md` 新增将领星级与技能明细表（优先展示实机扫描结果，标注 `(红)` / `(加成)` / `(满级)`）与精英部队当前等级属性表。

### 修复
- **`tools/package_release.py` 默认版本读取**：`--version` 缺省时自动读取 `assets/interface.json` 中的版本号。

## [v0.2.18] - 2026-12-28

### 修复与优化
- **移除 Android 导出脚本对 `awk` 的依赖**：`WC4_ScanEliteExportAndroidJson` 与 `WC4_ScanBoxExportAndroidJson` 改为 100% 兼容 Toybox `/system/bin/sh` 的 `sort -u` + 纯 `sh` 去重循环，按整数比较取最高等级（`Unknown` 记为 `-1`），彻底消除零售 Android 真机因缺少 `awk` 导致导出静默变空的问题。
- **修复 `Global (English)` 双层叠加模式下 Windows 导出脚本路径失效**：3 个 `*ExportWinJson` 节点改为 `{RESOURCE_DIR}/../base/scripts/export_*.ps1`，并在 `.ps1` 的 `Resolve-MaaDirs` 中固定回定 `resource/base`，兼容中英文及后续任意叠加语言包。
- **统一 `interface.json` 单一数据源**：以 `assets/interface.json` 为唯一任务与选项源，由 `tools/package_release.py` 自动派生 PC 与 Android 配置（并消除 `WC4_CubaConfirmPopup.post_delay` 的 `550` / `500` 漂移，统一为 `550`），`release.yml` 与 `build_android_apk.bat` 自动调用 `--sync-android-interface`。
- **改进 `build_android_apk.bat` 盘符映射**：动态寻找 `Z:`～`D:` 首个空闲盘符并在结束/失败时仅卸载脚本自身创建的映射，不再硬编码占用或误卸载 `M:`。

## [v0.2.17] - 2026-12-28

### 修复与优化
- **修复 Android 端精英部队与账号 Box 导出正则及去重隐患**：将不兼容 Toybox 的 `sed -n ...\|...` 改为 POSIX ERE `sed -En ... ([0-9]+|Unknown)`，并叠加 `awk` 按兵种 `id` 去重取最高等级，避免真机导出为空或重复计数导致 `locked_count` 算错。
- **双端导出缺失日志改为显式失败**：Android Shell 与 3 个 Windows PowerShell 导出脚本在找不到 `maafw.log` 时向 `stderr` 输出错误并 `exit 1`，避免静默写出 `0 / 103`、`0 / 47` 的空报告。
- **修复 `CaptureTopBarResourcesAction` 截屏时序与快照清理**：读取顶部资源前主动调用 `post_screencap().wait()`，并在 `ExportAccountBoxAction` 导出后清理 `_LAST_TOPBAR_SNAPSHOT`。
- **修复 `MAAWC4_ADB_PATH` 环境变量优先级**：`tools/bluestacks.py` 改为在硬编码默认路径之前优先读取 `MAAWC4_ADB_PATH`。
- **同步与 CI/文档改进**：`tools/sync_gui.py` 默认同步独立免 Python 版 `interface.json`（可选 `--with-agent`）；GitHub Actions 增加 `main` 分支 `push` 与 `pull_request` 自动运行 `pytest`；修正 `README.md` 中的 APK 文件名并补充本地打包前置说明；清理不可达节点（`*ExitOtherScreen`）及未使用代码/参数。

## [v0.2.16] - 2026-12-28

### 修复
- **修复「识别已有将领」「识别精英部队」「账号Box完整导出」双端回退导出失败或导出为空的问题**：
  - **Windows 独立绿色版（免 Python 环境）**：将原内联 `powershell.exe -Command` 拆分为 `resource/base/scripts/` 下 3 个独立 UTF-8 BOM PowerShell 脚本，并通过 MaaFramework 原生 `{RESOURCE_DIR}` 占位符精确解析日志、名册与输出目录，彻底修复默认工作目录落在 `System32\WindowsPowerShell\v1.0\` 导致权限拒绝未落盘，以及内联双引号丢失引发语法解析错误的问题。
  - **Windows 与 Android 共有**：严格限定起始锚点匹配 `PipelineTask node done` 与 `"name":"<锚点节点>"` 并排除 `CommandAction` 日志行，彻底消除扫描脚本倒序查找起始标记时命中自身命令日志导致导出 `0 / 103`、`0 / 47` 的自匹配 Bug。
- **Android 打包排除 `.ps1` 脚本**：在 `android/pi-profile.yaml` 中排除 `resource/base/scripts/*.ps1`，保持 APK 体积精简。

## [v0.2.15] - 2026-12-28

### 修复与优化
- **「1943挑战征服-古巴挂机跳过」支持战败 (`FAILURE`) 自动结算并继续循环**：新增实机 720p `battle/banner_failure.png` 银白大字模板识别，并叠加「右上角暂停键消失 + `3.5s` 二次复核」无 HUD 战败兜底；挂机中途偶发失败不再卡死报任务失败，而是自动推进结算退回征服地图并无缝继续开下一把（同时适配指定局数循环、无限挂机循环及直接从 `FAILURE` 界面启动）。

## [v0.2.14] - 2026-12-28

### 新增与优化
- **全任务「任意界面通用归位」（`common_nav.json`）**：全部 6 个业务任务（「日常收菜」「自动入侵」「1943挑战征服-古巴」「识别已有将领」「识别精英部队」「账号Box完整导出」）均接入统一的清弹窗与逐层归位机制，支持从**开屏标题页、主大厅、统治、征服、剧本、HQ、精英部队、商店、精英战令、战争通行证、战前部署**以及**招募/成就/通行证/部队补兵/精英详情/奇观奖励/二次确认框**等任意非战场界面直接启动，每关一层弹窗或退一级 `EXIT` 立即优先走目标快捷入口不绕路。
- **弹窗遮罩穿透防护与战场安全拦截**：所有非目标弹窗清理均排在底层界面锚点之前，彻底解决半透明遮罩下误点底层按钮卡死的问题；遇到二次确认弹窗仅安全点击蓝色取消 `×`（绝不误点红色对勾覆盖存档或消耗资源）；非战斗任务若在战场内启动会立即零点击停止并给出清晰中文提示，保护手动战局进度。
- **修复「1943挑战征服-古巴」在 HQ / 战前部署等蓝灰底界面误判卡死**：`WC4_AlreadyInChallengeMode` 升级为 `conquest/tab_challenge_selected.png` 模板与相对页签高亮蓝 `ColorMatch` 联合校验（兼容 16:9 与 20:9），彻底杜绝跨界面误判。

## [v0.2.13] - 2026-12-28

### 修复
- **修复「自动入侵」战斗中途回合弹窗误判为胜利并导致战败关卡反复重打的问题**：移除易与战斗内回合/目标小黄皇冠混淆的 `banner_victory_crown.png`，胜利识别改为仅匹配真正的 `VICTORY` 金色大字横幅（阈值 `0.78`），并清理 `PostVictory` 重复打印日志的回跳链路，确保战败关卡严格仅按设定重试 1 次后自动停止。
- **修复 MaaFramework `And` 子项内嵌 `inverse` 被解析器静默忽略的隐患**：统一改写 `invasion.json` 与 `conquest_1943_cuba.json` 中相关节点为顶层规范写法，并补充沙漏存活检测与 `3.5s` 战败二次确认防回合过渡误判，同时新增全局自动化单测防回归。

## [v0.2.12] - 2026-12-28

### 修复与优化
- **修复「自动入侵」不会向下滑动右侧任务栏的问题**：当统治界面顶部排满绿色派遣任务、红色入侵被挤到屏幕下方时，自动以右上角「部队」图标为锚点（兼容 16:9 与 20:9）向下滚动右侧任务栏最多 3 屏继续查找；战败重试分支同样支持向下翻找并重打同一关，且支持从 HQ/征服/精英部队等其它子界面自动点 `EXIT` 顺畅衔接进入统治。
- **修复「识别精英部队」与「账号Box完整导出」在未解锁蓝色兑换商店的账号上超时失败**：将精英部队界面锚点由右上角「兑换商店」按钮改为左侧「步兵 + 空军」兵种页签联合校验，彻底兼容右上角兑换商店呈灰色未解锁状态的账号。
- **优化多任务串联衔接**：为「1943挑战征服-古巴挂机跳过」新增非征服子界面自动 `EXIT` 返回大厅节点，多任务连跑时可从 HQ / 精英部队 / 统治等界面直接衔接进入挑战征服。

## [v0.2.11] - 2026-12-28

### 双端更新提醒
- Windows 和 Android 默认从 GitHub Releases 检查更新。开启启动检查后，有新版本时会在应用内提醒。Windows 点击更新即可更新资源并重启，Android 下载 APK 后需在系统安装器确认安装。
- 已有配置未保存更新源时自动使用 GitHub。已保存的更新源、检查开关和下载偏好保持不变。

### 从 v0.2.10 及更早版本升级
- 旧版可能收不到本次提醒。Windows 请退出程序，备份 `config`，下载完整 ZIP 解压覆盖原目录，保留配置。只更新资源无法替换旧客户端的默认设置逻辑。
- Android 请下载本页 APK 直接覆盖安装，无需卸载。升级后若更新源仍显示 Mirror 酱，请在更新设置中手动切换到 GitHub。

## [v0.2.10] - 2026-12-28

### 新增
- **「日常收菜」新增每日任务 / 精英战令 / 成就 / 挑战征服通行证自动领奖开关**：
  - **`领每日任务与精英战令`**（默认 `领取`）：自动进入精英战令，依次领取 **每日挑战**、**精英挑战**（自动向下滚 3 屏）与 **战令奖励 / 额外奖励宝箱**（锚定轨道自动跳过已打绿勾档位，未买黄金战令时自动跳过黄金轨，零付费误触）。
  - **`领成就奖励`**（默认 `领取`）：自动打开成就弹窗向下滚 3 屏，仅点击右侧亮红领奖按钮（彻底过滤灰色未完成按钮）。
  - **`领挑战征服通行证`**（默认 `领取`）：先扫领统治页「战争通行证」亮红/亮绿领奖按钮，再进入「征服 → 挑战 → 征服通行证」奖励页签横向滚 6 屏扫领全部已解锁奖励（不触碰已有征服存档）。
- **新增 17 枚 720P 实采界面模板**（均兼容 16:9 模拟器与 20:9 全面屏手机，并已通过蓝叠全流程实机验证）。

## [v0.2.9] - 2026-12-28

### 新增
- **自动入侵战败自动补兵并重试 1 次**：战斗监控新增右上角暂停按钮联合校验与 `2.8s` 防过渡二次确认，翻车战败时自动退出结算、补满损失部队并重试当前入侵 **1 次**；若重试胜利则正常继续后续入侵，若重试仍失败则补兵后安全停止，彻底避免卡死或无限重试死循环。同时双端新增 `入侵失败处理` 选项（`失败后重试1次` 默认 / `失败后直接停止`）。
- **账号「Box 完整导出」(`账号Box完整导出`)**：一键从任意界面进入 HQ，连续完成 **指挥官等级（`HQ Lv.1`～`Lv.50`）**、**103 位将领** 与 **47 种精英部队解锁状态及等级** 的全量盘点，合并导出结构化 JSON 与可直接复制问攻略的可读清单（电脑端输出 `account_box.json` + `account_box.md`，Python Agent 模式下还同步读取顶部金币/勋章/工业/能源/科技实时数值；手机端输出 `/sdcard/Download/MaaWC4_account_box.json` + `.txt`）。新增 `Box扫描后返回主界面` 选项（默认 `否`）。

## [v0.2.8] - 2026-12-28

### 新增
- **识别精英部队 (`识别精英部队`)**：支持从主大厅/地图/HQ/精英部队/详情弹窗任意界面启动，自动遍历步兵（8）、装甲（10）、火炮（10）、舰船（10）、空军（9）全部 **47 种精英部队**，识别是否已解锁及精准等级（`Lv.1`～`Lv.12`），在客户端日志实时逐条输出名单并自动导出结构化 JSON 文件（电脑端导出 `elite_forces.json`，手机端导出 `/sdcard/Download/MaaWC4_elite_forces.json`）。
- **新增「扫描精英部队后退出」选项**：支持配置扫描结束后自动返回 HQ 或停留在精英部队界面。

## [v0.2.7] - 2026-12-27

### 修复与新增
- **修复 1943 挑战征服已有旧存档时卡在覆盖提示弹窗**：新增「之前的存档将被删除」提示框实采模板（`conquest/prompt_overwrite_save.png`）与 `WC4_ConfirmOverwriteSave` 节点，自动点击红色 `✓` 确认覆盖开新局；同时停在该弹窗直接启动任务也能立刻接管处理。
- **新增「已有征服存档处理」选项**：双端支持切换 `自动覆盖开始新局`（默认）或 `保留存档并停止`（保护手动征服存档不被误删）。
- **新增进战等待门控 (`WC4_WaitEnterBattle`)**：确认真正离开征服大地图（右下角 `EXIT` 消失）并进入战场后才启动跳过主循环，避免覆盖弹窗或慢设备加载期间误判为已结算。

## [v0.2.6] - 2026-12-27

### 新增
- **1943 挑战征服支持指定循环局数**：手机端与电脑端在「古巴结算后动作」中新增 `循环指定次数`（支持自由输入 `1~999` 局，含当前局在内打满后自动停止），保留 `单局结算后停止` 与 `无限循环开下一把`（兼容旧配置）。
- **征挑运行日志实时显示当前把数**：每把开局与结算都会在客户端日志明确输出「开始第 N 把 1943 挑战征服（古巴）」「第 N 把 1943 挑战征服已结算完成」（精确计数至第 50 把，超出自动显示 50+ 把），全部完成后输出总完成提示。

### 修复与优化
- **优化电脑端稳定性，修复挂机偶发闪退**：PC 独立包新增默认配置模板（`config/config.template.json`），首次启动默认关闭高频率「实时画面（LiveView）」后台轮询，避免每秒多次并发 ADB 截图引发底层 `SEHException` 闪退及数百 MB 日志膨胀。

## [v0.2.5] - 2026-12-27

### 新增
- **识别已有将领 (`识别已有将领`)**：支持从主大厅/统治/HQ/招募任意界面启动，自动遍历 HQ 招募金/银/铜全部 103 位将领，在客户端日志实时输出已拥有名单，并在扫描结束后自动导出结构化 JSON 文件（电脑端导出 `owned_generals.json`，手机端导出 `/sdcard/Download/MaaWC4_owned_generals.json`）。
- **同步电脑独立版选项**：独立绿色版打包配置补齐「战后自动补兵」与「识别已有将领」任务及选项。

### 修复
- **修复手机/电脑端「启动游戏」任务不结束**：补齐开屏标题画面实采模板（`startup/title_start.png` / `title_start_text.png`）并放宽冷启动超时至 `60s`，支持淡入期自动补点进入主大厅；若游戏原本已在统治/战场等界面运行则直接判定启动完成并正常结束。

## [v0.2.4] - 2026-12-27

### 新增
- **每场入侵后自动补充损失部队**：每场入侵结算返回统治界面后，自动打开「部队」面板逐一扫描全部 19 种兵种（步/坦/海/炮），通过亮红补兵按钮自动补满所有缺编兵种再继续下一场入侵（基于标题锚点偏移定位，兼容 16:9 电脑与 20:9 手机）。
- **战后自动补兵开关**：在「自动入侵」任务选项中新增 `战后自动补兵`（默认 `开启`，可切换 `关闭`）。

## [v0.2.3] - 2026-12-27

### 新增
- **全量 103 位将领图库**：从 HQ「招募」金/银/铜三页完整收集并校验 103 位将领头像（金将 27、银将 51、铜将 25），同步扩展自动入侵四兵种主将下拉菜单，招募新将领后可直接在界面切换。

### 修复与优化
- **修复电脑端高阶部队被低阶部队覆盖**：新增海战专用空蓝格模板（`hex_navy_empty.png`）+ 色块兜底，彻底解决海战占位光晕黏连导致的巡洋舰被驱逐舰替换问题；陆战空蓝格识别放宽至全地图区域并优先点击最小单格，避免相邻格黏连。
- **修复手机端有时仅部署 2 支队伍就提前开战**：在部署切换开战前增加 `550ms` 呼吸动画二次复检门控，防止单帧暗谷漏检提前点开战；并将超兵与次级兵种补位均扩展至 5 格，确保库存耗尽后自动补满全部空格。
- **优化将领识别精度**：将领头像匹配阈值微调至 `0.88`，避免相似头像误匹配。

## [v0.2.2] - 2026-12-27

### 新增
- **日常收菜 (`日常收菜`)**：进入统治自动领取奇观奖励、收完 `00:00:00` 派遣任务、领取商店「精英部队」每日免费礼包（零勋章消耗），并自动一键推荐派遣空闲绿色任务。
- **自动入侵 (`自动入侵`)**：支持陆/坦/炮/海四兵种统一优先部署单编超级兵种、再用多编下一级主力补满（步 4 / 坦 3 / 炮 3 / 海 2），自动识别将领头像并优先上在超级兵种上，随后开启 AI 自动战斗与左下角加速直至胜利结算。
- **电脑端自动更新配置**：独立包 `interface.json` 补齐 GitHub 更新源地址。

## [v0.2.1] - 2026-12-26

### 修复与优化
- **修复手机端后台模式点击古巴国旗偏移**：放慢地图拖拽并增加结束停顿与画面静止等待，新增底边国旗自动上移与点错国家自动关闭重试逻辑。
- **完善手机端自动更新与覆盖安装**：修复 GitHub Actions 签名与递增 `versionCode` 逻辑，支持同签名直接覆盖安装并自动解包最新资源。

## [v0.2.0] - 2026-12-26

### 新增
- 首个双端自动化发布版本，支持 **1943 挑战征服古巴自动跳过至结算**、Windows 电脑端 MFAAvalonia 图形界面与 Android 手机端独立 APK（适配小米 / 红米 Shizuku 后台模式）。
