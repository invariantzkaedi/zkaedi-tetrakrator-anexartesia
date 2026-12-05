#!/usr/bin/env python3
"""ZKAEDI APODOSIS v11.0.0 — Multi-Arch Node-24 SHA-Pinned GitHub Exporter & Audit."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_exomartyria_export import (  # noqa: E402
    _PERSONAL_PATH_NEEDLES,
    _SHA_ATTEST_V4,
    _SHA_CHECKOUT_V7,
    _SHA_DOWNLOAD_ART_V8,
    _SHA_SETUP_PYTHON_V7,
    _SHA_UPLOAD_ART_V7,
)
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_tetrakrator_snapshot import _collect_local_private_seed_hexes, scan_directory_for_private_secrets  # noqa: E402

APODOSIS_EXPORT_FILES: Tuple[str, ...] = (
    "courtroom/case_schema.py",
    "courtroom/courtroom.py",
    "courtroom/invariant_compiler.py",
    "courtroom/release_energy.py",
    "courtroom/stop_gate.py",
    "courtroom/tier_parser.py",
    "tools/zkaedi_logos_ed25519.py",
    "tools/zkaedi_logos_api.py",
    "tools/zkaedi_logos_engine.py",
    "tools/zkaedi_themis_auth.py",
    "tools/zkaedi_tetrakrator_receipts.py",
    "tools/zkaedi_tetrakrator_numerical.py",
    "tools/zkaedi_tetrakrator_economics.py",
    "tools/zkaedi_quad_silicon_engine.py",
    "tools/zkaedi_henosis_grand.py",
    "tools/zkaedi_henosis_runner.py",
    "tools/zkaedi_tetrakrator_snapshot.py",
    "tools/zkaedi_agent_corpus.py",
    "tools/zkaedi_agent_trainer.py",
    "tools/zkaedi_core_agent.py",
    "tools/zkaedi_courtroom_zcc_bridge.py",
    "tools/zkaedi_env.py",
    "tools/zkaedi_episteme.py",
    "tools/zkaedi_hamiltonian_ref.py",
    "tools/zkaedi_metron_championship.py",
    "tools/zkaedi_nous_api.py",
    "tools/zkaedi_nous_engine.py",
    "tools/zkaedi_phronesis.py",
    "tools/zkaedi_pyknosis.py",
    "tools/zkaedi_sophia.py",
    "tools/zkaedi_synergeia.py",
    "tools/zkaedi_teleios_wasm_runtime.py",
    "tools/zkaedi_xdna2_npu_probe.py",
    "tools/zkaedi_tetrakrator_api.py",
    "tools/zkaedi_apodosis_tartarus.py",
    "tools/zkaedi_apodosis_kleidokrator.py",
    "tools/zkaedi_apodosis_autogenesis.py",
    "tools/zkaedi_apodosis_diadochos.py",
    "tools/zkaedi_exomartyria_orthotes.py",
    "tools/APODOSIS_INDEPENDENT_VERIFIER.py",
    "tools/APODOSIS_EXTERNAL_AUDITOR.py",
    "tests/test_apodosis_portable_ci.py",
    "data/external_oracles/cpython_v3_12_8_math_testcases.txt",
    "data/external_oracles/CORPUS_MANIFEST.json",
    "docs/security/TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem",
    "docs/security/KLEIDOKRATOR_OFFLINE_ROOT_PUBLIC_KEY.pem",
)


def _apodosis_workflow_yaml() -> str:
    return f"""name: ZKAEDI APODOSIS v11.0.0 Multi-Arch Verification & Attestation CI
