#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.1 (SPHRAGIS) — Standalone External Auditor (Public-Key Only)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.dont_write_bytecode = True

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from TETRAKRATOR_V10_1_VERIFY import (  # noqa: E402
    _default_bundle_dir,
    _scan_bundle_for_secrets,
    run_antimartyria_authenticated_meta_verifier,
    verify_tetrakrator_v10_1_bundle,
)


def audit_v10_1_release(bundle_dir: Optional[Path] = None, *, check_legacy_anchors: bool = True) -> Dict[str, Any]:
    bdir = Path(bundle_dir).resolve() if bundle_dir is not None else _default_bundle_dir()
    v10_1 = verify_tetrakrator_v10_1_bundle(bdir, check_openssl=True)
    meta = run_antimartyria_authenticated_meta_verifier(bdir)
    sec_n, sec_findings = _scan_bundle_for_secrets(bdir)

    failed: List[str] = []
    if not v10_1.get("ok"):
        failed.extend(v10_1.get("errors") or ["TETRAKRATOR_V10_1_VERIFY failed"])
    if not meta.get("passed"):
        failed.append("ANTIMARTYRIA authenticated meta-verifier failed")
    if sec_n != 0:
        failed.append(f"Private secrets detected in bundle: {sec_findings}")

    # Optional cross-check of legacy anchors when invoked inside full repo checkout
    legacy: Dict[str, Any] = {}
    repo_candidate = bdir.parent.parent if bdir.name == "TETRAKRATOR_V10_1_RELEASE" else THIS_DIR.parent
    if check_legacy_anchors and (repo_candidate / "tools" / "TETRAKRATOR_VERIFY.py").is_file():
        tools_str = str(repo_candidate / "tools")
        if tools_str not in sys.path:
            sys.path.insert(0, tools_str)
        from TELEIOS_VERIFY import verify_teleios_release  # noqa: E402
        from TETRAKRATOR_VERIFY import run_tetrakrator_meta_verifier, verify_tetrakrator_release  # noqa: E402

        t10 = verify_tetrakrator_release(repo_candidate, check_live_repo_seal=True)
        m10 = run_tetrakrator_meta_verifier(repo_candidate)
        t9 = verify_teleios_release(repo_candidate, check_node_syntax=True, check_live_repo_seal=True)
        legacy = {
            "tetrakrator_v10_0_ok": bool(t10.get("ok")),
            "tetrakrator_v10_0_meta_ok": bool(m10.get("ok")),
            "teleios_v9_ok": bool(t9.get("ok")),
        }
        if not t10.get("ok"):
            failed.extend(t10.get("errors") or ["frozen v10.0 verify failed"])
        if not m10.get("ok"):
            failed.append("frozen v10.0 meta-verifier failed")
        if not t9.get("ok"):
            failed.extend(t9.get("errors") or ["frozen v9.0 verify failed"])

    return {
        "protocol": "ZKAEDI-TETRAKRATOR-V10-1-EXTERNAL-AUDITOR",
        "ok": len(failed) == 0,
        "failed": failed,
        "secret_scan_count": sec_n,
        "tetrakrator_v10_1_verify": v10_1,
        "antimartyria_meta": meta,
        "legacy_anchors": legacy,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI TETRAKRATOR v10.1 Standalone External Auditor")
    parser.add_argument("--bundle-dir", default="")
    parser.add_argument("--bundle-only", action="store_true")
    args = parser.parse_args()
    bdir = Path(args.bundle_dir).resolve() if args.bundle_dir else _default_bundle_dir()
    res = audit_v10_1_release(bdir, check_legacy_anchors=not args.bundle_only)
    print(json.dumps(res, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
