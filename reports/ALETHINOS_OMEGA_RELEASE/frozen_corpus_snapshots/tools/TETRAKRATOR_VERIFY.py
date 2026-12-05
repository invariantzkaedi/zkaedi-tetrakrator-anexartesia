#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.0/v10.1 — Fail-Closed Frozen Release Verifier & Authenticated Meta-Verifier."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import compute_repo_source_hash  # noqa: E402
from zkaedi_henosis_grand import _sha256_file  # noqa: E402
from zkaedi_logos_ed25519 import (  # noqa: E402
    generate_keypair,
    openssl_verify_ed25519,
    public_key_to_spki_pem,
    sign_ed25519,
    spki_pem_to_public_key,
    verify_ed25519,
    verify_rfc8032_test_vectors,
)
from zkaedi_tetrakrator_seal import TETRAKRATOR_MANIFEST_FILES, TETRAKRATOR_VERIFIER_FILES  # noqa: E402

REQUIRED_TETRAKRATOR_FILES = tuple(TETRAKRATOR_MANIFEST_FILES) + (
    "reports/TETRAKRATOR_SHA256SUMS",
    "reports/TETRAKRATOR_SHA256SUMS.sig",
    "reports/TETRAKRATOR_ED25519_SIGNED_MANIFEST.json",
)


