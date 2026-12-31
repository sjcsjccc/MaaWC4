"""Convert an exported `account_box.json` into community Q&A cards, AI prompts, compact MCP JSON, or SVG cards.

Examples:
    python tools/box_advisor.py account_box.json
    python tools/box_advisor.py account_box.json --format ai-prompt --goal "1943挑战征服速通"
    python tools/box_advisor.py account_box.json --format compact-json -o box_mcp.json
    python tools/box_advisor.py account_box.json --format svg -o account_box_card.svg
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.custom._common import atomic_write_text
from agent.custom.box_advisor import (
    build_compact_ai_context,
    render_ai_advisor_prompt,
    render_box_card_svg,
    render_community_card_markdown,
    render_community_post_block,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="从 MaaWC4 导出的 account_box.json 生成社区求配将卡片、AI 提示词、紧凑 MCP JSON 或 SVG 战力卡片",
    )
    parser.add_argument(
        "box_json",
        nargs="?",
        default="account_box.json",
        help="account_box.json 路径（默认当前目录 account_box.json）",
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "card", "ai-prompt", "compact-json", "svg"),
        default="markdown",
        help="输出格式：markdown（含社区卡片+AI提示词）、card（纯文本卡片）、ai-prompt、compact-json、svg",
    )
    parser.add_argument(
        "--goal",
        default="",
        help="自定义咨询目标，如 '1943挑战征服速通' 或 '入侵与前沿推图'",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="",
        help="输出文件路径（省略则打印到标准输出）",
    )
    args = parser.parse_args(argv)

    src = Path(args.box_json)
    if not src.is_file():
        print(f"未找到账号 Box 文件: {src}", file=sys.stderr)
        return 1

    payload = json.loads(src.read_text(encoding="utf-8"))
    goal = args.goal.strip() or None

    if args.format == "markdown":
        content = render_community_card_markdown(payload, goal=goal)
    elif args.format == "card":
        content = render_community_post_block(payload) + "\n"
    elif args.format == "ai-prompt":
        content = render_ai_advisor_prompt(payload, goal=goal) + "\n"
    elif args.format == "compact-json":
        content = json.dumps(build_compact_ai_context(payload), ensure_ascii=False, indent=2) + "\n"
    else:
        content = render_box_card_svg(payload)

    if args.output:
        out_path = Path(args.output)
        atomic_write_text(out_path, content)
        print(f"已导出 ({args.format}): {out_path}")
    else:
        sys.stdout.write(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
