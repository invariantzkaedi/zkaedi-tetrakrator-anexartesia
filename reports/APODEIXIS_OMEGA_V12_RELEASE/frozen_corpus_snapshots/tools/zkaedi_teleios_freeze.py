#!/usr/bin/env python3
"""Phase 0 (SPHRAGIS): Immutable LOGOS v8.0 Genesis Freeze & TELEIOS v9.0 Preregistration."""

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

EXPECTED_V8_ANCHOR = "832c915523d1184c1e288a42e21dd38ed7b8137aa3bf44dd66b9992f0be04e55"

V8_FREEZE_DATA_ARTIFACTS: Tuple[str, ...] = (
    "reports/LOGOS_V7_GENESIS_FREEZE.json",
    "reports/LOGOS_V8_PREREGISTRATION.json",
    "reports/LOGOS_THEMIS_II_1M_REPORT.json",
    "reports/LOGOS_HEPHAESTUS_II_ZCC_REPORT.json",
    "reports/LOGOS_AGON_1000Q_DATASET.json",
    "reports/LOGOS_PYKNOSIS_IV_1000Q_REPORT.json",
    "reports/LOGOS_MNEMOSYNE_IV_REPORT.json",
    "reports/LOGOS_APORIA_IV_CALIBRATION_REPORT.json",
    "reports/LOGOS_KAIROS_III_ROUTING_REPORT.json",
    "reports/LOGOS_MULTIMODEL_80Q_REPORT.json",
    "reports/LOGOS_METRON_IV_PHYSICAL_LEDGER.json",
    "reports/LOGOS_EXOUSIA_II_LOAD_REPORT.json",
    "reports/LOGOS_AGON_II_FRONTIER_REPORT.json",
    "reports/LOGOS_APODEIXIS_PROVENANCE.json",
    "reports/LOGOS_VERIFIER_AUTHENTICATION_MANIFEST.json",
    "reports/LOGOS_V8_RELEASE_REPORT.json",
    "reports/LOGOS_EXETASIS_AUDIT_BUNDLE.json",
    "reports/LOGOS_SHA256SUMS",
    "reports/LOGOS_SHA256SUMS.sig",
    "reports/LOGOS_ED25519_SIGNED_MANIFEST.json",
    "docs/showcase/LOGOS_OBSERVATORY.html",
    "docs/api/logos_v8_openapi.json",
    "docs/LOGOS_V8_RELEASE_AND_SDK_GUIDE.md",
    "docs/security/LOGOS_V8_RELEASE_PUBLIC_KEY.pem",
    ".github/workflows/logos-v8-verification.yml",
    "build/zkaedi_logos_kernels.wasm",
    "build/zkaedi_logos_kernels.exe",
)

V8_PRE_EDIT_VERIFIER_FILES: Tuple[str, ...] = (
    "tools/LOGOS_VERIFY.py",
    "tools/LOGOS_EXTERNAL_AUDITOR.py",
    "tools/NOUS_VERIFY.py",
    "tools/NOUS_EXTERNAL_AUDITOR.py",
    "tools/SOPHIA_VERIFY.py",
    "tools/SOPHIA_EXTERNAL_AUDITOR.py",
    "tools/PHRONESIS_VERIFY.py",
    "tools/HENOSIS_INDEPENDENT_VERIFIER.py",
    "tools/HENOSIS_EXTERNAL_AUDITOR.py",
    "tools/verify_episteme_release.py",
)

