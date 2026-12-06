#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
ZKAEDI PRIME OMEGA // QUAD-FABRIC CATALYST POTENTIAL CROSS-VALIDATION
Biomimetic [Mo2Fe6S8C] Solid-State Electrocatalyst 3D Potential & Force Field
Heterogeneous Compute Parity & Hardware Validation:
  1. AMD Zen 5 AVX-512 FMA + OpenMP (WSL C99 kernel)
  2. NVIDIA RTX 5070 Laptop GPU (CUDA Eager PyTorch worker)
  3. NVIDIA RTX 5070 Laptop GPU (Fused Triton 3.6 sm_120 kernel)
  4. Windows DirectML Device 1 (AMD Radeon Graphics ONNX Runtime DirectML)
  5. Physical AMD XDNA 2 Krackan NPU (DXCore + XRT xrt-smi validate)
===============================================================================
"""

from __future__ import annotations

import argparse
import array
import hashlib
import json
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_env import wsl_python_bash_cmd  # noqa: E402

OUTPUT_DIR = REPO_ROOT / "reports"
MODELS_DIR = REPO_ROOT / "models"
BUILD_DIR = REPO_ROOT / "build"

COULOMB_K = 14.39965
EPS_S2 = 0.25
OVERPOTENTIAL_ETA = 0.24
BOX_MIN = -6.0
BOX_MAX = 6.0
BARRIER_EA = 0.80

WIN_DML_PYTHON = REPO_ROOT / ".venv-dml" / "Scripts" / "python.exe"


def to_wsl_path(win_path: Path) -> str:
    """Convert a Windows path like X:\\repo\\foo to /mnt/x/repo/foo."""
    resolved = win_path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    rest = resolved.as_posix().split(":", 1)[1].lstrip("/")
    return f"/mnt/{drive}/{rest}"


def classify_parity_verdict(div: Dict[str, Any], tol: float = 1e-4) -> str:
    """Classify pairwise numerical parity strictly from measured error metrics."""
    l_inf = div.get("l_inf_divergence_ev")
    mae = div.get("mean_absolute_error_ev")
    rel_frob = div.get("relative_frobenius_norm")
    for val in (l_inf, mae, rel_frob):
        if val is None or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            return "DIVERGENT (NON-FINITE)"
    if float(l_inf) == 0.0 and float(mae) == 0.0 and float(rel_frob) == 0.0:
        return "BIT-EXACT"
    if float(rel_frob) < tol:
        return f"WITHIN_TOL (<{tol:.0e})"
    return "DIVERGENT (FAIL)"


def read_f32_grid(bin_path: Path) -> List[float]:
    arr = array.array("f")
    arr.frombytes(bin_path.read_bytes())
    return list(arr)


def compute_numerical_divergence(grid_a: List[float], grid_b: List[float]) -> Dict[str, float]:
    """Compute exact L_inf, MAE, and Relative Frobenius divergence (Rule NV-2)."""
    if len(grid_a) != len(grid_b) or not grid_a:
        raise ValueError(f"Grid length mismatch: {len(grid_a)} vs {len(grid_b)}")
    l_inf = 0.0
    abs_sum = 0.0
    diff_sq = 0.0
    norm_b_sq = 0.0
    for a, b in zip(grid_a, grid_b):
        d = abs(a - b)
        if d > l_inf:
            l_inf = d
        abs_sum += d
        diff_sq += d * d
        norm_b_sq += b * b
    mae = abs_sum / len(grid_a)
    rel_frob = math.sqrt(diff_sq) / (math.sqrt(norm_b_sq) + 1e-15)
    return {
        "l_inf_divergence_ev": l_inf,
        "mean_absolute_error_ev": mae,
        "relative_frobenius_norm": rel_frob,
    }


def ensure_avx512_binary() -> Path:
    """Compile src/physics/zkaedi_catalyst_potential_avx512.c in WSL if missing or stale."""
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    src = REPO_ROOT / "src" / "physics" / "zkaedi_catalyst_potential_avx512.c"
    bin_path = BUILD_DIR / "zkaedi_catalyst_potential_avx512"
    if not bin_path.exists() or src.stat().st_mtime > bin_path.stat().st_mtime:
        cmd = [
            "wsl",
            "gcc",
            "-O3",
            "-march=native",
            "-mavx512f",
            "-mfma",
            "-fopenmp",
            to_wsl_path(src),
            "-lm",
            "-o",
            to_wsl_path(bin_path),
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"Failed to compile AVX-512 kernel:\n{proc.stderr}")
    return bin_path


def run_cpu_avx512_catalyst(grid_size: int = 64, repeats: int = 10) -> Dict[str, Any]:
    """Execute the Zen 5 AVX-512 FMA + OpenMP C99 kernel via WSL."""
    bin_path = ensure_avx512_binary()
    out_bin = BUILD_DIR / "avx512_catalyst_grid.bin"
    cmd = ["wsl", to_wsl_path(bin_path), str(grid_size), str(repeats), to_wsl_path(out_bin)]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0 or "ZEN5_AVX512_CATALYST_PASS" not in proc.stdout:
        raise RuntimeError(f"AVX-512 kernel failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}")

    kv: Dict[str, str] = {}
    for line in proc.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            kv[k.strip()] = v.strip()

    raw_bytes = out_bin.read_bytes()
    grid = read_f32_grid(out_bin)
    return {
        "platform": f"AMD Ryzen AI 7 350 Zen 5 ({kv.get('MODE', 'AVX512')}, {kv.get('THREADS', '?')} threads)",
        "throughput_mvs": float(kv["THROUGHPUT_MVS"]),
        "elapsed_seconds": float(kv["ELAPSED_SEC"]),
        "min_potential_ev": float(kv["MIN_EV"]),
        "max_potential_ev": float(kv["MAX_EV"]),
        "mean_potential_ev": float(kv["MEAN_EV"]),
        "grid": grid,
        "bin_path": out_bin,
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "status": "PASS",
    }


def run_gpu_cuda_catalyst(grid_size: int = 64, repeats: int = 10) -> Dict[str, Any]:
    """Execute the RTX 5070 CUDA potential & force-field worker via WSL."""
    worker = REPO_ROOT / "tools" / "zkaedi_catalyst_gpu_worker.py"
    out_bin = BUILD_DIR / "cuda_catalyst_grid.bin"
    out_json = BUILD_DIR / "cuda_metrics.json"
    out_slices = BUILD_DIR / "cuda_slices.json"
    cmd = wsl_python_bash_cmd(
        to_wsl_path(worker),
        [
            "--grid-size",
            str(grid_size),
            "--repeats",
            str(repeats),
            "--out-bin",
            to_wsl_path(out_bin),
            "--out-json",
            to_wsl_path(out_json),
            "--out-slices",
            to_wsl_path(out_slices),
        ],
    )
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"CUDA worker failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}")

    metrics = json.loads(out_json.read_text(encoding="utf-8"))
    metrics["grid"] = read_f32_grid(out_bin)
    metrics["bin_path"] = out_bin
    metrics["slices_path"] = out_slices
    return metrics


def run_gpu_triton_catalyst(grid_size: int = 64, repeats: int = 10) -> Dict[str, Any]:
    """Execute the fused Triton 3.6 sm_120 RTX 5070 worker via WSL."""
    worker = REPO_ROOT / "tools" / "zkaedi_catalyst_triton_worker.py"
    out_bin = BUILD_DIR / "triton_catalyst_grid.bin"
    out_json = BUILD_DIR / "triton_metrics.json"
    cmd = wsl_python_bash_cmd(
        to_wsl_path(worker),
        [
            "--grid-size",
            str(grid_size),
            "--repeats",
            str(repeats),
            "--out-bin",
            to_wsl_path(out_bin),
            "--out-json",
            to_wsl_path(out_json),
        ],
        with_triton_include=True,
    )
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"Triton worker failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}")

    metrics = json.loads(out_json.read_text(encoding="utf-8"))
    metrics["grid"] = read_f32_grid(out_bin)
    metrics["bin_path"] = out_bin
    return metrics


def run_dml_catalyst(grid_size: int = 64, repeats: int = 5, device_id: int = 1) -> Dict[str, Any]:
    """Execute the Windows DirectML ONNX worker on the selected hardware adapter."""
    if not WIN_DML_PYTHON.exists():
        raise RuntimeError(f"DirectML venv Python not found: {WIN_DML_PYTHON}")
    onnx_path = MODELS_DIR / f"catalyst_potential_{grid_size}.onnx"
    if not onnx_path.exists():
        raise FileNotFoundError(f"ONNX model not found for grid_size={grid_size}: {onnx_path}")

    worker = REPO_ROOT / "tools" / "zkaedi_catalyst_dml_worker.py"
    out_bin = BUILD_DIR / "dml_catalyst_grid.bin"
    out_json = BUILD_DIR / "dml_metrics.json"
    cmd = [
        str(WIN_DML_PYTHON),
        str(worker),
        "--grid-size",
        str(grid_size),
        "--repeats",
        str(repeats),
        "--onnx-path",
        str(onnx_path),
        "--device-id",
        str(device_id),
        "--out-bin",
        str(out_bin),
        "--out-json",
        str(out_json),
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"DirectML worker failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}")

    metrics = json.loads(out_json.read_text(encoding="utf-8"))
    metrics["grid"] = read_f32_grid(out_bin)
    metrics["bin_path"] = out_bin
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Quad-Fabric Catalyst Potential Cross-Validation")
    parser.add_argument("--grid-size", type=int, default=64, help="Grid dimension N (default 64)")
    parser.add_argument("--repeats", type=int, default=10, help="Benchmark repeats")
    parser.add_argument("--dml-device-id", type=int, default=1, help="DirectML DXGI adapter index (default 1)")
    parser.add_argument("--skip-html", action="store_true", help="Skip generating HTML explorer")
    parser.add_argument("--skip-npu-probe", action="store_true", help="Skip running live XDNA 2 NPU probe")
    args = parser.parse_args()

    n = args.grid_size
    repeats = args.repeats
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("ZKAEDI PRIME OMEGA // QUAD-FABRIC CATALYST POTENTIAL CROSS-VALIDATION")
    print("Biomimetic [Mo2Fe6S8C] Solid-State Electrocatalyst 3D Potential & Force Field")
    print("=" * 80)
    print(f"[*] Spatial Grid Size : {n} x {n} x {n} ({n**3:,} voxels)")
    print(f"[*] Reaction Pocket   : [-6.0 A, +6.0 A]^3 | Barrier Ea: {BARRIER_EA} eV")
    print(f"[*] Overpotential Bias: eta = {OVERPOTENTIAL_ETA} V")
    print("=" * 80)

    # Strictly sequential GPU execution: never overlap RTX 5070 CUDA and Triton.
    res_cpu = run_cpu_avx512_catalyst(grid_size=n, repeats=repeats)
    res_gpu = run_gpu_cuda_catalyst(grid_size=n, repeats=repeats)
    res_triton = run_gpu_triton_catalyst(grid_size=n, repeats=repeats)
    res_dml = run_dml_catalyst(grid_size=n, repeats=max(3, repeats // 2), device_id=args.dml_device_id)

    npu_receipt: Dict[str, Any] | None = None
    if not args.skip_npu_probe:
        from zkaedi_xdna2_npu_probe import run_xdna2_probe

        npu_receipt = run_xdna2_probe()

    triton_speedup = res_triton["throughput_mvs"] / max(res_gpu["throughput_mvs"], 1e-9)
    aggregate_mvs = res_cpu["throughput_mvs"] + res_triton["throughput_mvs"] + res_dml["throughput_mvs"]
    aggregate_gvs = aggregate_mvs / 1000.0

    print("\n" + "-" * 80)
    print("SECTION 1: INDIVIDUAL SILICON SUBSTRATE BENCHMARK RESULTS")
    print("-" * 80)
    print(f"1. CPU (AVX-512): {res_cpu['platform']}")
    print(f"   Throughput : {res_cpu['throughput_mvs']:,.2f} MVS | Range: [{res_cpu['min_potential_ev']:.4f}, {res_cpu['max_potential_ev']:.4f}] eV")
    print(f"2. GPU (Eager)  : {res_gpu['platform']}")
    print(f"   Throughput : {res_gpu['throughput_mvs']:,.2f} MVS | Peak Force: {res_gpu['peak_force_ev_angstrom']:.4f} eV/A")
    print(f"3. GPU (Triton) : {res_triton['platform']}")
    print(f"   Throughput : {res_triton['throughput_mvs']:,.2f} MVS ({res_triton['throughput_gvs']:.3f} GVS) | Speedup vs Eager: {triton_speedup:.1f}x")
    print(f"4. DML (iGPU)   : {res_dml['platform']}")
    print(f"   Throughput : {res_dml['throughput_mvs']:,.2f} MVS | Providers: {res_dml['active_providers']}")
    if npu_receipt:
        dev = npu_receipt["device"]
        gemm_d = npu_receipt["validate_tests"].get("gemm", {}).get("details", "")
        lat_d = npu_receipt["validate_tests"].get("latency", {}).get("details", "")
        print(f"5. NPU (XDNA 2) : [{dev['bdf']}] {dev['name']} (FW {dev['firmware_version']})")
        print(f"   Status     : {npu_receipt['status']} | {gemm_d} | {lat_d}")
    print(f"\nAGGREGATE HETEROGENEOUS THROUGHPUT (Zen5 + Triton sm_120 + DML): {aggregate_mvs:,.2f} MVS ({aggregate_gvs:.3f} GVS)")

    div_cpu_gpu = compute_numerical_divergence(res_cpu["grid"], res_gpu["grid"])
    div_cpu_dml = compute_numerical_divergence(res_cpu["grid"], res_dml["grid"])
    div_gpu_dml = compute_numerical_divergence(res_gpu["grid"], res_dml["grid"])
    div_cpu_tri = compute_numerical_divergence(res_cpu["grid"], res_triton["grid"])
    div_gpu_tri = compute_numerical_divergence(res_gpu["grid"], res_triton["grid"])

    all_divs = {
        "cpu_vs_gpu": div_cpu_gpu,
        "cpu_vs_npu": div_cpu_dml,
        "gpu_vs_npu": div_gpu_dml,
        "cpu_vs_triton": div_cpu_tri,
        "gpu_vs_triton": div_gpu_tri,
    }
    for d in all_divs.values():
        d["verdict"] = classify_parity_verdict(d)

    print("\n" + "-" * 80)
    print("SECTION 2: NUMERICAL DIVERGENCE & CROSS-VALIDATION MATRIX")
    print("-" * 80)
    labels = (
        ("Zen 5 CPU vs RTX 5070 Eager", div_cpu_gpu),
        ("Zen 5 CPU vs DirectML", div_cpu_dml),
        ("RTX 5070 Eager vs DirectML", div_gpu_dml),
        ("Zen 5 CPU vs Triton sm_120", div_cpu_tri),
        ("RTX 5070 Eager vs Triton", div_gpu_tri),
    )
    for label, d in labels:
        print(f"  {label:<28} L_inf={d['l_inf_divergence_ev']:.6e} MAE={d['mean_absolute_error_ev']:.6e} RelFrob={d['relative_frobenius_norm']:.6e} -> {d['verdict']}")

    span_ev = res_gpu["max_potential_ev"] - res_gpu["min_potential_ev"]
    physics_ok = span_ev > 10.0 and res_gpu["peak_force_ev_angstrom"] > 0.0
    parity_ok = all(not d["verdict"].startswith("DIVERGENT") for d in all_divs.values())
    npu_ok = True if npu_receipt is None else (npu_receipt.get("status") == "PASS")
    all_pass = physics_ok and parity_ok and npu_ok

    receipt_data: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "catalyst_target": "Biomimetic [Mo2Fe6S8C] Solid-State Electrocatalyst",
        "grid_dimensions": [n, n, n],
        "total_voxels": n ** 3,
        "reaction_barrier_ea_ev": BARRIER_EA,
        "overpotential_eta_v": OVERPOTENTIAL_ETA,
        "cpu_substrate": {k: v for k, v in res_cpu.items() if k not in ("grid", "bin_path")},
        "gpu_substrate": {k: v for k, v in res_gpu.items() if k not in ("grid", "bin_path", "slices_path")},
        "triton_substrate": {k: v for k, v in res_triton.items() if k not in ("grid", "bin_path")},
        "triton_vs_eager_speedup": triton_speedup,
        "npu_substrate": {k: v for k, v in res_dml.items() if k not in ("grid", "bin_path")},
        "xdna2_npu_substrate": npu_receipt,
        "aggregate_throughput_mvs": aggregate_mvs,
        "aggregate_throughput_gvs": aggregate_gvs,
        "cross_validation_divergences": all_divs,
        "physics_invariants_ok": physics_ok,
        "overall_verdict": "TRI_SILICON_CATALYST_PARITY_GREEN" if all_pass else "TRI_SILICON_RED",
    }

    receipt_path = OUTPUT_DIR / "TRI_SILICON_CATALYST_CROSS_VAL_RECEIPT.json"
    receipt_path.write_text(json.dumps(receipt_data, indent=2), encoding="utf-8")

    report_path = OUTPUT_DIR / "TRI_SILICON_CATALYST_CROSS_VAL_REPORT.md"
    max_frob = max(d["relative_frobenius_norm"] for d in all_divs.values())
    npu_row = ""
    if npu_receipt:
        vt = npu_receipt["validate_tests"]
        npu_row = (
            f"| **XDNA 2 NPU (XRT)** | [{npu_receipt['device']['bdf']}] {npu_receipt['device']['name']} | "
            f"{vt.get('gemm', {}).get('details', 'N/A')} / {vt.get('latency', {}).get('details', 'N/A')} | "
            f"Native AIE2P XRT | {npu_receipt['status']} |\n"
        )
    report_path.write_text(
        f"""# ZKAEDI PRIME // QUAD-FABRIC CATALYST POTENTIAL CROSS-VALIDATION REPORT

