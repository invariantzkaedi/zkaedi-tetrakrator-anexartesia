#!/usr/bin/env python3
"""ZKAEDI APODOSIS v11.0.0 — Single-Command External Auditor Verification Entry Point."""
import json, sys
from pathlib import Path
sys.dont_write_bytecode = True
import APODOSIS_INDEPENDENT_VERIFIER as VER

here = Path(__file__).resolve().parent
res = VER.verify_apodosis_bundle(here, check_openssl=True)
meta = VER.run_nemesis_v_meta_verifier(here)
out = {
    "auditor_kit_verify_ok": res["ok"],
    "nemesis_v_18_of_18": meta["passed"],
    "nemesis_v_mutations": f"{meta.get('mutations_caught')}/{meta.get('total_mutations')}",
    "checks": res["checks"],
    "errors": res["errors"],
}
print(json.dumps(out, indent=2))
raise SystemExit(0 if (res["ok"] and meta["passed"]) else 1)
