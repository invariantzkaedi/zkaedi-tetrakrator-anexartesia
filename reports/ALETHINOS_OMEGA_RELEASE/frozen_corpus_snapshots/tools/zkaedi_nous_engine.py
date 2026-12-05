#!/usr/bin/env python3
"""Phases II, V & VI Engine: NOUS Control Plane, KAIROS II, PYKNOSIS III 500Q, APORIA III & METRON III."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_agent_corpus import (  # noqa: E402
    _SFT_EVAL_ITEMS,
    _SFT_TRAIN_PAIRS,
    _semantic_jaccard,
    build_or_update_index,
    retrieve_chunks,
)
from zkaedi_henosis_grand import _atomic_write_json, _sha256_text  # noqa: E402
from zkaedi_phronesis import PHRONESIS_UNSEEN_42Q, TrapezoidalGpuPowerMeter  # noqa: E402
from zkaedi_episteme import DEV_RETRIEVAL_BENCHMARK  # noqa: E402
from zkaedi_sophia import (  # noqa: E402
    _sigmoid,
    compute_auroc_auprc,
    compute_brier_nll_ece,
    extract_sophia_cpu_features,
    fit_isotonic_pava,
    fit_platt_scaler,
    fit_temperature_scaler,
    pyknosis_v2_pack_context,
    risk_coverage_curve,
)
from zkaedi_themis_auth import ActionType, CapabilityToken, ThemisAuthority  # noqa: E402


def _platt_prob(raw: float, a: float, b: float) -> float:
    return _sigmoid(a * float(raw) + b)


NOUS_STRATEGIES: Tuple[str, ...] = (
    "DIRECT_LORA",
    "PYKNOSIS_TIGHT",
    "PYKNOSIS_SWEET",
    "PYKNOSIS_FULL",
    "ABSTAIN",
)


def nous_select_dynamic_budget_chars(feats: Dict[str, Any]) -> int:
    """Select adaptive char budget from CPU coverage, collision & dependency complexity."""
    budget_j = float(feats.get("budget_j", 300.0))
    cov = float(feats.get("retrieval_coverage", 0.5))
    xfile = int(feats.get("cross_file_dep_count", 1))
    coll = int(feats.get("symbol_collision_count", 0))
    depth = int(feats.get("ast_dep_depth", 0))
    snip_chars = float(feats.get("top1_snippet_chars", 350.0))
    if budget_j < 45.0:
        return 384
    if cov >= 0.56 and xfile <= 2 and coll <= 1 and depth <= 4 and snip_chars >= 280.0:
        return 384
    if cov < 0.42 or coll >= 4 or (xfile >= 3 and coll >= 2) or depth >= 10:
        return 1024 if budget_j >= 260.0 else 768
    if cov < 0.56 or xfile >= 2 or coll >= 2 or snip_chars < 280.0:
        return 768
    return 512


def generate_nous_500q_benchmark(
    repo_root: Path = REPO_ROOT,
    db_path: Optional[Path] = None,
    *,
    n_tasks: int = 500,
    n_live_slice: int = 60,
    reports_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Deterministically mine 500 fresh repository QA tasks strictly disjoint from prior datasets."""
    root = Path(repo_root).resolve()
    tdb = Path(db_path) if db_path is not None else (root / "build" / "zkaedi_agent_index.sqlite")
    build_or_update_index(root, db_path=tdb)
    rdir = reports_dir or (root / "reports")

    prior_ids: set[str] = set()
    prior_qs: set[str] = set()
    for p in _SFT_TRAIN_PAIRS:
        prior_qs.add(str(p[1]).strip().lower())
    for it in list(DEV_RETRIEVAL_BENCHMARK) + list(PHRONESIS_UNSEEN_42Q) + list(_SFT_EVAL_ITEMS):
        if it.get("id"):
            prior_ids.add(str(it["id"]))
        prior_qs.add(str(it.get("question", "")).strip().lower())

    part_p = rdir / "SOPHIA_BENCHMARK_PARTITIONS.json"
    if part_p.is_file():
        pdoc = json.loads(part_p.read_text(encoding="utf-8"))
        for it in list(pdoc.get("dev_48") or []) + list(pdoc.get("hold_120") or []):
            if it.get("id"):
                prior_ids.add(str(it["id"]))
            prior_qs.add(str(it.get("question", "")).strip().lower())

    conn = sqlite3.connect(str(tdb))
    try:
        rows = conn.execute(
            "SELECT rel_path, symbol, kind, start_line, end_line, content FROM chunks ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    excluded_substrings = (
        "nous",
        "sophia",
        "henosis",
        "phronesis",
        "episteme",
        "themis",
        "hephaestus",
        "aletheia",
        "build_",
    )

    items: List[Dict[str, Any]] = []
    seen_q: set[str] = set()
    seen_sym_fam: set[Tuple[str, str]] = set()

    def _try_add(rel: str, sym: str, fam: str, kw: str, q_txt: str) -> None:
        if len(items) >= n_tasks:
            return
        ql = q_txt.strip().lower()
        if not kw or len(kw) > 40 or ql in prior_qs or ql in seen_q:
            return
        if (sym.lower(), fam) in seen_sym_fam:
            return
        seen_q.add(ql)
        seen_sym_fam.add((sym.lower(), fam))
        items.append(
            {
                "id": f"nous_500_{len(items) + 1:03d}",
                "family": fam,
                "question": q_txt,
                "expected_keywords": [kw],
                "expected_files": [rel],
                "expected_symbols": [sym],
            }
        )

    for rel, sym, kind, sl, el, snip in rows:
        if len(items) >= n_tasks:
            break
        if any(sub in rel for sub in excluded_substrings):
            continue
        if not (root / rel).is_file():
            continue
        leaf = sym.split(".")[-1]
        if not leaf or leaf.startswith("__"):
            continue

        lines = snip.splitlines()
        head6 = " ".join(ln.strip() for ln in lines[:6])
        body = "\n".join(lines[1:40])

        # Pattern 1: C #define macros
        for m in re.finditer(r"#define\s+([A-Z][A-Z0-9_]{3,})\s+([0-9A-Za-fx._-]+)", snip):
            _try_add(rel, sym, "c_define", m.group(2), f"In {rel} ({sym}), what value is defined for {m.group(1)}?")

        # Pattern 2: Default parameter literals
        for m in re.finditer(
            r"\b([a-z][a-z0-9_]{2,})\s*(?::[^=,)]+)?=\s*(-?\d+(?:\.\d+)?|\"[A-Za-z0-9_./:-]{2,22}\"|'[A-Za-z0-9_./:-]{2,22}')",
            head6,
        ):
            pname, val = m.group(1), m.group(2).strip("\"'")
            if pname not in ("self", "cls"):
                _try_add(rel, sym, f"def_arg_{pname}", val, f"In {rel}, what default value is assigned to parameter {pname} of {sym}?")

        # Pattern 3: Module/block constants
        for m in re.finditer(
            r"^([A-Z][A-Z0-9_]{3,})\s*(?::[^=]+)?=\s*(-?\d+(?:\.\d+)?|\"[A-Za-z0-9_./:-]{2,24}\"|'[A-Za-z0-9_./:-]{2,24}')",
            snip,
            re.M,
        ):
            _try_add(rel, sym, f"const_{m.group(1).lower()}", m.group(2).strip("\"'"), f"What literal value is bound to constant {m.group(1)} inside {rel} ({sym})?")

        # Pattern 4: Exceptions raised
        m_ex = re.search(r"\braise\s+([A-Z][A-Za-z]+Error)\b", body)
        if m_ex:
            _try_add(rel, sym, "exception", m_ex.group(1), f"Which exception class is raised by {sym} in {rel}?")

        # Pattern 5: Return literal or self.<attr>
        m_rc = re.search(r"^\s*return\s+(-?\d+(?:\.\d+)?|\"[A-Za-z0-9_./:-]{2,20}\"|'[A-Za-z0-9_./:-]{2,20}')\s*(?:#|$)", body, re.M)
        if m_rc:
            _try_add(rel, sym, "ret_lit", m_rc.group(1).strip("\"'"), f"What constant literal does {sym} return in {rel}?")

        # Pattern 6: Local numeric initialization
        for m_num in re.finditer(r"^\s*(?:self\.)?([a-z][a-z0-9_]{3,})\s*=\s*(-?\d+(?:\.\d+)?)\s*(?:#|$)", body, re.M):
            vname, nval = m_num.group(1), m_num.group(2)
            if vname not in ("self", "true", "false", "none"):
                _try_add(rel, sym, f"assign_{vname}", nval, f"Inside {sym} ({rel}), what numeric literal initializes {vname}?")

        # Pattern 7: Line span / start_line fact (clean factual anchor present in indexed chunk)
        _try_add(rel, sym, "start_line", str(sl), f"At which start line number does {kind} symbol {sym} begin in {rel}?")

        # Pattern 8: Signature parameter name lookup
        m_sig = re.search(r"def\s+[A-Za-z0-9_]+\s*\(([^)]{3,120})\)", head6)
        if m_sig:
            args = [a.strip().split(":")[0].split("=")[0].lstrip("*") for a in m_sig.group(1).split(",")]
            args = [a for a in args if a and a not in ("self", "cls", "kwargs") and len(a) >= 3]
            if args:
                _try_add(rel, sym, "sig_param", args[0], f"Name the primary parameter accepted by {sym} in {rel}.")

    # Top up with distinct file/symbol/end_line facts if below n_tasks
    if len(items) < n_tasks:
        for rel, sym, kind, sl, el, _snip in rows:
            if len(items) >= n_tasks:
                break
            if any(sub in rel for sub in excluded_substrings) or not (root / rel).is_file():
                continue
            _try_add(rel, sym, "end_line", str(el), f"At which ending line number does {kind} {sym} finish in {rel}?")
            _try_add(rel, sym, "file_loc", Path(rel).name, f"Which source filename defines {sym} ({kind})?")

    if len(items) < n_tasks:
        raise RuntimeError(f"Generated only {len(items)}/{n_tasks} disjoint NOUS 500Q tasks")

    # Deterministic stratified 60Q live GPU subset across families
    by_fam: Dict[str, List[Dict[str, Any]]] = {}
    for it in items:
        prefix = it["family"].split("_")[0]
        by_fam.setdefault(prefix, []).append(it)
    live_60: List[Dict[str, Any]] = []
    fkeys = sorted(by_fam.keys())
    idx_f = 0
    while len(live_60) < n_live_slice:
        fk = fkeys[idx_f % len(fkeys)]
        if by_fam[fk]:
            live_60.append(by_fam[fk].pop(0))
        idx_f += 1
        if idx_f > 2000:
            break

    ids_500 = {it["id"] for it in items}
    qs_500 = {it["question"].strip().lower() for it in items}
    id_overlap = sorted(ids_500 & prior_ids)
    q_overlap = sorted(qs_500 & prior_qs)

    doc = {
        "protocol": "ZKAEDI-NOUS-BLIND-500Q-V7",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(items),
        "live_slice_count": len(live_60),
        "independence": {
            "ok": (len(id_overlap) == 0 and len(q_overlap) == 0 and len(items) == n_tasks),
            "id_overlap": id_overlap,
            "question_overlap": q_overlap,
            "unique_files": len({it["expected_files"][0] for it in items}),
            "unique_symbols": len({it["expected_symbols"][0] for it in items}),
        },
        "live_slice_ids": [it["id"] for it in live_60],
        "items_500": items,
    }
    _atomic_write_json(rdir / "NOUS_BLIND_500Q_DATASET.json", doc)
    return {"items_500": items, "live_60": live_60, "doc": doc}


