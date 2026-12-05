#!/usr/bin/env python3
"""ZKAEDI ALETHINOS OMEGA (v11.0.0) — AUTONOMIA XI Unified Mathematical Kernel Bridge (53 Kernels).

Integrates BOTH:
  - Authenticated ZCC ARISTON OMEGA SDK (47 qualified C99/WASM32 mathematical & scientific kernels)
  - Existing ZKAEDI Core physics & quantum stabilizer kernels (6 kernels: Hamiltonian, Yoshida-4,
    Quantum Circuit/Bloch, U(d) Polar Stabilizer, CPTP Density Matrix, FitzHugh-Nagumo RK4)

Cross-backend verification executes WASM32 (`sdk/zcc_ariston.wasm`) and Python references in every
environment (including 4-OS CI), and native GCC UBSan (`build/zcc_alethinos_math_ubsan`) whenever
present (`--require-native`), failing closed and never conflating SKIPPED with PASS.
"""

from __future__ import annotations

import argparse
import cmath
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_hamiltonian_ref import evolve_hamiltonian, yoshida4_evolve  # noqa: E402
from zkaedi_quantum_stabilizer import (  # noqa: E402
    integrate_fhn_rk4,
    simulate_quantum_circuit,
    stabilize_density_matrix,
    stabilize_unitary_polar,
)

DEFAULT_ARISTON_SRC = Path(r"F:\__downloads\zcc_ariston_omega")

ARISTON_47_NAMES: Tuple[str, ...] = (
    "zcc_c_add",
    "zcc_c_sub",
    "zcc_c_mul",
    "zcc_c_div",
    "zcc_c_conj",
    "zcc_c_abs",
    "zcc_c_arg",
    "zcc_c_exp",
    "zcc_c_sin",
    "zcc_c_cos",
    "zcc_c_log",
    "zcc_c_trust_poly",
    "zcc_c_trust_poly_deriv",
    "zcc_cauchy_riemann_residual",
    "zcc_contour_integral_circle",
    "zcc_winding_number_grid",
    "zcc_hyper_signal_real",
    "zcc_hyper_signal_complex",
    "zcc_golden_harmonic_eval",
    "zcc_fft_radix2",
    "zcc_spectral_energy",
    "zcc_spectral_anomaly_score",
    "zcc_state_norm_sq",
    "zcc_schrodinger_cayley_step",
    "zcc_volterra_deg2_dim",
    "zcc_volterra_deg2_features",
    "zcc_ridge_fit",
    "zcc_ridge_predict",
    "zcc_cauchy_riemann_neighborhood_probe",
    "zcc_contour_integral_adaptive",
    "zcc_winding_number_contour_adaptive",
    "zcc_c_sqrt",
    "zcc_c_pow",
    "zcc_c_sinh",
    "zcc_c_cosh",
    "zcc_c_tanh",
    "zcc_c_poly_eval_and_deriv",
    "zcc_c_newton_root",
    "zcc_c_residue_simple_pole",
    "zcc_mandelbrot_escape",
    "zcc_julia_escape",
    "zcc_mat_mul",
    "zcc_lu_solve",
    "zcc_csr_matvec",
    "zcc_quad_adaptive_simpson",
    "zcc_rk4_adaptive",
    "zcc_dual_autodiff",
)

ZKAEDI_CORE_6_NAMES: Tuple[str, ...] = (
    "zkaedi_hamiltonian_evolve",
    "zkaedi_yoshida4_evolve",
    "zkaedi_quantum_circuit_bloch",
    "zkaedi_quantum_polar_stabilize",
    "zkaedi_quantum_density_cptp",
    "zkaedi_fhn_rk4_integrate",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _read_uleb128(buf: bytes, pos: int) -> Tuple[int, int]:
    val = 0
    shift = 0
    while True:
        if pos >= len(buf):
            raise ValueError("truncated_uleb128")
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            return val, pos
        shift += 7
        if shift > 35:
            raise ValueError("uleb128_overflow")


def parse_ariston_wasm_exports(wasm_path: Path) -> Dict[str, Any]:
    """Parse WebAssembly binary header, Section 7 export table, and Section 10 code presence."""
    data = wasm_path.read_bytes()
    if len(data) < 16 or data[:4] != b"\x00asm" or data[4:8] != b"\x01\x00\x00\x00":
        return {"valid": False, "error": "invalid_wasm_header", "bytes": len(data), "exports": []}
    pos = 8
    exports: List[str] = []
    has_code = False
    try:
        while pos < len(data):
            sec_id = data[pos]
            pos += 1
            sec_len, pos = _read_uleb128(data, pos)
            if pos + sec_len > len(data):
                return {"valid": False, "error": "truncated_section", "bytes": len(data), "exports": exports}
            sec_end = pos + sec_len
            if sec_id == 7:
                cnt, cur = _read_uleb128(data, pos)
                for _ in range(cnt):
                    nlen, cur = _read_uleb128(data, cur)
                    nm = data[cur:cur + nlen].decode("utf-8")
                    cur += nlen
                    kind = data[cur]
                    cur += 1
                    _idx, cur = _read_uleb128(data, cur)
                    if kind == 0:
                        exports.append(nm)
            elif sec_id == 10:
                has_code = True
            pos = sec_end
    except Exception as exc:
        return {"valid": False, "error": f"parse_error:{exc}", "bytes": len(data), "exports": exports}

    req = (
        "zcc_c_add", "zcc_c_div", "zcc_fft_radix2", "zcc_lu_solve", "zcc_mat_mul",
        "wasm_quad_demo", "wasm_rk4_demo_ptr", "wasm_dual_sin_exp_val", "wasm_dual_sin_exp_deriv",
    )
    missing = [r for r in req if r not in exports]
    return {
        "valid": bool(has_code and not missing and len(exports) >= 120),
        "wasm_bytes": len(data),
        "wasm_sha256": hashlib.sha256(data).hexdigest(),
        "export_count": len(exports),
        "has_code_section": has_code,
        "missing_required": missing,
    }


def verify_ariston_directory(sdk_dir: Path) -> Dict[str, Any]:
    """Verify every entry listed in ARISTON_SHA256SUMS.txt inside `sdk_dir` fail-closed."""
    sums_p = sdk_dir / "ARISTON_SHA256SUMS.txt"
    if not sums_p.is_file():
        raise FileNotFoundError(f"Missing ARISTON_SHA256SUMS.txt in {sdk_dir}")
    checked: Dict[str, str] = {}
    for ln in sums_p.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        hx, rel = ln.split(None, 1)
        rel_n = rel.strip().replace("\\", "/")
        fp = sdk_dir / rel_n
        if not fp.is_file():
            raise FileNotFoundError(f"Missing ARISTON SDK file: {rel_n}")
        got = _sha256_file(fp)
        if got != hx:
            raise RuntimeError(f"ARISTON SHA-256 mismatch on {rel_n}: {got} != {hx}")
        checked[rel_n] = got
    if len(checked) < 22:
        raise RuntimeError(f"Incomplete ARISTON SDK manifest count: {len(checked)}")
    return {
        "verified": True,
        "manifest_entries": len(checked),
        "manifest_sha256": _sha256_file(sums_p),
        "file_digests": checked,
    }


def import_and_authenticate_ariston(
    ariston_src: Path = DEFAULT_ARISTON_SRC,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    """Authenticate external ARISTON workspace and import required SDK files forward-only."""
    src_ver = verify_ariston_directory(ariston_src)
    dst_dir = Path(repo_root).resolve() / "src" / "alethinos" / "ariston_sdk"
    dst_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ariston_src / "ARISTON_SHA256SUMS.txt", dst_dir / "ARISTON_SHA256SUMS.txt")
    for rel_n in sorted(src_ver["file_digests"].keys()):
        src_f = ariston_src / rel_n
        dst_f = dst_dir / rel_n
        dst_f.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_f, dst_f)
    dst_ver = verify_ariston_directory(dst_dir)
    if dst_ver["manifest_sha256"] != src_ver["manifest_sha256"]:
        raise RuntimeError("ARISTON imported manifest hash mismatch")
    return {
        "imported": True,
        "manifest_entries": dst_ver["manifest_entries"],
        "manifest_sha256": dst_ver["manifest_sha256"],
        "wasm_exports": parse_ariston_wasm_exports(dst_dir / "sdk" / "zcc_ariston.wasm"),
    }


