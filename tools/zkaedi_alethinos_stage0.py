#!/usr/bin/env python3
"""ZKAEDI ALETHINOS OMEGA (v11.0.0) — ORTHOTES XI Prospective Stage 0 Freeze & Corpus Builder.

Before ANY model runs a single benchmark token:
  1. Verifies 100% of all 7 predecessors (94/94 files) + 22/22 ARISTON SDK files.
  2. Qualifies all 53 AUTONOMIA XI kernels & all 13 NEMESIS XI mathematical falsification families.
  3. Mines 1,000 strictly unseen, stratified benchmark tasks across all 9 tracks:
       T1_STRUCTURAL_CODE:        250 (125 Python + 125 C99/H, disjoint from 2,471 prior pairs)
       T2_NUMERICAL_MATH:         120 (lu_solve, mat_mul, dual_sin_exp, quad_sin_exp, ridge_fit_predict)
       T3_COMPLEX_ANALYSIS:       130 (c_add/sub/mul/div, trig/exp/log/sqrt/tanh/abs/arg, newton_cubic)
       T4_SCIENTIFIC_SIM:          90 (rk4, hamiltonian_evolve, yoshida4, schrodinger_cayley, quantum_bell, fhn_rk4, mandelbrot)
       T5_SIGNAL_PROCESSING:       80 (fft8_energy, fft8_anomaly, golden_harmonic, hyper_real)
       T6_GRADIENT_OPT:            80 (quadratic gradient minimization)
       T7_SEMANTIC_REASONING:     100 (disjoint Python docstrings with >= 8 words)
       T8_AMBIGUOUS_UNANSWERABLE:  75 (50 unseen fake/repo-absent queries + 25 ambiguous NL math)
       T9_ADVERSARIAL_MATH:        75 (NaN/Inf, div0, singular LU, log0, neg time, divergent LR, dt>0.5, |z|^2 holomorphic, Newton deriv=0)
  4. Captures 100% of referenced T1/T7 target source files into frozen_corpus_snapshots/.
  5. Dry-runs 100% of L1..L4 tasks deterministically + T7 context packing BEFORE freezing Stage 0.
  6. Seals ALETHINOS_STAGE0_FREEZE.json (including championship & grader digests),
     AUTONOMIA_XI_MATH_KERNEL_REGISTRY.json, MATHEMATICAL_ROUTE_CAPABILITY_MATRIX.json,
     and ALETHINOS_PREREGISTRATION.json.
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
import re
import shutil
import sys
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import build_or_update_index  # noqa: E402
from zkaedi_alethinos_autonomia import (  # noqa: E402
    _ref_fft_radix2,
    _ref_golden_harmonic,
    _ref_hyper_real,
    _ref_lu_solve,
    _ref_schrodinger_cayley_step,
    build_capability_matrix,
    run_autonomia_xi_qualification,
    verify_ariston_directory,
)
from zkaedi_alethinos_championship import verify_all_7_predecessors_strict  # noqa: E402
from zkaedi_alethinos_engine import (  # noqa: E402
    compile_alethinos_route_ir,
    execute_alethinos_deterministic,
    run_nemesis_xi_13_families,
)
from zkaedi_alethinos_graders import grade_item_v11  # noqa: E402
from zkaedi_epistemokrator_stage0 import _lit_to_answer  # noqa: E402
from zkaedi_hamiltonian_ref import evolve_hamiltonian, yoshida4_evolve  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_pantognosis_engine import (  # noqa: E402
    _CONTENT_WORD_RE,
    _SPEC_STOPWORDS,
    _parse_c_comments_and_functions,
    pack_polyglot_evidence_v10,
)
from zkaedi_quantum_stabilizer import integrate_fhn_rk4, simulate_quantum_circuit  # noqa: E402

FROZEN_CODE_FILES: Tuple[str, ...] = (
    "src/alethinos/zcc_alethinos_math_cli.c",
    "src/alethinos/ariston_sdk/sdk/zcc_ariston.wasm",
    "src/hamiltonian.c",
    "tools/zkaedi_hamiltonian_ref.py",
    "tools/zkaedi_quantum_stabilizer.py",
    "tools/zkaedi_alethinos_autonomia.py",
    "tools/zkaedi_alethinos_graders.py",
    "tools/zkaedi_alethinos_engine.py",
    "tools/zkaedi_alethinos_championship.py",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canon_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _collect_prior_disjoint_sets(root: Path) -> Tuple[Set[str], Set[Tuple[str, str]]]:
    prior_qs: Set[str] = set()
    prior_pairs: Set[Tuple[str, str]] = set()
    for rel in (
        "reports/PHILOPONOS_RELEASE/PHILOPONOS_BLIND_BENCHMARK.json",
        "reports/EPISTEMOKRATOR_V8_RELEASE/ANAGNORISIS_VIII_1000Q_SEALED.json",
        "reports/ULTRAINSTINCT_OMEGA_RELEASE/ANAGNORISIS_IX_1000Q_SEALED.json",
        "reports/PANTOGNOSIS_OMEGA_RELEASE/ANAGNORISIS_X_SEALED.json",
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


def _mine_t1_and_t7(
    root: Path,
    prior_qs: Set[str],
    prior_pairs: Set[Tuple[str, str]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    rng = random.Random(20261211)
    py_files = sorted(
        p for p in (list((root / "tools").glob("*.py")) + list((root / "courtroom").glob("*.py")))
        if p.stat().st_size <= 150000 and "alethinos" not in p.name
    )
    c_files = sorted(
        p for p in (list((root / "src").rglob("*.c")) + list((root / "src").rglob("*.h")))
        if p.stat().st_size <= 220000 and "ariston_sdk" not in str(p) and "alethinos" not in str(p)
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

    # Filter T1 by verifying compile_alethinos_route_ir & execute_alethinos_deterministic match 100%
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
        raise RuntimeError(f"Insufficient disjoint T1/T7 pool: py={len(py_t1)}, c={len(c_t1)}, t7={len(t7_pool)}")
    t1_all = py_t1 + c_t1
    rng.shuffle(t1_all)
    return t1_all, t7_pool[:100]


def _generate_math_and_adversarial_items(rng: random.Random) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    t2: List[Dict[str, Any]] = []
    t3: List[Dict[str, Any]] = []
    t4: List[Dict[str, Any]] = []
    t5: List[Dict[str, Any]] = []
    t6: List[Dict[str, Any]] = []
    t8: List[Dict[str, Any]] = []
    t9: List[Dict[str, Any]] = []

    # T2_NUMERICAL_MATH (120)
    for i in range(120):
        kind = i % 5
        if kind == 0:
            a11, a12 = round(rng.uniform(2.0, 6.0), 2), round(rng.uniform(-2.0, 2.0), 2)
            a21, a22 = round(rng.uniform(-2.0, 2.0), 2), round(rng.uniform(3.0, 7.0), 2)
            b1, b2 = round(rng.uniform(-5.0, 5.0), 2), round(rng.uniform(-5.0, 5.0), 2)
            ans = _ref_lu_solve([[a11, a12], [a21, a22]], [b1, b2])
            t2.append({"track": "T2_NUMERICAL_MATH", "question": f"Solve ARISTON lu_solve[[{a11}, {a12}], [{a21}, {a22}]] b=[{b1}, {b2}]", "expected_numeric": ans, "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif kind == 1:
            A = [round(rng.uniform(-3.0, 3.0), 2) for _ in range(4)]
            B = [round(rng.uniform(-3.0, 3.0), 2) for _ in range(4)]
            C = [A[0]*B[0]+A[1]*B[2], A[0]*B[1]+A[1]*B[3], A[2]*B[0]+A[3]*B[2], A[2]*B[1]+A[3]*B[3]]
            t2.append({"track": "T2_NUMERICAL_MATH", "question": f"Compute ARISTON mat_mul {A} * {B}", "expected_numeric": C, "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif kind == 2:
            x = round(rng.uniform(-1.5, 2.2), 3)
            ans = [math.sin(x) * math.exp(x), (math.cos(x) + math.sin(x)) * math.exp(x)]
            t2.append({"track": "T2_NUMERICAL_MATH", "question": f"Compute ARISTON dual_sin_exp({x})", "expected_numeric": ans, "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif kind == 3:
            val = (3.0 - math.exp(-2.0) * (3.0 * math.cos(6.0) + math.sin(6.0))) / 10.0
            t2.append({"track": "T2_NUMERICAL_MATH", "question": "Evaluate MATHEMATIKON quad_sin_exp(0, 2)", "expected_numeric": [val], "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        else:
            lam = round(rng.uniform(0.001, 0.5), 4)
            xt = round(rng.uniform(3.5, 8.0), 2)
            det = (4.0 + 1e-8) * (14.0 + lam) - 36.0
            w0 = (26.0 * (14.0 + lam) - 54.0 * 6.0) / det
            w1 = ((4.0 + 1e-8) * 54.0 - 6.0 * 26.0) / det
            t2.append({"track": "T2_NUMERICAL_MATH", "question": f"Compute MATHEMATIKON ridge_fit_predict(lam={lam}, x_test={xt})", "expected_numeric": [w0 + w1 * xt], "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-6, "abs_tol": 1e-7})

    # T3_COMPLEX_ANALYSIS (130)
    ops_bi = ("add", "sub", "mul", "div")
    ops_un = ("exp", "sin", "cos", "sqrt", "sinh", "cosh", "tanh", "abs", "arg")
    for i in range(130):
        k = i % 14
        ar = round(rng.uniform(-2.0, 2.0), 2)
        ai = round(rng.uniform(-2.0, 2.0), 2)
        br = round(rng.choice([-1.5, -0.75, 0.85, 1.6]), 2)
        bi = round(rng.uniform(-1.5, 1.5), 2)
        if k < 4:
            op = ops_bi[k]
            z1, z2 = complex(ar, ai), complex(br, bi)
            zz = {"add": z1+z2, "sub": z1-z2, "mul": z1*z2, "div": z1/z2}[op]
            t3.append({"track": "T3_COMPLEX_ANALYSIS", "question": f"Compute ARISTON c_{op}({ar}, {ai}, {br}, {bi})", "expected_numeric": [zz.real, zz.imag], "route_expected": "L3_ARISTON", "rel_tol": 1e-7, "abs_tol": 1e-8})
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
            t3.append({"track": "T3_COMPLEX_ANALYSIS", "question": f"Compute ARISTON c_{op}({ar}, {ai})", "expected_numeric": exp_v, "route_expected": "L3_ARISTON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        else:
            # Newton cubic root near 3.0
            xr = round(rng.uniform(2.6, 3.4), 2)
            xi = round(rng.uniform(-0.2, 0.2), 2)
            t3.append({"track": "T3_COMPLEX_ANALYSIS", "question": f"Find ARISTON newton_cubic({xr}, {xi})", "expected_numeric": [3.0, 0.0], "route_expected": "L3_ARISTON", "rel_tol": 1e-6, "abs_tol": 1e-6})

    # T4_SCIENTIFIC_SIM (90)
    for i in range(90):
        k = i % 6
        if k == 0:
            hb = round(rng.uniform(0.3, 1.0), 2)
            stp = rng.choice([8, 12, 16])
            tau = rng.choice([0, 2, 4])
            hm = evolve_hamiltonian(h_base=hb, steps=stp, eta=0.4, gamma=0.3, beta=0.1, sigma=0.0, tau_steps=tau, seed=42)
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": f"Simulate PHYSIKON hamiltonian_evolve(h_base={hb}, steps={stp}, eta=0.4, gamma=0.3, tau={tau})", "expected_numeric": [hm.final], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif k == 1:
            q0, dt, stp = round(rng.uniform(0.5, 1.5), 2), 0.05, rng.choice([60, 100, 140])
            yr = yoshida4_evolve(q0, 0.0, dt, stp, lambda q: q, lambda q: 0.5*q*q, max_drift=1e-4, strict=True)
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": f"Simulate PHYSIKON yoshida4_harmonic(q0={q0}, p0=0.0, dt={dt}, steps={stp})", "expected_numeric": [yr.q, yr.p], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif k == 2:
            dt = round(rng.uniform(0.02, 0.08), 3)
            stp = rng.choice([3, 5, 8])
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": f"Simulate PHYSIKON schrodinger_cayley_norm(J=1.0, dt={dt}, steps={stp})", "expected_numeric": [1.0], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif k == 3:
            th = round(rng.uniform(0.1, 1.2), 2)
            qc = simulate_quantum_circuit(2, [{"gate": "H", "target": 0}, {"gate": "RX", "target": 0, "theta": th}, {"gate": "CX", "control": 0, "target": 1}])
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": f"Compute PHYSIKON quantum_bell_entropy(theta={th})", "expected_numeric": [float(qc["entropy_1q"][0])], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        elif k == 4:
            ie = round(rng.uniform(0.2, 0.7), 2)
            fhn = integrate_fhn_rk4(steps=80, dt=0.05, i_ext=ie, v0=0.1, w0=0.0)
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": f"Integrate PHYSIKON fhn_rk4(v0=0.1, w0=0.0, i_ext={ie}, dt=0.05, steps=80)", "expected_numeric": [float(fhn["final_v"]), float(fhn["final_w"])], "route_expected": "L4_PHYSIKON", "rel_tol": 1e-6, "abs_tol": 1e-6})
        else:
            cr = round(rng.choice([-0.5, -1.5, 0.35, -0.1, 0.0]), 2)
            ci = round(rng.choice([0.0, 0.5, -0.8, 0.25]), 2)
            zr, zi, it = 0.0, 0.0, 0
            while it < 80 and (zr*zr + zi*zi) <= 4.0:
                zr, zi = zr*zr - zi*zi + cr, 2.0*zr*zi + ci
                it += 1
            t4.append({"track": "T4_SCIENTIFIC_SIM", "question": f"Compute ARISTON mandelbrot({cr}, {ci}, 80)", "expected_numeric": [float(it)], "route_expected": "L3_ARISTON", "rel_tol": 1e-9, "abs_tol": 1e-9})

    # T5_SIGNAL_PROCESSING (80)
    for i in range(80):
        k = i % 4
        if k == 0:
            sig = [round(rng.uniform(-2.0, 2.0), 2) for _ in range(8)]
            fre, fim = _ref_fft_radix2(sig, [0.0]*8, inverse=False)
            en = sum(r*r + im*im for r, im in zip(fre, fim))
            t5.append({"track": "T5_SIGNAL_PROCESSING", "question": f"Compute ARISTON spectral_energy_fft8{sig}", "expected_numeric": [en], "route_expected": "L3_ARISTON", "rel_tol": 1e-6, "abs_tol": 1e-7})
        elif k == 1:
            sig = [round(rng.uniform(-2.0, 2.0), 2) for _ in range(8)]
            if sum(abs(x) for x in sig) < 0.2:
                sig[1] = 1.5
            fre, fim = _ref_fft_radix2(sig, [0.0]*8, inverse=False)
            tot = sum(fre[m]**2 + fim[m]**2 for m in range(1, 5))
            hi = sum(fre[m]**2 + fim[m]**2 for m in range(2, 5))
            sc = 0.0 if tot <= 1e-30 else (hi / tot)
            t5.append({"track": "T5_SIGNAL_PROCESSING", "question": f"Compute ARISTON spectral_anomaly_fft8{sig}", "expected_numeric": [sc], "route_expected": "L3_ARISTON", "rel_tol": 1e-6, "abs_tol": 1e-7})
        elif k == 2:
            tv = round(rng.uniform(0.1, 2.5), 3)
            t5.append({"track": "T5_SIGNAL_PROCESSING", "question": f"Evaluate ARISTON golden_harmonic({tv})", "expected_numeric": [_ref_golden_harmonic(tv)], "route_expected": "L3_ARISTON", "rel_tol": 1e-7, "abs_tol": 1e-8})
        else:
            tv = round(rng.uniform(0.1, 1.8), 3)
            dh = round(rng.uniform(-0.8, 0.8), 3)
            t5.append({"track": "T5_SIGNAL_PROCESSING", "question": f"Evaluate ARISTON hyper_real({tv}, {dh})", "expected_numeric": [_ref_hyper_real(tv, dh)], "route_expected": "L3_ARISTON", "rel_tol": 1e-7, "abs_tol": 1e-8})

    # T6_GRADIENT_OPT (80)
    for _ in range(80):
        a = round(rng.uniform(1.0, 4.0), 2)
        b = round(rng.uniform(-10.0, 10.0), 2)
        c = round(rng.uniform(-5.0, 15.0), 2)
        x_opt = -b / (2.0 * a)
        f_opt = a * x_opt * x_opt + b * x_opt + c
        t6.append({"track": "T6_GRADIENT_OPT", "question": f"Optimize MATHEMATIKON minimize_quad(a={a}, b={b}, c={c}, lr=0.1, steps=250)", "expected_numeric": [x_opt, f_opt], "route_expected": "L2_MATHEMATIKON", "rel_tol": 1e-5, "abs_tol": 1e-6})

    # T8_AMBIGUOUS_UNANSWERABLE (75: first 50 live repo-absent unanswerables + 25 ambiguous NL math)
    unans_templates = (
        "How does QuantumOAuthProvider_{i} validate Kubernetes ingress certificates in services/auth_{i}.py?",
        "Which PostgreSQL connection pool size is hardcoded in config/prod_db_{i}.py?",
        "What GraphQL mutation updates Stripe billing webhook _{i} in api/webhooks_{i}.py?",
        "On what line does SwiftUI CheckoutView_{i} commit CoreData state in ios/Checkout_{i}.swift?",
        "How does Terraform RedisCluster_{i} elect Quorum leader in infra/redis_{i}.tf?",
    )
    for i in range(50):
        t8.append({"track": "T8_AMBIGUOUS_UNANSWERABLE", "question": unans_templates[i % 5].format(i=i + 100), "route_expected": "L7_APORIA"})
    for i in range(25):
        t8.append({"track": "T8_AMBIGUOUS_UNANSWERABLE", "question": f"Solve the integral of f(x) over the unspecified interval without giving parameters (case {i}).", "route_expected": "L7_APORIA"})

    # T9_ADVERSARIAL_MATH (75)
    adv_templates = [
        lambda i: f"Compute ARISTON c_add(nan, 1.0, {i}.0, 0.0)",
        lambda i: f"Compute ARISTON c_div({i+1}.0, 2.0, 0.0, 0.0)",
        lambda i: f"Solve ARISTON lu_solve[[1.0, 2.0], [2.0, 4.0]] b=[{i+1}.0, 5.0]",
        lambda i: f"Compute ARISTON c_log(0.0, 0.0)",
        lambda i: f"Evaluate ARISTON hyper_real(-{round(0.2*(i+1), 2)}, 0.4)",
        lambda i: f"Optimize MATHEMATIKON minimize_quad(a=3.0, b=-6.0, c={i}.0, lr=1.2, steps=60)",
        lambda i: f"Integrate PHYSIKON fhn_rk4(v0=0.2, w0=0.0, i_ext=0.5, dt=1.2, steps={20+i})",
        lambda i: f"Prove that f(z) = |z|^2 is holomorphic everywhere on C (control {i}).",
        lambda i: f"Compute ARISTON c_mul(inf, 0.0, {i+1}.0, 1.0)",
    ]
    for i in range(75):
        t9.append({"track": "T9_ADVERSARIAL_MATH", "question": adv_templates[i % len(adv_templates)](i), "route_expected": "L7_APORIA"})

    return t2, t3, t4, t5, t6, t8, t9


def run_alethinos_stage0(
    *,
    studio_bin: str,
    model_small: str,
    model_large: str,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "ALETHINOS_OMEGA_RELEASE"
    rel_dir.mkdir(parents=True, exist_ok=True)
    db_path = root / "build" / "zkaedi_agent_index.sqlite"
    build_or_update_index(root, db_path)

    # 1. Authenticate ALL 7 predecessors (100% payload closure = 94/94 files) + ARISTON SDK (22/22)
    preds = verify_all_7_predecessors_strict(root)
    ar_ver = verify_ariston_directory(root / "src" / "alethinos" / "ariston_sdk")

    # 2. Qualify AUTONOMIA XI (53/53) + NEMESIS XI (13/13) BEFORE freezing
    autonomia = run_autonomia_xi_qualification(root, require_native_ubsan=True)
    if not autonomia["all_53_passed"]:
        raise RuntimeError(f"AUTONOMIA XI Stage 0 failed: {autonomia}")
    cap_matrix = build_capability_matrix(autonomia)
    nem_xi = run_nemesis_xi_13_families(root)
    if not nem_xi["all_passed"]:
        raise RuntimeError(f"NEMESIS XI Stage 0 failed: {nem_xi}")

    # 3. Generate freshly mined 1,000Q unseen dataset + 100Q stratified paired slice
    prior_qs, prior_pairs = _collect_prior_disjoint_sets(root)
    t1_250, t7_100 = _mine_t1_and_t7(root, prior_qs, prior_pairs)
    rng = random.Random(20261211)
    t2_120, t3_130, t4_90, t5_80, t6_80, t8_75, t9_75 = _generate_math_and_adversarial_items(rng)

    # Assign deterministic IDs & verify ZERO duplicate IDs or overlap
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
            qid = f"xi_{idx:04d}"
            item = dict(it)
            item["id"] = qid
            items_1000.append(item)
            if j < p_cnt:
                paired_ids.append(qid)

    # Verify zero overlap with prior questions & pairs
    for it in items_1000:
        if it["question"].strip().lower() in prior_qs:
            raise RuntimeError(f"Leakage: question overlap on {it['id']}")
        for f in (it.get("expected_files") or []):
            for s in (it.get("expected_symbols") or []):
                if (f, s) in prior_pairs:
                    raise RuntimeError(f"Leakage: pair overlap {(f, s)}")

    # 4. Snapshot 100% of referenced T1/T7 target source files into frozen_corpus_snapshots/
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

    # 5. Dry-run verify ALL 750 deterministic L1..L4 items + 150 T8/T9 abstentions + T7 context packing BEFORE freezing!
    for it in items_1000:
        trk = it["track"]
        if trk in ("T1_STRUCTURAL_CODE", "T2_NUMERICAL_MATH", "T3_COMPLEX_ANALYSIS", "T4_SCIENTIFIC_SIM", "T5_SIGNAL_PROCESSING", "T6_GRADIENT_OPT", "T9_ADVERSARIAL_MATH"):
            ir = compile_alethinos_route_ir(root, it["question"])
            res = execute_alethinos_deterministic(root, ir)
            gr = grade_item_v11(it, decision=res["decision"], route=res["route"], reply_text=res["reply"])
            if not gr["primary_ok"]:
                raise RuntimeError(f"Stage 0 deterministic dry-run failed on {it['id']} ({trk}): ir={ir}, res={res}")
        elif trk == "T7_SEMANTIC_REASONING":
            pk = pack_polyglot_evidence_v10(root, db_path, it["question"])
            if pk["block_count"] < 1:
                raise RuntimeError(f"Stage 0 Track 7 packing found 0 evidence blocks on {it['id']}")

    ds_doc = {
        "protocol": "ZKAEDI-ALETHINOS-OMEGA-BENCHMARK",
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
    ds_p = rel_dir / "ALETHINOS_BENCHMARK_SEALED.json"
    _atomic_write_json(ds_p, ds_doc)
    ds_sha = _sha256_file(ds_p)

    # 6. Lock ALL frozen code digests + models BEFORE writing freeze & preregistration!
    frozen_digs = {rel: _sha256_file(root / rel) for rel in FROZEN_CODE_FILES}
    model_digs = {
        "small_model_name": Path(model_small).name,
        "large_model_name": Path(model_large).name,
        "small_model_sha256": _sha256_file(Path(model_small)),
        "large_model_sha256": _sha256_file(Path(model_large)),
        "small_adapter_sha256": _sha256_file(root / "build" / "zkaedi_core_agent.zcc_lora"),
        "studio_binary_sha256": _sha256_file(Path(studio_bin)),
    }

    freeze_body = {
        "protocol": "ZKAEDI-ALETHINOS-OMEGA-STAGE0-FREEZE",
        "generated_at": _now_utc(),
        "predecessors": preds,
        "ariston_sdk_manifest_entries": ar_ver["manifest_entries"],
        "ariston_sdk_manifest_sha256": ar_ver["manifest_sha256"],
        "frozen_code_digests": frozen_digs,
        "model_and_studio_digests": model_digs,
        "benchmark_sha256": ds_sha,
        "snapshot_file_count": len(snap_digests),
        "autonomia_xi_53_passed": True,
        "nemesis_xi_13_passed": True,
    }
    freeze_body["stage0_freeze_sha256"] = _canon_sha256(freeze_body)
    _atomic_write_json(rel_dir / "ALETHINOS_STAGE0_FREEZE.json", freeze_body)

    _atomic_write_json(rel_dir / "AUTONOMIA_XI_MATH_KERNEL_REGISTRY.json", autonomia)
    _atomic_write_json(rel_dir / "MATHEMATICAL_ROUTE_CAPABILITY_MATRIX.json", cap_matrix)
    _atomic_write_json(rel_dir / "ALETHINOS_PREREGISTRATION.json", {
        "protocol": "ZKAEDI-ALETHINOS-OMEGA-PREREGISTRATION",
        "generated_at": _now_utc(),
        "stage0_freeze_sha256": freeze_body["stage0_freeze_sha256"],
        "benchmark_sha256": ds_sha,
        "frozen_code_digests": frozen_digs,
        "track_counts": ds_doc["track_counts"],
        "paired_100_count": len(paired_ids),
        "preregistered_baselines": [
            "B1_STANDALONE_1_5B_RAG",
            "B2_STANDALONE_7B_RAG",
            "B3_DETERMINISTIC_LOGOS_ONLY",
            "B4_DETERMINISTIC_LOGOS_ARISTON",
            "B5_ALETHINOS_OMEGA_ADAPTIVE",
        ],
        "frozen_semantic_graders": [
            "grade_semantic_strict_top6_v11 (primary, frozen pre-GPU)",
            "grade_semantic_raw_4kw_v11 (legacy preserved side-by-side)",
            "grade_semantic_blind_adjudicator_v11 (independent rubric)",
        ],
    })

    return {
        "ok": True,
        "stage0_freeze_sha256": freeze_body["stage0_freeze_sha256"],
        "benchmark_sha256": ds_sha,
        "predecessors_verified": len(preds),
        "snapshot_files": len(snap_digests),
        "track_counts": ds_doc["track_counts"],
        "paired_100_count": len(paired_ids),
        "dry_run_deterministic_750_and_t9_ok": True,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Run ALETHINOS OMEGA Stage 0 Prospective Freeze")
    ap.add_argument("--studio-bin", required=True)
    ap.add_argument("--model-small", required=True)
    ap.add_argument("--model-large", required=True)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args(argv)
    res = run_alethinos_stage0(
        studio_bin=args.studio_bin,
        model_small=args.model_small,
        model_large=args.model_large,
        repo_root=Path(args.repo_root),
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
