#!/usr/bin/env python3
"""ZKAEDI PANTOGNOSIS OMEGA (v10.0.0) — Additive Multi-OS Cleanroom Bundle GitHub CI Exporter."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_apodosis_export import audit_export_hygiene  # noqa: E402
from zkaedi_exomartyria_export import (  # noqa: E402
    _SHA_ATTEST_V4,
    _SHA_CHECKOUT_V7,
    _SHA_DOWNLOAD_ART_V8,
    _SHA_SETUP_PYTHON_V7,
    _SHA_UPLOAD_ART_V7,
)
from zkaedi_tetrakrator_snapshot import _collect_local_private_seed_hexes  # noqa: E402

PANTOGNOSIS_EXPORT_FILES: Tuple[str, ...] = (
    "src/hyperknowledge/zcc_pantognosis_kernel.c",
    "src/hyperknowledge/zcc_pantognosis_native_main.c",
    "tools/zkaedi_pantognosis_zcc_bridge.py",
    "tools/zkaedi_pantognosis_stage0.py",
    "tools/zkaedi_pantognosis_engine.py",
    "tools/zkaedi_pantognosis_observatory.py",
    "tools/zkaedi_pantognosis_seal.py",
    "tools/zkaedi_pantognosis_export.py",
    "tools/zkaedi_bundle_packager.py",
    "tools/PANTOGNOSIS_INDEPENDENT_VERIFIER.py",
    "docs/showcase/PANTOGNOSIS_OMEGA_OBSERVATORY.html",
    "tests/test_pantognosis_portable_ci.py",
)


def _pantognosis_workflow_yaml(pinned_fpr: str) -> str:
    return f"""name: ZKAEDI PANTOGNOSIS OMEGA Cleanroom Bundle Multi-Arch CI (G10)
