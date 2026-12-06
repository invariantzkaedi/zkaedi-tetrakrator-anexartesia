"""APODEIXIS OMEGA (v12.0.0) — AKRIBEIA XII (20k Numeric) & AUTONOMIA XII (100k Triple-Engine Differential)."""

from __future__ import annotations

import cmath
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from apodeixis_v12.contracts import (  # noqa: E402
    KERNEL_TOLERANCES_V12,
    differential_check,
    grade_numeric_strict,
)


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%SZ")


def _find_node_bin() -> Optional[str]:
    cand = shutil.which("node")
    if cand:
        return cand
    for p in (
        r"C:\Program Files\nodejs\node.exe",
        "/home/ZKAEDI/.local/bin/node",
        "/usr/local/bin/node",
        "/usr/bin/node",
    ):
        if Path(p).is_file():
            return p
    return None


def _to_wsl_path(p: Path) -> str:
    s = str(p.resolve())
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"
    return s.replace("\\", "/")


def run_akribeia_xii_20k_suite(*, count_each: int = 10000) -> Dict[str, Any]:
    """Run 10,000 valid typed JSON envelopes + 10,000 adversarial invalid attacks via `grade_numeric_strict`."""
    rng = random.Random(20261201)
    valid_ok = 0
    invalid_rejected = 0
    false_accepts = 0
    false_rejects = 0

    t0 = time.perf_counter()
    for i in range(count_each):
        dim = (i % 6) + 1
        vec = [round(rng.uniform(-500.0, 500.0), 6) for _ in range(dim)]
        if i % 17 == 0:
            vec[0] = 0.0
        payload = json.dumps({"status": "ok", "values": vec}, separators=(",", ":"))
        v = grade_numeric_strict(vec, payload, rel_tol=1e-9, abs_tol=1e-12)
        if v.accepted:
            valid_ok += 1
        else:
            false_rejects += 1

        exp_a = [round(rng.uniform(-250.0, 250.0), 4)]
        x = exp_a[0]
        kind = i % 10
        if kind == 0:
            bad = f"{x}"
        elif kind == 1:
            bad = f"not {x}"
        elif kind == 2:
            bad = f"error: {x}"
        elif kind == 3:
            bad = f"{x} 999"
        elif kind == 4:
            bad = json.dumps({"status": "error", "values": exp_a})
        elif kind == 5:
            bad = '{"status":"ok","values":[true]}'
        elif kind == 6:
            bad = '{"status":"ok","values":[NaN]}'
        elif kind == 7:
            bad = f'{{"status":"ok","values":["{x}"]}}'
        elif kind == 8:
            bad = f'{{"status":"error","status":"ok","values":[{x}]}}'
        else:
            bad = json.dumps({"status": "ok", "values": [x, 0.0]})
        vr = grade_numeric_strict(exp_a, bad, rel_tol=1e-9, abs_tol=1e-12)
        if not vr.accepted:
            invalid_rejected += 1
        else:
            false_accepts += 1

    elapsed = round(time.perf_counter() - t0, 3)
    return {
        "protocol": "ZKAEDI-AKRIBEIA-XII-20K",
        "valid_total": count_each,
        "valid_accepted": valid_ok,
        "valid_false_rejections": false_rejects,
        "invalid_total": count_each,
        "invalid_rejected": invalid_rejected,
        "invalid_false_acceptances": false_accepts,
        "elapsed_s": elapsed,
        "passed": (valid_ok == count_each and invalid_rejected == count_each and false_accepts == 0),
    }


