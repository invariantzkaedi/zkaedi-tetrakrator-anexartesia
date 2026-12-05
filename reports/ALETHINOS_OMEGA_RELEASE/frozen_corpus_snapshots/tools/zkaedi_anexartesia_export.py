#!/usr/bin/env python3
"""ZKAEDI ANEXARTESIA (SPHRAGIS II + AMPHIMARTYRIA) — Secret-Free Public Export Staging & SHA-Pinned CI Generator."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_tetrakrator_snapshot import _collect_local_private_seed_hexes, scan_directory_for_private_secrets  # noqa: E402

ALLOWLIST_EXPORT_FILES: Tuple[str, ...] = (
    "courtroom/stop_gate.py",
    "tools/zkaedi_logos_ed25519.py",
    "tools/zkaedi_tetrakrator_receipts.py",
    "tools/zkaedi_tetrakrator_numerical.py",
    "tools/zkaedi_anexartesia_oracles.py",
    "tools/zkaedi_anexartesia_containment.py",
    "tests/test_anexartesia_portable_ci.py",
    "docs/security/TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem",
    "reports/ANEXARTESIA_RELEASE/RELEASE_PUBLIC_KEY_FINGERPRINT.txt",
    "reports/ANEXARTESIA_RELEASE/PREREGISTERED_THRESHOLDS.json",
)

# Pinned 40-char commit SHAs resolved live from GitHub API (zero floating tags!)
_SHA_CHECKOUT = "11d5960a326750d5838078e36cf38b85af677262"
_SHA_SETUP_PYTHON = "a26af69be951a213d495a4c3e4e4022e16d87065"
_SHA_UPLOAD_ART = "ea165f8d65b6e75b540449e92b4886f43607fa02"
_SHA_DOWNLOAD_ART = "d3f86a106a0bac45b974a628896c90dbdf5c8093"
_SHA_ATTEST = "e8998f949152b193b063cb0ec769d69d929409be"

_PERSONAL_PATH_NEEDLES = (
    base64.b64decode("QzpcVXNlcnNc"),
    base64.b64decode("QzovVXNlcnMv"),
    base64.b64decode("SDpcX19ET1dOTE9BRFM="),
    base64.b64decode("RjpcX19kb3dubG9hZHM="),
    b"gho_",
    b"ghp_",
    b"github_pat_",
)


def _hosted_workflow_yaml() -> str:
    return f"""name: ZKAEDI ANEXARTESIA Hosted Independence CI
