"""Regression tests for repeated scans on a long-lived Python Agent."""

import json
from types import SimpleNamespace

import pytest

from agent.custom import box_export, general_details_scan as detail
from agent.custom.box_export import ExportAccountBoxAction


def _args(output, log, task_id):
    return SimpleNamespace(
        task_detail=SimpleNamespace(task_id=task_id),
        custom_action_param=json.dumps({"output_path": str(output), "log_path": str(log)}),
    )


@pytest.fixture
def scan(tmp_path):
    log = tmp_path / "maafw.log"
    log.write_text("".join(
        'PipelineTask node done [{"name":"WC4_' + node + '"}]\n'
        for node in (
            "ScanBoxStartMarker", "ScanGenAnchorRecruit", "ScanGen_guderian",
            "GD_Entry", "GD_Start", "GD_FaceT1_guderian", "GD_Star_armor_6",
            "GD_S1_Present", "GD_S1_Lv_5", "GD_Done",
        )
    ))
    owned = tmp_path / "owned_generals.json"
    owned.write_text('{"generals":[{"id":"guderian"}]}')
    detail.clear_last_scanned_details()
    yield log, owned
    detail.clear_last_scanned_details()


def _export_box(log, task_id):
    path = log.with_name("account_box.json")
    context = SimpleNamespace(get_hit_count=lambda name: int(name == "WC4_ScanGen_guderian"))
    assert ExportAccountBoxAction().run(context, _args(path, log, task_id)).success
    return json.loads(path.read_text(encoding="utf-8"))["generals"]["list"][0]


@pytest.mark.parametrize("failure", ["missing_log", "no_details", "parse_error"])
def test_failed_rescan_drops_previous_stars_and_skills(scan, failure, monkeypatch):
    log, owned = scan
    action = detail.ExportGeneralDetailsAction()
    assert action.run(None, _args(owned, log, 1)).success
    if failure == "missing_log":
        log.unlink()
    elif failure == "parse_error":
        def fail(*args, **kwargs):
            raise ValueError("invalid log")
        monkeypatch.setattr(detail, "parse_maafw_log", fail)
        log.write_text("unrelated log")
    else:
        log.write_text('PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]\n'
                       'PipelineTask node done [{"name":"WC4_GD_Entry"}]\n'
                       'PipelineTask node done [{"name":"WC4_GD_Done"}]\n')
    assert not action.run(None, _args(owned, log, 2)).success
    row = _export_box(log, 2)
    assert "actual_stars" not in row and "actual_skills" not in row


@pytest.mark.parametrize("task_id", [1, 2])
def test_only_same_task_can_consume_cached_details(scan, task_id):
    log, owned = scan
    assert detail.ExportGeneralDetailsAction().run(None, _args(owned, log, 1)).success
    log.unlink()  # No log fallback. The next task may skip the detail action entirely.
    row = _export_box(log, task_id)
    if task_id == 1:
        assert row["actual_stars"]["armor"]["current"] == 6
        assert row["actual_skills"][0]["level"] == 5
    else:
        assert "actual_stars" not in row and "actual_skills" not in row


@pytest.mark.parametrize("task_id", [1, 2])
def test_topbar_snapshot_belongs_to_its_box_task(scan, task_id, monkeypatch):
    log, _ = scan
    path = log.with_name("account_box.json")
    controller = SimpleNamespace(
        post_screencap=lambda: SimpleNamespace(wait=lambda: None),
        cached_image=object(),
    )
    ctx = SimpleNamespace(
        tasker=SimpleNamespace(controller=controller),
        get_hit_count=lambda name: int(name == "WC4_ScanGen_guderian"),
    )
    monkeypatch.setattr(box_export, "parse_topbar_from_image", lambda _: {"hq_level": 45, "resources": {"gold": 123}})
    assert box_export.CaptureTopBarResourcesAction().run(ctx, _args(path, log, 1)).success
    assert ExportAccountBoxAction().run(ctx, _args(path, log, task_id)).success
    account = json.loads(path.read_text(encoding="utf-8"))["account"]
    if task_id == 1:
        assert account == {"hq_level": 45, "resources": {"gold": 123}}
    else:
        assert account == {"hq_level": None, "resources": {}}