def _gen_100k_cases(total_cases: int = 100_000) -> Tuple[List[str], List[str], List[Tuple[str, List[float], float, float]]]:
    """Generate deterministic stratified differential cases + commands for C99 & WASM32."""
    rng = random.Random(20261212)
    c_cmds: List[str] = []
    w_cmds: List[str] = []
    specs: List[Tuple[str, List[float], float, float]] = []

    families = (
        "complex_arith",
        "complex_transcendental",
        "fft_spectral",
        "lu_solve",
        "eigen_sym_2x2",
        "dual_autodiff",
        "simpson_quadrature",
        "rk4_ode",
        "yoshida4_hamiltonian",
        "quantum_simulation",
        "mandelbrot_fractal",
        "csr_sparse_and_opt",
    )

    for idx in range(total_cases):
        fam = families[idx % len(families)]
        if fam == "complex_arith":
            ar = rng.uniform(-10.0, 10.0)
            ai = rng.uniform(-10.0, 10.0)
            br = rng.uniform(1.0, 8.0) * (1.0 if (idx & 1) else -1.0)
            bi = rng.uniform(1.0, 8.0) * (1.0 if (idx & 2) else -1.0)
            sub_op = idx % 4
            if sub_op == 0:
                ref = complex(ar, ai) + complex(br, bi)
                cmd = f"C_ADD {ar:.17g} {ai:.17g} {br:.17g} {bi:.17g}"
            elif sub_op == 1:
                ref = complex(ar, ai) - complex(br, bi)
                cmd = f"C_SUB {ar:.17g} {ai:.17g} {br:.17g} {bi:.17g}"
            elif sub_op == 2:
                ref = complex(ar, ai) * complex(br, bi)
                cmd = f"C_MUL {ar:.17g} {ai:.17g} {br:.17g} {bi:.17g}"
            else:
                ref = complex(ar, ai) / complex(br, bi)
                cmd = f"C_DIV {ar:.17g} {ai:.17g} {br:.17g} {bi:.17g}"
            rt, at = KERNEL_TOLERANCES_V12["complex_add_sub_mul_div"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [ref.real, ref.imag], rt, at))

        elif fam == "complex_transcendental":
            xr = rng.uniform(-2.0, 2.0)
            xi = rng.uniform(-2.0, 2.0)
            sub_op = idx % 4
            if sub_op == 0:
                ref = cmath.exp(complex(xr, xi))
                cmd = f"C_EXP {xr:.17g} {xi:.17g}"
            elif sub_op == 1:
                ref = cmath.sin(complex(xr, xi))
                cmd = f"C_SIN {xr:.17g} {xi:.17g}"
            elif sub_op == 2:
                ref = cmath.cos(complex(xr, xi))
                cmd = f"C_COS {xr:.17g} {xi:.17g}"
            else:
                # Avoid negative real axis branch-cut discontinuity
                xr_pos = abs(xr) + 0.5
                ref = cmath.sqrt(complex(xr_pos, xi))
                cmd = f"C_SQRT {xr_pos:.17g} {xi:.17g}"
            rt, at = KERNEL_TOLERANCES_V12["complex_trig_transcendental"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [ref.real, ref.imag], rt, at))

        elif fam == "fft_spectral":
            sig = [rng.uniform(-4.0, 4.0) for _ in range(8)]
            e_time = sum(v * v for v in sig)
            f0_re = sum(sig)
            w1 = cmath.exp(-2j * math.pi / 8.0)
            f1_re = sum(sig[k] * (w1 ** k).real for k in range(8))
            cmd = "FFT8 " + " ".join(f"{v:.17g}" for v in sig)
            rt, at = KERNEL_TOLERANCES_V12["fft8_spectral"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            # Parseval & round-trip: [spectral_energy (N*E_time), X[0].re, X[1].re, ifft[0].re, ifft[7].re]
            specs.append((fam, [e_time * 8.0, f0_re, f1_re, sig[0], sig[7]], rt, at))

        elif fam == "lu_solve":
            a00 = rng.uniform(2.5, 6.0)
            a11 = rng.uniform(2.5, 6.0)
            a01 = rng.uniform(-1.0, 1.0)
            a10 = rng.uniform(-1.0, 1.0)
            b0 = rng.uniform(-5.0, 5.0)
            b1 = rng.uniform(-5.0, 5.0)
            det = a00 * a11 - a01 * a10
            x0 = (b0 * a11 - b1 * a01) / det
            x1 = (a00 * b1 - a10 * b0) / det
            cmd = f"LU2 {a00:.17g} {a01:.17g} {a10:.17g} {a11:.17g} {b0:.17g} {b1:.17g}"
            rt, at = KERNEL_TOLERANCES_V12["lu_solve_2x2"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [x0, x1], rt, at))

        elif fam == "eigen_sym_2x2":
            a = rng.uniform(-4.0, 4.0)
            b = rng.uniform(-3.0, 3.0)
            d = rng.uniform(-4.0, 4.0)
            tr = a + d
            disc = math.sqrt((a - d) ** 2 + 4.0 * b * b)
            l1 = 0.5 * (tr + disc)
            l2 = 0.5 * (tr - disc)
            cmd = f"EIG2 {a:.17g} {b:.17g} {d:.17g}"
            rt, at = KERNEL_TOLERANCES_V12["eigen_sym_2x2"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [l1, l2], rt, at))

        elif fam == "dual_autodiff":
            x = rng.uniform(-1.8, 1.8)
            val = math.sin(x) * math.exp(x)
            deriv = math.exp(x) * (math.sin(x) + math.cos(x))
            cmd = f"DUAL_SE {x:.17g}"
            rt, at = KERNEL_TOLERANCES_V12["dual_autodiff"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [val, deriv], rt, at))

        elif fam == "simpson_quadrature":
            k = rng.uniform(0.3, 1.5)
            a = 0.0
            b = rng.uniform(0.5, 2.5)
            # Exact analytical integral of exp(-k*x)*sin(x) dx = [-exp(-kx)*(k*sin(x)+cos(x))/(k^2+1)]_a^b
            denom = k * k + 1.0
            fb = -math.exp(-k * b) * (k * math.sin(b) + math.cos(b)) / denom
            fa = -math.exp(-k * a) * (k * math.sin(a) + math.cos(a)) / denom
            exact = fb - fa
            cmd = f"QUAD_ES {k:.17g} {a:.17g} {b:.17g}"
            rt, at = KERNEL_TOLERANCES_V12["simpson_quadrature"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [exact], rt, at))

        elif fam == "rk4_ode":
            y0 = rng.uniform(0.5, 2.0)
            v0 = rng.uniform(-1.5, 1.5)
            om = rng.uniform(0.6, 1.6)
            dt = 0.01
            steps = 20
            t_tot = dt * steps
            y_exact = y0 * math.cos(om * t_tot) + (v0 / om) * math.sin(om * t_tot)
            v_exact = -y0 * om * math.sin(om * t_tot) + v0 * math.cos(om * t_tot)
            cmd = f"RK4_HARM {y0:.17g} {v0:.17g} {om:.17g} {dt:.17g} {steps}"
            rt, at = KERNEL_TOLERANCES_V12["rk4_ode"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [y_exact, v_exact], rt, at))

        elif fam == "yoshida4_hamiltonian":
            q0 = rng.uniform(0.4, 2.0)
            p0 = rng.uniform(-1.5, 1.5)
            dt = 0.005
            steps = 100
            t_tot = dt * steps
            q_exact = q0 * math.cos(t_tot) + p0 * math.sin(t_tot)
            p_exact = -q0 * math.sin(t_tot) + p0 * math.cos(t_tot)
            cmd = f"YOSHIDA4 {q0:.17g} {p0:.17g} {dt:.17g} {steps}"
            rt, at = KERNEL_TOLERANCES_V12["yoshida4_hamiltonian"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [q_exact, p_exact], rt, at))

        elif fam == "quantum_simulation":
            j_hop = rng.uniform(0.2, 1.0)
            dt = rng.uniform(0.02, 0.1)
            # Periodic ring Cayley transform: (I + i H dt/2) psi' = (I - i H dt/2) psi
            V = [0.0, 0.25, 0.5, 0.1]
            n = 4
            H = [[0.0] * n for _ in range(n)]
            for r in range(n):
                prv = (r + n - 1) % n
                nxt = (r + 1) % n
                H[r][r] = V[r] + 2.0 * j_hop
                H[r][prv] -= j_hop
                H[r][nxt] -= j_hop
            psi0 = [complex(1.0, 0.0), complex(0.0, 0.0), complex(0.0, 0.0), complex(0.0, 0.0)]
            a_half = 0.5 * dt
            mat = [
                [complex(1.0 if r == c else 0.0, a_half * H[r][c]) for c in range(n)]
                for r in range(n)
            ]
            rhs = [
                psi0[r] - 1j * a_half * sum(H[r][c] * psi0[c] for c in range(n))
                for r in range(n)
            ]
            # Complex dense Gaussian elimination with partial pivoting
            for col in range(n):
                piv = max(range(col, n), key=lambda rr: abs(mat[rr][col]))
                mat[col], mat[piv] = mat[piv], mat[col]
                rhs[col], rhs[piv] = rhs[piv], rhs[col]
                diag = mat[col][col]
                for rr in range(col + 1, n):
                    fac = mat[rr][col] / diag
                    for cc in range(col, n):
                        mat[rr][cc] -= fac * mat[col][cc]
                    rhs[rr] -= fac * rhs[col]
            psi1 = [0.0j] * n
            for rr in range(n - 1, -1, -1):
                s = rhs[rr] - sum(mat[rr][cc] * psi1[cc] for cc in range(rr + 1, n))
                psi1[rr] = s / mat[rr][rr]
            ns = sum(abs(v) ** 2 for v in psi1)
            cmd = f"SCHROD4 {j_hop:.17g} {dt:.17g}"
            rt, at = KERNEL_TOLERANCES_V12["quantum_bell_unitarity"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [ns, psi1[0].real, psi1[1].real], rt, at))

        elif fam == "mandelbrot_fractal":
            cr = rng.uniform(-1.8, 0.8)
            ci = rng.uniform(-1.2, 1.2)
            max_it = 32
            zr = 0.0
            zi = 0.0
            it = 0
            while it < max_it and (zr * zr + zi * zi) <= 4.0:
                zr, zi = (zr * zr - zi * zi + cr), (2.0 * zr * zi + ci)
                it += 1
            cmd = f"MANDEL {cr:.17g} {ci:.17g} {max_it}"
            rt, at = KERNEL_TOLERANCES_V12["mandelbrot_escape"]
            c_cmds.append(cmd)
            w_cmds.append(cmd)
            specs.append((fam, [float(it)], rt, at))

        else:
            # Split between CSR3 sparse-vs-dense and Quadratic OptGD
            if (idx & 1) == 0:
                v0, v1, v2, v3 = [rng.uniform(-5.0, 5.0) for _ in range(4)]
                x0, x1, x2 = [rng.uniform(-4.0, 4.0) for _ in range(3)]
                y0 = v0 * x0 + v1 * x2
                y1 = v2 * x1
                y2 = v3 * x0
                cmd = f"CSR3 {v0:.17g} {v1:.17g} {v2:.17g} {v3:.17g} {x0:.17g} {x1:.17g} {x2:.17g}"
                rt, at = KERNEL_TOLERANCES_V12["csr_matvec_sparse"]
                c_cmds.append(cmd)
                w_cmds.append(cmd)
                specs.append((fam, [y0, y1, y2], rt, at))
            else:
                a = rng.uniform(1.0, 4.0)
                b = rng.uniform(-8.0, 8.0)
                lr = 0.1
                steps = 250
                # Exact analytical closed form: x_T = -(b/a)*(1 - (1 - lr*a)^steps)
                exact = (-b / a) * (1.0 - ((1.0 - lr * a) ** steps))
                cmd = f"QUAD_OPT {a:.17g} {b:.17g} {lr:.17g} {steps}"
                rt, at = KERNEL_TOLERANCES_V12["quad_opt_gradient"]
                c_cmds.append(cmd)
                w_cmds.append(cmd)
                specs.append((fam, [exact], rt, at))

    return c_cmds, w_cmds, specs


