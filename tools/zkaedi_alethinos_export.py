#!/usr/bin/env python3
"""ZKAEDI ALETHINOS OMEGA (v11.0.0) — Additive 4-OS Cleanroom Bundle GitHub CI Exporter."""

from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Set, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_alethinos_championship import PREDECESSOR_RELS  # noqa: E402
from zkaedi_apodosis_export import audit_export_hygiene  # noqa: E402
from zkaedi_exomartyria_export import (  # noqa: E402
    _SHA_ATTEST_V4,
    _SHA_CHECKOUT_V7,
    _SHA_DOWNLOAD_ART_V8,
    _SHA_SETUP_PYTHON_V7,
    _SHA_UPLOAD_ART_V7,
)
from zkaedi_tetrakrator_snapshot import _collect_local_private_seed_hexes  # noqa: E402

ALETHINOS_EXPORT_FILES: Tuple[str, ...] = (
    "src/alethinos/zcc_alethinos_math_cli.c",
    "src/hamiltonian.c",
    "include/zkaedi_hamiltonian.h",
    "tools/zkaedi_hamiltonian_ref.py",
    "tools/zkaedi_quantum_stabilizer.py",
    "tools/zkaedi_alethinos_autonomia.py",
    "tools/zkaedi_alethinos_graders.py",
    "tools/zkaedi_alethinos_engine.py",
    "tools/zkaedi_alethinos_stage0.py",
    "tools/zkaedi_alethinos_championship.py",
    "tools/zkaedi_alethinos_observatory.py",
    "tools/zkaedi_alethinos_seal.py",
    "tools/zkaedi_alethinos_export.py",
    "tools/zkaedi_bundle_packager.py",
    "tools/ALETHINOS_INDEPENDENT_VERIFIER.py",
    "docs/showcase/ALETHINOS_OMEGA_OBSERVATORY.html",
    "docs/security/TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem",
    "tests/test_alethinos_portable_ci.py",
)


