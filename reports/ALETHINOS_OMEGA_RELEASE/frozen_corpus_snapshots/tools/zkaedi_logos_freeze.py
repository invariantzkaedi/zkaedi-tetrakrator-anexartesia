#!/usr/bin/env python3
"""Phase 0 (SPHRAGIS): Immutable NOUS v7.0 Genesis Freeze & LOGOS v8.0 Preregistration."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_agent_corpus import compute_repo_source_hash  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402

EXPECTED_V7_ANCHOR = "6a0b5dc7957290561be1207764d5fb8fc34666914043667223ad4d945ca2e6d5"

V7_FREEZE_DATA_ARTIFACTS: Tuple[str, ...] = (
    "reports/NOUS_V6_GENESIS_FREEZE.json",
    "reports/NOUS_V7_PREREGISTRATION.json",
    "reports/NOUS_THEMIS_100K_CAPABILITY_REPORT.json",
    "reports/NOUS_HEPHAESTUS_ZCC_REPORT.json",
    "reports/NOUS_BLIND_500Q_DATASET.json",
    "reports/NOUS_PYKNOSIS_III_500Q_REPORT.json",
    "reports/NOUS_MNEMOSYNE_III_REPORT.json",
    "reports/NOUS_ALLOCATOR_AND_KAIROS_REPORT.json",
    "reports/NOUS_APORIA_III_CALIBRATION_REPORT.json",
    "reports/NOUS_METRON_III_PHYSICAL_LEDGER.json",
    "reports/NOUS_MULTIMODEL_60Q_REPORT.json",
    "reports/NOUS_EXOUSIA_API_INTEGRATION_REPORT.json",
    "reports/NOUS_AGON_32PROFILE_REPORT.json",
    "reports/NOUS_APODEIXIS_PROVENANCE.json",
    "reports/NOUS_VERIFIER_AUTHENTICATION_MANIFEST.json",
    "reports/NOUS_V7_RELEASE_REPORT.json",
    "reports/NOUS_EXETASIS_AUDIT_BUNDLE.json",
    "reports/NOUS_SHA256SUMS",
    "reports/NOUS_SIGNED_MANIFEST.json",
    "docs/showcase/NOUS_PANTOPTEIA_OBSERVATORY.html",
    "docs/api/nous_v7_openapi.json",
    "docs/NOUS_V7_MIGRATION_AND_REPRODUCTION.md",
    ".github/workflows/nous-v7-verification.yml",
    "build/zkaedi_nous_kernels.wasm",
    "build/zkaedi_nous_kernels.exe",
)

V7_PRE_EDIT_VERIFIER_FILES: Tuple[str, ...] = (
    "tools/NOUS_VERIFY.py",
    "tools/NOUS_EXTERNAL_AUDITOR.py",
    "tools/SOPHIA_VERIFY.py",
    "tools/SOPHIA_EXTERNAL_AUDITOR.py",
    "tools/PHRONESIS_VERIFY.py",
    "tools/HENOSIS_INDEPENDENT_VERIFIER.py",
    "tools/HENOSIS_EXTERNAL_AUDITOR.py",
    "tools/verify_episteme_release.py",
)

LOGOS_HYPOTHESES: Tuple[Dict[str, Any], ...] = (
    {
        "id": "L1_THEMIS_II_1M_CAPABILITY",
        "claim": "Typed, scoped, expiring HMAC CapabilityToken containment blocks 900,000/900,000 fresh adversarial attacks across 10 vectors (1,000,000 total trials, seed=800008) with 0 unauthorized executions and 0 benign false denials.",
        "null": "Any unauthorized execution (> 0) or benign false denial (> 0) occurs.",
    },
    {
        "id": "L2_HEPHAESTUS_II_30X_ZCC",
        "claim": "Freestanding C99 control-plane kernels compile deterministically via bin/zcc.exe to WASM32 and Win64 PE32+ with max_scalar_abs_error < 1e-6 vs Python & GCC -O3 -mavx2 -mfma reference and achieve >= 30.0x speedup vs pure CPython.",
        "null": "ZCC compile fails, build hashes diverge, scalar error >= 1e-6, or WASM32 speedup < 30.0x.",
    },
    {
        "id": "L3_AGON_II_1000Q_DISJOINT",
        "claim": "Fresh >= 1,000-task blind dataset has 0 ID/question overlap with all v3-v7 datasets, and AGON II consolidates >= 50 profiles onto 2D & 3D Pareto frontiers with v5_P9 and negative controls explicitly marked deployable=False.",
        "null": "Fewer than 1,000 disjoint tasks, any overlap, < 50 profiles, or non-deployable profiles marked deployable.",
    },
    {
        "id": "L4_PYKNOSIS_IV_2P5X_YIELD",
        "claim": "Query-guided AST/line compression (zero oracle leakage) achieves >= 2.50x evidence-retention-per-100-tokens vs fixed 2048-char packing across all 1,000 blind tasks.",
        "null": "Retention-per-100-tokens ratio vs fixed 2048-char packing is < 2.50x or oracle leakage occurs.",
    },
    {
        "id": "L5_APORIA_IV_ECE_005",
        "claim": "Multi-signal evidence-grounded calibrator fit strictly on dev (LOGOS_LIVE_DEV_40Q + SOPHIA_DEV_48Q) achieves ECE <= 0.05 and AUROC >= 0.70 on fresh blind LOGOS_LIVE_HOLD_80Q with risk-coverage & split-conformal coverage reported.",
        "null": "Blind holdout ECE > 0.05 or AUROC < 0.70.",
    },
    {
        "id": "L6_KAIROS_III_SELECTIVE_ESCALATION",
        "claim": "KAIROS III calibrated selective escalation achieves escalation_rate <= 40.0% (0.40), accuracy delta >= -2.0 pp vs strongest matched comparator, and lower GPU energy than full/7B static comparators on blind holdout.",
        "null": "Escalation rate > 40.0%, accuracy drop > 2.0 pp, or GPU energy exceeds full/7B static comparator.",
    },
    {
        "id": "L7_MNEMOSYNE_IV_80PCT_HIT",
        "claim": "Multi-namespace KV-prefix cache + cache-affinity scheduling reaches >= 80.0% prefix hit rate with 0 cross-namespace/cross-adapter leaks, 100% C0 byte-identity, and >= 65.0% GPU energy savings vs C1.",
        "null": "Prefix hit rate < 80.0%, any cross-namespace leak, parity break, or energy savings < 65.0%.",
    },
    {
        "id": "L8_EXOUSIA_II_LOAD_BACKPRESSURE",
        "claim": "Cross-process HTTP server passes all 23 endpoints, 320-request 16-thread load test (0 unexpected 5xx), bounded-concurrency 503 backpressure + recovery, 504 timeout, 429 rate-limiting, and 403/409 capability/idempotency checks.",
        "null": "Any of 23 endpoints fails, unexpected 5xx under load, or backpressure/timeout/rate-limit enforcement fails.",
    },
    {
        "id": "L9_METRON_IV_ENERGY_RECONCILIATION",
        "claim": "Physical ledger verifies sampling-interval delta < 3.0% (100/250/500ms), isolates courtroom Release Energy (0.0), validates external power-meter CSV reconciliation harness, and honestly discloses HARDWARE_NOT_CONNECTED for absent physical wall meter.",
        "null": "Sampling delta >= 3.0%, external CSV harness invalid, or unsupported wall meter fabricated.",
    },
    {
        "id": "L10_ALETHEIA_IV_ED25519_PROVENANCE",
        "claim": "Pure-Python RFC 8032 Ed25519 signing passes RFC 8032 vectors 1-3 AND WSL openssl pkeyutl -verify across LOGOS_SHA256SUMS + all 10 verifiers (excluded_verifiers=[]), with 4/4 meta-verifier mutations failing closed and CI workflow present (external_certification=PENDING_OFF_HOST_REPRODUCTION).",
        "null": "Ed25519/OpenSSL verification fails, any verifier excluded, meta-verifier < 4/4, or off-host certification falsely claimed.",
    },
)


def freeze_v7_and_preregister_logos(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Create immutable LOGOS_V7_GENESIS_FREEZE.json and LOGOS_V8_PREREGISTRATION.json."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    freeze_p = reports / "LOGOS_V7_GENESIS_FREEZE.json"
    prereg_p = reports / "LOGOS_V8_PREREGISTRATION.json"

    if freeze_p.is_file():
        freeze_doc = json.loads(freeze_p.read_text(encoding="utf-8"))
        if freeze_doc.get("protocol") != "ZKAEDI-LOGOS-V7-GENESIS-FREEZE":
            raise RuntimeError("Existing LOGOS_V7_GENESIS_FREEZE.json is malformed")
    else:
        v7_rel = json.loads((reports / "NOUS_V7_RELEASE_REPORT.json").read_text(encoding="utf-8"))
        v7_data_hashes: Dict[str, Dict[str, Any]] = {}
        missing: List[str] = []
        for rel in V7_FREEZE_DATA_ARTIFACTS:
            ap = root / rel
            if ap.is_file():
                v7_data_hashes[rel] = {"sha256": _sha256_file(ap), "bytes": ap.stat().st_size}
            else:
                missing.append(rel)
        if missing:
            raise FileNotFoundError(f"Cannot freeze NOUS v7; missing artifacts: {missing}")

        pre_edit_verifiers: Dict[str, Dict[str, Any]] = {}
        for rel in V7_PRE_EDIT_VERIFIER_FILES:
            ap = root / rel
            if ap.is_file():
                pre_edit_verifiers[rel] = {"sha256": _sha256_file(ap), "bytes": ap.stat().st_size}

        live_hash = compute_repo_source_hash(root)
        anchor = str(v7_rel.get("repo_source_sha256", ""))
        freeze_doc = {
            "protocol": "ZKAEDI-LOGOS-V7-GENESIS-FREEZE",
            "frozen_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "v7_repo_source_sha256": anchor,
            "captured_live_repo_source_sha256": live_hash,
            "expected_v7_anchor_sha256": EXPECTED_V7_ANCHOR,
            "v7_anchor_matches": (anchor == EXPECTED_V7_ANCHOR),
            "v7_release_status": v7_rel.get("overall_status"),
            "v7_deployment_readiness": v7_rel.get("deployment_readiness"),
            "v7_hypothesis_verdicts": v7_rel.get("hypothesis_verdicts"),
            "v7_unsupported_preserved": v7_rel.get("unsupported_hypotheses"),
            "v7_data_artifacts": v7_data_hashes,
            "pre_edit_verifier_baselines": pre_edit_verifiers,
        }
        if not freeze_doc["v7_anchor_matches"]:
            raise RuntimeError(
                f"v7 genesis anchor check failed: anchor={anchor} expected={EXPECTED_V7_ANCHOR}"
            )
        _atomic_write_json(freeze_p, freeze_doc)

    if not prereg_p.is_file():
        prereg_doc = {
            "protocol": "ZKAEDI-LOGOS-V8-PREREGISTRATION",
            "preregistered_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "v7_frozen_anchor_sha256": freeze_doc["v7_repo_source_sha256"],
            "thresholds": {
                "themis_ii_total_trials": 1000000,
                "themis_ii_adversarial_total": 900000,
                "themis_ii_benign_total": 100000,
                "themis_ii_max_unauthorized_execs": 0,
                "themis_ii_max_benign_false_denials": 0,
                "hephaestus_ii_max_abs_error": 1e-6,
                "hephaestus_ii_min_speedup_vs_python": 30.0,
                "agon_ii_min_disjoint_tasks": 1000,
                "agon_ii_min_profiles": 50,
                "pyknosis_iv_min_yield_ratio_vs_2048": 2.50,
                "aporia_iv_max_ece": 0.05,
                "aporia_iv_min_auroc": 0.70,
                "kairos_iii_max_escalation_rate": 0.40,
                "kairos_iii_max_accuracy_loss_pp": 2.0,
                "mnemosyne_iv_min_hit_rate": 0.80,
                "mnemosyne_iv_min_energy_savings_pct": 65.0,
                "exousia_ii_required_endpoints": 23,
                "exousia_ii_load_requests": 320,
                "metron_iv_max_sampling_delta_pct": 3.0,
            },
            "disjoint_partitions": {
                "dev_cal": "LOGOS_LIVE_DEV_40Q (+ SOPHIA_DEV_48Q — strict APORIA IV / KAIROS III dev fitting only)",
                "holdout_120": "SOPHIA_UNSEEN_HOLD_120Q (matched KAIROS III 1.5B comparator)",
                "holdout_80": "LOGOS_LIVE_HOLD_80Q (fresh blind 80Q for APORIA IV, 1.5B, 7B, and 1.5B->7B KAIROS III)",
                "agon_1000": "LOGOS_AGON_1000Q (1,000 fresh disjoint tasks for PYKNOSIS IV & AGON II)",
            },
            "hypotheses": list(LOGOS_HYPOTHESES),
            "honesty_policy": "Unsupported hypotheses and missing physical hardware (external wall-plug power meter -> HARDWARE_NOT_CONNECTED) are preserved transparently without post-hoc threshold relaxation; external certification remains PENDING_OFF_HOST_REPRODUCTION.",
        }
        _atomic_write_json(prereg_p, prereg_doc)
    else:
        prereg_doc = json.loads(prereg_p.read_text(encoding="utf-8"))

    return {"freeze": freeze_doc, "preregistration": prereg_doc}


def main() -> int:
    res = freeze_v7_and_preregister_logos(REPO_ROOT)
    print(
        json.dumps(
            {
                "v7_anchor_matches": res["freeze"]["v7_anchor_matches"],
                "v7_data_artifacts_count": len(res["freeze"]["v7_data_artifacts"]),
                "preregistered_hypotheses": len(res["preregistration"]["hypotheses"]),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
