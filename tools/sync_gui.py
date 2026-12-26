"""Sync MaaWC4 resources and Python agent into gui/ (MFAAvalonia bundle)."""

from __future__ import annotations

import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GUI_DIR = PROJECT_ROOT / "gui"


def sync_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"),
    )


def main() -> int:
    if not (GUI_DIR / "MFAAvalonia.exe").exists():
        raise FileNotFoundError(f"未找到 MFAAvalonia.exe，请先解压到: {GUI_DIR}")

    sync_tree(PROJECT_ROOT / "assets" / "resource", GUI_DIR / "resource")
    sync_tree(PROJECT_ROOT / "agent", GUI_DIR / "agent")
    print(f"已同步 resource 与 agent 到: {GUI_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