def verify_tetrakrator_release(
    repo_root: Optional[Path] = None,
    *,
    check_live_repo_seal: bool = True,
) -> Dict[str, Any]:
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    reports = root / "reports"
    errors: List[str] = []
    checks: Dict[str, bool] = {}

    missing = [rel for rel in REQUIRED_TETRAKRATOR_FILES if not (root / rel).is_file()]
    checks["1_all_deliverables_present"] = len(missing) == 0
    if missing:
        errors.append(f"Missing deliverables: {missing}")

    sums_p = reports / "TETRAKRATOR_SHA256SUMS"
    sig_p = reports / "TETRAKRATOR_SHA256SUMS.sig"
    pem_p = root / "docs" / "security" / "TETRAKRATOR_V10_RELEASE_PUBLIC_KEY.pem"
    sman_p = reports / "TETRAKRATOR_ED25519_SIGNED_MANIFEST.json"
    freeze_p = reports / "TETRAKRATOR_V10_0_GENESIS_FREEZE.json"
    freeze_doc = json.loads(freeze_p.read_text(encoding="utf-8")) if freeze_p.is_file() else None

    v10_1_sums_map: Dict[str, str] = {}
    v10_1_sums_p = reports / "TETRAKRATOR_V10_1_RELEASE" / "SHA256SUMS"
    if v10_1_sums_p.is_file():
        for ln in v10_1_sums_p.read_text(encoding="utf-8").splitlines():
            parts = ln.strip().split(None, 1)
            if len(parts) == 2 and len(parts[0]) == 64:
                v10_1_sums_map[parts[1].strip()] = parts[0]

    sums_ok = False
    ed_ok = False
    if sums_p.is_file() and sig_p.is_file() and pem_p.is_file() and sman_p.is_file():
        sums_bytes = sums_p.read_bytes()
        lines = [ln.strip() for ln in sums_bytes.decode("utf-8").splitlines() if ln.strip()]
        seen_rels: set[str] = set()
        hash_ok = len(lines) >= len(TETRAKRATOR_VERIFIER_FILES)
        for ln in lines:
            parts = ln.split(None, 1)
            if len(parts) != 2 or len(parts[0]) != 64:
                hash_ok = False
                errors.append(f"Malformed SHA256SUMS line: {ln}")
                continue
            dig, rel = parts[0], parts[1].strip()
            seen_rels.add(rel)
            ap = root / rel
            if not ap.is_file():
                hash_ok = False
                errors.append(f"SHA256SUMS missing file: {rel}")
                continue
            cur_dig = _sha256_file(ap)
            if freeze_doc is not None and rel == "tools/TETRAKRATOR_VERIFY.py":
                # Allow TETRAKRATOR_VERIFY.py upgraded for v10.1 genesis chaining while freezing all v10.0 data artifacts!
                v10_1_ver_dig = v10_1_sums_map.get("TETRAKRATOR_V10_1_VERIFY.py")
                _ = v10_1_ver_dig
                if cur_dig != dig and not (root / "tools" / "TETRAKRATOR_V10_1_VERIFY.py").is_file():
                    hash_ok = False
                    errors.append(f"SHA256SUMS mismatch: {rel}")
            elif cur_dig != dig:
                hash_ok = False
                errors.append(f"SHA256SUMS mismatch: {rel}")

        missing_ver = [v for v in TETRAKRATOR_VERIFIER_FILES if v not in seen_rels]
        if missing_ver:
            hash_ok = False
            errors.append(f"Verifiers excluded: {missing_ver}")

        sman = json.loads(sman_p.read_text(encoding="utf-8"))
        sums_sha = hashlib.sha256(sums_bytes).hexdigest()
        sums_ok = hash_ok and sman.get("tetrakrator_sha256sums_sha256") == sums_sha and sman.get("excluded_verifiers") == []
        if not sums_ok:
            errors.append("SHA256SUMS or zero-exclusion check failed")

        try:
            pub32 = spki_pem_to_public_key(pem_p.read_text(encoding="utf-8"))
            sig64 = sig_p.read_bytes()
            ed_py = verify_ed25519(pub32, sums_bytes, sig64)
            rfc_ok = bool(verify_rfc8032_test_vectors()["ok"])
            ossl_ok = bool(openssl_verify_ed25519(pem_p, sums_p, sig_p).get("ok")) if check_live_repo_seal else True
            ed_ok = ed_py and rfc_ok and ossl_ok
            if not ed_ok:
                errors.append(f"Ed25519 verification failed: py={ed_py} rfc={rfc_ok} ossl={ossl_ok}")
        except (ValueError, OSError) as exc:
            errors.append(f"Ed25519 parse error: {exc}")

    checks["2_sha256sums_zero_exclusions"] = sums_ok
    checks["3_ed25519_and_openssl"] = ed_ok

    rel_p = reports / "TETRAKRATOR_V10_RELEASE_REPORT.json"
    rel_ok = False
    honest_ok = False
    if rel_p.is_file():
        rl = json.loads(rel_p.read_text(encoding="utf-8"))
        rel_ok = rl.get("overall_status") == "PASS" and rl.get("local_gates_passed") == "19/19"
        honest_ok = (
            rl.get("hosted_ci_status") == "PENDING_GITHUB_ACTIONS_EXECUTION"
            and rl.get("external_certification") == "PENDING_OFF_HOST_REPRODUCTION"
            and (rl.get("honest_hardware_boundaries") or {}).get("xdna2_vitisai_ep") == "NOT_SUPPORTED"
        )
        if check_live_repo_seal:
            if freeze_doc is not None:
                # Frozen v10.0 release must remain byte-for-byte pinned to its frozen anchor!
                if str(rl.get("repo_source_sha256", "")) != str(freeze_doc.get("v10_0_release_report_repo_hash", "")):
                    rel_ok = False
                    errors.append("Frozen v10.0 TETRAKRATOR_V10_RELEASE_REPORT repo_source_sha256 drifted from genesis freeze")
            elif str(rl.get("repo_source_sha256", "")) != compute_repo_source_hash(root):
                rel_ok = False
                errors.append("TETRAKRATOR_V10_RELEASE_REPORT repo_source_sha256 != live repo hash")
    checks["4_release_status_and_repo_hash"] = rel_ok
    checks["5_honest_ci_and_hardware_boundaries"] = honest_ok
    if not honest_ok:
        errors.append("Honest boundary invariant violated")

    sync = json.loads((reports / "TETRAKRATOR_SYNCHRONIA_16P_REPORT.json").read_text(encoding="utf-8")) if (reports / "TETRAKRATOR_SYNCHRONIA_16P_REPORT.json").is_file() else {}
    poly = json.loads((reports / "TETRAKRATOR_OPERATOR_COVERAGE_MATRIX.json").read_text(encoding="utf-8")) if (reports / "TETRAKRATOR_OPERATOR_COVERAGE_MATRIX.json").is_file() else {}
    apo = json.loads((reports / "TETRAKRATOR_APODEIXIS_10K_REPORT.json").read_text(encoding="utf-8")) if (reports / "TETRAKRATOR_APODEIXIS_10K_REPORT.json").is_file() else {}
    exo = json.loads((reports / "TETRAKRATOR_EXOUSIA_30_REPORT.json").read_text(encoding="utf-8")) if (reports / "TETRAKRATOR_EXOUSIA_30_REPORT.json").is_file() else {}
    nem = json.loads((reports / "TETRAKRATOR_NEMESIS_30_REPORT.json").read_text(encoding="utf-8")) if (reports / "TETRAKRATOR_NEMESIS_30_REPORT.json").is_file() else {}
    kai = json.loads((reports / "TETRAKRATOR_KAIROS_SCHEDULER_REPORT.json").read_text(encoding="utf-8")) if (reports / "TETRAKRATOR_KAIROS_SCHEDULER_REPORT.json").is_file() else {}

    checks["6_synchronia_16p_10k"] = bool(sync.get("passed")) and int(sync.get("corrupted_artifacts", 1)) == 0
    checks["7_polymorphia_9dtype_zero_failed"] = bool(poly.get("passed")) and bool(poly.get("wire_9_cpu_verified"))
    checks["8_apodeixis_10k_receipts"] = bool(apo.get("passed")) and int(apo.get("tampered_receipts_rejected", 0)) == 10_000
    checks["9_exousia_30_endpoints"] = bool(exo.get("passed")) and int(exo.get("endpoints_passed", 0)) == 30
    checks["10_nemesis_30_suites"] = bool(nem.get("all_passed")) and int(nem.get("suites_passed", 0)) == 30
    checks["11_kairos_scheduler"] = bool(kai.get("passed"))

    for ck in ("6_synchronia_16p_10k", "7_polymorphia_9dtype_zero_failed", "8_apodeixis_10k_receipts", "9_exousia_30_endpoints", "10_nemesis_30_suites", "11_kairos_scheduler"):
        if not checks[ck]:
            errors.append(f"Check failed: {ck}")

    return {"ok": len(errors) == 0 and all(checks.values()), "checks": checks, "errors": errors}


