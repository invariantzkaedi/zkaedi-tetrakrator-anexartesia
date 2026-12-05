#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.0 — EXOUSIA IV: 30-Endpoint Authenticated Verified Computational Service."""

from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import math
import os
import re
import secrets
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import compute_repo_source_hash  # noqa: E402
from zkaedi_henosis_grand import _atomic_write_json, _sha256_file  # noqa: E402
from zkaedi_logos_api import TokenBucketRateLimiter  # noqa: E402
from zkaedi_quad_silicon_engine import (  # noqa: E402
    QuadDmlWorkerSession,
    _checked_pos_int,
    _decode_tensor,
    _encode_tensor,
    _onnx_attr_int,
    _onnx_node,
    _onnx_node_attrs,
    _onnx_tensor_typed,
    _onnx_value_info_2d,
    _serialize_onnx_graph,
    _write_onnx_atomic,
    discover_quad_silicon_topology,
    export_aporia_v5_batch_onnx,
    export_retrieval_rerank_onnx,
    offload_rag_retrieve_and_score,
    sample_rtx5070_guard_telemetry,
    sample_xdna2_npu_contexts,
    verify_cached_artifact_digest,
    verify_zero_rtx5070_contention,
)
from zkaedi_tetrakrator_economics import KairosTetrakratorScheduler, _compare_outputs  # noqa: E402
from zkaedi_quantum_stabilizer import (  # noqa: E402
    apply_kraus_channel,
    encode_complex_matrix,
    integrate_fhn_rk4,
    run_chp_tableau_qasm,
    simulate_quantum_circuit,
    stabilize_density_matrix,
    stabilize_unitary_polar,
    verify_clifford_chp_parity,
)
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
    ReceiptReplayGuard,
    RuntimeKeyringManager,
    build_signed_compute_receipt,
    sha256_canonical_json,
    verify_compute_receipt,
)
from zkaedi_themis_auth import ActionType, CapabilityToken, ThemisAuthority  # noqa: E402

ALLOWED_API_BACKENDS = frozenset({"zen5_cpu_ort", "radeon_dml1"})
MAX_REQUEST_BODY_BYTES = 4 * 1024 * 1024
MAX_JSON_DEPTH = 32
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_FORBIDDEN_JSON_KEYS = frozenset({"__proto__", "constructor", "prototype"})

_COMMON_BUDGET_FIELDS = frozenset({"requested_energy_j", "requested_latency_ms"})
_ROUTE_ALLOWED_BODY_KEYS: Dict[str, frozenset[str]] = {
    "/v1/compute/execute": frozenset({"op", "backend", "values", "dtype", "a", "b", "items", "bias", "from_dtype", "to_dtype"}) | _COMMON_BUDGET_FIELDS,
    "/v1/compute/verified": frozenset({"op", "backend", "values", "dtype", "a", "b", "items", "bias", "from_dtype", "to_dtype"}) | _COMMON_BUDGET_FIELDS,
    "/v1/compute/batch": frozenset({"items", "bias"}) | _COMMON_BUDGET_FIELDS,
    "/v1/compute/race": frozenset({"a", "b"}) | _COMMON_BUDGET_FIELDS,
    "/v1/compute/consensus": frozenset({"a", "b"}) | _COMMON_BUDGET_FIELDS,
    "/v1/tensor/validate": frozenset({"values", "shape", "dtype"}) | _COMMON_BUDGET_FIELDS,
    "/v1/tensor/cast": frozenset({"values", "from_dtype", "to_dtype", "dtype"}) | _COMMON_BUDGET_FIELDS,
    "/v1/tensor/matmul": frozenset({"a", "b", "backend", "dtype"}) | _COMMON_BUDGET_FIELDS,
    "/v1/tensor/reduce": frozenset({"values", "backend", "dtype"}) | _COMMON_BUDGET_FIELDS,
    "/v1/tensor/topk": frozenset({"scores", "top_k"}) | _COMMON_BUDGET_FIELDS,
    "/v1/rag/retrieve": frozenset({"queries", "corpus", "top_k", "aporia_params"}) | _COMMON_BUDGET_FIELDS,
    "/v1/rag/score": frozenset({"signals", "aporia_params"}) | _COMMON_BUDGET_FIELDS,
    "/v1/rag/fused": frozenset({"queries", "signals", "corpus", "aporia_params", "top_k"}) | _COMMON_BUDGET_FIELDS,
    "/v1/cache/verify": frozenset({"model_id"}) | _COMMON_BUDGET_FIELDS,
    "/v1/models/register": frozenset({"corpus"}) | _COMMON_BUDGET_FIELDS,
    "/v1/receipts/verify": frozenset({"receipt", "consume", "enforce_replay_guard"}) | _COMMON_BUDGET_FIELDS,
    "/v1/receipts/replay": frozenset({"receipt_id"}) | _COMMON_BUDGET_FIELDS,
    "/v1/benchmark/run": _COMMON_BUDGET_FIELDS,
    "/v1/scheduler/estimate": frozenset({"op_id", "batch_size", "require_native"}) | _COMMON_BUDGET_FIELDS,
    "/v1/scheduler/select": frozenset({"op_id", "batch_size", "require_native"}) | _COMMON_BUDGET_FIELDS,
    "/v1/authority/validate": _COMMON_BUDGET_FIELDS,
    "/v1/quantum/stabilize": frozenset({"matrix", "max_pre_defect", "tol", "max_iters"}) | _COMMON_BUDGET_FIELDS,
    "/v1/quantum/circuit": frozenset({"num_qubits", "ops", "gates", "stabilize_every", "max_pre_defect", "max_norm_drift"}) | _COMMON_BUDGET_FIELDS,
    "/v1/quantum/fhn": frozenset({"steps", "dt", "i_ext", "a", "b", "tau", "v0", "w0", "stiff_adaptive", "max_local_err"}) | _COMMON_BUDGET_FIELDS,
    "/v1/quantum/density": frozenset({"rho", "channel", "p", "max_pre_herm_err", "max_pre_trace_err", "max_neg_eig"}) | _COMMON_BUDGET_FIELDS,
    "/v1/quantum/tableau": frozenset({"qasm", "seed", "parity_check"}) | _COMMON_BUDGET_FIELDS,
}

