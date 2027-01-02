"""Verify MaaFramework C++ Resource loading and PI v2 interface.json integrity."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from agent.custom.box_export import (
    build_account_box_payload,
    parse_topbar_from_image,
    render_account_box_markdown,
)
from agent.custom.elite_export import build_elite_forces_payload, load_elite_catalog
from agent.custom.generals_export import build_owned_generals_payload, load_roster
from agent.registry import CUSTOM_ACTIONS, CUSTOM_RECOGNITIONS
from tools.bluestacks import parse_bluestacks_ports
from tools.package_release import build_pc_interface
from tools.run_cli import load_wc4_resource

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def zh_resource():
    """Load the full zh_cn MaaFramework Resource bundle once per test module."""
    return load_wc4_resource(locale="zh_cn")


def _zero_delay_override(
    resource: Any,
    extra: dict[str, dict[str, Any]] | None = None,
    *,
    prefixes: tuple[str, ...] = ("WC4_",),
) -> dict[str, dict[str, Any]]:
    """Zero out pre_delay / post_delay / rate_limit on matching nodes for fast in-memory mock tests."""
    merged: dict[str, dict[str, Any]] = {}
    for node in resource.node_list:
        if any(node.startswith(p) for p in prefixes):
            merged[node] = {
                "pre_delay": 0,
                "post_delay": 0,
                "rate_limit": 0,
                "post_wait_freezes": {"time": 0},
            }
    if extra:
        for k, v in extra.items():
            if k in merged:
                merged[k] = {**merged[k], **v}
            else:
                merged[k] = dict(v)
    return merged


def test_resource_bundle_and_custom_handlers_load(zh_resource) -> None:
    resource = zh_resource
    nodes = set(resource.node_list)

    expected_entries = {
        "WC4_StartUp",
        "WC4_DailyRoutine",
        "WC4_InvasionAuto",
        "WC4_ScanOwnedGenerals",
        "WC4_ScanEliteForces",
        "WC4_ScanAccountBox",
        "WC4_BattleProbe",
        "WC4_ResetCamera",
        "WC4_Conquest1943Cuba",
        "WC4_CubaSkipLoop",
        "WC4_NavAbortInBattle",
        "WC4_NavTapTitleStart",
        "WC4_NavDismissRewardPopup",
        "WC4_NavCloseRecruitModal",
        "WC4_NavCancelConfirmDialog",
        "WC4_NavCloseGenericModal",
        "WC4_NavExitDeployScreen",
        "WC4_NavClickExitRed",
    }
    assert expected_entries.issubset(nodes)

    # Ensure every custom recognition/action referenced by Pipeline exists in registry.
    for node_name in nodes:
        data = resource.get_node_data(node_name)
        assert data is not None
        reco_param = data.get("recognition", {})
        if isinstance(reco_param, dict) and reco_param.get("type") == "Custom":
            custom_name = reco_param.get("param", {}).get("custom_recognition")
            assert custom_name in CUSTOM_RECOGNITIONS

        act_param = data.get("action", {})
        if isinstance(act_param, dict) and act_param.get("type") == "Custom":
            custom_name = act_param.get("param", {}).get("custom_action")
            assert custom_name in CUSTOM_ACTIONS

    # Guard against MaaFramework parser gotcha: 'inverse' inside And/Or sub-items is silently ignored.
    pipe_dir = PROJECT_ROOT / "assets" / "resource" / "base" / "pipeline"
    for pfile in sorted(pipe_dir.glob("*.json")):
        raw = json.loads(pfile.read_text(encoding="utf-8"))
        for node_name, node_cfg in raw.items():
            for group_key in ("all_of", "any_of"):
                for sub in node_cfg.get(group_key, []):
                    if isinstance(sub, dict):
                        assert "inverse" not in sub, (
                            f"{pfile.name}:{node_name} has invalid 'inverse' inside {group_key}"
                        )


def test_cuba_1943_templates_exist() -> None:
    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"
    required_templates = [
        "startup/title_start.png",
        "startup/title_start_text.png",
        "lobby/btn_conquest.png",
        "lobby/btn_scenario.png",
        "lobby/btn_hq.png",
        "conquest/tab_challenge_unselected.png",
        "conquest/tab_challenge_selected.png",
        "conquest/year_1943.png",
        "conquest/year_1943_selected.png",
        "conquest/flag_cuba.png",
        "conquest/label_cuba.png",
        "conquest/prompt_overwrite_save.png",
        "common/btn_confirm.png",
        "common/btn_confirm_wide.png",
        "common/btn_close.png",
        "common/btn_cancel_blue.png",
        "common/btn_deploy_close.png",
        "common/btn_exit_red.png",
        "battle/btn_next_turn.png",
        "battle/btn_pause.png",
        "battle/btn_ai_speedup.png",
        "battle/banner_victory.png",
        "battle/banner_victory_crown.png",
        "battle/banner_failure.png",
    ]
    for rel in required_templates:
        assert (img_root / rel).exists(), f"Missing captured template: {rel}"


def test_daily_routine_templates_exist() -> None:
    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"
    required_templates = [
        "lobby/btn_domination.png",
        "domination/icon_shop.png",
        "domination/icon_troops.png",
        "domination/tab_elite_units.png",
        "domination/tab_elite_units_selected.png",
        "domination/btn_free.png",
        "domination/title_wonder_reward.png",
        "domination/title_task_reward.png",
        "domination/timer_done.png",
        "domination/icon_clock.png",
        "domination/btn_auto_recommend.png",
        "domination/btn_dispatch.png",
        "domination/banner_elite_pass.png",
        "domination/icon_achievements.png",
        "domination/icon_war_pass.png",
        "domination/title_achievements.png",
        "domination/title_war_pass.png",
        "elite_pass/tab_rewards.png",
        "elite_pass/tab_rewards_selected.png",
        "elite_pass/tab_daily_challenge.png",
        "elite_pass/tab_daily_challenge_selected.png",
        "elite_pass/tab_elite_challenge.png",
        "elite_pass/tab_elite_challenge_selected.png",
        "elite_pass/badge_silver_track.png",
        "elite_pass/title_extra_reward.png",
        "conquest/icon_conquest_pass.png",
        "conquest/title_conquest_pass.png",
        "conquest/tab_pass_rewards.png",
        "conquest/tab_pass_rewards_selected.png",
        "common/btn_close.png",
        "common/btn_exit_red.png",
    ]
    for rel in required_templates:
        assert (img_root / rel).exists(), f"Missing daily routine template: {rel}"


def test_invasion_and_generals_templates_exist() -> None:
    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"
    required_invasion = [
        "invasion/icon_invasion.png",
        "invasion/title_invasion.png",
        "invasion/btn_deploy_reset.png",
        "invasion/btn_battle_start.png",
        "invasion/btn_next_unit.png",
        "invasion/btn_assign_general.png",
        "invasion/btn_general_confirm.png",
        "invasion/hex_navy_empty.png",
        "domination/title_troops.png",
        "domination/btn_hq_bottom.png",
        "hq/title_recruit.png",
        "hq/badge_owned_check.png",
        "hq/btn_recruit_generals.png",
        "battle/btn_auto_off.png",
        "battle/btn_ai_speedup.png",
        "generals/roster.json",
    ]
    for rel in required_invasion:
        assert (img_root / rel).exists(), f"Missing invasion template: {rel}"

    roster = json.loads((img_root / "generals" / "roster.json").read_text(encoding="utf-8"))
    assert len(roster) == 103
    for entry in roster:
        tpl_path = img_root / entry["template"]
        assert tpl_path.exists(), f"Missing general portrait: {entry['template']}"
        assert tpl_path.stat().st_size > 1000, f"Empty general portrait: {entry['template']}"


def test_en_us_overlay_loads() -> None:
    resource = load_wc4_resource(locale="en_us")
    assert "WC4_TapToStart" in set(resource.node_list)


def test_interface_json_entries_match_pipeline(zh_resource) -> None:
    resource = zh_resource
    nodes = set(resource.node_list)

    for rel in ("assets/interface.json", "android/pi_assets/interface.json"):
        interface_data = json.loads((PROJECT_ROOT / rel).read_text(encoding="utf-8"))
        assert interface_data["interface_version"] == 2
        assert interface_data["name"] == "MaaWC4"

        options = interface_data.get("option", {})
        for task in interface_data["task"]:
            assert task["entry"] in nodes, f"{rel}: Missing task entry in pipeline: {task['entry']}"
            for opt_name in task.get("option", []):
                assert opt_name in options, f"{rel}: Task {task['name']!r} references missing option {opt_name!r}"

        for opt_name, opt_cfg in options.items():
            for override_node in opt_cfg.get("pipeline_override", {}).keys():
                assert override_node in nodes, (
                    f"{rel}: Option {opt_name!r} overrides unknown node {override_node!r}"
                )
            for case in opt_cfg.get("cases", []):
                for override_node in case.get("pipeline_override", {}).keys():
                    assert override_node in nodes, (
                        f"{rel}: Option {opt_name!r} case {case['name']!r} overrides unknown node {override_node!r}"
                    )
                for child_opt in case.get("option", []):
                    assert child_opt in options, (
                        f"{rel}: Option {opt_name!r} case {case['name']!r} references missing child option {child_opt!r}"
                    )


def test_cuba_conquest_loop_count_max_hit(zh_resource) -> None:
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    class _DummyController(CustomController):
        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "dummy-cuba-loop"

        def screencap(self) -> np.ndarray:
            return np.zeros((720, 1280, 3), dtype=np.uint8)

        def click(self, x: int, y: int) -> bool:
            return True

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_up(self, contact: int) -> bool:
            return True

    resource = zh_resource
    ctrl = _DummyController()
    assert ctrl.post_connection().wait().succeeded
    tasker = Tasker()
    assert tasker.bind(resource, ctrl)

    # Short-circuit round body directly to WC4_CubaRoundComplete so we verify exact round counts & round-number logs.
    stub_round = _zero_delay_override(
        resource,
        {
            "WC4_CubaRoundBody": {"next": ["WC4_CubaRoundComplete"]},
        },
        prefixes=("WC4_Cuba", "WC4_Conquest"),
    )

    # Default (1 round)
    job1 = tasker.post_task("WC4_Conquest1943Cuba", stub_round).wait()
    assert job1.succeeded
    names1 = [n.name for n in job1.get().nodes]
    assert names1.count("WC4_CubaRoundComplete") == 1
    assert "WC4_CubaLogStart1" in names1
    assert "WC4_CubaLogDone1" in names1
    assert names1[-1] == "WC4_CubaLoopDone"

    # Custom 3 rounds
    override3 = _zero_delay_override(
        resource,
        {
            "WC4_CubaEnterRound": {"max_hit": 3},
            "WC4_CubaRoundBody": {"next": ["WC4_CubaRoundComplete"]},
        },
        prefixes=("WC4_Cuba", "WC4_Conquest"),
    )
    job3 = tasker.post_task("WC4_Conquest1943Cuba", override3).wait()
    assert job3.succeeded
    names3 = [n.name for n in job3.get().nodes]
    assert names3.count("WC4_CubaRoundComplete") == 3
    for idx in (1, 2, 3):
        assert f"WC4_CubaLogStart{idx}" in names3
        assert f"WC4_CubaLogDone{idx}" in names3
    assert "WC4_CubaLogStart4" not in names3
    assert names3[-1] == "WC4_CubaLoopDone"

    # >50 rounds fallback (52 rounds -> 1..50 exact + 2x More)
    override52 = _zero_delay_override(
        resource,
        {
            "WC4_CubaEnterRound": {"max_hit": 52},
            "WC4_CubaRoundBody": {"next": ["WC4_CubaRoundComplete"]},
        },
        prefixes=("WC4_Cuba", "WC4_Conquest"),
    )
    job52 = tasker.post_task("WC4_Conquest1943Cuba", override52).wait()
    assert job52.succeeded
    names52 = [n.name for n in job52.get().nodes]
    assert names52.count("WC4_CubaRoundComplete") == 52
    assert "WC4_CubaLogStart50" in names52
    assert names52.count("WC4_CubaLogStartMore") == 2
    assert names52.count("WC4_CubaLogDoneMore") == 2
    assert names52[-1] == "WC4_CubaLoopDone"


def test_parse_bluestacks_conf_ports(tmp_path: Path) -> None:
    conf = tmp_path / "bluestacks.conf"
    conf.write_text(
        '\n'.join(
            [
                'bst.instance.Pie64.status.adb_port="5555"',
                'bst.instance.Pie64_1.status.adb_port="5565"',
                'bst.instance.Nougat32.status.adb_port="0"',
            ]
        ),
        encoding="utf-8",
    )
    ports = parse_bluestacks_ports(conf)
    assert ports == [("Pie64", 5555), ("Pie64_1", 5565)]


def test_owned_generals_export_payload() -> None:
    roster = load_roster()
    assert len(roster) == 103
    payload = build_owned_generals_payload({"manstein", "konev", "yamaguchi", "terauchi"}, roster)
    assert payload["total_catalog"] == 103
    assert payload["owned_count"] == 4
    assert set(payload["by_tier"]["gold"]) == {"曼施坦因", "科涅夫", "山口多闻"}
    assert payload["by_tier"]["bronze"] == ["寺内寿一"]
    assert payload["by_role"]["tank"] == ["曼施坦因"]
    assert set(payload["by_role"]["artillery"]) == {"科涅夫", "寺内寿一"}
    assert payload["by_role"]["navy"] == ["山口多闻"]


def test_elite_forces_templates_and_export_payload() -> None:
    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"
    required = [
        "elite/tab_elite_bottom.png",
        "elite/btn_exchange_shop.png",
        "elite/btn_close_detail.png",
        "elite/badge_lv.png",
        "elite/catalog.json",
    ]
    for cat in ("infantry", "armor", "artillery", "navy", "air"):
        required.append(f"elite/tab_{cat}.png")
        required.append(f"elite/tab_{cat}_selected.png")
    for lvl in range(1, 13):
        required.append(f"elite/digits/lv_{lvl}.png")
    for lvl in (1, 2, 3):
        required.append(f"elite/digits/lv_{lvl}_real.png")
    for rel in required:
        assert (img_root / rel).exists(), f"Missing elite template: {rel}"

    catalog = load_elite_catalog()
    assert len(catalog) == 47
    for entry in catalog:
        tpl_path = img_root / entry["template"]
        assert tpl_path.exists(), f"Missing elite unit header: {entry['template']}"

    payload = build_elite_forces_payload(
        {"combat_medic": 3, "rpg_rocketeer": 2, "leopard2": 3, "spitfire": 2},
        catalog,
    )
    assert payload["total_catalog"] == 47
    assert payload["unlocked_count"] == 4
    assert payload["locked_count"] == 43
    assert len(payload["units"]) == 47
    assert len(payload["by_category"]["infantry"]) == 2
    assert payload["by_category"]["armor"] == [{"id": "leopard2", "name": "豹2主战坦克", "level": 3}]
    assert payload["by_category"]["air"] == [{"id": "spitfire", "name": "喷火战斗机", "level": 2}]
    medic = next(u for u in payload["units"] if u["id"] == "combat_medic")
    assert medic["unlocked"] is True and medic["level"] == 3
    king_tiger = next(u for u in payload["units"] if u["id"] == "king_tiger")
    assert king_tiger["unlocked"] is False and king_tiger["level"] == 0


def test_invasion_defeat_retry_state_machine(zh_resource) -> None:
    """Verify Auto-Invasion defeat recovery via real MaaFramework C++ Tasker:
    - Fail 1st attempt -> replenish -> retry once -> win -> reset to Attempt1 -> AllDone
    - Fail 1st attempt -> replenish -> retry once -> fail 2nd attempt -> replenish -> DefeatStop
    - Option '失败后直接停止' -> 0 retries -> DefeatStop
    """
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"

    def _imread(rel: str) -> np.ndarray:
        return cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)

    def _make_canvas(*placements: tuple[str, int, int]) -> np.ndarray:
        canvas = np.zeros((720, 1280, 3), dtype=np.uint8)
        for rel, x, y in placements:
            tpl = _imread(rel)
            h, w = tpl.shape[:2]
            canvas[y : y + h, x : x + w] = tpl
        return canvas

    frame_dom_with_inv = _make_canvas(
        ("domination/icon_troops.png", 960, 12),
        ("invasion/icon_invasion.png", 1045, 420),
    )
    frame_dom_empty = _make_canvas(("domination/icon_troops.png", 960, 12))
    frame_victory = _make_canvas(("battle/banner_victory.png", 360, 80))
    frame_mid_battle_crown = _make_canvas(
        ("battle/banner_victory_crown.png", 220, 240),
        ("battle/btn_pause.png", 1200, 10),
    )
    frame_defeat = np.full((720, 1280, 3), 24, dtype=np.uint8)

    class _SimController(CustomController):
        def __init__(
            self,
            outcomes: list[str],
            *,
            hidden_below_scroll: bool = False,
            mid_battle_crown_ticks: int = 0,
        ) -> None:
            super().__init__()
            self.outcomes = list(outcomes)
            self.hidden_below_scroll = hidden_below_scroll
            self.mid_battle_crown_ticks = mid_battle_crown_ticks
            self._crown_left = 0
            self._pending_outcome = ""
            self.state = "dom_empty" if hidden_below_scroll else "dom_inv"
            self.swipes = 0
            self._down_y = 0

        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-invasion-defeat"

        def screencap(self) -> np.ndarray:
            if self.state == "mid_crown":
                if self._crown_left > 0:
                    self._crown_left -= 1
                    return frame_mid_battle_crown
                self.state = self._pending_outcome
            if self.state == "dom_inv":
                return frame_dom_with_inv
            if self.state == "dom_empty":
                return frame_dom_empty
            if self.state == "victory":
                return frame_victory
            if self.state == "defeat":
                return frame_defeat
            return frame_dom_empty

        def click(self, x: int, y: int) -> bool:
            # Clicking invasion icon enters battle and immediately resolves to next scripted outcome
            if self.state == "dom_inv" and x >= 1000:
                outcome = self.outcomes.pop(0) if self.outcomes else "victory"
                if self.mid_battle_crown_ticks > 0:
                    self._crown_left = self.mid_battle_crown_ticks
                    self._pending_outcome = outcome
                    self.state = "mid_crown"
                else:
                    self.state = outcome
            elif self.state == "victory":
                self.state = "dom_inv" if self.outcomes else "dom_empty"
            elif self.state == "defeat":
                self.state = "dom_empty" if self.hidden_below_scroll else "dom_inv"
            return True

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            self._down_y = y
            self._down_x = x
            self._moved = False
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            if abs(y - self._down_y) > 80:
                self._moved = True
            return True

        def touch_up(self, contact: int) -> bool:
            if getattr(self, "_moved", False):
                self.swipes += 1
                if self.state == "dom_empty" and self.outcomes:
                    self.state = "dom_inv"
            else:
                self.click(getattr(self, "_down_x", 0), self._down_y)
            return True

    resource = zh_resource

    # Fast-forward battle entry & zero delays while keeping real Attempt1/Attempt2/BattleLoop/Defeat logic intact.
    base_override = _zero_delay_override(
        resource,
        {
            "WC4_InvasionFindInDomination": {
                "next": ["WC4_InvasionBattleLoop"],
            },
            "WC4_InvasionPostBattleReplenish": {"next": ["WC4_InvasionRoundDone"]},
            "WC4_InvasionDefeatRetryReplenish": {"next": ["WC4_InvasionAttempt2"]},
            "WC4_InvasionDefeatStopReplenish": {"next": ["WC4_InvasionDefeatStop"]},
            "WC4_InvasionDomScroll1_A1": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll2_A1": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll3_A1": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll1_A2": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll2_A2": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll3_A2": {"duration": 50, "end_hold": 0},
        },
        prefixes=("WC4_Invasion", "WC4_Nav"),
    )

    # Case A: Lose once -> Retry -> Win -> AllDone
    ctrl_a = _SimController(["defeat", "victory"])
    assert ctrl_a.post_connection().wait().succeeded
    tasker_a = Tasker()
    assert tasker_a.bind(resource, ctrl_a)
    job_a = tasker_a.post_task("WC4_InvasionAuto", base_override).wait()
    assert job_a.succeeded
    names_a = [n.name for n in job_a.get().nodes]
    assert "WC4_InvasionDefeatFirst" in names_a
    assert "WC4_InvasionAttempt2" in names_a
    assert "WC4_InvasionVictoryAfterRetry" in names_a
    assert "WC4_InvasionDefeatStop" not in names_a
    assert names_a[-1] == "WC4_InvasionAllDone"

    # Case B: Lose once -> Retry -> Lose again -> Stop cleanly (strictly 1 retry, no infinite loop)
    ctrl_b = _SimController(["defeat", "defeat", "defeat"])
    assert ctrl_b.post_connection().wait().succeeded
    tasker_b = Tasker()
    assert tasker_b.bind(resource, ctrl_b)
    job_b = tasker_b.post_task("WC4_InvasionAuto", base_override).wait()
    assert job_b.succeeded
    names_b = [n.name for n in job_b.get().nodes]
    assert names_b.count("WC4_InvasionFindInDomination") == 2
    assert "WC4_InvasionDefeatFirst" in names_b
    assert "WC4_InvasionAttempt2" in names_b
    assert "WC4_InvasionDefeatRetryExhausted" in names_b
    assert names_b[-1] == "WC4_InvasionDefeatStop"

    # Case C: Option '失败后直接停止' -> 0 retries -> DefeatStop immediately
    iface = json.loads((PROJECT_ROOT / "assets" / "interface.json").read_text(encoding="utf-8"))
    stop_case = next(
        c for c in iface["option"]["入侵失败处理"]["cases"] if c["name"] == "失败后直接停止"
    )
    override_c = {**base_override, **stop_case["pipeline_override"]}
    ctrl_c = _SimController(["defeat", "defeat"])
    assert ctrl_c.post_connection().wait().succeeded
    tasker_c = Tasker()
    assert tasker_c.bind(resource, ctrl_c)
    job_c = tasker_c.post_task("WC4_InvasionAuto", override_c).wait()
    assert job_c.succeeded
    names_c = [n.name for n in job_c.get().nodes]
    assert names_c.count("WC4_InvasionFindInDomination") == 1
    assert "WC4_InvasionAttempt2" not in names_c
    assert names_c[-1] == "WC4_InvasionDefeatStop"

    # Case D: Invasion hidden below fold (not visible on Page 0) -> scrolls right sidebar,
    # fails once -> scrolls again in Attempt2 -> retries & wins -> scrolls 3x empty -> AllDone!
    ctrl_d = _SimController(["defeat", "victory"], hidden_below_scroll=True)
    assert ctrl_d.post_connection().wait().succeeded
    tasker_d = Tasker()
    assert tasker_d.bind(resource, ctrl_d)
    job_d = tasker_d.post_task("WC4_InvasionAuto", base_override).wait()
    assert job_d.succeeded
    names_d = [n.name for n in job_d.get().nodes]
    assert "WC4_InvasionDomScroll1_A1" in names_d
    assert "WC4_InvasionDefeatFirst" in names_d
    assert "WC4_InvasionDomScroll1_A2" in names_d
    assert "WC4_InvasionVictoryAfterRetry" in names_d
    assert "WC4_InvasionDomScroll3_A1" in names_d
    assert names_d[-1] == "WC4_InvasionAllDone"

    # Case E: Regression for mid-battle turn/objective golden crown (banner_victory_crown + btn_pause):
    # Must NEVER false-trigger Victory, and when both attempts end in Defeat it must stop after strictly 1 retry!
    ctrl_e = _SimController(["defeat", "defeat", "defeat"], mid_battle_crown_ticks=3)
    assert ctrl_e.post_connection().wait().succeeded
    tasker_e = Tasker()
    assert tasker_e.bind(resource, ctrl_e)
    job_e = tasker_e.post_task("WC4_InvasionAuto", base_override).wait()
    assert job_e.succeeded
    names_e = [n.name for n in job_e.get().nodes]
    assert "WC4_InvasionStillInBattle" in names_e
    assert "WC4_InvasionVictory" not in names_e
    assert "WC4_InvasionVictoryAfterRetry" not in names_e
    assert names_e.count("WC4_InvasionFindInDomination") == 2
    assert names_e[-1] == "WC4_InvasionDefeatStop"


def test_account_box_templates_pipeline_and_export(tmp_path: Path, zh_resource) -> None:
    """Verify HQ level digits, Account Box payload/Markdown rendering, and PC interface sync."""
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"
    assert (img_root / "hq" / "badge_hq_lv.png").exists()
    for d in "0123456789":
        assert (img_root / "hq" / "digits" / f"d_{d}.png").exists()
        assert (img_root / "hq" / "digits" / f"big_{d}.png").exists()

    # Build a synthetic HQ main screen with badge_hq_lv + Lv43 + btn_recruit_generals + tab_elite_bottom
    canvas = np.zeros((720, 1280, 3), dtype=np.uint8)

    def _paste(rel: str, x: int, y: int) -> None:
        tpl = cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)
        h, w = tpl.shape[:2]
        canvas[y : y + h, x : x + w] = tpl

    _paste("hq/badge_hq_lv.png", 558, 15)
    _paste("hq/digits/d_4.png", 633, 17)
    _paste("hq/digits/d_3.png", 644, 17)
    _paste("hq/btn_recruit_generals.png", 10, 100)
    _paste("elite/tab_elite_bottom.png", 10, 620)

    parsed_top = parse_topbar_from_image(canvas)
    assert parsed_top["hq_level"] == 43

    class _BoxController(CustomController):
        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-account-box"

        def screencap(self) -> np.ndarray:
            return canvas

        def click(self, x: int, y: int) -> bool:
            return True

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_up(self, contact: int) -> bool:
            return True

    resource = zh_resource
    ctrl = _BoxController()
    assert ctrl.post_connection().wait().succeeded
    tasker = Tasker()
    assert tasker.bind(resource, ctrl)

    out_json = tmp_path / "account_box.json"
    override = _zero_delay_override(
        resource,
        {
            "WC4_ScanBoxStartGenerals": {
                "next": [],
            },
            "WC4_ScanBoxStartElite": {
                "next": [],
            },
            "WC4_ScanBoxExportJson": {
                "custom_action_param": {"output_path": str(out_json)},
            },
        },
        prefixes=("WC4_ScanBox", "WC4_ScanAccountBox"),
    )
    job = tasker.post_task("WC4_ScanAccountBox", override).wait()
    assert job.succeeded
    names = [n.name for n in job.get().nodes]
    assert "WC4_ScanBoxHqD1_4" in names
    assert "WC4_ScanBoxHqD2_3" in names
    assert "WC4_ScanBoxStartGenerals" in names
    assert "WC4_ScanBoxStartElite" in names
    assert out_json.exists()
    assert out_json.with_suffix(".md").exists()

    exported = json.loads(out_json.read_text(encoding="utf-8"))
    assert exported["account"]["hq_level"] == 43
    assert exported["generals"]["total_catalog"] == 103
    assert exported["elite_forces"]["total_catalog"] == 47

    # Also test full payload & Markdown rendering with populated generals + elite forces + resources
    roster = load_roster()
    catalog = load_elite_catalog()
    rich = build_account_box_payload(
        {"manstein", "guderian", "konev", "yamaguchi"},
        roster,
        {"leopard2": 3, "combat_medic": 3, "spitfire": 2},
        catalog,
        hq_level=43,
        resources={"gold": 60270, "medals": 686, "industry": 50652, "energy": 50263, "tech": 93},
    )
    md = render_account_box_markdown(rich)
    assert "Lv.43" in md
    assert "60,270" in md
    assert "曼施坦因" in md
    assert "豹2主战坦克 Lv.3" in md

    # Verify PC release interface builder stays synchronized with assets/interface.json
    pc_iface = build_pc_interface("0.2.18")
    pc_task_entries = {t["entry"] for t in pc_iface["task"]}
    assert "WC4_ScanAccountBox" in pc_task_entries
    assert "入侵失败处理" in pc_iface["option"]
    assert "Box扫描后返回主界面" in pc_iface["option"]


def test_universal_any_screen_navigation_recovery(zh_resource) -> None:
    """Verify common_nav.json multi-screen recovery & safety guards across all tasks via C++ Tasker."""
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"

    def _imread(rel: str) -> np.ndarray:
        return cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)

    def _canvas(*placements: tuple[str, int, int], fill_rect: tuple[int, int, int, int, tuple[int, int, int]] | None = None) -> np.ndarray:
        canvas = np.zeros((720, 1280, 3), dtype=np.uint8)
        if fill_rect is not None:
            x, y, w, h, bgr = fill_rect
            canvas[y : y + h, x : x + w] = bgr
        for rel, x, y in placements:
            tpl = _imread(rel)
            th, tw = tpl.shape[:2]
            canvas[y : y + th, x : x + tw] = tpl
        return canvas

    # Synthetic frames mirroring real WC4 screens (including modal mask bleed-through!)
    frame_title = _canvas(("startup/title_start.png", 530, 345))
    frame_lobby = _canvas(
        ("lobby/btn_conquest.png", 670, 224),
        ("lobby/btn_domination.png", 214, 464),
        ("lobby/btn_hq.png", 559, 464),
    )
    frame_dom = _canvas(
        ("domination/icon_troops.png", 956, 10),
        ("domination/btn_hq_bottom.png", 8, 635),
        ("common/btn_exit_red.png", 1148, 656),
    )
    # HQ with bottom blue-gray pixels that previously fooled old ColorMatch WC4_AlreadyInChallengeMode!
    frame_hq = _canvas(
        ("hq/btn_recruit_generals.png", 6, 102),
        ("elite/tab_elite_bottom.png", 12, 628),
        ("common/btn_exit_red.png", 1148, 656),
        fill_rect=(620, 665, 460, 42, (110, 82, 50)),  # BGR for RGB(50,82,110)
    )
    # Recruit modal open OVER HQ (bleeds btn_recruit_generals + tab_elite_bottom + EXIT!)
    frame_recruit_modal = _canvas(
        ("hq/title_recruit.png", 600, 34),
        ("hq/btn_recruit_generals.png", 6, 102),
        ("elite/tab_elite_bottom.png", 12, 628),
        ("common/btn_exit_red.png", 1148, 656),
    )
    # Elite Forces overview & Elite Detail modal (bleeds tab_infantry + tab_air + EXIT!)
    frame_elite = _canvas(
        ("elite/tab_infantry_selected.png", 32, 132),
        ("elite/tab_air.png", 32, 520),
        ("common/btn_exit_red.png", 1148, 656),
    )
    frame_elite_detail = _canvas(
        ("elite/btn_close_detail.png", 204, 122),
        ("elite/tab_infantry.png", 32, 132),
        ("elite/tab_air.png", 32, 520),
        ("common/btn_exit_red.png", 1148, 656),
    )
    # Pre-battle deploy screen (no EXIT, top-right white X + bottom reset icon)
    frame_deploy = _canvas(
        ("invasion/btn_deploy_reset.png", 954, 650),
        ("common/btn_deploy_close.png", 1212, 22),
    )
    # Generic confirmation dialog with blue cancel X over Conquest screen
    frame_confirm_blue = _canvas(
        ("common/btn_cancel_blue.png", 712, 494),
        ("common/btn_exit_red.png", 1148, 656),
    )
    # Conquest Challenge tab selected (highlighted blue) + 1943 card visible
    frame_conquest_challenge = _canvas(
        ("conquest/tab_challenge_selected.png", 690, 666),
        ("conquest/year_1943.png", 1040, 110),
        ("common/btn_exit_red.png", 1148, 656),
        fill_rect=(620, 665, 460, 42, (110, 82, 50)),
    )
    # Pause menu inside active battle (has BOTH btn_pause and btn_close!)
    frame_battle_pause = _canvas(
        ("battle/btn_pause.png", 1202, 10),
        ("common/btn_close.png", 164, 81),
    )

    class _SeqController(CustomController):
        def __init__(self, frames: list[np.ndarray]) -> None:
            super().__init__()
            self.frames = list(frames)
            self.idx = 0
            self.clicks: list[tuple[int, int]] = []

        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-common-nav"

        def screencap(self) -> np.ndarray:
            return self.frames[min(self.idx, len(self.frames) - 1)]

        def click(self, x: int, y: int) -> bool:
            self.clicks.append((x, y))
            if self.idx < len(self.frames) - 1:
                self.idx += 1
            return True

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            self._dx, self._dy = x, y
            self._moved = False
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            if abs(y - getattr(self, "_dy", y)) > 40 or abs(x - getattr(self, "_dx", x)) > 40:
                self._moved = True
            return True

        def touch_up(self, contact: int) -> bool:
            if getattr(self, "_moved", False):
                return True
            return self.click(getattr(self, "_dx", 0), getattr(self, "_dy", 0))

    resource = zh_resource
    fast_nav = _zero_delay_override(
        resource,
        prefixes=("WC4_Nav", "WC4_Daily", "WC4_Enter", "WC4_Scan", "WC4_Conquest", "WC4_Cuba", "WC4_Already", "WC4_Select", "WC4_Invasion"),
    )

    # 1. DailyRoutine starting from Title -> EliteDetail -> Elite -> HQ -> Lobby -> Domination
    ctrl1 = _SeqController([frame_title, frame_elite_detail, frame_elite, frame_hq, frame_lobby, frame_dom])
    assert ctrl1.post_connection().wait().succeeded
    t1 = Tasker()
    assert t1.bind(resource, ctrl1)
    j1 = t1.post_task(
        "WC4_DailyRoutine",
        {
            **fast_nav,
            "WC4_EnterDomination": {"post_delay": 0},
            "WC4_DailyDominationStart": {"post_delay": 0, "next": []},
        },
    ).wait()
    assert j1.succeeded
    n1 = [n.name for n in j1.get().nodes]
    assert "WC4_NavTapTitleStart" in n1
    assert "WC4_NavCloseGenericModal" in n1
    assert n1.count("WC4_NavClickExitRed") == 2
    assert "WC4_EnterDomination" in n1
    assert n1[-1] == "WC4_DailyDominationStart"

    # 2. ScanEliteForces starting from Recruit Modal over HQ (must close Recruit FIRST, not bleed-through click!)
    ctrl2 = _SeqController([frame_recruit_modal, frame_hq, frame_elite])
    assert ctrl2.post_connection().wait().succeeded
    t2 = Tasker()
    assert t2.bind(resource, ctrl2)
    j2 = t2.post_task(
        "WC4_ScanEliteForces",
        {
            **fast_nav,
            "WC4_ScanEliteOpenFromHQ": {"post_delay": 0},
            "WC4_ScanEliteAnchor": {"post_delay": 0, "next": []},
        },
    ).wait()
    assert j2.succeeded
    n2 = [n.name for n in j2.get().nodes]
    assert n2.index("WC4_NavCloseRecruitModal") < n2.index("WC4_ScanEliteOpenFromHQ")
    assert n2[-1] == "WC4_ScanEliteAnchor"

    # 3. ScanOwnedGenerals starting from Deploy screen -> Domination -> HQ -> Recruit
    ctrl3 = _SeqController([frame_deploy, frame_dom, frame_hq, frame_recruit_modal])
    assert ctrl3.post_connection().wait().succeeded
    t3 = Tasker()
    assert t3.bind(resource, ctrl3)
    j3 = t3.post_task(
        "WC4_ScanOwnedGenerals",
        {
            **fast_nav,
            "WC4_ScanGenEnterHQFromDomination": {"post_delay": 0},
            "WC4_ScanGenOpenRecruitFromHQ": {"post_delay": 0},
            "WC4_ScanGenAnchorRecruit": {"post_delay": 0, "next": []},
        },
    ).wait()
    assert j3.succeeded
    n3 = [n.name for n in j3.get().nodes]
    assert "WC4_NavExitDeployScreen" in n3
    assert "WC4_ScanGenEnterHQFromDomination" in n3
    assert "WC4_ScanGenOpenRecruitFromHQ" in n3
    assert n3[-1] == "WC4_ScanGenAnchorRecruit"

    # 4. Cuba 1943 starting from blue-gray HQ + generic blue cancel dialog -> must NOT false-hit AlreadyInChallengeMode!
    ctrl4 = _SeqController([frame_confirm_blue, frame_hq, frame_lobby, frame_conquest_challenge])
    assert ctrl4.post_connection().wait().succeeded
    t4 = Tasker()
    assert t4.bind(resource, ctrl4)
    j4 = t4.post_task(
        "WC4_Conquest1943Cuba",
        {
            **fast_nav,
            "WC4_EnterConquest": {"post_delay": 0},
            "WC4_SelectYear1943": {"action": "DoNothing", "post_delay": 0, "next": []},
        },
    ).wait()
    assert j4.succeeded
    n4 = [n.name for n in j4.get().nodes]
    assert "WC4_NavCancelConfirmDialog" in n4
    assert "WC4_NavClickExitRed" in n4
    assert "WC4_EnterConquest" in n4
    assert n4.index("WC4_NavClickExitRed") < n4.index("WC4_AlreadyInChallengeMode")
    assert n4[-1] == "WC4_SelectYear1943"

    # 5. Auto-Invasion starting from Recruit modal -> HQ -> Lobby -> Domination (no invasion -> AllDone)
    ctrl5 = _SeqController([frame_recruit_modal, frame_hq, frame_lobby, frame_dom])
    assert ctrl5.post_connection().wait().succeeded
    t5 = Tasker()
    assert t5.bind(resource, ctrl5)
    j5 = t5.post_task(
        "WC4_InvasionAuto",
        {
            **fast_nav,
            "WC4_InvasionEnterDomination": {"post_delay": 0},
            "WC4_InvasionDomScroll1_A1": {"duration": 50, "end_hold": 0, "post_delay": 0},
            "WC4_InvasionDomScroll2_A1": {"duration": 50, "end_hold": 0, "post_delay": 0},
            "WC4_InvasionDomScroll3_A1": {"duration": 50, "end_hold": 0, "post_delay": 0},
        },
    ).wait()
    assert j5.succeeded
    n5 = [n.name for n in j5.get().nodes]
    assert "WC4_NavCloseRecruitModal" in n5
    assert "WC4_NavClickExitRed" in n5
    assert "WC4_InvasionEnterDomination" in n5
    assert n5[-1] == "WC4_InvasionAllDone"

    # 6. Non-battle tasks must safely abort (0 clicks!) when started inside active battle / pause menu
    for entry in (
        "WC4_DailyRoutine",
        "WC4_ScanOwnedGenerals",
        "WC4_ScanEliteForces",
        "WC4_ScanAccountBox",
    ):
        ctrl_b = _SeqController([frame_battle_pause])
        assert ctrl_b.post_connection().wait().succeeded
        tb = Tasker()
        assert tb.bind(resource, ctrl_b)
        jb = tb.post_task(entry, fast_nav).wait()
        assert jb.succeeded
        nb = [n.name for n in jb.get().nodes]
        assert nb[-1] == "WC4_NavAbortInBattle", f"{entry} did not safely abort in battle: {nb}"
        assert ctrl_b.clicks == [], f"{entry} clicked inside battle: {ctrl_b.clicks}"


def test_cuba_conquest_failure_continues_loop(zh_resource) -> None:
    """Verify 1943 Cuba Conquest handles FAILURE banner & no-HUD defeat fallback and keeps looping."""
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"

    def _imread(rel: str) -> np.ndarray:
        return cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)

    def _canvas(*placements: tuple[str, int, int]) -> np.ndarray:
        canvas = np.zeros((720, 1280, 3), dtype=np.uint8)
        for rel, x, y in placements:
            tpl = _imread(rel)
            th, tw = tpl.shape[:2]
            canvas[y : y + th, x : x + tw] = tpl
        return canvas

    frame_in_battle_ai = _canvas(("battle/btn_pause.png", 1202, 10))
    frame_failure_banner = _canvas(("battle/banner_failure.png", 314, 320))
    frame_defeat_stats_blank = np.full((720, 1280, 3), 24, dtype=np.uint8)
    frame_victory = _canvas(("battle/banner_victory.png", 360, 80))
    frame_conquest_exit = _canvas(("common/btn_exit_red.png", 1148, 656))

    # 3-round scripted sequence:
    #   Round 1: AI turn (btn_pause visible, 2 ticks) -> FAILURE banner -> blank stats card -> Conquest EXIT
    #   Round 2: No-HUD fallback defeat screen (no btn_pause) -> Conquest EXIT
    #   Round 3: VICTORY banner -> Conquest EXIT
    class _MultiRoundCubaCtrl(CustomController):
        def __init__(self) -> None:
            super().__init__()
            self.round_idx = 0
            self.stage = "ai_wait"
            self.ai_ticks = 2

        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-cuba-multi-round"

        def screencap(self) -> np.ndarray:
            if self.stage == "ai_wait":
                self.ai_ticks -= 1
                if self.ai_ticks <= 0:
                    self.stage = "failure_banner"
                return frame_in_battle_ai
            if self.stage == "failure_banner":
                return frame_failure_banner
            if self.stage == "failure_stats":
                return frame_defeat_stats_blank
            if self.stage == "fallback_defeat":
                return frame_defeat_stats_blank
            if self.stage == "victory":
                return frame_victory
            return frame_conquest_exit

        def click(self, x: int, y: int) -> bool:
            if self.stage == "failure_banner":
                self.stage = "failure_stats"
            elif self.stage == "failure_stats":
                self.stage = "conquest_exit"
            elif self.stage == "fallback_defeat":
                self.stage = "conquest_exit"
            elif self.stage == "victory":
                self.stage = "conquest_exit"
            elif self.stage == "conquest_exit":
                # Clicking "Start next round" transitions to next scripted round's battle state
                self.round_idx += 1
                if self.round_idx == 1:
                    self.stage = "fallback_defeat"
                elif self.round_idx == 2:
                    self.stage = "victory"
            return True

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            self._dx, self._dy = x, y
            return True

        def touch_up(self, contact: int) -> bool:
            return self.click(getattr(self, "_dx", 0), getattr(self, "_dy", 0))

    resource = zh_resource
    ctrl2 = _MultiRoundCubaCtrl()
    assert ctrl2.post_connection().wait().succeeded
    tasker2 = Tasker()
    assert tasker2.bind(resource, ctrl2)

    override = _zero_delay_override(
        resource,
        {
            "WC4_CubaEnterRound": {"max_hit": 3},
            # RoundBody simulates entering battle (clicking conquest map starts next round)
            "WC4_CubaRoundBody": {
                "action": "Click",
                "target": [100, 100, 10, 10],
                "next": ["WC4_CubaSkipLoop"],
            },
        },
        prefixes=("WC4_Cuba", "WC4_Conquest", "WC4_Nav"),
    )
    job = tasker2.post_task("WC4_Conquest1943Cuba", override).wait()
    assert job.succeeded
    names = [n.name for n in job.get().nodes]
    assert "WC4_CubaStillInBattle" in names
    assert "WC4_CubaFailureBanner" in names
    assert "WC4_CubaPostFailureTap1" in names
    assert "WC4_CubaFallbackTapSettlement" in names
    assert "WC4_CubaVictoryBanner" in names
    assert names.count("WC4_CubaRoundComplete") == 3
    assert "WC4_CubaLogStart3" in names
    assert "WC4_CubaLogDone3" in names
    assert names[-1] == "WC4_CubaLoopDone"


def test_export_fallback_scripts_avoid_self_match_and_relative_cwd() -> None:
    """Ensure Android & Windows export fallback scripts avoid CommandAction self-match and bad cwd."""
    import re

    pipeline_dir = PROJECT_ROOT / "assets" / "resource" / "base" / "pipeline"
    cases = [
        ("scan_generals.json", "WC4_ScanGenExportAndroidJson", "WC4_ScanGenExportWinJson", "WC4_ScanGenAnchorRecruit", "export_owned_generals.ps1"),
        ("scan_elite_forces.json", "WC4_ScanEliteExportAndroidJson", "WC4_ScanEliteExportWinJson", "WC4_ScanEliteAnchor", "export_elite_forces.ps1"),
        ("scan_account_box.json", "WC4_ScanBoxExportAndroidJson", "WC4_ScanBoxExportWinJson", "WC4_ScanBoxStartMarker", "export_account_box.ps1"),
    ]
    for fname, android_node, win_node, marker, ps1_name in cases:
        data = json.loads((pipeline_dir / fname).read_text(encoding="utf-8"))

        # Android shell fallback must anchor on node-done line and exclude CommandAction self-log
        sh_cmd = data[android_node]["args"][-1]
        expected_pat = f'PipelineTask node done.*"name":"{marker}"'
        assert expected_pat in sh_cmd, f"{android_node} missing strict marker pattern"
        assert "grep -v 'CommandAction'" in sh_cmd, f"{android_node} missing CommandAction exclusion"
        poisoned = [
            f'[INF][PipelineTask.cpp] PipelineTask node done [result={{"name":"{marker}"}}]',
            f'[INF][CommandAction.cpp] PipelineTask node done "name":"{marker}"',
        ]
        rx = re.compile(expected_pat)
        matched = [i for i, ln in enumerate(poisoned) if rx.search(ln) and "CommandAction" not in ln]
        assert matched == [0], f"{android_node} regex self-matched poisoned log: {matched}"

        # Windows PowerShell fallback must invoke external UTF-8 BOM script via {RESOURCE_DIR}
        win_args = data[win_node]["args"]
        assert "-File" in win_args
        assert f"{{RESOURCE_DIR}}/../base/scripts/{ps1_name}" in win_args
        assert "{RESOURCE_DIR}" in win_args
        ps1_path = PROJECT_ROOT / "assets" / "resource" / "base" / "scripts" / ps1_name
        assert ps1_path.exists(), f"Missing script: {ps1_path}"
        raw = ps1_path.read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf"), f"{ps1_name} must be saved as UTF-8 with BOM for PS 5.1"
        text = raw.decode("utf-8-sig")
        assert marker in text
        assert "CommandAction" in text
        assert "exit 1" in text

        # Missing log must fail loudly rather than writing empty output
        assert 'maafw.log not found' in sh_cmd and 'exit 1' in sh_cmd
        if ps1_name in {"export_elite_forces.ps1", "export_account_box.ps1"}:
            assert "sed -En" in sh_cmd, f"{android_node} must use POSIX ERE (sed -En)"
            assert r"\|" not in sh_cmd, f"{android_node} must not use non-POSIX BRE alternation"
            assert "awk" not in sh_cmd, f"{android_node} must not rely on awk (absent on Toybox Android)"
            assert 'PREV_U=' in sh_cmd and 'sort -u' in sh_cmd, f"{android_node} must dedup elite units in pure sh"

    # All PowerShell scripts (including _common.ps1 & export_general_details.ps1) must carry UTF-8 BOM for PS 5.1
    scripts_dir = PROJECT_ROOT / "assets" / "resource" / "base" / "scripts"
    ps1_files = sorted(scripts_dir.glob("*.ps1"))
    assert len(ps1_files) >= 5
    for ps1_file in ps1_files:
        assert ps1_file.read_bytes().startswith(b"\xef\xbb\xbf"), (
            f"{ps1_file.name} must be saved as UTF-8 with BOM for Windows PowerShell 5.1"
        )


def test_find_bluestacks_adb_prefers_env_var(tmp_path: Path, monkeypatch) -> None:
    """MAAWC4_ADB_PATH must take precedence over hard-coded default BlueStacks paths."""
    from tools.bluestacks import find_bluestacks_adb

    fake_adb = tmp_path / "custom-adb.exe"
    fake_adb.write_text("", encoding="utf-8")
    monkeypatch.setenv("MAAWC4_ADB_PATH", str(fake_adb))
    assert find_bluestacks_adb() == fake_adb


def test_single_source_interface_configs_match() -> None:
    """PC and Android interface configs must be derived consistently from assets/interface.json."""
    from tools.package_release import build_android_interface

    src = json.loads((PROJECT_ROOT / "assets" / "interface.json").read_text(encoding="utf-8"))
    ver = src["version"]
    pc = build_pc_interface(ver)
    android = build_android_interface(ver)
    committed_android = json.loads(
        (PROJECT_ROOT / "android" / "pi_assets" / "interface.json").read_text(encoding="utf-8")
    )

    assert android == committed_android, "Run: python tools/package_release.py --sync-android-interface"
    assert pc["option"] == android["option"]
    assert "WC4_BattleProbe" not in {t["entry"] for t in pc["task"]}
    assert "WC4_BattleProbe" not in {t["entry"] for t in android["task"]}
    assert "扫描将领实际技能与星级" in src["option"]
    assert "扫描将领实际技能与星级" in pc["option"]
    assert "扫描将领实际技能与星级" in android["option"]
    assert pc["option"]["跳过回合节奏"]["cases"][0]["pipeline_override"]["WC4_CubaConfirmPopup"]["post_delay"] == 550


def test_scan_general_details_pipeline_matches_generator() -> None:
    from tools.build_detail_pipeline import build_pipeline

    committed = json.loads(
        (PROJECT_ROOT / "assets" / "resource" / "base" / "pipeline" / "scan_general_details.json").read_text(
            encoding="utf-8"
        )
    )
    assert committed == build_pipeline(), "Run: python tools/build_detail_pipeline.py"
    assert "WC4_GD_Anchor" not in committed
    assert committed["WC4_GD_Close"]["target"] == "WC4_GD_Start"


def test_version_numbers_stay_synchronized() -> None:
    import re

    from tools.package_release import DEFAULT_VERSION

    pyproject_text = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', pyproject_text, flags=re.M)
    assert m is not None, "version not found in pyproject.toml"
    pyproject_ver = m.group(1)

    assets_ver = json.loads((PROJECT_ROOT / "assets" / "interface.json").read_text(encoding="utf-8"))["version"]
    android_ver = json.loads(
        (PROJECT_ROOT / "android" / "pi_assets" / "interface.json").read_text(encoding="utf-8")
    )["version"]

    assert pyproject_ver == assets_ver == android_ver == DEFAULT_VERSION, (
        f"Version mismatch: pyproject={pyproject_ver}, assets={assets_ver}, "
        f"android={android_ver}, package_release={DEFAULT_VERSION}"
    )


def test_powershell_export_scripts_end_to_end(tmp_path: Path) -> None:
    """Run all 4 Windows PowerShell export scripts against a synthetic log (including CommandAction noise)."""
    import shutil
    import subprocess

    ps_exe = shutil.which("powershell.exe") or shutil.which("pwsh")
    if not ps_exe:
        return

    # Mirror standalone release layout: <tmp>/resource/base/{scripts,image/...} + <tmp>/debug/maafw.log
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
    log_lines = [
        # Poisoned earlier run that must be ignored
        '[2026-12-29 00:00:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]',
        '[2026-12-29 00:00:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD1_1"}]',
        '[2026-12-29 00:00:03][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_manstein"}]',
        # Latest Box run
        '[2026-12-30 10:00:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]',
        '[2026-12-30 10:00:01][INF][CommandAction.cpp] PipelineTask node done [{"name":"WC4_ScanGen_manstein"}]',
        '[2026-12-30 10:00:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD2_9"}]',  # before D1: must be ignored
        '[2026-12-30 10:00:03][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD1_4"}]',
        '[2026-12-30 10:00:03][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD2_5"}]',
        '[2026-12-30 10:00:05][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGenAnchorRecruit"}]',
        '[2026-12-30 10:00:06][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_guderian"}]',
        '[2026-12-30 10:00:10][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Entry"}]',
        '[2026-12-30 10:00:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Start"}]',
        '[2026-12-30 10:00:11][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_FaceT1_guderian"}]',
        '[2026-12-30 10:00:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Star_armor_6"}]',
        '[2026-12-30 10:00:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S1_Present"}]',
        '[2026-12-30 10:00:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S1_SkB_armored_assault"}]',
        '[2026-12-30 10:00:12][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S1_Lv_5"}]',
        '[2026-12-30 10:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Present"}]',
        '[2026-12-30 10:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Custom"}]',
        '[2026-12-30 10:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_SkR_inspiration"}]',
        '[2026-12-30 10:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Boost"}]',
        '[2026-12-30 10:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Upg"}]',
        '[2026-12-30 10:00:13][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_S2_Lv_5"}]',
        '[2026-12-30 10:00:14][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_GD_Done"}]',
        '[2026-12-30 10:00:20][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanEliteAnchor"}]',
        '[2026-12-30 10:00:21][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_leopard2_LvUnknown"}]',
        '[2026-12-30 10:00:22][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_leopard2_Lv3"}]',
        '[2026-12-30 10:00:23][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_leopard2_Lv99"}]',
    ]
    log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    def run_script(script_name, res_arg=None, cwd=None):
        return subprocess.run(
            [
                ps_exe,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(res_base / "scripts" / script_name),
                str(res_base if res_arg is None else res_arg),
            ],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    for script_name in (
        "export_owned_generals.ps1",
        "export_general_details.ps1",
        "export_elite_forces.ps1",
        "export_account_box.ps1",
    ):
        proc = run_script(script_name)
        assert proc.returncode == 0, f"{script_name} failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"

    owned = json.loads((tmp_path / "owned_generals.json").read_text(encoding="utf-8"))
    assert owned["owned_count"] == 1
    assert owned["actual_details_count"] == 1
    assert owned["generals"][0]["id"] == "guderian"
    assert owned["generals"][0]["actual_stars"]["armor"]["current"] == 6
    assert len(owned["generals"][0]["actual_skills"]) == 2

    elite = json.loads((tmp_path / "elite_forces.json").read_text(encoding="utf-8"))
    assert elite["unlocked_count"] == 1
    assert elite["unlocked_units"][0]["id"] == "leopard2"
    assert elite["unlocked_units"][0]["level"] == 3

    box = json.loads((tmp_path / "account_box.json").read_text(encoding="utf-8"))
    assert box["account"]["hq_level"] == 45
    assert box["summary"]["owned_generals"] == 1
    assert box["actual_details_count"] == 1
    box_gen = box["generals"]["list"][0]
    assert box_gen["id"] == "guderian"
    assert box_gen["actual_stars"]["armor"]["current"] == 6
    assert box_gen["actual_skills"][0]["name_cn"] == "装甲突袭"
    assert box_gen["actual_skills"][1]["upgradeable"] is True

    md = (tmp_path / "account_box.md").read_text(encoding="utf-8")
    assert "### 将领星级与技能明细（含实机扫描）" in md
    assert "装甲突袭 Lv.5(满级)" in md
    # Medal-boosted Lv.5 that is still upgradeable must NOT be marked 满级
    assert "振奋 Lv.5(红/加成)" in md
    assert "振奋 Lv.5(红/加成/满级)" not in md

    # Relative ResDir argument (e.g. 'resource/base') must resolve cleanly without crashing Split-Path.
    rel_proc = run_script("export_account_box.ps1", res_arg="resource/base", cwd=str(tmp_path))
    assert rel_proc.returncode == 0, f"Relative ResDir failed:\nSTDOUT:{rel_proc.stdout}\nSTDERR:{rel_proc.stderr}"
    box = json.loads((tmp_path / "account_box.json").read_text(encoding="utf-8"))
    md = (tmp_path / "account_box.md").read_text(encoding="utf-8")

    # Missing merge target and a newer standalone scan must not report Box success.
    (tmp_path / "owned_generals.json").unlink()
    assert run_script("export_general_details.ps1").returncode != 0
    with log_path.open("a", encoding="utf-8") as f:
        f.write('PipelineTask node done [{"name":"WC4_ScanOwnedGenerals"}]\n')
        f.write('PipelineTask node done [{"name":"WC4_ScanGenAnchorRecruit"}]\n')
        f.write('PipelineTask node done [{"name":"WC4_ScanGen_manstein"}]\n')
    assert run_script("export_account_box.ps1").returncode != 0
    log_path.write_text("no scans here", encoding="utf-8")
    assert run_script("export_account_box.ps1").returncode != 0
    assert json.loads((tmp_path / "account_box.json").read_text(encoding="utf-8")) == box
    assert (tmp_path / "account_box.md").read_text(encoding="utf-8") == md


def test_default_pipeline_and_pi_v2_group_preset_checkbox(zh_resource) -> None:
    """Verify default_pipeline.json, PI v2 group/preset/checkbox schema, and Daily checkbox merge semantics."""
    default_pipe = PROJECT_ROOT / "assets" / "resource" / "base" / "default_pipeline.json"
    assert default_pipe.exists()
    default_cfg = json.loads(default_pipe.read_text(encoding="utf-8"))
    assert default_cfg["Default"]["rate_limit"] == 500
    assert default_cfg["TemplateMatch"]["threshold"] == pytest.approx(0.78)

    # A node without explicit rate_limit must inherit 500ms from default_pipeline.json
    node_data = zh_resource.get_node_data("WC4_EnterDomination")
    assert node_data is not None
    assert node_data["rate_limit"] == 500

    # Validate group, preset, and checkbox definitions across source, PC, and Android interfaces
    src_iface = json.loads((PROJECT_ROOT / "assets" / "interface.json").read_text(encoding="utf-8"))
    pc_iface = build_pc_interface(src_iface["version"])
    android_iface = json.loads(
        (PROJECT_ROOT / "android" / "pi_assets" / "interface.json").read_text(encoding="utf-8")
    )

    nodes = set(zh_resource.node_list)
    for label, iface in (("assets", src_iface), ("pc", pc_iface), ("android", android_iface)):
        group_names = {g["name"] for g in iface.get("group", [])}
        assert {"farm", "daily", "box"}.issubset(group_names), f"{label}: missing expected groups"

        tasks_by_name = {t["name"]: t for t in iface["task"]}
        options = iface["option"]

        for task in iface["task"]:
            for gname in task.get("group", []):
                assert gname in group_names, f"{label}: task {task['name']!r} references unknown group {gname!r}"
            for ov_node in task.get("pipeline_override", {}).keys():
                assert ov_node in nodes, f"{label}: task {task['name']!r} overrides unknown node {ov_node!r}"

        presets = iface.get("preset", [])
        assert len(presets) >= 4, f"{label}: expected built-in presets"
        for preset in presets:
            assert preset.get("name") and preset.get("label")
            assert preset.get("task"), f"{label}: preset {preset['name']!r} has no tasks"
            for pt in preset["task"]:
                tname = pt["name"]
                assert tname in tasks_by_name, f"{label}: preset {preset['name']!r} references unknown task {tname!r}"
                allowed_opts = set(tasks_by_name[tname].get("option", []))
                for opt_name, opt_val in pt.get("option", {}).items():
                    assert opt_name in allowed_opts, (
                        f"{label}: preset {preset['name']!r} sets option {opt_name!r} not on task {tname!r}"
                    )
                    opt_def = options[opt_name]
                    case_names = {c["name"] for c in opt_def.get("cases", [])}
                    if opt_def.get("type") == "checkbox":
                        assert isinstance(opt_val, list)
                        assert set(opt_val).issubset(case_names)
                    elif opt_def.get("type", "select") in ("select", "switch"):
                        assert opt_val in case_names

        # Verify Daily checkbox option & task.pipeline_override merge order (task base -> checkbox selected cases)
        daily_task = tasks_by_name["日常收菜"]
        assert "日常额外领奖" in daily_task["option"]
        cb = options["日常额外领奖"]
        assert cb["type"] == "checkbox"
        cb_cases = {c["name"]: c["pipeline_override"] for c in cb["cases"]}
        assert set(cb["default_case"]) == {
            "商店免费每日礼包",
            "每日任务与精英战令",
            "成就奖励",
            "战争与挑战征服通行证",
        }

        # Unchecking all 4 boxes keeps task-level skip overrides
        merged_none = dict(daily_task["pipeline_override"])
        assert merged_none["WC4_DailyShopStep"]["next"] == ["WC4_DailySlot1"]
        assert merged_none["WC4_DailyElitePassStep"]["next"] == ["WC4_DailyAchievementsStep"]
        assert merged_none["WC4_DailyAchievementsStep"]["next"] == ["WC4_DailyConquestPassStep"]
        assert merged_none["WC4_DailyConquestPassStep"]["next"] == ["WC4_DailyFinish"]

        # Checking a subset enables ONLY those steps while leaving unchecked steps skipped
        merged_sub = dict(daily_task["pipeline_override"])
        for chosen in ("商店免费每日礼包", "成就奖励"):
            merged_sub.update(cb_cases[chosen])
        assert "WC4_DailyOpenShop" in merged_sub["WC4_DailyShopStep"]["next"]
        assert "WC4_DailyOpenElitePass" not in merged_sub["WC4_DailyElitePassStep"]["next"]
        assert "WC4_DailyOpenAchievements" in merged_sub["WC4_DailyAchievementsStep"]["next"]
        assert "WC4_DailyOpenWarPass" not in merged_sub["WC4_DailyConquestPassStep"]["next"]


def test_cuba_and_invasion_on_error_crash_recovery(zh_resource) -> None:
    """Verify real C++ Tasker on_error self-healing when the game crashes to a blank home screen."""
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"

    def _imread(rel: str) -> np.ndarray:
        return cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)

    def _canvas(*placements: tuple[str, int, int]) -> np.ndarray:
        canvas = np.zeros((720, 1280, 3), dtype=np.uint8)
        for rel, x, y in placements:
            tpl = _imread(rel)
            h, w = tpl.shape[:2]
            canvas[y : y + h, x : x + w] = tpl
        return canvas

    frame_blank = np.full((720, 1280, 3), 16, dtype=np.uint8)
    frame_conquest_done = _canvas(("common/btn_exit_red.png", 1148, 656))
    frame_dom_empty = _canvas(("domination/icon_troops.png", 960, 12))

    class _CrashController(CustomController):
        def __init__(self, recover_on_start: int | None, recovered_frame: np.ndarray) -> None:
            super().__init__()
            self.recover_on_start = recover_on_start
            self.recovered_frame = recovered_frame
            self.start_apps: list[str] = []
            self.recovered = False

        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-crash-recovery"

        def screencap(self) -> np.ndarray:
            return self.recovered_frame if self.recovered else frame_blank

        def start_app(self, intent: str) -> bool:
            self.start_apps.append(intent)
            if self.recover_on_start is not None and len(self.start_apps) >= self.recover_on_start:
                self.recovered = True
            return True

        def click(self, x: int, y: int) -> bool:
            return True

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_up(self, contact: int) -> bool:
            return True

    # 1. Cuba 1943: blank screen -> timeout -> StartApp recovers -> resumes & finishes round
    cuba_override = _zero_delay_override(
        zh_resource,
        {
            "WC4_CubaRoundBody": {"timeout": 100},
            "WC4_CubaPostFailureVerify": {"timeout": 100},
            "WC4_CubaSkipLoop": {"timeout": 100},
            "WC4_CubaFinishedBackToConquest": {"next": ["WC4_CubaRoundComplete"]},
            "WC4_CubaAlreadyInBattle": {"next": ["WC4_CubaRoundComplete"]},
            "WC4_NavClickExitRed": {"next": ["WC4_CubaRoundComplete"]},
        },
        prefixes=("WC4_Cuba", "WC4_Conquest", "WC4_Nav"),
    )
    # Use a recovery frame with VICTORY banner so WC4_CubaRoundBody resumes directly into finish
    frame_victory = _canvas(("battle/banner_victory.png", 360, 80))
    cuba_override["WC4_CubaVictoryBanner"] = {"pre_delay": 0, "post_delay": 0, "next": ["WC4_CubaRoundComplete"]}

    ctrl_cuba_ok = _CrashController(recover_on_start=1, recovered_frame=frame_victory)
    assert ctrl_cuba_ok.post_connection().wait().succeeded
    t1 = Tasker()
    assert t1.bind(zh_resource, ctrl_cuba_ok)
    job1 = t1.post_task("WC4_Conquest1943Cuba", cuba_override).wait()
    assert job1.succeeded
    names1 = [n.name for n in job1.get().nodes]
    assert "WC4_CubaRecoverFromError" in names1
    assert ctrl_cuba_ok.start_apps == ["com.easytech.wc4.android"]
    assert names1[-1] == "WC4_CubaLoopDone"

    # 2. Cuba 1943: permanently dead app -> recovers strictly 3 times then stops at WC4_CubaRecoverExhausted
    ctrl_cuba_dead = _CrashController(recover_on_start=None, recovered_frame=frame_conquest_done)
    assert ctrl_cuba_dead.post_connection().wait().succeeded
    t2 = Tasker()
    assert t2.bind(zh_resource, ctrl_cuba_dead)
    job2 = t2.post_task("WC4_Conquest1943Cuba", cuba_override).wait()
    assert job2.succeeded
    names2 = [n.name for n in job2.get().nodes]
    assert names2.count("WC4_CubaRecoverFromError") == 3
    assert len(ctrl_cuba_dead.start_apps) == 3
    assert names2[-1] == "WC4_CubaRecoverExhausted"

    # 3. Auto-Invasion: stuck on blank home screen -> bounded 4 taps -> WaitDom times out -> StartApp recovers -> AllDone
    inv_override = _zero_delay_override(
        zh_resource,
        {
            "WC4_InvasionPostDefeatRetry": {"timeout": 100},
            "WC4_InvasionDefeatRetryWaitDom": {"timeout": 100},
            "WC4_InvasionDomScroll1_A1": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll2_A1": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll3_A1": {"duration": 50, "end_hold": 0},
        },
        prefixes=("WC4_Invasion", "WC4_Nav"),
    )
    ctrl_inv_ok = _CrashController(recover_on_start=1, recovered_frame=frame_dom_empty)
    assert ctrl_inv_ok.post_connection().wait().succeeded
    t3 = Tasker()
    assert t3.bind(zh_resource, ctrl_inv_ok)
    job3 = t3.post_task("WC4_InvasionAuto", inv_override).wait()
    assert job3.succeeded
    names3 = [n.name for n in job3.get().nodes]
    assert "WC4_InvasionDefeatRetryWaitDom" in names3
    assert "WC4_InvasionRecoverFromError" in names3
    assert ctrl_inv_ok.start_apps == ["com.easytech.wc4.android"]
    assert names3[-1] == "WC4_InvasionAllDone"

    # 4. Auto-Invasion: permanently dead app -> recovers strictly 3 times then stops at WC4_InvasionRecoverExhausted
    ctrl_inv_dead = _CrashController(recover_on_start=None, recovered_frame=frame_dom_empty)
    assert ctrl_inv_dead.post_connection().wait().succeeded
    t4 = Tasker()
    assert t4.bind(zh_resource, ctrl_inv_dead)
    job4 = t4.post_task("WC4_InvasionAuto", inv_override).wait()
    assert job4.succeeded
    names4 = [n.name for n in job4.get().nodes]
    assert names4.count("WC4_InvasionRecoverFromError") == 3
    assert len(ctrl_inv_dead.start_apps) == 3
    assert names4[-1] == "WC4_InvasionRecoverExhausted"


def test_green_mask_wait_freezes_and_announcements(zh_resource) -> None:
    """Verify green_mask templates, post_wait_freezes transitions, announcements, and issue templates."""
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"
    for rel in ("conquest/flag_cuba.png", "battle/btn_ai_speedup.png"):
        img = cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)
        assert img is not None
        pure_green = (img[:, :, 0] == 0) & (img[:, :, 1] == 255) & (img[:, :, 2] == 0)
        assert int(pure_green.sum()) >= 200, f"{rel} missing expected green_mask pixels"

    for node_name in (
        "WC4_ClickCubaFlag",
        "WC4_NudgeCubaUpFromBottom",
        "WC4_CubaSpeedupAi",
        "WC4_InvasionSpeedupAi",
    ):
        data = zh_resource.get_node_data(node_name)
        assert data is not None
        assert data["recognition"]["param"]["green_mask"] is True, f"{node_name} missing green_mask=True"

    # Real C++ TemplateMatch with green_mask must recognize flag_cuba.png even over random noisy background
    flag = cv2.imdecode(
        np.fromfile(str(img_root / "conquest" / "flag_cuba.png"), dtype=np.uint8), cv2.IMREAD_COLOR
    )
    fh, fw = flag.shape[:2]
    fg_mask = ~((flag[:, :, 0] == 0) & (flag[:, :, 1] == 255) & (flag[:, :, 2] == 0))
    canvas = np.random.RandomState(1943).randint(0, 255, (720, 1280, 3), dtype=np.uint8)
    canvas[260 : 260 + fh, 420 : 420 + fw][fg_mask] = flag[fg_mask]

    class _FlagController(CustomController):
        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-green-mask-flag"

        def screencap(self) -> np.ndarray:
            return canvas

        def click(self, x: int, y: int) -> bool:
            return True

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_up(self, contact: int) -> bool:
            return True

    ctrl = _FlagController()
    assert ctrl.post_connection().wait().succeeded
    tasker = Tasker()
    assert tasker.bind(zh_resource, ctrl)
    detail = tasker.post_task(
        "WC4_ClickCubaFlag",
        {"WC4_ClickCubaFlag": {"pre_delay": 0, "post_delay": 0, "next": []}},
    ).wait().get()
    assert detail is not None and detail.nodes
    assert detail.nodes[0].recognition.hit is True
    assert detail.nodes[0].recognition.best_result.score >= 0.99

    # Key menu/scene transitions must configure post_wait_freezes
    for wf_node in (
        "WC4_EnterConquest",
        "WC4_EnterDomination",
        "WC4_InvasionConfirmStart",
        "WC4_NavClickExitRed",
        "WC4_ScanBoxEnterHQFromLobby",
    ):
        data = zh_resource.get_node_data(wf_node)
        assert data is not None
        assert data["post_wait_freezes"]["time"] >= 300, f"{wf_node} missing post_wait_freezes"

    # Built-in announcement and GitHub Issue templates must exist
    announcement = PROJECT_ROOT / "assets" / "resource" / "announcement" / "使用说明与避坑指南.md"
    assert announcement.is_file() and len(announcement.read_text(encoding="utf-8").strip()) > 100
    bug_tpl = PROJECT_ROOT / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml"
    assert bug_tpl.is_file() and "maafw.log" in bug_tpl.read_text(encoding="utf-8")


def test_i18n_languages_global_option_and_ocr_setup(tmp_path: Path, zh_resource) -> None:
    """Verify PI v2 languages ($key parity), global_option wiring, optional OCR node, and setup_ocr.py."""
    from tools.package_release import build_resource_interface
    from tools.setup_ocr import (
        REQUIRED_FILES,
        clean_ocr_dir,
        inspect_ocr_dir,
        install_ocr_models,
        ocr_model_urls,
    )

    zh_i18n = json.loads((PROJECT_ROOT / "assets" / "resource" / "i18n" / "zh_cn.json").read_text(encoding="utf-8"))
    en_i18n = json.loads((PROJECT_ROOT / "assets" / "resource" / "i18n" / "en_us.json").read_text(encoding="utf-8"))
    assert set(zh_i18n.keys()) == set(en_i18n.keys())
    assert all(isinstance(v, str) and v.strip() for v in zh_i18n.values())
    assert all(isinstance(v, str) and v.strip() for v in en_i18n.values())

    def _collect_dollar_keys(obj: Any, out: set[str]) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in {"label", "description", "doc", "pattern_msg"} and isinstance(v, str) and v.startswith("$"):
                    out.add(v[1:])
                else:
                    _collect_dollar_keys(v, out)
        elif isinstance(obj, list):
            for item in obj:
                _collect_dollar_keys(item, out)

    src_iface = json.loads((PROJECT_ROOT / "assets" / "interface.json").read_text(encoding="utf-8"))
    pc_iface = build_pc_interface(src_iface["version"])
    res_iface = build_resource_interface(src_iface["version"])
    android_iface = json.loads(
        (PROJECT_ROOT / "android" / "pi_assets" / "interface.json").read_text(encoding="utf-8")
    )

    all_referenced_keys: set[str] = set()
    nodes = set(zh_resource.node_list)
    for label, iface in (
        ("assets", src_iface),
        ("pc", pc_iface),
        ("resource", res_iface),
        ("android", android_iface),
    ):
        assert iface.get("languages") == {
            "zh_cn": "resource/i18n/zh_cn.json",
            "en_us": "resource/i18n/en_us.json",
        }, f"{label}: unexpected languages mapping"
        assert "全局切页节奏" in iface.get("global_option", []), f"{label}: missing global_option"
        assert "全局切页节奏" in iface["option"], f"{label}: missing global_option definition"
        for case in iface["option"]["全局切页节奏"]["cases"]:
            for ov_node in case.get("pipeline_override", {}).keys():
                assert ov_node in nodes, f"{label}: global_option overrides unknown node {ov_node!r}"

        keys: set[str] = set()
        _collect_dollar_keys(iface, keys)
        assert keys, f"{label}: expected $i18n keys"
        missing_zh = keys - set(zh_i18n.keys())
        missing_en = keys - set(en_i18n.keys())
        assert not missing_zh, f"{label}: missing zh_cn keys: {sorted(missing_zh)}"
        assert not missing_en, f"{label}: missing en_us keys: {sorted(missing_en)}"
        all_referenced_keys.update(keys)

    # Ensure translation files do not accumulate orphaned unused keys
    assert all_referenced_keys == set(zh_i18n.keys())

    # Optional OCR battle probe node must load cleanly even when model/ocr/ is not installed
    ocr_node = zh_resource.get_node_data("WC4_ProbeBattleTurnOcr")
    assert ocr_node is not None
    assert ocr_node["recognition"]["type"] == "OCR"

    # Verify tools/setup_ocr.py URL resolution, atomic file:// install, partial detection, and clean
    urls = ocr_model_urls("zh_cn")
    assert set(urls.keys()) == set(REQUIRED_FILES)
    assert all("MaaCommonAssets/main/OCR/ppocr_v4/zh_cn/" in u for u in urls.values())

    mirror_root = tmp_path / "mirror" / "zh_cn"
    mirror_root.mkdir(parents=True)
    for name in REQUIRED_FILES:
        (mirror_root / name).write_bytes(f"dummy-{name}".encode("utf-8"))

    dest_ocr = tmp_path / "bundle" / "model" / "ocr"
    assert inspect_ocr_dir(dest_ocr)["installed"] is False
    assert inspect_ocr_dir(dest_ocr)["partial"] is False

    digests = install_ocr_models(
        locale="zh_cn",
        ocr_dir=dest_ocr,
        base_url=(tmp_path / "mirror").as_uri(),
    )
    assert set(digests.keys()) == set(REQUIRED_FILES)
    assert inspect_ocr_dir(dest_ocr)["installed"] is True

    # Removing one file must flag partial, and clean_ocr_dir must remove both ocr/ and empty model/
    (dest_ocr / "rec.onnx").unlink()
    assert inspect_ocr_dir(dest_ocr)["partial"] is True
    assert clean_ocr_dir(dest_ocr) is True
    assert not dest_ocr.exists()
    assert not dest_ocr.parent.exists()

    # Failed download must NOT leave a partial directory behind
    (mirror_root / "keys.txt").unlink()
    with pytest.raises(Exception):
        install_ocr_models(locale="zh_cn", ocr_dir=dest_ocr, base_url=(tmp_path / "mirror").as_uri())
    assert not dest_ocr.exists()


def test_multi_emulator_discovery_and_controllers(tmp_path: Path, monkeypatch) -> None:
    """Verify multi-emulator classification, Toolkit all-emulator discovery, filtering, and PlayCover resource spec."""
    from types import SimpleNamespace

    from maa.define import MaaAdbInputMethodEnum
    import tools.emulator as emu
    from tools.package_release import build_resource_interface

    # 1. Classification across major emulators
    assert emu.detect_emulator_kind("MuMuPlayer12", Path("adb.exe"), "127.0.0.1:16384", {"extras": {"mumu": {"enable": True}}}) == "mumu"
    assert emu.detect_emulator_kind("LDPlayer9", Path("adb.exe"), "127.0.0.1:5555", {"extras": {"ld": {"enable": True}}}) == "ldplayer"
    assert emu.detect_emulator_kind("Android", Path(r"C:\Program Files\BlueStacks_nxt\HD-Adb.exe"), "127.0.0.1:5565", {}) == "bluestacks"
    assert emu.detect_emulator_kind("Android", Path("adb.exe"), "127.0.0.1:62001", {}) == "nox"
    assert emu.detect_emulator_kind("Android", Path("adb.exe"), "127.0.0.1:21503", {}) == "memu"
    assert emu.detect_emulator_kind("Pixel 8", Path("adb.exe"), "192.168.1.10:5555", {}) == "adb"

    # 2. discover_targets() without explicit_adb calls Toolkit.find_adb_devices() with NO args first
    # so MuMu & LDPlayer are discovered with EmulatorExtras even if BlueStacks is installed.
    fake_mumu_adb = tmp_path / "mumu_adb.exe"
    fake_ld_adb = tmp_path / "ld_adb.exe"
    fake_mumu_adb.write_bytes(b"")
    fake_ld_adb.write_bytes(b"")

    toolkit_calls: list[Any] = []

    def _fake_find(adb_path=None):
        toolkit_calls.append(adb_path)
        if adb_path is None:
            return [
                SimpleNamespace(
                    name="MuMuPlayer12",
                    adb_path=fake_mumu_adb,
                    address="127.0.0.1:16384",
                    screencap_methods=1,
                    input_methods=2,
                    config={"extras": {"mumu": {"enable": True}}},
                ),
                SimpleNamespace(
                    name="LDPlayer9",
                    adb_path=fake_ld_adb,
                    address="127.0.0.1:5555",
                    screencap_methods=1,
                    input_methods=2,
                    config={"extras": {"ld": {"enable": True}}},
                ),
            ]
        return []

    monkeypatch.setattr(emu.Toolkit, "find_adb_devices", staticmethod(_fake_find))
    monkeypatch.setattr(emu, "parse_bluestacks_ports", lambda conf_path=None: [])
    monkeypatch.setattr(emu, "EMULATOR_PROFILES", ())

    all_targets = emu.discover_targets(probe_local_ports=False)
    assert toolkit_calls == [None]
    assert [t.emulator for t in all_targets] == ["mumu", "ldplayer"]
    assert all_targets[0].extras_summary == "mumu"
    assert all_targets[1].extras_summary == "ld"

    only_mumu = emu.discover_targets(emulator="mumu", probe_local_ports=False)
    assert len(only_mumu) == 1 and only_mumu[0].address == "127.0.0.1:16384"

    # 3. Manual --address uses Default (fast MaaTouch/MiniTouch) instead of slow AdbShell
    manual = emu.discover_targets(
        explicit_adb=str(fake_mumu_adb),
        explicit_address="127.0.0.1:16384",
        probe_local_ports=False,
    )
    assert len(manual) == 1
    assert manual[0].emulator == "mumu"
    assert manual[0].input_methods == int(MaaAdbInputMethodEnum.Default)

    # 4. Cross-platform resource-only interface exposes both Adb and PlayCover; PC zip stays ADB-only
    pc_ctrls = [c["type"] for c in build_pc_interface("0.3.0")["controller"]]
    res_ctrls = [c["type"] for c in build_resource_interface("0.3.0")["controller"]]
    assert pc_ctrls == ["Adb"]
    assert res_ctrls == ["Adb", "PlayCover"]


def test_daily_green_task_scroll_and_general_shortage(zh_resource) -> None:
    """Verify multi-page green task scrolling, fractional scroll offsets, completed-on-scroll claim,
    general-shortage safe close-and-continue without infinite loops, and early-stop on red invasion."""
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"

    def _imread(rel: str) -> np.ndarray:
        return cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)

    tpl_troops = _imread("domination/icon_troops.png")
    tpl_clock = _imread("domination/icon_clock.png")
    tpl_done = _imread("domination/timer_done.png")
    tpl_inv = _imread("invasion/icon_invasion.png")
    tpl_rec = _imread("domination/btn_auto_recommend.png")
    tpl_disp = _imread("domination/btn_dispatch.png")
    tpl_close = _imread("common/btn_close.png")
    tpl_reward = _imread("domination/title_task_reward.png")

    def _paste(canvas: np.ndarray, tpl: np.ndarray, x: int, y: int) -> None:
        h, w = canvas.shape[:2]
        th, tw = tpl.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(w, x + tw), min(h, y + th)
        if x1 > x0 and y1 > y0:
            canvas[y0:y1, x0:x1] = tpl[y0 - y : y1 - y, x0 - x : x1 - x]

    class _SimDomSidebarCtrl(CustomController):
        """Simulates Domination right-side scrollable task list with arbitrary row states and scroll stride."""

        def __init__(
            self,
            items: list[dict[str, Any]],
            width: int = 1280,
            scroll_px: int = 370,
        ) -> None:
            super().__init__()
            # Each item: {"id": int, "kind": "green"|"invasion", "state": "idle"|"busy"|"done", "can_dispatch": bool}
            self.items = [dict(it) for it in items]
            self.width = width
            self.scroll_px = scroll_px
            self.scroll_y = 0
            self.ui_state = "dom"  # dom | modal | recommended | reward
            self.active_item_id: int | None = None
            self.dispatched_ids: list[int] = []
            self.closed_ids: list[int] = []
            self.claimed_ids: list[int] = []
            self.swipe_count = 0
            self._dx = 0
            self._dy = 0
            self._moved = False

        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return f"sim-daily-scroll-{self.width}"

        def _render_dom(self) -> np.ndarray:
            w = self.width
            canvas = np.full((720, w, 3), 24, dtype=np.uint8)
            _paste(canvas, tpl_troops, w - 318, 12)
            row_h = 106
            # Render sidebar viewport [0..640]
            sidebar = np.full((640, 250, 3), (52, 38, 28), dtype=np.uint8)
            for idx, it in enumerate(self.items):
                y0 = idx * row_h - self.scroll_y
                if y0 + row_h <= 0 or y0 >= 640:
                    continue
                if it["kind"] == "green":
                    # Green badge centered at x=53 (abs w-250+53 = w-197), y=y0+55, radius 34 (BGR green)
                    cy = y0 + 56
                    cv2.circle(sidebar, (53, cy), 34, (35, 195, 40), -1)
                    # White inner emblem so green pixel count matches real game (~2100 px)
                    cv2.circle(sidebar, (53, cy), 17, (235, 235, 235), -1)
                    if it["state"] in ("busy", "done"):
                        # Clock at relative (88, 36) from badge top-left (19, cy-34) -> (107, cy+2)
                        _paste(sidebar, tpl_clock, 107, cy + 2)
                    if it["state"] == "done":
                        _paste(sidebar, tpl_done, 155, cy + 12)
                elif it["kind"] == "invasion":
                    _paste(sidebar, tpl_inv, 20, y0 + 22)
            canvas[0:640, w - 250 : w] = sidebar
            return canvas

        def _render_modal(self, recommended: bool) -> np.ndarray:
            canvas = self._render_dom()
            cx = self.width // 2
            _paste(canvas, tpl_close, cx - 320, 120)
            _paste(canvas, tpl_disp if recommended else tpl_rec, cx - 72, 566)
            return canvas

        def _render_reward(self) -> np.ndarray:
            canvas = self._render_dom()
            cx = self.width // 2
            _paste(canvas, tpl_reward, cx - tpl_reward.shape[1] // 2, 290)
            return canvas

        def screencap(self) -> np.ndarray:
            if self.ui_state == "modal":
                return self._render_modal(recommended=False)
            if self.ui_state == "recommended":
                return self._render_modal(recommended=True)
            if self.ui_state == "reward":
                return self._render_reward()
            return self._render_dom()

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            self._dx, self._dy = x, y
            self._moved = False
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            if abs(y - self._dy) > 40 or abs(x - self._dx) > 40:
                self._moved = True
            return True

        def touch_up(self, contact: int) -> bool:
            if self._moved:
                self.swipe_count += 1
                max_scroll = max(0, len(self.items) * 106 - 640)
                self.scroll_y = min(max_scroll, self.scroll_y + self.scroll_px)
                return True
            return self.click(self._dx, self._dy)

        def click(self, x: int, y: int) -> bool:
            if self.ui_state == "reward":
                self.ui_state = "dom"
                return True
            if self.ui_state == "modal":
                if y > 520:
                    it = next((i for i in self.items if i["id"] == self.active_item_id), None)
                    if it and it.get("can_dispatch"):
                        self.ui_state = "recommended"
                    else:
                        # General shortage: button does NOT become red Dispatch
                        self.ui_state = "modal"
                    return True
                if y < 210:
                    if self.active_item_id is not None:
                        self.closed_ids.append(self.active_item_id)
                    self.active_item_id = None
                    self.ui_state = "dom"
                    return True
            if self.ui_state == "recommended":
                if y > 520:
                    it = next((i for i in self.items if i["id"] == self.active_item_id), None)
                    if it:
                        it["state"] = "busy"
                        self.dispatched_ids.append(it["id"])
                    self.active_item_id = None
                    self.ui_state = "dom"
                    return True
                if y < 210:
                    self.active_item_id = None
                    self.ui_state = "dom"
                    return True
            if self.ui_state == "dom" and x >= self.width - 250 and y < 640:
                row_idx = (y + self.scroll_y) // 106
                if 0 <= row_idx < len(self.items):
                    it = self.items[row_idx]
                    if it["kind"] == "green" and it["state"] == "done":
                        self.claimed_ids.append(it["id"])
                        self.items.pop(row_idx)
                        max_scroll = max(0, len(self.items) * 106 - 640)
                        self.scroll_y = min(self.scroll_y, max_scroll)
                        self.ui_state = "reward"
                    elif it["kind"] == "green":
                        self.active_item_id = it["id"]
                        self.ui_state = "modal"
                return True
            return True

    fast_daily = _zero_delay_override(
        zh_resource,
        extra={
            "WC4_DailyDomScroll1": {"duration": 50, "end_hold": 0, "post_delay": 0},
            "WC4_DailyDomScroll2": {"duration": 50, "end_hold": 0, "post_delay": 0},
            "WC4_DailyDomScroll3": {"duration": 50, "end_hold": 0, "post_delay": 0},
            "WC4_DailyElitePassStep": {"next": []},
        },
        prefixes=("WC4_Daily",),
    )

    # Case 1: 10 green tasks + 2 red invasions, fractional scroll (370px = 3.49 rows),
    # mixed running/idle/completed-on-scroll/general-shortage, on 16:9 (1280x720)
    items_multi = [
        {"id": 1, "kind": "green", "state": "busy", "can_dispatch": False},
        {"id": 2, "kind": "green", "state": "idle", "can_dispatch": True},
        {"id": 3, "kind": "green", "state": "idle", "can_dispatch": False},  # high-star shortage
        {"id": 4, "kind": "green", "state": "idle", "can_dispatch": True},
        {"id": 5, "kind": "green", "state": "busy", "can_dispatch": False},
        {"id": 6, "kind": "green", "state": "idle", "can_dispatch": False},  # shortage
        {"id": 7, "kind": "green", "state": "done", "can_dispatch": False},  # hidden 00:00:00 below page 1!
        {"id": 8, "kind": "green", "state": "idle", "can_dispatch": True},   # feasible lower-req task on page 2!
        {"id": 9, "kind": "green", "state": "idle", "can_dispatch": False},  # shortage
        {"id": 10, "kind": "green", "state": "idle", "can_dispatch": True},  # feasible on page 2/3!
        {"id": 11, "kind": "invasion", "state": "idle", "can_dispatch": False},
        {"id": 12, "kind": "invasion", "state": "idle", "can_dispatch": False},
    ]
    ctrl1 = _SimDomSidebarCtrl(items_multi, width=1280, scroll_px=370)
    assert ctrl1.post_connection().wait().succeeded
    t1 = Tasker()
    assert t1.bind(zh_resource, ctrl1)
    j1 = t1.post_task("WC4_DailySlot1", fast_daily).wait()
    assert j1.succeeded
    n1 = [n.name for n in j1.get().nodes]
    assert n1[-1] == "WC4_DailyElitePassStep"
    assert ctrl1.claimed_ids == [7]
    assert sorted(ctrl1.dispatched_ids) == [2, 4, 8, 10]
    assert set(ctrl1.closed_ids) >= {3, 6, 9}
    assert 1 <= ctrl1.swipe_count <= 2  # Early-stopped once red invasions scrolled into view!
    assert "WC4_DailyStopScrollOnInvasion" in n1

    # Case 2: <=4 green tasks + red invasions visible on Page 0 -> 0 swipes!
    items_short = [
        {"id": 1, "kind": "green", "state": "busy", "can_dispatch": False},
        {"id": 2, "kind": "green", "state": "idle", "can_dispatch": True},
        {"id": 3, "kind": "green", "state": "idle", "can_dispatch": True},
        {"id": 4, "kind": "invasion", "state": "idle", "can_dispatch": False},
        {"id": 5, "kind": "invasion", "state": "idle", "can_dispatch": False},
    ]
    ctrl2 = _SimDomSidebarCtrl(items_short, width=1280)
    assert ctrl2.post_connection().wait().succeeded
    t2 = Tasker()
    assert t2.bind(zh_resource, ctrl2)
    j2 = t2.post_task("WC4_DailySlot1", fast_daily).wait()
    assert j2.succeeded
    assert ctrl2.dispatched_ids == [2, 3]
    assert ctrl2.swipe_count == 0

    # Case 3: Extreme general shortage (12 idle green tasks, 0 generals available, no invasions) on 20:9 (1600x720)
    # Must close every modal safely without infinite loop and stop cleanly after max 3 scrolls!
    items_shortage = [
        {"id": i, "kind": "green", "state": "idle", "can_dispatch": False}
        for i in range(1, 13)
    ]
    ctrl3 = _SimDomSidebarCtrl(items_shortage, width=1600, scroll_px=390)
    assert ctrl3.post_connection().wait().succeeded
    t3 = Tasker()
    assert t3.bind(zh_resource, ctrl3)
    j3 = t3.post_task("WC4_DailySlot1", fast_daily).wait()
    assert j3.succeeded
    n3 = [n.name for n in j3.get().nodes]
    assert n3[-1] == "WC4_DailyElitePassStep"
    assert ctrl3.dispatched_ids == []
    assert ctrl3.swipe_count == 3
    assert ctrl3.ui_state == "dom"  # Never leaves a modal open!


def test_invasion_skips_sweep_row(zh_resource) -> None:
    """Verify Auto-Invasion skips the green-text '入侵扫荡' (Invasion Sweep) row unlocked after 100 invasions:
    - Case A: Sweep + normal invasion on same screen -> clicks normal invasion (index 1), never clicks Sweep.
    - Case B: Only Sweep visible at bottom of Page 0 -> scrolls down without clicking Sweep, then clicks normal invasion.
    - Case C: Only Sweep remains (0 normal invasions left) -> never clicks Sweep, exits cleanly as AllDone.
    - Case D: Defeat + Retry (Attempt 2) with Sweep present -> Attempt 2 also skips Sweep and retries normal invasion.
    """
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"

    def _imread(rel: str) -> np.ndarray:
        return cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)

    tpl_troops = _imread("domination/icon_troops.png")
    tpl_inv = _imread("invasion/icon_invasion.png")
    tpl_victory = _imread("battle/banner_victory.png")
    tpl_defeat = _imread("battle/banner_failure.png")
    tpl_pause = _imread("battle/btn_pause.png")

    def _paste(canvas: np.ndarray, tpl: np.ndarray, x: int, y: int) -> None:
        h, w = canvas.shape[:2]
        th, tw = tpl.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(w, x + tw), min(h, y + th)
        if x1 > x0 and y1 > y0:
            canvas[y0:y1, x0:x1] = tpl[y0 - y : y1 - y, x0 - x : x1 - x]

    def _render_dom(rows: list[tuple[str, int]], width: int = 1280) -> np.ndarray:
        """rows: list of ('sweep'|'normal', y_top) where icon_invasion is placed at (width-218, y_top)."""
        canvas = np.full((720, width, 3), 24, dtype=np.uint8)
        _paste(canvas, tpl_troops, width - 318, 12)
        canvas[0:640, width - 250 : width] = (52, 38, 28)
        for kind, y0 in rows:
            ix = width - 218
            _paste(canvas, tpl_inv, ix, y0)
            if kind == "sweep":
                # Simulate green '入侵扫荡' text pixels to the right of the icon (BGR green ~250 px)
                cv2.rectangle(canvas, (ix + 82, y0 + 30), (ix + 142, y0 + 42), (70, 195, 75), -1)
        return canvas

    frame_victory = np.full((720, 1280, 3), 24, dtype=np.uint8)
    _paste(frame_victory, tpl_victory, 360, 80)

    frame_defeat = np.full((720, 1280, 3), 24, dtype=np.uint8)
    _paste(frame_defeat, tpl_defeat, 314, 320)

    frame_battle = np.full((720, 1280, 3), 24, dtype=np.uint8)
    _paste(frame_battle, tpl_pause, 1202, 10)

    class _SweepSimCtrl(CustomController):
        def __init__(self, pages: list[list[tuple[str, int]]], outcomes: list[str]) -> None:
            super().__init__()
            self.pages = pages
            self.outcomes = list(outcomes)
            self.page_idx = 0
            self.in_battle = False
            self.outcome_frame: np.ndarray | None = None
            self.clicked_rows: list[tuple[int, str, int]] = []
            self.swipes = 0
            self._dx = 0
            self._dy = 0
            self._moved = False

        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-invasion-sweep"

        def screencap(self) -> np.ndarray:
            if self.outcome_frame is not None:
                return self.outcome_frame
            if self.in_battle:
                # Immediately finish battle into scripted victory/defeat banner
                res_kind = self.outcomes.pop(0) if self.outcomes else "victory"
                self.in_battle = False
                self.outcome_frame = frame_victory if res_kind == "victory" else frame_defeat
                return self.outcome_frame
            rows = self.pages[min(self.page_idx, len(self.pages) - 1)]
            return _render_dom(rows)

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            self._dx, self._dy = x, y
            self._moved = False
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            if abs(y - self._dy) > 40 or abs(x - self._dx) > 40:
                self._moved = True
            return True

        def touch_up(self, contact: int) -> bool:
            if self._moved:
                self.swipes += 1
                if self.page_idx < len(self.pages) - 1:
                    self.page_idx += 1
                return True
            return self.click(self._dx, self._dy)

        def click(self, x: int, y: int) -> bool:
            if self.outcome_frame is not None:
                # Dismiss victory/defeat banner -> return to Domination (reset scroll to page 0)
                if self.outcome_frame is frame_victory:
                    # Remove one normal invasion from pages
                    for idx, pg in enumerate(self.pages):
                        self.pages[idx] = [r for r in pg if r[0] != "normal"]
                self.outcome_frame = None
                self.page_idx = 0
                return True
            # Click on Domination sidebar
            rows = self.pages[min(self.page_idx, len(self.pages) - 1)]
            for kind, y0 in rows:
                if y0 <= y <= y0 + 64:
                    self.clicked_rows.append((self.page_idx, kind, y0))
                    if kind == "normal":
                        self.in_battle = True
                    break
            return True

    fast_inv = _zero_delay_override(
        zh_resource,
        extra={
            "WC4_InvasionFindAfterSweep": {"next": ["WC4_InvasionBattleLoop"]},
            "WC4_InvasionFindInDomination": {"next": ["WC4_InvasionBattleLoop"]},
            "WC4_InvasionPostBattleReplenish": {"next": ["WC4_InvasionRoundDone"]},
            "WC4_InvasionDefeatRetryReplenish": {"next": ["WC4_InvasionAttempt2"]},
            "WC4_InvasionDefeatStopReplenish": {"next": ["WC4_InvasionDefeatStop"]},
            "WC4_InvasionDomScroll1_A1": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll2_A1": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll3_A1": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll1_A2": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll2_A2": {"duration": 50, "end_hold": 0},
            "WC4_InvasionDomScroll3_A2": {"duration": 50, "end_hold": 0},
        },
        prefixes=("WC4_Invasion", "WC4_Nav"),
    )

    # Case A + C: Sweep at y=286 + normal at y=391 -> wins normal invasion, then only Sweep remains -> AllDone!
    ctrl_a = _SweepSimCtrl(
        pages=[[("sweep", 286), ("normal", 391)]],
        outcomes=["victory"],
    )
    assert ctrl_a.post_connection().wait().succeeded
    ta = Tasker()
    assert ta.bind(zh_resource, ctrl_a)
    ja = ta.post_task("WC4_InvasionAuto", fast_inv).wait()
    assert ja.succeeded
    na = [n.name for n in ja.get().nodes]
    assert "WC4_InvasionFindAfterSweep" in na
    assert "WC4_InvasionFindInDomination" not in na
    assert "WC4_InvasionSweepOnlyAllDone" in na
    assert na[-1] == "WC4_InvasionAllDone"
    assert ctrl_a.clicked_rows == [(0, "normal", 391)]

    # Case B + D: Page 0 has ONLY Sweep at bottom (y=550); Page 1 has Sweep (y=180) + Normal (y=286).
    # Attempt 1 scrolls -> clicks Normal -> Defeat -> Attempt 2 scrolls -> skips Sweep -> retries Normal -> Victory -> AllDone!
    ctrl_b = _SweepSimCtrl(
        pages=[
            [("sweep", 550)],
            [("sweep", 180), ("normal", 286)],
        ],
        outcomes=["defeat", "victory"],
    )
    assert ctrl_b.post_connection().wait().succeeded
    tb = Tasker()
    assert tb.bind(zh_resource, ctrl_b)
    jb = tb.post_task("WC4_InvasionAuto", fast_inv).wait()
    assert jb.succeeded
    nb = [n.name for n in jb.get().nodes]
    assert "WC4_InvasionSweepOnlyToAnchorA1" in nb
    assert "WC4_InvasionSweepOnlyToAnchorA2" in nb
    assert "WC4_InvasionDefeatFirst" in nb
    assert "WC4_InvasionVictoryAfterRetry" in nb
    assert nb[-1] == "WC4_InvasionAllDone"
    assert all(kind == "normal" for _, kind, _ in ctrl_b.clicked_rows)
    assert len(ctrl_b.clicked_rows) == 2


def test_multi_account_selection_startup_and_nav(zh_resource) -> None:
    """Verify multi-account '选择账户' modal is handled in WC4_StartUp, WC4_NavSelectAccount, and global_option."""
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"

    def _imread(rel: str) -> np.ndarray:
        return cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)

    tpl_title_acc = _imread("startup/title_select_account.png")
    tpl_btn_enter = _imread("startup/btn_account_enter.png")
    tpl_lobby = _imread("lobby/btn_domination.png")
    tpl_dom = _imread("domination/icon_troops.png")

    def _paste(canvas: np.ndarray, tpl: np.ndarray, x: int, y: int) -> None:
        th, tw = tpl.shape[:2]
        canvas[y : y + th, x : x + tw] = tpl

    def _make_account_frame(width: int = 1600, rows: int = 2) -> np.ndarray:
        canvas = np.full((720, width, 3), 24, dtype=np.uint8)
        tx = (width - tpl_title_acc.shape[1]) // 2
        _paste(canvas, tpl_title_acc, tx, 94)
        for r in range(rows):
            _paste(canvas, tpl_btn_enter, tx + 329, 160 + r * 96)
        return canvas

    frame_acc_20_9 = _make_account_frame(width=1600, rows=2)
    frame_acc_16_9 = _make_account_frame(width=1280, rows=2)
    frame_lobby = np.full((720, 1280, 3), 24, dtype=np.uint8)
    _paste(frame_lobby, tpl_lobby, 160, 480)
    frame_dom = np.full((720, 1280, 3), 24, dtype=np.uint8)
    _paste(frame_dom, tpl_dom, 960, 12)

    class _SeqAccCtrl(CustomController):
        def __init__(self, frames: list[np.ndarray]) -> None:
            super().__init__()
            self.frames = frames
            self.idx = 0
            self.clicks: list[tuple[int, int]] = []
            self._x = 0
            self._y = 0

        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-select-account"

        def screencap(self) -> np.ndarray:
            return self.frames[min(self.idx, len(self.frames) - 1)]

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            self._x, self._y = x, y
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_up(self, contact: int) -> bool:
            self.clicks.append((self._x, self._y))
            if self.idx < len(self.frames) - 1:
                self.idx += 1
            return True

    fast_acc = _zero_delay_override(
        zh_resource,
        prefixes=("WC4_SelectAccount", "WC4_Nav", "WC4_Daily", "WC4_Enter", "WC4_AtMainLobby", "WC4_TapToStart"),
    )

    # 1. Default index=0 clicks Account #1 (y in 160..191) on 20:9 and reaches lobby
    c1 = _SeqAccCtrl([frame_acc_20_9, frame_lobby])
    assert c1.post_connection().wait().succeeded
    t1 = Tasker()
    assert t1.bind(zh_resource, c1)
    j1 = t1.post_task("WC4_SelectAccount", fast_acc).wait()
    assert j1.succeeded
    assert [n.name for n in j1.get().nodes][-1] == "WC4_AtMainLobby"
    assert len(c1.clicks) == 1 and 160 <= c1.clicks[0][1] <= 191

    # 2. Global option override index=1 clicks Account #2 (y in 256..287) on 16:9
    c2 = _SeqAccCtrl([frame_acc_16_9, frame_lobby])
    assert c2.post_connection().wait().succeeded
    t2 = Tasker()
    assert t2.bind(zh_resource, c2)
    j2 = t2.post_task("WC4_SelectAccount", {**fast_acc, "WC4_SelectAccountClick": {"index": 1, "post_delay": 0}}).wait()
    assert j2.succeeded
    assert len(c2.clicks) == 1 and 256 <= c2.clicks[0][1] <= 287

    # 3. Out-of-range account index (index=3 on a 2-account screen) safely falls back to Account #1
    c3 = _SeqAccCtrl([frame_acc_16_9, frame_lobby])
    assert c3.post_connection().wait().succeeded
    t3 = Tasker()
    assert t3.bind(zh_resource, c3)
    j3 = t3.post_task("WC4_SelectAccount", {**fast_acc, "WC4_SelectAccountClick": {"index": 3, "post_delay": 0}}).wait()
    assert j3.succeeded
    assert "WC4_SelectAccountClickFallback" in [n.name for n in j3.get().nodes]
    assert len(c3.clicks) == 1 and 160 <= c3.clicks[0][1] <= 191

    # 4. Universal entry: WC4_DailyRoutine starting from Select Account -> Lobby -> Domination
    c4 = _SeqAccCtrl([frame_acc_16_9, frame_lobby, frame_dom])
    assert c4.post_connection().wait().succeeded
    t4 = Tasker()
    assert t4.bind(zh_resource, c4)
    j4 = t4.post_task(
        "WC4_DailyRoutine",
        {
            **fast_acc,
            "WC4_EnterDomination": {"post_delay": 0},
            "WC4_DailyDominationStart": {"post_delay": 0, "next": []},
        },
    ).wait()
    assert j4.succeeded
    n4 = [n.name for n in j4.get().nodes]
    assert "WC4_NavSelectAccount" in n4
    assert "WC4_NavSelectAccountClick" in n4
    assert n4[-1] == "WC4_DailyDominationStart"

    # 5. Verify global_option '多账号登录选择' exists in both assets and android interface.json
    for rel in ("assets/interface.json", "android/pi_assets/interface.json"):
        iface = json.loads((PROJECT_ROOT / rel).read_text(encoding="utf-8"))
        assert "多账号登录选择" in iface.get("global_option", [])
        assert "多账号登录选择" in iface["option"]


def test_invasion_skip_on_defeat_advances_to_next(zh_resource) -> None:
    """Verify auto-invasion skips failing invasions to clear subsequent ones (direct skip, retry-then-skip, scroll, single-mode)."""
    import cv2
    import numpy as np
    from maa.controller import CustomController
    from maa.tasker import Tasker

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"

    def _imread(rel: str) -> np.ndarray:
        return cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)

    tpl_troops = _imread("domination/icon_troops.png")
    tpl_inv = _imread("invasion/icon_invasion.png")
    tpl_victory = _imread("battle/banner_victory.png")
    tpl_defeat = _imread("battle/banner_failure.png")

    def _paste(canvas: np.ndarray, tpl: np.ndarray, x: int, y: int) -> None:
        th, tw = tpl.shape[:2]
        canvas[y : y + th, x : x + tw] = tpl

    def _render_dom(items: list[tuple[str, str, int]], width: int = 1280) -> np.ndarray:
        """items: list of (item_id, 'sweep'|'normal', y_top)."""
        canvas = np.full((720, width, 3), 24, dtype=np.uint8)
        _paste(canvas, tpl_troops, width - 318, 12)
        canvas[0:640, width - 250 : width] = (52, 38, 28)
        for _iid, kind, y0 in items:
            if y0 < 0 or y0 + tpl_inv.shape[0] > 645:
                continue
            ix = width - 218
            _paste(canvas, tpl_inv, ix, y0)
            if kind == "sweep":
                cv2.rectangle(canvas, (ix + 82, y0 + 30), (ix + 142, y0 + 42), (70, 195, 75), -1)
        return canvas

    frame_victory = np.full((720, 1280, 3), 24, dtype=np.uint8)
    _paste(frame_victory, tpl_victory, 360, 80)
    frame_defeat = np.full((720, 1280, 3), 24, dtype=np.uint8)
    _paste(frame_defeat, tpl_defeat, 314, 320)

    class _MultiInvCtrl(CustomController):
        """Simulates a vertical Domination sidebar with real scroll offset and per-invasion outcomes."""

        def __init__(
            self,
            entries: list[tuple[str, str, list[str]]],
            *,
            start_y: int = 100,
            row_step: int = 105,
        ) -> None:
            super().__init__()
            # Each entry: [id, kind ('sweep'|'normal'), remaining_outcomes_list]
            self.entries: list[list[Any]] = [[eid, kind, list(outs)] for eid, kind, outs in entries]
            self.start_y = start_y
            self.row_step = row_step
            self.scroll_y = 0
            self.active_id: str | None = None
            self.outcome_frame: np.ndarray | None = None
            self.played: list[str] = []
            self.won: list[str] = []
            self._dx = 0
            self._dy = 0
            self._moved = False

        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-invasion-skip"

        def _visible_rows(self) -> list[tuple[str, str, int]]:
            rows = []
            for idx, (eid, kind, _) in enumerate(self.entries):
                y0 = self.start_y + idx * self.row_step - self.scroll_y
                if 0 <= y0 and y0 + tpl_inv.shape[0] <= 645:
                    rows.append((eid, kind, y0))
            return rows

        def screencap(self) -> np.ndarray:
            if self.outcome_frame is not None:
                return self.outcome_frame
            return _render_dom(self._visible_rows())

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            self._dx, self._dy = x, y
            self._moved = False
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            if abs(y - self._dy) > 40 or abs(x - self._dx) > 40:
                self._moved = True
                self._last_y = y
            return True

        def touch_up(self, contact: int) -> bool:
            if self._moved:
                delta = max(0, self._dy - getattr(self, "_last_y", self._dy))
                max_scroll = max(0, self.start_y + len(self.entries) * self.row_step - 620)
                self.scroll_y = min(max_scroll, self.scroll_y + delta)
                return True
            return self.click(self._dx, self._dy)

        def click(self, x: int, y: int) -> bool:
            if self.outcome_frame is not None:
                if self.outcome_frame is frame_victory and self.active_id is not None:
                    self.won.append(self.active_id)
                    self.entries = [e for e in self.entries if e[0] != self.active_id]
                self.outcome_frame = None
                self.active_id = None
                self.scroll_y = 0
                return True
            for eid, kind, y0 in self._visible_rows():
                if y0 <= y <= y0 + tpl_inv.shape[0]:
                    if kind == "normal":
                        self.played.append(eid)
                        self.active_id = eid
                        entry = next(e for e in self.entries if e[0] == eid)
                        outcome = entry[2].pop(0) if entry[2] else "defeat"
                        self.outcome_frame = frame_victory if outcome == "victory" else frame_defeat
                    break
            return True

    iface = json.loads((PROJECT_ROOT / "assets" / "interface.json").read_text(encoding="utf-8"))
    fail_cases = {c["name"]: c["pipeline_override"] for c in iface["option"]["入侵失败处理"]["cases"]}
    mode_cases = {c["name"]: c["pipeline_override"] for c in iface["option"]["入侵执行模式"]["cases"]}
    rep_cases = {c["name"]: c["pipeline_override"] for c in iface["option"]["战后自动补兵"]["cases"]}
    assert iface["option"]["入侵失败处理"]["default_case"] == "失败后跳过打下一场"

    def _build_override(*option_overrides: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
        extra: dict[str, dict[str, Any]] = {
            "WC4_InvasionFindAfterSweep": {"next": ["WC4_InvasionBattleLoop"]},
            "WC4_InvasionFindInDomination": {"next": ["WC4_InvasionBattleLoop"]},
        }
        for k in range(1, 6):
            extra[f"WC4_InvasionFindAfterSweep_S{k}"] = {"next": ["WC4_InvasionBattleLoop"]}
            extra[f"WC4_InvasionFindInDomination_S{k}"] = {"next": ["WC4_InvasionBattleLoop"]}
        for ov in option_overrides:
            for node_name, cfg in ov.items():
                extra[node_name] = {**extra.get(node_name, {}), **cfg}
        merged = _zero_delay_override(zh_resource, extra=extra, prefixes=("WC4_Invasion", "WC4_Nav"))
        for n in list(merged):
            if "DomScroll" in n:
                merged[n] = {**merged[n], "duration": 50, "end_hold": 0}
        return merged

    # Case 1: '失败后跳过打下一场' with Sweep + [Inv0(fail), Inv1(win), Inv2(fail), Inv3(win)]
    # Must skip Inv0 & Inv2 immediately (0 retries), win Inv1 & Inv3, and terminate cleanly!
    ctrl1 = _MultiInvCtrl(
        [
            ("sweep", "sweep", []),
            ("inv0", "normal", ["defeat", "defeat"]),
            ("inv1", "normal", ["victory"]),
            ("inv2", "normal", ["defeat", "defeat"]),
            ("inv3", "normal", ["victory"]),
        ],
        start_y=100,
    )
    assert ctrl1.post_connection().wait().succeeded
    t1 = Tasker()
    assert t1.bind(zh_resource, ctrl1)
    j1 = t1.post_task("WC4_InvasionAuto", _build_override(fail_cases["失败后跳过打下一场"], rep_cases["关闭"])).wait()
    assert j1.succeeded
    n1 = [n.name for n in j1.get().nodes]
    assert ctrl1.played == ["inv0", "inv1", "inv2", "inv3"]
    assert ctrl1.won == ["inv1", "inv3"]
    assert n1[-1] == "WC4_InvasionSkipAllDone"

    # Case 2: '重试1次后跳过打下一场' with [Inv0(fail, fail), Inv1(win), Inv2(fail, win)]
    # Inv0 retries once then skips; Inv1 wins; Inv2 fails once then wins on retry!
    ctrl2 = _MultiInvCtrl(
        [
            ("inv0", "normal", ["defeat", "defeat"]),
            ("inv1", "normal", ["victory"]),
            ("inv2", "normal", ["defeat", "victory"]),
        ],
        start_y=120,
    )
    assert ctrl2.post_connection().wait().succeeded
    t2 = Tasker()
    assert t2.bind(zh_resource, ctrl2)
    j2 = t2.post_task("WC4_InvasionAuto", _build_override(fail_cases["重试1次后跳过打下一场"], rep_cases["关闭"])).wait()
    assert j2.succeeded
    n2 = [n.name for n in j2.get().nodes]
    assert ctrl2.played == ["inv0", "inv0", "inv1", "inv2", "inv2"]
    assert ctrl2.won == ["inv1", "inv2"]
    assert n2[-1] == "WC4_InvasionSkipAllDone"

    # Case 3: Below-fold scrolling after skipping Inv0 (Sweep at y=430, Inv0 at y=535, Inv1 below fold at y=640)
    ctrl3 = _MultiInvCtrl(
        [
            ("sweep", "sweep", []),
            ("inv0", "normal", ["defeat"]),
            ("inv1", "normal", ["victory"]),
        ],
        start_y=430,
    )
    assert ctrl3.post_connection().wait().succeeded
    t3 = Tasker()
    assert t3.bind(zh_resource, ctrl3)
    j3 = t3.post_task("WC4_InvasionAuto", _build_override(fail_cases["失败后跳过打下一场"], rep_cases["关闭"])).wait()
    assert j3.succeeded
    n3 = [n.name for n in j3.get().nodes]
    assert ctrl3.played == ["inv0", "inv1"]
    assert ctrl3.won == ["inv1"]
    assert "WC4_InvasionSlot1_DomScroll1_A1" in n3
    assert n3[-1] == "WC4_InvasionSkipAllDone"

    # Case 4: '仅打完当前一场' + '失败后跳过打下一场' -> skips Inv0, wins Inv1, stops before Inv2!
    ctrl4 = _MultiInvCtrl(
        [
            ("inv0", "normal", ["defeat"]),
            ("inv1", "normal", ["victory"]),
            ("inv2", "normal", ["victory"]),
        ],
        start_y=120,
    )
    assert ctrl4.post_connection().wait().succeeded
    t4 = Tasker()
    assert t4.bind(zh_resource, ctrl4)
    j4 = t4.post_task(
        "WC4_InvasionAuto",
        _build_override(fail_cases["失败后跳过打下一场"], mode_cases["仅打完当前一场"], rep_cases["关闭"]),
    ).wait()
    assert j4.succeeded
    assert ctrl4.played == ["inv0", "inv1"]
    assert ctrl4.won == ["inv1"]

    # Case 5: Single failing invasion with no others -> skips to Slot1, finds no next invasion, stops cleanly
    ctrl5 = _MultiInvCtrl([("inv0", "normal", ["defeat"])], start_y=120)
    assert ctrl5.post_connection().wait().succeeded
    t5 = Tasker()
    assert t5.bind(zh_resource, ctrl5)
    j5 = t5.post_task("WC4_InvasionAuto", _build_override(fail_cases["失败后跳过打下一场"], rep_cases["关闭"])).wait()
    assert j5.succeeded
    assert ctrl5.played == ["inv0"]
    assert [n.name for n in j5.get().nodes][-1] == "WC4_InvasionSkipAllDone"









