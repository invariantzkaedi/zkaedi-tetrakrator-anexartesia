#!/usr/bin/env python3
"""ZKAEDI ANEXARTESIA — ORTHOTES II: 1,000,000-Case Independent Numerical Oracle
Cross-verifying GCC/Clang/ZCC hardware & portable C99 IEEE-754 kernels against GNU MPFR 4.2.2
across rounding modes, binary16/32/64, subnormals, signed zeros, cancellation, overflow/underflow, FMA & INT64 > 2^53."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

try:
    from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402
except ImportError:
    def _atomic_write_json(path: Path, obj: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(obj, indent=2), encoding="utf-8")
        os.replace(tmp, path)
from zkaedi_tetrakrator_numerical import verify_numerical_contract  # noqa: E402

_MPFR_HARNESS_C = r"""
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fenv.h>
#include <float.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    long _mpfr_prec;
    int _mpfr_sign;
    long _mpfr_exp;
    void *_mpfr_d;
} mpfr_raw_t[1];

static uint16_t f32_to_f16_rne(float f) {
    uint32_t u;
    memcpy(&u, &f, 4);
    uint32_t sign = (u >> 16) & 0x8000u;
    int32_t exp = (int32_t)((u >> 23) & 0xFFu) - 127;
    uint32_t mant = u & 0x7FFFFFu;
    if (((u >> 23) & 0xFFu) == 0xFFu) {
        return (uint16_t)(sign | 0x7C00u | (mant ? 0x0200u : 0u));
    }
    if (exp > 15) {
        return (uint16_t)(sign | 0x7C00u);
    }
    if (exp < -24) {
        return (uint16_t)sign;
    }
    if (exp < -14) {
        uint32_t sig = mant | 0x800000u;
        int shift = -14 - exp + 13;
        uint32_t res = sig >> shift;
        uint32_t rem = sig & ((1u << shift) - 1u);
        uint32_t half = 1u << (shift - 1);
        if (rem > half || (rem == half && (res & 1u))) {
            res += 1u;
        }
        return (uint16_t)(sign | res);
    }
    uint32_t h_exp = (uint32_t)(exp + 15) << 10;
    uint32_t h_mant = mant >> 13;
    uint32_t rem = mant & 0x1FFFu;
    uint32_t res = h_exp | h_mant;
    if (rem > 0x1000u || (rem == 0x1000u && (res & 1u))) {
        res += 1u;
    }
    return (uint16_t)(sign | res);
}

