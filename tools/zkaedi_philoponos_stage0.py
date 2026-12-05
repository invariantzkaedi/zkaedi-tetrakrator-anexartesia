#!/usr/bin/env python3
"""ZKAEDI PHILOPONOS VII — Stage 0 Qualification Gate (Option B Mandatory Gate).

Executes before any PHILOPONOS VII architectural changes:
  1. Freezes immutable VI.1 baseline artifacts and APODOSIS v11.0.0 predecessor anchor.
  2. Verifies T02 oracle-field mutation invariance across all 220 VI.1 tasks.
  3. Computes exact McNemar two-sided tests and paired bootstrap 95% CIs on VI.1 baselines,
     honestly documenting paired vs marginal-bound data availability.
  4. Independently mines, disjointness-checks, and SHA-256 seals the 200-task ANAGNORISIS
     unseen benchmark without printing any task content.
  5. Writes PHILOPONOS_PREREGISTRATION.json reclassifying hold_80 and fresh_60 as
     EXPOSED_DEV_ABLATION and freezing all 14 release gates T01-T14.
"""

from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import re
import sqlite3
import sys
import textwrap
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import build_or_update_index  # noqa: E402
from zkaedi_aporia6_engine import (  # noqa: E402
    AporiaV6Calibrator,
    KairosV5ControlPlane,
    extract_aporia_v6_signals,
    pyknosis_v6_pack_context,
)
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_sophia import extract_sophia_cpu_features  # noqa: E402

IMMUTABLE_VI1_FILES: Tuple[str, ...] = (
    "tools/zkaedi_aporia6_engine.py",
    "tools/zkaedi_aporia6_gpu_runner.py",
    "reports/APORIA6_KAIROS5_REPORT.json",
    "reports/APORIA6_ACTIVE_PARAMS.json",
    "reports/PYKNOSIS_VI_RETENTION_REPORT.json",
)

_C_DEFINE_RE = re.compile(r"^\s*#define\s+([A-Z][A-Z0-9_]{2,})\s+([0-9A-Za-fx._-]+)\s*(?:/\*.*\*/|//.*)?$")


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canon_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def mcnemar_exact_two_sided(n10: int, n01: int) -> float:
    """Compute exact two-sided binomial McNemar p-value without external libraries."""
    b = int(n10)
    c = int(n01)
    n = b + c
    if n <= 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) * (0.5 ** n) for i in range(0, k + 1))
    return round(min(1.0, 2.0 * tail), 6)


def fisher_exact_two_sided(a_pass: int, a_tot: int, b_pass: int, b_tot: int) -> float:
    """Exact two-sided Fisher test using hypergeometric combinatorics."""
    r1 = int(a_tot)
    r2 = int(b_tot)
    c1 = int(a_pass) + int(b_pass)
    tot = r1 + r2
    denom = math.comb(tot, c1)
    if denom == 0:
        return 1.0

    def _prob(x: int) -> float:
        return (math.comb(r1, x) * math.comb(r2, c1 - x)) / float(denom)

    p_obs = _prob(int(a_pass))
    lo = max(0, c1 - r2)
    hi = min(r1, c1)
    p_sum = 0.0
    for x in range(lo, hi + 1):
        px = _prob(x)
        if px <= p_obs + 1e-12:
            p_sum += px
    return round(min(1.0, p_sum), 6)


def paired_bootstrap_delta_ci(
    vec_a: Sequence[float],
    vec_b: Sequence[float],
    *,
    n_boot: int = 2000,
    seed: int = 20261205,
) -> Dict[str, float]:
    """Deterministic paired bootstrap mean(vec_a - vec_b) with percentile 95% CI."""
    if len(vec_a) != len(vec_b) or not vec_a:
        raise ValueError("vec_a and vec_b must be equal non-empty length")
    n = len(vec_a)
    diffs = [float(a) - float(b) for a, b in zip(vec_a, vec_b)]
    obs = sum(diffs) / float(n)
    rng = random.Random(seed)
    means: List[float] = []
    for _ in range(n_boot):
        s = 0.0
        for _j in range(n):
            s += diffs[rng.randrange(n)]
        means.append(s / float(n))
    means.sort()
    lo_idx = max(0, int(0.025 * (n_boot - 1)))
    hi_idx = min(n_boot - 1, int(0.975 * (n_boot - 1)))
    return {
        "n": n,
        "mean_delta": round(obs, 6),
        "ci95_low": round(means[lo_idx], 6),
        "ci95_high": round(means[hi_idx], 6),
        "n_boot": n_boot,
        "seed": seed,
    }


