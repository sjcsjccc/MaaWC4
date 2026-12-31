"""Sync MaaWC4 resources, interface.json, and Python agent into gui/ (MFAAvalonia bundle)."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GUI_DIR = PROJECT_ROOT / "gui"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.package_release import DEFAULT_VERSION, build_pc_interface  # noqa: E402


def sync_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="同步资源到 gui/ 目录")
    parser.add_argument(
        "--with-agent",
        action="store_true",
        help="复制带 Python agent 配置的 assets/interface.json（默认生成免 Python 独立版 interface.json）",
    )
    args = parser.parse_args()

    if not (GUI_DIR / "MFAAvalonia.exe").exists():
        raise FileNotFoundError(f"未找到 MFAAvalonia.exe，请先解压到: {GUI_DIR}")

    sync_tree(PROJECT_ROOT / "assets" / "resource", GUI_DIR / "resource")
    sync_tree(PROJECT_ROOT / "agent", GUI_DIR / "agent")
    iface_dst = GUI_DIR / "interface.json"
    if args.with_agent:
        shutil.copy2(PROJECT_ROOT / "assets" / "interface.json", iface_dst)
        mode_desc = "带 Python agent 版"
    else:
        src_ver = json.loads(
            (PROJECT_ROOT / "assets" / "interface.json").read_text(encoding="utf-8")
        ).get("version", DEFAULT_VERSION)
        has_native_agent = (GUI_DIR / "wc4export.exe").is_file()
        iface_dst.write_text(
            json.dumps(
                build_pc_interface(src_ver, include_native_agent=has_native_agent),
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        mode_desc = "独立原生 Agent 版" if has_native_agent else "独立免 Python 版"
    print(f"已同步 resource、agent 与 interface.json（{mode_desc}）到: {GUI_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
