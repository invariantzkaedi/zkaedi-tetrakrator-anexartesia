#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.1 (SPHRAGIS) — Standalone Public-Key-Only Verifier & ANTIMARTYRIA I Meta-Verifier.
Can execute either from tools/ inside the repo OR completely standalone inside reports/TETRAKRATOR_V10_1_RELEASE/
with zero private keys and zero dependency on internal source paths."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple

sys.dont_write_bytecode = True

# --- Embedded Pure-Python RFC 8032 Ed25519 Primitives (Zero External Dependencies) ---
_P = (1 << 255) - 19
_L = (1 << 252) + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _P - 2, _P)) % _P
_SQRT_M1 = pow(2, (_P - 1) // 4, _P)
_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")

_RFC8032_VECTORS: Tuple[Tuple[str, str, str, str], ...] = (
    (
        "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
        "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
    ),
    (
        "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
        "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
        "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
        "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00",
    ),
    (
        "c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
        "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025",
        "af82",
        "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac"
        "18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a",
    ),
)


def _ed_recover_x(y: int, sign: int) -> Optional[int]:
    if y >= _P:
        return None
    x2 = ((y * y - 1) * pow(_D * y * y + 1, _P - 2, _P)) % _P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = (x * _SQRT_M1) % _P
    if (x * x - x2) % _P != 0:
        return None
    if (x & 1) != sign:
        x = _P - x
    return x


_BY = (4 * pow(5, _P - 2, _P)) % _P
_BX = _ed_recover_x(_BY, 0)
assert _BX is not None
_BASE_PT = (_BX, _BY, 1, (_BX * _BY) % _P)
_ID_PT = (0, 1, 1, 0)


def _pt_add(p: Tuple[int, int, int, int], q: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
    x1, y1, z1, t1 = p
    x2, y2, z2, t2 = q
    a = ((y1 - x1) * (y2 - x2)) % _P
    b = ((y1 + x1) * (y2 + x2)) % _P
    c = (2 * _D * t1 * t2) % _P
    d = (2 * z1 * z2) % _P
    e, f, g, h = (b - a) % _P, (d - c) % _P, (d + c) % _P, (b + a) % _P
    return ((e * f) % _P, (g * h) % _P, (f * g) % _P, (e * h) % _P)


def _pt_dbl(p: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
    x1, y1, z1, _ = p
    a, b, c = (x1 * x1) % _P, (y1 * y1) % _P, (2 * z1 * z1) % _P
    h = (a + b) % _P
    e = (h - ((x1 + y1) * (x1 + y1)) % _P) % _P
    g = (a - b) % _P
    f = (c + g) % _P
    return ((e * f) % _P, (g * h) % _P, (f * g) % _P, (e * h) % _P)


def _pt_mul(s: int, p: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
    acc, addend, k = _ID_PT, p, s
    while k > 0:
        if k & 1:
            acc = _pt_add(acc, addend)
        addend = _pt_dbl(addend)
        k >>= 1
    return acc


def _pt_enc(p: Tuple[int, int, int, int]) -> bytes:
    x, y, z, _ = p
    zi = pow(z, _P - 2, _P)
    return (((y * zi) % _P) | ((((x * zi) % _P) & 1) << 255)).to_bytes(32, "little")


def _pt_dec(data: bytes) -> Optional[Tuple[int, int, int, int]]:
    if len(data) != 32:
        return None
    val = int.from_bytes(data, "little")
    y, sign = val & ((1 << 255) - 1), (val >> 255) & 1
    x = _ed_recover_x(y, sign)
    return None if x is None else (x, y, 1, (x * y) % _P)


def _ed_expand(seed32: bytes) -> Tuple[int, bytes]:
    h = hashlib.sha512(seed32).digest()
    ab = bytearray(h[:32])
    ab[0] &= 248
    ab[31] &= 127
    ab[31] |= 64
    return int.from_bytes(ab, "little"), h[32:]


def _ed_sign(seed32: bytes, msg: bytes) -> bytes:
    a, prefix = _ed_expand(seed32)
    pub = _pt_enc(_pt_mul(a, _BASE_PT))
    r = int.from_bytes(hashlib.sha512(prefix + msg).digest(), "little") % _L
    r_enc = _pt_enc(_pt_mul(r, _BASE_PT))
    k = int.from_bytes(hashlib.sha512(r_enc + pub + msg).digest(), "little") % _L
    return r_enc + ((r + k * a) % _L).to_bytes(32, "little")


def _ed_verify(pub32: bytes, msg: bytes, sig64: bytes) -> bool:
    if len(pub32) != 32 or len(sig64) != 64:
        return False
    a_pt = _pt_dec(pub32)
    r_pt = _pt_dec(sig64[:32])
    if a_pt is None or r_pt is None:
        return False
    s = int.from_bytes(sig64[32:], "little")
    if s >= _L:
        return False
    k = int.from_bytes(hashlib.sha512(sig64[:32] + pub32 + msg).digest(), "little") % _L
    lhs = _pt_mul(s, _BASE_PT)
    rhs = _pt_add(r_pt, _pt_mul(k, a_pt))
    return ((lhs[0] * rhs[2] - rhs[0] * lhs[2]) % _P == 0) and ((lhs[1] * rhs[2] - rhs[1] * lhs[2]) % _P == 0)


def _ed_pubkey_from_seed(seed32: bytes) -> bytes:
    a, _ = _ed_expand(seed32)
    return _pt_enc(_pt_mul(a, _BASE_PT))


def _pub32_to_pem(pub32: bytes) -> str:
    b64 = base64.encodebytes(_SPKI_PREFIX + pub32).decode("ascii").strip()
    return f"-----BEGIN PUBLIC KEY-----\n{b64}\n-----END PUBLIC KEY-----\n"


def _pem_to_pub32(pem_text: str) -> bytes:
    body = "".join(ln.strip() for ln in pem_text.splitlines() if ln.strip() and not ln.strip().startswith("-----"))
    der = base64.b64decode(body)
    if len(der) != len(_SPKI_PREFIX) + 32 or not der.startswith(_SPKI_PREFIX):
        raise ValueError("Invalid Ed25519 SPKI PEM header")
    return der[len(_SPKI_PREFIX) :]


def _rfc8032_selfcheck() -> bool:
    for seed_h, pub_h, msg_h, sig_h in _RFC8032_VECTORS:
        seed, pub, msg, sig = bytes.fromhex(seed_h), bytes.fromhex(pub_h), bytes.fromhex(msg_h), bytes.fromhex(sig_h)
        if _ed_pubkey_from_seed(seed) != pub or not _ed_verify(pub, msg, sig):
            return False
    return True


def _to_wsl_path(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def _openssl_verify(pem_p: Path, msg_p: Path, sig_p: Path) -> Dict[str, Any]:
    for cmd in (["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(pem_p), "-rawin", "-in", str(msg_p), "-sigfile", str(sig_p)],):
        try:
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
            return {"backend": "native_openssl", "ok": proc.returncode == 0, "output": (proc.stdout + proc.stderr).strip()}
        except OSError:
            break
    proc = subprocess.run(
        ["wsl", "openssl", "pkeyutl", "-verify", "-pubin", "-inkey", _to_wsl_path(pem_p), "-rawin", "-in", _to_wsl_path(msg_p), "-sigfile", _to_wsl_path(sig_p)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=15,
    )
    return {"backend": "wsl_openssl", "ok": proc.returncode == 0, "output": (proc.stdout + proc.stderr).strip()}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


BUNDLE_REQUIRED_FILES: Tuple[str, ...] = (
    "SPHRAGIS_KEY_SEPARATION_REPORT.json",
    "SPHRAGIS_SECRET_EXCLUSION_REPORT.json",
    "ALETHEIA_BACKEND_TRUTH_REPORT.json",
    "ORTHOTES_NUMERICAL_CONTRACT_REPORT.json",
    "AKINESIA_CAPTURE_INTEGRITY_REPORT.json",
    "MNEMOSYNE_DURABLE_REPLAY_REPORT.json",
    "ANTIMARTYRIA_SEMANTIC_MUTATION_REPORT.json",
    "SYNCHRONIA_II_100K_REPORT.json",
    "DIALEKTOS_MCP_PROTOCOL_REPORT.json",
    "METRON_SECURITY_OVERHEAD_REPORT.json",
    "REGRESSION_FOSSILS.json",
    "PREREGISTERED_THRESHOLDS.json",
    "COMPATIBILITY_MATRIX.json",
    "SBOM.json",
    "SECURITY_MODEL.md",
    "KEY_ROTATION_GUIDE.md",
    "MIGRATION_GUIDE.md",
    "REPRODUCTION_INSTRUCTIONS.md",
    "TETRAKRATOR_V10_1_VERIFY.py",
    "TETRAKRATOR_V10_1_EXTERNAL_AUDITOR.py",
    "TETRAKRATOR_V10_1_RELEASE_REPORT.json",
    "SHA256SUMS",
    "SHA256SUMS.sig",
    "RELEASE_PUBLIC_KEY.pem",
)

HASHED_BUNDLE_FILES: Tuple[str, ...] = tuple(f for f in BUNDLE_REQUIRED_FILES if f not in ("SHA256SUMS", "SHA256SUMS.sig"))

_PEM_PRIV_MARKER = base64.b64decode("LS0tLS1CRUdJTiBQUklWQVRFIEtFWQ==")
_PEM_RSA_PRIV_MARKER = base64.b64decode("LS0tLS1CRUdJTiBSU0EgUFJJVkFURSBLRVk=")
_PEM_EC_PRIV_MARKER = base64.b64decode("LS0tLS1CRUdJTiBFQyBQUklWQVRFIEtFWQ==")


def _scan_bundle_for_secrets(bundle_dir: Path) -> Tuple[int, List[str]]:
    findings: List[str] = []
    for dirpath, _dns, fns in os.walk(bundle_dir):
        for fn in sorted(fns):
            p = Path(dirpath) / fn
            if p.is_symlink():
                findings.append(f"symlink:{fn}")
                continue
            if not p.is_file():
                continue
            low_name = fn.lower()
            if low_name.endswith((".key", ".p12", ".pfx")) or low_name == ".sphragis_key":
                findings.append(f"forbidden_key_file:{fn}")
                continue
            raw = p.read_bytes()
            if _PEM_PRIV_MARKER in raw or _PEM_RSA_PRIV_MARKER in raw or _PEM_EC_PRIV_MARKER in raw:
                findings.append(f"pem_private_key_header:{fn}")
    return len(findings), findings


def _default_bundle_dir() -> Path:
    here = Path(__file__).resolve().parent
    if (here / "TETRAKRATOR_V10_1_RELEASE_REPORT.json").is_file():
        return here
    candidate = here.parent / "reports" / "TETRAKRATOR_V10_1_RELEASE"
    return candidate


def _read_json(p: Path) -> Dict[str, Any]:
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def verify_tetrakrator_v10_1_bundle(
    bundle_dir: Optional[Path] = None,
    *,
    expected_pubkey_sha256: Optional[str] = None,
    check_openssl: bool = True,
    check_antimartyria_report: bool = True,
) -> Dict[str, Any]:
    """Fail-closed 14-check verifier of the portable public-key-only v10.1 release bundle."""
    bdir = Path(bundle_dir).resolve() if bundle_dir is not None else _default_bundle_dir()
    errors: List[str] = []
    checks: Dict[str, bool] = {}

    missing = [f for f in BUNDLE_REQUIRED_FILES if not (bdir / f).is_file()]
    checks["1_all_24_bundle_artifacts_present"] = len(missing) == 0
    if missing:
        errors.append(f"Missing bundle artifacts: {missing}")

    sums_p = bdir / "SHA256SUMS"
    sig_p = bdir / "SHA256SUMS.sig"
    pem_p = bdir / "RELEASE_PUBLIC_KEY.pem"

    sums_ok = False
    ed_ok = False
    if sums_p.is_file() and sig_p.is_file() and pem_p.is_file():
        sums_bytes = sums_p.read_bytes()
        lines = [ln.strip() for ln in sums_bytes.decode("utf-8").splitlines() if ln.strip()]
        seen_names: set[str] = set()
        hash_ok = True
        for ln in lines:
            parts = ln.split(None, 1)
            if len(parts) != 2 or len(parts[0]) != 64:
                hash_ok = False
                errors.append(f"Malformed SHA256SUMS line: {ln}")
                continue
            dig, rel = parts[0], parts[1].strip()
            seen_names.add(rel)
            tp = bdir / rel
            if not tp.is_file() or _sha256_file(tp) != dig:
                hash_ok = False
                errors.append(f"SHA256SUMS mismatch: {rel}")
        missing_hashed = [f for f in HASHED_BUNDLE_FILES if f not in seen_names]
        if missing_hashed:
            hash_ok = False
            errors.append(f"Required bundle files excluded from SHA256SUMS: {missing_hashed}")
        sums_ok = hash_ok and ("TETRAKRATOR_V10_1_VERIFY.py" in seen_names) and ("TETRAKRATOR_V10_1_EXTERNAL_AUDITOR.py" in seen_names)

        try:
            pem_txt = pem_p.read_text(encoding="utf-8")
            if expected_pubkey_sha256 is not None and _sha256_file(pem_p) != expected_pubkey_sha256:
                errors.append("Pinned RELEASE_PUBLIC_KEY.pem SHA-256 mismatch")
                ed_ok = False
            else:
                pub32 = _pem_to_pub32(pem_txt)
                sig64 = sig_p.read_bytes()
                py_ok = _ed_verify(pub32, sums_bytes, sig64)
                rfc_ok = _rfc8032_selfcheck()
                ossl_ok = bool(_openssl_verify(pem_p, sums_p, sig_p).get("ok")) if check_openssl else True
                ed_ok = py_ok and rfc_ok and ossl_ok
                if not ed_ok:
                    errors.append(f"Ed25519 verification failed: py={py_ok} rfc={rfc_ok} ossl={ossl_ok}")
        except (ValueError, OSError) as exc:
            errors.append(f"Ed25519 parse error: {exc}")

    checks["2_sha256sums_zero_exclusions"] = sums_ok
    checks["3_ed25519_and_openssl"] = ed_ok

    rel = _read_json(bdir / "TETRAKRATOR_V10_1_RELEASE_REPORT.json")
    prereg = _read_json(bdir / "PREREGISTERED_THRESHOLDS.json")
    rel_ok = (
        rel.get("overall_status") == "LOCAL_PASS"
        and rel.get("local_checklist_passed") == "13/13"
        and bool(prereg.get("championship_thresholds"))
    )
    if not rel_ok:
        errors.append("Release status or preregistration check failed")
    checks["4_release_status_and_preregistration"] = rel_ok

    hb = rel.get("honest_hardware_boundaries") or {}
    honest_ok = (
        rel.get("hosted_ci_status") == "PENDING_GITHUB_ACTIONS_EXECUTION"
        and rel.get("external_certification") == "PENDING_OFF_HOST_REPRODUCTION"
        and hb.get("xdna2_vitisai_ep") == "NOT_SUPPORTED"
        and hb.get("attestation_boundary") == "RUNTIME_OBSERVED_AND_CRYPTOGRAPHIC_SIGNATURE_ONLY_NOT_HARDWARE_ATTESTATION"
    )
    if not honest_ok:
        errors.append("Honest CI or hardware boundary invariant violated")
    checks["5_honest_ci_and_hardware_boundaries"] = honest_ok

    ksep = _read_json(bdir / "SPHRAGIS_KEY_SEPARATION_REPORT.json")
    auth_block = ksep.get("authorities") or {}
    ksep_ok = (
        bool(ksep.get("passed"))
        and int(auth_block.get("distinct_authorities_count", 0)) == 3
        and bool((ksep.get("checks") or {}).get("revoked_key_immediately_rejected"))
        and bool((ksep.get("checks") or {}).get("rotated_key_still_verifies_prior_receipt"))
    )
    if not ksep_ok:
        errors.append("SPHRAGIS key separation / rotation / revocation check failed")
    checks["6_sphragis_key_sovereignty"] = ksep_ok

    secexc = _read_json(bdir / "SPHRAGIS_SECRET_EXCLUSION_REPORT.json")
    live_sec_n, live_sec_list = _scan_bundle_for_secrets(bdir)
    sec_ok = (
        bool(secexc.get("passed"))
        and int(secexc.get("exported_private_keys_found", 1)) == 0
        and int(secexc.get("snapshot_secret_count", 1)) == 0
        and int(secexc.get("private_key_env_vars_injected", 1)) == 0
        and live_sec_n == 0
    )
    if not sec_ok:
        errors.append(f"Private secret exclusion violated: report={secexc.get('exported_private_keys_found')} live={live_sec_list}")
    checks["7_zero_private_keys_exported"] = sec_ok

    ale = _read_json(bdir / "ALETHEIA_BACKEND_TRUTH_REPORT.json")
    ale_ok = (
        bool(ale.get("passed"))
        and int(ale.get("spoof_attempts_rejected", 0)) >= 10_000
        and int(ale.get("spoof_attempts_rejected", 0)) == int(ale.get("spoof_attempts_tested", -1))
        and int(ale.get("false_execution_attributions", 1)) == 0
        and bool(ale.get("dml_node_placement_verified"))
    )
    if not ale_ok:
        errors.append("ALETHEIA backend truth invariant violated")
    checks["8_aletheia_backend_truth"] = ale_ok

    ort = _read_json(bdir / "ORTHOTES_NUMERICAL_CONTRACT_REPORT.json")
    ort_ok = (
        bool(ort.get("passed"))
        and int(ort.get("differential_cases_total", 0)) >= 100_000
        and int(ort.get("false_verification_claims", 1)) == 0
        and bool(ort.get("large_int64_above_2p53_trap_caught"))
        and bool(ort.get("refused_to_sign_verified_on_failure"))
    )
    if not ort_ok:
        errors.append("ORTHOTES numerical contract invariant violated")
    checks["9_orthotes_numerical_truth"] = ort_ok

    mne = _read_json(bdir / "MNEMOSYNE_DURABLE_REPLAY_REPORT.json")
    mne_ok = (
        bool(mne.get("passed"))
        and int(mne.get("replay_attempts_rejected", 0)) >= 100_000
        and int(mne.get("replay_false_accepts", 1)) == 0
        and bool(mne.get("stateless_verify_repeatable_3x"))
        and bool(mne.get("cross_restart_subprocess_rejected"))
    )
    if not mne_ok:
        errors.append("MNEMOSYNE durable WAL replay invariant violated")
    checks["10_mnemosyne_durable_replay"] = mne_ok

    syn = _read_json(bdir / "SYNCHRONIA_II_100K_REPORT.json")
    syn_ok = (
        bool(syn.get("passed"))
        and int(syn.get("processes", 0)) == 16
        and int(syn.get("publications_succeeded", 0)) >= 100_000
        and int(syn.get("corrupted_or_torn_artifacts", 1)) == 0
        and int(syn.get("deadlocks", 1)) == 0
        and int(syn.get("distinct_content_writes", 0)) > 0
    )
    if not syn_ok:
        errors.append("SYNCHRONIA II 100K concurrency invariant violated")
    checks["11_synchronia_ii_100k"] = syn_ok

    aki = _read_json(bdir / "AKINESIA_CAPTURE_INTEGRITY_REPORT.json")
    aki_ok = (
        bool(aki.get("passed"))
        and int(aki.get("adversarial_trials_rejected", 0)) >= 10_000
        and int(aki.get("adversarial_trials_rejected", 0)) == int(aki.get("adversarial_trials_total", -1))
        and int(aki.get("accepted_corrupted_snapshots", 1)) == 0
        and bool(aki.get("live_capture_time_race_rejected"))
    )
    if not aki_ok:
        errors.append("AKINESIA capture integrity invariant violated")
    checks["12_akinesia_capture_integrity"] = aki_ok

    dia = _read_json(bdir / "DIALEKTOS_MCP_PROTOCOL_REPORT.json")
    dia_ok = (
        bool(dia.get("passed"))
        and bool(dia.get("subprocess_stdio"))
        and int(dia.get("schemas_valid_count", 0)) == 6
        and sum(1 for v in (dia.get("tools_tested_over_stdio") or {}).values() if v) == 6
    )
    if not dia_ok:
        errors.append("DIALEKTOS MCP stdio schema invariant violated")
    checks["13_dialektos_mcp_protocol"] = dia_ok

    if check_antimartyria_report:
        ant = _read_json(bdir / "ANTIMARTYRIA_SEMANTIC_MUTATION_REPORT.json")
        ant_ok = (
            bool(ant.get("passed"))
            and bool(ant.get("clean_baseline_passed"))
            and int(ant.get("mutations_caught", 0)) >= 12
            and int(ant.get("mutations_caught", 0)) == int(ant.get("total_mutations", -1))
        )
        if not ant_ok:
            errors.append("ANTIMARTYRIA semantic meta-verification invariant violated")
        checks["14_antimartyria_semantic_mutations"] = ant_ok

    return {"ok": len(errors) == 0 and all(checks.values()), "checks": checks, "errors": errors, "bundle_dir": str(bdir)}


def _resign_sandbox_bundle(tdir: Path, eph_seed: bytes, eph_pem: str, *, exclude_file: Optional[str] = None) -> None:
    (tdir / "RELEASE_PUBLIC_KEY.pem").write_text(eph_pem, encoding="utf-8")
    lines: List[str] = []
    for rel in HASHED_BUNDLE_FILES:
        if exclude_file is not None and rel == exclude_file:
            continue
        tp = tdir / rel
        if tp.is_file():
            lines.append(f"{_sha256_file(tp)}  {rel}")
    sums_bytes = ("\n".join(lines) + "\n").encode("utf-8")
    (tdir / "SHA256SUMS").write_bytes(sums_bytes)
    (tdir / "SHA256SUMS.sig").write_bytes(_ed_sign(eph_seed, sums_bytes))


def run_antimartyria_authenticated_meta_verifier(bundle_dir: Optional[Path] = None) -> Dict[str, Any]:
    """ANTIMARTYRIA I: Assert clean ephemeral-signed baseline passes, then verify 12 authenticated
    semantic mutations are caught by their EXACT intended predicate (never by SHA-256 mismatch!)."""
    bdir = Path(bundle_dir).resolve() if bundle_dir is not None else _default_bundle_dir()
    eph_seed = secrets.token_bytes(32)
    eph_pub = _ed_pubkey_from_seed(eph_seed)
    eph_pem = _pub32_to_pem(eph_pub)

    mutations: Dict[str, Dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="zkaedi_antimartyria_") as tmp:
        tdir = Path(tmp) / "bundle_sandbox"
        tdir.mkdir(parents=True, exist_ok=True)
        for fn in BUNDLE_REQUIRED_FILES:
            src = bdir / fn
            if src.is_file():
                shutil.copyfile(src, tdir / fn)

        _resign_sandbox_bundle(tdir, eph_seed, eph_pem)
        baseline = verify_tetrakrator_v10_1_bundle(tdir, check_openssl=False, check_antimartyria_report=False)
        baseline_ok = bool(baseline.get("ok"))
        if not baseline_ok:
            return {
                "protocol": "ZKAEDI-TETRAKRATOR-ANTIMARTYRIA-I-V10-1",
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "passed": False,
                "clean_baseline_passed": False,
                "baseline_errors": baseline.get("errors"),
                "mutations_caught": 0,
                "total_mutations": 12,
                "mutations": {},
            }

        def _check_semantic_mutation(
            mut_id: str,
            filename: str,
            mutator: Any,
            expected_predicate: str,
            *,
            require_hash_sig_pass: bool = True,
        ) -> None:
            orig_bytes = (tdir / filename).read_bytes()
            mutator(tdir)
            if require_hash_sig_pass:
                _resign_sandbox_bundle(tdir, eph_seed, eph_pem)
            res = verify_tetrakrator_v10_1_bundle(tdir, check_openssl=False, check_antimartyria_report=False)
            cks = res["checks"]
            caught = (not res["ok"]) and (cks.get(expected_predicate) is False)
            if require_hash_sig_pass:
                caught = caught and bool(cks.get("2_sha256sums_zero_exclusions")) and bool(cks.get("3_ed25519_and_openssl"))
            mutations[mut_id] = {
                "caught_by_intended_predicate": caught,
                "expected_predicate": expected_predicate,
                "predicate_value": cks.get(expected_predicate),
                "hash_and_sig_passed": bool(cks.get("2_sha256sums_zero_exclusions") and cks.get("3_ed25519_and_openssl")),
                "overall_ok": bool(res["ok"]),
            }
            (tdir / filename).write_bytes(orig_bytes)
            _resign_sandbox_bundle(tdir, eph_seed, eph_pem)

        # 1. Bit-flip in Ed25519 signature (sig check must fail)
        def _m01(td: Path) -> None:
            sb = bytearray((td / "SHA256SUMS.sig").read_bytes())
            sb[0] ^= 0x01
            (td / "SHA256SUMS.sig").write_bytes(bytes(sb))
        _check_semantic_mutation("01_ed25519_sig_tamper", "SHA256SUMS.sig", _m01, "3_ed25519_and_openssl", require_hash_sig_pass=False)

        # 2. Signed exclusion of EXTERNAL_AUDITOR from SHA256SUMS
        def _m02(td: Path) -> None:
            _resign_sandbox_bundle(td, eph_seed, eph_pem, exclude_file="TETRAKRATOR_V10_1_EXTERNAL_AUDITOR.py")
        _check_semantic_mutation("02_verifier_exclusion_signed", "SHA256SUMS", _m02, "2_sha256sums_zero_exclusions", require_hash_sig_pass=False)

        # Helper to mutate JSON fields cleanly
        def _json_mut(filename: str, fn: Any) -> Any:
            def _inner(td: Path) -> None:
                p = td / filename
                obj = json.loads(p.read_text(encoding="utf-8"))
                fn(obj)
                p.write_text(json.dumps(obj, indent=2), encoding="utf-8")
            return _inner

        # 3..12 AUTHENTICATED semantic mutations (re-hashed & re-signed with ephemeral key so checks 2 & 3 PASS!)
        _check_semantic_mutation(
            "03_false_hosted_ci_claim",
            "TETRAKRATOR_V10_1_RELEASE_REPORT.json",
            _json_mut("TETRAKRATOR_V10_1_RELEASE_REPORT.json", lambda o: o.__setitem__("hosted_ci_status", "PASS")),
            "5_honest_ci_and_hardware_boundaries",
        )
        _check_semantic_mutation(
            "04_xdna2_vitisai_falsified",
            "TETRAKRATOR_V10_1_RELEASE_REPORT.json",
            _json_mut("TETRAKRATOR_V10_1_RELEASE_REPORT.json", lambda o: o["honest_hardware_boundaries"].__setitem__("xdna2_vitisai_ep", "SUPPORTED")),
            "5_honest_ci_and_hardware_boundaries",
        )
        _check_semantic_mutation(
            "05_sphragis_key_overlap",
            "SPHRAGIS_KEY_SEPARATION_REPORT.json",
            _json_mut("SPHRAGIS_KEY_SEPARATION_REPORT.json", lambda o: o["authorities"].__setitem__("distinct_authorities_count", 2)),
            "6_sphragis_key_sovereignty",
        )
        _check_semantic_mutation(
            "06_secret_leak_flag",
            "SPHRAGIS_SECRET_EXCLUSION_REPORT.json",
            _json_mut("SPHRAGIS_SECRET_EXCLUSION_REPORT.json", lambda o: o.__setitem__("exported_private_keys_found", 1)),
            "7_zero_private_keys_exported",
        )
        _check_semantic_mutation(
            "07_aletheia_false_attribution",
            "ALETHEIA_BACKEND_TRUTH_REPORT.json",
            _json_mut("ALETHEIA_BACKEND_TRUTH_REPORT.json", lambda o: o.__setitem__("false_execution_attributions", 1)),
            "8_aletheia_backend_truth",
        )
        _check_semantic_mutation(
            "08_orthotes_false_claim",
            "ORTHOTES_NUMERICAL_CONTRACT_REPORT.json",
            _json_mut("ORTHOTES_NUMERICAL_CONTRACT_REPORT.json", lambda o: o.__setitem__("false_verification_claims", 1)),
            "9_orthotes_numerical_truth",
        )
        _check_semantic_mutation(
            "09_mnemosyne_replay_bypass",
            "MNEMOSYNE_DURABLE_REPLAY_REPORT.json",
            _json_mut("MNEMOSYNE_DURABLE_REPLAY_REPORT.json", lambda o: o.__setitem__("cross_restart_subprocess_rejected", False)),
            "10_mnemosyne_durable_replay",
        )
        _check_semantic_mutation(
            "10_synchronia_torn_artifact",
            "SYNCHRONIA_II_100K_REPORT.json",
            _json_mut("SYNCHRONIA_II_100K_REPORT.json", lambda o: o.__setitem__("corrupted_or_torn_artifacts", 1)),
            "11_synchronia_ii_100k",
        )
        _check_semantic_mutation(
            "11_akinesia_corrupted_snapshot",
            "AKINESIA_CAPTURE_INTEGRITY_REPORT.json",
            _json_mut("AKINESIA_CAPTURE_INTEGRITY_REPORT.json", lambda o: o.__setitem__("accepted_corrupted_snapshots", 1)),
            "12_akinesia_capture_integrity",
        )
        _check_semantic_mutation(
            "12_dialektos_missing_schema",
            "DIALEKTOS_MCP_PROTOCOL_REPORT.json",
            _json_mut("DIALEKTOS_MCP_PROTOCOL_REPORT.json", lambda o: o.__setitem__("schemas_valid_count", 5)),
            "13_dialektos_mcp_protocol",
        )

    caught_n = sum(1 for v in mutations.values() if v["caught_by_intended_predicate"])
    return {
        "protocol": "ZKAEDI-TETRAKRATOR-ANTIMARTYRIA-I-V10-1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": baseline_ok and caught_n == len(mutations) and len(mutations) == 12,
        "clean_baseline_passed": baseline_ok,
        "mutations_caught": caught_n,
        "total_mutations": len(mutations),
        "mutations": mutations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI TETRAKRATOR v10.1 Standalone Public-Key Verifier")
    parser.add_argument("--bundle-dir", default="")
    parser.add_argument("--skip-openssl", action="store_true")
    args = parser.parse_args()
    bdir = Path(args.bundle_dir).resolve() if args.bundle_dir else _default_bundle_dir()
    ver = verify_tetrakrator_v10_1_bundle(bdir, check_openssl=not args.skip_openssl)
    meta = run_antimartyria_authenticated_meta_verifier(bdir)
    ok = bool(ver.get("ok")) and bool(meta.get("passed"))
    print(json.dumps({"verify": ver, "antimartyria_meta_verifier": meta, "ok": ok}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
