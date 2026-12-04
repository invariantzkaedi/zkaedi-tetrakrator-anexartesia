#!/usr/bin/env python3
"""ZKAEDI EXOMARTYRIA — Standalone Public-Key-Only Release Verifier & NEMESIS Meta-Verifier.
Can run either from tools/ inside the repo OR completely standalone inside reports/EXOMARTYRIA_RELEASE/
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
import zipfile

sys.dont_write_bytecode = True

# --- Embedded Pure-Python RFC 8032 Ed25519 Primitives ---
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
if _BX is None:
    raise RuntimeError("Failed to recover Ed25519 base point X")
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
    # Prefer direct `openssl` on PATH first (works natively on Linux & Windows Git Bash even without WSL distros)
    if shutil.which("openssl"):
        cmd = [
            "openssl", "pkeyutl", "-verify", "-pubin",
            "-inkey", str(pem_path), "-rawin", "-in", str(data_path), "-sigfile", str(sig_path),
        ]
    elif os.name == "nt" and shutil.which("wsl"):
        cmd = [
            "wsl", "openssl", "pkeyutl", "-verify", "-pubin",
            "-inkey", _to_wsl_path(pem_path), "-rawin", "-in", _to_wsl_path(data_path), "-sigfile", _to_wsl_path(sig_path),
        ]
    else:
        return True, "openssl_not_available_skipped"
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)
    return p.returncode == 0, (p.stdout + p.stderr).strip()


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
    "AMPHIMARTYRIA_II_HOSTED_CI_REPORT.json",
    "ARCHITEKTON_CROSS_ARCH_REPORT.json",
    "AUDIT_CHECKLIST.json",
    "AUTOGENESIS_DETERMINISTIC_BUILD_REPORT.json",
    "CHRONOS_II_RECOVERY_DRILL_REPORT.json",
    "COMPATIBILITY_MATRIX.json",
    "EPISTEMARCHIA_CLAIM_GRAPH.json",
    "EXOMARTYRIA_RELEASE_REPORT.json",
    "EXOMARTYRIA_VERIFY.py",
    "KNOWN_LIMITATIONS.md",
    "METRON_IV_GROUP_COMMIT_REPORT.json",
    "METRON_IV_RAW_SAMPLES.csv",
    "MNEMOSYNE_III_ABRUPT_CRASH_REPORT.json",
    "NEMESIS_EXOMARTYRIA_REPORT.json",
    "OFFLINE_VERIFICATION.md",
    "ORTHOTES_III_EXTERNAL_CORPUS_REPORT.json",
    "PREREGISTERED_THRESHOLDS.json",
    "PUBLIC_RELEASE_PROVENANCE.json",
    "RELEASE_PUBLIC_KEY.pem",
    "RELEASE_PUBLIC_KEY_FINGERPRINT.txt",
    "SBOM.json",
    "SECOND_MACHINE_REPRODUCTION.md",
    "SECURITY_AND_THREAT_MODEL.md",
    "SPHRAGIS_III_EXPORT_AUDIT_REPORT.json",
    "SPHRAGIS_III_EXTERNAL_TRUST_REPORT.json",
)

BUNDLE_REQUIRED_FILES: Tuple[str, ...] = HASHED_BUNDLE_FILES + ("SHA256SUMS", "SHA256SUMS.sig")


def _default_bundle_dir() -> Path:
    here = Path(__file__).resolve().parent
    if (here / "SHA256SUMS").is_file() and (here / "RELEASE_PUBLIC_KEY.pem").is_file():
        return here
    return here.parent / "reports" / "EXOMARTYRIA_RELEASE"


def verify_exomartyria_bundle(
    bundle_dir: Optional[Path] = None,
    *,
    check_openssl: bool = True,
    check_nemesis_report: bool = True,
    check_pubkey_fingerprint: bool = True,
) -> Dict[str, Any]:
    bdir = Path(bundle_dir).resolve() if bundle_dir is not None else _default_bundle_dir()
    errors: List[str] = []
    checks: Dict[str, Any] = {}

    if not _rfc8032_selfcheck():
        errors.append("RFC 8032 test-vector selfcheck failed")
    checks["0_rfc8032_vectors"] = len(errors) == 0

    missing = [fn for fn in BUNDLE_REQUIRED_FILES if not (bdir / fn).is_file()]
    if missing:
        errors.append(f"Missing required bundle files: {missing}")
    checks["1_required_files_present"] = len(missing) == 0

    sums_p = bdir / "SHA256SUMS"
    sig_p = bdir / "SHA256SUMS.sig"
    pem_p = bdir / "RELEASE_PUBLIC_KEY.pem"
    manifest_map: Dict[str, str] = {}
    sha_ok = False
    if sums_p.is_file():
        bad_paths: List[str] = []
        dup_paths: List[str] = []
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
            if (
                not fname
                or "/" in fname
                or "\\" in fname
                or ".." in fname
                or fname.startswith(".")
            ):
                bad_paths.append(fname)
                continue
            if fname in manifest_map:
                dup_paths.append(fname)
                continue
            manifest_map[fname] = digest
        uncovered = [fn for fn in HASHED_BUNDLE_FILES if fn not in manifest_map]
        mismatches = [fn for fn, exp in manifest_map.items() if not (bdir / fn).is_file() or _sha256_file(bdir / fn) != exp]
        allowed_top_files = set(BUNDLE_REQUIRED_FILES) | {"EXOMARTYRIA_EXTERNAL_AUDITOR_KIT.zip", "AUDIT_NOW.py"}
        extra_files = sorted(
            p.name for p in bdir.iterdir() if p.is_file() and p.name not in allowed_top_files
        )
        if bad_paths:
            errors.append(f"SHA256SUMS invalid/traversal filenames: {bad_paths}")
        if dup_paths:
            errors.append(f"SHA256SUMS duplicate filenames: {dup_paths}")
        if extra_files:
            errors.append(f"Unexpected unhashed top-level files in bundle: {extra_files}")
        if uncovered:
            errors.append(f"SHA256SUMS excludes required files: {uncovered}")
        if mismatches:
            errors.append(f"SHA256SUMS digest mismatches: {mismatches}")
        sha_ok = (
            len(bad_paths) == 0
            and len(dup_paths) == 0
            and len(extra_files) == 0
            and len(uncovered) == 0
            and len(mismatches) == 0
            and set(manifest_map.keys()) == set(HASHED_BUNDLE_FILES)
        )
    checks["2_sha256sums_zero_exclusions"] = sha_ok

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

    fp_p = bdir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt"
    fp_ok = True
    if check_pubkey_fingerprint:
        fp_ok = False
        if fp_p.is_file() and pem_p.is_file():
            fp_txt = fp_p.read_text(encoding="utf-8")
            m_sha = re.search(r"PEM File SHA-256:\s*([0-9a-f]{64})", fp_txt)
            m_kid = re.search(r"Key ID \(16-hex\):\s*([0-9a-f]{16})", fp_txt)
            actual_sha = _sha256_file(pem_p)
            actual_kid = hashlib.sha256(pem_p.read_text(encoding="utf-8").encode("utf-8")).hexdigest()[:16]
            fp_ok = bool(m_sha and m_kid and m_sha.group(1) == actual_sha and m_kid.group(1) == actual_kid)
        if not fp_ok:
            errors.append("RELEASE_PUBLIC_KEY.pem does not match RELEASE_PUBLIC_KEY_FINGERPRINT.txt")
    checks["4_pinned_pubkey_fingerprint"] = fp_ok

    secret_hits: List[str] = []
    for fn in BUNDLE_REQUIRED_FILES:
        fp = bdir / fn
        if not fp.is_file():
            continue
        raw = fp.read_bytes()
        for mk in _FORBIDDEN_PRIVATE_MARKERS:
            if mk in raw:
                secret_hits.append(f"{fn}:{mk.decode('ascii', 'ignore')}")
    if secret_hits:
        errors.append(f"Private key markers found in bundle: {secret_hits}")
    checks["5_zero_private_keys_exported"] = len(secret_hits) == 0

    amp2 = _read_json(bdir / "AMPHIMARTYRIA_II_HOSTED_CI_REPORT.json")
    amp2_ok = (
        bool(amp2.get("passed"))
        and amp2.get("repository") == "invariantzkaedi/zkaedi-tetrakrator-anexartesia"
        and amp2.get("visibility") == "PUBLIC"
        and bool(re.fullmatch(r"[0-9a-f]{40}", str(amp2.get("commit_sha") or "")))
        and int(amp2.get("jobs_count", 0)) == 7
        and int(amp2.get("node20_deprecation_warnings", 1)) == 0
        and bool(amp2.get("all_actions_sha_pinned"))
        and bool(amp2.get("github_attestation_verified"))
        and len(amp2.get("artifact_digest_mismatches") or []) == 0
    )
    ev_dir = bdir / "hosted_ci_evidence"
    if amp2_ok and ev_dir.is_dir():
        for rel, exp_sha in (amp2.get("artifact_sha256_map") or {}).items():
            afp = ev_dir / rel
            if not afp.is_file() or _sha256_file(afp) != exp_sha:
                amp2_ok = False
                errors.append(f"Hosted CI artifact mismatch: {rel}")
    if not amp2_ok:
        errors.append("AMPHIMARTYRIA II zero-warning hosted CI invariant violated")
    checks["6_amphimartyria_ii_node24_zero_warnings"] = amp2_ok

    arch = _read_json(bdir / "ARCHITEKTON_CROSS_ARCH_REPORT.json")
    auto = _read_json(bdir / "AUTOGENESIS_DETERMINISTIC_BUILD_REPORT.json")
    tgts = arch.get("targets") or {}
    x86_t = tgts.get("linux_x86_64") or {}
    arm_t = tgts.get("linux_arm64") or {}
    win_t = tgts.get("windows_x86_64") or {}
    arch_ok = (
        bool(arch.get("passed"))
        and x86_t.get("uname_m") == "x86_64"
        and arm_t.get("uname_m") == "aarch64"
        and win_t.get("uname_m") == "AMD64"
        and int(x86_t.get("mpfr_1m_mismatches", 1)) == 0
        and int(arm_t.get("mpfr_1m_mismatches", 1)) == 0
        and int(x86_t.get("external_corpus_mpfr_mismatches", 1)) == 0
        and int(arm_t.get("external_corpus_mpfr_mismatches", 1)) == 0
        and arch.get("cross_arch_relation") == "SEMANTIC_EQUIVALENCE_NOT_CROSS_ARCH_BYTE_IDENTITY"
        and bool(arch.get("cross_arch_semantic_equivalence"))
        and bool(auto.get("passed"))
        and bool((auto.get("linux_x86_64") or {}).get("same_arch_byte_identical"))
        and bool((auto.get("linux_arm64") or {}).get("same_arch_byte_identical"))
    )
    if not arch_ok:
        errors.append("ARCHITEKTON ARM64/x86_64/Windows or AUTOGENESIS invariant violated")
    checks["7_architekton_arm64_and_autogenesis"] = arch_ok

    met4 = _read_json(bdir / "METRON_IV_GROUP_COMMIT_REPORT.json")
    dur = met4.get("durability_invariants") or {}
    met4_ok = (
        bool(met4.get("passed"))
        and dur.get("pragma_journal_mode") == "wal"
        and dur.get("pragma_synchronous") == "FULL (2)"
        and bool(dur.get("ack_only_after_commit"))
        and bool(dur.get("backpressure_negative_control_ok"))
        and dur.get("integrity_check") == "ok"
        and int(dur.get("duplicate_commits", 1)) == 0
        and float(met4.get("max_measured_speedup_vs_batch1", 0.0)) >= 5.0
    )
    if not met4_ok:
        errors.append("METRON IV durable group-commit invariant violated")
    checks["8_metron_iv_group_commit_synchronous_full"] = met4_ok

    mnem3 = _read_json(bdir / "MNEMOSYNE_III_ABRUPT_CRASH_REPORT.json")
    lin_c = mnem3.get("linux_sigkill_10k_campaign") or {}
    win_c = mnem3.get("windows_terminate_process_campaign") or {}
    fmb = mnem3.get("failure_model_boundaries") or {}
    mnem3_ok = (
        bool(mnem3.get("passed"))
        and bool(lin_c.get("passed"))
        and int(lin_c.get("trials", 0)) >= 10_000
        and int(lin_c.get("acknowledged_loss", 1)) == 0
        and int(lin_c.get("duplicate_effects", 1)) == 0
        and int(lin_c.get("integrity_failures", 1)) == 0
        and bool(win_c.get("passed"))
        and fmb.get("physical_power_loss_testing") == "NOT_RUN_SEPARATE_FAILURE_MODEL"
    )
    if not mnem3_ok:
        errors.append("MNEMOSYNE III 10k abrupt process termination invariant violated")
    checks["9_mnemosyne_iii_10k_abrupt_kills"] = mnem3_ok

    ort3 = _read_json(bdir / "ORTHOTES_III_EXTERNAL_CORPUS_REPORT.json")
    chr2 = _read_json(bdir / "CHRONOS_II_RECOVERY_DRILL_REPORT.json")
    sph3 = _read_json(bdir / "SPHRAGIS_III_EXTERNAL_TRUST_REPORT.json")
    sph3_exp = _read_json(bdir / "SPHRAGIS_III_EXPORT_AUDIT_REPORT.json")
    sig_att = sph3.get("sigstore_attestation") or {}
    o_c_s_ok = (
        bool(ort3.get("passed"))
        and int(ort3.get("cases_evaluated", 0)) >= 430
        and int(ort3.get("unexplained_divergences", 1)) == 0
        and int((ort3.get("mpfr_external_cross_check") or {}).get("mismatches", 1)) == 0
        and bool(chr2.get("passed"))
        and all(bool(v) for v in (chr2.get("drills") or {}).values())
        and bool(sph3.get("passed"))
        and bool(sig_att.get("verified"))
        and sig_att.get("issuer") == "https://token.actions.githubusercontent.com"
        and sig_att.get("source_repository_uri") == "https://github.com/invariantzkaedi/zkaedi-tetrakrator-anexartesia"
        and bool(sph3_exp.get("passed"))
        and int((sph3_exp.get("hygiene_audit") or {}).get("violation_count", 1)) == 0
    )
    if not o_c_s_ok:
        errors.append("ORTHOTES III, CHRONOS II, or SPHRAGIS III trust invariant violated")
    checks["10_orthotes_iii_chronos_ii_sphragis_iii"] = o_c_s_ok

    epi = _read_json(bdir / "EPISTEMARCHIA_CLAIM_GRAPH.json")
    claims = epi.get("claims") or []
    epi_ok = bool(epi.get("passed")) and len(claims) >= 14
    req_claim_keys = {
        "claim_id", "predicate", "supported_environment", "preregistered_threshold",
        "source_sha256", "artifact_file", "artifact_sha256", "reproduction_command",
        "hosted_ci_run_id", "trust_root_key_id", "negative_controls", "known_limitations", "epistemic_status",
    }
    seen_ids = set()
    for c in claims:
        if not req_claim_keys.issubset(c.keys()):
            epi_ok = False
            break
        seen_ids.add(c["claim_id"])
        af = bdir / str(c["artifact_file"])
        if not af.is_file() or _sha256_file(af) != str(c["artifact_sha256"]):
            epi_ok = False
            errors.append(f"EPISTEMARCHIA claim {c['claim_id']} artifact hash mismatch: {c['artifact_file']}")
            break
        if c["claim_id"] in ("C13_HETEROSILICON", "C14_TELEIOS_II") and c["epistemic_status"] != "PENDING":
            epi_ok = False
            errors.append(f"External claim {c['claim_id']} must stay PENDING")
    if not epi_ok:
        errors.append("EPISTEMARCHIA claim-to-evidence graph invariant violated")
    checks["11_epistemarchia_claim_graph"] = epi_ok

    rel = _read_json(bdir / "EXOMARTYRIA_RELEASE_REPORT.json")
    tiers = rel.get("assurance_tiers") or {}
    ext_blk = rel.get("external_blockers") or {}
    rel_ok = (
        tiers.get("LOCAL_PASS") == "PASS"
        and tiers.get("HOSTED_REPRODUCTION_PASS") == "PASS"
        and tiers.get("OFF_HOST_HARDWARE_PASS") == "PENDING"
        and tiers.get("INDEPENDENT_AUDIT_PASS") == "PENDING"
        and ext_blk.get("HETEROSILICON") == "PENDING_SECOND_PHYSICAL_MACHINE"
        and ext_blk.get("TELEIOS_II") == "PENDING_THIRD_PARTY_HUMAN_AUDIT"
        and int((rel.get("stop_gate") or {}).get("violation_count", 1)) == 0
        and rel.get("exomartyria_readiness") == "5/8"
    )
    if not rel_ok:
        errors.append("EXOMARTYRIA honesty/external-blocker boundary violated")
    checks["12_release_honesty_boundaries"] = rel_ok

    if check_nemesis_report:
        nem = _read_json(bdir / "NEMESIS_EXOMARTYRIA_REPORT.json")
        nem_ok = (
            bool(nem.get("passed"))
            and bool(nem.get("clean_baseline_passed"))
            and int(nem.get("mutations_caught", 0)) >= 15
            and int(nem.get("mutations_caught", 0)) == int(nem.get("total_mutations", -1))
        )
        if not nem_ok:
            errors.append("NEMESIS EXOMARTYRIA 15/15 meta-verifier invariant violated")
        checks["13_nemesis_exomartyria_meta_report"] = nem_ok

    kit_zip = bdir / "EXOMARTYRIA_EXTERNAL_AUDITOR_KIT.zip"
    zip_ok = True
    if kit_zip.is_file():
        zip_ok = False
        try:
            with zipfile.ZipFile(kit_zip, "r") as zf:
                infos = zf.infolist()
                names: List[str] = []
                bad_zpaths: List[str] = []
                for zi in infos:
                    zn = zi.filename
                    if zi.is_dir() or "/" in zn or "\\" in zn or ".." in zn or zn.startswith("."):
                        bad_zpaths.append(zn)
                    names.append(zn)
                expected_z = set(BUNDLE_REQUIRED_FILES) | {"AUDIT_NOW.py"}
                if bad_zpaths:
                    errors.append(f"Auditor kit zip unsafe entry paths: {bad_zpaths}")
                elif len(names) != len(set(names)):
                    errors.append("Auditor kit zip contains duplicate entries")
                elif set(names) != expected_z:
                    errors.append(
                        f"Auditor kit zip coverage mismatch: missing={sorted(expected_z - set(names))} extra={sorted(set(names) - expected_z)}"
                    )
                else:
                    byte_bad: List[str] = []
                    for fn in BUNDLE_REQUIRED_FILES:
                        if (bdir / fn).is_file() and zf.read(fn) != (bdir / fn).read_bytes():
                            byte_bad.append(fn)
                    audit_bytes = zf.read("AUDIT_NOW.py")
                    sec_bad = any(m in audit_bytes for m in _FORBIDDEN_PRIVATE_MARKERS)
                    if byte_bad:
                        errors.append(f"Auditor kit zip byte mismatches vs bundle: {byte_bad}")
                    if sec_bad:
                        errors.append("Forbidden private key material found inside AUDIT_NOW.py")
                    zip_ok = (len(byte_bad) == 0) and (not sec_bad)
        except Exception as exc:
            errors.append(f"Auditor kit zip parse failure: {exc}")
            zip_ok = False
    checks["14_auditor_kit_zip_100pct_coverage"] = zip_ok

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


def run_nemesis_exomartyria_meta_verifier(bundle_dir: Optional[Path] = None) -> Dict[str, Any]:
    """NEMESIS EXOMARTYRIA: Execute 15 adversarial evidence-infrastructure attacks against a sandboxed copy."""
    bdir = Path(bundle_dir).resolve() if bundle_dir is not None else _default_bundle_dir()
    eph_seed = secrets.token_bytes(32)
    eph_pub = _ed_pubkey_from_seed(eph_seed)
    eph_pem = _pub32_to_pem(eph_pub)

    mutations: Dict[str, Dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="zkaedi_exo_nemesis_") as tmp:
        tdir = Path(tmp) / "bundle_sandbox"
        tdir.mkdir(parents=True, exist_ok=True)
        for fn in BUNDLE_REQUIRED_FILES:
            src = bdir / fn
            if src.is_file():
                shutil.copyfile(src, tdir / fn)

        _resign_sandbox_bundle(tdir, eph_seed, eph_pem)
        baseline = verify_exomartyria_bundle(
            tdir, check_openssl=False, check_nemesis_report=False, check_pubkey_fingerprint=False
        )
        baseline_ok = bool(baseline.get("ok"))
        if not baseline_ok:
            return {
                "protocol": "ZKAEDI-EXOMARTYRIA-NEMESIS-V1",
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "passed": False,
                "clean_baseline_passed": False,
                "baseline_errors": baseline.get("errors"),
                "mutations_caught": 0,
                "total_mutations": 15,
                "mutations": {},
            }

        def _check_attack(
            atk_id: str,
            filename: str,
            mutator: Any,
            expected_predicate: str,
            *,
            require_hash_sig_pass: bool = True,
            check_fp: bool = False,
        ) -> None:
            target_p = tdir / filename
            existed_before = target_p.exists()
            orig_bytes = target_p.read_bytes() if existed_before else b""
            mutator(tdir)
            if require_hash_sig_pass and not check_fp:
                _resign_sandbox_bundle(tdir, eph_seed, eph_pem)
            res = verify_exomartyria_bundle(
                tdir, check_openssl=False, check_nemesis_report=False, check_pubkey_fingerprint=check_fp
            )
            cks = res["checks"]
            caught = (not res["ok"]) and (cks.get(expected_predicate) is False)
            if require_hash_sig_pass and not check_fp:
                caught = caught and bool(cks.get("2_sha256sums_zero_exclusions")) and bool(cks.get("3_ed25519_and_openssl"))
            mutations[atk_id] = {
                "caught_by_intended_predicate": caught,
                "expected_predicate": expected_predicate,
                "predicate_value": cks.get(expected_predicate),
                "hash_and_sig_passed": bool(cks.get("2_sha256sums_zero_exclusions") and cks.get("3_ed25519_and_openssl")),
                "overall_ok": bool(res["ok"]),
            }
            if existed_before:
                target_p.write_bytes(orig_bytes)
            elif target_p.exists():
                target_p.unlink()
            _resign_sandbox_bundle(tdir, eph_seed, eph_pem)

        def _json_mut(filename: str, fn: Any) -> Any:
            def _inner(td: Path) -> None:
                p = td / filename
                obj = json.loads(p.read_text(encoding="utf-8"))
                fn(obj)
                p.write_text(json.dumps(obj, indent=2), encoding="utf-8")
            return _inner

        def _m01_sig(td: Path) -> None:
            sb = bytearray((td / "SHA256SUMS.sig").read_bytes())
            sb[0] ^= 0x01
            (td / "SHA256SUMS.sig").write_bytes(bytes(sb))

        _check_attack("01_forged_ed25519_sig", "SHA256SUMS.sig", _m01_sig, "3_ed25519_and_openssl", require_hash_sig_pass=False)

        _check_attack(
            "02_manifest_verifier_exclusion",
            "SHA256SUMS",
            lambda td: _resign_sandbox_bundle(td, eph_seed, eph_pem, exclude_file="EPISTEMARCHIA_CLAIM_GRAPH.json"),
            "2_sha256sums_zero_exclusions",
            require_hash_sig_pass=False,
        )

        _check_attack(
            "03_forged_pubkey_fingerprint",
            "RELEASE_PUBLIC_KEY_FINGERPRINT.txt",
            lambda td: (td / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").write_text(
                (td / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").read_text(encoding="utf-8").replace("d2157ee73ce960ea", "0000000000000000"),
                encoding="utf-8",
            ),
            "4_pinned_pubkey_fingerprint",
            require_hash_sig_pass=False,
            check_fp=True,
        )

        _check_attack(
            "04_injected_private_key_leak",
            "KNOWN_LIMITATIONS.md",
            lambda td: (td / "KNOWN_LIMITATIONS.md").write_text(
                (td / "KNOWN_LIMITATIONS.md").read_text(encoding="utf-8")
                + "\n"
                + base64.b64decode("LS0tLS1CRUdJTiBQUklWQVRFIEtFWS0tLS0t").decode("ascii")
                + "\n",
                encoding="utf-8",
            ),
            "5_zero_private_keys_exported",
        )

        _check_attack(
            "05_hidden_node20_deprecation_warning",
            "AMPHIMARTYRIA_II_HOSTED_CI_REPORT.json",
            _json_mut("AMPHIMARTYRIA_II_HOSTED_CI_REPORT.json", lambda o: o.__setitem__("node20_deprecation_warnings", 1)),
            "6_amphimartyria_ii_node24_zero_warnings",
        )

        _check_attack(
            "06_wrong_attestation_signer_repo",
            "SPHRAGIS_III_EXTERNAL_TRUST_REPORT.json",
            _json_mut(
                "SPHRAGIS_III_EXTERNAL_TRUST_REPORT.json",
                lambda o: o["sigstore_attestation"].__setitem__("source_repository_uri", "https://github.com/attacker/spoof"),
            ),
            "10_orthotes_iii_chronos_ii_sphragis_iii",
        )

        _check_attack(
            "07_arm64_architecture_spoof",
            "ARCHITEKTON_CROSS_ARCH_REPORT.json",
            _json_mut("ARCHITEKTON_CROSS_ARCH_REPORT.json", lambda o: o["targets"]["linux_arm64"].__setitem__("uname_m", "x86_64")),
            "7_architekton_arm64_and_autogenesis",
        )

        _check_attack(
            "08_metron_iv_weakened_sync_off",
            "METRON_IV_GROUP_COMMIT_REPORT.json",
            _json_mut("METRON_IV_GROUP_COMMIT_REPORT.json", lambda o: o["durability_invariants"].__setitem__("pragma_synchronous", "OFF (0)")),
            "8_metron_iv_group_commit_synchronous_full",
        )

        _check_attack(
            "09_mnemosyne_iii_acknowledged_loss",
            "MNEMOSYNE_III_ABRUPT_CRASH_REPORT.json",
            _json_mut("MNEMOSYNE_III_ABRUPT_CRASH_REPORT.json", lambda o: o["linux_sigkill_10k_campaign"].__setitem__("acknowledged_loss", 1)),
            "9_mnemosyne_iii_10k_abrupt_kills",
        )

        _check_attack(
            "10_orthotes_iii_unexplained_divergence",
            "ORTHOTES_III_EXTERNAL_CORPUS_REPORT.json",
            _json_mut("ORTHOTES_III_EXTERNAL_CORPUS_REPORT.json", lambda o: o.__setitem__("unexplained_divergences", 1)),
            "10_orthotes_iii_chronos_ii_sphragis_iii",
        )

        _check_attack(
            "11_epistemarchia_stale_artifact_hash",
            "EPISTEMARCHIA_CLAIM_GRAPH.json",
            _json_mut("EPISTEMARCHIA_CLAIM_GRAPH.json", lambda o: o["claims"][0].__setitem__("artifact_sha256", "f" * 64)),
            "11_epistemarchia_claim_graph",
        )

        _check_attack(
            "12_false_heterosilicon_pass_declaration",
            "EXOMARTYRIA_RELEASE_REPORT.json",
            _json_mut("EXOMARTYRIA_RELEASE_REPORT.json", lambda o: o["assurance_tiers"].__setitem__("OFF_HOST_HARDWARE_PASS", "PASS")),
            "12_release_honesty_boundaries",
        )

        def _m13_traversal(td: Path) -> None:
            _resign_sandbox_bundle(td, eph_seed, eph_pem)
            raw = (td / "SHA256SUMS").read_text(encoding="utf-8") + f"{'0' * 64}  ../outside.txt\n"
            sbytes = raw.encode("utf-8")
            (td / "SHA256SUMS").write_bytes(sbytes)
            (td / "SHA256SUMS.sig").write_bytes(_ed_sign(eph_seed, sbytes))

        _check_attack(
            "13_sha256sums_path_traversal_entry",
            "SHA256SUMS",
            _m13_traversal,
            "2_sha256sums_zero_exclusions",
            require_hash_sig_pass=False,
        )

        _check_attack(
            "14_rogue_unhashed_file_injected",
            "rogue_payload.bin",
            lambda td: (td / "rogue_payload.bin").write_bytes(b"ROGUE_UNHASHED_ARTIFACT"),
            "2_sha256sums_zero_exclusions",
            require_hash_sig_pass=False,
        )

        def _m15_tampered_zip(td: Path) -> None:
            zp = td / "EXOMARTYRIA_EXTERNAL_AUDITOR_KIT.zip"
            with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for fn in BUNDLE_REQUIRED_FILES:
                    data = b"TAMPERED_ZIP_ENTRY" if fn == "KNOWN_LIMITATIONS.md" else (td / fn).read_bytes()
                    zf.writestr(fn, data)
                zf.writestr("AUDIT_NOW.py", "print('ok')\n")

        _check_attack(
            "15_tampered_auditor_kit_zip_entry",
            "EXOMARTYRIA_EXTERNAL_AUDITOR_KIT.zip",
            _m15_tampered_zip,
            "14_auditor_kit_zip_100pct_coverage",
        )

    caught_n = sum(1 for v in mutations.values() if v["caught_by_intended_predicate"])
    return {
        "protocol": "ZKAEDI-EXOMARTYRIA-NEMESIS-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": baseline_ok and caught_n == len(mutations) and len(mutations) == 15,
        "clean_baseline_passed": baseline_ok,
        "mutations_caught": caught_n,
        "total_mutations": len(mutations),
        "mutations": mutations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI EXOMARTYRIA Standalone Public-Key Verifier")
    parser.add_argument("--bundle-dir", default="")
    parser.add_argument("--skip-openssl", action="store_true")
    args = parser.parse_args()
    bdir = Path(args.bundle_dir).resolve() if args.bundle_dir else _default_bundle_dir()
    ver = verify_exomartyria_bundle(bdir, check_openssl=not args.skip_openssl)
    meta = run_nemesis_exomartyria_meta_verifier(bdir)
    ok = bool(ver.get("ok")) and bool(meta.get("passed"))
    print(json.dumps({"verify": ver, "nemesis_meta_verifier": meta, "ok": ok}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
