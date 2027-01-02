"""Faction and unit marker recognizer for World Conqueror 4 hex maps."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
from maa.context import Context
from maa.custom_recognition import CustomRecognition

from agent.custom._common import parse_json_param

# HSV ranges tuned for OpenCV (H: 0-179, S: 0-255, V: 0-255).
# Calibrate with real BlueStacks screenshots via tools/capture.py when refining specific campaigns.
FACTION_HSV_RANGES: dict[str, list[tuple[tuple[int, int, int], tuple[int, int, int]]]] = {
    "enemy": [
        ((0, 130, 110), (10, 255, 255)),
        ((168, 130, 110), (179, 255, 255)),
    ],
    "friendly": [
        ((95, 115, 110), (128, 255, 255)),
        ((42, 115, 110), (82, 255, 255)),
    ],
    "highlight": [
        ((20, 150, 150), (35, 255, 255)),
    ],
}

_FACTION_HSV_ARRAYS: dict[str, tuple[tuple[np.ndarray, np.ndarray], ...]] = {
    faction: tuple(
        (np.array(lower, dtype=np.uint8), np.array(upper, dtype=np.uint8))
        for lower, upper in bounds
    )
    for faction, bounds in FACTION_HSV_RANGES.items()
}
_MORPH_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))


@dataclass(frozen=True)
class DetectedMarker:
    """Single detected unit/city ring marker on the battlefield."""

    box: tuple[int, int, int, int]
    center: tuple[int, int]
    area: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "box": list(self.box),
            "center": list(self.center),
            "area": round(self.area, 1),
        }


def _resolve_map_roi(
    width: int,
    height: int,
    roi: tuple[int, int, int, int] | None,
) -> tuple[int, int, int, int]:
    if roi and roi[2] > 0 and roi[3] > 0:
        rx, ry, rw, rh = roi
    else:
        # Exclude top HUD bar and bottom action controls by default.
        rx = int(width * 0.03)
        ry = int(height * 0.10)
        rw = int(width * 0.94)
        rh = int(height * 0.76)

    rx = max(0, min(width - 1, rx))
    ry = max(0, min(height - 1, ry))
    rw = max(1, min(width - rx, rw))
    rh = max(1, min(height - ry, rh))
    return rx, ry, rw, rh


def _detect_from_hsv(
    hsv: np.ndarray,
    faction: str,
    rx: int,
    ry: int,
    min_area: int,
    max_area: int,
) -> list[DetectedMarker]:
    ranges = _FACTION_HSV_ARRAYS.get(faction)
    if not ranges:
        return []

    mask = cv2.inRange(hsv, ranges[0][0], ranges[0][1])
    for lower_arr, upper_arr in ranges[1:]:
        part = cv2.inRange(hsv, lower_arr, upper_arr)
        cv2.bitwise_or(mask, part, dst=mask)

    cv2.morphologyEx(mask, cv2.MORPH_OPEN, _MORPH_KERNEL, dst=mask)
    cv2.morphologyEx(mask, cv2.MORPH_CLOSE, _MORPH_KERNEL, dst=mask)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    markers: list[DetectedMarker] = []
    for cnt in contours:
        area = float(cv2.contourArea(cnt))
        if area < min_area or area > max_area:
            continue
        x, y, w, h = cv2.boundingRect(cnt)
        # Filter extreme aspect ratios typical of thin borders/HUD lines.
        aspect = w / float(h) if h > 0 else 999.0
        if aspect < 0.25 or aspect > 4.0:
            continue
        gx, gy = rx + x, ry + y
        markers.append(
            DetectedMarker(
                box=(gx, gy, w, h),
                center=(gx + w // 2, gy + h // 2),
                area=area,
            )
        )

    markers.sort(key=lambda m: m.area, reverse=True)
    return markers


def detect_unit_markers(
    image: np.ndarray,
    faction: str = "enemy",
    roi: tuple[int, int, int, int] | None = None,
    min_area: int = 60,
    max_area: int = 8000,
) -> list[DetectedMarker]:
    """Detect colored unit/ring markers inside the playable map viewport."""
    if image is None or image.size == 0 or image.ndim != 3:
        return []
    if faction not in _FACTION_HSV_ARRAYS:
        return []

    height, width = image.shape[:2]
    rx, ry, rw, rh = _resolve_map_roi(width, height, roi)
    hsv = cv2.cvtColor(image[ry : ry + rh, rx : rx + rw], cv2.COLOR_BGR2HSV)
    return _detect_from_hsv(hsv, faction, rx, ry, min_area, max_area)


def detect_unit_markers_multi(
    image: np.ndarray,
    factions: tuple[str, ...],
    roi: tuple[int, int, int, int] | None = None,
    min_area: int = 60,
    max_area: int = 8000,
) -> dict[str, list[DetectedMarker]]:
    """Detect markers for multiple factions sharing a single BGR->HSV conversion."""
    if image is None or image.size == 0 or image.ndim != 3:
        return {f: [] for f in factions}

    height, width = image.shape[:2]
    rx, ry, rw, rh = _resolve_map_roi(width, height, roi)
    hsv = cv2.cvtColor(image[ry : ry + rh, rx : rx + rw], cv2.COLOR_BGR2HSV)
    return {
        f: _detect_from_hsv(hsv, f, rx, ry, min_area, max_area)
        for f in factions
    }


class UnitMarkerRecognizer(CustomRecognition):
    """MaaFramework CustomRecognition locating enemy/friendly unit markers."""

    def analyze(
        self,
        context: Context,
        argv: CustomRecognition.AnalyzeArg,
    ) -> CustomRecognition.AnalyzeResult:
        del context
        params = parse_json_param(argv.custom_recognition_param)
        faction = str(params.get("faction", "enemy"))
        min_area = int(params.get("min_area", 60))
        max_area = int(params.get("max_area", 8000))

        roi_tuple = (argv.roi.x, argv.roi.y, argv.roi.w, argv.roi.h) if argv.roi else None
        markers = detect_unit_markers(
            argv.image,
            faction=faction,
            roi=roi_tuple,
            min_area=min_area,
            max_area=max_area,
        )

        if not markers:
            return CustomRecognition.AnalyzeResult(
                box=None,
                detail={"faction": faction, "count": 0, "targets": []},
            )

        best = markers[0]
        return CustomRecognition.AnalyzeResult(
            box=best.box,
            detail={
                "faction": faction,
                "count": len(markers),
                "targets": [m.to_dict() for m in markers[:20]],
                "$all": [
                    {"box": list(m.box), "score": round(min(1.0, m.area / 1000.0), 4)}
                    for m in markers[:20]
                ],
            },
        )
