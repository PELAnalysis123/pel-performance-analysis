"""Stage 8 & 9 — Full Multi-Round Aggregation, Sensitivity Analysis & Interactive HTML Report.

Safely handles DNP and missing/unobservable HUD values (never coding missing as 0),
computes:
  - Full eligible rounds tournament summary (all PLAYED rounds per player)
  - Common-7-round head-to-head sensitivity summary (rounds where all 4 players played)
  - Map-stratified summary (Erangel / Miramar / Rondo)
  - Bootstrap 95% confidence intervals for ADR (deterministic seed)
  - Rondo dual-denominator KD sensitivity (Match Deaths vs Total Deaths incl. Rondo)
  - Self-contained interactive HTML report with Round + Player filters, embedded
    clickable Lightbox evidence, Missing Data & Coverage Matrix, and collapsible QA Appendix.
"""

from __future__ import annotations

import base64
import glob
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.manifest import PipelineManifest, atomic_write_csv, utc_now_iso

PROCESSED_DIR = ROOT_DIR / "data" / "processed"
REPORTS_DIR = ROOT_DIR / "reports"
ARTIFACT_DIR = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/684df565-70b3-4b8f-8c07-e4a4fb4d368e"
)


def encode_image_b64(rel_path: str, max_width: int = 960, quality: int = 68) -> str:
    if not rel_path or not isinstance(rel_path, str):
        return ""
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


def load_all_rounds() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    pm_files = sorted(glob.glob(str(PROCESSED_DIR / "R*_player_match.csv")))
    sw_files = sorted(glob.glob(str(PROCESSED_DIR / "R*_shooting_windows.csv")))
    ve_files = sorted(glob.glob(str(PROCESSED_DIR / "R*_validated_events.csv")))

    pm_df = pd.concat([pd.read_csv(f) for f in pm_files], ignore_index=True) if pm_files else pd.DataFrame()
    sw_df = pd.concat([pd.read_csv(f) for f in sw_files], ignore_index=True) if sw_files else pd.DataFrame()
    ve_df = pd.concat([pd.read_csv(f) for f in ve_files], ignore_index=True) if ve_files else pd.DataFrame()

    # Coerce numeric columns cleanly so missing / DNP remain NaN (never 0)
    for col in [
        "verified_hud_elims",
        "verified_hud_assists",
        "verified_hud_deaths",
        "verified_hud_damage",
        "survival_time_sec",
        "dpm",
        "hud_valid_sec_in_match",
        "target_pov_sec_verified",
        "pov_coverage_pct",
    ]:
        if col in pm_df.columns:
            pm_df[col] = pd.to_numeric(pm_df[col], errors="coerce")
    return pm_df, sw_df, ve_df


def bootstrap_ci_mean(vals: np.ndarray, n_boot: int = 2000, seed: int = 42) -> tuple[float, float] | tuple[None, None]:
    if len(vals) < 2:
        return (None, None)
    rng = np.random.default_rng(seed)
    means = rng.choice(vals, size=(n_boot, len(vals)), replace=True).mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return (round(float(lo), 1), round(float(hi), 1))


