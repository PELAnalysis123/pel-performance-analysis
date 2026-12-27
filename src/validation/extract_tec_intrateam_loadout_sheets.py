#!/usr/bin/env python3
"""
Extract zoomed mid/late-game HUD contact sheets for all 4 TEC players (slots 0-3)
across R04-R11 (7 rounds where 33Svan played) to audit TEC intra-team armor & weapon allocation.
"""
import json
import os
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path("/home/antigravity/pel-performance-analysis")
OUT_DIR = ROOT / "evidence" / "deep_audit" / "tec_intrateam"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Map each round to ordered list of (timeline_json, raw_mp4, max_sec_optional)
# Note: max_sec avoids post-TEC-wipe spectator contamination if needed, though we also show team roster!
ROUND_SOURCES = {
    "R04": [
        ("data/intermediate/R04_TEC_20261215_TEC_P17_720p_timeline.json", "data/raw/20261215_TEC_P17_720p.mp4", 1600),
    ],
    "R05": [
        ("data/intermediate/R05_TEC_20261215_TEC_P18_720p_timeline.json", "data/raw/20261215_TEC_P18_720p.mp4", 1805),
        ("data/intermediate/R05_TEC_R05_TEC_P19_slice_timeline.json", "data/raw/R05_TEC_P19_slice.mp4", 260),
    ],
    "R06": [
        ("data/intermediate/R06_TEC_R06_TEC_P19_slice_timeline.json", "data/raw/R06_TEC_P19_slice.mp4", 695),
        ("data/intermediate/R06_TEC_R06_TEC_P20_slice_timeline.json", "data/raw/R06_TEC_P20_slice.mp4", 950),
    ],
    "R08": [
        ("data/intermediate/R08_TEC_R08_TEC_P14_timeline.json", "data/raw/R08_TEC_P14.mp4", 475),
        ("data/intermediate/R08_TEC_R08_TEC_P17_timeline.json", "data/raw/R08_TEC_P17.mp4", 820),
    ],
    "R09": [
        ("data/intermediate/R09_TEC_R09_TEC_P18_timeline.json", "data/raw/R09_TEC_P18.mp4", 1150),
    ],
    "R10": [
        ("data/intermediate/R10_TEC_R10_TEC_P19a_timeline.json", "data/raw/R10_TEC_P19a.mp4", 580),
        ("data/intermediate/R10_TEC_R10_TEC_P19b_timeline.json", "data/raw/R10_TEC_P19b.mp4", 570),
        ("data/intermediate/R10_TEC_R10_TEC_P20_timeline.json", "data/raw/R10_TEC_P20.mp4", 310),
    ],
    "R11": [
        ("data/intermediate/R11_TEC_R11_TEC_P20a_timeline.json", "data/raw/R11_TEC_P20a.mp4", 360),
        ("data/intermediate/R11_TEC_R11_TEC_P20b_timeline.json", "data/raw/R11_TEC_P20b.mp4", 240),
    ],
}


def extract_frame(mp4_path: Path, sec: float, tmp_jpg: Path) -> Image.Image:
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", f"{sec:.2f}", "-i", str(mp4_path),
        "-frames:v", "1", "-q:v", "2", str(tmp_jpg)
    ]
    subprocess.run(cmd, check=True)
    return Image.open(tmp_jpg).convert("RGB")


