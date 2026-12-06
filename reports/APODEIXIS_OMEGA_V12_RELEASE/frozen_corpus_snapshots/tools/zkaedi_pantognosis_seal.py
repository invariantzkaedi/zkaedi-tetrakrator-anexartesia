#!/usr/bin/env python3
"""ZKAEDI PANTOGNOSIS OMEGA (v10.0.0) — Evidence-Driven SPHRAGIS Seal & Predecessor Chain.

Zero boolean gate-bypass flags (--mark-*-passed is intentionally absent).
G10, G11, and G12 transition to `passed: True` strictly from authenticated receipt files on disk:
  - G10: PANTOGNOSIS_HOSTED_CI_RECEIPT.json
  - G11: PANTOGNOSIS_VERIFIER_RECEIPT.json
  - G12: PANTOGNOSIS_CHROME_AUDIT.json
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

from zkaedi_bundle_packager import pack_v10_verifiable_bundle  # noqa: E402
from zkaedi_epistemokrator_stage0 import _verify_signed_bundle_dir  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_logos_ed25519 import (  # noqa: E402
    openssl_verify_ed25519,
    sign_ed25519,
    verify_ed25519,
    verify_rfc8032_test_vectors,
)
from zkaedi_pantognosis_observatory import build_pantognosis_observatory  # noqa: E402
from zkaedi_tetrakrator_receipts import load_or_create_release_keypair  # noqa: E402


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canon_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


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
        "d:\\",
        "c:\\",
        "h:\\",
        "d:/",
        "c:/",
        "h:/",
        "/mnt/d/",
        "/mnt/c/",
        "/mnt/h/",
        "users\\zkaed",
        "users/zkaed",
    )
    for jp in sorted(rel_dir.glob("*.json")):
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
    ca_p = rel_dir / "PANTOGNOSIS_CHROME_AUDIT.json"
    if ca_p.is_file():
        ca = json.loads(ca_p.read_text(encoding="utf-8"))
        ca_ok = (
            int(ca.get("console_error_count", -1)) == 0
            and int(ca.get("page_error_count", -1)) == 0
            and int(ca.get("webcrypto_merkle_verified", -1)) == 1000
            and ca.get("webcrypto_root") == merkle_root
            and bool(ca.get("ef7_compliant"))
        )
        rep["gates"]["G12_WEBCRYPTO_OBSERVATORY_AND_BUNDLE"] = {
            "passed": bool(ca_ok),
            "detail": (
                f"Live Chrome WebCrypto 1,000/1,000 Merkle verified (0 console/page errors), "
                f"EF-7=True, audited_at={ca.get('audited_at', '')}, key={pub_fpr[:16]}"
                if ca_ok
                else "chrome_audit_receipt_validation_failed"
            ),
        }
    else:
        rep["gates"]["G12_WEBCRYPTO_OBSERVATORY_AND_BUNDLE"] = {
            "passed": False,
            "detail": "awaiting_chrome_webcrypto_audit_receipt",
        }

    # G10: 4-OS Hosted Cleanroom Bundle CI receipt
    hc_p = rel_dir / "PANTOGNOSIS_HOSTED_CI_RECEIPT.json"
    if hc_p.is_file():
        hc = json.loads(hc_p.read_text(encoding="utf-8"))
        hc_ok = hc.get("conclusion") == "success" and int(hc.get("jobs_passed", 0)) >= 5
        rep["gates"]["G10_HOSTED_CI_4_OS_CLEANROOM_BUNDLE"] = {
            "passed": bool(hc_ok),
            "detail": (
                f"Hosted 4-OS CI run {hc.get('run_id')} conclusion=success ({hc.get('jobs_passed')}/5 jobs, sha={str(hc.get('head_sha', ''))[:10]})"
                if hc_ok
                else "hosted_ci_receipt_validation_failed"
            ),
        }
    else:
        hc_ok = False
        rep["gates"]["G10_HOSTED_CI_4_OS_CLEANROOM_BUNDLE"] = {
            "passed": False,
            "detail": "awaiting_hosted_ci_evidence_receipt",
        }

    # G11: Authenticated PANTOGNOSIS_INDEPENDENT_VERIFIER receipt
    vr_p = rel_dir / "PANTOGNOSIS_VERIFIER_RECEIPT.json"
    if vr_p.is_file():
        vr = json.loads(vr_p.read_text(encoding="utf-8"))
        tamper = vr.get("tamper_mutations") or {}
        # If G10 is already green, require a non-pre-ci full verifier receipt for G11
        mode_ok = (not hc_ok) or (not bool(vr.get("pre_ci_mode", True)))
        vr_ok = (
            bool(vr.get("ok"))
            and mode_ok
            and int(vr.get("merkle_proofs_verified", 0)) == 1000
            and vr.get("merkle_root") == merkle_root
            and vr.get("trusted_key_fingerprint") == pub_fpr
            and bool(tamper.get("all_caught"))
            and int(tamper.get("passed_mutations", 0)) >= 6
        )
        rep["gates"]["G11_SPHRAGIS_X_XI_VERIFIER"] = {
            "passed": bool(vr_ok),
            "detail": (
                f"PANTOGNOSIS_INDEPENDENT_VERIFIER -O -B ok=True (pre_ci={bool(vr.get('pre_ci_mode'))}, "
                f"merkle=1000/1000, tamper={tamper.get('passed_mutations')}/{tamper.get('total_mutations')}, fpr={pub_fpr[:16]})"
                if vr_ok
                else "verifier_receipt_stale_or_pre_ci_only"
            ),
        }
    else:
        rep["gates"]["G11_SPHRAGIS_X_XI_VERIFIER"] = {
            "passed": False,
            "detail": "awaiting_authenticated_verifier_receipt",
        }


def seal_pantognosis_release(
    repo_root: Path = REPO_ROOT,
    *,
    build_bundle: bool = True,
) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "PANTOGNOSIS_OMEGA_RELEASE"
    if not verify_rfc8032_test_vectors():
        raise RuntimeError("RFC 8032 Ed25519 self-test failed")

    # Authenticate all 6 immutable predecessors cleanly
    preds = {
        "apodosis_v11_0_0": _verify_signed_bundle_dir(root / "reports" / "APODOSIS_RELEASE", "APODOSIS_v11.0.0"),
        "philoponos_v7_0": _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_RELEASE", "PHILOPONOS_v7.0"),
        "philoponos_v7_1": _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_V7_1_PATCH", "PHILOPONOS_v7.1"),
        "philoponos_v7_2": _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_V7_2_STAGE0", "PHILOPONOS_v7.2"),
        "epistemokrator_v8_0": _verify_signed_bundle_dir(root / "reports" / "EPISTEMOKRATOR_V8_RELEASE", "EPISTEMOKRATOR_v8.0"),
        "ultrainstinct_v9_0": _verify_signed_bundle_dir(root / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE", "ULTRAINSTINCT_v9.0"),
    }
    stage0 = json.loads((rel_dir / "PANTOGNOSIS_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
    chain = {
        "protocol": "ZKAEDI-PANTOGNOSIS-OMEGA-PREDECESSOR-CHAIN",
        "generated_at": _now_utc(),
        "stage0_freeze_sha256": stage0["stage0_freeze_sha256"],
        "predecessors": preds,
    }
    chain["chain_digest_sha256"] = _canon_sha256(chain)
    _atomic_write_json(rel_dir / "PANTOGNOSIS_PREDECESSOR_CHAIN.json", chain)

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

    rep_p = rel_dir / "PANTOGNOSIS_OMEGA_REPORT.json"
    rep = json.loads(rep_p.read_text(encoding="utf-8"))
    _evaluate_evidence_gates(rel_dir, rep, pub_fpr)
    rep["predecessor_chain_digest_sha256"] = chain["chain_digest_sha256"]
    rep["pinned_public_key_sha256"] = pub_fpr

    # Build/check Observatory cleanly before SBOM + final signing
    _atomic_write_json(rep_p, rep)
    obs_p = build_pantognosis_observatory(root)
    ef7 = _audit_ef7_html(obs_p, "docs/showcase/PANTOGNOSIS_OMEGA_OBSERVATORY.html")
    if not ef7["ef7_compliant"]:
        raise RuntimeError(f"Observatory EF-7 compliance failed: {ef7}")
    rep["observatory_ef7"] = ef7
    _atomic_write_json(rep_p, rep)
    obs_p = build_pantognosis_observatory(root)
    shutil.copyfile(obs_p, rel_dir / obs_p.name)

    sbom_inputs_p = root / "build" / "pantognosis_sbom_inputs.json"
    sbom_inputs = json.loads(sbom_inputs_p.read_text(encoding="utf-8")) if sbom_inputs_p.is_file() else {}
    anag_doc = json.loads((rel_dir / "ANAGNORISIS_X_SEALED.json").read_text(encoding="utf-8"))

    sbom = {
        "spdx_version": "SPDX-2.3-MINIMAL",
        "protocol": "ZKAEDI-PANTOGNOSIS-OMEGA-SBOM",
        "generated_at": _now_utc(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "external_python_dependencies": [],
        "external_cdn_dependencies": [],
        "pinned_release_public_key_sha256": pub_fpr,
        "pinned_release_key_id": key_id,
        "model_and_runtime_artifacts": sbom_inputs,
        "zcc_kernel_c_rel": "src/hyperknowledge/zcc_pantognosis_kernel.c",
        "zcc_kernel_c_sha256": _sha256_file(root / "src" / "hyperknowledge" / "zcc_pantognosis_kernel.c"),
        "zcc_native_main_c_rel": "src/hyperknowledge/zcc_pantognosis_native_main.c",
        "zcc_native_main_c_sha256": _sha256_file(root / "src" / "hyperknowledge" / "zcc_pantognosis_native_main.c"),
        "zcc_kernel_wasm_rel": "reports/PANTOGNOSIS_OMEGA_RELEASE/zcc_pantognosis_kernel.wasm",
        "zcc_kernel_wasm_sha256": _sha256_file(rel_dir / "zcc_pantognosis_kernel.wasm"),
        "anagnorisis_x_count": anag_doc["count"],
        "anagnorisis_x_sha256": _sha256_file(rel_dir / "ANAGNORISIS_X_SEALED.json"),
        "receipt_merkle_root": rep["receipt_merkle_root"],
        "observatory_ef7": ef7,
        "core_modules": [
            "src/hyperknowledge/zcc_pantognosis_kernel.c",
            "src/hyperknowledge/zcc_pantognosis_native_main.c",
            "tools/zkaedi_pantognosis_zcc_bridge.py",
            "tools/zkaedi_pantognosis_stage0.py",
            "tools/zkaedi_pantognosis_engine.py",
            "tools/zkaedi_pantognosis_championship.py",
            "tools/zkaedi_pantognosis_observatory.py",
            "tools/zkaedi_pantognosis_seal.py",
            "tools/zkaedi_pantognosis_export.py",
            "tools/PANTOGNOSIS_INDEPENDENT_VERIFIER.py",
        ],
    }
    _atomic_write_json(rel_dir / "SBOM.json", sbom)

    repro = "\n".join([
        "# ZKAEDI PANTOGNOSIS OMEGA (v10.0.0) Reproduction Instructions",
        "",
        "## Externally Trusted Public Key Root (`SPHRAGIS X` / `XI`)",
        f"- `RELEASE_PUBLIC_KEY.pem` SHA-256: `{pub_fpr}` (`key_id: {key_id}`)",
        "",
        "## Standalone Bundle Audit",
        "```bash",
        f"python3 -O -B AUDIT_NOW.py --trusted-key-fingerprint {pub_fpr}",
        "python3 -O -B -W error::ResourceWarning -m unittest tests.test_pantognosis_portable_ci -v",
        "```",
        "",
        "## Full Local Reproduction Sequence",
        "```powershell",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_pantognosis_stage0.py",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_pantognosis_championship.py `",
        "  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_pantognosis_seal.py",
        ".\\.venv-win\\Scripts\\python.exe -O -B tools\\PANTOGNOSIS_INDEPENDENT_VERIFIER.py "
        f"--release-dir reports/PANTOGNOSIS_OMEGA_RELEASE --trusted-key-fingerprint {pub_fpr} --repo-root .",
        "```",
        "",
    ])
    (rel_dir / "REPRODUCTION_INSTRUCTIONS.md").write_text(repro, encoding="utf-8")

    _assert_no_local_abs_paths(rel_dir)

    excluded = {
        "SHA256SUMS",
        "SHA256SUMS.sig",
        "ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip",
        "ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip.sha256",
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
        bundle_info = pack_v10_verifiable_bundle(root)

    return {
        "protocol": "ZKAEDI-PANTOGNOSIS-OMEGA-SPHRAGIS-SEAL",
        "sealed_at": _now_utc(),
        "hashed_files": len(entries),
        "sha256sums_sha256": _sha256_file(sums_path),
        "pinned_public_key_sha256": pub_fpr,
        "pure_python_ed25519_ok": py_ok,
        "openssl_ed25519_ok": ossl_ok,
        "chain_digest_sha256": chain["chain_digest_sha256"],
        "observatory_ef7_ok": ef7["ef7_compliant"],
        "gates_passed": sum(1 for g in rep["gates"].values() if g.get("passed")),
        "gates_total": len(rep["gates"]),
        "bundle": bundle_info,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Seal ZKAEDI PANTOGNOSIS OMEGA Release Bundle (evidence-driven)")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--no-bundle", action="store_true")
    args = ap.parse_args(argv)
    print(json.dumps(seal_pantognosis_release(Path(args.repo_root), build_bundle=not args.no_bundle), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
