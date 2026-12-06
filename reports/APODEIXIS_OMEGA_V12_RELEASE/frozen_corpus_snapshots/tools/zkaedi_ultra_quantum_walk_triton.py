#!/usr/bin/env python3
"""Fused Triton 3.6 sm_120 (RTX 5070 Blackwell) Ultra Quantum Walk (1-step + U^32 Green's Propagator)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
import torch
import triton
import triton.language as tl

_INV_SQRT2 = 1.0 / math.sqrt(2.0)
_K_STEPS = 32
_NUM_TAPS = _K_STEPS + 1


@triton.jit
def quantum_walk_hadamard_shift_kernel(
    in_lr,
    in_li,
    in_rr,
    in_ri,
    out_lr,
    out_li,
    out_rr,
    out_ri,
    N: tl.constexpr,
    INV_SQRT2: tl.constexpr,
    BLOCK_SIZE: tl.constexpr,
):
    """Single-step coalesced gather-shift + Hadamard coin unitary step on periodic 1D ring."""
    pid = tl.program_id(0)
    x = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)
    mask = x < N

    src_l = (x + 1) % N
    src_r = (x - 1 + N) % N

    al_r = tl.load(in_lr + src_l, mask=mask, other=0.0)
    al_i = tl.load(in_li + src_l, mask=mask, other=0.0)
    ar_r = tl.load(in_rr + src_l, mask=mask, other=0.0)
    ar_i = tl.load(in_ri + src_l, mask=mask, other=0.0)
    new_lr = INV_SQRT2 * (al_r + ar_r)
    new_li = INV_SQRT2 * (al_i + ar_i)

    bl_r = tl.load(in_lr + src_r, mask=mask, other=0.0)
    bl_i = tl.load(in_li + src_r, mask=mask, other=0.0)
    br_r = tl.load(in_rr + src_r, mask=mask, other=0.0)
    br_i = tl.load(in_ri + src_r, mask=mask, other=0.0)
    new_rr = INV_SQRT2 * (bl_r - br_r)
    new_ri = INV_SQRT2 * (bl_i - br_i)

    tl.store(out_lr + x, new_lr, mask=mask)
    tl.store(out_li + x, new_li, mask=mask)
    tl.store(out_rr + x, new_rr, mask=mask)
    tl.store(out_ri + x, new_ri, mask=mask)


@triton.jit
def quantum_walk_uk_propagator_kernel(
    in_lr,
    in_li,
    in_rr,
    in_ri,
    out_lr,
    out_li,
    out_rr,
    out_ri,
    g_ll_ptr,
    g_lr_ptr,
    g_rl_ptr,
    g_rr_ptr,
    N: tl.constexpr,
    K_STEPS: tl.constexpr,
    NUM_TAPS: tl.constexpr,
    BLOCK_SIZE: tl.constexpr,
):
    """Exact fused U^32 Green's-function propagator advancing 32 unitary steps per launch."""
    pid = tl.program_id(0)
    x = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)
    mask = x < N

    acc_lr = tl.zeros((BLOCK_SIZE,), dtype=tl.float32)
    acc_li = tl.zeros((BLOCK_SIZE,), dtype=tl.float32)
    acc_rr = tl.zeros((BLOCK_SIZE,), dtype=tl.float32)
    acc_ri = tl.zeros((BLOCK_SIZE,), dtype=tl.float32)

    for k in tl.static_range(NUM_TAPS):
        d = -K_STEPS + 2 * k
        src = (x - d + N) % N
        w_ll = tl.load(g_ll_ptr + k)
        w_lr = tl.load(g_lr_ptr + k)
        w_rl = tl.load(g_rl_ptr + k)
        w_rr = tl.load(g_rr_ptr + k)

        ilr = tl.load(in_lr + src, mask=mask, other=0.0)
        ili = tl.load(in_li + src, mask=mask, other=0.0)
        irr = tl.load(in_rr + src, mask=mask, other=0.0)
        iri = tl.load(in_ri + src, mask=mask, other=0.0)

        acc_lr += w_ll * ilr + w_lr * irr
        acc_li += w_ll * ili + w_lr * iri
        acc_rr += w_rl * ilr + w_rr * irr
        acc_ri += w_rl * ili + w_rr * iri

    tl.store(out_lr + x, acc_lr, mask=mask)
    tl.store(out_li + x, acc_li, mask=mask)
    tl.store(out_rr + x, acc_rr, mask=mask)
    tl.store(out_ri + x, acc_ri, mask=mask)


