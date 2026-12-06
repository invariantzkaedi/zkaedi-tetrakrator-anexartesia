#!/usr/bin/env python3
"""ZKAEDI EXOMARTYRIA (CHRONOS II + SPHRAGIS III) — Delegated Custody, Expiration, Compromise Recovery & Backup/Restore Drills."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from typing import Any, Dict, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_logos_ed25519 import sign_ed25519, spki_pem_to_public_key, verify_ed25519  # noqa: E402
from zkaedi_tetrakrator_receipts import (  # noqa: E402
    RECEIPT_SCHEMA_VERSION_V1_1,
    TrustStoreRollbackGuard,
    build_signed_compute_receipt,
    build_signed_trust_store_epoch,
    generate_ephemeral_test_keypair,
    sha256_canonical_json,
    verify_compute_receipt,
)


def _atomic_write_json(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def issue_delegation_certificate(
    *,
    root_seed32: bytes,
    root_key_id: str,
    delegated_key_id: str,
    delegated_public_key_pem: str,
    role: str,
    not_before_epoch_s: float,
    not_after_epoch_s: float,
    epoch: int,
    scope: str = "exomartyria.compute.receipt",
) -> Dict[str, Any]:
    cert: Dict[str, Any] = {
        "protocol": "ZKAEDI-EXOMARTYRIA-DELEGATION-CERT-V1",
        "root_key_id": root_key_id,
        "delegated_key_id": delegated_key_id,
        "delegated_public_key_pem": delegated_public_key_pem,
        "role": role,
        "scope": scope,
        "epoch": int(epoch),
        "not_before_epoch_s": float(not_before_epoch_s),
        "not_after_epoch_s": float(not_after_epoch_s),
    }
    canon = json.dumps(cert, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    cert["signature_hex"] = sign_ed25519(root_seed32, b"ZKAEDI-DELEGATION-CERT-V1:" + canon).hex()
    return cert


def _derived_kid_from_pem(public_key_pem: str) -> str:
    return hashlib.sha256(public_key_pem.encode("utf-8")).hexdigest()[:16]


def verify_delegation_certificate(
    cert: Dict[str, Any],
    root_public_key_pem: str,
    *,
    now_epoch_s: Optional[float] = None,
    trust_store: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    import math

    try:
        if cert.get("protocol") != "ZKAEDI-EXOMARTYRIA-DELEGATION-CERT-V1":
            return {"valid": False, "reason": "unexpected_delegation_protocol"}
        delegated_pem = str(cert["delegated_public_key_pem"])
        expected_root_kid = _derived_kid_from_pem(root_public_key_pem)
        if str(cert.get("root_key_id", "")) != expected_root_kid:
            return {"valid": False, "reason": "root_key_id_mismatch"}
        expected_del_kid = _derived_kid_from_pem(delegated_pem)
        if str(cert.get("delegated_key_id", "")) != expected_del_kid:
            return {"valid": False, "reason": "delegated_key_id_mismatch"}
        nb = float(cert["not_before_epoch_s"])
        na = float(cert["not_after_epoch_s"])
        if not (math.isfinite(nb) and math.isfinite(na)) or nb >= na:
            return {"valid": False, "reason": "invalid_delegation_validity_window"}
        sig_hex = str(cert["signature_hex"])
        payload = {k: v for k, v in cert.items() if k != "signature_hex"}
        canon = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        pub32 = spki_pem_to_public_key(root_public_key_pem)
        if not verify_ed25519(pub32, b"ZKAEDI-DELEGATION-CERT-V1:" + canon, bytes.fromhex(sig_hex)):
            return {"valid": False, "reason": "invalid_root_delegation_signature"}
    except Exception as exc:
        return {"valid": False, "reason": f"malformed_delegation_cert:{exc}"}

    eff_now = float(now_epoch_s) if now_epoch_s is not None else time.time()
    if not math.isfinite(eff_now):
        return {"valid": False, "reason": "non_finite_eval_timestamp"}
    if eff_now < nb:
        return {"valid": False, "reason": "delegation_not_yet_valid"}
    if eff_now > na:
        return {"valid": False, "reason": "delegation_expired"}

    if trust_store is not None:
        entry = (trust_store.get("keys") or {}).get(str(cert["delegated_key_id"]))
        if not isinstance(entry, dict) or entry.get("status") != "ACTIVE":
            return {"valid": False, "reason": f"delegated_key_inactive:{None if not entry else entry.get('status')}"}
        if str(entry.get("public_key_pem", "")) != delegated_pem:
            return {"valid": False, "reason": "trust_store_public_key_mismatch"}
    return {"valid": True, "reason": "ok", "delegated_key_id": cert["delegated_key_id"]}


def backup_sqlite_with_manifest(
    src_db: Path,
    backup_db: Path,
    manifest_path: Path,
    *,
    signer_seed32: Optional[bytes] = None,
    signer_key_id: Optional[str] = None,
) -> Dict[str, Any]:
    backup_db.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(src_db), timeout=30.0)
    dst = sqlite3.connect(str(backup_db), timeout=30.0)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    raw = backup_db.read_bytes()
    man: Dict[str, Any] = {
        "protocol": "ZKAEDI-EXOMARTYRIA-BACKUP-MANIFEST-V1",
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "backup_file": backup_db.name,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    if signer_seed32 is not None:
        from zkaedi_logos_ed25519 import sign_ed25519

        canon = json.dumps(man, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        man["signature"] = {
            "scheme": "Ed25519-ZKAEDI-BACKUP-V1",
            "key_id": signer_key_id or "",
            "signature_hex": sign_ed25519(signer_seed32, b"ZKAEDI-BACKUP-MANIFEST-V1:" + canon).hex(),
        }
    _atomic_write_json(manifest_path, man)
    return man


def restore_and_verify_backup(
    backup_db: Path,
    manifest_path: Path,
    restored_db: Path,
    *,
    verify_public_key_pem: Optional[str] = None,
) -> Dict[str, Any]:
    man = json.loads(manifest_path.read_text(encoding="utf-8"))
    if man.get("protocol") != "ZKAEDI-EXOMARTYRIA-BACKUP-MANIFEST-V1":
        return {"restored": False, "reason": "unexpected_backup_manifest_protocol"}
    if verify_public_key_pem is not None:
        sig_obj = man.get("signature")
        if not isinstance(sig_obj, dict) or not sig_obj.get("signature_hex"):
            return {"restored": False, "reason": "missing_backup_manifest_signature"}
        expected_kid = _derived_kid_from_pem(verify_public_key_pem)
        if sig_obj.get("key_id") and str(sig_obj.get("key_id")) != expected_kid:
            return {"restored": False, "reason": "backup_manifest_key_id_mismatch"}
        unsigned = {k: v for k, v in man.items() if k != "signature"}
        canon = json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        try:
            pub32 = spki_pem_to_public_key(verify_public_key_pem)
            ok_sig = verify_ed25519(
                pub32,
                b"ZKAEDI-BACKUP-MANIFEST-V1:" + canon,
                bytes.fromhex(str(sig_obj["signature_hex"])),
            )
        except Exception as exc:
            return {"restored": False, "reason": f"malformed_backup_manifest_signature:{exc}"}
        if not ok_sig:
            return {"restored": False, "reason": "invalid_backup_manifest_signature"}
    raw = backup_db.read_bytes()
    if man.get("bytes") != len(raw):
        return {"restored": False, "reason": "backup_bytes_mismatch"}
    actual_sha = hashlib.sha256(raw).hexdigest()
    if actual_sha != man.get("sha256"):
        return {"restored": False, "reason": "backup_sha256_mismatch"}
    restored_db.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(backup_db), timeout=30.0)
    dst = sqlite3.connect(str(restored_db), timeout=30.0)
    try:
        src.backup(dst)
        integ = str(dst.execute("PRAGMA integrity_check;").fetchone()[0])
    finally:
        dst.close()
        src.close()
    return {
        "restored": integ.lower() == "ok",
        "integrity_check": integ,
        "backup_sha256": actual_sha,
    }


def run_chronos_ii_drills(out_report: Optional[Path] = None) -> Dict[str, Any]:
    t0 = time.perf_counter()
    now_s = time.time()
    r_seed, _rp, r_pem, r_kid = generate_ephemeral_test_keypair("chronos2_offline_root")
    d1_seed, _d1p, d1_pem, d1_id = generate_ephemeral_test_keypair("chronos2_del1")
    d2_seed, _d2p, d2_pem, d2_id = generate_ephemeral_test_keypair("chronos2_del2_replacement")

    with tempfile.TemporaryDirectory(prefix="zkaedi_chronos2_") as td:
        tdir = Path(td)
        guard_db = tdir / "live" / "trust_store.sqlite3"
        guard = TrustStoreRollbackGuard(guard_db, r_pem)

        # Drill 1: Valid delegated signing within active window
        e1 = build_signed_trust_store_epoch(
            epoch=1,
            prev_trust_store_sha256="0" * 64,
            active_key_id=d1_id,
            keys={d1_id: {"key_id": d1_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": d1_pem}},
            signer_seed32=r_seed,
            signer_key_id=r_kid,
        )
        if not guard.apply_epoch(e1)["accepted"]:
            raise RuntimeError("Failed to apply epoch 1 in CHRONOS II drill")
        cert_valid = issue_delegation_certificate(
            root_seed32=r_seed,
            root_key_id=r_kid,
            delegated_key_id=d1_id,
            delegated_public_key_pem=d1_pem,
            role="runtime",
            not_before_epoch_s=now_s - 60.0,
            not_after_epoch_s=now_s + 3600.0,
            epoch=1,
        )
        drill_valid_delegation = bool(verify_delegation_certificate(cert_valid, r_pem, now_epoch_s=now_s, trust_store=e1)["valid"])

        # Drill 2: Expired delegation certificate rejected fail-closed
        cert_expired = issue_delegation_certificate(
            root_seed32=r_seed,
            root_key_id=r_kid,
            delegated_key_id=d1_id,
            delegated_public_key_pem=d1_pem,
            role="runtime",
            not_before_epoch_s=now_s - 7200.0,
            not_after_epoch_s=now_s - 60.0,
            epoch=1,
        )
        exp_res = verify_delegation_certificate(cert_expired, r_pem, now_epoch_s=now_s, trust_store=e1)
        drill_expiration_rejected = (not exp_res["valid"]) and exp_res["reason"] == "delegation_expired"

        # Issue a receipt prior to compromise (pre-compromise anchored) and one post-compromise (unanchored)
        rcpt_pre = build_signed_compute_receipt(
            seed32=d1_seed, key_id=d1_id, requested_backend="zen5_cpu_ort", actual_backend="zen5_cpu_ort",
            hardware_target="Zen5 CPU", active_providers=["CPUExecutionProvider"], fallback_detected=False,
            dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
            source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
            tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="runtime",
        )
        anchor_pre = {sha256_canonical_json(rcpt_pre)}
        rcpt_post = build_signed_compute_receipt(
            seed32=d1_seed, key_id=d1_id, requested_backend="zen5_cpu_ort", actual_backend="zen5_cpu_ort",
            hardware_target="Zen5 CPU", active_providers=["CPUExecutionProvider"], fallback_detected=False,
            dtype="float32", input_sha256="f" * 64, output_sha256="1" * 64,
            source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
            tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="runtime",
        )

        # Drill 3 & 4: Compromised-key emergency recovery & rotation to replacement key d2
        e1_sha = guard.current_state()["epoch_sha256"]
        e2 = build_signed_trust_store_epoch(
            epoch=2,
            prev_trust_store_sha256=e1_sha,
            active_key_id=d2_id,
            keys={
                d1_id: {"key_id": d1_id, "role": "runtime", "status": "COMPROMISED", "public_key_pem": d1_pem},
                d2_id: {"key_id": d2_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": d2_pem},
            },
            signer_seed32=r_seed,
            signer_key_id=r_kid,
        )
        if not guard.apply_epoch(e2)["accepted"]:
            raise RuntimeError("Failed to apply epoch 2 in CHRONOS II drill")
        store2 = {"active_key_id": d2_id, "keys": e2["keys"]}

        drill_compromise_unanchored_rejected = not verify_compute_receipt(rcpt_post, trust_store=store2, verification_purpose="historical_verification")["valid"]
        drill_compromise_anchored_preserved = bool(verify_compute_receipt(
            rcpt_pre, trust_store=store2, verification_purpose="historical_verification", independent_anchor_digests=anchor_pre
        )["valid"])
        drill_old_delegation_blocked = not verify_delegation_certificate(cert_valid, r_pem, now_epoch_s=now_s, trust_store=e2)["valid"]

        cert_d2 = issue_delegation_certificate(
            root_seed32=r_seed,
            root_key_id=r_kid,
            delegated_key_id=d2_id,
            delegated_public_key_pem=d2_pem,
            role="runtime",
            not_before_epoch_s=now_s - 60.0,
            not_after_epoch_s=now_s + 3600.0,
            epoch=2,
        )
        drill_replacement_active = bool(verify_delegation_certificate(cert_d2, r_pem, now_epoch_s=now_s, trust_store=e2)["valid"])

        # Drill 5: Backup & isolated restore drill (with signed manifest), plus rollback rejection on restored guard!
        bk_db = tdir / "backup" / "trust_backup.sqlite3"
        bk_man = tdir / "backup" / "backup_manifest.json"
        rst_db = tdir / "isolated_restore" / "restored_trust.sqlite3"
        backup_sqlite_with_manifest(guard_db, bk_db, bk_man, signer_seed32=r_seed, signer_key_id=r_kid)
        rst_res = restore_and_verify_backup(bk_db, bk_man, rst_db, verify_public_key_pem=r_pem)
        restored_guard = TrustStoreRollbackGuard(rst_db, r_pem)
        restored_state = restored_guard.current_state()
        rollback_rejected_after_restore = not restored_guard.apply_epoch(e1)["accepted"]

        drill_backup_restore = (
            bool(rst_res.get("restored"))
            and int(restored_state.get("epoch", 0)) == 2
            and restored_state.get("epoch_sha256") == guard.current_state().get("epoch_sha256")
            and rollback_rejected_after_restore
        )

        # Drill 8: Tampered backup manifest must be rejected by Ed25519 signature check!
        tampered_man = tdir / "backup" / "tampered_manifest.json"
        man_obj = json.loads(bk_man.read_text(encoding="utf-8"))
        man_obj["bytes"] = int(man_obj["bytes"]) + 1
        tampered_man.write_text(json.dumps(man_obj), encoding="utf-8")
        tampered_rst_res = restore_and_verify_backup(
            bk_db, tampered_man, tdir / "isolated_restore" / "bad_restore.sqlite3", verify_public_key_pem=r_pem
        )
        drill_tampered_backup_rejected = (not bool(tampered_rst_res.get("restored"))) and (
            tampered_rst_res.get("reason") == "invalid_backup_manifest_signature"
        )

        # Drill 9: Delegation certificate with spoofed key_id must be rejected!
        spoof_cert = dict(cert_valid)
        spoof_cert["delegated_key_id"] = "0000000000000000"
        drill_delegation_kid_spoof_rejected = not verify_delegation_certificate(
            spoof_cert, r_pem, now_epoch_s=now_s, trust_store=e1
        )["valid"]

    passed = (
        drill_valid_delegation
        and drill_expiration_rejected
        and drill_compromise_unanchored_rejected
        and drill_compromise_anchored_preserved
        and drill_old_delegation_blocked
        and drill_replacement_active
        and drill_backup_restore
        and drill_tampered_backup_rejected
        and drill_delegation_kid_spoof_rejected
    )
    rep = {
        "protocol": "ZKAEDI-EXOMARTYRIA-CHRONOS-II-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed,
        "drills": {
            "delegation_valid_window_accepted": drill_valid_delegation,
            "delegation_expired_rejected": drill_expiration_rejected,
            "compromised_unanchored_receipt_rejected": drill_compromise_unanchored_rejected,
            "compromised_precompromise_anchored_verified": drill_compromise_anchored_preserved,
            "compromised_delegation_revoked_live": drill_old_delegation_blocked,
            "emergency_replacement_key_delegation_active": drill_replacement_active,
            "isolated_backup_restore_and_rollback_guard_intact": drill_backup_restore,
            "tampered_backup_manifest_rejected": drill_tampered_backup_rejected,
            "delegation_key_id_spoof_rejected": drill_delegation_kid_spoof_rejected,
        },
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    if out_report is not None:
        _atomic_write_json(Path(out_report).resolve(), rep)
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI EXOMARTYRIA CHRONOS II Recovery Drills")
    parser.add_argument(
        "--out-report",
        default=str(REPO_ROOT / "reports" / "EXOMARTYRIA_RELEASE" / "CHRONOS_II_RECOVERY_DRILL_REPORT.json"),
    )
    args = parser.parse_args()
    rep = run_chronos_ii_drills(Path(args.out_report))
    print(json.dumps(rep, indent=2))
    return 0 if rep.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
