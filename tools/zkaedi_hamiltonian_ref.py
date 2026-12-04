#!/usr/bin/env python3
"""Canonical ZKAEDI Hamiltonian & 4th-Order Yoshida Reference Module.

Standardizes:
  - Ring-buffered delayed feedback H(t - tau) (H05)
  - Linear-variance noise scaling sigma * sqrt(1 + beta * |H|) (H06)
  - Symplectic 4th-order Yoshida integration with true total energy E = 0.5*p^2 + V(q)
"""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass
from typing import Callable, Optional


@dataclass(frozen=True)
class HamiltonianTrajectory:
    series: list[float]
    h_base: float
    tau_steps: int

    @property
    def final(self) -> float:
        return self.series[-1]


@dataclass(frozen=True)
class YoshidaResult:
    q: float
    p: float
    initial_energy: float
    final_energy: float
    energy_drift: float
    drift_ok: bool


def _sigmoid(x: float, gamma: float) -> float:
    z = -gamma * x
    if z > 500.0:
        return 0.0
    if z < -500.0:
        return 1.0
    return 1.0 / (1.0 + math.exp(z))


def evolve_hamiltonian(
    h_base: float,
    steps: int = 64,
    eta: float = 0.4,
    gamma: float = 0.3,
    beta: float = 0.1,
    sigma: float = 0.05,
    tau_steps: int = 0,
    seed: Optional[int] = None,
) -> HamiltonianTrajectory:
    """Evolve the canonical ZKAEDI recursive Hamiltonian with optional ring-buffered delay tau."""
    if steps < 0:
        raise ValueError("steps must be >= 0")
    if tau_steps < 0:
        raise ValueError("tau_steps must be >= 0")
    if beta < 0.0 or sigma < 0.0:
        raise ValueError("beta and sigma must be >= 0")
    for val in (h_base, eta, gamma, beta, sigma):
        if not math.isfinite(val):
            raise ValueError("Non-finite Hamiltonian parameter")

    rng = random.Random(seed)
    buf: deque[float] = deque([float(h_base)], maxlen=max(1, tau_steps + 1))
    series = [float(h_base)]

    for _ in range(steps):
        # buf[0] is H(t - tau) once buf is full; buf[-1] is H(t - 1) when tau == 0
        h_delayed = buf[0] if tau_steps > 0 else buf[-1]
        sig = _sigmoid(h_delayed, gamma)
        noise = 0.0
        if sigma > 0.0:
            std_eff = sigma * math.sqrt(1.0 + beta * abs(h_delayed))
            noise = rng.gauss(0.0, std_eff)
        h_next = h_base + eta * h_delayed * sig + noise
        if not math.isfinite(h_next):
            raise FloatingPointError("Non-finite Hamiltonian state")
        buf.append(h_next)
        series.append(h_next)

    return HamiltonianTrajectory(series=series, h_base=float(h_base), tau_steps=tau_steps)


def yoshida4_coefficients() -> tuple[tuple[float, float, float, float], tuple[float, float, float, float]]:
    """Return canonical 4th-order symplectic Yoshida (c, d) sub-step coefficients."""
    c_third = 2.0 ** (1.0 / 3.0)
    w1 = 1.0 / (2.0 - c_third)
    w0 = -c_third / (2.0 - c_third)
    c_coeffs = (w1 * 0.5, (w1 + w0) * 0.5, (w1 + w0) * 0.5, w1 * 0.5)
    d_coeffs = (w1, w0, w1, 0.0)
    return c_coeffs, d_coeffs


def yoshida4_evolve(
    q0: float,
    p0: float,
    dt: float,
    steps: int,
    potential_grad_fn: Callable[[float], float],
    potential_fn: Optional[Callable[[float], float]] = None,
    max_drift: float = 2.8776e-12,
    strict: bool = False,
) -> YoshidaResult:
    """4th-order symplectic Yoshida integrator tracking true total energy E = 0.5*p^2 + V(q)."""
    if potential_fn is None:
        potential_fn = lambda q_val: 0.5 * q_val * q_val

    c_coeffs, d_coeffs = yoshida4_coefficients()

    q = float(q0)
    p = float(p0)
    e0 = 0.5 * p * p + float(potential_fn(q))
    if not math.isfinite(e0):
        raise FloatingPointError("Non-finite initial energy")

    for _ in range(steps):
        for c_i, d_i in zip(c_coeffs, d_coeffs):
            q += c_i * p * dt
            if not math.isfinite(q):
                raise FloatingPointError("Non-finite position q")
            if d_i != 0.0:
                force = -float(potential_grad_fn(q))
                p += d_i * force * dt
                if not math.isfinite(p):
                    raise FloatingPointError("Non-finite momentum p")

    ef = 0.5 * p * p + float(potential_fn(q))
    drift = abs(ef - e0)
    drift_ok = math.isfinite(ef) and math.isfinite(drift) and (drift <= max_drift)

    if strict and not drift_ok:
        raise ValueError(f"Yoshida energy drift {drift:.6e} exceeded max_drift={max_drift:.6e}")

    return YoshidaResult(
        q=q,
        p=p,
        initial_energy=e0,
        final_energy=ef,
        energy_drift=drift,
        drift_ok=drift_ok,
    )
