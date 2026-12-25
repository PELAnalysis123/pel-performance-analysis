"""Generate two Xiaohongshu-friendly ~3:4 high-DPI vertical cards (1080x~1480 each)
for the 3-player neutral public edition (TEC·33Svan / 4AM·mingskr / JDG·Paraboy)
to avoid Xiaohongshu aggressive long-image compression.
"""

from __future__ import annotations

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


def f_bold(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD, size, index=2)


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


def build_part1() -> Path:
    W, PAD = 1080, 42
    CW = W - 2 * PAD
    img = Image.new("RGB", (W, 2000), BG)
    draw = ImageDraw.Draw(img)
    y = 38

    # Header (1/2)
    draw_rounded(draw, (PAD, y, W - PAD, y + 215), 20, CARD, BORDER, 2)
    draw.rectangle((PAD + 26, y + 28, PAD + 34, y + 80), fill=ACCENT)
    draw.text((PAD + 48, y + 22), "PEL 2026 刺激杯突围赛首轮", font=f_bold(40), fill=TEXT)
    draw_rounded(draw, (W - PAD - 108, y + 26, W - PAD - 24, y + 66), 12, SUBCARD, ACCENT, 2)
    draw.text((W - PAD - 88, y + 32), "1 / 3", font=f_bold(22), fill=ACCENT)
    draw.text((PAD + 48, y + 76), "三名架枪／自由人选手 8 局过程数据定量对比", font=f_bold(28), fill=ACCENT)
    draw.text((PAD + 48, y + 122), "对象：TEC·33Svan  vs  4AM·mingskr  vs  JDG·Paraboy", font=f_reg(23), fill=TEXT)
    draw.text((PAD + 48, y + 160), "来源：B 站 720p 原始主队流（R04–R06, R08–R12）· 逐秒 HUD 扫描 + 视觉复核", font=f_reg(19), fill=MUTED)
    y += 238

    # Section 1: KPI Cards + Bar Chart
    draw_rounded(draw, (PAD, y, W - PAD, y + 560), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 22), "一、全 8 局核心结果汇总（缺失与 DNP 均不计零）", font=f_bold(27), fill=TEXT)

    players = [
        ("JDG · Paraboy", "自由人/架枪 · 8出场/0 DNP", "503.9", "CI 283–749", "24 淘汰 / 5 助", "KD 4.00 (含荣都 3.00)", "生存 21.5分 · DPM 23.47", C_PB),
        ("4AM · mingskr", "传统架枪手 · 8出场 (7伤观测)", "327.9", "CI 113–601", "10 淘汰 / 3 助", "KD 1.43 (含荣都 1.25)", "生存 17.5分 · DPM 18.10", C_MK),
        ("TEC · 33Svan", "传统架枪手 · 7出场/1 DNP", "131.1", "CI 65–207", "3 淘汰 / 1 助", "KD 0.43 (含荣都 0.38)", "生存 18.9分 · DPM 6.94", C_33),
    ]
    card_w = (CW - 52 - 28) // 3
    cy = y + 72
    for idx, (name, role, adr, ci, ea, kd, surv, col) in enumerate(players):
        cx0 = PAD + 26 + idx * (card_w + 14)
        cx1 = cx0 + card_w
        draw_rounded(draw, (cx0, cy, cx1, cy + 244), 14, SUBCARD, col, 2)
        draw.text((cx0 + 16, cy + 14), name, font=f_bold(24), fill=col)
        draw.text((cx0 + 16, cy + 48), role, font=f_reg(16), fill=MUTED)
        draw.text((cx0 + 16, cy + 78), adr, font=f_bold(45), fill=TEXT)
        draw.text((cx0 + 148, cy + 100), "ADR", font=f_reg(18), fill=MUTED)
        draw.text((cx0 + 16, cy + 134), f"95% {ci}", font=f_reg(16), fill=MUTED)
        draw.text((cx0 + 16, cy + 162), f"{ea} · {kd}", font=f_reg(16), fill=TEXT)
        draw.text((cx0 + 16, cy + 192), surv, font=f_reg(16), fill=TEXT)

    by = cy + 266
    draw.text((PAD + 26, by), "场均伤害 ADR 与每分钟伤害 DPM 直观对照（共同 7 局敏感性：558.0 / 326.8 / 131.1）", font=f_reg(19), fill=MUTED)
    by += 36
    for label, adr_v, dpm_v, col in [("JDG·Paraboy", 503.9, 23.47, C_PB), ("4AM·mingskr", 327.9, 18.10, C_MK), ("TEC·33Svan", 131.1, 6.94, C_33)]:
        draw.text((PAD + 26, by + 4), label, font=f_bold(22), fill=TEXT)
        bx0 = PAD + 190
        bw_max = CW - 220 - 190
        draw_rounded(draw, (bx0, by + 4, bx0 + bw_max, by + 34), 8, SUBCARD, BORDER, 1)
        fill_w = max(20, int(bw_max * (adr_v / 560.0)))
        draw_rounded(draw, (bx0, by + 4, bx0 + fill_w, by + 34), 8, col)
        draw.text((bx0 + bw_max + 14, by + 4), f"{adr_v:.1f} (DPM {dpm_v:.1f})", font=f_bold(20), fill=col)
        by += 50
    y += 582

    # Section 2: 8-Round Matrix
    draw_rounded(draw, (PAD, y, W - PAD, y + 515), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 22), "二、逐局伤害明细矩阵（R01–R03、R07 因公共流客观排除）", font=f_bold(27), fill=TEXT)

    cols = [PAD + 28, PAD + 132, PAD + 272, PAD + 508, PAD + 744]
    headers = ["局次", "地图", "TEC·33Svan", "4AM·mingskr", "JDG·Paraboy"]
    ty = y + 72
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

    draw.text((PAD + 26, y + 480), "左滑查看图 2：过程数据拆解、高清视觉实证截图与在线交互看板网址 →", font=f_reg(19), fill=ACCENT)
    y += 552

    final = img.crop((0, 0, W, y))
    out_repo = ROOT_DIR / "reports/XHS_PEL_Part1_Overview_Matrix.png"
    final.save(out_repo, format="PNG", optimize=True)
    final.save(ART_DIR / out_repo.name, format="PNG", optimize=True)
    print(f"Saved Part 1: {out_repo} ({final.width}x{final.height}, {out_repo.stat().st_size//1024} KB)")
    return out_repo


