"""Community Q&A card, AI advisor prompt, compact MCP JSON, and SVG card generator for WC4 Account Box.

Strictly Python stdlib only so it runs cleanly in both the full Agent environment
and lightweight offline CLI invocations (`tools/box_advisor.py`).
"""

from __future__ import annotations

from html import escape as html_escape
from typing import Any

TIER_CN = {"gold": "金将", "silver": "银将", "bronze": "铜将"}
ROLE_CN = {
    "tank": "坦克",
    "artillery": "火炮",
    "infantry": "步兵",
    "navy": "海军",
    "air": "空军",
}
ROLE_STAR_KEY = {
    "tank": "armor",
    "artillery": "artillery",
    "infantry": "infantry",
    "navy": "navy",
    "air": "air",
}
ROLE_STAR_CN = {
    "armor": "装",
    "artillery": "炮",
    "infantry": "步",
    "navy": "海",
    "air": "空",
    "marching": "行",
}
ELITE_CAT_CN = {
    "infantry": "步兵",
    "armor": "装甲",
    "artillery": "火炮",
    "navy": "舰船",
    "air": "空军",
}
TIER_ORDER = {"gold": 0, "silver": 1, "bronze": 2}


def _format_general_brief(item: dict[str, Any]) -> str:
    """Format a general compactly, attaching scanned main star + top skills when present."""
    name = str(item.get("name") or item.get("id") or "")
    actual_stars = item.get("actual_stars")
    actual_skills = item.get("actual_skills")
    tags: list[str] = []

    if isinstance(actual_stars, dict):
        role = str(item.get("default_role") or "")
        star_key = ROLE_STAR_KEY.get(role)
        if star_key and isinstance(actual_stars.get(star_key), dict):
            val = int(actual_stars[star_key].get("current", 0) or 0)
            if val > 0:
                tags.append(f"{val}★{ROLE_STAR_CN[star_key]}")

    if isinstance(actual_skills, list) and actual_skills:
        sk_parts: list[str] = []
        for sk in actual_skills[:5]:
            nm = str(sk.get("name_cn") or sk.get("title_en") or "").strip()
            if not nm or nm == "未知技能":
                continue
            lv = sk.get("level")
            mark = "*" if sk.get("is_customizable") else ""
            sk_parts.append(f"{nm}{lv if lv else ''}{mark}")
        if sk_parts:
            tags.append("/".join(sk_parts))

    return f"{name}[{'|'.join(tags)}]" if tags else name


def _sorted_elite_units(payload: dict[str, Any]) -> list[dict[str, Any]]:
    elite = payload.get("elite_forces") or {}
    units = list(elite.get("unlocked_units") or [])
    if not units and isinstance(elite.get("units"), list):
        units = [u for u in elite["units"] if u.get("unlocked")]
    return sorted(
        units,
        key=lambda u: (-(int(u.get("level") or 0)), str(u.get("category") or ""), str(u.get("name") or "")),
    )


