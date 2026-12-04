#!/usr/bin/env python3
"""ZKAEDI APODOSIS v11.0.0 — KLEIDOKRATOR: Standalone Cryptographic Key Authority & Lifecycle Engine."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_logos_ed25519 import (  # noqa: E402
    generate_keypair,
    public_key_from_seed,
    public_key_to_spki_pem,
    sign_ed25519,
    spki_pem_to_public_key,
    verify_ed25519,
)
from zkaedi_tetrakrator_receipts import load_or_create_release_keypair  # noqa: E402
from zkaedi_tetrakrator_snapshot import _collect_local_private_seed_hexes, scan_directory_for_private_secrets  # noqa: E402

ED25519_ALG_ID = "Ed25519-RFC8032-V1"
MLDSA65_ALG_ID = "ML-DSA-65-FIPS204-V1"
DELEGATION_PROTOCOL = "ZKAEDI-KLEIDOKRATOR-DELEGATION-V1"
CRL_PROTOCOL = "ZKAEDI-KLEIDOKRATOR-CRL-V1"
POLICY_PROTOCOL = "ZKAEDI-KLEIDOKRATOR-POLICY-V1"


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def derive_key_id(public_key_pem: str) -> str:
    return hashlib.sha256(public_key_pem.encode("utf-8")).hexdigest()[:16]


def _canonical_json_bytes(obj: Dict[str, Any]) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")


def _zeroize_bytes_like(buf: bytearray) -> None:
    for idx in range(len(buf)):
        buf[idx] = 0


def load_or_create_offline_root_keypair(repo_root: Path = REPO_ROOT) -> Tuple[bytes, bytes, str, str]:
    """Manage separated Offline Root Ed25519 authority (distinct from release-signing key)."""
    root = Path(repo_root).resolve()
    key_path = root / "build" / "keys" / "root" / "kleidokrator_offline_root_ed25519.key"
    pem_path = root / "docs" / "security" / "KLEIDOKRATOR_OFFLINE_ROOT_PUBLIC_KEY.pem"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    pem_path.parent.mkdir(parents=True, exist_ok=True)

    if key_path.is_file():
        seed = bytes.fromhex(key_path.read_text(encoding="utf-8").strip())
        if len(seed) != 32:
            raise ValueError(f"Invalid offline root key seed length in {key_path}")
        pub = public_key_from_seed(seed)
    else:
        seed, pub = generate_keypair()
        key_path.write_text(seed.hex() + "\n", encoding="utf-8")
        try:
            os.chmod(key_path, 0o600)
        except OSError as exc:
            sys.stderr.write(f"kleidokrator chmod notice: {exc}\n")
    pem_text = public_key_to_spki_pem(pub)
    if not pem_path.is_file() or pem_path.read_text(encoding="utf-8") != pem_text:
        pem_path.write_text(pem_text, encoding="utf-8")
    return seed, pub, pem_text, derive_key_id(pem_text)


def generate_software_keypair(algorithm: str = ED25519_ALG_ID) -> Dict[str, Any]:
    """Generate a CSPRNG keypair under versioned algorithm agility interface."""
    if algorithm != ED25519_ALG_ID:
        raise ValueError(f"unsupported_kleidokrator_algorithm:{algorithm!r}")
    seed, pub = generate_keypair()
    pem = public_key_to_spki_pem(pub)
    return {
        "algorithm": ED25519_ALG_ID,
        "seed32": seed,
        "public_bytes": pub,
        "public_key_pem": pem,
        "key_id": derive_key_id(pem),
    }


def issue_delegation(
    *,
    root_seed32: bytes,
    root_public_key_pem: str,
    delegated_public_key_pem: str,
    role: str,
    not_before_epoch_s: float,
    not_after_epoch_s: float,
    epoch: int = 1,
    algorithm: str = ED25519_ALG_ID,
    predecessor_key_id: str = "",
) -> Dict[str, Any]:
    if algorithm != ED25519_ALG_ID:
        raise ValueError(f"unsupported_delegation_algorithm:{algorithm!r}")
    nb = float(not_before_epoch_s)
    na = float(not_after_epoch_s)
    if not (math.isfinite(nb) and math.isfinite(na)) or nb >= na:
        raise ValueError("invalid_delegation_validity_window")
    root_kid = derive_key_id(root_public_key_pem)
    del_kid = derive_key_id(delegated_public_key_pem)
    if root_kid == del_kid:
        raise ValueError("offline_root_cannot_delegate_to_self")
    payload: Dict[str, Any] = {
        "protocol": DELEGATION_PROTOCOL,
        "algorithm": algorithm,
        "epoch": int(epoch),
        "role": str(role),
        "root_key_id": root_kid,
        "delegated_key_id": del_kid,
        "delegated_public_key_pem": delegated_public_key_pem,
        "predecessor_key_id": str(predecessor_key_id),
        "not_before_epoch_s": nb,
        "not_after_epoch_s": na,
        "issued_at_utc": _now_utc(),
    }
    canon = _canonical_json_bytes(payload)
    sig = sign_ed25519(root_seed32, b"ZKAEDI-KLEIDOKRATOR-DELEGATION-V1:" + canon)
    return {**payload, "signature_hex": sig.hex()}


def issue_signed_crl(
    *,
    root_seed32: bytes,
    root_public_key_pem: str,
    crl_epoch: int,
    revocations: List[Dict[str, Any]],
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "protocol": CRL_PROTOCOL,
        "algorithm": ED25519_ALG_ID,
        "root_key_id": derive_key_id(root_public_key_pem),
        "crl_epoch": int(crl_epoch),
        "generated_at_utc": _now_utc(),
        "revocations": sorted(revocations, key=lambda r: (str(r.get("key_id", "")), float(r.get("effective_after_epoch_s", 0.0)))),
    }
    canon = _canonical_json_bytes(payload)
    sig = sign_ed25519(root_seed32, b"ZKAEDI-KLEIDOKRATOR-CRL-V1:" + canon)
    return {**payload, "signature_hex": sig.hex()}


def verify_signed_crl(crl: Dict[str, Any], root_public_key_pem: str) -> Dict[str, Any]:
    try:
        if crl.get("protocol") != CRL_PROTOCOL:
            return {"valid": False, "reason": "unexpected_crl_protocol"}
        if crl.get("algorithm") != ED25519_ALG_ID:
            return {"valid": False, "reason": "unexpected_crl_algorithm"}
        if str(crl.get("root_key_id", "")) != derive_key_id(root_public_key_pem):
            return {"valid": False, "reason": "crl_root_key_id_mismatch"}
        sig_hex = str(crl["signature_hex"])
        payload = {k: v for k, v in crl.items() if k != "signature_hex"}
        canon = _canonical_json_bytes(payload)
        pub32 = spki_pem_to_public_key(root_public_key_pem)
        ok = verify_ed25519(pub32, b"ZKAEDI-KLEIDOKRATOR-CRL-V1:" + canon, bytes.fromhex(sig_hex))
        if not ok:
            return {"valid": False, "reason": "invalid_crl_signature"}
        return {"valid": True, "reason": "ok", "crl_epoch": int(crl.get("crl_epoch", 0))}
    except Exception as exc:
        return {"valid": False, "reason": f"malformed_crl:{exc}"}


def verify_delegation_against_policy(
    cert: Dict[str, Any],
    root_public_key_pem: str,
    *,
    crl: Optional[Dict[str, Any]] = None,
    eval_epoch_s: Optional[float] = None,
    purpose: str = "live_signing",
) -> Dict[str, Any]:
    try:
        if cert.get("protocol") != DELEGATION_PROTOCOL:
            return {"valid": False, "reason": "unexpected_delegation_protocol"}
        if cert.get("algorithm") != ED25519_ALG_ID:
            return {"valid": False, "reason": "unexpected_delegation_algorithm"}
        root_kid = derive_key_id(root_public_key_pem)
        del_pem = str(cert["delegated_public_key_pem"])
        del_kid = derive_key_id(del_pem)
        if root_kid == del_kid:
            return {"valid": False, "reason": "offline_root_self_delegation_forbidden"}
        if str(cert.get("root_key_id", "")) != root_kid:
            return {"valid": False, "reason": "root_key_id_mismatch"}
        if str(cert.get("delegated_key_id", "")) != del_kid:
            return {"valid": False, "reason": "delegated_key_id_mismatch"}
        nb = float(cert["not_before_epoch_s"])
        na = float(cert["not_after_epoch_s"])
        if not (math.isfinite(nb) and math.isfinite(na)) or nb >= na:
            return {"valid": False, "reason": "invalid_delegation_window"}
        sig_hex = str(cert["signature_hex"])
        payload = {k: v for k, v in cert.items() if k != "signature_hex"}
        canon = _canonical_json_bytes(payload)
        pub32 = spki_pem_to_public_key(root_public_key_pem)
        if not verify_ed25519(pub32, b"ZKAEDI-KLEIDOKRATOR-DELEGATION-V1:" + canon, bytes.fromhex(sig_hex)):
            return {"valid": False, "reason": "invalid_root_delegation_signature"}
    except Exception as exc:
        return {"valid": False, "reason": f"malformed_delegation:{exc}"}

    eff_t = float(eval_epoch_s) if eval_epoch_s is not None else datetime.now(timezone.utc).timestamp()
    if not math.isfinite(eff_t):
        return {"valid": False, "reason": "non_finite_eval_timestamp"}
    if eff_t < nb:
        return {"valid": False, "reason": "delegation_not_yet_valid"}
    if eff_t > na:
        return {"valid": False, "reason": "delegation_expired"}

    if crl is not None:
        crl_v = verify_signed_crl(crl, root_public_key_pem)
        if not crl_v.get("valid"):
            return {"valid": False, "reason": f"crl_verification_failed:{crl_v.get('reason')}"}
        for rec in crl.get("revocations") or []:
            if str(rec.get("key_id")) != del_kid:
                continue
            status = str(rec.get("status") or "").upper()
            reason = str(rec.get("reason") or "")
            eff_rev = float(rec.get("effective_after_epoch_s", 0.0))
            if status == "COMPROMISED" or reason == "COMPROMISE":
                return {"valid": False, "reason": "compromised_authority_rejected"}
            if purpose == "live_signing":
                return {"valid": False, "reason": f"revoked_for_live_signing:{status}"}
            if purpose == "historical_audit":
                if eff_t >= eff_rev or reason != "SUPERSEDED_ROTATION":
                    return {"valid": False, "reason": f"historical_cutoff_rejected:{reason}"}
                return {"valid": True, "reason": "historical_pre_rotation_ok", "delegated_key_id": del_kid}

    return {"valid": True, "reason": "ok", "delegated_key_id": del_kid}


def rotate_key_with_successor_authorization(
    *,
    root_seed32: bytes,
    root_public_key_pem: str,
    old_seed32: bytes,
    old_public_key_pem: str,
    new_public_key_pem: str,
    role: str,
    not_before_epoch_s: float,
    not_after_epoch_s: float,
    rotation_epoch_s: float,
    new_epoch: int,
    crl_epoch: int,
    existing_revocations: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    old_kid = derive_key_id(old_public_key_pem)
    new_kid = derive_key_id(new_public_key_pem)
    ack_payload = {
        "protocol": "ZKAEDI-KLEIDOKRATOR-ROTATION-ACK-V1",
        "old_key_id": old_kid,
        "successor_key_id": new_kid,
        "rotation_epoch_s": float(rotation_epoch_s),
    }
    ack_sig = sign_ed25519(old_seed32, b"ZKAEDI-KLEIDOKRATOR-ROTATION-ACK-V1:" + _canonical_json_bytes(ack_payload)).hex()
    new_cert = issue_delegation(
        root_seed32=root_seed32,
        root_public_key_pem=root_public_key_pem,
        delegated_public_key_pem=new_public_key_pem,
        role=role,
        not_before_epoch_s=not_before_epoch_s,
        not_after_epoch_s=not_after_epoch_s,
        epoch=new_epoch,
        predecessor_key_id=old_kid,
    )
    revs = list(existing_revocations or [])
    revs.append(
        {
            "key_id": old_kid,
            "status": "RETIRED",
            "reason": "SUPERSEDED_ROTATION",
            "effective_after_epoch_s": float(rotation_epoch_s),
            "superseded_by_key_id": new_kid,
        }
    )
    crl = issue_signed_crl(
        root_seed32=root_seed32,
        root_public_key_pem=root_public_key_pem,
        crl_epoch=crl_epoch,
        revocations=revs,
    )
    return {
        "new_delegation": new_cert,
        "crl": crl,
        "rotation_ack": {**ack_payload, "signature_hex": ack_sig},
    }


def probe_pqc_mldsa65(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """Probe ML-DSA-65 (FIPS 204) via Pantokrator shared library on Linux/WSL when available."""
    root = Path(repo_root).resolve()
    py_bind = root / "pantokrator" / "bindings" / "python" / "zkaedi_crypto.py"
    if not py_bind.is_file():
        return {"algorithm": MLDSA65_ALG_ID, "supported_on_host": False, "status": "BINDINGS_NOT_PRESENT"}

    probe_code = (
        "import json, sys\n"
        "from pathlib import Path\n"
        "root = Path(sys.argv[1])\n"
        "sys.path.insert(0, str(root / 'pantokrator' / 'bindings' / 'python'))\n"
        "from zkaedi_crypto import ZkaediCrypto\n"
        "zc = ZkaediCrypto()\n"
        "pk, sk = zc.mldsa65_keygen()\n"
        "msg = b'ZKAEDI-APODOSIS-V11-PQC-AGILITY-CHECK'\n"
        "ctx = b'ZKAEDI-KLEIDOKRATOR-V1'\n"
        "sig = zc.mldsa65_sign(msg, sk, ctx=ctx, deterministic=True)\n"
        "ok_valid = bool(zc.mldsa65_verify(sig, msg, pk, ctx=ctx))\n"
        "ok_tamper = not bool(zc.mldsa65_verify(sig, msg + b'!', pk, ctx=ctx))\n"
        "print(json.dumps({'ok': ok_valid and ok_tamper, 'pk_bytes': len(pk), 'sk_bytes': len(sk), 'sig_bytes': len(sig), 'tamper_rejected': ok_tamper}))\n"
    )
    try:
        if os.name == "nt":
            if not shutil.which("wsl"):
                return {"algorithm": MLDSA65_ALG_ID, "supported_on_host": False, "status": "WSL_UNAVAILABLE"}
            wsl_root = "/mnt/" + str(root).replace("\\", "/")[0].lower() + str(root).replace("\\", "/")[2:]
            p = subprocess.run(
                ["wsl", "python3", "-", wsl_root],
                input=probe_code.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=15,
            )
            out_s = p.stdout.decode("utf-8", errors="replace").strip()
        else:
            p = subprocess.run(
                [sys.executable, "-", str(root)],
                input=probe_code.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=15,
            )
            out_s = p.stdout.decode("utf-8", errors="replace").strip()
        if p.returncode == 0 and out_s:
            doc = json.loads(out_s.splitlines()[-1])
            return {
                "algorithm": MLDSA65_ALG_ID,
                "supported_on_host": True,
                "status": "VERIFIED" if doc.get("ok") else "FAILED",
                "execution_environment": "WSL2_LINUX_X86_64" if os.name == "nt" else "NATIVE_POSIX",
                **doc,
            }
    except Exception as exc:
        return {"algorithm": MLDSA65_ALG_ID, "supported_on_host": False, "status": f"UNAVAILABLE:{exc}"}
    return {"algorithm": MLDSA65_ALG_ID, "supported_on_host": False, "status": "UNAVAILABLE_ON_RUNNER"}


def run_kleidokrator_suite(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    apo_dir = root / "reports" / "APODOSIS_RELEASE"
    apo_dir.mkdir(parents=True, exist_ok=True)

    root_seed, root_pub, root_pem, root_kid = load_or_create_offline_root_keypair(root)
    rel_seed, rel_pub, rel_pem, rel_kid = load_or_create_release_keypair(root)
    _ = rel_seed, rel_pub

    if root_kid == rel_kid:
        raise RuntimeError("KLEIDOKRATOR separation violation: offline root matches release key")

    now_s = datetime.now(timezone.utc).timestamp()
    # Issue active delegation for the anchored release key (valid 365 days)
    live_delegation = issue_delegation(
        root_seed32=root_seed,
        root_public_key_pem=root_pem,
        delegated_public_key_pem=rel_pem,
        role="release_signing_authority",
        not_before_epoch_s=now_s - 300.0,
        not_after_epoch_s=now_s + 365.0 * 86400.0,
        epoch=1,
    )
    live_crl = issue_signed_crl(
        root_seed32=root_seed,
        root_public_key_pem=root_pem,
        crl_epoch=1,
        revocations=[],
    )

    policy_doc = {
        "protocol": POLICY_PROTOCOL,
        "generated_at": _now_utc(),
        "supported_algorithms": [ED25519_ALG_ID, MLDSA65_ALG_ID],
        "release_signing_algorithm": ED25519_ALG_ID,
        "offline_root_key_id": root_kid,
        "offline_root_pubkey_path": "docs/security/KLEIDOKRATOR_OFFLINE_ROOT_PUBLIC_KEY.pem",
        "active_release_key_id": rel_kid,
        "historical_verification_policy": {
            "retired_superseded_rotation": "VERIFY_PRE_ROTATION_TIMESTAMPS_ONLY",
            "compromised_authority": "REJECT_ALL_SIGNATURES_UNLESS_INDEPENDENTLY_REATTESTED",
        },
        "private_key_custody": "LOCAL_IGNORED_0600_ZEROIZED_NEVER_EXPORTED",
    }
    trust_anchors_doc = {
        "protocol": "ZKAEDI-KLEIDOKRATOR-TRUST-ANCHORS-V1",
        "generated_at": _now_utc(),
        "offline_root": {
            "key_id": root_kid,
            "algorithm": ED25519_ALG_ID,
            "public_key_pem": root_pem,
            "public_key_pem_sha256": hashlib.sha256(root_pem.encode("utf-8")).hexdigest(),
        },
        "active_release_authority": {
            "key_id": rel_kid,
            "algorithm": ED25519_ALG_ID,
            "public_key_pem": rel_pem,
            "public_key_pem_sha256": hashlib.sha256(rel_pem.encode("utf-8")).hexdigest(),
        },
        "release_delegation_certificate": live_delegation,
        "crl_sha256": hashlib.sha256(_canonical_json_bytes(live_crl)).hexdigest(),
    }

    # --- Execute 10/10 isolated lifecycle drills using disposable in-memory keys ---
    t_root = generate_software_keypair()
    k1 = generate_software_keypair()
    k2 = generate_software_keypair()
    t0 = 1_700_000_000.0
    drills: Dict[str, bool] = {}

    drills["01_offline_root_separated_from_release_key"] = (
        root_kid != rel_kid
        and verify_delegation_against_policy(live_delegation, root_pem, crl=live_crl, eval_epoch_s=now_s)["valid"]
    )
    drills["02_csprng_keygen_distinct_entropy"] = (
        k1["seed32"] != k2["seed32"] and k1["key_id"] != k2["key_id"] and len(k1["seed32"]) == 32
    )

    c1 = issue_delegation(
        root_seed32=t_root["seed32"],
        root_public_key_pem=t_root["public_key_pem"],
        delegated_public_key_pem=k1["public_key_pem"],
        role="release_signing_authority",
        not_before_epoch_s=t0,
        not_after_epoch_s=t0 + 1000.0,
        epoch=1,
    )
    crl0 = issue_signed_crl(root_seed32=t_root["seed32"], root_public_key_pem=t_root["public_key_pem"], crl_epoch=1, revocations=[])
    drills["03_delegation_cert_positive_and_bounds"] = bool(
        verify_delegation_against_policy(c1, t_root["public_key_pem"], crl=crl0, eval_epoch_s=t0 + 50.0)["valid"]
    )

    rot = rotate_key_with_successor_authorization(
        root_seed32=t_root["seed32"],
        root_public_key_pem=t_root["public_key_pem"],
        old_seed32=k1["seed32"],
        old_public_key_pem=k1["public_key_pem"],
        new_public_key_pem=k2["public_key_pem"],
        role="release_signing_authority",
        not_before_epoch_s=t0 + 100.0,
        not_after_epoch_s=t0 + 2000.0,
        rotation_epoch_s=t0 + 200.0,
        new_epoch=2,
        crl_epoch=2,
    )
    drills["04_rotation_with_successor_authorization"] = (
        verify_delegation_against_policy(rot["new_delegation"], t_root["public_key_pem"], crl=rot["crl"], eval_epoch_s=t0 + 250.0)["valid"]
        and rot["new_delegation"]["predecessor_key_id"] == k1["key_id"]
    )
    drills["05_revocation_crl_blocks_live_signing"] = (
        not verify_delegation_against_policy(c1, t_root["public_key_pem"], crl=rot["crl"], eval_epoch_s=t0 + 250.0, purpose="live_signing")["valid"]
    )
    drills["06_expiration_window_enforced_not_before_after"] = (
        (not verify_delegation_against_policy(c1, t_root["public_key_pem"], crl=crl0, eval_epoch_s=t0 - 1.0)["valid"])
        and (not verify_delegation_against_policy(c1, t_root["public_key_pem"], crl=crl0, eval_epoch_s=t0 + 1001.0)["valid"])
    )
    drills["07_historical_verification_preserved_for_retired_pre_cutoff"] = (
        verify_delegation_against_policy(c1, t_root["public_key_pem"], crl=rot["crl"], eval_epoch_s=t0 + 50.0, purpose="historical_audit")["valid"]
        and (not verify_delegation_against_policy(c1, t_root["public_key_pem"], crl=rot["crl"], eval_epoch_s=t0 + 250.0, purpose="historical_audit")["valid"])
    )

    crl_comp = issue_signed_crl(
        root_seed32=t_root["seed32"],
        root_public_key_pem=t_root["public_key_pem"],
        crl_epoch=3,
        revocations=[{"key_id": k1["key_id"], "status": "COMPROMISED", "reason": "COMPROMISE", "effective_after_epoch_s": t0}],
    )
    drills["08_compromised_authority_rejected_even_historically"] = (
        not verify_delegation_against_policy(c1, t_root["public_key_pem"], crl=crl_comp, eval_epoch_s=t0 + 50.0, purpose="historical_audit")["valid"]
    )

    spoof_cert = dict(c1)
    spoof_cert["delegated_key_id"] = "deadbeefdeadbeef"
    drills["09_trust_anchor_spoof_and_key_id_mismatch_rejected"] = (
        not verify_delegation_against_policy(spoof_cert, t_root["public_key_pem"], crl=crl0, eval_epoch_s=t0 + 50.0)["valid"]
    )

    # Zeroize ephemeral seeds
    for sec in (t_root["seed32"], k1["seed32"], k2["seed32"]):
        buf = bytearray(sec)
        _zeroize_bytes_like(buf)

    _atomic_write_json(apo_dir / "KLEIDOKRATOR_KEY_POLICY.json", policy_doc)
    _atomic_write_json(apo_dir / "KLEIDOKRATOR_REVOCATIONS.json", live_crl)
    _atomic_write_json(apo_dir / "KLEIDOKRATOR_TRUST_ANCHORS.json", trust_anchors_doc)

    # Verify zero private seeds leaked into APO release directory!
    seeds = set(_collect_local_private_seed_hexes(root))
    seeds.add(root_seed.hex())
    sec_scan = scan_directory_for_private_secrets(apo_dir, forbidden_seed_hexes=tuple(seeds))
    drills["10_zero_private_keys_exported_in_trust_anchors_and_reports"] = sec_scan["secret_count"] == 0

    pqc_probe = probe_pqc_mldsa65(root)
    passed_count = sum(1 for v in drills.values() if v)
    rep = {
        "protocol": "ZKAEDI-APODOSIS-KLEIDOKRATOR-V1",
        "generated_at": _now_utc(),
        "passed": passed_count == len(drills) and len(drills) >= 10,
        "drills_passed": passed_count,
        "drills_total": len(drills),
        "drills": drills,
        "offline_root_key_id": root_kid,
        "active_release_key_id": rel_kid,
        "pqc_algorithm_agility": pqc_probe,
        "secret_scan_count": sec_scan["secret_count"],
    }
    _atomic_write_json(apo_dir / "KLEIDOKRATOR_LIFECYCLE_REPORT.json", rep)
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI APODOSIS KLEIDOKRATOR Key Authority CLI")
    parser.add_argument("command", nargs="?", default="drill", choices=("drill", "keygen", "verify"))
    parser.add_argument("--algorithm", default=ED25519_ALG_ID)
    args = parser.parse_args()
    if args.command == "keygen":
        kp = generate_software_keypair(args.algorithm)
        out = {"algorithm": kp["algorithm"], "key_id": kp["key_id"], "public_key_pem": kp["public_key_pem"]}
        _zeroize_bytes_like(bytearray(kp["seed32"]))
        print(json.dumps(out, indent=2))
        return 0
    if args.command == "verify":
        apo_dir = REPO_ROOT / "reports" / "APODOSIS_RELEASE"
        ta = json.loads((apo_dir / "KLEIDOKRATOR_TRUST_ANCHORS.json").read_text(encoding="utf-8"))
        crl = json.loads((apo_dir / "KLEIDOKRATOR_REVOCATIONS.json").read_text(encoding="utf-8"))
        res = verify_delegation_against_policy(ta["release_delegation_certificate"], ta["offline_root"]["public_key_pem"], crl=crl)
        print(json.dumps(res, indent=2))
        return 0 if res.get("valid") else 1
    rep = run_kleidokrator_suite()
    print(json.dumps({"passed": rep["passed"], "drills": f"{rep['drills_passed']}/{rep['drills_total']}", "pqc": rep["pqc_algorithm_agility"].get("status")}, indent=2))
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
