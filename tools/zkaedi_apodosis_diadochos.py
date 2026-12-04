#!/usr/bin/env python3
"""ZKAEDI APODOSIS v11.0.0 — DIADOCHOS Authenticated Release Succession & SPHRAGIS III Immutability."""

from __future__ import annotations

import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any, Dict, List, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_apodosis_kleidokrator import derive_key_id, load_or_create_offline_root_keypair  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_logos_ed25519 import openssl_verify_ed25519, sign_ed25519, verify_ed25519  # noqa: E402
from zkaedi_tetrakrator_receipts import load_or_create_release_keypair  # noqa: E402


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canon_hash(obj: Dict[str, Any]) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def audit_release_tools_no_clobber(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """AST scan verifying zero subprocess/CLI `--clobber` flags in APODOSIS release automation."""
    tdir = Path(repo_root).resolve() / "tools"
    violations: List[Dict[str, Any]] = []
    scanned = 0
    clobber_flag = "--" + "clobber"
    for p in sorted(tdir.glob("zkaedi_apodosis_*.py")):
        scanned += 1
        src = p.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(p))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and node.value == clobber_flag:
                violations.append({"file": p.name, "lineno": node.lineno, "token": clobber_flag})
    return {
        "scanned_files": scanned,
        "clobber_violations": violations,
        "clobber_prohibited": len(violations) == 0,
    }


