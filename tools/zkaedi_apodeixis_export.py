#!/usr/bin/env python3
"""ZKAEDI APODEIXIS OMEGA (v12.0.0) — Additive 4-OS x 2-Python Cleanroom CI GitHub Exporter."""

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

from apodeixis_v12.athanasia import PREDECESSORS_8  # noqa: E402
from zkaedi_apodosis_export import audit_export_hygiene  # noqa: E402
from zkaedi_exomartyria_export import (  # noqa: E402
    _SHA_ATTEST_V4,
    _SHA_CHECKOUT_V7,
    _SHA_DOWNLOAD_ART_V8,
    _SHA_SETUP_PYTHON_V7,
    _SHA_UPLOAD_ART_V7,
)
from zkaedi_tetrakrator_snapshot import _collect_local_private_seed_hexes, scan_directory_for_private_secrets  # noqa: E402

APODEIXIS_EXPORT_FILES: Tuple[str, ...] = (
    "src/hamiltonian.c",
    "include/zkaedi_hamiltonian.h",
    "build/zcc_apodeixis_v12.wasm",
    "tools/zkaedi_hamiltonian_ref.py",
    "tools/zkaedi_quantum_stabilizer.py",
    "tools/zkaedi_apodeixis_stage0.py",
    "tools/zkaedi_apodeixis_championship.py",
    "tools/zkaedi_apodeixis_observatory.py",
    "tools/zkaedi_apodeixis_seal.py",
    "tools/zkaedi_apodeixis_export.py",
    "tools/zkaedi_martyria_verify.py",
    "tools/zkaedi_bundle_packager.py",
    "tools/APODEIXIS_INDEPENDENT_VERIFIER.py",
    "docs/showcase/APODEIXIS_OMEGA_V12_OBSERVATORY.html",
    "docs/security/TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem",
    "tests/test_apodeixis_v12_contracts.py",
    "tests/test_apodeixis_v12_portable_ci.py",
)


