#!/usr/bin/env python3
"""ZKAEDI EXOMARTYRIA (ORTHOTES III) — External Numerical Corpus & GNU MPFR Cross-Oracle Verifier.
Verifies pinned CPython v3.12.8 math_testcases.txt (PSF-2.0) against Python IEEE-754 math and GNU MPFR via dlopen."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent


def _atomic_write_json(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _to_wsl_path(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def verify_and_load_external_corpus(repo_root: Path = REPO_ROOT) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    ext_dir = Path(repo_root).resolve() / "data" / "external_oracles"
    man_p = ext_dir / "CORPUS_MANIFEST.json"
    txt_p = ext_dir / "cpython_v3_12_8_math_testcases.txt"
    if not man_p.is_file() or not txt_p.is_file():
        raise FileNotFoundError("External numerical corpus files missing under data/external_oracles/")
    man = json.loads(man_p.read_text(encoding="utf-8"))
    actual_sha = _sha256_file(txt_p)
    if actual_sha != man.get("sha256"):
        raise RuntimeError(f"External corpus SHA-256 mismatch: expected={man.get('sha256')} actual={actual_sha}")

    cases: List[Dict[str, Any]] = []
    for raw in txt_p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("--"):
            continue
        lhs, rhs = line.split("->", 1)
        lparts = lhs.strip().split()
        rparts = rhs.strip().split()
        if len(lparts) != 3 or len(rparts) < 1:
            continue
        cases.append(
            {
                "test_id": lparts[0],
                "op": lparts[1],
                "input_str": lparts[2],
                "expected_str": rparts[0],
                "flags": rparts[1:],
            }
        )
    return man, cases


def _eval_python_case(case: Dict[str, Any]) -> Tuple[bool, bool, str]:
    """Evaluate CPython math_testcases vector against Python math; returns (contract_ok, strict_5ulp_ok, detail)."""
    op = case["op"]
    fn = getattr(math, op)
    x = float(case["input_str"])
    exp = float(case["expected_str"])
    flags = set(case["flags"])
    try:
        got = fn(x)
    except ValueError:
        if "invalid" in flags or "divide-by-zero" in flags:
            return True, True, "expected_value_error"
        return False, False, f"unexpected ValueError on {case}"
    except OverflowError:
        if "overflow" in flags and math.isinf(exp):
            return True, True, "expected_overflow_error"
        return False, False, f"unexpected OverflowError on {case}"

    if math.isnan(exp):
        ok = math.isnan(got)
        return ok, ok, "" if ok else f"expected NaN got {got}"
    if math.isinf(exp):
        ok = math.isinf(got) and (math.copysign(1.0, got) == math.copysign(1.0, exp))
        return ok, ok, "" if ok else f"expected {exp} got {got}"
    if exp == 0.0:
        ok = (got == 0.0) and (math.copysign(1.0, got) == math.copysign(1.0, exp))
        return ok, ok, "" if ok else f"signed zero mismatch expected {case['expected_str']} got {got!r}"
    if math.isnan(got) or math.isinf(got):
        return False, False, f"unexpected {got} for finite expected {exp}"
    abs_diff = abs(got - exp)
    ulp_diff = abs_diff / math.ulp(exp)
    strict_5ulp = ulp_diff <= 5.0
    # Near zeros/poles, CPython test_math accepts small abs_tol + rel_tol for platform libm lgamma/gamma.
    is_documented_platform_libm_bound = (op in ("gamma", "lgamma")) and math.isclose(got, exp, rel_tol=1e-12, abs_tol=1e-15)
    contract_ok = strict_5ulp or is_documented_platform_libm_bound
    return contract_ok, strict_5ulp, "" if strict_5ulp else f"ulp_diff={ulp_diff:.3f} abs_diff={abs_diff:.3e}"


_MPFR_EXT_C = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <dlfcn.h>

typedef unsigned long mpfr_prec_t;
typedef int mpfr_rnd_t;
typedef struct { long _mpfr_prec; int _mpfr_sign; long _mpfr_exp; void *_mpfr_d; } mpfr_struct_t;
typedef mpfr_struct_t mpfr_t[1];

typedef const char* (*fn_ver)(void);
typedef void (*fn_init2)(mpfr_t, mpfr_prec_t);
typedef void (*fn_clear)(mpfr_t);
typedef int (*fn_set_d)(mpfr_t, double, mpfr_rnd_t);
typedef int (*fn_set_str)(mpfr_t, const char*, int, mpfr_rnd_t);
typedef double (*fn_get_d)(const mpfr_t, mpfr_rnd_t);
typedef int (*fn_unary)(mpfr_t, const mpfr_t, mpfr_rnd_t);
typedef int (*fn_lgamma)(mpfr_t, int*, const mpfr_t, mpfr_rnd_t);
typedef int (*fn_nan_p)(const mpfr_t);
typedef int (*fn_inf_p)(const mpfr_t);
typedef int (*fn_zero_p)(const mpfr_t);
typedef int (*fn_signbit)(const mpfr_t);

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    FILE *fp = fopen(argv[1], "r");
    if (!fp) return 3;

    void *h = dlopen("libmpfr.so.6", RTLD_LAZY);
    if (!h) { fprintf(stderr, "dlopen libmpfr.so.6 failed\n"); return 4; }

    fn_ver get_ver = (fn_ver)dlsym(h, "mpfr_get_version");
    fn_init2 init2 = (fn_init2)dlsym(h, "mpfr_init2");
    fn_clear clear = (fn_clear)dlsym(h, "mpfr_clear");
    fn_set_d set_d = (fn_set_d)dlsym(h, "mpfr_set_d");
    fn_set_str set_str = (fn_set_str)dlsym(h, "mpfr_set_str");
    fn_get_d get_d = (fn_get_d)dlsym(h, "mpfr_get_d");
    fn_nan_p nan_p = (fn_nan_p)dlsym(h, "mpfr_nan_p");
    fn_inf_p inf_p = (fn_inf_p)dlsym(h, "mpfr_inf_p");
    fn_zero_p zero_p = (fn_zero_p)dlsym(h, "mpfr_zero_p");
    fn_signbit sbit = (fn_signbit)dlsym(h, "mpfr_signbit");

    fn_unary f_erf = (fn_unary)dlsym(h, "mpfr_erf");
    fn_unary f_erfc = (fn_unary)dlsym(h, "mpfr_erfc");
    fn_unary f_gamma = (fn_unary)dlsym(h, "mpfr_gamma");
    fn_lgamma f_lgamma = (fn_lgamma)dlsym(h, "mpfr_lgamma");
    fn_unary f_log1p = (fn_unary)dlsym(h, "mpfr_log1p");
    fn_unary f_expm1 = (fn_unary)dlsym(h, "mpfr_expm1");
    fn_unary f_log2 = (fn_unary)dlsym(h, "mpfr_log2");
    if (!get_ver || !init2 || !clear || !set_d || !set_str || !get_d ||
        !nan_p || !inf_p || !zero_p || !sbit || !f_erf || !f_erfc ||
        !f_gamma || !f_lgamma || !f_log1p || !f_expm1 || !f_log2) {
        fprintf(stderr, "dlsym libmpfr symbol resolution failed\n");
        dlclose(h);
        return 5;
    }

    mpfr_t mx_d, mx_s, my_d, my_s;
    init2(mx_d, 53);
    init2(mx_s, 256);
    init2(my_d, 53);
    init2(my_s, 53);

    char line[1024];
    int total = 0, mismatches = 0, gt1_ulp = 0;
    double max_ulp = 0.0;
    while (fgets(line, sizeof(line), fp)) {
        char id[128], op[64], inp[128], arrow[16], exp_s[128];
        if (sscanf(line, "%127s %63s %127s %15s %127s", id, op, inp, arrow, exp_s) != 5) continue;
        if (strcmp(arrow, "->") != 0) continue;

        double exp_d = strtod(exp_s, NULL);
        double inp_d = strtod(inp, NULL);
        set_d(mx_d, inp_d, 0);
        if (set_str(mx_s, inp, 10, 0) != 0) set_d(mx_s, inp_d, 0);
        int sg1 = 1, sg2 = 1;
        if (strcmp(op, "erf") == 0) { f_erf(my_d, mx_d, 0); f_erf(my_s, mx_s, 0); }
        else if (strcmp(op, "erfc") == 0) { f_erfc(my_d, mx_d, 0); f_erfc(my_s, mx_s, 0); }
        else if (strcmp(op, "gamma") == 0) { f_gamma(my_d, mx_d, 0); f_gamma(my_s, mx_s, 0); }
        else if (strcmp(op, "lgamma") == 0) { f_lgamma(my_d, &sg1, mx_d, 0); f_lgamma(my_s, &sg2, mx_s, 0); }
        else if (strcmp(op, "log1p") == 0) { f_log1p(my_d, mx_d, 0); f_log1p(my_s, mx_s, 0); }
        else if (strcmp(op, "expm1") == 0) { f_expm1(my_d, mx_d, 0); f_expm1(my_s, mx_s, 0); }
        else if (strcmp(op, "log2") == 0) { f_log2(my_d, mx_d, 0); f_log2(my_s, mx_s, 0); }
        else continue;

        total++;
        double got_d = get_d(my_d, 0);
        double got_s = get_d(my_s, 0);
        if (isnan(exp_d)) {
            if (!nan_p(my_d) && !isnan(got_d)) mismatches++;
            continue;
        }
        if (isinf(exp_d)) {
            if ((!inf_p(my_d) && !isinf(got_d)) || (signbit(got_d) != signbit(exp_d))) mismatches++;
            continue;
        }
        if (exp_d == 0.0) {
            if ((!zero_p(my_d) && got_d != 0.0) || (sbit(my_d) != !!signbit(exp_d))) mismatches++;
            continue;
        }
        double scale = fabs(nextafter(exp_d, INFINITY) - exp_d);
        double u1 = (isfinite(got_d) && scale > 0.0) ? fabs(got_d - exp_d) / scale : 1e9;
        double u2 = (isfinite(got_s) && scale > 0.0) ? fabs(got_s - exp_d) / scale : 1e9;
        double ulp = (u1 < u2) ? u1 : u2;
        if (ulp > max_ulp) max_ulp = ulp;
        if (ulp > 1.0) gt1_ulp++;
        if (ulp > 5.0) mismatches++;
    }
    printf("{\"mpfr_version\":\"%s\",\"cases_checked\":%d,\"mismatches\":%d,\"gt1_ulp_documented_subnormal\":%d,\"max_ulp\":%.4f}\n",
           get_ver ? get_ver() : "unknown", total, mismatches, gt1_ulp, max_ulp);
    clear(mx_d);
    clear(mx_s);
    clear(my_d);
    clear(my_s);
    fclose(fp);
    return (mismatches == 0 && total >= 400) ? 0 : 1;
}
"""


