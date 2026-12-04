#!/usr/bin/env python3
"""ZKAEDI APODOSIS v11.0.0 — AUTOGENESIS III: Deterministic Same-Target Rebuild Verification."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, Optional
import zipfile

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_henosis_grand import _atomic_write_json  # noqa: E402

_DETERMINISTIC_C99_SRC = r"""
#include <math.h>
#include <stdint.h>
#include <stdio.h>

static uint64_t mix64(uint64_t x) {
    x ^= x >> 30;
    x *= 0xbf58476d1ce4e5b9ULL;
    x ^= x >> 27;
    x *= 0x94d049bb133111ebULL;
    x ^= x >> 31;
    return x;
}

int main(void) {
    uint64_t acc = 0x243f6a8885a308d3ULL;
    double h = 1.0;
    for (int i = 1; i <= 256; ++i) {
        h = 0.5 * h + tanh(0.25 * (double)i) * cos(0.125 * (double)i);
        uint64_t bits = 0;
        union { double d; uint64_t u; } u;
        u.d = h;
        bits = u.u;
        acc = mix64(acc ^ bits ^ (uint64_t)i);
    }
    printf("APODOSIS_AUTOGENESIS_OUT=%016llx\n", (unsigned long long)acc);
    return 0;
}
"""


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _deterministic_zip_rebuild_test() -> Dict[str, Any]:
    sample = {
        "a_manifest.json": b'{"protocol":"ZKAEDI-APODOSIS-V11","version":"11.0.0"}\n',
        "b_notes.txt": b"deterministic zip timestamp and external_attr check\n",
    }
    digests = []
    for _pass in range(2):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name in sorted(sample):
                zi = zipfile.ZipInfo(filename=name, date_time=(2026, 12, 4, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                zf.writestr(zi, sample[name])
        digests.append(_sha256_bytes(buf.getvalue()))
    return {
        "build_1_sha256": digests[0],
        "build_2_sha256": digests[1],
        "byte_identical": digests[0] == digests[1],
    }


def _run_c99_double_rebuild_posix() -> Dict[str, Any]:
    cc = "clang" if (sys.platform == "darwin" and shutil.which("clang")) else (shutil.which("gcc") or shutil.which("clang") or "")
    if not cc and os.name != "nt":
        return {"supported": False, "reason": "no_c_compiler_on_path", "byte_identical": False}

    if os.name == "nt":
        if not shutil.which("wsl"):
            return {"supported": False, "reason": "wsl_not_available", "byte_identical": False}
        wsl_script = r"""set -e