def build_part2() -> Path:
    W, PAD = 1080, 42
    CW = W - 2 * PAD
    img = Image.new("RGB", (W, 2400), BG)
    draw = ImageDraw.Draw(img)
    y = 38

    # Compact Header (2/2)
    draw_rounded(draw, (PAD, y, W - PAD, y + 106), 18, CARD, BORDER, 2)
    draw.rectangle((PAD + 26, y + 24, PAD + 34, y + 78), fill=ACCENT)
    draw.text((PAD + 48, y + 20), "PEL 2026 刺激杯突围赛首轮 · 过程拆解与视觉实证", font=f_bold(30), fill=TEXT)
    draw.text((PAD + 48, y + 64), "TEC·33Svan vs 4AM·mingskr vs JDG·Paraboy（全 8 局）", font=f_reg(20), fill=MUTED)
    draw_rounded(draw, (W - PAD - 108, y + 32, W - PAD - 24, y + 72), 12, SUBCARD, ACCENT, 2)
    draw.text((W - PAD - 88, y + 38), "2 / 3", font=f_bold(22), fill=ACCENT)
    y += 128

    # Section 3: Process Breakdown
    draw_rounded(draw, (PAD, y, W - PAD, y + 630), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 22), "三、过程数据拆解：存活 18.9 分钟为何 DPM 仅 6.94？", font=f_bold(27), fill=TEXT)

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
    py = y + 76
    for title, body in bullets:
        draw.text((PAD + 26, py), title, font=f_bold(22), fill=ACCENT)
        py += 32
        for ln in wrap_text(draw, body, f_reg(19), CW - 52):
            draw.text((PAD + 26, py), ln, font=f_reg(19), fill=TEXT)
            py += 29
        py += 16
    y += 652

    # Section 4: Visual Evidence
    ev1 = ROOT_DIR / "evidence/R04/TEC/R04_TEC_HIGHFPS_1914_1917_DBS_fight.jpg"
    ev2 = ROOT_DIR / "evidence/R12/TEC/R12_TEC_lineup_DNP_verify.jpg"
    im1_h = int(Image.open(ev1).height * ((CW - 52) / Image.open(ev1).width)) if ev1.exists() else 0
    im2_h = int(Image.open(ev2).height * ((CW - 52) / Image.open(ev2).width)) if ev2.exists() else 0
    ev_card_h = 114 + (im1_h + 48 if im1_h else 0) + (im2_h + 48 if im2_h else 0)
    draw_rounded(draw, (PAD, y, W - PAD, y + ev_card_h), 20, CARD, BORDER, 2)
    draw.text((PAD + 26, y + 22), "四、关键过程视觉实证样本（完整 33 组见在线交互报告）", font=f_bold(27), fill=TEXT)
    ey = y + 72
    if ev1.exists():
        draw.text((PAD + 26, ey), "样本 A：R04 海岛 19:14–19:16 33Svan 满血三级套 DBS 守楼梯未开枪被击倒（弹药 14/40，伤害 0）", font=f_reg(18), fill=MUTED)
        ey += 28
        ey += paste_fit(img, ev1, PAD + 26, ey, CW - 52) + 22
    if ev2.exists():
        draw.text((PAD + 26, ey), "样本 B：R12 荣都收官局 TEC 首发阵容核实（33Svan 未出场记为 DNP，由 TEC·路飞替补）", font=f_reg(18), fill=MUTED)
        ey += 28
        ey += paste_fit(img, ev2, PAD + 26, ey, CW - 52) + 20
    draw.text((PAD + 26, ey), "左滑查看图 3：GitHub Pages 在线交互看板实拍预览与访问网址 →", font=f_reg(19), fill=ACCENT)
    y += ev_card_h + 36

    final = img.crop((0, 0, W, y))
    out_repo = ROOT_DIR / "reports/XHS_PEL_Part2_Process_Evidence.png"
    final.save(out_repo, format="PNG", optimize=True)
    final.save(ART_DIR / out_repo.name, format="PNG", optimize=True)
    print(f"Saved Part 2: {out_repo} ({final.width}x{final.height}, {out_repo.stat().st_size//1024} KB)")
    return out_repo


