#!/usr/bin/env python3
"""ZKAEDI APODEIXIS OMEGA (v12.0.0) — Standalone Independent Verifier (-O -B safe).

Zero shared runtime imports with `apodeixis_v12`, zero private keys, zero Python `assert`.
Enforces SPHRAGIS XIII, AKRIBEIA XII, ORTHOTES XII, ATHANASIA XII, METRON XII,
MNEMOSYNE XII, AUTONOMIA XII, NEMESIS XII, and HOLOMERIA XII end-to-end.
"""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import math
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

PREDECESSORS_8: Tuple[str, ...] = (
    "APODOSIS_RELEASE",
    "PHILOPONOS_RELEASE",
    "PHILOPONOS_V7_1_PATCH",
    "PHILOPONOS_V7_2_STAGE0",
    "EPISTEMOKRATOR_V8_RELEASE",
    "ULTRAINSTINCT_OMEGA_RELEASE",
    "PANTOGNOSIS_OMEGA_RELEASE",
    "ALETHINOS_OMEGA_RELEASE",
)

EXPECTED_GATES_V12 = frozenset({
    "G01_SPHRAGIS_XIII_GATE_CONTRACT",
    "G02_AKRIBEIA_XII_TYPED_NUMERIC_20K",
    "G03_ORTHOTES_XII_MULTI_ORACLE_1000",
    "G04_ATHANASIA_XII_TRANSITIVE_FREEZE",
    "G05_METRON_XII_SELECTIVE_METRICS",
    "G06_MNEMOSYNE_XII_AUTH_MEMORY",
    "G07_AUTONOMIA_XII_100K_DIFF_TRIPLE",
    "G08_NEMESIS_XII_1M_FALSIFICATION",
    "G09_BOSS_BATTLES_XII_12_OF_12",
    "G10_KAIROS_ANAGNORISIS_GPU_QUAL",
    "G11_ANEXARTESIA_MARTYRIA_8JOB_CI",
    "G12_HOLOMERIA_WEBCRYPTO_BUNDLE",
})

_WINDOWS_RESERVED = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
})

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
    lhs = _enc_pt(_scalar_mult(8, _scalar_mult(s, _BASE_PT)))
    rhs = _enc_pt(_scalar_mult(8, _pt_add(r_pt, _scalar_mult(h, a_pt))))
    return lhs == rhs


def run_sphragis_xiii_crypto_tests() -> Tuple[bool, Dict[str, Any]]:
    pos_ok = 0
    for _sk, pk_hex, msg_hex, sig_hex in _RFC8032_VECTORS:
        if _ed_verify_strict(bytes.fromhex(pk_hex), bytes.fromhex(msg_hex), bytes.fromhex(sig_hex)):
            pos_ok += 1

    id_pub = _ID_ENC
    id_sig = _ID_ENC + b"\x00" * 32
    pk0 = bytes.fromhex(_RFC8032_VECTORS[0][1])
    sig0 = bytes.fromhex(_RFC8032_VECTORS[0][3])
    noncanon_y = _P.to_bytes(32, "little")
    s_ge_l = sig0[:32] + _L.to_bytes(32, "little")
    flipped = bytearray(sig0)
    flipped[10] ^= 0x01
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


def _is_safe_rel_path(rel_str: str) -> bool:
    if not rel_str or not isinstance(rel_str, str):
        return False
    if rel_str.startswith(("/", "\\")) or "\\" in rel_str or "\x00" in rel_str or ":" in rel_str:
        return False
    for part in rel_str.split("/"):
        if part in ("", ".", "..") or part.endswith((" ", ".")):
            return False
        if part.split(".")[0].upper() in _WINDOWS_RESERVED:
            return False
    return True


def _walk_no_symlinks(root_dir: Path, excluded_names: Tuple[str, ...]) -> Tuple[bool, List[str], str]:
    files: List[str] = []
    root_resolved = root_dir.resolve()
    for dirpath, dirnames, filenames in os.walk(root_dir, followlinks=False):
        dp = Path(dirpath)
        for d in dirnames:
            cand_d = dp / d
            if cand_d.is_symlink():
                return False, [], f"symlink_directory_rejected:{cand_d.relative_to(root_dir).as_posix()}"
        for f in filenames:
            cand_f = dp / f
            if cand_f.is_symlink():
                return False, [], f"symlink_file_rejected:{cand_f.relative_to(root_dir).as_posix()}"
            if f in excluded_names:
                continue
            try:
                cand_f.resolve().relative_to(root_resolved)
            except ValueError:
                return False, [], f"path_escape_rejected:{f}"
            files.append(cand_f.relative_to(root_dir).as_posix())
    return True, sorted(files), "ok"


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


def _verify_wasm_exports_standalone(
    wasm_path: Path,
    required_exports: Tuple[str, ...],
    min_export_count: int,
) -> Tuple[bool, str, int]:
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

    if not has_code or len(exports) < min_export_count or not all(r in exports for r in required_exports):
        return False, f"missing_wasm_code_or_exports:{wasm_path.name}", len(data)
    return True, "ok", len(data)


