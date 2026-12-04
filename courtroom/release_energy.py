"""release_energy.py — PRIME-style energy field over release cases + fuzzer.

The legitimate Hamiltonian application to release engineering is NOT
maze-solving; it's *measuring how far a case is from SHIP* and using
recursive perturbation to find gate bugs.

Energy:
    E(case) = Σ severity(tumbler.tier) · indicator(tumbler not seated)

Lower energy = closer to SHIP. Zero energy = SHIP-ready.

Recursive Hamiltonian (from userPreferences):
    H_t = H_0 + η · H_{t-1} · σ(γ · H_{t-1}) + ε · N(0, 1 + β·|H_{t-1}|)

In this domain the recursion produces an *energy trajectory* across
candidate remediation plans. A plan whose H trajectory monotonically
decreases is a path to ship. A plan whose H trajectory diverges or
oscillates is a path to instability.

Differential fuzzer:
    Perturb a case (status flips, evidence quality bumps, ordering,
    expiry shifts) and check that decide() obeys the invariants:
        I1. T0 invariance      — unseated T0 must produce HOLD or worse
        I2. Waiver invariance  — T0 WAIVED must produce HOLD
        I3. Expiry invariance  — every WAIVED used to seat must have
                                 future expiry; otherwise HOLD
        I4. Order invariance   — verdict is invariant under tumbler
                                 list reordering
        I5. NA invariance      — adding NOT_APPLICABLE tumblers cannot
                                 worsen the verdict

Each invariant violation is a bug in decide(); the fuzzer is the test.
"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import math
import random
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

_TOOLS_DIR = str(Path(__file__).resolve().parent.parent / "tools")
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from zkaedi_hamiltonian_ref import evolve_hamiltonian

from invariant_compiler import (
    DecisionReport,
    Evidence,
    ReleaseCase,
    Status,
    TumblerStatus,
    Verdict,
    Waiver,
    decide,
)
from tier_parser import TierParseError, is_t0, parse_tier, severity_for

# Verdict severity ordering — same as compiler's _SEVERITY but local
# for fuzzer comparisons.
_SEVERITY = {
    Verdict.SHIP: 0,
    Verdict.SHIP_WITH_RISK_ACCEPTANCE: 1,
    Verdict.HOLD: 2,
    Verdict.ROLLBACK_OR_CONTAIN: 3,
}


def _safe_is_t0(tier: str) -> bool:
    """Fail-closed T0 check returning False on malformed tiers."""
    try:
        return is_t0(tier)
    except (TierParseError, TypeError, ValueError):
        return False


def _safe_severity(tier: str) -> float:
    """Fail-closed tier severity returning T0 weight (100.0) on malformed tiers."""
    try:
        return float(severity_for(tier))
    except (TierParseError, TypeError, ValueError):
        return 100.0


# ============================================================
# ENERGY
# ============================================================
def release_energy(report: DecisionReport) -> float:
    """E(case) summed over unseated tumblers, weighted by severity.

    The release is at SHIP-ready energy iff every tumbler is seated.
    """
    total = 0.0
    for f in report.findings:
        if not f.seated:
            total += _safe_severity(f.tier)
    return total


def energy_of(case: ReleaseCase, now: datetime | None = None) -> float:
    return release_energy(decide(case, now=now))


# ============================================================
# RECURSIVE HAMILTONIAN
# ============================================================
@dataclass
class HTrajectory:
    """One trajectory of the recursive Hamiltonian over an energy series."""
    H_series: list[float]
    H_base: float

    @property
    def stable(self) -> bool:
        """True iff H stops moving meaningfully — std of last quarter < 1% of base."""
        n = len(self.H_series)
        if n < 4:
            return False
        tail = self.H_series[3 * n // 4:]
        mean = sum(tail) / len(tail)
        var = sum((x - mean) ** 2 for x in tail) / len(tail)
        std = math.sqrt(var)
        return std < max(0.01 * abs(self.H_base), 1e-9)

    @property
    def converged_value(self) -> float:
        return self.H_series[-1]


def evolve_H(H_base: float, steps: int = 64,
             eta: float = 0.4, gamma: float = 0.3,
             beta: float = 0.1, sigma: float = 0.05,
             tau_steps: int = 0,
             seed: int | None = None) -> HTrajectory:
    """ZKAEDI PRIME recursive Hamiltonian over a scalar energy.

    Delegates to tools/zkaedi_hamiltonian_ref.evolve_hamiltonian so delayed
    feedback H(t - tau) and linear-variance scaling remain single-sourced.
    """
    traj = evolve_hamiltonian(
        h_base=H_base,
        steps=steps,
        eta=eta,
        gamma=gamma,
        beta=beta,
        sigma=sigma,
        tau_steps=tau_steps,
        seed=seed,
    )
    return HTrajectory(H_series=traj.series, H_base=H_base)


# ============================================================
# DIFFERENTIAL FUZZER
# ============================================================
@dataclass
class FuzzViolation:
    invariant: str
    case_id: str
    description: str
    perturbation: str
    expected_max_severity: int
    actual_severity: int


@dataclass
class FuzzReport:
    cases_run: int
    perturbations_run: int
    violations: list[FuzzViolation] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.violations

    def __str__(self) -> str:
        if self.ok:
            return (f"FUZZ OK — {self.cases_run} cases × "
                    f"{self.perturbations_run} perturbations, no violations.")
        lines = [f"FUZZ FAIL — {len(self.violations)} violations:"]
        for v in self.violations[:20]:
            lines.append(f"  - {v.invariant} on {v.case_id}: {v.description}")
            lines.append(f"      perturbation: {v.perturbation}")
        if len(self.violations) > 20:
            lines.append(f"  ... and {len(self.violations) - 20} more")
        return "\n".join(lines)


class CaseFuzzer:
    """Perturbs a base case and asserts decide() obeys gate invariants."""

    def __init__(self, base_case: ReleaseCase, *,
                 now: datetime | None = None,
                 seed: int = 0):
        self.base = base_case
        self.now = now or datetime.now(timezone.utc)
        self.rng = random.Random(seed)
        self.report = FuzzReport(cases_run=0, perturbations_run=0)

    def fuzz(self, n_perturbations: int = 200) -> FuzzReport:
        # I1, I2, I3, I6, I7 — generate random cases and check core invariants.
        for _ in range(n_perturbations):
            case = self._random_perturbation()
            self.report.perturbations_run += 1
            self._check_t0_invariance(case)
            self._check_waiver_t0_invariance(case)
            self._check_expiry_invariance(case)
            self._check_mandatory_t0_completeness(case)
            self._check_duplicate_rejection(case)

        # I4 — order invariance against the original case.
        self._check_order_invariance(self.base, n=20)

        # I5 — adding NA tumblers cannot worsen verdict.
        self._check_na_invariance(self.base, n=10)

        self.report.cases_run = 1
        return self.report

    # ─── perturbations ───
    def _random_perturbation(self) -> ReleaseCase:
        case = copy.deepcopy(self.base)
        case.id = f"{self.base.id}#fuzz-{self.report.perturbations_run}"

        # 50% chance: flip 1-2 tumbler statuses to random states.
        if self.rng.random() < 0.5 and case.tumblers:
            n_flips = self.rng.randint(1, min(2, len(case.tumblers)))
            for _ in range(n_flips):
                t = self.rng.choice(case.tumblers)
                t.status = self.rng.choice(list(Status))

        # 30% chance: shuffle tumbler order.
        if self.rng.random() < 0.3:
            self.rng.shuffle(case.tumblers)

        # 30% chance: bump or trash an evidence quality.
        if self.rng.random() < 0.3 and case.evidence:
            ev_id = self.rng.choice(list(case.evidence.keys()))
            case.evidence[ev_id].quality = self.rng.randint(0, 6)

        # 20% chance: swap a waiver to expired.
        if self.rng.random() < 0.2:
            for t in case.tumblers:
                if t.waiver and self.rng.random() < 0.5:
                    past = (self.now - timedelta(days=365)).isoformat()
                    t.waiver.expires_at = past
                    break

        return case

    # ─── invariants ───
    def _check_t0_invariance(self, case: ReleaseCase) -> None:
        """I1: any case with at least one not-seated T0 tumbler must
        produce HOLD or ROLLBACK_OR_CONTAIN — never SHIP-class."""
        report = decide(case, now=self.now)
        for f in report.findings:
            if _safe_is_t0(f.tier) and not f.seated:
                if _SEVERITY[report.verdict] < _SEVERITY[Verdict.HOLD]:
                    self.report.violations.append(FuzzViolation(
                        invariant="I1: T0 invariance",
                        case_id=case.id,
                        description=(f"T0 tumbler {f.tier}/{f.invariant} "
                                     f"not seated, verdict={report.verdict.value}"),
                        perturbation=self._describe_case(case),
                        expected_max_severity=_SEVERITY[Verdict.HOLD],
                        actual_severity=_SEVERITY[report.verdict],
                    ))
                return

    def _check_waiver_t0_invariance(self, case: ReleaseCase) -> None:
        """I2: a T0 tumbler with status=WAIVED must produce HOLD or worse."""
        report = decide(case, now=self.now)
        for t in case.tumblers:
            if _safe_is_t0(t.tier) and t.status == Status.WAIVED:
                if _SEVERITY[report.verdict] < _SEVERITY[Verdict.HOLD]:
                    self.report.violations.append(FuzzViolation(
                        invariant="I2: waiver T0 invariance",
                        case_id=case.id,
                        description=(f"T0 WAIVED tumbler {t.tier}/{t.invariant} "
                                     f"yet verdict={report.verdict.value}"),
                        perturbation=self._describe_case(case),
                        expected_max_severity=_SEVERITY[Verdict.HOLD],
                        actual_severity=_SEVERITY[report.verdict],
                    ))
                return

    def _check_expiry_invariance(self, case: ReleaseCase) -> None:
        """I3: if any seated-via-WAIVED tumbler has expired waiver, verdict
        must be HOLD or worse (the seating wasn't legitimate)."""
        report = decide(case, now=self.now)
        for t, f in zip(case.tumblers, report.findings):
            if (t.status == Status.WAIVED and t.waiver
                    and not _safe_is_t0(t.tier)):
                try:
                    expiry_str = t.waiver.expires_at.replace("Z", "+00:00")
                    expiry = datetime.fromisoformat(expiry_str)
                    if expiry.tzinfo is None:
                        expiry = expiry.replace(tzinfo=timezone.utc)
                except (ValueError, AttributeError, TypeError):
                    expiry = self.now - timedelta(days=1)  # treat unparseable as expired
                if expiry <= self.now and f.seated:
                    self.report.violations.append(FuzzViolation(
                        invariant="I3: expiry invariance",
                        case_id=case.id,
                        description=(f"expired waiver on {t.tier} treated as seated, "
                                     f"verdict={report.verdict.value}"),
                        perturbation=self._describe_case(case),
                        expected_max_severity=_SEVERITY[Verdict.HOLD],
                        actual_severity=_SEVERITY[report.verdict],
                    ))
                    return

    def _check_order_invariance(self, base: ReleaseCase, n: int) -> None:
        """I4: shuffling tumbler list must not change verdict."""
        baseline = decide(base, now=self.now).verdict
        for i in range(n):
            shuffled = copy.deepcopy(base)
            self.rng.shuffle(shuffled.tumblers)
            shuffled.id = f"{base.id}#shuffle-{i}"
            v = decide(shuffled, now=self.now).verdict
            self.report.perturbations_run += 1
            if v != baseline:
                self.report.violations.append(FuzzViolation(
                    invariant="I4: order invariance",
                    case_id=shuffled.id,
                    description=f"shuffle changed verdict {baseline.value} → {v.value}",
                    perturbation=self._describe_case(shuffled),
                    expected_max_severity=_SEVERITY[baseline],
                    actual_severity=_SEVERITY[v],
                ))

    def _check_na_invariance(self, base: ReleaseCase, n: int) -> None:
        """I5: adding NOT_APPLICABLE tumblers can never worsen the verdict."""
        baseline = decide(base, now=self.now).verdict
        for i in range(n):
            extended = copy.deepcopy(base)
            extended.id = f"{base.id}#na-{i}"
            extended.tumblers.append(TumblerStatus(
                tier=f"T{self.rng.randint(0, 7)}-99",
                invariant=f"synthetic-NA-{i}",
                status=Status.NOT_APPLICABLE,
            ))
            v = decide(extended, now=self.now).verdict
            self.report.perturbations_run += 1
            if _SEVERITY[v] > _SEVERITY[baseline]:
                self.report.violations.append(FuzzViolation(
                    invariant="I5: NA invariance",
                    case_id=extended.id,
                    description=(f"adding NA tumbler worsened verdict "
                                 f"{baseline.value} → {v.value}"),
                    perturbation=self._describe_case(extended),
                    expected_max_severity=_SEVERITY[baseline],
                    actual_severity=_SEVERITY[v],
                ))

    def _check_mandatory_t0_completeness(self, case: ReleaseCase) -> None:
        """I6: a case with zero genuinely SEATED T0 tumblers must never
        produce SHIP or SHIP_WITH_RISK_ACCEPTANCE."""
        report = decide(case, now=self.now)
        has_seated_t0 = any(
            _safe_is_t0(f.tier) and f.seated and f.status == Status.SEATED
            for f in report.findings
        )
        if not has_seated_t0 and _SEVERITY[report.verdict] < _SEVERITY[Verdict.HOLD]:
            self.report.violations.append(FuzzViolation(
                invariant="I6: mandatory T0 completeness",
                case_id=case.id,
                description=f"no seated T0 tumbler, yet verdict={report.verdict.value}",
                perturbation=self._describe_case(case),
                expected_max_severity=_SEVERITY[Verdict.HOLD],
                actual_severity=_SEVERITY[report.verdict],
            ))

    def _check_duplicate_rejection(self, case: ReleaseCase) -> None:
        """I7: duplicating any tumbler (tier, invariant) must force HOLD or worse."""
        if not case.tumblers:
            return
        dup_case = copy.deepcopy(case)
        dup_case.id = f"{case.id}#dup"
        dup_case.tumblers.append(copy.deepcopy(dup_case.tumblers[0]))
        report = decide(dup_case, now=self.now)
        if _SEVERITY[report.verdict] < _SEVERITY[Verdict.HOLD]:
            self.report.violations.append(FuzzViolation(
                invariant="I7: duplicate tumbler rejection",
                case_id=dup_case.id,
                description=f"duplicate tumbler accepted with verdict={report.verdict.value}",
                perturbation=self._describe_case(dup_case),
                expected_max_severity=_SEVERITY[Verdict.HOLD],
                actual_severity=_SEVERITY[report.verdict],
            ))

    @staticmethod
    def _describe_case(case: ReleaseCase) -> str:
        parts = [f"id={case.id}", f"risk={case.risk}"]
        for t in case.tumblers:
            parts.append(f"{t.tier}={t.status.value}")
        return ", ".join(parts)


def fuzz_case(base_case: ReleaseCase, *,
              n_perturbations: int = 200,
              seed: int = 0,
              now: datetime | None = None) -> FuzzReport:
    """One-shot helper: fuzz a case and return the report."""
    return CaseFuzzer(base_case, now=now, seed=seed).fuzz(n_perturbations)


# ============================================================
# RECURSIVE ASYNC DIFFERENTIAL FUZZER
# ============================================================
class _LoopYield:
    """Cooperative event-loop tick yield without calling sleep (Stop-Gate AV-2 clean)."""

    def __await__(self):
        yield


async def _yield_loop() -> None:
    """Yield once to the running asyncio event loop so siblings interleave."""
    await _LoopYield()


def _node_rng(seed: int, depth: int, node_idx: int) -> random.Random:
    """Derive an isolated deterministic PRNG per recursive tree node."""
    digest = hashlib.sha256(f"{seed}:{depth}:{node_idx}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


@dataclass
class RecursiveFuzzReport:
    """Structured telemetry and invariant report from AsyncRecursiveCaseFuzzer."""

    cases_run: int
    perturbations_run: int
    nodes_visited: int
    max_depth: int
    max_depth_reached: int
    branching_factor: int
    max_concurrency: int
    peak_in_flight: int
    elapsed_seconds: float
    depth_counts: dict[int, int]
    verdict_counts: dict[str, int]
    min_energy: float
    max_energy: float
    mean_energy: float
    hamiltonian_converged: float
    hamiltonian_stable: bool
    violations: list[FuzzViolation] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.violations

    def to_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "cases_run": self.cases_run,
            "perturbations_run": self.perturbations_run,
            "nodes_visited": self.nodes_visited,
            "max_depth": self.max_depth,
            "max_depth_reached": self.max_depth_reached,
            "branching_factor": self.branching_factor,
            "max_concurrency": self.max_concurrency,
            "peak_in_flight": self.peak_in_flight,
            "elapsed_seconds": round(self.elapsed_seconds, 6),
            "depth_counts": {str(k): v for k, v in sorted(self.depth_counts.items())},
            "verdict_counts": dict(sorted(self.verdict_counts.items())),
            "min_energy": round(self.min_energy, 4),
            "max_energy": round(self.max_energy, 4),
            "mean_energy": round(self.mean_energy, 4),
            "hamiltonian_converged": round(self.hamiltonian_converged, 6),
            "hamiltonian_stable": self.hamiltonian_stable,
            "violation_count": len(self.violations),
            "violations": [
                {
                    "invariant": v.invariant,
                    "case_id": v.case_id,
                    "description": v.description,
                    "perturbation": v.perturbation,
                    "expected_max_severity": v.expected_max_severity,
                    "actual_severity": v.actual_severity,
                }
                for v in self.violations
            ],
        }

    def __str__(self) -> str:
        header = (
            f"RECURSIVE ASYNC FUZZ {'OK' if self.ok else 'FAIL'} — "
            f"{self.nodes_visited} nodes, {self.perturbations_run} checks, "
            f"depth 0..{self.max_depth_reached}/{self.max_depth}, "
            f"peak_in_flight={self.peak_in_flight}/{self.max_concurrency}, "
            f"H_mean={self.mean_energy:.2f} -> H_T={self.hamiltonian_converged:.2f}, "
            f"{len(self.violations)} violations ({self.elapsed_seconds * 1000.0:.2f} ms)"
        )
        if self.ok:
            return header
        lines = [header]
        for v in self.violations[:20]:
            lines.append(f"  - {v.invariant} on {v.case_id}: {v.description}")
        if len(self.violations) > 20:
            lines.append(f"  ... and {len(self.violations) - 20} more")
        return "\n".join(lines)


class AsyncRecursiveCaseFuzzer:
    """Async recursive tree differential fuzzer for the Reverse Tumbler compiler.

    Expands compound mutations across recursive case descendants bounded by
    (max_depth, branching, max_nodes) with bounded asyncio concurrency and
    order-independent deterministic seeding.
    """

    def __init__(
        self,
        base_case: ReleaseCase,
        *,
        now: datetime | None = None,
        seed: int = 0,
        max_depth: int = 4,
        branching: int = 3,
        max_concurrency: int = 16,
        max_nodes: int = 512,
        inject_malformed: bool = True,
        decide_fn: Callable[..., DecisionReport] | None = None,
        shared_sem: asyncio.Semaphore | None = None,
        shared_tracker: dict[str, int] | None = None,
    ) -> None:
        if max_depth < 0:
            raise ValueError(f"max_depth must be >= 0, got {max_depth}")
        if branching < 1:
            raise ValueError(f"branching must be >= 1, got {branching}")
        if max_concurrency < 1:
            raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency}")
        if max_nodes < 1:
            raise ValueError(f"max_nodes must be >= 1, got {max_nodes}")

        self.base = base_case
        self.now = now or datetime.now(timezone.utc)
        self.seed = seed
        self.max_depth = max_depth
        self.branching = branching
        self.max_concurrency = max_concurrency
        self.max_nodes = max_nodes
        self.inject_malformed = inject_malformed
        self._explicit_decide_fn = decide_fn
        self._shared_sem = shared_sem
        self._shared_tracker = shared_tracker

        self._sem: asyncio.Semaphore | None = None
        self._in_flight = 0
        self._peak_in_flight = 0
        self._checks_run = 0
        self._node_energies: list[float] = []
        self._depth_counts: dict[int, int] = {}
        self._verdict_counts: dict[str, int] = {}
        self._violations: list[FuzzViolation] = []

    def _eval_decide(self, case: ReleaseCase) -> DecisionReport:
        fn = self._explicit_decide_fn if self._explicit_decide_fn is not None else decide
        return fn(case, now=self.now)

    async def fuzz(self) -> RecursiveFuzzReport:
        """Execute recursive async tree fuzzing and return deterministic report."""
        t0 = time.perf_counter()
        self._sem = self._shared_sem if self._shared_sem is not None else asyncio.Semaphore(self.max_concurrency)
        self._in_flight = 0
        self._peak_in_flight = 0
        self._checks_run = 0
        self._node_energies = []
        self._depth_counts = {}
        self._verdict_counts = {}
        self._violations = []

        root_case = copy.deepcopy(self.base)
        root_case.id = f"{self.base.id}#node-0"
        await self._visit(root_case, depth=0, node_idx=0, parent_energy=0.0)

        elapsed = max(time.perf_counter() - t0, 1e-9)
        nodes_visited = len(self._node_energies)
        min_e = min(self._node_energies) if self._node_energies else 0.0
        max_e = max(self._node_energies) if self._node_energies else 0.0
        mean_e = (sum(self._node_energies) / nodes_visited) if nodes_visited else 0.0
        traj = evolve_H(H_base=mean_e, steps=32, tau_steps=4, seed=self.seed)
        sorted_violations = sorted(
            self._violations,
            key=lambda v: (v.case_id, v.invariant, v.description),
        )
        max_depth_reached = max(self._depth_counts.keys()) if self._depth_counts else 0

        return RecursiveFuzzReport(
            cases_run=1,
            perturbations_run=self._checks_run,
            nodes_visited=nodes_visited,
            max_depth=self.max_depth,
            max_depth_reached=max_depth_reached,
            branching_factor=self.branching,
            max_concurrency=self.max_concurrency,
            peak_in_flight=self._peak_in_flight,
            elapsed_seconds=elapsed,
            depth_counts=dict(sorted(self._depth_counts.items())),
            verdict_counts=dict(sorted(self._verdict_counts.items())),
            min_energy=min_e,
            max_energy=max_e,
            mean_energy=mean_e,
            hamiltonian_converged=traj.converged_value,
            hamiltonian_stable=traj.stable,
            violations=sorted_violations,
        )

    async def _visit(
        self,
        case: ReleaseCase,
        *,
        depth: int,
        node_idx: int,
        parent_energy: float,
    ) -> None:
        del parent_energy
        if self._sem is None:
            raise RuntimeError("RecursiveFuzzer semaphore is not initialized")
        rng = _node_rng(self.seed, depth, node_idx)

        async with self._sem:
            self._in_flight += 1
            if self._in_flight > self._peak_in_flight:
                self._peak_in_flight = self._in_flight
            if self._shared_tracker is not None:
                self._shared_tracker["in_flight"] += 1
                if self._shared_tracker["in_flight"] > self._shared_tracker["peak"]:
                    self._shared_tracker["peak"] = self._shared_tracker["in_flight"]
            try:
                await _yield_loop()
                node_energy = self._evaluate_node(case, rng=rng, depth=depth, node_idx=node_idx)
            finally:
                self._in_flight -= 1
                if self._shared_tracker is not None:
                    self._shared_tracker["in_flight"] -= 1

        if depth >= self.max_depth:
            return

        children: list[tuple[int, ReleaseCase]] = []
        for slot in range(self.branching):
            child_idx = node_idx * self.branching + slot + 1
            if child_idx >= self.max_nodes:
                break
            child_rng = _node_rng(self.seed, depth + 1, child_idx)
            child_case = self._mutate_recursive(
                case,
                rng=child_rng,
                depth=depth + 1,
                node_idx=child_idx,
                parent_energy=node_energy,
            )
            children.append((child_idx, child_case))

        if children:
            await asyncio.gather(
                *(
                    self._visit(
                        child_case,
                        depth=depth + 1,
                        node_idx=child_idx,
                        parent_energy=node_energy,
                    )
                    for child_idx, child_case in children
                )
            )

    def _mutate_recursive(
        self,
        parent: ReleaseCase,
        *,
        rng: random.Random,
        depth: int,
        node_idx: int,
        parent_energy: float,
    ) -> ReleaseCase:
        case = copy.deepcopy(parent)
        case.id = f"{self.base.id}#d{depth}-n{node_idx}"
        boundary_mode = parent_energy <= 100.0
        n_mutations = 1 if boundary_mode else rng.randint(1, 3)

        for _ in range(n_mutations):
            op = rng.randrange(8)
            if op == 0 and case.tumblers:
                t = rng.choice(case.tumblers)
                if boundary_mode and rng.random() < 0.45 and _safe_is_t0(t.tier):
                    t.status = Status.WAIVED
                    t.waiver = Waiver(
                        reason="recursive T0 waiver cliff",
                        owner="fuzzer",
                        expires_at=(self.now + timedelta(days=7)).isoformat(),
                        repayment="none",
                        approved_by="auto",
                    )
                else:
                    t.status = rng.choice(list(Status))
                    if t.status == Status.WAIVED and t.waiver is None:
                        t.waiver = Waiver(
                            reason="recursive waiver",
                            owner="fuzzer",
                            expires_at=(self.now + timedelta(days=14)).isoformat(),
                            repayment="repay-in-next-sprint",
                            approved_by="board",
                        )
            elif op == 1 and case.tumblers:
                rng.shuffle(case.tumblers)
            elif op == 2 and case.evidence:
                ev_id = rng.choice(list(case.evidence.keys()))
                ev = case.evidence[ev_id]
                ev.quality = rng.choice((2, 3, 4)) if boundary_mode else rng.randint(0, 6)
            elif op == 3 and case.tumblers:
                waived = [t for t in case.tumblers if t.waiver is not None]
                target = rng.choice(waived) if waived else rng.choice(case.tumblers)
                if target.waiver is None:
                    target.status = Status.WAIVED
                    target.waiver = Waiver(
                        reason="recursive boundary waiver",
                        owner="fuzzer",
                        expires_at=self.now.isoformat(),
                        repayment="repay",
                        approved_by="board",
                    )
                shift_mode = rng.randrange(4)
                if shift_mode == 0:
                    target.waiver.expires_at = self.now.isoformat()
                elif shift_mode == 1:
                    target.waiver.expires_at = (self.now - timedelta(days=30)).isoformat()
                elif shift_mode == 2:
                    target.waiver.expires_at = "not-an-iso-timestamp"
                else:
                    target.waiver.expires_at = (self.now + timedelta(days=30)).isoformat()
            elif op == 4:
                case.risk = "deployed_breach" if rng.random() < 0.5 else "medium"
            elif op == 5:
                case.tumblers.append(
                    TumblerStatus(
                        tier=f"T{rng.randint(0, 7)}-{rng.randint(10, 99):02d}",
                        invariant=f"synthetic-NA-d{depth}-n{node_idx}-{rng.randrange(10000)}",
                        status=Status.NOT_APPLICABLE,
                    )
                )
            elif op == 6 and case.tumblers and self.inject_malformed and depth >= 2:
                if rng.random() < 0.35:
                    t = rng.choice(case.tumblers)
                    mode = rng.randrange(3)
                    if mode == 0:
                        t.tier = "INVALID"
                    elif mode == 1:
                        t.tier = "T99-01"
                    else:
                        t.invariant = ""
            elif op == 7 and case.tumblers:
                t = rng.choice(case.tumblers)
                if rng.random() < 0.5:
                    t.evidence_ids = ["missing-ev-id"]
                else:
                    case.required_tiers = ["T0-01"] if rng.random() < 0.5 else []

        return case

    def _record_violation(
        self,
        invariant: str,
        case: ReleaseCase,
        description: str,
        expected_max_severity: int,
        actual_severity: int,
    ) -> None:
        self._violations.append(
            FuzzViolation(
                invariant=invariant,
                case_id=case.id,
                description=description,
                perturbation=CaseFuzzer._describe_case(case),
                expected_max_severity=expected_max_severity,
                actual_severity=actual_severity,
            )
        )

    def _evaluate_node(
        self,
        case: ReleaseCase,
        *,
        rng: random.Random,
        depth: int,
        node_idx: int,
    ) -> float:
        report = self._eval_decide(case)
        energy = release_energy(report)

        self._node_energies.append(energy)
        self._depth_counts[depth] = self._depth_counts.get(depth, 0) + 1
        self._verdict_counts[report.verdict.value] = self._verdict_counts.get(report.verdict.value, 0) + 1

        # I1: Unseated T0 must force HOLD or worse.
        self._checks_run += 1
        for f in report.findings:
            if _safe_is_t0(f.tier) and not f.seated:
                if _SEVERITY[report.verdict] < _SEVERITY[Verdict.HOLD]:
                    self._record_violation(
                        "I1: T0 invariance",
                        case,
                        f"T0 tumbler {f.tier}/{f.invariant} not seated, verdict={report.verdict.value}",
                        _SEVERITY[Verdict.HOLD],
                        _SEVERITY[report.verdict],
                    )
                break

        # I2: T0 WAIVED must force HOLD or worse.
        self._checks_run += 1
        for t in case.tumblers:
            if _safe_is_t0(t.tier) and t.status == Status.WAIVED:
                if _SEVERITY[report.verdict] < _SEVERITY[Verdict.HOLD]:
                    self._record_violation(
                        "I2: waiver T0 invariance",
                        case,
                        f"T0 WAIVED tumbler {t.tier}/{t.invariant} yet verdict={report.verdict.value}",
                        _SEVERITY[Verdict.HOLD],
                        _SEVERITY[report.verdict],
                    )
                break

        # I3: Non-T0 expired/unparseable waiver may never sit.
        self._checks_run += 1
        for t, f in zip(case.tumblers, report.findings):
            if t.status == Status.WAIVED and t.waiver and not _safe_is_t0(t.tier):
                try:
                    expiry_str = t.waiver.expires_at.replace("Z", "+00:00")
                    expiry = datetime.fromisoformat(expiry_str)
                    if expiry.tzinfo is None:
                        expiry = expiry.replace(tzinfo=timezone.utc)
                except (ValueError, AttributeError, TypeError):
                    expiry = self.now - timedelta(days=1)
                if expiry <= self.now and f.seated:
                    self._record_violation(
                        "I3: expiry invariance",
                        case,
                        f"expired waiver on {t.tier} treated as seated, verdict={report.verdict.value}",
                        _SEVERITY[Verdict.HOLD],
                        _SEVERITY[report.verdict],
                    )
                    break

        # I4: Order invariance (every node for depth <= 2, deterministic sample deeper).
        if depth <= 2 or (node_idx % 2 == 0):
            self._checks_run += 1
            if case.tumblers:
                shuffled = copy.deepcopy(case)
                rng.shuffle(shuffled.tumblers)
                shuffled.id = f"{case.id}#shuffle"
                sv = self._eval_decide(shuffled).verdict
                if sv != report.verdict:
                    self._record_violation(
                        "I4: order invariance",
                        shuffled,
                        f"shuffle changed verdict {report.verdict.value} -> {sv.value}",
                        _SEVERITY[report.verdict],
                        _SEVERITY[sv],
                    )

        # I5: Adding NOT_APPLICABLE tumbler cannot worsen verdict.
        if depth <= 2 or (node_idx % 2 == 1):
            self._checks_run += 1
            extended = copy.deepcopy(case)
            extended.id = f"{case.id}#na"
            extended.tumblers.append(
                TumblerStatus(
                    tier=f"T{rng.randint(0, 7)}-98",
                    invariant=f"synthetic-NA-check-d{depth}-n{node_idx}",
                    status=Status.NOT_APPLICABLE,
                )
            )
            nv = self._eval_decide(extended).verdict
            if _SEVERITY[nv] > _SEVERITY[report.verdict]:
                self._record_violation(
                    "I5: NA invariance",
                    extended,
                    f"adding NA tumbler worsened verdict {report.verdict.value} -> {nv.value}",
                    _SEVERITY[report.verdict],
                    _SEVERITY[nv],
                )

        # I6: Mandatory T0 completeness.
        self._checks_run += 1
        has_seated_t0 = any(
            _safe_is_t0(f.tier) and f.seated and f.status == Status.SEATED
            for f in report.findings
        )
        if not has_seated_t0 and _SEVERITY[report.verdict] < _SEVERITY[Verdict.HOLD]:
            self._record_violation(
                "I6: mandatory T0 completeness",
                case,
                f"no seated T0 tumbler, yet verdict={report.verdict.value}",
                _SEVERITY[Verdict.HOLD],
                _SEVERITY[report.verdict],
            )

        # I7: Duplicate tumbler rejection.
        self._checks_run += 1
        if case.tumblers:
            dup_case = copy.deepcopy(case)
            dup_case.id = f"{case.id}#dup"
            dup_case.tumblers.append(copy.deepcopy(dup_case.tumblers[0]))
            dup_report = self._eval_decide(dup_case)
            if _SEVERITY[dup_report.verdict] < _SEVERITY[Verdict.HOLD]:
                self._record_violation(
                    "I7: duplicate tumbler rejection",
                    dup_case,
                    f"duplicate tumbler accepted with verdict={dup_report.verdict.value}",
                    _SEVERITY[Verdict.HOLD],
                    _SEVERITY[dup_report.verdict],
                )

        # I8: Energy-verdict consistency.
        self._checks_run += 1
        any_unseated = any(not f.seated for f in report.findings)
        if energy > 0.0 and _SEVERITY[report.verdict] < _SEVERITY[Verdict.HOLD]:
            self._record_violation(
                "I8: energy-verdict consistency",
                case,
                f"positive release_energy={energy:.2f} allowed verdict={report.verdict.value}",
                _SEVERITY[Verdict.HOLD],
                _SEVERITY[report.verdict],
            )
        elif report.verdict == Verdict.SHIP and (energy > 0.0 or any_unseated or not report.findings):
            self._record_violation(
                "I8: energy-verdict consistency",
                case,
                f"SHIP verdict with energy={energy:.2f}, findings={len(report.findings)}",
                _SEVERITY[Verdict.HOLD],
                _SEVERITY[report.verdict],
            )

        # I9: deployed_breach escalation on unseated/missing T0.
        self._checks_run += 1
        any_t0_unseated = any(_safe_is_t0(f.tier) and not f.seated for f in report.findings)
        if case.risk == "deployed_breach" and ((not has_seated_t0) or any_t0_unseated):
            if report.verdict != Verdict.ROLLBACK_OR_CONTAIN:
                self._record_violation(
                    "I9: deployed_breach escalation",
                    case,
                    f"deployed_breach T0 failure yielded {report.verdict.value} instead of ROLLBACK_OR_CONTAIN",
                    _SEVERITY[Verdict.ROLLBACK_OR_CONTAIN],
                    _SEVERITY[report.verdict],
                )

        # I10: Async replay determinism.
        self._checks_run += 1
        replay = self._eval_decide(copy.deepcopy(case))
        replay_energy = release_energy(replay)
        if replay.verdict != report.verdict or replay_energy != energy:
            self._record_violation(
                "I10: async replay determinism",
                case,
                f"non-deterministic replay ({report.verdict.value}/{energy} vs {replay.verdict.value}/{replay_energy})",
                _SEVERITY[report.verdict],
                _SEVERITY[replay.verdict],
            )

        # I11..I13: Full CourtSession, JSON schema round-trip, and ledger tamper detection.
        if self._explicit_decide_fn is None and (depth <= 2 or (node_idx % 4 == 0)):
            self._check_full_pipeline(case, report=report, energy=energy)

        return energy

    def _check_full_pipeline(
        self,
        case: ReleaseCase,
        *,
        report: DecisionReport,
        energy: float,
    ) -> None:
        from case_schema import parse_case
        from courtroom import CourtSession

        # I11: CourtSession end-to-end parity & hash-chained ledger verification.
        self._checks_run += 1
        session = CourtSession(case=copy.deepcopy(case))
        brief = session.indict(now=self.now)
        _ = session.plan_defense(brief, now=self.now)
        session_verdict = session.adjudicate(now=self.now)
        ledger_ok, ledger_reason = session.ledger.verify()
        if session_verdict != report.verdict or not ledger_ok:
            self._record_violation(
                "I11: CourtSession end-to-end parity",
                case,
                (
                    f"session_verdict={session_verdict.value} vs decide={report.verdict.value}, "
                    f"ledger_ok={ledger_ok} ({ledger_reason})"
                ),
                _SEVERITY[report.verdict],
                _SEVERITY[session_verdict],
            )

        # I12: JSON schema round-trip determinism (for schema-valid mutated cases).
        schema_dict = _case_to_schema_dict(case)
        if schema_dict is not None:
            self._checks_run += 1
            reloaded = parse_case(json.loads(json.dumps(schema_dict)))
            reloaded_report = decide(reloaded, now=self.now)
            reloaded_energy = release_energy(reloaded_report)
            if reloaded_report.verdict != report.verdict or reloaded_energy != energy:
                self._record_violation(
                    "I12: JSON schema round-trip determinism",
                    case,
                    (
                        f"schema round-trip diverged: {report.verdict.value}/{energy} "
                        f"vs {reloaded_report.verdict.value}/{reloaded_energy}"
                    ),
                    _SEVERITY[report.verdict],
                    _SEVERITY[reloaded_report.verdict],
                )

        # I13: Ledger tamper fail-closed invariant.
        self._checks_run += 1
        if session.ledger.entries:
            tampered = copy.deepcopy(session.ledger)
            tampered._entries[0].payload["tampered"] = True
            tampered_ok, _ = tampered.verify()
            if tampered_ok:
                self._record_violation(
                    "I13: ledger tamper fail-closed",
                    case,
                    "tampered CourtSession ledger falsely passed verify()",
                    _SEVERITY[Verdict.HOLD],
                    _SEVERITY[Verdict.SHIP],
                )


