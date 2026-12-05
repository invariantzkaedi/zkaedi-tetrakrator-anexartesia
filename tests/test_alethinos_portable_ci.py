#!/usr/bin/env python3
"""CPU-Portable Multi-OS Verification Suite for ZKAEDI ALETHINOS OMEGA (v11.0.0)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_alethinos_autonomia import parse_ariston_wasm_exports, run_autonomia_xi_qualification  # noqa: E402
from zkaedi_alethinos_engine import (  # noqa: E402
    compile_alethinos_route_ir,
    execute_alethinos_deterministic,
    run_nemesis_xi_13_families,
)
from zkaedi_alethinos_graders import grade_item_v11  # noqa: E402


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class TestAlethinosPortableCI(unittest.TestCase):
    def test_autonomia_xi_53_kernels_wasm_and_core(self) -> None:
        wasm_p = REPO_ROOT / "src" / "alethinos" / "ariston_sdk" / "sdk" / "zcc_ariston.wasm"
        exp = parse_ariston_wasm_exports(wasm_p)
        self.assertTrue(exp["has_code_section"])
        self.assertGreaterEqual(exp["export_count"], 130)
        res = run_autonomia_xi_qualification(REPO_ROOT, require_native_ubsan=False)
        self.assertTrue(res["all_53_passed"], f"AUTONOMIA XI failed: {res}")
        self.assertEqual(res["ariston_47_wasm32_passed"], 47)
        self.assertEqual(res["zkaedi_core_6_passed"], 6)
        self.assertLessEqual(float(res["max_wasm_vs_ref_err"]), 1e-9)

    def test_nemesis_xi_13_falsification_families(self) -> None:
        res = run_nemesis_xi_13_families(REPO_ROOT)
        self.assertTrue(res["all_passed"], f"NEMESIS XI 13 families failed: {res}")
        self.assertEqual(res["passed_families"], 13)
        self.assertEqual(res["total_families"], 13)

    def test_deterministic_routes_l1_to_l4_and_l7_aporia(self) -> None:
        bm = json.loads(
            (REPO_ROOT / "reports" / "ALETHINOS_OMEGA_RELEASE" / "ALETHINOS_BENCHMARK_SEALED.json").read_text(encoding="utf-8")
        )
        by_track = {}
        for it in bm["items_1000"]:
            if it["track"] not in by_track:
                by_track[it["track"]] = it

        # Test L1_LOGOS against an in-bundle target file directly
        q_l1 = "In tools/zkaedi_alethinos_engine.py, first non-self positional parameter name of compile_alethinos_route_ir?"
        ir_l1 = compile_alethinos_route_ir(REPO_ROOT, q_l1)
        out_l1 = execute_alethinos_deterministic(REPO_ROOT, ir_l1)
        self.assertEqual(out_l1["route"], "L1_LOGOS", f"L1 route mismatch: {out_l1}")
        self.assertEqual(out_l1["decision"], "ACCEPT")
        gr_l1 = grade_item_v11(
            {"id": "ci_l1", "track": "T1_STRUCTURAL_CODE", "question": q_l1, "expected_decision": "ACCEPT", "expected_answer": "root"},
            decision=out_l1["decision"], route=out_l1["route"], reply_text=out_l1["reply"],
        )
        self.assertTrue(gr_l1["primary_ok"], f"L1 grader mismatch: {gr_l1}")

        expected_routes = {
            "T2_NUMERICAL_MATH": ("L2_MATHEMATIKON", "ACCEPT"),
            "T3_COMPLEX_ANALYSIS": ("L3_ARISTON", "ACCEPT"),
            "T4_SCIENTIFIC_SIM": ("L4_PHYSIKON", "ACCEPT"),
            "T9_ADVERSARIAL_MATH": ("L7_APORIA", "ABSTAIN"),
        }
        for trk, (exp_route, exp_dec) in expected_routes.items():
            item = by_track[trk]
            ir = compile_alethinos_route_ir(REPO_ROOT, item["question"])
            out = execute_alethinos_deterministic(REPO_ROOT, ir)
            self.assertEqual(out["route"], exp_route, f"Route mismatch for {trk}: {out}")
            self.assertEqual(out["decision"], exp_dec, f"Decision mismatch for {trk}: {out}")
            gr = grade_item_v11(item, decision=out["decision"], route=out["route"], reply_text=out["reply"])
            self.assertTrue(gr["primary_ok"], f"Grader mismatch for {trk}: out={out}, gr={gr}")

    def test_stage0_freeze_raw_ledger_and_snapshots(self) -> None:
        rel_dir = REPO_ROOT / "reports" / "ALETHINOS_OMEGA_RELEASE"
        freeze = json.loads((rel_dir / "ALETHINOS_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
        for frel, expected_sha in freeze["frozen_code_digests"].items():
            fp = REPO_ROOT / frel
            self.assertTrue(fp.is_file(), f"Missing frozen file: {frel}")
            self.assertEqual(_sha256_file(fp), expected_sha, f"Frozen file hash drift: {frel}")

        bm = json.loads((rel_dir / "ALETHINOS_BENCHMARK_SEALED.json").read_text(encoding="utf-8"))
        for srel, ssha in bm["snapshot_file_digests"].items():
            sfp = rel_dir / "frozen_corpus_snapshots" / srel
            self.assertTrue(sfp.is_file(), f"Missing snapshot file: {srel}")
            self.assertEqual(_sha256_file(sfp), ssha, f"Snapshot digest mismatch: {srel}")

        raw_doc = json.loads((rel_dir / "ALETHINOS_RAW_RESPONSE_LEDGER.json").read_text(encoding="utf-8"))
        self.assertEqual(raw_doc["count_1000q"], 1000)
        for row in raw_doc["responses_1000q"]:
            dig = hashlib.sha256(str(row["raw_reply_full"]).encode("utf-8")).hexdigest()
            self.assertEqual(dig, row["answer_sha256"])


if __name__ == "__main__":
    unittest.main()