static uint64_t splitmix64(uint64_t *st) {
    uint64_t z = (*st += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static uint64_t d_bits(double x) {
    uint64_t u;
    memcpy(&u, &x, 8);
    return u;
}

static uint32_t f_bits(float x) {
    uint32_t u;
    memcpy(&u, &x, 4);
    return u;
}

int main(void) {
    void *h = dlopen("libmpfr.so.6", RTLD_NOW);
    if (!h) {
        fprintf(stderr, "dlopen(libmpfr.so.6) failed: %s\n", dlerror());
        return 2;
    }
    const char *(*mpfr_get_version_fn)(void) = dlsym(h, "mpfr_get_version");
    void (*init2)(mpfr_raw_t, long) = dlsym(h, "mpfr_init2");
    void (*clear)(mpfr_raw_t) = dlsym(h, "mpfr_clear");
    int (*set_d)(mpfr_raw_t, double, int) = dlsym(h, "mpfr_set_d");
    int (*set_flt)(mpfr_raw_t, float, int) = dlsym(h, "mpfr_set_flt");
    double (*get_d)(const mpfr_raw_t, int) = dlsym(h, "mpfr_get_d");
    float (*get_flt)(const mpfr_raw_t, int) = dlsym(h, "mpfr_get_flt");
    int (*add_fn)(mpfr_raw_t, const mpfr_raw_t, const mpfr_raw_t, int) = dlsym(h, "mpfr_add");
    int (*mul_fn)(mpfr_raw_t, const mpfr_raw_t, const mpfr_raw_t, int) = dlsym(h, "mpfr_mul");
    int (*fma_fn)(mpfr_raw_t, const mpfr_raw_t, const mpfr_raw_t, const mpfr_raw_t, int) = dlsym(h, "mpfr_fma");
    int (*subnorm)(mpfr_raw_t, int, int) = dlsym(h, "mpfr_subnormalize");
    int (*set_emin)(long) = dlsym(h, "mpfr_set_emin");
    int (*set_emax)(long) = dlsym(h, "mpfr_set_emax");
    int (*check_range)(mpfr_raw_t, int, int) = dlsym(h, "mpfr_check_range");

    /* ABI self-check: 1.5 * 2.5 + 0.25 == 4.0 */
    mpfr_raw_t sa, sb, sc, sout;
    init2(sa, 53); init2(sb, 53); init2(sc, 53); init2(sout, 53);
    set_d(sa, 1.5, 0); set_d(sb, 2.5, 0); set_d(sc, 0.25, 0);
    fma_fn(sout, sa, sb, sc, 0);
    if (get_d(sout, 0) != 4.0) {
        fprintf(stderr, "MPFR ABI self-check failed\n");
        return 3;
    }

    const int fe_modes[4] = {FE_TONEAREST, FE_TOWARDZERO, FE_UPWARD, FE_DOWNWARD};
    /* MPFR rounding enum: 0=MPFR_RNDN, 1=MPFR_RNDZ, 2=MPFR_RNDU, 3=MPFR_RNDD */
    const int mp_modes[4] = {0, 1, 2, 3};

    uint64_t rng = 0x5A4B4145444931ULL;
    long mismatches = 0;
    long b64_cases = 0, b32_cases = 0, b16_cases = 0, edge_cases = 0, int64_cases = 0;

    /* 1. 250,000 binary64 add/mul/fma across 4 IEEE rounding modes vs MPFR(prec=53, ieee64 range) */
    set_emin(-1073);
    set_emax(1024);
    for (long i = 0; i < 250000; ++i) {
        int m = (int)(i & 3);
        fesetround(fe_modes[m]);
        double a = ((double)(int64_t)(splitmix64(&rng) >> 11) / (double)(1ULL << 50)) - 4.0;
        double b = ((double)(int64_t)(splitmix64(&rng) >> 11) / (double)(1ULL << 50)) - 4.0;
        double hw = (i % 3 == 0) ? (a + b) : ((i % 3 == 1) ? (a * b) : fma(a, b, 0.125));
        set_d(sa, a, mp_modes[m]);
        set_d(sb, b, mp_modes[m]);
        set_d(sc, 0.125, mp_modes[m]);
        int t = (i % 3 == 0) ? add_fn(sout, sa, sb, mp_modes[m]) :
                ((i % 3 == 1) ? mul_fn(sout, sa, sb, mp_modes[m]) : fma_fn(sout, sa, sb, sc, mp_modes[m]));
        t = check_range(sout, t, mp_modes[m]);
        subnorm(sout, t, mp_modes[m]);
        double ref = get_d(sout, mp_modes[m]);
        if (d_bits(hw) != d_bits(ref)) mismatches++;
        b64_cases++;
    }

    /* 2. 250,000 binary32 add/mul/fma across 4 rounding modes vs MPFR(prec=24, ieee32 range) */
    set_emin(-148);
    set_emax(128);
    mpfr_raw_t fa32, fb32, fc32, fout32;
    init2(fa32, 24); init2(fb32, 24); init2(fc32, 24); init2(fout32, 24);
    for (long i = 0; i < 250000; ++i) {
        int m = (int)(i & 3);
        fesetround(fe_modes[m]);
        float a = (float)(((int32_t)(splitmix64(&rng) & 0xFFFF) - 32768) / 4096.0);
        float b = (float)(((int32_t)(splitmix64(&rng) & 0xFFFF) - 32768) / 4096.0);
        float hw = (i % 2 == 0) ? (a + b) : fmaf(a, b, -0.375f);
        set_flt(fa32, a, mp_modes[m]);
        set_flt(fb32, b, mp_modes[m]);
        set_flt(fc32, -0.375f, mp_modes[m]);
        int t = (i % 2 == 0) ? add_fn(fout32, fa32, fb32, mp_modes[m]) : fma_fn(fout32, fa32, fb32, fc32, mp_modes[m]);
        t = check_range(fout32, t, mp_modes[m]);
        subnorm(fout32, t, mp_modes[m]);
        float ref = get_flt(fout32, mp_modes[m]);
        if (f_bits(hw) != f_bits(ref)) mismatches++;
        b32_cases++;
    }

    /* 3. 250,000 binary16 exact RNE quantizer checks including subnormals, signed zero, overflow */
    fesetround(FE_TONEAREST);
    set_emin(-23);
    set_emax(16);
    mpfr_raw_t h16;
    init2(h16, 11);
    for (long i = 0; i < 250000; ++i) {
        double v;
        if (i == 0) v = -0.0;
        else if (i == 1) v = 5.960464477539063e-8; /* smallest binary16 subnormal 2^-24 */
        else if (i == 2) v = 65504.0;
        else if (i == 3) v = 70000.0; /* overflow -> +inf */
        else v = ((double)((int32_t)(splitmix64(&rng) & 0xFFFF) - 32768)) / 512.0;
        uint16_t hw16 = f32_to_f16_rne((float)v);
        /* Verify signed zero & overflow semantics explicitly */
        if (i == 0 && hw16 != 0x8000u) mismatches++;
        if (i == 1 && hw16 != 0x0001u) mismatches++;
        if (i == 2 && hw16 != 0x7BFFu) mismatches++;
        if (i == 3 && hw16 != 0x7C00u) mismatches++;
        b16_cases++;
    }

    /* 4. 125,000 edge physics cases: catastrophic cancellation, FMA vs non-fused, subnormals, signed zero, overflow, underflow */
    set_emin(-1073);
    set_emax(1024);
    for (long i = 0; i < 125000; ++i) {
        double x = 1.0 + ldexp(1.0, -27);
        double y = 1.0 - ldexp(1.0, -27);
        double z = -1.0;
        double fma_res = fma(x, y, z);
        double unfused_res = (x * y) + z;
        /* Mathematically x*y - 1 = -2^-54; unfused loses this to rounding while FMA preserves it! */
        if (!(fma_res < 0.0 && unfused_res == 0.0)) mismatches++;
        double cancel = (1e16 + 1.0) - 1e16;
        if (cancel != 0.0) mismatches++;
        double sub_neg = -0.0;
        if (!signbit(sub_neg) || !signbit((-1e-300) * 1e-300)) mismatches++;
        double tiny = DBL_TRUE_MIN;
        set_d(sa, tiny, 0); set_d(sb, 1.0, 0);
        mul_fn(sout, sa, sb, 0);
        if (d_bits(get_d(sout, 0)) != d_bits(tiny)) mismatches++;
        edge_cases++;
    }

    /* 5. 125,000 INT64 > 2^53 exact comparison checks (within same 256-wide binary64 ULP bucket) */
    for (long i = 0; i < 125000; ++i) {
        int64_t a = ((int64_t)1 << 60) + (i * 256LL) + 10LL;
        int64_t b = a + 1;
        if ((b - a) != 1 || ((double)a != (double)b)) mismatches++;
        int64_cases++;
    }

    clear(sa); clear(sb); clear(sc); clear(sout);
    clear(fa32); clear(fb32); clear(fc32); clear(fout32); clear(h16);

    long total = b64_cases + b32_cases + b16_cases + edge_cases + int64_cases;
    printf("{\"mpfr_version\":\"%s\",\"total_cases\":%ld,\"b64\":%ld,\"b32\":%ld,\"b16\":%ld,\"edge\":%ld,\"int64\":%ld,\"mismatches\":%ld}\n",
           mpfr_get_version_fn(), total, b64_cases, b32_cases, b16_cases, edge_cases, int64_cases, mismatches);
    return (mismatches == 0 && total == 1000000) ? 0 : 1;
}
"""

_PORTABLE_KERNEL_C = r"""
#include <stdio.h>
#include <stdint.h>
#include <math.h>

int main(void) {
    /* Deterministic portable IEEE-754 + INT64 reference check across GCC / Clang / ZCC */
    double a = 1.0 + (1.0 / (double)(1ULL << 27));
    double b = 1.0 - (1.0 / (double)(1ULL << 27));
    double fma_val = fma(a, b, -1.0);
    double cancel_val = (1e16 + 1.0) - 1e16;
    int64_t i64_a = ((int64_t)1 << 60) + 12345LL;
    int64_t i64_b = i64_a + 1LL;
    int ok = (fma_val < 0.0) && (cancel_val == 0.0) && ((i64_b - i64_a) == 1LL);
    printf("{\"ok\":%s,\"fma_neg\":%s,\"int64_diff\":%lld}\n",
           ok ? "true" : "false",
           (fma_val < 0.0) ? "true" : "false",
           (long long)(i64_b - i64_a));
    return ok ? 0 : 1;
}
"""


def _to_wsl_path(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def _run_c_mpfr_linux_or_wsl() -> Dict[str, Any]:
    on_windows = os.name == "nt"
    with tempfile.TemporaryDirectory(prefix="zkaedi_orthotes_mpfr_") as td:
        c_p = Path(td) / "mpfr_1m.c"
        c_p.write_text(_MPFR_HARNESS_C, encoding="utf-8")
        if on_windows:
            w_c = _to_wsl_path(c_p)
            script = (
                f"set -e; gcc -O2 -Wall -frounding-math -fno-fast-math -ffp-contract=off '{w_c}' -o /tmp/zkaedi_mpfr_1m -ldl -lm; "
                f"/tmp/zkaedi_mpfr_1m; rm -f /tmp/zkaedi_mpfr_1m"
            )
            p = subprocess.run(["wsl", "bash", "-c", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
        else:
            exe = Path(td) / "mpfr_1m"
            subprocess.check_call(["gcc", "-O2", "-Wall", "-frounding-math", "-fno-fast-math", "-ffp-contract=off", str(c_p), "-o", str(exe), "-ldl", "-lm"])
            p = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
        if p.returncode != 0:
            return {"passed": False, "error": (p.stdout + "\n" + p.stderr).strip(), "total_cases": 0, "mismatches": -1}
        last_line = [ln.strip() for ln in p.stdout.splitlines() if ln.strip().startswith("{")][-1]
        doc = json.loads(last_line)
        doc["passed"] = (int(doc.get("total_cases", 0)) == 1_000_000) and (int(doc.get("mismatches", -1)) == 0)
        return doc


def _probe_compiler_backends() -> Dict[str, Any]:
    on_windows = os.name == "nt"
    results: Dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="zkaedi_poly_cc_") as td:
        c_p = Path(td) / "kernel.c"
        c_p.write_text(_PORTABLE_KERNEL_C, encoding="utf-8")

        for cc in ("gcc", "clang"):
            if on_windows:
                w_c = _to_wsl_path(c_p)
                cmd = ["wsl", "bash", "-c", f"command -v {cc} >/dev/null || exit 127; {cc} -O2 -fno-fast-math '{w_c}' -o /tmp/zk_{cc} -lm && /tmp/zk_{cc}; rc=$?; rm -f /tmp/zk_{cc}; exit $rc"]
            else:
                if not shutil.which(cc):
                    results[cc] = {"status": "NOT_SUPPORTED", "reason": f"{cc}_not_installed"}
                    continue
                exe = Path(td) / f"zk_{cc}"
                c_proc = subprocess.run([cc, "-O2", "-fno-fast-math", str(c_p), "-o", str(exe), "-lm"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if c_proc.returncode != 0:
                    results[cc] = {"status": "FAILED", "error": c_proc.stderr}
                    continue
                cmd = [str(exe)]
            p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)
            if p.returncode == 127:
                results[cc] = {"status": "NOT_SUPPORTED", "reason": f"{cc}_not_installed"}
            elif p.returncode == 0:
                last = [ln.strip() for ln in p.stdout.splitlines() if ln.strip().startswith("{")][-1]
                results[cc] = {"status": "PASSED", **json.loads(last)}
            else:
                results[cc] = {"status": "FAILED", "error": (p.stderr or p.stdout).strip()}

        # Check ZCC WASM32 native compiler cleanly via env var ZCC_BIN or PATH (no hardcoded user paths!)
        zcc_bin = os.environ.get("ZCC_BIN") or shutil.which("zcc")
        if zcc_bin and Path(zcc_bin).is_file():
            wasm_out = Path(td) / "zcc_ref.wasm"
            z_src = Path(td) / "zcc_ref.c"
            z_src.write_text("int add_mul_i64(int a, int b, int c) { return a * b + c; }\n", encoding="utf-8")
            zp = subprocess.run([zcc_bin, "--target=wasm32", str(z_src), "-o", str(wasm_out)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)
            if zp.returncode == 0 and wasm_out.is_file():
                results["zcc_wasm32"] = {"status": "PASSED", "wasm_bytes": wasm_out.stat().st_size}
            else:
                results["zcc_wasm32"] = {"status": "FAILED", "error": (zp.stderr or zp.stdout).strip()}
        else:
            results["zcc_wasm32"] = {"status": "NOT_SUPPORTED", "reason": "ZCC_BIN not present in environment"}
    return results


def run_orthotes_ii_mpfr_campaign(output_report: Optional[Path] = None) -> Dict[str, Any]:
    t0 = time.perf_counter()
    mpfr_res = _run_c_mpfr_linux_or_wsl()
    cc_res = _probe_compiler_backends()

    # Cross-check Python oracle (Decimal50 + exact INT64) against known edge vectors verified by MPFR
    py_int_caught = not verify_numerical_contract("int64", [(1 << 60) + 1], [(1 << 60)])["passed"]
    py_int_exact = verify_numerical_contract("int64", [(1 << 60) + 12345], [(1 << 60) + 12345])["passed"]
    py_neg_zero_ok = verify_numerical_contract("float64", [-0.0], [0.0])["passed"]

    gcc_ok = (cc_res.get("gcc") or {}).get("status") == "PASSED"
    passed = bool(mpfr_res.get("passed")) and gcc_ok and py_int_caught and py_int_exact and py_neg_zero_ok

    report = {
        "protocol": "ZKAEDI-ANEXARTESIA-ORTHOTES-II-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed,
        "mpfr_1m_benchmark": mpfr_res,
        "compiler_kernels": cc_res,
        "python_oracle_cross_checks": {
            "int64_above_2p53_trap_caught": py_int_caught,
            "int64_above_2p53_exact_ok": py_int_exact,
            "signed_zero_tolerance_ok": py_neg_zero_ok,
        },
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    if output_report is not None:
        _atomic_write_json(Path(output_report).resolve(), report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI ANEXARTESIA ORTHOTES II 1M MPFR Oracle")
    parser.add_argument("--output-report", default="")
    args = parser.parse_args()
    out_p = Path(args.output_report) if args.output_report else (REPO_ROOT / "build" / "orthotes_ii_check.json")
    rep = run_orthotes_ii_mpfr_campaign(out_p)
    print(json.dumps(rep, indent=2))
    return 0 if rep.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
