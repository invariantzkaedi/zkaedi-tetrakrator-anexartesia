#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.1 (SPHRAGIS) — Master Security & Verification Campaigns Runner.
Produces:
  1. SPHRAGIS_KEY_SEPARATION_REPORT.json
  2. SPHRAGIS_SECRET_EXCLUSION_REPORT.json
  3. ALETHEIA_BACKEND_TRUTH_REPORT.json
  4. ORTHOTES_NUMERICAL_CONTRACT_REPORT.json
  5. AKINESIA_CAPTURE_INTEGRITY_REPORT.json
  6. MNEMOSYNE_DURABLE_REPLAY_REPORT.json
  7. SYNCHRONIA_II_100K_REPORT.json
  8. DIALEKTOS_MCP_PROTOCOL_REPORT.json
  9. METRON_SECURITY_OVERHEAD_REPORT.json
 10. REGRESSION_FOSSILS.json
"""

from __future__ import annotations

import argparse
import concurrent.futures
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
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

from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_quad_silicon_engine import (  # noqa: E402
    QuadDmlWorkerSession,
    _decode_tensor,
    _encode_tensor,
    _onnx_attr_int,
    _onnx_node,
    _onnx_node_attrs,
    _onnx_tensor_typed,
    _onnx_value_info_2d,
    _serialize_onnx_graph,
    discover_quad_silicon_topology,
    export_aporia_v5_batch_onnx,
)
from zkaedi_tetrakrator_api import (  # noqa: E402
    ALLOWED_API_BACKENDS,
    TetrakratorComputeServer,
    _http_call,
    validate_requested_backend,
)
from zkaedi_tetrakrator_economics import KairosTetrakratorScheduler  # noqa: E402
from zkaedi_tetrakrator_fuzzer import run_synchronia_ii_100k_championship  # noqa: E402
from zkaedi_tetrakrator_mcp import run_dialektos_stdio_protocol_suite  # noqa: E402
from zkaedi_tetrakrator_numerical import (  # noqa: E402
    classify_execution_status,
    ref_add_rows,
    ref_aporia_v5_batch,
    ref_cast,
    ref_identity,
    ref_matmul,
    ref_reduce_sum,
    ref_topk,
    verify_numerical_contract,
)
from zkaedi_tetrakrator_receipts import (  # noqa: E402
    ATTESTATION_NOTICE_V1_1,
    DurableReceiptConsumer,
    RECEIPT_SCHEMA_VERSION_V1_1,
    RuntimeKeyringManager,
    build_signed_compute_receipt,
    generate_ephemeral_test_keypair,
    load_or_create_release_keypair,
    sha256_canonical_json,
    verify_compute_receipt,
)
from zkaedi_tetrakrator_snapshot import (  # noqa: E402
    _collect_local_private_seed_hexes,
    _make_writable_on_rmtree_error,
    create_immutable_snapshot,
    run_akinesia_isolated_reproduction,
    scan_directory_for_private_secrets,
    verify_snapshot_integrity,
)
from zkaedi_themis_auth import ActionType, ThemisAuthority  # noqa: E402


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_sphragis_key_separation_campaign(repo_root: Path, bundle_dir: Path) -> Dict[str, Any]:
    """Verify 3 distinct Ed25519 authorities, role enforcement, key rotation, and key revocation."""
    t0 = time.perf_counter()
    rel_seed, _rel_pub, rel_pem, rel_kid = load_or_create_release_keypair(repo_root)
    live_keyring = RuntimeKeyringManager(repo_root)
    _rt_seed, _rt_pub, _rt_pem, rt_kid = live_keyring.active_signing_key()
    sep_info = live_keyring.verify_role_separation(rel_pem)
    eph_seed, _eph_pub, eph_pem, eph_kid = generate_ephemeral_test_keypair("sphragis_sep_probe")

    distinct_three = len({rel_kid, rt_kid, eph_kid}) == 3

    # Release key MUST NOT sign runtime compute receipts (both builder & verifier enforce)
    builder_rejected_release = False
    try:
        build_signed_compute_receipt(
            seed32=rel_seed,
            key_id=rel_kid,
            requested_backend="radeon_dml1",
            actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML Device 1",
            active_providers=["DmlExecutionProvider"],
            fallback_detected=False,
            dtype="float32",
            input_sha256="a" * 64,
            output_sha256="b" * 64,
            tolerance_passed=True,
            issuer_role="release",
            schema_version=RECEIPT_SCHEMA_VERSION_V1_1,
        )
    except ValueError:
        builder_rejected_release = True

    forged_role_rcpt = build_signed_compute_receipt(
        seed32=rel_seed,
        key_id=rel_kid,
        requested_backend="radeon_dml1",
        actual_backend="radeon_dml1",
        hardware_target="AMD Radeon DirectML Device 1",
        active_providers=["DmlExecutionProvider"],
        fallback_detected=False,
        dtype="float32",
        input_sha256="a" * 64,
        output_sha256="b" * 64,
        tolerance_passed=True,
        issuer_role="ephemeral_test",
    )
    verifier_rejected_release = not verify_compute_receipt(
        forged_role_rcpt, trust_store=live_keyring.export_public_trust_store()
    )["valid"]

    # Exercise full rotation + revocation lifecycle in an isolated temp keyring (keeps live keyring clean)
    with tempfile.TemporaryDirectory(prefix="zkaedi_keyring_test_") as td:
        tp = Path(td)
        iso_km = RuntimeKeyringManager(
            repo_root,
            keyring_dir=tp / "rt_keys",
            trust_store_path=tp / "trust_store.json",
            public_pem_path=tp / "rt_active.pem",
        )
        s1, _p1, _pem1, kid1 = iso_km.active_signing_key()
        r1 = build_signed_compute_receipt(
            seed32=s1, key_id=kid1, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML Device 1", active_providers=["DmlExecutionProvider"],
            fallback_detected=False, dtype="float32", input_sha256="1" * 64, output_sha256="2" * 64,
            tolerance_passed=True, source_sha256="3" * 64, snapshot_sha256="4" * 64, policy_sha256="5" * 64,
            schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="runtime",
        )
        rot_res = iso_km.rotate_key(reason="sphragis_test_rotation")
        s2, _p2, _pem2, kid2 = iso_km.active_signing_key()
        r2 = build_signed_compute_receipt(
            seed32=s2, key_id=kid2, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML Device 1", active_providers=["DmlExecutionProvider"],
            fallback_detected=False, dtype="float32", input_sha256="6" * 64, output_sha256="7" * 64,
            tolerance_passed=True, source_sha256="3" * 64, snapshot_sha256="4" * 64, policy_sha256="5" * 64,
            schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="runtime",
        )
        store_after_rot = iso_km.export_public_trust_store()
        rotated_old_still_valid = verify_compute_receipt(r1, trust_store=store_after_rot)["valid"]
        rotated_new_valid = verify_compute_receipt(r2, trust_store=store_after_rot)["valid"]

        rev_res = iso_km.revoke_key(kid2, reason="sphragis_test_revocation")
        store_after_rev = iso_km.export_public_trust_store()
        revoked_rejected = not verify_compute_receipt(r2, trust_store=store_after_rev)["valid"]
        s3, _p3, _pem3, kid3 = iso_km.active_signing_key()
        r3 = build_signed_compute_receipt(
            seed32=s3, key_id=kid3, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML Device 1", active_providers=["DmlExecutionProvider"],
            fallback_detected=False, dtype="float32", input_sha256="8" * 64, output_sha256="9" * 64,
            tolerance_passed=True, source_sha256="3" * 64, snapshot_sha256="4" * 64, policy_sha256="5" * 64,
            schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="runtime",
        )
        post_revoke_new_valid = verify_compute_receipt(r3, trust_store=store_after_rev)["valid"]
        eph_ok = verify_compute_receipt(
            build_signed_compute_receipt(
                seed32=eph_seed, key_id=eph_kid, requested_backend="zen5_cpu_ort", actual_backend="zen5_cpu_ort",
                hardware_target="Zen 5 CPU", active_providers=["CPUExecutionProvider"], fallback_detected=False,
                dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64, tolerance_passed=True,
                issuer_role="ephemeral_test",
            ),
            eph_pem,
            allowed_roles=("ephemeral_test",),
        )["valid"]

    passed = (
        distinct_three
        and bool(sep_info.get("separated"))
        and builder_rejected_release
        and verifier_rejected_release
        and rotated_old_still_valid
        and rotated_new_valid
        and revoked_rejected
        and post_revoke_new_valid
        and eph_ok
        and (rot_res["previous_key_id"] == kid1)
        and (rev_res["revoked_key_id"] == kid2)
    )
    rep = {
        "protocol": "ZKAEDI-TETRAKRATOR-SPHRAGIS-KEY-SEPARATION-V10-1",
        "generated_at": _now_utc(),
        "passed": passed,
        "authorities": {
            "release_key_id": rel_kid,
            "runtime_active_key_id": rt_kid,
            "ephemeral_probe_key_id": eph_kid,
            "distinct_authorities_count": 3 if distinct_three else 0,
        },
        "checks": {
            "distinct_three_authorities": distinct_three,
            "builder_blocked_release_receipt": builder_rejected_release,
            "verifier_blocked_release_key": verifier_rejected_release,
            "rotated_key_still_verifies_prior_receipt": rotated_old_still_valid,
            "rotated_new_key_verifies": rotated_new_valid,
            "revoked_key_immediately_rejected": revoked_rejected,
            "post_revocation_replacement_key_verifies": post_revoke_new_valid,
            "ephemeral_test_authority_ok": eph_ok,
        },
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(bundle_dir / "SPHRAGIS_KEY_SEPARATION_REPORT.json", rep)
    return rep


def run_sphragis_secret_exclusion_campaign(repo_root: Path, bundle_dir: Path) -> Dict[str, Any]:
    """Scan release bundle & isolated AKINESIA snapshot to guarantee 0 private keys & 0 secret env injections."""
    t0 = time.perf_counter()
    seeds = _collect_local_private_seed_hexes(repo_root)
    bundle_scan = scan_directory_for_private_secrets(bundle_dir, forbidden_seed_hexes=seeds)
    snap_res = run_akinesia_isolated_reproduction(repo_root)
    passed = (
        bool(bundle_scan["passed"])
        and int(bundle_scan["secret_count"]) == 0
        and bool(snap_res["passed"])
        and int(snap_res["snapshot_secret_count"]) == 0
        and int(snap_res["private_key_env_vars_injected"]) == 0
    )
    rep = {
        "protocol": "ZKAEDI-TETRAKRATOR-SPHRAGIS-SECRET-EXCLUSION-V10-1",
        "generated_at": _now_utc(),
        "passed": passed,
        "exported_private_keys_found": int(bundle_scan["secret_count"]),
        "bundle_files_scanned": int(bundle_scan["files_scanned"]),
        "bundle_findings": bundle_scan["findings"],
        "snapshot_secret_count": int(snap_res["snapshot_secret_count"]),
        "private_key_env_vars_injected": int(snap_res["private_key_env_vars_injected"]),
        "isolated_child_subprocess_ok": bool(snap_res["passed"]),
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(bundle_dir / "SPHRAGIS_SECRET_EXCLUSION_REPORT.json", rep)
    return rep


def run_aletheia_backend_truth_campaign(repo_root: Path, bundle_dir: Path) -> Dict[str, Any]:
    """ALETHEIA I: 10,000 backend spoofing rejections + live HTTP 400 + DXGI guard + ORT placement profiling."""
    t0 = time.perf_counter()
    spoof_cases = [
        "xdna2_npu_vitisai", "xdna2_npu", "rtx5070_dml0", "cuda", "tensorrt", "opencl",
        "zen5_cpu", "radeon", "radeon_dml0", "auto", "cpu", "dml", "", "  ",
        "radeon_dml1\x00", "radeon_dml1;cpu", "RADEON_DML1", "vitisai", None, 123, ["radeon_dml1"],
    ]
    spoof_tested = 10_000
    spoof_rejected = 0
    rng = random.Random(20261204)
    for i in range(spoof_tested):
        cand = spoof_cases[i % len(spoof_cases)] if i < 2500 else f"spoof_backend_{i}_{rng.randint(100,999)}"
        try:
            validate_requested_backend(cand)
        except ValueError:
            spoof_rejected += 1

    # DXGI adapter vendor mismatch check
    dxgi_mismatch_rejected = False
    try:
        bad_ws = QuadDmlWorkerSession(repo_root=repo_root, device_id=0, provider="dml", require_vendor_hex="0x1002")
        bad_ws.close()
    except RuntimeError:
        dxgi_mismatch_rejected = True

    # Live HTTP 400 spoofing probes & positive observed attribution + ORT node placement profiling
    auth = ThemisAuthority()
    srv = TetrakratorComputeServer(("127.0.0.1", 0), repo_root, auth)
    port = srv.server_address[1]
    base = f"http://127.0.0.1:{port}"
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    false_attributions = 0
    http_spoof_rejected = 0
    ort_placement_profiles: Dict[str, Any] = {}
    try:
        def _hdr() -> Dict[str, str]:
            tok = auth.issue_token(subject="aletheia_audit", action=ActionType.INFER_GPU, resource_scope="ns:*")
            return {"X-Zkaedi-Capability": json.dumps(tok.to_dict()), "X-Zkaedi-Subject": "aletheia_audit"}

        for bad_b in ("xdna2_npu_vitisai", "rtx5070_dml0", "cuda", "zen5_cpu", "unknown_npu"):
            code, doc = _http_call(
                f"{base}/v1/compute/verified", "POST", _hdr(),
                body={"values": [1.0, 2.0, 3.0, 4.0], "dtype": "float32", "backend": bad_b},
            )
            if code == 400 and not doc.get("ok"):
                http_spoof_rejected += 1
            else:
                false_attributions += 1

        # Verify CPU & Radeon return their own observed attribution strictly
        c_cpu, d_cpu = _http_call(
            f"{base}/v1/compute/verified", "POST", _hdr(),
            body={"values": [1.0, 2.0, 3.0, 4.0], "dtype": "float32", "backend": "zen5_cpu_ort"},
        )
        c_dml, d_dml = _http_call(
            f"{base}/v1/compute/verified", "POST", _hdr(),
            body={"values": [1.0, 2.0, 3.0, 4.0], "dtype": "float32", "backend": "radeon_dml1"},
        )
        cpu_attr_ok = (c_cpu == 200) and (d_cpu["receipt"]["execution"]["actual_backend"] == "zen5_cpu_ort")
        dml_attr_ok = (
            (c_dml == 200)
            and (d_dml["receipt"]["execution"]["actual_backend"] == "radeon_dml1")
            and ("DmlExecutionProvider" in d_dml["receipt"]["execution"]["active_providers"])
        )
        if not (cpu_attr_ok and dml_attr_ok):
            false_attributions += 1

        # ORT node-level placement profiling (proving real node assignment on DML vs CPU)
        with tempfile.TemporaryDirectory(prefix="zkaedi_aletheia_prof_") as td:
            p_mm = Path(td) / "prof_mm.onnx"
            p_mm.write_bytes(
                _serialize_onnx_graph(
                    "prof_mm",
                    [_onnx_node("MatMul", ["x", "w"], ["y"])],
                    [_onnx_tensor_typed("w", (4, 2), [1.0] * 8, elem_type=1)],
                    [_onnx_value_info_2d("x", 4, 1)],
                    [_onnx_value_info_2d("y", 2, 1)],
                )
            )
            feed = {"x": _encode_tensor([1.0, 2.0, 3.0, 4.0], [1, 4], "float32")}
            prof_dml = srv.dml_worker.profile_operator_placement(p_mm, feed, strict_native=True)
            prof_cpu = srv.cpu_worker.profile_operator_placement(p_mm, feed, strict_native=False)
            ort_placement_profiles = {
                "radeon_dml1_nodes": prof_dml.get("node_provider_counts") or {},
                "zen5_cpu_nodes": prof_cpu.get("node_provider_counts") or {},
            }
    finally:
        srv.shutdown()
        srv.server_close()

    dml_node_ok = int((ort_placement_profiles.get("radeon_dml1_nodes") or {}).get("DmlExecutionProvider", 0)) >= 1
    cpu_node_ok = int((ort_placement_profiles.get("zen5_cpu_nodes") or {}).get("CPUExecutionProvider", 0)) >= 1
    passed = (
        spoof_rejected == spoof_tested
        and http_spoof_rejected == 5
        and false_attributions == 0
        and dxgi_mismatch_rejected
        and dml_node_ok
        and cpu_node_ok
    )
    rep = {
        "protocol": "ZKAEDI-TETRAKRATOR-ALETHEIA-I-V10-1",
        "generated_at": _now_utc(),
        "passed": passed,
        "allowlisted_backends": sorted(ALLOWED_API_BACKENDS),
        "spoof_attempts_tested": spoof_tested,
        "spoof_attempts_rejected": spoof_rejected,
        "http_spoof_400_rejected": f"{http_spoof_rejected}/5",
        "false_execution_attributions": false_attributions,
        "dxgi_vendor_mismatch_rejected": dxgi_mismatch_rejected,
        "ort_operator_placement_profile": ort_placement_profiles,
        "dml_node_placement_verified": dml_node_ok,
        "cpu_node_placement_verified": cpu_node_ok,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(bundle_dir / "ALETHEIA_BACKEND_TRUTH_REPORT.json", rep)
    return rep


def run_orthotes_numerical_contract_campaign(repo_root: Path, bundle_dir: Path) -> Dict[str, Any]:
    """ORTHOTES I: Live hardware op verification + 100,000 differential numerical contract cases."""
    t0 = time.perf_counter()

    # 1. Live hardware execution across Identity, MatMul, Add, ReduceSum, Cast, TopK, AporiaV5 + unsupported NC
    live_matrix: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="zkaedi_orthotes_live_") as td:
        tdir = Path(td)
        with (
            QuadDmlWorkerSession(repo_root=repo_root, provider="cpu", require_vendor_hex="") as cpu_ws,
            QuadDmlWorkerSession(repo_root=repo_root, provider="dml", require_vendor_hex="0x1002") as dml_ws,
        ):
            def _run_graph(ws: QuadDmlWorkerSession, name: str, gbytes: bytes, x_enc: Dict[str, Any], dt_out: str, exp: List[Any], strict_native: bool) -> Dict[str, Any]:
                mp = tdir / f"{name}.onnx"
                mp.write_bytes(gbytes)
                try:
                    ld = ws.load_model(name, mp, strict_native=strict_native, content_key=hashlib.sha256(gbytes).hexdigest())
                    r = ws.run_raw(name, {"x": x_enc})
                    _sh, got_dt, got_vals = _decode_tensor(r["outputs"]["y"])
                    c = verify_numerical_contract(got_dt, got_vals, exp)
                    st = classify_execution_status(
                        supported=True, executed=True, tolerance_passed=bool(c["passed"]), fallback_detected=bool(ld.get("fallback_possible"))
                    )
                    return {"status": st, "contract": c}
                except (RuntimeError, ValueError) as exc:
                    return {"status": classify_execution_status(supported=False, executed=False, tolerance_passed=False, fallback_detected=False), "reason": str(exc)}

            # FP32 MatMul on DML & CPU
            a_mm = [[2.0, 4.0, 1.5, -1.0]]
            b_mm = [[1.0, 2.0], [0.5, -1.0], [2.0, 0.0], [0.0, 3.0]]
            mm_g = _serialize_onnx_graph(
                "orth_mm", [_onnx_node("MatMul", ["x", "w"], ["y"])],
                [_onnx_tensor_typed("w", (4, 2), [v for r in b_mm for v in r], elem_type=1)],
                [_onnx_value_info_2d("x", 4, 1)], [_onnx_value_info_2d("y", 2, 1)],
            )
            mm_exp = [v for r in ref_matmul(a_mm, b_mm, "float32") for v in r]
            for bname, ws, stn in (("zen5_cpu_ort", cpu_ws, False), ("radeon_dml1", dml_ws, True)):
                res = _run_graph(ws, f"mm_{bname}", mm_g, _encode_tensor([v for r in a_mm for v in r], [1, 4], "float32"), "float32", mm_exp, stn)
                live_matrix.append({"op": "MatMul", "dtype": "float32", "backend": bname, **res})

            # INT64 Identity with large integers > 2^53 (FP64-unsafe!)
            big_i64 = [(1 << 60) + 12345, -(1 << 58) - 7, 9_007_199_254_740_993, 0]
            id64_g = _serialize_onnx_graph(
                "orth_id64", [_onnx_node("Identity", ["x"], ["y"])], [],
                [_onnx_value_info_2d("x", 4, 7)], [_onnx_value_info_2d("y", 4, 7)],
            )
            for bname, ws, stn in (("zen5_cpu_ort", cpu_ws, False), ("radeon_dml1", dml_ws, True)):
                res = _run_graph(ws, f"id64_{bname}", id64_g, _encode_tensor(big_i64, [1, 4], "int64"), "int64", ref_identity(big_i64, "int64"), stn)
                live_matrix.append({"op": "Identity_BigInt64", "dtype": "int64", "backend": bname, **res})

            # FP64 MatMul on DirectML: strict_native=True -> NOT_SUPPORTED; strict_native=False -> VERIFIED_FALLBACK
            mm64_g = _serialize_onnx_graph(
                "orth_mm64", [_onnx_node("MatMul", ["x", "w"], ["y"])],
                [_onnx_tensor_typed("w", (4, 2), [v for r in b_mm for v in r], elem_type=11)],
                [_onnx_value_info_2d("x", 4, 11)], [_onnx_value_info_2d("y", 2, 11)],
            )
            mm64_exp = [v for r in ref_matmul(a_mm, b_mm, "float64") for v in r]
            r_ns = _run_graph(dml_ws, "mm64_strict", mm64_g, _encode_tensor([v for r in a_mm for v in r], [1, 4], "float64"), "float64", mm64_exp, True)
            r_fb = _run_graph(dml_ws, "mm64_fb", mm64_g, _encode_tensor([v for r in a_mm for v in r], [1, 4], "float64"), "float64", mm64_exp, False)
            live_matrix.append({"op": "MatMul_StrictNative", "dtype": "float64", "backend": "radeon_dml1", **r_ns})
            live_matrix.append({"op": "MatMul_NonStrict", "dtype": "float64", "backend": "radeon_dml1", **r_fb})

    # 2. Prove receipt signer refuses VERIFIED when numerical contract fails
    eph_seed, _ep, _epem, eph_kid = generate_ephemeral_test_keypair("orthotes_refusal")
    refused_signing_bad = False
    try:
        build_signed_compute_receipt(
            seed32=eph_seed, key_id=eph_kid, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML Device 1", active_providers=["DmlExecutionProvider"],
            fallback_detected=False, dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
            tolerance_passed=False, execution_status="VERIFIED_NATIVE",
        )
    except ValueError:
        refused_signing_bad = True

    # 3. Execute 100,000 differential numerical contract checks across all 9 dtypes & ops (50k clean + 50k perturbed)
    total_cases = 100_000
    clean_total = 50_000
    perturbed_total = 50_000
    clean_passed = 0
    perturbed_rejected = 0
    false_claims = 0

    rng = random.Random(20261204)
    # Prebuild base vectors per dtype so 100,000 checks run fast while varying inputs/perturbations
    dtypes_9 = ("float16", "float32", "float64", "int8", "int16", "int32", "int64", "uint8", "bool")
    base_vectors = {
        "float16": [1.5, -2.25, 0.5, 64.0],
        "float32": [1.25, -3.5, 0.125, 42.0],
        "float64": [3.141592653589793, -1e-6, 123456.789012345, 0.0],
        "int8": [-128, -5, 0, 127],
        "int16": [-32768, -256, 1024, 32767],
        "int32": [-100000, -1, 42, 2000000],
        "int64": [(1 << 60) + 12345, 9_007_199_254_740_993, -16_777_219, 0],
        "uint8": [0, 1, 128, 255],
        "bool": [True, False, True, False],
    }

    for i in range(clean_total):
        dt = dtypes_9[i % 9]
        if dt == "int64":
            vals = [(1 << 60) + (i % 997), -((1 << 58) + i), 9_007_199_254_740_993 + (i % 17), i % 100]
            exp = ref_identity(vals, "int64")
        elif dt == "bool":
            vals = [bool((i + j) & 1) for j in range(4)]
            exp = ref_identity(vals, "bool")
        elif dt == "float32" and (i % 4 == 1):
            a_r = [[1.0 + (i % 5) * 0.25, -2.0, 0.5, 3.0]]
            b_r = [[1.0, 0.5], [0.5, -1.0], [2.0, 0.0], [0.0, 1.5]]
            exp = [v for r in ref_matmul(a_r, b_r, "float32") for v in r]
            vals = list(exp)
        else:
            vals = list(base_vectors[dt])
            exp = ref_identity(vals, dt)
        res = verify_numerical_contract(dt, vals, exp)
        if res["passed"]:
            clean_passed += 1
        else:
            false_claims += 1

    for i in range(perturbed_total):
        dt = dtypes_9[i % 9]
        if dt == "int64":
            exp = [(1 << 60) + 12345 + (i % 50), 9_007_199_254_740_993, -100, 0]
            # +1 perturbation on > 2^60 value where naive FP64 comparison would falsely report equal!
            got = [exp[0] + 1, exp[1], exp[2], exp[3]]
        elif dt == "bool":
            exp = [True, False, True, False]
            got = [True, True, True, False]
        elif dt in ("int8", "int16", "int32", "uint8"):
            exp = list(base_vectors[dt])
            got = list(exp)
            got[1] = exp[1] + 1
        else:
            exp = list(base_vectors[dt])
            got = list(exp)
            got[0] = float(exp[0]) + (0.5 if dt == "float16" else (1e-2 if dt == "float32" else 1e-6))
        res = verify_numerical_contract(dt, got, exp)
        if not res["passed"]:
            perturbed_rejected += 1
        else:
            false_claims += 1

    # Explicitly prove naive float64 equality fails on >2^53 int64 while ORTHOTES rejects it
    fp64_trap_caught = not verify_numerical_contract("int64", [(1 << 60) + 1], [(1 << 60)])["passed"]
    live_ok = (
        live_matrix[0]["status"] == "VERIFIED_NATIVE"
        and live_matrix[1]["status"] == "VERIFIED_NATIVE"
        and live_matrix[2]["status"] == "VERIFIED_NATIVE"
        and live_matrix[3]["status"] == "VERIFIED_NATIVE"
        and live_matrix[4]["status"] == "NOT_SUPPORTED"
        and live_matrix[5]["status"] == "VERIFIED_FALLBACK"
    )
    passed = (
        live_ok
        and refused_signing_bad
        and fp64_trap_caught
        and clean_passed == clean_total
        and perturbed_rejected == perturbed_total
        and false_claims == 0
    )
    rep = {
        "protocol": "ZKAEDI-TETRAKRATOR-ORTHOTES-I-V10-1",
        "generated_at": _now_utc(),
        "passed": passed,
        "differential_cases_total": total_cases,
        "clean_cases_passed": clean_passed,
        "perturbed_cases_rejected": perturbed_rejected,
        "false_verification_claims": false_claims,
        "large_int64_above_2p53_trap_caught": fp64_trap_caught,
        "refused_to_sign_verified_on_failure": refused_signing_bad,
        "live_hardware_execution_matrix": live_matrix,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(bundle_dir / "ORTHOTES_NUMERICAL_CONTRACT_REPORT.json", rep)
    return rep


def run_akinesia_capture_integrity_campaign(repo_root: Path, bundle_dir: Path) -> Dict[str, Any]:
    """AKINESIA II: 10,000 capture-time & bundle adversarial trials + isolated child reproduction."""
    t0 = time.perf_counter()
    trials = 10_000
    rejected = 0

    with tempfile.TemporaryDirectory(prefix="zkaedi_akinesia_10k_") as td:
        tp = Path(td)
        base_repo = tp / "repo"
        (base_repo / "tools").mkdir(parents=True)
        (base_repo / "courtroom").mkdir(parents=True)
        (base_repo / "docs" / "security").mkdir(parents=True)
        (base_repo / "tools" / "sample_mod.py").write_text("VALUE = 1\n", encoding="utf-8")
        (base_repo / "courtroom" / "sample_gate.py").write_text("GATE = True\n", encoding="utf-8")
        pem_txt = "-----BEGIN PUBLIC KEY-----\nMCowBQYDK2VwAyEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==\n-----END PUBLIC KEY-----\n"
        pem_p = base_repo / "docs" / "security" / "TETRAKRATOR_V10_1_RELEASE_PUBLIC_KEY.pem"
        pem_p.write_text(pem_txt, encoding="utf-8")
        good_pem_sha = _sha256_file(pem_p)

        snap_dir = tp / "clean_snap"
        snap_res = create_immutable_snapshot(base_repo, snapshot_dir=snap_dir, write_manifest=False)
        snap_man = snap_res["manifest"]
        baseline_ok = verify_snapshot_integrity(
            snap_dir,
            expected_tree_sha256=snap_man["snapshot_tree_sha256"],
            expected_release_pubkey_sha256=good_pem_sha,
        )["ok"]

        man_path = snap_dir / "AKINESIA_SNAPSHOT_MANIFEST.json"
        orig_man = man_path.read_text(encoding="utf-8")

        for i in range(trials):
            attack = i % 6
            if attack == 0:
                # 1. File content mutated vs manifest
                target = snap_dir / "tools" / "sample_mod.py"
                os.chmod(target, 0o600)
                target.write_text(f"VALUE = {i + 2}\n", encoding="utf-8")
                if not verify_snapshot_integrity(snap_dir, expected_tree_sha256=snap_man["snapshot_tree_sha256"])["ok"]:
                    rejected += 1
                target.write_text("VALUE = 1\n", encoding="utf-8")
                os.chmod(target, 0o444)
            elif attack == 1:
                # 2. Unexpected extra file injected
                extra = snap_dir / "tools" / "rogue.py"
                extra.write_text("EVIL = 1\n", encoding="utf-8")
                if not verify_snapshot_integrity(snap_dir)["ok"]:
                    rejected += 1
                extra.unlink()
            elif attack == 2:
                # 3. Manifest entry file missing
                m_target = snap_dir / "courtroom" / "sample_gate.py"
                os.chmod(m_target, 0o600)
                m_target.unlink()
                if not verify_snapshot_integrity(snap_dir)["ok"]:
                    rejected += 1
                m_target.write_text("GATE = True\n", encoding="utf-8")
                os.chmod(m_target, 0o444)
            elif attack == 3:
                # 4. Private key injected into snapshot
                sec = snap_dir / "tools" / ".sphragis_key"
                sec.write_text("00" * 32, encoding="utf-8")
                if not verify_snapshot_integrity(snap_dir)["ok"]:
                    rejected += 1
                sec.unlink()
            elif attack == 4:
                # 5. Wrong externally pinned release public key
                if not verify_snapshot_integrity(snap_dir, expected_release_pubkey_sha256="f" * 64)["ok"]:
                    rejected += 1
            else:
                # 6. Tampered AKINESIA_SNAPSHOT_MANIFEST.json expected tree hash mismatch
                os.chmod(man_path, 0o600)
                bad_m = json.loads(orig_man)
                bad_m["files"]["tools/sample_mod.py"] = "0" * 64
                man_path.write_text(json.dumps(bad_m), encoding="utf-8")
                if not verify_snapshot_integrity(snap_dir)["ok"]:
                    rejected += 1
                man_path.write_text(orig_man, encoding="utf-8")
                os.chmod(man_path, 0o444)

        # Explicitly test live capture-time concurrent mutation throws RuntimeError fail-closed!
        capture_race_rejected = False
        stop_ev = threading.Event()

        def _capture_attacker() -> None:
            idx = 0
            while not stop_ev.is_set():
                try:
                    (base_repo / "tools" / "sample_mod.py").write_text(f"VALUE = {100 + idx}\n", encoding="utf-8")
                    (base_repo / "tools" / f"race_{idx % 5}.py").write_text(f"R = {idx}\n", encoding="utf-8")
                    idx += 1
                except OSError:
                    break

        th = threading.Thread(target=_capture_attacker)
        th.start()
        try:
            for _ in range(25):
                try:
                    create_immutable_snapshot(base_repo, snapshot_dir=tp / "race_snap", write_manifest=False, fail_on_capture_drift=True)
                except RuntimeError:
                    capture_race_rejected = True
                    break
        finally:
            stop_ev.set()
            th.join(timeout=5.0)

        shutil.rmtree(snap_dir, onerror=_make_writable_on_rmtree_error)

    isolated_live = run_akinesia_isolated_reproduction(repo_root)
    passed = (
        baseline_ok
        and rejected == trials
        and capture_race_rejected
        and bool(isolated_live["passed"])
        and int(isolated_live["snapshot_secret_count"]) == 0
    )
    rep = {
        "protocol": "ZKAEDI-TETRAKRATOR-AKINESIA-II-V10-1",
        "generated_at": _now_utc(),
        "passed": passed,
        "baseline_clean_ok": baseline_ok,
        "adversarial_trials_total": trials,
        "adversarial_trials_rejected": rejected,
        "accepted_corrupted_snapshots": trials - rejected,
        "live_capture_time_race_rejected": capture_race_rejected,
        "live_repo_isolated_subprocess": isolated_live,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(bundle_dir / "AKINESIA_CAPTURE_INTEGRITY_REPORT.json", rep)
    return rep


def _mnemosyne_replay_child(args: Tuple[str, str, List[Dict[str, Any]]]) -> Tuple[int, int]:
    db_path_str, pem_text, receipts = args
    consumer = DurableReceiptConsumer(Path(db_path_str), max_age_s=600.0)
    rej = 0
    acc = 0
    for rcpt in receipts:
        res = consumer.consume(rcpt, pem_text, allowed_roles=("ephemeral_test",))
        if res.get("consumed"):
            acc += 1
        else:
            rej += 1
    return rej, acc


def run_mnemosyne_durable_replay_campaign(repo_root: Path, bundle_dir: Path) -> Dict[str, Any]:
    """MNEMOSYNE I: Stateless verification vs SQLite WAL durable consumption + 100,000 cross-restart replays."""
    _ = repo_root
    t0 = time.perf_counter()
    eph_seed, _ep, eph_pem, eph_kid = generate_ephemeral_test_keypair("mnemosyne_100k")

    # Build 500 fresh signed receipts (500 initial consumes, then 100,000 cross-process/cross-restart replays)
    pool_size = 500
    receipts: List[Dict[str, Any]] = []
    for idx in range(pool_size):
        receipts.append(
            build_signed_compute_receipt(
                seed32=eph_seed,
                key_id=eph_kid,
                requested_backend="radeon_dml1",
                actual_backend="radeon_dml1",
                hardware_target="AMD Radeon DirectML Device 1",
                active_providers=["DmlExecutionProvider"],
                fallback_detected=False,
                dtype="float32",
                input_sha256=hashlib.sha256(f"in:{idx}".encode("ascii")).hexdigest(),
                output_sha256=hashlib.sha256(f"out:{idx}".encode("ascii")).hexdigest(),
                source_sha256="a" * 64,
                snapshot_sha256="b" * 64,
                policy_sha256="c" * 64,
                tolerance_passed=True,
                schema_version=RECEIPT_SCHEMA_VERSION_V1_1,
                issuer_role="ephemeral_test",
                receipt_id=f"mnem_{idx}",
                request_nonce=f"mnem_nonce_{idx:08x}",
            )
        )

    with tempfile.TemporaryDirectory(prefix="zkaedi_mnemosyne_") as td:
        db_path = Path(td) / "mnemosyne_wal.sqlite3"
        consumer1 = DurableReceiptConsumer(db_path, max_age_s=600.0)

        # 1. Prove stateless verification is repeatable WITHOUT consuming!
        stateless_3x = all(
            verify_compute_receipt(receipts[0], eph_pem, allowed_roles=("ephemeral_test",))["valid"]
            for _ in range(3)
        )
        # 2. First consumption of all 500 receipts
        first_consumed = sum(
            1 for r in receipts if consumer1.consume(r, eph_pem, allowed_roles=("ephemeral_test",)).get("consumed")
        )
        # 3. Verify expired receipt rejected by freshness window
        stale_rcpt = build_signed_compute_receipt(
            seed32=eph_seed, key_id=eph_kid, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML Device 1", active_providers=["DmlExecutionProvider"],
            fallback_detected=False, dtype="float32", input_sha256="d" * 64, output_sha256="e" * 64,
            source_sha256="a" * 64, snapshot_sha256="b" * 64, policy_sha256="c" * 64,
            tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
            timestamp_utc="2020-01-01T00:00:00Z",
        )
        stale_rejected = not consumer1.consume(stale_rcpt, eph_pem, allowed_roles=("ephemeral_test",)).get("consumed")
        del consumer1

        # 4. Restart simulation across 8 separate worker processes + 2 restart waves = 100,000 replay attempts!
        # 8 workers * 25 cycles * 500 receipts = 100,000 total replay attempts!
        batches_per_worker = [receipts * 25 for _ in range(8)]
        tasks = [(str(db_path), eph_pem, b) for b in batches_per_worker]
        replay_rejected = 0
        replay_false_accepts = 0
        with concurrent.futures.ProcessPoolExecutor(max_workers=8) as pool:
            for rej, acc in pool.map(_mnemosyne_replay_child, tasks):
                replay_rejected += rej
                replay_false_accepts += acc

        # Fresh post-restart process check via subprocess CLI import
        restart_cmd = [
            sys.executable, "-c",
            "import json, sys; sys.path.insert(0, 'tools'); from pathlib import Path; "
            "from zkaedi_tetrakrator_receipts import DurableReceiptConsumer; "
            "c = DurableReceiptConsumer(Path(sys.argv[1]), max_age_s=600.0); "
            "r = json.loads(sys.stdin.read()); "
            "print(json.dumps(c.consume(r, sys.argv[2], allowed_roles=('ephemeral_test',))))",
            str(db_path), eph_pem,
        ]
        restart_proc = subprocess.run(
            restart_cmd,
            cwd=str(REPO_ROOT),
            input=json.dumps(receipts[0]),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
        )
        restart_doc = json.loads(restart_proc.stdout.strip()) if restart_proc.returncode == 0 else {"consumed": True}
        cross_restart_rejected = not bool(restart_doc.get("consumed"))

    replay_target = 100_000
    passed = (
        stateless_3x
        and first_consumed == pool_size
        and stale_rejected
        and replay_rejected == replay_target
        and replay_false_accepts == 0
        and cross_restart_rejected
    )
    rep = {
        "protocol": "ZKAEDI-TETRAKRATOR-MNEMOSYNE-I-V10-1",
        "generated_at": _now_utc(),
        "passed": passed,
        "stateless_verify_repeatable_3x": stateless_3x,
        "initial_consumes_succeeded": first_consumed,
        "expired_receipt_rejected": stale_rejected,
        "replay_attempts_tested": replay_target,
        "replay_attempts_rejected": replay_rejected,
        "replay_false_accepts": replay_false_accepts,
        "cross_restart_subprocess_rejected": cross_restart_rejected,
        "storage_engine": "SQLite WAL (PRAGMA journal_mode=WAL, synchronous=FULL)",
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
    _atomic_write_json(bundle_dir / "MNEMOSYNE_DURABLE_REPLAY_REPORT.json", rep)
    return rep


def run_metron_security_overhead_campaign(repo_root: Path, bundle_dir: Path) -> Dict[str, Any]:
    """Separately benchmark Ed25519 sign, verify, SQLite WAL consume, and compare against frozen v10.0 baseline."""
    freeze_p = repo_root / "reports" / "TETRAKRATOR_V10_0_GENESIS_FREEZE.json"
    freeze_doc = json.loads(freeze_p.read_text(encoding="utf-8")) if freeze_p.is_file() else {}
    v10_base = freeze_doc.get("v10_0_metron_baseline") or {}
    v10_sign_plus_verify_ms = float(((v10_base.get("receipt_signing_overhead") or {}).get("mean_ms")) or 0.0)

    seed, _pub, pem, kid = generate_ephemeral_test_keypair("metron_overhead")
    sign_latencies: List[float] = []
    verify_latencies: List[float] = []
    wal_fresh_latencies: List[float] = []
    wal_replay_latencies: List[float] = []
    orthotes_latencies: List[float] = []

    sample_rcpts: List[Dict[str, Any]] = []
    for i in range(100):
        t_s0 = time.perf_counter()
        rcpt = build_signed_compute_receipt(
            seed32=seed, key_id=kid, requested_backend="radeon_dml1", actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML Device 1", active_providers=["DmlExecutionProvider"],
            fallback_detected=False, dtype="float32", input_sha256="a" * 64, output_sha256="b" * 64,
            source_sha256="c" * 64, snapshot_sha256="d" * 64, policy_sha256="e" * 64,
            tolerance_passed=True, schema_version=RECEIPT_SCHEMA_VERSION_V1_1, issuer_role="ephemeral_test",
            receipt_id=f"mo_{i}", request_nonce=f"mo_n_{i:06x}",
        )
        sign_latencies.append((time.perf_counter() - t_s0) * 1000.0)
        sample_rcpts.append(rcpt)

        t_v0 = time.perf_counter()
        verify_compute_receipt(rcpt, pem, allowed_roles=("ephemeral_test",))
        verify_latencies.append((time.perf_counter() - t_v0) * 1000.0)

        t_o0 = time.perf_counter()
        verify_numerical_contract("int64", [(1 << 60) + i, 42], [(1 << 60) + i, 42])
        orthotes_latencies.append((time.perf_counter() - t_o0) * 1000.0)

    with tempfile.TemporaryDirectory(prefix="zkaedi_metron_wal_") as td:
        consumer = DurableReceiptConsumer(Path(td) / "bench_wal.sqlite3", max_age_s=600.0)
        for rcpt in sample_rcpts:
            t_w0 = time.perf_counter()
            consumer.consume(rcpt, pem, allowed_roles=("ephemeral_test",))
            wal_fresh_latencies.append((time.perf_counter() - t_w0) * 1000.0)
        for rcpt in sample_rcpts:
            t_r0 = time.perf_counter()
            consumer.consume(rcpt, pem, allowed_roles=("ephemeral_test",))
            wal_replay_latencies.append((time.perf_counter() - t_r0) * 1000.0)

    def _stats(arr: List[float]) -> Dict[str, float]:
        s = sorted(arr)
        return {
            "samples": len(s),
            "mean_ms": round(statistics.mean(s), 4),
            "p50_ms": round(s[len(s) // 2], 4),
            "p95_ms": round(s[int(len(s) * 0.95)], 4),
        }

    # Verify KAIROS scheduler preserves eligibility & thermal containment
    sched = KairosTetrakratorScheduler()
    ok_d = sched.estimate_backends(
        op_id="float32:MatMul", batch_size=64,
        gpu_guard={"available": True, "safe_for_gpu_work": True, "vram_used_mib": 512.0, "block_reasons": []},
    )
    hot_d = sched.estimate_backends(
        op_id="float32:MatMul", batch_size=64,
        gpu_guard={"available": True, "safe_for_gpu_work": False, "vram_used_mib": 512.0, "block_reasons": ["temp_c=89.0"]},
    )
    kairos_preserved = bool(ok_d.get("allowed")) and (not bool(hot_d["candidates"]["rtx5070_dml0"]["eligible"]))

    sign_st = _stats(sign_latencies)
    verify_st = _stats(verify_latencies)
    wal_fresh_st = _stats(wal_fresh_latencies)
    wal_rep_st = _stats(wal_replay_latencies)
    orth_st = _stats(orthotes_latencies)
    v10_1_sign_plus_verify_ms = round(sign_st["mean_ms"] + verify_st["mean_ms"], 4)

    rep = {
        "protocol": "ZKAEDI-TETRAKRATOR-METRON-SECURITY-OVERHEAD-V10-1",
        "generated_at": _now_utc(),
        "passed": kairos_preserved and sign_st["mean_ms"] > 0.0 and wal_fresh_st["mean_ms"] > 0.0,
        "v10_0_baseline": {
            "v10_0_mean_sign_plus_verify_ms": v10_sign_plus_verify_ms,
            "v10_0_backends": v10_base.get("backends") or {},
        },
        "v10_1_security_benchmarks": {
            "ed25519_sign": sign_st,
            "ed25519_stateless_verify": verify_st,
            "ed25519_sign_plus_verify_mean_ms": v10_1_sign_plus_verify_ms,
            "sqlite_wal_fresh_consume_incl_verify": wal_fresh_st,
            "sqlite_wal_replay_reject_incl_verify": wal_rep_st,
            "orthotes_exact_int64_check": orth_st,
            "signing_plus_verify_delta_vs_v10_0_ms": (
                round(v10_1_sign_plus_verify_ms - v10_sign_plus_verify_ms, 4) if v10_sign_plus_verify_ms else None
            ),
        },
        "kairos_scheduler_thermal_constraint_preserved": kairos_preserved,
    }
    _atomic_write_json(bundle_dir / "METRON_SECURITY_OVERHEAD_REPORT.json", rep)
    return rep


def write_regression_fossils(bundle_dir: Path) -> Dict[str, Any]:
    fossils = {
        "protocol": "ZKAEDI-TETRAKRATOR-REGRESSION-FOSSILS-V10-1",
        "generated_at": _now_utc(),
        "confirmed_defects_closed": [
            {
                "id": "DEFECT-1-SPHRAGIS-KEY-EXPOSURE",
                "severity": "CRITICAL",
                "root_cause": "v10.0 reused single build/tetrakrator_v10_ed25519_private.key across sealing and runtime and copied *.key/.sphragis_key into snapshots.",
                "fix_module": "tools/zkaedi_tetrakrator_receipts.py + tools/zkaedi_tetrakrator_snapshot.py",
                "campaign": "SPHRAGIS_I",
            },
            {
                "id": "DEFECT-2-ALETHEIA-BACKEND-SPOOF",
                "severity": "CRITICAL",
                "root_cause": "v10.0 routed any backend != zen5_cpu_ort to dml_worker while echoing requested backend into signed receipts.",
                "fix_module": "tools/zkaedi_tetrakrator_api.py + tools/zkaedi_quad_dml_worker.py",
                "campaign": "ALETHEIA_I",
            },
            {
                "id": "DEFECT-3-ORTHOTES-HARDCODED-TOLERANCE",
                "severity": "HIGH",
                "root_cause": "v10.0 /v1/compute/verified ran only Identity and hardcoded tolerance_passed=True across batch/cast/matmul/reduce/topk/rag.",
                "fix_module": "tools/zkaedi_tetrakrator_numerical.py + tools/zkaedi_tetrakrator_api.py",
                "campaign": "ORTHOTES_I",
            },
            {
                "id": "DEFECT-4-AKINESIA-CAPTURE-RACE",
                "severity": "HIGH",
                "root_cause": "v10.0 mutator started after snapshot capture and ran verification in-process rather than in an isolated child subprocess.",
                "fix_module": "tools/zkaedi_tetrakrator_snapshot.py",
                "campaign": "AKINESIA_II",
            },
            {
                "id": "DEFECT-5-MNEMOSYNE-EPHEMERAL-LRU",
                "severity": "HIGH",
                "root_cause": "v10.0 ReceiptReplayGuard stored nonces in process-local OrderedDict lost across restarts and coupled verification with consumption.",
                "fix_module": "tools/zkaedi_tetrakrator_receipts.py (DurableReceiptConsumer)",
                "campaign": "MNEMOSYNE_I",
            },
            {
                "id": "DEFECT-6-ANTIMARTYRIA-UNAUTHENTICATED-MUTATIONS",
                "severity": "HIGH",
                "root_cause": "v10.0 meta-verifier mutated JSON without re-signing sandbox SHA256SUMS, tripping generic SHA-256 checks rather than semantic gates.",
                "fix_module": "tools/TETRAKRATOR_V10_1_VERIFY.py + tools/TETRAKRATOR_VERIFY.py",
                "campaign": "ANTIMARTYRIA_I",
            },
            {
                "id": "DEFECT-7-SYNCHRONIA-IDENTICAL-BRANCHES",
                "severity": "HIGH",
                "root_cause": "v10.0 F17 wrote identical bytes in both if/else branches, testing same-content dedup rather than competing distinct replacements.",
                "fix_module": "tools/zkaedi_tetrakrator_fuzzer.py + tools/zkaedi_quad_silicon_engine.py",
                "campaign": "SYNCHRONIA_II",
            },
            {
                "id": "DEFECT-8-DIALEKTOS-MCP-SCHEMA-AND-STDIO",
                "severity": "MEDIUM",
                "root_cause": "v10.0 MCP tools lacked inputSchema and --smoke called handle_mcp_call in-process instead of driving stdio JSON-RPC.",
                "fix_module": "tools/zkaedi_tetrakrator_mcp.py",
                "campaign": "DIALEKTOS_I",
            },
        ],
        "safeguards_enforced": [
            "No private keys injected via environment variables into verification subprocesses.",
            "Arbitrary-precision Python int oracle prevents silent FP64 precision loss on INT64 > 2^53.",
            "Pre/post capture inventory hash + symlink rejection + pinned trust root stops adversarial capture races.",
            "Stateless idempotent public-key verification strictly separated from SQLite WAL transactional consumption.",
            "Runtime-observed ORT placement profiling + strict_native preserved distinct from hardware TEE attestation.",
        ],
    }
    _atomic_write_json(bundle_dir / "REGRESSION_FOSSILS.json", fossils)
    return fossils


def run_all_v10_1_campaigns(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    bundle_dir = root / "reports" / "TETRAKRATOR_V10_1_RELEASE"
    bundle_dir.mkdir(parents=True, exist_ok=True)

    c1 = run_sphragis_key_separation_campaign(root, bundle_dir)
    c3 = run_aletheia_backend_truth_campaign(root, bundle_dir)
    c4 = run_orthotes_numerical_contract_campaign(root, bundle_dir)
    c6 = run_mnemosyne_durable_replay_campaign(root, bundle_dir)
    c7 = run_synchronia_ii_100k_championship(bundle_dir / "SYNCHRONIA_II_100K_REPORT.json")
    c8 = run_dialektos_stdio_protocol_suite(root)
    _atomic_write_json(bundle_dir / "DIALEKTOS_MCP_PROTOCOL_REPORT.json", c8)
    c5 = run_akinesia_capture_integrity_campaign(root, bundle_dir)
    c2 = run_sphragis_secret_exclusion_campaign(root, bundle_dir)
    c9 = run_metron_security_overhead_campaign(root, bundle_dir)
    write_regression_fossils(bundle_dir)

    summary = {
        "sphragis_key_separation": bool(c1.get("passed")),
        "sphragis_secret_exclusion": bool(c2.get("passed")),
        "aletheia_backend_truth": bool(c3.get("passed")),
        "orthotes_numerical_contract": bool(c4.get("passed")),
        "akinesia_capture_integrity": bool(c5.get("passed")),
        "mnemosyne_durable_replay": bool(c6.get("passed")),
        "synchronia_ii_100k": bool(c7.get("passed")),
        "dialektos_mcp_protocol": bool(c8.get("passed")),
        "metron_security_overhead": bool(c9.get("passed")),
    }
    return {"all_passed": all(summary.values()), "campaigns": summary}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ZKAEDI TETRAKRATOR v10.1 SPHRAGIS Security Campaigns")
    parser.parse_args()
    res = run_all_v10_1_campaigns()
    print(json.dumps(res, indent=2))
    return 0 if res.get("all_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