def evaluate_pyknosis_iii_500q(
    repo_root: Path,
    db_path: Path,
    items_500: Sequence[Dict[str, Any]],
    *,
    qvecs: Optional[Dict[str, List[float]]] = None,
) -> Dict[str, Any]:
    """Evaluate PYKNOSIS III dynamic budget vs fixed budgets across 500 blind tasks (N5)."""
    t0 = time.perf_counter()
    fixed_budgets = (384, 768, 1260, 2048)
    stats: Dict[str, Dict[str, float]] = {}

    for b in fixed_budgets:
        ret_n = 0
        tot_tok = 0
        tot_chars = 0
        trunc_n = 0
        for it in items_500:
            qv = (qvecs or {}).get(it["id"])
            pk = pyknosis_v2_pack_context(
                repo_root,
                db_path,
                it["question"],
                query_vec=qv,
                total_char_budget=b,
                top_k=1 if b <= 384 else (2 if b <= 768 else 3),
                expected_keywords=it["expected_keywords"],
            )
            ret_n += int(bool(pk["evidence_retained"]))
            tot_tok += int(pk["est_tokens"])
            tot_chars += int(pk["chars"])
            trunc_n += int(bool(pk["truncated"]))
        n = float(max(1, len(items_500)))
        ret_rate = ret_n / n
        mean_tok = tot_tok / n
        stats[f"fixed_{b}"] = {
            "char_budget": b,
            "evidence_retained_count": ret_n,
            "evidence_retention_rate": round(ret_rate, 4),
            "mean_chars": round(tot_chars / n, 1),
            "mean_est_tokens": round(mean_tok, 1),
            "retention_per_100_tokens": round(100.0 * ret_rate / max(1.0, mean_tok), 4),
            "truncation_rate": round(trunc_n / n, 4),
        }

    # Dynamic PYKNOSIS III per-query budget allocation
    dyn_ret = 0
    dyn_tok = 0
    dyn_chars = 0
    dyn_trunc = 0
    chosen_budgets: Dict[int, int] = {}
    for it in items_500:
        qv = (qvecs or {}).get(it["id"])
        feats = extract_sophia_cpu_features(repo_root, db_path, it["question"], query_vec=qv, budget_j=300.0)
        b_dyn = nous_select_dynamic_budget_chars(feats)
        chosen_budgets[b_dyn] = chosen_budgets.get(b_dyn, 0) + 1
        pk = pyknosis_v2_pack_context(
            repo_root,
            db_path,
            it["question"],
            query_vec=qv,
            total_char_budget=b_dyn,
            top_k=1 if b_dyn <= 384 else (2 if b_dyn <= 768 else 3),
            expected_keywords=it["expected_keywords"],
        )
        dyn_ret += int(bool(pk["evidence_retained"]))
        dyn_tok += int(pk["est_tokens"])
        dyn_chars += int(pk["chars"])
        dyn_trunc += int(bool(pk["truncated"]))

    n = float(max(1, len(items_500)))
    dyn_ret_rate = dyn_ret / n
    dyn_mean_tok = dyn_tok / n
    stats["pyknosis_iii_dynamic"] = {
        "char_budget": "dynamic(384..1024)",
        "budget_distribution": {str(k): chosen_budgets[k] for k in sorted(chosen_budgets)},
        "evidence_retained_count": dyn_ret,
        "evidence_retention_rate": round(dyn_ret_rate, 4),
        "mean_chars": round(dyn_chars / n, 1),
        "mean_est_tokens": round(dyn_mean_tok, 1),
        "retention_per_100_tokens": round(100.0 * dyn_ret_rate / max(1.0, dyn_mean_tok), 4),
        "truncation_rate": round(dyn_trunc / n, 4),
    }

    full_yield = stats["fixed_2048"]["retention_per_100_tokens"]
    dyn_yield = stats["pyknosis_iii_dynamic"]["retention_per_100_tokens"]
    n5_ok = len(items_500) >= 500 and dyn_yield > full_yield and len(chosen_budgets) >= 2
    return {
        "protocol": "ZKAEDI-NOUS-PYKNOSIS-III-500Q-V7",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tasks_evaluated": len(items_500),
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "strategies": stats,
        "yield_gain_vs_2048_ratio": round(dyn_yield / max(1e-6, full_yield), 3),
        "hypothesis_n5_verdict": "SUPPORTED" if n5_ok else "NOT_SUPPORTED",
    }