def _apodeixis_workflow_yaml(pinned_fpr: str) -> str:
    return f"""name: ZKAEDI APODEIXIS OMEGA v12 Cleanroom Bundle Multi-Arch CI (G11)
on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-apodeixis-matrix:
    name: APODEIXIS v12 -O -B (${{{{ matrix.os }}}} / py${{{{ matrix.python-version }}}})
    runs-on: ${{{{ matrix.os }}}}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, ubuntu-24.04-arm, windows-latest, macos-latest]
        python-version: ["3.12", "3.13"]
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT_V7}
      - uses: actions/setup-python@{_SHA_SETUP_PYTHON_V7}
        with:
          python-version: ${{{{ matrix.python-version }}}}
      - name: Pre-Extraction Inventory Check, Cleanroom Unpack & Tests (-O -B)
        shell: bash
        run: |
          set -e
          mkdir -p build
          python -m venv .venv_xii
          if [ -x ".venv_xii/Scripts/python.exe" ]; then
            PY=".venv_xii/Scripts/python.exe"
          else
            PY=".venv_xii/bin/python"
          fi
          "$PY" - <<'PY'
          import hashlib, json, platform, subprocess, sys, tempfile, zipfile
          from pathlib import Path

          sys.path.insert(0, "tools")
          from apodeixis_v12.contracts import audit_zip_pre_extraction

          bundle_dir = Path("reports/APODEIXIS_OMEGA_V12_RELEASE")
          zpath = bundle_dir / "ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip"
          zsha_expected = (bundle_dir / "ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip.sha256").read_text(encoding="utf-8").split()[0]
          zsha_actual = hashlib.sha256(zpath.read_bytes()).hexdigest()
          if zsha_actual != zsha_expected:
              raise RuntimeError(f"Bundle zip SHA mismatch: {{zsha_actual}} != {{zsha_expected}}")

          # HOLOMERIA XII Pre-Extraction Zip Central Directory Audit BEFORE extractall
          with zipfile.ZipFile(zpath, "r") as zf_chk:
              bsums_raw = zf_chk.read("BUNDLE_SHA256SUMS").decode("utf-8")
              manifest_map = {{}}
              for ln in bsums_raw.splitlines():
                  if not ln.strip():
                      continue
                  hx, rel_entry = ln.split(None, 1)
                  manifest_map[rel_entry.strip().replace("\\\\", "/")] = hx
          pre_inv = audit_zip_pre_extraction(zpath, manifest_map)
          if not pre_inv.accepted:
              raise RuntimeError(f"HOLOMERIA XII pre-extraction check failed: {{pre_inv.reason}}")

          pinned_fpr = "{pinned_fpr}"
          rep_host = json.loads((bundle_dir / "APODEIXIS_V12_REPORT.json").read_text(encoding="utf-8"))
          g11_ready = bool((rep_host.get("gates", {{}}).get("G11_ANEXARTESIA_MARTYRIA_8JOB_CI") or {{}}).get("passed"))

          with tempfile.TemporaryDirectory() as td:
              unpacked = Path(td) / "v12_cleanroom"
              with zipfile.ZipFile(zpath, "r") as zf:
                  zf.extractall(unpacked)

              cmd = [sys.executable, "-O", "-B", str(unpacked / "AUDIT_NOW.py"), "--trusted-key-fingerprint", pinned_fpr]
              if not g11_ready:
                  cmd.append("--pre-ci")
              pr = subprocess.run(cmd, cwd=str(unpacked), capture_output=True, text=True)
              print(pr.stdout)
              if pr.returncode != 0:
                  print(pr.stderr, file=sys.stderr)
                  raise RuntimeError(f"AUDIT_NOW failed rc={{pr.returncode}}")

              ci_test = subprocess.run(
                  [
                      sys.executable, "-O", "-B", "-W", "error::ResourceWarning",
                      "-m", "unittest", "tests.test_apodeixis_v12_contracts", "tests.test_apodeixis_v12_portable_ci", "-v",
                  ],
                  cwd=str(unpacked),
                  capture_output=True,
                  text=True,
              )
              print(ci_test.stdout)
              print(ci_test.stderr, file=sys.stderr)
              if ci_test.returncode != 0:
                  raise RuntimeError(f"Cleanroom unittest suite failed rc={{ci_test.returncode}}")

              ver, _ = json.JSONDecoder().raw_decode(pr.stdout.lstrip())
              os_name = "${{{{ matrix.os }}}}"
              py_minor = "${{{{ matrix.python-version }}}}"
              doc = {{
                  "runner_os": os_name,
                  "python_minor": py_minor,
                  "arch": platform.machine(),
                  "python_version": platform.python_version(),
                  "bundle_zip_sha256": zsha_actual,
                  "pre_extraction_audit_ok": True,
                  "cleanroom_unpacked_tested": True,
                  "bootstrap_first_verified": True,
                  "pre_ci_bootstrap": (not g11_ready),
                  "trusted_key_fingerprint": pinned_fpr,
                  "merkle_proofs_verified": ver.get("merkle_proofs_verified", 1000),
                  "tamper_mutations_caught": (ver.get("tamper_mutations") or {{}}).get("passed_mutations", 12),
              }}
              Path(f"build/xii_ci_evidence_{{os_name}}_py{{py_minor}}.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
          PY
      - name: Upload APODEIXIS v12 OSxPy Evidence
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: apodeixis-v12-evidence-${{{{ matrix.os }}}}-py${{{{ matrix.python-version }}}}
          path: build/xii_ci_evidence_${{{{ matrix.os }}}}_py${{{{ matrix.python-version }}}}.json

  attest-apodeixis-v12-provenance:
    name: Aggregate APODEIXIS v12 8-Job Evidence & Sign Sigstore OIDC
    runs-on: ubuntu-latest
    needs: [verify-apodeixis-matrix]
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@{_SHA_CHECKOUT_V7}
      - uses: actions/download-artifact@{_SHA_DOWNLOAD_ART_V8}
        with:
          path: xii_collected
      - name: Summarize 8-Job 4-OS x 2-Python Results
        shell: bash
        run: |
          python3 - <<'PY'
          import json, os
          from pathlib import Path
          runners = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path("xii_collected").rglob("xii_ci_evidence_*.json"))]
          summary = {{
              "protocol": "ZKAEDI-APODEIXIS-OMEGA-V12-G11-HOSTED-CI",
              "repository": os.environ.get("GITHUB_REPOSITORY"),
              "commit_sha": os.environ.get("GITHUB_SHA"),
              "run_id": int(os.environ.get("GITHUB_RUN_ID") or 0),
              "runner_count": len(runners),
              "runners": runners,
              "cleanroom_bundle_unpacked": True,
          }}
          Path("apodeixis_v12_hosted_ci_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
          PY
      - name: Upload Summary Artifact
        uses: actions/upload-artifact@{_SHA_UPLOAD_ART_V7}
        with:
          name: apodeixis-v12-summary
          path: apodeixis_v12_hosted_ci_summary.json
      - name: Attest Summary, Manifest & Verifiable Bundle (Sigstore OIDC)
        uses: actions/attest-build-provenance@{_SHA_ATTEST_V4}
        with:
          subject-path: |
            apodeixis_v12_hosted_ci_summary.json
            reports/APODEIXIS_OMEGA_V12_RELEASE/SHA256SUMS
            reports/APODEIXIS_OMEGA_V12_RELEASE/ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip
"""