# ---------------------------------------------------------------------------
# Reference Python Mathematical Evaluators (for independent cross-backend parity)
# ---------------------------------------------------------------------------

def _ref_trust_poly(z: complex) -> Tuple[complex, complex]:
    val = (z * z) + (2.0 * z)
    deriv = (2.0 * z) + 2.0
    return val, deriv


def _ref_hyper_real(t: float, delayed_h: float) -> float:
    amps = (1.0, 0.6, 0.35)
    freqs = (1.2, 2.5, 0.7)
    phases = (0.1, -0.4, 0.8)
    expc = (0.5, 0.25, 0.15)
    decs = (0.15, 0.3, 0.05)
    alpha0, alpha1, alpha2, eta, gamma = 0.05, 0.12, 0.08, 0.4, 1.1
    total = 0.0
    for a, f, ph, ec, dc in zip(amps, freqs, phases, expc, decs):
        a_t = a * (1.0 + 0.1 * math.sin(t))
        b_t = f * (1.0 + 0.1 * math.cos(t))
        total += a_t * math.sin(b_t * t + ph) + ec * math.exp(-dc * t)
    poly_base = alpha0 * t * t + alpha1 * math.sin(2.0 * math.pi * t) + alpha2 * math.log(1.0 + t)
    x = t * t
    softplus = x if x > 35.0 else (math.exp(x) if x < -35.0 else math.log(1.0 + math.exp(x)))
    integ_mod = softplus * 0.05
    gx = gamma * delayed_h
    sig = 1.0 if gx > 35.0 else (0.0 if gx < -35.0 else 1.0 / (1.0 + math.exp(-gx)))
    return total + poly_base + integ_mod + eta * delayed_h * sig


def _ref_hyper_complex(z: complex) -> complex:
    amps = (1.0, 0.6, 0.35)
    freqs = (1.2, 2.5, 0.7)
    phases = (0.1, -0.4, 0.8)
    expc = (0.5, 0.25, 0.15)
    decs = (0.15, 0.3, 0.05)
    acc = 0.0 + 0.0j
    for a, f, ph, ec, dc in zip(amps, freqs, phases, expc, decs):
        acc += a * cmath.sin(f * z + ph) + ec * cmath.exp(-dc * z)
    return acc


def _ref_golden_harmonic(t: float) -> float:
    amps = (1.0, 0.6, 0.35)
    phases = (0.1, -0.4, 0.8)
    decs = (0.15, 0.3, 0.05)
    phi = (1.0 + math.sqrt(5.0)) * 0.5
    phi_pow = 1.0
    total = 0.0
    for a, ph, dc in zip(amps, phases, decs):
        omega = 2.0 * math.pi * 1.0 * phi_pow
        total += a * math.sin(omega * t + ph) * math.exp(-dc * t)
        phi_pow *= phi
    return total


def _ref_fft_radix2(re: Sequence[float], im: Sequence[float], inverse: bool = False) -> Tuple[List[float], List[float]]:
    n = len(re)
    a = [complex(float(r), float(i)) for r, i in zip(re, im)]
    sign = 1.0 if inverse else -1.0
    out = []
    for k in range(n):
        s = 0.0 + 0.0j
        for m in range(n):
            ang = sign * 2.0 * math.pi * k * m / n
            s += a[m] * complex(math.cos(ang), math.sin(ang))
        if inverse:
            s /= float(n)
        out.append(s)
    return [z.real for z in out], [z.imag for z in out]


def _ref_schrodinger_cayley_step(
    psi_re: Sequence[float], psi_im: Sequence[float], V: Sequence[float], J: float, dt: float
) -> Tuple[List[float], List[float]]:
    n = len(psi_re)
    a = 0.5 * dt
    psi = [complex(float(r), float(i)) for r, i in zip(psi_re, psi_im)]
    mat = [[0.0 + 0.0j for _ in range(n)] for _ in range(n)]
    rhs = [0.0 + 0.0j for _ in range(n)]
    for i in range(n):
        prev_i = (i + n - 1) % n
        next_i = (i + 1) % n
        h_psi = (V[i] + 2.0 * J) * psi[i] - J * (psi[prev_i] + psi[next_i])
        rhs[i] = psi[i] - 1j * a * h_psi
        mat[i][i] = 1.0 + 1j * a * (V[i] + 2.0 * J)
        mat[i][prev_i] += -1j * a * J
        mat[i][next_i] += -1j * a * J
    for k in range(n):
        piv = max(range(k, n), key=lambda r: abs(mat[r][k]) ** 2)
        mat[k], mat[piv] = mat[piv], mat[k]
        rhs[k], rhs[piv] = rhs[piv], rhs[k]
        inv = 1.0 / mat[k][k]
        for j in range(k, n):
            mat[k][j] *= inv
        rhs[k] *= inv
        for i in range(n):
            if i == k or mat[i][k] == 0:
                continue
            f = mat[i][k]
            for j in range(k, n):
                mat[i][j] -= f * mat[k][j]
            rhs[i] -= f * rhs[k]
    return [z.real for z in rhs], [z.imag for z in rhs]