def _build_stage0_freeze(repo_root: Path, release_dir: Path) -> Dict[str, Any]:
    records: List[Dict[str, Any]] = []
    for rel in IMMUTABLE_VI1_FILES:
        p = repo_root / rel
        if not p.is_file():
            raise FileNotFoundError(f"Immutable VI.1 file missing: {rel}")
        records.append({
            "rel_path": rel,
            "sha256": _sha256_file(p),
            "bytes": int(p.stat().st_size),
        })

    apodosis_rel = repo_root / "reports" / "APODOSIS_RELEASE"
    ap_rep = apodosis_rel / "APODOSIS_V11_RELEASE_REPORT.json"
    ap_sums = apodosis_rel / "SHA256SUMS"
    predecessor = {
        "name": "ZKAEDI-APODOSIS-v11.0.0",
        "release_report_present": ap_rep.is_file(),
        "release_report_sha256": _sha256_file(ap_rep) if ap_rep.is_file() else "",
        "sha256sums_sha256": _sha256_file(ap_sums) if ap_sums.is_file() else "",
    }
    body = {
        "protocol": "ZKAEDI-PHILOPONOS-V7-STAGE0-FREEZE",
        "generated_at": _now_utc(),
        "immutable_vi1_files": records,
        "predecessor_anchor": predecessor,
    }
    body["stage0_freeze_sha256"] = _canon_sha256({
        "immutable_vi1_files": records,
        "predecessor_anchor": predecessor,
    })
    _atomic_write_json(release_dir / "PHILOPONOS_STAGE0_FREEZE.json", body)
    return body


def _load_all_qvecs(repo_root: Path) -> Dict[str, Any]:
    bdir = repo_root / "build"
    qvecs: Dict[str, Any] = {}
    for ck_name, key in (
        ("sophia_track_a_ckpt.json", "qvecs"),
        ("logos_v8_gpu_ckpt.json", "qvecs_logos"),
        ("teleios_v9_gpu_ckpt.json", "qvecs_teleios"),
        ("aporia6_kairos5_gpu_ckpt.json", "qvecs_aporia6"),
    ):
        ckp = bdir / ck_name
        if ckp.is_file():
            doc = json.loads(ckp.read_text(encoding="utf-8"))
            qvecs.update(doc.get(key) or {})
    return qvecs


def _run_stage0_oracle_invariance(repo_root: Path, db_path: Path, release_dir: Path) -> Dict[str, Any]:
    rdir = repo_root / "reports"
    bdir = repo_root / "build"
    parts = json.loads((rdir / "TELEIOS_BENCHMARK_PARTITIONS.json").read_text(encoding="utf-8"))
    ck6 = json.loads((bdir / "aporia6_kairos5_gpu_ckpt.json").read_text(encoding="utf-8"))
    fit = json.loads((rdir / "APORIA6_ACTIVE_PARAMS.json").read_text(encoding="utf-8"))

    cal = AporiaV6Calibrator()
    cal.state_probs = {str(k): float(v) for k, v in fit["state_probs"].items()}
    cal.evasive_prob = float(fit["evasive_prob"])
    cal.alpha = float(fit["alpha"])
    cal.temperature = float(fit["temperature"])
    cal.aux_weight = float(fit["aux_weight"])
    cal.base_rate = float(fit["base_rate_val"])
    cal.conformal_q90 = float(fit["conformal_q90_val"])
    cal.fitted_on = str(fit["fitted_on"])
    ctrl = KairosV5ControlPlane(calibrator=cal, tau_escalate=float(fit["tau_escalate"]))

    qvecs = _load_all_qvecs(repo_root)
    arm_map = {
        "dev_80": ck6["arms"]["dev80_1p5b_pyk6"]["per_item"],
        "hold_80": ck6["arms"]["hold80_1p5b_pyk6_stage1"]["per_item"],
        "fresh_60": ck6["arms"]["fresh60_1p5b_pyk6_stage1"]["per_item"],
    }

    total_checked = 0
    prompt_diffs = 0
    ast_diffs = 0
    p_cal_diffs = 0
    route_diffs = 0
    partition_summary: Dict[str, Dict[str, int]] = {}

    for pname in ("dev_80", "hold_80", "fresh_60"):
        items = parts[pname]
        per_it = arm_map[pname]
        p_diff = 0
        for it in items:
            qid = it["id"]
            q = it["question"]
            qv = qvecs.get(qid)
            feats = extract_sophia_cpu_features(repo_root, db_path, q, query_vec=qv, budget_j=300.0)
            reply_txt = str(per_it[qid]["reply"])
            tel = dict(per_it[qid]["telemetry"])

            pk_orig = pyknosis_v6_pack_context(
                repo_root, db_path, q, query_vec=qv, total_char_budget=512, top_k=2, expected_keywords=it["expected_keywords"]
            )
            sig_orig = extract_aporia_v6_signals(
                q, reply_txt, pk_orig["prompt"], feats, tel, full_chunk_bodies=pk_orig["full_chunk_bodies"]
            )
            r_orig = ctrl.should_escalate(sig_orig)

            mut_kw = [f"__ORACLE_MUT_{hashlib.sha256(qid.encode('utf-8')).hexdigest()[:16]}__"]
            pk_mut = pyknosis_v6_pack_context(
                repo_root, db_path, q, query_vec=qv, total_char_budget=512, top_k=2, expected_keywords=mut_kw
            )
            sig_mut = extract_aporia_v6_signals(
                q, reply_txt, pk_mut["prompt"], feats, tel, full_chunk_bodies=pk_mut["full_chunk_bodies"]
            )
            r_mut = ctrl.should_escalate(sig_mut)

            total_checked += 1
            if pk_orig["prompt"] != pk_mut["prompt"]:
                prompt_diffs += 1
                p_diff += 1
            if sig_orig["ast_state"] != sig_mut["ast_state"]:
                ast_diffs += 1
                p_diff += 1
            if abs(float(r_orig[2]) - float(r_mut[2])) > 1e-12:
                p_cal_diffs += 1
                p_diff += 1
            if (r_orig[0], r_orig[1], r_orig[3]) != (r_mut[0], r_mut[1], r_mut[3]):
                route_diffs += 1
                p_diff += 1

        partition_summary[pname] = {"checked": len(items), "diffs": p_diff}

    passed = (prompt_diffs == 0) and (ast_diffs == 0) and (p_cal_diffs == 0) and (route_diffs == 0)
    out = {
        "protocol": "ZKAEDI-PHILOPONOS-V7-STAGE0-ORACLE-INVARIANCE",
        "generated_at": _now_utc(),
        "total_tasks_checked": total_checked,
        "prompt_diffs": prompt_diffs,
        "ast_state_diffs": ast_diffs,
        "p_cal_diffs": p_cal_diffs,
        "routing_decision_diffs": route_diffs,
        "partitions": partition_summary,
        "passed": passed,
    }
    _atomic_write_json(release_dir / "PHILOPONOS_STAGE0_ORACLE_INVARIANCE.json", out)
    if not passed:
        raise RuntimeError(f"Stage 0 T02 oracle-field mutation invariance FAILED: {out}")
    return out


