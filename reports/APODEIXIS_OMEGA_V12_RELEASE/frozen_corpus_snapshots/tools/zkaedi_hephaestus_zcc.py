#!/usr/bin/env python3
"""Phase III (HEPHAESTUS): Sovereign ZCC C99 Compilation (WASM32 + Win64 PE32+) & Differential Parity."""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_courtroom_zcc_bridge import audit_pe32_plus, to_wsl_path  # noqa: E402
from zkaedi_env import wsl_node_bash_cmd  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402


def _py_platt(raw: float, a: float, b: float) -> float:
    z = a * raw + b
    if z >= 0.0:
        return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, z))))
    ez = math.exp(max(-20.0, min(20.0, z)))
    return ez / (1.0 + ez)


def _py_bm25(tf: float, dl: float, avg: float, k1: float, b: float, idf: float) -> float:
    if tf <= 0.0 or avg <= 0.0:
        return 0.0
    norm = 1.0 - b + b * (dl / avg)
    return idf * ((tf * (k1 + 1.0)) / (tf + k1 * norm))


def _py_utility(
    p_cor: float, e_j: float, l_ms: float, risk: float,
    le: float, lt: float, lr: float, max_e: float, max_l: float, auth: int,
) -> float:
    if auth == 0 or e_j > max_e or l_ms > max_l:
        return -1_000_000_000.0
    return p_cor - le * e_j - lt * l_ms - lr * risk


def _py_select_budget(margin: float, amb: float, budget_j: float, coll: int, depth: int) -> int:
    if budget_j < 45.0:
        return 384
    if margin > 0.018 and amb < 0.35 and coll <= 2 and depth <= 4:
        return 384
    if amb >= 0.72 or coll >= 6 or depth >= 12:
        return 1024 if budget_j >= 260.0 else 768
    if amb >= 0.50 or coll >= 3 or depth >= 6:
        return 768
    return 512


def _py_batch_checksum(n_iters: int) -> float:
    acc = 0.0
    for i in range(n_iters):
        phase = float(i & 127) * 0.03125 - 2.0
        p_cal = _py_platt(phase, 1.0222, 0.9461)
        bm25 = _py_bm25(2.0 + float(i & 3), 240.0, 300.0, 1.5, 0.75, 1.85)
        u = _py_utility(
            p_cal,
            65.0 + float(i & 7) * 12.0,
            450.0 + float(i & 15) * 40.0,
            0.05,
            0.0005,
            0.00001,
            0.1,
            500.0,
            5000.0,
            1,
        )
        b = _py_select_budget(0.01 * float(i & 3), 0.2 * float(i & 3), 300.0, i & 7, i & 15)
        acc += u + 0.001 * bm25 + 0.0001 * float(b)
    return acc


