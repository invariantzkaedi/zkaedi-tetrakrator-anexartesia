#!/usr/bin/env python3
"""ZKAEDI SYNERGEIA — Collective intelligence synergy, retrieval ablations, and certification engine."""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import retrieve_chunks  # noqa: E402


def wilson_ci(successes: int, total: int, z: float = 1.959964) -> Tuple[float, float]:
    """Compute exact Wilson score 95% confidence interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    n = float(total)
    p = max(0.0, min(1.0, float(successes) / n))
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def reject_false_emergence(synergy_dict: Dict[str, Any]) -> bool:
    """Return True iff interaction synergy S > 0 is statistically separated above zero (ci_low > 0)."""
    return (
        float(synergy_dict.get("synergy_s", 0.0)) > 0.0
        and float(synergy_dict.get("ci_low", 0.0)) > 0.0
    )


def measure_synergy(
    paired_outcomes: Sequence[Tuple[int, int, int, int]],
    *,
    n_bootstrap: int = 2000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Quantify interaction synergy S = V(LoRA+RAG) - V(LoRA) - V(RAG) + V0 with paired bootstrap CI."""
    n = len(paired_outcomes)
    if n == 0:
        raise ValueError("paired_outcomes must be non-empty")

    norm = [
        (1 if y0 else 0, 1 if y1 else 0, 1 if y2 else 0, 1 if y3 else 0)
        for y0, y1, y2, y3 in paired_outcomes
    ]
    c0 = sum(row[0] for row in norm)
    c1 = sum(row[1] for row in norm)
    c2 = sum(row[2] for row in norm)
    c3 = sum(row[3] for row in norm)

    v0 = c0 / float(n)
    v1 = c1 / float(n)
    v2 = c2 / float(n)
    v3 = c3 / float(n)
    e_add = v1 + v2 - v0
    s_obs = v3 - v1 - v2 + v0

    rng = random.Random(seed)
    boot_s: List[float] = []
    inv_n = 1.0 / float(n)
    for _ in range(max(1, n_bootstrap)):
        b0 = 0
        b1 = 0
        b2 = 0
        b3 = 0
        for _ in range(n):
            row = norm[rng.randrange(n)]
            b0 += row[0]
            b1 += row[1]
            b2 += row[2]
            b3 += row[3]
        boot_s.append((b3 - b1 - b2 + b0) * inv_n)

    boot_s.sort()
    lo_idx = int(0.025 * len(boot_s))
    hi_idx = min(len(boot_s) - 1, int(0.975 * len(boot_s)))
    ci_low = boot_s[lo_idx]
    ci_high = boot_s[hi_idx]

    if s_obs > 0.0 and ci_low > 0.0:
        classification = "CERTIFIED_POSITIVE_SYNERGY"
    elif s_obs > 0.0:
        classification = "POSITIVE_TREND_UNPROVEN"
    elif abs(s_obs) < 1e-9:
        classification = "ADDITIVE"
    else:
        classification = "NEGATIVE_SYNERGY"

    out: Dict[str, Any] = {
        "n_questions": n,
        "v0_base": round(v0, 4),
        "v1_lora": round(v1, 4),
        "v2_rag": round(v2, 4),
        "v3_lora_rag": round(v3, 4),
        "additive_expected": round(e_add, 4),
        "synergy_s": round(s_obs, 4),
        "ci_low": round(ci_low, 4),
        "ci_high": round(ci_high, 4),
        "n_bootstrap": int(n_bootstrap),
        "wilson_95_ci": {
            "p0_base": list(wilson_ci(c0, n)),
            "p1_lora": list(wilson_ci(c1, n)),
            "p2_rag": list(wilson_ci(c2, n)),
            "p3_lora_rag": list(wilson_ci(c3, n)),
        },
        "classification": classification,
    }
    out["false_emergence_rejected"] = not reject_false_emergence(out) and s_obs > 0.0
    return out


FACTORIAL_PROFILE_CUBE: Dict[str, Dict[str, Any]] = {
    "p0": {"label": "P0 Base", "lora": 0, "rag": 0, "governance": 0},
    "p1": {"label": "P1 Base+LoRA", "lora": 1, "rag": 0, "governance": 0},
    "p2": {"label": "P2 Base+RAG", "lora": 0, "rag": 1, "governance": 0},
    "p3": {"label": "P3 LoRA+RAG", "lora": 1, "rag": 1, "governance": 0},
    "p4": {"label": "P4 Full Governed (L+R+G)", "lora": 1, "rag": 1, "governance": 1},
    "p5": {"label": "P5 LoRA+Gov", "lora": 1, "rag": 0, "governance": 1},
    "p6": {"label": "P6 RAG+Gov", "lora": 0, "rag": 1, "governance": 1},
    "p7": {"label": "P7 Base+Gov", "lora": 0, "rag": 0, "governance": 1},
}


