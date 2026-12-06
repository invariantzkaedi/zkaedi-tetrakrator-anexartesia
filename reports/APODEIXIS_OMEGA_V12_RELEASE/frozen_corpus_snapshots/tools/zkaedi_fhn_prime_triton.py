#!/usr/bin/env python3
"""2D FitzHugh-Nagumo (FHN) Two-Field PRIME Mode-B RK4 Solver on Triton sm_120."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
import torch
import triton
import triton.language as tl

D_U = 0.15
EPS = 0.08
A_PARAM = 0.70
B_PARAM = 0.80
DT = 0.10
U_REST = -1.199408
W_REST = -0.624260


def init_spiral_seed(L: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Initialize 2D FHN domain with rest state + asymmetric broken spiral seed + [Mo2Fe6S8C] ring stim."""
    u = np.full((L, L), U_REST, dtype=np.float64)
    w = np.full((L, L), W_REST, dtype=np.float64)
    stim = np.zeros((L, L), dtype=np.float64)

    # Catalyst pocket subtle depolarizing bias at the 6 [Mo2Fe6S8C] equatorial sites
    for k in range(6):
        theta = (math.pi / 6.0) + k * (math.pi / 3.0)
        px = 2.10 * math.cos(theta)
        py = 2.10 * math.sin(theta)
        ix = int(round(((px + 6.0) / 12.0) * (L - 1))) % L
        iy = int(round(((py + 6.0) / 12.0) * (L - 1))) % L
        stim[iy, ix] = 0.18

    # 4x4 mosaic of asymmetric broken wavefronts across [-1, 1]^2 so rich spiral activity persists at L=32..512
    yy, xx = np.mgrid[0:L, 0:L]
    nx = (2.0 * xx / max(1, L - 1)) - 1.0
    ny = (2.0 * yy / max(1, L - 1)) - 1.0

    centers = (-0.80, -0.48, -0.16, 0.16, 0.48, 0.80)
    for cx in centers:
        for cy in centers:
            dx = nx - cx
            dy = ny - cy
            wavefront = (dx >= -0.09) & (dx <= 0.08) & (dy >= -0.04) & (dy <= 0.04)
            refractory = (dx >= -0.09) & (dx <= 0.08) & (dy > 0.04) & (dy <= 0.12)
            u[wavefront] = 1.55
            w[refractory] = 0.85

    return u, w, stim


