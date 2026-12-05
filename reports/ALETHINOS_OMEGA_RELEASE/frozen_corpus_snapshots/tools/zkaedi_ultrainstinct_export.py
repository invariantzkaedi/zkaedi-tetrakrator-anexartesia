#!/usr/bin/env python3
"""ZKAEDI ULTRAINSTINCT OMEGA — Additive Multi-OS GitHub CI Exporter."""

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

ULTRAINSTINCT_EXPORT_FILES: Tuple[str, ...] = (
    "src/hyperknowledge/zcc_ultrainstinct_kernel.c",
    "tools/zkaedi_ultrainstinct_zcc_bridge.py",
    "tools/zkaedi_ultrainstinct_stage0.py",
    "tools/zkaedi_ultrainstinct_engine.py",
    "tools/zkaedi_ultrainstinct_championship.py",
    "tools/zkaedi_ultrainstinct_observatory.py",
    "tools/zkaedi_ultrainstinct_seal.py",
    "tools/zkaedi_ultrainstinct_export.py",
    "tools/ULTRAINSTINCT_INDEPENDENT_VERIFIER.py",
    "docs/showcase/ULTRAINSTINCT_OMEGA_OBSERVATORY.html",
    "tests/test_ultrainstinct_portable_ci.py",
)


def _ultrainstinct_workflow_yaml() -> str:
    return f"""name: ZKAEDI ULTRAINSTINCT OMEGA Multi-Arch Verification CI (G10)
on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-ultrainstinct-matrix:
    name: ULTRAINSTINCT OMEGA CPU CI -O -B (${{{{ matrix.os }}}})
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
      - name: Run Portable Suite & Optimized Verifier (-O -B)
        shell: bash
        run: |
          set -e
          mkdir -p build
          python -m venv .venv_ix
          if [ -x ".venv_ix/Scripts/python.exe" ]; then
            PY=".venv_ix/Scripts/python.exe"
          else
            PY=".venv_ix/bin/python"
          fi
          "$PY" -O -B -W error::ResourceWarning -m unittest tests.test_ultrainstinct_portable_ci -v
          "$PY" -O -B tools/ULTRAINSTINCT_INDEPENDENT_VERIFIER.py --release-dir reports/ULTRAINSTINCT_OMEGA_RELEASE --repo-root . > build/ix_verify_${{{{ matrix.os }}}}.json
          "$PY" - <<'PY'
          import json, platform
          from pathlib import Path
          os_name = "${{{{ matrix.os }}}}"
          ver = json.loads(Path(f"build/ix_verify_{{os_name}}.json").read_text(encoding="utf-8"))
          if not ver.get("ok"):
              raise RuntimeError(f"Verifier failed on {{os_name}}: {{ver}}")
          doc = {{
              "runner_os": os_name,
              "arch": platform.machine(),
              "python_version": platform.python_version(),
              "scope": "CPU_PORTABLE_AND_MERKLE_ONLY_NO_GPU_LLM",
              "verifier_ok": ver["ok"],
              "hashed_files_checked": ver["hashed_files_checked"],
              "merkle_receipts_verified": ver["merkle_receipts_verified"],
              "tamper_mutations_caught": ver.get("tamper_mutations", {{}}).get("passed_mutations", 0),
          }}
          Path(f"build/ix_ci_evidence_{{os_name}}.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
          PY
      - name: Upload ULTRAINSTINCT OMEGA OS Evidence
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: ultrainstinct-evidence-${{{{ matrix.os }}}}
          path: build/ix_ci_evidence_${{{{ matrix.os }}}}.json

  attest-ultrainstinct-provenance:
    name: Aggregate ULTRAINSTINCT OMEGA 4-OS CI Evidence
    runs-on: ubuntu-latest
    needs: [verify-ultrainstinct-matrix]
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT_V7}
      - uses: actions/download-artifact@{_SHA_DOWNLOAD_ART_V8}
        with:
          path: ix_collected
      - name: Summarize 4-OS Results
        shell: bash
        run: |
          python3 - <<'PY'
          import json, os
          from pathlib import Path
          runners = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path("ix_collected").rglob("ix_ci_evidence_*.json"))]
          summary = {{
              "protocol": "ZKAEDI-ULTRAINSTINCT-OMEGA-G10-HOSTED-CI",
              "repository": os.environ.get("GITHUB_REPOSITORY"),
              "commit_sha": os.environ.get("GITHUB_SHA"),
              "run_id": int(os.environ.get("GITHUB_RUN_ID") or 0),
              "runner_count": len(runners),
              "runners": runners,
              "scope": "CPU_PORTABLE_AND_MERKLE_VERIFICATION_DISTINCT_FROM_RTX5070_GPU",
          }}
          Path("ultrainstinct_hosted_ci_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
          PY
      - name: Upload Summary Artifact
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: ultrainstinct-g10-summary
          path: ultrainstinct_hosted_ci_summary.json
      - name: Attest Summary & Manifest (Sigstore OIDC)
        uses: actions/attest-build-provenance@{_SHA_ATTEST_V4}
        with:
          subject-path: |
            ultrainstinct_hosted_ci_summary.json
            reports/ULTRAINSTINCT_OMEGA_RELEASE/SHA256SUMS
"""


def stage_ultrainstinct_into_repo(target_repo: Path, repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    src_root = Path(repo_root).resolve()
    dst_root = Path(target_repo).resolve()

    copied = 0
    for rel in ULTRAINSTINCT_EXPORT_FILES:
        src = src_root / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing export file: {rel}")
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied += 1

    rdir = src_root / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE"
    for p in sorted(rdir.rglob("*")):
        if p.is_file():
            rel = p.relative_to(src_root).as_posix()
            dst = dst_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst)
            copied += 1

    wf_dir = dst_root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "ultrainstinct-omega-ci.yml").write_text(_ultrainstinct_workflow_yaml(), encoding="utf-8")
    copied += 1

    seeds = set(_collect_local_private_seed_hexes(src_root))
    root_kp = src_root / "build" / "keys" / "root" / "kleidokrator_offline_root_ed25519.key"
    if root_kp.is_file():
        seeds.add(root_kp.read_text(encoding="utf-8").strip())
    hyg = audit_export_hygiene(dst_root, tuple(seeds))
    if not hyg["passed"]:
        raise RuntimeError(f"Export hygiene violation: {hyg}")
    return {"copied_files": copied, "hygiene": hyg, "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage additive ULTRAINSTINCT OMEGA files into public repo clone")
    ap.add_argument("--target-repo", required=True)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args()
    print(json.dumps(stage_ultrainstinct_into_repo(Path(args.target_repo), Path(args.repo_root)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
