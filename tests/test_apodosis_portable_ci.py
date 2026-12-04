#!/usr/bin/env python3
"""ZKAEDI APODOSIS v11.0.0 — Portable Cross-OS & Optimized (-O -B) CI Verification Entrypoint."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_apodosis_autogenesis import run_autogenesis_iii  # noqa: E402
from zkaedi_apodosis_tartarus import run_tartarus_v_suite  # noqa: E402
from zkaedi_exomartyria_orthotes import _eval_python_case, verify_and_load_external_corpus  # noqa: E402
from zkaedi_tetrakrator_numerical import verify_numerical_contract  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="APODOSIS v11.0.0 Portable Multi-OS CI Verification")
    parser.add_argument("--standard-check-only", action="store_true")
    args = parser.parse_args()

    _man, cases = verify_and_load_external_corpus(REPO_ROOT)
    bad = [c["test_id"] for c in cases if not _eval_python_case(c)[0]]
    if bad or len(cases) < 430:
        raise SystemExit(f"External corpus failed: bad={bad} len={len(cases)}")

    num_pos = verify_numerical_contract("float32", [1.0, 2.0, -3.5], [1.0, 2.0, -3.5])
    num_neg = verify_numerical_contract("float32", [1.0, float("nan"), -3.5], [1.0, 2.0, -3.5])
    if not num_pos.get("passed") or num_neg.get("passed"):
        raise SystemExit(f"Numerical contract boundary failed: pos={num_pos} neg={num_neg}")

    tart_res = run_tartarus_v_suite(REPO_ROOT)
    if not tart_res.get("passed"):
        raise SystemExit(f"TARTARUS V 18-control suite failed: {tart_res}")

    auto_res = run_autogenesis_iii()
    if not auto_res.get("passed"):
        raise SystemExit(f"AUTOGENESIS III deterministic build check failed: {auto_res}")

    out = {
        "protocol": "ZKAEDI-APODOSIS-PORTABLE-CI-V1",
        "passed": True,
        "external_corpus_cases": len(cases),
        "numerical_boundary_passed": True,
        "tartarus_controls": f"{tart_res['controls_passed']}/{tart_res['controls_total']}",
        "autogenesis_zip_identical": auto_res["same_target_deterministic_zip"]["byte_identical"],
        "standard_check_only": bool(args.standard_check_only),
    }
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