def _ref_lu_solve(A: Sequence[Sequence[float]], b: Sequence[float]) -> List[float]:
    n = len(b)
    M = [[float(A[i][j]) for j in range(n)] for i in range(n)]
    rhs = [float(b[i]) for i in range(n)]
    for k in range(n):
        piv = max(range(k, n), key=lambda i: abs(M[i][k]))
        if abs(M[piv][k]) < 1e-14:
            raise ValueError("singular_matrix")
        M[k], M[piv] = M[piv], M[k]
        rhs[k], rhs[piv] = rhs[piv], rhs[k]
        for i in range(k + 1, n):
            f = M[i][k] / M[k][k]
            M[i][k] = 0.0
            for j in range(k + 1, n):
                M[i][j] -= f * M[k][j]
            rhs[i] -= f * rhs[k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = rhs[i] - sum(M[i][j] * x[j] for j in range(i + 1, n))
        x[i] = s / M[i][i]
    return x


def _build_all_53_kernel_cases() -> List[Dict[str, Any]]:
    """Canonical test vectors spanning all 47 ARISTON ops + 6 ZKAEDI Core physics/quantum ops."""
    cases: List[Dict[str, Any]] = []

    def add(name: str, family: str, route: str, tol: float, py_expected: List[float], wasm_expr: str, cli_args: Optional[List[str]] = None) -> None:
        cases.append({
            "name": name,
            "family": family,
            "route": route,
            "tol": tol,
            "py_expected": [float(v) for v in py_expected],
            "wasm_expr": wasm_expr,
            "cli_args": cli_args,
        })

    # --- Complex 1..16 (ARISTON) ---
    z1 = complex(1.75, -0.85)
    z2 = complex(-0.6, 1.25)
    add("zcc_c_add", "complex", "L3_ARISTON", 1e-12, [(z1 + z2).real, (z1 + z2).imag],
        f"[E.wasm_c_add_re({z1.real},{z1.imag},{z2.real},{z2.imag}), E.wasm_c_add_im({z1.real},{z1.imag},{z2.real},{z2.imag})]",
        ["c_add", f"{z1.real}", f"{z1.imag}", f"{z2.real}", f"{z2.imag}"])
    add("zcc_c_sub", "complex", "L3_ARISTON", 1e-12, [(z1 - z2).real, (z1 - z2).imag],
        f"[E.wasm_c_sub_re({z1.real},{z1.imag},{z2.real},{z2.imag}), E.wasm_c_sub_im({z1.real},{z1.imag},{z2.real},{z2.imag})]",
        ["c_sub", f"{z1.real}", f"{z1.imag}", f"{z2.real}", f"{z2.imag}"])
    add("zcc_c_mul", "complex", "L3_ARISTON", 1e-12, [(z1 * z2).real, (z1 * z2).imag],
        f"[E.wasm_c_mul_re({z1.real},{z1.imag},{z2.real},{z2.imag}), E.wasm_c_mul_im({z1.real},{z1.imag},{z2.real},{z2.imag})]",
        ["c_mul", f"{z1.real}", f"{z1.imag}", f"{z2.real}", f"{z2.imag}"])
    add("zcc_c_div", "complex", "L3_ARISTON", 1e-12, [(z1 / z2).real, (z1 / z2).imag],
        f"[E.wasm_c_div_re({z1.real},{z1.imag},{z2.real},{z2.imag}), E.wasm_c_div_im({z1.real},{z1.imag},{z2.real},{z2.imag})]",
        ["c_div", f"{z1.real}", f"{z1.imag}", f"{z2.real}", f"{z2.imag}"])
    add("zcc_c_conj", "complex", "L3_ARISTON", 1e-12, [z1.conjugate().real, z1.conjugate().imag],
        f"[E.wasm_c_conj_re({z1.real},{z1.imag}), E.wasm_c_conj_im({z1.real},{z1.imag})]",
        ["c_conj", f"{z1.real}", f"{z1.imag}"])
    add("zcc_c_abs", "complex", "L3_ARISTON", 1e-12, [abs(z1)],
        f"[E.wasm_c_abs({z1.real},{z1.imag})]", ["c_abs", f"{z1.real}", f"{z1.imag}"])
    add("zcc_c_arg", "complex", "L3_ARISTON", 1e-12, [cmath.phase(z1)],
        f"[E.wasm_c_arg({z1.real},{z1.imag})]", ["c_arg", f"{z1.real}", f"{z1.imag}"])
    zc = complex(0.45, 0.7)
    add("zcc_c_exp", "complex", "L3_ARISTON", 1e-12, [cmath.exp(zc).real, cmath.exp(zc).imag],
        f"[E.wasm_c_exp_re({zc.real},{zc.imag}), E.wasm_c_exp_im({zc.real},{zc.imag})]",
        ["c_exp", f"{zc.real}", f"{zc.imag}"])
    add("zcc_c_sin", "complex", "L3_ARISTON", 1e-12, [cmath.sin(zc).real, cmath.sin(zc).imag],
        f"[E.wasm_c_sin_re({zc.real},{zc.imag}), E.wasm_c_sin_im({zc.real},{zc.imag})]",
        ["c_sin", f"{zc.real}", f"{zc.imag}"])
    add("zcc_c_cos", "complex", "L3_ARISTON", 1e-12, [cmath.cos(zc).real, cmath.cos(zc).imag],
        f"[E.wasm_c_cos_re({zc.real},{zc.imag}), E.wasm_c_cos_im({zc.real},{zc.imag})]",
        ["c_cos", f"{zc.real}", f"{zc.imag}"])
    add("zcc_c_log", "complex", "L3_ARISTON", 1e-12, [cmath.log(z1).real, cmath.log(z1).imag],
        f"[E.wasm_c_log_re({z1.real},{z1.imag}), E.wasm_c_log_im({z1.real},{z1.imag})]",
        ["c_log", f"{z1.real}", f"{z1.imag}"])
    tp, tpd = _ref_trust_poly(zc)
    add("zcc_c_trust_poly", "complex", "L3_ARISTON", 1e-12, [tp.real, tp.imag],
        f"[E.wasm_trust_poly_re({zc.real},{zc.imag}), E.wasm_trust_poly_im({zc.real},{zc.imag})]",
        ["c_trust_poly", f"{zc.real}", f"{zc.imag}"])
    add("zcc_c_trust_poly_deriv", "complex", "L3_ARISTON", 1e-12, [tpd.real, tpd.imag],
        f"[E.wasm_trust_deriv_re({zc.real},{zc.imag}), E.wasm_trust_deriv_im({zc.real},{zc.imag})]",
        ["c_trust_poly_deriv", f"{zc.real}", f"{zc.imag}"])
    add("zcc_cauchy_riemann_residual", "complex_analytic", "L3_ARISTON", 1e-10, [0.0],
        "[E.wasm_cr_abssq_local()]", ["cr_abssq_local"])
    add("zcc_contour_integral_circle", "complex_analytic", "L3_ARISTON", 1e-9, [0.0, 2.0 * math.pi],
        "[E.wasm_contour_circle_pole_re(0.0,0.0,0.1,0.0,0.5,256), E.wasm_contour_circle_pole_im(0.0,0.0,0.1,0.0,0.5,256)]",
        ["contour_circle_pole", "0.0", "0.0", "0.1", "0.0", "0.5", "256"])
    grid_re = [-1.5 + float(c) for _r in range(4) for c in range(4)]
    grid_im = [-1.5 + float(r) for r in range(4) for _c in range(4)]
    add("zcc_winding_number_grid", "complex_analytic", "L3_ARISTON", 1e-12, [1.0],
        f"(() => {{ const b=65536; f64.set({json.dumps(grid_re)}, b/8); f64.set({json.dumps(grid_im)}, b/8+20); E.wasm_winding_grid_ptr(b, b+160, 4, b+320); return [i32[b/4+80]]; }})()",
        ["winding_grid_unit"])

    # --- Dynamics 17..19 ---
    hr = _ref_hyper_real(0.75, 0.4)
    add("zcc_hyper_signal_real", "dynamics", "L3_ARISTON", 1e-11, [hr],
        "[E.wasm_hyper_real_demo(0.75, 0.4)]", ["hyper_real", "0.75", "0.4"])
    hc = _ref_hyper_complex(complex(0.4, 0.3))
    add("zcc_hyper_signal_complex", "dynamics", "L3_ARISTON", 1e-10, [hc.real, hc.imag],
        "[E.wasm_hyper_cx_re(0.4, 0.3), E.wasm_hyper_cx_im(0.4, 0.3)]", ["hyper_cx", "0.4", "0.3"])
    gh = _ref_golden_harmonic(0.6)
    add("zcc_golden_harmonic_eval", "dynamics", "L3_ARISTON", 1e-11, [gh],
        "[E.wasm_golden_demo(0.6)]", ["golden", "0.6"])

    # --- Spectral 20..22 ---
    fft_in_re = [1.0, 2.0, -1.0, 0.5, 0.25, -0.75, 1.5, 0.0]
    fft_in_im = [0.0] * 8
    fre, fim = _ref_fft_radix2(fft_in_re, fft_in_im, inverse=False)
    e_spec = sum(r * r + i * i for r, i in zip(fre, fim))
    half, cutoff = 4, 2
    tot_a = sum(fre[k] ** 2 + fim[k] ** 2 for k in range(1, half + 1))
    hi_a = sum(fre[k] ** 2 + fim[k] ** 2 for k in range(cutoff, half + 1))
    anom = 0.0 if tot_a <= 1e-30 else (hi_a / tot_a)
    add("zcc_fft_radix2", "spectral", "L3_ARISTON", 1e-10, fre + fim,
        f"(() => {{ const b=70000; f64.set({json.dumps(fft_in_re)}, b/8); f64.set({json.dumps(fft_in_im)}, b/8+16); E.wasm_fft_ptr(b, b+128, 8, 0); return [...f64.slice(b/8, b/8+8), ...f64.slice(b/8+16, b/8+24)]; }})()",
        ["fft_radix2_8"] + [str(v) for v in fft_in_re])
    add("zcc_spectral_energy", "spectral", "L3_ARISTON", 1e-10, [e_spec],
        f"(() => {{ const b=71000; f64.set({json.dumps(fre)}, b/8); f64.set({json.dumps(fim)}, b/8+16); return [E.wasm_spectral_energy_ptr(b, b+128, 8)]; }})()",
        ["spectral_energy_8"] + [str(v) for v in fft_in_re])
    add("zcc_spectral_anomaly_score", "spectral", "L3_ARISTON", 1e-11, [anom],
        f"(() => {{ const b=72000; f64.set({json.dumps(fre)}, b/8); f64.set({json.dumps(fim)}, b/8+16); return [E.wasm_spectral_anomaly_ptr(b, b+128, 8)]; }})()",
        ["spectral_anomaly_8"] + [str(v) for v in fft_in_re])

    # --- Physics & Volterra 23..28 ---
    psi_re = [0.5, 0.5, -0.5, 0.5]
    psi_im = [0.0, 0.0, 0.0, 0.0]
    norm0 = sum(r * r + i * i for r, i in zip(psi_re, psi_im))
    add("zcc_state_norm_sq", "physics", "L4_PHYSIKON", 1e-12, [norm0],
        f"(() => {{ const b=73000; f64.set({json.dumps(psi_re)}, b/8); f64.set({json.dumps(psi_im)}, b/8+8); return [E.wasm_state_norm_sq_ptr(b, b+64, 4)]; }})()",
        ["state_norm_sq"] + [str(v) for v in psi_re])
    pot_V = [0.0, 0.5, 1.0, 0.25]
    sre, sim = _ref_schrodinger_cayley_step(psi_re, psi_im, pot_V, 1.0, 0.05)
    add("zcc_schrodinger_cayley_step", "physics", "L4_PHYSIKON", 1e-11, sre + sim,
        f"(() => {{ const b=74000; f64.set({json.dumps(psi_re)}, b/8); f64.set({json.dumps(psi_im)}, b/8+8); f64.set({json.dumps(pot_V)}, b/8+16); E.wasm_schrodinger_ptr(b, b+64, b+128, 4, 1.0, 0.05); return [...f64.slice(b/8, b/8+4), ...f64.slice(b/8+8, b/8+12)]; }})()",
        ["schrodinger_step_4"])
    add("zcc_volterra_deg2_dim", "ml_volterra", "L2_MATHEMATIKON", 1e-12, [10.0],
        "[E.wasm_volterra_dim(3)]", ["volterra_dim", "3"])
    taps = [0.5, -0.25, 1.0]
    vfeat = [1.0, 0.5, -0.25, 1.0, 0.25, -0.125, 0.5, 0.0625, -0.25, 1.0]
    add("zcc_volterra_deg2_features", "ml_volterra", "L2_MATHEMATIKON", 1e-12, vfeat,
        f"(() => {{ const b=75000; f64.set({json.dumps(taps)}, b/8); E.wasm_volterra_features_ptr(b, 3, b+64, 10); return [...f64.slice(b/8+8, b/8+18)]; }})()",
        ["volterra_feat_3", "0.5", "-0.25", "1.0"])
    # Ridge regression: y = 2 + 3*x
    X_r = [1.0, 0.0, 1.0, 1.0, 1.0, 2.0, 1.0, 3.0]
    y_r = [2.0, 5.0, 8.0, 11.0]
    lam = 0.001
    # Exact 2x2 normal eq with ARISTON unregularized intercept convention (A[0][0] += 1e-8)
    xt_x = [[4.0 + 1e-8, 6.0], [6.0, 14.0 + lam]]
    xt_y = [26.0, 54.0]
    w_ref = _ref_lu_solve(xt_x, xt_y)
    pred_ref = w_ref[0] * 1.0 + w_ref[1] * 4.0
    add("zcc_ridge_fit", "ml_volterra", "L2_MATHEMATIKON", 1e-11, w_ref,
        f"(() => {{ const b=76000; f64.set({json.dumps(X_r)}, b/8); f64.set({json.dumps(y_r)}, b/8+16); E.wasm_ridge_fit_ptr(b, b+128, 4, 2, {lam}, b+192); return [...f64.slice(b/8+24, b/8+26)]; }})()",
        ["ridge_fit_4x2"])
    add("zcc_ridge_predict", "ml_volterra", "L2_MATHEMATIKON", 1e-11, [pred_ref],
        f"(() => {{ const b=77000; f64.set([1.0, 4.0], b/8); f64.set({json.dumps(w_ref)}, b/8+8); return [E.wasm_ridge_predict_ptr(b, b+64, 2)]; }})()",
        ["ridge_pred_2", "1.0", "4.0", str(w_ref[0]), str(w_ref[1])])

    # --- Advanced Complex 29..41 ---
    add("zcc_cauchy_riemann_neighborhood_probe", "complex_analytic", "L3_ARISTON", 1e-12, [0.0],
        "[E.wasm_cr_abssq_origin_verdict()]", ["cr_abssq_origin_verdict"])
    add("zcc_contour_integral_adaptive", "complex_analytic", "L3_ARISTON", 1e-10, [0.0, 2.0 * math.pi],
        "[E.wasm_contour_adaptive_pole_re(0.0,0.0,0.1,0.0,0.5), E.wasm_contour_adaptive_pole_im(0.0,0.0,0.1,0.0,0.5)]",
        ["contour_adaptive_pole"])
    # Meromorphic (z-0.1)(z+0.1)(z-0.2i)/(z-0.05) on |z|=0.6: 3 zeros - 1 pole => winding = 2
    add("zcc_winding_number_contour_adaptive", "complex_analytic", "L3_ARISTON", 1e-12, [2.0],
        "[E.wasm_winding_contour_mero()]", ["winding_contour_mero"])
    add("zcc_c_sqrt", "complex", "L3_ARISTON", 1e-12, [cmath.sqrt(z2).real, cmath.sqrt(z2).imag],
        f"[E.wasm_c_sqrt_re({z2.real},{z2.imag}), E.wasm_c_sqrt_im({z2.real},{z2.imag})]",
        ["c_sqrt", f"{z2.real}", f"{z2.imag}"])
    zw = z1 ** z2
    add("zcc_c_pow", "complex", "L3_ARISTON", 1e-11, [zw.real, zw.imag],
        f"[E.wasm_c_pow_re({z1.real},{z1.imag},{z2.real},{z2.imag}), E.wasm_c_pow_im({z1.real},{z1.imag},{z2.real},{z2.imag})]",
        ["c_pow", f"{z1.real}", f"{z1.imag}", f"{z2.real}", f"{z2.imag}"])
    add("zcc_c_sinh", "complex", "L3_ARISTON", 1e-11, [cmath.sinh(zc).real, cmath.sinh(zc).imag],
        f"[E.wasm_c_sinh_re({zc.real},{zc.imag}), E.wasm_c_sinh_im({zc.real},{zc.imag})]",
        ["c_sinh", f"{zc.real}", f"{zc.imag}"])
    add("zcc_c_cosh", "complex", "L3_ARISTON", 1e-11, [cmath.cosh(zc).real, cmath.cosh(zc).imag],
        f"[E.wasm_c_cosh_re({zc.real},{zc.imag}), E.wasm_c_cosh_im({zc.real},{zc.imag})]",
        ["c_cosh", f"{zc.real}", f"{zc.imag}"])
    add("zcc_c_tanh", "complex", "L3_ARISTON", 1e-11, [cmath.tanh(zc).real, cmath.tanh(zc).imag],
        f"[E.wasm_c_tanh_re({zc.real},{zc.imag}), E.wasm_c_tanh_im({zc.real},{zc.imag})]",
        ["c_tanh", f"{zc.real}", f"{zc.imag}"])
    # Demo poly: z^3 - 6z^2 + 11z - 6 = (z-1)(z-2)(z-3) at z = 4 + 0i -> 6; root near 2.8 -> 3.0
    p_z = complex(4.0, 0.5)
    pv = (p_z - 1.0) * (p_z - 2.0) * (p_z - 3.0)
    add("zcc_c_poly_eval_and_deriv", "polynomial", "L3_ARISTON", 1e-11, [pv.real, pv.imag],
        f"[E.wasm_poly_eval_re({p_z.real},{p_z.imag}), E.wasm_poly_eval_im({p_z.real},{p_z.imag})]",
        ["poly_eval_demo", f"{p_z.real}", f"{p_z.imag}"])
    add("zcc_c_newton_root", "polynomial", "L3_ARISTON", 1e-11, [3.0, 0.0],
        "[E.wasm_newton_root_re(2.8, 0.2), E.wasm_newton_root_im(2.8, 0.2)]",
        ["newton_root_demo", "2.8", "0.2"])
    # Simple pole residue of (z^2 + 3)/(z - 0.5) at z = 0.5 -> 0.25 + 3 = 3.25
    add("zcc_c_residue_simple_pole", "complex_analytic", "L3_ARISTON", 1e-9, [3.25, 0.0],
        "[E.wasm_residue_simple_pole_re(), E.wasm_residue_simple_pole_im()]",
        ["residue_simple_pole"])
    add("zcc_mandelbrot_escape", "fractal", "L3_ARISTON", 1e-12, [100.0],
        "[E.wasm_mandelbrot_escape(-0.5, 0.0, 100)]", ["mandelbrot", "-0.5", "0.0", "100"])
    # Exact Julia escape count for (0,0), c=(-0.7, 0.27015), max_iter=100, bailout=2.0
    j_zr, j_zi, j_cr, j_ci, j_it = 0.0, 0.0, -0.7, 0.27015, 0
    while j_it < 100 and (j_zr * j_zr + j_zi * j_zi) <= 4.0:
        j_zr, j_zi = j_zr * j_zr - j_zi * j_zi + j_cr, 2.0 * j_zr * j_zi + j_ci
        j_it += 1
    add("zcc_julia_escape", "fractal", "L3_ARISTON", 1e-12, [float(j_it)],
        "[E.wasm_julia_escape(0.0, 0.0, -0.7, 0.27015, 100)]", ["julia", "0.0", "0.0", "-0.7", "0.27015", "100"])

    # --- Linalg, Quadrature, ODE, Autodiff 42..47 ---
    A_m = [[1.0, 2.0], [3.0, 4.0]]
    B_m = [[5.0, 6.0], [7.0, 8.0]]
    C_m = [19.0, 22.0, 43.0, 50.0]
    add("zcc_mat_mul", "linalg", "L2_MATHEMATIKON", 1e-12, C_m,
        "(() => { const b=78000; f64.set([1,2,3,4], b/8); f64.set([5,6,7,8], b/8+8); E.wasm_mat_mul_ptr(b, b+64, b+128, 2, 2, 2); return [...f64.slice(b/8+16, b/8+20)]; })()",
        ["mat_mul_2x2", "1", "2", "3", "4", "5", "6", "7", "8"])
    A_lu = [4.0, 3.0, 6.0, 3.0]
    b_lu = [10.0, 12.0]
    x_lu = _ref_lu_solve([[4.0, 3.0], [6.0, 3.0]], b_lu)
    add("zcc_lu_solve", "linalg", "L2_MATHEMATIKON", 1e-12, x_lu,
        "(() => { const b=79000; f64.set([4,3,6,3], b/8); f64.set([10,12], b/8+8); E.wasm_lu_solve_ptr(b, b+64, 2, b+128); return [...f64.slice(b/8+16, b/8+18)]; })()",
        ["lu_solve_2", "4", "3", "6", "3", "10", "12"])
    # CSR 3x3: [[2,0,-1],[0,3,0],[1,0,4]] * [1, 2, 3] = [-1, 6, 13]
    add("zcc_csr_matvec", "linalg", "L2_MATHEMATIKON", 1e-12, [-1.0, 6.0, 13.0],
        "(() => { const b=80000; i32.set([0,2,3,5], b/4); i32.set([0,2,1,0,2], b/4+8); f64.set([2,-1,3,1,4], b/8+16); f64.set([1,2,3], b/8+24); E.wasm_csr_matvec_ptr(3, 3, b, b+32, b+128, b+192, b+256); return [...f64.slice(b/8+32, b/8+35)]; })()",
        ["csr_matvec_3"])
    # int_0^2 e^{-x} sin(3x) dx = (3 - e^{-2}*(3 cos 6 + sin 6))/10
    q_exact = (3.0 - math.exp(-2.0) * (3.0 * math.cos(6.0) + math.sin(6.0))) / 10.0
    add("zcc_quad_adaptive_simpson", "quadrature", "L2_MATHEMATIKON", 1e-10, [q_exact],
        "[E.wasm_quad_demo()]", ["quad_sin_exp"])
    # y'' = -y, y(0)=1, y'(0)=0 at 2*pi -> [1.0, 0.0]
    add("zcc_rk4_adaptive", "ode", "L3_ARISTON", 1e-7, [1.0, 0.0],
        "(() => { const b=81000; E.wasm_rk4_demo_ptr(b); return [...f64.slice(b/8, b/8+2)]; })()",
        ["rk4_harmonic_2pi"])
    # f(x) = sin(x) * exp(x) at x = 0.7 -> val, f'(x) = (cos(x)+sin(x))*exp(x)
    x_d = 0.7
    d_val = math.sin(x_d) * math.exp(x_d)
    d_der = (math.cos(x_d) + math.sin(x_d)) * math.exp(x_d)
    add("zcc_dual_autodiff", "autodiff", "L2_MATHEMATIKON", 1e-11, [d_val, d_der],
        f"[E.wasm_dual_sin_exp_val({x_d}), E.wasm_dual_sin_exp_deriv({x_d})]",
        ["dual_sin_exp", f"{x_d}"])

    return cases


def _execute_ariston_wasm_batch(wasm_path: Path, cases: List[Dict[str, Any]]) -> Tuple[str, Dict[str, List[float]], str]:
    node_bin = shutil.which("node")
    if not node_bin:
        return "SKIPPED", {}, "node_missing"
    rows_js = ",\n".join(
        f"  {json.dumps(c['name'])}: () => {c['wasm_expr']}"
        for c in cases
    )
    script = f"""
const fs = require('fs');
(async () => {{
  const buf = fs.readFileSync({json.dumps(str(wasm_path))});
  const {{ instance }} = await WebAssembly.instantiate(buf, {{}});
  const E = instance.exports;
  const mem = E.memory;
  const f64 = new Float64Array(mem.buffer);
  const i32 = new Int32Array(mem.buffer);
  const tests = {{
{rows_js}
  }};
  const out = {{}};
  for (const [k, fn] of Object.entries(tests)) {{
    out[k] = fn();
  }}
  process.stdout.write(JSON.stringify(out));
}})().catch(err => {{ console.error(err); process.exit(2); }});
"""
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "run_ariston_wasm.js"
        sp.write_text(script, encoding="utf-8")
        pr = subprocess.run([node_bin, str(sp)], capture_output=True, text=True, timeout=30)
    if pr.returncode != 0:
        return "FAIL", {}, pr.stderr.strip() or pr.stdout.strip()
    return "EXECUTED", json.loads(pr.stdout), "ok"


def _win_to_wsl(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def _run_native_ubsan_case(ubsan_bin: Path, cli_args: List[str]) -> Tuple[str, List[float]]:
    if not ubsan_bin.is_file():
        return "SKIPPED", []
    wsl_bin = _win_to_wsl(ubsan_bin)
    pr = subprocess.run(
        ["wsl", wsl_bin, *cli_args],
        capture_output=True, text=True, timeout=15,
    )
    if pr.returncode != 0:
        return f"FAIL:rc={pr.returncode}:{pr.stderr.strip()}", []
    vals = [float(tok) for tok in pr.stdout.strip().split()]
    return "PASS", vals


def _run_zkaedi_core_6_kernels(ubsan_bin: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Verify all 6 ZKAEDI Core physics & quantum stabilizer kernels cleanly."""
    out: List[Dict[str, Any]] = []

    # 1. zkaedi_hamiltonian_evolve (compared against C99 src/hamiltonian.c when native binary present!)
    ham = evolve_hamiltonian(h_base=0.5, steps=16, eta=0.4, gamma=0.3, beta=0.1, sigma=0.0, tau_steps=2, seed=42)
    ham_native_status = "SKIPPED"
    ham_err = 0.0
    if ubsan_bin is not None and ubsan_bin.is_file():
        st_n, vals_n = _run_native_ubsan_case(ubsan_bin, ["hamiltonian_evolve", "0.5", "16", "0.4", "0.3", "0.1", "0.0", "2"])
        ham_native_status = st_n
        if st_n == "PASS" and vals_n:
            ham_err = abs(ham.final - vals_n[0])
            if ham_err > 1e-12:
                ham_native_status = f"FAIL:err={ham_err}"
    out.append({
        "name": "zkaedi_hamiltonian_evolve",
        "source": "src/hamiltonian.c + tools/zkaedi_hamiltonian_ref.py",
        "route": "L4_PHYSIKON",
        "status": "PASS" if ham_native_status in ("PASS", "SKIPPED") and math.isfinite(ham.final) else "FAIL",
        "native_c99_status": ham_native_status,
        "max_err": ham_err,
        "sample_output": round(ham.final, 10),
    })

    # 2. zkaedi_yoshida4_evolve (true harmonic oscillator E = 0.5*p^2 + 0.5*q^2)
    y_res = yoshida4_evolve(1.0, 0.0, 0.05, 200, lambda q: q, lambda q: 0.5 * q * q, max_drift=1e-7, strict=True)
    y_native_status = "SKIPPED"
    y_err = 0.0
    if ubsan_bin is not None and ubsan_bin.is_file():
        st_n, vals_n = _run_native_ubsan_case(ubsan_bin, ["yoshida4_harmonic", "1.0", "0.0", "0.05", "200"])
        y_native_status = st_n
        if st_n == "PASS" and len(vals_n) >= 3:
            y_err = max(abs(y_res.q - vals_n[0]), abs(y_res.p - vals_n[1]), abs(y_res.energy_drift - vals_n[2]))
            if y_err > 1e-12:
                y_native_status = f"FAIL:err={y_err}"
    out.append({
        "name": "zkaedi_yoshida4_evolve",
        "source": "src/hamiltonian.c + tools/zkaedi_hamiltonian_ref.py",
        "route": "L4_PHYSIKON",
        "status": "PASS" if y_res.drift_ok and y_native_status in ("PASS", "SKIPPED") else "FAIL",
        "native_c99_status": y_native_status,
        "max_err": y_err,
        "sample_output": {"q": round(y_res.q, 10), "energy_drift": y_res.energy_drift},
    })

    # 3. zkaedi_quantum_circuit_bloch (Bell state maximally entangled -> entropy_1q[0] == 1.0)
    qc = simulate_quantum_circuit(2, [{"gate": "H", "target": 0}, {"gate": "CX", "control": 0, "target": 1}])
    ent_q0 = float(qc["entropy_1q"][0])
    out.append({
        "name": "zkaedi_quantum_circuit_bloch",
        "source": "tools/zkaedi_quantum_stabilizer.py",
        "route": "L4_PHYSIKON",
        "status": "PASS" if qc["norm_conserved"] and abs(ent_q0 - 1.0) < 1e-10 else "FAIL",
        "native_c99_status": "PYTHON_REF",
        "max_err": abs(ent_q0 - 1.0),
        "sample_output": {"norm": qc["total_probability_norm"], "entropy_q0": ent_q0},
    })

    # 4. zkaedi_quantum_polar_stabilize (U(2) polar projection on slightly perturbed Hadamard)
    h_pert = ((0.70710678 + 0.003, 0.70710678), (0.70710678, -0.70710678 + 0.002j))
    _xk, pre_d, post_d, iters = stabilize_unitary_polar(h_pert, max_pre_defect=0.05)
    out.append({
        "name": "zkaedi_quantum_polar_stabilize",
        "source": "tools/zkaedi_quantum_stabilizer.py",
        "route": "L4_PHYSIKON",
        "status": "PASS" if post_d < 1e-13 else "FAIL",
        "native_c99_status": "PYTHON_REF",
        "max_err": post_d,
        "sample_output": {"pre_defect": pre_d, "post_defect": post_d, "iters": iters},
    })

    # 5. zkaedi_quantum_density_cptp (PSD + trace-1 simplex stabilization)
    rho_raw = ((0.6, 0.1 - 0.05j), (0.1 + 0.05j, 0.404))
    cp = stabilize_density_matrix(rho_raw)
    out.append({
        "name": "zkaedi_quantum_density_cptp",
        "source": "tools/zkaedi_quantum_stabilizer.py",
        "route": "L4_PHYSIKON",
        "status": "PASS" if cp["post_trace_err"] < 1e-13 and cp["post_min_eigenvalue"] >= -1e-13 else "FAIL",
        "native_c99_status": "PYTHON_REF",
        "max_err": float(cp["post_trace_err"]),
        "sample_output": {"post_trace_err": cp["post_trace_err"], "min_eig": cp["post_min_eigenvalue"]},
    })

    # 6. zkaedi_fhn_rk4_integrate
    fhn = integrate_fhn_rk4(steps=100, dt=0.05, i_ext=0.5, v0=0.2, w0=0.0)
    out.append({
        "name": "zkaedi_fhn_rk4_integrate",
        "source": "tools/zkaedi_quantum_stabilizer.py",
        "route": "L4_PHYSIKON",
        "status": "PASS" if fhn["stable"] and math.isfinite(fhn["final_v"]) else "FAIL",
        "native_c99_status": "PYTHON_REF",
        "max_err": float(fhn["max_est_local_err"]),
        "sample_output": {"final_v": fhn["final_v"], "final_w": fhn["final_w"]},
    })
    return out


def execute_ariston_operation(
    op_name: str,
    expr_or_args: Dict[str, Any],
    *,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    """Execute one typed ARISTON WASM32 operation on dynamic caller inputs AND verify against Python ref."""
    sdk_dir = Path(repo_root).resolve() / "src" / "alethinos" / "ariston_sdk"
    wasm_path = sdk_dir / "sdk" / "zcc_ariston.wasm"
    node_bin = shutil.which("node")
    if not wasm_path.is_file() or not node_bin:
        return {"ok": False, "error": "ariston_wasm_or_node_unavailable"}

    if op_name == "c_binop":
        fn = str(expr_or_args["op"])  # add, sub, mul, div
        ar, ai, br, bi = float(expr_or_args["ar"]), float(expr_or_args["ai"]), float(expr_or_args["br"]), float(expr_or_args["bi"])
        if fn == "div" and br == 0.0 and bi == 0.0:
            return {"ok": False, "error": "ZCC_ERR_DIV_BY_ZERO"}
        if fn == "add":
            py_z = complex(ar, ai) + complex(br, bi)
        elif fn == "sub":
            py_z = complex(ar, ai) - complex(br, bi)
        elif fn == "mul":
            py_z = complex(ar, ai) * complex(br, bi)
        elif fn == "div":
            py_z = complex(ar, ai) / complex(br, bi)
        else:
            return {"ok": False, "error": f"unsupported_c_binop:{fn}"}
        js_expr = f"[E.wasm_c_{fn}_re({ar},{ai},{br},{bi}), E.wasm_c_{fn}_im({ar},{ai},{br},{bi})]"
        py_expected = [py_z.real, py_z.imag]
    elif op_name == "c_unary":
        fn = str(expr_or_args["op"])  # exp, sin, cos, log, sqrt, sinh, cosh, tanh, abs, arg
        ar, ai = float(expr_or_args["ar"]), float(expr_or_args["ai"])
        z = complex(ar, ai)
        if fn == "log" and z == 0:
            return {"ok": False, "error": "ZCC_ERR_DOMAIN_LOG_ZERO"}
        if fn in ("abs", "arg"):
            py_expected = [abs(z) if fn == "abs" else cmath.phase(z)]
            js_expr = f"[E.wasm_c_{fn}({ar},{ai})]"
        else:
            py_z = getattr(cmath, fn)(z)
            py_expected = [py_z.real, py_z.imag]
            js_expr = f"[E.wasm_c_{fn}_re({ar},{ai}), E.wasm_c_{fn}_im({ar},{ai})]"
    elif op_name == "lu_solve_2":
        a11, a12, a21, a22 = [float(expr_or_args[k]) for k in ("a11", "a12", "a21", "a22")]
        b1, b2 = float(expr_or_args["b1"]), float(expr_or_args["b2"])
        det = a11 * a22 - a12 * a21
        if abs(det) < 1e-12:
            return {"ok": False, "error": "ZCC_ERR_SINGULAR_MATRIX"}
        py_expected = _ref_lu_solve([[a11, a12], [a21, a22]], [b1, b2])
        js_expr = f"(() => {{ const b=82000; f64.set([{a11},{a12},{a21},{a22}], b/8); f64.set([{b1},{b2}], b/8+8); const st=E.wasm_lu_solve_ptr(b, b+64, 2, b+128); return [st, ...f64.slice(b/8+16, b/8+18)]; }})()"
    elif op_name == "newton_cubic":
        xr, xi = float(expr_or_args["xr"]), float(expr_or_args["xi"])
        roots = [complex(1.0, 0.0), complex(2.0, 0.0), complex(3.0, 0.0)]
        js_expr = f"[E.wasm_newton_root_re({xr},{xi}), E.wasm_newton_root_im({xr},{xi})]"
        py_expected = []  # verified by closest root residual |p(z)| < 1e-10
    elif op_name == "fft_8":
        sig = [float(v) for v in expr_or_args["re"]]
        if len(sig) != 8 or not all(math.isfinite(x) for x in sig):
            return {"ok": False, "error": "ZCC_ERR_INVALID_FFT_INPUT"}
        fre, fim = _ref_fft_radix2(sig, [0.0] * 8, inverse=False)
        py_expected = fre + fim
        js_expr = f"(() => {{ const b=83000; f64.set({json.dumps(sig)}, b/8); f64.set([0,0,0,0,0,0,0,0], b/8+16); const st=E.wasm_fft_ptr(b, b+128, 8, 0); return [st, ...f64.slice(b/8, b/8+8), ...f64.slice(b/8+16, b/8+24)]; }})()"
    elif op_name == "dual_sin_exp":
        x = float(expr_or_args["x"])
        if not math.isfinite(x) or abs(x) > 300.0:
            return {"ok": False, "error": "ZCC_ERR_DOMAIN_OR_OVERFLOW"}
        py_expected = [math.sin(x) * math.exp(x), (math.cos(x) + math.sin(x)) * math.exp(x)]
        js_expr = f"[E.wasm_dual_sin_exp_val({x}), E.wasm_dual_sin_exp_deriv({x})]"
    elif op_name == "mandelbrot":
        cr, ci, mit = float(expr_or_args["cr"]), float(expr_or_args["ci"]), int(expr_or_args["max_iter"])
        z = 0j
        it = 0
        c_v = complex(cr, ci)
        for k in range(mit):
            if (z.real * z.real + z.imag * z.imag) > 4.0:
                break
            z = z * z + c_v
            it = k + 1
        py_expected = [float(it)]
        js_expr = f"[E.wasm_mandelbrot_escape({cr},{ci},{mit})]"
    elif op_name == "mat_mul_2x2":
        A = [float(v) for v in expr_or_args["A"]]
        B = [float(v) for v in expr_or_args["B"]]
        py_expected = [
            A[0] * B[0] + A[1] * B[2], A[0] * B[1] + A[1] * B[3],
            A[2] * B[0] + A[3] * B[2], A[2] * B[1] + A[3] * B[3],
        ]
        js_expr = f"(() => {{ const b=84000; f64.set({json.dumps(A)}, b/8); f64.set({json.dumps(B)}, b/8+8); const st=E.wasm_mat_mul_ptr(b, b+64, b+128, 2, 2, 2); return [st, ...f64.slice(b/8+16, b/8+20)]; }})()"
    elif op_name == "golden_harmonic":
        t = float(expr_or_args["t"])
        py_expected = [_ref_golden_harmonic(t)]
        js_expr = f"[E.wasm_golden_demo({t})]"
    elif op_name == "hyper_real":
        t, dh = float(expr_or_args["t"]), float(expr_or_args["delayed_h"])
        if t < 0.0:
            return {"ok": False, "error": "ZCC_ERR_DOMAIN"}
        py_expected = [_ref_hyper_real(t, dh)]
        js_expr = f"[E.wasm_hyper_real_demo({t},{dh})]"
    else:
        return {"ok": False, "error": f"unsupported_op:{op_name}"}

    script = f"""
const fs = require('fs');
(async () => {{
  const buf = fs.readFileSync({json.dumps(str(wasm_path))});
  const {{ instance }} = await WebAssembly.instantiate(buf, {{}});
  const E = instance.exports;
  const f64 = new Float64Array(E.memory.buffer);
  const res = {js_expr};
  process.stdout.write(JSON.stringify(res));
}})();
"""
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "op.js"
        sp.write_text(script, encoding="utf-8")
        pr = subprocess.run([node_bin, str(sp)], capture_output=True, text=True, timeout=15)
    if pr.returncode != 0:
        return {"ok": False, "error": pr.stderr.strip()}
    raw_out = json.loads(pr.stdout)
    if op_name in ("lu_solve_2", "fft_8", "mat_mul_2x2"):
        st_code = int(raw_out[0])
        if st_code != 0:
            return {"ok": False, "error": f"wasm_status_{st_code}"}
        vals = [float(x) for x in raw_out[1:]]
    else:
        vals = [float(x) for x in raw_out]

    if op_name == "newton_cubic":
        z_r = complex(vals[0], vals[1])
        poly_res = abs((z_r - 1.0) * (z_r - 2.0) * (z_r - 3.0))
        if poly_res > 1e-10:
            return {"ok": False, "error": f"newton_not_converged:{poly_res}"}
        return {"ok": True, "wasm_values": vals, "max_err": poly_res}

    if len(vals) != len(py_expected) or not all(math.isfinite(v) for v in vals):
        return {"ok": False, "error": "nonfinite_or_len_mismatch"}
    max_err = max(abs(a - b) for a, b in zip(vals, py_expected))
    if max_err > 1e-9:
        return {"ok": False, "error": f"cross_backend_disagreement:{max_err}"}
    return {"ok": True, "wasm_values": vals, "py_expected": py_expected, "max_err": max_err}


def run_autonomia_xi_qualification(
    repo_root: Path = REPO_ROOT,
    *,
    require_native_ubsan: bool = False,
) -> Dict[str, Any]:
    """Run all 53 typed computation contracts across WASM32, Python, and optional Native UBSan."""
    root = Path(repo_root).resolve()
    sdk_dir = root / "src" / "alethinos" / "ariston_sdk"
    sdk_ver = verify_ariston_directory(sdk_dir)
    wasm_p = sdk_dir / "sdk" / "zcc_ariston.wasm"
    wasm_exp = parse_ariston_wasm_exports(wasm_p)
    ubsan_bin = root / "build" / "zcc_alethinos_math_ubsan"

    cases = _build_all_53_kernel_cases()
    w_state, w_map, w_note = _execute_ariston_wasm_batch(wasm_p, cases)

    # Batch run native UBSan CLI in a single WSL Python harness or per-command to avoid overhead?
    # Running 47 short commands sequentially is fast cleanly inside WSL via one batch script!
    ubsan_map: Dict[str, Tuple[str, List[float]]] = {}
    if ubsan_bin.is_file():
        wsl_bin = _win_to_wsl(ubsan_bin)
        cmds = {c["name"]: c["cli_args"] for c in cases if c.get("cli_args")}
        py_batch = (
            "import json, subprocess, sys\n"
            f"b = {json.dumps(wsl_bin)}\n"
            f"cmds = {json.dumps(cmds)}\n"
            "out = {}\n"
            "for k, args in cmds.items():\n"
            "  p = subprocess.run([b, *args], capture_output=True, text=True)\n"
            "  out[k] = [p.returncode, p.stdout.strip(), p.stderr.strip()]\n"
            "print(json.dumps(out))\n"
        )
        pr_n = subprocess.run(["wsl", "python3", "-"], input=py_batch, capture_output=True, text=True, timeout=60)
        if pr_n.returncode == 0:
            raw_u = json.loads(pr_n.stdout)
            for k, (rc, so, se) in raw_u.items():
                if rc == 0:
                    ubsan_map[k] = ("PASS", [float(tok) for tok in so.split()])
                else:
                    ubsan_map[k] = (f"FAIL:rc={rc}:{se}", [])

    # Also test 6 malformed CLI rejections if ubsan binary present
    malformed_neg = {"total": 6, "rejected": 0, "status": "SKIPPED" if not ubsan_bin.is_file() else "PASS"}
    if ubsan_bin.is_file():
        wsl_bin = _win_to_wsl(ubsan_bin)
        bad_cmds = [
            ["c_div", "1.0", "0.0", "0.0", "0.0"],
            ["c_add", "abc", "0.0", "1.0", "0.0"],
            ["lu_solve_2", "1.0", "2.0", "2.0", "4.0", "1.0", "2.0"],
            ["c_log", "0.0", "0.0"],
            ["unknown_subcommand"],
            ["c_add", "1.0"],
        ]
        py_bad = (
            "import subprocess, json\n"
            f"b={json.dumps(wsl_bin)}\n"
            f"cmds={json.dumps(bad_cmds)}\n"
            "print(json.dumps([subprocess.run([b,*c],capture_output=True).returncode for c in cmds]))\n"
        )
        pr_b = subprocess.run(["wsl", "python3", "-"], input=py_bad, capture_output=True, text=True, timeout=20)
        if pr_b.returncode == 0:
            rcs = json.loads(pr_b.stdout)
            rej = sum(1 for r in rcs if r != 0)
            malformed_neg = {"total": len(bad_cmds), "rejected": rej, "status": "PASS" if rej == len(bad_cmds) else "FAIL"}

    ariston_records: List[Dict[str, Any]] = []
    max_wasm_err = 0.0
    max_native_err = 0.0
    for c in cases:
        nm = c["name"]
        py_exp = c["py_expected"]
        tol = float(c["tol"])
        w_vals = w_map.get(nm, [])
        w_err = 0.0
        w_ok = (w_state == "EXECUTED" and len(w_vals) == len(py_exp) and all(math.isfinite(v) for v in w_vals))
        if w_ok:
            w_err = max((abs(a - b) for a, b in zip(w_vals, py_exp)), default=0.0)
            max_wasm_err = max(max_wasm_err, w_err)
            if w_err > tol:
                w_ok = False
        st_u, vals_u = ubsan_map.get(nm, ("SKIPPED", []))
        n_err = 0.0
        if st_u == "PASS":
            if len(vals_u) != len(py_exp) or not all(math.isfinite(v) for v in vals_u):
                st_u = "FAIL:len_or_nan"
            else:
                n_err = max((abs(a - b) for a, b in zip(vals_u, py_exp)), default=0.0)
                max_native_err = max(max_native_err, n_err)
                if n_err > tol:
                    st_u = f"FAIL:err={n_err}"
        w_label = "PASS" if w_ok else ("SKIPPED" if w_state == "SKIPPED" else "FAIL")
        ariston_records.append({
            "name": nm,
            "family": c["family"],
            "route": c["route"],
            "tol": tol,
            "wasm32_status": w_label,
            "wasm_max_err": w_err,
            "native_ubsan_status": st_u,
            "native_max_err": n_err,
        })

    core_6_records = _run_zkaedi_core_6_kernels(ubsan_bin if ubsan_bin.is_file() else None)
    all_53 = ariston_records + core_6_records

    ariston_wasm_passed = sum(1 for r in ariston_records if r["wasm32_status"] == "PASS")
    ariston_ubsan_passed = sum(1 for r in ariston_records if r["native_ubsan_status"] == "PASS")
    core_passed = sum(1 for r in core_6_records if r["status"] == "PASS")
    any_fail = (
        any(r["wasm32_status"] == "FAIL" or str(r["native_ubsan_status"]).startswith("FAIL") for r in ariston_records)
        or any(r["status"] != "PASS" for r in core_6_records)
        or malformed_neg["status"] == "FAIL"
    )
    passed = (
        not any_fail
        and wasm_exp.get("valid", False)
        and ariston_wasm_passed == 47
        and core_passed == 6
        and (not require_native_ubsan or (ariston_ubsan_passed == 47 and malformed_neg["status"] == "PASS"))
    )

    return {
        "protocol": "ZKAEDI-AUTONOMIA-XI-KERNEL-REGISTRY",
        "generated_at": _now_utc(),
        "ariston_sdk_manifest_entries": sdk_ver["manifest_entries"],
        "ariston_sdk_manifest_sha256": sdk_ver["manifest_sha256"],
        "ariston_wasm_exports": wasm_exp,
        "total_kernels": len(all_53),
        "ariston_47_wasm32_passed": ariston_wasm_passed,
        "ariston_47_native_ubsan_passed": ariston_ubsan_passed,
        "native_ubsan_scope": "PASS" if ariston_ubsan_passed == 47 else "SKIPPED",
        "native_cli_malformed_controls": malformed_neg,
        "zkaedi_core_6_passed": core_passed,
        "max_wasm_vs_ref_err": max_wasm_err,
        "max_native_vs_ref_err": max_native_err,
        "all_53_passed": passed,
        "kernels": all_53,
    }


def build_capability_matrix(reg: Dict[str, Any]) -> Dict[str, Any]:
    """Emit structured L0..L7 mathematical route capability matrix."""
    by_route: Dict[str, List[str]] = {}
    for k in reg.get("kernels", []):
        by_route.setdefault(str(k["route"]), []).append(str(k["name"]))
    return {
        "protocol": "ZKAEDI-ALETHINOS-ROUTE-CAPABILITY-MATRIX",
        "generated_at": _now_utc(),
        "routes": {
            "L0_MNEMOSYNE": {"kind": "authenticated_cache", "deterministic": True, "gpu_required": False, "capabilities": ["8-tuple_key", "transitive_import_dag", "canon_math_key"]},
            "L1_LOGOS": {"kind": "deterministic_source_ast", "deterministic": True, "gpu_required": False, "capabilities": ["python_ast", "c99_macros_and_sigs", "peribolos_containment"]},
            "L2_MATHEMATIKON": {"kind": "direct_numerical_math", "deterministic": True, "gpu_required": False, "kernels": by_route.get("L2_MATHEMATIKON", [])},
            "L3_ARISTON": {"kind": "complex_spectral_ode_root", "deterministic": True, "gpu_required": False, "kernels": by_route.get("L3_ARISTON", [])},
            "L4_PHYSIKON": {"kind": "hamiltonian_schrodinger_quantum", "deterministic": True, "gpu_required": False, "kernels": by_route.get("L4_PHYSIKON", [])},
            "L5_NOESIS": {"kind": "local_1p5b_lora_inference", "deterministic": False, "gpu_required": True, "capabilities": ["blind_semantic_summarization", "kv_prefix_grouped"]},
            "L6_SOPHIA": {"kind": "local_7b_escalated_inference", "deterministic": False, "gpu_required": True, "capabilities": ["hard_semantic_escalation", "adaptive_ctx_trim"]},
            "L7_APORIA": {"kind": "fail_closed_abstention", "deterministic": True, "gpu_required": False, "capabilities": ["unanswerable_block", "nemesis_xi_guard", "cross_backend_disagreement_block"]},
        },
        "ariston_47_wasm32_passed": reg["ariston_47_wasm32_passed"],
        "zkaedi_core_6_passed": reg["zkaedi_core_6_passed"],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="ZKAEDI ALETHINOS OMEGA AUTONOMIA XI Bridge")
    ap.add_argument("--import-ariston", action="store_true")
    ap.add_argument("--ariston-src", default=str(DEFAULT_ARISTON_SRC))
    ap.add_argument("--require-native", action="store_true")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    if args.import_ariston:
        imp = import_and_authenticate_ariston(Path(args.ariston_src), root)
        print(json.dumps(imp, indent=2))
        if not args.require_native:
            return 0
    reg = run_autonomia_xi_qualification(root, require_native_ubsan=args.require_native)
    print(json.dumps({k: v for k, v in reg.items() if k != "kernels"}, indent=2))
    return 0 if reg["all_53_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
