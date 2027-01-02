"""Tactical single-step action prototype for World Conqueror 4."""

from __future__ import annotations

import time

from maa.context import Context
from maa.custom_action import CustomAction

from agent.custom._common import parse_json_param
from agent.custom.recognizers.unit_marker import DetectedMarker, detect_unit_markers_multi


def choose_nearest_pair(
    friendlies: list[DetectedMarker],
    enemies: list[DetectedMarker],
) -> tuple[DetectedMarker, DetectedMarker] | None:
    """Pick the closest (friendly, enemy) marker pair by squared Euclidean distance."""
    if not friendlies or not enemies:
        return None

    best_pair: tuple[DetectedMarker, DetectedMarker] | None = None
    best_dist_sq = float("inf")
    for f in friendlies:
        fx, fy = f.center
        for e in enemies:
            dx = fx - e.center[0]
            dy = fy - e.center[1]
            dist_sq = dx * dx + dy * dy
            if dist_sq < best_dist_sq:
                best_dist_sq = dist_sq
                best_pair = (f, e)
    return best_pair


class TacticalStepAction(CustomAction):
    """Selects a friendly unit and engages the nearest visible enemy unit."""

    def run(
        self,
        context: Context,
        argv: CustomAction.RunArg,
    ) -> CustomAction.RunResult:
        params = parse_json_param(getattr(argv, "custom_action_param", None))
        max_actions = max(1, min(6, int(params.get("max_actions_per_step", 2))))
        dry_run = bool(params.get("dry_run", False))

        controller = context.tasker.controller
        executed = 0

        for _ in range(max_actions):
            controller.post_screencap().wait()
            image = controller.cached_image
            if image is None:
                break

            detected = detect_unit_markers_multi(image, ("friendly", "enemy"))
            pair = choose_nearest_pair(detected["friendly"], detected["enemy"])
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