def render_community_post_block(payload: dict[str, Any]) -> str:
    """Render a compact, copy-paste-ready community post card for Tieba/NGA/Bilibili/QQ."""
    acc = payload.get("account") or {}
    hq_lv = acc.get("hq_level")
    if hq_lv is None:
        hq_lv = (payload.get("summary") or {}).get("hq_level")
    res = acc.get("resources") or {}
    gen = payload.get("generals") or {}
    elite = payload.get("elite_forces") or {}

    gen_list = list(gen.get("list") or [])
    by_tier = gen.get("by_tier") or {}
    gold_n = len(by_tier.get("gold") or [])
    silver_n = len(by_tier.get("silver") or [])
    bronze_n = len(by_tier.get("bronze") or [])
    owned_n = int(gen.get("owned_count", len(gen_list)))
    total_gen = int(gen.get("total_catalog", 103))

    unlocked = _sorted_elite_units(payload)
    unlocked_n = int(elite.get("unlocked_count", len(unlocked)))
    total_elite = int(elite.get("total_catalog", 47))

    hq_str = f"Lv.{hq_lv}" if hq_lv else "未知"
    tier_str = f"（金 {gold_n} / 银 {silver_n} / 铜 {bronze_n}）" if (gold_n + silver_n + bronze_n) > 0 else ""

    lines: list[str] = [
        f"【世征4 账号 Box 速览】指挥官 {hq_str} | 将领 {owned_n}/{total_gen}{tier_str} | 精英部队 {unlocked_n}/{total_elite}",
    ]
    if res:
        res_parts: list[str] = []
        if "medals" in res:
            res_parts.append(f"勋章 {int(res['medals']):,}")
        if "gold" in res:
            res_parts.append(f"金币 {int(res['gold']):,}")
        if res_parts:
            lines.append(f"【当前资源】{' | '.join(res_parts)}")

    lines.append("")
    lines.append("■ 主力将领（按兵种，金将优先；* 表示自选技能格）")
    by_role_items: dict[str, list[dict[str, Any]]] = {r: [] for r in ("tank", "artillery", "infantry", "navy", "air")}
    other_items: list[dict[str, Any]] = []
    for item in gen_list:
        role = str(item.get("default_role") or "")
        if role in by_role_items:
            by_role_items[role].append(item)
        else:
            other_items.append(item)

    if gen_list:
        for role_key in ("tank", "artillery", "infantry", "navy", "air"):
            bucket = sorted(
                by_role_items[role_key],
                key=lambda x: (TIER_ORDER.get(str(x.get("tier") or ""), 9), str(x.get("name") or "")),
            )
            if not bucket:
                continue
            briefs = "、".join(_format_general_brief(it) for it in bucket)
            lines.append(f"- {ROLE_CN[role_key]}({len(bucket)}): {briefs}")
        if other_items:
            lines.append(f"- 其他({len(other_items)}): {'、'.join(_format_general_brief(it) for it in other_items)}")
    else:
        lines.append("- 暂无已识别将领")

    lines.append("")
    lines.append("■ 精英部队练度（按等级从高到低）")
    if unlocked:
        top_tier = [u for u in unlocked if int(u.get("level") or 0) >= 5]
        rest_tier = [u for u in unlocked if int(u.get("level") or 0) < 5]
        if top_tier:
            fmt_top = "、".join(f"{u.get('name', u.get('id'))} Lv.{u['level']}" for u in top_tier)
            lines.append(f"- 高阶主力(Lv.5+, {len(top_tier)}): {fmt_top}")
        if rest_tier:
            fmt_rest = "、".join(
                f"{u.get('name', u.get('id'))} Lv.{u['level'] if int(u.get('level') or 0) > 0 else '?'}"
                for u in rest_tier
            )
            label = "其余已解锁" if top_tier else "已解锁部队"
            lines.append(f"- {label}({len(rest_tier)}): {fmt_rest}")
    else:
        lines.append("- 暂无已解锁精英部队")

    return "\n".join(lines)


def render_ai_advisor_prompt(payload: dict[str, Any], *, goal: str | None = None) -> str:
    """Render a ready-to-paste LLM prompt for general pairing & upgrade planning."""
    target_goal = (goal or "").strip() or "综合提升（挑战征服 / 精英活动 / 入侵 / 前沿推图）"
    card = render_community_post_block(payload)
    return "\n".join(
        [
            "你是一位精通《世界征服者4》（World Conqueror 4）版本机制、将领技能协同与精英部队培养路线的资深顾问。",
            f"请结合我下面由 MaaWC4 实机扫描导出的账号 Box 数据，围绕【{target_goal}】给出可执行建议：",
            "",
            card,
            "",
            "请按以下 5 点分条回答（尽量给出明确优先级，不要泛泛而谈）：",
            "1. **当前主力编队与兵种搭配**：各兵种一/二/三号将怎么搭，优先配哪些高阶精英部队？",
            "2. **技能洗练与勋章投入优先级**：现有将领中哪些自选技能格（带 *）最值得先改/先升满？",
            "3. **下一位最值得入手的将领**：补齐我当前 Box 的最大短板（给出 Top 3 顺序及理由）。",
            "4. **精英部队培养路线**：碎片/徽章资源优先倾斜给哪几支精英部队收益最高？",
            "5. **针对当前目标的实战思路**：具体到关键回合节奏、核心将领站位或容易踩坑的细节。",
        ]
    )


def render_community_card_markdown(payload: dict[str, Any], *, goal: str | None = None) -> str:
    """Render the dual-purpose `account_box_card.md` (community card + AI advisor prompt)."""
    scanned_at = str(payload.get("scanned_at") or "")
    card_block = render_community_post_block(payload)
    ai_block = render_ai_advisor_prompt(payload, goal=goal)
    return "\n".join(
        [
            "# 《世界征服者4》社区求助卡片 & AI 配将提示词",
            "",
            f"> 由 MaaWC4 自动生成（扫描时间：`{scanned_at}`）。可直接复制下方任意一块发贴吧 / NGA / B站 / 群聊，或粘贴给 DeepSeek / ChatGPT / Gemini / Claude 咨询配将与养成路线。",
            "",
            "## 一、贴吧 / NGA / 群聊求配将精简卡片（直接复制）",
            "",
            "```text",
            card_block,
            "```",
            "",
            "## 二、AI 配将顾问提示词（直接粘贴给大模型）",
            "",
            "```text",
            ai_block,
            "```",
            "",
        ]
    )