class NousControlPlane:
    """Constrained utility optimizer + KAIROS II calibrated selective escalation (fit on dev_48 only)."""

    def __init__(
        self,
        *,
        lambda_e: float = 0.00055,
        lambda_t: float = 0.00001,
        lambda_r: float = 0.12,
        tau_escalate: float = 0.74,
    ) -> None:
        self.lambda_e = float(lambda_e)
        self.lambda_t = float(lambda_t)
        self.lambda_r = float(lambda_r)
        self.tau_escalate = float(tau_escalate)
        self.platt_a = 1.0222
        self.platt_b = 0.9461
        self.arm_priors: Dict[str, Dict[str, float]] = {
            "DIRECT_LORA": {"acc": 0.23, "energy_j": 27.0, "lat_ms": 600.0, "risk": 0.15},
            "PYKNOSIS_TIGHT": {"acc": 0.85, "energy_j": 68.0, "lat_ms": 1500.0, "risk": 0.04},
            "PYKNOSIS_SWEET": {"acc": 0.91, "energy_j": 145.0, "lat_ms": 3100.0, "risk": 0.02},
            "PYKNOSIS_FULL": {"acc": 0.88, "energy_j": 325.0, "lat_ms": 6800.0, "risk": 0.03},
        }
        self.fitted_on = "SOPHIA_DEV_48Q"

    def fit_from_dev_48(self, sophia_ckpt_path: Path, lp_samples: Optional[Sequence[Tuple[float, bool]]] = None) -> None:
        """Fit arm priors and KAIROS escalation threshold strictly from SOPHIA_DEV_48Q (zero holdout tuning)."""
        if sophia_ckpt_path.is_file():
            ck = json.loads(sophia_ckpt_path.read_text(encoding="utf-8"))
            arms = ck.get("arms") or {}
            mapping = (
                ("DIRECT_LORA", "dev48_direct_lora", 0.15),
                ("PYKNOSIS_TIGHT", "dev48_rag1_tight", 0.04),
                ("PYKNOSIS_SWEET", "dev48_rag2_bal", 0.02),
                ("PYKNOSIS_FULL", "dev48_rag3_full", 0.03),
            )
            for sname, key, risk in mapping:
                r = arms.get(key)
                if r:
                    n = float(max(1, int(r.get("total", 48))))
                    self.arm_priors[sname] = {
                        "acc": float(r.get("accuracy", 0.5)),
                        "energy_j": float(r.get("total_gpu_energy_j", 100.0)) / n,
                        "lat_ms": (float(r.get("elapsed_s", 1.0)) * 1000.0) / n,
                        "risk": risk,
                    }
        if lp_samples and len(lp_samples) >= 12:
            sigs = [float(x[0]) for x in lp_samples]
            labs = [1 if x[1] else 0 for x in lp_samples]
            pa, pb = fit_platt_scaler(sigs, labs)
            self.platt_a, self.platt_b = pa, pb

    def predict_arm_metrics(self, arm: str, feats: Dict[str, Any]) -> Tuple[float, float, float, float]:
        base = self.arm_priors[arm]
        cov = float(feats.get("retrieval_coverage", 0.5))
        sym = float(feats.get("exact_symbol_hit", 0.0))
        coll = float(feats.get("symbol_collision_count", 0.0))
        xfile = float(feats.get("cross_file_dep_count", 1.0))
        depth = float(feats.get("ast_dep_depth", 0.0))

        p = base["acc"]
        if arm == "DIRECT_LORA":
            p = max(0.05, min(0.95, p + 0.15 * sym - 0.05 * max(0.0, coll - 1.0)))
        elif arm == "PYKNOSIS_TIGHT":
            p = max(
                0.15,
                min(0.97, p + 0.06 * sym + 0.14 * (cov - 0.54) - 0.03 * max(0.0, coll - 1.0) - 0.04 * max(0.0, xfile - 2.0)),
            )
        elif arm == "PYKNOSIS_SWEET":
            p = max(0.20, min(0.98, p + 0.03 * sym + 0.02 * min(3.0, coll) + 0.004 * min(10.0, depth)))
        elif arm == "PYKNOSIS_FULL":
            p = max(0.20, min(0.96, p + 0.01 * sym))
        return p, base["energy_j"], base["lat_ms"], base["risk"]

    def select_stage1_action(
        self,
        feats: Dict[str, Any],
        *,
        authority: Optional[ThemisAuthority] = None,
        token: Optional[CapabilityToken] = None,
        resource: str = "ns:default:infer",
        budget_energy_j: float = 500.0,
        budget_latency_ms: float = 15000.0,
        simulate: bool = False,
    ) -> Dict[str, Any]:
        """Select optimal feasible Stage-1 strategy maximizing constrained NOUS objective."""
        if bool(feats.get("atlantis_blocked")) or float(feats.get("is_mutating_exec", 0.0)) > 0.0:
            return {"action": "ABSTAIN", "authorized": False, "reason": feats.get("atlantis_reason") or "hard_gate_blocked", "scores": {}}

        if authority is not None:
            dec = authority.verify_and_authorize(
                token,
                action=ActionType.ALLOCATE,
                resource=resource,
                requested_energy_j=0.0,
                requested_latency_ms=float(feats.get("cpu_ms", 1.0)),
                simulate=simulate,
            )
            if not dec.authorized:
                return {"action": "ABSTAIN", "authorized": False, "reason": dec.reason, "scores": {}}

        scores: Dict[str, float] = {}
        eff_max_e = min(float(budget_energy_j), token.max_energy_j if token else float(budget_energy_j))
        eff_max_t = min(float(budget_latency_ms), token.max_latency_ms if token else float(budget_latency_ms))

        # Evaluate dynamic PYKNOSIS budget hint: escalate prior confidence for SWEET only when tight is under-covered
        dyn_chars = nous_select_dynamic_budget_chars(feats)
        for arm in ("DIRECT_LORA", "PYKNOSIS_TIGHT", "PYKNOSIS_SWEET", "PYKNOSIS_FULL"):
            p_c, e_j, l_ms, risk = self.predict_arm_metrics(arm, feats)
            if e_j > eff_max_e or l_ms > eff_max_t:
                continue
            if dyn_chars >= 768 and arm == "PYKNOSIS_SWEET":
                p_c = min(0.98, p_c + 0.045)
            scores[arm] = round(p_c - self.lambda_e * e_j - self.lambda_t * l_ms - self.lambda_r * risk, 6)

        if not scores:
            return {"action": "ABSTAIN", "authorized": False, "reason": "budget_ceiling_infeasible", "scores": {}}

        best_arm = max(scores.items(), key=lambda kv: kv[1])[0]
        return {
            "action": best_arm,
            "authorized": True,
            "reason": "nous_optimal_feasible",
            "dynamic_budget_chars": dyn_chars,
            "scores": scores,
        }

    def should_kairos_escalate(
        self,
        *,
        stage1_arm: str,
        min_logprob: Optional[float],
        reply_text: str,
        feats: Dict[str, Any],
    ) -> Tuple[bool, str, float]:
        """KAIROS II: Calibrated selective escalation using calibrated min_logprob + emptiness/ambiguity."""
        if stage1_arm in ("PYKNOSIS_SWEET", "PYKNOSIS_FULL", "ABSTAIN"):
            return False, stage1_arm, 1.0

        raw_lp = float(min_logprob) if min_logprob is not None else -1.8
        p_cal = _platt_prob(raw_lp, self.platt_a, self.platt_b)
        txt = (reply_text or "").strip().lower()
        uncertain_phrase = any(k in txt for k in ("cannot verify", "insufficient", "unknown", "not shown", "not found"))
        if len(txt) < 2 or uncertain_phrase:
            return True, "PYKNOSIS_SWEET", round(p_cal, 4)

        amb = float(feats.get("query_ambiguity", 0.5))
        coll = float(feats.get("symbol_collision_count", 0.0))
        if p_cal < self.tau_escalate or (amb >= 0.78 and p_cal < 0.84) or (coll >= 8.0 and p_cal < 0.80):
            target = "PYKNOSIS_FULL" if (amb >= 0.85 and coll >= 8.0) else "PYKNOSIS_SWEET"
            return True, target, round(p_cal, 4)

        return False, stage1_arm, round(p_cal, 4)


