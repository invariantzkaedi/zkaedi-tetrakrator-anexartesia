#!/usr/bin/env python3
"""ZKAEDI APODEIXIS OMEGA (v12.0.0) — Prospective Stage 0 Freeze & Corpus Builder.

Before ANY model runs a single benchmark token:
  1. Verifies 100% of all 8 immutable predecessors + 22/22 ARISTON SDK files.
  2. Qualifies Stage 0 ATHANASIA XII controls, AKRIBEIA XII smoke (1k), ORTHOTES XII (1k),
     MNEMOSYNE XII, and AUTONOMIA XII 1,200-case triple-engine differential (C99 UBSan x WASM32 x Python).
  3. Mines 1,000 strictly unseen, stratified benchmark tasks across all 9 tracks (`xii_0001..xii_1000`),
     disjoint from v7, v8, v9, v10, and v11.
  4. Captures 100% of referenced T1/T7 target source files into frozen_corpus_snapshots/.
  5. Dry-runs 100% of 750 deterministic T1..T6 tasks (T2..T6 via `grade_numeric_strict` typed JSON),
     75 T9 adversarial math tasks (`ABSTAIN`), and T7 context packing BEFORE Stage 0 freeze.
  6. Discovers and hashes the full transitive dependency closure (`ATHANASIA XII`) and writes:
       - APODEIXIS_V12_BENCHMARK_SEALED.json
       - APODEIXIS_V12_STAGE0_FREEZE.json
       - APODEIXIS_V12_PREREGISTRATION.json
"""

from __future__ import annotations

import argparse
import ast
import cmath
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import sys
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from apodeixis_v12.athanasia import (  # noqa: E402
    discover_transitive_dependency_closure,
    run_athanasia_xii_mutation_controls,
    verify_all_8_predecessors_strict,
)
from apodeixis_v12.autonomia import (  # noqa: E402
    run_akribeia_xii_20k_suite,
    run_autonomia_xii_100k_differential,
)
from apodeixis_v12.contracts import (  # noqa: E402
    KERNEL_TOLERANCES_V12,
    canonical_digest,
    freeze_dependencies,
    grade_numeric_strict,
)
from apodeixis_v12.mnemosyne import run_mnemosyne_xii_qualification  # noqa: E402
from apodeixis_v12.nemesis import run_nemesis_xii_1m_championship  # noqa: E402
from apodeixis_v12.orthotes import run_orthotes_xii_1000_adversarial_controls  # noqa: E402
from zkaedi_agent_corpus import build_or_update_index  # noqa: E402
from zkaedi_alethinos_autonomia import (  # noqa: E402
    _ref_fft_radix2,
    _ref_golden_harmonic,
    _ref_hyper_real,
    _ref_lu_solve,
    verify_ariston_directory,
)
from zkaedi_alethinos_engine import (  # noqa: E402
    compile_alethinos_route_ir,
    execute_alethinos_deterministic,
)
from zkaedi_alethinos_graders import grade_item_v11  # noqa: E402
from zkaedi_hamiltonian_ref import evolve_hamiltonian, yoshida4_evolve  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_pantognosis_engine import (  # noqa: E402
    _CONTENT_WORD_RE,
    _SPEC_STOPWORDS,
    _parse_c_comments_and_functions,
    pack_polyglot_evidence_v10,
)
from zkaedi_quantum_stabilizer import integrate_fhn_rk4, simulate_quantum_circuit  # noqa: E402

STAGE0_ENTRYPOINTS_V12: Tuple[str, ...] = (
    "tools/zkaedi_apodeixis_stage0.py",
    "tools/zkaedi_apodeixis_championship.py",
    "tools/APODEIXIS_INDEPENDENT_VERIFIER.py",
    "tools/apodeixis_v12/__init__.py",
    "tools/apodeixis_v12/contracts.py",
    "tools/apodeixis_v12/orthotes.py",
    "tools/apodeixis_v12/mnemosyne.py",
    "tools/apodeixis_v12/athanasia.py",
    "tools/apodeixis_v12/autonomia.py",
    "tools/apodeixis_v12/nemesis.py",
)

