"""Verify MaaFramework C++ Resource loading and PI v2 interface.json integrity."""

from __future__ import annotations

import json
from pathlib import Path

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


def test_resource_bundle_and_custom_handlers_load() -> None:
    resource = load_wc4_resource(locale="zh_cn")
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
        "common/btn_exit_red.png",
        "battle/btn_next_turn.png",
        "battle/btn_pause.png",
        "battle/btn_ai_speedup.png",
        "battle/banner_victory.png",
        "battle/banner_victory_crown.png",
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


def test_interface_json_entries_match_pipeline() -> None:
    resource = load_wc4_resource(locale="zh_cn")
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


def test_cuba_conquest_loop_count_max_hit() -> None:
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

        def touch_up(self, contact: int) -> bool:
            return True

    resource = load_wc4_resource(locale="zh_cn")
    ctrl = _DummyController()
    assert ctrl.post_connection().wait().succeeded
    tasker = Tasker()
    assert tasker.bind(resource, ctrl)

    # Short-circuit round body directly to WC4_CubaRoundComplete so we verify exact round counts & round-number logs.
    stub_round = {
        "WC4_CubaRoundBody": {"next": ["WC4_CubaRoundComplete"]},
        "WC4_CubaRoundComplete": {"post_delay": 0},
    }

    # Default (1 round)
    job1 = tasker.post_task("WC4_Conquest1943Cuba", stub_round).wait()
    assert job1.succeeded
    names1 = [n.name for n in job1.get().nodes]
    assert names1.count("WC4_CubaRoundComplete") == 1
    assert "WC4_CubaLogStart1" in names1
    assert "WC4_CubaLogDone1" in names1
    assert names1[-1] == "WC4_CubaLoopDone"

    # Custom 3 rounds
    override3 = {
        "WC4_CubaEnterRound": {"max_hit": 3},
        "WC4_CubaRoundBody": {"next": ["WC4_CubaRoundComplete"]},
        "WC4_CubaRoundComplete": {"post_delay": 0},
    }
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
    override52 = {
        "WC4_CubaEnterRound": {"max_hit": 52},
        "WC4_CubaRoundBody": {"next": ["WC4_CubaRoundComplete"]},
        "WC4_CubaRoundComplete": {"post_delay": 0},
    }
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


def test_invasion_defeat_retry_state_machine() -> None:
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

    resource = load_wc4_resource(locale="zh_cn")

    # Fast-forward battle entry & zero delays while keeping real Attempt1/Attempt2/BattleLoop/Defeat logic intact.
    base_override = {
        "WC4_InvasionFindInDomination": {
            "post_delay": 0,
            "next": ["WC4_InvasionBattleLoop"],
        },
        "WC4_InvasionDefeatSuspect": {"post_delay": 0},
        "WC4_InvasionStillInBattle": {"post_delay": 0},
        "WC4_InvasionVictory": {"post_delay": 0},
        "WC4_InvasionVictoryAfterRetry": {"post_delay": 0},
        "WC4_InvasionBackToDomination": {"post_delay": 0},
        "WC4_InvasionPostBattleReplenish": {"next": ["WC4_InvasionRoundDone"]},
        "WC4_InvasionDefeatFirst": {"post_delay": 0},
        "WC4_InvasionDefeatRetryBackToDomination": {"post_delay": 0},
        "WC4_InvasionDefeatRetryReplenish": {"next": ["WC4_InvasionAttempt2"]},
        "WC4_InvasionDefeatRetryExhausted": {"post_delay": 0},
        "WC4_InvasionDefeatStopBackToDomination": {"post_delay": 0},
        "WC4_InvasionDefeatStopReplenish": {"next": ["WC4_InvasionDefeatStop"]},
        "WC4_InvasionDomScroll1_A1": {"duration": 50, "end_hold": 0, "post_delay": 0},
        "WC4_InvasionDomScroll2_A1": {"duration": 50, "end_hold": 0, "post_delay": 0},
        "WC4_InvasionDomScroll3_A1": {"duration": 50, "end_hold": 0, "post_delay": 0},
        "WC4_InvasionDomScroll1_A2": {"duration": 50, "end_hold": 0, "post_delay": 0},
        "WC4_InvasionDomScroll2_A2": {"duration": 50, "end_hold": 0, "post_delay": 0},
        "WC4_InvasionDomScroll3_A2": {"duration": 50, "end_hold": 0, "post_delay": 0},
    }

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


def test_account_box_templates_pipeline_and_export(tmp_path: Path) -> None:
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

        def touch_up(self, contact: int) -> bool:
            return True

    resource = load_wc4_resource(locale="zh_cn")
    ctrl = _BoxController()
    assert ctrl.post_connection().wait().succeeded
    tasker = Tasker()
    assert tasker.bind(resource, ctrl)

    out_json = tmp_path / "account_box.json"
    override = {
        "WC4_ScanBoxOnHQMain": {"post_delay": 0},
        "WC4_ScanBoxStartGenerals": {
            "post_delay": 0,
            "next": [],
        },
        "WC4_ScanBoxStartElite": {
            "post_delay": 0,
            "next": [],
        },
        "WC4_ScanBoxExportJson": {
            "custom_action_param": {"output_path": str(out_json)},
        },
    }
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
    pc_iface = build_pc_interface("0.2.13")
    pc_task_entries = {t["entry"] for t in pc_iface["task"]}
    assert "WC4_ScanAccountBox" in pc_task_entries
    assert "入侵失败处理" in pc_iface["option"]
    assert "Box扫描后返回主界面" in pc_iface["option"]
