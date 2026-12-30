"""Unit tests for tools/parse_android_log.py."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from tools.parse_android_log import export_box_from_log, parse_maafw_log


def _sample_log() -> str:
    lines = [
        # Old poisoned run that must be ignored
        '[2026-12-28 10:00:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]',
        '[2026-12-28 10:00:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD1_2"}]',
        '[2026-12-28 10:00:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_manstein"}]',
        # Latest real run
        '[2026-12-29 00:25:04][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]',
        '[2026-12-29 00:25:04][INF][CommandAction.cpp] PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]',
        '[2026-12-29 00:25:08][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD1_4"}]',
        '[2026-12-29 00:25:08][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD2_5"}]',
        '[2026-12-29 00:25:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_guderian"}]',
        '[2026-12-29 00:25:14][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_ExportJson"}]',
        '[2026-12-29 00:26:10][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Entry"}]',
        '[2026-12-29 00:26:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Start"}]',
        '[2026-12-29 00:26:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_FaceT3_guderian"}]',
        '[2026-12-29 00:26:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Star_armor_6"}]',
        '[2026-12-29 00:26:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S1_Present"}]',
        '[2026-12-29 00:26:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S1_SkB_armored_assault"}]',
        '[2026-12-29 00:26:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S1_Lv_5"}]',
        '[2026-12-29 00:26:14][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Present"}]',
        '[2026-12-29 00:26:14][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Custom"}]',
        '[2026-12-29 00:26:14][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_SkR_inspiration"}]',
        '[2026-12-29 00:26:14][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Boost"}]',
        '[2026-12-29 00:26:14][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Upg"}]',
        '[2026-12-29 00:26:14][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Lv_4"}]',
        '[2026-12-29 00:26:15][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Done"}]',
        # Elite forces with duplicate & Unknown entries (highest level wins!)
        '[2026-12-29 00:27:30][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_leopard2_LvUnknown"}]',
        '[2026-12-29 00:27:31][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_leopard2_Lv3"}]',
        '[2026-12-29 00:27:32][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_leopard2_Lv2"}]',
        '[2026-12-29 00:27:33][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_spitfire_LvUnknown"}]',
    ]
    return "\n".join(lines) + "\n"


def test_parse_maafw_log_extracts_latest_run_and_details() -> None:
    parsed = parse_maafw_log(_sample_log())
    assert parsed["start_marker"] == "WC4_ScanBoxStartMarker"
    assert parsed["hq_level"] == 45
    assert parsed["owned_ids"] == {"guderian"}
    assert parsed["elite_levels"] == {"leopard2": 3, "spitfire": -1}

    gud = parsed["details_by_id"]["guderian"]
    assert gud["stars"]["armor"]["current"] == 6
    assert len(gud["skills"]) == 2
    assert gud["skills"][0]["id"] == "armored_assault"
    assert gud["skills"][0]["name_cn"] == "装甲突袭"
    assert gud["skills"][0]["level"] == 5
    assert gud["skills"][0]["is_customizable"] is False
    assert gud["skills"][1]["id"] == "inspiration"
    assert gud["skills"][1]["is_customizable"] is True
    assert gud["skills"][1]["medal_boosted"] is True
    assert gud["skills"][1]["upgradeable"] is True


def test_export_box_from_zip_writes_json_and_md(tmp_path: Path) -> None:
    zp = tmp_path / "maafw_logs_test.zip"
    with zipfile.ZipFile(zp, "w") as zf:
        zf.writestr("log/maafw.log", _sample_log())

    out_dir = tmp_path / "out"
    json_path, md_path, payload = export_box_from_log(zp, out_dir)
    assert json_path.exists()
    assert md_path.exists()
    assert payload["account"]["hq_level"] == 45
    assert payload["actual_details_count"] == 1

    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    assert loaded["generals"]["list"][0]["actual_stars"]["armor"]["current"] == 6
    # Verify enrich_account_box() return value is preserved in exported JSON
    assert "stats" in loaded["generals"]["list"][0]
    assert loaded["generals"]["list"][0]["stats"]["name_en"] == "Guderian"
    leopard = next(u for u in loaded["elite_forces"]["unlocked_units"] if u["id"] == "leopard2")
    assert leopard["stats_available"] is True
    assert leopard["stats"]["attack"] > 0
    md = md_path.read_text(encoding="utf-8")
    assert "Lv.45" in md
    assert "装甲突袭 Lv.5(满级)" in md
    assert "振奋 Lv.4(红/加成)" in md
    assert "豹2主战坦克 Lv.3" in md


def test_parse_maafw_log_prefers_standalone_run_after_finished_box() -> None:
    lines = [
        # Completed Box run
        '[2026-12-29 00:01:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]',
        '[2026-12-29 00:01:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD1_4"}]',
        '[2026-12-29 00:01:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD2_5"}]',
        '[2026-12-29 00:01:10][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGenAnchorRecruit"}]',
        '[2026-12-29 00:01:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_manstein"}]',
        '[2026-12-29 00:02:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanEliteAnchor"}]',
        '[2026-12-29 00:02:10][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_leopard2_Lv3"}]',
        '[2026-12-29 00:02:20][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxFinish"}]',
        # Newer standalone Generals+Details run after Box finished
        '[2026-12-29 00:10:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGenAnchorRecruit"}]',
        '[2026-12-29 00:10:05][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_guderian"}]',
        '[2026-12-29 00:10:06][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGenExportJson"}]',
        '[2026-12-29 00:10:10][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Entry"}]',
        '[2026-12-29 00:10:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Start"}]',
        '[2026-12-29 00:10:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_FaceT1_guderian"}]',
        '[2026-12-29 00:10:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Done"}]',
        '[2026-12-29 00:10:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_ExportJson"}]',
    ]
    parsed = parse_maafw_log("\n".join(lines) + "\n")
    assert parsed["start_marker"] == "WC4_ScanGenAnchorRecruit"
    assert parsed["hq_level"] is None
    assert parsed["owned_ids"] == {"guderian"}
    assert parsed["elite_levels"] == {}
    assert "guderian" in parsed["details_by_id"]

    # Append a newer standalone Elite run after Generals+Details
    lines.extend(
        [
            '[2026-12-29 00:20:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanEliteAnchor"}]',
            '[2026-12-29 00:20:05][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_spitfire_Lv5"}]',
            '[2026-12-29 00:20:06][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanEliteExit"}]',
        ]
    )
    parsed_elite = parse_maafw_log("\n".join(lines) + "\n")
    assert parsed_elite["start_marker"] == "WC4_ScanEliteAnchor"
    assert parsed_elite["owned_ids"] == set()
    assert parsed_elite["elite_levels"] == {"spitfire": 5}
    assert parsed_elite["details_by_id"] == {}


def test_parse_maafw_log_prefers_standalone_details_after_prior_export() -> None:
    lines = [
        '[2026-12-29 00:10:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGenAnchorRecruit"}]',
        '[2026-12-29 00:10:05][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_manstein"}]',
        '[2026-12-29 00:10:10][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Entry"}]',
        '[2026-12-29 00:10:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Start"}]',
        '[2026-12-29 00:10:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_FaceT1_manstein"}]',
        '[2026-12-29 00:10:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Done"}]',
        '[2026-12-29 00:10:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_ExportJson"}]',
        # Standalone details run after previous export finished
        '[2026-12-29 00:15:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Entry"}]',
        '[2026-12-29 00:15:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Start"}]',
        '[2026-12-29 00:15:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_FaceT1_guderian"}]',
        '[2026-12-29 00:15:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Done"}]',
    ]
    parsed = parse_maafw_log("\n".join(lines) + "\n")
    assert parsed["start_marker"] == "WC4_GD_Entry"
    assert parsed["owned_ids"] == set()
    assert list(parsed["details_by_id"].keys()) == ["guderian"]


def test_parse_maafw_log_explicit_modes() -> None:
    log_text = _sample_log()
    gen_only = parse_maafw_log(log_text, mode="owned_generals")
    assert gen_only["owned_ids"] == {"guderian"}
    det_only = parse_maafw_log(log_text, mode="general_details")
    assert "guderian" in det_only["details_by_id"]
    el_only = parse_maafw_log(log_text, mode="elite_forces")
    assert el_only["elite_levels"] == {"leopard2": 3, "spitfire": -1}