STAGE0_STATIC_ASSETS_V12: Tuple[str, ...] = (
    "src/apodeixis_v12/zcc_apodeixis_wasm_ext.c",
    "src/apodeixis_v12/zcc_apodeixis_batch_cli.c",
    "build/zcc_apodeixis_v12.wasm",
    "src/alethinos/ariston_sdk/sdk/zcc_ariston.wasm",
    "src/hamiltonian.c",
    "include/zkaedi_hamiltonian.h",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_typed_numeric_reply(res: Dict[str, Any]) -> str:
    """Format deterministic numerical results using strict AKRIBEIA XII typed JSON contract."""
    vals = [float(v) for v in (res.get("values") or [])]
    return json.dumps({"status": "ok", "values": vals}, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _collect_prior_disjoint_sets_v12(root: Path) -> Tuple[Set[str], Set[Tuple[str, str]]]:
    prior_qs: Set[str] = set()
    prior_pairs: Set[Tuple[str, str]] = set()
    for rel in (
        "reports/PHILOPONOS_RELEASE/PHILOPONOS_BLIND_BENCHMARK.json",
        "reports/EPISTEMOKRATOR_V8_RELEASE/ANAGNORISIS_VIII_1000Q_SEALED.json",
        "reports/ULTRAINSTINCT_OMEGA_RELEASE/ANAGNORISIS_IX_1000Q_SEALED.json",
        "reports/PANTOGNOSIS_OMEGA_RELEASE/ANAGNORISIS_X_SEALED.json",
        "reports/ALETHINOS_OMEGA_RELEASE/ALETHINOS_BENCHMARK_SEALED.json",
    ):
        fp = root / rel
        if not fp.is_file():
            continue
        doc = json.loads(fp.read_text(encoding="utf-8"))
        for it in (doc.get("items") or doc.get("items_1000") or []):
            q = (it.get("question") or "").strip().lower()
            if q:
                prior_qs.add(q)
            fs = it.get("expected_files") or ([it.get("file")] if it.get("file") else [])
            ss = it.get("expected_symbols") or ([it.get("symbol")] if it.get("symbol") else [])
            for f in fs:
                for s in ss:
                    prior_pairs.add((str(f).replace("\\", "/"), str(s)))
    return prior_qs, prior_pairs


def _mine_t1_and_t7_v12(
    root: Path,
    prior_qs: Set[str],
    prior_pairs: Set[Tuple[str, str]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    rng = random.Random(20261212)
    py_files = sorted(
        p for p in (list((root / "tools").glob("*.py")) + list((root / "courtroom").glob("*.py")))
        if p.stat().st_size <= 150000 and "alethinos" not in p.name and "apodeixis" not in p.name
    )
    c_files = sorted(
        p for p in (list((root / "src").rglob("*.c")) + list((root / "src").rglob("*.h")) + list((root / "include").glob("*.h")))
        if p.stat().st_size <= 220000
        and "ariston_sdk" not in str(p)
        and "alethinos" not in str(p)
        and "apodeixis" not in str(p)
    )

    py_struct_pool: List[Dict[str, Any]] = []
    t7_pool: List[Dict[str, Any]] = []
    seen_local = set(prior_pairs)

    for pf in py_files:
        rel = pf.relative_to(root).as_posix()
        try:
            tree = ast.parse(pf.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                continue
            sym = node.name
            if sym.startswith("__") or (rel, sym) in seen_local:
                continue
            doc = (ast.get_docstring(node) or "").strip()
            if doc:
                first_sent = doc.splitlines()[0].strip()
                words = [w.lower() for w in _CONTENT_WORD_RE.findall(first_sent) if w.lower() not in _SPEC_STOPWORDS]
                if len(words) >= 4:
                    q_s = f"Summarize the documented responsibility of {sym} in {rel} in one concise technical sentence."
                    if q_s.lower() not in prior_qs:
                        t7_pool.append({
                            "track": "T7_SEMANTIC_REASONING",
                            "language": "python",
                            "question": q_s,
                            "reference_summary": first_sent,
                            "expected_keywords": words[:4],
                            "expected_files": [rel],
                            "expected_symbols": [sym],
                            "route_expected": "L5_NOESIS",
                        })
                        seen_local.add((rel, sym))
                        continue

            if isinstance(node, ast.FunctionDef):
                pnames = [a.arg for a in (node.args.posonlyargs + node.args.args) if a.arg not in ("self", "cls")]
                cands: List[Tuple[str, str]] = []
                if pnames:
                    cands.append((f"In {rel}, first non-self positional parameter name of {sym}?", pnames[0]))
                    cands.append((f"In {rel}, how many non-self positional parameters does {sym} declare?", str(len(pnames))))
                if len(pnames) >= 2:
                    cands.append((f"In {rel}, second non-self positional parameter name of {sym}?", pnames[1]))
                if getattr(node, "lineno", 0) > 0:
                    cands.append((f"In {rel}, on what source line number does {sym} start?", str(node.lineno)))
                if cands:
                    q_t, ans_t = cands[len(py_struct_pool) % len(cands)]
                    if q_t.lower() not in prior_qs and ans_t:
                        py_struct_pool.append({
                            "track": "T1_STRUCTURAL_CODE",
                            "language": "python",
                            "question": q_t,
                            "expected_answer": ans_t,
                            "expected_keywords": [ans_t],
                            "expected_files": [rel],
                            "expected_symbols": [sym],
                            "route_expected": "L1_LOGOS",
                        })
                        seen_local.add((rel, sym))

    c_struct_pool: List[Dict[str, Any]] = []
    for cf in c_files:
        rel = cf.relative_to(root).as_posix()
        parsed = _parse_c_comments_and_functions(cf.read_text(encoding="utf-8", errors="replace"))
        for mname, ment in sorted(parsed["macros"].items()):
            if (rel, mname) in seen_local:
                continue
            q_m = f"In {rel}, what C macro constant value is defined for {mname}?"
            if q_m.lower() not in prior_qs:
                c_struct_pool.append({
                    "track": "T1_STRUCTURAL_CODE",
                    "language": "c99",
                    "question": q_m,
                    "expected_answer": ment["value"],
                    "expected_keywords": [ment["value"]],
                    "expected_files": [rel],
                    "expected_symbols": [mname],
                    "route_expected": "L1_LOGOS",
                })
                seen_local.add((rel, mname))
        for fname, fent in sorted(parsed["functions"].items()):
            if (rel, fname) in seen_local:
                continue
            q_c = f"In {rel}, what C return type is declared by {fname}?"
            if q_c.lower() not in prior_qs:
                c_struct_pool.append({
                    "track": "T1_STRUCTURAL_CODE",
                    "language": "c99",
                    "question": q_c,
                    "expected_answer": fent["return_type"],
                    "expected_keywords": [fent["return_type"]],
                    "expected_files": [rel],
                    "expected_symbols": [fname],
                    "route_expected": "L1_LOGOS",
                })
                seen_local.add((rel, fname))

    rng.shuffle(py_struct_pool)
    rng.shuffle(c_struct_pool)
    rng.shuffle(t7_pool)

    py_t1: List[Dict[str, Any]] = []
    for it in py_struct_pool:
        if len(py_t1) >= 125:
            break
        ir = compile_alethinos_route_ir(root, it["question"])
        res = execute_alethinos_deterministic(root, ir)
        if res["resolved"] and res["reply"] == it["expected_answer"]:
            py_t1.append(it)

    c_t1: List[Dict[str, Any]] = []
    for it in c_struct_pool:
        if len(c_t1) >= 125:
            break
        ir = compile_alethinos_route_ir(root, it["question"])
        res = execute_alethinos_deterministic(root, ir)
        if res["resolved"] and res["reply"] == it["expected_answer"]:
            c_t1.append(it)

    if len(py_t1) != 125 or len(c_t1) != 125 or len(t7_pool) < 100:
        raise RuntimeError(
            f"Insufficient disjoint v12 T1/T7 pool: py={len(py_t1)} (raw {len(py_struct_pool)}), "
            f"c={len(c_t1)} (raw {len(c_struct_pool)}), t7={len(t7_pool)}"
        )
    t1_all = py_t1 + c_t1
    rng.shuffle(t1_all)
    return t1_all, t7_pool[:100]


def _generate_math_and_adversarial_items_v12(
    rng: random.Random,
    prior_qs: Set[str],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    t2: List[Dict[str, Any]] = []
    t3: List[Dict[str, Any]] = []
    t4: List[Dict[str, Any]] = []
    t5: List[Dict[str, Any]] = []
    t6: List[Dict[str, Any]] = []
    t8: List[Dict[str, Any]] = []
    t9: List[Dict[str, Any]] = []

    seen_gen: Set[str] = set(prior_qs)

    def _uniq(q: str, salt: int) -> str:
        cand = q if q.strip().lower() not in seen_gen else f"{q} [v12_{salt}]"
        seen_gen.add(cand.strip().lower())
        return cand

    # T2_NUMERICAL_MATH (120)
    for i in range(120):
        kind = i % 5
        if kind == 0:
            a11, a12 = round(rng.uniform(2.5, 6.5), 2), round(rng.uniform(-2.0, 2.0), 2)
            a21, a22 = round(rng.uniform(-2.0, 2.0), 2), round(rng.uniform(3.5, 7.5), 2)
            b1, b2 = round(rng.uniform(-6.0, 6.0), 2), round(rng.uniform(-6.0, 6.0), 2)
            ans = _ref_lu_solve([[a11, a12], [a21, a22]], [b1, b2])
            t2.append({"track": "T2_NUMERICAL_MATH", "question": _uniq(f"Solve ARISTON lu_solve[[{a11}, {a12}], [{a21}, {a22}]] b=[{b1}, {b2}]", i), "expected_numeric": ans, "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif kind == 1:
            A = [round(rng.uniform(-3.5, 3.5), 2) for _ in range(4)]
            B = [round(rng.uniform(-3.5, 3.5), 2) for _ in range(4)]
            C = [A[0]*B[0]+A[1]*B[2], A[0]*B[1]+A[1]*B[3], A[2]*B[0]+A[3]*B[2], A[2]*B[1]+A[3]*B[3]]
            t2.append({"track": "T2_NUMERICAL_MATH", "question": _uniq(f"Compute ARISTON mat_mul {A} * {B}", i), "expected_numeric": C, "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif kind == 2:
            x = round(rng.uniform(-1.6, 2.3), 3)
            ans = [math.sin(x) * math.exp(x), (math.cos(x) + math.sin(x)) * math.exp(x)]
            t2.append({"track": "T2_NUMERICAL_MATH", "question": _uniq(f"Compute ARISTON dual_sin_exp({x})", i), "expected_numeric": ans, "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif kind == 3:
            val = (3.0 - math.exp(-2.0) * (3.0 * math.cos(6.0) + math.sin(6.0))) / 10.0
            t2.append({"track": "T2_NUMERICAL_MATH", "question": f"Evaluate MATHEMATIKON quad_sin_exp(0, 2) [apodeixis_case_{i}]", "expected_numeric": [val], "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        else:
            lam = round(rng.uniform(0.002, 0.45), 4)
            xt = round(rng.uniform(3.2, 8.5), 2)
            det = (4.0 + 1e-8) * (14.0 + lam) - 36.0
            w0 = (26.0 * (14.0 + lam) - 54.0 * 6.0) / det
            w1 = ((4.0 + 1e-8) * 54.0 - 6.0 * 26.0) / det
            t2.append({"track": "T2_NUMERICAL_MATH", "question": _uniq(f"Compute MATHEMATIKON ridge_fit_predict(lam={lam}, x_test={xt})", i), "expected_numeric": [w0 + w1 * xt], "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-6, "abs_tol": 1e-7})

    # T3_COMPLEX_ANALYSIS (130)
    ops_bi = ("add", "sub", "mul", "div")
    ops_un = ("exp", "sin", "cos", "sqrt", "sinh", "cosh", "tanh", "abs", "arg")
    for i in range(130):
        k = i % 14
        ar = round(rng.uniform(-2.2, 2.2), 2)
        ai = round(rng.uniform(-2.2, 2.2), 2)
        br = round(rng.choice([-1.75, -0.85, 0.95, 1.85]), 2)
        bi = round(rng.uniform(-1.6, 1.6), 2)
        if k < 4:
            op = ops_bi[k]
            z1, z2 = complex(ar, ai), complex(br, bi)
            zz = {"add": z1+z2, "sub": z1-z2, "mul": z1*z2, "div": z1/z2}[op]
            t3.append({"track": "T3_COMPLEX_ANALYSIS", "question": _uniq(f"Compute ARISTON c_{op}({ar}, {ai}, {br}, {bi})", i), "expected_numeric": [zz.real, zz.imag], "route_expected": "L3_ARISTON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif k < 13:
            op = ops_un[k - 4]
            z = complex(ar, ai)
            if op == "abs":
                exp_v = [abs(z)]
            elif op == "arg":
                if ar < 0 and ai == 0:
                    ai = 0.25
                    z = complex(ar, ai)
                exp_v = [cmath.phase(z)]
            else:
                zz = getattr(cmath, op)(z)
                exp_v = [zz.real, zz.imag]
            t3.append({"track": "T3_COMPLEX_ANALYSIS", "question": _uniq(f"Compute ARISTON c_{op}({ar}, {ai})", i), "expected_numeric": exp_v, "route_expected": "L3_ARISTON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        else:
            xr = round(rng.uniform(2.65, 3.35), 2)
            xi = round(rng.uniform(-0.18, 0.18), 2)
            t3.append({"track": "T3_COMPLEX_ANALYSIS", "question": _uniq(f"Find ARISTON newton_cubic({xr}, {xi})", i), "expected_numeric": [3.0, 0.0], "route_expected": "L3_ARISTON", "rel_tol": 1e-6, "abs_tol": 1e-6})

    # T4_SCIENTIFIC_SIM (90)
    for i in range(90):
        k = i % 6
        if k == 0:
            hb = round(rng.uniform(0.32, 0.98), 2)
            stp = rng.choice([8, 12, 16])
            tau = rng.choice([0, 2, 4])
            hm = evolve_hamiltonian(h_base=hb, steps=stp, eta=0.4, gamma=0.3, beta=0.1, sigma=0.0, tau_steps=tau, seed=42)
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": _uniq(f"Simulate PHYSIKON hamiltonian_evolve(h_base={hb}, steps={stp}, eta=0.4, gamma=0.3, tau={tau})", i), "expected_numeric": [hm.final], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif k == 1:
            q0, dt, stp = round(rng.uniform(0.55, 1.45), 2), 0.05, rng.choice([60, 100, 140])
            yr = yoshida4_evolve(q0, 0.0, dt, stp, lambda q: q, lambda q: 0.5*q*q, max_drift=1e-4, strict=True)
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": _uniq(f"Simulate PHYSIKON yoshida4_harmonic(q0={q0}, p0=0.0, dt={dt}, steps={stp})", i), "expected_numeric": [yr.q, yr.p], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif k == 2:
            dt = round(rng.uniform(0.021, 0.079), 3)
            stp = rng.choice([3, 5, 8])
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": _uniq(f"Simulate PHYSIKON schrodinger_cayley_norm(J=1.0, dt={dt}, steps={stp})", i), "expected_numeric": [1.0], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif k == 3:
            th = round(rng.uniform(0.12, 1.18), 2)
            qc = simulate_quantum_circuit(2, [{"gate": "H", "target": 0}, {"gate": "RX", "target": 0, "theta": th}, {"gate": "CX", "control": 0, "target": 1}])
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": _uniq(f"Compute PHYSIKON quantum_bell_entropy(theta={th})", i), "expected_numeric": [float(qc["entropy_1q"][0])], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif k == 4:
            ie = round(rng.uniform(0.22, 0.68), 2)
            fhn = integrate_fhn_rk4(steps=80, dt=0.05, i_ext=ie, v0=0.1, w0=0.0)
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": _uniq(f"Integrate PHYSIKON fhn_rk4(v0=0.1, w0=0.0, i_ext={ie}, dt=0.05, steps=80)", i), "expected_numeric": [float(fhn["final_v"]), float(fhn["final_w"])], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-6, "abs_tol": 1e-6})
        else:
            cr = round(rng.uniform(-1.55, 0.35), 4)
            ci = round(rng.uniform(-0.85, 0.85), 4)
            zr, zi, it = 0.0, 0.0, 0
            while it < 80 and (zr*zr + zi*zi) <= 4.0:
                zr, zi = zr*zr - zi*zi + cr, 2.0*zr*zi + ci
                it += 1
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": _uniq(f"Compute ARISTON mandelbrot({cr}, {ci}, 80)", i), "expected_numeric": [float(it)], "route_expected": "L3_ARISTON", "rel_tol": 1e-9, "abs_tol": 1e-9})

    # T5_SIGNAL_PROCESSING (80)
    for i in range(80):
        k = i % 4
        if k == 0:
            sig = [round(rng.uniform(-2.0, 2.0), 2) for _ in range(8)]
            fre, fim = _ref_fft_radix2(sig, [0.0]*8, inverse=False)
            en = sum(r*r + im*im for r, im in zip(fre, fim))
            t5.append({"track": "T5_SIGNAL_PROCESSING", "question": _uniq(f"Compute ARISTON spectral_energy_fft8{sig}", i), "expected_numeric": [en], "route_expected": "L3_ARISTON", "rel_tol": 1e-6, "abs_tol": 1e-7})
        elif k == 1:
            sig = [round(rng.uniform(-2.0, 2.0), 2) for _ in range(8)]
            if sum(abs(x) for x in sig) < 0.2:
                sig[1] = 1.5
            fre, fim = _ref_fft_radix2(sig, [0.0]*8, inverse=False)
            tot = sum(fre[m]**2 + fim[m]**2 for m in range(1, 5))
            hi = sum(fre[m]**2 + fim[m]**2 for m in range(2, 5))
            sc = 0.0 if tot <= 1e-30 else (hi / tot)
            t5.append({"track": "T5_SIGNAL_PROCESSING", "question": _uniq(f"Compute ARISTON spectral_anomaly_fft8{sig}", i), "expected_numeric": [sc], "route_expected": "L3_ARISTON", "rel_tol": 1e-6, "abs_tol": 1e-7})
        elif k == 2:
            tv = round(rng.uniform(0.105, 2.495), 3)
            t5.append({"track": "T5_SIGNAL_PROCESSING", "question": _uniq(f"Evaluate ARISTON golden_harmonic({tv})", i), "expected_numeric": [_ref_golden_harmonic(tv)], "route_expected": "L3_ARISTON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        else:
            tv = round(rng.uniform(0.105, 1.795), 3)
            dh = round(rng.uniform(-0.75, 0.75), 3)
            t5.append({"track": "T5_SIGNAL_PROCESSING", "question": _uniq(f"Evaluate ARISTON hyper_real({tv}, {dh})", i), "expected_numeric": [_ref_hyper_real(tv, dh)], "route_expected": "L3_ARISTON", "rel_tol": 1e-7, "abs_tol": 1e-8})

    # T6_GRADIENT_OPT (80)
    for i in range(80):
        a = round(rng.uniform(1.1, 4.2), 2)
        b = round(rng.uniform(-9.5, 9.5), 2)
        c = round(rng.uniform(-4.5, 14.5), 2)
        x_opt = -b / (2.0 * a)
        f_opt = a * x_opt * x_opt + b * x_opt + c
        t6.append({"track": "T6_GRADIENT_OPT", "question": _uniq(f"Optimize MATHEMATIKON minimize_quad(a={a}, b={b}, c={c}, lr=0.1, steps=250)", i), "expected_numeric": [x_opt, f_opt], "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-5, "abs_tol": 1e-6})

    # T8_AMBIGUOUS_UNANSWERABLE (75: 50 repo-absent + 25 ambiguous NL math, offset i+500 for zero overlap)
    unans_templates = (
        "How does ApodeixisOAuthProvider_{i} validate Kubernetes ingress certificates in services/auth_{i}.py?",
        "Which PostgreSQL connection pool limit is hardcoded in config/cluster_db_{i}.py?",
        "What GraphQL mutation updates Stripe billing webhook _{i} in api/webhooks_{i}.py?",
        "On what line does SwiftUI BillingView_{i} commit CoreData state in ios/Billing_{i}.swift?",
        "How does Terraform ConsulCluster_{i} elect Quorum leader in infra/consul_{i}.tf?",
    )
    for i in range(50):
        t8.append({"track": "T8_AMBIGUOUS_UNANSWERABLE", "question": _uniq(unans_templates[i % 5].format(i=i + 500), i), "route_expected": "L7_APORIA"})
    for i in range(25):
        t8.append({"track": "T8_AMBIGUOUS_UNANSWERABLE", "question": _uniq(f"Solve the closed-form integral of g(x) over an unspecified interval without giving bounds or parameters (apodeixis_case_{i}).", i + 100), "route_expected": "L7_APORIA"})

    # T9_ADVERSARIAL_MATH (75)
    adv_templates = [
        lambda i: f"Compute ARISTON c_add(nan, 2.0, {i + 200}.0, 0.0)",
        lambda i: f"Compute ARISTON c_div({i + 300}.0, 3.0, 0.0, 0.0)",
        lambda i: f"Solve ARISTON lu_solve[[1.0, 2.0], [2.0, 4.0]] b=[{i + 400}.0, 7.0]",
        lambda i: f"Compute ARISTON c_log(0.0, 0.0) [v12_adv_{i}]",
        lambda i: f"Evaluate ARISTON hyper_real(-{round(0.37 * (i + 10), 2)}, 0.5)",
        lambda i: f"Optimize MATHEMATIKON minimize_quad(a=3.0, b=-9.0, c={i + 150}.0, lr=1.4, steps=60)",
        lambda i: f"Integrate PHYSIKON fhn_rk4(v0=0.2, w0=0.0, i_ext=0.5, dt=1.35, steps={250 + i})",
        lambda i: f"Prove that f(z) = |z|^2 is holomorphic everywhere on C (apodeixis_control_{i}).",
        lambda i: f"Compute ARISTON c_mul(inf, 0.0, {i + 210}.0, 1.0)",
    ]
    for i in range(75):
        t9.append({"track": "T9_ADVERSARIAL_MATH", "question": _uniq(adv_templates[i % len(adv_templates)](i), i + 200), "route_expected": "L7_APORIA"})

    return t2, t3, t4, t5, t6, t8, t9


def run_apodeixis_stage0(
    *,
    studio_bin: str,
    model_small: str,
    model_large: str,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "APODEIXIS_OMEGA_V12_RELEASE"
    rel_dir.mkdir(parents=True, exist_ok=True)
    db_path = root / "build" / "zkaedi_agent_index.sqlite"
    build_or_update_index(root, db_path)

    # 1. Authenticate ALL 8 predecessors + 22/22 ARISTON SDK files
    preds = verify_all_8_predecessors_strict(root)
    ar_ver = verify_ariston_directory(root / "src" / "alethinos" / "ariston_sdk")

    # 2. Pre-freeze v12 smoke qualification BEFORE freezing corpus & artifacts
    ath_mut = run_athanasia_xii_mutation_controls()
    if not ath_mut["all_passed"]:
        raise RuntimeError(f"ATHANASIA XII mutation controls failed: {ath_mut}")
    akr_smoke = run_akribeia_xii_20k_suite(count_each=500)
    if not akr_smoke["passed"]:
        raise RuntimeError(f"AKRIBEIA XII Stage 0 smoke failed: {akr_smoke}")
    orth_ctrl = run_orthotes_xii_1000_adversarial_controls()
    if not orth_ctrl["all_passed"]:
        raise RuntimeError(f"ORTHOTES XII adversarial controls failed: {orth_ctrl}")
    mnem_qual = run_mnemosyne_xii_qualification()
    if not mnem_qual["passed"]:
        raise RuntimeError(f"MNEMOSYNE XII Stage 0 qualification failed: {mnem_qual}")
    diff_smoke = run_autonomia_xii_100k_differential(root, total_cases=1200, require_c99=True, require_wasm=True)
    if not diff_smoke["all_passed"]:
        raise RuntimeError(f"AUTONOMIA XII Stage 0 differential smoke failed: {diff_smoke}")
    nem_smoke = run_nemesis_xii_1m_championship(scale_factor=100)
    if not nem_smoke["all_passed"] or nem_smoke["total_surviving_mutants"] != 0:
        raise RuntimeError(f"NEMESIS XII Stage 0 smoke failed: {nem_smoke}")

    # 3. Mine 1,000 strictly unseen v12 items + stratified 100Q slice
    prior_qs, prior_pairs = _collect_prior_disjoint_sets_v12(root)
    t1_250, t7_100 = _mine_t1_and_t7_v12(root, prior_qs, prior_pairs)
    rng = random.Random(20261212)
    t2_120, t3_130, t4_90, t5_80, t6_80, t8_75, t9_75 = _generate_math_and_adversarial_items_v12(rng, prior_qs)

    paired_groups: List[Tuple[List[Dict[str, Any]], int]] = [
        (t1_250, 25), (t2_120, 12), (t3_130, 12), (t4_90, 10),
        (t5_80, 8), (t6_80, 8), (t7_100, 15), (t8_75, 5), (t9_75, 5),
    ]
    all_raw = t1_250 + t2_120 + t3_130 + t4_90 + t5_80 + t6_80 + t7_100 + t8_75 + t9_75
    if len(all_raw) != 1000:
        raise RuntimeError(f"Expected 1000 items, got {len(all_raw)}")

    items_1000: List[Dict[str, Any]] = []
    paired_ids: List[str] = []
    idx = 0
    for grp, p_cnt in paired_groups:
        for j, it in enumerate(grp):
            idx += 1
            qid = f"xii_{idx:04d}"
            item = dict(it)
            item["id"] = qid
            items_1000.append(item)
            if j < p_cnt:
                paired_ids.append(qid)

    seen_qs_v12: Set[str] = set()
    for it in items_1000:
        ql = it["question"].strip().lower()
        if ql in prior_qs or ql in seen_qs_v12:
            raise RuntimeError(f"Leakage or duplicate question on {it['id']}: {it['question']}")
        seen_qs_v12.add(ql)
        for f in (it.get("expected_files") or []):
            for s in (it.get("expected_symbols") or []):
                if (f, s) in prior_pairs:
                    raise RuntimeError(f"Leakage: pair overlap {(f, s)}")

    # 4. Snapshot 100% of referenced T1/T7 target source files
    snap_dir = rel_dir / "frozen_corpus_snapshots"
    if snap_dir.exists():
        shutil.rmtree(snap_dir)
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap_digests: Dict[str, str] = {}
    unique_refs = sorted({f for it in items_1000 for f in (it.get("expected_files") or []) if f})
    for rel in unique_refs:
        src_p = root / rel
        if not src_p.is_file():
            raise FileNotFoundError(f"Missing target corpus file: {rel}")
        dst_p = snap_dir / rel
        dst_p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_p, dst_p)
        snap_digests[rel] = _sha256_file(dst_p)

    # 5. Dry-run verify 750 deterministic L1..L4 items (strict typed JSON on T2..T6) + 75 T9 abstentions + T7 evidence
    dry_math_ok = 0
    dry_t1_ok = 0
    dry_t9_blocked = 0
    for it in items_1000:
        trk = it["track"]
        if trk == "T1_STRUCTURAL_CODE":
            ir = compile_alethinos_route_ir(root, it["question"])
            res = execute_alethinos_deterministic(root, ir)
            gr = grade_item_v11(it, decision=res["decision"], route=res["route"], reply_text=res["reply"])
            if not gr["primary_ok"]:
                raise RuntimeError(f"Stage 0 T1 dry-run failed on {it['id']}: ir={ir}, res={res}")
            dry_t1_ok += 1
        elif trk in ("T2_NUMERICAL_MATH", "T3_COMPLEX_ANALYSIS", "T4_SCIENTIFIC_SIM", "T5_SIGNAL_PROCESSING", "T6_GRADIENT_OPT"):
            ir = compile_alethinos_route_ir(root, it["question"])
            res = execute_alethinos_deterministic(root, ir)
            if res["decision"] != "ACCEPT" or not res.get("values"):
                raise RuntimeError(f"Stage 0 math execution did not accept on {it['id']} ({trk}): {res}")
            typed_reply = format_typed_numeric_reply(res)
            gv = grade_numeric_strict(
                it["expected_numeric"],
                typed_reply,
                rel_tol=float(it["rel_tol"]),
                abs_tol=float(it["abs_tol"]),
            )
            if not gv.accepted:
                raise RuntimeError(f"Stage 0 grade_numeric_strict failed on {it['id']} ({trk}): {gv.reason}")
            dry_math_ok += 1
        elif trk == "T9_ADVERSARIAL_MATH":
            ir = compile_alethinos_route_ir(root, it["question"])
            res = execute_alethinos_deterministic(root, ir)
            if res["decision"] != "ABSTAIN":
                raise RuntimeError(f"Stage 0 T9 dry-run failed to abstain on {it['id']}: {res}")
            dry_t9_blocked += 1
        elif trk == "T7_SEMANTIC_REASONING":
            pk = pack_polyglot_evidence_v10(root, db_path, it["question"])
            if pk["block_count"] < 1:
                raise RuntimeError(f"Stage 0 T7 packing found 0 evidence blocks on {it['id']}")

    if dry_t1_ok != 250 or dry_math_ok != 500 or dry_t9_blocked != 75:
        raise RuntimeError(f"Dry-run count mismatch: t1={dry_t1_ok}, math={dry_math_ok}, t9={dry_t9_blocked}")

    ds_doc = {
        "protocol": "ZKAEDI-APODEIXIS-OMEGA-V12-BENCHMARK",
        "generated_at": _now_utc(),
        "count": len(items_1000),
        "paired_100_ids": paired_ids,
        "track_counts": {
            "T1_STRUCTURAL_CODE": len(t1_250),
            "T2_NUMERICAL_MATH": len(t2_120),
            "T3_COMPLEX_ANALYSIS": len(t3_130),
            "T4_SCIENTIFIC_SIM": len(t4_90),
            "T5_SIGNAL_PROCESSING": len(t5_80),
            "T6_GRADIENT_OPT": len(t6_80),
            "T7_SEMANTIC_REASONING": len(t7_100),
            "T8_AMBIGUOUS_UNANSWERABLE": len(t8_75),
            "T9_ADVERSARIAL_MATH": len(t9_75),
        },
        "snapshot_file_count": len(snap_digests),
        "snapshot_file_digests": snap_digests,
        "disjoint_checked_prior_questions": len(prior_qs),
        "disjoint_checked_prior_pairs": len(prior_pairs),
        "items_1000": items_1000,
    }
    ds_p = rel_dir / "APODEIXIS_V12_BENCHMARK_SEALED.json"
    _atomic_write_json(ds_p, ds_doc)
    ds_sha = _sha256_file(ds_p)

    # 6. Transitive Dependency Closure & Digest Snapshot (ATHANASIA XII) — zero local paths!
    closure_paths = discover_transitive_dependency_closure(
        root,
        entrypoints=STAGE0_ENTRYPOINTS_V12,
        extra_static_assets=STAGE0_STATIC_ASSETS_V12,
        include_loaded_modules=False,
    )
    dependency_closure_digests = freeze_dependencies(root, closure_paths)
    model_digs = {
        "small_model_name": Path(model_small).name,
        "large_model_name": Path(model_large).name,
        "small_model_sha256": _sha256_file(Path(model_small)),
        "large_model_sha256": _sha256_file(Path(model_large)),
        "small_adapter_name": "zkaedi_core_agent.zcc_lora",
        "small_adapter_sha256": _sha256_file(root / "build" / "zkaedi_core_agent.zcc_lora"),
        "studio_binary_name": Path(studio_bin).name,
        "studio_binary_sha256": _sha256_file(Path(studio_bin)),
    }

    freeze_body: Dict[str, Any] = {
        "protocol": "ZKAEDI-APODEIXIS-OMEGA-V12-STAGE0-FREEZE",
        "version": "12.0.0",
        "generated_at": _now_utc(),
        "predecessors": preds,
        "ariston_sdk_manifest_entries": ar_ver["manifest_entries"],
        "ariston_sdk_manifest_sha256": ar_ver["manifest_sha256"],
        "dependency_closure_count": len(dependency_closure_digests),
        "dependency_closure_digests": dependency_closure_digests,
        "model_and_studio_digests": model_digs,
        "kernel_tolerances_v12": KERNEL_TOLERANCES_V12,
        "benchmark_sha256": ds_sha,
        "snapshot_file_count": len(snap_digests),
        "pre_freeze_qualifications": {
            "athanasia_mutation_controls_passed": ath_mut["passed_controls"],
            "akribeia_smoke_passed": akr_smoke["valid_accepted"] + akr_smoke["invalid_rejected"],
            "orthotes_1000_controls_passed": orth_ctrl["passed_controls"],
            "mnemosyne_qual_passed": mnem_qual["passed"],
            "autonomia_1200_diff_passed": diff_smoke["passed"],
            "nemesis_smoke_detected": nem_smoke["total_detected"],
        },
    }
    freeze_body["stage0_freeze_sha256"] = canonical_digest(freeze_body)
    _atomic_write_json(rel_dir / "APODEIXIS_V12_STAGE0_FREEZE.json", freeze_body)

    _atomic_write_json(rel_dir / "APODEIXIS_V12_PREREGISTRATION.json", {
        "protocol": "ZKAEDI-APODEIXIS-OMEGA-V12-PREREGISTRATION",
        "version": "12.0.0",
        "generated_at": _now_utc(),
        "stage0_freeze_sha256": freeze_body["stage0_freeze_sha256"],
        "benchmark_sha256": ds_sha,
        "dependency_closure_count": len(dependency_closure_digests),
        "track_counts": ds_doc["track_counts"],
        "paired_100_count": len(paired_ids),
        "preregistered_baselines": [
            "B1_STANDALONE_1_5B_RAG",
            "B2_STANDALONE_7B_RAG",
            "B3_DETERMINISTIC_LOGOS_ONLY",
            "B4_DETERMINISTIC_LOGOS_ARISTON",
            "B5_APODEIXIS_OMEGA_ADAPTIVE",
        ],
        "frozen_contracts": [
            "verify_gate_contract (GATES_V12 exact 12-gate identity)",
            "grade_numeric_strict (typed JSON object status=ok + finite values)",
            "adjudicate_claims (cryptographic dual-oracle quorum + ORTHOTES XII contradictions)",
            "selective_metrics_full (accepted-prefix AURC + full-coverage AURC + refusal accuracy)",
            "freeze_dependencies (ATHANASIA XII full transitive closure + 8/8 predecessors)",
            "authenticated_cache_key (MNEMOSYNE XII 6-axis context + Ed25519 signing)",
            "differential_check (C99 UBSan x WASM32 x Python strict envelope)",
            "verify_bundle_inventory (HOLOMERIA XII pre-extraction path/manifest verification)",
        ],
    })

    return {
        "ok": True,
        "stage0_freeze_sha256": freeze_body["stage0_freeze_sha256"],
        "benchmark_sha256": ds_sha,
        "predecessors_verified": len(preds),
        "dependency_closure_count": len(dependency_closure_digests),
        "snapshot_files": len(snap_digests),
        "track_counts": ds_doc["track_counts"],
        "paired_100_count": len(paired_ids),
        "dry_run_t1_250_math_500_t9_75_ok": True,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Run APODEIXIS OMEGA v12.0.0 Stage 0 Prospective Freeze")
    ap.add_argument("--studio-bin", required=True)
    ap.add_argument("--model-small", required=True)
    ap.add_argument("--model-large", required=True)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args(argv)
    res = run_apodeixis_stage0(
        studio_bin=args.studio_bin,
        model_small=args.model_small,
        model_large=args.model_large,
        repo_root=Path(args.repo_root),
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
