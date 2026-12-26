"""MaaFramework AgentServer entry point for MaaWC4 (PI v2 compatible)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# When launched by MFAAvalonia (or another PI v2 host), prefer the host's bundled
# MaaAgentServer binary so AgentClient & AgentServer protocol versions always match.
if not os.environ.get("MAAFW_BINARY_PATH"):
    cwd_native = Path.cwd() / "runtimes" / "win-x64" / "native"
    if (cwd_native / "MaaAgentServer.dll").exists():
        os.environ["MAAFW_BINARY_PATH"] = str(cwd_native)

from maa.agent.agent_server import AgentServer
from maa.tasker import Tasker

from agent.registry import register_to_agent_server


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python agent/main.py <socket_id>", file=sys.stderr)
        return 2

    socket_id = sys.argv[-1]
    log_dir = PROJECT_ROOT / "debug"
    log_dir.mkdir(parents=True, exist_ok=True)
    Tasker.set_log_dir(log_dir)

    register_to_agent_server()

    if not AgentServer.start_up(socket_id):
        print(f"Failed to start MaaWC4 AgentServer with socket_id={socket_id!r}", file=sys.stderr)
        return 1

    try:
        AgentServer.join()
    finally:
        AgentServer.shut_down()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