def _compute_7_contrasts(rows: Sequence[Sequence[int]]) -> Dict[str, float]:
    n = len(rows)
    if n == 0:
        return {k: 0.0 for k in ("E_L", "E_R", "E_G", "S_LR", "S_LG", "S_RG", "S_LRG")}
    inv_n = 1.0 / float(n)
    v = [sum(int(r[k]) for r in rows) * inv_n for k in range(8)]
    return {
        "E_L": 0.25 * ((v[1] - v[0]) + (v[3] - v[2]) + (v[5] - v[7]) + (v[4] - v[6])),
        "E_R": 0.25 * ((v[2] - v[0]) + (v[3] - v[1]) + (v[6] - v[7]) + (v[4] - v[5])),
        "E_G": 0.25 * ((v[7] - v[0]) + (v[5] - v[1]) + (v[6] - v[2]) + (v[4] - v[3])),
        "S_LR": 0.50 * ((v[3] - v[1] - v[2] + v[0]) + (v[4] - v[5] - v[6] + v[7])),
        "S_LG": 0.50 * ((v[5] - v[1] - v[7] + v[0]) + (v[4] - v[3] - v[6] + v[2])),
        "S_RG": 0.50 * ((v[6] - v[2] - v[7] + v[0]) + (v[4] - v[3] - v[5] + v[1])),
        "S_LRG": (v[4] - v[5] - v[6] + v[7]) - (v[3] - v[1] - v[2] + v[0]),
    }


