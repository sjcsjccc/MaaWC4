"""Screenshot capture and 720p template cropping tool for MaaWC4."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from maa.toolkit import Toolkit

from tools.emulator import SUPPORTED_EMULATORS, connect_emulator, discover_targets


def read_image_unicode(path: Path) -> np.ndarray | None:
    """Read image safely even when Windows path contains non-ASCII characters."""
    if not path.exists():
        return None
    buf = np.fromfile(str(path), dtype=np.uint8)
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def write_image_unicode(path: Path, image: np.ndarray) -> None:
    """Write image safely even when Windows path contains non-ASCII characters."""
    path.parent.mkdir(parents=True, exist_ok=True)
    ext = path.suffix or ".png"
    ok, encoded = cv2.imencode(ext, image)
    if not ok:
        raise RuntimeError(f"图像编码失败: {path}")
    path.write_bytes(encoded.tobytes())


def normalize_to_720p(image):
    """Scale screenshot proportionally so short side == 720 (MaaFramework standard)."""
    h, w = image.shape[:2]
    short_side = min(h, w)
    if short_side == 720:
        return image
    scale = 720.0 / short_side
    new_w = int(round(w * scale))
    new_h = int(round(h * scale))
    return cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)


def crop_template(source_path: Path, roi_str: str, save_rel: str) -> Path:
    """Crop an ROI (x,y,w,h) from a 720p screenshot and save under assets/resource/base/image/."""
    parts = [int(p.strip()) for p in roi_str.split(",")]
    if len(parts) != 4:
        raise ValueError("ROI 格式应为 x,y,w,h，例如 1080,610,160,80")
    x, y, w, h = parts

    img = read_image_unicode(source_path)
    if img is None:
        raise FileNotFoundError(f"无法读取截图文件: {source_path}")

    img_h, img_w = img.shape[:2]
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > img_w or y + h > img_h:
        raise ValueError(f"ROI {(x, y, w, h)} 超出图像范围 ({img_w}x{img_h})")

    crop = img[y : y + h, x : x + w]
    out_path = PROJECT_ROOT / "assets" / "resource" / "base" / "image" / save_rel
    write_image_unicode(out_path, crop)
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="MaaWC4 多模拟器截屏与模板切图工具")
    parser.add_argument("--list", action="store_true", help="仅列出检测到的模拟器/ADB 设备")
    parser.add_argument("--adb", type=str, default=None, help="手动指定 adb.exe / HD-Adb.exe 路径")
    parser.add_argument("--address", type=str, default=None, help="手动指定设备地址，如 127.0.0.1:16384 或 127.0.0.1:5555")
    parser.add_argument(
        "--emulator",
        choices=SUPPORTED_EMULATORS,
        default=None,
        help="按模拟器类型筛选（mumu / ldplayer / bluestacks / nox / memu）",
    )
    parser.add_argument("--index", type=int, default=0, help="多实例时的设备序号")
    parser.add_argument("--out", type=str, default="debug/captures/screen_720p.png", help="截屏保存路径")
    parser.add_argument("--raw", action="store_true", help="保存原始分辨率而不缩放到 720p")
    parser.add_argument("--grid", action="store_true", help="同时保存带坐标网格的 *_grid.png 辅助切图")
    parser.add_argument("--crop", type=str, default=None, help="离线裁剪已有截图路径")
    parser.add_argument("--roi", type=str, default=None, help="裁剪区域 x,y,w,h")
    parser.add_argument("--save", type=str, default=None, help="模板相对路径，如 battle/btn_next_turn.png")
    args = parser.parse_args()

    if args.crop:
        if not args.roi or not args.save:
            parser.error("使用 --crop 时必须同时提供 --roi 和 --save")
        out_path = crop_template(Path(args.crop), args.roi, args.save)
        print(f"模板已保存: {out_path}")
        return 0

    Toolkit.init_option(PROJECT_ROOT / "debug")

    if args.list:
        targets = discover_targets(
            explicit_adb=args.adb, explicit_address=args.address, emulator=args.emulator
        )
        if not targets:
            print("未检测到可用的模拟器/ADB 设备。")
            return 1
        for idx, t in enumerate(targets):
            extras_tag = f" | extras={t.extras_summary}" if t.extras_summary else ""
            print(f"[{idx}] {t.name} ({t.emulator}) | addr={t.address}{extras_tag} | adb={t.adb_path}")
        return 0

    controller, target = connect_emulator(
        adb_path=args.adb, address=args.address, index=args.index, emulator=args.emulator
    )

    controller.post_screencap().wait()
    image = controller.cached_image
    if image is None:
        print("截屏失败：cached_image 为空。", file=sys.stderr)
        return 1

    print(f"已连接: {target.name} ({target.address}), 原始分辨率={controller.resolution}")
    save_img = image if args.raw else normalize_to_720p(image)
    out_file = (PROJECT_ROOT / args.out) if not Path(args.out).is_absolute() else Path(args.out)
    write_image_unicode(out_file, save_img)
    print(f"截屏已保存: {out_file} ({save_img.shape[1]}x{save_img.shape[0]})")

    if args.grid:
        grid = save_img.copy()
        gh, gw = grid.shape[:2]
        for x in range(0, gw, 40):
            color = (0, 255, 255) if x % 200 == 0 else (90, 90, 90)
            cv2.line(grid, (x, 0), (x, gh), color, 1)
            if x % 80 == 0:
                cv2.putText(grid, str(x), (x + 2, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        for y in range(0, gh, 40):
            color = (0, 255, 255) if y % 200 == 0 else (90, 90, 90)
            cv2.line(grid, (0, y), (gw, y), color, 1)
            if y % 80 == 0:
                cv2.putText(grid, str(y), (4, y + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        grid_file = out_file.with_name(f"{out_file.stem}_grid{out_file.suffix}")
        write_image_unicode(grid_file, grid)
        print(f"网格辅助图已保存: {grid_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