_SECRET_REDACTION_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----", re.S), "[REDACTED_PRIVATE_KEY]"),
    (re.compile(r"\b(?:ghp|gho|github_pat)_[A-Za-z0-9_]{12,}\b"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\b[0-9a-fA-F]{32,}\b"), "[REDACTED_HEX]"),
)


class PayloadTooLargeError(ValueError):
    """Raised when an HTTP request Content-Length exceeds MAX_REQUEST_BODY_BYTES."""


class RequestTimeoutError(ValueError):
    """Raised when an HTTP request exceeds socket timeout or absolute deadline."""


class IncompleteBodyError(ValueError):
    """Raised when an HTTP request closes before transmitting Content-Length bytes."""


class UnsupportedMediaTypeError(ValueError):
    """Raised when a non-empty POST request lacks Content-Type: application/json."""


class ForbiddenHeaderError(ValueError):
    """Raised when Host or Origin violates strict loopback / DNS-rebinding policy."""


def redact_secrets(text: str) -> str:
    """Redact potential private keys, GitHub tokens, or secret hex material from error strings."""
    out = str(text)
    for pat, repl in _SECRET_REDACTION_PATTERNS:
        out = pat.sub(repl, out)
    return out


def _reject_non_finite_json(val: str) -> Any:
    """Fail-closed JSON parser constant hook rejecting NaN/Infinity/-Infinity."""
    raise ValueError(f"non_finite_json_constant:{val}")


def _reject_duplicate_keys(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    obj: Dict[str, Any] = {}
    for k, v in pairs:
        if k in _FORBIDDEN_JSON_KEYS:
            raise ValueError(f"forbidden_json_key:{k}")
        if k in obj:
            raise ValueError(f"duplicate_json_key:{k}")
        obj[k] = v
    return obj


def _check_json_depth(node: Any, *, max_depth: int = MAX_JSON_DEPTH, depth: int = 1) -> None:
    if depth > max_depth:
        raise ValueError(f"json_max_depth_exceeded:{depth}>{max_depth}")
    if isinstance(node, dict):
        for v in node.values():
            _check_json_depth(v, max_depth=max_depth, depth=depth + 1)
    elif isinstance(node, list):
        for v in node:
            _check_json_depth(v, max_depth=max_depth, depth=depth + 1)


def parse_strict_json_object(text: str, *, max_depth: int = MAX_JSON_DEPTH) -> Dict[str, Any]:
    """Parse JSON enforcing single object root, no duplicate keys, no NaN/Inf, and bounded depth."""
    obj = json.loads(
        text,
        parse_constant=_reject_non_finite_json,
        object_pairs_hook=_reject_duplicate_keys,
    )
    if not isinstance(obj, dict):
        raise ValueError("JSON request body must be an object")
    _check_json_depth(obj, max_depth=max_depth)
    return obj


def validate_route_body_schema(route_key: str, body: Dict[str, Any]) -> None:
    """Fail-closed top-level field allowlist per documented POST route."""
    allowed = _ROUTE_ALLOWED_BODY_KEYS.get(route_key)
    if allowed is None:
        return
    extra = sorted(k for k in body.keys() if k not in allowed)
    if extra:
        raise ValueError(f"unknown_body_fields:{extra}")


def _header_all(headers: Any, name: str) -> List[str]:
    get_all = getattr(headers, "get_all", None)
    if callable(get_all):
        return [str(v) for v in (get_all(name) or [])]
    low = name.lower()
    return [str(v) for k, v in headers.items() if str(k).lower() == low]


def _extract_host_hostname(raw_host: str) -> str:
    s = raw_host.strip()
    if not s:
        return ""
    if s.startswith("["):
        end = s.find("]")
        if end < 0:
            return ""
        port_part = s[end + 1 :]
        if port_part:
            if not port_part.startswith(":") or not port_part[1:].isdigit():
                return ""
        return s[1:end].lower()
    if ":" in s:
        host_p, port_p = s.split(":", 1)
        if not port_p.isdigit():
            return ""
        return host_p.strip().lower()
    return s.lower()


class NumericalContractError(RuntimeError):
    """Raised when runtime output violates the independent ORTHOTES numerical contract."""

    def __init__(self, message: str, contract: Dict[str, Any]) -> None:
        super().__init__(message)
        self.contract = contract


def validate_requested_backend(backend: Any) -> str:
    """ALETHEIA I: Fail-closed allowlist for executable API computational backends."""
    if not isinstance(backend, str) or not backend.strip():
        raise ValueError(f"unsupported_backend: {backend!r}; allowed={sorted(ALLOWED_API_BACKENDS)}")
    clean = backend.strip()
    if clean not in ALLOWED_API_BACKENDS:
        raise ValueError(f"unsupported_backend: {clean!r}; allowed={sorted(ALLOWED_API_BACKENDS)}")
    return clean

TETRAKRATOR_ENDPOINTS_SPEC: Tuple[Tuple[str, str, str, ActionType], ...] = (
    ("GET", "/v1/silicon/topology", "Discover four physical silicon backends", ActionType.READ_EVIDENCE),
    ("GET", "/v1/silicon/capabilities", "Inspect POLYMORPHIA backend operator support", ActionType.READ_EVIDENCE),
    ("GET", "/v1/silicon/telemetry", "Read RTX 5070 and XDNA 2 hardware telemetry", ActionType.READ_EVIDENCE),
    ("GET", "/v1/silicon/contention", "Check active hardware contention & compute PIDs", ActionType.READ_EVIDENCE),
    ("GET", "/v1/silicon/health", "Check device readiness across targets", ActionType.READ_EVIDENCE),
    ("POST", "/v1/compute/execute", "Execute typed ONNX workload with signed receipt", ActionType.INFER_GPU),
    ("POST", "/v1/compute/verified", "Execute with mandatory FP64 differential verification", ActionType.INFER_GPU),
    ("POST", "/v1/compute/batch", "Execute multiple typed tensor operations", ActionType.INFER_GPU),
    ("POST", "/v1/compute/race", "Compare CPU vs Radeon DirectML execution", ActionType.EVALUATE_STATS),
    ("POST", "/v1/compute/consensus", "Verify differential agreement across backends", ActionType.ALETHEIA_VERIFY),
    ("POST", "/v1/tensor/validate", "Validate typed 9-dtype tensor schema and values", ActionType.READ_EVIDENCE),
    ("POST", "/v1/tensor/cast", "Controlled ONNX Cast between typed dtypes", ActionType.INFER_GPU),
    ("POST", "/v1/tensor/matmul", "Execute verified Matrix Multiplication", ActionType.INFER_GPU),
    ("POST", "/v1/tensor/reduce", "Execute typed ReduceSum operation", ActionType.INFER_GPU),
    ("POST", "/v1/tensor/topk", "Compute deterministic ranked top-k selection", ActionType.INFER_GPU),
    ("POST", "/v1/rag/retrieve", "Accelerated dense cosine retrieval on Radeon DirectML", ActionType.INFER_GPU),
    ("POST", "/v1/rag/score", "Verified APORIA V batch scoring on Radeon DirectML", ActionType.INFER_GPU),
    ("POST", "/v1/rag/fused", "Fused dense cosine + APORIA V scoring with parity", ActionType.INFER_GPU),
    ("GET", "/v1/cache/statistics", "Read content-addressed model cache metrics", ActionType.CACHE_RESOLVE),
    ("POST", "/v1/cache/verify", "Verify cached ONNX artifact SHA-256 integrity", ActionType.CACHE_RESOLVE),
    ("GET", "/v1/models/capabilities", "Inspect registered model & operator capabilities", ActionType.READ_EVIDENCE),
    ("POST", "/v1/models/register", "Register content-addressed model artifact", ActionType.EXECUTE_MUTATING),
    ("GET", "/v1/receipts/{id}", "Retrieve signed QuadComputeReceipt by receipt_id", ActionType.ALETHEIA_VERIFY),
    ("POST", "/v1/receipts/verify", "Verify signed QuadComputeReceipt with replay guard", ActionType.ALETHEIA_VERIFY),
    ("POST", "/v1/receipts/replay", "Reproduce recorded computation & compare outputs", ActionType.ALETHEIA_VERIFY),
    ("POST", "/v1/benchmark/run", "Run authorized METRON latency & parity micro-bench", ActionType.EVALUATE_STATS),
    ("GET", "/v1/benchmark/results", "Retrieve latest METRON benchmark report", ActionType.READ_EVIDENCE),
    ("POST", "/v1/scheduler/estimate", "Estimate backend latency/energy/cost via KAIROS", ActionType.METRON_READ_BUDGET),
    ("POST", "/v1/scheduler/select", "Select policy-eligible physical silicon backend", ActionType.ALLOCATE),
    ("POST", "/v1/authority/validate", "Evaluate Themis capability token authorization", ActionType.AUTHORITY_MANIFEST),
)

QUANTUM_STABILIZER_ENDPOINTS_SPEC: Tuple[Tuple[str, str, str, ActionType], ...] = (
    ("POST", "/v1/quantum/stabilize", "Symmetric U(d) polar unitary stabilization with fail-closed drift guard", ActionType.ALETHEIA_VERIFY),
    ("POST", "/v1/quantum/circuit", "Simulate bounded 1..8 qubit Clifford+T+Rotation circuit", ActionType.INFER_GPU),
    ("POST", "/v1/quantum/fhn", "Integrate stiff FitzHugh-Nagumo oscillator via adaptive RK4", ActionType.EVALUATE_STATS),
    ("POST", "/v1/quantum/density", "Stabilize CPTP density matrix and optional Kraus noise channel", ActionType.ALETHEIA_VERIFY),
    ("POST", "/v1/quantum/tableau", "Run bit-packed C99 CHP Clifford stabilizer or differential parity", ActionType.ALETHEIA_VERIFY),
)

_ELEM_NAME_TO_CODE: Dict[str, int] = {
    "float32": 1,
    "uint8": 2,
    "int8": 3,
    "int16": 5,
    "int32": 6,
    "int64": 7,
    "bool": 9,
    "float16": 10,
    "float64": 11,
}


def build_tetrakrator_openapi_spec() -> Dict[str, Any]:
    paths: Dict[str, Any] = {}
    for method, path, summary, act in (*TETRAKRATOR_ENDPOINTS_SPEC, *QUANTUM_STABILIZER_ENDPOINTS_SPEC):
        paths.setdefault(path, {})[method.lower()] = {
            "summary": summary,
            "operationId": f"{method.lower()}_{path.strip('/').replace('/', '_').replace('{', '').replace('}', '')}",
            "x-required-capability-action": act.value,
            "parameters": [
                {"name": "X-Zkaedi-Capability", "in": "header", "required": True, "schema": {"type": "string"}},
            ],
            "responses": {
                "200": {"description": "OK"},
                "400": {"description": "Bad Request / Fail-closed input validation"},
                "403": {"description": "Capability Rejected"},
                "429": {"description": "Rate Limit Exceeded"},
                "503": {"description": "Inflight Saturation"},
            },
        }
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "ZKAEDI TETRAKRATOR v10.0 Verified Computational Fabric API",
            "version": "10.0.0",
            "description": "30-endpoint authenticated heterogeneous compute API emitting Ed25519 QuadComputeReceipts.",
        },
        "servers": [{"url": "http://127.0.0.1:18210"}],
        "paths": paths,
    }