def _compile_zcc_strict(zcc_exe: Path, c_src: Path, target_flag: str, out_path: Path, cwd: Path) -> str:
    """Compile strictly via bin/zcc.exe with zero fallback; return SHA-256."""
    if not zcc_exe.is_file():
        raise FileNotFoundError(f"Missing required sovereign compiler bin/zcc.exe at {zcc_exe}")
    proc = subprocess.run(
        [str(zcc_exe), str(c_src), target_flag, "-o", str(out_path)],
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0 or not out_path.is_file():
        raise RuntimeError(f"Sovereign ZCC compilation ({target_flag}) failed (no fallback allowed):\n{proc.stdout}")
    return _sha256_file(out_path)


def run_hephaestus_parity(repo_root: Optional[Path] = None, *, n_iters: int = 200000) -> Dict[str, Any]:
    """Compile C99 kernels via ZCC (WASM32 + Win64 PE32+) and audit differential parity & speed."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    zcc_exe = root / "bin" / "zcc.exe"
    c_src = root / "src" / "physics" / "zkaedi_nous_kernels.c"
    build_dir = root / "build"
    build_dir.mkdir(parents=True, exist_ok=True)

    wasm_out = build_dir / "zkaedi_nous_kernels.wasm"
    exe_out = build_dir / "zkaedi_nous_kernels.exe"

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        wasm_sha1 = _compile_zcc_strict(zcc_exe, c_src, "--target=wasm32", wasm_out, root)
        wasm_sha2 = _compile_zcc_strict(zcc_exe, c_src, "--target=wasm32", tdir / "rep.wasm", root)

        exe_sha1 = _compile_zcc_strict(zcc_exe, c_src, "--target=win64", exe_out, root)
        exe_sha2 = _compile_zcc_strict(zcc_exe, c_src, "--target=win64", tdir / "rep.exe", root)

        # Honest check for AVX2 flag support in ZCC (no pretending)
        avx_probe = subprocess.run(
            [str(zcc_exe), str(c_src), "--target=win64", "-mavx2", "-o", str(tdir / "avx_probe.exe")],
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=30,
        )
        zcc_avx2_native = avx_probe.returncode == 0

    reproducible = (wasm_sha1 == wasm_sha2) and (exe_sha1 == exe_sha2)
    wasm_bytes = wasm_out.read_bytes()
    wasm_magic_ok = wasm_bytes[:8] == b"\x00asm\x01\x00\x00\x00"
    pe_audit = audit_pe32_plus(exe_out)

    # Measure Win64 PE32+ execution natively
    t0_w = time.perf_counter()
    win_proc = subprocess.run(
        [str(exe_out)],
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
    )
    win64_wall_ms = round((time.perf_counter() - t0_w) * 1000.0, 3)
    win64_ok = win_proc.returncode == 0 and bool(pe_audit.get("valid_pe32_plus"))

    # Execute ZCC WASM32 directly in Node WebAssembly
    with tempfile.TemporaryDirectory() as tmp:
        js_p = Path(tmp) / "eval_wasm.mjs"
        js_code = """
import fs from 'node:fs';
const wasmPath = process.argv[2];
const nIters = parseInt(process.argv[3], 10);
const bytes = fs.readFileSync(wasmPath);
const { instance } = await WebAssembly.instantiate(bytes, {});
const ex = instance.exports;
const mem = ex.memory ? new Uint8Array(ex.memory.buffer) : null;
const p1 = ex.nous_platt_calibrate(0.5, 1.0222, 0.9461);
const bm = ex.nous_bm25_term_score(2.0, 240.0, 300.0, 1.5, 0.75, 1.85);
const uOk = ex.nous_utility_score(0.9, 50.0, 100.0, 0.05, 0.0005, 0.00001, 0.1, 500.0, 5000.0, 1);
const uBad = ex.nous_utility_score(0.9, 50.0, 100.0, 0.05, 0.0005, 0.00001, 0.1, 500.0, 5000.0, 0);
const par = ex.nous_pareto_dominates_3d(0.9, 100.0, 1.0, 0.85, 120.0, 1.5);
const bud = ex.nous_select_budget_chars(0.005, 0.80, 300.0, 8, 10);
let fnvHex = null;
if (mem && ex.nous_fnv1a64_parts) {
  const ptr = 1024;
  mem[ptr] = 97; mem[ptr + 1] = 98; mem[ptr + 2] = 99;
  ex.nous_fnv1a64_parts(ptr, 3, ptr + 16, ptr + 20);
  const dv = new DataView(ex.memory.buffer);
  const hi = dv.getUint32(ptr + 16, true).toString(16).padStart(8, '0');
  const lo = dv.getUint32(ptr + 20, true).toString(16).padStart(8, '0');
  fnvHex = '0x' + hi + lo;
}
const t0 = performance.now();
const batch = ex.nous_batch_eval_checksum(nIters);
const elapsedMs = performance.now() - t0;
console.log(JSON.stringify({ p1, bm, uOk, uBad, par, bud, fnvHex, batch, elapsedMs }));
"""
        js_p.write_text(js_code.strip() + "\n", encoding="utf-8")
        wproc = subprocess.run(
            wsl_node_bash_cmd(to_wsl_path(js_p), [to_wsl_path(wasm_out), str(n_iters)]),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
        if wproc.returncode != 0:
            raise RuntimeError(f"WASM32 Node execution failed: {wproc.stderr or wproc.stdout}")
        wasm_res = json.loads(wproc.stdout.strip())

    # Build explicitly labeled independent reference oracle via GCC -O3 -mavx2 -mfma
    gcc_out_wsl = "/tmp/zkaedi_nous_kernels_gcc_avx2"
    with tempfile.TemporaryDirectory() as tmp:
        c_har = Path(tmp) / "gcc_harness.c"
        c_har.write_text(
            f'#include <stdio.h>\n#include <stdlib.h>\n#include <time.h>\n#define NOUS_EXTERNAL_HARNESS 1\n#include "{to_wsl_path(c_src)}"\n'
            'int main(int argc, char **argv) {\n'
            '  int n = argc > 1 ? atoi(argv[1]) : 200000;\n'
            '  float p1 = nous_platt_calibrate(0.5f, 1.0222f, 0.9461f);\n'
            '  float bm = nous_bm25_term_score(2.0f, 240.0f, 300.0f, 1.5f, 0.75f, 1.85f);\n'
            '  float uOk = nous_utility_score(0.9f, 50.0f, 100.0f, 0.05f, 0.0005f, 0.00001f, 0.1f, 500.0f, 5000.0f, 1);\n'
            '  float uBad = nous_utility_score(0.9f, 50.0f, 100.0f, 0.05f, 0.0005f, 0.00001f, 0.1f, 500.0f, 5000.0f, 0);\n'
            '  int par = nous_pareto_dominates_3d(0.9f, 100.0f, 1.0f, 0.85f, 120.0f, 1.5f);\n'
            '  int bud = nous_select_budget_chars(0.005f, 0.80f, 300.0f, 8, 10);\n'
            '  struct timespec t0, t1;\n'
            '  clock_gettime(CLOCK_MONOTONIC, &t0);\n'
            '  volatile float b = nous_batch_eval_checksum(n);\n'
            '  clock_gettime(CLOCK_MONOTONIC, &t1);\n'
            '  double ms = (t1.tv_sec - t0.tv_sec) * 1000.0 + (t1.tv_nsec - t0.tv_nsec) / 1e6;\n'
            '  printf("{\\"p1\\":%.7f,\\"bm\\":%.7f,\\"uOk\\":%.7f,\\"uBad\\":%.1f,\\"par\\":%d,\\"bud\\":%d,\\"batch\\":%.6f,\\"elapsedMs\\":%.4f}\\n", p1, bm, uOk, uBad, par, bud, (double)b, ms);\n'
            '  return 0;\n}\n',
            encoding="utf-8",
        )
        gcmd = f"gcc -O3 -mavx2 -mfma -I{to_wsl_path(c_src.parent)} {to_wsl_path(c_har)} -lm -o {gcc_out_wsl} && {gcc_out_wsl} {n_iters} && rm -f {gcc_out_wsl}"
        gproc = subprocess.run(
            ["wsl", "bash", "-c", gcmd],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
        if gproc.returncode != 0:
            raise RuntimeError(f"Independent GCC AVX2 reference compile/run failed: {gproc.stderr or gproc.stdout}")
        gcc_res = json.loads(gproc.stdout.strip().splitlines()[-1])

    # Python reference timings & exact scalars
    t0_p = time.perf_counter()
    py_batch = _py_batch_checksum(n_iters)
    py_ms = round((time.perf_counter() - t0_p) * 1000.0, 3)

    py_p1 = _py_platt(0.5, 1.0222, 0.9461)
    py_bm = _py_bm25(2.0, 240.0, 300.0, 1.5, 0.75, 1.85)
    py_uok = _py_utility(0.9, 50.0, 100.0, 0.05, 0.0005, 0.00001, 0.1, 500.0, 5000.0, 1)

    scalar_diffs = {
        "wasm_vs_py_platt": abs(float(wasm_res["p1"]) - py_p1),
        "wasm_vs_py_bm25": abs(float(wasm_res["bm"]) - py_bm),
        "wasm_vs_py_utility": abs(float(wasm_res["uOk"]) - py_uok),
        "wasm_vs_gcc_platt": abs(float(wasm_res["p1"]) - float(gcc_res["p1"])),
        "wasm_vs_gcc_bm25": abs(float(wasm_res["bm"]) - float(gcc_res["bm"])),
        "wasm_vs_gcc_utility": abs(float(wasm_res["uOk"]) - float(gcc_res["uOk"])),
        "wasm_vs_gcc_batch_rel": abs(float(wasm_res["batch"]) - float(gcc_res["batch"])) / max(1.0, abs(float(gcc_res["batch"]))),
        "wasm_vs_py_batch_rel": abs(float(wasm_res["batch"]) - py_batch) / max(1.0, abs(py_batch)),
    }
    max_scalar_err = max(
        scalar_diffs["wasm_vs_py_platt"],
        scalar_diffs["wasm_vs_py_bm25"],
        scalar_diffs["wasm_vs_py_utility"],
        scalar_diffs["wasm_vs_gcc_platt"],
        scalar_diffs["wasm_vs_gcc_bm25"],
        scalar_diffs["wasm_vs_gcc_utility"],
    )
    fnv_ok = wasm_res.get("fnvHex") == "0xe71fa2190541574b"
    all_parity_ok = (
        reproducible
        and wasm_magic_ok
        and win64_ok
        and fnv_ok
        and int(wasm_res["par"]) == 1
        and int(wasm_res["bud"]) == 1024
        and float(wasm_res["uBad"]) <= -1e8
        and max_scalar_err < 1e-5
        and scalar_diffs["wasm_vs_gcc_batch_rel"] < 1e-6
    )

    wasm_ms = max(0.01, float(wasm_res["elapsedMs"]))
    gcc_ms = max(0.01, float(gcc_res["elapsedMs"]))

    report = {
        "protocol": "ZKAEDI-NOUS-HEPHAESTUS-ZCC-V7",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_c": "src/physics/zkaedi_nous_kernels.c",
        "compiler_policy": "strict_zcc_only_no_fallback",
        "zcc_compiler_path": "bin/zcc.exe",
        "zcc_compiler_sha256": _sha256_file(zcc_exe),
        "zcc_avx2_native_support": zcc_avx2_native,
        "avx2_reference_note": "ZCC supports --target=wasm32 and --target=win64; GCC -O3 -mavx2 -mfma used strictly as labeled independent differential oracle.",
        "reproducible_zcc_builds": reproducible,
        "targets": {
            "zcc_wasm32": {
                "path": "build/zkaedi_nous_kernels.wasm",
                "sha256": wasm_sha1,
                "bytes": len(wasm_bytes),
                "magic_ok": wasm_magic_ok,
                "fnv1a64_abc": wasm_res.get("fnvHex"),
                "batch_checksum": wasm_res["batch"],
                "batch_wall_ms": round(wasm_ms, 3),
                "speedup_vs_python": round(py_ms / wasm_ms, 2),
            },
            "zcc_win64_pe32_plus": {
                "path": "build/zkaedi_nous_kernels.exe",
                "sha256": exe_sha1,
                "bytes": exe_out.stat().st_size,
                "pe_audit": pe_audit,
                "native_exit_code": win_proc.returncode,
                "wall_ms_including_spawn": win64_wall_ms,
            },
            "gcc_avx2_independent_oracle": {
                "role": "independent_differential_reference_only",
                "flags": "-O3 -mavx2 -mfma -lm",
                "batch_checksum": gcc_res["batch"],
                "batch_wall_ms": round(gcc_ms, 4),
                "speedup_vs_python": round(py_ms / gcc_ms, 2),
            },
            "python_reference": {
                "batch_checksum": round(py_batch, 6),
                "batch_wall_ms": py_ms,
            },
        },
        "batch_iterations": n_iters,
        "differential_errors": {k: round(v, 9) for k, v in scalar_diffs.items()},
        "max_scalar_abs_error": round(max_scalar_err, 9),
        "all_parity_ok": all_parity_ok,
        "hypothesis_n8_verdict": "SUPPORTED" if all_parity_ok else "NOT_SUPPORTED",
    }
    _atomic_write_json(root / "reports" / "NOUS_HEPHAESTUS_ZCC_REPORT.json", report)
    return report


def main() -> int:
    rep = run_hephaestus_parity(REPO_ROOT)
    print(
        json.dumps(
            {
                "reproducible_zcc_builds": rep["reproducible_zcc_builds"],
                "zcc_avx2_native_support": rep["zcc_avx2_native_support"],
                "all_parity_ok": rep["all_parity_ok"],
                "max_scalar_abs_error": rep["max_scalar_abs_error"],
                "wasm_speedup_vs_python": rep["targets"]["zcc_wasm32"]["speedup_vs_python"],
                "gcc_avx2_speedup_vs_python": rep["targets"]["gcc_avx2_independent_oracle"]["speedup_vs_python"],
                "hypothesis_n8_verdict": rep["hypothesis_n8_verdict"],
            },
            indent=2,
        )
    )
    return 0 if rep["hypothesis_n8_verdict"] == "SUPPORTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
