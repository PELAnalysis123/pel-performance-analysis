"""Stage 2 — Resumable Video Acquisition & Recovery Controller.

Acquires public Bilibili 720p MP4 streams (fnval=1, qn=64) using curl HTTP/2
with .part preservation, HTTP Range resume, mirror fallback, file locks,
exponential backoff, integrity verification (size + ffprobe + tail decode),
and atomic manifest updates.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import fcntl
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.manifest import PipelineManifest, utc_now_iso

LOG_DIR = ROOT_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
RAW_DIR = ROOT_DIR / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
CHECKPOINT_DIR = ROOT_DIR / "checkpoints"
CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def setup_logger(name: str, log_file: Path) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(sh)
    return logger


def fetch_playurl_720p(bvid: str, cid: int, qn: int = 64, timeout: int = 20) -> dict[str, Any]:
    api_url = (
        f"https://api.bilibili.com/x/player/playurl"
        f"?bvid={bvid}&cid={cid}&qn={qn}&fnval=1&fourk=0"
    )
    proc = subprocess.run(
        ["curl", "-sS", "--fail", "--max-time", str(timeout), api_url],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    if payload.get("code") != 0:
        raise RuntimeError(f"playurl error for {bvid} cid={cid}: {payload}")
    data = payload["data"]
    durl = data["durl"][0]
    urls = [durl["url"]] + list(durl.get("backup_url") or [])
    return {
        "quality": data.get("quality"),
        "format": data.get("format"),
        "expected_size": int(durl.get("size", 0)),
        "length_ms": int(durl.get("length", 0)),
        "urls": urls,
    }


def probe_media(path: Path) -> dict[str, Any]:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate,codec_name",
            "-show_entries",
            "format=duration,size",
            "-of",
            "json",
            str(path),
        ],
        text=True,
        timeout=30,
    )
    info = json.loads(out)
    stream = (info.get("streams") or [{}])[0]
    fmt = info.get("format") or {}
    return {
        "width": int(stream.get("width", 0)),
        "height": int(stream.get("height", 0)),
        "r_frame_rate": stream.get("r_frame_rate", ""),
        "codec_name": stream.get("codec_name", ""),
        "duration_sec": float(fmt.get("duration", 0.0)),
        "file_size_bytes": int(fmt.get("size", path.stat().st_size)),
    }


def verify_tail_decodable(path: Path, duration_sec: float) -> bool:
    seek_sec = max(0.0, duration_sec - 3.0)
    proc = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            f"{seek_sec:.2f}",
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    return proc.returncode == 0


def download_video_page(
    video_key: str,
    bvid: str,
    page: int,
    cid: int,
    team: str,
    date: str,
    out_path: Path,
    manifest: PipelineManifest,
    max_retries: int = 4,
    attempt_timeout_sec: int = 300,
) -> dict[str, Any]:
    logger = setup_logger(f"dl.{video_key}", LOG_DIR / f"download_{video_key}.log")
    lock_path = CHECKPOINT_DIR / f"{video_key}.download.lock"
    part_path = out_path.with_suffix(out_path.suffix + ".part")

    with open(lock_path, "a+", encoding="utf-8") as lf:
        try:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            logger.info("Another process holds lock for %s; skipping.", video_key)
            return {"video_key": video_key, "status": "LOCKED"}

        try:
            # Check if already completed and verified on disk
            if out_path.exists() and out_path.stat().st_size > 1_000_000:
                try:
                    meta = probe_media(out_path)
                    if meta["duration_sec"] > 10 and verify_tail_decodable(out_path, meta["duration_sec"]):
                        logger.info("Already verified on disk: %s (%d bytes)", out_path.name, meta["file_size_bytes"])
                        manifest.upsert_video(
                            video_key,
                            {
                                "bv": bvid,
                                "page": page,
                                "cid": cid,
                                "team": team,
                                "date": date,
                                "state": "DOWNLOADED",
                                "width": meta["width"],
                                "height": meta["height"],
                                "duration_sec": round(meta["duration_sec"], 2),
                                "file_size_bytes": meta["file_size_bytes"],
                                "part_size_bytes": 0,
                                "file_path": str(out_path),
                                "error": "",
                                "note": "Verified existing complete file on disk",
                            },
                        )
                        return {"video_key": video_key, "status": "DOWNLOADED", "path": str(out_path)}
                except Exception as exc:
                    logger.warning("Existing file %s failed verification (%s); will re-check.", out_path, exc)

            play = fetch_playurl_720p(bvid, cid, qn=64)
            expected_size = play["expected_size"]
            urls = play["urls"]
            logger.info(
                "Target %s: format=%s quality=%s expected=%.1fMB mirrors=%d",
                video_key,
                play["format"],
                play["quality"],
                expected_size / (1024 * 1024),
                len(urls),
            )

            manifest.upsert_video(
                video_key,
                {
                    "bv": bvid,
                    "page": page,
                    "cid": cid,
                    "team": team,
                    "date": date,
                    "state": "DOWNLOADING",
                    "format_id": str(play["format"]),
                    "expected_size_bytes": expected_size,
                    "part_size_bytes": part_path.stat().st_size if part_path.exists() else 0,
                    "file_path": str(out_path),
                    "error": "",
                },
            )

            last_err = ""
            for attempt in range(1, max_retries + 1):
                url = urls[(attempt - 1) % len(urls)]
                # Refresh URLs on retries > 1 in case signed token expired
                if attempt > 1:
                    try:
                        play = fetch_playurl_720p(bvid, cid, qn=64)
                        urls = play["urls"]
                        url = urls[(attempt - 1) % len(urls)]
                    except Exception as e:
                        logger.warning("Failed to refresh playurl on attempt %d: %s", attempt, e)

                start_size = part_path.stat().st_size if part_path.exists() else 0
                logger.info(
                    "Attempt %d/%d for %s (resume from %.1fMB / %.1fMB)",
                    attempt,
                    max_retries,
                    video_key,
                    start_size / (1024 * 1024),
                    expected_size / (1024 * 1024),
                )

                use_aria2 = (subprocess.run(["which", "aria2c"], capture_output=True).returncode == 0)
                if use_aria2 and not part_path.exists():
                    # Fresh multi-connection segmented download across primary + backup mirrors
                    cmd = [
                        "aria2c",
                        "--continue=true",
                        "--auto-file-renaming=false",
                        "--allow-overwrite=true",
                        "--max-connection-per-server=8",
                        "--split=8",
                        "--min-split-size=2M",
                        "--connect-timeout=15",
                        "--timeout=30",
                        "--lowest-speed-limit=10K",
                        "--summary-interval=0",
                        "--console-log-level=warn",
                        "--header=Referer: https://www.bilibili.com/",
                        f"--user-agent={USER_AGENT}",
                        "-d",
                        str(part_path.parent),
                        "-o",
                        part_path.name,
                    ] + urls
                elif use_aria2 and Path(str(part_path) + ".aria2").exists():
                    # Resume existing aria2c segmented download
                    cmd = [
                        "aria2c",
                        "--continue=true",
                        "--auto-file-renaming=false",
                        "--allow-overwrite=true",
                        "--max-connection-per-server=8",
                        "--split=8",
                        "--min-split-size=2M",
                        "--connect-timeout=15",
                        "--timeout=30",
                        "--lowest-speed-limit=10K",
                        "--summary-interval=0",
                        "--console-log-level=warn",
                        "--header=Referer: https://www.bilibili.com/",
                        f"--user-agent={USER_AGENT}",
                        "-d",
                        str(part_path.parent),
                        "-o",
                        part_path.name,
                    ] + urls
                else:
                    # Resume existing curl .part file seamlessly via HTTP Range
                    cmd = [
                        "curl",
                        "-sS",
                        "-L",
                        "--fail",
                        "-C",
                        "-",
                        "--connect-timeout",
                        "15",
                        "--speed-limit",
                        "10240",
                        "--speed-time",
                        "25",
                        "--max-time",
                        str(attempt_timeout_sec),
                        "-H",
                        "Referer: https://www.bilibili.com/",
                        "-H",
                        f"User-Agent: {USER_AGENT}",
                        "-o",
                        str(part_path),
                        url,
                    ]
                try:
                    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=attempt_timeout_sec)
                    rc = proc.returncode
                    stderr_txt = proc.stderr.strip()[:200]
                except subprocess.TimeoutExpired:
                    rc = 124
                    stderr_txt = f"Timed out after {attempt_timeout_sec}s"
                cur_size = part_path.stat().st_size if part_path.exists() else 0

                if rc == 0 and (expected_size == 0 or cur_size >= expected_size):
                    meta = probe_media(part_path)
                    tail_ok = verify_tail_decodable(part_path, meta["duration_sec"])
                    if tail_ok and meta["duration_sec"] > 10:
                        os.replace(part_path, out_path)
                        aria2_ctrl = Path(str(part_path) + ".aria2")
                        if aria2_ctrl.exists():
                            aria2_ctrl.unlink()
                        manifest.upsert_video(
                            video_key,
                            {
                                "state": "DOWNLOADED",
                                "width": meta["width"],
                                "height": meta["height"],
                                "duration_sec": round(meta["duration_sec"], 2),
                                "file_size_bytes": cur_size,
                                "part_size_bytes": 0,
                                "file_path": str(out_path),
                                "error": "",
                                "note": f"Downloaded and verified on attempt {attempt}",
                            },
                        )
                        logger.info(
                            "SUCCESS %s: %dx%d %.1fs %.1fMB",
                            video_key,
                            meta["width"],
                            meta["height"],
                            meta["duration_sec"],
                            cur_size / (1024 * 1024),
                        )
                        return {"video_key": video_key, "status": "DOWNLOADED", "path": str(out_path)}
                    last_err = f"Integrity check failed (tail_ok={tail_ok}, duration={meta['duration_sec']})"
                else:
                    last_err = f"dl rc={rc} size={cur_size}/{expected_size} stderr={stderr_txt}"

                logger.warning("Attempt %d failed for %s: %s", attempt, video_key, last_err)
                manifest.upsert_video(
                    video_key,
                    {
                        "state": "RETRYABLE_FAILURE",
                        "part_size_bytes": cur_size,
                        "error": last_err,
                        "note": f"Preserved .part ({cur_size} bytes) after attempt {attempt}",
                    },
                )
                if attempt < max_retries:
                    backoff = min(30, 2**attempt)
                    time.sleep(backoff)

            return {"video_key": video_key, "status": "RETRYABLE_FAILURE", "error": last_err}
        finally:
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def main() -> None:
    parser = argparse.ArgumentParser(description="Resumable Bilibili 720p video downloader")
    parser.add_argument("--source-key", default="day1_main", help="Source key in manifests/source_index.json")
    parser.add_argument("--pages", required=True, help="Comma-separated team:page pairs, e.g. TEC:17,TEC:18,JDG:27")
    parser.add_argument("--date", default="20261215", help="Match date YYYYMMDD")
    parser.add_argument("--workers", type=int, default=4, help="Max concurrent downloads")
    parser.add_argument("--retries", type=int, default=4, help="Max retries per file")
    parser.add_argument("--timeout", type=int, default=300, help="Per-attempt timeout seconds")
    args = parser.parse_args()

    idx = json.loads((ROOT_DIR / "manifests" / "source_index.json").read_text(encoding="utf-8"))
    src = idx["sources"][args.source_key]
    bvid = src["bvid"]
    page_map = {p["page"]: p for p in src["pages"]}

    manifest = PipelineManifest(ROOT_DIR / "manifests" / "pipeline_manifest.json")
    tasks = []
    for item in args.pages.split(","):
        team, p_str = item.strip().split(":")
        page_num = int(p_str)
        pinfo = page_map[page_num]
        video_key = f"{args.date}_{team}_{bvid}_P{page_num:02d}"
        out_path = RAW_DIR / f"{args.date}_{team}_P{page_num:02d}_720p.mp4"
        tasks.append((video_key, bvid, page_num, pinfo["cid"], team, args.date, out_path))

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [
            ex.submit(
                download_video_page,
                vk, bv, pg, cid, tm, dt, op, manifest, args.retries, args.timeout
            )
            for (vk, bv, pg, cid, tm, dt, op) in tasks
        ]
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())

    manifest.export_csv(
        videos_csv=ROOT_DIR / "manifests" / "pipeline_manifest_videos.csv",
        rounds_csv=ROOT_DIR / "manifests" / "pipeline_manifest_rounds.csv",
    )
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
