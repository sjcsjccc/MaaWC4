"""Custom action to export owned WC4 generals detected by WC4_ScanOwnedGenerals to JSON."""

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
ROSTER_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "generals" / "roster.json",
    Path.cwd() / "resource" / "base" / "image" / "generals" / "roster.json",
]


def load_roster() -> list[dict[str, Any]]:
    for path in ROSTER_CANDIDATES:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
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

        payload = build_owned_generals_payload(owned_ids, roster)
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
            targets.append(PROJECT_ROOT / "owned_generals.json")
            cwd_target = Path.cwd() / "owned_generals.json"
            if cwd_target.resolve() != (PROJECT_ROOT / "owned_generals.json").resolve():
                targets.append(cwd_target)

        for out_path in targets:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(raw_json, encoding="utf-8")

        return CustomAction.RunResult(success=True)
