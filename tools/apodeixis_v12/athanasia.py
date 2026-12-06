"""APODEIXIS OMEGA (v12.0.0) — ATHANASIA XII Transitive Dependency Freeze & 8-Predecessor Verification."""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

TOOLS_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from apodeixis_v12.contracts import freeze_dependencies, safe_relative  # noqa: E402
from zkaedi_logos_ed25519 import spki_pem_to_public_key, verify_ed25519  # noqa: E402

PREDECESSORS_8: Tuple[Tuple[str, str], ...] = (
    ("apodosis_v11_0_0", "APODOSIS_RELEASE"),
    ("philoponos_v7_0", "PHILOPONOS_RELEASE"),
    ("philoponos_v7_1", "PHILOPONOS_V7_1_PATCH"),
    ("philoponos_v7_2", "PHILOPONOS_V7_2_STAGE0"),
    ("epistemokrator_v8_0", "EPISTEMOKRATOR_V8_RELEASE"),
    ("ultrainstinct_v9_0", "ULTRAINSTINCT_OMEGA_RELEASE"),
    ("pantognosis_v10_0", "PANTOGNOSIS_OMEGA_RELEASE"),
    ("alethinos_v11_0", "ALETHINOS_OMEGA_RELEASE"),
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def discover_transitive_dependency_closure(
    repo_root: Path,
    entrypoints: Sequence[str],
    *,
    extra_static_assets: Sequence[str] = (),
    include_loaded_modules: bool = False,
) -> List[str]:
    """Compute sorted relative-path closure combining recursive AST imports + optional traced runtime modules."""
    root = Path(repo_root).resolve()
    seen_py: Set[str] = set()
    queue: List[str] = [p for p in entrypoints if p.endswith(".py")]

    def _try_resolve_module(mod_path: str) -> List[str]:
        found: List[str] = []
        dotted = mod_path.replace(".", "/")
        for base in ("tools", "courtroom", "src", "tests"):
            for cand in (
                f"{base}/{dotted}.py",
                f"{base}/{dotted}/__init__.py",
                f"{dotted}.py",
                f"{dotted}/__init__.py",
            ):
                if safe_relative(cand) and (root / cand).is_file():
                    found.append(cand)
            pkg = dotted.split("/")[0]
            init_c = f"{base}/{pkg}/__init__.py"
            if safe_relative(init_c) and (root / init_c).is_file():
                found.append(init_c)
        return found

    while queue:
        cur = queue.pop(0)
        if cur in seen_py:
            continue
        if not safe_relative(cur):
            continue
        fp = root / cur
        if not fp.is_file():
            continue
        seen_py.add(cur)
        try:
            tree = ast.parse(fp.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        mods: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    mods.append(a.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.append(node.module)
                # Handle `from pkg import submod`
                for a in node.names:
                    mods.append(f"{node.module}.{a.name}")
        for m in mods:
            for cand in _try_resolve_module(m):
                if cand not in seen_py:
                    queue.append(cand)

    if include_loaded_modules:
        for mod in list(sys.modules.values()):
            mfile = getattr(mod, "__file__", None)
            if not mfile:
                continue
            try:
                rel = Path(mfile).resolve().relative_to(root).as_posix()
            except ValueError:
                continue
            if safe_relative(rel) and rel.endswith(".py") and (root / rel).is_file():
                if not rel.startswith(("build/", "reports/")):
                    seen_py.add(rel)

    all_paths: Set[str] = set(seen_py)
    for asset in extra_static_assets:
        if safe_relative(asset) and (root / asset).is_file():
            all_paths.add(asset)
    return sorted(all_paths)


def verify_all_8_predecessors_strict(repo_root: Path) -> Dict[str, Dict[str, Any]]:
    """ATHANASIA XII: fail-closed 100% payload & Ed25519 verification across ALL 8 immutable predecessors."""
    root = Path(repo_root).resolve()
    out: Dict[str, Dict[str, Any]] = {}
    for key, rel_dir_name in PREDECESSORS_8:
        pdir = root / "reports" / rel_dir_name
        sums_p = pdir / "SHA256SUMS"
        sig_p = pdir / "SHA256SUMS.sig"
        pem_p = pdir / "RELEASE_PUBLIC_KEY.pem"
        if not pem_p.is_file():
            pem_p = root / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"
        if not (sums_p.is_file() and sig_p.is_file() and pem_p.is_file()):
            raise RuntimeError(f"ATHANASIA_XII predecessor missing signature/manifest/pem: {rel_dir_name}")
        sums_bytes = sums_p.read_bytes()
        pub32 = spki_pem_to_public_key(pem_p.read_text(encoding="utf-8"))
        if not verify_ed25519(pub32, sums_bytes, sig_p.read_bytes()):
            raise RuntimeError(f"ATHANASIA_XII predecessor invalid Ed25519 signature: {rel_dir_name}")

        verified = 0
        for ln in sums_bytes.decode("utf-8").splitlines():
            if not ln.strip():
                continue
            hx, rrel = ln.split(None, 1)
            rrel_n = rrel.strip().replace("\\", "/")
            if not safe_relative(rrel_n):
                raise RuntimeError(f"ATHANASIA_XII unsafe predecessor path: {rel_dir_name}/{rrel_n}")
            rfp = pdir / rrel_n
            if not rfp.is_file() or rfp.is_symlink():
                raise RuntimeError(f"ATHANASIA_XII missing or symlink predecessor payload: {rel_dir_name}/{rrel_n}")
            if _sha256_file(rfp) != hx:
                raise RuntimeError(f"ATHANASIA_XII predecessor hash mismatch: {rel_dir_name}/{rrel_n}")
            verified += 1
        out[key] = {
            "name": rel_dir_name,
            "authenticated": True,
            "full_payload_verified": True,
            "files_verified": verified,
            "missing_files": 0,
            "sha256sums_sha256": _sha256_file(sums_p),
            "sig_sha256": _sha256_file(sig_p),
            "public_key_pem_sha256": _sha256_file(pem_p),
        }
    return out


def run_athanasia_xii_mutation_controls() -> Dict[str, Any]:
    """Verify 100% mutation detection on `freeze_dependencies` across source, binary, traversal, and collision cases."""
    controls: List[Tuple[str, bool]] = []
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "tools").mkdir()
        (root / "src").mkdir()
        f1 = root / "tools" / "engine.py"
        f2 = root / "src" / "kernel.bin"
        f1.write_text("VALUE = 1\n", encoding="utf-8")
        f2.write_bytes(b"\x00\x01\x02\x03")
        base = freeze_dependencies(root, ["tools/engine.py", "src/kernel.bin"])

        # 1. Source edit detected
        f1.write_text("VALUE = 2\n", encoding="utf-8")
        mut1 = freeze_dependencies(root, ["tools/engine.py", "src/kernel.bin"])
        controls.append(("source_mutation_detected", mut1 != base))

        # 2. Binary edit detected
        f2.write_bytes(b"\x00\x01\x02\x04")
        mut2 = freeze_dependencies(root, ["tools/engine.py", "src/kernel.bin"])
        controls.append(("binary_mutation_detected", mut2 != mut1))

        # 3. Path traversal rejected
        trav_ok = False
        try:
            freeze_dependencies(root, ["../outside.py"])
        except ValueError:
            trav_ok = True
        controls.append(("traversal_rejected", trav_ok))

        # 4. Windows reserved name rejected
        res_ok = False
        try:
            freeze_dependencies(root, ["tools/CON.py"])
        except ValueError:
            res_ok = True
        controls.append(("windows_reserved_rejected", res_ok))

        # 5. Case/NFC duplicate rejected
        dup_ok = False
        try:
            freeze_dependencies(root, ["tools/engine.py", "tools/Engine.py"])
        except ValueError:
            dup_ok = True
        controls.append(("case_collision_rejected", dup_ok))

    passed = sum(1 for _n, ok in controls if ok)
    return {
        "protocol": "ZKAEDI-ATHANASIA-XII-FREEZE-CONTROLS",
        "passed_controls": passed,
        "total_controls": len(controls),
        "all_passed": (passed == len(controls)),
        "details": [{"control": n, "passed": ok} for n, ok in controls],
    }