class TetrakratorComputeServer(ThreadingHTTPServer):
    """Stateful 30-endpoint heterogeneous compute server with worker pools, cache, receipts & KAIROS."""

    daemon_threads = True

    def __init__(
        self,
        server_address: Tuple[str, int],
        repo_root: Path,
        authority: ThemisAuthority,
        *,
        max_inflight: int = 16,
        rate_capacity: float = 600.0,
        rate_refill_per_s: float = 300.0,
        allow_non_loopback: bool = False,
        enable_cpu_worker: bool = True,
        enable_dml_worker: bool = True,
        request_timeout_s: float = 10.0,
        request_deadline_s: float = 30.0,
        ephemeral_keyring: bool = False,
    ) -> None:
        host = str(server_address[0]).strip()
        if not allow_non_loopback and host.lower() not in _LOOPBACK_HOSTS:
            raise ValueError(f"non_loopback_bind_rejected:{host!r}")
        self.request_timeout_s = float(request_timeout_s)
        self.request_deadline_s = float(request_deadline_s)
        self.repo_root = Path(repo_root).resolve()
        self.authority = authority
        self.inflight_sem = threading.BoundedSemaphore(max_inflight)
        self.rate_limiter = TokenBucketRateLimiter(capacity=rate_capacity, refill_per_s=rate_refill_per_s)
        self.state_lock = threading.Lock()
        self.model_dir_ctx = tempfile.TemporaryDirectory(prefix="zkaedi_exousia_models_")
        self.model_dir = Path(self.model_dir_ctx.name)

        if ephemeral_keyring:
            self.keyring = RuntimeKeyringManager(
                self.repo_root,
                keyring_dir=self.model_dir / "ephemeral_keys",
                trust_store_path=self.model_dir / "ephemeral_trust_store.json",
                public_pem_path=self.model_dir / "ephemeral_runtime_pub.pem",
            )
        else:
            self.keyring = RuntimeKeyringManager(self.repo_root)
        self.seed32, self.pub32, self.pem_text, self.key_id = self.keyring.active_signing_key()
        self.source_sha256 = compute_repo_source_hash(self.repo_root)
        self.replay_guard = ReceiptReplayGuard(max_entries=50_000)
        self.durable_consumer = DurableReceiptConsumer(self.model_dir / "mnemosyne_replay.sqlite3")

        op_p = self.repo_root / "reports" / "TETRAKRATOR_OPERATOR_COVERAGE_MATRIX.json"
        met_p = self.repo_root / "reports" / "TETRAKRATOR_METRON_BENCHMARK_REPORT.json"
        self.operator_matrix = json.loads(op_p.read_text(encoding="utf-8")) if op_p.is_file() else {}
        self.metron_report = json.loads(met_p.read_text(encoding="utf-8")) if met_p.is_file() else {}
        self.scheduler = KairosTetrakratorScheduler(operator_matrix=self.operator_matrix, metron_report=self.metron_report)

        self.cpu_worker = QuadDmlWorkerSession(repo_root=self.repo_root, provider="cpu", require_vendor_hex="") if enable_cpu_worker else None
        self.dml_worker = QuadDmlWorkerSession(repo_root=self.repo_root, provider="dml", require_vendor_hex="0x1002") if enable_dml_worker else None

        self.model_registry: Dict[str, Dict[str, Any]] = {}
        self.receipt_store: Dict[str, Dict[str, Any]] = {}
        self.replay_payloads: Dict[str, Dict[str, Any]] = {}
        self.stats: Dict[str, Any] = {"cache_hits": 0, "cache_misses": 0, "receipts_issued": 0, "requests_total": 0}
        self.openapi_doc = build_tetrakrator_openapi_spec()
        super().__init__(server_address, TetrakratorRequestHandler)

    def resolve_worker(self, requested_backend: Any) -> Tuple[str, QuadDmlWorkerSession]:
        """Resolve an allowlisted backend to its live worker and verify observed provider state."""
        req_b = validate_requested_backend(requested_backend)
        ws = self.cpu_worker if req_b == "zen5_cpu_ort" else self.dml_worker
        if ws is None:
            raise RuntimeError(f"worker_disabled:{req_b}")
        expected_mode = "cpu" if req_b == "zen5_cpu_ort" else "dml"
        if getattr(ws, "observed_provider_mode", expected_mode) != expected_mode:
            raise RuntimeError(
                f"Worker provider mismatch: expected {expected_mode}, got {getattr(ws, 'observed_provider_mode', None)!r}"
            )
        return req_b, ws

    def derive_observed_attribution(
        self,
        ws: QuadDmlWorkerSession,
        active_providers: List[str],
        fallback_detected: bool,
    ) -> Tuple[str, str]:
        """Derive actual_backend & hardware_target strictly from live worker observations."""
        mode = str(getattr(ws, "observed_provider_mode", "") or "")
        adapter = str(getattr(ws, "observed_adapter", "") or "")
        if mode == "dml":
            if "DmlExecutionProvider" not in active_providers:
                raise RuntimeError(f"DirectML attribution check failed: active_providers={active_providers}")
            actual = "zen5_cpu_ort_fallback" if fallback_detected else "radeon_dml1"
            hw = adapter or f"AMD Radeon DirectML Device {ws.observed_device_id}"
            return actual, hw
        if mode == "cpu":
            return "zen5_cpu_ort", adapter or "Zen 5 CPU (CPUExecutionProvider)"
        raise RuntimeError(f"Unsupported observed worker mode: {mode!r}")

    def sign_execution_receipt(
        self,
        *,
        requested_backend: str,
        actual_backend: str,
        hardware_target: str,
        active_providers: List[str],
        fallback_detected: bool,
        dtype: str,
        input_obj: Any,
        output_obj: Any,
        model_sha256: str = "",
        op_name: str = "",
        reference_backend: str = "python_decimal50_ieee754",
        max_abs_diff: Optional[float] = None,
        max_rel_diff: Optional[float] = None,
        max_ulp_diff: Optional[int] = None,
        tolerance_passed: Optional[bool] = None,
        kernel_ms: Optional[float] = None,
        total_ms: Optional[float] = None,
        cache_hit: bool = False,
        replay_spec: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        seed32, _pub32, _pem, key_id = self.keyring.active_signing_key()
        exec_status = classify_execution_status(
            supported=True,
            executed=True,
            tolerance_passed=bool(tolerance_passed) if tolerance_passed is not None else False,
            fallback_detected=bool(fallback_detected),
        )
        rcpt = build_signed_compute_receipt(
            seed32=seed32,
            key_id=key_id,
            requested_backend=requested_backend,
            actual_backend=actual_backend,
            hardware_target=hardware_target,
            active_providers=active_providers,
            fallback_detected=fallback_detected,
            dtype=dtype,
            input_sha256=sha256_canonical_json(input_obj),
            output_sha256=sha256_canonical_json(output_obj),
            source_sha256=self.source_sha256,
            snapshot_sha256=self.source_sha256,
            model_sha256=model_sha256,
            kernel_sha256="",
            reference_backend=reference_backend,
            max_abs_diff=max_abs_diff,
            max_rel_diff=max_rel_diff,
            max_ulp_diff=max_ulp_diff,
            tolerance_passed=tolerance_passed,
            kernel_ms=kernel_ms,
            total_ms=total_ms,
            energy_joules=None,
            cache_hit=cache_hit,
            policy_sha256=self.scheduler.policy_sha256,
            resource_budget_passed=True,
            hardware_contention="CLEAR",
            execution_status=exec_status,
            schema_version=RECEIPT_SCHEMA_VERSION_V1_1,
            issuer_role="runtime",
            op_name=op_name,
            hardware_attribution_level=ATTESTATION_NOTICE_V1_1,
        )
        rid = rcpt["receipt_id"]
        with self.state_lock:
            self.receipt_store[rid] = rcpt
            if replay_spec is not None:
                self.replay_payloads[rid] = replay_spec
            self.stats["receipts_issued"] += 1
        return rcpt

    def server_close(self) -> None:
        close_fns: List[Any] = []
        if self.cpu_worker is not None:
            close_fns.append(self.cpu_worker.close)
        if self.dml_worker is not None:
            close_fns.append(self.dml_worker.close)
        dc_close = getattr(self.durable_consumer, "close", None)
        if callable(dc_close):
            close_fns.append(dc_close)
        close_fns.append(self.model_dir_ctx.cleanup)
        for fn in close_fns:
            try:
                fn()
            except OSError as exc:
                sys.stderr.write(f"exousia close notice: {exc}\n")
        super().server_close()


def _route_spec_map() -> Dict[Tuple[str, str], ActionType]:
    return {(m, p): a for m, p, _s, a in (*TETRAKRATOR_ENDPOINTS_SPEC, *QUANTUM_STABILIZER_ENDPOINTS_SPEC)}


_ROUTE_ACTION_MAP = _route_spec_map()


class TetrakratorRequestHandler(BaseHTTPRequestHandler):
    """Fail-closed HTTP/JSON handler serving all 30 authenticated TETRAKRATOR routes."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def setup(self) -> None:
        srv: TetrakratorComputeServer = self.server  # type: ignore[assignment]
        t_s = float(getattr(srv, "request_timeout_s", 0.0))
        if t_s > 0:
            self.timeout = t_s
        super().setup()

    def _validate_host_and_origin(self) -> None:
        host_vals = _header_all(self.headers, "Host")
        if len(host_vals) != 1:
            raise ForbiddenHeaderError("missing_or_duplicate_host_header")
        host_name = _extract_host_hostname(host_vals[0])
        if host_name not in _LOOPBACK_HOSTS:
            raise ForbiddenHeaderError(f"forbidden_host_header:{host_name!r}")

        origin_vals = _header_all(self.headers, "Origin")
        for orig in origin_vals:
            parsed = urllib.parse.urlparse(orig.strip())
            orig_host = (parsed.hostname or "").lower()
            if parsed.scheme not in ("http", "https") or orig_host not in _LOOPBACK_HOSTS:
                raise ForbiddenHeaderError(f"forbidden_origin_header:{orig!r}")

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def _read_body_json(self, deadline_monotonic: Optional[float] = None) -> Dict[str, Any]:
        if _header_all(self.headers, "Transfer-Encoding"):
            raise ValueError("transfer_encoding_not_allowed")
        cl_vals = _header_all(self.headers, "Content-Length")
        if len(cl_vals) > 1:
            raise ValueError("duplicate_content_length")
        cl_raw = (cl_vals[0] if cl_vals else "0").strip() or "0"
        try:
            cl = int(cl_raw)
        except ValueError as exc:
            raise ValueError(f"invalid_content_length:{cl_raw!r}") from exc
        if cl < 0:
            raise ValueError(f"negative_content_length:{cl}")
        if cl > MAX_REQUEST_BODY_BYTES:
            raise PayloadTooLargeError(f"request body {cl} exceeds limit {MAX_REQUEST_BODY_BYTES}")
        if cl == 0:
            return {}

        ct_raw = str(self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if ct_raw != "application/json":
            raise UnsupportedMediaTypeError(f"unsupported_content_type:{ct_raw!r}")

        dl = deadline_monotonic if deadline_monotonic is not None else (time.monotonic() + 30.0)
        chunks: List[bytes] = []
        remaining = cl
        while remaining > 0:
            if time.monotonic() > dl:
                raise RequestTimeoutError("request_deadline_exceeded")
            try:
                part = self.rfile.read(min(65536, remaining))
            except (TimeoutError, socket.timeout) as exc:
                raise RequestTimeoutError("socket_read_timeout") from exc
            if not part:
                raise IncompleteBodyError("incomplete_request_body")
            chunks.append(part)
            remaining -= len(part)

        raw = b"".join(chunks)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"invalid_utf8_body:{exc}") from exc
        return parse_strict_json_object(text, max_depth=MAX_JSON_DEPTH)

    def _authorize_request(self, method: str, route_key: str, body: Dict[str, Any]) -> Optional[str]:
        srv: TetrakratorComputeServer = self.server  # type: ignore[assignment]
        subj = self.headers.get("X-Zkaedi-Subject", "").strip()
        cap_hdr = self.headers.get("X-Zkaedi-Capability", "").strip()
        if not subj and cap_hdr:
            try:
                subj = str(json.loads(cap_hdr).get("subject") or "anon")
            except (ValueError, TypeError):
                subj = "anon"
        subj = subj or "anon"

        cost_hdr = self.headers.get("X-Zkaedi-Rate-Cost", "1")
        try:
            rl_cost = float(cost_hdr)
        except ValueError:
            rl_cost = 1.0
        if not math.isfinite(rl_cost):
            rl_cost = 1.0
        rl_cost = max(1.0, rl_cost)
        if not srv.rate_limiter.allow(subj, cost=rl_cost):
            self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"ok": False, "error": "rate_limit_exceeded", "code": 429})
            return None

        raw_energy = body.get("requested_energy_j", 0.0)
        raw_latency = body.get("requested_latency_ms", 0.0)
        try:
            req_energy = 0.0 if raw_energy is None else float(raw_energy)
            req_latency = 0.0 if raw_latency is None else float(raw_latency)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid_resource_budget:{exc}") from exc
        if not (math.isfinite(req_energy) and math.isfinite(req_latency)) or req_energy < 0.0 or req_latency < 0.0:
            raise ValueError("invalid_resource_budget")

        req_action = _ROUTE_ACTION_MAP.get((method, route_key), ActionType.READ_EVIDENCE)
        tok = None
        if cap_hdr:
            try:
                tok = CapabilityToken.from_dict(json.loads(cap_hdr))
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                tok = None
        dec = srv.authority.verify_and_authorize(
            tok,
            action=req_action,
            resource="ns:tetrakrator",
            requested_energy_j=req_energy,
            requested_latency_ms=req_latency,
            consume_nonce=False,
        )
        if not dec.authorized:
            self._send_json(HTTPStatus.FORBIDDEN, {"ok": False, "error": dec.reason, "code": 403})
            return None
        return subj

    def _run_matmul_op(
        self,
        a_mat: List[List[float]],
        b_mat: List[List[float]],
        backend: str,
        *,
        dtype: str = "float32",
    ) -> Tuple[List[List[float]], Dict[str, Any]]:
        srv: TetrakratorComputeServer = self.server  # type: ignore[assignment]
        req_b, ws = srv.resolve_worker(backend)
        etype = _ELEM_NAME_TO_CODE[dtype]
        rows_a = len(a_mat)
        cols_a = len(a_mat[0])
        cols_b = len(b_mat[0])
        flat_b = [float(v) for r in b_mat for v in r]
        mbytes = _serialize_onnx_graph(
            f"exousia_matmul_{dtype}",
            [_onnx_node("MatMul", ["x", "w"], ["y"])],
            [_onnx_tensor_typed("w", (cols_a, cols_b), flat_b, elem_type=etype)],
            [_onnx_value_info_2d("x", cols_a, etype)],
            [_onnx_value_info_2d("y", cols_b, etype)],
        )
        mh = hashlib.sha256(mbytes).hexdigest()
        mid = f"mm_{dtype}_{mh[:14]}"
        path = srv.model_dir / f"{mid}.onnx"
        _write_onnx_atomic(path, mbytes)
        strict = (req_b != "zen5_cpu_ort") and (dtype != "float64")
        with srv.state_lock:
            hit = ws.has_loaded_key(mid, mh)
            srv.stats["cache_hits" if hit else "cache_misses"] += 1
        ld = ws.load_model(mid, path, expected_input_dim=cols_a, warmup=(not hit), content_key=mh, strict_native=strict)
        srv.model_registry[mid] = {"model_id": mid, "sha256": mh, "path": str(path), "op": "MatMul", "dtype": dtype}
        enc_a = _encode_tensor([v for r in a_mat for v in r], [rows_a, cols_a], dtype)
        r = ws.run_raw(mid, {"x": enc_a})
        _sh, out_dt, out_flat = _decode_tensor(r["outputs"]["y"])
        out_2d = [out_flat[i * cols_b : (i + 1) * cols_b] for i in range(rows_a)]
        fb = bool(ld.get("fallback_possible"))
        actual_b, hw_target = srv.derive_observed_attribution(ws, r["active_providers"], fb)
        return out_2d, {
            "requested_backend": req_b,
            "actual_backend": actual_b,
            "hardware_target": hw_target,
            "dtype": out_dt,
            "model_sha256": mh,
            "kernel_ms": r["kernel_ms"],
            "active_providers": r["active_providers"],
            "cache_hit": hit,
            "fallback": fb,
        }

    def _run_compute_operation(self, body: Dict[str, Any]) -> Tuple[Any, str, Dict[str, Any], Dict[str, Any]]:
        srv: TetrakratorComputeServer = self.server  # type: ignore[assignment]
        op = str(body.get("op") or "Identity")
        req_b, ws = srv.resolve_worker(body.get("backend") or "radeon_dml1")

        if op == "Identity":
            values = body.get("values") or [1.0, 2.0, 3.0, 4.0]
            dtype = str(body.get("dtype") or "float32")
            if dtype not in _ELEM_NAME_TO_CODE:
                raise ValueError(f"Unsupported dtype: {dtype!r}")
            etype = _ELEM_NAME_TO_CODE[dtype]
            mbytes = _serialize_onnx_graph(
                f"exec_id_{dtype}",
                [_onnx_node("Identity", ["x"], ["y"])],
                [],
                [_onnx_value_info_2d("x", len(values), etype)],
                [_onnx_value_info_2d("y", len(values), etype)],
            )
            mh = hashlib.sha256(mbytes).hexdigest()
            mid = f"exec_id_{dtype}_{mh[:12]}"
            mp = srv.model_dir / f"{mid}.onnx"
            _write_onnx_atomic(mp, mbytes)
            strict = (req_b != "zen5_cpu_ort") and (dtype != "float64")
            ld = ws.load_model(mid, mp, strict_native=strict, content_key=mh)
            r = ws.run_raw(mid, {"x": _encode_tensor(values, [1, len(values)], dtype)})
            _sh, out_dt, out_vals = _decode_tensor(r["outputs"]["y"])
            expected = ref_identity(values, out_dt)
            contract = verify_numerical_contract(out_dt, out_vals, expected)
            fb = bool(ld.get("fallback_possible"))
            actual_b, hw = srv.derive_observed_attribution(ws, r["active_providers"], fb)
            meta = {
                "op": "Identity",
                "requested_backend": req_b,
                "actual_backend": actual_b,
                "hardware_target": hw,
                "active_providers": r["active_providers"],
                "fallback": fb,
                "dtype": out_dt,
                "input_obj": values,
                "model_sha256": mh,
                "kernel_ms": r["kernel_ms"],
                "replay_spec": {"kind": "identity", "values": values, "dtype": dtype, "backend": req_b},
            }
            return out_vals, out_dt, contract, meta

        if op == "MatMul":
            a = body.get("a") or [[2.0, 4.0, 1.5, -1.0]]
            b = body.get("b") or [[1.0, 2.0], [0.5, -1.0], [2.0, 0.0], [0.0, 3.0]]
            dtype = str(body.get("dtype") or "float32")
            out_2d, meta_mm = self._run_matmul_op(a, b, req_b, dtype=dtype)
            exp_2d = ref_matmul(a, b, meta_mm["dtype"])
            contract = verify_numerical_contract(
                meta_mm["dtype"],
                [v for row in out_2d for v in row],
                [v for row in exp_2d for v in row],
            )
            meta_mm.update({"op": "MatMul", "input_obj": {"a": a, "b": b}, "replay_spec": None})
            return out_2d, meta_mm["dtype"], contract, meta_mm

        if op == "Add":
            items = body.get("items") or [[1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 4.0, 5.0]]
            bias = body.get("bias") or [1.0] * len(items[0])
            dtype = str(body.get("dtype") or "float32")
            if dtype not in _ELEM_NAME_TO_CODE or dtype == "bool":
                raise ValueError(f"Add unsupported for dtype={dtype!r}")
            etype = _ELEM_NAME_TO_CODE[dtype]
            ncols = len(items[0])
            mbytes = _serialize_onnx_graph(
                f"exec_add_{dtype}",
                [_onnx_node("Add", ["x", "c"], ["y"])],
                [_onnx_tensor_typed("c", (1, ncols), bias, elem_type=etype)],
                [_onnx_value_info_2d("x", ncols, etype)],
                [_onnx_value_info_2d("y", ncols, etype)],
            )
            mh = hashlib.sha256(mbytes).hexdigest()
            mid = f"exec_add_{dtype}_{mh[:12]}"
            mp = srv.model_dir / f"{mid}.onnx"
            _write_onnx_atomic(mp, mbytes)
            strict = (req_b != "zen5_cpu_ort") and (dtype != "float64")
            ld = ws.load_model(mid, mp, strict_native=strict, content_key=mh)
            flat = [v for row in items for v in row]
            r = ws.run_raw(mid, {"x": _encode_tensor(flat, [len(items), ncols], dtype)})
            _sh, out_dt, out_flat = _decode_tensor(r["outputs"]["y"])
            exp_rows = ref_add_rows(items, bias, out_dt)
            contract = verify_numerical_contract(out_dt, out_flat, [v for row in exp_rows for v in row])
            out_rows = [out_flat[i * ncols : (i + 1) * ncols] for i in range(len(items))]
            fb = bool(ld.get("fallback_possible"))
            actual_b, hw = srv.derive_observed_attribution(ws, r["active_providers"], fb)
            meta = {
                "op": "Add",
                "requested_backend": req_b,
                "actual_backend": actual_b,
                "hardware_target": hw,
                "active_providers": r["active_providers"],
                "fallback": fb,
                "dtype": out_dt,
                "input_obj": {"items": items, "bias": bias},
                "model_sha256": mh,
                "kernel_ms": r["kernel_ms"],
                "replay_spec": None,
            }
            return out_rows, out_dt, contract, meta

        if op == "ReduceSum":
            values = body.get("values") or [1.25, 2.5, -0.75, 3.0]
            dtype = str(body.get("dtype") or "float32")
            if dtype not in _ELEM_NAME_TO_CODE or dtype == "bool":
                raise ValueError(f"ReduceSum unsupported for dtype={dtype!r}")
            etype = _ELEM_NAME_TO_CODE[dtype]
            mbytes = _serialize_onnx_graph(
                f"exec_rsum_{dtype}",
                [_onnx_node_attrs("ReduceSum", ["x", "axes"], ["y"], [_onnx_attr_int("keepdims", 1)])],
                [_onnx_tensor_typed("axes", (1,), [1], elem_type=7)],
                [_onnx_value_info_2d("x", len(values), etype)],
                [_onnx_value_info_2d("y", 1, etype)],
            )
            mh = hashlib.sha256(mbytes).hexdigest()
            mid = f"exec_rsum_{dtype}_{mh[:12]}"
            mp = srv.model_dir / f"{mid}.onnx"
            _write_onnx_atomic(mp, mbytes)
            strict = (req_b != "zen5_cpu_ort") and (dtype != "float64")
            ld = ws.load_model(mid, mp, strict_native=strict, content_key=mh)
            r = ws.run_raw(mid, {"x": _encode_tensor(values, [1, len(values)], dtype)})
            _sh, out_dt, out_vals = _decode_tensor(r["outputs"]["y"])
            expected = ref_reduce_sum([values], out_dt)
            contract = verify_numerical_contract(out_dt, out_vals, expected)
            fb = bool(ld.get("fallback_possible"))
            actual_b, hw = srv.derive_observed_attribution(ws, r["active_providers"], fb)
            meta = {
                "op": "ReduceSum",
                "requested_backend": req_b,
                "actual_backend": actual_b,
                "hardware_target": hw,
                "active_providers": r["active_providers"],
                "fallback": fb,
                "dtype": out_dt,
                "input_obj": values,
                "model_sha256": mh,
                "kernel_ms": r["kernel_ms"],
                "replay_spec": None,
            }
            return out_vals, out_dt, contract, meta

        if op == "Cast":
            values = body.get("values") or [1.5, -2.0, 0.5, 8.0]
            src_dt = str(body.get("from_dtype") or body.get("dtype") or "float32")
            dst_dt = str(body.get("to_dtype") or "float16")
            if src_dt not in _ELEM_NAME_TO_CODE or dst_dt not in _ELEM_NAME_TO_CODE:
                raise ValueError(f"Unsupported Cast dtypes: {src_dt!r} -> {dst_dt!r}")
            mbytes = _serialize_onnx_graph(
                f"exec_cast_{src_dt}_{dst_dt}",
                [_onnx_node_attrs("Cast", ["x"], ["y"], [_onnx_attr_int("to", _ELEM_NAME_TO_CODE[dst_dt])])],
                [],
                [_onnx_value_info_2d("x", len(values), _ELEM_NAME_TO_CODE[src_dt])],
                [_onnx_value_info_2d("y", len(values), _ELEM_NAME_TO_CODE[dst_dt])],
            )
            mh = hashlib.sha256(mbytes).hexdigest()
            mid = f"exec_cast_{src_dt}_{dst_dt}_{mh[:10]}"
            mp = srv.model_dir / f"{mid}.onnx"
            _write_onnx_atomic(mp, mbytes)
            strict = (req_b != "zen5_cpu_ort") and ("float64" not in (src_dt, dst_dt))
            ld = ws.load_model(mid, mp, strict_native=strict, content_key=mh)
            r = ws.run_raw(mid, {"x": _encode_tensor(values, [1, len(values)], src_dt)})
            _sh, out_dt, out_vals = _decode_tensor(r["outputs"]["y"])
            expected = ref_cast(values, src_dt, dst_dt)
            contract = verify_numerical_contract(out_dt, out_vals, expected)
            fb = bool(ld.get("fallback_possible"))
            actual_b, hw = srv.derive_observed_attribution(ws, r["active_providers"], fb)
            meta = {
                "op": "Cast",
                "requested_backend": req_b,
                "actual_backend": actual_b,
                "hardware_target": hw,
                "active_providers": r["active_providers"],
                "fallback": fb,
                "dtype": out_dt,
                "input_obj": {"values": values, "from_dtype": src_dt, "to_dtype": dst_dt},
                "model_sha256": mh,
                "kernel_ms": r["kernel_ms"],
                "replay_spec": None,
            }
            return out_vals, out_dt, contract, meta

        raise ValueError(f"Unsupported compute op: {op!r}; supported=['Identity', 'MatMul', 'Add', 'ReduceSum', 'Cast']")

    def _handle_quantum_route(self, path: str, body: Dict[str, Any], repo_root: Path) -> Tuple[Dict[str, Any], str]:
        if path == "/v1/quantum/stabilize":
            if "matrix" not in body:
                raise ValueError("Missing required field 'matrix'")
            stab, pre_d, post_d, iters = stabilize_unitary_polar(
                body["matrix"],
                max_pre_defect=float(body.get("max_pre_defect", 1e-2)),
                max_iters=int(body.get("max_iters", 40)),
                tol=float(body.get("tol", 1e-14)),
            )
            return {
                "pre_defect": pre_d,
                "post_defect": post_d,
                "iterations": iters,
                "stabilized": encode_complex_matrix(stab),
            }, "QuantumPolarStabilize"

        if path == "/v1/quantum/circuit":
            ops = body.get("ops", body.get("gates"))
            if ops is None:
                raise ValueError("Missing required field 'ops'")
            nq = body.get("num_qubits", 1)
            res = simulate_quantum_circuit(
                nq,
                ops,
                stabilize_every=body.get("stabilize_every", 16),
                max_pre_defect=float(body.get("max_pre_defect", 1e-2)),
                max_norm_drift=float(body.get("max_norm_drift", 1e-9)),
            )
            return res, "QuantumCircuit"

        if path == "/v1/quantum/fhn":
            res = integrate_fhn_rk4(
                steps=body.get("steps", 100),
                dt=body.get("dt", 0.05),
                i_ext=body.get("i_ext", 0.5),
                a=body.get("a", 0.7),
                b=body.get("b", 0.8),
                tau=body.get("tau", 12.5),
                v0=body.get("v0", -1.0),
                w0=body.get("w0", -0.5),
                stiff_adaptive=bool(body.get("stiff_adaptive", True)),
                max_local_err=float(body.get("max_local_err", 1e-3)),
            )
            return res, "FhnRk4"

        if path == "/v1/quantum/density":
            if "rho" not in body:
                raise ValueError("Missing required field 'rho'")
            if "channel" in body and body["channel"] is not None:
                if "p" not in body:
                    raise ValueError("Field 'p' is required when 'channel' is specified")
                res = apply_kraus_channel(body["rho"], str(body["channel"]), body["p"])
            else:
                res = stabilize_density_matrix(
                    body["rho"],
                    max_pre_herm_err=float(body.get("max_pre_herm_err", 1e-2)),
                    max_pre_trace_err=float(body.get("max_pre_trace_err", 1e-2)),
                    max_neg_eig=float(body.get("max_neg_eig", 1e-2)),
                )
            return res, "QuantumDensityStabilize"

        if path == "/v1/quantum/tableau":
            if body.get("parity_check"):
                res = verify_clifford_chp_parity(repo_root)
                if not res.get("passed"):
                    raise ValueError(f"CHP differential parity failed: {res.get('mismatches')}")
                return res, "QuantumChpParity"
            if "qasm" not in body:
                raise ValueError("Missing required field 'qasm' (or set parity_check=true)")
            chp_res = run_chp_tableau_qasm(body["qasm"], seed=body.get("seed", 42), repo_root=repo_root)
            if not chp_res.get("ok"):
                raise ValueError(str(chp_res.get("error") or "CHP tableau rejected circuit"))
            return chp_res, "QuantumChpTableau"

        raise ValueError(f"Unsupported quantum route {path!r}")

    def _dispatch(self, method: str) -> None:
        srv: TetrakratorComputeServer = self.server  # type: ignore[assignment]
        deadline_m = time.monotonic() + float(getattr(srv, "request_deadline_s", 30.0))
        try:
            self._validate_host_and_origin()
        except ForbiddenHeaderError as exc:
            self._send_json(HTTPStatus.FORBIDDEN, {"ok": False, "error": redact_secrets(str(exc)), "code": 403})
            return

        path = self.path.split("?", 1)[0]
        if path == "/openapi.json" and method == "GET":
            self._send_json(HTTPStatus.OK, srv.openapi_doc)
            return

        route_key = "/v1/receipts/{id}" if (method == "GET" and path.startswith("/v1/receipts/")) else path
        if (method, route_key) not in _ROUTE_ACTION_MAP:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": redact_secrets(f"unknown endpoint {method} {path}")})
            return

        try:
            body = self._read_body_json(deadline_monotonic=deadline_m) if method == "POST" else {}
            if method == "POST":
                validate_route_body_schema(route_key, body)
        except RequestTimeoutError as exc:
            self._send_json(HTTPStatus.REQUEST_TIMEOUT, {"ok": False, "error": redact_secrets(str(exc)), "code": 408})
            return
        except PayloadTooLargeError as exc:
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"ok": False, "error": "payload_too_large", "detail": redact_secrets(str(exc)), "code": 413})
            return
        except UnsupportedMediaTypeError as exc:
            self._send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"ok": False, "error": redact_secrets(str(exc)), "code": 415})
            return
        except (IncompleteBodyError, ValueError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": redact_secrets(f"invalid JSON body: {exc}")})
            return

        if not srv.inflight_sem.acquire(blocking=False):
            self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"ok": False, "error": "server_saturated_503", "code": 503})
            return

        t0 = time.perf_counter()
        try:
            subj = self._authorize_request(method, route_key, body)
            if subj is None:
                return
            with srv.state_lock:
                srv.stats["requests_total"] += 1

            # --- GET endpoints ---
            if method == "GET":
                if path == "/v1/silicon/topology":
                    self._send_json(HTTPStatus.OK, {"ok": True, "topology": discover_quad_silicon_topology(srv.repo_root)})
                    return
                if path == "/v1/silicon/capabilities":
                    self._send_json(HTTPStatus.OK, {"ok": True, "capabilities": srv.operator_matrix.get("backend_summaries") or {}, "wire_dtypes": srv.operator_matrix.get("wire_dtypes") or []})
                    return
                if path == "/v1/silicon/telemetry":
                    self._send_json(HTTPStatus.OK, {"ok": True, "rtx5070": sample_rtx5070_guard_telemetry(), "xdna2_npu": sample_xdna2_npu_contexts()})
                    return
                if path == "/v1/silicon/contention":
                    f_pids = [os.getpid()]
                    if srv.dml_worker is not None and getattr(srv.dml_worker, "_proc", None) is not None:
                        f_pids.append(srv.dml_worker._proc.pid)
                    chk = verify_zero_rtx5070_contention(lambda: {"ok": True}, forbidden_pids=tuple(f_pids))
                    self._send_json(HTTPStatus.OK, {"ok": True, "zero_contention_ok": chk["zero_contention_ok"], "forbidden_on_rtx5070": chk["forbidden_on_rtx5070"]})
                    return
                if path == "/v1/silicon/health":
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "cpu_worker": srv.cpu_worker.ping() if srv.cpu_worker is not None else {"status": "disabled"},
                            "radeon_dml_worker": srv.dml_worker.ping() if srv.dml_worker is not None else {"status": "disabled"},
                        },
                    )
                    return
                if path == "/v1/cache/statistics":
                    with srv.state_lock:
                        st = dict(srv.stats)
                        reg_n = len(srv.model_registry)
                    self._send_json(HTTPStatus.OK, {"ok": True, "stats": st, "registered_models": reg_n})
                    return
                if path == "/v1/models/capabilities":
                    with srv.state_lock:
                        mods = list(srv.model_registry.values())
                    self._send_json(HTTPStatus.OK, {"ok": True, "models": mods, "operator_summaries": srv.operator_matrix.get("backend_summaries") or {}})
                    return
                if path.startswith("/v1/receipts/"):
                    rid = path.split("/v1/receipts/", 1)[1]
                    rec = srv.receipt_store.get(rid)
                    if rec is None:
                        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"receipt not found: {rid}"})
                        return
                    self._send_json(HTTPStatus.OK, {"ok": True, "receipt": rec})
                    return
                if path == "/v1/benchmark/results":
                    self._send_json(HTTPStatus.OK, {"ok": True, "benchmark": srv.metron_report})
                    return

            # --- POST endpoints ---
            if path in ("/v1/compute/execute", "/v1/compute/verified"):
                out_obj, out_dt, contract, meta = self._run_compute_operation(body)
                if not contract["passed"]:
                    raise NumericalContractError(
                        f"Verified execution numerical contract failed ({meta['op']}): {contract['reason']}",
                        contract,
                    )
                rcpt = srv.sign_execution_receipt(
                    requested_backend=meta["requested_backend"],
                    actual_backend=meta["actual_backend"],
                    hardware_target=meta["hardware_target"],
                    active_providers=meta["active_providers"],
                    fallback_detected=meta["fallback"],
                    dtype=out_dt,
                    input_obj=meta["input_obj"],
                    output_obj=out_obj,
                    model_sha256=meta["model_sha256"],
                    op_name=meta["op"],
                    reference_backend=str(contract["reference_backend"]),
                    max_abs_diff=float(contract["max_abs_diff"]),
                    max_rel_diff=float(contract["max_rel_diff"]),
                    max_ulp_diff=int(contract["max_ulp_diff"]),
                    tolerance_passed=True,
                    kernel_ms=meta["kernel_ms"],
                    total_ms=round((time.perf_counter() - t0) * 1000.0, 4),
                    replay_spec=meta.get("replay_spec"),
                )
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "op": meta["op"],
                        "dtype": out_dt,
                        "result": out_obj,
                        "parity_ok": True,
                        "numerical_contract": contract,
                        "receipt": rcpt,
                    },
                )
                return

            if path == "/v1/compute/batch":
                items = body.get("items") or [[1.0, 2.0, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0]]
                bias = [1.0, 1.0, 1.0, 1.0]
                mbytes = _serialize_onnx_graph(
                    "batch_add",
                    [_onnx_node("Add", ["x", "c"], ["y"])],
                    [_onnx_tensor_typed("c", (1, 4), bias, elem_type=1)],
                    [_onnx_value_info_2d("x", 4, 1)],
                    [_onnx_value_info_2d("y", 4, 1)],
                )
                mh = hashlib.sha256(mbytes).hexdigest()
                mp = srv.model_dir / f"b_{mh[:12]}.onnx"
                _write_onnx_atomic(mp, mbytes)
                ld = srv.dml_worker.load_model(f"b_{mh[:12]}", mp, strict_native=True, content_key=mh)
                flat = [float(v) for row in items for v in row]
                r = srv.dml_worker.run_raw(f"b_{mh[:12]}", {"x": _encode_tensor(flat, [len(items), 4], "float32")})
                _sh, _dt, out_flat = _decode_tensor(r["outputs"]["y"])
                out_rows = [out_flat[i * 4 : (i + 1) * 4] for i in range(len(items))]
                exp_rows = ref_add_rows(items, bias, "float32")
                contract = verify_numerical_contract("float32", out_flat, [v for row in exp_rows for v in row])
                if not contract["passed"]:
                    raise NumericalContractError(f"Batch numerical contract failed: {contract['reason']}", contract)
                fb = bool(ld.get("fallback_possible"))
                actual_b, hw = srv.derive_observed_attribution(srv.dml_worker, r["active_providers"], fb)
                rcpt = srv.sign_execution_receipt(
                    requested_backend="radeon_dml1",
                    actual_backend=actual_b,
                    hardware_target=hw,
                    active_providers=r["active_providers"],
                    fallback_detected=fb,
                    dtype="float32",
                    input_obj=items,
                    output_obj=out_rows,
                    model_sha256=mh,
                    op_name="Add",
                    reference_backend=str(contract["reference_backend"]),
                    max_abs_diff=float(contract["max_abs_diff"]),
                    max_rel_diff=float(contract["max_rel_diff"]),
                    max_ulp_diff=int(contract["max_ulp_diff"]),
                    tolerance_passed=True,
                    kernel_ms=r["kernel_ms"],
                    total_ms=round((time.perf_counter() - t0) * 1000.0, 4),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "outputs": out_rows, "numerical_contract": contract, "receipt": rcpt})
                return

            if path in ("/v1/compute/race", "/v1/compute/consensus"):
                a = body.get("a") or [[1.0, 2.0, 3.0, 4.0]]
                b = body.get("b") or [[1.0, 0.0], [0.0, 1.0], [2.0, -1.0], [0.5, 0.5]]
                out_cpu, m_cpu = self._run_matmul_op(a, b, "zen5_cpu_ort")
                out_dml, m_dml = self._run_matmul_op(a, b, "radeon_dml1")
                flat_cpu = [v for r in out_cpu for v in r]
                flat_dml = [v for r in out_dml for v in r]
                exp_2d = ref_matmul(a, b, "float32")
                exp_flat = [v for r in exp_2d for v in r]
                cpu_contract = verify_numerical_contract("float32", flat_cpu, exp_flat)
                dml_contract = verify_numerical_contract("float32", flat_dml, exp_flat)
                agree, mad, mrd, mulp = _compare_outputs("float32", flat_dml, flat_cpu, atol=1e-5)
                all_ok = bool(cpu_contract["passed"]) and bool(dml_contract["passed"]) and bool(agree)
                if not all_ok:
                    raise NumericalContractError(
                        f"Consensus numerical contract failed: cpu={cpu_contract['reason']} dml={dml_contract['reason']}",
                        dml_contract,
                    )
                rcpt = srv.sign_execution_receipt(
                    requested_backend="race_cpu_dml",
                    actual_backend=f"{m_dml['actual_backend']}+{m_cpu['actual_backend']}",
                    hardware_target=f"{m_cpu['hardware_target']} + {m_dml['hardware_target']}",
                    active_providers=m_dml["active_providers"],
                    fallback_detected=m_dml["fallback"],
                    dtype="float32",
                    input_obj={"a": a, "b": b},
                    output_obj=out_dml,
                    model_sha256=m_dml["model_sha256"],
                    op_name="MatMulConsensus",
                    reference_backend=str(dml_contract["reference_backend"]),
                    max_abs_diff=mad,
                    max_rel_diff=mrd,
                    max_ulp_diff=mulp,
                    tolerance_passed=True,
                    kernel_ms=m_dml["kernel_ms"],
                    total_ms=round((time.perf_counter() - t0) * 1000.0, 4),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "consensus_ok": all_ok, "max_abs_diff": mad, "cpu_ms": m_cpu["kernel_ms"], "dml_ms": m_dml["kernel_ms"], "outputs": out_dml, "receipt": rcpt})
                return

            if path == "/v1/tensor/validate":
                vals = body.get("values") or [1.0, 2.0]
                shape = body.get("shape") or [1, len(vals)]
                dtype = str(body.get("dtype") or "float32")
                enc = _encode_tensor(vals, shape, dtype)
                self._send_json(HTTPStatus.OK, {"ok": True, "validated": {"shape": enc["shape"], "dtype": enc["dtype"]}})
                return

            if path == "/v1/tensor/cast":
                vals = body.get("values") or [1.0, -2.0, 3.5, 4.0]
                src_dt = str(body.get("from_dtype") or "float32")
                dst_dt = str(body.get("to_dtype") or "float16")
                mbytes = _serialize_onnx_graph(
                    "exousia_cast",
                    [_onnx_node_attrs("Cast", ["x"], ["y"], [_onnx_attr_int("to", _ELEM_NAME_TO_CODE[dst_dt])])],
                    [],
                    [_onnx_value_info_2d("x", len(vals), _ELEM_NAME_TO_CODE[src_dt])],
                    [_onnx_value_info_2d("y", len(values := vals), _ELEM_NAME_TO_CODE[dst_dt])],
                )
                mh = hashlib.sha256(mbytes).hexdigest()
                mp = srv.model_dir / f"cast_{mh[:12]}.onnx"
                _write_onnx_atomic(mp, mbytes)
                ld = srv.dml_worker.load_model(f"cast_{mh[:12]}", mp, strict_native=True, content_key=mh)
                r = srv.dml_worker.run_raw(f"cast_{mh[:12]}", {"x": _encode_tensor(values, [1, len(values)], src_dt)})
                _sh, out_dt, out_vals = _decode_tensor(r["outputs"]["y"])
                expected = ref_cast(values, src_dt, dst_dt)
                contract = verify_numerical_contract(out_dt, out_vals, expected)
                if not contract["passed"]:
                    raise NumericalContractError(f"Cast numerical contract failed: {contract['reason']}", contract)
                fb = bool(ld.get("fallback_possible"))
                actual_b, hw = srv.derive_observed_attribution(srv.dml_worker, r["active_providers"], fb)
                rcpt = srv.sign_execution_receipt(
                    requested_backend="radeon_dml1",
                    actual_backend=actual_b,
                    hardware_target=hw,
                    active_providers=r["active_providers"],
                    fallback_detected=fb,
                    dtype=out_dt,
                    input_obj=values,
                    output_obj=out_vals,
                    model_sha256=mh,
                    op_name="Cast",
                    reference_backend=str(contract["reference_backend"]),
                    max_abs_diff=float(contract["max_abs_diff"]),
                    max_rel_diff=float(contract["max_rel_diff"]),
                    max_ulp_diff=int(contract["max_ulp_diff"]),
                    tolerance_passed=True,
                    kernel_ms=r["kernel_ms"],
                    total_ms=round((time.perf_counter() - t0) * 1000.0, 4),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "dtype": out_dt, "values": out_vals, "numerical_contract": contract, "receipt": rcpt})
                return

            if path == "/v1/tensor/matmul":
                a = body.get("a") or [[2.0, 4.0, 1.5, -1.0]]
                b = body.get("b") or [[1.0, 2.0], [0.5, -1.0], [2.0, 0.0], [0.0, 3.0]]
                req_b = str(body.get("backend") or "radeon_dml1")
                out_dml, meta = self._run_matmul_op(a, b, req_b)
                exp_2d = ref_matmul(a, b, "float32")
                contract = verify_numerical_contract("float32", [v for r in out_dml for v in r], [v for r in exp_2d for v in r])
                if not contract["passed"]:
                    raise NumericalContractError(f"MatMul numerical contract failed: {contract['reason']}", contract)
                rcpt = srv.sign_execution_receipt(
                    requested_backend=meta["requested_backend"],
                    actual_backend=meta["actual_backend"],
                    hardware_target=meta["hardware_target"],
                    active_providers=meta["active_providers"],
                    fallback_detected=meta["fallback"],
                    dtype="float32",
                    input_obj={"a": a, "b": b},
                    output_obj=out_dml,
                    model_sha256=meta["model_sha256"],
                    op_name="MatMul",
                    reference_backend=str(contract["reference_backend"]),
                    max_abs_diff=float(contract["max_abs_diff"]),
                    max_rel_diff=float(contract["max_rel_diff"]),
                    max_ulp_diff=int(contract["max_ulp_diff"]),
                    tolerance_passed=True,
                    kernel_ms=meta["kernel_ms"],
                    total_ms=round((time.perf_counter() - t0) * 1000.0, 4),
                    cache_hit=meta["cache_hit"],
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "output": out_dml, "numerical_contract": contract, "receipt": rcpt})
                return

            if path == "/v1/tensor/reduce":
                vals = body.get("values") or [1.25, 2.5, -0.75, 3.0]
                mbytes = _serialize_onnx_graph(
                    "exousia_rsum",
                    [_onnx_node_attrs("ReduceSum", ["x", "axes"], ["y"], [_onnx_attr_int("keepdims", 1)])],
                    [_onnx_tensor_typed("axes", (1,), [1], elem_type=7)],
                    [_onnx_value_info_2d("x", len(vals), 1)],
                    [_onnx_value_info_2d("y", 1, 1)],
                )
                mh = hashlib.sha256(mbytes).hexdigest()
                mp = srv.model_dir / f"rsum_{mh[:12]}.onnx"
                _write_onnx_atomic(mp, mbytes)
                ld = srv.dml_worker.load_model(f"rsum_{mh[:12]}", mp, strict_native=True, content_key=mh)
                r = srv.dml_worker.run_raw(f"rsum_{mh[:12]}", {"x": _encode_tensor(vals, [1, len(vals)], "float32")})
                _sh, _dt, out_vals = _decode_tensor(r["outputs"]["y"])
                exp_sum = ref_reduce_sum([vals], "float32")
                contract = verify_numerical_contract("float32", out_vals, exp_sum)
                if not contract["passed"]:
                    raise NumericalContractError(f"ReduceSum numerical contract failed: {contract['reason']}", contract)
                fb = bool(ld.get("fallback_possible"))
                actual_b, hw = srv.derive_observed_attribution(srv.dml_worker, r["active_providers"], fb)
                rcpt = srv.sign_execution_receipt(
                    requested_backend="radeon_dml1",
                    actual_backend=actual_b,
                    hardware_target=hw,
                    active_providers=r["active_providers"],
                    fallback_detected=fb,
                    dtype="float32",
                    input_obj=vals,
                    output_obj=out_vals,
                    model_sha256=mh,
                    op_name="ReduceSum",
                    reference_backend=str(contract["reference_backend"]),
                    max_abs_diff=float(contract["max_abs_diff"]),
                    max_rel_diff=float(contract["max_rel_diff"]),
                    max_ulp_diff=int(contract["max_ulp_diff"]),
                    tolerance_passed=True,
                    kernel_ms=r["kernel_ms"],
                    total_ms=round((time.perf_counter() - t0) * 1000.0, 4),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "sum": out_vals[0], "numerical_contract": contract, "receipt": rcpt})
                return

            if path == "/v1/tensor/topk":
                scores_mat = body.get("scores") or [[0.1, 0.9, 0.4, 0.8]]
                top_k = _checked_pos_int(body.get("top_k", 2), "top_k")
                mbytes = _serialize_onnx_graph(
                    "exousia_topk_id",
                    [_onnx_node("Add", ["x", "z"], ["scores"])],
                    [_onnx_tensor_typed("z", (1, len(scores_mat[0])), [0.0] * len(scores_mat[0]), elem_type=1)],
                    [_onnx_value_info_2d("x", len(scores_mat[0]), 1)],
                    [_onnx_value_info_2d("scores", len(scores_mat[0]), 1)],
                )
                mh = hashlib.sha256(mbytes).hexdigest()
                mp = srv.model_dir / f"tk_{mh[:12]}.onnx"
                _write_onnx_atomic(mp, mbytes)
                ld = srv.dml_worker.load_model(f"tk_{mh[:12]}", mp, strict_native=True, content_key=mh)
                r = srv.dml_worker._rpc({
                    "op": "run", "model_id": f"tk_{mh[:12]}",
                    "inputs": {"x": _encode_tensor([float(v) for row in scores_mat for v in row], [len(scores_mat), len(scores_mat[0])], "float32")},
                    "top_k": top_k, "return_full_scores": False,
                })
                exp_idx, exp_sc = ref_topk(scores_mat, top_k)
                idx_ok = (r["topk_indices"] == exp_idx)
                sc_contract = verify_numerical_contract("float32", [v for row in r["topk_scores"] for v in row], [v for row in exp_sc for v in row])
                if not (idx_ok and sc_contract["passed"]):
                    raise NumericalContractError(f"TopK verification failed: idx_ok={idx_ok} {sc_contract['reason']}", sc_contract)
                fb = bool(ld.get("fallback_possible"))
                actual_b, hw = srv.derive_observed_attribution(srv.dml_worker, r["active_providers"], fb)
                rcpt = srv.sign_execution_receipt(
                    requested_backend="radeon_dml1",
                    actual_backend=actual_b,
                    hardware_target=hw,
                    active_providers=r["active_providers"],
                    fallback_detected=fb,
                    dtype="float32",
                    input_obj=scores_mat,
                    output_obj=r["topk_indices"],
                    model_sha256=mh,
                    op_name="TopK",
                    reference_backend=str(sc_contract["reference_backend"]),
                    max_abs_diff=float(sc_contract["max_abs_diff"]),
                    max_rel_diff=float(sc_contract["max_rel_diff"]),
                    max_ulp_diff=int(sc_contract["max_ulp_diff"]),
                    tolerance_passed=True,
                    kernel_ms=r["kernel_ms"],
                    total_ms=round((time.perf_counter() - t0) * 1000.0, 4),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "topk_indices": r["topk_indices"], "topk_scores": r["topk_scores"], "numerical_contract": sc_contract, "receipt": rcpt})
                return

            if path == "/v1/rag/retrieve":
                queries = body.get("queries") or [[1.0, 0.0, 0.0, 0.0]]
                corpus = body.get("corpus") or [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]]
                top_k = _checked_pos_int(body.get("top_k", 2), "top_k")
                ap_def = {"weights_vec": [0.5] * 8, "bias_val": -1.0, "temperature_val": 1.0, "shrinkage_val": 0.0, "base_rate_val": 0.5}
                res = offload_rag_retrieve_and_score(queries, [[0.5] * 8], corpus, ap_def, top_k=top_k, worker=srv.dml_worker, work_dir=srv.model_dir)
                tol_ok = (res["topk_exact_match_rate"] == 1.0) and (float(res["max_cosine_abs_diff"]) <= 1e-4)
                if not tol_ok:
                    raise NumericalContractError("RAG retrieve numerical verification failed", {"passed": False, "max_abs_diff": res["max_cosine_abs_diff"]})
                actual_b, hw = srv.derive_observed_attribution(srv.dml_worker, res["active_providers"], False)
                rcpt = srv.sign_execution_receipt(
                    requested_backend="radeon_dml1",
                    actual_backend=actual_b,
                    hardware_target=hw,
                    active_providers=res["active_providers"],
                    fallback_detected=False,
                    dtype="float32",
                    input_obj=queries,
                    output_obj=res["topk_indices"],
                    op_name="CosineRetrieve",
                    reference_backend="python_exact_cosine_f64",
                    max_abs_diff=res["max_cosine_abs_diff"],
                    tolerance_passed=True,
                    kernel_ms=res["cos_kernel_ms"],
                    total_ms=res["wall_ms"],
                    cache_hit=res["cos_cache_hit"],
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "topk_indices": res["topk_indices"], "topk_scores": res["topk_scores"], "receipt": rcpt})
                return

            if path == "/v1/rag/score":
                signals = body.get("signals") or [[0.5] * 8]
                ap_p = body.get("aporia_params") or {"weights_vec": [0.5] * 8, "bias_val": -1.0, "temperature_val": 1.0, "shrinkage_val": 0.0, "base_rate_val": 0.5}
                ap_onnx = export_aporia_v5_batch_onnx(
                    ap_p["weights_vec"], ap_p["bias_val"], ap_p["temperature_val"], ap_p["shrinkage_val"], ap_p["base_rate_val"],
                    srv.model_dir / "exousia_aporia.onnx",
                )
                mh = _sha256_file(ap_onnx)
                ld = srv.dml_worker.load_model(f"apo_{mh[:12]}", ap_onnx, expected_input_dim=8, strict_native=True, content_key=mh)
                res = srv.dml_worker.score_aporia_batch(f"apo_{mh[:12]}", signals)
                exp_probs = ref_aporia_v5_batch(
                    signals,
                    ap_p["weights_vec"],
                    ap_p["bias_val"],
                    ap_p["temperature_val"],
                    ap_p["shrinkage_val"],
                    ap_p["base_rate_val"],
                )
                contract = verify_numerical_contract("float32", res["probs"], exp_probs)
                if not contract["passed"]:
                    raise NumericalContractError(f"APORIA V5 numerical contract failed: {contract['reason']}", contract)
                fb = bool(ld.get("fallback_possible"))
                actual_b, hw = srv.derive_observed_attribution(srv.dml_worker, res["active_providers"], fb)
                rcpt = srv.sign_execution_receipt(
                    requested_backend="radeon_dml1",
                    actual_backend=actual_b,
                    hardware_target=hw,
                    active_providers=res["active_providers"],
                    fallback_detected=fb,
                    dtype="float32",
                    input_obj=signals,
                    output_obj=res["probs"],
                    model_sha256=mh,
                    op_name="AporiaV5Score",
                    reference_backend=str(contract["reference_backend"]),
                    max_abs_diff=float(contract["max_abs_diff"]),
                    max_rel_diff=float(contract["max_rel_diff"]),
                    max_ulp_diff=int(contract["max_ulp_diff"]),
                    tolerance_passed=True,
                    kernel_ms=res["kernel_ms"],
                    total_ms=round((time.perf_counter() - t0) * 1000.0, 4),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "probs": res["probs"], "numerical_contract": contract, "receipt": rcpt})
                return

            if path == "/v1/rag/fused":
                queries = body.get("queries") or [[1.0, 0.0, 0.0, 0.0]]
                signals = body.get("signals") or [[0.5] * 8]
                corpus = body.get("corpus") or [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]]
                ap_p = body.get("aporia_params") or {"weights_vec": [0.5] * 8, "bias_val": -1.0, "temperature_val": 1.0, "shrinkage_val": 0.0, "base_rate_val": 0.5}
                res = offload_rag_retrieve_and_score(queries, signals, corpus, ap_p, top_k=int(body.get("top_k", 2)), worker=srv.dml_worker, work_dir=srv.model_dir)
                exp_probs = ref_aporia_v5_batch(
                    signals,
                    ap_p["weights_vec"],
                    ap_p["bias_val"],
                    ap_p["temperature_val"],
                    ap_p["shrinkage_val"],
                    ap_p["base_rate_val"],
                )
                contract = verify_numerical_contract("float32", res["probs"], exp_probs)
                tol_ok = (res["topk_exact_match_rate"] == 1.0) and bool(contract["passed"]) and (float(res["max_cosine_abs_diff"]) <= 1e-4)
                if not tol_ok:
                    raise NumericalContractError(f"RAG fused verification failed: {contract['reason']}", contract)
                actual_b, hw = srv.derive_observed_attribution(srv.dml_worker, res["active_providers"], False)
                rcpt = srv.sign_execution_receipt(
                    requested_backend="radeon_dml1",
                    actual_backend=actual_b,
                    hardware_target=hw,
                    active_providers=res["active_providers"],
                    fallback_detected=False,
                    dtype="float32",
                    input_obj={"queries": queries, "signals": signals},
                    output_obj={"topk": res["topk_indices"], "probs": res["probs"]},
                    op_name="RagFused",
                    reference_backend=str(contract["reference_backend"]),
                    max_abs_diff=max(float(res["max_cosine_abs_diff"]), float(contract["max_abs_diff"])),
                    max_rel_diff=float(contract["max_rel_diff"]),
                    max_ulp_diff=int(contract["max_ulp_diff"]),
                    tolerance_passed=True,
                    kernel_ms=res["total_kernel_ms"],
                    total_ms=res["wall_ms"],
                    cache_hit=res["cos_cache_hit"] and res["aporia_cache_hit"],
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res, "numerical_contract": contract, "receipt": rcpt})
                return

            if path == "/v1/cache/verify":
                mid = str(body.get("model_id") or "")
                meta = srv.model_registry.get(mid)
                if meta is None:
                    self._send_json(HTTPStatus.OK, {"ok": True, "verified": False, "reason": "not_registered"})
                    return
                ok = verify_cached_artifact_digest(Path(meta["path"]), meta["sha256"])
                self._send_json(HTTPStatus.OK, {"ok": True, "verified": ok, "model_id": mid, "sha256": meta["sha256"]})
                return

            if path == "/v1/models/register":
                corpus = body.get("corpus") or [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]]
                out_p = srv.model_dir / f"reg_{secrets.token_hex(6)}.onnx"
                export_retrieval_rerank_onnx(corpus, out_p)
                mh = _sha256_file(out_p)
                mid = f"reg_{mh[:16]}"
                final_p = srv.model_dir / f"{mid}.onnx"
                _write_onnx_atomic(final_p, out_p.read_bytes())
                srv.dml_worker.load_model(mid, final_p, expected_input_dim=len(corpus[0]), content_key=mh)
                srv.model_registry[mid] = {"model_id": mid, "sha256": mh, "path": str(final_p), "op": "CosineRetrieval", "dtype": "float32"}
                self._send_json(HTTPStatus.OK, {"ok": True, "model": srv.model_registry[mid]})
                return

            if path == "/v1/receipts/verify":
                rcpt_in = body.get("receipt")
                consume = bool(body.get("consume", False) or body.get("enforce_replay_guard", False))
                trust_store = srv.keyring.export_public_trust_store()
                if consume:
                    vres = srv.durable_consumer.consume(rcpt_in, trust_store=trust_store)
                else:
                    vres = verify_compute_receipt(rcpt_in, trust_store=trust_store)
                self._send_json(HTTPStatus.OK, {"ok": True, "stateless_verify": not consume, **vres})
                return

            if path == "/v1/receipts/replay":
                rid = str(body.get("receipt_id") or "")
                spec = srv.replay_payloads.get(rid)
                orig = srv.receipt_store.get(rid)
                if spec is None or orig is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"replay payload missing for {rid}"})
                    return
                vals = spec["values"]
                dtype = spec["dtype"]
                mbytes = _serialize_onnx_graph(
                    f"replay_{dtype}",
                    [_onnx_node("Identity", ["x"], ["y"])],
                    [],
                    [_onnx_value_info_2d("x", len(vals), _ELEM_NAME_TO_CODE[dtype])],
                    [_onnx_value_info_2d("y", len(vals), _ELEM_NAME_TO_CODE[dtype])],
                )
                mh = hashlib.sha256(mbytes).hexdigest()
                mp = srv.model_dir / f"rep_{mh[:12]}.onnx"
                _write_onnx_atomic(mp, mbytes)
                srv.dml_worker.load_model(f"rep_{mh[:12]}", mp, content_key=mh)
                r = srv.dml_worker.run_raw(f"rep_{mh[:12]}", {"x": _encode_tensor(vals, [1, len(vals)], dtype)})
                _sh, _dt, out_vals = _decode_tensor(r["outputs"]["y"])
                re_hash = sha256_canonical_json(out_vals)
                match_ok = (re_hash == orig["execution"]["output_sha256"])
                self._send_json(HTTPStatus.OK, {"ok": True, "replay_match_ok": match_ok, "original_output_sha256": orig["execution"]["output_sha256"], "replayed_output_sha256": re_hash})
                return

            if path == "/v1/benchmark/run":
                r = offload_rag_retrieve_and_score([[1.0, 0.0, 0.0, 0.0]], [[0.5] * 8], [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]], {"weights_vec": [0.5] * 8, "bias_val": -1.0, "temperature_val": 1.0, "shrinkage_val": 0.0, "base_rate_val": 0.5}, top_k=2, worker=srv.dml_worker, work_dir=srv.model_dir)
                self._send_json(HTTPStatus.OK, {"ok": True, "wall_ms": r["wall_ms"], "total_kernel_ms": r["total_kernel_ms"], "max_cosine_abs_diff": r["max_cosine_abs_diff"]})
                return

            if path in ("/v1/scheduler/estimate", "/v1/scheduler/select"):
                est = srv.scheduler.estimate_backends(
                    op_id=str(body.get("op_id") or "float32:MatMul"),
                    batch_size=int(body.get("batch_size", 32)),
                    require_native=bool(body.get("require_native", True)),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **est})
                return

            if path == "/v1/authority/validate":
                self._send_json(HTTPStatus.OK, {"ok": True, "authorized": True, "subject": subj, "policy_sha256": srv.scheduler.policy_sha256})
                return

            if path.startswith("/v1/quantum/"):
                res_obj, op_label = self._handle_quantum_route(path, body, srv.repo_root)
                rcpt_in_sha = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")).hexdigest()
                elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 4)
                rcpt = srv.sign_execution_receipt(
                    requested_backend="zen5_cpu_ort",
                    actual_backend="zen5_cpu_ort",
                    hardware_target="Zen 5 CPU + ZKAEDI Quantum Stabilizer",
                    active_providers=["CPUExecutionProvider"],
                    fallback_detected=False,
                    dtype="float64",
                    input_obj=body,
                    output_obj=res_obj,
                    model_sha256=rcpt_in_sha,
                    op_name=op_label,
                    reference_backend="zkaedi_quantum_stabilizer_fp64",
                    max_abs_diff=0.0,
                    max_rel_diff=0.0,
                    max_ulp_diff=0,
                    tolerance_passed=True,
                    kernel_ms=elapsed_ms,
                    total_ms=elapsed_ms,
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res_obj, "receipt": rcpt})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"unhandled route {path}"})
        except NumericalContractError as exc:
            self._send_json(
                HTTPStatus.UNPROCESSABLE_ENTITY,
                {"ok": False, "execution_status": "FAILED", "error": redact_secrets(str(exc)), "numerical_contract": exc.contract},
            )
        except (ValueError, KeyError, RuntimeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": redact_secrets(str(exc))})
        finally:
            srv.inflight_sem.release()

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")


def _http_call(url: str, method: str, hdrs: Dict[str, str], body: Optional[Dict[str, Any]] = None) -> Tuple[int, Dict[str, Any]]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = dict(hdrs)
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return int(resp.status), json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return int(exc.code), json.loads(exc.read().decode("utf-8"))


def run_exousia_30_verification(
    repo_root: Optional[Path] = None,
    *,
    output_report: Optional[Path] = None,
    update_openapi: bool = False,
) -> Dict[str, Any]:
    """Live integration test exercising all 30/30 endpoints + 403/429/503 + backend spoof 400 + verified ops."""
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    if update_openapi:
        _write_spec = root / "docs" / "api" / "tetrakrator_v10_openapi.json"
        _write_spec.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write_json(_write_spec, build_tetrakrator_openapi_spec())

    auth = ThemisAuthority()
    srv = TetrakratorComputeServer(("127.0.0.1", 0), root, auth, max_inflight=16, rate_capacity=600.0, rate_refill_per_s=300.0)
    port = srv.server_address[1]
    base = f"http://127.0.0.1:{port}"
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    passed_routes: Dict[str, bool] = {}
    sample_receipt_id = ""
    reg_model_id = ""
    sample_rcpt_obj: Optional[Dict[str, Any]] = None

    try:
        # Mint fresh scoped token per request helper
        def _hdr(act: ActionType, subject: str = "exousia_suite", extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
            tok = auth.issue_token(subject=subject, action=act, resource_scope="ns:*", max_energy_j=1000.0, max_latency_ms=60000.0)
            h = {"X-Zkaedi-Capability": json.dumps(tok.to_dict()), "X-Zkaedi-Subject": subject}
            if extra:
                h.update(extra)
            return h

        # Check all 30 routes sequentially in order so receipt/model IDs chain cleanly
        get_bodies: Dict[str, Dict[str, Any]] = {}
        post_bodies: Dict[str, Dict[str, Any]] = {
            "/v1/compute/execute": {"values": [1.0, 2.0, 3.0, 4.0], "dtype": "float32"},
            "/v1/compute/verified": {"values": [1.0, -2.0, 0.5, 4.0], "dtype": "float32"},
            "/v1/compute/batch": {"items": [[1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 4.0, 5.0]]},
            "/v1/compute/race": {"a": [[1.0, 2.0, 3.0, 4.0]], "b": [[1.0, 0.0], [0.0, 1.0], [2.0, -1.0], [0.5, 0.5]]},
            "/v1/compute/consensus": {"a": [[1.0, 2.0, 3.0, 4.0]], "b": [[1.0, 0.0], [0.0, 1.0], [2.0, -1.0], [0.5, 0.5]]},
            "/v1/tensor/validate": {"values": [1.5, -2.0, 0.5, 8.0], "shape": [1, 4], "dtype": "float16"},
            "/v1/tensor/cast": {"values": [1.5, -2.0, 0.5, 8.0], "from_dtype": "float32", "to_dtype": "float16"},
            "/v1/tensor/matmul": {"a": [[2.0, 4.0, 1.5, -1.0]], "b": [[1.0, 2.0], [0.5, -1.0], [2.0, 0.0], [0.0, 3.0]]},
            "/v1/tensor/reduce": {"values": [1.25, 2.5, -0.75, 3.0]},
            "/v1/tensor/topk": {"scores": [[0.1, 0.9, 0.4, 0.8]], "top_k": 2},
            "/v1/rag/retrieve": {"queries": [[1.0, 0.0, 0.0, 0.0]], "corpus": [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]], "top_k": 2},
            "/v1/rag/score": {"signals": [[0.5] * 8]},
            "/v1/rag/fused": {"queries": [[1.0, 0.0, 0.0, 0.0]], "signals": [[0.5] * 8], "corpus": [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]], "top_k": 2},
            "/v1/models/register": {"corpus": [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]]},
            "/v1/benchmark/run": {},
            "/v1/scheduler/estimate": {"op_id": "float32:MatMul", "batch_size": 32},
            "/v1/scheduler/select": {"op_id": "float32:MatMul", "batch_size": 64},
            "/v1/authority/validate": {},
        }

        # Verify /v1/models/register before /v1/cache/verify so reg_model_id is populated first
        ordered_specs = sorted(
            TETRAKRATOR_ENDPOINTS_SPEC,
            key=lambda item: 0 if item[1] != "/v1/cache/verify" else 1,
        )
        for method, route, _desc, act in ordered_specs:
            if route == "/v1/receipts/{id}":
                url = f"{base}/v1/receipts/{sample_receipt_id}"
            else:
                url = f"{base}{route}"

            if route == "/v1/cache/verify":
                body = {"model_id": reg_model_id}
            elif route == "/v1/receipts/verify":
                body = {"receipt": sample_rcpt_obj, "enforce_replay_guard": True}
            elif route == "/v1/receipts/replay":
                body = {"receipt_id": sample_receipt_id}
            else:
                body = post_bodies.get(route) if method == "POST" else get_bodies.get(route)

            code, doc = _http_call(url, method, _hdr(act), body=body)
            route_ok = code == 200 and bool(doc.get("ok"))
            if route == "/v1/compute/execute" and route_ok:
                sample_rcpt_obj = doc["receipt"]
                sample_receipt_id = sample_rcpt_obj["receipt_id"]
            if route == "/v1/models/register" and route_ok:
                reg_model_id = doc["model"]["model_id"]
            if route == "/v1/cache/verify":
                route_ok = route_ok and bool(doc.get("verified"))
            if route == "/v1/receipts/verify":
                route_ok = route_ok and bool(doc.get("valid"))
            if route == "/v1/receipts/replay":
                route_ok = route_ok and bool(doc.get("replay_match_ok"))
            passed_routes[f"{method} {route}"] = route_ok

        # Security probes: 403 unauthorized + 429 rate-limit + 503 saturated + 400 spoofed backend + stateless/durable replay + verified MatMul
        code_403, _ = _http_call(f"{base}/v1/silicon/topology", "GET", {})
        code_429, _ = _http_call(f"{base}/v1/silicon/topology", "GET", _hdr(ActionType.READ_EVIDENCE, subject="rl_probe", extra={"X-Zkaedi-Rate-Cost": "601"}))
        code_spoof, doc_spoof = _http_call(
            f"{base}/v1/compute/verified",
            "POST",
            _hdr(ActionType.INFER_GPU, subject="spoof_probe"),
            body={"values": [1.0, 2.0, 3.0, 4.0], "dtype": "float32", "backend": "xdna2_npu_vitisai"},
        )
        code_mm_v, doc_mm_v = _http_call(
            f"{base}/v1/compute/verified",
            "POST",
            _hdr(ActionType.INFER_GPU, subject="verified_mm"),
            body={"op": "MatMul", "a": [[2.0, 4.0, 1.5, -1.0]], "b": [[1.0, 2.0], [0.5, -1.0], [2.0, 0.0], [0.0, 3.0]]},
        )
        # Stateless verify must succeed repeatedly without consuming, then durable replay must fail on 2nd consume!
        st1_c, st1_d = _http_call(f"{base}/v1/receipts/verify", "POST", _hdr(ActionType.ALETHEIA_VERIFY), body={"receipt": doc_mm_v.get("receipt"), "consume": False})
        st2_c, st2_d = _http_call(f"{base}/v1/receipts/verify", "POST", _hdr(ActionType.ALETHEIA_VERIFY), body={"receipt": doc_mm_v.get("receipt"), "consume": False})
        du1_c, du1_d = _http_call(f"{base}/v1/receipts/verify", "POST", _hdr(ActionType.ALETHEIA_VERIFY), body={"receipt": doc_mm_v.get("receipt"), "consume": True})
        du2_c, du2_d = _http_call(f"{base}/v1/receipts/verify", "POST", _hdr(ActionType.ALETHEIA_VERIFY), body={"receipt": doc_mm_v.get("receipt"), "consume": True})
        # Drain semaphore from test client context to prove 503 fail-closed
        acquired_slots = 0
        while srv.inflight_sem.acquire(blocking=False):
            acquired_slots += 1
        try:
            code_503, _ = _http_call(f"{base}/v1/silicon/topology", "GET", _hdr(ActionType.READ_EVIDENCE, subject="sem_probe"))
        finally:
            for _ in range(acquired_slots):
                srv.inflight_sem.release()
    finally:
        srv.shutdown()
        srv.server_close()

    passed_n = sum(1 for v in passed_routes.values() if v)
    sec_ok = (
        (code_403 == 403)
        and (code_429 == 429)
        and (code_503 == 503)
        and (code_spoof == 400)
        and (not doc_spoof.get("ok"))
        and (code_mm_v == 200)
        and bool(doc_mm_v.get("ok"))
        and (st1_c == 200 and st1_d.get("valid"))
        and (st2_c == 200 and st2_d.get("valid"))
        and (du1_c == 200 and du1_d.get("consumed"))
        and (du2_c == 200 and (not du2_d.get("consumed")))
    )
    report = {
        "protocol": "ZKAEDI-TETRAKRATOR-EXOUSIA-30-V10-1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": (passed_n == 30) and sec_ok,
        "endpoints_passed": passed_n,
        "endpoints_total": len(TETRAKRATOR_ENDPOINTS_SPEC),
        "security_probes": {
            "unauthorized_403": code_403,
            "rate_limit_429": code_429,
            "overload_503": code_503,
            "backend_spoof_400": code_spoof,
            "verified_matmul_200": code_mm_v,
            "stateless_repeat_valid": bool(st1_d.get("valid") and st2_d.get("valid")),
            "durable_first_consumed_second_rejected": bool(du1_d.get("consumed") and (not du2_d.get("consumed"))),
            "ok": sec_ok,
        },
        "routes": passed_routes,
    }
    out_p = Path(output_report).resolve() if output_report is not None else (root / "reports" / "TETRAKRATOR_EXOUSIA_30_REPORT.json")
    out_p.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write_json(out_p, report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI TETRAKRATOR v10.1 30-Endpoint EXOUSIA Server & Verifier")
    parser.add_argument("--verify", action="store_true", help="Run full 30/30 endpoint + 403/429/503 verification")
    parser.add_argument("--serve", action="store_true", help="Serve on 127.0.0.1")
    parser.add_argument("--port", type=int, default=18210)
    parser.add_argument("--output-report", default="")
    args = parser.parse_args()
    if args.verify or not args.serve:
        out_r = Path(args.output_report) if args.output_report else (REPO_ROOT / "build" / "v10_1_exousia_check.json")
        rep = run_exousia_30_verification(output_report=out_r)
        print(json.dumps({"passed": rep["passed"], "endpoints": f"{rep['endpoints_passed']}/{rep['endpoints_total']}", "security": rep["security_probes"]}, indent=2))
        return 0 if rep["passed"] else 1
    auth = ThemisAuthority()
    srv = TetrakratorComputeServer(("127.0.0.1", int(args.port)), REPO_ROOT, auth)
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
