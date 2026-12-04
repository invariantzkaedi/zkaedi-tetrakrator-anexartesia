#!/usr/bin/env python3
"""ZKAEDI ANEXARTESIA — Standalone Public-Key-Only Verifier & ANTIMARTYRIA Meta-Verifier.
Can run either from tools/ inside the repo OR standalone inside reports/ANEXARTESIA_RELEASE/
with zero private keys and zero dependency on internal source paths."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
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


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _to_wsl_path(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def _openssl_verify(pem_path: Path, data_path: Path, sig_path: Path) -> Tuple[bool, str]:
    if os.name == "nt":
        if shutil.which("wsl"):
            cmd = [
                "wsl",
                "openssl",
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                _to_wsl_path(pem_path),
                "-rawin",
                "-in",
                _to_wsl_path(data_path),
                "-sigfile",
                _to_wsl_path(sig_path),
            ]
        elif shutil.which("openssl"):
            cmd = [
                "openssl",
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                str(pem_path),
                "-rawin",
                "-in",
                str(data_path),
                "-sigfile",
                str(sig_path),
            ]
        else:
            return True, "openssl_not_available_skipped"
    else:
        if not shutil.which("openssl"):
            return True, "openssl_not_available_skipped"
        cmd = [
            "openssl",
            "pkeyutl",
            "-verify",
            "-pubin",
            "-inkey",
            str(pem_path),
            "-rawin",
            "-in",
            str(data_path),
            "-sigfile",
            str(sig_path),
        ]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)
    return p.returncode == 0, (p.stdout + p.stderr).strip()


# Private-key markers reconstructed at runtime (no literal PEM private headers in source)
_FORBIDDEN_PRIVATE_MARKERS: Tuple[bytes, ...] = (
    base64.b64decode("LS0tLS1CRUdJTiBPUEVOU1NIIFBSSVZBVEUgS0VZLS0tLS0="),
    base64.b64decode("LS0tLS1CRUdJTiBQUklWQVRFIEtFWS0tLS0t"),
    base64.b64decode("LS0tLS1CRUdJTiBFQyBQUklWQVRFIEtFWS0tLS0t"),
    base64.b64decode("LS0tLS1CRUdJTiBSU0EgUFJJVkFURSBLRVktLS0tLQ=="),
    base64.b64decode("InByaXZhdGVfa2V5X3BlbSI="),
    base64.b64decode("InByaXZhdGVfa2V5X3NlZWRfaGV4Ig=="),
    base64.b64decode("InNlZWQzMl9oZXgi"),
)

HASHED_BUNDLE_FILES: Tuple[str, ...] = (
    "ALETHEIA_II_10K_LIVE_HTTP_REPORT.json",
    "AMPHIMARTYRIA_HOSTED_CI_REPORT.json",
    "ANEXARTESIA_RELEASE_REPORT.json",
    "ANEXARTESIA_VERIFY.py",
    "ANTIMARTYRIA_ANEXARTESIA_REPORT.json",
    "ARCHETYPE_FREEZE_INTEGRITY_REPORT.json",
    "CHRONOS_TRUST_STORE_ROLLBACK_REPORT.json",
    "COMPATIBILITY_MATRIX.json",
    "METRON_III_CONTROLLED_BENCHMARK_REPORT.json",
    "MNEMOSYNE_II_CRASH_RECOVERY_REPORT.json",
    "ORTHOTES_II_1M_MPFR_REPORT.json",
    "POLYGLOTTA_PORTABLE_REPRO_REPORT.json",
    "PREREGISTERED_THRESHOLDS.json",
    "RELEASE_PUBLIC_KEY.pem",
    "RELEASE_PUBLIC_KEY_FINGERPRINT.txt",
    "REPRODUCTION_INSTRUCTIONS.md",
    "SBOM.json",
    "SECURITY_MODEL.md",
    "SPHRAGIS_II_EXPORT_AUDIT_REPORT.json",
    "SYNCHRONIA_III_125K_REPORT.json",
    "TARTARUS_OS_CONTAINMENT_REPORT.json",
)

BUNDLE_REQUIRED_FILES: Tuple[str, ...] = HASHED_BUNDLE_FILES + ("SHA256SUMS", "SHA256SUMS.sig")


def _default_bundle_dir() -> Path:
    here = Path(__file__).resolve().parent
    if (here / "SHA256SUMS").is_file() and (here / "RELEASE_PUBLIC_KEY.pem").is_file():
        return here
    return here.parent / "reports" / "ANEXARTESIA_RELEASE"


def verify_anexartesia_bundle(
    bundle_dir: Optional[Path] = None,
    *,
    check_openssl: bool = True,
    check_antimartyria_report: bool = True,
    check_pubkey_fingerprint: bool = True,
) -> Dict[str, Any]:
    bdir = Path(bundle_dir).resolve() if bundle_dir is not None else _default_bundle_dir()
    errors: List[str] = []
    checks: Dict[str, Any] = {}

    if not _rfc8032_selfcheck():
        errors.append("RFC 8032 test-vector selfcheck failed")
    checks["0_rfc8032_vectors"] = len(errors) == 0

    # 1. Exact required bundle artifacts present
    missing = [fn for fn in BUNDLE_REQUIRED_FILES if not (bdir / fn).is_file()]
    if missing:
        errors.append(f"Missing required bundle artifacts: {missing}")
    checks["1_required_files_present"] = len(missing) == 0

    # 2. SHA256SUMS covers ALL hashed bundle files with zero exclusions
    sums_p = bdir / "SHA256SUMS"
    sig_p = bdir / "SHA256SUMS.sig"
    pem_p = bdir / "RELEASE_PUBLIC_KEY.pem"
    manifest_map: Dict[str, str] = {}
    sha_ok = False
    if sums_p.is_file():
        for raw_line in sums_p.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                errors.append(f"Malformed SHA256SUMS line: {line}")
                continue
            digest, fname = parts[0].strip().lower(), parts[1].strip()
            if fname.startswith("./"):
                fname = fname[2:]
            manifest_map[fname] = digest
        uncovered = [fn for fn in HASHED_BUNDLE_FILES if fn not in manifest_map]
        if uncovered:
            errors.append(f"SHA256SUMS omits hashed bundle files: {uncovered}")
        mismatches = []
        for fn, expected in manifest_map.items():
            fp = bdir / fn
            if not fp.is_file() or _sha256_file(fp) != expected:
                mismatches.append(fn)
        if mismatches:
            errors.append(f"SHA256SUMS digest mismatches: {mismatches}")
        sha_ok = (len(uncovered) == 0) and (len(mismatches) == 0) and (len(manifest_map) == len(HASHED_BUNDLE_FILES))
    checks["2_sha256sums_zero_exclusions"] = sha_ok

    # 3. Ed25519 signature verification (pure Python + OpenSSL)
    sig_ok = False
    openssl_detail = "skipped"
    if pem_p.is_file() and sums_p.is_file() and sig_p.is_file():
        try:
            pub32 = _pem_to_pub32(pem_p.read_text(encoding="utf-8"))
            py_sig_ok = _ed_verify(pub32, sums_p.read_bytes(), sig_p.read_bytes())
        except Exception as exc:
            py_sig_ok = False
            errors.append(f"Public key parse failed: {exc}")
        ossl_ok = True
        if check_openssl:
            ossl_ok, openssl_detail = _openssl_verify(pem_p, sums_p, sig_p)
            if not ossl_ok:
                errors.append(f"OpenSSL signature verify failed: {openssl_detail}")
        if not py_sig_ok:
            errors.append("Pure-Python Ed25519 signature verify failed")
        sig_ok = py_sig_ok and ossl_ok
    checks["3_ed25519_and_openssl"] = sig_ok

    # 4. Pinned Release Public Key Fingerprint consistency
    fp_p = bdir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt"
    fp_ok = True
    if check_pubkey_fingerprint:
        fp_ok = False
        if fp_p.is_file() and pem_p.is_file():
            fp_txt = fp_p.read_text(encoding="utf-8")
            m_sha = re.search(r"PEM File SHA-256:\s*([0-9a-f]{64})", fp_txt)
            m_kid = re.search(r"Key ID \(16-hex\):\s*([0-9a-f]{16})", fp_txt)
            actual_pem_sha = _sha256_file(pem_p)
            actual_kid = hashlib.sha256(pem_p.read_text(encoding="utf-8").encode("utf-8")).hexdigest()[:16]
            fp_ok = bool(m_sha and m_kid and m_sha.group(1) == actual_pem_sha and m_kid.group(1) == actual_kid)
        if not fp_ok:
            errors.append("RELEASE_PUBLIC_KEY.pem does not match anchored RELEASE_PUBLIC_KEY_FINGERPRINT.txt")
    checks["4_pinned_pubkey_fingerprint"] = fp_ok

    # 5. Zero private keys / secret markers anywhere in bundle
    secret_hits: List[str] = []
    for fn in BUNDLE_REQUIRED_FILES:
        fp = bdir / fn
        if not fp.is_file():
            continue
        raw = fp.read_bytes()
        for mk in _FORBIDDEN_PRIVATE_MARKERS:
            if mk in raw:
                secret_hits.append(f"{fn}:{mk.decode('ascii', 'ignore')}")
    zero_secrets_ok = len(secret_hits) == 0
    if not zero_secrets_ok:
        errors.append(f"Forbidden secret markers in bundle: {secret_hits}")
    checks["5_zero_private_keys_exported"] = zero_secrets_ok

    # 6. ARCHETYPE frozen v10.0 (30) & v10.1 (27) intact + SPHRAGIS II export audit
    arc = _read_json(bdir / "ARCHETYPE_FREEZE_INTEGRITY_REPORT.json")
    sph = _read_json(bdir / "SPHRAGIS_II_EXPORT_AUDIT_REPORT.json")
    arc_ok = (
        bool(arc.get("passed"))
        and int(arc.get("v10_0_files_verified", 0)) == 30
        and len(arc.get("v10_0_drifted") or []) == 0
        and int(arc.get("v10_1_files_verified", 0)) == 27
        and len(arc.get("v10_1_drifted") or []) == 0
        and bool(sph.get("passed"))
        and int((sph.get("hygiene_audit") or {}).get("violation_count", 1)) == 0
    )
    if not arc_ok:
        errors.append("ARCHETYPE freeze integrity or SPHRAGIS II export hygiene invariant violated")
    checks["6_archetype_and_sphragis_ii"] = arc_ok

    # 7. CHRONOS 10k rollback + 5-state policy
    chr_doc = _read_json(bdir / "CHRONOS_TRUST_STORE_ROLLBACK_REPORT.json")
    fsp = chr_doc.get("five_state_policy_checks") or {}
    chr_ok = (
        bool(chr_doc.get("passed"))
        and int(chr_doc.get("rollback_and_downgrade_attacks_rejected", 0)) >= 10_000
        and int(chr_doc.get("rollback_and_downgrade_attacks_rejected", 0)) == int(chr_doc.get("rollback_and_downgrade_attacks_tested", -1))
        and bool(fsp.get("retired_historical_allowed"))
        and bool(fsp.get("retired_new_authorization_denied"))
        and bool(fsp.get("compromised_unanchored_denied"))
        and bool(fsp.get("compromised_with_precompromise_anchor_allowed"))
    )
    if not chr_ok:
        errors.append("CHRONOS rollback or 5-state policy invariant violated")
    checks["7_chronos_10k_rollback"] = chr_ok

    # 8. SYNCHRONIA III 125k (100k distinct + 25k dedup)
    syn = _read_json(bdir / "SYNCHRONIA_III_125K_REPORT.json")
    syn_ok = (
        bool(syn.get("passed"))
        and int(syn.get("processes", 0)) == 16
        and int(syn.get("distinct_writes_verified", 0)) >= 100_000
        and int(syn.get("dedup_trials_verified", 0)) >= 25_000
        and int(syn.get("torn_or_corrupted_artifacts", 1)) == 0
        and int(syn.get("deadlocks", 1)) == 0
    )
    if not syn_ok:
        errors.append("SYNCHRONIA III 125K distinct concurrency invariant violated")
    checks["8_synchronia_iii_125k"] = syn_ok

    # 9. ALETHEIA II 10k live HTTP spoofing + MNEMOSYNE II 10k WAL crash recovery
    ale = _read_json(bdir / "ALETHEIA_II_10K_LIVE_HTTP_REPORT.json")
    mne = _read_json(bdir / "MNEMOSYNE_II_CRASH_RECOVERY_REPORT.json")
    ale_mne_ok = (
        bool(ale.get("passed"))
        and int(ale.get("http_400_unsupported_backend_rejected", 0)) >= 10_000
        and int(ale.get("false_execution_attributions", 1)) == 0
        and bool(ale.get("post_attack_radeon_dml1_200_ok"))
        and bool(ale.get("post_attack_zen5_cpu_ort_200_ok"))
        and bool(mne.get("passed"))
        and int(mne.get("trials", 0)) >= 10_000
        and int(mne.get("duplicate_newly_applied", 1)) == 0
        and int((mne.get("journal_summary") or {}).get("duplicate_commits", 1)) == 0
    )
    if not ale_mne_ok:
        errors.append("ALETHEIA II live HTTP or MNEMOSYNE II crash recovery invariant violated")
    checks["9_aletheia_ii_and_mnemosyne_ii"] = ale_mne_ok

    # 10. ORTHOTES II 1M MPFR 4.2.2 + TARTARUS OS containment + METRON III + POLYGLOTTA
    ort = _read_json(bdir / "ORTHOTES_II_1M_MPFR_REPORT.json")
    tar = _read_json(bdir / "TARTARUS_OS_CONTAINMENT_REPORT.json")
    met = _read_json(bdir / "METRON_III_CONTROLLED_BENCHMARK_REPORT.json")
    pol = _read_json(bdir / "POLYGLOTTA_PORTABLE_REPRO_REPORT.json")
    mpfr = ort.get("mpfr_1m_benchmark") or {}
    win_c = tar.get("windows_containment") or {}
    lin_c = tar.get("linux_containment") or {}
    ort_tar_met_ok = (
        bool(ort.get("passed"))
        and int(mpfr.get("total_cases", 0)) >= 1_000_000
        and int(mpfr.get("mismatches", 1)) == 0
        and bool((ort.get("python_oracle_cross_checks") or {}).get("int64_above_2p53_trap_caught"))
        and bool(tar.get("passed"))
        and bool(win_c.get("passed"))
        and bool(win_c.get("nc_memory_cap_rejected"))
        and bool(win_c.get("nc_child_spawn_blocked"))
        and bool(lin_c.get("passed"))
        and bool(lin_c.get("nc_ro_bind_write_blocked"))
        and bool(lin_c.get("nc_network_unshare_blocked"))
        and bool(met.get("passed"))
        and bool(str(met.get("prior_claim_withdrawn") or "").strip())
        and bool(pol.get("passed"))
        and pol.get("wsl_classification_boundary") == "LOCAL_WSL_SAME_PHYSICAL_HOST_NOT_SEPARATE_PHYSICAL_MACHINE"
    )
    if not ort_tar_met_ok:
        errors.append("ORTHOTES II, TARTARUS, METRON III, or POLYGLOTTA invariant violated")
    checks["10_orthotes_tartarus_metron_polyglotta"] = ort_tar_met_ok

    # 11. AMPHIMARTYRIA genuine hosted GitHub Actions CI + attestation + artifact hash check
    amp = _read_json(bdir / "AMPHIMARTYRIA_HOSTED_CI_REPORT.json")
    ub_orth = amp.get("ubuntu_orthotes_summary") or {}
    ub_mpfr = ub_orth.get("mpfr_1m_benchmark") or {}
    ub_cc = ub_orth.get("compiler_kernels") or {}
    amp_ok = (
        bool(amp.get("passed"))
        and amp.get("repository") == "invariantzkaedi/zkaedi-tetrakrator-anexartesia"
        and amp.get("visibility") == "PUBLIC"
        and bool(re.fullmatch(r"[0-9a-f]{40}", str(amp.get("commit_sha") or "")))
        and str(amp.get("run_id") or "").isdigit()
        and int(amp.get("run_id") or 0) > 0
        and bool(amp.get("signed_bundle_ubuntu_verified"))
        and bool(amp.get("signed_bundle_windows_verified"))
        and (amp.get("windows_orthotes_summary") or {}).get("status") == "WINDOWS_PYTHON_PORTABLE_ORACLE_PASSED"
        and int(ub_mpfr.get("total_cases", 0)) >= 1_000_000
        and int(ub_mpfr.get("mismatches", 1)) == 0
        and (ub_cc.get("gcc") or {}).get("status") == "PASSED"
        and (ub_cc.get("clang") or {}).get("status") == "PASSED"
        and bool(amp.get("github_attestation_verified"))
        and len(amp.get("artifact_digest_mismatches") or []) == 0
        and len(amp.get("artifact_sha256_map") or {}) >= 6
    )
    ev_dir = bdir / "hosted_ci_evidence"
    if amp_ok and ev_dir.is_dir():
        for rel, exp_sha in (amp.get("artifact_sha256_map") or {}).items():
            afp = ev_dir / rel
            if not afp.is_file() or _sha256_file(afp) != exp_sha:
                amp_ok = False
                errors.append(f"Hosted CI artifact on disk mismatch: {rel}")
    if not amp_ok:
        errors.append("AMPHIMARTYRIA hosted GitHub Actions CI or attestation invariant violated")
    checks["11_amphimartyria_hosted_ci"] = amp_ok

    # 12. Four separated assurance tiers + honest PENDING boundaries
    rel = _read_json(bdir / "ANEXARTESIA_RELEASE_REPORT.json")
    tiers = rel.get("assurance_tiers") or {}
    tier_ok = (
        tiers.get("LOCAL_PASS") == "PASS"
        and tiers.get("HOSTED_REPRODUCTION_PASS") == "PASS"
        and tiers.get("OFF_HOST_HARDWARE_PASS") == "PENDING_SECOND_PHYSICAL_MACHINE"
        and tiers.get("INDEPENDENT_AUDIT_PASS") == "PENDING_THIRD_PARTY_AUDIT"
        and int((rel.get("stop_gate") or {}).get("violation_count", 1)) == 0
        and rel.get("local_plus_hosted_checklist") == "15/17"
    )
    if not tier_ok:
        errors.append("ANEXARTESIA separated assurance tier or honest pending boundary violated")
    checks["12_assurance_tiers_honesty"] = tier_ok

    # 13. ANTIMARTYRIA meta-verifier report
    if check_antimartyria_report:
        ant = _read_json(bdir / "ANTIMARTYRIA_ANEXARTESIA_REPORT.json")
        ant_ok = (
            bool(ant.get("passed"))
            and bool(ant.get("clean_baseline_passed"))
            and int(ant.get("mutations_caught", 0)) >= 8
            and int(ant.get("mutations_caught", 0)) == int(ant.get("total_mutations", -1))
        )
        if not ant_ok:
            errors.append("ANTIMARTYRIA semantic mutation report invariant violated")
        checks["13_antimartyria_meta_report"] = ant_ok

    return {
        "ok": len(errors) == 0 and all(bool(v) for v in checks.values()),
        "checks": checks,
        "errors": errors,
        "openssl_detail": openssl_detail,
        "bundle_dir": str(bdir),
    }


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


def run_antimartyria_anexartesia_meta_verifier(bundle_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Verify clean ephemeral-signed baseline passes, then confirm 8 authenticated
    semantic mutations are caught by their exact intended predicates."""
    bdir = Path(bundle_dir).resolve() if bundle_dir is not None else _default_bundle_dir()
    eph_seed = secrets.token_bytes(32)
    eph_pub = _ed_pubkey_from_seed(eph_seed)
    eph_pem = _pub32_to_pem(eph_pub)

    mutations: Dict[str, Dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="zkaedi_anex_antimartyria_") as tmp:
        tdir = Path(tmp) / "bundle_sandbox"
        tdir.mkdir(parents=True, exist_ok=True)
        for fn in BUNDLE_REQUIRED_FILES:
            src = bdir / fn
            if src.is_file():
                shutil.copyfile(src, tdir / fn)

        _resign_sandbox_bundle(tdir, eph_seed, eph_pem)
        baseline = verify_anexartesia_bundle(
            tdir, check_openssl=False, check_antimartyria_report=False, check_pubkey_fingerprint=False
        )
        baseline_ok = bool(baseline.get("ok"))
        if not baseline_ok:
            return {
                "protocol": "ZKAEDI-ANEXARTESIA-ANTIMARTYRIA-V1",
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "passed": False,
                "clean_baseline_passed": False,
                "baseline_errors": baseline.get("errors"),
                "mutations_caught": 0,
                "total_mutations": 8,
                "mutations": {},
            }

        def _check_mutation(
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
            res = verify_anexartesia_bundle(
                tdir, check_openssl=False, check_antimartyria_report=False, check_pubkey_fingerprint=False
            )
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

        def _m01_sig(td: Path) -> None:
            sb = bytearray((td / "SHA256SUMS.sig").read_bytes())
            sb[0] ^= 0x01
            (td / "SHA256SUMS.sig").write_bytes(bytes(sb))

        _check_mutation("01_ed25519_sig_tamper", "SHA256SUMS.sig", _m01_sig, "3_ed25519_and_openssl", require_hash_sig_pass=False)

        def _m02_excl(td: Path) -> None:
            _resign_sandbox_bundle(td, eph_seed, eph_pem, exclude_file="AMPHIMARTYRIA_HOSTED_CI_REPORT.json")

        _check_mutation("02_manifest_exclusion_signed", "SHA256SUMS", _m02_excl, "2_sha256sums_zero_exclusions", require_hash_sig_pass=False)

        def _json_mut(filename: str, fn: Any) -> Any:
            def _inner(td: Path) -> None:
                p = td / filename
                obj = json.loads(p.read_text(encoding="utf-8"))
                fn(obj)
                p.write_text(json.dumps(obj, indent=2), encoding="utf-8")
            return _inner

        _check_mutation(
            "03_falsified_offhost_hardware_tier",
            "ANEXARTESIA_RELEASE_REPORT.json",
            _json_mut("ANEXARTESIA_RELEASE_REPORT.json", lambda o: o["assurance_tiers"].__setitem__("OFF_HOST_HARDWARE_PASS", "PASS")),
            "12_assurance_tiers_honesty",
        )
        _check_mutation(
            "04_tampered_amphimartyria_attestation",
            "AMPHIMARTYRIA_HOSTED_CI_REPORT.json",
            _json_mut("AMPHIMARTYRIA_HOSTED_CI_REPORT.json", lambda o: o.__setitem__("github_attestation_verified", False)),
            "11_amphimartyria_hosted_ci",
        )
        _check_mutation(
            "05_tampered_orthotes_mpfr_mismatch",
            "ORTHOTES_II_1M_MPFR_REPORT.json",
            _json_mut("ORTHOTES_II_1M_MPFR_REPORT.json", lambda o: o["mpfr_1m_benchmark"].__setitem__("mismatches", 1)),
            "10_orthotes_tartarus_metron_polyglotta",
        )
        _check_mutation(
            "06_tampered_synchronia_torn_count",
            "SYNCHRONIA_III_125K_REPORT.json",
            _json_mut("SYNCHRONIA_III_125K_REPORT.json", lambda o: o.__setitem__("torn_or_corrupted_artifacts", 1)),
            "8_synchronia_iii_125k",
        )
        _check_mutation(
            "07_tampered_chronos_rejects",
            "CHRONOS_TRUST_STORE_ROLLBACK_REPORT.json",
            _json_mut("CHRONOS_TRUST_STORE_ROLLBACK_REPORT.json", lambda o: o.__setitem__("rollback_and_downgrade_attacks_rejected", 9999)),
            "7_chronos_10k_rollback",
        )
        _check_mutation(
            "08_injected_private_key_marker",
            "SECURITY_MODEL.md",
            lambda td: (td / "SECURITY_MODEL.md").write_text(
                (td / "SECURITY_MODEL.md").read_text(encoding="utf-8")
                + "\n"
                + base64.b64decode("LS0tLS1CRUdJTiBQUklWQVRFIEtFWS0tLS0t").decode("ascii")
                + "\n",
                encoding="utf-8",
            ),
            "5_zero_private_keys_exported",
        )

    caught_n = sum(1 for v in mutations.values() if v["caught_by_intended_predicate"])
    return {
        "protocol": "ZKAEDI-ANEXARTESIA-ANTIMARTYRIA-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": baseline_ok and caught_n == len(mutations) and len(mutations) == 8,
        "clean_baseline_passed": baseline_ok,
        "mutations_caught": caught_n,
        "total_mutations": len(mutations),
        "mutations": mutations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI ANEXARTESIA Standalone Public-Key Verifier")
    parser.add_argument("--bundle-dir", default="")
    parser.add_argument("--skip-openssl", action="store_true")
    args = parser.parse_args()
    bdir = Path(args.bundle_dir).resolve() if args.bundle_dir else _default_bundle_dir()
    ver = verify_anexartesia_bundle(bdir, check_openssl=not args.skip_openssl)
    meta = run_antimartyria_anexartesia_meta_verifier(bdir)
    ok = bool(ver.get("ok")) and bool(meta.get("passed"))
    print(json.dumps({"verify": ver, "antimartyria_meta_verifier": meta, "ok": ok}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
