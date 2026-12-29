"""Route-B (zero OCR model) general detail modal recognizer for World Conqueror 4.

Analyzes the HQ `将领信息` modal (`1280x720` reference, dynamically anchored horizontally
for both 16:9 and 20:9 screens) using pure OpenCV + TemplateMatch:
- Counts actual current lit stars (copper/silver/gold) and visible empty star slots
  for all 6 branches (`infantry`, `artillery`, `armor`, `navy`, `air`, `marching`).
- Inspects up to 5 skill slots at fixed 115px intervals:
  - Skill identity via 40x40 pure-BGR full-emblem matching against `hq/skills/*.png`
    (gracefully returns `None` for uncaptured icons so templates can grow incrementally).
  - Skill level (`1..5`) via bright V-channel glyph matching (works identically for
    both white normal and green medal-boosted `Lv` labels).
  - `is_customizable` (red banner vs blue fixed banner).
  - `medal_boosted` (bright green `Lv` text vs white text).
  - `upgradeable` (presence of the green up-arrow next to `Lv`).
- Joins matched skills against `agent/data/skills_stats.json` via `game_data.py` to
  attach `skill_effect`, `activates_chance`, and remaining `medals_to_max`!
"""

from __future__ import annotations

import json
from functools import lru_cache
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
    from maa.custom_recognition import CustomRecognition
except ImportError:  # pragma: no cover - allow offline tools without maafw
    Context = Any  # type: ignore[misc,assignment]
    CustomRecognition = object  # type: ignore[misc,assignment]

from agent.custom.game_data import get_general_skill

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
HQ_IMG_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "hq",
    Path.cwd() / "resource" / "base" / "image" / "hq",
]

# Reference geometry for 1280x720 (modal center X = 640).
REF_CENTER_X = 640
SLOT_OFFSETS_X = (-65, 50, 165, 280, 395)  # 575, 690, 805, 920, 1035 at 1280px width
EMBLEM_Y0, EMBLEM_Y1 = 462, 502
EMBLEM_HALF_W = 20

STAR_CELL_OFFSETS: list[tuple[str, tuple[int, int, int, int]]] = [
    ("infantry", (-70, 180, 170, 240)),
    ("artillery", (235, 180, 475, 240)),
    ("armor", (-70, 248, 170, 308)),
    ("navy", (235, 248, 475, 308)),
    ("air", (-70, 316, 170, 376)),
    ("marching", (235, 316, 475, 376)),
]

DEFAULT_SKILL_THRESHOLD = 0.88
DEFAULT_LV_THRESHOLD = 0.72
DEFAULT_ANCHOR_THRESHOLD = 0.80


def _gold_luminance(bgr: np.ndarray) -> np.ndarray:
    """Color-invariant gold emblem channel: min(G, R) collapses both blue and red backgrounds."""
    return np.minimum(bgr[:, :, 1], bgr[:, :, 2]).astype(np.uint8)


def _find_hq_dir() -> Path | None:
    for p in HQ_IMG_CANDIDATES:
        if p.is_dir():
            return p
    return None


def _imread_unicode(path: Path, flags: int = cv2.IMREAD_COLOR) -> np.ndarray | None:
    if not path.exists():
        return None
    buf = np.fromfile(str(path), dtype=np.uint8)
    if buf.size == 0:
        return None
    return cv2.imdecode(buf, flags)


@lru_cache(maxsize=1)
def load_title_anchor() -> np.ndarray | None:
    hq_dir = _find_hq_dir()
    if hq_dir is None:
        return None
    return _imread_unicode(hq_dir / "title_general_info.png", cv2.IMREAD_COLOR)


@lru_cache(maxsize=1)
def load_lv_templates() -> dict[int, np.ndarray]:
    hq_dir = _find_hq_dir()
    if hq_dir is None:
        return {}
    out: dict[int, np.ndarray] = {}
    for lv in range(1, 6):
        img = _imread_unicode(hq_dir / "skill_lv" / f"lv_{lv}.png", cv2.IMREAD_GRAYSCALE)
        if img is not None:
            out[lv] = img
    return out


@lru_cache(maxsize=1)
def load_skill_templates() -> list[dict[str, Any]]:
    hq_dir = _find_hq_dir()
    if hq_dir is None:
        return []
    catalog_path = hq_dir / "skills" / "catalog.json"
    if not catalog_path.exists():
        return []
    entries = json.loads(catalog_path.read_text(encoding="utf-8"))
    loaded: list[dict[str, Any]] = []
    for item in entries:
        sid = item.get("id", "")
        img = _imread_unicode(hq_dir / "skills" / f"{sid}.png", cv2.IMREAD_COLOR)
        if img is not None:
            loaded.append({**item, "image": img, "gold": _gold_luminance(img)})
    return loaded


def _normalize_to_720p(image: np.ndarray) -> np.ndarray:
    h, w = image.shape[:2]
    if h == 720:
        return image
    scale = 720.0 / float(h)
    return cv2.resize(image, (int(round(w * scale)), 720), interpolation=cv2.INTER_AREA)