TELEIOS_HYPOTHESES: Tuple[Dict[str, Any], ...] = (
    {
        "id": "T1_V8_GENESIS_FREEZE_AND_CHAIN",
        "claim": "LOGOS v8.0 anchor matches identically and all 27 frozen v8 artifacts (plus v5/v6/v7 ancestors) remain byte-identical.",
        "null": "Any frozen v5/v6/v7/v8 artifact mutates or anchor mismatches.",
    },
    {
        "id": "T2_HEPHAESTUS_III_ZCC_LIVE_WASM",
        "claim": "Strict bin/zcc.exe deterministic WASM32 + Win64 PE32+ builds achieve max_scalar_abs_error < 1e-6 vs Python & GCC AVX2, >= 30x WASM speedup, and live persistent Node WASM worker parity < 1e-6.",
        "null": "ZCC compile fails, hashes diverge, scalar error >= 1e-6, WASM speedup < 30x, or live worker diverges.",
    },
    {
        "id": "T3_PYKNOSIS_V_STAGE1_RETENTION",
        "claim": "Zero-leakage PYKNOSIS V (512c, top_k=2, Evidence:...Question layout) achieves >= 90.0% retention on TELEIOS_DEV_80Q, >= 88.0% on LOGOS_AGON_1000Q, and >= 2.0x retention-per-100-tokens vs fixed 2048-char packing.",
        "null": "Retention drops below 90%/88% or token-yield ratio vs fixed 2048-char packing is < 2.0x.",
    },
    {
        "id": "T4_APORIA_V_BLIND_80Q_CALIBRATION",
        "claim": "Dev-only AporiaV5Calibrator achieves ECE <= 0.05 AND AUROC >= 0.75 on blind LOGOS_LIVE_HOLD_80Q.",
        "null": "Blind 80Q holdout ECE > 0.05 OR AUROC < 0.75.",
    },
    {
        "id": "T5_APORIA_V_FRESH_60Q_GENERALIZATION",
        "claim": "Dev-only AporiaV5Calibrator generalizes cleanly to brand-new TELEIOS_FRESH_HOLD_60Q with ECE <= 0.05 AND AUROC >= 0.75.",
        "null": "Fresh 60Q holdout ECE > 0.05 OR AUROC < 0.75.",
    },
    {
        "id": "T6_KAIROS_IV_120Q_MATCHED_ROUTING",
        "claim": "On SOPHIA_UNSEEN_HOLD_120Q, KAIROS IV achieves escalation_rate <= 40.0%, accuracy_delta >= -2.0 pp vs v6_120q_pk1260_direct (88.33%), and >= 40.0% GPU energy reduction vs v6_120q_pk1260_direct.",
        "null": "Escalation > 40%, accuracy drops > 2.0 pp, or GPU energy reduction < 40%.",
    },
    {
        "id": "T7_KAIROS_IV_HYBRID_1P5B_TO_7B",
        "claim": "On both LOGOS_LIVE_HOLD_80Q and TELEIOS_FRESH_HOLD_60Q, 1.5B->7B KAIROS IV cascade achieves escalation_rate_7b <= 40.0%, accuracy_delta >= -2.0 pp vs static 7B balanced RAG, and >= 30.0% GPU energy reduction.",
        "null": "7B escalation > 40%, accuracy drops > 2.0 pp vs static 7B, or GPU energy reduction < 30% on either holdout.",
    },
    {
        "id": "T8_ALETHEIA_V_ED25519_AND_EXOUSIA_III",
        "claim": "Live ZCC-WASM EXOUSIA III passes 24/24 endpoints + 240-req load + 503/504/429 + <1e-6 WASM parity; EF-7 observatory + RFC 8032 Ed25519 + WSL OpenSSL verify pass across all 12 verifiers with 0 exclusions and 4/4 meta-verifier mutations caught.",
        "null": "Any EXOUSIA III, EF-7, Ed25519/OpenSSL, verifier-exclusion, or meta-verifier check fails.",
    },
)


