"""Persistent, atomic, file-locked pipeline manifest manager."""

from __future__ import annotations

import csv
import fcntl
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

VALID_STATES = {
    "PENDING",
    "DOWNLOADING",
    "DOWNLOADED",
    "SEGMENTED",
    "FRAMES_EXTRACTED",
    "CANDIDATES_DETECTED",
    "VALIDATED",
    "REPORTED",
    "RETRYABLE_FAILURE",
    "BLOCKED",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def atomic_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


class PipelineManifest:
    """Tracks actual verified state of video assets and player-round tasks."""

    def __init__(self, manifest_path: Path) -> None:
        self.manifest_path = Path(manifest_path)
        self.lock_path = self.manifest_path.with_suffix(".lock")
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.lock_path, "a+", encoding="utf-8") as lock_file:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    def load(self) -> dict[str, Any]:
        if not self.manifest_path.exists():
            return {
                "schema_version": "1.0.0",
                "updated_at": utc_now_iso(),
                "videos": {},
                "player_rounds": {},
            }
        with open(self.manifest_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def upsert_video(self, video_key: str, updates: dict[str, Any]) -> dict[str, Any]:
        state = updates.get("state")
        if state is not None and state not in VALID_STATES:
            raise ValueError(f"Invalid state: {state}")
        with self._locked():
            data = self.load()
            entry = data["videos"].get(video_key, {"video_key": video_key, "state": "PENDING", "history": []})
            prev_state = entry.get("state")
            entry.update(updates)
            entry["updated_at"] = utc_now_iso()
            if state and state != prev_state:
                entry.setdefault("history", []).append(
                    {"at": entry["updated_at"], "from": prev_state, "to": state, "note": updates.get("note", "")}
                )
            data["videos"][video_key] = entry
            data["updated_at"] = utc_now_iso()
            atomic_write_json(self.manifest_path, data)
            return entry

    def upsert_player_round(self, pr_key: str, updates: dict[str, Any]) -> dict[str, Any]:
        state = updates.get("state")
        if state is not None and state not in VALID_STATES:
            raise ValueError(f"Invalid state: {state}")
        with self._locked():
            data = self.load()
            entry = data["player_rounds"].get(pr_key, {"key": pr_key, "state": "PENDING", "history": []})
            prev_state = entry.get("state")
            entry.update(updates)
            entry["updated_at"] = utc_now_iso()
            if state and state != prev_state:
                entry.setdefault("history", []).append(
                    {"at": entry["updated_at"], "from": prev_state, "to": state, "note": updates.get("note", "")}
                )
            data["player_rounds"][pr_key] = entry
            data["updated_at"] = utc_now_iso()
            atomic_write_json(self.manifest_path, data)
            return entry

    def export_csv(self, videos_csv: Path | None = None, rounds_csv: Path | None = None) -> None:
        data = self.load()
        if videos_csv:
            fields = [
                "video_key", "bv", "page", "team", "date", "state",
                "format_id", "height", "width", "duration_sec",
                "file_size_bytes", "part_size_bytes", "file_path", "error", "updated_at",
            ]
            atomic_write_csv(videos_csv, fields, list(data["videos"].values()))
        if rounds_csv:
            fields = [
                "key", "round_id", "date", "team", "player", "state",
                "participation", "observed_role", "map_name",
                "pov_coverage_sec", "hud_valid_sec", "error", "updated_at",
            ]
            atomic_write_csv(rounds_csv, fields, list(data["player_rounds"].values()))