def find_modal_center_x(
    img_720: np.ndarray,
    anchor: np.ndarray | None = None,
    *,
    threshold: float = DEFAULT_ANCHOR_THRESHOLD,
) -> tuple[int, float] | None:
    """Locate `将领信息` modal horizontal center on 720p frame (supports 16:9 and 20:9)."""
    tpl = anchor if anchor is not None else load_title_anchor()
    if tpl is None:
        return None
    strip = img_720[95:175, :]
    if strip.shape[0] < tpl.shape[0] or strip.shape[1] < tpl.shape[1]:
        return None
    res = cv2.matchTemplate(strip, tpl, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    if max_val < threshold:
        return None
    cx = max_loc[0] + tpl.shape[1] // 2
    return int(cx), float(max_val)


def _count_components(mask: np.ndarray) -> int:
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    return sum(
        1
        for i in range(1, n)
        if 12 <= stats[i][2] <= 36 and 12 <= stats[i][3] <= 36 and 100 <= stats[i][4] <= 800
    )


def detect_stars(img_720: np.ndarray, center_x: int) -> dict[str, dict[str, int]]:
    """Count lit (copper/silver/gold) stars and visible empty dark stars across all 6 cells."""
    hsv = cv2.cvtColor(img_720, cv2.COLOR_BGR2HSV)
    # Estimate clean background V from right edge of the top infantry cell
    bg_x0 = max(0, min(img_720.shape[1] - 40, center_x + 120))
    bg_v = float(np.median(hsv[195:225, bg_x0 : bg_x0 + 40, 2]))

    out: dict[str, dict[str, int]] = {}
    iw = img_720.shape[1]
    for branch, (ox0, y0, ox1, y1) in STAR_CELL_OFFSETS:
        x0 = max(0, center_x + ox0)
        x1 = min(iw, center_x + ox1)
        if x1 <= x0:
            out[branch] = {"current": 0, "empty_visible": 0}
            continue
        shsv = hsv[y0:y1, x0:x1]
        lit_mask = ((shsv[:, :, 2] > 125) & ((shsv[:, :, 1] < 80) | (shsv[:, :, 1] > 120))).astype(np.uint8)
        dark_mask = (shsv[:, :, 2] < bg_v - 14.0).astype(np.uint8)
        out[branch] = {
            "current": _count_components(lit_mask),
            "empty_visible": _count_components(dark_mask),
        }
    return out


def _read_skill_level(
    img_720: np.ndarray,
    cx: int,
    lv_templates: dict[int, np.ndarray],
    threshold: float,
) -> tuple[int | None, float]:
    roi = img_720[538:565, cx + 2 : cx + 27]
    if roi.size == 0 or not lv_templates:
        return None, 0.0
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    mask = (hsv[:, :, 2] > 165).astype(np.uint8) * 255

    best_lv: int | None = None
    best_score = -1.0
    for lv, tpl in lv_templates.items():
        mh, mw = mask.shape
        th, tw = tpl.shape
        pad_y = max(0, (th - mh) + 2)
        pad_x = max(0, (tw - mw) + 2)
        padded = cv2.copyMakeBorder(mask, 2, pad_y + 2, 2, pad_x + 2, cv2.BORDER_CONSTANT, value=0)
        res = cv2.matchTemplate(padded, tpl, cv2.TM_CCOEFF_NORMED)
        score = float(res.max())
        if score > best_score:
            best_score = score
            best_lv = lv
    if best_score < threshold:
        return None, max(0.0, best_score)
    return best_lv, best_score


def _match_skill_emblem(
    img_720: np.ndarray,
    cx: int,
    skill_templates: list[dict[str, Any]],
    threshold: float,
) -> tuple[dict[str, Any] | None, float]:
    search = img_720[EMBLEM_Y0 - 6 : EMBLEM_Y1 + 6, cx - EMBLEM_HALF_W - 6 : cx + EMBLEM_HALF_W + 6]
    if search.size == 0 or not skill_templates:
        return None, 0.0
    search_gold = _gold_luminance(search)

    best_item: dict[str, Any] | None = None
    best_score = -1.0
    for item in skill_templates:
        tpl_gold = item.get("gold")
        if tpl_gold is None:
            tpl_gold = _gold_luminance(item["image"])
        if search_gold.shape[0] < tpl_gold.shape[0] or search_gold.shape[1] < tpl_gold.shape[1]:
            continue
        res = cv2.matchTemplate(search_gold, tpl_gold, cv2.TM_CCOEFF_NORMED)
        score = float(res.max())
        if score > best_score:
            best_score = score
            best_item = item
    if best_score < threshold:
        return None, max(0.0, best_score)
    return best_item, best_score


def _build_skill_stats_lookup(title_en: str, level: int | None) -> dict[str, Any] | None:
    meta = get_general_skill(title_en)
    if not meta:
        return None
    levels = meta.get("levels", [])
    cur_info = next((lv for lv in levels if lv.get("level") == level), None) if level else None
    medals_to_max = 0
    if level is not None:
        # Cost of upgrading from `level` -> 5 is sum of `cost_medal` for levels `level+1 .. 5` (if present).
        for lv in levels:
            lv_num = int(lv.get("level", 0))
            if lv_num > level and isinstance(lv.get("cost_medal"), (int, float)):
                medals_to_max += int(lv["cost_medal"])
    return {
        "skill_effect": cur_info.get("skill_effect") if cur_info else None,
        "activates_chance": cur_info.get("activates_chance") if cur_info else None,
        "description_en": cur_info.get("description_en", "") if cur_info else "",
        "medals_to_max": medals_to_max if level is not None else None,
    }


def analyze_general_detail(
    image: np.ndarray,
    *,
    skill_templates: list[dict[str, Any]] | None = None,
    lv_templates: dict[int, np.ndarray] | None = None,
    anchor: np.ndarray | None = None,
    skill_threshold: float = DEFAULT_SKILL_THRESHOLD,
    lv_threshold: float = DEFAULT_LV_THRESHOLD,
    anchor_threshold: float = DEFAULT_ANCHOR_THRESHOLD,
    require_anchor: bool = True,
) -> dict[str, Any]:
    """Extract live stars and up to 5 skill slots from a `将领信息` modal screenshot."""
    if image is None or image.size == 0:
        return {"in_detail_modal": False, "stars": {}, "skills": []}

    img_720 = _normalize_to_720p(image)
    ih, iw = img_720.shape[:2]

    anchor_hit = find_modal_center_x(img_720, anchor=anchor, threshold=anchor_threshold)
    if anchor_hit is None:
        if require_anchor:
            return {"in_detail_modal": False, "stars": {}, "skills": []}
        center_x = iw // 2
        anchor_score = 0.0
    else:
        center_x, anchor_score = anchor_hit

    hsv = cv2.cvtColor(img_720, cv2.COLOR_BGR2HSV)
    stars = detect_stars(img_720, center_x)

    stpls = skill_templates if skill_templates is not None else load_skill_templates()
    ltpls = lv_templates if lv_templates is not None else load_lv_templates()

    skills: list[dict[str, Any]] = []
    for idx, off_x in enumerate(SLOT_OFFSETS_X, 1):
        cx = center_x + off_x
        if cx - 50 < 0 or cx + 58 > iw:
            continue

        banner = hsv[425:485, cx - 48 : cx + 48]
        red_px = int((((banner[:, :, 0] < 12) | (banner[:, :, 0] > 168)) & (banner[:, :, 1] > 120) & (banner[:, :, 2] > 90)).sum())
        blue_px = int(((banner[:, :, 0] >= 95) & (banner[:, :, 0] <= 120) & (banner[:, :, 1] > 120) & (banner[:, :, 2] > 110)).sum())
        if max(red_px, blue_px) < 250:
            continue

        is_customizable = red_px > blue_px

        lv_hsv = hsv[535:565, cx - 25 : cx + 25]
        green_txt = int(((lv_hsv[:, :, 0] >= 40) & (lv_hsv[:, :, 0] <= 80) & (lv_hsv[:, :, 1] > 130) & (lv_hsv[:, :, 2] > 150)).sum())
        white_txt = int(((lv_hsv[:, :, 1] < 45) & (lv_hsv[:, :, 2] > 180)).sum())
        medal_boosted = green_txt > white_txt

        arr_hsv = hsv[535:560, cx + 30 : cx + 58]
        arr_px = int(((arr_hsv[:, :, 0] >= 40) & (arr_hsv[:, :, 0] <= 80) & (arr_hsv[:, :, 1] > 150) & (arr_hsv[:, :, 2] > 150)).sum())
        upgradeable = arr_px >= 60

        level, lv_score = _read_skill_level(img_720, cx, ltpls, threshold=lv_threshold)
        matched, skill_score = _match_skill_emblem(img_720, cx, stpls, threshold=skill_threshold)

        entry: dict[str, Any] = {
            "slot": idx,
            "id": matched["id"] if matched else None,
            "title_en": matched["title_en"] if matched else None,
            "name_cn": matched["name_cn"] if matched else "未知技能",
            "match_score": round(skill_score, 4),
            "level": level,
            "level_score": round(lv_score, 4),
            "is_customizable": is_customizable,
            "medal_boosted": medal_boosted,
            "upgradeable": upgradeable,
        }
        if matched:
            stats = _build_skill_stats_lookup(matched["title_en"], level)
            if stats is not None:
                entry["stats"] = stats
        skills.append(entry)

    return {
        "in_detail_modal": True,
        "modal_center_x": center_x,
        "anchor_score": round(anchor_score, 4),
        "stars": stars,
        "skills": skills,
    }


class GeneralDetailRecognizer(CustomRecognition):
    """MaaFramework CustomRecognition adapter for the `将领信息` modal."""

    def analyze(
        self,
        context: Context,
        argv: CustomRecognition.AnalyzeArg,
    ) -> CustomRecognition.AnalyzeResult:
        result = analyze_general_detail(argv.image)
        if not result.get("in_detail_modal"):
            return CustomRecognition.AnalyzeResult(box=None, detail=result)
        cx = result["modal_center_x"]
        box = (max(0, cx - 460), 110, 920, 480)
        return CustomRecognition.AnalyzeResult(box=box, detail=result)
