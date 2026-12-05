#!/usr/bin/env python3
"""Campaign T8 (EXOUSIA III): 24-Endpoint Control Plane Executing Live ZCC-Compiled WASM32 Hot Path."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple
from urllib.parse import urlparse

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
for _p in (str(TOOLS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from zkaedi_logos_api import (  # noqa: E402
    ALL_ENDPOINTS_SPEC as V8_ENDPOINTS_SPEC,
    LogosControlServer,
    LogosRequestHandler,
    build_logos_openapi_spec,
)
from zkaedi_sophia import extract_sophia_cpu_features  # noqa: E402
from zkaedi_teleios_engine import (  # noqa: E402
    SIG_ORDER_V9,
    AporiaV5Calibrator,
    TeleiosControlPlane,
    extract_aporia_v5_signals,
    pyknosis_v5_pack_context,
)
from zkaedi_teleios_wasm_runtime import TeleiosWasmRuntime  # noqa: E402
from zkaedi_themis_auth import ActionType, CapabilityToken, ThemisAuthority, load_or_create_authority_key  # noqa: E402

TELEIOS_EXTRA_ENDPOINTS: Tuple[Tuple[str, str, str, ActionType, str], ...] = (
    ("POST", "/v1/teleios/route", "PYKNOSIS V + live ZCC WASM32 APORIA V / KAIROS IV route", ActionType.ALLOCATE, "ns:teleios"),
)
ALL_TELEIOS_ENDPOINTS_SPEC = V8_ENDPOINTS_SPEC + TELEIOS_EXTRA_ENDPOINTS


def build_teleios_openapi_spec() -> Dict[str, Any]:
    doc = build_logos_openapi_spec()
    doc["info"] = {
        "title": "ZKAEDI TELEIOS v9.0 Sovereign Neuro-Symbolic & Live ZCC-WASM Control Plane",
        "version": "9.0.0",
        "description": "24-endpoint control plane executing ZCC-compiled WASM32 APORIA V + KAIROS IV hot paths with bounded concurrency (503), rate limiting (429), timeout (504), and Ed25519 provenance.",
    }
    doc["servers"] = [{"url": "http://127.0.0.1:18170"}]
    paths = doc["paths"]
    for method, path, summary, act, _res in TELEIOS_EXTRA_ENDPOINTS:
        paths.setdefault(path, {})[method.lower()] = {
            "summary": summary,
            "operationId": path.strip("/").replace("/", "_"),
            "x-required-capability-action": act.value,
            "parameters": [
                {"name": "X-Zkaedi-Capability", "in": "header", "required": True, "schema": {"type": "string"}},
                {"name": "Idempotency-Key", "in": "header", "required": False, "schema": {"type": "string"}},
            ],
            "requestBody": {"required": True, "content": {"application/json": {"schema": {"type": "object"}}}},
            "responses": {"200": {"description": "OK (live_zcc_wasm32)"}, "403": {"description": "Forbidden"}},
        }
    return doc


def _load_teleios_control(repo_root: Path) -> TeleiosControlPlane:
    cal = AporiaV5Calibrator()
    tau = 0.62
    params_p = repo_root / "reports" / "TELEIOS_ACTIVE_MODEL_PARAMS.json"
    if params_p.is_file():
        doc = json.loads(params_p.read_text(encoding="utf-8"))
        if isinstance(doc.get("weights_vec"), list) and len(doc["weights_vec"]) == len(SIG_ORDER_V9):
            cal.weights = [float(x) for x in doc["weights_vec"]]
            cal.bias = float(doc.get("bias_val", cal.bias))
            cal.temperature = float(doc.get("temperature_val", cal.temperature))
            cal.shrinkage = float(doc.get("shrinkage_val", cal.shrinkage))
            cal.base_rate = float(doc.get("base_rate_val", cal.base_rate))
            cal.conformal_q90 = float(doc.get("conformal_q90_val", cal.conformal_q90))
            cal.fitted_on = str(doc.get("fitted_on", "TELEIOS_DEV_80Q"))
            tau = float(doc.get("tau_escalate", tau))
    return TeleiosControlPlane(calibrator=cal, tau_escalate=tau)


class TeleiosControlServer(LogosControlServer):
    """24-endpoint server integrating live persistent ZCC-WASM execution inside RequestHandler."""

    def __init__(
        self,
        server_address: Tuple[str, int],
        repo_root: Path,
        authority: ThemisAuthority,
        *,
        max_inflight: int = 16,
        rate_capacity: float = 600.0,
        rate_refill_per_s: float = 300.0,
    ) -> None:
        self.teleios_control = _load_teleios_control(Path(repo_root).resolve())
        wasm_p = Path(repo_root).resolve() / "build" / "zkaedi_teleios_kernels.wasm"
        self.wasm_runtime = TeleiosWasmRuntime(wasm_p)
        self.teleios_stats: Dict[str, Any] = {"wasm_calls": 0, "wasm_max_abs_diff": 0.0}
        super().__init__(
            server_address,
            repo_root,
            authority,
            max_inflight=max_inflight,
            rate_capacity=rate_capacity,
            rate_refill_per_s=rate_refill_per_s,
        )
        self.RequestHandlerClass = TeleiosRequestHandler  # type: ignore[assignment]
        self.openapi_doc = build_teleios_openapi_spec()

    def server_close(self) -> None:
        try:
            self.wasm_runtime.close()
        finally:
            super().server_close()


class TeleiosRequestHandler(LogosRequestHandler):
    """EXOUSIA III handler dispatching live WASM /v1/teleios/route alongside all 23 v8 routes."""

    def _handle(self, method: str) -> None:
        srv: TeleiosControlServer = self.server  # type: ignore[assignment]
        path = urlparse(self.path).path
        if method == "GET" and path == "/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "service": "ZKAEDI-TELEIOS-V9",
                    "endpoints": len(ALL_TELEIOS_ENDPOINTS_SPEC),
                    "live_wasm_active": True,
                    "max_inflight": srv.max_inflight,
                },
            )
            return

        if path == "/v1/teleios/route":
            with srv.lock:
                srv.exousia_stats["total_requests"] += 1
            if not srv.rate_limiter.allow("teleios-bucket", cost=1.0):
                self._drain_body()
                self._send_json_extra(429, {"ok": False, "error": "rate_limit_exceeded"}, {"Retry-After": "1"})
                return
            if not srv.inflight_sem.acquire(blocking=False):
                self._drain_body()
                self._send_json_extra(503, {"ok": False, "error": "server_overloaded_backpressure"}, {"Retry-After": "1"})
                return
            try:
                self._handle_teleios_route(srv, method, path)
            finally:
                srv.inflight_sem.release()
            return

        super()._handle(method)

    def _handle_teleios_route(self, srv: TeleiosControlServer, method: str, path: str) -> None:
        t0 = time.perf_counter()
        if method != "POST":
            self._send_json(405, {"ok": False, "error": "Method not allowed"})
            return
        body, _ = self._read_body_json()
        if body is None:
            self._send_json(400, {"ok": False, "error": "Invalid JSON object"})
            return

        cap_hdr = self.headers.get("X-Zkaedi-Capability", "").strip()
        tok = None
        if cap_hdr:
            try:
                tok = CapabilityToken.from_dict(json.loads(cap_hdr))
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                tok = None

        ns = str(body.get("namespace") or "default").strip()
        dec = srv.authority.verify_and_authorize(
            tok,
            action=ActionType.ALLOCATE,
            resource=f"ns:teleios:{ns}",
            requested_energy_j=float(body.get("requested_energy_j", 0.0) or 0.0),
            requested_latency_ms=float(body.get("requested_latency_ms", 0.0) or 0.0),
            query_text=str(body.get("query", "")),
        )
        if not dec.authorized:
            self._record_tel(path, (time.perf_counter() - t0) * 1000.0, 403)
            self._send_json(403, {"ok": False, "error": dec.reason, "required_action": ActionType.ALLOCATE.value})
            return

        q = str(body.get("query", ""))
        if not q:
            self._send_json(400, {"ok": False, "error": "query required"})
            return
        reply_draft = str(body.get("reply_draft", ""))

        feats = extract_sophia_cpu_features(srv.repo_root, srv.db_path, q, budget_j=float(body.get("budget_j", 300.0)))
        alloc = srv.teleios_control.select_stage1_action(feats, budget_energy_j=float(body.get("budget_j", 500.0)))
        pk5 = pyknosis_v5_pack_context(srv.repo_root, srv.db_path, q, total_char_budget=512, top_k=2)

        sigs = extract_aporia_v5_signals(
            q,
            reply_draft,
            pk5["prompt"],
            feats,
            {"geom_prob": float(body.get("geom_prob", 0.8)), "mean_entropy": float(body.get("mean_entropy", 0.3)), "min_top2_margin": float(body.get("min_top2_margin", 2.0))},
        )
        feat_vec = [float(sigs[k]) for k in SIG_ORDER_V9]
        cal = srv.teleios_control.calibrator
        wasm_p, wasm_esc = srv.wasm_runtime.evaluate_route(
            feats=feat_vec,
            weights=cal.weights_vector(),
            bias=cal.bias,
            inv_temp=1.0 / max(0.25, cal.temperature),
            shrinkage=cal.shrinkage,
            base_rate=cal.base_rate,
            tau_esc=srv.teleios_control.tau_escalate,
        )
        py_esc, _tgt, py_p = srv.teleios_control.should_kairos_v4_escalate(sigs)
        py_exact = cal.predict_proba(sigs)
        abs_diff = abs(wasm_p - py_exact)
        with srv.lock:
            srv.teleios_stats["wasm_calls"] += 1
            if abs_diff > srv.teleios_stats["wasm_max_abs_diff"]:
                srv.teleios_stats["wasm_max_abs_diff"] = round(abs_diff, 9)

        payload = {
            "ok": True,
            "endpoint": path,
            "namespace": ns,
            "execution_mode": "live_zcc_wasm32",
            "data": {
                "route": alloc,
                "pyknosis_v": {"chars": pk5["chars"], "est_tokens": pk5["est_tokens"]},
                "signals": sigs,
                "wasm_aporia_v5_prob": round(wasm_p, 6),
                "wasm_kairos_v4_escalate": bool(wasm_esc),
                "python_reference_prob": round(py_exact, 6),
                "python_reference_escalate": bool(py_esc),
                "wasm_vs_python_abs_diff": round(abs_diff, 9),
            },
        }
        payload["themis_receipt"] = srv.authority.sign_execution_receipt(payload)
        self._record_tel(path, (time.perf_counter() - t0) * 1000.0, 200)
        self._send_json(200, payload)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="zkaedi-teleios-api", description="ZKAEDI TELEIOS v9.0 EXOUSIA III Live ZCC-WASM Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18170)
    parser.add_argument("--port-file", default="")
    parser.add_argument("--max-inflight", type=int, default=16)
    ns = parser.parse_args(list(argv) if argv is not None else None)

    if ns.host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("EXOUSIA III binds strictly to loopback")

    key_hex = os.environ.get("ZKAEDI_NOUS_KEY_HEX", "").strip()
    key = bytes.fromhex(key_hex) if len(key_hex) >= 32 else load_or_create_authority_key(REPO_ROOT)
    authority = ThemisAuthority(secret_key=key)
    srv = TeleiosControlServer((ns.host, int(ns.port)), REPO_ROOT, authority, max_inflight=int(ns.max_inflight))
    if ns.port_file:
        Path(ns.port_file).write_text(str(srv.server_address[1]), encoding="utf-8")

    def _stop(_sig: int, _frm: Any) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _stop)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        sys.stderr.write("EXOUSIA III server stopped cleanly.\n")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
