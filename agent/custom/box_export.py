"""Custom actions to capture WC4 top-bar resources and export full Account Box (JSON + Markdown)."""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime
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
    from maa.custom_action import CustomAction
except ImportError:  # pragma: no cover - allow offline tools without maafw
    Context = Any  # type: ignore[misc,assignment]
    CustomAction = object  # type: ignore[misc,assignment]

from agent.custom._common import (
    PROJECT_ROOT,
    atomic_write_pair,
    atomic_write_text,
    find_existing_path,
    find_maafw_log,
    imread_unicode,
    parse_json_param,
    resolve_output_targets,
    scan_task_id,
)
from agent.custom.box_advisor import render_community_card_markdown
from agent.custom.elite_export import build_elite_forces_payload, load_elite_catalog
from agent.custom.game_data import (
    enrich_account_box,
    get_elite_force_stats,
    summarize_general,
)
from agent.custom.general_details_scan import (
    clear_last_scanned_details,
    merge_general_details_into_payload,
    take_scanned_details,
)
from agent.custom.generals_export import build_owned_generals_payload, load_roster
from agent.custom.log_parser import parse_maafw_log

DIGITS_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "hq" / "digits",
    Path.cwd() / "resource" / "base" / "image" / "hq" / "digits",
]
HQ_ANCHOR_CANDIDATES = [
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "hq" / "badge_hq_lv.png",
    Path.cwd() / "resource" / "base" / "image" / "hq" / "badge_hq_lv.png",
]

# In-memory cache shared between WC4_CaptureTopBarResources and WC4_ExportAccountBox in the same run.
_LAST_TOPBAR_SNAPSHOT: tuple[int | None, float, dict[str, Any]] | None = None
_TOPBAR_SNAPSHOT_MAX_AGE_SEC = 1800.0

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
    return imread_unicode(path)


def _find_digits_dir() -> Path | None:
    return find_existing_path(DIGITS_CANDIDATES, expect_dir=True)


@lru_cache(maxsize=4)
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


@lru_cache(maxsize=1)
def _load_hq_anchor() -> np.ndarray | None:
    for cand in HQ_ANCHOR_CANDIDATES:
        anchor = _imread_unicode(cand)
        if anchor is not None:
            return anchor
    return None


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
    anchor = _load_hq_anchor()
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

    # Optional detail tables backed by actual scanned details (preferred) or agent/data/ defaults.
    gen_list = gen.get("list", [])
    gen_rows: list[str] = []
    has_actual_details = False
    for item in gen_list:
        gid = item.get("id", "")
        actual_stars = item.get("actual_stars")
        actual_skills = item.get("actual_skills")
        if isinstance(actual_stars, dict) and isinstance(actual_skills, list):
            has_actual_details = True
            star_str = (
                f"{actual_stars.get('infantry', {}).get('current', 0)}/"
                f"{actual_stars.get('armor', {}).get('current', 0)}/"
                f"{actual_stars.get('artillery', {}).get('current', 0)}/"
                f"{actual_stars.get('navy', {}).get('current', 0)}/"
                f"{actual_stars.get('air', {}).get('current', 0)}/"
                f"{actual_stars.get('marching', {}).get('current', 0)}"
            )
            skill_parts: list[str] = []
            for sk in actual_skills:
                label = sk.get("name_cn") or sk.get("title_en") or "未知技能"
                lv = sk.get("level")
                tags = []
                if sk.get("is_customizable"):
                    tags.append("红")
                if sk.get("medal_boosted"):
                    tags.append("加成")
                if lv == 5 and not sk.get("upgradeable"):
                    tags.append("满级")
                tag_str = f"({'/'.join(tags)})" if tags else ""
                lv_str = f" Lv.{lv}" if lv else ""
                skill_parts.append(f"{label}{lv_str}{tag_str}")
            skills_fmt = "、".join(skill_parts) or "-"
        else:
            st = item.get("stats") or summarize_general(gid)
            if not st:
                continue
            stars = st.get("stars", {})
            star_str = (
                f"{stars.get('infantry', 0)}/{stars.get('armor', 0)}/{stars.get('artillery', 0)}/"
                f"{stars.get('navy', 0)}/{stars.get('air', 0)}/{stars.get('marching', 0)}"
            )
            skills_fmt = "、".join(
                f"{(sk.get('name_cn') or sk.get('title_en') or sk.get('title', ''))}"
                + (f" Lv.{sk['level']}" if sk.get("level") else "")
                for sk in st.get("skills", [])
            ) or "-"
        tier_label = TIER_CN.get(item.get("tier", ""), item.get("tier", ""))
        role_label = ROLE_CN.get(item.get("default_role", ""), item.get("default_role", ""))
        gen_rows.append(f"| {item.get('name', gid)} | {tier_label} | {role_label} | {star_str} | {skills_fmt} |")

    if gen_rows:
        heading = "### 将领星级与技能明细（含实机扫描）" if has_actual_details else "### 将领星级与技能明细"
        lines.extend(
            [
                heading,
                "",
                "| 将领 | 品级 | 兵种 | 星级（步/装/炮/海/空/行） | 技能 |",
                "| --- | --- | --- | --- | --- |",
                *gen_rows,
                "",
            ]
        )

    unlocked_units = elite.get("unlocked_units", [])
    ef_rows: list[str] = []
    for unit in unlocked_units:
        uid = unit.get("id", "")
        lvl = unit.get("level", 0)
        cat_label = ELITE_CAT_CN.get(unit.get("category", ""), unit.get("category_cn", ""))
        lvl_str = f"Lv.{lvl}" if isinstance(lvl, int) and lvl > 0 else "Lv.?"
        ef_stats = unit.get("stats")
        if ef_stats is None and isinstance(lvl, int) and lvl > 0:
            ef_info = get_elite_force_stats(uid, level=lvl)
            if ef_info and ef_info.get("level_stats"):
                ef_stats = ef_info["level_stats"]["stats"]
        if isinstance(ef_stats, dict):
            ef_rows.append(
                f"| {unit.get('name', uid)} | {cat_label} | {lvl_str} | "
                f"{ef_stats.get('attack', '-')} | {ef_stats.get('defense', '-')} | "
                f"{ef_stats.get('hp', '-')} | {ef_stats.get('movement', '-')} | {ef_stats.get('range', '-')} |"
            )
        else:
            ef_rows.append(f"| {unit.get('name', uid)} | {cat_label} | {lvl_str} | - | - | - | - | - |")

    if ef_rows:
        lines.extend(
            [
                "### 精英部队当前等级属性",
                "",
                "| 部队 | 兵种 | 等级 | 攻击 | 防御 | 生命 | 移动 | 射程 |",
                "| --- | --- | --- | --- | --- | --- | --- | --- |",
                *ef_rows,
                "",
            ]
        )

    return "\n".join(lines)