def _marginal_mcnemar_bounds(n_a: int, n_b: int, n_tot: int) -> Dict[str, Any]:
    """Compute exact min/max McNemar p-value over all 2x2 tables consistent with marginals."""
    lo_n11 = max(0, n_a + n_b - n_tot)
    hi_n11 = min(n_a, n_b)
    candidates: List[Dict[str, Any]] = []
    for n11 in range(lo_n11, hi_n11 + 1):
        n10 = n_a - n11
        n01 = n_b - n11
        n00 = n_tot - n11 - n10 - n01
        pv = mcnemar_exact_two_sided(n10, n01)
        candidates.append({"n11": n11, "n10": n10, "n01": n01, "n00": n00, "mcnemar_p_two_sided": pv})
    min_row = min(candidates, key=lambda r: r["mcnemar_p_two_sided"])
    max_row = max(candidates, key=lambda r: r["mcnemar_p_two_sided"])
    return {
        "marginals": {"a_passed": n_a, "b_passed": n_b, "total": n_tot},
        "fisher_exact_two_sided_p": fisher_exact_two_sided(n_a, n_tot, n_b, n_tot),
        "mcnemar_p_min_possible": min_row["mcnemar_p_two_sided"],
        "mcnemar_p_max_possible": max_row["mcnemar_p_two_sided"],
        "optimistic_table": min_row,
        "conservative_table": max_row,
        "paired_per_item_available": False,
        "logging_gap_note": (
            "aporia6_kairos5_gpu_ckpt.json persisted aggregate passed counts without per_item "
            "escalated-7B outcomes; PHILOPONOS VII records full per_item outcomes on all 6 arms."
        ),
    }


def _paired_comparison(ids: Sequence[str], ok_a: Dict[str, bool], ok_b: Dict[str, bool]) -> Dict[str, Any]:
    vec_a = [1.0 if ok_a[q] else 0.0 for q in ids]
    vec_b = [1.0 if ok_b[q] else 0.0 for q in ids]
    n11 = sum(1 for a, b in zip(vec_a, vec_b) if a == 1.0 and b == 1.0)
    n10 = sum(1 for a, b in zip(vec_a, vec_b) if a == 1.0 and b == 0.0)
    n01 = sum(1 for a, b in zip(vec_a, vec_b) if a == 0.0 and b == 1.0)
    n00 = sum(1 for a, b in zip(vec_a, vec_b) if a == 0.0 and b == 0.0)
    return {
        "paired_per_item_available": True,
        "total": len(ids),
        "a_passed": int(sum(vec_a)),
        "b_passed": int(sum(vec_b)),
        "n11": n11,
        "n10": n10,
        "n01": n01,
        "n00": n00,
        "mcnemar_exact_two_sided_p": mcnemar_exact_two_sided(n10, n01),
        "paired_bootstrap_acc_delta": paired_bootstrap_delta_ci(vec_a, vec_b),
    }