def _fhn_rhs_fp64(u: np.ndarray, w: np.ndarray, stim: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    lap = (
        np.roll(u, -1, axis=1)
        + np.roll(u, 1, axis=1)
        + np.roll(u, -1, axis=0)
        + np.roll(u, 1, axis=0)
        - 4.0 * u
    )
    du = D_U * lap + u - (u * u * u) / 3.0 - w + stim
    dw = EPS * (u + A_PARAM - B_PARAM * w)
    return du, dw


def run_fp64_fhn_rk4(L: int, steps: int, dt: float = DT) -> Dict[str, Any]:
    """Exact FP64 4-stage RK4 reference for 2D FitzHugh-Nagumo PRIME Mode-B."""
    u, w, stim = init_spiral_seed(L)
    t0 = time.perf_counter()
    for _ in range(steps):
        k1u, k1w = _fhn_rhs_fp64(u, w, stim)
        k2u, k2w = _fhn_rhs_fp64(u + 0.5 * dt * k1u, w + 0.5 * dt * k1w, stim)
        k3u, k3w = _fhn_rhs_fp64(u + 0.5 * dt * k2u, w + 0.5 * dt * k2w, stim)
        k4u, k4w = _fhn_rhs_fp64(u + dt * k3u, w + dt * k3w, stim)
        u = u + (dt / 6.0) * (k1u + 2.0 * k2u + 2.0 * k3u + k4u)
        w = w + (dt / 6.0) * (k1w + 2.0 * k2w + 2.0 * k3w + k4w)
    elapsed = max(time.perf_counter() - t0, 1e-9)
    return {
        "u": u,
        "w": w,
        "u_std": float(np.std(u)),
        "active_fraction": float(np.mean(u > 0.0)),
        "finite_ok": bool(np.all(np.isfinite(u)) and np.all(np.isfinite(w))),
        "elapsed_seconds": elapsed,
    }


@triton.jit
def fhn_rk4_stage_kernel(
    u_in_ptr, w_in_ptr,
    u_base_ptr, w_base_ptr,
    u_acc_in_ptr, w_acc_in_ptr,
    stim_ptr,
    u_acc_out_ptr, w_acc_out_ptr,
    u_next_ptr, w_next_ptr,
    dt,
    STAGE: tl.constexpr,
    L: tl.constexpr,
    TOTAL_CELLS: tl.constexpr,
    BLOCK_SIZE: tl.constexpr,
):
    """Single non-aliasing 5-point-stencil RK4 stage for 2D FitzHugh-Nagumo Mode-B."""
    pid = tl.program_id(0)
    idx = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)
    mask = idx < TOTAL_CELLS

    y = idx // L
    x = idx % L
    xp = (x + 1) % L
    xm = (x - 1 + L) % L
    yp = (y + 1) % L
    ym = (y - 1 + L) % L

    uc = tl.load(u_in_ptr + idx, mask=mask, other=0.0)
    ur = tl.load(u_in_ptr + y * L + xp, mask=mask, other=0.0)
    ul = tl.load(u_in_ptr + y * L + xm, mask=mask, other=0.0)
    ud = tl.load(u_in_ptr + yp * L + x, mask=mask, other=0.0)
    uu = tl.load(u_in_ptr + ym * L + x, mask=mask, other=0.0)

    wc = tl.load(w_in_ptr + idx, mask=mask, other=0.0)
    istim = tl.load(stim_ptr + idx, mask=mask, other=0.0)
    ub = tl.load(u_base_ptr + idx, mask=mask, other=0.0)
    wb = tl.load(w_base_ptr + idx, mask=mask, other=0.0)

    lap = ur + ul + ud + uu - 4.0 * uc
    du = 0.15 * lap + uc - (uc * uc * uc) * 0.3333333333333333 - wc + istim
    dw = 0.08 * (uc + 0.70 - 0.80 * wc)

    if STAGE == 1:
        u_acc = ub + (dt * 0.16666666666666666) * du
        w_acc = wb + (dt * 0.16666666666666666) * dw
        tl.store(u_acc_out_ptr + idx, u_acc, mask=mask)
        tl.store(w_acc_out_ptr + idx, w_acc, mask=mask)
        tl.store(u_next_ptr + idx, ub + (0.5 * dt) * du, mask=mask)
        tl.store(w_next_ptr + idx, wb + (0.5 * dt) * dw, mask=mask)
    elif STAGE == 2:
        ua = tl.load(u_acc_in_ptr + idx, mask=mask, other=0.0)
        wa = tl.load(w_acc_in_ptr + idx, mask=mask, other=0.0)
        tl.store(u_acc_out_ptr + idx, ua + (dt * 0.3333333333333333) * du, mask=mask)
        tl.store(w_acc_out_ptr + idx, wa + (dt * 0.3333333333333333) * dw, mask=mask)
        tl.store(u_next_ptr + idx, ub + (0.5 * dt) * du, mask=mask)
        tl.store(w_next_ptr + idx, wb + (0.5 * dt) * dw, mask=mask)
    elif STAGE == 3:
        ua = tl.load(u_acc_in_ptr + idx, mask=mask, other=0.0)
        wa = tl.load(w_acc_in_ptr + idx, mask=mask, other=0.0)
        tl.store(u_acc_out_ptr + idx, ua + (dt * 0.3333333333333333) * du, mask=mask)
        tl.store(w_acc_out_ptr + idx, wa + (dt * 0.3333333333333333) * dw, mask=mask)
        tl.store(u_next_ptr + idx, ub + dt * du, mask=mask)
        tl.store(w_next_ptr + idx, wb + dt * dw, mask=mask)
    else:
        ua = tl.load(u_acc_in_ptr + idx, mask=mask, other=0.0)
        wa = tl.load(w_acc_in_ptr + idx, mask=mask, other=0.0)
        tl.store(u_next_ptr + idx, ua + (dt * 0.16666666666666666) * du, mask=mask)
        tl.store(w_next_ptr + idx, wa + (dt * 0.16666666666666666) * dw, mask=mask)


