"""Stage 4 — Frame Extraction (supports both complete .mp4 and partial .mp4.part)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.manifest import atomic_write_json, utc_now_iso


def extract_coarse_frames(
    video_path: Path,
    out_dir: Path,
    fps: float = 1.0,
    start_sec: float | None = None,
    duration_sec: float | None = None,
    quality: int = 3,
) -> dict[str, Any]:
    """Extract frames at coarse fps (default 1 FPS). Works on faststart .part files too."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "warning", "-y"]
    if start_sec is not None:
        cmd += ["-ss", f"{start_sec:.2f}"]
    cmd += ["-i", str(video_path)]
    if duration_sec is not None:
        cmd += ["-t", f"{duration_sec:.2f}"]
    cmd += [
        "-vf",
        f"fps={fps}",
        "-q:v",
        str(quality),
        str(out_dir / "frame_%05d.jpg"),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    frames = sorted(out_dir.glob("frame_*.jpg"))
    # Compute decoded coverage based on frame count and fps
    base_start = start_sec or 0.0
    decoded_sec = len(frames) / fps if frames else 0.0
    meta = {
        "video_path": str(video_path),
        "is_partial": video_path.name.endswith(".part"),
        "fps": fps,
        "start_sec": base_start,
        "frame_count": len(frames),
        "decoded_end_sec": round(base_start + decoded_sec, 2),
        "ffmpeg_rc": proc.returncode,
        "extracted_at": utc_now_iso(),
    }
    atomic_write_json(out_dir / "extraction_meta.json", meta)
    return meta


def extract_window_high_fps(
    video_path: Path,
    out_dir: Path,
    start_sec: float,
    end_sec: float,
    fps: float = 6.0,
    quality: int = 2,
) -> list[Path]:
    """Extract high-FPS frames for a local candidate window [start_sec, end_sec]."""
    out_dir.mkdir(parents=True, exist_ok=True)
    dur = max(0.5, end_sec - start_sec)
    cmd = [
        "ffmpeg",
        "-v",
        "warning",
        "-y",
        "-ss",
        f"{max(0.0, start_sec):.3f}",
        "-i",
        str(video_path),
        "-t",
        f"{dur:.3f}",
        "-vf",
        f"fps={fps}",
        "-q:v",
        str(quality),
        str(out_dir / "win_%04d.jpg"),
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=False)
    return sorted(out_dir.glob("win_*.jpg"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract frames from video or partial .part file")
    parser.add_argument("--video", required=True, help="Path to .mp4 or .mp4.part")
    parser.add_argument("--out-dir", required=True, help="Output directory for frames")
    parser.add_argument("--fps", type=float, default=1.0)
    parser.add_argument("--start", type=float, default=None)
    parser.add_argument("--duration", type=float, default=None)
    args = parser.parse_args()

    meta = extract_coarse_frames(
        Path(args.video), Path(args.out_dir), fps=args.fps, start_sec=args.start, duration_sec=args.duration
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
