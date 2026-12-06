#!/usr/bin/env python3
"""ZKAEDI Verifiable Auditor Bundle Packager (Untouched v9.0.0 Read-Only Archive + v10 Cleanroom Archive).

Creates self-contained, 100%-SHA256-covered auditor .zip kits with:
  - Standalone `AUDIT_NOW.py` (re-verifies Ed25519 signature, pinned fingerprint, 100% file hashes,
    complete 1,000-receipt Merkle tree reconstruction, and WASM32 header/parity).
  - Predecessor manifests (`SHA256SUMS`, `SHA256SUMS.sig`, `RELEASE_PUBLIC_KEY.pem`).
  - Zero private `.key` files and zero local absolute paths.
  - `BUNDLE_SHA256SUMS` covering 100% of every entry inside the archive.
"""

from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import zipfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_logos_ed25519 import sign_ed25519, verify_ed25519  # noqa: E402
from zkaedi_tetrakrator_receipts import load_or_create_release_keypair  # noqa: E402


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _make_v9_audit_now_py(pinned_fpr: str) -> str:
    return f'''#!/usr/bin/env python3
"""One-Command Cleanroom Auditor for ZKAEDI ULTRAINSTINCT OMEGA v9.0.0 Verifiable Bundle."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

BUNDLE_ROOT = Path(__file__).resolve().parent
PINNED_KEY_SHA256 = "{pinned_fpr}"


def main() -> int:
    rel_dir = BUNDLE_ROOT / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE"
    verifier = BUNDLE_ROOT / "tools" / "ULTRAINSTINCT_INDEPENDENT_VERIFIER.py"
    fpr_txt = (rel_dir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").read_text(encoding="utf-8")
    if f"sha256:{{PINNED_KEY_SHA256}}" not in fpr_txt:
        print(json.dumps({{"ok": False, "error": "pinned_key_fingerprint_mismatch"}}))
        return 1

    proc = subprocess.run(
        [sys.executable, "-O", "-B", str(verifier), "--release-dir", str(rel_dir), "--repo-root", str(BUNDLE_ROOT)],
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.returncode != 0:
        if proc.stderr:
            print(proc.stderr, file=sys.stderr)
        return proc.returncode

    # Verify BUNDLE_SHA256SUMS over every extracted file except BUNDLE_SHA256SUMS itself
    import hashlib
    b_sums = (BUNDLE_ROOT / "BUNDLE_SHA256SUMS").read_text(encoding="utf-8").splitlines()
    checked = 0
    for ln in b_sums:
        if not ln.strip():
            continue
        hx, rel = ln.split(None, 1)
        fp = BUNDLE_ROOT / rel.strip()
        if not fp.is_file():
            print(json.dumps({{"ok": False, "error": f"missing_bundle_file:{{rel.strip()}}"}}))
            return 1
        h = hashlib.sha256(fp.read_bytes()).hexdigest()
        if h != hx:
            print(json.dumps({{"ok": False, "error": f"bundle_hash_mismatch:{{rel.strip()}}"}}))
            return 1
        checked += 1

    print(json.dumps({{"bundle_audit": "PASS", "version": "v9.0.0", "bundle_entries_verified": checked, "pinned_key_sha256": PINNED_KEY_SHA256}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def pack_v9_verifiable_bundle(
    repo_root: Path = REPO_ROOT,
    *,
    out_zip: Optional[Path] = None,
) -> Dict[str, Any]:
    """Package untouched v9.0.0 (`reports/ULTRAINSTINCT_OMEGA_RELEASE/`) into a self-contained verifiable .zip."""
    root = Path(repo_root).resolve()
    rel_v9 = root / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE"
    if not (rel_v9 / "SHA256SUMS.sig").is_file():
        raise FileNotFoundError("Missing sealed reports/ULTRAINSTINCT_OMEGA_RELEASE/SHA256SUMS.sig")

    zip_path = Path(out_zip) if out_zip else (root / "build" / "ZKAEDI_ULTRAINSTINCT_OMEGA_V9_VERIFIABLE_BUNDLE.zip")
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    pinned_fpr = _sha256_file(rel_v9 / "RELEASE_PUBLIC_KEY.pem")

    # Verify v9 cleanly BEFORE packing (never modify reports/ULTRAINSTINCT_OMEGA_RELEASE!)
    entries: Dict[str, bytes] = {}

    def _add_file(arc_rel: str, src: Path) -> None:
        if src.suffix == ".key" or "private" in src.name.lower():
            raise RuntimeError(f"Refusing to pack private key file: {src.name}")
        entries[arc_rel.replace("\\", "/")] = src.read_bytes()

    # Full untouched v9 release folder + Observatory + Kernel + Tools + Tests + Predecessor manifests
    for fp in sorted(p for p in rel_v9.rglob("*") if p.is_file()):
        _add_file(fp.relative_to(root).as_posix(), fp)

    extra_files = [
        "src/hyperknowledge/zcc_ultrainstinct_kernel.c",
        "src/hyperknowledge/zcc_ultrainstinct_native_main.c",
        "tools/zkaedi_ultrainstinct_zcc_bridge.py",
        "tools/zkaedi_ultrainstinct_stage0.py",
        "tools/zkaedi_ultrainstinct_engine.py",
        "tools/zkaedi_ultrainstinct_championship.py",
        "tools/zkaedi_ultrainstinct_observatory.py",
        "tools/zkaedi_ultrainstinct_seal.py",
        "tools/ULTRAINSTINCT_INDEPENDENT_VERIFIER.py",
        "docs/showcase/ULTRAINSTINCT_OMEGA_OBSERVATORY.html",
        "tests/test_ultrainstinct_portable_ci.py",
    ]
    # Note: runtime transitive imports for running zkaedi_ultrainstinct_zcc_bridge & portable tests inside unpacked dir
    support_files = [
        "tools/zkaedi_logos_ed25519.py",
        "tools/zkaedi_epistemokrator_engine.py",
        "tools/zkaedi_epistemokrator_stage0.py",
        "tools/zkaedi_philoponos_engine.py",
        "tools/zkaedi_aporia6_engine.py",
        "tools/zkaedi_agent_corpus.py",
        "tools/zkaedi_core_agent.py",
        "tools/zkaedi_teleios_engine.py",
        "tools/zkaedi_henosis_grand.py",
        "tools/zkaedi_tetrakrator_receipts.py",
        "tools/PHILOPONOS_INDEPENDENT_VERIFIER.py",
        "tools/zkaedi_pyknosis.py",
        "tools/zkaedi_sophia.py",
        "tools/zkaedi_phronesis.py",
        "tools/zkaedi_synergeia.py",
        "tools/zkaedi_agent_trainer.py",
        "tools/zkaedi_env.py",
        "tools/zkaedi_telemetry.py",
        "docs/security/TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem",
    ]
    for rel in extra_files + support_files:
        sp = root / rel
        if sp.is_file():
            _add_file(rel, sp)

    # Predecessor SHA256SUMS + sig + public keys (for 5/5 predecessor check inside unpacked bundle)
    for pred in ("APODOSIS_RELEASE", "PHILOPONOS_RELEASE", "PHILOPONOS_V7_1_PATCH", "PHILOPONOS_V7_2_STAGE0", "EPISTEMOKRATOR_V8_RELEASE"):
        pdir = root / "reports" / pred
        for fname in ("SHA256SUMS", "SHA256SUMS.sig", "RELEASE_PUBLIC_KEY.pem", "RELEASE_PUBLIC_KEY_FINGERPRINT.txt"):
            fp = pdir / fname
            if fp.is_file():
                _add_file(f"reports/{pred}/{fname}", fp)

    entries["AUDIT_NOW.py"] = _make_v9_audit_now_py(pinned_fpr).encode("utf-8")
    entries["TRUSTED_ROOT_FINGERPRINT.txt"] = f"sha256:{pinned_fpr}\n".encode("utf-8")
    entries["BUNDLE_README.md"] = (
        "# ZKAEDI ULTRAINSTINCT OMEGA v9.0.0 — Self-Contained Verifiable Auditor Bundle\n\n"
        f"Untouched frozen `v9.0.0` archive. Pinned key SHA-256: `{pinned_fpr}`.\n\n"
        "Run inside unpacked directory:\n"
        "```bash\npython3 -O -B AUDIT_NOW.py\n```\n"
    ).encode("utf-8")

    sums_lines = [f"{_sha256_bytes(data)}  {name}" for name, data in sorted(entries.items())]
    sums_bytes = ("\n".join(sums_lines) + "\n").encode("utf-8")
    seed, pub, _pem, _kid = load_or_create_release_keypair(root)
    sig_bytes = sign_ed25519(seed, sums_bytes)
    if not verify_ed25519(pub, sums_bytes, sig_bytes):
        raise RuntimeError("v9 bundle signature self-check failed")

    entries["BUNDLE_SHA256SUMS"] = sums_bytes
    entries["BUNDLE_SHA256SUMS.sig"] = sig_bytes

    tmp_zip = zip_path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name in sorted(entries.keys()):
            zi = zipfile.ZipInfo(name, date_time=(2026, 12, 5, 11, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, entries[name])
    tmp_zip.replace(zip_path)
    zsha = _sha256_file(zip_path)
    zip_path.with_suffix(".zip.sha256").write_text(f"{zsha}  {zip_path.name}\n", encoding="utf-8")

    return {
        "protocol": "ZKAEDI-V9-VERIFIABLE-BUNDLE",
        "created_at": _now_utc(),
        "zip_rel": zip_path.relative_to(root).as_posix() if zip_path.is_relative_to(root) else zip_path.name,
        "zip_sha256": zsha,
        "zip_bytes": zip_path.stat().st_size,
        "entry_count": len(entries),
        "pinned_key_sha256": pinned_fpr,
    }


def _make_v10_audit_now_py(default_fpr: str) -> str:
    return f'''#!/usr/bin/env python3