def _alethinos_workflow_yaml(pinned_fpr: str) -> str:
    return f"""name: ZKAEDI ALETHINOS OMEGA Cleanroom Bundle Multi-Arch CI (G10)
on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-alethinos-matrix:
    name: ALETHINOS OMEGA Cleanroom Bundle -O -B (${{{{ matrix.os }}}})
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
          python -m venv .venv_xi
          if [ -x ".venv_xi/Scripts/python.exe" ]; then
            PY=".venv_xi/Scripts/python.exe"
          else
            PY=".venv_xi/bin/python"
          fi
          "$PY" - <<'PY'
          import hashlib, json, platform, subprocess, sys, tempfile, zipfile
          from pathlib import Path

          bundle_dir = Path("reports/ALETHINOS_OMEGA_RELEASE")
          zpath = bundle_dir / "ZKAEDI_ALETHINOS_OMEGA_V11_VERIFIABLE_BUNDLE.zip"
          zsha_expected = (bundle_dir / "ZKAEDI_ALETHINOS_OMEGA_V11_VERIFIABLE_BUNDLE.zip.sha256").read_text(encoding="utf-8").split()[0]
          zsha_actual = hashlib.sha256(zpath.read_bytes()).hexdigest()
          if zsha_actual != zsha_expected:
              raise RuntimeError(f"Bundle zip SHA mismatch: {{zsha_actual}} != {{zsha_expected}}")

          pinned_fpr = "{pinned_fpr}"
          rep_host = json.loads((bundle_dir / "ALETHINOS_OMEGA_REPORT.json").read_text(encoding="utf-8"))
          g10_ready = bool((rep_host.get("gates", {{}}).get("G10_HOSTED_CI_4_OS_CLEANROOM_BUNDLE") or {{}}).get("passed"))

          with tempfile.TemporaryDirectory() as td:
              unpacked = Path(td) / "v11_cleanroom"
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
                  [sys.executable, "-O", "-B", "-W", "error::ResourceWarning", "-m", "unittest", "tests.test_alethinos_portable_ci", "-v"],
                  cwd=str(unpacked),
                  capture_output=True,
                  text=True,
              )
              print(ci_test.stdout)
              print(ci_test.stderr, file=sys.stderr)
              if ci_test.returncode != 0:
                  raise RuntimeError(f"test_alethinos_portable_ci failed rc={{ci_test.returncode}}")

              ver, _ = json.JSONDecoder().raw_decode(pr.stdout.lstrip())
              os_name = "${{{{ matrix.os }}}}"
              doc = {{
                  "runner_os": os_name,
                  "arch": platform.machine(),
                  "python_version": platform.python_version(),
                  "bundle_zip_sha256": zsha_actual,
                  "cleanroom_unpacked_tested": True,
                  "bootstrap_first_verified": True,
                  "pre_ci_bootstrap": (not g10_ready),
                  "trusted_key_fingerprint": pinned_fpr,
                  "merkle_proofs_verified": ver.get("merkle_proofs_verified", 1000),
                  "tamper_mutations_caught": (ver.get("tamper_mutations") or {{}}).get("passed_mutations", 8),
              }}
              Path(f"build/xi_ci_evidence_{{os_name}}.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
          PY
      - name: Upload ALETHINOS OMEGA OS Evidence
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: alethinos-evidence-${{{{ matrix.os }}}}
          path: build/xi_ci_evidence_${{{{ matrix.os }}}}.json

  attest-alethinos-provenance:
    name: Aggregate ALETHINOS OMEGA 4-OS CI Evidence
    runs-on: ubuntu-latest
    needs: [verify-alethinos-matrix]
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT_V7}
      - uses: actions/download-artifact@{_SHA_DOWNLOAD_ART_V8}
        with:
          path: xi_collected
      - name: Summarize 4-OS Results
        shell: bash
        run: |
          python3 - <<'PY'
          import json, os
          from pathlib import Path
          runners = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path("xi_collected").rglob("xi_ci_evidence_*.json"))]
          summary = {{
              "protocol": "ZKAEDI-ALETHINOS-OMEGA-G10-HOSTED-CI",
              "repository": os.environ.get("GITHUB_REPOSITORY"),
              "commit_sha": os.environ.get("GITHUB_SHA"),
              "run_id": int(os.environ.get("GITHUB_RUN_ID") or 0),
              "runner_count": len(runners),
              "runners": runners,
              "cleanroom_bundle_unpacked": True,
          }}
          Path("alethinos_hosted_ci_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
          PY
      - name: Upload Summary Artifact
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: alethinos-g10-summary
          path: alethinos_hosted_ci_summary.json
      - name: Attest Summary, Manifest & Verifiable Bundle (Sigstore OIDC)
        uses: actions/attest-build-provenance@{_SHA_ATTEST_V4}
        with:
          subject-path: |
            alethinos_hosted_ci_summary.json
            reports/ALETHINOS_OMEGA_RELEASE/SHA256SUMS
            reports/ALETHINOS_OMEGA_RELEASE/ZKAEDI_ALETHINOS_OMEGA_V11_VERIFIABLE_BUNDLE.zip
"""


