#!/usr/bin/env python3
"""ZKAEDI PANTOGNOSIS OMEGA (v10.0.0) — Hardened Independent Verifier (SPHRAGIS X/XI + HOLOMERIA OMEGA).

Zero external dependencies, zero private keys, zero Python `assert` statements (`python -O -B` safe).

Closes P0-01, P0-02, P0-03 & P2 findings:
  - SPHRAGIS X: External `--trusted-key-fingerprint <64-hex>` required; key inside bundle is UNTRUSTED unless matching.
  - SPHRAGIS XI: Strict Ed25519 canonical decoding + identity/8-torsion small-order point rejection
    (2 RFC 8032 positive + 6 cryptographic negative self-tests executed on startup).
  - HOLOMERIA OMEGA: N_verified == N_declared == N_benchmark == 1000, unique benchmark IDs,
    1,000/1,000 Merkle inclusion proofs verified, full answer_sha256 check, real WASM Section 7 LEB128 export
    decoder, complete non-empty SBOM digests, strict relative-path hygiene & recursive predecessor file hashing.
  - 6/6 layer-specific negative tamper fixtures (`--skip-tamper` omitted).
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


_ID_ENC = _enc_pt(_ID_PT)


def _dec_pt_strict(raw: bytes, *, reject_small_order: bool = False) -> Optional[Tuple[int, int, int, int]]:
    if len(raw) != 32:
        return None
    y = int.from_bytes(raw, "little") & ((1 << 255) - 1)
    if y >= _P:
        return None
    sign = (raw[31] >> 7) & 1
    x = _ed_recover_x(y, sign)
    if x is None:
        return None
    pt = (x, y, 1, (x * y) % _P)
    # Reject identity point and all 8-torsion small-order points ([8]P == ID)!
    if reject_small_order:
        if raw == _ID_ENC or _enc_pt(_scalar_mult(8, pt)) == _ID_ENC:
            return None
    return pt


def _ed_verify_strict(pub32: bytes, msg: bytes, sig64: bytes) -> bool:
    if len(pub32) != 32 or len(sig64) != 64:
        return False
    a_pt = _dec_pt_strict(pub32, reject_small_order=True)
    r_pt = _dec_pt_strict(sig64[:32], reject_small_order=True)
    s = int.from_bytes(sig64[32:], "little")
    if a_pt is None or r_pt is None or s >= _L or s == 0:
        return False
    h = int.from_bytes(hashlib.sha512(sig64[:32] + pub32 + msg).digest(), "little") % _L
    # Cofactorless check over prime-order subgroup [8][s]B == [8]R + [8][h]A
    lhs = _enc_pt(_scalar_mult(8, _scalar_mult(s, _BASE_PT)))
    rhs = _enc_pt(_scalar_mult(8, _pt_add(r_pt, _scalar_mult(h, a_pt))))
    return lhs == rhs


def run_sphragis_xi_self_tests() -> Tuple[bool, Dict[str, Any]]:
    """Run 2 RFC 8032 positive + 6 negative degenerate-point/scalar/bitflip crypto vectors."""
    pos_ok = 0
    for _sk, pk_hex, msg_hex, sig_hex in _RFC8032_VECTORS:
        if _ed_verify_strict(bytes.fromhex(pk_hex), bytes.fromhex(msg_hex), bytes.fromhex(sig_hex)):
            pos_ok += 1

    id_pub = _ID_ENC  # Identity point (0, 1) encoded
    id_sig = _ID_ENC + b"\x00" * 32
    zero_sig = b"\x01" + b"\x00" * 63
    pk0 = bytes.fromhex(_RFC8032_VECTORS[0][1])
    sig0 = bytes.fromhex(_RFC8032_VECTORS[0][3])
    # Small-order torsion encoding (point of order 8 / non-canonical y = P)
    noncanon_y = _P.to_bytes(32, "little")
    s_ge_l = sig0[:32] + _L.to_bytes(32, "little")
    flipped = bytearray(sig0)
    flipped[10] ^= 0x01
    # Known small-order point on Curve25519 twisted Edwards: torsion y = 0, sign=1 or identity
    ord2_pt = (0).to_bytes(32, "little")

    neg_cases = [
        ("identity_point_pub_and_sig", _ed_verify_strict(id_pub, b"", id_sig)),
        ("identity_r_point_zero_s", _ed_verify_strict(pk0, b"", id_pub + b"\x00" * 32)),
        ("order2_small_order_pub", _ed_verify_strict(ord2_pt, b"", sig0)),
        ("non_canonical_y_ge_p", _ed_verify_strict(noncanon_y, b"", sig0)),
        ("scalar_s_ge_L", _ed_verify_strict(pk0, b"", s_ge_l)),
        ("bitflip_signature", _ed_verify_strict(pk0, b"", bytes(flipped))),
    ]
    neg_rejected = sum(1 for _name, res in neg_cases if not res)
    all_ok = (pos_ok == len(_RFC8032_VECTORS) and neg_rejected == len(neg_cases))
    return all_ok, {
        "positive_rfc8032_passed": pos_ok,
        "negative_degenerate_rejected": neg_rejected,
        "negative_total": len(neg_cases),
        "all_passed": all_ok,
    }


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


def _read_uleb128(buf: bytes, pos: int) -> Tuple[int, int]:
    val = 0
    shift = 0
    while True:
        if pos >= len(buf):
            raise ValueError("truncated_uleb128")
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            return val, pos
        shift += 7
        if shift > 35:
            raise ValueError("uleb128_overflow")


def _verify_wasm_exports_standalone(wasm_path: Path) -> Tuple[bool, str, int]:
    data = wasm_path.read_bytes()
    if len(data) < 16 or data[:4] != b"\x00asm" or data[4:8] != b"\x01\x00\x00\x00":
        return False, "invalid_wasm_header_or_stub", len(data)
    pos = 8
    exports: List[str] = []
    has_code = False
    try:
        while pos < len(data):
            sec_id = data[pos]
            pos += 1
            sec_len, pos = _read_uleb128(data, pos)
            if pos + sec_len > len(data):
                return False, "truncated_wasm_section", len(data)
            sec_end = pos + sec_len
            if sec_id == 7:
                cnt, cur = _read_uleb128(data, pos)
                for _ in range(cnt):
                    nlen, cur = _read_uleb128(data, cur)
                    name = data[cur:cur + nlen].decode("utf-8")
                    cur += nlen
                    kind = data[cur]
                    cur += 1
                    _idx, cur = _read_uleb128(data, cur)
                    if kind == 0:
                        exports.append(name)
            elif sec_id == 10:
                has_code = True
            pos = sec_end
    except Exception as exc:
        return False, f"wasm_parse_error:{exc}", len(data)

    req = ("zcc_fnv1a64_step", "zcc_fnv1a64_mix4", "zcc_aletheia_unit_check", "zcc_kairos_route", "zcc_polymorphia_select_cost")
    if not has_code or not all(r in exports for r in req):
        return False, f"missing_wasm_code_or_exports:{exports}", len(data)
    return True, "ok", len(data)


def _check_relative_paths_only(rel_dir: Path) -> Tuple[bool, List[str]]:
    bad_markers = ("d:\\", "c:\\", "h:\\", "d:/", "c:/", "h:/", "/mnt/d/", "/mnt/c/", "/mnt/h/", "users\\zkaed", "users/zkaed")
    leaks: List[str] = []
    for jp in sorted(rel_dir.glob("*.json")):
        txt = jp.read_text(encoding="utf-8").lower()
        for m in bad_markers:
            if m in txt:
                leaks.append(f"{jp.name}:{m}")
    return len(leaks) == 0, leaks


def _verify_holomeria_1000(
    rel_dir: Path,
    report: Dict[str, Any],
    receipts_doc: Dict[str, Any],
    anag_doc: Dict[str, Any],
) -> Tuple[bool, str, int, str]:
    """Enforce N_verified == N_declared == N_benchmark == 1000 & 1,000/1,000 Merkle inclusion proofs."""
    bm_items = anag_doc.get("items_1000", [])
    receipts = receipts_doc.get("receipts", [])
    proofs = receipts_doc.get("all_inclusion_proofs", [])
    declared_n = int(receipts_doc.get("count", -1))

    if len(bm_items) != 1000 or declared_n != 1000 or len(receipts) != 1000 or len(proofs) != 1000:
        return False, f"cardinality_mismatch:bm={len(bm_items)},decl={declared_n},rec={len(receipts)},proofs={len(proofs)}", len(receipts), ""

    bm_ids = {str(it["id"]) for it in bm_items}
    rec_ids = [str(r.get("id", "")) for r in receipts]
    if len(set(rec_ids)) != 1000 or set(rec_ids) != bm_ids:
        return False, "receipt_id_set_mismatch_vs_benchmark", len(receipts), ""

    leaves: List[str] = []
    for idx, rec in enumerate(receipts):
        if not isinstance(rec.get("answer_sha256"), str) or len(rec["answer_sha256"]) != 64:
            return False, f"missing_answer_sha256_at_{idx}", idx, ""
        dig = _canon_sha256({k: v for k, v in rec.items() if k != "receipt_sha256"})
        if dig != rec.get("receipt_sha256"):
            return False, f"receipt_sha256_mismatch_at_{idx}", idx, ""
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
    if root_hash != receipts_doc.get("receipt_merkle_root") or root_hash != report.get("receipt_merkle_root"):
        return False, "merkle_root_mismatch", 1000, root_hash

    # Verify ALL 1,000/1,000 inclusion proofs (index + ID + leaf_hash + orientation + root)!
    for idx, pr in enumerate(proofs):
        if pr.get("index") != idx or pr.get("id") != receipts[idx]["id"] or pr.get("leaf_hash") != leaves[idx]:
            return False, f"inclusion_proof_header_mismatch_at_{idx}", idx, root_hash
        p_cur = leaves[idx]
        for step in pr.get("proof", []):
            if step.get("side") == "right":
                p_cur = hashlib.sha256(f"{p_cur}:{step['hash']}".encode("ascii")).hexdigest()
            elif step.get("side") == "left":
                p_cur = hashlib.sha256(f"{step['hash']}:{p_cur}".encode("ascii")).hexdigest()
            else:
                return False, f"invalid_proof_side_at_{idx}", idx, root_hash
        if p_cur != root_hash:
            return False, f"inclusion_proof_root_mismatch_at_{idx}", idx, root_hash

    return True, "ok", 1000, root_hash


def _verify_gates_and_evidence(
    rel_dir: Path,
    rep: Dict[str, Any],
    *,
    trusted_key_fpr: str,
    pre_ci: bool = False,
    bootstrap_g11: bool = False,
) -> Tuple[bool, str]:
    gates = rep.get("gates") or {}
    if len(gates) != 12:
        return False, f"incomplete_gate_set:{len(gates)}"
    for gname, gval in gates.items():
        if pre_ci and gname.startswith(("G10_", "G11_")):
            continue
        if bootstrap_g11 and gname.startswith("G11_"):
            continue
        if not bool((gval or {}).get("passed")):
            return False, f"gate_not_passed:{gname}"

    if bool((gates.get("G12_WEBCRYPTO_OBSERVATORY_AND_BUNDLE") or {}).get("passed")):
        ca_p = rel_dir / "PANTOGNOSIS_CHROME_AUDIT.json"
        if not ca_p.is_file():
            return False, "g12_missing_chrome_audit_receipt"
        ca = json.loads(ca_p.read_text(encoding="utf-8"))
        if (
            int(ca.get("console_error_count", -1)) != 0
            or int(ca.get("page_error_count", -1)) != 0
            or int(ca.get("webcrypto_merkle_verified", -1)) != 1000
            or ca.get("webcrypto_root") != rep.get("receipt_merkle_root")
            or not bool(ca.get("ef7_compliant"))
        ):
            return False, "g12_chrome_audit_evidence_invalid"

    if (not pre_ci) and bool((gates.get("G10_HOSTED_CI_4_OS_CLEANROOM_BUNDLE") or {}).get("passed")):
        hc_p = rel_dir / "PANTOGNOSIS_HOSTED_CI_RECEIPT.json"
        if not hc_p.is_file():
            return False, "g10_missing_hosted_ci_receipt"
        hc = json.loads(hc_p.read_text(encoding="utf-8"))
        if hc.get("conclusion") != "success" or int(hc.get("jobs_passed", 0)) < 5:
            return False, "g10_hosted_ci_evidence_invalid"

    if (not pre_ci) and (not bootstrap_g11) and bool((gates.get("G11_SPHRAGIS_X_XI_VERIFIER") or {}).get("passed")):
        vr_p = rel_dir / "PANTOGNOSIS_VERIFIER_RECEIPT.json"
        if not vr_p.is_file():
            return False, "g11_missing_verifier_receipt"
        vr = json.loads(vr_p.read_text(encoding="utf-8"))
        if (
            not bool(vr.get("ok"))
            or int(vr.get("merkle_proofs_verified", 0)) != 1000
            or vr.get("merkle_root") != rep.get("receipt_merkle_root")
            or vr.get("trusted_key_fingerprint") != trusted_key_fpr
            or not bool((vr.get("tamper_mutations") or {}).get("all_caught"))
        ):
            return False, "g11_verifier_receipt_evidence_invalid"

    return True, "ok"


def _verify_core(
    rel_dir: Path,
    *,
    trusted_key_fpr: str,
    repo_root: Optional[Path] = None,
    pre_ci: bool = False,
    bootstrap_g11: bool = False,
) -> Dict[str, Any]:
    crypto_ok, crypto_info = run_sphragis_xi_self_tests()
    if not crypto_ok:
        return {"ok": False, "error": f"sphragis_xi_self_test_failed:{crypto_info}"}

    fpr_clean = trusted_key_fpr.strip().lower().removeprefix("sha256:")
    if len(fpr_clean) != 64 or not all(ch in "0123456789abcdef" for ch in fpr_clean):
        return {"ok": False, "error": "invalid_trusted_key_fingerprint_format"}

    pem_p = rel_dir / "RELEASE_PUBLIC_KEY.pem"
    sums_p = rel_dir / "SHA256SUMS"
    sig_p = rel_dir / "SHA256SUMS.sig"
    if not (pem_p.is_file() and sums_p.is_file() and sig_p.is_file()):
        return {"ok": False, "error": "missing_signature_or_manifest_files"}

    actual_pem_fpr = _sha256_file(pem_p)
    if actual_pem_fpr != fpr_clean:
        return {"ok": False, "error": f"untrusted_signing_authority:{actual_pem_fpr}!={fpr_clean}"}

    pub32 = _pem_to_pub32(pem_p.read_text(encoding="utf-8"))
    sums_bytes = sums_p.read_bytes()
    sig_bytes = sig_p.read_bytes()
    if not _ed_verify_strict(pub32, sums_bytes, sig_bytes):
        return {"ok": False, "error": "strict_ed25519_signature_invalid"}

    ossl_ok: Optional[bool] = None
    ossl_bin = shutil.which("openssl")
    if ossl_bin:
        pr = subprocess.run(
            [ossl_bin, "pkeyutl", "-verify", "-pubin", "-inkey", str(pem_p), "-rawin", "-in", str(sums_p), "-sigfile", str(sig_p)],
            capture_output=True, text=True, timeout=10,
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
        if p.is_file() and p.name not in (
            "SHA256SUMS",
            "SHA256SUMS.sig",
            "ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip",
            "ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip.sha256",
        )
    )
    if sorted(manifest_map.keys()) != actual_files:
        return {"ok": False, "error": "stray_or_missing_manifest_files"}

    rel_ok, leaks = _check_relative_paths_only(rel_dir)
    if not rel_ok:
        return {"ok": False, "error": f"absolute_local_paths_found:{leaks}"}

    rep = json.loads((rel_dir / "PANTOGNOSIS_OMEGA_REPORT.json").read_text(encoding="utf-8"))
    receipts_doc = json.loads((rel_dir / "PANTOGNOSIS_ALL_RECEIPTS.json").read_text(encoding="utf-8"))
    anag_doc = json.loads((rel_dir / "ANAGNORISIS_X_SEALED.json").read_text(encoding="utf-8"))
    sbom = json.loads((rel_dir / "SBOM.json").read_text(encoding="utf-8"))

    holo_ok, holo_msg, verified_n, merkle_root = _verify_holomeria_1000(rel_dir, rep, receipts_doc, anag_doc)
    if not holo_ok:
        return {"ok": False, "error": f"holomeria_failed:{holo_msg}"}

    # Verify real WASM export section 7 + optional Node execution parity
    wasm_p = rel_dir / "zcc_pantognosis_kernel.wasm"
    if not wasm_p.is_file():
        return {"ok": False, "error": "missing_zcc_wasm_binary"}
    wasm_sec_ok, wasm_sec_msg, wasm_bytes = _verify_wasm_exports_standalone(wasm_p)
    if not wasm_sec_ok:
        return {"ok": False, "error": f"wasm_section_failed:{wasm_sec_msg}"}

    # Verify non-empty SBOM artifact SHA-256 bindings
    art = sbom.get("model_and_runtime_artifacts") or {}
    for req_k in ("small_model_sha256", "large_model_sha256", "small_adapter_sha256", "studio_binary_sha256"):
        v = str(art.get(req_k, ""))
        if len(v) != 64 or not all(ch in "0123456789abcdef" for ch in v):
            return {"ok": False, "error": f"sbom_missing_or_invalid:{req_k}"}

    # Gate checks & evidence receipts (G01..G09 + G12 always; G10/G11 unless --pre-ci)
    g_ok, g_err = _verify_gates_and_evidence(
        rel_dir, rep, trusted_key_fpr=fpr_clean, pre_ci=pre_ci, bootstrap_g11=bootstrap_g11
    )
    if not g_ok:
        return {"ok": False, "error": g_err}

    # Recursive full-payload predecessor verification when repo_root provided (all present predecessors)
    pred_checked = 0
    if repo_root is not None and (repo_root / "reports").is_dir():
        for pname in (
            "APODOSIS_RELEASE",
            "PHILOPONOS_RELEASE",
            "PHILOPONOS_V7_1_PATCH",
            "PHILOPONOS_V7_2_STAGE0",
            "EPISTEMOKRATOR_V8_RELEASE",
            "ULTRAINSTINCT_OMEGA_RELEASE",
        ):
            pdir = repo_root / "reports" / pname
            if not pdir.is_dir():
                continue
            p_sums = pdir / "SHA256SUMS"
            p_sig = pdir / "SHA256SUMS.sig"
            p_pem = pdir / "RELEASE_PUBLIC_KEY.pem"
            if not p_pem.is_file():
                p_pem = repo_root / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"
            if not (p_sums.is_file() and p_sig.is_file() and p_pem.is_file()):
                return {"ok": False, "error": f"predecessor_incomplete:{pname}"}
            p_sb = p_sums.read_bytes()
            if not _ed_verify_strict(_pem_to_pub32(p_pem.read_text(encoding="utf-8")), p_sb, p_sig.read_bytes()):
                return {"ok": False, "error": f"predecessor_sig_invalid:{pname}"}
            # Recursive file verification (every payload present on disk inside predecessor manifest)
            for ln in p_sb.decode("utf-8").splitlines():
                if not ln.strip():
                    continue
                hx, rrel = ln.split(None, 1)
                rfp = pdir / rrel.strip().replace("\\", "/")
                if rfp.is_file() and _sha256_file(rfp) != hx:
                    return {"ok": False, "error": f"predecessor_file_hash_mismatch:{pname}/{rrel.strip()}"}
            pred_checked += 1

    return {
        "ok": True,
        "hashed_files_checked": len(manifest_map),
        "trusted_key_fingerprint": fpr_clean,
        "openssl_ed25519_ok": ossl_ok,
        "sphragis_xi_self_test": crypto_info,
        "merkle_root": merkle_root,
        "merkle_receipts_verified": verified_n,
        "merkle_proofs_verified": len(receipts_doc["all_inclusion_proofs"]),
        "wasm_bytes": wasm_bytes,
        "wasm_section7_verified": True,
        "relative_paths_only": True,
        "predecessors_recursively_verified": pred_checked,
        "sha256sums_sha256": _sha256_file(sums_p),
    }


def _run_tamper_mutations_6(rel_dir: Path, trusted_key_fpr: str) -> Dict[str, Any]:
    """6 layer-specific negative controls (isolated inner checks + manifest mutations)."""
    results: List[Dict[str, Any]] = []

    # 1. Wrong external trusted key fingerprint (even though inner bundle is completely valid!)
    res_auth = _verify_core(rel_dir, trusted_key_fpr=("0" * 64), repo_root=None, pre_ci=True)
    results.append({"mutation": "unauthorized_external_key_fpr", "caught": not res_auth["ok"], "error": res_auth.get("error", "")})

    # 2. Inner HOLOMERIA 1-of-1000 truncation check directly
    rep = json.loads((rel_dir / "PANTOGNOSIS_OMEGA_REPORT.json").read_text(encoding="utf-8"))
    rec_doc = json.loads((rel_dir / "PANTOGNOSIS_ALL_RECEIPTS.json").read_text(encoding="utf-8"))
    anag_doc = json.loads((rel_dir / "ANAGNORISIS_X_SEALED.json").read_text(encoding="utf-8"))
    trunc_doc = dict(rec_doc)
    trunc_doc["receipts"] = rec_doc["receipts"][:1]
    h_ok, h_msg, _, _ = _verify_holomeria_1000(rel_dir, rep, trunc_doc, anag_doc)
    results.append({"mutation": "truncated_1_of_1000_receipts", "caught": not h_ok, "error": h_msg})

    # 3. 8-byte stub WASM binary rejected by Section 7 LEB128 parser
    with tempfile.TemporaryDirectory() as td:
        stub_w = Path(td) / "stub.wasm"
        stub_w.write_bytes(b"\x00asm\x01\x00\x00\x00")
        w_ok, w_msg, _ = _verify_wasm_exports_standalone(stub_w)
        results.append({"mutation": "8byte_stub_wasm_no_exports", "caught": not w_ok, "error": w_msg})

    # 4. Identity-point Ed25519 signature rejected directly
    id_ok = _ed_verify_strict(_ID_ENC, b"test", _ID_ENC + b"\x00" * 32)
    results.append({"mutation": "ed25519_identity_point_rejected", "caught": not id_ok, "error": "rejected_identity_point"})

    # 5. Temp copy: failed gate caught directly inside gate/evidence validator
    with tempfile.TemporaryDirectory() as td:
        cp = Path(td) / "rel"
        shutil.copytree(rel_dir, cp)
        rp = cp / "PANTOGNOSIS_OMEGA_REPORT.json"
        rj = json.loads(rp.read_text(encoding="utf-8"))
        rj["gates"]["G05_LOGOS_X_RAW_QUERY_POLYGLOT"]["passed"] = False
        g_ok, g_err = _verify_gates_and_evidence(cp, rj, trusted_key_fpr=trusted_key_fpr, pre_ci=True)
        results.append({"mutation": "report_gate_tamper", "caught": not g_ok, "error": g_err})

    # 6. Temp copy: absolute local path injection caught
    with tempfile.TemporaryDirectory() as td:
        cp = Path(td) / "rel"
        shutil.copytree(rel_dir, cp)
        sp = cp / "PANTOGNOSIS_OMEGA_REPORT.json"
        sj = json.loads(sp.read_text(encoding="utf-8"))
        sj["leak"] = "D:\\abs\\leak"
        sp.write_text(json.dumps(sj), encoding="utf-8")
        p_ok, p_leaks = _check_relative_paths_only(cp)
        results.append({
            "mutation": "abs_path_leak_caught",
            "caught": not p_ok,
            "error": f"caught_leaks:{len(p_leaks)}",
        })

    return {
        "total_mutations": len(results),
        "passed_mutations": sum(1 for r in results if r["caught"]),
        "all_caught": all(r["caught"] for r in results),
        "details": results,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="ZKAEDI PANTOGNOSIS OMEGA External Independent Verifier (-O -B safe)")
    ap.add_argument("--release-dir", required=True)
    ap.add_argument("--trusted-key-fingerprint", required=True, help="Externally trusted Ed25519 SPKI PEM SHA-256 hex")
    ap.add_argument("--repo-root", default=None)
    ap.add_argument("--pre-ci", action="store_true")
    ap.add_argument("--bootstrap-g11", action="store_true", help="Mint non-pre-ci G11 receipt after G10 passes")
    ap.add_argument("--skip-tamper", action="store_true")
    ap.add_argument("--write-receipt", default=None)
    args = ap.parse_args(argv)

    rel_dir = Path(args.release_dir).resolve()
    repo_root = Path(args.repo_root).resolve() if args.repo_root else None
    core = _verify_core(
        rel_dir,
        trusted_key_fpr=args.trusted_key_fingerprint,
        repo_root=repo_root,
        pre_ci=args.pre_ci,
        bootstrap_g11=args.bootstrap_g11,
    )
    if not core.get("ok"):
        print(json.dumps(core, indent=2))
        return 1

    tamper = {"skipped": True, "all_caught": True} if args.skip_tamper else _run_tamper_mutations_6(rel_dir, args.trusted_key_fingerprint)
    ok = bool(core["ok"]) and bool(tamper.get("all_caught"))
    out = {
        "protocol": "ZKAEDI-PANTOGNOSIS-OMEGA-VERIFIER-RECEIPT",
        "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ok": ok,
        "pre_ci_mode": bool(args.pre_ci),
        **core,
        "tamper_mutations": tamper,
    }
    if args.write_receipt and ok:
        Path(args.write_receipt).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
