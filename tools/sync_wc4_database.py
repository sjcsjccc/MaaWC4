"""Sync and clean World Conqueror 4 stat tables from JVrylle/WC4-Community-Database.

Reads the three community-extracted JSON files:
  - wc4_generals.json
  - wc4_eliteforce.json
  - wc4_skills.json

Deduplicates known spelling variants, aligns canonical IDs with MaaWC4's local
recognition catalogs (`assets/resource/base/image/generals/roster.json` and
`assets/resource/base/image/elite/catalog.json`), and writes cleaned static
reference tables under `agent/data/`:
  - generals_stats.json
  - elite_forces_stats.json
  - skills_stats.json

This tool does NOT touch any image templates, recognition pipelines, or
`roster.json` / `catalog.json`.
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOCAL_ROSTER_PATH = PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "generals" / "roster.json"
LOCAL_ELITE_PATH = PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "elite" / "catalog.json"
DEFAULT_OUT_DIR = PROJECT_ROOT / "agent" / "data"

RAW_BASE_URL = "https://raw.githubusercontent.com/JVrylle/WC4-Community-Database/main/Extracted"
SOURCE_FILES = ("wc4_generals.json", "wc4_eliteforce.json", "wc4_skills.json")

# Known spelling duplicates in JVrylle's wc4_generals.json (identical stats & skills).
GENERAL_TYPO_DROP = {"Bitrich", "Henrici", "Pahlevi"}

# Non-recruitable / special scenario general entries in remote data.
GENERAL_SPECIAL_IDS = {"emperor"}

# Mapping from remote base name -> local roster.json `id`.
GENERAL_ALIAS_TO_LOCAL: dict[str, str] = {
    "Alan Brooke": "brooke",
    "Alberto Bayo": "alberto",
    "Hermann Balck": "balck",
    "Hermann Hoth": "hoth",
    "Lhagvasuren": "lkhagvasuren",
    "Peng.D.H": "peng_dehuai",
    "Qasim": "kassem",
    "Sun.L.R": "sun_liren",
    "Zhang.Z.Z": "zhang_zizhong",
    "Zhu D": "zhu_de",
}

# Mapping from remote elite unit `name` -> local catalog.json `id`.
ELITE_NAME_TO_LOCAL: dict[str, str] = {
    "8.8 cm Flak 36": "flak_88",
    "A41 Centurion": "centurion",
    "Admiral Kuznetsov": "kuznetsov",
    "AH-64 Apache": "ah64_apache",
    "Akagi": "akagi",
    "Alpini": "alpini",
    "Arleigh Burke-class": "arleigh_burke",
    "AuF1": "auf1",
    "B-4 Howitzer": "b4_howitzer",
    "B-52 Stratofortress": "b52_stratofortress",
    "Bismarck": "bismarck",
    "BM-21": "bm21",
    "Brandenburgers": "brandenburgers",
    "C-47 Skytrain": "c47_skytrain",
    "Combat Medic": "combat_medic",
    "Delta Force": "delta_force",
    "Engineering Unit": "combat_engineer",
    "Enterprise": "enterprise",
    "Harrier": "harrier",
    "Hawkeye Force": "hawkeye_force",
    "Heavy Gustav": "schwerer_gustav",
    "Hive Tactical Vehicle": "hive_apc",
    "HMS Prince of Wales": "hms_prince_of_wales",
    "IS-3 Heavy Tank": "is3",
    "King Tiger": "king_tiger",
    "Leopard 2": "leopard2",
    "M142 HIMARS": "himars",
    "M1A1 Abrams": "m1a1_abrams",
    "M26 Pershing": "m26_pershing",
    "M7 Priest": "m7_priest",
    "Mil Mi-24 Hind": "mi24_hind",
    "P-40 Fighter": "p40_warhawk",
    "Phantom Force": "phantom_force",
    "Richelieu": "richelieu",
    "RPG Rocketeer": "rpg_rocketeer",
    "RT-2PM2 Topol-M": "topol_m",
    "Spitfire": "spitfire",
    "Stuka": "ju87_stuka",
    "Stuka zu Fuss": "stuka_zu_fuss",
    "Sukhoi Su-30V": "su30v",
    "T-44": "t44",
    "T-72": "t72",
    "Type \u2166 Submarine": "type_vii_uboat",
    "Typhoon-class": "typhoon_sub",
    "Yukikaze": "yukikaze",
}

UNIT_TYPE_TO_CATEGORY: dict[str, tuple[str, str]] = {
    "Infantry": ("infantry", "步兵"),
    "Armor": ("armor", "装甲"),
    "Artillery": ("artillery", "火炮"),
    "Navy": ("navy", "舰船"),
    "Air Force": ("air", "空军"),
}

_VARIANT_RE = re.compile(r"\s*\((Purple|Gold|Silver|Bronze|Orange)\)\s*$")


def _slugify(text: str) -> str:
    slug = text.lower().replace("\u2166", "vii")
    slug = re.sub(r"[^a-z0-9]+", "_", slug).strip("_")
    return slug


def _split_general_name(raw_name: str) -> tuple[str, str | None]:
    match = _VARIANT_RE.search(raw_name)
    if match:
        return raw_name[: match.start()].strip(), match.group(1).lower()
    return raw_name.strip(), None


def _source_meta(generated_at: str) -> dict[str, str]:
    return {
        "repository": "JVrylle/WC4-Community-Database",
        "license": "MIT",
        "url": "https://github.com/JVrylle/WC4-Community-Database",
        "generated_at": generated_at,
    }


def _clean_general_entry(raw: dict[str, Any], variant_label: str | None) -> dict[str, Any]:
    return {
        "raw_name": raw["name"],
        "variant": variant_label or raw.get("tier", "unknown"),
        "tier": raw.get("tier", "unknown"),
        "rank": raw.get("rank", ""),
        "promotion": raw.get("promotion", ""),
        "stars": {
            "infantry": int(raw.get("infantry_stars", 0)),
            "armor": int(raw.get("armored_stars", 0)),
            "artillery": int(raw.get("artillery_stars", 0)),
            "navy": int(raw.get("navy_stars", 0)),
            "air": int(raw.get("airforce_stars", 0)),
            "marching": int(raw.get("marching_stars", 0)),
        },
        "skills": [
            {
                "title": s.get("title", ""),
                "level": int(s.get("level", 0)),
                "description": s.get("description", ""),
            }
            for s in raw.get("skills", [])
        ],
    }


def build_generals_stats(
    raw_generals: list[dict[str, Any]],
    local_roster: list[dict[str, Any]],
    *,
    generated_at: str,
) -> dict[str, Any]:
    local_by_id = {entry["id"]: entry for entry in local_roster}

    grouped: dict[str, list[tuple[dict[str, Any], str | None, str]]] = {}
    dropped_typos: list[str] = []
    for raw in raw_generals:
        raw_name = raw.get("name", "").strip()
        if raw_name in GENERAL_TYPO_DROP:
            dropped_typos.append(raw_name)
            continue
        base_name, variant_tag = _split_general_name(raw_name)
        canonical_id = GENERAL_ALIAS_TO_LOCAL.get(base_name, _slugify(base_name))
        grouped.setdefault(canonical_id, []).append((raw, variant_tag, base_name))

    generals: dict[str, Any] = {}
    for gid in sorted(grouped):
        rows = grouped[gid]
        local = local_by_id.get(gid)
        base_name = rows[0][2]

        # Build variants map; key by explicit tag if present, else tier.
        variants: dict[str, dict[str, Any]] = {}
        untagged: dict[str, Any] | None = None
        for raw, variant_tag, _ in rows:
            cleaned = _clean_general_entry(raw, variant_tag)
            key = variant_tag or cleaned["tier"]
            # Prefer untagged base entry when duplicate key occurs (e.g. 'Bock' vs 'Bock (Silver)').
            if variant_tag is None:
                untagged = cleaned
                variants.setdefault(key, cleaned)
            else:
                variants[key] = cleaned

        # Pick canonical base record: match local tier if known, else untagged, else first non-orange.
        base_record: dict[str, Any] | None = None
        if local and local.get("tier") in variants:
            base_record = variants[local["tier"]]
        elif untagged is not None:
            base_record = untagged
        else:
            for tier_pref in ("purple", "gold", "silver", "bronze", "orange"):
                if tier_pref in variants:
                    base_record = variants[tier_pref]
                    break
        if base_record is None:
            base_record = next(iter(variants.values()))

        # Ensure deterministic ordering for variants.
        tier_order = {"bronze": 0, "silver": 1, "gold": 2, "purple": 3, "orange": 4}
        ordered_variants = dict(
            sorted(variants.items(), key=lambda kv: (tier_order.get(kv[0], 99), kv[0]))
        )

        entry: dict[str, Any] = {
            "id": gid,
            "name_en": base_name,
            "name_cn": local["name"] if local else "",
            "in_local_catalog": local is not None,
            "special": gid in GENERAL_SPECIAL_IDS,
            "default_role": local["default_role"] if local else _infer_role(base_record["stars"]),
            "base_tier": local["tier"] if local else base_record["tier"],
            "available_variants": list(ordered_variants.keys()),
            "base": base_record,
            "variants": ordered_variants,
        }
        generals[gid] = entry

    return {
        "schema_version": 1,
        "source": _source_meta(generated_at),
        "counts": {
            "unique_generals": len(generals),
            "in_local_catalog": sum(1 for g in generals.values() if g["in_local_catalog"]),
            "remote_only": sum(1 for g in generals.values() if not g["in_local_catalog"]),
            "multi_variant": sum(1 for g in generals.values() if len(g["variants"]) > 1),
            "dropped_typos": len(dropped_typos),
        },
        "dropped_typos": sorted(dropped_typos),
        "generals": generals,
    }


def _infer_role(stars: dict[str, int]) -> str:
    combat_keys = ("armor", "artillery", "infantry", "navy", "air")
    best_key = max(combat_keys, key=lambda k: stars.get(k, 0))
    return "tank" if best_key == "armor" else best_key


def build_elite_forces_stats(
    raw_elite: list[dict[str, Any]],
    local_catalog: list[dict[str, Any]],
    *,
    generated_at: str,
) -> dict[str, Any]:
    local_by_id = {entry["id"]: entry for entry in local_catalog}
    units: dict[str, Any] = {}
    matched_local: set[str] = set()

    for raw in raw_elite:
        name_en = raw["name"].strip()
        uid = ELITE_NAME_TO_LOCAL.get(name_en, _slugify(name_en))
        local = local_by_id.get(uid)
        if local:
            matched_local.add(uid)
            category = local["category"]
            category_cn = local["category_cn"]
            name_cn = local["name"]
        else:
            category, category_cn = UNIT_TYPE_TO_CATEGORY.get(raw.get("unit_type", ""), ("unknown", "未知"))
            name_cn = ""

        levels_raw = raw.get("levels", [])
        levels: dict[str, Any] = {}
        max_level = 0
        for lv in levels_raw:
            lv_num = int(lv["level"])
            max_level = max(max_level, lv_num)
            cost = lv.get("cost") or {}
            stats = lv.get("stats") or {}
            levels[str(lv_num)] = {
                "cost_pieces": int(cost.get("pieces", 0)),
                "stats": {
                    "attack": int(stats.get("attack", 0)),
                    "defense": int(stats.get("defense", 0)),
                    "movement": int(stats.get("movement", 0)),
                    "hp": int(stats.get("hp", 0)),
                    "range": int(stats.get("range", 0)),
                },
                "skills": [
                    {
                        "title": s.get("title", ""),
                        "tier": s.get("tier", ""),
                        "description": s.get("description", ""),
                    }
                    for s in lv.get("skills", [])
                ],
            }

        lv1_cost = levels.get("1", {}).get("cost_pieces", 0)
        # In the extracted table, special/scenario units have cost_pieces == 0 and max_level <= 9
        # (Stinger Drone is max_level 12 with cost_pieces == 0; treat max_level < 12 as special).
        special_unit = (lv1_cost == 0) and (max_level < 12)

        units[uid] = {
            "id": uid,
            "name_en": name_en,
            "name_cn": name_cn,
            "category": category,
            "category_cn": category_cn,
            "in_local_catalog": local is not None,
            "stats_available": True,
            "special_unit": special_unit,
            "max_level": max_level,
            "levels": levels,
        }

    # Add explicit stubs for local-only units so callers know they exist without remote stats yet.
    for local in local_catalog:
        uid = local["id"]
        if uid in matched_local:
            continue
        units[uid] = {
            "id": uid,
            "name_en": "",
            "name_cn": local["name"],
            "category": local["category"],
            "category_cn": local["category_cn"],
            "in_local_catalog": True,
            "stats_available": False,
            "special_unit": False,
            "max_level": 12,
            "levels": {},
        }

    ordered_units = dict(sorted(units.items()))
    return {
        "schema_version": 1,
        "source": _source_meta(generated_at),
        "counts": {
            "total_units": len(ordered_units),
            "in_local_catalog": sum(1 for u in ordered_units.values() if u["in_local_catalog"]),
            "stats_available": sum(1 for u in ordered_units.values() if u["stats_available"]),
            "local_only_stubs": sum(
                1 for u in ordered_units.values() if u["in_local_catalog"] and not u["stats_available"]
            ),
            "remote_only": sum(1 for u in ordered_units.values() if not u["in_local_catalog"]),
            "special_units": sum(1 for u in ordered_units.values() if u["special_unit"]),
        },
        "units": ordered_units,
    }


def build_skills_stats(raw_skills: dict[str, Any], *, generated_at: str) -> dict[str, Any]:
    general_skills: dict[str, Any] = {}
    for item in raw_skills.get("general_skills", []):
        title_en = item.get("title_en", "").strip()
        if not title_en:
            continue
        key = title_en.lower()
        general_skills[key] = {
            "title_en": title_en,
            "name_cn": item.get("name_cn", ""),
            "type": item.get("type"),
            "series": item.get("series"),
            "levels": [
                {
                    "level": int(lv.get("level", 0)),
                    "skill_effect": lv.get("skill_effect"),
                    "activates_chance": lv.get("activates_chance"),
                    "if_percent": lv.get("if_percent"),
                    "cost_medal": lv.get("cost_medal"),
                    "description_en": lv.get("description_en", ""),
                }
                for lv in item.get("levels", [])
            ],
        }

    elite_skills: dict[str, Any] = {}
    for item in raw_skills.get("elite_skills", []):
        title = item.get("title", "").strip()
        if not title:
            continue
        key = title.lower()
        elite_skills[key] = {
            "title_en": title,
            "tiers": item.get("tiers", {}),
            "levels_seen": item.get("levels_seen", []),
            "example_units": item.get("example_units", []),
            "tech_levels": [
                {
                    "tier": t.get("tier", ""),
                    "feat_type": t.get("feat_type"),
                    "feat_level": t.get("feat_level"),
                    "activates_chance": t.get("activates_chance"),
                    "feature_effect": t.get("feature_effect"),
                    "second_effect": t.get("second_effect"),
                    "cooldown": t.get("cooldown"),
                    "rounds": t.get("rounds"),
                }
                for t in item.get("tech_levels", [])
            ],
        }

    return {
        "schema_version": 1,
        "source": _source_meta(generated_at),
        "counts": {
            "general_skills": len(general_skills),
            "elite_skills": len(elite_skills),
        },
        "general_skills": dict(sorted(general_skills.items())),
        "elite_skills": dict(sorted(elite_skills.items())),
    }


def _fetch_raw_json(filename: str) -> Any:
    url = f"{RAW_BASE_URL}/{filename}"
    req = urllib.request.Request(url, headers={"User-Agent": "MaaWC4-sync/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _load_source_json(filename: str, source_dir: Path | None, fetch: bool) -> Any:
    if source_dir is not None:
        return json.loads((source_dir / filename).read_text(encoding="utf-8"))
    if fetch:
        return _fetch_raw_json(filename)
    raise ValueError("Provide either --source-dir <path> or --fetch.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean & sync JVrylle WC4 database into agent/data/")
    parser.add_argument("--source-dir", type=Path, default=None, help="Directory holding raw wc4_*.json files")
    parser.add_argument("--fetch", action="store_true", help="Download raw JSON files directly from GitHub")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output directory (default: agent/data)")
    args = parser.parse_args()

    if args.source_dir is None and not args.fetch:
        parser.error("Specify --source-dir <dir> or --fetch")

    raw_generals = _load_source_json("wc4_generals.json", args.source_dir, args.fetch)
    raw_elite = _load_source_json("wc4_eliteforce.json", args.source_dir, args.fetch)
    raw_skills = _load_source_json("wc4_skills.json", args.source_dir, args.fetch)

    local_roster = json.loads(LOCAL_ROSTER_PATH.read_text(encoding="utf-8"))
    local_elite = json.loads(LOCAL_ELITE_PATH.read_text(encoding="utf-8"))
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    generals_out = build_generals_stats(raw_generals, local_roster, generated_at=generated_at)
    elite_out = build_elite_forces_stats(raw_elite, local_elite, generated_at=generated_at)
    skills_out = build_skills_stats(raw_skills, generated_at=generated_at)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for filename, payload in (
        ("generals_stats.json", generals_out),
        ("elite_forces_stats.json", elite_out),
        ("skills_stats.json", skills_out),
    ):
        target = args.out_dir / filename
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        size_kb = target.stat().st_size / 1024
        print(f"[wrote] {target} ({size_kb:.1f} KB)")

    print("Generals:", json.dumps(generals_out["counts"], ensure_ascii=False))
    print("Elite:   ", json.dumps(elite_out["counts"], ensure_ascii=False))
    print("Skills:  ", json.dumps(skills_out["counts"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