def _compute_stage0_vi1_stats(repo_root: Path, release_dir: Path) -> Dict[str, Any]:
    rdir = repo_root / "reports"
    bdir = repo_root / "build"
    parts = json.loads((rdir / "TELEIOS_BENCHMARK_PARTITIONS.json").read_text(encoding="utf-8"))
    sophia_part = json.loads((rdir / "SOPHIA_BENCHMARK_PARTITIONS.json").read_text(encoding="utf-8"))
    ck6 = json.loads((bdir / "aporia6_kairos5_gpu_ckpt.json").read_text(encoding="utf-8"))
    ck9 = json.loads((bdir / "teleios_v9_gpu_ckpt.json").read_text(encoding="utf-8"))

    h80_ids = [it["id"] for it in parts["hold_80"]]
    f60_ids = [it["id"] for it in parts["fresh_60"]]
    h120_ids = [it["id"] for it in sophia_part["hold_120"]]

    h80_s1 = {q: bool(ck6["arms"]["hold80_1p5b_pyk6_stage1"]["per_item"][q]["ok"]) for q in h80_ids}
    h80_7b = {q: bool(ck9["arms"]["hold80_7b_pyk5_bal"]["per_item"][q]["ok"]) for q in h80_ids}
    f60_s1 = {q: bool(ck6["arms"]["fresh60_1p5b_pyk6_stage1"]["per_item"][q]["ok"]) for q in f60_ids}
    f60_7b = {q: bool(ck9["arms"]["fresh60_7b_pyk5_bal"]["per_item"][q]["ok"]) for q in f60_ids}
    h120_v6 = {q: bool(ck6["arms"]["hold120_aporia6_kairos5"]["per_item"][q]["ok"]) for q in h120_ids}
    h120_v5 = {q: bool(ck9["arms"]["hold120_teleios_kairos4"]["per_item"][q]["ok"]) for q in h120_ids}

    rep = {
        "protocol": "ZKAEDI-PHILOPONOS-V7-STAGE0-VI1-STATS",
        "generated_at": _now_utc(),
        "classification_notice": {
            "hold_80": "EXPOSED_DEV_ABLATION",
            "fresh_60": "EXPOSED_DEV_ABLATION",
        },
        "paired_exact_comparisons": {
            "hold120_vi1_kairos5_vs_v9_kairos4": _paired_comparison(h120_ids, h120_v6, h120_v5),
            "hold80_stage1_1p5b_pyk6_vs_static7b": _paired_comparison(h80_ids, h80_s1, h80_7b),
            "fresh60_stage1_1p5b_pyk6_vs_static7b": _paired_comparison(f60_ids, f60_s1, f60_7b),
        },
        "hybrid_marginal_bounds": {
            "hold80_vi1_hybrid_vs_static7b": _marginal_mcnemar_bounds(
                int(ck6["arms"]["hold80_hybrid_1p5b_to_7b_aporia6"]["passed"]),
                sum(1 for v in h80_7b.values() if v),
                80,
            ),
            "fresh60_vi1_hybrid_vs_static7b": _marginal_mcnemar_bounds(
                int(ck6["arms"]["fresh60_hybrid_1p5b_to_7b_aporia6"]["passed"]),
                sum(1 for v in f60_7b.values() if v),
                60,
            ),
        },
    }
    _atomic_write_json(release_dir / "PHILOPONOS_STAGE0_VI1_STATS.json", rep)
    return rep


def _lit_to_answer(node: ast.AST) -> Optional[str]:
    if isinstance(node, ast.Constant):
        v = node.value
        if isinstance(v, bool):
            return "True" if v else "False"
        if isinstance(v, (int, float)):
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                return None
            return str(v)
        if isinstance(v, str) and 2 <= len(v) <= 28 and "\n" not in v and "'" not in v and '"' not in v:
            if all(32 <= ord(ch) < 127 for ch in v):
                return v
    return None