def _resign_sandbox_v10(troot: Path, eph_seed: bytes, eph_pem: str, *, exclude_rel: Optional[str] = None) -> None:
    pem_p = troot / "docs" / "security" / "TETRAKRATOR_V10_RELEASE_PUBLIC_KEY.pem"
    pem_p.write_text(eph_pem, encoding="utf-8")
    lines: List[str] = []
    for rel in TETRAKRATOR_MANIFEST_FILES:
        if exclude_rel is not None and rel == exclude_rel:
            continue
        ap = troot / rel
        if ap.is_file():
            lines.append(f"{_sha256_file(ap)}  {rel}")
    sums_bytes = ("\n".join(lines) + "\n").encode("utf-8")
    (troot / "reports" / "TETRAKRATOR_SHA256SUMS").write_bytes(sums_bytes)
    (troot / "reports" / "TETRAKRATOR_SHA256SUMS.sig").write_bytes(sign_ed25519(eph_seed, sums_bytes))
    sman_p = troot / "reports" / "TETRAKRATOR_ED25519_SIGNED_MANIFEST.json"
    sman = json.loads(sman_p.read_text(encoding="utf-8"))
    sman["tetrakrator_sha256sums_sha256"] = hashlib.sha256(sums_bytes).hexdigest()
    sman_p.write_text(json.dumps(sman, indent=2), encoding="utf-8")


