#!/usr/bin/env python3
"""Render 2 Informetrics figures from scratch/informetrics_metrics.json:
  1. docs/files/informetrics_fig1_laws.png (Lotka log-log fit + Lorenz/Pareto concentration)
  2. docs/files/informetrics_fig2_obsolescence.png (Post-successor decay half-life curves + Bradford 3-zone)
"""

from __future__ import annotations

import html
import json
import math
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
METRICS_JSON = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/8319464a-dc00-45d1-a0ee-7e30b17fbddf/scratch/informetrics_metrics.json")
OUT_DIR = REPO_ROOT / "docs" / "files"

BG = "#FAF8F5"
INK = "#1F2328"
MUTED = "#5C636E"
GRID = "#E6E0D7"
AXIS = "#C8BFB2"

COBALT = "#2573D4"
NAVY = "#1A3A6B"
TERRA = "#E06328"
AMBER = "#D9922B"
SAGE = "#2F8B78"
PLUM = "#7A499E"
ROSE = "#C4454B"
STONE = "#B8B0A4"


def esc(s: str) -> str:
    return html.escape(str(s))


def wrap_html(svg: str, width: int, height: int) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html, body {{
    width: {width}px; height: {height}px; overflow: hidden;
    background: {BG};
    font-family: "Noto Serif CJK SC", "Noto Sans CJK SC", Georgia, serif;
    -webkit-font-smoothing: antialiased;
  }}
  svg {{ display: block; width: {width}px; height: {height}px; }}
  text {{ font-family: "Noto Serif CJK SC", "Noto Sans CJK SC", Georgia, serif; }}