def build_part3() -> Path:
    W, PAD = 1080, 42
    CW = W - 2 * PAD
    img = Image.new("RGB", (W, 2400), BG)
    draw = ImageDraw.Draw(img)
    y = 38

    # Header (3/3)
    draw_rounded(draw, (PAD, y, W - PAD, y + 116), 18, CARD, BORDER, 2)
    draw.rectangle((PAD + 26, y + 26, PAD + 34, y + 86), fill=ACCENT)
    draw.text((PAD + 48, y + 20), "在线交互式数据看板实拍预览", font=f_bold(34), fill=TEXT)
    draw.text((PAD + 48, y + 68), "支持 8 局 / 共同 7 局切换、选手筛选、33 组高清证据图点击放大与审计附录", font=f_reg(19), fill=MUTED)
    draw_rounded(draw, (W - PAD - 108, y + 36, W - PAD - 24, y + 76), 12, SUBCARD, ACCENT, 2)
    draw.text((W - PAD - 88, y + 42), "3 / 3", font=f_bold(22), fill=ACCENT)
    y += 138

    shot1 = ROOT_DIR / "data/intermediate/dashboard_shots/shot_top.png"
    shot2 = ROOT_DIR / "data/intermediate/dashboard_shots/shot_evidence.png"

    # Preview Card 1: Top Interactive Dashboard
    s1_w = CW - 44
    s1_h = int(Image.open(shot1).height * (s1_w / Image.open(shot1).width))
    # Cap height cleanly so Part 3 stays ~3:4-1:1.5 mobile-friendly
    c1_h = 74 + s1_h + 22
    draw_rounded(draw, (PAD, y, W - PAD, y + c1_h), 18, CARD, BORDER, 2)
    draw.text((PAD + 22, y + 18), "视图 1：多维筛选看板（全 8 局 / 共同 7 局敏感性 / 单局 / 单选手联动）", font=f_bold(22), fill=ACCENT)
    paste_fit(img, shot1, PAD + 22, y + 60, s1_w)
    draw.rectangle((PAD + 22, y + 60, PAD + 22 + s1_w, y + 60 + s1_h), outline=BORDER, width=2)
    y += c1_h + 20

    # Preview Card 2: Clickable Evidence Gallery
    s2_h = int(Image.open(shot2).height * (s1_w / Image.open(shot2).width))
    c2_h = 74 + s2_h + 22
    draw_rounded(draw, (PAD, y, W - PAD, y + c2_h), 18, CARD, BORDER, 2)
    draw.text((PAD + 22, y + 18), "视图 2：全部 33 组射击窗口证据图库（网页内任意缩略图支持点击高清放大）", font=f_bold(22), fill=ACCENT)
    paste_fit(img, shot2, PAD + 22, y + 60, s1_w)
    draw.rectangle((PAD + 22, y + 60, PAD + 22 + s1_w, y + 60 + s2_h), outline=BORDER, width=2)
    y += c2_h + 22

    # Prominent Footer with GitHub Pages URL
    draw_rounded(draw, (PAD, y, W - PAD, y + 204), 20, (14, 30, 52), ACCENT, 2)
    draw.text((PAD + 26, y + 20), "浏览器打开即可交互查看（无需下载，电脑/手机均可访问）", font=f_bold(23), fill=ACCENT)
    draw.text((PAD + 26, y + 62), "https://pelanalysis123.github.io/pel-performance-analysis/", font=f_bold(25), fill=TEXT)
    draw.text((PAD + 26, y + 108), "开源代码与全套 CSV 数据集：GitHub 搜索 PELAnalysis123/pel-performance-analysis", font=f_reg(19), fill=MUTED)
    draw.text((PAD + 26, y + 146), "说明：本研究仅覆盖 2026 刺激杯突围赛首轮 8 局公开主队流，聚焦可验证数据与技战术讨论。", font=f_reg(18), fill=MUTED)
    y += 238

    final = img.crop((0, 0, W, y))
    out_repo = ROOT_DIR / "reports/XHS_PEL_Part3_Dashboard_Preview.png"
    final.save(out_repo, format="PNG", optimize=True)
    final.save(ART_DIR / out_repo.name, format="PNG", optimize=True)
    print(f"Saved Part 3: {out_repo} ({final.width}x{final.height}, {out_repo.stat().st_size//1024} KB)")
    return out_repo


if __name__ == "__main__":
    build_part1()
    build_part2()
    build_part3()
