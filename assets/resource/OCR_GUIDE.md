# OCR 模型安装说明

当你的 Pipeline 节点需要使用 `"recognition": "OCR"`（如读取顶部金币/工业/科技/石油数值、回合数、任务文字）时，请在 `assets/resource/base/` 下创建目录 `model/ocr/` 并放入 PaddleOCR ONNX 模型文件：

```text
assets/resource/base/model/ocr/
├── det.onnx
├── rec.onnx
└── keys.txt
```

> **注意**：MaaFramework 在加载资源包时会检测 `model/ocr/` 目录；如果该目录存在但缺少上述 3 个模型文件，资源包加载会直接报错。因此未放置模型前请不要保留空的 `model/ocr/` 目录。

推荐直接从官方仓库下载适配模型：
- https://github.com/MaaXYZ/MaaCommonAssets/tree/main/OCR
  - 中英/数字混排推荐 `ppocr_v4/zh_cn`
  - 纯英文谷歌服推荐 `ppocr_v4/en_us`
