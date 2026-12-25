"""Generate a high-DPI 1080px-wide Xiaohongshu (小红书) long infographic PNG
for the 3-player neutral public edition (TEC·33Svan / 4AM·mingskr / JDG·Paraboy).
"""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parents[2]
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

BG = (11, 17, 32)
CARD = (21, 31, 50)
SUBCARD = (15, 23, 42)
BORDER = (40, 56, 82)
TEXT = (248, 250, 252)
MUTED = (148, 163, 184)
ACCENT = (56, 189, 248)
C_PB = (34, 197, 94)    # Paraboy green
C_MK = (245, 158, 11)   # mingskr amber
C_33 = (239, 68, 68)    # 33Svan red


def f_bold(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD, size, index=2)  # index 2 = SC in NotoSansCJK


def f_reg(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_REG, size, index=2)


def draw_rounded(draw: ImageDraw.ImageDraw, xy, radius: int, fill, outline=None, width: int = 1):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    lines = []
    cur = ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        test = cur + ch
        if draw.textlength(test, font=font) <= max_w:
            cur = test
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def paste_fit(canvas: Image.Image, img_path: Path, x: int, y: int, target_w: int) -> int:
    im = Image.open(img_path).convert("RGB")
    scale = target_w / im.width
    th = int(im.height * scale)
    im = im.resize((target_w, th), Image.Resampling.LANCZOS)
    canvas.paste(im, (x, y))
    return th


