#!/usr/bin/env python3
"""Compile Reverse Tumbler Courtroom & Recursive Fuzzer via ZCC (WASM32 + Win64 PE32+) and verify parity."""

from __future__ import annotations

import base64
import hashlib
import json
import random
import struct
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
COURTROOM_DIR = REPO_ROOT / "courtroom"
for _p in (str(COURTROOM_DIR), str(TOOLS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from invariant_compiler import (  # noqa: E402
    Evidence,
    ReleaseCase,
    Status,
    TumblerStatus,
    Verdict,
    Waiver,
    decide,
)
from release_energy import release_energy  # noqa: E402
from zkaedi_env import wsl_node_bash_cmd  # noqa: E402

ZCC_EXE = REPO_ROOT / "bin" / "zcc.exe"
C_SRC = REPO_ROOT / "src" / "physics" / "zkaedi_courtroom_zcc.c"
BUILD_DIR = REPO_ROOT / "build"
REPORTS_DIR = REPO_ROOT / "reports"
WASM_OUT = BUILD_DIR / "zkaedi_courtroom_zcc.wasm"
EXE_OUT = BUILD_DIR / "zkaedi_courtroom_zcc.exe"

_STATUS_LIST = (
    Status.UNKNOWN,
    Status.LOCKED,
    Status.PARTIAL,
    Status.SEATED,
    Status.WAIVED,
    Status.NOT_APPLICABLE,
)
_VERDICT_TO_INT = {
    Verdict.SHIP: 0,
    Verdict.SHIP_WITH_RISK_ACCEPTANCE: 1,
    Verdict.HOLD: 2,
    Verdict.ROLLBACK_OR_CONTAIN: 3,
}


def to_wsl_path(win_path: Path) -> str:
    resolved = win_path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    rest = resolved.as_posix().split(":", 1)[1].lstrip("/")
    return f"/mnt/{drive}/{rest}"


def compile_targets() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Compile C99 Courtroom & Fuzzer via bin/zcc.exe to WASM32 and Win64 PE32+."""
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    if not ZCC_EXE.exists():
        raise FileNotFoundError(f"Missing ZCC compiler at {ZCC_EXE}")
    if not C_SRC.exists():
        raise FileNotFoundError(f"Missing C source at {C_SRC}")

    p_wasm = subprocess.run(
        [str(ZCC_EXE), str(C_SRC), "--target=wasm32", "-o", str(WASM_OUT)],
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if p_wasm.returncode != 0 or not WASM_OUT.exists():
        raise RuntimeError(f"ZCC WASM32 compile failed:\n{p_wasm.stdout}")

    p_win64 = subprocess.run(
        [str(ZCC_EXE), str(C_SRC), "--target=win64", "-o", str(EXE_OUT)],
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if p_win64.returncode != 0 or not EXE_OUT.exists():
        raise RuntimeError(f"ZCC Win64 PE32+ compile failed:\n{p_win64.stdout}")

    wasm_bytes = WASM_OUT.read_bytes()
    if wasm_bytes[:8] != b"\x00asm\x01\x00\x00\x00":
        raise RuntimeError(f"Invalid WASM32 magic header: {wasm_bytes[:8]!r}")

    pe_audit = audit_pe32_plus(EXE_OUT)
    if not pe_audit["valid_pe32_plus"]:
        raise RuntimeError(f"Invalid Win64 PE32+ executable: {pe_audit}")

    wasm_info = {
        "path": WASM_OUT.relative_to(REPO_ROOT).as_posix(),
        "bytes": len(wasm_bytes),
        "sha256": hashlib.sha256(wasm_bytes).hexdigest(),
        "wasm_base64": base64.b64encode(wasm_bytes).decode("ascii"),
    }
    return wasm_info, pe_audit


def audit_pe32_plus(exe_path: Path) -> Dict[str, Any]:
    """Validate PE32+ AMD64 binary headers and attempt native execution."""
    raw = exe_path.read_bytes()
    mz_ok = raw[:2] == b"MZ"
    e_lfanew = struct.unpack_from("<I", raw, 0x3C)[0] if len(raw) >= 0x40 else 0
    pe_sig = raw[e_lfanew : e_lfanew + 4] if len(raw) >= e_lfanew + 24 else b""
    machine = struct.unpack_from("<H", raw, e_lfanew + 4)[0] if pe_sig == b"PE\x00\x00" else 0
    opt_magic = (
        struct.unpack_from("<H", raw, e_lfanew + 24)[0]
        if pe_sig == b"PE\x00\x00" and len(raw) >= e_lfanew + 26
        else 0
    )
    valid = mz_ok and pe_sig == b"PE\x00\x00" and machine == 0x8664 and opt_magic == 0x020B

    exec_status = "NOT_RUN"
    exec_rc: int | None = None
    try:
        proc = subprocess.run([str(exe_path)], cwd=str(REPO_ROOT), timeout=15)
        exec_rc = int(proc.returncode)
        exec_status = "PASS" if exec_rc == 0 else f"NONZERO_{exec_rc}"
    except OSError as exc:
        if getattr(exc, "winerror", None) == 4551:
            exec_status = "BLOCKED_BY_SAC"
        else:
            exec_status = f"OSERROR_{exc}"

    return {
        "path": exe_path.relative_to(REPO_ROOT).as_posix(),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "valid_pe32_plus": valid,
        "pe32_format_valid": valid,
        "machine": hex(machine),
        "opt_magic": hex(opt_magic),
        "native_exec_verified": (exec_status == "PASS"),
        "native_exec_status": exec_status,
        "native_exec_rc": exec_rc,
    }


def build_256_parity_cases(
    now: datetime,
) -> List[Tuple[ReleaseCase, int, List[List[int]], List[List[int]]]]:
    """Generate 256 deterministic cases covering verdicts, required_tiers, duplicates, and malformed inputs."""
    rng = random.Random(20261201)
    future = (now + timedelta(days=30)).isoformat()
    past = (now - timedelta(days=30)).isoformat()
    cases: List[Tuple[ReleaseCase, int, List[List[int]], List[List[int]]]] = []

    for idx in range(256):
        if idx >= 252:
            sub = idx - 252
            risk_breach = 1 if (sub % 2 == 1) else 0
            risk_str = "deployed_breach" if risk_breach else "medium"
            req_tiers_str = ["T0-01"] if sub >= 2 else []
            req_tiers_enc = [[0, 1]] if sub >= 2 else []
            case = ReleaseCase(
                id=f"zcc-parity-{idx}",
                risk=risk_str,
                tumblers=[],
                evidence={},
                required_tiers=req_tiers_str,
            )
            cases.append((case, risk_breach, [], req_tiers_enc))
            continue

        n_tumblers = 1 + (idx % 6)
        risk_breach = 1 if (idx % 5 == 0) else 0
        risk_str = "deployed_breach" if risk_breach else "medium"
        tumblers: List[TumblerStatus] = []
        evidence: Dict[str, Evidence] = {}
        encoded: List[List[int]] = []

        for j in range(n_tumblers):
            if idx < 16:
                tier_num = 0 if j == 0 else (1 + (j % 4))
                inv_id = 10 + j
                tier_ord = j + 1
                if idx % 2 == 1 and tier_num > 0:
                    st_idx = 4
                    ev_q = 5
                    w_valid = 1
                else:
                    st_idx = 3
                    ev_q = 5
                    w_valid = 0
            else:
                if j == 0 and rng.random() < 0.55:
                    tier_num = 0
                elif rng.random() < 0.12:
                    tier_num = rng.choice((-1, 99))
                else:
                    tier_num = rng.randint(0, 12)
                inv_id = 0 if rng.random() < 0.08 else (1 + (j * 7 + idx) % 5)
                tier_ord = 1 + ((j + idx) % 3) if rng.random() < 0.25 else (10 + j)
                st_idx = rng.randrange(len(_STATUS_LIST))
                ev_q = rng.choice((-1, 1, 3, 4, 5, 6))
                w_valid = rng.choice((0, 1))

            if j > 0 and idx >= 32 and (idx % 17 == 0) and j == n_tumblers - 1:
                first = encoded[0]
                tier_num = first[0]
                inv_id = first[1]
                tier_ord = first[5]
                st_idx = first[2]
                ev_q = first[3]
                w_valid = first[4]

            tier_str = "INVALID" if tier_num < 0 else f"T{tier_num}-{tier_ord:02d}"
            inv_str = "" if inv_id <= 0 else f"inv-{inv_id}"
            status = _STATUS_LIST[st_idx]

            ev_ids: List[str] = []
            if ev_q >= 0:
                ev_key = f"ev_{idx}_{j}"
                evidence[ev_key] = Evidence(
                    id=ev_key,
                    type="cmd",
                    claim_supported="parity",
                    quality=ev_q,
                )
                ev_ids = [ev_key]
            elif status == Status.SEATED and rng.random() < 0.5:
                ev_ids = ["missing_ev"]

            waiver: Waiver | None = None
            if status == Status.WAIVED:
                if w_valid == 1:
                    waiver = Waiver(
                        reason="parity",
                        owner="ops",
                        expires_at=future,
                        repayment="pr-1",
                        approved_by="lead",
                    )
                elif rng.random() < 0.5:
                    waiver = Waiver(
                        reason="expired",
                        owner="ops",
                        expires_at=past,
                        repayment="pr-1",
                        approved_by="lead",
                    )

            tumblers.append(
                TumblerStatus(
                    tier=tier_str,
                    invariant=inv_str,
                    status=status,
                    evidence_ids=ev_ids,
                    waiver=waiver,
                )
            )
            encoded.append([tier_num, inv_id, st_idx, ev_q, w_valid, tier_ord, 0, 0])

        req_tiers_str: List[str] = []
        req_tiers_enc: List[List[int]] = []
        if idx in (2, 3):
            req_tiers_str = [tumblers[0].tier]
            req_tiers_enc = [[encoded[0][0], encoded[0][5]]]
        elif idx >= 16 and idx % 4 == 0:
            choices = [(0, 1), (0, 99), (1, 1), (2, 95)]
            chosen = choices[(idx // 4) % len(choices)]
            req_tiers_str = [f"T{chosen[0]}-{chosen[1]:02d}"]
            req_tiers_enc = [[chosen[0], chosen[1]]]
            if idx % 8 == 0:
                req_tiers_str.append("T1-02")
                req_tiers_enc.append([1, 2])

        case = ReleaseCase(
            id=f"zcc-parity-{idx}",
            risk=risk_str,
            tumblers=tumblers,
            evidence=evidence,
            required_tiers=req_tiers_str,
        )
        cases.append((case, risk_breach, encoded, req_tiers_enc))

    return cases


def run_wasm_courtroom_suite(
    cases_spec: List[Dict[str, Any]],
    sha_vectors_raw: List[Tuple[str, bytes]],
) -> Dict[str, Any]:
    """Execute zcc_decide_ext, zcc_sha256, ledger verify/tamper, shrinker, and recursive fuzz inside isolated Node vm."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        in_json = tmp_dir / "zcc_courtroom_in.json"
        out_json = tmp_dir / "zcc_courtroom_out.json"
        js_path = tmp_dir / "run_courtroom_wasm.mjs"

        payload_in = {
            "cases": cases_spec,
            "sha_inputs": [
                {"name": name, "bytes": list(raw)}
                for name, raw in sha_vectors_raw
            ],
        }
        in_json.write_text(json.dumps(payload_in), encoding="utf-8")

        js_code = f"""
import fs from "node:fs";
import vm from "node:vm";

const wasmBytes = fs.readFileSync("{to_wsl_path(WASM_OUT)}");
const inputPayload = JSON.parse(fs.readFileSync("{to_wsl_path(in_json)}", "utf8"));

const sandbox = {{ wasmBytes, inputPayload, result: null, WebAssembly, Int32Array, Uint8Array, Math }};
vm.runInNewContext(`
  const mod = new WebAssembly.Module(wasmBytes);
  const inst = new WebAssembly.Instance(mod, {{}});
  const ex = inst.exports;
  const minBytes = 128 * 1024;
  if (ex.memory.buffer.byteLength < minBytes) {{
    ex.memory.grow(Math.ceil((minBytes - ex.memory.buffer.byteLength) / 65536));
  }}
  const i32 = new Int32Array(ex.memory.buffer);
  const u8 = new Uint8Array(ex.memory.buffer);
  const INT_BASE = 14336; // Byte offset 57344 (>= 1024 guard and above C globals)

  function writeI32(idx, val) {{
    if (idx < 1024 || idx >= i32.length) {{
      throw new Error("OOB i32 write idx=" + idx);
    }}
    i32[idx] = val | 0;
  }}

  function writeU8(byteIdx, val) {{
    if (byteIdx < 4096 || byteIdx >= u8.length) {{
      throw new Error("OOB u8 write idx=" + byteIdx);
    }}
    u8[byteIdx] = val & 0xff;
  }}

  // 1. 256-case differential parity (including required_tiers)
  const parityResults = [];
  for (let c = 0; c < inputPayload.cases.length; c++) {{
    const spec = inputPayload.cases[c];
    const rows = spec.tumblers;
    const reqs = spec.req_tiers || [];
    const baseIdx = INT_BASE;
    for (let i = 0; i < rows.length; i++) {{
      for (let f = 0; f < 8; f++) {{
        writeI32(baseIdx + i * 8 + f, rows[i][f]);
      }}
    }}
    const reqIdx = baseIdx + 256;
    for (let r = 0; r < reqs.length; r++) {{
      writeI32(reqIdx + r * 2 + 0, reqs[r][0]);
      writeI32(reqIdx + r * 2 + 1, reqs[r][1]);
    }}
    const energyIdx = baseIdx + 300;
    writeI32(energyIdx, 0);
    const verdict = ex.zcc_decide_ext(
      baseIdx * 4,
      rows.length,
      spec.risk_breach | 0,
      reqs.length > 0 ? reqIdx * 4 : 0,
      reqs.length,
      energyIdx * 4
    );
    parityResults.push({{ verdict, energy: i32[energyIdx] }});
  }}

  // 2. Freestanding FIPS 180-4 SHA-256 test vectors
  const SHA_MSG_BYTE = 60000;
  const SHA_OUT_BYTE = 61000;
  const shaDigests = [];
  for (let v = 0; v < inputPayload.sha_inputs.length; v++) {{
    const item = inputPayload.sha_inputs[v];
    for (let k = 0; k < item.bytes.length; k++) {{
      writeU8(SHA_MSG_BYTE + k, item.bytes[k]);
    }}
    ex.zcc_sha256(SHA_MSG_BYTE, item.bytes.length, SHA_OUT_BYTE);
    let hex = "";
    for (let b = 0; b < 32; b++) {{
      hex += u8[SHA_OUT_BYTE + b].toString(16).padStart(2, "0");
    }}
    shaDigests.push({{ name: item.name, hex }});
  }}

  // 3. Hash-chained ledger append + verify intact + tamper detect
  const LEDGER_IDX = INT_BASE + 1024;
  const SCRATCH_BYTE = (LEDGER_IDX + 128) * 4;
  let lcount = 0;
  lcount = ex.zcc_ledger_append(LEDGER_IDX * 4, lcount, 0, 2, 100, 3, 0, SCRATCH_BYTE);
  lcount = ex.zcc_ledger_append(LEDGER_IDX * 4, lcount, 1, 2, 100, 3, 0, SCRATCH_BYTE);
  lcount = ex.zcc_ledger_append(LEDGER_IDX * 4, lcount, 7, 0, 0, 3, 0, SCRATCH_BYTE);
  const ledgerIntactOk = ex.zcc_ledger_verify(LEDGER_IDX * 4, lcount, SCRATCH_BYTE) === 1;
  i32[LEDGER_IDX + 3] = i32[LEDGER_IDX + 3] ^ 1;
  const ledgerTamperRejected = ex.zcc_ledger_verify(LEDGER_IDX * 4, lcount, SCRATCH_BYTE) === 0;

  // 4. C99 counterexample shrinker: 6-tumbler case with 1 unseated T0 -> 1 tumbler in 5 steps
  const SH_BASE = INT_BASE + 1536;
  const SH_WORK = SH_BASE + 256;
  const SH_STEPS = SH_BASE + 200;
  const six = [
    [1, 1, 3, 5, 0, 1, 0, 0],
    [2, 2, 4, 0, 1, 1, 0, 0],
    [3, 3, 3, 5, 0, 1, 0, 0],
    [0, 4, 0, 0, 0, 1, 0, 0], // unseated T0
    [4, 5, 5, 0, 0, 1, 0, 0],
    [5, 6, 3, 4, 0, 1, 0, 0],
  ];
  for (let i = 0; i < six.length; i++) {{
    for (let f = 0; f < 8; f++) {{
      writeI32(SH_BASE + i * 8 + f, six[i][f]);
    }}
  }}
  writeI32(SH_STEPS, 0);
  const minN = ex.zcc_shrink_unseated_t0(SH_BASE * 4, 6, SH_WORK * 4, SH_STEPS * 4);
  const minSteps = i32[SH_STEPS];
  const remTier = i32[SH_BASE + 0];
  const remInv = i32[SH_BASE + 1];
  writeI32(SH_STEPS, 99);
  const overflowRc = ex.zcc_shrink_unseated_t0(SH_BASE * 4, 33, SH_WORK * 4, SH_STEPS * 4);
  const overflowRejected = overflowRc === -1 && i32[SH_STEPS] === 0;
  const shrinkResult = {{
    initial_n: 6,
    minimal_n: minN,
    steps: minSteps,
    remaining_tier: remTier,
    remaining_inv: remInv,
    overflow_rejected: overflowRejected,
  }};

  // 5. Recursive WASM fuzz walk (depth=5, branching=3, max_nodes=364, seed=42)
  const F_BASE = INT_BASE + 2560;
  const root = [
    [0, 1, 3, 5, 0, 1, 0, 0],
    [2, 2, 4, 0, 1, 1, 0, 0],
  ];
  for (let i = 0; i < root.length; i++) {{
    for (let f = 0; f < 8; f++) {{
      writeI32(F_BASE + i * 8 + f, root[i][f]);
    }}
  }}
  const statsIdx = F_BASE + 32;
  const workIdx = F_BASE + 64;
  const fuzzRc = ex.zcc_fuzz_recursive(F_BASE * 4, 2, 0, 5, 3, 364, 42, workIdx * 4, statsIdx * 4);
  const stats = Array.from(i32.subarray(statsIdx, statsIdx + 8));

  const mainRc = typeof ex.main === "function" ? ex.main() : 0;

  result = {{
    memoryBytes: ex.memory.buffer.byteLength,
    mainRc,
    parityResults,
    shaDigests,
    ledgerIntactOk,
    ledgerTamperRejected,
    shrinkResult,
    fuzzRc,
    stats: {{
      nodes_visited: stats[0],
      checks_run: stats[1],
      violations: stats[2],
      verdict_ship: stats[3],
      verdict_risk: stats[4],
      verdict_hold: stats[5],
      verdict_rollback: stats[6],
      max_energy: stats[7],
    }},
  }};
`, sandbox, {{ timeout: 10000 }});
fs.writeFileSync("{to_wsl_path(out_json)}", JSON.stringify(sandbox.result));
"""
        js_path.write_text(js_code, encoding="utf-8")
        proc = subprocess.run(
            wsl_node_bash_cmd(to_wsl_path(js_path)),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if proc.returncode != 0 or not out_json.exists():
            raise RuntimeError(f"WASM courtroom Node execution failed:\n{proc.stdout}\n{proc.stderr}")
        return json.loads(out_json.read_text(encoding="utf-8"))


def run_courtroom_zcc_bridge() -> Dict[str, Any]:
    t0 = time.perf_counter()
    wasm_info, win64_info = compile_targets()

    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    parity_cases = build_256_parity_cases(now)
    cases_spec = [
        {"risk_breach": risk_breach, "tumblers": encoded, "req_tiers": req_enc}
        for _, risk_breach, encoded, req_enc in parity_cases
    ]
    sha_vectors_raw: List[Tuple[str, bytes]] = [
        ("empty", b""),
        ("abc", b"abc"),
        ("multiblock_128", bytes((i * 13 + 7) & 0xFF for i in range(128))),
    ]

    wasm_out = run_wasm_courtroom_suite(cases_spec, sha_vectors_raw)

    mismatches: List[Dict[str, Any]] = []
    verdict_hist = {0: 0, 1: 0, 2: 0, 3: 0}
    for (case, _, _, _), got in zip(parity_cases, wasm_out["parityResults"]):
        py_rep = decide(case, now=now)
        py_v = _VERDICT_TO_INT[py_rep.verdict]
        py_e = int(round(release_energy(py_rep)))
        verdict_hist[py_v] += 1
        if got["verdict"] != py_v or got["energy"] != py_e:
            mismatches.append(
                {
                    "case_id": case.id,
                    "py_verdict": py_v,
                    "wasm_verdict": got["verdict"],
                    "py_energy": py_e,
                    "wasm_energy": got["energy"],
                }
            )

    expected_sha = {name: hashlib.sha256(raw).hexdigest() for name, raw in sha_vectors_raw}
    sha_results = []
    sha_ok = True
    for item in wasm_out["shaDigests"]:
        exp_hex = expected_sha[item["name"]]
        match = item["hex"] == exp_hex
        if not match:
            sha_ok = False
        sha_results.append({"name": item["name"], "match": match, "digest": item["hex"]})

    shrink_res = wasm_out["shrinkResult"]
    shrinker_ok = (
        shrink_res["minimal_n"] == 1
        and shrink_res["steps"] == 5
        and shrink_res["remaining_tier"] == 0
        and shrink_res["remaining_inv"] == 4
        and bool(shrink_res.get("overflow_rejected"))
    )

    fuzz_stats = wasm_out["stats"]
    ok = (
        wasm_out["mainRc"] == 0
        and len(mismatches) == 0
        and sha_ok
        and bool(wasm_out["ledgerIntactOk"])
        and bool(wasm_out["ledgerTamperRejected"])
        and shrinker_ok
        and wasm_out["fuzzRc"] == 0
        and fuzz_stats["violations"] == 0
        and fuzz_stats["nodes_visited"] == 364
        and fuzz_stats["checks_run"] > 3000
        and win64_info["valid_pe32_plus"]
        and win64_info["native_exec_status"] in ("PASS", "BLOCKED_BY_SAC")
    )

    elapsed = round(time.perf_counter() - t0, 3)
    receipt: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "compiler": "bin/zcc.exe v4.0.0",
        "source": C_SRC.relative_to(REPO_ROOT).as_posix(),
        "wasm32": wasm_info,
        "win64_pe32_plus": win64_info,
        "wasm_memory_bytes": wasm_out["memoryBytes"],
        "wasm_main_rc": wasm_out["mainRc"],
        "parity_cases": len(parity_cases),
        "parity_mismatches": len(mismatches),
        "parity_verdict_hist": {
            "SHIP": verdict_hist[0],
            "SHIP_WITH_RISK_ACCEPTANCE": verdict_hist[1],
            "HOLD": verdict_hist[2],
            "ROLLBACK_OR_CONTAIN": verdict_hist[3],
        },
        "mismatches_sample": mismatches[:10],
        "sha256_parity_ok": sha_ok,
        "sha256_vectors": sha_results,
        "ledger_intact_ok": bool(wasm_out["ledgerIntactOk"]),
        "ledger_tamper_rejected": bool(wasm_out["ledgerTamperRejected"]),
        "shrinker_ok": shrinker_ok,
        "shrinker_result": shrink_res,
        "wasm_recursive_fuzz": fuzz_stats,
        "elapsed_seconds": elapsed,
        "status": "PASS" if ok else "FAIL",
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / "ZCC_COURTROOM_COMPILE_RECEIPT.json"
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


def main() -> int:
    r = run_courtroom_zcc_bridge()
    print("=" * 72)
    print(f"ZCC COURTROOM COMPILE & PARITY VERIFICATION ({r['compiler']})")
    print("=" * 72)
    print(f"  WASM32 Target   : {r['wasm32']['path']} ({r['wasm32']['bytes']} bytes, main_rc={r['wasm_main_rc']})")
    w64 = r["win64_pe32_plus"]
    print(
        f"  Win64 PE32+     : {w64['path']} ({w64['bytes']} bytes, machine={w64['machine']}, "
        f"exec={w64['native_exec_status']}, rc={w64['native_exec_rc']})"
    )
    print(f"  256-Case Parity : mismatches={r['parity_mismatches']}/{r['parity_cases']} {r['parity_verdict_hist']}")
    print(
        f"  SHA-256 & Ledger: sha256_ok={r['sha256_parity_ok']}, "
        f"ledger_intact={r['ledger_intact_ok']}, tamper_rejected={r['ledger_tamper_rejected']}"
    )
    print(f"  C99 Shrinker    : ok={r['shrinker_ok']} ({r['shrinker_result']})")
    rf = r["wasm_recursive_fuzz"]
    print(
        f"  WASM Rec Fuzz   : {rf['nodes_visited']} nodes, {rf['checks_run']} checks, "
        f"violations={rf['violations']}, max_energy={rf['max_energy']}"
    )
    print(f"  Status          : {r['status']}")
    return 0 if r["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
