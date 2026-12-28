"""Tests for cleaned WC4 community attribute tables and game_data loader."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from agent.custom.box_export import build_account_box_payload, render_account_box_markdown
from agent.custom.elite_export import load_elite_catalog
from agent.custom.game_data import (
    DATA_DIR,
    enrich_account_box,
    get_elite_force_stats,
    get_elite_skill,
    get_general_skill,
    get_general_stats,
    load_elite_forces_stats,
    load_generals_stats,
    load_skills_stats,
    summarize_general,
)
from agent.custom.generals_export import load_roster


def test_data_files_present_and_deduplicated() -> None:
    generals_raw = json.loads((DATA_DIR / "generals_stats.json").read_text(encoding="utf-8"))
    elite_raw = json.loads((DATA_DIR / "elite_forces_stats.json").read_text(encoding="utf-8"))
    skills_raw = json.loads((DATA_DIR / "skills_stats.json").read_text(encoding="utf-8"))

    assert generals_raw["source"]["repository"] == "JVrylle/WC4-Community-Database"
    assert generals_raw["dropped_typos"] == ["Bitrich", "Henrici", "Pahlevi"]
    assert generals_raw["counts"]["in_local_catalog"] == 103
    assert generals_raw["counts"]["unique_generals"] == 126
    assert generals_raw["counts"]["multi_variant"] == 22

    assert elite_raw["counts"]["in_local_catalog"] == 47
    assert elite_raw["counts"]["local_only_stubs"] == 2
    assert elite_raw["counts"]["special_units"] == 4

    assert skills_raw["counts"]["general_skills"] == 138
    assert skills_raw["counts"]["elite_skills"] == 143


def test_all_local_generals_and_variants_resolve() -> None:
    roster = load_roster()
    assert len(roster) == 103

    generals = load_generals_stats()
    for entry in roster:
        gid = entry["id"]
        assert gid in generals, f"Missing stats for local general {gid}"
        info = get_general_stats(gid)
        assert info is not None
        assert info["name_cn"] == entry["name"]
        assert info["tier"] == entry["tier"]
        assert info["in_local_catalog"] is True
        assert info["stars"]["marching"] >= 0

    # Variant lookup (base vs Orange trained)
    manstein_base = get_general_stats("manstein")
    manstein_orange = get_general_stats("manstein", variant="orange")
    assert manstein_base is not None and manstein_base["tier"] == "gold"
    assert manstein_orange is not None and manstein_orange["tier"] == "orange"

    # Typo duplicates must not appear as separate keys
    assert "bitrich" not in generals
    assert "henrici" not in generals
    assert "pahlevi" not in generals

    # Remote-only purple general & special flag
    wittmann = get_general_stats("wittmann", variant="purple")
    assert wittmann is not None and wittmann["in_local_catalog"] is False
    emperor = get_general_stats("emperor")
    assert emperor is not None and emperor["special"] is True


def test_all_local_elite_forces_and_special_flags() -> None:
    catalog = load_elite_catalog()
    assert len(catalog) == 47
    units = load_elite_forces_stats()

    for entry in catalog:
        uid = entry["id"]
        assert uid in units, f"Missing elite entry for {uid}"
        info = get_elite_force_stats(uid)
        assert info is not None
        assert info["in_local_catalog"] is True
        assert info["name_cn"] == entry["name"]

    leopard_lv3 = get_elite_force_stats("leopard2", level=3)
    assert leopard_lv3 is not None
    assert leopard_lv3["stats_available"] is True
    assert leopard_lv3["level_stats"] is not None
    assert leopard_lv3["level_stats"]["stats"]["attack"] > 0

    # Local-only stubs have stats_available == False
    for stub_id in ("t90m", "as90"):
        stub = get_elite_force_stats(stub_id, level=1)
        assert stub is not None
        assert stub["in_local_catalog"] is True
        assert stub["stats_available"] is False
        assert stub["level_stats"] is None

    # Special units (Lv 1-9, cost 0) vs Stinger Drone (Lv 1-12)
    divine = get_elite_force_stats("divine_wrath_mbt")
    assert divine is not None and divine["special_unit"] is True and divine["max_level"] == 9
    stinger = get_elite_force_stats("stinger_drone")
    assert stinger is not None and stinger["special_unit"] is False and stinger["in_local_catalog"] is False


def test_skills_lookup_and_general_summary() -> None:
    assert load_skills_stats()["counts"]["general_skills"] == 138
    assert get_general_skill("Panzer Leader") is not None
    assert get_elite_skill("Abduction") is not None

    summary = summarize_general("manstein")
    assert summary is not None
    assert summary["name_cn"] == "曼施坦因"
    assert len(summary["skills"]) > 0
    assert any(sk["name_cn"] for sk in summary["skills"])


def test_enrich_account_box_is_non_destructive() -> None:
    roster = load_roster()
    catalog = load_elite_catalog()
    raw = build_account_box_payload(
        {"manstein", "konev"},
        roster,
        {"leopard2": 3, "t90m": 2},
        catalog,
        hq_level=43,
    )
    snapshot = copy.deepcopy(raw)
    enriched = enrich_account_box(raw)

    assert raw == snapshot  # original payload not mutated
    manstein = next(g for g in enriched["generals"]["list"] if g["id"] == "manstein")
    assert "stats" in manstein and manstein["stats"]["stars"]["armor"] >= 5

    leopard = next(u for u in enriched["elite_forces"]["units"] if u["id"] == "leopard2")
    assert leopard["stats_available"] is True
    assert "stats" in leopard and leopard["stats"]["hp"] > 0

    t90m = next(u for u in enriched["elite_forces"]["units"] if u["id"] == "t90m")
    assert t90m["stats_available"] is False

    # Unlocked list must carry the same stats/skills fields as units[]
    leopard_unlocked = next(u for u in enriched["elite_forces"]["unlocked_units"] if u["id"] == "leopard2")
    assert leopard_unlocked["stats_available"] is True
    assert leopard_unlocked["stats"] == leopard["stats"]
    assert leopard_unlocked["skills"] == leopard["skills"]
    t90m_unlocked = next(u for u in enriched["elite_forces"]["unlocked_units"] if u["id"] == "t90m")
    assert t90m_unlocked["stats_available"] is False


def test_account_box_markdown_includes_stats_tables() -> None:
    roster = load_roster()
    catalog = load_elite_catalog()
    raw = build_account_box_payload(
        {"manstein", "konev"},
        roster,
        {"leopard2": 3, "t90m": 2},
        catalog,
        hq_level=43,
    )
    enriched = enrich_account_box(raw)
    md = render_account_box_markdown(enriched)

    assert "### 将领星级与技能明细" in md
    assert "| 曼施坦因 | 金将 | 坦克 |" in md
    assert "### 精英部队当前等级属性" in md
    assert "| 豹2主战坦克 | 装甲 | Lv.3 |" in md
    assert "| T-90M主战坦克 | 装甲 | Lv.2 | - | - | - | - | - |" in md