def _load_details_fallback(params: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Fallback when pure-JSON `WC4_GD_*` ran without populating in-memory Python cache."""
    log_override = params.get("log_path")
    log_path = Path(log_override) if log_override else find_maafw_log(PROJECT_ROOT)
    if log_path is not None and log_path.is_file():
        try:
            parsed = parse_maafw_log(
                log_path.read_text(encoding="utf-8", errors="replace"),
                mode="latest_any",
            )
            if parsed["start_marker"] == "WC4_ScanBoxStartMarker":
                return parsed["details_by_id"]
        except Exception as exc:
            print(f"[WC4_ExportAccountBox] 警告：解析日志实机详情失败: {exc}", file=sys.stderr)
    return {}


class CaptureTopBarResourcesAction(CustomAction):
    """Capture HQ level and top-bar resources from the live screenshot while on clean HQ screen."""

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        global _LAST_TOPBAR_SNAPSHOT
        clear_last_scanned_details()
        _LAST_TOPBAR_SNAPSHOT = None
        try:
            controller = context.tasker.controller
            image = None
            try:
                job = controller.post_screencap()
                job.wait()
                image = controller.cached_image
            except Exception as exc:
                print(f"[WC4_CaptureTopBarResources] 截屏失败，回退至缓存帧: {exc}", file=sys.stderr)
                image = getattr(controller, "cached_image", None)
            if image is not None:
                parsed = parse_topbar_from_image(image)
                _LAST_TOPBAR_SNAPSHOT = (scan_task_id(argv), time.monotonic(), parsed)
        except Exception as exc:
            print(f"[WC4_CaptureTopBarResources] 解析顶栏资源失败（已跳过）: {exc}", file=sys.stderr)
        return CustomAction.RunResult(success=True)


class ExportAccountBoxAction(CustomAction):
    """Collect HQ level, resources, 103 generals, and 47 elite forces into account_box.json & .md."""

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        global _LAST_TOPBAR_SNAPSHOT
        params = parse_json_param(getattr(argv, "custom_action_param", None))
        task_id = scan_task_id(argv)
        details = take_scanned_details(argv)
        snapshot = _LAST_TOPBAR_SNAPSHOT
        _LAST_TOPBAR_SNAPSHOT = None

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

        topbar_snapshot = {}
        if snapshot is not None and task_id is not None:
            source_task, captured_at, values = snapshot
            if source_task == task_id and time.monotonic() - captured_at <= _TOPBAR_SNAPSHOT_MAX_AGE_SEC:
                topbar_snapshot = values

        hq_level: int | None = None
        if hq_d1 is not None:
            hq_level = hq_d1 * 10 + hq_d2 if hq_d2 is not None else hq_d1
        if hq_level is None and isinstance(topbar_snapshot.get("hq_level"), int):
            hq_level = topbar_snapshot["hq_level"]

        resources = topbar_snapshot.get("resources")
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
        summary = payload["summary"]
        if not (summary["hq_level"] or summary["owned_generals"] or summary["unlocked_elite_forces"]):
            print(
                "[WC4_ExportAccountBox] 本次扫描未识别到有效等级、将领或精英部队，保留原有报告",
                file=sys.stderr,
            )
            return CustomAction.RunResult(success=False)

        payload = enrich_account_box(payload)
        if not details and (task_id is None or context.get_hit_count("WC4_GD_Entry") > 0):
            details = _load_details_fallback(params)
        if details:
            merge_general_details_into_payload(payload, details)
        raw_json = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        raw_md = render_account_box_markdown(payload)
        raw_card = render_community_card_markdown(payload)

        json_targets = resolve_output_targets("account_box.json", params, project_root=PROJECT_ROOT)
        for out_path in json_targets:
            atomic_write_pair(out_path, raw_json, out_path.with_suffix(".md"), raw_md)
            card_path = out_path.with_name(f"{out_path.stem}_card.md")
            try:
                atomic_write_text(card_path, raw_card)
            except Exception as exc:
                print(f"[WC4_ExportAccountBox] 写入社区配将卡片失败 ({card_path}): {exc}", file=sys.stderr)

        return CustomAction.RunResult(success=True)
