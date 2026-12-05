#!/usr/bin/env python3
"""3D 6-Coin AKR Flip-Flop Grover Quantum Walk Spatial Search on RTX 5070 (Triton sm_120)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import torch
import triton
import triton.language as tl

BOX_MIN = -6.0
BOX_MAX = 6.0


def build_catalyst_3d_oracle(L: int) -> Tuple[np.ndarray, List[Tuple[int, int, int]]]:
    """Mark the 6 equatorial [Mo2Fe6S8C] Fe-bridge pocket sites on an LxLxL 3D torus."""
    mask = np.ones((L, L, L), dtype=np.float32)
    coords: List[Tuple[int, int, int]] = []
    span = BOX_MAX - BOX_MIN
    iz = int(round(((0.0 - BOX_MIN) / span) * (L - 1))) % L
    for k in range(6):
        theta = (math.pi / 6.0) + k * (math.pi / 3.0)
        px = 2.10 * math.cos(theta)
        py = 2.10 * math.sin(theta)
        ix = int(round(((px - BOX_MIN) / span) * (L - 1))) % L
        iy = int(round(((py - BOX_MIN) / span) * (L - 1))) % L
        mask[iz, iy, ix] = -1.0
        coords.append((iz, iy, ix))
    return mask, coords


@triton.jit
def grover_3d_scatter_kernel(
    in0, in1, in2, in3, in4, in5,
    out0, out1, out2, out3, out4, out5,
    oracle_ptr,
    L: tl.constexpr,
    L2: tl.constexpr,
    TOTAL_VOXELS: tl.constexpr,
    BLOCK_SIZE: tl.constexpr,
):
    """Coalesced scatter 3D 6-coin AKR flip-flop Grover step (7 global loads/voxel)."""
    pid = tl.program_id(0)
    idx = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)
    mask = idx < TOTAL_VOXELS

    x = idx % L
    y = (idx // L) % L
    z = idx // L2

    o = tl.load(oracle_ptr + idx, mask=mask, other=1.0)
    p0 = tl.load(in0 + idx, mask=mask, other=0.0)
    p1 = tl.load(in1 + idx, mask=mask, other=0.0)
    p2 = tl.load(in2 + idx, mask=mask, other=0.0)
    p3 = tl.load(in3 + idx, mask=mask, other=0.0)
    p4 = tl.load(in4 + idx, mask=mask, other=0.0)
    p5 = tl.load(in5 + idx, mask=mask, other=0.0)

    is_marked = o < 0.0
    third_sum = 0.3333333333333333 * (p0 + p1 + p2 + p3 + p4 + p5)
    c0 = tl.where(is_marked, -p0, third_sum - p0)
    c1 = tl.where(is_marked, -p1, third_sum - p1)
    c2 = tl.where(is_marked, -p2, third_sum - p2)
    c3 = tl.where(is_marked, -p3, third_sum - p3)
    c4 = tl.where(is_marked, -p4, third_sum - p4)
    c5 = tl.where(is_marked, -p5, third_sum - p5)

    zy = z * L2 + y * L
    yx = y * L + x
    d_nx = zy + ((x - 1 + L) % L)
    d_px = zy + ((x + 1) % L)
    d_ny = z * L2 + ((y - 1 + L) % L) * L + x
    d_py = z * L2 + ((y + 1) % L) * L + x
    d_nz = ((z - 1 + L) % L) * L2 + yx
    d_pz = ((z + 1) % L) * L2 + yx

    tl.store(out0 + d_nx, c1, mask=mask)
    tl.store(out1 + d_px, c0, mask=mask)
    tl.store(out2 + d_ny, c3, mask=mask)
    tl.store(out3 + d_py, c2, mask=mask)
    tl.store(out4 + d_nz, c5, mask=mask)
    tl.store(out5 + d_pz, c4, mask=mask)


def run_fp64_grover_3d(L: int, steps: int, oracle_mask: np.ndarray) -> Dict[str, Any]:
    """Exact complex128 FP64 reference for 3D 6-coin AKR Grover spatial search."""
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    total_voxels = L * L * L
    amp = 1.0 / math.sqrt(6.0 * float(total_voxels))
    psi = torch.full((6, L, L, L), amp, dtype=torch.complex128, device=device)
    marked = torch.tensor(oracle_mask < 0.0, dtype=torch.bool, device=device)

    max_drift = 0.0
    probs0 = (psi.real ** 2 + psi.imag ** 2).sum(dim=0)
    peak_prob = float(probs0[marked].sum().item())
    peak_step = 0
    marked_series: List[float] = [peak_prob]

    for s in range(1, steps + 1):
        third_sum = (1.0 / 3.0) * psi.sum(dim=0, keepdim=True)
        coin_psi = torch.where(marked.unsqueeze(0), -psi, third_sum - psi)
        n0 = torch.roll(coin_psi[1], shifts=-1, dims=2)
        n1 = torch.roll(coin_psi[0], shifts=1, dims=2)
        n2 = torch.roll(coin_psi[3], shifts=-1, dims=1)
        n3 = torch.roll(coin_psi[2], shifts=1, dims=1)
        n4 = torch.roll(coin_psi[5], shifts=-1, dims=0)
        n5 = torch.roll(coin_psi[4], shifts=1, dims=0)
        psi = torch.stack((n0, n1, n2, n3, n4, n5), dim=0)

        probs = (psi.real ** 2 + psi.imag ** 2).sum(dim=0)
        drift = abs(float(probs.sum().item()) - 1.0)
        if drift > max_drift:
            max_drift = drift
        mp = float(probs[marked].sum().item())
        marked_series.append(mp)
        if mp > peak_prob:
            peak_prob = mp
            peak_step = s

    final_probs = (psi.real ** 2 + psi.imag ** 2).sum(dim=0).detach().cpu().numpy()
    uniform_marked = float(marked.sum().item()) / float(total_voxels)
    return {
        "probs": final_probs,
        "max_norm_drift": max_drift,
        "marked_prob_series": marked_series,
        "peak_marked_prob": peak_prob,
        "peak_step": peak_step,
        "uniform_marked_prob": uniform_marked,
        "peak_amplification_factor": peak_prob / max(uniform_marked, 1e-15),
    }


def run_triton_grover_3d(
    L: int,
    steps: int,
    oracle_mask: np.ndarray,
    block_size: int = 256,
    use_cuda_graph: bool = False,
    capture_probs: bool = True,
) -> Dict[str, Any]:
    """Run Triton sm_120 3D 6-coin scatter kernel with optional CUDA Graph replay."""
    device = torch.device("cuda:0")
    total_voxels = L * L * L
    grid = (triton.cdiv(total_voxels, block_size),)
    oracle_t = torch.tensor(oracle_mask.reshape(-1), dtype=torch.float32, device=device)
    marked_bool = oracle_t < 0.0
    amp = 1.0 / math.sqrt(6.0 * float(total_voxels))

    def _init():
        a = [torch.full((total_voxels,), amp, dtype=torch.float32, device=device) for _ in range(6)]
        b = [torch.empty_like(x) for x in a]
        return a, b

    def _run_loop(a, b, n_steps: int):
        for _ in range(n_steps):
            grover_3d_scatter_kernel[grid](
                *a, *b, oracle_t,
                L=L, L2=L * L, TOTAL_VOXELS=total_voxels, BLOCK_SIZE=block_size,
            )
            a, b = b, a
        return a, b

    a, b = _init()
    a, b = _run_loop(a, b, 2)
    torch.cuda.synchronize()

    a, b = _init()
    if use_cuda_graph:
        g = torch.cuda.CUDAGraph()
        with torch.cuda.graph(g):
            a_out, _ = _run_loop(a, b, steps)
        torch.cuda.synchronize()
        for ch in a:
            ch.fill_(amp)
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        g.replay()
        torch.cuda.synchronize()
        elapsed = max(time.perf_counter() - t0, 1e-9)
        a = a_out
    else:
        t0 = time.perf_counter()
        a, b = _run_loop(a, b, steps)
        torch.cuda.synchronize()
        elapsed = max(time.perf_counter() - t0, 1e-9)

    probs = a[0] * a[0] + a[1] * a[1] + a[2] * a[2] + a[3] * a[3] + a[4] * a[4] + a[5] * a[5]
    total_norm = float(probs.sum().item())
    marked_prob = float(probs[marked_bool].sum().item())
    uniform_marked = float(marked_bool.sum().item()) / float(total_voxels)
    gaus = ((6.0 * total_voxels * steps) / elapsed) / 1e9

    out: Dict[str, Any] = {
        "norm_drift": abs(total_norm - 1.0),
        "final_marked_prob": marked_prob,
        "uniform_marked_prob": uniform_marked,
        "amplification_factor": marked_prob / max(uniform_marked, 1e-15),
        "elapsed_seconds": elapsed,
        "throughput_gaus": gaus,
    }
    if capture_probs:
        out["probs"] = probs.detach().cpu().numpy().astype(np.float64).reshape(L, L, L)
    return out


def _bench_best_3d(L: int, steps: int, oracle_mask: np.ndarray, repeats: int = 5) -> Dict[str, Any]:
    runs = [
        run_triton_grover_3d(L, steps, oracle_mask, use_cuda_graph=True, capture_probs=False)
        for _ in range(repeats)
    ]
    return max(runs, key=lambda r: r["throughput_gaus"])


def main() -> int:
    parser = argparse.ArgumentParser(description="3D 6-Coin Grover Quantum Walk on Triton sm_120")
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable")

    # 1. Exact FP64 complex128 vs Triton parity at L=32 (32,768 voxels, 196,608 amplitudes), T=48
    L_ref, T_ref = 32, 48
    oracle_ref, coords_ref = build_catalyst_3d_oracle(L_ref)
    fp64 = run_fp64_grover_3d(L_ref, T_ref, oracle_ref)
    tri_ref = run_triton_grover_3d(L_ref, T_ref, oracle_ref, use_cuda_graph=False, capture_probs=True)

    diff = np.abs(tri_ref["probs"] - fp64["probs"])
    rel_frob = float(np.linalg.norm(diff) / (np.linalg.norm(fp64["probs"]) + 1e-15))
    iz_mid = coords_ref[0][0]
    eq_slice = tri_ref["probs"][iz_mid]

    # 2. 64^3 (262,144 voxels, 1,572,864 amplitudes) T=64 CUDA Graph benchmark
    L_mid, T_mid = 64, 64
    oracle_mid, _ = build_catalyst_3d_oracle(L_mid)
    best_64 = _bench_best_3d(L_mid, T_mid, oracle_mid, repeats=5)

    # 3. 128^3 (2,097,152 voxels, 12,582,912 amplitudes) T=64 CUDA Graph benchmark
    L_hi, T_hi = 128, 64
    oracle_hi, _ = build_catalyst_3d_oracle(L_hi)
    best_128 = _bench_best_3d(L_hi, T_hi, oracle_hi, repeats=5)

    ok = (
        rel_frob < 1e-4
        and fp64["max_norm_drift"] < 1e-12
        and tri_ref["norm_drift"] < 1e-5
        and best_64["norm_drift"] < 1e-5
        and best_128["norm_drift"] < 1e-5
        and fp64["peak_amplification_factor"] > 20.0
    )

    cap = torch.cuda.get_device_capability(0)
    sm_tag = f"sm_{cap[0]}{cap[1]}"
    receipt: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": f"{torch.cuda.get_device_name(0)} (Triton {triton.__version__} {sm_tag})",
        "oracle_target": "[Mo2Fe6S8C] 6 equatorial Fe-bridge pocket sites in 3D torus",
        "reference_validation": {
            "grid_L": L_ref,
            "total_voxels": L_ref ** 3,
            "complex_amplitudes": 6 * (L_ref ** 3),
            "steps": T_ref,
            "marked_coords": coords_ref,
            "fp64_max_norm_drift": fp64["max_norm_drift"],
            "triton_norm_drift": tri_ref["norm_drift"],
            "l_inf_prob_error": float(np.max(diff)),
            "rel_frobenius_prob_error": rel_frob,
            "peak_step": fp64["peak_step"],
            "peak_marked_prob": fp64["peak_marked_prob"],
            "uniform_marked_prob": fp64["uniform_marked_prob"],
            "peak_amplification_factor": fp64["peak_amplification_factor"],
            "marked_prob_series": [round(x, 6) for x in fp64["marked_prob_series"]],
            "equatorial_iz": iz_mid,
            "equatorial_slice_32x32": [[round(float(v), 6) for v in row] for row in eq_slice],
        },
        "scale_64_benchmark": {
            "grid_L": L_mid,
            "total_voxels": L_mid ** 3,
            "coin_amplitudes": 6 * (L_mid ** 3),
            "steps": T_mid,
            "total_amplitude_updates": 6 * (L_mid ** 3) * T_mid,
            "elapsed_seconds": best_64["elapsed_seconds"],
            "throughput_gaus": best_64["throughput_gaus"],
            "norm_drift": best_64["norm_drift"],
            "amplification_factor": best_64["amplification_factor"],
        },
        "blackwell_benchmark": {
            "grid_L": L_hi,
            "total_voxels": L_hi ** 3,
            "coin_amplitudes": 6 * (L_hi ** 3),
            "steps": T_hi,
            "total_amplitude_updates": 6 * (L_hi ** 3) * T_hi,
            "elapsed_seconds": best_128["elapsed_seconds"],
            "throughput_gaus": best_128["throughput_gaus"],
            "norm_drift": best_128["norm_drift"],
            "final_marked_prob": best_128["final_marked_prob"],
            "amplification_factor": best_128["amplification_factor"],
        },
        "status": "PASS" if ok else "FAIL",
    }
    receipt["sha256"] = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode("utf-8")).hexdigest()
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
