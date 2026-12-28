"""Unit tests for Route-B (zero OCR) WC4 GeneralDetailRecognizer."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from agent.custom.box_export import build_account_box_payload, render_account_box_markdown
from agent.custom.elite_export import load_elite_catalog
from agent.custom.general_details_scan import (
    assign_unique_generals,
    identify_general_in_detail_modal,
    merge_general_details_into_payload,
)
from agent.custom.generals_export import build_owned_generals_payload, load_roster
from agent.custom.recognizers.general_detail import (
    EMBLEM_HALF_W,
    EMBLEM_Y0,
    EMBLEM_Y1,
    REF_CENTER_X,
    SLOT_OFFSETS_X,
    GeneralDetailRecognizer,
    analyze_general_detail,
    load_lv_templates,
    load_skill_templates,
    load_title_anchor,
)
from agent.registry import CUSTOM_ACTIONS, CUSTOM_RECOGNITIONS

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HQ_DIR = PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "hq"


def _make_synthetic_detail_frame(
    slots: list[tuple[str, int, bool, bool, bool]],
    *,
    width: int = 1280,
) -> np.ndarray:
    """Build a synthetic `将领信息` modal (supports 16:9 width=1280 or 20:9 width=1600).

    Each slot tuple: `(skill_id, level, is_customizable, medal_boosted, upgradeable)`.
    """
    frame = np.full((720, width, 3), (75, 58, 42), dtype=np.uint8)
    cx_modal = width // 2

    anchor = load_title_anchor()
    assert anchor is not None
    ah, aw = anchor.shape[:2]
    ax = cx_modal - aw // 2
    frame[116 : 116 + ah, ax : ax + aw] = anchor

    # Draw 3 lit stars in armor row (center_x + (-70..170), y=248..308)
    for k in range(3):
        sx = cx_modal - 40 + k * 34
        cv2.circle(frame, (sx, 278), 11, (40, 210, 245), -1)

    stpls = {item["id"]: item["image"] for item in load_skill_templates()}
    ltpls = load_lv_templates()

    for idx, (sid, lv, is_custom, is_boosted, is_upg) in enumerate(slots):
        cx = cx_modal + SLOT_OFFSETS_X[idx]
        # Draw wing banner background (red customizable vs blue fixed)
        banner_bgr = (30, 35, 195) if is_custom else (195, 110, 35)
        frame[432:492, cx - 42 : cx + 42] = banner_bgr

        # Paste inner 40x40 full-emblem template
        emblem = stpls[sid]
        frame[EMBLEM_Y0:EMBLEM_Y1, cx - EMBLEM_HALF_W : cx + EMBLEM_HALF_W] = emblem

        # Paste Lv digit glyph in white or green
        glyph = ltpls[lv]
        gh, gw = glyph.shape[:2]
        color = (70, 235, 90) if is_boosted else (245, 245, 245)
        # Paste at cx+6, y=545
        patch = frame[545 : 545 + gh, cx + 6 : cx + 6 + gw]
        patch[glyph > 127] = color
        # Also draw small "Lv" text area pixels in matching color so medal_boosted detects it
        frame[548:558, cx - 18 : cx - 2] = color

        if is_upg:
            frame[540:556, cx + 34 : cx + 52] = (60, 225, 80)

    return frame


def test_templates_and_registry_ready() -> None:
    assert "WC4_GeneralDetailRecognizer" in CUSTOM_RECOGNITIONS
    assert load_title_anchor() is not None
    assert sorted(load_lv_templates().keys()) == [1, 2, 3, 4, 5]
    assert len(load_skill_templates()) == 49


def test_synthetic_detail_modal_16_9_and_20_9() -> None:
    spec = [
        ("armored_assault", 5, False, False, False),
        ("panzer_leader", 5, False, False, False),
        ("blitzkrieg", 4, False, True, True),
        ("inspiration", 3, True, False, True),
        ("rumor", 1, True, True, True),
    ]
    for width in (1280, 1600):
        frame = _make_synthetic_detail_frame(spec, width=width)
        res = analyze_general_detail(frame)
        assert res["in_detail_modal"] is True
        assert abs(res["modal_center_x"] - width // 2) <= 2
        assert res["stars"]["armor"]["current"] == 3
        assert len(res["skills"]) == 5

        for got, (sid, lv, is_custom, is_boosted, is_upg) in zip(res["skills"], spec):
            assert got["id"] == sid
            assert got["level"] == lv
            assert got["is_customizable"] is is_custom
            assert got["medal_boosted"] is is_boosted
            assert got["upgradeable"] is is_upg
            assert got["stats"]["medals_to_max"] is not None


def test_blank_frame_rejected() -> None:
    blank = np.zeros((720, 1280, 3), dtype=np.uint8)
    res = analyze_general_detail(blank)
    assert res["in_detail_modal"] is False
    assert res["skills"] == []


def test_color_invariant_cross_banner_matching() -> None:
    """Red picker templates should match even when placed on a blue fixed banner."""
    # Swap blue/red channels inside the pasted emblem background to simulate fixed blue version
    frame = _make_synthetic_detail_frame(
        [("rumor", 4, False, False, True), ("fleet_leader", 3, False, False, True)],
        width=1280,
    )
    for idx in (0, 1):
        cx = REF_CENTER_X + SLOT_OFFSETS_X[idx]
        patch = frame[EMBLEM_Y0:EMBLEM_Y1, cx - EMBLEM_HALF_W : cx + EMBLEM_HALF_W]
        # Recolor deep red bg pixels (high R, low G, low B) -> deep blue bg (low R, low G, high B)
        red_bg = (patch[:, :, 2] > 80) & (patch[:, :, 1] < 80) & (patch[:, :, 0] < 80)
        patch[red_bg] = (180, 40, 20)

    res = analyze_general_detail(frame)
    assert res["in_detail_modal"] is True
    assert [s["id"] for s in res["skills"]] == ["rumor", "fleet_leader"]
    assert all(s["is_customizable"] is False for s in res["skills"])


def test_scan_owned_general_details_registered_and_merge() -> None:
    assert "WC4_ScanOwnedGeneralDetails" in CUSTOM_ACTIONS

    roster = load_roster()
    owned = build_owned_generals_payload({"guderian", "konev"}, roster)
    details = {
        "guderian": {
            "stars": {
                "infantry": {"current": 3, "empty_visible": 0},
                "artillery": {"current": 1, "empty_visible": 0},
                "armor": {"current": 6, "empty_visible": 0},
                "navy": {"current": 0, "empty_visible": 0},
                "air": {"current": 3, "empty_visible": 1},
                "marching": {"current": 5, "empty_visible": 0},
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
                    "slot": 4,
                    "id": "inspiration",
                    "title_en": "Inspiration",
                    "name_cn": "振奋",
                    "level": 4,
                    "is_customizable": True,
                    "medal_boosted": False,
                    "upgradeable": True,
                },
            ],
        }
    }
    merge_general_details_into_payload(owned, details)
    assert owned["actual_details_count"] == 1
    gud = next(g for g in owned["generals"] if g["id"] == "guderian")
    assert gud["actual_stars"]["armor"]["current"] == 6
    assert gud["actual_skills"][1]["name_cn"] == "振奋"

    # Also verify account_box.md prefers actual scanned stars & skills when merged
    catalog = load_elite_catalog()
    box = build_account_box_payload({"guderian", "konev"}, roster, {}, catalog)
    merge_general_details_into_payload(box, details)
    md = render_account_box_markdown(box)
    assert "### 将领星级与技能明细（含实机扫描）" in md
    assert "3/6/1/0/3/5" in md
    assert "装甲突袭 Lv.5(满级)" in md
    assert "振奋 Lv.4(红)" in md


def test_assign_unique_generals_rejects_unlisted_low_scores() -> None:
    scores = [
        {"yamaguchi": 0.74, "terauchi": 0.70},  # simulates unlisted purple general
        {"yamaguchi": 0.95, "terauchi": 0.40},  # real yamaguchi
        {"terauchi": 0.99, "yamaguchi": 0.45},   # real terauchi with detail_faces override
    ]
    assigned = assign_unique_generals(scores)
    assert 0 not in assigned
    assert assigned[1][0] == "yamaguchi"
    assert assigned[2][0] == "terauchi"


def test_general_detail_recognizer_returns_dict_detail() -> None:
    from types import SimpleNamespace

    blank = np.zeros((720, 1280, 3), dtype=np.uint8)
    reco = GeneralDetailRecognizer()
    res = reco.analyze(None, SimpleNamespace(image=blank))  # type: ignore[arg-type]
    assert isinstance(res.detail, dict)
    assert res.detail["in_detail_modal"] is False
