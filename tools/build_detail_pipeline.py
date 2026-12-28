"""Generate zero-Python pure-JSON MaaFramework pipeline `scan_general_details.json`.

Produces `assets/resource/base/pipeline/scan_general_details.json` which scans:
- Each open `将领信息` modal portrait against 103 `hq/detail_faces/<id>.png` templates
- 6 branches x 6 fixed star cells (checking 6 -> 1 sequentially, 1 hit per branch!)
- 5 skill slots x (presence, customizable red, medal-boosted green, upgrade arrow,
  Lv 1..5 white/green BGR template, and 49 dual-banner BGR skill templates)

Uses ZERO `max_hit` inside the per-general loop so it supports 1..120+ generals,
unlisted purple generals, 16:9 emulators, 20:9 phones, Windows PC, and Android MaaFwApp
without Python!
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IMG_ROOT = PROJECT_ROOT / "assets" / "resource" / "base" / "image"
ROSTER_PATH = IMG_ROOT / "generals" / "roster.json"
SKILLS_CATALOG_PATH = IMG_ROOT / "hq" / "skills" / "catalog.json"
OUT_PATH = PROJECT_ROOT / "assets" / "resource" / "base" / "pipeline" / "scan_general_details.json"

# Anchor sizes at 1280x720 reference:
#   title_general_info.png: x=575, y=116, w=130, h=36
#   badge_hq_lv.png:        x=558, y=15,  w=75,  h=26
TITLE_X, TITLE_Y, TITLE_W, TITLE_H = 575, 116, 130, 36
HQ_X, HQ_Y, HQ_W, HQ_H = 558, 15, 75, 26

SLOT_X = [575, 690, 805, 920, 1035]
EMBLEM_Y0, EMBLEM_Y1, EMBLEM_HW = 462, 502, 20  # true 40x40 full emblem bounds
SKILL_THRESHOLD = 0.92

LEFT_STAR_X = [601, 637, 674, 710, 747, 783]
RIGHT_STAR_X = [896, 932, 969, 1006, 1042, 1078]
ROW_STAR_Y = [203, 284, 364]

BRANCHES: list[tuple[str, list[int], int]] = [
    ("infantry", LEFT_STAR_X, ROW_STAR_Y[0]),
    ("armor", LEFT_STAR_X, ROW_STAR_Y[1]),
    ("air", LEFT_STAR_X, ROW_STAR_Y[2]),
    ("artillery", RIGHT_STAR_X, ROW_STAR_Y[0]),
    ("navy", RIGHT_STAR_X, ROW_STAR_Y[1]),
    ("marching", RIGHT_STAR_X, ROW_STAR_Y[2]),
]

# MaaFramework ColorMatch HSV ranges: H in [0..179], S/V in [0..255]
# (Verified on real BlueStacks captures: empty=0 px, copper/silver/gold=178..290 px.)
STAR_LIT_RANGES = [
    ([0, 0, 155], [40, 255, 255]),     # copper / gold / bright white
    ([165, 0, 155], [179, 255, 255]),  # copper wrap-around red
    ([0, 0, 155], [179, 65, 255]),     # silver / white star
]
STAR_MIN_COUNT = 90


def rel_title(x: int, y: int, w: int, h: int) -> list[int]:
    return [x - TITLE_X, y - TITLE_Y, w - TITLE_W, h - TITLE_H]


def rel_hq(x: int, y: int, w: int, h: int) -> list[int]:
    return [x - HQ_X, y - HQ_Y, w - HQ_W, h - HQ_H]


def build_pipeline() -> dict[str, Any]:
    roster = json.loads(ROSTER_PATH.read_text(encoding="utf-8"))
    skills_catalog = json.loads(SKILLS_CATALOG_PATH.read_text(encoding="utf-8"))

    nodes: dict[str, Any] = {}

    # 1. Entry: anchor on HQ badge -> position on leftmost owned general -> open first modal
    nodes["WC4_GD_Entry"] = {
        "doc": "纯 JSON 实机扫描 HQ 已有将领详情页（实际星级 + 49 技能与等级，免 Python，兼容 PC/Android 与 16:9/20:9）",
        "recognition": "DirectHit",
        "action": "DoNothing",
        "pre_delay": 0,
        "post_delay": 0,
        "focus": {
            "Node.Action.Succeeded": "开始扫描已有将领的实际星级与技能..."
        },
        "next": [
            "WC4_GD_SkipIfRecruitOpen",
            "WC4_GD_Start",
            "WC4_GD_HqAnchor",
        ],
        "timeout": 3000,
        "on_error": [
            "WC4_GD_Done",
        ],
    }

    nodes["WC4_GD_SkipIfRecruitOpen"] = {
        "doc": "若用户设置保留招募窗口打开，则不打扰直接跳过详情扫描",
        "recognition": "TemplateMatch",
        "template": ["hq/title_recruit.png"],
        "roi": [0, 15, 0, 80],
        "threshold": 0.8,
        "action": "DoNothing",
        "next": [],
    }

    nodes["WC4_GD_HqAnchor"] = {
        "doc": "锚定 HQ 顶部居中【HQ Lv】徽章（兼容 16:9 与 20:9）",
        "recognition": "TemplateMatch",
        "template": ["hq/badge_hq_lv.png"],
        "roi": [0, 0, 0, 60],
        "threshold": 0.82,
        "action": "DoNothing",
        "next": [
            "[JumpBack]WC4_GD_PosLeftSwipe",
            "[JumpBack]WC4_GD_PosRightSwipe",
            "[JumpBack]WC4_GD_PosFineLeft",
            "WC4_GD_OpenFirst",
        ],
    }

    # Left-scroll while BOTH center and left neighbor have real portraits (max 20 swipes for >40 generals)
    nodes["WC4_GD_PosLeftSwipe"] = {
        "doc": "若当前左侧仍有真实将领立绘，向右拖动将列表滑回最左端",
        "recognition": "And",
        "all_of": [
            {
                "recognition": "ColorMatch",
                "method": 40,
                "lower": [0, 35, 90],
                "upper": [179, 255, 255],
                "count": 400,
                "roi": "WC4_GD_HqAnchor",
                "roi_offset": rel_hq(580, 320, 120, 190),
            },
            {
                "recognition": "ColorMatch",
                "method": 40,
                "lower": [0, 35, 90],
                "upper": [179, 255, 255],
                "count": 400,
                "roi": "WC4_GD_HqAnchor",
                "roi_offset": rel_hq(385, 320, 120, 190),
            },
        ],
        "action": "Swipe",
        "begin": "WC4_GD_HqAnchor",
        "begin_offset": rel_hq(280, 420, 40, 40),
        "end": "WC4_GD_HqAnchor",
        "end_offset": rel_hq(960, 420, 40, 40),
        "duration": 300,
        "max_hit": 20,
        "post_delay": 650,
    }

    # If center is empty/locked silhouette, swipe left until a real portrait appears
    nodes["WC4_GD_PosRightSwipe"] = {
        "doc": "若左侧过滑进入锁定剪影区（中心无真实立绘），向左拖动找回将领",
        "recognition": "ColorMatch",
        "method": 40,
        "lower": [0, 35, 90],
        "upper": [179, 255, 255],
        "count": 400,
        "inverse": True,
        "roi": "WC4_GD_HqAnchor",
        "roi_offset": rel_hq(580, 320, 120, 190),
        "action": "Swipe",
        "begin": "WC4_GD_HqAnchor",
        "begin_offset": rel_hq(960, 420, 40, 40),
        "end": "WC4_GD_HqAnchor",
        "end_offset": rel_hq(280, 420, 40, 40),
        "duration": 320,
        "max_hit": 20,
        "post_delay": 650,
    }

    # Fine-step left 1 slot while left edge still shows a portrait
    nodes["WC4_GD_PosFineLeft"] = {
        "doc": "微调向左点击 1 格确保停在第 1 位已拥有将领",
        "recognition": "ColorMatch",
        "method": 40,
        "lower": [0, 35, 90],
        "upper": [179, 255, 255],
        "count": 400,
        "roi": "WC4_GD_HqAnchor",
        "roi_offset": rel_hq(385, 320, 120, 190),
        "action": "Click",
        "max_hit": 10,
        "post_delay": 700,
    }

    nodes["WC4_GD_OpenFirst"] = {
        "doc": "偏左点击打开第 1 位已拥有将领详情页（兼容最左端立绘停偏左 x≈600）",
        "recognition": "DirectHit",
        "action": "Click",
        "target": "WC4_GD_HqAnchor",
        "target_offset": rel_hq(575, 400, 40, 40),
        "post_delay": 750,
        "timeout": 2500,
        "next": [
            "WC4_GD_Start",
        ],
        "on_error": [
            "WC4_GD_OpenFirstFallback",
        ],
    }

    nodes["WC4_GD_OpenFirstFallback"] = {
        "doc": "若首次点击仅触发居中，再点一次中心打开详情页",
        "recognition": "DirectHit",
        "action": "Click",
        "target": "WC4_GD_HqAnchor",
        "target_offset": rel_hq(620, 400, 40, 40),
        "post_delay": 750,
        "timeout": 2500,
        "next": [
            "WC4_GD_Start",
        ],
        "on_error": [
            "WC4_GD_Done",
        ],
    }

    # 2. Per-general modal scan loop (delimiter = WC4_GD_Start!)
    nodes["WC4_GD_Start"] = {
        "doc": "单名将领详情扫描开始标记（供日志导出脚本切分记录）",
        "recognition": "TemplateMatch",
        "template": ["hq/title_general_info.png"],
        "roi": [0, 95, 0, 80],
        "threshold": 0.8,
        "action": "DoNothing",
        "pre_delay": 0,
        "post_delay": 0,
        "next": [
            "WC4_GD_Anchor",
        ],
    }

    nodes["WC4_GD_Anchor"] = {
        "doc": "锚定【将领信息】顶部居中标题",
        "recognition": "TemplateMatch",
        "template": ["hq/title_general_info.png"],
        "roi": [0, 95, 0, 80],
        "threshold": 0.8,
        "action": "DoNothing",
        "pre_delay": 0,
        "post_delay": 0,
        "next": [f"WC4_GD_FaceT1_{g['id']}" for g in roster] + ["WC4_GD_FaceT2Step"],
    }

    # Quantized argmax face matching across 3 descending confidence tiers (0.94 -> 0.88 -> 0.80)
    # Prevents first-match-wins collisions like `yamaguchi`(0.796) beating `darlan`(0.975)!
    first_star_targets = ["WC4_GD_Star_infantry_6", "WC4_GD_Star_infantry_6_Miss"]
    face_roi_offset = rel_title(200, 185, 285, 300)
    face_tiers = [(1, 0.94), (2, 0.88), (3, 0.80)]
    for t_idx, thr in face_tiers:
        if t_idx > 1:
            step_next = [f"WC4_GD_FaceT{t_idx}_{g['id']}" for g in roster] + (
                [f"WC4_GD_FaceT{t_idx + 1}Step"] if t_idx < len(face_tiers) else first_star_targets
            )
            nodes[f"WC4_GD_FaceT{t_idx}Step"] = {
                "recognition": "DirectHit",
                "action": "DoNothing",
                "pre_delay": 0,
                "post_delay": 0,
                "next": step_next,
            }
        for g in roster:
            gid = g["id"]
            nodes[f"WC4_GD_FaceT{t_idx}_{gid}"] = {
                "doc": f"识别详情页将领头像(T{t_idx}≥{thr:.2f})：{g['name']} ({gid})",
                "recognition": "TemplateMatch",
                "template": [f"hq/detail_faces/{gid}.png"],
                "roi": "WC4_GD_Anchor",
                "roi_offset": face_roi_offset,
                "threshold": thr,
                "action": "DoNothing",
                "pre_delay": 0,
                "post_delay": 0,
                "next": first_star_targets,
            }

    # 6 branches x 6 star cells (sequential 6 -> 1: first lit cell == exact star count!)
    for b_idx, (branch, xs, y) in enumerate(BRANCHES):
        next_branch_targets = (
            [f"WC4_GD_Star_{BRANCHES[b_idx + 1][0]}_6"]
            if b_idx + 1 < len(BRANCHES)
            else ["WC4_GD_S1_Present", "WC4_GD_Close"]
        )
        for star_num in range(6, 0, -1):
            cx = xs[star_num - 1]
            next_targets = (
                [f"WC4_GD_Star_{branch}_{star_num - 1}"] + next_branch_targets
                if star_num > 1
                else next_branch_targets
            )
            # Check copper/gold/silver lit pixels inside tight 20x20 box
            # Use OR across the 3 HSV sub-ranges via MaaFramework `Or`!
            nodes[f"WC4_GD_Star_{branch}_{star_num}"] = {
                "doc": f"检测 {branch} 第 {star_num} 颗星是否点亮",
                "recognition": "Or",
                "any_of": [
                    {
                        "recognition": "ColorMatch",
                        "method": 40,
                        "lower": lo,
                        "upper": hi,
                        "count": STAR_MIN_COUNT,
                        "roi": "WC4_GD_Anchor",
                        "roi_offset": rel_title(cx - 10, y - 10, 20, 20),
                    }
                    for lo, hi in STAR_LIT_RANGES
                ],
                "action": "DoNothing",
                "pre_delay": 0,
                "post_delay": 0,
                "next": list(next_branch_targets),
            }
            # Fallback to next lower star if this star is NOT lit
            if star_num > 1:
                nodes[f"WC4_GD_Star_{branch}_{star_num}_Miss"] = {
                    "doc": f"{branch} 第 {star_num} 颗星未点亮，继续查第 {star_num - 1} 颗",
                    "recognition": "DirectHit",
                    "action": "DoNothing",
                    "pre_delay": 0,
                    "post_delay": 0,
                    "next": [f"WC4_GD_Star_{branch}_{star_num - 1}"],
                }
                # Point previous node's fall-through cleanly via sequential next list
                if star_num < 6:
                    prev = nodes[f"WC4_GD_Star_{branch}_{star_num + 1}_Miss"]
                    prev["next"] = [f"WC4_GD_Star_{branch}_{star_num}", f"WC4_GD_Star_{branch}_{star_num}_Miss"]
            else:
                # star_num == 1 miss -> 0 stars, proceed to next branch
                nodes[f"WC4_GD_Star_{branch}_1_Miss"] = {
                    "doc": f"{branch} 为 0 星",
                    "recognition": "DirectHit",
                    "action": "DoNothing",
                    "pre_delay": 0,
                    "post_delay": 0,
                    "next": list(next_branch_targets),
                }
                prev = nodes[f"WC4_GD_Star_{branch}_2_Miss"]
                prev["next"] = [f"WC4_GD_Star_{branch}_1", f"WC4_GD_Star_{branch}_1_Miss"]
        # First node of branch falls through to _6_Miss if 6th star unlit
        if b_idx > 0:
            prev_b = BRANCHES[b_idx - 1][0]
            for s in range(6, 0, -1):
                nodes[f"WC4_GD_Star_{prev_b}_{s}"]["next"] = [f"WC4_GD_Star_{branch}_6", f"WC4_GD_Star_{branch}_6_Miss"]
            nodes[f"WC4_GD_Star_{prev_b}_1_Miss"]["next"] = [f"WC4_GD_Star_{branch}_6", f"WC4_GD_Star_{branch}_6_Miss"]
    # WC4_GD_Anchor & FaceT* nodes already point directly to star_6 / star_6_Miss above.

    # Split skill catalog into red-only (customizable) & blue-only (fixed or blue sibling)
    red_skills = [sk for sk in skills_catalog if sk.get("red_template")]
    blue_skills = [sk for sk in skills_catalog if sk.get("blue_template")]

    # 3. 5 skill slots sequential scan
    for s_idx, cx in enumerate(SLOT_X, 1):
        next_slot = f"WC4_GD_S{s_idx + 1}_Present" if s_idx < 5 else "WC4_GD_Close"
        next_slot_miss = [next_slot, "WC4_GD_Close"] if s_idx < 5 else ["WC4_GD_Close"]
        skill_roi_offset = rel_title(
            cx - EMBLEM_HW - 6,
            EMBLEM_Y0 - 6,
            (EMBLEM_HW + 6) * 2,
            (EMBLEM_Y1 - EMBLEM_Y0) + 12,
        )

        # Presence: blue OR red banner inside slot
        nodes[f"WC4_GD_S{s_idx}_Present"] = {
            "doc": f"检测技能槽 {s_idx} 是否存在技能徽章（蓝底或红底）",
            "recognition": "Or",
            "any_of": [
                {
                    "recognition": "ColorMatch",
                    "method": 40,
                    "lower": [95, 120, 110],
                    "upper": [122, 255, 255],
                    "count": 250,
                    "roi": "WC4_GD_Anchor",
                    "roi_offset": rel_title(cx - 48, 425, 96, 60),
                },
                {
                    "recognition": "ColorMatch",
                    "method": 40,
                    "lower": [0, 120, 90],
                    "upper": [12, 255, 255],
                    "count": 250,
                    "roi": "WC4_GD_Anchor",
                    "roi_offset": rel_title(cx - 48, 425, 96, 60),
                },
                {
                    "recognition": "ColorMatch",
                    "method": 40,
                    "lower": [168, 120, 90],
                    "upper": [179, 255, 255],
                    "count": 250,
                    "roi": "WC4_GD_Anchor",
                    "roi_offset": rel_title(cx - 48, 425, 96, 60),
                },
            ],
            "action": "DoNothing",
            "pre_delay": 0,
            "post_delay": 0,
            "next": [f"WC4_GD_S{s_idx}_Custom", f"WC4_GD_S{s_idx}_SkBlueStep"],
        }

        nodes[f"WC4_GD_S{s_idx}_Custom"] = {
            "doc": f"技能槽 {s_idx} 为红底可更换技能（仅检索红底模板库）",
            "recognition": "Or",
            "any_of": [
                {
                    "recognition": "ColorMatch",
                    "method": 40,
                    "lower": [0, 120, 90],
                    "upper": [12, 255, 255],
                    "count": 250,
                    "roi": "WC4_GD_Anchor",
                    "roi_offset": rel_title(cx - 48, 425, 96, 60),
                },
                {
                    "recognition": "ColorMatch",
                    "method": 40,
                    "lower": [168, 120, 90],
                    "upper": [179, 255, 255],
                    "count": 250,
                    "roi": "WC4_GD_Anchor",
                    "roi_offset": rel_title(cx - 48, 425, 96, 60),
                },
            ],
            "action": "DoNothing",
            "pre_delay": 0,
            "post_delay": 0,
            "next": [f"WC4_GD_S{s_idx}_SkR_{sk['id']}" for sk in red_skills] + [f"WC4_GD_S{s_idx}_BoostStep"],
        }

        for sk in red_skills:
            sid = sk["id"]
            nodes[f"WC4_GD_S{s_idx}_SkR_{sid}"] = {
                "doc": f"技能槽 {s_idx}（红底）：{sk['name_cn']} ({sid})",
                "recognition": "TemplateMatch",
                "template": [sk["red_template"]],
                "roi": "WC4_GD_Anchor",
                "roi_offset": skill_roi_offset,
                "threshold": SKILL_THRESHOLD,
                "action": "DoNothing",
                "pre_delay": 0,
                "post_delay": 0,
                "next": [f"WC4_GD_S{s_idx}_BoostStep"],
            }

        nodes[f"WC4_GD_S{s_idx}_SkBlueStep"] = {
            "doc": f"技能槽 {s_idx} 为蓝底固定技能（仅检索蓝底模板库）",
            "recognition": "DirectHit",
            "action": "DoNothing",
            "pre_delay": 0,
            "post_delay": 0,
            "next": [f"WC4_GD_S{s_idx}_SkB_{sk['id']}" for sk in blue_skills] + [f"WC4_GD_S{s_idx}_BoostStep"],
        }

        for sk in blue_skills:
            sid = sk["id"]
            nodes[f"WC4_GD_S{s_idx}_SkB_{sid}"] = {
                "doc": f"技能槽 {s_idx}（蓝底）：{sk['name_cn']} ({sid})",
                "recognition": "TemplateMatch",
                "template": [sk["blue_template"]],
                "roi": "WC4_GD_Anchor",
                "roi_offset": skill_roi_offset,
                "threshold": SKILL_THRESHOLD,
                "action": "DoNothing",
                "pre_delay": 0,
                "post_delay": 0,
                "next": [f"WC4_GD_S{s_idx}_BoostStep"],
            }

        nodes[f"WC4_GD_S{s_idx}_BoostStep"] = {
            "recognition": "DirectHit",
            "action": "DoNothing",
            "pre_delay": 0,
            "post_delay": 0,
            "next": [f"WC4_GD_S{s_idx}_Boost", f"WC4_GD_S{s_idx}_UpgStep"],
        }

        nodes[f"WC4_GD_S{s_idx}_Boost"] = {
            "doc": f"技能槽 {s_idx} 受勋章加成（绿字 Lv）",
            "recognition": "ColorMatch",
            "method": 40,
            "lower": [40, 130, 150],
            "upper": [80, 255, 255],
            "count": 80,
            "roi": "WC4_GD_Anchor",
            "roi_offset": rel_title(cx - 25, 535, 50, 30),
            "action": "DoNothing",
            "pre_delay": 0,
            "post_delay": 0,
            "next": [f"WC4_GD_S{s_idx}_UpgStep"],
        }

        nodes[f"WC4_GD_S{s_idx}_UpgStep"] = {
            "recognition": "DirectHit",
            "action": "DoNothing",
            "pre_delay": 0,
            "post_delay": 0,
            "next": [f"WC4_GD_S{s_idx}_Upg", f"WC4_GD_S{s_idx}_LvStep"],
        }

        nodes[f"WC4_GD_S{s_idx}_Upg"] = {
            "doc": f"技能槽 {s_idx} 可升级（右侧绿色箭头）",
            "recognition": "ColorMatch",
            "method": 40,
            "lower": [40, 150, 150],
            "upper": [80, 255, 255],
            "count": 60,
            "roi": "WC4_GD_Anchor",
            "roi_offset": rel_title(cx + 30, 535, 28, 25),
            "action": "DoNothing",
            "pre_delay": 0,
            "post_delay": 0,
            "next": [f"WC4_GD_S{s_idx}_LvStep"],
        }

        nodes[f"WC4_GD_S{s_idx}_LvStep"] = {
            "recognition": "DirectHit",
            "action": "DoNothing",
            "pre_delay": 0,
            "post_delay": 0,
            "next": [f"WC4_GD_S{s_idx}_Lv_{lv}" for lv in (5, 4, 3, 2, 1)] + next_slot_miss,
        }

        for lv in (5, 4, 3, 2, 1):
            nodes[f"WC4_GD_S{s_idx}_Lv_{lv}"] = {
                "doc": f"技能槽 {s_idx} 等级为 Lv.{lv}（兼容白字与绿字）",
                "recognition": "TemplateMatch",
                "template": [
                    f"hq/skill_lv_bgr/lv_{lv}_w.png",
                    f"hq/skill_lv_bgr/lv_{lv}_g.png",
                ],
                "roi": "WC4_GD_Anchor",
                "roi_offset": rel_title(cx + 1, 539, 26, 26),
                "threshold": 0.80,
                "action": "DoNothing",
                "pre_delay": 0,
                "post_delay": 0,
                "next": next_slot_miss,
            }

    # 4. Close modal using dynamic WC4_GD_Anchor, check right portrait BEFORE clicking!
    nodes["WC4_GD_Close"] = {
        "doc": "点击【将领信息】左上角红叉关闭弹窗（基于动态锚点，兼容非对称挖孔屏）",
        "recognition": "DirectHit",
        "action": "Click",
        "target": "WC4_GD_Anchor",
        "target_offset": rel_title(190, 118, 26, 26),
        "post_delay": 450,
        "timeout": 3000,
        "next": [
            "WC4_GD_AfterCloseHq",
        ],
        "on_error": [
            "WC4_GD_Done",
        ],
    }

    nodes["WC4_GD_AfterCloseHq"] = {
        "doc": "回到 HQ 列表后重新锚定顶部徽章，判断右侧是否还有真实将领立绘",
        "recognition": "TemplateMatch",
        "template": ["hq/badge_hq_lv.png"],
        "roi": [0, 0, 0, 60],
        "threshold": 0.82,
        "action": "DoNothing",
        "pre_delay": 0,
        "post_delay": 0,
        "timeout": 1500,
        "next": [
            "WC4_GD_StepRight",
        ],
        "on_error": [
            "WC4_GD_Done",
        ],
    }

    nodes["WC4_GD_StepRight"] = {
        "doc": "仅当右侧存在真实立绘时右移（绝不误点空槽 + 进招募页）",
        "recognition": "ColorMatch",
        "method": 40,
        "lower": [0, 35, 90],
        "upper": [179, 255, 255],
        "count": 400,
        "roi": "WC4_GD_AfterCloseHq",
        "roi_offset": rel_hq(775, 320, 120, 190),
        "action": "Click",
        "post_delay": 600,
        "next": [
            "WC4_GD_OpenNext",
        ],
    }

    nodes["WC4_GD_OpenNext"] = {
        "doc": "打开刚刚居中的下一位将领详情弹窗并循环",
        "recognition": "DirectHit",
        "action": "Click",
        "target": "WC4_GD_AfterCloseHq",
        "target_offset": rel_hq(620, 400, 40, 40),
        "post_delay": 650,
        "timeout": 2500,
        "next": [
            "WC4_GD_Start",
        ],
        "on_error": [
            "WC4_GD_Done",
        ],
    }

    nodes["WC4_GD_Done"] = {
        "doc": "全部已有将领详情页扫描完成",
        "recognition": "DirectHit",
        "action": "DoNothing",
        "focus": {
            "Node.Action.Succeeded": "已完成全部已有将领的实际星级与技能扫描！"
        },
        "next": [
            "WC4_GD_ExportJson",
        ],
    }

    nodes["WC4_GD_ExportJson"] = {
        "doc": "优先通过 Android 内置原生导出组件（libwc4export.so）直接合并写出 MaaWC4_owned_generals.json；PC 端自动回退至 PowerShell 导出脚本",
        "recognition": "DirectHit",
        "action": "Custom",
        "custom_action": "WC4_ExportGeneralDetails",
        "focus": {
            "Node.Action.Succeeded": "已合并将领实际星级与技能至 /sdcard/Download/MaaWC4_owned_generals.json"
        },
        "next": [],
        "on_error": [
            "WC4_GD_ExportAndroidJson",
        ],
    }

    nodes["WC4_GD_ExportAndroidJson"] = {
        "doc": "手机端纯 Toybox sh 解析 maafw.log 中的 WC4_GD_* 记录并导出原始节点记录 /sdcard/Download/MaaWC4_owned_general_details.txt（未合并进 JSON）",
        "action": "Command",
        "exec": "/system/bin/sh",
        "args": [
            "-c",
            "LOG=\"\"; for p in /sdcard/Android/data/com.aliothmoon.maafw.wc4/files/log/maafw.log /sdcard/Android/data/*/files/log/maafw.log; do [ -f \"$p\" ] && LOG=\"$p\" && break; done; [ -z \"$LOG\" ] && { echo 'maafw.log not found' >&2; exit 1; }; OUT=\"/sdcard/Download/MaaWC4_owned_general_details.txt\"; mkdir -p /sdcard/Download; START=$(grep -n 'PipelineTask node done.*\"name\":\"WC4_GD_Entry\"' \"$LOG\" | grep -v 'CommandAction' | tail -n 1 | cut -d: -f1); [ -z \"$START\" ] && START=1; tail -n +\"$START\" \"$LOG\" | grep 'PipelineTask node done' | grep -oE '\"name\":\"WC4_GD_(Start|Face(T[1-3])?_[a-z0-9_]+|Star_[a-z]+_[1-6]|S[1-5]_(Present|Custom|Boost|Upg|Lv_[1-5]|Sk[RB]_[a-z0-9_]+))\"' | sed 's/\"name\":\"//;s/\"$//' > \"$OUT\"",
        ],
        "focus": {
            "Node.Action.Succeeded": "已导出将领详情扫描记录：/sdcard/Download/MaaWC4_owned_general_details.txt"
        },
        "next": [],
        "on_error": [
            "WC4_GD_ExportWinJson",
        ],
    }

    nodes["WC4_GD_ExportWinJson"] = {
        "doc": "Windows 独立绿色版（免 Python）通过 PowerShell 解析日志合并实际星级与技能至 owned_generals.json；手机端（无 Boost.Process）自动跳过并继续后续步骤",
        "action": "Command",
        "exec": "powershell.exe",
        "args": [
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            "{RESOURCE_DIR}/../base/scripts/export_general_details.ps1",
            "{RESOURCE_DIR}",
        ],
        "focus": {
            "Node.Action.Succeeded": "已将实际星级与技能合并写入 owned_generals.json"
        },
        "next": [],
        "on_error": [
            "WC4_GD_ExportSkipped",
        ],
    }

    nodes["WC4_GD_ExportSkipped"] = {
        "doc": "当前运行环境不支持 Command 导出（如 Android MaaFwApp 未编译 Boost.Process）时的安全兜底节点，避免中断账号 Box 后续扫描",
        "recognition": "DirectHit",
        "action": "DoNothing",
        "focus": {
            "Node.Action.Succeeded": "当前环境不支持命令行文件导出（完整扫描数据已写入 maafw.log，可通过导出日志查看），继续后续步骤..."
        },
        "next": [],
    }

    return nodes


def main() -> int:
    pipeline = build_pipeline()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(pipeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(pipeline)} pure-JSON nodes -> {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