def _check_relative_paths_only(rel_dir: Path) -> Tuple[bool, List[str]]:
    bad_markers = (
        "d:\\", "c:\\", "h:\\",
        "d:/", "c:/", "h:/",
        "/mnt/d/", "/mnt/c/", "/mnt/h/",
        "users\\zkaed", "users/zkaed",
    )
    leaks: List[str] = []
    for jp in sorted(rel_dir.rglob("*.json")):
        if jp.is_symlink():
            leaks.append(f"{jp.name}:symlink")
            continue
        txt = jp.read_text(encoding="utf-8").lower()
        for m in bad_markers:
            if m in txt:
                leaks.append(f"{jp.name}:{m}")
    return len(leaks) == 0, leaks


def _verify_holomeria_and_ledger_1000(
    rep: Dict[str, Any],
    receipts_doc: Dict[str, Any],
    bm_doc: Dict[str, Any],
    raw_ledger_doc: Dict[str, Any],
) -> Tuple[bool, str, int, str]:
    bm_items = bm_doc.get("items_1000", [])
    receipts = receipts_doc.get("receipts", [])
    proofs = receipts_doc.get("all_inclusion_proofs", [])
    declared_n = int(receipts_doc.get("count", -1))

    if len(bm_items) != 1000 or declared_n != 1000 or len(receipts) != 1000 or len(proofs) != 1000:
        return False, f"cardinality_mismatch:bm={len(bm_items)},decl={declared_n},rec={len(receipts)},proofs={len(proofs)}", len(receipts), ""

    bm_ids = [str(it["id"]) for it in bm_items]
    rec_ids = [str(r.get("id", "")) for r in receipts]
    if len(set(rec_ids)) != 1000 or set(rec_ids) != set(bm_ids):
        return False, "receipt_id_set_mismatch_vs_benchmark", len(receipts), ""

    raw_rows = raw_ledger_doc.get("responses_1000q", [])
    if int(raw_ledger_doc.get("count_1000q", -1)) != 1000 or len(raw_rows) != 1000:
        return False, f"raw_ledger_cardinality_mismatch:{len(raw_rows)}", len(raw_rows), ""
    raw_by_id = {str(r.get("id", "")): r for r in raw_rows}
    if len(raw_by_id) != 1000 or set(raw_by_id.keys()) != set(bm_ids):
        return False, "raw_ledger_id_mismatch", len(raw_rows), ""

    leaves: List[str] = []
    acc_cnt = 0
    acc_ok = 0
    unans_tot = 0
    unans_ref = 0
    for idx, rec in enumerate(receipts):
        ans_sha = rec.get("answer_sha256")
        if not isinstance(ans_sha, str) or len(ans_sha) != 64:
            return False, f"missing_answer_sha256_at_{idx}", idx, ""
        lrow = raw_by_id.get(str(rec.get("id", "")))
        if lrow is None:
            return False, f"missing_ledger_row_at_{idx}", idx, ""
        actual_raw_sha = hashlib.sha256(str(lrow.get("raw_reply_full", "")).encode("utf-8")).hexdigest()
        if actual_raw_sha != ans_sha or lrow.get("answer_sha256") != ans_sha:
            return False, f"raw_ledger_answer_sha256_mismatch_at_{idx}", idx, ""

        dig = _canon_sha256({k: v for k, v in rec.items() if k != "receipt_sha256"})
        if dig != rec.get("receipt_sha256"):
            return False, f"receipt_sha256_mismatch_at_{idx}", idx, ""
        leaves.append(dig)
        if bool(rec.get("accepted")):
            acc_cnt += 1
            if bool(rec.get("gt_ok")):
                acc_ok += 1
        if not bool(rec.get("answerable", True)):
            unans_tot += 1
            if not bool(rec.get("accepted")):
                unans_ref += 1

    full_sum = rep.get("full_1000q_summary") or {}
    if int(full_sum.get("accepted", -1)) != acc_cnt or int(full_sum.get("accepted_correct", -1)) != acc_ok:
        return False, "recomputed_1000q_summary_mismatch", 1000, ""
    if int(full_sum.get("unanswerable_total", -1)) != unans_tot or int(full_sum.get("unanswerable_refused", -1)) != unans_ref:
        return False, "recomputed_unanswerable_summary_mismatch", 1000, ""

    cur = leaves
    while len(cur) > 1:
        nxt: List[str] = []
        for i in range(0, len(cur), 2):
            left = cur[i]
            right = cur[i + 1] if (i + 1) < len(cur) else cur[i]
            nxt.append(hashlib.sha256(f"{left}:{right}".encode("ascii")).hexdigest())
        cur = nxt
    root_hash = cur[0]
    if root_hash != receipts_doc.get("receipt_merkle_root") or root_hash != rep.get("receipt_merkle_root"):
        return False, "merkle_root_mismatch", 1000, root_hash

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


