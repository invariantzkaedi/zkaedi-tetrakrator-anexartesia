#!/usr/bin/env python3
"""2D 4-Coin AKR Flip-Flop Grover Quantum Walk Spatial Search on RTX 5070 (Triton sm_120)."""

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

BOX_MIN = -6.0
BOX_MAX = 6.0


def build_catalyst_pocket_oracle(L: int) -> Tuple[np.ndarray, List[Tuple[int, int]]]:
    """Mark the 6 equatorial [Mo2Fe6S8C] coordination pocket sites on an LxL torus."""
    mask = np.ones((L, L), dtype=np.float32)
    coords: List[Tuple[int, int]] = []
    span = BOX_MAX - BOX_MIN
    for k in range(6):
        theta = (math.pi / 6.0) + k * (math.pi / 3.0)
        px = 2.10 * math.cos(theta)
        py = 2.10 * math.sin(theta)
        ix = int(round(((px - BOX_MIN) / span) * (L - 1))) % L
        iy = int(round(((py - BOX_MIN) / span) * (L - 1))) % L
        mask[iy, ix] = -1.0
        coords.append((iy, ix))
    return mask, coords


@triton.jit
def grover_2d_step_kernel(
    in0r, in0i, in1r, in1i, in2r, in2i, in3r, in3i,
    out0r, out0i, out1r, out1i, out2r, out2i, out3r, out3i,
    oracle_ptr,
    L: tl.constexpr,
    TOTAL_SITES: tl.constexpr,
    BLOCK_SIZE: tl.constexpr,
):
    """Fused 2D AKR flip-flop Grover coin + periodic 2D gather shift."""
    pid = tl.program_id(0)
    idx = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)
    mask = idx < TOTAL_SITES

    y = idx // L
    x = idx % L

    # Gather indices for flip-flop shift:
    # out_0[y, x] = coin_1[y, (x + 1) % L]
    # out_1[y, x] = coin_0[y, (x - 1 + L) % L]
    # out_2[y, x] = coin_3[(y + 1) % L, x]
    # out_3[y, x] = coin_2[(y - 1 + L) % L, x]
    s_px = y * L + ((x + 1) % L)
    s_nx = y * L + ((x - 1 + L) % L)
    s_py = ((y + 1) % L) * L + x
    s_ny = ((y - 1 + L) % L) * L + x

    # Load from s_px -> need coin_1
    o_px = tl.load(oracle_ptr + s_px, mask=mask, other=1.0)
    p0r = tl.load(in0r + s_px, mask=mask, other=0.0)
    p0i = tl.load(in0i + s_px, mask=mask, other=0.0)
    p1r = tl.load(in1r + s_px, mask=mask, other=0.0)
    p1i = tl.load(in1i + s_px, mask=mask, other=0.0)
    p2r = tl.load(in2r + s_px, mask=mask, other=0.0)
    p2i = tl.load(in2i + s_px, mask=mask, other=0.0)
    p3r = tl.load(in3r + s_px, mask=mask, other=0.0)
    p3i = tl.load(in3i + s_px, mask=mask, other=0.0)
    hs_r = 0.5 * (p0r + p1r + p2r + p3r)
    hs_i = 0.5 * (p0i + p1i + p2i + p3i)
    c1r = tl.where(o_px < 0.0, -p1r, hs_r - p1r)
    c1i = tl.where(o_px < 0.0, -p1i, hs_i - p1i)
    tl.store(out0r + idx, c1r, mask=mask)
    tl.store(out0i + idx, c1i, mask=mask)

    # Load from s_nx -> need coin_0
    o_nx = tl.load(oracle_ptr + s_nx, mask=mask, other=1.0)
    p0r = tl.load(in0r + s_nx, mask=mask, other=0.0)
    p0i = tl.load(in0i + s_nx, mask=mask, other=0.0)
    p1r = tl.load(in1r + s_nx, mask=mask, other=0.0)
    p1i = tl.load(in1i + s_nx, mask=mask, other=0.0)
    p2r = tl.load(in2r + s_nx, mask=mask, other=0.0)
    p2i = tl.load(in2i + s_nx, mask=mask, other=0.0)
    p3r = tl.load(in3r + s_nx, mask=mask, other=0.0)
    p3i = tl.load(in3i + s_nx, mask=mask, other=0.0)
    hs_r = 0.5 * (p0r + p1r + p2r + p3r)
    hs_i = 0.5 * (p0i + p1i + p2i + p3i)
    c0r = tl.where(o_nx < 0.0, -p0r, hs_r - p0r)
    c0i = tl.where(o_nx < 0.0, -p0i, hs_i - p0i)
    tl.store(out1r + idx, c0r, mask=mask)
    tl.store(out1i + idx, c0i, mask=mask)

    # Load from s_py -> need coin_3
    o_py = tl.load(oracle_ptr + s_py, mask=mask, other=1.0)
    p0r = tl.load(in0r + s_py, mask=mask, other=0.0)
    p0i = tl.load(in0i + s_py, mask=mask, other=0.0)
    p1r = tl.load(in1r + s_py, mask=mask, other=0.0)
    p1i = tl.load(in1i + s_py, mask=mask, other=0.0)
    p2r = tl.load(in2r + s_py, mask=mask, other=0.0)
    p2i = tl.load(in2i + s_py, mask=mask, other=0.0)
    p3r = tl.load(in3r + s_py, mask=mask, other=0.0)
    p3i = tl.load(in3i + s_py, mask=mask, other=0.0)
    hs_r = 0.5 * (p0r + p1r + p2r + p3r)
    hs_i = 0.5 * (p0i + p1i + p2i + p3i)
    c3r = tl.where(o_py < 0.0, -p3r, hs_r - p3r)
    c3i = tl.where(o_py < 0.0, -p3i, hs_i - p3i)
    tl.store(out2r + idx, c3r, mask=mask)
    tl.store(out2i + idx, c3i, mask=mask)

    # Load from s_ny -> need coin_2
    o_ny = tl.load(oracle_ptr + s_ny, mask=mask, other=1.0)
    p0r = tl.load(in0r + s_ny, mask=mask, other=0.0)
    p0i = tl.load(in0i + s_ny, mask=mask, other=0.0)
    p1r = tl.load(in1r + s_ny, mask=mask, other=0.0)
    p1i = tl.load(in1i + s_ny, mask=mask, other=0.0)
    p2r = tl.load(in2r + s_ny, mask=mask, other=0.0)
    p2i = tl.load(in2i + s_ny, mask=mask, other=0.0)
    p3r = tl.load(in3r + s_ny, mask=mask, other=0.0)
    p3i = tl.load(in3i + s_ny, mask=mask, other=0.0)
    hs_r = 0.5 * (p0r + p1r + p2r + p3r)
    hs_i = 0.5 * (p0i + p1i + p2i + p3i)
    c2r = tl.where(o_ny < 0.0, -p2r, hs_r - p2r)
    c2i = tl.where(o_ny < 0.0, -p2i, hs_i - p2i)
    tl.store(out3r + idx, c2r, mask=mask)
    tl.store(out3i + idx, c2i, mask=mask)


