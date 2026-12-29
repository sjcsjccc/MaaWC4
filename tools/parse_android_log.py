"""Parse a MaaFwApp Android `maafw_logs_*.zip` (or raw `maafw.log`) into Account Box reports.

Because the Android `MaaFwApp` build does not include `Boost.Process`, `Command` export nodes
cannot write `/sdcard/Download/*.json` directly on-device. However, every pure-JSON scan node
is still recorded verbatim in `log/maafw.log`. This tool extracts the latest scan run from
that log and produces enriched `account_box.json` + `account_box.md` using the exact same
data model and static stats tables as the PC Python Agent.

Usage:
    python tools/parse_android_log.py "d:\\Tencent Files\\maafw_logs_20261229_003251.zip"
    python tools/parse_android_log.py path/to/maafw.log --out-dir ./out
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.custom.box_export import build_account_box_payload, render_account_box_markdown
from agent.custom.elite_export import load_elite_catalog
from agent.custom.game_data import enrich_account_box
from agent.custom.general_details_scan import merge_general_details_into_payload
from agent.custom.generals_export import load_roster

SKILLS_CATALOG_PATH = PROJECT_ROOT / "assets" / "resource" / "base" / "image" / "hq" / "skills" / "catalog.json"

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


def _load_skills_meta() -> dict[str, dict[str, str]]:
    if not SKILLS_CATALOG_PATH.exists():
        return {}
    entries = json.loads(SKILLS_CATALOG_PATH.read_text(encoding="utf-8"))
    return {
        str(it["id"]): {
            "title_en": str(it.get("title_en", "")),
            "name_cn": str(it.get("name_cn", it["id"])),
        }
        for it in entries
        if it.get("id")
    }


def _read_maafw_log_text(input_path: Path) -> str:
    if input_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(input_path) as zf:
            candidates = [n for n in zf.namelist() if n.endswith("log/maafw.log") or n.endswith("maafw.log")]
            if not candidates:
                raise FileNotFoundError(f"ZIP 中未找到 maafw.log: {input_path}")
            # Prefer exact `log/maafw.log`
            target = next((n for n in candidates if n == "log/maafw.log"), candidates[0])
            return zf.read(target).decode("utf-8", errors="replace")
    return input_path.read_text(encoding="utf-8", errors="replace")


def _find_latest_run_start(lines: list[str]) -> tuple[int, str]:
    """Locate the start line index of the latest Box / Generals / Details / Elite scan run.

    If a standalone scan (Generals / Details / Elite) ran *after* the previous Box run
    reached `WC4_ScanBoxFinish`, start from that newer standalone run instead of rewinding
    to the older `WC4_ScanBoxStartMarker` and mixing stale data.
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

    min_after = 0
    if box_start >= 0:
        # Unfinished Box run, or no standalone scan started after the Box run finished.
        if box_end < box_start or max(gen_start, gd_start, elite_start) <= box_end:
            return box_start, "WC4_ScanBoxStartMarker"
        min_after = box_end + 1

    has_gen = gen_start >= min_after
    has_gd = gd_start >= min_after
    has_elite = elite_start >= min_after

    if has_gen and (not has_elite or gen_start > elite_start):
        # If a standalone details run happened after an earlier Generals+Details export finished,
        # start from `WC4_GD_Entry` instead of mixing the earlier Recruit list.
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


def parse_maafw_log(text: str) -> dict[str, Any]:
    """Extract HQ level, owned generals, elite force levels, and general details from log text."""
    lines = text.splitlines()
    start_idx, start_marker = _find_latest_run_start(lines)
    skills_meta = _load_skills_meta()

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


def export_box_from_log(input_path: Path, out_dir: Path) -> tuple[Path, Path, dict[str, Any]]:
    raw_text = _read_maafw_log_text(input_path)
    parsed = parse_maafw_log(raw_text)

    roster = load_roster()
    catalog = load_elite_catalog()
    # Keep `owned_ids` consistent with any scanned detail faces if log was a standalone details run
    owned_ids = set(parsed["owned_ids"])
    if not owned_ids and parsed["details_by_id"]:
        owned_ids.update(parsed["details_by_id"].keys())

    payload = build_account_box_payload(
        owned_ids,
        roster,
        parsed["elite_levels"],
        catalog,
        hq_level=parsed["hq_level"],
    )
    enrich_account_box(payload)
    merge_general_details_into_payload(payload, parsed["details_by_id"])

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "account_box.json"
    md_path = out_dir / "account_box.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_account_box_markdown(payload), encoding="utf-8")
    return json_path, md_path, payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description="解析 Android MaaFwApp 导出的 maafw_logs_*.zip 或 maafw.log，生成完整 account_box.json 与 account_box.md"
    )
    parser.add_argument("input", type=Path, help="maafw_logs_*.zip 或 maafw.log 文件路径")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=PROJECT_ROOT,
        help="输出目录（默认项目根目录）",
    )
    args = parser.parse_args()

    json_path, md_path, payload = export_box_from_log(args.input, args.out_dir)
    hq = payload["account"]["hq_level"]
    gen_cnt = payload["generals"]["owned_count"]
    det_cnt = payload.get("actual_details_count", 0)
    el_cnt = payload["elite_forces"]["unlocked_count"]
    print(f"解析完成: HQ Lv.{hq or '未知'} | 将领 {gen_cnt}/103 (含详情 {det_cnt}) | 精英部队 {el_cnt}/47")
    print(f"已写入: {json_path}")
    print(f"已写入: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
