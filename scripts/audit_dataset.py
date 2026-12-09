#!/usr/bin/env python3
"""Comprehensive reproducible audit & exploratory analysis for open-model-rebuild dataset.

Zero external dependencies (Python 3.10+ stdlib only).
Reads dataset/official_repos.csv and dataset/derivatives/*.csv (snapshot 2026-12-09),
performs schema/DAG/cleaning/spam/pass-through audits, and runs full-scale H1-H3
preliminary stress tests aligned with docs/proposal-v4.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = REPO_ROOT / "dataset"
OFFICIAL_PATH = DATASET_DIR / "official_repos.csv"
DERIV_DIR = DATASET_DIR / "derivatives"
SNAPSHOT_DT = datetime(2026, 12, 9, 0, 0, 0, tzinfo=timezone.utc)

# --- Cleaning rules aligned with Proposal v4 (Rules A, B, C + Spam/Pass-through) ---
TS_FARM_RE = re.compile(r"-\d{10}$")
UUID_FARM_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I
)
FLOCK_FARM_RE = re.compile(r"^task-\d+-", re.I)

QUANT_SUFFIX_RE = re.compile(
    r"(?:[-_](?:gguf|awq|gptq|fp8|fp4|int4|int8|nf4|bnb[-_]?4bit|bnb[-_]?8bit|"
    r"4bit|8bit|exl2|exl3|mlx|onnx|ov|openvino|litert|nvfp4|w4a16|w8a8|w8a16|"
    r"mxfp4|q4_k|q8_0|imatrix|compressed|basalt))(?=$|[-_.])",
    re.I,
)

INFRA_AUTHORS = {
    "unsloth", "mradermacher", "bartowski", "lmstudio-community", "mlx-community",
    "TheBloke", "RedHatAI", "neuralmagic", "MaziyarPanahi", "QuantFactory",
    "ggml-org", "litert-community", "onnx-community", "cyankiwi", "DevQuasar",
    "tensorblock", "second-state", "NexaAI", "NexaAIDev", "Triangle104",
    "bullerwins", "nightmedia", "cpatonn", "AxionML", "ubergarm", "Aesir-Quant",
    "jesdga", "prism-ml", "Comfy-Org", "alphaedge-ai", "fbaldassarri", "FabioTrindade",
}

PASSTHROUGH_AUTHORS = {
    "unsloth", "mlx-community", "TheBloke", "lmstudio-community",
    "RedHatAI", "bartowski", "mradermacher",
}

TOP6_INFRA = {
    "unsloth", "bartowski", "mradermacher",
    "lmstudio-community", "mlx-community", "ggml-org",
}

NON_TEXT_PTAGS = {
    "robotics", "text-to-video", "text-to-image", "image-to-video",
    "text-to-speech", "automatic-speech-recognition", "audio-to-audio",
    "image-classification", "object-detection", "image-segmentation",
    "depth-estimation", "video-classification", "image-to-image",
    "feature-extraction", "sentence-similarity", "text-ranking",
    "reinforcement-learning",
}

NON_TEXT_LIBS = {
    "lerobot", "diffusers", "diffusion-single-file",
    "sentence-transformers", "omnivoice",
}

QUANT_LIBS = {
    "mlx", "gguf", "llama.cpp", "onnx", "openvino", "litert-lm",
    "exllamav3", "mlc-llm", "transformers.js", "basalt",
}


def parse_dt(s: str) -> datetime | None:
    if not s:
        return None
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def parse_int(s: str | None, default: int = 0) -> int:
    if not s:
        return default
    try:
        return int(float(s))
    except ValueError:
        return default


def gini(values: list[int | float]) -> float:
    vals = sorted(v for v in values if v >= 0)
    n = len(vals)
    if n == 0:
        return 0.0
    total = sum(vals)
    if total == 0:
        return 0.0
    cum = sum(i * v for i, v in enumerate(vals, 1))
    return (2.0 * cum) / (n * total) - (n + 1.0) / n


def spearman(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 3:
        return float("nan")

    def ranks(arr: list[float]) -> list[float]:
        order = sorted(range(n), key=lambda i: arr[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and arr[order[j + 1]] == arr[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den > 0 else float("nan")


def mann_whitney_p(x: list[float], y: list[float]) -> float:
    n1, n2 = len(x), len(y)
    if n1 == 0 or n2 == 0:
        return float("nan")
    comb = [(v, 0) for v in x] + [(v, 1) for v in y]
    comb.sort(key=lambda t: t[0])
    ranks = [0.0] * (n1 + n2)
    i = 0
    tie_term = 0.0
    while i < len(comb):
        j = i
        while j + 1 < len(comb) and comb[j + 1][0] == comb[i][0]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        t = j - i + 1
        if t > 1:
            tie_term += t * (t * t - 1)
        for k in range(i, j + 1):
            ranks[k] = avg
        i = j + 1
    r1 = sum(ranks[k] for k in range(len(comb)) if comb[k][1] == 0)
    u1 = r1 - n1 * (n1 + 1) / 2.0
    mu = n1 * n2 / 2.0
    N = n1 + n2
    var = (n1 * n2 / 12.0) * ((N + 1) - tie_term / (N * (N - 1)))
    if var <= 0:
        return 1.0
    z = (abs(u1 - mu) - 0.5) / math.sqrt(var)
    return math.erfc(z / math.sqrt(2.0))


def check_bom(path: Path) -> bool:
    with open(path, "rb") as f:
        return f.read(3) == b"\xef\xbb\xbf"


def map_official_gen(brand: str, repo: str, mtype: str) -> tuple[str, str] | None:
    """Map core text/flagship official repos to (size_tier, generation_label)."""
    name = repo.split("/", 1)[1]
    nl = name.lower()
    skip_kw = [
        "coder", "math", "audio", "tts", "ocr", "guard", "shield", "medgemma", "txgemma",
        "codegemma", "translategemma", "functiongemma", "recurrentgemma", "paligemma",
        "embed", "rerank", "prm", "reward", "image", "omni", "speech", "voxtral", "vl-", "-vl",
        "vision", "distill", "safeguard", "prover", "mamba", "docling", "parse", "cosmos",
        "smolvlm", "smolvla", "tulu", "molmo", "longwriter", "cogview", "cogvlm",
    ]
    if any(k in nl for k in skip_kw):
        return None

    if brand == "Qwen":
        m = re.match(
            r"^(Qwen(?:1\.5|2\.5|2|3\.5|3\.6|3\.8|3|4))-([0-9.]+B(?:-A[0-9.]+B)?)"
            r"(?:$|-(?:Base|Instruct|Chat|Thinking|FP8|AWQ|GPTQ|GGUF|2507).*)",
            name,
        )
        if not m:
            return None
        ver, sz = m.group(1), m.group(2)
        if ver == "Qwen3" and "2507" in name:
            ver = "Qwen3-2507"
        tier_map = {
            "0.5B": "Qwen_0.5-0.8B", "0.6B": "Qwen_0.5-0.8B", "0.8B": "Qwen_0.5-0.8B",
            "1.5B": "Qwen_1.5-2B", "1.7B": "Qwen_1.5-2B", "1.8B": "Qwen_1.5-2B", "2B": "Qwen_1.5-2B",
            "3B": "Qwen_3-4B", "4B": "Qwen_3-4B",
            "7B": "Qwen_7-9B", "8B": "Qwen_7-9B", "9B": "Qwen_7-9B",
            "14B": "Qwen_14B",
            "27B": "Qwen_27-32B", "32B": "Qwen_27-32B",
            "30B-A3B": "Qwen_30-35B-MoE", "35B-A3B": "Qwen_30-35B-MoE",
            "72B": "Qwen_72B",
        }
        return (tier_map[sz], ver) if sz in tier_map else None

    if brand == "Llama":
        if re.match(r"^Llama-2-7b(?:-hf|-chat-hf)?$", name):
            return ("Llama_7-8B", "Llama-2")
        if re.match(r"^Meta-Llama-3-8B(?:-Instruct)?$", name):
            return ("Llama_7-8B", "Llama-3")
        if re.match(r"^Llama-3\.1-8B(?:-Instruct)?$", name):
            return ("Llama_7-8B", "Llama-3.1")
        if re.match(r"^Llama-3\.2-(?:1B|3B)(?:-Instruct.*)?$", name):
            return ("Llama_1-3B", "Llama-3.2")
        if re.match(r"^Llama-2-70b(?:-hf|-chat-hf)?$", name):
            return ("Llama_70B", "Llama-2-70B")
        if re.match(r"^Meta-Llama-3-70B(?:-Instruct)?$", name):
            return ("Llama_70B", "Llama-3-70B")
        if re.match(r"^Llama-3\.1-70B(?:-Instruct.*)?$", name):
            return ("Llama_70B", "Llama-3.1-70B")
        if re.match(r"^Llama-3\.3-70B(?:-Instruct.*)?$", name):
            return ("Llama_70B", "Llama-3.3-70B")
        if re.match(r"^Llama-4-(?:Scout|Maverick)-17B", name):
            return ("Llama_70B", "Llama-4")
        return None

    if brand == "Gemma":
        if re.match(r"^gemma-(?:1\.1-)?2b(?:-it)?$", nl):
            return ("Gemma_2-4B", "Gemma-1")
        if re.match(r"^gemma-2-2b(?:-it)?$", nl):
            return ("Gemma_2-4B", "Gemma-2")
        if re.match(r"^gemma-3-4b-(?:pt|it)$", nl):
            return ("Gemma_2-4B", "Gemma-3")
        if re.match(r"^gemma-4-e(?:2|4)b(?:-it)?$", nl):
            return ("Gemma_2-4B", "Gemma-4-E")
        if re.match(r"^gemma-(?:1\.1-)?7b(?:-it)?$", nl):
            return ("Gemma_7-12B", "Gemma-1")
        if re.match(r"^gemma-2-9b(?:-it)?$", nl):
            return ("Gemma_7-12B", "Gemma-2")
        if re.match(r"^gemma-3-12b-(?:pt|it)$", nl):
            return ("Gemma_7-12B", "Gemma-3")
        if re.match(r"^gemma-4-12b(?:-it)?$", nl):
            return ("Gemma_7-12B", "Gemma-4")
        if re.match(r"^gemma-2-27b(?:-it)?$", nl):
            return ("Gemma_27-31B", "Gemma-2")
        if re.match(r"^gemma-3-27b-(?:pt|it)$", nl):
            return ("Gemma_27-31B", "Gemma-3")
        if re.match(r"^gemma-4-(?:31b|26b-a4b)(?:-it)?$", nl):
            return ("Gemma_27-31B", "Gemma-4")
        return None

    if brand == "Mistral":
        if re.match(r"^Mistral-7B-(?:v0\.1|Instruct-v0\.1)$", name):
            return ("Mistral_7-8B", "Mistral-0.1")
        if re.match(r"^Mistral-7B-Instruct-v0\.2$", name):
            return ("Mistral_7-8B", "Mistral-0.2")
        if re.match(r"^Mistral-7B-(?:v0\.3|Instruct-v0\.3)$", name):
            return ("Mistral_7-8B", "Mistral-0.3")
        if re.match(r"^Ministral-8B-Instruct-2410$", name):
            return ("Mistral_7-8B", "Ministral-8B-2410")
        if re.match(r"^Ministral-3-8B-(?:Base|Instruct)-2512", name):
            return ("Mistral_7-8B", "Ministral-3-8B")
        if re.match(r"^Mistral-Small-Instruct-2409$", name):
            return ("Mistral_22-24B", "Mistral-Small-2409")
        if re.match(r"^Mistral-Small-24B-(?:Base|Instruct)-2501$", name):
            return ("Mistral_22-24B", "Mistral-Small-2501")
        if re.match(r"^Mistral-Small-3\.1-24B-(?:Base|Instruct)-2503$", name):
            return ("Mistral_22-24B", "Mistral-Small-3.1")
        if re.match(r"^Mistral-Small-3\.2-24B-Instruct-2506$", name):
            return ("Mistral_22-24B", "Mistral-Small-3.2")
        return None

    if brand == "Phi":
        if name == "phi-1_5":
            return ("Phi_mini", "Phi-1.5")
        if name == "phi-2":
            return ("Phi_mini", "Phi-2")
        if re.match(r"^Phi-3-mini-(?:4k|128k)-instruct$", name):
            return ("Phi_mini", "Phi-3-mini")
        if name == "Phi-3.5-mini-instruct":
            return ("Phi_mini", "Phi-3.5-mini")
        if re.match(r"^Phi-4-mini-(?:instruct|reasoning)$", name):
            return ("Phi_mini", "Phi-4-mini")
        if re.match(r"^Phi-3-medium-(?:4k|128k)-instruct$", name):
            return ("Phi_14B", "Phi-3-medium")
        if nl == "phi-4":
            return ("Phi_14B", "Phi-4")
        return None

    if brand == "SmolLM":
        if re.match(r"^SmolLM-(?:135M|360M|1\.7B)(?:-Instruct)?$", name):
            return ("SmolLM_all", "SmolLM-1")
        if re.match(r"^SmolLM2-(?:135M|360M|1\.7B)(?:-Instruct)?$", name):
            return ("SmolLM_all", "SmolLM-2")
        if re.match(r"^SmolLM3-3B(?:-Base)?$", name):
            return ("SmolLM_all", "SmolLM-3")
        return None

    if brand == "OLMo":
        if re.match(r"^OLMo-7B(?:-hf|-0724-hf|-Instruct-hf)?$", name):
            return ("OLMo_7B", "OLMo-1")
        if re.match(r"^OLMo-2-1124-7B(?:-Instruct|-SFT|-DPO)?$", name):
            return ("OLMo_7B", "OLMo-2")
        if re.match(r"^Olmo-3-(?:1025-)?7B(?:-Instruct|-Think|-Instruct-SFT|-Instruct-DPO)?$", name):
            return ("OLMo_7B", "OLMo-3")
        return None

    if brand == "Granite":
        if re.match(r"^granite-3\.0-8b-(?:base|instruct)$", nl):
            return ("Granite_8B", "Granite-3.0")
        if re.match(r"^granite-3\.1-8b-(?:base|instruct)$", nl):
            return ("Granite_8B", "Granite-3.1")
        if re.match(r"^granite-3\.3-8b-(?:base|instruct)$", nl):
            return ("Granite_8B", "Granite-3.3")
        if re.match(r"^granite-4\.0-(?:h-tiny|tiny-preview|micro|h-micro)$", nl):
            return ("Granite_8B", "Granite-4.0")
        if nl == "granite-4.1-8b":
            return ("Granite_8B", "Granite-4.1")
        if nl == "granite-4.2-8b":
            return ("Granite_8B", "Granite-4.2")
        return None

    if brand == "LFM":
        if re.match(r"^LFM2-1\.2B", name) and "GGUF" not in name:
            return ("LFM_1-2B", "LFM2")
        if re.match(r"^LFM2\.5-1\.2B-(?:Base|Instruct|Thinking)$", name):
            return ("LFM_1-2B", "LFM2.5")
        if re.match(r"^LFM3-1\.7B(?:-Base)?$", name):
            return ("LFM_1-2B", "LFM3")
        if name == "LFM2-350M":
            return ("LFM_350M", "LFM2-350M")
        if re.match(r"^LFM2\.5-350M(?:-Base)?$", name):
            return ("LFM_350M", "LFM2.5-350M")
        if name == "LFM2-8B-A1B":
            return ("LFM_8B-MoE", "LFM2-8B")
        if re.match(r"^LFM2\.5-8B-A1B(?:-Base)?$", name):
            return ("LFM_8B-MoE", "LFM2.5-8B")
        return None

    if brand == "GLM":
        if nl == "chatglm3-6b":
            return ("GLM_6-9B", "ChatGLM3")
        if re.match(r"^glm-4-9b(?:-chat)?$", nl):
            return ("GLM_6-9B", "GLM-4-9B")
        if re.match(r"^GLM-4-9B-(?:0414|Base-0414)$", name):
            return ("GLM_6-9B", "GLM-4-0414")
        if re.match(r"^GLM-4\.5(?:-Air|-Air-Base|-Base)?$", name):
            return ("GLM_MoE", "GLM-4.5")
        if name == "GLM-4.6":
            return ("GLM_MoE", "GLM-4.6")
        if re.match(r"^GLM-4\.7(?:-Flash)?$", name):
            return ("GLM_MoE", "GLM-4.7")
        if name == "GLM-5":
            return ("GLM_MoE", "GLM-5")
        if name == "GLM-5.1":
            return ("GLM_MoE", "GLM-5.1")
        if re.match(r"^GLM-5\.2(?:-FP8)?$", name):
            return ("GLM_MoE", "GLM-5.2")
        if re.match(r"^GLM-5\.3(?:-Flash|-BF16|-Flash-BF16)?$", name):
            return ("GLM_MoE", "GLM-5.3")
        return None

    if brand == "DeepSeek":
        if name == "DeepSeek-V3":
            return ("DeepSeek_Flagship", "DeepSeek-V3")
        if name == "DeepSeek-R1":
            return ("DeepSeek_Flagship", "DeepSeek-R1")
        if name == "DeepSeek-V3-0324":
            return ("DeepSeek_Flagship", "DeepSeek-V3-0324")
        if name == "DeepSeek-R1-0528":
            return ("DeepSeek_Flagship", "DeepSeek-R1-0528")
        if name == "DeepSeek-V4-Flash":
            return ("DeepSeek_Flagship", "DeepSeek-V4-Flash")
        if name == "DeepSeek-V4-Flash-0731":
            return ("DeepSeek_Flagship", "DeepSeek-V4-0731")
        if re.match(r"^DeepSeek-V4\.1-Flash(?:-1017)?$", name):
            return ("DeepSeek_Flagship", "DeepSeek-V4.1")
        return None

    if brand == "MiniMax":
        if name in ("MiniMax-M2", "MiniMax-M2.1", "MiniMax-M2.5", "MiniMax-M2.7"):
            return ("MiniMax_Flagship", name)
        if name in ("MiniMax-M3", "MiniMax-M3-MXFP8"):
            return ("MiniMax_Flagship", "MiniMax-M3")
        return None

    if brand == "Kimi":
        if name in ("Kimi-K2-Base", "Kimi-K2-Instruct", "Kimi-K2-Instruct-0905", "Kimi-K2-Thinking"):
            return ("Kimi_Flagship", "Kimi-K2")
        if name == "Kimi-K2.5":
            return ("Kimi_Flagship", "Kimi-K2.5")
        if name in ("Kimi-K2.6", "Kimi-K2.7-Code"):
            return ("Kimi_Flagship", "Kimi-K2.6")
        if name == "Kimi-K3":
            return ("Kimi_Flagship", "Kimi-K3")
        return None

    return None


def run_audit() -> dict:
    # 1. Official repos
    official: dict[str, dict] = {}
    official_accounts: set[str] = set()
    brand_official_cnt = Counter()
    brand_account = {}
    with open(OFFICIAL_PATH, "r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            official[r["repo"]] = r
            official_accounts.add(r["account"])
            brand_official_cnt[r["brand"]] += 1
            brand_account[r["brand"]] = r["account"]

    # 2. Derivatives
    deriv_files = sorted(DERIV_DIR.glob("*.csv"))
    total_edges = 0
    off_edges = 0
    nodes: dict[str, dict] = {}
    node_brand: dict[str, str] = {}
    node_root: dict[str, str] = {}
    node_min_depth: dict[str, int] = {}
    node_rels: dict[str, set[str]] = defaultdict(set)
    node_parents: dict[str, list[tuple[str, str, int, int]]] = defaultdict(list)
    children_all: dict[str, list[tuple[str, str, str]]] = defaultdict(list)

    for path in deriv_files:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                total_edges += 1
                if r["child_is_official"] == "1":
                    off_edges += 1
                    continue
                cid = r["id"]
                parent = r["parent"]
                rel = r["relation"]
                depth = parse_int(r["depth"])
                pdepth = parse_int(r["parent_depth"])
                node_rels[cid].add(rel)
                node_parents[cid].append((parent, rel, depth, pdepth))
                children_all[parent].append((cid, rel, r["author"]))
                if cid not in node_min_depth or depth < node_min_depth[cid]:
                    node_min_depth[cid] = depth
                    node_root[cid] = r["root"]
                    node_brand[cid] = r["brand"]
                if cid not in nodes:
                    nodes[cid] = {
                        "author": r["author"],
                        "dt": parse_dt(r["created_at"]),
                        "ym": r["created_at"][:7],
                        "day": r["created_at"][:10],
                        "downloads": parse_int(r["downloads"]),
                        "downloads_30d": parse_int(r["downloads_30d"]),
                        "likes": parse_int(r["likes"]),
                        "pipeline_tag": r["pipeline_tag"],
                        "library": r["library"],
                        "n_parents": parse_int(r["n_parents"]),
                        "datasets": [d for d in r["datasets"].split("|") if d] if r["datasets"] else [],
                    }

    # 3. Bot-farm & research-sweep identification
    author_cids: dict[str, list[str]] = defaultdict(list)
    for cid, info in nodes.items():
        author_cids[info["author"]].append(cid)

    bot_authors: set[str] = set()
    sweep_authors: set[str] = set()
    for a, cids in author_cids.items():
        cnt = len(cids)
        tot_lk = sum(nodes[c]["likes"] for c in cids)
        sample_names = [c.split("/", 1)[1] for c in cids[:50]]
        bot_match_frac = sum(
            1 for rn in sample_names
            if TS_FARM_RE.search(rn) or UUID_FARM_RE.match(rn) or FLOCK_FARM_RE.match(rn)
        ) / len(sample_names)
        if bot_match_frac >= 0.5 and cnt >= 5 and (tot_lk / cnt) < 0.02:
            bot_authors.add(a)
        elif cnt >= 50 and tot_lk == 0:
            rels = Counter(next(iter(node_rels[c])) for c in cids)
            if rels.most_common(1)[0][0] != "quantized":
                sweep_authors.add(a)

    # 4. Node classification & pass-through detection
    node_class: dict[str, str] = {}
    node_via_unsloth: dict[str, bool] = {}
    node_cross_sec: dict[str, int] = {}

    for cid, info in nodes.items():
        a = info["author"]
        rn = cid.split("/", 1)[1]
        rels = node_rels[cid]
        ch = children_all.get(cid, [])
        node_cross_sec[cid] = len({
            c for c, r, ca in ch
            if r in ("finetune", "adapter", "merge") and ca != a and ca not in bot_authors
        })
        node_via_unsloth[cid] = any(
            pd_c == 2 and pd_p == 1 and p.split("/")[0] == "unsloth"
            for p, _, pd_c, pd_p in node_parents[cid]
        )

        if a in official_accounts:
            node_class[cid] = "official_leak"
        elif (a in bot_authors) or TS_FARM_RE.search(rn) or UUID_FARM_RE.match(rn) or FLOCK_FARM_RE.match(rn):
            node_class[cid] = "bot_farm"
        elif (info["pipeline_tag"] in NON_TEXT_PTAGS) or (info["library"] in NON_TEXT_LIBS) or (a == "Comfy-Org"):
            node_class[cid] = "parasite"
        elif (
            ("quantized" in rels and not (rels & {"finetune", "adapter"}))
            or (a in INFRA_AUTHORS)
            or (info["library"] in QUANT_LIBS)
            or QUANT_SUFFIX_RE.search(rn)
        ):
            node_class[cid] = "dist_layer"
        elif rels & {"finetune", "adapter"}:
            node_class[cid] = "app_layer"
        else:
            node_class[cid] = "merge_only"

    waterfall = Counter(node_class.values())

    # 5. Per-brand comprehensive breakdown (all 35 brands)
    brand_rows = []
    brand_cls = defaultdict(Counter)
    brand_app_l1 = Counter()
    brand_app_authors = defaultdict(set)
    brand_app_uns = Counter()
    for cid, cl in node_class.items():
        b = node_brand[cid]
        brand_cls[b][cl] += 1
        if cl == "app_layer":
            brand_app_authors[b].add(nodes[cid]["author"])
            if nodes[cid]["likes"] >= 1:
                brand_app_l1[b] += 1
            if node_via_unsloth[cid]:
                brand_app_uns[b] += 1

    for b in sorted(brand_official_cnt.keys(), key=lambda x: -sum(brand_cls[x].values())):
        c = brand_cls[b]
        raw = sum(c.values())
        app = c["app_layer"]
        dist = c["dist_layer"]
        brand_rows.append({
            "brand": b,
            "account": brand_account[b],
            "official_repos": brand_official_cnt[b],
            "raw_nonoff": raw,
            "bot_farm": c["bot_farm"],
            "parasite": c["parasite"],
            "dist_layer": dist,
            "app_layer": app,
            "merge_only": c["merge_only"],
            "official_leak": c["official_leak"],
            "app_likes1": brand_app_l1[b],
            "app_authors": len(brand_app_authors[b]),
            "app_via_unsloth_pct": round(brand_app_uns[b] / app * 100, 1) if app else 0.0,
        })

    # 6. Concentration audit: Raw vs Clean Application Layer
    def conc_stats(cids: list[str]) -> dict:
        dls = [nodes[c]["downloads"] for c in cids]
        dl30s = [nodes[c]["downloads_30d"] for c in cids]
        lks = [nodes[c]["likes"] for c in cids]
        a_dl30 = Counter()
        a_lk = Counter()
        for c in cids:
            a_dl30[nodes[c]["author"]] += nodes[c]["downloads_30d"]
            a_lk[nodes[c]["author"]] += nodes[c]["likes"]
        tot_dl30 = sum(dl30s) or 1
        tot_lk = sum(lks) or 1
        return {
            "n": len(cids),
            "gini_dl": round(gini(dls), 4),
            "gini_dl30": round(gini(dl30s), 4),
            "gini_likes": round(gini(lks), 4),
            "top10_author_dl30_pct": round(sum(v for _, v in a_dl30.most_common(10)) / tot_dl30 * 100, 2),
            "top10_author_likes_pct": round(sum(v for _, v in a_lk.most_common(10)) / tot_lk * 100, 2),
        }

    app_cids = [c for c, cl in node_class.items() if cl == "app_layer"]
    concentration = {
        "raw_all": conc_stats(list(nodes.keys())),
        "clean_app": conc_stats(app_cids),
    }

    # 7. Scale stratification
    scale_buckets = [
        ("<1B", 0, 1), ("1-3B", 1, 3), ("3-10B", 3, 10),
        ("10-40B", 10, 40), ("40-150B", 40, 150), (">150B", 150, 1e9),
    ]
    scale_rows = []
    s_dist, s_app, s_app_l1 = Counter(), Counter(), Counter()
    for cid, cl in node_class.items():
        if cl not in ("dist_layer", "app_layer"):
            continue
        o = official.get(node_root[cid])
        if not o or not o["params"]:
            continue
        pB = float(o["params"]) / 1e9
        for lbl, lo, hi in scale_buckets:
            if lo <= pB < hi:
                if cl == "dist_layer":
                    s_dist[lbl] += 1
                else:
                    s_app[lbl] += 1
                    if nodes[cid]["likes"] >= 1:
                        s_app_l1[lbl] += 1
                break
    for lbl, _, _ in scale_buckets:
        tot = s_dist[lbl] + s_app[lbl]
        scale_rows.append({
            "bucket": lbl,
            "total": tot,
            "dist": s_dist[lbl],
            "dist_pct": round(s_dist[lbl] / tot * 100, 1) if tot else 0.0,
            "app": s_app[lbl],
            "app_pct": round(s_app[lbl] / tot * 100, 1) if tot else 0.0,
            "app_likes1": s_app_l1[lbl],
        })

    # 8. Generation mapping & H1/H3/H2
    gen_roots = defaultdict(list)
    root_to_gen = {}
    gen_mtypes = defaultdict(Counter)
    for repo, o in official.items():
        res = map_official_gen(o["brand"], repo, o["model_type"])
        if res:
            tier, ver = res
            key = (o["brand"], tier, ver)
            gen_roots[key].append(repo)
            root_to_gen[repo] = key
            if o["model_type"]:
                gen_mtypes[key][o["model_type"]] += 1

    gen_launch = {}
    gen_arch = {}
    for key, repos in gen_roots.items():
        dts = [parse_dt(official[r]["created_at"]) for r in repos if official[r]["created_at"]]
        gen_launch[key] = min(dts)
        gen_arch[key] = gen_mtypes[key].most_common(1)[0][0] if gen_mtypes[key] else "unknown"

    tier_gens = defaultdict(list)
    brand_gen_launches = defaultdict(list)
    for key in gen_roots:
        b, tier, _ = key
        tier_gens[(b, tier)].append((gen_launch[key], key))
        brand_gen_launches[b].append((gen_launch[key], key))
    for k in tier_gens:
        tier_gens[k].sort()

    author_first_global = {}
    author_first_brand = defaultdict(dict)
    author_gen_events = defaultdict(list)
    author_all_events = defaultdict(list)

    for cid, cl in node_class.items():
        if cl not in ("dist_layer", "app_layer", "merge_only"):
            continue
        info = nodes[cid]
        dt = info["dt"]
        if not dt:
            continue
        a = info["author"]
        b = node_brand[cid]
        key = root_to_gen.get(node_root[cid])
        if a not in author_first_global or dt < author_first_global[a]:
            author_first_global[a] = dt
        if a not in author_first_brand[b] or dt < author_first_brand[b][a]:
            author_first_brand[b][a] = dt
        if key:
            author_gen_events[key].append((
                cid, dt, a, cl, info["likes"], info["downloads_30d"],
                node_cross_sec[cid], node_via_unsloth[cid], info["datasets"],
            ))
        rels = node_rels[cid]
        prel = (
            "dist_quant" if cl == "dist_layer"
            else ("finetune" if "finetune" in rels else ("adapter" if "adapter" in rels else "merge"))
        )
        author_all_events[a].append((dt, b, key, cl, prel, cid))
    for a in author_all_events:
        author_all_events[a].sort(key=lambda x: x[0])

    clean_author_counts = Counter(
        nodes[c]["author"] for c, cl in node_class.items() if cl in ("dist_layer", "app_layer")
    )
    serious_authors = {a for a, cnt in clean_author_counts.items() if cnt >= 3 and a not in sweep_authors}

    transitions = []
    for (b, tier), glist in sorted(tier_gens.items()):
        for idx in range(len(glist) - 1):
            t_prev, k_prev = glist[idx]
            t_next, k_next = glist[idx + 1]
            if (SNAPSHOT_DT - t_next).days < 90 or (t_next - t_prev).days < 25:
                continue

            ev_prev = [e for e in author_gen_events[k_prev] if e[1] < t_next]
            ev_next_90 = [e for e in author_gen_events[k_next] if 0 <= (e[1] - t_next).total_seconds() < 90 * 86400]
            ev_next_14 = [e for e in ev_next_90 if (e[1] - t_next).total_seconds() < 14 * 86400]

            prev_app = [e for e in ev_prev if e[3] == "app_layer"]
            prev_app_a = {e[2] for e in prev_app}
            prev_last90_a = {e[2] for e in prev_app if (t_next - e[1]).total_seconds() <= 90 * 86400}
            prev_first90_a = {e[2] for e in prev_app if 0 <= (e[1] - t_prev).total_seconds() < 90 * 86400}
            prev_l1_a = {e[2] for e in prev_app if e[4] >= 1}

            next_app = [e for e in ev_next_90 if e[3] == "app_layer"]
            next_app_a = {e[2] for e in next_app}
            next_app_14_a = {e[2] for e in ev_next_14 if e[3] == "app_layer"}
            if len(prev_app_a) < 10 or len(next_app_a) < 10:
                continue

            vet_same = {a for a in next_app_a if a in author_first_brand[b] and author_first_brand[b][a] < t_next}
            vet_other = {a for a in next_app_a if a not in vet_same and a in author_first_global and author_first_global[a] < t_next}
            new_ent = next_app_a - vet_same - vet_other

            next_l1 = [e for e in next_app if e[4] >= 1]
            next_l1_a = {e[2] for e in next_l1}
            vet_l1_a = {a for a in next_l1_a if a in author_first_brand[b] and author_first_brand[b][a] < t_next}
            vet_l1_m = sum(1 for e in next_l1 if e[2] in author_first_brand[b] and author_first_brand[b][e[2]] < t_next)

            next_l5_a = {e[2] for e in next_app if e[4] >= 5}
            vet_l5_a = {a for a in next_l5_a if a in author_first_brand[b] and author_first_brand[b][a] < t_next}

            next_sec_a = {e[2] for e in next_app if e[6] >= 1}
            vet_sec_a = {a for a in next_sec_a if a in author_first_brand[b] and author_first_brand[b][a] < t_next}

            next_ser_a = {a for a in next_app_a if a in serious_authors}
            vet_ser_a = {a for a in next_ser_a if a in author_first_brand[b] and author_first_brand[b][a] < t_next}

            next_dist = [e for e in ev_next_90 if e[3] == "dist_layer"]
            dl30_tot = sum(e[5] for e in next_dist)
            dl30_vet = sum(e[5] for e in next_dist if e[2] in author_first_brand[b] and author_first_brand[b][e[2]] < t_next)

            infra_lags = []
            for ia in TOP6_INFRA:
                dts_ia = [(e[1] - t_next).total_seconds() / 86400.0 for e in ev_next_90 if e[2] == ia]
                if dts_ia:
                    infra_lags.append(min(dts_ia))

            prev_ds = {d for e in prev_app for d in e[8]}
            next_ds = {d for e in next_app for d in e[8]}
            next_ds_new = {d for e in next_app if e[2] in new_ent for d in e[8]}

            same_arch = (gen_arch[k_prev] == gen_arch[k_next]) and (gen_arch[k_prev] != "unknown")
            transitions.append({
                "brand": b,
                "tier": tier,
                "prev": k_prev[2],
                "next": k_next[2],
                "launch": t_next.strftime("%Y-%m-%d"),
                "same_arch": same_arch,
                "arch_prev": gen_arch[k_prev],
                "arch_next": gen_arch[k_next],
                "prev_app_a": len(prev_app_a),
                "prev_last90_a": len(prev_last90_a),
                "prev_first90_a": len(prev_first90_a),
                "prev_l1_a": len(prev_l1_a),
                "next_app_a": len(next_app_a),
                "next_app_14_a": len(next_app_14_a),
                "startup14_share": round(len(next_app_14_a) / len(next_app_a) * 100, 1),
                "vet_pct_a": round(len(vet_same) / len(next_app_a) * 100, 1),
                "other_vet_pct_a": round(len(vet_other) / len(next_app_a) * 100, 1),
                "new_pct_a": round(len(new_ent) / len(next_app_a) * 100, 1),
                "next_l1_a": len(next_l1_a),
                "vet_pct_l1_a": round(len(vet_l1_a) / len(next_l1_a) * 100, 1) if next_l1_a else None,
                "vet_pct_l1_m": round(vet_l1_m / len(next_l1) * 100, 1) if next_l1 else None,
                "n_l5_a": len(next_l5_a),
                "vet_pct_l5_a": round(len(vet_l5_a) / len(next_l5_a) * 100, 1) if next_l5_a else None,
                "n_sec_a": len(next_sec_a),
                "vet_pct_sec_a": round(len(vet_sec_a) / len(next_sec_a) * 100, 1) if next_sec_a else None,
                "vet_pct_ser_a": round(len(vet_ser_a) / len(next_ser_a) * 100, 1) if next_ser_a else None,
                "dist_dl30_vet_pct": round(dl30_vet / dl30_tot * 100, 1) if dl30_tot else None,
                "unsloth_share_pct": round(sum(1 for e in next_app if e[7]) / len(next_app) * 100, 1),
                "med_infra_lag_d": round(statistics.median(infra_lags), 1) if infra_lags else None,
                "min_infra_lag_d": round(min(infra_lags), 1) if infra_lags else None,
                "ds_reuse_pct": round(len(prev_ds & next_ds) / len(next_ds) * 100, 1) if next_ds else None,
                "ds_reuse_new_pct": round(len(prev_ds & next_ds_new) / len(next_ds_new) * 100, 1) if next_ds_new else None,
                "_k_prev": k_prev,
                "_k_next": k_next,
                "_t_prev": t_prev,
                "_t_next": t_next,
            })

    # Startup 14-day share & infra lag: Same-Arch vs Diff-Arch
    same_s14 = [t["startup14_share"] for t in transitions if t["same_arch"]]
    diff_s14 = [t["startup14_share"] for t in transitions if not t["same_arch"]]
    same_ilag = [t["med_infra_lag_d"] for t in transitions if t["same_arch"] and t["med_infra_lag_d"] is not None]
    diff_ilag = [t["med_infra_lag_d"] for t in transitions if not t["same_arch"] and t["med_infra_lag_d"] is not None]
    same_minlag = [t["min_infra_lag_d"] for t in transitions if t["same_arch"] and t["min_infra_lag_d"] is not None]
    diff_minlag = [t["min_infra_lag_d"] for t in transitions if not t["same_arch"] and t["min_infra_lag_d"] is not None]

    # H2 refined 180-day + Placebo
    h2_180 = defaultdict(Counter)
    h2_lags = defaultdict(list)
    placebo_silent = Counter()
    for t in transitions:
        t_prev, t_next = t["_t_prev"], t["_t_next"]
        k_prev, k_next = t["_k_prev"], t["_k_next"]
        b = t["brand"]
        if (SNAPSHOT_DT - t_next).days < 180:
            continue
        newer_keys = {
            k for ldt, k in brand_gen_launches[b]
            if (t_next - timedelta(days=7)) <= ldt <= (t_next + timedelta(days=180)) and k != k_prev
        }
        prev_roles = defaultdict(Counter)
        for e in author_gen_events[k_prev]:
            if e[1] < t_next:
                cid, a, cl = e[0], e[2], e[3]
                rels = node_rels[cid]
                prel = (
                    "dist_quant" if cl == "dist_layer"
                    else ("finetune" if "finetune" in rels else ("adapter" if "adapter" in rels else "merge"))
                )
                prev_roles[a][prel] += 1
        for a, rc in prev_roles.items():
            if a in sweep_authors:
                continue
            role = rc.most_common(1)[0][0]
            mv = "silent"
            for dt, eb, ekey, ecl, eprel, ecid in author_all_events[a]:
                diff = (dt - t_next).total_seconds()
                if diff < 0:
                    continue
                if diff >= 180 * 86400:
                    break
                if ekey == k_next:
                    mv = "follow_same_tier"
                    h2_lags[role].append(diff / 86400.0)
                elif eb == b and ekey in newer_keys:
                    mv = "follow_other_tier"
                    h2_lags[role].append(diff / 86400.0)
                elif eb == b:
                    mv = "stay_old"
                else:
                    mv = "switch"
                break
            h2_180[role][mv] += 1
            h2_180["ALL"][mv] += 1

        if (t_next - t_prev).days >= 270:
            t_plac = t_prev + timedelta(days=90)
            plac_authors = {
                e[2] for e in author_gen_events[k_prev]
                if e[1] < t_plac and e[2] not in sweep_authors
            }
            for a in plac_authors:
                has_act = any(
                    0 <= (dt - t_plac).total_seconds() < 180 * 86400
                    for dt, *_ in author_all_events[a]
                )
                placebo_silent[not has_act] += 1

    # 9. Quarterly Clean Application Layer active authors share (All & Likes>=1)
    q_all = defaultdict(set)
    q_brand = defaultdict(lambda: defaultdict(set))
    q_l1_all = defaultdict(set)
    q_l1_brand = defaultdict(lambda: defaultdict(set))
    for cid in app_cids:
        ym = nodes[cid]["ym"]
        if ym < "2024-01":
            continue
        y, m = int(ym[:4]), int(ym[5:7])
        q = f"{y}Q{(m - 1) // 3 + 1}"
        a = nodes[cid]["author"]
        b = node_brand[cid]
        q_all[q].add(a)
        q_brand[q][b].add(a)
        if nodes[cid]["likes"] >= 1:
            q_l1_all[q].add(a)
            q_l1_brand[q][b].add(a)

    top_brands = ["Qwen", "Llama", "Gemma", "Mistral", "DeepSeek", "Phi", "SmolLM", "gpt-oss", "LFM"]
    quarterly_share = []
    for q in sorted(q_all.keys()):
        tot = len(q_all[q])
        tot_l1 = len(q_l1_all[q]) or 1
        row = {"quarter": q, "total_authors": tot, "total_l1_authors": len(q_l1_all[q])}
        for b in top_brands:
            row[b] = round(len(q_brand[q][b]) / tot * 100, 1)
            row[f"{b}_l1"] = round(len(q_l1_brand[q][b]) / tot_l1 * 100, 1)
        quarterly_share.append(row)

    # Clean internal keys from transitions before serialization
    transitions_clean = [{k: v for k, v in t.items() if not k.startswith("_")} for t in transitions]

    summary = {
        "snapshot_date": "2026-12-09",
        "files": {
            "official_repos": len(official),
            "brands": len(brand_official_cnt),
            "derivative_files": len(deriv_files),
            "total_edges": total_edges,
            "official_edges": off_edges,
            "unique_nonoff_nodes": len(nodes),
            "unique_nonoff_authors": len(author_cids),
            "all_csv_have_utf8_bom": check_bom(OFFICIAL_PATH) and all(check_bom(p) for p in deriv_files),
        },
        "waterfall": dict(waterfall),
        "bot_authors_count": len(bot_authors),
        "sweep_authors_count": len(sweep_authors),
        "sweep_models_in_app": sum(1 for c in app_cids if nodes[c]["author"] in sweep_authors),
        "concentration": concentration,
        "scale_stratification": scale_rows,
        "brands": brand_rows,
        "transitions_count": len(transitions_clean),
        "transitions": transitions_clean,
        "arch_timing_test": {
            "same_arch_n": len(same_s14),
            "diff_arch_n": len(diff_s14),
            "same_startup14_med_pct": round(statistics.median(same_s14), 1),
            "diff_startup14_med_pct": round(statistics.median(diff_s14), 1),
            "startup14_mwu_p": round(mann_whitney_p(same_s14, diff_s14), 4),
            "same_med_infra_lag_d": round(statistics.median(same_ilag), 2),
            "diff_med_infra_lag_d": round(statistics.median(diff_ilag), 2),
            "infra_lag_mwu_p": round(mann_whitney_p(same_ilag, diff_ilag), 4),
            "same_min_infra_lag_d": round(statistics.median(same_minlag), 2),
            "diff_min_infra_lag_d": round(statistics.median(diff_minlag), 2),
            "min_infra_lag_mwu_p": round(mann_whitney_p(same_minlag, diff_minlag), 4),
        },
        "h2_180d": {
            role: {
                "n": sum(c.values()),
                "follow_same_tier_pct": round(c["follow_same_tier"] / sum(c.values()) * 100, 1),
                "follow_other_tier_pct": round(c["follow_other_tier"] / sum(c.values()) * 100, 1),
                "stay_old_pct": round(c["stay_old"] / sum(c.values()) * 100, 1),
                "switch_pct": round(c["switch"] / sum(c.values()) * 100, 1),
                "silent_pct": round(c["silent"] / sum(c.values()) * 100, 1),
                "med_follow_lag_d": round(statistics.median(h2_lags[role]), 1) if h2_lags[role] else None,
            }
            for role, c in h2_180.items() if sum(c.values()) > 0
        },
        "placebo_churn_180d": {
            "n": sum(placebo_silent.values()),
            "silent_pct": round(placebo_silent[True] / sum(placebo_silent.values()) * 100, 1),
        },
        "quarterly_share": quarterly_share,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit open-model-rebuild dataset.")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional path to write full JSON metrics.")
    args = parser.parse_args()

    summary = run_audit()
    print(f"Snapshot: {summary['snapshot_date']} | Brands: {summary['files']['brands']} | "
          f"Official repos: {summary['files']['official_repos']:,} | "
          f"Non-off nodes: {summary['files']['unique_nonoff_nodes']:,} | "
          f"Authors: {summary['files']['unique_nonoff_authors']:,}")
    print("Waterfall:", summary["waterfall"])
    print("Concentration:", summary["concentration"])
    print("Arch timing test (Day 0-14 startup & infra lag):", summary["arch_timing_test"])
    print("H2 180d:", summary["h2_180d"])
    print("Placebo churn 180d:", summary["placebo_churn_180d"])

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f"Saved JSON summary to {args.json_out}")


if __name__ == "__main__":
    main()