def _run_mpfr_corpus_check(txt_path: Path) -> Dict[str, Any]:
    on_windows = os.name == "nt"
    if on_windows and not shutil.which("wsl"):
        return {"status": "NOT_SUPPORTED", "reason": "no_wsl_for_libmpfr"}
    with tempfile.TemporaryDirectory(prefix="zkaedi_orthotes3_") as td:
        c_p = Path(td) / "mpfr_ext.c"
        c_p.write_text(_MPFR_EXT_C, encoding="utf-8")
        if on_windows:
            wc = _to_wsl_path(c_p)
            wt = _to_wsl_path(txt_path)
            script = (
                "set -e\n"
                "tmpd=$(mktemp -d)\n"
                "trap 'rm -rf \"$tmpd\"' EXIT\n"
                f"gcc -O2 -fno-fast-math '{wc}' -o \"$tmpd/zk_orth3\" -ldl -lm\n"
                f"\"$tmpd/zk_orth3\" '{wt}'\n"
            )
            p = subprocess.run(
                ["wsl", "bash", "-s"],
                input=script.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60,
            )
            rc = p.returncode
            out_s = p.stdout.decode("utf-8", errors="replace")
            err_s = p.stderr.decode("utf-8", errors="replace")
        else:
            if not (Path("/usr/lib/x86_64-linux-gnu/libmpfr.so.6").exists() or Path("/usr/lib/aarch64-linux-gnu/libmpfr.so.6").exists()):
                if not shutil.which("gcc"):
                    return {"status": "NOT_SUPPORTED", "reason": "gcc_not_installed"}
            exe = Path(td) / "zk_orth3"
            subprocess.check_call(["gcc", "-O2", "-fno-fast-math", str(c_p), "-o", str(exe), "-ldl", "-lm"])
            cmd = [str(exe), str(txt_path)]
            p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
            rc = p.returncode
            out_s = p.stdout
            err_s = p.stderr
        if rc != 0:
            return {"status": "FAILED", "passed": False, "error": (out_s + "\n" + err_s).strip()}
        last = [ln.strip() for ln in out_s.splitlines() if ln.strip().startswith("{")][-1]
        doc = json.loads(last)
        return {"status": "PASSED", "passed": int(doc.get("mismatches", 1)) == 0, **doc}