@triton.jit
def grover_2d_scatter_step_kernel(
    in0r, in0i, in1r, in1i, in2r, in2i, in3r, in3i,
    out0r, out0i, out1r, out1i, out2r, out2i, out3r, out3i,
    oracle_ptr,
    L: tl.constexpr,
    TOTAL_SITES: tl.constexpr,
    BLOCK_SIZE: tl.constexpr,
):
    """Scatter 2D AKR Grover kernel: 9 global loads/site instead of 36."""
    pid = tl.program_id(0)
    idx = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)
    mask = idx < TOTAL_SITES

    y = idx // L
    x = idx % L

    o = tl.load(oracle_ptr + idx, mask=mask, other=1.0)
    p0r = tl.load(in0r + idx, mask=mask, other=0.0)
    p0i = tl.load(in0i + idx, mask=mask, other=0.0)
    p1r = tl.load(in1r + idx, mask=mask, other=0.0)
    p1i = tl.load(in1i + idx, mask=mask, other=0.0)
    p2r = tl.load(in2r + idx, mask=mask, other=0.0)
    p2i = tl.load(in2i + idx, mask=mask, other=0.0)
    p3r = tl.load(in3r + idx, mask=mask, other=0.0)
    p3i = tl.load(in3i + idx, mask=mask, other=0.0)

    is_marked = o < 0.0
    hs_r = 0.5 * (p0r + p1r + p2r + p3r)
    hs_i = 0.5 * (p0i + p1i + p2i + p3i)
    c0r = tl.where(is_marked, -p0r, hs_r - p0r)
    c0i = tl.where(is_marked, -p0i, hs_i - p0i)
    c1r = tl.where(is_marked, -p1r, hs_r - p1r)
    c1i = tl.where(is_marked, -p1i, hs_i - p1i)
    c2r = tl.where(is_marked, -p2r, hs_r - p2r)
    c2i = tl.where(is_marked, -p2i, hs_i - p2i)
    c3r = tl.where(is_marked, -p3r, hs_r - p3r)
    c3i = tl.where(is_marked, -p3i, hs_i - p3i)

    d_nx = y * L + ((x - 1 + L) % L)
    d_px = y * L + ((x + 1) % L)
    d_ny = ((y - 1 + L) % L) * L + x
    d_py = ((y + 1) % L) * L + x

    tl.store(out0r + d_nx, c1r, mask=mask)
    tl.store(out0i + d_nx, c1i, mask=mask)
    tl.store(out1r + d_px, c0r, mask=mask)
    tl.store(out1i + d_px, c0i, mask=mask)
    tl.store(out2r + d_ny, c3r, mask=mask)
    tl.store(out2i + d_ny, c3i, mask=mask)
    tl.store(out3r + d_py, c2r, mask=mask)
    tl.store(out3i + d_py, c2i, mask=mask)


