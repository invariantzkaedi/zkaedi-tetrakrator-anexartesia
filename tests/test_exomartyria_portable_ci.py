#!/usr/bin/env python3
"""ZKAEDI EXOMARTYRIA — Portable Multi-Arch Source Reproduction Suite (x86_64 + aarch64 + Windows)."""

from __future__ import annotations

import os
from pathlib import Path
import platform
import shutil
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
from zkaedi_exomartyria_orthotes import verify_and_load_external_corpus, _eval_python_case  # noqa: E402
from zkaedi_exomartyria_persistence import DurableGroupCommitJournal  # noqa: E402
from zkaedi_exomartyria_trust import run_chronos_ii_drills  # noqa: E402
from zkaedi_tetrakrator_receipts import (  # noqa: E402
    RECEIPT_SCHEMA_VERSION_V1_1,
    build_signed_compute_receipt,
    generate_ephemeral_test_keypair,
)


class TestExomartyriaPortableCI(unittest.TestCase):
    """Cross-architecture source reproduction tests for x86_64, ARM64 (aarch64), and Windows."""

    def test_chronos_ii_delegation_compromise_and_backup_restore(self) -> None:
        rep = run_chronos_ii_drills()
        self.assertTrue(rep["passed"], f"CHRONOS II drill failed: {rep}")
        for k, v in rep["drills"].items():
            self.assertTrue(v, f"Drill failed: {k}")

    def test_metron_iv_durable_group_commit_and_backpressure(self) -> None:
        seed, _pub, pem, kid = generate_ephemeral_test_keypair("ci_metron4")
        with tempfile.TemporaryDirectory() as td:
            with DurableGroupCommitJournal(Path(td) / "ci_wal.sqlite3", max_age_s=600.0, max_queue_size=2) as j:
                rcpts = [
                    build_signed_compute_receipt(
                        seed32=seed, key_id=kid, requested_backend="zen5_cpu_ort", actual_backend="zen5_cpu_ort",
                        hardware_target=f"Portable-{platform.machine()}", active_providers=["CPUExecutionProvider"],
                        fallback_detected=False, dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
                        source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                        tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
                        receipt_id=f"m4ci_{i}", request_nonce=f"n4ci_{i:04x}",
                    )
                    for i in range(4)
                ]
                # Backpressure guard
                self.assertTrue(j.enqueue(rcpts[0], "eff_0", {"i": 0})["accepted"])
                self.assertTrue(j.enqueue(rcpts[1], "eff_1", {"i": 1})["accepted"])
                bp = j.enqueue(rcpts[2], "eff_2", {"i": 2})
                self.assertFalse(bp["accepted"])
                self.assertFalse(bp["acknowledged"])
                flushed = j.flush_pending(public_key_pem=pem, allowed_roles=("ephemeral_test",))
                self.assertEqual(len(flushed), 2)
                self.assertTrue(all(r["acknowledged"] for r in flushed))

                # Batch commit containing 1 replay + 1 fresh receipt isolates only replay via SAVEPOINT
                mixed = j.commit_batch(
                    [(rcpts[0], "eff_dup", {"i": 0}), (rcpts[3], "eff_3", {"i": 3})],
                    public_key_pem=pem,
                    allowed_roles=("ephemeral_test",),
                )
                self.assertFalse(mixed[0]["committed"])
                self.assertTrue(mixed[1]["committed"])
                self.assertTrue(mixed[1]["acknowledged"])
                integ = j.verify_integrity()
                self.assertEqual(integ["synchronous"], 2)
                self.assertEqual(integ["integrity_check"].lower(), "ok")
                self.assertEqual(integ["consumed_receipts"], 3)
                self.assertEqual(integ["duplicate_commits"], 0)

    def test_orthotes_iii_external_cpython_corpus_python_eval(self) -> None:
        man, cases = verify_and_load_external_corpus(REPO_ROOT)
        self.assertGreaterEqual(len(cases), 430)
        self.assertEqual(man["license"], "PSF-2.0")
        unexplained = []
        for c in cases:
            ok, _strict, detail = _eval_python_case(c)
            if not ok:
                unexplained.append((c["test_id"], detail))
        self.assertEqual(len(unexplained), 0, f"Unexplained CPython math divergences: {unexplained}")

    def test_stop_gate_on_exported_tools(self) -> None:
        files = sorted(TOOLS_DIR.glob("*.py"))
        res = scan_paths(files)
        self.assertEqual(len(res.violations), 0, f"Stop-Gate violations: {res.violations}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