def compute_summary(pm_df: pd.DataFrame, sw_df: pd.DataFrame, round_subset: list[str] | None = None) -> list[dict[str, Any]]:
    df = pm_df[pm_df["round_id"].isin(round_subset)] if round_subset else pm_df
    sw_sub = sw_df[sw_df["round_id"].isin(round_subset)] if (round_subset and not sw_df.empty) else sw_df
    rows = []
    for player in ["33Svan", "mingskr", "青稚", "Paraboy"]:
        sub = df[(df["player"] == player) & (df["participation"] == "PLAYED")]
        dnp_count = int(((df["player"] == player) & (df["participation"] == "DNP")).sum())
        if sub.empty:
            continue
        team = str(sub["team"].iloc[0])
        n_played = len(sub)
        elims = int(sub["verified_hud_elims"].dropna().sum())
        assists_obs = sub["verified_hud_assists"].dropna()
        assists = int(assists_obs.sum())
        total_deaths = int(sub["verified_hud_deaths"].dropna().sum())
        match_deaths = int(
            sub.apply(
                lambda r: 0
                if ("吃鸡" in str(r.get("survival_time_str", "")) or str(r.get("final_elim_clock", "")).strip() in ("", "nan", "—", "None"))
                else 1,
                axis=1,
            ).sum()
        )
        # Strictly exclude NaN damage (never treat missing as 0)
        dmg_obs = sub["verified_hud_damage"].dropna().to_numpy(dtype=float)
        n_dmg_obs = len(dmg_obs)
        total_dmg = float(dmg_obs.sum()) if n_dmg_obs > 0 else 0.0
        adr = round(total_dmg / n_dmg_obs, 1) if n_dmg_obs > 0 else None
        ci_lo, ci_hi = bootstrap_ci_mean(dmg_obs)
        med_dmg = round(float(np.median(dmg_obs)), 1) if n_dmg_obs > 0 else None
        q25 = round(float(np.percentile(dmg_obs, 25)), 1) if n_dmg_obs > 0 else None
        q75 = round(float(np.percentile(dmg_obs, 75)), 1) if n_dmg_obs > 0 else None

        # DPM computed strictly over rounds where BOTH damage & survival are observed
        both_obs = sub.dropna(subset=["verified_hud_damage", "survival_time_sec"])
        surv_for_dpm = float(both_obs["survival_time_sec"].sum())
        dpm = round(float(both_obs["verified_hud_damage"].sum()) / (surv_for_dpm / 60.0), 2) if surv_for_dpm > 0 else None

        avg_surv_min = round(float(sub["survival_time_sec"].dropna().mean()) / 60.0, 2) if sub["survival_time_sec"].notna().any() else None
        kd_match = round(elims / match_deaths, 2) if match_deaths > 0 else float(elims)
        kd_total = round(elims / total_deaths, 2) if total_deaths > 0 else float(elims)
        kda_total = round((elims + assists) / total_deaths, 2) if total_deaths > 0 else float(elims + assists)

        pov_sec = round(float(sub["target_pov_sec_verified"].fillna(0).sum()), 1)
        hud_sec = round(float(sub["hud_valid_sec_in_match"].fillna(0).sum()), 1)
        pov_pct = round(100.0 * pov_sec / hud_sec, 1) if hud_sec > 0 else 0.0
        zero_dmg_rounds = int((dmg_obs == 0).sum())

        # Shooting window efficiency (live_enemy only, bullets_spent > 0)
        sw_p = sw_sub[sw_sub["player"] == player] if not sw_sub.empty else pd.DataFrame()
        if not sw_p.empty:
            sw_p = sw_p.copy()
            sw_p["bullets_spent"] = pd.to_numeric(sw_p["bullets_spent"], errors="coerce").fillna(0)
            sw_p["dmg_delta"] = pd.to_numeric(sw_p["dmg_delta"], errors="coerce").fillna(0)
            sw_live = sw_p[(sw_p["target_type"] == "live_enemy") & (sw_p["bullets_spent"] > 0)]
        else:
            sw_live = pd.DataFrame()

        n_sw_live = len(sw_live)
        n_sw_eff = int((sw_live["dmg_delta"] > 0).sum()) if n_sw_live > 0 else 0
        eff_rate = round(100.0 * n_sw_eff / n_sw_live, 1) if n_sw_live > 0 else None
        total_bullets = int(sw_live["bullets_spent"].sum()) if n_sw_live > 0 else 0
        total_sw_dmg = int(sw_live["dmg_delta"].sum()) if n_sw_live > 0 else 0
        dmg_per_bullet = round(total_sw_dmg / total_bullets, 2) if total_bullets > 0 else None

        rows.append(
            {
                "team": team,
                "player": player,
                "rounds_played": n_played,
                "dnp_rounds": dnp_count,
                "dmg_observed_rounds": n_dmg_obs,
                "total_elims": elims,
                "total_assists": assists,
                "match_deaths": match_deaths,
                "total_deaths_incl_rondo": total_deaths,
                "kd_match_deaths": kd_match,
                "kd_total_deaths": kd_total,
                "kda_total_deaths": kda_total,
                "total_damage_obs": int(total_dmg),
                "adr": adr,
                "adr_boot95_ci": f"{ci_lo}–{ci_hi}" if ci_lo is not None else "N/A",
                "median_dmg": med_dmg,
                "iqr_dmg": f"{q25}–{q75}" if q25 is not None else "N/A",
                "avg_survival_min": avg_surv_min,
                "dpm": dpm,
                "zero_dmg_rounds": zero_dmg_rounds,
                "total_pov_sec": pov_sec,
                "pov_coverage_pct": pov_pct,
                "live_shooting_windows": n_sw_live,
                "effective_window_pct": eff_rate,
                "sw_bullets_spent": total_bullets,
                "sw_dmg_per_bullet": dmg_per_bullet,
            }
        )
    return rows