**Target Cluster**: Biomimetic $[Mo_2Fe_6S_8C]$ Solid-State Electrocatalyst (17 atoms)  
**Spatial Grid**: {n} x {n} x {n} ({n**3:,} voxels) across $[-6.0\\text{{ A}}, +6.0\\text{{ A}}]^3$  
**Thermodynamic Invariant**: Activation Barrier $E_a = {BARRIER_EA}\\text{{ eV}}$, Overpotential $\\eta = {OVERPOTENTIAL_ETA}\\text{{ V}}$  
**Overall Verdict**: **`{receipt_data['overall_verdict']}`**

## 1. Heterogeneous Compute Throughput

| Substrate | Architecture | Throughput | Potential Range (eV) | Status |
| :--- | :--- | :--- | :--- | :--- |
| **CPU (WSL AVX-512)** | {res_cpu['platform']} | {res_cpu['throughput_mvs']:,.2f} MVS | [{res_cpu['min_potential_ev']:.4f}, {res_cpu['max_potential_ev']:.4f}] | PASS |
| **GPU (Eager CUDA)** | {res_gpu['platform']} | {res_gpu['throughput_mvs']:,.2f} MVS | [{res_gpu['min_potential_ev']:.4f}, {res_gpu['max_potential_ev']:.4f}] | PASS |
| **GPU (Triton sm_120)** | {res_triton['platform']} | **{res_triton['throughput_mvs']:,.2f} MVS ({res_triton['throughput_gvs']:.3f} GVS, {triton_speedup:.1f}x)** | [{res_triton['min_potential_ev']:.4f}, {res_triton['max_potential_ev']:.4f}] | PASS |
| **DML (Windows DirectML)** | {res_dml['platform']} | {res_dml['throughput_mvs']:,.2f} MVS | [{res_dml['min_potential_ev']:.4f}, {res_dml['max_potential_ev']:.4f}] | PASS |
{npu_row}| **Heterogeneous Aggregate** | **Zen 5 + Triton sm_120 + DML** | **{aggregate_mvs:,.2f} MVS ({aggregate_gvs:.3f} GVS)** | — | **SATURATED** |