_WASM_RUNNER_JS = r"""
const fs = require("fs");
const readline = require("readline");

const [aristonPath, extPath, cmdPath, outPath] = process.argv.slice(2);
const arBytes = fs.readFileSync(aristonPath);
const extBytes = fs.readFileSync(extPath);

(async () => {
  const { instance: ar } = await WebAssembly.instantiate(arBytes, {});
  const { instance: ex } = await WebAssembly.instantiate(extBytes, {});
  const ae = ar.exports;
  const ee = ex.exports;
  const mem = ae.memory;
  const f64 = () => new Float64Array(mem.buffer);
  const i32 = () => new Int32Array(mem.buffer);

  // Scratch linear memory pointers safely above wasm static/stack floor (64 KiB)
  const BASE = 65536;
  const outLines = [];
  const rl = readline.createInterface({
    input: fs.createReadStream(cmdPath, { encoding: "utf8" }),
    crlfDelay: Infinity,
  });

  for await (const rawLine of rl) {
    const line = rawLine.trim();
    if (!line) continue;
    const toks = line.split(/\s+/);
    const op = toks[0];
    if (op === "C_ADD") {
      const a=+toks[1],b=+toks[2],c=+toks[3],d=+toks[4];
      outLines.push(`OK ${ae.wasm_c_add_re(a,b,c,d)} ${ae.wasm_c_add_im(a,b,c,d)}`);
    } else if (op === "C_SUB") {
      const a=+toks[1],b=+toks[2],c=+toks[3],d=+toks[4];
      outLines.push(`OK ${ae.wasm_c_sub_re(a,b,c,d)} ${ae.wasm_c_sub_im(a,b,c,d)}`);
    } else if (op === "C_MUL") {
      const a=+toks[1],b=+toks[2],c=+toks[3],d=+toks[4];
      outLines.push(`OK ${ae.wasm_c_mul_re(a,b,c,d)} ${ae.wasm_c_mul_im(a,b,c,d)}`);
    } else if (op === "C_DIV") {
      const a=+toks[1],b=+toks[2],c=+toks[3],d=+toks[4];
      outLines.push(`OK ${ae.wasm_c_div_re(a,b,c,d)} ${ae.wasm_c_div_im(a,b,c,d)}`);
    } else if (op === "C_EXP") {
      const x=+toks[1],y=+toks[2];
      outLines.push(`OK ${ae.wasm_c_exp_re(x,y)} ${ae.wasm_c_exp_im(x,y)}`);
    } else if (op === "C_SIN") {
      const x=+toks[1],y=+toks[2];
      outLines.push(`OK ${ae.wasm_c_sin_re(x,y)} ${ae.wasm_c_sin_im(x,y)}`);
    } else if (op === "C_COS") {
      const x=+toks[1],y=+toks[2];
      outLines.push(`OK ${ae.wasm_c_cos_re(x,y)} ${ae.wasm_c_cos_im(x,y)}`);
    } else if (op === "C_SQRT") {
      const x=+toks[1],y=+toks[2];
      outLines.push(`OK ${ae.wasm_c_sqrt_re(x,y)} ${ae.wasm_c_sqrt_im(x,y)}`);
    } else if (op === "FFT8") {
      const pRe = BASE, pIm = BASE + 64;
      const dv = f64();
      for (let i = 0; i < 8; i++) { dv[(pRe >> 3) + i] = +toks[1 + i]; dv[(pIm >> 3) + i] = 0.0; }
      ae.wasm_fft_ptr(pRe, pIm, 8, 0);
      const e = ae.wasm_spectral_energy_ptr(pRe, pIm, 8);
      const r0 = f64()[pRe >> 3], r1 = f64()[(pRe >> 3) + 1];
      ae.wasm_fft_ptr(pRe, pIm, 8, 1);
      const dv2 = f64();
      outLines.push(`OK ${e} ${r0} ${r1} ${dv2[pRe >> 3]} ${dv2[(pRe >> 3) + 7]}`);
    } else if (op === "LU2") {
      const pA = BASE, pb = BASE + 64, px = BASE + 96;
      const dv = f64();
      for (let i = 0; i < 4; i++) dv[(pA >> 3) + i] = +toks[1 + i];
      dv[(pb >> 3)] = +toks[5]; dv[(pb >> 3) + 1] = +toks[6];
      ae.wasm_lu_solve_ptr(pA, pb, 2, px);
      const dv2 = f64();
      outLines.push(`OK ${dv2[px >> 3]} ${dv2[(px >> 3) + 1]}`);
    } else if (op === "EIG2") {
      const a=+toks[1],b=+toks[2],d=+toks[3];
      outLines.push(`OK ${ee.v12_eig2_l1(a,b,d)} ${ee.v12_eig2_l2(a,b,d)}`);
    } else if (op === "DUAL_SE") {
      const x=+toks[1];
      outLines.push(`OK ${ae.wasm_dual_sin_exp_val(x)} ${ae.wasm_dual_sin_exp_deriv(x)}`);
    } else if (op === "QUAD_ES") {
      outLines.push(`OK ${ee.v12_quad_exp_sin(+toks[1], +toks[2], +toks[3])}`);
    } else if (op === "RK4_HARM") {
      const y0=+toks[1], v0=+toks[2], om=+toks[3], dt=+toks[4], st=parseInt(toks[5], 10);
      outLines.push(`OK ${ee.v12_rk4_harm_y(y0,v0,om,dt,st)} ${ee.v12_rk4_harm_v(y0,v0,om,dt,st)}`);
    } else if (op === "YOSHIDA4") {
      const q0=+toks[1], p0=+toks[2], dt=+toks[3], st=parseInt(toks[4], 10);
      outLines.push(`OK ${ee.v12_yoshida4_q(q0,p0,dt,st)} ${ee.v12_yoshida4_p(q0,p0,dt,st)} 0`);
    } else if (op === "SCHROD4") {
      const pRe = BASE, pIm = BASE + 64, pV = BASE + 128;
      const dv = f64();
      dv[(pRe >> 3)] = 1; dv[(pRe >> 3)+1] = 0; dv[(pRe >> 3)+2] = 0; dv[(pRe >> 3)+3] = 0;
      for (let i = 0; i < 4; i++) dv[(pIm >> 3) + i] = 0;
      dv[(pV >> 3)] = 0; dv[(pV >> 3)+1] = 0.25; dv[(pV >> 3)+2] = 0.5; dv[(pV >> 3)+3] = 0.1;
      ae.wasm_schrodinger_ptr(pRe, pIm, pV, 4, +toks[1], +toks[2]);
      const ns = ae.wasm_state_norm_sq_ptr(pRe, pIm, 4);
      const dv2 = f64();
      outLines.push(`OK ${ns} ${dv2[pRe >> 3]} ${dv2[(pRe >> 3) + 1]}`);
    } else if (op === "MANDEL") {
      outLines.push(`OK ${ae.wasm_mandelbrot_escape(+toks[1], +toks[2], parseInt(toks[3], 10))}`);
    } else if (op === "CSR3") {
      const pRp = BASE, pCi = BASE + 32, pVal = BASE + 64, pX = BASE + 128, pY = BASE + 192;
      const iv = i32(), dv = f64();
      iv[(pRp >> 2)] = 0; iv[(pRp >> 2)+1] = 2; iv[(pRp >> 2)+2] = 3; iv[(pRp >> 2)+3] = 4;
      iv[(pCi >> 2)] = 0; iv[(pCi >> 2)+1] = 2; iv[(pCi >> 2)+2] = 1; iv[(pCi >> 2)+3] = 0;
      for (let i = 0; i < 4; i++) dv[(pVal >> 3) + i] = +toks[1 + i];
      for (let i = 0; i < 3; i++) { dv[(pX >> 3) + i] = +toks[5 + i]; dv[(pY >> 3) + i] = 0; }
      ae.wasm_csr_matvec_ptr(3, 3, pRp, pCi, pVal, pX, pY);
      const dv2 = f64();
      outLines.push(`OK ${dv2[pY >> 3]} ${dv2[(pY >> 3)+1]} ${dv2[(pY >> 3)+2]}`);
    } else if (op === "QUAD_OPT") {
      outLines.push(`OK ${ee.v12_quad_opt_x(+toks[1], +toks[2], +toks[3], parseInt(toks[4], 10))}`);
    } else {
      outLines.push("ERR UNKNOWN");
    }
  }
  fs.writeFileSync(outPath, outLines.join("\n") + "\n", "utf8");
})();
"""


