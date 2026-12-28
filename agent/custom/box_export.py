"""Custom actions to capture WC4 top-bar resources and export full Account Box (JSON + Markdown)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from maa.context import Context
from maa.custom_action import CustomAction

from agent.custom.elite_export import build_elite_forces_payload, load_elite_catalog
from agent.custom.generals_export import build_owned_generals_payload, load_roster

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DIGITS_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "hq" / "digits",
    Path.cwd() / "resource" / "base" / "image" / "hq" / "digits",
]
HQ_ANCHOR_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "hq" / "badge_hq_lv.png",
    Path.cwd() / "resource" / "base" / "image" / "hq" / "badge_hq_lv.png",
]

# In-memory cache shared between WC4_CaptureTopBarResources and WC4_ExportAccountBox in the same run.
_LAST_TOPBAR_SNAPSHOT: dict[str, Any] = {}

TIER_CN = {"gold": "金将", "silver": "银将", "bronze": "铜将"}
ROLE_CN = {
    "tank": "坦克",
    "artillery": "火炮",
    "infantry": "步兵",
    "navy": "海军",
    "air": "空军",
}
ELITE_CAT_CN = {
    "infantry": "步兵",
    "armor": "装甲",
    "artillery": "火炮",
    "navy": "舰船",
    "air": "空军",
}


def _imread_unicode(path: Path) -> np.ndarray | None:
    if not path.exists():
        return None
    buf = np.fromfile(str(path), dtype=np.uint8)
    if buf.size == 0:
        return None
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def _find_digits_dir() -> Path | None:
    for p in DIGITS_CANDIDATES:
        if p.is_dir():
            return p
    return None


def _load_digit_templates(prefix: str) -> dict[str, np.ndarray]:
    digits_dir = _find_digits_dir()
    if digits_dir is None:
        return {}
    out: dict[str, np.ndarray] = {}
    for ch in "0123456789":
        img = _imread_unicode(digits_dir / f"{prefix}_{ch}.png")
        if img is not None:
            out[ch] = img
    return out


def _read_number_in_roi(
    img_720: np.ndarray,
    roi: tuple[int, int, int, int],
    templates: dict[str, np.ndarray],
    *,
    min_score: float = 0.78,
    min_h: int = 10,
) -> int | None:
    """Read a white-on-black integer inside `roi` using connected components + template matching."""
    if len(templates) < 10:
        return None
    x, y, w, h = roi
    ih, iw = img_720.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(iw, x + w), min(ih, y + h)
    if x1 <= x0 or y1 <= y0:
        return None

    crop = img_720[y0:y1, x0:x1]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    mask = (gray > 140).astype(np.uint8)
    n_labels, _, stats, _ = cv2.connectedComponentsWithStats(mask)

    boxes: list[tuple[int, int, int, int]] = []
    for i in range(1, n_labels):
        bx, by, bw, bh, _ = stats[i]
        if bh >= min_h and bw >= 3:
            boxes.append((int(bx), int(by), int(bw), int(bh)))
    if not boxes:
        return None
    boxes.sort(key=lambda b: b[0])

    # Determine standard template size for normalizing padded glyph patches
    sample_h = max(t.shape[0] for t in templates.values())
    sample_w = max(t.shape[1] for t in templates.values())

    digits: list[str] = []
    for bx, by, bw, bh in boxes:
        # Extract component with black border into a padded search patch slightly larger than templates
        pad = 3
        patch = np.zeros((max(bh, sample_h) + pad * 2, max(bw, sample_w) + pad * 2, 3), dtype=np.uint8)
        sub = crop[max(0, by - 1) : min(crop.shape[0], by + bh + 1), max(0, bx - 1) : min(crop.shape[1], bx + bw + 1)]
        sh, sw = sub.shape[:2]
        oy = max(0, (patch.shape[0] - sh) // 2)
        ox = max(0, (patch.shape[1] - sw) // 2)
        patch[oy : oy + sh, ox : ox + sw] = sub

        best_ch = ""
        best_score = -1.0
        for ch, tpl in templates.items():
            th, tw = tpl.shape[:2]
            if patch.shape[0] < th or patch.shape[1] < tw:
                continue
            res = cv2.matchTemplate(patch, tpl, cv2.TM_CCOEFF_NORMED)
            score = float(res.max())
            if score > best_score:
                best_score = score
                best_ch = ch

        if best_score < min_score or not best_ch:
            return None
        digits.append(best_ch)

    try:
        return int("".join(digits))
    except ValueError:
        return None


def parse_topbar_from_image(image: np.ndarray) -> dict[str, Any]:
    """Parse HQ level and top-bar resources from a 720p (or proportional) WC4 screenshot."""
    if image is None or image.size == 0:
        return {}
    ih, iw = image.shape[:2]
    if ih != 720:
        scale = 720.0 / ih
        img = cv2.resize(image, (int(round(iw * scale)), 720), interpolation=cv2.INTER_AREA)
    else:
        img = image

    small_tpls = _load_digit_templates("d")
    big_tpls = _load_digit_templates("big")

    result: dict[str, Any] = {}

    # 1. HQ level anchored dynamically on badge_hq_lv.png (works on both 16:9 and 20:9!)
    anchor = None
    for cand in HQ_ANCHOR_CANDIDATES:
        anchor = _imread_unicode(cand)
        if anchor is not None:
            break
    if anchor is not None and len(small_tpls) == 10:
        strip = img[0:60, :]
        res = cv2.matchTemplate(strip, anchor, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val >= 0.80:
            ax, ay = max_loc
            hq_lv = _read_number_in_roi(img, (ax + 73, ay, 30, 24), small_tpls, min_score=0.80, min_h=10)
            if hq_lv is not None and 1 <= hq_lv <= 99:
                result["hq_level"] = hq_lv

    # 2. Top-left resources (left-anchored on both 16:9 and 20:9)
    resources: dict[str, int] = {}
    gold = _read_number_in_roi(img, (44, 8, 128, 32), big_tpls, min_score=0.76, min_h=15)
    medals = _read_number_in_roi(img, (212, 8, 110, 32), big_tpls, min_score=0.76, min_h=15)
    industry = _read_number_in_roi(img, (32, 50, 70, 24), small_tpls, min_score=0.80, min_h=10)
    energy = _read_number_in_roi(img, (136, 50, 70, 24), small_tpls, min_score=0.80, min_h=10)
    tech = _read_number_in_roi(img, (240, 50, 70, 24), small_tpls, min_score=0.80, min_h=10)

    if gold is not None:
        resources["gold"] = gold
    if medals is not None:
        resources["medals"] = medals
    if industry is not None:
        resources["industry"] = industry
    if energy is not None:
        resources["energy"] = energy
    if tech is not None:
        resources["tech"] = tech

    if resources:
        result["resources"] = resources
    return result


def build_account_box_payload(
    owned_general_ids: set[str],
    roster: list[dict[str, Any]],
    unlocked_elite_levels: dict[str, int],
    elite_catalog: list[dict[str, Any]],
    *,
    hq_level: int | None = None,
    resources: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Build unified Account Box JSON payload combining HQ/resources + generals + elite forces."""
    generals_data = build_owned_generals_payload(owned_general_ids, roster)
    elite_data = build_elite_forces_payload(unlocked_elite_levels, elite_catalog)
    scanned_at = datetime.now().astimezone().isoformat(timespec="seconds")

    return {
        "schema_version": 1,
        "game": "World Conqueror 4",
        "scanned_at": scanned_at,
        "account": {
            "hq_level": hq_level,
            "resources": resources or {},
        },
        "summary": {
            "hq_level": hq_level,
            "owned_generals": generals_data["owned_count"],
            "total_generals_catalog": generals_data["total_catalog"],
            "unlocked_elite_forces": elite_data["unlocked_count"],
            "total_elite_forces_catalog": elite_data["total_catalog"],
        },
        "generals": {
            "total_catalog": generals_data["total_catalog"],
            "owned_count": generals_data["owned_count"],
            "by_tier": generals_data["by_tier"],
            "by_role": generals_data["by_role"],
            "list": generals_data["generals"],
        },
        "elite_forces": {
            "total_catalog": elite_data["total_catalog"],
            "unlocked_count": elite_data["unlocked_count"],
            "locked_count": elite_data["locked_count"],
            "by_category": elite_data["by_category"],
            "unlocked_units": elite_data["unlocked_units"],
            "units": elite_data["units"],
        },
    }