## 2. Cross-Validation Parity Matrix (Rules NV-1 & NV-2)

| Silicon Pair | $L_\\infty$ Divergence (eV) | Mean Absolute Error (eV) | Relative Frobenius Norm | Parity Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **CPU vs Eager GPU** | `{div_cpu_gpu['l_inf_divergence_ev']:.6e}` | `{div_cpu_gpu['mean_absolute_error_ev']:.6e}` | `{div_cpu_gpu['relative_frobenius_norm']:.6e}` | **{div_cpu_gpu['verdict']}** |
| **CPU vs DirectML** | `{div_cpu_dml['l_inf_divergence_ev']:.6e}` | `{div_cpu_dml['mean_absolute_error_ev']:.6e}` | `{div_cpu_dml['relative_frobenius_norm']:.6e}` | **{div_cpu_dml['verdict']}** |
| **Eager GPU vs DirectML** | `{div_gpu_dml['l_inf_divergence_ev']:.6e}` | `{div_gpu_dml['mean_absolute_error_ev']:.6e}` | `{div_gpu_dml['relative_frobenius_norm']:.6e}` | **{div_gpu_dml['verdict']}** |
| **CPU vs Triton sm_120** | `{div_cpu_tri['l_inf_divergence_ev']:.6e}` | `{div_cpu_tri['mean_absolute_error_ev']:.6e}` | `{div_cpu_tri['relative_frobenius_norm']:.6e}` | **{div_cpu_tri['verdict']}** |
| **Eager GPU vs Triton sm_120** | `{div_gpu_tri['l_inf_divergence_ev']:.6e}` | `{div_gpu_tri['mean_absolute_error_ev']:.6e}` | `{div_gpu_tri['relative_frobenius_norm']:.6e}` | **{div_gpu_tri['verdict']}** |

## 3. Physical Invariant Summary

* **Adsorption Force**: Peak electrocatalytic force $|\\mathbf{{F}}_{{max}}| = {res_gpu['peak_force_ev_angstrom']:.4f}\\text{{ eV/A}}$
* **Silicon Parity**: Maximum relative Frobenius error across all 5 cross-fabric comparisons is **`{max_frob:.4e}`** (threshold $< 1.0 \\times 10^{{-4}}$).
""",
        encoding="utf-8",
    )

    if not args.skip_html:
        from build_catalyst_explorer_html import build_explorer_html

        html_out = OUTPUT_DIR / "catalyst_tri_silicon_explorer.html"
        build_explorer_html(
            receipt_path=receipt_path,
            cpu_bin=res_cpu["bin_path"],
            gpu_bin=res_gpu["bin_path"],
            dml_bin=res_dml["bin_path"],
            out_html=html_out,
            slices_json=res_gpu.get("slices_path"),
        )
        print(f"[+] Explorer HTML Saved : {html_out}")

    print(f"[+] Receipt Saved       : {receipt_path}")
    print(f"[+] Report Saved        : {report_path}")
    print(f"[+] Final Verdict       : {receipt_data['overall_verdict']}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
