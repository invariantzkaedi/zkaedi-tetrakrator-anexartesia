"""quantum_walk_gate.py — IEEE-754 FP64 Unitary Quantum Walk & Courtroom Graph Walk.

Provides:
  - Hadamard and Grover unitary coin operators + Frobenius unitarity & Gram-Schmidt checks
  - Exact 1D periodic coined quantum walk in FP64 complex arithmetic
  - Ballistic spreading ratio sigma^2(T) / T and Shannon entropy tracking
  - Grover-marked search amplification check
  - Courtroom tumbler ring mapping (clean vs oracle-marked counterfactual)
"""
from __future__ import annotations

import math
from typing import Any

_INV_SQRT2 = 1.0 / math.sqrt(2.0)


def hadamard_coin() -> list[list[complex]]:
    """Return the 2x2 unitary Hadamard coin operator."""
    return [
        [complex(_INV_SQRT2, 0.0), complex(_INV_SQRT2, 0.0)],
        [complex(_INV_SQRT2, 0.0), complex(-_INV_SQRT2, 0.0)],
    ]


def grover_coin(dim: int) -> list[list[complex]]:
    """Return the dim x dim Grover diffusion coin operator G_ij = 2/dim - delta_ij."""
    if dim < 2:
        raise ValueError("Grover coin dimension must be >= 2")
    scale = 2.0 / float(dim)
    return [
        [complex(scale - (1.0 if i == j else 0.0), 0.0) for j in range(dim)]
        for i in range(dim)
    ]


def unitarity_error_frobenius(U: list[list[complex]]) -> float:
    """Compute ||U^dagger U - I||_F in IEEE-754 FP64."""
    n = len(U)
    err_sq = 0.0
    for i in range(n):
        for j in range(n):
            dot = sum(U[k][i].conjugate() * U[k][j] for k in range(n))
            target = 1.0 if i == j else 0.0
            diff = dot - target
            err_sq += diff.real * diff.real + diff.imag * diff.imag
    return math.sqrt(err_sq)


def gram_schmidt_reunitarize(U: list[list[complex]]) -> list[list[complex]]:
    """Orthonormalize matrix columns via Modified Gram-Schmidt in FP64."""
    n = len(U)
    cols = [[U[r][c] for r in range(n)] for c in range(n)]
    out_cols: list[list[complex]] = []
    for c in range(n):
        v = list(cols[c])
        for prev in out_cols:
            proj = sum(prev[r].conjugate() * v[r] for r in range(n))
            v = [v[r] - proj * prev[r] for r in range(n)]
        norm = math.sqrt(sum(z.real * z.real + z.imag * z.imag for z in v))
        if norm < 1e-15:
            raise ValueError("Singular matrix in Gram-Schmidt reunitarization")
        out_cols.append([z / norm for z in v])
    return [[out_cols[c][r] for c in range(n)] for r in range(n)]


