"""Shared utilities for MaaWC4 custom recognizers, actions, and exporters.

Kept strictly stdlib-only at import time (OpenCV/NumPy are optional) so offline
CLI tools such as `tools/parse_android_log.py` can import modules under
`agent.custom` even in minimal Python environments.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable

try:
    import cv2
    import numpy as np
except ImportError:  # pragma: no cover - allow offline tools without opencv/numpy
    cv2 = None  # type: ignore[assignment]
    np = None  # type: ignore[assignment]

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def scan_task_id(argv: Any) -> int | None:
    """MaaFramework passes a new task_detail to each action in the same scan."""
    return getattr(getattr(argv, "task_detail", None), "task_id", None)


def parse_json_param(raw: Any) -> dict[str, Any]:
    """Safely parse MaaFramework `custom_action_param` / `custom_recognition_param`."""
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError):
        return {}


def find_existing_path(candidates: Iterable[Path], *, expect_dir: bool = False) -> Path | None:
    """Return the first candidate path that exists (as file or directory)."""
    for path in candidates:
        if expect_dir:
            if path.is_dir():
                return path
        elif path.is_file():
            return path
    return None


def resolve_output_targets(
    default_filename: str,
    params: dict[str, Any] | None = None,
    *,
    project_root: Path | None = None,
) -> list[Path]:
    """Resolve JSON/MD output target path(s), respecting optional `output_path` override."""
    custom_out = (params or {}).get("output_path")
    if custom_out:
        return [Path(custom_out)]

    root = project_root or PROJECT_ROOT
    primary = root / default_filename
    targets = [primary]
    cwd_target = Path.cwd() / default_filename
    try:
        if cwd_target.resolve() != primary.resolve():
            targets.append(cwd_target)
    except OSError:
        if cwd_target != primary:
            targets.append(cwd_target)
    return targets


def atomic_write_text(path: Path, content: str, encoding: str = "utf-8") -> None:
    """Atomically write UTF-8 text via a sibling temporary file + `os.replace`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="\n") as fh:
            fh.write(content)
        os.replace(str(tmp_path), str(path))
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def atomic_write_pair(
    first_path: Path,
    first_content: str,
    second_path: Path,
    second_content: str,
    encoding: str = "utf-8",
) -> None:
    """Stage two sibling temp files and roll back the first target if the second replace fails."""
    first_path.parent.mkdir(parents=True, exist_ok=True)
    second_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_paths: list[Path] = []
    bak_path = first_path.parent / f".{first_path.name}.{os.getpid()}.bak"
    had_first = False
    replaced_first = False
    try:
        for target, content in ((first_path, first_content), (second_path, second_content)):
            fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
            tmp_path = Path(tmp_name)
            tmp_paths.append(tmp_path)
            with os.fdopen(fd, "w", encoding=encoding, newline="\n") as fh:
                fh.write(content)
        if first_path.is_file():
            os.replace(str(first_path), str(bak_path))
            had_first = True
        os.replace(str(tmp_paths[0]), str(first_path))
        replaced_first = True
        os.replace(str(tmp_paths[1]), str(second_path))
        if had_first:
            try:
                bak_path.unlink(missing_ok=True)
            except OSError:
                pass
    except Exception:
        for tmp_path in tmp_paths:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
        if had_first and bak_path.exists():
            try:
                os.replace(str(bak_path), str(first_path))
            except OSError as rb_exc:
                print(
                    f"[atomic_write_pair] WARNING: partial write rollback failed for {first_path}: {rb_exc}",
                    file=sys.stderr,
                )
        elif replaced_first:
            try:
                first_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def find_maafw_log(project_root: Path | None = None) -> Path | None:
    """Locate the most recently modified `maafw.log` across standard PC/CLI/GUI locations."""
    root = project_root or PROJECT_ROOT
    candidates = [
        root / "debug" / "maafw.log",
        root / "debug" / "debug" / "maafw.log",
        root / "gui" / "debug" / "maafw.log",
        Path.cwd() / "debug" / "maafw.log",
        Path.cwd() / "debug" / "debug" / "maafw.log",
        Path.cwd().parent / "debug" / "maafw.log",
    ]
    existing: list[Path] = []
    seen: set[Path] = set()
    for p in candidates:
        if p.is_file():
            try:
                rp = p.resolve()
            except OSError:
                rp = p
            if rp not in seen:
                seen.add(rp)
                existing.append(p)
    if not existing:
        return None
    existing.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return existing[0]


def imread_unicode(path: Path, flags: int | None = None) -> Any:
    """Read an image via `np.fromfile` + `cv2.imdecode` (safe for non-ASCII Windows paths)."""
    if cv2 is None or np is None or not path.exists():
        return None
    buf = np.fromfile(str(path), dtype=np.uint8)
    if buf.size == 0:
        return None
    decode_flags = cv2.IMREAD_COLOR if flags is None else flags
    return cv2.imdecode(buf, decode_flags)