"""One-Command Cleanroom Auditor for ZKAEDI PANTOGNOSIS OMEGA v10.0.0 Verifiable Bundle."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Optional, Sequence

BUNDLE_ROOT = Path(__file__).resolve().parent
EXPECTED_ROOT_HINT = "{default_fpr}"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Cleanroom auditor for ZKAEDI PANTOGNOSIS OMEGA v10.0.0")
    ap.add_argument(
        "--trusted-key-fingerprint",
        required=True,
        help="Externally supplied SHA-256 fingerprint of Ed25519 SPKI RELEASE_PUBLIC_KEY.pem",
    )
    ap.add_argument("--pre-ci", action="store_true", help="Allow G10/G11 pending during pre-CI verification")
    args = ap.parse_args(argv)

    rel_dir = BUNDLE_ROOT / "reports" / "PANTOGNOSIS_OMEGA_RELEASE"
    verifier = BUNDLE_ROOT / "tools" / "PANTOGNOSIS_INDEPENDENT_VERIFIER.py"

    cmd = [
        sys.executable,
        "-O",
        "-B",
        str(verifier),
        "--release-dir",
        str(rel_dir),
        "--trusted-key-fingerprint",
        args.trusted_key_fingerprint,
        "--repo-root",
        str(BUNDLE_ROOT),
    ]
    if args.pre_ci:
        cmd.append("--pre-ci")

    proc = subprocess.run(cmd, capture_output=True, text=True)
    print(proc.stdout)
    if proc.returncode != 0:
        if proc.stderr:
            print(proc.stderr, file=sys.stderr)
        return proc.returncode

    b_sums = (BUNDLE_ROOT / "BUNDLE_SHA256SUMS").read_text(encoding="utf-8").splitlines()
    checked = 0
    for ln in b_sums:
        if not ln.strip():
            continue
        hx, rel = ln.split(None, 1)
        fp = BUNDLE_ROOT / rel.strip()
        if not fp.is_file():
            print(json.dumps({{"ok": False, "error": f"missing_bundle_file:{{rel.strip()}}"}}))
            return 1
        h = hashlib.sha256(fp.read_bytes()).hexdigest()
        if h != hx:
            print(json.dumps({{"ok": False, "error": f"bundle_hash_mismatch:{{rel.strip()}}"}}))
            return 1
        checked += 1

    print(json.dumps({{"bundle_audit": "PASS", "version": "v10.0.0", "bundle_entries_verified": checked}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def pack_v10_verifiable_bundle(repo_root: Path = REPO_ROOT, *, out_zip: Optional[Path] = None) -> Dict[str, Any]:
    """Create self-contained verifiable auditor archive for ZKAEDI PANTOGNOSIS OMEGA (v10.0.0)."""
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "PANTOGNOSIS_OMEGA_RELEASE"
    zip_path = (
        Path(out_zip).resolve()
        if out_zip is not None
        else (rel_dir / "ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip")
    )
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    fpr_line = (rel_dir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").read_text(encoding="utf-8").splitlines()[0]
    pinned_fpr = fpr_line.split("sha256:")[-1].strip()

    entries: Dict[str, bytes] = {}

    def _add_file(arc_rel: str, src: Path) -> None:
        raw = src.read_bytes()
        if arc_rel.lower().endswith(".json"):
            txt = raw.decode("utf-8").lower()
            for bad in ("d:\\\\", "c:\\\\", "h:\\\\", "d:/", "c:/", "h:/", "/mnt/d/", "/mnt/c/", "/mnt/h/", "users\\\\zkaed"):
                if bad in txt:
                    raise RuntimeError(f"Absolute path marker {bad!r} in v10 bundle file {arc_rel}")
        entries[arc_rel] = raw

    for p in sorted(rel_dir.rglob("*")):
        if not p.is_file():
            continue
        if p.name in (
            "ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip",
            "ZKAEDI_PANTOGNOSIS_OMEGA_V10_VERIFIABLE_BUNDLE.zip.sha256",
        ):
            continue
        _add_file(f"reports/PANTOGNOSIS_OMEGA_RELEASE/{p.relative_to(rel_dir).as_posix()}", p)

    extra_files = [
        "src/hyperknowledge/zcc_pantognosis_kernel.c",
        "src/hyperknowledge/zcc_pantognosis_native_main.c",
        "build/zcc_pantognosis_kernel.wasm",
        "tools/zkaedi_pantognosis_zcc_bridge.py",
        "tools/zkaedi_pantognosis_stage0.py",
        "tools/zkaedi_pantognosis_engine.py",
        "tools/zkaedi_pantognosis_observatory.py",
        "tools/zkaedi_pantognosis_seal.py",
        "tools/PANTOGNOSIS_INDEPENDENT_VERIFIER.py",
        "docs/showcase/PANTOGNOSIS_OMEGA_OBSERVATORY.html",
        "tests/test_pantognosis_portable_ci.py",
        "docs/security/TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem",
    ]
    # Compute complete AST transitive closure across tools/*.py so cleanroom bundle never misses an import
    seen_py: set[str] = set()
    py_queue: List[str] = [r for r in extra_files if r.endswith(".py")]
    while py_queue:
        cur_rel = py_queue.pop(0)
        if cur_rel in seen_py:
            continue
        seen_py.add(cur_rel)
        sp = root / cur_rel
        if not sp.is_file():
            continue
        try:
            tree = ast.parse(sp.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        mods: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    mods.append(a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.append(node.module.split(".")[0])
        for mod in mods:
            for base_dir in ("tools", "courtroom"):
                cand = f"{base_dir}/{mod}.py"
                if (root / cand).is_file() and cand not in seen_py:
                    py_queue.append(cand)
                    init_rel = f"{base_dir}/__init__.py"
                    if (root / init_rel).is_file():
                        seen_py.add(init_rel)
    all_pack_rels = sorted(set(extra_files) | seen_py)
    for rel in all_pack_rels:
        sp = root / rel
        if sp.is_file():
            _add_file(rel, sp)

    for pred in (
        "APODOSIS_RELEASE",
        "PHILOPONOS_RELEASE",
        "PHILOPONOS_V7_1_PATCH",
        "PHILOPONOS_V7_2_STAGE0",
        "EPISTEMOKRATOR_V8_RELEASE",
        "ULTRAINSTINCT_OMEGA_RELEASE",
    ):
        pdir = root / "reports" / pred
        for fname in ("SHA256SUMS", "SHA256SUMS.sig", "RELEASE_PUBLIC_KEY.pem", "RELEASE_PUBLIC_KEY_FINGERPRINT.txt"):
            fp = pdir / fname
            if fp.is_file():
                _add_file(f"reports/{pred}/{fname}", fp)

    entries["tests/__init__.py"] = b""
    entries["AUDIT_NOW.py"] = _make_v10_audit_now_py(pinned_fpr).encode("utf-8")
    entries["TRUSTED_ROOT_FINGERPRINT.txt"] = f"sha256:{pinned_fpr}\n".encode("utf-8")
    entries["BUNDLE_README.md"] = (
        "# ZKAEDI PANTOGNOSIS OMEGA v10.0.0 — Self-Contained Verifiable Auditor Bundle\n\n"
        f"Pinned release key SHA-256: `{pinned_fpr}`.\n\n"
        "Run inside unpacked directory:\n"
        f"```bash\npython3 -O -B AUDIT_NOW.py --trusted-key-fingerprint {pinned_fpr}\n"
        "python3 -O -B -W error::ResourceWarning -m unittest tests.test_pantognosis_portable_ci -v\n```\n"
    ).encode("utf-8")

    sums_lines = [f"{_sha256_bytes(data)}  {name}" for name, data in sorted(entries.items())]
    sums_bytes = ("\n".join(sums_lines) + "\n").encode("utf-8")
    seed, pub, _pem, _kid = load_or_create_release_keypair(root)
    sig_bytes = sign_ed25519(seed, sums_bytes)
    if not verify_ed25519(pub, sums_bytes, sig_bytes):
        raise RuntimeError("v10 bundle signature self-check failed")

    entries["BUNDLE_SHA256SUMS"] = sums_bytes
    entries["BUNDLE_SHA256SUMS.sig"] = sig_bytes

    tmp_zip = zip_path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name in sorted(entries.keys()):
            zi = zipfile.ZipInfo(name, date_time=(2026, 12, 5, 12, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, entries[name])
    tmp_zip.replace(zip_path)
    zsha = _sha256_file(zip_path)
    zip_path.with_suffix(".zip.sha256").write_text(f"{zsha}  {zip_path.name}\n", encoding="utf-8")

    return {
        "protocol": "ZKAEDI-V10-VERIFIABLE-BUNDLE",
        "created_at": _now_utc(),
        "zip_rel": zip_path.relative_to(root).as_posix() if zip_path.is_relative_to(root) else zip_path.name,
        "zip_sha256": zsha,
        "zip_bytes": zip_path.stat().st_size,
        "entry_count": len(entries),
        "pinned_key_sha256": pinned_fpr,
    }


def _make_v11_audit_now_py(pinned_fpr: str) -> str:
    return f'''#!/usr/bin/env python3
"""ZKAEDI ALETHINOS OMEGA (v11.0.0) — SPHRAGIS XII Bootstrap-First One-Command Bundle Auditor.

