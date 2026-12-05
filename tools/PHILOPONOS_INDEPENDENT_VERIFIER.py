#!/usr/bin/env python3
"""ZKAEDI PHILOPONOS VII — Standalone Public-Key-Only Independent Verifier (T12).

Zero external dependencies, zero private keys, zero Python `assert` statements
(safe under `python -O -B` across Linux x86_64/ARM64, Windows, and macOS).
"""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple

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


def _pem_to_pub32(pem_text: str) -> bytes:
    body = "".join(ln.strip() for ln in pem_text.splitlines() if ln.strip() and not ln.strip().startswith("-----"))
    der = base64.b64decode(body)
    if len(der) != len(_SPKI_PREFIX) + 32 or not der.startswith(_SPKI_PREFIX):
        raise ValueError("Invalid Ed25519 SPKI PEM header")
    return der[len(_SPKI_PREFIX):]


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


def _openssl_verify(pem_path: Path, msg_path: Path, sig_path: Path) -> Optional[bool]:
    ossl = shutil.which("openssl")
    if not ossl:
        return None
    proc = subprocess.run(
        [ossl, "pkeyutl", "-verify", "-pubin", "-inkey", str(pem_path), "-rawin", "-in", str(msg_path), "-sigfile", str(sig_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=15,
    )
    return proc.returncode == 0


def verify_bundle(release_dir: Path, *, repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Fail-closed verification of sealed PHILOPONOS VII artifacts without modifying anything."""
    rdir = Path(release_dir).resolve()
    errors: List[str] = []

    if not _rfc8032_selfcheck():
        errors.append("RFC8032 Ed25519 self-check failed")

    req_files = (
        "PHILOPONOS_STAGE0_FREEZE.json",
        "PHILOPONOS_STAGE0_ORACLE_INVARIANCE.json",
        "PHILOPONOS_STAGE0_VI1_STATS.json",
        "PHILOPONOS_PREREGISTRATION.json",
        "ANAGNORISIS_200Q_SEALED.json",
        "ANAGNORISIS_200Q_SEALED.json.sha256",
        "PHILOPONOS_FROZEN_DEV_PARAMS.json",
        "PHILOPONOS_V7_REPORT.json",
        "SOPHROSYNE_FRONTIER_REPORT.json",
        "PHILOPONOS_PREDECESSOR_CHAIN.json",
        "SBOM.json",
        "MIGRATION_GUIDE.md",
        "REPRODUCTION_INSTRUCTIONS.md",
        "RELEASE_PUBLIC_KEY.pem",
        "SHA256SUMS",
        "SHA256SUMS.sig",
    )
    for fn in req_files:
        if not (rdir / fn).is_file():
            errors.append(f"Missing required artifact: {fn}")

    pem_p = rdir / "RELEASE_PUBLIC_KEY.pem"
    sums_p = rdir / "SHA256SUMS"
    sig_p = rdir / "SHA256SUMS.sig"
    ed_ok = False
    ossl_ok: Optional[bool] = None

    if pem_p.is_file() and sums_p.is_file() and sig_p.is_file():
        try:
            pub32 = _pem_to_pub32(pem_p.read_text(encoding="utf-8"))
            sums_bytes = sums_p.read_bytes()
            sig_bytes = sig_p.read_bytes()
            ed_ok = _ed_verify(pub32, sums_bytes, sig_bytes)
            if not ed_ok:
                errors.append("Ed25519 signature verification failed on SHA256SUMS")
            ossl_ok = _openssl_verify(pem_p, sums_p, sig_p)
            if ossl_ok is False:
                errors.append("OpenSSL Ed25519 signature verification failed")
        except Exception as exc:
            errors.append(f"Signature check exception: {exc}")

    # 100% SHA256SUMS coverage & digest match
    manifest_map: Dict[str, str] = {}
    if sums_p.is_file():
        for raw_ln in sums_p.read_text(encoding="utf-8").splitlines():
            ln = raw_ln.strip()
            if not ln:
                continue
            parts = ln.split(None, 1)
            if len(parts) != 2:
                errors.append(f"Malformed SHA256SUMS line: {ln}")
                continue
            hx, rel = parts[0], parts[1].strip()
            manifest_map[rel] = hx
            fp = rdir / rel
            if not fp.is_file():
                errors.append(f"SHA256SUMS references missing file: {rel}")
            elif _sha256_file(fp) != hx:
                errors.append(f"SHA256 mismatch on {rel}")

        disk_rels = sorted(
            p.relative_to(rdir).as_posix()
            for p in rdir.rglob("*")
            if p.is_file() and p.name not in ("SHA256SUMS", "SHA256SUMS.sig")
        )
        uncovered = sorted(set(disk_rels) - set(manifest_map.keys()))
        if uncovered:
            errors.append(f"Files on disk not covered by SHA256SUMS: {uncovered}")

    # Semantic, blind integrity, and metric consistency checks
    if (rdir / "ANAGNORISIS_200Q_SEALED.json").is_file() and (rdir / "PHILOPONOS_V7_REPORT.json").is_file():
        anag = json.loads((rdir / "ANAGNORISIS_200Q_SEALED.json").read_text(encoding="utf-8"))
        pre = json.loads((rdir / "PHILOPONOS_PREREGISTRATION.json").read_text(encoding="utf-8"))
        rep = json.loads((rdir / "PHILOPONOS_V7_REPORT.json").read_text(encoding="utf-8"))
        sha_line = (rdir / "ANAGNORISIS_200Q_SEALED.json.sha256").read_text(encoding="utf-8").split()[0]
        actual_anag_sha = _sha256_file(rdir / "ANAGNORISIS_200Q_SEALED.json")

        if anag.get("count") != 200 or len(anag.get("items_200", [])) != 200:
            errors.append("ANAGNORISIS task count != 200")
        if sum(anag.get("disjointness_audit", {}).values()) != 0:
            errors.append("ANAGNORISIS disjointness audit reported non-zero overlap")
        if actual_anag_sha != sha_line or actual_anag_sha != pre.get("anagnorisis_200q_sha256") or actual_anag_sha != rep.get("anagnorisis_200q_sha256"):
            errors.append("ANAGNORISIS precommitment SHA-256 mismatch across sealed manifest / prereg / report")
        if len(rep.get("six_arm_matrix", [])) != 6:
            errors.append("six_arm_matrix must contain all 6 experimental arms")
        if rep.get("dev_fit", {}).get("fitted_on") != "TELEIOS_DEV_80Q":
            errors.append("Calibrator must be fitted strictly on TELEIOS_DEV_80Q")
        if int(rep.get("deterministic_replay_diffs", -1)) != 0:
            errors.append("T07 deterministic replay diffs != 0")
        if not bool(rep.get("nemesis_v7", {}).get("all_passed")):
            errors.append("T09 NEMESIS VII did not pass all controls")

        # Separate abstention vs unconditional accuracy invariant
        for arm in rep.get("six_arm_matrix", []):
            if float(arm.get("coverage", -1.0)) + float(arm.get("abstention_rate", -1.0)) < 0.999:
                errors.append(f"Coverage + abstention_rate inconsistent in {arm.get('arm')}")

    # Optional Stage 0 VI.1 file immutability check against repo_root
    if repo_root is not None:
        root = Path(repo_root).resolve()
        freeze = json.loads((rdir / "PHILOPONOS_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
        for rec in freeze.get("immutable_vi1_files", []):
            fp = root / rec["rel_path"]
            if not fp.is_file() or _sha256_file(fp) != rec["sha256"]:
                errors.append(f"Immutable VI.1 file altered or missing: {rec['rel_path']}")

    return {
        "protocol": "ZKAEDI-PHILOPONOS-V7-INDEPENDENT-VERIFIER",
        "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "release_dir": str(rdir),
        "hashed_files_checked": len(manifest_map),
        "ed25519_ok": ed_ok,
        "openssl_ok": ossl_ok,
        "errors": errors,
        "ok": len(errors) == 0,
    }


def run_tamper_mutations(release_dir: Path) -> Dict[str, Any]:
    """Verify fail-closed detection against report, manifest, and signature mutations."""
    rdir = Path(release_dir).resolve()
    checks: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory() as tmp:
        troot = Path(tmp)

        # Mutation 1: Modify PHILOPONOS_V7_REPORT.json
        d1 = troot / "mut_report"
        shutil.copytree(rdir, d1)
        rp = d1 / "PHILOPONOS_V7_REPORT.json"
        rp.write_text(rp.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        res1 = verify_bundle(d1, repo_root=None)
        checks.append({"mutation": "report_tamper", "rejected": (not res1["ok"]), "errors": res1["errors"]})

        # Mutation 2: Modify SHA256SUMS without re-signing
        d2 = troot / "mut_sums"
        shutil.copytree(rdir, d2)
        sp = d2 / "SHA256SUMS"
        sp.write_text(sp.read_text(encoding="utf-8") + " ", encoding="utf-8")
        res2 = verify_bundle(d2, repo_root=None)
        checks.append({"mutation": "sha256sums_tamper", "rejected": (not res2["ok"]), "errors": res2["errors"]})

        # Mutation 3: Bit-flip Ed25519 signature
        d3 = troot / "mut_sig"
        shutil.copytree(rdir, d3)
        sgp = d3 / "SHA256SUMS.sig"
        raw = bytearray(sgp.read_bytes())
        raw[0] ^= 0xFF
        sgp.write_bytes(bytes(raw))
        res3 = verify_bundle(d3, repo_root=None)
        checks.append({"mutation": "signature_bitflip", "rejected": (not res3["ok"]), "errors": res3["errors"]})

    all_caught = all(c["rejected"] for c in checks)
    return {"passed_mutations": sum(1 for c in checks if c["rejected"]), "total_mutations": len(checks), "all_caught": all_caught, "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description="Standalone PHILOPONOS VII Independent Verifier (T12)")
    parser.add_argument("--release-dir", default="reports/PHILOPONOS_RELEASE")
    parser.add_argument("--repo-root", default="")
    parser.add_argument("--skip-tamper-tests", action="store_true")
    args = parser.parse_args()

    rdir = Path(args.release_dir).resolve()
    root = Path(args.repo_root).resolve() if args.repo_root else None
    rep = verify_bundle(rdir, repo_root=root)

    tamper_rep = None
    if not args.skip_tamper_tests:
        tamper_rep = run_tamper_mutations(rdir)
        rep["tamper_mutations"] = tamper_rep
        if not tamper_rep["all_caught"]:
            rep["ok"] = False

    print(json.dumps(rep, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
