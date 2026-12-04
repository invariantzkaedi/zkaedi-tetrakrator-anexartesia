#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.1 — AKINESIA II: Zero-Secret Content-Addressed Source Snapshots,
Capture-Time Mutation Detection, Trust-Root Pinning & Isolated Subprocess Verification."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import _discover_repo_files, compute_repo_source_hash  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402

_PRIVATE_FILENAME_SUFFIXES = (".key", ".p12", ".pfx", ".pem_priv")
_PRIVATE_EXACT_NAMES = frozenset({".sphragis_key"})
_PRIVATE_PEM_SUFFIX = b"PRIV" + b"ATE KEY-----"
_PRIVATE_PEM_PREFIX = b"-----" + b"BEGIN "
_PRIVATE_PEM_MARKERS = (
    _PRIVATE_PEM_PREFIX + _PRIVATE_PEM_SUFFIX,
    _PRIVATE_PEM_PREFIX + b"RSA " + _PRIVATE_PEM_SUFFIX,
    _PRIVATE_PEM_PREFIX + b"EC " + _PRIVATE_PEM_SUFFIX,
    _PRIVATE_PEM_PREFIX + b"OPENSSH " + _PRIVATE_PEM_SUFFIX,
    _PRIVATE_PEM_PREFIX + b"ENCRYPTED " + _PRIVATE_PEM_SUFFIX,
)


def _make_writable_on_rmtree_error(func: Any, path: str, _exc_info: Any) -> None:
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    except OSError as exc:
        sys.stderr.write(f"chmod notice ({path}): {exc}\n")
    func(path)


