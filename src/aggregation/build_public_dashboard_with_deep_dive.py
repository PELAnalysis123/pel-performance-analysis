"""Build the upgraded 3-player neutral public interactive HTML dashboard
with the new Deep-Dive Analytics Section:
  1. Loadout, Armor Tier & Gear-to-Damage Efficiency (deep_loadout_audit.csv)
  2. B4 Teammate Combat Support Audit (deep_b4_support_audit.csv)
  3. Targeted Vehicle-Spray & Zero-Damage Firing Sweep (deep_vehicle_spray_audit.csv)
  4. Multi-Case Defensive Micro-Behavior Audit (deep_defense_cases.csv)

Outputs:
  - reports/PEL_Public_3Players_Interactive_Report.html
  - docs/index.html (live GitHub Pages)
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.aggregation.build_multi_round_report import compute_summary
from src.manifest import utc_now_iso

PUB_DIR = ROOT_DIR / "data" / "processed" / "public_3players"


def encode_img(rel_path: str, max_width: int = 900, quality: int = 64) -> str:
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


def df_to_records_with_img(df: pd.DataFrame, img_col: str | None = "evidence_path") -> list[dict[str, Any]]:
    recs = df.astype(object).where(pd.notna(df), None).to_dict(orient="records")
    if img_col:
        for r in recs:
            r["img_b64"] = encode_img(str(r.get(img_col) or ""))
    return recs


def main() -> None:
    pm3 = pd.read_csv(PUB_DIR / "all_rounds_player_match_3players.csv")
    sw3 = pd.read_csv(PUB_DIR / "all_rounds_shooting_windows_3players.csv")
    ve3 = pd.read_csv(PUB_DIR / "all_rounds_validated_events_3players.csv")

    loadout_df = pd.read_csv(PUB_DIR / "deep_loadout_audit.csv")
    tec_lo_df = pd.read_csv(PUB_DIR / "deep_tec_intrateam_loadout.csv")
    b4_df = pd.read_csv(PUB_DIR / "deep_b4_support_audit.csv")
    vs_df = pd.read_csv(PUB_DIR / "deep_vehicle_spray_audit.csv")
    def_df = pd.read_csv(PUB_DIR / "deep_defense_cases.csv")

    for col in [
        "verified_hud_elims", "verified_hud_assists", "verified_hud_deaths",
        "verified_hud_damage", "survival_time_sec", "dpm",
        "hud_valid_sec_in_match", "target_pov_sec_verified", "pov_coverage_pct",
    ]:
        if col in pm3.columns:
            pm3[col] = pd.to_numeric(pm3[col], errors="coerce")

    sum_all = compute_summary(pm3, sw3, round_subset=None)
    sum_c7 = compute_summary(pm3, sw3, round_subset=["R04", "R05", "R06", "R08", "R09", "R10", "R11"])

    # Compute Loadout summary per player (8x yellow-bar verified)
    loadout_sum = []
    for p in ["33Svan", "mingskr", "Paraboy"]:
        sub = loadout_df[(loadout_df["player"] == p) & (loadout_df["loadout_observable"] == True)]
        n = len(sub)
        if n == 0:
            continue
        team = str(sub["team"].iloc[0])
        h_s = pd.to_numeric(sub["helmet_lvl"], errors="coerce")
        v_s = pd.to_numeric(sub["vest_lvl"], errors="coerce")
        h_avg = round(h_s.mean(), 2)
        v_avg = round(v_s.mean(), 2)
        lv3_full = int(((h_s == 3) & (v_s == 3)).sum())
        lv3_any = int(((h_s == 3) | (v_s == 3)).sum())
        dmr_n = int((sub["has_dmr_or_sniper"] == True).sum())
        dbs_n = int((sub["has_dbs_or_lmg"] == True).sum())
        opt_n = int((sub["has_high_optics"] == True).sum())
        g_sum = float(pd.to_numeric(sub["gear_tier_score"], errors="coerce").sum())
        g_avg = round(g_sum / n, 2)
        d_sum = float(pd.to_numeric(sub["verified_hud_damage"], errors="coerce").fillna(0).sum())
        dmg_per_gear = round(d_sum / g_sum, 2) if g_sum > 0 else 0.0
        loadout_sum.append({
            "team": team, "player": p, "obs_rounds": n,
            "avg_gear_score": g_avg, "avg_armor": f"{h_avg} / {v_avg}",
            "full_lv3_pct": round(100.0 * lv3_full / n, 1), "full_lv3_str": f"{lv3_full}/{n}",
            "any_lv3_pct": round(100.0 * lv3_any / n, 1), "any_lv3_str": f"{lv3_any}/{n}",
            "dmr_pct": round(100.0 * dmr_n / n, 1), "dmr_str": f"{dmr_n}/{n}",
            "dbs_pct": round(100.0 * dbs_n / n, 1), "dbs_str": f"{dbs_n}/{n}",
            "opt_str": f"{opt_n}/{n}", "dmg_per_gear": dmg_per_gear,
        })

    # Compute TEC intra-team loadout summary (R04-R11, 7 rounds, 8x yellow-bar verified)
    tec_sum = []
    for p in ["King", "33Svan", "咚咚", "白小纯"]:
        sub = tec_lo_df[tec_lo_df["player"] == p]
        n = len(sub)
        any3 = int((sub["has_any_lv3"] == True).sum())
        dmr_n = int((sub["has_dmr"] == True).sum())
        sg_n = int((sub["has_dbs_or_shotgun"] == True).sum())
        d2_sub = sub[sub["round_id"].isin(["R08", "R09", "R10", "R11"])]
        d2_dmr = int((d2_sub["has_dmr"] == True).sum())
        tec_sum.append({
            "player": p, "rounds": n,
            "any_lv3_str": f"{any3}/{n}", "any_lv3_pct": round(100.0 * any3 / n, 1) if n else 0.0,
            "dmr_str": f"{dmr_n}/{n}", "dmr_pct": round(100.0 * dmr_n / n, 1) if n else 0.0,
            "d2_dmr_str": f"{d2_dmr}/{len(d2_sub)}",
            "sg_str": f"{sg_n}/{n}",
        })
    tec_8x_b64 = encode_img("evidence/deep_audit/tec_intrateam/TEC_all28_armor_8x.jpg", max_width=1200, quality=72)

    # Compute B4 summary per player
    b4_sum = []
    for p in ["33Svan", "mingskr", "Paraboy"]:
        sub = b4_df[b4_df["player"] == p]
        tot = len(sub)
        pinned = int((sub["response_class"] == "pinned_by_own_threat").sum())
        unpinned = tot - pinned
        imm = int((sub["response_class"] == "immediate_fire_or_suppression").sum())
        rep = int((sub["response_class"] == "reposition_or_utility_support").sum())
        hold = int((sub["response_class"] == "hold_angle_no_fire").sum())
        active = imm + rep
        rate = round(100.0 * active / unpinned, 1) if unpinned > 0 else 0.0
        b4_sum.append({
            "team": str(sub["team"].iloc[0]) if tot else "",
            "player": p, "total": tot, "unpinned": unpinned,
            "immediate_fire": imm, "reposition_utility": rep,
            "hold_no_fire": hold, "pinned": pinned,
            "active_support_pct": rate,
        })

    # Compute Defense summary per player
    def_sum = []
    for p in ["33Svan", "mingskr", "Paraboy"]:
        sub = def_df[def_df["player"] == p]
        n = len(sub)
        fired = int((sub["first_shot_fired"] == True).sum())
        tot_d = float(pd.to_numeric(sub["dmg_delta"], errors="coerce").fillna(0).sum())
        def_sum.append({
            "team": str(sub["team"].iloc[0]) if n else "",
            "player": p, "cases": n, "first_shot_fired": fired,
            "first_shot_pct": round(100.0 * fired / n, 1) if n else 0.0,
            "total_dmg": int(tot_d), "avg_dmg": round(tot_d / n, 1) if n else 0.0,
        })

    rounds = sorted(pm3["round_id"].unique().tolist())
    round_btns = "".join(f'<button data-round="{r}">{r}</button>' for r in rounds)

    pm_recs = pm3.astype(object).where(pd.notna(pm3), None).to_dict(orient="records")
    sw_recs = df_to_records_with_img(sw3, "evidence_path")
    ve_recs = ve3.astype(object).where(pd.notna(ve3), None).to_dict(orient="records")
    lo_recs = loadout_df.astype(object).where(pd.notna(loadout_df), None).to_dict(orient="records")
    b4_recs = df_to_records_with_img(b4_df, "evidence_path")
    vs_recs = df_to_records_with_img(vs_df, "evidence_path")
    df_recs = df_to_records_with_img(def_df, "evidence_path")

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>PEL 2026 刺激杯突围赛首轮 — 8 局定量绩效与深度专题交互报告</title>
<style>
  :root {{ --bg:#0f172a; --card:#1e293b; --muted:#94a3b8; --text:#f8fafc; --accent:#38bdf8; --good:#22c55e; --warn:#f59e0b; --bad:#ef4444; --border:#334155; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.55; }}
  .wrap {{ max-width:1300px; margin:0 auto; padding:24px; }}
  h1 {{ font-size:1.55rem; margin:0 0 6px; }}
  h2 {{ font-size:1.25rem; margin:28px 0 12px; color:var(--accent); border-bottom:1px solid var(--border); padding-bottom:8px; }}
  .sub {{ color:var(--muted); font-size:0.88rem; margin-bottom:16px; }}
  .nav-pills {{ display:flex; gap:10px; flex-wrap:wrap; margin-bottom:18px; }}
  .nav-pills a {{ color:var(--accent); text-decoration:none; font-size:0.84rem; background:#0b1220; border:1px solid var(--border); padding:6px 12px; border-radius:999px; }}
  .nav-pills a:hover {{ border-color:var(--accent); }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:14px; margin-bottom:18px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; margin-bottom:18px; }}
  .controls {{ display:flex; gap:7px; flex-wrap:wrap; margin-bottom:10px; align-items:center; }}
  .ctrl-lbl {{ color:var(--muted); font-size:0.82rem; margin-right:4px; }}
  button {{ background:#0b1220; color:var(--text); border:1px solid var(--border); padding:6px 12px; border-radius:8px; cursor:pointer; font-size:0.83rem; }}
  button.active {{ background:var(--accent); color:#0f172a; font-weight:600; border-color:var(--accent); }}
  .bars {{ display:flex; flex-direction:column; gap:10px; }}
  .bar-row {{ display:grid; grid-template-columns:125px 1fr 95px; align-items:center; gap:10px; font-size:0.86rem; }}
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
  .ev-thumb {{ width:195px; border-radius:6px; border:1px solid var(--border); cursor:zoom-in; display:block; margin-top:6px; }}
  .ev-thumb:hover {{ border-color:var(--accent); }}
  .note-box {{ background:#0b1220; border:1px solid var(--border); border-radius:8px; padding:10px 14px; font-size:0.82rem; color:var(--muted); margin-bottom:14px; }}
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
  <h1>PEL 2026 刺激杯突围赛首轮 · 全 8 局定量分析与深度专题看板</h1>
  <div class="sub">样本说明：R01–R03 与 R07 因官方公共流无独立主队视角客观排除；R12 33Svan 未出场记为 DNP（不计零）；R08 mingskr 公共流无伤害画面记为缺失（不计零）。点击任意证据缩略图可高清放大。 · 更新时间 {utc_now_iso()}</div>

  <div class="nav-pills">
    <a href="#sec-overview">一、全 8 局核心结果</a>
    <a href="#sec-deep-loadout">二、专题 1：装备资源 vs 伤害产出</a>
    <a href="#sec-deep-b4">三、专题 2：B4 队友架枪支援</a>
    <a href="#sec-deep-vehicle">四、专题 3：扫车与零伤窗口普查</a>
    <a href="#sec-deep-defense">五、专题 4：多局防守微动作对比</a>
    <a href="#sec-windows">六、全部基础射击窗口</a>
  </div>

  <div class="controls" id="scopeFilters">
    <span class="ctrl-lbl">汇总口径：</span>
    <button class="active" data-scope="ALL">全部出场局（8 局 / 33Svan 7 局）</button>
    <button data-scope="COMMON7">三人共同出场敏感性（7 局：剔除 R12）</button>
  </div>
  <div class="controls" id="roundFilters">
    <span class="ctrl-lbl">局次筛选：</span>
    <button class="active" data-round="ALL">全部 8 局</button>
    {round_btns}
  </div>
  <div class="controls" id="playerFilters">
    <span class="ctrl-lbl">选手筛选：</span>
    <button class="active" data-player="ALL">全部 3 名选手</button>
    <button data-player="33Svan">TEC · 33Svan</button>
    <button data-player="mingskr">4AM · mingskr</button>
    <button data-player="Paraboy">JDG · Paraboy</button>
  </div>

  <h2 id="sec-overview">一、全 8 局核心结果与覆盖率总览</h2>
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
          <tr><th>局次 / 地图</th><th>选手</th><th>出场 / 职责</th><th>生命阶段</th><th>淘汰/助/亡</th><th>伤害</th><th>生存</th><th>DPM</th><th>POV 覆盖</th><th>情境备注</th></tr>
        </thead>
        <tbody id="pmBody"></tbody>
      </table>
    </div>
  </div>

  <!-- ================= NEW DEEP-DIVE ANALYTICS SECTION ================= -->
  <h2 id="sec-deep-loadout">二、深度专题 1：装备资源投入 vs 伤害产出（全 8 局 8x 像素核验）</h2>
  <div class="note-box">
    <b>口径说明</b>：逐局对 HUD 头盔/防弹衣右下角黄色等级条进行 <b>8x 像素放大核验</b>（2 条黄杠 = 2 级，3 条黄杠 = 3 级），并同步记录主副枪、高倍镜（≥4x）与投掷物。装备综合分 = 头盔等级 + 护甲等级 + 连狙/栓狙(2) + 高倍镜(1.5) + DBS/机枪(1)，满分 10.5。R08 mingskr 无 POV 与 R12 33Svan DNP 均严格剔除。
  </div>
  <div class="card">
    <div class="section-title">三人装备结构与每点装备分伤害转化对比（8x 像素复核口径）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>选手</th><th>可观测局</th><th>含三级防具 (头3或甲3)</th><th>平均头/甲等级</th><th>连狙携带率</th><th>DBS/机枪携带率</th><th>高倍镜 (≥4x)</th><th>平均装备分</th><th>每点装备分伤害</th></tr>
        </thead>
        <tbody id="loSumBody"></tbody>
      </table>
    </div>
  </div>
  <div class="grid" style="grid-template-columns:1fr 1fr; margin-bottom:0;">
    <div class="card"><div class="section-title">连狙（MK12/Mini14）携带率对比</div><div class="bars" id="lv3Bars"></div></div>
    <div class="card"><div class="section-title">每 1 点装备分对应伤害（装备投入产出比）</div><div class="bars" id="gearEffBars"></div></div>
  </div>
  <div class="card">
    <div class="section-title">TEC 队内 4 人装备与护甲分配对照（R04–R11 共 28 人局 · 8x 黄杠像素核验）</div>
    <div class="note-box" style="margin-bottom:10px;">
      <b>队内核验与口径边界</b>：所有 6 次队友三级甲观测均采样自 <b>TEC 4 人满编存活阶段</b>（排除早死舔包偏差）。8x 像素核验显示：TEC 队内并无「三级防具优先让给 33Svan」现象（33Svan 全 7 局为 2 级头 + 2 级甲，含三级防具 0/7；其余 3 名队友各为 2/7 三级甲）。武器分工上，Day 1（R04–R06）仅 R05 由 33Svan 携带连狙（313 伤），Day 2（R08–R11）则连续 4 局改由白小纯（4/4，含 3 局 6 倍）与 King（2/4）携带连狙、33Svan（0/4）持近战步枪/DBS。<b>论证边界说明</b>：武器分工变化仅作客观战术背景呈现（不做主观归因）；核心执行对比锚定在下方专题 2（B4 队友交战主动支援率）与专题 4（近点防守首枪开火率）。
    </div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>TEC 选手</th><th>统计局数</th><th>含三级防具 (头3或甲3)</th><th>全 7 局连狙携带率</th><th>Day 2 (R08–R11) 连狙</th><th>霰弹 / DBS 携带局数</th></tr>
        </thead>
        <tbody id="tecSumBody"></tbody>
      </table>
    </div>
    <div style="margin-top:10px;">
      <img class="ev-thumb" style="width:320px;" src="{tec_8x_b64}" alt="TEC 28人局8x防具核验图" onclick="openLightbox(this.src, 'TEC 队内 4 人 R04-R11 共 28 人局防具黄杠 8x 像素核验图')" />
      <div style="color:#94a3b8;font-size:0.76rem;margin-top:4px;">点击放大查看全部 28 人局 HUD 头盔/护甲黄色等级条（2 杠=二级，3 杠=三级）。</div>
    </div>
  </div>
  <details>
    <summary>展开查看逐局 24 选手局装备审计明细表（deep_loadout_audit.csv）</summary>
    <div style="margin-top:12px; overflow-x:auto;">
      <table>
        <thead><tr><th>局次</th><th>选手</th><th>头/甲</th><th>主/副武器</th><th>最高倍镜</th><th>投掷物</th><th>装备分</th><th>局内伤害</th><th>说明</th></tr></thead>
        <tbody id="loDetailBody"></tbody>
      </table>
    </div>
  </details>

  <h2 id="sec-deep-b4">三、深度专题 2：B4 队友交战支援普查（15 起视觉确认事件）</h2>
  <div class="note-box">
    <b>口径说明</b>：从全 8 局 164 条候选触发中筛选并 100% 视觉复核出 15 起真实「目标选手在 POV 内且队友掉血/倒地」事件，统计剔除自身被牵制（pinned）后的主动支援率（立即开火 + 换位/道具支援）。
  </div>
  <div class="card">
    <div class="section-title">三人 B4 队友触发窗响应分布汇总</div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>选手</th><th>确认触发总数</th><th>非自身受牵制</th><th>立即开火支援</th><th>拉枪线 / 道具支援</th><th>观望未开枪</th><th>自身受牵制</th><th>主动支援率 (非受牵制)</th></tr>
        </thead>
        <tbody id="b4SumBody"></tbody>
      </table>
    </div>
  </div>
  <div class="card">
    <div class="section-title">全部 15 起 B4 队友支援事件明细与高清证据（点击放大）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>ID / 局次</th><th>选手</th><th>时钟</th><th>触发事件</th><th>响应分类</th><th>反应 / 弹药 / 伤害Δ</th><th>情境与视觉证据</th></tr></thead>
        <tbody id="b4DetailBody"></tbody>
      </table>
    </div>
  </div>

  <h2 id="sec-deep-vehicle">四、深度专题 3：全 8 局定向捞扫车与零伤窗口普查（168 候选筛查）</h2>
  <div class="note-box">
    <b>小样本透明声明</b>：对全 8 局 168 个未展开 POV 弹药变化候选做全量视觉筛查后，共确认 <b>3 次移动载具扫车窗口</b>（33Svan 2 次、Paraboy 1 次、mingskr 0 次），样本量较小，不作夸大统计推断；同时新发现 33Svan 在 R08/R09 存在 2 次对活体目标 0 伤扫射（新增 29 发 0 伤弹药消耗）。
  </div>
  <div class="card">
    <div class="section-title">定向普查确认的扫车与新增零伤窗口明细（点击放大）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>ID / 局次</th><th>选手</th><th>时钟</th><th>目标类型</th><th>武器 / 倍镜</th><th>弹药 → 伤害Δ</th><th>载具结果</th><th>情境与视觉证据</th></tr></thead>
        <tbody id="vsBody"></tbody>
      </table>
    </div>
  </div>

  <h2 id="sec-deep-defense">五、深度专题 4：多局防守微动作对比（跨 7 局 13 起案例）</h2>
  <div class="note-box">
    <b>口径说明</b>：跨 7 局选取 13 起可验证室内/掩体防守案例（33Svan 5 起、mingskr 4 起、Paraboy 4 起），客观记录移动脚步暴露、是否开出首枪、反应耗时与伤害结果，不作主观心理定性。
  </div>
  <div class="card">
    <div class="section-title">三人防守案例首枪开火率与场均防守伤害汇总</div>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>选手</th><th>审计防守案例数</th><th>开出首枪次数</th><th>防守开火率</th><th>案例累计伤害</th><th>案例均伤</th></tr></thead>
        <tbody id="defSumBody"></tbody>
      </table>
    </div>
  </div>
  <div class="card">
    <div class="section-title">全部 13 起多局防守微动作案例与高清逐帧证据（含 R04 26 秒守楼梯审计，点击放大）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>ID / 局次</th><th>选手</th><th>时钟</th><th>防守场景</th><th>移动 / 脚步暴露</th><th>首枪 / 伤害Δ</th><th>结果与视觉证据</th></tr></thead>
        <tbody id="defDetailBody"></tbody>
      </table>
    </div>
  </div>

  <h2 id="sec-windows">六、全 8 局基础射击窗口证据库（33 组）</h2>
  <div class="card">
    <div class="section-title">已视觉复核基础射击窗口与高清证据帧（点击图片放大）</div>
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
const SUM_ALL = {json.dumps(sum_all, ensure_ascii=False)};
const SUM_C7 = {json.dumps(sum_c7, ensure_ascii=False)};
const PM = {json.dumps(pm_recs, ensure_ascii=False)};
const SW = {json.dumps(sw_recs, ensure_ascii=False)};
const VE = {json.dumps(ve_recs, ensure_ascii=False)};
const LO_SUM = {json.dumps(loadout_sum, ensure_ascii=False)};
const LO_DET = {json.dumps(lo_recs, ensure_ascii=False)};
const TEC_SUM = {json.dumps(tec_sum, ensure_ascii=False)};
const B4_SUM = {json.dumps(b4_sum, ensure_ascii=False)};
const B4_DET = {json.dumps(b4_recs, ensure_ascii=False)};
const VS_DET = {json.dumps(vs_recs, ensure_ascii=False)};
const DEF_SUM = {json.dumps(def_sum, ensure_ascii=False)};
const DEF_DET = {json.dumps(df_recs, ensure_ascii=False)};

const COLORS = {{ "33Svan":"#ef4444", "mingskr":"#f59e0b", "Paraboy":"#22c55e" }};
let activeScope = "ALL", activeRound = "ALL", activePlayer = "ALL";

function openLightbox(src, cap) {{
  document.getElementById("lbImg").src = src;
  document.getElementById("lbCap").textContent = cap;
  document.getElementById("lightbox").classList.add("open");
}}
const fmt = v => (v === null || v === undefined || v === "") ? "—" : v;
const filtP = arr => activePlayer === "ALL" ? arr : arr.filter(r => r.player === activePlayer);
const filtRP = arr => arr.filter(r => (activeRound === "ALL" || r.round_id === activeRound) && (activePlayer === "ALL" || r.player === activePlayer));

function render() {{
  const baseSum = activeScope === "ALL" ? SUM_ALL : SUM_C7;
  document.getElementById("sumBody").innerHTML = filtP(baseSum).map(r => `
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

  document.getElementById("pmBody").innerHTML = filtRP(PM).map(r => `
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

  // Deep 1: Loadout (8x yellow-bar verified)
  document.getElementById("loSumBody").innerHTML = filtP(LO_SUM).map(r => `
    <tr>
      <td><b style="color:${{COLORS[r.player]}}">${{r.team}}·${{r.player}}</b></td>
      <td>${{r.obs_rounds}}</td>
      <td><b>${{r.any_lv3_pct}}%</b> (${{r.any_lv3_str}})</td>
      <td>${{r.avg_armor}}</td>
      <td><b>${{r.dmr_pct}}%</b> (${{r.dmr_str}})</td>
      <td><b>${{r.dbs_pct}}%</b> (${{r.dbs_str}})</td>
      <td>${{r.opt_str}}</td>
      <td>${{r.avg_gear_score}}</td>
      <td><b>${{r.dmg_per_gear}} 伤/分</b></td>
    </tr>`).join("");

  document.getElementById("lv3Bars").innerHTML = LO_SUM.map(r => `
    <div class="bar-row"><div>${{r.team}}·${{r.player}}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${{Math.max(4, r.dmr_pct)}}%;background:${{COLORS[r.player]}};"></div></div>
    <div><b>${{r.dmr_pct}}% (${{r.dmr_str}})</b></div></div>`).join("");

  document.getElementById("gearEffBars").innerHTML = LO_SUM.map(r => `
    <div class="bar-row"><div>${{r.team}}·${{r.player}}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${{Math.max(4, 100*r.dmg_per_gear/68)}}%;background:${{COLORS[r.player]}};"></div></div>
    <div><b>${{r.dmg_per_gear}} 伤/分</b></div></div>`).join("");

  document.getElementById("tecSumBody").innerHTML = TEC_SUM.map(r => `
    <tr>
      <td><b style="color:${{r.player==='33Svan'?'#ef4444':'#e2e8f0'}}">TEC·${{r.player}}</b></td>
      <td>${{r.rounds}}</td>
      <td><b>${{r.any_lv3_pct}}%</b> (${{r.any_lv3_str}})</td>
      <td><b>${{r.dmr_pct}}%</b> (${{r.dmr_str}})</td>
      <td>${{r.d2_dmr_str}}</td>
      <td>${{r.sg_str}}</td>
    </tr>`).join("");

  document.getElementById("loDetailBody").innerHTML = filtRP(LO_DET).map(r => `
    <tr>
      <td><b>${{r.round_id}}</b></td>
      <td><b style="color:${{COLORS[r.player]}}">${{r.player}}</b></td>
      <td>${{r.loadout_observable ? fmt(r.helmet_lvl) + " / " + fmt(r.vest_lvl) : "—"}}</td>
      <td>${{r.loadout_observable ? fmt(r.primary_weapon) + " + " + fmt(r.secondary_weapon) : fmt(r.participation)}}</td>
      <td>${{fmt(r.best_scope)}}</td>
      <td>${{fmt(r.throwables_count)}}</td>
      <td>${{fmt(r.gear_tier_score)}}</td>
      <td><b>${{fmt(r.verified_hud_damage)}}</b></td>
      <td style="font-size:0.78rem;">${{fmt(r.notes)}}</td>
    </tr>`).join("");

  // Deep 2: B4 Support
  document.getElementById("b4SumBody").innerHTML = filtP(B4_SUM).map(r => `
    <tr>
      <td><b style="color:${{COLORS[r.player]}}">${{r.team}}·${{r.player}}</b></td>
      <td>${{r.total}}</td>
      <td>${{r.unpinned}}</td>
      <td>${{r.immediate_fire}}</td>
      <td>${{r.reposition_utility}}</td>
      <td><b>${{r.hold_no_fire}}</b></td>
      <td>${{r.pinned}}</td>
      <td><b>${{r.active_support_pct}}%</b></td>
    </tr>`).join("");

  document.getElementById("b4DetailBody").innerHTML = filtRP(B4_DET).map(r => `
    <tr>
      <td><code>${{r.b4_id}}</code><br/><span style="color:#94a3b8;font-size:0.73rem;">${{r.round_id}}</span></td>
      <td><b style="color:${{COLORS[r.player]}}">${{r.player}}</b></td>
      <td>${{fmt(r.game_clock)}}</td>
      <td>${{fmt(r.trigger_event)}}</td>
      <td><span class="badge ${{r.response_class==='hold_angle_no_fire'?'b-fp':(r.response_class==='pinned_by_own_threat'?'b-dnp':'b-ok')}}">${{r.response_class}}</span></td>
      <td>${{fmt(r.reaction_sec_est)}}s / ${{fmt(r.bullets_spent)}}发 / +${{fmt(r.dmg_delta)}}</td>
      <td>
        <div>${{fmt(r.context)}}</div>
        ${{r.img_b64 ? `<img class="ev-thumb" src="${{r.img_b64}}" alt="${{r.b4_id}}" onclick="openLightbox(this.src, '${{r.b4_id}} | ${{r.player}} | ${{r.game_clock}}')" />` : ""}}
      </td>
    </tr>`).join("");

  // Deep 3: Vehicle Spray & 0-dmg
  document.getElementById("vsBody").innerHTML = filtRP(VS_DET).map(r => `
    <tr>
      <td><code>${{r.audit_id}}</code><br/><span style="color:#94a3b8;font-size:0.73rem;">${{r.round_id}}</span></td>
      <td><b style="color:${{COLORS[r.player]}}">${{r.player}}</b></td>
      <td>${{fmt(r.game_clock)}}</td>
      <td><span class="badge ${{r.target_type==='vehicle'?'b-warn':'b-fp'}}">${{r.target_type}}</span></td>
      <td>${{fmt(r.weapon_name)}} (${{fmt(r.scope)}})</td>
      <td>${{fmt(r.ammo_before)}}→${{fmt(r.ammo_after)}} (-${{fmt(r.bullets_spent)}})<br/><b>+${{fmt(r.dmg_delta)}}</b></td>
      <td><code>${{fmt(r.vehicle_outcome)}}</code></td>
      <td>
        <div>${{fmt(r.context)}}</div>
        ${{r.img_b64 ? `<img class="ev-thumb" src="${{r.img_b64}}" alt="${{r.audit_id}}" onclick="openLightbox(this.src, '${{r.audit_id}} | ${{r.player}} | ${{r.game_clock}}')" />` : ""}}
      </td>
    </tr>`).join("");

  // Deep 4: Defense Cases
  document.getElementById("defSumBody").innerHTML = filtP(DEF_SUM).map(r => `
    <tr>
      <td><b style="color:${{COLORS[r.player]}}">${{r.team}}·${{r.player}}</b></td>
      <td>${{r.cases}}</td>
      <td>${{r.first_shot_fired}} / ${{r.cases}}</td>
      <td><b>${{r.first_shot_pct}}%</b></td>
      <td>${{r.total_dmg}}</td>
      <td><b>${{r.avg_dmg}}</b></td>
    </tr>`).join("");

  document.getElementById("defDetailBody").innerHTML = filtRP(DEF_DET).map(r => `
    <tr>
      <td><code>${{r.case_id}}</code><br/><span style="color:#94a3b8;font-size:0.73rem;">${{r.round_id}}</span></td>
      <td><b style="color:${{COLORS[r.player]}}">${{r.player}}</b></td>
      <td>${{fmt(r.game_clock)}}</td>
      <td>${{fmt(r.scenario_type)}}</td>
      <td style="font-size:0.78rem;">${{fmt(r.movement_noise_exposure)}}</td>
      <td>${{r.first_shot_fired ? '<span class="badge b-ok">开出首枪</span>' : '<span class="badge b-fp">0发未开枪</span>'}}<br/><b>+${{fmt(r.dmg_delta)}}</b></td>
      <td>
        <div><b>${{fmt(r.outcome)}}</b> · ${{fmt(r.reaction_note)}}</div>
        <div style="font-size:0.78rem;color:#cbd5e1;margin-top:4px;">${{fmt(r.context)}}</div>
        ${{r.img_b64 ? `<img class="ev-thumb" src="${{r.img_b64}}" alt="${{r.case_id}}" onclick="openLightbox(this.src, '${{r.case_id}} | ${{r.player}} | ${{r.game_clock}}')" />` : ""}}
      </td>
    </tr>`).join("");

  // Base shooting windows & appendix
  document.getElementById("swBody").innerHTML = filtRP(SW).map(w => `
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

  const veRows = VE.filter(r => (activeRound === "ALL" || String(r.candidate_id).startsWith(activeRound)) && (activePlayer === "ALL" || r.player === activePlayer));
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
    out_rep = ROOT_DIR / "reports" / "PEL_Public_3Players_Interactive_Report.html"
    out_docs = ROOT_DIR / "docs" / "index.html"
    out_rep.write_text(html, encoding="utf-8")
    out_docs.write_text(html, encoding="utf-8")
    print(f"Built upgraded dashboard with all 4 deep-dive sections: {len(html)//1024} KB -> {out_docs}")


if __name__ == "__main__":
    main()