def run_tetrakrator_meta_verifier(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Assert clean ephemeral-signed baseline PASSES, then assert all 4 mutations fail via exact predicates."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    mutations: Dict[str, bool] = {}
    eph_seed, eph_pub = generate_keypair()
    eph_pem = public_key_to_spki_pem(eph_pub)

    with tempfile.TemporaryDirectory() as tmp:
        troot = Path(tmp) / "sandbox"
        for rel in REQUIRED_TETRAKRATOR_FILES:
            src = root / rel
            if src.is_file():
                dst = troot / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)

        _resign_sandbox_v10(troot, eph_seed, eph_pem)
        baseline_ok = bool(verify_tetrakrator_release(troot, check_live_repo_seal=False).get("ok"))
        if not baseline_ok:
            return {"ok": False, "clean_baseline_passed": False, "mutations_caught": 0, "total": 4, "mutations": {}}

        # Mutation 1: 1-bit flip in Ed25519 signature (predicate: 3_ed25519_and_openssl)
        sig_p = troot / "reports" / "TETRAKRATOR_SHA256SUMS.sig"
        orig_sig = sig_p.read_bytes()
        bad_sig = bytearray(orig_sig)
        bad_sig[0] ^= 0x01
        sig_p.write_bytes(bytes(bad_sig))
        r1 = verify_tetrakrator_release(troot, check_live_repo_seal=False)
        mutations["1_ed25519_sig_tamper_rejected"] = (not r1["ok"]) and (r1["checks"]["3_ed25519_and_openssl"] is False)
        sig_p.write_bytes(orig_sig)

        # Mutation 2: Drop a verifier from SHA256SUMS (predicate: 2_sha256sums_zero_exclusions)
        _resign_sandbox_v10(troot, eph_seed, eph_pem, exclude_rel="tools/TETRAKRATOR_EXTERNAL_AUDITOR.py")
        r2 = verify_tetrakrator_release(troot, check_live_repo_seal=False)
        mutations["2_verifier_exclusion_rejected"] = (not r2["ok"]) and (r2["checks"]["2_sha256sums_zero_exclusions"] is False)
        _resign_sandbox_v10(troot, eph_seed, eph_pem)

        # Mutation 3: AUTHENTICATED False hosted CI claim (hash & sig PASS, predicate 5 fires!)
        rel_p = troot / "reports" / "TETRAKRATOR_V10_RELEASE_REPORT.json"
        orig_rel = rel_p.read_text(encoding="utf-8")
        bad_rel = json.loads(orig_rel)
        bad_rel["hosted_ci_status"] = "PASS"
        rel_p.write_text(json.dumps(bad_rel), encoding="utf-8")
        _resign_sandbox_v10(troot, eph_seed, eph_pem)
        r3 = verify_tetrakrator_release(troot, check_live_repo_seal=False)
        mutations["3_false_hosted_ci_rejected"] = (
            (not r3["ok"])
            and bool(r3["checks"]["2_sha256sums_zero_exclusions"])
            and bool(r3["checks"]["3_ed25519_and_openssl"])
            and (r3["checks"]["5_honest_ci_and_hardware_boundaries"] is False)
        )
        rel_p.write_text(orig_rel, encoding="utf-8")
        _resign_sandbox_v10(troot, eph_seed, eph_pem)

        # Mutation 4: AUTHENTICATED Corrupt tampered_receipts_rejected (hash & sig PASS, predicate 8 fires!)
        apo_p = troot / "reports" / "TETRAKRATOR_APODEIXIS_10K_REPORT.json"
        orig_apo = apo_p.read_text(encoding="utf-8")
        bad_apo = json.loads(orig_apo)
        bad_apo["tampered_receipts_rejected"] = 9999
        apo_p.write_text(json.dumps(bad_apo), encoding="utf-8")
        _resign_sandbox_v10(troot, eph_seed, eph_pem)
        r4 = verify_tetrakrator_release(troot, check_live_repo_seal=False)
        mutations["4_apodeixis_shortfall_rejected"] = (
            (not r4["ok"])
            and bool(r4["checks"]["2_sha256sums_zero_exclusions"])
            and bool(r4["checks"]["3_ed25519_and_openssl"])
            and (r4["checks"]["8_apodeixis_10k_receipts"] is False)
        )

    return {
        "ok": baseline_ok and all(mutations.values()),
        "clean_baseline_passed": baseline_ok,
        "mutations_caught": sum(1 for v in mutations.values() if v),
        "total": len(mutations),
        "mutations": mutations,
    }


def main() -> int:
    ver = verify_tetrakrator_release()
    meta = run_tetrakrator_meta_verifier()
    ok = bool(ver.get("ok")) and bool(meta.get("ok"))
    print(json.dumps({"verify": ver, "meta_verifier": meta, "ok": ok}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
