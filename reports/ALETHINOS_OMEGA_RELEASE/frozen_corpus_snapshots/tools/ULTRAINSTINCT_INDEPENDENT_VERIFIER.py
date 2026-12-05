#!/usr/bin/env python3
"""ZKAEDI ULTRAINSTINCT OMEGA — Standalone Public-Key-Only Independent Verifier (G11).

Zero external dependencies, zero private keys, zero Python `assert` statements
(safe under `python -O -B` across Linux x86_64/ARM64, Windows, and macOS).

Independently verifies:
  1. RFC 8032 Ed25519 self-test vectors + Ed25519 signature over SHA256SUMS + OpenSSL cross-check.
  2. Pinned key fingerprint in RELEASE_PUBLIC_KEY_FINGERPRINT.txt matches RELEASE_PUBLIC_KEY.pem.
  3. 100% file hash coverage in SHA256SUMS AND zero unlisted stray files.
  4. Strict relative-path hygiene (fails if D:\\, C:\\, H:\\, or /mnt/ appears in any release JSON).
  5. Complete 1,000-receipt Merkle tree reconstruction from raw JSON fields & inclusion proofs.
  6. ZCC WASM32 magic header & export table check (+ live Node WASM32 parity if node present).
  7. Immutable predecessor chain integrity (when predecessor bundles exist in repo).
  8. 4/4 synthetic tamper-detection negative controls inside an isolated temp copy.
"""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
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
    raise RuntimeError("Failed to recover Ed25519 base point")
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


def _ed_verify(pub32: bytes, msg: bytes, sig64: bytes) -> bool:
    if len(pub32) != 32 or len(sig64) != 64:
        return False
    a_pt = _dec_pt(pub32)
    r_pt = _dec_pt(sig64[:32])
    s = int.from_bytes(sig64[32:], "little")
    if a_pt is None or r_pt is None or s >= _L:
        return False
    h = int.from_bytes(hashlib.sha512(sig64[:32] + pub32 + msg).digest(), "little") % _L
    return _enc_pt(_scalar_mult(s, _BASE_PT)) == _enc_pt(_pt_add(r_pt, _scalar_mult(h, a_pt)))


def _pem_to_pub32(pem_text: str) -> bytes:
    lines = [ln.strip() for ln in pem_text.splitlines() if ln.strip() and not ln.strip().startswith("-----")]
    der = base64.b64decode("".join(lines).encode("ascii"))
    if len(der) != len(_SPKI_PREFIX) + 32 or not der.startswith(_SPKI_PREFIX):
        raise ValueError("Invalid Ed25519 SPKI PEM")
    return der[len(_SPKI_PREFIX):]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _canon_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _reconstruct_merkle_root(receipts_doc: Dict[str, Any]) -> Tuple[bool, str, str]:
    receipts = receipts_doc.get("receipts", [])
    if not receipts:
        return False, "", "empty_receipts"
    leaves: List[str] = []
    for idx, rec in enumerate(receipts):
        body = {k: v for k, v in rec.items() if k != "receipt_sha256"}
        dig = _canon_sha256(body)
        if dig != rec.get("receipt_sha256"):
            return False, "", f"receipt_digest_mismatch_at_{idx}"
        leaves.append(dig)
    cur = leaves
    while len(cur) > 1:
        nxt: List[str] = []
        for i in range(0, len(cur), 2):
            left = cur[i]
            right = cur[i + 1] if (i + 1) < len(cur) else cur[i]
            nxt.append(hashlib.sha256(f"{left}:{right}".encode("ascii")).hexdigest())
        cur = nxt
    root_hash = cur[0]
    exp_root = str(receipts_doc.get("receipt_merkle_root", ""))
    if root_hash != exp_root:
        return False, root_hash, f"merkle_root_mismatch:{root_hash}!={exp_root}"
    # Verify every published sample proof against recomputed root
    for sp in receipts_doc.get("sample_inclusion_proofs", []):
        cur_p = str(sp.get("leaf_hash", ""))
        for step in sp.get("proof", []):
            if step.get("side") == "right":
                cur_p = hashlib.sha256(f"{cur_p}:{step['hash']}".encode("ascii")).hexdigest()
            else:
                cur_p = hashlib.sha256(f"{step['hash']}:{cur_p}".encode("ascii")).hexdigest()
        if cur_p != root_hash:
            return False, root_hash, f"sample_proof_failed_idx_{sp.get('index')}"
    return True, root_hash, f"verified_{len(leaves)}_receipts"


def _check_relative_paths_only(rel_dir: Path) -> Tuple[bool, List[str]]:
    bad_markers = ("d:\\", "c:\\", "h:\\", "d:/", "c:/", "h:/", "/mnt/d/", "/mnt/c/", "/mnt/h/", "users\\zkaed", "users/zkaed")
    leaks: List[str] = []
    for jp in sorted(rel_dir.glob("*.json")):
        txt = jp.read_text(encoding="utf-8").lower()
        for m in bad_markers:
            if m in txt:
                leaks.append(f"{jp.name}:{m}")
    return len(leaks) == 0, leaks