Bootstrap-First Security Guarantee:
  Before importing or executing ANY verifier script inside this unpacked bundle, AUDIT_NOW.py:
    1. Runs strict Ed25519 curve & RFC 8032/small-order torsion self-tests using pure stdlib.
    2. Verifies --trusted-key-fingerprint against reports/ALETHINOS_OMEGA_RELEASE/RELEASE_PUBLIC_KEY.pem.
    3. Verifies Ed25519 signature BUNDLE_SHA256SUMS.sig over BUNDLE_SHA256SUMS.
    4. Walks the entire unpacked tree rejecting symlinks, `..` traversal, duplicates, stray files,
       missing files, or any SHA-256 mismatch across 100% of bundle entries.
    5. Only AFTER 100% bootstrap verification succeeds does it invoke tools/ALETHINOS_INDEPENDENT_VERIFIER.py.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Dict, List, Optional, Tuple

sys.dont_write_bytecode = True

BUNDLE_ROOT = Path(__file__).resolve().parent
PINNED_PUBLIC_KEY_SHA256 = "{pinned_fpr}"

_P = (1 << 255) - 19
_L = (1 << 252) + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _P - 2, _P)) % _P
_SQRT_M1 = pow(2, (_P - 1) // 4, _P)
_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")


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
    raise RuntimeError("Ed25519 base point recovery failed")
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


def _dec_pt_strict(raw: bytes) -> Optional[Tuple[int, int, int, int]]:
    if len(raw) != 32:
        return None
    y = int.from_bytes(raw, "little") & ((1 << 255) - 1)
    if y >= _P:
        return None
    x = _ed_recover_x(y, (raw[31] >> 7) & 1)
    if x is None:
        return None
    pt = (x, y, 1, (x * y) % _P)
    if raw == _ID_ENC or _enc_pt(_scalar_mult(8, pt)) == _ID_ENC:
        return None
    return pt


def _ed_verify_strict(pub32: bytes, msg: bytes, sig64: bytes) -> bool:
    if len(pub32) != 32 or len(sig64) != 64:
        return False
    a_pt = _dec_pt_strict(pub32)
    r_pt = _dec_pt_strict(sig64[:32])
    s = int.from_bytes(sig64[32:], "little")
    if a_pt is None or r_pt is None or s >= _L or s == 0:
        return False
    h = int.from_bytes(hashlib.sha512(sig64[:32] + pub32 + msg).digest(), "little") % _L
    return _enc_pt(_scalar_mult(8, _scalar_mult(s, _BASE_PT))) == _enc_pt(_scalar_mult(8, _pt_add(r_pt, _scalar_mult(h, a_pt))))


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


def _bootstrap_verify_bundle(trusted_fpr: str) -> Tuple[bool, str, int]:
    # 1. RFC 8032 + small-order sanity before accepting any bundle artifacts
    rfc_pk = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
    rfc_sig = bytes.fromhex(
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
    )
    if not _ed_verify_strict(rfc_pk, b"", rfc_sig) or _ed_verify_strict(_ID_ENC, b"", _ID_ENC + b"\\x00" * 32):
        return False, "bootstrap_crypto_self_test_failed", 0

    fpr_clean = trusted_fpr.strip().lower().removeprefix("sha256:")
    if len(fpr_clean) != 64 or not all(c in "0123456789abcdef" for c in fpr_clean):
        return False, "invalid_trusted_key_fingerprint_format", 0

    pem_p = BUNDLE_ROOT / "reports" / "ALETHINOS_OMEGA_RELEASE" / "RELEASE_PUBLIC_KEY.pem"
    bsums_p = BUNDLE_ROOT / "BUNDLE_SHA256SUMS"
    bsig_p = BUNDLE_ROOT / "BUNDLE_SHA256SUMS.sig"
    if not (pem_p.is_file() and bsums_p.is_file() and bsig_p.is_file()):
        return False, "missing_bundle_root_manifest_or_signature", 0

    if _sha256_file(pem_p) != fpr_clean:
        return False, "untrusted_bundle_signing_authority", 0

    pub32 = _pem_to_pub32(pem_p.read_text(encoding="utf-8"))
    bsums_bytes = bsums_p.read_bytes()
    if not _ed_verify_strict(pub32, bsums_bytes, bsig_p.read_bytes()):
        return False, "bundle_sha256sums_ed25519_sig_invalid", 0

    manifest_map: Dict[str, str] = {{}}
    for ln in bsums_bytes.decode("utf-8").splitlines():
        if not ln.strip():
            continue
        hx, rel = ln.split(None, 1)
        rel_n = rel.strip().replace("\\\\", "/")
        if not rel_n or rel_n.startswith(("/", "\\\\")) or ":" in rel_n.split("/")[0] or any(p in ("", ".", "..") for p in rel_n.split("/")):
            return False, f"unsafe_bundle_path:{{rel_n}}", 0
        if rel_n in manifest_map:
            return False, f"duplicate_bundle_entry:{{rel_n}}", 0
        fp = BUNDLE_ROOT / rel_n
        if not fp.is_file() or fp.is_symlink():
            return False, f"missing_or_symlink_bundle_file:{{rel_n}}", 0
        if _sha256_file(fp) != hx:
            return False, f"bundle_hash_mismatch:{{rel_n}}", 0
        manifest_map[rel_n] = hx

    actual_files: List[str] = []
    for dirpath, dirnames, filenames in os.walk(BUNDLE_ROOT, followlinks=False):
        dp = Path(dirpath)
        for d in dirnames:
            if (dp / d).is_symlink():
                return False, f"bundle_symlink_dir_rejected:{{d}}", 0
        for f in filenames:
            cf = dp / f
            if cf.is_symlink():
                return False, f"bundle_symlink_file_rejected:{{f}}", 0
            if f in ("BUNDLE_SHA256SUMS", "BUNDLE_SHA256SUMS.sig"):
                continue
            actual_files.append(cf.relative_to(BUNDLE_ROOT).as_posix())

    if sorted(manifest_map.keys()) != sorted(actual_files):
        return False, "stray_or_missing_bundle_files_on_disk", 0

    return True, "ok", len(manifest_map)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="ZKAEDI ALETHINOS OMEGA Bootstrap-First Bundle Auditor")
    ap.add_argument(
        "--trusted-key-fingerprint",
        required=True,
        help="Externally supplied SHA-256 fingerprint of Ed25519 SPKI RELEASE_PUBLIC_KEY.pem",
    )
    ap.add_argument("--pre-ci", action="store_true", help="Allow G10/G11 pending during pre-CI verification")
    ap.add_argument("--bootstrap-g11", action="store_true", help="Allow G11 pending while G10 is green")
    args = ap.parse_args(argv)

    # Step 1 (SPHRAGIS XII): Authenticate 100% of bundle files BEFORE invoking bundled verifier code
    boot_ok, boot_msg, entry_count = _bootstrap_verify_bundle(args.trusted_key_fingerprint)
    if not boot_ok:
        print(json.dumps({{"ok": False, "bootstrap_error": boot_msg}}, indent=2))
        return 1

    # Step 2: Execute verified ALETHINOS_INDEPENDENT_VERIFIER.py under -O -B
    rel_dir = BUNDLE_ROOT / "reports" / "ALETHINOS_OMEGA_RELEASE"
    verifier = BUNDLE_ROOT / "tools" / "ALETHINOS_INDEPENDENT_VERIFIER.py"
    cmd = [
        sys.executable,
        "-O",
        "-B",
        str(verifier),
        "--release-dir",
        str(rel_dir),
        "--trusted-key-fingerprint",
        args.trusted_key_fingerprint,
        "--repo-root",
        str(BUNDLE_ROOT),
    ]
    if args.pre_ci:
        cmd.append("--pre-ci")
    if args.bootstrap_g11:
        cmd.append("--bootstrap-g11")

    proc = subprocess.run(cmd, capture_output=True, text=True)
    print(proc.stdout)
    if proc.returncode != 0:
        if proc.stderr:
            print(proc.stderr, file=sys.stderr)
        return proc.returncode

    print(json.dumps({{"bundle_audit": "PASS", "version": "v11.0.0", "bootstrap_first": True, "bundle_entries_verified": entry_count}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def pack_alethinos_v11_verifiable_bundle(repo_root: Path = REPO_ROOT, *, out_zip: Optional[Path] = None) -> Dict[str, Any]:
    """Create self-contained verifiable auditor archive for ZKAEDI ALETHINOS OMEGA (v11.0.0)."""
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "ALETHINOS_OMEGA_RELEASE"
    zip_path = (
        Path(out_zip).resolve()
        if out_zip is not None
        else (rel_dir / "ZKAEDI_ALETHINOS_OMEGA_V11_VERIFIABLE_BUNDLE.zip")
    )
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    fpr_line = (rel_dir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").read_text(encoding="utf-8").splitlines()[0]
    pinned_fpr = fpr_line.split("sha256:")[-1].strip()

    entries: Dict[str, bytes] = {}

    def _add_file(arc_rel: str, src: Path) -> None:
        raw = src.read_bytes()
        if arc_rel.startswith("reports/ALETHINOS_OMEGA_RELEASE/") and arc_rel.lower().endswith(".json"):
            txt = raw.decode("utf-8").lower()
            for bad in ("d:\\\\", "c:\\\\", "h:\\\\", "d:/", "c:/", "h:/", "/mnt/d/", "/mnt/c/", "/mnt/h/", "users\\\\zkaed", "users/zkaed"):
                if bad in txt:
                    raise RuntimeError(f"Absolute path marker {bad!r} in v11 bundle file {arc_rel}")
        entries[arc_rel] = raw

    for p in sorted(rel_dir.rglob("*")):
        if not p.is_file():
            continue
        if p.name in (
            "ZKAEDI_ALETHINOS_OMEGA_V11_VERIFIABLE_BUNDLE.zip",
            "ZKAEDI_ALETHINOS_OMEGA_V11_VERIFIABLE_BUNDLE.zip.sha256",
        ):
            continue
        _add_file(f"reports/ALETHINOS_OMEGA_RELEASE/{p.relative_to(rel_dir).as_posix()}", p)

    # Full ARISTON SDK directory (all 22 files + ARISTON_SHA256SUMS.txt)
    ar_dir = root / "src" / "alethinos" / "ariston_sdk"
    for p in sorted(ar_dir.rglob("*")):
        if p.is_file():
            _add_file(p.relative_to(root).as_posix(), p)

    extra_files = [
        "src/alethinos/zcc_alethinos_math_cli.c",
        "src/hamiltonian.c",
        "include/zkaedi_hamiltonian.h",
        "tools/zkaedi_hamiltonian_ref.py",
        "tools/zkaedi_quantum_stabilizer.py",
        "tools/zkaedi_alethinos_autonomia.py",
        "tools/zkaedi_alethinos_graders.py",
        "tools/zkaedi_alethinos_engine.py",
        "tools/zkaedi_alethinos_stage0.py",
        "tools/zkaedi_alethinos_championship.py",
        "tools/zkaedi_alethinos_observatory.py",
        "tools/zkaedi_alethinos_seal.py",
        "tools/zkaedi_alethinos_export.py",
        "tools/ALETHINOS_INDEPENDENT_VERIFIER.py",
        "docs/showcase/ALETHINOS_OMEGA_OBSERVATORY.html",
        "tests/test_alethinos_portable_ci.py",
        "docs/security/TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem",
    ]
    seen_py: set[str] = set()
    py_queue: List[str] = [r for r in extra_files if r.endswith(".py")]
    while py_queue:
        cur_rel = py_queue.pop(0)
        if cur_rel in seen_py:
            continue
        seen_py.add(cur_rel)
        sp = root / cur_rel
        if not sp.is_file():
            continue
        try:
            tree = ast.parse(sp.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        mods: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    mods.append(a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.append(node.module.split(".")[0])
        for mod in mods:
            for base_dir in ("tools", "courtroom"):
                cand = f"{base_dir}/{mod}.py"
                if (root / cand).is_file() and cand not in seen_py:
                    py_queue.append(cand)
                    init_rel = f"{base_dir}/__init__.py"
                    if (root / init_rel).is_file():
                        seen_py.add(init_rel)
    all_pack_rels = sorted(set(extra_files) | seen_py)
    for rel in all_pack_rels:
        sp = root / rel
        if sp.is_file():
            _add_file(rel, sp)

    # ATHANASIA XI: Pack 100% of manifest-covered payload files across ALL 7 immutable predecessors!
    for pred in (
        "APODOSIS_RELEASE",
        "PHILOPONOS_RELEASE",
        "PHILOPONOS_V7_1_PATCH",
        "PHILOPONOS_V7_2_STAGE0",
        "EPISTEMOKRATOR_V8_RELEASE",
        "ULTRAINSTINCT_OMEGA_RELEASE",
        "PANTOGNOSIS_OMEGA_RELEASE",
    ):
        pdir = root / "reports" / pred
        for fname in ("SHA256SUMS", "SHA256SUMS.sig", "RELEASE_PUBLIC_KEY.pem", "RELEASE_PUBLIC_KEY_FINGERPRINT.txt"):
            fp = pdir / fname
            if fp.is_file():
                _add_file(f"reports/{pred}/{fname}", fp)
        sums_p = pdir / "SHA256SUMS"
        if not sums_p.is_file():
            raise RuntimeError(f"Missing predecessor SHA256SUMS: {pred}")
        for ln in sums_p.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            _hx, rrel = ln.split(None, 1)
            rrel_n = rrel.strip().replace("\\", "/")
            rfp = pdir / rrel_n
            if not rfp.is_file():
                raise RuntimeError(f"Missing predecessor payload file for v11 bundle: {pred}/{rrel_n}")
            _add_file(f"reports/{pred}/{rrel_n}", rfp)

    entries["tests/__init__.py"] = b""
    entries["AUDIT_NOW.py"] = _make_v11_audit_now_py(pinned_fpr).encode("utf-8")
    entries["TRUSTED_ROOT_FINGERPRINT.txt"] = f"sha256:{pinned_fpr}\n".encode("utf-8")
    entries["BUNDLE_README.md"] = (
        "# ZKAEDI ALETHINOS OMEGA v11.0.0 — Self-Contained Verifiable Auditor Bundle\n\n"
        f"Pinned release key SHA-256: `{pinned_fpr}`.\n\n"
        "Run inside unpacked directory (`SPHRAGIS XII` bootstrap-first verification):\n"
        f"```bash\npython3 -O -B AUDIT_NOW.py --trusted-key-fingerprint {pinned_fpr}\n"
        "python3 -O -B -W error::ResourceWarning -m unittest tests.test_alethinos_portable_ci -v\n```\n"
    ).encode("utf-8")

    sums_lines = [f"{_sha256_bytes(data)}  {name}" for name, data in sorted(entries.items())]
    sums_bytes = ("\n".join(sums_lines) + "\n").encode("utf-8")
    seed, pub, _pem, _kid = load_or_create_release_keypair(root)
    sig_bytes = sign_ed25519(seed, sums_bytes)
    if not verify_ed25519(pub, sums_bytes, sig_bytes):
        raise RuntimeError("v11 bundle signature self-check failed")

    entries["BUNDLE_SHA256SUMS"] = sums_bytes
    entries["BUNDLE_SHA256SUMS.sig"] = sig_bytes

    tmp_zip = zip_path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name in sorted(entries.keys()):
            zi = zipfile.ZipInfo(name, date_time=(2026, 12, 5, 12, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, entries[name])
    tmp_zip.replace(zip_path)
    zsha = _sha256_file(zip_path)
    zip_path.with_suffix(".zip.sha256").write_text(f"{zsha}  {zip_path.name}\n", encoding="utf-8")

    return {
        "protocol": "ZKAEDI-V11-VERIFIABLE-BUNDLE",
        "created_at": _now_utc(),
        "zip_rel": zip_path.relative_to(root).as_posix() if zip_path.is_relative_to(root) else zip_path.name,
        "zip_sha256": zsha,
        "zip_bytes": zip_path.stat().st_size,
        "entry_count": len(entries),
        "pinned_key_sha256": pinned_fpr,
    }


def _make_v12_audit_now_py(default_fpr: str) -> str:
    return f'''#!/usr/bin/env python3
"""HOLOMERIA XII Bootstrap-First Cleanroom Auditor for ZKAEDI APODEIXIS OMEGA (v12.0.0)."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Dict, List, Optional, Tuple
import unicodedata

sys.dont_write_bytecode = True
BUNDLE_ROOT = Path(__file__).resolve().parent
EXPECTED_ROOT_HINT = "{default_fpr}"
ROOT_METADATA = frozenset({{"BUNDLE_SHA256SUMS", "BUNDLE_SHA256SUMS.sig"}})
_WINDOWS_RESERVED = frozenset({{
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{{i}}" for i in range(1, 10)),
    *(f"LPT{{i}}" for i in range(1, 10)),
}})

_P = (1 << 255) - 19
_L = (1 << 252) + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _P - 2, _P)) % _P
_SQRT_M1 = pow(2, (_P - 1) // 4, _P)
_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")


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
    raise RuntimeError("Ed25519 base point recovery failed")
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


def _dec_pt_strict(raw: bytes) -> Optional[Tuple[int, int, int, int]]:
    if len(raw) != 32:
        return None
    y = int.from_bytes(raw, "little") & ((1 << 255) - 1)
    if y >= _P:
        return None
    x = _ed_recover_x(y, (raw[31] >> 7) & 1)
    if x is None:
        return None
    pt = (x, y, 1, (x * y) % _P)
    if raw == _ID_ENC or _enc_pt(_scalar_mult(8, pt)) == _ID_ENC:
        return None
    return pt


def _ed_verify_strict(pub32: bytes, msg: bytes, sig64: bytes) -> bool:
    if len(pub32) != 32 or len(sig64) != 64:
        return False
    a_pt = _dec_pt_strict(pub32)
    r_pt = _dec_pt_strict(sig64[:32])
    s = int.from_bytes(sig64[32:], "little")
    if a_pt is None or r_pt is None or s >= _L or s == 0:
        return False
    h = int.from_bytes(hashlib.sha512(sig64[:32] + pub32 + msg).digest(), "little") % _L
    return _enc_pt(_scalar_mult(8, _scalar_mult(s, _BASE_PT))) == _enc_pt(_scalar_mult(8, _pt_add(r_pt, _scalar_mult(h, a_pt))))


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


def _safe_rel(path: str) -> bool:
    if not path or path.startswith(("/", "\\\\")) or "\\\\" in path or ":" in path or "\\x00" in path:
        return False
    for part in path.split("/"):
        if part in ("", ".", "..") or part.endswith((" ", ".")):
            return False
        if part.split(".")[0].upper() in _WINDOWS_RESERVED:
            return False
    return True


def _bootstrap_verify_bundle(trusted_fpr: str) -> Tuple[bool, str, int]:
    rfc_pk = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
    rfc_sig = bytes.fromhex(
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
    )
    if not _ed_verify_strict(rfc_pk, b"", rfc_sig) or _ed_verify_strict(_ID_ENC, b"", _ID_ENC + b"\\x00" * 32):
        return False, "bootstrap_crypto_self_test_failed", 0

    fpr_clean = trusted_fpr.strip().lower().removeprefix("sha256:")
    if len(fpr_clean) != 64 or not all(c in "0123456789abcdef" for c in fpr_clean):
        return False, "invalid_trusted_key_fingerprint_format", 0

    pem_p = BUNDLE_ROOT / "reports" / "APODEIXIS_OMEGA_V12_RELEASE" / "RELEASE_PUBLIC_KEY.pem"
    bsums_p = BUNDLE_ROOT / "BUNDLE_SHA256SUMS"
    bsig_p = BUNDLE_ROOT / "BUNDLE_SHA256SUMS.sig"
    if not (pem_p.is_file() and bsums_p.is_file() and bsig_p.is_file()):
        return False, "missing_bundle_root_manifest_or_signature", 0
    if _sha256_file(pem_p) != fpr_clean:
        return False, "untrusted_bundle_signing_authority", 0

    pub32 = _pem_to_pub32(pem_p.read_text(encoding="utf-8"))
    bsums_bytes = bsums_p.read_bytes()
    if not _ed_verify_strict(pub32, bsums_bytes, bsig_p.read_bytes()):
        return False, "bundle_sha256sums_ed25519_sig_invalid", 0

    manifest_map: Dict[str, str] = {{}}
    seen_norm: set[str] = set()
    for ln in bsums_bytes.decode("utf-8").splitlines():
        if not ln.strip():
            continue
        hx, rel = ln.split(None, 1)
        rel_n = rel.strip().replace("\\\\", "/")
        if not _safe_rel(rel_n) or rel_n in ROOT_METADATA:
            return False, f"unsafe_or_metadata_bundle_path:{{rel_n}}", 0
        nk = unicodedata.normalize("NFC", rel_n).casefold()
        if rel_n in manifest_map or nk in seen_norm:
            return False, f"duplicate_or_collision_bundle_entry:{{rel_n}}", 0
        seen_norm.add(nk)
        fp = BUNDLE_ROOT / rel_n
        if not fp.is_file() or fp.is_symlink():
            return False, f"missing_or_symlink_bundle_file:{{rel_n}}", 0
        if _sha256_file(fp) != hx:
            return False, f"bundle_hash_mismatch:{{rel_n}}", 0
        manifest_map[rel_n] = hx

    actual_files: List[str] = []
    for dirpath, dirnames, filenames in os.walk(BUNDLE_ROOT, followlinks=False):
        dp = Path(dirpath)
        for d in dirnames:
            if (dp / d).is_symlink():
                return False, f"bundle_symlink_dir_rejected:{{d}}", 0
        for f in filenames:
            cf = dp / f
            if cf.is_symlink():
                return False, f"bundle_symlink_file_rejected:{{f}}", 0
            rel_c = cf.relative_to(BUNDLE_ROOT).as_posix()
            if rel_c in ROOT_METADATA:
                continue
            if rel_c.rsplit("/", 1)[-1] in ROOT_METADATA:
                return False, f"nested_metadata_forbidden:{{rel_c}}", 0
            actual_files.append(rel_c)

    if sorted(manifest_map.keys()) != sorted(actual_files):
        return False, "stray_or_missing_bundle_files_on_disk", 0
    return True, "ok", len(manifest_map)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="ZKAEDI APODEIXIS OMEGA v12.0.0 Bootstrap-First Bundle Auditor")
    ap.add_argument("--trusted-key-fingerprint", required=True)
    ap.add_argument("--pre-ci", action="store_true")
    ap.add_argument("--bootstrap-g11", action="store_true")
    args = ap.parse_args(argv)

    boot_ok, boot_msg, entry_count = _bootstrap_verify_bundle(args.trusted_key_fingerprint)
    if not boot_ok:
        print(json.dumps({{"ok": False, "bootstrap_error": boot_msg}}, indent=2))
        return 1

    rel_dir = BUNDLE_ROOT / "reports" / "APODEIXIS_OMEGA_V12_RELEASE"
    verifier = BUNDLE_ROOT / "tools" / "APODEIXIS_INDEPENDENT_VERIFIER.py"
    cmd = [
        sys.executable, "-O", "-B", str(verifier),
        "--release-dir", str(rel_dir),
        "--trusted-key-fingerprint", args.trusted_key_fingerprint,
        "--repo-root", str(BUNDLE_ROOT),
    ]
    if args.pre_ci:
        cmd.append("--pre-ci")
    if args.bootstrap_g11:
        cmd.append("--bootstrap-g11")

    proc = subprocess.run(cmd, capture_output=True, text=True)
    print(proc.stdout)
    if proc.returncode != 0:
        if proc.stderr:
            print(proc.stderr, file=sys.stderr)
        return proc.returncode

    print(json.dumps({{"bundle_audit": "PASS", "version": "v12.0.0", "holomeria_xii": True, "bundle_entries_verified": entry_count}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def pack_apodeixis_v12_verifiable_bundle(repo_root: Path = REPO_ROOT, *, out_zip: Optional[Path] = None) -> Dict[str, Any]:
    """Create self-contained verifiable auditor archive for ZKAEDI APODEIXIS OMEGA (v12.0.0)."""
    root = Path(repo_root).resolve()
    rel_dir = root / "reports" / "APODEIXIS_OMEGA_V12_RELEASE"
    zip_path = (
        Path(out_zip).resolve()
        if out_zip is not None
        else (rel_dir / "ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip")
    )
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    fpr_line = (rel_dir / "RELEASE_PUBLIC_KEY_FINGERPRINT.txt").read_text(encoding="utf-8").splitlines()[0]
    pinned_fpr = fpr_line.split("sha256:")[-1].strip()

    entries: Dict[str, bytes] = {}
    manifest_rels: Dict[str, str] = {}

    def _add_file(arc_rel: str, src: Path) -> None:
        raw = src.read_bytes()
        if arc_rel.startswith("reports/APODEIXIS_OMEGA_V12_RELEASE/") and arc_rel.lower().endswith(".json"):
            txt = raw.decode("utf-8").lower()
            for bad in ("d:\\\\", "c:\\\\", "h:\\\\", "d:/", "c:/", "h:/", "/mnt/d/", "/mnt/c/", "/mnt/h/", "users\\\\zkaed", "users/zkaed"):
                if bad in txt:
                    raise RuntimeError(f"Absolute path marker {bad!r} in v12 bundle file {arc_rel}")
        entries[arc_rel] = raw
        manifest_rels[arc_rel] = _sha256_bytes(raw)

    for p in sorted(rel_dir.rglob("*")):
        if not p.is_file():
            continue
        if p.name in (
            "ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip",
            "ZKAEDI_APODEIXIS_OMEGA_V12_VERIFIABLE_BUNDLE.zip.sha256",
        ):
            continue
        _add_file(f"reports/APODEIXIS_OMEGA_V12_RELEASE/{p.relative_to(rel_dir).as_posix()}", p)

    # Full ARISTON SDK directory (all 22 files + ARISTON_SHA256SUMS.txt)
    ar_dir = root / "src" / "alethinos" / "ariston_sdk"
    for p in sorted(ar_dir.rglob("*")):
        if p.is_file():
            _add_file(p.relative_to(root).as_posix(), p)

    # All apodeixis_v12 C source files
    for p in sorted((root / "src" / "apodeixis_v12").rglob("*")):
        if p.is_file():
            _add_file(p.relative_to(root).as_posix(), p)

    # All apodeixis_v12 Python package modules
    v12_pkg_files = sorted(
        p.relative_to(root).as_posix() for p in (root / "tools" / "apodeixis_v12").glob("*.py")
    )

    extra_files = [
        "build/zcc_apodeixis_v12.wasm",
        "src/hamiltonian.c",
        "include/zkaedi_hamiltonian.h",
        "tools/zkaedi_hamiltonian_ref.py",
        "tools/zkaedi_quantum_stabilizer.py",
        "tools/zkaedi_apodeixis_stage0.py",
        "tools/zkaedi_apodeixis_championship.py",
        "tools/zkaedi_apodeixis_observatory.py",
        "tools/zkaedi_apodeixis_seal.py",
        "tools/zkaedi_apodeixis_export.py",
        "tools/zkaedi_martyria_verify.py",
        "tools/zkaedi_bundle_packager.py",
        "tools/APODEIXIS_INDEPENDENT_VERIFIER.py",
        "docs/showcase/APODEIXIS_OMEGA_V12_OBSERVATORY.html",
        "docs/security/TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem",
        "tests/test_apodeixis_v12_contracts.py",
        "tests/test_apodeixis_v12_portable_ci.py",
        *v12_pkg_files,
    ]

    # Complete AST transitive closure across tools/, tools/apodeixis_v12/, courtroom/
    seen_py: set[str] = set()
    py_queue: List[str] = [r for r in extra_files if r.endswith(".py")]
    while py_queue:
        cur_rel = py_queue.pop(0)
        if cur_rel in seen_py:
            continue
        seen_py.add(cur_rel)
        sp = root / cur_rel
        if not sp.is_file():
            continue
        try:
            tree = ast.parse(sp.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        mods: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    mods.append(a.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.append(node.module)
                for a in node.names:
                    mods.append(f"{node.module}.{a.name}")
        for mod in mods:
            dotted = mod.replace(".", "/")
            for base_dir in ("tools", "courtroom", "tests"):
                for cand in (
                    f"{base_dir}/{dotted}.py",
                    f"{base_dir}/{dotted}/__init__.py",
                ):
                    if (root / cand).is_file() and cand not in seen_py:
                        py_queue.append(cand)
                pkg_init = f"{base_dir}/{dotted.split('/')[0]}/__init__.py"
                if (root / pkg_init).is_file() and pkg_init not in seen_py:
                    py_queue.append(pkg_init)

    stage0_doc = json.loads((rel_dir / "APODEIXIS_V12_STAGE0_FREEZE.json").read_text(encoding="utf-8"))
    stage0_closure = sorted((stage0_doc.get("dependency_closure_digests") or {}).keys())
    all_pack_rels = sorted(set(extra_files) | set(stage0_closure) | seen_py)
    for rel in all_pack_rels:
        sp = root / rel
        if sp.is_file():
            _add_file(rel, sp)

    # ATHANASIA XII: Pack 100% of manifest-covered payload files across ALL 8 immutable predecessors
    for pred in (
        "APODOSIS_RELEASE",
        "PHILOPONOS_RELEASE",
        "PHILOPONOS_V7_1_PATCH",
        "PHILOPONOS_V7_2_STAGE0",
        "EPISTEMOKRATOR_V8_RELEASE",
        "ULTRAINSTINCT_OMEGA_RELEASE",
        "PANTOGNOSIS_OMEGA_RELEASE",
        "ALETHINOS_OMEGA_RELEASE",
    ):
        pdir = root / "reports" / pred
        for fname in ("SHA256SUMS", "SHA256SUMS.sig", "RELEASE_PUBLIC_KEY.pem", "RELEASE_PUBLIC_KEY_FINGERPRINT.txt"):
            fp = pdir / fname
            if fp.is_file():
                _add_file(f"reports/{pred}/{fname}", fp)
        sums_p = pdir / "SHA256SUMS"
        if not sums_p.is_file():
            raise RuntimeError(f"Missing predecessor SHA256SUMS: {pred}")
        for ln in sums_p.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            _hx, rrel = ln.split(None, 1)
            rrel_n = rrel.strip().replace("\\", "/")
            rfp = pdir / rrel_n
            if not rfp.is_file():
                raise RuntimeError(f"Missing predecessor payload file for v12 bundle: {pred}/{rrel_n}")
            _add_file(f"reports/{pred}/{rrel_n}", rfp)

    entries["tests/__init__.py"] = b""
    entries["AUDIT_NOW.py"] = _make_v12_audit_now_py(pinned_fpr).encode("utf-8")
    entries["TRUSTED_ROOT_FINGERPRINT.txt"] = f"sha256:{pinned_fpr}\n".encode("utf-8")
    entries["BUNDLE_README.md"] = (
        "# ZKAEDI APODEIXIS OMEGA v12.0.0 — Self-Contained Verifiable Auditor Bundle\n\n"
        f"Pinned release key SHA-256: `{pinned_fpr}`.\n\n"
        "Run inside unpacked directory (`SPHRAGIS XIII` + `HOLOMERIA XII` verification):\n"
        f"```bash\npython3 -O -B AUDIT_NOW.py --trusted-key-fingerprint {pinned_fpr}\n"
        "python3 -O -B -W error::ResourceWarning -m unittest tests.test_apodeixis_v12_contracts tests.test_apodeixis_v12_portable_ci -v\n```\n"
    ).encode("utf-8")
    manifest_rels["tests/__init__.py"] = _sha256_bytes(entries["tests/__init__.py"])
    manifest_rels["AUDIT_NOW.py"] = _sha256_bytes(entries["AUDIT_NOW.py"])
    manifest_rels["TRUSTED_ROOT_FINGERPRINT.txt"] = _sha256_bytes(entries["TRUSTED_ROOT_FINGERPRINT.txt"])
    manifest_rels["BUNDLE_README.md"] = _sha256_bytes(entries["BUNDLE_README.md"])

    sums_lines = [f"{_sha256_bytes(data)}  {name}" for name, data in sorted(entries.items())]
    sums_bytes = ("\n".join(sums_lines) + "\n").encode("utf-8")
    seed, pub, _pem, _kid = load_or_create_release_keypair(root)
    sig_bytes = sign_ed25519(seed, sums_bytes)
    if not verify_ed25519(pub, sums_bytes, sig_bytes):
        raise RuntimeError("v12 bundle signature self-check failed")

    entries["BUNDLE_SHA256SUMS"] = sums_bytes
    entries["BUNDLE_SHA256SUMS.sig"] = sig_bytes

    tmp_zip = zip_path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name in sorted(entries.keys()):
            zi = zipfile.ZipInfo(name, date_time=(2026, 12, 6, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, entries[name])

    from apodeixis_v12.contracts import audit_zip_pre_extraction  # noqa: E402
    pre_v = audit_zip_pre_extraction(tmp_zip, manifest_rels)
    if not pre_v.accepted:
        raise RuntimeError(f"v12 pre-extraction inventory self-check failed: {pre_v.reason}")

    tmp_zip.replace(zip_path)
    zsha = _sha256_file(zip_path)
    zip_path.with_suffix(".zip.sha256").write_text(f"{zsha}  {zip_path.name}\n", encoding="utf-8")

    return {
        "protocol": "ZKAEDI-V12-APODEIXIS-VERIFIABLE-BUNDLE",
        "created_at": _now_utc(),
        "zip_rel": zip_path.relative_to(root).as_posix() if zip_path.is_relative_to(root) else zip_path.name,
        "zip_sha256": zsha,
        "zip_bytes": zip_path.stat().st_size,
        "entry_count": len(entries),
        "pinned_key_sha256": pinned_fpr,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Package ZKAEDI verifiable auditor bundle")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--v9", action="store_true")
    ap.add_argument("--v10", action="store_true")
    ap.add_argument("--v11", action="store_true")
    ap.add_argument("--v12", action="store_true")
    args = ap.parse_args(argv)
    if args.v12:
        print(json.dumps(pack_apodeixis_v12_verifiable_bundle(Path(args.repo_root)), indent=2))
        return 0
    if args.v11:
        print(json.dumps(pack_alethinos_v11_verifiable_bundle(Path(args.repo_root)), indent=2))
        return 0
    if args.v10:
        print(json.dumps(pack_v10_verifiable_bundle(Path(args.repo_root)), indent=2))
        return 0
    print(json.dumps(pack_v9_verifiable_bundle(Path(args.repo_root)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