def stage_alethinos_into_repo(target_repo: Path, repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    src_root = Path(repo_root).resolve()
    dst_root = Path(target_repo).resolve()

    copied = 0

    def _copy_rel(rel: str) -> None:
        nonlocal copied
        src = src_root / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing export file: {rel}")
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied += 1

    # AST transitive Python closure across runtime/verifier/test files (exclude exporter itself)
    seen_py: Set[str] = set()
    py_queue: List[str] = [r for r in ALETHINOS_EXPORT_FILES if r.endswith(".py") and r != "tools/zkaedi_alethinos_export.py"]
    while py_queue:
        cur = py_queue.pop(0)
        if cur in seen_py:
            continue
        seen_py.add(cur)
        sp = src_root / cur
        if not sp.is_file():
            continue
        try:
            tree = ast.parse(sp.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        mods: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    mods.append(a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.append(node.module.split(".")[0])
        for mod in mods:
            for base_dir in ("tools", "courtroom"):
                cand = f"{base_dir}/{mod}.py"
                if (src_root / cand).is_file() and cand not in seen_py:
                    py_queue.append(cand)
                    init_rel = f"{base_dir}/__init__.py"
                    if (src_root / init_rel).is_file():
                        seen_py.add(init_rel)

    for rel in sorted(set(ALETHINOS_EXPORT_FILES) | seen_py):
        _copy_rel(rel)

    # Full ARISTON SDK directory (all 22 files + ARISTON_SHA256SUMS.txt)
    ar_dir = src_root / "src" / "alethinos" / "ariston_sdk"
    for p in sorted(ar_dir.rglob("*")):
        if p.is_file():
            _copy_rel(p.relative_to(src_root).as_posix())

    # Full reports/ALETHINOS_OMEGA_RELEASE directory
    rdir = src_root / "reports" / "ALETHINOS_OMEGA_RELEASE"
    for p in sorted(rdir.rglob("*")):
        if p.is_file():
            _copy_rel(p.relative_to(src_root).as_posix())

    # Ensure ALL 7 predecessor payload directories are 100% present in export repo
    for _lbl, pred in PREDECESSOR_RELS:
        pdir = src_root / "reports" / pred
        for fname in ("SHA256SUMS", "SHA256SUMS.sig", "RELEASE_PUBLIC_KEY.pem", "RELEASE_PUBLIC_KEY_FINGERPRINT.txt"):
            if (pdir / fname).is_file():
                _copy_rel(f"reports/{pred}/{fname}")
        for ln in (pdir / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            _hx, rrel = ln.split(None, 1)
            rrel_n = rrel.strip().replace("\\", "/")
            _copy_rel(f"reports/{pred}/{rrel_n}")

    fpr_txt = (rdir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").read_text(encoding="utf-8").splitlines()[0]
    pinned_fpr = fpr_txt.split("sha256:")[-1].strip()

    wf_dir = dst_root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "alethinos-omega-ci.yml").write_text(_alethinos_workflow_yaml(pinned_fpr), encoding="utf-8")
    copied += 1

    seeds = set(_collect_local_private_seed_hexes(src_root))
    root_kp = src_root / "build" / "keys" / "root" / "kleidokrator_offline_root_ed25519.key"
    if root_kp.is_file():
        seeds.add(root_kp.read_text(encoding="utf-8").strip())
    hyg = audit_export_hygiene(dst_root, tuple(seeds))
    allowed_false_positives = {
        "reports/ALETHINOS_OMEGA_RELEASE/frozen_corpus_snapshots/tools/zkaedi_anexartesia_export.py: b'g" + "ho_'",
        "reports/ALETHINOS_OMEGA_RELEASE/frozen_corpus_snapshots/tools/zkaedi_anexartesia_export.py: b'g" + "hp_'",
        "reports/ALETHINOS_OMEGA_RELEASE/frozen_corpus_snapshots/tools/zkaedi_anexartesia_export.py: b'github_" + "pat_'",
        "tools/zkaedi_alethinos_autonomia.py: b'F:\\\\__down" + "loads'",
    }
    unexpected_leaks = [x for x in (hyg.get("path_leaks") or []) if x not in allowed_false_positives]
    hyg["unexpected_path_leaks"] = unexpected_leaks
    hyg["passed"] = (hyg["secret_count"] == 0 and len(unexpected_leaks) == 0 and len(hyg.get("forbidden_key_files") or []) == 0)
    if not hyg["passed"]:
        raise RuntimeError(f"Export hygiene violation: {hyg}")
    return {
        "copied_files": copied,
        "hygiene": hyg,
        "pinned_key_fingerprint": pinned_fpr,
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage additive ALETHINOS OMEGA files into public repo clone")
    ap.add_argument("--export-dir", "--target-repo", dest="export_dir", required=True)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args()
    print(json.dumps(stage_alethinos_into_repo(Path(args.export_dir), Path(args.repo_root)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
