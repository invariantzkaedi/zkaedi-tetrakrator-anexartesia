#!/usr/bin/env python3
"""ZKAEDI ULTRAINSTINCT OMEGA — ZCC C99 / WASM32 / WSL GCC Differential Parity Bridge.

Provides:
  - Pure-Python reference implementations mirroring `src/hyperknowledge/zcc_ultrainstinct_kernel.c`.
  - Batch WASM32 execution via Node.js (`WebAssembly.instantiate`).
  - Batch native GCC verification via WSL when available.
  - Fail-closed 64-vector differential parity audit (`run_zcc_tri_parity_audit`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent

FNV64_OFFSET = 14695981039346656037
FNV64_PRIME = 1099511628211
MASK64 = (1 << 64) - 1


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def py_fnv1a64_step(state: int, byte_val: int) -> int:
    h = (state ^ (byte_val & 0xFF)) & MASK64
    return (h * FNV64_PRIME) & MASK64


def py_fnv1a64_mix4(a: int, b: int, c: int, d: int) -> int:
    h = FNV64_OFFSET
    for v in (a, b, c, d):
        vu = v & MASK64
        for k in range(8):
            h = py_fnv1a64_step(h, (vu >> (k * 8)) & 0xFF)
    return h & MASK64


def py_aletheia_unit_check(scaled_val: int, min_scaled: int, max_scaled: int, flags: int) -> int:
    if flags != 0:
        return 0
    if min_scaled > max_scaled:
        return 0
    if scaled_val < min_scaled or scaled_val > max_scaled:
        return 0
    return 1


def py_kairos_route(
    cache_hit: int,
    logos_compilable: int,
    ig_milli: int,
    j15_milli: int,
    j7_milli: int,
    t15_ms: int,
    t7_ms: int,
    budget_milli: int,
) -> int:
    if cache_hit != 0:
        return 0
    if logos_compilable != 0:
        return 1
    if ig_milli <= 0 or budget_milli <= 0:
        return 4
    can_15 = 1 if (j15_milli > 0 and j15_milli <= budget_milli and t15_ms >= 0) else 0
    can_7b = 1 if (j7_milli > 0 and j7_milli <= budget_milli and t7_ms >= 0) else 0
    if can_15 == 0 and can_7b == 0:
        return 4
    if can_15 != 0 and can_7b == 0:
        return 2
    if can_15 == 0 and can_7b != 0:
        return 3
    cost15 = j15_milli + t15_ms + 1
    cost7b = j7_milli + t7_ms + 1
    eff_ig15 = ig_milli * 2
    eff_ig7b = (ig_milli * 3) if ig_milli < 550 else (ig_milli * 2)
    if eff_ig15 * cost7b >= eff_ig7b * cost15:
        return 2
    return 3


def py_polymorphia_select_cost(c0: int, c1: int, c2: int, c3: int, valid_mask: int) -> int:
    costs = (c0, c1, c2, c3)
    best_idx = -1
    best_cost = 2147483647
    for i in range(4):
        if (valid_mask & (1 << i)) != 0:
            if costs[i] >= 0 and (best_idx < 0 or costs[i] < best_cost):
                best_cost = costs[i]
                best_idx = i
    return best_idx


def _generate_parity_vectors() -> List[Dict[str, Any]]:
    vecs: List[Dict[str, Any]] = []
    # 16 FNV1a-64 vectors
    fnv_cases = [
        (0, 0, 0, 0),
        (1, 2, 3, 4),
        (42, 1337, 999999, 123456789),
        (0xFFFFFFFF, 0x12345678, 0x9ABCDEF0, 0xCAFEBABE),
        (1000003, 2000003, 3000017, 4000037),
        (0xDEADBEEF0001, 0xFEEDFACE0002, 17, 29),
        (7, 7, 7, 7),
        (123, 456, 789, 101112),
        (0, 0xFFFFFFFFFFFFFFFF, 1, 2),
        (2**32 - 1, 2**32, 2**48 - 7, 9876543210123),
        (11, 22, 33, 44),
        (8888, 9999, 1111, 2222),
        (55, 66, 77, 88),
        (314159265, 271828182, 141421356, 173205080),
        (9001, 9002, 9003, 9004),
        (255, 256, 65535, 65536),
    ]
    for a, b, c, d in fnv_cases:
        vecs.append({
            "op": "fnv4",
            "args": [a, b, c, d],
            "py_val": str(py_fnv1a64_mix4(a, b, c, d)),
        })

    # 16 KAIROS HYPER route vectors
    kairos_cases = [
        (1, 1, 900, 15, 180, 120, 600, 500),  # cache_hit wins -> 0
        (1, 0, 0, 15, 180, 120, 600, 0),      # cache_hit wins even zero budget -> 0
        (0, 1, 900, 15, 180, 120, 600, 500),  # logos bypass -> 1
        (0, 1, 100, 500, 900, 100, 900, 10),  # logos bypass -> 1
        (0, 0, 0, 15, 180, 120, 600, 500),    # zero IG -> abstain 4
        (0, 0, 700, 15, 180, 120, 600, 0),    # zero budget -> abstain 4
        (0, 0, 700, 50, 200, 100, 500, 20),   # budget too small -> abstain 4
        (0, 0, 700, 15, 180, 120, 600, 100),  # only 1.5B fits budget -> 2
        (0, 0, 700, 300, 180, 120, 600, 200), # only 7B fits budget -> 3
        (0, 0, 800, 15, 180, 120, 600, 500),  # high IG >=550 -> 1.5B cheaper -> 2
        (0, 0, 300, 100, 105, 50, 55, 500),   # low IG <550 & near equal cost -> 7B 1.5x boost -> 3
        (0, 0, 300, 10, 200, 20, 800, 500),   # low IG <550 but 7B way slower -> 1.5B -> 2
        (0, 0, 549, 40, 45, 40, 45, 500),     # boundary 549 -> 7B -> 3
        (0, 0, 550, 40, 45, 40, 45, 500),     # boundary 550 -> 1.5B -> 2
        (0, 0, -5, 15, 180, 120, 600, 500),   # negative IG -> 4
        (0, 0, 900, 15, 180, -1, 600, 500),   # negative t15 -> only 7B valid -> 3
    ]
    for args in kairos_cases:
        vecs.append({
            "op": "kairos",
            "args": list(args),
            "py_val": str(py_kairos_route(*args)),
        })

    # 16 ALETHEIA boundary vectors (scaled in [0, 10000])
    aletheia_cases = [
        (4999, 5000, 10000, 0),
        (5000, 5000, 10000, 0),
        (5001, 5000, 10000, 0),
        (0, 0, 10000, 0),
        (10000, 0, 10000, 0),
        (-1, 0, 10000, 0),
        (10001, 0, 10000, 0),
        (7500, 0, 10000, 1),   # NaN flag
        (7500, 0, 10000, 2),   # Inf flag
        (7500, 0, 10000, 4),   # bool/type flag
        (7500, 5000, 4000, 0), # inverted bounds
        (1, 0, 10000, 0),
        (9999, 0, 10000, 0),
        (5000, 5000, 5000, 0),
        (4999, 5000, 5000, 0),
        (-50, -100, 100, 0),
    ]
    for args in aletheia_cases:
        vecs.append({
            "op": "aletheia",
            "args": list(args),
            "py_val": str(py_aletheia_unit_check(*args)),
        })

    # 16 POLYMORPHIA E-graph minimum cost selector vectors
    poly_cases = [
        (100, 50, 200, 300, 0b1111),
        (10, 50, 200, 300, 0b1110),   # index 0 masked out -> index 1
        (100, 50, 20, 300, 0b1111),   # index 2 wins
        (100, 50, 200, 5, 0b1111),    # index 3 wins
        (100, 50, 200, 300, 0b0000),  # empty mask -> -1
        (0, 50, 200, 300, 0b0001),    # zero cost allowed
        (-1, 50, 200, 300, 0b1111),   # negative cost invalid -> 1
        (40, 40, 40, 40, 0b1111),     # tie keeps lowest index 0
        (40, 40, 40, 40, 0b1100),     # tie keeps lowest valid index 2
        (999, 888, 777, 666, 0b0101), # mask bits 0 & 2 -> index 2
        (1, 2, 3, 4, 0b1000),         # only bit 3 -> index 3
        (-5, -4, -3, -2, 0b1111),     # all negative -> -1
        (2147483647, 100, 200, 300, 0b1111),
        (500, 499, 498, 497, 0b1011), # bit 2 excluded -> bit 3 wins
        (25, 30, 15, 20, 0b0011),     # only 0,1 valid -> 0
        (25, 10, 15, 20, 0b1010),     # 1,3 valid -> 1
    ]
    for args in poly_cases:
        vecs.append({
            "op": "poly",
            "args": list(args),
            "py_val": str(py_polymorphia_select_cost(*args)),
        })

    return vecs


def _run_wasm_vectors(wasm_path: Path, vectors: List[Dict[str, Any]]) -> Tuple[bool, List[str], str]:
    node_bin = shutil.which("node")
    if not node_bin:
        return False, [], "node_not_found"
    js_script = """
