"""Tests for developer toolchain & UX enhancements:
- VS Code Maa Pipeline Support / MPE workspace configuration
- 1943 Cuba battle report tracker (live Tasker + offline log parser)
- Account Box community Q&A card, AI advisor prompt, compact MCP JSON & SVG card
"""

from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from maa.controller import CustomController
from maa.tasker import Tasker

from agent.custom.box_advisor import (
    build_compact_ai_context,
    render_ai_advisor_prompt,
    render_box_card_svg,
    render_community_card_markdown,
    render_community_post_block,
)
from agent.custom.box_export import build_account_box_payload
from agent.custom.cuba_stats import (
    format_cuba_final_toast,
    format_cuba_round_toast,
    format_duration_cn,
    parse_cuba_stats_from_log,
    render_cuba_stats_markdown,
)
from agent.custom.elite_export import load_elite_catalog
from agent.custom.general_details_scan import merge_general_details_into_payload
from agent.custom.generals_export import load_roster
from tools.parse_android_log import export_box_from_log, export_cuba_stats_from_log
from tools.run_cli import load_wc4_resource

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_vscode_mpe_workspace_config() -> None:
    ext = json.loads((PROJECT_ROOT / ".vscode" / "extensions.json").read_text(encoding="utf-8"))
    assert "nekosu.maa-support" in ext.get("recommendations", [])

    settings = json.loads((PROJECT_ROOT / ".vscode" / "settings.json").read_text(encoding="utf-8"))
    assert settings["files.encoding"] == "utf8"
    assert settings["search.exclude"]["android/sdk"] is True
    assert settings["python.testing.pytestEnabled"] is True


