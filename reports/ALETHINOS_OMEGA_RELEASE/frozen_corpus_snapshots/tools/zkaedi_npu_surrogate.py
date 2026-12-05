#!/usr/bin/env python3
"""Neural [Mo2Fe6S8C] Force-Field Surrogate: RTX 5070 Train, Zero-Dep ONNX Export, DirectML/CPU Rollout & XDNA 2 NPU."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Tuple

if TYPE_CHECKING:
    import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent
MODELS_DIR = REPO_ROOT / "models"
BUILD_DIR = REPO_ROOT / "build"
REPORTS_DIR = REPO_ROOT / "reports"

if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from zkaedi_env import wsl_python_bash_cmd  # noqa: E402

DML_PYTHON = REPO_ROOT / ".venv-dml" / "Scripts" / "python.exe"
ONNX_PATH = MODELS_DIR / "catalyst_force_surrogate.onnx"
VAL_NPZ_PATH = BUILD_DIR / "surrogate_val_ref.npz"
COULOMB_K = 14.39965
EPS_S2 = 0.25


def _cluster_atoms() -> List[Tuple[float, float, float, float, float, float]]:
    atoms: List[Tuple[float, float, float, float, float, float]] = [
        (0.0, 0.0, 0.0, -1.50 * COULOMB_K, 4.0 * 0.008, 1.50 ** 2),
    ]
    for k in range(6):
        angle = k * math.pi / 3.0
        atoms.append((2.00 * math.cos(angle), 2.00 * math.sin(angle), 0.0, 1.20 * COULOMB_K, 4.0 * 0.015, 1.80 ** 2))
    atoms.append((0.0, 0.0, 2.80, 1.50 * COULOMB_K, 4.0 * 0.020, 2.00 ** 2))
    atoms.append((0.0, 0.0, -2.80, 1.50 * COULOMB_K, 4.0 * 0.020, 2.00 ** 2))
    for sx in (-1.70, 1.70):
        for sy in (-1.70, 1.70):
            for sz in (-1.30, 1.30):
                atoms.append((sx, sy, sz, -0.80 * COULOMB_K, 4.0 * 0.012, 1.70 ** 2))
    return atoms


def _eval_vf_fp64(
    x: "np.ndarray",
    y: "np.ndarray",
    z: "np.ndarray",
    eta: float = 0.24,
    barrier_ea: float = 0.80,
) -> Tuple["np.ndarray", "np.ndarray", "np.ndarray", "np.ndarray"]:
    import numpy as np

    v = -eta * ((z + 6.0) / 12.0)
    fx = np.zeros_like(x, dtype=np.float64)
    fy = np.zeros_like(y, dtype=np.float64)
    fz = np.full_like(z, eta / 12.0, dtype=np.float64)

    r_xy = np.sqrt(x * x + y * y + 1e-12)
    diff_r = r_xy - 2.10
    parg = -2.0 * diff_r * diff_r - 3.0 * z * z
    active = parg > -20.0
    exp_p = np.exp(np.maximum(parg, -20.0))
    v = v - barrier_ea * exp_p

    prad = np.where(active, -4.0 * barrier_ea * exp_p * (diff_r / r_xy), 0.0)
    fx = fx + prad * x
    fy = fy + prad * y
    fz = fz + np.where(active, -6.0 * barrier_ea * exp_p * z, 0.0)

    for ax, ay, az, qk, eps4, sig2 in _cluster_atoms():
        dx, dy, dz = x - ax, y - ay, z - az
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


def to_wsl_path(win_path: Path) -> str:
    resolved = win_path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    rest = resolved.as_posix().split(":", 1)[1].lstrip("/")
    return f"/mnt/{drive}/{rest}"


# --- Zero-Dependency Protobuf ONNX Opset-13 Encoder ---
def _encode_varint(val: int) -> bytes:
    if val < 0:
        val &= (1 << 64) - 1
    out = bytearray()
    while True:
        byte = val & 0x7F
        val >>= 7
        if val:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            break
    return bytes(out)


def _pb_varint(field_no: int, val: int) -> bytes:
    return _encode_varint((field_no << 3) | 0) + _encode_varint(val)


def _pb_bytes(field_no: int, data: bytes) -> bytes:
    return _encode_varint((field_no << 3) | 2) + _encode_varint(len(data)) + data


def _pb_str(field_no: int, text: str) -> bytes:
    return _pb_bytes(field_no, text.encode("utf-8"))


def _onnx_tensor(name: str, arr: "np.ndarray") -> bytes:
    import numpy as np

    f32 = np.ascontiguousarray(arr, dtype="<f4")
    parts = [ _pb_varint(1, int(d)) for d in f32.shape ]
    parts.append(_pb_varint(2, 1))  # TensorProto.FLOAT = 1
    parts.append(_pb_str(8, name))
    parts.append(_pb_bytes(9, f32.tobytes()))
    return b"".join(parts)


def _onnx_value_info(name: str, cols: int) -> bytes:
    dim0 = _pb_str(2, "batch")
    dim1 = _pb_varint(1, cols)
    shape = _pb_bytes(1, dim0) + _pb_bytes(1, dim1)
    ttype = _pb_varint(1, 1) + _pb_bytes(2, shape)  # elem_type = FLOAT (1)
    tp = _pb_bytes(1, ttype)
    return _pb_str(1, name) + _pb_bytes(2, tp)


def _onnx_node(op_type: str, inputs: List[str], outputs: List[str]) -> bytes:
    parts = [_pb_str(1, x) for x in inputs]
    parts.extend(_pb_str(2, y) for y in outputs)
    parts.append(_pb_str(4, op_type))
    return b"".join(parts)


def export_conservative_onnx_zero_dep(
    weights_biases: List[Tuple["np.ndarray", "np.ndarray"]],
    out_path: Path,
) -> Path:
    """Serialize conservative scalar potential MLP V_theta and exact backprop force F=-grad(V_theta) to ONNX opset-13."""
    import numpy as np

    if len(weights_biases) != 4:
        raise ValueError(f"Expected 4 linear layers, got {len(weights_biases)}")

    (w0, b0), (w1, b1), (w2, b2), (w3, b3) = weights_biases
    nodes: List[bytes] = []
    inits: List[bytes] = [
        _onnx_tensor("W0", w0),
        _onnx_tensor("b0", b0),
        _onnx_tensor("W1", w1),
        _onnx_tensor("b1", b1),
        _onnx_tensor("W2", w2),
        _onnx_tensor("b2", b2),
        _onnx_tensor("W3", w3),
        _onnx_tensor("b3", b3),
        _onnx_tensor("ONE", np.array([1.0], dtype=np.float32)),
        _onnx_tensor("neg_W3_T", (-w3).T.astype(np.float32)),
        _onnx_tensor("W2_T", w2.T.astype(np.float32)),
        _onnx_tensor("W1_T", w1.T.astype(np.float32)),
        _onnx_tensor("W0_T", w0.T.astype(np.float32)),
    ]

    # Forward potential V(xyz)
    nodes.append(_onnx_node("MatMul", ["xyz", "W0"], ["mm0"]))
    nodes.append(_onnx_node("Add", ["mm0", "b0"], ["z0"]))
    nodes.append(_onnx_node("Tanh", ["z0"], ["h0"]))

    nodes.append(_onnx_node("MatMul", ["h0", "W1"], ["mm1"]))
    nodes.append(_onnx_node("Add", ["mm1", "b1"], ["z1"]))
    nodes.append(_onnx_node("Tanh", ["z1"], ["h1"]))

    nodes.append(_onnx_node("MatMul", ["h1", "W2"], ["mm2"]))
    nodes.append(_onnx_node("Add", ["mm2", "b2"], ["z2"]))
    nodes.append(_onnx_node("Tanh", ["z2"], ["h2"]))

    nodes.append(_onnx_node("MatMul", ["h2", "W3"], ["mm3"]))
    nodes.append(_onnx_node("Add", ["mm3", "b3"], ["V"]))

    # Exact analytical gradient force F = -grad_xyz(V)
    nodes.append(_onnx_node("Mul", ["h2", "h2"], ["h2_sq"]))
    nodes.append(_onnx_node("Sub", ["ONE", "h2_sq"], ["dt2"]))
    nodes.append(_onnx_node("Mul", ["neg_W3_T", "dt2"], ["d2"]))

    nodes.append(_onnx_node("MatMul", ["d2", "W2_T"], ["g1"]))
    nodes.append(_onnx_node("Mul", ["h1", "h1"], ["h1_sq"]))
    nodes.append(_onnx_node("Sub", ["ONE", "h1_sq"], ["dt1"]))
    nodes.append(_onnx_node("Mul", ["g1", "dt1"], ["d1"]))

    nodes.append(_onnx_node("MatMul", ["d1", "W1_T"], ["g0"]))
    nodes.append(_onnx_node("Mul", ["h0", "h0"], ["h0_sq"]))
    nodes.append(_onnx_node("Sub", ["ONE", "h0_sq"], ["dt0"]))
    nodes.append(_onnx_node("Mul", ["g0", "dt0"], ["d0"]))

    nodes.append(_onnx_node("MatMul", ["d0", "W0_T"], ["F"]))

    graph_parts = [_pb_bytes(1, n) for n in nodes]
    graph_parts.append(_pb_str(2, "zkaedi_conservative_force_surrogate"))
    graph_parts.extend(_pb_bytes(5, t) for t in inits)
    graph_parts.append(_pb_bytes(11, _onnx_value_info("xyz", 3)))
    graph_parts.append(_pb_bytes(12, _onnx_value_info("V", 1)))
    graph_parts.append(_pb_bytes(12, _onnx_value_info("F", 3)))
    graph_bytes = b"".join(graph_parts)

    opset_bytes = _pb_varint(2, 13)
    model_bytes = (
        _pb_varint(1, 7)
        + _pb_str(2, "zkaedi-core-zero-dep-conservative")
        + _pb_bytes(7, graph_bytes)
        + _pb_bytes(8, opset_bytes)
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(model_bytes)
    return out_path


def _r2_score(y_true: "np.ndarray", y_pred: "np.ndarray") -> float:
    import numpy as np

    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true, axis=0, keepdims=True)) ** 2)) + 1e-15
    return 1.0 - (ss_res / ss_tot)


def _sample_clean_domain(n_samples: int, seed: int, min_atom_dist: float = 1.20) -> Tuple["np.ndarray", "np.ndarray", "np.ndarray"]:
    import numpy as np

    atoms = _cluster_atoms()
    atom_xyz = np.array([(a[0], a[1], a[2]) for a in atoms], dtype=np.float64)
    rng = np.random.default_rng(seed)

    xs: List[np.ndarray] = []
    ys: List[np.ndarray] = []
    zs: List[np.ndarray] = []
    collected = 0
    while collected < n_samples:
        batch = max(4096, (n_samples - collected) * 2)
        r = rng.uniform(1.4, 3.5, size=batch)
        theta = rng.uniform(0.0, 2.0 * math.pi, size=batch)
        bx = r * np.cos(theta)
        by = r * np.sin(theta)
        bz = rng.uniform(-4.5, 1.5, size=batch)
        pts = np.stack((bx, by, bz), axis=1)
        d2 = np.sum((pts[:, None, :] - atom_xyz[None, :, :]) ** 2, axis=2)
        keep = np.min(d2, axis=1) >= (min_atom_dist * min_atom_dist)
        xs.append(bx[keep])
        ys.append(by[keep])
        zs.append(bz[keep])
        collected += int(np.sum(keep))

    return (
        np.concatenate(xs)[:n_samples],
        np.concatenate(ys)[:n_samples],
        np.concatenate(zs)[:n_samples],
    )


def run_train_wsl() -> int:
    """Train surrogate MLP on RTX 5070 in WSL PyTorch and export zero-dep ONNX."""
    import numpy as np
    import torch
    import torch.nn as nn

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable in WSL")

    torch.manual_seed(42)
    device = torch.device("cuda:0")

    n_train = 65536
    n_val = 4096
    x_all, y_all, z_all = _sample_clean_domain(n_train + n_val, seed=101, min_atom_dist=1.20)
    v_all, fx_all, fy_all, fz_all = _eval_vf_fp64(x_all, y_all, z_all, eta=0.24, barrier_ea=0.80)

    X_all = np.stack((x_all, y_all, z_all), axis=1).astype(np.float32)
    Y_all = np.stack((v_all, fx_all, fy_all, fz_all), axis=1).astype(np.float32)

    X_tr, X_va = X_all[:n_train], X_all[n_train:]
    Y_tr, Y_va = Y_all[:n_train], Y_all[n_train:]

    v_tr_mean = float(Y_tr[:, 0].mean())
    v_tr_std = float(Y_tr[:, 0].std()) + 1e-6
    f_tr_std = Y_tr[:, 1:].std(axis=0) + 1e-6

    class ConservativePotentialMLP(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.net = nn.Sequential(
                nn.Linear(3, 128),
                nn.Tanh(),
                nn.Linear(128, 128),
                nn.Tanh(),
                nn.Linear(128, 128),
                nn.Tanh(),
                nn.Linear(128, 1),
            )

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.net(x / 5.0)

    model = ConservativePotentialMLP().to(device)
    x_tr_t = torch.tensor(X_tr, device=device)
    v_tr_t = torch.tensor(Y_tr[:, :1], device=device)
    f_tr_t = torch.tensor(Y_tr[:, 1:], device=device)
    f_std_t = torch.tensor(f_tr_std[None, :], device=device)

    opt = torch.optim.Adam(model.parameters(), lr=4e-3)
    epochs = 600
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    loss_fn = nn.MSELoss()

    batch_size = 8192
    t0 = time.perf_counter()
    for _ in range(epochs):
        perm = torch.randperm(n_train, device=device)
        for start in range(0, n_train, batch_size):
            idx = perm[start : start + batch_size]
            xb = x_tr_t[idx].detach().requires_grad_(True)
            opt.zero_grad()
            v_pred = model(xb) * v_tr_std + v_tr_mean
            grad_v = torch.autograd.grad(v_pred.sum(), xb, create_graph=True)[0]
            f_pred = -grad_v
            loss_v = loss_fn((v_pred - v_tr_t[idx]) / v_tr_std, torch.zeros_like(v_pred))
            loss_f = loss_fn((f_pred - f_tr_t[idx]) / f_std_t, torch.zeros_like(f_pred))
            loss = loss_v + 3.0 * loss_f
            loss.backward()
            opt.step()
        sched.step()
    torch.cuda.synchronize()
    train_s = max(time.perf_counter() - t0, 1e-6)

    x_va_t = torch.tensor(X_va, device=device, requires_grad=True)
    v_va_t = model(x_va_t) * v_tr_std + v_tr_mean
    f_va_t = -torch.autograd.grad(v_va_t.sum(), x_va_t, create_graph=False)[0]
    y_va_pred = np.concatenate(
        (v_va_t.detach().cpu().numpy(), f_va_t.detach().cpu().numpy()),
        axis=1,
    )

    # Fold /5.0 into first layer and (v_tr_std, v_tr_mean) into last layer so ONNX outputs physical V and F=-grad(V)
    linears = [m for m in model.net if isinstance(m, nn.Linear)]
    wb: List[Tuple[np.ndarray, np.ndarray]] = []
    for i, lin in enumerate(linears):
        w = lin.weight.detach().cpu().numpy().T.astype(np.float32)  # (in, out)
        b = lin.bias.detach().cpu().numpy().astype(np.float32)
        if i == 0:
            w = (w / 5.0).astype(np.float32)
        if i == len(linears) - 1:
            w = (w * float(v_tr_std)).astype(np.float32)
            b = (b * float(v_tr_std) + float(v_tr_mean)).astype(np.float32)
        wb.append((w, b))

    export_conservative_onnx_zero_dep(wb, ONNX_PATH)

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(
        VAL_NPZ_PATH,
        X_va=X_va,
        Y_exact=Y_va,
        Y_torch=y_va_pred.astype(np.float32),
        train_seconds=np.array([train_s], dtype=np.float64),
    )
    print(
        f"[TRAIN_WSL] conservative=True train={train_s:.2f}s | R2_V={_r2_score(Y_va[:, :1], y_va_pred[:, :1]):.5f} "
        f"| R2_F={_r2_score(Y_va[:, 1:], y_va_pred[:, 1:]):.5f} | ONNX={ONNX_PATH.stat().st_size}B"
    )
    return 0


def run_eval_dml() -> int:
    """Verify ONNX DirectML/CPU parity, throughput, Yoshida-4 rollout & attach XDNA 2 receipt."""
    import numpy as np
    import onnxruntime as ort

    if str(THIS_DIR) not in sys.path:
        sys.path.insert(0, str(THIS_DIR))
    from zkaedi_hamiltonian_ref import yoshida4_coefficients

    if not ONNX_PATH.exists() or not VAL_NPZ_PATH.exists():
        raise FileNotFoundError("Missing ONNX surrogate or validation reference; run --mode train-wsl first.")

    npz = np.load(VAL_NPZ_PATH)
    X_va = npz["X_va"].astype(np.float32)
    Y_exact = npz["Y_exact"].astype(np.float64)
    Y_torch = npz["Y_torch"].astype(np.float64)
    train_seconds = float(npz["train_seconds"][0])

    avail = ort.get_available_providers()
    sess_dml = ort.InferenceSession(str(ONNX_PATH), providers=["DmlExecutionProvider", "CPUExecutionProvider"])
    sess_cpu = ort.InferenceSession(str(ONNX_PATH), providers=["CPUExecutionProvider"])

    in_name = sess_dml.get_inputs()[0].name
    v_dml, f_dml = sess_dml.run(["V", "F"], {in_name: X_va})
    v_cpu, f_cpu = sess_cpu.run(["V", "F"], {in_name: X_va})
    out_dml = np.concatenate((v_dml, f_dml), axis=1).astype(np.float64)
    out_cpu = np.concatenate((v_cpu, f_cpu), axis=1).astype(np.float64)

    dml_vs_torch = float(np.linalg.norm(out_dml - Y_torch) / (np.linalg.norm(Y_torch) + 1e-15))
    cpu_vs_torch = float(np.linalg.norm(out_cpu - Y_torch) / (np.linalg.norm(Y_torch) + 1e-15))
    val_r2_v = _r2_score(Y_exact[:, :1], out_dml[:, :1])
    val_r2_f = _r2_score(Y_exact[:, 1:], out_dml[:, 1:])
    val_rel_frob_v = float(np.linalg.norm(out_dml[:, 0] - Y_exact[:, 0]) / (np.linalg.norm(Y_exact[:, 0]) + 1e-15))
    val_rel_frob_f = float(np.linalg.norm(out_dml[:, 1:] - Y_exact[:, 1:]) / (np.linalg.norm(Y_exact[:, 1:]) + 1e-15))

    # Central finite-difference check proving ONNX F == -grad(ONNX V)
    x_fd = X_va[:256]
    h_fd = np.float32(4e-3)
    fd_forces = np.zeros((256, 3), dtype=np.float64)
    for dim in range(3):
        xp = x_fd.copy()
        xm = x_fd.copy()
        xp[:, dim] += h_fd
        xm[:, dim] -= h_fd
        vp = sess_dml.run(["V"], {in_name: xp})[0][:, 0].astype(np.float64)
        vm = sess_dml.run(["V"], {in_name: xm})[0][:, 0].astype(np.float64)
        fd_forces[:, dim] = -(vp - vm) / (2.0 * float(h_fd))
    f_dml_256 = out_dml[:256, 1:]
    conservative_fd_grad_rel_err = float(
        np.linalg.norm(f_dml_256 - fd_forces) / (np.linalg.norm(fd_forces) + 1e-15)
    )

    # Bench 65,536 3D queries x 10 repeats
    bx, by, bz = _sample_clean_domain(65536, seed=77, min_atom_dist=1.20)
    X_bench = np.stack((bx, by, bz), axis=1).astype(np.float32)

    def _bench_session(sess: ort.InferenceSession) -> float:
        for _ in range(2):
            sess.run(["V", "F"], {in_name: X_bench})
        best_s = 1e9
        for _ in range(10):
            t0 = time.perf_counter()
            sess.run(["V", "F"], {in_name: X_bench})
            dt_s = max(time.perf_counter() - t0, 1e-9)
            if dt_s < best_s:
                best_s = dt_s
        return (len(X_bench) / best_s) / 1e6

    dml_mforces = _bench_session(sess_dml)
    cpu_mforces = _bench_session(sess_cpu)

    # 100-step Symplectic Yoshida-4 rollout on 256 protons: DirectML ONNX vs exact FP64
    rng = np.random.default_rng(42)
    r0 = rng.uniform(1.6, 3.2, size=256)
    th0 = rng.uniform(0.0, 2.0 * math.pi, size=256)
    px0 = rng.uniform(-0.15, 0.15, size=256)
    py0 = rng.uniform(-0.15, 0.15, size=256)
    pz0 = rng.uniform(3.0, 4.4, size=256)
    x0 = r0 * np.cos(th0)
    y0 = r0 * np.sin(th0)
    z0 = rng.uniform(-4.2, -2.8, size=256)

    c_coeffs, d_coeffs = yoshida4_coefficients()
    dt = 0.002
    roll_steps = 100

    # Exact rollout
    ex_x, ex_y, ex_z = x0.copy(), y0.copy(), z0.copy()
    ex_px, ex_py, ex_pz = px0.copy(), py0.copy(), pz0.copy()
    for _ in range(roll_steps):
        for c_i, d_i in zip(c_coeffs, d_coeffs):
            ex_x += c_i * ex_px * dt
            ex_y += c_i * ex_py * dt
            ex_z += c_i * ex_pz * dt
            if d_i != 0.0:
                _, fx, fy, fz = _eval_vf_fp64(ex_x, ex_y, ex_z, eta=0.24, barrier_ea=0.80)
                ex_px += d_i * fx * dt
                ex_py += d_i * fy * dt
                ex_pz += d_i * fz * dt

    # ONNX DirectML conservative rollout
    ml_x, ml_y, ml_z = x0.copy(), y0.copy(), z0.copy()
    ml_px, ml_py, ml_pz = px0.copy(), py0.copy(), pz0.copy()
    v0_init = sess_dml.run(["V"], {in_name: np.stack((ml_x, ml_y, ml_z), axis=1).astype(np.float32)})[0][:, 0].astype(np.float64)
    e0 = 0.5 * (ml_px * ml_px + ml_py * ml_py + ml_pz * ml_pz) + v0_init
    for _ in range(roll_steps):
        for c_i, d_i in zip(c_coeffs, d_coeffs):
            ml_x += c_i * ml_px * dt
            ml_y += c_i * ml_py * dt
            ml_z += c_i * ml_pz * dt
            if d_i != 0.0:
                f_onnx = sess_dml.run(["F"], {in_name: np.stack((ml_x, ml_y, ml_z), axis=1).astype(np.float32)})[0].astype(np.float64)
                ml_px += d_i * f_onnx[:, 0] * dt
                ml_py += d_i * f_onnx[:, 1] * dt
                ml_pz += d_i * f_onnx[:, 2] * dt
    vt_fin = sess_dml.run(["V"], {in_name: np.stack((ml_x, ml_y, ml_z), axis=1).astype(np.float32)})[0][:, 0].astype(np.float64)
    et = 0.5 * (ml_px * ml_px + ml_py * ml_py + ml_pz * ml_pz) + vt_fin

    pos_diff = np.sqrt((ml_x - ex_x) ** 2 + (ml_y - ex_y) ** 2 + (ml_z - ex_z) ** 2)
    pos_norm = np.sqrt(ex_x * ex_x + ex_y * ex_y + ex_z * ex_z)
    rollout_pos_rel_frob = float(np.linalg.norm(pos_diff) / (np.linalg.norm(pos_norm) + 1e-15))
    rollout_mean_rel_energy_drift = float(np.mean(np.abs(et - e0) / (np.abs(e0) + 1.0)))

    npu_path = REPORTS_DIR / "XDNA2_NPU_HARDWARE_RECEIPT.json"
    npu_rec = json.loads(npu_path.read_text(encoding="utf-8")) if npu_path.exists() else {}
    npu_vt = npu_rec.get("validate_tests", {})

    onnx_bytes = ONNX_PATH.stat().st_size
    onnx_sha = hashlib.sha256(ONNX_PATH.read_bytes()).hexdigest()

    ok = (
        val_r2_v > 0.99
        and val_r2_f > 0.985
        and dml_vs_torch < 1e-4
        and cpu_vs_torch < 1e-4
        and conservative_fd_grad_rel_err < 1e-3
        and rollout_pos_rel_frob < 0.05
        and rollout_mean_rel_energy_drift < 1e-4
    )

    receipt: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "conservative": True,
        "onnx_model": ONNX_PATH.relative_to(REPO_ROOT).as_posix(),
        "onnx_bytes": onnx_bytes,
        "onnx_sha256": onnx_sha,
        "available_ort_providers": avail,
        "onnx_active_provider": sess_dml.get_providers()[0],
        "xdna2_npu_hardware": {
            "status": npu_rec.get("status", "UNKNOWN"),
            "all_validate_passed": bool(npu_rec.get("all_validate_passed")),
            "gemm": npu_vt.get("gemm", {}).get("details", "N/A"),
            "latency": npu_vt.get("latency", {}).get("details", "N/A"),
        },
        "training": {
            "architecture": "Conservative Scalar V_theta: 3->128(Tanh)^3->1 + Analytical Backprop F=-grad(V_theta)",
            "train_samples": 65536,
            "val_samples": len(X_va),
            "train_seconds": train_seconds,
        },
        "accuracy": {
            "val_r2_v": val_r2_v,
            "val_r2_f": val_r2_f,
            "val_rel_frob_v": val_rel_frob_v,
            "val_rel_frob_f": val_rel_frob_f,
            "dml_vs_torch_rel_frob": dml_vs_torch,
            "cpu_vs_torch_rel_frob": cpu_vs_torch,
            "conservative_fd_grad_rel_err": conservative_fd_grad_rel_err,
        },
        "benchmark": {
            "batch_queries": len(X_bench),
            "dml_mforces_per_sec": dml_mforces,
            "cpu_mforces_per_sec": cpu_mforces,
        },
        "symplectic_rollout": {
            "particles": 256,
            "steps": roll_steps,
            "dt": dt,
            "rollout_pos_rel_frob": rollout_pos_rel_frob,
            "rollout_mean_rel_energy_drift": rollout_mean_rel_energy_drift,
        },
        "status": "PASS" if ok else "FAIL",
    }
    receipt["sha256"] = hashlib.sha256(json.dumps(receipt, sort_keys=True).encode("utf-8")).hexdigest()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_json = REPORTS_DIR / "NPU_SURROGATE_FORCE_RECEIPT.json"
    out_json.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(
        f"[EVAL_DML] R2_V={val_r2_v:.5f} R2_F={val_r2_f:.5f} "
        f"DML_MForces/s={dml_mforces:.2f} CPU_MForces/s={cpu_mforces:.2f} "
        f"RolloutRelFrob={rollout_pos_rel_frob:.3e} Status={receipt['status']}"
    )
    return 0 if receipt["status"] == "PASS" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Neural [Mo2Fe6S8C] Force-Field Surrogate")
    parser.add_argument("--mode", choices=["auto", "train-wsl", "eval-dml"], default="auto")
    args = parser.parse_args()

    if args.mode == "train-wsl":
        return run_train_wsl()
    if args.mode == "eval-dml":
        return run_eval_dml()

    wsl_script = to_wsl_path(Path(__file__).resolve())
    p1 = subprocess.run(
        wsl_python_bash_cmd(wsl_script, ["--mode", "train-wsl"]),
        cwd=str(REPO_ROOT),
    )
    if p1.returncode != 0:
        return p1.returncode
    p2 = subprocess.run([str(DML_PYTHON), str(Path(__file__).resolve()), "--mode", "eval-dml"], cwd=str(REPO_ROOT))
    return p2.returncode


if __name__ == "__main__":
    raise SystemExit(main())
