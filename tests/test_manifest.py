"""Unit tests for PipelineManifest state transitions and atomic persistence."""

from pathlib import Path
import pytest
from src.manifest import PipelineManifest


def test_manifest_upsert_and_csv_export(tmp_path: Path) -> None:
    mf = PipelineManifest(tmp_path / "manifest.json")
    entry = mf.upsert_video("20261215_TEC_P17", {"state": "DOWNLOADING", "bv": "BV1pUUTzYEUf", "page": 17})
    assert entry["state"] == "DOWNLOADING"
    assert len(entry["history"]) == 1

    entry2 = mf.upsert_video("20261215_TEC_P17", {"state": "DOWNLOADED", "file_size_bytes": 12345})
    assert entry2["state"] == "DOWNLOADED"
    assert len(entry2["history"]) == 2

    csv_path = tmp_path / "videos.csv"
    mf.export_csv(videos_csv=csv_path)
    text = csv_path.read_text(encoding="utf-8")
    assert "20261215_TEC_P17" in text
    assert "DOWNLOADED" in text


def test_manifest_rejects_invalid_state(tmp_path: Path) -> None:
    mf = PipelineManifest(tmp_path / "manifest.json")
    with pytest.raises(ValueError):
        mf.upsert_video("bad_key", {"state": "INVALID_STATE"})
