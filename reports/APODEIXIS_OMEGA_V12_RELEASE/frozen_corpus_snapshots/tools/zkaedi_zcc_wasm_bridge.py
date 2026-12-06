#!/usr/bin/env python3
"""Compile freestanding C99 physics/quantum kernels with zcc.exe --target=wasm32 and verify parity."""

from __future__ import annotations

import array
import base64
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
COURTROOM_DIR = REPO_ROOT / "courtroom"
for _p in (str(COURTROOM_DIR), str(TOOLS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from quantum_walk_gate import run_1d_quantum_walk  # noqa: E402
from zkaedi_env import wsl_node_bash_cmd  # noqa: E402

ZCC_EXE = REPO_ROOT / "bin" / "zcc.exe"
WASM_SRC = REPO_ROOT / "src" / "physics" / "zkaedi_zcc_wasm_kernels.c"
BUILD_DIR = REPO_ROOT / "build"
REPORTS_DIR = REPO_ROOT / "reports"


def to_wsl_path(win_path: Path) -> str:
    resolved = win_path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    rest = resolved.as_posix().split(":", 1)[1].lstrip("/")
    return f"/mnt/{drive}/{rest}"


def _divergence(a: List[float], b: List[float]) -> Dict[str, float]:
    if len(a) != len(b) or not a:
        raise ValueError(f"Length mismatch: {len(a)} vs {len(b)}")
    l_inf = 0.0
    abs_sum = 0.0
    diff_sq = 0.0
    norm_b_sq = 0.0
    for x, y in zip(a, b):
        d = abs(x - y)
        if d > l_inf:
            l_inf = d
        abs_sum += d
        diff_sq += d * d
        norm_b_sq += y * y
    return {
        "l_inf": l_inf,
        "mae": abs_sum / len(a),
        "rel_frobenius": math.sqrt(diff_sq) / (math.sqrt(norm_b_sq) + 1e-15),
    }


def compile_wasm() -> Path:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    out_wasm = BUILD_DIR / "zkaedi_zcc_kernels.wasm"
    if not ZCC_EXE.exists():
        raise FileNotFoundError(f"zcc.exe not found at {ZCC_EXE}")
    cmd = [str(ZCC_EXE), "--target=wasm32", str(WASM_SRC), "-o", str(out_wasm)]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0 or not out_wasm.exists():
        raise RuntimeError(f"ZCC wasm32 compile failed:\n{proc.stdout}\n{proc.stderr}")
    magic = out_wasm.read_bytes()[:8]
    if magic != b"\x00asm\x01\x00\x00\x00":
        raise RuntimeError(f"Invalid WASM magic header: {magic!r}")
    return out_wasm


def _py_fp64_grover_2d(grid_l: int = 32, steps: int = 18) -> Dict[str, Any]:
    """Pure-Python FP64 2D 4-Coin AKR Grover walk reference for LxL torus."""
    s = grid_l * grid_l
    oracle = [1.0] * s
    span = 12.0
    marked = []
    for k in range(6):
        theta = (math.pi / 6.0) + k * (math.pi / 3.0)
        px = 2.10 * math.cos(theta)
        py = 2.10 * math.sin(theta)
        ix = int(round(((px + 6.0) / span) * (grid_l - 1))) % grid_l
        iy = int(round(((py + 6.0) / span) * (grid_l - 1))) % grid_l
        oracle[iy * grid_l + ix] = -1.0
        marked.append(iy * grid_l + ix)

    amp = 1.0 / (2.0 * float(grid_l))
    p0 = [amp] * s
    p1 = [amp] * s
    p2 = [amp] * s
    p3 = [amp] * s
    for _ in range(steps):
        n0 = [0.0] * s
        n1 = [0.0] * s
        n2 = [0.0] * s
        n3 = [0.0] * s
        for y in range(grid_l):
            ym = (y - 1) % grid_l
            yp = (y + 1) % grid_l
            row = y * grid_l
            row_m = ym * grid_l
            row_p = yp * grid_l
            for x in range(grid_l):
                idx = row + x
                xm = (x - 1) % grid_l
                xp = (x + 1) % grid_l
                a0, a1, a2, a3 = p0[idx], p1[idx], p2[idx], p3[idx]
                if oracle[idx] < 0.0:
                    c0, c1, c2, c3 = -a0, -a1, -a2, -a3
                else:
                    hs = 0.5 * (a0 + a1 + a2 + a3)
                    c0, c1, c2, c3 = hs - a0, hs - a1, hs - a2, hs - a3
                n0[row + xm] = c1
                n1[row + xp] = c0
                n2[row_m + x] = c3
                n3[row_p + x] = c2
        p0, p1, p2, p3 = n0, n1, n2, n3

    probs = [p0[i] * p0[i] + p1[i] * p1[i] + p2[i] * p2[i] + p3[i] * p3[i] for i in range(s)]
    return {"probs": probs, "marked": marked}


def _py_fp64_fhn_rk4(grid_l: int = 32, steps: int = 60, dt: float = 0.10) -> Dict[str, List[float]]:
    """Pure-Python FP64 4-stage RK4 reference for 2D FitzHugh-Nagumo Mode-B."""
    s = grid_l * grid_l
    u = [-1.199408] * s
    w = [-0.624260] * s
    stim = [0.0] * s
    for y in range(grid_l):
        ny = (2.0 * y / max(1, grid_l - 1)) - 1.0
        for x in range(grid_l):
            nx = (2.0 * x / max(1, grid_l - 1)) - 1.0
            idx = y * grid_l + x
            if -0.45 <= nx <= 0.15 and -0.10 <= ny <= 0.14:
                u[idx] = 1.55
            if -0.45 <= nx <= 0.15 and 0.14 < ny <= 0.38:
                w[idx] = 0.85

    def _rhs(uc: List[float], wc: List[float]):
        du = [0.0] * s
        dw = [0.0] * s
        for y in range(grid_l):
            ym = (y - 1) % grid_l
            yp = (y + 1) % grid_l
            row = y * grid_l
            row_m = ym * grid_l
            row_p = yp * grid_l
            for x in range(grid_l):
                xm = (x - 1) % grid_l
                xp = (x + 1) % grid_l
                idx = row + x
                val_u = uc[idx]
                val_w = wc[idx]
                lap = uc[row + xp] + uc[row + xm] + uc[row_p + x] + uc[row_m + x] - 4.0 * val_u
                du[idx] = 0.15 * lap + val_u - (val_u * val_u * val_u) / 3.0 - val_w + stim[idx]
                dw[idx] = 0.08 * (val_u + 0.70 - 0.80 * val_w)
        return du, dw

    for _ in range(steps):
        k1u, k1w = _rhs(u, w)
        k2u, k2w = _rhs([u[i] + 0.5 * dt * k1u[i] for i in range(s)], [w[i] + 0.5 * dt * k1w[i] for i in range(s)])
        k3u, k3w = _rhs([u[i] + 0.5 * dt * k2u[i] for i in range(s)], [w[i] + 0.5 * dt * k2w[i] for i in range(s)])
        k4u, k4w = _rhs([u[i] + dt * k3u[i] for i in range(s)], [w[i] + dt * k3w[i] for i in range(s)])
        u = [u[i] + (dt / 6.0) * (k1u[i] + 2.0 * k2u[i] + 2.0 * k3u[i] + k4u[i]) for i in range(s)]
        w = [w[i] + (dt / 6.0) * (k1w[i] + 2.0 * k2w[i] + 2.0 * k3w[i] + k4w[i]) for i in range(s)]

    return {"u": u, "w": w}


def run_wasm_node_eval(wasm_path: Path, n: int = 64, iz: int = 32, steps: int = 24, marked_node: int = 35) -> Dict[str, Any]:
    """Execute compiled WASM module in sandboxed Node vm.runInNewContext with empty imports."""
    z_val = -6.0 + 12.0 * (float(iz) / float(n - 1))
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        js_path = td_path / "run_wasm.js"
        out_json = td_path / "wasm_out.json"
        js_code = f"""
const fs = require("fs");
const vm = require("vm");
const wasmBytes = fs.readFileSync("{to_wsl_path(wasm_path)}");
const sandbox = {{
  wasmBytes,
  WebAssembly,
  Float32Array,
  Math,
  result: null,
  N: {n},
  Z_VAL: {z_val},
  STEPS: {steps},
  MARKED: {marked_node},
}};
vm.runInNewContext(`
  const mod = new WebAssembly.Module(wasmBytes);
  const inst = new WebAssembly.Instance(mod, {{}});
  const ex = inst.exports;
  const f32 = new Float32Array(ex.memory.buffer);
  // Strict ptr >= 1024 byte write floor (float index >= 1024 => byte offset 4096)
  const SLICE_BASE = 1024;
  const written = ex.zcc_eval_catalyst_slice(SLICE_BASE * 4, N, Z_VAL, 0.24, 0.80);
  const catSlice = Array.from(f32.subarray(SLICE_BASE, SLICE_BASE + N * N));

  function runQWalk(marked) {{
    const B = SLICE_BASE + N * N + 256;
    const rc = ex.zcc_qwalk_hadamard_steps(
      (B + 0 * N) * 4, (B + 1 * N) * 4, (B + 2 * N) * 4, (B + 3 * N) * 4,
      (B + 4 * N) * 4, (B + 5 * N) * 4, (B + 6 * N) * 4, (B + 7 * N) * 4,
      N, STEPS, marked
    );
    const probs = [];
    let norm = 0.0;
    for (let i = 0; i < N; i++) {{
      const lr = f32[B + 0 * N + i], li = f32[B + 1 * N + i];
      const rr = f32[B + 2 * N + i], ri = f32[B + 3 * N + i];
      const p = lr * lr + li * li + rr * rr + ri * ri;
      probs.push(p);
      norm += p;
    }}
    return {{ rc, norm, probs }};
  }}

  function runYoshidaMD() {{
    const M = 16;
    const B = SLICE_BASE + N * N + 256 + 8 * N + 256;
    for (let i = 0; i < M; i++) {{
      const ang = (i / M) * 2.0 * Math.PI;
      const r = 2.0 + 0.08 * (i % 4);
      f32[B + 0 * M + i] = r * Math.cos(ang);
      f32[B + 1 * M + i] = r * Math.sin(ang);
      f32[B + 2 * M + i] = -3.8 + 0.06 * i;
      f32[B + 3 * M + i] = 0.05 * Math.cos(ang + 1.0);
      f32[B + 4 * M + i] = 0.05 * Math.sin(ang + 1.0);
      f32[B + 5 * M + i] = 3.6;
    }}
    const rc = ex.zcc_yoshida4_md_step(
      (B + 0 * M) * 4, (B + 1 * M) * 4, (B + 2 * M) * 4,
      (B + 3 * M) * 4, (B + 4 * M) * 4, (B + 5 * M) * 4,
      (B + 6 * M) * 4,
      M, 50, 0.002, 0.24, 0.80
    );
    let sumRel = 0.0;
    for (let i = 0; i < M; i++) {{
      const e0 = f32[B + 6 * M + i];
      const et = f32[B + 7 * M + i];
      sumRel += Math.abs(et - e0) / (Math.abs(e0) + 1.0);
    }}
    return {{ rc, particles: M, steps: 50, meanRelDrift: sumRel / M }};
  }}

  function runGrover2D() {{
    const L = 32;
    const S = L * L;
    const G2D_BASE = 8192;
    const amp = 1.0 / (2.0 * L);
    for (let i = 0; i < S; i++) {{
      f32[G2D_BASE + 0 * S + i] = amp;
      f32[G2D_BASE + 1 * S + i] = amp;
      f32[G2D_BASE + 2 * S + i] = amp;
      f32[G2D_BASE + 3 * S + i] = amp;
      f32[G2D_BASE + 8 * S + i] = 1.0;
    }}
    let markedCount = 0;
    for (let k = 0; k < 6; k++) {{
      const theta = (Math.PI / 6.0) + k * (Math.PI / 3.0);
      const px = 2.10 * Math.cos(theta);
      const py = 2.10 * Math.sin(theta);
      const ix = ((Math.round(((px + 6.0) / 12.0) * (L - 1)) % L) + L) % L;
      const iy = ((Math.round(((py + 6.0) / 12.0) * (L - 1)) % L) + L) % L;
      const idx = iy * L + ix;
      if (f32[G2D_BASE + 8 * S + idx] > 0.0) {{
        f32[G2D_BASE + 8 * S + idx] = -1.0;
        markedCount += 1;
      }}
    }}
    const rc = ex.zcc_grover2d_steps(
      (G2D_BASE + 0 * S) * 4, (G2D_BASE + 1 * S) * 4, (G2D_BASE + 2 * S) * 4, (G2D_BASE + 3 * S) * 4,
      (G2D_BASE + 4 * S) * 4, (G2D_BASE + 5 * S) * 4, (G2D_BASE + 6 * S) * 4, (G2D_BASE + 7 * S) * 4,
      (G2D_BASE + 8 * S) * 4, L, 18
    );
    const probs = [];
    let norm = 0.0, markedProb = 0.0;
    for (let i = 0; i < S; i++) {{
      const a0 = f32[G2D_BASE + 0 * S + i], a1 = f32[G2D_BASE + 1 * S + i];
      const a2 = f32[G2D_BASE + 2 * S + i], a3 = f32[G2D_BASE + 3 * S + i];
      const p = a0 * a0 + a1 * a1 + a2 * a2 + a3 * a3;
      probs.push(p);
      norm += p;
      if (f32[G2D_BASE + 8 * S + i] < 0.0) markedProb += p;
    }}
    const unif = markedCount / S;
    return {{ rc, L, steps: 18, norm, probs, markedProb, ampFactor: markedProb / unif }};
  }}

  function runFhnRk4() {{
    const L = 32;
    const S = L * L;
    const FHN_BASE = 18432;
    for (let y = 0; y < L; y++) {{
      const ny = (2.0 * y / (L - 1)) - 1.0;
      for (let x = 0; x < L; x++) {{
        const nx = (2.0 * x / (L - 1)) - 1.0;
        const idx = y * L + x;
        let u0 = -1.199408, w0 = -0.624260;
        if (nx >= -0.45 && nx <= 0.15 && ny >= -0.10 && ny <= 0.14) u0 = 1.55;
        if (nx >= -0.45 && nx <= 0.15 && ny > 0.14 && ny <= 0.38) w0 = 0.85;
        f32[FHN_BASE + 0 * S + idx] = u0;
        f32[FHN_BASE + 1 * S + idx] = w0;
        f32[FHN_BASE + 2 * S + idx] = 0.0;
      }}
    }}
    const rc = ex.zcc_fhn_rk4_steps(
      (FHN_BASE + 0 * S) * 4,
      (FHN_BASE + 1 * S) * 4,
      (FHN_BASE + 2 * S) * 4,
      (FHN_BASE + 3 * S) * 4,
      L, 60, 0.10
    );
    const u = Array.from(f32.subarray(FHN_BASE + 0 * S, FHN_BASE + 1 * S));
    const w = Array.from(f32.subarray(FHN_BASE + 1 * S, FHN_BASE + 2 * S));
    return {{ rc, L, steps: 60, u, w }};
  }}

  result = {{
    written,
    catSlice,
    qwClean: runQWalk(-1),
    qwMarked: runQWalk(MARKED),
    yoshidaMd: runYoshidaMD(),
    grover2d: runGrover2D(),
    fhn: runFhnRk4(),
  }};
`, sandbox, {{ timeout: 5000 }});
fs.writeFileSync("{to_wsl_path(out_json)}", JSON.stringify(sandbox.result));
"""
        js_path.write_text(js_code, encoding="utf-8")
        proc = subprocess.run(
            wsl_node_bash_cmd(to_wsl_path(js_path)),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        if proc.returncode != 0 or not out_json.exists():
            raise RuntimeError(f"WSL Node WASM execution failed:\n{proc.stdout}\n{proc.stderr}")
        return json.loads(out_json.read_text(encoding="utf-8"))


def run_wasm_parity_check(n: int = 64, iz: int = 32, steps: int = 24, marked_node: int = 35) -> Dict[str, Any]:
    wasm_path = compile_wasm()
    wasm_bytes = wasm_path.read_bytes()
    wasm_b64 = base64.b64encode(wasm_bytes).decode("ascii")
    wasm_sha = hashlib.sha256(wasm_bytes).hexdigest()

    # Ensure AVX-512 reference grid exists with matching n^3 shape
    avx_bin = BUILD_DIR / "avx512_catalyst_grid.bin"
    arr = array.array("f")
    if avx_bin.exists():
        arr.frombytes(avx_bin.read_bytes())
    if len(arr) != n * n * n:
        from zkaedi_tri_silicon_catalyst_cross_val import run_cpu_avx512_catalyst

        run_cpu_avx512_catalyst(grid_size=n, repeats=2)
        arr = array.array("f")
        arr.frombytes(avx_bin.read_bytes())
    off = iz * n * n
    avx_slice = list(arr[off : off + n * n])

    node_res = run_wasm_node_eval(wasm_path, n=n, iz=iz, steps=steps, marked_node=marked_node)
    cat_div = _divergence(node_res["catSlice"], avx_slice)

    fp64_clean = run_1d_quantum_walk(num_nodes=n, steps=steps, marked_nodes=None)
    fp64_marked = run_1d_quantum_walk(num_nodes=n, steps=steps, marked_nodes=[marked_node])

    qw_clean_div = _divergence(node_res["qwClean"]["probs"], fp64_clean["probs"])
    qw_marked_div = _divergence(node_res["qwMarked"]["probs"], fp64_marked["probs"])
    qw_clean_drift = abs(float(node_res["qwClean"]["norm"]) - 1.0)
    qw_marked_drift = abs(float(node_res["qwMarked"]["norm"]) - 1.0)
    ymd_res = node_res["yoshidaMd"]
    ymd_drift = float(ymd_res["meanRelDrift"])

    g2d_res = node_res["grover2d"]
    fp64_g2d = _py_fp64_grover_2d(grid_l=int(g2d_res["L"]), steps=int(g2d_res["steps"]))
    g2d_div = _divergence(g2d_res["probs"], fp64_g2d["probs"])
    g2d_drift = abs(float(g2d_res["norm"]) - 1.0)

    fhn_res = node_res["fhn"]
    fp64_fhn = _py_fp64_fhn_rk4(grid_l=int(fhn_res["L"]), steps=int(fhn_res["steps"]), dt=0.10)
    fhn_u_div = _divergence(fhn_res["u"], fp64_fhn["u"])
    fhn_w_div = _divergence(fhn_res["w"], fp64_fhn["w"])
    u_mean = sum(fhn_res["u"]) / len(fhn_res["u"])
    fhn_u_std = math.sqrt(sum((v - u_mean) ** 2 for v in fhn_res["u"]) / len(fhn_res["u"]))

    ok = (
        cat_div["rel_frobenius"] < 1e-4
        and qw_clean_div["rel_frobenius"] < 1e-4
        and qw_marked_div["rel_frobenius"] < 1e-4
        and g2d_div["rel_frobenius"] < 1e-4
        and fhn_u_div["rel_frobenius"] < 1e-4
        and fhn_w_div["rel_frobenius"] < 1e-4
        and fhn_u_std > 0.2
        and qw_clean_drift < 1e-5
        and qw_marked_drift < 1e-5
        and g2d_drift < 1e-5
        and ymd_drift < 1e-4
    )

    receipt: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "compiler": "zcc.exe --target=wasm32",
        "wasm_path": wasm_path.relative_to(REPO_ROOT).as_posix(),
        "wasm_bytes": len(wasm_bytes),
        "wasm_sha256": wasm_sha,
        "wasm_base64": wasm_b64,
        "catalyst_slice": {
            "grid_size": n,
            "iz": iz,
            "rel_frobenius": cat_div["rel_frobenius"],
            "l_inf": cat_div["l_inf"],
            "mae": cat_div["mae"],
        },
        "quantum_walk_clean": {
            "nodes": n,
            "steps": steps,
            "norm_drift": qw_clean_drift,
            "rel_frobenius": qw_clean_div["rel_frobenius"],
            "l_inf": qw_clean_div["l_inf"],
        },
        "quantum_walk_marked": {
            "nodes": n,
            "steps": steps,
            "marked_node": marked_node,
            "norm_drift": qw_marked_drift,
            "rel_frobenius": qw_marked_div["rel_frobenius"],
            "l_inf": qw_marked_div["l_inf"],
        },
        "yoshida_md_wasm": {
            "particles": ymd_res["particles"],
            "steps": ymd_res["steps"],
            "mean_rel_energy_drift": ymd_drift,
        },
        "grover_2d_wasm": {
            "grid_L": g2d_res["L"],
            "steps": g2d_res["steps"],
            "norm_drift": g2d_drift,
            "rel_frobenius": g2d_div["rel_frobenius"],
            "l_inf": g2d_div["l_inf"],
            "amplification_factor": float(g2d_res["ampFactor"]),
        },
        "fhn_rk4_wasm": {
            "grid_L": fhn_res["L"],
            "steps": fhn_res["steps"],
            "rel_frobenius_u": fhn_u_div["rel_frobenius"],
            "rel_frobenius_w": fhn_w_div["rel_frobenius"],
            "l_inf_u": fhn_u_div["l_inf"],
            "u_std": fhn_u_std,
        },
        "status": "PASS" if ok else "FAIL",
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / "ZCC_WASM32_PARITY_RECEIPT.json"
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


def main() -> int:
    r = run_wasm_parity_check()
    print("=" * 72)
    print(f"ZCC WASM32 PARITY VERIFICATION ({r['wasm_bytes']} bytes, sha256={r['wasm_sha256'][:16]}...)")
    print("=" * 72)
    cs = r["catalyst_slice"]
    qc = r["quantum_walk_clean"]
    qm = r["quantum_walk_marked"]
    ym = r["yoshida_md_wasm"]
    g2 = r["grover_2d_wasm"]
    fh = r["fhn_rk4_wasm"]
    print(f"  Catalyst Slice (iz={cs['iz']}) : RelFrob={cs['rel_frobenius']:.3e}, L_inf={cs['l_inf']:.3e}")
    print(f"  QWalk Clean (64, 24)  : RelFrob={qc['rel_frobenius']:.3e}, drift={qc['norm_drift']:.3e}")
    print(f"  QWalk Marked (m={qm['marked_node']})  : RelFrob={qm['rel_frobenius']:.3e}, drift={qm['norm_drift']:.3e}")
    print(f"  Yoshida-4 MD ({ym['particles']}p,{ym['steps']}s): mean_rel_energy_drift={ym['mean_rel_energy_drift']:.3e}")
    print(f"  Grover-2D ({g2['grid_L']}x{g2['grid_L']},{g2['steps']}s)  : RelFrob={g2['rel_frobenius']:.3e}, amp={g2['amplification_factor']:.2f}x")
    print(f"  FHN RK4 ({fh['grid_L']}x{fh['grid_L']},{fh['steps']}s)    : RelFrob_u={fh['rel_frobenius_u']:.3e}, u_std={fh['u_std']:.3f}")
    print(f"  Status                : {r['status']}")
    return 0 if r["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
