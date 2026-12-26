"""Tactical single-step action prototype for World Conqueror 4."""

from __future__ import annotations

import json
import math
import time
from typing import Any

from maa.context import Context
from maa.custom_action import CustomAction

from agent.custom.recognizers.unit_marker import DetectedMarker, detect_unit_markers


def choose_nearest_pair(
    friendlies: list[DetectedMarker],
    enemies: list[DetectedMarker],
) -> tuple[DetectedMarker, DetectedMarker] | None:
    """Pick the closest (friendly, enemy) marker pair by Euclidean distance."""
    if not friendlies or not enemies:
        return None

    best_pair: tuple[DetectedMarker, DetectedMarker] | None = None
    best_dist = float("inf")
    for f in friendlies:
        for e in enemies:
            dist = math.hypot(f.center[0] - e.center[0], f.center[1] - e.center[1])
            if dist < best_dist:
                best_dist = dist
                best_pair = (f, e)
    return best_pair


class TacticalStepAction(CustomAction):
    """Selects a friendly unit and engages the nearest visible enemy unit."""

    def run(
        self,
        context: Context,
        argv: CustomAction.RunArg,
    ) -> CustomAction.RunResult:
        params = _parse_param(argv.custom_action_param)
        max_actions = max(1, min(6, int(params.get("max_actions_per_step", 2))))
        dry_run = bool(params.get("dry_run", False))

        controller = context.tasker.controller
        executed = 0

        for _ in range(max_actions):
            controller.post_screencap().wait()
            image = controller.cached_image
            if image is None:
                break

            friendlies = detect_unit_markers(image, faction="friendly")
            enemies = detect_unit_markers(image, faction="enemy")
            pair = choose_nearest_pair(friendlies, enemies)
            if not pair:
                break

            friendly, enemy = pair
            if not dry_run:
                # Step 1: Select friendly unit
                controller.post_click(friendly.center[0], friendly.center[1]).wait()
                time.sleep(0.35)
                # Step 2: Click enemy tile (attacks if in range, or moves closer)
                controller.post_click(enemy.center[0], enemy.center[1]).wait()
                time.sleep(0.6)
            executed += 1

        return CustomAction.RunResult(success=executed > 0)


def _parse_param(raw: str) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}