def build_uk_propagator_taps(k_steps: int = _K_STEPS, device: torch.device | None = None) -> tuple[torch.Tensor, ...]:
    """Compute exact FP64 impulse response taps of U^K for offsets d = -K, -K+2, ..., +K."""
    m = 4 * k_steps
    assert m > 2 * k_steps + 2

    def _impulse(init_l: float, init_r: float) -> tuple[np.ndarray, np.ndarray]:
        pl = np.zeros((m,), dtype=np.float64)
        pr = np.zeros((m,), dtype=np.float64)
        pl[0] = init_l
        pr[0] = init_r
        for _ in range(k_steps):
            cl = _INV_SQRT2 * (pl + pr)
            cr = _INV_SQRT2 * (pl - pr)
            pl = np.roll(cl, -1)
            pr = np.roll(cr, 1)
        return pl, pr

    l_from_l, r_from_l = _impulse(1.0, 0.0)
    l_from_r, r_from_r = _impulse(0.0, 1.0)

    offsets = [-k_steps + 2 * k for k in range(k_steps + 1)]
    g_ll = np.array([l_from_l[d % m] for d in offsets], dtype=np.float32)
    g_rl = np.array([r_from_l[d % m] for d in offsets], dtype=np.float32)
    g_lr = np.array([l_from_r[d % m] for d in offsets], dtype=np.float32)
    g_rr = np.array([r_from_r[d % m] for d in offsets], dtype=np.float32)

    dev = device or torch.device("cuda:0")
    return (
        torch.tensor(g_ll, dtype=torch.float32, device=dev),
        torch.tensor(g_lr, dtype=torch.float32, device=dev),
        torch.tensor(g_rl, dtype=torch.float32, device=dev),
        torch.tensor(g_rr, dtype=torch.float32, device=dev),
    )