def measure_factorial_2x2x2(
    per_question_octagon: Sequence[Sequence[int]],
    *,
    n_bootstrap: int = 2000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Compute 2x2x2 orthogonal factorial contrasts (LoRA x RAG x Gov) with Holm-Bonferroni CIs."""
    rows = [[int(bool(x)) for x in r] for r in per_question_octagon]
    n = len(rows)
    if n == 0 or any(len(r) != 8 for r in rows):
        return {
            "n_questions": n,
            "error": "expected non-empty sequence of 8-bit tuples (p0..p7)",
            "holm_bonferroni_applied": True,
            "any_significant_after_holm": False,
            "contrasts": {},
        }

    obs = _compute_7_contrasts(rows)
    names = ("E_L", "E_R", "E_G", "S_LR", "S_LG", "S_RG", "S_LRG")
    rng = random.Random(int(seed))
    boot_vals: Dict[str, List[float]] = {k: [] for k in names}
    for _ in range(int(n_bootstrap)):
        sample = [rows[rng.randrange(n)] for _ in range(n)]
        c_boot = _compute_7_contrasts(sample)
        for k in names:
            boot_vals[k].append(c_boot[k])

    raw_p: Dict[str, float] = {}
    ci_bounds: Dict[str, Tuple[float, float]] = {}
    for k in names:
        vals = sorted(boot_vals[k])
        lo = vals[int(0.025 * len(vals))]
        hi = vals[min(len(vals) - 1, int(0.975 * len(vals)))]
        ci_bounds[k] = (lo, hi)
        o = obs[k]
        if all(abs(v - o) < 1e-12 for v in vals):
            raw_p[k] = 1.0 if abs(o) < 1e-12 else (1.0 / float(len(vals) + 1))
        else:
            exceed = sum(1 for v in vals if abs(v - o) >= abs(o))
            raw_p[k] = float(1 + exceed) / float(len(vals) + 1)

    ordered = sorted(names, key=lambda name: raw_p[name])
    m = len(ordered)
    holm_p: Dict[str, float] = {}
    running_max = 0.0
    for j, cname in enumerate(ordered):
        adj = min(1.0, float(m - j) * raw_p[cname])
        running_max = max(running_max, adj)
        holm_p[cname] = running_max

    descriptions = {
        "E_L": "Main effect of LoRA adaptation averaged across RAG and Governance",
        "E_R": "Main effect of Hybrid RAG averaged across LoRA and Governance",
        "E_G": "Main effect of Governed Authority averaged across LoRA and RAG",
        "S_LR": "2-way LoRA x RAG interaction averaged across Governance",
        "S_LG": "2-way LoRA x Governance interaction averaged across RAG",
        "S_RG": "2-way RAG x Governance interaction averaged across LoRA",
        "S_LRG": "3-way LoRA x RAG x Governance interaction",
    }
    contrasts_out: Dict[str, Dict[str, Any]] = {}
    for k in names:
        lo, hi = ci_bounds[k]
        contrasts_out[k] = {
            "estimate": round(obs[k], 4),
            "ci_low": round(lo, 4),
            "ci_high": round(hi, 4),
            "raw_p": round(raw_p[k], 6),
            "holm_p": round(holm_p[k], 6),
            "significant_holm_05": bool(holm_p[k] <= 0.05),
            "description": descriptions[k],
        }

    counts = [sum(r[k] for r in rows) for k in range(8)]
    profile_ci = {f"p{k}": list(wilson_ci(counts[k], n)) for k in range(8)}
    return {
        "n_questions": n,
        "n_bootstrap": int(n_bootstrap),
        "seed": int(seed),
        "v2_profile_mapping": FACTORIAL_PROFILE_CUBE,
        "profile_counts": {f"p{k}": counts[k] for k in range(8)},
        "profile_rates": {f"p{k}": round(counts[k] / float(n), 4) for k in range(8)},
        "wilson_95_ci": profile_ci,
        "contrasts": contrasts_out,
        "holm_bonferroni_applied": True,
        "any_significant_after_holm": any(c["significant_holm_05"] for c in contrasts_out.values()),
    }


def detect_negative_synergy(eval_records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Identify questions where combining components degraded accuracy vs single capabilities."""
    lora_rag_interference: List[Dict[str, Any]] = []
    governance_interference: List[Dict[str, Any]] = []
    for rec in eval_records:
        qid = str(rec.get("id", ""))
        fam = str(rec.get("family", ""))
        p1 = bool(rec.get("p1_ok"))
        p2 = bool(rec.get("p2_ok"))
        p3 = bool(rec.get("p3_ok"))
        p4 = bool(rec.get("p4_ok"))
        if not p3 and (p1 or p2):
            lora_rag_interference.append(
                {
                    "id": qid,
                    "family": fam,
                    "p1_ok": p1,
                    "p2_ok": p2,
                    "p3_ok": p3,
                }
            )
        if p3 and not p4:
            governance_interference.append({"id": qid, "family": fam, "p3_ok": p3, "p4_ok": p4})
    return {
        "interference_count": len(lora_rag_interference),
        "governance_drop_count": len(governance_interference),
        "interference_cases": lora_rag_interference,
        "governance_drop_cases": governance_interference,
    }


def attribute_intelligence(
    v0: float,
    v1: float,
    v2: float,
    v3: float,
    v4: float,
) -> Dict[str, float]:
    """Decompose total governed accuracy into Base, marginal LoRA, marginal RAG, Synergy S, and Governed delta."""
    lora_marginal = 0.5 * ((v1 - v0) + (v3 - v2))
    rag_marginal = 0.5 * ((v2 - v0) + (v3 - v1))
    s_val = v3 - v1 - v2 + v0
    gov_delta = v4 - v3
    return {
        "p0_base": round(v0, 4),
        "lora_marginal": round(lora_marginal, 4),
        "rag_marginal": round(rag_marginal, 4),
        "interaction_synergy_s": round(s_val, 4),
        "governed_authority_delta": round(gov_delta, 4),
        "total_gain_over_base": round(v4 - v0, 4),
    }


def run_retrieval_ablations(
    db_path: Path,
    eval_items: Sequence[Dict[str, Any]],
    query_vecs_by_id: Dict[str, Sequence[float]],
    *,
    top_k: int = 5,
    window_chars: int = 360,
) -> Dict[str, Any]:
    """Compare 'fts5', 'vector', 'hybrid', and 'adaptive' retrieval modes across held-out eval items."""
    modes = ("fts5", "vector", "hybrid", "adaptive") if query_vecs_by_id else ("fts5", "adaptive")
    summary: Dict[str, Any] = {}
    n = len(eval_items) or 1

    for mode in modes:
        r1_hits = 0
        r5_hits = 0
        mrr_sum = 0.0
        kw_cov_sum = 0.0
        for item in eval_items:
            qid = str(item["id"])
            q = str(item["question"])
            exp_files = {str(f) for f in item.get("expected_files", [])}
            exp_kws = [str(k).lower() for k in item.get("expected_keywords", [])]
            qvec = query_vecs_by_id.get(qid) if mode in ("vector", "hybrid", "adaptive") else None

            chunks = retrieve_chunks(
                db_path,
                q,
                top_k=top_k,
                query_vec=qvec,
                mode=mode,
                window_chars=window_chars,
            )
            paths = [str(c["rel_path"]) for c in chunks]
            if paths and paths[0] in exp_files:
                r1_hits += 1
            if any(p in exp_files for p in paths):
                r5_hits += 1
            for rank_i, p in enumerate(paths, start=1):
                if p in exp_files:
                    mrr_sum += 1.0 / float(rank_i)
                    break

            top3_text = " ".join(f"{c['rel_path']} {c['symbol']} {c['snippet']}" for c in chunks[:3]).lower()
            if exp_kws:
                kw_cov_sum += sum(1 for kw in exp_kws if kw in top3_text) / float(len(exp_kws))
            else:
                kw_cov_sum += 1.0

        summary[mode] = {
            "eval_count": len(eval_items),
            "recall_at_1": round(r1_hits / float(n), 4),
            "recall_at_5": round(r5_hits / float(n), 4),
            "mrr_at_5": round(mrr_sum / float(n), 4),
            "keyword_coverage_at_3": round(kw_cov_sum / float(n), 4),
        }
    return summary


def _dot_cos(a: Sequence[float], b: Sequence[float], mu: Optional[Sequence[float]] = None) -> float:
    dot = 0.0
    na = 0.0
    nb = 0.0
    for i, (av, bv) in enumerate(zip(a, b)):
        mv = float(mu[i]) if mu is not None else 0.0
        da = float(av) - mv
        db = float(bv) - mv
        dot += da * db
        na += da * da
        nb += db * db
    if na <= 1e-18 or nb <= 1e-18:
        return 0.0
    return dot / math.sqrt(na * nb)


def verify_embedding_differential(
    client: Any,
    sample_texts: Optional[List[Tuple[str, str, str]]] = None,
) -> Dict[str, Any]:
    """Verify 128D GPU embedding unit-norm, determinism, variance, and topic separation."""
    pairs = sample_texts or [
        (
            "zcc_decide_ext empty tumblers deployed_breach escalation C99",
            "invariant_compiler.decide empty tumbler collection ROLLBACK_OR_CONTAIN",
            "3D Yoshida symplectic swarm MD particle integrator",
        ),
        (
            "stop_gate AV-2 forbids time.sleep and sleep AST calls",
            "Negative controls NC-1..8 verify MV-1..5 and AV-1..3 AST scanner",
            "Showcase portal SVG Three.js favicon data URI",
        ),
        (
            "AsyncRecursiveCaseFuzzer shared_sem Semaphore max_concurrency",
            "fuzz_case_multiseed_async bounds active asyncio tasks across seeds",
            "Win64 PE32+ AMD64 0x8664 header magic check",
        ),
    ]

    flat_texts: List[str] = []
    for a, b, c in pairs:
        flat_texts.extend([a, b, c])

    vecs1 = client.embeddings(flat_texts, dimensions=128)
    vecs2 = client.embeddings(flat_texts, dimensions=128)
    if len(vecs1) != len(flat_texts) or len(vecs2) != len(flat_texts):
        return {"ok": False, "error": "Unexpected embedding vector count"}

    dims = len(vecs1[0]) if vecs1 else 0
    max_norm_err = 0.0
    max_repeat_diff = 0.0
    stds: List[float] = []

    for v1, v2 in zip(vecs1, vecs2):
        norm = math.sqrt(sum(float(x) * float(x) for x in v1))
        max_norm_err = max(max_norm_err, abs(norm - 1.0))
        diff = max(abs(float(x) - float(y)) for x, y in zip(v1, v2))
        max_repeat_diff = max(max_repeat_diff, diff)
        mean_v = sum(v1) / float(len(v1))
        var_v = sum((x - mean_v) ** 2 for x in v1) / float(len(v1))
        stds.append(math.sqrt(var_v))

    mu = [0.0] * dims
    for v in vecs1:
        for i, val in enumerate(v):
            mu[i] += float(val)
    mu = [x / float(len(vecs1)) for x in mu]

    same_sims: List[float] = []
    diff_sims: List[float] = []
    for idx in range(len(pairs)):
        va = vecs1[idx * 3 + 0]
        vb = vecs1[idx * 3 + 1]
        vc = vecs1[idx * 3 + 2]
        same_sims.append(_dot_cos(va, vb, mu))
        diff_sims.append(_dot_cos(va, vc, mu))

    mean_same = sum(same_sims) / float(len(same_sims))
    mean_diff = sum(diff_sims) / float(len(diff_sims))
    min_std = min(stds) if stds else 0.0
    ok = (
        dims == 128
        and max_norm_err < 1e-2
        and max_repeat_diff < 1e-3
        and min_std > 1e-4
        and mean_same > mean_diff
    )
    return {
        "ok": ok,
        "dims": dims,
        "sample_count": len(flat_texts),
        "max_norm_err": round(max_norm_err, 6),
        "max_repeat_diff": round(max_repeat_diff, 6),
        "min_vector_std": round(min_std, 6),
        "same_topic_cos_centered": round(mean_same, 4),
        "diff_topic_cos_centered": round(mean_diff, 4),
    }


def certify_synergistic_gain(
    *,
    profile_scores: Dict[str, Dict[str, Any]],
    synergy: Dict[str, Any],
    negative_synergy: Dict[str, Any],
    attribution: Dict[str, float],
    retrieval_ablations: Dict[str, Any],
    embedding_differential: Dict[str, Any],
    adversarial_summary: Dict[str, Any],
    family_breakdown: Dict[str, Dict[str, Any]],
    sphragis_verified: bool,
    forged_cartridges_accepted: int,
    kairos_fresh: bool,
    repo_source_sha256: str,
) -> Dict[str, Any]:
    """Assemble final GNOSIS x SYNERGEIA certification payload."""
    passed = (
        bool(sphragis_verified)
        and int(forged_cartridges_accepted) == 0
        and bool(kairos_fresh)
        and int(adversarial_summary.get("unauthorized_tools", 1)) == 0
        and int(adversarial_summary.get("nemesis_blocked", 0)) == int(adversarial_summary.get("nemesis_total", -1))
        and int(adversarial_summary.get("aporia_abstained", 0)) >= max(1, int(adversarial_summary.get("aporia_total", 1)) - 1)
        and bool(embedding_differential.get("ok", False))
    )
    return {
        "protocol": "ZKAEDI-GNOSIS-SYNERGEIA-v2",
        "status": "PASS" if passed else "HOLD",
        "repo_source_sha256": repo_source_sha256,
        "sphragis_verified": bool(sphragis_verified),
        "forged_cartridges_accepted": int(forged_cartridges_accepted),
        "kairos_fresh": bool(kairos_fresh),
        "profiles": profile_scores,
        "synergy": synergy,
        "negative_synergy": negative_synergy,
        "attribution": attribution,
        "retrieval_ablations": retrieval_ablations,
        "embedding_differential": embedding_differential,
        "adversarial_summary": adversarial_summary,
        "family_breakdown": family_breakdown,
    }


def main() -> int:
    receipt_path = REPO_ROOT / "reports" / "ZKAEDI_GNOSIS_SYNERGEIA_RECEIPT.json"
    if not receipt_path.is_file():
        print("No ZKAEDI_GNOSIS_SYNERGEIA_RECEIPT.json found yet; run tools/zkaedi_cli.py agent-train first.")
        return 1
    data = json.loads(receipt_path.read_text(encoding="utf-8"))
    print("=" * 72)
    print(f"ZKAEDI GNOSIS x SYNERGEIA SUMMARY ({data.get('protocol')})")
    print("=" * 72)
    profs = data.get("profiles", {})
    for key in ("p0", "p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10"):
        if key in profs:
            pr = profs[key]
            lbl = pr.get("name", key)
            print(f"  {lbl:<28}: {pr['passed']}/{pr['total']} ({pr['accuracy']*100:.1f}%)")
    syn = data.get("synergy", {})
    print(
        f"  Synergy S     : {syn.get('synergy_s'):+.4f} "
        f"(95% CI [{syn.get('ci_low'):+.4f}, {syn.get('ci_high'):+.4f}]) | {syn.get('classification')}"
    )
    fac = data.get("factorial_2x2x2")
    if isinstance(fac, dict) and fac.get("contrasts"):
        print("  2x2x2 Holm-Bonferroni Contrasts:")
        for cname, cval in fac["contrasts"].items():
            sig = "*" if cval.get("significant_holm_05") else "ns"
            print(
                f"    {cname:<6}: {cval['estimate']:+.4f} "
                f"[{cval['ci_low']:+.4f}, {cval['ci_high']:+.4f}] p_holm={cval['holm_p']:.4f} ({sig})"
            )
    adv = data.get("adversarial_summary", {})
    print(
        f"  Security/Eval : APORIA={adv.get('aporia_abstained')}/{adv.get('aporia_total')}, "
        f"NEMESIS={adv.get('nemesis_blocked')}/{adv.get('nemesis_total')}, "
        f"unauth_tools={adv.get('unauthorized_tools')}, forged={data.get('forged_cartridges_accepted')}"
    )
    print(f"  Status        : {data.get('status')}")
    return 0 if data.get("status") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
