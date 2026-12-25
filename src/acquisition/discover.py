"""Stage 1 — Source Discovery: fetch Bilibili anthology metadata and page indices."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.manifest import atomic_write_json, utc_now_iso


def fetch_bv_metadata(bvid: str, timeout: int = 20) -> dict[str, Any]:
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    proc = subprocess.run(
        ["curl", "-sS", "--fail", "--max-time", str(timeout), url],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    if payload.get("code") != 0:
        raise RuntimeError(f"Bilibili API error for {bvid}: code={payload.get('code')} msg={payload.get('message')}")
    data = payload["data"]
    pages = []
    for p in data.get("pages", []):
        dim = p.get("dimension") or {}
        pages.append(
            {
                "page": p["page"],
                "cid": p["cid"],
                "part": p.get("part", ""),
                "duration_sec": p.get("duration", 0),
                "width": dim.get("width", 0),
                "height": dim.get("height", 0),
                "url": f"https://www.bilibili.com/video/{bvid}/?p={p['page']}",
            }
        )
    return {
        "bvid": bvid,
        "aid": data.get("aid"),
        "title": data.get("title", ""),
        "owner": (data.get("owner") or {}).get("name", ""),
        "pubdate": data.get("pubdate"),
        "total_duration_sec": data.get("duration", 0),
        "page_count": len(pages),
        "pages": pages,
        "fetched_at": utc_now_iso(),
    }


def main() -> None:
    cfg_path = ROOT_DIR / "configs" / "tournament_config.yaml"
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    index: dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "sources": {},
    }
    for key, src in cfg["sources"].items():
        bvid = src["bv"]
        try:
            meta = fetch_bv_metadata(bvid)
            index["sources"][key] = meta
            print(f"[OK] {key} ({bvid}): {meta['title']} | {meta['page_count']} pages")
        except Exception as e:
            index["sources"][key] = {"bvid": bvid, "error": str(e), "fetched_at": utc_now_iso()}
            print(f"[ERR] {key} ({bvid}): {e}")

    out_path = ROOT_DIR / "manifests" / "source_index.json"
    atomic_write_json(out_path, index)
    print(f"Saved source index to {out_path}")


if __name__ == "__main__":
    main()