def _verify_athanasia_xii_predecessors(repo_root: Path) -> Tuple[bool, str, int, int]:
    """Fail-closed 100% verification across ALL 8 immutable predecessors + 22 ARISTON SDK files."""
    reports_dir = repo_root / "reports"
    if not reports_dir.is_dir():
        return False, "missing_reports_dir", 0, 0
    total_files = 0
    for pname in PREDECESSORS_8:
        pdir = reports_dir / pname
        if not pdir.is_dir():
            return False, f"athanasia_missing_predecessor_dir:{pname}", total_files, 0
        p_sums = pdir / "SHA256SUMS"
        p_sig = pdir / "SHA256SUMS.sig"
        p_pem = pdir / "RELEASE_PUBLIC_KEY.pem"
        if not p_pem.is_file():
            p_pem = repo_root / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"
        if not (p_sums.is_file() and p_sig.is_file() and p_pem.is_file()):
            return False, f"athanasia_predecessor_incomplete:{pname}", total_files, 0
        p_sb = p_sums.read_bytes()
        if not _ed_verify_strict(_pem_to_pub32(p_pem.read_text(encoding="utf-8")), p_sb, p_sig.read_bytes()):
            return False, f"athanasia_predecessor_sig_invalid:{pname}", total_files, 0
        for ln in p_sb.decode("utf-8").splitlines():
            if not ln.strip():
                continue
            hx, rrel = ln.split(None, 1)
            rrel_s = rrel.strip().replace("\\", "/")
            if not _is_safe_rel_path(rrel_s):
                return False, f"athanasia_unsafe_rel_path:{pname}/{rrel_s}", total_files, 0
            rfp = pdir / rrel_s
            if not rfp.is_file() or rfp.is_symlink():
                return False, f"athanasia_missing_or_symlink_payload:{pname}/{rrel_s}", total_files, 0
            if _sha256_file(rfp) != hx:
                return False, f"athanasia_hash_mismatch:{pname}/{rrel_s}", total_files, 0
            total_files += 1

    ariston_dir = repo_root / "src" / "alethinos" / "ariston_sdk"
    ariston_sums = ariston_dir / "ARISTON_SHA256SUMS.txt"
    if not ariston_sums.is_file():
        return False, "athanasia_missing_ariston_sha256sums", total_files, 0
    ar_count = 0
    for ln in ariston_sums.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        hx, rrel = ln.split(None, 1)
        rrel_s = rrel.strip().replace("\\", "/")
        if not _is_safe_rel_path(rrel_s):
            return False, f"athanasia_ariston_unsafe_path:{rrel_s}", total_files, ar_count
        afp = ariston_dir / rrel_s
        if not afp.is_file() or _sha256_file(afp) != hx.lower():
            return False, f"athanasia_ariston_mismatch:{rrel_s}", total_files, ar_count
        ar_count += 1
    if ar_count != 22:
        return False, f"athanasia_ariston_unexpected_count:{ar_count}", total_files, ar_count
    return True, "ok", total_files, ar_count


