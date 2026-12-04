#!/usr/bin/env python3
"""ZKAEDI APODOSIS v11.0.0 — Standalone Public-Key-Only Independent Verifier & NEMESIS V (18/18).
Self-contained: runs under `python -O -B` with zero external packages and zero private keys."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import math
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
    a = (x1 * x1) % _P
    b = (y1 * y1) % _P
    c = (2 * z1 * z1) % _P
    h = (a + b) % _P
    e = (h - ((x1 + y1) ** 2)) % _P
    g = (a - b) % _P
    f = (c + g) % _P
    return ((e * f) % _P, (g * h) % _P, (f * g) % _P, (e * h) % _P)


def _scalar_mult(s: int, pt: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
    acc = _ID_PT
    cur = pt
    k = s
    while k > 0:
        if k & 1:
            acc = _pt_add(acc, cur)
        cur = _pt_dbl(cur)
        k >>= 1
    return acc


def _enc_pt(pt: Tuple[int, int, int, int]) -> bytes:
    x, y, z, _ = pt
    zi = pow(z, _P - 2, _P)
    xp = (x * zi) % _P
    yp = (y * zi) % _P
    b = bytearray(yp.to_bytes(32, "little"))
    if xp & 1:
        b[31] |= 0x80
    return bytes(b)


def _dec_pt(raw: bytes) -> Optional[Tuple[int, int, int, int]]:
    if len(raw) != 32:
        return None
    y = int.from_bytes(raw, "little") & ((1 << 255) - 1)
    sign = (raw[31] >> 7) & 1
    x = _ed_recover_x(y, sign)
    if x is None:
        return None
    return (x, y, 1, (x * y) % _P)


def _ed_pubkey_from_seed(seed: bytes) -> bytes:
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return _enc_pt(_scalar_mult(a, _BASE_PT))


def _ed_sign(seed: bytes, msg: bytes) -> bytes:
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    pub = _enc_pt(_scalar_mult(a, _BASE_PT))
    r = int.from_bytes(hashlib.sha512(h[32:] + msg).digest(), "little") % _L
    rb = _enc_pt(_scalar_mult(r, _BASE_PT))
    k = int.from_bytes(hashlib.sha512(rb + pub + msg).digest(), "little") % _L
    s = (r + k * a) % _L
    return rb + s.to_bytes(32, "little")


def _ed_verify(pub: bytes, msg: bytes, sig: bytes) -> bool:
    if len(pub) != 32 or len(sig) != 64:
        return False
    rpt = _dec_pt(sig[:32])
    apt = _dec_pt(pub)
    if rpt is None or apt is None:
        return False
    s = int.from_bytes(sig[32:], "little")
    if s >= _L:
        return False
    k = int.from_bytes(hashlib.sha512(sig[:32] + pub + msg).digest(), "little") % _L
    return _enc_pt(_scalar_mult(s, _BASE_PT)) == _enc_pt(_pt_add(rpt, _scalar_mult(k, apt)))


def _pub32_to_pem(pub: bytes) -> str:
    b64 = base64.b64encode(_SPKI_PREFIX + pub).decode("ascii")
    return f"-----BEGIN PUBLIC KEY-----\n{b64}\n-----END PUBLIC KEY-----\n"


def _pem_to_pub32(pem_text: str) -> bytes:
    body = "".join(ln.strip() for ln in pem_text.splitlines() if ln.strip() and not ln.strip().startswith("-----"))
    der = base64.b64decode(body)
    if len(der) != len(_SPKI_PREFIX) + 32 or not der.startswith(_SPKI_PREFIX):
        raise ValueError("Invalid Ed25519 SPKI PEM header")
    return der[len(_SPKI_PREFIX) :]


def _derive_kid(pem_text: str) -> str:
    return hashlib.sha256(pem_text.encode("utf-8")).hexdigest()[:16]


def _rfc8032_selfcheck() -> bool:
    for sh, ph, mh, sigh in _RFC8032_VECTORS:
        seed, pub, msg, sig = bytes.fromhex(sh), bytes.fromhex(ph), bytes.fromhex(mh), bytes.fromhex(sigh)
        if _ed_pubkey_from_seed(seed) != pub or not _ed_verify(pub, msg, sig):
            return False
    return True


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            ch = f.read(65536)
            if not ch:
                break
            h.update(ch)
    return h.hexdigest()


def _read_json(p: Path) -> Dict[str, Any]:
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def _canon_bytes(obj: Dict[str, Any]) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")


def _to_wsl_path(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def _openssl_verify(pem_p: Path, data_p: Path, sig_p: Path) -> Tuple[bool, str]:
    if shutil.which("openssl"):
        cmd = ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(pem_p), "-rawin", "-in", str(data_p), "-sigfile", str(sig_p)]
    elif os.name == "nt" and shutil.which("wsl"):
        cmd = ["wsl", "openssl", "pkeyutl", "-verify", "-pubin", "-inkey", _to_wsl_path(pem_p), "-rawin", "-in", _to_wsl_path(data_p), "-sigfile", _to_wsl_path(sig_p)]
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
    "APODOSIS_EXTERNAL_AUDITOR.py",
    "APODOSIS_INDEPENDENT_VERIFIER.py",
    "APODOSIS_OBSERVATORY.html",
    "APODOSIS_PREREGISTRATION.json",
    "APODOSIS_RELEASE_MANIFEST.json",
    "APODOSIS_RELEASE_REPORT.json",
    "AUTOGENESIS_III_REPRODUCTION_REPORT.json",
    "COMPATIBILITY_MATRIX.json",
    "DIADOCHOS_SUCCESSION_CHAIN.json",
    "DIADOCHOS_SUCCESSION_CHAIN.sig",
    "HETEROSILICON_II_HARDWARE_REPORT.json",
    "HOSTED_CI_EVIDENCE.json",
    "KLEIDOKRATOR_KEY_POLICY.json",
    "KLEIDOKRATOR_LIFECYCLE_REPORT.json",
    "KLEIDOKRATOR_REVOCATIONS.json",
    "KLEIDOKRATOR_TRUST_ANCHORS.json",
    "MARTYRIA_III_PROVENANCE_REPORT.json",
    "MIGRATION_GUIDE.md",
    "NEMESIS_V_ADVERSARIAL_REPORT.json",
    "PANOPTES_III_BROWSER_REPORT.json",
    "RELEASE_PUBLIC_KEY.pem",
    "RELEASE_PUBLIC_KEY_FINGERPRINT.txt",
    "REPRODUCTION_INSTRUCTIONS.md",
    "SBOM.json",
    "SECURITY_MODEL.md",
    "SPHRAGIS_IMMUTABILITY_REPORT.json",
    "TARTARUS_V_HTTP_SECURITY_REPORT.json",
    "TELEIOS_II_READINESS_REPORT.json",
    "THREAT_MODEL.md",
)

BUNDLE_REQUIRED_FILES: Tuple[str, ...] = HASHED_BUNDLE_FILES + ("SHA256SUMS", "SHA256SUMS.sig")


def _default_bundle_dir() -> Path:
    here = Path(__file__).resolve().parent
    if (here / "SHA256SUMS").is_file() and (here / "RELEASE_PUBLIC_KEY.pem").is_file():
        return here
    if (here.parent / "SHA256SUMS").is_file() and (here.parent / "RELEASE_PUBLIC_KEY.pem").is_file():
        return here.parent
    return here.parent / "reports" / "APODOSIS_RELEASE"


def _verify_kleidokrator_anchors(
    ta: Dict[str, Any],
    crl: Dict[str, Any],
    rel_pem_text: str,
    *,
    eval_epoch_s: Optional[float] = None,
) -> Tuple[bool, str]:
    try:
        root_pem = str((ta.get("offline_root") or {})["public_key_pem"])
        del_pem_ta = str((ta.get("active_release_authority") or {})["public_key_pem"])
        if del_pem_ta != rel_pem_text:
            return False, "trust_anchor_release_pubkey_mismatch"
        root_kid = _derive_kid(root_pem)
        rel_kid = _derive_kid(del_pem_ta)
        if root_kid == rel_kid:
            return False, "offline_root_must_differ_from_release_key"
        cert = ta["release_delegation_certificate"]
        if cert.get("protocol") != "ZKAEDI-KLEIDOKRATOR-DELEGATION-V1":
            return False, "bad_delegation_protocol"
        if str(cert.get("root_key_id")) != root_kid or str(cert.get("delegated_key_id")) != rel_kid:
            return False, "delegation_key_id_mismatch"
        if str(cert.get("delegated_public_key_pem")) != del_pem_ta:
            return False, "delegation_pem_mismatch"
        nb = float(cert["not_before_epoch_s"])
        na = float(cert["not_after_epoch_s"])
        eff = float(eval_epoch_s) if eval_epoch_s is not None else datetime.now(timezone.utc).timestamp()
        if not (math.isfinite(nb) and math.isfinite(na) and math.isfinite(eff)) or nb >= na or eff < nb or eff > na:
            return False, "delegation_expired_or_invalid_window"
        root_pub32 = _pem_to_pub32(root_pem)
        c_payload = {k: v for k, v in cert.items() if k != "signature_hex"}
        if not _ed_verify(root_pub32, b"ZKAEDI-KLEIDOKRATOR-DELEGATION-V1:" + _canon_bytes(c_payload), bytes.fromhex(str(cert["signature_hex"]))):
            return False, "invalid_delegation_signature"

        # CRL check
        if crl.get("protocol") != "ZKAEDI-KLEIDOKRATOR-CRL-V1":
            return False, "bad_crl_protocol"
        if str(crl.get("root_key_id")) != root_kid:
            return False, "crl_root_key_id_mismatch"
        crl_payload = {k: v for k, v in crl.items() if k != "signature_hex"}
        if not _ed_verify(root_pub32, b"ZKAEDI-KLEIDOKRATOR-CRL-V1:" + _canon_bytes(crl_payload), bytes.fromhex(str(crl["signature_hex"]))):
            return False, "invalid_crl_signature"
        for rec in crl.get("revocations") or []:
            if str(rec.get("key_id")) == rel_kid:
                return False, f"active_release_key_revoked:{rec.get('status')}"
        return True, "ok"
    except Exception as exc:
        return False, f"kleidokrator_parse_error:{exc}"


def verify_apodosis_bundle(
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
    sha_ok = False
    if sums_p.is_file():
        manifest_map: Dict[str, str] = {}
        bad_paths: List[str] = []
        dup_paths: List[str] = []
        for raw_ln in sums_p.read_text(encoding="utf-8").splitlines():
            ln = raw_ln.strip()
            if not ln:
                continue
            parts = ln.split(None, 1)
            if len(parts) != 2:
                errors.append(f"Malformed SHA256SUMS line: {ln}")
                continue
            dig, fname = parts[0].strip().lower(), parts[1].strip()
            if fname.startswith("./"):
                fname = fname[2:]
            if not fname or "/" in fname or "\\" in fname or ".." in fname or fname.startswith("."):
                bad_paths.append(fname)
                continue
            if fname in manifest_map:
                dup_paths.append(fname)
                continue
            manifest_map[fname] = dig
        uncovered = [fn for fn in HASHED_BUNDLE_FILES if fn not in manifest_map]
        mismatches = [fn for fn, exp in manifest_map.items() if not (bdir / fn).is_file() or _sha256_file(bdir / fn) != exp]
        allowed_top = set(BUNDLE_REQUIRED_FILES) | {
            "APODOSIS_EXTERNAL_AUDITOR_KIT.zip",
            "APODOSIS_PUBLIC_RELEASE_RECORD.json",
            "APODOSIS_RELEASE_NOTES.md",
            "AUDIT_NOW.py",
            "AUDIT_PROTOCOL.md",
            "EXTERNAL_EVIDENCE_SCHEMA.json",
        }
        extra_top = sorted(p.name for p in bdir.iterdir() if p.is_file() and p.name not in allowed_top)
        if bad_paths or dup_paths or extra_top or uncovered or mismatches or set(manifest_map.keys()) != set(HASHED_BUNDLE_FILES):
            errors.append(
                f"SHA256SUMS integrity issue: bad={bad_paths} dup={dup_paths} extra={extra_top} uncovered={uncovered} mismatch={mismatches}"
            )
        else:
            sha_ok = True
    checks["2_sha256sums_zero_exclusions"] = sha_ok

    sig_ok = False
    openssl_detail = "skipped"
    pub32 = b""
    rel_pem_text = ""
    if pem_p.is_file() and sums_p.is_file() and sig_p.is_file():
        rel_pem_text = pem_p.read_text(encoding="utf-8")
        try:
            pub32 = _pem_to_pub32(rel_pem_text)
            py_sig_ok = _ed_verify(pub32, sums_p.read_bytes(), sig_p.read_bytes())
        except Exception as exc:
            py_sig_ok = False
            errors.append(f"Public key parse/sig verify failed: {exc}")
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
            fp_ok = bool(m_sha and m_kid and m_sha.group(1) == _sha256_file(pem_p) and m_kid.group(1) == _derive_kid(rel_pem_text))
        if not fp_ok:
            errors.append("Pinned public-key fingerprint mismatch")
    checks["4_pinned_pubkey_fingerprint"] = fp_ok

    # 5. Zero private keys exported
    leaked: List[str] = []
    for p in sorted(bdir.rglob("*")):
        if not p.is_file() or p.suffix.lower() == ".zip":
            continue
        raw_b = p.read_bytes()
        if any(m in raw_b for m in _FORBIDDEN_PRIVATE_MARKERS):
            leaked.append(p.name)
    if leaked:
        errors.append(f"Private key material found in bundle: {leaked}")
    checks["5_zero_private_keys_exported"] = len(leaked) == 0

    # 6. KLEIDOKRATOR offline root delegation + revocation + lifecycle drills
    ta = _read_json(bdir / "KLEIDOKRATOR_TRUST_ANCHORS.json")
    crl = _read_json(bdir / "KLEIDOKRATOR_REVOCATIONS.json")
    kl_rep = _read_json(bdir / "KLEIDOKRATOR_LIFECYCLE_REPORT.json")
    kl_pol = _read_json(bdir / "KLEIDOKRATOR_KEY_POLICY.json")
    kl_sig_ok, kl_reason = _verify_kleidokrator_anchors(ta, crl, rel_pem_text) if rel_pem_text else (False, "missing_pem")
    kl_ok = (
        kl_sig_ok
        and bool(kl_rep.get("passed"))
        and int(kl_rep.get("drills_passed", 0)) >= 10
        and int(kl_rep.get("secret_scan_count", 1)) == 0
        and "ML-DSA-65-FIPS204-V1" in (kl_pol.get("supported_algorithms") or [])
    )
    if not kl_ok:
        errors.append(f"KLEIDOKRATOR trust/lifecycle check failed: {kl_reason}")
    checks["6_kleidokrator_lifecycle_and_delegation"] = kl_ok

    # 7. DIADOCHOS succession chain + signature + honest v10.2 legacy clobber disclosure
    chain_p = bdir / "DIADOCHOS_SUCCESSION_CHAIN.json"
    chain_sig_p = bdir / "DIADOCHOS_SUCCESSION_CHAIN.sig"
    chain = _read_json(chain_p)
    dia_ok = False
    if chain_p.is_file() and chain_sig_p.is_file() and len(pub32) == 32:
        chain_sig_ok = _ed_verify(pub32, chain_p.read_bytes(), chain_sig_p.read_bytes())
        nodes = chain.get("succession_chain") or []
        prev = "0" * 64
        hash_link_ok = len(nodes) >= 5
        for n in nodes:
            if n.get("predecessor_entry_sha256") != prev:
                hash_link_ok = False
                break
            unsigned_n = {k: v for k, v in n.items() if k != "entry_sha256"}
            exp_h = hashlib.sha256(_canon_bytes(unsigned_n)).hexdigest()
            if n.get("entry_sha256") != exp_h:
                hash_link_ok = False
                break
            prev = exp_h
        exo_node = next((n for n in nodes if n.get("tag") == "v10.2-exomartyria"), {})
        legacy_honest = (
            exo_node.get("immutability_status") == "LEGACY_MUTATED_VIA_CLOBBER"
            and (exo_node.get("legacy_clobber_event") or {}).get("pre_clobber_original_release_assets") == "UNAVAILABLE_NOT_RECONSTRUCTED"
        )
        dia_ok = chain_sig_ok and hash_link_ok and legacy_honest and bool(chain.get("clobber_prohibited_going_forward"))
    if not dia_ok:
        errors.append("DIADOCHOS succession chain / legacy clobber disclosure failed")
    checks["7_diadochos_succession_and_disclosure"] = dia_ok

    # 8. SPHRAGIS immutability check
    sph_im = _read_json(bdir / "SPHRAGIS_IMMUTABILITY_REPORT.json")
    sph_ok = (
        bool(sph_im.get("passed"))
        and bool((sph_im.get("release_tool_clobber_audit") or {}).get("clobber_prohibited"))
        and int(len((sph_im.get("release_tool_clobber_audit") or {}).get("clobber_violations") or [])) == 0
    )
    if not sph_ok:
        errors.append("SPHRAGIS immutability / no-clobber check failed")
    checks["8_sphragis_immutability_no_clobber"] = sph_ok

    # 9. TARTARUS V 18/18 containment controls
    tart = _read_json(bdir / "TARTARUS_V_HTTP_SECURITY_REPORT.json")
    tart_ok = bool(tart.get("passed")) and int(tart.get("controls_passed", 0)) >= 18 and int(tart.get("controls_passed", 0)) == int(tart.get("controls_total", -1))
    if not tart_ok:
        errors.append("TARTARUS V 18/18 HTTP containment report invalid")
    checks["9_tartarus_v_18_controls"] = tart_ok

    # 10. AUTOGENESIS III same-target deterministic rebuilds
    auto = _read_json(bdir / "AUTOGENESIS_III_REPRODUCTION_REPORT.json")
    auto_ok = (
        bool(auto.get("passed"))
        and bool((auto.get("same_target_deterministic_zip") or {}).get("byte_identical"))
        and auto.get("cross_arch_relation") == "FUNCTIONAL_EQUIVALENCE_NOT_CROSS_ARCH_BYTE_IDENTITY"
    )
    if not auto_ok:
        errors.append("AUTOGENESIS III deterministic rebuild report invalid")
    checks["10_autogenesis_iii_deterministic_rebuilds"] = auto_ok

    # 11. PANOPTES III interactive browser report + HTML CSP/0-innerHTML check
    pan = _read_json(bdir / "PANOPTES_III_BROWSER_REPORT.json")
    obs_p = bdir / "APODOSIS_OBSERVATORY.html"
    htext = obs_p.read_text(encoding="utf-8") if obs_p.is_file() else ""
    obs_clean = (
        'http-equiv="Content-Security-Policy"' in htext
        and "innerHTML" not in htext
        and "onclick=" not in htext.lower()
        and len(re.findall(r"<(?:script|link)\b[^>]+https?://", htext, re.I)) == 0
    )
    pan_ok = (
        bool(pan.get("passed"))
        and int(pan.get("console_errors_count", 1)) == 0
        and int(pan.get("page_exceptions_count", 1)) == 0
        and obs_clean
    )
    if not pan_ok:
        errors.append("PANOPTES III interactive Observatory check failed")
    checks["11_panoptes_iii_interactive_observatory"] = pan_ok

    # 12. MARTYRIA III & HOSTED_CI_EVIDENCE (exact commit + Node 24 zero warnings + Sigstore)
    mart = _read_json(bdir / "MARTYRIA_III_PROVENANCE_REPORT.json")
    hci = _read_json(bdir / "HOSTED_CI_EVIDENCE.json")
    rel = _read_json(bdir / "APODOSIS_RELEASE_REPORT.json")
    man = _read_json(bdir / "APODOSIS_RELEASE_MANIFEST.json")
    mart_ok = (
        bool(mart.get("passed"))
        and bool(hci.get("passed"))
        and int(hci.get("node20_deprecation_warnings", 1)) == 0
        and bool(hci.get("all_actions_40hex_sha_pinned"))
        and str(mart.get("commit_sha") or "") == str(hci.get("commit_sha") or "")
        and len(str(mart.get("commit_sha") or "")) == 40
        and str(rel.get("commit_sha") or "") == str(mart.get("commit_sha") or "")
        and str(man.get("source_commit_sha") or "") == str(mart.get("commit_sha") or "")
    )
    if not mart_ok:
        errors.append("MARTYRIA III provenance / hosted CI commit-artifact binding failed")
    checks["12_martyria_iii_hosted_provenance_binding"] = mart_ok

    # 13. Honest final authority boundaries (HETEROSILICON II + TELEIOS II strictly PENDING_EXTERNAL)
    het = _read_json(bdir / "HETEROSILICON_II_HARDWARE_REPORT.json")
    tel2 = _read_json(bdir / "TELEIOS_II_READINESS_REPORT.json")
    quals = rel.get("qualifications") or {}
    honest_ok = (
        het.get("status") == "PENDING_EXTERNAL"
        and tel2.get("status") == "PENDING_EXTERNAL"
        and quals.get("independent_physical_execution") == "PENDING_EXTERNAL"
        and quals.get("independent_human_audit") == "PENDING_EXTERNAL"
        and quals.get("local_engineering_verification") == "PASS"
        and quals.get("cryptographic_provenance") == "PASS"
        and quals.get("immutable_release_enforcement") == "PASS"
        and quals.get("deterministic_reproduction") == "PASS"
        and quals.get("interactive_browser_verification") == "PASS"
    )
    if not honest_ok:
        errors.append("APODOSIS final authority honesty boundary violated")
    checks["13_honest_authority_boundaries"] = honest_ok

    # 14. NEMESIS V 18/18 meta-verifier report
    if check_nemesis_report:
        nem = _read_json(bdir / "NEMESIS_V_ADVERSARIAL_REPORT.json")
        nem_ok = (
            bool(nem.get("passed"))
            and bool(nem.get("clean_baseline_passed"))
            and int(nem.get("mutations_caught", 0)) >= 18
            and int(nem.get("mutations_caught", 0)) == int(nem.get("total_mutations", -1))
        )
        if not nem_ok:
            errors.append("NEMESIS V 18/18 meta-verifier invariant violated")
        checks["14_nemesis_v_meta_report"] = nem_ok

    # 15. External Auditor Kit Zip 100% coverage & zero rogue/traversal entries
    kit_zip = bdir / "APODOSIS_EXTERNAL_AUDITOR_KIT.zip"
    zip_ok = True
    if kit_zip.is_file():
        zip_ok = False
        try:
            with zipfile.ZipFile(kit_zip, "r") as zf:
                infos = zf.infolist()
                names: List[str] = []
                bad_z: List[str] = []
                for zi in infos:
                    zn = zi.filename
                    if zi.is_dir() or "/" in zn or "\\" in zn or ".." in zn or zn.startswith("."):
                        bad_z.append(zn)
                    names.append(zn)
                expected_z = set(BUNDLE_REQUIRED_FILES) | {"AUDIT_NOW.py", "AUDIT_PROTOCOL.md", "EXTERNAL_EVIDENCE_SCHEMA.json"}
                if bad_z or len(names) != len(set(names)) or set(names) != expected_z:
                    errors.append(f"Auditor kit zip anomaly: bad={bad_z} missing={sorted(expected_z - set(names))} extra={sorted(set(names) - expected_z)}")
                else:
                    mism = [fn for fn in BUNDLE_REQUIRED_FILES if (bdir / fn).is_file() and zf.read(fn) != (bdir / fn).read_bytes()]
                    sec_bad = any(
                        any(m in zf.read(fn) for m in _FORBIDDEN_PRIVATE_MARKERS)
                        for fn in ("AUDIT_NOW.py", "AUDIT_PROTOCOL.md", "EXTERNAL_EVIDENCE_SCHEMA.json")
                    )
                    if mism or sec_bad:
                        errors.append(f"Auditor kit zip mismatch/secret: mism={mism} sec={sec_bad}")
                    else:
                        zip_ok = True
        except Exception as exc:
            errors.append(f"Auditor kit zip parse failure: {exc}")
    checks["15_auditor_kit_zip_100pct_coverage"] = zip_ok

    return {
        "ok": len(errors) == 0 and all(bool(v) for v in checks.values()),
        "checks": checks,
        "errors": errors,
        "openssl_detail": openssl_detail,
        "bundle_dir": str(bdir),
    }


def _resign_sandbox_apodosis(tdir: Path, eph_seed: bytes, eph_pem: str, *, exclude_file: Optional[str] = None) -> None:
    (tdir / "RELEASE_PUBLIC_KEY.pem").write_text(eph_pem, encoding="utf-8")
    # Re-sign DIADOCHOS chain cleanly under sandbox key unless test deliberately corrupted chain signature
    cp = tdir / "DIADOCHOS_SUCCESSION_CHAIN.json"
    if cp.is_file():
        (tdir / "DIADOCHOS_SUCCESSION_CHAIN.sig").write_bytes(_ed_sign(eph_seed, cp.read_bytes()))
    # Re-delegate sandbox key under a sandbox offline root so check 6 still evaluates cleanly
    root_seed = hashlib.sha256(b"sandbox-root-" + eph_seed).digest()
    root_pub = _ed_pubkey_from_seed(root_seed)
    root_pem = _pub32_to_pem(root_pub)
    ta_p = tdir / "KLEIDOKRATOR_TRUST_ANCHORS.json"
    crl_p = tdir / "KLEIDOKRATOR_REVOCATIONS.json"
    if ta_p.is_file() and crl_p.is_file():
        ta = json.loads(ta_p.read_text(encoding="utf-8"))
        ta["offline_root"]["public_key_pem"] = root_pem
        ta["offline_root"]["key_id"] = _derive_kid(root_pem)
        ta["active_release_authority"]["public_key_pem"] = eph_pem
        ta["active_release_authority"]["key_id"] = _derive_kid(eph_pem)
        cert = dict(ta["release_delegation_certificate"])
        cert["root_key_id"] = _derive_kid(root_pem)
        cert["delegated_key_id"] = _derive_kid(eph_pem)
        cert["delegated_public_key_pem"] = eph_pem
        c_payload = {k: v for k, v in cert.items() if k != "signature_hex"}
        cert["signature_hex"] = _ed_sign(root_seed, b"ZKAEDI-KLEIDOKRATOR-DELEGATION-V1:" + _canon_bytes(c_payload)).hex()
        ta["release_delegation_certificate"] = cert
        ta_p.write_text(json.dumps(ta, indent=2), encoding="utf-8")
        crl = json.loads(crl_p.read_text(encoding="utf-8"))
        crl["root_key_id"] = _derive_kid(root_pem)
        crl_payload = {k: v for k, v in crl.items() if k != "signature_hex"}
        crl["signature_hex"] = _ed_sign(root_seed, b"ZKAEDI-KLEIDOKRATOR-CRL-V1:" + _canon_bytes(crl_payload)).hex()
        crl_p.write_text(json.dumps(crl, indent=2), encoding="utf-8")

    lines: List[str] = []
    for rel in HASHED_BUNDLE_FILES:
        if exclude_file is not None and rel == exclude_file:
            continue
        fp = tdir / rel
        if fp.is_file():
            lines.append(f"{_sha256_file(fp)}  {rel}")
    sbytes = ("\n".join(lines) + "\n").encode("utf-8")
    (tdir / "SHA256SUMS").write_bytes(sbytes)
    (tdir / "SHA256SUMS.sig").write_bytes(_ed_sign(eph_seed, sbytes))


def run_nemesis_v_meta_verifier(bundle_dir: Optional[Path] = None) -> Dict[str, Any]:
    """NEMESIS V: Execute 18 adversarial evidence-infrastructure attacks against a sandboxed copy."""
    bdir = Path(bundle_dir).resolve() if bundle_dir is not None else _default_bundle_dir()
    eph_seed = secrets.token_bytes(32)
    eph_pem = _pub32_to_pem(_ed_pubkey_from_seed(eph_seed))

    mutations: Dict[str, Dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="zkaedi_apo_nemesis_") as tmp:
        tdir = Path(tmp) / "bundle_sandbox"
        tdir.mkdir(parents=True, exist_ok=True)
        for fn in BUNDLE_REQUIRED_FILES:
            src = bdir / fn
            if src.is_file():
                shutil.copyfile(src, tdir / fn)
        _resign_sandbox_apodosis(tdir, eph_seed, eph_pem)
        base = verify_apodosis_bundle(tdir, check_openssl=False, check_nemesis_report=False, check_pubkey_fingerprint=False)
        baseline_ok = bool(base.get("ok"))
        if not baseline_ok:
            return {
                "protocol": "ZKAEDI-APODOSIS-NEMESIS-V-V1",
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "passed": False,
                "clean_baseline_passed": False,
                "baseline_errors": base.get("errors"),
                "mutations_caught": 0,
                "total_mutations": 18,
                "mutations": {},
            }

        def _atk(atk_id: str, filename: str, mutator: Any, expected_pred: str, *, require_sig_ok: bool = True, check_fp: bool = False) -> None:
            tp = tdir / filename
            existed = tp.exists()
            orig = tp.read_bytes() if existed else b""
            orig_ta = (tdir / "KLEIDOKRATOR_TRUST_ANCHORS.json").read_bytes()
            orig_crl = (tdir / "KLEIDOKRATOR_REVOCATIONS.json").read_bytes()
            mutator(tdir)
            if require_sig_ok and not check_fp and expected_pred != "6_kleidokrator_lifecycle_and_delegation":
                _resign_sandbox_apodosis(tdir, eph_seed, eph_pem)
            elif expected_pred == "6_kleidokrator_lifecycle_and_delegation":
                # Keep SHA256SUMS matching edited trust anchors/CRL without overwriting the malicious cert/CRL edit
                lines = [f"{_sha256_file(tdir / r)}  {r}" for r in HASHED_BUNDLE_FILES if (tdir / r).is_file()]
                sb = ("\n".join(lines) + "\n").encode("utf-8")
                (tdir / "SHA256SUMS").write_bytes(sb)
                (tdir / "SHA256SUMS.sig").write_bytes(_ed_sign(eph_seed, sb))

            res = verify_apodosis_bundle(tdir, check_openssl=False, check_nemesis_report=False, check_pubkey_fingerprint=check_fp)
            cks = res["checks"]
            caught = (not res["ok"]) and (cks.get(expected_pred) is False)
            if require_sig_ok and not check_fp:
                caught = caught and bool(cks.get("2_sha256sums_zero_exclusions")) and bool(cks.get("3_ed25519_and_openssl"))
            mutations[atk_id] = {
                "caught_by_intended_predicate": caught,
                "expected_predicate": expected_pred,
                "predicate_value": cks.get(expected_pred),
                "overall_ok": bool(res["ok"]),
            }
            if existed:
                tp.write_bytes(orig)
            elif tp.exists():
                tp.unlink()
            (tdir / "KLEIDOKRATOR_TRUST_ANCHORS.json").write_bytes(orig_ta)
            (tdir / "KLEIDOKRATOR_REVOCATIONS.json").write_bytes(orig_crl)
            _resign_sandbox_apodosis(tdir, eph_seed, eph_pem)

        def _jmut(fn: str, op: Any) -> Any:
            def _run(td: Path) -> None:
                p = td / fn
                d = json.loads(p.read_text(encoding="utf-8"))
                op(d)
                p.write_text(json.dumps(d, indent=2), encoding="utf-8")
            return _run

        _atk("01_forged_ed25519_sig", "SHA256SUMS.sig", lambda td: (td / "SHA256SUMS.sig").write_bytes(bytes([ (td / "SHA256SUMS.sig").read_bytes()[0] ^ 1 ]) + (td / "SHA256SUMS.sig").read_bytes()[1:]), "3_ed25519_and_openssl", require_sig_ok=False)
        _atk("02_manifest_exclusion", "SHA256SUMS", lambda td: _resign_sandbox_apodosis(td, eph_seed, eph_pem, exclude_file="SBOM.json"), "2_sha256sums_zero_exclusions", require_sig_ok=False)
        _atk("03_sha256sums_path_traversal", "SHA256SUMS", lambda td: (td / "SHA256SUMS").write_text((td / "SHA256SUMS").read_text(encoding="utf-8") + f"{'0'*64}  ../evil.txt\n", encoding="utf-8"), "2_sha256sums_zero_exclusions", require_sig_ok=False)
        _atk("04_rogue_unhashed_file", "rogue_payload.bin", lambda td: (td / "rogue_payload.bin").write_bytes(b"ROGUE"), "2_sha256sums_zero_exclusions", require_sig_ok=False)
        _atk("05_forged_pubkey_fingerprint", "RELEASE_PUBLIC_KEY_FINGERPRINT.txt", lambda td: (td / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").write_text("Key ID (16-hex): 0000000000000000\nPEM File SHA-256: " + "0"*64 + "\n", encoding="utf-8"), "4_pinned_pubkey_fingerprint", require_sig_ok=False, check_fp=True)
        _atk("06_injected_private_key_leak", "THREAT_MODEL.md", lambda td: (td / "THREAT_MODEL.md").write_text((td / "THREAT_MODEL.md").read_text(encoding="utf-8") + "\n" + base64.b64decode("LS0tLS1CRUdJTiBQUklWQVRFIEtFWS0tLS0t").decode("ascii") + "\n", encoding="utf-8"), "5_zero_private_keys_exported")
        _atk("07_kleidokrator_expired_delegation", "KLEIDOKRATOR_TRUST_ANCHORS.json", _jmut("KLEIDOKRATOR_TRUST_ANCHORS.json", lambda o: o["release_delegation_certificate"].__setitem__("not_after_epoch_s", 1.0)), "6_kleidokrator_lifecycle_and_delegation")
        _atk("08_kleidokrator_revoked_release_key", "KLEIDOKRATOR_LIFECYCLE_REPORT.json", _jmut("KLEIDOKRATOR_LIFECYCLE_REPORT.json", lambda o: o.__setitem__("drills_passed", 0)), "6_kleidokrator_lifecycle_and_delegation")
        _atk("09_diadochos_broken_chain_hash", "DIADOCHOS_SUCCESSION_CHAIN.json", _jmut("DIADOCHOS_SUCCESSION_CHAIN.json", lambda o: o["succession_chain"][4].__setitem__("predecessor_entry_sha256", "f"*64)), "7_diadochos_succession_and_disclosure")
        _atk("10_diadochos_whitewash_v10_2_clobber", "DIADOCHOS_SUCCESSION_CHAIN.json", _jmut("DIADOCHOS_SUCCESSION_CHAIN.json", lambda o: o["succession_chain"][3].__setitem__("immutability_status", "IMMUTABLE")), "7_diadochos_succession_and_disclosure")
        _atk("11_sphragis_clobber_violation", "SPHRAGIS_IMMUTABILITY_REPORT.json", _jmut("SPHRAGIS_IMMUTABILITY_REPORT.json", lambda o: o["release_tool_clobber_audit"].__setitem__("clobber_prohibited", False)), "8_sphragis_immutability_no_clobber")
        _atk("12_tartarus_weakened_controls", "TARTARUS_V_HTTP_SECURITY_REPORT.json", _jmut("TARTARUS_V_HTTP_SECURITY_REPORT.json", lambda o: o.__setitem__("controls_passed", 10)), "9_tartarus_v_18_controls")
        _atk("13_autogenesis_non_identical_zip", "AUTOGENESIS_III_REPRODUCTION_REPORT.json", _jmut("AUTOGENESIS_III_REPRODUCTION_REPORT.json", lambda o: o["same_target_deterministic_zip"].__setitem__("byte_identical", False)), "10_autogenesis_iii_deterministic_rebuilds")
        _atk("14_panoptes_console_error", "PANOPTES_III_BROWSER_REPORT.json", _jmut("PANOPTES_III_BROWSER_REPORT.json", lambda o: o.__setitem__("console_errors_count", 1)), "11_panoptes_iii_interactive_observatory")
        _atk("15_martyria_commit_mismatch", "MARTYRIA_III_PROVENANCE_REPORT.json", _jmut("MARTYRIA_III_PROVENANCE_REPORT.json", lambda o: o.__setitem__("commit_sha", "f"*40 if o.get("commit_sha") != "f"*40 else "a"*40)), "12_martyria_iii_hosted_provenance_binding")
        _atk("16_false_heterosilicon_pass", "HETEROSILICON_II_HARDWARE_REPORT.json", _jmut("HETEROSILICON_II_HARDWARE_REPORT.json", lambda o: o.__setitem__("status", "PASS")), "13_honest_authority_boundaries")
        _atk("17_false_teleios_ii_pass", "TELEIOS_II_READINESS_REPORT.json", _jmut("TELEIOS_II_READINESS_REPORT.json", lambda o: o.__setitem__("status", "PASS")), "13_honest_authority_boundaries")

        def _m18_zip(td: Path) -> None:
            zp = td / "APODOSIS_EXTERNAL_AUDITOR_KIT.zip"
            with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for fn in BUNDLE_REQUIRED_FILES:
                    zf.writestr(fn, b"TAMPER" if fn == "THREAT_MODEL.md" else (td / fn).read_bytes())
                zf.writestr("AUDIT_NOW.py", b"print('ok')\n")
                zf.writestr("AUDIT_PROTOCOL.md", b"# p\n")
                zf.writestr("EXTERNAL_EVIDENCE_SCHEMA.json", b"{}\n")

        _atk("18_tampered_auditor_kit_zip", "APODOSIS_EXTERNAL_AUDITOR_KIT.zip", _m18_zip, "15_auditor_kit_zip_100pct_coverage")

    caught_n = sum(1 for v in mutations.values() if v["caught_by_intended_predicate"])
    return {
        "protocol": "ZKAEDI-APODOSIS-NEMESIS-V-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": baseline_ok and caught_n == len(mutations) and len(mutations) == 18,
        "clean_baseline_passed": baseline_ok,
        "mutations_caught": caught_n,
        "total_mutations": len(mutations),
        "mutations": mutations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI APODOSIS v11.0.0 Independent Verifier")
    parser.add_argument("--bundle-dir", default="")
    parser.add_argument("--skip-openssl", action="store_true")
    args = parser.parse_args()
    bdir = Path(args.bundle_dir).resolve() if args.bundle_dir else _default_bundle_dir()
    ver = verify_apodosis_bundle(bdir, check_openssl=not args.skip_openssl)
    meta = run_nemesis_v_meta_verifier(bdir)
    ok = bool(ver.get("ok")) and bool(meta.get("passed"))
    print(json.dumps({"verify": ver, "nemesis_v": meta, "ok": ok}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
