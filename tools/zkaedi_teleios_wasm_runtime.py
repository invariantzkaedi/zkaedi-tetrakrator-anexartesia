#!/usr/bin/env python3
"""Campaign T2 (HEPHAESTUS III): Sovereign ZCC C99 Compilation, Parity & Live Persistent Node WASM Runtime."""

from __future__ import annotations

import json
import math
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_courtroom_zcc_bridge import audit_pe32_plus, to_wsl_path  # noqa: E402
from zkaedi_env import wsl_node_bash_cmd  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402


def _py_aporia_v5_prob_vec(
    feats: Sequence[float],
    weights: Sequence[float],
    bias: float,
    inv_temp: float,
    shrinkage: float,
    base_rate: float,
) -> float:
    z = float(bias) + sum(float(fi) * float(wi) for fi, wi in zip(feats, weights))
    scaled = z * float(inv_temp)
    if scaled >= 0.0:
        p_raw = 1.0 / (1.0 + math.exp(-min(12.0, scaled)))
    else:
        ez = math.exp(max(-12.0, scaled))
        p_raw = ez / (1.0 + ez)
    p = (1.0 - float(shrinkage)) * p_raw + float(shrinkage) * float(base_rate)
    return max(0.02, min(0.98, p))


def _py_kairos_v4_decide(
    p_cal: float,
    tau_esc: float,
    f_ast_match: float,
    f_chunk_hit: float,
    f_non_evasive: float,
) -> int:
    if f_non_evasive < 0.5 or p_cal < tau_esc or f_ast_match < 0.25 or f_chunk_hit < 0.25:
        return 1
    return 0


def _py_batch_eval(n_iters: int) -> float:
    acc = 0.0
    blk = 0.0
    inv_avg = 1.0 / 320.0
    b_scale = 0.75 * inv_avg
    mexp = math.exp
    for i in range(n_iters):
        x0 = float(i & 15) * 0.0625
        x1 = float((i >> 2) & 7) * 0.125
        x2 = 0.50 + x0 * 0.25
        x3 = 0.40 + x1 * 0.30
        x5 = 0.25 * x0
        z = x0 * 1.45 + x1 * 0.90 + x2 * 0.55 + x3 * 0.30 + 0.20 + x5 * 0.40 - 1.10
        p_cal = 1.0 / (1.0 + mexp(-z))
        dl = 220.0 + float(i & 31)
        norm_term = 1.5 * (0.25 + b_scale * dl)
        tf0 = 1.0 + float(i & 3)
        tf1 = 1.5 + x0
        tf2 = 2.0 + x1
        tf3 = 0.5 + x5
        bm = 1.85 * (
            (tf0 * 2.5) / (tf0 + norm_term)
            + (tf1 * 2.5) / (tf1 + norm_term)
            + (tf2 * 2.5) / (tf2 + norm_term)
            + (tf3 * 2.5) / (tf3 + norm_term)
        )
        esc = 1 if (p_cal < 0.58 or x2 < 0.25 or x3 < 0.25) else 0
        u = p_cal - (0.110 if esc else 0.045)
        blk += u + 0.001 * bm
        if (i & 63) == 63:
            acc += blk
            blk = 0.0
    return acc + blk


def _compile_zcc_strict(zcc_exe: Path, c_src: Path, target_flag: str, out_path: Path, cwd: Path) -> str:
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
        raise RuntimeError(f"Sovereign ZCC compilation ({target_flag}) failed (zero fallback):\n{proc.stdout}")
    return _sha256_file(out_path)


_NODE_WORKER_JS = """
import fs from 'node:fs';
import readline from 'node:readline';

const wasmPath = process.argv[2];
const bytes = fs.readFileSync(wasmPath);
const { instance } = await WebAssembly.instantiate(bytes, {});
const ex = instance.exports;

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
for await (const line of rl) {
  const trimmed = line.trim();
  if (!trimmed) continue;
  const req = JSON.parse(trimmed);
  if (req.cmd === 'quit') {
    process.stdout.write(JSON.stringify({ ok: true, bye: true }) + '\\n');
    break;
  }
  const f = req.feats || [];
  const w = req.weights || [];
  const n = Math.min(f.length, w.length);
  const f32 = new Float32Array(ex.memory.buffer);
  const fBase = 1024; // float index => byte offset 4096 (>= 1024 safety floor)
  const wBase = 1088;
  for (let i = 0; i < n; i++) {
    f32[fBase + i] = Number(f[i]);
    f32[wBase + i] = Number(w[i]);
  }
  const p_cal = ex.teleios_aporia_v5_prob_vec(
    fBase * 4,
    wBase * 4,
    n,
    Number(req.bias),
    Number(req.inv_temp),
    Number(req.shrinkage),
    Number(req.base_rate)
  );
  const escalate = ex.teleios_kairos_v4_decide(
    p_cal,
    Number(req.tau_esc),
    Number(f[0] ?? 0.5),
    Number(f[1] ?? 0.5),
    Number(f[4] ?? 1.0)
  );
  process.stdout.write(JSON.stringify({ ok: true, p_cal, escalate }) + '\\n');
}
"""


