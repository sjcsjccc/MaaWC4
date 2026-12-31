"""Exercise the Toybox-compatible Command fallback with an isolated fake sdcard."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest


PIPELINES = Path(__file__).resolve().parents[1] / "assets/resource/base/pipeline"


def _run(tmp_path, pipeline, nodes):
    shell = shutil.which("sh")
    if not shell:
        pytest.skip("POSIX shell required")
    data = json.loads((PIPELINES / (pipeline + ".json")).read_text(encoding="utf-8"))
    command, = [n["args"][-1] for n in data.values() if n.get("exec") == "/system/bin/sh"]
    log = tmp_path / "sdcard/Android/data/com.aliothmoon.maafw.wc4/files/log/maafw.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("".join(
        'PipelineTask node done [{"name":"WC4_' + name + '"}]\n' for name in nodes
    ), encoding="utf-8")
    return subprocess.run([shell, "-c", command.replace("/sdcard/", "./sdcard/")], cwd=tmp_path)


@pytest.mark.parametrize("pipeline, file, nodes", [
    ("scan_account_box", "account_box.json", [
        "ScanBoxStartMarker", "ScanGenAnchorRecruit", "ScanGen_guderian", "ScanGen_konev",
        "GD_Entry", "ScanEliteAnchor", "ScanElite_spitfire_Lv2", "ScanElite_leopard2_Lv3",
    ]),
    ("scan_generals", "owned_generals.json", ["ScanGenAnchorRecruit", "ScanGen_guderian", "ScanGen_konev"]),
    ("scan_general_details", "owned_general_details.txt", ["GD_Entry", "GD_Start", "GD_FaceT1_guderian"]),
    ("scan_elite_forces", "elite_forces.json", ["ScanEliteAnchor", "ScanElite_spitfire_Lv2", "ScanElite_leopard2_Lv3"]),
])
def test_shell_preserves_reports_on_invalid_or_superseded_run(tmp_path, pipeline, file, nodes):
    report = tmp_path / "sdcard/Download" / ("MaaWC4_" + file)
    assert _run(tmp_path, pipeline, nodes).returncode == 0
    previous = report.read_bytes()
    assert b"guderian" in previous or b"spitfire" in previous
    if file.endswith(".json"):
        assert json.loads(previous)
        assert b"konev" in previous or b"leopard2" in previous
    for invalid in ([], nodes[:1], nodes + ["ScanOwnedGenerals"]):
        assert _run(tmp_path, pipeline, invalid).returncode != 0
        assert report.read_bytes() == previous