def freeze_v8_and_preregister_teleios(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Create immutable TELEIOS_V8_GENESIS_FREEZE.json and TELEIOS_V9_PREREGISTRATION.json."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    freeze_p = reports / "TELEIOS_V8_GENESIS_FREEZE.json"
    prereg_p = reports / "TELEIOS_V9_PREREGISTRATION.json"

    if freeze_p.is_file():
        freeze_doc = json.loads(freeze_p.read_text(encoding="utf-8"))
        if freeze_doc.get("protocol") != "ZKAEDI-TELEIOS-V8-GENESIS-FREEZE":
            raise RuntimeError("Existing TELEIOS_V8_GENESIS_FREEZE.json is malformed")
    else:
        v8_rel = json.loads((reports / "LOGOS_V8_RELEASE_REPORT.json").read_text(encoding="utf-8"))
        v8_data_hashes: Dict[str, Dict[str, Any]] = {}
        missing: List[str] = []
        for rel in V8_FREEZE_DATA_ARTIFACTS:
            ap = root / rel
            if ap.is_file():
                v8_data_hashes[rel] = {"sha256": _sha256_file(ap), "bytes": ap.stat().st_size}
            else:
                missing.append(rel)
        if missing:
            raise FileNotFoundError(f"Cannot freeze LOGOS v8; missing artifacts: {missing}")

        pre_edit_verifiers: Dict[str, Dict[str, Any]] = {}
        for rel in V8_PRE_EDIT_VERIFIER_FILES:
            ap = root / rel
            if ap.is_file():
                pre_edit_verifiers[rel] = {"sha256": _sha256_file(ap), "bytes": ap.stat().st_size}

        live_hash = compute_repo_source_hash(root)
        anchor = str(v8_rel.get("repo_source_sha256", ""))
        freeze_doc = {
            "protocol": "ZKAEDI-TELEIOS-V8-GENESIS-FREEZE",
            "frozen_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "v8_repo_source_sha256": anchor,
            "captured_live_repo_source_sha256": live_hash,
            "expected_v8_anchor_sha256": EXPECTED_V8_ANCHOR,
            "v8_anchor_matches": (anchor == EXPECTED_V8_ANCHOR),
            "v8_release_status": v8_rel.get("overall_status"),
            "v8_deployment_readiness": v8_rel.get("deployment_readiness"),
            "v8_hypothesis_verdicts": v8_rel.get("hypothesis_verdicts"),
            "v8_unsupported_preserved": v8_rel.get("unsupported_hypotheses"),
            "v8_data_artifacts": v8_data_hashes,
            "pre_edit_verifier_baselines": pre_edit_verifiers,
        }
        if not freeze_doc["v8_anchor_matches"]:
            raise RuntimeError(
                f"v8 genesis anchor check failed: anchor={anchor} expected={EXPECTED_V8_ANCHOR}"
            )
        _atomic_write_json(freeze_p, freeze_doc)

    if not prereg_p.is_file():
        prereg_doc = {
            "protocol": "ZKAEDI-TELEIOS-V9-PREREGISTRATION",
            "preregistered_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "v8_frozen_anchor_sha256": freeze_doc["v8_repo_source_sha256"],
            "thresholds": {
                "hephaestus_iii_max_abs_error": 1e-6,
                "hephaestus_iii_min_wasm_speedup": 30.0,
                "pyknosis_v_min_dev80_retention": 0.90,
                "pyknosis_v_min_1000q_retention": 0.88,
                "pyknosis_v_min_yield_ratio": 2.0,
                "aporia_v_max_ece": 0.05,
                "aporia_v_min_auroc": 0.75,
                "kairos_iv_max_escalation_rate": 0.40,
                "kairos_iv_max_accuracy_loss_pp": 2.0,
                "kairos_iv_min_energy_reduction_120q_pct": 40.0,
                "kairos_iv_min_energy_reduction_7b_pct": 30.0,
                "exousia_iii_required_endpoints": 24,
                "agon_iii_min_profiles": 58,
            },
            "disjoint_partitions": {
                "dev_cal": "TELEIOS_DEV_80Q (80 dev tasks — strict PYKNOSIS V / APORIA V / KAIROS IV fitting only)",
                "holdout_120": "SOPHIA_UNSEEN_HOLD_120Q (matched 120Q 1.5B comparator)",
                "holdout_80": "LOGOS_LIVE_HOLD_80Q (blind 80Q apples-to-apples comparator vs LOGOS v8)",
                "holdout_fresh_60": "TELEIOS_FRESH_HOLD_60Q (60 brand-new untouched tasks for zero-leakage generalization)",
            },
            "hypotheses": list(TELEIOS_HYPOTHESES),
            "honesty_policy": "Unsupported hypotheses, HARDWARE_NOT_CONNECTED physical meter scope, and PENDING_OFF_HOST_REPRODUCTION external certification are preserved without threshold relaxation.",
        }
        _atomic_write_json(prereg_p, prereg_doc)
    else:
        prereg_doc = json.loads(prereg_p.read_text(encoding="utf-8"))

    return {"freeze": freeze_doc, "preregistration": prereg_doc}


def main() -> int:
    res = freeze_v8_and_preregister_teleios(REPO_ROOT)
    print(
        json.dumps(
            {
                "v8_anchor_matches": res["freeze"]["v8_anchor_matches"],
                "v8_data_artifacts_count": len(res["freeze"]["v8_data_artifacts"]),
                "preregistered_hypotheses": len(res["preregistration"]["hypotheses"]),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