def render_account_box_markdown(payload: dict[str, Any]) -> str:
    """Render a concise, copy-paste-ready Markdown Box report for guides or AI advisors."""
    acc = payload.get("account", {})
    hq_lv = acc.get("hq_level")
    res = acc.get("resources", {}) or {}
    gen = payload.get("generals", {})
    elite = payload.get("elite_forces", {})

    lines: list[str] = [
        "# 《世界征服者4》账号 Box 总览",
        "",
        f"- **扫描时间**: `{payload.get('scanned_at', '')}`",
        f"- **指挥官等级**: {'Lv.' + str(hq_lv) if hq_lv else '未知'}",
        f"- **已有将领**: {gen.get('owned_count', 0)} / {gen.get('total_catalog', 103)}",
        f"- **已解锁精英部队**: {elite.get('unlocked_count', 0)} / {elite.get('total_catalog', 47)}",
    ]

    if res:
        res_parts = []
        if "gold" in res:
            res_parts.append(f"金币 {res['gold']:,}")
        if "medals" in res:
            res_parts.append(f"勋章 {res['medals']:,}")
        if "industry" in res:
            res_parts.append(f"工业 {res['industry']:,}")
        if "energy" in res:
            res_parts.append(f"能源 {res['energy']:,}")
        if "tech" in res:
            res_parts.append(f"科技 {res['tech']:,}")
        if res_parts:
            lines.append(f"- **当前资源**: {' | '.join(res_parts)}")

    lines.extend(["", "## 一、已有将领（按兵种）", ""])
    by_role = gen.get("by_role", {})
    for role_key in ("tank", "artillery", "infantry", "navy", "air"):
        names = by_role.get(role_key, [])
        joined = "、".join(names) if names else "无"
        lines.append(f"- **{ROLE_CN[role_key]} ({len(names)})**: {joined}")

    lines.extend(["", "### 按品级分布", ""])
    by_tier = gen.get("by_tier", {})
    for tier_key in ("gold", "silver", "bronze"):
        names = by_tier.get(tier_key, [])
        joined = "、".join(names) if names else "无"
        lines.append(f"- **{TIER_CN[tier_key]} ({len(names)})**: {joined}")

    lines.extend(["", "## 二、已解锁精英部队（按兵种与等级）", ""])
    by_cat = elite.get("by_category", {})
    for cat_key in ("infantry", "armor", "artillery", "navy", "air"):
        items = by_cat.get(cat_key, [])
        if items:
            formatted = "、".join(
                f"{u['name']} Lv.{u['level'] if u['level'] > 0 else '?'}" for u in items
            )
        else:
            formatted = "无"
        lines.append(f"- **{ELITE_CAT_CN[cat_key]} ({len(items)})**: {formatted}")

    lines.append("")
    return "\n".join(lines)