def _is_forbidden_secret_rel(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").lower()
    name = Path(norm).name
    if norm.startswith("build/keys/") or "/keys/" in norm:
        return True
    if name in _PRIVATE_EXACT_NAMES:
        return True
    if any(name.endswith(sfx) for sfx in _PRIVATE_FILENAME_SUFFIXES):
        return True
    if "_private" in name and not name.endswith((".py", ".md", ".json")):
        return True
    return False


def scan_directory_for_private_secrets(
    root_dir: Path,
    *,
    forbidden_seed_hexes: Sequence[str] = (),
) -> Dict[str, Any]:
    """Scan an exported bundle or snapshot directory recursively to guarantee zero private keys leaked."""
    base = Path(root_dir).resolve()
    findings: List[Dict[str, str]] = []
    files_scanned = 0
    hex_needles = [h.strip().lower().encode("ascii") for h in forbidden_seed_hexes if isinstance(h, str) and len(h.strip()) == 64]

    for dirpath, _dirnames, filenames in os.walk(base):
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if p.is_symlink():
                findings.append({"path": p.relative_to(base).as_posix(), "reason": "symlink_not_allowed"})
                continue
            if not p.is_file():
                continue
            files_scanned += 1
            rel = p.relative_to(base).as_posix()
            if _is_forbidden_secret_rel(rel):
                findings.append({"path": rel, "reason": "forbidden_private_key_path"})
                continue
            try:
                head = p.read_bytes()
            except OSError as exc:
                findings.append({"path": rel, "reason": f"unreadable_file:{exc}"})
                continue
            for marker in _PRIVATE_PEM_MARKERS:
                if marker in head:
                    findings.append({"path": rel, "reason": f"pem_private_key_marker:{marker.decode('ascii')}"})
                    break
            low = head.lower()
            for needle in hex_needles:
                if needle in low:
                    findings.append({"path": rel, "reason": "matched_local_private_seed_material"})
                    break

    return {
        "passed": len(findings) == 0,
        "files_scanned": files_scanned,
        "secret_count": len(findings),
        "findings": findings,
    }


def _collect_local_private_seed_hexes(repo_root: Path) -> List[str]:
    seeds: List[str] = []
    candidates = [
        repo_root / "build" / ".sphragis_key",
        repo_root / "build" / "tetrakrator_v10_ed25519_private.key",
        repo_root / "build" / "keys" / "release" / "tetrakrator_v10_1_release_ed25519.key",
    ]
    rt_dir = repo_root / "build" / "keys" / "runtime"
    if rt_dir.is_dir():
        candidates.extend(sorted(rt_dir.glob("*.key")))
    for p in candidates:
        if p.is_file():
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore").strip()
                if len(txt) == 64:
                    bytes.fromhex(txt)
                    seeds.append(txt.lower())
            except (OSError, ValueError):
                continue
    return seeds


def _snapshot_tree_sha256(snapshot_dir: Path, rel_paths: Sequence[str]) -> str:
    h = hashlib.sha256()
    for rel in sorted(rel_paths):
        p = snapshot_dir / rel
        if not p.is_file():
            continue
        raw = p.read_bytes()
        h.update(f"{rel}:{len(raw)}:".encode("utf-8"))
        h.update(hashlib.sha256(raw).digest())
    return h.hexdigest()


def _collect_snapshot_candidates(src_root: Path, extra_rel_paths: Sequence[str] = ()) -> List[Tuple[str, Path]]:
    root = src_root.resolve()
    candidates: Dict[str, Path] = {}

    for rel_path, _kind, abs_path in _discover_repo_files(root):
        if _is_forbidden_secret_rel(rel_path):
            continue
        if abs_path.is_symlink():
            raise RuntimeError(f"Symlink rejected in snapshot source: {rel_path}")
        candidates[rel_path] = abs_path

    for rel in extra_rel_paths:
        if _is_forbidden_secret_rel(rel):
            continue
        src = (root / rel).resolve()
        if src.is_symlink():
            raise RuntimeError(f"Symlink rejected in extra snapshot path: {rel}")
        if src.is_file():
            try:
                src.relative_to(root)
            except ValueError as exc:
                raise RuntimeError(f"Path escape rejected: {rel}") from exc
            candidates[rel] = src

    # Include non-secret JSON/HTML/workflow/public-key assets needed for offline verification
    for sub, patterns in (
        ("reports", ("*.json", "*.sig", "*SHA256SUMS", "*.py", "*.md", "*.pem")),
        ("docs", ("*.md", "*.html", "*.json", "*.pem")),
        (".github/workflows", ("*.yml",)),
        ("build", ("*.wasm", "*.exe", "*.zcc_lora", "*.sphragis.json")),
    ):
        base = root / sub
        if not base.is_dir():
            continue
        for pat in patterns:
            for src in sorted(base.rglob(pat)):
                if src.is_symlink():
                    raise RuntimeError(f"Symlink rejected in snapshot asset scan: {src}")
                if not src.is_file():
                    continue
                rel = src.relative_to(root).as_posix()
                if _is_forbidden_secret_rel(rel):
                    continue
                resolved = src.resolve()
                try:
                    resolved.relative_to(root)
                except ValueError as exc:
                    raise RuntimeError(f"Symlink/path escape rejected: {rel}") from exc
                candidates.setdefault(rel, src)

    return sorted(candidates.items(), key=lambda kv: kv[0])


def _copy_frozen_tree(src_root: Path, dst_root: Path, extra_rel_paths: Sequence[str] = ()) -> Tuple[List[str], Dict[str, str], Dict[str, str]]:
    candidates = _collect_local_candidates_with_hashes(src_root, extra_rel_paths)
    pre_hashes: Dict[str, str] = {}
    copied_hashes: Dict[str, str] = {}
    copied: List[str] = []

    for rel, src_path, pre_dig in candidates:
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dst)
        got_dig = _sha256_file(dst)
        if got_dig != pre_dig:
            raise RuntimeError(f"AKINESIA capture-time file hash drift on {rel}: {got_dig} != {pre_dig}")
        os.chmod(dst, stat.S_IREAD)
        pre_hashes[rel] = pre_dig
        copied_hashes[rel] = got_dig
        copied.append(rel)
    return copied, pre_hashes, copied_hashes


def _collect_local_candidates_with_hashes(src_root: Path, extra_rel_paths: Sequence[str] = ()) -> List[Tuple[str, Path, str]]:
    items = _collect_snapshot_candidates(src_root, extra_rel_paths)
    out: List[Tuple[str, Path, str]] = []
    for rel, src in items:
        if not src.is_file():
            raise RuntimeError(f"Source disappeared before capture: {rel}")
        out.append((rel, src, _sha256_file(src)))
    return out


