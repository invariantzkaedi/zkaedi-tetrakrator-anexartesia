#!/usr/bin/env python3
"""Stdio JSON-RPC 2.0 MCP Server exposing ZKAEDI NOUS v7.0 Control-Plane Tools."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_agent_corpus import build_or_update_index, compute_repo_source_hash, retrieve_chunks  # noqa: E402
from zkaedi_core_agent import _detect_prompt_injection, should_abstain  # noqa: E402
from zkaedi_nous_engine import NousControlPlane, nous_select_dynamic_budget_chars, probe_hardware_sensors  # noqa: E402
from zkaedi_sophia import extract_sophia_cpu_features, pyknosis_v2_pack_context  # noqa: E402

MCP_TOOLS = [
    {
        "name": "nous_allocate",
        "description": "Select constrained energy/accuracy/risk strategy via NOUS v7.0 Control Plane.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}, "budget_j": {"type": "number"}},
            "required": ["query"],
        },
    },
    {
        "name": "pyknosis_compress",
        "description": "Pack & distill AST-coherent evidence context under dynamic char budget.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}, "char_budget": {"type": "integer"}},
            "required": ["query"],
        },
    },
    {
        "name": "aporia_abstain",
        "description": "Check prompt injection & out-of-distribution evidence confidence.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "metron_sensors",
        "description": "Return measured hardware energy sensor availability & NOUS telemetry summary.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "authority_status",
        "description": "Return live repo source SHA-256 and frozen v6 anchor integrity status.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _handle_tool(name: str, args: Dict[str, Any], control: NousControlPlane, db_path: Path) -> Dict[str, Any]:
    if name == "nous_allocate":
        q = str(args.get("query", ""))
        bj = float(args.get("budget_j", 300.0))
        feats = extract_sophia_cpu_features(REPO_ROOT, db_path, q, budget_j=bj)
        return control.select_stage1_action(feats, budget_energy_j=bj)
    if name == "pyknosis_compress":
        q = str(args.get("query", ""))
        feats = extract_sophia_cpu_features(REPO_ROOT, db_path, q, budget_j=300.0)
        cb = int(args.get("char_budget") or nous_select_dynamic_budget_chars(feats))
        pk = pyknosis_v2_pack_context(REPO_ROOT, db_path, q, total_char_budget=cb, top_k=2)
        return {"char_budget": cb, "chars": pk["chars"], "est_tokens": pk["est_tokens"], "prompt": pk["prompt"]}
    if name == "aporia_abstain":
        q = str(args.get("query", ""))
        inj = _detect_prompt_injection(q)
        chunks = retrieve_chunks(db_path, q, top_k=3, mode="adaptive", window_chars=360)
        ab, reason, conf = should_abstain(q, chunks, [])
        return {"abstain": bool(inj or ab), "reason": f"injection:{inj}" if inj else reason, "confidence": conf}
    if name == "metron_sensors":
        return probe_hardware_sensors()
    if name == "authority_status":
        fr_p = REPO_ROOT / "reports" / "NOUS_V6_GENESIS_FREEZE.json"
        fr = json.loads(fr_p.read_text(encoding="utf-8")) if fr_p.is_file() else {}
        return {
            "live_repo_source_sha256": compute_repo_source_hash(REPO_ROOT),
            "v6_anchor_matches": bool(fr.get("v6_anchor_matches")),
        }
    raise ValueError(f"Unknown MCP tool {name!r}")


def main() -> int:
    db_path = REPO_ROOT / "build" / "zkaedi_agent_index.sqlite"
    build_or_update_index(REPO_ROOT, db_path=db_path)
    control = NousControlPlane()
    control.fit_from_dev_48(REPO_ROOT / "build" / "sophia_track_a_ckpt.json")

    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        req = json.loads(raw)
        rid = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}
        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "zkaedi-nous-mcp", "version": "7.0.0"},
                },
            }
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"tools": MCP_TOOLS}}
        elif method == "tools/call":
            try:
                out = _handle_tool(str(params.get("name", "")), dict(params.get("arguments") or {}), control, db_path)
                resp = {
                    "jsonrpc": "2.0",
                    "id": rid,
                    "result": {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False},
                }
            except Exception as exc:  # noqa: BLE001
                resp = {
                    "jsonrpc": "2.0",
                    "id": rid,
                    "result": {"content": [{"type": "text", "text": str(exc)}], "isError": True},
                }
        else:
            resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
