"""Custom action to scan actual stars & skills of owned generals in the HQ carousel.

Runs right after `WC4_ScanGenCloseRecruit` (when back on the HQ owned-generals list):
- Identifies each open `将领信息` modal via zero-OCR portrait matching against `roster.json`
  (prioritizing the `owned_ids` just collected from Recruit tabs, fast & accurate).
- Runs `analyze_general_detail(frame)` to capture actual current stars (copper/silver/gold)
  and up to 5 skill slots (color-invariant 42-skill library + white/green `Lv 1..5`).
- Merges `actual_stars` and `actual_skills` back into `owned_generals.json` (and caches
  them in memory so `WC4_ScanAccountBox` attaches them to `account_box.json` & `.md`).
- Safely skips if the Recruit modal is intentionally kept open (`扫描后关闭招募窗口=否`),
  and closes any Recruit modal opened accidentally when stepping past the last owned slot.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import lru_cache
import os
from pathlib import Path
from typing import Any

try:
    import cv2
    import numpy as np
except ImportError:  # pragma: no cover - allow offline tools without opencv/numpy
    cv2 = None  # type: ignore[assignment]
    np = None  # type: ignore[assignment]
try:
    from maa.context import Context
    from maa.custom_action import CustomAction
except ImportError:  # pragma: no cover - allow offline tools without maafw
    Context = Any  # type: ignore[misc,assignment]
    CustomAction = object  # type: ignore[misc,assignment]

from agent.custom._common import (
    PROJECT_ROOT,
    atomic_write_text,
    find_existing_path,
    find_maafw_log,
    parse_json_param,
    resolve_output_targets,
    scan_task_id,
)
from agent.custom.generals_export import load_roster
from agent.custom.log_parser import parse_maafw_log
try:
    from agent.custom.recognizers.general_detail import (
        _imread_unicode,
        _normalize_to_720p,
        analyze_general_detail,
        find_modal_center_x,
    )
except ImportError:  # pragma: no cover - allow offline tools without maafw/opencv/numpy
    _imread_unicode = None  # type: ignore[assignment]
    _normalize_to_720p = None  # type: ignore[assignment]
    analyze_general_detail = None  # type: ignore[assignment]
    find_modal_center_x = None  # type: ignore[assignment]

IMG_ROOT_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image",
    Path.cwd() / "resource" / "base" / "image",
]

# Keep at most one snapshot, tagged with its originating Maa task. Never reuse
# untagged data across actions (e.g. offline callers without a task_detail).
_LAST_SCANNED_DETAILS: tuple[int | None, dict[str, dict[str, Any]]] = (None, {})


def get_last_scanned_details() -> dict[str, dict[str, Any]]:
    return dict(_LAST_SCANNED_DETAILS[1])


def clear_last_scanned_details() -> None:
    global _LAST_SCANNED_DETAILS
    _LAST_SCANNED_DETAILS = (None, {})


def take_scanned_details(argv: CustomAction.RunArg) -> dict[str, dict[str, Any]]:
    task_id, details = _LAST_SCANNED_DETAILS
    clear_last_scanned_details()
    return details if task_id is not None and task_id == scan_task_id(argv) else {}


def _find_img_root() -> Path | None:
    return find_existing_path(IMG_ROOT_CANDIDATES, expect_dir=True)


@lru_cache(maxsize=1)
def _load_recruit_title() -> np.ndarray | None:
    root = _find_img_root()
    if root is None:
        return None
    return _imread_unicode(root / "hq" / "title_recruit.png", cv2.IMREAD_COLOR)


@lru_cache(maxsize=1)
def _load_roster_faces() -> dict[str, list[np.ndarray]]:
    """Precompute cropped & scaled face templates (1.20x, 1.38x) for detail-modal matching."""
    root = _find_img_root()
    if root is None:
        return {}
    out: dict[str, list[np.ndarray]] = {}
    for entry in load_roster():
        gid = entry.get("id", "")
        rel = entry.get("template", f"generals/{gid}.png")
        img = _imread_unicode(root / rel, cv2.IMREAD_COLOR)
        if not gid or img is None:
            continue
        th, tw = img.shape[:2]
        face = img[int(th * 0.08) : int(th * 0.78), int(tw * 0.12) : int(tw * 0.88)]
        variants = [
            cv2.resize(face, (int(round(face.shape[1] * sc)), int(round(face.shape[0] * sc))))
            for sc in (1.20, 1.38)
        ]
        # Optional high-accuracy modal-face override (e.g. for Recruit portraits framed tightly like terauchi).
        override = _imread_unicode(root / "hq" / "detail_faces" / f"{gid}.png", cv2.IMREAD_COLOR)
        if override is not None:
            variants.insert(0, override)
        out[gid] = variants
    return out


_FACE_POOL: ThreadPoolExecutor | None = None


def _get_face_pool() -> ThreadPoolExecutor:
    global _FACE_POOL
    if _FACE_POOL is None:
        _FACE_POOL = ThreadPoolExecutor(max_workers=min(8, max(2, os.cpu_count() or 4)))
    return _FACE_POOL


@lru_cache(maxsize=1)
def _load_roster_faces_coarse() -> dict[str, list[np.ndarray]]:
    """Precompute 0.25x INTER_AREA coarse face templates (all 103 self-match >= 0.878)."""
    faces = _load_roster_faces()
    return {
        gid: [
            cv2.resize(
                tpl,
                (max(8, tpl.shape[1] // 4), max(8, tpl.shape[0] // 4)),
                interpolation=cv2.INTER_AREA,
            )
            for tpl in tpls
        ]
        for gid, tpls in faces.items()
    }


def _match_best_template(roi: np.ndarray, templates: list[np.ndarray]) -> float:
    rh, rw = roi.shape[:2]
    best = -1.0
    for tpl in templates:
        if tpl.shape[0] > rh or tpl.shape[1] > rw:
            continue
        sc = float(cv2.matchTemplate(roi, tpl, cv2.TM_CCOEFF_NORMED).max())
        if sc > best:
            best = sc
    return best


def _score_general_candidates(
    img_720: np.ndarray,
    center_x: int,
    *,
    candidate_ids: set[str] | None = None,
    faces_map: dict[str, list[np.ndarray]] | None = None,
) -> dict[str, float]:
    """Compute best template score for each candidate general ID inside `将领信息`."""
    iw = img_720.shape[1]
    x0 = max(0, center_x - 440)
    x1 = min(iw, center_x - 155)
    roi = img_720[185:485, x0:x1]
    if roi.size == 0:
        return {}

    use_default = faces_map is None
    faces = _load_roster_faces() if use_default else faces_map
    ids_to_check = [gid for gid in faces if not candidate_ids or gid in candidate_ids]
    if not ids_to_check:
        ids_to_check = list(faces.keys())

    # Two-stage 0.25x coarse-to-fine pruning + multi-core exact 1.0x refinement:
    # OpenCV matchTemplate releases the GIL, turning 309 full-res FFTs (~1.45s) into ~45ms.
    if use_default and len(ids_to_check) > 12 and roi.shape[0] >= 64 and roi.shape[1] >= 64:
        coarse_map = _load_roster_faces_coarse()
        roi_quarter = cv2.resize(
            roi,
            (roi.shape[1] // 4, roi.shape[0] // 4),
            interpolation=cv2.INTER_AREA,
        )
        pool = _get_face_pool()
        coarse_pairs = pool.map(
            lambda gid: (gid, _match_best_template(roi_quarter, coarse_map[gid])),
            ids_to_check,
        )
        coarse_scores = {gid: sc for gid, sc in coarse_pairs if sc >= 0.0}
        if not coarse_scores:
            return {}
        top_ids = sorted(coarse_scores, key=coarse_scores.__getitem__, reverse=True)[:10]
        refine_ids = list(set(top_ids) | {gid for gid, sc in coarse_scores.items() if sc >= 0.72})
        refined_pairs = pool.map(
            lambda gid: (gid, _match_best_template(roi, faces[gid])),
            refine_ids,
        )
        scores = dict(coarse_scores)
        for gid, sc in refined_pairs:
            if sc >= 0.0:
                scores[gid] = sc
        return scores

    scores = {}
    for gid in ids_to_check:
        sc = _match_best_template(roi, faces[gid])
        if sc >= 0.0:
            scores[gid] = sc
    return scores


def identify_general_in_detail_modal(
    img_720: np.ndarray,
    center_x: int,
    *,
    candidate_ids: set[str] | None = None,
    min_score: float = 0.72,
    faces_map: dict[str, list[np.ndarray]] | None = None,
) -> tuple[str | None, float]:
    """Identify which general is open inside the `将领信息` modal without OCR."""
    scores = _score_general_candidates(
        img_720, center_x, candidate_ids=candidate_ids, faces_map=faces_map
    )
    if not scores:
        return None, 0.0
    best_id = max(scores, key=lambda k: scores[k])
    best_score = scores[best_id]
    if best_score < min_score:
        return None, max(0.0, best_score)
    return best_id, best_score


def assign_unique_generals(
    captured_scores: list[dict[str, float]],
    *,
    min_score: float = 0.76,
) -> dict[int, tuple[str, float]]:
    """Globally assign captured detail modals to unique general IDs by descending score."""
    pairs: list[tuple[float, int, str]] = []
    for idx, scores in enumerate(captured_scores):
        for gid, sc in scores.items():
            if sc >= min_score:
                pairs.append((sc, idx, gid))
    pairs.sort(reverse=True)

    assigned: dict[int, tuple[str, float]] = {}
    used_ids: set[str] = set()
    for sc, idx, gid in pairs:
        if idx in assigned or gid in used_ids:
            continue
        assigned[idx] = (gid, sc)
        used_ids.add(gid)
    return assigned


def _is_recruit_modal_open(img_720: np.ndarray) -> tuple[bool, tuple[int, int] | None]:
    tpl = _load_recruit_title()
    if tpl is None:
        return False, None
    strip = img_720[15:95, :]
    if strip.shape[0] < tpl.shape[0] or strip.shape[1] < tpl.shape[1]:
        return False, None
    res = cv2.matchTemplate(strip, tpl, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    if max_val < 0.80:
        return False, None
    cx = max_loc[0] + tpl.shape[1] // 2
    cy = 15 + max_loc[1] + tpl.shape[0] // 2
    return True, (int(cx), int(cy))


def merge_general_details_into_payload(
    payload: dict[str, Any],
    details_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Attach `actual_stars` and `actual_skills` to matching generals in payload."""
    if not details_by_id:
        return payload
    gen_list = payload.get("generals")
    if isinstance(gen_list, dict):
        # account_box.json structure
        items = gen_list.get("list", [])
    elif isinstance(gen_list, list):
        # owned_generals.json structure
        items = gen_list
    else:
        return payload

    merged = 0
    for item in items:
        gid = item.get("id", "")
        detail = details_by_id.get(gid)
        if detail is None:
            continue
        item["actual_stars"] = detail["stars"]
        item["actual_skills"] = detail["skills"]
        merged += 1

    payload["actual_details_scanned_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    payload["actual_details_count"] = merged
    return payload


def _grab_720(controller: Any) -> tuple[np.ndarray, float] | None:
    try:
        controller.post_screencap().wait()
        img = controller.cached_image
    except Exception:
        img = getattr(controller, "cached_image", None)
    if img is None or img.size == 0:
        return None
    scale = img.shape[0] / 720.0
    return _normalize_to_720p(img), scale


def _click_720(controller: Any, x: float, y: float, scale: float, wait: float = 0.45) -> None:
    controller.post_click(int(round(x * scale)), int(round(y * scale))).wait()
    time.sleep(wait)


def _swipe_720(
    controller: Any,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    scale: float,
    duration_ms: int = 300,
    wait: float = 0.65,
) -> None:
    controller.post_swipe(
        int(round(x1 * scale)),
        int(round(y1 * scale)),
        int(round(x2 * scale)),
        int(round(y2 * scale)),
        duration_ms,
    ).wait()
    time.sleep(wait)


def _slot_has_portrait(img_720: np.ndarray, cx: int) -> bool:
    """Return True if a real owned general portrait (not a locked/empty silhouette) sits at `cx`."""
    iw = img_720.shape[1]
    x0 = max(0, cx - 60)
    x1 = min(iw, cx + 60)
    if x1 <= x0:
        return False
    sub = img_720[320:510, x0:x1]
    hsv = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
    # Locked/empty silhouettes have literally 0 pixels with (V > 90 & S > 35); real portraits have 788..5886+.
    lit_color = int(((hsv[:, :, 2] > 90) & (hsv[:, :, 1] > 35)).sum())
    return lit_color > 400


def _position_on_first_owned(controller: Any, img: np.ndarray, scale: float) -> tuple[np.ndarray, float, bool]:
    """Scroll smartly to the leftmost unlocked owned general (handles any number of locked HQ slots)."""
    iw = img.shape[1]
    mid_x = iw // 2

    # Step 1: If center already has a portrait, scroll left only while left neighbor still has a portrait.
    for _ in range(20):
        if not _slot_has_portrait(img, mid_x):
            break
        if not _slot_has_portrait(img, mid_x - 195):
            break
        _swipe_720(controller, max(80, mid_x - 360), 420, min(iw - 80, mid_x + 360), 420, scale, 300, 0.6)
        snap = _grab_720(controller)
        if snap is None:
            return img, scale, False
        img, scale = snap

    # Step 2: If we overshot into locked silhouettes on the left (center empty), swipe right until a portrait appears!
    for _ in range(8):
        if _slot_has_portrait(img, mid_x):
            break
        # Check if right-side visible slots already have a real portrait we can tap straight into.
        found_right = False
        for off_x in (195, 390):
            if _slot_has_portrait(img, mid_x + off_x):
                _click_720(controller, mid_x + off_x, 420, scale, 0.6)
                snap = _grab_720(controller)
                if snap is not None:
                    img, scale = snap
                found_right = True
                break
        if found_right and _slot_has_portrait(img, mid_x):
            break
        # Otherwise swipe right-to-left (finger moves left -> right portraits come in)
        _swipe_720(controller, min(iw - 80, mid_x + 360), 420, max(80, mid_x - 360), 420, scale, 320, 0.65)
        snap = _grab_720(controller)
        if snap is None:
            return img, scale, False
        img, scale = snap

    # Step 3: Fine-step left 1 slot at a time so we truly start on the very first owned general.
    for _ in range(10):
        left_near = _slot_has_portrait(img, mid_x - 195)
        left_far = _slot_has_portrait(img, mid_x - 390)
        left_edge = _slot_has_portrait(img, mid_x - 540)
        if not left_near and not left_far and not left_edge:
            break
        tap_off = -195 if left_near else (-390 if left_far else -540)
        _click_720(controller, mid_x + tap_off, 420, scale, 0.75)
        snap = _grab_720(controller)
        if snap is None:
            break
        img, scale = snap

    return img, scale, _slot_has_portrait(img, mid_x) or _slot_has_portrait(img, mid_x - 45)


def _nameplate_crop(img_720: np.ndarray, center_x: int) -> np.ndarray:
    iw = img_720.shape[1]
    x0 = max(0, center_x - 400)
    x1 = min(iw, center_x - 200)
    return img_720[164:194, x0:x1]


def _same_plate(a: np.ndarray, b: np.ndarray) -> bool:
    if a.shape != b.shape or a.size == 0:
        return False
    return float(cv2.matchTemplate(a, b, cv2.TM_CCOEFF_NORMED).max()) > 0.96


def _resolve_owned_json_targets(params: dict[str, Any]) -> list[Path]:
    return resolve_output_targets("owned_generals.json", params, project_root=PROJECT_ROOT)


class ScanOwnedGeneralDetailsAction(CustomAction):
    """[Deprecated] Legacy Python carousel scanner superseded by pure-JSON `scan_general_details.json`.

    Kept registered for backward compatibility with custom pipelines and unit tests.
    """

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        global _LAST_SCANNED_DETAILS
        clear_last_scanned_details()
        params = parse_json_param(getattr(argv, "custom_action_param", None))

        controller = context.tasker.controller
        snap = _grab_720(controller)
        if snap is None:
            return CustomAction.RunResult(success=True)

        img, scale = snap
        iw = img.shape[1]
        mid_x = iw // 2

        # Respect `扫描后关闭招募窗口 = 否`: if Recruit modal is still open, do not disturb it.
        recruit_open, _ = _is_recruit_modal_open(img)
        if recruit_open:
            return CustomAction.RunResult(success=True)


        targets = _resolve_owned_json_targets(params)
        payload: dict[str, Any] = {}
        for t in targets:
            if t.exists():
                try:
                    payload = json.loads(t.read_text(encoding="utf-8"))
                    break
                except Exception as exc:
                    print(f"[WC4_DetailScan] 读取已有 {t} 失败: {exc}", file=sys.stderr)

        owned_ids: set[str] = {
            g.get("id", "") for g in payload.get("generals", []) if isinstance(g, dict) and g.get("id")
        }
        target_count = len(owned_ids) if owned_ids else int(params.get("max_generals", 34))

        # Smartly position on the leftmost unlocked owned general (zero blind overscrolling).
        if not find_modal_center_x(img):
            img, scale, ok_pos = _position_on_first_owned(controller, img, scale)
            if not ok_pos:
                return CustomAction.RunResult(success=True)

            # Tap slightly left of center (mid_x - 45) so when leftmost portrait stops slightly left of mid_x
            # (e.g. Schmidhuber at x≈600 on 1280p), we open slot #1 instead of slot #2.
            _click_720(controller, mid_x - 45, 420, scale, 0.7)
            snap = _grab_720(controller)
            if snap is None:
                return CustomAction.RunResult(success=True)

            img, scale = snap
            if not find_modal_center_x(img):
                # Fallback: if first tap only centered the portrait, tap once more to open its detail modal.
                _click_720(controller, mid_x, 420, scale, 0.7)
                snap = _grab_720(controller)
                if snap is None:
                    return CustomAction.RunResult(success=True)

                img, scale = snap
                if not find_modal_center_x(img):
                    return CustomAction.RunResult(success=True)


        captured_records: list[dict[str, Any]] = []
        captured_scores: list[dict[str, float]] = []
        seen_plates: list[np.ndarray] = []
        dup_streak = 0
        last_cx = mid_x
        max_steps = min(120, max(target_count + 10, 18))

        for step in range(max_steps):
            if step > 0:
                # Close previous modal using its dynamic anchor `last_cx` and check right neighbor BEFORE tapping `+`!
                _click_720(controller, last_cx - 437, 130, scale, 0.45)
                hq_snap = _grab_720(controller)
                if hq_snap is None:
                    break
                hq_img, scale = hq_snap
                if not _slot_has_portrait(hq_img, mid_x + 195):
                    break
                _click_720(controller, mid_x + 195, 420, scale, 0.6)   # center right neighbor
                _click_720(controller, mid_x, 420, scale, 0.65)        # open detail modal
                snap = _grab_720(controller)
                if snap is None:
                    break
                img, scale = snap

            # Safety guard if Recruit modal ever appears unexpectedly.
            rec_open, rec_xy = _is_recruit_modal_open(img)
            if rec_open and rec_xy is not None:
                _click_720(controller, rec_xy[0] - 425, rec_xy[1] + 20, scale, 0.55)
                break

            info = analyze_general_detail(img)
            if not info.get("in_detail_modal"):
                break

            cx = info["modal_center_x"]
            last_cx = cx
            plate = _nameplate_crop(img, cx)
            if any(_same_plate(plate, sp) for sp in seen_plates):
                dup_streak += 1
                if dup_streak >= 3:
                    _click_720(controller, cx - 437, 130, scale, 0.35)
                    break
                continue

            dup_streak = 0
            seen_plates.append(plate)
            scores = _score_general_candidates(img, cx, candidate_ids=owned_ids or None)
            captured_records.append(info)
            captured_scores.append(scores)
            # Do NOT break early at len(owned_ids): accounts with unlisted purple generals have
            # more HQ slots than Recruit tabs; let `_slot_has_portrait` stop cleanly at list end.
        else:
            snap = _grab_720(controller)
            if snap is not None:
                cur_hit = find_modal_center_x(snap[0])
                if cur_hit is not None:
                    _click_720(controller, cur_hit[0] - 437, 130, snap[1], 0.35)

        assignments = assign_unique_generals(captured_scores)
        details_by_id: dict[str, dict[str, Any]] = {}
        for idx, (gid, sc) in sorted(assignments.items()):
            info = captured_records[idx]
            details_by_id[gid] = {
                "stars": info["stars"],
                "skills": info["skills"],
            }
            stars_fmt = "/".join(
                str(info["stars"][k]["current"])
                for k in ("infantry", "armor", "artillery", "navy", "air", "marching")
            )
            sk_fmt = ", ".join(f"{s['name_cn']}Lv{s['level']}" for s in info["skills"])
            print(
                f"[WC4_DetailScan {len(details_by_id):02d}/{target_count}] {gid} ({sc:.3f}): stars={stars_fmt} | {sk_fmt}",
                flush=True,
            )

        if details_by_id:
            _LAST_SCANNED_DETAILS = (scan_task_id(argv), details_by_id)
            if payload:
                merge_general_details_into_payload(payload, details_by_id)
                raw_json = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
                for t in targets:
                    if t.exists():
                        atomic_write_text(t, raw_json)

        return CustomAction.RunResult(success=True)


class ExportGeneralDetailsAction(CustomAction):
    """Merge matching log details into owned_generals.json.

    Only a successful write may populate the Box cache or suppress the fallback.
    """

    def run(
        self,
        context: Context,
        argv: CustomAction.RunArg,
    ) -> CustomAction.RunResult:
        global _LAST_SCANNED_DETAILS
        del context
        clear_last_scanned_details()
        params = parse_json_param(getattr(argv, "custom_action_param", None))
        log_override = params.get("log_path")
        log_path = Path(log_override) if log_override else find_maafw_log(PROJECT_ROOT)
        if log_path is None or not log_path.is_file():
            return CustomAction.RunResult(success=False)

        try:
            parsed = parse_maafw_log(
                log_path.read_text(encoding="utf-8", errors="replace"),
                mode="general_details",
            )
        except Exception as exc:
            print(f"[WC4_ExportGeneralDetails] 解析日志失败，回退至外部导出脚本: {exc}", file=sys.stderr)
            return CustomAction.RunResult(success=False)

        details_by_id = parsed["details_by_id"]
        if not details_by_id:
            return CustomAction.RunResult(success=False)

        targets = _resolve_owned_json_targets(params)
        merged_any = False
        for t in targets:
            if not t.exists():
                continue
            try:
                payload = json.loads(t.read_text(encoding="utf-8"))
                if not isinstance(payload, dict) or not isinstance(payload.get("generals"), list):
                    continue
                merge_general_details_into_payload(payload, details_by_id)
                if not payload.get("actual_details_count"):
                    continue
                atomic_write_text(t, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
                merged_any = True
            except Exception as exc:
                print(f"[WC4_ExportGeneralDetails] 合并写入 {t} 失败: {exc}", file=sys.stderr)

        if merged_any:
            _LAST_SCANNED_DETAILS = (scan_task_id(argv), details_by_id)
        else:
            print("[WC4_ExportGeneralDetails] 未能将实机详情写入已有将领清单", file=sys.stderr)
        return CustomAction.RunResult(success=merged_any)