def test_cuba_stats_live_tasker_win_loss_no_double_count(tmp_path: Path) -> None:
    """Verify real MaaFramework Tasker + WC4_CubaStatsReport across 3 rounds:
    Round 1: Victory (banner clicked twice -> counts as strictly 1 win)
    Round 2: Failure via WC4_CubaFailureBanner
    Round 3: Failure via WC4_CubaFallbackTapSettlement
    """
    import cv2

    img_root = PROJECT_ROOT / "assets" / "resource" / "base" / "image"

    def _imread(rel: str) -> np.ndarray:
        return cv2.imdecode(np.fromfile(str(img_root / rel), dtype=np.uint8), cv2.IMREAD_COLOR)

    def _canvas(*placements: tuple[str, int, int]) -> np.ndarray:
        c = np.zeros((720, 1280, 3), dtype=np.uint8)
        for rel, x, y in placements:
            tpl = _imread(rel)
            h, w = tpl.shape[:2]
            c[y : y + h, x : x + w] = tpl
        return c

    frame_victory = _canvas(("battle/banner_victory.png", 360, 80))
    frame_failure = _canvas(("battle/banner_failure.png", 360, 240))
    frame_blank = np.full((720, 1280, 3), 20, dtype=np.uint8)
    frame_conquest = _canvas(("common/btn_exit_red.png", 1090, 635))

    class _CubaSimController(CustomController):
        def __init__(self) -> None:
            super().__init__()
            # Sequence of frames delivered to screencap across 3 rounds:
            # Round 1: victory banner twice -> conquest map
            # Round 2: failure banner -> conquest map
            # Round 3: blank (triggers BattleEndedSuspect -> FallbackTapSettlement) -> conquest map
            self.stage = 0
            self.clicks = 0

        def connect(self) -> bool:
            return True

        def request_uuid(self) -> str:
            return "sim-cuba-stats"

        def screencap(self) -> np.ndarray:
            if self.stage in (0, 1):
                return frame_victory
            if self.stage == 2:
                return frame_conquest
            if self.stage == 3:
                return frame_failure
            if self.stage == 4:
                return frame_conquest
            if self.stage == 5:
                return frame_blank
            return frame_conquest

        def click(self, x: int, y: int) -> bool:
            self.clicks += 1
            if self.stage == 0:
                self.stage = 1  # Still victory banner on 2nd check (must NOT double count!)
            elif self.stage == 1:
                self.stage = 2  # Back to conquest map -> Round 1 complete
            elif self.stage == 3:
                self.stage = 4  # Back to conquest map -> Round 2 complete
            elif self.stage == 5:
                self.stage = 6  # Back to conquest map -> Round 3 complete
            return True

        def touch_down(self, contact: int, x: int, y: int, pressure: int) -> bool:
            self._down_pos = (x, y)
            return True

        def touch_move(self, contact: int, x: int, y: int, pressure: int) -> bool:
            return True

        def touch_up(self, contact: int) -> bool:
            x, y = getattr(self, "_down_pos", (0, 0))
            return self.click(x, y)

    resource = load_wc4_resource(locale="zh_cn")
    ctrl = _CubaSimController()
    assert ctrl.post_connection().wait().succeeded
    tasker = Tasker()
    assert tasker.bind(resource, ctrl)

    out_json = tmp_path / "cuba_stats.json"
    override: dict[str, dict] = {}
    for node in resource.node_list:
        if node.startswith(("WC4_Cuba", "WC4_Conquest")):
            override[node] = {
                "pre_delay": 0,
                "post_delay": 0,
                "rate_limit": 0,
                "timeout": 3000,
                "post_wait_freezes": {"time": 0},
            }

    # Drive RoundBody directly into SkipLoop, advancing controller stage at round start
    override["WC4_CubaEnterRound"] = {**override["WC4_CubaEnterRound"], "max_hit": 3}
    override["WC4_CubaRoundBody"] = {**override["WC4_CubaRoundBody"], "next": ["WC4_CubaSkipLoop"]}
    override["WC4_CubaStatsRoundStart"] = {
        **override["WC4_CubaStatsRoundStart"],
        "custom_action_param": {"event": "round_start", "output_path": str(out_json)},
    }
    override["WC4_CubaStatsRoundEnd"] = {
        **override["WC4_CubaStatsRoundEnd"],
        "custom_action_param": {"event": "round_end", "output_path": str(out_json)},
    }
    override["WC4_CubaFinalSummary"] = {
        **override["WC4_CubaFinalSummary"],
        "custom_action_param": {"event": "finish", "output_path": str(out_json)},
    }

    # Hook stage progression when Round 1 & 2 finish by wrapping WC4_CubaLogDone1/2
    orig_screencap = ctrl.screencap
    seen_round_done = [0]

    def _advancing_screencap() -> np.ndarray:
        return orig_screencap()

    # Advance stage cleanly when each round finishes by watching click counts on victory/failure:
    # Actually simplest: after Round 1 (stage 2 -> conquest), advance to stage 3 on 2nd screencap at stage 2!
    stage2_reads = [0]
    stage4_reads = [0]

    def _scripted_screencap() -> np.ndarray:
        if ctrl.stage == 2:
            stage2_reads[0] += 1
            if stage2_reads[0] >= 2:
                ctrl.stage = 3
                return frame_failure
        elif ctrl.stage == 4:
            stage4_reads[0] += 1
            if stage4_reads[0] >= 2:
                ctrl.stage = 5
                return frame_blank
        return _advancing_screencap()

    ctrl.screencap = _scripted_screencap  # type: ignore[method-assign]
    _ = seen_round_done

    job = tasker.post_task("WC4_Conquest1943Cuba", override).wait()
    assert job.succeeded
    names = [n.name for n in job.get().nodes]
    assert names[-1] == "WC4_CubaLoopDone"
    assert names.count("WC4_CubaStatsRoundEnd") == 3
    assert names.count("WC4_CubaRoundStatsToast") == 3
    assert "WC4_CubaFinalSummary" in names

    stats = json.loads(out_json.read_text(encoding="utf-8"))
    assert stats["status"] == "completed"
    assert stats["summary"]["total_rounds"] == 3
    assert stats["summary"]["victories"] == 1
    assert stats["summary"]["failures"] == 2
    assert stats["summary"]["unknown"] == 0
    assert stats["summary"]["win_rate_pct"] == 33.3
    assert stats["summary"]["recoveries"] == 0
    assert [r["outcome"] for r in stats["rounds"]] == ["victory", "failure", "failure"]

    md_text = out_json.with_suffix(".md").read_text(encoding="utf-8")
    assert "1943 挑战征服（古巴）挂机战报" in md_text
    assert "胜 1 / 负 2，胜率 33.3%" in md_text
    assert "| 第 1 把 | 胜利 |" in md_text
    assert "| 第 2 把 | 失败 |" in md_text
    assert "| 第 3 把 | 失败 |" in md_text


