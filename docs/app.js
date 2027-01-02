/* ==========================================================================
   MaaWC4 Website Controller
   Bilingual i18n (ZH / EN) · Interactive Command Deck · Box Preview · Tabs
   ========================================================================== */

(() => {
  const I18N = {
    zh: {
      __title: "MaaWC4 — 《世界征服者4》自动化战术助手",
      "nav.features": "作战模块",
      "nav.box": "Box 盘点",
      "nav.quickstart": "双端部署",
      "nav.telemetry": "性能与架构",
      "nav.faq": "常见问题",

      "hero.badge": "OPERATION MAA-WC4 · RELEASE v0.3.4 · AGPL-3.0",
      "hero.title1": "《世界征服者4》",
      "hero.title2": "全自动视觉指挥中枢",
      "hero.desc": "基于 MaaFramework 构建的双端开源自动化助手（谷歌国际服）。覆盖 1943 挑战征服古巴挂机、多屏日常收菜、自动入侵清图与 103 将领 / 47 精英部队 Box 盘点，同时支持 Windows 模拟器与 Android 免 Root 后台虚拟屏。",
      "hero.download": "下载最新版 (Releases)",
      "hero.guide": "快速部署指南",
      "hero.pill.win": "Windows · MFAAvalonia",
      "hero.pill.android": "Android · Shizuku 免 Root 虚拟屏",
      "hero.pill.mac": "macOS · PlayCover 纯资源包",
      "hero.pill.safe": "纯视觉识别 · 零内存修改",

      "metric.generals": "将领全量星级/技能识别",
      "metric.elites": "精英部队 Lv.1-12 采集",
      "metric.cuba": "1943 古巴加速单局躺赢",
      "metric.speed": "v0.3.4 视觉识别最高提速",

      "deck.device": "ADB 127.0.0.1:16384 · 720P",
      "deck.presetLabel": "SELECT PRESET // 一键场景预设",
      "deck.preset.cubaOvernight": "古巴通宵挂机",
      "deck.preset.dailyAll": "每日一条龙",
      "deck.preset.box": "Box 全量盘点",
      "deck.preset.cubaSingle": "古巴单局",
      "deck.queue": "TASK PIPELINE // 任务队列",
      "deck.footerLeft": "引擎: MaaFramework v5.14.3 · 零 Python 原生 C++17",
      "deck.footerRight": "● 异常自愈就绪 (3/3)",

      "features.kicker": "01 // TACTICAL MODULES",
      "features.title": "四大核心作战模块",
      "features.subtitle": "全部核心流程基于纯 JSON Pipeline 与双端原生 C++17 导出组件实现，开箱即用、免装 Python，从挂机刷资源到日常清图与账号盘点一站闭环。",

      "f1.tag": "主力刷资源",
      "f1.title": "1943 挑战征服 · 古巴全自动挂机",
      "f1.desc": "支持从主大厅、征服页、战场内或结算页任意界面一键启动，全自动双校验选定古巴开局并加速跳过至结算，实测单局约 10 分钟稳定躺赢。",
      "f1.li1": "古巴国旗与 <code>&gt;&gt;</code> 加速按钮采用 <code>green_mask</code> 掩码，抗海洋、城名与兵种血圈干扰",
      "f1.li2": "自动清理开局简报、各国参战、历史事件与「结束回合」全部弹窗",
      "f1.li3": "支持单局停止、指定局数（1~999）或通宵无限循环，可自选保护手打存档",
      "f1.li4": "<code>on_error</code> 闪退/超时自动拉起续跑（最多 3 次）+ 双端实时战报写入 <code>cuba_stats.json/.md</code>",

      "f2.tag": "日常减负",
      "f2.title": "日常收菜 & 四屏自适应派遣",
      "f2.desc": "覆盖启动清弹窗、多账号 1~4 号位自动选号登录、统治奇观收取、多屏绿色任务动态派遣与多选框全量通行证领奖。",
      "f2.li1": "4 屏（首屏 + 向下滚动 3 次）动态扫描，按绿标纵坐标精准定位，绝不误点倒计时中任务",
      "f2.li2": "滚动后自动顺手收取新露出的 <code>00:00:00</code> 已完成派遣，将领不足安全跳过",
      "f2.li3": "PI v2 多选框自由勾选：商店免费精英礼包、每日任务/精英战令、成就、战争与征服通行证",
      "f2.li4": "多账号启动【选择账户】弹窗自动登录，单账号用户零干扰",

      "f3.tag": "智能清图",
      "f3.title": "自动入侵 · 兵种配将与失败跳过",
      "f3.desc": "自动遍历统治界面入侵关卡，识别步/坦/炮/海兵种部署最高级部队与指定主将，开启 AI 自动战斗与加速直至全部清空。",
      "f3.li1": "纯 JSON 联合识别自动跳过满百次解锁的【入侵扫荡】行，中英双语通用免 OCR",
      "f3.li2": "v0.3.4 新增「战败自动跳过打下一场」（默认）与「重试 1 次后跳过」，最多连续跳过 5 场不卡死",
      "f3.li3": "支持四大兵种主将头像自定义选择、战后自动补兵及单场/清空全部双模式",
      "f3.li4": "接入每槽独立 <code>on_error</code> 闪退/超时自愈与有限步结算防空点保护",

      "f4.tag": "资产盘点",
      "f4.title": "账号 Box 全量盘点 & AI 配将生态",
      "f4.desc": "一键采集指挥官等级、103 位金/银/铜将领（含实机星级与 49 种技能等级）及 47 种精英部队（Lv.1~Lv.12），双端离线原生写出完整档案。",
      "f4.li1": "Windows 内置 <code>wc4export.exe</code>、Android 内置 <code>libwc4export.so</code>，同一套 C++17 零依赖引擎",
      "f4.li2": "原子双文件落盘防残缺，空报告保护防止异常中断覆盖已有 Box 数据",
      "f4.li3": "自动产出 <code>account_box.json</code>、<code>.md</code> 以及一键发帖/问 AI 卡片 <code>account_box_card.md</code>",
      "f4.li4": "配套 <code>tools/box_advisor.py</code> 生成自定义目标 AI 提示词、MaaMCP 紧凑 JSON 与矢量 SVG 战力卡",

      "box.kicker": "02 // ACCOUNT BOX & AI ADVISOR",
      "box.title": "盘点一次，多格式直出社区求助与 AI 配将",
      "box.subtitle": "无论是去贴吧 / NGA / B站求助配将，还是直接丢给 DeepSeek / Gemini / ChatGPT / Claude 或 MaaMCP 做阵容规划，MaaWC4 已经把数据整理成最省心、最低 Token 的格式。",
      "box.tab.card": "社区求助卡片 (.md)",
      "box.tab.prompt": "AI 配将提示词",
      "box.tab.json": "MaaMCP 紧凑 JSON",
      "box.svgTitle": "《世界征服者4》账号 Box 战力卡片",
      "box.svgSub": "tools/box_advisor.py --format svg",
      "box.kpi.hq": "指挥官等级",
      "box.kpi.gen": "已有将领",
      "box.kpi.gold": "金将数量",
      "box.kpi.elite": "精英部队",
      "box.role.tank": "坦克 (11)",
      "box.role.tankVal": "古德里安 [6★装|装甲突击5/闪击战5/鼓舞5] · 曼施泰因 · 罗科索夫斯基 · 隆美尔 · 巴顿",
      "box.role.art": "火炮 (8)",
      "box.role.artVal": "科涅夫 [6★炮|炮兵领导者5/精准5/鼓舞5] · 朱可夫 · 布鲁克 · 克鲁格",
      "box.role.elite": "主力精英梯队 (Lv.5+)",
      "box.role.eliteVal": "虎王坦克 Lv.9 · 古斯塔夫重炮 Lv.7 · B-4榴弹炮 Lv.9 · 鹰眼部队 Lv.8 · 黎塞留级 Lv.6",
      "box.svgFoot": "* 示意卡片：真实扫描将输出你的全部实机星级、49 种技能与 47 支精英等级",

      "qs.kicker": "03 // DEPLOYMENT & QUICKSTART",
      "qs.title": "全平台部署与快速上手",
      "qs.subtitle": "从 Windows 电脑模拟器到 Android 免 Root 后台虚拟屏，再到 macOS PlayCover 与开发者源码调试，按你的设备切换对应指南。",
      "qs.tab.win": "Windows 电脑端 (模拟器)",
      "qs.tab.android": "Android 手机端 (免 Root)",
      "qs.tab.dev": "纯资源包 & 开发者 CLI",

      "qs.win.s1.title": "下载解压成品包",
      "qs.win.s1.desc": "前往 GitHub Releases 下载 <code>MaaWC4-win-x64-v*.zip</code>，解压到不含特殊字符的本地目录（需系统安装 .NET 10 Runtime）。",
      "qs.win.s2.title": "设置 16:9 横屏与 ADB",
      "qs.win.s2.desc": "将模拟器分辨率统一设为 <code>1280×720</code> 或 <code>1920×1080</code> 横屏并开启 ADB 调试，MuMu 12 / 雷电 9 自动启用高速内存截图。",
      "qs.win.s3.title": "选择预设一键开跑",
      "qs.win.s3.desc": "双击 <code>MFAAvalonia.exe</code> 连接设备，在顶部预设中选择「每日一条龙」或「1943 古巴通宵无限挂机」，点击开始即可。",
      "qs.win.emuTitle": "EMULATOR COMPATIBILITY MATRIX // 多模拟器支持一览",
      "qs.win.emuSub": "16:9 横屏 · ADB 自动发现",
      "qs.tbl.emu": "模拟器",
      "qs.tbl.adb": "ADB 开关位置",
      "qs.tbl.port": "默认端口",
      "qs.tbl.note": "特性说明",
      "qs.emu.rec": "推荐",
      "qs.emu.mumu": "MuMu 模拟器 12",
      "qs.emu.mumuAdb": "默认开启，无需手动配置",
      "qs.emu.mumuNote": "自动启用 MaaFramework EmulatorExtras 高速内存截图",
      "qs.emu.ld": "雷电模拟器 9",
      "qs.emu.ldAdb": "设置 → 其他设置 → 开启 ADB 调试",
      "qs.emu.ldNote": "自动启用 MaaFramework EmulatorExtras 高速内存截图",
      "qs.emu.bs": "蓝叠 BlueStacks 5",
      "qs.emu.bsAdb": "设置 → 高级 → 开启 Android 调试桥",
      "qs.emu.bsNote": "动态读取配置文件，多开端口自动识别",
      "qs.emu.nox": "夜神 / 逍遥模拟器",
      "qs.emu.noxAdb": "默认开启 ADB",
      "qs.emu.noxNote": "保持 16:9 横屏即可直接连接运行",

      "qs.and.s1.title": "安装 APK",
      "qs.and.s1.desc": "下载 <code>MaaWC4-android-arm64-v8a-v*.apk</code>，安装至 Android 9+ 64 位手机。",
      "qs.and.s2.title": "激活 Shizuku",
      "qs.and.s2.desc": "开启开发者选项「USB 调试」与「无线调试」，配对激活 Shizuku 并授权 MaaWC4。",
      "qs.and.s3.title": "权限与保活",
      "qs.and.s3.desc": "授予通知权限与电池无限制白名单；小米/红米澎湃 OS 务必开启「USB 调试（安全设置）」。",
      "qs.and.s4.title": "后台虚拟屏开挂",
      "qs.and.s4.desc": "连接 Shizuku 后选用 720P 后台虚拟屏，同时勾选「启动游戏」与挂机任务，前台照常刷手机。",
      "qs.and.bgBadge": "RECOMMENDED // 推荐模式",
      "qs.and.bgTitle": "后台模式（720P 虚拟屏）",
      "qs.and.bgDesc": "在系统独立虚拟显示器中运行《世界征服者4》，完全不占用当前屏幕！前台可正常聊天、看视频或锁屏待机。启动前请先从最近任务中划掉前台运行中的游戏，并同时勾选「启动游戏」。",
      "qs.and.fgBadge": "FOREGROUND // 前台模式",
      "qs.and.fgTitle": "前台模式（悬浮球 + 20:9 全面屏适配）",
      "qs.and.fgDesc": "直接操作当前手机屏幕，支持悬浮球一键启停与状态查看，核心识别与触控区域已全面适配 20:9 全面屏，挂机战报与账号 Box 直接写出至 <code>/sdcard/Download/MaaWC4_*</code>。",

      "qs.dev.resTitle": "跨平台纯资源包（含 macOS PlayCover）",
      "qs.dev.resDesc": "每次发布同步提供轻量纯资源包 <code>MaaWC4-resource-v*.zip</code>（仅含 <code>interface.json</code> 与 <code>resource/</code>），内置 macOS PlayCover 控制器条目，便于 macOS / Linux / MXU / MaaFwApp 直接导入与快速热更。",
      "qs.dev.mpe": "仓库内置 <code>.vscode/extensions.json</code>，在 VS Code 中安装官方 <strong>Maa Pipeline Support</strong> 后即可通过内置 <strong>MaaPipelineEditor (MPE)</strong> 可视化编辑节点拓扑与 ROI。",
      "qs.dev.cliTitle": "本地构建、调试与 Box 工具链",
      "qs.dev.copy": "复制命令",
      "qs.dev.copied": "已复制 ✓",

      "tel.kicker": "04 // ENGINEERING TELEMETRY · v0.3.4",
      "tel.title": "硬核性能优化与稳健工程架构",
      "tel.subtitle": "v0.3.4 针对视觉热路径、日志解析与多模拟器探测完成系统级重构，把长时间挂机和全量盘点的每一毫秒压榨到极致。",
      "tel.benchTitle": "BENCHMARK // v0.3.4 实测加速对比",
      "tel.b1.name": "离线头像粗筛 + 多线程复核",
      "tel.b2.name": "古巴战报流式日志解析",
      "tel.b3.name": "14 端口多模拟器并发探测",
      "tel.b4.name": "49 种技能徽章 BLAS SGEMM 批量匹配",
      "tel.b5.name": "单将领详情扫描截图帧数",
      "tel.b5.val": "65 帧 → 21 帧",
      "tel.p1.title": "零侵入纯视觉路线",
      "tel.p1.desc": "仅依赖外部画面截图识别与系统级模拟触控，绝不读取或修改游戏内存、绝不篡改客户端、绝不拦截或伪造网络封包。",
      "tel.p2.title": "双端共用 C++17 原生引擎",
      "tel.p2.desc": "Windows <code>wc4export.exe</code> 与 Android <code>libwc4export.so</code> 共用单遍流式扫描与 O(1) 环形缓冲实现，免装 Python 即可实时战报与盘点。",
      "tel.p3.title": "闪退自愈与原子写盘",
      "tel.p3.desc": "主挂机循环内置 <code>on_error</code> 自动重拉游戏归位（最多连续 3 次），导出采用双文件暂存原子替换，彻底杜绝损坏旧数据。",
      "tel.p4.title": "端到端 CI 与仿真测试",
      "tel.p4.desc": "配备跨平台黄金样本契约测试、C++ Tasker 状态机仿真与 GitHub Actions 双端自动构建，每次发版均经过自动化回归验证。",

      "rel.kicker": "05 // RECENT OPERATIONS",
      "rel.title": "近期版本演进",
      "rel.v034.title": "入侵战败自动跳过 + 全链路极限提速",
      "rel.v034.desc": "自动入侵新增战败后跳过打下一场（最多连续跳过 5 场）；将领扫描提速 3.1×、BLAS 技能识别提速 4.7×、离线头像粗筛 32.4×、多模拟器端口探测 12.4×。",
      "rel.v033.title": "多账号自动选号登录",
      "rel.v033.desc": "支持启动与闪退自愈时自动处理【选择账户】弹窗，可在全局设置中选择第 1~4 个账户并带越界安全回退。",
      "rel.v032.title": "日常 4 屏动态派遣 & 入侵扫荡跳过",
      "rel.v032.desc": "绿色派遣升级 4 屏自适应滚动扫描不误点；纯 JSON 自动识别并跳过满百次解锁的【入侵扫荡】行。",
      "rel.v031.title": "古巴双端实时战报 & AI 配将卡片生态",
      "rel.v031.desc": "双端自动推送/落盘 <code>cuba_stats</code> 战报；新增 <code>account_box_card.md</code> 与 <code>box_advisor.py</code>（AI 提示词 / MaaMCP / SVG 卡）及多模拟器统一发现。",
      "rel.v030.title": "PI v2 体验大升级 & Windows 原生 C++ 导出",
      "rel.v030.desc": "引入任务分组、4 套一键预设、中英双语界面、<code>wc4export.exe</code>、<code>green_mask</code> 掩码、闪退 <code>on_error</code> 自愈与跨平台纯资源包。",
      "rel.all": "查看完整更新日志 (CHANGELOG.md) →",

      "faq.kicker": "06 // FIELD MANUAL · FAQ",
      "faq.title": "常见疑问与避坑指南",
      "faq.q1": "古巴挂机会不会覆盖我手打的征服存档？",
      "faq.a1": "默认选项为「自动覆盖开始新局」以便通宵连刷；如果你有正在手打的重要征服存档，只需在「1943挑战征服-古巴挂机跳过」的「已有征服存档处理」选项中改为「保留存档并停止」，检测到存档即会安全停机。",
      "faq.q2": "为什么支持谷歌国际服，是否会封号或修改游戏？",
      "faq.a2": "MaaWC4 面向谷歌国际服（<code>com.easytech.wc4.android</code>），严格基于外部图像识别与系统模拟触控，不修改内存、不篡改客户端、不拦截或伪造网络封包。仍请遵守游戏用户协议并自行评估使用风险。",
      "faq.q3": "从 v0.2.10 或更早版本如何平滑升级？",
      "faq.a3": "新版默认使用 GitHub Releases 检查更新。若旧版未收到提醒，可在更新设置中切换下载源至 GitHub；Windows 建议退出后备份 <code>config</code> 并用新版完整 ZIP 覆盖，Android 直接覆盖安装同签名新版 APK 即可。",
      "faq.q4": "小米 / 红米手机用 Shizuku 连接失败或无法点击？",
      "faq.a4": "小米 / 红米（MIUI / 澎湃 OS）在开发者选项中除「USB 调试」和「无线调试」外，必须同时开启「USB 调试（安全设置）」，并在应用信息中给予 MaaWC4 通知权限与电池无限制白名单。",
      "faq.q5": "遇到卡死或未识别如何高效反馈？",
      "faq.a5": "点击客户端日志目录，打包 <code>debug/maafw.log</code> 及报错时间点截图，前往 GitHub Issues 提交即可；也可使用社区工具 MaaLogAnalyzer 可视化排查节点轨迹。",

      "cta.kicker": "READY FOR DEPLOYMENT",
      "cta.title": "解放双手，把精力留给真正的战略决策",
      "cta.desc": "完全开源免费（AGPL-3.0），欢迎下载体验、提交反馈或在 GitHub 上点亮 Star 支持项目持续演进。",
      "cta.download": "前往 Releases 下载",
      "cta.issues": "提交反馈 / Issues",

      "footer.disclaimerTitle": "免责声明：",
      "footer.disclaimer": "本项目仅基于外部画面图像识别与系统模拟触控，用于学习 MaaFramework 自动化框架与技术交流，不修改游戏内存、不篡改游戏客户端、不拦截或伪造网络封包。请遵守游戏用户协议，使用本项目产生的一切风险由使用者自行承担。",
      "footer.authors": '由 <a href="https://github.com/sjcsjccc" target="_blank" rel="noopener noreferrer">@sjcsjccc</a> 与 <a href="https://github.com/MORTEN-Gaming" target="_blank" rel="noopener noreferrer">@MORTEN-Gaming</a> 共同开发 · 采用 GNU AGPL-3.0 协议开源。',
      "footer.thanks": "OPEN SOURCE ACKNOWLEDGEMENTS // 开源致谢"
    },

    en: {
      __title: "MaaWC4 — World Conqueror 4 Automation Assistant",
      "nav.features": "Modules",
      "nav.box": "Account Box",
      "nav.quickstart": "Quickstart",
      "nav.telemetry": "Benchmarks",
      "nav.faq": "FAQ",

      "hero.badge": "OPERATION MAA-WC4 · RELEASE v0.3.4 · AGPL-3.0",
      "hero.title1": "World Conqueror 4",
      "hero.title2": "Visual Automation Command HQ",
      "hero.desc": "Open-source cross-platform assistant built on MaaFramework for WC4 Global. Automate 1943 Challenge Conquest Cuba farming, multi-screen dailies, smart invasions, and full 103-general / 47-elite-force Account Box scanning on Windows emulators and rootless Android virtual displays.",
      "hero.download": "Download Latest Release",
      "hero.guide": "Quickstart Guide",
      "hero.pill.win": "Windows · MFAAvalonia",
      "hero.pill.android": "Android · Rootless Shizuku Virtual Display",
      "hero.pill.mac": "macOS · PlayCover Resource Pack",
      "hero.pill.safe": "Pure Vision · Zero Memory Tampering",

      "metric.generals": "Generals w/ Stars & Skills",
      "metric.elites": "Elite Forces Lv.1-12 Scanned",
      "metric.cuba": "Avg. 1943 Cuba AFK Match",
      "metric.speed": "v0.3.4 Peak Vision Speedup",

      "deck.device": "ADB 127.0.0.1:16384 · 720P",
      "deck.presetLabel": "SELECT PRESET // ONE-CLICK OPERATIONS",
      "deck.preset.cubaOvernight": "1943 Cuba Overnight",
      "deck.preset.dailyAll": "Daily All-in-One",
      "deck.preset.box": "Full Account Box",
      "deck.preset.cubaSingle": "1943 Cuba Single",
      "deck.queue": "TASK PIPELINE // EXECUTION QUEUE",
      "deck.footerLeft": "MaaFramework v5.14.3 · Native C++17",
      "deck.footerRight": "● SELF-HEAL (3/3)",

      "features.kicker": "01 // TACTICAL MODULES",
      "features.title": "Four Core Operational Modules",
      "features.subtitle": "Powered by pure JSON pipelines and a shared C++17 native export engine with zero Python dependency—ready out of the box from AFK conquest farming to full account inventory.",

      "f1.tag": "AFK Farming",
      "f1.title": "1943 Challenge Conquest · Cuba AFK Loop",
      "f1.desc": "Launch from lobby, conquest map, battlefield, or settlement screen. Dual-verifies Cuba selection, enables AI speedup, and skips turns until victory (~10 min/match).",
      "f1.li1": "Uses <code>green_mask</code> on Cuba flag &amp; <code>&gt;&gt;</code> speedup button to resist ocean, city label &amp; HP ring noise",
      "f1.li2": "Auto-dismisses intro briefings, war declarations, historical events, and end-turn confirmations",
      "f1.li3": "Supports single round, N rounds (1–999), or overnight infinite loop with optional manual-save protection",
      "f1.li4": "Built-in <code>on_error</code> crash/timeout recovery (up to 3×) + live <code>cuba_stats.json/.md</code> battle reports",

      "f2.tag": "Daily Routine",
      "f2.title": "Daily Claims & 4-Screen Adaptive Dispatch",
      "f2.desc": "Handles game launch, multi-account slot (1–4) auto-login, wonder rewards, adaptive 4-screen green task dispatching, and multi-select pass/shop claims.",
      "f2.li1": "Scans up to 4 screens dynamically via green badge Y-anchors so running countdown tasks are never misclicked",
      "f2.li2": "Auto-collects newly revealed <code>00:00:00</code> finished tasks while safely skipping when generals are busy",
      "f2.li3": "PI v2 checkbox selection: Free Daily Shop Bundle, Elite Pass, Achievements, War &amp; Conquest Passes",
      "f2.li4": "Seamless Select-Account popup login for multi-account setups without affecting single-account players",

      "f3.tag": "Auto Combat",
      "f3.title": "Auto Invasion · Smart Deploy & Defeat Skip",
      "f3.desc": "Traverses Domination invasions, deploys top-tier branch units, assigns chosen generals by portrait, enables AI battle + speedup, and replenishes troops automatically.",
      "f3.li1": "Pure-JSON dual detection skips unlocked Invasion Sweep rows in both Chinese &amp; English without OCR",
      "f3.li2": "v0.3.4 adds 'Skip to next on defeat' (default) &amp; 'Retry once then skip' (up to 5 consecutive skips)",
      "f3.li3": "Custom Tank / Artillery / Infantry / Navy general selection, auto-replenish, and single/all modes",
      "f3.li4": "Per-slot <code>on_error</code> crash recovery and bounded settlement taps prevent infinite stall loops",

      "f4.tag": "Inventory & AI",
      "f4.title": "Full Account Box & AI Advisor Ecosystem",
      "f4.desc": "Captures HQ level, all 103 Gold/Silver/Bronze generals (actual stars &amp; 49 skills), and all 47 Elite Forces (Lv.1–12), exported natively on both PC and Android.",
      "f4.li1": "Shared C++17 zero-dependency engine across Windows <code>wc4export.exe</code> &amp; Android <code>libwc4export.so</code>",
      "f4.li2": "Atomic paired writes &amp; empty-report protection ensure interrupted scans never corrupt previous exports",
      "f4.li3": "Auto-generates <code>account_box.json</code>, <code>.md</code>, and copy-paste community/AI card <code>account_box_card.md</code>",
      "f4.li4": "Offline <code>tools/box_advisor.py</code> builds goal-specific AI prompts, MaaMCP compact JSON &amp; vector SVG cards",

      "box.kicker": "02 // ACCOUNT BOX & AI ADVISOR",
      "box.title": "Scan Once, Export Everywhere for Community & LLMs",
      "box.subtitle": "Whether posting in forums for lineup advice or feeding your roster into DeepSeek, Gemini, ChatGPT, Claude, or MaaMCP, MaaWC4 formats your account into crisp, token-efficient outputs.",
      "box.tab.card": "Community Card (.md)",
      "box.tab.prompt": "AI Advisor Prompt",
      "box.tab.json": "MaaMCP Compact JSON",
      "box.svgTitle": "World Conqueror 4 Account Box Card",
      "box.svgSub": "tools/box_advisor.py --format svg",
      "box.kpi.hq": "HQ Level",
      "box.kpi.gen": "Generals",
      "box.kpi.gold": "Gold Tier",
      "box.kpi.elite": "Elite Forces",
      "box.role.tank": "Armor (11)",
      "box.role.tankVal": "Guderian [6★Armor|Armored Assault 5/Blitzkrieg 5/Inspiration 5] · Manstein · Rokossovsky · Rommel · Patton",
      "box.role.art": "Artillery (8)",
      "box.role.artVal": "Konev [6★Art|Artillery Leader 5/Accuracy 5/Inspiration 5] · Zhukov · Brooke · Kluge",
      "box.role.elite": "Core Elite Forces (Lv.5+)",
      "box.role.eliteVal": "King Tiger Lv.9 · Heavy Gustav Lv.7 · B-4 Howitzer Lv.9 · Hawkeye Force Lv.8 · Richelieu Lv.6",
      "box.svgFoot": "* Sample preview: actual scan outputs your real stars, 49 skills, and all 47 elite levels",

      "qs.kicker": "03 // DEPLOYMENT & QUICKSTART",
      "qs.title": "Cross-Platform Deployment & Quickstart",
      "qs.subtitle": "Switch tabs for Windows desktop emulators, rootless Android virtual display, or macOS PlayCover & local CLI development.",
      "qs.tab.win": "Windows Desktop (Emulator)",
      "qs.tab.android": "Android (Rootless Shizuku)",
      "qs.tab.dev": "Resource Pack & Dev CLI",

      "qs.win.s1.title": "Download & Extract",
      "qs.win.s1.desc": "Grab <code>MaaWC4-win-x64-v*.zip</code> from GitHub Releases and extract to a clean path without special characters (.NET 10 Runtime required).",
      "qs.win.s2.title": "Set 16:9 Landscape & ADB",
      "qs.win.s2.desc": "Configure your emulator to <code>1280×720</code> or <code>1920×1080</code> landscape with ADB enabled. MuMu 12 &amp; LDPlayer 9 auto-enable high-speed memory capture.",
      "qs.win.s3.title": "Pick a Preset & Launch",
      "qs.win.s3.desc": "Open <code>MFAAvalonia.exe</code>, connect your device, select 'Daily All-in-One' or '1943 Cuba Overnight' in Presets, and click Start.",
      "qs.win.emuTitle": "EMULATOR COMPATIBILITY MATRIX",
      "qs.win.emuSub": "16:9 Landscape · Auto ADB Discovery",
      "qs.tbl.emu": "Emulator",
      "qs.tbl.adb": "ADB Setting",
      "qs.tbl.port": "Default Port",
      "qs.tbl.note": "Highlights",
      "qs.emu.rec": "Recommended",
      "qs.emu.mumu": "MuMu Player 12",
      "qs.emu.mumuAdb": "Enabled by default",
      "qs.emu.mumuNote": "Auto-enables MaaFramework EmulatorExtras fast memory screencap",
      "qs.emu.ld": "LDPlayer 9",
      "qs.emu.ldAdb": "Settings → Other → Enable ADB debugging",
      "qs.emu.ldNote": "Auto-enables MaaFramework EmulatorExtras fast memory screencap",
      "qs.emu.bs": "BlueStacks 5",
      "qs.emu.bsAdb": "Settings → Advanced → Enable Android Debug Bridge",
      "qs.emu.bsNote": "Reads bluestacks.conf dynamically for multi-instance ports",
      "qs.emu.nox": "Nox / MEmu",
      "qs.emu.noxAdb": "Enabled by default",
      "qs.emu.noxNote": "Ready to connect in standard 16:9 landscape mode",

      "qs.and.s1.title": "Install APK",
      "qs.and.s1.desc": "Download and install <code>MaaWC4-android-arm64-v8a-v*.apk</code> on Android 9+ (64-bit) devices.",
      "qs.and.s2.title": "Activate Shizuku",
      "qs.and.s2.desc": "Enable USB Debugging &amp; Wireless Debugging in Developer Options, pair Shizuku, and authorize MaaWC4.",
      "qs.and.s3.title": "Permissions & Keep-Alive",
      "qs.and.s3.desc": "Grant notifications &amp; unrestricted battery; on Xiaomi/HyperOS also enable 'USB debugging (Security settings)'.",
      "qs.and.s4.title": "Run on Virtual Display",
      "qs.and.s4.desc": "Select 720P Background Virtual Display, check 'Launch Game' + your farming task, and keep using your phone normally.",
      "qs.and.bgBadge": "RECOMMENDED MODE",
      "qs.and.bgTitle": "Background Mode (720P Virtual Display)",
      "qs.and.bgDesc": "Runs World Conqueror 4 inside an isolated virtual display while leaving your screen free for chatting, video, or standby. Swipe WC4 away from recents first and keep 'Launch Game' checked.",
      "qs.and.fgBadge": "FOREGROUND MODE",
      "qs.and.fgTitle": "Foreground Mode (Floating Control + 20:9 Support)",
      "qs.and.fgDesc": "Operates directly on your active display with a floating toggle widget and full 20:9 tall-screen compatibility. Battle stats &amp; Box reports save to <code>/sdcard/Download/MaaWC4_*</code>.",

      "qs.dev.resTitle": "Cross-Platform Resource Pack (incl. macOS PlayCover)",
      "qs.dev.resDesc": "Every release publishes a lightweight <code>MaaWC4-resource-v*.zip</code> containing only <code>interface.json</code> and <code>resource/</code> with a built-in macOS PlayCover controller entry for fast updates and cross-platform runners.",
      "qs.dev.mpe": "Includes <code>.vscode/extensions.json</code> for the official <strong>Maa Pipeline Support</strong> extension and visual <strong>MaaPipelineEditor (MPE)</strong> node/ROI editing.",
      "qs.dev.cliTitle": "Local Testing, CLI Debug & Box Toolchain",
      "qs.dev.copy": "Copy Commands",
      "qs.dev.copied": "Copied ✓",

      "tel.kicker": "04 // ENGINEERING TELEMETRY · v0.3.4",
      "tel.title": "Performance Benchmarks & Resilient Architecture",
      "tel.subtitle": "v0.3.4 overhauled visual hot paths, log parsers, and emulator discovery to squeeze maximum speed and stability out of every overnight run.",
      "tel.benchTitle": "BENCHMARK // v0.3.4 MEASURED SPEEDUPS",
      "tel.b1.name": "Offline Avatar Coarse Filter + Parallel Verify",
      "tel.b2.name": "Cuba Stats Streaming Log Parser",
      "tel.b3.name": "14-Port Concurrent Emulator Discovery",
      "tel.b4.name": "49-Skill Badge BLAS SGEMM Batch Match",
      "tel.b5.name": "General Detail Scan Frames",
      "tel.b5.val": "65 → 21 frames",
      "tel.p1.title": "Pure Non-Invasive Vision",
      "tel.p1.desc": "Relies strictly on external screen recognition and OS input simulation—never reads/modifies memory, patches game binaries, or touches network traffic.",
      "tel.p2.title": "Shared C++17 Native Export Engine",
      "tel.p2.desc": "Windows <code>wc4export.exe</code> and Android <code>libwc4export.so</code> share single-pass streaming parsers &amp; O(1) ring buffers with zero Python runtime required.",
      "tel.p3.title": "Crash Self-Healing & Atomic Writes",
      "tel.p3.desc": "Core loops auto-relaunch and resume up to 3 times via <code>on_error</code>; paired atomic temp-file swaps protect existing Box &amp; stats reports.",
      "tel.p4.title": "End-to-End CI & State Simulation",
      "tel.p4.desc": "Backed by cross-platform golden contract tests, C++ Tasker state-machine simulations, and automated GitHub Actions builds on every release.",

      "rel.kicker": "05 // RECENT OPERATIONS",
      "rel.title": "Recent Release Timeline",
      "rel.v034.title": "Auto-Invasion Defeat Skip & Engine Speedups",
      "rel.v034.desc": "Skip defeated invasions automatically (up to 5 slots); 3.1× faster general scans, 4.7× BLAS skill matching, 32.4× offline avatar scan, 12.4× port probing.",
      "rel.v033.title": "Multi-Account Auto-Login",
      "rel.v033.desc": "Automatically handles the Select Account dialog on launch &amp; recovery for slots 1–4 with safe fallback to slot 1.",
      "rel.v032.title": "4-Screen Daily Dispatch & Invasion Sweep Skip",
      "rel.v032.desc": "Upgraded green dispatches to 4-screen adaptive scrolling; pure-JSON detection skips 100-clear Invasion Sweep rows.",
      "rel.v031.title": "Live Cuba Battle Stats & AI Box Advisor",
      "rel.v031.desc": "Cross-platform real-time <code>cuba_stats</code> push &amp; export, community/AI cards via <code>box_advisor.py</code>, and unified multi-emulator discovery.",
      "rel.v030.title": "Project Interface v2 & Windows Native C++ Agent",
      "rel.v030.desc": "Task groups, 4 presets, bilingual UI, <code>wc4export.exe</code>, <code>green_mask</code> templates, <code>on_error</code> crash self-healing, and standalone resource packs.",
      "rel.all": "View Full Changelog (CHANGELOG.md) →",

      "faq.kicker": "06 // FIELD MANUAL · FAQ",
      "faq.title": "Frequently Asked Questions",
      "faq.q1": "Will Cuba AFK farming overwrite my manual Conquest save?",
      "faq.a1": "By default it overwrites to enable continuous overnight loops. To protect an active manual campaign, switch 'Existing Conquest Save' under the Cuba task to 'Keep save and stop' so it halts safely when a save is detected.",
      "faq.q2": "Which game version is supported, and does it modify game memory?",
      "faq.a2": "MaaWC4 targets World Conqueror 4 Global (<code>com.easytech.wc4.android</code>) using purely external image recognition and OS touch simulation—no memory edits, binary patches, or packet interception. Please follow the game's ToS and use at your own discretion.",
      "faq.q3": "How do I upgrade from v0.2.10 or earlier?",
      "faq.a3": "New versions check GitHub Releases by default. If an older build doesn't notify, switch the update source to GitHub in settings. On Windows, back up <code>config</code> and extract the new ZIP over the folder; on Android, install the new same-signature APK directly.",
      "faq.q4": "Why does Shizuku fail to tap on Xiaomi / Redmi (HyperOS / MIUI)?",
      "faq.a4": "Besides USB Debugging and Wireless Debugging, Xiaomi/Redmi devices require enabling 'USB debugging (Security settings)' in Developer Options, plus unrestricted battery and notification permissions for MaaWC4.",
      "faq.q5": "How should I report a stuck node or recognition issue?",
      "faq.a5": "Open the client log folder, zip <code>debug/maafw.log</code> along with screenshots around the error timestamp, and open an issue on GitHub. You can also inspect node traces visually using MaaLogAnalyzer.",

      "cta.kicker": "READY FOR DEPLOYMENT",
      "cta.title": "Automate the Grind. Focus on Grand Strategy.",
      "cta.desc": "100% open source under AGPL-3.0. Download the latest release, open an issue with feedback, or star the repo on GitHub.",
      "cta.download": "Download from Releases",
      "cta.issues": "Report Issue / Feedback",

      "footer.disclaimerTitle": "Disclaimer: ",
      "footer.disclaimer": "This project relies solely on external visual recognition and simulated OS input for learning MaaFramework and technical exchange. It does not modify game memory, tamper with the game client, or intercept/forge network packets. Please comply with the game's Terms of Service; all usage risks remain with the user.",
      "footer.authors": 'Co-developed by <a href="https://github.com/sjcsjccc" target="_blank" rel="noopener noreferrer">@sjcsjccc</a> &amp; <a href="https://github.com/MORTEN-Gaming" target="_blank" rel="noopener noreferrer">@MORTEN-Gaming</a> · Released under GNU AGPL-3.0.',
      "footer.thanks": "OPEN SOURCE ACKNOWLEDGEMENTS"
    }
  };

  const PRESETS = {
    cuba_overnight: {
      zh: {
        desc: "启动游戏后无限循环挂机 1943 挑战征服古巴，自动加速、自动结算并支持超时/闪退自愈续跑（最多连续 3 次）。",
        outputTitle: "LIVE TELEMETRY // 实时战报推送 (cuba_stats.md)",
        tasks: [
          { name: "启动游戏", opt: "多账号槽位 #1 · 清弹窗" },
          { name: "1943挑战征服-古巴挂机跳过", opt: "无限循环 · 覆盖新局 · 标准稳定" }
        ],
        log: [
          '<span class="log-dim">[02:14:08]</span> <span class="log-green">[VICTORY]</span> 1943 挑战征服 · 古巴第 6 局结算完成',
          '<span class="log-gold">★ 古巴挂机累计战报</span> | 完成 6 局 | 胜 6 / 负 0 (100.0%)',
          '   累计耗时: 58m 42s | 均耗: 9m 47s/局 | 自愈: 0 次',
          '<span class="log-dim">[02:14:11]</span> 已写入 cuba_stats.json &amp; cuba_stats.md → 开下一局'
        ]
      },
      en: {
        desc: "Launch the game and farm 1943 Challenge Conquest as Cuba in an infinite loop with AI speedup, auto-settlement, and crash recovery (up to 3×).",
        outputTitle: "LIVE TELEMETRY // BATTLE REPORT (cuba_stats.md)",
        tasks: [
          { name: "Launch Game", opt: "Account #1 · Dismiss Notices" },
          { name: "1943 Challenge Conquest - Cuba AFK", opt: "Infinite Loop · Overwrite · Standard" }
        ],
        log: [
          '<span class="log-dim">[02:14:08]</span> <span class="log-green">[VICTORY]</span> 1943 Challenge Cuba Match #6 Settled',
          '<span class="log-gold">★ Cuba AFK Summary</span> | Runs: 6 | W 6 / L 0 (100.0%)',
          '   Total: 58m 42s | Avg: 9m 47s/run | Self-Heal: 0',
          '<span class="log-dim">[02:14:11]</span> Exported cuba_stats.json &amp; .md → Starting next run'
        ]
      }
    },
    daily_all_in_one: {
      zh: {
        desc: "自动启动游戏，依次完成奇观、4 屏派遣、商店免费礼包、精英战令、成就、战争/征服通行证领奖并清空全部入侵关卡。",
        outputTitle: "LIVE TELEMETRY // 每日一条龙执行流",
        tasks: [
          { name: "启动游戏", opt: "多账号槽位 #1" },
          { name: "日常收菜", opt: "4 项额外领奖全选 · 4 屏动态派遣" },
          { name: "自动入侵", opt: "清空全部 · 自动补兵 · 失败跳过" }
        ],
        log: [
          '<span class="log-dim">[08:01:12]</span> 统治奇观已领取 · 已收 4 个 00:00:00 派遣并重派',
          '<span class="log-dim">[08:02:05]</span> 商店每日免费精英礼包 &amp; 通行证全部领取完毕',
          '<span class="log-gold">[INVASION]</span> 自动跳过【入侵扫荡】行 → 部署装甲主将 + AI 加速',
          '<span class="log-green">[ALL DONE]</span> 入侵 5/5 处理完成（跳过高难失败 1 场）'
        ]
      },
      en: {
        desc: "Launch the game, claim wonders, 4-screen dispatches, free shop bundle, passes & achievements, then clear all available invasions.",
        outputTitle: "LIVE TELEMETRY // DAILY ROUTINE STREAM",
        tasks: [
          { name: "Launch Game", opt: "Account #1" },
          { name: "Daily Routine", opt: "All 4 Extra Claims · 4-Screen Dispatch" },
          { name: "Auto Invasion", opt: "Clear All · Replenish · Skip on Defeat" }
        ],
        log: [
          '<span class="log-dim">[08:01:12]</span> Wonders claimed · 4 finished dispatches collected',
          '<span class="log-dim">[08:02:05]</span> Free daily shop bundle &amp; pass rewards claimed',
          '<span class="log-gold">[INVASION]</span> Skipped Sweep row → Deployed Tank Gen + AI Fast',
          '<span class="log-green">[ALL DONE]</span> Invasions 5/5 processed (1 defeat safely skipped)'
        ]
      }
    },
    account_box: {
      zh: {
        desc: "一键采集指挥官等级、103 位将领（含实机星级与 49 种技能）及 47 种精英部队等级，原子写出 JSON、Markdown 与社区/AI 卡片。",
        outputTitle: "LIVE TELEMETRY // C++17 原生盘点导出",
        tasks: [
          { name: "账号Box完整导出", opt: "扫描实机星级与技能: 开启 · 完成后回大厅" }
        ],
        log: [
          '<span class="log-dim">[19:10:04]</span> HQ 指挥官 Lv.50 · 103 将领遍历完成（已拥有 38 位）',
          '<span class="log-dim">[19:11:22]</span> 单将领 21 帧高速采集 + BLAS 49 技能识别完成',
          '<span class="log-gold">[NATIVE C++]</span> wc4export.exe 单遍流式解析 (9.1ms)',
          '<span class="log-green">[EXPORTED]</span> account_box.json / .md / account_box_card.md'
        ]
      },
      en: {
        desc: "Scan HQ level, all 103 generals (actual stars & 49 skills), and 47 elite forces, exporting JSON, Markdown, and community/AI cards atomically.",
        outputTitle: "LIVE TELEMETRY // C++17 NATIVE BOX EXPORT",
        tasks: [
          { name: "Full Account Box Export", opt: "Stars & Skills: Scan · Return to Lobby" }
        ],
        log: [
          '<span class="log-dim">[19:10:04]</span> HQ Lv.50 · Traversed 103 generals (38 owned)',
          '<span class="log-dim">[19:11:22]</span> 21-frame capture + BLAS 49-skill recognition done',
          '<span class="log-gold">[NATIVE C++]</span> wc4export.exe single-pass stream (9.1ms)',
          '<span class="log-green">[EXPORTED]</span> account_box.json / .md / account_box_card.md'
        ]
      }
    },
    cuba_single: {
      zh: {
        desc: "自动完成单局 1943 挑战征服古巴挂机跳过，结算退回征服地图并推送本局战报后自动停止。",
        outputTitle: "LIVE TELEMETRY // 单局战报输出",
        tasks: [
          { name: "1943挑战征服-古巴挂机跳过", opt: "单局停止 · 可选保留已有存档" }
        ],
        log: [
          '<span class="log-dim">[21:00:03]</span> 检测到挑战征服 1943 → 双重校验选中【古巴】',
          '<span class="log-dim">[21:00:18]</span> green_mask 命中左下角 &gt;&gt; 加速按钮，开启全速跳过',
          '<span class="log-green">[VICTORY]</span> 回合 47 同盟胜利结算 · 本局耗时 9m 32s',
          '<span class="log-gold">[STOPPED]</span> 单局模式任务已安全停止'
        ]
      },
      en: {
        desc: "Complete one 1943 Challenge Conquest Cuba match, return to the conquest screen, log the match summary, and stop automatically.",
        outputTitle: "LIVE TELEMETRY // SINGLE ROUND OUTPUT",
        tasks: [
          { name: "1943 Challenge Conquest - Cuba AFK", opt: "Stop after 1 round · Optional save guard" }
        ],
        log: [
          '<span class="log-dim">[21:00:03]</span> Selected 1943 Challenge → Dual-verified [Cuba]',
          '<span class="log-dim">[21:00:18]</span> green_mask matched &gt;&gt; speedup button · Skipping turns',
          '<span class="log-green">[VICTORY]</span> Turn 47 Allied Victory · Match time 9m 32s',
          '<span class="log-gold">[STOPPED]</span> Single-round operation completed cleanly'
        ]
      }
    }
  };

  const BOX_SAMPLES = {
    card: {
      filename: "account_box_card.md",
      cmd: "Auto-generated by wc4export.exe / libwc4export.so",
      zh: `【世征4 账号 Box 速览】指挥官 Lv.50 | 将领 38/103（金 24 / 银 10 / 铜 4）| 精英部队 35/47
• 坦克(11): 古德里安[6★装|装甲突击5/闪击战5/装甲指挥官5/鼓舞5/谣言5*], 曼施泰因, 罗科索夫斯基, 隆美尔, 巴顿...
• 火炮(8): 科涅夫[6★炮|炮兵领导者5/精准5/爆破5/鼓舞5/劣势5*], 朱可夫, 布鲁克, 克鲁格...
• 步兵(6): 玛丽娜, 山下奉文, 樋口季一郎, 西蒙·海耶...
• 海军(7): 达尔朗, 山口多闻, 邓尼茨, 坎宁安...
• 主力精英(Lv.5+): 虎王坦克 Lv.9 · B-4榴弹炮 Lv.9 · 鹰眼部队 Lv.8 · 古斯塔夫重炮 Lv.7 · 黎塞留级 Lv.6`,
      en: `[WC4 Account Box Overview] HQ Lv.50 | Generals 38/103 (Gold 24 / Silver 10 / Bronze 4) | Elites 35/47
• Armor (11): Guderian[6★|Armored Assault 5/Blitzkrieg 5/Panzer Leader 5/Inspiration 5/Rumor 5*], Manstein, Rokossovsky, Rommel, Patton...
• Artillery (8): Konev[6★|Artillery Leader 5/Accuracy 5/Explosives 5/Inspiration 5/Inferior Victory 5*], Zhukov, Brooke, Kluge...
• Infantry (6): Malinovsky, Yamashita, Higuchi, Simo Hayha...
• Navy (7): Darlan, Yamaguchi, Donitz, Cunningham...
• Core Elites (Lv.5+): King Tiger Lv.9 · B-4 Howitzer Lv.9 · Hawkeye Force Lv.8 · Heavy Gustav Lv.7 · Richelieu Lv.6`
    },
    prompt: {
      filename: "ai_advisor_prompt.txt",
      cmd: 'tools/box_advisor.py account_box.json --format ai-prompt --goal "1943挑战征服速通"',
      zh: `你是一位资深《世界征服者4》(World Conqueror 4) 战术与养成顾问。
请根据我通过 MaaWC4 实机扫描导出的账号 Box 数据，围绕目标【1943挑战征服速通】给出建议：
1. 现有主力将领的自定义技能槽（带 * 标记）最优替换方案与勋章分配；
2. 优先拉升哪些精英部队（当前虎王 Lv.9 / B-4 Lv.9 / 鹰眼 Lv.8）性价比最高；
3. 下一步最值得入手或橙化的 3 位将领推荐顺序。

[以下自动附带紧凑 Box 清单，零冗余废话，可直接粘贴给 DeepSeek / Gemini / ChatGPT / Claude]`,
      en: `You are an expert World Conqueror 4 strategy and progression advisor.
Based on my live-scanned MaaWC4 Account Box below, optimize my roster for [1943 Challenge Conquest Speedrun]:
1. Best customizable skill swaps (marked with *) and medal assignments for core generals;
2. Highest-ROI Elite Force upgrade priorities (currently King Tiger Lv.9, B-4 Lv.9, Hawkeye Lv.8);
3. Top 3 next generals to recruit or train into ultimate/orange tier.

[Compact scanned Box data attached automatically — ready to paste into DeepSeek / Gemini / ChatGPT / Claude]`
    },
    json: {
      filename: "account_box_compact.json",
      cmd: "tools/box_advisor.py account_box.json --format compact-json",
      zh: `{
  "schema": "maawc4.box.compact.v1",
  "game": "World Conqueror 4",
  "hq_level": 50,
  "counts": { "generals": "38/103", "elite_forces": "35/47" },
  "generals": [
    {
      "id": "guderian", "name": "古德里安", "tier": "gold", "role": "tank",
      "stars": { "armor": 6, "marching": 5 },
      "skills": ["装甲突击5", "闪击战5", "装甲指挥官5", "鼓舞5*", "劣势5*"]
    }
  ],
  "elite_forces": [
    { "id": "king_tiger", "name": "虎王坦克", "cat": "armor", "lv": 9 },
    { "id": "b4_howitzer", "name": "B-4榴弹炮", "cat": "artillery", "lv": 9 }
  ]
}`,
      en: `{
  "schema": "maawc4.box.compact.v1",
  "game": "World Conqueror 4",
  "hq_level": 50,
  "counts": { "generals": "38/103", "elite_forces": "35/47" },
  "generals": [
    {
      "id": "guderian", "name": "Guderian", "tier": "gold", "role": "tank",
      "stars": { "armor": 6, "marching": 5 },
      "skills": ["Armored Assault 5", "Blitzkrieg 5", "Panzer Leader 5", "Inspiration 5*", "Inferior Victory 5*"]
    }
  ],
  "elite_forces": [
    { "id": "king_tiger", "name": "King Tiger", "cat": "armor", "lv": 9 },
    { "id": "b4_howitzer", "name": "B-4 Howitzer", "cat": "artillery", "lv": 9 }
  ]
}`
    }
  };

  const CLI_SNIPPETS = {
    zh: `# 1. 安装依赖并运行工程自检
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.\\.venv\\Scripts\\python.exe -m pytest -v

# 2. 命令行调试单个 Pipeline（支持多模拟器筛选）
.\\.venv\\Scripts\\python.exe tools\\run_cli.py --list-devices
.\\.venv\\Scripts\\python.exe tools\\run_cli.py --task WC4_Conquest1943Cuba --emulator mumu

# 3. 离线生成 AI 配将提示词 / MaaMCP JSON / SVG 战力卡
.\\.venv\\Scripts\\python.exe tools\\box_advisor.py account_box.json --format ai-prompt --goal "1943挑战征服速通"
.\\.venv\\Scripts\\python.exe tools\\box_advisor.py account_box.json --format svg`,
    en: `# 1. Install dependencies and run self-checks
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.\\.venv\\Scripts\\python.exe -m pytest -v

# 2. Run a single Pipeline from CLI (with multi-emulator filter)
.\\.venv\\Scripts\\python.exe tools\\run_cli.py --list-devices
.\\.venv\\Scripts\\python.exe tools\\run_cli.py --task WC4_Conquest1943Cuba --emulator mumu

# 3. Offline AI advisor prompt / MaaMCP compact JSON / SVG card
.\\.venv\\Scripts\\python.exe tools\\box_advisor.py account_box.json --format ai-prompt --goal "1943 Challenge Conquest speedrun"
.\\.venv\\Scripts\\python.exe tools\\box_advisor.py account_box.json --format svg`
  };

  let currentLang = "zh";
  let currentPreset = "cuba_overnight";
  let currentBoxFormat = "card";

  function detectInitialLang() {
    try {
      const saved = localStorage.getItem("maawc4_lang");
      if (saved === "zh" || saved === "en") return saved;
    } catch (_) {}
    const browserLang = (navigator.language || "").toLowerCase();
    return browserLang.startsWith("zh") ? "zh" : "en";
  }

  function applyLanguage(lang) {
    currentLang = lang === "en" ? "en" : "zh";
    const dict = I18N[currentLang];
    document.documentElement.lang = currentLang === "zh" ? "zh-CN" : "en";
    document.title = dict.__title;

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (dict[key] !== undefined) {
        el.innerHTML = dict[key];
      }
    });

    document.querySelectorAll("[data-lang-chip]").forEach((chip) => {
      chip.classList.toggle("active", chip.getAttribute("data-lang-chip") === currentLang);
    });

    renderPreset(currentPreset);
    renderBoxPreview(currentBoxFormat);
    const cliCodeEl = document.getElementById("dev-cli-code");
    if (cliCodeEl) cliCodeEl.textContent = CLI_SNIPPETS[currentLang];

    try {
      localStorage.setItem("maawc4_lang", currentLang);
    } catch (_) {}
  }

  function renderPreset(presetKey) {
    currentPreset = presetKey;
    const data = PRESETS[presetKey][currentLang];
    const descEl = document.getElementById("deck-preset-desc");
    const listEl = document.getElementById("deck-task-list");
    const titleEl = document.getElementById("deck-output-title");
    const logEl = document.getElementById("deck-log");

    descEl.textContent = data.desc;
    titleEl.textContent = data.outputTitle;
    listEl.innerHTML = data.tasks
      .map(
        (t) =>
          `<li><span class="task-name"><span class="task-check">[✓]</span>${t.name}</span><span class="task-opt">${t.opt}</span></li>`
      )
      .join("");
    logEl.innerHTML = data.log.join("\n");

    document.querySelectorAll(".preset-btn").forEach((btn) => {
      const isActive = btn.getAttribute("data-preset") === presetKey;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", String(isActive));
    });
  }

  function renderBoxPreview(formatKey) {
    currentBoxFormat = formatKey;
    const sample = BOX_SAMPLES[formatKey];
    document.getElementById("box-preview-filename").textContent = sample.filename;
    document.getElementById("box-preview-cmd").textContent = sample.cmd;
    document.getElementById("box-preview-content").textContent = sample[currentLang];

    document.querySelectorAll(".format-tab").forEach((btn) => {
      const isActive = btn.getAttribute("data-format") === formatKey;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", String(isActive));
    });
  }

  function initTabs() {
    document.querySelectorAll(".preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => renderPreset(btn.getAttribute("data-preset")));
    });

    document.querySelectorAll(".format-tab").forEach((btn) => {
      btn.addEventListener("click", () => renderBoxPreview(btn.getAttribute("data-format")));
    });

    document.querySelectorAll(".platform-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.getAttribute("data-platform");
        document.querySelectorAll(".platform-tab").forEach((b) => {
          const active = b === btn;
          b.classList.toggle("active", active);
          b.setAttribute("aria-selected", String(active));
        });
        document.querySelectorAll(".platform-panel").forEach((panel) => {
          panel.classList.toggle("active", panel.getAttribute("data-panel") === target);
        });
      });
    });
  }

  function initControls() {
    const langBtn = document.getElementById("lang-toggle");
    langBtn.addEventListener("click", () => {
      applyLanguage(currentLang === "zh" ? "en" : "zh");
    });

    const menuBtn = document.getElementById("menu-toggle");
    const navLinks = document.getElementById("nav-links");
    menuBtn.addEventListener("click", () => {
      const open = navLinks.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", String(open));
    });
    navLinks.querySelectorAll("a").forEach((a) => {
      a.addEventListener("click", () => {
        navLinks.classList.remove("open");
        menuBtn.setAttribute("aria-expanded", "false");
      });
    });

    const copyBtn = document.getElementById("copy-cli-btn");
    const cliCode = document.getElementById("dev-cli-code");
    copyBtn.addEventListener("click", async () => {
      const text = cliCode.textContent || "";
      try {
        await navigator.clipboard.writeText(text);
        copyBtn.textContent = I18N[currentLang]["qs.dev.copied"];
        setTimeout(() => {
          copyBtn.textContent = I18N[currentLang]["qs.dev.copy"];
        }, 1800);
      } catch (_) {
        const range = document.createRange();
        range.selectNodeContents(cliCode);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
      }
    });
  }

  function initReveal() {
    const items = document.querySelectorAll(".reveal");
    if (!("IntersectionObserver" in window)) {
      items.forEach((el) => el.classList.add("visible"));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("visible");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12 }
    );
    items.forEach((el) => io.observe(el));
  }

  initTabs();
  initControls();
  initReveal();
  applyLanguage(detectInitialLang());
})();