@triton.jit
def grover_2d_uk8_halo_kernel(
    in0r, in0i, in1r, in1i, in2r, in2i, in3r, in3i,
    out0r, out0i, out1r, out1i, out2r, out2i, out3r, out3i,
    oracle_ptr,
    L: tl.constexpr,
    TILE: tl.constexpr,
    INTERIOR: tl.constexpr,
    HALO: tl.constexpr,
    K_STEPS: tl.constexpr,
):
    """Halo-tiled fused U^8 2D AKR Grover propagator via bit-exact IEEE shift-dots."""
    by = tl.program_id(0) * INTERIOR
    bx = tl.program_id(1) * INTERIOR

    offs = tl.arange(0, TILE)
    ry = offs[:, None]
    rx = offs[None, :]
    gy = (by + ry - HALO + L) % L
    gx = (bx + rx - HALO + L) % L
    g_idx = gy * L + gx

    is_marked = tl.load(oracle_ptr + g_idx) < 0.0
    p0r = tl.load(in0r + g_idx)
    p0i = tl.load(in0i + g_idx)
    p1r = tl.load(in1r + g_idx)
    p1i = tl.load(in1i + g_idx)
    p2r = tl.load(in2r + g_idx)
    p2i = tl.load(in2i + g_idx)
    p3r = tl.load(in3r + g_idx)
    p3i = tl.load(in3i + g_idx)

    s_plus = (offs[:, None] + 1 == offs[None, :]).to(tl.float32)
    s_minus = (offs[:, None] - 1 == offs[None, :]).to(tl.float32)

    for _ in tl.static_range(K_STEPS):
        hs_r = 0.5 * (p0r + p1r + p2r + p3r)
        hs_i = 0.5 * (p0i + p1i + p2i + p3i)
        c0r = tl.where(is_marked, -p0r, hs_r - p0r)
        c0i = tl.where(is_marked, -p0i, hs_i - p0i)
        c1r = tl.where(is_marked, -p1r, hs_r - p1r)
        c1i = tl.where(is_marked, -p1i, hs_i - p1i)
        c2r = tl.where(is_marked, -p2r, hs_r - p2r)
        c2i = tl.where(is_marked, -p2i, hs_i - p2i)
        c3r = tl.where(is_marked, -p3r, hs_r - p3r)
        c3i = tl.where(is_marked, -p3i, hs_i - p3i)

        p0r = tl.dot(c1r, s_minus, input_precision="ieee")
        p0i = tl.dot(c1i, s_minus, input_precision="ieee")
        p1r = tl.dot(c0r, s_plus, input_precision="ieee")
        p1i = tl.dot(c0i, s_plus, input_precision="ieee")
        p2r = tl.dot(s_plus, c3r, input_precision="ieee")
        p2i = tl.dot(s_plus, c3i, input_precision="ieee")
        p3r = tl.dot(s_minus, c2r, input_precision="ieee")
        p3i = tl.dot(s_minus, c2i, input_precision="ieee")

    in_interior = (ry >= HALO) & (ry < HALO + INTERIOR) & (rx >= HALO) & (rx < HALO + INTERIOR)
    out_idx = (by + ry - HALO) * L + (bx + rx - HALO)
    tl.store(out0r + out_idx, p0r, mask=in_interior)
    tl.store(out0i + out_idx, p0i, mask=in_interior)
    tl.store(out1r + out_idx, p1r, mask=in_interior)
    tl.store(out1i + out_idx, p1i, mask=in_interior)
    tl.store(out2r + out_idx, p2r, mask=in_interior)
    tl.store(out2i + out_idx, p2i, mask=in_interior)
    tl.store(out3r + out_idx, p3r, mask=in_interior)
    tl.store(out3i + out_idx, p3i, mask=in_interior)