def test_cuba_stats_offline_log_parser_and_cli(tmp_path: Path) -> None:
    sample_log = "\n".join(
        [
            # Older run that must be ignored
            '[2026-12-30 22:00:00.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_Conquest1943Cuba"}]',
            '[2026-12-30 22:00:01.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaEnterRound"}]',
            '[2026-12-30 22:00:01.010][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogStart1"}]',
            '[2026-12-30 22:05:00.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaVictoryBanner"}]',
            '[2026-12-30 22:05:10.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaRoundComplete"}]',
            '[2026-12-30 22:05:11.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLoopDone"}]',
            # Latest overnight run (2 wins + 1 failure + 1 recovery)
            '[2026-12-31 01:00:00.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_Conquest1943Cuba"}]',
            '[2026-12-31 01:00:01.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaEnterRound"}]',
            '[2026-12-31 01:00:01.020][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogStart1"}]',
            '[2026-12-31 01:04:00.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaVictoryBanner"}]',
            '[2026-12-31 01:04:05.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaVictoryBanner"}]',
            '[2026-12-31 01:04:11.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaRoundComplete"}]',
            '[2026-12-31 01:04:12.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogDone1"}]',
            '[2026-12-31 01:04:12.100][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_Conquest1943Cuba"}]',
            '[2026-12-31 01:04:13.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaEnterRound"}]',
            '[2026-12-31 01:04:13.050][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogStart2"}]',
            '[2026-12-31 01:06:00.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaRecoverFromError"}]',
            '[2026-12-31 01:09:13.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaFallbackTapSettlement"}]',
            '[2026-12-31 01:09:23.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaRoundComplete"}]',
            '[2026-12-31 01:09:24.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogDone2"}]',
            '[2026-12-31 01:09:24.100][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_Conquest1943Cuba"}]',
            '[2026-12-31 01:09:25.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaEnterRound"}]',
            '[2026-12-31 01:09:25.050][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogStart3"}]',
            '[2026-12-31 01:13:20.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaVictoryBanner"}]',
            '[2026-12-31 01:13:25.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaRoundComplete"}]',
            '[2026-12-31 01:13:26.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLogDone3"}]',
            '[2026-12-31 01:13:26.100][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_Conquest1943Cuba"}]',
            '[2026-12-31 01:13:27.000][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_CubaLoopDone"}]',
        ]
    )

    parsed = parse_cuba_stats_from_log(sample_log)
    s = parsed["summary"]
    assert parsed["status"] == "completed"
    assert s["total_rounds"] == 3
    assert s["victories"] == 2
    assert s["failures"] == 1
    assert s["win_rate_pct"] == 66.7
    assert s["recoveries"] == 1
    assert [r["duration_sec"] for r in parsed["rounds"]] == [250, 310, 240]
    assert s["avg_round_sec"] == 267
    assert format_duration_cn(3665) == "1小时01分05秒"
    assert "胜 2 / 负 1，胜率 66.7%" in format_cuba_round_toast(parsed)
    assert "共 3 把" in format_cuba_final_toast(parsed)
    assert "异常自愈达上限" in format_cuba_final_toast(parsed, exhausted=True)
    assert "| 第 2 把 | 失败 | 5分10秒 |" in render_cuba_stats_markdown(parsed)

    log_file = tmp_path / "maafw.log"
    log_file.write_text(sample_log, encoding="utf-8")
    j_path, m_path, _ = export_cuba_stats_from_log(log_file, tmp_path / "out")
    assert j_path.is_file() and m_path.is_file()


