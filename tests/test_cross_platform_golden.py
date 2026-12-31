"""Shared cross-platform golden fixture tests (Python, PowerShell, and Android C++)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent.custom._common import atomic_write_pair
from agent.custom.log_parser import parse_maafw_log
from tools.build_native_agent import build_windows_agent, resolve_windows_compiler

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = PROJECT_ROOT / "tests" / "fixtures" / "scan_log_cases.json"
CPP_SRC = PROJECT_ROOT / "android" / "native_agent" / "wc4_export_agent.cpp"
CASES: list[dict[str, Any]] = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _find_posix_cpp_compiler() -> str | None:
    if os.name == "nt":
        return None
    for cand in ("g++", "clang++", "c++"):
        found = shutil.which(cand)
        if found:
            return found
    return None


@pytest.fixture(scope="module")
def golden_native_cli(tmp_path_factory) -> Path:
    if os.name == "nt":
        try:
            resolve_windows_compiler()
        except FileNotFoundError:
            pytest.skip("Native Windows C++17 compiler not available on this host")
        bin_path = tmp_path_factory.mktemp("golden_bin") / "wc4_export_cli.exe"
        return build_windows_agent(source_cpp=CPP_SRC, out_exe=bin_path, cli_test=True)

    compiler = _find_posix_cpp_compiler()
    if compiler is None:
        pytest.skip("Native POSIX C++17 compiler not available on this host")
    bin_path = tmp_path_factory.mktemp("golden_bin") / "wc4_export_cli"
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


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_golden_fixture_python_parser(case: dict[str, Any]) -> None:
    text = "\n".join(case["lines"]) + "\n"
    parsed = parse_maafw_log(text, mode=case["mode"])
    exp = case["expected"]
    assert parsed["start_marker"] == exp["start_marker"]
    assert parsed["hq_level"] == exp["hq_level"]
    assert sorted(parsed["owned_ids"]) == sorted(exp["owned_ids"])
    assert parsed["elite_levels"] == exp["elite_levels"]
    assert sorted(parsed["details_by_id"].keys()) == sorted(exp["details_ids"])


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_golden_fixture_cpp_native_agent(case: dict[str, Any], tmp_path: Path, golden_native_cli: Path) -> None:
    log_path = tmp_path / "maafw.log"
    log_path.write_text("\n".join(case["lines"]) + "\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    subprocess.run([str(golden_native_cli), str(log_path), str(out_dir), "box"], cwd=PROJECT_ROOT, check=True)

    box = json.loads((out_dir / "MaaWC4_account_box.json").read_text(encoding="utf-8"))
    exp = case["expected"]
    assert box["account"]["hq_level"] == exp["hq_level"]
    expected_box_owned = exp["owned_ids"] if exp["owned_ids"] else exp["details_ids"]
    assert sorted(g["id"] for g in box["generals"]["list"]) == sorted(expected_box_owned)
    assert {u["id"]: u["level"] for u in box["elite_forces"]["unlocked_units"]} == exp["elite_levels"]
    actual_details = [g["id"] for g in box["generals"]["list"] if "actual_stars" in g]
    assert sorted(actual_details) == sorted(exp["details_ids"])


@pytest.mark.parametrize(
    "case",
    [c for c in CASES if c.get("ps1_script")],
    ids=[c["id"] for c in CASES if c.get("ps1_script")],
)
def test_golden_fixture_powershell_exporters(case: dict[str, Any], tmp_path: Path) -> None:
    ps_exe = shutil.which("powershell.exe") or shutil.which("pwsh")
    if not ps_exe:
        pytest.skip("PowerShell not available on this host")

    res_base = tmp_path / "resource" / "base"
    shutil.copytree(PROJECT_ROOT / "assets" / "resource" / "base" / "scripts", res_base / "scripts")
    for rel in (
        "image/generals/roster.json",
        "image/elite/catalog.json",
        "image/hq/skills/catalog.json",
    ):
        dst = res_base / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT_ROOT / "assets" / "resource" / "base" / rel, dst)

    log_path = tmp_path / "debug" / "maafw.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(case["lines"]) + "\n", encoding="utf-8")

    script_name = case["ps1_script"]
    proc = subprocess.run(
        [
            ps_exe,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(res_base / "scripts" / script_name),
            str(res_base),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, f"{script_name} failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"

    exp = case["expected"]
    if script_name == "export_account_box.ps1":
        box = json.loads((tmp_path / "account_box.json").read_text(encoding="utf-8"))
        assert box["account"]["hq_level"] == exp["hq_level"]
        assert sorted(g["id"] for g in box["generals"]["list"]) == sorted(exp["owned_ids"])
        assert {u["id"]: u["level"] for u in box["elite_forces"]["unlocked_units"]} == exp["elite_levels"]
        assert sorted(g["id"] for g in box["generals"]["list"] if "actual_stars" in g) == sorted(exp["details_ids"])
    elif script_name == "export_owned_generals.ps1":
        owned = json.loads((tmp_path / "owned_generals.json").read_text(encoding="utf-8"))
        assert sorted(g["id"] for g in owned["generals"]) == sorted(exp["owned_ids"])
    elif script_name == "export_elite_forces.ps1":
        elite = json.loads((tmp_path / "elite_forces.json").read_text(encoding="utf-8"))
        assert {u["id"]: u["level"] for u in elite["unlocked_units"]} == exp["elite_levels"]


def test_atomic_write_pair_rolls_back_first_file_when_second_replace_fails(
    tmp_path: Path, monkeypatch
) -> None:
    first = tmp_path / "account_box.json"
    second = tmp_path / "account_box.md"
    first.write_text("old-json", encoding="utf-8")
    second.write_text("old-md", encoding="utf-8")

    real_replace = os.replace

    def flaky_replace(src: str, dst: str) -> None:
        if Path(dst) == second:
            raise OSError("simulated second replace failure")
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", flaky_replace)
    with pytest.raises(OSError, match="simulated second replace failure"):
        atomic_write_pair(first, "new-json", second, "new-md")

    assert first.read_text(encoding="utf-8") == "old-json"
    assert second.read_text(encoding="utf-8") == "old-md"
    assert not list(tmp_path.glob("*.tmp"))
    assert not list(tmp_path.glob("*.bak"))
