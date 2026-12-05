#!/usr/bin/env python3
"""ZKAEDI PANTOGNOSIS OMEGA v10.0.0 — Polyglot ZCC WASM32 + UBSan C99 Differential Bridge.

Closes P1-01 (overflow-free KAIROS), P1-02 (strict CLI integer parsing), and P1-03 (never
claiming executed parity when a runtime was skipped, plus full WASM binary Export Section LEB128 parsing).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent

FNV64_OFFSET = 14695981039346656037
FNV64_PRIME = 1099511628211
MASK64 = (1 << 64) - 1

REQUIRED_EXPORTS: Tuple[str, ...] = (
    "zcc_fnv1a64_step",
    "zcc_fnv1a64_mix4",
    "zcc_aletheia_unit_check",
    "zcc_kairos_route",
    "zcc_polymorphia_select_cost",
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


def parse_wasm_export_section(wasm_path: Path) -> Dict[str, Any]:
    """Parse real WebAssembly binary sections (magic, version, Section 7 export table & Section 10 code)."""
    data = wasm_path.read_bytes()
    valid_magic = len(data) >= 8 and data[:4] == b"\x00asm" and data[4:8] == b"\x01\x00\x00\x00"
    if not valid_magic:
        return {
            "wasm_sha256": _sha256_file(wasm_path),
            "wasm_bytes": len(data),
            "valid_wasm_header": False,
            "export_section_found": False,
            "code_section_found": False,
            "exported_functions": [],
            "missing_exports": list(REQUIRED_EXPORTS),
            "all_exports_present": False,
        }

    pos = 8
    exported_funcs: List[str] = []
    export_sec_found = False
    code_sec_found = False
    parse_error = ""
    try:
        while pos < len(data):
            sec_id = data[pos]
            pos += 1
            sec_len, pos = _read_uleb128(data, pos)
            if pos + sec_len > len(data):
                raise ValueError("truncated_wasm_section")
            sec_end = pos + sec_len
            if sec_id == 7:
                export_sec_found = True
                count, cur = _read_uleb128(data, pos)
                for _ in range(count):
                    name_len, cur = _read_uleb128(data, cur)
                    if cur + name_len > sec_end:
                        raise ValueError("truncated_export_name")
                    name = data[cur:cur + name_len].decode("utf-8")
                    cur += name_len
                    if cur >= sec_end:
                        raise ValueError("truncated_export_kind")
                    kind = data[cur]
                    cur += 1
                    _idx, cur = _read_uleb128(data, cur)
                    if kind == 0:  # Function export
                        exported_funcs.append(name)
            elif sec_id == 10:
                code_sec_found = True
            pos = sec_end
    except Exception as exc:
        parse_error = str(exc)

    missing = [req for req in REQUIRED_EXPORTS if req not in exported_funcs]
    all_present = (
        not parse_error
        and valid_magic
        and export_sec_found
        and code_sec_found
        and len(missing) == 0
    )
    return {
        "wasm_sha256": _sha256_file(wasm_path),
        "wasm_bytes": len(data),
        "valid_wasm_header": valid_magic,
        "export_section_found": export_sec_found,
        "code_section_found": code_sec_found,
        "exported_functions": exported_funcs,
        "missing_exports": missing,
        "parse_error": parse_error,
        "all_exports_present": all_present,
    }


def py_fnv1a64_step(state: int, byte_val: int) -> int:
    return (((state ^ (byte_val & 0xFF)) & MASK64) * FNV64_PRIME) & MASK64


def py_fnv1a64_mix4(a: int, b: int, c: int, d: int) -> int:
    h = FNV64_OFFSET
    for v in (a, b, c, d):
        vu = v & MASK64
        for k in range(8):
            h = py_fnv1a64_step(h, (vu >> (k * 8)) & 0xFF)
    return h & MASK64


def py_aletheia_unit_check(scaled_val: int, min_scaled: int, max_scaled: int, flags: int) -> int:
    if flags != 0 or min_scaled > max_scaled or scaled_val < min_scaled or scaled_val > max_scaled:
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
    cost15 = (j15_milli & 0xFFFFFFFF) + (t15_ms & 0xFFFFFFFF) + 1
    cost7 = (j7_milli & 0xFFFFFFFF) + (t7_ms & 0xFFFFFFFF) + 1
    if ig_milli < 550:
        return 2 if (2 * cost7 >= 3 * cost15) else 3
    return 2 if (cost7 >= cost15) else 3


def py_polymorphia_select_cost(c0: int, c1: int, c2: int, c3: int, valid_mask: int) -> int:
    costs = (c0, c1, c2, c3)
    best_idx = -1
    best_cost = 2147483647
    for i in range(4):
        if (valid_mask & (1 << i)) != 0 and costs[i] >= 0:
            if best_idx < 0 or costs[i] < best_cost:
                best_cost = costs[i]
                best_idx = i
    return best_idx


def generate_vectors_72() -> List[Dict[str, Any]]:
    """72 test vectors including INT32_MAX / INT32_MIN UBSan boundary stress vectors."""
    vecs: List[Dict[str, Any]] = []
    fnv_cases = [
        (0, 0, 0, 0), (1, 2, 3, 4), (42, 1337, 999999, 123456789),
        (0xFFFFFFFF, 0x12345678, 0x9ABCDEF0, 0xCAFEBABE), (0, 0xFFFFFFFFFFFFFFFF, 1, 2),
        (1000003, 2000003, 3000017, 4000037), (0xDEADBEEF0001, 0xFEEDFACE0002, 17, 29),
        (7, 7, 7, 7), (123, 456, 789, 101112), (2**32 - 1, 2**32, 2**48 - 7, 9876543210123),
        (11, 22, 33, 44), (8888, 9999, 1111, 2222), (55, 66, 77, 88),
        (314159265, 271828182, 141421356, 173205080), (9001, 9002, 9003, 9004),
        (255, 256, 65535, 65536),
    ]
    for args in fnv_cases:
        vecs.append({"op": "fnv4", "args": list(args), "py_val": str(py_fnv1a64_mix4(*args))})

    imax = 2147483647
    imin = -2147483648
    kairos_cases = [
        (1, 1, 900, 15, 180, 120, 600, 500),
        (1, 0, 0, 15, 180, 120, 600, 0),
        (0, 1, 900, 15, 180, 120, 600, 500),
        (0, 1, 100, 500, 900, 100, 900, 10),
        (0, 0, 0, 15, 180, 120, 600, 500),
        (0, 0, 700, 15, 180, 120, 600, 0),
        (0, 0, 700, 50, 200, 100, 500, 20),
        (0, 0, 700, 15, 180, 120, 600, 100),
        (0, 0, 700, 300, 180, 120, 600, 200),
        (0, 0, 800, 15, 180, 120, 600, 500),
        (0, 0, 300, 100, 105, 50, 55, 500),
        (0, 0, 300, 10, 200, 20, 800, 500),
        (0, 0, 549, 40, 45, 40, 45, 500),
        (0, 0, 550, 40, 45, 40, 45, 500),
        (0, 0, -5, 15, 180, 120, 600, 500),
        (0, 0, 900, 15, 180, -1, 600, 500),
        # 8 INT32 boundary stress vectors that crashed v9 under UBSan!
        (0, 0, imax, imax, imax, imax, imax, imax),
        (0, 0, 549, imax, imax - 1, imax, imax, imax),
        (0, 0, 1, imax, imax, imax, imax, imax),
        (0, 0, 549, 1000000000, 1500000000, 1000000000, 1500000000, imax),
        (0, 0, imin, 10, 20, 5, 5, imax),
        (0, 0, 100, imax, imax, imin, imax, imax),
        (0, 0, 900, 10, imax, 5, imax, imax),
        (0, 0, 100, 10, 10, 0, 0, imax),
    ]
    for args in kairos_cases:
        vecs.append({"op": "kairos", "args": list(args), "py_val": str(py_kairos_route(*args))})

    aletheia_cases = [
        (4999, 5000, 10000, 0), (5000, 5000, 10000, 0), (5001, 5000, 10000, 0), (0, 0, 10000, 0),
        (10000, 0, 10000, 0), (-1, 0, 10000, 0), (10001, 0, 10000, 0), (7500, 0, 10000, 1),
        (7500, 0, 10000, 2), (7500, 0, 10000, 4), (7500, 5000, 4000, 0), (1, 0, 10000, 0),
        (9999, 0, 10000, 0), (5000, 5000, 5000, 0), (4999, 5000, 5000, 0), (imin, imin, imax, 0),
    ]
    for args in aletheia_cases:
        vecs.append({"op": "aletheia", "args": list(args), "py_val": str(py_aletheia_unit_check(*args))})

    poly_cases = [
        (100, 50, 200, 300, 0b1111), (10, 50, 200, 300, 0b1110), (100, 50, 20, 300, 0b1111),
        (100, 50, 200, 5, 0b1111), (100, 50, 200, 300, 0b0000), (0, 50, 200, 300, 0b0001),
        (-1, 50, 200, 300, 0b1111), (40, 40, 40, 40, 0b1111), (40, 40, 40, 40, 0b1100),
        (999, 888, 777, 666, 0b0101), (1, 2, 3, 4, 0b1000), (-5, -4, -3, -2, 0b1111),
        (imax, 100, 200, 300, 0b1111), (500, 499, 498, 497, 0b1011), (25, 30, 15, 20, 0b0011),
        (25, 10, 15, 20, 0b1010),
    ]
    for args in poly_cases:
        vecs.append({"op": "poly", "args": list(args), "py_val": str(py_polymorphia_select_cost(*args))})
    return vecs


def _run_wasm_vectors(wasm_path: Path, vectors: List[Dict[str, Any]]) -> Tuple[str, List[str], str]:
    node_bin = shutil.which("node")
    if not node_bin:
        return "SKIPPED", [], "node_not_found"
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
    tmp_js = build_dir / "_zcc_p10_wasm.cjs"
    tmp_vec = build_dir / "_zcc_p10_vecs.json"
    safe_vecs = [{"op": v["op"], "args": [str(a) if v["op"] == "fnv4" else a for a in v["args"]]} for v in vectors]
    tmp_js.write_text(js_script, encoding="utf-8")
    tmp_vec.write_text(json.dumps(safe_vecs), encoding="utf-8")
    try:
        proc = subprocess.run([node_bin, str(tmp_js), str(wasm_path), str(tmp_vec)], capture_output=True, text=True, timeout=30)
        if proc.returncode != 0:
            return "FAIL", [], f"node_wasm_failed:{proc.stderr.strip()}"
        return "EXECUTED", json.loads(proc.stdout), "ok"
    finally:
        tmp_js.unlink(missing_ok=True)
        tmp_vec.unlink(missing_ok=True)


def _to_wsl_path(win_path: Path) -> str:
    res = win_path.resolve()
    drive = res.drive.rstrip(":").lower()
    rest = res.as_posix().split(":", 1)[1].lstrip("/")
    return f"/mnt/{drive}/{rest}"


def _run_native_wsl_vectors_and_neg(native_bin: Path, vectors: List[Dict[str, Any]]) -> Tuple[str, List[str], Dict[str, Any], str]:
    wsl_bin = shutil.which("wsl")
    if not wsl_bin or not native_bin.is_file():
        return "SKIPPED", [], {}, "wsl_or_native_bin_unavailable"
    wsl_exe = _to_wsl_path(native_bin)
    neg_cases = [
        ("aletheia_abc", ["aletheia", "abc", "0", "10000", "0"]),
        ("aletheia_trailing_x", ["aletheia", "12x", "0", "10000", "0"]),
        ("aletheia_empty", ["aletheia", "", "0", "10000", "0"]),
        ("aletheia_overflow", ["aletheia", "9999999999999", "0", "10000", "0"]),
        ("aletheia_space", ["aletheia", " 5000", "0", "10000", "0"]),
        ("fnv4_neg", ["fnv4", "-1", "0", "0", "0"]),
        ("kairos_bad", ["kairos", "0", "0", "bad", "1", "1", "1", "1", "10"]),
        ("poly_overflow", ["poly", "0", "0", "0", "-9999999999999", "1"]),
    ]
    payload = {"exe": wsl_exe, "vectors": vectors, "neg_cases": neg_cases}
    py_driver = """
