"""Custom action to export WC4 Elite Forces unlock status & levels to JSON."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from maa.context import Context
    from maa.custom_action import CustomAction
except ImportError:  # pragma: no cover - allow offline tools without maafw
    Context = Any  # type: ignore[misc,assignment]
    CustomAction = object  # type: ignore[misc,assignment]

from agent.custom._common import (
    PROJECT_ROOT,
    atomic_write_text,
    parse_json_param,
    resolve_output_targets,
)

CATALOG_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "elite" / "catalog.json",
    Path.cwd() / "resource" / "base" / "image" / "elite" / "catalog.json",
]


_CATALOG_CACHE: dict[Path, tuple[int, int, list[dict[str, Any]]]] = {}


def load_elite_catalog() -> list[dict[str, Any]]:
    for path in CATALOG_CANDIDATES:
        if path.exists():
            try:
                resolved = path.resolve()
                st = resolved.stat()
                cached = _CATALOG_CACHE.get(resolved)
                if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
                    return cached[2]
            except OSError:
                resolved = path
                st = None
            data = json.loads(path.read_text(encoding="utf-8"))
            if st is not None:
                _CATALOG_CACHE[resolved] = (st.st_mtime_ns, st.st_size, data)
            return data
    return []


def build_elite_forces_payload(
    unlocked_levels: dict[str, int],
    catalog: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build structured Elite Forces status payload.

    `unlocked_levels` maps unit `id` -> detected level (`1..12`, or `-1` if unlocked
    with unrecognized level). Units absent from `unlocked_levels` are marked locked (`level: 0`).
    """
    by_category: dict[str, list[dict[str, Any]]] = {
        "infantry": [],
        "armor": [],
        "artillery": [],
        "navy": [],
        "air": [],
    }
    unlocked_units: list[dict[str, Any]] = []
    units: list[dict[str, Any]] = []

    for entry in catalog:
        uid = entry.get("id", "")
        name = entry.get("name", uid)
        cat = entry.get("category", "unknown")
        cat_cn = entry.get("category_cn", cat)
        is_unlocked = uid in unlocked_levels
        level = unlocked_levels[uid] if is_unlocked else 0

        item = {
            "id": uid,
            "name": name,
            "category": cat,
            "category_cn": cat_cn,
            "unlocked": is_unlocked,
            "level": level,
        }
        units.append(item)
        if is_unlocked:
            unlocked_item = {
                "id": uid,
                "name": name,
                "category": cat,
                "category_cn": cat_cn,
                "level": level,
            }
            unlocked_units.append(unlocked_item)
            by_category.setdefault(cat, []).append(
                {"id": uid, "name": name, "level": level}
            )

    return {
        "scanned_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "total_catalog": len(catalog),
        "unlocked_count": len(unlocked_units),
        "locked_count": len(catalog) - len(unlocked_units),
        "by_category": by_category,
        "unlocked_units": unlocked_units,
        "units": units,
    }


class ExportEliteForcesAction(CustomAction):
    """Collect all WC4_ScanElite_<id> + _Lv<N> hits from active task and export elite_forces.json."""

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        catalog = load_elite_catalog()
        unlocked_levels: dict[str, int] = {}

        for entry in catalog:
            uid = entry.get("id", "")
            if not uid:
                continue
            if context.get_hit_count(f"WC4_ScanElite_{uid}") <= 0:
                continue
            detected_lvl = -1
            for lvl in range(12, 0, -1):
                if context.get_hit_count(f"WC4_ScanElite_{uid}_Lv{lvl}") > 0:
                    detected_lvl = lvl
                    break
            unlocked_levels[uid] = detected_lvl

        if not unlocked_levels and context.get_hit_count("WC4_ScanEliteFinish") <= 0:
            print(
                "[WC4_ExportEliteForces] 未检测到已完成的精英部队扫描结果，保留原有 elite_forces.json",
                file=sys.stderr,
            )
            return CustomAction.RunResult(success=False)

        payload = build_elite_forces_payload(unlocked_levels, catalog)
        raw_json = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

        params = parse_json_param(getattr(argv, "custom_action_param", None))
        targets = resolve_output_targets("elite_forces.json", params, project_root=PROJECT_ROOT)

        for out_path in targets:
            atomic_write_text(out_path, raw_json)

        return CustomAction.RunResult(success=True)