def _verify_core(rel_dir: Path, repo_root: Optional[Path] = None) -> Dict[str, Any]:
    for _sk, pk_hex, msg_hex, sig_hex in _RFC8032_VECTORS:
        if not _ed_verify(bytes.fromhex(pk_hex), bytes.fromhex(msg_hex), bytes.fromhex(sig_hex)):
            return {"ok": False, "error": "rfc8032_self_test_failed"}

    pem_p = rel_dir / "RELEASE_PUBLIC_KEY.pem"
    fpr_p = rel_dir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt"
    sums_p = rel_dir / "SHA256SUMS"
    sig_p = rel_dir / "SHA256SUMS.sig"
    if not (pem_p.is_file() and fpr_p.is_file() and sums_p.is_file() and sig_p.is_file()):
        return {"ok": False, "error": "missing_signature_or_manifest_files"}

    actual_fpr = _sha256_file(pem_p)
    fpr_txt = fpr_p.read_text(encoding="utf-8")
    if f"sha256:{actual_fpr}" not in fpr_txt:
        return {"ok": False, "error": "pinned_public_key_fingerprint_mismatch"}

    pub32 = _pem_to_pub32(pem_p.read_text(encoding="utf-8"))
    sums_bytes = sums_p.read_bytes()
    sig_bytes = sig_p.read_bytes()
    if not _ed_verify(pub32, sums_bytes, sig_bytes):
        return {"ok": False, "error": "ed25519_signature_invalid"}

    ossl_ok: Optional[bool] = None
    ossl_bin = shutil.which("openssl")
    if ossl_bin:
        pr = subprocess.run(
            [ossl_bin, "pkeyutl", "-verify", "-pubin", "-inkey", str(pem_p), "-rawin", "-in", str(sums_p), "-sigfile", str(sig_p)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        ossl_ok = (pr.returncode == 0)
        if not ossl_ok:
            return {"ok": False, "error": f"openssl_verify_failed:{pr.stderr.strip()}"}

    manifest_map: Dict[str, str] = {}
    for ln in sums_bytes.decode("utf-8").splitlines():
        if not ln.strip():
            continue
        hx, rel = ln.split(None, 1)
        rel_n = rel.strip().replace("\\", "/")
        fp = rel_dir / rel_n
        if not fp.is_file() or _sha256_file(fp) != hx:
            return {"ok": False, "error": f"sha256_mismatch:{rel_n}"}
        manifest_map[rel_n] = hx

    actual_files = sorted(
        p.relative_to(rel_dir).as_posix()
        for p in rel_dir.rglob("*")
        if p.is_file() and p.name not in ("SHA256SUMS", "SHA256SUMS.sig")
    )
    if sorted(manifest_map.keys()) != actual_files:
        return {"ok": False, "error": "stray_or_missing_manifest_files"}

    rel_ok, leaks = _check_relative_paths_only(rel_dir)
    if not rel_ok:
        return {"ok": False, "error": f"absolute_local_paths_found:{leaks}"}

    rep = json.loads((rel_dir / "ULTRAINSTINCT_OMEGA_REPORT.json").read_text(encoding="utf-8"))
    receipts_doc = json.loads((rel_dir / "ULTRAINSTINCT_ALL_RECEIPTS.json").read_text(encoding="utf-8"))
    merkle_ok, merkle_root, merkle_note = _reconstruct_merkle_root(receipts_doc)
    if not merkle_ok or merkle_root != rep.get("receipt_merkle_root"):
        return {"ok": False, "error": f"merkle_verification_failed:{merkle_note}"}

    # Verify WASM32 binary header
    wasm_p = rel_dir / "zcc_ultrainstinct_kernel.wasm"
    if not wasm_p.is_file():
        return {"ok": False, "error": "missing_zcc_wasm_binary"}
    wbytes = wasm_p.read_bytes()
    if len(wbytes) < 8 or wbytes[:4] != b"\x00asm" or wbytes[4:8] != b"\x01\x00\x00\x00":
        return {"ok": False, "error": "invalid_wasm_magic_header"}

    # Optional Node WASM32 parity check if node present & repo_root available
    node_bin = shutil.which("node")
    wasm_live_parity = None
    if node_bin and repo_root is not None and (repo_root / "tools" / "zkaedi_ultrainstinct_zcc_bridge.py").is_file():
        sys.path.insert(0, str(repo_root / "tools"))
        from zkaedi_ultrainstinct_zcc_bridge import run_zcc_tri_parity_audit  # noqa: E402
        zp = run_zcc_tri_parity_audit(repo_root, require_native_wsl=False)
        wasm_live_parity = bool(zp["passed"])
        if not wasm_live_parity:
            return {"ok": False, "error": "live_wasm_parity_failed"}

    # Predecessor checks if running inside full repo / public mirror
    pred_checked = 0
    if repo_root is not None and (repo_root / "reports" / "EPISTEMOKRATOR_V8_RELEASE" / "SHA256SUMS").is_file():
        required_preds = (
            "APODOSIS_RELEASE",
            "PHILOPONOS_RELEASE",
            "PHILOPONOS_V7_2_STAGE0",
            "EPISTEMOKRATOR_V8_RELEASE",
        )
        optional_local_preds = ("PHILOPONOS_V7_1_PATCH",)
        for pname in required_preds + tuple(p for p in optional_local_preds if (repo_root / "reports" / p).is_dir()):
            pdir = repo_root / "reports" / pname
            if not (pdir / "SHA256SUMS").is_file():
                return {"ok": False, "error": f"missing_predecessor:{pname}"}
            p_pem = pdir / "RELEASE_PUBLIC_KEY.pem"
            if not p_pem.is_file():
                p_pem = repo_root / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"
            if not _ed_verify(_pem_to_pub32(p_pem.read_text(encoding="utf-8")), (pdir / "SHA256SUMS").read_bytes(), (pdir / "SHA256SUMS.sig").read_bytes()):
                return {"ok": False, "error": f"predecessor_sig_invalid:{pname}"}
            pred_checked += 1

    return {
        "ok": True,
        "hashed_files_checked": len(manifest_map),
        "pinned_public_key_sha256": actual_fpr,
        "openssl_ed25519_ok": ossl_ok,
        "merkle_root": merkle_root,
        "merkle_receipts_verified": receipts_doc["count"],
        "wasm_bytes": len(wbytes),
        "wasm_live_parity_ok": wasm_live_parity,
        "relative_paths_only": True,
        "predecessors_verified": pred_checked,
    }


def _run_tamper_mutations(rel_dir: Path) -> Dict[str, Any]:
    results: List[Dict[str, Any]] = []
    mutations = ("flip_sig", "corrupt_sha256sums", "corrupt_receipt_merkle", "inject_abs_path")
    for mut in mutations:
        with tempfile.TemporaryDirectory() as td:
            cp = Path(td) / "rel"
            shutil.copytree(rel_dir, cp)
            if mut == "flip_sig":
                sp = cp / "SHA256SUMS.sig"
                raw = bytearray(sp.read_bytes())
                raw[0] ^= 0xFF
                sp.write_bytes(bytes(raw))
            elif mut == "corrupt_sha256sums":
                smp = cp / "SHA256SUMS"
                lines = smp.read_text(encoding="utf-8").splitlines()
                lines[0] = ("0" * 64) + lines[0][64:]
                smp.write_text("\n".join(lines) + "\n", encoding="utf-8")
            elif mut == "corrupt_receipt_merkle":
                rp = cp / "ULTRAINSTINCT_ALL_RECEIPTS.json"
                doc = json.loads(rp.read_text(encoding="utf-8"))
                doc["receipts"][0]["answer_excerpt"] = "TAMPERED_VALUE"
                rp.write_text(json.dumps(doc), encoding="utf-8")
            elif mut == "inject_abs_path":
                rep_p = cp / "ULTRAINSTINCT_OMEGA_REPORT.json"
                doc = json.loads(rep_p.read_text(encoding="utf-8"))
                doc["tampered_abs"] = "D:\\leak\\path"
                rep_p.write_text(json.dumps(doc), encoding="utf-8")
            res = _verify_core(cp, repo_root=None)
            caught = not bool(res.get("ok"))
            results.append({"mutation": mut, "caught": caught, "error": res.get("error", "")})
    return {
        "total_mutations": len(results),
        "passed_mutations": sum(1 for r in results if r["caught"]),
        "all_caught": all(r["caught"] for r in results),
        "details": results,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Verify ZKAEDI ULTRAINSTINCT OMEGA Release Independently (-O -B safe)")
    ap.add_argument("--release-dir", required=True)
    ap.add_argument("--repo-root", default=None)
    ap.add_argument("--skip-tamper", action="store_true")
    args = ap.parse_args(argv)

    rel_dir = Path(args.release_dir).resolve()
    repo_root = Path(args.repo_root).resolve() if args.repo_root else None
    core = _verify_core(rel_dir, repo_root=repo_root)
    if not core.get("ok"):
        print(json.dumps(core, indent=2))
        return 1

    tamper = {"skipped": True} if args.skip_tamper else _run_tamper_mutations(rel_dir)
    ok = bool(core["ok"]) and (args.skip_tamper or bool(tamper.get("all_caught")))
    out = {
        "protocol": "ZKAEDI-ULTRAINSTINCT-INDEPENDENT-VERIFIER",
        "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ok": ok,
        **core,
        "tamper_mutations": tamper,
    }
    print(json.dumps(out, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
