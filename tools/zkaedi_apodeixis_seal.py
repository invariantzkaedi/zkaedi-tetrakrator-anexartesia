#!/usr/bin/env python3
"""ZKAEDI APODEIXIS OMEGA (v12.0.0) — Evidence-Driven SPHRAGIS XIII Seal & Bundle Builder.

Zero boolean gate-bypass flags. G01, G11, and G12 transition to `passed: True`
strictly from authenticated receipt artifacts on disk:
  - G12: APODEIXIS_V12_CHROME_AUDIT.json
  - G11: APODEIXIS_V12_HOSTED_CI_RECEIPT.json (8/8 OSxPython runners + Sigstore attestation)
  - G01: APODEIXIS_V12_VERIFIER_RECEIPT.json (1000/1000 Merkle, >= 12 tamper controls, non-pre-ci)
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from apodeixis_v12.athanasia import PREDECESSORS_8, verify_all_8_predecessors_strict  # noqa: E402
from apodeixis_v12.contracts import GATES_V12, canonical_digest  # noqa: E402
from zkaedi_apodeixis_observatory import build_apodeixis_observatory  # noqa: E402
from zkaedi_bundle_packager import pack_apodeixis_v12_verifiable_bundle  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_logos_ed25519 import (  # noqa: E402
    openssl_verify_ed25519,
    sign_ed25519,
    verify_ed25519,
    verify_rfc8032_test_vectors,
)
from zkaedi_tetrakrator_receipts import load_or_create_release_keypair  # noqa: E402


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _audit_ef7_html(html_path: Path, rel_path_str: str) -> Dict[str, Any]:
    txt = html_path.read_text(encoding="utf-8")
    cdn_hits = sum(1 for tok in ("https://", "http://", "cdn.jsdelivr", "unpkg.com", "cdnjs.") if tok in txt)
    script_tags = txt.lower().count("<script")
    return {
        "rel_path": rel_path_str,
        "external_cdn_refs": cdn_hits,
        "script_blocks": script_tags,
        "ef7_compliant": (cdn_hits == 0 and script_tags == 1),
    }


def _assert_no_local_abs_paths(rel_dir: Path) -> None:
    bad_markers = (
        "d:\\", "c:\\", "h:\\",
        "d:/", "c:/", "h:/",
        "/mnt/d/", "/mnt/c/", "/mnt/h/",
        "users\\zkaed", "users/zkaed",
    )
    for jp in sorted(rel_dir.rglob("*.json")):
        txt = jp.read_text(encoding="utf-8").lower()
        for m in bad_markers:
            if m in txt:
                raise RuntimeError(f"Absolute local path marker {m!r} leaked into {jp.name}!")


def _evaluate_evidence_gates(
    rel_dir: Path,
    rep: Dict[str, Any],
    pub_fpr: str,
) -> None:
    merkle_root = rep["receipt_merkle_root"]

    # G12: Chrome WebCrypto live observatory verification receipt
    ca_p = rel_dir / "APODEIXIS_V12_CHROME_AUDIT.json"
    ca_ok = False
    if ca_p.is_file():
        ca = json.loads(ca_p.read_text(encoding="utf-8"))
        ca_ok = (
            int(ca.get("console_error_count", -1)) == 0
            and int(ca.get("page_error_count", -1)) == 0
            and int(ca.get("webcrypto_merkle_verified", -1)) == 1000
            and ca.get("webcrypto_root") == merkle_root
            and bool(ca.get("ef7_compliant"))
        )
        rep["gates"]["G12_HOLOMERIA_WEBCRYPTO_BUNDLE"] = {
            "passed": bool(ca_ok),
            "detail": (
                f"Live Chrome WebCrypto 1,000/1,000 Merkle verified (0 errors, EF-7=True, audited_at={ca.get('audited_at', '')}, key={pub_fpr[:16]})"
                if ca_ok
                else "chrome_audit_receipt_validation_failed"
            ),
        }
    else:
        rep["gates"]["G12_HOLOMERIA_WEBCRYPTO_BUNDLE"] = {
            "passed": False,
            "detail": "awaiting_chrome_webcrypto_audit_and_verifiable_bundle",
        }

    # G11: ANEXARTESIA x MARTYRIA XIII Hosted 8-job 4-OS x 2-Python CI + Sigstore OIDC
    hc_p = rel_dir / "APODEIXIS_V12_HOSTED_CI_RECEIPT.json"
    hc_ok = False
    if hc_p.is_file():
        hc = json.loads(hc_p.read_text(encoding="utf-8"))
        hc_ok = (
            hc.get("conclusion") == "success"
            and int(hc.get("jobs_passed", 0)) >= 9
            and int(hc.get("matrix_runners_passed", 0)) == 8
            and bool(hc.get("sigstore_attested"))
        )
        rep["gates"]["G11_ANEXARTESIA_MARTYRIA_8JOB_CI"] = {
            "passed": bool(hc_ok),
            "detail": (
                f"Hosted CI run {hc.get('run_id')} conclusion=success ({hc.get('jobs_passed')}/9 jobs, 8/8 OSxPy, Sigstore=True, sha={str(hc.get('head_sha', ''))[:10]})"
                if hc_ok
                else "hosted_ci_receipt_validation_failed"
            ),
        }
    else:
        rep["gates"]["G11_ANEXARTESIA_MARTYRIA_8JOB_CI"] = {
            "passed": False,
            "detail": "awaiting_8_job_4os_ci_and_sigstore_attestation",
        }

    # G01: SPHRAGIS XIII Authenticated Independent Verifier Receipt
    vr_p = rel_dir / "APODEIXIS_V12_VERIFIER_RECEIPT.json"
    if vr_p.is_file():
        vr = json.loads(vr_p.read_text(encoding="utf-8"))
        tamper = vr.get("tamper_mutations") or {}
        mode_ok = hc_ok and ca_ok and (not bool(vr.get("pre_ci_mode", True)))
        vr_ok = (
            bool(vr.get("ok"))
            and mode_ok
            and int(vr.get("merkle_proofs_verified", 0)) == 1000
            and vr.get("merkle_root") == merkle_root
            and vr.get("trusted_key_fingerprint") == pub_fpr
            and bool(tamper.get("all_caught"))
            and int(tamper.get("passed_mutations", 0)) >= 12
        )
        rep["gates"]["G01_SPHRAGIS_XIII_GATE_CONTRACT"] = {
            "passed": bool(vr_ok),
            "detail": (
                f"APODEIXIS_INDEPENDENT_VERIFIER -O -B ok=True (pre_ci={bool(vr.get('pre_ci_mode'))}, "
                f"merkle=1000/1000, tamper={tamper.get('passed_mutations')}/{tamper.get('total_mutations')}, fpr={pub_fpr[:16]})"
                if vr_ok
                else "awaiting_post_ci_verifier_receipt"
            ),
        }
    else:
        rep["gates"]["G01_SPHRAGIS_XIII_GATE_CONTRACT"] = {
            "passed": False,
            "detail": "awaiting_independent_verifier_receipt_and_final_seal",
        }


def seal_apodeixis_release(
    repo_root: Path = REPO_ROOT,
    *,
    build_bundle: bool = True,
) -> Dict[str, Any]:
    """Seal APODEIXIS OMEGA v12.0.0 forward-only release manifest & verifiable archive."""
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "APODEIXIS_OMEGA_V12_RELEASE"
    if not verify_rfc8032_test_vectors():
        raise RuntimeError("RFC 8032 Ed25519 self-test failed")

    # ATHANASIA XII: Authenticate ALL 8 immutable predecessors with 100% payload closure
    preds = verify_all_8_predecessors_strict(root)
    stage0 = json.loads((rel_dir / "APODEIXIS_V12_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
    chain: Dict[str, Any] = {
        "protocol": "ZKAEDI-APODEIXIS-OMEGA-V12-PREDECESSOR-CHAIN",
        "generated_at": _now_utc(),
        "predecessors_count": len(PREDECESSORS_8),
        "stage0_freeze_sha256": stage0["stage0_freeze_sha256"],
        "predecessors": preds,
    }
    chain["chain_digest_sha256"] = canonical_digest(chain)
    _atomic_write_json(rel_dir / "APODEIXIS_V12_PREDECESSOR_CHAIN.json", chain)

    # Copy authenticated WASM32 binaries into standalone release dir
    ariston_wasm_src = root / "src" / "alethinos" / "ariston_sdk" / "sdk" / "zcc_ariston.wasm"
    v12_wasm_src = root / "build" / "zcc_apodeixis_v12.wasm"
    if not ariston_wasm_src.is_file() or not v12_wasm_src.is_file():
        raise FileNotFoundError("Missing required WASM32 binaries for v12 release")
    shutil.copyfile(ariston_wasm_src, rel_dir / "zcc_ariston.wasm")
    shutil.copyfile(v12_wasm_src, rel_dir / "zcc_apodeixis_v12.wasm")

    seed, pub, pem_text, key_id = load_or_create_release_keypair(root)
    pem_path = rel_dir / "RELEASE_PUBLIC_KEY.pem"
    pem_path.write_text(pem_text, encoding="utf-8")
    pub_fpr = _sha256_file(pem_path)
    (rel_dir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").write_text(
        f"sha256:{pub_fpr}\nkey_id:{key_id}\n", encoding="utf-8"
    )
    (rel_dir / "TRUSTED_ROOT_FINGERPRINT.txt").write_text(
        f"sha256:{pub_fpr}\n", encoding="utf-8"
    )

    rep_p = rel_dir / "APODEIXIS_V12_REPORT.json"
    rep = json.loads(rep_p.read_text(encoding="utf-8"))
    if set(rep.get("gates", {}).keys()) != GATES_V12:
        raise RuntimeError("Gate contract set mismatch in APODEIXIS_V12_REPORT.json")
    _evaluate_evidence_gates(rel_dir, rep, pub_fpr)
    rep["predecessor_chain_digest_sha256"] = chain["chain_digest_sha256"]
    rep["pinned_public_key_sha256"] = pub_fpr

    # CRITICAL: Update LIMITATION_REGISTRY pending gates consistently BEFORE Observatory/SHA256SUMS
    lim_p = rel_dir / "APODEIXIS_V12_LIMITATION_REGISTRY.json"
    lim_doc = json.loads(lim_p.read_text(encoding="utf-8"))
    lim_doc["failed_or_pending_gates"] = sorted(k for k, v in rep["gates"].items() if not v["passed"])
    _atomic_write_json(lim_p, lim_doc)

    _atomic_write_json(rep_p, rep)
    obs_p = build_apodeixis_observatory(root)
    ef7 = _audit_ef7_html(obs_p, "docs/showcase/APODEIXIS_OMEGA_V12_OBSERVATORY.html")
    if not ef7["ef7_compliant"]:
        raise RuntimeError(f"Observatory EF-7 compliance failed: {ef7}")
    rep["observatory_ef7"] = ef7
    _atomic_write_json(rep_p, rep)
    obs_p = build_apodeixis_observatory(root)
    shutil.copyfile(obs_p, rel_dir / obs_p.name)

    sbom_inputs_p = root / "build" / "apodeixis_v12_sbom_inputs.json"
    sbom_inputs = json.loads(sbom_inputs_p.read_text(encoding="utf-8")) if sbom_inputs_p.is_file() else {}
    bm_doc = json.loads((rel_dir / "APODEIXIS_V12_BENCHMARK_SEALED.json").read_text(encoding="utf-8"))

    sbom = {
        "spdx_version": "SPDX-2.3-MINIMAL",
        "protocol": "ZKAEDI-APODEIXIS-OMEGA-V12-SBOM",
        "version": "12.0.0",
        "generated_at": _now_utc(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "external_python_dependencies": [],
        "external_cdn_dependencies": [],
        "pinned_release_public_key_sha256": pub_fpr,
        "pinned_release_key_id": key_id,
        "model_and_runtime_artifacts": sbom_inputs,
        "ariston_wasm_rel": "reports/APODEIXIS_OMEGA_V12_RELEASE/zcc_ariston.wasm",
        "ariston_wasm_sha256": _sha256_file(rel_dir / "zcc_ariston.wasm"),
        "apodeixis_v12_wasm_rel": "reports/APODEIXIS_OMEGA_V12_RELEASE/zcc_apodeixis_v12.wasm",
        "apodeixis_v12_wasm_sha256": _sha256_file(rel_dir / "zcc_apodeixis_v12.wasm"),
        "benchmark_count": bm_doc["count"],
        "benchmark_sha256": _sha256_file(rel_dir / "APODEIXIS_V12_BENCHMARK_SEALED.json"),
        "stage0_freeze_sha256": stage0["stage0_freeze_sha256"],
        "receipt_merkle_root": rep["receipt_merkle_root"],
        "observatory_ef7": ef7,
        "core_modules": sorted(stage0["dependency_closure_digests"].keys()),
    }
    _atomic_write_json(rel_dir / "APODEIXIS_V12_SBOM.json", sbom)

    repro = "\n".join([
        "# ZKAEDI APODEIXIS OMEGA (v12.0.0) Reproduction Instructions",
        "",
        "## Externally Trusted Public Key Root (`SPHRAGIS XIII`)",
        f"- `RELEASE_PUBLIC_KEY.pem` SHA-256: `{pub_fpr}` (`key_id: {key_id}`)",
        "",
        "## Standalone Bundle Audit (`HOLOMERIA XII` + `-O -B` Verifier)",
        "```bash",
        f"python3 -O -B AUDIT_NOW.py --trusted-key-fingerprint {pub_fpr}",
        "python3 -O -B -W error::ResourceWarning -m unittest tests.test_apodeixis_v12_contracts tests.test_apodeixis_v12_portable_ci -v",
        "```",
        "",
        "## Full Local Reproduction Sequence",
        "```powershell",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_apodeixis_stage0.py `",
        "  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_apodeixis_championship.py `",
        "  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_apodeixis_seal.py",
        ".\\.venv-win\\Scripts\\python.exe -O -B tools\\APODEIXIS_INDEPENDENT_VERIFIER.py "
        f"--release-dir reports/APODEIXIS_OMEGA_V12_RELEASE --trusted-key-fingerprint {pub_fpr} --repo-root .",
        "```",
        "",
    ])
    (rel_dir / "REPRODUCTION_INSTRUCTIONS.md").write_text(repro, encoding="utf-8")

    _assert_no_local_abs_paths(rel_dir)

    excluded = {
        "SHA256SUMS",
        "SHA256SUMS.sig",
        "ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip",
        "ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip.sha256",
    }
    entries: List[str] = []
    for fp in sorted(p for p in rel_dir.rglob("*") if p.is_file() and p.name not in excluded):
        rel = fp.relative_to(rel_dir).as_posix()
        entries.append(f"{_sha256_file(fp)}  {rel}")
    sums_bytes = ("\n".join(entries) + "\n").encode("utf-8")
    sums_path = rel_dir / "SHA256SUMS"
    sums_path.write_bytes(sums_bytes)

    sig = sign_ed25519(seed, sums_bytes)
    sig_path = rel_dir / "SHA256SUMS.sig"
    sig_path.write_bytes(sig)

    py_ok = verify_ed25519(pub, sums_bytes, sig)
    ossl_res = openssl_verify_ed25519(pem_path, sums_path, sig_path)
    ossl_ok = bool(ossl_res.get("verified")) if ossl_res.get("available") else None
    if not py_ok or (ossl_ok is False):
        raise RuntimeError(f"Ed25519 verification failed: py_ok={py_ok}, openssl={ossl_res}")

    bundle_info: Optional[Dict[str, Any]] = None
    if build_bundle:
        bundle_info = pack_apodeixis_v12_verifiable_bundle(root)

    return {
        "protocol": "ZKAEDI-APODEIXIS-OMEGA-V12-SPHRAGIS-SEAL",
        "sealed_at": _now_utc(),
        "hashed_files": len(entries),
        "sha256sums_sha256": _sha256_file(sums_path),
        "pinned_public_key_sha256": pub_fpr,
        "pure_python_ed25519_ok": py_ok,
        "openssl_ed25519_ok": ossl_ok,
        "chain_digest_sha256": chain["chain_digest_sha256"],
        "observatory_ef7_ok": ef7["ef7_compliant"],
        "failed_or_pending_gates": lim_doc["failed_or_pending_gates"],
        "gates_passed": sum(1 for g in rep["gates"].values() if g.get("passed")),
        "gates_total": len(rep["gates"]),
        "bundle": bundle_info,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Seal ZKAEDI APODEIXIS OMEGA v12.0.0 Release Bundle")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--no-bundle", action="store_true")
    args = ap.parse_args(argv)
    print(json.dumps(seal_apodeixis_release(Path(args.repo_root), build_bundle=not args.no_bundle), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