on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-source-and-matrix:
    name: Multi-Arch Source & -O -B (${{{{ matrix.os }}}})
    runs-on: ${{{{ matrix.os }}}}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, ubuntu-24.04-arm, windows-latest, macos-latest]
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT_V7}
      - uses: actions/setup-python@{_SHA_SETUP_PYTHON_V7}
        with:
          python-version: "3.12"
      - name: Install MPFR + GCC on Linux (x86_64 & ARM64)
        if: matrix.os == 'ubuntu-latest' || matrix.os == 'ubuntu-24.04-arm'
        shell: bash
        run: |
          sudo apt-get update
          sudo apt-get install -y libmpfr6 gcc
      - name: Run Isolated Venv + Optimized (-O -B) Portable CI Matrix
        shell: bash
        run: |
          set -e
          python -m venv .venv_ci
          if [ -x ".venv_ci/Scripts/python.exe" ]; then
            PY=".venv_ci/Scripts/python.exe"
          else
            PY=".venv_ci/bin/python"
          fi
          "$PY" -O -B tests/test_apodosis_portable_ci.py > build_portable_ci_${{{{ matrix.os }}}}.json
          "$PY" tests/test_apodosis_portable_ci.py --standard-check-only > /dev/null
      - name: Run C99 AUTOGENESIS III Deterministic Rebuild & ORTHOTES III Check
        shell: bash
        run: |
          set -e
          mkdir -p build
          if [ -x ".venv_ci/Scripts/python.exe" ]; then
            PY=".venv_ci/Scripts/python.exe"
          else
            PY=".venv_ci/bin/python"
          fi
          "$PY" -O -B tools/zkaedi_apodosis_autogenesis.py --out-report build/autogenesis_${{{{ matrix.os }}}}.json
          if [ "${{{{ matrix.os }}}}" = "ubuntu-latest" ] || [ "${{{{ matrix.os }}}}" = "ubuntu-24.04-arm" ]; then
            "$PY" -O -B tools/zkaedi_exomartyria_orthotes.py --output-report build/orthotes_${{{{ matrix.os }}}}.json
          else
            echo '{{"status":"PYTHON_CORPUS_VERIFIED_IN_PORTABLE_CI","mpfr_c_oracle":"LINUX_ONLY"}}' > build/orthotes_${{{{ matrix.os }}}}.json
          fi
      - name: Verify Sealed APODOSIS Bundle When Present
        shell: bash
        run: |
          set -e
          if [ -x ".venv_ci/Scripts/python.exe" ]; then
            PY=".venv_ci/Scripts/python.exe"
          else
            PY=".venv_ci/bin/python"
          fi
          if [ -f "reports/APODOSIS_RELEASE/SHA256SUMS.sig" ]; then
            SKIP_FLAG=""
            if ! openssl pkeyutl -help 2>&1 | grep -q -- "-rawin"; then
              SKIP_FLAG="--skip-openssl"
            fi
            "$PY" -O -B reports/APODOSIS_RELEASE/APODOSIS_INDEPENDENT_VERIFIER.py --bundle-dir reports/APODOSIS_RELEASE $SKIP_FLAG > build/apodosis_verify_${{{{ matrix.os }}}}.json
            "$PY" -O -B reports/APODOSIS_RELEASE/APODOSIS_EXTERNAL_AUDITOR.py --bundle-dir reports/APODOSIS_RELEASE $SKIP_FLAG > build/apodosis_audit_${{{{ matrix.os }}}}.json
          else
            echo '{{"status":"PRE_SEAL_SOURCE_RUN"}}' > build/apodosis_verify_${{{{ matrix.os }}}}.json
          fi
          "$PY" - <<'PY'
          import json, os, platform, sys
          from pathlib import Path
          os_name = "${{{{ matrix.os }}}}"
          doc = {{
              "runner_os": os_name,
              "arch": platform.machine(),
              "python_version": platform.python_version(),
              "isolated_venv": True,
              "optimized_verified": True,
              "portable_ci": json.loads(Path(f"build_portable_ci_{{os_name}}.json").read_text(encoding="utf-8")),
              "autogenesis": json.loads(Path(f"build/autogenesis_{{os_name}}.json").read_text(encoding="utf-8")),
              "orthotes": json.loads(Path(f"build/orthotes_{{os_name}}.json").read_text(encoding="utf-8")),
              "bundle_verify": json.loads(Path(f"build/apodosis_verify_{{os_name}}.json").read_text(encoding="utf-8")),
              "status": "PASS",
          }}
          Path(f"build/runner_evidence_{{os_name}}.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
          PY
      - name: Upload Multi-Arch Runner Evidence
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: apodosis-evidence-${{{{ matrix.os }}}}
          path: build/runner_evidence_${{{{ matrix.os }}}}.json

  attest-apodosis-provenance:
    name: Attest APODOSIS Commit & Release Kit Provenance
    runs-on: ubuntu-latest
    needs: [verify-source-and-matrix]
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT_V7}
      - uses: actions/download-artifact@{_SHA_DOWNLOAD_ART_V8}
        with:
          path: ci_collected
      - name: Build Canonical Multi-Arch Summary
        shell: bash
        run: |
          python3 - <<'PY'
          import hashlib, json, os
          from pathlib import Path
          runners = []
          for p in sorted(Path("ci_collected").rglob("runner_evidence_*.json")):
              runners.append(json.loads(p.read_text(encoding="utf-8")))
          summary = {{
              "protocol": "ZKAEDI-APODOSIS-HOSTED-PROVENANCE-V1",
              "repository": os.environ.get("GITHUB_REPOSITORY"),
              "commit_sha": os.environ.get("GITHUB_SHA"),
              "run_id": int(os.environ.get("GITHUB_RUN_ID") or 0),
              "workflow": os.environ.get("GITHUB_WORKFLOW"),
              "node24_pinned_actions_only": True,
              "runner_count": len(runners),
              "runners": runners,
              "cross_arch_relation": "FUNCTIONAL_EQUIVALENCE_NOT_CROSS_ARCH_BYTE_IDENTITY",
          }}
          Path("apodosis_hosted_ci_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
          PY
      - name: Upload Provenance Summary Artifact
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: apodosis-provenance-summary
          path: apodosis_hosted_ci_summary.json
      - name: Attest Provenance Summary (Sigstore OIDC)
        uses: actions/attest-build-provenance@{_SHA_ATTEST_V4}
        with:
          subject-path: apodosis_hosted_ci_summary.json
      - name: Attest Sealed Auditor Kit Zip When Present
        if: hashFiles('reports/APODOSIS_RELEASE/APODOSIS_EXTERNAL_AUDITOR_KIT.zip') != ''
        uses: actions/attest-build-provenance@{_SHA_ATTEST_V4}
        with:
          subject-path: |
            reports/APODOSIS_RELEASE/APODOSIS_EXTERNAL_AUDITOR_KIT.zip
            reports/APODOSIS_RELEASE/SHA256SUMS
"""


def audit_export_hygiene(export_dir: Path, forbidden_seeds: Tuple[str, ...]) -> Dict[str, Any]:
    root = Path(export_dir).resolve()
    sec = scan_directory_for_private_secrets(root, forbidden_seed_hexes=forbidden_seeds)
    hits: List[str] = []
    key_files: List[str] = []
    files = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        files += 1
        rel_p = p.relative_to(root).as_posix()
        if p.suffix.lower() in (".key", ".pem_priv") or "keys/" in rel_p:
            key_files.append(rel_p)
        if p.suffix.lower() == ".zip":
            continue
        raw = p.read_bytes()
        for pat in _PERSONAL_PATH_NEEDLES:
            if pat in raw:
                hits.append(f"{rel_p}: {pat!r}")
    return {"passed": (sec["secret_count"] == 0 and len(hits) == 0 and len(key_files) == 0), "file_count": files, "secret_count": sec["secret_count"], "path_leaks": hits, "forbidden_key_files": key_files}


def build_apodosis_public_export(repo_root: Path = REPO_ROOT, *, include_sealed_bundle: bool = False, include_predecessor_bundles: bool = True) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    out_dir = root / "build" / "apodosis_public_export"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for rel in APODOSIS_EXPORT_FILES:
        src = root / rel
        if src.is_file():
            dst = out_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)

    if include_predecessor_bundles:
        for bname in ("TETRAKRATOR_V10_1_RELEASE", "ANEXARTESIA_RELEASE", "EXOMARTYRIA_RELEASE"):
            bdir = root / "reports" / bname
            if bdir.is_dir():
                for p in sorted(bdir.iterdir()):
                    if p.is_file() and p.suffix.lower() != ".html":
                        dst = out_dir / "reports" / bname / p.name
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(p, dst)

    if include_sealed_bundle:
        apo_dir = root / "reports" / "APODOSIS_RELEASE"
        for p in sorted(apo_dir.iterdir()):
            if p.is_file():
                dst = out_dir / "reports" / "APODOSIS_RELEASE" / p.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, dst)
        ah = apo_dir / "auditor_handoff"
        if ah.is_dir():
            for p in sorted(ah.iterdir()):
                if p.is_file():
                    dst = out_dir / "reports" / "APODOSIS_RELEASE" / "auditor_handoff" / p.name
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(p, dst)

    wf_dir = out_dir / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "apodosis-v11-verification.yml").write_text(_apodosis_workflow_yaml(), encoding="utf-8")

    seeds = set(_collect_local_private_seed_hexes(root))
    root_kp = root / "build" / "keys" / "root" / "kleidokrator_offline_root_ed25519.key"
    if root_kp.is_file():
        seeds.add(root_kp.read_text(encoding="utf-8").strip())
    hyg = audit_export_hygiene(out_dir, tuple(seeds))
    if not hyg["passed"]:
        raise RuntimeError(f"Export hygiene violation: {hyg}")
    return hyg


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI APODOSIS v11.0.0 Public Exporter")
    parser.add_argument("--include-sealed", action="store_true")
    args = parser.parse_args()
    res = build_apodosis_public_export(include_sealed_bundle=args.include_sealed)
    print(json.dumps(res, indent=2))
    return 0 if res.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
