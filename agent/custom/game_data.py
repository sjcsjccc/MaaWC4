"""Static World Conqueror 4 attribute reference loader for MaaWC4.

Loads cleaned data tables from `agent/data/` (derived from
`JVrylle/WC4-Community-Database`, MIT License) without altering any existing
recognition templates, pipelines, or exporter schemas.
"""

from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load_json(filename: str) -> dict[str, Any]:
    path = DATA_DIR / filename
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_generals_stats() -> dict[str, Any]:
    return _load_json("generals_stats.json").get("generals", {})


@lru_cache(maxsize=1)
def load_elite_forces_stats() -> dict[str, Any]:
    return _load_json("elite_forces_stats.json").get("units", {})


@lru_cache(maxsize=1)
def load_skills_stats() -> dict[str, Any]:
    return _load_json("skills_stats.json")


def get_general_stats(general_id: str, variant: str | None = None) -> dict[str, Any] | None:
    """Return metadata and requested tier variant (or base) for a general ID."""
    entry = load_generals_stats().get(general_id)
    if entry is None:
        return None
    if variant is None:
        record = entry["base"]
    else:
        record = entry.get("variants", {}).get(variant.lower())
        if record is None:
            return None
    return {
        "id": entry["id"],
        "name_en": entry["name_en"],
        "name_cn": entry["name_cn"],
        "default_role": entry["default_role"],
        "in_local_catalog": entry["in_local_catalog"],
        "special": entry["special"],
        "available_variants": entry["available_variants"],
        **record,
    }


def get_general_skill(title_en: str) -> dict[str, Any] | None:
    """Case-insensitive lookup in general_skills table."""
    skills = load_skills_stats().get("general_skills", {})
    return skills.get(title_en.strip().lower())


def get_elite_skill(title_en: str) -> dict[str, Any] | None:
    """Case-insensitive lookup in elite_skills table."""
    skills = load_skills_stats().get("elite_skills", {})
    return skills.get(title_en.strip().lower())


def get_elite_force_stats(unit_id: str, level: int | None = None) -> dict[str, Any] | None:
    """Return elite force metadata, and optionally the exact stats at `level` (1..max_level)."""
    entry = load_elite_forces_stats().get(unit_id)
    if entry is None:
        return None
    base = {
        "id": entry["id"],
        "name_en": entry["name_en"],
        "name_cn": entry["name_cn"],
        "category": entry["category"],
        "category_cn": entry["category_cn"],
        "in_local_catalog": entry["in_local_catalog"],
        "stats_available": entry["stats_available"],
        "special_unit": entry["special_unit"],
        "max_level": entry["max_level"],
    }
    if level is None:
        return {**base, "levels": entry.get("levels", {})}
    lv_data = entry.get("levels", {}).get(str(int(level)))
    if lv_data is None:
        return {**base, "level": int(level), "level_stats": None}
    return {**base, "level": int(level), "level_stats": lv_data}


def summarize_general(general_id: str, variant: str | None = None) -> dict[str, Any] | None:
    """Return a compact general summary with Chinese skill names joined when available."""
    info = get_general_stats(general_id, variant=variant)
    if info is None:
        return None
    enriched_skills: list[dict[str, Any]] = []
    for sk in info.get("skills", []):
        meta = get_general_skill(sk.get("title", ""))
        enriched_skills.append(
            {
                "title_en": sk.get("title", ""),
                "name_cn": meta.get("name_cn", "") if meta else "",
                "level": sk.get("level", 0),
                "description": sk.get("description", ""),
            }
        )
    return {
        **info,
        "skills": enriched_skills,
    }


def enrich_account_box(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of an `account_box.json` payload annotated with static stats.

    Leaves the caller's payload untouched and gracefully skips entries lacking remote stats
    (such as `t90m` or `as90`).
    """
    enriched = copy.deepcopy(payload)

    gen_list = enriched.get("generals", {}).get("list", [])
    for item in gen_list:
        gid = item.get("id", "")
        summary = summarize_general(gid)
        if summary is not None:
            item["stats"] = {
                "name_en": summary["name_en"],
                "rank": summary["rank"],
                "stars": summary["stars"],
                "available_variants": summary["available_variants"],
                "skills": summary["skills"],
            }

    elite_section = enriched.get("elite_forces", {})
    for list_key in ("units", "unlocked_units"):
        for unit in elite_section.get(list_key, []):
            uid = unit.get("id", "")
            lvl = unit.get("level", 0)
            lookup_lvl = lvl if isinstance(lvl, int) and lvl > 0 else None
            ef_info = get_elite_force_stats(uid, level=lookup_lvl)
            if ef_info is None:
                continue
            unit["stats_available"] = ef_info["stats_available"]
            if lookup_lvl is not None and ef_info.get("level_stats") is not None:
                unit["stats"] = ef_info["level_stats"]["stats"]
                unit["skills"] = ef_info["level_stats"]["skills"]
            elif ef_info["stats_available"] and "levels" in ef_info and "1" in ef_info["levels"]:
                unit["unlock_cost_pieces"] = ef_info["levels"]["1"]["cost_pieces"]

    return enriched
