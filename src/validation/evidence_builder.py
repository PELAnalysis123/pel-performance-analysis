"""Stage 7 — Visual Evidence Contact-Sheet Builder.

Given a video and a list of timestamps (candidate events or POV intervals),
extracts 3-frame or 5-frame local sequences (before / event / after) and
stitches them with a 2.5x zoomed bottom-center HUD strip so every shooting
window, damage increment, knock, and teammate combat trigger can be
audited visually with zero ambiguity.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.recognition.hud_layout import DEFAULT_VIEWPORTS, normalize_viewport


def grab_frame_cv(video_path: Path, t_sec: float) -> np.ndarray | None:
    """Grab a single decoded frame at t_sec via ffmpeg piped to raw PNG."""
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        f"{max(0.0, t_sec):.2f}",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=20)
    if proc.returncode != 0 or not proc.stdout:
        return None
    arr = np.frombuffer(proc.stdout, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def build_event_sheet(
    video_path: Path,
    team: str,
    center_sec: float,
    out_path: Path,
    offsets: tuple[float, ...] = (-2.0, -0.5, 0.0, 1.0, 2.5),
    label: str = "",
) -> bool:
    """Create a horizontal contact sheet: top row = full viewport, bottom row = zoomed POV HUD."""
    vp_cfg = DEFAULT_VIEWPORTS[team]
    panels: list[np.ndarray] = []
    hud_strips: list[np.ndarray] = []

    for dt in offsets:
        t = max(0.0, center_sec + dt)
        fr = grab_frame_cv(video_path, t)
        if fr is None:
            continue
        vp = normalize_viewport(fr, vp_cfg, target_size=(1280, 720))
        thumb = cv2.resize(vp, (480, 270), interpolation=cv2.INTER_AREA)
        cv2.putText(
            thumb,
            f"t={t:.1f}s ({dt:+.1f}s)",
            (8, 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 255),
            2,
        )
        panels.append(thumb)

        # Zoomed bottom-center HUD card (x: 450..810, y: 560..720) -> 360x160 resized to 480x213
        hud = vp[560:720, 450:810]
        hud_zoom = cv2.resize(hud, (480, 213), interpolation=cv2.INTER_CUBIC)
        # Also paste top-left team panel + clock in top corners of hud_zoom
        tl = cv2.resize(vp[0:220, 0:180], (100, 122), interpolation=cv2.INTER_AREA)
        clk = cv2.resize(vp[165:250, 1140:1280], (110, 66), interpolation=cv2.INTER_CUBIC)
        hud_zoom[0:122, 0:100] = tl
        hud_zoom[0:66, 370:480] = clk
        hud_strips.append(hud_zoom)

    if not panels:
        return False

    top_row = np.hstack(panels)
    bot_row = np.hstack(hud_strips)
    sheet = np.vstack([top_row, bot_row])
    if label:
        cv2.rectangle(sheet, (0, 0), (sheet.shape[1], 30), (20, 20, 20), -1)
        cv2.putText(sheet, label, (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Build visual evidence contact sheets for candidate events")
    parser.add_argument("--video", required=True)
    parser.add_argument("--team", required=True)
    parser.add_argument("--candidates", required=True, help="Path to *_candidates.json")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--max-sheets", type=int, default=25)
    args = parser.parse_args()

    cands = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    built = 0
    for c in cands[: args.max_sheets]:
        cid = c["candidate_id"]
        t = float(c["video_sec"])
        ev = c["event_type"]
        clk = c.get("game_clock", "")
        out_path = out_dir / f"{cid}_{ev}_t{int(t):04d}.jpg"
        ok = build_event_sheet(
            Path(args.video),
            args.team,
            t,
            out_path,
            label=f"{cid} | {ev} | clock={clk} | {c.get('note', '')}",
        )
        if ok:
            built += 1
    print(f"Built {built}/{min(len(cands), args.max_sheets)} evidence contact sheets in {out_dir}")


if __name__ == "__main__":
    main()
