"""Generate pure-BGR 40x40 full-emblem dual-banner templates for MaaWC4.

Why 40x40 (`y=462..502, cx-20..cx+20`) instead of the legacy 38x38 (`y=446..484`):
- On 1280x720 HQ `将领信息` modals, the gold skill emblem spans `y=463..502` (center `482.5`).
- The legacy `446..484` crop cut off the bottom 18px of every icon (the tank/plane/ship/cannon/
  trench/grass that distinguishes `*leader` and `cover`/`shelter`/`entrenchment` skills).
- Moving to `462..502` (`40x40`) drops the worst pairwise false similarity from `0.945` -> `0.885`
  (blue) and `0.934` -> `0.866` (red), giving huge margin for pure-JSON first-match-wins pipelines!

Outputs (under `assets/resource/base/image/hq/`):
- `skills/<id>.png`: 40x40 canonical template (red picker crop for customizable skills,
  real blue capture for fixed-only skills; includes 49 skills including `armored_tactic_expert`).
- `skills_blue/<id>.png`: 40x40 blue-banner sibling for every customizable skill
  (real blue HQ capture where available, clean recolor from red template otherwise).
- `skills/catalog.json`: updated with `red_template`, `blue_template`, and `templates`.
- `skill_lv_bgr/lv_{1..5}_w.png` & `lv_{1..5}_g.png`: tiny BGR templates for white & green `Lv` digits.
- `detail_faces/<id>.png`: 1.20x-scaled face templates for matching inside `将领信息` modal
  (all 103 generals; preserves existing manual overrides such as `terauchi.png`).
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IMG_ROOT = PROJECT_ROOT / "assets" / "resource" / "base" / "image"
HQ_DIR = IMG_ROOT / "hq"
SK_RED_DIR = HQ_DIR / "skills"
SK_BLUE_DIR = HQ_DIR / "skills_blue"
LV_BGR_DIR = HQ_DIR / "skill_lv_bgr"
FACES_DIR = HQ_DIR / "detail_faces"
ROSTER_PATH = IMG_ROOT / "generals" / "roster.json"

CAP = PROJECT_ROOT / "debug" / "captures"
HARV = CAP / "skills_harvest"
M6 = CAP / "missing_6"

SLOT_X = [575, 690, 805, 920, 1035]
EMBLEM_Y0, EMBLEM_Y1, EMBLEM_HW = 462, 502, 20  # true 40x40 full emblem bounds

# Real blue-banner captures on HQ `将领信息` modal (override synthetic recolor for maximum fidelity)
REAL_BLUE_SOURCES: dict[str, tuple[Path, int]] = {
    "panzer_leader": (CAP / "gen_detail_1.png", 0),
    "plain_fighting": (CAP / "gen_detail_1.png", 1),
    "entrenchment": (CAP / "gen_detail_1.png", 2),
    "inspection": (CAP / "gen_detail_chennault.png", 0),
    "airforce_leader": (CAP / "gen_detail_chennault.png", 1),
    "economic_expert": (CAP / "gen_detail_chennault.png", 2),
    "armored_assault": (CAP / "gen_detail_guderian.png", 0),
    "blitzkrieg": (CAP / "gen_detail_guderian.png", 2),
    "naval_assault": (HARV / "g_00_center.png", 0),
    "early_warning": (HARV / "g_00_center.png", 1),
    "leadership": (HARV / "g_R01.png", 0),
    "fleet_leader": (HARV / "g_R01.png", 1),
    "depot_ship": (HARV / "g_R01.png", 2),
    "rumor": (HARV / "g_R02.png", 1),
    "carpet_bombing": (HARV / "g_R02.png", 2),
    "explosives": (HARV / "g_R04.png", 1),
    "veteran_general": (HARV / "g_L01.png", 0),
    "crossfire": (HARV / "g_L01.png", 2),
    "sailor": (M6 / "d_00_helfrich.png", 0),
    "cover": (M6 / "d_00_helfrich.png", 2),
    "machinist": (M6 / "d_01_govorov.png", 0),
    "shelter": (M6 / "d_01_govorov.png", 1),
    "accuracy": (M6 / "d_01_govorov.png", 2),
    "armored_tactic_expert": (M6 / "d_02_katukov.png", 0),
    "organisation": (M6 / "d_02_katukov.png", 1),
    "strategic_attack": (M6 / "d_03_meretskov.png", 0),
    "infantry_leader": (M6 / "d_03_meretskov.png", 1),
    "guerrilla": (M6 / "d_03_meretskov.png", 2),
    "street_fighting": (M6 / "d_04_pavlov.png", 1),
    "desert_fighting": (M6 / "d_05_arnim.png", 2),
    "steel_maneuver": (M6 / "d_07_manstein.png", 0),
    "sickle_cut": (M6 / "d_07_manstein.png", 1),
    "artillery_leader": (M6 / "d_08_konev.png", 0),
    "raider": (M6 / "d_08_konev.png", 1),
    "bayonet_charge": (M6 / "d_wainwright.png", 1),
    "jungle_fighting": (M6 / "d_wainwright.png", 2),
}

# Skills missing from the original 48-skill catalog
EXTRA_CATALOG_ITEMS = [
    {
        "id": "armored_tactic_expert",
        "title_en": "Armored Tactic Expert",
        "name_cn": "装甲战术专家",
        "template": "hq/skills/armored_tactic_expert.png",
    },
]


def imread(p: Path) -> np.ndarray | None:
    if not p.exists():
        return None
    buf = np.fromfile(str(p), dtype=np.uint8)
    if buf.size == 0:
        return None
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def imwrite(p: Path, img: np.ndarray) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise RuntimeError(f"Failed to encode {p}")
    p.write_bytes(buf.tobytes())


def recolor_red_to_blue(bgr: np.ndarray, blue_ref_bgr: tuple[float, float, float]) -> np.ndarray:
    """Replace deep-red badge background and gold edge stripes with exact in-game blue & silver."""
    out = bgr.copy().astype(np.float32)
    b, g, r = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    red_diff = r - np.maximum(g, b)
    ratio = g / np.maximum(r, 1.0)
    bg_weight = np.clip((red_diff - 10.0) / 18.0, 0.0, 1.0) * np.clip((0.68 - ratio) / 0.25, 0.0, 1.0)
    lum = np.clip(r / 80.0, 0.72, 1.15)
    for ch, target_val in enumerate(blue_ref_bgr):
        out[:, :, ch] = out[:, :, ch] * (1.0 - bg_weight) + (target_val * lum) * bg_weight
    # Remap vertical banner edge stripes (x=0..3, 36..39) from gold-cream to pale silver-blue
    stripe_mask = np.zeros(bgr.shape[:2], dtype=np.float32)
    stripe_mask[:, :4] = 1.0
    stripe_mask[:, -4:] = 1.0
    sw = stripe_mask * np.clip((r - b - 30.0) / 50.0, 0.0, 1.0)
    tlum = np.clip(g / 180.0, 0.35, 1.15)
    out[:, :, 0] = out[:, :, 0] * (1.0 - sw) + (235.0 * tlum) * sw
    out[:, :, 1] = out[:, :, 1] * (1.0 - sw) + (215.0 * tlum) * sw
    out[:, :, 2] = out[:, :, 2] * (1.0 - sw) + (200.0 * tlum) * sw
    return np.clip(out, 0, 255).astype(np.uint8)


def recolor_blue_to_red(bgr: np.ndarray, red_ref_bgr: tuple[float, float, float]) -> np.ndarray:
    """Replace deep-blue badge background pixels inside a 40x40 icon with exact in-game red."""
    out = bgr.copy().astype(np.float32)
    b, g, r = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    blueness = np.clip((b - np.maximum(g, r) - 18.0) / 85.0, 0.0, 1.0)
    bg_weight = blueness * np.clip((165.0 - r) / 80.0, 0.0, 1.0)
    lum = np.clip(b / 184.0, 0.45, 1.15)
    for ch, target_val in enumerate(red_ref_bgr):
        out[:, :, ch] = out[:, :, ch] * (1.0 - bg_weight) + (target_val * lum) * bg_weight
    return np.clip(out, 0, 255).astype(np.uint8)


def _locate_in_picker(old_tpl: np.ndarray, tabs: list[np.ndarray]) -> tuple[np.ndarray, int, int] | None:
    """Locate legacy 38x38 template inside skill-picker tabs to extract its true 40x40 crop."""
    best_score = -1.0
    best_hit: tuple[np.ndarray, int, int] | None = None
    for tb in tabs:
        sub = tb[150:620, 170:1120]
        res = cv2.matchTemplate(sub, old_tpl, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(res)
        if mx > best_score:
            best_score = mx
            best_hit = (tb, loc[0] + 170, loc[1] + 150)
    if best_hit is None or best_score <= 0.90:
        return None
    return best_hit


def _dominant_banner(img: np.ndarray) -> str:
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    red_px = int((((hsv[:, :, 0] < 14) | (hsv[:, :, 0] > 166)) & (hsv[:, :, 1] > 110)).sum())
    blue_px = int(((hsv[:, :, 0] >= 95) & (hsv[:, :, 0] <= 122) & (hsv[:, :, 1] > 110)).sum())
    return "red" if red_px > blue_px else "blue"


def main() -> int:
    SK_BLUE_DIR.mkdir(parents=True, exist_ok=True)
    LV_BGR_DIR.mkdir(parents=True, exist_ok=True)
    FACES_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Measure exact in-game blue badge background BGR from real capture (sch s0 panzer_leader)
    sch = imread(CAP / "gen_detail_1.png")
    che = imread(CAP / "gen_detail_chennault.png")
    yam = imread(HARV / "g_00_center.png")
    man = imread(M6 / "d_07_manstein.png")
    assert sch is not None and che is not None and yam is not None and man is not None

    s0 = sch[EMBLEM_Y0:EMBLEM_Y1, SLOT_X[0] - EMBLEM_HW : SLOT_X[0] + EMBLEM_HW]
    hsv0 = cv2.cvtColor(s0, cv2.COLOR_BGR2HSV)
    bmask = (hsv0[:, :, 0] >= 95) & (hsv0[:, :, 0] <= 120) & (hsv0[:, :, 1] > 120)
    blue_med = tuple(float(np.median(s0[:, :, c][bmask])) for c in range(3))
    print(f"Measured in-game blue bg BGR: {[round(v, 1) for v in blue_med]}")

    # Measure exact in-game red badge background BGR (brighter red region, avoid dark edge shadow)
    s3_che = che[EMBLEM_Y0:EMBLEM_Y1, SLOT_X[3] - EMBLEM_HW : SLOT_X[3] + EMBLEM_HW]
    hsv_r = cv2.cvtColor(s3_che, cv2.COLOR_BGR2HSV)
    rmask = ((hsv_r[:, :, 0] < 12) | (hsv_r[:, :, 0] > 168)) & (hsv_r[:, :, 1] > 120) & (hsv_r[:, :, 2] > 110)
    if not rmask.any():
        rmask = ((hsv_r[:, :, 0] < 12) | (hsv_r[:, :, 0] > 168)) & (hsv_r[:, :, 1] > 120)
    red_med = tuple(float(np.median(s3_che[:, :, c][rmask])) for c in range(3))
    print(f"Measured in-game red bg BGR:  {[round(v, 1) for v in red_med]}")

    # Clean real red-banner overrides for picker icons that had a bottom-right corner badge artifact
    mer = imread(M6 / "d_03_meretskov.png")
    assert mer is not None
    clean_red_overrides: dict[str, np.ndarray] = {
        "cover": mer[EMBLEM_Y0:EMBLEM_Y1, SLOT_X[3] - EMBLEM_HW : SLOT_X[3] + EMBLEM_HW],
        "infantry_leader": recolor_blue_to_red(
            mer[EMBLEM_Y0:EMBLEM_Y1, SLOT_X[1] - EMBLEM_HW : SLOT_X[1] + EMBLEM_HW], red_med
        ),
        "guerrilla": recolor_blue_to_red(
            mer[EMBLEM_Y0:EMBLEM_Y1, SLOT_X[2] - EMBLEM_HW : SLOT_X[2] + EMBLEM_HW], red_med
        ),
    }

    # Load picker tabs once for upgrading legacy 38x38 red templates -> 40x40
    tabs = [imread(CAP / f"skill_picker/tab_{i}.png") for i in range(1, 6)]
    tabs = [t for t in tabs if t is not None]

    # Ensure extra skills are registered in catalog.json
    catalog = json.loads((SK_RED_DIR / "catalog.json").read_text(encoding="utf-8"))
    existing_ids = {item["id"] for item in catalog}
    for extra in EXTRA_CATALOG_ITEMS:
        if extra["id"] not in existing_ids:
            catalog.append(dict(extra))
            existing_ids.add(extra["id"])

    # Clean stale blue siblings before regenerating
    for stale in SK_BLUE_DIR.glob("*.png"):
        stale.unlink()

    red_count = 0
    blue_count = 0
    real_blue_used = 0
    synth_blue_used = 0
    upgraded_from_38 = 0

    for item in catalog:
        sid = item["id"]
        src_path = SK_RED_DIR / f"{sid}.png"
        src_tpl = imread(src_path)

        # Resolve canonical 40x40 template in `hq/skills/<id>.png`
        canon_40: np.ndarray | None = None
        if sid in clean_red_overrides:
            canon_40 = clean_red_overrides[sid]
        elif src_tpl is not None and src_tpl.shape[:2] == (40, 40):
            canon_40 = src_tpl
        elif src_tpl is not None and src_tpl.shape[:2] == (38, 38):
            hit = _locate_in_picker(src_tpl, tabs)
            if hit is not None:
                tb, x0, y0 = hit
                canon_40 = tb[y0 + 16 : y0 + 56, x0 - 1 : x0 + 39]
                upgraded_from_38 += 1
            elif sid in REAL_BLUE_SOURCES:
                rpath, sidx = REAL_BLUE_SOURCES[sid]
                rim = imread(rpath)
                assert rim is not None, f"Missing real capture {rpath} for {sid}"
                cx = SLOT_X[sidx]
                canon_40 = rim[EMBLEM_Y0:EMBLEM_Y1, cx - EMBLEM_HW : cx + EMBLEM_HW]
                upgraded_from_38 += 1
        elif sid in REAL_BLUE_SOURCES:
            rpath, sidx = REAL_BLUE_SOURCES[sid]
            rim = imread(rpath)
            assert rim is not None, f"Missing real capture {rpath} for {sid}"
            cx = SLOT_X[sidx]
            canon_40 = rim[EMBLEM_Y0:EMBLEM_Y1, cx - EMBLEM_HW : cx + EMBLEM_HW]

        if canon_40 is None or canon_40.shape[:2] != (40, 40):
            raise RuntimeError(f"Could not produce 40x40 template for skill {sid!r}")
        imwrite(src_path, canon_40)

        banner = "red" if sid in clean_red_overrides else _dominant_banner(canon_40)
        item["template"] = f"hq/skills/{sid}.png"

        if banner == "red":
            # Customizable skill: red template in hq/skills/, blue sibling in hq/skills_blue/
            red_count += 1
            if sid in REAL_BLUE_SOURCES:
                rpath, sidx = REAL_BLUE_SOURCES[sid]
                rim = imread(rpath)
                assert rim is not None
                cx = SLOT_X[sidx]
                blue_40 = rim[EMBLEM_Y0:EMBLEM_Y1, cx - EMBLEM_HW : cx + EMBLEM_HW]
                real_blue_used += 1
            else:
                blue_40 = recolor_red_to_blue(canon_40, blue_med)
                synth_blue_used += 1
            imwrite(SK_BLUE_DIR / f"{sid}.png", blue_40)
            blue_count += 1
            item["red_template"] = f"hq/skills/{sid}.png"
            item["blue_template"] = f"hq/skills_blue/{sid}.png"
            item["templates"] = [f"hq/skills/{sid}.png", f"hq/skills_blue/{sid}.png"]
        else:
            # Fixed-only blue skill
            blue_count += 1
            real_blue_used += 1
            item["red_template"] = None
            item["blue_template"] = f"hq/skills/{sid}.png"
            item["templates"] = [f"hq/skills/{sid}.png"]

    (SK_RED_DIR / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Catalog={len(catalog)} (upgraded_from_38={upgraded_from_38}): "
        f"red_bank={red_count}, blue_bank={blue_count} "
        f"(real_blue={real_blue_used}, synth_blue={synth_blue_used})"
    )

    # 2. Generate white & green BGR Lv 1..5 digit templates (18x18 inside dark gray Lv pill)
    lv_w_src = {
        1: (sch, 0),
        2: (yam, 1),
        3: (yam, 0),
        4: (che, 1),
        5: (che, 0),
    }
    lv_g_src = {
        1: (yam, 4),
        2: (yam, 2),
        3: (che, 3),
        4: (che, 2),
        5: (man, 4),
    }
    for lv, (im, sidx) in lv_w_src.items():
        cx = SLOT_X[sidx]
        imwrite(LV_BGR_DIR / f"lv_{lv}_w.png", im[543:561, cx + 5 : cx + 23])
    for lv, (im, sidx) in lv_g_src.items():
        cx = SLOT_X[sidx]
        imwrite(LV_BGR_DIR / f"lv_{lv}_g.png", im[543:561, cx + 5 : cx + 23])
    print("Saved 10 BGR Lv templates (5 white + 5 green) ->", LV_BGR_DIR)

    # 3. Generate 1.20x-scaled face templates for all 103 roster generals (preserve manual overrides!)
    roster = json.loads(ROSTER_PATH.read_text(encoding="utf-8"))
    created_faces = 0
    kept_overrides = 0
    for entry in roster:
        gid = entry["id"]
        out_face = FACES_DIR / f"{gid}.png"
        if out_face.exists():
            kept_overrides += 1
            continue
        tpl = imread(IMG_ROOT / entry["template"])
        if tpl is None:
            continue
        th, tw = tpl.shape[:2]
        face = tpl[int(th * 0.08) : int(th * 0.78), int(tw * 0.12) : int(tw * 0.88)]
        scaled = cv2.resize(face, (int(round(face.shape[1] * 1.20)), int(round(face.shape[0] * 1.20))))
        imwrite(out_face, scaled)
        created_faces += 1
    print(f"Detail faces ready: created={created_faces}, kept_overrides={kept_overrides}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