def _compute_walk_metrics(probs: np.ndarray, n: int, steps: int, elapsed: float) -> dict:
    x0 = n // 2
    total_norm = float(np.sum(probs))
    norm_drift = abs(total_norm - 1.0)
    idx = np.arange(n, dtype=np.float64)
    dx = ((idx - x0 + n // 2) % n) - (n // 2)
    mean_dx = float(np.sum(dx * probs))
    variance = float(np.sum(((dx - mean_dx) ** 2) * probs))
    ballistic_ratio = variance / max(1.0, float(steps))
    gaus = ((2.0 * n * steps) / max(elapsed, 1e-9)) / 1e9
    return {
        "probs": probs,
        "norm_drift": norm_drift,
        "variance": variance,
        "ballistic_ratio": ballistic_ratio,
        "elapsed_seconds": elapsed,
        "gaus": gaus,
    }


def run_triton_walk(n: int, steps: int, block_size: int = 256, measure_timing: bool = True) -> dict:
    device = torch.device("cuda:0")
    x0 = n // 2
    grid = (triton.cdiv(n, block_size),)

    def _init_buffers():
        lr = torch.zeros((n,), dtype=torch.float32, device=device)
        li = torch.zeros((n,), dtype=torch.float32, device=device)
        rr = torch.zeros((n,), dtype=torch.float32, device=device)
        ri = torch.zeros((n,), dtype=torch.float32, device=device)
        lr[x0] = _INV_SQRT2
        ri[x0] = _INV_SQRT2
        return (
            lr, li, rr, ri,
            torch.empty_like(lr), torch.empty_like(li),
            torch.empty_like(rr), torch.empty_like(ri),
        )

    a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri = _init_buffers()
    for _ in range(4):
        quantum_walk_hadamard_shift_kernel[grid](
            a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri,
            N=n, INV_SQRT2=_INV_SQRT2, BLOCK_SIZE=block_size,
        )
        a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri = (
            b_lr, b_li, b_rr, b_ri, a_lr, a_li, a_rr, a_ri
        )
    torch.cuda.synchronize()

    a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri = _init_buffers()
    t0 = time.perf_counter()
    for _ in range(steps):
        quantum_walk_hadamard_shift_kernel[grid](
            a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri,
            N=n, INV_SQRT2=_INV_SQRT2, BLOCK_SIZE=block_size,
        )
        a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri = (
            b_lr, b_li, b_rr, b_ri, a_lr, a_li, a_rr, a_ri
        )
    torch.cuda.synchronize()
    elapsed = max(time.perf_counter() - t0, 1e-9)

    probs = (a_lr * a_lr + a_li * a_li + a_rr * a_rr + a_ri * a_ri).detach().cpu().numpy().astype(np.float64)
    return _compute_walk_metrics(probs, n, steps, elapsed if measure_timing else 1.0)


def run_triton_uk32_walk(n: int, steps: int, taps: tuple[torch.Tensor, ...], block_size: int = 256) -> dict:
    if steps % _K_STEPS != 0:
        raise ValueError(f"steps={steps} must be divisible by {_K_STEPS}")
    device = torch.device("cuda:0")
    x0 = n // 2
    grid = (triton.cdiv(n, block_size),)
    g_ll, g_lr, g_rl, g_rr = taps
    macro_iters = steps // _K_STEPS

    def _init_buffers():
        lr = torch.zeros((n,), dtype=torch.float32, device=device)
        li = torch.zeros((n,), dtype=torch.float32, device=device)
        rr = torch.zeros((n,), dtype=torch.float32, device=device)
        ri = torch.zeros((n,), dtype=torch.float32, device=device)
        lr[x0] = _INV_SQRT2
        ri[x0] = _INV_SQRT2
        return (
            lr, li, rr, ri,
            torch.empty_like(lr), torch.empty_like(li),
            torch.empty_like(rr), torch.empty_like(ri),
        )

    # Warmup / JIT compile
    a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri = _init_buffers()
    for _ in range(2):
        quantum_walk_uk_propagator_kernel[grid](
            a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri,
            g_ll, g_lr, g_rl, g_rr,
            N=n, K_STEPS=_K_STEPS, NUM_TAPS=_NUM_TAPS, BLOCK_SIZE=block_size,
        )
        a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri = (
            b_lr, b_li, b_rr, b_ri, a_lr, a_li, a_rr, a_ri
        )
    torch.cuda.synchronize()

    a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri = _init_buffers()
    t0 = time.perf_counter()
    for _ in range(macro_iters):
        quantum_walk_uk_propagator_kernel[grid](
            a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri,
            g_ll, g_lr, g_rl, g_rr,
            N=n, K_STEPS=_K_STEPS, NUM_TAPS=_NUM_TAPS, BLOCK_SIZE=block_size,
        )
        a_lr, a_li, a_rr, a_ri, b_lr, b_li, b_rr, b_ri = (
            b_lr, b_li, b_rr, b_ri, a_lr, a_li, a_rr, a_ri
        )
    torch.cuda.synchronize()
    elapsed = max(time.perf_counter() - t0, 1e-9)

    probs = (a_lr * a_lr + a_li * a_li + a_rr * a_rr + a_ri * a_ri).detach().cpu().numpy().astype(np.float64)
    return _compute_walk_metrics(probs, n, steps, elapsed)


def run_fp64_reference_walk(n: int = 4096, steps: int = 128) -> dict:
    """Exact IEEE-754 FP64 unitary reference on PyTorch GPU/CPU."""
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    x0 = n // 2
    psi_l = torch.zeros((n,), dtype=torch.complex128, device=device)
    psi_r = torch.zeros((n,), dtype=torch.complex128, device=device)
    psi_l[x0] = complex(_INV_SQRT2, 0.0)
    psi_r[x0] = complex(0.0, _INV_SQRT2)

    max_drift = 0.0
    for _ in range(steps):
        cl = _INV_SQRT2 * (psi_l + psi_r)
        cr = _INV_SQRT2 * (psi_l - psi_r)
        psi_l = torch.roll(cl, shifts=-1, dims=0)
        psi_r = torch.roll(cr, shifts=1, dims=0)
        norm_now = float((psi_l.real ** 2 + psi_l.imag ** 2 + psi_r.real ** 2 + psi_r.imag ** 2).sum().item())
        drift = abs(norm_now - 1.0)
        if drift > max_drift:
            max_drift = drift

    probs = (psi_l.real ** 2 + psi_l.imag ** 2 + psi_r.real ** 2 + psi_r.imag ** 2).detach().cpu().numpy()
    idx = np.arange(n, dtype=np.float64)
    dx = ((idx - x0 + n // 2) % n) - (n // 2)
    mean_dx = float(np.sum(dx * probs))
    variance = float(np.sum(((dx - mean_dx) ** 2) * probs))
    return {
        "probs": probs,
        "max_norm_drift": max_drift,
        "variance": variance,
        "ballistic_ratio": variance / max(1.0, float(steps)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Triton sm_120 Ultra Quantum Walk (1-step + U^32) + FP64 cross-val")
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--bench-nodes", type=int, default=65536)
    parser.add_argument("--bench-steps", type=int, default=256)
    parser.add_argument("--ref-nodes", type=int, default=4096)
    parser.add_argument("--ref-steps", type=int, default=128)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable for Triton Quantum Walk")

    taps = build_uk_propagator_taps(_K_STEPS, device=torch.device("cuda:0"))

    # 1. Cross-validate BOTH single-step and U^32 fused Triton against exact FP64 at (4096, 128)
    fp64 = run_fp64_reference_walk(n=args.ref_nodes, steps=args.ref_steps)
    tri_ref = run_triton_walk(n=args.ref_nodes, steps=args.ref_steps, measure_timing=False)
    uk_ref = run_triton_uk32_walk(n=args.ref_nodes, steps=args.ref_steps, taps=taps)

    diff_1 = np.abs(tri_ref["probs"] - fp64["probs"])
    rel_frob_1 = float(np.linalg.norm(diff_1) / (np.linalg.norm(fp64["probs"]) + 1e-15))
    diff_uk = np.abs(uk_ref["probs"] - fp64["probs"])
    rel_frob_uk = float(np.linalg.norm(diff_uk) / (np.linalg.norm(fp64["probs"]) + 1e-15))

    # 2. Benchmark single-step vs U^32 fused at (65536, 256) + high-scale U^32 at (262144, 256)
    single_runs = [run_triton_walk(n=args.bench_nodes, steps=args.bench_steps, measure_timing=True) for _ in range(3)]
    best_single = max(single_runs, key=lambda r: r["gaus"])

    uk_runs = [run_triton_uk32_walk(n=args.bench_nodes, steps=args.bench_steps, taps=taps) for _ in range(5)]
    best_uk = max(uk_runs, key=lambda r: r["gaus"])

    uk_262k_runs = [run_triton_uk32_walk(n=262144, steps=args.bench_steps, taps=taps) for _ in range(5)]
    best_uk_262k = max(uk_262k_runs, key=lambda r: r["gaus"])

    speedup = best_uk["gaus"] / max(best_single["gaus"], 1e-9)

    bins_fp64 = [round(float(x), 6) for x in fp64["probs"].reshape(64, -1).sum(axis=1)]
    bins_tri = [round(float(x), 6) for x in uk_ref["probs"].reshape(64, -1).sum(axis=1)]

    parity_ok = (
        rel_frob_1 < 1e-4
        and rel_frob_uk < 1e-4
        and fp64["max_norm_drift"] < 1e-12
        and tri_ref["norm_drift"] < 1e-5
        and uk_ref["norm_drift"] < 1e-5
    )
    ballistic_ok = fp64["ballistic_ratio"] > 10.0 and best_uk["ballistic_ratio"] > 10.0 and best_uk_262k["ballistic_ratio"] > 10.0

    cap = torch.cuda.get_device_capability(0)
    sm_tag = f"sm_{cap[0]}{cap[1]}"
    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": f"{torch.cuda.get_device_name(0)} (Triton {triton.__version__} {sm_tag})",
        "reference_validation": {
            "nodes": args.ref_nodes,
            "steps": args.ref_steps,
            "fp64_max_norm_drift": fp64["max_norm_drift"],
            "triton_norm_drift": tri_ref["norm_drift"],
            "triton_uk32_norm_drift": uk_ref["norm_drift"],
            "l_inf_prob_error": float(np.max(diff_1)),
            "rel_frobenius_prob_error": rel_frob_1,
            "uk32_l_inf_prob_error": float(np.max(diff_uk)),
            "uk32_rel_frobenius_prob_error": rel_frob_uk,
            "fp64_ballistic_ratio": fp64["ballistic_ratio"],
            "triton_ballistic_ratio": uk_ref["ballistic_ratio"],
            "bins_fp64_64": bins_fp64,
            "bins_triton_64": bins_tri,
        },
        "single_step_benchmark": {
            "nodes": args.bench_nodes,
            "steps": args.bench_steps,
            "total_amplitude_updates": 2 * args.bench_nodes * args.bench_steps,
            "elapsed_seconds": best_single["elapsed_seconds"],
            "throughput_gaus": best_single["gaus"],
        },
        "blackwell_benchmark": {
            "kernel": "U^32 fused Green's propagator (8 launches for 256 steps)",
            "nodes": args.bench_nodes,
            "steps": args.bench_steps,
            "total_amplitude_updates": 2 * args.bench_nodes * args.bench_steps,
            "elapsed_seconds": best_uk["elapsed_seconds"],
            "throughput_gaus": best_uk["gaus"],
            "norm_drift": best_uk["norm_drift"],
            "ballistic_ratio": best_uk["ballistic_ratio"],
        },
        "uk32_262k_benchmark": {
            "nodes": 262144,
            "steps": args.bench_steps,
            "total_amplitude_updates": 2 * 262144 * args.bench_steps,
            "elapsed_seconds": best_uk_262k["elapsed_seconds"],
            "throughput_gaus": best_uk_262k["gaus"],
            "norm_drift": best_uk_262k["norm_drift"],
            "ballistic_ratio": best_uk_262k["ballistic_ratio"],
        },
        "uk32_speedup_vs_single_step": speedup,
        "status": "PASS" if (parity_ok and ballistic_ok) else "FAIL",
    }
    receipt["sha256"] = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode("utf-8")).hexdigest()

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
