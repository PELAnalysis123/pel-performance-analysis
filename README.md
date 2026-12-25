# PEL Competitive Performance Analysis

Reproducible quantitative case study and automated computer-vision video analysis pipeline for the **PEL 2026 刺激杯突围赛首轮** (2026-12-15 to 2026-12-16).

## Target Cohort

| Team | Player | Initial Role Classification |
|---|---|---|
| TEC | 33Svan | 架枪手 |
| JDG | Paraboy | 自由人 / 架枪职责 |
| 4AM | mingskr | 架枪手 |
| Tianba | 青稚 | 自由人 / 架枪职责 |

## Pipeline Architecture

1. **Stage 1 — Source Discovery (`src/acquisition/discover.py`)**: Queries Bilibili anthology metadata, verifies page titles/durations, and populates `manifests/source_index.json`.
2. **Stage 2 — Video Acquisition & Recovery (`src/acquisition/downloader.py`)**: Resumable `yt-dlp` downloader preserving `.part` files, file-locked recovery controller, exponential backoff, and `ffprobe` + decode verification.
3. **Stage 3 — Match Segmentation & Clock Alignment (`src/segmentation/`)**: Detects round boundaries and maps video timestamps to in-game clock.
4. **Stage 4 — Frame Extraction (`src/extraction/`)**: 1 FPS coarse scan + 4–10 FPS (or native FPS) local high-frequency extraction on candidate windows.
5. **Stage 5 — HUD & Player Recognition (`src/recognition/`)**: Per-team calibrated ROI extraction and template/OCR recognition for active POV, HP, ammo, cumulative damage, game clock, and teammate HP bars.
6. **Stage 6 — Candidate Detection (`src/detection/`)**: Detects ammo drops, damage increments, HP drops, knocks/elims, and teammate combat triggers.
7. **Stage 7 — Evidence Validation (`src/validation/`)**: Visual verification of every candidate with preserved evidence frames and false-positive audit logs.
8. **Stage 8 — Statistical Aggregation (`src/aggregation/`)**: Shooting-window, engagement, player-match, and tournament-level aggregation with missing-data transparency.
9. **Stage 9 — Visualization (`src/visualization/`)**: Interactive standalone HTML report and static charts.
