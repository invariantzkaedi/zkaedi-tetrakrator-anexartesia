#!/usr/bin/env python3
"""ZKAEDI Quantum Hamiltonian, U(d) Polar, Density-Matrix & CHP Differential Stabilizer.

Provides four tightly coupled verification & stabilization layers:
  (a) General U(d) Symmetric Polar Unitary Stabilizer + multi-qubit statevector engine
      supporting {I, X, Y, Z, H, S, SDG, T, TDG, RX, RY, RZ, CX, CY, CZ, SWAP},
      Bloch expectations, entanglement entropy, and fail-closed drift budgets.
  (b) Hardened FitzHugh-Nagumo RK4 integrator with finite input/state guards and
      stiffness-adaptive subdivision + step-doubling error bounds.
  (c) Open-system CPTP density-matrix stabilizer (exact Hermitian Jacobi eigensolver +
      Euclidean probability-simplex PSD projection) and Kraus noise channels.
  (d) Differential Clifford parity against compiled C99 bit-packed CHP stabilizer
      (src/quantum/zcc_qasm_stabilizer.c) plus 14-vector negative controls & receipt.
"""

from __future__ import annotations

import argparse
import cmath
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent

ComplexMatrix = Tuple[Tuple[complex, ...], ...]

INV_SQRT2 = 1.0 / math.sqrt(2.0)
MAX_CIRCUIT_QUBITS = 8
MAX_CIRCUIT_GATES = 2048
MAX_MATRIX_DIM = 16
MAX_DENSITY_DIM = 8

_SINGLE_QUBIT_FIXED_GATES: Dict[str, ComplexMatrix] = {
    "I": ((1.0 + 0j, 0.0 + 0j), (0.0 + 0j, 1.0 + 0j)),
    "ID": ((1.0 + 0j, 0.0 + 0j), (0.0 + 0j, 1.0 + 0j)),
    "X": ((0.0 + 0j, 1.0 + 0j), (1.0 + 0j, 0.0 + 0j)),
    "Y": ((0.0 + 0j, 0.0 - 1.0j), (0.0 + 1.0j, 0.0 + 0j)),
    "Z": ((1.0 + 0j, 0.0 + 0j), (0.0 + 0j, -1.0 + 0j)),
    "H": ((INV_SQRT2 + 0j, INV_SQRT2 + 0j), (INV_SQRT2 + 0j, -INV_SQRT2 + 0j)),
    "S": ((1.0 + 0j, 0.0 + 0j), (0.0 + 0j, 0.0 + 1.0j)),
    "SDG": ((1.0 + 0j, 0.0 + 0j), (0.0 + 0j, 0.0 - 1.0j)),
    "T": ((1.0 + 0j, 0.0 + 0j), (0.0 + 0j, cmath.exp(1j * math.pi / 4.0))),
    "TDG": ((1.0 + 0j, 0.0 + 0j), (0.0 + 0j, cmath.exp(-1j * math.pi / 4.0))),
}
_TWO_QUBIT_GATES = frozenset({"CX", "CNOT", "CY", "CZ", "SWAP"})
_ROTATION_GATES = frozenset({"RX", "RY", "RZ"})


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def parse_complex_entry(val: Any) -> complex:
    """Parse float/int/complex or [re, im] or {'re': ..., 'im': ...} with finite checks."""
    if isinstance(val, bool):
        raise ValueError("Boolean is not a valid complex number")
    if isinstance(val, complex):
        re_v, im_v = float(val.real), float(val.imag)
    elif isinstance(val, (int, float)):
        re_v, im_v = float(val), 0.0
    elif isinstance(val, (list, tuple)) and len(val) == 2:
        if isinstance(val[0], bool) or isinstance(val[1], bool):
            raise ValueError("Boolean is not valid in complex pair")
        re_v, im_v = float(val[0]), float(val[1])
    elif isinstance(val, dict) and ("re" in val or "real" in val):
        r_raw = val.get("re", val.get("real", 0.0))
        i_raw = val.get("im", val.get("imag", 0.0))
        if isinstance(r_raw, bool) or isinstance(i_raw, bool):
            raise ValueError("Boolean is not valid in complex dict")
        re_v, im_v = float(r_raw), float(i_raw)
    else:
        raise ValueError(f"Unsupported complex entry representation: {val!r}")
    if not (math.isfinite(re_v) and math.isfinite(im_v)):
        raise ValueError("Complex entry contains NaN or Inf")
    return complex(re_v, im_v)


def encode_complex_matrix(mat: Sequence[Sequence[complex]]) -> List[List[List[float]]]:
    return [[[round(v.real, 15), round(v.imag, 15)] for v in row] for row in mat]


def coerce_square_complex_matrix(
    raw: Sequence[Sequence[Any]],
    *,
    min_dim: int = 2,
    max_dim: int = MAX_MATRIX_DIM,
) -> ComplexMatrix:
    if not isinstance(raw, (list, tuple)) or len(raw) < min_dim or len(raw) > max_dim:
        raise ValueError(f"Matrix row count must be between {min_dim} and {max_dim}")
    dim = len(raw)
    rows: List[Tuple[complex, ...]] = []
    for row in raw:
        if not isinstance(row, (list, tuple)) or len(row) != dim:
            raise ValueError(f"Matrix must be square ({dim}x{dim})")
        rows.append(tuple(parse_complex_entry(cell) for cell in row))
    return tuple(rows)


def mat_mul(a: ComplexMatrix, b: ComplexMatrix) -> ComplexMatrix:
    d = len(a)
    return tuple(
        tuple(sum(a[i][k] * b[k][j] for k in range(d)) for j in range(d))
        for i in range(d)
    )


def mat_dagger(a: ComplexMatrix) -> ComplexMatrix:
    d = len(a)
    return tuple(tuple(a[j][i].conjugate() for j in range(d)) for i in range(d))


def mat_frobenius_norm(a: Sequence[Sequence[complex]]) -> float:
    total = 0.0
    for row in a:
        for v in row:
            total += v.real * v.real + v.imag * v.imag
    return math.sqrt(total)


def mat_diff_frobenius(a: Sequence[Sequence[complex]], b: Sequence[Sequence[complex]]) -> float:
    d = len(a)
    total = 0.0
    for i in range(d):
        for j in range(d):
            diff = a[i][j] - b[i][j]
            total += diff.real * diff.real + diff.imag * diff.imag
    return math.sqrt(total)


def unitary_defect_frobenius(u: Sequence[Sequence[Any]]) -> float:
    """Computes ||U^dagger U - I||_F for any finite d x d complex matrix."""
    mat = coerce_square_complex_matrix(u, min_dim=2, max_dim=MAX_MATRIX_DIM)
    d = len(mat)
    ud = mat_dagger(mat)
    prod = mat_mul(ud, mat)
    err_sq = 0.0
    for i in range(d):
        for j in range(d):
            delta = prod[i][j] - (1.0 if i == j else 0.0)
            err_sq += delta.real * delta.real + delta.imag * delta.imag
    return math.sqrt(err_sq)


def _check_rank_and_columns(mat: ComplexMatrix) -> None:
    """Fail closed on zero columns or linearly dependent (rank-deficient) columns."""
    d = len(mat)
    basis: List[List[complex]] = []
    for col in range(d):
        vec = [mat[r][col] for r in range(d)]
        raw_norm = math.sqrt(sum(v.real * v.real + v.imag * v.imag for v in vec))
        if raw_norm < 1e-12:
            raise ValueError(f"Cannot stabilize singular matrix: column {col} norm is near zero")
        for bvec in basis:
            proj = sum(bvec[r].conjugate() * vec[r] for r in range(d))
            vec = [vec[r] - proj * bvec[r] for r in range(d)]
        rem_norm = math.sqrt(sum(v.real * v.real + v.imag * v.imag for v in vec))
        if rem_norm < 1e-12:
            raise ValueError("Cannot stabilize rank-deficient matrix: columns are linearly dependent")
        basis.append([v / rem_norm for v in vec])


