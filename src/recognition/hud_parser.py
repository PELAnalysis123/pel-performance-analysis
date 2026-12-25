"""Stage 5 — HUD & Player Recognition.

Extracts active POV slot, teammate HP bars (alive/knocked/eliminated),
game clock, and target-player ammo & cumulative damage from normalized
1280x720 game viewport frames.
"""

from __future__ import annotations

import re
from typing import Any

import cv2
import numpy as np
import pytesseract

from src.recognition.hud_layout import ViewportConfig, crop_roi, get_rois, normalize_viewport


def _ocr_digits(roi_bgr: np.ndarray, whitelist: str = "0123456789", invert: bool = True) -> tuple[str, float]:
    """Run lightweight single-line digit OCR with 4x upscaling, Otsu threshold, and padding."""
    if roi_bgr.size == 0:
        return "", 0.0
    gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
    up = cv2.resize(gray, None, fx=4.0, fy=4.0, interpolation=cv2.INTER_CUBIC)
    # Require minimum contrast so uniform backgrounds don't hallucinate digits
    if float(np.max(up)) - float(np.min(up)) < 35.0:
        return "", 0.0
    flag = cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY
    _, mask = cv2.threshold(up, 0, 255, flag + cv2.THRESH_OTSU)
    pad_val = 255 if invert else 0
    mask = cv2.copyMakeBorder(mask, 16, 16, 16, 16, cv2.BORDER_CONSTANT, value=pad_val)
    cfg = f"--psm 7 -c tessedit_char_whitelist={whitelist}"
    data = pytesseract.image_to_data(mask, config=cfg, output_type=pytesseract.Output.DICT)
    texts = []
    confs = []
    for txt, conf in zip(data["text"], data["conf"]):
        t = txt.strip()
        if t:
            texts.append(t)
            try:
                c = float(conf)
                if c >= 0:
                    confs.append(c)
            except ValueError:
                pass
    joined = "".join(texts)
    mean_conf = (sum(confs) / len(confs)) if confs else 0.0
    return joined, round(mean_conf, 1)


def detect_active_pov_slot(vp_1280: np.ndarray, rois: dict) -> tuple[int | None, list[int]]:
    """Detect which of the 4 top-left team slots (0..3) has gold active-POV highlight."""
    scores: list[int] = []
    for i in range(4):
        roi = crop_roi(vp_1280, f"slot_{i}_name", rois)
        b, g, r = cv2.split(roi)
        gold_mask = (r > 150) & (g > 115) & (b < 115) & ((r.astype(int) - b.astype(int)) > 40)
        scores.append(int(np.count_nonzero(gold_mask)))
    best_idx = int(np.argmax(scores))
    if scores[best_idx] < 12:
        return None, scores
    sorted_scores = sorted(scores, reverse=True)
    if sorted_scores[0] < sorted_scores[1] * 1.35 and sorted_scores[1] > 15:
        return None, scores
    return best_idx, scores


def measure_slot_hp(vp_1280: np.ndarray, rois: dict) -> list[dict[str, Any]]:
    """Measure white (alive) and red (knocked) HP bar fill ratios for all 4 team slots."""
    results = []
    for i in range(4):
        roi = crop_roi(vp_1280, f"slot_{i}_hp", rois)
        h, w = roi.shape[:2]
        b, g, r = cv2.split(roi)
        # Check if any pixel in each column is part of the bright white/grey HP bar or red knocked bar
        white_cols = np.max((r > 165) & (g > 165) & (b > 165), axis=0)
        red_cols = np.max((r > 160) & (g < 90) & (b < 90), axis=0)
        white_ratio = float(np.mean(white_cols)) if w > 0 else 0.0
        red_ratio = float(np.mean(red_cols)) if w > 0 else 0.0
        if red_ratio > 0.05:
            status = "knocked"
            hp_est = round(red_ratio * 100.0, 1)
        elif white_ratio > 0.05:
            status = "alive"
            hp_est = round(white_ratio * 100.0, 1)
        else:
            status = "eliminated_or_hidden"
            hp_est = 0.0
        results.append(
            {
                "slot": i,
                "status": status,
                "hp_pct": hp_est,
                "white_ratio": round(white_ratio, 3),
                "red_ratio": round(red_ratio, 3),
            }
        )
    return results