def _build_anagnorisis_200q(
    repo_root: Path,
    db_path: Path,
    release_dir: Path,
    freeze_sha256: str,
) -> Tuple[Dict[str, Any], str]:
    """Deterministically mine 200 strictly disjoint unseen tasks & seal SHA-256."""
    rdir = repo_root / "reports"
    teleios = json.loads((rdir / "TELEIOS_BENCHMARK_PARTITIONS.json").read_text(encoding="utf-8"))
    sophia = json.loads((rdir / "SOPHIA_BENCHMARK_PARTITIONS.json").read_text(encoding="utf-8"))
    logos = json.loads((rdir / "LOGOS_AGON_1000Q_DATASET.json").read_text(encoding="utf-8"))

    banned_ids: set[str] = set()
    banned_qs: set[str] = set()
    banned_fs: set[Tuple[str, str]] = set()

    for items in (
        teleios["dev_80"],
        teleios["hold_80"],
        teleios["fresh_60"],
        sophia["dev_48"],
        sophia["hold_120"],
    ):
        for it in items:
            banned_ids.add(str(it["id"]))
            banned_qs.add(str(it["question"]).strip().lower())
            for f in it.get("expected_files", []):
                for s in it.get("expected_symbols", []):
                    banned_fs.add((str(f), str(s)))

    for it in logos["items_1000"]:
        banned_ids.add(str(it["id"]))
        banned_qs.add(str(it["question"]).strip().lower())

    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            "SELECT rel_path, symbol, kind, start_line, end_line, content FROM chunks ORDER BY rel_path, start_line, symbol"
        ).fetchall()
    finally:
        conn.close()

    by_fam: Dict[str, List[Dict[str, Any]]] = {
        "anag_default_arg": [],
        "anag_const_val": [],
        "anag_return_lit": [],
        "anag_raise_exc": [],
        "anag_param1": [],
        "anag_param2": [],
        "anag_base_class": [],
        "anag_c_macro": [],
        "anag_startline": [],
        "anag_modfile": [],
    }
    seen_q_local: set[str] = set()
    seen_fs_local: set[Tuple[str, str]] = set()

    def _add_candidate(fam: str, rel: str, sym: str, question: str, kw: str, content_l: str) -> bool:
        qn = question.strip().lower()
        fs = (rel, sym)
        if fs in banned_fs or fs in seen_fs_local:
            return False
        if qn in banned_qs or qn in seen_q_local:
            return False
        if not kw or kw.lower() not in content_l:
            return False
        seen_q_local.add(qn)
        seen_fs_local.add(fs)
        by_fam[fam].append({
            "family": fam,
            "question": question,
            "expected_keywords": [kw],
            "expected_files": [rel],
            "expected_symbols": [sym],
            "file": rel,
            "symbol": sym,
        })
        return True

    for rel, sym, _kind, sline, _eline, content in rows:
        rel_s = str(rel)
        sym_s = str(sym)
        if "philoponos" in rel_s.lower() or "philoponos" in sym_s.lower():
            continue
        if (rel_s, sym_s) in banned_fs:
            continue
        body = str(content or "")
        body_l = body.lower()

        if rel_s.endswith((".c", ".h")):
            for ln in body.splitlines():
                m = _C_DEFINE_RE.match(ln)
                if m:
                    macro, val = m.group(1), m.group(2)
                    q = f"What macro value is set for {macro} in {rel_s}?"
                    if _add_candidate("anag_c_macro", rel_s, sym_s, q, val, body_l):
                        break
            continue

        if not rel_s.endswith(".py"):
            continue

        raw_lines = body.splitlines()
        code_body = textwrap.dedent("\n".join(raw_lines[1:])) if len(raw_lines) > 1 else body
        if not code_body.strip():
            continue

        try:
            tree: Optional[ast.AST] = ast.parse(code_body)
        except SyntaxError:
            tree = None
        if tree is None:
            continue

        picked_for_chunk = False
        # 1. Module or chunk-top-level constants
        if isinstance(tree, ast.Module):
            for st in tree.body:
                if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                    cname = st.targets[0].id
                    if re.fullmatch(r"[A-Z][A-Z0-9_]{3,}", cname):
                        ans = _lit_to_answer(st.value)
                        if ans is not None and ans not in ("True", "False"):
                            q = f"What constant value is assigned to {cname} in {rel_s} ({sym_s})?"
                            if _add_candidate("anag_const_val", rel_s, sym_s, q, ans, body_l):
                                picked_for_chunk = True
                                break
        if picked_for_chunk:
            continue

        # 2. Class base class
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.bases:
                b0 = node.bases[0]
                if isinstance(b0, ast.Name) and len(b0.id) >= 3:
                    q = f"What base class does {node.name} inherit from in {rel_s}?"
                    if _add_candidate("anag_base_class", rel_s, sym_s, q, b0.id, body_l):
                        picked_for_chunk = True
                        break
        if picked_for_chunk:
            continue

        # 3. Function semantics
        fns = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        sym_leaf = sym_s.split(".")[-1]
        fns.sort(key=lambda fn: (0 if fn.name == sym_leaf else 1, fn.lineno))
        for fn in fns[:1]:
            all_args = [a.arg for a in (fn.args.posonlyargs + fn.args.args)]
            # Default arguments
            defaults = fn.args.defaults
            if defaults:
                def_args = all_args[-len(defaults):]
                for aname, dnode in zip(def_args, defaults):
                    if aname in ("self", "cls"):
                        continue
                    ans = _lit_to_answer(dnode)
                    if ans is not None:
                        q = f"What default value is assigned to parameter {aname} in {sym_s} ({rel_s})?"
                        if _add_candidate("anag_default_arg", rel_s, sym_s, q, ans, body_l):
                            picked_for_chunk = True
                            break
            if picked_for_chunk:
                break

            # Raise exception
            raises = [n for n in ast.walk(fn) if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call)]
            for rnode in raises:
                if isinstance(rnode.exc, ast.Call) and isinstance(rnode.exc.func, ast.Name):
                    ename = rnode.exc.func.id
                    if ename.endswith(("Error", "Exception")):
                        q = f"What error class does {sym_s} in {rel_s} raise?"
                        if _add_candidate("anag_raise_exc", rel_s, sym_s, q, ename, body_l):
                            picked_for_chunk = True
                            break
            if picked_for_chunk:
                break

            # Return literal
            rets = [n for n in ast.walk(fn) if isinstance(n, ast.Return) and n.value is not None]
            if len(rets) == 1:
                ans = _lit_to_answer(rets[0].value)
                if ans is not None:
                    q = f"What literal value is returned by {sym_s} in {rel_s}?"
                    if _add_candidate("anag_return_lit", rel_s, sym_s, q, ans, body_l):
                        picked_for_chunk = True
                        break
            if picked_for_chunk:
                break

            # Non-self parameter1 / parameter2
            clean_p = [a for a in all_args if a not in ("self", "cls")]
            if len(clean_p) >= 2 and len(clean_p[1]) >= 2:
                q = f"What is the second non-self parameter name of {sym_s} inside {rel_s}?"
                if _add_candidate("anag_param2", rel_s, sym_s, q, clean_p[1], body_l):
                    picked_for_chunk = True
                    break
            if len(clean_p) >= 1 and len(clean_p[0]) >= 2:
                q = f"What is the first non-self parameter name of {sym_s} inside {rel_s}?"
                if _add_candidate("anag_param1", rel_s, sym_s, q, clean_p[0], body_l):
                    picked_for_chunk = True
                    break

        if not picked_for_chunk and len(sym_leaf) >= 4:
            if rel_s.endswith(".py") and sline > 1:
                q_sl = f"What is the starting line number of {sym_s} in {rel_s}?"
                _add_candidate("anag_startline", rel_s, sym_s, q_sl, str(sline), f"{body_l}\n{sline}")

    targets: List[Tuple[str, int]] = [
        ("anag_default_arg", 35),
        ("anag_const_val", 30),
        ("anag_return_lit", 25),
        ("anag_raise_exc", 25),
        ("anag_param1", 30),
        ("anag_param2", 25),
        ("anag_base_class", 15),
        ("anag_c_macro", 10),
    ]
    rng = random.Random(int(freeze_sha256[:16], 16))
    selected: List[Dict[str, Any]] = []
    for fam, cap in targets:
        pool = list(by_fam[fam])
        rng.shuffle(pool)
        selected.extend(pool[:cap])

    semantic_Order = [
        "anag_default_arg", "anag_const_val", "anag_return_lit", "anag_raise_exc",
        "anag_param1", "anag_param2", "anag_base_class", "anag_c_macro",
    ]
    used_local = {(it["file"], it["symbol"]) for it in selected}
    # Top up with extra semantic families first before touching structural fallback
    for fam in semantic_Order:
        if len(selected) >= 200:
            break
        extras = [c for c in by_fam[fam] if (c["file"], c["symbol"]) not in used_local]
        rng.shuffle(extras)
        for c in extras:
            if len(selected) >= 200:
                break
            selected.append(c)
            used_local.add((c["file"], c["symbol"]))

    if len(selected) < 200:
        sl_pool = [c for c in by_fam["anag_startline"] if (c["file"], c["symbol"]) not in used_local]
        rng.shuffle(sl_pool)
        for c in sl_pool:
            if len(selected) >= 200:
                break
            selected.append(c)
            used_local.add((c["file"], c["symbol"]))

    if len(selected) != 200:
        avail = {k: len(v) for k, v in by_fam.items()}
        raise RuntimeError(f"Expected 200 ANAGNORISIS tasks, mined only {len(selected)}: {avail}")

    rng.shuffle(selected)
    final_items: List[Dict[str, Any]] = []
    for idx, it in enumerate(selected, start=1):
        qid = f"anag_v7_{idx:03d}"
        if qid in banned_ids:
            raise RuntimeError(f"Generated ID collides with prior dataset: {qid}")
        final_items.append({
            "id": qid,
            "family": it["family"],
            "question": it["question"],
            "expected_keywords": it["expected_keywords"],
            "expected_files": it["expected_files"],
            "expected_symbols": it["expected_symbols"],
        })

    # Verify structural disjointness + index membership (never printing content)
    sel_ids = {it["id"] for it in final_items}
    sel_qs = {it["question"].strip().lower() for it in final_items}
    sel_fs = {(f, s) for it in final_items for f in it["expected_files"] for s in it["expected_symbols"]}
    if (sel_ids & banned_ids) or (sel_qs & banned_qs) or (sel_fs & banned_fs):
        raise RuntimeError("ANAGNORISIS disjointness check failed!")

    fam_counts: Dict[str, int] = {}
    for it in final_items:
        fam_counts[it["family"]] = fam_counts.get(it["family"], 0) + 1

    doc = {
        "protocol": "ZKAEDI-ANAGNORISIS-200Q-SEALED-V1",
        "generated_at": _now_utc(),
        "seeded_from_stage0_freeze_sha256": freeze_sha256,
        "count": len(final_items),
        "family_counts": dict(sorted(fam_counts.items())),
        "disjointness_audit": {
            "id_overlap_vs_all_prior": 0,
            "question_overlap_vs_all_prior": 0,
            "file_symbol_overlap_vs_dev_hold_fresh_120": 0,
        },
        "items_200": final_items,
    }
    sealed_path = release_dir / "ANAGNORISIS_200Q_SEALED.json"
    _atomic_write_json(sealed_path, doc)
    sealed_sha = _sha256_file(sealed_path)
    (release_dir / "ANAGNORISIS_200Q_SEALED.json.sha256").write_text(
        f"{sealed_sha}  ANAGNORISIS_200Q_SEALED.json\n", encoding="utf-8"
    )
    return doc, sealed_sha