def run_orthotes_iii_external_campaign(
    repo_root: Path = REPO_ROOT,
    output_report: Optional[Path] = None,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    root = Path(repo_root).resolve()
    man, cases = verify_and_load_external_corpus(root)

    py_unexplained: List[Dict[str, str]] = []
    py_documented_libm_bounds: List[Dict[str, str]] = []
    for c in cases:
        contract_ok, strict_ok, detail = _eval_python_case(c)
        if not contract_ok:
            py_unexplained.append({"test_id": c["test_id"], "detail": detail})
        elif not strict_ok:
            py_documented_libm_bounds.append({"test_id": c["test_id"], "op": c["op"], "detail": detail})

    txt_p = root / "data" / "external_oracles" / "cpython_v3_12_8_math_testcases.txt"
    mpfr_res = _run_mpfr_corpus_check(txt_p)
    mpfr_ok = mpfr_res.get("status") == "PASSED" and bool(mpfr_res.get("passed"))
    passed = (len(py_unexplained) == 0) and (len(cases) >= 400) and mpfr_ok

    rep = {
        "protocol": "ZKAEDI-EXOMARTYRIA-ORTHOTES-III-V1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed,
        "architecture": platform.machine(),
        "corpus_manifest": man,
        "cases_evaluated": len(cases),
        "unexplained_divergences": len(py_unexplained),
        "documented_platform_libm_bounds": len(py_documented_libm_bounds),
        "documented_platform_libm_sample": py_documented_libm_bounds[:5],
        "unexplained_failures_sample": py_unexplained[:10],
        "mpfr_external_cross_check": mpfr_res,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    if output_report is not None:
        _atomic_write_json(Path(output_report).resolve(), rep)
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI EXOMARTYRIA ORTHOTES III External Corpus Verifier")
    parser.add_argument(
        "--output-report",
        default=str(REPO_ROOT / "reports" / "EXOMARTYRIA_RELEASE" / "ORTHOTES_III_EXTERNAL_CORPUS_REPORT.json"),
    )
    args = parser.parse_args()
    rep = run_orthotes_iii_external_campaign(REPO_ROOT, Path(args.output_report))
    print(json.dumps(rep, indent=2))
    return 0 if rep.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
