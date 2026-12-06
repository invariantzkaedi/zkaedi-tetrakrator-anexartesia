"""APODEIXIS OMEGA (v12.0.0) — Hardened Core Contracts (Stdlib Only).

Integrates and extends the APODEIXIS starter contracts cleanly into a separate v12 namespace:
  - SPHRAGIS XIII: `verify_gate_contract` with exact preregistered `GATES_V12` & strict booleans
  - AKRIBEIA XII:  `grade_numeric_strict` with typed schema, finite checks, duplicate key rejection
                   + `KERNEL_TOLERANCES_V12` frozen per-kernel tolerances
  - ORTHOTES XII:  `adjudicate_claims` quorum/dissent/binding policy
  - ATHANASIA XII: `freeze_dependencies` content-addressed dependency hashing
  - METRON XII:    `selective_metrics` + `selective_metrics_full` (answer risk, refusal acc, prefix & full AURC)
  - MNEMOSYNE XII: `authenticated_cache_key` 6-axis dependency-bound context key
  - AUTONOMIA XII: `differential_check` Python x C99 x WASM32 cross-engine agreement + ref check
  - HOLOMERIA XII: `verify_bundle_inventory` + `audit_zip_pre_extraction` (root-only metadata exclusion,
                   NFC Unicode/case collisions, Windows reserved names, symlinks, zip bombs)
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from json import dumps, loads
from math import isclose, isfinite, sqrt
from pathlib import Path, PurePosixPath
from re import fullmatch
import stat
from typing import Any, Dict, List, Optional, Tuple
import unicodedata
import zipfile

VERSION = "12.0.0"
MAX_JSON = 65_536
MAX_VECTOR = 4096
MAX_FILE = 16 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024
MAX_FILES = 4096
MAX_TRIALS = 1_000_000
MAX_ZIP_BOMB_RATIO = 50.0

# v11 gate set preserved solely for starter regression compatibility
GATES = frozenset({
    "G01_ATHANASIA_XI_7_PREDECESSORS",
    "G02_AUTONOMIA_XI_53_KERNELS",
    "G03_NEMESIS_XI_13_FALSIFICATION",
    "G04_DETERMINISTIC_ROUTES_L1_L4",
    "G05_PROSPECTIVE_ORTHOTES_SEMANTIC",
    "G06_METRON_XI_PAIRED_5_BASELINES",
    "G07_MNEMOSYNE_AND_CHRONOS_DAG",
    "G08_APORIA_NEMESIS_ADVERSARIAL",
    "G09_HOLOMERIA_1000_FULL_RECEIPTS",
    "G10_HOSTED_CI_4_OS_CLEANROOM_BUNDLE",
    "G11_SPHRAGIS_XII_VERIFIER",
    "G12_WEBCRYPTO_OBSERVATORY_AND_BUNDLE",
})

# Preregistered v12.0.0 APODEIXIS OMEGA release gates (exact identity enforced by SPHRAGIS XIII)
GATES_V12 = frozenset({
    "G01_SPHRAGIS_XIII_GATE_CONTRACT",
    "G02_AKRIBEIA_XII_TYPED_NUMERIC_20K",
    "G03_ORTHOTES_XII_MULTI_ORACLE_1000",
    "G04_ATHANASIA_XII_TRANSITIVE_FREEZE",
    "G05_METRON_XII_SELECTIVE_METRICS",
    "G06_MNEMOSYNE_XII_AUTH_MEMORY",
    "G07_AUTONOMIA_XII_100K_DIFF_TRIPLE",
    "G08_NEMESIS_XII_1M_FALSIFICATION",
    "G09_BOSS_BATTLES_XII_12_OF_12",
    "G10_KAIROS_ANAGNORISIS_GPU_QUAL",
    "G11_ANEXARTESIA_MARTYRIA_8JOB_CI",
    "G12_HOLOMERIA_WEBCRYPTO_BUNDLE",
})

ROOT_METADATA = frozenset({"BUNDLE_SHA256SUMS", "BUNDLE_SHA256SUMS.sig"})
ENGINES = frozenset({"python", "c99", "wasm32"})

_WINDOWS_RESERVED = frozenset({
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
})

# Per-kernel frozen v12 tolerances (rel_tol, abs_tol) preregistered before execution
KERNEL_TOLERANCES_V12: Dict[str, Tuple[float, float]] = {
    "complex_add_sub_mul_div": (1e-9, 1e-12),
    "complex_trig_transcendental": (1e-8, 1e-11),
    "fft8_spectral": (1e-8, 1e-10),
    "lu_solve_2x2": (1e-8, 1e-11),
    "eigen_sym_2x2": (1e-8, 1e-10),
    "dual_autodiff": (1e-9, 1e-12),
    "simpson_quadrature": (1e-7, 1e-9),
    "rk4_ode": (1e-7, 1e-9),
    "yoshida4_hamiltonian": (1e-7, 1e-9),
    "quantum_bell_unitarity": (1e-9, 1e-12),
    "mandelbrot_escape": (1e-9, 1e-12),
    "csr_matvec_sparse": (1e-9, 1e-12),
    "quad_opt_gradient": (1e-6, 1e-8),
    "default": (1e-9, 1e-12),
}


@dataclass(frozen=True)
class Verdict:
    accepted: bool
    reason: str


@dataclass(frozen=True)
class Review:
    reviewer: str
    claim: str
    answer_digest: str
    rubric_digest: str
    decision: str
    evidence_digest: str


@dataclass(frozen=True)
class Metrics:
    coverage: float
    selective_risk: Optional[float]
    answerable_coverage: Optional[float]
    refusal_accuracy: Optional[float]


@dataclass(frozen=True)
class SelectiveReportV12:
    total: int
    accepted: int
    accepted_correct: int
    accepted_incorrect: int
    abstained: int
    answerable_total: int
    answerable_accepted: int
    unanswerable_total: int
    unanswerable_refused: int
    coverage: float
    selective_accuracy: Optional[float]
    selective_risk: Optional[float]
    selective_accuracy_wilson_95ci: Optional[Tuple[float, float]]
    answerable_coverage: Optional[float]
    refusal_accuracy: Optional[float]
    accepted_prefix_aurc: Optional[float]
    full_coverage_aurc: Optional[float]


@dataclass(frozen=True)
class Trial:
    answerable: bool
    accepted: bool
    correct: Optional[bool]  # answer correctness only; never refusal correctness


def digest_ok(value: object) -> bool:
    """Check canonical lowercase SHA-256 hex digest."""
    return isinstance(value, str) and fullmatch(r"[0-9a-f]{64}", value) is not None


def canonical_digest(value: object) -> str:
    """Hash canonical deterministic JSON (allow_nan=False, sorted keys)."""
    raw = dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return sha256(raw).hexdigest()


def wilson_ci_95(k: int, n: int) -> Tuple[float, float]:
    """Wilson score 95% binomial confidence interval."""
    if n <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    z2 = z * z
    phat = float(k) / float(n)
    denom = 1.0 + z2 / float(n)
    center = (phat + z2 / (2.0 * float(n))) / denom
    radius = (z / denom) * sqrt((phat * (1.0 - phat) / float(n)) + (z2 / (4.0 * float(n) * float(n))))
    return (max(0.0, center - radius), min(1.0, center + radius))


def verify_gate_contract(
    reported: Mapping[str, Any],
    recomputed: Mapping[str, bool],
    expected: frozenset[str] = GATES,
) -> Verdict:
    """SPHRAGIS XIII: enforce exact gate set identity, strict True booleans, and independent predicates."""
    if not expected or set(reported) != expected or set(recomputed) != expected:
        return Verdict(False, "GATE_SET_MISMATCH")
    for name in sorted(expected):
        record = reported[name]
        if not isinstance(record, dict) or record.get("passed") is not True:
            return Verdict(False, "REPORTED_GATE_FAILED")
        if recomputed[name] is not True:
            return Verdict(False, "RECOMPUTED_GATE_FAILED")
    return Verdict(True, "ALL_GATES_MATCH")


def unique_object(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    """JSON object hook rejecting duplicate object keys."""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def finite_number(value: object) -> bool:
    """Validate actual JSON numeric value (bool and string excluded)."""
    try:
        return type(value) in (int, float) and isfinite(value)  # type: ignore[arg-type]
    except (OverflowError, TypeError):
        return False


def grade_numeric_strict(
    expected: Sequence[float],
    raw: str,
    *,
    rel_tol: float = 1e-9,
    abs_tol: float = 1e-12,
) -> Verdict:
    """AKRIBEIA XII: strict typed JSON envelope grading (`{"status":"ok","values":[...]}`)."""
    try:
        if not isinstance(raw, str) or len(raw) > MAX_JSON or not 0 < len(expected) <= MAX_VECTOR:
            return Verdict(False, "INPUT_BUDGET")
        obj = loads(raw, object_pairs_hook=unique_object)
        if not isinstance(obj, dict) or set(obj) != {"status", "values"} or obj["status"] != "ok":
            return Verdict(False, "SCHEMA")
        got = obj["values"]
        if not isinstance(got, list) or len(got) != len(expected):
            return Verdict(False, "SHAPE")
        if not all(finite_number(v) for v in [*got, *expected, rel_tol, abs_tol]) or not 0 <= rel_tol < 1 or abs_tol < 0:
            return Verdict(False, "NONFINITE_OR_TOLERANCE")
        ok = all(isclose(a, b, rel_tol=rel_tol, abs_tol=abs_tol) for a, b in zip(got, expected))
        return Verdict(ok, "MATCH" if ok else "NUMERIC_MISMATCH")
    except (ValueError, TypeError, OverflowError, RecursionError):
        return Verdict(False, "INVALID_INPUT")


def adjudicate_claims(
    claims: frozenset[str],
    reviews: Sequence[Review],
    trusted_reviewers: frozenset[str],
    answer_digest: str,
    rubric_digest: str,
) -> Verdict:
    """ORTHOTES XII: require >= 2 distinct pre-authenticated reviewers per claim; any dissent rejects."""
    if not claims or len(trusted_reviewers) < 2 or not digest_ok(answer_digest) or not digest_ok(rubric_digest):
        return Verdict(False, "INVALID_POLICY")
    seen: Dict[str, set[str]] = {claim: set() for claim in claims}
    for r in reviews:
        if r.claim not in seen or r.reviewer not in trusted_reviewers or r.reviewer in seen[r.claim]:
            return Verdict(False, "UNKNOWN_OR_DUPLICATE_REVIEW")
        if r.answer_digest != answer_digest or r.rubric_digest != rubric_digest or not digest_ok(r.evidence_digest):
            return Verdict(False, "UNBOUND_EVIDENCE")
        if r.decision != "SUPPORTED":
            return Verdict(False, "DISSENT_OR_UNKNOWN")
        seen[r.claim].add(r.reviewer)
    ok = all(len(reviewers) >= 2 for reviewers in seen.values())
    return Verdict(ok, "QUORUM" if ok else "MISSING_QUORUM")


def safe_relative(path: str) -> bool:
    """HOLOMERIA XII conservative relative path check (rejects drive, traversal, trailing dot/space, Windows reserved names)."""
    if not path or not isinstance(path, str):
        return False
    p = PurePosixPath(path)
    if p.is_absolute() or any(c in path for c in ("\\", ":", "\x00")):
        return False
    for part in path.split("/"):
        if part in ("", ".", "..") or part.endswith((" ", ".")):
            return False
        stem = part.split(".")[0].upper()
        if stem in _WINDOWS_RESERVED:
            return False
    return True


def _norm_key_collision(path: str) -> str:
    return unicodedata.normalize("NFC", path).casefold()


def freeze_dependencies(root: Path, paths: Sequence[str]) -> Dict[str, str]:
    """ATHANASIA XII: hash explicitly supplied dependency closure on isolated tree."""
    root = root.resolve(strict=True)
    if not 0 < len(paths) <= MAX_FILES or len({_norm_key_collision(p) for p in paths}) != len(paths):
        raise ValueError("empty, oversized or duplicate closure")
    manifest: Dict[str, str] = {}
    total = 0
    for name in sorted(paths):
        if not safe_relative(name):
            raise ValueError("unsafe path")
        p = root / name
        if any(x.is_symlink() for x in [p, *p.parents] if x != root and root in x.parents) or not p.is_file():
            raise ValueError("invalid dependency")
        with p.open("rb") as stream:
            data = stream.read(MAX_FILE + 1)
        total += len(data)
        if len(data) > MAX_FILE or total > MAX_TOTAL:
            raise ValueError("byte budget exceeded")
        manifest[name] = sha256(data).hexdigest()
    return manifest


def selective_metrics(trials: Sequence[Trial]) -> Metrics:
    """METRON XII: separate answer risk from refusal accuracy; undefined denominators return None."""
    if not 0 < len(trials) <= MAX_TRIALS:
        raise ValueError("trial budget")
    accepted = errors = answerable = answered_valid = unanswerable = refused = 0
    for t in trials:
        if type(t.answerable) is not bool or type(t.accepted) is not bool or (
            type(t.correct) is not bool if t.accepted else t.correct is not None
        ):
            raise ValueError("invalid trial labels")
        if t.accepted and not t.answerable and t.correct:
            raise ValueError("unanswerable trial cannot have a correct accepted answer")
        accepted += t.accepted
        errors += t.accepted and not t.correct
        answerable += t.answerable
        answered_valid += t.answerable and t.accepted
        unanswerable += not t.answerable
        refused += not t.answerable and not t.accepted
    return Metrics(
        accepted / len(trials),
        errors / accepted if accepted else None,
        answered_valid / answerable if answerable else None,
        refused / unanswerable if unanswerable else None,
    )


def _compute_prefix_aurc_with_ties(
    items: Sequence[Tuple[bool, float]],
) -> Optional[float]:
    """Compute AURC over a list of (correct, confidence) pairs, averaging confidence ties fairly."""
    if not items:
        return None
    # Group by descending confidence so equal-confidence tie blocks share expected error rate
    by_conf: Dict[float, List[bool]] = {}
    for corr, conf in items:
        by_conf.setdefault(float(conf), []).append(bool(corr))
    ordered_confs = sorted(by_conf.keys(), reverse=True)

    risks: List[float] = []
    cum_err = 0.0
    pos = 0
    for c in ordered_confs:
        group = by_conf[c]
        k = len(group)
        group_errs = sum(1 for x in group if not x)
        avg_step_err = float(group_errs) / float(k)
        for _ in range(k):
            pos += 1
            cum_err += avg_step_err
            risks.append(cum_err / float(pos))
    return round(sum(risks) / float(len(risks)), 6)


def selective_metrics_full(
    trials: Sequence[Trial],
    *,
    confidences: Optional[Sequence[float]] = None,
    counterfactual_correct: Optional[Sequence[Optional[bool]]] = None,
) -> SelectiveReportV12:
    """METRON XII extended report separating accepted-prefix AURC, full-coverage AURC, and refusal accuracy."""
    base = selective_metrics(trials)
    n = len(trials)
    confs = [1.0 if confidences is None else float(confidences[i]) for i in range(n)]
    acc_pairs = [(bool(t.correct), confs[i]) for i, t in enumerate(trials) if t.accepted]
    acc = len(acc_pairs)
    acc_ok = sum(1 for t in trials if t.accepted and t.correct)
    acc_err = acc - acc_ok
    ans_tot = sum(1 for t in trials if t.answerable)
    ans_acc = sum(1 for t in trials if t.answerable and t.accepted)
    una_tot = sum(1 for t in trials if not t.answerable)
    una_ref = sum(1 for t in trials if not t.answerable and not t.accepted)

    sel_acc = (float(acc_ok) / float(acc)) if acc > 0 else None
    ci = wilson_ci_95(acc_ok, acc) if acc > 0 else None
    prefix_aurc = _compute_prefix_aurc_with_ties(acc_pairs)

    full_aurc: Optional[float] = None
    if counterfactual_correct is not None and len(counterfactual_correct) == n:
        if all(type(c) is bool for c in counterfactual_correct):
            full_pairs = [(bool(counterfactual_correct[i]), confs[i]) for i in range(n)]
            full_aurc = _compute_prefix_aurc_with_ties(full_pairs)

    return SelectiveReportV12(
        total=n,
        accepted=acc,
        accepted_correct=acc_ok,
        accepted_incorrect=acc_err,
        abstained=n - acc,
        answerable_total=ans_tot,
        answerable_accepted=ans_acc,
        unanswerable_total=una_tot,
        unanswerable_refused=una_ref,
        coverage=round(base.coverage, 4),
        selective_accuracy=round(sel_acc, 4) if sel_acc is not None else None,
        selective_risk=round(base.selective_risk, 4) if base.selective_risk is not None else None,
        selective_accuracy_wilson_95ci=(round(ci[0], 4), round(ci[1], 4)) if ci is not None else None,
        answerable_coverage=round(base.answerable_coverage, 4) if base.answerable_coverage is not None else None,
        refusal_accuracy=round(base.refusal_accuracy, 4) if base.refusal_accuracy is not None else None,
        accepted_prefix_aurc=prefix_aurc,
        full_coverage_aurc=full_aurc,
    )


def authenticated_cache_key(question: str, context: Mapping[str, str]) -> str:
    """MNEMOSYNE XII: bind cache key to all 6 required dependency digests."""
    required = {"engine", "model", "corpus", "policy", "schema", "oracle"}
    if set(context) != required or not all(digest_ok(x) for x in context.values()) or not question or len(question) > MAX_JSON:
        raise ValueError("invalid cache context")
    return canonical_digest({"domain": "APODEIXIS_CACHE_V1", "question": question, "context": dict(context)})


def differential_check(
    reference: Sequence[float],
    outputs: Mapping[str, Sequence[float]],
    *,
    rel_tol: float = 1e-9,
    abs_tol: float = 1e-12,
) -> Verdict:
    """AUTONOMIA XII: compare Python x C99 x WASM32 against an independent mathematical oracle."""
    if set(outputs) != ENGINES or not 0 < len(reference) <= MAX_VECTOR:
        return Verdict(False, "ENGINE_SET_OR_BUDGET")
    try:
        for name in sorted(ENGINES):
            values = outputs[name]
            if len(values) != len(reference) or not all(finite_number(v) for v in [*reference, *values]):
                return Verdict(False, "INVALID_VECTOR")
            if not all(isclose(a, b, rel_tol=rel_tol, abs_tol=abs_tol) for a, b in zip(reference, values)):
                return Verdict(False, "ENGINE_MISMATCH")
    except (TypeError, ValueError, OverflowError):
        return Verdict(False, "INVALID_OUTPUT")
    return Verdict(True, "PARITY")


def verify_bundle_inventory(paths: Sequence[str], manifest: Mapping[str, str]) -> Verdict:
    """HOLOMERIA XII: validate exact archive inventory with root-only metadata exclusion & NFC/case safety."""
    all_paths = [*paths, *manifest]
    if not all(safe_relative(p) for p in all_paths) or not all(digest_ok(d) for d in manifest.values()):
        return Verdict(False, "INVALID_PATH_OR_DIGEST")
    if len({_norm_key_collision(p) for p in paths}) != len(paths) or len({_norm_key_collision(m) for m in manifest}) != len(manifest):
        return Verdict(False, "DUPLICATE_PATH")
    if ROOT_METADATA & set(manifest) or not ROOT_METADATA <= set(paths):
        return Verdict(False, "METADATA_MISMATCH")
    # Reject any non-root file sharing the metadata basenames at nested depth
    for p in paths:
        base = p.rsplit("/", 1)[-1]
        if base in ROOT_METADATA and p not in ROOT_METADATA:
            return Verdict(False, "NESTED_METADATA_FORBIDDEN")
    ok = set(paths) - ROOT_METADATA == set(manifest)
    return Verdict(ok, "INVENTORY_MATCH" if ok else "INVENTORY_MISMATCH")


def audit_zip_pre_extraction(
    zip_path: Path,
    manifest: Mapping[str, str],
    *,
    max_total_bytes: int = MAX_TOTAL,
) -> Verdict:
    """HOLOMERIA XII: inspect ZIP central directory BEFORE extracting a single byte to disk."""
    zp = Path(zip_path)
    if not zp.is_file():
        return Verdict(False, "MISSING_ZIP")
    names: List[str] = []
    total_uncomp = 0
    total_comp = 0
    with zipfile.ZipFile(zp, "r") as zf:
        for zi in zf.infolist():
            if zi.is_dir():
                return Verdict(False, "DIRECTORY_ENTRY_FORBIDDEN")
            mode = (zi.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                return Verdict(False, "SYMLINK_IN_ZIP")
            if zi.file_size > MAX_FILE:
                return Verdict(False, "SINGLE_FILE_TOO_LARGE")
            total_uncomp += int(zi.file_size)
            total_comp += max(1, int(zi.compress_size))
            if total_uncomp > max_total_bytes:
                return Verdict(False, "TOTAL_UNCOMPRESSED_BUDGET")
            if total_uncomp / float(total_comp) > MAX_ZIP_BOMB_RATIO and total_uncomp > 8 * 1024 * 1024:
                return Verdict(False, "ZIP_BOMB_RATIO")
            names.append(zi.filename)
    return verify_bundle_inventory(names, manifest)