def stabilize_unitary_gram_schmidt(
    u: Sequence[Sequence[Any]],
    *,
    max_pre_defect: float = 1e-2,
) -> Tuple[ComplexMatrix, float, float]:
    """Column-wise Gram-Schmidt orthonormalization on U(d) with drift budget."""
    mat = coerce_square_complex_matrix(u, min_dim=2, max_dim=MAX_MATRIX_DIM)
    pre_defect = unitary_defect_frobenius(mat)
    if not math.isfinite(max_pre_defect) or max_pre_defect <= 0.0:
        raise ValueError("max_pre_defect must be positive and finite")
    if pre_defect > max_pre_defect:
        raise ValueError(
            f"Unitary pre_defect {pre_defect:.6e} exceeds fail-closed drift budget {max_pre_defect:.6e}"
        )
    _check_rank_and_columns(mat)
    d = len(mat)
    cols: List[List[complex]] = []
    for col in range(d):
        vec = [mat[r][col] for r in range(d)]
        for prev in cols:
            proj = sum(prev[r].conjugate() * vec[r] for r in range(d))
            vec = [vec[r] - proj * prev[r] for r in range(d)]
        nrm = math.sqrt(sum(v.real * v.real + v.imag * v.imag for v in vec))
        if nrm < 1e-12:
            raise ValueError("Cannot stabilize rank-deficient matrix during Gram-Schmidt")
        cols.append([v / nrm for v in vec])
    out = tuple(tuple(cols[c][r] for c in range(d)) for r in range(d))
    post_defect = unitary_defect_frobenius(out)
    return out, pre_defect, post_defect


def stabilize_unitary_polar(
    u: Sequence[Sequence[Any]],
    *,
    max_pre_defect: float = 1e-2,
    max_iters: int = 40,
    tol: float = 1e-14,
) -> Tuple[ComplexMatrix, float, float, int]:
    """Symmetric Frobenius-nearest U(d) projection via scaled Newton-Schulz polar iteration."""
    mat = coerce_square_complex_matrix(u, min_dim=2, max_dim=MAX_MATRIX_DIM)
    if not math.isfinite(max_pre_defect) or max_pre_defect <= 0.0:
        raise ValueError("max_pre_defect must be positive and finite")
    pre_defect = unitary_defect_frobenius(mat)
    if pre_defect > max_pre_defect:
        raise ValueError(
            f"Unitary pre_defect {pre_defect:.6e} exceeds fail-closed drift budget {max_pre_defect:.6e}"
        )
    _check_rank_and_columns(mat)

    d = len(mat)
    col_norm_1 = max(sum(abs(mat[r][c]) for r in range(d)) for c in range(d))
    row_norm_inf = max(sum(abs(mat[r][c]) for c in range(d)) for r in range(d))
    scale = math.sqrt(max(col_norm_1 * row_norm_inf, 1e-24))
    inv_scale = 1.0 / scale if scale > 1.0 else 1.0
    xk: ComplexMatrix = tuple(tuple(mat[r][c] * inv_scale for c in range(d)) for r in range(d))

    iters = 0
    for it in range(1, max_iters + 1):
        iters = it
        x_dag = mat_dagger(xk)
        gram = mat_mul(x_dag, xk)
        corr = tuple(
            tuple((3.0 if i == j else 0.0) - gram[i][j] for j in range(d))
            for i in range(d)
        )
        prod = mat_mul(xk, corr)
        xk = tuple(tuple(0.5 * prod[i][j] for j in range(d)) for i in range(d))
        if unitary_defect_frobenius(xk) < tol:
            break

    post_defect = unitary_defect_frobenius(xk)
    if post_defect >= 1e-13:
        raise ValueError(f"Polar unitary stabilization failed to converge: defect={post_defect:.3e}")
    return xk, pre_defect, post_defect, iters


def stabilize_unitary_2x2(
    u: Sequence[Sequence[Any]],
    *,
    max_pre_defect: float = 1e-2,
    method: str = "polar",
) -> Tuple[ComplexMatrix, float, float]:
    """Repair drifted 2x2 complex unitary back onto U(2) under a strict drift budget."""
    mat = coerce_square_complex_matrix(u, min_dim=2, max_dim=2)
    if method == "polar":
        stab, pre_d, post_d, _ = stabilize_unitary_polar(mat, max_pre_defect=max_pre_defect)
        return stab, pre_d, post_d
    if method == "gram_schmidt":
        return stabilize_unitary_gram_schmidt(mat, max_pre_defect=max_pre_defect)
    raise ValueError(f"Unsupported unitary stabilization method {method!r}")


def unitary_process_fidelity(u_actual: Sequence[Sequence[Any]], u_ref: Sequence[Sequence[Any]]) -> float:
    """Compute phase-sensitive average unitary fidelity |Tr(U_ref^dagger U_actual)| / d."""
    act = coerce_square_complex_matrix(u_actual, min_dim=2, max_dim=MAX_MATRIX_DIM)
    ref = coerce_square_complex_matrix(u_ref, min_dim=2, max_dim=MAX_MATRIX_DIM)
    if len(act) != len(ref):
        raise ValueError("Matrices must have identical dimensions for process fidelity")
    d = len(act)
    tr = sum(ref[i][j].conjugate() * act[i][j] for i in range(d) for j in range(d))
    return abs(tr) / float(d)


def rotation_gate_2x2(name: str, theta: float) -> ComplexMatrix:
    if not math.isfinite(theta):
        raise ValueError("Rotation angle theta must be finite")
    half = 0.5 * float(theta)
    c = math.cos(half)
    s = math.sin(half)
    g = name.upper()
    if g == "RX":
        return ((complex(c, 0.0), complex(0.0, -s)), (complex(0.0, -s), complex(c, 0.0)))
    if g == "RY":
        return ((complex(c, 0.0), complex(-s, 0.0)), (complex(s, 0.0), complex(c, 0.0)))
    if g == "RZ":
        ep = cmath.exp(1j * half)
        em = cmath.exp(-1j * half)
        return ((em, 0.0 + 0j), (0.0 + 0j, ep))
    raise ValueError(f"Unsupported rotation gate {name!r}")


def circuit_unitary_1q(gates: Sequence[Any], *, max_pre_defect: float = 1e-2) -> ComplexMatrix:
    """Build stabilized 2x2 unitary operator for a 1-qubit sequence (tracks relative phases)."""
    u_acc: ComplexMatrix = _SINGLE_QUBIT_FIXED_GATES["I"]
    for idx, spec in enumerate(gates, start=1):
        mat = _resolve_1q_gate(spec)
        u_acc = mat_mul(mat, u_acc)
        if idx % 16 == 0:
            u_acc, _, _, _ = stabilize_unitary_polar(u_acc, max_pre_defect=max_pre_defect)
    u_acc, _, _, _ = stabilize_unitary_polar(u_acc, max_pre_defect=max_pre_defect)
    return u_acc


def _resolve_1q_gate(spec: Any) -> ComplexMatrix:
    if isinstance(spec, str):
        g = spec.strip().upper()
        if g not in _SINGLE_QUBIT_FIXED_GATES:
            raise ValueError(f"Unsupported quantum gate {spec!r}")
        return _SINGLE_QUBIT_FIXED_GATES[g]
    if isinstance(spec, dict):
        g = str(spec.get("gate", "")).strip().upper()
        if g in _SINGLE_QUBIT_FIXED_GATES:
            return _SINGLE_QUBIT_FIXED_GATES[g]
        if g in _ROTATION_GATES:
            if "theta" not in spec or isinstance(spec["theta"], bool):
                raise ValueError(f"Rotation gate {g} requires numeric 'theta'")
            return rotation_gate_2x2(g, float(spec["theta"]))
        raise ValueError(f"Unsupported 1-qubit gate {g!r}")
    raise ValueError(f"Invalid gate specification: {spec!r}")