</style>
</head>
<body>{svg}</body>
</html>"""


def render_png(svg: str, width: int, height: int, out_path: Path) -> None:
    with tempfile.TemporaryDirectory() as td:
        html_path = Path(td) / "fig.html"
        html_path.write_text(wrap_html(svg, width, height), encoding="utf-8")
        cmd = [
            "google-chrome",
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--window-size={width},{height}",
            "--force-device-scale-factor=2",
            f"--screenshot={out_path}",
            f"file://{html_path}",
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Rendered {out_path} ({width*2}x{height*2}px)")


def render_fig1_laws(data: dict, out_path: Path) -> None:
    W, H = 1280, 620
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">']
    p.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    p.append(f'<text x="48" y="48" font-size="23" font-weight="700" fill="{INK}">经典信息计量定律检验：洛特卡幂律分布（α=2.12）与极端洛伦兹集中度</text>')
    p.append(f'<text x="48" y="75" font-size="13.5" fill="{MUTED}">基于 35 个开源大模型品牌清洁应用层（N=245,321 模型，64,295 作者）的作者生产力与影响力集中度实证</text>')

    # LEFT PANEL: Lotka's Law log-log plot
    lx0, lx1 = 108, 600
    ly0, ly1 = 135, 520
    p.append(f'<text x="48" y="114" font-size="16" font-weight="700" fill="{INK}">A. 洛特卡定律拟合（双对数坐标：产出模型数 vs. 作者数）</text>')

    # Log10 ranges: x in [0, 2.0] (1 to 100), y in [0, 5.0] (1 to 100,000)
    def lx_at(v: float) -> float:
        return lx0 + (math.log10(v) / 2.0) * (lx1 - lx0)

    def ly_at(v: float) -> float:
        return ly1 - (math.log10(max(1.0, v)) / 5.0) * (ly1 - ly0)

    for xv in (1, 2, 5, 10, 20, 50, 100):
        xx = lx_at(xv)
        p.append(f'<line x1="{xx:.1f}" y1="{ly0}" x2="{xx:.1f}" y2="{ly1}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<text x="{xx:.1f}" y="{ly1 + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{xv}</text>')
    for yv in (1, 10, 100, 1000, 10000, 100000):
        yy = ly_at(yv)
        p.append(f'<line x1="{lx0}" y1="{yy:.1f}" x2="{lx1}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        lbl = f"{yv:,}" if yv < 10000 else f"{yv//1000}k"
        p.append(f'<text x="{lx0 - 8}" y="{yy + 4:.1f}" text-anchor="end" font-size="11.5" fill="{MUTED}">{lbl}</text>')

    p.append(f'<text x="{(lx0+lx1)/2:.1f}" y="{ly1 + 42}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{INK}">作者发布的清洁应用模型数 n（对数刻度）</text>')
    p.append(f'<text x="58" y="{(ly0+ly1)/2:.1f}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{INK}" transform="rotate(-90 58 {(ly0+ly1)/2:.1f})">对应作者人数 f(n)（对数刻度）</text>')

    # Plot OLS fit line for clean_app (y = C / x^alpha)
    cl = data["lotka"]["clean_app"]
    alpha = cl["lotka_alpha"]
    C = cl["lotka_C"]
    x_s, x_e = 1.0, 60.0
    p.append(f'<line x1="{lx_at(x_s):.1f}" y1="{ly_at(C / (x_s**alpha)):.1f}" x2="{lx_at(x_e):.1f}" y2="{ly_at(C / (x_e**alpha)):.1f}" stroke="{TERRA}" stroke-width="2.5" stroke-dasharray="6,4"/>')

    # Plot raw_all points (grey) and clean_app points (cobalt)
    for xv, yv in data["lotka"]["raw_all"]["freq_points_sample"]:
        if 1 <= xv <= 100 and yv >= 1:
            p.append(f'<circle cx="{lx_at(xv):.1f}" cy="{ly_at(yv):.1f}" r="3.2" fill="{STONE}" fill-opacity="0.7"/>')
    for xv, yv in cl["freq_points_sample"]:
        if 1 <= xv <= 100 and yv >= 1:
            p.append(f'<circle cx="{lx_at(xv):.1f}" cy="{ly_at(yv):.1f}" r="4.2" fill="{COBALT}" stroke="#FFF" stroke-width="0.9"/>')

    # Callout box inside Panel A
    p.append(f'<rect x="330" y="150" width="256" height="96" rx="6" fill="#F2ECE3" stroke="{GRID}"/>')
    p.append(f'<text x="344" y="173" font-size="12.5" font-weight="700" fill="{COBALT}">清洁应用层拟合：α = {alpha:.3f}</text>')
    p.append(f'<text x="344" y="193" font-size="12" fill="{INK}">决定系数 R² = {cl["lotka_r2"]:.4f}</text>')
    p.append(f'<text x="344" y="213" font-size="12" fill="{INK}">仅发 1 仓作者占比：{cl["one_model_share_pct"]:.2f}%</text>')
    p.append(f'<text x="344" y="233" font-size="11" fill="{MUTED}">（高度逼近经典洛特卡理论值 60.79%）</text>')

    # Divider
    p.append(f'<line x1="646" y1="108" x2="646" y2="565" stroke="{GRID}" stroke-width="1.5"/>')

    # RIGHT PANEL: Lorenz Curves (Downloads vs Likes)
    rx0, rx1 = 720, 1215
    ry0, ry1 = 135, 520
    p.append(f'<text x="680" y="114" font-size="16" font-weight="700" fill="{INK}">B. 影响力分配洛伦兹曲线：下载量 vs. 点赞数</text>')

    def rx_at(u: float) -> float:
        return rx0 + u * (rx1 - rx0)

    def ry_at(v: float) -> float:
        return ry1 - v * (ry1 - ry0)

    for t in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        gx, gy = rx_at(t), ry_at(t)
        p.append(f'<line x1="{gx:.1f}" y1="{ry0}" x2="{gx:.1f}" y2="{ry1}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<line x1="{rx0}" y1="{gy:.1f}" x2="{rx1}" y2="{gy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<text x="{gx:.1f}" y="{ry1 + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{int(t*100)}%</text>')
        p.append(f'<text x="{rx0 - 8}" y="{gy + 4:.1f}" text-anchor="end" font-size="11.5" fill="{MUTED}">{int(t*100)}%</text>')

    # Line of equality
    p.append(f'<line x1="{rx0}" y1="{ry1}" x2="{rx1}" y2="{ry0}" stroke="{AXIS}" stroke-width="1.5" stroke-dasharray="5,4"/>')
    p.append(f'<text x="{rx_at(0.45):.1f}" y="{ry_at(0.50):.1f}" font-size="11" fill="{MUTED}" transform="rotate(-38 {rx_at(0.45):.1f} {ry_at(0.50):.1f})">绝对均等线 (Gini=0)</text>')

    cc = data["concentration"]["clean_app"]
    for key, col, lbl, sw in [
        ("lorenz_dl", TERRA, "累计下载量", 3.0),
        ("lorenz_likes", COBALT, "点赞数 (likes)", 2.6),
    ]:
        pts = cc[key]
        dpath = " ".join(f"{'M' if i == 0 else 'L'}{rx_at(u):.1f},{ry_at(v):.1f}" for i, (u, v) in enumerate(pts))
        p.append(f'<path d="{dpath}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linejoin="round"/>')

    # Callout box inside Panel B
    p.append(f'<rect x="742" y="150" width="315" height="104" rx="6" fill="#F2ECE3" stroke="{GRID}"/>')
    p.append(f'<text x="756" y="173" font-size="12.5" font-weight="700" fill="{TERRA}">下载量：Gini = {cc["gini_dl"]:.4f} | HHI = {cc["hhi_dl"]:.4f}</text>')
    p.append(f'<text x="756" y="193" font-size="11.5" fill="{INK}">Top 1% 模型占 {cc["top1_dl_pct"]:.1f}% 下载（Top 20% 占 {cc["top20_dl_pct"]:.1f}%）</text>')
    p.append(f'<text x="756" y="217" font-size="12.5" font-weight="700" fill="{COBALT}">点赞数：Gini = {cc["gini_likes"]:.4f} | HHI = {cc["hhi_likes"]:.4f}</text>')
    p.append(f'<text x="756" y="237" font-size="11.5" fill="{INK}">Top 1% 模型占 {cc["top1_likes_pct"]:.1f}% 点赞，无自动化拉取水分</text>')

    p.append(f'<text x="{(rx0+rx1)/2:.1f}" y="{ry1 + 42}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{INK}">清洁应用模型累计百分比（按指标升序排列）</text>')
    p.append(f'<text x="668" y="{(ry0+ry1)/2:.1f}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{INK}" transform="rotate(-90 668 {(ry0+ry1)/2:.1f})">影响力累计份额</text>')

    p.append(f'<text x="48" y="{H - 16}" font-size="11.5" fill="{MUTED}">注：图 A 灰点为未清洗全样本（含刷量农场，α=2.032），蓝点为清洁应用层（α=2.117）；图 B 展示比经典二八法则更极端的头部垄断。</text>')
    p.append("</svg>")
    render_png("\n".join(p), W, H, out_path)


def render_fig2_obsolescence(data: dict, out_path: Path) -> None:
    W, H = 1280, 620
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">']
    p.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    p.append(f'<text x="48" y="48" font-size="23" font-weight="700" fill="{INK}">信息老化半衰期（1.5 个月）与布拉德福核心区高度集中</text>')
    p.append(f'<text x="48" y="75" font-size="13.5" fill="{MUTED}">普赖斯指数（近 1 年产比）高达 55.94%；34 次换代中 79.4% 的旧代在 9 个月内跌破换代前活跃度一半</text>')

    # LEFT PANEL: Obsolescence / Half-life curves
    lx0, lx1 = 104, 608
    ly0, ly1 = 140, 520
    p.append(f'<text x="48" y="114" font-size="16" font-weight="700" fill="{INK}">A. 下一代发布前后旧代活跃作者衰减曲线（基线=100%）</text>')

    months = list(range(-2, 7))
    max_y = 180.0

    def x_at(m: int) -> float:
        return lx0 + ((m + 2) / 8.0) * (lx1 - lx0)

    def y_at(v: float) -> float:
        return ly1 - (min(max_y, v) / max_y) * (ly1 - ly0)

    for yv in (0, 50, 100, 150):
        yy = y_at(yv)
        dash = ' stroke-dasharray="5,4"' if yv in (50, 100) else ""
        scol = ROSE if yv == 50 else (AXIS if yv == 100 else GRID)
        sw = "1.6" if yv == 50 else "1.0"
        p.append(f'<line x1="{lx0}" y1="{yy:.1f}" x2="{lx1}" y2="{yy:.1f}" stroke="{scol}" stroke-width="{sw}"{dash}/>')
        p.append(f'<text x="{lx0 - 8}" y="{yy + 4:.1f}" text-anchor="end" font-size="11.5" fill="{ROSE if yv==50 else MUTED}">{yv}%</text>')

    p.append(f'<text x="{lx0 + 8}" y="{y_at(50) + 15:.1f}" font-size="10.5" font-weight="700" fill="{ROSE}">50% 半衰期门槛（中位数 1.5 月）</text>')

    for m in months:
        xx = x_at(m)
        p.append(f'<line x1="{xx:.1f}" y1="{ly0}" x2="{xx:.1f}" y2="{ly1}" stroke="{GRID}" stroke-width="1"/>')
        lbl = "发布月" if m == 0 else f"{m:+d}月"
        p.append(f'<text x="{xx:.1f}" y="{ly1 + 18}" text-anchor="middle" font-size="11" fill="{INK if m==0 else MUTED}">{lbl}</text>')
    p.append(f'<line x1="{x_at(0):.1f}" y1="{ly0}" x2="{x_at(0):.1f}" y2="{ly1}" stroke="{INK}" stroke-width="1.3" stroke-dasharray="4,3"/>')

    curves = data["decay_curves"]
    c_styles = [
        ("Mistral-0.2 (→0.3)", TERRA, "Mistral-0.2"),
        ("Llama-3 (→Llama-3.1)", NAVY, "Llama-3"),
        ("Llama-2 (→Llama-3)", COBALT, "Llama-2"),
        ("Qwen2.5-7B (→Qwen3)", SAGE, "Qwen2.5-7B"),
        ("Qwen3-8B (→Qwen3.5)", PLUM, "Qwen3-8B (抗衰)"),
    ]
    end_override = {
        "Qwen3-8B (→Qwen3.5)": 149.1,
        "Qwen2.5-7B (→Qwen3)": 68.0,
        "Llama-2 (→Llama-3)": 43.4,
        "Llama-3 (→Llama-3.1)": 24.0,
        "Mistral-0.2 (→0.3)": 9.3,
    }
    for k, col, short_lbl in c_styles:
        if k not in curves:
            continue
        pts = [(x_at(m), y_at(v)) for m, v in curves[k]]
        dpath = " ".join(f"{'M' if i == 0 else 'L'}{px:.1f},{py:.1f}" for i, (px, py) in enumerate(pts))
        p.append(f'<path d="{dpath}" fill="none" stroke="{col}" stroke-width="2.6" stroke-linejoin="round"/>')
        for px, py in pts:
            p.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.2" fill="{col}" stroke="#FFF" stroke-width="1"/>')
        ly_p = y_at(end_override[k])
        p.append(f'<text x="{lx1 + 6}" y="{ly_p + 4:.1f}" font-size="11" font-weight="700" fill="{col}">{esc(short_lbl)}</text>')

    p.append(f'<text x="{(lx0+lx1)/2:.1f}" y="{ly1 + 42}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{INK}">相对下一代发布月的月数（每 30 天一档）</text>')

    # Divider
    p.append(f'<line x1="742" y1="108" x2="742" y2="565" stroke="{GRID}" stroke-width="1.5"/>')

    # RIGHT PANEL: Bradford 3-Zone Concentration (1,563 Active Official Roots) + Price's Index Card
    rx = 776
    p.append(f'<text x="{rx}" y="114" font-size="16" font-weight="700" fill="{INK}">B. 布拉德福三区分布（1,563 个官方基座根）</text>')

    br = data["bradford"]["by_official_root_app"]
    zones = [
        ("核心区 (Zone 1)", br["zone_counts"][0], br["zone_outputs"][0], COBALT, "仅 0.9% 基座承载 34.5% 应用"),
        ("相关区 (Zone 2)", br["zone_counts"][1], br["zone_outputs"][1], SAGE, "2.8% 基座承载 33.6% 应用"),
        ("离散区 (Zone 3)", br["zone_counts"][2], br["zone_outputs"][2], STONE, "96.4% 基座仅承载 31.8% 应用"),
    ]
    bx = rx + 110
    bw = 340
    by = 152
    for i, (zlbl, cnt, out_n, col, desc) in enumerate(zones):
        cy = by + i * 76
        pct_items = cnt / br["total_items"] * 100
        pct_out = out_n / br["total_output"] * 100
        p.append(f'<text x="{bx - 10}" y="{cy + 16}" text-anchor="end" font-size="12.5" font-weight="700" fill="{INK}">{esc(zlbl)}</text>')
        p.append(f'<text x="{bx - 10}" y="{cy + 33}" text-anchor="end" font-size="11" fill="{col}" font-weight="700">{cnt} 个基座 ({pct_items:.1f}%)</text>')
        p.append(f'<rect x="{bx}" y="{cy + 4}" width="{pct_out / 45.0 * bw:.1f}" height="28" rx="4" fill="{col}"/>')
        p.append(f'<text x="{bx + pct_out / 45.0 * bw + 8:.1f}" y="{cy + 23}" font-size="12" font-weight="700" fill="{INK}">{out_n:,} 仓 ({pct_out:.1f}%)</text>')
        p.append(f'<text x="{bx}" y="{cy + 48}" font-size="10.8" fill="{MUTED}">{esc(desc)}</text>')

    # Callout boxes below Bradford
    p.append(f'<rect x="{rx}" y="390" width="456" height="62" rx="6" fill="#F2ECE3" stroke="{GRID}"/>')
    p.append(f'<text x="{rx + 16}" y="414" font-size="12.5" font-weight="700" fill="{NAVY}">布拉德福乘数检验：14 : 43 : 1,506（k₁ = 3.07, k₂ = 35.02）</text>')
    p.append(f'<text x="{rx + 16}" y="436" font-size="11.5" fill="{INK}">k₂ 远大于 k₁，呈现平台生态特有的极端「格鲁斯下垂（Groos Droop）」与超长尾。</text>')

    pr = data["prices_index"]
    p.append(f'<rect x="{rx}" y="466" width="456" height="68" rx="6" fill="#F2ECE3" stroke="{GRID}"/>')
    p.append(f'<text x="{rx + 16}" y="490" font-size="12.5" font-weight="700" fill="{TERRA}">普赖斯指数（即时性）：1 年内占 {pr["price_12m_pct"]:.2f}%</text>')
    p.append(f'<text x="{rx + 16}" y="512" font-size="11.5" fill="{INK}">近 6 个月占 {pr["price_6m_pct"]:.2f}% · 近 2 年占 {pr["price_24m_pct"]:.2f}%（远超传统期刊 20%–35% 水平）。</text>')

    p.append(f'<text x="48" y="{H - 16}" font-size="11.5" fill="{MUTED}">注：图 A 基线（100%）为下一代发布前 1–3 个月的旧代月均清洁应用作者数；Qwen3-8B 因学术 RLVR 锚定及衍生热潮逆势抗衰减。</text>')
    p.append("</svg>")
    render_png("\n".join(p), W, H, out_path)


def main() -> None:
    data = json.loads(METRICS_JSON.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    render_fig1_laws(data, OUT_DIR / "informetrics_fig1_laws.png")
    render_fig2_obsolescence(data, OUT_DIR / "informetrics_fig2_obsolescence.png")


if __name__ == "__main__":
    main()
