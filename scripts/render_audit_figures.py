#!/usr/bin/env python3
"""Render 4 editorial-grade PNG audit figures from audit_dataset.py JSON output.

Uses pure SVG + headless Google Chrome (2x retina) with Noto Serif CJK SC to match
the existing visual style of docs/files/fig1..fig4.png. Zero Python dependencies.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import statistics
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "docs" / "files"

BG = "#FAF8F5"
INK = "#1F2328"
MUTED = "#5C636E"
GRID = "#E6E0D7"
AXIS = "#C8BFB2"

COBALT = "#2573D4"
NAVY = "#1A3A6B"
SKY = "#5FA3EB"
TERRA = "#E06328"
AMBER = "#D9922B"
SAGE = "#2F8B78"
PLUM = "#7A549C"
STONE = "#CFC8BE"
LIGHT_STONE = "#E3DDD4"
ROSE = "#C4454B"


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
  .sans {{ font-family: "Noto Sans CJK SC", sans-serif; }}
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


def fig1_cleaning_and_scale(data: dict, out_path: Path) -> None:
    W, H = 1280, 620
    wf = data["waterfall"]
    tot = sum(wf.values())
    # Waterfall categories
    cats = [
        ("应用互补层（清洁）", wf["app_layer"], COBALT, "含 17.4万直连 + 4.8万经 Unsloth 桥接"),
        ("分发基础设施层", wf["dist_layer"], NAVY, "量化 + 镜像/格式转换仓"),
        ("自动化刷量农场（剔除）", wf["bot_farm"], ROSE, "Unix时间戳/UUID/FLock 0赞矿工"),
        ("非文本/跨模态寄生（剔除）", wf["parasite"], AMBER, "含 1万+ lerobot/SmolVLA 机器人及 Comfy"),
        ("纯模型合并（单列）", wf["merge_only"], STONE, "多父节点 merge，不混入主回归"),
        ("官方账号漏标（剔除）", wf["official_leak"], "#8B949E", "非文本官方仓（如 Qwen3-Embedding）"),
    ]

    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">']
    p.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    # Main title
    p.append(f'<text x="48" y="48" font-size="23" font-weight="700" fill="{INK}">全量数据解剖：近四分之一为刷量农场，且基座规模越大越偏向分发层</text>')
    p.append(f'<text x="48" y="75" font-size="13.5" fill="{MUTED}">533,451 个非官方去重衍生节点（35 品牌，快照 2026-12-09）清洗分解与参数规模分层</text>')

    # LEFT PANEL: Cleaning decomposition
    lx, ly, lw = 48, 125, 575
    p.append(f'<text x="{lx}" y="{ly - 14}" font-size="16" font-weight="700" fill="{INK}">A. 53.3 万非官方衍生节点的六类拆解</text>')
    bar_x = lx + 190
    bar_w = 270
    max_v = max(c[1] for c in cats)
    row_h = 66
    for i, (label, val, col, sub) in enumerate(cats):
        cy = ly + 22 + i * row_h
        bw = max(3, val / max_v * bar_w)
        pct = val / tot * 100
        p.append(f'<text x="{bar_x - 12}" y="{cy + 15}" text-anchor="end" font-size="13.5" font-weight="700" fill="{INK}">{esc(label)}</text>')
        p.append(f'<text x="{bar_x - 12}" y="{cy + 33}" text-anchor="end" font-size="11" fill="{MUTED}">{esc(sub)}</text>')
        p.append(f'<rect x="{bar_x}" y="{cy + 2}" width="{bar_w}" height="28" rx="3" fill="#EFEAE2"/>')
        p.append(f'<rect x="{bar_x}" y="{cy + 2}" width="{bw:.1f}" height="28" rx="3" fill="{col}"/>')
        p.append(f'<text x="{bar_x + bw + 8:.1f}" y="{cy + 21}" font-size="12.5" font-weight="700" fill="{INK}">{val:,} ({pct:.1f}%)</text>')

    # Divider
    p.append(f'<line x1="658" y1="110" x2="658" y2="548" stroke="{GRID}" stroke-width="1.5"/>')

    # RIGHT PANEL: Parameter Scale vs Dual-Layer Composition
    rx, ry = 695, 125
    p.append(f'<text x="{rx}" y="{ry - 14}" font-size="16" font-weight="700" fill="{INK}">B. 基座参数规模 vs. 应用层 / 分发层占比</text>')
    # Legend
    p.append(f'<rect x="{rx}" y="{ry + 4}" width="14" height="14" rx="2" fill="{COBALT}"/>')
    p.append(f'<text x="{rx + 20}" y="{ry + 16}" font-size="12.5" fill="{INK}">应用互补层（微调 / LoRA）</text>')
    p.append(f'<rect x="{rx + 215}" y="{ry + 4}" width="14" height="14" rx="2" fill="{TERRA}"/>')
    p.append(f'<text x="{rx + 235}" y="{ry + 16}" font-size="12.5" fill="{INK}">分发基础设施层（量化 / 镜像）</text>')

    scales = data["scale_stratification"]
    sx = rx + 95
    sw = 435
    # Grid lines 0, 25, 50, 75, 100
    top_y = ry + 36
    bot_y = top_y + len(scales) * 62
    for pct in (0, 25, 50, 75, 100):
        gx = sx + pct / 100.0 * sw
        dash = ' stroke-dasharray="4,4"' if pct == 50 else ""
        scol = AXIS if pct == 50 else GRID
        p.append(f'<line x1="{gx:.1f}" y1="{top_y}" x2="{gx:.1f}" y2="{bot_y}" stroke="{scol}" stroke-width="1"{dash}/>')
        p.append(f'<text x="{gx:.1f}" y="{bot_y + 20}" text-anchor="middle" font-size="12" fill="{MUTED}">{pct}%</text>')

    for i, s in enumerate(scales):
        cy = top_y + 10 + i * 62
        app_w = s["app_pct"] / 100.0 * sw
        dist_w = sw - app_w
        p.append(f'<text x="{sx - 12}" y="{cy + 16}" text-anchor="end" font-size="13.5" font-weight="700" fill="{INK}">{esc(s["bucket"])}</text>')
        p.append(f'<text x="{sx - 12}" y="{cy + 33}" text-anchor="end" font-size="11" fill="{MUTED}">n={s["total"]:,}</text>')
        p.append(f'<rect x="{sx}" y="{cy + 2}" width="{app_w:.1f}" height="32" fill="{COBALT}"/>')
        p.append(f'<rect x="{sx + app_w:.1f}" y="{cy + 2}" width="{dist_w:.1f}" height="32" fill="{TERRA}"/>')
        if s["app_pct"] >= 16:
            p.append(f'<text x="{sx + app_w / 2:.1f}" y="{cy + 23}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#FFFFFF">{s["app_pct"]:.1f}%</text>')
        if s["dist_pct"] >= 16:
            p.append(f'<text x="{sx + app_w + dist_w / 2:.1f}" y="{cy + 23}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#FFFFFF">{s["dist_pct"]:.1f}%</text>')

    # Callout annotation
    p.append(f'<text x="{rx}" y="{bot_y + 46}" font-size="12" fill="{MUTED}">注：10B 以下模型 70%–74% 为应用微调/LoRA；超过 150B 后微调算力门槛飙升，74.5% 转为量化分发。</text>')
    p.append(f'<text x="48" y="{H - 18}" font-size="11.5" fill="{MUTED}">数据：dataset/official_repos.csv 与 35 品牌 derivatives/*.csv（2026-12-09 快照）；图 B 仅计含 safetensors 参数量记录的清洁双层节点（N=370,496）。</text>')
    p.append("</svg>")
    render_png("\n".join(p), W, H, out_path)


def fig2_dual_layer_67transitions(data: dict, out_path: Path) -> None:
    W, H = 1320, 680
    trans = data["transitions"]

    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">']
    p.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    p.append(f'<text x="48" y="48" font-size="23" font-weight="700" fill="{INK}">67 次跨品牌换代检验 H1：应用层持续由新来者重建，分发层被老账号垄断</text>')
    p.append(f'<text x="48" y="75" font-size="13.5" fill="{MUTED}">涵盖 13 个主流品牌、67 次满足完整 90 天窗口的清洁换代（含 Unsloth 深度 2 桥接还原，已剔除刷量农场与非文本寄生）</text>')

    # LEFT PANEL: Strip + Median/IQR across 6 definitions
    lx, ly = 48, 125
    p.append(f'<text x="{lx}" y="{ly - 14}" font-size="16" font-weight="700" fill="{INK}">A. 67 次换代中「本家族老作者占比」的 6 种口径分布</text>')

    defs = [
        ("应用层 · 全部清洁作者", [t["vet_pct_a"] for t in trans], COBALT, "n=67, >50%: 1/67"),
        ("应用层 · 严肃作者 (≥3仓)", [t["vet_pct_ser_a"] for t in trans if t["vet_pct_ser_a"] is not None], SKY, "n=67, >50%: 5/67"),
        ("应用层 · likes ≥ 1 作者", [t["vet_pct_l1_a"] for t in trans if t["vet_pct_l1_a"] is not None], SAGE, "n=67, >50%: 4/67"),
        ("应用层 · likes ≥ 5 作者", [t["vet_pct_l5_a"] for t in trans if t["n_l5_a"] >= 5 and t["vet_pct_l5_a"] is not None], AMBER, "n=48, >50%: 9/48"),
        ("应用层 · 跨作者二次衍生 ≥ 1", [t["vet_pct_sec_a"] for t in trans if t["n_sec_a"] >= 5 and t["vet_pct_sec_a"] is not None], PLUM, "n=45, >50%: 11/45"),
        ("分发层 · 近30天下载量份额", [t["dist_dl30_vet_pct"] for t in trans if t["dist_dl30_vet_pct"] is not None], TERRA, "n=67, >50%: 57/67"),
    ]

    ax_x = lx + 195
    ax_w = 370
    top_y = ly + 18
    row_h = 74
    bot_y = top_y + len(defs) * row_h

    for pct in (0, 25, 50, 75, 100):
        gx = ax_x + pct / 100.0 * ax_w
        if pct == 50:
            p.append(f'<line x1="{gx:.1f}" y1="{top_y - 10}" x2="{gx:.1f}" y2="{bot_y}" stroke="{ROSE}" stroke-width="1.8" stroke-dasharray="5,4"/>')
            p.append(f'<text x="{gx:.1f}" y="{top_y - 16}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{ROSE}">50% H1否定线</text>')
        else:
            p.append(f'<line x1="{gx:.1f}" y1="{top_y}" x2="{gx:.1f}" y2="{bot_y}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<text x="{gx:.1f}" y="{bot_y + 20}" text-anchor="middle" font-size="12" fill="{MUTED}">{pct}%</text>')

    for i, (label, vals, col, sub) in enumerate(defs):
        cy = top_y + i * row_h + 36
        sv = sorted(vals)
        med = statistics.median(sv)
        q1 = sv[len(sv) // 4]
        q3 = sv[(3 * len(sv)) // 4]
        p.append(f'<text x="{ax_x - 12}" y="{cy - 2}" text-anchor="end" font-size="13" font-weight="700" fill="{INK}">{esc(label)}</text>')
        p.append(f'<text x="{ax_x - 12}" y="{cy + 15}" text-anchor="end" font-size="11" fill="{MUTED}">{esc(sub)}</text>')
        # Jittered strip dots
        for idx, v in enumerate(vals):
            dx = ax_x + v / 100.0 * ax_w
            dy = cy + ((idx % 7) - 3) * 3.0
            p.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="3.1" fill="{col}" fill-opacity="0.33"/>')
        # IQR bar
        x1 = ax_x + q1 / 100.0 * ax_w
        x3 = ax_x + q3 / 100.0 * ax_w
        xm = ax_x + med / 100.0 * ax_w
        p.append(f'<line x1="{x1:.1f}" y1="{cy}" x2="{x3:.1f}" y2="{cy}" stroke="{col}" stroke-width="6" stroke-linecap="round"/>')
        p.append(f'<circle cx="{xm:.1f}" cy="{cy}" r="6.2" fill="#FFFFFF" stroke="{col}" stroke-width="3"/>')
        # Median badge centered cleanly above marker
        badge_x = xm if med < 86 else xm - 14
        p.append(f'<text x="{badge_x:.1f}" y="{cy - 13}" text-anchor="middle" font-size="12" font-weight="700" fill="{col}">中位 {med:.1f}%</text>')

    # Divider
    p.append(f'<line x1="652" y1="110" x2="652" y2="610" stroke="{GRID}" stroke-width="1.5"/>')

    # RIGHT PANEL: 16 Selected Flagship Transitions (Same-family vet / Other-family vet / New entrants)
    rx = 682
    p.append(f'<text x="{rx}" y="{ly - 14}" font-size="16" font-weight="700" fill="{INK}">B. 代表性旗舰换代前 90 天应用层作者来源</text>')
    # Legend
    p.append(f'<rect x="{rx}" y="{ly + 4}" width="13" height="13" rx="2" fill="{COBALT}"/>')
    p.append(f'<text x="{rx + 18}" y="{ly + 15}" font-size="12" fill="{INK}">本家族老作者</text>')
    p.append(f'<rect x="{rx + 118}" y="{ly + 4}" width="13" height="13" rx="2" fill="{TERRA}"/>')
    p.append(f'<text x="{rx + 136}" y="{ly + 15}" font-size="12" fill="{INK}">其他家族老作者（34品牌）</text>')
    p.append(f'<rect x="{rx + 305}" y="{ly + 4}" width="13" height="13" rx="2" fill="{STONE}"/>')
    p.append(f'<text x="{rx + 323}" y="{ly + 15}" font-size="12" fill="{INK}">新来者（首次出现）</text>')

    # Pick 16 iconic transitions spanning 2024-2026
    want = [
        ("Llama", "Llama_7-8B", "Llama-2", "Llama-3", "Llama-2 → 3 (8B)"),
        ("Llama", "Llama_7-8B", "Llama-3", "Llama-3.1", "Llama-3 → 3.1 (8B)"),
        ("Llama", "Llama_70B", "Llama-3.1-70B", "Llama-3.3-70B", "Llama-3.1 → 3.3 (70B)"),
        ("Llama", "Llama_70B", "Llama-3.3-70B", "Llama-4", "Llama-3.3 → 4 (MoE)"),
        ("Qwen", "Qwen_7-9B", "Qwen2", "Qwen2.5", "Qwen2 → 2.5 (7B)"),
        ("Qwen", "Qwen_7-9B", "Qwen2.5", "Qwen3", "Qwen2.5 → 3 (8B)"),
        ("Qwen", "Qwen_7-9B", "Qwen3", "Qwen3.5", "Qwen3 → 3.5 (9B)"),
        ("Qwen", "Qwen_27-32B", "Qwen3.6", "Qwen3.8", "Qwen3.6 → 3.8 (27B)"),
        ("Gemma", "Gemma_2-4B", "Gemma-2", "Gemma-3", "Gemma-2 → 3 (4B)"),
        ("Gemma", "Gemma_2-4B", "Gemma-3", "Gemma-4-E", "Gemma-3 → 4-E (2-4B)"),
        ("Gemma", "Gemma_7-12B", "Gemma-3", "Gemma-4", "Gemma-3 → 4 (12B)"),
        ("Mistral", "Mistral_7-8B", "Mistral-0.2", "Mistral-0.3", "Mistral-0.2 → 0.3 (7B)"),
        ("Mistral", "Mistral_22-24B", "Mistral-Small-3.1", "Mistral-Small-3.2", "Mistral-Small 3.1→3.2"),
        ("Phi", "Phi_14B", "Phi-3-medium", "Phi-4", "Phi-3-med → Phi-4 (14B)"),
        ("DeepSeek", "DeepSeek_Flagship", "DeepSeek-V3", "DeepSeek-R1", "DeepSeek V3 → R1"),
        ("LFM", "LFM_1-2B", "LFM2", "LFM2.5", "LFM2 → LFM2.5 (1.2B)"),
    ]
    lookup = {(t["brand"], t["tier"], t["prev"], t["next"]): t for t in trans}
    picked = [(lbl, lookup[(b, tr, pr, nx)]) for b, tr, pr, nx, lbl in want if (b, tr, pr, nx) in lookup]

    bx = rx + 210
    bw_tot = 385
    b_top = ly + 32
    bh_step = 29.5
    b_bot = b_top + len(picked) * bh_step
    for pct in (0, 25, 50, 75, 100):
        gx = bx + pct / 100.0 * bw_tot
        p.append(f'<line x1="{gx:.1f}" y1="{b_top}" x2="{gx:.1f}" y2="{b_bot}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<text x="{gx:.1f}" y="{b_bot + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{pct}%</text>')

    for i, (lbl, t) in enumerate(picked):
        cy = b_top + i * bh_step + 4
        v1 = t["vet_pct_a"]
        v2 = t["other_vet_pct_a"]
        v3 = max(0.0, 100.0 - v1 - v2)
        w1 = v1 / 100.0 * bw_tot
        w2 = v2 / 100.0 * bw_tot
        w3 = bw_tot - w1 - w2
        p.append(f'<text x="{bx - 10}" y="{cy + 14}" text-anchor="end" font-size="11.5" fill="{INK}">{esc(lbl)} ({t["next_app_a"]}人)</text>')
        p.append(f'<rect x="{bx:.1f}" y="{cy}" width="{w1:.1f}" height="20" fill="{COBALT}"/>')
        p.append(f'<rect x="{bx + w1:.1f}" y="{cy}" width="{w2:.1f}" height="20" fill="{TERRA}"/>')
        p.append(f'<rect x="{bx + w1 + w2:.1f}" y="{cy}" width="{w3:.1f}" height="20" fill="{STONE}"/>')
        if v1 >= 11:
            p.append(f'<text x="{bx + w1 / 2:.1f}" y="{cy + 14}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFF">{v1:.0f}%</text>')
        if v2 >= 11:
            p.append(f'<text x="{bx + w1 + w2 / 2:.1f}" y="{cy + 14}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFF">{v2:.0f}%</text>')
        if v3 >= 14:
            p.append(f'<text x="{bx + w1 + w2 + w3 / 2:.1f}" y="{cy + 14}" text-anchor="middle" font-size="10.5" font-weight="700" fill="{INK}">{v3:.0f}%</text>')

    p.append(f'<text x="48" y="{H - 18}" font-size="11.5" fill="{MUTED}">注：图 A 空心圆为中位数、粗条为四分位距（IQR）、散点为每次换代；「老作者」判定基于 35 品牌全量历史。Mistral-Small 3.1→3.2 等少数衰退细分档出现老作者过半。</text>')
    p.append("</svg>")
    render_png("\n".join(p), W, H, out_path)


def fig3_veteran_moves_and_unsloth(data: dict, out_path: Path) -> None:
    W, H = 1280, 645
    h2 = data["h2_180d"]
    plac = data["placebo_churn_180d"]

    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">']
    p.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    p.append(f'<text x="48" y="48" font-size="23" font-weight="700" fill="{INK}">全量 H2 验证与隐藏桥接层：角色决定跟进，Unsloth 承接 1/5 应用重建</text>')
    p.append(f'<text x="48" y="75" font-size="13.5" fill="{MUTED}">35 品牌全景视角下，老贡献者转投他牌概率（11.8%）是同档跟进（2.9%）的 4 倍；门禁模型对 Unsloth 桥接依赖显著更高</text>')

    # LEFT PANEL: H2 180-day veteran first move by role
    lx, ly = 48, 122
    p.append(f'<text x="{lx}" y="{ly - 12}" font-size="16" font-weight="700" fill="{INK}">A. 下一代发布后 180 天老作者首个动作（N=22,046）</text>')

    leg = [
        ("同档跟进", COBALT),
        ("同牌换档跟进", SKY),
        ("留守旧代", AMBER),
        ("转投其他34品牌", TERRA),
        ("全样本沉默", LIGHT_STONE),
    ]
    cx_leg = lx
    for lbl, col in leg:
        p.append(f'<rect x="{cx_leg}" y="{ly + 4}" width="12" height="12" rx="2" fill="{col}"/>')
        p.append(f'<text x="{cx_leg + 17}" y="{ly + 14}" font-size="11.5" fill="{INK}">{esc(lbl)}</text>')
        cx_leg += len(lbl) * 12 + 34

    roles = [
        ("量化/分发层", "dist_quant"),
        ("全量微调", "finetune"),
        ("LoRA 适配器", "adapter"),
        ("模型合并", "merge"),
        ("全体老作者", "ALL"),
    ]
    ax = lx + 125
    aw = 440
    top_y = ly + 36
    row_h = 74
    bot_y = top_y + len(roles) * row_h

    for pct in (0, 25, 50, 75, 100):
        gx = ax + pct / 100.0 * aw
        p.append(f'<line x1="{gx:.1f}" y1="{top_y}" x2="{gx:.1f}" y2="{bot_y}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<text x="{gx:.1f}" y="{bot_y + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{pct}%</text>')

    for i, (lbl, rk) in enumerate(roles):
        d = h2[rk]
        cy = top_y + i * row_h + 14
        is_all = (rk == "ALL")
        if is_all:
            p.append(f'<line x1="{lx}" y1="{cy - 10}" x2="{ax + aw + 72}" y2="{cy - 10}" stroke="{AXIS}" stroke-width="1" stroke-dasharray="3,3"/>')
        p.append(f'<text x="{ax - 10}" y="{cy + 15}" text-anchor="end" font-size="13" font-weight="700" fill="{INK}">{esc(lbl)}</text>')
        p.append(f'<text x="{ax - 10}" y="{cy + 31}" text-anchor="end" font-size="10.5" fill="{MUTED}">n={d["n"]:,}</text>')

        segs = [
            (d["follow_same_tier_pct"], COBALT, "#FFF"),
            (d["follow_other_tier_pct"], SKY, "#FFF"),
            (d["stay_old_pct"], AMBER, "#FFF"),
            (d["switch_pct"], TERRA, "#FFF"),
            (d["silent_pct"], LIGHT_STONE, INK),
        ]
        cur_x = ax
        for val, col, tcol in segs:
            w = val / 100.0 * aw
            p.append(f'<rect x="{cur_x:.1f}" y="{cy}" width="{w:.1f}" height="32" fill="{col}"/>')
            if val >= 6.5:
                p.append(f'<text x="{cur_x + w / 2:.1f}" y="{cy + 20}" text-anchor="middle" font-size="11" font-weight="700" fill="{tcol}">{val:.1f}%</text>')
            cur_x += w
        tot_f = d["follow_same_tier_pct"] + d["follow_other_tier_pct"]
        if d["med_follow_lag_d"] is not None:
            p.append(f'<text x="{ax + aw + 8}" y="{cy + 14}" font-size="11" font-weight="700" fill="{NAVY}">滞后 {d["med_follow_lag_d"]:.0f}天</text>')
            p.append(f'<text x="{ax + aw + 8}" y="{cy + 29}" font-size="10.5" fill="{MUTED}">总跟进 {tot_f:.1f}%</text>')
        else:
            p.append(f'<text x="{ax + aw + 8}" y="{cy + 21}" font-size="11" font-weight="700" fill="{NAVY}">总跟进 {tot_f:.1f}%</text>')

    p.append(f'<text x="{lx}" y="{bot_y + 44}" font-size="11.5" fill="{MUTED}">无换代安慰剂对照（n={plac["n"]:,}）：180 天自然沉默 {plac["silent_pct"]:.1f}% vs. 换代后 {h2["ALL"]["silent_pct"]:.1f}%（净增 +{h2["ALL"]["silent_pct"] - plac["silent_pct"]:.1f} pp）。</text>')

    # Divider
    p.append(f'<line x1="696" y1="108" x2="696" y2="578" stroke="{GRID}" stroke-width="1.5"/>')

    # RIGHT PANEL: Unsloth pass-through share by brand & gated vs ungated
    rx = 725
    p.append(f'<text x="{rx}" y="{ly - 12}" font-size="16" font-weight="700" fill="{INK}">B. 应用层经 Unsloth 深度 2 桥接的占比</text>')

    # Gated vs Ungated comparison callout box
    p.append(f'<rect x="{rx}" y="{ly + 8}" width="510" height="60" rx="6" fill="#F2ECE3" stroke="{GRID}"/>')
    p.append(f'<text x="{rx + 16}" y="{ly + 31}" font-size="13" font-weight="700" fill="{INK}">门禁机制放大桥接依赖（全局 47,840 个应用模型，占 19.5%）</text>')
    p.append(f'<text x="{rx + 16}" y="{ly + 53}" font-size="12.5" fill="{TERRA}" font-weight="700">门禁基座（Llama/Gemma等）：26.4%</text>')
    p.append(f'<text x="{rx + 318}" y="{ly + 53}" font-size="12.5" fill="{COBALT}" font-weight="700">免门禁基座：16.8%</text>')

    # Top brands with >=1000 clean app models
    b_unsloth = [b for b in data["brands"] if b["app_layer"] >= 1000]
    b_unsloth.sort(key=lambda x: -x["app_via_unsloth_pct"])
    b_unsloth = b_unsloth[:10]

    bx = rx + 105
    bw = 350
    bt = ly + 88
    bh = 35
    max_u = 42.0
    for pct in (0, 10, 20, 30, 40):
        gx = bx + pct / max_u * bw
        p.append(f'<line x1="{gx:.1f}" y1="{bt}" x2="{gx:.1f}" y2="{bt + len(b_unsloth)*bh}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<text x="{gx:.1f}" y="{bt + len(b_unsloth)*bh + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{pct}%</text>')

    gated_brands = {"Llama", "Gemma"}
    for i, b in enumerate(b_unsloth):
        cy = bt + i * bh + 5
        val = b["app_via_unsloth_pct"]
        w = val / max_u * bw
        col = TERRA if b["brand"] in gated_brands else COBALT
        p.append(f'<text x="{bx - 10}" y="{cy + 17}" text-anchor="end" font-size="12.5" font-weight="700" fill="{INK}">{esc(b["brand"])}</text>')
        p.append(f'<rect x="{bx}" y="{cy + 2}" width="{w:.1f}" height="22" rx="3" fill="{col}"/>')
        p.append(f'<text x="{bx + w + 7:.1f}" y="{cy + 17}" font-size="12" font-weight="700" fill="{INK}">{val:.1f}%</text>')

    p.append(f'<text x="{rx}" y="{bt + len(b_unsloth)*bh + 42}" font-size="11.5" fill="{MUTED}">橙色为主要门禁品牌（Llama/Gemma）；gpt-oss 因 MXFP4 格式门槛亦高度依赖 Unsloth。</text>')
    p.append(f'<text x="48" y="{H - 18}" font-size="11.5" fill="{MUTED}">注：仅抓深度 1 直接衍生的 Pilot 会遗漏全网 47,840 个（占 19.5%，旗舰换代高达 50%–80%）借道 Unsloth 镜像微调的真实应用模型。</text>')
    p.append("</svg>")
    render_png("\n".join(p), W, H, out_path)


def fig4_quarterly_market_share(data: dict, out_path: Path) -> None:
    W, H = 1280, 640
    qs = data["quarterly_share"]
    labels = [q["quarter"] for q in qs]
    n = len(qs)

    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">']
    p.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    p.append(f'<text x="48" y="48" font-size="23" font-weight="700" fill="{INK}">2024–2026 开源应用层三次霸主更替：Mistral → Llama → Qwen（71.4%）</text>')
    p.append(f'<text x="48" y="75" font-size="13.5" fill="{MUTED}">按季度统计清洁应用互补层（微调/LoRA）各品牌活跃作者占当季全网作者比例（允许多栖，故各线之和略超 100%）</text>')

    # Top panel: Line chart of market share
    x0, x1 = 92, 1135
    y0, y1 = 125, 425
    max_y = 80.0

    def x_at(i: int) -> float:
        return x0 + i / (n - 1) * (x1 - x0)

    def y_at(v: float) -> float:
        return y1 - (v / max_y) * (y1 - y0)

    # Grid lines
    for yv in (0, 20, 40, 60, 80):
        yy = y_at(yv)
        p.append(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<text x="{x0 - 10}" y="{yy + 4:.1f}" text-anchor="end" font-size="12" fill="{MUTED}">{yv}%</text>')
    for i, ql in enumerate(labels):
        xx = x_at(i)
        p.append(f'<line x1="{xx:.1f}" y1="{y0}" x2="{xx:.1f}" y2="{y1}" stroke="{GRID}" stroke-width="1" stroke-opacity="0.6"/>')

    # Event annotations
    events = [
        (1, "Llama-3 发布"),
        (4, "DeepSeek-R1"),
        (5, "Qwen3 发布"),
        (6, "Gemma-3 / gpt-oss"),
        (8, "Qwen3.5 / Gemma-4"),
    ]
    for ei, etxt in events:
        ex = x_at(ei)
        p.append(f'<line x1="{ex:.1f}" y1="{y0}" x2="{ex:.1f}" y2="{y1}" stroke="{AXIS}" stroke-width="1" stroke-dasharray="3,3"/>')
        p.append(f'<text x="{ex + 4:.1f}" y="{y0 + 14}" font-size="10.5" fill="{MUTED}">{esc(etxt)}</text>')

    series = [
        ("Qwen", COBALT, 3.4, "Qwen"),
        ("Gemma", SAGE, 2.8, "Gemma"),
        ("Llama", NAVY, 2.8, "Llama"),
        ("Mistral", TERRA, 2.4, "Mistral"),
        ("DeepSeek", PLUM, 2.2, "DeepSeek"),
        ("gpt-oss", ROSE, 2.0, "gpt-oss"),
        ("LFM", AMBER, 2.0, "LFM"),
    ]
    end_y_override = {
        "Qwen": 71.4,
        "Gemma": 14.5,
        "Llama": 8.0,
        "LFM": 4.2,
        "Mistral": 0.4,
        "DeepSeek": -3.2,
        "gpt-oss": -6.8,
    }
    for b, col, sw, lbl in series:
        pts = [(x_at(i), y_at(qs[i][b])) for i in range(n)]
        dpath = " ".join(f"{'M' if j == 0 else 'L'}{px:.1f},{py:.1f}" for j, (px, py) in enumerate(pts))
        p.append(f'<path d="{dpath}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"/>')
        for px, py in pts:
            p.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.4" fill="{col}" stroke="{BG}" stroke-width="1.2"/>')
        last_v = qs[-1][b]
        ly_pos = y_at(max(-7, end_y_override.get(b, last_v)))
        p.append(f'<text x="{x1 + 10}" y="{ly_pos + 4:.1f}" font-size="12.5" font-weight="700" fill="{col}">{esc(lbl)} {last_v:.1f}%</text>')

    # Inline peak callouts for instant line identification
    peaks = [
        (0, 48.9, "Mistral 48.9%", TERRA, 8, -9),
        (2, 51.4, "Llama 51.4%", NAVY, 0, -11),
        (4, 17.2, "DeepSeek 17.2%", PLUM, 0, 19),
        (5, 51.4, "Qwen 51.4%", COBALT, 0, -11),
        (6, 28.9, "Gemma 28.9%", SAGE, 0, 17),
        (6, 7.9, "gpt-oss 7.9%", ROSE, 28, -9),
    ]
    for pi, pv, ptxt, pcol, dx, dy in peaks:
        p.append(f'<text x="{x_at(pi) + dx:.1f}" y="{y_at(pv) + dy:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="{pcol}">{esc(ptxt)}</text>')

    # Bottom panel: Total quarterly active clean app authors
    by0, by1 = 468, 565
    p.append(f'<text x="{x0}" y="{by0 - 10}" font-size="13" font-weight="700" fill="{INK}">当季全网清洁应用层活跃作者总数（人）</text>')
    max_a = max(q["total_authors"] for q in qs) * 1.15
    bar_w = (x1 - x0) / n * 0.56
    for i, q in enumerate(qs):
        cx = x_at(i)
        bh = q["total_authors"] / max_a * (by1 - by0)
        p.append(f'<rect x="{cx - bar_w / 2:.1f}" y="{by1 - bh:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="2" fill="{STONE}"/>')
        p.append(f'<text x="{cx:.1f}" y="{by1 - bh - 5:.1f}" text-anchor="middle" font-size="10.5" font-weight="700" fill="{MUTED}">{q["total_authors"]:,}</text>')
        p.append(f'<text x="{cx:.1f}" y="{by1 + 18}" text-anchor="middle" font-size="12" font-weight="700" fill="{INK}">{esc(q["quarter"])}</text>')
    p.append(f'<line x1="{x0 - 20}" y1="{by1}" x2="{x1 + 20}" y2="{by1}" stroke="{AXIS}" stroke-width="1"/>')

    p.append(f'<text x="48" y="{H - 16}" font-size="11.5" fill="{MUTED}">注：2026Q4 截至 2026-12-09（含 70 天数据，仍达 10,461 人）。该剧烈份额迁移为 H4（对手冲击 × 事前竞争强度）提供极高辨识度。</text>')
    p.append("</svg>")
    render_png("\n".join(p), W, H, out_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 4 editorial PNG audit figures.")
    parser.add_argument("--metrics-json", type=Path, required=True, help="Path to audit_dataset.py JSON output.")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    data = json.loads(args.metrics_json.read_text(encoding="utf-8"))
    args.out_dir.mkdir(parents=True, exist_ok=True)

    fig1_cleaning_and_scale(data, args.out_dir / "audit_fig1_cleaning_and_scale.png")
    fig2_dual_layer_67transitions(data, args.out_dir / "audit_fig2_dual_layer_67transitions.png")
    fig3_veteran_moves_and_unsloth(data, args.out_dir / "audit_fig3_veteran_moves_and_unsloth.png")
    fig4_quarterly_market_share(data, args.out_dir / "audit_fig4_quarterly_market_share.png")


if __name__ == "__main__":
    main()