def build_long_image() -> Path:
    W = 1080
    PAD = 44
    CW = W - 2 * PAD  # 992

    # First pass / generous height, then crop cleanly to actual content bottom
    H_MAX = 4200
    img = Image.new("RGB", (W, H_MAX), BG)
    draw = ImageDraw.Draw(img)

    y = 48

    # === 1. HEADER ===
    draw_rounded(draw, (PAD, y, W - PAD, y + 235), 20, CARD, BORDER, 2)
    draw.rectangle((PAD + 28, y + 32, PAD + 36, y + 86), fill=ACCENT)
    draw.text((PAD + 52, y + 26), "PEL 2026 刺激杯突围赛首轮", font=f_bold(42), fill=TEXT)
    draw.text((PAD + 52, y + 84), "三名架枪／自由人选手 8 局过程数据定量对比", font=f_bold(30), fill=ACCENT)
    draw.text(
        (PAD + 52, y + 134),
        "对象：TEC·33Svan  vs  4AM·mingskr  vs  JDG·Paraboy",
        font=f_reg(24),
        fill=TEXT,
    )
    draw.text(
        (PAD + 52, y + 174),
        "数据来源：B 站 720p 原始主队流（R04–R06, R08–R12）· 逐秒 HUD 扫描 + 视觉复核",
        font=f_reg(20),
        fill=MUTED,
    )
    y += 262

    # === 2. CORE KPI CARDS ===
    draw_rounded(draw, (PAD, y, W - PAD, y + 575), 20, CARD, BORDER, 2)
    draw.text((PAD + 28, y + 24), "一、全 8 局核心结果汇总（缺失与 DNP 均不计零）", font=f_bold(28), fill=TEXT)

    players = [
        ("JDG · Paraboy", "自由人/架枪 · 8出场/0 DNP", "503.9", "CI 283–749", "24 淘汰 / 5 助", "KD 4.00 (含荣都 3.00)", "生存 21.5分 · DPM 23.47", C_PB),
        ("4AM · mingskr", "传统架枪手 · 8出场 (7伤观测)", "327.9", "CI 113–601", "10 淘汰 / 3 助", "KD 1.43 (含荣都 1.25)", "生存 17.5分 · DPM 18.10", C_MK),
        ("TEC · 33Svan", "传统架枪手 · 7出场/1 DNP", "131.1", "CI 65–207", "3 淘汰 / 1 助", "KD 0.43 (含荣都 0.38)", "生存 18.9分 · DPM 6.94", C_33),
    ]
    card_w = (CW - 56 - 28) // 3
    cy = y + 76
    for idx, (name, role, adr, ci, ea, kd, surv, col) in enumerate(players):
        cx0 = PAD + 28 + idx * (card_w + 14)
        cx1 = cx0 + card_w
        draw_rounded(draw, (cx0, cy, cx1, cy + 250), 14, SUBCARD, col, 2)
        draw.text((cx0 + 16, cy + 16), name, font=f_bold(24), fill=col)
        draw.text((cx0 + 16, cy + 50), role, font=f_reg(16), fill=MUTED)
        draw.text((cx0 + 16, cy + 82), adr, font=f_bold(46), fill=TEXT)
        draw.text((cx0 + 150, cy + 104), "ADR", font=f_reg(18), fill=MUTED)
        draw.text((cx0 + 16, cy + 138), f"95% {ci}", font=f_reg(16), fill=MUTED)
        draw.text((cx0 + 16, cy + 166), f"{ea} · {kd}", font=f_reg(16), fill=TEXT)
        draw.text((cx0 + 16, cy + 196), surv, font=f_reg(16), fill=TEXT)

    # Bar chart: ADR & DPM
    by = cy + 274
    draw.text((PAD + 28, by), "场均伤害 ADR 与每分钟伤害 DPM 直观对照（共同 7 局敏感性：558.0 / 326.8 / 131.1）", font=f_reg(20), fill=MUTED)
    by += 38
    bar_items = [
        ("JDG·Paraboy", 503.9, 23.47, C_PB),
        ("4AM·mingskr", 327.9, 18.10, C_MK),
        ("TEC·33Svan", 131.1, 6.94, C_33),
    ]
    for label, adr_v, dpm_v, col in bar_items:
        draw.text((PAD + 28, by + 4), label, font=f_bold(22), fill=TEXT)
        bx0 = PAD + 195
        bw_max = CW - 225 - 195
        draw_rounded(draw, (bx0, by + 4, bx0 + bw_max, by + 34), 8, SUBCARD, BORDER, 1)
        fill_w = max(20, int(bw_max * (adr_v / 560.0)))
        draw_rounded(draw, (bx0, by + 4, bx0 + fill_w, by + 34), 8, col)
        draw.text((bx0 + bw_max + 16, by + 4), f"{adr_v:.1f}  (DPM {dpm_v:.1f})", font=f_bold(20), fill=col)
        by += 52
    y += 602

    # === 3. 8-ROUND MATRIX ===
    draw_rounded(draw, (PAD, y, W - PAD, y + 510), 20, CARD, BORDER, 2)
    draw.text((PAD + 28, y + 24), "二、逐局伤害明细矩阵（R01–R03、R07 因公共流客观排除）", font=f_bold(28), fill=TEXT)

    cols = [PAD + 28, PAD + 135, PAD + 275, PAD + 510, PAD + 745]
    headers = ["局次", "地图", "TEC·33Svan", "4AM·mingskr", "JDG·Paraboy"]
    ty = y + 76
    draw.rectangle((PAD + 20, ty - 6, W - PAD - 20, ty + 36), fill=SUBCARD)
    for cx, htxt in zip(cols, headers):
        draw.text((cx, ty), htxt, font=f_bold(21), fill=MUTED)
    ty += 46

    matrix_rows = [
        ("R04", "海岛", "0", "0", "927 (吃鸡)"),
        ("R05", "海岛", "313", "54", "1,123 (吃鸡)"),
        ("R06", "荣都 (复活)", "72+ (6.9% POV)", "989 (吃鸡)", "578"),
        ("R08", "海岛", "80", "缺失 (公共流)", "316"),
        ("R09", "沙漠", "216", "72", "461"),
        ("R10", "海岛", "155", "276", "431"),
        ("R11", "海岛", "82", "570+", "70"),
        ("R12", "荣都 (复活)", "DNP (路飞替补)", "334+", "125+"),
    ]
    for r_i, row in enumerate(matrix_rows):
        if r_i % 2 == 1:
            draw.rectangle((PAD + 20, ty - 6, W - PAD - 20, ty + 36), fill=(17, 25, 40))
        for j, (cx, val) in enumerate(zip(cols, row)):
            fill = TEXT
            if j == 2 and ("DNP" in val or val == "0"):
                fill = C_33
            elif j == 3 and ("缺失" in val or val == "0"):
                fill = MUTED
            elif "吃鸡" in val:
                fill = C_PB
            draw.text((cx, ty), val, font=f_bold(20) if j == 0 else f_reg(20), fill=fill)
        ty += 46
    y += 536

    # === 4. PROCESS FINDINGS (NEUTRAL BEHAVIORAL ANALYSIS) ===
    draw_rounded(draw, (PAD, y, W - PAD, y + 650), 20, CARD, BORDER, 2)
    draw.text((PAD + 28, y + 24), "三、过程数据拆解：存活 18.9 分钟为何 DPM 仅 6.94？", font=f_bold(28), fill=TEXT)

    bullets = [
        ("1. 生存时长与输出密度显著背离",
         "33Svan 场均生存 18.90 分钟（长于同位架枪手 mingskr 的 17.53 分钟），但每分钟伤害（DPM）仅 6.94，不到 mingskr（18.10）的 40%，不到 Paraboy（23.47）的 30%。"),
        ("2. 开火时的单发伤害并非主要短板，交战频率才是核心差距",
         "在 33Svan 镜头内全部 4 次对人开火窗口（41 发）中均产生了伤害，其中 R05 8 倍连狙 18 发打 +115 伤（6.39 伤/发），接近本样本 Paraboy 连狙均值（6.18 伤/发）。低伤害主要源于整局有效开火与接战次数稀少。"),
        ("3. 关键触发窗中“未开枪”占比达到 1:1",
         "在全部审计交战与队友触发窗口中，33Svan 的开火窗口与未开枪窗口之比为 4:4（mingskr 为 4:2，Paraboy 为 14:4），包括 R04 二楼楼梯口满血三级套 DBS 未开枪被击倒、R05 队友倒地时持 8 倍连狙 20→20 未开枪。"),
        ("4. D 层覆盖率与口径透明边界",
         "三人累计个人 POV 覆盖率为 Paraboy 34.8% (2,569s)、mingskr 24.5% (1,604s)、33Svan 15.2% (1,055s)。导播切镜存在选择偏差，未观察区间不等于未发生；同时缺乏队内语音，本文仅呈现客观行为指标，不对选手心理动机作主观定性。"),
    ]
    py = y + 80
    for title, body in bullets:
        draw.text((PAD + 28, py), title, font=f_bold(23), fill=ACCENT)
        py += 34
        for ln in wrap_text(draw, body, f_reg(20), CW - 56):
            draw.text((PAD + 28, py), ln, font=f_reg(20), fill=TEXT)
            py += 30
        py += 18
    y += 676

    # === 5. EMBEDDED VISUAL EVIDENCE ===
    ev_box_y = y
    ev1 = ROOT_DIR / "evidence/R04/TEC/R04_TEC_HIGHFPS_1914_1917_DBS_fight.jpg"
    ev2 = ROOT_DIR / "evidence/R12/TEC/R12_TEC_lineup_DNP_verify.jpg"
    # Pre-calculate heights
    im1_h = int(Image.open(ev1).height * ((CW - 56) / Image.open(ev1).width)) if ev1.exists() else 0
    im2_h = int(Image.open(ev2).height * ((CW - 56) / Image.open(ev2).width)) if ev2.exists() else 0
    ev_card_h = 90 + (im1_h + 52 if im1_h else 0) + (im2_h + 52 if im2_h else 0)
    draw_rounded(draw, (PAD, ev_box_y, W - PAD, ev_box_y + ev_card_h), 20, CARD, BORDER, 2)
    draw.text((PAD + 28, ev_box_y + 24), "四、关键过程视觉实证样本（完整 33 组见在线交互报告）", font=f_bold(28), fill=TEXT)
    ey = ev_box_y + 76
    if ev1.exists():
        draw.text((PAD + 28, ey), "样本 A：R04 海岛 19:14–19:16 33Svan 满血三级套 DBS 守楼梯未开枪被击倒（弹药 14/40，伤害 0）", font=f_reg(19), fill=MUTED)
        ey += 30
        h1 = paste_fit(img, ev1, PAD + 28, ey, CW - 56)
        ey += h1 + 26
    if ev2.exists():
        draw.text((PAD + 28, ey), "样本 B：R12 荣都收官局 TEC 首发阵容核实（33Svan 未出场记为 DNP，由 TEC·路飞替补）", font=f_reg(19), fill=MUTED)
        ey += 30
        h2 = paste_fit(img, ev2, PAD + 28, ey, CW - 56)
        ey += h2 + 20
    y = ev_box_y + ev_card_h + 28

    # === 6. FOOTER WITH GITHUB PAGES URL ===
    draw_rounded(draw, (PAD, y, W - PAD, y + 215), 20, (14, 30, 52), ACCENT, 2)
    draw.text((PAD + 28, y + 22), "完整交互式数据看板 & 全部 33 组高清证据帧（GitHub Pages 在线浏览）", font=f_bold(24), fill=ACCENT)
    draw.text((PAD + 28, y + 66), "https://pelanalysis123.github.io/pel-performance-analysis/", font=f_bold(26), fill=TEXT)
    draw.text((PAD + 28, y + 114), "开源代码与全套 CSV 数据集：GitHub 搜索 PELAnalysis123/pel-performance-analysis", font=f_reg(20), fill=MUTED)
    draw.text((PAD + 28, y + 154), "说明：本研究仅覆盖 2026 刺激杯突围赛首轮 8 局公开主队流，聚焦可验证数据与技战术讨论。", font=f_reg(18), fill=MUTED)
    y += 255

    # Crop to exact final height
    final_img = img.crop((0, 0, W, y))
    out_repo = ROOT_DIR / "reports/XHS_PEL_3Players_Long_Infographic.png"
    final_img.save(out_repo, format="PNG", optimize=True)
    # Also save to artifact dir for direct user viewing/download
    art_out = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/684df565-70b3-4b8f-8c07-e4a4fb4d368e/XHS_PEL_3Players_Long_Infographic.png")
    final_img.save(art_out, format="PNG", optimize=True)
    print(f"Saved {out_repo} ({final_img.width}x{final_img.height}, {out_repo.stat().st_size//1024} KB)")
    return out_repo


if __name__ == "__main__":
    build_long_image()
