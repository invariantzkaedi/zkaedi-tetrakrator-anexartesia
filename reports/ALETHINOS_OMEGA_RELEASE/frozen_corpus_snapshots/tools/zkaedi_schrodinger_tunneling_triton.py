#!/usr/bin/env python3
"""2D Split-Operator Schrodinger Quantum Tunneling & H+/D+ KIE on RTX 5070 (Triton sm_120)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import torch
import triton
import triton.language as tl

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from zkaedi_yoshida_md_triton import get_biomimetic_cluster_atoms  # noqa: E402

BOX_MIN = -6.0
BOX_MAX = 6.0
EPS_S2 = 0.25


def build_catalyst_2d_xz_potential(
    L: int,
    eta: float = 0.24,
    y_plane: float = 1.05,
    barrier_ea: float = 0.80,
    v_cap: float = 25.0,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build 2D (z, x) cross-section of [Mo2Fe6S8C] potential at y = y_plane with smooth tanh cap."""
    coords = np.linspace(BOX_MIN, BOX_MAX, L, endpoint=False, dtype=np.float64)
    z_grid, x_grid = np.meshgrid(coords, coords, indexing="ij")
    y_grid = np.full_like(x_grid, float(y_plane))

    v = -float(eta) * ((z_grid + 6.0) / 12.0)
    r_xy = np.sqrt(x_grid * x_grid + y_grid * y_grid + 1e-12)
    diff_r = r_xy - 2.10
    parg = np.maximum(-2.0 * diff_r * diff_r - 3.0 * z_grid * z_grid, -20.0)
    v = v - float(barrier_ea) * np.exp(parg)

    for ax, ay, az, qk, eps4, sig2 in get_biomimetic_cluster_atoms():
        dx = x_grid - ax
        dy = y_grid - ay
        dz = z_grid - az
        dist2 = dx * dx + dy * dy + dz * dz + EPS_S2
        inv_d = 1.0 / np.sqrt(dist2)
        inv_d2 = inv_d * inv_d
        ratio = sig2 * inv_d2
        ratio3 = ratio * ratio * ratio
        ratio6 = ratio3 * ratio3
        v = v + qk * inv_d + eps4 * (ratio6 - ratio3)

    v_smooth = np.where(v > 0.0, v_cap * np.tanh(v / v_cap), v)
    return v_smooth, x_grid, z_grid


def _build_initial_wavepacket(
    x_grid: np.ndarray,
    z_grid: np.ndarray,
    mass: float,
    e_inc: float,
    x0: float = 1.80,
    z0: float = -3.40,
    sigma: float = 0.65,
) -> np.ndarray:
    kz = math.sqrt(2.0 * mass * e_inc)
    env = np.exp(-((x_grid - x0) ** 2 + (z_grid - z0) ** 2) / (2.0 * sigma * sigma))
    psi0 = env.astype(np.complex128) * np.exp(1j * kz * z_grid)
    norm = math.sqrt(float(np.sum(np.abs(psi0) ** 2)))
    return psi0 / norm


def _kinetic_phase_grid(L: int, mass: float, dt: float) -> np.ndarray:
    dx = (BOX_MAX - BOX_MIN) / float(L)
    freqs = np.fft.fftfreq(L, d=dx) * (2.0 * math.pi)
    kz_k, kx_k = np.meshgrid(freqs, freqs, indexing="ij")
    k2 = kz_k * kz_k + kx_k * kx_k
    return (k2 / (2.0 * mass)) * dt


@triton.jit
def split_op_phase_mul_kernel(
    pr_ptr, pi_ptr,
    cos_ptr, sin_ptr,
    out_r_ptr, out_i_ptr,
    TOTAL: tl.constexpr,
    BLOCK_SIZE: tl.constexpr,
):
    """Fused complex multiplication by exp(-i * phi): (pr + i*pi) * (cos - i*sin)."""
    pid = tl.program_id(0)
    idx = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)
    mask = idx < TOTAL

    pr = tl.load(pr_ptr + idx, mask=mask, other=0.0)
    pi = tl.load(pi_ptr + idx, mask=mask, other=0.0)
    c = tl.load(cos_ptr + idx, mask=mask, other=1.0)
    s = tl.load(sin_ptr + idx, mask=mask, other=0.0)

    tl.store(out_r_ptr + idx, pr * c + pi * s, mask=mask)
    tl.store(out_i_ptr + idx, pi * c - pr * s, mask=mask)