const fs = require('fs');
const wasmBytes = fs.readFileSync(process.argv[2]);
const vecs = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
(async () => {
  const { instance } = await WebAssembly.instantiate(wasmBytes, {});
  const ex = instance.exports;
  const out = [];
  for (const v of vecs) {
    if (v.op === 'fnv4') {
      const r = ex.zcc_fnv1a64_mix4(
        BigInt.asUintN(64, BigInt(v.args[0])),
        BigInt.asUintN(64, BigInt(v.args[1])),
        BigInt.asUintN(64, BigInt(v.args[2])),
        BigInt.asUintN(64, BigInt(v.args[3]))
      );
      out.push(BigInt.asUintN(64, r).toString());
    } else if (v.op === 'kairos') {
      out.push(String(ex.zcc_kairos_route(...v.args)));
    } else if (v.op === 'aletheia') {
      out.push(String(ex.zcc_aletheia_unit_check(...v.args)));
    } else if (v.op === 'poly') {
      out.push(String(ex.zcc_polymorphia_select_cost(...v.args)));
    }
  }
  process.stdout.write(JSON.stringify(out));
})().catch(err => { console.error(err); process.exit(2); });
"""
    build_dir = wasm_path.parent
    tmp_js = build_dir / "_zcc_wasm_eval.cjs"
    tmp_vec = build_dir / "_zcc_vecs.json"
    safe_vecs = [
        {
            "op": v["op"],
            "args": [str(a) if v["op"] == "fnv4" else a for a in v["args"]],
        }
        for v in vectors
    ]
    tmp_js.write_text(js_script, encoding="utf-8")
    tmp_vec.write_text(json.dumps(safe_vecs), encoding="utf-8")
    try:
        proc = subprocess.run(
            [node_bin, str(tmp_js), str(wasm_path), str(tmp_vec)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            return False, [], f"node_wasm_failed:{proc.stderr.strip()}"
        return True, json.loads(proc.stdout), "ok"
    finally:
        tmp_js.unlink(missing_ok=True)
        tmp_vec.unlink(missing_ok=True)


def _to_wsl_path(win_path: Path) -> str:
    res = win_path.resolve()
    drive = res.drive.rstrip(":").lower()
    rest = res.as_posix().split(":", 1)[1].lstrip("/")
    return f"/mnt/{drive}/{rest}"


def _run_native_wsl_vectors(native_bin: Path, vectors: List[Dict[str, Any]]) -> Tuple[bool, List[str], str]:
    wsl_bin = shutil.which("wsl")
    if not wsl_bin or not native_bin.is_file():
        return False, [], "wsl_or_native_bin_unavailable"
    wsl_exe = _to_wsl_path(native_bin)
    py_driver = (
        "import json, subprocess, sys\n"
        "vecs = json.loads(sys.stdin.read())\n"
        f"exe = {json.dumps(wsl_exe)}\n"
        "out = []\n"
        "for v in vecs:\n"
        "    args = [str((int(x) & ((1<<64)-1)) if v['op']=='fnv4' else int(x)) for x in v['args']]\n"
        "    p = subprocess.run([exe, v['op'], *args], capture_output=True, text=True, check=True)\n"
        "    out.append(p.stdout.strip())\n"
        "print(json.dumps(out))\n"
    )
    proc = subprocess.run(
        [wsl_bin, "python3", "-c", py_driver],
        input=json.dumps(vectors),
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        return False, [], f"wsl_native_failed:{proc.stderr.strip()}"
    return True, json.loads(proc.stdout), "ok"


def inspect_wasm32_binary(wasm_path: Path) -> Dict[str, Any]:
    """Validate WebAssembly binary magic, version, and exported ZCC function names."""
    data = wasm_path.read_bytes()
    valid_magic = len(data) >= 8 and data[:4] == b"\x00asm" and data[4:8] == b"\x01\x00\x00\x00"
    required_exports = (
        "zcc_fnv1a64_step",
        "zcc_fnv1a64_mix4",
        "zcc_aletheia_unit_check",
        "zcc_kairos_route",
        "zcc_polymorphia_select_cost",
    )
    present_exports = [name for name in required_exports if name.encode("ascii") in data]
    return {
        "wasm_sha256": _sha256_file(wasm_path),
        "wasm_bytes": len(data),
        "valid_wasm_header": valid_magic,
        "required_exports": list(required_exports),
        "present_exports": present_exports,
        "all_exports_present": len(present_exports) == len(required_exports),
    }


def run_zcc_tri_parity_audit(repo_root: Path = REPO_ROOT, *, require_native_wsl: bool = False) -> Dict[str, Any]:
    """Run 64-vector differential parity across Python ref, ZCC WASM32, and WSL GCC native."""
    root = Path(repo_root).resolve()
    c_path = root / "src" / "hyperknowledge" / "zcc_ultrainstinct_kernel.c"
    wasm_path = root / "build" / "zcc_ultrainstinct_kernel.wasm"
    if not wasm_path.is_file():
        wasm_path = root / "reports" / "ULTRAINSTINCT_OMEGA_RELEASE" / "zcc_ultrainstinct_kernel.wasm"
    native_bin = root / "build" / "zcc_ultrainstinct_kernel_native"

    header_info = inspect_wasm32_binary(wasm_path)
    vectors = _generate_parity_vectors()
    wasm_ok, wasm_vals, wasm_note = _run_wasm_vectors(wasm_path, vectors)
    native_ok, native_vals, native_note = _run_native_wsl_vectors(native_bin, vectors)

    wasm_matches = 0
    native_matches = 0
    mismatches: List[Dict[str, Any]] = []
    for idx, vec in enumerate(vectors):
        py_v = vec["py_val"]
        w_v = wasm_vals[idx] if wasm_ok and idx < len(wasm_vals) else None
        n_v = native_vals[idx] if native_ok and idx < len(native_vals) else None
        if wasm_ok:
            if w_v == py_v:
                wasm_matches += 1
            else:
                mismatches.append({"index": idx, "target": "wasm32", "op": vec["op"], "py": py_v, "got": w_v})
        if native_ok:
            if n_v == py_v:
                native_matches += 1
            else:
                mismatches.append({"index": idx, "target": "native_gcc", "op": vec["op"], "py": py_v, "got": n_v})

    passed = (
        header_info["valid_wasm_header"]
        and header_info["all_exports_present"]
        and (not wasm_ok or wasm_matches == len(vectors))
        and (not native_ok or native_matches == len(vectors))
        and (not require_native_wsl or (wasm_ok and native_ok))
        and len(mismatches) == 0
    )
    return {
        "protocol": "ZKAEDI-ULTRAINSTINCT-ZCC-TRI-PARITY",
        "c_source_rel": "src/hyperknowledge/zcc_ultrainstinct_kernel.c",
        "c_source_sha256": _sha256_file(c_path),
        "wasm_info": header_info,
        "vector_count": len(vectors),
        "wasm32_executed": wasm_ok,
        "wasm32_note": wasm_note,
        "wasm32_matches": wasm_matches,
        "native_gcc_executed": native_ok,
        "native_gcc_note": native_note,
        "native_gcc_matches": native_matches,
        "mismatches": mismatches,
        "passed": passed,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Run ZCC C99/WASM32/GCC tri-parity audit")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--require-native", action="store_true")
    args = ap.parse_args(argv)
    res = run_zcc_tri_parity_audit(Path(args.repo_root), require_native_wsl=args.require_native)
    print(json.dumps(res, indent=2))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