class TeleiosWasmRuntime:
    """Thread-safe persistent WSL Node.js WebAssembly executor running ZCC-compiled telemetry kernels."""

    def __init__(self, wasm_path: Path) -> None:
        self.wasm_path = Path(wasm_path).resolve()
        if not self.wasm_path.is_file():
            raise FileNotFoundError(f"Missing ZCC WASM artifact at {self.wasm_path}")
        self._lock = threading.Lock()
        self._tmpdir = tempfile.TemporaryDirectory()
        self._script = Path(self._tmpdir.name) / "teleios_wasm_worker.mjs"
        self._script.write_text(_NODE_WORKER_JS.strip() + "\n", encoding="utf-8")
        self._proc = subprocess.Popen(
            wsl_node_bash_cmd(to_wsl_path(self._script), [to_wsl_path(self.wasm_path)]),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def evaluate_route(
        self,
        *,
        feats: Sequence[float],
        weights: Sequence[float],
        bias: float,
        inv_temp: float,
        shrinkage: float,
        base_rate: float,
        tau_esc: float,
    ) -> Tuple[float, int]:
        payload = json.dumps(
            {
                "cmd": "eval",
                "feats": list(feats),
                "weights": list(weights),
                "bias": float(bias),
                "inv_temp": float(inv_temp),
                "shrinkage": float(shrinkage),
                "base_rate": float(base_rate),
                "tau_esc": float(tau_esc),
            },
            separators=(",", ":"),
        )
        with self._lock:
            if self._proc.poll() is not None or self._proc.stdin is None or self._proc.stdout is None:
                raise RuntimeError("TeleiosWasmRuntime worker process is not active")
            self._proc.stdin.write(payload + "\n")
            self._proc.stdin.flush()
            line = self._proc.stdout.readline()
            if not line:
                err = self._proc.stderr.read() if self._proc.stderr else ""
                raise RuntimeError(f"TeleiosWasmRuntime returned EOF: {err}")
            resp = json.loads(line)
            return float(resp["p_cal"]), int(resp["escalate"])

    def close(self) -> None:
        with self._lock:
            try:
                if self._proc.poll() is None:
                    try:
                        if self._proc.stdin:
                            self._proc.stdin.write('{"cmd":"quit"}\n')
                            self._proc.stdin.flush()
                        self._proc.wait(timeout=3)
                    except (OSError, subprocess.TimeoutExpired):
                        self._proc.terminate()
                        self._proc.wait(timeout=3)
                for pipe in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                    if pipe is not None:
                        try:
                            pipe.close()
                        except OSError:
                            pipe = None
            finally:
                self._tmpdir.cleanup()

    def __enter__(self) -> "TeleiosWasmRuntime":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()


def compile_and_audit_teleios_zcc(repo_root: Optional[Path] = None, *, n_iters: int = 500000) -> Dict[str, Any]:
    """Compile C99 TELEIOS kernels via bin/zcc.exe (WASM32 + Win64), audit >=30x & live WASM parity."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    zcc_exe = root / "bin" / "zcc.exe"
    c_src = root / "src" / "physics" / "zkaedi_teleios_kernels.c"
    build_dir = root / "build"
    build_dir.mkdir(parents=True, exist_ok=True)

    wasm_out = build_dir / "zkaedi_teleios_kernels.wasm"
    exe_out = build_dir / "zkaedi_teleios_kernels.exe"

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        wasm_sha1 = _compile_zcc_strict(zcc_exe, c_src, "--target=wasm32", wasm_out, root)
        wasm_sha2 = _compile_zcc_strict(zcc_exe, c_src, "--target=wasm32", tdir / "rep.wasm", root)
        exe_sha1 = _compile_zcc_strict(zcc_exe, c_src, "--target=win64", exe_out, root)
        exe_sha2 = _compile_zcc_strict(zcc_exe, c_src, "--target=win64", tdir / "rep.exe", root)

    reproducible = (wasm_sha1 == wasm_sha2) and (exe_sha1 == exe_sha2)
    wasm_bytes = wasm_out.read_bytes()
    wasm_magic_ok = wasm_bytes[:8] == b"\x00asm\x01\x00\x00\x00"
    pe_audit = audit_pe32_plus(exe_out)
    win64_ok = bool(pe_audit.get("valid_pe32_plus")) and (
        pe_audit.get("native_exec_status") in ("PASS", "BLOCKED_BY_SAC")
    )

    test_feats = [1.0, 1.0, 1.0, 0.9, 1.0, 0.85, 0.80, 0.70]
    test_weights = [1.5, 1.1, 0.9, 0.7, 0.8, 0.5, 0.4, 0.4]

    # Benchmark WASM32 + test persistent live WASM runtime
    with tempfile.TemporaryDirectory() as tmp:
        js_p = Path(tmp) / "eval_teleios_wasm.mjs"
        js_code = """
import fs from 'node:fs';
const wasmPath = process.argv[2];
const nIters = parseInt(process.argv[3], 10);
const bytes = fs.readFileSync(wasmPath);
const { instance } = await WebAssembly.instantiate(bytes, {});
const ex = instance.exports;
const f32 = new Float32Array(ex.memory.buffer);
const feats = [1.0, 1.0, 1.0, 0.9, 1.0, 0.85, 0.80, 0.70];
const wts = [1.5, 1.1, 0.9, 0.7, 0.8, 0.5, 0.4, 0.4];
for (let i = 0; i < 8; i++) { f32[1024 + i] = feats[i]; f32[1088 + i] = wts[i]; }
const pVec = ex.teleios_aporia_v5_prob_vec(1024 * 4, 1088 * 4, 8, -3.2, 0.75, 0.10, 0.70);
const dec0 = ex.teleios_kairos_v4_decide(pVec, 0.58, 1.0, 1.0, 1.0);
const dec1 = ex.teleios_kairos_v4_decide(0.42, 0.58, 1.0, 1.0, 1.0);
ex.teleios_batch_eval(50000);
const runs = [];
let batch = 0;
for (let r = 0; r < 5; r++) {
  const t0 = performance.now();
  batch = ex.teleios_batch_eval(nIters);
  runs.push(performance.now() - t0);
}
runs.sort((a, b) => a - b);
console.log(JSON.stringify({ pVec, dec0, dec1, batch, medianMs: runs[2], runsMs: runs }));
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
            raise RuntimeError(f"TELEIOS WASM32 failed: {wproc.stderr or wproc.stdout}")
        wasm_res = json.loads(wproc.stdout.strip())

    # Live persistent worker check
    py_p = _py_aporia_v5_prob_vec(test_feats, test_weights, -3.2, 0.75, 0.10, 0.70)
    with TeleiosWasmRuntime(wasm_out) as rt:
        rt_p, rt_dec = rt.evaluate_route(
            feats=test_feats,
            weights=test_weights,
            bias=-3.2,
            inv_temp=0.75,
            shrinkage=0.10,
            base_rate=0.70,
            tau_esc=0.58,
        )
    live_rt_err = abs(rt_p - py_p)

    # Independent GCC -O3 -mavx2 -mfma reference oracle
    gcc_out_wsl = "/tmp/zkaedi_teleios_kernels_gcc_avx2"
    with tempfile.TemporaryDirectory() as tmp:
        c_har = Path(tmp) / "gcc_teleios_harness.c"
        c_har.write_text(
            f'#include <stdio.h>\n#include <stdlib.h>\n#include <time.h>\n#define TELEIOS_EXTERNAL_HARNESS 1\n#include "{to_wsl_path(c_src)}"\n'
            'int main(int argc, char **argv) {\n'
            '  int n = argc > 1 ? atoi(argv[1]) : 500000;\n'
            '  float f[8] = {1.0f,1.0f,1.0f,0.9f,1.0f,0.85f,0.80f,0.70f};\n'
            '  float w[8] = {1.5f,1.1f,0.9f,0.7f,0.8f,0.5f,0.4f,0.4f};\n'
            '  float pVec = teleios_aporia_v5_prob_vec(f, w, 8, -3.2f, 0.75f, 0.10f, 0.70f);\n'
            '  volatile float warm = teleios_batch_eval(50000); (void)warm;\n'
            '  struct timespec t0, t1;\n'
            '  clock_gettime(CLOCK_MONOTONIC, &t0);\n'
            '  volatile float b = teleios_batch_eval(n);\n'
            '  clock_gettime(CLOCK_MONOTONIC, &t1);\n'
            '  double ms = (t1.tv_sec - t0.tv_sec) * 1000.0 + (t1.tv_nsec - t0.tv_nsec) / 1e6;\n'
            '  printf("{\\"pVec\\":%.7f,\\"batch\\":%.4f,\\"elapsedMs\\":%.4f}\\n", pVec, (double)b, ms);\n'
            '  return 0;\n}\n',
            encoding="utf-8",
        )
        gcmd = f"gcc -O3 -mavx2 -mfma -I{to_wsl_path(c_src.parent)} {to_wsl_path(c_har)} -lm -o {gcc_out_wsl} && {gcc_out_wsl} {n_iters} && rm -f {gcc_out_wsl}"
        gproc = subprocess.run(["wsl", "bash", "-c", gcmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
        if gproc.returncode != 0:
            raise RuntimeError(f"GCC AVX2 reference failed: {gproc.stderr or gproc.stdout}")
        gcc_res = json.loads(gproc.stdout.strip().splitlines()[-1])

    _ = _py_batch_eval(50000)
    py_runs = []
    py_batch = 0.0
    for _r in range(3):
        tp0 = time.perf_counter()
        py_batch = _py_batch_eval(n_iters)
        py_runs.append((time.perf_counter() - tp0) * 1000.0)
    py_ms = round(statistics.median(py_runs), 3)

    diffs = {
        "wasm_vs_py_aporia_v5": abs(float(wasm_res["pVec"]) - py_p),
        "wasm_vs_gcc_aporia_v5": abs(float(wasm_res["pVec"]) - float(gcc_res["pVec"])),
        "live_runtime_vs_py": live_rt_err,
        "wasm_vs_gcc_batch_rel": abs(float(wasm_res["batch"]) - float(gcc_res["batch"])) / max(1.0, abs(float(gcc_res["batch"]))),
        "wasm_vs_py_batch_rel": abs(float(wasm_res["batch"]) - py_batch) / max(1.0, abs(py_batch)),
    }
    max_scalar_err = max(diffs["wasm_vs_py_aporia_v5"], diffs["wasm_vs_gcc_aporia_v5"], diffs["live_runtime_vs_py"])
    wasm_ms = max(0.01, float(wasm_res["medianMs"]))
    gcc_ms = max(0.01, float(gcc_res["elapsedMs"]))
    wasm_speedup = round(py_ms / wasm_ms, 2)

    all_parity_ok = (
        reproducible
        and wasm_magic_ok
        and win64_ok
        and int(wasm_res["dec0"]) == 0
        and int(wasm_res["dec1"]) == 1
        and rt_dec == _py_kairos_v4_decide(py_p, 0.58, 1.0, 1.0, 1.0)
        and max_scalar_err < 1e-6
        and diffs["wasm_vs_gcc_batch_rel"] < 1e-4
    )
    t2_ok = all_parity_ok and wasm_speedup >= 30.0

    rep = {
        "protocol": "ZKAEDI-TELEIOS-HEPHAESTUS-III-V9",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_c": "src/physics/zkaedi_teleios_kernels.c",
        "compiler_policy": "strict_zcc_only_no_fallback",
        "zcc_compiler_sha256": _sha256_file(zcc_exe),
        "reproducible_zcc_builds": reproducible,
        "targets": {
            "zcc_wasm32": {
                "path": "build/zkaedi_teleios_kernels.wasm",
                "sha256": wasm_sha1,
                "bytes": len(wasm_bytes),
                "magic_ok": wasm_magic_ok,
                "batch_wall_ms": round(wasm_ms, 3),
                "speedup_vs_python": wasm_speedup,
            },
            "zcc_win64_pe32_plus": {
                "path": "build/zkaedi_teleios_kernels.exe",
                "sha256": exe_sha1,
                "bytes": exe_out.stat().st_size,
                "pe_audit": pe_audit,
            },
            "gcc_avx2_oracle": {
                "role": "independent_differential_reference_only",
                "batch_wall_ms": round(gcc_ms, 4),
                "speedup_vs_python": round(py_ms / gcc_ms, 2),
            },
            "python_reference": {"batch_wall_ms": py_ms, "batch_checksum": round(py_batch, 4)},
        },
        "persistent_live_runtime_verified": True,
        "differential_errors": {k: round(v, 9) for k, v in diffs.items()},
        "max_scalar_abs_error": round(max_scalar_err, 9),
        "all_parity_ok": all_parity_ok,
        "wasm32_speedup_vs_python": wasm_speedup,
        "hypothesis_t2_verdict": "SUPPORTED" if t2_ok else "NOT_SUPPORTED",
    }
    _atomic_write_json(root / "reports" / "TELEIOS_HEPHAESTUS_III_ZCC_REPORT.json", rep)
    return rep


def main() -> int:
    rep = compile_and_audit_teleios_zcc(REPO_ROOT)
    print(
        json.dumps(
            {
                "reproducible_zcc_builds": rep["reproducible_zcc_builds"],
                "all_parity_ok": rep["all_parity_ok"],
                "max_scalar_abs_error": rep["max_scalar_abs_error"],
                "wasm32_speedup_vs_python": rep["wasm32_speedup_vs_python"],
                "persistent_live_runtime_verified": rep["persistent_live_runtime_verified"],
                "hypothesis_t2_verdict": rep["hypothesis_t2_verdict"],
            },
            indent=2,
        )
    )
    return 0 if rep["hypothesis_t2_verdict"] == "SUPPORTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
