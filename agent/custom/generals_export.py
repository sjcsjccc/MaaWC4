"""Custom action to export owned WC4 generals detected by WC4_ScanOwnedGenerals to JSON."""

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

ROSTER_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "generals" / "roster.json",
    Path.cwd() / "resource" / "base" / "image" / "generals" / "roster.json",
]


_ROSTER_CACHE: dict[Path, tuple[int, int, list[dict[str, Any]]]] = {}


def load_roster() -> list[dict[str, Any]]:
    for path in ROSTER_CANDIDATES:
        if path.exists():
            try:
                resolved = path.resolve()
                st = resolved.stat()
                cached = _ROSTER_CACHE.get(resolved)
                if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
                    return cached[2]
            except OSError:
                resolved = path
                st = None
            data = json.loads(path.read_text(encoding="utf-8"))
            if st is not None:
                _ROSTER_CACHE[resolved] = (st.st_mtime_ns, st.st_size, data)
            return data
    return []


def build_owned_generals_payload(
    owned_ids: set[str],
    roster: list[dict[str, Any]],
) -> dict[str, Any]:
    by_tier: dict[str, list[str]] = {"gold": [], "silver": [], "bronze": []}
    by_role: dict[str, list[str]] = {
        "tank": [],
        "artillery": [],
        "infantry": [],
        "navy": [],
        "air": [],
    }
    generals: list[dict[str, Any]] = []

    for entry in roster:
        gid = entry.get("id", "")
        if gid not in owned_ids:
            continue
        tier = entry.get("tier", "unknown")
        role = entry.get("default_role", "unknown")
        name = entry.get("name", gid)
        by_tier.setdefault(tier, []).append(name)
        by_role.setdefault(role, []).append(name)
        generals.append(
            {
                "id": gid,
                "name": name,
                "tier": tier,
                "default_role": role,
                "template": entry.get("template", f"generals/{gid}.png"),
            }
        )

    return {
        "scanned_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "total_catalog": len(roster),
        "owned_count": len(generals),
        "by_tier": by_tier,
        "by_role": by_role,
        "generals": generals,
    }


class ExportOwnedGeneralsAction(CustomAction):
    """Collect all WC4_ScanGen_<id> hits from the active task and export owned_generals.json."""

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        roster = load_roster()
        owned_ids: set[str] = set()
        for entry in roster:
            gid = entry.get("id", "")
            if gid and context.get_hit_count(f"WC4_ScanGen_{gid}") > 0:
                owned_ids.add(gid)

        if not owned_ids and context.get_hit_count("WC4_ScanGenFinish") <= 0:
            print(
                "[WC4_ExportOwnedGenerals] 未检测到已完成的将领扫描结果，保留原有 owned_generals.json",
                file=sys.stderr,
            )
            return CustomAction.RunResult(success=False)

        payload = build_owned_generals_payload(owned_ids, roster)
        raw_json = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

        params = parse_json_param(getattr(argv, "custom_action_param", None))
        targets = resolve_output_targets("owned_generals.json", params, project_root=PROJECT_ROOT)

        for out_path in targets:
            atomic_write_text(out_path, raw_json)

        return CustomAction.RunResult(success=True)