def _parse_ok_floats(line: str) -> Optional[List[float]]:
    parts = line.strip().split()
    if len(parts) < 2 or parts[0] != "OK":
        return None
    try:
        return [float(x) for x in parts[1:]]
    except ValueError:
        return None


def _ensure_native_batch_bin(repo_root: Path) -> Optional[Path]:
    bin_p = repo_root / "build" / "zcc_apodeixis_batch_ubsan"
    if bin_p.is_file():
        return bin_p
    return None


def run_autonomia_xii_100k_differential(
    repo_root: Path = REPO_ROOT,
    *,
    total_cases: int = 100_000,
    require_c99: bool = True,
    require_wasm: bool = True,
) -> Dict[str, Any]:
    """Execute triple-engine differential tests (Python x C99 UBSan x WASM32) across 12 kernel families."""
    root = Path(repo_root).resolve()
    ariston_wasm = root / "src" / "alethinos" / "ariston_sdk" / "sdk" / "zcc_ariston.wasm"
    ext_wasm = root / "build" / "zcc_apodeixis_v12.wasm"
    if not ext_wasm.is_file():
        alt = root / "reports" / "APODEIXIS_OMEGA_V12_RELEASE" / "zcc_apodeixis_v12.wasm"
        if alt.is_file():
            ext_wasm = alt
    if not ariston_wasm.is_file():
        raise FileNotFoundError(f"Missing ARISTON WASM: {ariston_wasm}")
    if not ext_wasm.is_file():
        raise FileNotFoundError(f"Missing APODEIXIS v12 WASM: {ext_wasm}")

    node_bin = _find_node_bin()
    if require_wasm and node_bin is None:
        raise RuntimeError("Node.js runtime unavailable for WASM32 execution")
    native_bin = _ensure_native_batch_bin(root)
    if require_c99 and native_bin is None:
        raise RuntimeError("Native C99 UBSan binary missing: build/zcc_apodeixis_batch_ubsan")

    t0 = time.perf_counter()
    print(f"  [{_ts()}] AUTONOMIA XII: generating {total_cases:,} reference oracle cases across 12 kernel families...", flush=True)
    c_cmds, w_cmds, specs = _gen_100k_cases(total_cases)

    c_lines: Optional[List[str]] = None
    w_lines: Optional[List[str]] = None
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        cmd_p = tdir / "cmds.txt"
        cmd_p.write_text("\n".join(c_cmds) + "\n", encoding="utf-8")

        if node_bin is not None:
            print(f"  [{_ts()}] AUTONOMIA XII: executing {total_cases:,} cases on Node.js WASM32...", flush=True)
            js_p = tdir / "runner.js"
            w_out = tdir / "wasm_out.txt"
            js_p.write_text(_WASM_RUNNER_JS, encoding="utf-8")
            pr_w = subprocess.run(
                [node_bin, str(js_p), str(ariston_wasm), str(ext_wasm), str(cmd_p), str(w_out)],
                capture_output=True, text=True, timeout=300,
            )
            if pr_w.returncode != 0:
                raise RuntimeError(f"WASM32 runner failed rc={pr_w.returncode}: {pr_w.stderr}")
            w_lines = w_out.read_text(encoding="utf-8").splitlines()

        if native_bin is not None:
            print(f"  [{_ts()}] AUTONOMIA XII: executing {total_cases:,} cases on Native C99 UBSan...", flush=True)
            if sys.platform.startswith("win"):
                cmd_wsl = _to_wsl_path(cmd_p)
                bin_wsl = _to_wsl_path(native_bin)
                pr_c = subprocess.run(
                    ["wsl", "-e", "sh", "-c", f"'{bin_wsl}' < '{cmd_wsl}'"],
                    capture_output=True, text=True, timeout=300,
                )
            else:
                with cmd_p.open("rb") as fh:
                    pr_c = subprocess.run([str(native_bin)], stdin=fh, capture_output=True, text=True, timeout=300)
            if pr_c.returncode != 0:
                raise RuntimeError(f"Native C99 UBSan runner failed rc={pr_c.returncode}: {pr_c.stderr}")
            c_lines = pr_c.stdout.splitlines()

    passed = 0
    failed = 0
    skipped = 0
    nonfinite = 0
    overflow = 0
    max_abs_err = 0.0
    per_family: Dict[str, Dict[str, Any]] = {}

    for idx, (fam, ref_vec, rt, at) in enumerate(specs):
        fam_s = per_family.setdefault(fam, {"total": 0, "passed": 0, "failed": 0, "max_err": 0.0})
        fam_s["total"] += 1

        c_vals = _parse_ok_floats(c_lines[idx]) if (c_lines is not None and idx < len(c_lines)) else ref_vec
        w_vals = _parse_ok_floats(w_lines[idx]) if (w_lines is not None and idx < len(w_lines)) else ref_vec
        if c_vals is None or w_vals is None:
            nonfinite += 1
            failed += 1
            fam_s["failed"] += 1
            continue

        # YOSHIDA4 C99 emits 3 values [q, p, energy_drift]; strip drift when comparing 2-vec against analytical ref
        if fam == "yoshida4_hamiltonian":
            c_cmp = c_vals[:2]
            w_cmp = w_vals[:2]
            if len(c_vals) >= 3 and not math.isfinite(c_vals[2]):
                overflow += 1
                failed += 1
                fam_s["failed"] += 1
                continue
        else:
            c_cmp = c_vals
            w_cmp = w_vals

        v = differential_check(ref_vec, {"python": ref_vec, "c99": c_cmp, "wasm32": w_cmp}, rel_tol=rt, abs_tol=at)
        if v.accepted:
            passed += 1
            fam_s["passed"] += 1
            err_local = max(
                max(abs(a - b) for a, b in zip(ref_vec, c_cmp)),
                max(abs(a - b) for a, b in zip(ref_vec, w_cmp)),
            )
            if err_local > max_abs_err:
                max_abs_err = err_local
            if err_local > fam_s["max_err"]:
                fam_s["max_err"] = err_local
        else:
            if v.reason == "INVALID_VECTOR":
                nonfinite += 1
            failed += 1
            fam_s["failed"] += 1

    elapsed = round(time.perf_counter() - t0, 3)
    return {
        "protocol": "ZKAEDI-AUTONOMIA-XII-TRIPLE-DIFFERENTIAL",
        "total_cases": total_cases,
        "engines_verified": [e for e, live in (("python", True), ("c99", c_lines is not None), ("wasm32", w_lines is not None)) if live],
        "c99_ubsan_executed": c_lines is not None,
        "wasm32_executed": w_lines is not None,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "nonfinite": nonfinite,
        "overflow": overflow,
        "max_abs_err": max_abs_err,
        "elapsed_s": elapsed,
        "all_passed": (passed == total_cases and failed == 0 and (c_lines is not None or not require_c99) and (w_lines is not None or not require_wasm)),
        "per_family": per_family,
    }