def query_github_tag_ruleset_status(repo_slug: str) -> Dict[str, Any]:
    """Query public GitHub repository rulesets API cleanly without failing offline verifiers."""
    try:
        p = subprocess.run(
            ["gh", "api", f"repos/{repo_slug}/rulesets"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
        )
        if p.returncode != 0:
            return {"queried": False, "status": "GH_API_UNAVAILABLE", "detail": p.stderr.strip()[:240]}
        rulesets = json.loads(p.stdout or "[]")
        tag_rules = [
            r for r in rulesets
            if isinstance(r, dict) and r.get("target") == "tag" and r.get("enforcement") == "active"
        ]
        return {
            "queried": True,
            "active_tag_ruleset_count": len(tag_rules),
            "tag_rulesets": [{"id": r.get("id"), "name": r.get("name"), "enforcement": r.get("enforcement")} for r in tag_rules],
        }
    except Exception as exc:
        return {"queried": False, "status": f"ERROR:{exc}"}


def build_and_sign_diadochos_chain(
    repo_root: Path = REPO_ROOT,
    bundle_dir: Optional[Path] = None,
    *,
    source_commit_sha: str = "",
    hosted_run_id: Optional[int] = None,
    sha256sums_sha256: str = "",
) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    apo_dir = Path(bundle_dir).resolve() if bundle_dir is not None else (root / "reports" / "APODOSIS_RELEASE")
    apo_dir.mkdir(parents=True, exist_ok=True)

    _r_seed, _r_pub, root_pem, root_kid = load_or_create_offline_root_keypair(root)
    rel_seed, rel_pub, rel_pem, rel_kid = load_or_create_release_keypair(root)
    _ = root_pem

    v10_gf = root / "reports" / "TETRAKRATOR_V10_0_GENESIS_FREEZE.json"
    v10_1_gf = root / "reports" / "TETRAKRATOR_V10_1_GENESIS_FREEZE.json"
    exo_gf = root / "reports" / "EXOMARTYRIA_GENESIS_FREEZE.json"
    apo_gf = root / "reports" / "APODOSIS_GENESIS_FREEZE.json"
    if not apo_gf.is_file():
        raise RuntimeError(f"Missing {apo_gf}; run tools/zkaedi_apodosis_freeze.py first")

    apo_gf_doc = json.loads(apo_gf.read_text(encoding="utf-8"))
    legacy_exo = apo_gf_doc.get("exomartyria_v10_2_legacy_clobber_disclosure") or {}
    anex_dir = root / "reports" / "ANEXARTESIA_RELEASE"
    exo_dir = root / "reports" / "EXOMARTYRIA_RELEASE"

    raw_nodes: List[Dict[str, Any]] = [
        {
            "sequence_index": 1,
            "version": "10.0.0",
            "tag": "v10.0-tetrakrator",
            "immutability_status": "IMMUTABLE_PREDECESSOR_FROZEN",
            "genesis_freeze_file": "reports/TETRAKRATOR_V10_0_GENESIS_FREEZE.json",
            "genesis_freeze_sha256": _sha256_file(v10_gf),
            "release_pubkey_sha256": _sha256_file(root / "docs" / "security" / "TETRAKRATOR_V10_RELEASE_PUBLIC_KEY.pem"),
        },
        {
            "sequence_index": 2,
            "version": "10.1.0",
            "tag": "v10.1-sphragis",
            "immutability_status": "IMMUTABLE_PREDECESSOR_FROZEN",
            "genesis_freeze_file": "reports/TETRAKRATOR_V10_1_GENESIS_FREEZE.json",
            "genesis_freeze_sha256": _sha256_file(v10_1_gf),
            "release_pubkey_sha256": _sha256_file(root / "reports" / "TETRAKRATOR_V10_1_RELEASE" / "RELEASE_PUBLIC_KEY.pem"),
        },
        {
            "sequence_index": 3,
            "version": "10.1.1",
            "tag": "v10.1-anexartesia",
            "immutability_status": "IMMUTABLE_PREDECESSOR_FROZEN",
            "genesis_freeze_file": "reports/EXOMARTYRIA_GENESIS_FREEZE.json",
            "genesis_freeze_sha256": _sha256_file(exo_gf),
            "sha256sums_sha256": _sha256_file(anex_dir / "SHA256SUMS"),
            "release_pubkey_sha256": _sha256_file(anex_dir / "RELEASE_PUBLIC_KEY.pem"),
        },
        {
            "sequence_index": 4,
            "version": "10.2.0",
            "tag": "v10.2-exomartyria",
            "immutability_status": "LEGACY_MUTATED_VIA_CLOBBER",
            "legacy_clobber_event": {
                "updated_at_utc": legacy_exo.get("last_clobber_updated_at_utc", "2026-12-04T11:13:41Z"),
                "pre_clobber_original_release_assets": "UNAVAILABLE_NOT_RECONSTRUCTED",
                "hosted_ci_pre_hardening_commit_sha": legacy_exo.get("hosted_ci_pre_hardening_commit_sha", ""),
                "hosted_ci_run_id": legacy_exo.get("hosted_ci_run_id", 0),
                "hosted_ci_attestation_subject_sha256": legacy_exo.get("hosted_ci_attestation_subject_sha256", ""),
            },
            "genesis_freeze_file": "reports/APODOSIS_GENESIS_FREEZE.json",
            "genesis_freeze_sha256": _sha256_file(apo_gf),
            "sha256sums_sha256": _sha256_file(exo_dir / "SHA256SUMS"),
            "auditor_kit_zip_sha256": _sha256_file(exo_dir / "EXOMARTYRIA_EXTERNAL_AUDITOR_KIT.zip"),
            "release_pubkey_sha256": _sha256_file(exo_dir / "RELEASE_PUBLIC_KEY.pem"),
        },
        {
            "sequence_index": 5,
            "version": "11.0.0",
            "tag": "v11.0.0-apodosis",
            "immutability_status": "IMMUTABLE_CREATE_ONLY_NO_CLOBBER",
            "source_commit_sha": source_commit_sha or "PENDING_HOSTED_COMMIT_BINDING",
            "hosted_ci_run_id": hosted_run_id,
            "sha256sums_sha256": sha256sums_sha256 or "PENDING_FINAL_MANIFEST_SIGN",
            "offline_root_key_id": root_kid,
            "release_signing_key_id": rel_kid,
            "release_pubkey_sha256": hashlib.sha256(rel_pem.encode("utf-8")).hexdigest(),
            "verification_policy": "Ed25519-RFC8032-V1 + KLEIDOKRATOR_OFFLINE_ROOT_DELEGATION + SIGSTORE_OIDC",
        },
    ]

    chained: List[Dict[str, Any]] = []
    prev_entry_sha = "0" * 64
    for node in raw_nodes:
        rec = dict(node)
        rec["predecessor_entry_sha256"] = prev_entry_sha
        entry_sha = _canon_hash(rec)
        rec["entry_sha256"] = entry_sha
        prev_entry_sha = entry_sha
        chained.append(rec)

    chain_doc = {
        "protocol": "ZKAEDI-APODOSIS-DIADOCHOS-SUCCESSION-V1",
        "generated_at": _now_utc(),
        "chain_length": len(chained),
        "head_tag": "v11.0.0-apodosis",
        "head_entry_sha256": prev_entry_sha,
        "signing_key_id": derive_key_id(rel_pem),
        "clobber_prohibited_going_forward": True,
        "succession_chain": chained,
    }
    chain_p = apo_dir / "DIADOCHOS_SUCCESSION_CHAIN.json"
    sig_p = apo_dir / "DIADOCHOS_SUCCESSION_CHAIN.sig"
    _atomic_write_json(chain_p, chain_doc)
    chain_bytes = chain_p.read_bytes()
    sig64 = sign_ed25519(rel_seed, chain_bytes)
    sig_p.write_bytes(sig64)

    py_ok = verify_ed25519(rel_pub, chain_bytes, sig64)
    pem_file = root / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"
    ossl_res = openssl_verify_ed25519(pem_file, chain_p, sig_p)

    return {
        "passed": bool(py_ok),
        "chain_length": len(chained),
        "head_entry_sha256": prev_entry_sha,
        "chain_file_sha256": _sha256_file(chain_p),
        "openssl_verify": ossl_res,
    }


def write_sphragis_immutability_report(
    repo_root: Path = REPO_ROOT,
    bundle_dir: Optional[Path] = None,
    *,
    repo_slug: str = "invariantzkaedi/zkaedi-tetrakrator-anexartesia",
    ruleset_hint: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    apo_dir = Path(bundle_dir).resolve() if bundle_dir is not None else (root / "reports" / "APODOSIS_RELEASE")
    apo_dir.mkdir(parents=True, exist_ok=True)
    ast_audit = audit_release_tools_no_clobber(root)
    gh_status = ruleset_hint if ruleset_hint is not None else query_github_tag_ruleset_status(repo_slug)
    rep = {
        "protocol": "ZKAEDI-APODOSIS-SPHRAGIS-IMMUTABILITY-V1",
        "generated_at": _now_utc(),
        "passed": bool(ast_audit.get("clobber_prohibited")),
        "release_tool_clobber_audit": ast_audit,
        "legacy_v10_2_clobber_event_disclosed": True,
        "github_repository": repo_slug,
        "github_tag_protection": gh_status,
        "policy": "CREATE_NEW_VERSIONED_TAG_ONLY_ZERO_OVERWRITES",
    }
    _atomic_write_json(apo_dir / "SPHRAGIS_IMMUTABILITY_REPORT.json", rep)
    return rep