def _write_preregistration(
    release_dir: Path,
    freeze_doc: Dict[str, Any],
    anagnorisis_sha256: str,
) -> Dict[str, Any]:
    pre = {
        "protocol": "ZKAEDI-PHILOPONOS-V7-PREREGISTRATION",
        "generated_at": _now_utc(),
        "stage0_freeze_sha256": freeze_doc["stage0_freeze_sha256"],
        "anagnorisis_200q_sha256": anagnorisis_sha256,
        "partition_reclassification": {
            "TELEIOS_DEV_80Q": "DEV_ONLY_CALIBRATION_AND_ALLOCATOR_FIT",
            "LOGOS_LIVE_HOLD_80Q": "EXPOSED_DEV_ABLATION (excluded from unseen claims)",
            "TELEIOS_FRESH_HOLD_60Q": "EXPOSED_DEV_ABLATION (excluded from unseen claims)",
            "SOPHIA_HOLD_120Q": "EXPOSED_DEV_ABLATION (excluded from unseen claims)",
            "ANAGNORISIS_200Q_SEALED": "PRISTINE_BLIND_UNSEEN_HOLDOUT",
        },
        "frozen_methodology": {
            "calibration_fit_source": "TELEIOS_DEV_80Q",
            "calibrator_type": "Agresti-Coull Wilson-center posterior + one-sided 90% Wilson LCB",
            "ece_definition": "8 uniform bins on [0, 1] (compute_brier_nll_ece n_bins=8)",
            "phronesis_objective": {
                "lambda_E": 1.0,
                "lambda_T": 0.5,
                "lambda_M": 0.1,
                "lambda_R": 400.0,
                "epsilon": 0.15,
                "required_p_lcb": 0.85,
            },
            "bootstrap": {"resamples": 2000, "seed": 20261205, "ci_level": 0.95},
            "mcnemar": "exact_two_sided_binomial",
            "abstention_accounting": "Abstained ANAGNORISIS tasks count as incorrect in unconditional accuracy; selective accuracy and coverage reported separately.",
        },
        "gates_t01_to_t14": {
            "T01_BLIND_INTEGRITY": "200 unseen ANAGNORISIS tasks pre-committed via SHA-256 before execution with 0 overlap.",
            "T02_ORACLE_INVARIANCE": "0 prompt, ast_state, p_cal, or routing diffs under expected_keywords mutation.",
            "T03_CALIBRATION": "ANAGNORISIS Stage-1 ECE <= 0.05 using frozen 8 uniform bins.",
            "T04_ACCURACY_NON_INFERIORITY": "Unconditional accuracy paired bootstrap 95% CI lower bound vs static 7B >= -0.05.",
            "T05_ENERGY_EFFICIENCY": "Joules per correct answer reduced by >= 25.0% vs static 7B.",
            "T06_CONTEXT_EFFICIENCY": "Mean context character reduction >= 30.0% vs 1260c reference.",
            "T07_DETERMINISM": "0 mismatches across independent deterministic routing replays.",
            "T08_STATISTICAL_VALIDITY": "Exact two-sided McNemar + paired bootstrap 95% CIs recorded.",
            "T09_SECURITY": "100% pass across all NEMESIS VII adversarial controls.",
            "T10_PORTABILITY": "4 hosted CI environments pass CPU-portable verification (distinct from GPU qualification).",
            "T11_SELECTIVE_RISK": "ANAGNORISIS selective_risk <= 0.15 at coverage >= 0.80 AND >= 80% abstention on unanswerable/poisoned control slice.",
            "T12_AUTHENTICATION": "PHILOPONOS_INDEPENDENT_VERIFIER.py passes under python -O -B with 100% tamper detection.",
            "T13_IMMUTABILITY": "Frozen VI.1 Stage 0 SHAs unchanged + authenticated predecessor chain from APODOSIS v11.0.0.",
            "T14_REPRODUCTION": "SBOM, migration guide, reproduction instructions, SHA256SUMS, and Ed25519 signature sealed.",
        },
    }
    _atomic_write_json(release_dir / "PHILOPONOS_PREREGISTRATION.json", pre)
    return pre


