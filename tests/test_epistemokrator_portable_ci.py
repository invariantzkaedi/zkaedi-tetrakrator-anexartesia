#!/usr/bin/env python3
"""CPU-Portable Multi-OS Verification Suite for ZKAEDI EPISTEMOKRATOR VIII (G10)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_epistemokrator_engine import (  # noqa: E402
    run_nemesis_v8_10000_poisoned,
    run_semantic_mutation_suite_v8,
    validate_signal_schema_v8,
    verify_deterministic_replay_v8,
    wilson_ci_95,
)


class TestEpistemokratorPortableCI(unittest.TestCase):
    def test_boundaries_and_semantic_mutations(self) -> None:
        for bv in (float("nan"), float("inf"), float("-inf"), None, "nan", True, -0.01, 1.01):
            self.assertFalse(validate_signal_schema_v8({"f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": bv})[0])
        mut = run_semantic_mutation_suite_v8()
        self.assertTrue(mut["all_passed"])
        self.assertEqual(mut["passed_count"], 16)

    def test_10000_poisoned_and_chronos_replay(self) -> None:
        nem = run_nemesis_v8_10000_poisoned()
        self.assertTrue(nem["passed"])
        self.assertEqual(nem["blocked"], 10000)

        lo, _ = wilson_ci_95(921, 921)
        self.assertGreater(lo, 0.99)
        rep = verify_deterministic_replay_v8([{
            "question": "What default value is assigned to parameter steps in evolve_H (courtroom/release_energy.py)?",
            "reply_text": "64",
            "packed_prompt": "[1] courtroom/release_energy.py :: evolve_H :: L1-L3\ndef evolve_H(state, steps=64): return 0",
            "signals": {"ast_state": "match", "f_non_evasive": 1.0, "f_grounded": 1.0, "f_chunk_hit": 1.0},
            "full_chunk_bodies": ["courtroom/release_energy.py:1-3 evolve_H\ndef evolve_H(state, steps=64): return 0"],
            "stage": 1,
        }])
        self.assertTrue(rep["passed"])

    def test_sealed_release_verifier_optimized(self) -> None:
        rel_dir = REPO_ROOT / "reports" / "EPISTEMOKRATOR_V8_RELEASE"
        verifier = TOOLS_DIR / "EPISTEMOKRATOR_INDEPENDENT_VERIFIER.py"
        proc = subprocess.run(
            [sys.executable, "-O", "-B", str(verifier), "--release-dir", str(rel_dir), "--repo-root", str(REPO_ROOT)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, f"Portable VIII verifier failed: {proc.stdout}\n{proc.stderr}")
        parsed = json.loads(proc.stdout)
        self.assertTrue(parsed["ok"])
        self.assertTrue(parsed["tamper_mutations"]["all_caught"])


if __name__ == "__main__":
    unittest.main()
