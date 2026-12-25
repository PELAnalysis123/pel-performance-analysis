"""Stage 8 & 9 — R04 Statistical Aggregation, Dataset Export & Interactive HTML Report (v2).

Upgrades:
  - Embedded base64 visual evidence thumbnails + click-to-zoom Lightbox in standalone HTML.
  - Moves Stage-7 machine-audit / false-positive log into a collapsible Methodology & QA Appendix.
  - Adds Survival Time, Deaths, single-match KD, DPM (Damage/Min), Team Rank, and Rondo life_stage schema.
  - Adds structured Zero-Damage / Low-Engagement Attribution comparison (33Svan vs mingskr).
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from typing import Any

import cv2

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.manifest import PipelineManifest, atomic_write_csv, utc_now_iso

PROCESSED_DIR = ROOT_DIR / "data" / "processed"
REPORTS_DIR = ROOT_DIR / "reports"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def encode_image_b64(rel_path: str, max_width: int = 1100, quality: int = 76) -> str:
    """Resize and base64-encode an evidence JPEG for self-contained HTML embedding."""
    full = ROOT_DIR / rel_path
    if not full.exists():
        return ""
    img = cv2.imread(str(full))
    if img is None:
        return ""
    h, w = img.shape[:2]
    if w > max_width:
        scale = max_width / w
        img = cv2.resize(img, (max_width, int(h * scale)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def build_r04_datasets() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    player_match = [
        {
            "round_id": "R04",
            "date": "2026-12-15",
            "map": "Erangel (海岛)",
            "is_rondo_respawn_map": False,
            "team": "TEC",
            "player": "33Svan",
            "initial_role": "架枪手",
            "observed_role": "frontline_overwatch",
            "participation": "PLAYED",
            "source_bv_pages": "BV1pUUTzYEUf P17",
            "life_stages_observed": "Life 1",
            "post_respawn_loot_disadvantage": False,
            "verified_hud_elims": 0,
            "verified_hud_assists": 0,
            "verified_hud_deaths": 1,
            "match_kd_display": "0.00 (0/1)",
            "verified_hud_damage": 0,
            "survival_time_sec": 1165,
            "survival_time_str": "19:25",
            "dpm": 0.0,
            "team_rank_est": "11-12 (19:25 团灭)",
            "first_knock_clock": "19:16",
            "first_elim_clock": "19:25",
            "final_elim_clock": "19:25",
            "is_team_first_knock": False,
            "team_first_knock_player": "TEC·King (16:07)",
            "decoded_sec": 1530.0,
            "hud_valid_sec_in_match": 1005.0,
            "target_pov_sec_verified": 131.0,
            "pov_coverage_pct": 13.0,
            "pov_switches": 68,
            "zero_dmg_attribution": "低POV覆盖(13%)+近战反应失误(19:14-19:16三级套DBS守楼梯未开枪被击倒)",
            "notes": "Knocked at 19:16 in 1v1 stairwell DBS defense (14/40 ammo, Lv3 vest/helm) with 0 damage dealt; 5s post-elim TT POV excluded.",
        },
        {
            "round_id": "R04",
            "date": "2026-12-15",
            "map": "Erangel (海岛)",
            "is_rondo_respawn_map": False,
            "team": "4AM",
            "player": "mingskr",
            "initial_role": "架枪手",
            "observed_role": "frontline_overwatch",
            "participation": "PLAYED",
            "source_bv_pages": "BV1pUUTzYEUf P47",
            "life_stages_observed": "Life 1",
            "post_respawn_loot_disadvantage": False,
            "verified_hud_elims": 0,
            "verified_hud_assists": 0,
            "verified_hud_deaths": 1,
            "match_kd_display": "0.00 (0/1)",
            "verified_hud_damage": 0,
            "survival_time_sec": 764,
            "survival_time_str": "12:44",
            "dpm": 0.0,
            "team_rank_est": "15 (12:44 团灭)",
            "first_knock_clock": "12:40",
            "first_elim_clock": "12:44",
            "final_elim_clock": "12:44",
            "is_team_first_knock": False,
            "team_first_knock_player": "4AM·神森森_/ren (<12:38)",
            "decoded_sec": 1430.0,
            "hud_valid_sec_in_match": 766.0,
            "target_pov_sec_verified": 360.0,
            "pov_coverage_pct": 47.0,
            "pov_switches": 34,
            "zero_dmg_attribution": "队伍前期减员崩盘+野外交叉火力残局(12:38-12:40石块掩体开火2发未中即倒)",
            "notes": "Fired M416 (37->35) from rock cover at 12:38-12:40 with 0 damage before knocked by MJB·Sea; post-wipe MJB·Sea (293 dmg) excluded.",
        },
        {
            "round_id": "R04",
            "date": "2026-12-15",
            "map": "Erangel (海岛)",
            "is_rondo_respawn_map": False,
            "team": "Tianba",
            "player": "青稚",
            "initial_role": "自由人/架枪职责",
            "observed_role": "flank_lurker",
            "participation": "PLAYED",
            "source_bv_pages": "BV1pUUTzYEUf P07",
            "life_stages_observed": "Life 1",
            "post_respawn_loot_disadvantage": False,
            "verified_hud_elims": 1,
            "verified_hud_assists": 3,
            "verified_hud_deaths": 1,
            "match_kd_display": "1.00 (1/1)",
            "verified_hud_damage": 386,
            "survival_time_sec": 1275,
            "survival_time_str": "21:15+",
            "dpm": 18.16,
            "team_rank_est": "7 (21:15 附近团灭)",
            "first_knock_clock": "21:06",
            "first_elim_clock": "21:15+",
            "final_elim_clock": "21:15+",
            "is_team_first_knock": False,
            "team_first_knock_player": "Tianba·Eagle_ (13:00)",
            "decoded_sec": 1325.0,
            "hud_valid_sec_in_match": 1194.0,
            "target_pov_sec_verified": 901.0,
            "pov_coverage_pct": 75.5,
            "pov_switches": 23,
            "zero_dmg_attribution": "N/A (持续有效输出：8倍连狙+步枪，3助攻)",
            "notes": "Highest POV coverage (75.5%); sustained 8x DMR + AR output; immediate <1s support when Eagle_ knocked at 13:00; pinned by Molotov at 21:04-21:06.",
        },
        {
            "round_id": "R04",
            "date": "2026-12-15",
            "map": "Erangel (海岛)",
            "is_rondo_respawn_map": False,
            "team": "JDG",
            "player": "Paraboy",
            "initial_role": "自由人/架枪职责",
            "observed_role": "flank_lurker",
            "participation": "PLAYED",
            "source_bv_pages": "BV1pUUTzYEUf P27+P28",
            "life_stages_observed": "Life 1",
            "post_respawn_loot_disadvantage": False,
            "verified_hud_elims": 5,
            "verified_hud_assists": 2,
            "verified_hud_deaths": 0,
            "match_kd_display": "未阵亡 (5/0)",
            "verified_hud_damage": 927,
            "survival_time_sec": 1545,
            "survival_time_str": "25:45 (吃鸡)",
            "dpm": 36.0,
            "team_rank_est": "#1 (吃鸡)",
            "first_knock_clock": "",
            "first_elim_clock": "",
            "final_elim_clock": "",
            "is_team_first_knock": False,
            "team_first_knock_player": "None (存活吃鸡)",
            "decoded_sec": 1585.0,
            "hud_valid_sec_in_match": 1007.0,
            "target_pov_sec_verified": 457.0,
            "pov_coverage_pct": 45.4,
            "pov_switches": 120,
            "zero_dmg_attribution": "N/A (全场最高输出与击杀转化)",
            "notes": "JDG won R04; steady DMR+AR ramp (47->132->326->390->600->679->779->878->927).",
        },
    ]

    shooting_windows = [
        {
            "window_id": "R04_TEC_SW01",
            "round_id": "R04",
            "life_stage": "Life 1",
            "team": "TEC",
            "player": "33Svan",
            "source": "BV1pUUTzYEUf P17",
            "video_start_sec": 1417.0,
            "video_end_sec": 1420.0,
            "game_clock": "19:14-19:16",
            "weapon_class": "smg_shotgun",
            "weapon_name": "DBS",
            "scope": "腰射",
            "distance_band": "<30m",
            "target_type": "live_enemy",
            "ammo_before": 14,
            "ammo_after": 14,
            "bullets_spent": 0,
            "dmg_before": 0,
            "dmg_after": 0,
            "dmg_delta": 0,
            "dmg_per_bullet": None,
            "caused_knock_or_elim": False,
            "player_knocked_in_window": True,
            "evidence_path": "evidence/R04/TEC/R04_TEC_HIGHFPS_1914_1917_DBS_fight.jpg",
            "context": "满血三级套持 DBS 预架二楼楼梯口，被 Tianba·Aching 上楼先手打至 77 血并击倒，期间未打出一发有效射击（弹药保持 14/40，伤害 0）。",
        },
        {
            "window_id": "R04_4AM_SW01",
            "round_id": "R04",
            "life_stage": "Life 1",
            "team": "4AM",
            "player": "mingskr",
            "source": "BV1pUUTzYEUf P47",
            "video_start_sec": 1130.0,
            "video_end_sec": 1132.5,
            "game_clock": "12:38-12:40",
            "weapon_class": "ar_auto",
            "weapon_name": "M416",
            "scope": "红点",
            "distance_band": "30-100m",
            "target_type": "live_enemy",
            "ammo_before": 37,
            "ammo_after": 35,
            "bullets_spent": 2,
            "dmg_before": 0,
            "dmg_after": 0,
            "dmg_delta": 0,
            "dmg_per_bullet": 0.0,
            "caused_knock_or_elim": False,
            "player_knocked_in_window": True,
            "evidence_path": "evidence/R04/4AM/R04_4AM_005_TARGET_KNOCKED_t1132.jpg",
            "context": "4AM 已先减员两人，mingskr 在野外石块掩体探头对马家班·WuGod 开火 2 发未命中，随即被侧翼马家班·Sea 交叉火力秒倒。",
        },
        {
            "window_id": "R04_Tianba_SW01",
            "round_id": "R04",
            "life_stage": "Life 1",
            "team": "Tianba",
            "player": "青稚",
            "source": "BV1pUUTzYEUf P07",
            "video_start_sec": 1251.0,
            "video_end_sec": 1255.5,
            "game_clock": "12:58-13:03",
            "weapon_class": "dmr",
            "weapon_name": "MK12/Mini14",
            "scope": "8x",
            "distance_band": ">100m",
            "target_type": "live_enemy",
            "ammo_before": 20,
            "ammo_after": 6,
            "bullets_spent": 14,
            "dmg_before": 224,
            "dmg_after": 228,
            "dmg_delta": 4,
            "dmg_per_bullet": 0.29,
            "caused_knock_or_elim": False,
            "player_knocked_in_window": False,
            "evidence_path": "evidence/R04/Tianba/R04_Tianba_006_TEAMMATE_COMBAT_TRIGGER_t1253.jpg",
            "context": "【B4 队友倒地触发窗】队友 Eagle_ 13:00 被 NV 击倒，青稚 1 秒内房顶 8 倍连狙开火支援，贡献 +4 补伤与 +1 助攻。",
        },
        {
            "window_id": "R04_Tianba_SW02",
            "round_id": "R04",
            "life_stage": "Life 1",
            "team": "Tianba",
            "player": "青稚",
            "source": "BV1pUUTzYEUf P07",
            "video_start_sec": 1493.0,
            "video_end_sec": 1553.0,
            "game_clock": "17:00-18:00",
            "weapon_class": "ar_auto",
            "weapon_name": "M416",
            "scope": "未知",
            "distance_band": "30-100m",
            "target_type": "live_enemy",
            "ammo_before": 41,
            "ammo_after": 27,
            "bullets_spent": 14,
            "dmg_before": 253,
            "dmg_after": 376,
            "dmg_delta": 123,
            "dmg_per_bullet": 8.79,
            "caused_knock_or_elim": False,
            "player_knocked_in_window": False,
            "evidence_path": "evidence/R04/progression/R04_Tianba_Qingzhi_damage_progression.jpg",
            "context": "5–6 圈转移期步枪中距离有效爆发（+123 伤害，+1 助攻），伤害演进图全程核实。",
        },
        {
            "window_id": "R04_JDG_SW01",
            "round_id": "R04",
            "life_stage": "Life 1",
            "team": "JDG",
            "player": "Paraboy",
            "source": "BV1pUUTzYEUf P28",
            "video_start_sec": 324.0,
            "video_end_sec": 327.0,
            "game_clock": "19:08-19:11",
            "weapon_class": "dmr",
            "weapon_name": "MK12/Mini14",
            "scope": "4x",
            "distance_band": ">100m",
            "target_type": "live_enemy",
            "ammo_before": 14,
            "ammo_after": 8,
            "bullets_spent": 6,
            "dmg_before": 132,
            "dmg_after": 132,
            "dmg_delta": 0,
            "dmg_per_bullet": 0.0,
            "caused_knock_or_elim": False,
            "player_knocked_in_window": False,
            "evidence_path": "evidence/R04/JDG_P28/R04_JDG_DIFF_003_HUD_ROI_CHANGE_t0326.jpg",
            "context": "麦田远距离 4 倍连狙追枪移动靶 6 发，未造成有效伤害（132→132）。",
        },
        {
            "window_id": "R04_JDG_SW02",
            "round_id": "R04",
            "life_stage": "Life 1",
            "team": "JDG",
            "player": "Paraboy",
            "source": "BV1pUUTzYEUf P28",
            "video_start_sec": 505.0,
            "video_end_sec": 507.0,
            "game_clock": "22:08-22:10",
            "weapon_class": "dmr",
            "weapon_name": "MK12/Mini14",
            "scope": "4x",
            "distance_band": ">100m",
            "target_type": "live_enemy",
            "ammo_before": 12,
            "ammo_after": 10,
            "bullets_spent": 2,
            "dmg_before": 512,
            "dmg_after": 600,
            "dmg_delta": 88,
            "dmg_per_bullet": 44.0,
            "caused_knock_or_elim": True,
            "player_knocked_in_window": False,
            "evidence_path": "evidence/R04/JDG_P28/R04_JDG_DIFF_004_HUD_ROI_CHANGE_t0507.jpg",
            "context": "房区窗口 4 倍连狙极高效两发点杀（+88 伤害，单发 44.0，直接转化 +1 淘汰）。",
        },
        {
            "window_id": "R04_JDG_SW03",
            "round_id": "R04",
            "life_stage": "Life 1",
            "team": "JDG",
            "player": "Paraboy",
            "source": "BV1pUUTzYEUf P28",
            "video_start_sec": 514.0,
            "video_end_sec": 517.0,
            "game_clock": "22:17-22:20",
            "weapon_class": "dmr",
            "weapon_name": "MK12/Mini14",
            "scope": "4x",
            "distance_band": ">100m",
            "target_type": "smoke_or_cover_suppression",
            "ammo_before": 8,
            "ammo_after": 7,
            "bullets_spent": 1,
            "dmg_before": 600,
            "dmg_after": 600,
            "dmg_delta": 0,
            "dmg_per_bullet": 0.0,
            "caused_knock_or_elim": False,
            "player_knocked_in_window": False,
            "evidence_path": "evidence/R04/JDG_P28/R04_JDG_DIFF_005_HUD_ROI_CHANGE_t0516.jpg",
            "context": "朝掩体与烟雾方向单发试探压制射击（不计入对活体空枪惩罚），随后换弹。",
        },
        {
            "window_id": "R04_JDG_SW04",
            "round_id": "R04",
            "life_stage": "Life 1",
            "team": "JDG",
            "player": "Paraboy",
            "source": "BV1pUUTzYEUf P28",
            "video_start_sec": 627.0,
            "video_end_sec": 632.0,
            "game_clock": "24:10-24:15",
            "weapon_class": "ar_auto",
            "weapon_name": "Beryl/AR",
            "scope": "红点",
            "distance_band": "30-100m",
            "target_type": "live_enemy",
            "ammo_before": 30,
            "ammo_after": 10,
            "bullets_spent": 20,
            "dmg_before": 721,
            "dmg_after": 876,
            "dmg_delta": 155,
            "dmg_per_bullet": 7.75,
            "caused_knock_or_elim": True,
            "player_knocked_in_window": False,
            "evidence_path": "evidence/R04/JDG_P28/R04_JDG_DIFF_006_HUD_ROI_CHANGE_t0629.jpg",
            "context": "8 圈麦田决赛正面扫射 Crab：20 发打 +155 伤害并收获 +1 淘汰（自身吃反击降至 61 HP）。",
        },
    ]

    validated_events = [
        {"candidate_id": "R04_TEC_001", "team": "TEC", "player": "33Svan", "clock": "16:06", "event_type": "TEAMMATE_COMBAT_TRIGGER", "verdict": "FALSE_POSITIVE", "reason": "OB 自由视角切镜 1 帧伪影，实际视角为白小纯（King 被 KSG 击倒）。"},
        {"candidate_id": "R04_TEC_DIFF_015", "team": "TEC", "player": "33Svan", "clock": "19:06", "event_type": "HUD_ROI_CHANGE", "verdict": "FALSE_POSITIVE", "reason": "粉色时装移动穿过半透明 HUD 导致像素差分，弹药 (14/40) 与伤害 (0) 未变。"},
        {"candidate_id": "R04_TEC_002", "team": "TEC", "player": "33Svan", "clock": "19:16", "event_type": "TARGET_KNOCKED", "verdict": "CONFIRMED", "reason": "守楼梯被 Tianba·Aching 击倒，DBS 维持 14/40 且伤害为 0。"},
        {"candidate_id": "R04_4AM_005", "team": "4AM", "player": "mingskr", "clock": "12:40", "event_type": "TARGET_KNOCKED", "verdict": "CONFIRMED", "reason": "掩体对枪开火 2 发 (0 伤) 后被马家班·Sea 击倒。"},
        {"candidate_id": "R04_4AM_006", "team": "4AM", "player": "mingskr", "clock": "13:20", "event_type": "TARGET_HP_DROP", "verdict": "FALSE_POSITIVE", "reason": "4AM 团灭后 OB 切至同槽位对手马家班·Sea (293 伤害)，已严格剔除。"},
        {"candidate_id": "R04_Tianba_006", "team": "Tianba", "player": "青稚", "clock": "13:01", "event_type": "TEAMMATE_COMBAT_TRIGGER", "verdict": "CONFIRMED", "reason": "B4 immediate_fire_or_suppression (<1s)：Eagle_ 倒地后立即 8 倍连狙支援 (+4 伤/+1 助攻)。"},
        {"candidate_id": "R04_Tianba_012", "team": "Tianba", "player": "青稚", "clock": "21:04", "event_type": "TEAMMATE_COMBAT_TRIGGER", "verdict": "CONFIRMED", "reason": "B4 pinned_by_own_threat：室内吃燃烧瓶被困，21:06 倒地前累计 386 伤 / 1 淘汰 / 3 助攻。"},
        {"candidate_id": "R04_JDG_DIFF_003", "team": "JDG", "player": "Paraboy", "clock": "19:10", "event_type": "SHOOTING_WINDOW", "verdict": "CONFIRMED", "reason": "4 倍连狙远距离 6 发零伤窗口 (132→132)。"},
        {"candidate_id": "R04_JDG_DIFF_004", "team": "JDG", "player": "Paraboy", "clock": "22:10", "event_type": "SHOOTING_WINDOW", "verdict": "CONFIRMED", "reason": "4 倍连狙 2 发打 +88 伤并直接淘汰。"},
        {"candidate_id": "R04_JDG_DIFF_005", "team": "JDG", "player": "Paraboy", "clock": "22:20", "event_type": "SHOOTING_WINDOW", "verdict": "CONFIRMED", "reason": "4 倍连狙 1 发对掩体/烟雾压制试探射击 (600→600)。"},
        {"candidate_id": "R04_JDG_DIFF_006", "team": "JDG", "player": "Paraboy", "clock": "24:13", "event_type": "SHOOTING_WINDOW", "verdict": "CONFIRMED", "reason": "8 圈步枪 20 发打 +155 伤并直接淘汰。"},
    ]

    return player_match, shooting_windows, validated_events


def write_interactive_html(pm: list[dict], sw: list[dict], ve: list[dict]) -> str:
    # Attach base64 evidence thumbnails to each shooting window
    sw_with_img = []
    for w in sw:
        item = dict(w)
        item["img_b64"] = encode_image_b64(w["evidence_path"], max_width=1150, quality=75)
        sw_with_img.append(item)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>PEL 2026 R04 — Interactive Quantitative Case Study</title>
<style>
  :root {{ --bg:#0f172a; --card:#1e293b; --muted:#94a3b8; --text:#f8fafc; --accent:#38bdf8; --good:#22c55e; --warn:#f59e0b; --bad:#ef4444; --border:#334155; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.55; }}
  .wrap {{ max-width:1240px; margin:0 auto; padding:24px; }}
  h1 {{ font-size:1.55rem; margin:0 0 6px; }}
  .sub {{ color:var(--muted); font-size:0.9rem; margin-bottom:18px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:14px; margin-bottom:20px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; }}
  .kpi-name {{ color:var(--muted); font-size:0.78rem; text-transform:uppercase; letter-spacing:0.03em; }}
  .kpi-val {{ font-size:1.65rem; font-weight:700; margin:4px 0; }}
  .kpi-sub {{ font-size:0.82rem; color:var(--muted); }}
  .controls {{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:16px; }}
  button {{ background:#0b1220; color:var(--text); border:1px solid var(--border); padding:7px 14px; border-radius:8px; cursor:pointer; font-size:0.86rem; }}
  button.active {{ background:var(--accent); color:#0f172a; font-weight:600; border-color:var(--accent); }}
  .bars {{ display:flex; flex-direction:column; gap:10px; }}
  .bar-row {{ display:grid; grid-template-columns:125px 1fr 72px; align-items:center; gap:10px; font-size:0.88rem; }}
  .bar-track {{ background:#0b1220; height:20px; border-radius:6px; overflow:hidden; border:1px solid var(--border); }}
  .bar-fill {{ height:100%; border-radius:6px; }}
  table {{ width:100%; border-collapse:collapse; font-size:0.84rem; }}
  th, td {{ padding:9px 8px; border-bottom:1px solid var(--border); text-align:left; vertical-align:top; }}
  th {{ color:var(--muted); font-weight:600; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:0.74rem; font-weight:600; white-space:nowrap; }}
  .b-ok {{ background:rgba(34,197,94,0.18); color:#4ade80; }}
  .b-fp {{ background:rgba(239,68,68,0.18); color:#f87171; }}
  .b-warn {{ background:rgba(245,158,11,0.18); color:#fbbf24; }}
  .section-title {{ font-size:1.05rem; margin:0 0 12px; border-left:3px solid var(--accent); padding-left:10px; }}
  .ev-thumb {{ width:210px; border-radius:6px; border:1px solid var(--border); cursor:zoom-in; display:block; margin-top:6px; transition:transform 0.15s; }}
  .ev-thumb:hover {{ transform:scale(1.03); border-color:var(--accent); }}
  .attr-box {{ background:#0b1220; border:1px solid var(--border); border-radius:8px; padding:12px 14px; font-size:0.86rem; }}
  details {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px 16px; margin-top:20px; }}
  summary {{ cursor:pointer; font-weight:600; color:var(--muted); }}
  summary:hover {{ color:var(--text); }}
  /* Lightbox modal */
  .modal {{ display:none; position:fixed; inset:0; background:rgba(2,6,23,0.92); z-index:999; align-items:center; justify-content:center; flex-direction:column; padding:20px; }}
  .modal.open {{ display:flex; }}
  .modal img {{ max-width:96vw; max-height:84vh; border-radius:8px; border:1px solid var(--border); }}
  .modal-cap {{ color:#e2e8f0; margin-top:10px; font-size:0.9rem; max-width:90vw; text-align:center; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>PEL 2026 刺激杯突围赛首轮 · Day 1 R04（海岛）定量案例研究报告</h1>
  <div class="sub">数据来源：Bilibili 720p 原始主队流（BV1pUUTzYEUf P07/P17/P27/P28/P47） · 点击任意证据缩略图可高清放大核验</div>

  <div class="controls" id="playerFilters">
    <button class="active" data-player="ALL">全部 4 名选手</button>
    <button data-player="33Svan">TEC · 33Svan</button>
    <button data-player="mingskr">4AM · mingskr</button>
    <button data-player="青稚">Tianba · 青稚</button>
    <button data-player="Paraboy">JDG · Paraboy</button>
  </div>

  <div class="grid" id="kpiGrid"></div>

  <div class="card" style="margin-bottom:18px;">
    <div class="section-title">A 层基础结果 + D 层覆盖率总览（含 KD、生存时间、DPM 与生命阶段）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>选手</th><th>实测职责</th><th>生命阶段</th><th>淘汰/助攻/阵亡</th><th>单局 KD</th><th>伤害</th><th>生存时间</th><th>DPM</th><th>队伍排名</th><th>核实 POV</th></tr>
        </thead>
        <tbody id="pmBody"></tbody>
      </table>
    </div>
  </div>

  <div class="grid" style="grid-template-columns:1fr 1fr;">
    <div class="card"><div class="section-title">局内伤害对比（HUD Ground Truth）</div><div class="bars" id="dmgBars"></div></div>
    <div class="card"><div class="section-title">D 层观察覆盖率对比（POV 占局内有效 HUD）</div><div class="bars" id="covBars"></div></div>
  </div>

  <div class="card" style="margin-bottom:18px;">
    <div class="section-title">无输出归因对照：为什么 R04 暂时不能仅凭单局“证明 33Svan 弱”？</div>
    <div class="grid" style="grid-template-columns:1fr 1fr; margin-bottom:0;">
      <div class="attr-box">
        <b style="color:#ef4444;">TEC · 33Svan（0 伤害 / 生存 19:25 / POV 13.0%）</b><br/>
        • <b>可证实问题</b>：19:14–19:16 满血三级套持 DBS 预架二楼楼梯口，面对 Tianba·Aching 单人上楼突破未打出一发有效射击即倒地——属于明确可证的<b>近战反应与开火时机失误</b>。<br/>
        • <b>不可证实区间</b>：07:00–16:00 期间导播仅给 13% 镜头，前中期转移是否存在未拍到的压制射击无法证伪，须待 R05–R12 多局检验其是否反复出现。
      </div>
      <div class="attr-box">
        <b style="color:#f59e0b;">4AM · mingskr（0 伤害 / 生存 12:44 / POV 47.0%）</b><br/>
        • <b>重要对照组意义</b>：同为传统架枪手的 mingskr 本局同样为 0 伤害，但语境不同——4AM 前期已减员两人，mingskr 在 12:38–12:40 石块掩体开火 2 发即遭马家班交叉火力秒倒。<br/>
        • <b>结论边界</b>：R04 显示“自由人连狙位（青稚 386 / Paraboy 927）”与“正面架枪位（33Svan 0 / mingskr 0）”存在显著结构性差异，单局不可直接外推为个人长期实力定论。
      </div>
    </div>
  </div>

  <div class="card" style="margin-bottom:18px;">
    <div class="section-title">已视觉复核射击窗口与带图情景证据（点击图片高清放大）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>窗口ID</th><th>选手</th><th>时钟</th><th>武器 / 距离 / 目标</th><th>弹药 → 伤害Δ</th><th>结果</th><th>情景说明与高清证据帧</th></tr>
        </thead>
        <tbody id="swBody"></tbody>
      </table>
    </div>
  </div>

  <details>
    <summary>方法学附录：Stage 7 CV 管道候选审计日志（含 3 条被拦截的机器误检记录，点击展开）</summary>
    <div style="margin-top:12px; overflow-x:auto;">
      <table>
        <thead>
          <tr><th>候选ID</th><th>选手</th><th>时钟</th><th>类型</th><th>复核结论</th><th>审计依据</th></tr>
        </thead>
        <tbody id="veBody"></tbody>
      </table>
    </div>
  </details>
</div>

<div class="modal" id="lightbox" onclick="this.classList.remove('open')">
  <img id="lbImg" src="" alt="evidence" />
  <div class="modal-cap" id="lbCap"></div>
</div>

<script>
const PM = {json.dumps(pm, ensure_ascii=False)};
const SW = {json.dumps(sw_with_img, ensure_ascii=False)};
const VE = {json.dumps(ve, ensure_ascii=False)};
const COLORS = {{ "33Svan":"#ef4444", "mingskr":"#f59e0b", "青稚":"#38bdf8", "Paraboy":"#22c55e" }};
let activePlayer = "ALL";

function openLightbox(src, cap) {{
  document.getElementById("lbImg").src = src;
  document.getElementById("lbCap").textContent = cap;
  document.getElementById("lightbox").classList.add("open");
}}

function render() {{
  const pmRows = activePlayer === "ALL" ? PM : PM.filter(r => r.player === activePlayer);
  const swRows = activePlayer === "ALL" ? SW : SW.filter(r => r.player === activePlayer);
  const veRows = activePlayer === "ALL" ? VE : VE.filter(r => r.player === activePlayer);

  document.getElementById("kpiGrid").innerHTML = pmRows.map(r => `
    <div class="card">
      <div class="kpi-name">${{r.team}} · ${{r.player}} (${{r.observed_role}})</div>
      <div class="kpi-val" style="color:${{COLORS[r.player]}}">${{r.verified_hud_damage}} <span style="font-size:0.86rem;color:#94a3b8;">伤害 · DPM ${{r.dpm.toFixed(1)}}</span></div>
      <div class="kpi-sub">KD ${{r.match_kd_display}} · 助攻 ${{r.verified_hud_assists}} · 生存 ${{r.survival_time_str}} · POV ${{r.pov_coverage_pct}}%</div>
    </div>`).join("");

  document.getElementById("pmBody").innerHTML = pmRows.map(r => `
    <tr>
      <td><b>${{r.team}}·${{r.player}}</b></td>
      <td><code>${{r.observed_role}}</code></td>
      <td>${{r.life_stages_observed}}</td>
      <td>${{r.verified_hud_elims}} / ${{r.verified_hud_assists}} / ${{r.verified_hud_deaths}}</td>
      <td><b>${{r.match_kd_display}}</b></td>
      <td><b style="color:${{COLORS[r.player]}}">${{r.verified_hud_damage}}</b></td>
      <td>${{r.survival_time_str}}</td>
      <td>${{r.dpm.toFixed(1)}}</td>
      <td>${{r.team_rank_est}}</td>
      <td>${{r.target_pov_sec_verified}}s (${{r.pov_coverage_pct}}%)</td>
    </tr>`).join("");

  document.getElementById("dmgBars").innerHTML = PM.map(r => `
    <div class="bar-row"><div>${{r.team}}·${{r.player}}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${{Math.max(2,r.verified_hud_damage/9.5)}}%;background:${{COLORS[r.player]}};"></div></div>
    <div><b>${{r.verified_hud_damage}}</b></div></div>`).join("");

  document.getElementById("covBars").innerHTML = PM.map(r => `
    <div class="bar-row"><div>${{r.team}}·${{r.player}}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${{r.pov_coverage_pct}}%;background:${{COLORS[r.player]}};"></div></div>
    <div><b>${{r.pov_coverage_pct}}%</b></div></div>`).join("");

  document.getElementById("swBody").innerHTML = swRows.map((w, idx) => `
    <tr>
      <td><code>${{w.window_id}}</code><br/><span style="color:#94a3b8;font-size:0.75rem;">${{w.life_stage}}</span></td>
      <td><b>${{w.player}}</b></td>
      <td>${{w.game_clock}}</td>
      <td>${{w.weapon_name}} (${{w.scope}})<br/><span style="color:#94a3b8;font-size:0.76rem;">${{w.distance_band}} · ${{w.target_type}}</span></td>
      <td>${{w.ammo_before}}→${{w.ammo_after}} (-${{w.bullets_spent}})<br/><b>+${{w.dmg_delta}}</b> (${{w.dmg_per_bullet===null?"N/A":w.dmg_per_bullet.toFixed(1)+"/发"}})</td>
      <td>${{w.caused_knock_or_elim?'<span class="badge b-ok">击倒/淘汰</span>':(w.player_knocked_in_window?'<span class="badge b-fp">自身倒地</span>':'<span class="badge b-warn">无转化</span>')}}</td>
      <td>
        <div>${{w.context}}</div>
        ${{w.img_b64 ? `<img class="ev-thumb" src="${{w.img_b64}}" alt="${{w.window_id}}" onclick="openLightbox(this.src, '${{w.window_id}} | ${{w.player}} | ${{w.game_clock}}')" />` : ""}}
      </td>
    </tr>`).join("");

  document.getElementById("veBody").innerHTML = veRows.map(v => `
    <tr>
      <td><code>${{v.candidate_id}}</code></td>
      <td><b>${{v.player}}</b></td>
      <td>${{v.clock}}</td>
      <td>${{v.event_type}}</td>
      <td><span class="badge ${{v.verdict==='CONFIRMED'?'b-ok':'b-fp'}}">${{v.verdict}}</span></td>
      <td>${{v.reason}}</td>
    </tr>`).join("");
}}

document.querySelectorAll("#playerFilters button").forEach(btn => btn.addEventListener("click", () => {{
  document.querySelectorAll("#playerFilters button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); activePlayer = btn.dataset.player; render();
}}));
render();
</script>
</body>
</html>
"""
    (REPORTS_DIR / "R04_Interactive_Report.html").write_text(html, encoding="utf-8")
    return html


def main() -> None:
    pm, sw, ve = build_r04_datasets()
    atomic_write_csv(PROCESSED_DIR / "R04_player_match.csv", list(pm[0].keys()), pm)
    atomic_write_csv(PROCESSED_DIR / "R04_shooting_windows.csv", list(sw[0].keys()), sw)
    atomic_write_csv(PROCESSED_DIR / "R04_validated_events.csv", list(ve[0].keys()), ve)
    html = write_interactive_html(pm, sw, ve)
    # Also write updated artifact HTML directly
    artifact_html = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/684df565-70b3-4b8f-8c07-e4a4fb4d368e/R04_Interactive_Report.html")
    artifact_html.write_text(html, encoding="utf-8")
    print(f"Updated CSVs and HTML ({len(html)//1024} KB with embedded evidence images)")


if __name__ == "__main__":
    main()
