#!/usr/bin/env python3
"""Unified ZKAEDI Core CLI dispatcher for tests, hygiene, Tri-Silicon parity, routing, and courtroom."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_env import wsl_python_bash_cmd  # noqa: E402


def to_wsl_path(win_path: Path) -> str:
    resolved = win_path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    rest = resolved.as_posix().split(":", 1)[1].lstrip("/")
    return f"/mnt/{drive}/{rest}"


def _run_step(label: str, cmd: List[str], cwd: Path | None = None) -> int:
    print(f"\n=== [{label}] ===")
    print("+", " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(cwd or REPO_ROOT))
    if proc.returncode != 0:
        print(f"[FAIL] {label} exited with code {proc.returncode}", file=sys.stderr)
    else:
        print(f"[PASS] {label}")
    return proc.returncode


def cmd_hygiene(_: argparse.Namespace) -> int:
    return _run_step(
        "Repo Hygiene",
        [sys.executable, "-m", "unittest", "tests.test_repo_hygiene", "-v"],
    )


def cmd_test(_: argparse.Namespace) -> int:
    wsl_root = to_wsl_path(REPO_ROOT)
    steps = [
        (
            "P0 Truthfulness Tests",
            [sys.executable, "-m", "unittest", "tests.test_p0_truthfulness", "-v"],
        ),
        (
            "Repo Hygiene Tests",
            [sys.executable, "-m", "unittest", "tests.test_repo_hygiene", "-v"],
        ),
        (
            "Ship-Gate & Quad-Silicon Tests",
            [sys.executable, "-m", "unittest", "tests.test_ship_gate_and_quad_silicon", "-v"],
        ),
        (
            "Stop-Gate & Quantum Walk Tests",
            [sys.executable, "-m", "unittest", "tests.test_stop_gate_and_quantum_walk", "-v"],
        ),
        (
            "Packaging & Showcase Tests",
            [sys.executable, "-m", "unittest", "tests.test_packaging_and_showcase", "-v"],
        ),
        (
            "ZCC WASM32 & Tiled QWalk Tests",
            [sys.executable, "-m", "unittest", "tests.test_zcc_wasm_and_tiled_qwalk", "-v"],
        ),
        (
            "2D Grover & Yoshida-4 MD Tests",
            [sys.executable, "-m", "unittest", "tests.test_grover2d_and_yoshida_md", "-v"],
        ),
        (
            "3D Grover & FHN Mode-B Tests",
            [sys.executable, "-m", "unittest", "tests.test_grover3d_and_fhn_prime", "-v"],
        ),
        (
            "Schrodinger, Bridge & ONNX Surrogate Tests",
            [sys.executable, "-m", "unittest", "tests.test_schrodinger_bridge_and_surrogate", "-v"],
        ),
        (
            "Conservative Surrogate & Catalyst Evolution Tests",
            [sys.executable, "-m", "unittest", "tests.test_conservative_surrogate_and_evolution", "-v"],
        ),
        (
            "Recursive Async Fuzzer Tests",
            [sys.executable, "-m", "unittest", "tests.test_recursive_async_fuzzer", "-v"],
        ),
        (
            "ZCC Courtroom Compile & Parity Tests",
            [sys.executable, "-m", "unittest", "tests.test_courtroom_zcc_compile", "-v"],
        ),
        (
            "ZKAEDI Core Hybrid Agent Tests",
            [sys.executable, "-m", "unittest", "tests.test_zkaedi_core_agent", "-v"],
        ),
        (
            "ZKAEDI EPISTEME x METRON v3 Tests",
            [sys.executable, "-m", "unittest", "tests.test_episteme_v3", "-v"],
        ),
        (
            "ZKAEDI HENOSIS v4 Tests",
            [sys.executable, "-m", "unittest", "tests.test_henosis_v4", "-v"],
        ),
        (
            "ZKAEDI PHRONESIS v5 Tests",
            [sys.executable, "-m", "unittest", "tests.test_phronesis_v5", "-v"],
        ),
        (
            "ZKAEDI SOPHIA v6 Tests",
            [sys.executable, "-m", "unittest", "tests.test_sophia_v6", "-v"],
        ),
        (
            "ZKAEDI NOUS v7 Tests",
            [sys.executable, "-m", "unittest", "tests.test_nous_v7", "-v"],
        ),
        (
            "ZKAEDI LOGOS v8 Tests",
            [sys.executable, "-m", "unittest", "tests.test_logos_v8", "-v"],
        ),
        (
            "ZKAEDI TELEIOS v9 Tests",
            [sys.executable, "-m", "unittest", "tests.test_teleios_v9", "-v"],
        ),
        (
            "ZKAEDI Quad-Silicon Battle Tests",
            [sys.executable, "-m", "unittest", "tests.test_quad_silicon_battle", "-v"],
        ),
        (
            "ZKAEDI TETRAKRATOR v10.0 Tests",
            [sys.executable, "-m", "unittest", "tests.test_tetrakrator_v10", "-v"],
        ),
        (
            "ZKAEDI TETRAKRATOR v10.1 SPHRAGIS Tests",
            [sys.executable, "-m", "unittest", "tests.test_tetrakrator_v10_1_sphragis", "-v"],
        ),
        (
            "ZKAEDI ANEXARTESIA External Independence Tests",
            [sys.executable, "-m", "unittest", "tests.test_anexartesia", "-v"],
        ),
        (
            "ZKAEDI EXOMARTYRIA Multi-Arch & External Independence Tests",
            [sys.executable, "-m", "unittest", "tests.test_exomartyria", "-v"],
        ),
        (
            "ZKAEDI APODOSIS v11.0.0 Immutable Release & Containment Tests",
            [sys.executable, "-m", "unittest", "tests.test_apodosis", "-v"],
        ),
        (
            "ZKAEDI Quantum Stabilizer, Polar U(d), Density CPTP & CHP Parity Tests",
            [sys.executable, "-m", "unittest", "tests.test_quantum_stabilizer", "-v"],
        ),
        (
            "ZKAEDI PYKNOSIS VI, APORIA VI & KAIROS V Tests",
            [sys.executable, "-m", "unittest", "tests.test_aporia6_kairos5", "-v"],
        ),
        (
            "ZKAEDI PHILOPONOS VII Qualification & Verifier Tests",
            [sys.executable, "-m", "unittest", "tests.test_philoponos_v7", "-v"],
        ),
        (
            "ZKAEDI EPISTEMOKRATOR VIII Evidence-Governed Qualification Tests",
            [sys.executable, "-m", "unittest", "tests.test_epistemokrator_v8", "-v"],
        ),
        (
            "ZKAEDI ULTRAINSTINCT OMEGA Hyperknowledge Tests",
            [sys.executable, "-m", "unittest", "tests.test_ultrainstinct_omega", "-v"],
        ),
        (
            "ZKAEDI ULTRAINSTINCT OMEGA Portable CI Tests",
            [sys.executable, "-m", "unittest", "tests.test_ultrainstinct_portable_ci", "-v"],
        ),
        (
            "ZKAEDI PANTOGNOSIS OMEGA End-to-End Tests",
            [sys.executable, "-m", "unittest", "tests.test_pantognosis_omega", "-v"],
        ),
        (
            "ZKAEDI PANTOGNOSIS OMEGA Portable CI Tests",
            [sys.executable, "-m", "unittest", "tests.test_pantognosis_portable_ci", "-v"],
        ),
        (
            "ZKAEDI ALETHINOS OMEGA End-to-End Tests",
            [sys.executable, "-m", "unittest", "tests.test_alethinos_omega", "-v"],
        ),
        (
            "ZKAEDI ALETHINOS OMEGA Portable CI Tests",
            [sys.executable, "-m", "unittest", "tests.test_alethinos_portable_ci", "-v"],
        ),
        (
            "ZKAEDI APODEIXIS OMEGA v12 Contracts & Engines Tests",
            [sys.executable, "-m", "unittest", "tests.test_apodeixis_v12_contracts", "-v"],
        ),
        (
            "ZKAEDI APODEIXIS OMEGA v12 Portable CI Tests",
            [sys.executable, "-m", "unittest", "tests.test_apodeixis_v12_portable_ci", "-v"],
        ),
        (
            "ZKAEDI APODEIXIS OMEGA v12 End-to-End Release Tests",
            [sys.executable, "-m", "unittest", "tests.test_apodeixis_v12_omega", "-v"],
        ),
        (
            "Courtroom Release Energy Tests",
            [sys.executable, str(REPO_ROOT / "courtroom" / "test_release_energy.py")],
        ),
        (
            "Courtroom Case Schema Tests",
            [sys.executable, str(REPO_ROOT / "courtroom" / "test_case_schema.py")],
        ),
        (
            "Courtroom Ledger Store Tests",
            [sys.executable, str(REPO_ROOT / "courtroom" / "test_ledger_store.py")],
        ),
        (
            "Courtroom Tier Parser Tests",
            [sys.executable, str(REPO_ROOT / "courtroom" / "test_tier_parser.py")],
        ),
        (
            "Temporal Drift 100% Coverage Gauntlet (WSL POSIX)",
            ["wsl", "python3", f"{wsl_root}/tools/zkaedi_temporal_drift_unified.py"],
        ),
        (
            "C99 Hamiltonian & Yoshida Reference Test (WSL GCC)",
            [
                "wsl",
                "bash",
                "-c",
                (
                    f"cd {wsl_root} && "
                    "gcc -O2 -I. src/hamiltonian.c tests/test_hamiltonian_c.c -lm -o /tmp/test_ham_c && "
                    "/tmp/test_ham_c && rm -f /tmp/test_ham_c"
                ),
            ],
        ),
    ]
    for label, cmd in steps:
        rc = _run_step(label, cmd)
        if rc != 0:
            return rc
    print("\nALL_ZKAEDI_CORE_TESTS_GREEN")
    return 0


def cmd_tri_silicon(ns: argparse.Namespace) -> int:
    cmd = [
        sys.executable,
        str(REPO_ROOT / "tools" / "zkaedi_tri_silicon_catalyst_cross_val.py"),
        "--grid-size",
        str(ns.grid_size),
        "--repeats",
        str(ns.repeats),
        "--dml-device-id",
        str(ns.dml_device_id),
    ]
    if ns.skip_html:
        cmd.append("--skip-html")
    if ns.skip_npu_probe:
        cmd.append("--skip-npu-probe")
    return _run_step("Quad-Fabric Catalyst Cross-Validation", cmd)


def cmd_npu_probe(_: argparse.Namespace) -> int:
    return _run_step(
        "Physical AMD XDNA 2 NPU Hardware Probe",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_xdna2_npu_probe.py")],
    )


def cmd_ship_gate(ns: argparse.Namespace) -> int:
    cmd = [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_ship_gate.py")]
    if ns.refresh:
        cmd.append("--refresh")
    return _run_step("Reverse Tumbler Courtroom Ship-Gate", cmd)


def cmd_stop_gate(_: argparse.Namespace) -> int:
    rc1 = _run_step(
        "Courtroom AST Stop-Gate (Canonical Repo)",
        [sys.executable, str(REPO_ROOT / "courtroom" / "audit_cli.py"), "stop-gate"],
        cwd=REPO_ROOT / "courtroom",
    )
    if rc1 != 0:
        return rc1
    return _run_step(
        "Stop-Gate Negative Controls (NC-1..8)",
        [sys.executable, str(REPO_ROOT / "courtroom" / "audit_cli.py"), "negative-controls"],
        cwd=REPO_ROOT / "courtroom",
    )


def cmd_quantum_walk(_: argparse.Namespace) -> int:
    wsl_script = to_wsl_path(REPO_ROOT / "tools" / "zkaedi_ultra_quantum_walk_triton.py")
    wsl_out = to_wsl_path(REPO_ROOT / "reports" / "ULTRA_QUANTUM_WALK_RECEIPT.json")
    return _run_step(
        "Ultra Quantum Walk (FP64 + Triton sm_120)",
        wsl_python_bash_cmd(wsl_script, ["--out-json", wsl_out], with_triton_include=True),
    )


def cmd_showcase(_: argparse.Namespace) -> int:
    return _run_step(
        "Zero-CDN Showcase Portal Build",
        [sys.executable, str(REPO_ROOT / "tools" / "build_showcase_portal.py")],
    )


def cmd_wasm_parity(_: argparse.Namespace) -> int:
    return _run_step(
        "ZCC WASM32 Parity Verification",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_zcc_wasm_bridge.py")],
    )


def cmd_quantum_stabilizer(_: argparse.Namespace) -> int:
    return _run_step(
        "ZKAEDI Quantum Polar, Density & C99 CHP Stabilizer Receipt",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_quantum_stabilizer.py"), "--write-receipt"],
    )


def cmd_courtroom_zcc(_: argparse.Namespace) -> int:
    return _run_step(
        "ZCC Courtroom & Recursive Fuzzer Compile (WASM32 + Win64 PE32+)",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_courtroom_zcc_bridge.py")],
    )


def _run_wsl_triton(label: str, script_rel: str, receipt_rel: str) -> int:
    wsl_script = to_wsl_path(REPO_ROOT / script_rel)
    wsl_out = to_wsl_path(REPO_ROOT / receipt_rel)
    return _run_step(
        label,
        wsl_python_bash_cmd(wsl_script, ["--out-json", wsl_out], with_triton_include=True),
    )


def cmd_grover_2d(_: argparse.Namespace) -> int:
    return _run_wsl_triton(
        "2D 4-Coin Grover Spatial Search (FP64 + Triton sm_120)",
        "tools/zkaedi_2d_grover_walk_triton.py",
        "reports/GROVER_2D_QUANTUM_WALK_RECEIPT.json",
    )


def cmd_yoshida_md(_: argparse.Namespace) -> int:
    return _run_wsl_triton(
        "Symplectic 3D Yoshida-4 131K Swarm MD (FP64 + Triton sm_120)",
        "tools/zkaedi_yoshida_md_triton.py",
        "reports/YOSHIDA_MD_SWARM_RECEIPT.json",
    )


def cmd_grover_3d(_: argparse.Namespace) -> int:
    return _run_wsl_triton(
        "3D 6-Coin Grover Spatial Search (FP64 + Triton sm_120)",
        "tools/zkaedi_3d_grover_walk_triton.py",
        "reports/GROVER_3D_QUANTUM_WALK_RECEIPT.json",
    )


def cmd_fhn_prime(_: argparse.Namespace) -> int:
    return _run_wsl_triton(
        "2D FHN Two-Field PRIME Mode-B RK4 (FP64 + Triton sm_120)",
        "tools/zkaedi_fhn_prime_triton.py",
        "reports/FHN_PRIME_MODE_B_RECEIPT.json",
    )


def cmd_schrodinger(_: argparse.Namespace) -> int:
    return _run_wsl_triton(
        "2D Split-Operator Schrodinger Tunneling & KIE (Triton sm_120)",
        "tools/zkaedi_schrodinger_tunneling_triton.py",
        "reports/SCHRODINGER_TUNNELING_RECEIPT.json",
    )


def cmd_npu_surrogate(_: argparse.Namespace) -> int:
    return _run_step(
        "Neural [Mo2Fe6S8C] Surrogate (ONNX DirectML + XDNA 2)",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_npu_surrogate.py")],
    )


def cmd_catalyst_evo(_: argparse.Namespace) -> int:
    return _run_wsl_triton(
        "Evolutionary [M2Fe6S8C] Catalyst Discovery (RTX 5070)",
        "tools/zkaedi_catalyst_evolution_triton.py",
        "reports/CATALYST_EVOLUTION_RECEIPT.json",
    )


def cmd_serve(ns: argparse.Namespace) -> int:
    cmd = [sys.executable, str(REPO_ROOT / "tools" / "serve_showcase.py"), "--port", str(ns.port)]
    if ns.open:
        cmd.append("--open")
    return _run_step("Showcase & Live RTX 5070 Compute Bridge", cmd)


def cmd_router(_: argparse.Namespace) -> int:
    return _run_step(
        "Tri-Silicon Roofline Auto-Router",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_tri_silicon_router.py")],
    )


def cmd_courtroom(ns: argparse.Namespace) -> int:
    extra = list(ns.args or [])
    if extra and extra[0] == "--":
        extra = extra[1:]
    return _run_step(
        "Courtroom Audit CLI",
        [sys.executable, str(REPO_ROOT / "courtroom" / "audit_cli.py"), *extra],
        cwd=REPO_ROOT / "courtroom",
    )


def cmd_fuzz_async(ns: argparse.Namespace) -> int:
    default_live = REPO_ROOT / "reports" / "live_release_case.json"
    default_sample = REPO_ROOT / "courtroom" / "sample_case.json"
    if ns.case:
        raw_case = Path(ns.case)
        case_path = raw_case if raw_case.is_absolute() else (REPO_ROOT / raw_case)
    else:
        case_path = default_live if default_live.exists() else default_sample

    if ns.out_json:
        raw_out = Path(ns.out_json)
        out_path = raw_out if raw_out.is_absolute() else (REPO_ROOT / raw_out)
    else:
        out_path = REPO_ROOT / "reports" / "RECURSIVE_ASYNC_FUZZ_RECEIPT.json"

    cmd = [
        sys.executable,
        str(REPO_ROOT / "courtroom" / "audit_cli.py"),
        "fuzz-async",
        str(case_path),
        "--depth",
        str(ns.depth),
        "--branching",
        str(ns.branching),
        "--concurrency",
        str(ns.concurrency),
        "--max-nodes",
        str(ns.max_nodes),
        "--seed",
        str(ns.seed),
        "--seeds",
        str(ns.seeds),
        "--out-json",
        str(out_path),
    ]
    if ns.json:
        cmd.append("--json")
    return _run_step(
        "Recursive Async Differential Fuzzer",
        cmd,
        cwd=REPO_ROOT / "courtroom",
    )


def cmd_agent(ns: argparse.Namespace) -> int:
    extra = list(ns.args or [])
    if extra and extra[0] == "--":
        extra = extra[1:]
    return _run_step(
        "ZKAEDI Core Hybrid Package Agent",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_core_agent.py"), *extra],
    )


def cmd_agent_train(ns: argparse.Namespace) -> int:
    extra = list(ns.args or [])
    if extra and extra[0] == "--":
        extra = extra[1:]
    return _run_step(
        "ZKAEDI Core Agent RTX 5070 LoRA Training & ZCCLORA1 Audit",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_agent_trainer.py"), *extra],
    )


def cmd_synergeia(_: argparse.Namespace) -> int:
    rec_path = REPO_ROOT / "reports" / "ZKAEDI_GNOSIS_SYNERGEIA_RECEIPT.json"
    if rec_path.is_file():
        print(rec_path.read_text(encoding="utf-8"))
        return 0
    print(f"Missing {rec_path}; run zkaedi_cli.py agent-train first.", file=sys.stderr)
    return 2


def cmd_episteme(ns: argparse.Namespace) -> int:
    extra = list(ns.args or [])
    if extra and extra[0] == "--":
        extra = extra[1:]
    return _run_step(
        "ZKAEDI EPISTEME v3 Gate & Forensics Engine",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_episteme.py"), *extra],
    )


def cmd_episteme_championship(ns: argparse.Namespace) -> int:
    extra = list(ns.args or [])
    if extra and extra[0] == "--":
        extra = extra[1:]
    return _run_step(
        "ZKAEDI EPISTEME x METRON v3 RTX 5070 Championship",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_metron_championship.py"), *extra],
    )


def cmd_episteme_verify(_: argparse.Namespace) -> int:
    return _run_step(
        "ZKAEDI EPISTEME v3 Independent Release Verification",
        [sys.executable, str(REPO_ROOT / "tools" / "verify_episteme_release.py")],
    )


def cmd_henosis_grand(ns: argparse.Namespace) -> int:
    extra = list(ns.args or [])
    if extra and extra[0] == "--":
        extra = extra[1:]
    return _run_step(
        "ZKAEDI HENOSIS v4 Campaign I (5-Seed Grand Championship)",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_henosis_grand.py"), *extra],
    )


def cmd_henosis_run(ns: argparse.Namespace) -> int:
    extra = list(ns.args or [])
    if extra and extra[0] == "--":
        extra = extra[1:]
    return _run_step(
        "ZKAEDI HENOSIS v4 Live Campaigns II-X Runner",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_henosis_runner.py"), *extra],
    )


def cmd_henosis_verify(_: argparse.Namespace) -> int:
    return _run_step(
        "ZKAEDI HENOSIS v4 Independent Release Verifier",
        [sys.executable, str(REPO_ROOT / "tools" / "HENOSIS_INDEPENDENT_VERIFIER.py")],
    )


def cmd_henosis_audit(_: argparse.Namespace) -> int:
    return _run_step(
        "ZKAEDI HENOSIS v4 External 8-Fossil Auditor",
        [sys.executable, str(REPO_ROOT / "tools" / "HENOSIS_EXTERNAL_AUDITOR.py")],
    )


def cmd_phronesis_reproduce(_: argparse.Namespace) -> int:
    return _run_step(
        "ZKAEDI PHRONESIS v5 Campaign I (ALETHEIA) Statistical Reproducer",
        [sys.executable, str(REPO_ROOT / "tools" / "aletheia_reproduce_stats.py")],
    )


def cmd_phronesis_run(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step(
        "ZKAEDI PHRONESIS v5 Live RTX 5070 Runner",
        [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_phronesis_runner.py"), *extra],
    )


def cmd_phronesis_verify(_: argparse.Namespace) -> int:
    return _run_step(
        "ZKAEDI PHRONESIS v5 Independent Release Verifier",
        [sys.executable, str(REPO_ROOT / "tools" / "PHRONESIS_VERIFY.py")],
    )


def cmd_sophia_freeze(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI SOPHIA v6 Phase 0 Freeze", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_sophia_freeze.py")])


def cmd_sophia_mnemosyne(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI SOPHIA v6 MNEMOSYNE III", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_mnemosyne_bench.py"), *extra])


def cmd_sophia_track_a(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI SOPHIA v6 Track A", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_sophia_track_a.py"), *extra])


def cmd_sophia_synergeia(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI SOPHIA v6 Track B 8-Seed", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_synergeia_8seed.py"), *extra])


def cmd_sophia_track_c(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI SOPHIA v6 Track C", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_sophia_track_c.py"), *extra])


def cmd_sophia_verify(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI SOPHIA v6 Verifier & Meta-Verifier", [sys.executable, str(REPO_ROOT / "tools" / "SOPHIA_VERIFY.py")])


def cmd_sophia_audit(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI SOPHIA v6 External Auditor", [sys.executable, str(REPO_ROOT / "tools" / "SOPHIA_EXTERNAL_AUDITOR.py")])


def cmd_nous_freeze(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI NOUS v7 Phase I Freeze", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_nous_freeze.py")])


def cmd_nous_themis(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI NOUS v7 THEMIS 100K", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_themis_auth.py")])


def cmd_nous_hephaestus(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI NOUS v7 HEPHAESTUS ZCC", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_hephaestus_zcc.py")])


def cmd_nous_run(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI NOUS v7 Sequential GPU Suite", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_nous_gpu_runner.py"), *extra])


def cmd_nous_api(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI NOUS v7 EXOUSIA API", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_nous_api.py"), *extra])


def cmd_nous_seal(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI NOUS v7 AGON & ALETHEIA Seal", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_nous_seal.py"), *extra])


def cmd_nous_verify(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI NOUS v7 Release Verifier", [sys.executable, str(REPO_ROOT / "tools" / "NOUS_VERIFY.py")])


def cmd_nous_audit(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI NOUS v7 External Auditor", [sys.executable, str(REPO_ROOT / "tools" / "NOUS_EXTERNAL_AUDITOR.py")])


def cmd_logos_freeze(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI LOGOS v8 Phase 0 Freeze", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_logos_freeze.py")])


def cmd_logos_themis2(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI LOGOS v8 THEMIS II 1M", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_logos_themis2.py")])


def cmd_logos_hephaestus2(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI LOGOS v8 HEPHAESTUS II ZCC", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_logos_hephaestus2.py")])


def cmd_logos_run(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI LOGOS v8 Sequential GPU Suite", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_logos_gpu_runner.py"), *extra])


def cmd_logos_exousia2(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI LOGOS v8 EXOUSIA II Load Suite", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_logos_exousia2.py")])


def cmd_logos_seal(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI LOGOS v8 AGON II & Ed25519 Seal", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_logos_seal.py"), *extra])


def cmd_logos_verify(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI LOGOS v8 Release Verifier", [sys.executable, str(REPO_ROOT / "tools" / "LOGOS_VERIFY.py")])


def cmd_logos_audit(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI LOGOS v8 External Auditor", [sys.executable, str(REPO_ROOT / "tools" / "LOGOS_EXTERNAL_AUDITOR.py")])


def cmd_teleios_freeze(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI TELEIOS v9 Freeze & Preregistration", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_teleios_freeze.py")])


def cmd_teleios_wasm(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI TELEIOS v9 HEPHAESTUS III ZCC WASM Runtime", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_teleios_wasm_runtime.py")])


def cmd_teleios_run(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI TELEIOS v9 Sequential GPU Suite", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_teleios_gpu_runner.py"), *extra])


def cmd_teleios_api(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI TELEIOS v9 EXOUSIA III Live WASM Suite", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_teleios_exousia3.py")])


def cmd_teleios_seal(ns: argparse.Namespace) -> int:
    extra = getattr(ns, "args", []) or []
    return _run_step("ZKAEDI TELEIOS v9 AGON III & Ed25519 Seal", [sys.executable, str(REPO_ROOT / "tools" / "zkaedi_teleios_seal.py"), *extra])


def cmd_teleios_verify(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI TELEIOS v9 Release Verifier", [sys.executable, str(REPO_ROOT / "tools" / "TELEIOS_VERIFY.py")])


def cmd_teleios_audit(_: argparse.Namespace) -> int:
    return _run_step("ZKAEDI TELEIOS v9 External Auditor", [sys.executable, str(REPO_ROOT / "tools" / "TELEIOS_EXTERNAL_AUDITOR.py")])


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="zkaedi",
        description="Unified ZKAEDI Core CLI dispatcher",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_test = sub.add_parser("test", help="Run all Python, C99, hygiene, courtroom, and coverage tests")
    p_test.set_defaults(func=cmd_test)

    p_hyg = sub.add_parser("hygiene", help="Run repository hygiene checks")
    p_hyg.set_defaults(func=cmd_hygiene)

    p_tri = sub.add_parser("tri-silicon", help="Run [Mo2Fe6S8C] Quad-Fabric cross-validation & HTML build")
    p_tri.add_argument("--grid-size", type=int, default=64)
    p_tri.add_argument("--repeats", type=int, default=10)
    p_tri.add_argument("--dml-device-id", type=int, default=1)
    p_tri.add_argument("--skip-html", action="store_true")
    p_tri.add_argument("--skip-npu-probe", action="store_true")
    p_tri.set_defaults(func=cmd_tri_silicon)

    p_npu = sub.add_parser("npu-probe", help="Run physical AMD XDNA 2 Krackan NPU DXCore + XRT probe")
    p_npu.set_defaults(func=cmd_npu_probe)

    p_ship = sub.add_parser("ship-gate", help="Adjudicate live repo evidence via Courtroom Ship-Gate")
    p_ship.add_argument("--refresh", action="store_true", help="Re-run heavy silicon/router benchmarks first")
    p_ship.set_defaults(func=cmd_ship_gate)

    p_sg = sub.add_parser("stop-gate", help="Run Courtroom AST Stop-Gate scan and NC-1..8 negative controls")
    p_sg.set_defaults(func=cmd_stop_gate)

    p_qw = sub.add_parser("quantum-walk", help="Run FP64 + Triton sm_120 Ultra Quantum Walk cross-validation")
    p_qw.set_defaults(func=cmd_quantum_walk)

    p_sc = sub.add_parser("showcase", help="Build Zero-CDN GitHub Pages Showcase Portal in docs/showcase/")
    p_sc.set_defaults(func=cmd_showcase)

    p_wp = sub.add_parser("wasm-parity", help="Compile ZCC WASM32 kernels and verify parity vs AVX-512 & FP64")
    p_wp.set_defaults(func=cmd_wasm_parity)

    p_czcc = sub.add_parser(
        "courtroom-zcc",
        help="Compile C99 Courtroom & Recursive Fuzzer via bin/zcc.exe (WASM32 + Win64 PE32+) and verify 256-case parity",
    )
    p_czcc.set_defaults(func=cmd_courtroom_zcc)

    p_qst = sub.add_parser("quantum-stabilizer", help="Run U(d) polar, FHN, density & C99 CHP parity stabilizer suite")
    p_qst.set_defaults(func=cmd_quantum_stabilizer)

    p_g2 = sub.add_parser("grover-2d", help="Run 2D 4-Coin Grover Quantum Walk on Triton sm_120")
    p_g2.set_defaults(func=cmd_grover_2d)

    p_ym = sub.add_parser("yoshida-md", help="Run 131K-particle 3D Yoshida-4 Swarm MD on Triton sm_120")
    p_ym.set_defaults(func=cmd_yoshida_md)

    p_g3 = sub.add_parser("grover-3d", help="Run 3D 6-Coin Grover Quantum Walk on Triton sm_120")
    p_g3.set_defaults(func=cmd_grover_3d)

    p_fh = sub.add_parser("fhn-prime", help="Run 2D FHN PRIME Mode-B RK4 solver on Triton sm_120")
    p_fh.set_defaults(func=cmd_fhn_prime)

    p_sc2 = sub.add_parser("schrodinger", help="Run 2D Split-Operator Schrodinger Tunneling & H+/D+ KIE")
    p_sc2.set_defaults(func=cmd_schrodinger)

    p_ns = sub.add_parser("npu-surrogate", help="Train ONNX force surrogate and benchmark DirectML / XDNA 2")
    p_ns.set_defaults(func=cmd_npu_surrogate)

    p_ce = sub.add_parser("catalyst-evo", help="Run Evolutionary [M2Fe6S8C] Catalyst Discovery on RTX 5070")
    p_ce.set_defaults(func=cmd_catalyst_evo)

    p_srv = sub.add_parser("serve", help="Serve docs/showcase/ with live 127.0.0.1 RTX 5070 compute bridge")
    p_srv.add_argument("--port", type=int, default=8787)
    p_srv.add_argument("--open", action="store_true")
    p_srv.set_defaults(func=cmd_serve)

    p_rtr = sub.add_parser("router", help="Profile and route across Zen 5, RTX 5070 CUDA, and DirectML")
    p_rtr.set_defaults(func=cmd_router)

    p_crt = sub.add_parser("courtroom", help="Forward arguments to courtroom/audit_cli.py")
    p_crt.add_argument("args", nargs=argparse.REMAINDER)
    p_crt.set_defaults(func=cmd_courtroom)

    p_fa = sub.add_parser("fuzz-async", help="Run recursive async differential fuzzer on live or sample case")
    p_fa.add_argument("--case", default=None, help="Path to case JSON (defaults to reports/live_release_case.json)")
    p_fa.add_argument("--depth", type=int, default=4)
    p_fa.add_argument("--branching", type=int, default=3)
    p_fa.add_argument("--concurrency", type=int, default=16)
    p_fa.add_argument("--max-nodes", type=int, default=512)
    p_fa.add_argument("--seed", type=int, default=42)
    p_fa.add_argument("--seeds", type=int, default=1, help="Concurrent multi-seed recursive fuzz trees")
    p_fa.add_argument("--out-json", default=None)
    p_fa.add_argument("--json", action="store_true")
    p_fa.set_defaults(func=cmd_fuzz_async)

    p_ag = sub.add_parser("agent", help="Run ZKAEDI Core Hybrid Package Agent (forwards args to tools/zkaedi_core_agent.py)")
    p_ag.add_argument("args", nargs=argparse.REMAINDER)
    p_ag.set_defaults(func=cmd_agent)

    p_at = sub.add_parser("agent-train", help="Train and audit ZKAEDI Core Agent LoRA cartridge on RTX 5070")
    p_at.add_argument("args", nargs=argparse.REMAINDER)
    p_at.set_defaults(func=cmd_agent_train)

    p_syn = sub.add_parser("synergeia", help="Display GNOSIS x SYNERGEIA 5-profile synergy certificate receipt")
    p_syn.set_defaults(func=cmd_synergeia)

    p_ep = sub.add_parser("episteme", help="Run EPISTEME v3 offline gates (--freeze-v2, --dev-retrieval, --adversarial-gauntlet, --gate-mutations)")
    p_ep.add_argument("args", nargs=argparse.REMAINDER)
    p_ep.set_defaults(func=cmd_episteme)

    p_ec = sub.add_parser("episteme-championship", help="Run EPISTEME x METRON v3 RTX 5070 championship (forwards args)")
    p_ec.add_argument("args", nargs=argparse.REMAINDER)
    p_ec.set_defaults(func=cmd_episteme_championship)

    p_ev = sub.add_parser("episteme-verify", help="Verify EPISTEME v3 genesis freeze, SHA-256 manifest, SPHRAGIS, KAIROS & Observatory")
    p_ev.set_defaults(func=cmd_episteme_verify)

    p_hg = sub.add_parser("henosis-grand", help="Run HENOSIS v4 Phase 0 v3 freeze or Campaign I 5-seed championship")
    p_hg.add_argument("args", nargs=argparse.REMAINDER)
    p_hg.set_defaults(func=cmd_henosis_grand)

    p_hr = sub.add_parser("henosis-run", help="Run HENOSIS v4 Campaigns II-X on RTX 5070")
    p_hr.add_argument("args", nargs=argparse.REMAINDER)
    p_hr.set_defaults(func=cmd_henosis_run)

    p_hv = sub.add_parser("henosis-verify", help="Verify all 16 HENOSIS v4 deliverables, SHA256SUMS, KAIROS & EF-7")
    p_hv.set_defaults(func=cmd_henosis_verify)

    p_ha = sub.add_parser("henosis-audit", help="Run External Adversarial Auditor over all 8 Critical Release Fossils")
    p_ha.set_defaults(func=cmd_henosis_audit)

    p_pr = sub.add_parser("phronesis-reproduce", help="Reproduce Campaign I (ALETHEIA) 5-seed stats from raw bit vectors")
    p_pr.set_defaults(func=cmd_phronesis_reproduce)

    p_pru = sub.add_parser("phronesis-run", help="Run PHRONESIS v5.0 Campaigns II-X on RTX 5070")
    p_pru.add_argument("args", nargs=argparse.REMAINDER)
    p_pru.set_defaults(func=cmd_phronesis_run)

    p_pv = sub.add_parser("phronesis-verify", help="Verify PHRONESIS v5.0 deliverables, APODEIXIS, Antagonists, KAIROS & EF-7")
    p_pv.set_defaults(func=cmd_phronesis_verify)

    p_sf = sub.add_parser("sophia-freeze", help="Freeze PHRONESIS v5 baseline & preregister SOPHIA v6")
    p_sf.set_defaults(func=cmd_sophia_freeze)

    p_sm = sub.add_parser("sophia-mnemosyne", help="Run MNEMOSYNE III multi-slot KV cache championship")
    p_sm.add_argument("args", nargs=argparse.REMAINDER)
    p_sm.set_defaults(func=cmd_sophia_mnemosyne)

    p_sa = sub.add_parser("sophia-track-a", help="Run SOPHIA v6 Track A (PYKNOSIS II, CPU Allocator, APORIA II, METRON II)")
    p_sa.add_argument("args", nargs=argparse.REMAINDER)
    p_sa.set_defaults(func=cmd_sophia_track_a)

    p_ss = sub.add_parser("sophia-synergeia", help="Run SOPHIA v6 Track B 8-Seed live replication")
    p_ss.add_argument("args", nargs=argparse.REMAINDER)
    p_ss.set_defaults(func=cmd_sophia_synergeia)

    p_sc = sub.add_parser("sophia-track-c", help="Run SOPHIA v6 Track C (ATLANTIS 10K, ANTIPHRONESIS, ARETE, EXETASIS)")
    p_sc.add_argument("args", nargs=argparse.REMAINDER)
    p_sc.set_defaults(func=cmd_sophia_track_c)

    p_sv = sub.add_parser("sophia-verify", help="Run SOPHIA v6 Verifier & 4-Mutation Meta-Verifier")
    p_sv.set_defaults(func=cmd_sophia_verify)

    p_sau = sub.add_parser("sophia-audit", help="Run SOPHIA v6 External Adversarial Auditor")
    p_sau.set_defaults(func=cmd_sophia_audit)

    p_nf = sub.add_parser("nous-freeze", help="Freeze SOPHIA v6 baseline & preregister NOUS v7")
    p_nf.set_defaults(func=cmd_nous_freeze)

    p_nt = sub.add_parser("nous-themis", help="Run THEMIS 100K typed capability holdout")
    p_nt.set_defaults(func=cmd_nous_themis)

    p_nh = sub.add_parser("nous-hephaestus", help="Compile ZCC NOUS C99 kernels & run parity checks")
    p_nh.set_defaults(func=cmd_nous_hephaestus)

    p_nr = sub.add_parser("nous-run", help="Run NOUS v7 sequential RTX 5070 benchmarks")
    p_nr.add_argument("args", nargs=argparse.REMAINDER)
    p_nr.set_defaults(func=cmd_nous_run)

    p_na = sub.add_parser("nous-api", help="Run EXOUSIA 20-endpoint HTTP server or --self-test")
    p_na.add_argument("args", nargs=argparse.REMAINDER)
    p_na.set_defaults(func=cmd_nous_api)

    p_nsl = sub.add_parser("nous-seal", help="Run AGON & ALETHEIA III sealing")
    p_nsl.add_argument("args", nargs=argparse.REMAINDER)
    p_nsl.set_defaults(func=cmd_nous_seal)

    p_nv = sub.add_parser("nous-verify", help="Run NOUS v7 Release Verifier & Meta-Verifier")
    p_nv.set_defaults(func=cmd_nous_verify)

    p_nau = sub.add_parser("nous-audit", help="Run NOUS v7 External Adversarial Auditor")
    p_nau.set_defaults(func=cmd_nous_audit)

    p_lf = sub.add_parser("logos-freeze", help="Freeze NOUS v7 baseline & preregister LOGOS v8")
    p_lf.set_defaults(func=cmd_logos_freeze)

    p_lt2 = sub.add_parser("logos-themis2", help="Run THEMIS II 1M adversarial gauntlet")
    p_lt2.set_defaults(func=cmd_logos_themis2)

    p_lh2 = sub.add_parser("logos-hephaestus2", help="Compile ZCC LOGOS C99 kernels & verify >=30x")
    p_lh2.set_defaults(func=cmd_logos_hephaestus2)

    p_lr = sub.add_parser("logos-run", help="Run LOGOS v8 sequential RTX 5070 benchmarks")
    p_lr.add_argument("args", nargs=argparse.REMAINDER)
    p_lr.set_defaults(func=cmd_logos_run)

    p_le2 = sub.add_parser("logos-exousia2", help="Run EXOUSIA II 23-endpoint load & backpressure suite")
    p_le2.set_defaults(func=cmd_logos_exousia2)

    p_lsl = sub.add_parser("logos-seal", help="Run LOGOS v8 AGON II & Ed25519 sealing")
    p_lsl.add_argument("args", nargs=argparse.REMAINDER)
    p_lsl.set_defaults(func=cmd_logos_seal)

    p_lv = sub.add_parser("logos-verify", help="Run LOGOS v8 Release Verifier & Meta-Verifier")
    p_lv.set_defaults(func=cmd_logos_verify)

    p_lau = sub.add_parser("logos-audit", help="Run LOGOS v8 External Adversarial Auditor")
    p_lau.set_defaults(func=cmd_logos_audit)

    p_tf = sub.add_parser("teleios-freeze", help="Verify frozen LOGOS v8 & preregister TELEIOS v9")
    p_tf.set_defaults(func=cmd_teleios_freeze)

    p_tw = sub.add_parser("teleios-wasm", help="Build & parity-test TELEIOS v9 ZCC WASM32 + Win64 PE32+ kernels")
    p_tw.set_defaults(func=cmd_teleios_wasm)

    p_tr = sub.add_parser("teleios-run", help="Run TELEIOS v9 sequential RTX 5070 benchmarks")
    p_tr.add_argument("args", nargs=argparse.REMAINDER)
    p_tr.set_defaults(func=cmd_teleios_run)

    p_ta = sub.add_parser("teleios-api", help="Run EXOUSIA III 24-endpoint live ZCC-WASM suite")
    p_ta.set_defaults(func=cmd_teleios_api)

    p_ts = sub.add_parser("teleios-seal", help="Run TELEIOS v9 AGON III & Ed25519 sealing")
    p_ts.add_argument("args", nargs=argparse.REMAINDER)
    p_ts.set_defaults(func=cmd_teleios_seal)

    p_tv = sub.add_parser("teleios-verify", help="Run TELEIOS v9 Release Verifier & Meta-Verifier")
    p_tv.set_defaults(func=cmd_teleios_verify)

    p_tau = sub.add_parser("teleios-audit", help="Run TELEIOS v9 External Adversarial Auditor")
    p_tau.set_defaults(func=cmd_teleios_audit)

    ns = parser.parse_args()
    return int(ns.func(ns))


if __name__ == "__main__":
    raise SystemExit(main())
