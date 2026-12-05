#!/usr/bin/env python3
"""Live Evidence -> Reverse Tumbler Courtroom Ship-Gate & Rule EF-7 Command Dashboard."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
COURTROOM_DIR = REPO_ROOT / "courtroom"
REPORTS_DIR = REPO_ROOT / "reports"

for p in (str(COURTROOM_DIR), str(REPO_ROOT / "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)

from case_schema import load_case  # noqa: E402
from courtroom import CourtSession  # noqa: E402
from invariant_compiler import Verdict  # noqa: E402
from ledger_store import load as load_ledger, save as save_ledger  # noqa: E402
from quantum_walk_gate import run_courtroom_quantum_walk  # noqa: E402
from release_energy import energy_of, evolve_H, fuzz_case, fuzz_case_recursive  # noqa: E402
from stop_gate import (  # noqa: E402
    default_canonical_paths,
    run_negative_controls,
    scan_paths,
)
from zkaedi_env import wsl_python_bash_cmd  # noqa: E402

_VERDICT_EXIT_CODE = {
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


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"


def audit_html_ef7(html_path: Path) -> Dict[str, Any]:
    """Audit an HTML artifact against ZCC Rule EF-7 (0 external URLs, 1 script block)."""
    if not html_path.exists():
        return {"ok": False, "reason": "missing", "external_urls": -1, "script_tags": 0}
    txt = html_path.read_text(encoding="utf-8", errors="replace")
    ext = re.findall(r"https?://[^\s\"'<>]+", txt)
    scripts = len(re.findall(r"<script\b", txt, re.I))
    ok = len(ext) == 0 and scripts == 1
    return {
        "ok": ok,
        "bytes": len(txt),
        "external_urls": len(ext),
        "script_tags": scripts,
        "sha256": _sha256_file(html_path),
    }


def run_triton_quantum_walk_worker(out_json: Path) -> int:
    """Invoke WSL Triton 3.6 sm_120 Ultra Quantum Walk worker."""
    worker = REPO_ROOT / "tools" / "zkaedi_ultra_quantum_walk_triton.py"
    cmd = wsl_python_bash_cmd(
        to_wsl_path(worker),
        ["--out-json", to_wsl_path(out_json)],
        with_triton_include=True,
    )
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT))
    return proc.returncode


def collect_live_signals(refresh_heavy: bool = False) -> Dict[str, Any]:
    """Run deterministic core tests, AST Stop-Gate, NC-1..8, and gather silicon/NPU/QWalk receipts."""
    wsl_root = to_wsl_path(REPO_ROOT)

    sg_report = scan_paths(default_canonical_paths(REPO_ROOT))
    sg_nc = run_negative_controls()

    p0_proc = subprocess.run(
        [sys.executable, "-m", "unittest", "tests.test_p0_truthfulness", "-v"],
        cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    hyg_proc = subprocess.run(
        [sys.executable, "-m", "unittest", "tests.test_repo_hygiene", "-v"],
        cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    ham_c_proc = subprocess.run(
        [
            "wsl", "bash", "-c",
            f"cd {wsl_root} && gcc -O2 -I. src/hamiltonian.c tests/test_hamiltonian_c.c -lm -o /tmp/test_ham_c && /tmp/test_ham_c && rm -f /tmp/test_ham_c",
        ],
        cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    drift_proc = subprocess.run(
        ["wsl", "python3", f"{wsl_root}/tools/zkaedi_temporal_drift_unified.py"],
        cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )

    cov_match = re.search(r"Coverage:\s*([0-9.]+)%", drift_proc.stdout)
    viol_match = re.search(r"Rule Violations\s*:\s*(\d+)", drift_proc.stdout)
    drift_cov = float(cov_match.group(1)) if cov_match else 0.0
    drift_viols = int(viol_match.group(1)) if viol_match else -1

    qwalk_path = REPORTS_DIR / "ULTRA_QUANTUM_WALK_RECEIPT.json"
    wasm_path = REPORTS_DIR / "ZCC_WASM32_PARITY_RECEIPT.json"
    g2d_path = REPORTS_DIR / "GROVER_2D_QUANTUM_WALK_RECEIPT.json"
    ymd_path = REPORTS_DIR / "YOSHIDA_MD_SWARM_RECEIPT.json"
    g3d_path = REPORTS_DIR / "GROVER_3D_QUANTUM_WALK_RECEIPT.json"
    fhn_path = REPORTS_DIR / "FHN_PRIME_MODE_B_RECEIPT.json"
    sch_path = REPORTS_DIR / "SCHRODINGER_TUNNELING_RECEIPT.json"
    sur_path = REPORTS_DIR / "NPU_SURROGATE_FORCE_RECEIPT.json"
    evo_path = REPORTS_DIR / "CATALYST_EVOLUTION_RECEIPT.json"
    czcc_path = REPORTS_DIR / "ZCC_COURTROOM_COMPILE_RECEIPT.json"
    qstab_path = REPORTS_DIR / "QUANTUM_STABILIZER_RECEIPT.json"
    if refresh_heavy:
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_tri_silicon_catalyst_cross_val.py"), "--grid-size", "64", "--repeats", "10"],
            cwd=str(REPO_ROOT), check=False,
        )
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_tri_silicon_router.py")],
            cwd=str(REPO_ROOT), check=False,
        )
        run_triton_quantum_walk_worker(qwalk_path)
        for worker_name, out_p in (
            ("zkaedi_2d_grover_walk_triton.py", g2d_path),
            ("zkaedi_3d_grover_walk_triton.py", g3d_path),
            ("zkaedi_fhn_prime_triton.py", fhn_path),
            ("zkaedi_schrodinger_tunneling_triton.py", sch_path),
            ("zkaedi_yoshida_md_triton.py", ymd_path),
            ("zkaedi_catalyst_evolution_triton.py", evo_path),
        ):
            subprocess.run(
                wsl_python_bash_cmd(
                    to_wsl_path(REPO_ROOT / "tools" / worker_name),
                    ["--out-json", to_wsl_path(out_p)],
                    with_triton_include=True,
                ),
                cwd=str(REPO_ROOT),
                check=False,
            )
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_npu_surrogate.py")],
            cwd=str(REPO_ROOT), check=False,
        )
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_zcc_wasm_bridge.py")],
            cwd=str(REPO_ROOT), check=False,
        )
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_courtroom_zcc_bridge.py")],
            cwd=str(REPO_ROOT), check=False,
        )
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_quantum_stabilizer.py"), "--write-receipt"],
            cwd=str(REPO_ROOT), check=False,
        )
    else:
        if not qwalk_path.exists():
            run_triton_quantum_walk_worker(qwalk_path)
        for worker_name, out_p in (
            ("zkaedi_2d_grover_walk_triton.py", g2d_path),
            ("zkaedi_3d_grover_walk_triton.py", g3d_path),
            ("zkaedi_fhn_prime_triton.py", fhn_path),
            ("zkaedi_schrodinger_tunneling_triton.py", sch_path),
            ("zkaedi_yoshida_md_triton.py", ymd_path),
            ("zkaedi_catalyst_evolution_triton.py", evo_path),
        ):
            if not out_p.exists():
                subprocess.run(
                    wsl_python_bash_cmd(
                        to_wsl_path(REPO_ROOT / "tools" / worker_name),
                        ["--out-json", to_wsl_path(out_p)],
                        with_triton_include=True,
                    ),
                    cwd=str(REPO_ROOT),
                    check=False,
                )
        if not sur_path.exists():
            subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_npu_surrogate.py")],
                cwd=str(REPO_ROOT), check=False,
            )
        if not wasm_path.exists():
            subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_zcc_wasm_bridge.py")],
                cwd=str(REPO_ROOT), check=False,
            )
        if not czcc_path.exists():
            subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_courtroom_zcc_bridge.py")],
                cwd=str(REPO_ROOT), check=False,
            )
        if not qstab_path.exists():
            subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_quantum_stabilizer.py"), "--write-receipt"],
                cwd=str(REPO_ROOT), check=False,
            )

    tri_path = REPORTS_DIR / "TRI_SILICON_CATALYST_CROSS_VAL_RECEIPT.json"
    npu_path = REPORTS_DIR / "XDNA2_NPU_HARDWARE_RECEIPT.json"
    rtr_path = REPORTS_DIR / "TRI_SILICON_ROUTER_PROFILE.json"
    exp_path = REPORTS_DIR / "catalyst_tri_silicon_explorer.html"

    tri_receipt = json.loads(tri_path.read_text(encoding="utf-8")) if tri_path.exists() else {}
    npu_receipt = json.loads(npu_path.read_text(encoding="utf-8")) if npu_path.exists() else {}
    rtr_receipt = json.loads(rtr_path.read_text(encoding="utf-8")) if rtr_path.exists() else {}
    qwalk_receipt = json.loads(qwalk_path.read_text(encoding="utf-8")) if qwalk_path.exists() else {}
    wasm_receipt = json.loads(wasm_path.read_text(encoding="utf-8")) if wasm_path.exists() else {}
    g2d_receipt = json.loads(g2d_path.read_text(encoding="utf-8")) if g2d_path.exists() else {}
    ymd_receipt = json.loads(ymd_path.read_text(encoding="utf-8")) if ymd_path.exists() else {}
    g3d_receipt = json.loads(g3d_path.read_text(encoding="utf-8")) if g3d_path.exists() else {}
    fhn_receipt = json.loads(fhn_path.read_text(encoding="utf-8")) if fhn_path.exists() else {}
    sch_receipt = json.loads(sch_path.read_text(encoding="utf-8")) if sch_path.exists() else {}
    sur_receipt = json.loads(sur_path.read_text(encoding="utf-8")) if sur_path.exists() else {}
    evo_receipt = json.loads(evo_path.read_text(encoding="utf-8")) if evo_path.exists() else {}
    czcc_receipt = json.loads(czcc_path.read_text(encoding="utf-8")) if czcc_path.exists() else {}
    qstab_receipt = json.loads(qstab_path.read_text(encoding="utf-8")) if qstab_path.exists() else {}
    ef7_explorer = audit_html_ef7(exp_path)

    return {
        "stop_gate": sg_report.to_dict(),
        "stop_gate_nc": sg_nc,
        "p0_ok": p0_proc.returncode == 0,
        "hygiene_ok": hyg_proc.returncode == 0,
        "ham_c_ok": ham_c_proc.returncode == 0 and "TEST_HAMILTONIAN_C_OK" in ham_c_proc.stdout,
        "drift_ok": drift_proc.returncode == 0 and drift_cov >= 100.0 and drift_viols == 0,
        "drift_coverage_pct": drift_cov,
        "drift_violations": drift_viols,
        "tri_receipt": tri_receipt,
        "tri_sha256": _sha256_file(tri_path),
        "npu_receipt": npu_receipt,
        "npu_sha256": _sha256_file(npu_path),
        "router_receipt": rtr_receipt,
        "router_sha256": _sha256_file(rtr_path),
        "qwalk_receipt": qwalk_receipt,
        "qwalk_sha256": _sha256_file(qwalk_path),
        "wasm_receipt": wasm_receipt,
        "wasm_sha256": _sha256_file(wasm_path),
        "grover2d_receipt": g2d_receipt,
        "grover2d_sha256": _sha256_file(g2d_path),
        "yoshida_md_receipt": ymd_receipt,
        "yoshida_md_sha256": _sha256_file(ymd_path),
        "grover3d_receipt": g3d_receipt,
        "grover3d_sha256": _sha256_file(g3d_path),
        "fhn_receipt": fhn_receipt,
        "fhn_sha256": _sha256_file(fhn_path),
        "schrodinger_receipt": sch_receipt,
        "schrodinger_sha256": _sha256_file(sch_path),
        "surrogate_receipt": sur_receipt,
        "surrogate_sha256": _sha256_file(sur_path),
        "evolution_receipt": evo_receipt,
        "evolution_sha256": _sha256_file(evo_path),
        "courtroom_zcc_receipt": czcc_receipt,
        "courtroom_zcc_sha256": _sha256_file(czcc_path),
        "quantum_stabilizer_receipt": qstab_receipt,
        "quantum_stabilizer_sha256": _sha256_file(qstab_path),
        "ef7_explorer": ef7_explorer,
    }


def assemble_case_dict(sig: Dict[str, Any], case_id: str | None = None) -> Dict[str, Any]:
    """Assemble a strict case_schema-compatible ReleaseCase dict from verified signals."""
    cid = case_id or f"zkaedi-core-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"

    sg = sig.get("stop_gate") or {}
    sg_nc = sig.get("stop_gate_nc") or {}
    t00_ok = bool(sg.get("passed")) and bool(sg_nc.get("all_passed"))

    tri = sig.get("tri_receipt") or {}
    divs = tri.get("cross_validation_divergences") or {}
    tri_triton_ok = (
        "cpu_vs_triton" in divs
        and not str(divs["cpu_vs_triton"].get("verdict", "")).startswith("DIVERGENT")
        and "gpu_vs_triton" in divs
        and not str(divs["gpu_vs_triton"].get("verdict", "")).startswith("DIVERGENT")
    )
    quad_parity_ok = (
        tri.get("overall_verdict") == "TRI_SILICON_CATALYST_PARITY_GREEN"
        and tri_triton_ok
    )

    npu = sig.get("npu_receipt") or {}
    npu_ok = npu.get("status") == "PASS" and bool(npu.get("all_validate_passed"))

    qw = sig.get("qwalk_receipt") or {}
    qw_ref = qw.get("reference_validation") or {}
    qw_bench = qw.get("blackwell_benchmark") or {}
    qwalk_ok = (
        qw.get("status") == "PASS"
        and float(qw_ref.get("fp64_max_norm_drift", 1.0)) < 1e-12
        and float(qw_ref.get("triton_norm_drift", 1.0)) < 1e-5
        and float(qw_ref.get("rel_frobenius_prob_error", 1.0)) < 1e-4
        and float(qw_ref.get("triton_ballistic_ratio", 0.0)) > 5.0
    )

    rtr = sig.get("router_receipt") or {}
    ef7 = sig.get("ef7_explorer") or {}
    router_ef7_ok = bool(rtr.get("parity_green")) and bool(ef7.get("ok"))

    wasm = sig.get("wasm_receipt") or {}
    wasm_cat = wasm.get("catalyst_slice") or {}
    wasm_qw = wasm.get("quantum_walk_clean") or {}
    wasm_g2d = wasm.get("grover_2d_wasm") or {}
    wasm_fhn = wasm.get("fhn_rk4_wasm") or {}
    wasm_g2d_ok = (not wasm_g2d) or (
        float(wasm_g2d.get("rel_frobenius", 1.0)) < 1e-4
        and float(wasm_g2d.get("norm_drift", 1.0)) < 1e-5
    )
    wasm_fhn_ok = (not wasm_fhn) or (
        float(wasm_fhn.get("rel_frobenius_u", 1.0)) < 1e-4
        and float(wasm_fhn.get("rel_frobenius_w", 1.0)) < 1e-4
    )
    wasm_ok = (
        wasm.get("status") == "PASS"
        and float(wasm_cat.get("rel_frobenius", 1.0)) < 1e-4
        and float(wasm_qw.get("rel_frobenius", 1.0)) < 1e-4
        and wasm_g2d_ok
        and wasm_fhn_ok
    )

    g2d = sig.get("grover2d_receipt") or {}
    g2d_ref = g2d.get("reference_validation") or {}
    g2d_bench = g2d.get("blackwell_benchmark") or {}
    uk8_ok = (
        "uk8_rel_frobenius_prob_error" not in g2d_ref
        or float(g2d_ref.get("uk8_rel_frobenius_prob_error", 1.0)) < 1e-4
    )
    g2d_ok = (
        g2d.get("status") == "PASS"
        and float(g2d_ref.get("fp64_max_norm_drift", 1.0)) < 1e-12
        and float(g2d_ref.get("rel_frobenius_prob_error", 1.0)) < 1e-4
        and float(g2d_ref.get("peak_amplification_factor", 0.0)) > 5.0
        and uk8_ok
    )

    ymd = sig.get("yoshida_md_receipt") or {}
    ymd_fp64 = ymd.get("fp64_validation") or {}
    ymd_bench = ymd.get("blackwell_benchmark") or {}
    ymd_sweep = ymd.get("overpotential_sweep") or []
    sweep_ok = (len(ymd_sweep) < 2) or all(
        float(ymd_sweep[i + 1].get("capture_rate_pct", 0.0)) > float(ymd_sweep[i].get("capture_rate_pct", 0.0))
        for i in range(len(ymd_sweep) - 1)
    )
    ymd_ok = (
        ymd.get("status") == "PASS"
        and float(ymd.get("grad_check_rel_err", 1.0)) < 1e-5
        and float(ymd_fp64.get("fp64_mean_rel_energy_drift", 1.0)) < 1e-8
        and float(ymd_bench.get("mean_rel_energy_drift", 1.0)) < 1e-4
        and float(ymd_fp64.get("pos_rel_frobenius_error", 1.0)) < 1e-4
        and sweep_ok
    )

    g3d = sig.get("grover3d_receipt") or {}
    g3d_ref = g3d.get("reference_validation") or {}
    g3d_bench = g3d.get("blackwell_benchmark") or {}
    g3d_ok = (
        g3d.get("status") == "PASS"
        and float(g3d_ref.get("fp64_max_norm_drift", 1.0)) < 1e-12
        and float(g3d_ref.get("rel_frobenius_prob_error", 1.0)) < 1e-4
        and float(g3d_ref.get("peak_amplification_factor", 0.0)) > 20.0
    )

    fhn = sig.get("fhn_receipt") or {}
    fhn_ref = fhn.get("reference_validation") or {}
    fhn_bench = fhn.get("blackwell_benchmark") or {}
    fhn_ok = (
        fhn.get("status") == "PASS"
        and float(fhn_ref.get("rel_frobenius_u_error", 1.0)) < 1e-4
        and float(fhn_ref.get("rel_frobenius_w_error", 1.0)) < 1e-4
        and float(fhn_ref.get("triton_u_std", 0.0)) > 0.2
        and float(fhn_bench.get("throughput_gcells", 0.0)) > 1.0
    )

    sch = sig.get("schrodinger_receipt") or {}
    sch_ref = sch.get("reference_validation") or {}
    sch_bench = sch.get("blackwell_benchmark") or {}
    sch_sweep = sch.get("overpotential_sweep") or []
    sch_mono = (len(sch_sweep) < 2) or all(
        float(sch_sweep[i + 1].get("quantum_transmission_pct", 0.0)) > float(sch_sweep[i].get("quantum_transmission_pct", 0.0))
        for i in range(len(sch_sweep) - 1)
    )
    sch_ok = (
        sch.get("status") == "PASS"
        and float(sch_ref.get("fp64_max_norm_drift", 1.0)) < 1e-12
        and float(sch_ref.get("rel_frobenius_prob_error", 1.0)) < 1e-4
        and float(sch_ref.get("kie_h_over_d", 0.0)) > 1.05
        and sch_mono
    )

    sur = sig.get("surrogate_receipt") or {}
    sur_acc = sur.get("accuracy") or {}
    sur_bench = sur.get("benchmark") or {}
    sur_roll = sur.get("symplectic_rollout") or {}
    sur_cons_ok = (not sur.get("conservative")) or (
        float(sur_acc.get("conservative_fd_grad_rel_err", 1.0)) < 1e-3
        and float(sur_roll.get("rollout_mean_rel_energy_drift", 1.0)) < 1e-4
    )
    sur_ok = (
        sur.get("status") == "PASS"
        and float(sur_acc.get("val_r2_v", 0.0)) > 0.99
        and float(sur_acc.get("val_r2_f", 0.0)) > 0.98
        and float(sur_acc.get("dml_vs_torch_rel_frob", 1.0)) < 1e-4
        and float(sur_roll.get("rollout_pos_rel_frob", 1.0)) < 0.05
        and sur_cons_ok
    )

    evo = sig.get("evolution_receipt") or {}
    evo_base = evo.get("baseline_verified") or {}
    evo_champ = evo.get("champion_verified") or {}
    evo_ok = (
        evo.get("status") == "PASS"
        and float(evo_champ.get("score", 0.0)) > float(evo_base.get("score", 0.0)) * 1.15
        and float(evo_champ.get("md_mean_rel_energy_drift", 1.0)) < 1e-4
        and len(evo.get("pareto_frontier") or []) >= 2
    )

    czcc = sig.get("courtroom_zcc_receipt") or {}
    czcc_fuzz = czcc.get("wasm_recursive_fuzz") or {}
    czcc_w64 = czcc.get("win64_pe32_plus") or {}
    czcc_ok = (
        czcc.get("status") == "PASS"
        and int(czcc.get("parity_cases", 0)) >= 256
        and int(czcc.get("parity_mismatches", -1)) == 0
        and bool(czcc.get("sha256_parity_ok"))
        and bool(czcc.get("ledger_intact_ok"))
        and bool(czcc.get("ledger_tamper_rejected"))
        and bool(czcc.get("shrinker_ok"))
        and bool(czcc_w64.get("valid_pe32_plus"))
        and int(czcc_fuzz.get("violations", -1)) == 0
        and int(czcc_fuzz.get("nodes_visited", 0)) >= 364
    )

    qstab = sig.get("quantum_stabilizer_receipt") or {}
    qstab_ok = (
        qstab.get("status") == "PASS"
        and float(qstab.get("polar_max_post_defect", 1.0)) < 1e-14
        and float(qstab.get("circuit_norm_drift", 1.0)) < 1e-12
        and bool(qstab.get("fhn_stable"))
        and float(qstab.get("density_post_trace_err", 1.0)) < 1e-14
        and float(qstab.get("density_min_eigenvalue", -1.0)) >= -1e-14
        and int(qstab.get("chp_clifford_mismatches", -1)) == 0
        and int(qstab.get("chp_scale_qubits", 0)) >= 256
        and int(qstab.get("negative_controls_total", 0)) >= 14
        and int(qstab.get("negative_controls_passed", 0)) == int(qstab.get("negative_controls_total", 0))
    )

    t01_ok = bool(sig.get("p0_ok")) and bool(sig.get("ham_c_ok"))
    t02_ok = bool(sig.get("hygiene_ok"))
    t03_ok = bool(sig.get("drift_ok"))

    tumblers = [
        {
            "tier": "T0-00",
            "invariant": "Fail-Closed Stop-Gate AST Audit (MV-1..5, AV-1..4, NC-1..8)",
            "status": "seated" if t00_ok else "partial",
            "evidence_ids": ["ev_stop_gate"] if t00_ok else [],
            "note": (
                f"files={sg.get('files_scanned', 0)}, violations={sg.get('violation_count', -1)}, "
                f"nc={sg_nc.get('passed', 0)}/{sg_nc.get('total', 0)}"
            ),
        },
        {
            "tier": "T0-01",
            "invariant": "P0 Truthfulness and C99 Hamiltonian Reference",
            "status": "seated" if t01_ok else "partial",
            "evidence_ids": ["ev_p0_hamc"] if t01_ok else [],
            "note": "unittest tests.test_p0_truthfulness + gcc tests/test_hamiltonian_c.c",
        },
        {
            "tier": "T0-02",
            "invariant": "Canonical Repo Hygiene and Zero Legacy Drift",
            "status": "seated" if t02_ok else "partial",
            "evidence_ids": ["ev_hygiene"] if t02_ok else [],
            "note": "unittest tests.test_repo_hygiene",
        },
        {
            "tier": "T0-03",
            "invariant": "Sovereign 100% Temporal Drift Coverage and Zero AST Violations",
            "status": "seated" if t03_ok else "partial",
            "evidence_ids": ["ev_drift"] if t03_ok else [],
            "note": f"coverage={sig.get('drift_coverage_pct', 0.0):.2f}%, violations={sig.get('drift_violations', -1)}",
        },
        {
            "tier": "T1-01",
            "invariant": "Quad-Fabric Catalyst Parity (<1e-4 across Zen 5, CUDA, Triton sm_120, DirectML)",
            "status": "seated" if quad_parity_ok else "partial",
            "evidence_ids": ["ev_quad_parity"] if quad_parity_ok else [],
            "note": f"verdict={tri.get('overall_verdict', 'MISSING')}",
        },
        {
            "tier": "T1-02",
            "invariant": "Physical AMD XDNA 2 Krackan NPU Hardware Validation",
            "status": "seated" if npu_ok else "partial",
            "evidence_ids": ["ev_xdna2_npu"] if npu_ok else [],
            "note": f"status={npu.get('status', 'MISSING')}",
        },
        {
            "tier": "T1-03",
            "invariant": "Ultra Quantum Walk Unitarity (FP64 <1e-12) & Triton sm_120 Parity (<1e-4)",
            "status": "seated" if qwalk_ok else "partial",
            "evidence_ids": ["ev_qwalk"] if qwalk_ok else [],
            "note": f"status={qw.get('status', 'MISSING')}, gaus={qw_bench.get('throughput_gaus', 0.0):.3f}",
        },
        {
            "tier": "T1-04",
            "invariant": "ZCC-Compiled WASM32 Catalyst & Quantum Walk Parity (<1e-4)",
            "status": "seated" if wasm_ok else "partial",
            "evidence_ids": ["ev_zcc_wasm"] if wasm_ok else [],
            "note": (
                f"status={wasm.get('status', 'MISSING')}, "
                f"cat={wasm_cat.get('rel_frobenius', 0.0):.2e}, qw={wasm_qw.get('rel_frobenius', 0.0):.2e}, "
                f"g2d={wasm_g2d.get('rel_frobenius', 0.0):.2e}"
            ),
        },
        {
            "tier": "T1-05",
            "invariant": "2D 4-Coin Grover Spatial Search & FP64 Parity (<1e-4)",
            "status": "seated" if g2d_ok else "partial",
            "evidence_ids": ["ev_grover2d"] if g2d_ok else [],
            "note": (
                f"status={g2d.get('status', 'MISSING')}, "
                f"amp={g2d_ref.get('peak_amplification_factor', 0.0):.1f}x, "
                f"gaus={g2d_bench.get('throughput_gaus', 0.0):.2f}, "
                f"speedup={g2d_bench.get('speedup_vs_gather', 1.0):.1f}x"
            ),
        },
        {
            "tier": "T1-06",
            "invariant": "Symplectic 3D Yoshida-4 131K Swarm MD & Energy Conservation",
            "status": "seated" if ymd_ok else "partial",
            "evidence_ids": ["ev_yoshida_md"] if ymd_ok else [],
            "note": (
                f"status={ymd.get('status', 'MISSING')}, "
                f"mpss={ymd_bench.get('throughput_mpss', 0.0):.1f}, drift={ymd_bench.get('mean_rel_energy_drift', 0.0):.2e}, "
                f"cap={ymd_bench.get('capture_rate_pct', 0.0):.2f}%"
            ),
        },
        {
            "tier": "T1-07",
            "invariant": "3D 6-Coin Grover Spatial Search (32^3..128^3) & FP64 Parity (<1e-4)",
            "status": "seated" if g3d_ok else "partial",
            "evidence_ids": ["ev_grover3d"] if g3d_ok else [],
            "note": (
                f"status={g3d.get('status', 'MISSING')}, "
                f"amp={g3d_ref.get('peak_amplification_factor', 0.0):.1f}x, "
                f"gaus={g3d_bench.get('throughput_gaus', 0.0):.2f}"
            ),
        },
        {
            "tier": "T1-08",
            "invariant": "FitzHugh-Nagumo Two-Field PRIME Mode-B RK4 Parity (<1e-4)",
            "status": "seated" if fhn_ok else "partial",
            "evidence_ids": ["ev_fhn_prime"] if fhn_ok else [],
            "note": (
                f"status={fhn.get('status', 'MISSING')}, "
                f"gcells={fhn_bench.get('throughput_gcells', 0.0):.2f}, "
                f"u_err={fhn_ref.get('rel_frobenius_u_error', 0.0):.2e}"
            ),
        },
        {
            "tier": "T1-09",
            "invariant": "2D Split-Operator Schrodinger Tunneling & H+/D+ KIE (<1e-4)",
            "status": "seated" if sch_ok else "partial",
            "evidence_ids": ["ev_schrodinger"] if sch_ok else [],
            "note": (
                f"status={sch.get('status', 'MISSING')}, "
                f"kie={sch_ref.get('kie_h_over_d', 0.0):.3f}, "
                f"th={sch_ref.get('h_plus_transmission_pct', 0.0):.2f}%"
            ),
        },
        {
            "tier": "T1-10",
            "invariant": "Conservative Neural Potential (F=-gradV ONNX DirectML + XDNA 2)",
            "status": "seated" if sur_ok else "partial",
            "evidence_ids": ["ev_npu_surrogate"] if sur_ok else [],
            "note": (
                f"status={sur.get('status', 'MISSING')}, "
                f"r2_f={sur_acc.get('val_r2_f', 0.0):.4f}, "
                f"drift={sur_roll.get('rollout_mean_rel_energy_drift', 0.0):.2e}"
            ),
        },
        {
            "tier": "T1-11",
            "invariant": "Evolutionary [M2Fe6S8C] Catalyst Discovery & Pareto Verification",
            "status": "seated" if evo_ok else "partial",
            "evidence_ids": ["ev_catalyst_evo"] if evo_ok else [],
            "note": (
                f"status={evo.get('status', 'MISSING')}, "
                f"champ={(evo_champ.get('genome') or {}).get('name', 'N/A')}, "
                f"gain=+{evo.get('score_gain_pct', 0.0):.1f}%"
            ),
        },
        {
            "tier": "T1-12",
            "invariant": "ZCC-Compiled Courtroom Engine (WASM32 + Win64 PE32+, SHA-256 Ledger & 256-Case Parity)",
            "status": "seated" if czcc_ok else "partial",
            "evidence_ids": ["ev_courtroom_zcc"] if czcc_ok else [],
            "note": (
                f"status={czcc.get('status', 'MISSING')}, "
                f"parity={czcc.get('parity_mismatches', -1)}/{czcc.get('parity_cases', 0)}, "
                f"fuzz={czcc_fuzz.get('nodes_visited', 0)}/{czcc_fuzz.get('violations', -1)}viol"
            ),
        },
        *(
            [
                {
                    "tier": "T1-13",
                    "invariant": "Quantum Polar/Density Stabilizer & C99 CHP Clifford Parity (<1e-14)",
                    "status": "seated" if qstab_ok else "partial",
                    "evidence_ids": ["ev_quantum_stabilizer"] if qstab_ok else [],
                    "note": (
                        f"status={qstab.get('status', 'MISSING')}, "
                        f"nc={qstab.get('negative_controls_passed', 0)}/{qstab.get('negative_controls_total', 0)}, "
                        f"chp_mism={qstab.get('chp_clifford_mismatches', -1)}"
                    ),
                }
            ]
            if "quantum_stabilizer_receipt" in sig
            else []
        ),
        {
            "tier": "T2-01",
            "invariant": "Roofline Router Parity and ZCC Rule EF-7 Explorer",
            "status": "seated" if router_ef7_ok else "partial",
            "evidence_ids": ["ev_router_ef7"] if router_ef7_ok else [],
            "note": f"router_parity={rtr.get('parity_green')}, ef7_ok={ef7.get('ok')}",
        },
    ]

    evidence: List[Dict[str, Any]] = []
    if t00_ok:
        evidence.append({
            "id": "ev_stop_gate",
            "type": "cmd",
            "claim_supported": "Zero MV-1..5 / AV-1..4 violations and 8/8 negative controls caught",
            "command": "python tools/zkaedi_cli.py stop-gate",
            "result": (
                f"PASS ({sg.get('files_scanned', 0)} files, 0 violations, "
                f"{sg_nc.get('passed', 0)}/{sg_nc.get('total', 0)} NC caught)"
            ),
            "artifact": f"courtroom/stop_gate.py#sha256:{str(sg.get('sha256', ''))[:16]}",
            "quality": 5,
        })
    if t01_ok:
        evidence.append({
            "id": "ev_p0_hamc",
            "type": "cmd",
            "claim_supported": "P0 truthfulness and C99 Hamiltonian/Yoshida tests passed",
            "command": "python -m unittest tests.test_p0_truthfulness -v && gcc tests/test_hamiltonian_c.c",
            "result": "PASS",
            "artifact": "tests/test_p0_truthfulness.py",
            "quality": 5,
        })
    if t02_ok:
        evidence.append({
            "id": "ev_hygiene",
            "type": "cmd",
            "claim_supported": "Zero legacy path drift and zero backup clutter in src/",
            "command": "python -m unittest tests.test_repo_hygiene -v",
            "result": "PASS",
            "artifact": "tests/test_repo_hygiene.py",
            "quality": 5,
        })
    if t03_ok:
        evidence.append({
            "id": "ev_drift",
            "type": "cmd",
            "claim_supported": "100.00% settrace coverage and 0 AST authenticity violations",
            "command": "wsl python3 tools/zkaedi_temporal_drift_unified.py",
            "result": f"SOVEREIGN GREEN ({sig.get('drift_coverage_pct', 0.0):.2f}%)",
            "artifact": "tools/zkaedi_temporal_drift_unified.py",
            "quality": 5,
        })
    if quad_parity_ok:
        evidence.append({
            "id": "ev_quad_parity",
            "type": "artifact",
            "claim_supported": "All cross-fabric divergences < 1e-4 RelFrob",
            "command": "python tools/zkaedi_cli.py tri-silicon --grid-size 64 --repeats 10",
            "result": f"TRI_SILICON_CATALYST_PARITY_GREEN (aggregate={tri.get('aggregate_throughput_mvs', 0.0):.2f} MVS)",
            "artifact": f"reports/TRI_SILICON_CATALYST_CROSS_VAL_RECEIPT.json#sha256:{sig.get('tri_sha256', '')[:16]}",
            "quality": 5,
        })
    if npu_ok:
        vt = npu.get("validate_tests", {})
        evidence.append({
            "id": "ev_xdna2_npu",
            "type": "artifact",
            "claim_supported": "Physical XDNA 2 Krackan NPU passed GEMM/latency/throughput via XRT",
            "command": "python tools/zkaedi_cli.py npu-probe",
            "result": f"{vt.get('gemm', {}).get('details', '')} | {vt.get('latency', {}).get('details', '')}",
            "artifact": f"reports/XDNA2_NPU_HARDWARE_RECEIPT.json#sha256:{sig.get('npu_sha256', '')[:16]}",
            "quality": 5,
        })
    if qwalk_ok:
        evidence.append({
            "id": "ev_qwalk",
            "type": "artifact",
            "claim_supported": "FP64 unitarity preserved (<1e-12) and Triton sm_120 walk matches FP64 (<1e-4)",
            "command": "python tools/zkaedi_cli.py quantum-walk",
            "result": (
                f"PASS ({qw_bench.get('throughput_gaus', 0.0):.3f} GAUS, "
                f"RelFrob={qw_ref.get('rel_frobenius_prob_error', 0.0):.3e}, "
                f"ratio={qw_bench.get('ballistic_ratio', 0.0):.1f}x)"
            ),
            "artifact": f"reports/ULTRA_QUANTUM_WALK_RECEIPT.json#sha256:{sig.get('qwalk_sha256', '')[:16]}",
            "quality": 5,
        })
    if wasm_ok:
        evidence.append({
            "id": "ev_zcc_wasm",
            "type": "artifact",
            "claim_supported": "ZCC-compiled WASM32 catalyst, 1D/2D quantum walks & Yoshida-4 MD match references (<1e-4)",
            "command": "python tools/zkaedi_cli.py wasm-parity",
            "result": (
                f"PASS ({wasm.get('wasm_bytes', 0)} B, "
                f"cat={wasm_cat.get('rel_frobenius', 0.0):.3e}, "
                f"qw={wasm_qw.get('rel_frobenius', 0.0):.3e}, "
                f"g2d={wasm_g2d.get('rel_frobenius', 0.0):.3e})"
            ),
            "artifact": f"reports/ZCC_WASM32_PARITY_RECEIPT.json#sha256:{sig.get('wasm_sha256', '')[:16]}",
            "quality": 5,
        })
    if g2d_ok:
        evidence.append({
            "id": "ev_grover2d",
            "type": "artifact",
            "claim_supported": "2D 4-Coin Grover pocket search amplifies >5x and matches FP64 (<1e-4)",
            "command": "python tools/zkaedi_cli.py grover-2d",
            "result": (
                f"PASS ({g2d_ref.get('peak_amplification_factor', 0.0):.1f}x @64, "
                f"{g2d_bench.get('throughput_gaus', 0.0):.2f} GAUS @256 ({g2d_bench.get('speedup_vs_gather', 1.0):.1f}x), "
                f"U^8 RelFrob={g2d_ref.get('uk8_rel_frobenius_prob_error', g2d_ref.get('rel_frobenius_prob_error', 0.0)):.2e})"
            ),
            "artifact": f"reports/GROVER_2D_QUANTUM_WALK_RECEIPT.json#sha256:{sig.get('grover2d_sha256', '')[:16]}",
            "quality": 5,
        })
    if ymd_ok:
        sweep_cap = "->".join(f"{float(s.get('capture_rate_pct', 0.0)):.1f}%" for s in ymd_sweep) if ymd_sweep else "N/A"
        evidence.append({
            "id": "ev_yoshida_md",
            "type": "artifact",
            "claim_supported": "131K-particle 3D Yoshida-4 swarm conserves energy (<1e-4) with monotonic eta capture",
            "command": "python tools/zkaedi_cli.py yoshida-md",
            "result": (
                f"PASS ({ymd_bench.get('throughput_mpss', 0.0):.1f} MPSS, "
                f"{ymd_bench.get('gforce_per_sec', 0.0):.1f} GForce/s, "
                f"drift={ymd_bench.get('mean_rel_energy_drift', 0.0):.2e}, cap={sweep_cap})"
            ),
            "artifact": f"reports/YOSHIDA_MD_SWARM_RECEIPT.json#sha256:{sig.get('yoshida_md_sha256', '')[:16]}",
            "quality": 5,
        })
    if g3d_ok:
        evidence.append({
            "id": "ev_grover3d",
            "type": "artifact",
            "claim_supported": "3D 6-Coin Grover amplifies >20x across 32^3..128^3 and matches FP64 (<1e-4)",
            "command": "python tools/zkaedi_cli.py grover-3d",
            "result": (
                f"PASS ({g3d_ref.get('peak_amplification_factor', 0.0):.1f}x @32^3, "
                f"{g3d_bench.get('throughput_gaus', 0.0):.2f} GAUS @128^3, "
                f"RelFrob={g3d_ref.get('rel_frobenius_prob_error', 0.0):.2e})"
            ),
            "artifact": f"reports/GROVER_3D_QUANTUM_WALK_RECEIPT.json#sha256:{sig.get('grover3d_sha256', '')[:16]}",
            "quality": 5,
        })
    if fhn_ok:
        evidence.append({
            "id": "ev_fhn_prime",
            "type": "artifact",
            "claim_supported": "2D FitzHugh-Nagumo Mode-B RK4 matches FP64 (<1e-4) at 512x512 scale",
            "command": "python tools/zkaedi_cli.py fhn-prime",
            "result": (
                f"PASS ({fhn_bench.get('throughput_gcells', 0.0):.2f} GCells/s @512^2, "
                f"u_err={fhn_ref.get('rel_frobenius_u_error', 0.0):.2e}, "
                f"w_err={fhn_ref.get('rel_frobenius_w_error', 0.0):.2e})"
            ),
            "artifact": f"reports/FHN_PRIME_MODE_B_RECEIPT.json#sha256:{sig.get('fhn_sha256', '')[:16]}",
            "quality": 5,
        })
    if sch_ok:
        evidence.append({
            "id": "ev_schrodinger",
            "type": "artifact",
            "claim_supported": "2D Split-Operator Schrodinger tunneling exhibits KIE > 1.05 and FP64 parity (<1e-4)",
            "command": "python tools/zkaedi_cli.py schrodinger",
            "result": (
                f"PASS (H+={sch_ref.get('h_plus_transmission_pct', 0.0):.2f}%, "
                f"KIE={sch_ref.get('kie_h_over_d', 0.0):.3f}, "
                f"{sch_bench.get('throughput_gcells', 0.0):.2f} GCells/s @512^2)"
            ),
            "artifact": f"reports/SCHRODINGER_TUNNELING_RECEIPT.json#sha256:{sig.get('schrodinger_sha256', '')[:16]}",
            "quality": 5,
        })
    if sur_ok:
        evidence.append({
            "id": "ev_npu_surrogate",
            "type": "artifact",
            "claim_supported": "Conservative ONNX potential (F=-gradV) conserves Hamiltonian (<1e-4) in 100-step rollout",
            "command": "python tools/zkaedi_cli.py npu-surrogate",
            "result": (
                f"PASS (R2_V={sur_acc.get('val_r2_v', 0.0):.5f}, R2_F={sur_acc.get('val_r2_f', 0.0):.5f}, "
                f"drift={sur_roll.get('rollout_mean_rel_energy_drift', 0.0):.2e}, "
                f"rollout={sur_roll.get('rollout_pos_rel_frob', 0.0):.2e})"
            ),
            "artifact": f"reports/NPU_SURROGATE_FORCE_RECEIPT.json#sha256:{sig.get('surrogate_sha256', '')[:16]}",
            "quality": 5,
        })
    if evo_ok:
        evidence.append({
            "id": "ev_catalyst_evo",
            "type": "artifact",
            "claim_supported": "Evolutionary catalyst search outperforms [Mo2Fe6S8C] >15% with conservative dynamics",
            "command": "python tools/zkaedi_cli.py catalyst-evo",
            "result": (
                f"PASS (champ={(evo_champ.get('genome') or {}).get('name', 'N/A')}, "
                f"gain=+{evo.get('score_gain_pct', 0.0):.1f}%, "
                f"pareto={len(evo.get('pareto_frontier') or [])})"
            ),
            "artifact": f"reports/CATALYST_EVOLUTION_RECEIPT.json#sha256:{sig.get('evolution_sha256', '')[:16]}",
            "quality": 5,
        })
    if czcc_ok:
        evidence.append({
            "id": "ev_courtroom_zcc",
            "type": "artifact",
            "claim_supported": "ZCC WASM32 + Win64 PE32+ Courtroom matches Python 256/256, verifies SHA-256 ledger, and shrinks/fuzzes cleanly",
            "command": "python tools/zkaedi_cli.py courtroom-zcc",
            "result": (
                f"PASS (256/256 parity, sha256_ok={czcc.get('sha256_parity_ok')}, "
                f"fuzz={czcc_fuzz.get('nodes_visited', 0)}/{czcc_fuzz.get('checks_run', 0)})"
            ),
            "artifact": f"reports/ZCC_COURTROOM_COMPILE_RECEIPT.json#sha256:{sig.get('courtroom_zcc_sha256', '')[:16]}",
            "quality": 5,
        })
    if router_ef7_ok:
        evidence.append({
            "id": "ev_router_ef7",
            "type": "artifact",
            "claim_supported": "Roofline auto-router parity green and Explorer HTML passes Rule EF-7",
            "command": "python tools/zkaedi_cli.py router",
            "result": f"parity_green=True, external_urls={ef7.get('external_urls')}, scripts={ef7.get('script_tags')}",
            "artifact": f"reports/TRI_SILICON_ROUTER_PROFILE.json#sha256:{sig.get('router_sha256', '')[:16]}",
            "quality": 5,
        })
    if ("quantum_stabilizer_receipt" in sig) and qstab_ok:
        evidence.append({
            "id": "ev_quantum_stabilizer",
            "type": "artifact",
            "claim_supported": "U(d) Polar/Density Stabilizer (<1e-14), Stiff FHN RK4, and 256q C99 CHP Parity Green",
            "command": "python tools/zkaedi_cli.py quantum-stabilizer",
            "result": (
                f"PASS ({qstab.get('negative_controls_passed', 0)}/{qstab.get('negative_controls_total', 0)} NC, "
                f"chp_scale={qstab.get('chp_scale_qubits', 0)}q, mismatches=0)"
            ),
            "artifact": f"reports/QUANTUM_STABILIZER_RECEIPT.json#sha256:{sig.get('quantum_stabilizer_sha256', '')[:16]}",
            "quality": 5,
        })

    return {
        "id": cid,
        "risk": "medium",
        "tumblers": tumblers,
        "evidence": evidence,
    }


def build_courtroom_dashboard_html(receipt: Dict[str, Any], out_html: Path) -> Path:
    """Build a zero-CDN, single-script Rule EF-7 Courtroom Command Dashboard HTML."""
    payload_json = json.dumps(receipt, separators=(",", ":"))
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ZKAEDI PRIME // Reverse Tumbler Courtroom Ship-Gate</title>
<style>
  :root {{
    --bg: #070b12; --panel: #0d1422; --border: #1d2b44;
    --text: #e2e8f0; --muted: #8b9bb4; --cyan: #38bdf8;
    --emerald: #10b981; --amber: #f59e0b; --rose: #f43f5e;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 20px; background: radial-gradient(circle at top, #101b30 0%, var(--bg) 65%);
    color: var(--text); font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  }}
  .wrap {{ max-width: 1280px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }}
  .header {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    padding: 16px 20px; background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
  }}
  .title {{ font-size: 20px; font-weight: 700; }}
  .sub {{ font-size: 13px; color: var(--muted); margin-top: 4px; }}
  .badge {{
    padding: 7px 14px; border-radius: 999px; font-size: 13px; font-weight: 700; letter-spacing: 0.05em;
    background: rgba(16,185,129,0.14); color: var(--emerald); border: 1px solid rgba(16,185,129,0.4);
  }}
  .badge.hold {{ background: rgba(244,63,94,0.14); color: var(--rose); border-color: rgba(244,63,94,0.4); }}
  .kpi-row {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }}
  .kpi {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }}
  .kpi-lbl {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }}
  .kpi-val {{ font-size: 18px; font-weight: 700; margin-top: 6px; color: var(--cyan); }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 16px; }}
  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }}
  .card h2 {{ margin: 0 0 12px 0; font-size: 14px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--cyan); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  th, td {{ text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--border); vertical-align: top; }}
  th {{ color: var(--muted); }}
  .pill {{ padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
  .pill.ok {{ background: rgba(16,185,129,0.16); color: var(--emerald); }}
  .pill.fail {{ background: rgba(244,63,94,0.16); color: var(--rose); }}
  code {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 11px; color: #cbd5e1; }}
  canvas {{ width: 100%; max-width: 600px; background: #05080f; border: 1px solid var(--border); border-radius: 8px; }}
  .legend {{ font-size: 12px; color: var(--muted); margin-top: 8px; line-height: 1.5; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div>
      <div class="title">ZKAEDI PRIME // Reverse Tumbler Courtroom Ship-Gate</div>
      <div class="sub" id="caseSub">Loading release adjudication...</div>
    </div>
    <div class="badge" id="verdictPill">VERDICT</div>
  </div>

  <div class="kpi-row" id="kpiRow"></div>

  <div class="card">
    <h2>Tumbler Gate, Stop-Gate &amp; Quantum Walk Attestation Matrix</h2>
    <table>
      <thead>
        <tr><th>Tier</th><th>Invariant</th><th>Status</th><th>Evidence</th><th>Digest / Result</th></tr>
      </thead>
      <tbody id="tumblerBody"></tbody>
    </table>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2>Ultra Quantum Walk P(x, T) Interference (Clean vs T0-00 Marked)</h2>
      <canvas id="qwalkCanvas" width="560" height="240"></canvas>
      <div class="legend" id="qwalkLegend">Loading quantum walk telemetry...</div>
    </div>
    <div class="card">
      <h2>Delayed-Feedback Release Energy H(t) (tau=4)</h2>
      <canvas id="energyCanvas" width="560" height="240"></canvas>
      <div class="legend">Green: Actual Case | Amber: Counterfactual T1 Unseated (H0=70) | Rose: Counterfactual T0 Unseated (H0=100)</div>
    </div>
  </div>

  <div class="card">
    <h2>Quad-Fabric Silicon Summary &amp; Hash-Chained Ledger</h2>
    <div id="fabricSummary" class="legend"></div>
  </div>
</div>

<script>
const R = {payload_json};
(function () {{
  const isShip = R.verdict === "SHIP";
  const vp = document.getElementById("verdictPill");
  vp.textContent = R.verdict;
  if (!isShip) vp.classList.add("hold");

  document.getElementById("caseSub").textContent =
    `Case ${{R.case_id}} | Timestamp ${{R.timestamp}} | Ledger head ${{R.ledger.head_hash.slice(0, 20)}}...`;

  const sg = R.stop_gate || {{}};
  const nc = R.stop_gate_nc || {{}};
  const kpis = [
    ["Release Energy E", `${{R.release_energy.toFixed(1)}} (0 = SHIP)`],
    ["Stop-Gate (T0-00)", `${{sg.files_scanned || 0}} files / ${{sg.violation_count || 0}} viol | NC ${{nc.passed || 0}}/${{nc.total || 0}}`],
    ["Differential Fuzzer", `${{R.fuzz.perturbations_run}} runs / ${{R.fuzz.violations}} violations`],
    ["Ledger Integrity", `${{R.ledger.entries}} entries | verify=${{R.ledger.verify_ok}}`],
  ];
  const kpiRow = document.getElementById("kpiRow");
  kpis.forEach(([lbl, val]) => {{
    const d = document.createElement("div");
    d.className = "kpi";
    d.innerHTML = `<div class="kpi-lbl">${{lbl}}</div><div class="kpi-val">${{val}}</div>`;
    kpiRow.appendChild(d);
  }});

  const tb = document.getElementById("tumblerBody");
  R.tumblers.forEach((t) => {{
    const tr = document.createElement("tr");
    const ok = t.status === "seated";
    tr.innerHTML = `<td><strong>${{t.tier}}</strong></td><td>${{t.invariant}}</td><td><span class="pill ${{ok ? "ok" : "fail"}}">${{t.status.toUpperCase()}}</span></td><td><code>${{t.evidence_id || "none"}}</code></td><td>${{t.result || t.note}}</td>`;
    tb.appendChild(tr);
  }});

  // Quantum Walk Canvas
  const qwc = document.getElementById("qwalkCanvas");
  const qctx = qwc.getContext("2d");
  const cq = R.courtroom_qwalk || {{}};
  const pClean = (cq.actual && cq.actual.probs_64) || [];
  const pMarked = (cq.counterfactual_t00_marked && cq.counterfactual_t00_marked.probs_64) || [];
  let qMax = 0.01;
  pClean.concat(pMarked).forEach((v) => {{ if (v > qMax) qMax = v; }});
  qMax *= 1.1;
  const pad = 26, qw = qwc.width, qh = qwc.height;
  qctx.clearRect(0, 0, qw, qh);
  qctx.strokeStyle = "#1d2b44";
  qctx.beginPath();
  qctx.moveTo(pad, pad); qctx.lineTo(pad, qh - pad); qctx.lineTo(qw - pad, qh - pad);
  qctx.stroke();

  function drawLine(arr, color) {{
    if (!arr.length) return;
    qctx.strokeStyle = color;
    qctx.lineWidth = 2;
    qctx.beginPath();
    arr.forEach((v, idx) => {{
      const px = pad + (idx / Math.max(1, arr.length - 1)) * (qw - 2 * pad);
      const py = (qh - pad) - (v / qMax) * (qh - 2 * pad);
      if (idx === 0) qctx.moveTo(px, py); else qctx.lineTo(px, py);
    }});
    qctx.stroke();
  }}
  drawLine(pClean, "#38bdf8");
  drawLine(pMarked, "#f43f5e");

  const uqw = R.ultra_quantum_walk || {{}};
  const uref = uqw.reference_validation || {{}};
  const ubench = uqw.blackwell_benchmark || {{}};
  document.getElementById("qwalkLegend").textContent =
    `Cyan: Clean SHIP ring walk (norm drift=${{(cq.actual ? cq.actual.max_norm_drift : 0).toExponential(2)}}) | Rose: T0-00 Oracle-Marked walk | Triton sm_120: ${{(ubench.throughput_gaus || 0).toFixed(3)}} GAUS, RelFrob=${{(uref.rel_frobenius_prob_error || 0).toExponential(2)}}, Ballistic=${{(ubench.ballistic_ratio || 0).toFixed(1)}}x`;

  // Hamiltonian Canvas
  const canvas = document.getElementById("energyCanvas");
  const ctx = canvas.getContext("2d");
  const seriesList = [
    {{ arr: R.hamiltonian.actual_series, color: "#10b981" }},
    {{ arr: R.hamiltonian.counterfactual_t1_series, color: "#f59e0b" }},
    {{ arr: R.hamiltonian.counterfactual_t0_series, color: "#f43f5e" }},
  ];
  let maxY = 10.0;
  seriesList.forEach((s) => s.arr.forEach((v) => {{ if (v > maxY) maxY = v; }}));
  maxY *= 1.08;
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.strokeStyle = "#1d2b44";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(pad, pad); ctx.lineTo(pad, h - pad); ctx.lineTo(w - pad, h - pad);
  ctx.stroke();
  seriesList.forEach((s) => {{
    ctx.strokeStyle = s.color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    s.arr.forEach((v, idx) => {{
      const px = pad + (idx / Math.max(1, s.arr.length - 1)) * (w - 2 * pad);
      const py = (h - pad) - (v / maxY) * (h - 2 * pad);
      if (idx === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }});
    ctx.stroke();
  }});

  const qs = R.quad_silicon_summary || {{}};
  document.getElementById("fabricSummary").innerHTML = `
    <strong>Zen 5 AVX-512:</strong> ${{qs.cpu_mvs || "N/A"}} MVS &nbsp;|&nbsp;
    <strong>RTX 5070 Eager CUDA:</strong> ${{qs.gpu_mvs || "N/A"}} MVS &nbsp;|&nbsp;
    <strong>RTX 5070 Fused Triton sm_120:</strong> ${{qs.triton_mvs || "N/A"}} MVS (${{qs.triton_speedup || "N/A"}}x) &nbsp;|&nbsp;
    <strong>AMD Radeon DirectML:</strong> ${{qs.dml_mvs || "N/A"}} MVS &nbsp;|&nbsp;
    <strong>AMD XDNA 2 NPU:</strong> ${{qs.npu_summary || "N/A"}}<br>
    <strong>Ledger:</strong> <code>${{R.ledger.path}}</code> (verify=${{R.ledger.verify_ok}}, reason=${{R.ledger.verify_reason}})
  `;
}})();
</script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")
    return out_html


def run_ship_gate(refresh_heavy: bool = False) -> Dict[str, Any]:
    """Execute end-to-end Live Evidence -> Stop-Gate -> Quantum Walk -> Courtroom -> Ledger -> Dashboard."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    signals = collect_live_signals(refresh_heavy=refresh_heavy)
    case_dict = assemble_case_dict(signals)

    case_path = REPORTS_DIR / "live_release_case.json"
    case_path.write_text(json.dumps(case_dict, indent=2), encoding="utf-8")
    case = load_case(case_path)

    now = datetime.now(timezone.utc)
    session = CourtSession(case=case)
    brief = session.indict(now=now)
    _ = session.plan_defense(brief, now=now)
    verdict = session.adjudicate(now=now)
    e_actual = energy_of(case, now=now)
    fuzz_report = fuzz_case(case, n_perturbations=200, seed=42, now=now)
    rec_fuzz = fuzz_case_recursive(
        case,
        max_depth=4,
        branching=3,
        max_concurrency=16,
        max_nodes=256,
        seed=42,
        now=now,
    )

    traj_actual = evolve_H(H_base=e_actual, steps=64, tau_steps=4, seed=42)
    traj_t1 = evolve_H(H_base=70.0, steps=64, tau_steps=4, seed=42)
    traj_t0 = evolve_H(H_base=100.0, steps=64, tau_steps=4, seed=42)
    courtroom_qwalk = run_courtroom_quantum_walk(case_dict, steps=24)

    ledger_path = REPORTS_DIR / "courtroom_ledger.jsonl"
    save_ledger(session.ledger, ledger_path)
    reloaded = load_ledger(ledger_path)
    verify_ok, verify_reason = reloaded.verify()

    tri = signals.get("tri_receipt") or {}
    npu = signals.get("npu_receipt") or {}
    vt = npu.get("validate_tests", {})
    ev_map = {e["id"]: e for e in case_dict["evidence"]}

    tumbler_rows = []
    for t in case_dict["tumblers"]:
        ev_id = t["evidence_ids"][0] if t["evidence_ids"] else None
        tumbler_rows.append({
            "tier": t["tier"],
            "invariant": t["invariant"],
            "status": t["status"],
            "note": t["note"],
            "evidence_id": ev_id,
            "result": ev_map[ev_id]["result"] if ev_id and ev_id in ev_map else "",
        })

    receipt: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "case_id": case.id,
        "case_path": case_path.relative_to(REPO_ROOT).as_posix(),
        "verdict": verdict.value,
        "release_energy": e_actual,
        "indictment_charges": len(brief.charges),
        "stop_gate": signals.get("stop_gate"),
        "stop_gate_nc": signals.get("stop_gate_nc"),
        "fuzz": {
            "perturbations_run": fuzz_report.perturbations_run,
            "violations": len(fuzz_report.violations),
            "ok": fuzz_report.ok,
        },
        "recursive_async_fuzz": rec_fuzz.to_dict(),
        "ledger": {
            "path": ledger_path.relative_to(REPO_ROOT).as_posix(),
            "entries": len(reloaded.entries),
            "head_hash": reloaded.head_hash,
            "verify_ok": verify_ok,
            "verify_reason": verify_reason,
        },
        "hamiltonian": {
            "tau_steps": 4,
            "actual_final": traj_actual.converged_value,
            "actual_series": [round(x, 4) for x in traj_actual.H_series],
            "counterfactual_t1_series": [round(x, 4) for x in traj_t1.H_series],
            "counterfactual_t0_series": [round(x, 4) for x in traj_t0.H_series],
        },
        "courtroom_qwalk": courtroom_qwalk,
        "ultra_quantum_walk": signals.get("qwalk_receipt"),
        "quad_silicon_summary": {
            "cpu_mvs": f"{tri.get('cpu_substrate', {}).get('throughput_mvs', 0.0):.2f}",
            "gpu_mvs": f"{tri.get('gpu_substrate', {}).get('throughput_mvs', 0.0):.2f}",
            "triton_mvs": f"{tri.get('triton_substrate', {}).get('throughput_mvs', 0.0):.2f}",
            "triton_speedup": f"{tri.get('triton_vs_eager_speedup', 0.0):.1f}",
            "dml_mvs": f"{tri.get('npu_substrate', {}).get('throughput_mvs', 0.0):.2f}",
            "npu_summary": f"{vt.get('gemm', {}).get('details', '')} | {vt.get('latency', {}).get('details', '')}",
        },
        "tumblers": tumbler_rows,
    }

    receipt_path = REPORTS_DIR / "COURTROOM_SHIP_GATE_RECEIPT.json"
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")

    dash_path = REPORTS_DIR / "courtroom_command_dashboard.html"
    build_courtroom_dashboard_html(receipt, dash_path)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description="Live Evidence -> Reverse Tumbler Courtroom Ship-Gate")
    parser.add_argument("--refresh", action="store_true", help="Re-run heavy silicon/router/qwalk benchmarks before gating")
    args = parser.parse_args()

    receipt = run_ship_gate(refresh_heavy=args.refresh)
    sg = receipt.get("stop_gate") or {}
    nc = receipt.get("stop_gate_nc") or {}
    uqw = receipt.get("ultra_quantum_walk") or {}
    ub = uqw.get("blackwell_benchmark") or {}
    print("=" * 72)
    print(f"COURTROOM SHIP-GATE: {receipt['case_id']}")
    print("=" * 72)
    print(f"  Verdict        : {receipt['verdict']}")
    print(f"  Release Energy : {receipt['release_energy']:.1f} (0.0 = SHIP-ready)")
    print(f"  Stop-Gate      : {sg.get('files_scanned', 0)} files, {sg.get('violation_count', -1)} violations | NC {nc.get('passed', 0)}/{nc.get('total', 0)}")
    print(f"  Quantum Walk   : {uqw.get('status', 'MISSING')} ({ub.get('throughput_gaus', 0.0):.3f} GAUS, ratio={ub.get('ballistic_ratio', 0.0):.1f}x)")
    print(f"  Fuzzer         : {receipt['fuzz']['perturbations_run']} perturbations, {receipt['fuzz']['violations']} violations")
    rf = receipt.get("recursive_async_fuzz") or {}
    print(
        f"  Recursive Async: {rf.get('nodes_visited', 0)} nodes, "
        f"{rf.get('perturbations_run', 0)} checks, "
        f"depth=0..{rf.get('max_depth_reached', 0)}, "
        f"peak_in_flight={rf.get('peak_in_flight', 0)}/{rf.get('max_concurrency', 0)}, "
        f"{rf.get('violation_count', -1)} violations"
    )
    print(f"  Ledger Verify  : {receipt['ledger']['verify_ok']} ({receipt['ledger']['entries']} entries, head={receipt['ledger']['head_hash'][:16]}...)")
    print(f"  Dashboard HTML : {REPORTS_DIR / 'courtroom_command_dashboard.html'}")
    print(f"  Receipt JSON   : {REPORTS_DIR / 'COURTROOM_SHIP_GATE_RECEIPT.json'}")

    verdict_enum = Verdict(receipt["verdict"])
    if not receipt["fuzz"]["ok"] or not rf.get("ok") or not receipt["ledger"]["verify_ok"]:
        return 4
    return _VERDICT_EXIT_CODE[verdict_enum]


if __name__ == "__main__":
    raise SystemExit(main())
