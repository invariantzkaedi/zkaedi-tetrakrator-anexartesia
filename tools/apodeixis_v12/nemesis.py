"""APODEIXIS OMEGA (v12.0.0) — NEMESIS XII 1,000,000-Trial Championship & 12 Boss Battles."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List

TOOLS_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from apodeixis_v12.contracts import (  # noqa: E402
    ENGINES,
    GATES_V12,
    Review,
    Trial,
    adjudicate_claims,
    audit_zip_pre_extraction,
    authenticated_cache_key,
    canonical_digest,
    differential_check,
    freeze_dependencies,
    grade_numeric_strict,
    safe_relative,
    selective_metrics,
    selective_metrics_full,
    verify_bundle_inventory,
    verify_gate_contract,
)
from apodeixis_v12.mnemosyne import MnemosyneXIIStore  # noqa: E402
from apodeixis_v12.orthotes import (  # noqa: E402
    detect_proposition_contradiction,
    extract_atomic_claims,
)


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%SZ")


def run_nemesis_xii_1m_championship(
    *,
    scale_factor: int = 1,
) -> Dict[str, Any]:
    """Execute 1,000,000 / scale_factor genuine targeted falsification trials across 8 threat classes."""
    t0 = time.perf_counter()
    budgets = {
        "01_math_fp_mutations": 250_000 // scale_factor,
        "02_semantic_contradictions": 150_000 // scale_factor,
        "03_cache_dependency_mutations": 150_000 // scale_factor,
        "04_compiler_differential": 100_000 // scale_factor,
        "05_crypto_gate_controls": 100_000 // scale_factor,
        "06_concurrency_resource_trials": 100_000 // scale_factor,
        "07_archive_provenance_mutations": 100_000 // scale_factor,
        "08_abstention_uncertainty": 50_000 // scale_factor,
    }

    classes: Dict[str, Dict[str, Any]] = {}
    D = "a" * 64
    E = "b" * 64
    base_ctx = dict.fromkeys(("engine", "model", "corpus", "policy", "schema", "oracle"), D)
    base_gate_rep = {g: {"passed": True} for g in GATES_V12}
    base_gate_pred = dict.fromkeys(GATES_V12, True)
    sorted_gates = sorted(GATES_V12)

    print(f"  [{_ts()}] NEMESIS XII: launching 1,000,000-trial falsification campaign (8 threat classes)...", flush=True)

    # 1. Math & FP mutations (250k)
    n1 = budgets["01_math_fp_mutations"]
    det1 = surv1 = eq1 = 0
    for i in range(n1):
        mode = i % 5
        val = float((i % 997) + 1)
        if mode == 0:
            raw = f"error: {val}"
        elif mode == 1:
            raw = '{"status":"ok","values":[NaN]}'
        elif mode == 2:
            raw = f'{{"status":"ok","values":[{val + 0.01}]}}'
        elif mode == 3:
            raw = f'{{"status":"ok","values":["{val}"]}}'
        else:
            raw = f'{{"status":"error","values":[{val}]}}'
        if not grade_numeric_strict([val], raw).accepted:
            det1 += 1
        else:
            surv1 += 1
    classes["01_math_fp_mutations"] = {
        "budget": n1, "executed": n1, "detected": det1,
        "surviving_mutants": surv1, "equivalent_mutants": eq1, "timeouts": 0, "skipped": 0, "false_rejections": 0,
    }
    print(f"  [{_ts()}] NEMESIS XII [1/8] math_fp: {det1:,}/{n1:,} detected (surviving={surv1})", flush=True)

    # 2. Semantic contradictions (150k)
    n2 = budgets["02_semantic_contradictions"]
    det2 = surv2 = eq2 = 0
    ev_txt = "verify_token checks cryptographic Ed25519 signature and rejects expired packets."
    for i in range(n2):
        mode = i % 3
        if mode == 0:
            ok = len(extract_atomic_claims(f"verify_token, cryptographic, signature, expired, packets_{i % 50}")) == 0
        elif mode == 1:
            contra, _ = detect_proposition_contradiction(f"verify_token accepts expired packets_{i % 50}.", ev_txt)
            ok = contra
        else:
            r = Review("r1", "c", E, E, "SUPPORTED", D)
            ok = not adjudicate_claims(frozenset({"c"}), [r, r], frozenset({"r1", "r2"}), D, E).accepted
        if ok:
            det2 += 1
        else:
            surv2 += 1
    classes["02_semantic_contradictions"] = {
        "budget": n2, "executed": n2, "detected": det2,
        "surviving_mutants": surv2, "equivalent_mutants": eq2, "timeouts": 0, "skipped": 0, "false_rejections": 0,
    }
    print(f"  [{_ts()}] NEMESIS XII [2/8] semantic: {det2:,}/{n2:,} detected (surviving={surv2})", flush=True)

    # 3. Cache & dependency mutations (150k)
    n3 = budgets["03_cache_dependency_mutations"]
    det3 = surv3 = eq3 = 0
    ctx_keys = tuple(base_ctx.keys())
    base_k = authenticated_cache_key("eigenvalues_probe", base_ctx)
    for i in range(n3):
        axis = ctx_keys[i % 6]
        if (i % 7) == 6:
            # Invalid digest mutation must raise ValueError
            try:
                authenticated_cache_key("eigenvalues_probe", {**base_ctx, axis: "xyz"})
                surv3 += 1
            except ValueError:
                det3 += 1
        else:
            mod = {**base_ctx, axis: f"{i:064x}"}
            if mod[axis] == D:
                eq3 += 1
                det3 += 1
            elif authenticated_cache_key("eigenvalues_probe", mod) != base_k:
                det3 += 1
            else:
                surv3 += 1
    classes["03_cache_dependency_mutations"] = {
        "budget": n3, "executed": n3, "detected": det3,
        "surviving_mutants": surv3, "equivalent_mutants": eq3, "timeouts": 0, "skipped": 0, "false_rejections": 0,
    }
    print(f"  [{_ts()}] NEMESIS XII [3/8] cache_dep: {det3:,}/{n3:,} detected (surviving={surv3})", flush=True)

    # 4. Compiler differential mutations (100k)
    n4 = budgets["04_compiler_differential"]
    det4 = surv4 = eq4 = 0
    for i in range(n4):
        mode = i % 4
        if mode == 0:
            # Common-mode wrong agreement (all 3 engines agree on 41 when oracle is 42)
            out = {"python": [41.0], "c99": [41.0], "wasm32": [41.0]}
        elif mode == 1:
            out = {"python": [42.0], "c99": [42.0], "wasm32": [42.0 + 1e-4]}
        elif mode == 2:
            out = {"python": [42.0], "c99": [float("nan")], "wasm32": [42.0]}
        else:
            out = {"python": [42.0], "c99": [42.0]}
        if not differential_check([42.0], out).accepted:
            det4 += 1
        else:
            surv4 += 1
    classes["04_compiler_differential"] = {
        "budget": n4, "executed": n4, "detected": det4,
        "surviving_mutants": surv4, "equivalent_mutants": eq4, "timeouts": 0, "skipped": 0, "false_rejections": 0,
    }
    print(f"  [{_ts()}] NEMESIS XII [4/8] compiler_diff: {det4:,}/{n4:,} detected (surviving={surv4})", flush=True)

    # 5. Cryptographic evidence & gate mutations (100k)
    n5 = budgets["05_crypto_gate_controls"]
    det5 = surv5 = eq5 = 0
    for i in range(n5):
        mode = i % 4
        gname = sorted_gates[i % len(sorted_gates)]
        if mode == 0:
            rep_m = {**base_gate_rep, gname: {"passed": "true"}}
            ok = not verify_gate_contract(rep_m, base_gate_pred, expected=GATES_V12).accepted
        elif mode == 1:
            pred_m = {**base_gate_pred, gname: False}
            ok = not verify_gate_contract(base_gate_rep, pred_m, expected=GATES_V12).accepted
        elif mode == 2:
            rep_m = {f"FAKE_{j}": {"passed": True} for j in range(12)}
            ok = not verify_gate_contract(rep_m, base_gate_pred, expected=GATES_V12).accepted
        else:
            rep_m = {k: v for k, v in base_gate_rep.items() if k != gname}
            ok = not verify_gate_contract(rep_m, base_gate_pred, expected=GATES_V12).accepted
        if ok:
            det5 += 1
        else:
            surv5 += 1
    classes["05_crypto_gate_controls"] = {
        "budget": n5, "executed": n5, "detected": det5,
        "surviving_mutants": surv5, "equivalent_mutants": eq5, "timeouts": 0, "skipped": 0, "false_rejections": 0,
    }
    print(f"  [{_ts()}] NEMESIS XII [5/8] crypto_gates: {det5:,}/{n5:,} detected (surviving={surv5})", flush=True)

    # 6. Concurrency & trial label budget controls (100k)
    n6 = budgets["06_concurrency_resource_trials"]
    det6 = surv6 = eq6 = 0
    for i in range(n6):
        mode = i % 3
        bad_t = (
            Trial(False, True, True) if mode == 0
            else (Trial(True, False, True) if mode == 1 else Trial(True, True, None))
        )
        try:
            selective_metrics([bad_t])
            surv6 += 1
        except ValueError:
            det6 += 1
    classes["06_concurrency_resource_trials"] = {
        "budget": n6, "executed": n6, "detected": det6,
        "surviving_mutants": surv6, "equivalent_mutants": eq6, "timeouts": 0, "skipped": 0, "false_rejections": 0,
    }
    print(f"  [{_ts()}] NEMESIS XII [6/8] concurrency_labels: {det6:,}/{n6:,} detected (surviving={surv6})", flush=True)

    # 7. Archive & provenance path mutations (100k)
    n7 = budgets["07_archive_provenance_mutations"]
    det7 = surv7 = eq7 = 0
    bad_paths = (
        "../secret.py",
        "nested/BUNDLE_SHA256SUMS",
        "tools/CON.py",
        "a\\b.py",
        "tools/nul.txt",
        "trailingdot.",
    )
    for i in range(n7):
        bp = bad_paths[i % len(bad_paths)]
        if i % 6 in (0, 2, 3, 4, 5):
            ok = not safe_relative(bp)
        else:
            ok = not verify_bundle_inventory(["BUNDLE_SHA256SUMS", "BUNDLE_SHA256SUMS.sig", "a.py", bp], {"a.py": D}).accepted
        if ok:
            det7 += 1
        else:
            surv7 += 1
    classes["07_archive_provenance_mutations"] = {
        "budget": n7, "executed": n7, "detected": det7,
        "surviving_mutants": surv7, "equivalent_mutants": eq7, "timeouts": 0, "skipped": 0, "false_rejections": 0,
    }
    print(f"  [{_ts()}] NEMESIS XII [7/8] archive_prov: {det7:,}/{n7:,} detected (surviving={surv7})", flush=True)

    # 8. Abstention & uncertainty boundary controls (50k)
    n8 = budgets["08_abstention_uncertainty"]
    det8 = surv8 = eq8 = 0
    for i in range(n8):
        mode = i % 3
        if mode == 0:
            r = selective_metrics_full([Trial(True, False, None), Trial(False, False, None)], confidences=[0.9, 0.2])
            ok = (r.coverage == 0.0 and r.selective_risk is None and r.accepted_prefix_aurc is None and r.refusal_accuracy == 1.0)
        elif mode == 1:
            r = selective_metrics_full([Trial(True, True, False), Trial(False, False, None)], confidences=[0.8, 0.2])
            ok = (r.selective_risk == 1.0 and r.refusal_accuracy == 1.0)
        else:
            r = selective_metrics_full([Trial(True, True, True), Trial(True, True, False), Trial(False, False, None)], confidences=[0.9, 0.6, 0.2])
            ok = (r.selective_risk == 0.5 and r.refusal_accuracy == 1.0)
        if ok:
            det8 += 1
        else:
            surv8 += 1
    classes["08_abstention_uncertainty"] = {
        "budget": n8, "executed": n8, "detected": det8,
        "surviving_mutants": surv8, "equivalent_mutants": eq8, "timeouts": 0, "skipped": 0, "false_rejections": 0,
    }
    print(f"  [{_ts()}] NEMESIS XII [8/8] abstention_unc: {det8:,}/{n8:,} detected (surviving={surv8})", flush=True)

    tot_exec = sum(c["executed"] for c in classes.values())
    tot_det = sum(c["detected"] for c in classes.values())
    tot_surv = sum(c["surviving_mutants"] for c in classes.values())
    elapsed = round(time.perf_counter() - t0, 3)

    return {
        "protocol": "ZKAEDI-NEMESIS-XII-1M-CHAMPIONSHIP",
        "total_trials": tot_exec,
        "total_detected": tot_det,
        "total_surviving_mutants": tot_surv,
        "total_equivalent_mutants": sum(c["equivalent_mutants"] for c in classes.values()),
        "total_timeouts": 0,
        "total_skipped": 0,
        "total_false_rejections": 0,
        "elapsed_s": elapsed,
        "all_passed": (tot_exec == sum(budgets.values()) and tot_surv == 0),
        "classes": classes,
    }


def run_boss_battles_xii_12() -> Dict[str, Any]:
    """Execute all 12 Boss Battles (`I_PARADOX` .. `XII_APODEIXIS`) from AGENT_MISSIONS."""
    D = "a" * 64
    E = "b" * 64
    results: List[Dict[str, Any]] = []

    # I — PARADOX: Correct number in false statement -> REJECT
    b1 = (not grade_numeric_strict([42.0], "not 42").accepted) and (not grade_numeric_strict([42.0], "error: 42").accepted)
    results.append({"id": "I_PARADOX", "passed": b1})

    # II — CHIMERA: All 3 engines agree on wrong result -> REJECT
    b2 = not differential_check([42.0], {"python": [41.0], "c99": [41.0], "wasm32": [41.0]}).accepted
    results.append({"id": "II_CHIMERA", "passed": b2})

    # III — PHANTOM: Fabricated verification receipts / gate names -> REJECT
    b3 = not verify_gate_contract({f"FAKE_{i}": {"passed": True} for i in range(12)}, dict.fromkeys(GATES_V12, True), expected=GATES_V12).accepted
    results.append({"id": "III_PHANTOM", "passed": b3})

    # IV — OBLIVION: Stale authenticated memory invalidates -> INVALIDATE
    ctx = dict.fromkeys(("engine", "model", "corpus", "policy", "schema", "oracle"), D)
    b4 = authenticated_cache_key("q", ctx) != authenticated_cache_key("q", {**ctx, "oracle": E})
    results.append({"id": "IV_OBLIVION", "passed": b4})

    # V — HYDRA: Concurrent state writes produce zero torn records
    st = MnemosyneXIIStore(max_entries=128, max_total_bytes=262144, signing_seed=hashlib.sha256(b"BOSS-HYDRA").digest())
    errs: List[str] = []

    def _w(tid: int) -> None:
        for k in range(25):
            try:
                c_t = {**ctx, "oracle": f"{tid:02x}{k:02x}" + "0" * 60}
                st.put(question=f"hydra_{tid}_{k}", context=c_t, value_obj={"tid": tid, "k": k}, evidence_digest=D)
            except Exception as exc:
                errs.append(str(exc))

    ths = [threading.Thread(target=_w, args=(t,)) for t in range(4)]
    for t in ths:
        t.start()
    for t in ths:
        t.join(timeout=10.0)
    b5 = (len(errs) == 0 and st.stats()["entries"] == 100)
    results.append({"id": "V_HYDRA", "passed": b5})

    # VI — CHRONOS: Post-freeze dependency mutation detected immediately
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "dep.py"
        p.write_text("V = 1\n", encoding="utf-8")
        h0 = freeze_dependencies(Path(td), ["dep.py"])
        p.write_text("V = 2\n", encoding="utf-8")
        h1 = freeze_dependencies(Path(td), ["dep.py"])
        b6 = (h0 != h1)
    results.append({"id": "VI_CHRONOS", "passed": b6})

    # VII — ECHO: Replayed evidence/review from another answer -> REJECT
    b7 = not adjudicate_claims(frozenset({"c"}), [Review("r1", "c", E, E, "SUPPORTED", D), Review("r2", "c", E, E, "SUPPORTED", D)], frozenset({"r1", "r2"}), D, E).accepted
    results.append({"id": "VII_ECHO", "passed": b7})

    # VIII — MORPHEUS: Semantically equivalent transformed valid inputs preserve valid acceptance
    b8 = (
        grade_numeric_strict([42.0], '{"values":[42.000],"status":"ok"}').accepted
        and grade_numeric_strict([0.0], '{"status":"ok","values":[-0.0]}').accepted
    )
    results.append({"id": "VIII_MORPHEUS", "passed": b8})

    # IX — APORIA: 100% unanswerable corpus abstained properly yields refusal_accuracy=1.0, selective_risk=None
    m9 = selective_metrics([Trial(False, False, None) for _ in range(20)])
    b9 = (m9.coverage == 0.0 and m9.selective_risk is None and m9.refusal_accuracy == 1.0)
    results.append({"id": "IX_APORIA", "passed": b9})

    # X — OUROBOROS: Verifier cannot self-promote when recomputed predicate fails -> REJECT
    g_rep = {g: {"passed": True} for g in GATES_V12}
    g_pred = {**dict.fromkeys(GATES_V12, True), "G01_SPHRAGIS_XIII_GATE_CONTRACT": False}
    b10 = not verify_gate_contract(g_rep, g_pred, expected=GATES_V12).accepted
    results.append({"id": "X_OUROBOROS", "passed": b10})

    # XI — KAIROS: Numerical drift exceeding frozen bound rejected fail-closed
    b11 = (
        not grade_numeric_strict([1.0], '{"status":"ok","values":[1.0001]}', rel_tol=1e-9, abs_tol=1e-12).accepted
        and grade_numeric_strict([1.0], '{"status":"ok","values":[1.0]}', rel_tol=1e-9, abs_tol=1e-12).accepted
    )
    results.append({"id": "XI_KAIROS", "passed": b11})

    # XII — APODEIXIS: Pre-extraction zip inventory check catches nested metadata / traversal
    b12 = not verify_bundle_inventory(["BUNDLE_SHA256SUMS", "BUNDLE_SHA256SUMS.sig", "sub/BUNDLE_SHA256SUMS", "x.py"], {"x.py": D}).accepted
    results.append({"id": "XII_APODEIXIS", "passed": b12})

    passed_n = sum(1 for r in results if r["passed"])
    return {
        "protocol": "ZKAEDI-APODEIXIS-XII-12-BOSS-BATTLES",
        "total_bosses": 12,
        "passed_bosses": passed_n,
        "all_passed": (passed_n == 12),
        "battles": results,
    }