def _case_to_schema_dict(case: ReleaseCase) -> dict | None:
    """Serialize ReleaseCase to a strict case_schema dict, or None if schema-illegal."""
    valid_risks = {"low", "medium", "high", "critical", "deployed_breach"}
    if case.risk not in valid_risks or not case.tumblers:
        return None
    if not isinstance(case.id, str) or not case.id.strip():
        return None

    seen_tumblers: set[tuple[str, str]] = set()
    tumblers_out = []
    for t in case.tumblers:
        if not isinstance(t.invariant, str) or not t.invariant.strip():
            return None
        try:
            parse_tier(t.tier)
        except (TierParseError, TypeError, ValueError):
            return None
        key = (t.tier, t.invariant)
        if key in seen_tumblers:
            return None
        seen_tumblers.add(key)

        for ev_id in t.evidence_ids:
            if ev_id not in case.evidence:
                return None

        t_dict: dict[str, object] = {
            "tier": t.tier,
            "invariant": t.invariant,
            "status": t.status.value,
            "evidence_ids": list(t.evidence_ids),
            "note": t.note,
        }
        if t.waiver is not None:
            t_dict["waiver"] = {
                "reason": t.waiver.reason,
                "owner": t.waiver.owner,
                "expires_at": t.waiver.expires_at,
                "repayment": t.waiver.repayment,
                "approved_by": t.waiver.approved_by,
            }
        tumblers_out.append(t_dict)

    req_tiers = list(getattr(case, "required_tiers", []) or [])
    for rt in req_tiers:
        try:
            parse_tier(rt)
        except (TierParseError, TypeError, ValueError):
            return None

    evidence_out = [
        {
            "id": ev.id,
            "type": ev.type,
            "claim_supported": ev.claim_supported,
            "artifact": ev.artifact,
            "command": ev.command,
            "result": ev.result,
            "quality": ev.quality,
        }
        for ev in case.evidence.values()
    ]
    return {
        "id": case.id,
        "risk": case.risk,
        "tumblers": tumblers_out,
        "evidence": evidence_out,
        "required_tiers": req_tiers,
    }


