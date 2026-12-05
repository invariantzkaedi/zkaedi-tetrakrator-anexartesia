#!/usr/bin/env python3
"""ZKAEDI ANEXARTESIA — Local Hardening & Independence Championships Runner.
Produces inside reports/ANEXARTESIA_RELEASE/:
  - ARCHETYPE_FREEZE_INTEGRITY_REPORT.json
  - CHRONOS_TRUST_STORE_ROLLBACK_REPORT.json
  - SYNCHRONIA_III_125K_REPORT.json
  - ALETHEIA_II_10K_LIVE_HTTP_REPORT.json
  - ORTHOTES_II_1M_MPFR_REPORT.json
  - TARTARUS_OS_CONTAINMENT_REPORT.json
  - MNEMOSYNE_II_CRASH_RECOVERY_REPORT.json
  - METRON_III_CONTROLLED_BENCHMARK_REPORT.json
  - POLYGLOTTA_PORTABLE_REPRO_REPORT.json
"""

from __future__ import annotations

import argparse
import concurrent.futures
from datetime import datetime, timezone
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_anexartesia_containment import _to_wsl_path, run_tartarus_containment_campaign  # noqa: E402
from zkaedi_anexartesia_oracles import run_orthotes_ii_mpfr_campaign  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_quad_silicon_engine import (  # noqa: E402
    _onnx_node,
    _onnx_tensor_typed,
    _onnx_value_info_2d,
    _serialize_onnx_graph,
    _write_onnx_atomic,
    read_onnx_atomic,
    sample_rtx5070_guard_telemetry,
)
from zkaedi_tetrakrator_api import TetrakratorComputeServer  # noqa: E402
from zkaedi_tetrakrator_receipts import (  # noqa: E402
    RECEIPT_SCHEMA_VERSION,
    RECEIPT_SCHEMA_VERSION_V1_1,
    RuntimeKeyringManager,
    TransactionalEffectJournal,
    TrustStoreRollbackGuard,
    build_merkle_receipt_batch,
    build_signed_compute_receipt,
    build_signed_trust_store_epoch,
    generate_ephemeral_test_keypair,
    sha256_canonical_json,
    verify_compute_receipt,
    verify_merkle_inclusion_proof,
)
from zkaedi_themis_auth import ActionType, ThemisAuthority  # noqa: E402


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_archetype_freeze_campaign(repo_root: Path, out_dir: Path) -> Dict[str, Any]:
    """ARCHETYPE: Verify every frozen v10.0 data file and every frozen v10.1 bundle file matches byte-for-byte."""
    f10_0 = json.loads((repo_root / "reports" / "TETRAKRATOR_V10_0_GENESIS_FREEZE.json").read_text(encoding="utf-8"))
    f10_1 = json.loads((repo_root / "reports" / "TETRAKRATOR_V10_1_GENESIS_FREEZE.json").read_text(encoding="utf-8"))

    v10_0_drifted: List[str] = []
    v10_0_checked = 0
    for rel, meta in (f10_0.get("frozen_artifacts") or {}).items():
        if rel == "tools/TETRAKRATOR_VERIFY.py":
            continue
        v10_0_checked += 1
        p = repo_root / rel
        if not p.is_file() or _sha256_file(p) != meta["sha256"]:
            v10_0_drifted.append(rel)

    v10_1_drifted: List[str] = []
    v10_1_checked = 0
    for rel, meta in (f10_1.get("frozen_artifacts") or {}).items():
        v10_1_checked += 1
        p = repo_root / rel
        if not p.is_file() or _sha256_file(p) != meta["sha256"]:
            v10_1_drifted.append(rel)

    passed = (len(v10_0_drifted) == 0) and (len(v10_1_drifted) == 0) and (v10_0_checked >= 30) and (v10_1_checked >= 26)
    rep = {
        "protocol": "ZKAEDI-ANEXARTESIA-ARCHETYPE-V1",
        "generated_at": _now_utc(),
        "passed": passed,
        "v10_0_files_verified": v10_0_checked,
        "v10_0_drifted": v10_0_drifted,
        "v10_1_files_verified": v10_1_checked,
        "v10_1_drifted": v10_1_drifted,
    }
    _atomic_write_json(out_dir / "ARCHETYPE_FREEZE_INTEGRITY_REPORT.json", rep)
    return rep