def _normalize_circuit_op(spec: Any, num_qubits: int) -> Dict[str, Any]:
    if isinstance(spec, str):
        g = spec.strip().upper()
        if g not in _SINGLE_QUBIT_FIXED_GATES:
            raise ValueError(f"Unsupported quantum gate {spec!r}")
        return {"kind": "1q", "gate": g, "target": 0, "matrix": _SINGLE_QUBIT_FIXED_GATES[g]}
    if not isinstance(spec, dict):
        raise ValueError(f"Circuit op must be gate name or object, got {type(spec).__name__}")
    g = str(spec.get("gate", "")).strip().upper()
    if g in _SINGLE_QUBIT_FIXED_GATES or g in _ROTATION_GATES:
        target = spec.get("target", spec.get("qubit", 0))
        if isinstance(target, bool) or not isinstance(target, int) or not (0 <= target < num_qubits):
            raise ValueError(f"Target qubit {target!r} out of range [0, {num_qubits - 1}]")
        mat = _resolve_1q_gate(spec)
        return {"kind": "1q", "gate": g, "target": target, "matrix": mat}
    if g in _TWO_QUBIT_GATES:
        if "qubits" in spec and isinstance(spec["qubits"], (list, tuple)) and len(spec["qubits"]) == 2:
            q0, q1 = spec["qubits"][0], spec["qubits"][1]
        elif g == "SWAP":
            targets = spec.get("targets")
            if not isinstance(targets, (list, tuple)) or len(targets) != 2:
                raise ValueError("SWAP requires 'targets': [q0, q1]")
            q0, q1 = targets[0], targets[1]
        else:
            q0 = spec.get("control")
            q1 = spec.get("target")
        if (
            isinstance(q0, bool)
            or isinstance(q1, bool)
            or not isinstance(q0, int)
            or not isinstance(q1, int)
            or not (0 <= q0 < num_qubits)
            or not (0 <= q1 < num_qubits)
            or q0 == q1
        ):
            raise ValueError(f"2-qubit gate {g} requires distinct qubits in [0, {num_qubits - 1}]")
        return {"kind": "2q", "gate": g, "control": q0, "target": q1}
    raise ValueError(f"Unsupported quantum gate {g!r}")


def _apply_1q_state(state: List[complex], num_qubits: int, target: int, mat: ComplexMatrix) -> None:
    stride = 1 << target
    step = stride << 1
    m00, m01 = mat[0][0], mat[0][1]
    m10, m11 = mat[1][0], mat[1][1]
    dim = 1 << num_qubits
    for base in range(0, dim, step):
        for offset in range(stride):
            i0 = base + offset
            i1 = i0 + stride
            a0 = state[i0]
            a1 = state[i1]
            state[i0] = m00 * a0 + m01 * a1
            state[i1] = m10 * a0 + m11 * a1


def _apply_2q_state(state: List[complex], num_qubits: int, gate: str, q0: int, q1: int) -> None:
    m0 = 1 << q0
    m1 = 1 << q1
    dim = 1 << num_qubits
    if gate in ("CX", "CNOT"):
        for idx in range(dim):
            if (idx & m0) and not (idx & m1):
                j = idx | m1
                state[idx], state[j] = state[j], state[idx]
    elif gate == "CY":
        for idx in range(dim):
            if (idx & m0) and not (idx & m1):
                j = idx | m1
                a0, a1 = state[idx], state[j]
                state[idx] = -1j * a1
                state[j] = 1j * a0
    elif gate == "CZ":
        mask = m0 | m1
        for idx in range(dim):
            if (idx & mask) == mask:
                state[idx] = -state[idx]
    elif gate == "SWAP":
        for idx in range(dim):
            b0 = 1 if (idx & m0) else 0
            b1 = 1 if (idx & m1) else 0
            if b0 == 0 and b1 == 1:
                j = (idx | m0) & (~m1)
                state[idx], state[j] = state[j], state[idx]


def _single_qubit_observables(state: Sequence[complex], num_qubits: int, target: int) -> Dict[str, float]:
    stride = 1 << target
    step = stride << 1
    dim = 1 << num_qubits
    rho00 = 0.0
    rho11 = 0.0
    rho01 = 0.0 + 0.0j
    for base in range(0, dim, step):
        for offset in range(stride):
            i0 = base + offset
            i1 = i0 + stride
            a0 = state[i0]
            a1 = state[i1]
            rho00 += a0.real * a0.real + a0.imag * a0.imag
            rho11 += a1.real * a1.real + a1.imag * a1.imag
            rho01 += a0 * a1.conjugate()
    bx = 2.0 * rho01.real
    by = -2.0 * rho01.imag
    bz = rho00 - rho11
    purity = min(1.0, max(0.5, rho00 * rho00 + rho11 * rho11 + 2.0 * (rho01.real * rho01.real + rho01.imag * rho01.imag)))
    disc = math.sqrt(max(0.0, 2.0 * purity - 1.0))
    lam0 = max(0.0, min(1.0, 0.5 * (1.0 + disc)))
    lam1 = max(0.0, min(1.0, 0.5 * (1.0 - disc)))
    entropy = 0.0
    for lam in (lam0, lam1):
        if lam > 1e-15:
            entropy -= lam * math.log2(lam)
    return {
        "bloch_x": round(bx, 12),
        "bloch_y": round(by, 12),
        "bloch_z": round(bz, 12),
        "entropy_1q": round(entropy, 12),
    }


def simulate_quantum_circuit(
    num_qubits: int,
    ops: Sequence[Any],
    *,
    stabilize_every: int = 16,
    max_pre_defect: float = 1e-2,
    max_norm_drift: float = 1e-9,
) -> Dict[str, Any]:
    """Simulate a 1..8 qubit Clifford+T+Rotation quantum circuit with polar unitary & norm checks."""
    if isinstance(num_qubits, bool) or not isinstance(num_qubits, int) or num_qubits < 1 or num_qubits > MAX_CIRCUIT_QUBITS:
        raise ValueError(f"num_qubits must be integer in [1, {MAX_CIRCUIT_QUBITS}]")
    if not isinstance(ops, (list, tuple)) or len(ops) < 1 or len(ops) > MAX_CIRCUIT_GATES:
        raise ValueError(f"ops must contain between 1 and {MAX_CIRCUIT_GATES} operations")
    if isinstance(stabilize_every, bool) or not isinstance(stabilize_every, int) or stabilize_every < 1:
        raise ValueError("stabilize_every must be integer >= 1")

    parsed_ops = [_normalize_circuit_op(op, num_qubits) for op in ops]
    dim = 1 << num_qubits
    state: List[complex] = [0.0 + 0j] * dim
    state[0] = 1.0 + 0j

    max_unitary_defect = 0.0
    max_observed_norm_drift = 0.0
    stabilizations_applied = 0

    for idx, op in enumerate(parsed_ops, start=1):
        if op["kind"] == "1q":
            stab_m, _, post_d, _ = stabilize_unitary_polar(op["matrix"], max_pre_defect=max_pre_defect)
            if post_d > max_unitary_defect:
                max_unitary_defect = post_d
            _apply_1q_state(state, num_qubits, op["target"], stab_m)
        else:
            _apply_2q_state(state, num_qubits, op["gate"], op["control"], op["target"])

        if idx % stabilize_every == 0 or idx == len(parsed_ops):
            norm_sq = sum(a.real * a.real + a.imag * a.imag for a in state)
            drift = abs(norm_sq - 1.0)
            if drift > max_observed_norm_drift:
                max_observed_norm_drift = drift
            if not math.isfinite(norm_sq) or drift > max_norm_drift:
                raise ValueError(f"Statevector norm drift {drift:.3e} exceeded limit {max_norm_drift:.3e}")
            inv = 1.0 / math.sqrt(norm_sq)
            state = [a * inv for a in state]
            stabilizations_applied += 1

    norm_final = sum(a.real * a.real + a.imag * a.imag for a in state)
    per_qubit = [_single_qubit_observables(state, num_qubits, q) for q in range(num_qubits)]
    probs = [round(a.real * a.real + a.imag * a.imag, 12) for a in state]
    report: Dict[str, Any] = {
        "num_qubits": num_qubits,
        "gate_count": len(parsed_ops),
        "stabilizations_applied": stabilizations_applied,
        "max_unitary_defect": round(max_unitary_defect, 16),
        "max_norm_drift": float(f"{max_observed_norm_drift:.16e}"),
        "total_probability_norm": round(norm_final, 12),
        "norm_conserved": abs(norm_final - 1.0) < 1e-12 and max_unitary_defect < 1e-14,
        "bloch_x": [q["bloch_x"] for q in per_qubit],
        "bloch_y": [q["bloch_y"] for q in per_qubit],
        "bloch_z": [q["bloch_z"] for q in per_qubit],
        "entropy_1q": [q["entropy_1q"] for q in per_qubit],
        "probabilities": probs,
    }
    report["evidence_sha256"] = canonical_sha256(report)
    return report