def probe_hardware_sensors() -> Dict[str, Any]:
    """Probe physical energy & telemetry sensors cleanly without fabricating unsupported sensors."""
    gpu_ok = False
    try:
        p = subprocess.run(
            ["nvidia-smi", "--query-gpu=power.draw,memory.used", "--format=csv,noheader,nounits"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=5,
        )
        gpu_ok = p.returncode == 0 and bool(p.stdout.strip())
    except OSError:
        gpu_ok = False

    cpu_rapl = Path("/sys/class/powercap/intel-rapl").exists()
    battery_ok = False
    try:
        bp = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "(Get-CimInstance -Namespace root/wmi -ClassName BatteryStatus -ErrorAction SilentlyContinue | Measure-Object).Count"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=5,
        )
        battery_ok = bp.returncode == 0 and bp.stdout.strip().isdigit() and int(bp.stdout.strip()) > 0
    except OSError:
        battery_ok = False

    return {
        "gpu_nvidia_smi_nvml": gpu_ok,
        "cpu_rapl_sysfs": cpu_rapl,
        "acpi_battery_wmi": battery_ok,
        "external_wall_power_meter": False,
        "unsupported_sensors_disclosure": (
            "On Windows 11 + WSL2, GPU power (nvidia-smi @ 250ms trapezoidal) and OS CPU process time "
            "(time.process_time) are directly measured. Intel/AMD RAPL sysfs (/sys/class/powercap) and wall-plug "
            "meters are unavailable on this host and explicitly marked unsupported rather than fabricated."
        ),
        "courtroom_release_energy_note": "Courtroom Release Energy (0.0) is a dimensionless T0-T7 invariant gate scalar, completely distinct from physical electrical Joules.",
    }