def run_1d_quantum_walk(
    num_nodes: int = 64,
    steps: int = 24,
    marked_nodes: list[int] | None = None,
    coin: str = "hadamard",
) -> dict[str, Any]:
    """Run a 1D periodic coined quantum walk starting at x0 = num_nodes // 2."""
    if num_nodes < 4:
        raise ValueError("num_nodes must be >= 4")
    marked_set = {m % num_nodes for m in (marked_nodes or [])}
    x0 = num_nodes // 2

    psi_l = [0j] * num_nodes
    psi_r = [0j] * num_nodes
    psi_l[x0] = complex(_INV_SQRT2, 0.0)
    psi_r[x0] = complex(0.0, _INV_SQRT2)

    if coin == "hadamard":
        c_mat = hadamard_coin()
    elif coin == "grover":
        c_mat = grover_coin(2)
    else:
        raise ValueError(f"Unsupported coin {coin!r}")

    c00, c01 = c_mat[0][0], c_mat[0][1]
    c10, c11 = c_mat[1][0], c_mat[1][1]

    max_norm_drift = 0.0
    for _ in range(steps):
        next_l = [0j] * num_nodes
        next_r = [0j] * num_nodes
        for x in range(num_nodes):
            al = -psi_l[x] if x in marked_set else psi_l[x]
            ar = -psi_r[x] if x in marked_set else psi_r[x]
            cl = c00 * al + c01 * ar
            cr = c10 * al + c11 * ar
            next_l[(x - 1) % num_nodes] = cl
            next_r[(x + 1) % num_nodes] = cr
        psi_l, psi_r = next_l, next_r
        norm_now = sum(
            (psi_l[x].real ** 2 + psi_l[x].imag ** 2 + psi_r[x].real ** 2 + psi_r[x].imag ** 2)
            for x in range(num_nodes)
        )
        drift = abs(norm_now - 1.0)
        if drift > max_norm_drift:
            max_norm_drift = drift

    probs = [
        psi_l[x].real ** 2 + psi_l[x].imag ** 2 + psi_r[x].real ** 2 + psi_r[x].imag ** 2
        for x in range(num_nodes)
    ]
    total_prob = sum(probs)

    # Signed wrapped displacement from x0
    mean_dx = 0.0
    for x, p in enumerate(probs):
        dx = ((x - x0 + num_nodes // 2) % num_nodes) - num_nodes // 2
        mean_dx += dx * p
    variance = 0.0
    for x, p in enumerate(probs):
        dx = ((x - x0 + num_nodes // 2) % num_nodes) - num_nodes // 2
        variance += ((dx - mean_dx) ** 2) * p

    entropy = -sum(p * math.log2(p) for p in probs if p > 1e-15)
    ballistic_ratio = variance / max(1.0, float(steps))
    marked_prob = sum(probs[m] for m in marked_set)

    return {
        "num_nodes": num_nodes,
        "steps": steps,
        "marked_nodes": sorted(marked_set),
        "total_prob": total_prob,
        "max_norm_drift": max_norm_drift,
        "variance": variance,
        "ballistic_ratio": ballistic_ratio,
        "entropy_bits": entropy,
        "marked_prob": marked_prob,
        "probs": probs,
    }


def run_grover_walk_amplification(
    num_nodes: int = 16,
    marked_node: int = 7,
    steps: int = 12,
) -> dict[str, Any]:
    """Verify oracle-marked search amplification from uniform superposition."""
    amp = 1.0 / math.sqrt(2.0 * float(num_nodes))
    psi_l = [complex(amp, 0.0)] * num_nodes
    psi_r = [complex(amp, 0.0)] * num_nodes
    peak_prob = 1.0 / float(num_nodes)
    peak_step = 0
    for step in range(1, steps + 1):
        next_l = [0j] * num_nodes
        next_r = [0j] * num_nodes
        for x in range(num_nodes):
            al = -psi_l[x] if x == marked_node else psi_l[x]
            ar = -psi_r[x] if x == marked_node else psi_r[x]
            cl = _INV_SQRT2 * (al + ar)
            cr = _INV_SQRT2 * (al - ar)
            next_l[(x - 1) % num_nodes] = cl
            next_r[(x + 1) % num_nodes] = cr
        psi_l, psi_r = next_l, next_r
        pm = (
            psi_l[marked_node].real ** 2
            + psi_l[marked_node].imag ** 2
            + psi_r[marked_node].real ** 2
            + psi_r[marked_node].imag ** 2
        )
        if pm > peak_prob:
            peak_prob = pm
            peak_step = step
    uniform_prob = 1.0 / float(num_nodes)
    return {
        "num_nodes": num_nodes,
        "marked_node": marked_node,
        "uniform_prob": uniform_prob,
        "peak_marked_prob": peak_prob,
        "peak_step": peak_step,
        "amplification_factor": peak_prob / uniform_prob,
    }


def run_courtroom_quantum_walk(case_dict: dict[str, Any], steps: int = 24) -> dict[str, Any]:
    """Map release tumblers onto an N=64 periodic ring and compare clean vs T0-00-marked walks."""
    num_nodes = 64
    x0 = num_nodes // 2
    tumblers = case_dict.get("tumblers", [])
    anchors: list[dict[str, Any]] = []
    marked_actual: list[int] = []

    for idx, t in enumerate(tumblers):
        offset = (idx + 1) * 3
        node = (x0 + (offset if idx % 2 == 0 else -offset)) % num_nodes
        seated = str(t.get("status", "")).lower() in ("seated", "not_applicable")
        anchors.append({
            "tier": t.get("tier", f"T-{idx}"),
            "node": node,
            "seated": seated,
        })
        if not seated:
            marked_actual.append(node)

    actual_walk = run_1d_quantum_walk(num_nodes=num_nodes, steps=steps, marked_nodes=marked_actual)
    t00_node = anchors[0]["node"] if anchors else (x0 + 3) % num_nodes
    counterfactual_walk = run_1d_quantum_walk(num_nodes=num_nodes, steps=steps, marked_nodes=[t00_node])
    grover_amp = run_grover_walk_amplification(num_nodes=16, marked_node=7, steps=12)
    h_err = unitarity_error_frobenius(hadamard_coin())
    g_err = unitarity_error_frobenius(grover_coin(4))

    return {
        "num_nodes": num_nodes,
        "steps": steps,
        "hadamard_unitarity_err": h_err,
        "grover4_unitarity_err": g_err,
        "anchors": anchors,
        "actual": {
            "marked_nodes": actual_walk["marked_nodes"],
            "max_norm_drift": actual_walk["max_norm_drift"],
            "ballistic_ratio": actual_walk["ballistic_ratio"],
            "entropy_bits": actual_walk["entropy_bits"],
            "probs_64": [round(p, 6) for p in actual_walk["probs"]],
        },
        "counterfactual_t00_marked": {
            "marked_nodes": counterfactual_walk["marked_nodes"],
            "max_norm_drift": counterfactual_walk["max_norm_drift"],
            "ballistic_ratio": counterfactual_walk["ballistic_ratio"],
            "entropy_bits": counterfactual_walk["entropy_bits"],
            "probs_64": [round(p, 6) for p in counterfactual_walk["probs"]],
        },
        "grover_amplification": grover_amp,
    }