def run_stage0(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    release_dir = root / "reports" / "PHILOPONOS_RELEASE"
    release_dir.mkdir(parents=True, exist_ok=True)
    db_path = root / "build" / "zkaedi_agent_index.sqlite"
    build_or_update_index(root, db_path=db_path)

    freeze_doc = _build_stage0_freeze(root, release_dir)
    t02_doc = _run_stage0_oracle_invariance(root, db_path, release_dir)
    stats_doc = _compute_stage0_vi1_stats(root, release_dir)
    anag_doc, anag_sha = _build_anagnorisis_200q(root, db_path, release_dir, freeze_doc["stage0_freeze_sha256"])
    pre_doc = _write_preregistration(release_dir, freeze_doc, anag_sha)

    summary = {
        "protocol": "ZKAEDI-PHILOPONOS-V7-STAGE0-SUMMARY",
        "generated_at": _now_utc(),
        "stage0_freeze_sha256": freeze_doc["stage0_freeze_sha256"],
        "t02_vi1_oracle_invariance_passed": t02_doc["passed"],
        "t02_checked": t02_doc["total_tasks_checked"],
        "t02_diffs": t02_doc["prompt_diffs"] + t02_doc["ast_state_diffs"] + t02_doc["p_cal_diffs"] + t02_doc["routing_decision_diffs"],
        "anagnorisis_count": anag_doc["count"],
        "anagnorisis_family_counts": anag_doc["family_counts"],
        "anagnorisis_disjointness": anag_doc["disjointness_audit"],
        "anagnorisis_sha256": anag_sha,
        "preregistration_sha256": _sha256_file(release_dir / "PHILOPONOS_PREREGISTRATION.json"),
        "vi1_stats_highlights": {
            "hold120_mcnemar_p": stats_doc["paired_exact_comparisons"]["hold120_vi1_kairos5_vs_v9_kairos4"]["mcnemar_exact_two_sided_p"],
            "hold80_hybrid_vs_7b_marginal_p_range": [
                stats_doc["hybrid_marginal_bounds"]["hold80_vi1_hybrid_vs_static7b"]["mcnemar_p_min_possible"],
                stats_doc["hybrid_marginal_bounds"]["hold80_vi1_hybrid_vs_static7b"]["mcnemar_p_max_possible"],
            ],
            "fresh60_hybrid_vs_7b_marginal_p_range": [
                stats_doc["hybrid_marginal_bounds"]["fresh60_vi1_hybrid_vs_static7b"]["mcnemar_p_min_possible"],
                stats_doc["hybrid_marginal_bounds"]["fresh60_vi1_hybrid_vs_static7b"]["mcnemar_p_max_possible"],
            ],
        },
        "preregistered_gates_count": len(pre_doc["gates_t01_to_t14"]),
    }
    _atomic_write_json(release_dir / "PHILOPONOS_STAGE0_REPORT.json", summary)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute ZKAEDI PHILOPONOS VII Stage 0 Qualification Gate")
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    args = parser.parse_args()
    summary = run_stage0(Path(args.repo_root))
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