class CaptureTopBarResourcesAction(CustomAction):
    """Capture HQ level and top-bar resources from the live screenshot while on clean HQ screen."""

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        _LAST_TOPBAR_SNAPSHOT.clear()
        try:
            controller = context.tasker.controller
            image = None
            try:
                job = controller.post_screencap()
                job.wait()
                image = controller.cached_image
            except Exception:
                image = getattr(controller, "cached_image", None)
            if image is not None:
                parsed = parse_topbar_from_image(image)
                _LAST_TOPBAR_SNAPSHOT.update(parsed)
        except Exception:
            pass
        return CustomAction.RunResult(success=True)


class ExportAccountBoxAction(CustomAction):
    """Collect HQ level, resources, 103 generals, and 47 elite forces into account_box.json & .md."""

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        roster = load_roster()
        owned_ids: set[str] = set()
        for entry in roster:
            gid = entry.get("id", "")
            if gid and context.get_hit_count(f"WC4_ScanGen_{gid}") > 0:
                owned_ids.add(gid)

        catalog = load_elite_catalog()
        unlocked_levels: dict[str, int] = {}
        for entry in catalog:
            uid = entry.get("id", "")
            if not uid:
                continue
            if context.get_hit_count(f"WC4_ScanElite_{uid}") <= 0:
                continue
            detected_lvl = -1
            for lvl in range(12, 0, -1):
                if context.get_hit_count(f"WC4_ScanElite_{uid}_Lv{lvl}") > 0:
                    detected_lvl = lvl
                    break
            unlocked_levels[uid] = detected_lvl

        # Read HQ level from pipeline digit hits (works even if top-bar image capture wasn't used)
        hq_d1: int | None = None
        for d in range(1, 10):
            if context.get_hit_count(f"WC4_ScanBoxHqD1_{d}") > 0:
                hq_d1 = d
                break
        hq_d2: int | None = None
        for d in range(0, 10):
            if context.get_hit_count(f"WC4_ScanBoxHqD2_{d}") > 0:
                hq_d2 = d
                break

        hq_level: int | None = None
        if hq_d1 is not None:
            hq_level = hq_d1 * 10 + hq_d2 if hq_d2 is not None else hq_d1
        if hq_level is None and isinstance(_LAST_TOPBAR_SNAPSHOT.get("hq_level"), int):
            hq_level = _LAST_TOPBAR_SNAPSHOT["hq_level"]

        resources = _LAST_TOPBAR_SNAPSHOT.get("resources")
        if not isinstance(resources, dict):
            resources = {}

        payload = build_account_box_payload(
            owned_ids,
            roster,
            unlocked_levels,
            catalog,
            hq_level=hq_level,
            resources=resources,
        )
        raw_json = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        raw_md = render_account_box_markdown(payload)

        params: dict[str, Any] = {}
        if getattr(argv, "custom_action_param", None):
            try:
                parsed = json.loads(argv.custom_action_param)
                if isinstance(parsed, dict):
                    params = parsed
            except (TypeError, ValueError):
                pass

        json_targets: list[Path] = []
        custom_out = params.get("output_path")
        if custom_out:
            json_targets.append(Path(custom_out))
        else:
            json_targets.append(PROJECT_ROOT / "account_box.json")
            cwd_target = Path.cwd() / "account_box.json"
            if cwd_target.resolve() != (PROJECT_ROOT / "account_box.json").resolve():
                json_targets.append(cwd_target)

        for out_path in json_targets:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(raw_json, encoding="utf-8")
            md_path = out_path.with_suffix(".md")
            md_path.write_text(raw_md, encoding="utf-8")

        _LAST_TOPBAR_SNAPSHOT.clear()
        return CustomAction.RunResult(success=True)