def run_triton_fhn_rk4(
    L: int,
    steps: int,
    dt: float = DT,
    block_size: int = 256,
    use_cuda_graph: bool = False,
    capture_fields: bool = True,
) -> Dict[str, Any]:
    """Run FHN Mode-B RK4 on Triton sm_120 with optional CUDA Graph replay."""
    device = torch.device("cuda:0")
    total_cells = L * L
    grid = (triton.cdiv(total_cells, block_size),)

    u0_np, w0_np, stim_np = init_spiral_seed(L)
    u0_init = torch.tensor(u0_np.reshape(-1), dtype=torch.float32, device=device)
    w0_init = torch.tensor(w0_np.reshape(-1), dtype=torch.float32, device=device)
    stim_t = torch.tensor(stim_np.reshape(-1), dtype=torch.float32, device=device)

    ua_t = u0_init.clone()
    wa_t = w0_init.clone()
    ub_t = torch.empty_like(ua_t)
    wb_t = torch.empty_like(wa_t)
    us1_t = torch.empty_like(ua_t)
    ws1_t = torch.empty_like(wa_t)
    us2_t = torch.empty_like(ua_t)
    ws2_t = torch.empty_like(wa_t)
    uacc_t = torch.empty_like(ua_t)
    wacc_t = torch.empty_like(wa_t)

    def _rk4_loop(u_cur, w_cur, u_alt, w_alt, n_steps: int):
        dt_f = float(dt)
        for _ in range(n_steps):
            fhn_rk4_stage_kernel[grid](
                u_cur, w_cur, u_cur, w_cur, uacc_t, wacc_t, stim_t,
                uacc_t, wacc_t, us1_t, ws1_t,
                dt_f, STAGE=1, L=L, TOTAL_CELLS=total_cells, BLOCK_SIZE=block_size,
            )
            fhn_rk4_stage_kernel[grid](
                us1_t, ws1_t, u_cur, w_cur, uacc_t, wacc_t, stim_t,
                uacc_t, wacc_t, us2_t, ws2_t,
                dt_f, STAGE=2, L=L, TOTAL_CELLS=total_cells, BLOCK_SIZE=block_size,
            )
            fhn_rk4_stage_kernel[grid](
                us2_t, ws2_t, u_cur, w_cur, uacc_t, wacc_t, stim_t,
                uacc_t, wacc_t, us1_t, ws1_t,
                dt_f, STAGE=3, L=L, TOTAL_CELLS=total_cells, BLOCK_SIZE=block_size,
            )
            fhn_rk4_stage_kernel[grid](
                us1_t, ws1_t, u_cur, w_cur, uacc_t, wacc_t, stim_t,
                uacc_t, wacc_t, u_alt, w_alt,
                dt_f, STAGE=4, L=L, TOTAL_CELLS=total_cells, BLOCK_SIZE=block_size,
            )
            u_cur, u_alt = u_alt, u_cur
            w_cur, w_alt = w_alt, w_cur
        return u_cur, w_cur

    # Warmup / JIT
    _rk4_loop(ua_t, wa_t, ub_t, wb_t, 2)
    torch.cuda.synchronize()
    ua_t.copy_(u0_init)
    wa_t.copy_(w0_init)
    torch.cuda.synchronize()

    if use_cuda_graph:
        g = torch.cuda.CUDAGraph()
        with torch.cuda.graph(g):
            u_out, w_out = _rk4_loop(ua_t, wa_t, ub_t, wb_t, steps)
        torch.cuda.synchronize()
        ua_t.copy_(u0_init)
        wa_t.copy_(w0_init)
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        g.replay()
        torch.cuda.synchronize()
        elapsed = max(time.perf_counter() - t0, 1e-9)
    else:
        t0 = time.perf_counter()
        u_out, w_out = _rk4_loop(ua_t, wa_t, ub_t, wb_t, steps)
        torch.cuda.synchronize()
        elapsed = max(time.perf_counter() - t0, 1e-9)

    u_np = u_out.detach().cpu().numpy().astype(np.float64).reshape(L, L)
    w_np = w_out.detach().cpu().numpy().astype(np.float64).reshape(L, L)
    cell_steps = total_cells * steps
    gcells = (cell_steps / elapsed) / 1e9

    res: Dict[str, Any] = {
        "u_std": float(np.std(u_np)),
        "active_fraction": float(np.mean(u_np > 0.0)),
        "finite_ok": bool(np.all(np.isfinite(u_np)) and np.all(np.isfinite(w_np))),
        "elapsed_seconds": elapsed,
        "throughput_gcells": gcells,
        "stage_evals_per_sec_giga": 4.0 * gcells,
    }
    if capture_fields:
        res["u"] = u_np
        res["w"] = w_np
    return res


