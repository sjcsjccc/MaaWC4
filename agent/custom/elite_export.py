"""Custom action to export WC4 Elite Forces unlock status & levels to JSON."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from maa.context import Context
    from maa.custom_action import CustomAction
except ImportError:  # pragma: no cover - allow offline tools without maafw
    Context = Any  # type: ignore[misc,assignment]
    CustomAction = object  # type: ignore[misc,assignment]

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CATALOG_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "elite" / "catalog.json",
    Path.cwd() / "resource" / "base" / "image" / "elite" / "catalog.json",
]


def load_elite_catalog() -> list[dict[str, Any]]:
    for path in CATALOG_CANDIDATES:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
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

        payload = build_elite_forces_payload(unlocked_levels, catalog)
        raw_json = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

        params: dict[str, Any] = {}
        if getattr(argv, "custom_action_param", None):
            try:
                parsed = json.loads(argv.custom_action_param)
                if isinstance(parsed, dict):
                    params = parsed
            except (TypeError, ValueError):
                pass

        targets: list[Path] = []
        custom_out = params.get("output_path")
        if custom_out:
            targets.append(Path(custom_out))
        else:
            targets.append(PROJECT_ROOT / "elite_forces.json")
            cwd_target = Path.cwd() / "elite_forces.json"
            if cwd_target.resolve() != (PROJECT_ROOT / "elite_forces.json").resolve():
                targets.append(cwd_target)

        for out_path in targets:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(raw_json, encoding="utf-8")

        return CustomAction.RunResult(success=True)
