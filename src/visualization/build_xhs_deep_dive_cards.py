"""Generate 3 Xiaohongshu-friendly ~3:4 high-DPI vertical cards (1080x~1440 each)
for the Second Deep-Dive Post:
  1. XHS_PEL_DeepDive_1_B4_Support.png
  2. XHS_PEL_DeepDive_2_Defense_Micro.png
  3. XHS_PEL_DeepDive_3_Loadout_Vehicle.png

Strictly neutral wording, 3-player cross-team scope (+ 1 anonymous pooled TEC teammates
reference row in B4), 8x yellow-bar verified armor numbers, understated XHS-safe academic footer.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parents[2]
ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/684df565-70b3-4b8f-8c07-e4a4fb4d368e")

FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

BG = (11, 17, 32)
CARD = (21, 31, 50)
SUBCARD = (15, 23, 42)
BORDER = (40, 56, 82)
TEXT = (248, 250, 252)
MUTED = (148, 163, 184)
ACCENT = (56, 189, 248)
C_PB = (34, 197, 94)
C_MK = (245, 158, 11)
C_33 = (239, 68, 68)
C_REF = (148, 163, 184)


def f_bold(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD, size, index=2)


def f_reg(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_REG, size, index=2)


def draw_rounded(draw: ImageDraw.ImageDraw, xy, radius: int, fill, outline=None, width: int = 1):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def paste_fit(canvas: Image.Image, img_path: Path, x: int, y: int, target_w: int, max_h: int | None = None) -> int:
    im = Image.open(img_path).convert("RGB")
    scale = target_w / im.width
    th = int(im.height * scale)
    if max_h and th > max_h:
        scale = max_h / im.height
        tw = int(im.width * scale)
        th = max_h
        im = im.resize((tw, th), Image.Resampling.LANCZOS)
        canvas.paste(im, (x + (target_w - tw) // 2, y))
        return th
    im = im.resize((target_w, th), Image.Resampling.LANCZOS)
    canvas.paste(im, (x, y))
    return th


def save_both(img: Image.Image, y_end: int, filename: str) -> Path:
    final = img.crop((0, 0, 1080, y_end))
    out_rep = ROOT_DIR / "reports" / filename
    out_art = ART_DIR / filename
    final.save(out_rep, format="PNG", optimize=True)
    shutil.copy2(out_rep, out_art)
    print(f"[OK] {filename}: {final.size[0]}x{final.size[1]} ({out_rep.stat().st_size // 1024} KB)")
    return out_rep


def build_card1_b4() -> Path:
    W, PAD = 1080, 42
    CW = W - 2 * PAD
    img = Image.new("RGB", (W, 2000), BG)
    draw = ImageDraw.Draw(img)
    y = 36

    # Header
    draw_rounded(draw, (PAD, y, W - PAD, y + 196), 20, CARD, BORDER, 2)
    draw.rectangle((PAD + 24, y + 26, PAD + 32, y + 76), fill=ACCENT)
    draw.text((PAD + 46, y + 20), "PEL 2026 刺激杯深度专题（下篇）", font=f_bold(38), fill=TEXT)
    draw_rounded(draw, (W - PAD - 106, y + 24, W - PAD - 24, y + 64), 12, SUBCARD, ACCENT, 2)
    draw.text((W - PAD - 86, y + 30), "1 / 3", font=f_bold(22), fill=ACCENT)
    draw.text((PAD + 46, y + 74), "专题一：B4 队友交战主动支援率（跨队 + 同队对照）", font=f_bold(26), fill=ACCENT)
    draw.text((PAD + 46, y + 116), "口径：164 个候选触发逐帧筛查，剔除自身受牵制（pinned）后统计主动响应率", font=f_reg(19), fill=TEXT)
    draw.text((PAD + 46, y + 150), "范围：R04–R06, R08–R12 共 8 局 720p 原始主队流（100% 视觉复核）", font=f_reg(18), fill=MUTED)
    y += 218

    # Bar chart card (4 rows: 3 players + 1 anonymous pooled TEC teammates reference)
    draw_rounded(draw, (PAD, y, W - PAD, y + 365), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 20), "一、队友掉血／倒地时的主动支援率（非自身受牵制窗口）", font=f_bold(25), fill=TEXT)

    rows = [
        ("JDG · Paraboy", 100.0, "100.0%  (3/3：2开火+1道具)", C_PB, False),
        ("4AM · mingskr", 100.0, "100.0%  (2/2：1换位+1手雷)", C_MK, False),
        ("TEC 其余3队友(匿名)", 100.0, "100.0%  (5/5：3开火+2烟/雷)", C_REF, True),
        ("TEC · 33Svan", 28.6, "28.6%  (2/7：5次满弹未开枪)", C_33, False),
    ]
    ry = y + 76
    for label, pct, val_txt, col, is_ref in rows:
        if is_ref:
            draw_rounded(draw, (PAD + 20, ry - 8, W - PAD - 20, ry + 50), 10, (28, 39, 60), BORDER, 1)
        draw.text((PAD + 28, ry + 6), label, font=f_bold(21) if not is_ref else f_reg(20), fill=TEXT if not is_ref else MUTED)
        bx0 = PAD + 242
        bw = 390
        draw_rounded(draw, (bx0, ry + 6, bx0 + bw, ry + 36), 8, SUBCARD, BORDER, 1)
        fw = max(24, int(bw * (pct / 100.0)))
        draw_rounded(draw, (bx0, ry + 6, bx0 + fw, ry + 36), 8, col)
        draw.text((bx0 + bw + 14, ry + 8), val_txt, font=f_bold(19) if not is_ref else f_reg(18), fill=col if not is_ref else TEXT)
        ry += 66

    draw.text((PAD + 26, y + 332), "注：同队匿名参照行排除「TEC全队风格偏保守」解释；全部 5 次非受牵制抽样均为 100% 主动响应。", font=f_reg(17), fill=MUTED)
    y += 386

    # 5 instances table + visual proof
    draw_rounded(draw, (PAD, y, W - PAD, y + 760), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 20), "二、33Svan 全部 5 起「满弹观望未开枪」逐帧核验清单", font=f_bold(25), fill=TEXT)

    headers = [("编号 / 局次", 185), ("时钟", 82), ("持枪与弹药状态", 238), ("视觉复核实况", 435)]
    ty = y + 66
    x = PAD + 26
    draw.rectangle((PAD + 20, ty - 4, W - PAD - 20, ty + 32), fill=SUBCARD)
    for h_txt, h_w in headers:
        draw.text((x, ty + 2), h_txt, font=f_bold(18), fill=ACCENT)
        x += h_w
    ty += 42

    cases = [
        ("B4_TEC_01 · R05", "14:26", "8x 连狙 (20/234 满弹)", "队友倒地瞬间持续静态架楼，弹药与伤害均无变化"),
        ("B4_TEC_02 · R08", "16:20", "M416(41) + M249(101)", "树后满弹绕掩体观察，队友掉血期间 0 发未开枪"),
        ("B4_TEC_03 · R09", "04:42", "DBS 换弹后 (12 发)", "仓库内持枪静守未前压或拉枪线，0 发未开枪"),
        ("B4_TEC_04 · R09", "15:46", "6x M416 (41/240 满弹)", "山坡持续跟镜敌方坡面与载具，全程未开枪"),
        ("B4_TEC_06 · R10", "16:14", "4x M416 (41/240 满弹)", "水泥坝掩体后静蹲，队友掉血期间 0 发未开枪"),
    ]
    for idx, row in enumerate(cases):
        if idx % 2 == 1:
            draw.rectangle((PAD + 20, ty - 4, W - PAD - 20, ty + 34), fill=(17, 26, 44))
        x = PAD + 26
        for c_idx, (val, (_, h_w)) in enumerate(zip(row, headers)):
            draw.text((x, ty + 2), val, font=f_reg(18), fill=C_33 if c_idx == 0 else TEXT)
            x += h_w
        ty += 42

    # Embedded B4 proof image
    ty += 12
    draw.text((PAD + 26, ty), "实证切片示例（B4_TEC_02 · R08 16:20：满弹 M416 + 101 发 M249 树后未开枪）：", font=f_bold(18), fill=ACCENT)
    ty += 32
    ev_p = ROOT_DIR / "evidence/deep_audit/b4_support/B4_TEC_02_R08_TEC_1620.jpg"
    paste_fit(img, ev_p, PAD + 26, ty, CW - 52, max_h=385)
    y += 782

    return save_both(img, y + 16, "XHS_PEL_DeepDive_1_B4_Support.png")


def build_card2_defense() -> Path:
    W, PAD = 1080, 42
    CW = W - 2 * PAD
    img = Image.new("RGB", (W, 2000), BG)
    draw = ImageDraw.Draw(img)
    y = 36

    # Header
    draw_rounded(draw, (PAD, y, W - PAD, y + 148), 20, CARD, BORDER, 2)
    draw.rectangle((PAD + 24, y + 26, PAD + 32, y + 76), fill=ACCENT)
    draw.text((PAD + 46, y + 20), "专题二：多局近点防守微动作对比", font=f_bold(36), fill=TEXT)
    draw_rounded(draw, (W - PAD - 106, y + 24, W - PAD - 24, y + 64), 12, SUBCARD, ACCENT, 2)
    draw.text((W - PAD - 86, y + 30), "2 / 3", font=f_bold(22), fill=ACCENT)
    draw.text((PAD + 46, y + 76), "跨 7 局 13 起室内／掩体防守案例 · 客观统计首枪开火率与反应窗口", font=f_reg(21), fill=MUTED)
    y += 170

    # 3 KPI Cards
    draw_rounded(draw, (PAD, y, W - PAD, y + 300), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 20), "一、跨局防守「是否开出首枪」汇总（13 起视觉确认案例）", font=f_bold(25), fill=TEXT)

    cards = [
        ("JDG · Paraboy", "100%", "4 / 4 全部开出首枪", "案例累计 357 伤 · 均伤 89.2", C_PB),
        ("4AM · mingskr", "75%", "3 / 4 开出首枪", "案例累计 25 伤 · 均伤 6.2", C_MK),
        ("TEC · 33Svan", "40%", "2 / 5 开火（3次0枪）", "案例累计 200 伤 · 均伤 40.0", C_33),
    ]
    cw3 = (CW - 52 - 28) // 3
    cy = y + 72
    for i, (name, pct, sub1, sub2, col) in enumerate(cards):
        x0 = PAD + 26 + i * (cw3 + 14)
        draw_rounded(draw, (x0, cy, x0 + cw3, cy + 198), 14, SUBCARD, col, 2)
        draw.text((x0 + 18, cy + 16), name, font=f_bold(23), fill=col)
        draw.text((x0 + 18, cy + 56), pct, font=f_bold(50), fill=TEXT)
        draw.text((x0 + 18, cy + 124), sub1, font=f_bold(18), fill=TEXT)
        draw.text((x0 + 18, cy + 158), sub2, font=f_reg(16), fill=MUTED)
    y += 322

    # Featured R04 26s Stairwell Audit
    draw_rounded(draw, (PAD, y, W - PAD, y + 795), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 20), "二、核心个案：R04 18:50–19:16 满弹 DBS 守楼梯 26 秒逐帧审计", font=f_bold(25), fill=TEXT)

    bullets = [
        "• 交战条件：二级头 + 二级甲（8x 黄杠核验）、满血 100 HP、手持 14/40 满弹 DBS 预架二楼楼梯口。",
        "• 脚步暴露：对手已在楼下贴近时，26 秒内出现 5–6 次室内来回拉身位移动，持续产生楼上脚步声。",
        "• 反应结果：敌方上楼露头至被击倒耗时约 750ms（18–22 帧），期间弹药保持 14/40（0 发未开枪、0 伤）。",
        "• 跨局对照：33Svan 在 R10（+118 伤）与 R11（+82 伤）具备近战开枪能力，但跨 5 案首枪率仍仅 40%。",
    ]
    by = y + 66
    for b in bullets:
        draw.text((PAD + 26, by), b, font=f_reg(19), fill=TEXT)
        by += 36

    by += 10
    ev_r04 = ROOT_DIR / "evidence/deep_audit/defense_cases/R04_TEC_33Svan_26s_footstep_audit.jpg"
    h_r = paste_fit(img, ev_r04, PAD + 26, by, CW - 52, max_h=640)
    draw.rectangle((PAD + 26, by, W - PAD - 26, by + h_r), outline=BORDER, width=2)
    y += 815

    return save_both(img, y + 16, "XHS_PEL_DeepDive_2_Defense_Micro.png")


def build_card3_loadout_vehicle() -> Path:
    W, PAD = 1080, 42
    CW = W - 2 * PAD
    img = Image.new("RGB", (W, 2000), BG)
    draw = ImageDraw.Draw(img)
    y = 36

    # Header
    draw_rounded(draw, (PAD, y, W - PAD, y + 148), 20, CARD, BORDER, 2)
    draw.rectangle((PAD + 24, y + 26, PAD + 32, y + 76), fill=ACCENT)
    draw.text((PAD + 46, y + 20), "专题三：装备标准化产出 & 扫车/零伤普查", font=f_bold(35), fill=TEXT)
    draw_rounded(draw, (W - PAD - 106, y + 24, W - PAD - 24, y + 64), 12, SUBCARD, ACCENT, 2)
    draw.text((W - PAD - 86, y + 30), "3 / 3", font=f_bold(22), fill=ACCENT)
    draw.text((PAD + 46, y + 76), "8x 像素黄杠防具复核 + 全 8 局 168 个未展开 POV 弹药候选全筛", font=f_reg(21), fill=MUTED)
    y += 170

    # Block 1: Loadout & Gear-to-Damage (8x verified)
    draw_rounded(draw, (PAD, y, W - PAD, y + 552), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 20), "一、三人装备结构与「每点装备分伤害转化」（8x 像素复核）", font=f_bold(25), fill=TEXT)
    draw.text((PAD + 26, y + 58), "装备分 = 头盔 + 护甲 + 连狙(2) + 高倍镜(1.5) + DBS/机枪(1)，R08 mingskr 缺失与 R12 33Svan DNP 剔除", font=f_reg(17), fill=MUTED)

    headers = [("选手", 190), ("含三级防具", 145), ("连狙携带率", 150), ("DBS/机枪", 130), ("均装备分", 125), ("伤/装备分", 190)]
    ty = y + 98
    x = PAD + 26
    draw.rectangle((PAD + 20, ty - 4, W - PAD - 20, ty + 32), fill=SUBCARD)
    for ht, hw in headers:
        draw.text((x, ty + 2), ht, font=f_bold(18), fill=ACCENT)
        x += hw
    ty += 44

    lo_rows = [
        ("JDG·Paraboy", "37.5% (3/8)", "100% (8/8)", "0% (0/8)", "7.81", "64.50 伤/分", C_PB),
        ("4AM·mingskr", "28.6% (2/7)", "100% (7/7)", "0% (0/7)", "6.93", "47.32 伤/分", C_MK),
        ("TEC·33Svan", "0.0% (0/7)", "14.3% (1/7)", "85.7% (6/7)", "5.79", "22.67 伤/分", C_33),
    ]
    for name, lv3, dmr, dbs, gscore, dpg, col in lo_rows:
        x = PAD + 26
        vals = [name, lv3, dmr, dbs, gscore, dpg]
        for idx, (v, (_, hw)) in enumerate(zip(vals, headers)):
            f = f_bold(19) if idx in (0, 5) else f_reg(18)
            c = col if idx in (0, 5) else TEXT
            draw.text((x, ty + 2), v, font=f, fill=c)
            x += hw
        ty += 44

    # Horizontal bars for Damage per Gear Point
    ty += 16
    draw.text((PAD + 26, ty), "标准化装备效率对照（已扣除装备分差异，避免「装备差导致伤害低」偏差）：", font=f_bold(19), fill=TEXT)
    ty += 38
    for lbl, val, col in [("JDG·Paraboy", 64.50, C_PB), ("4AM·mingskr", 47.32, C_MK), ("TEC·33Svan", 22.67, C_33)]:
        draw.text((PAD + 26, ty + 4), lbl, font=f_bold(20), fill=TEXT)
        bx0, bw = PAD + 195, 580
        draw_rounded(draw, (bx0, ty + 4, bx0 + bw, ty + 32), 8, SUBCARD, BORDER, 1)
        draw_rounded(draw, (bx0, ty + 4, bx0 + int(bw * (val / 70.0)), ty + 32), 8, col)
        draw.text((bx0 + bw + 14, ty + 4), f"{val:.2f} 伤/分", font=f_bold(20), fill=col)
        ty += 46

    draw.text((PAD + 26, ty + 4), "赛场机制注：PEL 电竞模式禁用信号枪/商店且空投仅掉武器，三级防具主要靠落地搜点与淘汰舔包获取；", font=f_reg(17), fill=MUTED)
    draw.text((PAD + 26, ty + 28), "即便按真实装备分归一化（已扣除防具差异），33Svan 每点装备分仍仅产出 22.67 伤害（约 Paraboy 的 1/3）。", font=f_reg(17), fill=TEXT)
    y += 574

    # Block 2: Vehicle Spray & 0-dmg Sweep
    draw_rounded(draw, (PAD, y, W - PAD, y + 530), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 20), "二、全 8 局 168 候选定向扫车与新增零伤窗口普查", font=f_bold(25), fill=TEXT)

    draw_rounded(draw, (PAD + 26, y + 64, W - PAD - 26, y + 140), 12, SUBCARD, BORDER, 1)
    draw.text((PAD + 42, y + 74), "小样本透明声明：全 8 局共核实 3 次移动载具扫车（n = 3，不作夸大统计推断）；", font=f_bold(18), fill=ACCENT)
    draw.text((PAD + 42, y + 104), "同时新发现 33Svan 在 R08/R09 存在 2 次对活体目标 0 伤扫射（新增 29 发 0 伤弹药）。", font=f_reg(18), fill=TEXT)

    vs_rows = [
        ("VS_01 · R08 15:24", "33Svan", "红点 M249 扫移动车", "34 发 → +80 伤 / 1 助", C_PB),
        ("VS_02 · R08 16:01", "33Svan", "3x M416 车窗扫烟区目标", "6 发 → 0 伤", C_33),
        ("VS_03 · R09 16:06", "33Svan", "6x M416 远距扫移动车", "9 发 → 0 伤（车逃脱）", C_33),
        ("VS_04 · R09 16:10", "33Svan", "6x M416 扫下车移动敌", "14 发 → 0 伤", C_33),
        ("VS_05 · R10 08:30", "Paraboy", "4x 连狙扫山坡移动车", "12 发 → 0 伤（车逃脱）", MUTED),
    ]
    vy = y + 162
    for vid, pl, desc, res, col in vs_rows:
        draw_rounded(draw, (PAD + 26, vy, W - PAD - 26, vy + 58), 10, SUBCARD, BORDER, 1)
        draw.text((PAD + 42, vy + 16), vid, font=f_bold(18), fill=ACCENT)
        draw.text((PAD + 235, vy + 16), pl, font=f_bold(18), fill=TEXT)
        draw.text((PAD + 340, vy + 16), desc, font=f_reg(18), fill=TEXT)
        draw.text((W - PAD - 275, vy + 16), res, font=f_bold(18), fill=col)
        vy += 68

    y += 552

    # XHS-safe subtle academic footer (no https://, no CTA box)
    draw.line((PAD + 10, y + 8, W - PAD - 10, y + 8), fill=BORDER, width=1)
    draw.text((PAD + 14, y + 22), "开源代码、全套 CSV 与交互式逐帧看板：GitHub 检索 PELAnalysis123 / pel-performance-analysis", font=f_reg(16), fill=MUTED)
    draw.text((PAD + 14, y + 48), "说明：样本仅覆盖 2026 PEL 刺激杯突围赛首轮 8 局公开主队流（R04–R06, R08–R12），仅讨论可验证数据，缺失与 DNP 不计零。", font=f_reg(15), fill=(110, 126, 150))
    y += 88

    return save_both(img, y, "XHS_PEL_DeepDive_3_Loadout_Vehicle.png")


def main():
    build_card1_b4()
    build_card2_defense()
    build_card3_loadout_vehicle()


if __name__ == "__main__":
    main()
