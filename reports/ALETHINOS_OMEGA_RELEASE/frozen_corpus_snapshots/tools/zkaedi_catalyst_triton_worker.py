#!/usr/bin/env python3
"""Fused Triton 3.6 sm_120 (RTX 5070 Blackwell) worker for [Mo2Fe6S8C] catalyst potential."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from typing import List, Tuple

import numpy as np
import torch
import triton
import triton.language as tl

COULOMB_K = 14.39965
EPS_S2 = 0.25
OVERPOTENTIAL_ETA = 0.24
BOX_MIN = -6.0
BOX_MAX = 6.0
BARRIER_EA = 0.80


def get_biomimetic_cluster_atoms() -> List[Tuple[float, float, float, float, float, float]]:
    """Return 17 [Mo2Fe6S8C] atoms as (x, y, z, q*COULOMB_K, 4*eps, sigma2)."""
    atoms: List[Tuple[float, float, float, float, float, float]] = [
        (0.0, 0.0, 0.0, -1.50 * COULOMB_K, 4.0 * 0.008, 1.50 ** 2),
    ]
    for k in range(6):
        angle = k * math.pi / 3.0
        atoms.append((
            2.00 * math.cos(angle),
            2.00 * math.sin(angle),
            0.0,
            1.20 * COULOMB_K,
            4.0 * 0.015,
            1.80 ** 2,
        ))
    atoms.append((0.0, 0.0, 2.80, 1.50 * COULOMB_K, 4.0 * 0.020, 2.00 ** 2))
    atoms.append((0.0, 0.0, -2.80, 1.50 * COULOMB_K, 4.0 * 0.020, 2.00 ** 2))
    for sx in (-1.70, 1.70):
        for sy in (-1.70, 1.70):
            for sz in (-1.30, 1.30):
                atoms.append((sx, sy, sz, -0.80 * COULOMB_K, 4.0 * 0.012, 1.70 ** 2))
    return atoms


@triton.jit
def catalyst_potential_fused_kernel(
    out_ptr,
    ax_ptr,
    ay_ptr,
    az_ptr,
    qk_ptr,
    eps4_ptr,
    sig2_ptr,
    N: tl.constexpr,
    total_voxels: tl.constexpr,
    step: tl.constexpr,
    inv_span: tl.constexpr,
    BLOCK_SIZE: tl.constexpr,
):
    pid = tl.program_id(0)
    idx = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)
    mask = idx < total_voxels

    ix = idx % N
    tmp = idx // N
    iy = tmp % N
    iz = tmp // N

    x = -6.0 + step * ix.to(tl.float32)
    y = -6.0 + step * iy.to(tl.float32)
    z = -6.0 + step * iz.to(tl.float32)

    v_overpot = -0.24 * ((z - (-6.0)) * inv_span)
    r_xy = tl.sqrt(x * x + y * y)
    diff_r = r_xy - 2.10
    pocket_arg = tl.maximum(-2.0 * diff_r * diff_r - 3.0 * z * z, -20.0)
    v_tot = v_overpot - 0.80 * tl.exp(pocket_arg)

    for a in tl.static_range(17):
        ax = tl.load(ax_ptr + a)
        ay = tl.load(ay_ptr + a)
        az = tl.load(az_ptr + a)
        qk = tl.load(qk_ptr + a)
        eps4 = tl.load(eps4_ptr + a)
        sig2 = tl.load(sig2_ptr + a)

        dx = x - ax
        dy = y - ay
        dz = z - az
        dist2 = dx * dx + dy * dy + dz * dz + 0.25
        inv_dist = 1.0 / tl.sqrt(dist2)
        v_coul = qk * inv_dist
        inv_dist2 = inv_dist * inv_dist
        ratio = sig2 * inv_dist2
        ratio3 = ratio * ratio * ratio
        ratio6 = ratio3 * ratio3
        v_lj = eps4 * (ratio6 - ratio3)
        v_tot = v_tot + v_coul + v_lj

    v_tot = tl.minimum(v_tot, 200.0)
    tl.store(out_ptr + idx, v_tot, mask=mask)


def main() -> int:
    parser = argparse.ArgumentParser(description="Triton sm_120 fused worker for [Mo2Fe6S8C]")
    parser.add_argument("--grid-size", type=int, default=64)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--min-bench-iters", type=int, default=50)
    parser.add_argument("--out-bin", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable")

    n = args.grid_size
    total_voxels = n ** 3
    step = (BOX_MAX - BOX_MIN) / float(n - 1)
    inv_span = 1.0 / (BOX_MAX - BOX_MIN)
    block_size = 256
    grid = (triton.cdiv(total_voxels, block_size),)

    device = torch.device("cuda:0")
    atoms = get_biomimetic_cluster_atoms()
    ax_t = torch.tensor([a[0] for a in atoms], dtype=torch.float32, device=device)
    ay_t = torch.tensor([a[1] for a in atoms], dtype=torch.float32, device=device)
    az_t = torch.tensor([a[2] for a in atoms], dtype=torch.float32, device=device)
    qk_t = torch.tensor([a[3] for a in atoms], dtype=torch.float32, device=device)
    eps4_t = torch.tensor([a[4] for a in atoms], dtype=torch.float32, device=device)
    sig2_t = torch.tensor([a[5] for a in atoms], dtype=torch.float32, device=device)
    out_t = torch.empty((total_voxels,), dtype=torch.float32, device=device)

    # First launch triggers sm_120 PTX JIT compilation; measure honestly.
    t_jit0 = time.perf_counter()
    catalyst_potential_fused_kernel[grid](
        out_t, ax_t, ay_t, az_t, qk_t, eps4_t, sig2_t,
        N=n, total_voxels=total_voxels, step=step, inv_span=inv_span, BLOCK_SIZE=block_size,
    )
    torch.cuda.synchronize()
    jit_compile_sec = time.perf_counter() - t_jit0

    # Extra warmup passes
    for _ in range(4):
        catalyst_potential_fused_kernel[grid](
            out_t, ax_t, ay_t, az_t, qk_t, eps4_t, sig2_t,
            N=n, total_voxels=total_voxels, step=step, inv_span=inv_span, BLOCK_SIZE=block_size,
        )
    torch.cuda.synchronize()

    bench_iters = max(args.repeats, args.min_bench_iters)
    t0 = time.perf_counter()
    for _ in range(bench_iters):
        catalyst_potential_fused_kernel[grid](
            out_t, ax_t, ay_t, az_t, qk_t, eps4_t, sig2_t,
            N=n, total_voxels=total_voxels, step=step, inv_span=inv_span, BLOCK_SIZE=block_size,
        )
    torch.cuda.synchronize()
    elapsed = max(time.perf_counter() - t0, 1e-9)

    throughput_mvs = (total_voxels * bench_iters / elapsed) / 1e6
    throughput_gvs = throughput_mvs / 1000.0

    vol = out_t.view(n, n, n)
    fz, fy, fx = torch.gradient(vol, spacing=step)
    peak_force = float(torch.max(torch.sqrt(fx ** 2 + fy ** 2 + fz ** 2)).item())

    flat = np.ascontiguousarray(out_t.detach().cpu().numpy().astype(np.float32, copy=False))
    args.out_bin.parent.mkdir(parents=True, exist_ok=True)
    args.out_bin.write_bytes(flat.tobytes())

    cap = torch.cuda.get_device_capability(0)
    sm_tag = f"sm_{cap[0]}{cap[1]}"
    metrics = {
        "platform": f"{torch.cuda.get_device_name(0)} (Triton {triton.__version__} {sm_tag})",
        "triton_version": triton.__version__,
        "cuda_capability": sm_tag,
        "jit_compile_seconds": jit_compile_sec,
        "bench_iters": bench_iters,
        "elapsed_seconds": elapsed,
        "throughput_mvs": throughput_mvs,
        "throughput_gvs": throughput_gvs,
        "min_potential_ev": float(np.min(flat)),
        "max_potential_ev": float(np.max(flat)),
        "mean_potential_ev": float(np.mean(flat)),
        "peak_force_ev_angstrom": peak_force,
        "sha256": hashlib.sha256(flat.tobytes()).hexdigest(),
        "status": "PASS",
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
