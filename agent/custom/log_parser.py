"""Pure-stdlib MaaFramework `maafw.log` parser shared by PC Agent and offline CLI tools."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from agent.custom._common import PROJECT_ROOT, find_existing_path

SKILLS_CATALOG_CANDIDATES = (
    PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "hq" / "skills" / "catalog.json",
    Path.cwd() / "resource" / "base" / "image" / "hq" / "skills" / "catalog.json",
)

_EXCLUDED_GEN_PREFIXES = (
    "EnterHQ",
    "OpenRecruit",
    "AnchorRecruit",
    "Finish",
    "CloseRecruit",
    "Export",
    "Details",
)

_RE_NAME = re.compile(r'"name":"([^"]+)"')
_RE_D1 = re.compile(r"^WC4_ScanBoxHqD1_([1-9])$")
_RE_D2 = re.compile(r"^WC4_ScanBoxHqD2_([0-9])$")
_RE_GEN = re.compile(r"^WC4_ScanGen_([a-z0-9_]+)$")
_RE_ELITE = re.compile(r"^WC4_ScanElite_([a-z0-9_]+)_Lv([0-9]+|Unknown)$")
_RE_GD_FACE = re.compile(r"^WC4_GD_Face(?:T[1-3])?_([a-z0-9_]+)$")
_RE_GD_STAR = re.compile(r"^WC4_GD_Star_(infantry|armor|artillery|navy|air|marching)_([1-6])$")
_RE_GD_SLOT = re.compile(r"^WC4_GD_S([1-5])_(Present|Custom|Boost|Upg|Lv_[1-5]|Sk[RB]_[a-z0-9_]+)$")

_STAR_BRANCHES = ("infantry", "armor", "artillery", "navy", "air", "marching")


def load_skills_meta(skills_catalog_path: Path | None = None) -> dict[str, dict[str, str]]:
    """Load skill ID -> `{title_en, name_cn}` metadata from `hq/skills/catalog.json`."""
    path = skills_catalog_path or find_existing_path(SKILLS_CATALOG_CANDIDATES)
    if path is None or not path.exists():
        return {}
    entries = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(it["id"]): {
            "title_en": str(it.get("title_en", "")),
            "name_cn": str(it.get("name_cn", it["id"])),
        }
        for it in entries
        if it.get("id")
    }


def find_latest_run_start(lines: list[str], *, mode: str = "latest_any") -> tuple[int, str]:
    """Locate the start line index of the latest scan run.

    `mode`:
      - `"latest_any"`: Box run unless a standalone run started after `WC4_ScanBoxFinish`.
      - `"owned_generals"`: Latest `WC4_ScanGenAnchorRecruit` (fallback: `WC4_ScanBoxStartMarker`).
      - `"general_details"`: Latest Generals+Details run, or standalone `WC4_GD_Entry` after export.
      - `"elite_forces"`: Latest `WC4_ScanEliteAnchor` (fallback: `WC4_ScanBoxStartMarker`).
    """
    tracked = (
        "WC4_ScanBoxStartMarker",
        "WC4_ScanBoxFinish",
        "WC4_ScanGenAnchorRecruit",
        "WC4_GD_Entry",
        "WC4_GD_ExportJson",
        "WC4_GD_ExportSkipped",
        "WC4_ScanEliteAnchor",
        "WC4_ScanEliteExportJson",
        "WC4_ScanEliteExit",
    )
    needles = {m: f'"name":"{m}"' for m in tracked}
    last_idx: dict[str, int] = {m: -1 for m in tracked}

    for i, ln in enumerate(lines):
        if "PipelineTask node done" not in ln or "CommandAction" in ln:
            continue
        for m, nd in needles.items():
            if nd in ln:
                last_idx[m] = i

    box_start = last_idx["WC4_ScanBoxStartMarker"]
    box_end = last_idx["WC4_ScanBoxFinish"]
    gen_start = last_idx["WC4_ScanGenAnchorRecruit"]
    gd_start = last_idx["WC4_GD_Entry"]
    gd_end = max(last_idx["WC4_GD_ExportJson"], last_idx["WC4_GD_ExportSkipped"])
    elite_start = last_idx["WC4_ScanEliteAnchor"]
    elite_end = max(last_idx["WC4_ScanEliteExportJson"], last_idx["WC4_ScanEliteExit"])

    if mode == "owned_generals":
        if gen_start >= 0:
            return gen_start, "WC4_ScanGenAnchorRecruit"
        if box_start >= 0:
            return box_start, "WC4_ScanBoxStartMarker"
        return 0, "FULL_LOG"

    if mode == "elite_forces":
        if elite_start >= 0:
            return elite_start, "WC4_ScanEliteAnchor"
        if box_start >= 0:
            return box_start, "WC4_ScanBoxStartMarker"
        return 0, "FULL_LOG"

    if mode == "general_details":
        if gd_start >= 0 and gen_start >= 0:
            if (gd_end >= gen_start and gd_start > gd_end) or (
                box_end >= gen_start and gd_start > box_end
            ):
                return gd_start, "WC4_GD_Entry"
            return gen_start, "WC4_ScanGenAnchorRecruit"
        if gen_start >= 0:
            return gen_start, "WC4_ScanGenAnchorRecruit"
        if gd_start >= 0:
            return gd_start, "WC4_GD_Entry"
        if box_start >= 0:
            return box_start, "WC4_ScanBoxStartMarker"
        return 0, "FULL_LOG"

    min_after = 0
    if box_start >= 0:
        if box_end < box_start or max(gen_start, gd_start, elite_start) <= box_end:
            return box_start, "WC4_ScanBoxStartMarker"
        min_after = box_end + 1

    has_gen = gen_start >= min_after
    has_gd = gd_start >= min_after
    has_elite = elite_start >= min_after

    if has_gen and (not has_elite or gen_start > elite_start):
        if has_gd and gd_start > gd_end >= gen_start:
            return gd_start, "WC4_GD_Entry"
        return gen_start, "WC4_ScanGenAnchorRecruit"

    if has_elite:
        if has_gd and gd_start > elite_end >= elite_start:
            return gd_start, "WC4_GD_Entry"
        return elite_start, "WC4_ScanEliteAnchor"

    if has_gd:
        return gd_start, "WC4_GD_Entry"

    return 0, "FULL_LOG"


def _flush_gd_record(
    rec: dict[str, Any] | None,
    details_by_id: dict[str, dict[str, Any]],
    skills_meta: dict[str, dict[str, str]],
) -> None:
    if not rec or not rec.get("id"):
        return
    skills_list: list[dict[str, Any]] = []
    for s_idx in range(1, 6):
        slot = rec["slots"][s_idx]
        if not slot["present"]:
            continue
        sid = slot["id"]
        meta = skills_meta.get(sid) if sid else None
        skills_list.append(
            {
                "slot": s_idx,
                "id": sid,
                "title_en": meta["title_en"] if meta else None,
                "name_cn": meta["name_cn"] if meta else "未知技能",
                "level": slot["level"],
                "is_customizable": bool(slot["custom"]),
                "medal_boosted": bool(slot["boost"]),
                "upgradeable": bool(slot["upg"]),
            }
        )
    details_by_id[str(rec["id"])] = {
        "stars": rec["stars"],
        "skills": skills_list,
    }


def parse_maafw_log(
    text: str,
    *,
    mode: str = "latest_any",
    skills_catalog_path: Path | None = None,
) -> dict[str, Any]:
    """Extract HQ level, owned generals, elite force levels, and general details from log text."""
    lines = text.splitlines()
    start_idx, start_marker = find_latest_run_start(lines, mode=mode)
    skills_meta = load_skills_meta(skills_catalog_path)

    d1: str | None = None
    d2: str | None = None
    owned_ids: set[str] = set()
    elite_levels: dict[str, int] = {}
    details_by_id: dict[str, dict[str, Any]] = {}
    cur_gd: dict[str, Any] | None = None

    for ln in lines[start_idx:]:
        if "PipelineTask node done" not in ln or "CommandAction" in ln:
            continue
        m = _RE_NAME.search(ln)
        if not m:
            continue
        node = m.group(1)

        if d1 is None:
            md1 = _RE_D1.match(node)
            if md1:
                d1 = md1.group(1)
                continue
        if d2 is None and d1 is not None:
            md2 = _RE_D2.match(node)
            if md2:
                d2 = md2.group(1)
                continue

        mg = _RE_GEN.match(node)
        if mg:
            gid = mg.group(1)
            if not any(gid.startswith(p) for p in _EXCLUDED_GEN_PREFIXES):
                owned_ids.add(gid)
            continue

        me = _RE_ELITE.match(node)
        if me:
            uid, lv_raw = me.group(1), me.group(2)
            lv_val = -1 if lv_raw == "Unknown" else int(lv_raw)
            prev = elite_levels.get(uid, -2)
            if lv_val > prev:
                elite_levels[uid] = lv_val
            continue

        if node == "WC4_GD_Start":
            _flush_gd_record(cur_gd, details_by_id, skills_meta)
            cur_gd = {
                "id": None,
                "stars": {br: {"current": 0} for br in _STAR_BRANCHES},
                "slots": {
                    s: {
                        "present": False,
                        "id": None,
                        "level": None,
                        "custom": False,
                        "boost": False,
                        "upg": False,
                    }
                    for s in range(1, 6)
                },
            }
            continue
        if node == "WC4_GD_Done":
            _flush_gd_record(cur_gd, details_by_id, skills_meta)
            cur_gd = None
            continue
        if cur_gd is None:
            continue

        mf = _RE_GD_FACE.match(node)
        if mf:
            cur_gd["id"] = mf.group(1)
            continue
        ms = _RE_GD_STAR.match(node)
        if ms:
            br, lv_num = ms.group(1), int(ms.group(2))
            if lv_num > cur_gd["stars"][br]["current"]:
                cur_gd["stars"][br]["current"] = lv_num
            continue
        msl = _RE_GD_SLOT.match(node)
        if msl:
            s_idx, tag = int(msl.group(1)), msl.group(2)
            slot = cur_gd["slots"][s_idx]
            if tag == "Present":
                slot["present"] = True
            elif tag == "Custom":
                slot["custom"] = True
            elif tag == "Boost":
                slot["boost"] = True
            elif tag == "Upg":
                slot["upg"] = True
            elif tag.startswith("Lv_"):
                slot["level"] = int(tag[3:])
            elif tag.startswith("SkR_") or tag.startswith("SkB_"):
                slot["id"] = tag[4:]

    _flush_gd_record(cur_gd, details_by_id, skills_meta)

    hq_level: int | None = None
    if d1 is not None:
        hq_level = int(f"{d1}{d2}" if d2 is not None else d1)

    return {
        "start_marker": start_marker,
        "hq_level": hq_level,
        "owned_ids": owned_ids,
        "elite_levels": elite_levels,
        "details_by_id": details_by_id,
    }
