"""Local CLI runner for MaaWC4 (runs MaaFramework Pipeline + Custom modules directly)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from maa.resource import Resource
from maa.tasker import Tasker
from maa.toolkit import Toolkit

from agent.registry import register_to_resource
from tools.capture import normalize_to_720p, write_image_unicode
from tools.emulator import SUPPORTED_EMULATORS, connect_emulator, discover_targets


def load_wc4_resource(locale: str = "zh_cn") -> Resource:
    """Load base resource bundle (and optional locale overlay) with custom handlers."""
    resource = Resource()
    register_to_resource(resource)

    base_bundle = PROJECT_ROOT / "assets" / "resource" / "base"
    if not resource.post_bundle(base_bundle).wait().succeeded:
        raise RuntimeError(f"加载基础资源包失败: {base_bundle}")

    if locale == "en_us":
        en_bundle = PROJECT_ROOT / "assets" / "resource" / "en_us"
        if en_bundle.exists() and not resource.post_bundle(en_bundle).wait().succeeded:
            raise RuntimeError(f"加载英文覆盖资源包失败: {en_bundle}")

    return resource


def main() -> int:
    parser = argparse.ArgumentParser(description="MaaWC4 命令行任务执行与调试工具")
    parser.add_argument("--task", type=str, default="WC4_BattleProbe", help="要运行的 Pipeline 入口节点名")
    parser.add_argument("--locale", choices=["zh_cn", "en_us"], default="zh_cn", help="资源语言覆盖")
    parser.add_argument("--adb", type=str, default=None, help="手动指定 adb.exe / HD-Adb.exe 路径")
    parser.add_argument("--address", type=str, default=None, help="手动指定设备地址，如 127.0.0.1:16384 或 127.0.0.1:5555")
    parser.add_argument(
        "--emulator",
        choices=SUPPORTED_EMULATORS,
        default=None,
        help="按模拟器类型筛选（mumu / ldplayer / bluestacks / nox / memu）",
    )
    parser.add_argument("--index", type=int, default=0, help="多实例时的设备序号")
    parser.add_argument("--override", type=str, default=None, help="可选的 JSON 格式 pipeline_override")
    parser.add_argument("--save-after", type=str, default=None, help="任务结束后保存一张 720p 截屏")
    parser.add_argument("--list-devices", action="store_true", help="仅列出检测到的模拟器/ADB 设备")
    parser.add_argument("--list-nodes", action="store_true", help="仅加载资源并打印全部 Pipeline 节点")
    args = parser.parse_args()

    debug_dir = PROJECT_ROOT / "debug"
    debug_dir.mkdir(parents=True, exist_ok=True)
    Toolkit.init_option(debug_dir)

    if args.list_nodes:
        resource = load_wc4_resource(args.locale)
        nodes = sorted(resource.node_list)
        print(f"已加载 {len(nodes)} 个 Pipeline 节点:")
        for node in nodes:
            print(f"  - {node}")
        return 0

    if args.list_devices:
        targets = discover_targets(
            explicit_adb=args.adb, explicit_address=args.address, emulator=args.emulator
        )
        for idx, t in enumerate(targets):
            extras_tag = f" | extras={t.extras_summary}" if t.extras_summary else ""
            print(f"[{idx}] {t.name} ({t.emulator}) | addr={t.address}{extras_tag} | adb={t.adb_path}")
        return 0 if targets else 1

    resource = load_wc4_resource(args.locale)
    controller, target = connect_emulator(
        adb_path=args.adb, address=args.address, index=args.index, emulator=args.emulator
    )
    extras_note = f", extras={target.extras_summary}" if target.extras_summary else ""
    print(f"已连接设备: {target.name} [{target.emulator}] ({target.address}{extras_note})")

    tasker = Tasker()
    if not tasker.bind(resource, controller) or not tasker.inited:
        print("Tasker 初始化绑定失败。", file=sys.stderr)
        return 1

    override = json.loads(args.override) if args.override else {}
    print(f"开始执行任务: {args.task}")
    job = tasker.post_task(args.task, override).wait()
    detail = job.get()
    print(f"任务结束: succeeded={job.succeeded}, detail={detail}")

    if args.save_after:
        controller.post_screencap().wait()
        img = controller.cached_image
        if img is not None:
            import cv2

            out_path = (PROJECT_ROOT / args.save_after) if not Path(args.save_after).is_absolute() else Path(args.save_after)
            img_720 = normalize_to_720p(img)
            write_image_unicode(out_path, img_720)
            grid = img_720.copy()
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
            write_image_unicode(out_path.with_name(f"{out_path.stem}_grid{out_path.suffix}"), grid)
            print(f"结束后截屏已保存: {out_path}")

    return 0 if job.succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
