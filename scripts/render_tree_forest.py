#!/usr/bin/env python3
"""Render real-data tree morphology figures for open-model-rebuild:
  1. docs/files/tree_fig1_dandelion_forest.png  — 2x2 real-data radial "Resetting Dandelion Forest"
  2. docs/files/tree_fig2_morphology_and_subtrunk.png — 2023-2026 tree flattening/rebound & sub-trunk H2 staircase

Reads directly from dataset/ using the exact cleaning rules in scripts/audit_dataset.py.
Zero external Python dependencies; uses headless Google Chrome (2x retina) with Noto Serif CJK SC.
"""

from __future__ import annotations

import csv
import html
import math
import random
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_dataset as ad

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "docs" / "files"

BG = "#FAF8F5"
CARD_BG = "#FCFBF8"
INK = "#1F2328"
MUTED = "#5C636E"
GRID = "#E6E0D7"
AXIS = "#C8BFB2"

COBALT = "#2573D4"
NAVY = "#1A3A6B"
SKY = "#5FA3EB"
TERRA = "#E06328"
PEACH = "#EE9A6E"
AMBER = "#D9922B"
SAGE = "#2F8B78"
PLUM = "#7A499E"
LAVENDER = "#B185D3"
STONE = "#B8B0A4"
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


def load_full_graph():
    official = {}
    official_accts = set()
    with open(ad.OFFICIAL_PATH, "r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            official[r["repo"]] = r
            official_accts.add(r["account"])

    nodes = {}
    node_brand, node_root, node_min_depth = {}, {}, {}
    node_rels = defaultdict(set)
    node_parents = defaultdict(list)
    children = defaultdict(list)

    for path in sorted(ad.DERIV_DIR.glob("*.csv")):
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["child_is_official"] != "0":
                    continue
                cid = r["id"]
                d = ad.parse_int(r["depth"])
                pd = ad.parse_int(r["parent_depth"])
                node_rels[cid].add(r["relation"])
                node_parents[cid].append((r["parent"], r["relation"], d, pd))
                children[r["parent"]].append((cid, r["relation"], r["author"]))
                if cid not in node_min_depth or d < node_min_depth[cid]:
                    node_min_depth[cid] = d
                    node_root[cid] = r["root"]
                    node_brand[cid] = r["brand"]
                if cid not in nodes:
                    nodes[cid] = {
                        "author": r["author"],
                        "dt": ad.parse_dt(r["created_at"]),
                        "likes": ad.parse_int(r["likes"]),
                        "pipeline_tag": r["pipeline_tag"],
                        "library": r["library"],
                    }

    # Bot & research sweep identification
    auth_cids = defaultdict(list)
    for cid, info in nodes.items():
        auth_cids[info["author"]].append(cid)
    bot_authors, sweep_authors = set(), set()
    for a, cids in auth_cids.items():
        cnt = len(cids)
        tot_lk = sum(nodes[c]["likes"] for c in cids)
        rns = [c.split("/", 1)[1] for c in cids[:50]]
        frac = sum(
            1 for rn in rns
            if ad.TS_FARM_RE.search(rn) or ad.UUID_FARM_RE.match(rn) or ad.FLOCK_FARM_RE.match(rn)
        ) / len(rns)
        if frac >= 0.5 and cnt >= 5 and tot_lk / cnt < 0.02:
            bot_authors.add(a)
        elif cnt >= 50 and tot_lk == 0:
            if Counter(next(iter(node_rels[c])) for c in cids).most_common(1)[0][0] != "quantized":
                sweep_authors.add(a)

    node_cls = {}
    node_csec = {}
    author_first_brand = defaultdict(dict)
    for cid, info in nodes.items():
        a = info["author"]
        rn = cid.split("/", 1)[1]
        rels = node_rels[cid]
        node_csec[cid] = len({
            c for c, r, ca in children.get(cid, ())
            if r in ("finetune", "adapter", "merge") and ca != a and ca not in bot_authors
        })
        if a in official_accts:
            cl = "off"
        elif a in bot_authors or ad.TS_FARM_RE.search(rn) or ad.UUID_FARM_RE.match(rn) or ad.FLOCK_FARM_RE.match(rn):
            cl = "bot"
        elif info["pipeline_tag"] in ad.NON_TEXT_PTAGS or info["library"] in ad.NON_TEXT_LIBS or a == "Comfy-Org":
            cl = "par"
        elif ("quantized" in rels and not (rels & {"finetune", "adapter"})) or a in ad.INFRA_AUTHORS or info["library"] in ad.QUANT_LIBS or ad.QUANT_SUFFIX_RE.search(rn):
            cl = "dist"
        elif rels & {"finetune", "adapter"}:
            cl = "app"
        else:
            cl = "merge"
        node_cls[cid] = cl
        if cl in ("dist", "app", "merge") and info["dt"]:
            b = node_brand[cid]
            if a not in author_first_brand[b] or info["dt"] < author_first_brand[b][a]:
                author_first_brand[b][a] = info["dt"]

    return official, official_accts, nodes, node_brand, node_root, node_min_depth, node_rels, node_parents, children, node_cls, node_csec, sweep_authors, author_first_brand


def extract_tree_profile(
    root_repo: str,
    official: dict,
    official_accts: set,
    nodes: dict,
    node_brand: dict,
    node_root: dict,
    node_min_depth: dict,
    node_parents: dict,
    node_cls: dict,
    author_first_brand: dict,
) -> dict:
    o = official[root_repo]
    brand = o["brand"]
    launch_dt = ad.parse_dt(o["created_at"])

    d1_app_vet = 0
    d1_app_new = 0
    d1_app_likes = []  # (is_vet, likes)
    d1_dist = 0
    d2_uns_app = 0
    d2_uns_vet = 0
    d2_quant_of_comm = 0
    d2_self_app = 0
    d2_true_cum = 0
    hub_children = Counter()

    for cid, rt in node_root.items():
        if rt != root_repo:
            continue
        cl = node_cls[cid]
        if cl not in ("app", "dist"):
            continue
        info = nodes[cid]
        a = info["author"]
        d = node_min_depth[cid]
        is_vet = (a in author_first_brand[brand] and launch_dt is not None and author_first_brand[brand][a] < launch_dt)

        if d == 1:
            if cl == "app":
                if is_vet:
                    d1_app_vet += 1
                else:
                    d1_app_new += 1
                d1_app_likes.append((is_vet, info["likes"]))
            elif cl == "dist":
                d1_dist += 1
        elif d >= 2:
            ps = [p for p, rel, cd, pd in node_parents[cid] if cd == d and pd == d - 1]
            if not ps:
                continue
            p0 = ps[0]
            pa = p0.split("/")[0]
            pcl = node_cls.get(p0, "unknown")
            if cl == "app" and pa == "unsloth":
                d2_uns_app += 1
                if is_vet:
                    d2_uns_vet += 1
            elif cl == "dist" and pa not in ad.INFRA_AUTHORS:
                d2_quant_of_comm += 1
            elif cl == "app" and pa not in ad.INFRA_AUTHORS and pa not in ("Gensyn", "lerobot") and pa not in official_accts and pcl != "dist":
                if pa == a:
                    d2_self_app += 1
                else:
                    d2_true_cum += 1
                    hub_children[p0] += 1

    tot_app = d1_app_vet + d1_app_new + d2_uns_app + d2_self_app + d2_true_cum
    return {
        "root": root_repo,
        "brand": brand,
        "launch": o["created_at"][:7],
        "d1_app": d1_app_vet + d1_app_new,
        "d1_app_vet": d1_app_vet,
        "d1_app_new": d1_app_new,
        "d1_dist": d1_dist,
        "d2_uns_app": d2_uns_app,
        "d2_uns_vet": d2_uns_vet,
        "d2_quant_of_comm": d2_quant_of_comm,
        "d2_self_app": d2_self_app,
        "d2_true_cum": d2_true_cum,
        "tot_app": tot_app,
        "true_cum_pct": (d2_true_cum / tot_app * 100) if tot_app else 0.0,
        "uns_pct": (d2_uns_app / tot_app * 100) if tot_app else 0.0,
        "vet_pct": ((d1_app_vet + d2_uns_vet) / max(1, d1_app_vet + d1_app_new + d2_uns_app) * 100),
        "top_hubs": hub_children.most_common(4),
    }


def short_hub_label(repo: str) -> str:
    short_map = {
        "alignment-handbook/zephyr-7b-sft-full": "zephyr-7b-sft",
        "HuggingFaceH4/zephyr-7b-beta": "zephyr-7b-beta",
        "HuggingFaceH4/mistral-7b-sft-beta": "mistral-7b-sft",
        "teknium/OpenHermes-2.5-Mistral-7B": "OpenHermes-2.5",
        "mlabonne/Meta-Llama-3.1-8B-Instruct-abliterated": "mlabonne/abliterated",
        "OpenLLM-Ro/RoLlama3.1-8b-Instruct": "RoLlama3.1 (罗语)",
        "Skywork/Skywork-Reward-V2-Llama-3.1-8B": "Skywork-Reward-V2",
        "OpenLLM-Ro/RoLlama3.1-8b-Instruct-DPO": "RoLlama3.1-DPO",
        "OpenGVLab/InternVL3_5-8B-HF": "InternVL3.5-8B",
        "Goedel-LM/Goedel-Prover-V2-8B": "Goedel-Prover-V2",
        "aitf-komdigi/KomdigiUB-8B-Base": "KomdigiUB (印尼语)",
        "OpenGVLab/InternVL3_5-8B-Pretrained": "InternVL3.5-Pre",
        "huihui-ai/Huihui-Qwen3.8-27B-abliterated": "huihui/abliterated",
        "Cloudflare/clef": "Cloudflare/clef",
        "z-lab/Qwen3.8-27B-DFlash2": "z-lab/DFlash2",
        "perplexity-ai/pplx-decider-v1.2": "perplexity/decider",
    }
    if repo in short_map:
        return short_map[repo]
    name = repo.split("/", 1)[-1]
    return name[:20] + ("…" if len(name) > 20 else "")


def draw_radial_tree_panel(
    p: list[str],
    x: float,
    y: float,
    w: float,
    h: float,
    badge: str,
    title: str,
    subtitle: str,
    prof: dict,
    seed: int,
) -> None:
    rng = random.Random(seed)
    # Card container
    p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{CARD_BG}" stroke="{GRID}" stroke-width="1.3"/>')
    # Header
    p.append(f'<rect x="{x + 18}" y="{y + 16}" width="26" height="24" rx="5" fill="{NAVY}"/>')
    p.append(f'<text x="{x + 31}" y="{y + 33}" text-anchor="middle" font-size="13.5" font-weight="700" fill="#FFF">{esc(badge)}</text>')
    p.append(f'<text x="{x + 52}" y="{y + 34}" font-size="15.5" font-weight="700" fill="{INK}">{esc(title)}</text>')
    p.append(f'<text x="{x + 18}" y="{y + 56}" font-size="11.8" fill="{MUTED}">{esc(subtitle)}</text>')

    # Radial center inside card (shifted slightly up for generous bottom clearance)
    cx = x + w * 0.50
    cy = y + h * 0.515
    R1_leaf = 96.0        # depth-1 direct application dandelion ring
    R1_hub = 84.0         # depth-1 sub-trunk hub ring
    R2_sub = 152.0        # depth-2 secondary burst outer radius
    R_halo = 122.0        # post-bridge GGUF halo around depth-1 leaves

    # Subtle guide rings for depth 1 & depth 2
    p.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{R1_leaf:.1f}" fill="none" stroke="{GRID}" stroke-width="1" stroke-dasharray="3,4"/>')
    p.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{R2_sub:.1f}" fill="none" stroke="{GRID}" stroke-width="0.9" stroke-dasharray="2,5"/>')
    # Depth ring tags placed cleanly at 4 o'clock outside dense fans
    p.append(f'<text x="{cx + R1_leaf + 5:.1f}" y="{cy + 28:.1f}" font-size="9" fill="{AXIS}">Depth 1</text>')
    p.append(f'<text x="{cx + R2_sub + 5:.1f}" y="{cy + 28:.1f}" font-size="9" fill="{AXIS}">Depth 2</text>')

    # --- SECTOR 1 (BOTTOM-LEFT TO BOTTOM-RIGHT: 28 deg to 206 deg in SVG coords) ---
    # Direct Depth-1 Application Leaves (the Dandelion Crown)
    n_spokes = min(280, max(95, int(prof["d1_app"] / 20)))
    vet_frac = prof["d1_app_vet"] / max(1, prof["d1_app"])
    n_vet_spokes = max(2, int(round(n_spokes * vet_frac)))
    quant_halo_n = min(130, int(prof["d2_quant_of_comm"] / 24))

    spoke_angles = [math.radians(30 + i * (174.0 / max(1, n_spokes - 1))) for i in range(n_spokes)]
    vet_indices = set()
    if n_vet_spokes > 0:
        step = n_spokes / n_vet_spokes
        for k in range(n_vet_spokes):
            vet_indices.add(min(n_spokes - 1, int(k * step + step * 0.4)))

    quant_indices = set()
    if quant_halo_n > 0:
        qstep = n_spokes / min(n_spokes, quant_halo_n)
        for k in range(min(n_spokes, quant_halo_n)):
            quant_indices.add(min(n_spokes - 1, int(k * qstep)))

    for layer_vet in (False, True):
        for i, ang in enumerate(spoke_angles):
            is_v = i in vet_indices
            if is_v != layer_vet:
                continue
            r_jit = R1_leaf + rng.uniform(-14.0, 12.0)
            lx = cx + r_jit * math.cos(ang)
            ly = cy + r_jit * math.sin(ang)
            col = COBALT if is_v else STONE
            op = "0.62" if is_v else "0.34"
            sw = "0.95" if is_v else "0.65"
            p.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{lx:.1f}" y2="{ly:.1f}" stroke="{col}" stroke-opacity="{op}" stroke-width="{sw}"/>')
            rad = 2.6 if is_v else 2.0
            p.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="{rad}" fill="{col}" fill-opacity="0.88"/>')

            if i in quant_indices:
                n_q = 2 if prof["d2_quant_of_comm"] > 2000 else 1
                for qj in range(n_q):
                    qang = ang + (qj - 0.5 * (n_q - 1)) * 0.028
                    qr = R_halo + rng.uniform(4.0, 22.0)
                    qx = cx + qr * math.cos(qang)
                    qy = cy + qr * math.sin(qang)
                    p.append(f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{qx:.1f}" y2="{qy:.1f}" stroke="{AMBER}" stroke-opacity="0.38" stroke-width="0.65"/>')
                    p.append(f'<circle cx="{qx:.1f}" cy="{qy:.1f}" r="1.7" fill="{AMBER}" fill-opacity="0.85"/>')

    # --- SECTOR 2 (TOP-RIGHT) ---
    # Distribution Infra & Unsloth Pass-Through Bridge Artery
    if prof["d2_uns_app"] > 0:
        u_ang = math.radians(-22)
        ux = cx + (R1_hub - 6) * math.cos(u_ang)
        uy = cy + (R1_hub - 6) * math.sin(u_ang)
        u_sw = min(7.5, max(2.2, math.sqrt(prof["d2_uns_app"]) * 0.14))
        p.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{ux:.1f}" y2="{uy:.1f}" stroke="{TERRA}" stroke-width="{u_sw:.1f}" stroke-linecap="round"/>')
        n_ufan = min(135, max(12, int(prof["d2_uns_app"] / 28)))
        u_span = min(70.0, max(24.0, 20.0 + math.sqrt(prof["d2_uns_app"]) * 0.85))
        for k in range(n_ufan):
            fang = math.radians(-22 - u_span / 2 + k * (u_span / max(1, n_ufan - 1)))
            fr = R2_sub + rng.uniform(-14.0, 10.0)
            fx = cx + fr * math.cos(fang)
            fy = cy + fr * math.sin(fang)
            p.append(f'<line x1="{ux:.1f}" y1="{uy:.1f}" x2="{fx:.1f}" y2="{fy:.1f}" stroke="{PEACH}" stroke-opacity="0.45" stroke-width="0.7"/>')
            p.append(f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="1.9" fill="{TERRA}" fill-opacity="0.78"/>')
        u_rad = min(10.0, max(5.5, 4.5 + math.sqrt(prof["d2_uns_app"]) * 0.09))
        p.append(f'<circle cx="{ux:.1f}" cy="{uy:.1f}" r="{u_rad:.1f}" fill="{TERRA}" stroke="#FFF" stroke-width="1.8"/>')
        p.append(f'<text x="{x + w - 18}" y="{y + 88}" text-anchor="end" font-size="11.5" font-weight="700" fill="{TERRA}">Unsloth 桥接 ({prof["d2_uns_app"]:,} 仓)</text>')
        p.append(f'<text x="{x + w - 18}" y="{y + 103}" text-anchor="end" font-size="10" fill="{MUTED}">占应用层 {prof["uns_pct"]:.1f}%</text>')
    else:
        p.append(f'<text x="{x + w - 18}" y="{y + 88}" text-anchor="end" font-size="11" font-weight="700" fill="{MUTED}">Unsloth 尚未兴起 (0 仓)</text>')

    # Direct distribution/quantizer node placed cleanly at -80 deg (clear of Unsloth fan)
    q_ang = math.radians(-80)
    qx = cx + (R1_hub - 10) * math.cos(q_ang)
    qy = cy + (R1_hub - 10) * math.sin(q_ang)
    p.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{qx:.1f}" y2="{qy:.1f}" stroke="{NAVY}" stroke-width="2.6" stroke-linecap="round"/>')
    p.append(f'<circle cx="{qx:.1f}" cy="{qy:.1f}" r="5.5" fill="{NAVY}" stroke="#FFF" stroke-width="1.5"/>')
    p.append(f'<text x="{qx + 10:.1f}" y="{qy - 12:.1f}" font-size="10" font-weight="700" fill="{NAVY}">直连量化 ({prof["d1_dist"]:,})</text>')

    # --- SECTOR 3 (TOP-LEFT: -162 deg to -102 deg) ---
    hubs = prof["top_hubs"][:4]
    if hubs:
        h_angles_deg = [-158, -140, -122, -104][: len(hubs)]
        lbl_ys = [y + 180, y + 146, y + 114, y + 84][: len(hubs)]
        for idx, ((hrepo, hcnt), adeg) in enumerate(zip(hubs, h_angles_deg)):
            ang = math.radians(adeg)
            hx = cx + R1_hub * math.cos(ang)
            hy = cy + R1_hub * math.sin(ang)
            h_sw = min(5.5, max(1.6, 1.3 + math.sqrt(hcnt) * 0.22))
            p.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{hx:.1f}" y2="{hy:.1f}" stroke="{PLUM}" stroke-width="{h_sw:.1f}" stroke-linecap="round"/>')

            n_ch = min(44, max(4, int(round(math.sqrt(hcnt) * 2.1))))
            span = min(20.0, max(8.0, 5.0 + math.sqrt(hcnt) * 0.85))
            for k in range(n_ch):
                cang = math.radians(adeg - span / 2 + k * (span / max(1, n_ch - 1)))
                cr = R2_sub + rng.uniform(-12.0, 8.0)
                chx = cx + cr * math.cos(cang)
                chy = cy + cr * math.sin(cang)
                p.append(f'<line x1="{hx:.1f}" y1="{hy:.1f}" x2="{chx:.1f}" y2="{chy:.1f}" stroke="{LAVENDER}" stroke-opacity="0.55" stroke-width="0.75"/>')
                p.append(f'<circle cx="{chx:.1f}" cy="{chy:.1f}" r="1.9" fill="{PLUM}" fill-opacity="0.82"/>')

            h_rad = min(8.0, max(4.0, 3.2 + math.sqrt(hcnt) * 0.23))
            p.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{h_rad:.1f}" fill="{PLUM}" stroke="#FFF" stroke-width="1.5"/>')

            ly_txt = lbl_ys[idx]
            lx_txt = x + 18
            lbl = f"{short_hub_label(hrepo)} ({hcnt})"
            p.append(f'<text x="{lx_txt}" y="{ly_txt}" font-size="10.2" font-weight="700" fill="{PLUM}">{esc(lbl)}</text>')
            end_lx = lx_txt + len(lbl) * 6.0 + 4
            if end_lx < hx - 12:
                p.append(f'<line x1="{end_lx:.1f}" y1="{ly_txt - 3:.1f}" x2="{hx - h_rad - 2:.1f}" y2="{hy:.1f}" stroke="{LAVENDER}" stroke-width="0.8" stroke-dasharray="2,2"/>')

    # Root center node drawn LAST on top
    p.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="11.5" fill="{INK}" stroke="#FFF" stroke-width="2.5"/>')
    p.append(f'<text x="{cx:.1f}" y="{cy + 3.5:.1f}" text-anchor="middle" font-size="8.5" font-weight="700" fill="#FFF">根</text>')

    # Bottom stat strip inside card
    sy = y + h - 42
    p.append(f'<line x1="{x + 16}" y1="{sy - 8}" x2="{x + w - 16}" y2="{sy - 8}" stroke="{GRID}" stroke-width="1"/>')
    stats = [
        ("直连应用叶", f"{prof['d1_app']:,}", INK),
        ("Unsloth 桥接", f"{prof['d2_uns_app']:,} ({prof['uns_pct']:.0f}%)", TERRA),
        ("出口 GGUF 环", f"{prof['d2_quant_of_comm']:,}", AMBER),
        ("真·跨作者多层", f"{prof['d2_true_cum']:,} ({prof['true_cum_pct']:.1f}%)", PLUM),
    ]
    col_w = (w - 32) / 4.0
    for si, (slbl, sval, scol) in enumerate(stats):
        sx = x + 16 + si * col_w + col_w / 2
        p.append(f'<text x="{sx:.1f}" y="{sy + 7}" text-anchor="middle" font-size="10" fill="{MUTED}">{esc(slbl)}</text>')
        p.append(f'<text x="{sx:.1f}" y="{sy + 24}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{scol}">{esc(sval)}</text>')


def render_fig1_dandelion_forest(profiles: list[dict], out_path: Path) -> None:
    W, H = 1380, 1140
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">']
    p.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')

    p.append(f'<text x="44" y="46" font-size="24" font-weight="700" fill="{INK}">跨代重置的「蒲公英林」：为什么开源模型衍生树 90%+ 是根连叶，以及仅存的三类二层结构</text>')
    p.append(f'<text x="44" y="73" font-size="13.5" fill="{MUTED}">基于全量 35 品牌清洁图谱（快照 2026-12-09）抽取四代代表性官方基座的真实径向拓扑：从 2023 深枝 → 2024–2025 压扁星型 → 2026 新留白再生</text>')

    # Global Legend bar — evenly spaced explicit x positions (zero right-edge clipping)
    ly = 100
    p.append(f'<rect x="44" y="{ly - 15}" width="{W - 88}" height="34" rx="6" fill="#F2ECE3" stroke="{GRID}"/>')
    leg_items = [
        (64, INK, "官方基座根 (Depth 0)"),
        (246, STONE, "直连叶 · 新来者 (Depth 1)"),
        (456, COBALT, "直连叶 · 本家族老作者"),
        (652, TERRA, "Unsloth 入口桥接 (Depth 1→2)"),
        (900, AMBER, "出口 GGUF 封装环 (微调→量化)"),
        (1148, PLUM, "真·次级主干 (官方留白)"),
    ]
    for lx, col, txt in leg_items:
        p.append(f'<circle cx="{lx}" cy="{ly + 2}" r="5" fill="{col}"/>')
        p.append(f'<text x="{lx + 10}" y="{ly + 6}" font-size="11.3" font-weight="700" fill="{INK}">{esc(txt)}</text>')

    cw, ch = 636, 468
    gap_x, gap_y = 20, 20
    x0, y0 = 44, 134
    meta = [
        ("A", "Mistral-7B-v0.1 (2023-09) · 早期深枝型", "官方后训练尚弱，社区自发长出 Zephyr / OpenHermes 等庞大通用次级主干（27.8%）", 101),
        ("B", "Llama-3.1-8B-Instruct (2024-07) · 门禁桥接星型", "通用次级主干被官方吞噬压扁（仅 2.5%），Unsloth 承接 3,725 仓巨型免门禁通道", 202),
        ("C", "Qwen3-8B (2025-04) · 高频换代极扁蒲公英型", "官方多语与推理强化 + 快速换代，97.9% 沦为根连叶（直连 + Unsloth 透传）", 303),
        ("D", "Qwen3.8-27B (2026-08) · 政策/前沿留白再生型", "27B 档出口 GGUF 光环剧增（3,047 仓），同时在去审查与企业代理处重长次级主干", 404),
    ]
    for i, (prof, (badge, ttl, sub, seed)) in enumerate(zip(profiles, meta)):
        col_i = i % 2
        row_i = i // 2
        px = x0 + col_i * (cw + gap_x)
        py = y0 + row_i * (ch + gap_y)
        draw_radial_tree_panel(p, px, py, cw, ch, badge, ttl, sub, prof, seed)

    p.append(f'<text x="44" y="{H - 18}" font-size="11.5" fill="{MUTED}">注：每个面板均按对应官方仓库真实清洁节点比例采样绘制（已剔除刷量矿工与非文本寄生）；所有计数与次级主干名称均来自 dataset/derivatives/*.csv 真实记录。</text>')
    p.append("</svg>")
    render_png("\n".join(p), W, H, out_path)


def compute_fig2_data(
    official, official_accts, nodes, node_brand, node_root, node_min_depth, node_parents, node_cls, node_csec, sweep_authors
):
    # Panel A: True cross-author cumulative branching rate (fixed 180-day window) across iconic generations (2023-2026)
    gen_tot_180, gen_cum_180 = Counter(), Counter()
    gen_launch_str = {}
    for cid, cl in node_cls.items():
        if cl != "app":
            continue
        rt = node_root[cid]
        o = official.get(rt)
        if not o:
            continue
        rdt = ad.parse_dt(o["created_at"])
        cdt = nodes[cid]["dt"]
        if not rdt or not cdt:
            continue
        age_d = (cdt - rdt).total_seconds() / 86400.0
        if not (0 <= age_d <= 180):
            continue
        res = ad.map_official_gen(o["brand"], rt, o["model_type"])
        if not res:
            continue
        gkey = f"{o['brand']}:{res[1]}"
        if gkey not in gen_launch_str or o["created_at"][:7] < gen_launch_str[gkey]:
            gen_launch_str[gkey] = o["created_at"][:7]
        d = node_min_depth[cid]
        a = nodes[cid]["author"]
        is_cum = False
        if d >= 2:
            ps = [p for p, rel, cd, pd in node_parents[cid] if cd == d and pd == d - 1]
            if ps:
                p0 = ps[0]
                pa = nodes[p0]["author"] if p0 in nodes else p0.split("/")[0]
                pcl = node_cls.get(p0, "unknown")
                if pa not in ad.INFRA_AUTHORS and pa not in ("Gensyn", "lerobot") and pa not in official_accts and pcl != "dist" and pa != a:
                    is_cum = True
        gen_tot_180[gkey] += 1
        if is_cum:
            gen_cum_180[gkey] += 1

    # Select 14 landmark chronological generations spanning 2023-2026
    ordered_gens = [
        ("Mistral:Mistral-0.1", "Mistral-7B v0.1", "2023-09", "2023"),
        ("Phi:Phi-2", "Phi-2", "2023-12", "2023"),
        ("Gemma:Gemma-1", "Gemma-1", "2024-02", "2024"),
        ("Llama:Llama-3", "Llama-3 (8B)", "2024-04", "2024"),
        ("Gemma:Gemma-2", "Gemma-2", "2024-06", "2024"),
        ("Llama:Llama-3.1", "Llama-3.1 (8B)", "2024-07", "2024"),
        ("Qwen:Qwen2.5", "Qwen2.5", "2024-09", "2024"),
        ("Llama:Llama-3.2", "Llama-3.2 (1B/3B)", "2024-09", "2024"),
        ("Phi:Phi-4", "Phi-4 (14B)", "2024-12", "2024"),
        ("Gemma:Gemma-3", "Gemma-3", "2025-02", "2025"),
        ("Qwen:Qwen3", "Qwen3", "2025-04", "2025"),
        ("Qwen:Qwen3.5", "Qwen3.5", "2026-02", "2026"),
        ("Gemma:Gemma-4", "Gemma-4 (12B/31B)", "2026-03", "2026"),
        ("Qwen:Qwen3.8", "Qwen3.8 (27B)", "2026-08", "2026"),
    ]
    panel_a = []
    for gk, lbl, ym, era in ordered_gens:
        t = gen_tot_180[gk]
        c = gen_cum_180[gk]
        panel_a.append({
            "label": lbl, "ym": ym, "era": era,
            "cum": c, "tot": t, "pct": (c / t * 100) if t else 0.0,
        })

    # Panel B: Tree structural position (Sub-trunk vs Leaf) -> 180-day veteran moves (Application Layer)
    gen_roots = defaultdict(list)
    root_to_gen = {}
    for repo, o in official.items():
        res = ad.map_official_gen(o["brand"], repo, o["model_type"])
        if res:
            key = (o["brand"], res[0], res[1])
            gen_roots[key].append(repo)
            root_to_gen[repo] = key
    gen_launch = {k: min(ad.parse_dt(official[r]["created_at"]) for r in rs) for k, rs in gen_roots.items()}
    tier_gens = defaultdict(list)
    brand_gens = defaultdict(list)
    for k, dt in gen_launch.items():
        tier_gens[(k[0], k[1])].append((dt, k))
        brand_gens[k[0]].append((dt, k))
    for k in tier_gens:
        tier_gens[k].sort()

    gen_ev = defaultdict(list)
    all_ev = defaultdict(list)
    for cid, cl in node_cls.items():
        if cl not in ("dist", "app", "merge"):
            continue
        info = nodes[cid]
        if not info["dt"]:
            continue
        key = root_to_gen.get(node_root[cid])
        if key:
            gen_ev[key].append((cid, info["dt"], info["author"], cl, info["likes"], node_csec[cid]))
        all_ev[info["author"]].append((info["dt"], node_brand[cid], key))
    for a in all_ev:
        all_ev[a].sort(key=lambda x: x[0])

    pos_moves = defaultdict(Counter)
    for (b, tier), glist in tier_gens.items():
        for i in range(len(glist) - 1):
            t_prev, k_prev = glist[i]
            t_next, k_next = glist[i + 1]
            if (ad.SNAPSHOT_DT - t_next).days < 180 or (t_next - t_prev).days < 25:
                continue
            newer = {
                k for dt, k in brand_gens[b]
                if (t_next - timedelta(days=7)) <= dt <= (t_next + timedelta(days=180)) and k != k_prev
            }
            a_lk, a_cs = Counter(), Counter()
            for cid, dt, a, cl, lk, cs in gen_ev[k_prev]:
                if dt < t_next and cl == "app" and a not in sweep_authors:
                    a_lk[a] += lk
                    a_cs[a] += cs
            for a in a_lk:
                if a_cs[a] >= 5:
                    pos = "4_major_subtrunk"
                elif a_cs[a] >= 1:
                    pos = "3_minor_subtrunk"
                elif a_lk[a] >= 1:
                    pos = "2_liked_leaf"
                else:
                    pos = "1_unliked_leaf"
                mv = "silent"
                for dt, eb, ek in all_ev[a]:
                    diff = (dt - t_next).total_seconds()
                    if diff < 0:
                        continue
                    if diff >= 180 * 86400:
                        break
                    if ek == k_next or (eb == b and ek in newer):
                        mv = "follow"
                    elif eb == b:
                        mv = "stay"
                    else:
                        mv = "switch"
                    break
                pos_moves[pos][mv] += 1

    return panel_a, pos_moves


def render_fig2_morphology_and_subtrunk(panel_a: list[dict], pos_moves: dict, out_path: Path) -> None:
    W, H = 1320, 678
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">']
    p.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    p.append(f'<text x="48" y="48" font-size="23" font-weight="700" fill="{INK}">树形态学的双重量化发现：先压扁后留白反弹，且「树上位置」决定跨树游牧</text>')
    p.append(f'<text x="48" y="75" font-size="13.5" fill="{MUTED}">左图固定 180 天窗口追踪真实跨作者多层累积率的代际演化；右图检验应用层作者在上一代树上的位置如何预测换代去向</text>')

    # LEFT PANEL: 2023-2026 True Cumulative Branching Rate
    lx, ly = 48, 122
    p.append(f'<text x="{lx}" y="{ly - 12}" font-size="16" font-weight="700" fill="{INK}">A. 真实跨作者多层累积率（前 180 天，剔除镜像/量化/自链）</text>')

    era_colors = {"2023": PLUM, "2024": COBALT, "2025": SKY, "2026": TERRA}
    # Era legend
    elx = lx
    for etxt, ecol in [("2023 通用留白期", PLUM), ("2024–2025 官方吞噬压扁期", COBALT), ("2026 去审查/蒸馏新留白", TERRA)]:
        p.append(f'<rect x="{elx}" y="{ly + 4}" width="12" height="12" rx="2" fill="{ecol}"/>')
        p.append(f'<text x="{elx + 17}" y="{ly + 14}" font-size="11.5" fill="{INK}">{esc(etxt)}</text>')
        elx += len(etxt) * 11.5 + 34

    ax = lx + 175
    aw = 375
    top_y = ly + 34
    step_y = 32
    bot_y = top_y + len(panel_a) * step_y
    max_v = 24.0

    for tick in (0, 5, 10, 15, 20):
        gx = ax + tick / max_v * aw
        p.append(f'<line x1="{gx:.1f}" y1="{top_y}" x2="{gx:.1f}" y2="{bot_y}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<text x="{gx:.1f}" y="{bot_y + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{tick}%</text>')

    for i, row in enumerate(panel_a):
        cy = top_y + i * step_y + 16
        col = PLUM if row["era"] == "2023" else (TERRA if row["era"] == "2026" else COBALT)
        bw = max(2.0, row["pct"] / max_v * aw)
        # subtle regime divider lines
        if i in (2, 11):
            p.append(f'<line x1="{lx}" y1="{cy - 16}" x2="{ax + aw + 30}" y2="{cy - 16}" stroke="{AXIS}" stroke-width="1" stroke-dasharray="3,3"/>')
        p.append(f'<text x="{ax - 10}" y="{cy + 4}" text-anchor="end" font-size="11.8" font-weight="700" fill="{INK}">{esc(row["label"])} <tspan font-weight="400" fill="{MUTED}" font-size="10.5">({row["ym"]})</tspan></text>')
        p.append(f'<line x1="{ax}" y1="{cy}" x2="{ax + bw:.1f}" y2="{cy}" stroke="{col}" stroke-width="3.2" stroke-linecap="round"/>')
        p.append(f'<circle cx="{ax + bw:.1f}" cy="{cy}" r="5.0" fill="{col}"/>')
        p.append(f'<text x="{ax + bw + 9:.1f}" y="{cy + 4}" font-size="11.5" font-weight="700" fill="{col}">{row["pct"]:.1f}%</text>')

    # Divider
    p.append(f'<line x1="654" y1="108" x2="654" y2="595" stroke="{GRID}" stroke-width="1.5"/>')

    # RIGHT PANEL: Tree Position -> 180-day Move (Staircase + Tree-Hopper Paradox)
    rx = 688
    tot_n = sum(sum(c.values()) for c in pos_moves.values())
    p.append(f'<text x="{rx}" y="{ly - 12}" font-size="16" font-weight="700" fill="{INK}">B. 树上结构位置 vs. 换代后 180 天去向（应用层 N={tot_n:,}）</text>')

    # Legend
    rlx = rx
    for ltxt, lcol in [("跟进本家族", COBALT), ("留守旧代", AMBER), ("转投其他34品牌", TERRA), ("全样本沉默", LIGHT_STONE)]:
        p.append(f'<rect x="{rlx}" y="{ly + 4}" width="12" height="12" rx="2" fill="{lcol}"/>')
        p.append(f'<text x="{rlx + 17}" y="{ly + 14}" font-size="11.5" fill="{INK}">{esc(ltxt)}</text>')
        rlx += len(ltxt) * 12 + 34

    rows_b = [
        ("1_unliked_leaf", "0 赞纯叶节点", "无跨作者子节点"),
        ("2_liked_leaf", "有赞纯叶节点", "likes≥1，无子节点"),
        ("3_minor_subtrunk", "小型次级主干", "衍生 1–4 跨作者仓"),
        ("4_major_subtrunk", "核心次级主干", "衍生 ≥5 跨作者仓"),
    ]
    bx = rx + 135
    bw = 445
    bt = ly + 42
    bh_step = 86
    bb = bt + len(rows_b) * bh_step

    for pct in (0, 25, 50, 75, 100):
        gx = bx + pct / 100.0 * bw
        p.append(f'<line x1="{gx:.1f}" y1="{bt}" x2="{gx:.1f}" y2="{bb}" stroke="{GRID}" stroke-width="1"/>')
        p.append(f'<text x="{gx:.1f}" y="{bb + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{pct}%</text>')

    for i, (pk, t1, t2) in enumerate(rows_b):
        c = pos_moves[pk]
        n = sum(c.values())
        cy = bt + i * bh_step + 18
        p.append(f'<text x="{bx - 12}" y="{cy + 15}" text-anchor="end" font-size="13" font-weight="700" fill="{INK}">{esc(t1)}</text>')
        p.append(f'<text x="{bx - 12}" y="{cy + 32}" text-anchor="end" font-size="10.5" fill="{MUTED}">{esc(t2)} (n={n:,})</text>')

        segs = [
            (c["follow"] / n * 100, COBALT, "#FFF"),
            (c["stay"] / n * 100, AMBER, "#FFF"),
            (c["switch"] / n * 100, TERRA, "#FFF"),
            (c["silent"] / n * 100, LIGHT_STONE, INK),
        ]
        cur_x = bx
        for val, col, tcol in segs:
            w = val / 100.0 * bw
            p.append(f'<rect x="{cur_x:.1f}" y="{cy}" width="{w:.1f}" height="38" fill="{col}"/>')
            if val >= 7.0:
                p.append(f'<text x="{cur_x + w / 2:.1f}" y="{cy + 24}" text-anchor="middle" font-size="11.8" font-weight="700" fill="{tcol}">{val:.1f}%</text>')
            cur_x += w

    # Key takeaway callout box below Panel B
    box_y = bb + 36
    p.append(f'<rect x="{rx}" y="{box_y}" width="582" height="72" rx="6" fill="#F2ECE3" stroke="{GRID}"/>')
    p.append(f'<text x="{rx + 16}" y="{box_y + 24}" font-size="12.8" font-weight="700" fill="{NAVY}">核心洞见：「树位阶梯」与「配方游牧（Tree-Hopping）」并存</text>')
    p.append(f'<text x="{rx + 16}" y="{box_y + 45}" font-size="11.8" fill="{INK}">① 树上越接近主干，跟进率越高（2.5% → 15.5%，6.2 倍梯度），沉默率腰斩；</text>')
    p.append(f'<text x="{rx + 16}" y="{box_y + 63}" font-size="11.8" fill="{TERRA}" font-weight="700">② 但核心次级主干作者转投他牌（25.6%）仍远高于忠于原家族（15.5%）——可移植配方不锁定单一基座。</text>')

    p.append(f'<text x="48" y="{H - 16}" font-size="11.5" fill="{MUTED}">注：图 B 仅纳入清洁应用互补层（已剔除全部量化/分发账号、刷量矿工与科研单日批量实验账号），跨品牌转投基于全量 35 品牌追踪。</text>')
    p.append("</svg>")
    render_png("\n".join(p), W, H, out_path)


def main() -> None:
    print("Loading full 35-brand graph...")
    (
        official, official_accts, nodes, node_brand, node_root,
        node_min_depth, node_rels, node_parents, children,
        node_cls, node_csec, sweep_authors, author_first_brand,
    ) = load_full_graph()

    showcase_roots = [
        "mistralai/Mistral-7B-v0.1",
        "meta-llama/Llama-3.1-8B-Instruct",
        "Qwen/Qwen3-8B",
        "Qwen/Qwen3.8-27B",
    ]
    profiles = [
        extract_tree_profile(
            rt, official, official_accts, nodes, node_brand, node_root,
            node_min_depth, node_parents, node_cls, author_first_brand,
        )
        for rt in showcase_roots
    ]
    for pr in profiles:
        print(
            f"  {pr['root']:36s} d1_app={pr['d1_app']:5d} uns={pr['d2_uns_app']:4d} "
            f"q_comm={pr['d2_quant_of_comm']:4d} true_cum={pr['d2_true_cum']:4d} ({pr['true_cum_pct']:.1f}%)"
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    render_fig1_dandelion_forest(profiles, OUT_DIR / "tree_fig1_dandelion_forest.png")

    panel_a, pos_moves = compute_fig2_data(
        official, official_accts, nodes, node_brand, node_root,
        node_min_depth, node_parents, node_cls, node_csec, sweep_authors,
    )
    render_fig2_morphology_and_subtrunk(panel_a, pos_moves, OUT_DIR / "tree_fig2_morphology_and_subtrunk.png")


if __name__ == "__main__":
    main()
