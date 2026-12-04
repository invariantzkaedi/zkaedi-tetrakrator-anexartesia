#!/usr/bin/env python3
"""ZKAEDI ANEXARTESIA — Portable Source-Based Reproduction Suite for Hosted Ubuntu & Windows CI.
Runs cleanly without local physical GPUs/NPUs or production private keys:
  - Always preserves NOT_SUPPORTED classification on CI runners lacking physical DirectML/RTX/XDNA2 hardware
  - Uses only ephemeral in-memory Ed25519 keys for signing-dependent tests
  - Executes CHRONOS rollback/5-state policy, Merkle batching, MNEMOSYNE II WAL crash recovery,
    ORTHOTES numerical contracts (+ GCC/Clang/MPFR on Linux), TARTARUS OS containment, and Stop-Gate AST checks.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
COURTROOM_DIR = REPO_ROOT / "courtroom"
for _p in (str(TOOLS_DIR), str(COURTROOM_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from stop_gate import scan_paths  # noqa: E402
from zkaedi_anexartesia_containment import run_linux_bwrap_containment_suite, run_windows_containment_suite  # noqa: E402
from zkaedi_anexartesia_oracles import run_orthotes_ii_mpfr_campaign  # noqa: E402
from zkaedi_tetrakrator_numerical import classify_execution_status, verify_numerical_contract  # noqa: E402
from zkaedi_tetrakrator_receipts import (  # noqa: E402
    RECEIPT_SCHEMA_VERSION_V1_1,
    TransactionalEffectJournal,
    TrustStoreRollbackGuard,
    build_merkle_receipt_batch,
    build_signed_compute_receipt,
    build_signed_trust_store_epoch,
    generate_ephemeral_test_keypair,
    sha256_canonical_json,
    verify_compute_receipt,
    verify_merkle_inclusion_proof,
)


class TestAnexartesiaPortableCI(unittest.TestCase):
    """Portable hosted CI test suite verifiable on ubuntu-latest and windows-latest."""

    def test_chronos_rollback_and_five_key_states(self) -> None:
        r_seed, _rp, r_pem, r_kid = generate_ephemeral_test_keypair("ci_root")
        k1_seed, _k1p, k1_pem, k1_id = generate_ephemeral_test_keypair("ci_k1")
        k2_seed, _k2p, k2_pem, k2_id = generate_ephemeral_test_keypair("ci_k2")
        with tempfile.TemporaryDirectory() as td:
            guard = TrustStoreRollbackGuard(Path(td) / "epochs.sqlite3", r_pem)
            e1 = build_signed_trust_store_epoch(
                epoch=1,
                prev_trust_store_sha256="0" * 64,
                active_key_id=k1_id,
                keys={k1_id: {"key_id": k1_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": k1_pem}},
                signer_seed32=r_seed,
                signer_key_id=r_kid,
            )
            res1 = guard.apply_epoch(e1)
            self.assertTrue(res1["accepted"])

            e2 = build_signed_trust_store_epoch(
                epoch=2,
                prev_trust_store_sha256=res1["epoch_sha256"],
                active_key_id=k2_id,
                keys={
                    k1_id: {"key_id": k1_id, "role": "runtime", "status": "RETIRED", "public_key_pem": k1_pem},
                    k2_id: {"key_id": k2_id, "role": "runtime", "status": "COMPROMISED", "public_key_pem": k2_pem},
                },
                signer_seed32=r_seed,
                signer_key_id=r_kid,
            )
            res2 = guard.apply_epoch(e2)
            self.assertTrue(res2["accepted"])
            self.assertFalse(guard.apply_epoch(e1)["accepted"])  # rollback rejected

            # Key downgrade COMPROMISED -> ACTIVE rejected
            e3_bad = build_signed_trust_store_epoch(
                epoch=3,
                prev_trust_store_sha256=res2["epoch_sha256"],
                active_key_id=k2_id,
                keys={
                    k1_id: {"key_id": k1_id, "role": "runtime", "status": "RETIRED", "public_key_pem": k1_pem},
                    k2_id: {"key_id": k2_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": k2_pem},
                },
                signer_seed32=r_seed,
                signer_key_id=r_kid,
            )
            self.assertFalse(guard.apply_epoch(e3_bad)["accepted"])

            store2 = {"active_key_id": k1_id, "keys": e2["keys"]}
            rcpt_ret = build_signed_compute_receipt(
                seed32=k1_seed, key_id=k1_id, requested_backend="zen5_cpu_ort", actual_backend="zen5_cpu_ort",
                hardware_target="Portable CPU", active_providers=["CPUExecutionProvider"], fallback_detected=False,
                dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
                source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="runtime",
            )
            self.assertTrue(verify_compute_receipt(rcpt_ret, trust_store=store2, verification_purpose="historical_verification")["valid"])
            self.assertFalse(verify_compute_receipt(rcpt_ret, trust_store=store2, verification_purpose="new_authorization")["valid"])

            rcpt_comp = build_signed_compute_receipt(
                seed32=k2_seed, key_id=k2_id, requested_backend="zen5_cpu_ort", actual_backend="zen5_cpu_ort",
                hardware_target="Portable CPU", active_providers=["CPUExecutionProvider"], fallback_detected=False,
                dtype="float32", input_sha256="1" * 64, output_sha256="2" * 64,
                source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="runtime",
            )
            self.assertFalse(verify_compute_receipt(rcpt_comp, trust_store=store2, verification_purpose="historical_verification")["valid"])
            self.assertTrue(
                verify_compute_receipt(
                    rcpt_comp,
                    trust_store=store2,
                    verification_purpose="historical_verification",
                    independent_anchor_digests={sha256_canonical_json(rcpt_comp)},
                )["valid"]
            )

    def test_merkle_batch_and_mnemosyne_crash_recovery(self) -> None:
        seed, _pub, pem, kid = generate_ephemeral_test_keypair("ci_merkle")
        items = [{"idx": i, "val": i * 2} for i in range(16)]
        mb = build_merkle_receipt_batch(items, seed, kid)
        for idx, it in enumerate(items):
            self.assertTrue(verify_merkle_inclusion_proof(it, mb["proofs"][idx], mb["merkle_root"], mb["signature"], pem))
        self.assertFalse(verify_merkle_inclusion_proof({"idx": 0, "val": 999}, mb["proofs"][0], mb["merkle_root"], mb["signature"], pem))

        with tempfile.TemporaryDirectory() as td:
            db_p = Path(td) / "ci_effects.sqlite3"
            j1 = TransactionalEffectJournal(db_p, max_age_s=600.0)
            rcpt = build_signed_compute_receipt(
                seed32=seed, key_id=kid, requested_backend="zen5_cpu_ort", actual_backend="zen5_cpu_ort",
                hardware_target="Portable CPU", active_providers=["CPUExecutionProvider"], fallback_detected=False,
                dtype="int64", input_sha256="a" * 64, output_sha256="b" * 64,
                source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
            )
            self.assertTrue(j1.prepare_and_consume(rcpt, "ci_effect_0", {"k": 1}, pem, allowed_roles=("ephemeral_test",))["prepared"])
            del j1
            j2 = TransactionalEffectJournal(db_p, max_age_s=600.0)
            rec = j2.recover_prepared_effects()
            self.assertEqual(len(rec), 1)
            self.assertTrue(rec[0]["newly_applied"])
            # Replay rejected & re-commit is a zero-duplicate no-op!
            self.assertFalse(j2.prepare_and_consume(rcpt, "ci_effect_0", {"k": 1}, pem, allowed_roles=("ephemeral_test",))["prepared"])
            self.assertFalse(j2.commit_prepared_effect(rcpt["receipt_id"])["newly_applied"])
            self.assertEqual(j2.summary()["duplicate_commits"], 0)

    def test_orthotes_oracle_and_linux_or_windows_containment(self) -> None:
        a = (1 << 60) + 12345
        b = (1 << 60) + 12346
        self.assertFalse(verify_numerical_contract("int64", [a], [b])["passed"])
        self.assertEqual(
            classify_execution_status(supported=False, executed=False, tolerance_passed=False, fallback_detected=False),
            "NOT_SUPPORTED",
        )
        bundle = REPO_ROOT / "reports" / "TETRAKRATOR_V10_1_RELEASE"
        if os.name == "nt":
            w_res = run_windows_containment_suite(bundle)
            self.assertTrue(w_res["passed"], f"Windows JobObject containment failed: {w_res}")
        else:
            # On Linux CI, test GNU MPFR 4.2.2 1M oracle + GCC/Clang + bwrap/prlimit containment when available!
            out_m = REPO_ROOT / "build" / "ci_mpfr_report.json"
            if (
                Path("/usr/lib/x86_64-linux-gnu/libmpfr.so.6").exists()
                or Path("/lib/x86_64-linux-gnu/libmpfr.so.6").exists()
                or Path("/usr/lib/aarch64-linux-gnu/libmpfr.so.6").exists()
            ):
                rep = run_orthotes_ii_mpfr_campaign(out_m)
                self.assertTrue(rep["passed"], f"Linux MPFR 1M oracle failed: {rep}")
            if shutil.which("bwrap"):
                l_res = run_linux_bwrap_containment_suite(bundle)
                # Note: GitHub ubuntu-latest AppArmor restricts unprivileged userns; skip strict assert ONLY if bwrap blocked by EPERM
                err_txt = str(l_res)
                if l_res.get("positive_verify_rc") == 0 or not any(
                    tok in err_txt for tok in ("Operation not permitted", "Permission denied", "setting up uid map")
                ):
                    self.assertTrue(l_res["passed"], f"Linux bwrap containment failed: {l_res}")

    def test_stop_gate_on_exported_tools(self) -> None:
        files = sorted(TOOLS_DIR.glob("*.py"))
        res = scan_paths(files)
        self.assertEqual(len(res.violations), 0, f"Stop-Gate violations: {res.violations}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
