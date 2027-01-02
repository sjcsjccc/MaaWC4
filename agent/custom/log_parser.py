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
_RE_ELITE = re.compile(r"^WC4_ScanElite_([a-z0-9_]+)_Lv([1-9]|1[0-2]|Unknown)$")
_RE_GD_FACE = re.compile(r"^WC4_GD_Face(?:T[1-3])?_([a-z0-9_]+)$")
_RE_GD_STAR = re.compile(r"^WC4_GD_Star_(infantry|armor|artillery|navy|air|marching)_([1-6])$")
_RE_GD_SLOT = re.compile(r"^WC4_GD_S([1-5])_(Present|Custom|Boost|Upg|Lv_[1-5]|Sk[RB]_[a-z0-9_]+)$")

_STAR_BRANCHES = ("infantry", "armor", "artillery", "navy", "air", "marching")
_STAR_BRANCH_SET = frozenset(_STAR_BRANCHES)
_VALID_ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789_")
_SKILLS_META_CACHE: dict[Path, tuple[int, int, dict[str, dict[str, str]]]] = {}


def _is_valid_id(value: str) -> bool:
    return bool(value) and all(ch in _VALID_ID_CHARS for ch in value)


def load_skills_meta(skills_catalog_path: Path | None = None) -> dict[str, dict[str, str]]:
    """Load skill ID -> `{title_en, name_cn}` metadata from `hq/skills/catalog.json`."""
    path = skills_catalog_path or find_existing_path(SKILLS_CATALOG_CANDIDATES)
    if path is None or not path.exists():
        return {}
    try:
        resolved = path.resolve()
        st = resolved.stat()
        cached = _SKILLS_META_CACHE.get(resolved)
        if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
            return cached[2]
    except OSError:
        resolved = path
        st = None

    entries = json.loads(path.read_text(encoding="utf-8"))
    meta = {
        str(it["id"]): {
            "title_en": str(it.get("title_en", "")),
            "name_cn": str(it.get("name_cn", it["id"])),
        }
        for it in entries
        if it.get("id")
    }
    if st is not None:
        _SKILLS_META_CACHE[resolved] = (st.st_mtime_ns, st.st_size, meta)
    return meta


_TASK_ENTRIES = {"WC4_ScanAccountBox", "WC4_ScanOwnedGenerals", "WC4_ScanEliteForces"}
_PHASES = {"WC4_ScanGenAnchorRecruit": 1, "WC4_GD_Entry": 2, "WC4_ScanEliteAnchor": 3}


def find_latest_run_start(lines: list[str], *, mode: str = "latest_any") -> tuple[int, str]:
    """Bound all modes to one run, including when an earlier Box was interrupted.

    Box reuses the three phases in order, without the standalone task entry nodes.
    A standalone recruit scan may likewise continue into details. Repeated or
    reversed anchors are new runs even on older logs without explicit entries.
    Keep this selection in sync with parse_log() in wc4_export_agent.cpp.
    """
    start = (0, "FULL_LOG")
    in_box = False
    phase = 0
    for i, line in enumerate(lines):
        if "PipelineTask node done" not in line or "CommandAction" in line:
            continue
        match = _RE_NAME.search(line)
        if not match:
            continue
        node = match.group(1)
        if node in _TASK_ENTRIES or node == "WC4_ScanBoxStartMarker":
            start = (i, node)
            in_box = node == "WC4_ScanBoxStartMarker"
            phase = 0
        elif node == "WC4_ScanBoxFinish":
            in_box = False
            phase = 0
        elif node == "WC4_ScanGenDetailsSkipped":
            # Details were intentionally skipped: a later standalone WC4_GD_Entry must not
            # attach to this finished recruit scan, while an active Box still advances to elite.
            phase = 2 if in_box else 0
        elif node in _PHASES:
            next_phase = _PHASES[node]
            follows_recruit = phase == 1 and next_phase == 2
            if not (in_box and next_phase > phase) and not follows_recruit:
                start = (i, node)
                in_box = False
            if (
                (mode == "owned_generals" and next_phase == 1)
                or (mode == "elite_forces" and next_phase == 3)
                or (mode == "general_details" and (next_phase == 1 or (next_phase == 2 and not follows_recruit)))
            ):
                start = (i, node)
            phase = next_phase
        elif phase == 0 and _RE_GEN.match(node):
            # Truncated logs can retain roster hits without their original anchor.
            phase = 1
        elif _RE_ELITE.match(node):
            phase = 3
    return start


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


def _parse_elite_node(node: str) -> tuple[str, int] | None:
    # Format: WC4_ScanElite_<uid>_Lv(<1..12>|Unknown)
    rest = node[14:]
    lv_pos = rest.rfind("_Lv")
    if lv_pos <= 0:
        return None
    uid = rest[:lv_pos]
    if not _is_valid_id(uid):
        return None
    lv_raw = rest[lv_pos + 3 :]
    if lv_raw == "Unknown":
        return uid, -1
    if lv_raw.isdigit() and len(lv_raw) <= 2:
        lv_val = int(lv_raw)
        if 1 <= lv_val <= 12 and (len(lv_raw) == 1 or lv_raw[0] != "0"):
            return uid, lv_val
    return None