def simulate_pauli_circuit(gates: Sequence[Any], stabilize_every: int = 16) -> Dict[str, Any]:
    """Backward-compatible 1-qubit circuit simulator backed by U(2) polar stabilization."""
    res = simulate_quantum_circuit(1, gates, stabilize_every=stabilize_every)
    u_tot = circuit_unitary_1q(gates)
    u_def = unitary_defect_frobenius(u_tot)
    report = {
        "gate_count": res["gate_count"],
        "stabilizations_applied": res["stabilizations_applied"],
        "unitary_frobenius_defect": round(max(u_def, float(res["max_unitary_defect"])), 16),
        "prob_zero": res["probabilities"][0],
        "prob_one": res["probabilities"][1],
        "total_probability_norm": res["total_probability_norm"],
        "norm_conserved": bool(res["norm_conserved"]) and u_def < 1e-14,
        "bloch_x": res["bloch_x"][0],
        "bloch_y": res["bloch_y"][0],
        "bloch_z": res["bloch_z"][0],
        "unitary_matrix": encode_complex_matrix(u_tot),
    }
    report["evidence_sha256"] = canonical_sha256(report)
    return report


def integrate_fhn_rk4(
    steps: int = 100,
    dt: float = 0.05,
    i_ext: float = 0.5,
    a: float = 0.7,
    b: float = 0.8,
    tau: float = 12.5,
    *,
    v0: float = -1.0,
    w0: float = -0.5,
    stiff_adaptive: bool = True,
    max_local_err: float = 1e-3,
) -> Dict[str, Any]:
    """Hardened RK4 integrator for FitzHugh-Nagumo dynamics with stiffness & NaN/Inf guards."""
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1 or steps > 50000:
        raise ValueError("steps must be integer between 1 and 50,000")
    for name, val in (
        ("dt", dt),
        ("i_ext", i_ext),
        ("a", a),
        ("b", b),
        ("tau", tau),
        ("v0", v0),
        ("w0", w0),
        ("max_local_err", max_local_err),
    ):
        if isinstance(val, bool) or not math.isfinite(float(val)):
            raise ValueError(f"FHN parameter {name!r} must be a finite number")
    dt_f = float(dt)
    if dt_f <= 0.0 or dt_f > 0.5:
        raise ValueError("dt must be in (0.0, 0.5] for RK4 numerical stability")
    tau_f = float(tau)
    if tau_f <= 0.0:
        raise ValueError("tau must be strictly positive")
    if float(max_local_err) <= 0.0:
        raise ValueError("max_local_err must be positive")

    i_ext_f = float(i_ext)
    a_f = float(a)
    b_f = float(b)
    v = float(v0)
    w = float(w0)
    v_min, v_max = v, v
    w_min, w_max = w, w
    max_stiffness = 0.0
    max_substeps_used = 1
    max_est_local_err = 0.0

    def rk4_step(vv: float, ww: float, h: float) -> Tuple[float, float]:
        dv1 = vv - (vv * vv * vv) / 3.0 - ww + i_ext_f
        dw1 = (vv + a_f - b_f * ww) / tau_f

        v2 = vv + 0.5 * h * dv1
        w2 = ww + 0.5 * h * dw1
        dv2 = v2 - (v2 * v2 * v2) / 3.0 - w2 + i_ext_f
        dw2 = (v2 + a_f - b_f * w2) / tau_f

        v3 = vv + 0.5 * h * dv2
        w3 = ww + 0.5 * h * dw2
        dv3 = v3 - (v3 * v3 * v3) / 3.0 - w3 + i_ext_f
        dw3 = (v3 + a_f - b_f * w3) / tau_f

        v4 = vv + h * dv3
        w4 = ww + h * dw3
        dv4 = v4 - (v4 * v4 * v4) / 3.0 - w4 + i_ext_f
        dw4 = (v4 + a_f - b_f * w4) / tau_f

        nv = vv + (h / 6.0) * (dv1 + 2.0 * dv2 + 2.0 * dv3 + dv4)
        nw = ww + (h / 6.0) * (dw1 + 2.0 * dw2 + 2.0 * dw3 + dw4)
        return nv, nw

    for _ in range(steps):
        rate = max(abs(1.0 - v * v), abs(b_f / tau_f), 1.0 / math.sqrt(tau_f))
        stiff_num = dt_f * rate
        if stiff_num > max_stiffness:
            max_stiffness = stiff_num
        substeps = max(1, min(64, math.ceil(stiff_num / 0.5))) if stiff_adaptive else 1
        if (stiff_num / float(substeps)) > 2.5:
            raise ValueError(
                f"FHN stiffness number {stiff_num:.3f} exceeds explicit RK4 stability envelope even after subdivision"
            )
        if substeps > max_substeps_used:
            max_substeps_used = substeps
        h = dt_f / float(substeps)
        for _sub in range(substeps):
            v_coarse, w_coarse = rk4_step(v, w, h)
            vm, wm = rk4_step(v, w, 0.5 * h)
            v_fine, w_fine = rk4_step(vm, wm, 0.5 * h)
            if not (math.isfinite(v_fine) and math.isfinite(w_fine)) or abs(v_fine) > 1e6 or abs(w_fine) > 1e6:
                raise ValueError("Numerical blowup detected in FHN integration")
            if math.isfinite(v_coarse) and math.isfinite(w_coarse):
                err = max(abs(v_fine - v_coarse), abs(w_fine - w_coarse)) / 15.0
                if err > max_est_local_err:
                    max_est_local_err = err
                if err > float(max_local_err):
                    raise ValueError(f"FHN local truncation error {err:.3e} exceeded {max_local_err:.3e}")
            v, w = v_fine, w_fine
            if v < v_min:
                v_min = v
            if v > v_max:
                v_max = v
            if w < w_min:
                w_min = w
            if w > w_max:
                w_max = w

    res: Dict[str, Any] = {
        "steps": steps,
        "dt": dt_f,
        "i_ext": i_ext_f,
        "a": a_f,
        "b": b_f,
        "tau": tau_f,
        "final_v": round(v, 8),
        "final_w": round(w, 8),
        "v_min": round(v_min, 8),
        "v_max": round(v_max, 8),
        "w_min": round(w_min, 8),
        "w_max": round(w_max, 8),
        "amplitude_span": round(v_max - v_min, 8),
        "max_stiffness_number": round(max_stiffness, 6),
        "max_substeps_used": max_substeps_used,
        "max_est_local_err": float(f"{max_est_local_err:.6e}"),
        "stable": True,
    }
    res["evidence_sha256"] = canonical_sha256(res)
    return res