import json, subprocess, sys
req = json.loads(sys.stdin.read())
exe = req["exe"]
vals = []
for v in req["vectors"]:
    args = [str((int(x) & ((1<<64)-1)) if v["op"]=="fnv4" else int(x)) for x in v["args"]]
    p = subprocess.run([exe, v["op"], *args], capture_output=True, text=True)
    if p.returncode != 0:
        print(json.dumps({"err": p.stderr.strip(), "rc": p.returncode, "op": v["op"], "args": args}))
        sys.exit(2)
    vals.append(p.stdout.strip())
neg_rejected = 0
neg_details = []
for name, nargs in req["neg_cases"]:
    p = subprocess.run([exe, *nargs], capture_output=True, text=True)
    rej = (p.returncode != 0)
    if rej:
        neg_rejected += 1
    neg_details.append({"case": name, "rejected": rej, "rc": p.returncode})
print(json.dumps({"vals": vals, "neg": {"total": len(req["neg_cases"]), "rejected": neg_rejected, "all_rejected": neg_rejected == len(req["neg_cases"]), "details": neg_details}}))
"""
    proc = subprocess.run([wsl_bin, "python3", "-c", py_driver], input=json.dumps(payload), capture_output=True, text=True, timeout=45)
    if proc.returncode != 0:
        return "FAIL", [], {}, f"wsl_ubsan_failed:{proc.stdout.strip()} {proc.stderr.strip()}"
    parsed = json.loads(proc.stdout)
    return "EXECUTED", parsed["vals"], parsed["neg"], "ok"


def run_zcc_pantognosis_parity_audit(
    repo_root: Path = REPO_ROOT,
    *,
    require_wasm_exec: bool = True,
    require_native_exec: bool = False,
) -> Dict[str, Any]:
    """Audit ZCC C99/WASM32/UBSan parity cleanly without ever conflating SKIPPED with PASS."""
    root = Path(repo_root).resolve()
    c_path = root / "src" / "hyperknowledge" / "zcc_pantognosis_kernel.c"
    wasm_path = root / "build" / "zcc_pantognosis_kernel.wasm"
    if not wasm_path.is_file():
        wasm_path = root / "reports" / "PANTOGNOSIS_OMEGA_RELEASE" / "zcc_pantognosis_kernel.wasm"
    native_bin = root / "build" / "zcc_pantognosis_kernel_ubsan"

    wasm_info = parse_wasm_export_section(wasm_path)
    vectors = generate_vectors_72()
    w_state, w_vals, w_note = _run_wasm_vectors(wasm_path, vectors)
    n_state, n_vals, n_neg, n_note = _run_native_wsl_vectors_and_neg(native_bin, vectors)

    w_match = 0
    n_match = 0
    mismatches: List[Dict[str, Any]] = []
    for idx, vec in enumerate(vectors):
        py_v = vec["py_val"]
        if w_state == "EXECUTED":
            if w_vals[idx] == py_v:
                w_match += 1
            else:
                mismatches.append({"index": idx, "target": "wasm32", "op": vec["op"], "py": py_v, "got": w_vals[idx]})
        if n_state == "EXECUTED":
            if n_vals[idx] == py_v:
                n_match += 1
            else:
                mismatches.append({"index": idx, "target": "native_ubsan", "op": vec["op"], "py": py_v, "got": n_vals[idx]})

    wasm_status = "PASS" if (w_state == "EXECUTED" and w_match == len(vectors)) else ("FAIL" if w_state == "FAIL" or (w_state == "EXECUTED" and w_match != len(vectors)) else "SKIPPED")
    native_status = "PASS" if (n_state == "EXECUTED" and n_match == len(vectors) and n_neg.get("all_rejected")) else ("FAIL" if n_state == "FAIL" or n_state == "EXECUTED" else "SKIPPED")

    passed = (
        wasm_info["all_exports_present"]
        and len(mismatches) == 0
        and wasm_status != "FAIL"
        and native_status != "FAIL"
        and (not require_wasm_exec or wasm_status == "PASS")
        and (not require_native_exec or native_status == "PASS")
    )
    overall_label = "PASS" if passed else ("UNVERIFIED" if wasm_status == "SKIPPED" and native_status == "SKIPPED" else "FAIL")
    return {
        "protocol": "ZKAEDI-PANTOGNOSIS-ZCC-POLYGLOT-PARITY",
        "c_source_rel": "src/hyperknowledge/zcc_pantognosis_kernel.c",
        "c_source_sha256": _sha256_file(c_path) if c_path.is_file() else "",
        "wasm_info": wasm_info,
        "vector_count": len(vectors),
        "wasm32_status": wasm_status,
        "wasm32_note": w_note,
        "wasm32_matches": w_match,
        "native_ubsan_status": native_status,
        "native_ubsan_note": n_note,
        "native_ubsan_matches": n_match,
        "native_cli_malformed_controls": n_neg,
        "mismatches": mismatches,
        "overall_status": overall_label,
        "passed": passed,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Run ZKAEDI PANTOGNOSIS ZCC WASM32 + UBSan parity audit")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--require-native", action="store_true")
    ap.add_argument("--allow-wasm-skip", action="store_true")
    args = ap.parse_args(argv)
    res = run_zcc_pantognosis_parity_audit(
        Path(args.repo_root),
        require_wasm_exec=not args.allow_wasm_skip,
        require_native_exec=args.require_native,
    )
    print(json.dumps(res, indent=2))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