def test_box_does_not_reuse_an_old_log_when_details_were_skipped(scan):
    log, _ = scan
    row = _export_box(log, 2)
    assert "actual_stars" not in row and "actual_skills" not in row


@pytest.mark.parametrize("failure", ["missing", "corrupt", "malformed", "unmatched", "write"])
def test_detail_action_requires_a_real_merge_and_write(scan, failure, monkeypatch):
    log, owned = scan
    if failure == "missing":
        owned.unlink()
    elif failure == "corrupt":
        owned.write_text("{")
    elif failure == "malformed":
        owned.write_text('{"actual_details_count":2}')
    elif failure == "unmatched":
        owned.write_text('{"generals":[{"id":"manstein"}]}')
    else:
        def fail(*args, **kwargs):
            raise OSError("disk full")
        monkeypatch.setattr(detail, "atomic_write_text", fail)
    previous = owned.read_bytes() if owned.exists() else None
    result = detail.ExportGeneralDetailsAction().run(None, _args(owned, log, 1))
    assert not result.success
    assert not detail.get_last_scanned_details()
    assert (owned.read_bytes() if owned.exists() else None) == previous


def test_python_export_actions_preserve_reports_on_empty_scans(tmp_path):
    from agent.custom.elite_export import ExportEliteForcesAction
    from agent.custom.generals_export import ExportOwnedGeneralsAction

    empty_ctx = SimpleNamespace(get_hit_count=lambda _: 0)

    # 1. AccountBoxAction refuses empty scan and preserves both JSON & MD
    box_json = tmp_path / "account_box.json"
    box_md = tmp_path / "account_box.md"
    box_json.write_bytes(b"old box json")
    box_md.write_bytes(b"old box md")
    res_box = ExportAccountBoxAction().run(
        empty_ctx,
        SimpleNamespace(
            task_detail=SimpleNamespace(task_id=10),
            custom_action_param=json.dumps({"output_path": str(box_json)}),
        ),
    )
    assert not res_box.success
    assert box_json.read_bytes() == b"old box json"
    assert box_md.read_bytes() == b"old box md"

    # 2. ExportOwnedGeneralsAction refuses incomplete empty scan, allows completed 0-general scan
    owned_json = tmp_path / "owned_generals.json"
    owned_json.write_bytes(b"old owned")
    assert not ExportOwnedGeneralsAction().run(
        empty_ctx,
        SimpleNamespace(custom_action_param=json.dumps({"output_path": str(owned_json)})),
    ).success
    assert owned_json.read_bytes() == b"old owned"
    finished_gen_ctx = SimpleNamespace(get_hit_count=lambda name: int(name == "WC4_ScanGenFinish"))
    assert ExportOwnedGeneralsAction().run(
        finished_gen_ctx,
        SimpleNamespace(custom_action_param=json.dumps({"output_path": str(owned_json)})),
    ).success
    assert json.loads(owned_json.read_text(encoding="utf-8"))["owned_count"] == 0

    # 3. ExportEliteForcesAction refuses incomplete empty scan, allows completed 0-elite scan
    elite_json = tmp_path / "elite_forces.json"
    elite_json.write_bytes(b"old elite")
    assert not ExportEliteForcesAction().run(
        empty_ctx,
        SimpleNamespace(custom_action_param=json.dumps({"output_path": str(elite_json)})),
    ).success
    assert elite_json.read_bytes() == b"old elite"
    finished_elite_ctx = SimpleNamespace(get_hit_count=lambda name: int(name == "WC4_ScanEliteFinish"))
    assert ExportEliteForcesAction().run(
        finished_elite_ctx,
        SimpleNamespace(custom_action_param=json.dumps({"output_path": str(elite_json)})),
    ).success
    assert json.loads(elite_json.read_text(encoding="utf-8"))["unlocked_count"] == 0