def test_box_advisor_community_card_ai_prompt_mcp_and_svg(tmp_path: Path) -> None:
    roster = load_roster()
    catalog = load_elite_catalog()
    payload = build_account_box_payload(
        {"guderian", "manstein", "konev", "yamaguchi"},
        roster,
        {"king_tiger": 7, "leopard2": 5, "spitfire": 3, "combat_medic": 2},
        catalog,
        hq_level=45,
        resources={"gold": 123456, "medals": 2800},
    )
    merge_general_details_into_payload(
        payload,
        {
            "guderian": {
                "stars": {
                    "infantry": {"current": 3},
                    "armor": {"current": 6},
                    "artillery": {"current": 1},
                    "navy": {"current": 0},
                    "air": {"current": 2},
                    "marching": {"current": 5},
                },
                "skills": [
                    {
                        "slot": 1,
                        "id": "armored_assault",
                        "title_en": "Armored Assault",
                        "name_cn": "装甲突袭",
                        "level": 5,
                        "is_customizable": False,
                        "medal_boosted": False,
                        "upgradeable": False,
                    },
                    {
                        "slot": 2,
                        "id": "inspiration",
                        "title_en": "Inspiration",
                        "name_cn": "振奋",
                        "level": 5,
                        "is_customizable": True,
                        "medal_boosted": True,
                        "upgradeable": True,
                    },
                ],
            }
        },
    )

    card_text = render_community_post_block(payload)
    assert "指挥官 Lv.45" in card_text
    assert "勋章 2,800" in card_text
    assert "古德里安[6★装|装甲突袭5/振奋5*]" in card_text
    assert "高阶主力(Lv.5+, 2): 虎王重型坦克 Lv.7、豹2主战坦克 Lv.5" in card_text

    prompt_text = render_ai_advisor_prompt(payload, goal="1943挑战征服25回合速通")
    assert "1943挑战征服25回合速通" in prompt_text
    assert "古德里安[6★装|装甲突袭5/振奋5*]" in prompt_text

    full_md = render_community_card_markdown(payload)
    assert "## 一、贴吧 / NGA / 群聊求配将精简卡片" in full_md
    assert "## 二、AI 配将顾问提示词" in full_md

    compact = build_compact_ai_context(payload)
    assert compact["schema"] == "maawc4.box.compact.v1"
    assert len(compact["elite_forces"]) == 4  # locked units stripped
    assert len(json.dumps(compact, ensure_ascii=False)) < len(json.dumps(payload, ensure_ascii=False))

    svg = render_box_card_svg(payload)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert "古德里安" in svg
    assert "虎王重型坦克 Lv.7" in svg

    # Test CLI end-to-end across all formats
    box_path = tmp_path / "account_box.json"
    box_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    svg_out = tmp_path / "card.svg"
    mcp_out = tmp_path / "box_mcp.json"
    subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "tools" / "box_advisor.py"), str(box_path), "--format", "svg", "-o", str(svg_out)],
        check=True,
    )
    subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "tools" / "box_advisor.py"), str(box_path), "--format", "compact-json", "-o", str(mcp_out)],
        check=True,
    )
    assert svg_out.is_file() and ET.fromstring(svg_out.read_text(encoding="utf-8")).tag.endswith("svg")
    assert json.loads(mcp_out.read_text(encoding="utf-8"))["schema"] == "maawc4.box.compact.v1"

    # Also verify parse_android_log writes account_box_card.md alongside json/md
    sample_box_log = tmp_path / "box.log"
    sample_box_log.write_text(
        "\n".join(
            [
                '[2026-12-31 12:00:00][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxStartMarker"}]',
                '[2026-12-31 12:00:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD1_4"}]',
                '[2026-12-31 12:00:01][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanBoxHqD2_5"}]',
                '[2026-12-31 12:00:02][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGenAnchorRecruit"}]',
                '[2026-12-31 12:00:03][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanGen_guderian"}]',
                '[2026-12-31 12:00:04][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanEliteAnchor"}]',
                '[2026-12-31 12:00:05][INF][PipelineTask.cpp] PipelineTask node done [{"name":"WC4_ScanElite_king_tiger_Lv7"}]',
            ]
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "parsed_box"
    export_box_from_log(sample_box_log, out_dir)
    card_file = out_dir / "account_box_card.md"
    assert card_file.is_file()
    assert "虎王重型坦克 Lv.7" in card_file.read_text(encoding="utf-8")