def run_fp64_grover_2d(L: int, steps: int, oracle_mask: np.ndarray) -> dict:
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    amp = 1.0 / (2.0 * float(L))
    psi = torch.full((4, L, L), amp, dtype=torch.complex128, device=device)
    marked = torch.tensor(oracle_mask < 0.0, dtype=torch.bool, device=device)

    max_drift = 0.0
    marked_series: List[float] = []
    peak_prob = float((psi.real ** 2 + psi.imag ** 2).sum(dim=0)[marked].sum().item())
    peak_step = 0
    marked_series.append(peak_prob)

    for s in range(1, steps + 1):
        half_sum = 0.5 * psi.sum(dim=0, keepdim=True)
        coin_psi = torch.where(marked.unsqueeze(0), -psi, half_sum - psi)
        n0 = torch.roll(coin_psi[1], shifts=-1, dims=1)
        n1 = torch.roll(coin_psi[0], shifts=1, dims=1)
        n2 = torch.roll(coin_psi[3], shifts=-1, dims=0)
        n3 = torch.roll(coin_psi[2], shifts=1, dims=0)
        psi = torch.stack((n0, n1, n2, n3), dim=0)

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
    uniform_marked = float(marked.sum().item()) / float(L * L)
    return {
        "probs": final_probs,
        "max_norm_drift": max_drift,
        "marked_prob_series": marked_series,
        "peak_marked_prob": peak_prob,
        "peak_step": peak_step,
        "uniform_marked_prob": uniform_marked,
        "peak_amplification_factor": peak_prob / max(uniform_marked, 1e-15),
    }