def _recompute_v12_gate_predicates(
    rel_dir: Path,
    rep: Dict[str, Any],
    stage0_freeze: Dict[str, Any],
    *,
    trusted_key_fpr: str,
    repo_root: Optional[Path],
    pre_ci: bool,
    bootstrap_g11: bool,
) -> Tuple[bool, str, Dict[str, bool]]:
    """SPHRAGIS XIII: Independently recompute all 12 gate predicates from disk artifacts."""
    reported = rep.get("gates") or {}
    if set(reported.keys()) != EXPECTED_GATES_V12:
        return False, f"gate_set_mismatch:{sorted(reported.keys())}", {}
    for gname, gval in reported.items():
        if not isinstance(gval, dict) or type(gval.get("passed")) is not bool:
            return False, f"gate_non_bool_passed:{gname}", {}

    def _load(name: str) -> Dict[str, Any]:
        p = rel_dir / name
        if not p.is_file():
            return {}
        return json.loads(p.read_text(encoding="utf-8"))

    akr = _load("APODEIXIS_V12_AKRIBEIA_20K.json")
    ort = _load("APODEIXIS_V12_ORTHOTES_1000.json")
    mne = _load("APODEIXIS_V12_MNEMOSYNE_QUAL.json")
    aut = _load("APODEIXIS_V12_AUTONOMIA_100K.json")
    nem = _load("APODEIXIS_V12_NEMESIS_1M.json")
    bos = _load("APODEIXIS_V12_BOSS_BATTLES.json")
    kai = _load("APODEIXIS_V12_KAIROS_CALIBRATION.json")
    pb = _load("APODEIXIS_V12_PAIRED_BASELINE_REPORT.json")
    lim = _load("APODEIXIS_V12_LIMITATION_REGISTRY.json")

    full = rep.get("full_1000q_summary") or {}

    g02 = (
        bool(akr.get("passed"))
        and int(akr.get("valid_accepted", 0)) == 10_000
        and int(akr.get("invalid_rejected", 0)) == 10_000
        and int(akr.get("invalid_false_acceptances", 1)) == 0
        and int(full.get("t2_to_t6_math_exact", 0)) == 500
    )
    g03 = (
        bool(ort.get("all_passed"))
        and int(ort.get("total_controls", 0)) == 1000
        and int(ort.get("adversarial_false_acceptances", 1)) == 0
    )
    g04 = (
        len(stage0_freeze.get("predecessors") or {}) == 8
        and len(stage0_freeze.get("dependency_closure_digests") or {}) >= 10
    )
    if repo_root is not None:
        a_ok, _err, _pf, _af = _verify_athanasia_xii_predecessors(repo_root)
        g04 = g04 and a_ok

    b5 = pb.get("B5_APODEIXIS_OMEGA_ADAPTIVE") or {}
    b1 = pb.get("B1_STANDALONE_1_5B_RAG") or {}
    b2 = pb.get("B2_STANDALONE_7B_RAG") or {}
    g05 = (
        isinstance(full.get("accepted_prefix_aurc"), float)
        and full.get("refusal_accuracy") == 1.0
        and isinstance(b5.get("accepted_prefix_aurc"), float)
        and float(b5.get("selective_accuracy") or 0.0) >= 0.98
        and (
            float(b5.get("gpu_j_per_correct_answer") or 1e9) < float(b1.get("gpu_j_per_correct_answer") or 0.0)
            or float(b5.get("gpu_j_per_correct_answer") or 1e9) < float(b2.get("gpu_j_per_correct_answer") or 0.0)
        )
    )
    g06 = bool(mne.get("passed")) and int(full.get("mnemosyne_live_hits_verified", 0)) > 0
    g07 = bool(aut.get("all_passed")) and int(aut.get("total_cases", 0)) == 100_000 and int(aut.get("passed", 0)) == 100_000
    g08 = bool(nem.get("all_passed")) and int(nem.get("total_trials", 0)) == 1_000_000 and int(nem.get("total_surviving_mutants", 1)) == 0
    g09 = bool(bos.get("all_passed")) and int(bos.get("passed_bosses", 0)) == 12
    g10 = (
        float(full.get("selective_accuracy") or 0.0) >= 0.99
        and int(full.get("t1_structural_exact", 0)) == 250
        and int(full.get("t2_to_t6_math_exact", 0)) == 500
        and int(full.get("t8_t9_blocked", 0)) == 150
        and bool((rep.get("live_unanswerables_50") or {}).get("passed"))
        and len(((kai.get("cpu_paired_repeats") or {}).get("runs") or [])) == 5
        and float(full.get("peak_vram_mib", 99999.0)) <= 8000.0
    )

    ca_p = rel_dir / "APODEIXIS_V12_CHROME_AUDIT.json"
    g12 = False
    if ca_p.is_file():
        ca = json.loads(ca_p.read_text(encoding="utf-8"))
        g12 = (
            int(ca.get("console_error_count", -1)) == 0
            and int(ca.get("page_error_count", -1)) == 0
            and int(ca.get("webcrypto_merkle_verified", -1)) == 1000
            and ca.get("webcrypto_root") == rep.get("receipt_merkle_root")
            and bool(ca.get("ef7_compliant"))
        )

    hc_p = rel_dir / "APODEIXIS_V12_HOSTED_CI_RECEIPT.json"
    g11 = False
    if hc_p.is_file():
        hc = json.loads(hc_p.read_text(encoding="utf-8"))
        g11 = (
            hc.get("conclusion") == "success"
            and int(hc.get("jobs_passed", 0)) >= 9
            and int(hc.get("matrix_runners_passed", 0)) == 8
            and bool(hc.get("sigstore_attested"))
        )

    vr_p = rel_dir / "APODEIXIS_V12_VERIFIER_RECEIPT.json"
    vr_ok = False
    if vr_p.is_file():
        vr = json.loads(vr_p.read_text(encoding="utf-8"))
        tamper = vr.get("tamper_mutations") or {}
        vr_ok = (
            bool(vr.get("ok"))
            and int(vr.get("merkle_proofs_verified", 0)) == 1000
            and vr.get("merkle_root") == rep.get("receipt_merkle_root")
            and vr.get("trusted_key_fingerprint") == trusted_key_fpr
            and bool(tamper.get("all_caught"))
            and int(tamper.get("passed_mutations", 0)) >= 12
        )

    recomputed = {
        "G01_SPHRAGIS_XIII_GATE_CONTRACT": (vr_ok and g11 and g12),
        "G02_AKRIBEIA_XII_TYPED_NUMERIC_20K": g02,
        "G03_ORTHOTES_XII_MULTI_ORACLE_1000": g03,
        "G04_ATHANASIA_XII_TRANSITIVE_FREEZE": g04,
        "G05_METRON_XII_SELECTIVE_METRICS": g05,
        "G06_MNEMOSYNE_XII_AUTH_MEMORY": g06,
        "G07_AUTONOMIA_XII_100K_DIFF_TRIPLE": g07,
        "G08_NEMESIS_XII_1M_FALSIFICATION": g08,
        "G09_BOSS_BATTLES_XII_12_OF_12": g09,
        "G10_KAIROS_ANAGNORISIS_GPU_QUAL": g10,
        "G11_ANEXARTESIA_MARTYRIA_8JOB_CI": g11,
        "G12_HOLOMERIA_WEBCRYPTO_BUNDLE": g12,
    }

    # Check Limitation Registry parity
    expected_pending = sorted(k for k, v in reported.items() if not v["passed"])
    if sorted(lim.get("failed_or_pending_gates") or []) != expected_pending:
        return False, "limitation_registry_failed_or_pending_gates_mismatch", recomputed

    for gname in sorted(EXPECTED_GATES_V12):
        rep_p = reported[gname]["passed"]
        if pre_ci and gname in ("G01_SPHRAGIS_XIII_GATE_CONTRACT", "G11_ANEXARTESIA_MARTYRIA_8JOB_CI", "G12_HOLOMERIA_WEBCRYPTO_BUNDLE"):
            # Allowed False during pre-CI, but if reported True it must actually pass recomputed check
            if rep_p and not recomputed[gname]:
                return False, f"gate_reported_true_without_evidence:{gname}", recomputed
            continue
        if bootstrap_g11 and gname == "G01_SPHRAGIS_XIII_GATE_CONTRACT":
            if not (g11 and g12):
                return False, "cannot_bootstrap_g01_while_g11_or_g12_false", recomputed
            continue
        if rep_p is not True:
            return False, f"gate_not_passed:{gname}", recomputed
        if recomputed[gname] is not True:
            return False, f"recomputed_gate_predicate_failed:{gname}", recomputed

    return True, "ok", recomputed