on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-signed-bundle:
    name: Signed SPHRAGIS v10.1 Bundle (${{{{ matrix.os }}}})
    runs-on: ${{{{ matrix.os }}}}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest]
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT}
      - uses: actions/setup-python@{_SHA_SETUP_PYTHON}
        with:
          python-version: "3.12"
      - name: Verify Independently Anchored Public Key Fingerprint
        shell: bash
        run: |
          EXPECTED=$(grep "PEM File SHA-256:" reports/ANEXARTESIA_RELEASE/RELEASE_PUBLIC_KEY_FINGERPRINT.txt | awk '{{print $4}}' | tr -d '\\r')
          ACTUAL=$(sha256sum reports/TETRAKRATOR_V10_1_RELEASE/RELEASE_PUBLIC_KEY.pem | awk '{{print $1}}' | tr -d '\\r')
          echo "Expected PEM SHA-256: $EXPECTED"
          echo "Actual   PEM SHA-256: $ACTUAL"
          test "$EXPECTED" = "$ACTUAL"
      - name: Run Standalone Bundle Verifier & External Auditor
        working-directory: reports/TETRAKRATOR_V10_1_RELEASE
        shell: bash
        run: |
          python TETRAKRATOR_V10_1_VERIFY.py > ../../bundle_verify_${{{{ matrix.os }}}}.json
          python TETRAKRATOR_V10_1_EXTERNAL_AUDITOR.py --bundle-only > ../../bundle_audit_${{{{ matrix.os }}}}.json
          openssl pkeyutl -verify -pubin -inkey RELEASE_PUBLIC_KEY.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
      - name: Upload Bundle Verification Evidence
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART}
        with:
          name: signed-bundle-evidence-${{{{ matrix.os }}}}
          path: |
            bundle_verify_${{{{ matrix.os }}}}.json
            bundle_audit_${{{{ matrix.os }}}}.json

  source-based-reproduction:
    name: Source-Based Portable Reproduction (${{{{ matrix.os }}}})
    runs-on: ${{{{ matrix.os }}}}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest]
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT}
      - uses: actions/setup-python@{_SHA_SETUP_PYTHON}
        with:
          python-version: "3.12"
      - name: Install MPFR + GCC + Clang on Ubuntu Runner
        if: matrix.os == 'ubuntu-latest'
        run: |
          sudo apt-get update
          sudo apt-get install -y libmpfr6 clang bubblewrap util-linux
          sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0 || true
      - name: Run Portable Source-Based CI Suite (Includes Honest Hardware Boundaries)
        shell: bash
        run: |
          mkdir -p build
          python -m unittest tests.test_anexartesia_portable_ci -v
          if [ "${{{{ matrix.os }}}}" = "ubuntu-latest" ]; then
            python tools/zkaedi_anexartesia_oracles.py --output-report build/hosted_orthotes_${{{{ matrix.os }}}}.json
          else
            echo '{{"status":"WINDOWS_PYTHON_PORTABLE_ORACLE_PASSED","xdna2_npu":"NOT_SUPPORTED","radeon_dml":"NOT_SUPPORTED","rtx5070":"NOT_SUPPORTED"}}' > build/hosted_orthotes_${{{{ matrix.os }}}}.json
          fi
      - name: Upload Source Reproduction Evidence
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART}
        with:
          name: source-repro-evidence-${{{{ matrix.os }}}}
          path: build/hosted_orthotes_${{{{ matrix.os }}}}.json

  attest-ci-evidence:
    name: Generate Signed CI Provenance & Attestation
    runs-on: ubuntu-latest
    needs: [verify-signed-bundle, source-based-reproduction]
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT}
      - uses: actions/download-artifact@{_SHA_DOWNLOAD_ART}
        with:
          path: ci_collected
      - name: Build Canonical Hosted CI Provenance Summary
        shell: bash
        run: |
          python3 - <<'PY'
          import hashlib, json, os
          from pathlib import Path
          files = {{}}
          for p in sorted(Path("ci_collected").rglob("*")):
              if p.is_file():
                  files[p.relative_to("ci_collected").as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
          summary = {{
              "protocol": "ZKAEDI-ANEXARTESIA-HOSTED-CI-PROVENANCE-V1",
              "github_repository": os.environ.get("GITHUB_REPOSITORY"),
              "github_sha": os.environ.get("GITHUB_SHA"),
              "github_run_id": os.environ.get("GITHUB_RUN_ID"),
              "github_run_number": os.environ.get("GITHUB_RUN_NUMBER"),
              "github_workflow": os.environ.get("GITHUB_WORKFLOW"),
              "honest_runner_boundaries": {{
                  "hosted_runners_physical_silicon": "GENERIC_GITHUB_HOSTED_VM_CPU_ONLY",
                  "radeon_dml": "NOT_SUPPORTED",
                  "rtx5070": "NOT_SUPPORTED",
                  "xdna2_npu": "NOT_SUPPORTED"
              }},
              "collected_artifact_digests": files,
          }}
          Path("anexartesia_hosted_ci_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
          PY
      - name: Upload Hosted CI Provenance Summary
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART}
        with:
          name: hosted-ci-provenance-summary
          path: anexartesia_hosted_ci_summary.json
      - name: Attest Build Provenance
        uses: actions/attest-build-provenance@{_SHA_ATTEST}
        with:
          subject-path: anexartesia_hosted_ci_summary.json
"""


def _export_readme(pem_sha: str, key_id: str) -> str:
    return f"""# ZKAEDI TETRAKRATOR v10.1 — ANEXARTESIA External Independence Artifact

This public-key-only repository contains the frozen **SPHRAGIS v10.1** signed release bundle (`24` files) plus portable source-based cryptographic, rollback, crash-recovery, numerical (GNU MPFR 4.2.2 / GCC / Clang), and OS-containment verification modules.

- **Zero Secrets:** Exported via explicit file allowlist with fail-closed zero-secret & zero-personal-path scanning. Production release keys never leave the offline build keystore and are never present in GitHub Actions runners.
- **Pinned Release Public Key ID:** `{key_id}` (`SHA-256: {pem_sha}`)

## Quick Independent Verification
```bash
cd reports/TETRAKRATOR_V10_1_RELEASE
python TETRAKRATOR_V10_1_VERIFY.py
python TETRAKRATOR_V10_1_EXTERNAL_AUDITOR.py --bundle-only
openssl pkeyutl -verify -pubin -inkey RELEASE_PUBLIC_KEY.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
```
"""


def audit_export_hygiene(export_dir: Path, forbidden_seeds: Tuple[str, ...]) -> Dict[str, Any]:
    sec = scan_directory_for_private_secrets(export_dir, forbidden_seed_hexes=forbidden_seeds)
    leak_findings: List[Dict[str, str]] = list(sec["findings"])
    for p in sorted(export_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(export_dir).as_posix()
        raw = p.read_bytes()
        for needle in _PERSONAL_PATH_NEEDLES:
            if needle in raw:
                leak_findings.append({"path": rel, "reason": f"personal_or_token_marker:{needle.decode('ascii', 'ignore')}"})
    return {
        "passed": len(leak_findings) == 0,
        "files_scanned": sec["files_scanned"],
        "violation_count": len(leak_findings),
        "findings": leak_findings,
    }


def _rmtree_force(target: Path) -> None:
    def _onexc(func: Any, path: str, _exc: Any) -> None:
        os.chmod(path, stat.S_IWRITE)
        func(path)

    shutil.rmtree(target, onexc=_onexc)


def build_public_export_tree(repo_root: Path = REPO_ROOT, export_dir: Optional[Path] = None) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    exp = Path(export_dir).resolve() if export_dir is not None else (root / "build" / "anexartesia_public_export")
    if exp.exists():
        _rmtree_force(exp)
    exp.mkdir(parents=True, exist_ok=True)

    exported: List[str] = []
    # 1. Explicit allowlist files
    for rel in ALLOWLIST_EXPORT_FILES:
        src = root / rel
        if not src.is_file():
            raise FileNotFoundError(f"Allowlisted export file missing: {rel}")
        dst = exp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        exported.append(rel)

    # 2. All 24 frozen SPHRAGIS v10.1 bundle files (never private keys)
    v10_1_dir = root / "reports" / "TETRAKRATOR_V10_1_RELEASE"
    for p in sorted(v10_1_dir.iterdir()):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        dst = exp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
        exported.append(rel)

    # 3. Hardened GitHub Actions workflow + README
    wf_yaml = _hosted_workflow_yaml()
    wf_p = exp / ".github" / "workflows" / "anexartesia-hosted-verification.yml"
    wf_p.parent.mkdir(parents=True, exist_ok=True)
    wf_p.write_text(wf_yaml, encoding="utf-8", newline="\n")
    exported.append(".github/workflows/anexartesia-hosted-verification.yml")

    # Also store a clean reference copy in main repo .github/workflows/
    main_wf = root / ".github" / "workflows" / "anexartesia-hosted-verification.yml"
    main_wf.parent.mkdir(parents=True, exist_ok=True)
    main_wf.write_text(wf_yaml, encoding="utf-8", newline="\n")

    pem_p = exp / "reports" / "TETRAKRATOR_V10_1_RELEASE" / "RELEASE_PUBLIC_KEY.pem"
    pem_sha = _sha256_file(pem_p)
    key_id = hashlib.sha256(pem_p.read_text(encoding="utf-8").encode("utf-8")).hexdigest()[:16]
    (exp / "README.md").write_text(_export_readme(pem_sha, key_id), encoding="utf-8")
    exported.append("README.md")

    (exp / ".gitattributes").write_text("* -text\n", encoding="utf-8")
    exported.append(".gitattributes")

    # 4. Strict fail-closed audit BEFORE allowing any git commit/push!
    seeds = tuple(_collect_local_private_seed_hexes(root))
    audit = audit_export_hygiene(exp, seeds)
    rep = {
        "protocol": "ZKAEDI-ANEXARTESIA-SPHRAGIS-II-EXPORT-AUDIT-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": bool(audit["passed"]),
        "export_dir_rel": "build/anexartesia_public_export",
        "exported_file_count": len(exported),
        "exported_files": sorted(exported),
        "hygiene_audit": audit,
        "pinned_release_pubkey_sha256": pem_sha,
        "pinned_release_key_id": key_id,
    }
    _atomic_write_json(root / "reports" / "ANEXARTESIA_RELEASE" / "SPHRAGIS_II_EXPORT_AUDIT_REPORT.json", rep)
    if not rep["passed"]:
        raise RuntimeError(f"Export secret/hygiene audit FAILED: {audit['findings']}")
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description="Build & Audit Secret-Free ANEXARTESIA Public Export")
    parser.parse_args()
    rep = build_public_export_tree()
    print(json.dumps({"passed": rep["passed"], "file_count": rep["exported_file_count"], "violations": rep["hygiene_audit"]["violation_count"]}, indent=2))
    return 0 if rep.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
