"""Battle statistics tracker & report generator for 1943 Challenge Conquest (Cuba).

Tracks per-round victory / failure outcomes, round duration, average duration,
and crash-recovery counts during a `WC4_Conquest1943Cuba` task run. Writes
`cuba_stats.json` + `cuba_stats.md` and injects dynamic `focus` notifications
onto `WC4_CubaRoundStatsToast` / `WC4_CubaLoopDone` / `WC4_CubaRecoverExhausted`.

Also provides an offline `maafw.log` parser (`parse_cuba_stats_from_log`) with
identical JSON/Markdown output schema for cross-platform C++ parity and post-run
log analysis.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from maa.context import Context
    from maa.custom_action import CustomAction
except ImportError:  # pragma: no cover - allow offline tools without maafw
    Context = Any  # type: ignore[misc,assignment]
    CustomAction = object  # type: ignore[misc,assignment]

from agent.custom._common import (
    PROJECT_ROOT,
    atomic_write_pair,
    parse_json_param,
    resolve_output_targets,
    scan_task_id,
)

_RE_LOG_TS = re.compile(r"^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})(?:\.\d+)?\]")
_RE_NODE_NAME = re.compile(r'"name":"([^"]+)"')

OUTCOME_CN = {
    "victory": "胜利",
    "failure": "失败",
    "unknown": "其他/未知",
}


def format_duration_cn(seconds: float | int) -> str:
    """Format seconds as a compact Chinese duration string (e.g. `1小时05分12秒` / `3分42秒` / `45秒`)."""
    sec = max(0, int(round(seconds)))
    hours, rem = divmod(sec, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}小时{minutes:02d}分{secs:02d}秒"
    if minutes > 0:
        return f"{minutes}分{secs:02d}秒"
    return f"{secs}秒"


@dataclass
class _CubaSession:
    started_at: str
    session_start_mono: float
    round_start_mono: float
    prev_victory_hits: int = 0
    prev_failure_hits: int = 0
    prev_fallback_hits: int = 0
    rounds: list[dict[str, Any]] = field(default_factory=list)
    recoveries: int = 0
    status: str = "running"
    finished_at: str | None = None


_SESSION_LOCK = threading.Lock()
_SESSIONS: dict[int, _CubaSession] = {}


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def build_cuba_stats_payload(
    rounds: list[dict[str, Any]],
    *,
    started_at: str,
    finished_at: str | None = None,
    total_duration_sec: int = 0,
    recoveries: int = 0,
    status: str = "running",
) -> dict[str, Any]:
    """Build normalized JSON payload for 1943 Cuba conquest battle statistics."""
    total_rounds = len(rounds)
    victories = sum(1 for r in rounds if r.get("outcome") == "victory")
    failures = sum(1 for r in rounds if r.get("outcome") == "failure")
    unknown = total_rounds - victories - failures
    decided = victories + failures
    win_rate_pct = round(victories * 100.0 / decided, 1) if decided > 0 else None

    round_durations = [max(0, int(r.get("duration_sec", 0))) for r in rounds]
    sum_round_sec = sum(round_durations)
    effective_total_sec = max(int(total_duration_sec), sum_round_sec)
    avg_round_sec = int(round(sum_round_sec / total_rounds)) if total_rounds > 0 else 0

    return {
        "schema_version": 1,
        "task": "WC4_Conquest1943Cuba",
        "status": status,
        "started_at": started_at,
        "updated_at": finished_at or _now_iso(),
        "finished_at": finished_at,
        "summary": {
            "total_rounds": total_rounds,
            "victories": victories,
            "failures": failures,
            "unknown": unknown,
            "win_rate_pct": win_rate_pct,
            "recoveries": max(0, int(recoveries)),
            "total_duration_sec": effective_total_sec,
            "avg_round_sec": avg_round_sec,
            "total_duration_text": format_duration_cn(effective_total_sec),
            "avg_round_text": format_duration_cn(avg_round_sec),
        },
        "rounds": rounds,
    }


def _format_wl_clause(summary: dict[str, Any]) -> str:
    v = int(summary.get("victories", 0))
    f = int(summary.get("failures", 0))
    u = int(summary.get("unknown", 0))
    wr = summary.get("win_rate_pct")
    parts = [f"胜 {v} / 负 {f}"]
    if u > 0:
        parts.append(f"其他 {u}")
    wl = " / ".join(parts)
    if wr is not None:
        return f"{wl}，胜率 {wr:.1f}%"
    return wl


def format_cuba_round_toast(payload: dict[str, Any]) -> str:
    """Format a compact single-line live focus message emitted after each round."""
    s = payload["summary"]
    rounds = payload.get("rounds") or []
    last_dur = format_duration_cn(rounds[-1]["duration_sec"]) if rounds else "0秒"
    return (
        f"📊 战报更新：已完成 {s['total_rounds']} 把（{_format_wl_clause(s)}）"
        f" | 本把 {last_dur} | 均耗 {s['avg_round_text']} | 异常自愈 {s['recoveries']} 次"
    )


def format_cuba_final_toast(payload: dict[str, Any], *, exhausted: bool = False) -> str:
    """Format the final summary focus message pushed when the Cuba task ends."""
    s = payload["summary"]
    if exhausted:
        return (
            f"⚠️ 1943古巴异常自愈达上限（3次）已安全停止 | "
            f"已完成 {s['total_rounds']} 把（{_format_wl_clause(s)}），"
            f"总耗时 {s['total_duration_text']}，均耗 {s['avg_round_text']}（战报已保存至 cuba_stats.md）"
        )
    return (
        f"🏁 1943古巴挂机完成！共 {s['total_rounds']} 把（{_format_wl_clause(s)}），"
        f"总耗时 {s['total_duration_text']}，均耗 {s['avg_round_text']}，"
        f"异常自愈 {s['recoveries']} 次（战报已保存至 cuba_stats.md）"
    )


def render_cuba_stats_markdown(payload: dict[str, Any]) -> str:
    """Render a readable Markdown battle report for 1943 Cuba overnight farming."""
    s = payload["summary"]
    status = payload.get("status", "running")
    status_cn = {
        "completed": "已完成全部设定局数",
        "recover_exhausted": "异常自愈达上限后安全停止",
        "running": "挂机进行中",
    }.get(status, status)
    wr = s.get("win_rate_pct")
    wr_text = f"{wr:.1f}%" if wr is not None else "暂无"

    lines = [
        "# 《世界征服者4》1943 挑战征服（古巴）挂机战报",
        "",
        f"- **任务状态**: {status_cn}",
        f"- **开始时间**: `{payload.get('started_at', '')}`",
        f"- **更新时间**: `{payload.get('updated_at', '')}`",
        f"- **完成局数**: {s['total_rounds']} 把（{_format_wl_clause(s)}）",
        f"- **胜率**: {wr_text}",
        f"- **总耗时**: {s['total_duration_text']}",
        f"- **平均每把耗时**: {s['avg_round_text']}",
        f"- **异常闪退自愈**: {s['recoveries']} 次",
        "",
    ]

    rounds = payload.get("rounds") or []
    if rounds:
        lines.extend(
            [
                "## 分局明细",
                "",
                "| 局数 | 结果 | 耗时 | 结算时间 |",
                "| --- | --- | --- | --- |",
            ]
        )
        for item in rounds:
            outcome = OUTCOME_CN.get(str(item.get("outcome", "unknown")), str(item.get("outcome", "")))
            dur = format_duration_cn(item.get("duration_sec", 0))
            fin = item.get("finished_at", "-")
            lines.append(f"| 第 {item.get('round', '?')} 把 | {outcome} | {dur} | `{fin}` |")
        lines.append("")

    return "\n".join(lines)


def _parse_log_timestamp(line: str) -> tuple[str | None, float | None]:
    m = _RE_LOG_TS.match(line)
    if not m:
        return None, None
    ts_str = m.group(1)
    try:
        dt = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
        return ts_str.replace(" ", "T"), dt.timestamp()
    except ValueError:
        return None, None


def parse_cuba_stats_from_log(text: str) -> dict[str, Any]:
    """Parse the latest 1943 Cuba run from a MaaFramework `maafw.log` text."""
    lines = text.splitlines()
    # Find the latest run start: a WC4_CubaLogStart1 (first round of a run) or WC4_Conquest1943Cuba
    # that is NOT preceded immediately by a loop-back WC4_CubaLogDone*.
    run_start_idx = 0
    seen_done = False
    for i, line in enumerate(lines):
        if "PipelineTask node done" not in line or "CommandAction" in line:
            continue
        m = _RE_NODE_NAME.search(line)
        if not m:
            continue
        node = m.group(1)
        if node == "WC4_CubaLogStart1":
            run_start_idx = i
            seen_done = False
        elif node == "WC4_Conquest1943Cuba" and not seen_done:
            run_start_idx = i
        elif node.startswith("WC4_CubaLogDone"):
            seen_done = True
        elif node in ("WC4_CubaLoopDone", "WC4_CubaRecoverExhausted"):
            seen_done = False

    # Back up slightly if WC4_CubaEnterRound immediately preceded WC4_CubaLogStart1
    if run_start_idx > 0:
        for back in range(run_start_idx - 1, max(-1, run_start_idx - 6), -1):
            ln = lines[back]
            if "PipelineTask node done" not in ln or "CommandAction" in ln:
                continue
            m = _RE_NODE_NAME.search(ln)
            if m and m.group(1) in ("WC4_CubaEnterRound", "WC4_Conquest1943Cuba"):
                run_start_idx = back

    started_at: str | None = None
    start_epoch: float | None = None
    last_ts: str | None = None
    last_epoch: float | None = None

    round_start_epoch: float | None = None
    cur_outcome: str | None = None
    rounds: list[dict[str, Any]] = []
    recoveries = 0
    status = "running"

    for line in lines[run_start_idx:]:
        if "PipelineTask node done" not in line or "CommandAction" in line:
            continue
        m = _RE_NODE_NAME.search(line)
        if not m:
            continue
        node = m.group(1)
        if not (node.startswith("WC4_Cuba") or node == "WC4_Conquest1943Cuba"):
            continue
        ts_iso, epoch = _parse_log_timestamp(line)
        if ts_iso is not None:
            if started_at is None:
                started_at = ts_iso
                start_epoch = epoch
            last_ts = ts_iso
            last_epoch = epoch

        if node == "WC4_CubaEnterRound":
            round_start_epoch = epoch
            cur_outcome = None
        elif node == "WC4_CubaVictoryBanner":
            cur_outcome = "victory"
        elif node in ("WC4_CubaFailureBanner", "WC4_CubaFallbackTapSettlement"):
            if cur_outcome != "victory":
                cur_outcome = "failure"
        elif node == "WC4_CubaRecoverFromError":
            recoveries += 1
        elif node == "WC4_CubaRoundComplete":
            dur = 0
            if round_start_epoch is not None and epoch is not None and epoch >= round_start_epoch:
                dur = int(round(epoch - round_start_epoch))
            rounds.append(
                {
                    "round": len(rounds) + 1,
                    "outcome": cur_outcome or "unknown",
                    "duration_sec": dur,
                    "finished_at": ts_iso or _now_iso(),
                }
            )
            cur_outcome = None
            round_start_epoch = None
        elif node == "WC4_CubaLoopDone":
            status = "completed"
        elif node == "WC4_CubaRecoverExhausted":
            status = "recover_exhausted"

    total_sec = 0
    if start_epoch is not None and last_epoch is not None and last_epoch >= start_epoch:
        total_sec = int(round(last_epoch - start_epoch))

    return build_cuba_stats_payload(
        rounds,
        started_at=started_at or _now_iso(),
        finished_at=last_ts if status != "running" else None,
        total_duration_sec=total_sec,
        recoveries=recoveries,
        status=status,
    )


def _safe_hit_count(context: Any, node_name: str) -> int:
    try:
        return int(context.get_hit_count(node_name))
    except Exception:
        return 0


def _override_focus(context: Any, node_name: str, message: str) -> None:
    try:
        context.override_pipeline(
            {
                node_name: {
                    "focus": {
                        "Node.Action.Succeeded": message,
                    }
                }
            }
        )
    except Exception as exc:
        print(f"[WC4_CubaStatsReport] 覆盖 {node_name} focus 失败: {exc}", file=sys.stderr)


def _write_stats_files(payload: dict[str, Any], params: dict[str, Any]) -> None:
    if params.get("write_files") is False:
        return
    # Avoid polluting repository root during unrelated pytest runs unless output_path is explicitly provided.
    if os.environ.get("PYTEST_CURRENT_TEST") and not params.get("output_path"):
        return

    raw_json = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    raw_md = render_cuba_stats_markdown(payload)
    targets = resolve_output_targets("cuba_stats.json", params, project_root=PROJECT_ROOT)
    for out_path in targets:
        try:
            atomic_write_pair(out_path, raw_json, out_path.with_suffix(".md"), raw_md)
        except Exception as exc:
            print(f"[WC4_CubaStatsReport] 写入战报失败 ({out_path}): {exc}", file=sys.stderr)


class CubaStatsReportAction(CustomAction):
    """Track per-round Cuba 1943 outcomes/durations and emit live + final focus battle reports."""

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        params = parse_json_param(getattr(argv, "custom_action_param", None))
        event = str(params.get("event", "finish")).strip().lower()
        task_id = scan_task_id(argv)
        session_key = int(task_id) if task_id is not None else 0
        now_mono = time.monotonic()

        v_hits = _safe_hit_count(context, "WC4_CubaVictoryBanner")
        f_hits = _safe_hit_count(context, "WC4_CubaFailureBanner")
        fb_hits = _safe_hit_count(context, "WC4_CubaFallbackTapSettlement")
        rec_hits = _safe_hit_count(context, "WC4_CubaRecoverFromError")

        with _SESSION_LOCK:
            sess = _SESSIONS.get(session_key)
            if sess is None:
                sess = _CubaSession(
                    started_at=_now_iso(),
                    session_start_mono=now_mono,
                    round_start_mono=now_mono,
                    prev_victory_hits=v_hits,
                    prev_failure_hits=f_hits,
                    prev_fallback_hits=fb_hits,
                    recoveries=rec_hits,
                )
                _SESSIONS[session_key] = sess

            if event == "round_start":
                sess.round_start_mono = now_mono
                sess.prev_victory_hits = v_hits
                sess.prev_failure_hits = f_hits
                sess.prev_fallback_hits = fb_hits
                sess.recoveries = rec_hits
                return CustomAction.RunResult(success=True)

            if event == "round_end":
                delta_v = max(0, v_hits - sess.prev_victory_hits)
                delta_f = max(0, f_hits - sess.prev_failure_hits) + max(0, fb_hits - sess.prev_fallback_hits)
                if delta_v > 0:
                    outcome = "victory"
                elif delta_f > 0:
                    outcome = "failure"
                else:
                    outcome = "unknown"
                round_sec = max(0, int(round(now_mono - sess.round_start_mono)))
                sess.rounds.append(
                    {
                        "round": len(sess.rounds) + 1,
                        "outcome": outcome,
                        "duration_sec": round_sec,
                        "finished_at": _now_iso(),
                    }
                )
                sess.prev_victory_hits = v_hits
                sess.prev_failure_hits = f_hits
                sess.prev_fallback_hits = fb_hits
                sess.recoveries = rec_hits
                payload = build_cuba_stats_payload(
                    list(sess.rounds),
                    started_at=sess.started_at,
                    total_duration_sec=max(0, int(round(now_mono - sess.session_start_mono))),
                    recoveries=sess.recoveries,
                    status="running",
                )
                toast = format_cuba_round_toast(payload)
                _override_focus(context, "WC4_CubaRoundStatsToast", toast)
                _write_stats_files(payload, params)
                return CustomAction.RunResult(success=True)

            # finish / exhausted
            is_exhausted = event == "exhausted"
            sess.recoveries = rec_hits
            sess.status = "recover_exhausted" if is_exhausted else "completed"
            sess.finished_at = _now_iso()
            payload = build_cuba_stats_payload(
                list(sess.rounds),
                started_at=sess.started_at,
                finished_at=sess.finished_at,
                total_duration_sec=max(0, int(round(now_mono - sess.session_start_mono))),
                recoveries=sess.recoveries,
                status=sess.status,
            )
            _SESSIONS.pop(session_key, None)

        target_node = "WC4_CubaRecoverExhausted" if is_exhausted else "WC4_CubaLoopDone"
        final_toast = format_cuba_final_toast(payload, exhausted=is_exhausted)
        _override_focus(context, target_node, final_toast)
        _write_stats_files(payload, params)
        return CustomAction.RunResult(success=True)
