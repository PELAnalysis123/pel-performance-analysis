"""Remote HTTP-Range frame prober and on-demand 720p segment slicer.

Uses Bilibili's faststart mp4720 URLs with ffmpeg HTTP Range seeking so we can:
  1. Probe sparse frames (e.g. every 60s) across a 30-min video in seconds
     without downloading the full 370 MB file, locating exact round boundaries.
  2. Slice ONLY the active match interval or target-player POV intervals at
     full 720p (-c copy) after locating them via low-res (360p) coarse scans.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.acquisition.downloader import USER_AGENT, fetch_playurl_720p

FFMPEG_HEADERS = f"Referer: https://www.bilibili.com/\r\nUser-Agent: {USER_AGENT}\r\n"


def remote_grab_frame(url: str, timestamp_sec: float, out_path: Path, timeout: int = 25) -> bool:
    """Grab a single frame at timestamp_sec via HTTP Range without downloading the full video."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-headers",
        FFMPEG_HEADERS,
        "-ss",
        f"{timestamp_sec:.2f}",
        "-i",
        url,
        "-frames:v",
        "1",
        "-q:v",
        "3",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode == 0 and out_path.exists() and out_path.stat().st_size > 1000


def remote_slice_segment(
    url: str,
    start_sec: float,
    end_sec: float,
    out_path: Path,
    timeout: int = 180,
) -> dict[str, Any]:
    """Losslessly slice [start_sec, end_sec] from remote 720p MP4 using HTTP Range (-c copy)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    dur = max(1.0, end_sec - start_sec)
    cmd = [
        "ffmpeg",
        "-v",
        "warning",
        "-y",
        "-headers",
        FFMPEG_HEADERS,
        "-ss",
        f"{max(0.0, start_sec):.2f}",
        "-i",
        url,
        "-t",
        f"{dur:.2f}",
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    ok = proc.returncode == 0 and out_path.exists() and out_path.stat().st_size > 10_000
    return {
        "ok": ok,
        "out_path": str(out_path),
        "start_sec": start_sec,
        "end_sec": end_sec,
        "size_bytes": out_path.stat().st_size if out_path.exists() else 0,
        "stderr": proc.stderr.strip()[:200],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Remote HTTP-Range probe or slice for Bilibili pages")
    parser.add_argument("--source-key", default="day1_main")
    parser.add_argument("--page", type=int, required=True)
    parser.add_argument("--mode", choices=["probe", "slice"], required=True)
    parser.add_argument("--timestamps", help="Comma-separated seconds for probe mode, e.g. 60,300,600")
    parser.add_argument("--start", type=float, default=0.0, help="Start sec for slice mode")
    parser.add_argument("--end", type=float, default=60.0, help="End sec for slice mode")
    parser.add_argument("--out", required=True, help="Output dir (probe) or output .mp4 path (slice)")
    args = parser.parse_args()

    idx = json.loads((ROOT_DIR / "manifests" / "source_index.json").read_text(encoding="utf-8"))
    src = idx["sources"][args.source_key]
    bvid = src["bvid"]
    pinfo = next(p for p in src["pages"] if p["page"] == args.page)
    play = fetch_playurl_720p(bvid, pinfo["cid"], qn=64)
    url = play["urls"][0]

    if args.mode == "probe":
        out_dir = Path(args.out)
        results = []
        for ts in [float(x) for x in args.timestamps.split(",")]:
            fp = out_dir / f"{bvid}_P{args.page:02d}_t{int(ts):04d}.jpg"
            ok = remote_grab_frame(url, ts, fp)
            results.append({"timestamp_sec": ts, "ok": ok, "path": str(fp)})
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        res = remote_slice_segment(url, args.start, args.end, Path(args.out))
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