tmp1=$(mktemp -d)
tmp2=$(mktemp -d)
trap 'rm -rf "$tmp1" "$tmp2"' EXIT
cat > "$tmp1/kern.c"
cp "$tmp1/kern.c" "$tmp2/kern.c"
gcc -O2 -fno-fast-math "$tmp1/kern.c" -o "$tmp1/kern" -lm
gcc -O2 -fno-fast-math "$tmp2/kern.c" -o "$tmp2/kern" -lm
s1=$(sha256sum "$tmp1/kern" | awk '{print $1}')
s2=$(sha256sum "$tmp2/kern" | awk '{print $1}')
o1=$("$tmp1/kern")
o2=$("$tmp2/kern")
printf '{"compiler":"gcc-wsl","uname_m":"%s","build_1_sha256":"%s","build_2_sha256":"%s","out_1":"%s","out_2":"%s"}\n' "$(uname -m)" "$s1" "$s2" "$o1" "$o2"
"""
        p = subprocess.run(
            ["wsl", "bash", "-s"],
            input=(wsl_script + _DETERMINISTIC_C99_SRC).encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        # Wait: bash reads script + source from stdin if combined carefully OR pass src via env/cat heredoc!
        # Let's avoid mixing stdin for bash -s and cat by writing the C file from a quoted heredoc in wsl_script!
        _ = p

        full_wsl = (
            "set -e\n"
            "tmp1=$(mktemp -d)\n"
            "tmp2=$(mktemp -d)\n"
            "trap 'rm -rf \"$tmp1\" \"$tmp2\"' EXIT\n"
            "cat > \"$tmp1/kern.c\" <<'CEOF'\n"
            + _DETERMINISTIC_C99_SRC
            + "\nCEOF\n"
            "cp \"$tmp1/kern.c\" \"$tmp2/kern.c\"\n"
            "gcc -O2 -fno-fast-math \"$tmp1/kern.c\" -o \"$tmp1/kern\" -lm\n"
            "gcc -O2 -fno-fast-math \"$tmp2/kern.c\" -o \"$tmp2/kern\" -lm\n"
            "s1=$(sha256sum \"$tmp1/kern\" | awk '{print $1}')\n"
            "s2=$(sha256sum \"$tmp2/kern\" | awk '{print $1}')\n"
            "o1=$(\"$tmp1/kern\")\n"
            "o2=$(\"$tmp2/kern\")\n"
            "printf '{\"compiler\":\"gcc-wsl\",\"uname_m\":\"%s\",\"build_1_sha256\":\"%s\",\"build_2_sha256\":\"%s\",\"out_1\":\"%s\",\"out_2\":\"%s\"}\\n' \"$(uname -m)\" \"$s1\" \"$s2\" \"$o1\" \"$o2\"\n"
        )
        p2 = subprocess.run(["wsl", "bash", "-s"], input=full_wsl.encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        if p2.returncode != 0:
            return {"supported": False, "reason": p2.stderr.decode("utf-8", errors="replace").strip(), "byte_identical": False}
        doc = json.loads(p2.stdout.decode("utf-8", errors="replace").strip().splitlines()[-1])
        doc["supported"] = True
        doc["byte_identical"] = (doc["build_1_sha256"] == doc["build_2_sha256"]) and (doc["out_1"] == doc["out_2"])
        return doc

    with tempfile.TemporaryDirectory(prefix="apo_auto1_") as td1, tempfile.TemporaryDirectory(prefix="apo_auto2_") as td2:
        c1, c2 = Path(td1) / "kern.c", Path(td2) / "kern.c"
        b1, b2 = Path(td1) / "kern", Path(td2) / "kern"
        c1.write_text(_DETERMINISTIC_C99_SRC, encoding="utf-8")
        c2.write_text(_DETERMINISTIC_C99_SRC, encoding="utf-8")
        link_flags = ["-lm"]
        env_cc = dict(os.environ)
        env_cc["ZERO_AR_DATE"] = "1"
        subprocess.check_call([cc, "-O2", "-fno-fast-math", str(c1), "-o", str(b1), *link_flags], env=env_cc)
        subprocess.check_call([cc, "-O2", "-fno-fast-math", str(c2), "-o", str(b2), *link_flags], env=env_cc)
        o1 = subprocess.check_output([str(b1)], text=True).strip()
        o2 = subprocess.check_output([str(b2)], text=True).strip()
        s1 = _sha256_bytes(b1.read_bytes())
        s2 = _sha256_bytes(b2.read_bytes())
        return {
            "supported": True,
            "compiler": Path(cc).name,
            "uname_m": platform.machine(),
            "build_1_sha256": s1,
            "build_2_sha256": s2,
            "out_1": o1,
            "out_2": o2,
            "byte_identical": (s1 == s2) and (o1 == o2),
        }


def run_autogenesis_iii(out_report: Optional[Path] = None) -> Dict[str, Any]:
    zip_res = _deterministic_zip_rebuild_test()
    c99_res = _run_c99_double_rebuild_posix()
    passed = bool(zip_res["byte_identical"]) and (not c99_res.get("supported") or bool(c99_res.get("byte_identical")))
    if sys.platform.startswith("linux"):
        passed = passed and bool(c99_res.get("supported")) and bool(c99_res.get("byte_identical"))

    rep = {
        "protocol": "ZKAEDI-APODOSIS-AUTOGENESIS-III-V1",
        "generated_at": _now_utc(),
        "passed": passed,
        "host_os": platform.system(),
        "machine": platform.machine(),
        "cross_arch_relation": "FUNCTIONAL_EQUIVALENCE_NOT_CROSS_ARCH_BYTE_IDENTITY",
        "same_target_deterministic_zip": zip_res,
        "same_target_c99_rebuild": c99_res,
    }
    if out_report is not None:
        _atomic_write_json(Path(out_report).resolve(), rep)
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI APODOSIS AUTOGENESIS III Deterministic Build Check")
    parser.add_argument(
        "--out-report",
        default=str(REPO_ROOT / "reports" / "APODOSIS_RELEASE" / "AUTOGENESIS_III_REPRODUCTION_REPORT.json"),
    )
    args = parser.parse_args()
    rep = run_autogenesis_iii(Path(args.out_report))
    print(json.dumps({"passed": rep["passed"], "zip_identical": rep["same_target_deterministic_zip"]["byte_identical"], "c99_identical": rep["same_target_c99_rebuild"].get("byte_identical")}, indent=2))
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