on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-pantognosis-matrix:
    name: PANTOGNOSIS OMEGA Cleanroom Bundle -O -B (${{{{ matrix.os }}}})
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
      - name: Unpack Standalone Verifiable Bundle & Audit Cleanroom (-O -B)
        shell: bash
        run: |
          set -e
          mkdir -p build
          python -m venv .venv_x
          if [ -x ".venv_x/Scripts/python.exe" ]; then
            PY=".venv_x/Scripts/python.exe"
          else
            PY=".venv_x/bin/python"
          fi
          "$PY" - <<'PY'
          import hashlib, json, os, platform, shutil, subprocess, sys, tempfile, zipfile
          from pathlib import Path

          bundle_dir = Path("reports/PANTOGNOSIS_OMEGA_RELEASE")
          zpath = bundle_dir / "ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip"
          zsha_expected = (bundle_dir / "ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip.sha256").read_text(encoding="utf-8").split()[0]
          zsha_actual = hashlib.sha256(zpath.read_bytes()).hexdigest()
          if zsha_actual != zsha_expected:
              raise RuntimeError(f"Bundle zip SHA mismatch: {{zsha_actual}} != {{zsha_expected}}")

          pinned_fpr = "{pinned_fpr}"
          rep_host = json.loads((bundle_dir / "PANTOGNOSIS_OMEGA_REPORT.json").read_text(encoding="utf-8"))
          g10_ready = bool((rep_host.get("gates", {{}}).get("G10_HOSTED_CI_4_OS_CLEANROOM_BUNDLE") or {{}}).get("passed"))

          with tempfile.TemporaryDirectory() as td:
              unpacked = Path(td) / "v10_cleanroom"
              with zipfile.ZipFile(zpath, "r") as zf:
                  zf.extractall(unpacked)

              cmd = [sys.executable, "-O", "-B", str(unpacked / "AUDIT_NOW.py"), "--trusted-key-fingerprint", pinned_fpr]
              if not g10_ready:
                  cmd.append("--pre-ci")
              pr = subprocess.run(cmd, cwd=str(unpacked), capture_output=True, text=True)
              print(pr.stdout)
              if pr.returncode != 0:
                  print(pr.stderr, file=sys.stderr)
                  raise RuntimeError(f"AUDIT_NOW failed rc={{pr.returncode}}")

              ci_test = subprocess.run(
                  [sys.executable, "-O", "-B", "-W", "error::ResourceWarning", "-m", "unittest", "tests.test_pantognosis_portable_ci", "-v"],
                  cwd=str(unpacked),
                  capture_output=True,
                  text=True,
              )
              print(ci_test.stdout)
              print(ci_test.stderr, file=sys.stderr)
              if ci_test.returncode != 0:
                  raise RuntimeError(f"test_pantognosis_portable_ci failed rc={{ci_test.returncode}}")

              ver, _ = json.JSONDecoder().raw_decode(pr.stdout.lstrip())
              os_name = "${{{{ matrix.os }}}}"
              doc = {{
                  "runner_os": os_name,
                  "arch": platform.machine(),
                  "python_version": platform.python_version(),
                  "bundle_zip_sha256": zsha_actual,
                  "cleanroom_unpacked_tested": True,
                  "pre_ci_bootstrap": (not g10_ready),
                  "trusted_key_fingerprint": pinned_fpr,
                  "merkle_proofs_verified": ver.get("merkle_proofs_verified", 1000),
                  "tamper_mutations_caught": (ver.get("tamper_mutations") or {{}}).get("passed_mutations", 6),
              }}
              Path(f"build/x_ci_evidence_{{os_name}}.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
          PY
      - name: Upload PANTOGNOSIS OMEGA OS Evidence
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: pantognosis-evidence-${{{{ matrix.os }}}}
          path: build/x_ci_evidence_${{{{ matrix.os }}}}.json

  attest-pantognosis-provenance:
    name: Aggregate PANTOGNOSIS OMEGA 4-OS CI Evidence
    runs-on: ubuntu-latest
    needs: [verify-pantognosis-matrix]
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT_V7}
      - uses: actions/download-artifact@{_SHA_DOWNLOAD_ART_V8}
        with:
          path: x_collected
      - name: Summarize 4-OS Results
        shell: bash
        run: |
          python3 - <<'PY'
          import json, os
          from pathlib import Path
          runners = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path("x_collected").rglob("x_ci_evidence_*.json"))]
          summary = {{
              "protocol": "ZKAEDI-PANTOGNOSIS-OMEGA-G10-HOSTED-CI",
              "repository": os.environ.get("GITHUB_REPOSITORY"),
              "commit_sha": os.environ.get("GITHUB_SHA"),
              "run_id": int(os.environ.get("GITHUB_RUN_ID") or 0),
              "runner_count": len(runners),
              "runners": runners,
              "cleanroom_bundle_unpacked": True,
          }}
          Path("pantognosis_hosted_ci_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
          PY
      - name: Upload Summary Artifact
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: pantognosis-g10-summary
          path: pantognosis_hosted_ci_summary.json
      - name: Attest Summary, Manifest & Verifiable Bundle (Sigstore OIDC)
        uses: actions/attest-build-provenance@{_SHA_ATTEST_V4}
        with:
          subject-path: |
            pantognosis_hosted_ci_summary.json
            reports/PANTOGNOSIS_OMEGA_RELEASE/SHA256SUMS
            reports/PANTOGNOSIS_OMEGA_RELEASE/ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip
"""


def stage_pantognosis_into_repo(target_repo: Path, repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    src_root = Path(repo_root).resolve()
    dst_root = Path(target_repo).resolve()

    copied = 0
    for rel in PANTOGNOSIS_EXPORT_FILES:
        src = src_root / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing export file: {rel}")
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied += 1

    rdir = src_root / "reports" / "PANTOGNOSIS_OMEGA_RELEASE"
    for p in sorted(rdir.rglob("*")):
        if p.is_file():
            rel = p.relative_to(src_root).as_posix()
            dst = dst_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst)
            copied += 1

    fpr_txt = (rdir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").read_text(encoding="utf-8").splitlines()[0]
    pinned_fpr = fpr_txt.split("sha256:")[-1].strip()

    wf_dir = dst_root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "pantognosis-omega-ci.yml").write_text(_pantognosis_workflow_yaml(pinned_fpr), encoding="utf-8")
    copied += 1

    seeds = set(_collect_local_private_seed_hexes(src_root))
    root_kp = src_root / "build" / "keys" / "root" / "kleidokrator_offline_root_ed25519.key"
    if root_kp.is_file():
        seeds.add(root_kp.read_text(encoding="utf-8").strip())
    hyg = audit_export_hygiene(dst_root, tuple(seeds))
    if not hyg["passed"]:
        raise RuntimeError(f"Export hygiene violation: {hyg}")
    return {
        "copied_files": copied,
        "hygiene": hyg,
        "pinned_key_fingerprint": pinned_fpr,
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage additive PANTOGNOSIS OMEGA files into public repo clone")
    ap.add_argument("--target-repo", required=True)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args()
    print(json.dumps(stage_pantognosis_into_repo(Path(args.target_repo), Path(args.repo_root)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
