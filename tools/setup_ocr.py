"""Download, verify, or remove official MaaCommonAssets PP-OCRv4 models for MaaWC4.

Usage:
    python tools/setup_ocr.py                # Install zh_cn PP-OCRv4 into assets/resource/base/model/ocr
    python tools/setup_ocr.py --locale en_us # Install en_us PP-OCRv4
    python tools/setup_ocr.py --status       # Check whether OCR models are installed and complete
    python tools/setup_ocr.py --clean        # Remove model/ocr directory cleanly (avoids empty-dir errors)
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OCR_DIR = PROJECT_ROOT / "assets" / "resource" / "base" / "model" / "ocr"
REQUIRED_FILES = ("det.onnx", "rec.onnx", "keys.txt")
SUPPORTED_LOCALES = ("zh_cn", "en_us")
DEFAULT_RAW_BASE = "https://raw.githubusercontent.com/MaaXYZ/MaaCommonAssets/main/OCR/ppocr_v4"


def ocr_model_urls(locale: str, *, base_url: str = DEFAULT_RAW_BASE) -> dict[str, str]:
    if locale not in SUPPORTED_LOCALES:
        raise ValueError(f"Unsupported OCR locale {locale!r}; expected one of {SUPPORTED_LOCALES}")
    base = base_url.rstrip("/")
    return {name: f"{base}/{locale}/{name}" for name in REQUIRED_FILES}


def inspect_ocr_dir(ocr_dir: Path) -> dict[str, object]:
    """Return completeness status for a MaaFramework `model/ocr` directory."""
    if not ocr_dir.exists():
        return {"installed": False, "partial": False, "missing": list(REQUIRED_FILES), "sizes": {}}
    sizes: dict[str, int] = {}
    missing: list[str] = []
    for name in REQUIRED_FILES:
        fp = ocr_dir / name
        if fp.is_file() and fp.stat().st_size > 0:
            sizes[name] = fp.stat().st_size
        else:
            missing.append(name)
    return {
        "installed": len(missing) == 0,
        "partial": 0 < len(missing) < len(REQUIRED_FILES) or (ocr_dir.exists() and len(missing) == len(REQUIRED_FILES)),
        "missing": missing,
        "sizes": sizes,
    }


def clean_ocr_dir(ocr_dir: Path) -> bool:
    """Remove `model/ocr` completely so MaaFramework never errors on an empty/partial folder."""
    if not ocr_dir.exists():
        return False
    shutil.rmtree(ocr_dir)
    # Remove parent `model/` if now empty.
    parent = ocr_dir.parent
    if parent.name == "model" and parent.is_dir() and not any(parent.iterdir()):
        parent.rmdir()
    return True


def install_ocr_models(
    *,
    locale: str = "zh_cn",
    ocr_dir: Path = DEFAULT_OCR_DIR,
    base_url: str = DEFAULT_RAW_BASE,
    timeout: int = 60,
) -> dict[str, str]:
    """Atomically download all 3 PP-OCRv4 files into `ocr_dir` and return their SHA-256 digests."""
    urls = ocr_model_urls(locale, base_url=base_url)
    digests: dict[str, str] = {}

    with tempfile.TemporaryDirectory(prefix="maawc4_ocr_") as tmp:
        stage_dir = Path(tmp)
        for filename, url in urls.items():
            dst = stage_dir / filename
            print(f"[setup-ocr] Downloading {url} ...")
            req = urllib.request.Request(url, headers={"User-Agent": "MaaWC4-setup-ocr"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            if not data:
                raise RuntimeError(f"Downloaded empty OCR file from {url}")
            dst.write_bytes(data)
            digests[filename] = hashlib.sha256(data).hexdigest()

        # All 3 files succeeded: atomically commit into target directory.
        ocr_dir.mkdir(parents=True, exist_ok=True)
        for filename in REQUIRED_FILES:
            shutil.copy2(stage_dir / filename, ocr_dir / filename)

    return digests


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="安装/检查/清理 MaaWC4 PP-OCRv4 模型")
    parser.add_argument(
        "--locale",
        choices=SUPPORTED_LOCALES,
        default="zh_cn",
        help="OCR 模型语言包（默认 zh_cn，中英/数字混排推荐）",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_OCR_DIR,
        help="目标 model/ocr 目录路径",
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_RAW_BASE,
        help="自定义模型下载前缀（可传入 GitHub 代理镜像）",
    )
    parser.add_argument("--status", action="store_true", help="仅检查当前 OCR 模型安装状态")
    parser.add_argument("--clean", action="store_true", help="彻底移除 model/ocr 目录")
    args = parser.parse_args(argv)

    if args.clean:
        removed = clean_ocr_dir(args.dest)
        print(f"[setup-ocr] {'已清理' if removed else '无需清理（目录不存在）'}: {args.dest}")
        return 0

    if args.status:
        st = inspect_ocr_dir(args.dest)
        if st["installed"]:
            print(f"[setup-ocr] 已就绪: {args.dest} ({st['sizes']})")
            return 0
        if st["partial"]:
            print(f"[setup-ocr] 警告：目录存在但不完整，缺少 {st['missing']}（请运行 --clean 或重新安装）", file=sys.stderr)
            return 2
        print(f"[setup-ocr] 未安装 OCR 模型（可选功能）: {args.dest}")
        return 1

    digests = install_ocr_models(locale=args.locale, ocr_dir=args.dest, base_url=args.base_url)
    print(f"[setup-ocr] 安装完成 ({args.locale}) -> {args.dest}")
    for name, sha in digests.items():
        print(f"  {name}: sha256={sha[:16]}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