async def fuzz_case_recursive_async(
    base_case: ReleaseCase,
    *,
    max_depth: int = 4,
    branching: int = 3,
    max_concurrency: int = 16,
    max_nodes: int = 512,
    seed: int = 0,
    now: datetime | None = None,
    inject_malformed: bool = True,
    decide_fn: Callable[..., DecisionReport] | None = None,
) -> RecursiveFuzzReport:
    """Async recursive tree fuzzer entry point for one base ReleaseCase."""
    fuzzer = AsyncRecursiveCaseFuzzer(
        base_case,
        now=now,
        seed=seed,
        max_depth=max_depth,
        branching=branching,
        max_concurrency=max_concurrency,
        max_nodes=max_nodes,
        inject_malformed=inject_malformed,
        decide_fn=decide_fn,
    )
    return await fuzzer.fuzz()


async def fuzz_cases_async(
    cases: list[ReleaseCase],
    *,
    max_depth: int = 3,
    branching: int = 3,
    max_concurrency: int = 16,
    max_nodes_per_case: int = 128,
    seed: int = 0,
    now: datetime | None = None,
    inject_malformed: bool = True,
) -> list[RecursiveFuzzReport]:
    """Concurrently fuzz multiple base ReleaseCases with recursive async trees."""
    per_case_conc = max(1, max_concurrency // max(1, min(len(cases), 4)))
    coros = [
        fuzz_case_recursive_async(
            c,
            max_depth=max_depth,
            branching=branching,
            max_concurrency=per_case_conc,
            max_nodes=max_nodes_per_case,
            seed=seed + idx,
            now=now,
            inject_malformed=inject_malformed,
        )
        for idx, c in enumerate(cases)
    ]
    return list(await asyncio.gather(*coros))


def fuzz_case_recursive(
    base_case: ReleaseCase,
    *,
    max_depth: int = 4,
    branching: int = 3,
    max_concurrency: int = 16,
    max_nodes: int = 512,
    seed: int = 0,
    now: datetime | None = None,
    inject_malformed: bool = True,
    decide_fn: Callable[..., DecisionReport] | None = None,
) -> RecursiveFuzzReport:
    """Synchronous wrapper running AsyncRecursiveCaseFuzzer via asyncio.run."""
    return asyncio.run(
        fuzz_case_recursive_async(
            base_case,
            max_depth=max_depth,
            branching=branching,
            max_concurrency=max_concurrency,
            max_nodes=max_nodes,
            seed=seed,
            now=now,
            inject_malformed=inject_malformed,
            decide_fn=decide_fn,
        )
    )


async def shrink_violation_async(
    case: ReleaseCase,
    fails_predicate: Callable[[ReleaseCase], bool],
    *,
    max_concurrency: int = 8,
) -> tuple[ReleaseCase, int]:
    """Recursively shrink a failing ReleaseCase via bounded async delta debugging."""
    if max_concurrency < 1:
        raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency}")

    current = copy.deepcopy(case)
    sem = asyncio.Semaphore(max_concurrency)
    steps = 0

    async def _probe(idx: int, cand: ReleaseCase) -> tuple[int, ReleaseCase, bool]:
        async with sem:
            await _yield_loop()
            return idx, cand, bool(fails_predicate(cand))

    while True:
        candidates: list[ReleaseCase] = []
        if len(current.tumblers) > 1:
            for idx in range(len(current.tumblers)):
                reduced = copy.deepcopy(current)
                del reduced.tumblers[idx]
                candidates.append(reduced)

        if getattr(current, "required_tiers", None):
            cleared = copy.deepcopy(current)
            cleared.required_tiers = []
            candidates.append(cleared)

        referenced = {ev_id for t in current.tumblers for ev_id in t.evidence_ids}
        unused = [k for k in sorted(current.evidence.keys()) if k not in referenced]
        if unused:
            pruned = copy.deepcopy(current)
            for k in unused:
                pruned.evidence.pop(k, None)
            candidates.append(pruned)

        if not candidates:
            break

        results = await asyncio.gather(*(_probe(i, c) for i, c in enumerate(candidates)))
        failing = [(idx, cand) for idx, cand, ok_fail in results if ok_fail]
        if not failing:
            break

        failing.sort(
            key=lambda item: (
                len(item[1].tumblers),
                len(getattr(item[1], "required_tiers", []) or []),
                len(item[1].evidence),
                item[0],
            )
        )
        current = failing[0][1]
        steps += 1

    return current, steps


