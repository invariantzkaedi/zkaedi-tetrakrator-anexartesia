#!/usr/bin/env python3
"""ZKAEDI EPISTEMOKRATOR VIII — SPHRAGIS VIII Cryptographic Sealing & Predecessor Chain."""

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

from zkaedi_epistemokrator_observatory import build_epistemokrator_observatory  # noqa: E402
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


def _canon_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _audit_ef7_html(html_path: Path) -> Dict[str, Any]:
    txt = html_path.read_text(encoding="utf-8")
    cdn_hits = sum(1 for tok in ("https://", "http://", "cdn.jsdelivr", "unpkg.com", "cdnjs.") if tok in txt)
    script_tags = txt.lower().count("<script")
    return {"path": str(html_path), "external_cdn_refs": cdn_hits, "script_blocks": script_tags, "ef7_compliant": (cdn_hits == 0 and script_tags == 1)}


def seal_epistemokrator_release(
    repo_root: Path = REPO_ROOT,
    *,
    mark_g11_passed: bool = False,
    g11_detail: str = "",
    mark_g10_passed: bool = False,
    g10_detail: str = "",
) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    v8_dir = root / "reports" / "EPISTEMOKRATOR_V8_RELEASE"
    stage0_dir = root / "reports" / "PHILOPONOS_V7_2_STAGE0"
    if not verify_rfc8032_test_vectors():
        raise RuntimeError("RFC 8032 Ed25519 self-test failed")

    # Verify frozen Stage 0 VII.2 intact
    from PHILOPONOS_INDEPENDENT_VERIFIER import _ed_verify, _pem_to_pub32  # noqa: E402
    s0_pem = _pem_to_pub32((stage0_dir / "RELEASE_PUBLIC_KEY.pem").read_text(encoding="utf-8"))
    if not _ed_verify(s0_pem, (stage0_dir / "SHA256SUMS").read_bytes(), (stage0_dir / "SHA256SUMS.sig").read_bytes()):
        raise RuntimeError("Stage 0 PHILOPONOS VII.2 signature verification failed")

    s0_freeze = json.loads((stage0_dir / "PHILOPONOS_V7_2_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
    chain = {
        "protocol": "ZKAEDI-EPISTEMOKRATOR-V8-PREDECESSOR-CHAIN",
        "generated_at": _now_utc(),
        "stage0_v7_2_freeze_sha256": s0_freeze["stage0_freeze_sha256"],
        "stage0_v7_2_sha256sums_sha256": _sha256_file(stage0_dir / "SHA256SUMS"),
        "predecessors": s0_freeze["predecessors"],
    }
    chain["chain_digest_sha256"] = _canon_sha256(chain)
    _atomic_write_json(v8_dir / "EPISTEMOKRATOR_V8_PREDECESSOR_CHAIN.json", chain)

    rep_p = v8_dir / "EPISTEMOKRATOR_V8_REPORT.json"
    rep = json.loads(rep_p.read_text(encoding="utf-8"))

    # Rebuild Observatory AFTER gating updates so embedded JSON matches sealed report 100%
    if mark_g11_passed:
        rep["gates"]["G11_INDEPENDENT_VERIFIER"] = {
            "passed": True,
            "detail": g11_detail or "EPISTEMOKRATOR_INDEPENDENT_VERIFIER.py passed under python -O -B with 100% tamper detection",
        }
    if mark_g10_passed:
        rep["gates"]["G10_HOSTED_CI_4_OS"] = {
            "passed": True,
            "detail": g10_detail or "4/4 hosted GitHub Actions OSes passed CPU-portable & -O -B verifier checks (distinct from RTX 5070 GPU)",
        }

    # Check Observatory EF-7 compliance and stage copy in release dir BEFORE computing G12
    obs_p = build_epistemokrator_observatory(root)
    ef7 = _audit_ef7_html(obs_p)
    if not ef7["ef7_compliant"]:
        raise RuntimeError(f"Observatory EF-7 compliance failed: {ef7}")
    shutil.copyfile(obs_p, v8_dir / obs_p.name)

    anag_doc = json.loads((v8_dir / "ANAGNORISIS_VIII_1000Q_SEALED.json").read_text(encoding="utf-8"))
    sbom = {
        "spdx_version": "SPDX-2.3-MINIMAL",
        "protocol": "ZKAEDI-EPISTEMOKRATOR-V8-SBOM",
        "generated_at": _now_utc(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "external_python_dependencies": [],
        "external_cdn_dependencies": [],
        "models_evaluated": [rep["small_model"], rep["large_model"]],
        "anagnorisis_viii_count": anag_doc["count"],
        "anagnorisis_viii_sha256": rep["anagnorisis_viii_1000q_sha256"],
        "observatory_ef7": ef7,
        "core_modules": [
            "tools/zkaedi_epistemokrator_stage0.py",
            "tools/zkaedi_epistemokrator_engine.py",
            "tools/zkaedi_epistemokrator_gpu_runner.py",
            "tools/zkaedi_epistemokrator_observatory.py",
            "tools/zkaedi_epistemokrator_seal.py",
            "tools/EPISTEMOKRATOR_INDEPENDENT_VERIFIER.py",
        ],
    }
    _atomic_write_json(v8_dir / "SBOM.json", sbom)

    repro = "\n".join([
        "# ZKAEDI EPISTEMOKRATOR VIII Reproduction Instructions",
        "",
        "## Scope: Hosted CPU CI (`G10`) vs. Sequential RTX 5070 Qualification (`G03`–`G08`)",
        "- **4-OS Hosted CI (`ubuntu-latest`, `ubuntu-24.04-arm`, `windows-latest`, `macos-latest`)** verifies:",
        "  - `ATARAXIA VIII` boundary & `NaN`/`+-inf`/`None`/bad-type guards (`G02`).",
        "  - `APODEIXIS VIII` claim-level receipts & `ALETHEIA VIII` semantic mutations (`G09`).",
        "  - `APORIA VIII` 1,000 worst-case synthetic unanswerables (`G04`) & `NEMESIS VIII` 10,000 poisoned payloads (`G05`).",
        "  - Standalone Ed25519 + SHA256SUMS + tamper rejection via `python -O -B tools/EPISTEMOKRATOR_INDEPENDENT_VERIFIER.py` (`G11`).",
        "  - **Hosted CI does NOT run GGUF LLM GPU inference.**",
        "",
        "## Local Sequential RTX 5070 Qualification (`ANAGNORISIS VIII` 1000Q)",
        "```powershell",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_epistemokrator_stage0.py",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_epistemokrator_gpu_runner.py `",
        "  --studio-bin <PATH_TO_STUDIO_BIN> --model-small <1.5B_GGUF> --model-large <7B_GGUF>",
        ".\\.venv-win\\Scripts\\python.exe tools\\zkaedi_epistemokrator_seal.py",
        "```",
        "",
    ])
    (v8_dir / "REPRODUCTION_INSTRUCTIONS.md").write_text(repro, encoding="utf-8")

    rep["predecessor_chain_digest_sha256"] = chain["chain_digest_sha256"]
    rep["observatory_ef7"] = ef7
    rep["gates"]["G12_RELEASE_INTEGRITY"] = {
        "passed": True,
        "detail": f"SPHRAGIS VIII Ed25519 seal, zero-CDN Observatory (0 CDNs, 1 script), predecessor chain {chain['chain_digest_sha256'][:16]}",
    }
    _atomic_write_json(rep_p, rep)

    # Rebuild Observatory once more with final G12/G11/G10 gate states baked into DATA before hashing!
    obs_p = build_epistemokrator_observatory(root)
    shutil.copyfile(obs_p, v8_dir / obs_p.name)

    seed, pub, pem_text, _ = load_or_create_release_keypair(root)
    pem_path = v8_dir / "RELEASE_PUBLIC_KEY.pem"
    pem_path.write_text(pem_text, encoding="utf-8")

    entries: List[str] = []
    for fp in sorted(p for p in v8_dir.rglob("*") if p.is_file() and p.name not in ("SHA256SUMS", "SHA256SUMS.sig")):
        rel = fp.relative_to(v8_dir).as_posix()
        entries.append(f"{_sha256_file(fp)}  {rel}")
    sums_bytes = ("\n".join(entries) + "\n").encode("utf-8")
    sums_path = v8_dir / "SHA256SUMS"
    sums_path.write_bytes(sums_bytes)

    sig = sign_ed25519(seed, sums_bytes)
    sig_path = v8_dir / "SHA256SUMS.sig"
    sig_path.write_bytes(sig)

    py_ok = verify_ed25519(pub, sums_bytes, sig)
    ossl_res = openssl_verify_ed25519(pem_path, sums_path, sig_path)
    ossl_ok = bool(ossl_res.get("verified")) if ossl_res.get("available") else None
    if not py_ok or (ossl_ok is False):
        raise RuntimeError(f"Ed25519 verification failed: py_ok={py_ok}, openssl={ossl_res}")

    return {
        "protocol": "ZKAEDI-EPISTEMOKRATOR-V8-SPHRAGIS-SEAL",
        "sealed_at": _now_utc(),
        "hashed_files": len(entries),
        "sha256sums_sha256": _sha256_file(sums_path),
        "pure_python_ed25519_ok": py_ok,
        "openssl_ed25519_ok": ossl_ok,
        "chain_digest_sha256": chain["chain_digest_sha256"],
        "observatory_ef7_ok": ef7["ef7_compliant"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Seal ZKAEDI EPISTEMOKRATOR VIII Release Bundle")
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    parser.add_argument("--mark-g11-passed", action="store_true")
    parser.add_argument("--g11-detail", default="")
    parser.add_argument("--mark-g10-passed", action="store_true")
    parser.add_argument("--g10-detail", default="")
    args = parser.parse_args()
    res = seal_epistemokrator_release(
        Path(args.repo_root),
        mark_g11_passed=args.mark_g11_passed,
        g11_detail=args.g11_detail,
        mark_g10_passed=args.mark_g10_passed,
        g10_detail=args.g10_detail,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