def build_compact_ai_context(payload: dict[str, Any]) -> dict[str, Any]:
    """Build a token-efficient structured JSON digest tailored for LLM & MaaMCP tool calls."""
    acc = payload.get("account") or {}
    summary = payload.get("summary") or {}
    gen = payload.get("generals") or {}
    unlocked = _sorted_elite_units(payload)

    compact_generals: list[dict[str, Any]] = []
    for item in gen.get("list") or []:
        entry: dict[str, Any] = {
            "id": item.get("id"),
            "name": item.get("name"),
            "tier": item.get("tier"),
            "role": item.get("default_role"),
        }
        actual_stars = item.get("actual_stars")
        if isinstance(actual_stars, dict):
            entry["stars"] = {
                k: int(v.get("current", 0) or 0)
                for k, v in actual_stars.items()
                if isinstance(v, dict) and int(v.get("current", 0) or 0) > 0
            }
        actual_skills = item.get("actual_skills")
        if isinstance(actual_skills, list) and actual_skills:
            entry["skills"] = [
                {
                    "name": sk.get("name_cn") or sk.get("title_en") or sk.get("id"),
                    "lv": sk.get("level"),
                    **({"custom": True} if sk.get("is_customizable") else {}),
                    **({"boost": True} if sk.get("medal_boosted") else {}),
                }
                for sk in actual_skills
            ]
        compact_generals.append(entry)

    compact_elite = [
        {
            "id": u.get("id"),
            "name": u.get("name"),
            "cat": u.get("category"),
            "lv": u.get("level"),
        }
        for u in unlocked
    ]

    return {
        "schema": "maawc4.box.compact.v1",
        "game": "World Conqueror 4",
        "scanned_at": payload.get("scanned_at"),
        "hq_level": acc.get("hq_level", summary.get("hq_level")),
        "resources": acc.get("resources") or {},
        "counts": {
            "generals": f"{summary.get('owned_generals', len(compact_generals))}/{summary.get('total_generals_catalog', 103)}",
            "elite_forces": f"{summary.get('unlocked_elite_forces', len(compact_elite))}/{summary.get('total_elite_forces_catalog', 47)}",
        },
        "generals": compact_generals,
        "elite_forces": compact_elite,
    }


def _wrap_tokens(tokens: list[str], *, max_chars: int = 44) -> list[str]:
    if not tokens:
        return ["无"]
    lines: list[str] = []
    cur = ""
    for tok in tokens:
        sep = " · " if cur else ""
        if cur and len(cur) + len(sep) + len(tok) > max_chars:
            lines.append(cur)
            cur = tok
        else:
            cur = f"{cur}{sep}{tok}"
    if cur:
        lines.append(cur)
    return lines


