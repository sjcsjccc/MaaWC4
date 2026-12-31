"""Cross-platform parity tests between Android native `wc4_export_agent.cpp` and Python parser."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from agent.custom.log_parser import parse_maafw_log
from tools.build_native_agent import (
    PREFERRED_NDK_VERSION,
    build_windows_agent,
    resolve_ndk_bin,
    resolve_windows_compiler,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CPP_SRC = PROJECT_ROOT / "android" / "native_agent" / "wc4_export_agent.cpp"


def _find_posix_cpp_compiler() -> str | None:
    if os.name == "nt":
        return None
    for cand in ("g++", "clang++", "c++"):
        found = shutil.which(cand)
        if found:
            return found
    return None


def _sample_mixed_log() -> str:
    return "\n".join(
        [
            # Poisoned older Box run that must be ignored
            '[2026-12-28 09:00:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]',
            '[2026-12-28 09:00:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD1_2"}]',
            '[2026-12-28 09:00:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_manstein"}]',
            # Latest full Box run
            '[2026-12-30 12:00:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]',
            '[2026-12-30 12:00:01][INF][CommandAction.cpp] PipelineTask node done [{"name":"WC4_ScanGen_manstein"}]',
            '[2026-12-30 12:00:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD1_4"}]',
            '[2026-12-30 12:00:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD2_5"}]',
            '[2026-12-30 12:00:04][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGenAnchorRecruit"}]',
            '[2026-12-30 12:00:05][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_guderian"}]',
            '[2026-12-30 12:00:05][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_konev"}]',
            '[2026-12-30 12:00:10][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Entry"}]',
            '[2026-12-30 12:00:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Start"}]',
            '[2026-12-30 12:00:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_FaceT1_guderian"}]',
            '[2026-12-30 12:00:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Star_armor_6"}]',
            '[2026-12-30 12:00:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S1_Present"}]',
            '[2026-12-30 12:00:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S1_SkB_armored_assault"}]',
            '[2026-12-30 12:00:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S1_Lv_5"}]',
            '[2026-12-30 12:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Present"}]',
            '[2026-12-30 12:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Custom"}]',
            '[2026-12-30 12:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_SkR_inspiration"}]',
            '[2026-12-30 12:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Boost"}]',
            '[2026-12-30 12:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Upg"}]',
            '[2026-12-30 12:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Lv_5"}]',
            '[2026-12-30 12:00:14][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Done"}]',
            '[2026-12-30 12:00:20][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanEliteAnchor"}]',
            '[2026-12-30 12:00:21][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_leopard2_LvUnknown"}]',
            '[2026-12-30 12:00:22][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_leopard2_Lv3"}]',
            '[2026-12-30 12:00:23][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_spitfire_LvUnknown"}]',
        ]
    ) + "\n"


@pytest.fixture(scope="module")
def native_cli(tmp_path_factory) -> Path:
    if os.name == "nt":
        try:
            resolve_windows_compiler()
        except FileNotFoundError:
            pytest.skip("Native Windows C++17 compiler not available on this host")
        bin_path = tmp_path_factory.mktemp("bin") / "wc4_export_cli.exe"
        return build_windows_agent(source_cpp=CPP_SRC, out_exe=bin_path, cli_test=True)

    compiler = _find_posix_cpp_compiler()
    if compiler is None:
        pytest.skip("Native POSIX C++17 compiler not available on this host")

    bin_path = tmp_path_factory.mktemp("bin") / "wc4_export_cli"
    subprocess.run(
        [
            compiler,
            "-std=c++17",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-DWC4_EXPORT_CLI_TEST",
            str(CPP_SRC),
            "-o",
            str(bin_path),
        ],
        check=True,
    )
    return bin_path


def test_native_agent_cpp_parity_with_python(tmp_path: Path, native_cli: Path) -> None:
    bin_path = native_cli

    log_text = _sample_mixed_log()
    log_path = tmp_path / "maafw.log"
    log_path.write_text(log_text, encoding="utf-8")
    out_dir = tmp_path / "out"

    # 1. Full Account Box parity with Python parser
    subprocess.run([str(bin_path), str(log_path), str(out_dir), "box"], cwd=str(PROJECT_ROOT), check=True)
    py_parsed = parse_maafw_log(log_text, mode="latest_any")

    box = json.loads((out_dir / "MaaWC4_account_box.json").read_text(encoding="utf-8"))
    assert box["account"]["hq_level"] == py_parsed["hq_level"] == 45
    assert box["summary"]["hq_level"] == 45
    assert box["summary"]["owned_generals"] == len(py_parsed["owned_ids"]) == 2
    assert box["summary"]["total_generals_catalog"] == 103
    assert box["summary"]["unlocked_elite_forces"] == len(py_parsed["elite_levels"]) == 2
    assert box["summary"]["total_elite_forces_catalog"] == 47
    assert box["actual_details_count"] == 1

    cpp_gen_ids = {g["id"] for g in box["generals"]["list"]}
    assert cpp_gen_ids == py_parsed["owned_ids"]
    cpp_elite_map = {u["id"]: u["level"] for u in box["elite_forces"]["unlocked_units"]}
    assert cpp_elite_map == py_parsed["elite_levels"]
    assert all("unlocked" not in u for u in box["elite_forces"]["unlocked_units"])

    md = (out_dir / "MaaWC4_account_box.md").read_text(encoding="utf-8")
    assert "装甲突袭 Lv.5(满级)" in md
    assert "振奋 Lv.5(红/加成)" in md
    assert "振奋 Lv.5(红/加成/满级)" not in md

    card_md = (out_dir / "MaaWC4_account_box_card.md").read_text(encoding="utf-8")
    assert "【世征4 账号 Box 速览】指挥官 Lv.45" in card_md
    assert "古德里安[6★装|装甲突袭5/振奋5*]" in card_md
    assert "## 二、AI 配将顾问提示词" in card_md

    # 1b. Cuba 1943 battle stats log parity between C++ CLI and Python parser
    from agent.custom.cuba_stats import parse_cuba_stats_from_log

    cuba_log = tmp_path / "cuba.log"
    cuba_log_text = "\n".join(
        [
            '[2026-12-31 01:00:00.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_Conquest1943Cuba"}]',
            '[2026-12-31 01:00:01.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaEnterRound"}]',
            '[2026-12-31 01:00:01.010][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogStart1"}]',
            '[2026-12-31 01:04:01.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaVictoryBanner"}]',
            '[2026-12-31 01:04:11.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaRoundComplete"}]',
            '[2026-12-31 01:04:12.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogDone1"}]',
            '[2026-12-31 01:04:13.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaEnterRound"}]',
            '[2026-12-31 01:04:13.010][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogStart2"}]',
            '[2026-12-31 01:05:00.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaRecoverFromError"}]',
            '[2026-12-31 01:09:23.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaFailureBanner"}]',
            '[2026-12-31 01:09:23.500][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaRoundComplete"}]',
            '[2026-12-31 01:09:24.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLoopDone"}]',
        ]
    ) + "\n"
    cuba_log.write_text(cuba_log_text, encoding="utf-8")
    cuba_out = tmp_path / "cuba_out"
    subprocess.run([str(bin_path), str(cuba_log), str(cuba_out), "cuba"], cwd=str(PROJECT_ROOT), check=True)
    cpp_cuba = json.loads((cuba_out / "MaaWC4_cuba_stats.json").read_text(encoding="utf-8"))
    py_cuba = parse_cuba_stats_from_log(cuba_log_text)
    assert cpp_cuba["status"] == py_cuba["status"] == "completed"
    assert cpp_cuba["summary"]["total_rounds"] == py_cuba["summary"]["total_rounds"] == 2
    assert cpp_cuba["summary"]["victories"] == py_cuba["summary"]["victories"] == 1
    assert cpp_cuba["summary"]["failures"] == py_cuba["summary"]["failures"] == 1
    assert cpp_cuba["summary"]["win_rate_pct"] == py_cuba["summary"]["win_rate_pct"] == 50.0
    assert cpp_cuba["summary"]["recoveries"] == py_cuba["summary"]["recoveries"] == 1
    assert (cuba_out / "MaaWC4_cuba_stats.md").read_text(encoding="utf-8").count("| 第 ") == 2

    # 2. Standalone details run preserves previously exported owned generals instead of dropping them
    subprocess.run([str(bin_path), str(log_path), str(out_dir), "generals"], cwd=str(PROJECT_ROOT), check=True)
    standalone_log = tmp_path / "standalone_details.log"
    standalone_log.write_text(
        "\n".join(
            [
                '[2026-12-30 13:00:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Entry"}]',
                '[2026-12-30 13:00:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Start"}]',
                '[2026-12-30 13:00:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_FaceT1_guderian"}]',
                '[2026-12-30 13:00:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Star_armor_6"}]',
                '[2026-12-30 13:00:03][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Done"}]',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    subprocess.run([str(bin_path), str(standalone_log), str(out_dir), "details"], cwd=str(PROJECT_ROOT), check=True)
    merged_owned = json.loads((out_dir / "MaaWC4_owned_generals.json").read_text(encoding="utf-8"))
    assert {g["id"] for g in merged_owned["generals"]} == {"guderian", "konev"}
    assert merged_owned["actual_details_count"] == 1

    # 3. Missing catalog fallback when cwd has no resource/ directory
    fb_out = tmp_path / "fallback_out"
    subprocess.run([str(bin_path), str(log_path), str(fb_out), "box"], cwd=str(tmp_path), check=True)
    fb_box = json.loads((fb_out / "MaaWC4_account_box.json").read_text(encoding="utf-8"))
    assert fb_box["generals"]["roster_missing_fallback"] is True
    assert fb_box["elite_forces"]["catalog_missing_fallback"] is True
    assert {g["id"] for g in fb_box["generals"]["list"]} == {"guderian", "konev"}


@pytest.mark.parametrize("nodes, expected_ids, expected_elite", [
    (["ScanOwnedGenerals", "ScanGenAnchorRecruit", "ScanGen_manstein"], {"manstein"}, {}),
    (["ScanGenAnchorRecruit", "ScanGen_manstein"], {"manstein"}, {}),
    (["ScanEliteForces", "ScanEliteAnchor", "ScanElite_spitfire_Lv2"], set(), {"spitfire": 2}),
    (["GD_Entry", "GD_Start", "GD_FaceT1_manstein", "GD_Done"], {"manstein"}, {}),
])
def test_native_interrupted_run(tmp_path, native_cli, nodes, expected_ids, expected_elite):
    log = tmp_path / "maafw.log"
    text = _sample_mixed_log() + "".join(
        'PipelineTask node done [{"name":"WC4_' + node + '"}]\n' for node in nodes
    )
    log.write_text(text, encoding="utf-8")
    subprocess.run([str(native_cli), str(log), str(tmp_path), "box"], cwd=PROJECT_ROOT, check=True)
    box = json.loads((tmp_path / "MaaWC4_account_box.json").read_text(encoding="utf-8"))
    assert box["account"]["hq_level"] is None
    assert {g["id"] for g in box["generals"]["list"]} == expected_ids
    assert {e["id"]: e["level"] for e in box["elite_forces"]["unlocked_units"]} == expected_elite


def test_native_export_failures(tmp_path, native_cli):
    log = tmp_path / "maafw.log"
    log.write_text("no scan", encoding="utf-8")
    report = tmp_path / "MaaWC4_account_box.json"
    report.write_text("previous report")
    command = [str(native_cli), str(log), str(tmp_path), "box"]
    assert subprocess.run(command, cwd=PROJECT_ROOT).returncode != 0
    assert report.read_text() == "previous report"
    # A node-shaped line with no matching catalog entry is not a scan result.
    log.write_text('PipelineTask node done [{"name":"WC4_ScanGen_invalid_id"}]\n')
    assert subprocess.run(command, cwd=PROJECT_ROOT).returncode != 0
    assert report.read_text() == "previous report"
    # A directory in the way of the final rename simulates an unwritable Markdown target:
    # must fail AND preserve the previously written JSON report!
    log.write_text(_sample_mixed_log(), encoding="utf-8")
    (tmp_path / "MaaWC4_account_box.md").mkdir()
    assert subprocess.run(command, cwd=PROJECT_ROOT).returncode != 0
    assert report.read_text() == "previous report"


def test_native_details_skipped_and_disjoint_md_table(tmp_path, native_cli):
    # 1. WC4_ScanGenDetailsSkipped resets phase so a later standalone GD_Entry won't absorb old recruit IDs.
    log = tmp_path / "skipped.log"
    log.write_text(
        "".join(
            f'PipelineTask node done [{{"name":"WC4_{n}"}}]\n'
            for n in (
                "ScanOwnedGenerals", "ScanGenAnchorRecruit", "ScanGen_manstein",
                "ScanGenFinish", "ScanGenDetailsSkipped",
                "GD_Entry", "GD_Start", "GD_FaceT1_guderian", "GD_Done",
            )
        ),
        encoding="utf-8",
    )
    out1 = tmp_path / "out1"
    subprocess.run([str(native_cli), str(log), str(out1), "box"], cwd=PROJECT_ROOT, check=True)
    box1 = json.loads((out1 / "MaaWC4_account_box.json").read_text(encoding="utf-8"))
    assert {g["id"] for g in box1["generals"]["list"]} == {"guderian"}

    # 2. Disjoint owned_ids vs details_by_id must not render an empty Markdown detail table header.
    log2 = tmp_path / "disjoint.log"
    log2.write_text(
        "".join(
            f'PipelineTask node done [{{"name":"WC4_{n}"}}]\n'
            for n in (
                "ScanBoxStartMarker", "ScanGenAnchorRecruit", "ScanGen_konev",
                "GD_Entry", "GD_Start", "GD_FaceT1_guderian", "GD_Done", "ScanBoxFinish",
            )
        ),
        encoding="utf-8",
    )
    out2 = tmp_path / "out2"
    subprocess.run([str(native_cli), str(log2), str(out2), "box"], cwd=PROJECT_ROOT, check=True)
    md2 = (out2 / "MaaWC4_account_box.md").read_text(encoding="utf-8")
    assert "### 将领星级与技能明细" not in md2


def test_build_native_agent_resolve_ndk_bin_missing(tmp_path: Path) -> None:
    assert PREFERRED_NDK_VERSION
    with pytest.raises(FileNotFoundError):
        resolve_ndk_bin(tmp_path)
    # Verify CLI --help exposes both Android and Windows targets cleanly
    proc = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "tools" / "build_native_agent.py"), "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "libwc4export.so" in proc.stdout
    assert "wc4export.exe" in proc.stdout
    assert "--target" in proc.stdout


def test_build_windows_agent_vcvars_handles_spaces_in_path(tmp_path: Path, monkeypatch) -> None:
    if os.name != "nt":
        pytest.skip("Windows cmd.exe vcvars wrapper test")
    import tools.build_native_agent as bna

    # Simulate Visual Studio path containing spaces ("Microsoft Visual Studio\18\vcvars64.bat")
    # and a mock cl.cmd on PATH that creates the requested /Fe: output file.
    vs_dir = tmp_path / "Microsoft Visual Studio" / "18"
    vs_dir.mkdir(parents=True)
    mock_bin = tmp_path / "mock bin"
    mock_bin.mkdir(parents=True)
    mock_py = tmp_path / "mock_cl.py"
    mock_py.write_text(
        "import pathlib, sys\n"
        "for a in sys.argv[1:]:\n"
        "    if a.startswith('/Fe:'):\n"
        "        pathlib.Path(a[4:]).write_bytes(b'MZ-mock')\n",
        encoding="utf-8",
    )
    (mock_bin / "cl.cmd").write_text(
        f'@echo off\r\n"{sys.executable}" "{mock_py}" %*\r\n',
        encoding="utf-8",
    )
    vcvars = vs_dir / "vcvars64.bat"
    vcvars.write_text(f'@echo off\r\nset "PATH={mock_bin};%PATH%"\r\n', encoding="utf-8")

    monkeypatch.setattr(bna, "resolve_windows_compiler", lambda: ("vcvars", str(vcvars)))
    out_exe = tmp_path / "out dir" / "wc4export.exe"
    built = bna.build_windows_agent(source_cpp=CPP_SRC, out_exe=out_exe)
    assert built.is_file() and built.stat().st_size > 0
