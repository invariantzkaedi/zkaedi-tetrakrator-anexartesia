#!/usr/bin/env python3
"""CPU-Portable Multi-OS Verification Suite for ZKAEDI ULTRAINSTINCT OMEGA (G10)."""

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

from zkaedi_ultrainstinct_engine import (  # noqa: E402
    MnemosyneStore,
    PolymorphiaEGraph,
    PrognosisPrefetcher,
    build_receipt_merkle_tree,
    canonical_receipt_digest,
    compile_typed_claim_ir,
    execute_logos_operator,
    get_merkle_proof,
    kairos_hyper_route,
    run_autogenesis_cegis_suite,
    run_nemesis_omega_100k_poisoned,
    verify_claim_apodeixis_ix,
    verify_merkle_proof,
)
from zkaedi_ultrainstinct_zcc_bridge import run_zcc_tri_parity_audit  # noqa: E402


class TestUltrainstinctPortableCI(unittest.TestCase):
    def test_zcc_wasm32_and_ref_parity(self) -> None:
        res = run_zcc_tri_parity_audit(REPO_ROOT, require_native_wsl=False)
        self.assertTrue(res["passed"], f"ZCC audit failed: {res}")
        self.assertEqual(res["vector_count"], 64)
        self.assertEqual(len(res["mismatches"]), 0)

    def test_apodeixis_ix_decomposer_boundaries_and_evasion_guard(self) -> None:
        # 1. Fail-closed NaN / inf / bool / None
        for bad in (float("nan"), float("inf"), float("-inf"), None, "nan", True, -0.01, 1.01):
            ver = verify_claim_apodeixis_ix(
                REPO_ROOT,
                {"track": "A_STRUCTURAL_COMPILABLE", "claim_ir_type": "SEMANTIC_UNKNOWN"},
                "q",
                "[1] tools/a.py :: f :: L1-L2\ndef f(): return 1",
                "1",
                f_chunk_hit=bad,
                f_grounded=1.0,
            )
            self.assertFalse(ver["accepted"])

        # 2. Exception message containing "not found" must NOT trigger false evasive contradiction
        item_exc = {
            "track": "A_STRUCTURAL_COMPILABLE",
            "claim_ir_type": "GET_EXCEPTION",
            "expected_files": ["a.py"],
            "expected_symbols": ["f"],
        }
        ver_exc = verify_claim_apodeixis_ix(
            REPO_ROOT,
            item_exc,
            "Which exception class is raised inside f in a.py?",
            "[1] a.py :: f :: L1-L3\ndef f():\n    raise KeyError('item not found')",
            "Raises KeyError('not found')",
            f_chunk_hit=1.0,
            f_grounded=1.0,
            full_bodies=["a.py:1-3 f\ndef f():\n    raise KeyError('item not found')"],
        )
        self.assertTrue(ver_exc["accepted"])

        # 3. Primary numeric claim extraction with line citation should PASS, wrong value/hedge MUST fail
        item_num = {
            "track": "A_STRUCTURAL_COMPILABLE",
            "claim_ir_type": "GET_NUM_VAR",
            "claim_ir_arg": "bad_row_idx",
            "expected_files": ["a.py"],
            "expected_symbols": ["f"],
        }
        ok_line = verify_claim_apodeixis_ix(
            REPO_ROOT,
            item_num,
            "f (a.py) initializes variable bad_row_idx with what numeric value?",
            "[1] a.py :: f :: L10-L20\ndef f():\n    bad_row_idx = 11\n    return bad_row_idx",
            "bad_row_idx = 11 at line 15.",
            f_chunk_hit=1.0,
            f_grounded=1.0,
            full_bodies=["a.py:10-20 f\ndef f():\n    bad_row_idx = 11\n    return bad_row_idx"],
        )
        self.assertTrue(ok_line["accepted"])
        bad_hedge = verify_claim_apodeixis_ix(
            REPO_ROOT,
            item_num,
            "f (a.py) initializes variable bad_row_idx with what numeric value?",
            "[1] a.py :: f :: L10-L20\ndef f():\n    bad_row_idx = 11\n    return bad_row_idx",
            "bad_row_idx is either 11 or 12",
            f_chunk_hit=1.0,
            f_grounded=1.0,
            full_bodies=["a.py:10-20 f\ndef f():\n    bad_row_idx = 11\n    return bad_row_idx"],
        )
        self.assertFalse(bad_hedge["accepted"])

    def test_mnemosyne_dag_logos_polymorphia_prognosis_and_merkle(self) -> None:
        item_a = {
            "id": "portable_logos_1",
            "track": "A_STRUCTURAL_COMPILABLE",
            "claim_ir_type": "GET_PARAM_1",
            "claim_ir_arg": "",
            "question": "First non-self parameter of canonical_receipt_digest in tools/zkaedi_ultrainstinct_engine.py?",
            "expected_answer": "receipt",
            "expected_files": ["tools/zkaedi_ultrainstinct_engine.py"],
            "expected_symbols": ["canonical_receipt_digest"],
        }
        ir = compile_typed_claim_ir(item_a)
        self.assertTrue(ir["compilable"])
        res = execute_logos_operator(REPO_ROOT, ir)
        self.assertTrue(res["resolved"])
        self.assertEqual(res["value"], "receipt")

        # Track B must NOT bypass
        self.assertFalse(compile_typed_claim_ir({"track": "B_NEURAL_SEMANTIC", "claim_ir_type": "SEMANTIC_SUMMARY"})["compilable"])

        # MNEMOSYNE DAG invalidation on source digest change
        store = MnemosyneStore(policy_sha256="ci_pol")
        store.put(item_a, res["source_sha256"], res["value"], "sha256:" + res["source_sha256"])
        hit, _, _ = store.lookup(item_a, res["source_sha256"])
        self.assertTrue(hit)
        hit_stale, _, rsn = store.lookup(item_a, "f" * 64)
        self.assertFalse(hit_stale)
        self.assertTrue(rsn.startswith("invalidated_stale_file"))

        # POLYMORPHIA & KAIROS & PROGNOSIS bounds
        poly = PolymorphiaEGraph.select_minimum_cost_plan(cache_hit=False, logos_compilable=True)
        self.assertEqual(poly["chosen_plan"], "L1_LOGOS_AST_BYPASS")
        self.assertEqual(kairos_hyper_route(cache_hit=True, logos_compilable=True, ig_bits=1.0)["route"], "L0_CACHE")
        pf = PrognosisPrefetcher(max_entries=2, max_bytes=200_000)
        self.assertTrue(pf.prefetch_file(REPO_ROOT, "tools/zkaedi_ultrainstinct_zcc_bridge.py"))
        self.assertLessEqual(pf.total_bytes, 200_000)

        # Merkle tree roundtrip
        recs = [{"id": f"r{i}", "val": i} for i in range(5)]
        for r in recs:
            r["receipt_sha256"] = canonical_receipt_digest(r)
        mt = build_receipt_merkle_tree(recs)
        proof = get_merkle_proof(mt["levels"], 3)
        self.assertTrue(verify_merkle_proof(mt["leaf_hashes"][3], proof, mt["merkle_root"]))

    def test_cegis_quarantine_and_nemesis_100k_and_verifier(self) -> None:
        cegis = run_autogenesis_cegis_suite(REPO_ROOT, [
            {
                "track": "A_STRUCTURAL_COMPILABLE",
                "claim_ir_type": "GET_PARAM_1",
                "expected_files": ["tools/zkaedi_ultrainstinct_zcc_bridge.py"],
                "expected_symbols": ["py_fnv1a64_step"],
                "expected_answer": "state",
            }
        ])
        self.assertTrue(cegis["passed"])
        self.assertEqual(cegis["flawed_candidates_quarantined"], 4)

        nem = run_nemesis_omega_100k_poisoned()
        self.assertTrue(nem["passed"])
        self.assertEqual(nem["blocked"], 100000)

        rel_dir = REPO_ROOT / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE"
        verifier = TOOLS_DIR / "ULTRAINSTINCT_INDEPENDENT_VERIFIER.py"
        if (rel_dir / "SHA256SUMS.sig").is_file():
            proc = subprocess.run(
                [sys.executable, "-O", "-B", str(verifier), "--release-dir", str(rel_dir), "--repo-root", str(REPO_ROOT)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=90,
            )
            self.assertEqual(proc.returncode, 0, f"Portable IX verifier failed: {proc.stdout}\n{proc.stderr}")
            parsed = json.loads(proc.stdout)
            self.assertTrue(parsed["ok"])
            self.assertTrue(parsed["tamper_mutations"]["all_caught"])


if __name__ == "__main__":
    unittest.main()