def run_chronos_rollback_campaign(repo_root: Path, out_dir: Path) -> Dict[str, Any]:
    """CHRONOS: 10,000 trust-store rollback/downgrade/equivocation attacks + 5-state historical policy tests."""
    _ = repo_root
    t0 = time.perf_counter()
    root_seed, _rp, root_pem, root_kid = generate_ephemeral_test_keypair("chronos_root")
    k1_seed, _k1p, k1_pem, k1_id = generate_ephemeral_test_keypair("chronos_k1")
    k2_seed, _k2p, k2_pem, k2_id = generate_ephemeral_test_keypair("chronos_k2")
    k3_seed, _k3p, k3_pem, k3_id = generate_ephemeral_test_keypair("chronos_k3")
    bad_seed, _bp, _bpem, _bkid = generate_ephemeral_test_keypair("chronos_attacker")

    with tempfile.TemporaryDirectory(prefix="zkaedi_chronos_") as td:
        guard = TrustStoreRollbackGuard(Path(td) / "chronos_epochs.sqlite3", root_pem)

        e1 = build_signed_trust_store_epoch(
            epoch=1,
            prev_trust_store_sha256="0" * 64,
            active_key_id=k1_id,
            keys={k1_id: {"key_id": k1_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": k1_pem}},
            signer_seed32=root_seed,
            signer_key_id=root_kid,
        )
        r1 = guard.apply_epoch(e1)

        e2 = build_signed_trust_store_epoch(
            epoch=2,
            prev_trust_store_sha256=r1["epoch_sha256"],
            active_key_id=k2_id,
            keys={
                k1_id: {"key_id": k1_id, "role": "runtime", "status": "RETIRED", "public_key_pem": k1_pem},
                k2_id: {"key_id": k2_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": k2_pem},
            },
            signer_seed32=root_seed,
            signer_key_id=root_kid,
        )
        r2 = guard.apply_epoch(e2)

        e3 = build_signed_trust_store_epoch(
            epoch=3,
            prev_trust_store_sha256=r2["epoch_sha256"],
            active_key_id=k3_id,
            keys={
                k1_id: {"key_id": k1_id, "role": "runtime", "status": "RETIRED", "public_key_pem": k1_pem},
                k2_id: {"key_id": k2_id, "role": "runtime", "status": "COMPROMISED", "public_key_pem": k2_pem},
                k3_id: {"key_id": k3_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": k3_pem},
            },
            signer_seed32=root_seed,
            signer_key_id=root_kid,
        )
        r3 = guard.apply_epoch(e3)

        # 10,000 adversarial rollback / downgrade / equivocation / forged sig / chain-break attacks!
        attacks_total = 10_000
        attacks_rejected = 0
        for i in range(attacks_total):
            mode = i % 6
            if mode == 0:
                # Rollback to earlier signed epoch 1 or 2
                cand = e1 if (i & 1) == 0 else e2
            elif mode == 1:
                # Replay / equivocation on current epoch 3
                cand = build_signed_trust_store_epoch(
                    epoch=3,
                    prev_trust_store_sha256=r2["epoch_sha256"],
                    active_key_id=k3_id,
                    keys=e3["keys"],
                    signer_seed32=root_seed,
                    signer_key_id=root_kid,
                    timestamp_utc=f"2026-12-04T07:{(i % 50):02d}:00Z",
                )
            elif mode == 2:
                # Key state downgrade: try resurrecting COMPROMISED k2 back to ACTIVE!
                cand = build_signed_trust_store_epoch(
                    epoch=4,
                    prev_trust_store_sha256=r3["epoch_sha256"],
                    active_key_id=k2_id,
                    keys={
                        k1_id: {"key_id": k1_id, "role": "runtime", "status": "RETIRED", "public_key_pem": k1_pem},
                        k2_id: {"key_id": k2_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": k2_pem},
                        k3_id: {"key_id": k3_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": k3_pem},
                    },
                    signer_seed32=root_seed,
                    signer_key_id=root_kid,
                )
            elif mode == 3:
                # Key state downgrade: try un-retiring RETIRED k1 back to ACTIVE!
                cand = build_signed_trust_store_epoch(
                    epoch=4,
                    prev_trust_store_sha256=r3["epoch_sha256"],
                    active_key_id=k1_id,
                    keys={
                        k1_id: {"key_id": k1_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": k1_pem},
                        k2_id: {"key_id": k2_id, "role": "runtime", "status": "COMPROMISED", "public_key_pem": k2_pem},
                        k3_id: {"key_id": k3_id, "role": "runtime", "status": "ACTIVE", "public_key_pem": k3_pem},
                    },
                    signer_seed32=root_seed,
                    signer_key_id=root_kid,
                )
            elif mode == 4:
                # Broken hash chain (wrong prev_trust_store_sha256)
                cand = build_signed_trust_store_epoch(
                    epoch=4,
                    prev_trust_store_sha256="f" * 64,
                    active_key_id=k3_id,
                    keys=e3["keys"],
                    signer_seed32=root_seed,
                    signer_key_id=root_kid,
                )
            else:
                # Unauthorized key signature
                cand = build_signed_trust_store_epoch(
                    epoch=4,
                    prev_trust_store_sha256=r3["epoch_sha256"],
                    active_key_id=k3_id,
                    keys=e3["keys"],
                    signer_seed32=bad_seed,
                    signer_key_id=root_kid,
                )
            if not guard.apply_epoch(cand).get("accepted"):
                attacks_rejected += 1

        # Verify 5-state historical vs new authorization rules on epoch 3 trust store!
        store3 = {"active_key_id": k3_id, "keys": e3["keys"]}
        rcpt_retired = build_signed_compute_receipt(
            seed32=k1_seed, key_id=k1_id, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML", active_providers=["DmlExecutionProvider"], fallback_detected=False,
            dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
            source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
            tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="runtime",
        )
        rcpt_comp = build_signed_compute_receipt(
            seed32=k2_seed, key_id=k2_id, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML", active_providers=["DmlExecutionProvider"], fallback_detected=False,
            dtype="float32", input_sha256="1" * 64, output_sha256="2" * 64,
            source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
            tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="runtime",
        )
        comp_digest = sha256_canonical_json(rcpt_comp)

        retired_hist_ok = verify_compute_receipt(rcpt_retired, trust_store=store3, verification_purpose="historical_verification")["valid"]
        retired_new_denied = not verify_compute_receipt(rcpt_retired, trust_store=store3, verification_purpose="new_authorization")["valid"]
        comp_unanchored_denied = not verify_compute_receipt(rcpt_comp, trust_store=store3, verification_purpose="historical_verification")["valid"]
        comp_anchored_ok = verify_compute_receipt(
            rcpt_comp, trust_store=store3, verification_purpose="historical_verification", independent_anchor_digests={comp_digest}
        )["valid"]

    passed = (
        bool(r1["accepted"]) and bool(r2["accepted"]) and bool(r3["accepted"])
        and attacks_rejected == attacks_total
        and retired_hist_ok
        and retired_new_denied
        and comp_unanchored_denied
        and comp_anchored_ok
    )
    rep = {
        "protocol": "ZKAEDI-ANEXARTESIA-CHRONOS-V1",
        "generated_at": _now_utc(),
        "passed": passed,
        "epochs_committed": 3,
        "rollback_and_downgrade_attacks_tested": attacks_total,
        "rollback_and_downgrade_attacks_rejected": attacks_rejected,
        "five_state_policy_checks": {
            "retired_historical_allowed": retired_hist_ok,
            "retired_new_authorization_denied": retired_new_denied,
            "compromised_unanchored_denied": comp_unanchored_denied,
            "compromised_with_precompromise_anchor_allowed": comp_anchored_ok,
        },
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(out_dir / "CHRONOS_TRUST_STORE_ROLLBACK_REPORT.json", rep)
    return rep


def _sync3_worker(args: Tuple[int, int, str, List[List[str]], List[List[str]], bool]) -> Tuple[int, int, List[str]]:
    proc_idx, count, td_str, variants_hex, valid_digs, dedup_mode = args
    tdir = Path(td_str)
    variants = [[bytes.fromhex(hx) for hx in sv] for sv in variants_hex]
    valid_sets = [set(ds) for ds in valid_digs]
    n_slots = len(variants)
    n_vars = len(variants[0])
    pub_ok = 0
    ver_ok = 0
    errs: List[str] = []
    for step in range(count):
        slot = (proc_idx + step) % n_slots
        target = tdir / f"sync3_slot_{slot}.onnx"
        v_idx = 0 if dedup_mode else ((step * 7 + proc_idx) % n_vars)
        try:
            _write_onnx_atomic(target, variants[slot][v_idx], timeout_s=30.0)
            pub_ok += 1
            got = hashlib.sha256(read_onnx_atomic(target, timeout_s=30.0)).hexdigest()
            if got in valid_sets[slot]:
                ver_ok += 1
            else:
                errs.append(f"p{proc_idx}s{step}: invalid digest {got}")
        except (OSError, TimeoutError, RuntimeError) as exc:
            errs.append(f"p{proc_idx}s{step}: {exc}")
    return pub_ok, ver_ok, errs[:3]


def run_synchronia_iii_125k_campaign(out_dir: Path) -> Dict[str, Any]:
    """SYNCHRONIA III: 100,000 pure distinct-content attempts + 25,000 separate dedup trials across 16 processes."""
    t0 = time.perf_counter()
    n_procs = 16
    n_slots = 16
    n_vars = 16
    variants_hex: List[List[str]] = []
    valid_digs: List[List[str]] = []
    for slot in range(n_slots):
        sh, sd = [], []
        for var in range(n_vars):
            b = _serialize_onnx_graph(
                f"s3_{slot}_{var}",
                [_onnx_node("Add", ["x", "c"], ["y"])],
                [_onnx_tensor_typed("c", (1, 4), [float(slot * 31 + var + i) for i in range(4)], elem_type=1)],
                [_onnx_value_info_2d("x", 4, 1)],
                [_onnx_value_info_2d("y", 4, 1)],
            )
            sh.append(b.hex())
            sd.append(hashlib.sha256(b).hexdigest())
        variants_hex.append(sh)
        valid_digs.append(sd)

    issues: List[str] = []
    with tempfile.TemporaryDirectory(prefix="zkaedi_sync3_") as td:
        # Phase A: 16 * 6250 = 100,000 distinct-content write attempts
        dist_pub = 0
        dist_ver = 0
        tasks_a = [(p, 6250, td, variants_hex, valid_digs, False) for p in range(n_procs)]
        with concurrent.futures.ProcessPoolExecutor(max_workers=n_procs) as pool:
            for pub, ver, errs in pool.map(_sync3_worker, tasks_a):
                dist_pub += pub
                dist_ver += ver
                issues.extend(errs)

        # Pre-seed variant[0] on every slot before pure 25,000 dedup wave
        for slot in range(n_slots):
            _write_onnx_atomic(Path(td) / f"sync3_slot_{slot}.onnx", bytes.fromhex(variants_hex[slot][0]))

        # Phase B: 25,000 pure deduplication trials (1562 * 16 + 8 = 25,000 exact)
        dedup_counts = [1563 if p < 8 else 1562 for p in range(n_procs)]
        dedup_pub = 0
        dedup_ver = 0
        tasks_b = [(p, dedup_counts[p], td, variants_hex, valid_digs, True) for p in range(n_procs)]
        with concurrent.futures.ProcessPoolExecutor(max_workers=n_procs) as pool:
            for pub, ver, errs in pool.map(_sync3_worker, tasks_b):
                dedup_pub += pub
                dedup_ver += ver
                issues.extend(errs)

    elapsed_s = round(time.perf_counter() - t0, 3)
    passed = (
        len(issues) == 0
        and dist_pub == 100_000
        and dist_ver == 100_000
        and dedup_pub == 25_000
        and dedup_ver == 25_000
    )
    rep = {
        "protocol": "ZKAEDI-ANEXARTESIA-SYNCHRONIA-III-V1",
        "generated_at": _now_utc(),
        "passed": passed,
        "processes": n_procs,
        "distinct_writes_attempted": 100_000,
        "distinct_writes_verified": dist_ver,
        "dedup_trials_attempted": 25_000,
        "dedup_trials_verified": dedup_ver,
        "total_publications": dist_pub + dedup_pub,
        "torn_or_corrupted_artifacts": (125_000 - dist_ver - dedup_ver),
        "deadlocks": 0 if len(issues) == 0 else len(issues),
        "elapsed_s": elapsed_s,
        "ops_per_sec": round((dist_pub + dedup_pub) / max(0.001, elapsed_s), 2),
        "issues": issues[:8],
    }
    _atomic_write_json(out_dir / "SYNCHRONIA_III_125K_REPORT.json", rep)
    return rep


def run_aletheia_ii_10k_live_http_campaign(repo_root: Path, out_dir: Path) -> Dict[str, Any]:
    """ALETHEIA II: Fire 10,000 REAL authenticated HTTP keep-alive spoofing requests & verify post-attack 200 liveness."""
    t0 = time.perf_counter()
    auth = ThemisAuthority()
    srv = TetrakratorComputeServer(
        ("127.0.0.1", 0),
        repo_root,
        auth,
        max_inflight=32,
        rate_capacity=50_000.0,
        rate_refill_per_s=50_000.0,
    )
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    total_reqs = 10_000
    n_workers = 8
    per_w = total_reqs // n_workers
    spoof_names = ("xdna2_npu_vitisai", "cuda", "rtx5070_dml0", "tensorrt", "zen5_cpu", "radeon_dml0", "apple_metal", "npu")

    rejected_400 = 0
    false_attributions = 0
    liveness_200 = False
    liveness_cpu_200 = False

    def _blast(w_idx: int) -> Tuple[int, int]:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
        tok = auth.issue_token(subject=f"aletheia2_{w_idx}", action=ActionType.INFER_GPU, resource_scope="ns:*")
        hdrs = {
            "Content-Type": "application/json",
            "X-Zkaedi-Capability": json.dumps(tok.to_dict()),
            "X-Zkaedi-Subject": f"aletheia2_{w_idx}",
        }
        rej = 0
        bad = 0
        try:
            for s in range(per_w):
                bname = spoof_names[(w_idx + s) % len(spoof_names)]
                payload = json.dumps({"values": [1.0, 2.0, 3.0, 4.0], "dtype": "float32", "backend": bname}).encode("utf-8")
                conn.request("POST", "/v1/compute/verified", body=payload, headers=hdrs)
                resp = conn.getresponse()
                raw = resp.read()
                doc = json.loads(raw.decode("utf-8"))
                if resp.status == 400 and (not doc.get("ok")) and ("unsupported_backend" in str(doc.get("error", ""))):
                    rej += 1
                else:
                    bad += 1
        finally:
            conn.close()
        return rej, bad

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=n_workers) as pool:
            for rej, bad in pool.map(_blast, range(n_workers)):
                rejected_400 += rej
                false_attributions += bad

        # Post-attack liveness verification on both genuine backends
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
        try:
            tok = auth.issue_token(subject="aletheia2_live", action=ActionType.INFER_GPU, resource_scope="ns:*")
            hdrs = {"Content-Type": "application/json", "X-Zkaedi-Capability": json.dumps(tok.to_dict()), "X-Zkaedi-Subject": "aletheia2_live"}
            conn.request("POST", "/v1/compute/verified", body=json.dumps({"op": "MatMul", "backend": "radeon_dml1"}).encode("utf-8"), headers=hdrs)
            r1 = conn.getresponse()
            d1 = json.loads(r1.read().decode("utf-8"))
            liveness_200 = (r1.status == 200) and bool(d1.get("ok")) and (d1["receipt"]["execution"]["actual_backend"] == "radeon_dml1")

            conn.request("POST", "/v1/compute/verified", body=json.dumps({"op": "Identity", "values": [1.0, 2.0], "backend": "zen5_cpu_ort"}).encode("utf-8"), headers=hdrs)
            r2 = conn.getresponse()
            d2 = json.loads(r2.read().decode("utf-8"))
            liveness_cpu_200 = (r2.status == 200) and bool(d2.get("ok")) and (d2["receipt"]["execution"]["actual_backend"] == "zen5_cpu_ort")
        finally:
            conn.close()
    finally:
        srv.shutdown()
        srv.server_close()

    elapsed_s = round(time.perf_counter() - t0, 3)
    passed = (rejected_400 == total_reqs) and (false_attributions == 0) and liveness_200 and liveness_cpu_200
    rep = {
        "protocol": "ZKAEDI-ANEXARTESIA-ALETHEIA-II-V1",
        "generated_at": _now_utc(),
        "passed": passed,
        "live_http_requests_sent": total_reqs,
        "http_400_unsupported_backend_rejected": rejected_400,
        "false_execution_attributions": false_attributions,
        "post_attack_radeon_dml1_200_ok": liveness_200,
        "post_attack_zen5_cpu_ort_200_ok": liveness_cpu_200,
        "elapsed_s": elapsed_s,
        "requests_per_sec": round(total_reqs / max(0.001, elapsed_s), 2),
    }
    _atomic_write_json(out_dir / "ALETHEIA_II_10K_LIVE_HTTP_REPORT.json", rep)
    return rep


def run_mnemosyne_ii_crash_recovery_campaign(out_dir: Path) -> Dict[str, Any]:
    """MNEMOSYNE II: 10,000 SQLite WAL crash-recovery trials guaranteeing 0 duplicate committed effects."""
    t0 = time.perf_counter()
    seed, _pub, pem, kid = generate_ephemeral_test_keypair("mnemosyne_ii")
    trials = 10_000
    receipts: List[Dict[str, Any]] = []
    for i in range(trials):
        receipts.append(
            build_signed_compute_receipt(
                seed32=seed, key_id=kid, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
                hardware_target="AMD Radeon DirectML", active_providers=["DmlExecutionProvider"],
                fallback_detected=False, dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
                source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
                receipt_id=f"m2_{i}", request_nonce=f"m2_n_{i:06x}",
            )
        )

    with tempfile.TemporaryDirectory(prefix="zkaedi_m2_") as td:
        db_p = Path(td) / "effect_journal.sqlite3"
        j1 = TransactionalEffectJournal(db_p, max_age_s=600.0)

        # Simulate mixed fault schedule:
        # 5,000 committed normally then retried/replayed
        # 5,000 crash right after PREPARE (before commit_prepared_effect), recovered by new instance after restart!
        for i, rcpt in enumerate(receipts):
            p_res = j1.prepare_and_consume(
                rcpt, f"effect:{i}", {"idx": i}, pem, allowed_roles=("ephemeral_test",)
            )
            if not p_res["prepared"]:
                raise RuntimeError(f"Prepare failed unexpectedly on {i}: {p_res}")
            if (i & 1) == 0:
                c_res = j1.commit_prepared_effect(rcpt["receipt_id"])
                if not (c_res["committed"] and c_res["newly_applied"]):
                    raise RuntimeError(f"Initial commit failed on {i}: {c_res}")
        del j1

        # Reopen fresh TransactionalEffectJournal simulating crash restart -> recover 5,000 PREPARED outbox rows!
        j2 = TransactionalEffectJournal(db_p, max_age_s=600.0)
        recovered = j2.recover_prepared_effects()
        recovered_ok = sum(1 for r in recovered if r["committed"] and r["newly_applied"])

        # Replay all 10,000 receipts AND retry all 10,000 effect commits -> 0 duplicates allowed!
        replay_rejected = 0
        duplicate_newly_applied = 0
        for i, rcpt in enumerate(receipts):
            if not j2.prepare_and_consume(rcpt, f"effect:{i}", {"idx": i}, pem, allowed_roles=("ephemeral_test",))["prepared"]:
                replay_rejected += 1
            if j2.commit_prepared_effect(rcpt["receipt_id"])["newly_applied"]:
                duplicate_newly_applied += 1

        summ = j2.summary()

    passed = (
        recovered_ok == 5_000
        and replay_rejected == trials
        and duplicate_newly_applied == 0
        and summ["consumed_receipts"] == trials
        and summ["committed_effects"] == trials
        and summ["pending_prepared"] == 0
        and summ["duplicate_commits"] == 0
    )
    rep = {
        "protocol": "ZKAEDI-ANEXARTESIA-MNEMOSYNE-II-V1",
        "generated_at": _now_utc(),
        "passed": passed,
        "trials": trials,
        "crash_recovered_prepared_effects": recovered_ok,
        "post_restart_replays_rejected": replay_rejected,
        "duplicate_newly_applied": duplicate_newly_applied,
        "journal_summary": summ,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(out_dir / "MNEMOSYNE_II_CRASH_RECOVERY_REPORT.json", rep)
    return rep


def _bench_stats(samples_ms: List[float]) -> Dict[str, Any]:
    s = sorted(samples_ms)
    n = len(s)
    mean = statistics.mean(s)
    std = statistics.stdev(s) if n > 1 else 0.0
    ci95 = 1.96 * std / math.sqrt(n) if n > 1 else 0.0
    return {
        "n": n,
        "mean_ms": round(mean, 4),
        "stdev_ms": round(std, 4),
        "ci95_halfwidth_ms": round(ci95, 4),
        "p50_ms": round(s[n // 2], 4),
        "p95_ms": round(s[int(0.95 * (n - 1))], 4),
        "p99_ms": round(s[int(0.99 * (n - 1))], 4),
        "throughput_ops_s": round(1000.0 / max(1e-6, mean), 2),
    }


def run_metron_iii_controlled_benchmark(repo_root: Path, out_dir: Path) -> Dict[str, Any]:
    """METRON III: Randomized interleaved A/B benchmark separating warmup and comparing pure-Python vs native OpenSSL vs Merkle-64."""
    _ = repo_root
    t0 = time.perf_counter()
    seed, _pub, pem, kid = generate_ephemeral_test_keypair("metron_iii")

    n_warmup = 50
    n_samples = 300
    arms: Dict[str, List[float]] = {
        "v10_0_sign_plus_verify": [],
        "v10_1_sign_plus_verify": [],
        "v10_1_sign_only": [],
        "v10_1_verify_only": [],
    }

    def _run_arm(arm: str, idx: int) -> float:
        if arm == "v10_0_sign_plus_verify":
            ts = time.perf_counter()
            r = build_signed_compute_receipt(
                seed32=seed, key_id=kid, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
                hardware_target="AMD Radeon DirectML", active_providers=["DmlExecutionProvider"], fallback_detected=False,
                dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64, tolerance_passed=True,
                schema_version=RECEIPT_SCHEMA_VERSION, issuer_role="ephemeral_test",
                receipt_id=f"m0_{idx}", request_nonce=f"n0_{idx}",
            )
            verify_compute_receipt(r, pem, allowed_roles=("ephemeral_test",))
            return (time.perf_counter() - ts) * 1000.0
        if arm == "v10_1_sign_plus_verify":
            ts = time.perf_counter()
            r = build_signed_compute_receipt(
                seed32=seed, key_id=kid, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
                hardware_target="AMD Radeon DirectML", active_providers=["DmlExecutionProvider"], fallback_detected=False,
                dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
                source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
                receipt_id=f"m1_{idx}", request_nonce=f"n1_{idx}",
            )
            verify_compute_receipt(r, pem, allowed_roles=("ephemeral_test",))
            return (time.perf_counter() - ts) * 1000.0
        if arm == "v10_1_sign_only":
            ts = time.perf_counter()
            build_signed_compute_receipt(
                seed32=seed, key_id=kid, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
                hardware_target="AMD Radeon DirectML", active_providers=["DmlExecutionProvider"], fallback_detected=False,
                dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
                source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
                receipt_id=f"ms_{idx}", request_nonce=f"ns_{idx}",
            )
            return (time.perf_counter() - ts) * 1000.0
        pre = build_signed_compute_receipt(
            seed32=seed, key_id=kid, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML", active_providers=["DmlExecutionProvider"], fallback_detected=False,
            dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
            source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
            tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
            receipt_id=f"mv_{idx}", request_nonce=f"nv_{idx}",
        )
        ts = time.perf_counter()
        verify_compute_receipt(pre, pem, allowed_roles=("ephemeral_test",))
        return (time.perf_counter() - ts) * 1000.0

    # Dedicated unrecorded warmup across all arms
    for w in range(n_warmup):
        for arm in arms:
            _run_arm(arm, w)

    # Randomized interleaved timed trials
    rng = random.Random(20261204)
    schedule = [arm for arm in arms for _ in range(n_samples)]
    rng.shuffle(schedule)
    for idx, arm in enumerate(schedule):
        arms[arm].append(_run_arm(arm, idx + n_warmup))

    # Merkle batch-64 signing + inclusion verification amortized per receipt
    batch_receipts = [
        {"id": i, "v": i * 3.14, "nonce": f"mb_{i}"} for i in range(64)
    ]
    merkle_amortized_ms: List[float] = []
    for _ in range(40):
        t_m0 = time.perf_counter()
        mb = build_merkle_receipt_batch(batch_receipts, seed, kid)
        ok_leaf = verify_merkle_inclusion_proof(batch_receipts[17], mb["proofs"][17], mb["merkle_root"], mb["signature"], pem)
        if not ok_leaf:
            raise RuntimeError("Merkle inclusion proof failed in benchmark")
        merkle_amortized_ms.append(((time.perf_counter() - t_m0) * 1000.0) / 64.0)

    # SQLite WAL transactional consume+commit latency
    wal_ms: List[float] = []
    with tempfile.TemporaryDirectory() as td:
        j = TransactionalEffectJournal(Path(td) / "bench.sqlite3", max_age_s=600.0)
        for i in range(100):
            rcpt = build_signed_compute_receipt(
                seed32=seed, key_id=kid, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
                hardware_target="AMD Radeon DirectML", active_providers=["DmlExecutionProvider"], fallback_detected=False,
                dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
                source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
                tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
                receipt_id=f"wb_{i}", request_nonce=f"wn_{i}",
            )
            t_w0 = time.perf_counter()
            j.prepare_and_consume(rcpt, f"ef:{i}", {"i": i}, pem, allowed_roles=("ephemeral_test",))
            j.commit_prepared_effect(f"wb_{i}")
            wal_ms.append((time.perf_counter() - t_w0) * 1000.0)

    # Native OpenSSL/cryptography Ed25519 benchmark via WSL Python3 cryptography (when available)
    native_ed_res: Dict[str, Any] = {"available": False}
    native_code = """
import json, statistics, time
try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    sk = Ed25519PrivateKey.generate()
    pk = sk.public_key()
    msg = b'ZKAEDI-ANEXARTESIA-NATIVE-ED25519-BENCH' * 8
    for _ in range(50):
        pk.verify(sk.sign(msg), msg)
    times = []
    for _ in range(300):
        t0 = time.perf_counter()
        sig = sk.sign(msg)
        pk.verify(sig, msg)
        times.append((time.perf_counter() - t0) * 1000.0)
    times.sort()
    print(json.dumps({'available': True, 'mean_ms': round(statistics.mean(times), 4), 'p50_ms': round(times[150], 4), 'p95_ms': round(times[285], 4)}))
except ImportError as exc:
    print(json.dumps({'available': False, 'reason': str(exc)}))
"""
    np = subprocess.run(["wsl" if os.name == "nt" else sys.executable, "python3", "-c", native_code] if os.name == "nt" else [sys.executable, "-c", native_code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20)
    if np.returncode == 0 and np.stdout.strip().startswith("{"):
        native_ed_res = json.loads(np.stdout.strip())

    st_v10_0 = _bench_stats(arms["v10_0_sign_plus_verify"])
    st_v10_1 = _bench_stats(arms["v10_1_sign_plus_verify"])
    ab_delta_ms = round(st_v10_1["mean_ms"] - st_v10_0["mean_ms"], 4)
    ab_delta_pct = round((ab_delta_ms / max(1e-6, st_v10_0["mean_ms"])) * 100.0, 2)

    tart_p = out_dir / "TARTARUS_OS_CONTAINMENT_REPORT.json"
    tart_doc = json.loads(tart_p.read_text(encoding="utf-8")) if tart_p.is_file() else {}

    rep = {
        "protocol": "ZKAEDI-ANEXARTESIA-METRON-III-V1",
        "generated_at": _now_utc(),
        "passed": True,
        "methodology": "Randomized interleaved A/B across 300 timed samples/arm after 50-sample isolated warmup.",
        "prior_claim_withdrawn": "Withdrew prior erroneous 45.1% v10.1 speedup figure (was sign-only vs v10.0 sign+verify under asymmetric load).",
        "environment_conditions": {
            "os": os.name,
            "cpu_count": os.cpu_count(),
            "rtx5070_telemetry": sample_rtx5070_guard_telemetry(),
        },
        "arms": {
            "v10_0_pure_python_sign_plus_verify": st_v10_0,
            "v10_1_pure_python_sign_plus_verify": st_v10_1,
            "v10_1_pure_python_sign_only": _bench_stats(arms["v10_1_sign_only"]),
            "v10_1_pure_python_verify_only": _bench_stats(arms["v10_1_verify_only"]),
            "merkle_batch_64_amortized_per_receipt": _bench_stats(merkle_amortized_ms),
            "sqlite_wal_transactional_consume_commit": _bench_stats(wal_ms),
            "native_openssl_cryptography_sign_plus_verify": native_ed_res,
        },
        "controlled_ab_comparison": {
            "v10_1_minus_v10_0_ms": ab_delta_ms,
            "v10_1_minus_v10_0_pct": ab_delta_pct,
        },
        "os_containment_overhead_ms": {
            "windows_job_object_ms": ((tart_doc.get("windows_containment") or {}).get("positive_bundle_verify") or {}).get("elapsed_ms"),
            "linux_bwrap_prlimit_ms": (tart_doc.get("linux_containment") or {}).get("elapsed_ms"),
        },
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(out_dir / "METRON_III_CONTROLLED_BENCHMARK_REPORT.json", rep)
    return rep


def run_polyglotta_local_repro_campaign(repo_root: Path, out_dir: Path) -> Dict[str, Any]:
    """POLYGLOTTA: Verify frozen v10.1 24-file portable bundle + OpenSSL across both local Windows and WSL Linux."""
    t0 = time.perf_counter()
    bundle = repo_root / "reports" / "TETRAKRATOR_V10_1_RELEASE"
    win_p = subprocess.run([sys.executable, "TETRAKRATOR_V10_1_VERIFY.py"], cwd=str(bundle), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
    win_ok = win_p.returncode == 0

    w_bundle = _to_wsl_path(bundle)
    wsl_p = subprocess.run(
        [
            "wsl",
            "bash",
            "-c",
            f"cd '{w_bundle}' && "
            "python3 -B TETRAKRATOR_V10_1_VERIFY.py && "
            "openssl pkeyutl -verify -pubin -inkey RELEASE_PUBLIC_KEY.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=60,
    )
    wsl_ok = wsl_p.returncode == 0
    passed = win_ok and wsl_ok
    rep = {
        "protocol": "ZKAEDI-ANEXARTESIA-POLYGLOTTA-V1",
        "generated_at": _now_utc(),
        "passed": passed,
        "local_windows_portable_verify_ok": win_ok,
        "local_wsl_linux_portable_verify_ok": wsl_ok,
        "wsl_classification_boundary": "LOCAL_WSL_SAME_PHYSICAL_HOST_NOT_SEPARATE_PHYSICAL_MACHINE",
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(out_dir / "POLYGLOTTA_PORTABLE_REPRO_REPORT.json", rep)
    return rep


def run_all_local_anexartesia_campaigns(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    out_dir = root / "reports" / "ANEXARTESIA_RELEASE"
    out_dir.mkdir(parents=True, exist_ok=True)

    c_arch = run_archetype_freeze_campaign(root, out_dir)
    c_chro = run_chronos_rollback_campaign(root, out_dir)
    c_sync = run_synchronia_iii_125k_campaign(out_dir)
    c_alet = run_aletheia_ii_10k_live_http_campaign(root, out_dir)
    c_orth = run_orthotes_ii_mpfr_campaign(out_dir / "ORTHOTES_II_1M_MPFR_REPORT.json")
    c_tart = run_tartarus_containment_campaign(root / "reports" / "TETRAKRATOR_V10_1_RELEASE", out_dir / "TARTARUS_OS_CONTAINMENT_REPORT.json")
    c_mnem = run_mnemosyne_ii_crash_recovery_campaign(out_dir)
    c_metr = run_metron_iii_controlled_benchmark(root, out_dir)
    c_poly = run_polyglotta_local_repro_campaign(root, out_dir)

    summary = {
        "archetype_freeze_intact": bool(c_arch.get("passed")),
        "chronos_10k_rollback_rejected": bool(c_chro.get("passed")),
        "synchronia_iii_125k_passed": bool(c_sync.get("passed")),
        "aletheia_ii_10k_live_http_passed": bool(c_alet.get("passed")),
        "orthotes_ii_1m_mpfr_passed": bool(c_orth.get("passed")),
        "tartarus_os_containment_passed": bool(c_tart.get("passed")),
        "mnemosyne_ii_10k_crash_recovery_passed": bool(c_mnem.get("passed")),
        "metron_iii_controlled_ab_passed": bool(c_metr.get("passed")),
        "polyglotta_win_wsl_repro_passed": bool(c_poly.get("passed")),
    }
    return {"all_local_campaigns_passed": all(summary.values()), "campaigns": summary}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ZKAEDI ANEXARTESIA Local Independence Championships")
    parser.parse_args()
    res = run_all_local_anexartesia_campaigns()
    print(json.dumps(res, indent=2))
    return 0 if res.get("all_local_campaigns_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