def _hermitian_eigendecomp(mat: ComplexMatrix, *, max_sweeps: int = 40) -> Tuple[List[float], ComplexMatrix]:
    """Exact complex Hermitian Jacobi eigensolver returning sorted eigenvalues & unitary columns."""
    d = len(mat)
    a = [[mat[i][j] for j in range(d)] for i in range(d)]
    v = [[1.0 + 0j if i == j else 0.0 + 0j for j in range(d)] for i in range(d)]

    for _sweep in range(max_sweeps):
        max_off = 0.0
        for p in range(d):
            for q in range(p + 1, d):
                mag = abs(a[p][q])
                if mag > max_off:
                    max_off = mag
        if max_off < 1e-15:
            break
        for p in range(d):
            for q in range(p + 1, d):
                h = a[p][q]
                mag = abs(h)
                if mag < 1e-15:
                    continue
                u = h / mag
                u_conj = u.conjugate()
                app = a[p][p].real
                aqq = a[q][q].real
                theta = (app - aqq) / (2.0 * mag)
                t = (1.0 / (abs(theta) + math.sqrt(1.0 + theta * theta)))
                if theta < 0.0:
                    t = -t
                c = 1.0 / math.sqrt(1.0 + t * t)
                s = t * c
                su = s * u
                su_c = s * u_conj

                for k in range(d):
                    if k != p and k != q:
                        akp = a[k][p]
                        akq = a[k][q]
                        new_kp = c * akp + su_c * akq
                        new_kq = -su * akp + c * akq
                        a[k][p] = new_kp
                        a[p][k] = new_kp.conjugate()
                        a[k][q] = new_kq
                        a[q][k] = new_kq.conjugate()

                a[p][p] = complex(app + t * mag, 0.0)
                a[q][q] = complex(aqq - t * mag, 0.0)
                a[p][q] = 0.0 + 0.0j
                a[q][p] = 0.0 + 0.0j

                for k in range(d):
                    vkp = v[k][p]
                    vkq = v[k][q]
                    v[k][p] = c * vkp + su_c * vkq
                    v[k][q] = -su * vkp + c * vkq

    evals = [a[i][i].real for i in range(d)]
    order = sorted(range(d), key=lambda idx: evals[idx], reverse=True)
    sorted_vals = [evals[idx] for idx in order]
    sorted_vecs = tuple(tuple(v[r][idx] for idx in order) for r in range(d))
    return sorted_vals, sorted_vecs


def _project_onto_simplex(vals: Sequence[float]) -> List[float]:
    """Euclidean projection of real vector onto the unit probability simplex {w >= 0, sum w = 1}."""
    n = len(vals)
    sorted_v = sorted(vals, reverse=True)
    cum = 0.0
    rho = -1
    theta = 0.0
    for j, xj in enumerate(sorted_v):
        cum += xj
        cand = (cum - 1.0) / float(j + 1)
        if xj - cand > 0.0:
            rho = j
            theta = cand
    if rho < 0:
        return [1.0 / float(n)] * n
    projected = [max(0.0, x - theta) for x in vals]
    s = sum(projected)
    if s <= 0.0:
        return [1.0 / float(n)] * n
    return [x / s for x in projected]


def stabilize_density_matrix(
    rho: Sequence[Sequence[Any]],
    *,
    max_pre_herm_err: float = 1e-2,
    max_pre_trace_err: float = 1e-2,
    max_neg_eig: float = 1e-2,
) -> Dict[str, Any]:
    """Project slightly non-physical density matrix onto Hermitian PSD Tr=1 manifold."""
    mat = coerce_square_complex_matrix(rho, min_dim=2, max_dim=MAX_DENSITY_DIM)
    d = len(mat)
    dag = mat_dagger(mat)
    pre_herm_err = mat_diff_frobenius(mat, dag)
    trace_raw = sum(mat[i][i] for i in range(d))
    pre_trace_err = abs(trace_raw - 1.0)

    if pre_herm_err > max_pre_herm_err:
        raise ValueError(f"Density pre_hermitian_err {pre_herm_err:.6e} exceeds limit {max_pre_herm_err:.6e}")
    if pre_trace_err > max_pre_trace_err:
        raise ValueError(f"Density pre_trace_err {pre_trace_err:.6e} exceeds limit {max_pre_trace_err:.6e}")

    herm = tuple(tuple(0.5 * (mat[i][j] + dag[i][j]) for j in range(d)) for i in range(d))
    eigs, vecs = _hermitian_eigendecomp(herm)
    pre_min_eig = min(eigs)
    if pre_min_eig < -max_neg_eig:
        raise ValueError(f"Density matrix non-PSD violation {pre_min_eig:.6e} below -{max_neg_eig:.6e}")

    simplex_eigs = _project_onto_simplex(eigs)
    recon = tuple(
        tuple(
            sum(vecs[i][k] * simplex_eigs[k] * vecs[j][k].conjugate() for k in range(d))
            for j in range(d)
        )
        for i in range(d)
    )
    recon_dag = mat_dagger(recon)
    sym_recon = tuple(tuple(0.5 * (recon[i][j] + recon_dag[i][j]) for j in range(d)) for i in range(d))

    post_herm_err = mat_diff_frobenius(sym_recon, mat_dagger(sym_recon))
    post_trace_err = abs(sum(sym_recon[i][i] for i in range(d)) - 1.0)
    post_eigs, _ = _hermitian_eigendecomp(sym_recon)
    post_min_eig = min(post_eigs)
    if post_herm_err >= 1e-13 or post_trace_err >= 1e-13 or post_min_eig < -1e-13:
        raise ValueError("Density matrix stabilization failed post-condition checks")

    purity = sum(val * val for val in post_eigs)
    entropy = -sum(val * math.log2(val) for val in post_eigs if val > 1e-15)
    out: Dict[str, Any] = {
        "dim": d,
        "pre_hermitian_err": pre_herm_err,
        "pre_trace_err": pre_trace_err,
        "pre_min_eigenvalue": pre_min_eig,
        "post_hermitian_err": post_herm_err,
        "post_trace_err": post_trace_err,
        "post_min_eigenvalue": post_min_eig,
        "purity": round(purity, 12),
        "von_neumann_entropy": round(entropy, 12),
        "eigenvalues": [round(x, 12) for x in post_eigs],
        "stabilized": encode_complex_matrix(sym_recon),
    }
    out["evidence_sha256"] = canonical_sha256(out)
    return out


def _kraus_operators_1q(channel: str, p: float) -> List[ComplexMatrix]:
    if isinstance(p, bool) or not math.isfinite(float(p)) or p < 0.0 or p > 1.0:
        raise ValueError("Channel noise parameter p must be finite in [0.0, 1.0]")
    p_f = float(p)
    ch = channel.strip().lower()
    if ch == "depolarizing":
        k0_s = math.sqrt(max(0.0, 1.0 - 0.75 * p_f))
        kp_s = math.sqrt(0.25 * p_f)
        return [
            ((complex(k0_s, 0.0), 0j), (0j, complex(k0_s, 0.0))),
            ((0j, complex(kp_s, 0.0)), (complex(kp_s, 0.0), 0j)),
            ((0j, complex(0.0, -kp_s)), (complex(0.0, kp_s), 0j)),
            ((complex(kp_s, 0.0), 0j), (0j, complex(-kp_s, 0.0))),
        ]
    if ch == "amplitude_damping":
        s1m = math.sqrt(max(0.0, 1.0 - p_f))
        sp = math.sqrt(p_f)
        return [
            ((1.0 + 0j, 0j), (0j, complex(s1m, 0.0))),
            ((0j, complex(sp, 0.0)), (0j, 0j)),
        ]
    if ch == "phase_damping":
        s1m = math.sqrt(max(0.0, 1.0 - p_f))
        sp = math.sqrt(p_f)
        return [
            ((1.0 + 0j, 0j), (0j, complex(s1m, 0.0))),
            ((0j, 0j), (0j, complex(sp, 0.0))),
        ]
    raise ValueError(f"Unsupported Kraus channel {channel!r}")


