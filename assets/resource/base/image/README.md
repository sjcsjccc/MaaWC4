# 模板切图规范 (`assets/resource/base/image/`)

所有用于 `TemplateMatch` 的 PNG 模板图统一在 **1280×720（16:9 横屏）** 分辨率下采集（MaaFramework 会按 `display_short_side: 720` 自动缩放）。

## 目录规划
- `common/`：`btn_close.png`、`btn_confirm.png`、`btn_back.png`、`google_play_confirm.png`
- `startup/`：`title_start.png`
- `lobby/`：`btn_domination.png`、`btn_scenario.png`
- `domination/`：`tab_tasks.png`、`btn_claim.png`
- `invasion/`：`icon_invasion.png`、`btn_attack.png`
- `battle/`：`btn_auto_off.png`、`btn_next_turn.png`、`banner_victory.png`、`banner_defeat.png`

## 快速采集命令
运行蓝叠模拟器并进入对应界面后，使用项目自带工具一键截屏并裁剪：
```powershell
.\.venv\Scripts\python.exe tools\capture.py --out debug/screen.png
.\.venv\Scripts\python.exe tools\capture.py --crop debug/screen.png --roi 1080,610,160,80 --save battle/btn_next_turn.png
```