def run_triton_grover_2d(
    L: int,
    steps: int,
    oracle_mask: np.ndarray,
    mode: str = "gather",
    block_size: int = 256,
    use_cuda_graph: bool = False,
) -> dict:
    device = torch.device("cuda:0")
    total_sites = L * L
    grid_1d = (triton.cdiv(total_sites, block_size),)
    oracle_t = torch.tensor(oracle_mask.reshape(-1), dtype=torch.float32, device=device)
    marked_bool = oracle_t < 0.0
    amp = 1.0 / (2.0 * float(L))

    def _init():
        a = [
            torch.full((total_sites,), amp, dtype=torch.float32, device=device),
            torch.zeros((total_sites,), dtype=torch.float32, device=device),
            torch.full((total_sites,), amp, dtype=torch.float32, device=device),
            torch.zeros((total_sites,), dtype=torch.float32, device=device),
            torch.full((total_sites,), amp, dtype=torch.float32, device=device),
            torch.zeros((total_sites,), dtype=torch.float32, device=device),
            torch.full((total_sites,), amp, dtype=torch.float32, device=device),
            torch.zeros((total_sites,), dtype=torch.float32, device=device),
        ]
        b = [torch.empty_like(x) for x in a]
        return a, b

    def _launch_steps(a, b, num_steps: int):
        if mode == "gather":
            for _ in range(num_steps):
                grover_2d_step_kernel[grid_1d](*a, *b, oracle_t, L=L, TOTAL_SITES=total_sites, BLOCK_SIZE=block_size)
                a, b = b, a
            return a, b
        if mode == "scatter":
            for _ in range(num_steps):
                grover_2d_scatter_step_kernel[grid_1d](*a, *b, oracle_t, L=L, TOTAL_SITES=total_sites, BLOCK_SIZE=block_size)
                a, b = b, a
            return a, b
        if mode == "uk8_halo":
            if L % 16 != 0:
                raise ValueError(f"uk8_halo requires L % 16 == 0, got L={L}")
            grid_2d = (L // 16, L // 16)
            chunks = num_steps // 8
            rem = num_steps % 8
            for _ in range(chunks):
                grover_2d_uk8_halo_kernel[grid_2d](
                    *a, *b, oracle_t, L=L, TILE=32, INTERIOR=16, HALO=8, K_STEPS=8,
                    num_warps=4, num_stages=1,
                )
                a, b = b, a
            for _ in range(rem):
                grover_2d_scatter_step_kernel[grid_1d](*a, *b, oracle_t, L=L, TOTAL_SITES=total_sites, BLOCK_SIZE=block_size)
                a, b = b, a
            return a, b
        raise ValueError(f"Unknown mode: {mode}")

    # Warmup / JIT
    a, b = _init()
    warm_steps = 8 if mode == "uk8_halo" else 2
    a, b = _launch_steps(a, b, warm_steps)
    torch.cuda.synchronize()

    a, b = _init()
    if use_cuda_graph:
        g = torch.cuda.CUDAGraph()
        with torch.cuda.graph(g):
            a_out, _ = _launch_steps(a, b, steps)
        torch.cuda.synchronize()
        a_reset = [x.clone() for x in _init()[0]]
        for dst, src in zip(a, a_reset):
            dst.copy_(src)
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        g.replay()
        torch.cuda.synchronize()
        elapsed = max(time.perf_counter() - t0, 1e-9)
        a = a_out
    else:
        t0 = time.perf_counter()
        a, b = _launch_steps(a, b, steps)
        torch.cuda.synchronize()
        elapsed = max(time.perf_counter() - t0, 1e-9)

    probs = (
        a[0] * a[0] + a[1] * a[1]
        + a[2] * a[2] + a[3] * a[3]
        + a[4] * a[4] + a[5] * a[5]
        + a[6] * a[6] + a[7] * a[7]
    )
    total_norm = float(probs.sum().item())
    marked_prob = float(probs[marked_bool].sum().item())
    uniform_marked = float(marked_bool.sum().item()) / float(total_sites)
    gaus = ((4.0 * total_sites * steps) / elapsed) / 1e9

    return {
        "probs": probs.detach().cpu().numpy().astype(np.float64).reshape(L, L),
        "norm_drift": abs(total_norm - 1.0),
        "final_marked_prob": marked_prob,
        "uniform_marked_prob": uniform_marked,
        "amplification_factor": marked_prob / max(uniform_marked, 1e-15),
        "elapsed_seconds": elapsed,
        "throughput_gaus": gaus,
    }


def _bench_best(L: int, steps: int, oracle_mask: np.ndarray, mode: str, repeats: int = 5, use_cuda_graph: bool = True) -> dict:
    runs = [
        run_triton_grover_2d(L, steps, oracle_mask, mode=mode, use_cuda_graph=use_cuda_graph)
        for _ in range(repeats)
    ]
    return max(runs, key=lambda r: r["throughput_gaus"])


def main() -> int:
    parser = argparse.ArgumentParser(description="2D 4-Coin Grover Quantum Walk on Triton sm_120")
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable")

    # 1. Exact FP64 vs Triton (gather, scatter, and U^8+scatter) parity on L=64 for T=36 steps, plus pure U^8 on T=32
    L_ref, T_ref = 64, 36
    oracle_ref, coords_ref = build_catalyst_pocket_oracle(L_ref)
    fp64 = run_fp64_grover_2d(L_ref, T_ref, oracle_ref)
    tri_gather = run_triton_grover_2d(L_ref, T_ref, oracle_ref, mode="gather")
    tri_scatter = run_triton_grover_2d(L_ref, T_ref, oracle_ref, mode="scatter")
    tri_uk8_mix = run_triton_grover_2d(L_ref, T_ref, oracle_ref, mode="uk8_halo")

    fp64_32 = run_fp64_grover_2d(L_ref, 32, oracle_ref)
    tri_uk8_pure = run_triton_grover_2d(L_ref, 32, oracle_ref, mode="uk8_halo")

    diff_gather = np.abs(tri_gather["probs"] - fp64["probs"])
    rel_frob_gather = float(np.linalg.norm(diff_gather) / (np.linalg.norm(fp64["probs"]) + 1e-15))
    diff_scatter = np.abs(tri_scatter["probs"] - fp64["probs"])
    rel_frob_scatter = float(np.linalg.norm(diff_scatter) / (np.linalg.norm(fp64["probs"]) + 1e-15))
    diff_uk8 = np.abs(tri_uk8_pure["probs"] - fp64_32["probs"])
    rel_frob_uk8 = float(np.linalg.norm(diff_uk8) / (np.linalg.norm(fp64_32["probs"]) + 1e-15))
    diff_uk8_mix = np.abs(tri_uk8_mix["probs"] - fp64["probs"])
    rel_frob_uk8_mix = float(np.linalg.norm(diff_uk8_mix) / (np.linalg.norm(fp64["probs"]) + 1e-15))

    # 2. High-scale Blackwell benchmark on L=256 (65536 sites, 262144 complex amplitudes) for T=64 steps
    L_hi, T_hi = 256, 64
    oracle_hi, _ = build_catalyst_pocket_oracle(L_hi)
    best_gather = _bench_best(L_hi, T_hi, oracle_hi, mode="gather", repeats=5, use_cuda_graph=False)
    best_scatter = _bench_best(L_hi, T_hi, oracle_hi, mode="scatter", repeats=5, use_cuda_graph=True)
    best_uk8 = _bench_best(L_hi, T_hi, oracle_hi, mode="uk8_halo", repeats=5, use_cuda_graph=True)

    candidates = [
        ("scatter_1step", best_scatter),
        ("uk8_halo", best_uk8),
    ]
    fastest_name, best = max(candidates, key=lambda kv: kv[1]["throughput_gaus"])
    speedup_vs_gather = best["throughput_gaus"] / max(best_gather["throughput_gaus"], 1e-9)

    # 3. Large-grid L=512 (262144 sites, 1048576 complex amplitudes) T=64 steps
    L_512, T_512 = 512, 64
    oracle_512, _ = build_catalyst_pocket_oracle(L_512)
    best_512 = _bench_best(L_512, T_512, oracle_512, mode=fastest_name.split("_")[0] if fastest_name == "uk8_halo" else "scatter", repeats=3, use_cuda_graph=True)

    parity_ok = (
        rel_frob_gather < 1e-4
        and rel_frob_scatter < 1e-4
        and rel_frob_uk8 < 1e-4
        and rel_frob_uk8_mix < 1e-4
        and fp64["max_norm_drift"] < 1e-12
        and tri_scatter["norm_drift"] < 1e-5
        and tri_uk8_pure["norm_drift"] < 1e-5
        and best["norm_drift"] < 1e-5
        and best_512["norm_drift"] < 1e-5
    )
    amp_ok = fp64["peak_amplification_factor"] > 5.0 and best["amplification_factor"] > 2.0

    cap = torch.cuda.get_device_capability(0)
    sm_tag = f"sm_{cap[0]}{cap[1]}"
    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": f"{torch.cuda.get_device_name(0)} (Triton {triton.__version__} {sm_tag})",
        "oracle_target": "[Mo2Fe6S8C] 6 equatorial Fe-bridge pocket sites",
        "reference_validation": {
            "grid_L": L_ref,
            "steps": T_ref,
            "marked_coords": coords_ref,
            "fp64_max_norm_drift": fp64["max_norm_drift"],
            "triton_norm_drift": tri_scatter["norm_drift"],
            "uk8_norm_drift": tri_uk8_pure["norm_drift"],
            "l_inf_prob_error": float(np.max(diff_scatter)),
            "rel_frobenius_prob_error": rel_frob_gather,
            "scatter_rel_frobenius_prob_error": rel_frob_scatter,
            "uk8_rel_frobenius_prob_error": rel_frob_uk8,
            "uk8_mix36_rel_frobenius_prob_error": rel_frob_uk8_mix,
            "peak_step": fp64["peak_step"],
            "peak_marked_prob": fp64["peak_marked_prob"],
            "uniform_marked_prob": fp64["uniform_marked_prob"],
            "peak_amplification_factor": fp64["peak_amplification_factor"],
            "marked_prob_series": [round(x, 6) for x in fp64["marked_prob_series"]],
            "heatmap_64x64": [[round(float(v), 6) for v in row] for row in tri_scatter["probs"]],
        },
        "blackwell_benchmark": {
            "fastest_kernel": fastest_name,
            "grid_L": L_hi,
            "total_sites": L_hi * L_hi,
            "complex_amplitudes": 4 * L_hi * L_hi,
            "steps": T_hi,
            "total_amplitude_updates": 4 * L_hi * L_hi * T_hi,
            "elapsed_seconds": best["elapsed_seconds"],
            "throughput_gaus": best["throughput_gaus"],
            "baseline_gather_gaus": best_gather["throughput_gaus"],
            "scatter_1step_gaus": best_scatter["throughput_gaus"],
            "uk8_halo_gaus": best_uk8["throughput_gaus"],
            "speedup_vs_gather": speedup_vs_gather,
            "norm_drift": best["norm_drift"],
            "final_marked_prob": best["final_marked_prob"],
            "amplification_factor": best["amplification_factor"],
        },
        "scale_512_benchmark": {
            "kernel": fastest_name,
            "grid_L": L_512,
            "total_sites": L_512 * L_512,
            "complex_amplitudes": 4 * L_512 * L_512,
            "steps": T_512,
            "total_amplitude_updates": 4 * L_512 * L_512 * T_512,
            "elapsed_seconds": best_512["elapsed_seconds"],
            "throughput_gaus": best_512["throughput_gaus"],
            "norm_drift": best_512["norm_drift"],
        },
        "status": "PASS" if (parity_ok and amp_ok) else "FAIL",
    }
    receipt["sha256"] = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode("utf-8")).hexdigest()
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
