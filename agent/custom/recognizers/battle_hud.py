"""Battle HUD recognizer for World Conqueror 4 (16:9 normalized coordinates)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import cv2
import numpy as np
from maa.context import Context
from maa.custom_recognition import CustomRecognition

from agent.custom._common import parse_json_param


@dataclass(frozen=True)
class HudLayout:
    """Normalized HUD bounding boxes based on 1280x720 landscape layout."""

    top_bar: tuple[int, int, int, int]
    gold_roi: tuple[int, int, int, int]
    industry_roi: tuple[int, int, int, int]
    tech_roi: tuple[int, int, int, int]
    turn_roi: tuple[int, int, int, int]
    next_turn_btn_roi: tuple[int, int, int, int]


def scale_rect(
    rect_720p: tuple[int, int, int, int],
    img_width: int,
    img_height: int,
) -> tuple[int, int, int, int]:
    """Scale a 1280x720 reference rect to the actual screenshot dimensions."""
    sx = img_width / 1280.0
    sy = img_height / 720.0
    x, y, w, h = rect_720p
    rx = max(0, min(img_width - 1, int(round(x * sx))))
    ry = max(0, min(img_height - 1, int(round(y * sy))))
    rw = max(1, min(img_width - rx, int(round(w * sx))))
    rh = max(1, min(img_height - ry, int(round(h * sy))))
    return (rx, ry, rw, rh)


def compute_hud_layout(img_width: int, img_height: int) -> HudLayout:
    """Compute scaled HUD ROIs for the current frame size."""
    return HudLayout(
        top_bar=scale_rect((0, 0, 1280, 62), img_width, img_height),
        gold_roi=scale_rect((280, 8, 120, 42), img_width, img_height),
        industry_roi=scale_rect((440, 8, 120, 42), img_width, img_height),
        tech_roi=scale_rect((600, 8, 120, 42), img_width, img_height),
        turn_roi=scale_rect((1050, 8, 140, 44), img_width, img_height),
        next_turn_btn_roi=scale_rect((1130, 585, 135, 120), img_width, img_height),
    )


def analyze_battle_hud(
    image: np.ndarray,
    dark_ratio_threshold: float = 0.42,
    corner_edge_threshold: float = 0.035,
) -> tuple[Optional[tuple[int, int, int, int]], dict[str, Any]]:
    """Heuristic check for whether the frame looks like a WC4 tactical battlefield.

    WC4 battlefield screens feature a dark metallic top status bar (resources & turn)
    and a high-contrast circular/icon button cluster in the bottom-right corner.
    """
    if image is None or image.size == 0 or image.ndim != 3:
        return None, {"in_battle": False, "reason": "invalid_image"}

    height, width = image.shape[:2]
    layout = compute_hud_layout(width, height)

    tx, ty, tw, th = layout.top_bar
    top_strip = image[ty : ty + th, tx : tx + tw]
    # Dark metallic HUD bar pixels have V = max(B, G, R) < 95, which is identically
    # (0 <= B <= 94) & (0 <= G <= 94) & (0 <= R <= 94) — zero BGR->HSV division overhead.
    dark_mask = cv2.inRange(top_strip, (0, 0, 0), (94, 94, 94))
    dark_ratio = cv2.countNonZero(dark_mask) / float(top_strip.shape[0] * top_strip.shape[1])

    bx, by, bw, bh = layout.next_turn_btn_roi
    corner_patch = image[by : by + bh, bx : bx + bw]
    corner_gray = cv2.cvtColor(corner_patch, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(corner_gray, 60, 160)
    corner_edge_density = cv2.countNonZero(edges) / float(edges.size)

    in_battle = dark_ratio >= dark_ratio_threshold and corner_edge_density >= corner_edge_threshold
    detail: dict[str, Any] = {
        "in_battle": in_battle,
        "resolution": [width, height],
        "top_bar_dark_ratio": round(dark_ratio, 4),
        "corner_edge_density": round(corner_edge_density, 4),
        "rois": {
            "top_bar": list(layout.top_bar),
            "gold": list(layout.gold_roi),
            "industry": list(layout.industry_roi),
            "tech": list(layout.tech_roi),
            "turn": list(layout.turn_roi),
            "next_turn_btn": list(layout.next_turn_btn_roi),
        },
    }
    return (layout.top_bar if in_battle else None), detail


class BattleHudRecognizer(CustomRecognition):
    """MaaFramework CustomRecognition checking WC4 battlefield HUD presence."""

    def analyze(
        self,
        context: Context,
        argv: CustomRecognition.AnalyzeArg,
    ) -> CustomRecognition.AnalyzeResult:
        del context  # Reserved for future OCR sub-recognition calls on resource ROIs
        params = parse_json_param(argv.custom_recognition_param)
        dark_th = float(params.get("dark_ratio_threshold", 0.42))
        edge_th = float(params.get("corner_edge_threshold", 0.035))

        box, detail = analyze_battle_hud(
            argv.image,
            dark_ratio_threshold=dark_th,
            corner_edge_threshold=edge_th,
        )
        return CustomRecognition.AnalyzeResult(box=box, detail=detail)
