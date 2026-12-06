"""Cleanroom-portable CI unittest suite for ZKAEDI APODEIXIS OMEGA (v12.0.0)."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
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
from apodeixis_v12.autonomia import (  # noqa: E402
    run_akribeia_xii_20k_suite,
    run_autonomia_xii_100k_differential,
)
from apodeixis_v12.contracts import (  # noqa: E402
    GATES_V12,
    Review,
    Trial,
    adjudicate_claims,
    audit_zip_pre_extraction,
    authenticated_cache_key,
    differential_check,
    freeze_dependencies,
    grade_numeric_strict,
    selective_metrics_full,
    verify_bundle_inventory,
    verify_gate_contract,
)
from apodeixis_v12.mnemosyne import MnemosyneXIIStore  # noqa: E402
from apodeixis_v12.nemesis import run_boss_battles_xii_12  # noqa: E402
from apodeixis_v12.orthotes import run_orthotes_xii_1000_adversarial_controls  # noqa: E402

D = "a" * 64
E = "b" * 64


class TestApodeixisV12PortableCI(unittest.TestCase):
    """Cross-OS (Linux x64/ARM64, Windows, macOS) x Python 3.12/3.13 cleanroom verification."""

    def test_gate_and_numeric_contracts(self) -> None:
        rep = {g: {"passed": True} for g in GATES_V12}
        pred = dict.fromkeys(GATES_V12, True)
        self.assertTrue(verify_gate_contract(rep, pred, expected=GATES_V12).accepted)
        self.assertFalse(verify_gate_contract({**rep, "EXTRA": {"passed": True}}, pred, expected=GATES_V12).accepted)

        self.assertTrue(grade_numeric_strict([1.0, 2.0], '{"status":"ok","values":[1.0,2.0]}').accepted)
        self.assertFalse(grade_numeric_strict([1.0], '{"status":"error","values":[1.0]}').accepted)
        self.assertFalse(grade_numeric_strict([1.0], '{"status":"ok","values":[NaN]}').accepted)

    def test_orthotes_and_mnemosyne_portable(self) -> None:
        orth = run_orthotes_xii_1000_adversarial_controls()
        self.assertTrue(orth["all_passed"])
        self.assertEqual(orth["adversarial_false_acceptances"], 0)

        st = MnemosyneXIIStore(max_entries=16, max_total_bytes=65536, default_ttl_s=60.0)
        ctx = dict.fromkeys(("engine", "model", "corpus", "policy", "schema", "oracle"), D)
        key_a = authenticated_cache_key("q_ci", ctx)
        key_b = authenticated_cache_key("q_ci", {**ctx, "oracle": E})
        self.assertNotEqual(key_a, key_b)
        st.put(question="q_ci", context=ctx, value_obj={"v": 42}, evidence_digest=D)
        hit, val, _st = st.get(question="q_ci", context=ctx)
        self.assertTrue(hit)
        self.assertEqual(val, {"v": 42})

        r1 = Review("r1", "claim", D, E, "SUPPORTED", D)
        r2 = Review("r2", "claim", D, E, "SUPPORTED", D)
        self.assertTrue(adjudicate_claims(frozenset({"claim"}), [r1, r2], frozenset({"r1", "r2"}), D, E).accepted)

    def test_selective_metrics_and_inventory_contracts(self) -> None:
        trials = [
            Trial(answerable=True, accepted=True, correct=True),
            Trial(answerable=True, accepted=True, correct=False),
            Trial(answerable=False, accepted=False, correct=None),
        ]
        rep = selective_metrics_full(trials, confidences=[0.95, 0.4, 0.2])
        self.assertEqual(rep.accepted_correct, 1)
        self.assertEqual(rep.accepted_incorrect, 1)
        self.assertEqual(rep.refusal_accuracy, 1.0)
        self.assertIsNotNone(rep.accepted_prefix_aurc)

        with tempfile.TemporaryDirectory() as td:
            zp = Path(td) / "clean.zip"
            data = b"hello_apodeixis_v12"
            h = hashlib.sha256(data).hexdigest()
            with zipfile.ZipFile(zp, "w") as zf:
                zf.writestr("tools/mod.py", data)
                zf.writestr("BUNDLE_SHA256SUMS", b"x")
                zf.writestr("BUNDLE_SHA256SUMS.sig", b"y")
            self.assertTrue(audit_zip_pre_extraction(zp, {"tools/mod.py": h}).accepted)

            zp_nested = Path(td) / "bad_nested.zip"
            with zipfile.ZipFile(zp_nested, "w") as zf:
                zf.writestr("tools/mod.py", data)
                zf.writestr("sub/BUNDLE_SHA256SUMS", b"x")
                zf.writestr("BUNDLE_SHA256SUMS", b"x")
                zf.writestr("BUNDLE_SHA256SUMS.sig", b"y")
            self.assertFalse(audit_zip_pre_extraction(zp_nested, {"tools/mod.py": h, "sub/BUNDLE_SHA256SUMS": hashlib.sha256(b"x").hexdigest()}).accepted)

    def test_boss_battles_akribeia_and_8_predecessors(self) -> None:
        boss = run_boss_battles_xii_12()
        self.assertTrue(boss["all_passed"])
        self.assertEqual(boss["passed_bosses"], 12)

        akr = run_akribeia_xii_20k_suite(count_each=500)
        self.assertTrue(akr["passed"])
        self.assertEqual(akr["invalid_false_acceptances"], 0)

        ath = run_athanasia_xii_mutation_controls()
        self.assertTrue(ath["all_passed"])

        preds = verify_all_8_predecessors_strict(REPO_ROOT)
        self.assertEqual(len(preds), 8)

    def test_portable_differential_wasm_if_node_available(self) -> None:
        node_ok = (shutil.which("node") is not None) or (
            os.name == "nt" and Path("C:/Program Files/nodejs/node.exe").is_file()
        )
        res = run_autonomia_xii_100k_differential(
            REPO_ROOT,
            total_cases=240,
            require_c99=False,
            require_wasm=node_ok,
        )
        self.assertTrue(res["all_passed"])
        self.assertEqual(res["passed"], 240)
        self.assertEqual(res["failed"], 0)
        self.assertTrue(differential_check([1.0], {"python": [1.0], "c99": [1.0], "wasm32": [1.0]}).accepted)

    def test_freeze_dependencies_deterministic(self) -> None:
        digs = freeze_dependencies(REPO_ROOT, ["tools/apodeixis_v12/contracts.py", "build/zcc_apodeixis_v12.wasm"])
        self.assertEqual(len(digs), 2)
        self.assertTrue(all(len(v) == 64 for v in digs.values()))


if __name__ == "__main__":
    unittest.main()