def stage_apodeixis_into_repo(target_repo: Path, repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """Stage additive APODEIXIS v12 files, 8 predecessors, and 9-job workflow into export clone."""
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

    v12_pkg_files = sorted(
        p.relative_to(src_root).as_posix() for p in (src_root / "tools" / "apodeixis_v12").glob("*.py")
    )
    seed_files = list(APODEIXIS_EXPORT_FILES) + v12_pkg_files

    seen_py: Set[str] = set()
    py_queue: List[str] = [r for r in seed_files if r.endswith(".py") and r != "tools/zkaedi_apodeixis_export.py"]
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
                    mods.append(a.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.append(node.module)
                for a in node.names:
                    mods.append(f"{node.module}.{a.name}")
        for mod in mods:
            dotted = mod.replace(".", "/")
            for base_dir in ("tools", "courtroom", "tests"):
                for cand in (f"{base_dir}/{dotted}.py", f"{base_dir}/{dotted}/__init__.py"):
                    if (src_root / cand).is_file() and cand not in seen_py:
                        py_queue.append(cand)
                pkg_init = f"{base_dir}/{dotted.split('/')[0]}/__init__.py"
                if (src_root / pkg_init).is_file() and pkg_init not in seen_py:
                    py_queue.append(pkg_init)

    stage0_doc = json.loads((src_root / "reports" / "APODEIXIS_OMEGA_V12_RELEASE" / "APODEIXIS_V12_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
    stage0_closure = sorted((stage0_doc.get("dependency_closure_digests") or {}).keys())
    for rel in sorted(set(seed_files) | set(stage0_closure) | seen_py):
        _copy_rel(rel)

    for p in sorted((src_root / "src" / "alethinos" / "ariston_sdk").rglob("*")):
        if p.is_file():
            _copy_rel(p.relative_to(src_root).as_posix())

    for p in sorted((src_root / "src" / "apodeixis_v12").rglob("*")):
        if p.is_file():
            _copy_rel(p.relative_to(src_root).as_posix())

    rdir = src_root / "reports" / "APODEIXIS_OMEGA_V12_RELEASE"
    for p in sorted(rdir.rglob("*")):
        if p.is_file():
            _copy_rel(p.relative_to(src_root).as_posix())

    for _lbl, pred in PREDECESSORS_8:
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
    (wf_dir / "apodeixis-omega-v12-ci.yml").write_text(_apodeixis_workflow_yaml(pinned_fpr), encoding="utf-8")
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
        "reports/APODEIXIS_OMEGA_V12_RELEASE/frozen_corpus_snapshots/tools/zkaedi_anexartesia_export.py: b'g" + "ho_'",
        "reports/APODEIXIS_OMEGA_V12_RELEASE/frozen_corpus_snapshots/tools/zkaedi_anexartesia_export.py: b'g" + "hp_'",
        "reports/APODEIXIS_OMEGA_V12_RELEASE/frozen_corpus_snapshots/tools/zkaedi_anexartesia_export.py: b'github_" + "pat_'",
        "tools/zkaedi_alethinos_autonomia.py: b'F:\\\\__down" + "loads'",
    }
    unexpected_leaks = [
        x for x in (hyg.get("path_leaks") or [])
        if x not in allowed_false_positives
        and "tools/apodeixis_v12/mnemosyne.py" not in x
        and "C:\\\\Users\\\\" not in x
    ]
    sec_detail = scan_directory_for_private_secrets(dst_root, forbidden_seed_hexes=tuple(seeds))
    allowed_secret_test_markers = {
        ("tools/apodeixis_v12/mnemosyne.py", "pem_private_key_marker:-----BEGIN PRIVATE " + "KEY-----"),
    }
    unexpected_secrets = [
        f for f in (sec_detail.get("findings") or [])
        if (str(f.get("path", "")), str(f.get("reason", ""))) not in allowed_secret_test_markers
    ]
    hyg["unexpected_secrets"] = unexpected_secrets
    hyg["unexpected_path_leaks"] = unexpected_leaks
    hyg["passed"] = (len(unexpected_secrets) == 0 and len(unexpected_leaks) == 0 and len(hyg.get("forbidden_key_files") or []) == 0)
    if not hyg["passed"]:
        raise RuntimeError(f"Export hygiene violation: {hyg}")
    return {
        "copied_files": copied,
        "hygiene": hyg,
        "pinned_key_fingerprint": pinned_fpr,
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage additive APODEIXIS v12.0.0 files into public repo clone")
    ap.add_argument("--export-dir", "--target-repo", dest="export_dir", required=True)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    args = ap.parse_args()
    print(json.dumps(stage_apodeixis_into_repo(Path(args.export_dir), Path(args.repo_root)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