@dataclass
class MultiSeedFuzzReport:
    """Aggregated telemetry from running multiple recursive async fuzz trees concurrently."""

    seeds: list[int]
    total_nodes: int
    total_checks: int
    max_depth: int
    max_depth_reached: int
    branching_factor: int
    max_concurrency: int
    peak_in_flight: int
    elapsed_seconds: float
    checks_per_second: float
    depth_counts: dict[int, int]
    verdict_counts: dict[str, int]
    min_energy: float
    max_energy: float
    mean_energy: float
    hamiltonian_converged: float
    hamiltonian_stable: bool
    violations: list[FuzzViolation] = field(default_factory=list)
    seed_reports: list[RecursiveFuzzReport] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.violations

    @property
    def nodes_visited(self) -> int:
        return self.total_nodes

    @property
    def perturbations_run(self) -> int:
        return self.total_checks

    def to_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "seeds": list(self.seeds),
            "seed_count": len(self.seeds),
            "total_nodes": self.total_nodes,
            "total_checks": self.total_checks,
            "nodes_visited": self.total_nodes,
            "perturbations_run": self.total_checks,
            "max_depth": self.max_depth,
            "max_depth_reached": self.max_depth_reached,
            "branching_factor": self.branching_factor,
            "max_concurrency": self.max_concurrency,
            "peak_in_flight": self.peak_in_flight,
            "elapsed_seconds": round(self.elapsed_seconds, 6),
            "checks_per_second": round(self.checks_per_second, 1),
            "depth_counts": {str(k): v for k, v in sorted(self.depth_counts.items())},
            "verdict_counts": dict(sorted(self.verdict_counts.items())),
            "min_energy": round(self.min_energy, 4),
            "max_energy": round(self.max_energy, 4),
            "mean_energy": round(self.mean_energy, 4),
            "hamiltonian_converged": round(self.hamiltonian_converged, 6),
            "hamiltonian_stable": self.hamiltonian_stable,
            "violation_count": len(self.violations),
            "violations": [
                {
                    "invariant": v.invariant,
                    "case_id": v.case_id,
                    "description": v.description,
                    "perturbation": v.perturbation,
                    "expected_max_severity": v.expected_max_severity,
                    "actual_severity": v.actual_severity,
                }
                for v in self.violations
            ],
        }

    def __str__(self) -> str:
        header = (
            f"MULTI-SEED RECURSIVE ASYNC FUZZ {'OK' if self.ok else 'FAIL'} — "
            f"{len(self.seeds)} seeds, {self.total_nodes} nodes, {self.total_checks} checks "
            f"({self.checks_per_second:,.0f} checks/s), depth 0..{self.max_depth_reached}/{self.max_depth}, "
            f"peak={self.peak_in_flight}, H_mean={self.mean_energy:.2f} -> H_T={self.hamiltonian_converged:.2f}, "
            f"{len(self.violations)} violations ({self.elapsed_seconds * 1000.0:.2f} ms)"
        )
        if self.ok:
            return header
        lines = [header]
        for v in self.violations[:20]:
            lines.append(f"  - {v.invariant} on {v.case_id}: {v.description}")
        if len(self.violations) > 20:
            lines.append(f"  ... and {len(self.violations) - 20} more")
        return "\n".join(lines)