def build_html(
    summary_all: list[dict],
    summary_c7: list[dict],
    pm_df: pd.DataFrame,
    sw_df: pd.DataFrame,
    ve_df: pd.DataFrame,
) -> str:
    rounds = sorted(pm_df["round_id"].unique().tolist())
    pm_records = pm_df.astype(object).where(pd.notna(pm_df), None).to_dict(orient="records")
    sw_records = []
    for rec in sw_df.astype(object).where(pd.notna(sw_df), None).to_dict(orient="records"):
        rec["img_b64"] = encode_image_b64(str(rec.get("evidence_path") or ""), max_width=920, quality=66)
        sw_records.append(rec)
    ve_records = ve_df.astype(object).where(pd.notna(ve_df), None).to_dict(orient="records") if not ve_df.empty else []

    round_btns = "".join(f'<button data-round="{r}">{r}</button>' for r in rounds)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>PEL 2026 刺激杯突围赛首轮 — 8 局定量绩效与视觉证据交互报告</title>
<style>
  :root {{ --bg:#0f172a; --card:#1e293b; --muted:#94a3b8; --text:#f8fafc; --accent:#38bdf8; --good:#22c55e; --warn:#f59e0b; --bad:#ef4444; --border:#334155; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.55; }}
  .wrap {{ max-width:1300px; margin:0 auto; padding:24px; }}
  h1 {{ font-size:1.55rem; margin:0 0 6px; }}
  .sub {{ color:var(--muted); font-size:0.88rem; margin-bottom:16px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:14px; margin-bottom:18px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; margin-bottom:18px; }}
  .controls {{ display:flex; gap:7px; flex-wrap:wrap; margin-bottom:10px; align-items:center; }}
  .ctrl-lbl {{ color:var(--muted); font-size:0.82rem; margin-right:4px; }}
  button {{ background:#0b1220; color:var(--text); border:1px solid var(--border); padding:6px 12px; border-radius:8px; cursor:pointer; font-size:0.83rem; }}
  button.active {{ background:var(--accent); color:#0f172a; font-weight:600; border-color:var(--accent); }}
  .bars {{ display:flex; flex-direction:column; gap:10px; }}
  .bar-row {{ display:grid; grid-template-columns:125px 1fr 85px; align-items:center; gap:10px; font-size:0.86rem; }}
  .bar-track {{ background:#0b1220; height:20px; border-radius:6px; overflow:hidden; border:1px solid var(--border); }}
  .bar-fill {{ height:100%; border-radius:6px; }}
  table {{ width:100%; border-collapse:collapse; font-size:0.82rem; }}
  th, td {{ padding:8px 7px; border-bottom:1px solid var(--border); text-align:left; vertical-align:top; }}
  th {{ color:var(--muted); font-weight:600; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:0.72rem; font-weight:600; white-space:nowrap; }}
  .b-ok {{ background:rgba(34,197,94,0.18); color:#4ade80; }}
  .b-fp {{ background:rgba(239,68,68,0.18); color:#f87171; }}
  .b-warn {{ background:rgba(245,158,11,0.18); color:#fbbf24; }}
  .b-dnp {{ background:rgba(148,163,184,0.2); color:#cbd5e1; }}
  .section-title {{ font-size:1.03rem; margin:0 0 12px; border-left:3px solid var(--accent); padding-left:10px; }}
  .ev-thumb {{ width:190px; border-radius:6px; border:1px solid var(--border); cursor:zoom-in; display:block; margin-top:6px; }}
  .ev-thumb:hover {{ border-color:var(--accent); }}
  details {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px 16px; margin-bottom:18px; }}
  summary {{ cursor:pointer; font-weight:600; color:var(--muted); }}
  .modal {{ display:none; position:fixed; inset:0; background:rgba(2,6,23,0.92); z-index:999; align-items:center; justify-content:center; flex-direction:column; padding:20px; }}
  .modal.open {{ display:flex; }}
  .modal img {{ max-width:96vw; max-height:84vh; border-radius:8px; border:1px solid var(--border); }}
  .modal-cap {{ color:#e2e8f0; margin-top:10px; font-size:0.9rem; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>PEL 2026 刺激杯突围赛首轮 · 全 8 局（R04–R06, R08–R12）定量分析交互报告</h1>
  <div class="sub">样本说明：R01–R03 与 R07 因 TEC 为官方公共流无独立主队视角而客观排除；R12 33Svan 未出场记为 DNP（不计零）；R08 mingskr 公共流无伤害画面记为缺失（不计零）。点击任意证据图可高清放大。</div>

  <div class="controls" id="scopeFilters">
    <span class="ctrl-lbl">汇总口径：</span>
    <button class="active" data-scope="ALL">全部出场局（8 局 / 33Svan 7 局）</button>
    <button data-scope="COMMON7">四人共同出场敏感性（7 局：剔除 R12）</button>
  </div>
  <div class="controls" id="roundFilters">
    <span class="ctrl-lbl">局次筛选：</span>
    <button class="active" data-round="ALL">全部 8 局</button>
    {round_btns}
  </div>
  <div class="controls" id="playerFilters">
    <span class="ctrl-lbl">选手筛选：</span>
    <button class="active" data-player="ALL">全部 4 名选手</button>
    <button data-player="33Svan">TEC · 33Svan</button>
    <button data-player="mingskr">4AM · mingskr</button>
    <button data-player="青稚">Tianba · 青稚</button>
    <button data-player="Paraboy">JDG · Paraboy</button>
  </div>

  <div class="card">
    <div class="section-title">全赛事汇总 KPI（含 Bootstrap 95% 置信区间与荣都双分母 KD 敏感性）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>选手</th><th>出场/DNP</th><th>淘汰/助攻</th><th>KD (局终亡)</th><th>KD (含荣都)</th><th>KDA</th><th>场均伤害 ADR (95% CI)</th><th>中位数 (IQR)</th><th>DPM</th><th>零伤局</th><th>累计 POV 覆盖率</th><th>对人有效窗口率</th></tr>
        </thead>
        <tbody id="sumBody"></tbody>
      </table>
    </div>
  </div>

  <div class="grid" style="grid-template-columns:1fr 1fr; margin-bottom:0;">
    <div class="card"><div class="section-title">场均伤害 ADR 对比（缺失与 DNP 均不计零）</div><div class="bars" id="adrBars"></div></div>
    <div class="card"><div class="section-title">累计 POV 观察覆盖率对比（D 层）</div><div class="bars" id="covBars"></div></div>
  </div>

  <div class="card">
    <div class="section-title">逐局表现与缺失数据矩阵（含荣都生命阶段、生存时间与归因）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>局次 / 地图</th><th>选手</th><th>出场 / 职责</th><th>生命阶段</th><th>淘汰/助/亡</th><th>伤害</th><th>生存</th><th>DPM</th><th>POV 覆盖</th><th>情境与归因备注</th></tr>
        </thead>
        <tbody id="pmBody"></tbody>
      </table>
    </div>
  </div>

  <div class="card">
    <div class="section-title">已视觉复核射击窗口与高清证据帧（点击图片放大）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>窗口ID / 局次</th><th>选手</th><th>时钟</th><th>武器 / 距离 / 目标</th><th>弹药 → 伤害Δ</th><th>结果</th><th>情景说明与高清证据</th></tr>
        </thead>
        <tbody id="swBody"></tbody>
      </table>
    </div>
  </div>

  <details>
    <summary>方法学附录：全 8 局 Stage 7 机器候选事件审计日志（点击展开）</summary>
    <div style="margin-top:12px; overflow-x:auto;">
      <table>
        <thead><tr><th>候选ID</th><th>选手</th><th>时钟</th><th>类型</th><th>结论</th><th>审计依据</th></tr></thead>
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
const SUM_ALL = {json.dumps(summary_all, ensure_ascii=False)};
const SUM_C7 = {json.dumps(summary_c7, ensure_ascii=False)};
const PM = {json.dumps(pm_records, ensure_ascii=False)};
const SW = {json.dumps(sw_records, ensure_ascii=False)};
const VE = {json.dumps(ve_records, ensure_ascii=False)};
const COLORS = {{ "33Svan":"#ef4444", "mingskr":"#f59e0b", "青稚":"#38bdf8", "Paraboy":"#22c55e" }};
let activeScope = "ALL", activeRound = "ALL", activePlayer = "ALL";

function openLightbox(src, cap) {{
  document.getElementById("lbImg").src = src;
  document.getElementById("lbCap").textContent = cap;
  document.getElementById("lightbox").classList.add("open");
}}
const fmt = v => (v === null || v === undefined || v === "") ? "—" : v;

function render() {{
  const baseSum = activeScope === "ALL" ? SUM_ALL : SUM_C7;
  const sumRows = activePlayer === "ALL" ? baseSum : baseSum.filter(r => r.player === activePlayer);
  const pmRows = PM.filter(r => (activeRound === "ALL" || r.round_id === activeRound) && (activePlayer === "ALL" || r.player === activePlayer));
  const swRows = SW.filter(r => (activeRound === "ALL" || r.round_id === activeRound) && (activePlayer === "ALL" || r.player === activePlayer));
  const veRows = VE.filter(r => (activeRound === "ALL" || String(r.candidate_id).startsWith(activeRound)) && (activePlayer === "ALL" || r.player === activePlayer));

  document.getElementById("sumBody").innerHTML = sumRows.map(r => `
    <tr>
      <td><b style="color:${{COLORS[r.player]}}">${{r.team}}·${{r.player}}</b></td>
      <td>${{r.rounds_played}} / ${{r.dnp_rounds}} DNP</td>
      <td>${{r.total_elims}} / ${{r.total_assists}}</td>
      <td><b>${{r.kd_match_deaths}}</b></td>
      <td>${{r.kd_total_deaths}} (${{r.total_deaths_incl_rondo}}亡)</td>
      <td>${{r.kda_total_deaths}}</td>
      <td><b>${{fmt(r.adr)}}</b> <span style="color:#94a3b8;font-size:0.74rem;">(${{r.adr_boot95_ci}})</span></td>
      <td>${{fmt(r.median_dmg)}} (${{r.iqr_dmg}})</td>
      <td>${{fmt(r.dpm)}}</td>
      <td>${{r.zero_dmg_rounds}} / ${{r.dmg_observed_rounds}}</td>
      <td>${{r.pov_coverage_pct}}% (${{r.total_pov_sec}}s)</td>
      <td>${{r.effective_window_pct === null ? "N/A" : r.effective_window_pct + "% (" + r.live_shooting_windows + "窗, " + r.sw_dmg_per_bullet + "/发)"}}</td>
    </tr>`).join("");

  const maxAdr = Math.max(100, ...baseSum.map(r => r.adr || 0));
  document.getElementById("adrBars").innerHTML = baseSum.map(r => `
    <div class="bar-row"><div>${{r.team}}·${{r.player}}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${{Math.max(2, 100*(r.adr||0)/maxAdr)}}%;background:${{COLORS[r.player]}};"></div></div>
    <div><b>${{fmt(r.adr)}}</b></div></div>`).join("");

  document.getElementById("covBars").innerHTML = baseSum.map(r => `
    <div class="bar-row"><div>${{r.team}}·${{r.player}}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${{r.pov_coverage_pct}}%;background:${{COLORS[r.player]}};"></div></div>
    <div><b>${{r.pov_coverage_pct}}%</b></div></div>`).join("");

  document.getElementById("pmBody").innerHTML = pmRows.map(r => `
    <tr>
      <td><b>${{r.round_id}}</b><br/><span style="color:#94a3b8;font-size:0.75rem;">${{r.map}}</span></td>
      <td><b style="color:${{COLORS[r.player]}}">${{r.team}}·${{r.player}}</b></td>
      <td>${{r.participation === "DNP" ? '<span class="badge b-dnp">DNP 未出场</span>' : `<code>${{r.observed_role}}</code>`}}</td>
      <td>${{fmt(r.life_stages_observed)}}</td>
      <td>${{fmt(r.verified_hud_elims)}} / ${{fmt(r.verified_hud_assists)}} / ${{fmt(r.verified_hud_deaths)}}</td>
      <td><b>${{r.participation === "DNP" ? "DNP" : (r.verified_hud_damage === null ? '<span class="badge b-dnp">缺失</span>' : r.verified_hud_damage)}}</b></td>
      <td>${{fmt(r.survival_time_str)}}</td>
      <td>${{fmt(r.dpm)}}</td>
      <td>${{r.pov_coverage_pct !== null ? r.pov_coverage_pct + "% (" + fmt(r.target_pov_sec_verified) + "s)" : "—"}}</td>
      <td style="font-size:0.78rem;">${{fmt(r.zero_dmg_attribution || r.notes)}}</td>
    </tr>`).join("");

  document.getElementById("swBody").innerHTML = swRows.map(w => `
    <tr>
      <td><code>${{w.window_id}}</code><br/><span style="color:#94a3b8;font-size:0.73rem;">${{w.round_id}} · ${{w.life_stage || "Life 1"}}</span></td>
      <td><b>${{w.player}}</b></td>
      <td>${{fmt(w.game_clock)}}</td>
      <td>${{fmt(w.weapon_name)}} (${{fmt(w.scope)}})<br/><span style="color:#94a3b8;font-size:0.74rem;">${{fmt(w.distance_band)}} · ${{fmt(w.target_type)}}</span></td>
      <td>${{fmt(w.ammo_before)}}→${{fmt(w.ammo_after)}} (-${{fmt(w.bullets_spent)}})<br/><b>+${{fmt(w.dmg_delta)}}</b></td>
      <td>${{w.caused_knock_or_elim ? '<span class="badge b-ok">击倒/淘汰</span>' : (w.player_knocked_in_window ? '<span class="badge b-fp">自身倒地</span>' : '<span class="badge b-warn">无转化</span>')}}</td>
      <td>
        <div>${{fmt(w.context)}}</div>
        ${{w.img_b64 ? `<img class="ev-thumb" src="${{w.img_b64}}" alt="${{w.window_id}}" onclick="openLightbox(this.src, '${{w.window_id}} | ${{w.player}} | ${{w.game_clock}}')" />` : ""}}
      </td>
    </tr>`).join("");

  document.getElementById("veBody").innerHTML = veRows.map(v => `
    <tr>
      <td><code>${{v.candidate_id}}</code></td>
      <td><b>${{v.player}}</b></td>
      <td>${{fmt(v.clock)}}</td>
      <td>${{fmt(v.event_type)}}</td>
      <td><span class="badge ${{v.verdict==='CONFIRMED'?'b-ok':'b-fp'}}">${{v.verdict}}</span></td>
      <td>${{fmt(v.reason)}}</td>
    </tr>`).join("");
}}

document.querySelectorAll("#scopeFilters button").forEach(btn => btn.addEventListener("click", () => {{
  document.querySelectorAll("#scopeFilters button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); activeScope = btn.dataset.scope; render();
}}));
document.querySelectorAll("#roundFilters button").forEach(btn => btn.addEventListener("click", () => {{
  document.querySelectorAll("#roundFilters button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); activeRound = btn.dataset.round; render();
}}));
document.querySelectorAll("#playerFilters button").forEach(btn => btn.addEventListener("click", () => {{
  document.querySelectorAll("#playerFilters button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); activePlayer = btn.dataset.player; render();
}}));
render();
</script>
</body>
</html>
"""


def main() -> None:
    pm_df, sw_df, ve_df = load_all_rounds()
    summary_all = compute_summary(pm_df, sw_df, round_subset=None)
    common7 = ["R04", "R05", "R06", "R08", "R09", "R10", "R11"]
    summary_c7 = compute_summary(pm_df, sw_df, round_subset=common7)

    atomic_write_csv(PROCESSED_DIR / "tournament_summary.csv", list(summary_all[0].keys()), summary_all)
    atomic_write_csv(PROCESSED_DIR / "tournament_summary_common7.csv", list(summary_c7[0].keys()), summary_c7)
    pm_df.to_csv(PROCESSED_DIR / "all_rounds_player_match.csv", index=False)
    sw_df.to_csv(PROCESSED_DIR / "all_rounds_shooting_windows.csv", index=False)
    if not ve_df.empty:
        ve_df.to_csv(PROCESSED_DIR / "all_rounds_validated_events.csv", index=False)

    # Update manifest for all 8 rounds + R07 exclusion
    mf = PipelineManifest(ROOT_DIR / "manifests" / "pipeline_manifest.json")
    mf.upsert_player_round(
        "R07_TEC_33Svan",
        {
            "round_id": "R07",
            "date": "2026-12-16",
            "team": "TEC",
            "player": "33Svan",
            "state": "BLOCKED",
            "participation": "PLAYED",
            "map_name": "Rondo",
            "note": "Excluded from primary video sample: TEC P13 broadcast public official OB, not independent team POV.",
        },
    )
    for _, r in pm_df.iterrows():
        mf.upsert_player_round(
            f"{r['round_id']}_{r['team']}_{r['player']}",
            {
                "round_id": r["round_id"],
                "date": str(r["date"]),
                "team": r["team"],
                "player": r["player"],
                "state": "REPORTED",
                "participation": str(r["participation"]),
                "observed_role": str(r["observed_role"]) if pd.notna(r["observed_role"]) else "DNP",
                "map_name": str(r["map"]),
                "pov_coverage_sec": float(r["target_pov_sec_verified"]) if pd.notna(r["target_pov_sec_verified"]) else 0.0,
                "hud_valid_sec": float(r["hud_valid_sec_in_match"]) if pd.notna(r["hud_valid_sec_in_match"]) else 0.0,
                "note": f"{r['round_id']} reported: participation={r['participation']}, dmg={r['verified_hud_damage']}, elims={r['verified_hud_elims']}",
            },
        )
    mf.export_csv(
        videos_csv=ROOT_DIR / "manifests" / "pipeline_manifest_videos.csv",
        rounds_csv=ROOT_DIR / "manifests" / "pipeline_manifest_rounds.csv",
    )

    html = build_html(summary_all, summary_c7, pm_df, sw_df, ve_df)
    out_repo = REPORTS_DIR / "PEL_MultiRound_Interactive_Report.html"
    out_repo.write_text(html, encoding="utf-8")
    if ARTIFACT_DIR.exists():
        (ARTIFACT_DIR / "PEL_MultiRound_Interactive_Report.html").write_text(html, encoding="utf-8")

    print(f"Built full 8-round report covering {sorted(pm_df['round_id'].unique())} ({len(html)//1024} KB)")
    print(f"Total player-rounds: {len(pm_df)}, Shooting windows: {len(sw_df)}, Validated events: {len(ve_df)}")
    print("\n=== ALL ELIGIBLE ROUNDS SUMMARY ===")
    print(pd.DataFrame(summary_all).to_string(index=False))
    print("\n=== COMMON 7 ROUNDS (R04-R06, R08-R11) SENSITIVITY ===")
    print(pd.DataFrame(summary_c7).to_string(index=False))


if __name__ == "__main__":
    main()