def parse_maafw_log(
    text: str,
    *,
    mode: str = "latest_any",
    skills_catalog_path: Path | None = None,
) -> dict[str, Any]:
    """Extract HQ level, owned generals, elite force levels, and general details in a single pass."""
    skills_meta = load_skills_meta(skills_catalog_path)

    start_marker = "FULL_LOG"
    in_box = False
    phase = 0

    d1: str | None = None
    d2: str | None = None
    owned_ids: set[str] = set()
    elite_levels: dict[str, int] = {}
    details_by_id: dict[str, dict[str, Any]] = {}
    cur_gd: dict[str, Any] | None = None

    def _reset_run(marker: str) -> None:
        nonlocal start_marker, d1, d2, cur_gd
        start_marker = marker
        d1 = None
        d2 = None
        owned_ids.clear()
        elite_levels.clear()
        details_by_id.clear()
        cur_gd = None

    done_tok = "PipelineTask node done"
    name_tok = '"name":"'
    cmd_tok = "CommandAction"
    text_len = len(text)
    pos = 0

    while pos < text_len:
        hit = text.find(done_tok, pos)
        if hit < 0:
            break
        line_end = text.find("\n", hit)
        if line_end < 0:
            line_end = text_len
        pos = line_end + 1
        line_start = text.rfind("\n", 0, hit) + 1
        if text.find(cmd_tok, line_start, line_end) >= 0:
            continue

        name_pos = text.find(name_tok, line_start, line_end)
        if name_pos < 0:
            continue
        val_start = name_pos + 8
        val_end = text.find('"', val_start, line_end)
        if val_end <= val_start:
            continue
        node = text[val_start:val_end]

        # Run-boundary state machine (strictly synchronized with find_latest_run_start & C++ parse_log).
        if node in _TASK_ENTRIES or node == "WC4_ScanBoxStartMarker":
            _reset_run(node)
            in_box = node == "WC4_ScanBoxStartMarker"
            phase = 0
            continue
        if node == "WC4_ScanBoxFinish":
            in_box = False
            phase = 0
            continue
        if node == "WC4_ScanGenDetailsSkipped":
            phase = 2 if in_box else 0
            continue
        next_phase = _PHASES.get(node)
        if next_phase is not None:
            follows_recruit = phase == 1 and next_phase == 2
            if not (in_box and next_phase > phase) and not follows_recruit:
                _reset_run(node)
                in_box = False
            elif (
                (mode == "owned_generals" and next_phase == 1)
                or (mode == "elite_forces" and next_phase == 3)
                or (mode == "general_details" and (next_phase == 1 or (next_phase == 2 and not follows_recruit)))
            ):
                _reset_run(node)
            phase = next_phase
            continue

        # Data-node prefix dispatch (avoids running 7 regexes on every node).
        if node.startswith("WC4_GD_"):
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
            if node.startswith("WC4_GD_Face"):
                if len(node) > 14 and node[11] == "T" and "1" <= node[12] <= "3" and node[13] == "_":
                    fid = node[14:]
                    if _is_valid_id(fid):
                        cur_gd["id"] = fid
                elif node.startswith("WC4_GD_Face_"):
                    fid = node[12:]
                    if _is_valid_id(fid):
                        cur_gd["id"] = fid
                continue
            if node.startswith("WC4_GD_Star_"):
                rest = node[12:]
                us = rest.rfind("_")
                if us > 0 and us + 2 == len(rest) and "1" <= rest[us + 1] <= "6":
                    br = rest[:us]
                    if br in _STAR_BRANCH_SET:
                        lv_num = ord(rest[us + 1]) - 48
                        if lv_num > cur_gd["stars"][br]["current"]:
                            cur_gd["stars"][br]["current"] = lv_num
                continue
            if len(node) > 10 and node[7] == "S" and "1" <= node[8] <= "5" and node[9] == "_":
                s_idx = ord(node[8]) - 48
                tag = node[10:]
                slot = cur_gd["slots"][s_idx]
                if tag == "Present":
                    slot["present"] = True
                elif tag == "Custom":
                    slot["custom"] = True
                elif tag == "Boost":
                    slot["boost"] = True
                elif tag == "Upg":
                    slot["upg"] = True
                elif len(tag) == 4 and tag.startswith("Lv_") and "1" <= tag[3] <= "5":
                    slot["level"] = ord(tag[3]) - 48
                elif (tag.startswith("SkR_") or tag.startswith("SkB_")) and _is_valid_id(tag[4:]):
                    slot["id"] = tag[4:]
            continue

        if node.startswith("WC4_ScanGen_"):
            gid = node[12:]
            if _is_valid_id(gid):
                if phase == 0:
                    phase = 1
                if not any(gid.startswith(p) for p in _EXCLUDED_GEN_PREFIXES):
                    owned_ids.add(gid)
            continue

        if node.startswith("WC4_ScanElite_"):
            parsed_elite = _parse_elite_node(node)
            if parsed_elite is not None:
                phase = 3
                uid, lv_val = parsed_elite
                prev = elite_levels.get(uid, -2)
                if lv_val > prev:
                    elite_levels[uid] = lv_val
            continue

        if node.startswith("WC4_ScanBoxHqD") and len(node) == 17 and node[15] == "_":
            if d1 is None and node[14] == "1" and "1" <= node[16] <= "9":
                d1 = node[16]
            elif d2 is None and d1 is not None and node[14] == "2" and "0" <= node[16] <= "9":
                d2 = node[16]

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
