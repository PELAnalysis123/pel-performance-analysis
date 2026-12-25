"""Two-tier acquisition helper for R05-R12 scaling.

Tier 1: Acquire lightweight 360p DASH video stream via aria2c (~550 kbps)
        for fast 1 FPS coarse POV & match-boundary discovery.
Tier 2: Use HTTP-Range remote slicing (ffmpeg -c copy) to pull ONLY the
        verified 720p target-POV intervals (+padding) for HUD OCR & evidence.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.acquisition.downloader import USER_AGENT, fetch_playurl_720p
from src.acquisition.remote_probe import remote_slice_segment


def fetch_playurl_360p_dash(bvid: str, cid: int, timeout: int = 20) -> list[str]:
    api_url = (
        f"https://api.bilibili.com/x/player/playurl"
        f"?bvid={bvid}&cid={cid}&qn=16&fnval=16&fourk=0"
    )
    proc = subprocess.run(
        ["curl", "-sS", "--fail", "--max-time", str(timeout), api_url],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    if payload.get("code") != 0:
        raise RuntimeError(f"360p dash playurl error: {payload}")
    videos = payload["data"]["dash"]["video"]
    # Pick lowest bandwidth (360p) video-only stream for ultra-fast coarse scan
    v = sorted(videos, key=lambda x: x.get("bandwidth", 10**9))[0]
    return [v["baseUrl"]] + list(v.get("backupUrl") or [])


def download_360p_aria2(bvid: str, cid: int, out_path: Path, timeout: int = 180) -> Path:
    """Download lightweight 360p video-only stream via aria2c multi-connection."""
    if out_path.exists() and out_path.stat().st_size > 1_000_000:
        return out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    urls = fetch_playurl_360p_dash(bvid, cid)
    part = out_path.with_suffix(".m4s.part")
    cmd = [
        "aria2c",
        "--continue=true",
        "--auto-file-renaming=false",
        "--allow-overwrite=true",
        "--max-connection-per-server=8",
        "--split=8",
        "--min-split-size=1M",
        "--connect-timeout=15",
        "--timeout=30",
        "--summary-interval=0",
        "--console-log-level=warn",
        "--header=Referer: https://www.bilibili.com/",
        f"--user-agent={USER_AGENT}",
        "-d",
        str(part.parent),
        "-o",
        part.name,
    ] + urls
    subprocess.run(cmd, check=True, timeout=timeout)
    part.replace(out_path)
    ctrl = Path(str(part) + ".aria2")
    if ctrl.exists():
        ctrl.unlink()
    return out_path


def slice_pov_intervals_720p(
    bvid: str,
    cid: int,
    pov_intervals: list[dict[str, Any]],
    out_dir: Path,
    pad_sec: float = 5.0,
) -> list[dict[str, Any]]:
    """Pull only the 720p clips corresponding to target-player POV intervals."""
    play = fetch_playurl_720p(bvid, cid, qn=64)
    url = play["urls"][0]
    # Merge intervals that are within 2*pad_sec of each other
    merged: list[tuple[float, float]] = []
    for iv in sorted(pov_intervals, key=lambda x: x["start_sec"]):
        s = max(0.0, float(iv["start_sec"]) - pad_sec)
        e = float(iv["end_sec"]) + pad_sec
        if merged and s <= merged[-1][1] + 2.0:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    results = []
    for idx, (s, e) in enumerate(merged, start=1):
        clip_path = out_dir / f"pov_{idx:02d}_{int(s):04d}_{int(e):04d}_720p.mp4"
        if clip_path.exists() and clip_path.stat().st_size > 10_000:
            results.append({"ok": True, "out_path": str(clip_path), "start_sec": s, "end_sec": e, "cached": True})
        else:
            results.append(remote_slice_segment(url, s, e, clip_path))
    return results
