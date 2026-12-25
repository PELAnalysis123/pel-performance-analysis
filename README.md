# PEL Competitive Performance Analysis

Reproducible quantitative case study and automated computer-vision video analysis pipeline for the **PEL 2026 刺激杯突围赛首轮** (2026-12-15 to 2026-12-16, 8 eligible main-POV rounds: `R04–R06`, `R08–R12`).

## Target Cohort (Public 3-Player Comparison)

| Team | Player | Role Comparison Basis |
|---|---|---|
| **TEC** | **33Svan** | Target player — Traditional Overwatch (`架枪手`) |
| **4AM** | **mingskr** | Same-role peer — Traditional Overwatch (`架枪手`) |
| **JDG** | **Paraboy** | Upper-bound benchmark — Hybrid Lurker / Overwatch (`自由人/架枪职责`) |

## Verified 8-Round Summary (`R04–R06`, `R08–R12`)

> *Methodology discipline: R01–R03 & R07 excluded objectively (TEC broadcast public official OB rather than independent team POV); R12 33Svan recorded as `DNP` (substituted by `TEC·路飞`, never coded as 0); R08 mingskr damage recorded as missing (4AM streamed public feed, never coded as 0); Rondo (`R06`, `R12`) tracks `Life 1 + Life 2` respawns with dual-denominator KD sensitivity.*

| Team | Player | Played / DNP | Elims / Assists | KD (Match Deaths) | KD (Total Deaths incl. Rondo) | ADR (95% Bootstrap CI) | Median (IQR) | Avg Survival | DPM | Verified POV % |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|
| **JDG** | **Paraboy** | 8 / 0 | **24** / 5 | **4.00** | **3.00** | **503.9** (283.2–749.4) | 446.0 (268–665) | 21.47 min | **23.47** | 34.8% (2,569s) |
| **4AM** | **mingskr** | 8 / 0 *(7 dmg-obs)* | **10** / 3 | **1.43** | **1.25** | **327.9** (113.4–600.7) | 276.0 (63–452) | 17.53 min | **18.10** | 24.5% (1,604s) |
| **TEC** | **33Svan** | 7 / **1** | **3** / 1 | **0.43** | **0.38** | **131.1** (65.4–207.3) | 82.0 (76–186) | 18.90 min | **6.94** | 15.2% (1,055s) |

*Common-7-Round Sensitivity (`R04–R06`, `R08–R11`, excluding R12): Paraboy ADR `558.0` (CI `324.6–801.1`), mingskr `326.8`, 33Svan `131.1`.*

## Key Artifacts in This Repository

- **Interactive Standalone HTML Report (with embedded clickable high-res evidence frames)**:
  - [`reports/PEL_Public_3Players_Interactive_Report.html`](reports/PEL_Public_3Players_Interactive_Report.html)
- **Structured Datasets (CSV)**:
  - [`data/processed/public_3players/tournament_summary_3players.csv`](data/processed/public_3players/tournament_summary_3players.csv)
  - [`data/processed/public_3players/tournament_summary_common7_3players.csv`](data/processed/public_3players/tournament_summary_common7_3players.csv)
  - [`data/processed/public_3players/all_rounds_player_match_3players.csv`](data/processed/public_3players/all_rounds_player_match_3players.csv)
  - [`data/processed/public_3players/all_rounds_shooting_windows_3players.csv`](data/processed/public_3players/all_rounds_shooting_windows_3players.csv)
  - [`data/processed/public_3players/all_rounds_validated_events_3players.csv`](data/processed/public_3players/all_rounds_validated_events_3players.csv)

## Pipeline Architecture (Reusable for Future PEL Matches)

1. **Stage 1 — Source Discovery (`src/acquisition/discover.py`)**: Indexes Bilibili anthology pages, durations, and resolutions into `manifests/source_index.json`.
2. **Stage 2 — Video Acquisition & Remote Slicing (`src/acquisition/downloader.py`, `remote_probe.py`, `two_tier_planner.py`)**: Multi-connection `aria2c` + mirror URLs with `.part` resume, HTTP-Range remote frame probing, and on-demand lossless 720p segment slicing (`ffmpeg -c copy`).
3. **Stage 3–5 — Segmentation & HUD Recognition (`src/recognition/hud_layout.py`, `hud_parser.py`, `src/pipeline_scan.py`)**: 1 FPS coarse scan tracking active POV slot, 4-player HP bars, game clock, and ammo/damage ROI diffs across PEL broadcast layouts.
4. **Stage 6–7 — Candidate Detection & Visual Evidence Validation (`src/detection/candidate_detector.py`, `src/validation/evidence_builder.py`)**: Emits ammo/damage/HP/B4 teammate-trigger candidates and stitches zoomed HUD contact sheets for visual auditing.
5. **Stage 8–9 — Multi-Round Aggregation & Interactive Report (`src/aggregation/build_multi_round_report.py`)**: Computes Bootstrap 95% CIs, Rondo dual-denominator KD sensitivity, coverage normalization, and standalone interactive HTML reports.

## Running Tests

```bash
pip install -r requirements.txt
PYTHONPATH=. pytest -q tests/
```

*Note: No copyrighted full match recordings are redistributed in this repository; all evidence is anchored to public Bilibili BV/page timestamps and derivative HUD statistics.*
