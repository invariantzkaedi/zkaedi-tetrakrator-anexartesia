#!/usr/bin/env python3
"""Zero-Dependency Pure-Python RFC 8032 Ed25519 Public-Key Signing & OpenSSL Verification."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

# Edwards25519 curve parameters (RFC 8032 Section 5.1)
P = (1 << 255) - 19
L = (1 << 252) + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, P - 2, P)) % P
SQRT_M1 = pow(2, (P - 1) // 4, P)

# Extended homogeneous coordinates (X, Y, Z, T) with x=X/Z, y=Y/Z, x*y=T/Z
PointExt = Tuple[int, int, int, int]

_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")

# RFC 8032 Section 7.1 official test vectors (TEST 1, TEST 2, TEST 3)
RFC8032_TEST_VECTORS: Tuple[Tuple[str, str, str, str, str], ...] = (
    (
        "RFC8032_TEST_1_EMPTY",
        "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
        "",
        (
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
            "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
        ),
    ),
    (
        "RFC8032_TEST_2_ONE_BYTE",
        "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
        "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
        "72",
        (
            "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
            "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"
        ),
    ),
    (
        "RFC8032_TEST_3_TWO_BYTES",
        "c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
        "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025",
        "af82",
        (
            "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac"
            "18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a"
        ),
    ),
)


def _sha512(data: bytes) -> bytes:
    return hashlib.sha512(data).digest()


def _recover_x(y: int, sign: int) -> Optional[int]:
    if y >= P:
        return None
    x2 = ((y * y - 1) * pow(D * y * y + 1, P - 2, P)) % P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P != 0:
        x = (x * SQRT_M1) % P
    if (x * x - x2) % P != 0:
        return None
    if (x & 1) != sign:
        x = P - x
    return x


_BY = (4 * pow(5, P - 2, P)) % P
_BX = _recover_x(_BY, 0)
assert _BX is not None
BASE_POINT: PointExt = (_BX, _BY, 1, (_BX * _BY) % P)
IDENTITY_POINT: PointExt = (0, 1, 1, 0)


def _point_add(p: PointExt, q: PointExt) -> PointExt:
    x1, y1, z1, t1 = p
    x2, y2, z2, t2 = q
    a = ((y1 - x1) * (y2 - x2)) % P
    b = ((y1 + x1) * (y2 + x2)) % P
    c = (2 * D * t1 * t2) % P
    d = (2 * z1 * z2) % P
    e = (b - a) % P
    f = (d - c) % P
    g = (d + c) % P
    h = (b + a) % P
    return ((e * f) % P, (g * h) % P, (f * g) % P, (e * h) % P)


def _point_double(p: PointExt) -> PointExt:
    x1, y1, z1, _t1 = p
    a = (x1 * x1) % P
    b = (y1 * y1) % P
    c = (2 * z1 * z1) % P
    h = (a + b) % P
    e = (h - ((x1 + y1) * (x1 + y1)) % P) % P
    g = (a - b) % P
    f = (c + g) % P
    return ((e * f) % P, (g * h) % P, (f * g) % P, (e * h) % P)


def _point_mul(s: int, p: PointExt) -> PointExt:
    acc = IDENTITY_POINT
    addend = p
    k = s
    while k > 0:
        if k & 1:
            acc = _point_add(acc, addend)
        addend = _point_double(addend)
        k >>= 1
    return acc


def _point_encode(p: PointExt) -> bytes:
    x, y, z, _t = p
    zi = pow(z, P - 2, P)
    xp = (x * zi) % P
    yp = (y * zi) % P
    enc = yp | ((xp & 1) << 255)
    return enc.to_bytes(32, "little")


def _point_decode(data: bytes) -> Optional[PointExt]:
    if len(data) != 32:
        return None
    val = int.from_bytes(data, "little")
    y = val & ((1 << 255) - 1)
    sign = (val >> 255) & 1
    x = _recover_x(y, sign)
    if x is None:
        return None
    return (x, y, 1, (x * y) % P)


def _point_equal(p: PointExt, q: PointExt) -> bool:
    x1, y1, z1, _ = p
    x2, y2, z2, _ = q
    return ((x1 * z2 - x2 * z1) % P == 0) and ((y1 * z2 - y2 * z1) % P == 0)


def _secret_expand(seed32: bytes) -> Tuple[int, bytes]:
    if len(seed32) != 32:
        raise ValueError("Ed25519 private seed must be exactly 32 bytes")
    h = _sha512(seed32)
    a_bytes = bytearray(h[:32])
    a_bytes[0] &= 248
    a_bytes[31] &= 127
    a_bytes[31] |= 64
    a = int.from_bytes(a_bytes, "little")
    return a, h[32:]


def public_key_from_seed(seed32: bytes) -> bytes:
    """Derive 32-byte RFC 8032 Ed25519 public key from 32-byte private seed."""
    a, _prefix = _secret_expand(seed32)
    return _point_encode(_point_mul(a, BASE_POINT))


def generate_keypair() -> Tuple[bytes, bytes]:
    """Generate fresh (seed32, public_key32) Ed25519 keypair."""
    seed = secrets.token_bytes(32)
    return seed, public_key_from_seed(seed)


def sign_ed25519(seed32: bytes, message: bytes) -> bytes:
    """Return 64-byte deterministic RFC 8032 Ed25519 signature."""
    a, prefix = _secret_expand(seed32)
    pub = _point_encode(_point_mul(a, BASE_POINT))
    r = int.from_bytes(_sha512(prefix + message), "little") % L
    r_pt = _point_mul(r, BASE_POINT)
    r_enc = _point_encode(r_pt)
    k = int.from_bytes(_sha512(r_enc + pub + message), "little") % L
    s = (r + k * a) % L
    return r_enc + s.to_bytes(32, "little")


def verify_ed25519(public_key32: bytes, message: bytes, signature64: bytes) -> bool:
    """Strictly verify RFC 8032 Ed25519 signature (64 bytes) against 32-byte public key."""
    if len(public_key32) != 32 or len(signature64) != 64:
        return False
    a_pt = _point_decode(public_key32)
    r_pt = _point_decode(signature64[:32])
    if a_pt is None or r_pt is None:
        return False
    s = int.from_bytes(signature64[32:], "little")
    if s >= L:
        return False
    k = int.from_bytes(_sha512(signature64[:32] + public_key32 + message), "little") % L
    lhs = _point_mul(s, BASE_POINT)
    rhs = _point_add(r_pt, _point_mul(k, a_pt))
    return _point_equal(lhs, rhs)


def public_key_to_spki_pem(public_key32: bytes) -> str:
    """Encode 32-byte Ed25519 public key into standard X.509 SPKI PEM."""
    if len(public_key32) != 32:
        raise ValueError("Ed25519 public key must be 32 bytes")
    der = _SPKI_PREFIX + public_key32
    b64 = base64.encodebytes(der).decode("ascii").strip()
    return f"-----BEGIN PUBLIC KEY-----\n{b64}\n-----END PUBLIC KEY-----\n"


def spki_pem_to_public_key(pem_text: str) -> bytes:
    """Decode standard X.509 SPKI PEM back to raw 32-byte Ed25519 public key."""
    body = "".join(
        ln.strip()
        for ln in pem_text.splitlines()
        if ln.strip() and not ln.strip().startswith("-----")
    )
    der = base64.b64decode(body)
    if len(der) != len(_SPKI_PREFIX) + 32 or not der.startswith(_SPKI_PREFIX):
        raise ValueError("Invalid Ed25519 SPKI PEM header")
    return der[len(_SPKI_PREFIX) :]


def load_or_create_logos_signing_key(repo_root: Path) -> Tuple[bytes, bytes, Path]:
    """Load/create local build-only 32-byte Ed25519 seed (kept strictly out of git/public bundles)."""
    root = Path(repo_root).resolve()
    key_path = root / "build" / "logos_v8_ed25519_private.key"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    if key_path.is_file():
        raw = key_path.read_text(encoding="utf-8").strip()
        seed = bytes.fromhex(raw)
        if len(seed) == 32:
            return seed, public_key_from_seed(seed), key_path
    seed, pub = generate_keypair()
    key_path.write_text(seed.hex() + "\n", encoding="utf-8")
    return seed, pub, key_path


def verify_rfc8032_test_vectors() -> Dict[str, Any]:
    """Verify exact sign + verify conformance against official RFC 8032 Section 7.1 test vectors 1-3."""
    results = []
    for name, seed_hex, pub_hex, msg_hex, sig_hex in RFC8032_TEST_VECTORS:
        seed = bytes.fromhex(seed_hex)
        exp_pub = bytes.fromhex(pub_hex)
        msg = bytes.fromhex(msg_hex)
        exp_sig = bytes.fromhex(sig_hex)
        got_pub = public_key_from_seed(seed)
        got_sig = sign_ed25519(seed, msg)
        ver_ok = verify_ed25519(exp_pub, msg, exp_sig)
        tampered = bytearray(exp_sig)
        tampered[0] ^= 0x01
        reject_ok = not verify_ed25519(exp_pub, msg, bytes(tampered))
        results.append(
            {
                "vector": name,
                "pub_match": got_pub == exp_pub,
                "sig_match": got_sig == exp_sig,
                "verify_ok": ver_ok,
                "tamper_rejected": reject_ok,
            }
        )
    all_ok = all(r["pub_match"] and r["sig_match"] and r["verify_ok"] and r["tamper_rejected"] for r in results)
    return {"ok": all_ok, "vectors_checked": len(results), "results": results}


def _to_wsl_path_local(win_path: Path) -> str:
    s = str(win_path.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def openssl_verify_ed25519(
    pem_path: Path,
    message_path: Path,
    signature_path: Path,
) -> Dict[str, Any]:
    """Cross-verify an Ed25519 signature using native or WSL OpenSSL CLI (`pkeyutl -verify`)."""
    with tempfile.TemporaryDirectory() as tmp:
        # Try native openssl first (GitHub Linux CI / systems with openssl), else WSL /usr/bin/openssl
        native_cmds = (
            [
                "openssl",
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                str(pem_path),
                "-rawin",
                "-in",
                str(message_path),
                "-sigfile",
                str(signature_path),
            ],
        )
        for cmd in native_cmds:
            try:
                p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
                out = (p.stdout or "") + (p.stderr or "")
                return {"backend": "native_openssl", "ok": p.returncode == 0, "output": out.strip()}
            except OSError:
                break

        w_pem = _to_wsl_path_local(pem_path)
        w_msg = _to_wsl_path_local(message_path)
        w_sig = _to_wsl_path_local(signature_path)
        _ = tmp
        p = subprocess.run(
            [
                "wsl",
                "openssl",
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                w_pem,
                "-rawin",
                "-in",
                w_msg,
                "-sigfile",
                w_sig,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
        )
        out = ((p.stdout or "") + " " + (p.stderr or "")).strip()
        return {"backend": "wsl_openssl", "ok": p.returncode == 0, "output": out}


if __name__ == "__main__":
    tv = verify_rfc8032_test_vectors()
    seed, pub = generate_keypair()
    msg = b"ZKAEDI-LOGOS-V8-ED25519-SELFTEST"
    sig = sign_ed25519(seed, msg)
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        pem_p = tdir / "pub.pem"
        msg_p = tdir / "msg.bin"
        sig_p = tdir / "msg.sig"
        pem_p.write_text(public_key_to_spki_pem(pub), encoding="utf-8")
        msg_p.write_bytes(msg)
        sig_p.write_bytes(sig)
        ossl = openssl_verify_ed25519(pem_p, msg_p, sig_p)
    print(json.dumps({"rfc8032": tv, "openssl": ossl}, indent=2))
    raise SystemExit(0 if (tv["ok"] and ossl["ok"]) else 1)