def render_box_card_svg(payload: dict[str, Any]) -> str:
    """Render a zero-dependency dark tactical vector SVG Box card for sharing."""
    acc = payload.get("account") or {}
    summary = payload.get("summary") or {}
    gen = payload.get("generals") or {}
    by_tier = gen.get("by_tier") or {}
    hq_lv = acc.get("hq_level", summary.get("hq_level"))
    owned_n = int(gen.get("owned_count", len(gen.get("list") or [])))
    total_gen = int(gen.get("total_catalog", 103))
    gold_n = len(by_tier.get("gold") or [])
    unlocked = _sorted_elite_units(payload)
    unlocked_n = int((payload.get("elite_forces") or {}).get("unlocked_count", len(unlocked)))
    total_elite = int((payload.get("elite_forces") or {}).get("total_catalog", 47))
    scanned_at = str(payload.get("scanned_at") or "")[:19].replace("T", " ")

    role_blocks: list[tuple[str, int, list[str]]] = []
    by_role = gen.get("by_role") or {}
    for rk in ("tank", "artillery", "infantry", "navy", "air"):
        names = [str(n) for n in (by_role.get(rk) or [])]
        role_blocks.append((ROLE_CN[rk], len(names), _wrap_tokens(names, max_chars=42)))

    top_elite_tokens = [
        f"{u.get('name', u.get('id'))} Lv.{u['level'] if int(u.get('level') or 0) > 0 else '?'}"
        for u in unlocked[:24]
    ]
    elite_lines = _wrap_tokens(top_elite_tokens, max_chars=44)
    if len(unlocked) > 24:
        elite_lines.append(f"... 共 {len(unlocked)} 支已解锁精英部队")

    # Calculate dynamic height cleanly
    y = 228
    role_y_positions: list[tuple[int, str, int, list[str]]] = []
    for label, cnt, wrapped in role_blocks:
        role_y_positions.append((y, label, cnt, wrapped))
        y += 28 + len(wrapped) * 24 + 14

    elite_section_y = y + 16
    elite_box_h = 46 + len(elite_lines) * 24 + 18
    total_h = elite_section_y + elite_box_h + 56

    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{total_h}" viewBox="0 0 1080 {total_h}">',
        "  <defs>",
        '    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">',
        '      <stop offset="0%" stop-color="#0f172a"/>',
        '      <stop offset="100%" stop-color="#1e293b"/>',
        "    </linearGradient>",
        '    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">',
        '      <stop offset="0%" stop-color="#f59e0b"/>',
        '      <stop offset="100%" stop-color="#ef4444"/>',
        "    </linearGradient>",
        "  </defs>",
        f'  <rect width="1080" height="{total_h}" rx="20" fill="url(#bg)"/>',
        '  <rect x="28" y="24" width="1024" height="6" rx="3" fill="url(#accent)"/>',
        '  <text x="44" y="74" fill="#f8fafc" font-size="30" font-weight="700" font-family="Microsoft YaHei, PingFang SC, sans-serif">《世界征服者4》账号 Box 战力卡片</text>',
        f'  <text x="1036" y="72" text-anchor="end" fill="#94a3b8" font-size="16" font-family="Consolas, monospace">MaaWC4 · {html_escape(scanned_at)}</text>',
    ]

    # KPI cards
    kpis = [
        ("指挥官等级", f"Lv.{hq_lv}" if hq_lv else "未知", "#38bdf8"),
        ("已有将领", f"{owned_n} / {total_gen}", "#f59e0b"),
        ("金将数量", f"{gold_n} 位", "#fbbf24"),
        ("精英部队", f"{unlocked_n} / {total_elite}", "#34d399"),
    ]
    for idx, (k_label, k_val, color) in enumerate(kpis):
        kx = 44 + idx * 252
        svg.append(f'  <rect x="{kx}" y="100" width="236" height="84" rx="12" fill="#1e293b" stroke="#334155" stroke-width="1.5"/>')
        svg.append(f'  <text x="{kx + 18}" y="130" fill="#94a3b8" font-size="15" font-family="Microsoft YaHei, sans-serif">{html_escape(k_label)}</text>')
        svg.append(f'  <text x="{kx + 18}" y="168" fill="{color}" font-size="28" font-weight="700" font-family="Microsoft YaHei, Consolas, sans-serif">{html_escape(k_val)}</text>')

    # Role sections
    svg.append('  <text x="44" y="216" fill="#e2e8f0" font-size="20" font-weight="700" font-family="Microsoft YaHei, sans-serif">已有将领（按兵种分布）</text>')
    for ry, label, cnt, wrapped in role_y_positions:
        box_h = 28 + len(wrapped) * 24 + 8
        svg.append(f'  <rect x="44" y="{ry}" width="992" height="{box_h}" rx="10" fill="#0f172a" fill-opacity="0.65" stroke="#334155" stroke-width="1"/>')
        svg.append(f'  <text x="62" y="{ry + 24}" fill="#f59e0b" font-size="16" font-weight="700" font-family="Microsoft YaHei, sans-serif">{html_escape(label)} ({cnt})</text>')
        for li, ln in enumerate(wrapped):
            svg.append(f'  <text x="62" y="{ry + 48 + li * 24}" fill="#e2e8f0" font-size="15" font-family="Microsoft YaHei, sans-serif">{html_escape(ln)}</text>')

    # Elite section
    svg.append(f'  <rect x="44" y="{elite_section_y}" width="992" height="{elite_box_h}" rx="12" fill="#0f172a" fill-opacity="0.72" stroke="#334155" stroke-width="1"/>')
    svg.append(f'  <text x="62" y="{elite_section_y + 30}" fill="#34d399" font-size="18" font-weight="700" font-family="Microsoft YaHei, sans-serif">已解锁精英部队（按等级从高到低）</text>')
    for li, ln in enumerate(elite_lines):
        svg.append(f'  <text x="62" y="{elite_section_y + 58 + li * 24}" fill="#e2e8f0" font-size="15" font-family="Microsoft YaHei, sans-serif">{html_escape(ln)}</text>')

    svg.append(f'  <text x="540" y="{total_h - 18}" text-anchor="middle" fill="#64748b" font-size="13" font-family="Microsoft YaHei, Consolas, sans-serif">Generated by MaaWC4 · github.com/sjcsjccc/MaaWC4</text>')
    svg.append("</svg>\n")
    return "\n".join(svg)
