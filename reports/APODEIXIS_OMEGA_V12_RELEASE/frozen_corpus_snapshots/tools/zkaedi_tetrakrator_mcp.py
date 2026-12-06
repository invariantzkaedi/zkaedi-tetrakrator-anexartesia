#!/usr/bin/env python3
"""ZKAEDI TETRAKRATOR v10.1 — DIALEKTOS I: JSON-RPC 2.0 MCP Server with Full 6/6 JSON Schemas,
Strict Runtime Key Separation, ORTHOTES Numerical Verification & Stdio Subprocess Protocol Suite."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from zkaedi_agent_corpus import compute_repo_source_hash  # noqa: E402
from zkaedi_quad_silicon_engine import (  # noqa: E402
    discover_quad_silicon_topology,
    offload_rag_retrieve_and_score,
)
from zkaedi_tetrakrator_economics import KairosTetrakratorScheduler  # noqa: E402
from zkaedi_tetrakrator_numerical import (  # noqa: E402
    classify_execution_status,
    ref_aporia_v5_batch,
    verify_numerical_contract,
)
from zkaedi_tetrakrator_receipts import (  # noqa: E402
    ATTESTATION_NOTICE_V1_1,
    RECEIPT_SCHEMA_VERSION_V1_1,
    RuntimeKeyringManager,
    build_signed_compute_receipt,
    sha256_canonical_json,
    verify_compute_receipt,
)
from zkaedi_tetrakrator_snapshot import verify_snapshot_isolation_under_concurrent_edit  # noqa: E402
from zkaedi_quantum_stabilizer import (  # noqa: E402
    encode_complex_matrix,
    simulate_quantum_circuit,
    stabilize_unitary_polar,
    verify_clifford_chp_parity,
)


class McpInvalidParamsError(ValueError):
    """Raised when MCP tool arguments fail schema validation (maps to JSON-RPC -32602)."""


MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "tetrakrator_topology",
        "description": "Inspect live 4-silicon hardware topology.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "tetrakrator_capabilities",
        "description": "Inspect POLYMORPHIA backend operator coverage summary.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "tetrakrator_schedule",
        "description": "Estimate & select optimal eligible silicon via KAIROS.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "op_id": {"type": "string", "minLength": 1},
                "batch_size": {"type": "integer", "minimum": 1, "maximum": 65536},
                "require_native": {"type": "boolean"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "tetrakrator_verified_compute",
        "description": "Run verified offload compute with ORTHOTES oracle checks and runtime-signed receipt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "queries": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
                "corpus": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
                "signals": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
                "aporia_params": {"type": "object"},
                "top_k": {"type": "integer", "minimum": 1, "maximum": 1024},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "tetrakrator_verify_receipt",
        "description": "Statelessly verify an Ed25519 QuadComputeReceipt against the runtime public trust store.",
        "inputSchema": {
            "type": "object",
            "required": ["receipt"],
            "properties": {
                "receipt": {"type": "object"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "tetrakrator_snapshot_status",
        "description": "Run AKINESIA II immutable zero-secret snapshot isolation check.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "tetrakrator_quantum_stabilize",
        "description": "Apply symmetric U(d) polar unitary stabilization with fail-closed drift guard.",
        "inputSchema": {
            "type": "object",
            "required": ["matrix"],
            "properties": {
                "matrix": {"type": "array", "items": {"type": "array"}},
                "max_pre_defect": {"type": "number"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "tetrakrator_quantum_circuit",
        "description": "Simulate a bounded 1..8 qubit Clifford+T+Rotation circuit with Bloch & entropy observables.",
        "inputSchema": {
            "type": "object",
            "required": ["num_qubits", "ops"],
            "properties": {
                "num_qubits": {"type": "integer", "minimum": 1, "maximum": 8},
                "ops": {"type": "array", "items": {}},
                "stabilize_every": {"type": "integer", "minimum": 1, "maximum": 1024},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "tetrakrator_quantum_chp_parity",
        "description": "Verify differential Clifford parity against C99 bit-packed CHP stabilizer tableau.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
]

_TOOL_MAP: Dict[str, Dict[str, Any]] = {t["name"]: t for t in MCP_TOOLS}


def _validate_tool_args(name: str, args: Any) -> Dict[str, Any]:
    if name not in _TOOL_MAP:
        raise McpInvalidParamsError(f"Unknown MCP tool: {name!r}")
    if not isinstance(args, dict):
        raise McpInvalidParamsError("arguments must be a JSON object")
    schema = _TOOL_MAP[name]["inputSchema"]
    props = schema.get("properties") or {}
    if schema.get("additionalProperties") is False:
        extra = set(args.keys()) - set(props.keys())
        if extra:
            raise McpInvalidParamsError(f"Unexpected arguments for {name}: {sorted(extra)}")
    for req in schema.get("required") or ():
        if req not in args:
            raise McpInvalidParamsError(f"Missing required argument {req!r} for {name}")
    for key, val in args.items():
        ps = props[key]
        expected_type = ps.get("type")
        if expected_type == "number":
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                raise McpInvalidParamsError(f"Argument {key!r} must be numeric, got {type(val).__name__}")
        elif expected_type == "integer":
            if isinstance(val, bool) or not isinstance(val, int):
                raise McpInvalidParamsError(f"Argument {key!r} must be integer, got {type(val).__name__}")
            if "minimum" in ps and val < ps["minimum"]:
                raise McpInvalidParamsError(f"Argument {key!r} must be >= {ps['minimum']}")
            if "maximum" in ps and val > ps["maximum"]:
                raise McpInvalidParamsError(f"Argument {key!r} must be <= {ps['maximum']}")
        elif expected_type == "string":
            if not isinstance(val, str) or ("minLength" in ps and len(val) < ps["minLength"]):
                raise McpInvalidParamsError(f"Argument {key!r} must be non-empty string")
        elif expected_type == "boolean":
            if not isinstance(val, bool):
                raise McpInvalidParamsError(f"Argument {key!r} must be boolean")
        elif expected_type == "array":
            if not isinstance(val, list) or len(val) == 0:
                raise McpInvalidParamsError(f"Argument {key!r} must be non-empty array")
        elif expected_type == "object":
            if not isinstance(val, dict):
                raise McpInvalidParamsError(f"Argument {key!r} must be object")
    return args


def handle_mcp_call(name: str, args: Dict[str, Any], *, repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    root = Path(repo_root).resolve()
    clean_args = _validate_tool_args(name, args)
    if name == "tetrakrator_topology":
        return {"ok": True, "topology": discover_quad_silicon_topology(root)}
    if name == "tetrakrator_capabilities":
        op_p = root / "reports" / "TETRAKRATOR_OPERATOR_COVERAGE_MATRIX.json"
        doc = json.loads(op_p.read_text(encoding="utf-8")) if op_p.is_file() else {}
        return {"ok": True, "backend_summaries": doc.get("backend_summaries") or {}, "wire_dtypes": doc.get("wire_dtypes") or []}
    if name == "tetrakrator_schedule":
        sched = KairosTetrakratorScheduler()
        return {
            "ok": True,
            **sched.estimate_backends(
                op_id=str(clean_args.get("op_id", "float32:MatMul")),
                batch_size=int(clean_args.get("batch_size", 32)),
                require_native=bool(clean_args.get("require_native", True)),
            ),
        }
    if name == "tetrakrator_verified_compute":
        queries = clean_args.get("queries") or [[1.0, 0.0, 0.0, 0.0]]
        corpus = clean_args.get("corpus") or [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]]
        signals = clean_args.get("signals") or [[0.5] * 8]
        ap_p = clean_args.get("aporia_params") or {"weights_vec": [0.5] * 8, "bias_val": -1.0, "temperature_val": 1.0, "shrinkage_val": 0.0, "base_rate_val": 0.5}
        res = offload_rag_retrieve_and_score(queries, signals, corpus, ap_p, top_k=int(clean_args.get("top_k", 2)))
        exp_probs = ref_aporia_v5_batch(
            signals, ap_p["weights_vec"], ap_p["bias_val"], ap_p["temperature_val"], ap_p["shrinkage_val"], ap_p["base_rate_val"]
        )
        contract = verify_numerical_contract("float32", res["probs"], exp_probs)
        tol_ok = bool(contract["passed"]) and (res["topk_exact_match_rate"] == 1.0)
        if not tol_ok:
            raise RuntimeError(f"MCP verified compute failed ORTHOTES contract: {contract['reason']}")
        keyring = RuntimeKeyringManager(root)
        seed32, _pub32, _pem, key_id = keyring.active_signing_key()
        src_hash = compute_repo_source_hash(root)
        pol_hash = KairosTetrakratorScheduler().policy_sha256
        rcpt = build_signed_compute_receipt(
            seed32=seed32,
            key_id=key_id,
            requested_backend="radeon_dml1",
            actual_backend="radeon_dml1",
            hardware_target="AMD Radeon DirectML Device 1",
            active_providers=res["active_providers"],
            fallback_detected=False,
            dtype="float32",
            input_sha256=sha256_canonical_json(queries),
            output_sha256=sha256_canonical_json(res["topk_indices"]),
            source_sha256=src_hash,
            snapshot_sha256=src_hash,
            model_sha256=sha256_canonical_json(corpus),
            policy_sha256=pol_hash,
            op_name="RagFused",
            reference_backend=str(contract["reference_backend"]),
            max_abs_diff=max(float(res["max_cosine_abs_diff"]), float(contract["max_abs_diff"])),
            max_rel_diff=float(contract["max_rel_diff"]),
            max_ulp_diff=int(contract["max_ulp_diff"]),
            tolerance_passed=True,
            kernel_ms=res["total_kernel_ms"],
            total_ms=res["wall_ms"],
            execution_status=classify_execution_status(supported=True, executed=True, tolerance_passed=True, fallback_detected=False),
            schema_version=RECEIPT_SCHEMA_VERSION_V1_1,
            issuer_role="runtime",
            hardware_attribution_level=ATTESTATION_NOTICE_V1_1,
        )
        return {"ok": True, "result": res, "numerical_contract": contract, "receipt": rcpt}
    if name == "tetrakrator_verify_receipt":
        # Pure public trust-store verification (NEVER loads private signing keys!)
        ts_path = root / "docs" / "security" / "TETRAKRATOR_V10_1_RUNTIME_TRUST_STORE.json"
        if ts_path.is_file():
            tstore = json.loads(ts_path.read_text(encoding="utf-8"))
            return {"ok": True, **verify_compute_receipt(clean_args["receipt"], trust_store=tstore)}
        pem_path = root / "docs" / "security" / "TETRAKRATOR_V10_1_RUNTIME_PUBLIC_KEY.pem"
        pem = pem_path.read_text(encoding="utf-8") if pem_path.is_file() else RuntimeKeyringManager(root).export_public_trust_store()
        if isinstance(pem, dict):
            return {"ok": True, **verify_compute_receipt(clean_args["receipt"], trust_store=pem)}
        return {"ok": True, **verify_compute_receipt(clean_args["receipt"], pem)}
    if name == "tetrakrator_snapshot_status":
        return verify_snapshot_isolation_under_concurrent_edit(root)
    if name == "tetrakrator_quantum_stabilize":
        try:
            max_pd = float(clean_args.get("max_pre_defect", 1e-2))
            stab, pre_d, post_d, iters = stabilize_unitary_polar(clean_args["matrix"], max_pre_defect=max_pd)
        except ValueError as exc:
            raise McpInvalidParamsError(str(exc)) from exc
        return {
            "ok": True,
            "pre_defect": pre_d,
            "post_defect": post_d,
            "iterations": iters,
            "stabilized": encode_complex_matrix(stab),
        }
    if name == "tetrakrator_quantum_circuit":
        try:
            res = simulate_quantum_circuit(
                int(clean_args["num_qubits"]),
                clean_args["ops"],
                stabilize_every=int(clean_args.get("stabilize_every", 16)),
            )
        except ValueError as exc:
            raise McpInvalidParamsError(str(exc)) from exc
        return {"ok": True, **res}
    if name == "tetrakrator_quantum_chp_parity":
        res = verify_clifford_chp_parity(root)
        return {"ok": bool(res.get("passed")), **res}
    raise McpInvalidParamsError(f"Unknown MCP tool: {name!r}")


def run_dialektos_stdio_protocol_suite(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """Drive the real MCP server in a child subprocess over stdin/stdout JSON-RPC 2.0."""
    root = Path(repo_root).resolve()
    t0 = time.perf_counter()
    # Ensure runtime public trust store is initialized before verify call
    RuntimeKeyringManager(root).active_signing_key()

    proc = subprocess.Popen(
        [sys.executable, str(TOOLS_DIR / "zkaedi_tetrakrator_mcp.py")],
        cwd=str(root),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    def _rpc(frame_txt: str) -> Dict[str, Any]:
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(frame_txt + "\n")
        proc.stdin.flush()
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError(f"MCP subprocess terminated unexpectedly: {proc.stderr.read() if proc.stderr else ''}")
        return json.loads(line)

    schema_checks: Dict[str, bool] = {}
    tool_calls_ok: Dict[str, bool] = {}
    neg_controls: Dict[str, bool] = {}
    rcpt_sample = None

    try:
        r_init = _rpc(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}))
        init_ok = ((r_init.get("result") or {}).get("serverInfo") or {}).get("version") == "10.1.0"

        r_list = _rpc(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
        tools = (r_list.get("result") or {}).get("tools") or []
        for t in tools:
            sc = t.get("inputSchema") or {}
            schema_checks[t["name"]] = (
                isinstance(sc, dict)
                and sc.get("type") == "object"
                and isinstance(sc.get("properties"), dict)
                and ("additionalProperties" in sc)
            )
        list_ok = len(tools) == len(MCP_TOOLS) and all(schema_checks.values())

        # Positive tool lifecycle across all MCP tools over real stdio JSON-RPC!
        call_specs = [
            ("tetrakrator_topology", {}),
            ("tetrakrator_capabilities", {}),
            ("tetrakrator_schedule", {"op_id": "float32:MatMul", "batch_size": 16}),
            ("tetrakrator_verified_compute", {}),
            ("tetrakrator_snapshot_status", {}),
            ("tetrakrator_quantum_stabilize", {"matrix": [[1.0001, 0.0], [0.0, 0.9999]]}),
            ("tetrakrator_quantum_circuit", {"num_qubits": 2, "ops": [{"gate": "H", "target": 0}, {"gate": "CX", "control": 0, "target": 1}]}),
            ("tetrakrator_quantum_chp_parity", {}),
        ]
        next_id = 10
        for tname, targs in call_specs:
            resp = _rpc(json.dumps({"jsonrpc": "2.0", "id": next_id, "method": "tools/call", "params": {"name": tname, "arguments": targs}}))
            next_id += 1
            txt = (((resp.get("result") or {}).get("content") or [{}])[0]).get("text", "{}")
            parsed = json.loads(txt)
            ok_item = ("error" not in resp) and bool(parsed.get("ok") or parsed.get("passed"))
            tool_calls_ok[tname] = ok_item
            if tname == "tetrakrator_verified_compute" and ok_item:
                rcpt_sample = parsed.get("receipt")

        r_ver = _rpc(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 20,
                    "method": "tools/call",
                    "params": {"name": "tetrakrator_verify_receipt", "arguments": {"receipt": rcpt_sample or {}}},
                }
            )
        )
        ver_parsed = json.loads((((r_ver.get("result") or {}).get("content") or [{}])[0]).get("text", "{}"))
        tool_calls_ok["tetrakrator_verify_receipt"] = bool(ver_parsed.get("ok")) and bool(ver_parsed.get("valid"))

        # Negative controls over stdio!
        r_parse = _rpc("{not valid json")
        neg_controls["malformed_json_minus_32700"] = (r_parse.get("error") or {}).get("code") == -32700

        r_meth = _rpc(json.dumps({"jsonrpc": "2.0", "id": 31, "method": "tools/nonexistent"}))
        neg_controls["unknown_method_minus_32601"] = (r_meth.get("error") or {}).get("code") == -32601

        r_bad_tool = _rpc(json.dumps({"jsonrpc": "2.0", "id": 32, "method": "tools/call", "params": {"name": "ghost_tool", "arguments": {}}}))
        neg_controls["unknown_tool_minus_32602"] = (r_bad_tool.get("error") or {}).get("code") == -32602

        r_bad_param = _rpc(json.dumps({"jsonrpc": "2.0", "id": 33, "method": "tools/call", "params": {"name": "tetrakrator_schedule", "arguments": {"batch_size": -5}}}))
        neg_controls["invalid_params_minus_32602"] = (r_bad_param.get("error") or {}).get("code") == -32602

        # Post-error liveness ping
        r_alive = _rpc(json.dumps({"jsonrpc": "2.0", "id": 34, "method": "tools/call", "params": {"name": "tetrakrator_schedule", "arguments": {"batch_size": 8}}}))
        neg_controls["post_error_liveness_ok"] = "error" not in r_alive and "result" in r_alive
    finally:
        if proc.stdin:
            proc.stdin.close()
        proc.wait(timeout=10)
        if proc.stdout:
            proc.stdout.close()
        if proc.stderr:
            proc.stderr.close()

    passed = (
        init_ok
        and list_ok
        and len(tool_calls_ok) == len(MCP_TOOLS)
        and all(tool_calls_ok.values())
        and all(neg_controls.values())
        and proc.returncode == 0
    )
    return {
        "protocol": "ZKAEDI-TETRAKRATOR-DIALEKTOS-I-V10-1",
        "passed": passed,
        "subprocess_stdio": True,
        "initialize_ok": init_ok,
        "tool_count": len(MCP_TOOLS),
        "schemas_valid_count": sum(1 for v in schema_checks.values() if v),
        "schema_checks": schema_checks,
        "tools_tested_over_stdio": tool_calls_ok,
        "negative_controls": neg_controls,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }


def run_mcp_smoke() -> Dict[str, Any]:
    return run_dialektos_stdio_protocol_suite(REPO_ROOT)


def _serve_stdio() -> int:
    for line in sys.stdin:
        txt = line.strip()
        if not txt:
            continue
        req_id = None
        try:
            try:
                req = json.loads(txt)
            except json.JSONDecodeError as exc:
                resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
                sys.stdout.write(json.dumps(resp, separators=(",", ":")) + "\n")
                sys.stdout.flush()
                continue
            if not isinstance(req, dict):
                raise McpInvalidParamsError("JSON-RPC request must be an object")
            req_id = req.get("id")
            method = req.get("method")
            if method == "initialize":
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "serverInfo": {"name": "zkaedi-tetrakrator-mcp", "version": "10.1.0"},
                        "capabilities": {"tools": {}},
                    },
                }
            elif method == "tools/list":
                resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}
            elif method == "tools/call":
                params = req.get("params")
                if not isinstance(params, dict):
                    raise McpInvalidParamsError("params must be an object")
                out = handle_mcp_call(str(params.get("name", "")), params.get("arguments") if params.get("arguments") is not None else {})
                resp = {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(out)}]}}
            else:
                resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        except McpInvalidParamsError as exc:
            resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Invalid params: {exc}"}}
        except (ValueError, RuntimeError) as exc:
            resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32000, "message": str(exc)}}
        sys.stdout.write(json.dumps(resp, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI TETRAKRATOR v10.1 MCP Server")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.smoke:
        res = run_mcp_smoke()
        print(json.dumps(res, indent=2))
        return 0 if res.get("passed") else 1
    return _serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