def make_panel(img: Image.Image, label: str) -> Image.Image:
    W, H = img.size
    # Top strip: left team roster + top-center clock (0..180px height, 0..760px width)
    top_roster = img.crop((0, 0, int(W * 0.28), int(H * 0.30)))
    top_clock = img.crop((int(W * 0.35), 0, int(W * 0.65), int(H * 0.12)))
    # Bottom HUD: player name + armor + weapons + stats (y=0.72H..1.0H, x=0.14W..0.88W)
    bot_hud = img.crop((int(W * 0.12), int(H * 0.72), int(W * 0.88), H))
    # Resize bottom HUD 1.35x for super crisp reading of helmet/vest/weapon/damage
    bh_w = int(bot_hud.width * 1.15)
    bh_h = int(bot_hud.height * 1.15)
    bot_hud = bot_hud.resize((bh_w, bh_h), Image.Resampling.LANCZOS)

    panel_w = max(bh_w, top_roster.width + top_clock.width + 20)
    header_h = 28
    top_h = max(top_roster.height, top_clock.height)
    panel_h = header_h + top_h + 6 + bh_h

    panel = Image.new("RGB", (panel_w, panel_h), (18, 22, 30))
    draw = ImageDraw.Draw(panel)
    draw.rectangle([0, 0, panel_w, header_h], fill=(32, 42, 58))
    draw.text((10, 6), label, fill=(255, 230, 120))
    panel.paste(top_roster, (0, header_h))
    panel.paste(top_clock, (top_roster.width + 12, header_h))
    panel.paste(bot_hud, (0, header_h + top_h + 6))
    return panel


def main():
    tmp_jpg = OUT_DIR / "_tmp_frame.jpg"
    for round_id, sources in ROUND_SOURCES.items():
        slot_frames = {0: [], 1: [], 2: [], 3: []}
        for tl_rel, mp4_rel, max_sec in sources:
            tl_path = ROOT / tl_rel
            mp4_path = ROOT / mp4_rel
            if not tl_path.exists() or not mp4_path.exists():
                print(f"[WARN] Missing {tl_rel} or {mp4_rel}")
                continue
            data = json.load(open(tl_path))
            for r in data:
                s = r.get("active_slot")
                if s not in (0, 1, 2, 3):
                    continue
                if r.get("map_open"):
                    continue
                vsec = float(r.get("video_sec", 0))
                if max_sec and vsec > max_sec:
                    continue
                # Prefer frames where that slot is alive (hp_pct > 0.1)
                hp_list = r.get("team_hp") or []
                alive = True
                if len(hp_list) == 4:
                    st = hp_list[s].get("status", "")
                    if st == "eliminated_or_hidden":
                        alive = False
                slot_frames[s].append((mp4_path, vsec, r.get("game_clock", ""), alive))

        rows = []
        for s in range(4):
            cands = [x for x in slot_frames[s] if x[3]] or slot_frames[s]
            if not cands:
                blank = Image.new("RGB", (1120, 460), (25, 25, 25))
                ImageDraw.Draw(blank).text((20, 20), f"{round_id} Slot {s}: NO POV OBSERVED", fill=(255, 100, 100))
                rows.append((blank, blank))
                continue
            # Pick 2 well-spaced frames: ~55% (mid-game) and ~88% (late steady-state)
            idx1 = int(len(cands) * 0.55)
            idx2 = min(len(cands) - 1, int(len(cands) * 0.88))
            if idx2 == idx1 and len(cands) > 1:
                idx1 = 0
                idx2 = len(cands) - 1
            picks = [cands[idx1], cands[idx2]]
            panels = []
            for tag, (mp4_path, vsec, clk, alive) in zip(["MID", "LATE"], picks):
                img = extract_frame(mp4_path, vsec, tmp_jpg)
                lbl = f"{round_id} | Slot {s} | {tag} | {mp4_path.name} @{vsec:.0f}s | clk={clk}"
                panels.append(make_panel(img, lbl))
            rows.append(tuple(panels))

        # Assemble 4x2 grid
        pw = max(p.width for row in rows for p in row)
        ph = max(p.height for row in rows for p in row)
        pad = 10
        canvas = Image.new("RGB", (pw * 2 + pad * 3, ph * 4 + pad * 5), (10, 12, 16))
        for r_idx, (p1, p2) in enumerate(rows):
            y = pad + r_idx * (ph + pad)
            canvas.paste(p1, (pad, y))
            canvas.paste(p2, (pad * 2 + pw, y))

        out_path = OUT_DIR / f"{round_id}_TEC_4players_loadout.jpg"
        canvas.save(out_path, quality=88)
        print(f"[OK] Saved {out_path} ({canvas.size[0]}x{canvas.size[1]})")

    if tmp_jpg.exists():
        tmp_jpg.unlink()


if __name__ == "__main__":
    main()
