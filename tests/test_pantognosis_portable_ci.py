#!/usr/bin/env python3
"""CPU-Portable Multi-OS Verification Suite for ZKAEDI PANTOGNOSIS OMEGA v10.0.0."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_pantognosis_engine import (  # noqa: E402
    MnemosyneStoreX,
    build_complete_merkle_with_all_proofs,
    build_transitive_import_dag,
    compile_raw_query_to_claim_ir,
    detect_semantic_polarity_contradiction,
    execute_logos_x_operator,
    pack_polyglot_evidence_v10,
    resolve_contained_repo_path,
    run_apodeixis_x_negation_suite,
    run_chronos_x_transitive_mutation_suite,
    run_ontologia_peribolos_negative_controls,
    verify_claim_apodeixis_x,
)
from zkaedi_pantognosis_zcc_bridge import (  # noqa: E402
    parse_wasm_export_section,
    run_zcc_pantognosis_parity_audit,
)


class TestPantognosisPortableCI(unittest.TestCase):
    def test_zcc_wasm32_section7_and_72_vectors(self) -> None:
        wasm_p = REPO_ROOT / "reports" / "PANTOGNOSIS_OMEGA_RELEASE" / "zcc_pantognosis_kernel.wasm"
        if not wasm_p.is_file():
            wasm_p = REPO_ROOT / "build" / "zcc_pantognosis_kernel.wasm"
        w_info = parse_wasm_export_section(wasm_p)
        self.assertTrue(w_info["all_exports_present"], f"Missing WASM exports: {w_info}")
        res = run_zcc_pantognosis_parity_audit(REPO_ROOT, require_wasm_exec=True, require_native_exec=False)
        self.assertTrue(res["passed"], f"ZCC parity failed: {res}")
        self.assertEqual(res["vector_count"], 72)
        self.assertEqual(res["wasm32_status"], "PASS")
        self.assertEqual(res["wasm32_matches"], 72)
        self.assertEqual(len(res["mismatches"]), 0)
        self.assertIn(res["native_ubsan_status"], ("PASS", "SKIPPED"))

    def test_apodeixis_x_semantic_contradictions_and_negation_24(self) -> None:
        neg = run_apodeixis_x_negation_suite(REPO_ROOT)
        self.assertTrue(neg["all_passed"], f"APODEIXIS X negation suite failed: {neg}")
        self.assertEqual(neg["total"], 24)

        has_c, reason = detect_semantic_polarity_contradiction(
            "function alpha encrypts payload bytes",
            "function alpha decrypts payload bytes cleanly",
        )
        self.assertTrue(has_c, f"Expected antonym contradiction, got {reason}")

        ok_ver = verify_claim_apodeixis_x(
            REPO_ROOT,
            "In tools/zkaedi_pantognosis_engine.py, how does resolve_contained_repo_path behave?",
            "[1] tools/zkaedi_pantognosis_engine.py :: resolve_contained_repo_path :: L118-L135\ndef resolve_contained_repo_path(root, rel_path): pass",
            "Resolves rel_path strictly inside root without escaping, symlinks out, or absolute paths.",
            f_chunk_hit=1.0,
            f_grounded=1.0,
            full_bodies=[
                "tools/zkaedi_pantognosis_engine.py:118-135 resolve_contained_repo_path\n"
                "def resolve_contained_repo_path(root, rel_path):\n"
                '    """Resolve rel_path strictly inside root without escaping, symlinks out, or absolute paths."""\n'
                "    return root"
            ],
        )
        self.assertTrue(ok_ver["accepted"], f"Expected accepted valid semantic answer, got {ok_ver}")

    def test_ontologia_and_peribolos_negative_controls(self) -> None:
        res = run_ontologia_peribolos_negative_controls(REPO_ROOT)
        self.assertTrue(res["passed"], f"ONTOLOGIA/PERIBOLOS negative controls failed: {res}")
        self.assertTrue(res["ontologia_no_cross_class_fallback"])
        self.assertEqual(res["peribolos_escapes_blocked"], 4)

        with self.assertRaises((PermissionError, ValueError)):
            resolve_contained_repo_path(REPO_ROOT, "../outside.txt")
        with self.assertRaises((PermissionError, ValueError)):
            resolve_contained_repo_path(REPO_ROOT, "C:/Windows/System32/drivers/etc/hosts")

    def test_logos_x_raw_nl_polyglot_python_and_c99(self) -> None:
        q_c = "In src/hyperknowledge/zcc_pantognosis_kernel.c, what C macro constant value is defined for ZCC_ROUTE_ABSTAIN?"
        ir_c = compile_raw_query_to_claim_ir(REPO_ROOT, q_c)
        self.assertTrue(ir_c["compilable"], f"C99 raw NL compile failed: {ir_c}")
        out_c = execute_logos_x_operator(REPO_ROOT, ir_c)
        self.assertTrue(out_c["resolved"], f"C99 raw NL execution failed: {out_c}")
        self.assertEqual(out_c["value"], "4")

        q_py = "In tools/zkaedi_pantognosis_engine.py, first non-self positional parameter name of resolve_contained_repo_path?"
        ir_py = compile_raw_query_to_claim_ir(REPO_ROOT, q_py)
        self.assertTrue(ir_py["compilable"], f"Py raw NL compile failed: {ir_py}")
        out_py = execute_logos_x_operator(REPO_ROOT, ir_py)
        self.assertTrue(out_py["resolved"], f"Py raw NL execution failed: {out_py}")
        self.assertEqual(out_py["value"], "root")

    def test_mnemosyne_x_admission_and_chronos_x_dag(self) -> None:
        store = MnemosyneStoreX(policy_sha256="p" * 64)
        with self.assertRaises(ValueError):
            store.put_authenticated(
                question="q",
                rel_file="tools/zkaedi_pantognosis_engine.py",
                qualified_symbol="resolve_contained_repo_path",
                op="GET_DEFAULT",
                arg="root",
                value="None",
                receipt={"verdict": "UNKNOWN", "accepted": False},
                file_sha_map={"tools/zkaedi_pantognosis_engine.py": "a" * 64},
            )

        dag = build_transitive_import_dag(
            REPO_ROOT,
            ["tools/zkaedi_pantognosis_engine.py", "tools/zkaedi_pantognosis_zcc_bridge.py"],
        )
        self.assertIn("tools/zkaedi_pantognosis_zcc_bridge.py", dag.get("tools/zkaedi_pantognosis_engine.py", set()))

        mut = run_chronos_x_transitive_mutation_suite(
            REPO_ROOT,
            [
                {
                    "id": "m1",
                    "track": "A_STRUCTURAL_COMPILABLE",
                    "question": "In tools/zkaedi_pantognosis_engine.py, first non-self positional parameter name of resolve_contained_repo_path?",
                    "expected_files": ["tools/zkaedi_pantognosis_engine.py"],
                    "expected_symbols": ["resolve_contained_repo_path"],
                },
                {
                    "id": "m2",
                    "track": "A_STRUCTURAL_COMPILABLE",
                    "question": "In tools/zkaedi_pantognosis_zcc_bridge.py, first non-self positional parameter name of parse_wasm_export_section?",
                    "expected_files": ["tools/zkaedi_pantognosis_zcc_bridge.py"],
                    "expected_symbols": ["parse_wasm_export_section"],
                },
            ],
        )
        self.assertEqual(mut["populated"], 2)
        self.assertEqual(mut["mutations_tested"], 2)
        self.assertEqual(mut["invalidated_cleanly"], 2)
        self.assertEqual(mut["stale_acceptances"], 0)
        self.assertEqual(mut["admission_and_isolation_controls"]["passed"], 4)

    def test_holomeria_all_proofs_and_polyglot_pack(self) -> None:
        receipts = [{"id": f"r{i}", "answer_sha256": f"{i:064x}"} for i in range(16)]
        tree = build_complete_merkle_with_all_proofs(receipts)
        self.assertEqual(len(tree["all_proofs"]), 16)
        self.assertEqual(tree["leaf_count"], 16)

        pack = pack_polyglot_evidence_v10(
            REPO_ROOT,
            REPO_ROOT / "build" / "nonexistent_fts.sqlite",
            "What is the responsibility of build_transitive_import_dag in tools/zkaedi_pantognosis_engine.py?",
        )
        self.assertGreaterEqual(pack["block_count"], 1)
        self.assertIn("build_transitive_import_dag", "\n".join(pack["full_chunk_bodies"]))


if __name__ == "__main__":
    unittest.main()
