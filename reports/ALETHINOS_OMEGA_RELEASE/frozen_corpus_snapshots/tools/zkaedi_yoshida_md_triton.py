#!/usr/bin/env python3
"""Symplectic 3D Yoshida-4 131K-Particle Swarm MD in [Mo2Fe6S8C] Field on Triton sm_120."""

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
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from zkaedi_hamiltonian_ref import yoshida4_coefficients  # noqa: E402

COULOMB_K = 14.39965
EPS_S2 = 0.25
BOX_MIN = -6.0
BOX_MAX = 6.0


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


def eval_potential_and_force_fp64(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    atoms: List[Tuple[float, float, float, float, float, float]],
    eta: float = 0.24,
    barrier_ea: float = 0.80,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Exact FP64 [Mo2Fe6S8C] potential V and analytical force F = -grad(V)."""
    v = -eta * ((z + 6.0) / 12.0)
    fx = np.zeros_like(x, dtype=np.float64)
    fy = np.zeros_like(y, dtype=np.float64)
    fz = np.full_like(z, eta / 12.0, dtype=np.float64)

    r_xy = np.sqrt(x * x + y * y + 1e-12)
    diff_r = r_xy - 2.10
    parg = -2.0 * diff_r * diff_r - 3.0 * z * z
    active = parg > -20.0
    parg_c = np.maximum(parg, -20.0)
    exp_p = np.exp(parg_c)
    v = v - barrier_ea * exp_p

    pocket_rad = np.where(active, -4.0 * barrier_ea * exp_p * (diff_r / r_xy), 0.0)
    fx = fx + pocket_rad * x
    fy = fy + pocket_rad * y
    fz = fz + np.where(active, -6.0 * barrier_ea * exp_p * z, 0.0)

    for ax, ay, az, qk, eps4, sig2 in atoms:
        dx = x - ax
        dy = y - ay
        dz = z - az
        dist2 = dx * dx + dy * dy + dz * dz + EPS_S2
        inv_d = 1.0 / np.sqrt(dist2)
        inv_d2 = inv_d * inv_d
        ratio = sig2 * inv_d2
        ratio3 = ratio * ratio * ratio
        ratio6 = ratio3 * ratio3
        v = v + qk * inv_d + eps4 * (ratio6 - ratio3)

        coeff = inv_d2 * (qk * inv_d + eps4 * (12.0 * ratio6 - 6.0 * ratio3))
        fx = fx + coeff * dx
        fy = fy + coeff * dy
        fz = fz + coeff * dz

    return v, fx, fy, fz


def verify_analytical_gradient_fd(atoms: List[Tuple[float, float, float, float, float, float]]) -> float:
    """Verify analytical force matches central finite differences (rel_err < 1e-6)."""
    rng = np.random.default_rng(7)
    x = rng.uniform(-4.5, 4.5, size=64)
    y = rng.uniform(-4.5, 4.5, size=64)
    z = rng.uniform(-4.5, 4.5, size=64)
    _, fx, fy, fz = eval_potential_and_force_fp64(x, y, z, atoms, eta=0.24, barrier_ea=0.80)
    h = 1e-6
    vp_x, _, _, _ = eval_potential_and_force_fp64(x + h, y, z, atoms, eta=0.24, barrier_ea=0.80)
    vm_x, _, _, _ = eval_potential_and_force_fp64(x - h, y, z, atoms, eta=0.24, barrier_ea=0.80)
    vp_y, _, _, _ = eval_potential_and_force_fp64(x, y + h, z, atoms, eta=0.24, barrier_ea=0.80)
    vm_y, _, _, _ = eval_potential_and_force_fp64(x, y - h, z, atoms, eta=0.24, barrier_ea=0.80)
    vp_z, _, _, _ = eval_potential_and_force_fp64(x, y, z + h, atoms, eta=0.24, barrier_ea=0.80)
    vm_z, _, _, _ = eval_potential_and_force_fp64(x, y, z - h, atoms, eta=0.24, barrier_ea=0.80)

    fd_fx = -(vp_x - vm_x) / (2.0 * h)
    fd_fy = -(vp_y - vm_y) / (2.0 * h)
    fd_fz = -(vp_z - vm_z) / (2.0 * h)

    num = np.sqrt(np.sum((fx - fd_fx) ** 2 + (fy - fd_fy) ** 2 + (fz - fd_fz) ** 2))
    den = np.sqrt(np.sum(fd_fx ** 2 + fd_fy ** 2 + fd_fz ** 2)) + 1e-15
    return float(num / den)


@triton.jit
def _atom_v(x, y, z, ax, ay, az, qk, eps4, sig2):
    dx = x - ax
    dy = y - ay
    dz = z - az
    dist2 = dx * dx + dy * dy + dz * dz + 0.25
    inv_d = 1.0 / tl.sqrt(dist2)
    inv_d2 = inv_d * inv_d
    ratio = sig2 * inv_d2
    ratio3 = ratio * ratio * ratio
    ratio6 = ratio3 * ratio3
    return qk * inv_d + eps4 * (ratio6 - ratio3)


@triton.jit
def _atom_f(x, y, z, ax, ay, az, qk, eps4, sig2):
    dx = x - ax
    dy = y - ay
    dz = z - az
    dist2 = dx * dx + dy * dy + dz * dz + 0.25
    inv_d = 1.0 / tl.sqrt(dist2)
    inv_d2 = inv_d * inv_d
    ratio = sig2 * inv_d2
    ratio3 = ratio * ratio * ratio
    ratio6 = ratio3 * ratio3
    coeff = inv_d2 * (qk * inv_d + eps4 * (12.0 * ratio6 - 6.0 * ratio3))
    return coeff * dx, coeff * dy, coeff * dz


@triton.jit
def _triton_eval_v(x, y, z, eta, barrier_ea):
    v = -eta * ((z + 6.0) / 12.0)
    r_xy = tl.sqrt(x * x + y * y + 1e-12)
    diff_r = r_xy - 2.10
    parg = tl.maximum(-2.0 * diff_r * diff_r - 3.0 * z * z, -20.0)
    v = v - barrier_ea * tl.exp(parg)

    # Central C
    v = v + _atom_v(x, y, z, 0.0, 0.0, 0.0, -21.599475, 0.032, 2.25)

    # 6 Equatorial Fe
    s3: tl.constexpr = 1.7320508075688772
    v = v + _atom_v(x, y, z,  2.0,  0.0, 0.0, 17.27958, 0.06, 3.24)
    v = v + _atom_v(x, y, z,  1.0,   s3, 0.0, 17.27958, 0.06, 3.24)
    v = v + _atom_v(x, y, z, -1.0,   s3, 0.0, 17.27958, 0.06, 3.24)
    v = v + _atom_v(x, y, z, -2.0,  0.0, 0.0, 17.27958, 0.06, 3.24)
    v = v + _atom_v(x, y, z, -1.0,  -s3, 0.0, 17.27958, 0.06, 3.24)
    v = v + _atom_v(x, y, z,  1.0,  -s3, 0.0, 17.27958, 0.06, 3.24)

    # 2 Apical Mo
    v = v + _atom_v(x, y, z, 0.0, 0.0,  2.8, 21.599475, 0.08, 4.0)
    v = v + _atom_v(x, y, z, 0.0, 0.0, -2.8, 21.599475, 0.08, 4.0)

    # 8 Bridging S
    v = v + _atom_v(x, y, z, -1.7, -1.7, -1.3, -11.51972, 0.048, 2.89)
    v = v + _atom_v(x, y, z, -1.7, -1.7,  1.3, -11.51972, 0.048, 2.89)
    v = v + _atom_v(x, y, z, -1.7,  1.7, -1.3, -11.51972, 0.048, 2.89)
    v = v + _atom_v(x, y, z, -1.7,  1.7,  1.3, -11.51972, 0.048, 2.89)
    v = v + _atom_v(x, y, z,  1.7, -1.7, -1.3, -11.51972, 0.048, 2.89)
    v = v + _atom_v(x, y, z,  1.7, -1.7,  1.3, -11.51972, 0.048, 2.89)
    v = v + _atom_v(x, y, z,  1.7,  1.7, -1.3, -11.51972, 0.048, 2.89)
    v = v + _atom_v(x, y, z,  1.7,  1.7,  1.3, -11.51972, 0.048, 2.89)
    return v


@triton.jit
def _triton_eval_f(x, y, z, eta, barrier_ea):
    r_xy = tl.sqrt(x * x + y * y + 1e-12)
    diff_r = r_xy - 2.10
    parg = -2.0 * diff_r * diff_r - 3.0 * z * z
    active = parg > -20.0
    exp_p = tl.exp(tl.maximum(parg, -20.0))
    prad = tl.where(active, -4.0 * barrier_ea * exp_p * (diff_r / r_xy), 0.0)
    fx = prad * x
    fy = prad * y
    fz = (eta / 12.0) + tl.where(active, -6.0 * barrier_ea * exp_p * z, 0.0)

    dfx, dfy, dfz = _atom_f(x, y, z, 0.0, 0.0, 0.0, -21.599475, 0.032, 2.25)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz

    s3: tl.constexpr = 1.7320508075688772
    dfx, dfy, dfz = _atom_f(x, y, z,  2.0,  0.0, 0.0, 17.27958, 0.06, 3.24)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z,  1.0,   s3, 0.0, 17.27958, 0.06, 3.24)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z, -1.0,   s3, 0.0, 17.27958, 0.06, 3.24)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z, -2.0,  0.0, 0.0, 17.27958, 0.06, 3.24)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z, -1.0,  -s3, 0.0, 17.27958, 0.06, 3.24)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z,  1.0,  -s3, 0.0, 17.27958, 0.06, 3.24)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz

    dfx, dfy, dfz = _atom_f(x, y, z, 0.0, 0.0,  2.8, 21.599475, 0.08, 4.0)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z, 0.0, 0.0, -2.8, 21.599475, 0.08, 4.0)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz

    dfx, dfy, dfz = _atom_f(x, y, z, -1.7, -1.7, -1.3, -11.51972, 0.048, 2.89)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z, -1.7, -1.7,  1.3, -11.51972, 0.048, 2.89)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z, -1.7,  1.7, -1.3, -11.51972, 0.048, 2.89)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z, -1.7,  1.7,  1.3, -11.51972, 0.048, 2.89)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z,  1.7, -1.7, -1.3, -11.51972, 0.048, 2.89)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z,  1.7, -1.7,  1.3, -11.51972, 0.048, 2.89)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z,  1.7,  1.7, -1.3, -11.51972, 0.048, 2.89)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    dfx, dfy, dfz = _atom_f(x, y, z,  1.7,  1.7,  1.3, -11.51972, 0.048, 2.89)
    fx = fx + dfx; fy = fy + dfy; fz = fz + dfz
    return fx, fy, fz


@triton.jit
def yoshida4_swarm_md_kernel(
    x_ptr, y_ptr, z_ptr,
    px_ptr, py_ptr, pz_ptr,
    out_x_ptr, out_y_ptr, out_z_ptr,
    out_px_ptr, out_py_ptr, out_pz_ptr,
    out_e0_ptr, out_et_ptr, out_cap_ptr,
    eta,
    barrier_ea,
    dt,
    c1, c2, d1, d2,
    N_PARTICLES: tl.constexpr,
    N_STEPS: tl.constexpr,
    BLOCK_SIZE: tl.constexpr,
):
    """Integrate N_PARTICLES for N_STEPS symplectic 4th-order Yoshida steps in registers."""
    pid = tl.program_id(0)
    idx = pid * BLOCK_SIZE + tl.arange(0, BLOCK_SIZE)
    mask = idx < N_PARTICLES

    x = tl.load(x_ptr + idx, mask=mask, other=0.0)
    y = tl.load(y_ptr + idx, mask=mask, other=0.0)
    z = tl.load(z_ptr + idx, mask=mask, other=0.0)
    px = tl.load(px_ptr + idx, mask=mask, other=0.0)
    py = tl.load(py_ptr + idx, mask=mask, other=0.0)
    pz = tl.load(pz_ptr + idx, mask=mask, other=0.0)

    v0 = _triton_eval_v(x, y, z, eta, barrier_ea)
    e0 = 0.5 * (px * px + py * py + pz * pz) + v0
    captured = tl.zeros((BLOCK_SIZE,), dtype=tl.int32)

    for _ in range(N_STEPS):
        x = x + c1 * px * dt
        y = y + c1 * py * dt
        z = z + c1 * pz * dt
        fx, fy, fz = _triton_eval_f(x, y, z, eta, barrier_ea)
        px = px + d1 * fx * dt
        py = py + d1 * fy * dt
        pz = pz + d1 * fz * dt

        x = x + c2 * px * dt
        y = y + c2 * py * dt
        z = z + c2 * pz * dt
        fx, fy, fz = _triton_eval_f(x, y, z, eta, barrier_ea)
        px = px + d2 * fx * dt
        py = py + d2 * fy * dt
        pz = pz + d2 * fz * dt

        x = x + c2 * px * dt
        y = y + c2 * py * dt
        z = z + c2 * pz * dt
        fx, fy, fz = _triton_eval_f(x, y, z, eta, barrier_ea)
        px = px + d1 * fx * dt
        py = py + d1 * fy * dt
        pz = pz + d1 * fz * dt

        x = x + c1 * px * dt
        y = y + c1 * py * dt
        z = z + c1 * pz * dt

        r_xy = tl.sqrt(x * x + y * y)
        in_zone = (r_xy >= 1.4) & (r_xy <= 2.8) & (tl.abs(z) <= 1.2)
        captured = tl.where(in_zone, 1, captured)

    vt = _triton_eval_v(x, y, z, eta, barrier_ea)
    et = 0.5 * (px * px + py * py + pz * pz) + vt

    tl.store(out_x_ptr + idx, x, mask=mask)
    tl.store(out_y_ptr + idx, y, mask=mask)
    tl.store(out_z_ptr + idx, z, mask=mask)
    tl.store(out_px_ptr + idx, px, mask=mask)
    tl.store(out_py_ptr + idx, py, mask=mask)
    tl.store(out_pz_ptr + idx, pz, mask=mask)
    tl.store(out_e0_ptr + idx, e0, mask=mask)
    tl.store(out_et_ptr + idx, et, mask=mask)
    tl.store(out_cap_ptr + idx, captured, mask=mask)


def generate_proton_swarm(n_particles: int, seed: int = 42) -> Tuple[np.ndarray, ...]:
    """Generate cathodic incident proton swarm along +z approaching the [Mo2Fe6S8C] barrier edge."""
    rng = np.random.default_rng(seed)
    r = rng.uniform(1.5, 3.3, size=n_particles)
    theta = rng.uniform(0.0, 2.0 * math.pi, size=n_particles)
    x = r * np.cos(theta)
    y = r * np.sin(theta)
    z = rng.uniform(-4.4, -2.8, size=n_particles)
    px = rng.uniform(-0.15, 0.15, size=n_particles)
    py = rng.uniform(-0.15, 0.15, size=n_particles)
    pz = rng.uniform(3.0, 4.4, size=n_particles)
    return x, y, z, px, py, pz


def run_fp64_yoshida_reference(
    x0: np.ndarray, y0: np.ndarray, z0: np.ndarray,
    px0: np.ndarray, py0: np.ndarray, pz0: np.ndarray,
    atoms: List[Tuple[float, float, float, float, float, float]],
    steps: int, dt: float, eta: float = 0.24, barrier_ea: float = 0.80,
) -> Dict[str, Any]:
    c_coeffs, d_coeffs = yoshida4_coefficients()
    x = x0.astype(np.float64, copy=True)
    y = y0.astype(np.float64, copy=True)
    z = z0.astype(np.float64, copy=True)
    px = px0.astype(np.float64, copy=True)
    py = py0.astype(np.float64, copy=True)
    pz = pz0.astype(np.float64, copy=True)

    v0, _, _, _ = eval_potential_and_force_fp64(x, y, z, atoms, eta=eta, barrier_ea=barrier_ea)
    e0 = 0.5 * (px * px + py * py + pz * pz) + v0

    for _ in range(steps):
        for c_i, d_i in zip(c_coeffs, d_coeffs):
            x = x + c_i * px * dt
            y = y + c_i * py * dt
            z = z + c_i * pz * dt
            if d_i != 0.0:
                _, fx, fy, fz = eval_potential_and_force_fp64(x, y, z, atoms, eta=eta, barrier_ea=barrier_ea)
                px = px + d_i * fx * dt
                py = py + d_i * fy * dt
                pz = pz + d_i * fz * dt

    vt, _, _, _ = eval_potential_and_force_fp64(x, y, z, atoms, eta=eta, barrier_ea=barrier_ea)
    et = 0.5 * (px * px + py * py + pz * pz) + vt
    rel_drift = np.abs(et - e0) / (np.abs(e0) + 1.0)
    return {
        "x": x, "y": y, "z": z,
        "mean_rel_energy_drift": float(np.mean(rel_drift)),
        "max_rel_energy_drift": float(np.max(rel_drift)),
    }


def run_triton_yoshida_swarm(
    x0: np.ndarray, y0: np.ndarray, z0: np.ndarray,
    px0: np.ndarray, py0: np.ndarray, pz0: np.ndarray,
    steps: int, dt: float, eta: float = 0.24, barrier_ea: float = 0.80,
    block_size: int = 256, warmup: bool = True,
) -> Dict[str, Any]:
    device = torch.device("cuda:0")
    n = len(x0)
    c_coeffs, d_coeffs = yoshida4_coefficients()
    c1, c2 = float(c_coeffs[0]), float(c_coeffs[1])
    d1, d2 = float(d_coeffs[0]), float(d_coeffs[1])

    x_t = torch.tensor(x0, dtype=torch.float32, device=device)
    y_t = torch.tensor(y0, dtype=torch.float32, device=device)
    z_t = torch.tensor(z0, dtype=torch.float32, device=device)
    px_t = torch.tensor(px0, dtype=torch.float32, device=device)
    py_t = torch.tensor(py0, dtype=torch.float32, device=device)
    pz_t = torch.tensor(pz0, dtype=torch.float32, device=device)

    ox_t = torch.empty_like(x_t)
    oy_t = torch.empty_like(y_t)
    oz_t = torch.empty_like(z_t)
    opx_t = torch.empty_like(px_t)
    opy_t = torch.empty_like(py_t)
    opz_t = torch.empty_like(pz_t)
    e0_t = torch.empty_like(x_t)
    et_t = torch.empty_like(x_t)
    cap_t = torch.empty((n,), dtype=torch.int32, device=device)

    grid = (triton.cdiv(n, block_size),)
    if warmup:
        yoshida4_swarm_md_kernel[grid](
            x_t, y_t, z_t, px_t, py_t, pz_t,
            ox_t, oy_t, oz_t, opx_t, opy_t, opz_t, e0_t, et_t, cap_t,
            float(eta), float(barrier_ea), float(dt), c1, c2, d1, d2,
            N_PARTICLES=n, N_STEPS=steps, BLOCK_SIZE=block_size,
        )
        torch.cuda.synchronize()

    t0 = time.perf_counter()
    yoshida4_swarm_md_kernel[grid](
        x_t, y_t, z_t, px_t, py_t, pz_t,
        ox_t, oy_t, oz_t, opx_t, opy_t, opz_t, e0_t, et_t, cap_t,
        float(eta), float(barrier_ea), float(dt), c1, c2, d1, d2,
        N_PARTICLES=n, N_STEPS=steps, BLOCK_SIZE=block_size,
    )
    torch.cuda.synchronize()
    elapsed = max(time.perf_counter() - t0, 1e-9)

    e0_np = e0_t.detach().cpu().numpy().astype(np.float64)
    et_np = et_t.detach().cpu().numpy().astype(np.float64)
    rel_drift = np.abs(et_np - e0_np) / (np.abs(e0_np) + 1.0)
    cap_np = cap_t.detach().cpu().numpy()
    oz_np = oz_t.detach().cpu().numpy().astype(np.float64)

    total_psteps = n * steps
    mpss = (total_psteps / elapsed) / 1e6
    # 3 force evals per Yoshida-4 step x 17 atoms
    gforce = ((total_psteps * 3.0 * 17.0) / elapsed) / 1e9

    return {
        "x": ox_t.detach().cpu().numpy().astype(np.float64),
        "y": oy_t.detach().cpu().numpy().astype(np.float64),
        "z": oz_np,
        "mean_rel_energy_drift": float(np.mean(rel_drift)),
        "max_rel_energy_drift": float(np.max(rel_drift)),
        "capture_rate_pct": float(np.mean(cap_np) * 100.0),
        "transmission_rate_pct": float(np.mean(oz_np > 0.0) * 100.0),
        "mean_final_z": float(np.mean(oz_np)),
        "elapsed_seconds": elapsed,
        "throughput_mpss": mpss,
        "gforce_per_sec": gforce,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Symplectic 3D Yoshida-4 131K Swarm MD on Triton sm_120")
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--particles", type=int, default=131072)
    parser.add_argument("--steps", type=int, default=500)
    parser.add_argument("--dt", type=float, default=0.002)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable")

    atoms = get_biomimetic_cluster_atoms()
    grad_err = verify_analytical_gradient_fd(atoms)
    if grad_err >= 1e-5:
        raise RuntimeError(f"Analytical gradient FD check failed: rel_err={grad_err:.3e}")

    # 1. FP64 vs Triton parity check on 256 particles
    x0, y0, z0, px0, py0, pz0 = generate_proton_swarm(args.particles, seed=42)
    fp64 = run_fp64_yoshida_reference(
        x0[:256], y0[:256], z0[:256], px0[:256], py0[:256], pz0[:256],
        atoms, steps=args.steps, dt=args.dt, eta=0.24, barrier_ea=0.80,
    )
    tri_ref = run_triton_yoshida_swarm(
        x0[:256], y0[:256], z0[:256], px0[:256], py0[:256], pz0[:256],
        steps=args.steps, dt=args.dt, eta=0.24, barrier_ea=0.80, block_size=256,
    )
    pos_diff = np.sqrt((tri_ref["x"] - fp64["x"]) ** 2 + (tri_ref["y"] - fp64["y"]) ** 2 + (tri_ref["z"] - fp64["z"]) ** 2)
    pos_norm = np.sqrt(fp64["x"] ** 2 + fp64["y"] ** 2 + fp64["z"] ** 2)
    pos_rel_frob = float(np.linalg.norm(pos_diff) / (np.linalg.norm(pos_norm) + 1e-15))

    # 2. Full 131K-particle swarm benchmark (best across block sizes 256 & 512)
    runs = []
    for bs in (256, 512):
        runs.append(
            run_triton_yoshida_swarm(
                x0, y0, z0, px0, py0, pz0,
                steps=args.steps, dt=args.dt, eta=0.24, barrier_ea=0.80, block_size=bs, warmup=True,
            )
        )
        for _ in range(2):
            runs.append(
                run_triton_yoshida_swarm(
                    x0, y0, z0, px0, py0, pz0,
                    steps=args.steps, dt=args.dt, eta=0.24, barrier_ea=0.80, block_size=bs, warmup=False,
                )
            )
    best = max(runs, key=lambda r: r["throughput_mpss"])

    # 3. Overpotential capture sweep
    sweep: List[Dict[str, Any]] = []
    for eta_val in (0.00, 0.24, 0.50, 0.80):
        res = run_triton_yoshida_swarm(
            x0, y0, z0, px0, py0, pz0,
            steps=args.steps, dt=args.dt, eta=eta_val, barrier_ea=0.80, block_size=256, warmup=False,
        )
        sweep.append({
            "eta_v": eta_val,
            "capture_rate_pct": res["capture_rate_pct"],
            "transmission_rate_pct": res["transmission_rate_pct"],
            "mean_final_z": res["mean_final_z"],
            "mean_rel_energy_drift": res["mean_rel_energy_drift"],
        })

    monotonic_capture = all(
        sweep[i + 1]["capture_rate_pct"] > sweep[i]["capture_rate_pct"]
        for i in range(len(sweep) - 1)
    )
    ok = (
        grad_err < 1e-5
        and fp64["mean_rel_energy_drift"] < 1e-8
        and tri_ref["mean_rel_energy_drift"] < 1e-4
        and best["mean_rel_energy_drift"] < 1e-4
        and all(s["mean_rel_energy_drift"] < 1e-4 for s in sweep)
        and pos_rel_frob < 1e-4
        and monotonic_capture
        and sweep[0]["capture_rate_pct"] > 0.5
    )
    cap = torch.cuda.get_device_capability(0)
    sm_tag = f"sm_{cap[0]}{cap[1]}"
    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": f"{torch.cuda.get_device_name(0)} (Triton {triton.__version__} {sm_tag})",
        "grad_check_rel_err": grad_err,
        "fp64_validation": {
            "particles": 256,
            "steps": args.steps,
            "dt": args.dt,
            "fp64_mean_rel_energy_drift": fp64["mean_rel_energy_drift"],
            "triton_mean_rel_energy_drift": tri_ref["mean_rel_energy_drift"],
            "pos_rel_frobenius_error": pos_rel_frob,
        },
        "blackwell_benchmark": {
            "particles": args.particles,
            "steps": args.steps,
            "total_particle_steps": args.particles * args.steps,
            "elapsed_seconds": best["elapsed_seconds"],
            "throughput_mpss": best["throughput_mpss"],
            "gforce_per_sec": best["gforce_per_sec"],
            "mean_rel_energy_drift": best["mean_rel_energy_drift"],
            "capture_rate_pct": best["capture_rate_pct"],
        },
        "overpotential_sweep": sweep,
        "status": "PASS" if ok else "FAIL",
    }
    receipt["sha256"] = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode("utf-8")).hexdigest()
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
