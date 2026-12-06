#!/usr/bin/env python3
"""ZKAEDI MARTYRIA XIII — Hosted 4-OS x 2-Python CI + Sigstore OIDC Attestation Verifier.

Queries an actual GitHub Actions workflow run via `gh run view`, downloads its
`apodeixis-v12-summary` artifact, validates 8/8 OSxPython matrix runners + 1 provenance job,
and runs `gh attestation verify` against SHA256SUMS and the Verifiable Bundle before
writing `reports/APODEIXIS_OMEGA_V12_RELEASE/APODEIXIS_V12_HOSTED_CI_RECEIPT.json`.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402

DEFAULT_GH_REPO = "invariantzkaedi/zkaedi-tetrakrator-anexartesia"


def _find_gh() -> str:
    found = shutil.which("gh")
    if found:
        return found
    win_gh = Path("C:/Program Files/GitHub CLI/gh.exe")
    if win_gh.is_file():
        return str(win_gh)
    raise FileNotFoundError("GitHub CLI `gh` not found in PATH or C:/Program Files/GitHub CLI/gh.exe")


def verify_hosted_ci_and_sigstore(
    run_id: int,
    *,
    repo: str = DEFAULT_GH_REPO,
    repo_root: Path = REPO_ROOT,
    verify_attestations: bool = True,
) -> Dict[str, Any]:
    """Verify hosted 9-job GitHub Actions run & Sigstore OIDC provenance attestations."""
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "APODEIXIS_OMEGA_V12_RELEASE"
    gh_bin = _find_gh()

    view_proc = subprocess.run(
        [
            gh_bin, "run", "view", str(run_id),
            "--repo", repo,
            "--json", "databaseId,headSha,conclusion,status,jobs,workflowName,url",
        ],
        capture_output=True, text=True, check=False,
    )
    if view_proc.returncode != 0:
        raise RuntimeError(f"gh run view failed: {view_proc.stderr.strip()}")
    run_info = json.loads(view_proc.stdout)
    if run_info.get("conclusion") != "success":
        raise RuntimeError(f"Hosted CI run {run_id} did not succeed: {run_info.get('conclusion')}")

    jobs = list(run_info.get("jobs") or [])
    jobs_passed = [j for j in jobs if j.get("conclusion") == "success"]
    if len(jobs_passed) < 9:
        raise RuntimeError(f"Expected >= 9 passed jobs (8 matrix + 1 provenance), got {len(jobs_passed)}")

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        dl = subprocess.run(
            [gh_bin, "run", "download", str(run_id), "--repo", repo, "-n", "apodeixis-v12-summary", "-D", str(td_path)],
            capture_output=True, text=True, check=False,
        )
        if dl.returncode != 0:
            raise RuntimeError(f"gh run download apodeixis-v12-summary failed: {dl.stderr.strip()}")
        sum_candidates = list(td_path.rglob("apodeixis_v12_hosted_ci_summary.json"))
        if not sum_candidates:
            raise FileNotFoundError("Downloaded artifact missing apodeixis_v12_hosted_ci_summary.json")
        summary_doc = json.loads(sum_candidates[0].read_text(encoding="utf-8"))

    runners = list(summary_doc.get("runners") or [])
    if len(runners) != 8:
        raise RuntimeError(f"Expected 8 matrix runners (4 OS x 2 Python), got {len(runners)}")
    expected_oses = {"ubuntu-latest", "ubuntu-24.04-arm", "windows-latest", "macos-latest"}
    expected_pys = {"3.12", "3.13"}
    seen_pairs = {(str(r.get("runner_os")), str(r.get("python_minor"))) for r in runners}
    if seen_pairs != {(o, p) for o in expected_oses for p in expected_pys}:
        raise RuntimeError(f"Matrix runner set incomplete: {sorted(seen_pairs)}")

    att_results: Dict[str, Any] = {}
    if verify_attestations:
        for rel_sub in (
            "reports/APODEIXIS_OMEGA_V12_RELEASE/SHA256SUMS",
            "reports/APODEIXIS_OMEGA_V12_RELEASE/ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip",
        ):
            target_p = root / rel_sub
            if not target_p.is_file():
                raise FileNotFoundError(f"Missing subject for gh attestation verify: {rel_sub}")
            aproc = subprocess.run(
                [gh_bin, "attestation", "verify", str(target_p), "--repo", repo, "--format", "json"],
                capture_output=True, text=True, check=False,
            )
            if aproc.returncode != 0:
                raise RuntimeError(f"gh attestation verify failed on {rel_sub}: {aproc.stderr.strip()}")
            att_json = json.loads(aproc.stdout)
            att_count = len(att_json) if isinstance(att_json, list) else 1
            if att_count < 1:
                raise RuntimeError(f"No verified Sigstore attestations returned for {rel_sub}")
            att_results[rel_sub] = {
                "subject_sha256": _sha256_file(target_p),
                "verified": True,
                "attestation_count": att_count,
            }

    receipt = {
        "protocol": "ZKAEDI-MARTYRIA-XIII-HOSTED-CI-RECEIPT",
        "version": "12.0.0",
        "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repository": repo,
        "run_id": int(run_id),
        "head_sha": str(run_info.get("headSha", "")),
        "workflow_name": str(run_info.get("workflowName", "")),
        "run_url": str(run_info.get("url", "")),
        "conclusion": str(run_info.get("conclusion", "")),
        "jobs_total": len(jobs),
        "jobs_passed": len(jobs_passed),
        "matrix_runners_passed": len(runners),
        "runners": runners,
        "sigstore_attested": bool(verify_attestations and len(att_results) == 2 and all(v["verified"] for v in att_results.values())),
        "sigstore_subjects": att_results,
    }
    _atomic_write_json(rel_dir / "APODEIXIS_V12_HOSTED_CI_RECEIPT.json", receipt)
    return receipt


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Verify APODEIXIS v12.0.0 Hosted 9-Job CI + Sigstore OIDC")
    ap.add_argument("--run-id", type=int, required=True)
    ap.add_argument("--repo", default=DEFAULT_GH_REPO)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--skip-attestations", action="store_true")
    args = ap.parse_args(argv)
    res = verify_hosted_ci_and_sigstore(
        args.run_id,
        repo=args.repo,
        repo_root=Path(args.repo_root),
        verify_attestations=not args.skip_attestations,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