def is_tactical_map_open(vp_1280: np.ndarray) -> bool:
    tab_roi = vp_1280[5:55, 220:350]
    gray = cv2.cvtColor(tab_roi, cv2.COLOR_BGR2GRAY)
    return float(np.mean(gray > 210)) > 0.55


def parse_game_clock(vp_1280: np.ndarray, rois: dict) -> tuple[str, int | None, float]:
    roi = crop_roi(vp_1280, "game_clock", rois)
    raw, conf = _ocr_digits(roi, whitelist="0123456789:")
    m = re.search(r"(\d{1,2}):(\d{2})", raw)
    if m:
        mm, ss = int(m.group(1)), int(m.group(2))
        if 0 <= mm <= 45 and 0 <= ss < 60:
            return f"{mm:02d}:{ss:02d}", mm * 60 + ss, conf
    m4 = re.fullmatch(r"(\d{2})(\d{2})", raw)
    if m4:
        mm, ss = int(m4.group(1)), int(m4.group(2))
        if 0 <= mm <= 45 and 0 <= ss < 60:
            return f"{mm:02d}:{ss:02d}", mm * 60 + ss, conf * 0.8
    return raw, None, conf


def parse_pov_combat_stats(vp_1280: np.ndarray, rois: dict) -> dict[str, Any]:
    ammo_roi = crop_roi(vp_1280, "pov_ammo_mag", rois)
    dmg_roi = crop_roi(vp_1280, "pov_damage", rois)

    ammo_raw, ammo_conf = _ocr_digits(ammo_roi, whitelist="0123456789")
    dmg_raw, dmg_conf = _ocr_digits(dmg_roi, whitelist="0123456789")

    ammo_val = int(ammo_raw) if ammo_raw.isdigit() and int(ammo_raw) <= 150 else None
    dmg_val = int(dmg_raw) if dmg_raw.isdigit() and int(dmg_raw) <= 5000 else None
    return {
        "ammo_raw": ammo_raw,
        "ammo": ammo_val,
        "ammo_conf": ammo_conf,
        "damage_raw": dmg_raw,
        "damage": dmg_val,
        "damage_conf": dmg_conf,
    }


def analyze_frame(
    frame_bgr: np.ndarray,
    vp_cfg: ViewportConfig,
    target_slot: int,
    read_clock: bool = True,
) -> dict[str, Any]:
    vp = normalize_viewport(frame_bgr, vp_cfg)
    rois = get_rois(vp_cfg)
    active_slot, gold_scores = detect_active_pov_slot(vp, rois)
    map_open = is_tactical_map_open(vp)
    team_hp = measure_slot_hp(vp, rois)

    clock_str, clock_sec, clock_conf = ("", None, 0.0)
    if read_clock and not map_open:
        clock_str, clock_sec, clock_conf = parse_game_clock(vp, rois)

    is_target_pov = (active_slot == target_slot) and (not map_open)
    combat = (
        parse_pov_combat_stats(vp, rois)
        if is_target_pov
        else {"ammo_raw": "", "ammo": None, "ammo_conf": 0.0, "damage_raw": "", "damage": None, "damage_conf": 0.0}
    )

    return {
        "active_slot": active_slot,
        "is_target_pov": is_target_pov,
        "map_open": map_open,
        "gold_scores": gold_scores,
        "game_clock": clock_str,
        "game_clock_sec": clock_sec,
        "clock_conf": clock_conf,
        "team_hp": team_hp,
        **combat,
    }
