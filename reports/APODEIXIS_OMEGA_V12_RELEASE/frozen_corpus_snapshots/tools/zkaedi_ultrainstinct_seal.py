#!/usr/bin/env python3
"""ZKAEDI ULTRAINSTINCT OMEGA — SPHRAGIS Ed25519 Seal, Complete SBOM & Predecessor Chain."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_epistemokrator_stage0 import _verify_signed_bundle_dir  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_logos_ed25519 import (  # noqa: E402
    openssl_verify_ed25519,
    sign_ed25519,
    verify_ed25519,
    verify_rfc8032_test_vectors,
)
from zkaedi_tetrakrator_receipts import load_or_create_release_keypair  # noqa: E402
from zkaedi_ultrainstinct_observatory import build_ultrainstinct_observatory  # noqa: E402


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
    """Fail-closed check guaranteeing ZERO Windows/WSL absolute paths exist in signed JSON artifacts."""
    bad_markers = ("d:\\", "c:\\", "h:\\", "d:/", "c:/", "h:/", "/mnt/d/", "/mnt/c/", "/mnt/h/", "users\\zkaed", "users/zkaed")
    for jp in sorted(rel_dir.glob("*.json")):
        txt = jp.read_text(encoding="utf-8").lower()
        for m in bad_markers:
            if m in txt:
                raise RuntimeError(f"Absolute local path marker {m!r} leaked into {jp.name}!")


def seal_ultrainstinct_release(
    repo_root: Path = REPO_ROOT,
    *,
    mark_g11_passed: bool = False,
    g11_detail: str = "",
    mark_g10_passed: bool = False,
    g10_detail: str = "",
    mark_g12_chrome_ok: bool = False,
    g12_detail: str = "",
) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE"
    if not verify_rfc8032_test_vectors():
        raise RuntimeError("RFC 8032 Ed25519 self-test failed")

    # Authenticate all 5 immutable predecessors cleanly
    preds = {
        "apodosis_v11_0_0": _verify_signed_bundle_dir(root / "reports" / "APODOSIS_RELEASE", "APODOSIS_v11.0.0"),
        "philoponos_v7_0": _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_RELEASE", "PHILOPONOS_v7.0"),
        "philoponos_v7_1": _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_V7_1_PATCH", "PHILOPONOS_v7.1"),
        "philoponos_v7_2": _verify_signed_bundle_dir(root / "reports" / "PHILOPONOS_V7_2_STAGE0", "PHILOPONOS_v7.2"),
        "epistemokrator_v8_0": _verify_signed_bundle_dir(root / "reports" / "EPISTEMOKRATOR_V8_RELEASE", "EPISTEMOKRATOR_v8.0"),
    }
    stage0 = json.loads((rel_dir / "ULTRAINSTINCT_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
    chain = {
        "protocol": "ZKAEDI-ULTRAINSTINCT-OMEGA-PREDECESSOR-CHAIN",
        "generated_at": _now_utc(),
        "stage0_freeze_sha256": stage0["stage0_freeze_sha256"],
        "predecessors": preds,
    }
    chain["chain_digest_sha256"] = _canon_sha256(chain)
    _atomic_write_json(rel_dir / "ULTRAINSTINCT_PREDECESSOR_CHAIN.json", chain)

    rep_p = rel_dir / "ULTRAINSTINCT_OMEGA_REPORT.json"
    rep = json.loads(rep_p.read_text(encoding="utf-8"))

    if mark_g11_passed:
        rep["gates"]["G11_INDEPENDENT_VERIFIER_ZERO_ASSERT"] = {
            "passed": True,
            "detail": g11_detail or "ULTRAINSTINCT_INDEPENDENT_VERIFIER.py passed under python -O -B (100% Merkle + 4/4 tamper + zero abs paths)",
        }
    if mark_g10_passed:
        rep["gates"]["G10_HOSTED_CI_4_OS"] = {
            "passed": True,
            "detail": g10_detail or "4/4 hosted GitHub Actions OSes passed CPU-portable & -O -B verifier checks",
        }

    obs_p = build_ultrainstinct_observatory(root)
    ef7 = _audit_ef7_html(obs_p, "docs/showcase/ULTRAINSTINCT_OMEGA_OBSERVATORY.html")
    if not ef7["ef7_compliant"]:
        raise RuntimeError(f"Observatory EF-7 compliance failed: {ef7}")
    shutil.copyfile(obs_p, rel_dir / obs_p.name)

    seed, pub, pem_text, key_id = load_or_create_release_keypair(root)
    pem_path = rel_dir / "RELEASE_PUBLIC_KEY.pem"
    pem_path.write_text(pem_text, encoding="utf-8")
    pub_fpr = _sha256_file(pem_path)
    (rel_dir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").write_text(
        f"sha256:{pub_fpr}\nkey_id:{key_id}\n", encoding="utf-8"
    )

    sbom_inputs_p = root / "build" / "ultrainstinct_sbom_inputs.json"
    sbom_inputs = json.loads(sbom_inputs_p.read_text(encoding="utf-8")) if sbom_inputs_p.is_file() else {}
    anag_doc = json.loads((rel_dir / "ANAGNORISIS_IX_1000Q_SEALED.json").read_text(encoding="utf-8"))

    sbom = {
        "spdx_version": "SPDX-2.3-MINIMAL",
        "protocol": "ZKAEDI-ULTRAINSTINCT-OMEGA-SBOM",
        "generated_at": _now_utc(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "external_python_dependencies": [],
        "external_cdn_dependencies": [],
        "pinned_release_public_key_sha256": pub_fpr,
        "pinned_release_key_id": key_id,
        "model_and_runtime_artifacts": sbom_inputs,
        "zcc_kernel_c_rel": "src/hyperknowledge/zcc_ultrainstinct_kernel.c",
        "zcc_kernel_c_sha256": _sha256_file(root / "src" / "hyperknowledge" / "zcc_ultrainstinct_kernel.c"),
        "zcc_kernel_wasm_rel": "reports/ULTRAINSTINCT_OMEGA_RELEASE/zcc_ultrainstinct_kernel.wasm",
        "zcc_kernel_wasm_sha256": _sha256_file(rel_dir / "zcc_ultrainstinct_kernel.wasm"),
        "anagnorisis_ix_count": anag_doc["count"],
        "anagnorisis_ix_sha256": _sha256_file(rel_dir / "ANAGNORISIS_IX_1000Q_SEALED.json"),
        "receipt_merkle_root": rep["receipt_merkle_root"],
        "observatory_ef7": ef7,
        "core_modules": [
            "src/hyperknowledge/zcc_ultrainstinct_kernel.c",
            "tools/zkaedi_ultrainstinct_zcc_bridge.py",
            "tools/zkaedi_ultrainstinct_stage0.py",
            "tools/zkaedi_ultrainstinct_engine.py",
            "tools/zkaedi_ultrainstinct_championship.py",
            "tools/zkaedi_ultrainstinct_observatory.py",
            "tools/zkaedi_ultrainstinct_seal.py",
            "tools/ULTRAINSTINCT_INDEPENDENT_VERIFIER.py",
        ],
    }
    _atomic_write_json(rel_dir / "SBOM.json", sbom)

    repro = "\n".join([
        "# ZKAEDI ULTRAINSTINCT OMEGA (IX) Reproduction Instructions",
        "",
        "## Pinned Release Key Fingerprint",
        f"- `RELEASE_PUBLIC_KEY.pem` SHA-256: `{pub_fpr}` (`key_id: {key_id}`)",
        "",
        "## Scope: 4-OS Hosted CPU CI (`G10`) vs Local RTX 5070 Championship (`G03`-`G08`)",
        "- **Hosted CI (`ubuntu-latest`, `ubuntu-24.04-arm`, `windows-latest`, `macos-latest`)** verifies:",
        "  - Deterministic ZCC WASM32 binary header + parity vectors.",
        "  - `LOGOS OMEGA`, `APODEIXIS IX`, `MNEMOSYNE OMEGA`, `CHRONOS` stale-cache mutation audit (`50/50`), `AUTOGENESIS CEGIS` quarantine (`4/4`), `APORIA` (`1,000`), and `NEMESIS` (`100,000`).",
        "  - Standalone `-O -B` Ed25519 + 100% receipt Merkle tree + relative-path hygiene + `4/4` tamper rejection via `tools/ULTRAINSTINCT_INDEPENDENT_VERIFIER.py`.",
        "",
        "## Local Reproduction Sequence",
        "```powershell",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_ultrainstinct_stage0.py",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_ultrainstinct_championship.py `",
        "  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_ultrainstinct_seal.py",
        ".\\.venv-win\\Scripts\\python.exe -O -B tools\\ULTRAINSTINCT_INDEPENDENT_VERIFIER.py --release-dir reports/ULTRAINSTINCT_OMEGA_RELEASE --repo-root .",
        "```",
        "",
    ])
    (rel_dir / "REPRODUCTION_INSTRUCTIONS.md").write_text(repro, encoding="utf-8")

    rep["predecessor_chain_digest_sha256"] = chain["chain_digest_sha256"]
    rep["observatory_ef7"] = ef7
    rep["pinned_public_key_sha256"] = pub_fpr
    if mark_g12_chrome_ok:
        rep["gates"]["G12_OBSERVATORY_AND_COMPLETE_SBOM"] = {
            "passed": True,
            "detail": g12_detail or f"Zero-CDN EF-7 Observatory verified live in Chrome (0 console/page errors), 1,000 untruncated receipts, complete SBOM, key_sha256={pub_fpr[:16]}",
        }
    else:
        rep["gates"]["G12_OBSERVATORY_AND_COMPLETE_SBOM"] = {
            "passed": False,
            "detail": "awaiting_live_chrome_verification",
        }
    _atomic_write_json(rep_p, rep)

    # Rebuild Observatory with final gate states before hashing
    obs_p = build_ultrainstinct_observatory(root)
    shutil.copyfile(obs_p, rel_dir / obs_p.name)

    _assert_no_local_abs_paths(rel_dir)

    entries: List[str] = []
    for fp in sorted(p for p in rel_dir.rglob("*") if p.is_file() and p.name not in ("SHA256SUMS", "SHA256SUMS.sig")):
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

    return {
        "protocol": "ZKAEDI-ULTRAINSTINCT-OMEGA-SPHRAGIS-SEAL",
        "sealed_at": _now_utc(),
        "hashed_files": len(entries),
        "sha256sums_sha256": _sha256_file(sums_path),
        "pinned_public_key_sha256": pub_fpr,
        "pure_python_ed25519_ok": py_ok,
        "openssl_ed25519_ok": ossl_ok,
        "chain_digest_sha256": chain["chain_digest_sha256"],
        "observatory_ef7_ok": ef7["ef7_compliant"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Seal ZKAEDI ULTRAINSTINCT OMEGA Release Bundle")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--mark-g11-passed", action="store_true")
    ap.add_argument("--g11-detail", default="")
    ap.add_argument("--mark-g10-passed", action="store_true")
    ap.add_argument("--g10-detail", default="")
    ap.add_argument("--mark-g12-chrome-ok", action="store_true")
    ap.add_argument("--g12-detail", default="")
    args = ap.parse_args()
    res = seal_ultrainstinct_release(
        Path(args.repo_root),
        mark_g11_passed=args.mark_g11_passed,
        g11_detail=args.g11_detail,
        mark_g10_passed=args.mark_g10_passed,
        g10_detail=args.g10_detail,
        mark_g12_chrome_ok=args.mark_g12_chrome_ok,
        g12_detail=args.g12_detail,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