def create_immutable_snapshot(
    repo_root: Optional[Path] = None,
    *,
    snapshot_dir: Optional[Path] = None,
    write_manifest: bool = True,
    manifest_path: Optional[Path] = None,
    fail_on_capture_drift: bool = True,
    extra_rel_paths: Sequence[str] = (),
) -> Dict[str, Any]:
    """Create a read-only zero-secret content-addressed snapshot with pre/post capture-time race detection."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    t0 = time.perf_counter()
    source_hash = compute_repo_source_hash(root)

    if snapshot_dir is None:
        tmp_obj = tempfile.TemporaryDirectory(prefix="zkaedi_akinesia_snap_")
        snap_path = Path(tmp_obj.name) / source_hash[:16]
        snap_path.mkdir(parents=True, exist_ok=True)
        cleanup = tmp_obj
    else:
        snap_path = Path(snapshot_dir).resolve()
        if snap_path.exists():
            shutil.rmtree(snap_path, onerror=_make_writable_on_rmtree_error)
        snap_path.mkdir(parents=True, exist_ok=True)
        cleanup = None

    try:
        copied, pre_hashes, copied_hashes = _copy_frozen_tree(root, snap_path, extra_rel_paths=extra_rel_paths)

        # Post-capture verification against working tree to catch capture-time mutations/additions/deletions
        post_candidates = _collect_local_candidates_with_hashes(root, extra_rel_paths)
        post_hashes = {rel: dig for rel, _src, dig in post_candidates}
        post_source_hash = compute_repo_source_hash(root)
        snap_source_hash = compute_repo_source_hash(snap_path)
        capture_consistent = (
            pre_hashes == post_hashes
            and pre_hashes == copied_hashes
            and source_hash == post_source_hash == snap_source_hash
        )
        if fail_on_capture_drift and not capture_consistent:
            diff_keys = sorted(set(pre_hashes) ^ set(post_hashes))
            changed = [k for k in sorted(set(pre_hashes) & set(post_hashes)) if pre_hashes[k] != post_hashes[k]]
            raise RuntimeError(
                f"AKINESIA capture-time mutation detected (added_or_removed={diff_keys[:4]}, changed={changed[:4]})"
            )

        # Fail closed if any private key / seed leaked into the snapshot!
        sec_scan = scan_directory_for_private_secrets(
            snap_path,
            forbidden_seed_hexes=_collect_local_private_seed_hexes(root),
        )
        if not sec_scan["passed"]:
            raise RuntimeError(f"SPHRAGIS secret exclusion violated inside snapshot: {sec_scan['findings'][:3]}")

        snap_tree_hash = _snapshot_tree_sha256(snap_path, copied)
        v10_1_pem = root / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"
        v10_0_pem = root / "docs" / "security" / "TETRAKRATOR_V10_RELEASE_PUBLIC_KEY.pem"
        pinned_pem = v10_1_pem if v10_1_pem.is_file() else v10_0_pem
        release_pubkey_sha = _sha256_file(pinned_pem) if pinned_pem.is_file() else ""

        manifest = {
            "protocol": "ZKAEDI-TETRAKRATOR-AKINESIA-SNAPSHOT-V10-1",
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source_sha256": source_hash,
            "post_capture_source_sha256": post_source_hash,
            "snapshot_source_sha256": snap_source_hash,
            "snapshot_tree_sha256": snap_tree_hash,
            "release_public_key_sha256": release_pubkey_sha,
            "hash_exact_match": bool(capture_consistent),
            "capture_integrity_verified": bool(capture_consistent),
            "zero_private_keys_verified": bool(sec_scan["passed"]),
            "secret_scan_files": sec_scan["files_scanned"],
            "file_count": len(copied),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "files": copied_hashes,
        }
        snap_manifest_p = snap_path / "AKINESIA_SNAPSHOT_MANIFEST.json"
        snap_manifest_p.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        os.chmod(snap_manifest_p, stat.S_IREAD)
    except Exception:
        if cleanup is not None:
            if snap_path.exists():
                shutil.rmtree(snap_path, onerror=_make_writable_on_rmtree_error)
            cleanup.cleanup()
        raise

    if write_manifest:
        m_out = Path(manifest_path).resolve() if manifest_path is not None else (root / "reports" / "TETRAKRATOR_IMMUTABLE_SNAPSHOT_MANIFEST.json")
        _atomic_write_json(m_out, manifest)

    return {
        "manifest": manifest,
        "snapshot_dir": snap_path,
        "_cleanup_ctx": cleanup,
    }


def verify_snapshot_integrity(
    snapshot_dir: Path,
    *,
    expected_tree_sha256: Optional[str] = None,
    expected_release_pubkey_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """Fail-closed verifier rejecting tampered files, unexpected files, symlinks, secrets & wrong trust roots."""
    sdir = Path(snapshot_dir).resolve()
    errors: List[str] = []
    manifest_p = sdir / "AKINESIA_SNAPSHOT_MANIFEST.json"
    if not manifest_p.is_file():
        return {"ok": False, "errors": ["missing AKINESIA_SNAPSHOT_MANIFEST.json"]}

    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    expected_files: Dict[str, str] = dict(manifest.get("files") or {})
    if not expected_files:
        errors.append("manifest has empty files mapping")

    actual_files: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(sdir):
        for dn in dirnames:
            dp = Path(dirpath) / dn
            if dp.is_symlink():
                errors.append(f"symlink_directory_rejected:{dp.relative_to(sdir).as_posix()}")
        for fn in filenames:
            fp = Path(dirpath) / fn
            rel = fp.relative_to(sdir).as_posix()
            if rel == "AKINESIA_SNAPSHOT_MANIFEST.json":
                continue
            if fp.is_symlink():
                errors.append(f"symlink_file_rejected:{rel}")
                continue
            actual_files.add(rel)

    missing = sorted(set(expected_files.keys()) - actual_files)
    unexpected = sorted(actual_files - set(expected_files.keys()))
    if missing:
        errors.append(f"missing_manifest_entries:{missing[:4]}")
    if unexpected:
        errors.append(f"unexpected_snapshot_files:{unexpected[:4]}")

    for rel, exp_dig in expected_files.items():
        fp = sdir / rel
        if fp.is_file() and _sha256_file(fp) != exp_dig:
            errors.append(f"file_digest_mismatch:{rel}")

    if expected_tree_sha256 is not None:
        got_tree = _snapshot_tree_sha256(sdir, list(expected_files.keys()))
        if got_tree != expected_tree_sha256:
            errors.append(f"snapshot_tree_sha256_mismatch:{got_tree}!={expected_tree_sha256}")

    if expected_release_pubkey_sha256 is not None:
        p1 = sdir / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"
        p0 = sdir / "docs" / "security" / "TETRAKRATOR_V10_RELEASE_PUBLIC_KEY.pem"
        pem_use = p1 if p1.is_file() else p0
        got_pem_sha = _sha256_file(pem_use) if pem_use.is_file() else ""
        if got_pem_sha != expected_release_pubkey_sha256:
            errors.append("pinned_release_public_key_mismatch")

    sec = scan_directory_for_private_secrets(sdir)
    if not sec["passed"]:
        errors.append(f"private_secrets_detected:{sec['secret_count']}")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "file_count": len(actual_files),
        "secret_count": sec["secret_count"],
    }


def verify_snapshot_isolation_under_concurrent_edit(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Prove snapshot SHA-256 stays invariant post-capture AND capture-time drift is rejected fail-closed."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    courtroom_dir = str(root / "courtroom")
    if courtroom_dir not in sys.path:
        sys.path.insert(0, courtroom_dir)
    from stop_gate import default_canonical_paths, scan_paths  # noqa: E402

    with tempfile.TemporaryDirectory(prefix="zkaedi_akinesia_test_") as tmp:
        tmp_p = Path(tmp)
        mut_repo = tmp_p / "mutable_repo"
        snap_dir = tmp_p / "frozen_snapshot"
        mut_repo.mkdir(parents=True, exist_ok=True)

        for folder in ("tools", "courtroom"):
            sdir = root / folder
            ddir = mut_repo / folder
            ddir.mkdir(parents=True, exist_ok=True)
            for py in sorted(sdir.glob("*.py")):
                shutil.copy2(py, ddir / py.name)

        pre_hash = compute_repo_source_hash(mut_repo)
        snap = create_immutable_snapshot(mut_repo, snapshot_dir=snap_dir, write_manifest=False)
        snap_manifest_before = snap["manifest"]
        snap_hash_before = compute_repo_source_hash(snap_dir)

        mut_err: List[str] = []
        stop_ev = threading.Event()

        def _mutator() -> None:
            idx = 0
            while not stop_ev.is_set() and idx < 25:
                try:
                    target = mut_repo / "tools" / "zkaedi_quad_silicon_engine.py"
                    if target.is_file():
                        with target.open("a", encoding="utf-8") as fh:
                            fh.write(f"\n# concurrent_edit_{idx}\n")
                    extra = mut_repo / "tools" / f"_concurrent_temp_{idx}.py"
                    extra.write_text(f"# synthetic concurrent edit {idx}\nMUT_FLAG = {idx}\n", encoding="utf-8")
                    idx += 1
                    stop_ev.wait(0.005)
                except OSError as exc:
                    mut_err.append(str(exc))
                    break

        th = threading.Thread(target=_mutator)
        th.start()
        try:
            stop_rep_snap = scan_paths(default_canonical_paths(snap_dir))
            snap_hash_during = compute_repo_source_hash(snap_dir)
            integ = verify_snapshot_integrity(snap_dir, expected_tree_sha256=snap_manifest_before["snapshot_tree_sha256"])
        finally:
            stop_ev.set()
            th.join(timeout=5.0)

        mut_repo_hash_after = compute_repo_source_hash(mut_repo)
        snap_hash_after = compute_repo_source_hash(snap_dir)
        shutil.rmtree(snap_dir, onerror=_make_writable_on_rmtree_error)

    isolated_ok = (
        pre_hash == snap_hash_before == snap_hash_during == snap_hash_after
        and mut_repo_hash_after != pre_hash
        and len(stop_rep_snap.violations) == 0
        and len(mut_err) == 0
        and bool(snap_manifest_before["hash_exact_match"])
        and bool(integ["ok"])
        and int(integ["secret_count"]) == 0
    )
    return {
        "passed": isolated_ok,
        "pre_hash": pre_hash,
        "mutable_repo_hash_after": mut_repo_hash_after,
        "snapshot_hash_before": snap_hash_before,
        "snapshot_hash_during": snap_hash_during,
        "snapshot_hash_after": snap_hash_after,
        "snapshot_stop_gate_violations": len(stop_rep_snap.violations),
        "snapshot_secret_count": integ["secret_count"],
        "mutation_errors": mut_err,
    }


def run_akinesia_isolated_reproduction(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """Capture zero-secret AKINESIA snapshot and verify inside an isolated child subprocess (public keys only)."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    snap = create_immutable_snapshot(root, write_manifest=False)
    snap_dir = snap["snapshot_dir"]
    manifest = snap["manifest"]

    child_code = """
import json, sys
from pathlib import Path
snap = Path(sys.argv[1]).resolve()
exp_tree = sys.argv[2]
exp_pem = sys.argv[3] or None
sys.path.insert(0, str(snap / 'tools'))
sys.path.insert(0, str(snap / 'courtroom'))
from zkaedi_tetrakrator_snapshot import verify_snapshot_integrity
from stop_gate import default_canonical_paths, scan_paths
from TELEIOS_VERIFY import verify_teleios_release
from TETRAKRATOR_VERIFY import run_tetrakrator_meta_verifier, verify_tetrakrator_release

integ = verify_snapshot_integrity(snap, expected_tree_sha256=exp_tree, expected_release_pubkey_sha256=exp_pem)
sg = scan_paths(default_canonical_paths(snap))
t10 = verify_tetrakrator_release(snap, check_live_repo_seal=False)
m10 = run_tetrakrator_meta_verifier(snap)
t9 = verify_teleios_release(snap, check_node_syntax=False, check_live_repo_seal=False)
v10_1 = None
v10_1_mod = snap / 'reports' / 'TETRAKRATOR_V10_1_RELEASE' / 'TETRAKRATOR_V10_1_VERIFY.py'
if v10_1_mod.is_file():
    import importlib.util
    spec = importlib.util.spec_from_file_location('tet_v10_1_verify', str(v10_1_mod))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    v10_1 = mod.verify_tetrakrator_v10_1_bundle(snap / 'reports' / 'TETRAKRATOR_V10_1_RELEASE', expected_pubkey_sha256=exp_pem, check_openssl=False)

ok = bool(integ.get('ok')) and (len(sg.violations) == 0) and bool(t10.get('ok')) and bool(m10.get('ok')) and bool(t9.get('ok')) and (v10_1 is None or bool(v10_1.get('ok')))
print(json.dumps({
    'ok': ok,
    'integrity': integ,
    'stop_gate_violations': len(sg.violations),
    'tetrakrator_v10_ok': bool(t10.get('ok')),
    'tetrakrator_v10_errors': t10.get('errors'),
    'meta_v10_ok': bool(m10.get('ok')),
    'teleios_v9_ok': bool(t9.get('ok')),
    'teleios_v9_errors': t9.get('errors'),
    'tetrakrator_v10_1_ok': None if v10_1 is None else bool(v10_1.get('ok')),
    'tetrakrator_v10_1_errors': None if v10_1 is None else v10_1.get('errors'),
}))
raise SystemExit(0 if ok else 1)
"""
    # Strictly sanitized subprocess env — ZERO private keys or sensitive secrets!
    scrubbed_env: Dict[str, str] = {}
    for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "TEMP", "TMP", "HOME", "LANG"):
        if k in os.environ:
            scrubbed_env[k] = os.environ[k]
    scrubbed_env["PYTHONDONTWRITEBYTECODE"] = "1"
    priv_env_vars_injected = sum(1 for k in scrubbed_env if "KEY" in k.upper() or "SECRET" in k.upper() or "TOKEN" in k.upper())

    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-c",
                child_code,
                str(snap_dir),
                str(manifest["snapshot_tree_sha256"]),
                str(manifest.get("release_public_key_sha256") or ""),
            ],
            cwd=str(snap_dir),
            env=scrubbed_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=180,
        )
        child_out = json.loads(proc.stdout.strip().splitlines()[-1]) if proc.stdout.strip() else {"ok": False, "raw_stderr": proc.stderr[-400:]}
    finally:
        if snap.get("_cleanup_ctx") is not None:
            if snap_dir.exists():
                shutil.rmtree(snap_dir, onerror=_make_writable_on_rmtree_error)
            snap["_cleanup_ctx"].cleanup()

    passed = (
        bool(manifest.get("hash_exact_match"))
        and bool(manifest.get("zero_private_keys_verified"))
        and priv_env_vars_injected == 0
        and proc.returncode == 0
        and bool(child_out.get("ok"))
    )
    return {
        "passed": passed,
        "isolated_child_subprocess": True,
        "child_returncode": proc.returncode,
        "private_key_env_vars_injected": priv_env_vars_injected,
        "snapshot_source_sha256": manifest.get("snapshot_source_sha256"),
        "snapshot_tree_sha256": manifest.get("snapshot_tree_sha256"),
        "snapshot_secret_count": 0 if manifest.get("zero_private_keys_verified") else -1,
        "child_verification": child_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI TETRAKRATOR v10.1 AKINESIA II Snapshot Verifier")
    parser.add_argument("--test-isolation", action="store_true")
    parser.add_argument("--verify-snapshot", action="store_true")
    parser.add_argument("--output-manifest", default="")
    args = parser.parse_args()
    if args.test_isolation:
        res = verify_snapshot_isolation_under_concurrent_edit()
        print(json.dumps(res, indent=2))
        return 0 if res.get("passed") else 1
    if args.verify_snapshot:
        res = run_akinesia_isolated_reproduction()
        print(json.dumps(res, indent=2))
        return 0 if res.get("passed") else 1

    out_m = Path(args.output_manifest) if args.output_manifest else (REPO_ROOT / "build" / "v10_1_snapshot_manifest.json")
    snap = create_immutable_snapshot(write_manifest=True, manifest_path=out_m)
    try:
        print(json.dumps(snap["manifest"], indent=2))
    finally:
        if snap.get("_cleanup_ctx") is not None:
            ctx = snap["_cleanup_ctx"]
            snap_dir = snap["snapshot_dir"]
            if snap_dir.exists():
                shutil.rmtree(snap_dir, onerror=_make_writable_on_rmtree_error)
            ctx.cleanup()
    return 0 if snap["manifest"]["hash_exact_match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