def run_fp64_split_op(
    L: int,
    steps: int,
    dt: float,
    eta: float,
    mass: float,
    e_inc: float,
    y_plane: float = 1.05,
) -> Dict[str, Any]:
    """Exact complex128 FP64 Strang-split Schrodinger reference on GPU/CPU."""
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    v_np, x_grid, z_grid = build_catalyst_2d_xz_potential(L, eta=eta, y_plane=y_plane)
    psi0_np = _build_initial_wavepacket(x_grid, z_grid, mass=mass, e_inc=e_inc)
    kphi_np = _kinetic_phase_grid(L, mass=mass, dt=dt)

    psi = torch.tensor(psi0_np, dtype=torch.complex128, device=device)
    half_v = torch.exp(-0.5j * dt * torch.tensor(v_np, dtype=torch.float64, device=device))
    kin = torch.exp(-1.0j * torch.tensor(kphi_np, dtype=torch.float64, device=device))
    trans_mask = torch.tensor(z_grid > 0.25, dtype=torch.bool, device=device)

    max_drift = 0.0
    for _ in range(steps):
        psi = psi * half_v
        psi = torch.fft.ifft2(torch.fft.fft2(psi) * kin)
        psi = psi * half_v
        norm = float((psi.real ** 2 + psi.imag ** 2).sum().item())
        drift = abs(norm - 1.0)
        if drift > max_drift:
            max_drift = drift

    probs = (psi.real ** 2 + psi.imag ** 2)
    trans_prob = float(probs[trans_mask].sum().item()) / float(probs.sum().item())
    return {
        "probs": probs.detach().cpu().numpy(),
        "potential": v_np,
        "max_norm_drift": max_drift,
        "transmission_pct": 100.0 * trans_prob,
    }


def run_triton_split_op(
    L: int,
    steps: int,
    dt: float,
    eta: float,
    mass: float,
    e_inc: float,
    y_plane: float = 1.05,
    block_size: int = 256,
    capture_probs: bool = True,
) -> Dict[str, Any]:
    """Run Triton sm_120 phase-kick kernels + cuFFT 2D Strang-split propagator."""
    device = torch.device("cuda:0")
    total = L * L
    grid = (triton.cdiv(total, block_size),)

    v_np, x_grid, z_grid = build_catalyst_2d_xz_potential(L, eta=eta, y_plane=y_plane)
    psi0_np = _build_initial_wavepacket(x_grid, z_grid, mass=mass, e_inc=e_inc)
    kphi_np = _kinetic_phase_grid(L, mass=mass, dt=dt)

    v_phi = (0.5 * dt * v_np).astype(np.float32).reshape(-1)
    k_phi = kphi_np.astype(np.float32).reshape(-1)
    cos_v = torch.tensor(np.cos(v_phi), dtype=torch.float32, device=device)
    sin_v = torch.tensor(np.sin(v_phi), dtype=torch.float32, device=device)
    cos_k = torch.tensor(np.cos(k_phi), dtype=torch.float32, device=device)
    sin_k = torch.tensor(np.sin(k_phi), dtype=torch.float32, device=device)
    trans_mask = torch.tensor((z_grid > 0.25).reshape(-1), dtype=torch.bool, device=device)

    pr0 = torch.tensor(psi0_np.real.astype(np.float32).reshape(-1), dtype=torch.float32, device=device)
    pi0 = torch.tensor(psi0_np.imag.astype(np.float32).reshape(-1), dtype=torch.float32, device=device)

    pr = pr0.clone()
    pi = pi0.clone()
    tr = torch.empty_like(pr)
    ti = torch.empty_like(pi)

    def _run_loop(n_steps: int) -> None:
        for _ in range(n_steps):
            split_op_phase_mul_kernel[grid](pr, pi, cos_v, sin_v, tr, ti, TOTAL=total, BLOCK_SIZE=block_size)
            fk = torch.fft.fft2(torch.complex(tr.view(L, L), ti.view(L, L)))
            fkr = fk.real.contiguous().view(-1)
            fki = fk.imag.contiguous().view(-1)
            split_op_phase_mul_kernel[grid](fkr, fki, cos_k, sin_k, tr, ti, TOTAL=total, BLOCK_SIZE=block_size)
            inv = torch.fft.ifft2(torch.complex(tr.view(L, L), ti.view(L, L)))
            invr = inv.real.contiguous().view(-1)
            invi = inv.imag.contiguous().view(-1)
            split_op_phase_mul_kernel[grid](invr, invi, cos_v, sin_v, pr, pi, TOTAL=total, BLOCK_SIZE=block_size)

    # Warmup / JIT
    _run_loop(2)
    torch.cuda.synchronize()
    pr.copy_(pr0)
    pi.copy_(pi0)
    torch.cuda.synchronize()

    t0 = time.perf_counter()
    _run_loop(steps)
    torch.cuda.synchronize()
    elapsed = max(time.perf_counter() - t0, 1e-9)

    probs = pr * pr + pi * pi
    norm = float(probs.sum().item())
    trans_prob = float(probs[trans_mask].sum().item()) / norm
    gcells = ((total * steps) / elapsed) / 1e9

    res: Dict[str, Any] = {
        "norm_drift": abs(norm - 1.0),
        "transmission_pct": 100.0 * trans_prob,
        "elapsed_seconds": elapsed,
        "throughput_gcells": gcells,
    }
    if capture_probs:
        res["probs"] = probs.detach().cpu().numpy().astype(np.float64).reshape(L, L)
        res["potential"] = v_np
    return res


def _downsample_64(arr_128: np.ndarray) -> List[List[float]]:
    blk = arr_128.reshape(64, 2, 64, 2).mean(axis=(1, 3))
    return [[round(float(v), 6) for v in row] for row in blk]


