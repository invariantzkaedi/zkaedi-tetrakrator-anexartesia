#!/usr/bin/env python3
"""Comprehensive Starter + v12 Contract Unit Tests for ZKAEDI APODEIXIS OMEGA v12.0.0."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from apodeixis_v12.athanasia import (  # noqa: E402
    run_athanasia_xii_mutation_controls,
    verify_all_8_predecessors_strict,
)
from apodeixis_v12.contracts import (  # noqa: E402
    GATES,
    GATES_V12,
    Review,
    Trial,
    adjudicate_claims,
    audit_zip_pre_extraction,
    authenticated_cache_key,
    differential_check,
    freeze_dependencies,
    grade_numeric_strict,
    safe_relative,
    selective_metrics,
    selective_metrics_full,
    verify_bundle_inventory,
    verify_gate_contract,
)
from apodeixis_v12.mnemosyne import run_mnemosyne_xii_qualification  # noqa: E402
from apodeixis_v12.nemesis import run_boss_battles_xii_12, run_nemesis_xii_1m_championship  # noqa: E402
from apodeixis_v12.orthotes import run_orthotes_xii_1000_adversarial_controls  # noqa: E402

D = "a" * 64
E = "b" * 64
ROOT = ["BUNDLE_SHA256SUMS", "BUNDLE_SHA256SUMS.sig"]


class TestGatesV12(unittest.TestCase):
    def setUp(self) -> None:
        self.report = {g: {"passed": True} for g in GATES}
        self.pred = dict.fromkeys(GATES, True)
        self.report_v12 = {g: {"passed": True} for g in GATES_V12}
        self.pred_v12 = dict.fromkeys(GATES_V12, True)

    def test_valid(self) -> None:
        self.assertTrue(verify_gate_contract(self.report, self.pred).accepted)
        self.assertTrue(verify_gate_contract(self.report_v12, self.pred_v12, expected=GATES_V12).accepted)

    def test_fake(self) -> None:
        fake = {f"fake{i}": {"passed": True} for i in range(12)}
        self.assertFalse(verify_gate_contract(fake, self.pred).accepted)
        self.assertFalse(verify_gate_contract(fake, self.pred_v12, expected=GATES_V12).accepted)

    def test_truthy(self) -> None:
        self.report[next(iter(GATES))]["passed"] = "true"
        self.assertFalse(verify_gate_contract(self.report, self.pred).accepted)
        self.report_v12[next(iter(GATES_V12))]["passed"] = 1
        self.assertFalse(verify_gate_contract(self.report_v12, self.pred_v12, expected=GATES_V12).accepted)

    def test_independent_failure(self) -> None:
        self.pred[next(iter(GATES))] = False
        self.assertFalse(verify_gate_contract(self.report, self.pred).accepted)


class TestNumericV12(unittest.TestCase):
    def test_valid(self) -> None:
        self.assertTrue(grade_numeric_strict([42], '{"status":"ok","values":[42]}').accepted)

    def test_invalid_prose(self) -> None:
        for raw in ("not 42", "error: 42", "42 999", "42"):
            with self.subTest(raw=raw):
                self.assertFalse(grade_numeric_strict([42], raw).accepted)

    def test_bad_values(self) -> None:
        for raw in ("true", '"42"', "NaN", "Infinity", "1e999", "0,42"):
            with self.subTest(raw=raw):
                self.assertFalse(grade_numeric_strict([42], f'{{"status":"ok","values":[{raw}]}}').accepted)

    def test_duplicate(self) -> None:
        self.assertFalse(grade_numeric_strict([42], '{"status":"error","status":"ok","values":[42]}').accepted)

    def test_zero_and_tolerance(self) -> None:
        self.assertTrue(grade_numeric_strict([0], '{"status":"ok","values":[1e-13]}').accepted)
        self.assertFalse(grade_numeric_strict([0], '{"status":"ok","values":[1e-5]}').accepted)

    def test_error_status(self) -> None:
        self.assertFalse(grade_numeric_strict([42], '{"status":"error","values":[42]}').accepted)

    def test_oversize(self) -> None:
        self.assertFalse(grade_numeric_strict([42], " " * 65537).accepted)


class TestReviewV12(unittest.TestCase):
    def check(self, reviews: list[Review]) -> bool:
        return adjudicate_claims(frozenset({"c"}), reviews, frozenset({"r1", "r2"}), D, E).accepted

    def test_valid(self) -> None:
        self.assertTrue(self.check([Review(r, "c", D, E, "SUPPORTED", D) for r in ("r1", "r2")]))

    def test_duplicate(self) -> None:
        self.assertFalse(self.check([Review("r1", "c", D, E, "SUPPORTED", D)] * 2))

    def test_dissent(self) -> None:
        self.assertFalse(self.check([Review("r1", "c", D, E, "SUPPORTED", D), Review("r2", "c", D, E, "UNKNOWN", D)]))

    def test_wrong_answer(self) -> None:
        self.assertFalse(self.check([Review("r1", "c", E, E, "SUPPORTED", D)]))

    def test_missing(self) -> None:
        self.assertFalse(self.check([]))

    def test_orthotes_1000_adversarial_controls(self) -> None:
        res = run_orthotes_xii_1000_adversarial_controls()
        self.assertTrue(res["all_passed"], f"ORTHOTES 1000 failed: {res}")
        self.assertEqual(res["adversarial_false_acceptances"], 0)
        self.assertEqual(res["valid_accepted"], 100)


class TestFreezeV12(unittest.TestCase):
    def test_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / "x.py"
            p.write_text("x=1", encoding="utf-8")
            a = freeze_dependencies(root, ["x.py"])
            self.assertEqual(a, freeze_dependencies(root, ["x.py"]))
            p.write_text("x=2", encoding="utf-8")
            self.assertNotEqual(a, freeze_dependencies(root, ["x.py"]))

    def test_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                freeze_dependencies(Path(d), ["../x"])

    def test_collision(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                freeze_dependencies(Path(d), ["x", "X"])

    def test_symlink_or_unprivileged_windows(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / "x").write_text("x", encoding="utf-8")
            try:
                (p / "link").symlink_to(p / "x")
                symlink_made = True
            except OSError:
                symlink_made = False
            if symlink_made:
                with self.assertRaises(ValueError):
                    freeze_dependencies(p, ["link"])
            else:
                # Non-privileged Windows still rejects nonexistent or unsafe relative dependency cleanly
                with self.assertRaises(ValueError):
                    freeze_dependencies(p, ["tools/CON.py"])

    def test_athanasia_mutation_controls_and_8_predecessors(self) -> None:
        mc = run_athanasia_xii_mutation_controls()
        self.assertTrue(mc["all_passed"], f"ATHANASIA mutation controls failed: {mc}")
        preds = verify_all_8_predecessors_strict(REPO_ROOT)
        self.assertEqual(len(preds), 8)


class TestMetricsAndCacheV12(unittest.TestCase):
    def setUp(self) -> None:
        self.ctx = dict.fromkeys(("engine", "model", "corpus", "policy", "schema", "oracle"), D)

    def test_mixed(self) -> None:
        m = selective_metrics([Trial(True, True, True), Trial(True, True, False), Trial(False, False, None)])
        self.assertEqual((m.coverage, m.selective_risk, m.refusal_accuracy), (2 / 3, 0.5, 1.0))

    def test_all_abstain_aurc_undefined(self) -> None:
        trials = [Trial(True, False, None), Trial(False, False, None)]
        m = selective_metrics(trials)
        self.assertEqual(m.coverage, 0)
        self.assertIsNone(m.selective_risk)
        self.assertEqual(m.refusal_accuracy, 1)
        full = selective_metrics_full(trials, confidences=[0.8, 0.2])
        self.assertIsNone(full.accepted_prefix_aurc)
        self.assertIsNone(full.full_coverage_aurc)

    def test_bad_label(self) -> None:
        with self.assertRaises(ValueError):
            selective_metrics([Trial(False, True, True)])

    def test_empty(self) -> None:
        with self.assertRaises(ValueError):
            selective_metrics([])

    def test_cache_stable_and_all_deps(self) -> None:
        k0 = authenticated_cache_key("q", self.ctx)
        self.assertEqual(k0, authenticated_cache_key("q", dict(reversed(list(self.ctx.items())))))
        for k in self.ctx:
            with self.subTest(k=k):
                self.assertNotEqual(k0, authenticated_cache_key("q", {**self.ctx, k: E}))
        with self.assertRaises(ValueError):
            authenticated_cache_key("q", {})

    def test_mnemosyne_xii_qualification(self) -> None:
        res = run_mnemosyne_xii_qualification()
        self.assertTrue(res["passed"], f"MNEMOSYNE XII failed: {res}")


class TestDifferentialAndInventoryV12(unittest.TestCase):
    def test_differential(self) -> None:
        self.assertTrue(differential_check([42], dict.fromkeys(("python", "c99", "wasm32"), [42])).accepted)
        self.assertFalse(differential_check([42], {"python": [42]}).accepted)
        self.assertFalse(differential_check([42], dict.fromkeys(("python", "c99", "wasm32"), [41])).accepted)
        self.assertFalse(differential_check([42], dict.fromkeys(("python", "c99", "wasm32"), [float("nan")])).accepted)

    def test_inventory(self) -> None:
        self.assertTrue(verify_bundle_inventory([*ROOT, "a"], {"a": D}).accepted)
        self.assertFalse(verify_bundle_inventory([*ROOT, "a", "nested/BUNDLE_SHA256SUMS"], {"a": D}).accepted)
        self.assertFalse(verify_bundle_inventory([*ROOT, "../a"], {"../a": D}).accepted)
        self.assertFalse(verify_bundle_inventory([*ROOT, "a", "A"], {"a": D}).accepted)
        self.assertFalse(verify_bundle_inventory(ROOT, {"a": D}).accepted)
        self.assertFalse(safe_relative("tools/CON.py"))

    def test_zip_pre_extraction_rejects_nested_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            zp = Path(td) / "bad.zip"
            with zipfile.ZipFile(zp, "w") as zf:
                zf.writestr("BUNDLE_SHA256SUMS", b"x")
                zf.writestr("BUNDLE_SHA256SUMS.sig", b"y")
                zf.writestr("sub/BUNDLE_SHA256SUMS", b"z")
                zf.writestr("a.py", b"print(1)\n")
            v = audit_zip_pre_extraction(zp, {"a.py": D})
            self.assertFalse(v.accepted)
            self.assertEqual(v.reason, "NESTED_METADATA_FORBIDDEN")

    def test_boss_battles_12(self) -> None:
        bb = run_boss_battles_xii_12()
        self.assertTrue(bb["all_passed"], f"Boss battles failed: {bb}")

    def test_nemesis_1m_smoke_all_8_classes(self) -> None:
        nem = run_nemesis_xii_1m_championship(scale_factor=100)
        self.assertTrue(nem["all_passed"], f"NEMESIS smoke failed: {nem}")
        self.assertEqual(nem["total_surviving_mutants"], 0)

    def test_verifier_safe_rel_path_controls(self) -> None:
        from APODEIXIS_INDEPENDENT_VERIFIER import _is_safe_rel_path  # noqa: PLC0415

        self.assertFalse(_is_safe_rel_path("tools/CON.py"))
        self.assertFalse(_is_safe_rel_path("../etc/passwd"))
        self.assertFalse(_is_safe_rel_path("tools/foo."))
        self.assertFalse(_is_safe_rel_path("tools/foo "))
        self.assertTrue(_is_safe_rel_path("tools/apodeixis_v12/contracts.py"))


if __name__ == "__main__":
    unittest.main()
