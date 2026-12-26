"""Map camera panning & reset action for World Conqueror 4 hex maps."""

from __future__ import annotations

import json
import time
from typing import Any

from maa.context import Context
from maa.custom_action import CustomAction

# Swipe vectors in 1280x720 normalized coordinates.
# Dragging finger DOWN-RIGHT pulls the map viewport toward the TOP-LEFT corner.
CORNER_SWIPES_720P: dict[str, tuple[int, int, int, int]] = {
    "top_left": (340, 200, 940, 520),
    "top_right": (940, 200, 340, 520),
    "bottom_left": (340, 520, 940, 200),
    "bottom_right": (940, 520, 340, 200),
}

DIRECTION_SWIPES_720P: dict[str, tuple[int, int, int, int]] = {
    "right": (900, 360, 380, 360),
    "left": (380, 360, 900, 360),
    "down": (640, 520, 640, 200),
    "up": (640, 200, 640, 520),
}


class CameraControlAction(CustomAction):
    """Pans or resets the WC4 map camera with smooth ADB swipes."""

    def run(
        self,
        context: Context,
        argv: CustomAction.RunArg,
    ) -> CustomAction.RunResult:
        params = _parse_param(argv.custom_action_param)
        mode = str(params.get("mode", "pan_to_corner"))
        steps = max(1, min(10, int(params.get("steps", 3))))
        duration_ms = max(150, int(params.get("duration_ms", 420)))
        interval_sec = max(0.05, float(params.get("interval_sec", 0.25)))

        controller = context.tasker.controller

        if mode == "pan_to_corner":
            corner = str(params.get("corner", "top_left"))
            vec = CORNER_SWIPES_720P.get(corner, CORNER_SWIPES_720P["top_left"])
        elif mode == "pan_step":
            direction = str(params.get("direction", "right"))
            vec = DIRECTION_SWIPES_720P.get(direction, DIRECTION_SWIPES_720P["right"])
        else:
            return CustomAction.RunResult(success=False)

        # MaaFramework controller already accepts coordinates in the 720p normalized space.
        x1, y1, x2, y2 = vec
        for _ in range(steps):
            controller.post_swipe(x1, y1, x2, y2, duration_ms).wait()
            time.sleep(interval_sec)

        return CustomAction.RunResult(success=True)


def _get_screen_size(controller: Any) -> tuple[int, int]:
    try:
        res = controller.resolution
        if res and res[0] > 0 and res[1] > 0:
            return int(res[0]), int(res[1])
    except Exception:
        pass
    return (1280, 720)


def _scale_vec(
    vec_720p: tuple[int, int, int, int],
    width: int,
    height: int,
) -> tuple[int, int, int, int]:
    sx = width / 1280.0
    sy = height / 720.0
    x1, y1, x2, y2 = vec_720p
    return (
        int(round(x1 * sx)),
        int(round(y1 * sy)),
        int(round(x2 * sx)),
        int(round(y2 * sy)),
    )


def _parse_param(raw: str) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}
