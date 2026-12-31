"""Parse a MaaFwApp Android `maafw_logs_*.zip` (or raw `maafw.log`) into Account Box reports.

Android releases already bundle the lightweight native `libwc4export.so` agent to write
`/sdcard/Download/MaaWC4_account_box.json` & `.md` directly on-device. This offline CLI tool
re-parses any exported `maafw_logs_*.zip` or raw `maafw.log` on PC and enriches the output
with the full static community stats tables under `agent/data/` (`generals_stats.json`,
`elite_forces_stats.json`, `skills_stats.json`).

Usage:
    python tools/parse_android_log.py "d:\\Tencent Files\\maafw_logs_20261229_003251.zip"
    python tools/parse_android_log.py path/to/maafw.log --out-dir ./out
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.custom._common import atomic_write_pair, atomic_write_text
from agent.custom.box_advisor import render_community_card_markdown
from agent.custom.box_export import build_account_box_payload, render_account_box_markdown
from agent.custom.cuba_stats import parse_cuba_stats_from_log, render_cuba_stats_markdown
from agent.custom.elite_export import load_elite_catalog
from agent.custom.game_data import enrich_account_box
from agent.custom.general_details_scan import merge_general_details_into_payload
from agent.custom.generals_export import load_roster
from agent.custom.log_parser import (
    find_latest_run_start as _find_latest_run_start,
    load_skills_meta as _load_skills_meta,
    parse_maafw_log,
)

__all__ = [
    "_find_latest_run_start",
    "_load_skills_meta",
    "export_box_from_log",
    "parse_maafw_log",
]


def _read_maafw_log_text(input_path: Path) -> str:
    if input_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(input_path) as zf:
            candidates = [
                n for n in zf.namelist() if n.endswith("log/maafw.log") or n.endswith("maafw.log")
            ]
            if not candidates:
                raise FileNotFoundError(f"ZIP 中未找到 maafw.log: {input_path}")
            target = next((n for n in candidates if n == "log/maafw.log"), candidates[0])
            return zf.read(target).decode("utf-8", errors="replace")
    return input_path.read_text(encoding="utf-8", errors="replace")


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
    # Check catalog matches, not just raw node strings or the presence of a start marker.
    summary = payload["summary"]
    if not (summary["hq_level"] or summary["owned_generals"] or summary["unlocked_elite_forces"]):
        raise ValueError("最近一次扫描没有可识别的等级、将领或精英部队，已保留原有报告")
    payload = enrich_account_box(payload)
    merge_general_details_into_payload(payload, parsed["details_by_id"])

    raw_json = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    raw_md = render_account_box_markdown(payload)
    raw_card = render_community_card_markdown(payload)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "account_box.json"
    md_path = out_dir / "account_box.md"
    atomic_write_pair(json_path, raw_json, md_path, raw_md)
    atomic_write_text(out_dir / "account_box_card.md", raw_card)
    return json_path, md_path, payload


def export_cuba_stats_from_log(input_path: Path, out_dir: Path) -> tuple[Path, Path, dict[str, Any]]:
    raw_text = _read_maafw_log_text(input_path)
    payload = parse_cuba_stats_from_log(raw_text)
    raw_json = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    raw_md = render_cuba_stats_markdown(payload)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "cuba_stats.json"
    md_path = out_dir / "cuba_stats.md"
    atomic_write_pair(json_path, raw_json, md_path, raw_md)
    return json_path, md_path, payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description="解析 Android MaaFwApp 导出的 maafw_logs_*.zip 或 maafw.log，生成完整 Box 报告或 1943 古巴挂机战报"
    )
    parser.add_argument("input", type=Path, help="maafw_logs_*.zip 或 maafw.log 文件路径")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=PROJECT_ROOT,
        help="输出目录（默认项目根目录）",
    )
    parser.add_argument(
        "--cuba",
        action="store_true",
        help="改为解析 1943 古巴挂机战报并导出 cuba_stats.json 与 cuba_stats.md",
    )
    args = parser.parse_args()

    if args.cuba:
        try:
            json_path, md_path, payload = export_cuba_stats_from_log(args.input, args.out_dir)
        except (ValueError, OSError, zipfile.BadZipFile) as exc:
            parser.error(str(exc))
        s = payload["summary"]
        print(
            f"古巴战报解析完成: 共 {s['total_rounds']} 把 (胜 {s['victories']} / 负 {s['failures']}), "
            f"总耗时 {s['total_duration_text']}, 均耗 {s['avg_round_text']}, 异常自愈 {s['recoveries']} 次"
        )
        print(f"已写入: {json_path}")
        print(f"已写入: {md_path}")
        return 0

    try:
        json_path, md_path, payload = export_box_from_log(args.input, args.out_dir)
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    hq = payload["account"]["hq_level"]
    gen_cnt = payload["generals"]["owned_count"]
    gen_total = payload["generals"]["total_catalog"]
    det_cnt = payload.get("actual_details_count", 0)
    el_cnt = payload["elite_forces"]["unlocked_count"]
    el_total = payload["elite_forces"]["total_catalog"]
    print(f"解析完成: HQ Lv.{hq or '未知'} | 将领 {gen_cnt}/{gen_total} (含详情 {det_cnt}) | 精英部队 {el_cnt}/{el_total}")
    print(f"已写入: {json_path}")
    print(f"已写入: {md_path}")
    print(f"已写入: {args.out_dir / 'account_box_card.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