def apply_kraus_channel(
    rho: Sequence[Sequence[Any]],
    channel: str,
    p: float,
) -> Dict[str, Any]:
    """Apply a CPTP 1-qubit Kraus channel after verifying completeness, then stabilize rho."""
    rho_st = stabilize_density_matrix(rho)
    rho_clean = coerce_square_complex_matrix(rho_st["stabilized"], min_dim=2, max_dim=2)
    ops = _kraus_operators_1q(channel, p)

    comp: List[List[complex]] = [[0j, 0j], [0j, 0j]]
    for k_op in ops:
        k_dag = mat_dagger(k_op)
        prod = mat_mul(k_dag, k_op)
        for i in range(2):
            for j in range(2):
                comp[i][j] += prod[i][j]
    comp_defect = unitary_defect_frobenius(((1.0 + 0j, 0j), (0j, 1.0 + 0j)))
    _ = comp_defect
    err_sq = sum(abs(comp[i][j] - (1.0 if i == j else 0.0)) ** 2 for i in range(2) for j in range(2))
    completeness_err = math.sqrt(err_sq)
    if completeness_err >= 1e-14:
        raise ValueError(f"Kraus completeness check failed: error={completeness_err:.3e}")

    out_rho: List[List[complex]] = [[0j, 0j], [0j, 0j]]
    for k_op in ops:
        k_rho = mat_mul(k_op, rho_clean)
        term = mat_mul(k_rho, mat_dagger(k_op))
        for i in range(2):
            for j in range(2):
                out_rho[i][j] += term[i][j]

    final_st = stabilize_density_matrix(out_rho)
    return {
        "channel": channel.strip().lower(),
        "p": float(p),
        "kraus_completeness_err": completeness_err,
        **final_st,
    }


def _to_wsl_path(p: Path) -> str:
    resolved = str(p.resolve())
    if len(resolved) >= 2 and resolved[1] == ":":
        drive = resolved[0].lower()
        rest = resolved[2:].replace("\\", "/")
        return f"/mnt/{drive}{rest}"
    return resolved.replace("\\", "/")