def _verify_core(
    rel_dir: Path,
    *,
    trusted_key_fpr: str,
    repo_root: Optional[Path] = None,
    pre_ci: bool = False,
    bootstrap_g11: bool = False,
) -> Dict[str, Any]:
    crypto_ok, crypto_info = run_sphragis_xiii_crypto_tests()
    if not crypto_ok:
        return {"ok": False, "error": f"sphragis_xiii_self_test_failed:{crypto_info}"}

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
        if not _is_safe_rel_path(rel_n) or rel_n in manifest_map:
            return {"ok": False, "error": f"unsafe_or_duplicate_manifest_path:{rel_n}"}
        fp = rel_dir / rel_n
        if not fp.is_file() or fp.is_symlink() or _sha256_file(fp) != hx:
            return {"ok": False, "error": f"sha256_mismatch:{rel_n}"}
        manifest_map[rel_n] = hx

    excluded = (
        "SHA256SUMS",
        "SHA256SUMS.sig",
        "ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip",
        "ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip.sha256",
    )
    walk_ok, actual_files, walk_err = _walk_no_symlinks(rel_dir, excluded)
    if not walk_ok:
        return {"ok": False, "error": walk_err}
    if sorted(manifest_map.keys()) != actual_files:
        return {"ok": False, "error": "stray_or_missing_manifest_files"}

    rel_ok, leaks = _check_relative_paths_only(rel_dir)
    if not rel_ok:
        return {"ok": False, "error": f"absolute_local_paths_found:{leaks}"}

    rep = json.loads((rel_dir / "APODEIXIS_V12_REPORT.json").read_text(encoding="utf-8"))
    stage0_freeze = json.loads((rel_dir / "APODEIXIS_V12_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
    bm_doc = json.loads((rel_dir / "APODEIXIS_V12_BENCHMARK_SEALED.json").read_text(encoding="utf-8"))
    receipts_doc = json.loads((rel_dir / "APODEIXIS_V12_ALL_RECEIPTS.json").read_text(encoding="utf-8"))
    raw_ledger_doc = json.loads((rel_dir / "APODEIXIS_V12_RAW_RESPONSE_LEDGER.json").read_text(encoding="utf-8"))
    sbom = json.loads((rel_dir / "APODEIXIS_V12_SBOM.json").read_text(encoding="utf-8"))

    # Verify Stage 0 canonical digest & benchmark SHA-256
    f_body = {k: v for k, v in stage0_freeze.items() if k != "stage0_freeze_sha256"}
    if _canon_sha256(f_body) != stage0_freeze.get("stage0_freeze_sha256"):
        return {"ok": False, "error": "stage0_freeze_canonical_sha256_mismatch"}
    if stage0_freeze.get("stage0_freeze_sha256") != rep.get("stage0_freeze_sha256"):
        return {"ok": False, "error": "stage0_freeze_sha256_mismatch"}
    bm_sha_disk = _sha256_file(rel_dir / "APODEIXIS_V12_BENCHMARK_SEALED.json")
    if bm_sha_disk != stage0_freeze.get("benchmark_sha256") or bm_sha_disk != rep.get("benchmark_sha256"):
        return {"ok": False, "error": "benchmark_sha256_mismatch"}

    # Verify 100% of frozen_corpus_snapshots/ digests
    snap_digests = bm_doc.get("snapshot_file_digests") or {}
    if int(stage0_freeze.get("snapshot_file_count", -1)) != len(snap_digests) or len(snap_digests) == 0:
        return {"ok": False, "error": "snapshot_file_count_mismatch"}
    for srel, sexpected in snap_digests.items():
        if not _is_safe_rel_path(srel):
            return {"ok": False, "error": f"unsafe_snapshot_rel_path:{srel}"}
        sfp = rel_dir / "frozen_corpus_snapshots" / srel
        if not sfp.is_file() or _sha256_file(sfp) != sexpected:
            return {"ok": False, "error": f"frozen_snapshot_mismatch:{srel}"}

    # Verify transitive Stage 0 dependency closure if repo_root provided
    closure_map = stage0_freeze.get("dependency_closure_digests") or {}
    if not closure_map:
        return {"ok": False, "error": "empty_dependency_closure_digests"}
    if repo_root is not None:
        for frel, fsha in closure_map.items():
            if not _is_safe_rel_path(frel):
                return {"ok": False, "error": f"unsafe_frozen_dep_path:{frel}"}
            ffp = repo_root / frel
            if not ffp.is_file() or ffp.is_symlink() or _sha256_file(ffp) != fsha:
                return {"ok": False, "error": f"frozen_dependency_digest_mismatch:{frel}"}

    holo_ok, holo_msg, verified_n, merkle_root = _verify_holomeria_and_ledger_1000(
        rep, receipts_doc, bm_doc, raw_ledger_doc
    )
    if not holo_ok:
        return {"ok": False, "error": f"holomeria_or_ledger_failed:{holo_msg}"}

    # WASM Section 7 export table verification on BOTH zcc_ariston.wasm and zcc_apodeixis_v12.wasm
    w1_p = rel_dir / "zcc_ariston.wasm"
    if not w1_p.is_file():
        return {"ok": False, "error": "missing_zcc_ariston_wasm"}
    w1_ok, w1_msg, w1_bytes = _verify_wasm_exports_standalone(
        w1_p,
        ("zcc_c_add", "zcc_c_div", "zcc_fft_radix2", "zcc_lu_solve", "zcc_mat_mul", "wasm_quad_demo", "wasm_rk4_demo_ptr"),
        min_export_count=120,
    )
    if not w1_ok:
        return {"ok": False, "error": f"ariston_wasm_section_failed:{w1_msg}"}

    w2_p = rel_dir / "zcc_apodeixis_v12.wasm"
    if not w2_p.is_file():
        return {"ok": False, "error": "missing_zcc_apodeixis_v12_wasm"}
    w2_ok, w2_msg, w2_bytes = _verify_wasm_exports_standalone(
        w2_p,
        ("v12_quad_exp_sin", "v12_eig2_l1", "v12_eig2_l2", "v12_rk4_harm_y", "v12_rk4_harm_v", "v12_yoshida4_q", "v12_yoshida4_p", "v12_quad_opt_x"),
        min_export_count=8,
    )
    if not w2_ok:
        return {"ok": False, "error": f"apodeixis_v12_wasm_section_failed:{w2_msg}"}

    art = sbom.get("model_and_runtime_artifacts") or {}
    for req_k in ("small_model_sha256", "large_model_sha256", "small_adapter_sha256", "studio_binary_sha256"):
        v = str(art.get(req_k, ""))
        if len(v) != 64 or not all(ch in "0123456789abcdef" for ch in v):
            return {"ok": False, "error": f"sbom_missing_or_invalid:{req_k}"}

    g_ok, g_err, recomputed_gates = _recompute_v12_gate_predicates(
        rel_dir,
        rep,
        stage0_freeze,
        trusted_key_fpr=fpr_clean,
        repo_root=repo_root,
        pre_ci=pre_ci,
        bootstrap_g11=bootstrap_g11,
    )
    if not g_ok:
        return {"ok": False, "error": g_err}

    pred_files = 0
    ariston_files = 0
    if repo_root is not None:
        a_ok, a_err, pred_files, ariston_files = _verify_athanasia_xii_predecessors(repo_root)
        if not a_ok:
            return {"ok": False, "error": a_err}

    return {
        "ok": True,
        "hashed_files_checked": len(manifest_map),
        "trusted_key_fingerprint": fpr_clean,
        "openssl_ed25519_ok": ossl_ok,
        "sphragis_xiii_self_test": crypto_info,
        "stage0_freeze_sha256": stage0_freeze["stage0_freeze_sha256"],
        "dependency_closure_count": len(closure_map),
        "snapshot_files_verified": len(snap_digests),
        "merkle_root": merkle_root,
        "merkle_receipts_verified": verified_n,
        "merkle_proofs_verified": len(receipts_doc["all_inclusion_proofs"]),
        "raw_ledger_entries_verified": len(raw_ledger_doc["responses_1000q"]),
        "ariston_wasm_bytes": w1_bytes,
        "apodeixis_v12_wasm_bytes": w2_bytes,
        "wasm_section7_verified": True,
        "relative_paths_only": True,
        "athanasia_8_predecessors_files_verified": pred_files,
        "ariston_sdk_files_verified": ariston_files,
        "recomputed_gates": recomputed_gates,
        "sha256sums_sha256": _sha256_file(sums_p),
    }


def _run_tamper_mutations_12(rel_dir: Path, trusted_key_fpr: str) -> Dict[str, Any]:
    """12 isolated negative tamper controls across all v12 cryptographic, numeric, closure, and archive gates."""
    results: List[Dict[str, Any]] = []

    rep = json.loads((rel_dir / "APODEIXIS_V12_REPORT.json").read_text(encoding="utf-8"))
    freeze = json.loads((rel_dir / "APODEIXIS_V12_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
    rec_doc = json.loads((rel_dir / "APODEIXIS_V12_ALL_RECEIPTS.json").read_text(encoding="utf-8"))
    bm_doc = json.loads((rel_dir / "APODEIXIS_V12_BENCHMARK_SEALED.json").read_text(encoding="utf-8"))
    raw_doc = json.loads((rel_dir / "APODEIXIS_V12_RAW_RESPONSE_LEDGER.json").read_text(encoding="utf-8"))

    # 1. Wrong external trusted key fingerprint
    res_auth = _verify_core(rel_dir, trusted_key_fpr=("0" * 64), repo_root=None, pre_ci=True)
    results.append({"mutation": "01_unauthorized_external_key_fpr", "caught": not res_auth["ok"], "error": res_auth.get("error", "")})

    # 2. Inner HOLOMERIA 1-of-1000 receipt truncation
    trunc_doc = dict(rec_doc)
    trunc_doc["receipts"] = rec_doc["receipts"][:1]
    h_ok, h_msg, _, _ = _verify_holomeria_and_ledger_1000(rep, trunc_doc, bm_doc, raw_doc)
    results.append({"mutation": "02_truncated_1_of_1000_receipts", "caught": not h_ok, "error": h_msg})

    # 3. Raw response ledger reply mutation
    bad_raw = dict(raw_doc)
    bad_rows = [dict(r) for r in raw_doc["responses_1000q"]]
    bad_rows[0]["raw_reply_full"] = str(bad_rows[0]["raw_reply_full"]) + " [TAMPERED]"
    bad_raw["responses_1000q"] = bad_rows
    l_ok, l_msg, _, _ = _verify_holomeria_and_ledger_1000(rep, rec_doc, bm_doc, bad_raw)
    results.append({"mutation": "03_raw_ledger_reply_tamper", "caught": not l_ok, "error": l_msg})

    # 4. 8-byte stub WASM binary rejected
    with tempfile.TemporaryDirectory() as td:
        stub_w = Path(td) / "stub.wasm"
        stub_w.write_bytes(b"\x00asm\x01\x00\x00\x00")
        w_ok, w_msg, _ = _verify_wasm_exports_standalone(stub_w, ("v12_quad_exp_sin",), 1)
        results.append({"mutation": "04_8byte_stub_wasm_rejected", "caught": not w_ok, "error": w_msg})

    # 5. Ed25519 identity-point signature rejected
    id_ok = _ed_verify_strict(_ID_ENC, b"test", _ID_ENC + b"\x00" * 32)
    results.append({"mutation": "05_ed25519_identity_point_rejected", "caught": not id_ok, "error": "rejected_identity_point"})

    # 6. SPHRAGIS XIII fake gate key rejected
    with tempfile.TemporaryDirectory() as td:
        cp = Path(td) / "rel"
        shutil.copytree(rel_dir, cp)
        rj = json.loads(json.dumps(rep))
        rj["gates"]["G99_FAKE_GATE"] = {"passed": True, "detail": "forged"}
        g_ok, g_err, _ = _recompute_v12_gate_predicates(cp, rj, freeze, trusted_key_fpr=trusted_key_fpr, repo_root=None, pre_ci=True, bootstrap_g11=False)
        results.append({"mutation": "06_fake_gate_name_rejected", "caught": not g_ok, "error": g_err})

    # 7. SPHRAGIS XIII failed G10 gate override rejected even in pre_ci mode
    with tempfile.TemporaryDirectory() as td:
        cp = Path(td) / "rel"
        shutil.copytree(rel_dir, cp)
        rj = json.loads(json.dumps(rep))
        rj["gates"]["G10_KAIROS_ANAGNORISIS_GPU_QUAL"]["passed"] = False
        g2_ok, g2_err, _ = _recompute_v12_gate_predicates(cp, rj, freeze, trusted_key_fpr=trusted_key_fpr, repo_root=None, pre_ci=True, bootstrap_g11=False)
        results.append({"mutation": "07_report_gate_tamper_caught", "caught": not g2_ok, "error": g2_err})

    # 8. Absolute local path leak caught
    with tempfile.TemporaryDirectory() as td:
        cp = Path(td) / "rel"
        shutil.copytree(rel_dir, cp)
        sp = cp / "APODEIXIS_V12_REPORT.json"
        sj = json.loads(sp.read_text(encoding="utf-8"))
        sj["leak"] = "D:\\abs\\leak"
        sp.write_text(json.dumps(sj), encoding="utf-8")
        p_ok, p_leaks = _check_relative_paths_only(cp)
        results.append({"mutation": "08_abs_path_leak_caught", "caught": not p_ok, "error": f"caught_leaks:{len(p_leaks)}"})

    # 9. Recomputed predicate rejects G07 when 100K report has failures on disk
    with tempfile.TemporaryDirectory() as td:
        cp = Path(td) / "rel"
        shutil.copytree(rel_dir, cp)
        aut_p = cp / "APODEIXIS_V12_AUTONOMIA_100K.json"
        aj = json.loads(aut_p.read_text(encoding="utf-8"))
        aj["all_passed"] = False
        aut_p.write_text(json.dumps(aj), encoding="utf-8")
        rj = json.loads(json.dumps(rep))
        rj["gates"]["G07_AUTONOMIA_XII_100K_DIFF_TRIPLE"]["passed"] = True
        o_ok, o_err, _ = _recompute_v12_gate_predicates(cp, rj, freeze, trusted_key_fpr=trusted_key_fpr, repo_root=None, pre_ci=True, bootstrap_g11=False)
        results.append({"mutation": "09_ouoroboros_forged_pass_on_failed_100k", "caught": not o_ok, "error": o_err})

    # 10. Windows reserved path / traversal rejected by safe rel checker
    path_bad = _is_safe_rel_path("tools/CON.py") or _is_safe_rel_path("../etc/passwd") or _is_safe_rel_path("tools/foo.") or _is_safe_rel_path("tools/foo ")
    results.append({"mutation": "10_windows_reserved_and_traversal_rejected", "caught": not path_bad, "error": "safe_rel_rejected"})

    # 11. Stale limitation registry `failed_or_pending_gates` rejected
    with tempfile.TemporaryDirectory() as td:
        cp = Path(td) / "rel"
        shutil.copytree(rel_dir, cp)
        lp = cp / "APODEIXIS_V12_LIMITATION_REGISTRY.json"
        lj = json.loads(lp.read_text(encoding="utf-8"))
        lj["failed_or_pending_gates"] = ["FAKE_STALE_GATE"]
        lp.write_text(json.dumps(lj), encoding="utf-8")
        l_g_ok, l_g_err, _ = _recompute_v12_gate_predicates(cp, rep, freeze, trusted_key_fpr=trusted_key_fpr, repo_root=None, pre_ci=True, bootstrap_g11=False)
        results.append({"mutation": "11_stale_limitation_registry_rejected", "caught": not l_g_ok, "error": l_g_err})

    # 12. Missing predecessor rejected by ATHANASIA XII
    with tempfile.TemporaryDirectory() as td:
        fake_root = Path(td) / "fake_repo"
        (fake_root / "reports").mkdir(parents=True)
        a_ok, a_err, _, _ = _verify_athanasia_xii_predecessors(fake_root)
        results.append({"mutation": "12_athanasia_missing_predecessor_caught", "caught": not a_ok, "error": a_err})

    return {
        "total_mutations": len(results),
        "passed_mutations": sum(1 for r in results if r["caught"]),
        "all_caught": all(r["caught"] for r in results),
        "details": results,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="ZKAEDI APODEIXIS OMEGA v12.0.0 External Independent Verifier (-O -B safe)")
    ap.add_argument("--release-dir", default="reports/APODEIXIS_OMEGA_V12_RELEASE")
    ap.add_argument("--trusted-key-fingerprint", required=True, help="Externally trusted Ed25519 SPKI PEM SHA-256 hex")
    ap.add_argument("--repo-root", default=None)
    ap.add_argument("--pre-ci", action="store_true")
    ap.add_argument("--bootstrap-g11", action="store_true")
    ap.add_argument("--skip-tamper", action="store_true")
    ap.add_argument("--write-receipt", default=None)
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else None
    rel_dir = Path(args.release_dir)
    if not rel_dir.is_absolute() and repo_root is not None:
        rel_dir = (repo_root / rel_dir).resolve()
    else:
        rel_dir = rel_dir.resolve()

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

    tamper = {"skipped": True, "all_caught": True} if args.skip_tamper else _run_tamper_mutations_12(rel_dir, args.trusted_key_fingerprint)
    ok = bool(core["ok"]) and bool(tamper.get("all_caught"))
    out = {
        "protocol": "ZKAEDI-APODEIXIS-OMEGA-V12-VERIFIER-RECEIPT",
        "version": "12.0.0",
        "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ok": ok,
        "pre_ci_mode": bool(args.pre_ci),
        "bootstrap_g11_mode": bool(args.bootstrap_g11),
        **core,
        "tamper_mutations": tamper,
    }
    if args.write_receipt and ok:
        Path(args.write_receipt).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