def main() -> int:
    parser = argparse.ArgumentParser(description="2D FHN PRIME Mode-B RK4 Solver on Triton sm_120")
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable")

    # 1. Exact FP64 RK4 vs Triton RK4 parity at L=64 (4,096 cells), T=200 steps
    L_ref, T_ref = 64, 200
    fp64 = run_fp64_fhn_rk4(L_ref, T_ref, dt=DT)
    tri_ref = run_triton_fhn_rk4(L_ref, T_ref, dt=DT, use_cuda_graph=False, capture_fields=True)

    rel_frob_u = float(np.linalg.norm(tri_ref["u"] - fp64["u"]) / (np.linalg.norm(fp64["u"]) + 1e-15))
    rel_frob_w = float(np.linalg.norm(tri_ref["w"] - fp64["w"]) / (np.linalg.norm(fp64["w"]) + 1e-15))

    # 2. High-scale 512x512 (262,144 cells) T=256 RK4 benchmark via CUDA Graph replay (best of 5)
    L_hi, T_hi = 512, 256
    runs = [
        run_triton_fhn_rk4(L_hi, T_hi, dt=DT, use_cuda_graph=True, capture_fields=(i == 0))
        for i in range(5)
    ]
    best = max(runs, key=lambda r: r["throughput_gcells"])

    ok = (
        fp64["finite_ok"]
        and tri_ref["finite_ok"]
        and best["finite_ok"]
        and rel_frob_u < 1e-4
        and rel_frob_w < 1e-4
        and fp64["u_std"] > 0.2
        and tri_ref["u_std"] > 0.2
        and best["u_std"] > 0.2
        and 0.02 < tri_ref["active_fraction"] < 0.98
        and 0.02 < best["active_fraction"] < 0.98
    )

    cap = torch.cuda.get_device_capability(0)
    sm_tag = f"sm_{cap[0]}{cap[1]}"
    receipt: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": f"{torch.cuda.get_device_name(0)} (Triton {triton.__version__} {sm_tag})",
        "params": {"D_U": D_U, "EPS": EPS, "A_PARAM": A_PARAM, "B_PARAM": B_PARAM, "DT": DT},
        "reference_validation": {
            "grid_L": L_ref,
            "steps": T_ref,
            "fp64_u_std": fp64["u_std"],
            "triton_u_std": tri_ref["u_std"],
            "active_fraction": tri_ref["active_fraction"],
            "rel_frobenius_u_error": rel_frob_u,
            "rel_frobenius_w_error": rel_frob_w,
            "finite_ok": tri_ref["finite_ok"],
            "u_snapshot_64x64": [[round(float(v), 4) for v in row] for row in tri_ref["u"]],
        },
        "blackwell_benchmark": {
            "grid_L": L_hi,
            "total_cells": L_hi * L_hi,
            "steps": T_hi,
            "total_cell_steps": L_hi * L_hi * T_hi,
            "total_rk4_stage_evals": 4 * L_hi * L_hi * T_hi,
            "elapsed_seconds": best["elapsed_seconds"],
            "throughput_gcells": best["throughput_gcells"],
            "stage_evals_per_sec_giga": best["stage_evals_per_sec_giga"],
            "u_std": best["u_std"],
            "active_fraction": best["active_fraction"],
        },
        "status": "PASS" if ok else "FAIL",
    }
    receipt["sha256"] = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode("utf-8")).hexdigest()
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
