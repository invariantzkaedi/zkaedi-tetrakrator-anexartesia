#!/usr/bin/env python3
"""Evolutionary [M2Fe6S8C] Electrocatalyst Discovery Optimizer on RTX 5070 (Multi-Physics GPU Fitness)."""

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

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from zkaedi_hamiltonian_ref import yoshida4_coefficients  # noqa: E402

COULOMB_K = 14.39965
EPS_S2 = 0.25
BOX_MIN = -6.0
BOX_MAX = 6.0

DOPANTS = ("Mo", "V", "W", "Co", "Fe", "Ni")
BOUNDS = {
    "q_apical": (0.65, 1.90),
    "z_apical": (2.45, 3.25),
    "r_fe": (1.80, 2.30),
    "q_s": (-1.15, -0.55),
    "barrier_ea": (0.60, 1.25),
}


def clamp_genome(g: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(g)
    for k, (lo, hi) in BOUNDS.items():
        out[k] = round(float(min(hi, max(lo, float(out[k])))), 4)
    out["r_pocket"] = round(out["r_fe"] + 0.10, 4)
    if out.get("dopant") not in DOPANTS:
        out["dopant"] = "Mo"
    out["name"] = f"[{out['dopant']}2Fe6S8C]"
    return out


def build_genome_atoms(genome: Dict[str, Any]) -> List[Tuple[float, float, float, float, float, float]]:
    """Build 17-atom biomimetic [M2Fe6S8C] cluster parameters for a genome."""
    r_fe = float(genome["r_fe"])
    q_ap = float(genome["q_apical"])
    z_ap = float(genome["z_apical"])
    q_s = float(genome["q_s"])

    atoms: List[Tuple[float, float, float, float, float, float]] = [
        (0.0, 0.0, 0.0, -1.50 * COULOMB_K, 4.0 * 0.008, 1.50 ** 2),
    ]
    for k in range(6):
        angle = k * math.pi / 3.0
        atoms.append((r_fe * math.cos(angle), r_fe * math.sin(angle), 0.0, 1.20 * COULOMB_K, 4.0 * 0.015, 1.80 ** 2))
    atoms.append((0.0, 0.0, z_ap, q_ap * COULOMB_K, 4.0 * 0.020, 2.00 ** 2))
    atoms.append((0.0, 0.0, -z_ap, q_ap * COULOMB_K, 4.0 * 0.020, 2.00 ** 2))
    for sx in (-1.70, 1.70):
        for sy in (-1.70, 1.70):
            for sz in (-1.30, 1.30):
                atoms.append((sx, sy, sz, q_s * COULOMB_K, 4.0 * 0.012, 1.70 ** 2))
    return atoms


def _eval_v_and_f_torch(
    x: torch.Tensor,
    y: torch.Tensor,
    z: torch.Tensor,
    atom_t: torch.Tensor,
    r_pocket: float,
    barrier_ea: float,
    eta: float = 0.24,
) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
    v = -eta * ((z + 6.0) / 12.0)
    r_xy = torch.sqrt(x * x + y * y + 1e-12)
    diff_r = r_xy - r_pocket
    parg = -2.0 * diff_r * diff_r - 3.0 * z * z
    active = parg > -20.0
    exp_p = torch.exp(torch.clamp(parg, min=-20.0))
    v = v - barrier_ea * exp_p

    prad = torch.where(active, -4.0 * barrier_ea * exp_p * (diff_r / r_xy), torch.zeros_like(x))
    fx = prad * x
    fy = prad * y
    fz = (eta / 12.0) + torch.where(active, -6.0 * barrier_ea * exp_p * z, torch.zeros_like(z))

    dx = x.unsqueeze(1) - atom_t[:, 0].unsqueeze(0)
    dy = y.unsqueeze(1) - atom_t[:, 1].unsqueeze(0)
    dz = z.unsqueeze(1) - atom_t[:, 2].unsqueeze(0)
    dist2 = dx * dx + dy * dy + dz * dz + EPS_S2
    inv_d = torch.rsqrt(dist2)
    inv_d2 = inv_d * inv_d
    ratio = atom_t[:, 5].unsqueeze(0) * inv_d2
    ratio3 = ratio * ratio * ratio
    ratio6 = ratio3 * ratio3

    v_atom = atom_t[:, 3].unsqueeze(0) * inv_d + atom_t[:, 4].unsqueeze(0) * (ratio6 - ratio3)
    coeff = inv_d2 * (atom_t[:, 3].unsqueeze(0) * inv_d + atom_t[:, 4].unsqueeze(0) * (12.0 * ratio6 - 6.0 * ratio3))

    v = v + torch.sum(v_atom, dim=1)
    fx = fx + torch.sum(coeff * dx, dim=1)
    fy = fy + torch.sum(coeff * dy, dim=1)
    fz = fz + torch.sum(coeff * dz, dim=1)
    return v, fx, fy, fz


def _eval_schrodinger_gpu(
    atom_t: torch.Tensor,
    r_pocket: float,
    barrier_ea: float,
    L: int,
    steps_h: int = 80,
    steps_d: int = 113,
    dt: float = 0.025,
    e_inc: float = 2.5,
    y_plane: float = 0.60,
    eta: float = 0.24,
) -> Tuple[float, float, float]:
    device = atom_t.device
    coords = BOX_MIN + (BOX_MAX - BOX_MIN) * (torch.arange(L, device=device, dtype=torch.float32) / float(L))
    zg, xg = torch.meshgrid(coords, coords, indexing="ij")
    xf = xg.reshape(-1)
    zf = zg.reshape(-1)
    yf = torch.full_like(xf, y_plane)

    v_flat, _, _, _ = _eval_v_and_f_torch(xf, yf, zf, atom_t, r_pocket=r_pocket, barrier_ea=barrier_ea, eta=eta)
    v_smooth = torch.where(v_flat > 0.0, 25.0 * torch.tanh(v_flat / 25.0), v_flat).reshape(L, L)
    half_v = torch.exp(-0.5j * dt * v_smooth)
    trans_mask = zg > 0.25

    dx = (BOX_MAX - BOX_MIN) / float(L)
    freqs = torch.fft.fftfreq(L, d=dx, device=device, dtype=torch.float32) * (2.0 * math.pi)
    kz_k, kx_k = torch.meshgrid(freqs, freqs, indexing="ij")
    k2 = kz_k * kz_k + kx_k * kx_k

    def _run_isotope(mass: float, n_steps: int) -> float:
        kz = math.sqrt(2.0 * mass * e_inc)
        env = torch.exp(-((xg - 1.80) ** 2 + (zg + 3.40) ** 2) / (2.0 * 0.65 * 0.65))
        psi = env.to(torch.complex64) * torch.exp(1j * kz * zg).to(torch.complex64)
        psi = psi / torch.sqrt(torch.sum(psi.real ** 2 + psi.imag ** 2))
        kin = torch.exp(-1.0j * ((k2 / (2.0 * mass)) * dt))
        for _ in range(n_steps):
            psi = psi * half_v
            psi = torch.fft.ifft2(torch.fft.fft2(psi) * kin)
            psi = psi * half_v
        probs = psi.real ** 2 + psi.imag ** 2
        return 100.0 * float(probs[trans_mask].sum().item()) / float(probs.sum().item())

    th = _run_isotope(1.0, steps_h)
    td = _run_isotope(2.0, steps_d)
    kie = th / max(td, 1e-6)
    return th, td, kie


def _eval_yoshida_md_gpu(
    atom_t: torch.Tensor,
    r_pocket: float,
    barrier_ea: float,
    n_particles: int,
    steps: int,
    dt: float = 0.002,
    eta: float = 0.24,
) -> Tuple[float, float, float]:
    device = atom_t.device
    rng = np.random.default_rng(42)
    r = rng.uniform(1.5, 3.3, size=n_particles)
    theta = rng.uniform(0.0, 2.0 * math.pi, size=n_particles)
    x = torch.tensor(r * np.cos(theta), dtype=torch.float32, device=device)
    y = torch.tensor(r * np.sin(theta), dtype=torch.float32, device=device)
    z = torch.tensor(rng.uniform(-4.4, -2.8, size=n_particles), dtype=torch.float32, device=device)
    px = torch.tensor(rng.uniform(-0.15, 0.15, size=n_particles), dtype=torch.float32, device=device)
    py = torch.tensor(rng.uniform(-0.15, 0.15, size=n_particles), dtype=torch.float32, device=device)
    pz = torch.tensor(rng.uniform(3.0, 4.4, size=n_particles), dtype=torch.float32, device=device)

    v0, _, _, _ = _eval_v_and_f_torch(x, y, z, atom_t, r_pocket=r_pocket, barrier_ea=barrier_ea, eta=eta)
    e0 = 0.5 * (px * px + py * py + pz * pz) + v0
    captured = torch.zeros((n_particles,), dtype=torch.bool, device=device)

    c_coeffs, d_coeffs = yoshida4_coefficients()
    r_lo = max(0.8, r_pocket - 0.70)
    r_hi = r_pocket + 0.70

    for _ in range(steps):
        for c_i, d_i in zip(c_coeffs, d_coeffs):
            x = x + c_i * px * dt
            y = y + c_i * py * dt
            z = z + c_i * pz * dt
            if d_i != 0.0:
                _, fx, fy, fz = _eval_v_and_f_torch(x, y, z, atom_t, r_pocket=r_pocket, barrier_ea=barrier_ea, eta=eta)
                px = px + d_i * fx * dt
                py = py + d_i * fy * dt
                pz = pz + d_i * fz * dt
        r_xy = torch.sqrt(x * x + y * y)
        captured = captured | ((r_xy >= r_lo) & (r_xy <= r_hi) & (torch.abs(z) <= 1.2))

    vt, _, _, _ = _eval_v_and_f_torch(x, y, z, atom_t, r_pocket=r_pocket, barrier_ea=barrier_ea, eta=eta)
    et = 0.5 * (px * px + py * py + pz * pz) + vt
    rel_drift = torch.abs(et - e0) / (torch.abs(e0) + 1.0)
    return (
        100.0 * float(captured.float().mean().item()),
        100.0 * float((z > 0.0).float().mean().item()),
        float(rel_drift.mean().item()),
    )


def _eval_grover2d_gpu(device: torch.device, r_pocket: float, L: int = 32, steps: int = 18) -> float:
    mask = torch.ones((L, L), dtype=torch.float32, device=device)
    span = BOX_MAX - BOX_MIN
    for k in range(6):
        theta = (math.pi / 6.0) + k * (math.pi / 3.0)
        px = r_pocket * math.cos(theta)
        py = r_pocket * math.sin(theta)
        ix = int(round(((px - BOX_MIN) / span) * (L - 1))) % L
        iy = int(round(((py - BOX_MIN) / span) * (L - 1))) % L
        mask[iy, ix] = -1.0
    marked = mask < 0.0
    amp = 1.0 / (2.0 * float(L))
    psi = torch.full((4, L, L), amp, dtype=torch.float32, device=device)
    for _ in range(steps):
        hs = 0.5 * psi.sum(dim=0, keepdim=True)
        coin = torch.where(marked.unsqueeze(0), -psi, hs - psi)
        psi = torch.stack((
            torch.roll(coin[1], shifts=-1, dims=1),
            torch.roll(coin[0], shifts=1, dims=1),
            torch.roll(coin[3], shifts=-1, dims=0),
            torch.roll(coin[2], shifts=1, dims=0),
        ), dim=0)
    probs = (psi * psi).sum(dim=0)
    unif = float(marked.sum().item()) / float(L * L)
    return float(probs[marked].sum().item()) / max(unif, 1e-12)


@torch.no_grad()
def evaluate_genome_gpu(
    genome: Dict[str, Any],
    device: torch.device,
    sch_L: int = 64,
    md_particles: int = 4096,
    md_steps: int = 300,
) -> Dict[str, Any]:
    """Evaluate a catalyst genome across 2D Schrodinger, 3D Yoshida-4 MD, and 2D Grover."""
    g = clamp_genome(genome)
    atoms = build_genome_atoms(g)
    atom_t = torch.tensor(atoms, dtype=torch.float32, device=device)

    th, td, kie = _eval_schrodinger_gpu(atom_t, r_pocket=g["r_pocket"], barrier_ea=g["barrier_ea"], L=sch_L)
    md_cap, md_trans, md_drift = _eval_yoshida_md_gpu(
        atom_t, r_pocket=g["r_pocket"], barrier_ea=g["barrier_ea"], n_particles=md_particles, steps=md_steps,
    )
    g_amp = _eval_grover2d_gpu(device, r_pocket=g["r_pocket"], L=32, steps=18)

    score = 0.45 * th + 0.35 * md_cap + 0.20 * min(kie, 3.0) * 10.0
    if kie < 1.05:
        score -= 25.0 * (1.05 - kie)
    if md_drift >= 1e-4:
        score -= 100.0

    return {
        "genome": g,
        "quantum_th_pct": th,
        "quantum_td_pct": td,
        "kie": kie,
        "md_capture_pct": md_cap,
        "md_transmission_pct": md_trans,
        "md_mean_rel_energy_drift": md_drift,
        "grover_amp": g_amp,
        "score": score,
    }


def compute_pareto_frontier(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return non-dominated Pareto frontier over (quantum_th_pct, md_capture_pct, kie)."""
    frontier: List[Dict[str, Any]] = []
    for i, a in enumerate(candidates):
        dominated = False
        for j, b in enumerate(candidates):
            if i == j:
                continue
            ge_all = (
                b["quantum_th_pct"] >= a["quantum_th_pct"]
                and b["md_capture_pct"] >= a["md_capture_pct"]
                and b["kie"] >= a["kie"]
            )
            gt_one = (
                b["quantum_th_pct"] > a["quantum_th_pct"]
                or b["md_capture_pct"] > a["md_capture_pct"]
                or b["kie"] > a["kie"]
            )
            if ge_all and gt_one:
                dominated = True
                break
        if not dominated:
            frontier.append(a)
    frontier.sort(key=lambda c: c["score"], reverse=True)
    return frontier


def main() -> int:
    parser = argparse.ArgumentParser(description="Evolutionary [M2Fe6S8C] Catalyst Optimizer on RTX 5070")
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--generations", type=int, default=6)
    parser.add_argument("--pop-size", type=int, default=12)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable")
    device = torch.device("cuda:0")
    t_start = time.perf_counter()

    baseline_genome = clamp_genome({
        "dopant": "Mo",
        "q_apical": 1.50,
        "z_apical": 2.80,
        "r_fe": 2.00,
        "q_s": -0.80,
        "barrier_ea": 0.80,
    })

    archetypes = [
        baseline_genome,
        {"dopant": "V",  "q_apical": 1.15, "z_apical": 2.70, "r_fe": 2.05, "q_s": -0.90, "barrier_ea": 0.95},
        {"dopant": "W",  "q_apical": 1.35, "z_apical": 2.90, "r_fe": 2.10, "q_s": -0.85, "barrier_ea": 0.90},
        {"dopant": "Co", "q_apical": 0.95, "z_apical": 2.60, "r_fe": 1.95, "q_s": -0.95, "barrier_ea": 1.05},
        {"dopant": "Fe", "q_apical": 1.05, "z_apical": 2.65, "r_fe": 2.02, "q_s": -0.88, "barrier_ea": 1.00},
        {"dopant": "Ni", "q_apical": 0.85, "z_apical": 2.55, "r_fe": 1.92, "q_s": -1.00, "barrier_ea": 1.10},
    ]

    rng = np.random.default_rng(2026)
    population = [clamp_genome(a) for a in archetypes]
    while len(population) < args.pop_size:
        g = {k: float(rng.uniform(lo, hi)) for k, (lo, hi) in BOUNDS.items()}
        g["dopant"] = str(rng.choice(DOPANTS))
        population.append(clamp_genome(g))

    all_evals: Dict[str, Dict[str, Any]] = {}
    generation_history: List[Dict[str, Any]] = []

    for gen in range(args.generations):
        gen_results: List[Dict[str, Any]] = []
        for cand in population:
            key = json.dumps(cand, sort_keys=True)
            if key not in all_evals:
                all_evals[key] = evaluate_genome_gpu(cand, device, sch_L=64, md_particles=4096, md_steps=300)
            gen_results.append(all_evals[key])

        gen_results.sort(key=lambda r: r["score"], reverse=True)
        generation_history.append({
            "generation": gen,
            "best_name": gen_results[0]["genome"]["name"],
            "best_score": gen_results[0]["score"],
            "mean_score": float(np.mean([r["score"] for r in gen_results])),
            "best_quantum_th_pct": gen_results[0]["quantum_th_pct"],
            "best_md_capture_pct": gen_results[0]["md_capture_pct"],
            "best_kie": gen_results[0]["kie"],
        })

        # Preserve top-4 elites and generate crossover + mutated offspring
        elites = [r["genome"] for r in gen_results[:4]]
        next_pop = list(elites)
        while len(next_pop) < args.pop_size:
            p1 = elites[int(rng.integers(0, len(elites)))]
            p2 = elites[int(rng.integers(0, len(elites)))]
            child: Dict[str, Any] = {
                "dopant": p1["dopant"] if rng.random() < 0.7 else str(rng.choice(DOPANTS)),
            }
            for k, (lo, hi) in BOUNDS.items():
                val = 0.5 * (float(p1[k]) + float(p2[k]))
                val += float(rng.normal(0.0, 0.12 * (hi - lo)))
                child[k] = val
            next_pop.append(clamp_genome(child))
        population = next_pop

    deduped = sorted(all_evals.values(), key=lambda r: r["score"], reverse=True)
    pareto = compute_pareto_frontier(deduped)
    kie_valid = [r for r in deduped if r["kie"] >= 1.05 and r["md_mean_rel_energy_drift"] < 1e-4]
    champion_genome = (kie_valid[0] if kie_valid else deduped[0])["genome"]

    # High-resolution verification at 128x128 Schrodinger + 16,384-proton 500-step Yoshida-4 MD
    baseline_hi = evaluate_genome_gpu(baseline_genome, device, sch_L=128, md_particles=16384, md_steps=500)
    champion_hi = evaluate_genome_gpu(champion_genome, device, sch_L=128, md_particles=16384, md_steps=500)
    score_gain_pct = 100.0 * (champion_hi["score"] - baseline_hi["score"]) / max(baseline_hi["score"], 1e-9)

    ok = (
        champion_hi["score"] > baseline_hi["score"] * 1.15
        and champion_hi["md_mean_rel_energy_drift"] < 1e-4
        and baseline_hi["md_mean_rel_energy_drift"] < 1e-4
        and champion_hi["kie"] > 1.0
        and len(pareto) >= 2
    )

    cap = torch.cuda.get_device_capability(0)
    sm_tag = f"sm_{cap[0]}{cap[1]}"
    elapsed_total = max(time.perf_counter() - t_start, 1e-6)
    receipt: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": f"{torch.cuda.get_device_name(0)} (PyTorch {torch.__version__} {sm_tag})",
        "generations": args.generations,
        "population_size": args.pop_size,
        "unique_candidates_evaluated": len(deduped),
        "elapsed_seconds": elapsed_total,
        "generation_history": generation_history,
        "baseline_verified": baseline_hi,
        "champion_verified": champion_hi,
        "score_gain_pct": score_gain_pct,
        "pareto_frontier": pareto[:10],
        "top_candidates": deduped[:8],
        "status": "PASS" if ok else "FAIL",
    }
    receipt["sha256"] = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode("utf-8")).hexdigest()
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
