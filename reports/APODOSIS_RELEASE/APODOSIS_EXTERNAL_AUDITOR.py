#!/usr/bin/env python3
"""ZKAEDI APODOSIS v11.0.0 — Zero-Trust External Auditor & External Qualification Validator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Dict

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import APODOSIS_INDEPENDENT_VERIFIER as VER  # noqa: E402


def validate_external_submission(submission: Dict[str, Any], schema_doc: Dict[str, Any]) -> Dict[str, Any]:
    req = list(schema_doc.get("required_fields") or [])
    missing = [k for k in req if not submission.get(k)]
    allowed_kinds = set(schema_doc.get("allowed_qualification_kinds") or [])
    kind_ok = str(submission.get("qualification_kind") or "") in allowed_kinds
    sig_ok = bool(submission.get("auditor_signature_hex")) and bool(submission.get("auditor_public_key_pem"))
    return {
        "valid": (len(missing) == 0) and kind_ok and sig_ok,
        "missing_fields": missing,
        "kind_ok": kind_ok,
        "signature_fields_present": sig_ok,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI APODOSIS External Auditor CLI")
    parser.add_argument("--bundle-dir", default="")
    parser.add_argument("--skip-openssl", action="store_true")
    parser.add_argument("--verify-external-submission", default="")
    args = parser.parse_args()

    bdir = Path(args.bundle_dir).resolve() if args.bundle_dir else VER._default_bundle_dir()
    ver = VER.verify_apodosis_bundle(bdir, check_openssl=not args.skip_openssl)
    nem = VER.run_nemesis_v_meta_verifier(bdir)
    out: Dict[str, Any] = {
        "protocol": "ZKAEDI-APODOSIS-EXTERNAL-AUDITOR-V1",
        "bundle_dir": str(bdir),
        "bundle_verified": bool(ver.get("ok")),
        "nemesis_v_passed": bool(nem.get("passed")),
        "nemesis_v_caught": f"{nem.get('mutations_caught')}/{nem.get('total_mutations')}",
        "checks": ver.get("checks"),
        "errors": ver.get("errors"),
    }
    if args.verify_external_submission:
        sub_p = Path(args.verify_external_submission).resolve()
        sub = json.loads(sub_p.read_text(encoding="utf-8"))
        sch_p = bdir / "auditor_handoff" / "EXTERNAL_EVIDENCE_SCHEMA.json"
        if not sch_p.is_file():
            sch_p = bdir / "EXTERNAL_EVIDENCE_SCHEMA.json"
        sch = json.loads(sch_p.read_text(encoding="utf-8"))
        out["external_submission_validation"] = validate_external_submission(sub, sch)
        ok = bool(ver.get("ok")) and bool(nem.get("passed")) and bool(out["external_submission_validation"]["valid"])
    else:
        ok = bool(ver.get("ok")) and bool(nem.get("passed"))
    out["ok"] = ok
    print(json.dumps(out, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