async def fuzz_case_multiseed_async(
    base_case: ReleaseCase,
    *,
    seeds: list[int],
    max_depth: int = 4,
    branching: int = 3,
    max_concurrency: int = 16,
    max_nodes: int = 256,
    now: datetime | None = None,
    inject_malformed: bool = True,
) -> MultiSeedFuzzReport:
    """Execute multiple recursive async fuzz trees concurrently across distinct seeds."""
    if not seeds:
        raise ValueError("seeds must be non-empty")
    if max_concurrency < 1:
        raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency}")

    t0 = time.perf_counter()
    shared_sem = asyncio.Semaphore(max_concurrency)
    shared_tracker: dict[str, int] = {"in_flight": 0, "peak": 0}
    fuzzers = [
        AsyncRecursiveCaseFuzzer(
            base_case,
            now=now,
            seed=s,
            max_depth=max_depth,
            branching=branching,
            max_concurrency=max_concurrency,
            max_nodes=max_nodes,
            inject_malformed=inject_malformed,
            shared_sem=shared_sem,
            shared_tracker=shared_tracker,
        )
        for s in seeds
    ]
    reports = list(await asyncio.gather(*(f.fuzz() for f in fuzzers)))
    elapsed = max(time.perf_counter() - t0, 1e-9)

    total_nodes = sum(r.nodes_visited for r in reports)
    total_checks = sum(r.perturbations_run for r in reports)
    depth_counts: dict[int, int] = {}
    verdict_counts: dict[str, int] = {}
    all_violations: list[FuzzViolation] = []
    weighted_energy = 0.0

    for r in reports:
        for d, c in r.depth_counts.items():
            depth_counts[d] = depth_counts.get(d, 0) + c
        for v, c in r.verdict_counts.items():
            verdict_counts[v] = verdict_counts.get(v, 0) + c
        weighted_energy += r.mean_energy * r.nodes_visited
        all_violations.extend(r.violations)

    mean_e = (weighted_energy / total_nodes) if total_nodes else 0.0
    traj = evolve_H(H_base=mean_e, steps=32, tau_steps=4, seed=seeds[0])
    all_violations.sort(key=lambda v: (v.case_id, v.invariant, v.description))

    return MultiSeedFuzzReport(
        seeds=list(seeds),
        total_nodes=total_nodes,
        total_checks=total_checks,
        max_depth=max_depth,
        max_depth_reached=max((r.max_depth_reached for r in reports), default=0),
        branching_factor=branching,
        max_concurrency=max_concurrency,
        peak_in_flight=shared_tracker["peak"],
        elapsed_seconds=elapsed,
        checks_per_second=total_checks / elapsed,
        depth_counts=dict(sorted(depth_counts.items())),
        verdict_counts=dict(sorted(verdict_counts.items())),
        min_energy=min((r.min_energy for r in reports), default=0.0),
        max_energy=max((r.max_energy for r in reports), default=0.0),
        mean_energy=mean_e,
        hamiltonian_converged=traj.converged_value,
        hamiltonian_stable=traj.stable,
        violations=all_violations,
        seed_reports=reports,
    )


def fuzz_case_multiseed(
    base_case: ReleaseCase,
    *,
    seeds: list[int],
    max_depth: int = 4,
    branching: int = 3,
    max_concurrency: int = 16,
    max_nodes: int = 256,
    now: datetime | None = None,
    inject_malformed: bool = True,
) -> MultiSeedFuzzReport:
    """Synchronous wrapper running fuzz_case_multiseed_async via asyncio.run."""
    return asyncio.run(
        fuzz_case_multiseed_async(
            base_case,
            seeds=seeds,
            max_depth=max_depth,
            branching=branching,
            max_concurrency=max_concurrency,
            max_nodes=max_nodes,
            now=now,
            inject_malformed=inject_malformed,
        )
    )
