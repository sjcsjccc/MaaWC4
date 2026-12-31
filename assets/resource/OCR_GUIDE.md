# OCR 模型安装说明

当你的 Pipeline 节点需要使用 `"recognition": "OCR"`（如 `WC4_ProbeBattleTurnOcr` 读取战场回合数、顶部金币/工业/科技/石油数值或任务文字）时，可使用内置脚本一键下载官方 **MaaCommonAssets PP-OCRv4** 模型：

```powershell
# 一键安装中英/数字混排推荐模型 (ppocr_v4/zh_cn)
.\.venv\Scripts\python.exe tools\setup_ocr.py

# 仅安装纯英文模型 (ppocr_v4/en_us)
.\.venv\Scripts\python.exe tools\setup_ocr.py --locale en_us

# 检查当前模型完整性 / 彻底清理
.\.venv\Scripts\python.exe tools\setup_ocr.py --status
.\.venv\Scripts\python.exe tools\setup_ocr.py --clean
```

安装完成后目录结构为（已在 `.gitignore` 中排除，不会污染 Git 仓库）：

```text
assets/resource/base/model/ocr/
├── det.onnx
├── rec.onnx
└── keys.txt
```

> **注意**：MaaFramework 在加载资源包时会检测 `model/ocr/` 目录；如果该目录存在但缺少上述 3 个模型文件，资源包加载会直接报错。`setup_ocr.py` 采用临时目录原子写入，下载中断不会留下残缺目录；如需移除请使用 `--clean`。
