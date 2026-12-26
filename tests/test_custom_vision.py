"""Unit tests for WC4 custom visual recognizers and tactical pairing."""

from __future__ import annotations

import cv2
import numpy as np

from agent.custom.actions.tactical_step import choose_nearest_pair
from agent.custom.recognizers.battle_hud import analyze_battle_hud
from agent.custom.recognizers.unit_marker import detect_unit_markers


def _make_synthetic_battle_frame() -> np.ndarray:
    """Create a synthetic 1280x720 frame mimicking WC4 battlefield HUD + colored markers."""
    frame = np.full((720, 1280, 3), (120, 145, 130), dtype=np.uint8)  # muted map terrain

    # Dark metallic top HUD bar
    frame[0:60, :] = (32, 34, 38)
    # High-contrast next-turn button icon in bottom-right corner
    cv2.circle(frame, (1200, 645), 42, (40, 45, 55), -1)
    cv2.circle(frame, (1200, 645), 42, (215, 225, 235), 4)
    cv2.putText(frame, "NEXT", (1168, 652), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 2)

    # Friendly unit rings (blue & green in BGR)
    cv2.circle(frame, (360, 340), 20, (235, 120, 20), 6)  # blue friendly
    cv2.circle(frame, (540, 420), 18, (40, 220, 50), 6)   # green friendly

    # Enemy unit rings (red in BGR)
    cv2.circle(frame, (620, 410), 20, (25, 30, 235), 6)   # near enemy
    cv2.circle(frame, (980, 260), 22, (20, 25, 240), 6)   # far enemy
    return frame


def test_battle_hud_recognizer_detects_synthetic_battle_screen() -> None:
    frame = _make_synthetic_battle_frame()
    box, detail = analyze_battle_hud(frame)
    assert box is not None
    assert detail["in_battle"] is True
    assert detail["resolution"] == [1280, 720]


def test_battle_hud_recognizer_rejects_blank_bright_screen() -> None:
    blank = np.full((720, 1280, 3), 235, dtype=np.uint8)
    box, detail = analyze_battle_hud(blank)
    assert box is None
    assert detail["in_battle"] is False


def test_unit_marker_detection_and_nearest_pair() -> None:
    frame = _make_synthetic_battle_frame()

    friendlies = detect_unit_markers(frame, faction="friendly")
    enemies = detect_unit_markers(frame, faction="enemy")

    assert len(friendlies) == 2
    assert len(enemies) == 2

    pair = choose_nearest_pair(friendlies, enemies)
    assert pair is not None
    f, e = pair
    # Nearest pair should be friendly (540, 420) and enemy (620, 410)
    assert abs(f.center[0] - 540) <= 5 and abs(f.center[1] - 420) <= 5
    assert abs(e.center[0] - 620) <= 5 and abs(e.center[1] - 410) <= 5
