"""End-to-end Stage 4-6 scanner for a single team-round video segment.

Extracts 1 FPS frames (idempotently), parses per-second HUD state (POV slot,
teammate HP bars, game clock, ammo/damage OCR + ROI pixel-change signals),
computes coverage metrics, and emits Stage 6 candidate events.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from src.detection.candidate_detector import detect_candidates
from src.extraction.frame_extractor import extract_coarse_frames
from src.manifest import PipelineManifest, atomic_write_json, utc_now_iso
from src.recognition.hud_layout import DEFAULT_VIEWPORTS, crop_roi, get_rois, normalize_viewport
from src.recognition.hud_parser import (
    detect_active_pov_slot,
    is_tactical_map_open,
    measure_slot_hp,
    parse_game_clock,
)


def _roi_bright_mask(vp_1280: np.ndarray, roi_name: str, rois: dict) -> np.ndarray:
    roi = crop_roi(vp_1280, roi_name, rois)
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, 165, 255, cv2.THRESH_BINARY)
    return mask


def scan_video_segment(
    video_path: Path,
    round_id: str,
    team: str,
    player: str,
    target_slot: int,
    start_sec: float,
    duration_sec: float,
    video_key: str,
    fps: float = 1.0,
) -> dict[str, Any]:
    frames_dir = ROOT_DIR / "data" / "intermediate" / "frames" / f"{round_id}_{team}_{video_path.stem}"
    meta_file = frames_dir / "extraction_meta.json"
    if meta_file.exists() and len(list(frames_dir.glob("frame_*.jpg"))) > 10:
        ext_meta = json.loads(meta_file.read_text(encoding="utf-8"))
    else:
        ext_meta = extract_coarse_frames(
            video_path=video_path,
            out_dir=frames_dir,
            fps=fps,
            start_sec=start_sec,
            duration_sec=duration_sec,
        )

    vp_cfg = DEFAULT_VIEWPORTS[team]
    rois = get_rois(vp_cfg)
    frames = sorted(frames_dir.glob("frame_*.jpg"))

    timeline: list[dict[str, Any]] = []
    prev_ammo_mask: np.ndarray | None = None
    prev_dmg_mask: np.ndarray | None = None
    prev_active_slot: int | None = None
    pov_switches = 0

    for idx, fpath in enumerate(frames):
        t_sec = start_sec + idx / fps
        img = cv2.imread(str(fpath))
        if img is None:
            continue
        # Read clock every 30s during 1 FPS coarse scan (interpolated for intermediate seconds)
        read_clock = (idx % 30 == 0)
        vp = normalize_viewport(img, vp_cfg)
        active_slot, gold_scores = detect_active_pov_slot(vp, rois)
        map_open = is_tactical_map_open(vp)
        team_hp = measure_slot_hp(vp, rois)
        clock_str, clock_sec, clock_conf = parse_game_clock(vp, rois) if (read_clock and not map_open) else ("", None, 0.0)
        is_target_pov = (active_slot == target_slot) and (not map_open)
        res = {
            "active_slot": active_slot,
            "is_target_pov": is_target_pov,
            "map_open": map_open,
            "gold_scores": gold_scores,
            "game_clock": clock_str,
            "game_clock_sec": clock_sec,
            "clock_conf": clock_conf,
            "team_hp": team_hp,
            "ammo_raw": "",
            "ammo": None,
            "ammo_conf": 0.0,
            "damage_raw": "",
            "damage": None,
            "damage_conf": 0.0,
        }

        if res["active_slot"] is not None and prev_active_slot is not None and res["active_slot"] != prev_active_slot:
            pov_switches += 1
        if res["active_slot"] is not None:
            prev_active_slot = res["active_slot"]

        # Compute ROI bright-mask diff on consecutive target-POV frames for high-recall change detection
        ammo_diff = 0.0
        dmg_diff = 0.0
        if res["is_target_pov"]:
            am = _roi_bright_mask(vp, "pov_ammo_mag", rois)
            dm = _roi_bright_mask(vp, "pov_damage", rois)
            if prev_ammo_mask is not None and prev_ammo_mask.shape == am.shape:
                ammo_diff = round(float(np.mean(np.abs(am.astype(float) - prev_ammo_mask.astype(float)))) / 255.0, 4)
            if prev_dmg_mask is not None and prev_dmg_mask.shape == dm.shape:
                dmg_diff = round(float(np.mean(np.abs(dm.astype(float) - prev_dmg_mask.astype(float)))) / 255.0, 4)
            prev_ammo_mask = am
            prev_dmg_mask = dm
        else:
            prev_ammo_mask = None
            prev_dmg_mask = None

        row = {
            "frame_idx": idx,
            "frame_file": fpath.name,
            "video_sec": round(t_sec, 2),
            **res,
            "ammo_roi_diff": ammo_diff,
            "dmg_roi_diff": dmg_diff,
        }
        timeline.append(row)

    # Interpolate/forward-fill game clock for frames between 5s samples
    last_clk_sec: int | None = None
    last_clk_t: float = 0.0
    for row in timeline:
        if row["game_clock_sec"] is not None:
            last_clk_sec = row["game_clock_sec"]
            last_clk_t = row["video_sec"]
        elif last_clk_sec is not None:
            est = int(round(last_clk_sec + (row["video_sec"] - last_clk_t)))
            if 0 <= est <= 2700:
                row["game_clock_est_sec"] = est
                row["game_clock"] = f"{est // 60:02d}:{est % 60:02d}"

    # Detect Stage 6 candidates from OCR + HP bars
    candidates = detect_candidates(timeline, target_slot, team, player, round_id, video_key)

    # Also emit ROI-diff candidates when target is in POV and ammo/damage mask changes sharply
    # (catches shooting/damage events even if condensed-font OCR missed a frame)
    last_diff_emit = -999.0
    diff_counter = 0
    for row in timeline:
        if not row["is_target_pov"]:
            continue
        t = row["video_sec"]
        if (row["ammo_roi_diff"] >= 0.14 or row["dmg_roi_diff"] >= 0.12) and (t - last_diff_emit) >= 6.0:
            diff_counter += 1
            candidates.append(
                {
                    "candidate_id": f"{round_id}_{team}_DIFF_{diff_counter:03d}",
                    "round_id": round_id,
                    "team": team,
                    "player": player,
                    "video_key": video_key,
                    "event_type": "HUD_ROI_CHANGE",
                    "video_sec": t,
                    "game_clock": row.get("game_clock", ""),
                    "before": None,
                    "after": {"ammo_diff": row["ammo_roi_diff"], "dmg_diff": row["dmg_roi_diff"]},
                    "note": f"POV HUD change ammo_diff={row['ammo_roi_diff']} dmg_diff={row['dmg_roi_diff']}",
                    "validation_status": "PENDING",
                }
            )
            last_diff_emit = t

    # Coverage summary (Stage D metrics)
    decoded_sec = len(timeline) / fps
    hud_valid_sec = sum(1 for r in timeline if r["active_slot"] is not None) / fps
    target_pov_sec = sum(1 for r in timeline if r["is_target_pov"]) / fps
    map_open_sec = sum(1 for r in timeline if r["map_open"]) / fps
    target_alive_sec = sum(
        1 for r in timeline if r["active_slot"] is not None and r["team_hp"][target_slot]["status"] in ("alive", "knocked")
    ) / fps

    # Identify continuous target-POV intervals for easy auditing
    pov_intervals: list[dict[str, Any]] = []
    cur_start: dict[str, Any] | None = None
    for row in timeline:
        if row["is_target_pov"]:
            if cur_start is None:
                cur_start = row
            cur_end = row
        else:
            if cur_start is not None:
                dur = round(cur_end["video_sec"] - cur_start["video_sec"] + 1.0 / fps, 1)
                if dur >= 2.0:
                    pov_intervals.append(
                        {
                            "start_sec": cur_start["video_sec"],
                            "end_sec": cur_end["video_sec"],
                            "duration_sec": dur,
                            "start_clock": cur_start.get("game_clock", ""),
                            "end_clock": cur_end.get("game_clock", ""),
                        }
                    )
                cur_start = None
    if cur_start is not None:
        dur = round(cur_end["video_sec"] - cur_start["video_sec"] + 1.0 / fps, 1)
        if dur >= 2.0:
            pov_intervals.append(
                {
                    "start_sec": cur_start["video_sec"],
                    "end_sec": cur_end["video_sec"],
                    "duration_sec": dur,
                    "start_clock": cur_start.get("game_clock", ""),
                    "end_clock": cur_end.get("game_clock", ""),
                }
            )

    summary = {
        "round_id": round_id,
        "team": team,
        "player": player,
        "target_slot": target_slot,
        "video_key": video_key,
        "video_path": str(video_path),
        "scan_start_sec": start_sec,
        "decoded_sec": round(decoded_sec, 1),
        "hud_valid_sec": round(hud_valid_sec, 1),
        "target_alive_hud_sec": round(target_alive_sec, 1),
        "target_pov_sec": round(target_pov_sec, 1),
        "target_pov_ratio_of_hud": round(target_pov_sec / hud_valid_sec, 4) if hud_valid_sec > 0 else None,
        "map_open_sec": round(map_open_sec, 1),
        "pov_switches": pov_switches,
        "pov_interval_count": len(pov_intervals),
        "pov_intervals": pov_intervals,
        "candidate_count": len(candidates),
        "scanned_at": utc_now_iso(),
    }

    out_base = ROOT_DIR / "data" / "intermediate" / f"{round_id}_{team}_{video_path.stem}"
    atomic_write_json(Path(f"{out_base}_timeline.json"), timeline)
    atomic_write_json(Path(f"{out_base}_candidates.json"), candidates)
    atomic_write_json(Path(f"{out_base}_summary.json"), summary)

    mf = PipelineManifest(ROOT_DIR / "manifests" / "pipeline_manifest.json")
    mf.upsert_player_round(
        f"{round_id}_{team}_{player}",
        {
            "round_id": round_id,
            "date": video_key.split("_")[0],
            "team": team,
            "player": player,
            "state": "CANDIDATES_DETECTED",
            "participation": "PLAYED" if target_alive_sec > 30 else "UNKNOWN",
            "pov_coverage_sec": round(target_pov_sec, 1),
            "hud_valid_sec": round(hud_valid_sec, 1),
            "note": f"Scanned {len(timeline)} frames; {len(pov_intervals)} POV intervals; {len(candidates)} candidates",
        },
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 4-6 1 FPS HUD scan on a video segment")
    parser.add_argument("--video", required=True)
    parser.add_argument("--round", required=True)
    parser.add_argument("--team", required=True)
    parser.add_argument("--player", required=True)
    parser.add_argument("--slot", type=int, required=True)
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--duration", type=float, default=1800.0)
    parser.add_argument("--video-key", required=True)
    args = parser.parse_args()

    summary = scan_video_segment(
        video_path=Path(args.video),
        round_id=args.round,
        team=args.team,
        player=args.player,
        target_slot=args.slot,
        start_sec=args.start,
        duration_sec=args.duration,
        video_key=args.video_key,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
