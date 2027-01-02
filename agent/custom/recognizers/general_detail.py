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

from agent.custom._common import PROJECT_ROOT, find_existing_path, imread_unicode
from agent.custom.game_data import get_general_skill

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
    return find_existing_path(HQ_IMG_CANDIDATES, expect_dir=True)


def _imread_unicode(path: Path, flags: int | None = None) -> np.ndarray | None:
    return imread_unicode(path, flags)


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


@lru_cache(maxsize=1)
def _load_default_skill_matrix() -> tuple[tuple[int, int], np.ndarray] | None:
    """Precompute transposed zero-mean unit-norm float32 matrix `(H*W, N)` for L2-resident BLAS SGEMM."""
    stpls = load_skill_templates()
    if not stpls:
        return None
    shape0 = stpls[0]["gold"].shape
    if any(item["gold"].shape != shape0 for item in stpls):
        return None
    mat = np.stack([item["gold"].astype(np.float32).ravel() for item in stpls], axis=0)
    mat -= mat.mean(axis=1, keepdims=True)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    np.divide(mat, norms, out=mat, where=norms > 1e-12)
    return shape0, np.ascontiguousarray(mat.T)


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
    sh, sw = strip.shape[:2]
    th, tw = tpl.shape[:2]
    if sh < th or sw < tw:
        return None

    # Fast path: the modal title is horizontally near screen center on both 16:9 and 20:9.
    # Search a narrow center band (~3x fewer pixels) first, falling back to full width if shifted.
    band_half = max(220, tw)
    cx_mid = sw // 2
    bx0 = max(0, cx_mid - band_half)
    bx1 = min(sw, cx_mid + band_half)
    if bx1 - bx0 >= tw:
        res_band = cv2.matchTemplate(strip[:, bx0:bx1], tpl, cv2.TM_CCOEFF_NORMED)
        _, band_val, _, band_loc = cv2.minMaxLoc(res_band)
        if band_val >= threshold:
            return int(bx0 + band_loc[0] + tw // 2), float(band_val)

    res = cv2.matchTemplate(strip, tpl, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    if max_val < threshold:
        return None
    cx = max_loc[0] + tw // 2
    return int(cx), float(max_val)


def _count_components(mask: np.ndarray) -> int:
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n <= 1:
        return 0
    w = stats[1:, 2]
    h = stats[1:, 3]
    a = stats[1:, 4]
    return int(np.count_nonzero((w >= 12) & (w <= 36) & (h >= 12) & (h <= 36) & (a >= 100) & (a <= 800)))


def detect_stars(
    img_720: np.ndarray,
    center_x: int,
    *,
    hsv: np.ndarray | None = None,
) -> dict[str, dict[str, int]]:
    """Count lit (copper/silver/gold) stars and visible empty dark stars across all 6 cells."""
    iw = img_720.shape[1]
    if hsv is not None:
        hsv_img = hsv
        base_x = 0
        base_y = 0
    else:
        # Convert only the star-grid bounding region (~106k px) instead of the entire 720p frame (~922k px).
        base_x = max(0, center_x - 70)
        end_x = min(iw, center_x + 475)
        base_y = 180
        hsv_img = cv2.cvtColor(img_720[base_y:376, base_x:end_x], cv2.COLOR_BGR2HSV)

    # Estimate clean background V from right edge of the top infantry cell
    bg_x0 = max(base_x, min(iw - 40, center_x + 120)) - base_x
    bg_v = float(np.median(hsv_img[195 - base_y : 225 - base_y, bg_x0 : bg_x0 + 40, 2]))

    out: dict[str, dict[str, int]] = {}
    for branch, (ox0, y0, ox1, y1) in STAR_CELL_OFFSETS:
        x0 = max(0, center_x + ox0)
        x1 = min(iw, center_x + ox1)
        if x1 <= x0:
            out[branch] = {"current": 0, "empty_visible": 0}
            continue
        shsv = hsv_img[y0 - base_y : y1 - base_y, x0 - base_x : x1 - base_x]
        v_ch = shsv[:, :, 2]
        s_ch = shsv[:, :, 1]
        lit_mask = ((v_ch > 125) & ((s_ch < 80) | (s_ch > 120))).astype(np.uint8)
        dark_mask = (v_ch < bg_v - 14.0).astype(np.uint8)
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
    *,
    v_roi: np.ndarray | None = None,
) -> tuple[int | None, float]:
    if not lv_templates:
        return None, 0.0
    if v_roi is not None:
        if v_roi.size == 0:
            return None, 0.0
        mask = (v_roi > 165).astype(np.uint8) * 255
    else:
        roi = img_720[538:565, cx + 2 : cx + 27]
        if roi.size == 0:
            return None, 0.0
        v = cv2.max(cv2.max(roi[:, :, 0], roi[:, :, 1]), roi[:, :, 2])
        mask = (v > 165).astype(np.uint8) * 255

    mh, mw = mask.shape
    max_th = max(t.shape[0] for t in lv_templates.values())
    max_tw = max(t.shape[1] for t in lv_templates.values())
    pad_y = max(0, (max_th - mh) + 2)
    pad_x = max(0, (max_tw - mw) + 2)
    padded = cv2.copyMakeBorder(mask, 2, pad_y + 2, 2, pad_x + 2, cv2.BORDER_CONSTANT, value=0)

    best_lv: int | None = None
    best_score = -1.0
    for lv, tpl in lv_templates.items():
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


def _match_skill_emblems_batched(
    patches: list[np.ndarray],
    skill_templates: list[dict[str, Any]],
    wt_info: tuple[tuple[int, int], np.ndarray],
    threshold: float,
) -> list[tuple[dict[str, Any] | None, float]]:
    """Exact TM_CCOEFF_NORMED for all active slots x all skill templates via 1 integral + BLAS SGEMM."""
    (th, tw), wt = wt_info
    n = len(patches)
    ph, pw = patches[0].shape
    oh = ph - th + 1
    ow = pw - tw + 1
    inv_area = 1.0 / float(th * tw)

    P = np.asarray(patches, dtype=np.float32)
    s1 = np.zeros((n, ph + 1, pw + 1), dtype=np.float64)
    s2 = np.zeros((n, ph + 1, pw + 1), dtype=np.float64)
    np.cumsum(P, axis=1, out=s1[:, 1:, 1:])
    np.cumsum(s1[:, 1:, 1:], axis=2, out=s1[:, 1:, 1:])
    P2 = P.astype(np.float64)
    P2 *= P2
    np.cumsum(P2, axis=1, out=s2[:, 1:, 1:])
    np.cumsum(s2[:, 1:, 1:], axis=2, out=s2[:, 1:, 1:])

    b1 = s1[:, th:, tw:] - s1[:, :-th, tw:] - s1[:, th:, :-tw] + s1[:, :-th, :-tw]
    b2 = s2[:, th:, tw:] - s2[:, :-th, tw:] - s2[:, th:, :-tw] + s2[:, :-th, :-tw]
    var = np.maximum(b2 - (b1 * b1) * inv_area, 0.0)
    denom = np.sqrt(var)
    inv_denom = np.zeros_like(denom, dtype=np.float32)
    nz = denom > 1e-6
    inv_denom[nz] = (1.0 / denom[nz]).astype(np.float32)

    X = np.empty((n, oh, ow, th, tw), dtype=np.float32)
    for dy in range(oh):
        for dx in range(ow):
            X[:, dy, dx] = P[:, dy : dy + th, dx : dx + tw]

    dots = (X.reshape(n * oh * ow, th * tw) @ wt).reshape(n, oh, ow, wt.shape[1])
    dots *= inv_denom[:, :, :, None]
    max_per_tpl = dots.max(axis=(1, 2))  # (n, num_templates)

    out: list[tuple[dict[str, Any] | None, float]] = []
    for i in range(n):
        row = max_per_tpl[i]
        best_idx = int(np.argmax(row))
        best_score = float(row[best_idx])
        if best_score < threshold:
            out.append((None, max(0.0, best_score)))
        else:
            out.append((skill_templates[best_idx], best_score))
    return out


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

    stars = detect_stars(img_720, center_x)

    use_default_stpls = skill_templates is None
    stpls = load_skill_templates() if use_default_stpls else skill_templates
    ltpls = lv_templates if lv_templates is not None else load_lv_templates()

    # Convert only the skill-row strip (y=425..565) to HSV instead of the whole 720p frame.
    strip_x0 = max(0, center_x + SLOT_OFFSETS_X[0] - 50)
    strip_x1 = min(iw, center_x + SLOT_OFFSETS_X[-1] + 58)
    strip_y0 = 425
    skill_hsv = (
        cv2.cvtColor(img_720[strip_y0:565, strip_x0:strip_x1], cv2.COLOR_BGR2HSV)
        if strip_x1 > strip_x0
        else None
    )

    active_slots: list[tuple[int, int, bool, bool, bool, int | None, float]] = []
    for idx, off_x in enumerate(SLOT_OFFSETS_X, 1):
        cx = center_x + off_x
        if skill_hsv is None or cx - 50 < 0 or cx + 58 > iw:
            continue

        lx = cx - strip_x0
        banner = skill_hsv[425 - strip_y0 : 485 - strip_y0, lx - 48 : lx + 48]
        bh, bs, bv = banner[:, :, 0], banner[:, :, 1], banner[:, :, 2]
        red_px = int(np.count_nonzero(((bh < 12) | (bh > 168)) & (bs > 120) & (bv > 90)))
        blue_px = int(np.count_nonzero((bh >= 95) & (bh <= 120) & (bs > 120) & (bv > 110)))
        if max(red_px, blue_px) < 250:
            continue

        is_customizable = red_px > blue_px

        lv_hsv = skill_hsv[535 - strip_y0 : 565 - strip_y0, lx - 25 : lx + 25]
        lh, ls, lv_v = lv_hsv[:, :, 0], lv_hsv[:, :, 1], lv_hsv[:, :, 2]
        green_txt = int(np.count_nonzero((lh >= 40) & (lh <= 80) & (ls > 130) & (lv_v > 150)))
        white_txt = int(np.count_nonzero((ls < 45) & (lv_v > 180)))
        medal_boosted = green_txt > white_txt

        arr_hsv = skill_hsv[535 - strip_y0 : 560 - strip_y0, lx + 30 : lx + 58]
        ah, as_, av = arr_hsv[:, :, 0], arr_hsv[:, :, 1], arr_hsv[:, :, 2]
        arr_px = int(np.count_nonzero((ah >= 40) & (ah <= 80) & (as_ > 150) & (av > 150)))
        upgradeable = arr_px >= 60

        v_roi = skill_hsv[538 - strip_y0 : 565 - strip_y0, lx + 2 : lx + 27, 2]
        level, lv_score = _read_skill_level(img_720, cx, ltpls, threshold=lv_threshold, v_roi=v_roi)
        active_slots.append((idx, cx, is_customizable, medal_boosted, upgradeable, level, lv_score))

    # Match all active skill emblems in a single batched BLAS SGEMM when shapes match the cached library.
    matched_results: list[tuple[dict[str, Any] | None, float]] = []
    if active_slots and stpls:
        wt_info = _load_default_skill_matrix() if use_default_stpls else None
        if wt_info is not None:
            th, tw = wt_info[0]
            patches = [
                _gold_luminance(img_720[EMBLEM_Y0 - 6 : EMBLEM_Y1 + 6, cx - EMBLEM_HALF_W - 6 : cx + EMBLEM_HALF_W + 6])
                for _, cx, *_ in active_slots
            ]
            p0_shape = patches[0].shape
            if p0_shape[0] >= th and p0_shape[1] >= tw and all(p.shape == p0_shape for p in patches):
                matched_results = _match_skill_emblems_batched(patches, stpls, wt_info, skill_threshold)
        if not matched_results:
            matched_results = [
                _match_skill_emblem(img_720, cx, stpls, threshold=skill_threshold)
                for _, cx, *_ in active_slots
            ]
    else:
        matched_results = [(None, 0.0)] * len(active_slots)

    skills: list[dict[str, Any]] = []
    for (idx, _cx, is_customizable, medal_boosted, upgradeable, level, lv_score), (matched, skill_score) in zip(
        active_slots, matched_results
    ):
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
