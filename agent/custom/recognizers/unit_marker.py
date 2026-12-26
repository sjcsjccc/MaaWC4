"""Faction and unit marker recognizer for World Conqueror 4 hex maps."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
from maa.context import Context
from maa.custom_recognition import CustomRecognition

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

    ranges = FACTION_HSV_RANGES.get(faction)
    if not ranges:
        return []

    height, width = image.shape[:2]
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

    crop = image[ry : ry + rh, rx : rx + rw]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)

    mask = np.zeros((rh, rw), dtype=np.uint8)
    for lower, upper in ranges:
        part = cv2.inRange(hsv, np.array(lower, dtype=np.uint8), np.array(upper, dtype=np.uint8))
        mask = cv2.bitwise_or(mask, part)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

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


class UnitMarkerRecognizer(CustomRecognition):
    """MaaFramework CustomRecognition locating enemy/friendly unit markers."""

    def analyze(
        self,
        context: Context,
        argv: CustomRecognition.AnalyzeArg,
    ) -> CustomRecognition.AnalyzeResult:
        del context
        params = _parse_param(argv.custom_recognition_param)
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


def _parse_param(raw: str) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}