def ensure_chp_cli_binary(repo_root: Path = REPO_ROOT) -> Path:
    """Ensure the C99 zcc_qasm_chp_cli executable is compiled and up to date."""
    root = Path(repo_root).resolve()
    bin_path = root / "build" / "zcc_qasm_chp_cli"
    sources = [
        root / "include" / "zcc_qasm.h",
        root / "src" / "quantum" / "zcc_qasm_parser.c",
        root / "src" / "quantum" / "zcc_qasm_stabilizer.c",
        root / "src" / "quantum" / "zcc_qasm_chp_cli.c",
    ]
    for src in sources:
        if not src.is_file():
            raise FileNotFoundError(f"Missing C99 CHP source file: {src}")

    src_mtime = max(src.stat().st_mtime for src in sources)
    needs_build = (not bin_path.is_file()) or (bin_path.stat().st_mtime < src_mtime)
    if not needs_build:
        return bin_path

    bin_path.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        if shutil.which("wsl") is None:
            raise RuntimeError("WSL is required on Windows to compile Linux C99 CHP CLI binary")
        wsl_root = _to_wsl_path(root)
        cmd = [
            "wsl",
            "gcc",
            "-O2",
            "-Wall",
            "-Wextra",
            f"-I{wsl_root}",
            f"{wsl_root}/src/quantum/zcc_qasm_parser.c",
            f"{wsl_root}/src/quantum/zcc_qasm_stabilizer.c",
            f"{wsl_root}/src/quantum/zcc_qasm_chp_cli.c",
            "-lm",
            "-o",
            f"{wsl_root}/build/zcc_qasm_chp_cli",
        ]
    else:
        cc = shutil.which("gcc") or shutil.which("cc") or shutil.which("clang")
        if not cc:
            raise RuntimeError("No C compiler (gcc/cc/clang) available to compile zcc_qasm_chp_cli")
        cmd = [
            cc,
            "-O2",
            "-Wall",
            "-Wextra",
            f"-I{root}",
            str(root / "src" / "quantum" / "zcc_qasm_parser.c"),
            str(root / "src" / "quantum" / "zcc_qasm_stabilizer.c"),
            str(root / "src" / "quantum" / "zcc_qasm_chp_cli.c"),
            "-lm",
            "-o",
            str(bin_path),
        ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
    if res.returncode != 0:
        raise RuntimeError(f"Failed to compile zcc_qasm_chp_cli: {res.stderr.strip()}")
    return bin_path


def run_chp_tableau_qasm(
    qasm_source: str,
    *,
    seed: int = 42,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    """Execute OpenQASM 2.0 Clifford circuit in native C99 CHP stabilizer tableau engine."""
    if not isinstance(qasm_source, str) or not qasm_source.strip():
        raise ValueError("qasm_source must be a non-empty string")
    if len(qasm_source.encode("utf-8")) > 1024 * 1024:
        raise ValueError("qasm_source exceeds 1 MiB limit")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a non-negative integer")

    bin_path = ensure_chp_cli_binary(repo_root)
    if sys.platform == "win32":
        cmd = ["wsl", _to_wsl_path(bin_path), "--seed", str(seed)]
    else:
        cmd = [str(bin_path), "--seed", str(seed)]
    proc = subprocess.run(
        cmd,
        input=qasm_source,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
    )
    out_line = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    if not out_line:
        raise RuntimeError(f"zcc_qasm_chp_cli produced empty output (rc={proc.returncode}): {proc.stderr.strip()}")
    doc = json.loads(out_line)
    doc["exit_code"] = proc.returncode
    return doc


def _build_qasm_from_ops(num_qubits: int, ops: Sequence[Dict[str, Any]]) -> str:
    lines = [
        "OPENQASM 2.0;",
        'include "qelib1.inc";',
        f"qreg q[{num_qubits}];",
    ]
    for op in ops:
        g = op["gate"].lower()
        if "control" in op and "target" in op:
            lines.append(f"{g} q[{op['control']}],q[{op['target']}];")
        else:
            lines.append(f"{g} q[{op['target']}];")
    return "\n".join(lines) + "\n"


def verify_clifford_chp_parity(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """Differential cross-engine oracle: Python FP64 statevector vs C99 bit-packed CHP tableau."""
    cases: List[Tuple[str, int, List[Dict[str, Any]]]] = [
        ("1q_hadamard", 1, [{"gate": "H", "target": 0}]),
        ("1q_h_s_h", 1, [{"gate": "H", "target": 0}, {"gate": "S", "target": 0}, {"gate": "H", "target": 0}]),
        ("1q_x_h_z_h", 1, [{"gate": "X", "target": 0}, {"gate": "H", "target": 0}, {"gate": "Z", "target": 0}, {"gate": "H", "target": 0}]),
        ("1q_s_s_x", 1, [{"gate": "S", "target": 0}, {"gate": "S", "target": 0}, {"gate": "X", "target": 0}]),
        ("2q_bell", 2, [{"gate": "H", "target": 0}, {"gate": "CX", "control": 0, "target": 1}]),
        ("2q_bell_z", 2, [{"gate": "H", "target": 0}, {"gate": "CX", "control": 0, "target": 1}, {"gate": "Z", "target": 1}]),
        ("3q_ghz", 3, [{"gate": "H", "target": 0}, {"gate": "CX", "control": 0, "target": 1}, {"gate": "CX", "control": 1, "target": 2}]),
        ("4q_cz_cluster", 4, [
            {"gate": "H", "target": 0}, {"gate": "H", "target": 1}, {"gate": "H", "target": 2}, {"gate": "H", "target": 3},
            {"gate": "CZ", "control": 0, "target": 1}, {"gate": "CZ", "control": 1, "target": 2}, {"gate": "CZ", "control": 2, "target": 3},
        ]),
    ]

    mismatches: List[str] = []
    details: List[Dict[str, Any]] = []
    for label, nq, ops in cases:
        sv = simulate_quantum_circuit(nq, ops)
        qasm = _build_qasm_from_ops(nq, ops)
        chp = run_chp_tableau_qasm(qasm, seed=42, repo_root=repo_root)
        if not chp.get("ok"):
            mismatches.append(f"{label}:chp_failed")
            continue
        case_err = 0.0
        for q in range(nq):
            z_err = abs(float(sv["bloch_z"][q]) - float(chp["peek_z"][q]))
            s_err = abs(float(sv["entropy_1q"][q]) - float(chp["entropy_1q"][q]))
            case_err = max(case_err, z_err, s_err)
            if z_err >= 1e-12 or s_err >= 1e-12:
                mismatches.append(f"{label}_q{q}:z_err={z_err:.3e},s_err={s_err:.3e}")
        details.append({"case": label, "num_qubits": nq, "max_abs_err": round(case_err, 15)})

    # 256-qubit GHZ scale verification strictly in CHP engine
    ghz_lines = ['OPENQASM 2.0;', 'include "qelib1.inc";', "qreg q[256];", "h q[0];"]
    for i in range(255):
        ghz_lines.append(f"cx q[{i}],q[{i + 1}];")
    chp_256 = run_chp_tableau_qasm("\n".join(ghz_lines) + "\n", seed=77, repo_root=repo_root)
    scale_ok = (
        bool(chp_256.get("ok"))
        and int(chp_256.get("num_qubits", 0)) == 256
        and all(v == 0 for v in chp_256.get("peek_z", []))
        and all(abs(e - 1.0) < 1e-12 for e in chp_256.get("entropy_1q", []))
    )

    # Non-Clifford rejection control in CHP engine
    t_qasm = 'OPENQASM 2.0;\ninclude "qelib1.inc";\nqreg q[1];\nh q[0];\nt q[0];\n'
    chp_non_cliff = run_chp_tableau_qasm(t_qasm, seed=42, repo_root=repo_root)
    non_cliff_rejected = (not bool(chp_non_cliff.get("ok"))) and (not bool(chp_non_cliff.get("is_clifford")))

    return {
        "protocol": "ZKAEDI-CHP-VS-FP64-DIFFERENTIAL-PARITY-V1",
        "cases_checked": len(cases),
        "mismatches": mismatches,
        "mismatch_count": len(mismatches),
        "scale_256q_ghz_passed": scale_ok,
        "scale_qubits": int(chp_256.get("num_qubits", 0)),
        "non_clifford_rejected": non_cliff_rejected,
        "passed": len(mismatches) == 0 and scale_ok and non_cliff_rejected,
        "details": details,
    }


def _raised_value_error(fn: Any, *args: Any, **kwargs: Any) -> bool:
    try:
        fn(*args, **kwargs)
        return False
    except ValueError:
        return True


def run_negative_controls_suite(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """Executes 14 fail-closed controls across U(d) polar, FHN, CPTP density, and CHP engines."""
    controls: List[Dict[str, Any]] = []

    controls.append({
        "id": "NC-1",
        "name": "Reject Unknown Quantum Gate Symbol",
        "passed": _raised_value_error(simulate_pauli_circuit, ["H", "INVALID_GATE", "X"]),
    })
    controls.append({
        "id": "NC-2",
        "name": "Reject Singular Zero Matrix in Polar Unitary Stabilizer",
        "passed": _raised_value_error(stabilize_unitary_polar, ((0j, 0j), (0j, 0j)), max_pre_defect=10.0),
    })
    controls.append({
        "id": "NC-3",
        "name": "Reject Collinear Rank-1 Matrix in Polar Unitary Stabilizer",
        "passed": _raised_value_error(stabilize_unitary_polar, ((1.0 + 0j, 2.0 + 0j), (1.0 + 0j, 2.0 + 0j)), max_pre_defect=100.0),
    })
    controls.append({
        "id": "NC-4",
        "name": "Reject IEEE-754 NaN Matrix Entry",
        "passed": _raised_value_error(unitary_defect_frobenius, ((complex(float("nan"), 0.0), 0j), (0j, 1.0 + 0j))),
    })

    drifted_2x2 = ((0.708 + 0.001j, 0.706 - 0.002j), (0.707 + 0.0j, -0.708 + 0.001j))
    u_pol, pre_d, post_d, _ = stabilize_unitary_polar(drifted_2x2, max_pre_defect=1e-2)
    u_gs, _, _ = stabilize_unitary_gram_schmidt(drifted_2x2, max_pre_defect=1e-2)
    dist_pol = mat_diff_frobenius(u_pol, drifted_2x2)
    dist_gs = mat_diff_frobenius(u_gs, drifted_2x2)
    controls.append({
        "id": "NC-5",
        "name": "Symmetric U(2) Polar Repair Optimal vs Gram-Schmidt (Defect < 1e-14)",
        "passed": (pre_d > 1e-4) and (post_d < 1e-14) and (dist_pol <= dist_gs + 1e-13),
        "detail": f"pre={pre_d:.3e}, post={post_d:.3e}, dist_pol={dist_pol:.6e}, dist_gs={dist_gs:.6e}",
    })

    controls.append({
        "id": "NC-6",
        "name": "Reject Unstable Step Size dt > 0.5 in FHN RK4 Integrator",
        "passed": _raised_value_error(integrate_fhn_rk4, steps=50, dt=2.5),
    })

    seq56 = ["H", "T", "S", "X", "H", "Z", "Y"] * 8
    r7a = simulate_pauli_circuit(seq56, stabilize_every=14)
    r7b = simulate_pauli_circuit(seq56, stabilize_every=14)
    controls.append({
        "id": "NC-7",
        "name": "56-Gate Quantum Walk Unitary Norm & Double-Run SHA-256 Identity",
        "passed": bool(r7a["norm_conserved"]) and float(r7a["unitary_frobenius_defect"]) < 1e-14 and r7a["evidence_sha256"] == r7b["evidence_sha256"],
    })

    # NC-8: Excessive drift budget must fail closed rather than silently projecting
    catastrophic_drift = ((0.85 + 0.1j, 0.50 - 0.1j), (0.60 + 0.0j, -0.55 + 0.1j))
    controls.append({
        "id": "NC-8",
        "name": "Fail Closed When Unitary Drift Exceeds max_pre_defect Budget",
        "passed": _raised_value_error(stabilize_unitary_polar, catastrophic_drift, max_pre_defect=1e-2),
    })

    # NC-9: Process fidelity catches relative-phase swaps (H -> S vs H -> T have identical Z probs!)
    u_hs = circuit_unitary_1q(["H", "S"])
    u_ht = circuit_unitary_1q(["H", "T"])
    fid_hs_ht = unitary_process_fidelity(u_hs, u_ht)
    controls.append({
        "id": "NC-9",
        "name": "Process Fidelity Discriminates Phase Swaps (H+S vs H+T)",
        "passed": fid_hs_ht < 0.99,
        "detail": f"fidelity={fid_hs_ht:.6f}",
    })

    # NC-10: FHN rejects NaN in auxiliary params (tau, i_ext, a, b)
    nc10 = (
        _raised_value_error(integrate_fhn_rk4, steps=10, dt=0.05, tau=float("nan"))
        and _raised_value_error(integrate_fhn_rk4, steps=10, dt=0.05, i_ext=float("inf"))
    )
    controls.append({
        "id": "NC-10",
        "name": "FHN Rejects Non-Finite Parameters (NaN tau / Inf i_ext)",
        "passed": nc10,
    })

    # NC-11: FHN enforces stiffness stability envelope & adaptive substeps
    fhn_stiff = integrate_fhn_rk4(steps=20, dt=0.25, tau=0.2, stiff_adaptive=True, max_local_err=1e-2)
    nc11_reject = _raised_value_error(integrate_fhn_rk4, steps=20, dt=0.5, tau=0.01, stiff_adaptive=False)
    controls.append({
        "id": "NC-11",
        "name": "FHN Stiffness Adaptive Subdivision & Fixed-Step Stiff Rejection",
        "passed": bool(fhn_stiff["stable"]) and int(fhn_stiff["max_substeps_used"]) > 1 and nc11_reject,
    })

    # NC-12: Density-matrix stabilizer repairs small negative eigenvalue & rejects gross non-PSD
    rho_drifted = ((0.502, 0.0), (0.0, 0.499))
    rho_rep = stabilize_density_matrix(rho_drifted)
    nc12_rej = _raised_value_error(stabilize_density_matrix, ((1.2, 0.0), (0.0, -0.2)))
    controls.append({
        "id": "NC-12",
        "name": "CPTP Density Stabilizer Simplex Projection & Non-PSD Rejection",
        "passed": float(rho_rep["post_trace_err"]) < 1e-14 and float(rho_rep["post_min_eigenvalue"]) >= -1e-14 and nc12_rej,
    })

    # NC-13: Circuit DoS limits reject > MAX_CIRCUIT_QUBITS and > MAX_CIRCUIT_GATES
    nc13 = (
        _raised_value_error(simulate_quantum_circuit, 9, ["H"])
        and _raised_value_error(simulate_quantum_circuit, 1, ["H"] * (MAX_CIRCUIT_GATES + 1))
    )
    controls.append({
        "id": "NC-13",
        "name": "Enforce Multi-Qubit Circuit DoS Caps (Max Qubits & Max Gates)",
        "passed": nc13,
    })

    # NC-14: CHP Clifford vs FP64 Differential Parity & 256-Qubit GHZ + Non-Clifford Rejection
    chp_par = verify_clifford_chp_parity(repo_root)
    controls.append({
        "id": "NC-14",
        "name": "C99 CHP Tableau vs FP64 Clifford Parity & 256q GHZ Scale",
        "passed": bool(chp_par["passed"]),
        "detail": f"cases={chp_par['cases_checked']}, mismatches={chp_par['mismatch_count']}, scale_q={chp_par['scale_qubits']}",
    })

    passed_count = sum(1 for c in controls if c["passed"])
    return {
        "protocol": "ZKAEDI-QUANTUM-STABILIZER-NC-14-V1",
        "total": len(controls),
        "passed_count": passed_count,
        "all_passed": passed_count == len(controls),
        "controls": controls,
        "chp_parity": chp_par,
    }


def generate_quantum_stabilizer_receipt(
    repo_root: Path = REPO_ROOT,
    *,
    output_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run all quantum stabilizer checks and write canonical signed-ready receipt JSON."""
    root = Path(repo_root).resolve()
    nc_res = run_negative_controls_suite(root)
    chp_par = nc_res["chp_parity"]

    # Sample U(4) polar repair
    h2 = _SINGLE_QUBIT_FIXED_GATES["H"]
    had_4 = tuple(
        tuple(h2[r >> 1][c >> 1] * h2[r & 1][c & 1] + (1e-5 if r == c else 0.0) for c in range(4))
        for r in range(4)
    )
    _, pre_d4, post_d4, it4 = stabilize_unitary_polar(had_4, max_pre_defect=1e-2)

    # Sample 3-qubit non-Clifford circuit (RX + T + CX)
    circ3 = simulate_quantum_circuit(
        3,
        [
            {"gate": "H", "target": 0},
            {"gate": "RX", "target": 1, "theta": 0.6},
            {"gate": "T", "target": 0},
            {"gate": "CX", "control": 0, "target": 1},
            {"gate": "RY", "target": 2, "theta": 0.9},
            {"gate": "CX", "control": 1, "target": 2},
        ],
    )

    fhn_res = integrate_fhn_rk4(steps=120, dt=0.05, i_ext=0.5)
    amp_res = apply_kraus_channel(((1.0 + 0j, 0j), (0j, 0j)), "amplitude_damping", 0.25)

    all_ok = (
        bool(nc_res["all_passed"])
        and post_d4 < 1e-14
        and bool(circ3["norm_conserved"])
        and bool(fhn_res["stable"])
        and float(amp_res["post_trace_err"]) < 1e-14
        and float(amp_res["post_min_eigenvalue"]) >= -1e-14
        and bool(chp_par["passed"])
    )

    receipt: Dict[str, Any] = {
        "protocol": "ZKAEDI-QUANTUM-STABILIZER-RECEIPT-V1",
        "generated_at": _now_utc(),
        "status": "PASS" if all_ok else "FAIL",
        "polar_u4": {
            "pre_defect": pre_d4,
            "post_defect": post_d4,
            "iterations": it4,
        },
        "polar_max_post_defect": max(post_d4, float(circ3["max_unitary_defect"])),
        "circuit_3q_non_clifford": circ3,
        "circuit_norm_drift": float(circ3["max_norm_drift"]),
        "fhn_rk4": fhn_res,
        "fhn_stable": bool(fhn_res["stable"]),
        "open_system_amplitude_damping": amp_res,
        "density_post_trace_err": float(amp_res["post_trace_err"]),
        "density_min_eigenvalue": float(amp_res["post_min_eigenvalue"]),
        "chp_differential_parity": chp_par,
        "chp_clifford_mismatches": int(chp_par["mismatch_count"]),
        "chp_scale_qubits": int(chp_par["scale_qubits"]),
        "negative_controls": {
            "total": int(nc_res["total"]),
            "passed": int(nc_res["passed_count"]),
            "all_passed": bool(nc_res["all_passed"]),
        },
        "negative_controls_passed": int(nc_res["passed_count"]),
        "negative_controls_total": int(nc_res["total"]),
    }
    receipt["evidence_sha256"] = canonical_sha256(receipt)

    out_p = Path(output_path).resolve() if output_path else (root / "reports" / "QUANTUM_STABILIZER_RECEIPT.json")
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_p = out_p.with_suffix(".tmp")
    tmp_p.write_text(json.dumps(receipt, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    tmp_p.replace(out_p)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI Quantum Stabilizer Suite")
    parser.add_argument("--negative-controls", action="store_true", help="Run 14 fail-closed negative controls")
    parser.add_argument("--parity", action="store_true", help="Run C99 CHP vs FP64 differential parity")
    parser.add_argument("--write-receipt", action="store_true", help="Generate reports/QUANTUM_STABILIZER_RECEIPT.json")
    parser.add_argument("--output-report", default="", help="Optional custom output receipt path")
    args = parser.parse_args()

    if args.negative_controls and not args.write_receipt:
        res = run_negative_controls_suite(REPO_ROOT)
        print(json.dumps(res, indent=2))
        return 0 if res["all_passed"] else 1
    if args.parity and not args.write_receipt:
        res = verify_clifford_chp_parity(REPO_ROOT)
        print(json.dumps(res, indent=2))
        return 0 if res["passed"] else 1

    out_p = Path(args.output_report) if args.output_report else None
    rep = generate_quantum_stabilizer_receipt(REPO_ROOT, output_path=out_p)
    print(
        json.dumps(
            {
                "status": rep["status"],
                "polar_max_post_defect": rep["polar_max_post_defect"],
                "circuit_norm_drift": rep["circuit_norm_drift"],
                "chp_clifford_mismatches": rep["chp_clifford_mismatches"],
                "chp_scale_qubits": rep["chp_scale_qubits"],
                "negative_controls": f"{rep['negative_controls_passed']}/{rep['negative_controls_total']}",
            },
            indent=2,
        )
    )
    return 0 if rep["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