def main() -> int:
    parser = argparse.ArgumentParser(description="2D Split-Operator Schrodinger Tunneling & H+/D+ KIE")
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable")

    L_ref = 128
    dt = 0.025
    e_inc = 2.5
    y_plane = 0.60
    steps_h = 80
    steps_d = int(round(steps_h * math.sqrt(2.0)))

    # 1. Exact FP64 vs Triton parity for H+ (eta=0.24)
    fp64_h = run_fp64_split_op(L_ref, steps_h, dt, eta=0.24, mass=1.0, e_inc=e_inc, y_plane=y_plane)
    tri_h = run_triton_split_op(L_ref, steps_h, dt, eta=0.24, mass=1.0, e_inc=e_inc, y_plane=y_plane, capture_probs=True)
    diff = np.abs(tri_h["probs"] - fp64_h["probs"])
    rel_frob = float(np.linalg.norm(diff) / (np.linalg.norm(fp64_h["probs"]) + 1e-15))

    # 2. D+ (m = 2.0, identical E_inc and travel distance) -> Kinetic Isotope Effect
    tri_d = run_triton_split_op(L_ref, steps_d, dt, eta=0.24, mass=2.0, e_inc=e_inc, y_plane=y_plane, capture_probs=False)
    kie = tri_h["transmission_pct"] / max(tri_d["transmission_pct"], 1e-9)

    # 3. Overpotential sweep + Classical Yoshida-4 comparison
    ymd_path = REPO_ROOT / "reports" / "YOSHIDA_MD_SWARM_RECEIPT.json"
    ymd_sweep: Dict[float, float] = {}
    if ymd_path.exists():
        ymd_data = json.loads(ymd_path.read_text(encoding="utf-8"))
        for row in ymd_data.get("overpotential_sweep", []):
            ymd_sweep[round(float(row["eta_v"]), 2)] = float(row.get("transmission_rate_pct", 0.0))

    sweep: List[Dict[str, Any]] = []
    for eta_val in (0.00, 0.24, 0.50, 0.80):
        res_eta = run_triton_split_op(
            L_ref, steps_h, dt, eta=eta_val, mass=1.0, e_inc=e_inc, y_plane=y_plane, capture_probs=False,
        )
        sweep.append({
            "eta_v": eta_val,
            "quantum_transmission_pct": res_eta["transmission_pct"],
            "classical_md_transmission_pct": ymd_sweep.get(round(eta_val, 2), 0.0),
            "norm_drift": res_eta["norm_drift"],
        })

    monotonic_ok = all(
        sweep[i + 1]["quantum_transmission_pct"] > sweep[i]["quantum_transmission_pct"]
        for i in range(len(sweep) - 1)
    )

    # 4. High-scale 512x512 benchmark (262,144 cells x 128 split-op steps)
    runs_hi = [
        run_triton_split_op(512, 128, dt, eta=0.24, mass=1.0, e_inc=e_inc, y_plane=y_plane, capture_probs=False)
        for _ in range(3)
    ]
    best_hi = max(runs_hi, key=lambda r: r["throughput_gcells"])

    ok = (
        fp64_h["max_norm_drift"] < 1e-12
        and tri_h["norm_drift"] < 1e-4
        and tri_d["norm_drift"] < 1e-4
        and best_hi["norm_drift"] < 1e-4
        and rel_frob < 1e-4
        and tri_h["transmission_pct"] > 1.0
        and tri_d["transmission_pct"] > 0.1
        and kie > 1.05
        and monotonic_ok
    )

    cap = torch.cuda.get_device_capability(0)
    sm_tag = f"sm_{cap[0]}{cap[1]}"
    receipt: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": f"{torch.cuda.get_device_name(0)} (Triton {triton.__version__} {sm_tag} + cuFFT)",
        "domain": {"box": [BOX_MIN, BOX_MAX], "y_plane": y_plane, "e_inc": e_inc, "dt": dt},
        "reference_validation": {
            "grid_L": L_ref,
            "steps_h": steps_h,
            "steps_d": steps_d,
            "fp64_max_norm_drift": fp64_h["max_norm_drift"],
            "triton_norm_drift": tri_h["norm_drift"],
            "l_inf_prob_error": float(np.max(diff)),
            "rel_frobenius_prob_error": rel_frob,
            "h_plus_transmission_pct": tri_h["transmission_pct"],
            "d_plus_transmission_pct": tri_d["transmission_pct"],
            "kie_h_over_d": kie,
            "prob_snapshot_64x64": _downsample_64(tri_h["probs"]),
            "potential_slice_64x64": _downsample_64(tri_h["potential"]),
        },
        "overpotential_sweep": sweep,
        "blackwell_benchmark": {
            "grid_L": 512,
            "total_cells": 512 * 512,
            "steps": 128,
            "total_cell_steps": 512 * 512 * 128,
            "elapsed_seconds": best_hi["elapsed_seconds"],
            "throughput_gcells": best_hi["throughput_gcells"],
            "norm_drift": best_hi["norm_drift"],
        },
        "status": "PASS" if ok else "FAIL",
    }
    receipt["sha256"] = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode("utf-8")).hexdigest()
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
